"""Fixes from the 2026-12-09 logic audit: each test names the finding it covers."""
from __future__ import annotations

import math

from resolvent import decide, settingsrules
from resolvent.plan import METHOD

DAY = 86400.0


def _unit(uid, score, tied=False, eligible=True, kind="public"):
    return {"uid": uid, "label": uid.upper(), "kind": kind, "eligible": eligible, "tied_best": tied,
            "score": score, "score_ci": [score - 1, score + 1]}


def _run(i, peak, devices, units=None):
    units = units or [_unit("a", 10, tied=True), _unit("b", 12), _unit("c", 30), _unit("net", 20, kind="network")]
    return {"run_id": f"r{i}", "network": {"id": "home", "name": "Home"}, "profile": "standard", "method": METHOD,
            "time_of_day": "peak" if peak else "off-peak", "started": 1_790_000_000 + i * DAY,
            "units": units, "devices": devices}


def _dev(picks, action, current=None):
    return {"tied": picks[:1], "device_id": "pc", "name": "PC", "picks": picks, "action": action, "verdict": "",
            "current": [["x", c] for c in (current or [])]}


def test_h1_keep_needs_three_of_four_tests_to_suggest_a_change():
    # With current servers a and c: only the second server lost in 2 of 4 tests. 2 changes of 4 is not 3 of 4.
    runs = [_run(i, i % 2 == 0, [_dev(["a", "b"] if i < 2 else ["a", "c"], "change" if i < 2 else "keep", ["a", "c"])])
            for i in range(4)]
    d = decide._device_decisions(runs)[0]
    assert d["outcome"] == "keep" and d["changes"] == 2 and d["need"] == 3, d
    # 3 of 4: a change, to the suggestion of the tests that suggested it
    runs = [_run(i, i % 2 == 0, [_dev(["a", "b"] if i < 3 else ["a", "c"], "change" if i < 3 else "keep", ["a", "c"])])
            for i in range(4)]
    d = decide._device_decisions(runs)[0]
    assert d["outcome"] == "change" and d["picks"] == ["a", "b"] and d["verdict"].startswith("Change to A and B"), d


def test_h1_old_tests_without_action_are_read_from_the_verdict():
    assert decide._action({"verdict": "Change some of the servers it uses now."}) == "change"
    assert decide._action({"verdict": "Keep the servers it uses now."}) == "keep"
    assert decide._action({"verdict": "Use A and B."}) == "use"
    assert decide._action({"verdict": "Not tested."}) == "none"


def test_m1_a_device_added_later_is_judged_on_its_own_tests():
    # 6 tests on the network, the device only in the last 2 (both peak): not ready for it, whatever the network says
    runs = [_run(i, i % 2 == 0, [] if i < 4 else [_dev(["a", "b"], "use")]) for i in range(6)]
    d = decide._device_decisions(runs)[0]
    assert d["runs"] == 2 and d["outcome"] == "wait" and d["verdict"].startswith("No recommendation yet"), d
    # in 4 tests of its own, peak and off-peak on 2 days, tied in all: use
    runs = [_run(i, i % 2 == 0, [_dev(["a", "b"], "use")]) for i in range(4)]
    d = decide._device_decisions(runs)[0]
    assert d["outcome"] == "use" and d["won"] == 4 and d["need"] == math.ceil(0.75 * 4), d


def test_m2_evidence_follows_the_decision_picks():
    runs = [_run(i, i % 2 == 0, []) for i in range(4)]
    dec = decide.decision(runs)[0]
    assert dec["ready"] and dec["picks"] == ["a"]
    ev = {t["uid"]: t["evidence"] for t in dec["tally"]}
    assert ev["a"]["recommended"] and ev["a"]["note"].startswith("Recommended")
    assert not ev["b"]["recommended"] and "needs 3 of 4" in ev["b"]["note"]
    # not ready: no recommendation, whatever the count
    dec = decide.decision(runs[:2])[0]
    assert not dec["tally"][0]["evidence"]["recommended"]
    assert decide.evidence(None, "a")["note"] == decide.NO_COUNTED_NOTE


