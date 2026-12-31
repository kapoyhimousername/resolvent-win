"""Compile the shaders of the window (gui/qml/shaders). Needs PySide6-Addons.

Run it after a change of a .frag file and commit the .qsb files, which Qt loads:

    python tools/build_shaders.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import PySide6

FOLDER = Path(__file__).resolve().parent.parent / "src" / "resolvent" / "gui" / "qml" / "shaders"


def main() -> int:
    base = Path(PySide6.__file__).parent
    qsb = next((p for p in (base / "qsb.exe", base / "qsb", base / "Qt/libexec/qsb") if p.exists()), None)
    if qsb is None:
        print("ERROR: qsb was not found. Install PySide6-Addons.")
        return 1
    for frag in sorted(FOLDER.glob("*.frag")):
        done = subprocess.run([str(qsb), "--glsl", "100 es,120,150", "--hlsl", "50", "--msl", "12", "-o", f"{frag}.qsb", str(frag)],
                              capture_output=True, text=True)
        print(frag.name, "ok" if done.returncode == 0 else done.stdout + done.stderr)
        if done.returncode:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
