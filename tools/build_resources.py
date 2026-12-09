"""Compile the app's icons and brand images into a Qt resource module.

The window icon and the logos are built into the app, so they never depend on a file path or on
a Qt image plugin at run time. Run this before tests and before every PyInstaller build:

    python tools/build_resources.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
QRC = ASSETS / "resources.qrc"
OUTPUT = ROOT / "src" / "resolvent" / "gui" / "resources_rc.py"

ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 256, 512)
FILES = [(f"icons/resolvent-{s}.png", f"icons/png/resolvent-{s}.png") for s in ICON_SIZES] + [
    ("brand/complete-512.png", "brand/resolvent-complete-512.png"),
    ("brand/about-banner.png", "brand/about-banner.png"),
]


def find_rcc() -> list[str]:
    exe = shutil.which("pyside6-rcc")
    if exe:
        return [exe]
    # Fall back to the rcc that ships inside the PySide6 package.
    import PySide6

    base = Path(PySide6.__file__).parent
    for name in ("rcc.exe", "rcc", "Qt/libexec/rcc"):
        candidate = base / name
        if candidate.exists():
            return [str(candidate), "-g", "python"]
    sys.exit("ERROR: pyside6-rcc was not found. Install PySide6-Essentials.")


def main() -> int:
    missing = [src for _, src in FILES if not (ASSETS / src).is_file()]
    if missing:
        print("ERROR: missing asset files:", ", ".join(missing))
        return 1
    lines = ['<!DOCTYPE RCC>', '<RCC version="1.0">', "  <qresource>"]
    lines += [f'    <file alias="{alias}">{src}</file>' for alias, src in FILES]
    lines += ["  </qresource>", "</RCC>", ""]
    QRC.write_text("\n".join(lines), encoding="utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    cmd = find_rcc() + [str(QRC), "-o", str(OUTPUT)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stdout, result.stderr)
        return result.returncode
    print(f"Wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size // 1024} KB, {len(FILES)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
