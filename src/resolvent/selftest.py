"""Built-in self-test, run with `Resolvent.exe --self-test --out result.json`.

The Windows mock build runs it after a silent install. It checks that the installed app has the
right identity, that its icon resources load, that the window opens, and that the engine starts
and answers. Each check passes, fails, or is skipped when it cannot apply (for example the
version resource when running from source).
"""

from __future__ import annotations

import json
import os
import platform
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from resolvent import identity, winshell


@dataclass
class Check:
    name: str
    status: str  # "pass", "fail", or "skip"
    detail: str = ""


@dataclass
class Report:
    app: str = identity.APP_NAME
    version: str = identity.VERSION
    frozen: bool = bool(getattr(sys, "frozen", False))
    executable: str = sys.executable
    os_platform: str = field(default_factory=platform.platform)
    python: str = field(default_factory=platform.python_version)
    started: float = field(default_factory=time.time)
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.status != "fail" for c in self.checks)


def _run(report: Report, name: str, func: Callable[[], tuple[str, str]]) -> None:
    try:
        status, detail = func()
    except Exception as exc:  # noqa: BLE001 - a self-test reports every failure
        status, detail = "fail", f"{type(exc).__name__}: {exc}"
    report.checks.append(Check(name, status, detail))


def check_identity() -> tuple[str, str]:
    import resolvent

    if resolvent.__version__ != identity.VERSION:
        return "fail", f"package version {resolvent.__version__} differs from {identity.VERSION}"
    return "pass", f"{identity.APP_NAME} {identity.VERSION}, taskbar ID {identity.AUMID}"


def check_taskbar_id() -> tuple[str, str]:
    if not winshell.IS_WINDOWS:
        return "skip", "only on Windows"
    winshell.set_app_user_model_id(identity.AUMID)
    got = winshell.get_app_user_model_id()
    if got != identity.AUMID:
        return "fail", f"Windows reports {got!r}"
    return "pass", got


def check_version_resource() -> tuple[str, str]:
    if not (winshell.IS_WINDOWS and getattr(sys, "frozen", False)):
        return "skip", "only in the built exe on Windows"
    info = winshell.file_version_info(sys.executable)
    expected = {
        "CompanyName": identity.PUBLISHER,
        "ProductName": identity.APP_NAME,
        "FileDescription": identity.FILE_DESCRIPTION,
        "LegalCopyright": identity.COPYRIGHT,
    }
    wrong = {k: info.get(k) for k, v in expected.items() if info.get(k) != v}
    if not info.get("ProductVersion", "").startswith(identity.VERSION):
        wrong["ProductVersion"] = info.get("ProductVersion")
    if wrong:
        return "fail", f"wrong or missing fields: {wrong}"
    return "pass", ", ".join(f"{k}={info[k]}" for k in sorted(info))


def check_resources() -> tuple[str, str]:
    from PySide6.QtGui import QImage

    import resolvent.gui.resources_rc  # noqa: F401
    from resolvent.gui.app import ICON_SIZES

    bad: list[int | str] = []
    for size in ICON_SIZES:
        image = QImage(f":/icons/resolvent-{size}.png")
        if image.isNull() or image.width() != size or not image.hasAlphaChannel():
            bad.append(size)
    banner = QImage(":/brand/about-banner.png")
    if banner.isNull() or not banner.hasAlphaChannel():
        bad.append("about-banner")
    if bad:
        return "fail", f"resources missing or wrong: {bad}"
    return "pass", f"{len(ICON_SIZES)} icon sizes and the About banner load from resources"


def check_fonts() -> tuple[str, str]:
    """The app's own fonts load, and every icon named in the window's files exists."""
    from resolvent.gui import theme
    from resolvent.gui.app import create_application, load_fonts
    from resolvent.gui.layoutcheck import missing_icons

    found = load_fonts(create_application([sys.argv[0]]))
    missing = [f for f in (theme.SANS, theme.DISPLAY, theme.MONO) if f not in found] + missing_icons()
    return ("fail", f"missing: {missing}") if missing else ("pass", ", ".join(found))


def check_window() -> tuple[str, str]:
    from resolvent.gui.app import MIN_HEIGHT, MIN_WIDTH, create_application, create_main_window

    app = create_application([sys.argv[0]])
    window = create_main_window()
    window.show()
    app.processEvents()
    problems = []
    if window.windowTitle() != identity.APP_NAME:
        problems.append(f"title is {window.windowTitle()!r}")
    if window.windowIcon().isNull() or not window.windowIcon().availableSizes():
        problems.append("window icon is empty")
    if window.minimumWidth() != MIN_WIDTH or window.minimumHeight() != MIN_HEIGHT:
        problems.append(f"minimum size is {window.minimumWidth()} x {window.minimumHeight()}")
    if window.errors:
        problems.append("QML: " + "; ".join(window.errors[:3]))
    taskbar = ""
    if sys.platform == "win32":
        # Show and clear progress on the taskbar button once, as a test does (ITaskbarList3).
        bar = window._keeper.progress
        if not (bar.set(window.window, 0.5, "normal") and bar.set(window.window, None, "none")):
            problems.append("taskbar progress did not work")
        else:
            taskbar = ", taskbar progress works"
    window.close()
    app.processEvents()
    if problems:
        return "fail", "; ".join(problems)
    return "pass", f"window opened with icon sizes {[s.width() for s in window.windowIcon().availableSizes()]}{taskbar}"


