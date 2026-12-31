"""What the redesigned Results, Compare and Decide views and report.html read from the summaries."""
from __future__ import annotations

import json
import re

from resolvent import decide, report


def _samples(tmp_path, monkeypatch):
    from resolvent.gui import sampledata

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    made = sampledata.write()
    return made, [json.loads((tmp_path / "reports" / "runs" / r / "summary.json").read_text(encoding="utf-8")) for r in made]


def test_summaries_carry_the_new_views_data(tmp_path, monkeypatch):
    made, sums = _samples(tmp_path, monkeypatch)
    s = sums[0]
    assert s["headline"][0].startswith("Made-up sample results")
    assert [d["q"] for d in s["dead_names"]] == ["discontinued-promo.example.ph"]
    assert s["bucket_s"] > 0 and len(s["ping_series"]) > 10 and s["per_name"] and s["https"] and s["answers"]
    assert all(len(p) == 4 for p in s["ping_series"])
    assert "discontinued-promo.example.ph" not in {r["q"] for r in s["per_name"]}     # dead names are left out
    # the Custom test came 79 minutes after a Standard one: marked warm
    custom = next(x for x in sums if x["profile"] == "custom")
    assert custom["previous_on_network"]["warm"] is True


def test_decide_gives_device_decisions_a_tie_grid_and_the_next_test(tmp_path, monkeypatch):
    made, sums = _samples(tmp_path, monkeypatch)
    d = decide.decision(sums)[0]
    assert d["runs"] == 5 and d["not_counted"] == {"length": 1, "custom": 1}
    assert len(d["run_list"]) == 5 and d["grid"] and all(len(r["cells"]) == 5 for r in d["grid"])
    pc = next(x for x in d["devices"] if x["device_id"] == "windows-pc")
    assert pc["won"] == pc["runs"] == 5 and pc["outcome"] == "use" and pc["verdict"].startswith("Use ") and pc["delta_mean"] < 0
    assert pc["delta_lo"] <= pc["delta_mean"] <= pc["delta_hi"]
    # a device that only takes DoT is judged against the best it can use, not the best plain DNS address
    android = next(x for x in d["devices"] if x["device_id"] == "android-private-dns")
    assert android["won"] == 5 and android["picks"][0].endswith("/dot")
    assert d["next"].startswith("These tests are enough")


def test_a_device_that_already_uses_the_winner_is_told_to_keep_it(tmp_path, monkeypatch):
    made, sums = _samples(tmp_path, monkeypatch)
    for s in sums:
        for dev in s["devices"]:
            if dev["device_id"] == "windows-pc":
                dev["current"] = [[p, p] for p in dev.get("picks", [])]
    pc = next(x for x in decide.decision(sums)[0]["devices"] if x["device_id"] == "windows-pc")
    assert pc["keep"] and pc["outcome"] == "keep" and pc["verdict"].startswith("Keep the servers it uses now")


def test_compare_names_the_network_provider_and_warm_tests(tmp_path, monkeypatch):
    made, sums = _samples(tmp_path, monkeypatch)
    c = decide.compare(sums)
    assert c["same_network"] and c["networks"] == ["PLDT Deco (sample)"] and c["providers"] == ["PLDT"]
    assert [r["warm"] for r in c["runs"]].count(True) == 1
    assert {r["profile"]: r["counted"] for r in c["runs"]} == {"standard": True, "quick": False, "custom": False}
    other = dict(sums[1], network=dict(sums[1]["network"], id="another", name="Office"))
    assert not decide.compare([sums[0], other])["same_network"]


def test_the_report_has_every_view_and_reads_old_summaries(tmp_path, monkeypatch):
    made, sums = _samples(tmp_path, monkeypatch)
    page = report.html_report(sums[3], report.network_decision(sums[3]))
    for words in ("Fastest server", "This counts the tests saved when this report was written", "Score by server",
                  "Servers for each device", "Lookup times by server", "Consistency", "Lookup time by kind", "Fastest server for each protocol",
                  "Lookup times during the test", "Lookup time by domain", "Every number by server", "Details by server",
                  "How this test was measured", "Notes on this result"):
        assert words in page, words
    # every server, every domain and every website is in the page itself, whatever a script would do with it
    from html import escape
    for u in sums[3]["units"]:
        assert page.count(escape(u["label"])) >= 2, u["label"]
    for r in sums[3]["per_name"]:
        assert f">{escape(r['q'])}<" in page
    assert not re.search(r"(src|href)=[\"']?https?:", page) and "url(http" not in page     # nothing loaded from outside
    # Three views like the window. Without a script, and on paper, they follow each other
    assert re.findall(r'<div class=view id="(v-[a-z]+)"', page) == ["v-overview", "v-charts", "v-numbers"]
    for part in ("result", "ranking", "devices", "speed", "time", "domains", "servers", "notes"):
        assert page.count(f"id={part}") == 1 and page.count(f'href="#{part}"') == 2, part     # in the sidebar and in the list on phones
    assert ".js .view{display:none}" in page and "@media print" in page
    # The fonts of the window, inside the page
    assert page.count("@font-face") == 4 and page.count("data:font/woff2;base64,") == 4
    # a summary from an older version (or imported from 1.2.0) lacks the new fields: the page still builds
    old = {k: sums[0][k] for k in ("analyzed_by", "run_id", "started", "profile", "profile_title", "time_of_day",
                                   "network", "headline", "devices", "local", "events")}
    old["units"] = [{k: v for k, v in u.items() if k not in ("timeline", "baseline")} for u in sums[0]["units"]]
    assert "Score by server" in report.html_report(old)
