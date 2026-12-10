#!/bin/bash
# Prueba de resistencia: N canciones seguidas en la sala con "Repetir" en las dos consolas (ya cantando la primera).
# Al final de cada canción: botones hasta Repetir en las dos. Registra el desfase y los finales.  resistencia.sh <log de sim> [N=4]
LOG=$1; N=${2:-4}; S=$(cd "$(dirname "$0")" && pwd)
for i in $(seq 1 $N); do
  before=$(grep -c "sala: done" $LOG)
  until [ "$(grep -c 'sala: done' $LOG)" -gt "$before" ]; do sleep 3; done
  echo "$(date +%T) canción $i terminada: $(grep FINAL $LOG | tail -2 | tr '\n' ' ')"
  sleep 4
  # resultados -> pantalla Volver/Repetir -> Repetir
  python3 $S/sw.py A:3 A:3 A:3 A:3 A:3 >/dev/null; python3 $S/abtn.py A:3 A:3 A:3 A:3 A:3 A:3 A:3 >/dev/null
  sleep 3; python3 $S/sw.py DRIGHT:1 A:3 >/dev/null; python3 $S/abtn.py DRIGHT:1 A:3 >/dev/null
  echo "$(date +%T) repetir pulsado en las dos"
done
grep desfase $LOG | tail -5
