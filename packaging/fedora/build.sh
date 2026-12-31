#!/bin/sh
# Builds the Fedora package into dist/. Run it on Fedora. It needs:
#   sudo dnf install git rpm-build python3-devel python3-pip desktop-file-utils python3-pyside6
# The two folders that it works in stay in /tmp, which Fedora empties at the next start.
set -e
cd "$(dirname "$0")/../.."
version=$(PYTHONPATH=src python3 -c 'from resolvent.identity import VERSION; print(VERSION)')
dns=$(sed -n 's/.*"dnspython\[doq\]>=\([0-9.]*\)".*/\1/p' pyproject.toml)
python3 tools/build_resources.py
top=$(mktemp -d); work=$(mktemp -d)
mkdir -p "$top/SOURCES" "$work/resolvent" dist
git archive HEAD | tar -x -C "$work/resolvent"
cp src/resolvent/gui/resources_rc.py "$work/resolvent/src/resolvent/gui/"
cp src/resolvent/build_info.py "$work/resolvent/src/resolvent/"
# Fedora has an older dnspython, so the package carries the same version as the Windows app. It is pure Python.
python3 -m pip install --quiet --no-deps --no-compile --target "$work/resolvent/vendor" "dnspython==$dns"
tar -C "$work" -czf "$top/SOURCES/resolvent.tar.gz" resolvent
rpmbuild -bb --define "_topdir $top" --define "resolvent_version $version" --define "dns_version $dns" packaging/fedora/resolvent.spec
cp "$top"/RPMS/noarch/*.rpm dist/
ls -l dist/*.rpm
