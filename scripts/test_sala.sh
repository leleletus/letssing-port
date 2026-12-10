#!/bin/bash
# Prueba completa sin nadie de una sala a distancia con el mod v8 en Lichii (sin duo.ini):
#   servidor de salas local + "celular de Ana" que crea la sala y se la pasa a la consola por la red local +
#   "juego de Beto" que se une con el código (room/sim_casa.py) + el micrófono propio del juego con el cliente de
#   prueba (tono) + guion de botones hasta la canción. Se espera: la consola entra a la sala, retiene el inicio,
#   el celular da la salida y la canción empieza a la vez; puntuaciones de los dos y final.
S=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$S"); T=$P/pc-test
. "$(dirname "$0")/lsenv.sh"
MOD=${MOD:-$LS_MOD_DIR/dist/atmosphere/contents/0100EE4020D18000/exefs}
cp "$MOD/subsdk9" "$MOD/main.npdm" "$T/lichii-data/lichii/load/0100EE4020D18000/letssing_mod/exefs/"
# variante con ganchos fijos (la de Android): MOD=<dist-static>/atmosphere/contents/<id>/exefs MOD_IPS=<dist-static>/atmosphere/exefs_patches/letssing_mod
rm -f "$T/lichii-data/lichii/load/0100EE4020D18000/letssing_mod/exefs/"*.ips
[ -n "${MOD_IPS:-}" ] && cp "$MOD_IPS"/*.ips "$T/lichii-data/lichii/load/0100EE4020D18000/letssing_mod/exefs/"
INI=$T/lichii-data/lichii/sdmc/letssing/duo.ini
[ -f $INI ] && mv $INI $INI.off
pkill -f '^python3 -u .*lsroom_server.py'; pkill -f '^python3 -u .*sim_casa.py'
python3 -I - $T/lichii-data/lichii/tas <<'PYEOF'
import sys
lines = []
def press(s, keys, n=6):
    lines.extend(f'{f} {keys} 0;0 0;0' for f in range(int(s * 60), int(s * 60) + n))
for s in list(range(25, 66, 8)) + [92]:
    press(s, 'KEY_A')                   # ... J1 sings (the test client) and accepts its avatar
# the friend joins by itself 5 s later (mod v9); the script runs about 7 s behind the clock
for s in [104, 108] + list(range(114, 190, 5)):
    press(s, 'KEY_A')                   # the friend's avatar, then on to the song
for s in (196, 210, 224):
    press(s, 'KEY_DLEFT'); press(s + 1.5, 'KEY_A')
lines.append(f'{400 * 60} NONE 0;0 0;0')
open(f'{sys.argv[1]}/script0-1.txt', 'w').write('\n'.join(sorted(lines, key=lambda l: int(l.split()[0]))) + '\n')
PYEOF
timeout 600 python3 -u $P/room/lsroom_server.py --verbose > $T/room.log 2>&1 &
( sleep 20; timeout 560 python3 -u $P/room/sim_casa.py --seconds 540 > $T/sim_casa.log 2>&1 ) &
(
  sleep 70
  for i in 1 2 3 4 5 6 7 8 9 10; do
    R=$(python3 -I -c "
import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(1)
s.sendto(b'LSLINK1 FIND\n', ('127.0.0.1', 47810))
try: print(s.recvfrom(1024)[0].decode())
except Exception: pass")
    CODE=$(echo "$R" | sed -n 's/^ccode=//p'); PORT=$(echo "$R" | sed -n 's/^cport=//p')
    [ -n "$CODE" ] && [ "$PORT" != 0 ] && break; sleep 3
  done
  echo "$R" > $T/companion_find.log
  timeout 480 python3 -u $P/mic/companion/ls_companion.py 127.0.0.1 "$PORT" "$CODE" --tone 330 --seconds 470 > $T/companion_client.log 2>&1
) &
EMU=lichii-src EDEN_TAS_AUTOSTART=1 SHOT_EVERY=5 timeout 620 $S/eden_letssing.sh 540 none | grep salida
R=$(ls -d $T/run-1* | tail -1)
[ -f $INI.off ] && mv $INI.off $INI
echo "=== mod"; grep -a "\[duo\]\|\[remoto\]\|\[companion\] código\|PANIC" $R/eden_log.txt | sed 's/.*OutputDebugString: //' | cut -c1-200 | head -30
echo "=== casa (celular de Ana y juego de Beto)"; cat $T/sim_casa.log | head -40
echo "=== micrófono del juego"; grep -v "^\s*$" $T/companion_client.log | head -12
echo "puntuaciones en el servidor: $(grep -c '"score"' $T/room.log)"
pkill -f '^python3 -u .*lsroom_server.py'; pkill -f '^python3 -u .*sim_casa.py'; true
