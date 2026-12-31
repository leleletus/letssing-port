# letssing-port: Let's Sing 2026 outside the Switch

Run **your own copy** of Let's Sing 2026 (Nintendo Switch, update v131072, with its DLC and the songs
added with the converter) on **Android**, **Linux PC**, **Windows PC** and **Nintendo Switch 2** (as a homebrew app), with USB microphones (up to 4 players),
the device's own microphone, **phones as microphones** (CantaMic app) and **rooms to sing remotely**,
each player with their own copy of the game, in the style of Just Dance Now.

The game is not rebuilt: the original executable from your dump runs, with an emulator on PC and with
[peanuts-native](https://github.com/igawa6/peanuts-native) on Android and Switch 2. This repository only has patches,
scripts and documentation. **It contains nothing from the game and no keys**: each person needs their own copy of the game and the
keys of their console.

The documents in `docs/` are in Spanish, and so are the labels of the builder and the CantaMic app.

## Getting started

```
git clone --recursive https://github.com/leleletus/letssing-port
cd letssing-port
./constructor.sh
```

Or download [`LetsSing-Builder.sh`](https://github.com/leleletus/letssing-port/releases/latest/download/LetsSing-Builder.sh) and run `bash LetsSing-Builder.sh`: it does
the same and updates the builder each time. Step by step: [`docs/GAME_FILES.md`](docs/GAME_FILES.md).

**Downloads:** the [releases](https://github.com/leleletus/letssing-port/releases) have the programs already built (Switch 2 app,
Android app, Linux AppImage, Windows zip and the CantaMic phone app). None of them has the game inside: the Switch 2 and Android
apps also need the game folder that the builder makes from your dump, and the PC versions read your dump directly.

The **builder** (graphical interface) takes your dump (NSP) and your `prod.keys`, lets you choose the platforms (Switch,
Switch 2, Linux PC, Windows PC, Android, the CantaMic app, the room server), builds each package with the mod and tells you
where each thing goes, including your songs from the converter. Full guide: [`docs/CONSTRUCTOR.md`](docs/CONSTRUCTOR.md).
Daily use (rooms, microphones, phone): [`docs/GUIA_RAPIDA.md`](docs/GUIA_RAPIDA.md).

## Status (2026-12-31)

Tested on real devices: Switch (Atmosphère), Switch 2 (kaiHEN), Galaxy S24 Ultra, Linux PC and the Windows executable under Wine.
Details, cases and fixed bugs: [`docs/09_SALAS_PRUEBAS.md`](docs/09_SALAS_PRUEBAS.md).

| Platform | How it is installed | Status |
|---|---|---|
| Switch 2 (app) | `LetsSing-Peanuts.nro` + game folder on the SD card; kaiHEN, firmware 23.0.1 only | **Works**: about 60 FPS, songs with video, your own songs, CantaMic, rooms. Opens from Switch 2 games and from Switch 1 games ([details](#switch-2)) |
| Switch 1 | mod on the SD card (Atmosphère) | **Works** with mod v11: rooms over the internet, shared pause, offline mode |
| Android | APK + game package with the mod | **Works** (tested with mod v10): 60 FPS, rooms over the internet with the Switch, Feat. Your own songs in `/sdcard/LetsSingSongs/dlc3`. Low end (6 GB): `docs/06_ANDROID_GAMA_BAJA.md`, not tested on such a device |
| Linux PC | AppImage | **Works** (tested with mod v10); rooms with Switch and Android (three consoles at once) |
| Windows PC | zip (`LetsSing.bat`) | **Built** (MSYS2 in a VM) and tested only under Wine with the real GPU: it boots, own songs, rooms. A PC with real Windows is missing |
| CantaMic app | APK (v2.4) | **Tested on a real phone** (v2.3): game microphone and rooms. v2.4 only changes how the public server is shown |
| Room server | own server (systemd `lsroom`, `room/deploy/`) | **Works**, TCP 47900; 23 automated cases |

The current packages carry mod v11. It was tested on the Switch 1 and the Switch 2; on Android and PC the last full test was with v10.

## Automatic updates

From **v11.1.0** on, every app looks for a new version when it opens, asks you, downloads it, checks its SHA-256 and installs it.
Without a connection nothing changes: the app opens as usual.

| App | What happens when you accept | Your data |
|---|---|---|
| Switch 2 (`LetsSing-Peanuts.nro`) | it replaces the NRO on the SD; if a release also changes the mod, its notes say so and `game/pack` must be rebuilt | `game` and `user` are not touched |
| Android (game) and CantaMic | Android asks you to confirm the installation (the first time, also to allow installs from that app) | kept |
| Linux (AppImage) | it replaces the AppImage file and opens the new one | kept in `~/.local/share/lichii` |
| Windows (`LetsSing.bat`) | it copies the new files over the folder | `user` is kept; only the mod inside it changes |

- **Coming from v11.0.0 or earlier,** download the latest version by hand once; after that it is automatic.
- **Switch 2 with v11.1.0:** update it by hand with the console offline. That version opened a screen of its own before the game when online, which was never tested on a console.
  Delete the old `peanuts.nro` too: the homebrew menu shows only one app per folder, and that name goes first.
- The check only asks GitHub for the latest release of this repository. It sends no data about you or your games.
- To turn it off: `HZ_UPDATE=0` in `env.txt` (Switch 2), `LETSSING_UPDATE=0` (Linux), or delete `update.txt` (Windows).
- If you build the apps yourself they do not check, unless you set `LS_APP_UPDATE_REPO` in `config.env`.

## What you need (all platforms)

1. Your game dump: base `0100EE4020D18000`, update **v131072** (version 0.2.0) and, if you have them, the DLC.
   With another update neither the patches nor the mod work.
2. `prod.keys` (and `title.keys`) from your console, so that the emulator or the importer can read the dump.
3. Microphones: the device's own, USB microphones or SingStar USB adapters (`1415:0000`) with the switch in
   **SingStar mode** (in PS/Wii/Xbox mode they appear as a Logitech mono microphone and do not work for two players).

## Switch 2

The game runs as a homebrew app, with no emulator: its own code, rewritten on your PC by peanuts-native, over Vulkan
([OunceVK](https://github.com/ouncebrew)). It needs [kaiHEN](https://github.com/ouncebrew/kaiHEN), which only exists for **firmware 23.0.1**.

1. In the builder, choose **Switch 2 (NRO homebrew)**. It makes `2_Switch2_NRO/switch/peanuts/` from your dump: the app (`LetsSing-Peanuts.nro`),
   the settings (`env.txt`), your game with its DLC (`game/aoc/3.nup`) and its translated code and shaders (`game/pack`). About 4 GB.
2. Copy the `switch` folder to the root of the SD card.
3. On the HOME menu, hold **R** and press **A** on any 64-bit game, without letting go of R until the homebrew menu shows. Open
   **Let's Sing (peanuts)**. Leave with **HOME**.

- **Which game opens the homebrew menu:** any 64-bit game, from Switch 2 or Switch 1. The app measures the memory it gets and adapts,
  also when the game leaves no reserved system memory. 32-bit games do not work.

  | Game that opens the menu | Console it is for | Memory | Result |
  |---|---|---|---|
  | Nintendo Switch Sports Resort | Switch 2 | about 9 GB, with reserved system memory | **Works** (tested with an earlier build) |
  | Mario Kart 8 Deluxe, **with its update 4.0 or later** | Switch 1 | about 6.8 GB, **no reserved system memory** | **Works**, about 60 FPS |
  | Minecraft | Switch 1 | about 6.8 GB, 16 MB reserved | Not tested with this version |

  **Mario Kart 8 Deluxe needs its update installed:** the update is what turns it into a 64-bit game. Up to version 3.0.3 it is 32-bit and does not work.
- **To update,** replace only `LetsSing-Peanuts.nro` with the one from the new [release](https://github.com/leleletus/letssing-port/releases):
  the game, your save and your settings stay. If a release brings a new version of the mod, its notes say so, and `game/pack` has to
  be built and copied again too.
- **Your own songs:** the contents of the converter's `romfs` folder go in `switch/peanuts/game/aoc3_overlay`.
- **Performance panel** (for development, hidden): hold **+** and **−** for 1.5 seconds to show or hide it.

**Known limit: one physical microphone at a time.** The console gives the app a single input: the built-in microphone, the headset
jack, or the last USB microphone connected. For more players use **phones with CantaMic** (up to 4) or a **room**.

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

| | Android | Linux PC | Windows PC | Switch 1 | Switch 2 (app) |
|---|---|---|---|---|---|
| Phones with CantaMic | yes | yes | yes | yes | yes |
| Device microphone | yes | yes | planned | — | yes (built-in or headset jack) |
| One USB microphone per player | yes, up to 4 | yes, up to 4 (in testing) | planned | yes, up to 4 | **no: one physical microphone at a time**, the last one connected |
| SingStar adapter = 2 players | **yes** | **yes** (in testing) | planned | **no**: the console mixes its two inputs | no |
| Two SingStar adapters = 4 players | with a **multi-TT** hub | yes (in testing) | planned | no | no |

- **The game assigns the players**, just as on the Switch: the first one to sing is player 1, the next one is 2.
- **One microphone per adapter:** the channel without a microphone stays silent and never takes a player.
- **Android and the hub:** with the current hub (`214b:7250`, single TT) the phone's USB controller only transmits
  one adapter at a time; on the laptop, the same hub with the same adapters works. A multi-TT USB hub is needed
  (many USB 3.0 hubs are: for example with VIA VL817 or Genesys GL3523 chips).
- By itself the game uses at most 2 microphones. The Android and PC patches, and the Switch mod, raise that
  limit to 4, the same number of slots the player selection has.

## Mods

| | Switch 1 | Switch 2 (app) | PC | Android |
|---|---|---|---|---|
| Skip intro and ending, random song | yes | yes (inside the package) | yes (the AppImage installs and updates it) | yes (inside the package) |
| Phone as game microphone and rooms | yes | yes | yes | yes |
| Friends in the room as players (voice drawn and score), Classic and Feat | yes | yes | yes | yes |
| Shared pause, room random, automatic reconnection, language choice (v10) | yes | yes | yes | yes |
| Random song in shuffle mode and offline mode (v11) | yes | yes | yes | yes |

## Phone as a microphone (CantaMic)

The game already has its own phone-as-microphone system: it shows a code in the main menu (top
right, "Code appli") and receives the voice over the home network (`docs/05_COMPANION_RE.md`). That code came from an
official server; **with mod v8 the console itself generates the code** and CantaMic connects as a real game microphone:
the game assigns it a player and colour, asks for it when needed and scores it just like a USB microphone.

1. Install `CantaMic.apk` on the phone (from the [releases](https://github.com/leleletus/letssing-port/releases), or `mic/android/build.sh`). Phone and console (or PC) on the same Wi-Fi.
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

The CantaMic of the releases uses the project's **public server** ("Servidor público"): nothing has to be typed. It is one small home server,
so it may be down at times. A group can also host its own (the builder makes the package) and type its address in **"Ajustes"** (Settings).
The server passes on the room's names, songs, scores and pitch, never the recorded voice. It keeps
an activity log: names, room codes, song titles and connection addresses.

Server: `room/lsroom_server.py` (TCP 47900, no dependencies). Protocol and details: `docs/04_MODO_DUO.md`.

## Pending

1. Switch 2: more than one physical microphone; Minecraft as the game that opens the homebrew menu.
2. A real session with friends from another house and another internet provider.
3. Windows on a real PC, 6 GB Android, USB microphones again (and a multi-TT hub on Android).
4. HOME on the Switch freezes the game before the shared pause reaches the others (see `docs/09_SALAS_PRUEBAS.md`).
5. An Android APK that imports the dump without the PC.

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
Python ones with `import lsconf`. The server that CantaMic uses by default is `LS_APP_SERVER` (set at build time and never shown in the app; if empty,
each user types it in Settings).

## Building

Everything third party (Lichii, peanuts-native, time zone) is downloaded into `third_party/` with
`scripts/preparar_dependencias.sh`, at the tested commits and with our patches. The mod is the submodule
`mods/skip_intro` ([letssing2026-skip-intro](https://github.com/leleletus/letssing2026-skip-intro)).

| What | Script | Notes |
|---|---|---|
| Everything, with an interface | `./constructor.sh` | `docs/CONSTRUCTOR.md` |
| Third-party dependencies | `scripts/preparar_dependencias.sh [pc\|android\|switch2]` | can be repeated |
| Windows kit | `scripts/kit_windows.sh` | then `go.bat` on Windows |
| Lichii (PC) with the microphone patch | `scripts/build_lichii.sh` | `patches/lichii/`; about 9 GB of RAM with 6 threads |
| Switch 2 app (NRO) | `switch2/build.sh` in `third_party/peanuts-switch2-src` | `patches/peanuts-switch2/`; podman with the ounce-devkit image; settings in `profiles/switch2-nro/` |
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

## Credits

This project stands on the work of many people. Thank you all.

| Work | By | Licence | Used for |
|---|---|---|---|
| [peanuts-native](https://github.com/igawa6/peanuts-native) | igawa6 and its [contributors](https://github.com/igawa6/peanuts-native#credits-and-license) | GPL-3.0-or-later (MIT at the commit the Android patch starts from, with GPL parts) | runs the game on Android and Switch 2 |
| [Banana Native](https://git.eden-emu.dev/moceure/BananaNative) | moceure | see its repository | peanuts-native is based on it |
| [nxnative](https://github.com/seedds/nxnative) | seedds | MIT | the origin of both |
| [Lichii](https://github.com/zortos293/Lichii), with [Eden](https://git.eden-emu.dev/eden-emu/eden), Eglantine, yuzu and Sudachi before it | zortos293 and the authors of each one | GPL-3.0-or-later | the emulator of the PC versions |
| [libounce, OunceVK, kaiHEN and ounce-devkit](https://github.com/ouncebrew) | ouncebrew | ISC (libounce), GPL-2.0 (kaiHEN), MIT (ounce-devkit) | homebrew and Vulkan on Switch 2 (OunceVK is based on Mesa's NVK) |
| [libnx](https://github.com/switchbrew/libnx) and [devkitPro](https://devkitpro.org) | switchbrew, devkitPro | ISC and others | Switch tools and libraries |
| [exlaunch](https://github.com/shadowninja108/exlaunch) | shadowninja108 | GPL-2.0 | the mod's base |
| [Atmosphère](https://github.com/Atmosphere-NX/Atmosphere) | Atmosphère-NX | GPL-2.0 | loads the mod on Switch 1 |
| [ultrastar2singIt](https://github.com/ratnapatka/ultrastar2singIt) | ratnapatka | see its repository | the song converter is a fork of it |
| [Ryujinx](https://github.com/Ryubing/Ryujinx) (shader translator) | Ryujinx Team and contributors | MIT | translates the shaders, inside peanuts-native |
| [tzdb_to_nx](https://git.crueter.xyz/misc/tzdb_to_nx) | crueter | see its repository | time zone data for the PC versions |
| [Mesa](https://mesa3d.org) (Turnip, NVK) | Mesa contributors | MIT | graphics drivers |
| dav1d, libvpx, zstd, stb, FidelityFX FSR, libadrenotools, Noto Sans | VideoLAN, WebM, Meta, Sean Barrett, AMD, bylaws, Google | BSD, MIT, public domain, OFL | inside the programs above |

peanuts-native also carries work from nx2android, Mistel, Eden Duo, lsfg-vk, ooz, Hokkaido, Anka Native and others: its `README.md` and
`android/NOTICE.md` name each one. If your work is here and its credit is missing or wrong, open an issue and it will be fixed.

**Licences.** The programs in the releases are GPL-3.0-or-later as a whole (Switch 2 and Android apps, Linux and Windows versions). Their
source is the public repository of each one at the commit named in `scripts/preparar_dependencias.sh`, plus the patches in
[`patches/`](patches/README.md). The patches keep the licence of the project they change, and the mod is GPL-2.0.

Let's Sing is a trademark of its owners, and Nintendo Switch is a trademark of Nintendo. This project has no relation with them, and has
no game files or keys.

---

[Leer en español](README.es.md)
