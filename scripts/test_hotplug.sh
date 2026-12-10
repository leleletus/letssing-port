#!/bin/bash
# Prueba sin nadie de los micrófonos automáticos (EDEN_MICS=auto) en Lichii: arranca con un micrófono "integrado" virtual (tono),
# a los 100 s conecta dos "adaptadores SingStar" virtuales (un tono distinto en cada canal) y a los 165 s los quita.
# Resultado: pc-test/run-*/eden_log.txt (cambios de micrófonos) y capturas cada 10 s.
set -e
S=$(cd "$(dirname "$0")" && pwd); T=$S/../pc-test; mkdir -p $T/hotplug
python3 -I $S/make_tas.py $T/lichii-data/lichii/tas
python3 -I - $T/hotplug <<'PY'
import sys, wave, math, struct
for k, (a, b) in ((1, (262, 330)), (2, (392, 523))):
    w = wave.open(f'{sys.argv[1]}/tones{k}.wav', 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
    w.writeframes(b''.join(struct.pack('<hh', int(12000 * math.sin(2 * math.pi * a * i / 48000)), int(12000 * math.sin(2 * math.pi * b * i / 48000))) for i in range(48000 * 10)))
PY
(
  sleep 100
  for k in 1 2; do
    SK[$k]=$(pactl load-module module-null-sink sink_name=hp_ss$k sink_properties=device.description=HP_SS$k)
    RS[$k]=$(pactl load-module module-remap-source master=hp_ss$k.monitor source_name=hp_ss${k}_src source_properties=device.description=Sony_SingStar_USBMIC_Virtual)
    ( while :; do pw-play --target hp_ss$k $T/hotplug/tones$k.wav; done ) & F[$k]=$!
  done
  echo "conectados $(date +%T)"
  sleep 65
  for k in 1 2; do kill ${F[$k]}; pactl unload-module ${RS[$k]}; pactl unload-module ${SK[$k]}; done
  echo "quitados $(date +%T)"
) > $T/hotplug/plug.txt 2>&1 &
EMU=lichii-src EDEN_MICS=auto EDEN_AUDIN_PLUG_DELAY=30 EDEN_TAS_AUTOSTART=1 SHOT_EVERY=10 $S/eden_letssing.sh 200 tone:440
wait
cat $T/hotplug/plug.txt
R=$(ls -d $T/run-* | tail -1)
grep -a -E "microphone\(s\)|Host microphones|host input '" $R/eden_log.txt | cut -c1-170
