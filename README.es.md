[English version](README.md)

# letssing-port: Let's Sing 2026 fuera de la Switch

Ejecutar **tu propia copia** de Let's Sing 2026 (Nintendo Switch, actualización v131072, con sus DLC y las canciones
añadidas con el conversor) en **Android**, **PC Linux**, **PC Windows** y **Nintendo Switch 2** (como app homebrew), con micrófonos USB (hasta 4 jugadores),
el micrófono del propio equipo, **celulares como micrófono** (app CantaMic) y **salas para cantar a distancia**,
cada uno con su copia del juego, al estilo Just Dance Now.

No se reconstruye el juego: corre el ejecutable original de tu volcado, con un emulador en PC y con
[peanuts-native](https://github.com/igawa6/peanuts-native) en Android y Switch 2. Este repositorio solo tiene parches,
scripts y documentación. **No contiene nada del juego ni claves**: cada persona necesita su copia del juego y las
claves de su consola.

## Cómo empezar

```
git clone --recursive https://github.com/leleletus/letssing-port
cd letssing-port
./constructor.sh
```

O descarga [`LetsSing-Builder.sh`](https://github.com/leleletus/letssing-port/releases/latest/download/LetsSing-Builder.sh) y ejecuta `bash LetsSing-Builder.sh`: hace
lo mismo y actualiza el constructor cada vez. Paso a paso: [`docs/GAME_FILES.md`](docs/GAME_FILES.md#español).

**Descargas:** en las [versiones publicadas](https://github.com/leleletus/letssing-port/releases) están los programas ya compilados (app de
Switch 2, app de Android, AppImage de Linux, zip de Windows y la app CantaMic para el celular). Ninguno lleva el juego dentro: las apps
de Switch 2 y de Android necesitan además la carpeta del juego que el constructor hace con tu volcado, y las de PC leen tu volcado directamente.

El **constructor** (interfaz gráfica) toma tu volcado (NSP) y tu `prod.keys`, te deja elegir las plataformas (Switch,
Switch 2, PC Linux, PC Windows, Android, la app CantaMic, el servidor de salas), arma cada paquete con el mod y te dice
dónde va cada cosa, incluidas tus canciones del conversor. Guía completa: [`docs/CONSTRUCTOR.md`](docs/CONSTRUCTOR.md).
Uso diario (salas, micrófonos, celular): [`docs/GUIA_RAPIDA.md`](docs/GUIA_RAPIDA.md).

## Estado (2026-12-31)

Probado en equipos reales: Switch (Atmosphère), Switch 2 (kaiHEN), Galaxy S24 Ultra, PC Linux y el ejecutable de Windows bajo Wine.
Detalle, casos y fallos corregidos: [`docs/09_SALAS_PRUEBAS.md`](docs/09_SALAS_PRUEBAS.md).

| Plataforma | Cómo se instala | Estado |
|---|---|---|
| Switch 2 (app) | `LetsSing-Peanuts.nro` + carpeta del juego en la SD; kaiHEN, solo firmware 23.0.1 | **Funciona**: unos 60 FPS, canciones con vídeo, canciones propias, CantaMic, salas. Se abre desde juegos de Switch 2 y de Switch 1 ([detalles](#switch-2)) |
| Switch 1 | mod en la SD (Atmosphère) | **Funciona** con el mod v11: salas por internet, pausa común, modo sin conexión |
| Android | APK + paquete del juego con el mod | **Funciona** (probado con el mod v10): 60 FPS, salas por internet con la Switch, Feat. Canciones propias en `/sdcard/LetsSingSongs/dlc3`. Gama baja (6 GB): `docs/06_ANDROID_GAMA_BAJA.md`, sin probar en un equipo así |
| PC Linux | AppImage | **Funciona** (probado con el mod v10); salas con Switch y Android (tres consolas a la vez) |
| PC Windows | zip (`LetsSing.bat`) | **Compilado** (MSYS2 en una VM) y probado solo bajo Wine con la GPU real: arranca, canciones propias, salas. Falta un PC con Windows real |
| App CantaMic | APK (v2.4) | **Probada en un celular real** (v2.3): micrófono del juego y salas. La v2.4 solo cambia cómo se muestra el servidor público |
| Servidor de salas | servidor propio (systemd `lsroom`, `room/deploy/`) | **Funciona**, TCP 47900; 23 casos automáticos |

Los paquetes actuales llevan el mod v11. Está probado en la Switch 1 y en la Switch 2; en Android y PC la última prueba completa fue con el v10.

## Actualizaciones automáticas

Desde la **v11.1.0**, cada app busca una versión nueva al abrirse, te pregunta, la baja, comprueba su SHA-256 y la instala.
Sin conexión no cambia nada: la app se abre como siempre.

| App | Qué pasa cuando aceptas | Tus datos |
|---|---|---|
| Switch 2 (`LetsSing-Peanuts.nro`) | cambia el NRO de la SD; si una versión también cambia el mod, sus notas lo dicen y hay que rehacer `game/pack` | `game` y `user` no se tocan |
| Android (juego) y CantaMic | Android te pide confirmar la instalación (la primera vez, también el permiso de instalar desde esa app) | se conservan |
| Linux (AppImage) | cambia el archivo AppImage y abre el nuevo | se conservan en `~/.local/share/lichii` |
| Windows (`LetsSing.bat`) | copia los archivos nuevos sobre la carpeta | `user` se conserva; dentro solo cambia el mod |

- **Si vienes de la v11.0.0 o anterior,** baja la última versión a mano una vez; después ya es automático.
- **Switch 2 con la v11.1.0:** actualízala a mano con la consola sin internet. Esa versión, conectada, abría una pantalla propia antes del juego que nunca se probó en una consola.
  Borra también el `peanuts.nro` viejo: el menú homebrew solo muestra una app por carpeta y ese nombre va primero.
- La búsqueda solo pregunta a GitHub por la última versión de este repositorio. No envía datos tuyos ni de tus juegos.
- Para apagarla: `HZ_UPDATE=0` en `env.txt` (Switch 2), `LETSSING_UPDATE=0` (Linux) o borrar `update.txt` (Windows).
- Si compilas las apps tú, no buscan versiones, salvo que pongas `LS_APP_UPDATE_REPO` en `config.env`.

## Qué necesitas (todas las plataformas)

1. Tu volcado del juego: base `0100EE4020D18000`, actualización **v131072** (versión 0.2.0) y, si los tienes, los DLC.
   Con otra actualización no funcionan ni los parches ni el mod.
2. `prod.keys` (y `title.keys`) de tu consola, para que el emulador o el importador lean el volcado.
3. Micrófonos: el del equipo, micrófonos USB o adaptadores SingStar USB (`1415:0000`) con el interruptor en
   **modo SingStar** (en modo PS/Wii/Xbox se presentan como un micrófono mono Logitech y no sirven para dos jugadores).

## Switch 2

El juego corre como una app homebrew, sin emulador: su propio código, reescrito en tu PC por peanuts-native, sobre Vulkan
([OunceVK](https://github.com/ouncebrew)). Necesita [kaiHEN](https://github.com/ouncebrew/kaiHEN), que solo existe para el **firmware 23.0.1**.

1. En el constructor, elige **Switch 2 (NRO homebrew)**. Hace `2_Switch2_NRO/switch/peanuts/` con tu volcado: la app (`LetsSing-Peanuts.nro`), los
   ajustes (`env.txt`), tu juego con sus DLC (`game/aoc/3.nup`) y su código y shaders traducidos (`game/pack`). Unos 4 GB.
2. Copia la carpeta `switch` a la raíz de la SD.
3. En el menú HOME, mantén **R** y pulsa **A** sobre cualquier juego de 64 bits, sin soltar R hasta ver el menú homebrew. Abre
   **Let's Sing (peanuts)**. Para salir, **HOME**.

- **Qué juego sirve para abrir el menú homebrew:** cualquiera de 64 bits, de Switch 2 o de Switch 1. La app mide la memoria que recibe y
  se adapta, también cuando el juego no deja memoria reservada del sistema. Los juegos de 32 bits no sirven.

  | Juego que abre el menú | De qué consola es | Memoria | Resultado |
  |---|---|---|---|
  | Nintendo Switch Sports Resort | Switch 2 | unos 9 GB, con memoria reservada del sistema | **Funciona** (probado con una compilación anterior) |
  | Mario Kart 8 Deluxe, **con su actualización 4.0 o posterior** | Switch 1 | unos 6,8 GB, **sin memoria reservada del sistema** | **Funciona**, unos 60 FPS |
  | Minecraft | Switch 1 | unos 6,8 GB, 16 MB reservados | Sin probar con esta versión |

  **Mario Kart 8 Deluxe necesita su actualización instalada:** es la que lo convierte en un juego de 64 bits. Hasta la versión 3.0.3 es de 32 bits y no sirve.
- **Para actualizar,** cambia solo `LetsSing-Peanuts.nro` por el de la [versión nueva](https://github.com/leleletus/letssing-port/releases): el
  juego, tu partida y tus ajustes se quedan. Si una versión trae otra versión del mod, sus notas lo dicen, y entonces hay que rehacer y
  copiar también `game/pack`.
- **Canciones propias:** el contenido de la carpeta `romfs` del conversor va en `switch/peanuts/game/aoc3_overlay`.
- **Panel de rendimiento** (para desarrollo, oculto): mantén **+** y **−** durante 1,5 segundos para mostrarlo u ocultarlo.

**Límite conocido: un solo micrófono físico a la vez.** La consola le da a la app una sola entrada: el micrófono integrado, la toma de
auriculares o el último micrófono USB conectado. Para más jugadores, usa **celulares con CantaMic** (hasta 4) o una **sala**.

## Android

Requisitos: Android 13 o más nuevo, GPU Adreno con Vulkan 1.3. Probado en un Galaxy S24 Ultra (12 GB). Con 6 GB
(Samsung A36) está sin probar.

1. El constructor (destino Android) importa tu volcado a un `.nup`, traduce los shaders, mete el mod en el paquete y
   genera el APK `LetsSing test`; **Enviar al celular** lo instala y copia todo por adb. A mano: `scripts/peanuts_apk.sh`,
   `scripts/peanuts_pack_mod_full.sh` y copiar el `.nup` y el paquete a `/sdcard/Peanut Roms/Let's Sing 2026/`.
2. En la app, elegir el driver **Turnip** (el driver Qualcomm de serie se cierra al compilar shaders).
3. Permitir el micrófono. Los micrófonos USB piden permiso uno por uno al conectarlos; se pueden conectar antes o
   después de abrir el juego.

**Previsto:** un APK que importa el volcado desde el propio celular, sin la PC.

## PC Linux

**Hoy (pruebas):** `scripts/build_lichii.sh` compila Lichii con los parches de `patches/lichii/` y
`scripts/lichii_play.sh` abre el juego en el escritorio. Teclado: flechas = mover, A = A, S = B, Q / W = ZL / ZR.

Micrófonos (`EDEN_MICS=auto`, lo que usa `lichii_play.sh`):
- Sin micrófonos USB: uno, la entrada por defecto del sistema (el micrófono integrado).
- Cada micrófono USB es un micrófono del juego al conectarlo, y un adaptador SingStar son dos (sus entradas izquierda y
  derecha). El integrado se retira mientras haya alguno USB.
- Al conectar o desconectar, el juego ve el cambio en unos 2 segundos, como en la consola (a mitad de canción pausa con
  "micrófonos desconectados").

También se puede dar una lista fija: `EDEN_MICS="SingStar@1:L;SingStar@1:R;SingStar@2:L;SingStar@2:R"` (parte del
nombre de la entrada, `@n` para la n-ésima con ese nombre, `:L` / `:R` para un solo canal). Una entrada que no está
conectada no se anuncia al juego.

Idioma: el sistema del emulador está en español (el juego no trae español de Latinoamérica). El juego guarda su propio
idioma en la partida; si ya estaba en otro, se cambia en Opciones.

**AppImage:** `appimage/build.sh` → `appimage/out/LetsSing-PC-x86_64.AppImage` (115 MB; compilada en Ubuntu 24.04, funciona
en distribuciones con glibc 2.39 o más nueva). Es la interfaz gráfica de Lichii con los parches: micrófonos automáticos
(`EDEN_MICS=auto`) y, la primera vez, instala el mod en `~/.local/share/lichii/load/0100EE4020D18000/letssing_mod` (si ya
usas Lichii, comparte su carpeta; si el mod del AppImage es más nuevo, lo actualiza). La red queda encendida de
serie (Lichii viene en modo avión), porque el micrófono del celular y las salas la necesitan. Las claves, el firmware y
el juego se agregan desde la propia interfaz.

## PC Windows

`LetsSing-PC-Windows.zip`: descomprimir y abrir `LetsSing.bat`. Se compila una vez en un Windows 10/11 (o una
máquina virtual) con el kit de [`windows/`](windows/): `scripts/kit_windows.sh` lo arma (Lichii ya parchado, zona horaria y
el mod) y `go.bat` instala MSYS2 UCRT64, compila y deja `out/LetsSing-PC-Windows.zip` (ese zip es `LS_WIN_ZIP`).
El constructor hace estos pasos solo. Las canciones propias van en `user\load\0100EE4020D19003\canciones\romfs`.
Prueba local con la GPU real bajo Wine: `EMU=wine scripts/eden_letssing.sh` (usa `scripts/wine_eden.sh`).

## Micrófonos

| | Android | PC Linux | PC Windows | Switch 1 | Switch 2 (app) |
|---|---|---|---|---|---|
| Celulares con CantaMic | sí | sí | sí | sí | sí |
| Micrófono del equipo | sí | sí | previsto | — | sí (integrado o toma de auriculares) |
| Un micrófono USB por jugador | sí, hasta 4 | sí, hasta 4 (en pruebas) | previsto | sí, hasta 4 | **no: un solo micrófono físico a la vez**, el último conectado |
| Adaptador SingStar = 2 jugadores | **sí** | **sí** (en pruebas) | previsto | **no**: la consola mezcla sus dos entradas | no |
| Dos adaptadores SingStar = 4 jugadores | con un hub **multi-TT** | sí (en pruebas) | previsto | no | no |

- **El juego asigna los jugadores**, igual que en la Switch: el primero que canta es el jugador 1, el siguiente el 2.
- **Un micrófono por adaptador:** el canal sin micrófono queda en silencio y nunca toma un jugador.
- **Android y el hub:** con el hub actual (`214b:7250`, de un solo TT) el controlador USB del celular solo transmite
  un adaptador a la vez; en la laptop, el mismo hub con los mismos adaptadores funciona. Hace falta un hub USB
  multi-TT (muchos hubs USB 3.0 lo son: por ejemplo con chips VIA VL817 o Genesys GL3523).
- El juego por sí solo usa 2 micrófonos como máximo. Los parches de Android y PC, y el mod de la Switch, suben ese
  límite a 4, los mismos huecos que tiene la selección de jugadores.

## Mods

| | Switch 1 | Switch 2 (app) | PC | Android |
|---|---|---|---|---|
| Saltar intro y final, canción aleatoria | sí | sí (dentro del paquete) | sí (la AppImage lo instala y lo actualiza) | sí (dentro del paquete) |
| Celular como micrófono del juego y salas | sí | sí | sí | sí |
| Amigos de la sala como jugadores (voz dibujada y puntaje), Classic y Feat | sí | sí | sí | sí |
| Pausa común, azar de la sala, reconexión sola, elección de idioma (v10) | sí | sí | sí | sí |
| Canción aleatoria en modo barajar y modo sin conexión (v11) | sí | sí | sí | sí |

## Celular como micrófono (CantaMic)

El juego ya trae su propio sistema de celular como micrófono: muestra un código en el menú principal (arriba a la
derecha, "Code appli") y recibe la voz por la red de la casa (`docs/05_COMPANION_RE.md`). Ese código lo daba un servidor
oficial; **con el mod v8 el código lo genera la propia consola** y CantaMic se conecta como un micrófono real del juego:
el juego le asigna el jugador y su color, la pide cuando hace falta y la puntúa igual que un micrófono USB.

1. Instalar `CantaMic.apk` en el celular (de las [versiones publicadas](https://github.com/leleletus/letssing-port/releases), o `mic/android/build.sh`). Celular y consola (o PC) en la misma Wi-Fi.
2. Abrir el juego hasta el menú principal. En CantaMic, pestaña **Micrófono**, **Cantar**: encuentra el juego solo.
   Si no lo encuentra, **Elegir > Escribir el código del juego** con el número del menú (por ejemplo `48-570`).
3. En la selección de jugadores, canta un "aaa" largo: el juego te asigna el siguiente jugador.

Funciona con la pantalla apagada (servicio en primer plano). Para PC sin el mod o el Android de pruebas sigue el modo
**receptor** (`python3 mic/host/lsmic_host.py` en la PC; en Android ya viene en el juego): CantaMic lo usa si no
encuentra el micrófono del juego.

## Cantar a distancia (salas)

Cada persona canta en su casa con **su propia copia** del juego (Switch, PC o Android con el mod v10), la misma canción
a la vez.

1. Uno abre CantaMic, pestaña **Sala**, **Crear sala**: recibe un código de 4 letras (por ejemplo `K7P2`) y lo comparte.
2. Los demás, **Unirme** con ese código.
3. La app de cada uno encuentra su consola en la Wi-Fi de su casa y le pasa la sala (no hay que escribir nada en la
   consola). Si hay varias, **Vincular** permite elegir.
4. Quien creó la sala abre una canción en su juego: es la canción de la sala. Los demás abren la misma; quien abra otra,
   canta solo.
5. Cada juego espera en la selección de jugadores. Cuando todos están listos, el anfitrión pulsa **¡Empezar ahora!** en la
   app (o ZL+ZR en la consola): hay una cuenta atrás de 3 segundos y la canción empieza a la vez en todas las casas.
6. **Tus amigos aparecen en tu juego como un jugador más** (mod v9): en la selección de jugadores, después de que
   canten los de tu casa, entran solos a los 4 segundos (o con ZL+ZR, o **Sumar amigos al juego** en la app); aceptas
   su avatar con A. Durante la canción ves su línea de voz y su puntaje real, y en los resultados su medalla. En Feat
   todos comparten la numeración de la sala (quien la creó es el jugador 1 en todas las casas).
7. La app muestra también el puntaje de cada jugador en vivo y, al final, el podio.

La CantaMic de las versiones publicadas usa el **servidor público** del proyecto: no hay que escribir nada. Es un servidor pequeño en una casa,
así que a veces puede no estar. Un grupo también puede alojar el suyo (el constructor hace el paquete) y escribir su dirección en **Ajustes**.
El servidor reparte los nombres, canciones, puntajes y tono de la sala, nunca la voz grabada. Guarda un
registro de actividad: nombres, códigos de sala, títulos de canciones y direcciones de conexión.

Servidor: `room/lsroom_server.py` (TCP 47900, sin dependencias). Protocolo y detalles: `docs/04_MODO_DUO.md`.

## Pendiente

1. Switch 2: más de un micrófono físico; Minecraft como juego para abrir el menú homebrew.
2. Una partida real con amigos desde otra casa y otro proveedor de internet.
3. Windows en un PC real, Android de 6 GB, micrófonos USB de nuevo (y un hub multi-TT en Android).
4. HOME en la Switch congela el juego antes de que la pausa común llegue a los demás (ver `docs/09_SALAS_PRUEBAS.md`).
5. APK de Android que importa el volcado sin la PC.

Pruebas en equipos reales: `scripts/prueba_sala.sh` (sala Switch + celular con micrófonos simulados),
`scripts/pc_a_sala.sh` (la PC en la sala), `scripts/resistencia.sh`, `scripts/grabar.sh`, `scripts/vigilar.sh`.
Parches de terceros: [`patches/README.md`](patches/README.md).

## Configuración local (`config.env`)

Ningún script lleva direcciones ni rutas de una casa concreta. Lo que cambia de un equipo a otro se lee, por orden,
de una variable de entorno, de `config.env` (copia de [`config.env.example`](config.env.example); está en `.gitignore`,
nunca se sube) o se **descubre en la red de casa**; si no, se usa el valor por defecto:

- La Switch y los juegos con el mod contestan a `LSLINK1 FIND` (UDP 47810). Si el juego está cerrado, la Switch se
  encuentra por sys-botbase (TCP 6000).
- El celular se toma de `adb devices` (o del anuncio de la depuración inalámbrica).
- El servidor de salas para pruebas es este PC.

```
python3 scripts/lsconf.py descubrir            # qué encuentra en tu red
python3 scripts/lsconf.py descubrir --guardar  # y lo escribe en config.env
python3 scripts/lsconf.py ver                  # la configuración completa y de dónde sale cada valor
```

Los scripts de shell la cargan con `. scripts/lsenv.sh` (y `ls_need LS_SWITCH_IP ...` para lo que se descubre); los
de Python con `import lsconf`. El servidor que CantaMic usa de fábrica es `LS_APP_SERVER` (se fija al compilar y nunca se muestra en la app; vacío,
cada usuario lo escribe en Ajustes).

## Compilar

Todo lo de terceros (Lichii, peanuts-native, zona horaria) se descarga en `third_party/` con
`scripts/preparar_dependencias.sh`, en los commits probados y con nuestros parches. El mod es el submódulo
`mods/skip_intro` ([letssing2026-skip-intro](https://github.com/leleletus/letssing2026-skip-intro)).

| Qué | Script | Notas |
|---|---|---|
| Todo, con interfaz | `./constructor.sh` | `docs/CONSTRUCTOR.md` |
| Dependencias de terceros | `scripts/preparar_dependencias.sh [pc\|android\|switch2]` | se puede repetir |
| Kit de Windows | `scripts/kit_windows.sh` | luego `go.bat` en Windows |
| Lichii (PC) con el parche de micrófonos | `scripts/build_lichii.sh` | `patches/lichii/`; unos 9 GB de RAM con 6 hilos |
| App de Switch 2 (NRO) | `switch2/build.sh` en `third_party/peanuts-switch2-src` | `patches/peanuts-switch2/`; podman con la imagen ounce-devkit; ajustes en `profiles/switch2-nro/` |
| APK de Android | `scripts/peanuts_apk.sh` | `patches/peanuts-native/`; perfil del juego en `profiles/` |
| Paquete de shaders para Android | `scripts/peanuts_pack.sh` | necesita el `.nup` del juego |
| Mod de la Switch | repositorio `letssing2026-skip-intro` | `./build.sh` |
| AppImage de PC | `appimage/build.sh` | podman con Ubuntu 24.04 |
| CantaMic | `mic/android/build.sh` | sin Gradle: aapt2, javac, d8 del SDK |
| Servidor de salas | `room/lsroom_server.py` | Python 3 sin dependencias; pruebas: `room/test_room.py` |

Pruebas sin nadie en Lichii: `scripts/test_companion.sh` (micrófono del juego con un celular simulado),
`scripts/test_sala.sh` (sala completa: celular, consola, amiga simulada), `scripts/test_hotplug.sh`.

Documentación: `docs/CONSTRUCTOR.md` (constructor), `docs/GUIA_RAPIDA.md` (uso), `docs/00_PLAN.md` (plan y avances), `docs/01_HALLAZGOS_RE.md` (cómo maneja el juego los
micrófonos), `docs/03_MOD_ESTEREO_DOS_MICROS.md` (adaptador SingStar y límite de micrófonos), `docs/04_MODO_DUO.md`
(salas), `docs/05_COMPANION_RE.md` (micrófono de celular del juego), `docs/06_ANDROID_GAMA_BAJA.md` (equipos de 6 GB).

## Créditos

Este proyecto se apoya en el trabajo de mucha gente. Gracias a todos.

| Trabajo | De | Licencia | Para qué se usa |
|---|---|---|---|
| [peanuts-native](https://github.com/igawa6/peanuts-native) | igawa6 y sus [colaboradores](https://github.com/igawa6/peanuts-native#credits-and-license) | GPL-3.0 o posterior (MIT, con partes GPL, en el commit del que sale el parche de Android) | ejecuta el juego en Android y Switch 2 |
| [Banana Native](https://git.eden-emu.dev/moceure/BananaNative) | moceure | ver su repositorio | peanuts-native se basa en él |
| [nxnative](https://github.com/seedds/nxnative) | seedds | MIT | el origen de los dos |
| [Lichii](https://github.com/zortos293/Lichii), y antes [Eden](https://git.eden-emu.dev/eden-emu/eden), Eglantine, yuzu y Sudachi | zortos293 y los autores de cada uno | GPL-3.0 o posterior | el emulador de las versiones de PC |
| [libounce, OunceVK, kaiHEN y ounce-devkit](https://github.com/ouncebrew) | ouncebrew | ISC (libounce), GPL-2.0 (kaiHEN), MIT (ounce-devkit) | homebrew y Vulkan en Switch 2 (OunceVK se basa en NVK, de Mesa) |
| [libnx](https://github.com/switchbrew/libnx) y [devkitPro](https://devkitpro.org) | switchbrew, devkitPro | ISC y otras | herramientas y bibliotecas de Switch |
| [exlaunch](https://github.com/shadowninja108/exlaunch) | shadowninja108 | GPL-2.0 | la base del mod |
| [Atmosphère](https://github.com/Atmosphere-NX/Atmosphere) | Atmosphère-NX | GPL-2.0 | carga el mod en Switch 1 |
| [ultrastar2singIt](https://github.com/ratnapatka/ultrastar2singIt) | ratnapatka | ver su repositorio | el conversor de canciones es un fork suyo |
| [Ryujinx](https://github.com/Ryubing/Ryujinx) (traductor de shaders) | Ryujinx Team y colaboradores | MIT | traduce los shaders, dentro de peanuts-native |
| [tzdb_to_nx](https://git.crueter.xyz/misc/tzdb_to_nx) | crueter | ver su repositorio | zonas horarias para las versiones de PC |
| [Mesa](https://mesa3d.org) (Turnip, NVK) | colaboradores de Mesa | MIT | drivers gráficos |
| dav1d, libvpx, zstd, stb, FidelityFX FSR, libadrenotools, Noto Sans | VideoLAN, WebM, Meta, Sean Barrett, AMD, bylaws, Google | BSD, MIT, dominio público, OFL | dentro de los programas de arriba |

peanuts-native lleva también trabajo de nx2android, Mistel, Eden Duo, lsfg-vk, ooz, Hokkaido, Anka Native y otros: su `README.md` y su
`android/NOTICE.md` nombran a cada uno. Si tu trabajo está aquí y su crédito falta o está mal, abre un issue y se corrige.

**Licencias.** Los programas de las versiones publicadas son GPL-3.0 o posterior en conjunto (apps de Switch 2 y Android, versiones de Linux
y Windows). Su código fuente es el repositorio público de cada uno en el commit que dice `scripts/preparar_dependencias.sh`, más los parches de
[`patches/`](patches/README.md). Los parches conservan la licencia del proyecto que cambian, y el mod es GPL-2.0.

Let's Sing es una marca de sus dueños y Nintendo Switch es una marca de Nintendo. Este proyecto no tiene relación con ellos, y no lleva
archivos del juego ni claves.
