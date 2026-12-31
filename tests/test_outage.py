"""The internet goes away during a test: the test waits, asks the lost lookups again and goes on."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import time

import pytest

from resolvent import networks, runner, session, winnet
from resolvent.runner import Runner, span_text
from tests.fakenet import Behavior
from tests.test_engine_run import fake_config, fake_snapshot, isolated, run_once  # noqa: F401  (a fixture)


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(Runner, "CHECK_EVERY_S", 0.4)
    monkeypatch.setattr(Runner, "RETRY_EVERY_S", 0.1)
    monkeypatch.setattr(Runner, "STABLE_CHECKS", 3)


class Line:
    """An internet connection that is cut `after` seconds into the test, for `gone` seconds."""

    def __init__(self, endpoints, after: float, gone: float):
        self.endpoints, self.after, self.gone, self.t0 = endpoints, after, gone, time.monotonic()
        self.cut = False

    async def run(self) -> None:
        await asyncio.sleep(self.after)
        self.cut = True
        for e in self.endpoints:
            e.behavior.drop_rate = 1.0
        await asyncio.sleep(self.gone)
        for e in self.endpoints:
            e.behavior.drop_rate = 0.0
        self.cut = False

    async def online(self) -> bool:
        return not self.cut


async def _with_outage(fake_resolver, after=1.0, gone=2.0, protocols=("udp", "dot"), servers=2):
    behaviors = [Behavior(delay_ms=3 + 5 * i) for i in range(servers)]
    eps = [await fake_resolver(b) for b in behaviors]
    cfg = fake_config({f"s{i}": e for i, e in enumerate(eps)})
    cfg.budgets["household"] = dataclasses.replace(cfg.budgets["household"], total_qps=40.0, per_unit_qps=12.0,
                                                   query_timeout_s=0.8, udp_retry_s=0.3)
    line = Line([type("E", (), {"behavior": b}) for b in behaviors], after, gone)
    task = asyncio.create_task(line.run())
    out = await run_once(cfg, protocols=list(protocols), online=line.online)
    await task
    return out


@pytest.mark.parametrize("servers", [1, 3])
async def test_an_outage_pauses_the_test_and_every_lost_lookup_is_asked_again(fake_resolver, servers):
    s, summary, events = await _with_outage(fake_resolver, servers=servers)
    kinds = [e["type"] for e in events]
    assert kinds.count("offline") == 1 and kinds.count("online") == 1
    result = json.loads((s.outdir / "run.json").read_text(encoding="utf-8"))["result"]
    assert result["stop_reason"] == "" and result["held_s"] > 1.5
    raw = [json.loads(x) for x in (s.outdir / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    # A busy build computer can add a short pause of its own, which is noted beside the outage.
    (a, b), = [(a, b) for a, b, why in result["disturbed"] if "internet connection was gone" in why]
    outside = [r for r in raw if not a <= r["t"] <= b]
    lost = [r for r in raw if a <= r["t"] <= b and not r["ok"]]
    assert lost, "the outage must have cost lookups, or this test shows nothing"
    assert all(r["ok"] for r in outside), [r for r in outside if not r["ok"]][:3]
    for r in lost:       # the same name at the same server got its answer later
        name = r["q"]
        assert any(x["unit"] == r["unit"] and x["ok"] and x["q"].endswith(name) and x["t"] > b for x in outside), r
    for u in summary["units"]:
        assert not u["disabled"] and u["failures"] == 0, u


async def test_the_test_ends_and_keeps_its_results_when_the_internet_does_not_return(fake_resolver, monkeypatch):
    monkeypatch.setattr(runner, "HOLD_LIMIT_S", 1.5)
    s, summary, events = await _with_outage(fake_resolver, after=1.0, gone=6.0)
    result = json.loads((s.outdir / "run.json").read_text(encoding="utf-8"))["result"]
    assert "did not come back" in result["stop_reason"]
    assert (s.outdir / "report.html").exists() and summary["units"]


async def test_stopping_while_the_internet_is_gone_ends_at_once(fake_resolver):
    b = Behavior(delay_ms=3)
    cfg = fake_config({"a": await fake_resolver(b)})
    line = Line([type("E", (), {"behavior": b})], 0.8, 30)
    cut = asyncio.create_task(line.run())
    from resolvent import plan

    prepared = await session.prepare(cfg, "tiny", plan.Choices(["a"], ["udp"], "ipv4", "household"), None,
                                     fake_snapshot(), seed=7, network_dns=[])
    events: list[dict] = []
    s = session.Session(cfg, prepared, emit=events.append, ping=lambda ip: 1.0, online=line.online)
    run = asyncio.create_task(s.run())
    while not any(e["type"] == "offline" for e in events):
        await asyncio.sleep(0.05)
    t0 = time.monotonic()
    s.stop()
    await run
    assert time.monotonic() - t0 < 6
    cut.cancel()


async def test_servers_that_fail_while_the_internet_works_are_not_excused_for_ever(fake_resolver):
    """Every server is down for good, but the internet works. The test ends by itself."""
    b = [Behavior(drop_rate=0.0) for _ in range(3)]
    cfg = fake_config({f"s{i}": await fake_resolver(x) for i, x in enumerate(b)})

    async def kill():
        await asyncio.sleep(0.6)
        for x in b:
            x.drop_rate = 1.0

    k = asyncio.create_task(kill())
    monkey = runner.MAX_SERVER_PAUSES
    runner.MAX_SERVER_PAUSES = 0
    try:
        s, summary, events = await run_once(cfg, protocols=["udp"])
    finally:
        runner.MAX_SERVER_PAUSES = monkey
    await k
    assert not any(e["type"] == "offline" for e in events)


async def test_a_network_where_the_check_never_works_is_not_taken_for_an_outage(fake_resolver):
    async def never() -> bool:
        return False

    cfg = fake_config({"a": await fake_resolver(Behavior())})
    _, summary, events = await run_once(cfg, protocols=["udp"], online=never)
    assert not any(e["type"] == "offline" for e in events) and summary["units"][0]["failures"] == 0


async def test_a_lost_link_waits_and_another_network_stops(fake_resolver):
    from resolvent import plan

    cfg = fake_config({"a": await fake_resolver(Behavior(delay_ms=2))})
    prepared = await session.prepare(cfg, "tiny", plan.Choices(["a"], ["udp"], "ipv4", "household"), None,
                                     fake_snapshot(), seed=7, network_dns=[])
    events: list[dict] = []

    async def fine() -> bool:
        return True

    s = session.Session(cfg, prepared, emit=events.append, ping=lambda ip: 1.0, online=fine)
    run = asyncio.create_task(s.run())
    while s.runner.counts["queries"] < 5:
        await asyncio.sleep(0.02)
    assert s.link_changed(winnet.Snapshot(False, None, [], False, False)) == "gone"
    before = s.runner.counts["queries"]
    await asyncio.sleep(0.8)
    assert s.runner.holding and s.runner.counts["queries"] - before <= 4
    assert s.link_changed(fake_snapshot()) == "same"
    await run
    assert [e["type"] for e in events].count("online") == 1


def test_what_counts_as_the_same_network():
    base = fake_snapshot()
    base.gateway_mac, base.network_dns = "aa:aa:aa:aa:aa:aa", ["192.0.2.1"]
    before = base.to_dict()

    def changed(**kw):
        s = fake_snapshot()
        s.gateway_mac, s.network_dns = "aa:aa:aa:aa:aa:aa", ["192.0.2.1"]
        for k, v in kw.items():
            setattr(s, k, v)
        return session.same_network(before, s)

    assert changed() == "same"
    assert changed(ok=False) == "gone" and changed(gateway="") == "gone" and changed(network_dns=[]) == "gone"
    assert changed(gateway_mac="") == "same"                        # not read yet
    assert changed(gateway_mac="bb:bb:bb:bb:bb:bb") == "other"      # another router with the same address
    assert changed(gateway="192.0.2.9") == "other" and changed(network_dns=["1.1.1.1"]) == "other"
    ad = winnet.Adapter(1, "vpn", "VPN", "", 53, "tunnel", True, "")
    assert changed(adapter=ad) == "other"


async def test_another_provider_after_the_outage_stops_the_test(fake_resolver, monkeypatch):
    from resolvent import plan

    cfg = fake_config({"a": await fake_resolver(Behavior())})
    prepared = await session.prepare(cfg, "tiny", plan.Choices(["a"], ["udp"], "ipv4", "household"), None,
                                     fake_snapshot(), seed=7, network_dns=[])
    s = session.Session(cfg, prepared, emit=lambda e: None, ping=lambda ip: 1.0)
    prepared.meta["network"] = {"public4": {"asn": "17639"}, "public6": {"asn": ""}}
    for asn, stops in (("17639", False), ("56207", False), ("", False), ("9299", True)):
        async def info(v6=False, asn=asn):
            return networks.PublicInfo(asn=asn)

        monkeypatch.setattr(networks, "public_info", info)
        assert bool(await s._other_provider()) is stops, asn
    s.runner._raw.close()
    s.runner._probes.close()


def test_span_text():
    assert [span_text(x) for x in (1, 45, 60, 750, 3600, 3900, 14400)] == [
        "1 second", "45 seconds", "1 minute", "12 minutes", "1 hour", "1 hour 5 minutes", "4 hours"]
