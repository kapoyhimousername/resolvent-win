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
        engine.call("detect", timeout=60)
        net = engine.call("network_update", name="Home Wi-Fi", kind="mobile", peak_hours=[18, 24])
        assert (net["name"], net["kind"], net["peak_hours"], net["known"]) == ("Home Wi-Fi", "mobile", [18, 24], True)
        again = engine.call("detect", timeout=60)["network"]
        assert (again["name"], again["kind"], again["peak_hours"]) == ("Home Wi-Fi", "mobile", [18, 24])
        for bad in ({"name": ""}, {"kind": "office"}, {"peak_hours": [23, 19]}, {"peak_hours": [0, 25]}):
            with pytest.raises(RuntimeError):
                engine.call("network_update", **bad)
    finally:
        assert engine.stop() == 0
