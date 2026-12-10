#!/bin/bash
# Sube el paquete de Android con el mod (android-pack-mod-full) al celular, abre Let's Sing en peanuts y trae el registro.
#   android_mod_test.sh [segundos de espera=45]
set -e
. "$(dirname "$0")/lsenv.sh"; ls_need LS_ANDROID_SERIAL
export ANDROID_SERIAL=$LS_ANDROID_SERIAL
W="$LS_PEANUTS_WORK/0100EE4020D18000-work"
B="/sdcard/Peanut Roms/Let's Sing 2026/0100EE4020D18000-work"
adb shell am force-stop dev.nxnative.android.lstest
adb push "$W/android-pack-mod-full" "$B/android-pack.tmp" | tail -1
adb shell "find \"$B/android-pack.tmp\" -name '._*' -type f -delete; rm -rf \"$B/android-pack\"; mv \"$B/android-pack.tmp\" \"$B/android-pack\""
adb shell monkey -p dev.nxnative.android.lstest -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 4
python3 "$LS_ROOT/scripts/abtn.py" JUEGO:1 >/dev/null   # abre Let's Sing desde la lista de peanuts
sleep "${1:-45}"
"$LS_ROOT/scripts/android_peek.sh" 25
