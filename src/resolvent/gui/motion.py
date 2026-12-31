"""Motion for the window: the user's preference and the timing tokens, read in QML as `motion`.

Three modes:
- full: every animation (page fades and slides, card entrances, count-ups, chart draw-in, hover lift).
- reduced: Animation effects is off in the accessibility settings of Windows or GNOME. Only short fades and
  color changes stay (WCAG does not count those as motion), with no travel, scaling, counting or loops.
- off: RESOLVENT_MOTION=0 or off. Every duration is 0, so the layout check and the screenshots measure settled
  layouts and nothing is caught halfway.

The user can also choose in Settings > Appearance and files: "system" follows the system (the default), "full"
keeps every animation even when the system turns them off, and "reduced" keeps only fades.

`ambient` is false when Battery Saver is on as well, which stops the loops (radar sweep, packet trails, live
tiles) and keeps the rest. Durations are the Windows ones (83, 167, 250, 333 ms) with 500 ms for data reveals.

`epoch` goes up each time a page or a section comes into view. Cards on it then enter again from the top
down, and cards below the fold enter when they are scrolled into view.

It is an object apart from `theme`, so a change of motion does not evaluate every color binding again.
"""
from __future__ import annotations

import os

from PySide6.QtCore import Property, QObject, Signal, Slot


def system_reduced() -> bool:
    """True when "Animation effects" is off in the settings of Windows or GNOME."""
    from resolvent.gui import desktop

    return not desktop.animations_on()


def forced_mode() -> str:
    """The mode set by RESOLVENT_MOTION, or "" to follow the system."""
    env = os.environ.get("RESOLVENT_MOTION", "").strip().lower()
    if env in ("0", "off", "false", "none"):
        return "off"
    if env in ("reduced", "full"):
        return env
    return ""


class Motion(QObject):
    changed = Signal()

    epochChanged = Signal()  # noqa: N815  (QML naming)

    def __init__(self, parent: QObject | None = None, choice: str = "system") -> None:
        super().__init__(parent)
        self._forced = forced_mode()
        self._reduced = system_reduced()
        self._low_power = False
        self._choice = choice if choice in ("system", "full", "reduced") else "system"
        self._epoch = 0

    def _get_choice(self) -> str:
        return self._choice

    @Slot(str)
    def setChoice(self, choice: str) -> None:  # noqa: N802  (QML naming)
        """The user's choice in Settings: system (follow it), full or reduced."""
        if choice in ("system", "full", "reduced") and choice != self._choice:
            self._choice = choice
            self.changed.emit()

    @Slot()
    def bump(self) -> None:
        """A page or section came into view: its cards enter again."""
        self._epoch += 1
        self.epochChanged.emit()

    def refresh(self) -> None:
        """Read the setting of the system again."""
        new = system_reduced()
        if new != self._reduced:
            self._reduced = new
            self.changed.emit()

    def set_low_power(self, on: bool) -> None:
        if on != self._low_power:
            self._low_power = on
            self.changed.emit()

    def _mode(self) -> str:
        if self._forced:
            return self._forced
        if self._choice != "system":
            return self._choice
        return "reduced" if self._reduced else "full"

    def _full(self) -> bool:
        return self._mode() == "full"

    def _ms(self, full: int, reduced: int = 0) -> int:
        m = self._mode()
        return full if m == "full" else reduced if m == "reduced" else 0

    mode = Property(str, _mode, notify=changed)
    choice = Property(str, _get_choice, notify=changed)
    systemReduced = Property(bool, lambda s: s._reduced, notify=changed)  # noqa: N815
    epoch = Property(int, lambda s: s._epoch, notify=epochChanged)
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
    swap = Property(int, lambda s: s._ms(460, 120), notify=changed)     # page and section transitions
    depth = Property(int, lambda s: 40 if s._full() else 0, notify=changed)   # px a page travels in
    tile = Property(int, lambda s: s._ms(560), notify=changed)          # live tile flip
    # Bezier curves for Easing.BezierSpline: Windows "fast in", Fluent decelerate max, Material standard,
    # Windows "soft out".
    decel = Property("QVariantList", lambda s: [0, 0, 0, 1, 1, 1], constant=True)  # type: ignore[arg-type]
    decelMax = Property("QVariantList", lambda s: [0.1, 0.9, 0.2, 1, 1, 1], constant=True)  # type: ignore[arg-type]  # noqa: N815
    standard = Property("QVariantList", lambda s: [0.2, 0, 0, 1, 1, 1], constant=True)  # type: ignore[arg-type]
    accel = Property("QVariantList", lambda s: [1, 0, 1, 1, 1, 1], constant=True)  # type: ignore[arg-type]
