"""The Mica material, painted by Resolvent itself from the desktop wallpaper.

Windows' own Mica backdrop (DWMWA_SYSTEMBACKDROP_TYPE) needs a see-through window, and with Qt Quick that
left a stale box of the backdrop at the old window size after maximizing, and showed plain white instead
of the wallpaper tint on some systems. So the window stays opaque, and this module builds what Mica is
made of: the wallpaper as it lies on the screens, heavily blurred. QML lays it under the window at the
window's place on the desktop and puts the theme's tint over it, so it changes as the window moves, as
Microsoft describes Mica. The tint is strong enough that only the wallpaper's colors come through.

The blurred picture is built once per wallpaper or screen change, in a background thread, with Qt's own
image scaling (shrunk to about 1/96 of the screen and enlarged again in steps), and saved as a small PNG
in the settings folder.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter

from resolvent import winshell

SHRINK = 24        # the wallpaper is placed at 1/24 of its size on screen (enough to place it precisely)
BLUR = 4           # then shrunk 4 times more (1/96), which blurs it as heavily as Mica
STEPS = 5          # then enlarged twice per step, five times (32x, to 1/3 of the screen), for smooth gradients


def virtual_rect(screens: list[tuple[QRect, float]]) -> QRect:
    rect = QRect()
    for geo, _ in screens:
        rect = rect.united(geo)
    return rect


def _place(img: QImage, target: QRect, style: int, tile: bool, scale: float) -> list[tuple[QRect, QImage]]:
    """Where the wallpaper lands in `target` (screen pixels shrunk by `scale`) for a WallpaperStyle:
    10 Fill, 6 Fit, 2 Stretch, 0 Center or Tile, 22 Span (handled by the caller)."""
    if img.isNull() or target.isEmpty():
        return []
    iw, ih = img.width(), img.height()
    if style == 2:                                  # Stretch
        return [(target, img)]
    if style == 0:                                  # Center, or Tile with TileWallpaper=1
        w, h = max(1, round(iw * scale)), max(1, round(ih * scale))
        small = img.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        if tile:
            out = []
            for y in range(target.top(), target.bottom() + 1, h):
                for x in range(target.left(), target.right() + 1, w):
                    out.append((QRect(x, y, w, h), small))
            return out
        return [(QRect(target.center() - QPoint(w // 2, h // 2), QSize(w, h)), small)]
    mode = Qt.AspectRatioMode.KeepAspectRatio if style == 6 else Qt.AspectRatioMode.KeepAspectRatioByExpanding
    size = QSize(iw, ih).scaled(target.size(), mode)
    return [(QRect(target.center() - QPoint(size.width() // 2, size.height() // 2), size), img)]


def build(path: str, style: int, tile: bool, background: QColor,
          screens: list[tuple[QRect, float]]) -> tuple[QImage, QRect]:
    """The blurred wallpaper over the whole desktop (all screens), and the desktop rectangle it covers in
    the window's coordinates (Qt's logical pixels). Without a wallpaper picture it is the background color."""
    desk = virtual_rect(screens)
    small = QSize(max(1, desk.width() // SHRINK), max(1, desk.height() // SHRINK))
    canvas = QImage(small, QImage.Format.Format_RGB32)
    canvas.fill(background)
    img = QImage(path) if path else QImage()
    if not img.isNull():
        p = QPainter(canvas)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        def shrink(r: QRect) -> QRect:
            return QRect((r.x() - desk.x()) // SHRINK, (r.y() - desk.y()) // SHRINK,
                         max(1, r.width() // SHRINK), max(1, r.height() // SHRINK))

        if style == 22:                                         # Span: one picture over every screen
            parts = _place(img, shrink(desk), 10, False, 1.0 / SHRINK)
        else:
            parts = []
            for geo, dpr in screens:
                # The picture's pixels are the screen's physical pixels, so Center and Tile draw it at
                # 1/dpr of its size in logical pixels.
                parts += _place(img, shrink(geo), style, tile, 1.0 / (SHRINK * max(dpr, 1.0)))
        for rect, picture in parts:
            p.drawImage(rect, picture)
        p.end()
    out = canvas.scaled(max(1, canvas.width() // BLUR), max(1, canvas.height() // BLUR),
                        Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    for _ in range(STEPS):
        out = out.scaled(out.width() * 2, out.height() * 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    return out, desk


def average(img: QImage, desk: QRect, area: QRect) -> QColor | None:
    """The mean color of the blurred wallpaper under `area` (logical pixels), from a few samples."""
    if img.isNull() or area.isEmpty() or desk.isEmpty():
        return None
    sx, sy = img.width() / desk.width(), img.height() / desk.height()
    r = g = b = n = 0
    for i in range(8):
        for j in range(2):
            x = int((area.x() - desk.x() + (i + 0.5) * area.width() / 8) * sx)
            y = int((area.y() - desk.y() + (j + 0.5) * area.height() / 2) * sy)
            if 0 <= x < img.width() and 0 <= y < img.height():
                c = img.pixelColor(x, y)
                r, g, b, n = r + c.red(), g + c.green(), b + c.blue(), n + 1
    return QColor(r // n, g // n, b // n) if n else None


class Backdrop(QObject):
    """For QML: `source` (a file URL, empty until built), and `desk` (x, y, width, height of the desktop in
    window coordinates). Rebuilt by refresh() when the wallpaper, its style, or the screens change."""

    changed = Signal()
    _built = Signal(object, object)

    def __init__(self, folder: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._folder = folder
        self._source = ""
        self._desk = QRect()
        self.image = QImage()
        self._version = 0
        self._lock = threading.Lock()
        self._built.connect(self._finish)

    def refresh(self) -> None:
        from resolvent.gui import winfx

        # Wayland tells no app where its window lies on the desktop, so on Linux there is no wallpaper under
        # the window. The glass then shows the window's own light (parts/LightField.qml).
        if not winshell.IS_WINDOWS:
            return
        wp = winfx.wallpaper()
        screens = [(sc.geometry(), sc.devicePixelRatio()) for sc in QGuiApplication.screens()]
        if not screens:
            return

        def work() -> None:
            with self._lock:
                try:
                    img, desk = build(wp["path"], wp["style"], wp["tile"], QColor(*wp["color"]), screens)
                except Exception:  # noqa: BLE001 - without the picture the window keeps its plain background
                    return
                self._built.emit(img, desk)

        threading.Thread(target=work, name="backdrop", daemon=True).start()

    def _finish(self, img: Any, desk: Any) -> None:
        self._version += 1
        self._folder.mkdir(parents=True, exist_ok=True)
        path = self._folder / f"backdrop-{self._version % 2}.png"   # two names, so the next one never overwrites the one in use
        if not img.save(str(path)):
            return
        self.image, self._desk = img, desk
        self._source = path.as_uri()
        self.changed.emit()

    def _get_source(self) -> str:
        return self._source

    def _get_desk(self) -> dict[str, int]:
        return {"x": self._desk.x(), "y": self._desk.y(), "width": self._desk.width(), "height": self._desk.height()}

    source = Property(str, _get_source, notify=changed)
    desk = Property("QVariantMap", _get_desk, notify=changed)  # type: ignore[arg-type]
