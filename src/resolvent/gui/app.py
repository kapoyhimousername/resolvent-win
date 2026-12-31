"""Creates the application and the main window.

The window is written in QML (resolvent/gui/qml). Python provides three objects to it: `backend` (the engine
link and helpers), `theme` (colors that follow the system), and the compiled resources (icons and the banner).
The taskbar ID is set before any window exists, so the taskbar shows Resolvent's own icon.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from resolvent import identity, winshell

MIN_WIDTH = 480    # the narrowest Snap Layout zone at 200% scaling on a 1920 x 1080 screen (half of 960)
MIN_HEIGHT = 400   # quarter zones and short screens; every page scrolls below this
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 256, 512)
QML_DIR = Path(__file__).resolve().parent / "qml"
FONT_DIR = Path(__file__).resolve().parent / "fonts"


def app_icon():  # -> QIcon
    from PySide6.QtGui import QIcon

    import resolvent.gui.resources_rc  # noqa: F401  (registers the ":/" resources)

    icon = QIcon()
    for size in ICON_SIZES:
        icon.addFile(f":/icons/resolvent-{size}.png")
    return icon


def load_fonts(app: Any) -> list[str]:
    """Register the app's own fonts and use them for all text. Returns the families found."""
    from PySide6.QtGui import QFont, QFontDatabase

    from resolvent.gui import theme

    found: set[str] = set()
    for f in sorted(FONT_DIR.glob("*.ttf")):
        found.update(QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(f))))
    if theme.SANS in found:
        font = QFont(app.font())
        # The system's own fonts follow for letters these have not (Japanese and Chinese network names).
        font.setFamilies([theme.SANS, *QFont(app.font()).families()])
        app.setFont(font)
    return sorted(found)


def create_application(argv: Sequence[str] | None = None):  # -> QApplication
    # The taskbar ID must be set before the first window is created.
    winshell.set_app_user_model_id(identity.AUMID)
    from PySide6.QtWidgets import QApplication

    from resolvent.gui import linuxfx

    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(
        list(argv if argv is not None else sys.argv))
    app.setApplicationName(identity.APP_NAME)
    app.setApplicationDisplayName(identity.APP_NAME)
    app.setApplicationVersion(identity.VERSION)
    app.setOrganizationName(identity.PUBLISHER)
    # On Wayland the dock finds the icon through the .desktop file with this name (packaging/resolvent.desktop).
    app.setDesktopFileName(linuxfx.DESKTOP_FILE)
    app.setWindowIcon(app_icon())
    load_fonts(app)
    _set_style()
    return app


def _keeper_class():
    from PySide6.QtCore import QObject, Slot

    from resolvent.gui import desktop

    class GeometryKeeper(QObject):
        """Window services for Main.qml: saves the size and place when the window is closed with the title
        bar's X, and shows test progress on the taskbar button."""
        target: Any = None
        progress = desktop.Progress()

        @Slot()
        def save(self) -> None:
            if self.target is not None:
                self.target.save_geometry()

        @Slot(result=bool)
        def flash(self) -> bool:
            """Flash the taskbar button when a test ends while the window is in the background."""
            if self.target is None or self.target.window.isActive():
                return False
            return desktop.attention(self.target.window)

        @Slot(float, str, result=bool)
        def taskbar(self, value: float, state: str) -> bool:  # noqa: D401
            if self.target is None:
                return False
            return self.progress.set(self.target.window, value if value >= 0 else None, state)

    return GeometryKeeper


def _relay_class():
    from PySide6.QtCore import QObject, Signal

    class SettingRelay(QObject):
        changed = Signal(str)

    return SettingRelay


def GeometryKeeper(parent):  # noqa: N802 - built lazily so importing this module needs no Qt
    return _keeper_class()(parent)


