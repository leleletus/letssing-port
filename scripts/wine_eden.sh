#!/bin/bash
# eden-cli.exe de Let's Sing PC para Windows bajo Wine (prueba local con la GPU real por Vulkan): convierte a rutas de
# Windows el juego (-g) y EDEN_EXTERNAL_CONTENT, y usa un WINEPREFIX propio. La usa eden_letssing.sh con EMU=wine.
. "$(dirname "$0")/lsenv.sh"
export WINEPREFIX=${WINEPREFIX:-$LS_WINEPREFIX} WINEDEBUG=${WINEDEBUG:--all}
EXE=$LS_WIN_PKG/eden-cli.exe
args=()
while [ $# -gt 0 ]; do
  if [ "$1" = -g ]; then args+=(-g "$(winepath -w "$2" 2>/dev/null)"); shift 2; else args+=("$1"); shift; fi
done
[ -n "$EDEN_EXTERNAL_CONTENT" ] && export EDEN_EXTERNAL_CONTENT="$(winepath -w "$EDEN_EXTERNAL_CONTENT" 2>/dev/null)"
cd "$(dirname "$EXE")" && exec wine "$EXE" "${args[@]}"
