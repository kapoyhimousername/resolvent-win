# PyInstaller build file for Resolvent (one-folder build).
# Run from the repository root after tools/build_resources.py and tools/make_version_file.py:
#     pyinstaller --noconfirm resolvent.spec
# Output: dist/Resolvent/Resolvent.exe

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules, copy_metadata

ROOT = Path(SPECPATH)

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
           *copy_metadata("aioquic"), *copy_metadata("dnspython")],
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
    icon=str(ROOT / "assets" / "icons" / "Resolvent.ico"),
    version=str(ROOT / "build" / "version_info.txt"),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Resolvent", upx=False)
