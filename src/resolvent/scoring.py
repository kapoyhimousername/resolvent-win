"""The score of each server, and how sure one test is about the difference between two servers.

Score = what one everyday lookup costs a device that uses only this server, in milliseconds. Its parts:

lookup time       popular_weight x the mean time of common names + uncached_weight x the mean time of
                  uncached names. Each server's slowest 1% is clipped to its 99th percentile. Uncached
                  names are averaged per zone first, and every zone counts the same.
resent lookups    the share of lookups that needed the second UDP send x the wait before it (1 s).
                  The clipping above would hide this wait, so it is taken out of the lookup time and
                  charged here in full.
new connections   connection_share x the extra time a lookup takes when an encrypted connection has to be
                  opened first (measured on fresh connections).
failed lookups    the share of failed lookups x failure_cost_ms.
distant answers   the mean extra connect time of its answers x answer_weight. A server with too few answers to
                  measure gets the median of the others, so it gains nothing from that.

Uncertainty comes from one bootstrap for all servers. Every server is asked the same names, and a slow name
is slow for all of them. Each draw therefore picks the same names for every server, so what the names have in
common cancels out in a difference. Ranges computed per server and then compared, as before 2.1.0, keep that
shared part and call many servers tied that the test can tell apart.
"""

from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

from .stats import mean, median, percentile

if TYPE_CHECKING:
    from .analyze import UnitResult

DRAWS = 400
SEED = 7
MIN_FRESH = 3          # below this many fresh connections, a server gets its protocol's typical extra time


def _clip(xs: list[float], p: float = 99.0) -> list[float]:
    cap = percentile(xs, p)
    return xs if cap is None else [min(x, cap) for x in xs]


def _fill(values: list[dict[str, float]], keys: list[str]) -> list[list[float]]:
    """One row per server, one column per key. A value a server lacks (a failed or blocked name) becomes the
    key's median over the other servers plus this server's usual distance from that median, so a server
    gains nothing from the names it did not answer."""
    typical = {k: median([v[k] for v in values if k in v]) or 0.0 for k in keys}
    out = []
    for v in values:
        off = median([x - typical[k] for k, x in v.items()]) or 0.0
        out.append([v[k] if k in v else max(0.0, typical[k] + off) for k in keys])
    return out


def _zones(values: list[dict[str, list[float]]], zones: list[str]) -> tuple[list[list[float]], list[list[list[float]]]]:
    """Per server: the mean per zone (missing zones filled as in _fill), and the samples per zone."""
    means = [{z: mean(v[z]) for z in v if v[z]} for v in values]
    return _fill(means, zones), [[v.get(z, []) for z in zones] for v in values]     # type: ignore[arg-type]


def fresh_extra(units: list[UnitResult]) -> dict[str, float | None]:
    """Per encrypted server, the extra time of a lookup on a new connection. None when nothing measured it."""
    own: dict[str, float] = {}
    for u in units:
        if u.protocol in ("udp", "tcp") or len(u.fresh) < MIN_FRESH or not u.popular:
            continue
        own[u.uid] = max(0.0, (median(u.fresh) or 0.0) - (median(u.popular) or 0.0))
    out: dict[str, float | None] = {}
    for u in units:
        if u.protocol in ("udp", "tcp"):
            out[u.uid] = 0.0
        else:
            peers = [v for k, v in own.items() if k.rsplit("/", 1)[-1] == u.protocol]
            out[u.uid] = own.get(u.uid, median(peers))
    return out


