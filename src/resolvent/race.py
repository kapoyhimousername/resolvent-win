"""Race simulation for devices that ask all their upstreams at once and use the first answer (SmartDNS).

A unit that is slow on its own can still win a race on the names where the others are slower, and a
unit that is fast on its own adds nothing if another member always answers first. So a set is judged by
the race it produces, not by the scores of its members:

  popular   for every name, the fastest first answer any member gave on a reused connection
  uncached  Monte Carlo: per draw, a zone and one quantile; each member contributes its own latency at that
            quantile in that zone, keep the min. Uncached lookups wait mostly on the same authoritative
            servers whichever resolver asks, so members are treated as fully correlated. Independent draws
            would make every extra member look useful (the min of more random draws is always lower).
  answers   SmartDNS speed-tests every IP its upstreams return and hands out the fastest, so the set's
            answer cost is the best IP any member returned, minus the best IP any resolver returned

expected(set) = popular_weight x clipped mean(popular race) + uncached_weight x mean(uncached race)
                + mean(answer cost)

Two sets are compared on the same names (paired), with a normal 95% interval of the difference. The
interval for the uncached part uses the number of real samples, not the number of Monte Carlo draws.

Members of one operator share a cache (1.1.1.1 and 1.0.0.1, 8.8.8.8 and 8.8.4.4). In a run, the first
member asked warms that cache for the second, so pairs of one operator look better together than they
are. A swap is therefore only considered when the incoming unit's operator is not already in the set.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .stats import mean, percentile

FAR_MS = 5.0
MC_DRAWS = 3000


@dataclass
class SetStats:
    uids: list[str]
    names: int = 0
    pop_p50: float | None = None
    pop_p90: float | None = None
    pop_p99: float | None = None
    unc_p50: float | None = None
    unc_p90: float | None = None
    answer_mean: float | None = None
    answer_far: float | None = None
    expected: float | None = None
    wins: dict = field(default_factory=dict)   # uid -> share of names it answered first

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in ("uids", "names", "pop_p50", "pop_p90", "pop_p99", "unc_p50", "unc_p90",
                                              "answer_mean", "answer_far", "expected", "wins")}


@dataclass
class Diff:
    """b minus a, in ms of expected wait per lookup. Negative means b is faster."""
    a: list[str]
    b: list[str]
    diff: float
    lo: float
    hi: float
    names: int

    def to_dict(self) -> dict:
        return {"a": self.a, "b": self.b, "diff": self.diff, "lo": self.lo, "hi": self.hi, "names": self.names}


def _clip(xs: list[float], p: float = 99.0) -> list[float]:
    if not xs:
        return xs
    cap = percentile(xs, p)
    return [min(x, cap) for x in xs]


def _sd(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


class Race:
    def __init__(self, pop: dict, unc: dict, ans: dict, weights: tuple[float, float], seed: int = 11):
        self.pop = pop          # q -> {uid: ms}
        self.unc = unc          # zone -> {uid: [ms]}
        self.ans = ans          # q -> {uid: connect ms of first answer IP}
        self.wp, self.wu = weights
        self.seed = seed

    # ------------------------------------------------------------ pieces
    def _names(self, uids: set[str]) -> list[str]:
        return sorted(q for q, m in self.pop.items() if all(u in m for u in uids))

    def _ans_names(self, uids: set[str]) -> list[str]:
        return sorted(q for q, m in self.ans.items() if len(m) >= 2 and all(u in m for u in uids))

    def _zones(self, uids: set[str]) -> list[str]:
        return sorted(z for z, m in self.unc.items() if all(m.get(u) for u in uids))

    def _pop_vals(self, s: list[str], names: list[str]) -> list[float]:
        return [min(self.pop[q][u] for u in s) for q in names]

    def _ans_vals(self, s: list[str], names: list[str]) -> list[float]:
        return [min(self.ans[q][u] for u in s) - min(self.ans[q].values()) for q in names]

    def _unc_draws(self, sets: list[list[str]], zones: list[str]) -> list[list[float]]:
        """Common random numbers and one shared quantile per draw (comonotonic members)."""
        rng = random.Random(self.seed)
        uids = sorted({u for s in sets for u in s})
        out = [[] for _ in sets]
        if not zones:
            return out
        srt = {(z, u): sorted(self.unc[z][u]) for z in zones for u in uids}
        for _ in range(MC_DRAWS):
            z = zones[rng.randrange(len(zones))]
            q = rng.random() * 100
            pick = {u: percentile(srt[(z, u)], q) for u in uids}
            for i, s in enumerate(sets):
                out[i].append(min(pick[u] for u in s))
        return out

    def _unc_n(self, uids: set[str], zones: list[str]) -> int:
        if not zones or not uids:
            return 0
        return min(sum(len(self.unc[z][u]) for z in zones) for u in uids)

    # ------------------------------------------------------------ public
    def covers(self, uids: list[str]) -> bool:
        return len(self._names(set(uids))) >= 20

    def stats(self, s: list[str]) -> SetStats:
        st = SetStats(list(s))
        names = self._names(set(s))
        st.names = len(names)
        if not names:
            return st
        pv = self._pop_vals(s, names)
        st.pop_p50, st.pop_p90, st.pop_p99 = percentile(pv, 50), percentile(pv, 90), percentile(pv, 99)
        wins: dict[str, int] = {u: 0 for u in s}
        for q in names:
            wins[min(s, key=lambda u: self.pop[q][u])] += 1
        st.wins = {u: c / len(names) for u, c in wins.items()}
        zones = self._zones(set(s))
        uv = self._unc_draws([s], zones)[0]
        if uv:
            st.unc_p50, st.unc_p90 = percentile(uv, 50), percentile(uv, 90)
        an = self._ans_names(set(s))
        av = self._ans_vals(s, an) if an else []
        if av:
            st.answer_mean = mean(av)
            st.answer_far = sum(1 for x in av if x > FAR_MS) / len(av)
        pe = mean(_clip(pv))
        ue = mean(_clip(uv)) if uv else None
        st.expected = (self.wp * pe + self.wu * ue if ue is not None else pe) + (st.answer_mean or 0.0)
        return st

    def compare(self, a: list[str], b: list[str]) -> Diff | None:
        """Expected wait of b minus a, on the names both can be judged on."""
        both = set(a) | set(b)
        names = self._names(both)
        if len(names) < 20:
            return None
        pa, pb = _clip(self._pop_vals(a, names)), _clip(self._pop_vals(b, names))
        dp = [y - x for x, y in zip(pa, pb, strict=False)]
        mp, sp = mean(dp), _sd(dp) / math.sqrt(len(dp))
        zones = self._zones(both)
        mu = su = 0.0
        wu = self.wu
        if zones:
            ua, ub = self._unc_draws([a, b], zones)
            du = [y - x for x, y in zip(_clip(ua), _clip(ub), strict=False)]
            n_real = max(2, self._unc_n(both, zones))
            mu, su = mean(du), _sd(du) / math.sqrt(n_real)
        else:
            wu = 0.0
        wpn = self.wp if zones else 1.0
        an = self._ans_names(both)
        ma = sa = 0.0
        if len(an) >= 5:
            da = [y - x for x, y in zip(self._ans_vals(a, an), self._ans_vals(b, an), strict=False)]
            ma, sa = mean(da), _sd(da) / math.sqrt(len(da))
        d = wpn * mp + wu * mu + ma
        se = math.sqrt((wpn * sp) ** 2 + (wu * su) ** 2 + sa ** 2)
        return Diff(list(a), list(b), d, d - 1.96 * se, d + 1.96 * se, len(names))


def clearly_better(d: Diff | None, base_expected: float | None, notice_ms: float = 3.0) -> bool:
    """b beats a beyond the uncertainty, and by enough to notice: notice_ms, or 5% of a's expected wait if
    that is more (analyze.notice_margin, the same rule as for one server)."""
    from resolvent.analyze import notice_margin

    if d is None or d.hi >= 0:
        return False
    return -d.diff >= notice_margin(base_expected or 0.0, notice_ms)


def clearly_worse(d: Diff | None) -> bool:
    return d is not None and d.lo > 0
