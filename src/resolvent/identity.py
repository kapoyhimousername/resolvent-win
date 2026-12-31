"""Fixed identity values for Resolvent.

Every place that shows the app's name, version, publisher, or taskbar ID reads it from here,
so the exe's version resource, the installer, the window, and the About page always agree.
The taskbar ID and the installer AppId must never change between versions.
"""

from __future__ import annotations

import importlib
import sys

SYSTEM = "Windows" if sys.platform == "win32" else "Linux" if sys.platform.startswith("linux") else "This PC"

APP_NAME = "Resolvent"
VERSION = "3.0.0"
VERSION_TUPLE = (3, 0, 0, 0)
PUBLISHER = "Vince Retutal"
AUTHOR_FULL_NAME = "Vince Andrei B. Retutal"
COPYRIGHT = "© 2026 Vince Retutal"
FILE_DESCRIPTION = "Resolvent"

# Windows taskbar grouping ID (AppUserModelID). Fixed for every version.
AUMID = "VinceRetutal.Resolvent"

# Linux: the name of the .desktop file and of its icon, and the app id that the window gives the desktop. The dock finds
# the icon with it. It differs from the "resolvent" of version 1.2.0, whose menu entry may still be installed.
DESKTOP_ID = "io.github.kapoyhimousername.Resolvent"

# Inno Setup AppId. Fixed for every version so upgrades replace the old install.
INSTALLER_APP_ID = "{a6ce12dd-0642-445b-adda-65ae1f1db031}"

CONTACT_EMAIL = "varetutalisawesome@gmail.com"
CONTACT_FACEBOOK = "https://facebook.com/24.16.2vretutal5.7.4"
CONTACT_DISCORD = "_vret"
REPOSITORY_URL = "https://github.com/kapoyhimousername/resolvent-win"


def version_string() -> str:
    """Return the version shown to users, for example "3.0.0"."""
    return VERSION


def build() -> tuple[str, str]:
    """The commit this app was built from and its date, for example ("8d8ba06", "2026-12-31"). A test build and the
    release can have the same version number, and this tells them apart. Both are empty when the source runs without
    tools/build_resources.py."""
    try:
        info = importlib.import_module("resolvent.build_info")
        return str(info.COMMIT), str(info.DATE)
    except (ImportError, AttributeError):
        return "", ""
