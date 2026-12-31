# 00 · Plan del proyecto letssing-port (2026-12-01)

Objetivo: jugar **tu** Let's Sing 2026 (oficiales + DLC + canciones del conversor + mod) fuera de la Switch,
sobre todo en **Android**, también Linux/Windows, con **micrófono integrado** (laptop/celular) y **varios
micros**; más adelante homebrew Switch 1 / Switch 2. Uso personal; no se redistribuye nada del juego.
Hechos de ingeniería inversa: `01_HALLAZGOS_RE.md`. Investigación externa: `02_INVESTIGACION.md`.

## Decisión recomendada: el juego real, no una reconstrucción

Ejecutar el **binario del 2026** (tu dump), no rehacer el juego: así se conservan tus `.bk2`, DLC, canciones del
conversor y el mod, y no hay que reimplementar interfaz ni puntuación. Lo único que falta en todas las opciones
existentes es el **micrófono**, y ya sabemos por qué (ver 01: el juego solo crea micros cuando cambia el número de
dispositivos; FMOD exige 48 kHz / estéreo / PCM16).

### Pieza central: "audin virtual" (la misma idea en todos los destinos)
Un backend de `audin` que:
1. anuncie **0** dispositivos al arrancar y luego **1..4** (simula enchufar → FMOD dispara `RECORDLISTCHANGED`);
2. entregue 48 kHz, 2 canales, PCM16;
3. tenga **varias fuentes**: micro integrado, micro USB y **micros por Wi-Fi** (otro celular con una app nuestra:
   evita el login PlayFab/Nintendo y el límite de Android de un solo micro USB a la vez).
Respaldo: el mod exlaunch puede forzar el indicador `OnRecordListChangedEventRaised` (inocuo en consola).

## Fases

| # | Fase | Resultado | Depende de |
|---|---|---|---|
| 0 | Pruebas baratas: 2019 en Steam/Proton con el micro de la laptop; app vieja "Let's Sing Mic" contra el 2019 (UNET, puerto 25000, sin PlayFab) | versión PC jugable ya, si funciona | nada |
| 1 | **Escritorio (Linux)**: compilar Eden (fuente GPL) con trazas de `audin`; confirmar en vivo la causa; parche "enchufe retrasado" + formato | cantar en el 2026 real con el micro de la laptop | 15 GB RAM: compilar con pocos hilos y MemoryMax |
| 2 | Varios micros en escritorio (integrado + USB + Wi-Fi) | 2-4 jugadores | 1 |
| 3 | **Android con peanuts-native** (corre el código ARM64 del juego nativo, NVN→Vulkan; ya arranca juegos Unity IL2CPP + FMOD + Bink 2): perfil `dm/games/0100EE4020D18000` + backend `audin` en `dm/host/hle_audio.c` con AAudio/Oboe | Let's Sing en el celular con micro | **tu celular**: Android 13+, Adreno con Vulkan 1.3, 12 GB+ RAM. Puesta en marcha de un juego nuevo: "días" |
| 3b | Alternativa Android si el celular no cumple: Eden Android con el parche de la fase 1 (falta permiso RECORD_AUDIO y backend de captura) | igual, con emulación (más lento) | 1 |
| 4 | App "micrófono por Wi-Fi" (Android) para la fase 2/3 | más jugadores | 2 |
| 5 | Switch 2: kaiHEN (CFW mínimo, exploit atado a PC). El juego real ya corre en Switch 2 por retrocompatibilidad; homebrew solo para herramientas propias recompiladas con libounce | — | opcional |

