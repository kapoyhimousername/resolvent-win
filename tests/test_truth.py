"""Whole tests against servers whose true behavior is known: do the results say what really happened? Every number is
also computed a second time by tests/recount.py, which shares no code with the app."""

from __future__ import annotations

import asyncio
import json

import pytest

from resolvent import scoring
from tests.fakenet import Behavior
from tests.recount import differences
from tests.test_engine_run import PROTOS, fake_config, isolated, run_once  # noqa: F401  (isolated: a fixture)

SLACK_MS = 26       # a server's own timer can be 16 ms late on Windows, and a busy build computer adds to it


def by(summary: dict, protocol: str) -> dict[str, dict]:
    return {u["resolver_id"]: u for u in summary["units"] if u["protocol"] == protocol}


async def test_the_measured_times_are_the_true_times_over_every_protocol(fake_resolver):
    true = {"near": 15, "middle": 60, "far": 120}
    cfg = fake_config({k: await fake_resolver(Behavior(delay_ms=v)) for k, v in true.items()})
    s, summary, _ = await run_once(cfg)
    for p in PROTOS:
        got = by(summary, p)
        for name, ms in true.items():
            u = got[name]
            for key in ("popular_p50", "cached_p50", "uncached_p50"):
                assert ms - 2 <= u[key] <= ms + SLACK_MS, (name, p, key, u[key])
            assert u["success"] == 1.0 and u["failures"] == 0
        assert [n for n, _ in sorted(got.items(), key=lambda x: x[1]["score"])] == ["near", "middle", "far"], p
        # 45 ms is far more than one test needs to tell two servers apart
        assert not got["far"]["tied_best"] and not got["middle"]["tied_best"]
    compared, wrong = differences(s.outdir)
    assert compared >= 18 * 18 and wrong == []


@pytest.mark.parametrize("fault", [
    pytest.param({"drop_rate": 0.12, "seed": 5}, id="loses packets"),
    pytest.param({"servfail_rate": 0.3, "seed": 5}, id="answers with an error"),
    pytest.param({"rewrite_missing_to": "198.51.100.7"}, id="invents addresses"),
    pytest.param({"rate_limit_qps": 12}, id="limits lookups"),
    pytest.param({"truncate_udp": True}, id="cuts UDP answers"),
    pytest.param({"jitter_ms": 80, "seed": 5}, id="uneven"),
])
async def test_a_faulty_server_is_counted_right_and_harms_no_other(fake_resolver, fault):
    cfg = fake_config({"good": await fake_resolver(Behavior(delay_ms=10)), "also": await fake_resolver(Behavior(delay_ms=12)),
                       "bad": await fake_resolver(Behavior(delay_ms=10, **fault))})
    s, summary, _ = await run_once(cfg, protocols=["udp", "dot"])
    compared, wrong = differences(s.outdir)
    assert compared and wrong == []
    for p in ("udp", "dot"):
        got = by(summary, p)
        for name in ("good", "also"):
            assert got[name]["eligible"] and got[name]["failures"] == 0 and got[name]["score"] < 10 + 2 * SLACK_MS, (p, name, got[name]["score"])
    # what the raw records say happened is what the summary counts
    raw = [json.loads(x) for x in (s.outdir / "raw.jsonl").read_text(encoding="utf-8").splitlines()]
    for u in summary["units"]:
        assert u["sent"] == sum(1 for r in raw if r["unit"] == u["uid"])
        if u["score"] is None:      # nothing to time, for example when every answer was cut
            assert not u["eligible"]
            continue
        parts = u["expected"] + u["resent_cost"] + u["fail_cost"] + u["fresh_cost"] + u["answer_cost"]
        assert abs(parts - u["score"]) <= 0.3


async def test_an_outage_leaves_the_numbers_right(fake_resolver):
    cfg = fake_config({k: await fake_resolver(Behavior(delay_ms=8)) for k in ("one", "two", "three", "four")})
    gone = [False]

    async def online() -> bool:
        return not gone[0]

    async def cut() -> None:
        await asyncio.sleep(1.5)
        gone[0] = True
        await asyncio.sleep(3)
        gone[0] = False

    task = asyncio.create_task(cut())
    s, summary, _ = await run_once(cfg, protocols=["udp", "doh"], online=online)
    await task
    compared, wrong = differences(s.outdir)
    assert compared and wrong == []
    assert all(u["failures"] == 0 for u in summary["units"])


async def test_the_recount_notices_a_wrong_formula(fake_resolver, monkeypatch):
    """A check that cannot fail proves nothing."""
    cfg = fake_config({"a": await fake_resolver(Behavior(delay_ms=5)), "b": await fake_resolver(Behavior(delay_ms=30))})
    monkeypatch.setattr(scoring, "_clip", lambda xs, p=99.0: [x * 1.05 for x in xs])
    s, _, _ = await run_once(cfg, protocols=["udp"])
    assert any("expected" in w for w in differences(s.outdir)[1])
