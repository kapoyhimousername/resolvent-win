"""Automated layout checks for the window (requirement R16: no text overflow at any size).

check(window) walks every visible item of the current page and reports:
- text that is cut off without an ellipsis (a single line wider than the room it has),
- text that runs past the right or bottom edge of the box it sits in (the mockup's DoH3 chip fault),
- items wider than the window, outside scrolling areas,
- buttons that a press cannot get to, because something lies over them or because they are too small.
Text that ends in an ellipsis on purpose (long resolver names in narrow lists, with the full name in a
tooltip) is allowed and counted separately.

sweep() repeats the check on every page, at several window sizes, in light and dark.
"""

from __future__ import annotations

import os
import time
from typing import Any

from PySide6.QtCore import Q_ARG, QMetaObject, QObject
from PySide6.QtQuick import QQuickItem

from resolvent.gui import hands

PAGES = ("test", "running", "results", "settings", "about")
# Screens to model Snap Layout zones on (physical pixels). Add the user's own screens here.
SCREENS = ((1920, 1080), (2560, 1440), (1366, 768), (1920, 1200), (2880, 1800))
TASKBAR = 48          # logical pixels
TITLE_BAR = 32        # the window's title bar: a Snap zone holds the title bar and the window's client area
MIN_W, MIN_H = 480, 400


def zones(dpr: float) -> list[tuple[int, int]]:
    """Window sizes (logical pixels) for the Snap Layout zones of each screen at this scaling: maximized,
    halves, two thirds, thirds (on wide screens), and quarters. Zones smaller than the window's minimum are
    clamped to the minimum, because Windows lets the window keep its minimum size."""
    out: set[tuple[int, int]] = {(MIN_W, MIN_H)}
    for w, h in SCREENS:
        lw, lh = w / dpr, h / dpr - TASKBAR
        cands = [(lw, lh), (lw / 2, lh), (lw / 2, lh / 2), (2 * lw / 3, lh)]
        if w / dpr >= 1500:
            cands += [(lw / 3, lh), (lw / 3, lh / 2)]
        for zw, zh in cands:
            out.add((max(MIN_W, int(zw)), max(MIN_H, int(zh - TITLE_BAR))))
    return sorted(out)


SIZES = tuple(zones(1.0))


def by_width(sizes: list[tuple[int, int]] | tuple[tuple[int, int], ...]) -> tuple[tuple[int, int], ...]:
    """One size per width, the shortest. The pages scroll up and down, so for a page whose cards do not
    depend on the window's height, the width is what decides whether something fits. The extra views
    (Settings sections, Results views, kinds of network) are checked at these sizes, which keeps the
    check within its time on the CI runner."""
    best: dict[int, int] = {}
    for w, h in sizes:
        best[w] = min(h, best.get(w, h))
    return tuple(sorted(best.items()))
ELIDED: dict[str, str] = {}   # every text that was shortened with an ellipsis, and the first place seen, for review
NO_WRAP = 0          # Text.NoWrap
ELIDE_NONE = 3       # Text.ElideNone


def _visible(item: QQuickItem) -> bool:
    while item is not None:
        if not item.isVisible() or item.opacity() == 0:
            return False
        item = item.parentItem()
    return True


def _in_flickable(item: QQuickItem) -> bool:
    p = item.parentItem()
    while p is not None:
        if p.inherits("QQuickFlickable"):
            return True
        p = p.parentItem()
    return False


def _box(item: QQuickItem) -> QQuickItem | None:
    """The nearest ancestor that draws a box: a Rectangle, or a control (button, chip, row), whose
    background is drawn as a sibling of its content and so is not an ancestor of the text. An area of the
    window that draws no box of its own but must hold its content (the sidebar) is named "region"."""
    p = item.parentItem()
    while p is not None:
        if p.inherits("QQuickRectangle") or p.inherits("QQuickControl") or p.inherits("QQuickFlickable") \
                or p.objectName() == "region":
            return p
        p = p.parentItem()
    return None


def _enum(item: QQuickItem, name: str) -> int:
    """Read an enum property as a number. PySide cannot convert QQuickText's enums directly, so this asks
    the QML engine to evaluate the property as a number in the item's own context."""
    from PySide6.QtQml import QQmlEngine, QQmlExpression

    ctx = QQmlEngine.contextForObject(item)
    if ctx is None:
        return -1
    value, _ = QQmlExpression(ctx, item, f"Number({name})").evaluate()
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1


