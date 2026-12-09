"""Write build/version_info.txt, the version resource PyInstaller embeds in Resolvent.exe.

All values come from src/resolvent/identity.py, so the exe, the installer, and the app agree.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from resolvent import identity  # noqa: E402

TEMPLATE = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={vt},
    prodvers={vt},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', {company!r}),
        StringStruct('FileDescription', {description!r}),
        StringStruct('FileVersion', {file_version!r}),
        StringStruct('InternalName', 'Resolvent'),
        StringStruct('LegalCopyright', {copyright!r}),
        StringStruct('OriginalFilename', 'Resolvent.exe'),
        StringStruct('ProductName', {product!r}),
        StringStruct('ProductVersion', {product_version!r})
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def main() -> int:
    out = ROOT / "build" / "version_info.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(TEMPLATE.format(
        vt=identity.VERSION_TUPLE,
        company=identity.PUBLISHER,
        description=identity.FILE_DESCRIPTION,
        file_version=".".join(str(p) for p in identity.VERSION_TUPLE),
        copyright=identity.COPYRIGHT,
        product=identity.APP_NAME,
        product_version=identity.VERSION,
    ), encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
