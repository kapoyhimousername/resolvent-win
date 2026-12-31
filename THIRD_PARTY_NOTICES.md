# Third-party notices

Resolvent is under the GNU General Public License, version 3 ([LICENSE](LICENSE)). It contains or uses the work of others, listed here with source and license.

## Files in this repository

| Material | Source | License |
| --- | --- | --- |
| `assets/fonts`, and the fonts made from them in `src/resolvent/gui/fonts` and `src/resolvent/reportkit/fonts`: Google Sans Flex and Google Sans Code | [Google Fonts](https://github.com/google/fonts) | SIL Open Font License 1.1, text in `src/resolvent/gui/fonts`. The fonts of the window have names of their own (Resolvent Sans, Resolvent Display and Resolvent Code), because `tools/make_fonts.py` changes them |
| `src/resolvent/gui/linuxfx.py`, parts of `src/resolvent/gui/backdrop.py`, and the shader `pane.frag` | Molt by the same author | GPL-3.0 |

The drawings, icons, pictures and logos are the author's own work.

## Libraries in the Windows app and in the Linux archive

| Library | Source | License |
| --- | --- | --- |
| Qt 6, PySide6 and Shiboken 6 | [The Qt Company](https://code.qt.io) | LGPL-3.0. The libraries are separate files in `_internal/PySide6` and can be replaced |
| Python | [Python Software Foundation](https://www.python.org) | PSF License |
| dnspython | [dnspython.org](https://www.dnspython.org) | ISC |
| httpx, httpcore | [Encode](https://www.python-httpx.org) | BSD-3-Clause |
| h11, h2, hpack, hyperframe | [python-hyper](https://github.com/python-hyper) | MIT |
| anyio | [agronholm/anyio](https://github.com/agronholm/anyio) | MIT |
| idna | [kjd/idna](https://github.com/kjd/idna) | BSD-3-Clause |
| certifi | [certifi/python-certifi](https://github.com/certifi/python-certifi) | MPL-2.0 |
| aioquic, pylsqpack | [aiortc](https://github.com/aiortc/aioquic) | BSD-3-Clause |
| cryptography, with OpenSSL | [pyca/cryptography](https://github.com/pyca/cryptography) | Apache-2.0 or BSD-3-Clause, OpenSSL under Apache-2.0 |
| cffi, pycparser | [python-cffi](https://github.com/python-cffi/cffi) | MIT-0, BSD-3-Clause |
| tomli-w | [hukkin/tomli-w](https://github.com/hukkin/tomli-w) | MIT |
| asyncssh | [ronf/asyncssh](https://github.com/ronf/asyncssh) | EPL-2.0 or GPL-2.0-or-later. Resolvent uses it under the GPL |
| keyring, jaraco.classes, jaraco.functools, jaraco.context, more-itertools | [jaraco](https://github.com/jaraco/keyring) | MIT |
| pywin32-ctypes (Windows) | [enthought/pywin32-ctypes](https://github.com/enthought/pywin32-ctypes) | BSD-3-Clause |
| SecretStorage, jeepney (Linux) | [mitya57/secretstorage](https://github.com/mitya57/secretstorage) | BSD-3-Clause, MIT |
| typing_extensions | [python/typing_extensions](https://github.com/python/typing_extensions) | PSF-2.0 |

The Fedora package contains dnspython and uses Fedora's own packages for everything else.

## Tools that build the packages

| Tool | Source | License |
| --- | --- | --- |
| PyInstaller. Its start program is part of `Resolvent.exe` and of the Linux archive | [pyinstaller.org](https://pyinstaller.org) | GPL-2.0-or-later with an exception for the programs it packs |
| Inno Setup. Its installer program is part of the Windows installer | [jrsoftware.org](https://jrsoftware.org) | Inno Setup License |