def walk(item: QQuickItem) -> Any:
    """Every item below this one in the visual tree (QML items are not reliably QObject children)."""
    for child in item.childItems():
        yield child
        yield from walk(child)


def check(root: QQuickItem, label: str = "") -> tuple[list[str], int]:
    problems: list[str] = []
    elided = 0
    win_w, win_h = root.width(), root.height()
    dpr = root.window().devicePixelRatio() if root.window() else 1.0
    for item in walk(root):
        # The Mica picture is a blurred wallpaper, enlarged and larger than the window on purpose.
        if item.inherits("QQuickImage") and _visible(item) and item.width() > 0 and item.objectName() != "micaPicture":
            native = item.implicitWidth()
            painted = float(item.property("paintedWidth") or item.width())
            src = str(item.property("source").toString() if hasattr(item.property("source"), "toString") else item.property("source"))
            if native > 0 and painted * dpr > native * 1.02:
                problems.append(f"{label}: image is shown larger than its pixels (blurry): {src} "
                                f"{painted * dpr:.0f} px from {native:.0f} px")
            r = item.mapRectToItem(root, item.boundingRect())
            if not _in_flickable(item) and (r.right() > win_w + 1 or r.bottom() > win_h + 1):
                problems.append(f"{label}: image runs past the window: {src}")
            continue
        # A focus ring sits 3 px outside its control on purpose, so it is not a box that runs out. Deco items
        # (echo rings, packets) reach past their box on purpose and are invisible at rest.
        is_ring = item.metaObject().className().startswith(("FocusRing", "Deco"))
        # With motion off every entrance is finished: a card left faded or shifted would hide its faults.
        cname = item.metaObject().className()
        if ("Card_QMLTYPE" in cname or cname.startswith("GlassSurface_QMLTYPE")) and item.isVisible() \
                and os.environ.get("RESOLVENT_MOTION") == "0":
            if item.opacity() < 0.999:
                problems.append(f"{label}: a card is still fading in (opacity {item.opacity():.2f})")
        if (item.inherits("QQuickRectangle") or item.inherits("QQuickControl")) and _visible(item) and item.width() > 0 \
                and not is_ring:
            # A chip, tag, button or panel must stay inside the box it sits in (outside scrolling areas, and
            # unless that box clips its content on purpose, like a progress bar).
            outer = _box(item)
            if (outer is not None and outer.inherits("QQuickFlickable") and outer.width() > 0
                    and float(outer.property("contentWidth") or 0) <= outer.width() + 1):
                r = item.mapRectToItem(outer, item.boundingRect())
                if r.right() > outer.width() + 1.5:
                    inner = next((str(t.property("text")) for t in walk(item) if t.inherits("QQuickText")
                                  and str(t.property("text") or "").strip()), item.metaObject().className())
                    problems.append(f"{label}: a box runs past the side of a scrolling area: {inner[:60]!r}")
            elif outer is not None and not outer.inherits("QQuickFlickable") and not outer.clip() and outer.width() < win_w:
                r = item.mapRectToItem(outer, item.boundingRect())
                if r.right() > outer.width() + 1.5 or r.left() < -1.5:
                    inner = next((str(t.property("text")) for t in walk(item) if t.inherits("QQuickText")
                                  and str(t.property("text") or "").strip()), item.metaObject().className())
                    problems.append(f"{label}: a box runs out of the box it sits in: {inner[:60]!r}")
        cls = item.metaObject().className()
        # A button or tag that got all the width it asked for must show its label on one line. A second line
        # there means the control measured its label too narrow.
        if (cls.startswith("Btn_QMLTYPE") or cls.startswith("Tag_QMLTYPE")) and _visible(item) \
                and item.width() >= item.implicitWidth() - 0.5:
            shown = next((t for t in walk(item) if t.inherits("QQuickText") and str(t.property("text") or "").strip()), None)
            if shown is not None and int(shown.property("lineCount") or 1) > 1:
                problems.append(f"{label}: a label wraps although its control has room: {str(shown.property('text'))[:60]!r}")
        if (cls.startswith("Btn_QMLTYPE") or cls.startswith("CheckChip_QMLTYPE")) and _visible(item):
            # A tooltip is needed where the control shows no words (an icon button), and must add something
            # to the words it shows: a tooltip that repeats its label only gets in the way.
            tip = str(item.property("tip") or "").strip()
            name = str(item.property("text") or item.property("title") or "").strip()
            if not name and not tip:
                problems.append(f"{label}: an icon button has no tooltip")
            elif tip and name and _same_words(tip, name):
                problems.append(f"{label}: a tooltip repeats its label: {tip[:60]!r}")
        if item.inherits("QQuickAbstractButton") and _visible(item) and item.isEnabled() and item.width() > 0:
            problems += unreachable(root, item, label)
        if not item.inherits("QQuickText") or not _visible(item):
            continue
        text = str(item.property("text") or "")
        if not text.strip() or item.width() <= 0:
            continue
        wrap = _enum(item, "wrapMode")
        elide = _enum(item, "elide")
        if item.width() < min(item.implicitWidth(), 40) - 1:
            problems.append(f"{label}: text is squeezed to almost nothing: {text[:60]!r} has {item.width():.0f} px")
            continue
        if item.property("truncated") and elide != ELIDE_NONE:
            elided += 1
            ELIDED.setdefault(text[:80], f"{label}, {item.width():.0f} px wide, {item.property('lineCount')} lines")
            continue
        if wrap == NO_WRAP and elide == ELIDE_NONE and item.implicitWidth() > item.width() + 1:
            problems.append(f"{label}: text is cut off: {text[:60]!r} needs {item.implicitWidth():.0f} px, has {item.width():.0f}")
            continue
        box = _box(item)
        # Text in a scrolling area may reach past it in the direction it scrolls (it scrolls into view), but
        # not sideways in an area that only scrolls up and down.
        if box is not None and box.inherits("QQuickFlickable"):
            if box.width() > 0 and float(box.property("contentWidth") or 0) <= box.width() + 1:
                r = item.mapRectToItem(box, item.boundingRect())
                if r.right() > box.width() + 1.5:
                    problems.append(f"{label}: text runs past the side of a scrolling area: {text[:60]!r} "
                                    f"(right edge {r.right():.0f}, area {box.width():.0f} wide, "
                                    f"content {float(box.property('contentWidth') or 0):.0f})")
                    continue
        elif box is not None and box.width() < win_w:
            r = item.mapRectToItem(box, item.boundingRect())
            if r.right() > box.width() + 1.5 or r.bottom() > box.height() + 1.5 or r.left() < -1.5:
                problems.append(f"{label}: text runs out of its box: {text[:60]!r}")
                continue
        if not _in_flickable(item):
            r = item.mapRectToItem(root, item.boundingRect())
            if r.right() > win_w + 1 or r.bottom() > win_h + 1:
                problems.append(f"{label}: text runs past the window: {text[:60]!r}")
    return problems, elided


