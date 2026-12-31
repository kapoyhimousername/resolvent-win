"""The command line, the engine link, the window, and the self-test work from source."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client

import pytest

from resolvent import identity
from resolvent.cli import main
from resolvent.engine.link import EngineProcess


def test_version_flag_writes_the_version(tmp_path):
    out = tmp_path / "v.txt"
    assert main(["--version", "--out", str(out)]) == 0
    commit, date = identity.build()
    assert out.read_text().strip() == f"Resolvent {identity.VERSION}" + (f" (build {commit} of {date})" if commit else "")


def test_about_names_the_build(monkeypatch):
    """A test build and the release have the same version number. The commit tells them apart."""
    from resolvent.gui.bridge import Backend

    monkeypatch.setattr(identity, "build", lambda: ("8d8ba06", "2026-12-31"))
    assert Backend.identity(None)["build"] == "Build 8d8ba06 of 31 December 2026"
    monkeypatch.setattr(identity, "build", lambda: ("", ""))
    assert Backend.identity(None)["build"] == ""


def test_a_new_default_resolver_joins_the_kept_selection():
    """What was selected last time stays. A resolver that became a default since then is selected too, and one that the
    person took out stays out."""
    from PySide6.QtQml import QJSEngine

    from resolvent.gui.app import QML_DIR, create_application

    create_application(["test"])
    page = (QML_DIR / "pages" / "TestPage.qml").read_text(encoding="utf-8")
    body = page[page.index("function restored("):page.index("onNetChanged:")]
    js = QJSEngine()
    restored = js.evaluate(f"({body.strip()})")
    assert restored.isCallable()
    catalog = [{"id": f"r{i}", "default": i < 14} for i in range(20)]

    def ask(kept):
        return restored.call([js.toScriptValue(kept), js.toScriptValue(catalog)]).toVariant()

    now, before = [f"r{i}" for i in range(14)], [f"r{i}" for i in range(12)]
    assert ask(None) == now
    assert ask({"picked": before}) == now                                               # the first test builds of 3.0.0
    assert ask({"picked": before, "defaults": before}) == now                           # two new defaults
    assert ask({"picked": ["r3", "r17"], "defaults": before}) == ["r3", "r17", "r12", "r13"]
    assert ask({"picked": before[1:], "defaults": now}) == before[1:]                   # taken out, and it stays out
    assert ask({"picked": ["r3", "gone"], "defaults": now}) == ["r3"]


def test_the_presses_of_the_window_test_need_a_button_that_can_be_reached():
    """hands.py finds a covered button and one that is switched off, and it presses a free one."""
    from PySide6.QtCore import QObject, QUrl
    from PySide6.QtQml import QQmlApplicationEngine

    from resolvent.gui import hands
    from resolvent.gui.app import create_application

    qapp = create_application(["test"])
    engine = QQmlApplicationEngine()
    engine.loadData(b"""import QtQuick
