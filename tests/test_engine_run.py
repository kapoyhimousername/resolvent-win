"""Whole tests against the fake network: plan, run, analyze, and report, over all six protocols."""

from __future__ import annotations

import asyncio
import csv
import json
import time

import pytest

from resolvent import config, decide, netcheck, plan, session, winnet
from tests.fakenet import MISSING_ZONE, OK_ZONE, Behavior
from tests.fakenet.servers import HOST

SNI = "dns.fakenet.test"
PROTOS = ["udp", "tcp", "dot", "doh", "doh3", "doq"]


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch, real_certs):
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("RESOLVENT_EXTRA_CA", str(real_certs.ca_path))

    async def all_fine(protocols, family):
        return netcheck.Checks()

    monkeypatch.setattr(session, "examine", all_fine)


def fake_config(endpoints: dict[str, object], *, zone: str = MISSING_ZONE.rstrip(".")) -> config.Config:
    defaults, _ = config.load_raw()
    raw = json.loads(json.dumps(defaults))
    resolvers = []
    for rid, ep in endpoints.items():
        resolvers.append({"id": rid, "name": rid.title(), "operator": rid, "kind": "public", "filtering": "none",
                          "default": True, "endpoint": [
                              {"protocol": p, "ips": [HOST], "port": getattr(ep, p),
                               **({"host": SNI} if p in config.ENCRYPTED else {})} for p in PROTOS]})
    raw["resolvers.toml"] = {"resolver": resolvers}
    raw["domains.toml"] = {"set": [{"id": "fake", "description": "fake names", "steered": False,
                                    "names": [f"n{i}.{OK_ZONE.rstrip('.')}" for i in range(12)]}]}
    raw["targets.toml"] = {"uncached_zone": [{"zone": zone, "operator": "fake", "expect": "nxdomain"}]}
    main = raw["resolvent.toml"]
    main["settings"]["bootstrap_doh"] = []
    main["settings"]["asn_labels"] = False
    main["analysis"]["min_samples"] = 10
    # These tests last a few seconds, and a build computer can pause for longer than the app allows. The rule for that
    # has a test of its own below.
    main["analysis"]["lag_limit_ms"] = 1000.0
    main["budget"]["household"].update(total_qps=200.0, per_unit_qps=40.0, fresh_connection_min_interval_s=0.2,
                                       query_timeout_s=1.5, udp_retry_s=0.5, backoff_min_samples=200,
                                       per_zone_uncached_qps=100.0)
    main["profile"]["tiny"] = {"title": "Tiny", "sample_names": 0, "repeats": 4, "uncached": 6,
                               "fresh_connections": 1, "rounds": 1, "round_interval_min": 0.0,
                               "answer_quality": False, "http_probes": False, "http_light_only": True}
    return config.parse(raw)


def fake_snapshot() -> winnet.Snapshot:
    ad = winnet.Adapter(0, "test", "Test", "test adapter", 6, "ethernet", True, "", ["192.0.2.10"])
    return winnet.Snapshot(True, ad, [ad], True, False, gateway="192.0.2.1", dns=["192.0.2.53"])


async def always_online() -> bool:
    return True


async def run_once(cfg: config.Config, ping=None, protocols=PROTOS, online=always_online):
    choices = plan.Choices([r.id for r in cfg.resolvers], list(protocols), "ipv4", "household")
    prepared = await session.prepare(cfg, "tiny", choices, None, fake_snapshot(), seed=7, network_dns=[])
    events: list[dict] = []
    s = session.Session(cfg, prepared, emit=events.append, ping=ping or (lambda ip: 1.0), online=online)
    summary = await s.run()
    return s, summary, events