def test_h3_whole_numbers_sent_as_floats_are_accepted():
    assert settingsrules._whole(3.0) == 3 and settingsrules._whole(3) == 3
    assert settingsrules._whole(2.5) is None and settingsrules._whole(float("nan")) is None
    assert settingsrules._whole(True) is None and settingsrules._whole("3") is None


def test_l7_peak_is_where_most_of_the_test_ran():
    from datetime import datetime

    from resolvent.report import time_of_day

    t = datetime(2026, 12, 9, 18, 50).timestamp()
    assert time_of_day(t, t + 50 * 60, [19, 23]) == "peak"          # 6:50 PM to 7:40 PM
    assert time_of_day(t, t + 15 * 60, [19, 23]) == "off-peak"      # 6:50 PM to 7:05 PM
    assert time_of_day(None, t, [19, 23]) == ""


def test_l3_overlapping_excluded_spans_count_once():
    from resolvent.runner import covered_s

    assert covered_s([(0, 10), (5, 15), (20, 25), (24, 24)]) == 20


def test_m10_an_unstable_link_claims_no_exclusion():
    from resolvent.report import excluded_note

    note = excluded_note({"local": {"ping_samples": 50, "ping_usual_ms": 2.0, "spikes": 9, "unstable": True,
                                    "spike_share": 0.4}})
    assert "too much to exclude" in note and "excluded for every server" not in note
    assert "1 router delay was excluded" in excluded_note({"local": {"ping_samples": 50, "ping_usual_ms": 2.0, "spikes": 1}})
    assert "could not be measured" in excluded_note({"local": {"ping_available": False}})


def test_m12_at_least_one_list_stays_in_the_standard_tests():
    import pytest

    from resolvent import config

    defaults, _ = config.load_raw()
    raw = config.layer(defaults, {})
    for s in raw["domains.toml"]["set"]:
        s["default"] = False
    with pytest.raises(config.ConfigError, match="default = true"):
        config.parse(raw)


def test_l4_budget_fields_outside_settings_cannot_be_hand_edited():
    import pytest

    from resolvent import config

    defaults, _ = config.load_raw()
    with pytest.raises(config.ConfigError, match="cannot be changed"):
        config.layer(defaults, {"resolvent.toml": {"budget": {"household": {"http_min_interval_s": 0.1}}}})


def test_m4_automatic_dns_blocking_is_a_block_and_casts_no_vote(tmp_path):
    """Automatic DNS (kind network) can filter without saying so: its NXDOMAIN for a name the public resolvers
    answer is counted as blocked, not as a wrong answer, and does not decide whether the name exists."""
    import json

    from resolvent import analyze
    from resolvent.config import load_defaults

    def unit(uid, kind):
        return {"uid": uid, "label": uid, "resolver_id": uid.split("@")[0], "name": uid, "operator": uid,
                "kind": kind, "filtering": "none", "ecs": None, "protocol": "udp", "ip": "192.0.2.9", "host": "",
                "optional": False, "family": 4}

    units = [unit("net@192.168.1.1/udp", "network"), unit("a@1.1.1.1/udp", "public"), unit("b@8.8.8.8/udp", "public")]
    raw, t = [], 1_000_000.0
    for i in range(40):
        for u in units:
            t += 0.2
            blocked = u["kind"] == "network" and i % 4 == 0
            raw.append({"t": t, "round": 0, "unit": u["uid"], "kind": "popular", "q": f"n{i}.example", "qt": "A",
                        "set": "global", "zone": "", "ok": True, "ms": 20.0,
                        "outcome": "nxdomain" if blocked else "answer", "ans": [] if blocked else ["192.0.2.1"],
                        "ttl": 60})
    meta = {"format": 2, "version": "test", "profile": "standard", "profile_title": "Standard", "choices": {},
            "time_of_day": "off-peak", "network": None, "analysis": load_defaults().analysis,
            "plan": {"units": units, "skipped": []}, "result": {"started": 1_000_000.0, "finished": t}}
    d = tmp_path / "run"
    d.mkdir()
    (d / "run.json").write_text(json.dumps(meta), encoding="utf-8")
    (d / "raw.jsonl").write_text("\n".join(json.dumps(r) for r in raw), encoding="utf-8")
    (d / "probes.jsonl").write_text("", encoding="utf-8")
    a = analyze.analyze(d)
    net = next(u for u in a.units if u.kind == "network")
    assert net.blocked == 10 and net.failures == 0 and net.wrong_nx == 0, (net.blocked, net.failures, net.wrong_nx)
    assert not a.dead_names


