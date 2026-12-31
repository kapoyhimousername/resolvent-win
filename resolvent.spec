# PyInstaller build file for Resolvent (one-folder build).
# Run from the repository root after tools/build_resources.py, and on Windows also tools/make_version_file.py:
#     pyinstaller --noconfirm resolvent.spec
# Output: dist/Resolvent/Resolvent.exe, on Linux dist/Resolvent/Resolvent (packaging/linux/build.sh)

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules, copy_metadata

ROOT = Path(SPECPATH)
WINDOWS = sys.platform == "win32"

a = Analysis(
    [str(ROOT / "src" / "resolvent" / "__main__.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    # The default settings, resolver catalog, domain sets, and targets ship inside the app.
    # dnspython turns DoQ on only when it finds aioquic's package metadata, so that metadata ships too.
    # The window is written in QML: every .qml file under gui/qml ships as it is.
    datas=[(str(ROOT / "src" / "resolvent" / "defaults"), "resolvent/defaults"),
           (str(ROOT / "src" / "resolvent" / "reportkit"), "resolvent/reportkit"),
           (str(ROOT / "src" / "resolvent" / "gui" / "qml"), "resolvent/gui/qml"),
           (str(ROOT / "src" / "resolvent" / "gui" / "fonts"), "resolvent/gui/fonts"),
           (str(ROOT / "LICENSE"), "."), (str(ROOT / "THIRD_PARTY_NOTICES.md"), "."),
           *copy_metadata("aioquic"), *copy_metadata("dnspython"), *copy_metadata("keyring")],
    hiddenimports=[
        "resolvent.gui.resources_rc",
        "resolvent.gui.app",
        "resolvent.engine.main",
        "resolvent.selftest",
        "resolvent.headless",
        *collect_submodules("resolvent"),
        *collect_submodules("dns.rdtypes"),     # dnspython loads record types by name at run time
        *collect_submodules("aioquic"),
        "h2", "hpack", "hyperframe",            # HTTP/2 for DoH (httpx loads them on demand)
        *collect_submodules("asyncssh"),        # My router
        *collect_submodules("keyring.backends"),    # the password store: Windows Credential Manager, Secret Service
        *([] if WINDOWS else ["secretstorage", "jeepney", "PySide6.QtDBus"]),
        # Qt Quick: the hooks for these modules also bring the QML modules the window imports (QtQuick,
        # Controls with the Basic style, Layouts, Effects for the blur, Window).
        "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickControls2",
    ],
    excludes=["tkinter", "unittest", "pydoc", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Resolvent",
    console=False,
    icon=str(ROOT / "assets" / "icons" / "Resolvent.ico") if WINDOWS else None,
    version=str(ROOT / "build" / "version_info.txt") if WINDOWS else None,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Resolvent", upx=False)