def unreachable(root: QQuickItem, item: QQuickItem, label: str) -> list[str]:
    """Whether a press on this button gets to it: nothing else lies over its middle, and it is large enough to hit
    (24 px, WCAG 2.5.8). Under a floating bar or a dialog it can be covered for now, so that is no fault."""
    name = str(item.property("text") or item.property("title") or "").strip() or item.objectName() or item.metaObject().className().split("_QML")[0]
    out = []
    if min(item.width(), item.height()) < 23.5:
        out.append(f"{label}: too small to press: {name[:60]!r} is {item.width():.0f} x {item.height():.0f} px")
    at = hands.middle(item)
    if not (0 <= at.x() < root.width() and 0 <= at.y() < root.height()):
        return out
    area = item.parentItem()
    while area is not None and not area.inherits("QQuickFlickable"):
        area = area.parentItem()
    if area is not None and not area.contains(area.mapFromScene(at)):
        return out                                  # scrolled out of view
    hit = hands.topmost(root, at)
    if hit is None:
        # A page behind an open dialog is switched off as a whole.
        return out if not root.isEnabled() else [*out, f"{label}: a press on {name[:60]!r} reaches nothing"]
    if hands.inside(hit, item) or (area is not None and not hands.inside(hit, area)) or _in_overlay(hit):
        return out
    return [*out, f"{label}: {hit.metaObject().className().split('_QML')[0]} lies over {name[:60]!r} and takes its presses"]


def _in_overlay(item: QQuickItem | None) -> bool:
    while item is not None:
        if item.metaObject().className().startswith("QQuickOverlay"):
            return True
        item = item.parentItem()
    return False


