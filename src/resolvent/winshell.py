"""Small Windows shell helpers called through ctypes.

Every function is safe to call on any platform. Off Windows, each one does nothing and
returns a neutral value, so tests can run on Linux.
"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes

IS_WINDOWS = sys.platform == "win32"


def set_app_user_model_id(aumid: str) -> bool:
    """Set the taskbar ID for this process. Call before any window exists.

    Returns True when Windows accepted the ID.
    """
    if not IS_WINDOWS:
        return False
    shell32 = ctypes.windll.shell32
    func = shell32.SetCurrentProcessExplicitAppUserModelID
    func.argtypes = [wintypes.LPCWSTR]
    func.restype = ctypes.c_long  # HRESULT
    return func(aumid) == 0


def get_app_user_model_id() -> str | None:
    """Return the taskbar ID set for this process, or None."""
    if not IS_WINDOWS:
        return None
    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32
    func = shell32.GetCurrentProcessExplicitAppUserModelID
    func.argtypes = [ctypes.POINTER(wintypes.LPWSTR)]
    func.restype = ctypes.c_long
    out = wintypes.LPWSTR()
    if func(ctypes.byref(out)) != 0 or not out.value:
        return None
    value = out.value
    ole32.CoTaskMemFree(out)
    return value


def file_version_info(path: str) -> dict[str, str]:
    """Read the string fields of an exe's version resource (CompanyName, FileDescription, ...).

    Returns an empty dict off Windows or when the file has no version resource.
    """
    if not IS_WINDOWS:
        return {}
    version = ctypes.windll.version
    get_size = version.GetFileVersionInfoSizeW
    get_size.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(wintypes.DWORD)]
    get_size.restype = wintypes.DWORD
    get_info = version.GetFileVersionInfoW
    get_info.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    get_info.restype = wintypes.BOOL
    query = version.VerQueryValueW
    query.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.POINTER(ctypes.c_void_p),
                      ctypes.POINTER(wintypes.UINT)]
    query.restype = wintypes.BOOL

    handle = wintypes.DWORD(0)
    size = get_size(path, ctypes.byref(handle))
    if size == 0:
        return {}
    buffer = ctypes.create_string_buffer(size)
    if not get_info(path, 0, size, buffer):
        return {}

    pointer = ctypes.c_void_p()
    length = wintypes.UINT()
    if not query(buffer, "\\VarFileInfo\\Translation", ctypes.byref(pointer), ctypes.byref(length)) \
            or length.value < 4:
        return {}
    words = ctypes.cast(pointer, ctypes.POINTER(wintypes.WORD))
    lang, codepage = words[0], words[1]
    prefix = f"\\StringFileInfo\\{lang:04x}{codepage:04x}\\"

    fields = ("CompanyName", "FileDescription", "FileVersion", "InternalName", "LegalCopyright",
              "OriginalFilename", "ProductName", "ProductVersion")
    result: dict[str, str] = {}
    for name in fields:
        if query(buffer, prefix + name, ctypes.byref(pointer), ctypes.byref(length)) and length.value:
            result[name] = ctypes.wstring_at(pointer, length.value).rstrip("\x00")
    return result
