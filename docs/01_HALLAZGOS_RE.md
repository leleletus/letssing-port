# 01 · Hallazgos de ingeniería inversa (2026-12-01)

Uso personal. El código y los datos de los juegos **no se versionan** (ver `.gitignore`): aquí solo van notas,
direcciones y herramientas propias.

## Las dos fuentes

| | Let's Sing 2019 (Steam, PC) | Let's Sing 2026 (Switch) |
|---|---|---|
| Ruta | `~/.local/share/Steam/steamapps/common/Let's Sing 2019/` (buildid 20480925) | `$LS_GAME_DIR` (base + update v131072 + DLC) |
| Motor | Unity **2017.4.18f1, Mono** → C# casi original con ILSpy | Unity IL2CPP (metadata v31) → solo nombres/firmas (dump.cs) + ensamblador aarch64 |
| Descompilado | `re/pc2019/decomp/` (1973 .cs, `ilspycmd -p`) | `extraido/il2cpp_dump/dump.cs`, `herramientas_analisis/il2cpp_work/` |
| Audio | FMOD Studio (`fmodstudio.dll`), banco `Master Bank.bank` | FMOD (salida `fmod_output_nnaudio.cpp`, estática en `main`) |
| Canto | `SGEWrapper.dll` nativo (Voxler "Singing Game Engine": `CurveScorer`, `GlobalScorer`, `MicSynchronizer`, driver DirectSound propio) | SGE estático; **solo detector**: `SGEInit(nbPlayers)`, `SGESetUserSamples`, `SGEGetPitch/Energy/Quality`. La puntuación está en C# (`SkilledScore`, `ScoreInGame*`) |
| Canciones | `Resources/Songs/vxla/<Id>` y `vxla_duet/<Id>_duet` (TextAsset), `StreamingAssets/Songs/{audio,audio_instru,audio_preview}/<Id>.ogg`, `videos/<Id>.mp4`, `Songs.tsv`/`SongsDLC.tsv` | RomFS + DLC: `songs_xx.json`, `<id>.vxla`, `<id>.ogg`, `<id>_preview.ogg`, `<id>.bk2` (Bink 2), `vxla_feat/`, `beats/` |
| Celular como micro | `NetworkController` + `MicrophoneMobile` | `LiteNetNetworkController` + `LiteNetMobile` (LiteNetLib), login PlayFab/NSA |
| Plataformas en el código | Win, PS4 (`SonyNP`), Switch (`NintendoSDKPlugin`), móvil (`MicrophoneMobile`) | Switch |

El **VXLA es el mismo formato** (XML "Voxler Annotation Library" 2.0: capas `structure`, `shortversion`, `lyrics`,
`lyrics_cut`, `pages`, `notes`, `notes_golden`; dúo con `lyrics2`, `pages2`, `notes2`) que ya genera
el conversor ultrastar2singIt (`UltrastarToSingit.py`, `OfficialVxla.py`). 77 vxla del 2019 extraídos con
`tools/pc2019_extract_textassets.py` (UnityPy del venv del conversor).

Diferencias de contenido para un port: el 2019 usa **MP4** (Unity VideoPlayer); 2024-2026 usan **BK2** (Bink 2,
sin decodificador libre conocido: FFmpeg solo hace Bink 1). El conversor sabe sacar MP4 (ediciones XML 2018-2023),
así que la biblioteca puede tener MP4 además de BK2 sin tocar la caché `.bk2`.

## Micrófono: cómo lo hace el juego (igual en 2019 y 2026)

`MicrophoneManager(LetsSing)`:
1. `InitVx` registra `OnRecordListChanged` en FMOD (`SYSTEM_CALLBACK_TYPE.RECORDLISTCHANGED = 0x1000`).
2. Ese callback **solo** pone un indicador estático (`OnRecordListChangedEventRaised`, 2026 RVA `0x45974D0`).
3. `LateUpdate` (`0x4599AC0`) ve el indicador y llama a `OnRecordListChangedImpl` (`0x45978E0`), que recorre
   `getRecordNumDrivers` / `getRecordDriverInfo` y, por cada driver CONNECTED nuevo, `CreateFmodMicrophone`
   (`0x4598270`). **No hay otra llamada a `CreateFmodMicrophone`.**
