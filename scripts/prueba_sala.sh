#!/bin/bash
# Monta una prueba de sala Switch (anfitriona, "Ana") + celular (invitado, "Beto"): sala nueva con sim_casa.py, N micrófonos
# simulados en cada consola y las dos en la selección de jugadores de "You're Welcome" (Classic, pestaña TÍTULO),
# con los avatares aceptados. Los dos juegos tienen que estar en el menú principal.
#   prueba_sala.sh [N micrófonos=2] [etiqueta del registro=prueba]
# Servidor: LS_ROOM_LAN (por defecto este PC); SALA=publica usa LS_ROOM_PUBLIC. MODO=feat entra a Feat en vez de Classic.
. "$(dirname "$0")/lsenv.sh"; ls_need LS_SWITCH_IP LS_PHONE_IP LS_ANDROID_SERIAL LS_ROOM_LAN
N=${1:-2}; TAG=${2:-prueba}
if [ "${SALA:-}" = publica ]; then ls_need LS_ROOM_PUBLIC; SERVER=$LS_ROOM_PUBLIC; else SERVER=$LS_ROOM_LAN; fi
if [ "${MODO:-}" = feat ]; then M="DDOWN:2 A:9"; else M="A:9"; fi
S=$LS_ROOT/scripts; P=$LS_ROOT
pgrep -f "^python3 -u $P/mic/companion/ls_companion.py" | xargs -r kill
pgrep -f "^timeout 3600 python3 -u sim_casa.py" | xargs -r kill
sleep 1
cd "$P/room"
setsid -f timeout 3600 python3 -u sim_casa.py --server "$SERVER" --port "$LS_ROOM_PORT" --console "$LS_SWITCH_IP" \
   --console2 "$LS_PHONE_IP" --seconds 3500 > "$P/pc-test/sim_$TAG.log" 2>&1 < /dev/null
sleep 15
START=9 "$S/micros.sh" "$LS_SWITCH_IP" "$N" 3500 < /dev/null
START=9 "$S/micros.sh" "$LS_PHONE_IP" "$N" 3500 < /dev/null
# el celular elige "You're Welcome" y espera; la Switch abre la canción de la sala con el azar (ZL+ZR): no depende de dónde
# esté el cursor de su lista (tras reiniciar el juego cambia, y una ruta fija de botones caía en otra canción)
python3 "$S/abtn.py" A:6 A:6 $M R:5 DDOWN:2 A:5 A:6 >/dev/null
for w in 5 5 5 4 4; do python3 "$S/abtn.py" A:$w >/dev/null; done
python3 "$S/abtn.py" A:3 >/dev/null   # EMPEZAR: la sala queda esperando en su canción
python3 "$S/sw.py" A:5 A:5 $M >/dev/null
sleep 3; python3 "$S/sw_combo.py" ZL ZR; sleep 8
for w in 5 6 3 5; do python3 "$S/sw.py" A:$w >/dev/null; done
python3 "$S/abtn.py" >/dev/null
echo "registro de la sala: $P/pc-test/sim_$TAG.log"
tail -1 "$P/pc-test/sim_$TAG.log"
