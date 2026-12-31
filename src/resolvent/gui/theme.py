"""Colors and type for the window, taken from the approved mockup.

The window follows the light or dark mode of the system unless you pick Light or Dark in Resolvent's settings. QML reads `theme.c.<name>` for colors, `theme.dark`, and `theme.mica`.
CSS rgba() values from the mockup are written here as #AARRGGBB.
"""

from __future__ import annotations

import os
import re
from typing import Any

from PySide6.QtCore import Property, QObject, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlPropertyMap


def _rgba(r: int, g: int, b: int, a: float) -> str:
    return f"#{round(a * 255):02x}{r:02x}{g:02x}{b:02x}"


# The "Echo Field" palette (design brief 2.2). Roles keep one meaning everywhere: acc (signal blue) is what
# you can act on or what is selected, cy (echo cyan) is live data, ember is the pick (the recommended server,
# from the logo's arrow), grn is faster than Automatic DNS, amb a warning, red a failure. Text colors were
# checked against the composited card surfaces for APCA contrast: body text at Lc 75 or more, small interface
# text at Lc 60 or more, in light and dark.
LIGHT: dict[str, str] = {
    "canvas": "#d8e1ee", "win": "#eef3fa", "sheet": _rgba(238, 243, 250, .80),
    "card": _rgba(255, 255, 255, .74), "card2": _rgba(255, 255, 255, .52), "solid": "#ffffff",
    "well": _rgba(16, 36, 72, .045), "stroke": _rgba(16, 36, 72, .09), "stroke2": _rgba(16, 36, 72, .17),
    "tx": "#0b1424", "tx2": "#36445c", "tx3": "#536179", "tx3Hi": "#4a586f",
    "acc": "#0a63d6", "acc2": "#0b6fdc", "accVivid": "#1a7dff", "accTx": "#ffffff", "accBg": _rgba(10, 99, 214, .11),
    "cy": "#06728d", "cyVivid": "#0096b8", "cyBg": _rgba(6, 114, 141, .11),
    "ember": "#b34a06", "emberVivid": "#e3600a", "emberBg": _rgba(255, 122, 26, .14),
    "amb": "#965800", "ambBg": _rgba(245, 170, 40, .20), "grn": "#0d7a45", "grnVivid": "#129a58",
    "grnBg": _rgba(30, 170, 105, .14), "red": "#b42318", "redBg": _rgba(220, 50, 40, .10),
    "redLine": _rgba(180, 35, 24, .35),
    "track": _rgba(16, 36, 72, .08), "ring": _rgba(10, 99, 214, .13), "glow": _rgba(10, 99, 214, .20),
    "glowAcc": _rgba(10, 99, 214, .28), "glowGrn": _rgba(18, 154, 88, .26), "glowEmber": _rgba(227, 96, 10, .26),
    "scrim": _rgba(216, 225, 238, .55), "shadow": _rgba(22, 42, 84, .10),
    # Chart series, in this fixed order (validated for color vision deficiency against the light surface).
    "s1": "#257de0", "s2": "#f47230", "s3": "#00b894", "s4": "#f2a600",
    "s5": "#ee7fac", "s6": "#008a17", "s7": "#6a4ce2", "s8": "#ec4647",
}
DARK: dict[str, str] = {
    "canvas": "#05080f", "win": "#0a1120", "sheet": _rgba(10, 17, 32, .86),
    "card": _rgba(24, 36, 62, .62), "card2": _rgba(36, 51, 82, .45), "solid": "#152038",
    "well": _rgba(3, 8, 18, .40), "stroke": _rgba(150, 185, 255, .11), "stroke2": _rgba(150, 185, 255, .22),
    "tx": "#ecf2fb", "tx2": "#c5d0e3", "tx3": "#a9b6ce", "tx3Hi": "#b6c2d8",
    "acc": "#74bbff", "acc2": "#4fc3ff", "accVivid": "#4aa3ff", "accTx": "#04101f", "accBg": _rgba(90, 174, 255, .16),
    "cy": "#4fd8f3", "cyVivid": "#2fd0ee", "cyBg": _rgba(79, 216, 243, .14),
    "ember": "#ffa766", "emberVivid": "#ff8a3d", "emberBg": _rgba(255, 154, 82, .16),
    "amb": "#f7c15a", "ambBg": _rgba(247, 193, 90, .16), "grn": "#4ade9f", "grnVivid": "#4ade9f",
    "grnBg": _rgba(74, 222, 159, .14), "red": "#ff9790", "redBg": _rgba(255, 128, 119, .16),
    "redLine": _rgba(255, 128, 119, .45),
    "track": _rgba(150, 185, 255, .10), "ring": _rgba(79, 216, 243, .12), "glow": _rgba(79, 216, 243, .28),
    "glowAcc": _rgba(90, 174, 255, .35), "glowGrn": _rgba(74, 222, 159, .30), "glowEmber": _rgba(255, 154, 82, .30),
    "scrim": _rgba(4, 8, 16, .55), "shadow": _rgba(0, 0, 0, .35),
    "s1": "#338ced", "s2": "#e76624", "s3": "#00a888", "s4": "#d28e05",
    "s5": "#e24d8b", "s6": "#0aac23", "s7": "#9887ef", "s8": "#eb6263",
}