def check_settings_watch() -> tuple[str, str]:
    """The window follows text size and transparency changes through registry change notices. Check that a
    change to a key under HKEY_CURRENT_USER wakes the watcher (on a test key, removed afterwards)."""
    if sys.platform != "win32":
        return "skip", "only on Windows"
    import threading
    import winreg

    from resolvent.gui import winfx

    key = r"Software\Resolvent-selftest"
    woke = threading.Event()
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, key).Close()
    try:
        winfx.watch_user_keys([key], lambda _k: woke.set())
        time.sleep(0.5)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "probe", 0, winreg.REG_DWORD, 1)
        ok = woke.wait(5)
    finally:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
        except OSError:
            pass
    return ("pass", "a settings change wakes the watcher") if ok else ("fail", "no change notice within 5 s")


def check_engine() -> tuple[str, str]:
    from resolvent.engine.link import EngineProcess

    engine = EngineProcess()
    started = time.monotonic()
    engine.start(timeout=60)
    try:
        reply = engine.request({"cmd": "ping"}, timeout=30)
    finally:
        code = engine.stop()
    elapsed = time.monotonic() - started
    if reply.get("event") != "pong" or reply.get("version") != identity.VERSION:
        return "fail", f"unexpected reply {reply}"
    if code != 0:
        return "fail", f"engine exited with code {code}"
    from resolvent import paths

    log = paths.settings_dir() / "engine.log"
    try:
        head = log.read_text(encoding="utf-8").splitlines()[:1]
    except OSError as e:
        return "fail", f"the engine wrote no log ({type(e).__name__}: {e})"
    if not head or not head[0].startswith(f"Resolvent {identity.VERSION} engine started"):
        return "fail", f"the engine log starts with {head[:1]!r}"
    return "pass", f"engine answered and stopped cleanly in {elapsed:.1f} s, and wrote its log"


def check_engine_protocols() -> tuple[str, str]:
    """The engine sends one real query over each protocol. The check fails when the app itself is at fault:
    a crash, a broken answer, or no protocol working at all. A port that this network refuses or drops (for
    example a router that rejects DoT on purpose, or blocks QUIC) is reported as a network block."""
    from resolvent.engine.link import EngineProcess

    if os.environ.get("RESOLVENT_SELFTEST_OFFLINE"):
        return "skip", "RESOLVENT_SELFTEST_OFFLINE is set"
    engine = EngineProcess()
    engine.start(timeout=60)
    try:
        data = engine.call("probe", timeout=90)
    finally:
        engine.stop()
    network = {"refused", "timeout", "unreachable", "no-route", "eof", "connect"}

    def show(p: str, r: dict) -> str:
        if r["ok"]:
            return f"{p}: ok {r['ms']} ms"
        why = r["error"] or "no answer"
        return f"{p}: {why} (blocked by this network)" if why in network else f"{p}: {why} {r.get('detail', '')}".strip()

    parts = "; ".join(show(p, r) for p, r in data.items())
    if not any(r["ok"] for r in data.values()):
        return "fail", "no protocol worked (is this PC online?): " + parts
    broken = [p for p, r in data.items() if not r["ok"] and (r["error"] or "error") not in network]
    if broken:
        return "fail", f"{', '.join(broken)} failed in the app: " + parts
    return "pass", parts


def check_config() -> tuple[str, str]:
    from resolvent import config

    cfg = config.load_defaults()
    v6 = sum(1 for r in cfg.resolvers if any(":" in ip for e in r.endpoints for ip in e.ips))
    return "pass", (f"{len(cfg.resolvers)} resolvers ({v6} with IPv6), {len(cfg.profiles)} profiles, "
                    f"{len(cfg.devices)} devices, {len(cfg.domain_sets)} domain sets")


def check_router_parts() -> tuple[str, str]:
    """My router: SSH is in the app, and the password store keeps, returns and deletes a test entry."""
    import asyncssh

    from resolvent.router import vault

    ssh = f"asyncssh {asyncssh.__version__}"
    try:
        store = vault._backend()
        store.set_password("Resolvent self-test", "entry", "test")
        ok = store.get_password("Resolvent self-test", "entry") == "test"
        store.delete_password("Resolvent self-test", "entry")
    except Exception as e:  # noqa: BLE001
        if winshell.IS_WINDOWS:
            return "fail", f"{ssh}. Windows Credential Manager: {type(e).__name__}: {e}"
        return "pass", f"{ssh}. No password store here ({type(e).__name__}), so passwords would stay in memory"
    return ("pass", f"{ssh}, {type(store).__name__} works") if ok else ("fail", "the password store returned another value")


def _choose_qt_platform() -> None:
    """Draw off screen when Qt's offscreen plugin is available, otherwise use the normal one."""
    if os.environ.get("QT_QPA_PLATFORM"):
        return
    try:
        from PySide6.QtCore import QLibraryInfo

        plugins = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.PluginsPath)) / "platforms"
        if any("offscreen" in p.name for p in plugins.glob("*")):
            os.environ["QT_QPA_PLATFORM"] = "offscreen"
    except Exception:  # noqa: BLE001 - fall back to the default platform plugin
        pass


def run(out: str | None = None) -> int:
    _choose_qt_platform()
    report = Report()
    _run(report, "identity", check_identity)
    _run(report, "taskbar_id", check_taskbar_id)
    _run(report, "version_resource", check_version_resource)
    _run(report, "resources", check_resources)
    _run(report, "fonts", check_fonts)
    _run(report, "window", check_window)
    _run(report, "settings_watch", check_settings_watch)
    _run(report, "engine", check_engine)
    _run(report, "config", check_config)
    _run(report, "router_parts", check_router_parts)
    _run(report, "protocols", check_engine_protocols)
    data = asdict(report) | {"passed": report.passed, "finished": time.time()}
    text = json.dumps(data, indent=2)
    if out:
        Path(out).write_text(text, encoding="utf-8")
    elif sys.stdout is not None:
        print(text)
    return 0 if report.passed else 1
