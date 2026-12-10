#!/usr/bin/env bash
# Let's Sing 2026 en tu escritorio con el Lichii compilado aquí (scripts/build_lichii.sh): ventana normal, sonido normal y
# micrófonos detectados solos (EDEN_MICS=auto): cada micro USB al conectarlo, un adaptador SingStar = 2; sin ninguno, el integrado.
#   scripts/lichii_play.sh            abrir
#   systemctl --user stop lichii-play cerrar (también se puede cerrar la ventana)
# Teclado: flechas = mover, A = botón A, S = B, Z = X, X = Y, Q = ZL, W = ZR, M = +, N = -.
set -euo pipefail
. "$(dirname "$0")/lsenv.sh"
P=$LS_ROOT
GAME_DIR="$LS_GAME_DIR"
BASE="$GAME_DIR/Let's Sing 2026 [0100EE4020D18000][v0][Base].nsp"
MICS=${EDEN_MICS:-auto}
LOG=$P/pc-test/play-$(date +%m%d-%H%M%S).log
systemctl --user stop lichii-play 2>/dev/null || true
systemd-run --user --collect --quiet --unit=lichii-play -p MemoryMax=10G -p MemorySwapMax=2G \
  --setenv=XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" --setenv=WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}" --setenv=DISPLAY="${DISPLAY:-}" \
  --setenv=HOME="$HOME" --setenv=PATH="$PATH" \
  --setenv=XDG_CONFIG_HOME="$P/pc-test/lichii-config" --setenv=XDG_DATA_HOME="$P/pc-test/lichii-data" \
  --setenv=XDG_CACHE_HOME="$P/pc-test/cache" --setenv=EDEN_EXTERNAL_CONTENT="$GAME_DIR" \
  --setenv=EDEN_AUDIN_PLUG_DELAY="${EDEN_AUDIN_PLUG_DELAY:-30}" --setenv=EDEN_MICS="$MICS" \
  /usr/bin/python3 /usr/bin/powerprofilesctl launch --profile performance --reason lichii-play -- \
  bash -c "exec '$P/third_party/lichii/build/bin/eden-cli' -g \"\$0\" > '$LOG' 2>&1" "$BASE"
echo "abierto (unidad lichii-play); registro: $LOG"
echo "registro del emulador: $P/pc-test/lichii-data/lichii/log/eden_log.txt"
