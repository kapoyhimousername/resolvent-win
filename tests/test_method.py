"""How tests are measured and scored since 2.1.0: the same questions for every server, lookups in bursts, packet
loss of the local network, and a score whose parts add up."""
from __future__ import annotations

import json
import random
from collections import Counter

from resolvent import analyze, config, plan, scoring
from tests.test_shared_cache import unit


def _plan(profile="standard", protocols=("udp", "doh")):
    cfg = config.load_defaults()
    ch = plan.Choices(resolvers=["cloudflare", "google", "quad9"], protocols=list(protocols))
    return cfg, plan.build(cfg, cfg.profiles[profile], ch, network_dns=[], bootstrap={}, seed=5)


def test_every_server_gets_the_same_zones_names_and_bursts():
    for profile in ("quick", "standard", "thorough", "overnight"):
        cfg, p = _plan(profile)
        for rnd in p.rounds:
            zones = {json.dumps(sorted(Counter(t.zone for t in ts if t.kind == "uncached").items())) for ts in rnd.values()}
            names = {json.dumps(sorted((t.qname, t.rdtype, t.burst) for t in ts if t.kind == "popular")) for ts in rnd.values()}
            assert len(zones) == 1 and len(names) == 1, profile
        if profile in ("quick", "standard", "thorough"):
            counts = Counter(t.zone for t in next(iter(p.rounds[0].values())) if t.kind == "uncached")
            assert len(counts) == len(cfg.zones) and len(set(counts.values())) == 1, (profile, counts)


def test_a_burst_stays_together_in_the_queue_and_about_half_the_names_are_in_one():
    _, p = _plan()
    for ts in p.rounds[0].values():
        runs, last = [], 0
        for t in ts:
            if t.burst and t.burst != last:
                runs.append(t.burst)
            last = t.burst
        assert len(runs) == len(set(runs))                       # each burst is one unbroken stretch
        sizes = Counter(t.burst for t in ts if t.burst)
        assert set(sizes.values()) == {plan.BURST_SIZE}
        common = sum(1 for t in ts if t.kind == "popular")
        assert 0.4 < sum(sizes.values()) / common <= 0.5


