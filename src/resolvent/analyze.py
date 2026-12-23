"""Turn raw records into per-unit results. No min-max scaling: every number is in milliseconds
or a proportion, so runs can be compared with each other.

Changes from 1.2.0:
- AAAA and HTTPS queries: an empty answer (NODATA) is correct for them, because many names have no IPv6
  address or HTTPS record. Only NXDOMAIN for a name that exists counts as wrong.
- Local spikes: queries sent while the gateway ping was far above its usual value are set aside for
  every resolver alike (see runner.py), unless spikes cover so much of the run that the whole run is
  marked unstable instead.
- A resolver is flagged for answering names that do not exist only when most other resolvers said the
  same names do not exist. A zone with a wildcard record then cannot get a resolver flagged.
- Answers that a filtering resolver blocks are counted as "filtered", apart from failures.
- "This network's DNS" is ranked with the rest and marked as the baseline.

Changes from 2.0.0:
- The score and its uncertainty come from scoring.py: servers are compared name by name, the wait before a
  resent UDP lookup counts in full, and encrypted servers carry part of the cost of new connections.
- Packet loss that hits several providers within two seconds is the local network's, so lookups from those
  moments are set aside for every resolver alike, as with router delays.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import scoring as rules
from .plan import unit_label
from .stats import bootstrap_ci, count, mean, median, percentile, wilson

ERRORS_AS_FAILURE = {"timeout", "refused", "unreachable", "tls", "eof", "bad-response", "error", "connect",
                     "servfail", "formerr", "notimp"}

_FAILURE_WORDS = {
    "timeout": "no answer in time", "refused": "connection refused", "unreachable": "server unreachable",
    "no-route": "no route to the server", "tls": "TLS error", "eof": "connection closed by the server",
    "bad-response": "malformed answer", "connect": "could not connect", "servfail": "SERVFAIL answer",
    "answer": "wrong answer", "nxdomain": "NXDOMAIN answer", "nodata": "empty answer", "error": "other error",
}


def _failure_words(out: str) -> str:
    """A failed lookup's outcome code in words, for the details ("3 no answer in time, 1 SERVFAIL answer").
    The same words as transports.describe_error, kept here so the analysis needs no network code."""
    if out.startswith("http-"):
        return f"HTTP status {out[5:]}"
    return _FAILURE_WORDS.get(out, out.upper() + " answer" if out.isalpha() else out)


@dataclass
class UnitResult:
    uid: str
    label: str
    resolver_id: str
    name: str
    operator: str
    kind: str
    filtering: str
    ecs: bool | None
    protocol: str
    ip: str
    host: str
    disabled: str = ""
    disabled_kind: str = ""    # not-offered | unreachable | failures | rate-limit | unreliable (see runner.UnitState)
    optional: bool = False
    sent: int = 0
    excluded: int = 0
    correct: int = 0
    failures: int = 0
    blocked: int = 0                               # shown as "filtered": blocked on purpose
    wrong_nx: int = 0
    hijack: int = 0
    reconnects: int = 0
    reconnect_base: int = 0
    drops: int = 0                                 # long-lived connection dropped by the server (eof), not retried
    retries: int = 0                               # dropped connection retried once on a new connection (1.2.0+)
    excused: int = 0
    resent: int = 0                                # UDP lookups that needed the second send after 1 s
    resent_judged: int = 0                         # the same, among the correct lookups that count in the score
    spike_set_aside: int = 0                       # queries left out because the local network spiked or lost packets
    tc: int = 0
    failure_kinds: Counter = field(default_factory=Counter)
    popular: list[float] = field(default_factory=list)
    popular_after: list[bool] = field(default_factory=list)   # per popular sample: another address of the
    #   same operator had asked the same name earlier in this test (its cache may have been warmed for it)
    popular_keys: list[str] = field(default_factory=list)       # per popular sample: its name and query type
    popular_resent: list[bool] = field(default_factory=list)    # per popular sample: needed the second UDP send
    uncached_zones: list[str] = field(default_factory=list)     # per uncached sample: its zone
    uncached_resent: list[bool] = field(default_factory=list)
    sibling_adjust_ms: float | None = None         # added to those samples when the operator shares one cache
    cached: list[float] = field(default_factory=list)
    uncached: list[float] = field(default_factory=list)
    fresh: list[float] = field(default_factory=list)
    connect_ms: list[float] = field(default_factory=list)
    bursts: list[float] = field(default_factory=list)   # per burst: ms from its first send to its last answer
    http_versions: Counter = field(default_factory=Counter)
    success: float | None = None
    success_lo: float | None = None
    everyday: float | None = None
    expected: float | None = None                  # mean time per everyday lookup (tail clipped at p99)
    expected_ci: tuple = (None, None)
    fail_cost: float = 0.0                         # failure share x failure_cost_ms
    resent_cost: float = 0.0                       # share of lookups that needed a second send x the wait before it
    fresh_extra: float | None = None               # extra time of a lookup on a new encrypted connection
    fresh_cost: float = 0.0                        # fresh_extra x connection_share, the part it adds to the score
    draws: list[float] = field(default_factory=list)   # the score in each bootstrap draw (see scoring.py)
    answer_excess: float | None = None             # MEAN extra connect time of its answers vs the best answer
    answer_cost: float = 0.0                       # answer_excess x answer_weight, the part it adds to the score
    answer_far: float | None = None                # share of names whose answer is more than 5 ms worse than the best
    answer_near_best: float | None = None
    answer_domains: int = 0
    https_ttfb: float | None = None
    https_sites: int = 0
    score: float | None = None
    score_ci: tuple = (None, None)
    eligible: bool = False
    why_not: str = ""
    tied_best: bool = False
    behind: tuple | None = None                    # how much slower than the fastest: (ms, 95% low, 95% high)
    rank: int | None = None
    reference: bool = False                        # kept for 1.2.0 imports (router tiers)
    baseline: bool = False                         # this network's own DNS: the line to beat
    family: int = 4
    by_qtype: dict = field(default_factory=dict)   # qtype -> median ms of correct reused-connection answers
    backoff_pauses: int = 0
    as_top: list = field(default_factory=list)
    timeline: list = field(default_factory=list)   # (minute_epoch, median_ms)
    rounds: list = field(default_factory=list)     # (round, everyday)

    def p(self, which: str, q: float):
        return percentile(getattr(self, which), q)


@dataclass
class Analysis:
    meta: dict
    units: list[UnitResult]
    ranked: list[UnitResult]
    references: list[UnitResult]
    dead_domains: list[str]
    domain_counts: dict
    excluded_records: int
    router: dict
    weights: tuple[float, float]
    per_domain: dict           # qname -> {uid: median ms}
    answer_rows: list          # (qname, uid, ip, rtt, best, as_name)
    http_rows: list            # (host, uid, ip, ttfb, status)
    events: list
    probe_counts: dict
    unstable_domains: list = field(default_factory=list)
    race_pop: dict = field(default_factory=dict)    # qname -> {uid: ms of its first correct reused-connection answer}
    race_unc: dict = field(default_factory=dict)    # zone -> {uid: [ms, ...]}
    race_answer: dict = field(default_factory=dict)  # qname -> {uid: connect ms of the first answer IP}
    failure_cost_ms: float = 1000.0
    local: dict = field(default_factory=dict)       # gateway ping baseline, spikes, app lag, other traffic
    operator_cache: list = field(default_factory=list)  # per operator with several addresses: the shared-cache check
    scoring: dict = field(default_factory=dict)     # the scoring settings this analysis used
    dead_names: list = field(default_factory=list)  # popular names no resolver answered: [{q, set, outcomes}]
    ping_series: list = field(default_factory=list)  # (bucket_epoch, median ms, max ms, lost) of the router ping
    bucket_s: int = 0                               # the width of each timeline bucket, in seconds
    name_sets: dict = field(default_factory=dict)   # qname -> the list it came from


def _load_jsonl(p: Path) -> list[dict]:
    out = []
    if not p.exists():
        return out
    with open(p, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue  # a line cut by an abrupt stop
    return out


def local_conditions(probes: list[dict], an: dict, result: dict) -> dict:
    """Gateway ping baseline and spikes, app lag, and other traffic, from the monitor records.

    A spike is a ping above max(spike_factor x usual, usual + spike_min_ms), or two lost pings in a row.
    Its window runs from 0.5 s before the ping to 1.5 s after it was sent, which covers queries that were
    in flight while the network was slow. When spikes cover more than 30% of the run, setting them aside
    would throw away most of the data, so the run is marked unstable instead and nothing is set aside."""
    pings = sorted(((p["t"], p.get("ms")) for p in probes if p.get("type") == "ping"), key=lambda x: x[0])
    vals = [ms for _, ms in pings if ms is not None]
    # Some routers ignore ping. When most pings get no answer, there is no baseline to compare with, which
    # says nothing about the network: report it as unavailable and set nothing aside.
    available = bool(pings) and len(vals) / len(pings) >= 0.5
    if not available:
        pings = []
    usual = median(vals) if available else None
    factor = float(an.get("spike_factor", 3.0))
    min_ms = float(an.get("spike_min_ms", 30.0))
    limit = None if usual is None else max(usual * factor, usual + min_ms)
    windows: list[tuple[float, float]] = []
    for i, (t, ms) in enumerate(pings):
        lost_twice = ms is None and ((i > 0 and pings[i - 1][1] is None) or
                                     (i + 1 < len(pings) and pings[i + 1][1] is None))
        if (limit is not None and ms is not None and ms > limit) or lost_twice:
            windows.append((t - 0.5, t + 1.5))
    merged: list[tuple[float, float]] = []
    for a, b in sorted(windows):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    dur = max(1.0, (result.get("finished") or 0) - (result.get("started") or 0))
    covered = sum(b - a for a, b in merged)
    lost = sum(1 for _, ms in pings if ms is None)
    lags = [p["ms"] for p in probes if p.get("type") == "lag"]
    traffic = [p for p in probes if p.get("type") == "traffic"]
    return {"ping_available": available, "ping_samples": len(vals), "ping_usual_ms": usual, "ping_p90_ms": percentile(vals, 90),
            "ping_lost": lost if available else None, "spike_limit_ms": limit, "spikes": len(windows), "spike_windows": merged,
            "spike_share": covered / dur, "unstable": covered / dur > 0.30,
            "lag_events": len(lags), "lag_max_ms": max(lags) if lags else 0.0,
            "traffic_peak_in_mbps": max((x["in_bps"] for x in traffic), default=0) / 1e6,
            "traffic_peak_out_mbps": max((x["out_bps"] for x in traffic), default=0) / 1e6,
            "traffic_median_in_mbps": (median([x["in_bps"] for x in traffic]) or 0) / 1e6}


LOSS_SPAN_S = 2.0
LOSS_PROVIDERS = 4
LOSS_SHARE = 1 / 3


def shared_loss(raw: list[dict], provider: dict[str, str]) -> list[tuple[float, float]]:
    """Moments when UDP lookups to at least 4 DNS providers went unanswered within 2 seconds, and at least a
    third of the UDP lookups of those seconds did. Providers do not fail together by chance, so the packets
    were lost on the way out of this network. Each window reaches half a second past both ends."""
    udp = sorted(((r["t"], bool(r.get("resent")) or r.get("outcome") == "timeout", provider[r["unit"]]) for r in raw
                  if r["unit"].endswith("/udp") and provider.get(r["unit"]) and r["kind"] in ("popular", "repeat", "uncached")),
                 key=lambda x: x[0])
    merged: list[tuple[float, float]] = []
    for i, (t, lost, _) in enumerate(udp):
        if not lost:
            continue
        near = []
        for x in udp[i:]:
            if x[0] > t + LOSS_SPAN_S:
                break
            near.append(x)
        gone = [p for _, bad, p in near if bad]
        if len(set(gone)) >= LOSS_PROVIDERS and len(gone) >= LOSS_SHARE * len(near):
            a, b = t - 0.5, t + LOSS_SPAN_S + 0.5
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], b)
            else:
                merged.append((a, b))
    return merged


def _ping_series(probes: list[dict], bucket: int) -> list[tuple[int, float | None, float | None, int]]:
    """The router ping per timeline bucket: median, slowest, and lost pings, for the timeline chart."""
    by: dict[int, list[float | None]] = defaultdict(list)
    for p in probes:
        if p.get("type") == "ping":
            by[int(p["t"] // bucket) * bucket].append(p.get("ms"))
    out = []
    for b in sorted(by):
        vals = [v for v in by[b] if v is not None]
        out.append((b, median(vals) if vals else None, max(vals) if vals else None, len(by[b]) - len(vals)))
    return out


# The router and Automatic DNS: their filtering is unknown, so a missing-domain answer from them is read as a
# block and they never vote on whether a domain exists.
LOCAL_KINDS = ("router", "network")

SCORING_KEYS = ("popular_weight", "uncached_weight", "reliability_floor", "failure_cost_ms", "min_samples",
                "notice_ms", "answer_weight", "connection_share")
NOTICE_PCT = 0.05          # with notice_ms: a difference below 5% of the fastest score is not noticeable either


def _old_kind(text: str) -> str:
    """The reason code of a test saved before reasons had codes, from its text."""
    for prefix, kind in (("not offered", "not-offered"), ("unreachable", "unreachable"), ("paused", "rate-limit"),
                         ("reliability clearly", "unreliable")):
        if text.startswith(prefix):
            return kind
    return "failures" if "failures in a row" in text else ""


def dead_names(raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Popular names that no resolver answered with an address in this test, asked at least twice. Such a
    name is broken or gone (or blocked by every resolver), so it says nothing about speed: Settings marks it
    in its list so it can be removed."""
    seen: dict[str, dict[str, Any]] = {}
    for r in raw:
        if r.get("kind") != "popular" or r.get("qt", "A") != "A":
            continue
        d = seen.setdefault(r["q"], {"q": r["q"], "set": r.get("set", ""), "ok": False, "n": 0, "outcomes": {}})
        d["n"] += 1
        if r.get("ok") and r.get("ans"):
            d["ok"] = True
        else:
            o = r.get("outcome", "error")
            d["outcomes"][o] = d["outcomes"].get(o, 0) + 1
    return sorted(({"q": d["q"], "set": d["set"], "asked": d["n"], "outcomes": d["outcomes"]}
                   for d in seen.values() if not d["ok"] and d["n"] >= 2), key=lambda d: d["q"])


