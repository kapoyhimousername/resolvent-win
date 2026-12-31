"""The window's side of the engine link.

Backend starts the engine process, sends it commands, and turns its replies and events into Qt signals that
QML can use. A reader thread waits on the pipe, so the window never blocks while the engine works.

QML calls `backend.call("detect", {...})` and gets the result in `replied(id, ok, data)`; events arrive in
`runEvent(data)` and `networkEvent(data)`.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from resolvent import identity, winshell
from resolvent.engine.link import EngineProcess, send

# Windows settings pages the window offers buttons for (ms-settings URIs).
SETTINGS_PAGES = {
    "location": "ms-settings:privacy-location",
    "wifi": "ms-settings:network-wifi",
    "ethernet": "ms-settings:network-ethernet",
    "adapters": "ms-settings:network-advancedsettings",
    "network": "ms-settings:network-status",
    "vpn": "ms-settings:network-vpn",
    "power": "ms-settings:powersleep",
    "update": "ms-settings:windowsupdate",
    "security": "windowsdefender:",
    "colors": "ms-settings:colors",
    "proxy": "ms-settings:network-proxy",
    "apps": "ms-settings:appsfeatures",
}


def as_json(data: Any) -> str:
    """A reply as JSON text. QML parses it into its own objects, which it then reads several times faster than
    Python ones: a large test opens in half the time. Written on the reader's thread, not the window's."""
    try:
        return json.dumps(data, allow_nan=False, default=str)
    except ValueError:      # NaN and infinity are not JSON: they become null
        return json.dumps(json.loads(json.dumps(data, default=str), parse_constant=lambda _c: None))


def plain(v: Any) -> Any:
    """QML hands over JavaScript values as QJSValue. Turn them into plain dicts and lists for JSON."""
    if hasattr(v, "toVariant"):
        v = v.toVariant()
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def _ui_file() -> Any:
    from resolvent import paths

    return paths.settings_dir() / "window.json"


def load_ui() -> dict[str, Any]:
    """Window preferences: theme, size, position."""
    try:
        data = json.loads(_ui_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_ui(changes: dict[str, Any]) -> None:
    data = load_ui()
    data.update(changes)
    f = _ui_file()
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(data, indent=1), encoding="utf-8")
    except OSError:
        pass


class Backend(QObject):
    replied = Signal(int, bool, str)        # id, ok, and the data or the reason it failed, as JSON text (as_json)
    runEvent = Signal("QVariant")  # type: ignore[arg-type]
    networkEvent = Signal("QVariant")  # type: ignore[arg-type]
    engineFailed = Signal(str)
    readyChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.engine: EngineProcess | None = None
        self._next = 1
        self._lock = threading.Lock()
        self._ready = False

    # ------------------------------------------------------------ engine
    @Slot()
    def start(self) -> None:
        threading.Thread(target=self._start, daemon=True).start()

    def _start(self) -> None:
        try:
            eng = EngineProcess()
            eng.start(timeout=60)
            self.engine = eng
        except Exception as e:  # noqa: BLE001
            self.engineFailed.emit(f"The test engine did not start: {type(e).__name__}: {e}")
            return
        self._ready = True
        self.readyChanged.emit()
        self._read_loop()

    def _read_loop(self) -> None:
        assert self.engine is not None and self.engine.conn is not None
        conn = self.engine.conn
        while True:
            try:
                data = conn.recv_bytes()
            except (EOFError, OSError, TypeError, ValueError):   # the link closed (TypeError: closed while waiting)
                if self._ready:
                    self._ready = False
                    self.readyChanged.emit()
                return
            try:
                msg = json.loads(data.decode("utf-8"))
            except ValueError:
                continue
            ev = msg.get("event")
            if ev == "run":
                self.runEvent.emit(msg.get("data"))
            elif ev == "network":
                self.networkEvent.emit(msg.get("data"))
            elif "id" in msg:
                self.replied.emit(int(msg["id"]), bool(msg.get("ok")),
                                  as_json(msg.get("data") if msg.get("ok") else msg.get("detail", "")))

    @Slot(str, "QVariant", result=int)
    def call(self, cmd: str, params: Any = None) -> int:
        """Send a command. Returns its id. The reply arrives in `replied`."""
        with self._lock:
            mid = self._next
            self._next += 1
        msg: dict[str, Any] = {"cmd": cmd, "id": mid}
        params = plain(params)
        if isinstance(params, dict):
            msg.update(params)
        if not (self.engine and self.engine.conn):
            self.replied.emit(mid, False, as_json("The test engine is not running."))
            return mid
        try:
            with self._lock:
                send(self.engine.conn, msg)
        except OSError as e:
            self.replied.emit(mid, False, as_json(f"The test engine stopped: {e}"))
        return mid

    def stop(self) -> None:
        if self.engine:
            self.engine.stop()
            self.engine = None

    def _get_ready(self) -> bool:
        return self._ready

    ready = Property(bool, _get_ready, notify=readyChanged)
    windows = Property(bool, lambda s: winshell.IS_WINDOWS, constant=True)        # else Linux
    system = Property(str, lambda s: identity.SYSTEM, constant=True)              # "Windows" or "Linux", for texts

    # ------------------------------------------------------------ helpers for QML
    @staticmethod
    def _short_paths() -> dict[str, str]:
        """The folders as the texts name them."""
        from resolvent import paths

        home, out = Path.home(), {}
        for key, p in (("reports", paths.reports_dir() / "runs"), ("settings", paths.settings_dir())):
            if winshell.IS_WINDOWS:
                out[key] = {"reports": r"Documents\Resolvent\runs", "settings": r"%APPDATA%\Resolvent"}[key]
            else:
                out[key] = f"~/{p.relative_to(home)}" if p.is_relative_to(home) else str(p)
        return out

    shortPaths = Property("QVariantMap", lambda s: s._short_paths(), constant=True)  # type: ignore[arg-type]  # noqa: N815

    @Slot(str, result=bool)
    def openSettings(self, page: str) -> bool:  # noqa: N802
        if not winshell.IS_WINDOWS:
            from resolvent.gui import linuxfx

            return linuxfx.open_page(page)
        uri = SETTINGS_PAGES.get(page, page)
        return QDesktopServices.openUrl(QUrl(uri))

    @Slot(result=bool)
    def openTaskManager(self) -> bool:  # noqa: N802
        """Task Manager or the system monitor, to find and close apps that use the network during a test."""
        if not winshell.IS_WINDOWS:
            from resolvent.gui import linuxfx

            return linuxfx.open_page("tasks")
        from PySide6.QtCore import QProcess

        ok, _pid = QProcess.startDetached("taskmgr.exe", [])
        return bool(ok)

    @Slot(str, result=bool)
    def openUrl(self, url: str) -> bool:  # noqa: N802
        return QDesktopServices.openUrl(QUrl(url))

    @Slot("QVariant", result=str)
    def localPath(self, url: Any) -> str:  # noqa: N802
        """A file:/// URL from a file or folder dialog, as a path of this system."""
        return QUrl(url).toLocalFile() if not isinstance(url, QUrl) else url.toLocalFile()

    @Slot(str, result=bool)
    def openFolder(self, path: str) -> bool:  # noqa: N802
        return QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @Slot(result="QVariantMap")
    def paths(self) -> dict[str, str]:
        from resolvent import paths

        for d in (paths.reports_dir(), paths.settings_dir()):
            d.mkdir(parents=True, exist_ok=True)
        return {"reports": str(paths.reports_dir()), "settings": str(paths.settings_dir())}

    @Slot(result="QVariantMap")
    def loadUi(self) -> dict[str, Any]:  # noqa: N802
        return load_ui()

    @Slot("QVariantMap")
    def saveUi(self, changes: Any) -> None:  # noqa: N802
        save_ui(plain(changes))

    # ------------------------------------------------------------ checks while you type (the engine repeats them on save)
    @Slot(str, str, result="QVariantMap")
    def checkAddresses(self, text: str, pins: str) -> dict[str, Any]:  # noqa: N802
        """The resolver editor's two boxes: each server line explained or refused, each fixed-address line
        checked, and the protocols the lines give."""
        from resolvent import addresses

        lines = addresses.parse_text(text)
        servers = [x for x in lines if x.kind == "server"]
        hosts = [x.host for x in servers if x.host and not x.error and x.protocols[0] not in ("udp", "tcp")]
        prows = addresses.parse_pins(pins, hosts)
        protos = sorted({p for x in servers if not x.error for p in x.protocols},
                        key=list(addresses.DEFAULT_PORTS).index)
        return {"lines": [dict(x.to_dict(), number=i + 1) for i, x in enumerate(lines)],
                "pins": [dict(r, number=i + 1) for i, r in enumerate(prows)],
                "errors": sum(1 for x in lines if x.error) + sum(1 for r in prows if r["error"]),
                "servers": sum(1 for x in servers if not x.error), "protocols": protos}

    @Slot(str, str, "QVariant", result="QVariantList")
    def toEndpoints(self, text: str, pins: str, original: Any) -> list[dict[str, Any]]:  # noqa: N802
        """Endpoints for resolver_save. An endpoint the resolver had before keeps its 'optional' mark (a
        protocol the server may not offer at every address)."""
        from resolvent import addresses

        eps = addresses.to_endpoints(addresses.parse_text(text), addresses.parse_pins(pins))
        old = plain(original) or []
        for e in eps:
            for o in old:
                if o.get("optional") and all(o.get(k) == e.get(k) for k in ("protocol", "host")):
                    e["optional"] = True
        return eps

    @Slot("QVariant", result="QVariantMap")
    def fromEndpoints(self, endpoints: Any) -> dict[str, str]:  # noqa: N802
        from resolvent import addresses

        eps = plain(endpoints) or []
        return {"lines": addresses.from_endpoints(eps), "pins": addresses.pins_from_endpoints(eps)}

    @Slot(str, result="QVariantMap")
    def checkNames(self, text: str) -> dict[str, Any]:  # noqa: N802
        from resolvent import settingsrules

        return settingsrules.check_names(text.split("\n"))

    @Slot(str, "QVariant", "QVariant", result="QVariantList")
    def checkSetting(self, kind: str, value: Any, extra: Any) -> list[dict[str, str]]:  # noqa: N802
        """Problems with one settings form: limits, custom, analysis, targets, device, or set."""
        from resolvent import settingsrules as R

        v, x = plain(value) or {}, plain(extra)
        if kind == "limits":
            return R.check_limits(v, x or {})
        if kind == "custom":
            return R.check_custom(v, set(x or []))
        if kind == "analysis":
            return R.check_analysis(v)
        if kind == "targets":
            return R.check_targets(v)
        if kind == "device":
            return R.check_device(v, set(x or []))
        if kind == "set":
            return R.check_set(v, set(x or []))
        return [{"field": "", "error": f"Unknown form {kind}"}]

    @Slot(str)
    def copyText(self, text: str) -> None:  # noqa: N802
        """Put text on the clipboard (the results table, for a spreadsheet)."""
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(text)

    @Slot(result="QVariantMap")
    def identity(self) -> dict[str, str]:
        commit, date = identity.build()
        day = datetime.fromisoformat(date) if date else None
        return {"name": identity.APP_NAME, "version": identity.VERSION, "publisher": identity.PUBLISHER,
                "author": identity.AUTHOR_FULL_NAME, "copyright": identity.COPYRIGHT,
                "build": f"Build {commit} of {day.day} {day:%B %Y}" if commit and day else "",
                "email": identity.CONTACT_EMAIL, "facebook": identity.CONTACT_FACEBOOK,
                "discord": identity.CONTACT_DISCORD, "repo": identity.REPOSITORY_URL}
