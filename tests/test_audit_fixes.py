"""Fixes from the 2026-12-09 logic audit: each test names the finding it covers."""
from __future__ import annotations

import math

from resolvent import decide, settingsrules

DAY = 86400.0


def _unit(uid, score, tied=False, eligible=True, kind="public"):
    return {"uid": uid, "label": uid.upper(), "kind": kind, "eligible": eligible, "tied_best": tied,
            "score": score, "score_ci": [score - 1, score + 1]}


def _run(i, peak, devices, units=None):
    units = units or [_unit("a", 10, tied=True), _unit("b", 12), _unit("c", 30), _unit("net", 20, kind="network")]
    return {"run_id": f"r{i}", "network": {"id": "home", "name": "Home"}, "profile": "standard",
            "time_of_day": "peak" if peak else "off-peak", "started": 1_790_000_000 + i * DAY,
            "units": units, "devices": devices}


def _dev(picks, action, current=None):
    return {"device_id": "pc", "name": "PC", "picks": picks, "action": action, "verdict": "",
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