def _wait(app: Any, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def sweep(app: Any, main: Any, pages: tuple[str, ...] = PAGES, sizes: tuple[tuple[int, int], ...] | None = None,
          modes: tuple[str, ...] = ("light",)) -> tuple[list[str], int]:
    """Check pages at every size. Light and dark change only colors, never sizes, so one mode is enough for
    the layout (the screenshots still show both)."""
    problems: list[str] = []
    elided = 0
    root = main.window.contentItem()
    if sizes is None:
        sizes = tuple(zones(main.window.devicePixelRatio()))
    before = main.theme.mode
    for mode in modes:
        main.theme.setMode(mode)
        for page in pages:
            main.window.setProperty("page", page)
            _wait(app, 1.0)       # a page shown for the first time lays out all its cards
            for w, h in sizes:
                main.resize(w, h)
                _wait(app, 0.4)   # long enough for wrapped text to settle, so a passing size is not measured
                p, e = check(root, f"{page} {w}x{h} {mode}")
                if p:
                    # A slow runner can still be laying out a long page (the Results page has hundreds of
                    # items). Look again after a second: only what is still wrong then is a fault.
                    _wait(app, 1.0)
                    p, e = check(root, f"{page} {w}x{h} {mode}")
                problems += p
                elided += e
    main.theme.setMode(before)
    return list(dict.fromkeys(problems)), elided




def _same_words(tip: str, name: str) -> bool:
    """True when a tooltip says little more than the label: the same words, give or take two."""
    import re

    def words(t: str) -> list[str]:
        return re.findall(r"[a-z0-9]+", t.lower())

    t, n = words(tip), words(name)
    return bool(n) and len(t) <= len(n) + 2 and set(n) <= set(t)


def missing_icons() -> list[str]:
    """Icon names in the QML files that parts/icons.js does not hold (they would show nothing), and characters of
    an icon font, which other systems do not have. Reads the files, so states that are not on screen count too."""
    import re

    from resolvent.gui.app import QML_DIR

    names = set(re.findall(r"^\s+(\w+):", (QML_DIR / "parts" / "icons.js").read_text(encoding="utf-8"), re.M))
    out = set()
    for f in QML_DIR.rglob("*.qml"):
        text = f.read_text(encoding="utf-8")
        if re.search("[\ue000-\uf8ff]|\\\\u[EFef][0-9A-Fa-f]{3}", text):
            out.add(f"{f.name}: use a name from parts/icons.js, not a character of an icon font")
        for m in re.finditer(r"\b(?:glyph|code|icon|codeOn)\s*:([^;\n]*)", text):
            for word in re.findall(r'"([a-z][A-Za-z0-9]*)"', re.sub(r'[=!]==?\s*"[^"]*"', "", m.group(1).split(", ")[0])):
                if word not in names:
                    out.add(f"icon {word!r} in {f.name} is not in parts/icons.js")
    return sorted(out)


def keyboard_walk(app: Any, main: Any, pages: tuple[str, ...] = ("test", "results", "settings", "about"),
                  size: tuple[int, int] = (760, 600)) -> list[str]:
    from PySide6.QtCore import QEvent, Qt
    from PySide6.QtGui import QKeyEvent

    # Without a window manager (Xvfb) nothing gives the window the focus, so ask for it. A desktop without a keyboard
    # (Weston without a screen) cannot give it. The X11 run covers the walk then.
    main.window.requestActivate()
    _wait(app, 0.5)
    if not main.window.isActive() and app.platformName() == "wayland":
        return []
    out: list[str] = []
    main.resize(*size)
    for page in pages:
        main.window.setProperty("page", page)
        _wait(app, 0.8)
        seen: list[Any] = []
        for _ in range(120):
            app.sendEvent(main.window, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier))
            app.sendEvent(main.window, QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Tab, Qt.KeyboardModifier.NoModifier))
            _wait(app, 0.03)
            f = main.window.activeFocusItem()
            if f is None:
                out.append(f"keyboard {page}: Tab left no control with focus")
                break
            if any(f is x for x in seen):
                break                              # went all the way round
            seen.append(f)
            name = str(f.property("text") or f.property("title") or f.metaObject().className().split("_QML")[0])
            ring = any(x.metaObject().className().startswith("FocusRing") and x.isVisible() for x in walk(f))
            if f.inherits("QQuickAbstractButton") and not ring:
                out.append(f"keyboard {page}: {name[:40]!r} has focus but shows no focus ring")
            r = f.mapRectToItem(main.window.contentItem(), f.boundingRect())
            if r.bottom() > main.height() + 1 or r.top() < -1:
                out.append(f"keyboard {page}: {name[:40]!r} has focus but is outside the window (not scrolled to)")
        if len(seen) < 3:
            out.append(f"keyboard {page}: Tab reached only {len(seen)} controls")
    return list(dict.fromkeys(out))


