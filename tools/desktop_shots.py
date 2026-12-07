"""Real desktop screenshots of the installed app on a Windows runner: what DWM shows on screen (the Mica
backdrop, transparency, and what maximizing does), which the app's own render cannot show.

    python tools/desktop_shots.py "C:\\...\\Resolvent.exe" OUT_DIR

Sets a bright test wallpaper and dark mode with transparency effects on, opens Resolvent at a normal
size, then takes a picture of the whole screen: normal, maximized, restored, with transparency turned
off and on again while the app is open, moved over other wallpaper colors, inactive (another window in
front), and in light mode. It also records what DWM reports for the window. Pictures and
desktop_shots.json go to OUT_DIR. Windows only.
"""
from __future__ import annotations

import ctypes
import json
import subprocess
import sys
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from PIL import Image, ImageDraw, ImageGrab

user32 = ctypes.WinDLL("user32", use_last_error=True)
dwm = ctypes.WinDLL("dwmapi")
PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
SPI_SETDESKWALLPAPER = 20
HWND_BROADCAST = 0xFFFF
WM_SETTINGCHANGE = 0x001A
WM_CLOSE = 0x0010
SW_MAXIMIZE, SW_RESTORE = 3, 9
DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_SYSTEMBACKDROP_TYPE = 9, 38


def wallpaper(path: Path) -> None:
    """Big saturated shapes, so any tint or blur from the wallpaper is easy to see."""
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), (20, 90, 200))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w // 2, h), fill=(220, 40, 60))
    for x, y, r, c in ((400, 400, 300, (250, 200, 0)), (1300, 600, 380, (0, 200, 120)), (900, 200, 160, (255, 255, 255))):
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    img.save(path)
    user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, str(path), 3)


def set_user_key(name: str, value: int) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, PERSONALIZE, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, value)
    result = wintypes.DWORD()
    user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "ImmersiveColorSet", 2, 3000, ctypes.byref(result))


def find_window(pid: int, timeout: float = 60) -> int:
    found: list[int] = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(hwnd: int, _: int) -> bool:
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            if buf.value.startswith("Resolvent"):
                found.append(hwnd)
        return True

    end = time.time() + timeout
    while time.time() < end:
        found.clear()
        user32.EnumWindows(proto(each), 0)
        if found:
            return found[0]
        time.sleep(0.5)
    raise SystemExit("The Resolvent window did not appear")


def dwm_state(hwnd: int) -> dict[str, object]:
    backdrop = ctypes.c_int(-1)
    hr = dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), DWMWA_SYSTEMBACKDROP_TYPE, ctypes.byref(backdrop), 4)
    rect = wintypes.RECT()
    dwm.DwmGetWindowAttribute(wintypes.HWND(hwnd), DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
    composition = wintypes.BOOL()
    dwm.DwmIsCompositionEnabled(ctypes.byref(composition))
    return {"backdrop_type": backdrop.value, "backdrop_hresult": hr & 0xFFFFFFFF,
            "frame": [rect.left, rect.top, rect.right, rect.bottom], "composition": bool(composition.value),
            "zoomed": bool(user32.IsZoomed(hwnd))}


def main() -> int:
    exe, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    wallpaper(out / "wallpaper.bmp")
    set_user_key("AppsUseLightTheme", 0)
    set_user_key("SystemUsesLightTheme", 0)
    set_user_key("EnableTransparency", 1)
    time.sleep(2)
    proc = subprocess.Popen([str(exe)])
    report: dict[str, object] = {"build": sys.getwindowsversion().build, "shots": {}}
    try:
        hwnd = find_window(proc.pid)
        time.sleep(12)                                   # the opening panel reads the network first
        shots: dict[str, object] = {}

        def shot(name: str, wait: float = 2.5) -> None:
            time.sleep(wait)
            ImageGrab.grab(all_screens=True).save(out / f"{name}.png")
            shots[name] = dwm_state(hwnd)

        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetWindowPos(hwnd, 0, 60, 40, 820, 600, 0x0004)   # SWP_NOZORDER
        shot("1-normal")
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
        shot("2-maximized")
        user32.ShowWindow(hwnd, SW_RESTORE)
        shot("3-restored")
        set_user_key("EnableTransparency", 0)
        shot("4-transparency-off", 4)
        set_user_key("EnableTransparency", 1)
        shot("5-transparency-on-again", 4)
        user32.ShowWindow(hwnd, SW_MAXIMIZE)
        shot("6-maximized-again")
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetWindowPos(hwnd, 0, 300, 100, 700, 560, 0x0004)    # over other wallpaper colors
        shot("7-moved")
        notepad = subprocess.Popen(["notepad.exe"])
        shot("8-inactive", 3)
        shots["8-inactive"]["foreground_is_resolvent"] = user32.GetForegroundWindow() == hwnd  # type: ignore[index]
        notepad.kill()
        user32.SetForegroundWindow(hwnd)
        set_user_key("AppsUseLightTheme", 1)
        shot("9-light", 4)
        report["shots"] = shots
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        proc.wait(timeout=30)
        set_user_key("AppsUseLightTheme", 0)
    finally:
        if proc.poll() is None:
            proc.kill()
        (out / "desktop_shots.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
