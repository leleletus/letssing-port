#!/bin/bash
# Captura de pantalla y últimas líneas del registro del juego en el celular (peanuts):  android_peek.sh [líneas=12]
. "$(dirname "$0")/lsenv.sh"; ls_need LS_ANDROID_SERIAL
export ANDROID_SERIAL=$LS_ANDROID_SERIAL
mkdir -p "$LS_ROOT/pc-test/android"
L=$(adb shell "ls -t /sdcard/Android/data/dev.nxnative.android.lstest/files/logs/*.log | head -1" | tr -d '\r')
adb pull "$L" "$LS_ROOT/pc-test/android/ultimo.log" >/dev/null 2>&1
grep -a "\[guest\]\|net:\|FATAL\|CRASH" "$LS_ROOT/pc-test/android/ultimo.log" | cut -c1-200 | tail -${1:-12}
adb exec-out screencap -p > "$LS_TMP/ph.png"
python3 -c "
import sys; from PIL import Image; im=Image.open(sys.argv[1]); im.resize((im.width//3,im.height//3)).save(sys.argv[2])" \
  "$LS_TMP/ph.png" "$LS_TMP/ph_s.png"
