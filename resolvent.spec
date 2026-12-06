# PyInstaller build file for Resolvent (one-folder build).
# Run from the repository root after tools/build_resources.py and tools/make_version_file.py:
#     pyinstaller --noconfirm resolvent.spec
# Output: dist/Resolvent/Resolvent.exe

from pathlib import Path

ROOT = Path(SPECPATH)

a = Analysis(
    [str(ROOT / "src" / "resolvent" / "__main__.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[],
    hiddenimports=[
        "resolvent.gui.resources_rc",
        "resolvent.gui.app",
        "resolvent.engine.main",
        "resolvent.selftest",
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
