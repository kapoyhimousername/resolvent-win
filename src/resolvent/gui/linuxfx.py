"""What the window follows and shows on a Linux desktop: animations, text size and contrast of GNOME or KDE,
progress on the icon in the dock, a notification at the end of a test, and the pages of the desktop's settings.

The counterpart of winfx.py. desktop.py picks between the two. A missing tool only turns its part off. The
light and dark mode needs nothing here, because Qt reads it from the desktop and reports a change.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
from collections.abc import Callable

from resolvent import identity

DESKTOP_FILE = identity.DESKTOP_ID   # packaging/linux/, also the app id that Wayland gives the window
_GNOME = "org.gnome.desktop.interface"


def _ask(*command: str) -> str:
    if not shutil.which(command[0]):
        return ""
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=2, stdin=subprocess.DEVNULL).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def animations_on() -> bool:
    """GNOME: Settings, Accessibility, Seeing, Animation effects. KDE: the speed of animations, where 0 is none."""
    if _ask("gsettings", "get", _GNOME, "enable-animations") == "false":
        return False
    return _ask("kreadconfig6", "--group", "KDE", "--key", "AnimationDurationFactor") not in ("0", "0.0")


def text_scale() -> float:
    """GNOME: Settings, Accessibility, Seeing, Large text, and the factor of GNOME Tweaks."""
    text = _ask("gsettings", "get", _GNOME, "text-scaling-factor")
    return min(2.25, max(1.0, float(text))) if re.fullmatch(r"\d+(\.\d+)?", text) else 1.0


def glass_on() -> bool:
    """Off with high contrast (GNOME: Settings, Accessibility, Seeing). Cards then get solid colors."""
    return _ask("gsettings", "get", "org.gnome.desktop.a11y.interface", "high-contrast") != "true"


def power_saver_on() -> bool:
    return _ask("powerprofilesctl", "get") == "power-saver"


def progress(value: float | None) -> bool:
    """The bar on the icon in the dock, for docks that know the signal of Unity (Dash to Dock, KDE, Ubuntu).
    None removes it."""
    try:
        from PySide6.QtDBus import QDBusConnection, QDBusMessage

        m = QDBusMessage.createSignal("/com/vinceretutal/resolvent", "com.canonical.Unity.LauncherEntry", "Update")
        m.setArguments([f"application://{DESKTOP_FILE}.desktop",
                        {"progress": float(value or 0.0), "progress-visible": value is not None}])
        return bool(QDBusConnection.sessionBus().send(m))
    except (ImportError, TypeError, RuntimeError):
        return False


def notify(title: str, text: str) -> bool:
    if not shutil.which("notify-send"):
        return False
    try:
        subprocess.Popen(["notify-send", "--app-name=Resolvent", "--icon=" + DESKTOP_FILE,
                          "--hint=string:desktop-entry:" + DESKTOP_FILE, title, text],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def watch(on_change: Callable[[], None]) -> bool:
    """Call on_change() from a background thread when a setting of the GNOME interface changes."""
    if not shutil.which("gsettings"):
        return False
    try:
        p = subprocess.Popen(["gsettings", "monitor", _GNOME], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, text=True)
    except OSError:
        return False

    def loop() -> None:
        assert p.stdout is not None
        for line in p.stdout:
            if "enable-animations" in line or "text-scaling-factor" in line:
                on_change()

    import atexit

    atexit.register(p.kill)
    threading.Thread(target=loop, name="desktop settings", daemon=True).start()
    return True


# The first command that exists is started. GNOME first on GNOME, KDE first on KDE.
_GNOME_PAGES = {"wifi": ["wifi"], "ethernet": ["network"], "adapters": ["network"], "network": ["network"],
                "vpn": ["network"], "proxy": ["network"], "power": ["power"], "apps": ["applications"],
                "colors": ["background"]}
_KDE_PAGES = {"wifi": "kcm_networkmanagement", "ethernet": "kcm_networkmanagement", "adapters": "kcm_networkmanagement",
              "network": "kcm_networkmanagement", "vpn": "kcm_networkmanagement", "proxy": "kcm_proxy",
              "power": "kcm_powerdevilprofilesconfig", "colors": "kcm_colors"}


def settings_commands(page: str, kde: bool) -> list[list[str]]:
    gnome = [["gnome-control-center", *_GNOME_PAGES[page]]] if page in _GNOME_PAGES else []
    plasma = [["systemsettings", _KDE_PAGES[page]]] if page in _KDE_PAGES else []
    if page == "update":
        gnome, plasma = [["gnome-software", "--mode=updates"]], [["plasma-discover", "--mode", "update"]]
    elif page == "tasks":
        gnome = [["gnome-system-monitor"], ["resources"], ["flatpak", "run", "net.nokyan.Resources"]]
        plasma = [["plasma-systemmonitor"], ["ksysguard"]]
    return plasma + gnome if kde else gnome + plasma


def open_page(page: str) -> bool:
    kde = "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
    for cmd in settings_commands(page, kde):
        if shutil.which(cmd[0]):
            try:
                subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
                return True
            except OSError:
                continue
    return False
