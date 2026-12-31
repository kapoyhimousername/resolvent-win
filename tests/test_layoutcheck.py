"""The layout checker must catch the faults it is meant to catch, and pass layouts that are fine.

Each case is a small QML scene. A checker that reports nothing for every scene would pass the real
window without proving anything, so the faulty scenes here must each produce a problem.
"""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtQuick")

from PySide6.QtCore import QUrl  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402
from PySide6.QtQuick import QQuickView  # noqa: E402

from resolvent.gui import layoutcheck  # noqa: E402

LONG = "Cloudflare for Families (malware) over DoH3 on port 8443"


@pytest.fixture(scope="module")
def app():
    return QGuiApplication.instance() or QGuiApplication([])


def scene(app, tmp_path, body: str, w: int = 400, h: int = 300):
    qml = tmp_path / "scene.qml"
    qml.write_text(f"import QtQuick\nimport QtQuick.Controls\nRectangle {{ width: {w}; height: {h}; color: 'white'\n{body}\n}}\n")
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(qml)))
    assert not view.errors(), view.errors()
    view.resize(w, h)
    view.show()
    layoutcheck._wait(app, 0.4)      # anchors and layouts settle (slower on the Windows runner)
    return view, layoutcheck.check(view.rootObject(), "case")


def test_cut_off_text_is_caught(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, f"Text {{ width: 120; text: '{LONG}' }}")
    assert any("cut off" in p for p in problems), problems


def test_elided_text_is_counted_not_failed(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, f"Text {{ width: 120; elide: Text.ElideRight; text: '{LONG}' }}")
    assert problems == [] and elided == 1


def test_squeezed_text_is_caught(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, "Text { width: 6; elide: Text.ElideRight; text: 'Stop the test' }")
    assert any("squeezed" in p for p in problems), problems


def test_button_in_a_wrapping_row_keeps_its_text(app, tmp_path):
    """A button inside a Flow once lost its text (its width depended on itself)."""
    qml_dir = os.path.join(os.path.dirname(layoutcheck.__file__), "qml")
    body = ("property var theme: QtObject { property var c: ({acc: 'blue', accTx: 'white', tx: 'black', card: 'white', "
            "card2: 'white', track: 'grey', stroke2: 'grey'}) }\n"
            "BtnRow { width: 380\n Btn { text: 'Open the settings folder'; glyph: 'x'; tip: 'a' }\n Btn { text: 'Stop the test'; tip: 'b' }\n"
            " Btn { text: 'No tooltip' }\n Btn { glyph: 'y' }\n Btn { text: 'Save'; tip: 'Save it now' } }")
    qml = tmp_path / "scene.qml"
    parts = QUrl.fromLocalFile(os.path.join(qml_dir, "parts")).toString()   # a file:/// URL on Windows too
    qml.write_text(f"import QtQuick\nimport QtQuick.Layouts\nimport '{parts}'\n"
                   f"Rectangle {{ id: rootItem; width: 400; height: 200; color: 'white'\n{body}\n}}\n")
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(qml)))
    assert not view.errors(), view.errors()
    view.show()
    layoutcheck._wait(app, 0.1)
    widths = {str(i.property("text")): i.width() for i in layoutcheck.walk(view.rootObject()) if i.inherits("QQuickText")}
    assert widths.get("Open the settings folder", 0) > 100 and widths.get("Stop the test", 0) > 50, widths
    problems, elided = layoutcheck.check(view.rootObject(), "case")
    # a labeled button needs no tooltip, an icon button does, and a tooltip must add to its label
    assert problems == ["case: an icon button has no tooltip", "case: a tooltip repeats its label: 'Save it now'"] \
        and elided == 0, (problems, sorted(layoutcheck.ELIDED))


def test_wrapped_text_passes(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, f"Text {{ width: 120; wrapMode: Text.Wrap; text: '{LONG}' }}")
    assert problems == [] and elided == 0


def test_text_running_out_of_its_chip_is_caught(app, tmp_path):
    body = f"Rectangle {{ x: 10; y: 10; width: 80; height: 24; border.width: 1\n Text {{ x: 6; text: '{LONG}'; width: implicitWidth }} }}"
    view, (problems, elided) = scene(app, tmp_path, body)
    assert any("out of its box" in p for p in problems), problems


