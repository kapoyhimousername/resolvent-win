"""The judging rules carried over from Resolvent 1.2.0: back-off, the race simulation, the retry after a
dropped connection, and the statistics helpers."""

from __future__ import annotations

from resolvent import transports
from resolvent.pacing import Backoff, Bucket, Interval
from resolvent.plan import Task, Unit
from resolvent.race import Race, clearly_better
from resolvent.runner import Runner, UnitState
from resolvent.scoring import _clip
from resolvent.stats import mean, median, median_gap_ci, percentile, wilson


def test_one_dead_name_does_not_pause_a_unit_and_three_real_errors_do():
    b = Backoff(0.05, 30, 10, 60, min_bad=3)
    for _ in range(11):
        b.record("answer")
    assert not b.record("servfail")
    assert not b.record("servfail", excused=True)
    b.record("timeout")
    assert b.record("timeout")


def test_race_finds_a_faster_member_and_ignores_one_that_never_wins():
    pop = {f"n{i}": {"A": 10 + (i % 3), "B": 20 + (i % 5), "C": 40.0, "D": 8 + (i % 2)} for i in range(60)}
    unc = {"z": {u: [50.0 + k for k in range(10)] for u in "ABCD"}}
    ans = {f"n{i}": {"A": 1.0, "B": 1.0, "C": 1.0, "D": 1.0} for i in range(30)}
    r = Race(pop, unc, ans, (0.8, 0.2))
    d = r.compare(["A", "B", "C"], ["A", "B"])
    assert d is not None and abs(d.diff) < 0.01
    d = r.compare(["A", "B", "C"], ["A", "B", "D"])
    # 2 ms faster beyond the uncertainty: a real gain, but below the 3 ms worth noticing (notice_ms)
    assert d is not None and d.diff < -1 and clearly_better(d, r.stats(["A", "B", "C"]).expected, notice_ms=1.0)
    assert not clearly_better(d, r.stats(["A", "B", "C"]).expected)
    assert abs(r.stats(["A", "D"]).wins["D"] - 1.0) < 1e-9


class _Drop(transports.Transport):
    protocol = "doh"

    def __init__(self):
        super().__init__("127.0.0.1", 443, host="x", path="/", timeout=1)
        self.n = 0
        self.closed = 0

    async def query(self, qname, rdtype="A"):
        self.n += 1
        if self.n == 1:
            return transports.QResult(False, None, error="eof", detail="RemoteProtocolError")
        return transports.QResult(False, 5.0, error="timeout")

    async def close(self):
        self.closed += 1


async def test_a_dropped_connection_is_retried_once_and_marked_as_a_reconnect():
    class R:  # just enough of a Runner for _execute
        budget = type("B", (), {"backoff_pause_s": 1, "backoff_error_ratio": 0.05, "backoff_window_s": 30,
                                "query_timeout_s": 1.5})()
        cfg = type("C", (), {"analysis": {"reliability_floor": 0.98}})()
        counts = {"queries": 0, "errors": 0}
        repeat_names: set = set()
        disturbed: list = []
        offline_since = None
        lost: list = []
        answered_by_hour: dict = {}
        name_fail: dict = {}
        name_ok: set = set()
        recs: list = []

        def record_query(self, us, task, res, t):
            self.recs.append(res)

        def _network_check(self):
            pass

        def _feed_lanes(self, *a):
            pass

        def event(self, *a, **k):
            pass

    for n in ("_execute", "_excused", "_early_verdict", "_bounded", "_close", "_reset", "_hard_limit"):
        setattr(R, n, getattr(Runner, n))
    u = Unit("x@127.0.0.1/doh", "x", "X", "OpX", "public", "none", None, "doh", "127.0.0.1", 443, "x", "/", False)
    tr = _Drop()
    us = UnitState(u, tr, Bucket(1), Interval(1), Backoff(0.05, 30, 10, 1))
    us.inflight = 1
    rr = R()
    await rr._execute(us, Task("popular", "example.com"))
    res = rr.recs[-1]
    assert tr.n == 2 and tr.closed == 1
    assert res.reconnected and res.extra.get("retry") == "eof" and us.retries == 1


def test_statistics_helpers():
    assert median([3.0, 1.0, 2.0]) == 2.0 and median([]) is None
    assert percentile([1.0, 2.0, 3.0, 4.0], 50) == 2.5
    xs = [10.0] * 99 + [5000.0]
    assert mean(_clip(xs)) < 70     # one stray multi-second sample does not dominate
    lo, hi = wilson(98, 100)
    assert lo is not None and hi is not None and lo < 0.98 < hi
    assert median_gap_ci([], [1.0]) == (None, None)


