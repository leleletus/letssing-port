#!/bin/bash
# Vigila la Switch y el celular cada 60 s y escribe una línea solo cuando algo cambia:
#   Switch: qué programa corre (sys-botbase getTitleID) y si hay un informe de cierre nuevo en la SD no se mira (hace falta ftpd);
#   celular: si el juego de peanuts corre y si su último registro tiene CRASH/FATAL.
. "$(dirname "$0")/lsenv.sh"; ls_need LS_SWITCH_IP LS_ANDROID_SERIAL
S=$LS_ANDROID_SERIAL
last_sw=""; last_ph=""; last_log=""
while true; do
  t=$(timeout 10 python3 "$LS_ROOT/scripts/swbot.py" title 2>/dev/null | tr -d '\r\n ')
  case "$t" in
    0100EE4020D18000) sw="Switch: Let's Sing abierto";;
    "") sw="Switch: sin respuesta (apagada o sin Wi-Fi)";;
    *) sw="Switch: otro programa ($t): ¿se cerró Let's Sing?";;
  esac
  [ "$sw" != "$last_sw" ] && echo "$(date +%H:%M) $sw" && last_sw=$sw
  if adb -s $S get-state >/dev/null 2>&1; then
    top=$(adb -s $S shell dumpsys activity activities 2>/dev/null | grep -m1 "topResumedActivity\|mResumedActivity" | grep -o "dev.nxnative[^ }]*\|dev.letssing[^ }]*" | head -1)
    L=$(adb -s $S shell "ls -t /sdcard/Android/data/dev.nxnative.android.lstest/files/logs/*.log 2>/dev/null | head -1" | tr -d '\r')
    crash=$(adb -s $S shell "grep -a -m1 'CRASH\|FATAL' '$L' 2>/dev/null" | tr -d '\r' | cut -c1-120)
    ph="Celular: arriba ${top:-otra app}"
    [ -n "$crash" ] && [ "$L$crash" != "$last_log" ] && echo "$(date +%H:%M) Celular: el juego se cerró: $crash" && last_log="$L$crash"
  else
    ph="Celular: sin conexión adb"; adb connect $S >/dev/null 2>&1
  fi
  [ "$ph" != "$last_ph" ] && echo "$(date +%H:%M) $ph" && last_ph=$ph
  sleep 60
done
