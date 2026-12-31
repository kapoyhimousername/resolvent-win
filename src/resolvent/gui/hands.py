"""Hands for the checks: they press and type like a person, through the window.

A call of a button's own click function proves only that the function behind it works. It does not notice a button that
is covered, too small, or connected to nothing. So the checks send mouse and key events to the window, at the place
where the button is drawn, and the window has to find the button by itself.

With RESOLVENT_MOUSE=xdotool the presses come from the mouse of the X server instead (CI on Linux). On Windows,
tools/click_check.py does the same from outside the app.
"""

from __future__ import annotations

import os
import subprocess
import time
from typing import Any

from PySide6.QtCore import SIGNAL, QEvent, QObject, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtQuick import QQuickItem


def topmost(root: QQuickItem, at: QPointF) -> QQuickItem | None:
    """The item that a left press at this place (in the window's coordinates) goes to: the one in front of the
    others that is shown, enabled and takes presses."""
    if not root.isVisible() or not root.isEnabled() or root.opacity() == 0:
        return None
    here = root.mapFromScene(at)
    if root.clip() and not root.contains(here):
        return None
    children = root.childItems()
    for child in sorted(children, key=lambda c: c.z(), reverse=False)[::-1]:
        hit = topmost(child, at)
        if hit is not None:
            return hit
    return root if root.acceptedMouseButtons() & Qt.MouseButton.LeftButton and root.contains(here) else None


def inside(item: QQuickItem | None, outer: QQuickItem) -> bool:
    while item is not None:
        if item is outer:
            return True
        item = item.parentItem()
    return False


def middle(item: QQuickItem) -> QPointF:
    return item.mapToScene(QPointF(item.width() / 2, item.height() / 2))


def scroll_to(item: QQuickItem) -> None:
    """Scroll every page around the item until its middle is in the middle of the page."""
    p = item.parentItem()
    while p is not None:
        if p.inherits("QQuickFlickable"):
            y = item.mapToItem(p.property("contentItem"), QPointF(0, item.height() / 2)).y()
            low = max(0.0, float(p.property("contentHeight")) - p.height())
            p.setProperty("contentY", min(low, max(0.0, y - p.height() / 2)))
        p = p.parentItem()


def press_at(app: Any, window: Any, at: QPointF, drift: QPointF | None = None) -> None:
    """One press of the left button. With drift, the pointer slides that far before the button goes up."""
    if os.environ.get("RESOLVENT_MOUSE") == "xdotool":
        _press_with_system_mouse(app, window, at, drift)
        return
    end = at + drift if drift is not None else at
    left, none, mods = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier

    def send(kind: QEvent.Type, p: QPointF, button: Any, held: Any) -> None:
        app.sendEvent(window, QMouseEvent(kind, p, window.mapToGlobal(p), button, held, mods))

    send(QEvent.Type.MouseMove, at, none, none)
    send(QEvent.Type.MouseButtonPress, at, left, left)
    for i in (1, 2, 3) if drift is not None else ():
        send(QEvent.Type.MouseMove, at + drift * (i / 3), none, left)      # type: ignore[operator]
    send(QEvent.Type.MouseButtonRelease, end, left, none)


def _press_with_system_mouse(app: Any, window: Any, at: QPointF, drift: QPointF | None) -> None:
    def there(p: QPointF) -> list[str]:
        g = QPointF(window.mapToGlobal(p)) * window.devicePixelRatio()
        return ["mousemove", str(round(g.x())), str(round(g.y()))]

    steps = [[*there(at)], ["mousedown", "1"]]
    steps += [there(at + drift * (i / 3)) for i in (1, 2, 3)] if drift is not None else []      # type: ignore[operator]
    for step in [*steps, ["mouseup", "1"]]:
        subprocess.run(["xdotool", *step], check=True, timeout=10)
        end = time.time() + 0.03
        while time.time() < end:
            app.processEvents()


def click(app: Any, window: Any, item: QQuickItem) -> str:
    """Press the item. Returns "" when it noticed, or what went wrong."""
    scroll_to(item)
    app.processEvents()
    at = middle(item)
    if not (0 <= at.x() <= window.width() and 0 <= at.y() <= window.height()):
        return f"it lies outside the window ({at.x():.0f}, {at.y():.0f})"
    hit = topmost(window.contentItem(), at)
    if hit is None or not inside(hit, item):
        return f"another item lies over it: {hit.metaObject().className() if hit is not None else 'nothing takes the press'}"
    noticed: list[bool] = []

    def note(*_: Any) -> None:
        noticed.append(True)

    QObject.connect(item, SIGNAL("clicked()"), note)
    try:
        press_at(app, window, at)
        app.processEvents()
    finally:
        QObject.disconnect(item, SIGNAL("clicked()"), note)
    return "" if noticed else "it did not notice the press"


def type_text(app: Any, window: Any, text: str) -> None:
    """Type characters into whatever has the keyboard."""
    for c in text:
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            app.sendEvent(window, QKeyEvent(kind, ord(c.upper()), Qt.KeyboardModifier.NoModifier, c))
        app.processEvents()
