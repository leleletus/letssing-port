#!/bin/bash
# La PC (Lichii, en un KWin aparte) entra a la sala <código> como "Carla": guion TAS hasta la lista de Classic, ZL+ZR
# (abre la canción de la sala), acepta a los amigos y EMPEZAR. Capturas en pc-test/run-tres.
#   pc_a_sala.sh <código> [segundos=330]
. "$(dirname "$0")/lsenv.sh"; ls_need LS_ROOM_LAN
CODE=$1; SECS=${2:-330}; P=$LS_ROOT; T=$P/pc-test
TASDIR=$T/lichii-data/lichii/tas; [ "${EMU:-}" = wine ] && TASDIR=$LS_WIN_PKG/user/tas
python3 $P/scripts/tas_pc.py $TASDIR \
  "25:KEY_A 33:KEY_A 41:KEY_A 49:KEY_A 60:KEY_ZL;KEY_ZR 74:KEY_A 80:KEY_A 86:KEY_A 92:KEY_A 98:KEY_A 104:KEY_A 110:KEY_A"
( for i in $(seq 1 60); do
    R=$(python3 -I -c "
import socket; s=socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(1)
s.sendto(b'LSLINK1 ROOM\nserver=$LS_ROOM_LAN\nport=$LS_ROOM_PORT\ncode=$CODE\nlink=casa-carla\nname=Carla\n', ('127.0.0.1', 47810))
try: print(s.recvfrom(1024)[0].decode())
except Exception: pass")
    case "$R" in *OK*) echo "PC en la sala $CODE ($i)"; break;; esac; sleep 2
  done ) &
cd $P && EMU=${EMU:-lichii-src} EDEN_TAS_AUTOSTART=1 SHOT_EVERY=10 timeout $((SECS + 60)) scripts/eden_letssing.sh $SECS none pc-test/run-tres | grep -i "salida" ; wait