async def test_lookups_around_a_pause_of_the_pc_are_set_aside_for_every_server(fake_resolver):
    import time

    cfg = fake_config({"a": await fake_resolver(Behavior(delay_ms=2)), "b": await fake_resolver(Behavior(delay_ms=30))})
    cfg.analysis["lag_limit_ms"] = 200.0

    async def pause():
        await asyncio.sleep(1.5)
        time.sleep(0.5)         # nothing runs in this process, as when Windows is busy

    task = asyncio.create_task(pause())
    s, summary, _ = await run_once(cfg, protocols=("udp", "doh"))
    await task
    assert summary["local"]["lag_events"] >= 1 and "the PC was busy or asleep" in summary["excluded_note"]
    judged = sum(u["correct"] for u in summary["units"])
    assert 0 < judged < sum(u["sent"] for u in summary["units"])
    assert all(u["failures"] == 0 for u in summary["units"]), "a pause of the PC is no fault of a server"


async def test_full_run_over_all_protocols_ranks_the_fast_resolver_first(fake_resolver):
    fast = await fake_resolver(Behavior(delay_ms=2))
    slow = await fake_resolver(Behavior(delay_ms=60))
    cfg = fake_config({"fast": fast, "slow": slow})
    s, summary, events = await run_once(cfg)
    units = {(u["resolver_id"], u["protocol"]): u for u in summary["units"]}
    assert len(units) == 12                                   # 2 resolvers x 6 protocols
    print({e["what"]: e.get("detail") for e in events if e["type"] == "event"})
    print(summary["events"])
    for p in PROTOS:
        f, sl = units[("fast", p)], units[("slow", p)]
        assert f["eligible"], (p, f["why_not"])
        assert sl["eligible"], (p, sl["why_not"])
        assert f["score"] < sl["score"], p
        assert f["success"] == 1.0
    best = [u for u in summary["units"] if u["rank"] == 1][0]
    assert best["resolver_id"] == "fast"
    for name in ("run.json", "raw.jsonl", "probes.jsonl", "summary.json", "results.csv", "summary.txt"):
        assert (s.outdir / name).exists(), name
    rows = list(csv.DictReader(open(s.outdir / "results.csv", encoding="utf-8-sig")))
    assert len(rows) == 12
    kinds = {e["type"] for e in events}
    assert {"started", "finished", "progress"} <= kinds
    raw = [json.loads(line) for line in open(s.outdir / "raw.jsonl", encoding="utf-8")]
    assert {r["qt"] for r in raw if r["kind"] == "popular"} <= {"A", "AAAA", "HTTPS"}
    assert any(r["qt"] == "AAAA" for r in raw if r["kind"] == "popular")


async def test_nxdomain_rewrite_is_flagged_only_against_consensus(fake_resolver):
    good1 = await fake_resolver()
    good2 = await fake_resolver()
    liar = await fake_resolver(Behavior(rewrite_missing_to="198.51.100.7"))
    cfg = fake_config({"good1": good1, "good2": good2, "liar": liar})
    _, summary, _ = await run_once(cfg, protocols=["udp"])
    units = {u["resolver_id"]: u for u in summary["units"]}
    assert units["liar"]["hijack"] > 0 and not units["liar"]["eligible"]
    assert units["good1"]["hijack"] == 0 and units["good1"]["eligible"]


async def test_wildcard_zone_does_not_get_resolvers_flagged(fake_resolver):
    # Every resolver answers the "missing" names (as a zone with a wildcard would): nobody is flagged.
    a = await fake_resolver(Behavior(rewrite_missing_to="198.51.100.7"))
    b = await fake_resolver(Behavior(rewrite_missing_to="198.51.100.7"))
    cfg = fake_config({"a": a, "b": b})
    _, summary, _ = await run_once(cfg, protocols=["udp"])
    assert all(u["hijack"] == 0 and u["eligible"] for u in summary["units"])


async def test_unreliable_resolver_is_not_ranked(fake_resolver):
    good = await fake_resolver()
    flaky = await fake_resolver(Behavior(drop_rate=0.6, seed=3))
    cfg = fake_config({"good": good, "flaky": flaky})
    _, summary, _ = await run_once(cfg, protocols=["udp"])
    units = {u["resolver_id"]: u for u in summary["units"]}
    assert units["good"]["eligible"]
    assert not units["flaky"]["eligible"] and "needed to rank" in units["flaky"]["why_not"]
    assert units["flaky"]["resent"] > 0          # lost packets were sent a second time, as Windows does


