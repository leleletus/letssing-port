#!/bin/bash
# Captura continua y simultánea de la Switch (sys-botbase) y del celular (adb) cada N segundos, en
# pc-test/grabacion/<fecha>/: sw_HHMMSS.jpg y ph_HHMMSS.png. Cada minuto arma una hoja de contacto (hoja_HHMM.jpg)
# con las dos filas para revisar de un vistazo. Uso: grabar.sh [segundos=5]
. "$(dirname "$0")/lsenv.sh"; ls_need LS_SWITCH_IP LS_ANDROID_SERIAL
N=${1:-5}; D=$LS_ROOT/pc-test/grabacion/$(date +%m%d-%H%M); mkdir -p "$D"
S=$LS_ANDROID_SERIAL
echo "grabando en $D"
last_sheet=$(date +%M)
while true; do
  t=$(date +%H%M%S)
  ( timeout 8 python3 "$LS_ROOT/scripts/swbot.py" shot "$D/sw_$t.jpg" >/dev/null 2>&1 ) &
  ( timeout 8 adb -s "$S" exec-out screencap -p > "$D/ph_$t.png" 2>/dev/null || rm -f "$D/ph_$t.png" ) &
  wait
  m=$(date +%M)
  if [ "$m" != "$last_sheet" ]; then
    last_sheet=$m
    sw=$(ls "$D"/sw_*.jpg 2>/dev/null | tail -12); ph=$(ls "$D"/ph_*.png 2>/dev/null | tail -12)
    [ -n "$sw$ph" ] && magick montage $sw $ph -tile 12x2 -geometry 240x135+1+1 "$D/hoja_$(date +%H%M).jpg" 2>/dev/null
    # solo se guardan los últimos 30 minutos de capturas sueltas (las hojas quedan)
    find "$D" -name 'sw_*.jpg' -mmin +30 -delete; find "$D" -name 'ph_*.png' -mmin +30 -delete
  fi
  sleep "$N"
done
