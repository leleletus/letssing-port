#!/bin/bash
# Arma el kit para compilar Let's Sing PC para Windows en $LS_OUT_DIR/build/kit-windows:
#   src.tar.zst   Lichii ya parchado (third_party/lichii, sin .git ni build) + zona horaria (nx_tzdb)
#   payload/      LetsSing.bat, LEEME.txt y el mod (subsdk9, main.npdm y el IPS de 4 micrófonos) en user/load/
#   go.bat        se abre en Windows 10/11 (o una máquina virtual con la carpeta compartida) y deja out/LetsSing-PC-Windows.zip
# Antes: scripts/preparar_dependencias.sh pc y el mod compilado (mods/skip_intro/build.sh).
set -euo pipefail
. "$(dirname "$0")/lsenv.sh"
K=$LS_OUT_DIR/build/kit-windows; L=$LS_ROOT/third_party/lichii; TZ=$LS_ROOT/third_party/nx_tzdb/tz
MOD=$LS_MOD_DIR/dist/atmosphere/contents/0100EE4020D18000/exefs
[ -f "$L/CMakeLists.txt" ] || { echo "falta Lichii: scripts/preparar_dependencias.sh pc"; exit 1; }
[ -d "$TZ/zoneinfo" ] || { echo "falta nx_tzdb: scripts/preparar_dependencias.sh pc"; exit 1; }
[ -f "$MOD/subsdk9" ] || { echo "falta el mod compilado en $MOD"; exit 1; }
mkdir -p "$K"
cp "$LS_ROOT/windows/go.bat" "$LS_ROOT/windows/build.sh" "$K/"
rm -rf "$K/payload"; cp -r "$LS_ROOT/windows/payload" "$K/payload"
E=$K/payload/user/load/0100EE4020D18000/letssing_mod/exefs; mkdir -p "$E"
cp "$MOD/subsdk9" "$MOD/main.npdm" "$LS_ROOT/mods_pc/max_mics/exefs/"*.ips "$E/"
# Actualización: con LS_APP_UPDATE_REPO (quien publica las versiones), el paquete sabe su versión y dónde buscar la siguiente
[ -z "${LS_APP_UPDATE_REPO:-}" ] || printf 'repo=%s\r\nversion=%s\r\n' "$LS_APP_UPDATE_REPO" "$(tr -d '[:space:]' < "$LS_ROOT/RELEASE")" > "$K/payload/update.txt"
# la fuente solo se vuelve a empaquetar si cambió algo en Lichii o en la zona horaria
if [ ! -f "$K/src.tar.zst" ] || [ -n "$(find "$L/src" "$L/CMakeLists.txt" "$TZ" -newer "$K/src.tar.zst" -print -quit)" ]; then
  echo "empaquetando la fuente de Lichii..."
  T=$LS_TMP/kit-src; rm -rf "$T"; mkdir -p "$T/nx_tzdb"
  ln -s "$L" "$T/lichii"; ln -s "$TZ" "$T/nx_tzdb/tz"
  tar -C "$T" -chf - --exclude=lichii/build --exclude=lichii/.git --exclude='lichii/externals/*/.git' lichii nx_tzdb \
    | zstd -q -T0 -19 -o "$K/src.tar.zst.tmp" && mv "$K/src.tar.zst.tmp" "$K/src.tar.zst"
  rm -rf "$T"
fi
du -sh "$K"/src.tar.zst
echo "kit listo: $K"
echo "En Windows: abre go.bat; al terminar, el zip queda en $K/out/LetsSing-PC-Windows.zip (ese es LS_WIN_ZIP)."