def test_verdict_names_its_count_correctly():
    # one server: "It was tied", two: "in that order. The first was tied"
    one = decide._device_decisions([_run(i, i % 2 == 0, [_dev(["a"], "use")]) for i in range(4)])[0]
    assert one["verdict"] == "Use A. It was tied with the fastest in 4 of 4 tests.", one
    two = decide._device_decisions([_run(i, i % 2 == 0, [_dev(["a", "b"], "use")]) for i in range(4)])[0]
    assert two["verdict"] == "Use A and B, in that order. The first was tied with the fastest in 4 of 4 tests.", two
    # not ready yet: "picked most often" counts the tests that picked those servers, not the ties of the first
    runs = [_run(0, True, [_dev(["a", "b"], "use")]), _run(1, True, [_dev(["c"], "use")]),
            _run(2, True, [_dev(["a", "b"], "use")])]
    wait = decide._device_decisions(runs)[0]
    assert wait["outcome"] == "wait" and "A and B most often, in 2 of 3 tests" in wait["verdict"], wait


def test_review_device_need_is_the_network_rule_and_only_tests_with_current_servers_count():
    # 2 tests: the card shows "3 of 4 needed"-style counts, never "2 of 2 needed"
    d = decide._device_decisions([_run(i, i % 2 == 0, [_dev(["a"], "use")]) for i in range(2)])[0]
    assert d["need"] == 3, d
    # 4 old tests without current servers, then 1 with: keep or change is judged on that 1 test only
    runs = [_run(i, i % 2 == 0, [_dev(["a"], "use")]) for i in range(4)] + [_run(4, True, [_dev(["a"], "keep", ["c"])])]
    d = decide._device_decisions(runs)[0]
    assert d["runs"] == 1 and d["outcome"] == "wait" and "in 0 of 1 test so far" in d["verdict"], d


def test_review_evidence_names_the_failed_condition():
    dec = {"ready": True, "runs": 4, "picks": [], "tally": [{"uid": "x", "tied": 4, "runs": 4, "eligible": 3}]}
    assert "not ranked in 1 of the 4 tests" in decide.evidence(dec, "x")["note"]
    dec["tally"][0].update(runs=3, eligible=3, tied=3)
    assert "not in 1 of the 4 tests" in decide.evidence(dec, "x")["note"]


def test_review_compare_counts_networks_by_id():
    def s(i, nid, name):
        return {"run_id": f"r{i}", "started": i, "network": {"id": nid, "name": name}, "units": []}
    r = decide.compare([s(1, "a", "Home"), s(2, "b", "Home")])
    assert not r["same_network"] and len(r["networks"]) == 2, r["networks"]
    r = decide.compare([s(1, "a", "Old name"), s(2, "a", "New name")])
    assert r["same_network"] and r["networks"] == ["New name"], r


def test_review_notes_read_as_sentences():
    from resolvent.report import cache_note, excluded_note
    note = excluded_note({"local": {"ping_samples": 50, "ping_usual_ms": 2.0, "spikes": 10}, "spike_windows": [[0, 12]],
                          "disturbed": [[0, 1, "Resolvent was paused for 900 ms because the PC was busy or asleep"],
                                        [5, 6, "most servers failed at once, which points to a network problem"]]})
    assert "1 router delay was excluded" in note and ";" not in note and "at 1 moment when the PC" in note, note
    assert "too small to correct" in cache_note({"operator": "Quad9", "effect_ms": 0.6, "ci": [0.2, 1.0], "adjusted": False})
    assert "margin of error" in cache_note({"operator": "Quad9", "effect_ms": 0.6, "ci": [-0.2, 1.0], "adjusted": False})


