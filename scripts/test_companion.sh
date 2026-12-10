#!/bin/bash
# Prueba sin nadie del micrófono de celular PROPIO del juego con el mod v8, en Lichii:
#  1. instala el mod recién compilado (solo en pc-test), con la red del emulador encendida (sin modo avión);
#  2. arranca el juego y entra a una canción con un guion de botones (A..., "Más tarde" en la calibración);
#  3. a los 70 s busca la consola como la app (UDP 47810, "LSLINK1 FIND"): debe contestar con el código y el puerto;
#  4. conecta el cliente de prueba (mic/companion/ls_companion.py) con ese código y manda un tono de 330 Hz.
# Sin micrófonos del PC (EDEN_MICS sin definir): el celular debe ser J1 y puntuar.
S=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$S"); T=$P/pc-test
. "$(dirname "$0")/lsenv.sh"
MOD=${MOD:-$LS_MOD_DIR/dist/atmosphere/contents/0100EE4020D18000/exefs}
DST=$T/lichii-data/lichii/load/0100EE4020D18000/letssing_mod/exefs
cp "$MOD/subsdk9" "$MOD/main.npdm" "$DST/"
rm -f "$DST"/*.ips
[ -n "${MOD_IPS:-}" ] && cp "$MOD_IPS"/*.ips "$DST/"
rm -f $T/lichii-data/lichii/sdmc/letssing/duo.ini.off
[ -f $T/lichii-data/lichii/sdmc/letssing/duo.ini ] && mv $T/lichii-data/lichii/sdmc/letssing/duo.ini $T/lichii-data/lichii/sdmc/letssing/duo.ini.off
python3 -I - $T/lichii-data/lichii/tas <<'PYEOF'
import sys
lines = []
def press(s, keys, n=6):
    lines.extend(f'{f} {keys} 0;0 0;0' for f in range(int(s * 60), int(s * 60) + n))
for s in list(range(25, 66, 8)):
    press(s, 'KEY_A')
for s in list(range(100, 171, 5)):
    press(s, 'KEY_A')
for s in (176, 190, 204):
    press(s, 'KEY_DLEFT'); press(s + 1.5, 'KEY_A')
lines.append(f'{300 * 60} NONE 0;0 0;0')
open(f'{sys.argv[1]}/script0-1.txt', 'w').write('\n'.join(sorted(lines, key=lambda l: int(l.split()[0]))) + '\n')
PYEOF
(
  sleep 70
  python3 -I - > $T/companion_find.log 2>&1 <<'PYEOF'
import socket, time
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(1)
for i in range(20):
    s.sendto(b'LSLINK1 FIND\nname=prueba\n', ('127.0.0.1', 47810))
    try:
        data, a = s.recvfrom(1024); print(data.decode()); break
    except socket.timeout:
        time.sleep(2)
PYEOF
  CODE=$(grep '^ccode=' $T/companion_find.log | cut -d= -f2); PORT=$(grep '^cport=' $T/companion_find.log | cut -d= -f2)
  echo "codigo=$CODE puerto=$PORT" >> $T/companion_find.log
  ss -uanp 2>/dev/null | grep -E "eden-cli|lichii" >> $T/companion_find.log
  LAN=$(ip -4 -o route get 1.1.1.1 | sed -n 's/.* src \([0-9.]*\).*/\1/p')
  : > $T/companion_client.log
  for IP in 127.0.0.1 $LAN; do
    [ -n "$CODE" ] && [ "$PORT" != 0 ] || break
    echo "--- $IP" >> $T/companion_client.log
    if [ "${CLIENT:-python}" = java ]; then   # la clase de la app Android (CompanionClient) en el escritorio
      J=$(mktemp -d); /usr/lib/jvm/java-21-openjdk/bin/javac -d $J $P/mic/android/src/dev/letssing/mic/CompanionClient.java $P/mic/android/test/CompanionTest.java
      timeout 250 /usr/lib/jvm/java-21-openjdk/bin/java -cp $J dev.letssing.mic.CompanionTest $IP "$PORT" "$CODE" 220 >> $T/companion_client.log 2>&1
      rm -rf $J
    else
      timeout 250 python3 -u $P/mic/companion/ls_companion.py $IP "$PORT" "$CODE" --tone 330 --seconds 220 >> $T/companion_client.log 2>&1
    fi
    grep -q "RESULTADO accepted" $T/companion_client.log && \
      grep -q "RESULTADO accepted" $T/companion_client.log && break
  done
) &
EMU=lichii-src EDEN_TAS_AUTOSTART=1 SHOT_EVERY=10 timeout 400 $S/eden_letssing.sh 300 none | grep salida
R=$(ls -d $T/run-1* | tail -1)
[ -f $T/lichii-data/lichii/sdmc/letssing/duo.ini.off ] && mv $T/lichii-data/lichii/sdmc/letssing/duo.ini.off $T/lichii-data/lichii/sdmc/letssing/duo.ini
echo "=== mod"
grep -a "\[duo\]\|\[companion\]\|PANIC\|LiteNet\|Mobile" $R/eden_log.txt | sed 's/.*OutputDebugString: //' | cut -c1-200 | head -30
echo "=== búsqueda"; cat $T/companion_find.log
echo "=== cliente"; head -30 $T/companion_client.log; tail -3 $T/companion_client.log
