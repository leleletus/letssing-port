#!/bin/bash
# Descarga y prepara todo lo de terceros que no se versiona aquí, en los commits probados y con nuestros parches.
# Se puede repetir: lo que ya está listo se salta.
#   scripts/preparar_dependencias.sh            mod + Lichii (PC) + peanuts-native (Android) + zona horaria
#   scripts/preparar_dependencias.sh pc         solo lo necesario para PC
#   scripts/preparar_dependencias.sh android    solo lo necesario para Android
#   scripts/preparar_dependencias.sh switch2    solo lo necesario para el NRO de Switch 2
# Licencias: Lichii (fork de Eden/yuzu) y peanuts-native (en conjunto, con sus partes GPL) son GPL-3. Sus fuentes y nuestros parches son públicos.
set -euo pipefail
. "$(dirname "$0")/lsenv.sh"
QUE=${1:-todo}
TP=$LS_ROOT/third_party; mkdir -p "$TP"
LICHII_URL=https://github.com/zortos293/Lichii.git;         LICHII_REV=adaeb69
PEANUTS_URL=https://github.com/igawa6/peanuts-native.git;  PEANUTS_REV=eb40bc6
PEANUTS_S2_REV=v0.2.0-1   # la base del NRO de Switch 2 (más nueva que la de Android)
OUNCE_URL=https://github.com/ouncebrew/ounce-devkit.git;   OUNCE_REV=707bcc9
TZDB_VER=250725; TZDB_URL=https://git.crueter.xyz/misc/tzdb_to_nx/releases/download/$TZDB_VER/$TZDB_VER.zip

paso() { printf '\n== %s\n' "$*"; }

# clonar <url> <carpeta> <commit> <parche>: clona, fija el commit y aplica el parche una sola vez
clonar() {
  local url=$1 dir=$2 rev=$3 patch=$4
  if [ ! -d "$dir/.git" ]; then
    git clone --filter=blob:none "$url" "$dir"
    git -C "$dir" checkout -q "$rev"
  fi
  if git -C "$dir" apply --binary --reverse --check "$patch" 2>/dev/null; then
    echo "$(basename "$dir"): parche ya aplicado"
  elif git -C "$dir" apply --binary --check "$patch" 2>/dev/null; then
    git -C "$dir" apply --binary "$patch" && echo "$(basename "$dir"): parche aplicado"
  else
    echo "$(basename "$dir"): el parche no entra limpio (¿cambios locales o commit distinto de $rev?)"; exit 1
  fi
}

# Entorno de Python del empaquetador de peanuts (Android y Switch 2)
venv_peanuts() {
  paso "Entorno de Python de peanuts (.venv-peanuts)"
  PY=$(command -v python3.14 || command -v python3)
  "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 14))' || { echo "peanuts necesita Python 3.14 o más nuevo (python3.14)"; exit 1; }
  [ -x "$LS_ROOT/.venv-peanuts/bin/python" ] || "$PY" -m venv "$LS_ROOT/.venv-peanuts"
  "$LS_ROOT/.venv-peanuts/bin/pip" install -q -r "$LS_ROOT/scripts/peanuts-requirements.txt"
  command -v dotnet >/dev/null || echo "aviso: falta el SDK de .NET (dotnet), lo usa peanuts para traducir los shaders"
}

paso "Mod skip-intro (submódulo mods/skip_intro)"
git -C "$LS_ROOT" submodule update --init mods/skip_intro
[ "$LS_MOD_DIR" = "$LS_ROOT/mods/skip_intro" ] || echo "aviso: config.env usa otro mod en $LS_MOD_DIR"

if [ "$QUE" = todo ] || [ "$QUE" = pc ]; then
  paso "Lichii (PC Linux y Windows) en $LICHII_REV"
  clonar "$LICHII_URL" "$TP/lichii" "$LICHII_REV" "$LS_ROOT/patches/lichii/estado-completo-$LICHII_REV.patch"
  git -C "$TP/lichii" submodule update --init --recursive --depth 1
  paso "Zona horaria de la consola (nx_tzdb $TZDB_VER)"
  if [ ! -d "$TP/nx_tzdb/tz/zoneinfo" ]; then
    mkdir -p "$TP/nx_tzdb/tz"
    curl -fL -o "$TP/nx_tzdb/$TZDB_VER.zip" "$TZDB_URL"
    unzip -q -o "$TP/nx_tzdb/$TZDB_VER.zip" -d "$TP/nx_tzdb/tz"
  fi
  echo "nx_tzdb listo"
fi

if [ "$QUE" = todo ] || [ "$QUE" = android ]; then
  paso "peanuts-native (Android) en $PEANUTS_REV"
  clonar "$PEANUTS_URL" "$TP/peanuts-native" "$PEANUTS_REV" "$LS_ROOT/patches/peanuts-native/estado-completo-$PEANUTS_REV.patch"
  venv_peanuts
  [ -d "${ANDROID_HOME:-$HOME/Android/Sdk}" ] || echo "aviso: falta el SDK de Android (ANDROID_HOME), hace falta para el APK"
fi
if [ "$QUE" = todo ] || [ "$QUE" = switch2 ]; then
  paso "peanuts-native para Switch 2 en $PEANUTS_S2_REV"
  clonar "$PEANUTS_URL" "$TP/peanuts-switch2-src" "$PEANUTS_S2_REV" "$LS_ROOT/patches/peanuts-switch2/estado-completo-$PEANUTS_S2_REV.patch"
  venv_peanuts
  paso "Contenedor ounce-devkit (compilador de Switch 2)"
  if podman image exists ounce-devkit; then
    echo "ounce-devkit listo"
  else
    [ -d "$TP/ounce-devkit/.git" ] || git clone "$OUNCE_URL" "$TP/ounce-devkit"
    git -C "$TP/ounce-devkit" checkout -q "$OUNCE_REV"
    podman build -t ounce-devkit "$TP/ounce-devkit"
  fi
fi
paso "Listo"