import QtQuick.Controls.Basic
Window { width: 300; height: 200; visible: true
    AbstractButton { objectName: "free"; property int n: 0; width: 100; height: 40; onClicked: n += 1 }
    AbstractButton { objectName: "covered"; y: 60; width: 100; height: 40 }
    MouseArea { y: 60; width: 200; height: 40 }
    AbstractButton { objectName: "off"; y: 120; width: 100; height: 40; enabled: false } }""", QUrl())
    window = engine.rootObjects()[0]
    qapp.processEvents()

    def press(name):
        return hands.click(qapp, window, window.findChild(QObject, name))

    assert press("free") == "" and window.findChild(QObject, "free").property("n") == 1
    assert "another item lies over it" in press("covered") and "nothing takes the press" in press("off")
    window.close()


def test_the_settings_page_says_how_many_resolvers_there_are():
    """The list is complete, and the page says so. The owner took a list of 36 for a part of a longer one."""
    from resolvent.gui.app import QML_DIR

    text = (QML_DIR / "pages" / "settings" / "ResolversSection.qml").read_text(encoding="utf-8")
    assert "This is the whole list: " in text and "None is hidden." in text


def test_engine_flag_without_link_is_refused():
    assert main(["--engine"]) == 2


def test_engine_answers_ping_and_stops_cleanly():
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        reply = engine.request({"cmd": "ping"})
        assert reply == {"event": "pong", "ok": True, "version": identity.VERSION}
        bad = engine.request({"cmd": "nonsense"})
        assert bad["ok"] is False
    finally:
        code = engine.stop()
    assert code == 0


def test_engine_link_rejects_a_wrong_key():
    engine = EngineProcess()
    try:
        with pytest.raises((AuthenticationError, EOFError, ConnectionError, OSError)):
            import threading

            threading.Thread(target=lambda: _accept_quietly(engine), daemon=True).start()
            Client(engine.address, authkey=b"wrong key, not the one the window made")
    finally:
        engine.listener.close()


def _accept_quietly(engine: EngineProcess) -> None:
    try:
        engine.listener.accept()
    except Exception:  # noqa: BLE001
        pass


def test_window_opens_with_icon_and_minimum_size():
    from resolvent.gui.app import MIN_HEIGHT, MIN_WIDTH, create_application, create_main_window

    app = create_application(["test"])
    window = create_main_window()
    window.show()
    app.processEvents()
    assert window.windowTitle() == "Resolvent"
    assert not window.windowIcon().isNull()
    assert (window.minimumWidth(), window.minimumHeight()) == (MIN_WIDTH, MIN_HEIGHT)
    window.close()


def test_self_test_passes_from_source(tmp_path):
    out = tmp_path / "selftest.json"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", RESOLVENT_SELFTEST_OFFLINE="1")
    result = subprocess.run([sys.executable, "-m", "resolvent", "--self-test", "--out", str(out)],
                            env=env, capture_output=True, text=True, timeout=180)
    report = json.loads(out.read_text())
    assert result.returncode == 0, report
    assert report["passed"] is True
    statuses = {c["name"]: c["status"] for c in report["checks"]}
    assert statuses["identity"] == statuses["resources"] == statuses["window"] == statuses["engine"] == "pass"


def test_engine_commands_config_estimate_runs_and_watch(tmp_path, monkeypatch):
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        cat = engine.call("config")
        ids = [r["id"] for r in cat["resolvers"]]
        assert "cloudflare" in ids and "network-default" in ids
        assert {p["name"] for p in cat["profiles"]} == {"quick", "standard", "thorough", "overnight"}
        est = engine.call("estimate", profile="standard",
                          choices={"resolvers": ["cloudflare", "google"], "protocols": ["udp", "doh"],
                                   "family": "ipv4", "budget": "household"})
        assert est["estimate"]["units"] == 4 and est["estimate"]["total_s"] > 0
        assert engine.call("runs") == []
        watch = engine.call("watch")
        assert watch["watching"] is True
        with pytest.raises(RuntimeError):
            engine.call("summary", run_id="does-not-exist")
        first = engine.call("detect", timeout=60)["network"]
        net = engine.call("network_update", name="Home Wi-Fi", kind="mobile", peak_hours=[18, 24])
        assert (net["name"], net["kind"], net["peak_hours"], net["known"]) == ("Home Wi-Fi", "mobile", [18, 24], True)
        again = engine.call("detect", timeout=60)["network"]
        for bad in ({"name": ""}, {"kind": "office"}, {"peak_hours": [23, 19]}, {"peak_hours": [0, 25]}):
            with pytest.raises(RuntimeError):
                engine.call("network_update", **bad)
        # On failure, show what the two scans saw (the router's MAC and the provider decide the id).
        seen = {k: (first.get(k), again.get(k)) for k in ("id", "gateway", "gateway_mac", "dns", "adapter")}
        seen["asn"] = ((first.get("public4") or {}).get("asn"), (again.get("public4") or {}).get("asn"))
        if again["id"] != first["id"] and not first["gateway_mac"] and not again["gateway_mac"] \
                and seen["asn"][0] != seen["asn"][1] and "" in seen["asn"]:
            # No router MAC, and the provider lookup failed in one scan: by design nothing then identifies
            # a network safely (test_windows_detection covers each rule). Say so instead of passing.
            pytest.skip(f"this machine's network cannot be identified between these two scans: {seen}")
        assert (again["name"], again["kind"], again["peak_hours"]) == ("Home Wi-Fi", "mobile", [18, 24]), seen
    finally:
        assert engine.stop() == 0


def test_your_own_resolvers_and_names(tmp_path, monkeypatch):
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        mine = {"id": "my-dns", "name": "My DNS", "operator": "Me", "kind": "public", "filtering": "none",
                "default": False, "endpoint": [{"protocol": "udp", "ips": ["192.0.2.53"]},
                                               {"protocol": "dot", "ips": ["192.0.2.53"], "host": "dns.example.net"}]}
        cat = engine.call("resolver_save", resolver=mine)
        assert "my-dns" in [r["id"] for r in cat["resolvers"]]
        listed = {r["id"]: r for r in engine.call("resolver_list")}
        assert listed["my-dns"]["source"] == "yours" and listed["cloudflare"]["source"] == "built in"
        # a broken resolver is refused and nothing is saved
        bad = dict(mine, id="broken", endpoint=[{"protocol": "dot", "ips": ["192.0.2.1"]}])
        with pytest.raises(RuntimeError, match="needs a host"):
            engine.call("resolver_save", resolver=bad)
        assert "broken" not in [r["id"] for r in engine.call("resolver_list")]
        # hide and show a built-in resolver; this network's DNS cannot be hidden
        cat = engine.call("resolver_hide", id="google", hidden=True)
        assert "google" not in [r["id"] for r in cat["resolvers"]]
        assert {r["id"]: r for r in engine.call("resolver_list")}["google"]["hidden"] is True
        cat = engine.call("resolver_hide", id="google", hidden=False)
        assert "google" in [r["id"] for r in cat["resolvers"]]
        with pytest.raises(RuntimeError):
            engine.call("resolver_hide", id="network-default", hidden=True)
        cat = engine.call("resolver_remove", id="my-dns")
        assert "my-dns" not in [r["id"] for r in cat["resolvers"]]
        # your own names
        cat = engine.call("names_save", names=["Example.ORG", "example.org", "intranet.example.net"])
        sets = {s["id"]: s for s in cat["domain_sets"]}
        assert sets["your-names"]["names"] == 2 and sets["your-names"]["default"] is True
        assert engine.call("names_get")["names"] == ["example.org", "intranet.example.net"]
        with pytest.raises(RuntimeError):
            engine.call("names_save", names=["not a name!"])
        cat = engine.call("names_save", names=[])
        assert "your-names" not in {s["id"] for s in cat["domain_sets"]}
    finally:
        assert engine.stop() == 0


def test_the_engine_writes_its_errors_to_a_log_and_keeps_the_previous_one(tmp_path, monkeypatch):
    """The engine has no console, so its error output goes to engine.log in the settings folder, and the log
    of the start before is kept as engine.old.log (a crash can be read after Resolvent is opened again)."""
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    logs = tmp_path / "settings"
    for _ in range(2):
        engine = EngineProcess()
        engine.start(timeout=60)
        try:
            assert engine.request({"cmd": "ping"})["ok"] is True
        finally:
            engine.stop()
    assert (logs / "engine.log").read_text(encoding="utf-8").startswith("Resolvent ")
    assert (logs / "engine.old.log").read_text(encoding="utf-8").startswith("Resolvent ")


def test_every_sample_test_builds_both_reports(tmp_path, monkeypatch):
    """The sample tests use the real result format, so the reports (and the window) read them like real ones.
    A sample missing a field once made report.html fail without a word."""
    from resolvent import report
    from resolvent.gui import sampledata

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    made = sampledata.write()
    assert len(made) == 7       # six Standard and Quick tests, and one Custom
    for run_id in made:
        data = json.loads((tmp_path / "reports" / "runs" / run_id / "summary.json").read_text(encoding="utf-8"))
        page = report.html_report(data)
        from html import escape
        assert "Made with Resolvent" in page and escape(data["units"][0]["label"]) in page
        assert "Made with Resolvent" in report.text_summary(data)


def test_settings_pages_save_what_is_allowed_and_refuse_the_rest(tmp_path, monkeypatch):
    """Speed limits (down freely, up by 20% at most), the Custom length, scoring, lists of names, websites
    and devices: each saves through the engine, and a bad value is refused with nothing written."""
    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        st = engine.call("settings_get")
        home = st["limits"]["household"]
        assert home["ranges"]["total_qps"]["max"] == 24.0 and home["ranges"]["per_unit_qps"]["max"] == 2.4
        assert st["limits"]["mobile"]["ranges"]["total_qps"]["max"] == 6.0
        low = dict(home["values"], total_qps=0.5, per_unit_qps=0.1)
        st = engine.call("limits_save", budget="household", values=low)
        assert st["limits"]["household"]["values"]["total_qps"] == 0.5 and st["limits"]["household"]["changed"]
        for bad in (dict(low, total_qps=24.5), dict(low, total_qps=0.4), dict(low, per_unit_qps=0.6)):
            with pytest.raises(RuntimeError):
                engine.call("limits_save", budget="household", values=bad)
        assert engine.call("settings_get")["limits"]["household"]["values"]["total_qps"] == 0.5
        st = engine.call("limits_save", budget="household", reset=True)
        assert st["limits"]["household"]["values"]["total_qps"] == 20.0 and not st["limits"]["household"]["changed"]

        custom = dict(st["custom_template"], sample_names=40, repeats=10, uncached=6, rounds=3, round_interval_min=30)
        st = engine.call("custom_save", profile=custom)
        assert st["custom_saved"] and st["custom"]["rounds"] == 3
        assert "custom" in [p["name"] for p in engine.call("config")["profiles"]]
        with pytest.raises(RuntimeError):
            engine.call("custom_save", profile=dict(custom, rounds=99))
        with pytest.raises(RuntimeError):
            engine.call("custom_save", profile=dict(custom, domain_sets=["no-such-list"]))
        assert not engine.call("custom_save", remove=True)["custom_saved"]

        st = engine.call("analysis_save", analysis=dict(st["analysis"], popular_weight=0.7, min_samples=30))
        assert st["analysis"]["popular_weight"] == 0.7 and st["analysis"]["min_samples"] == 30
        with pytest.raises(RuntimeError):
            engine.call("analysis_save", analysis=dict(st["analysis"], reliability_floor=0.5))
        assert engine.call("analysis_save", reset=True)["analysis"] == st["analysis_defaults"]

        new = {"id": "my-sites", "description": "Sites I use", "names": ["https://Example.org/path", "example.org."]}
        st = engine.call("set_save", set=new, new=True)
        mine = next(s for s in st["sets"] if s["id"] == "my-sites")
        assert mine["names"] == ["example.org"] and mine["source"] == "yours"
        with pytest.raises(RuntimeError, match="Line 2"):
            engine.call("set_save", set=dict(new, names=["ok.example", "not a name!"]))
        with pytest.raises(RuntimeError):
            engine.call("set_save", set=dict(new, id="global"), new=True)
        gl = next(s for s in st["sets"] if s["id"] == "global")
        st = engine.call("set_save", set=dict(gl, names=gl["names"][:5]))
        assert next(s for s in st["sets"] if s["id"] == "global")["source"] == "changed"
        st = engine.call("set_remove", id="global")
        assert next(s for s in st["sets"] if s["id"] == "global")["source"] == "built in"

        t = st["targets"]
        with pytest.raises(RuntimeError):
            engine.call("targets_save", http=t["http"] + [{"url": "http://plain.example/"}], uncached_zone=t["uncached_zone"])
        st = engine.call("targets_save", http=t["http"][:2], uncached_zone=t["uncached_zone"][:3])
        assert st["targets_changed"] and len(st["targets"]["http"]) == 2
        assert not engine.call("targets_save", reset=True)["targets_changed"]

        devs = st["devices"]
        spec = next(x["spec"] for x in st["specs"] if x["spec"].startswith("cloudflare@") and x["protocol"] == "udp")
        devs[1] = dict(devs[1], current=[spec])
        st = engine.call("devices_save", devices=devs)
        assert st["devices"][1]["current"] == [spec] and st["devices_changed"]
        with pytest.raises(RuntimeError):
            engine.call("devices_save", devices=[dict(devs[1], current=["nobody@192.0.2.9/udp"])])
        assert not engine.call("devices_save", reset=True)["devices_changed"]
    finally:
        assert engine.stop() == 0


def test_the_resolver_editor_lines_save_and_open_again_unchanged(tmp_path, monkeypatch):
    """What the editor sends (its lines turned into endpoints, with a port, a DoH path and fixed addresses for
    a name) is accepted by the engine, and opens in the editor again as the same lines."""
    from resolvent import addresses as A

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    text = "9.9.9.9\n[2620:fe::fe]:5353\ntls://dns.quad9.net\nhttps://dns.quad9.net/dns-query\nquic://dns.quad9.net:784"
    pins = "dns.quad9.net 9.9.9.9 149.112.112.112"
    eps = A.to_endpoints(A.parse_text(text), A.parse_pins(pins))
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        engine.call("resolver_save", resolver={"id": "my-quad9", "name": "My Quad9", "operator": "Quad9", "kind": "public",
                                               "filtering": "security", "default": False, "endpoint": eps})
        saved = {r["id"]: r for r in engine.call("resolver_list")}["my-quad9"]["resolver"]["endpoint"]
        assert A.to_endpoints(A.parse_text(A.from_endpoints(saved)), A.parse_pins(A.pins_from_endpoints(saved))) == eps
        assert A.pins_from_endpoints(saved) == pins
        st = engine.call("settings_get")
        assert any(x["spec"] == "my-quad9@9.9.9.9/udp" for x in st["specs"])
    finally:
        assert engine.stop() == 0


def test_the_ui_test_clicks_labels_the_window_has():
    """A reworded label would otherwise show up only in the Windows build, an hour later."""
    from resolvent.gui import uitest
    from tests.conftest import ROOT

    qml = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src/resolvent/gui/qml").rglob("*.qml"))
    assert [x for x in uitest.CONFIRMS + uitest.BUTTONS if f'"{x}"' not in qml] == []


def test_an_error_in_an_unattended_command_ends_with_a_report(tmp_path, monkeypatch):
    """The packaged Windows app would otherwise show a message box and wait for a click."""
    import json

    from resolvent import selftest

    def broken(_out):
        raise AttributeError("no such part")

    monkeypatch.setattr(selftest, "run", broken)
    out = tmp_path / "report.json"
    assert main(["--self-test", "--out", str(out)]) == 1
    assert "no such part" in json.loads(out.read_text(encoding="utf-8"))["error"]
    assert main(["--self-test"]) == 1
    assert main(["--self-test", "--out", str(tmp_path / "missing" / "report.json")]) == 1


def test_an_error_in_the_window_test_is_a_failed_step(tmp_path):
    """Runs in its own process, because the window test ends its process itself."""
    import json
    import subprocess
    import sys

    out = tmp_path / "ui.json"
    code = ("import resolvent.gui.app as a, resolvent.gui.uitest as u\n"
            "make = a.MainWindow\n"
            "a.MainWindow = lambda start_engine: make(start_engine=False)\n"
            "u._drive = lambda *_: 1 / 0\n"
            f"u.run({str(out)!r})\n")
    assert subprocess.run([sys.executable, "-c", code], timeout=120, check=False).returncode == 1
    report = json.loads(out.read_text(encoding="utf-8"))
    assert not report["passed"] and "ZeroDivisionError" in report["steps"][-1]["detail"]


def test_taskbar_progress_says_whether_it_worked():
    from resolvent.gui import desktop

    assert desktop.Progress().ok is False       # nothing was shown yet
