"""Uses the installed app the way a person does: from outside, with the mouse of the system.

    python tools/click_check.py Resolvent.exe pictures

The app runs normally, without any test option. Windows tells where a control is through its accessibility tree, and
SendInput moves the mouse there and presses it. So a control that is covered, disabled or not connected fails here.
"""

from __future__ import annotations

import ctypes
import subprocess
import sys
import time
from pathlib import Path

import uiautomation as uia
from PIL import ImageGrab

user32 = ctypes.windll.user32


def press(x: int, y: int) -> None:
    user32.SetCursorPos(x, y)
    time.sleep(0.03)
    user32.mouse_event(2, 0, 0, 0, 0)
    time.sleep(0.05)
    user32.mouse_event(4, 0, 0, 0, 0)


def middle(c: uia.Control) -> tuple[int, int]:
    r = c.BoundingRectangle
    return (r.left + r.right) // 2, (r.top + r.bottom) // 2


def main() -> int:
    exe, out = sys.argv[1], Path(sys.argv[2])
    gap = float(sys.argv[3]) if len(sys.argv) > 3 else 0.12
    out.mkdir(parents=True, exist_ok=True)
    app = subprocess.Popen([exe])
    win = uia.WindowControl(searchDepth=1, Name="Resolvent")
    ok = win.Exists(60)
    print("window", ok, win.BoundingRectangle if ok else "")
    time.sleep(20)
    names: list[tuple[str, str]] = []
    for c, _ in uia.WalkControl(win, maxDepth=25):
        if c.Name:
            names.append((c.ControlTypeName, c.Name))
    print(len(names), names[:60])
    about = win.Control(searchDepth=25, Name="About")
    print("about", about.Exists(5))
    press(*middle(about))
    time.sleep(2)
    ImageGrab.grab().save(out / "about.png")
    seen = [c for c, _ in uia.WalkControl(win, maxDepth=25) if c.Name.startswith("Version ")]
    for c in seen:
        print(c.ControlTypeName, c.Name, c.BoundingRectangle, "enabled", c.IsEnabled)
    for c in seen:
        if c.ControlTypeName == "ButtonControl":
            for _ in range(12):
                press(*middle(c))
                time.sleep(gap)
            time.sleep(1.5)
    ImageGrab.grab().save(out / "after.png")
    pin = [c.Name for c, _ in uia.WalkControl(win, maxDepth=25) if "PIN" in c.Name]
    print("PIN dialog:", pin)
    cancel = next((c for c, _ in uia.WalkControl(win, maxDepth=25) if c.Name == "Cancel" and not c.IsOffscreen), None)
    if cancel:
        press(*middle(cancel))
        time.sleep(1.5)
    left = [c.Name for c, _ in uia.WalkControl(win, maxDepth=25) if "PIN" in c.Name]
    print("after Cancel:", left)
    app.terminate()
    return 0 if pin and cancel and not left else 1


if __name__ == "__main__":
    raise SystemExit(main())
