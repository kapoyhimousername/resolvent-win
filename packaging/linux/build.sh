#!/bin/sh
# Builds the program folder and the archive for Linux without a package manager: dist/Resolvent-<version>-linux-x86_64.tar.gz.
# Needs Python 3.13 or later with: pip install -e ".[build]". Build it on an old distribution (CI uses Ubuntu 22.04), so
# that it also starts on systems with older libraries.
set -e
cd "$(dirname "$0")/../.."
id=io.github.kapoyhimousername.Resolvent
version=$(PYTHONPATH=src python3 -c 'from resolvent.identity import VERSION; print(VERSION)')
python3 tools/build_resources.py
python3 -m PyInstaller --noconfirm --clean resolvent.spec
mkdir -p dist/Resolvent/share/icons
cp packaging/linux/$id.desktop dist/Resolvent/share/
for s in 16 24 32 48 64 96 256 512; do cp assets/icons/png/resolvent-$s.png dist/Resolvent/share/icons/$s.png; done
cp packaging/linux/install.sh LICENSE THIRD_PARTY_NOTICES.md README.md dist/Resolvent/
tar -C dist -czf "dist/Resolvent-$version-linux-x86_64.tar.gz" Resolvent
ls -l dist/*.tar.gz
