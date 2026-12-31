"""My router through the window, the way the owner uses it: he presses the version number, types the PIN, compares the
key, enters the passwords, closes the app and opens it again. Every press is a mouse event at the place where the button
is drawn, and the router is a made-up one with real SSH.
"""

from __future__ import annotations

import asyncio
import sys
import threading
import time
from pathlib import Path

import pytest

from tests.router_engine import PIN
from tests.test_router import Router

pytest.importorskip("PySide6.QtQuick")


@pytest.fixture
def made_up_router():
    """The router in a thread of its own, because the window needs this one."""
    loop, router = asyncio.new_event_loop(), Router()
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    asyncio.run_coroutine_threadsafe(router.start(), loop).result(20)
    yield router
    asyncio.run_coroutine_threadsafe(router.stop(), loop).result(20)
    loop.call_soon_threadsafe(loop.stop)


class Owner:
    def __init__(self) -> None:
        from resolvent.gui.app import MainWindow, create_application

        self.app = create_application(["test"])
        self.main = MainWindow(start_engine=True)
        self.w = self.main.window
        self.w.resize(1280, 1000)
        self.main.show()
        assert self.until(lambda: not self.w.property("busy"), 90)

    def until(self, test, seconds=20.0) -> bool:
        from resolvent.gui.uitest import _until

        return _until(self.app, test, seconds)

    def sees(self, text: str) -> bool:
        from resolvent.gui.layoutcheck import walk

        return any(text in str(i.property("text") or "") for i in walk(self.w.contentItem()) if i.isVisible())

    def click(self, text: str) -> None:
        from resolvent.gui import uitest

        assert uitest._click(self.app, self.main, text), (text, uitest.WHY)

    def fill(self, label: str, text: str) -> None:
        """Press the field with this name and type into it, over what it holds."""
        from resolvent.gui import hands
        from resolvent.gui.layoutcheck import walk

        field = next(i for i in walk(self.w.contentItem()) if i.metaObject().className().startswith("Field_QMLTYPE")
                     and i.isVisible() and i.property("label") == label)
        box = next(i for i in walk(field) if i.inherits("QQuickTextField"))
        hands.scroll_to(box)
        self.app.processEvents()
        hands.press_at(self.app, self.w, hands.middle(box))
        assert box.property("activeFocus"), label
        box.metaObject().invokeMethod(box, "selectAll")
        hands.type_text(self.app, self.w, text)
        assert field.property("text") == text, label

    def open_section(self) -> None:
        from PySide6.QtCore import QObject

        from resolvent.gui import hands
        from resolvent.gui.uitest import need

        self.w.setProperty("page", "about")
        self.until(lambda: False, 0.6)
        version = need(self.main, "versionNumber")
        for _ in range(7):
            hands.press_at(self.app, self.w, hands.middle(version))
        dialog = self.w.findChild(QObject, "unlockDialog")
        assert self.until(lambda: bool(dialog.property("opened")), 5)
        hands.type_text(self.app, self.w, PIN)
        assert self.until(lambda: self.w.property("page") == "router", 10), dialog.property("error")
        assert self.until(lambda: not dialog.property("visible"), 5)

    def close(self) -> None:
        assert not self.main.errors, self.main.errors
        self.main.close()
        self.until(lambda: False, 0.5)


@pytest.mark.timeout(300)
def test_the_owner_sets_up_his_router_and_finds_it_again(made_up_router, tmp_path, monkeypatch):
    from resolvent.engine import link

    monkeypatch.setenv("RESOLVENT_HOME", str(tmp_path))
    monkeypatch.setenv("ROUTER_PORT", str(made_up_router.port))
    engine = str(Path(__file__).with_name("router_engine.py"))
    monkeypatch.setattr(link, "engine_command", lambda address: [sys.executable, engine, address])

    me = Owner()
    assert not me.sees("My router")
    me.open_section()
    assert me.sees("Set up the router") and made_up_router.ssh_tries == []
    me.fill("Router address", "127.0.0.1")
    me.click("Read the key")
    assert me.until(lambda: me.sees(made_up_router.key.get_fingerprint()))
    assert made_up_router.ssh_tries == [], "a password went out before the key was compared"
    me.click("These are the fingerprints of my router")
    me.fill("SSH password", "wrong-ssh")
    me.fill("AdGuard Home password", "right-agh")
    me.click("Save and connect")
    assert me.until(lambda: made_up_router.ssh_tries == ["wrong-ssh"])
    time.sleep(0.2)
    me.fill("SSH password", "right-ssh")
    me.click("Save and connect")
    assert me.until(lambda: me.sees("The router is ready"), 30)
    assert me.until(lambda: me.sees("My router"))
    me.close()

    tries = list(made_up_router.ssh_tries)
    me = Owner()
    assert not me.sees("My router"), "the section closes with the app"
    me.open_section()
    assert me.until(lambda: me.sees("The router is ready"), 30), "no password is asked again"
    assert made_up_router.ssh_tries[len(tries):] == ["right-ssh"]
    me.click("Check again")
    # Everything goes with "Lock and forget"
    from resolvent.gui.layoutcheck import walk

    next(i for i in walk(me.w.contentItem()) if i.objectName() == "fold" and i.property("title") == "Access").setProperty("open", True)
    me.until(lambda: False, 0.5)
    me.click("Lock and forget")
    me.click("Yes, lock and forget")
    assert me.until(lambda: me.w.property("page") == "test") and me.until(lambda: not me.sees("My router"))
    assert (tmp_path / "store.json").read_text() == "{}"
    me.close()
