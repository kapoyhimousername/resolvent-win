"""One name for what the window needs from the desktop, on Windows (winfx.py) and on Linux (linuxfx.py)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from resolvent import winshell
from resolvent.gui import linuxfx, winfx

WINDOWS = winshell.IS_WINDOWS


def animations_on() -> bool:
    return winfx.animations_on() if WINDOWS else linuxfx.animations_on()


def text_scale() -> float:
    if not WINDOWS:
        return linuxfx.text_scale()
    try:
        value = int(winfx._user_value(winfx.ACCESSIBILITY_KEY, "TextScaleFactor", 100))
    except (TypeError, ValueError):
        return 1.0
    return min(2.25, max(1.0, value / 100))


def apply(window: Any, dark: bool) -> bool:
    """Match the title bar to the theme, and say whether cards may be see-through glass."""
    return winfx.apply(window, dark) if WINDOWS else linuxfx.glass_on()


def low_power() -> bool:
    return winfx.battery_saver_on() if WINDOWS else linuxfx.power_saver_on()


def attention(window: Any) -> bool:
    """A test ended while the window is in the background."""
    if WINDOWS:
        return winfx.flash(int(window.winId()))
    return linuxfx.notify("The test is finished", "Open Resolvent to see the results.")


class Progress:
    """Progress on the app's button in the taskbar or on its icon in the dock."""

    def __init__(self) -> None:
        self._taskbar = winfx.TaskbarProgress()

    @property
    def ok(self) -> bool:
        """Windows only: the taskbar took the first value."""
        return self._taskbar.ok

    def set(self, window: Any, value: float | None, state: str) -> bool:
        if WINDOWS:
            return self._taskbar.set(int(window.winId()), value, state)
        return linuxfx.progress(None if state in ("none", "error") or value is None else value)


def watch(on_change: Callable[[str], None]) -> None:
    """Call on_change(what) from a background thread. what is "text", "picture", "motion" or "glass"."""
    if WINDOWS:
        what = {winfx.ACCESSIBILITY_KEY: "text", winfx.DESKTOP_KEY: "picture", winfx.COLORS_KEY: "picture",
                winfx.PERSONALIZE_KEY: "glass"}
        winfx.watch_user_keys(list(what), lambda key: on_change(what.get(key, "glass")))
    else:
        def changed() -> None:
            on_change("text")
            on_change("motion")

        linuxfx.watch(changed)
