# 02 · Investigación externa (2026-12-01, solo lectura web; nada descargado)

## peanuts-native — https://github.com/igawa6/peanuts-native
App Android que ejecuta juegos de Switch 1 **nativamente**: reescribe el código ARM64 del juego para la CPU del
celular, NVN→Vulkan, shaders traducidos en un "Build" en el teléfono (5-40 min). Fork de Banana Native (nxnative).
Servicios del sistema en `dm/host/hle_*.c`; perfiles por juego en `dm/games/<titleID>` (juego nuevo: "días",
`peanuts/docs/NEW-GAME.md`). v0.1.9, 87 juegos. Requisitos: Android 13+, Adreno con Vulkan 1.3, 12 GB+ RAM,
tus claves/firmware/dump. Unity IL2CPP + FMOD + Bink 2 probado (Viewfinder, `dm/games/0100F9D023176000`).
**Micro: no** (`hle_audio.c`: `ListAudioIns` sin dispositivos, `OpenAudioIn` falla). Licencia inconsistente (GPL-3/MIT).

## REA — https://github.com/morluto/rea
MCP/CLI de ingeniería inversa para agentes (Ghidra/IDA/Hopper, .NET, Android). Ya diagnosticado en
el informe de `rea doctor` (Ghidra 12.1.4 OK; hay que rehacer `rea setup`). Para aarch64 cambiar
`REA_GHIDRA_LANGUAGE_ID` (el de nsmbw es PowerPC). Ojo: hay repos imitadores.

## Emuladores
- **Eden**: vivo; fuente https://git.eden-emu.dev/eden-emu/eden (copia: codeberg.org/Lost-Saint/eden). `audin`
  implementado; `GetDeviceNames` devuelve **siempre 1 dispositivo "Uac"** → el número nunca cambia → el juego no crea
  micro (coincide con 01). Android: SDL3 con openslES y sin permiso RECORD_AUDIO.
- Citron / Citron Neo: retirados de GitHub por DMCA (2026-11-12). Sudachi abandonado. Ryujinx: sin micro.
- Ningún informe de Let's Sing / karaoke con micro en emulador.

## Switch 2: kaiHEN — https://github.com/ouncebrew/kaihen
CFW mínimo + hbmenu (R al lanzar un juego), LayeredFS. Exploit ns2jb atado a PC. Homebrew de Switch 1 hay que
**recompilarlo** con libounce (compatible con libnx; trae `audin`, pero un juego nativo de Switch 2 usa aud:u).

## UltraStar Play — https://github.com/UltraStar-Deluxe/Play
Karaoke libre (Unity) con app Companion (celular = micro por Wi-Fi). Multi-micro solo en escritorio (PortAudio).
Formato UltraStar .txt + mp4/webm. Plan B si todo lo demás falla (tu biblioteca USDB ya está en ese formato).

## Android y varios micros USB
No fiable en Android de serie (solo el último USB enchufado). Alternativas: interfaz USB multicanal o micros por Wi-Fi.

## Bink 2
FFmpeg oficial: no. **librempeg** (fork GPLv3) tiene `bink2.c` activo (nov 2026), sin verificar con los `.bk2` de
Let's Sing. RAD: SDK solo con licencia; RAD Video Tools gratis (ya lo usa el conversor bajo Wine).
