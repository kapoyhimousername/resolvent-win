"""Windows 11 window effects through DWM: the Mica backdrop and a title bar that matches light or dark.

apply(window, dark) returns True when Windows accepted Mica. The window then draws a see-through canvas so the
backdrop shows. On older Windows, or when Windows refuses, the window keeps an opaque canvas.
"""

from __future__ import annotations

import ctypes
import os
import sys
from typing import Any

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMSBT_NONE = 1         # no backdrop
DWMSBT_MAINWINDOW = 2   # Mica


class MARGINS(ctypes.Structure):
    _fields_ = [("left", ctypes.c_int), ("right", ctypes.c_int), ("top", ctypes.c_int), ("bottom", ctypes.c_int)]


def _set(hwnd: int, attr: int, value: int) -> bool:
    v = ctypes.c_int(value)
    dwm = ctypes.WinDLL("dwmapi")
    return dwm.DwmSetWindowAttribute(ctypes.c_void_p(hwnd), attr, ctypes.byref(v), ctypes.sizeof(v)) == 0


def set_dark_title_bar(window: Any, dark: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        _set(int(window.winId()), DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if dark else 0)
    except OSError:
        pass


def transparency_on() -> bool:
    """Settings > Personalization > Colors > Transparency effects. With it off, Windows draws Mica as a flat
    gray of its own, so the window uses its own opaque background instead."""
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            value, _ = winreg.QueryValueEx(k, "EnableTransparency")
        return bool(value)
    except (ImportError, OSError):
        return True     # the Windows default


def apply(window: Any, dark: bool) -> bool:
    if sys.platform != "win32":
        return False
    try:
        hwnd = int(window.winId())
        set_dark_title_bar(window, dark)
        if not transparency_on():
            _set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_NONE)   # undo Mica if it was on before
            return False
        if os.environ.get("RESOLVENT_EXTEND_FRAME", "1") != "0":   # "0" is for the desktop screenshot tests only
            dwm = ctypes.WinDLL("dwmapi")
            m = MARGINS(-1, -1, -1, -1)
            dwm.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(m))
        return _set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW)
    except OSError:
        return False


# ---------------------------------------------------------------- taskbar progress (ITaskbarList3)

class _GUID(ctypes.Structure):
    _fields_ = [("d1", ctypes.c_uint32), ("d2", ctypes.c_uint16), ("d3", ctypes.c_uint16), ("d4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text: str) -> _GUID:
        import uuid

        u = uuid.UUID(text)
        g = cls()
        g.d1, g.d2, g.d3 = u.fields[0], u.fields[1], u.fields[2]
        g.d4[:] = list(u.bytes[8:])
        return g


CLSID_TASKBARLIST = "56FDF344-FD6D-11D0-958A-006097C9A090"
IID_ITASKBARLIST3 = "EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF"
# Slots in the ITaskbarList3 table of functions: IUnknown (0 to 2), ITaskbarList (3 to 7),
# ITaskbarList2 (8), then ITaskbarList3: SetProgressValue (9) and SetProgressState (10).
_HRINIT, _SET_VALUE, _SET_STATE = 3, 9, 10
TBPF = {"none": 0, "indeterminate": 1, "normal": 2, "error": 4, "paused": 8}


class TaskbarProgress:
    """The green bar in the app's taskbar button while a test runs. Does nothing outside Windows, and any
    failure only turns it off (it never stops the app)."""

    def __init__(self) -> None:
        self._ptr: ctypes.c_void_p | None = None
        self.ok = False

    def _call(self, slot: int, *args: Any) -> int:
        if self._ptr is None:
            raise OSError("no taskbar object")
        vtbl = ctypes.cast(ctypes.cast(self._ptr, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        argtypes = [ctypes.c_void_p] + [type(a) for a in args]
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, *argtypes)(vtbl[slot])
        return int(fn(self._ptr, *args))

    def _ensure(self) -> bool:
        if self._ptr is not None or sys.platform != "win32":
            return self._ptr is not None
        try:
            ole = ctypes.WinDLL("ole32")
            ole.CoInitializeEx(None, 2)   # apartment threaded, as the window's thread already is
            ptr = ctypes.c_void_p()
            clsid, iid = _GUID.parse(CLSID_TASKBARLIST), _GUID.parse(IID_ITASKBARLIST3)
            hr = ole.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(ptr))   # CLSCTX_INPROC_SERVER
            if hr != 0 or not ptr.value:
                return False
            self._ptr = ptr
            self.ok = self._call(_HRINIT) == 0
            return self.ok
        except OSError:
            return False

    def set(self, hwnd: int, value: float | None, state: str = "normal") -> bool:
        """value from 0 to 1, or None to leave it. state: none, indeterminate, normal, paused, error."""
        if not self._ensure():
            return False
        try:
            h = ctypes.c_void_p(hwnd)
            ok = self._call(_SET_STATE, h, ctypes.c_int(TBPF.get(state, 2))) == 0
            if value is not None and state in ("normal", "paused", "error"):
                done = max(0, min(1000, int(round(value * 1000))))
                ok = self._call(_SET_VALUE, h, ctypes.c_ulonglong(done), ctypes.c_ulonglong(1000)) == 0 and ok
            return ok
        except OSError:
            return False


class _FLASHWINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("hwnd", ctypes.c_void_p), ("dwFlags", ctypes.c_uint),
                ("uCount", ctypes.c_uint), ("dwTimeout", ctypes.c_uint)]


FLASHW_ALL, FLASHW_TIMERNOFG = 0x3, 0xC


def flash(hwnd: int) -> bool:
    """Flash the taskbar button until the window comes to the front, as Windows apps do when something
    finished while you worked elsewhere. Nothing happens when the window is already in front."""
    if sys.platform != "win32":
        return False
    try:
        info = _FLASHWINFO(ctypes.sizeof(_FLASHWINFO), ctypes.c_void_p(hwnd), FLASHW_ALL | FLASHW_TIMERNOFG, 0, 0)
        ctypes.WinDLL("user32").FlashWindowEx(ctypes.byref(info))
        return True
    except OSError:
        return False


# ---------------------------------------------------------------- setting changes in Windows

ACCESSIBILITY_KEY = r"Software\Microsoft\Accessibility"                              # TextScaleFactor
PERSONALIZE_KEY = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"    # EnableTransparency


def watch_user_keys(keys: list[str], on_change: Any) -> list[Any]:
    """Call on_change(key) from a background thread whenever a value under one of these HKEY_CURRENT_USER
    keys changes (RegNotifyChangeKeyValue: Windows wakes the thread, nothing is polled). Returns the threads.
    Does nothing outside Windows."""
    if sys.platform != "win32":
        return []
    import threading
    import winreg

    advapi = ctypes.WinDLL("advapi32")
    REG_NOTIFY_CHANGE_LAST_SET = 0x4

    def loop(key: str) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_NOTIFY | winreg.KEY_READ) as k:
                while True:
                    rc = advapi.RegNotifyChangeKeyValue(ctypes.c_void_p(int(k)), False, REG_NOTIFY_CHANGE_LAST_SET,
                                                        None, False)
                    if rc != 0:
                        return
                    on_change(key)
        except OSError:
            return

    threads = []
    for key in keys:
        t = threading.Thread(target=loop, args=(key,), name=f"watch {key}", daemon=True)
        t.start()
        threads.append(t)
    return threads
