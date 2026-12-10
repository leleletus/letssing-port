#!/bin/bash
# Mantiene despierto el celular de pruebas (depuración inalámbrica) mientras se trabaja:
#   phone_keepalive.sh start [segundos=240]   guarda el tiempo de pantalla original, lo sube a 30 min y cada N s despierta la pantalla
#   phone_keepalive.sh stop                    para el bucle y deja el tiempo de pantalla como estaba
. "$(dirname "$0")/lsenv.sh"; ls_need LS_ANDROID_SERIAL
S=$LS_ANDROID_SERIAL
D=$LS_ROOT/pc-test/phone; mkdir -p $D
case ${1:-start} in
start)
  [ -f $D/timeout.orig ] || adb -s $S shell settings get system screen_off_timeout > $D/timeout.orig
  adb -s $S shell settings put system screen_off_timeout 1800000
  ( while true; do adb -s $S shell input keyevent KEYCODE_WAKEUP >/dev/null 2>&1 || adb connect $S >/dev/null 2>&1; echo "$(date +%T) toque" >> $D/keepalive.log; sleep ${2:-240}; done ) &
  echo $! > $D/keepalive.pid; setsid true
  echo "celular despierto (pid $(cat $D/keepalive.pid)); tiempo de pantalla original: $(cat $D/timeout.orig) ms";;
stop)
  [ -f $D/keepalive.pid ] && kill $(cat $D/keepalive.pid) 2>/dev/null; rm -f $D/keepalive.pid
  [ -f $D/timeout.orig ] && adb -s $S shell settings put system screen_off_timeout "$(cat $D/timeout.orig)" && rm -f $D/timeout.orig
  echo "celular como estaba";;
esac