def find(main: Any, name: str) -> QObject | None:
    """The QML item with this objectName (QML items are found by walking the visual tree)."""
    for item in walk(main.window.contentItem()):
        if item.objectName() == name:
            return item
    return None


SAMPLE_PROGRESS = {
    "type": "progress", "phase": "dns", "elapsed_s": 95.0, "queries": 1234, "planned": 5738, "errors": 3,
    "rate": 9.6, "left_in_round": 4504, "eta_s": 470, "owners_done": 0, "owners_total": 0, "round": 1, "rounds": 1,
    "rounds_left": 0, "ping_ms": 3.0, "probes_left": 12, "units_live": 21, "units_off": 1, "set_aside_s": 4.0,
    "board": [{"unit": f"u{i}", "label": label, "median_ms": ms, "done": 60, "failed": 0, "off": off}
              for i, (label, ms, off) in enumerate([
                  ("Google Public DNS 8.8.8.8 (UDP)", 24.5, False),
                  ("Cloudflare for Families (malware) 2606:4700:4700::1112 (DoH3, port 8443)", 31.2, False),
                  ("Tencent DNSPod 1.12.12.12 (DoT)", 88.0, False),
                  ("Control D free (unfiltered) 76.76.2.11 (DoH)", None, True)])],
}


SHOT_SIZES = ((480, 400), (760, 600), (1280, 860))


def shoot(app: Any, main: Any, folder: str, name: str, pages: tuple[str, ...] | None) -> None:
    """Save pictures of the window, so a person can look at the real fonts and scaling (CI uploads them)."""
    import os

    os.makedirs(folder, exist_ok=True)
    scale = f"{main.window.devicePixelRatio():g}".replace(".", "_")
    scale += "-text" + f"{float(main.theme.property('text')):g}".replace(".", "_")
    for mode in ("light", "dark"):
        main.theme.setMode(mode)
        for page in pages or (None,):
            if page:
                main.window.setProperty("page", page)
            for w, h in SHOT_SIZES:
                main.resize(w, h)
                _wait(app, 0.4)
                # Start each picture at the top of the page, with no control focused, so the keyboard walk
                # or an earlier picture does not leave the page scrolled or a focus ring drawn.
                # Move the mouse pointer to the screen's far corner, away from the controls, so no tooltip
                # (shown on hover) covers the picture. On the CI runner it otherwise rests over the window.
                screen = main.window.screen()
                if screen is not None:
                    from PySide6.QtGui import QCursor

                    corner = screen.geometry().bottomRight()
                    QCursor.setPos(screen, corner.x() - 1, corner.y() - 1)
                    _wait(app, 0.1)
                focused = main.window.activeFocusItem()
                if focused is not None and focused is not main.window.contentItem():
                    focused.setFocus(False)
                for item in walk(main.window.contentItem()):
                    if item.inherits("QQuickFlickable"):
                        item.setProperty("contentY", float(item.property("originY") or 0))
                _wait(app, 0.2)
                main.window.grabWindow().save(os.path.join(folder, f"{name}{'-' + page if page else ''}-{mode}-{w}x{h}-at{scale}x.png"))
    main.theme.setMode("auto")


