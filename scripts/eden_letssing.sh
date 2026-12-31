#!/usr/bin/env bash
# Let's Sing 2026 en eden-cli (con el parche del micrófono) dentro de un KWin sin ventana, con un MICRÓFONO VIRTUAL:
# un sumidero nulo de PipeWire (ls_vmic) cuyo monitor es la entrada del emulador; por él suena un tono o un WAV.
# El sonido del juego va a otro sumidero nulo (ls_out): no se oye nada. Capturas cada 20 s y el log de Eden.
#   scripts/eden_letssing.sh [segundos=150] [fuente=tone:440 | archivo.wav | none] [salida=pc-test/run-<fecha>]
# Config y datos aislados en pc-test/ (claves copiadas); nunca toca ~/.config/eden ni ~/.local/share/eden.
set -euo pipefail
. "$(dirname "$0")/lsenv.sh"
P=$LS_ROOT
SECS=${1:-150}; SRC=${2:-tone:440}; OUT=$(realpath -m "${3:-$P/pc-test/run-$(date +%m%d-%H%M%S)}")
GAME_DIR="$LS_GAME_DIR"
BASE="$GAME_DIR/Let's Sing 2026 [0100EE4020D18000][v0][Base].nsp"
EDEN=$P/third_party/eden/build/bin/eden-cli
CFG=$P/pc-test/config
DATA=$P/pc-test/data
if [[ "${EMU:-eden}" == citron ]]; then   # el Citron nightly que arrancó el juego el 2026-11-02 (sin parche de micrófono), para comparar
  EDEN=$P/pc-test/citron-app/squashfs-root/AppRun; CFG=$P/pc-test/citron-config
fi
EMU_LIBS=
if [[ "${EMU:-eden}" == lichii-src ]]; then   # Lichii compilado aquí con el parche de micrófonos (scripts/build_lichii.sh, EDEN_MICS)
  EDEN=$P/third_party/lichii/build/bin/eden-cli; CFG=$P/pc-test/lichii-config; DATA=$P/pc-test/lichii-data
fi
if [[ "${EMU:-eden}" == appimage ]]; then   # la AppImage de Let's Sing PC (appimage/build.sh): interfaz gráfica de Lichii
  EDEN=${LS_APPIMAGE:-$P/appimage/out/LetsSing-PC-x86_64.AppImage}; CFG=$P/pc-test/lichii-config; DATA=$P/pc-test/lichii-data
fi
if [[ "${EMU:-eden}" == cli ]]; then   # otro eden-cli de Lichii (LS_EDEN_CLI), p. ej. el de una AppImage extraída: no pregunta nada al abrir
  EDEN=$LS_EDEN_CLI; CFG=$P/pc-test/lichii-config; DATA=$P/pc-test/lichii-data
fi
if [[ "${EMU:-eden}" == wine ]]; then   # Let's Sing PC para Windows (eden-cli.exe) bajo Wine con la GPU real: scripts/wine_eden.sh
  EDEN=$P/scripts/wine_eden.sh; CFG=$P/pc-test/lichii-config; DATA=$P/pc-test/lichii-data
fi
if [[ "${EMU:-eden}" == lichii ]]; then   # el eden-cli que trae Lichii (fork de Eden), extraído en pc-test/lichii-app; no lee EDEN_EXTERNAL_CONTENT
  EDEN=$P/pc-test/lichii-app/squashfs-root/usr/bin/eden-cli; EMU_LIBS=$P/pc-test/lichii-app/squashfs-root/usr/lib
  CFG=$P/pc-test/lichii-config; DATA=$P/pc-test/lichii-data   # its own data folder (lichii/): with an eden/ beside it, it asks for an import first
fi
mkdir -p "$OUT"

# Micrófono virtual y salida muda (se quitan al salir)
M1=$(pactl load-module module-null-sink sink_name=ls_vmic sink_properties=device.description=LS_MicVirtual)
M2=$(pactl load-module module-remap-source master=ls_vmic.monitor source_name=ls_vmic_src source_properties=device.description=LS_MicVirtual_in)
M3=$(pactl load-module module-null-sink sink_name=ls_out sink_properties=device.description=LS_SalidaMuda)
FEED=; MM=(); MS=()
cleanup() { [[ -n $FEED ]] && kill $FEED 2>/dev/null || true; for m in ${MS[@]:-} ${MM[@]:-}; do pactl unload-module $m 2>/dev/null || true; done; [[ -n $M2 ]] && pactl unload-module $M2 2>/dev/null || true; pactl unload-module $M1 2>/dev/null || true; pactl unload-module $M3 2>/dev/null || true; }
trap cleanup EXIT