def test_the_range_of_a_difference_of_medians_is_the_one_of_whole_drawn_lists():
    """median_gap_ci draws only the places of the medians. Drawing the whole lists takes 100 times as long and has to
    give the same range. The seed must not matter, because a correction of scores hangs on the lower end."""
    import random

    r = random.Random(5)
    for n, m in ((70, 280), (69, 281), (20, 21), (2, 1)):
        a, b = [r.lognormvariate(3, 0.5) for _ in range(n)], [r.lognormvariate(2.8, 0.5) for _ in range(m)]
        slow = [median(r.choices(a, k=n)) - median(r.choices(b, k=m)) for _ in range(20000)]
        for seed in (1, 2):
            fast = median_gap_ci(a, b, seed=seed)
            for p, got in zip((2.5, 97.5), fast, strict=True):
                near = percentile(slow, max(0, p - 0.6)), percentile(slow, min(100, p + 0.6))
                assert near[0] <= got <= near[1], (n, m, p, got, near)


def test_device_choices_different_companies_and_same_company():
    """Different companies (the default) spreads the two slots over two operators. Same company takes the
    best operator's servers at different addresses, best first."""
    from types import SimpleNamespace as U

    from resolvent import recommend

    ranked = [U(uid="cf@1.1.1.1/udp", resolver_id="cf", operator="Cloudflare", ip="1.1.1.1"),
              U(uid="cf-alt@1.0.0.1/udp", resolver_id="cf-alt", operator="Cloudflare", ip="1.0.0.1"),
              U(uid="g@8.8.8.8/udp", resolver_id="g", operator="Google", ip="8.8.8.8"),
              U(uid="q@9.9.9.9/udp", resolver_id="q", operator="Quad9", ip="9.9.9.9")]
    diff = recommend._pick(ranked, 2, 2)
    assert [p.operator for p in diff] == ["Cloudflare", "Google"]
    same = recommend._same_company(ranked, 2)
    assert [p.uid for p in same] == ["cf@1.1.1.1/udp", "cf-alt@1.0.0.1/udp"]
    assert recommend._same_company(ranked[2:], 2)[0].operator == "Google"
    assert len(recommend._same_company(ranked[2:], 2)) == 1      # Google has one address here: one server only


def test_a_network_dns_server_that_is_also_listed_is_tested_once():
    """A router can hand out a public resolver (for example 1.1.1.1). It is then tested once, as Cloudflare."""
    from resolvent import config, plan

    cfg = config.load_defaults()
    prof = cfg.profiles["quick"]
    ch = plan.Choices(resolvers=["network-default", "cloudflare"], protocols=["udp"], family="ipv4",
                      budget="household", domain_sets=[])
    p = plan.build(cfg, prof, ch, network_dns=["1.1.1.1", "192.168.254.1"], bootstrap={}, seed=1)
    uids = [u.uid for u in p.units]
    assert "cloudflare@1.1.1.1/udp" in uids
    assert "network-default@1.1.1.1/udp" not in uids
    assert "network-default@192.168.254.1/udp" in uids             # the other server is still the baseline
    only = plan.build(cfg, prof, ch, network_dns=["1.1.1.1"], bootstrap={}, seed=1)
    assert [u.uid for u in only.units] == ["cloudflare@1.1.1.1/udp"]
    assert any("1.1.1.1 (Cloudflare)" in s.reason for s in only.skipped)
    # the PLDT Deco case: AdGuard DNS servers handed out that are not in the list stay as the baseline
    p2 = plan.build(cfg, prof, ch, network_dns=["94.140.14.49", "94.140.14.59"], bootstrap={}, seed=1)
    assert [u.uid for u in p2.units if u.kind == "network"] == ["network-default@94.140.14.49/udp"]


def test_protocol_names_in_device_advice_are_written_the_usual_way():
    """A real Windows report said "This device takes dot, and this run tested udp"."""
    from resolvent import recommend

    assert recommend._protocol_list({"dot"}) == "DoT"
    assert recommend._protocol_list({"doh", "udp"}) == "UDP and DoH"
    assert recommend._protocol_list({"doh3", "dot", "udp"}) == "UDP, DoT, and DoH3"
    assert recommend._protocol_list(set()) == ""


def test_decide_lists_resolvers_by_how_often_they_tied_with_the_best(tmp_path, monkeypatch):
    """The Decide view titles the list "how often each resolver was tied with the best" and shows the first
    12, so the list must run from most ties to fewest (it once ran by mean score: 3, 3, 1, 2, 1, 2 of 5)."""
    import json as _json

    from resolvent import decide
    from resolvent.gui import sampledata

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    made = sampledata.write()
    sums = [_json.loads((tmp_path / "reports" / "runs" / r / "summary.json").read_text(encoding="utf-8")) for r in made]
    tally = decide.decision(sums)[0]["tally"]
    ties = [t["tied"] for t in tally]
    assert ties == sorted(ties, reverse=True), ties
    for a, b in zip(tally, tally[1:], strict=False):
        if a["tied"] == b["tied"] and a["mean_score"] is not None and b["mean_score"] is not None:
            assert a["mean_score"] <= b["mean_score"]