def _router_pages(app: Any, main: Any, shots: str, catalog: Any) -> tuple[list[str], int]:
    """The hidden section with made-up states, the normal page while it is open, and its two dialogs."""
    from resolvent.gui import sampledata

    problems: list[str] = []
    elided = 0
    sizes = by_width(zones(main.window.devicePixelRatio()))
    detected = sampledata.networks()[-1][1]
    main.window.setProperty("detected", dict(detected, router={"open": True, "here": True}))
    main.window.setProperty("routerCatalog", catalog)
    for name, state in sampledata.router_states():
        main.window.setProperty("router", state)
        main.window.setProperty("page", "router")
        _wait(app, 0.6)
        page = find(main, "routerTestPage")
        if page is not None and state.get("set_up"):
            QMetaObject.invokeMethod(page, "openAll", Q_ARG("QVariant", True))
        problems += keyboard_walk(app, main, pages=("router",))
        for pages in (("router",), ("test",)) if state.get("set_up") else (("router",),):
            p, e = sweep(app, main, pages=pages, sizes=sizes)
            problems += [x.replace(f"{pages[0]} ", f"{pages[0]} ({name}) ", 1) for x in p]
            elided += e
        if shots:
            main.window.setProperty("page", "router")
            shoot(app, main, shots, f"router-{name}", None)
        if page is not None:
            QMetaObject.invokeMethod(page, "openAll", Q_ARG("QVariant", False))
    main.window.setProperty("router", {"open": False})
    main.window.setProperty("page", "about")
    for dialog, opener in (("unlockDialog", "begin"), ("offlineDialog", "open")):
        d = main.window.findChild(QObject, dialog)
        if d is None:
            problems.append(f"{dialog} was not found, so it was not checked")
            continue
        if dialog == "offlineDialog":
            d.setProperty("waiting", {"kind": "internet", "s": 14100})
        QMetaObject.invokeMethod(d, opener)
        for w, h in sizes:
            main.resize(w, h)
            _wait(app, 0.15)
            p, e = check(main.window.contentItem(), f"{dialog} {w}x{h}")
            problems += p
            elided += e
        if shots:
            shoot(app, main, shots, dialog, None)
        QMetaObject.invokeMethod(d, "close")
        _wait(app, 0.4)
    main.window.setProperty("page", "test")
    return problems, elided


