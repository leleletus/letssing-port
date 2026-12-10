#!/bin/bash
# Prueba sin nadie del modo dúo del mod (v7) en Lichii: servidor de salas local, un amigo simulado (room/fake_friend.py) que se
# une a la misma canción, un "celular" de LetsSing Mic como micrófono,
# guion de botones hasta la canción (A, "Más tarde" en la calibración, ZL+ZR del anfitrión). Resultado: el registro del mod
# ([duo]) y los mensajes que recibió el servidor (pc-test/room.log).
S=$(cd "$(dirname "$0")" && pwd); P=$(dirname "$S"); T=$P/pc-test
pkill -f '^python3 -u .*lsroom_server.py' ; pkill -f '^python3 -u .*lsmic_host.py'
python3 -I - $T/lichii-data/lichii/tas <<'EOF'
import sys
lines = []
def press(s, keys, n=6):
    lines.extend(f'{f} {keys} 0;0 0;0' for f in range(int(s * 60), int(s * 60) + n))
for s in list(range(25, 91, 8)) + list(range(100, 171, 5)):
    press(s, 'KEY_A')
for s in (176, 190, 204):            # calibration offer: "later" is the left button
    press(s, 'KEY_DLEFT'); press(s + 1.5, 'KEY_A')
for s in range(270, 300, 7):          # the room's creator gives the start (if the room has not started by itself)
    press(s, 'KEY_ZL;KEY_ZR', 10)
lines.append(f'{310 * 60} NONE 0;0 0;0')
open(f'{sys.argv[1]}/script0-1.txt', 'w').write('\n'.join(sorted(lines, key=lambda l: int(l.split()[0]))) + '\n')
EOF
timeout 420 python3 -u $P/room/lsroom_server.py --verbose --auto-start-all-ready > $T/room.log 2>&1 &
( sleep 30; timeout 380 python3 -u $P/room/fake_friend.py --log $T/room.log --seconds 370 > $T/friend.log 2>&1 ) &
timeout 420 python3 -u $P/mic/host/lsmic_host.py --name PC > $T/lsmic_host.log 2>&1 &
( sleep 60; python3 -u $P/mic/host/fake_phone.py --name Cantante --hz 330 --seconds 300 > $T/fake_phone.log 2>&1 ) &
sleep 1
EMU=lichii-src EDEN_MICS=auto EDEN_TAS_AUTOSTART=1 SHOT_EVERY=15 timeout 450 $S/eden_letssing.sh 330 none | grep salida
R=$(ls -d $T/run-* | tail -1)
grep -a "\[duo\]\|PANIC" $R/eden_log.txt | sed 's/.*OutputDebugString: //' | cut -c1-220 | head -30
echo "=== servidor"
grep -v '"score"' $T/room.log | head -20
echo "puntuaciones recibidas: $(grep -c '"score"' $T/room.log)"
grep '"score"\|"end"' $T/room.log | tail -3
echo "=== el amigo"
grep -v " ve a " $T/friend.log | head -8; grep " ve a " $T/friend.log | tail -3
pkill -f '^python3 -u .*lsroom_server.py' ; pkill -f '^python3 -u .*lsmic_host.py'
true