def test_review_current_servers_not_in_the_test_give_no_keep_answer():
    from types import SimpleNamespace as NS

    from resolvent import recommend
    u = recommend.UnitResult.__new__(recommend.UnitResult)
    u.__dict__.update(uid="cf@1.1.1.1/udp", resolver_id="cf", ip="1.1.1.1", protocol="udp", kind="public", filtering="none",
                      operator="Cloudflare", label="Cloudflare 1.1.1.1 (UDP)", host="", score=10.0, score_ci=(9.0, 11.0),
                      everyday=10.0, tied_best=True, eligible=True, popular=[10.0] * 20)
    a = NS(ranked=[u], units=[u], scoring={})
    dev = NS(id="pc", name="PC", protocols=["udp"], slots=1, min_operators=1, current=["q@9.9.9.9/udp"],
             filtering=["none"], selection="failover")
    rec = recommend.for_devices(a, [dev])[0]
    assert rec.action == "none" and "were not in this test" in rec.verdict, rec.verdict
    assert any(line.startswith("9.9.9.9 (UDP) was not in this test") for line in rec.lines), rec.lines


def test_rereview_router_delays_count_merged_windows_and_unmeasured_tests_do_not_judge_keep():
    from resolvent.report import excluded_note
    note = excluded_note({"local": {"ping_samples": 50, "ping_usual_ms": 2.0, "spikes": 5}, "spike_windows": [[0, 8]]})
    assert "1 router delay was excluded" in note, note
    # 3 tests suggest a change, then 2 tests did not measure the current servers (action "none"):
    # those 2 do not count, and a test that saved no current servers does not erase them
    runs = [_run(i, i % 2 == 0, [_dev(["a"], "change", ["c"])]) for i in range(4)]
    runs[3]["devices"][0]["action"] = "keep"
    runs += [_run(4, True, [dict(_dev(["a"], "none"), current=[["x@9.9.9.9/udp", None]])]),
             _run(5, False, [_dev([], "none")])]
    d = decide._device_decisions(runs)[0]
    assert d["entered"] and d["runs"] == 4 and d["changes"] == 3 and d["outcome"] == "change", d


def test_methodology_noticeable_difference_and_automatic_dns_verdict():
    from types import SimpleNamespace as NS

    from resolvent.analyze import notice_margin
    from resolvent.recommend import _clearly_better
    # 3 ms, or 5% of the score when that is more
    assert notice_margin(20.0, 3.0) == 3.0 and abs(notice_margin(120.0, 3.0) - 6.0) < 1e-9
    a = NS(score=20.0, draws=[19.5 + i / 100 for i in range(100)])
    b = NS(score=22.0, draws=[21.5 + i / 100 for i in range(100)])      # 2 ms slower in every draw
    assert not _clearly_better(a, b, 3.0) and _clearly_better(a, b, 0.0)
    # Automatic DNS tied with the fastest in every test: no change, and the reason is speed makes none
    def s(i, peak):
        return {"run_id": f"r{i}", "started": 1_700_000_000 + i * 90_000, "time_of_day": "peak" if peak else "off-peak",
                "profile": "standard", "method": METHOD, "network": {"id": "n1", "name": "Home"},
                "units": [{"uid": "auto", "label": "Automatic DNS", "kind": "network", "eligible": True, "tied_best": True, "score": 20.0},
                          {"uid": "cf", "label": "Cloudflare", "kind": "public", "eligible": True, "tied_best": True, "score": 19.0}]}
    dec = decide.decision([s(i, i % 2 == 0) for i in range(4)])
    net = dec[0] if isinstance(dec, list) else dec["networks"][0]
    assert "no noticeable difference" in net["verdict"], net["verdict"]
