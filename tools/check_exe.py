"""Check the built Resolvent.exe before it is packaged.

    python tools/check_exe.py dist/Resolvent/Resolvent.exe

Fails (exit code 1) when the version resource, the icon sizes, or the subsystem are wrong.
Runs anywhere pefile is installed, so it also works on the Windows build runner.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from resolvent import identity  # noqa: E402

EXPECTED_ICON_SIZES = {16, 20, 24, 32, 40, 48, 64, 96, 256}
RT_GROUP_ICON = 14
SUBSYSTEM_WINDOWS_GUI = 2


def version_strings(pe: pefile.PE) -> dict[str, str]:
    result: dict[str, str] = {}
    for file_info in getattr(pe, "FileInfo", []) or []:
        for entry in file_info:
            if getattr(entry, "Key", b"") == b"StringFileInfo":
                for table in entry.StringTable:
                    for k, v in table.entries.items():
                        result[k.decode("utf-8", "replace")] = v.decode("utf-8", "replace")
    return result


def icon_sizes(pe: pefile.PE) -> set[int]:
    sizes: set[int] = set()
    for rtype in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        if rtype.id != RT_GROUP_ICON:
            continue
        for name in rtype.directory.entries:
            for lang in name.directory.entries:
                data = pe.get_data(lang.data.struct.OffsetToData, lang.data.struct.Size)
                _, _, count = struct.unpack_from("<HHH", data, 0)
                for i in range(count):
                    width = data[6 + 14 * i]
                    sizes.add(width or 256)
    return sizes


def main(path: str) -> int:
    pe = pefile.PE(path)
    problems: list[str] = []
    strings = version_strings(pe)
    expected = {
        "CompanyName": identity.PUBLISHER,
        "ProductName": identity.APP_NAME,
        "FileDescription": identity.FILE_DESCRIPTION,
        "LegalCopyright": identity.COPYRIGHT,
        "ProductVersion": identity.VERSION,
        "OriginalFilename": "Resolvent.exe",
    }
    for key, value in expected.items():
        if strings.get(key) != value:
            problems.append(f"{key} is {strings.get(key)!r}, expected {value!r}")
    sizes = icon_sizes(pe)
    if not EXPECTED_ICON_SIZES <= sizes:
        problems.append(f"icon sizes {sorted(sizes)} miss {sorted(EXPECTED_ICON_SIZES - sizes)}")
    if pe.OPTIONAL_HEADER.Subsystem != SUBSYSTEM_WINDOWS_GUI:
        problems.append(f"subsystem is {pe.OPTIONAL_HEADER.Subsystem}, expected Windows GUI (2)")
    print("Version strings:", strings)
    print("Icon sizes:", sorted(sizes))
    if problems:
        print("FAILED:")
        for p in problems:
            print("  -", p)
        return 1
    print("Resolvent.exe passed all checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
