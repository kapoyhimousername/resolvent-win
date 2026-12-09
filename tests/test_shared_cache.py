"""The shared-cache check: an operator's addresses can answer from one cache, so a lookup asked after a
sibling address asked the same name is faster than on its own. The analysis measures this in every test and
adds the difference back when it is real, so an operator tested at several addresses is judged like one
tested at one."""
from __future__ import annotations

import json
import random

from resolvent import analyze, session
from resolvent.config import load_defaults


def unit(uid, operator, ip, proto="doh"):
    return {"uid": uid, "label": uid, "resolver_id": uid.split("@")[0], "name": operator, "operator": operator,
            "kind": "public", "filtering": "none", "ecs": None, "protocol": proto, "ip": ip, "host": "",
            "optional": False, "family": 4}


def write_run(d, warm_gain_ms):
    """Two Cloudflare addresses and one Google address. Each name is asked by all three in a random order.
    The second Cloudflare address to ask a name answers `warm_gain_ms` faster."""
    cfg = load_defaults()
    units = [unit("cf@1.1.1.1/doh", "Cloudflare", "1.1.1.1"), unit("cf@1.0.0.1/doh", "Cloudflare", "1.0.0.1"),
             unit("g@8.8.8.8/doh", "Google", "8.8.8.8")]
    rng = random.Random(3)
    raw, t = [], 1_000_000.0
    for i in range(120):
        q = f"name{i}.example"
        order = units[:]
        rng.shuffle(order)
        cf_seen = False
        for u in order:
            t += 0.5
            ms = 30 + rng.random() * 4
            if u["operator"] == "Cloudflare":
                if cf_seen:
                    ms -= warm_gain_ms
                cf_seen = True
            raw.append({"t": t, "round": 0, "unit": u["uid"], "kind": "popular", "q": q, "qt": "A", "set": "global",
                        "zone": "", "ok": True, "ms": ms, "outcome": "answer", "ans": ["192.0.2.1"], "ttl": 60})
    meta = {"format": 2, "version": "test", "profile": "standard", "profile_title": "Standard", "choices": {},
            "time_of_day": "off-peak", "network": None, "analysis": cfg.analysis,
            "plan": {"units": units, "skipped": []}, "result": {"started": 1_000_000.0, "finished": t}}
    d.mkdir(parents=True, exist_ok=True)
    (d / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    (d / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in raw), encoding="utf-8")
    (d / "probes.jsonl").write_text("", encoding="utf-8")


def test_a_shared_cache_is_found_and_the_later_lookups_get_the_difference_back(tmp_path):
    write_run(tmp_path / "run", warm_gain_ms=12)
    a = analyze.analyze(tmp_path / "run")
    cf = next(e for e in a.operator_cache if e["operator"] == "Cloudflare")
    assert cf["adjusted"] and 10 < cf["effect_ms"] < 14 and cf["first"] == 120 and cf["after"] == 120
    by = {u.uid: u for u in a.units}
    assert by["cf@1.1.1.1/doh"].sibling_adjust_ms == cf["effect_ms"] and by["g@8.8.8.8/doh"].sibling_adjust_ms is None
    # after the correction, Cloudflare's typical lookup is back level with Google's (all three are 30 to 34 ms)
    assert abs(analyze.median(by["cf@1.1.1.1/doh"].popular) - analyze.median(by["g@8.8.8.8/doh"].popular)) < 2
    # M3 of the 2026-12-09 audit: every other view of the same lookups gets the same correction
    cf1, g = by["cf@1.1.1.1/doh"], by["g@8.8.8.8/doh"]
    assert abs(cf1.by_qtype["A"] - g.by_qtype["A"]) < 2
    assert abs(analyze.median([v for _, v in cf1.timeline]) - analyze.median([v for _, v in g.timeline])) < 2
    assert abs(cf1.rounds[0][1] - g.rounds[0][1]) < 2
    per = [m for m in a.per_domain.values() if "cf@1.1.1.1/doh" in m and "g@8.8.8.8/doh" in m]
    assert abs(analyze.median([m["cf@1.1.1.1/doh"] for m in per]) - analyze.median([m["g@8.8.8.8/doh"] for m in per])) < 2


def test_no_shared_cache_means_no_change(tmp_path):
    write_run(tmp_path / "run", warm_gain_ms=0)
    a = analyze.analyze(tmp_path / "run")
    cf = next(e for e in a.operator_cache if e["operator"] == "Cloudflare")
    assert not cf["adjusted"] and all(u.sibling_adjust_ms is None for u in a.units)


def test_the_previous_test_on_a_network_and_whether_the_router_may_still_be_warm(tmp_path, monkeypatch):
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    runs = session.runs_dir()
    for name, finished, nid in (("20261208-010000-standard-abc", 1000.0, "abc"),
                                ("20261208-020000-standard-abc", 5000.0, "abc"),
                                ("20261208-030000-standard-xyz", 9000.0, "xyz")):
        (runs / name).mkdir(parents=True)
        (runs / name / "run.json").write_text(json.dumps({"network": {"id": nid}, "result": {"finished": finished}}))
    prev = session.previous_test("abc", before=5000.0 + 2 * 3600)
    assert prev["run_id"] == "20261208-020000-standard-abc" and prev["gap_minutes"] == 120.0 and prev["warm"]
    assert not session.previous_test("abc", before=5000.0 + 7 * 3600)["warm"]
    assert session.previous_test("nope") is None


def test_tests_are_judged_again_when_the_scoring_changes_and_only_then(tmp_path, monkeypatch):
    from resolvent import decide

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path / "home"))
    run = tmp_path / "run"
    write_run(run, warm_gain_ms=0)
    cfg = load_defaults()
    first = decide.load_summary(run, cfg)
    stamp = (run / "summary.json").stat().st_mtime_ns
    assert decide.load_summary(run, cfg)["judged_with"] == first["judged_with"]
    assert (run / "summary.json").stat().st_mtime_ns == stamp          # nothing changed, so not judged again
    cfg.analysis.update(min_samples=500)
    again = decide.load_summary(run, cfg)
    assert again["judged_with"] != first["judged_with"] and again["scoring"]["min_samples"] == 500
    assert all(u["rank"] is None for u in again["units"])               # 120 lookups each is under 500


def test_a_summary_without_its_lookups_is_shown_as_it_is(tmp_path):
    """Sample tests and summaries copied without raw.jsonl cannot be judged again, so they load unchanged."""
    from resolvent import __version__, decide

    run = tmp_path / "run"
    run.mkdir()
    (run / "summary.json").write_text(json.dumps({"analyzed_by": __version__, "run_id": "run", "headline": ["x"],
                                                  "judged_with": "old", "units": []}), encoding="utf-8")
    (run / "report.html").write_text("<html></html>", encoding="utf-8")
    assert decide.load_summary(run, load_defaults())["headline"] == ["x"]