# Glass surfaces by elevation (design brief 3.2): L2 a card, L3 the one feature card of a screen, L4 dialogs
# and overlays. rimLit is the edge facing the light (top left), rimShade the edge facing away, glow the light
# that enters through the top edge, wash a radial tint under the feature card's motif. Shadows are tinted
# navy in light mode, never pure black, and each level's reach stays inside the 24 px page margins.
# The fills let the light field behind the cards (parts/LightField.qml) show through, which is what makes
# glass read as glass: a translucent panel over a plain color looks like a plain color.
SURFACE_LIGHT: dict[str, dict[str, Any]] = {
    "L2": {"fill": _rgba(255, 255, 255, .60), "solid": "#fbfcfe", "edge": _rgba(16, 36, 72, .11),
           "rimLit": _rgba(255, 255, 255, .95), "rimShade": _rgba(16, 36, 72, .06), "glow": _rgba(255, 255, 255, .60),
           "glowPx": 18, "wash": _rgba(10, 99, 214, 0), "shadow": _rgba(22, 42, 84, .10), "y": 4, "blur": 14,
           "spread": -2, "radius": 10},
    "L3": {"fill": _rgba(255, 255, 255, .72), "solid": "#ffffff", "edge": _rgba(10, 99, 214, .18),
           "rimLit": _rgba(255, 255, 255, 1), "rimShade": _rgba(10, 99, 214, .16), "glow": _rgba(255, 255, 255, .75),
           "glowPx": 28, "wash": _rgba(10, 99, 214, .07), "shadow": _rgba(22, 52, 110, .16), "y": 10, "blur": 22,
           "spread": -6, "under": _rgba(10, 99, 214, .10), "radius": 14},
    "L4": {"fill": "#ffffff", "solid": "#ffffff", "edge": _rgba(16, 36, 72, .14), "rimLit": _rgba(255, 255, 255, 1),
           "rimShade": _rgba(16, 36, 72, .08), "glow": _rgba(255, 255, 255, 0), "glowPx": 1, "wash": _rgba(0, 0, 0, 0),
           "shadow": _rgba(22, 42, 84, .22), "y": 18, "blur": 40, "spread": -8, "radius": 12},
}
SURFACE_DARK: dict[str, dict[str, Any]] = {
    "L2": {"fill": _rgba(24, 36, 62, .50), "solid": "#131d33", "edge": _rgba(150, 185, 255, .12),
           "rimLit": _rgba(255, 255, 255, .16), "rimShade": _rgba(255, 255, 255, .03), "glow": _rgba(140, 180, 255, .05),
           "glowPx": 28, "wash": _rgba(90, 174, 255, 0), "shadow": _rgba(0, 0, 0, .34), "y": 4, "blur": 14,
           "spread": -2, "radius": 10},
    "L3": {"fill": _rgba(34, 52, 88, .60), "solid": "#1b2a48", "edge": _rgba(150, 200, 255, .20),
           "rimLit": _rgba(170, 210, 255, .34), "rimShade": _rgba(90, 174, 255, .08), "glow": _rgba(90, 174, 255, .10),
           "glowPx": 40, "wash": _rgba(90, 174, 255, .12), "shadow": _rgba(0, 0, 0, .45), "y": 10, "blur": 22,
           "spread": -6, "under": _rgba(74, 163, 255, .16), "radius": 14},
    "L4": {"fill": "#152038", "solid": "#152038", "edge": _rgba(150, 185, 255, .18), "rimLit": _rgba(255, 255, 255, .14),
           "rimShade": _rgba(255, 255, 255, .03), "glow": _rgba(140, 180, 255, .06), "glowPx": 24,
           "wash": _rgba(0, 0, 0, 0), "shadow": _rgba(0, 0, 0, .50), "y": 18, "blur": 40, "spread": -8, "radius": 12},
}
MODES = ("auto", "light", "dark")
SANS, DISPLAY, MONO = "Resolvent Sans", "Resolvent Display", "Resolvent Code"