def notice_margin(score: float, notice_ms: float) -> float:
    """The smallest difference from `score` that is worth noticing: notice_ms, or 5% of the score if that is
    more (3 ms matters less next to 120 ms than next to 15 ms)."""
    return max(notice_ms, NOTICE_PCT * score)


def scoring_of(analysis: dict[str, Any]) -> dict[str, Any]:
    """The settings that decide scores and rankings, from [analysis]. A test is judged again whenever these
    change, so every test is ranked by the same rules."""
    out = {k: analysis[k] for k in SCORING_KEYS if k in analysis}
    out.setdefault("failure_cost_ms", 1000.0)
    out.setdefault("notice_ms", 3.0)
    out.setdefault("answer_weight", 3.0)
    out.setdefault("connection_share", 0.2)
    return out


def analyze(run_dir: Path, scoring: dict[str, Any] | None = None) -> Analysis:
    """Analyze one test. With scoring, judge it by those settings instead of the ones saved with the test."""
    meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    raw = _load_jsonl(run_dir / "raw.jsonl")
    probes = _load_jsonl(run_dir / "probes.jsonl")
    an = dict(meta["analysis"])
    if scoring:
        an.update(scoring_of(scoring))
        if "uncached_weight" not in scoring:
            an["uncached_weight"] = round(1.0 - float(an["popular_weight"]), 6)
    wp, wu = an["popular_weight"], an["uncached_weight"]
    fail_ms = float(an.get("failure_cost_ms", 1000.0))
    notice_ms = float(an.get("notice_ms", 3.0))
    answer_w = float(an.get("answer_weight", 3.0))
    connection_share = float(an.get("connection_share", 0.2))
    retry_ms = float((meta.get("budget") or {}).get("udp_retry_s", 1.0)) * 1000.0
    floor, min_samples = an["reliability_floor"], an["min_samples"]
    disturbed = [tuple(d) for d in meta.get("result", {}).get("disturbed", [])]
    status = meta.get("result", {}).get("unit_status", {})

    units: dict[str, UnitResult] = {}
    for u in meta["plan"]["units"]:
        # The name is built from the server's details, so tests saved before the naming changed read the same
        # (their plans may lack the port: then only the standard ports were used, except in rare hand edits).
        name = "Automatic DNS" if u["kind"] == "network" else u["name"]
        label = unit_label(name, u["protocol"], u["ip"], u.get("port"))
        ur = UnitResult(u["uid"], label, u["resolver_id"], name, u["operator"], u["kind"], u["filtering"],
                        u.get("ecs"), u["protocol"], u["ip"], u.get("host", ""), optional=u.get("optional", False))
        ur.family = int(u.get("family", 6 if ":" in u["ip"] else 4))
        ur.baseline = u["kind"] == "network"
        st = status.get(u["uid"], {})
        ur.resent = st.get("resent", 0)
        ur.disabled = st.get("disabled", "")
        ur.disabled_kind = st.get("disabled_kind") or _old_kind(ur.disabled)
        ur.backoff_pauses = st.get("backoff_pauses", 0)
        ur.excused = st.get("excused", 0)
        units[ur.uid] = ur

    def is_disturbed(t: float) -> bool:
        return any(a <= t <= b for a, b, _ in disturbed)

    local = local_conditions(probes, an, meta.get("result", {}))
    spikes = local["spike_windows"] if not local["unstable"] else []

    res0 = meta.get("result", {})
    loss = shared_loss(raw, {u.uid: (u.operator or u.resolver_id).strip().lower() for u in units.values()})
    length = max(1.0, (res0.get("finished") or 0) - (res0.get("started") or 0))
    local["loss_bursts"] = len(loss)
    local["loss_share"] = sum(b - a for a, b in loss) / length
    # like router delays: when they cover much of the test, they are what this network is like, not an exception
    local["loss_excluded"] = local["loss_share"] <= 0.30
    local["loss_windows"] = loss if local["loss_excluded"] else []
    spikes = spikes + local["loss_windows"]

    def in_spike(t: float, ms: float | None) -> bool:
        end = t + (ms or 0) / 1000.0
        return any(a <= end and t <= b for a, b in spikes)

    # ---- which address of each operator asked each name first (for the shared-cache check)
    def op_key(u: UnitResult) -> str:
        return "" if u.kind in ("router", "network") else (u.operator or u.resolver_id).strip().lower()

    first_asker: dict[tuple[str, str, str], str] = {}
    for r in sorted((r for r in raw if r["kind"] == "popular" and r["unit"] in units), key=lambda r: r["t"]):
        ok_ = op_key(units[r["unit"]])
        if ok_:
            first_asker.setdefault((ok_, r["q"], r.get("qt", "A")), r["unit"])

    # ---- domain existence (from unfiltered public resolvers). The router and Automatic DNS may filter without
    # saying so (AdGuard Home, Pi-hole, an internet provider's blocking), so they never vote.
    exist_votes: dict[str, Counter] = defaultdict(Counter)
    for r in raw:
        if r["kind"] not in ("popular", "repeat", "fresh") or r["unit"] not in units:
            continue
        u = units[r["unit"]]
        if u.kind in LOCAL_KINDS or u.filtering != "none":
            continue
        out = r["outcome"]
        if out == "nodata" and r.get("qt", "A") != "A":
            out = "answer"   # the name exists, it has no record of this type
        exist_votes[r["q"]][out] += 1
    all_names = {r["q"] for r in raw if r["kind"] in ("popular", "repeat", "fresh")}
    exists: set[str] = set()
    dead: set[str] = set()
    any_answer = {r["q"] for r in raw if r["kind"] in ("popular", "repeat", "fresh") and (
        r["outcome"] == "answer" or (r["outcome"] == "nodata" and r.get("qt", "A") != "A"))}
    fail_units: dict[str, set[str]] = defaultdict(set)
    for r in raw:
        if r["kind"] in ("popular", "repeat", "fresh") and r["unit"] in units and units[r["unit"]].kind not in LOCAL_KINDS \
                and units[r["unit"]].filtering == "none" and (not r["ok"] or r["outcome"] == "servfail"):
            fail_units[r["q"]].add(r["unit"])
    unstable: set[str] = set()
    for q in all_names:
        v = exist_votes.get(q, Counter())
        answered = v["answer"]
        neg = v["nxdomain"] + v["nodata"]   # nodata here only from A queries (see above)
        tot = sum(v.values())
        if q not in any_answer:
            dead.add(q)
        elif answered < neg:
            dead.add(q)  # mostly does not exist for unfiltered resolvers: not a fair test name
        elif tot and answered / tot < 0.5 and len(fail_units[q]) >= 3:
            unstable.add(q)  # its own servers fail more often than not: it would only measure the name
        else:
            exists.add(q)
    dead |= unstable

    # Zones where most units said the random names do not exist. Only there is an answer a rewrite.
    zone_votes: dict[str, Counter] = defaultdict(Counter)
    for r in raw:
        if r["kind"] == "uncached" and r["ok"] and r["unit"] in units and units[r["unit"]].filtering == "none" \
                and units[r["unit"]].kind not in LOCAL_KINDS:
            zone_votes[r.get("zone") or ""][r["unit"], r["outcome"] in ("nxdomain", "nodata")] += 1
    nx_zones: set[str] = set()
    for z, c in zone_votes.items():
        per_unit: dict[str, bool] = {}
        for (uid, neg), n in c.items():
            per_unit[uid] = per_unit.get(uid, False) or (neg and n > 0)
        if per_unit and sum(per_unit.values()) / len(per_unit) >= 0.6:
            nx_zones.add(z)

    res_ = meta.get("result", {})
    dur = max(1.0, (res_.get("finished") or 0) - (res_.get("started") or 0))
    bucket = int(min(300, max(10, dur / 90)) // 10 * 10) or 10
    excluded = 0
    meta["_local"] = local
    by_min: dict[str, dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    by_qt: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    by_round: dict[str, dict[int, dict[str, list[float]]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    per_domain_ms: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    first_ip: dict[tuple[str, str], str] = {}
    race_pop: dict[str, dict[str, float]] = defaultdict(dict)
    # popular lookups asked after another address of the same operator had asked the name: where each went
    after_refs: dict[str, list[tuple[list[float], int]]] = defaultdict(list)
    race_after: dict[str, list[str]] = defaultdict(list)
    race_unc: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    http_ip: dict[tuple[str, str], str] = {}
    burst_ends: dict[tuple[str, int, int], list[tuple[float, float]]] = defaultdict(list)
    burst_size: Counter = Counter((r["unit"], r.get("round", 0), r["burst"]) for r in raw if r.get("burst"))
    for r in raw:
        u = units.get(r["unit"])
        if u is None:
            continue
        kind = r["kind"]
        if kind == "http-dns":
            if r.get("ans"):
                http_ip[(r["q"], u.uid)] = r["ans"][0]
            continue
        u.sent += 1
        if is_disturbed(r["t"]):
            u.excluded += 1
            excluded += 1
            continue
        if in_spike(r["t"], r["ms"]):
            u.spike_set_aside += 1
            u.excluded += 1
            excluded += 1
            continue
        out = r["outcome"]
        ok = r["ok"]
        if kind in ("popular", "repeat", "fresh") and r["q"] in dead:
            continue
        if r.get("retry"):
            u.retries += 1
        if not ok and out == "eof" and not r.get("retry") and kind != "fresh" \
                and u.protocol in ("doh", "dot", "tcp", "doh3", "doq"):
            # 1.1.x did not retry a dropped connection. A real client reconnects and asks again, so this is
            # a reconnect cost, not a wrong answer. Counted and shown, kept out of the success share.
            u.drops += 1
            continue
        qt = r.get("qt", "A")
        if kind == "uncached":
            if ok and out in ("nxdomain", "nodata"):
                verdict = "correct"
            elif ok and out == "answer":
                verdict = "hijack" if (r.get("zone") or "") in nx_zones else "correct"
            elif ok and out == "sinkhole":
                verdict = "blocked"
            else:
                verdict = "fail"
        else:
            if ok and (out == "answer" or (out == "nodata" and qt != "A")):
                verdict = "correct"
            elif ok and out == "sinkhole":
                verdict = "blocked"
            elif ok and out in ("nxdomain", "nodata", "refused"):
                verdict = "blocked" if (u.filtering != "none" or u.kind in LOCAL_KINDS) else "wrong"
            else:
                verdict = "fail"
        if verdict == "correct":
            u.correct += 1
            u.resent_judged += 1 if r.get("resent") else 0
        elif verdict == "blocked":
            u.blocked += 1
        elif verdict == "wrong":
            u.wrong_nx += 1
            u.failures += 1
            u.failure_kinds[f"{out.upper()} for a name that exists"] += 1
        elif verdict == "hijack":
            u.hijack += 1
            u.failures += 1
            u.failure_kinds["answered a name that does not exist"] += 1
        else:
            u.failures += 1
            # an answer with an error code (a DNS REFUSED, say) is not a connection failure
            u.failure_kinds[f"{out.upper()} answer" if ok else _failure_words(out)] += 1
        if r.get("tc"):
            u.tc += 1
        if r.get("hv"):
            u.http_versions[r["hv"]] += 1
        if kind in ("popular", "repeat", "uncached") and ok:
            u.reconnect_base += 1
            if r.get("reconn") and u.protocol not in ("udp", "tcp"):
                u.reconnects += 1
                if r.get("connect_ms") is not None:
                    u.connect_ms.append(r["connect_ms"])
        if verdict != "correct" or r["ms"] is None:
            continue
        ms = r["ms"]
        if kind == "fresh":
            u.fresh.append(ms)
            continue
        if r.get("reconn") and u.protocol not in ("udp", "tcp"):
            continue  # paid a handshake: counted under reconnects, kept out of reuse latency
        after = False
        if kind == "popular":
            by_qt[u.uid][qt].append(ms)
            u.popular.append(ms)
            u.popular_keys.append(f"{r['q']}|{qt}")
            u.popular_resent.append(bool(r.get("resent")))
            ok_ = op_key(u)
            after = bool(ok_) and first_asker.get((ok_, r["q"], qt), u.uid) != u.uid
            u.popular_after.append(after)
            per_domain_ms[r["q"]][u.uid].append(ms)
            if after:
                # where this sample went, so a shared-cache correction reaches every view of it
                after_refs[u.uid] += [(by_qt[u.uid][qt], len(by_qt[u.uid][qt]) - 1),
                                      (per_domain_ms[r["q"]][u.uid], len(per_domain_ms[r["q"]][u.uid]) - 1)]
                if u.uid not in race_pop[r["q"]]:
                    race_after[u.uid].append(r["q"])
            if r.get("burst"):
                burst_ends[u.uid, r.get("round", 0), r["burst"]].append((r["t"], r["t"] + ms / 1000.0))
            race_pop[r["q"]].setdefault(u.uid, ms)
            if r.get("ans") and qt in ("A", "AAAA") and (r["q"], u.uid) not in first_ip:
                first_ip[(r["q"], u.uid)] = r["ans"][0]
        elif kind == "repeat":
            u.cached.append(ms)
        elif kind == "uncached":
            u.uncached.append(ms)
            u.uncached_zones.append(r.get("zone") or "")
            u.uncached_resent.append(bool(r.get("resent")))
            race_unc[r.get("zone") or ""][u.uid].append(ms)
        by_min[u.uid][int(r["t"] // bucket) * bucket].append(ms)
        by_round[u.uid][r.get("round", 0)][kind].append(ms)
        if after:
            bm, br = by_min[u.uid][int(r["t"] // bucket) * bucket], by_round[u.uid][r.get("round", 0)][kind]
            after_refs[u.uid] += [(bm, len(bm) - 1), (br, len(br) - 1)]

    # A page is ready only when its last lookup is: how long a burst took from its first send to its last
    # answer. Only bursts whose lookups were all answered and timed count.
    for key_, ends in sorted(burst_ends.items()):
        if len(ends) == burst_size[key_]:
            units[key_[0]].bursts.append((max(e for _, e in ends) - min(t for t, _ in ends)) * 1000.0)

    # ---- probes
    connect: dict[str, list[float]] = defaultdict(list)
    https: dict[tuple[str, str], list[tuple[float, int]]] = defaultdict(list)
    asn: dict[str, tuple[str, str]] = {}
    agh: dict[str, dict] = {}
    events = []
    for p in probes:
        t = p.get("type")
        if t == "connect" and p.get("ms") is not None:
            connect[p["ip"]].append(p["ms"])
        elif t == "http":
            if p.get("ms") is not None:
                https[(p["host"], p["ip"])].append((p["ms"], p.get("status")))
        elif t == "asn":
            asn[p["ip"]] = (p.get("asn", ""), p.get("as_name", ""))
        elif t == "agh":
            agh[p["q"]] = p
        elif t == "event":
            events.append(p)
    ip_rtt = {ip: min(v) for ip, v in connect.items() if v}

    # ---- answer quality
    steered = set(meta["plan"].get("steered_sets", []))
    dom_set = {}
    for r in raw:
        if r["kind"] == "popular":
            dom_set[r["q"]] = r.get("set", "")
    answer_rows = []
    per_dom: dict[str, dict[str, float]] = defaultdict(dict)
    for (q, uid), ip in first_ip.items():
        if dom_set.get(q) in steered and ip in ip_rtt:
            per_dom[q][uid] = ip_rtt[ip]
    unit_excess: dict[str, list[float]] = defaultdict(list)
    for q, m in per_dom.items():
        if len(m) < 2:
            continue
        best = min(m.values())
        for uid, v in m.items():
            unit_excess[uid].append(v - best)
            answer_rows.append((q, uid, first_ip[(q, uid)], v, best, asn.get(first_ip[(q, uid)], ("", ""))[1]))
    as_counts: dict[str, Counter] = defaultdict(Counter)
    for (_q, uid), ip in first_ip.items():
        if ip in asn and asn[ip][1]:
            as_counts[uid][asn[ip][1].split(",")[0]] += 1

    http_rows = []
    unit_http: dict[str, list[float]] = defaultdict(list)
    for (host, uid), ip in http_ip.items():
        s = https.get((host, ip))
        if s:
            best = min(s, key=lambda x: x[0])
            unit_http[uid].append(best[0])
            http_rows.append((host, uid, ip, best[0], best[1]))

    # ---- shared caches: an operator's addresses and protocols may answer from one cache, so a lookup asked
    # after another of its addresses had asked the same name can be faster than it would be on its own. That
    # flatters an operator tested at several addresses against one tested at one. Measured in every test:
    # when its lookups asked first are slower than those asked after, beyond the 95% range and by more
    # than 1 ms, the later lookups get the difference added back, so every operator is judged cold-for-cold.
    operator_cache = []
    groups: dict[str, list[UnitResult]] = defaultdict(list)
    for u in units.values():
        if op_key(u):
            groups[op_key(u)].append(u)
    for key, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        cold = [ms for u in members for ms, after in zip(u.popular, u.popular_after, strict=False) if not after]
        warm = [ms for u in members for ms, after in zip(u.popular, u.popular_after, strict=False) if after]
        entry = {"operator": members[0].operator or key, "units": [u.uid for u in members],
                 "first": len(cold), "after": len(warm), "effect_ms": None, "ci": [None, None], "adjusted": False}
        if len(cold) >= 20 and len(warm) >= 20:
            effect = median(cold) - median(warm)  # type: ignore[operator]
            lo, hi = bootstrap_ci(lambda a, b: median(a) - median(b), [cold, warm])
            entry.update(effect_ms=round(effect, 2), ci=[lo, hi])
            if lo is not None and lo > 0 and effect > 1.0:
                entry["adjusted"] = True
                for u in members:
                    u.popular = [ms + effect if after else ms for ms, after in zip(u.popular, u.popular_after, strict=False)]
                    u.sibling_adjust_ms = round(effect, 2)
                    # the same samples in the per-type, per-name, timeline and round views, and the race
                    for lst, i in after_refs.get(u.uid, []):
                        lst[i] += effect
                    for q in race_after.get(u.uid, []):
                        race_pop[q][u.uid] += effect
        operator_cache.append(entry)

    # ---- per unit summary
    for u in units.values():
        n = u.correct + u.failures
        if n:
            u.success = u.correct / n
            u.success_lo = wilson(u.correct, n)[0]
        pm, um = median(u.popular), median(u.uncached)
        if pm is not None:
            if um is not None:
                u.everyday = wp * pm + wu * um
            else:
                u.everyday = pm
        ex = unit_excess.get(u.uid, [])
        if len(ex) >= 5:
            # Mean, not median: the median hid the one name in seven that pointed ~28 ms farther away.
            u.answer_excess = mean(ex)
            u.answer_near_best = sum(1 for e in ex if e <= 5) / len(ex)
            u.answer_far = 1 - u.answer_near_best
            u.answer_domains = len(ex)
        hs = unit_http.get(u.uid, [])
        if hs:
            u.https_ttfb = median(hs)
            u.https_sites = len(hs)
        u.as_top = as_counts.get(u.uid, Counter()).most_common(3)
        u.by_qtype = {t: median(v) for t, v in by_qt.get(u.uid, {}).items() if v}
        u.timeline = sorted((m, median(v)) for m, v in by_min.get(u.uid, {}).items())
        for rnd, kinds in sorted(by_round.get(u.uid, {}).items()):
            p_, c_ = median(kinds.get("popular", [])), median(kinds.get("uncached", []))
            if p_ is not None:
                u.rounds.append((rnd, wp * p_ + wu * c_ if c_ is not None else p_))
    rules.judge(list(units.values()), wp=wp, wu=wu, fail_ms=fail_ms, retry_ms=retry_ms, answer_w=answer_w,
                connection_share=connection_share,
                excess={q: {uid: v - min(m.values()) for uid, v in m.items()} for q, m in per_dom.items() if len(m) >= 2})

    for u in units.values():
        n = u.correct + u.failures
        # eligibility
        # A server the test stopped (unreachable, not offered, failing, rate-limited or certain to miss the
        # reliability floor) is not ranked: the test already judged it unfit, and its lookups usually stop
        # early, so they cover less of the test than the others'. The reason the test gave is the reason shown.
        if u.disabled:
            u.why_not = u.disabled
        elif u.hijack:
            u.why_not = (f"Gave an address for {count(u.hijack, 'domain')} that {'does' if u.hijack == 1 else 'do'} not exist, "
                         "where other servers reported no such domain (NXDOMAIN). This server rewrites missing-domain answers.")
        elif n < min_samples:
            u.why_not = f"Only {count(n, 'lookup')} could be judged. Ranking needs at least {min_samples}."
        elif u.everyday is None:
            u.why_not = "No correct answers to time."
        elif u.success is not None and u.success < floor:
            u.why_not = (f"Answered {u.success:.1%} of lookups correctly, below the {floor:.0%} needed to rank "
                         f"(95% range {u.success_lo:.1%} to {wilson(u.correct, n)[1]:.1%}).")
        else:
            u.eligible = True

    # 1.2.0 router tiers answer from the router's own cache, so they are a reference line, not a candidate.
    for u in units.values():
        u.reference = u.kind == "router"
    ranked = sorted([u for u in units.values() if u.eligible and not u.reference], key=lambda x: x.score)
    references = sorted([u for u in units.values() if u.eligible and u.reference], key=lambda x: x.score)
    for i, u in enumerate(ranked, 1):
        u.rank = i
    if ranked:
        # Tied with the fastest: the test cannot tell them apart (the 95% range of their difference includes
        # zero), or the difference is too small to notice in use (below notice_ms, or below 5% of the fastest
        # score). A long test can make a 1 ms difference statistically certain, but nobody notices 1 ms.
        margin = notice_margin(ranked[0].score, notice_ms)
        for u in ranked:
            u.behind = rules.difference(u, ranked[0])
            u.tied_best = u is ranked[0] or rules.tied(u, ranked[0], margin)

    # ---- router internals
    router = {}
    ra = next((u for u in units.values() if u.resolver_id == "router-adguard"), None)
    rs = next((u for u in units.values() if u.resolver_id == "router-smartdns"), None)
    if ra and rs and median(ra.popular) is not None and median(rs.popular) is not None:
        router["adguard_cost_popular_ms"] = median(ra.popular) - median(rs.popular)
        if median(ra.uncached) is not None and median(rs.uncached) is not None:
            router["adguard_cost_uncached_ms"] = median(ra.uncached) - median(rs.uncached)
    if agh and ra:
        overhead, inside, cached = [], [], 0
        for r in raw:
            if r["unit"] == ra.uid and r["kind"] == "uncached" and r["ok"] and r["ms"] is not None:
                e = agh.get(r["q"].rstrip("."))
                if e and e.get("elapsed_ms") is not None:
                    inside.append(e["elapsed_ms"])
                    overhead.append(r["ms"] - e["elapsed_ms"])
                    cached += 1 if e.get("cached") else 0
        if inside:
            router["agh_inside_uncached_ms"] = median(inside)
            router["client_minus_agh_ms"] = median(overhead)
            router["agh_matched"] = len(inside)
            router["agh_cached"] = cached

    per_domain = {q: {uid: median(v) for uid, v in m.items()} for q, m in per_domain_ms.items()}
    domain_counts = {"tested": len(all_names), "exist": len(exists), "dead": len(dead), "unstable": len(unstable)}
    race_answer = {q: dict(m) for q, m in per_dom.items()}
    meta["_bucket_s"] = bucket
    probe_counts = {"connect_ips": len(ip_rtt), "https_pairs": len(https), "asn": len(asn), "agh": len(agh)}
    return Analysis(meta, list(units.values()), ranked, references, sorted(dead - unstable), domain_counts, excluded, router,
                    (wp, wu), per_domain, answer_rows, http_rows, events, probe_counts, sorted(unstable),
                    {q: dict(m) for q, m in race_pop.items()},
                    {z: {k: list(v) for k, v in m.items()} for z, m in race_unc.items()}, race_answer, fail_ms,
                    local, operator_cache, scoring_of(an), dead_names(raw),
                    _ping_series(probes, bucket), bucket, {r["q"]: r.get("set", "") for r in raw if r["kind"] == "popular"})
