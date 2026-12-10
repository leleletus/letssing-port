#!/bin/bash
# Sube el mod a la Switch por Wi-Fi (ftpd) y vuelve a abrir Let's Sing hasta el menú principal (sys-botbase):
#   cierra el juego, abre ftpd (LS_SWITCH_FTPD_CMD, o te pide que lo abras), sube subsdk9 y main.npdm verificando,
#   sale de ftpd y abre el juego (tile 2 tras hbmenu), elige el usuario y pasa el título. Captura final en $LS_TMP/sw.jpg.
#   switch_mod_deploy.sh            el mod normal (dist/: subsdk9 + main.npdm)
#   switch_mod_deploy.sh static     la variante de ganchos fijos (dist-static/: subsdk9 + exefs_patches, SIN main.npdm),
#                                   la misma que Android y la Switch 2 (kaiHEN no acepta un main.npdm propio)
set -e
. "$(dirname "$0")/lsenv.sh"; ls_need LS_SWITCH_IP
MODE=${1:-normal}
if [ "$MODE" = static ]; then D=$LS_MOD_DIR/dist-static/atmosphere; else D=$LS_MOD_DIR/dist/atmosphere; fi
[ -f "$D/contents/0100EE4020D18000/exefs/subsdk9" ] || { echo "falta el mod compilado en $D"; exit 1; }
SW="python3 $LS_ROOT/scripts/sw.py"
ftp_open() { python3 -c "import socket,sys; socket.create_connection((sys.argv[1], 5000), timeout=2).close()" "$LS_SWITCH_IP" 2>/dev/null; }
$SW HOME:2.5 X:1.5 A:3 >/dev/null
if ! ftp_open; then
  if [ -n "$LS_SWITCH_FTPD_CMD" ]; then eval "$LS_SWITCH_FTPD_CMD"
  else echo "Abre ftpd en la Switch (hbmenu); sigo cuando responda en $LS_SWITCH_IP:5000..."; fi
  for i in $(seq 1 90); do ftp_open && break; sleep 2; done
  ftp_open || { echo "ftpd no responde en $LS_SWITCH_IP:5000"; exit 1; }
fi
python3 - "$D" "$MODE" "$LS_SWITCH_IP" <<'PY'
import ftplib, os, sys, io, time
d, mode, ip = sys.argv[1], sys.argv[2], sys.argv[3]
T = '/atmosphere/contents/0100EE4020D18000/exefs/'
P = '/atmosphere/exefs_patches/letssing_mod/'

for i in range(20):
    try:
        f = ftplib.FTP(); f.connect(ip, 5000, timeout=30); f.login(); break
    except Exception: time.sleep(2)
def put(local, remote):
    data = open(local, 'rb').read()
    f.storbinary('STOR ' + remote, io.BytesIO(data))
    back = io.BytesIO(); f.retrbinary('RETR ' + remote, back.write)
    if back.getvalue() != data: sys.exit(remote + ': DISTINTO en la SD')
    print(remote, len(data), 'verificado')
def rm(remote):
    try: f.delete(remote); print('quitado', remote)
    except Exception: pass
ex = os.path.join(d, 'contents/0100EE4020D18000/exefs')
put(os.path.join(ex, 'subsdk9'), T + 'subsdk9')
if mode == 'static':
    rm(T + 'main.npdm')
    try: f.mkd('/atmosphere/exefs_patches/letssing_mod')
    except Exception: pass
    for n in os.listdir(os.path.join(d, 'exefs_patches/letssing_mod')):
        put(os.path.join(d, 'exefs_patches/letssing_mod', n), P + n)
else:
    put(os.path.join(ex, 'main.npdm'), T + 'main.npdm')
    try:
        for n in f.nlst(P): rm(n if n.startswith('/') else P + n)
    except Exception: pass
f.quit()
PY
$SW PLUS:3 HOME:2.5 X:1.5 A:3 DRIGHT:0.8 A:4 A:45 A:12 A:14 >/dev/null
echo "listo: captura en $LS_TMP/sw.jpg"