def judge(units: list[UnitResult], *, wp: float, wu: float, fail_ms: float, retry_ms: float, answer_w: float,
          connection_share: float, excess: dict[str, dict[str, float]]) -> None:
    """Set the score, its parts and its draws on every server that answered a common name. `excess` holds the
    extra connect time of each answer: name -> server -> ms."""
    us = [u for u in units if u.popular]
    if not us:
        return
    rng = random.Random(SEED)

    # ---- common names: one column per name and query type
    pops: list[dict[str, float]] = []
    for u in us:
        waits = [ms - retry_ms if again and ms > retry_ms else ms
                 for ms, again in zip(u.popular, u.popular_resent, strict=True)]
        by: dict[str, list[float]] = {}
        for k, ms in zip(u.popular_keys, _clip(waits), strict=True):
            by.setdefault(k, []).append(ms)
        pops.append({k: sum(v) / len(v) for k, v in by.items()})
    keys = sorted({k for p in pops for k in p})
    pop = _fill(pops, keys)

    # ---- uncached names: one column per zone
    uncs: list[dict[str, list[float]]] = []
    for u in us:
        waits = [ms - retry_ms if again and ms > retry_ms else ms
                 for ms, again in zip(u.uncached, u.uncached_resent, strict=True)]
        per: dict[str, list[float]] = {}
        for z, ms in zip(u.uncached_zones, _clip(waits), strict=True):
            per.setdefault(z, []).append(ms)
        uncs.append(per)
    zones = sorted({z for p in uncs for z in p})
    zone_means, zone_samples = _zones(uncs, zones)
    if not zones:
        wp, wu = 1.0, 0.0

    # ---- the other parts
    extra = fresh_extra(us)
    names = sorted(excess)
    usual_excess = median([u.answer_excess for u in us if u.answer_excess is not None]) or 0.0
    far = [usual_excess if u.answer_excess is None else u.answer_excess for u in us]
    ans = []
    for i, u in enumerate(us):
        have = {q: excess[q][u.uid] for q in names if u.uid in excess[q]} if u.answer_excess is not None else {}
        m = mean(list(have.values())) if have else far[i]
        ans.append([have.get(q, m or 0.0) for q in names])

    nk, nz = len(keys), len(zones)
    for i, u in enumerate(us):
        n = u.correct + u.failures
        u.expected = wp * sum(pop[i]) / nk + (wu * sum(zone_means[i]) / nz if nz else 0.0)
        u.resent_cost = u.resent_judged / n * retry_ms if n else 0.0
        u.fail_cost = u.failures / n * fail_ms if n else 0.0
        u.fresh_extra = extra[u.uid]
        u.fresh_cost = (u.fresh_extra or 0.0) * connection_share
        u.answer_cost = far[i] * answer_w
        u.score = u.expected + u.resent_cost + u.fail_cost + u.fresh_cost + u.answer_cost
        u.draws = []

    # ---- the draws: the same names for every server in each of them
    # A zone has few samples per server, and resampling n of them understates their spread by (n-1)/n.
    grow = [[math.sqrt(len(s) / (len(s) - 1)) if len(s) > 1 else 0.0 for s in row] for row in zone_samples]
    usual = [median(u.popular) or 0.0 for u in us]
    expected: list[list[float]] = [[] for _ in us]
    for _ in range(DRAWS):
        cols = rng.choices(range(nk), k=nk)
        acol = rng.choices(range(len(names)), k=len(names)) if names else []
        for i, u in enumerate(us):
            v = wp * sum(map(pop[i].__getitem__, cols)) / nk
            if nz:
                t = 0.0
                for j, s in enumerate(zone_samples[i]):
                    m = zone_means[i][j]
                    t += m + (sum(rng.choices(s, k=len(s))) / len(s) - m) * grow[i][j] if s else m
                v += wu * t / nz
            expected[i].append(v)
            n = u.correct + u.failures
            if u.resent_judged:
                v += rng.binomialvariate(n, u.resent_judged / n) / n * retry_ms
            if u.failures:
                v += rng.binomialvariate(n, u.failures / n) / n * fail_ms
            if acol:
                v += sum(map(ans[i].__getitem__, acol)) / len(acol) * answer_w
            if u.fresh_cost and len(u.fresh) >= MIN_FRESH:
                v += max(0.0, (median(rng.choices(u.fresh, k=len(u.fresh))) or 0.0) - usual[i]) * connection_share
            else:
                v += u.fresh_cost
            u.draws.append(v)
    for i, u in enumerate(us):
        u.expected_ci = (percentile(expected[i], 2.5), percentile(expected[i], 97.5))
        u.score_ci = (percentile(u.draws, 2.5), percentile(u.draws, 97.5))


def difference(a: UnitResult, b: UnitResult) -> tuple[float, float, float] | None:
    """How much slower a is than b in this test: the difference and its 95% range, in ms."""
    if a.score is None or b.score is None or not a.draws or len(a.draws) != len(b.draws):
        return None
    d = [x - y for x, y in zip(a.draws, b.draws, strict=True)]
    return a.score - b.score, percentile(d, 2.5) or 0.0, percentile(d, 97.5) or 0.0


def tied(a: UnitResult, best: UnitResult, margin: float) -> bool:
    """a is tied with the fastest server: the test cannot tell them apart, or the difference is below margin
    (too small to notice in use)."""
    d = difference(a, best)
    return d is None or d[1] <= 0 or d[0] < margin
