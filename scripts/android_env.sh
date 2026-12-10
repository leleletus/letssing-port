#!/bin/bash
# Añade los ajustes de Let's Sing para peanuts-native al archivo de entorno del celular conectado por adb, sin tocar
# las demás líneas (por ejemplo DM_AOC_OVERLAY, la carpeta de canciones extra). Guarda una copia del anterior.
#   scripts/android_env.sh normal|gama-baja [paquete=dev.nxnative.android.lstest]
set -euo pipefail
P=$(cd "$(dirname "$0")/.." && pwd)
KIND=${1:?normal o gama-baja}; PKG=${2:-dev.nxnative.android.lstest}
SRC=$P/profiles/android-env/env-$KIND.txt
[ -f "$SRC" ] || { echo "no existe $SRC" >&2; exit 1; }
DST=/sdcard/Android/data/$PKG/files/env-0100EE4020D18000.txt
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
adb shell "cat '$DST' 2>/dev/null" | tr -d '\r' > "$TMP/old.txt" || true
[ -s "$TMP/old.txt" ] && adb shell "cp '$DST' '$DST.antes'"
python3 -I - "$TMP/old.txt" "$SRC" "$TMP/new.txt" <<'PY'
import sys
old, src, out = sys.argv[1:]
ours = [l.rstrip('\n') for l in open(src)]
keys = {l.lstrip('#').split('=', 1)[0].strip() for l in ours if '=' in l}
kept = [l.rstrip('\n') for l in open(old) if '=' not in l or l.lstrip('#').split('=', 1)[0].strip() not in keys]
kept = [l for l in kept if not l.startswith('# Let\'s Sing 2026 en peanuts')]
open(out, 'w').write('\n'.join([l for l in kept if l.strip()] + [''] + ours) + '\n')
PY
adb push "$TMP/new.txt" "$DST" >/dev/null
echo "Ajustes '$KIND' añadidos (copia del anterior: $DST.antes). Cierra el juego del todo y ábrelo de nuevo."
