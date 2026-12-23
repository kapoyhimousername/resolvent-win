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


RT_GROUP_ICON = 14


def exe_icon_id() -> int:
    """The resource number of the running exe's first icon, or 0 when it has none (or off Windows)."""
    if not IS_WINDOWS:
        return 0
    found: list[int] = []
    proto = ctypes.WINFUNCTYPE(wintypes.BOOL, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

    def each(_module: int, _kind: int, name: int | None, _param: int) -> bool:
        if name and name < 0x10000:      # a number. Larger values point to a text name
            found.append(name)
            return False
        return True

    k32 = ctypes.windll.kernel32
    k32.GetModuleHandleW.restype = ctypes.c_void_p
    k32.EnumResourceNamesW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, proto, ctypes.c_void_p]
    k32.EnumResourceNamesW(k32.GetModuleHandleW(None), RT_GROUP_ICON, proto(each), None)
    return found[0] if found else 0


def refresh_window_icon(hwnd: int) -> bool:
    """Send the window its icon again, freshly loaded from the exe, so the taskbar draws its button again.

    A window opened from the installer's last page sometimes got a blank taskbar button: the shell asked for
    the icon while the new files and shortcut were still being read. It keeps that blank picture until the
    window's icon changes, so the app sends the icon again a few seconds after it opens."""
    icon_id = exe_icon_id()
    if not icon_id:
        return False
    u32, k32 = ctypes.windll.user32, ctypes.windll.kernel32
    u32.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
    u32.LoadImageW.restype = ctypes.c_void_p
    u32.SendMessageW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_size_t, ctypes.c_void_p]
    u32.GetDpiForWindow.argtypes = [ctypes.c_void_p]
    k32.GetModuleHandleW.restype = ctypes.c_void_p
    dpi = u32.GetDpiForWindow(hwnd) or 96
    ok = True
    for which, metric in ((1, 11), (0, 49)):     # ICON_BIG with SM_CXICON, ICON_SMALL with SM_CXSMICON
        px = u32.GetSystemMetricsForDpi(metric, dpi)
        icon = u32.LoadImageW(k32.GetModuleHandleW(None), icon_id, 1, px, px, 0)
        if icon:
            u32.SendMessageW(hwnd, 0x0080, which, icon)      # WM_SETICON. The window keeps using the icon
        ok = ok and bool(icon)
    return ok


def set_window_identity(hwnd: int, aumid: str, exe_path: str, name: str) -> bool:
    """Tell the taskbar which app a window belongs to and which icon and name its button uses.

    Without this, Windows finds the icon through the Start menu shortcut that carries the same AppUserModelID.
    Right after the installer creates that shortcut, Windows may not have read it yet, and a window opened
    from the installer's last page gets a blank, generic icon until the app is started again. Setting the ID,
    the icon and the relaunch command on the window itself removes that dependency. An icon inside an exe is
    named by its resource number with a minus sign (Microsoft: System.AppUserModel.RelaunchIconResource).

    Returns True when every value was stored. Does nothing off Windows.
    """
    if not IS_WINDOWS:
        return False

    class GUID(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    class PROPERTYKEY(ctypes.Structure):
        _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

    class PROPVARIANT(ctypes.Structure):  # only the VT_LPWSTR case is used
        _fields_ = [("vt", wintypes.USHORT), ("r1", wintypes.WORD), ("r2", wintypes.WORD), ("r3", wintypes.WORD),
                    ("pwsz", wintypes.LPWSTR), ("pad", ctypes.c_void_p)]

    def guid(text: str) -> GUID:
        g = GUID()
        ctypes.oledll.ole32.CLSIDFromString(text, ctypes.byref(g))
        return g

    fmtid = guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")      # the AppUserModel property set
    VT_LPWSTR = 31
    values = [(5, aumid),                                       # PKEY_AppUserModel_ID
              (2, f'"{exe_path}"'),                             # PKEY_AppUserModel_RelaunchCommand
              (4, name)]                                        # PKEY_AppUserModel_RelaunchDisplayNameResource
    icon_id = exe_icon_id()
    if icon_id:
        values.append((3, f"{exe_path},-{icon_id}"))            # PKEY_AppUserModel_RelaunchIconResource
    iid_store = guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")  # IID_IPropertyStore
    store = ctypes.c_void_p()
    get_store = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    get_store.argtypes = [ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
    get_store.restype = ctypes.c_long
    if get_store(ctypes.c_void_p(hwnd), ctypes.byref(iid_store), ctypes.byref(store)) != 0 or not store:
        return False
    vtbl = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    # IPropertyStore: 0 QueryInterface, 1 AddRef, 2 Release, 3 GetCount, 4 GetAt, 5 GetValue, 6 SetValue, 7 Commit
    set_value = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY),
                                   ctypes.POINTER(PROPVARIANT))(vtbl[6])
    commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    ok = bool(icon_id)
    try:
        # the relaunch values first: Windows reads them when the ID is set
        for pid, text in sorted(values, key=lambda v: v[0] == 5):
            key = PROPERTYKEY(fmtid, pid)
            var = PROPVARIANT(vt=VT_LPWSTR, pwsz=text)
            ok = set_value(store, ctypes.byref(key), ctypes.byref(var)) == 0 and ok
        ok = commit(store) == 0 and ok
    finally:
        release(store)
    return ok
