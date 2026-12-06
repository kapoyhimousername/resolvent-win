"""Creates the application and the main window.

Stage 0 shows a placeholder window. It already applies the fixed taskbar ID before any window
exists, loads the icon from compiled resources, and sets the minimum window size, because the
self-test and the Windows mock build check all three.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

from resolvent import identity, winshell

MIN_WIDTH = 640
MIN_HEIGHT = 560
ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 256, 512)


def app_icon():  # -> QIcon
    from PySide6.QtGui import QIcon

    import resolvent.gui.resources_rc  # noqa: F401  (registers the ":/" resources)

    icon = QIcon()
    for size in ICON_SIZES:
        icon.addFile(f":/icons/resolvent-{size}.png")
    return icon


def create_application(argv: Sequence[str] | None = None):  # -> QApplication
    # The taskbar ID must be set before the first window is created.
    winshell.set_app_user_model_id(identity.AUMID)
    from PySide6.QtWidgets import QApplication

    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(
        list(argv if argv is not None else sys.argv))
    app.setApplicationName(identity.APP_NAME)
    app.setApplicationDisplayName(identity.APP_NAME)
    app.setApplicationVersion(identity.VERSION)
    app.setOrganizationName(identity.PUBLISHER)
    app.setWindowIcon(app_icon())
    return app


def create_main_window():  # -> QMainWindow
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QLabel, QMainWindow

    window = QMainWindow()
    window.setWindowTitle(identity.APP_NAME)
    window.setWindowIcon(app_icon())
    window.setMinimumSize(MIN_WIDTH, MIN_HEIGHT)
    window.resize(1280, 860)
    label = QLabel(f"{identity.APP_NAME} {identity.VERSION}\nThis is the Stage 0 build.")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    window.setCentralWidget(label)
    return window


def run_gui(argv: Sequence[str] | None = None) -> int:
    app = create_application(argv)
    window = create_main_window()
    window.show()
    return int(app.exec())