_SENTENCE_END = re.compile(r"(?<=[a-z0-9)%\"][.?!]) (?=[A-Z0-9%])")


def sentence_lines(text: str) -> str:
    """One sentence per line, so a tip or a note of several sentences can be scanned. Short texts stay as they are."""
    if len(text) < 80:
        return text
    return "\n".join(_SENTENCE_END.sub("\n", part) for part in text.split("\n"))


class Theme(QObject):
    changed = Signal()

    def __init__(self, mode: str = "auto", parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._mode = mode if mode in MODES else "auto"
        self._mica = False
        self._text = text_scale()
        # Colors and surfaces sit in property maps, which QML reads without calling Python. Thousands of bindings
        # use them, and with a Python property each read copied the whole palette. A theme change then updates
        # only the values that differ.
        self._c, self._surface = QQmlPropertyMap(), QQmlPropertyMap()
        self._c.setParent(self)
        self._surface.setParent(self)
        self._fill()
        self.changed.connect(self._fill)
        hints = QGuiApplication.styleHints()
        hints.colorSchemeChanged.connect(lambda *_: self.changed.emit())

    def _fill(self) -> None:
        dark = self._get_dark()
        for target, values in ((self._c, DARK if dark else LIGHT), (self._surface, SURFACE_DARK if dark else SURFACE_LIGHT)):
            for k, v in values.items():
                if target.value(k) != v:
                    target.insert(k, dict(v) if isinstance(v, dict) else v)

    def _system_dark(self) -> bool:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark

    def _get_dark(self) -> bool:
        return self._mode == "dark" or (self._mode == "auto" and self._system_dark())

    def _get_c(self) -> QObject:
        return self._c

    def _get_text(self) -> float:
        return self._text

    def _get_surface(self) -> QObject:
        return self._surface

    def reload_text(self) -> None:
        """Read the text size of the system again (it was changed in Settings while the window was open)."""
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

    @Slot(int, str, result=str)
    def count(self, n: int, noun: str) -> str:
        """A number with its noun, singular for 1: count(1, "domain") gives "1 domain", count(3, ...) "3 domains".
        Nouns that do not just add "s" are not passed here."""
        return f"{n} {noun if n == 1 else noun + 's'}"

    @Slot(str, result=str)
    def lines(self, text: str) -> str:
        """sentence_lines for the window's tips and notes."""
        return sentence_lines(text)

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802  (QML naming)
        if mode in MODES and mode != self._mode:
            self._mode = mode
            self.changed.emit()

    dark = Property(bool, _get_dark, notify=changed)
    c = Property(QObject, _get_c, constant=True)
    mode = Property(str, _get_mode, notify=changed)
    mica = Property(bool, _get_mica, notify=changed)
    micaOverlay = Property(float, _get_mica_overlay, notify=changed)  # noqa: N815  (QML naming)
    text = Property(float, _get_text, notify=changed)   # text size of the system, 1.0 to 2.25
    surface = Property(QObject, _get_surface, constant=True)            # glass by elevation
    # The app's own fonts (gui/fonts, made by tools/make_fonts.py). They are loaded in app.py.
    sans = Property(str, lambda s: SANS, constant=True)
    display = Property(str, lambda s: DISPLAY, constant=True)           # headlines and large numbers
    mono = Property(str, lambda s: MONO, constant=True)                 # addresses and domain names



def text_scale() -> float:
    """The text size of the system (Windows: Settings > Accessibility > Text size, GNOME: Large text), from 1.0
    to 2.25, on top of the display scaling. RESOLVENT_TEXT_SCALE overrides it (used by the layout checks)."""

    env = os.environ.get("RESOLVENT_TEXT_SCALE", "")
    if env:
        try:
            return min(2.25, max(1.0, float(env)))
        except ValueError:
            pass
    from resolvent.gui import desktop

    return desktop.text_scale()