class MainWindow:
    """Holds the QML engine, the window, and the objects QML uses, so none of them is garbage collected."""

    def __init__(self, start_engine: bool = True) -> None:
        from PySide6.QtCore import QTimer, QUrl
        from PySide6.QtQml import QQmlApplicationEngine

        from resolvent import paths
        from resolvent.gui import bridge, desktop, winfx
        from resolvent.gui.backdrop import Backdrop
        from resolvent.gui.theme import Theme

        ui = bridge.load_ui()
        self.theme = Theme(ui.get("theme", "auto"))
        from resolvent.gui.motion import Motion

        self.motion = Motion(choice=str(ui.get("motion", "system")))
        self.backend = bridge.Backend()
        self.engine = QQmlApplicationEngine()
        self.errors: list[str] = []
        self.engine.warnings.connect(lambda ws: self.errors.extend(w.toString() for w in ws))
        # The engine owns the theme and the bridge, so they live until the window's items are gone (otherwise
        # Python may free them first at exit and every binding to theme.c fails while the window closes).
        self.theme.setParent(self.engine)
        self.motion.setParent(self.engine)
        self.backend.setParent(self.engine)
        ctx = self.engine.rootContext()
        ctx.setContextProperty("backend", self.backend)
        ctx.setContextProperty("theme", self.theme)
        ctx.setContextProperty("motion", self.motion)
        self.backdrop = Backdrop(paths.settings_dir() / "cache", self.engine)
        ctx.setContextProperty("backdrop", self.backdrop)
        self._keeper = GeometryKeeper(self.engine)
        ctx.setContextProperty("keeper", self._keeper)
        self.engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
        roots = self.engine.rootObjects()
        if not roots:
            raise RuntimeError("the window could not be built: " + "; ".join(self.errors[:5]))
        window: Any = roots[0]
        self.window = window
        self.window.setIcon(app_icon())
        self._restore_geometry(ui)
        # Closing with the title bar's X: Main.qml calls keeper.save() while the window is still on screen.
        self._keeper.target = self
        theme: Any = self.theme
        self.theme.set_mica(desktop.apply(self.window, bool(theme.dark)))
        self.motion.set_low_power(desktop.low_power())
        # the taskbar button's icon and name come from the window itself, not from the Start menu shortcut
        # (blank icon when started from the installer's last page, before Windows has read the new shortcut)
        self.identity_ok: bool | None = None       # checked by the UI test on the installed app
        if getattr(sys, "frozen", False):
            try:
                self.identity_ok = winshell.set_window_identity(int(self.window.winId()), identity.AUMID,
                                                                sys.executable, identity.APP_NAME)
            except OSError:
                self.identity_ok = False
            for wait_ms in (1500, 5000, 15000):
                QTimer.singleShot(wait_ms, self._refresh_icon)
        self.theme.changed.connect(lambda: winfx.set_dark_title_bar(self.window, bool(theme.dark)))
        self._watch_backdrop()
        # Follow changes to the text size, transparency effects, and the wallpaper made in Settings while the
        # window is open. The system wakes a background thread, and the signal carries the change to the
        # window's thread.
        self._settings_relay = _relay_class()(self.engine)
        self._settings_relay.changed.connect(self._system_setting_changed)
        desktop.watch(self._settings_relay.changed.emit)
        if start_engine:
            self.backend.start()

    def _restore_geometry(self, ui: dict) -> None:
        """Open at the size and place of last time, if that place is still on a connected screen (a laptop
        unplugged from its monitor must not open the window off screen). Maximized stays maximized."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QGuiApplication

        w = max(MIN_WIDTH, int(ui.get("width", 1280)))
        h = max(MIN_HEIGHT, int(ui.get("height", 860)))
        self.window.resize(w, h)
        x, y = ui.get("x"), ui.get("y")
        if isinstance(x, int) and isinstance(y, int):
            title_bar = QRect(x + 40, y, max(1, w - 80), 32)   # enough of the title bar to grab the window
            if any(sc.availableGeometry().intersects(title_bar) for sc in QGuiApplication.screens()):
                self.window.setPosition(x, y)
        self.maximized = bool(ui.get("maximized", False))

    def _system_setting_changed(self, what: str) -> None:
        from resolvent.gui import desktop

        theme: Any = self.theme
        if what == "text":
            self.theme.reload_text()
        elif what == "motion":
            self.motion.refresh()
        elif what == "picture":
            self.backdrop.refresh()
            self.motion.refresh()   # "Animation effects" is kept with the desktop settings (UserPreferencesMask)
        else:
            self.theme.set_mica(desktop.apply(self.window, bool(theme.dark)))
            self.motion.set_low_power(desktop.low_power())

    def _watch_backdrop(self) -> None:
        """Build the Mica picture, rebuild it when screens change, and keep the title bar's color in step
        with the tint below it as the window moves (Battery Saver is checked again each time the window
        becomes active)."""
        from PySide6.QtCore import QTimer
        from PySide6.QtGui import QGuiApplication

        from resolvent.gui import desktop

        app = QGuiApplication.instance()
        for sig in (app.screenAdded, app.screenRemoved):  # type: ignore[union-attr]
            sig.connect(lambda *_: self.backdrop.refresh())
        for sc in QGuiApplication.screens():
            sc.geometryChanged.connect(lambda *_: self.backdrop.refresh())
        self._caption_timer = QTimer(self.engine)
        self._caption_timer.setSingleShot(True)
        self._caption_timer.setInterval(80)
        self._caption_timer.timeout.connect(self._update_caption)
        w = self.window
        for sig in (w.xChanged, w.yChanged, w.widthChanged, self.theme.changed, self.backdrop.changed):
            sig.connect(lambda *_: self._caption_timer.start())

        def activated() -> None:
            if w.isActive():
                theme: Any = self.theme
                self.theme.set_mica(desktop.apply(w, bool(theme.dark)))
            self._caption_timer.start()

        w.activeChanged.connect(activated)
        self.backdrop.refresh()

    def _update_caption(self) -> None:
        """The title bar gets the color the Mica tint has right below it, so the two read as one surface.
        With Mica off, inactive, or not built yet, the title bar goes back to Windows' color."""
        from PySide6.QtCore import QRect
        from PySide6.QtGui import QColor

        from resolvent.gui import backdrop, winfx

        theme: Any = self.theme
        w = self.window
        if not (theme.mica and w.isActive() and self.backdrop.source):
            winfx.set_caption_color(w, None)
            return
        under = backdrop.average(self.backdrop.image, self.backdrop._desk, QRect(w.x(), w.y() - 32, w.width(), 32))
        if under is None:
            winfx.set_caption_color(w, None)
            return
        tint, a = QColor(theme.c.value("canvas")), float(theme.micaOverlay)
        mix = [round(t * a + u * (1 - a)) for t, u in ((tint.red(), under.red()), (tint.green(), under.green()),
                                                        (tint.blue(), under.blue()))]
        winfx.set_caption_color(w, (mix[0], mix[1], mix[2]))

    # The self-test and the tests talk to the window through these.
    def show(self) -> None:
        if getattr(self, "maximized", False):
            self.window.showMaximized()
        else:
            self.window.show()

    def _refresh_icon(self) -> None:
        """The taskbar can hold a blank icon after a start from the installer (winshell.refresh_window_icon)."""
        try:
            winshell.refresh_window_icon(int(self.window.winId()))
        except (OSError, RuntimeError):     # RuntimeError: the window was closed in the meantime
            pass

    def save_geometry(self) -> None:
        """Remember the size and place for next time. When maximized (or snapped by Windows), the normal
        size is kept as it was, so un-maximizing next time gives back the earlier size."""
        from PySide6.QtGui import QWindow

        from resolvent.gui import bridge

        vis = self.window.visibility()
        if vis == QWindow.Visibility.Hidden:
            return
        if vis == QWindow.Visibility.Maximized:
            bridge.save_ui({"maximized": True})
        else:
            bridge.save_ui({"width": self.window.width(), "height": self.window.height(),
                            "x": self.window.x(), "y": self.window.y(), "maximized": False})

    def close(self) -> None:
        self.save_geometry()
        self.window.close()
        self.backend.stop()
        self.backend.stop()

    def windowTitle(self) -> str:  # noqa: N802
        return str(self.window.title())

    def windowIcon(self):  # noqa: N802
        return self.window.icon()

    def minimumWidth(self) -> int:  # noqa: N802
        return int(self.window.minimumWidth())

    def minimumHeight(self) -> int:  # noqa: N802
        return int(self.window.minimumHeight())

    def resize(self, w: int, h: int) -> None:
        self.window.resize(w, h)

    def width(self) -> int:
        return int(self.window.width())

    def height(self) -> int:
        return int(self.window.height())


def create_main_window(start_engine: bool = False) -> MainWindow:
    return MainWindow(start_engine=start_engine)


def _set_style() -> None:
    """One fixed style on every PC. The default of Windows (Fluent) follows its light or dark setting by
    itself, so it would ignore the theme chosen in Settings. Every control here is drawn by the app's own
    parts, and the few built-in ones (tooltips, scroll bars) take their colors from the theme."""
    from PySide6.QtQuickControls2 import QQuickStyle

    # ResolventStyle (qml/ResolventStyle) is the Basic style with a rounded, animated tooltip. Every QML
    # engine finds it through QML_IMPORT_PATH, the layout check's own scenes included.
    paths = [p for p in os.environ.get("QML_IMPORT_PATH", "").split(os.pathsep) if p]
    if str(QML_DIR) not in paths:
        os.environ["QML_IMPORT_PATH"] = os.pathsep.join([str(QML_DIR), *paths])
    if QQuickStyle.name() != "ResolventStyle":
        QQuickStyle.setStyle("ResolventStyle")


def run_gui(argv: Sequence[str] | None = None) -> int:
    app = create_application(argv)
    window = MainWindow(start_engine=True)
    window.show()
    app.aboutToQuit.connect(window.close)
    return int(app.exec())
