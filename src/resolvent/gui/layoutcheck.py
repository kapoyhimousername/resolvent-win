"""Automated layout checks for the window (requirement R16: no text overflow at any size).

check(window) walks every visible item of the current page and reports:
- text that is cut off without an ellipsis (a single line wider than the room it has),
- text that runs past the right or bottom edge of the box it sits in (the mockup's DoH3 chip fault),
- items wider than the window, outside scrolling areas.
Text that ends in an ellipsis on purpose (long resolver names in narrow lists, with the full name in a
tooltip) is allowed and counted separately.

sweep() repeats the check on every page, at several window sizes, in light and dark.
"""

from __future__ import annotations

import time
from typing import Any

from PySide6.QtCore import Q_ARG, QMetaObject, QObject
from PySide6.QtQuick import QQuickItem

PAGES = ("test", "running", "results", "settings", "about")
# Screens to model Snap Layout zones on (physical pixels). Add the user's own screens here.
SCREENS = ((1920, 1080), (2560, 1440), (1366, 768), (1920, 1200), (2880, 1800))
TASKBAR = 48          # logical pixels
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
            out.add((max(MIN_W, int(zw)), max(MIN_H, int(zh))))
    return sorted(out)


SIZES = tuple(zones(1.0))
ELIDED: set[str] = set()   # every text that was shortened with an ellipsis, for review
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
    """The nearest ancestor that draws a box (a Rectangle with a fill or a border)."""
    p = item.parentItem()
    while p is not None:
        if p.inherits("QQuickRectangle"):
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
        if item.inherits("QQuickImage") and _visible(item) and item.width() > 0:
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
            ELIDED.add(text[:80])
            continue
        if wrap == NO_WRAP and elide == ELIDE_NONE and item.implicitWidth() > item.width() + 1:
            problems.append(f"{label}: text is cut off: {text[:60]!r} needs {item.implicitWidth():.0f} px, has {item.width():.0f}")
            continue
        box = _box(item)
        if box is not None and box.inherits("QQuickRectangle") and box.width() < win_w:
            r = item.mapRectToItem(box, item.boundingRect())
            if r.right() > box.width() + 1.5 or r.bottom() > box.height() + 1.5 or r.left() < -1.5:
                problems.append(f"{label}: text runs out of its box: {text[:60]!r}")
                continue
        if not _in_flickable(item):
            r = item.mapRectToItem(root, item.boundingRect())
            if r.right() > win_w + 1 or r.bottom() > win_h + 1:
                problems.append(f"{label}: text runs past the window: {text[:60]!r}")
    return problems, elided


def _wait(app: Any, seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


def sweep(app: Any, main: Any, pages: tuple[str, ...] = PAGES, sizes: tuple[tuple[int, int], ...] | None = None,
          modes: tuple[str, ...] = ("light", "dark")) -> tuple[list[str], int]:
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
            for w, h in sizes:
                main.resize(w, h)
                _wait(app, 0.15)
                p, e = check(root, f"{page} {w}x{h} {mode}")
                problems += p
                elided += e
    main.theme.setMode(before)
    return list(dict.fromkeys(problems)), elided


def find(main: Any, name: str) -> QObject | None:
    """The QML item with this objectName (QML items are found by walking the visual tree)."""
    for item in walk(main.window.contentItem()):
        if item.objectName() == name:
            return item
    return None


SAMPLE_PROGRESS = {
    "type": "progress", "phase": "dns", "elapsed_s": 95.0, "queries": 1234, "planned": 5738, "errors": 3,
    "rate": 9.6, "left_in_round": 4504, "eta_s": 470, "owners_done": 0, "owners_total": 0, "round": 1, "rounds": 1,
    "rounds_left": 0, "ping_ms": 3.0, "probes_left": 12, "units_live": 21, "units_off": 1,
    "board": [{"unit": f"u{i}", "label": label, "median_ms": ms, "done": 60, "failed": 0, "off": off}
              for i, (label, ms, off) in enumerate([
                  ("Google Public DNS [UDP 8.8.8.8]", 24.5, False),
                  ("Cloudflare for Families (malware) [DoH3 2606:4700:4700::1112 port 8443]", 31.2, False),
                  ("Tencent DNSPod [DoT 1.12.12.12]", 88.0, False),
                  ("Control D free (unfiltered) [DoH 76.76.2.11]", None, True)])],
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
                main.window.grabWindow().save(os.path.join(folder, f"{name}{'-' + page if page else ''}-{mode}-{w}x{h}-at{scale}x.png"))
    main.theme.setMode("auto")


def run(out_path: str | None = None, wait_s: float = 60.0) -> int:
    """The `--layout-check` command: build the window with the engine, fill each page (a sample test in
    progress, the four safety checks, the results of earlier tests if there are any), sweep every page at
    the Snap Layout sizes for this scaling, in light and dark, and write a JSON report."""
    import json
    import os
    import sys

    from resolvent.gui.app import MainWindow, create_application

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
                      "send the log file from the settings folder."):
        main.window.setProperty("catalog", None)
        main.window.setProperty("fatal", fatal)
        for w, h in zones(main.window.devicePixelRatio()):
            main.resize(w, h)
            _wait(app, 0.1)
            p0, _ = check(main.window.contentItem(), f"opening panel{' (error)' if fatal else ''} {w}x{h}")
            problems0 += p0
        if shots:
            shoot(app, main, shots, "opening-error" if fatal else "opening", None)
    main.window.setProperty("fatal", "")
    main.window.setProperty("catalog", catalog)
    _wait(app, 0.3)
    problems, elided = sweep(app, main, pages=("test", "results", "settings", "about"))
    problems = list(dict.fromkeys(problems0)) + problems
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
    report.update({"qml_errors": main.errors, "problems": problems, "elided": elided, "elided_texts": sorted(ELIDED),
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
