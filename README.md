# letssing-port: Let's Sing 2026 outside the Switch

Run **your own copy** of Let's Sing 2026 (Nintendo Switch, update v131072, with its DLC and the songs
added with the converter) on **Android**, **Linux PC** and **Windows PC**, with USB microphones (up to 4 players),
the device's own microphone, **phones as microphones** (CantaMic app) and **rooms to sing remotely**,
each player with their own copy of the game, in the style of Just Dance Now.

The game is not rebuilt: the original executable from your dump runs, with an emulator on PC and with
[peanuts-native](https://github.com/igawa6/peanuts-native) on Android. This repository only has patches,
scripts and documentation. **It contains nothing from the game and no keys**: each person needs their own copy of the game and the
keys of their console.

The documents in `docs/` are in Spanish, and so are the labels of the builder and the CantaMic app.

## Getting started

```
git clone --recursive https://github.com/leleletus/letssing-port
cd letssing-port
./constructor.sh
```

The **builder** (graphical interface) takes your dump (NSP) and your `prod.keys`, lets you choose the platforms (Switch,
Switch 2, Linux PC, Windows PC, Android, the CantaMic app, the room server), builds each package with the mod and tells you
where each thing goes, including your songs from the converter. Full guide: [`docs/CONSTRUCTOR.md`](docs/CONSTRUCTOR.md).
Daily use (rooms, microphones, phone): [`docs/GUIA_RAPIDA.md`](docs/GUIA_RAPIDA.md).

## Status (2026-12-09)

Tested on real devices: Switch (Atmosphère), Galaxy S24 Ultra, Linux PC and the Windows executable under Wine. Details,
cases and fixed bugs: [`docs/09_SALAS_PRUEBAS.md`](docs/09_SALAS_PRUEBAS.md).

| Platform | How it is installed | Status |
|---|---|---|
| Android | APK + game package with the mod | **Works with mod v10** (skip intro/ending, random, CantaMic, rooms, language): 60 FPS, rooms over the internet with the Switch, Feat. Your own songs in `/sdcard/LetsSingSongs/dlc3`. Low end (6 GB): `docs/06_ANDROID_GAMA_BAJA.md`, not tested on such a device |
| Linux PC | AppImage | **Works** with mod v10; rooms with Switch and Android (three consoles at once) |
| Windows PC | zip (`LetsSing.bat`) | **Built** (MSYS2 in a VM) and tested under Wine with the real GPU: it boots, own songs, rooms. A PC with real Windows is missing |
| Switch 1 | mod on the SD card | **Mod v10 works** on the console: everything above, rooms over the internet, shared pause |
| Switch 2 | kaiHEN (FW 23.0.1) | Built (fixed-hook variant); not tested |
| CantaMic app | APK (`mic/android/out/CantaMic.apk`, v2.3) | **Tested on a real phone**: game microphone and rooms through our own server |
| Room server | own server (systemd `lsroom`, `room/deploy/`) | **Installed**, TCP 47900 open on the router; 20 automated cases |

## What you need (all platforms)

1. Your game dump: base `0100EE4020D18000`, update **v131072** (version 0.2.0) and, if you have them, the DLC.
   With another update neither the patches nor the mod work.
2. `prod.keys` (and `title.keys`) from your console, so that the emulator or the importer can read the dump.
3. Microphones: the device's own, USB microphones or SingStar USB adapters (`1415:0000`) with the switch in
   **SingStar mode** (in PS/Wii/Xbox mode they appear as a Logitech mono microphone and do not work for two players).

## Android

Requirements: Android 13 or newer, Adreno GPU with Vulkan 1.3. Tested on a Galaxy S24 Ultra (12 GB). With 6 GB
(Samsung A36) it is not tested.

1. The builder (Android target) imports your dump into a `.nup`, translates the shaders, puts the mod in the package and
   generates the `LetsSing test` APK; **"Enviar al celular"** (Send to phone) installs it and copies everything over adb. By hand: `scripts/peanuts_apk.sh`,
   `scripts/peanuts_pack_mod_full.sh` and copy the `.nup` and the package to `/sdcard/Peanut Roms/Let's Sing 2026/`.
2. In the app, choose the **Turnip** driver (the stock Qualcomm driver crashes while compiling shaders).
3. Allow the microphone. USB microphones ask for permission one by one when you plug them in; they can be plugged in before or
   after opening the game.

**Planned:** an APK that imports the dump from the phone itself, without the PC.

## Linux PC

**Today (testing):** `scripts/build_lichii.sh` builds Lichii with the patches in `patches/lichii/` and
`scripts/lichii_play.sh` opens the game on the desktop. Keyboard: arrows = move, A = A, S = B, Q / W = ZL / ZR.

Microphones (`EDEN_MICS=auto`, what `lichii_play.sh` uses):
- Without USB microphones: one, the system's default input (the built-in microphone).
- Each USB microphone is a game microphone when plugged in, and a SingStar adapter is two (its left and
  right inputs). The built-in one is removed while there is any USB one.
- When you plug or unplug, the game sees the change in about 2 seconds, as on the console (in the middle of a song it pauses with
  "microphones disconnected").

You can also give a fixed list: `EDEN_MICS="SingStar@1:L;SingStar@1:R;SingStar@2:L;SingStar@2:R"` (part of the
input name, `@n` for the n-th one with that name, `:L` / `:R` for a single channel). An input that is not
connected is not announced to the game.

Language: the emulator's system is set to Spanish (the game does not include Latin American Spanish). The game stores its own
language in the save; if it was already in another one, change it in Options.

**AppImage:** `appimage/build.sh` → `appimage/out/LetsSing-PC-x86_64.AppImage` (115 MB; built on Ubuntu 24.04, works
on distributions with glibc 2.39 or newer). It is the Lichii graphical interface with the patches: automatic microphones
(`EDEN_MICS=auto`) and, the first time, it installs the mod in `~/.local/share/lichii/load/0100EE4020D18000/letssing_mod` (if you already
use Lichii, it shares its folder; if the AppImage's mod is newer, it updates it). Networking is left on by
default (Lichii comes in airplane mode), because the phone microphone and the rooms need it. Keys, firmware and
the game are added from the interface itself.

## Windows PC

`LetsSing-PC-Windows.zip`: unzip and open `LetsSing.bat`. It is built once on Windows 10/11 (or a
virtual machine) with the kit in [`windows/`](windows/): `scripts/kit_windows.sh` assembles it (Lichii already patched, time zone and
the mod) and `go.bat` installs MSYS2 UCRT64, builds and leaves `out/LetsSing-PC-Windows.zip` (that zip is `LS_WIN_ZIP`).
The builder does these steps by itself. Your own songs go in `user\load\0100EE4020D19003\canciones\romfs`.
Local test with the real GPU under Wine: `EMU=wine scripts/eden_letssing.sh` (uses `scripts/wine_eden.sh`).

## Microphones

| | Android | Linux PC | Windows PC | Switch 1 |
|---|---|---|---|---|
| Device microphone | yes | yes | planned | — |
| One USB microphone per player | yes, up to 4 | yes, up to 4 (in testing) | planned | yes, up to 4 (mod v6) |
| SingStar adapter = 2 players | **yes** | **yes** (in testing) | planned | **no**: the console mixes its two inputs |
| Two SingStar adapters = 4 players | with a **multi-TT** hub | yes (in testing) | planned | no |

- **The game assigns the players**, just as on the Switch: the first one to sing is player 1, the next one is 2.
- **One microphone per adapter:** the channel without a microphone stays silent and never takes a player.
- **Android and the hub:** with the current hub (`214b:7250`, single TT) the phone's USB controller only transmits
  one adapter at a time; on the laptop, the same hub with the same adapters works. A multi-TT USB hub is needed
  (many USB 3.0 hubs are: for example with VIA VL817 or Genesys GL3523 chips).
- By itself the game uses at most 2 microphones. The Android and PC patches, and the Switch mod, raise that
  limit to 4, the same number of slots the player selection has.

## Mods

| | Switch 1 | PC | Android |
|---|---|---|---|
| Skip intro and ending, random song, 4 microphones | yes | yes (the AppImage installs and updates it) | yes (fixed-hook variant inside the package) |
| Phone as game microphone and rooms | yes | yes | yes |
| Friends in the room as players (voice drawn and score), Classic and Feat | yes | yes | yes |
| Shared pause, room random, automatic reconnection, language choice (v10) | yes | yes | yes |

## Phone as a microphone (CantaMic)

The game already has its own phone-as-microphone system: it shows a code in the main menu (top
right, "Code appli") and receives the voice over the home network (`docs/05_COMPANION_RE.md`). That code came from an
official server; **with mod v8 the console itself generates the code** and CantaMic connects as a real game microphone:
the game assigns it a player and colour, asks for it when needed and scores it just like a USB microphone.

1. Install `CantaMic.apk` on the phone (`mic/android/build.sh`). Phone and console (or PC) on the same Wi-Fi.
2. Open the game up to the main menu. In CantaMic, **"Micrófono"** (Microphone) tab, **"Cantar"** (Sing): it finds the game by itself.
   If it does not find it, **"Elegir > Escribir el código del juego"** (Choose > Type the game code) with the number from the menu (for example `48-570`).
3. On the player selection screen, sing a long "aaa": the game assigns you the next player.

It works with the screen off (foreground service). For a PC without the mod or the test Android build there is still **receiver**
mode (`python3 mic/host/lsmic_host.py` on the PC; on Android it already comes in the game): CantaMic uses it if it does not
find the game microphone.

## Singing remotely (rooms)

Each person sings at home with **their own copy** of the game (Switch, PC or Android with mod v10), the same song
at the same time.

1. One person opens CantaMic, **"Sala"** (Room) tab, **"Crear sala"** (Create room): they get a 4-letter code (for example `K7P2`) and share it.
2. The others, **"Unirme"** (Join) with that code.
3. Each person's app finds their console on their home Wi-Fi and passes the room to it (nothing has to be typed on the
   console). If there are several, **"Vincular"** (Link) lets you choose.
4. Whoever created the room opens a song in their game: it is the room's song. The others open the same one; whoever opens another
   sings alone.
5. Each game waits on the player selection screen. When everyone is ready, the host presses **"¡Empezar ahora!"** (Start now!) in the
   app (or ZL+ZR on the console): there is a 3-second countdown and the song starts at the same time in every house.
6. **Your friends appear in your game as one more player** (mod v9): on the player selection screen, after
   the people at your home have sung, they join by themselves after 4 seconds (or with ZL+ZR, or **"Sumar amigos al juego"** (Add friends to the game) in the app); you accept
   their avatar with A. During the song you see their voice line and their real score, and in the results their medal. In Feat
   everyone shares the room's numbering (whoever created it is player 1 in every house).
7. The app also shows each player's score live and, at the end, the podium.

Server: `room/lsroom_server.py` (TCP 47900, no dependencies). Protocol and details: `docs/04_MODO_DUO.md`.

## Pending

1. A real session with friends from another house and another internet provider.
2. Switch 2 (kaiHEN), Windows on a real PC, 6 GB Android, USB microphones again (and a multi-TT hub on Android).
3. HOME on the Switch freezes the game before the shared pause reaches the others (see `docs/09_SALAS_PRUEBAS.md`).
4. An Android APK that imports the dump without the PC.

Tests on real devices: `scripts/prueba_sala.sh` (room with Switch + phone with simulated microphones),
`scripts/pc_a_sala.sh` (the PC in the room), `scripts/resistencia.sh`, `scripts/grabar.sh`, `scripts/vigilar.sh`.
Third-party patches: [`patches/README.md`](patches/README.md).

## Local configuration (`config.env`)

No script carries addresses or paths of a particular home. What changes from one machine to another is read, in this order,
from an environment variable, from `config.env` (a copy of [`config.env.example`](config.env.example); it is in `.gitignore`,
never uploaded) or **discovered on the home network**; otherwise the default value is used:

- The Switch and the games with the mod answer `LSLINK1 FIND` (UDP 47810). If the game is closed, the Switch is
  found through sys-botbase (TCP 6000).
- The phone is taken from `adb devices` (or from the wireless debugging announcement).
- The room server for tests is this PC.

```
python3 scripts/lsconf.py descubrir            # what it finds on your network
python3 scripts/lsconf.py descubrir --guardar  # and writes it to config.env
python3 scripts/lsconf.py ver                  # the full configuration and where each value comes from
```

Shell scripts load it with `. scripts/lsenv.sh` (and `ls_need LS_SWITCH_IP ...` for what is discovered); the
Python ones with `import lsconf`. The server CantaMic ships with by default is `LS_APP_SERVER` (set at build time; if empty,
each user types it in Settings).

## Building

Everything third party (Lichii, peanuts-native, time zone) is downloaded into `third_party/` with
`scripts/preparar_dependencias.sh`, at the tested commits and with our patches. The mod is the submodule
`mods/skip_intro` ([letssing2026-skip-intro](https://github.com/leleletus/letssing2026-skip-intro)).

| What | Script | Notes |
|---|---|---|
| Everything, with an interface | `./constructor.sh` | `docs/CONSTRUCTOR.md` |
| Third-party dependencies | `scripts/preparar_dependencias.sh [pc\|android]` | can be repeated |
| Windows kit | `scripts/kit_windows.sh` | then `go.bat` on Windows |
| Lichii (PC) with the microphone patch | `scripts/build_lichii.sh` | `patches/lichii/`; about 9 GB of RAM with 6 threads |
| Android APK | `scripts/peanuts_apk.sh` | `patches/peanuts-native/`; game profile in `profiles/` |
| Shader package for Android | `scripts/peanuts_pack.sh` | needs the game's `.nup` |
| Switch mod | repository `letssing2026-skip-intro` | `./build.sh` |
| PC AppImage | `appimage/build.sh` | podman with Ubuntu 24.04 |
| CantaMic | `mic/android/build.sh` | without Gradle: aapt2, javac, d8 from the SDK |
| Room server | `room/lsroom_server.py` | Python 3 without dependencies; tests: `room/test_room.py` |

Unattended tests in Lichii: `scripts/test_companion.sh` (game microphone with a simulated phone),
`scripts/test_sala.sh` (full room: phone, console, simulated friend), `scripts/test_hotplug.sh`.

Documentation (in Spanish): `docs/CONSTRUCTOR.md` (builder), `docs/GUIA_RAPIDA.md` (usage), `docs/00_PLAN.md` (plan and progress), `docs/01_HALLAZGOS_RE.md` (how the game handles the
microphones), `docs/03_MOD_ESTEREO_DOS_MICROS.md` (SingStar adapter and microphone limit), `docs/04_MODO_DUO.md`
(rooms), `docs/05_COMPANION_RE.md` (the game's phone microphone), `docs/06_ANDROID_GAMA_BAJA.md` (6 GB devices).

---

[Leer en español](README.es.md)
