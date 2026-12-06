"""The window's side of the engine link.

Backend starts the engine process, sends it commands, and turns its replies and events into Qt signals that
QML can use. A reader thread waits on the pipe, so the window never blocks while the engine works.

QML calls `backend.call("detect", {...})` and gets the result in `replied(id, ok, data)`; events arrive in
`runEvent(data)` and `networkEvent(data)`.
"""

from __future__ import annotations

import json
import threading
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from resolvent import identity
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
    replied = Signal(int, bool, "QVariant")  # type: ignore[arg-type]  # id, ok, data or the reason it failed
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
                                  msg.get("data") if msg.get("ok") else msg.get("detail", ""))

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
            self.replied.emit(mid, False, "The test engine is not running.")
            return mid
        try:
            with self._lock:
                send(self.engine.conn, msg)
        except OSError as e:
            self.replied.emit(mid, False, f"The test engine stopped: {e}")
        return mid

    def stop(self) -> None:
        if self.engine:
            self.engine.stop()
            self.engine = None

    def _get_ready(self) -> bool:
        return self._ready

    ready = Property(bool, _get_ready, notify=readyChanged)

    # ------------------------------------------------------------ helpers for QML
    @Slot(str, result=bool)
    def openSettings(self, page: str) -> bool:  # noqa: N802
        uri = SETTINGS_PAGES.get(page, page)
        return QDesktopServices.openUrl(QUrl(uri))

    @Slot(result=bool)
    def openTaskManager(self) -> bool:  # noqa: N802
        """Task Manager, to find and close apps that use the network during a test."""
        from PySide6.QtCore import QProcess

        ok, _pid = QProcess.startDetached("taskmgr.exe", [])
        return bool(ok)

    @Slot(str, result=bool)
    def openUrl(self, url: str) -> bool:  # noqa: N802
        return QDesktopServices.openUrl(QUrl(url))

    @Slot("QVariant", result=str)
    def localPath(self, url: Any) -> str:  # noqa: N802
        """A file:/// URL from a file or folder dialog, as a Windows path."""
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

    @Slot(result="QVariantMap")
    def identity(self) -> dict[str, str]:
        return {"name": identity.APP_NAME, "version": identity.VERSION, "publisher": identity.PUBLISHER,
                "author": identity.AUTHOR_FULL_NAME, "copyright": identity.COPYRIGHT,
                "email": identity.CONTACT_EMAIL, "facebook": identity.CONTACT_FACEBOOK,
                "discord": identity.CONTACT_DISCORD, "repo": identity.REPOSITORY_URL}
