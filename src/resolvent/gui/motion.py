"""Motion for the window: the user's preference and the timing tokens, read in QML as `motion`.

Three modes:
- full: every animation (page fades and slides, card entrances, count-ups, chart draw-in, hover lift).
- reduced: Windows Settings > Accessibility > Visual effects > Animation effects is off. Only short fades and
  color changes stay (WCAG does not count those as motion), with no travel, scaling, counting or loops.
- off: RESOLVENT_MOTION=0 or off. Every duration is 0, so the layout check and the screenshots measure settled
  layouts and nothing is caught halfway.

`ambient` is false when Battery Saver is on as well, which stops the loops (radar sweep, packet trails) and
keeps the rest. Durations are the Windows ones (83, 167, 250, 333 ms) with 500 ms for data reveals.

It is an object apart from `theme`, so a change of motion does not evaluate every color binding again.
"""
from __future__ import annotations

import os

from PySide6.QtCore import Property, QObject, Signal


def system_reduced() -> bool:
    """True when Windows "Animation effects" is off."""
    from resolvent.gui import winfx

    return not winfx.animations_on()


def forced_mode() -> str:
    """The mode set by RESOLVENT_MOTION, or "" to follow Windows."""
    env = os.environ.get("RESOLVENT_MOTION", "").strip().lower()
    if env in ("0", "off", "false", "none"):
        return "off"
    if env in ("reduced", "full"):
        return env
    return ""


class Motion(QObject):
    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._forced = forced_mode()
        self._reduced = system_reduced()
        self._low_power = False

    def refresh(self) -> None:
        """Read the Windows setting again (WM_SETTINGCHANGE)."""
        new = system_reduced()
        if new != self._reduced:
            self._reduced = new
            self.changed.emit()

    def set_low_power(self, on: bool) -> None:
        if on != self._low_power:
            self._low_power = on
            self.changed.emit()

    def _mode(self) -> str:
        return self._forced or ("reduced" if self._reduced else "full")

    def _full(self) -> bool:
        return self._mode() == "full"

    def _ms(self, full: int, reduced: int = 0) -> int:
        m = self._mode()
        return full if m == "full" else reduced if m == "reduced" else 0

    mode = Property(str, _mode, notify=changed)
    on = Property(bool, _full, notify=changed)                     # travel, scale, count-ups, draw-in
    ambient = Property(bool, lambda s: s._full() and not s._low_power, notify=changed)   # loops
    tap = Property(int, lambda s: s._ms(83, 83), notify=changed)        # feedback fades
    fast = Property(int, lambda s: s._ms(167, 83), notify=changed)      # hover, selection, tooltips
    normal = Property(int, lambda s: s._ms(250, 83), notify=changed)    # page fade, view switch
    slow = Property(int, lambda s: s._ms(333, 83), notify=changed)      # entrance travel, dialogs
    reveal = Property(int, lambda s: s._ms(500), notify=changed)        # bars, rings, count-ups
    draw = Property(int, lambda s: s._ms(600), notify=changed)          # chart lines
    stagger = Property(int, lambda s: s._ms(40), notify=changed)        # between cards entering
    travel = Property(int, lambda s: 12 if s._full() else 0, notify=changed)
    # Bezier curves for Easing.BezierSpline: Windows "fast in", Fluent decelerate max, Material standard,
    # Windows "soft out".
    decel = Property("QVariantList", lambda s: [0, 0, 0, 1, 1, 1], constant=True)  # type: ignore[arg-type]
    decelMax = Property("QVariantList", lambda s: [0.1, 0.9, 0.2, 1, 1, 1], constant=True)  # type: ignore[arg-type]  # noqa: N815
    standard = Property("QVariantList", lambda s: [0.2, 0, 0, 1, 1, 1], constant=True)  # type: ignore[arg-type]
    accel = Property("QVariantList", lambda s: [1, 0, 1, 1, 1, 1], constant=True)  # type: ignore[arg-type]
