"""Colors and type for the window, taken from the approved mockup.

The window follows the Windows light or dark setting (Settings > Personalization > Colors) unless you pick
Light or Dark in Resolvent's settings. QML reads `theme.c.<name>` for colors, `theme.dark`, and `theme.mica`.
CSS rgba() values from the mockup are written here as #AARRGGBB.
"""

from __future__ import annotations

import os
from typing import Any

from PySide6.QtCore import Property, QObject, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication


def _rgba(r: int, g: int, b: int, a: float) -> str:
    return f"#{round(a * 255):02x}{r:02x}{g:02x}{b:02x}"


LIGHT: dict[str, str] = {
    "canvas": "#dce4ef", "win": "#edf2f9", "card": _rgba(255, 255, 255, .80), "card2": _rgba(255, 255, 255, .52),
    "solid": "#ffffff", "stroke": _rgba(16, 36, 72, .09), "stroke2": _rgba(16, 36, 72, .17),
    "tx": "#0d1626", "tx2": "#3a4860", "tx3": "#566479", "acc": "#0a66d1", "accTx": "#ffffff",
    "accBg": _rgba(10, 102, 209, .10), "cy": "#0b7a96", "cyBg": _rgba(11, 122, 150, .10),
    "amb": "#9a5b00", "ambBg": _rgba(245, 170, 40, .17), "grn": "#0f7a45", "grnBg": _rgba(30, 170, 105, .13),
    "red": "#b42318", "redBg": _rgba(220, 50, 40, .09), "redLine": _rgba(180, 35, 24, .35),
    "track": _rgba(16, 36, 72, .08), "ring": _rgba(10, 102, 209, .13), "glow": _rgba(10, 102, 209, .20),
    "scrim": _rgba(220, 228, 240, .55), "shadow": _rgba(13, 22, 38, .10),
    # Chart series, in this fixed order (validated for color vision deficiency against the light surface).
    "s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s4": "#f2a600",
    "s5": "#ee7fac", "s6": "#008a17", "s7": "#6a4ce2", "s8": "#ec4647",
}
DARK: dict[str, str] = {
    "canvas": "#060a12", "win": "#0b1220", "card": _rgba(25, 37, 61, .62), "card2": _rgba(36, 51, 82, .45),
    "solid": "#141f33", "stroke": _rgba(150, 185, 255, .11), "stroke2": _rgba(150, 185, 255, .22),
    "tx": "#e9eff9", "tx2": "#b4c1d7", "tx3": "#8d9cb5", "acc": "#4aa3ff", "accTx": "#04101f",
    "accBg": _rgba(74, 163, 255, .14), "cy": "#4fd6f2", "cyBg": _rgba(79, 214, 242, .12),
    "amb": "#f6bd54", "ambBg": _rgba(246, 189, 84, .14), "grn": "#45d99b", "grnBg": _rgba(69, 217, 155, .12),
    "red": "#ff7f75", "redBg": _rgba(255, 90, 80, .13), "redLine": _rgba(255, 127, 117, .45),
    "track": _rgba(150, 185, 255, .10), "ring": _rgba(79, 214, 242, .12), "glow": _rgba(79, 214, 242, .28),
    "scrim": _rgba(4, 8, 16, .55), "shadow": _rgba(0, 0, 0, .35),
    "s1": "#338ced", "s2": "#e76624", "s3": "#00a888", "s4": "#d28e05",
    "s5": "#e24d8b", "s6": "#0aac23", "s7": "#9887ef", "s8": "#eb6263",
}
MODES = ("auto", "light", "dark")


class Theme(QObject):
    changed = Signal()

    def __init__(self, mode: str = "auto", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._mode = mode if mode in MODES else "auto"
        self._mica = False
        self._text = text_scale()
        self._motion = motion_on()
        hints = QGuiApplication.styleHints()
        hints.colorSchemeChanged.connect(lambda *_: self.changed.emit())

    def _system_dark(self) -> bool:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark

    def _get_dark(self) -> bool:
        return self._mode == "dark" or (self._mode == "auto" and self._system_dark())

    def _get_c(self) -> dict[str, Any]:
        return dict(DARK if self._get_dark() else LIGHT)

    def _get_text(self) -> float:
        return self._text

    def _get_motion(self) -> bool:
        return self._motion

    def reload_motion(self) -> None:
        """Read the Windows "Animation effects" setting again."""
        new = motion_on()
        if new != self._motion:
            self._motion = new
            self.changed.emit()

    def reload_text(self) -> None:
        """Read the Windows text size again (it was changed in Settings while the window was open)."""
        new = text_scale()
        if new != self._text:
            self._text = new
            self.changed.emit()

    def _get_mode(self) -> str:
        return self._mode

    def _get_mica(self) -> bool:
        return self._mica

    def _get_mica_overlay(self) -> float:
        # How strongly the theme's color tints the blurred wallpaper: enough that only the wallpaper's
        # colors come through and text stays crisp on it.
        return 0.8 if self._get_dark() else 0.6

    def set_mica(self, on: bool) -> None:
        if on != self._mica:
            self._mica = on
            self.changed.emit()

    @Slot("QVariantList", result=str)
    def hours(self, span: Any) -> str:
        """Peak hours as text: [19, 23] gives "7 PM to 11 PM" (decide._hours writes the same)."""
        try:
            a, b = (int(x) for x in list(span)[:2])
        except (TypeError, ValueError):
            a, b = 19, 23

        def h(x: int) -> str:
            x %= 24
            return f"{12 if x % 12 == 0 else x % 12} {'AM' if x < 12 else 'PM'}"

        return f"{h(a)} to {h(b)}"

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802  (QML naming)
        if mode in MODES and mode != self._mode:
            self._mode = mode
            self.changed.emit()

    dark = Property(bool, _get_dark, notify=changed)
    c = Property("QVariantMap", _get_c, notify=changed)  # type: ignore[arg-type]  # PySide accepts Qt type names
    mode = Property(str, _get_mode, notify=changed)
    mica = Property(bool, _get_mica, notify=changed)
    micaOverlay = Property(float, _get_mica_overlay, notify=changed)  # noqa: N815  (QML naming)
    text = Property(float, _get_text, notify=changed)   # Windows "Text size" (Accessibility), 1.0 to 2.25
    motion = Property(bool, _get_motion, notify=changed)  # animations on (Windows "Animation effects")


def motion_on() -> bool:
    """Whether the window animates: the Windows "Animation effects" setting. RESOLVENT_MOTION=0 turns motion
    off (the layout checks measure settled layouts, so they run without it)."""
    env = os.environ.get("RESOLVENT_MOTION", "")
    if env:
        return env not in ("0", "off", "false")
    from . import winfx

    return winfx.animations_on()


def text_scale() -> float:
    """The "Text size" slider in Settings > Accessibility (100% to 225%), which Windows apps apply to text on
    top of the display scaling. RESOLVENT_TEXT_SCALE overrides it (used by the layout checks)."""

    env = os.environ.get("RESOLVENT_TEXT_SCALE", "")
    if env:
        try:
            return min(2.25, max(1.0, float(env)))
        except ValueError:
            pass
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Accessibility") as k:
            value, _ = winreg.QueryValueEx(k, "TextScaleFactor")
        return min(2.25, max(1.0, int(value) / 100))
    except (ImportError, OSError, ValueError, TypeError):
        return 1.0
