#!/bin/bash
# Instala o actualiza el servidor de salas en tu servidor (LS_DEPLOY_HOST de config.env: alias de ~/.ssh/config o usuario@host).
# Copia room/lsroom_server.py a /opt/lsroom y deja el servicio lsroom activo (systemd). Pide la contraseña de sudo
# del servidor una vez. Después hay que abrir el puerto TCP 47900 en el router o el cortafuegos hacia ese equipo.
#   room/deploy/deploy.sh [host]
set -euo pipefail
# Dentro del repositorio lee LS_DEPLOY_HOST de config.env; copiado suelto (entrega final) basta con pasar el host.
E="$(dirname "$0")/../../scripts/lsenv.sh"; [ -f "$E" ] && . "$E"
HOST=${1:-${LS_DEPLOY_HOST:-}}
[ -n "$HOST" ] || { echo "uso: deploy.sh <host>  (o LS_DEPLOY_HOST en config.env)"; exit 1; }
D=$(cd "$(dirname "$0")" && pwd)
SRV="$D/lsroom_server.py"; [ -f "$SRV" ] || SRV="$D/../lsroom_server.py"
scp "$SRV" "$D/lsroom.service" "$HOST:/tmp/"
ssh -t "$HOST" 'set -e
sudo install -D -m 0644 /tmp/lsroom_server.py /opt/lsroom/lsroom_server.py
sudo install -m 0644 /tmp/lsroom.service /etc/systemd/system/lsroom.service
rm -f /tmp/lsroom_server.py /tmp/lsroom.service
sudo systemctl daemon-reload
sudo systemctl enable --now lsroom
sudo systemctl restart lsroom
sleep 1; systemctl --no-pager --lines=5 status lsroom
if command -v ufw >/dev/null && sudo ufw status | grep -q active; then sudo ufw allow 47900/tcp; fi'
echo "Listo. Para comprobarlo desde otra red: nc -vz <tu IP pública o dominio> 47900"
