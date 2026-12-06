"""Where Resolvent keeps its files.

Settings:  %APPDATA%\\Resolvent
Reports:   the user's Documents folder (wherever Windows puts it, OneDrive included) \\Resolvent
Defaults:  shipped inside the app (resolvent/defaults)

Setting RESOLVENT_HOME puts both settings and reports under that folder. Tests use it.
"""

from __future__ import annotations

import ctypes
import os
import sys
import uuid
from pathlib import Path

FOLDERID_DOCUMENTS = "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}"


def _known_folder(folder_id: str) -> Path | None:
    if sys.platform != "win32":
        return None
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                    ("Data4", ctypes.c_ubyte * 8)]

    u = uuid.UUID(folder_id)
    guid = GUID(u.time_low, u.time_mid, u.time_hi_version, (ctypes.c_ubyte * 8)(*u.bytes[8:]))
    out = ctypes.c_wchar_p()
    func = ctypes.windll.shell32.SHGetKnownFolderPath
    func.argtypes = [ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_wchar_p)]
    func.restype = ctypes.c_long
    if func(ctypes.byref(guid), 0, None, ctypes.byref(out)) != 0 or not out.value:
        return None
    path = Path(out.value)
    ctypes.windll.ole32.CoTaskMemFree(out)
    return path


def _home_override() -> Path | None:
    value = os.environ.get("RESOLVENT_HOME")
    return Path(value) if value else None


def settings_dir() -> Path:
    override = _home_override()
    if override:
        return override / "settings"
    appdata = os.environ.get("APPDATA")
    if sys.platform == "win32" and appdata:
        return Path(appdata) / "Resolvent"
    return Path.home() / ".config" / "resolvent-win"


def reports_dir() -> Path:
    override = _home_override()
    if override:
        return override / "reports"
    documents = _known_folder(FOLDERID_DOCUMENTS) or (Path.home() / "Documents")
    return documents / "Resolvent"


def defaults_dir() -> Path:
    return Path(__file__).resolve().parent / "defaults"
