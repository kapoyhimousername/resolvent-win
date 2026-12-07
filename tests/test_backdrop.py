"""The Mica picture Resolvent builds from the wallpaper (gui/backdrop.py): where the wallpaper lands for each
Windows placement, that its colors come through blurred, and what the title bar samples."""
from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QRect  # noqa: E402
from PySide6.QtGui import QColor, QGuiApplication, QImage  # noqa: E402

from resolvent.gui import backdrop  # noqa: E402

RED, BLUE, GRAY = QColor(220, 40, 60), QColor(20, 90, 200), QColor(30, 30, 30)


@pytest.fixture(scope="module")
def app():
    return QGuiApplication.instance() or QGuiApplication([])


def halves(tmp_path, w=1920, h=1080):
    """A wallpaper red on the left half and blue on the right."""
    img = QImage(w, h, QImage.Format.Format_RGB32)
    img.fill(BLUE)
    for y in range(h):
        for x in range(w // 2):
            img.setPixelColor(x, y, RED)
    path = tmp_path / "wall.png"
    img.save(str(path))
    return str(path)


def near(c: QColor, target: QColor, tol: int = 40) -> bool:
    return abs(c.red() - target.red()) + abs(c.green() - target.green()) + abs(c.blue() - target.blue()) <= tol


def at(img: QImage, desk: QRect, x: int, y: int) -> QColor:
    return img.pixelColor(int((x - desk.x()) * img.width() / desk.width()), int((y - desk.y()) * img.height() / desk.height()))


def test_fill_on_one_screen_keeps_the_wallpapers_colors_where_they_are(app, tmp_path):
    img, desk = backdrop.build(halves(tmp_path), 10, False, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    assert desk == QRect(0, 0, 1920, 1080)
    assert near(at(img, desk, 200, 500), RED) and near(at(img, desk, 1700, 500), BLUE)
    # blurred: the middle is a mix, not a hard edge
    mid = at(img, desk, 960, 500)
    assert not near(mid, RED, 60) and not near(mid, BLUE, 60)


def test_fit_leaves_the_background_color_around_a_picture_of_another_shape(app, tmp_path):
    tall = halves(tmp_path, 500, 1000)
    img, desk = backdrop.build(tall, 6, False, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    assert near(at(img, desk, 60, 540), GRAY) and near(at(img, desk, 1860, 540), GRAY)
    assert not near(at(img, desk, 960, 540), GRAY, 30)


def test_two_screens_get_one_picture_each_and_span_shares_one(app, tmp_path):
    screens = [(QRect(0, 0, 1920, 1080), 1.0), (QRect(1920, 0, 1920, 1080), 1.0)]
    img, desk = backdrop.build(halves(tmp_path), 10, False, GRAY, screens)
    assert desk == QRect(0, 0, 3840, 1080)
    assert near(at(img, desk, 200, 500), RED) and near(at(img, desk, 2120, 500), RED)   # red on the left of each
    img, desk = backdrop.build(halves(tmp_path), 22, False, GRAY, screens)
    assert near(at(img, desk, 200, 500), RED) and near(at(img, desk, 3600, 500), BLUE)  # one picture across both
    assert near(at(img, desk, 1700, 500), RED)


def test_center_and_tile_draw_the_picture_at_its_own_size(app, tmp_path):
    small = halves(tmp_path, 480, 270)
    img, desk = backdrop.build(small, 0, False, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    assert near(at(img, desk, 100, 100), GRAY) and not near(at(img, desk, 960, 540), GRAY, 30)
    img, desk = backdrop.build(small, 0, True, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    assert not near(at(img, desk, 100, 100), GRAY, 30)


def test_no_picture_gives_the_background_color_and_average_samples_an_area(app, tmp_path):
    img, desk = backdrop.build("", 10, False, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    assert near(at(img, desk, 500, 500), GRAY, 6)
    img, desk = backdrop.build(halves(tmp_path), 10, False, GRAY, [(QRect(0, 0, 1920, 1080), 1.0)])
    left = backdrop.average(img, desk, QRect(100, 100, 600, 32))
    assert left is not None and near(left, RED, 60)
    assert backdrop.average(img, desk, QRect()) is None