## Lo que descartamos (y por qué)
- **Reconstruir el juego en Unity a partir del 2019** (AssetRipper + C#): meses de trabajo, la interfaz sería la del
  2019, el `.bk2` no se lee sin licencia y `SGEWrapper.dll` es solo Windows. Lo guardamos solo como referencia de lectura.
- **Varios micros USB en un mismo Android**: Android no lo soporta de forma fiable (solo enruta el último USB);
  se resuelve con micros por Wi-Fi o una interfaz USB multicanal.
- **App del celular oficial en el 2026**: exige PlayFab + token de Nintendo; no vamos a saltarnos esa autenticación.

## Reglas del proyecto
- Nada del juego en git (`.gitignore`); trabajo pesado en disco (`~/letssing-port`), no en /tmp.
- Una tarea pesada a la vez, con `systemd-run --user -p MemoryMax=…` y perfil de energía *performance*.
- Emuladores: lanzar siempre en unidad systemd (fuga de ~10 GB del proceso nieto de Citron).
- Probar en hardware real antes de dar algo por bueno (lección INC-64 de Funkin).

## Avance 2026-12-01 (tarde)
- **Videos**: no hace falta MP4. Con el camino elegido corre el propio decodificador Bink del juego (emulador y peanuts-native).
  Auditoría de la biblioteca de canciones: 767 con video fuente, 63 solo con `.bk2` (oficiales); si algún día hiciera falta, RAD Video
  Tools convierte `.bk2`→MP4 en local, sin volver a descargar.
- **peanuts-native** (`third_party/peanuts-native`): micrófonos virtuales en `dm/host/hle_audin.c` (enchufe retrasado
  `DM_MIC_PLUG_DELAY`, fuentes `aaudio[:id]` / `tone:<hz>` / `none` por micro, `DM_MIC=<n>`), stubs viejos quitados de
  `hle_audio.c`, permiso RECORD_AUDIO (manifiesto + `Library.askMic`). Prueba `dm/host/tests/t_audin.c` en Linux: PASA
  (lista vacía y luego 2 micros; tono 440 → 439.5 Hz medidos; AAudio UNPROCESSED mono→estéreo; DM_MIC=0 como antes).
  Falta: perfil de Let's Sing, el dump (base/update/DLC con exefs+romfs, sin claves) y probar en un celular.
  Requisito oficial 12 GB de RAM; el Samsung A36 tiene 6 GB: solo se sabe probando.
- **Eden** (`third_party/eden`, espejo Codeberg; `git.eden-emu.dev` lo intercepta un Fortinet de la red): parche
  `patches/eden/0001-audin-plug-delay.patch` (`EDEN_AUDIN_PLUG_DELAY`, 5 s). Compila `eden-cli` sin Qt con
  `scripts/build_eden.sh` (unidad systemd `eden-build`, 6 GB); tzdb local de git.crueter.xyz (`YUZU_TZDB_PATH`).
- **Switch 2 (kaiHEN)**: imagen podman `ounce-devkit` (no se instala `[ounce]` en el devkitPro del sistema: OunceVK
  reemplaza switch-mesa y rompería Funkin/nsmbw de Switch 1). LÖVE 11.5-nx1 compilado para Switch 2
  (`~/switch-builds/switch2/src/love-nx/build_switch2.sh`): enlaza libounce + NVK + Zink. FlappyMonster: `make switch2`
  → `build/release/flappymonster-switch2.zip` (sin probar en consola). Pendiente: Funkin (lime/hxcpp) y nsmbw (deko3d →
  drako3d, en desarrollo).

## Avance 2026-12-01 (noche): Let's Sing 2026 en Android, verificado en el teléfono
Galaxy S24 Ultra (Snapdragon 8 Gen 3, Adreno 750, 12 GB, Android 17), peanuts-native 0.1.9 + perfil `0100EE4020D18000`
(`profiles/`, perfil provisional; 10 170 shaders, 11 396 módulos SPIR-V válidos) + `hle_audin.c`.
- Arranque: título, menús, lista de canciones con previsualización (Bink) y ficha de canción a 60 FPS; el juego usa ~1.1-1.5 GB.
- Driver del sistema (Qualcomm 762.1): se cierra a los ~10 s dentro de `libllvm-qgl.so` (compilador de shaders del driver).
  Turnip 27.0.0-R2 (StevenMXZ): sin cierres. Usar Turnip.
- Micrófono: con el enchufe retrasado a 30 s (5 s era antes de que el juego registre su callback) el juego abre `Mic1`
  (AAudio 48 kHz, preset UNPROCESSED) y la pantalla de jugadores muestra J1 "¡Canta ahora!".
  - Primer fallo corregido: el SDK rellena los AudioInBuffer con su propia función (+0x8 puntero, +0x10 capacidad,
    +0x18 tamaño); `ai_buf` usa ahora ese mismo diseño (prueba en `t_audin.c`).
  - Con la fuente `tone:262` el jugador 1 se asigna solo: cadena completa (audin → FMOD → detector del juego) comprobada.
  - Micrófono real: entrega 48 000 cuadros/s sin pérdidas; ruido de sala -52..-55 dBFS rms. Falta que una persona cante
    para confirmar la asignación y la puntuación; `DM_MIC_GAIN` (dB) queda en +12 para esa prueba.
  - Desde la v11.1.3 (31-12-2026) ya no se esperan los 30 s: quien llegaba antes a elegir jugadores no veía ningún micrófono.
    Se listan desde el principio y se levanta el aviso del propio juego (`OnRecordListChangedEventRaised`) cuando su gestor de
    micrófonos existe: en Switch 2 y Android lo hace `hle_audin.c` (clave `mic_change` del perfil); en PC, el mod (`MicList`).
- Pendiente: calibración de latencia, una canción completa con puntuación, varios micrófonos (USB / Wi-Fi), Samsung A36.

## Switch 2 (homebrew kaiHEN): builds
- FlappyMonster: `make switch2` / `make console` (Switch + Switch 2) — cambios listos en el repo, sin commit (pendiente de permiso).
- nsmbw: `switch/build_switch2.sh` + `cmake/nsmbw-switch2.cmake` + `cmake/pkgconfig-switch2/sdl2.pc` → `nsmbw/build-switch2/nsmbw.nro`
  (OpenGL por Zink sobre NVK; enlace verificado: EGL de OunceVK, libnx = libounce). El renderer deko3d experimental → drako3d: pendiente.
- Funkin: `~/switch-builds/switch2/build_funkin_switch2.sh` (copia Funkin-s2 + devkitPro superpuesto `~/switch-builds/switch2/devkitpro`).

## Varios micrófonos USB en Android (2026-12-01)
- Medido en el S24 Ultra con un hub y dos micrófonos USB (los de la Switch): Android expone **un solo** dispositivo de audio USB
  a la vez (`dumpsys audio`: al llegar el segundo, el primero pasa a UNAVAILABLE; UsbAlsaManager elige el último). La Switch tiene
  su propio driver de audio USB; Android no deja capturar dos micros USB por la vía normal.
- Hecho: el lanzador pasa `DM_MIC_DEVICES` (cada entrada USB/con cable que Android ve, o el micro del teléfono) y el host crea un
  micrófono virtual por entrada con su `AAudioStreamBuilder_setDeviceId` (prueba `t_audin`: 2 micros, Mic2 → dispositivo 23).
- Siguiente: driver propio de micrófonos USB (UAC1, como la Switch) por la API USB host de Android: `UsbManager` concede cada
  dispositivo, el fd pasa al host, libusb (`libusb_wrap_sys_device`) reclama la interfaz de audio, fija 48 kHz y lee por
  transferencias isócronas → una fuente `uac:<n>` por micrófono, sin pasar por el audio de Android. Así J1..J4 con un hub.

## Cantar a distancia (amiga en su casa) — diseño
Un solo juego corre (en el celular o la PC del anfitrión); cada cantante remoto es **un micrófono más**:
1. App "micrófono" (Android, y PC) captura la voz (con AGC) y la envía en paquetes Opus de 20 ms.
2. Relé en el servidor propio (como el de FlappyMonster): sala con código, el anfitrión y los cantantes se conectan por UDP;
   el servidor solo reenvía (NAT resuelto sin abrir puertos en casa).
3. En el anfitrión, fuente `net:<n>` en `hle_audin.c` (y un micrófono virtual de PipeWire en PC para cualquier emulador):
   búfer de jitter fijo, el juego ve J2/J3/J4 como micrófonos USB.
4. La cantante remota necesita ver la letra: vídeo del juego en baja resolución por el mismo servidor (o Moonlight/Sunshine).
5. El retraso de red (50-150 ms) es fijo por cantante: lo compensa la calibración de latencia por micrófono que el juego ya
   tiene (MicrophoneCalibrate). Misma app para micrófonos por Wi-Fi en la misma casa (sin servidor: descubrimiento en la LAN).

## Cuatro micrófonos USB en Android: conseguido (2026-12-01, noche)
- Controlador propio (UsbMics.java + hle_audin.c): cada adaptador UAC1 se lee por usbfs (isócrono), sin el audio de Android.
- Adaptadores SingStar (`1415:0000`, interruptor en modo SingStar): modo estéreo (alt 2) = sus dos entradas; el host lo divide en dos
  jugadores (automático para este modelo; `DM_MIC_UAC_SPLIT=1` para otros). Dos adaptadores = Mic1..Mic4. En modo PS/Wii/Xbox se
  presentan como Logitech `046d:0a03` mono y en el teléfono cada paquete falla (EPROTO), a cualquier frecuencia: usar modo SingStar.
- El juego limita a 2 micrófonos FMOD (`MaxMicrophones = 2`, main+0x4597460): parche del perfil `patches.py` → 4. Verificado: la
  pantalla de jugadores muestra J1..J4 con micrófono (antes J3/J4 "No se ha detectado ningún micrófono"). Estudio: 03_MOD_ESTEREO_DOS_MICROS.md.
- El jugador lo asigna el propio juego al primero que mantiene la nota (como en la Switch); Mic1..Mic4 son solo nombres internos.
- Límite medido (2026-12-01): en el Galaxy S24 Ultra, con el hub Huasheng 214b:7250 ("USB2.0 HUB", **Single TT**), solo una de las dos
  transmisiones isócronas USB funciona; la otra da EPROTO (-71) en cada paquete, en estéreo y en mono, tomando el dispositivo entero.
  El mismo hub con los mismos dos adaptadores en la laptop: el driver del kernel y `tools/uac_usbfs_test.c` (el mismo método usbfs de
  hle_audin.c) leen los dos a la vez sin errores (48 000 cuadros/s cada uno). Es el controlador USB del teléfono con un hub de un solo TT:
  probar un hub **multi-TT** (o adaptadores en puertos con TT propio).