def _write(d, rows, units, analysis=None, probes=()):
    cfg = config.load_defaults()
    meta = {"format": 2, "method": plan.METHOD, "version": "test", "profile": "standard", "profile_title": "Standard",
            "choices": {}, "time_of_day": "off-peak", "network": None, "analysis": dict(cfg.analysis, **(analysis or {})),
            "budget": {"udp_retry_s": 1.0}, "plan": {"units": units, "skipped": [], "steered_sets": []},
            "result": {"started": 1000.0, "finished": max(r["t"] for r in rows) + 1}}
    d.mkdir(parents=True, exist_ok=True)
    (d / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    (d / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    (d / "probes.jsonl").write_text("\n".join(json.dumps(p) for p in probes), encoding="utf-8")
    return analyze.analyze(d)


def _row(t, uid, q, ms, kind="popular", **more):
    return {"t": t, "round": 0, "unit": uid, "kind": kind, "q": q, "qt": "A", "set": "global", "zone": "", "ok": True,
            "ms": ms, "outcome": "answer", "ans": [], "ttl": 60, **more}


A, B = "a@192.0.2.1/udp", "b@192.0.2.2/udp"
UNITS = [unit(A, "OpA", "192.0.2.1", "udp"), unit(B, "OpB", "192.0.2.2", "udp")]


def test_names_that_are_slow_for_everyone_do_not_hide_a_real_difference(tmp_path):
    """B is 8 ms slower on every name. The names differ by up to 200 ms, so ranges per server overlap widely."""
    rng, rows, t = random.Random(2), [], 1000.0
    for i in range(160):
        base = rng.choice([15, 25, 60, 215])
        for uid, extra in ((A, 0), (B, 8)):
            t += 0.5
            rows.append(_row(t, uid, f"n{i}.example", base + extra + rng.uniform(-3, 3)))
    a = _write(tmp_path / "r", rows, UNITS)
    first, second = a.ranked
    assert first.uid == A and second.score_ci[0] < first.score_ci[1]      # the old rule: tied
    assert not second.tied_best
    d = scoring.difference(second, first)
    assert d is not None and 6 < d[0] < 10 and d[1] > 4 and d[2] < 12


def test_two_equal_servers_are_tied(tmp_path):
    rng, rows, t = random.Random(4), [], 1000.0
    for i in range(160):
        base = rng.choice([15, 25, 60, 215])
        for uid in (A, B):
            t += 0.5
            rows.append(_row(t, uid, f"n{i}.example", base + rng.uniform(-6, 6)))
    assert all(u.tied_best for u in _write(tmp_path / "r", rows, UNITS).ranked)


def test_a_resent_lookup_costs_its_whole_wait_and_the_parts_add_up(tmp_path):
    rows, t = [], 1000.0
    for i in range(200):
        for uid in (A, B):
            t += 5.0
            again = uid == B and i % 40 == 0      # 5 of 200: 2.5% of lookups wait 1 second
            rows.append(_row(t, uid, f"n{i}.example", 1020.0 if again else 20.0, **({"resent": True} if again else {})))
    a = _write(tmp_path / "r", rows, UNITS)
    b = next(u for u in a.units if u.uid == B)
    assert b.resent_judged == 5 and abs(b.resent_cost - 25.0) < 1e-9 and abs(b.expected - 20.0) < 1e-9
    assert abs(b.score - (b.expected + b.resent_cost + b.fail_cost + b.fresh_cost + b.answer_cost)) < 1e-9


def test_new_connections_add_their_share_to_encrypted_servers_only(tmp_path):
    doh = "a@192.0.2.1/doh"
    units = [UNITS[1], unit(doh, "OpA", "192.0.2.1", "doh")]
    rows, t = [], 1000.0
    for i in range(100):
        for uid in (B, doh):
            t += 0.5
            rows.append(_row(t, uid, f"n{i}.example", 20.0))
    rows += [_row(t + i, doh, f"n{i}.example", 120.0, kind="fresh") for i in range(6)]
    a = _write(tmp_path / "r", rows, units, {"connection_share": 0.2})
    by = {u.uid: u for u in a.units}
    assert abs(by[doh].fresh_extra - 100.0) < 1e-9 and abs(by[doh].score - 40.0) < 1e-6 and by[B].fresh_cost == 0.0
    a = _write(tmp_path / "r0", rows, units, {"connection_share": 0.0})
    assert abs(next(u for u in a.units if u.uid == doh).score - 20.0) < 1e-6


def test_a_missing_name_gives_no_advantage(tmp_path):
    """B fails to answer in time exactly the slow names. Its lookup time must not look better for it."""
    rows, t = [], 1000.0
    for i in range(100):
        slow = i % 10 == 0
        for uid in (A, B):
            t += 5
            if uid == B and slow:
                rows.append(dict(_row(t, uid, f"n{i}.example", None), ok=False, outcome="timeout"))
            else:
                rows.append(_row(t, uid, f"n{i}.example", 300.0 if slow else 20.0))
    a = _write(tmp_path / "r", rows, UNITS, {"reliability_floor": 0.5})
    by = {u.uid: u for u in a.units}
    assert abs(by[A].expected - by[B].expected) < 1e-6 and by[B].fail_cost == 100.0


def test_loss_that_hits_many_providers_at_once_is_set_aside_and_one_providers_loss_is_not(tmp_path):
    units = [unit(f"r{k}@192.0.2.{k}/udp", f"Op{k}", f"192.0.2.{k}", "udp") for k in range(1, 7)]
    rows = []
    for i in range(300):
        for k, u in enumerate(units):
            t = 1000.0 + i * 2 + k * 0.3
            hit = i == 150 or (k == 0 and i % 25 == 0)        # everyone at once, and provider 1 on its own
            rows.append(_row(t, u["uid"], f"n{i}.example", 1020.0 if hit else 20.0, **({"resent": True} if hit else {})))
    a = _write(tmp_path / "r", rows, units)
    assert a.local["loss_bursts"] == 1 and len(a.local["loss_windows"]) == 1
    by = {u.uid: u for u in a.units}
    assert by["r2@192.0.2.2/udp"].resent_cost == 0.0 and by["r2@192.0.2.2/udp"].spike_set_aside >= 1
    assert by["r1@192.0.2.1/udp"].resent_judged >= 11


def test_a_burst_is_as_long_as_its_last_answer(tmp_path):
    rows, t = [], 1000.0
    for b in range(1, 5):
        for uid in (A, B):
            t += 10
            rows += [_row(t, uid, f"n{b}-{i}.example", 20.0 + 5 * i, burst=b) for i in range(8)]
    a = _write(tmp_path / "r", rows, UNITS)
    assert [round(x) for x in a.units[0].bursts] == [55] * 4


def test_a_server_with_too_few_measured_answers_gets_no_bonus():
    from resolvent import analyze, scoring

    def unit(uid: str, excess: float | None):
        u = analyze.UnitResult(uid, uid, uid, uid, uid, "public", "none", None, "udp", "192.0.2.1", "")
        for i in range(30):
            u.popular.append(20.0 + i % 3)
            u.popular_keys.append(f"n{i}|A")
            u.popular_resent.append(False)
        u.correct, u.answer_excess = 30, excess
        return u

    far, near, unknown = unit("far", 12.0), unit("near", 4.0), unit("unknown", None)
    excess = {f"n{i}": {"far": 12.0, "near": 4.0} for i in range(8)}
    scoring.judge([far, near, unknown], wp=0.8, wu=0.2, fail_ms=1000, retry_ms=1000, answer_w=3, connection_share=0.2, excess=excess)
    assert (far.answer_cost, near.answer_cost, unknown.answer_cost) == (36.0, 12.0, 24.0)
    assert unknown.score_ci[0] is not None and unknown.score_ci[0] > near.score
