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
    assert out.read_text().strip() == f"Resolvent {identity.VERSION}"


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
        assert watch["watching"] is (sys.platform == "win32")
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
    assert len(made) == 6
    for run_id in made:
        data = json.loads((tmp_path / "reports" / "runs" / run_id / "summary.json").read_text(encoding="utf-8"))
        page = report.html_report(data)
        from html import escape
        assert "Made with Resolvent" in page and escape(data["units"][0]["label"]) in page
        assert "Made with Resolvent" in report.text_summary(data)
