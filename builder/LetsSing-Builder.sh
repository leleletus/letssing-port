#!/bin/bash
# Let's Sing builder for Linux: downloads it (or updates it) in ~/letssing-port and opens it. Run it again any time.
#   bash LetsSing-Builder.sh            another folder: LETSSING_DIR=/path bash LetsSing-Builder.sh
set -u
REPO=${LETSSING_REPO:-https://github.com/leleletus/letssing-port}; DIR=${LETSSING_DIR:-$HOME/letssing-port}
need=()
command -v git > /dev/null || need+=("git")
command -v python3 > /dev/null || need+=("python3")
python3 -c 'import tkinter' 2> /dev/null || need+=("Tkinter (Arch: tk; Debian/Ubuntu: python3-tk; Fedora: python3-tkinter)")
if [ ${#need[@]} -gt 0 ]; then
  echo "Install this first / Instala esto primero:"; printf '  - %s\n' "${need[@]}"; [ -t 0 ] && read -rp "Enter..." _; exit 1
fi
if [ -d "$DIR/.git" ]; then
  # Only moves forward: with changes of your own it leaves everything as it is
  git -C "$DIR" pull -q --ff-only 2> /dev/null && git -C "$DIR" submodule update -q --init mods/skip_intro 2> /dev/null \
    || echo "Not updated (no connection, or you changed files): opening the version you have / No se actualizó: se abre la que tienes"
elif [ -e "$DIR" ]; then
  echo "$DIR exists and is not the builder / $DIR ya existe y no es el constructor. LETSSING_DIR=/otra/carpeta"; exit 1
else
  echo "Downloading the builder to $DIR / Descargando el constructor en $DIR"
  git clone --recursive "$REPO" "$DIR" || exit 1
fi
[ -z "${LETSSING_NO_OPEN:-}" ] || exit 0
exec "$DIR/constructor.sh"
