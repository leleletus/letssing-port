#!/bin/bash
# Conecta N micrófonos de celular simulados al juego de una consola (el micrófono propio del juego, ls_companion.py):
# cada uno pide el código vigente por LSLINK1 FIND (cambia tras cada celular) y canta su propio tono.
#   micros.sh <ip consola> <N> [segundos=600]      registros en pc-test/micros/<ip>-<n>.log
IP=$1; N=${2:-1}; SECS=${3:-600}
. "$(dirname "$0")/lsenv.sh"
P=$LS_ROOT; D=$P/pc-test/micros; mkdir -p $D
TONES=(220 262 330 392)
for i in $(seq 1 $N); do
  R=$(python3 -c "
import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(2)
s.sendto(b'LSLINK1 FIND\n',('$IP',47810))
try: print(s.recvfrom(1024)[0].decode())
except Exception: pass")
  CODE=$(echo "$R" | sed -n 's/^ccode=//p'); PORT=$(echo "$R" | sed -n 's/^cport=//p')
  [ -z "$CODE" ] && { echo "micrófono $i: la consola $IP no contesta"; continue; }
  setsid -f timeout $((SECS + 30)) python3 -u $P/mic/companion/ls_companion.py $IP ${PORT:-3074} $CODE --tone ${TONES[$(( (i-1) % 4 ))]} --amp 15000 --seconds $SECS > $D/$IP-${START:-0}$i.log 2>&1 < /dev/null
  echo "micrófono $i: código $CODE, tono ${TONES[$(( (i-1) % 4 ))]} Hz"
  sleep 4
done
