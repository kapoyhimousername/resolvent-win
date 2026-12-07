"""Real desktop screenshots of the installed app on a Windows runner: what DWM shows on screen (the Mica
backdrop, transparency, and what maximizing does), which the app's own render cannot show.

    python tools/desktop_shots.py "C:\\...\\Resolvent.exe" OUT_DIR

Sets a bright test wallpaper and dark mode with transparency effects on, opens Resolvent at a normal
size, then takes a picture of the whole screen: normal, maximized, restored, with transparency turned
off and on again while the app is open, and in light mode. It also records what DWM reports for the
window. Pictures and desktop_shots.json go to OUT_DIR. Windows only.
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


def see_through(before: Image.Image, after: Image.Image, frame: list[int]) -> float:
    """The share of a column 30 px inside the window's right edge, below the title bar, that looks the same as
    the screen did before the app opened: what shows through where the app should have drawn."""
    left, top, right, bottom = frame
    x = right - 30
    same = total = 0
    for y in range(top + 60, bottom - 10, 4):
        a, b = before.getpixel((x, y)), after.getpixel((x, y))
        total += 1
        same += sum(abs(int(i) - int(j)) for i, j in zip(a[:3], b[:3], strict=False)) < 12
    return round(same / total, 3) if total else 0.0


# (name, Qt drawing engine, the app's background over Mica, extend the frame, alpha, Windows transparency)
VARIANTS = [("d3d11", "d3d11", "0.72", "1", "1", 1),
            ("opaque", "d3d11", "0.72", "0", "0", 0),
            ("alpha-transparency-off", "d3d11", "0.72", "1", "1", 0),
            ("d3d12", "d3d12", "0.72", "1", "1", 1),
            ("opengl", "opengl", "0.72", "1", "1", 1)]


def variants(exe: Path, out: Path) -> dict[str, object]:
    """Each Qt drawing engine with and without the app's own background over Mica: normal size, maximized,
    restored. The window is moved and resized from outside, as a person does."""
    import os

    results: dict[str, object] = {}
    for label, backend, overlay, extend, alpha, transparency in VARIANTS:
        name = f"v-{label}"
        set_user_key("EnableTransparency", transparency)
        time.sleep(1.5)
        env = dict(os.environ, QSG_RHI_BACKEND=backend, RESOLVENT_MICA_OVERLAY=overlay,
                   RESOLVENT_EXTEND_FRAME=extend, RESOLVENT_ALPHA=alpha)
        before = ImageGrab.grab(all_screens=True)
        proc = subprocess.Popen([str(exe)], env=env)
        entry: dict[str, object] = {}
        try:
            hwnd = find_window(proc.pid)
            time.sleep(12)
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetWindowPos(hwnd, 0, 60, 40, 820, 600, 0x0004)
            time.sleep(2.5)
            shot = ImageGrab.grab(all_screens=True)
            shot.save(out / f"{name}-1-normal.png")
            state = dwm_state(hwnd)
            entry["normal"] = dict(state, see_through=see_through(before, shot, state["frame"]))  # type: ignore[arg-type]
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
            time.sleep(2.5)
            ImageGrab.grab(all_screens=True).save(out / f"{name}-2-maximized.png")
            user32.ShowWindow(hwnd, SW_RESTORE)
            time.sleep(2.5)
            shot = ImageGrab.grab(all_screens=True)
            shot.save(out / f"{name}-3-restored.png")
            state = dwm_state(hwnd)
            entry["restored"] = dict(state, see_through=see_through(before, shot, state["frame"]))  # type: ignore[arg-type]
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            proc.wait(timeout=30)
        except BaseException as e:  # noqa: BLE001 - one variant failing must not stop the others
            entry["error"] = f"{type(e).__name__}: {e}"
        finally:
            if proc.poll() is None:
                proc.kill()
            time.sleep(2)
        results[name] = entry
    set_user_key("EnableTransparency", 1)
    return results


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
        set_user_key("AppsUseLightTheme", 1)
        shot("7-light", 4)
        report["shots"] = shots
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        proc.wait(timeout=30)
        set_user_key("AppsUseLightTheme", 0)
        time.sleep(2)
        report["variants"] = variants(exe, out)
    finally:
        if proc.poll() is None:
            proc.kill()
        (out / "desktop_shots.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