def test_text_taller_than_its_button_is_caught(app, tmp_path):
    """A control's background is not an ancestor of its text, so the control itself counts as the box."""
    body = ("AbstractButton { x: 10; y: 10; width: 200; implicitHeight: 30; height: 30\n"
            " contentItem: Column { Text { text: 'Line one'; font.pixelSize: 24 }\n Text { text: 'Line two'; font.pixelSize: 24 } } }")
    view, (problems, elided) = scene(app, tmp_path, body)
    assert any("out of its box" in p for p in problems), problems


def test_tag_wider_than_its_card_is_caught(app, tmp_path):
    body = ("Rectangle { x: 10; y: 10; width: 150; height: 60; border.width: 1\n"
            " Rectangle { x: 10; y: 10; width: tagText.implicitWidth + 16; height: 24; color: 'lightblue'\n"
            "  Text { id: tagText; x: 8; text: 'MICROSOFT-CORP-MSN-AS-BLOCK - Microsoft Corporation' } } }")
    view, (problems, elided) = scene(app, tmp_path, body)
    assert any("runs out of the box it sits in" in p for p in problems), problems


def test_text_past_the_window_is_caught(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, "Item { x: 380; width: 200; height: 20\n Text { text: 'Runs past the right edge'; width: implicitWidth } }")
    assert any("past the window" in p for p in problems), problems


def test_text_inside_a_scrolling_area_is_allowed_past_the_window(app, tmp_path):
    body = "Flickable { anchors.fill: parent; contentHeight: 900\n Text { y: 700; text: 'Further down the page' } }"
    view, (problems, elided) = scene(app, tmp_path, body)
    assert problems == []


def test_text_scrolled_inside_a_card_is_allowed(app, tmp_path):
    # The area is wide on purpose: the Windows runner's offscreen fonts draw this text about 200 px wide.
    body = ("Rectangle { width: 380; height: 100; border.width: 1\n Flickable { anchors.fill: parent; contentHeight: 400; clip: true\n"
            "  Text { y: 300; text: 'Scrolls into view' } } }")
    view, (problems, elided) = scene(app, tmp_path, body)
    assert problems == [], problems


def test_button_past_the_side_of_an_up_and_down_scrolling_area_is_caught(app, tmp_path):
    body = ("Flickable { width: 200; height: 100; contentHeight: 400; contentWidth: width; clip: true\n"
            " Row { spacing: 8; Repeater { model: 6; Rectangle { width: 50; height: 30; border.width: 1\n"
            "  Text { text: '+' } } } } }")
    view, (problems, elided) = scene(app, tmp_path, body)
    assert any("past the side of a scrolling area" in p for p in problems), problems


def test_hidden_text_is_ignored(app, tmp_path):
    view, (problems, elided) = scene(app, tmp_path, f"Text {{ visible: false; width: 50; text: '{LONG}' }}")
    assert problems == []


def test_blurry_upscaled_image_is_caught(app, tmp_path):
    img = QImage(40, 40, QImage.Format.Format_ARGB32)
    img.fill(QColor("teal"))
    path = tmp_path / "small.png"
    img.save(str(path))
    body = f"Image {{ width: 200; height: 200; source: '{QUrl.fromLocalFile(str(path)).toString()}'; fillMode: Image.PreserveAspectFit }}"
    view, (problems, elided) = scene(app, tmp_path, body)
    assert any("blurry" in p for p in problems), problems


def test_downscaled_image_passes(app, tmp_path):
    img = QImage(400, 400, QImage.Format.Format_ARGB32)
    img.fill(QColor("teal"))
    path = tmp_path / "big.png"
    img.save(str(path))
    body = f"Image {{ width: 100; height: 100; source: '{QUrl.fromLocalFile(str(path)).toString()}'; fillMode: Image.PreserveAspectFit }}"
    view, (problems, elided) = scene(app, tmp_path, body)
    assert problems == [], problems


def test_snap_zones_include_the_minimum_and_halves():
    sizes = layoutcheck.zones(2.0)
    assert (480, 400) in sizes
    assert all(w >= 480 and h >= 400 for w, h in sizes)
    assert (480, 460) in sizes        # half of 1920 x 1080 at 200%: 480 x (540 - 48 taskbar - 32 title bar)
    assert any(w == 1280 for w, _ in layoutcheck.zones(1.5))  # 1920 at 150% maximized