def run(out_path: str | None = None, wait_s: float = 60.0) -> int:
    """The `--layout-check` command: build the window with the engine, fill each page (a sample test in
    progress, the four safety checks, the results of earlier tests if there are any), sweep every page at
    the Snap Layout sizes for this scaling, in light and dark, and write a JSON report."""
    import json
    import os
    import sys

    # Measure settled layouts: with motion on, a card can be caught halfway through its entrance.
    os.environ["RESOLVENT_MOTION"] = "0"

    from resolvent.gui.app import MainWindow, create_application

    if os.environ.get("RESOLVENT_SAMPLE_RUNS"):
        from resolvent.gui import sampledata

        sampledata.write()
    app = create_application([sys.argv[0]])
    main = MainWindow(start_engine=True)
    main.show()
    t0 = time.time()
    while main.window.property("busy") and time.time() - t0 < wait_s:
        _wait(app, 0.2)
    _wait(app, 1.0)
    report: dict[str, Any] = {"scale": main.window.devicePixelRatio(), "ready": not main.window.property("busy"),
                              "fatal": str(main.window.property("fatal") or ""), "sizes": [list(z) for z in zones(main.window.devicePixelRatio())]}
    shots = os.environ.get("RESOLVENT_SHOTS", "")
    # The opening panel (shown while the network is read) and its error text, at every size.
    catalog = main.window.property("catalog")
    problems0: list[str] = []
    for fatal in ("", "The engine did not answer within 60 seconds. Restart Resolvent. If this keeps happening, "
                      "send engine.log from the settings folder."):
        main.window.setProperty("catalog", None)
        main.window.setProperty("fatal", fatal)
        for w, h in zones(main.window.devicePixelRatio()):
            main.resize(w, h)
            _wait(app, 0.1)
            p0, _ = check(main.window.contentItem(), f"opening panel{' (error)' if fatal else ''} {w}x{h}")
            problems0 += p0
            behind = find(main, "shell")
            if behind is not None and behind.property("enabled"):
                problems0.append("opening panel: the page behind it still takes clicks, hover, and Tab")
        if shots:
            shoot(app, main, shots, "opening-error" if fatal else "opening", None)
    main.window.setProperty("fatal", "")
    main.window.setProperty("catalog", catalog)
    _wait(app, 0.3)
    problems, elided = sweep(app, main, pages=("test", "results", "settings", "about"))
    problems = list(dict.fromkeys(problems0)) + problems
    # Keyboard: Tab must reach every control on each page, and each one must scroll into view with its
    # focus ring showing.
    problems += keyboard_walk(app, main)
    # The Test page with each kind of network (made up), so every card and tag is checked.
    if os.environ.get("RESOLVENT_SAMPLE_RUNS"):
        from resolvent.gui import sampledata

        real = main.window.property("detected")
        for name, det in sampledata.networks():
            main.window.setProperty("detected", det)
            _wait(app, 0.5)
            pn, en = sweep(app, main, pages=("test",), sizes=by_width(zones(main.window.devicePixelRatio())))
            problems += [p.replace("test ", f"test ({name}) ", 1) for p in pn]
            elided += en
            if shots:
                shoot(app, main, shots, f"test-{name}", None)
        # Every line of the Test page open, on the network with the most cards.
        main.window.setProperty("detected", sampledata.networks()[0][1])
        test_page = find(main, "testPage")
        if test_page is None:
            problems.append("the Test page was not found, so its open lines were not checked")
        else:
            QMetaObject.invokeMethod(test_page, "openAll", Q_ARG("QVariant", True))
        _wait(app, 0.5)
        pn, en = sweep(app, main, pages=("test",), sizes=by_width(zones(main.window.devicePixelRatio())))
        problems += [p.replace("test ", "test (lines open) ", 1) for p in pn]
        elided += en
        if shots:
            shoot(app, main, shots, "test-open", None)
        if test_page is not None:
            QMetaObject.invokeMethod(test_page, "openAll", Q_ARG("QVariant", False))
        p4, e4 = _router_pages(app, main, shots, catalog)
        problems += p4
        elided += e4
        main.window.setProperty("detected", real)
        _wait(app, 0.5)
    # The network editor, at every size.
    editor = main.window.findChild(QObject, "networkEditor")   # a popup is not in the item tree
    det = main.window.property("detected")
    if editor is None:
        problems.append("the network editor was not found, so it was not checked")
    elif det:
        net = det.toVariant()["network"] if hasattr(det, "toVariant") else det["network"]
        QMetaObject.invokeMethod(editor, "edit", Q_ARG("QVariant", net))
        for w, h in zones(main.window.devicePixelRatio()):
            main.resize(w, h)
            _wait(app, 0.1)
            pe, ee = check(main.window.contentItem(), f"network editor {w}x{h}")
            problems += pe
            elided += ee
        if shots:
            shoot(app, main, shots, "network-editor", None)
        QMetaObject.invokeMethod(editor, "close")
        _wait(app, 0.3)
    # The add-a-resolver dialog with every protocol on, so all its fields show.
    reditor = main.window.findChild(QObject, "resolverEditor")
    if reditor is None:
        problems.append("the resolver editor was not found, so it was not checked")
    else:
        sample = {"id": "sample", "name": "A resolver with a long name to check wrapping", "operator": "Example",
                  "filtering": "security", "endpoint": [
                      {"protocol": p, "ips": ["192.0.2.53", "2001:db8::53"],
                       **({"host": "dns.example.net"} if p not in ("udp", "tcp") else {})}
                      for p in ("udp", "tcp", "dot", "doh", "doh3", "doq")]}
        QMetaObject.invokeMethod(reditor, "begin", Q_ARG("QVariant", sample), Q_ARG("QVariant", False))
        # Everything the editor can show at once: the examples, a server check with every kind of result,
        # and lines with errors.
        reditor.setProperty("showExamples", True)
        reditor.setProperty("probe", {"ip": "192.0.2.53", "host": "dns.example.net", "path": "/dns-query", "notes": [
            "dns.example.net was looked up through Cloudflare's DNS over HTTPS."], "results": [
            {"protocol": "udp", "ok": True, "ms": 12.3, "detail": ""}, {"protocol": "tcp", "ok": True, "ms": 14.0, "detail": ""},
            {"protocol": "dot", "ok": False, "detail": "TimeoutError: no answer in 4 s"},
            {"protocol": "doh", "ok": True, "ms": 20.1, "detail": ""},
            {"protocol": "doh3", "ok": False, "skipped": True, "detail": "needs the server's name to check its certificate"},
            {"protocol": "doq", "ok": False, "detail": "ConnectionRefusedError: [Errno 111] the server refused the connection"}]})
        for w, h in zones(main.window.devicePixelRatio()):
            main.resize(w, h)
            _wait(app, 0.1)
            pr, er = check(main.window.contentItem(), f"resolver editor {w}x{h}")
            problems += pr
            elided += er
        if shots:
            shoot(app, main, shots, "resolver-editor", None)
        QMetaObject.invokeMethod(reditor, "close")
        _wait(app, 0.3)
    # Every section of the Settings page, with its first editor open.
    settings = find(main, "settingsPage")
    if settings is None:
        problems.append("the Settings page was not found, so its sections were not checked")
    else:
        main.window.setProperty("page", "settings")
        _wait(app, 1.5)
        for section in ("resolvers", "names", "websites", "devices", "limits", "look"):
            settings.setProperty("section", section)
            sec_name = {"resolvers": "resolversSection", "names": "namesSection", "devices": "devicesSection"}.get(section, "")
            sec = find(main, sec_name) if sec_name else None
            if sec is not None:
                QMetaObject.invokeMethod(sec, "openFirst")
            _wait(app, 0.8)
            ps, es = sweep(app, main, pages=("settings",), sizes=by_width(zones(main.window.devicePixelRatio())))
            problems += [p.replace("settings ", f"settings ({section}) ", 1) for p in ps]
            elided += es
            if shots:
                shoot(app, main, shots, f"settings-{section}", None)
        settings.setProperty("section", "resolvers")
    # The Results page's three views, with the tests that exist (sample tests when RESOLVENT_SAMPLE_RUNS is set).
    results = find(main, "resultsPage")
    if results is None:
        problems.append("the Results page was not found, so its views were not checked")
    else:
        main.window.setProperty("page", "results")
        _wait(app, 1.5)
        # The score details of the best address, so that card is checked too.
        summ = results.property("summary")
        summ = summ.toVariant() if hasattr(summ, "toVariant") else summ
        if summ and summ.get("units"):
            results.setProperty("pickedUid", summ["units"][0]["uid"])
        for view, part in (("tests", "overview"), ("tests", "charts"), ("tests", "table"), ("compare", "overview"), ("decide", "overview")):
            results.setProperty("view", view)
            results.setProperty("part", part)
            if view == "compare":
                cmp_view = find(main, "compareView")
                if cmp_view is not None:
                    QMetaObject.invokeMethod(cmp_view, "pickFirst", Q_ARG("QVariant", 4))
            _wait(app, 1.5)
            pv, ev = sweep(app, main, pages=("results",), sizes=by_width(zones(main.window.devicePixelRatio())))
            problems += [p.replace("results ", f"results ({view} {part}) ", 1) for p in pv]
            elided += ev
            if shots:
                shoot(app, main, shots, f"results-{view}-{part}", None)
        results.setProperty("view", "tests")
        results.setProperty("part", "overview")
    if shots:
        shoot(app, main, shots, "page", ("test", "results", "settings", "about"))
    main.backend.runEvent.emit({"type": "started", "run_dir": "x", "estimate": {}})
    main.backend.runEvent.emit({"type": "event", "t": 0, "what": "Pausing Quad9 [DoH 9.9.9.9]", "detail": "At least 3 errors in 30 s. Paused for 60 s (possible rate limiting).", "level": "warn"})
    main.backend.runEvent.emit(SAMPLE_PROGRESS)
    p2, e2 = sweep(app, main, pages=("running",))
    problems += p2
    elided += e2
    if shots:
        shoot(app, main, shots, "page", ("running",))
    checks = find(main, "safetyChecks")
    if checks is None:
        problems.append("the safety checks were not found, so they were not checked")
    else:
        checks.setProperty("report", {"by_category": {"antivirus": ["Bitdefender"], "vpn": [], "adblock": [], "dnsapp": []}})
        checks.setProperty("intercept", {"verdict": "intercepted", "issuer": "Example Web Shield Root"})
        for step in range(4):
            QMetaObject.invokeMethod(checks, "preview", Q_ARG("QVariant", step))
            for w, h in zones(main.window.devicePixelRatio())[:6]:
                main.resize(w, h)
                _wait(app, 0.15)
                p3, e3 = check(main.window.contentItem(), f"safety check {step + 1} {w}x{h}")
                problems += p3
                elided += e3
            if shots and step in (0, 3):
                shoot(app, main, shots, f"safety{step + 1}", None)
        QMetaObject.invokeMethod(checks, "dismiss")
        _wait(app, 0.4)
    problems += missing_icons()
    report.update({"qml_errors": main.errors, "problems": problems, "elided": elided, "elided_texts": [f"{t} (first at {ELIDED[t]})" for t in sorted(ELIDED)],
                   "passed": not problems and not main.errors and report["ready"]})
    text = json.dumps(report, indent=1)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    elif sys.stdout is not None:
        print(text)
    main.close()
    _wait(app, 0.3)
    os._exit(0 if report["passed"] else 1)   # the engine thread may still be waiting on the pipe
