"""Windows 11 window effects through DWM: the Mica backdrop and a title bar that matches light or dark.

apply(window, dark) returns True when Windows accepted Mica. The window then draws a see-through canvas so the
backdrop shows. On older Windows, or when Windows refuses, the window keeps an opaque canvas.
"""

from __future__ import annotations

import ctypes
import sys
from typing import Any

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_SYSTEMBACKDROP_TYPE = 38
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
            return False
        dwm = ctypes.WinDLL("dwmapi")
        m = MARGINS(-1, -1, -1, -1)
        dwm.DwmExtendFrameIntoClientArea(ctypes.c_void_p(hwnd), ctypes.byref(m))
        return _set(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_MAINWINDOW)
    except OSError:
        return False