case "$SRC" in
  none) ;;
  tones4)   # cuatro micrófonos virtuales: dos entradas estéreo (LS_Mic1_in, LS_Mic2_in) con un tono distinto en cada canal
     pactl unload-module $M2; M2=; for k in 1 2; do
       MM[$k]=$(pactl load-module module-null-sink sink_name=ls_vmic$k sink_properties=device.description=LS_Mic$k)
       MS[$k]=$(pactl load-module module-remap-source master=ls_vmic$k.monitor source_name=ls_vmic${k}_src source_properties=device.description=LS_Mic${k}_in)
     done
     python3 -I - "$OUT" <<'EOF2'
import sys, wave, math, struct
for k, (a, b) in ((1, (262, 330)), (2, (392, 523))):
    w = wave.open(f'{sys.argv[1]}/tones{k}.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes(b''.join(struct.pack('<hh', int(12000 * math.sin(2 * math.pi * a * i / 48000)), int(12000 * math.sin(2 * math.pi * b * i / 48000))) for i in range(48000 * 10)))
EOF2
     ( while :; do pw-play --target ls_vmic1 "$OUT/tones1.wav"; done ) & FEED=$!
     ( while :; do pw-play --target ls_vmic2 "$OUT/tones2.wav"; done ) & FEED="$FEED $!"
     export EDEN_MICS=${EDEN_MICS:-"LS_Mic1_in:L;LS_Mic1_in:R;LS_Mic2_in:L;LS_Mic2_in:R"} ;;
  tone:*) HZ=${SRC#tone:}
     python3 -I - "$OUT/tone.wav" "$HZ" <<'EOF'
import sys, wave, math, struct
f, hz = sys.argv[1], float(sys.argv[2]); r = 48000
w = wave.open(f, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(r)
w.writeframes(b''.join(struct.pack('<h', int(12000 * math.sin(2 * math.pi * hz * i / r))) for i in range(r * 10)))
EOF
     ( while :; do pw-play --target ls_vmic "$OUT/tone.wav"; done ) & FEED=$! ;;
  *) ( while :; do pw-play --target ls_vmic "$SRC"; done ) & FEED=$! ;;
esac

SOCK=wayland-lstest-$$
cat > "$OUT/session.sh" <<EOS
#!/bin/sh
unset DISPLAY
export XDG_CONFIG_HOME=$CFG XDG_DATA_HOME=$DATA XDG_CACHE_HOME=$P/pc-test/cache APPIMAGELAUNCHER_DISABLE=1 QT_QPA_PLATFORM=wayland LETSSING_UPDATE=0
export EDEN_TAS_AUTOSTART=${EDEN_TAS_AUTOSTART:-} PULSE_SOURCE=ls_vmic_src PULSE_SINK=ls_out SDL_AUDIO_DRIVER=pulseaudio
[ -n "$EMU_LIBS" ] && export LD_LIBRARY_PATH="$EMU_LIBS"
export EDEN_EXTERNAL_CONTENT="$GAME_DIR" EDEN_AUDIN_PLUG_DELAY=${EDEN_AUDIN_PLUG_DELAY-5} EDEN_MICS="${EDEN_MICS:-}"
[ -z "\$EDEN_MICS" ] && unset EDEN_MICS
[ -z "\$EDEN_TAS_AUTOSTART" ] && unset EDEN_TAS_AUTOSTART
( i=0; while sleep ${SHOT_EVERY:-20}; do i=\$((i+1)); spectacle -b -n -f -o "$OUT/shot_\$(printf %02d \$i).png" >/dev/null 2>&1; done ) &
timeout -s TERM -k 10 $SECS "$EDEN" ${EMU_ARGS:-} -g "$BASE" 2>&1 | head -c 50000000 > "$OUT/emu_stdout.log"
echo "eden rc=\$?" >> "$OUT/eden.log"
kill %1 2>/dev/null
EOS
chmod +x "$OUT/session.sh"
systemd-run --user --wait --collect --quiet --unit=eden-letssing-$$ -p MemoryMax=${LS_MEM:-10G} -p MemorySwapMax=2G \
  --setenv=XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" --setenv=PATH="$PATH" --setenv=HOME="$HOME" \
  /usr/bin/python3 /usr/bin/powerprofilesctl launch --profile performance --reason eden-letssing -- \
  timeout -k 10 $((SECS + 60)) dbus-run-session -- kwin_wayland --virtual --no-lockscreen \
  --socket "$SOCK" --width 1280 --height 720 --exit-with-session "$OUT/session.sh" > "$OUT/kwin.log" 2>&1 || true
for l in "$DATA"/*/log/*_log.txt; do [ -f "$l" ] && cp -f "$l" "$OUT/eden_log.txt"; done; cp -f "$P/pc-test/data/eden/log/citron_log.txt" "$OUT/eden_log.txt" 2>/dev/null || true
echo "salida: $OUT"; tail -2 "$OUT/eden_log.txt"
grep -a -c -i 'ListAudioIns' "$OUT/eden_log.txt" 2>/dev/null | sed 's/^/ListAudioIns: /' || true
grep -a -i -E 'OpenAudioIn|Opening new AudioIn|AudioIn.*(Start|session)' "$OUT/eden_log.txt" 2>/dev/null | head -5 || true