4. `MicrophoneFmod.Start` → `recordStart` (bucle), `Update` lee PCM16, mezcla a mono, calcula energía y se lo pasa a
   SGE (`setUserSamples`). Hasta 4 micros FMOD + celulares.

FMOD para Switch (`fmod_output_nnaudio.cpp`, en `main`):
- `getRecordNumDrivers` (`0x95f2c0`): `nn::audio::ListAudioIns(buf, 4)` (stub PLT `0x1f8c230`); guarda el número
  y marca *cambio* solo si **el número** difiere del anterior. Sin filtro por nombre.
- `getRecordDriverInfo` (`0x95f370`): nombre = el de `AudioInInfo`, GUID = FNV-1a del nombre, **48000 Hz, estéreo, 2 canales**.
- `recordStart` (`0x95f430`): `OpenAudioIn(nombre, rate)` y exige `GetAudioInSampleRate == 48000`,
  `GetAudioInChannelCount == 2`, `GetAudioInSampleFormat == 2 (PCM16)`; si no, error 0x1c. Luego 4 búferes y `StartAudioIn`.

### Por qué en Citron no hay micrófono (2026-11-02)
El juego sondeaba `ListAudioInsAutoFiltered` cada segundo y nunca llamaba a `OpenAudioIn`. Con lo anterior:
el emulador devuelve siempre **la misma cantidad** de dispositivos → FMOD nunca dispara `RECORDLISTCHANGED` →
el juego nunca crea el micrófono. (Pendiente confirmar qué número devuelve Citron/Eden: 0 o 1.)

Arreglos posibles:
- **Emulador**: anunciar 0 dispositivos al principio y 1..N unos segundos después (o con una tecla "enchufar micro"),
  y que `OpenAudioIn` entregue 48 kHz/2 canales/PCM16. Mapear cada micro del host (laptop, USB) a un AudioIn.
- **Mod exlaunch** (la base es el mod skip-intro, `mods/skip_intro`): poner el indicador en `true`
  al arrancar / al entrar en la asignación de micros. Inocuo en consola (`FmodExists` evita duplicados).
  Requiere igualmente que el emulador soporte `OpenAudioIn` con ese formato.

## Herramientas propias (en `tools/`)
- `pc2019_extract_textassets.py` – TextAssets (vxla) del 2019.
- `nso_imports.py` – imports PLT/GOT de un NSO descomprimido (`main.raw`), p. ej. `'AudioIn'`.
- `dis_annot.py` – desensamblado de un rango con cadenas anotadas.
- Reutilizadas: `il2cpp_work/xrefs.py`, `dis2.py`, `got.py` (ejecutarlas sin `-I`, importan `got`).

## Eden (master f18b1cb, 2026-11-30) no arranca Let's Sing 2026 (2026-12-01)
Prueba aislada (`scripts/eden_letssing.sh`: KWin virtual, config/datos en `eden-test/`, firmware 22.5.0 copiado,
update + DLC por `EDEN_EXTERNAL_CONTENT`): el juego carga update v0.2.0 y a los **2 s** se queda en bucle; nunca llega a
FMOD ni a `audin`.
- El hilo principal gira en `main+0xb2c560` (búsqueda en una tabla de páginas de 256 KB: gestor de memoria / GC de Unity),
  llamado desde `main+0xb28f3c`; los demás hilos esperan. Log: cientos de miles de `HW.Memory Unmapped @ 0x10_8a…`
  (lecturas de 40 bytes) y la memoria anónima de Eden crece ~100 MB/s (con tope de 10 GB, systemd lo corta).
- `main.npdm`: system resource size 0x1000000 → `IsVirtualAddressMemoryEnabled` → el asignador de Unity reserva regiones
  de direcciones en la región alias y las mapea (`MapPhysicalMemory`). Sospecha: Eden no mapea/consulta bien esas
  regiones (ver peanuts-native `docs/reference/memory.md`, que documenta lo mismo en otros Unity).
- memory_layout 4 GB/6 GB/12 GB y CPU precisa no lo arreglan. El Citron nightly 308bc267c sí llegó al menú el 2026-11-02.
- Bug aparte de Eden: `eden-cli -d` declara `debug` sin argumento pero hace `atoi(optarg)` → se cae. Usar
  `use_gdbstub=true` en la config. Las direcciones bajo gdb cambian por ASLR; `PC - primera parada` es estable.
