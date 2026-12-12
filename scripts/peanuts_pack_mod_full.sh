#!/bin/bash
# Paquete COMPLETO (código + shaders + pack.tsv) para peanuts-native (Android) con el mod en su variante de ganchos fijos
# (mods/skip_intro/build.sh --static): subsdk9 añadido como módulo y el parche del ejecutable aplicado a main antes de
# reescribirlo. Solo reescribe el código (--code-only): los shaders del paquete normal se reutilizan.
# Resultado: <id>-work/android-pack-mod (sube al celular con scripts/peanuts_push.sh o adb push).
set -e
. "$(dirname "$0")/lsenv.sh"
W="$LS_PEANUTS_WORK"
D="$LS_MOD_DIR/dist-static/atmosphere"
[ -f "$D/contents/0100EE4020D18000/exefs/subsdk9" ] || { echo "falta el mod estático: mods/skip_intro/build.sh --static"; exit 1; }
cd "$(dirname "$0")/../third_party/${LS_PEANUTS_DIR:-peanuts-native}"
export PATH="$LS_ROOT/.venv-peanuts/bin:$PATH" PEANUTS_DOTNET_SDK=${PEANUTS_DOTNET_SDK:-$(command -v dotnet)}
OUT="$W/0100EE4020D18000-work/android-pack-mod-full${LS_PACK_SUFFIX:-}"
python scripts/pack_android.py "$W/Let's Sing 2026 [0100EE4020D18000][v131072].nup" --out "$OUT" \
  --shader-cache "$W/0100EE4020D18000-work/android-shaders/lib" \
  --modules main,subsdk0,sdk,subsdk9 \
  --mod-exefs subsdk9="$D/contents/0100EE4020D18000/exefs/subsdk9" \
  --mod-patches main="$D/exefs_patches/letssing_mod"
echo PACK_MOD_OK "$OUT"
