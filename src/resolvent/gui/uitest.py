"""The `--ui-test` command: a real test driven through the window, with real mouse and key events (hands.py).

It picks a Quick test of two resolvers over UDP, clicks Start, ticks each of the four safety checks and
clicks Continue, waits for the test to finish, and then opens the results, Compare (with an earlier test
if there is one), and Decide. At the end it tries the hidden section with a wrong PIN. Each step is checked, and a JSON report says which passed. CI runs it from
the installed app on Windows, Fedora and Ubuntu.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QMetaObject, QObject, QPointF

from resolvent import config, identity
from resolvent.gui import hands
from resolvent.gui.layoutcheck import _wait, find, walk

RESOLVERS = ["cloudflare", "google"]
# Labels this test clicks. tests/test_app_and_engine.py checks that the window still has each of them.
CONFIRMS = ["Web protection is off or not present", "No VPN is connected",
            "No ad blocker or filter is running on this PC", "No DNS app is running"]
BUTTONS = ["Start test", "Continue", "View results"]
WHY: dict[str, str] = {}        # why the last press on a button failed, by its text


def need(main: Any, name: str) -> Any:
    """The QML item with this objectName. A missing item is a fault in the window, so it stops the test."""
    item = find(main, name)
    if item is None:
        raise RuntimeError(f"the window has no item named {name!r}")
    return item


def _buttons(main: Any, text: str, within: Any = None) -> list[Any]:
    """Visible buttons and chips with this text, inside `within` (an item) or anywhere in the window."""
    out = []
    for item in walk(within if within is not None else main.window.contentItem()):
        name = item.metaObject().className()
        if name.startswith(("Btn_QMLTYPE", "MainButton_QMLTYPE", "CheckChip_QMLTYPE")) and item.isVisible():
            if str(item.property("text") or item.property("title") or "") == text:
                out.append(item)
    return out


def _click(app: Any, main: Any, text: str, wait_s: float = 10.0, within: Any = None) -> bool:
    """Click the visible, enabled button or chip with this text. Waits for it to appear and be enabled."""
    end = time.time() + wait_s
    while time.time() < end:
        for b in _buttons(main, text, within):
            if b.property("enabled"):
                WHY[text] = hands.click(app, main.window, b)
                _wait(app, 0.3)
                if not WHY[text]:
                    return True
        _wait(app, 0.2)
    return False


def _until(app: Any, test: Any, wait_s: float) -> bool:
    end = time.time() + wait_s
    while time.time() < end:
        if test():
            return True
        _wait(app, 0.25)
    return False


def run(out_path: str | None = None) -> int:
    from resolvent.gui.app import MainWindow, create_application

    app = create_application([sys.argv[0]])
    main = MainWindow(start_engine=True)
    main.show()
    steps: list[dict[str, Any]] = []

    def step(name: str, ok: bool, detail: str = "") -> bool:
        steps.append({"step": name, "ok": bool(ok), "detail": detail or ("" if ok else "; ".join(f"{k}: {v}" for k, v in WHY.items() if v))})
        return bool(ok)

    def finish() -> int:
        passed = all(s["ok"] for s in steps) and not main.errors
        text = json.dumps({"passed": passed, "steps": steps, "qml_errors": main.errors}, indent=1)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write(text)
        elif sys.stdout is not None:
            print(text)
        main.close()
        _wait(app, 0.3)
        os._exit(0 if passed else 1)

    # An error ends in the report too. Without this the packaged app shows a message box and waits for a click.
    try:
        return _drive(app, main, step, finish)
    except Exception:  # noqa: BLE001
        step("the test runs without an error", False, traceback.format_exc())
        return finish()


def _drive(app: Any, main: Any, step: Callable[..., bool], finish: Callable[[], int]) -> int:
    w = main.window
    step("the taskbar button takes its icon and name from the window",
         app.desktopFileName() == identity.DESKTOP_ID if sys.platform.startswith("linux")
         else sys.platform != "win32" or not getattr(sys, "frozen", False) or main.identity_ok is True)
    if not step("the window reads the network", _until(app, lambda: not w.property("busy"), 90),
                str(w.property("fatal") or "")):
        return finish()

    page = need(main, "testPage")
    rows = [i.property("resolver") for i in walk(w.contentItem()) if i.metaObject().className().startswith("ResolverRow_QMLTYPE")]
    shown = {(r.toVariant() if hasattr(r, "toVariant") else r).get("id") for r in rows}
    known = {r.id for r in config.load_defaults().resolvers}
    step("the Test page lists every built-in resolver", known <= shown, f"{len(known & shown)} of {len(known)}")
    page.setProperty("profile", "quick")
    page.setProperty("protocols", ["udp"])
    page.setProperty("family", "ipv4")
    page.setProperty("picked", RESOLVERS)
    QMetaObject.invokeMethod(page, "refresh")
    step("the estimate updates for the choices",
         _until(app, lambda: bool(page.property("est")) and bool(page.property("canStart")), 20))
    if not step("Start the test opens the safety checks", _click(app, main, "Start test")):
        return finish()

    checks = need(main, "safetyChecks")
    step("the safety checks finish looking at this PC",
         _until(app, lambda: checks.property("report") is not None and not checks.property("checking"), 60))
    dialog = need(main, "safetyDialog")
    for i, confirm in enumerate(CONFIRMS):
        nxt = "Continue" if i < 3 else "Start test"
        locked_before = not any(b.property("enabled") for b in _buttons(main, nxt, dialog))
        step(f"safety check {i + 1}: {nxt} is off until the box is ticked", locked_before)
        if not step(f"safety check {i + 1}: tick the box", _click(app, main, confirm, within=dialog)):
            return finish()
        ok = _click(app, main, nxt, 20, within=dialog)
        if not step(f"safety check {i + 1}: {nxt}", ok,
                    "" if ok else "Continue stayed off (HTTPS interception found?)" if i == 0 else "the button stayed off"):
            return finish()

    running = need(main, "runningPage")
    step("the test starts", _until(app, lambda: running.property("state") == "running", 60),
         str(running.property("detail") or ""))
    step("the taskbar shows progress", sys.platform != "win32" or bool(main._keeper.progress.ok))
    done = _until(app, lambda: running.property("state") in ("finished", "failed"), 600)
    step("the test finishes", done and running.property("state") == "finished", str(running.property("detail") or ""))

    if not step("Open the results", _click(app, main, "View results")):
        return finish()
    results = need(main, "resultsPage")

    def ranked() -> int:
        s = results.property("summary")
        s = s.toVariant() if hasattr(s, "toVariant") else s
        return len([u for u in (s or {}).get("units", []) if u.get("rank")])

    step("the results show a ranking", _until(app, lambda: ranked() > 0, 60), f"{ranked()} ranked")
    runs = results.property("runs")
    runs = runs.toVariant() if hasattr(runs, "toVariant") else runs
    if len(runs or []) >= 2:
        results.setProperty("view", "compare")
        cmp_view = need(main, "compareView")
        from PySide6.QtCore import Q_ARG
        QMetaObject.invokeMethod(cmp_view, "pickFirst", Q_ARG("QVariant", 2))

        def compared() -> int:
            r = cmp_view.property("result")
            r = r.toVariant() if hasattr(r, "toVariant") else r
            return len((r or {}).get("rows", []))

        step("Compare lines up two tests", _until(app, lambda: compared() > 0, 60), f"{compared()} rows")
    results.setProperty("view", "decide")
    dv = need(main, "decisionView")

    def decided() -> bool:
        n = dv.property("networks")
        return n is not None and (hasattr(n, "toVariant") or isinstance(n, list))

    step("Decide answers", _until(app, decided, 30), str(dv.property("error") or ""))

    _hidden_section(app, main, step)
    return finish()


def _hidden_section(app: Any, main: Any, step: Callable[..., bool]) -> None:
    """Six presses on the version in About do nothing, the seventh asks for the PIN, and a wrong PIN opens nothing."""
    w = main.window
    about = next(b for b in walk(w.contentItem()) if b.metaObject().className().startswith("NavItem_QMLTYPE") and b.property("text") == "About")
    step("a press on About opens it", not hands.click(app, w, about) and w.property("page") == "about")
    _wait(app, 1.0)
    unlock = w.findChild(QObject, "unlockDialog")
    version, shimmer = need(main, "versionNumber"), need(main, "versionShimmer")
    step("light runs over the version", main.motion.mode == "off" or _until(app, lambda: float(shimmer.property("at")) > 0, 10)
         or not main.motion.on)
    at = hands.middle(version)
    # Not all presses are clean: some slide, and some land beside the text.
    for drift, dx in ((None, 0), (QPointF(0, 14), 0), (None, 0), (QPointF(0, -20), 0), (None, -version.width() / 2 + 6), (None, 0)):
        hands.press_at(app, w, at + QPointF(dx, 0), drift)
        _wait(app, 0.12)
    step("six presses on the version are counted and open nothing",
         w.property("knocks") == 6 and unlock is not None and not unlock.property("visible"), f"{w.property('knocks')} counted")
    hands.press_at(app, w, at)
    if not step("the seventh press asks for the PIN", unlock is not None and _until(app, lambda: bool(unlock.property("opened")), 5)):
        return
    # A person who counts wrong goes on pressing. Such a press can land on Cancel, which lies in the middle of the window.
    hands.press_at(app, w, at)
    _click(app, main, "Cancel", within=None)
    step("presses that come too late do not close the PIN dialog", bool(unlock.property("visible")))
    hands.type_text(app, w, "000000")
    step("a wrong PIN is refused", _until(app, lambda: bool(unlock.property("error")), 20), str(unlock.property("error") or ""))
    router = w.property("router")
    router = router.toVariant() if hasattr(router, "toVariant") else router
    step("the section stays closed", not (router or {}).get("open"))
    step("Cancel closes the PIN dialog", _click(app, main, "Cancel") and _until(app, lambda: not unlock.property("visible"), 5))