async def test_gateway_ping_spikes_are_set_aside_for_every_resolver(fake_resolver):
    a = await fake_resolver(Behavior(delay_ms=5))
    b = await fake_resolver(Behavior(delay_ms=5))
    cfg = fake_config({"a": a, "b": b})
    t0 = time.time()

    def ping(_ip: str) -> float:
        return 250.0 if 1.0 <= time.time() - t0 <= 2.5 else 2.0

    cfg.profiles["tiny"].repeats = 10
    cfg.budgets["household"].total_qps = 30.0
    cfg.budgets["household"].per_unit_qps = 15.0
    _, summary, _ = await run_once(cfg, ping=ping, protocols=["udp", "tcp"])
    assert summary["local"]["spikes"] >= 1
    assert summary["local"]["ping_usual_ms"] == 2.0
    assert sum(u["spike_set_aside"] for u in summary["units"]) > 0


async def test_stop_mid_run_still_writes_partial_results(fake_resolver):
    a = await fake_resolver(Behavior(delay_ms=20))
    cfg = fake_config({"a": a})
    cfg.budgets["household"].total_qps = 5.0
    cfg.budgets["household"].per_unit_qps = 5.0
    choices = plan.Choices(["a"], ["udp"], "ipv4", "household")
    prepared = await session.prepare(cfg, "tiny", choices, None, fake_snapshot(), seed=7, network_dns=[])
    s = session.Session(cfg, prepared, ping=lambda ip: 1.0)
    task = asyncio.create_task(s.run())
    await asyncio.sleep(2.5)
    s.stop()
    summary = await asyncio.wait_for(task, 30)
    assert summary["stop_reason"] == "you stopped it"
    assert (s.outdir / "summary.json").exists()


async def test_runs_can_be_listed_compared_and_judged(fake_resolver):
    a = await fake_resolver()
    cfg = fake_config({"a": a})
    await run_once(cfg, protocols=["udp"])
    await run_once(cfg, protocols=["udp"])
    runs = decide.find_runs()
    assert len(runs) == 2
    sums = [decide.load_summary(r, cfg) for r in runs]
    c = decide.compare(sums)
    assert len(c["runs"]) == 2 and c["rows"][0]["uid"].startswith(f"a@{HOST}#")
    assert decide.decision(sums) == []    # tiny runs on an unidentified network do not count toward a decision


def test_decision_rule_needs_two_peak_and_two_off_peak_runs_on_two_days():
    def s(run_id, tod, day, tied=True):
        return {"run_id": run_id, "profile": "standard", "method": plan.METHOD, "time_of_day": tod, "network": {"id": "n1", "name": "Home"},
                "started": time.mktime(time.strptime(f"2026-12-{day:02d} 12", "%Y-%m-%d %H")),
                "units": [{"uid": "x@1.1.1.1/udp", "label": "X", "eligible": True, "tied_best": tied, "score": 20.0}]}
    three = [s("r1", "peak", 1), s("r2", "off-peak", 1), s("r3", "peak", 2)]
    d = decide.decision(three)[0]
    assert not d["ready"] and "1 more off-peak" in d["verdict"]
    four = three + [s("r4", "off-peak", 2)]
    d = decide.decision(four)[0]
    assert d["ready"] and d["picks"] == ["x@1.1.1.1/udp"]
    # measured the way of 2.0.0: shown and compared, not added to newer tests
    old = dict(s("r0", "peak", 1))
    old.pop("method")
    assert decide.not_counted_why(old) == "method" and decide.decision([old]) == []


async def test_router_that_ignores_ping_is_not_called_unstable(fake_resolver):
    a = await fake_resolver()
    cfg = fake_config({"a": a})
    _, summary, _ = await run_once(cfg, ping=lambda ip: None, protocols=["udp"])
    loc = summary["local"]
    assert loc["ping_available"] is False and loc["unstable"] is False and loc["spikes"] == 0
    assert all(u["spike_set_aside"] == 0 for u in summary["units"])