def test_keyboard_walk_catches_a_missing_ring_and_a_control_out_of_view(app, tmp_path):
    qml_dir = os.path.join(os.path.dirname(layoutcheck.__file__), "qml")
    parts = QUrl.fromLocalFile(os.path.join(qml_dir, "parts")).toString()
    qml = tmp_path / "scene.qml"
    qml.write_text(
        f"import QtQuick\nimport QtQuick.Controls\nimport '{parts}'\n"
        "Rectangle { width: 300; height: 200\n"
        " property var theme: QtObject { property var c: ({acc: 'blue'}) }\n"
        " Flickable { anchors.fill: parent; contentHeight: 900\n"
        "  AbstractButton { y: 10; width: 100; height: 30; focusPolicy: Qt.StrongFocus; text: 'with ring'\n"
        "   background: Rectangle { FocusRing { control: parent.parent } } }\n"
        "  AbstractButton { y: 60; width: 100; height: 30; focusPolicy: Qt.StrongFocus; text: 'no ring' }\n"
        "  AbstractButton { y: 700; width: 100; height: 30; focusPolicy: Qt.StrongFocus; text: 'far down'\n"
        "   background: Rectangle { FocusRing { control: parent.parent } } } } }\n")
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(qml)))
    assert not view.errors(), view.errors()
    view.show()
    view.requestActivate()
    layoutcheck._wait(app, 0.4)
    problems = _walk_with_view(app, view)
    assert any("'no ring' has focus but shows no focus ring" in p for p in problems), problems
    assert any("'far down' has focus but is outside the window" in p for p in problems), problems


def _walk_with_view(app, view):
    """keyboard_walk with a plain QQuickView standing in for the main window."""
    from types import SimpleNamespace

    class Win:
        def setProperty(self, *a):
            pass

        def contentItem(self):
            return view.contentItem()

        def activeFocusItem(self):
            return view.activeFocusItem()

        def requestActivate(self):
            view.requestActivate()

        def isActive(self):
            return True

    real_send = app.sendEvent

    class App:
        def sendEvent(self, _target, ev):
            return real_send(view, ev)

        def processEvents(self):
            app.processEvents()

    main = SimpleNamespace(window=Win(), resize=lambda w, h: None, height=lambda: view.height())
    return layoutcheck.keyboard_walk(App(), main, pages=("x",))


def test_a_label_that_wraps_with_room_to_spare_is_caught(app, tmp_path):
    """A tag once measured its label a fraction of a pixel too narrow, so "IPv4 only" wrapped onto two
    lines in a row with plenty of room."""
    (tmp_path / "Tag.qml").write_text(
        "import QtQuick\nRectangle { implicitWidth: 40; implicitHeight: label.contentHeight; width: implicitWidth\n"
        " Text { id: label; width: 40; wrapMode: Text.Wrap; text: 'IPv4 only and more' } }\n")
    view, (problems, elided) = scene(app, tmp_path, "Tag { }")
    assert any("wraps although its control has room" in p for p in problems), problems


def test_real_tags_and_buttons_stay_on_one_line_when_they_fit(app, tmp_path):
    qml_dir = os.path.join(os.path.dirname(layoutcheck.__file__), "qml")
    parts = QUrl.fromLocalFile(os.path.join(qml_dir, "parts")).toString()
    colors = ", ".join(f"{k}: 'grey'" for k in ("acc", "accTx", "accBg", "cy", "cyBg", "grn", "grnBg", "amb", "ambBg",
                                                 "red", "redBg", "tx", "tx2", "tx3", "card", "card2", "track", "stroke2"))
    body = (f"property var theme: QtObject {{ property real text: 1; property var c: ({{{colors}}}) }}\n"
            "Flow { width: 760; spacing: 8\n Tag { text: 'IPv4 only' }\n Tag { text: 'Nearest Cloudflare site: MNL' }\n"
            " Btn { text: 'Scan again'; glyph: 'x'; tip: 'a' }\n Btn { text: 'Edit this network'; tip: 'b' } }")
    qml = tmp_path / "scene.qml"
    qml.write_text(f"import QtQuick\nimport QtQuick.Layouts\nimport '{parts}'\n"
                   f"Rectangle {{ width: 800; height: 200; color: 'white'\n{body}\n}}\n")
    view = QQuickView()
    view.setSource(QUrl.fromLocalFile(str(qml)))
    assert not view.errors(), view.errors()
    view.show()
    layoutcheck._wait(app, 0.4)
    lines = {str(i.property("text")): int(i.property("lineCount")) for i in layoutcheck.walk(view.rootObject())
             if i.inherits("QQuickText") and str(i.property("text"))}
    assert all(n == 1 for n in lines.values()), lines
    problems, elided = layoutcheck.check(view.rootObject(), "case")
    assert problems == [] and elided == 0, problems
