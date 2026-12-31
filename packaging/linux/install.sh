#!/bin/sh
# Adds Resolvent to the menu of this user, without root. The program stays in this folder, so first move the folder to
# the place where it should stay.
#   ./install.sh            adds the menu entry and the command "resolvent"
#   ./install.sh --remove   takes both away. Settings (~/.config/resolvent-app) and reports (~/Documents/Resolvent) stay
set -eu
here=$(cd "$(dirname "$0")" && pwd)
id=io.github.kapoyhimousername.Resolvent
data="${XDG_DATA_HOME:-${HOME:?}/.local/share}"; apps="$data/applications"; icons="$data/icons/hicolor"; bin="${HOME:?}/.local/bin"
if [ "${1:-}" = "--remove" ]; then
  rm -f "${apps:?}/io.github.kapoyhimousername.Resolvent.desktop"
  for s in 16 24 32 48 64 96 256 512; do rm -f "${icons:?}/${s}x$s/apps/io.github.kapoyhimousername.Resolvent.png"; done
  if [ "$(readlink "$bin/resolvent" 2>/dev/null)" = "$here/Resolvent" ]; then rm -f "${bin:?}/resolvent"; fi
  echo "Resolvent is out of the menu. Delete this folder to remove the program."; exit 0
fi
mkdir -p "$apps" "$bin"
sed "s#^Exec=.*#Exec=\"$here/Resolvent\"#" "$here/share/$id.desktop" > "$apps/$id.desktop"
for f in "$here"/share/icons/*.png; do
  s=$(basename "$f" .png); mkdir -p "$icons/${s}x$s/apps"; cp "$f" "$icons/${s}x$s/apps/$id.png"
done
if [ -e "$bin/resolvent" ] && [ ! -L "$bin/resolvent" ]; then
  echo "The command $bin/resolvent belongs to another version of Resolvent and stays as it is. The menu entry starts this one."
else
  ln -sfn "$here/Resolvent" "$bin/resolvent"
fi
if command -v update-desktop-database > /dev/null; then update-desktop-database "$apps" || true; fi
echo "Resolvent is in the menu now."
