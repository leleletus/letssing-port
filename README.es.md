[English version](README.md)

# letssing-port: Let's Sing 2026 fuera de la Switch

Ejecutar **tu propia copia** de Let's Sing 2026 (Nintendo Switch, actualización v131072, con sus DLC y las canciones
añadidas con el conversor) en **Android**, **PC Linux** y **PC Windows**, con micrófonos USB (hasta 4 jugadores),
el micrófono del propio equipo, **celulares como micrófono** (app CantaMic) y **salas para cantar a distancia**,
cada uno con su copia del juego, al estilo Just Dance Now.

No se reconstruye el juego: corre el ejecutable original de tu volcado, con un emulador en PC y con
[peanuts-native](https://github.com/igawa6/peanuts-native) en Android. Este repositorio solo tiene parches,
scripts y documentación. **No contiene nada del juego ni claves**: cada persona necesita su copia del juego y las
claves de su consola.

## Cómo empezar

```
git clone --recursive https://github.com/leleletus/letssing-port
cd letssing-port
./constructor.sh
```

El **constructor** (interfaz gráfica) toma tu volcado (NSP) y tu `prod.keys`, te deja elegir las plataformas (Switch,
Switch 2, PC Linux, PC Windows, Android, la app CantaMic, el servidor de salas), arma cada paquete con el mod y te dice
dónde va cada cosa, incluidas tus canciones del conversor. Guía completa: [`docs/CONSTRUCTOR.md`](docs/CONSTRUCTOR.md).
Uso diario (salas, micrófonos, celular): [`docs/GUIA_RAPIDA.md`](docs/GUIA_RAPIDA.md).

## Estado (2026-12-09)

Probado en equipos reales: Switch (Atmosphère), Galaxy S24 Ultra, PC Linux y el ejecutable de Windows bajo Wine. Detalle,
casos y fallos corregidos: [`docs/09_SALAS_PRUEBAS.md`](docs/09_SALAS_PRUEBAS.md).

| Plataforma | Cómo se instala | Estado |
|---|---|---|
| Android | APK + paquete del juego con el mod | **Funciona con el mod v10** (saltar intro/final, azar, CantaMic, salas, idioma): 60 FPS, salas por internet con la Switch, Feat. Canciones propias en `/sdcard/LetsSingSongs/dlc3`. Gama baja (6 GB): `docs/06_ANDROID_GAMA_BAJA.md`, sin probar en un equipo así |
| PC Linux | AppImage | **Funciona** con el mod v10; salas con Switch y Android (tres consolas a la vez) |
| PC Windows | zip (`LetsSing.bat`) | **Compilado** (MSYS2 en una VM) y probado bajo Wine con la GPU real: arranca, canciones propias, salas. Falta un PC con Windows real |
| Switch 1 | mod en la SD | **Funciona el mod v10** en la consola: todo lo anterior, salas por internet, pausa común |
| Switch 2 | kaiHEN (FW 23.0.1) | Compilado (variante de ganchos fijos); sin probar |
| App CantaMic | APK (`mic/android/out/CantaMic.apk`, v2.3) | **Probada en un celular real**: micrófono del juego y salas por el servidor propio |
| Servidor de salas | servidor propio (systemd `lsroom`, `room/deploy/`) | **Instalado**, TCP 47900 abierto en el router; 20 casos automáticos |

## Qué necesitas (todas las plataformas)

1. Tu volcado del juego: base `0100EE4020D18000`, actualización **v131072** (versión 0.2.0) y, si los tienes, los DLC.
   Con otra actualización no funcionan ni los parches ni el mod.
2. `prod.keys` (y `title.keys`) de tu consola, para que el emulador o el importador lean el volcado.
3. Micrófonos: el del equipo, micrófonos USB o adaptadores SingStar USB (`1415:0000`) con el interruptor en
   **modo SingStar** (en modo PS/Wii/Xbox se presentan como un micrófono mono Logitech y no sirven para dos jugadores).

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

| | Android | PC Linux | PC Windows | Switch 1 |
|---|---|---|---|---|
| Micrófono del equipo | sí | sí | previsto | — |
| Un micrófono USB por jugador | sí, hasta 4 | sí, hasta 4 (en pruebas) | previsto | sí, hasta 4 (mod v6) |
| Adaptador SingStar = 2 jugadores | **sí** | **sí** (en pruebas) | previsto | **no**: la consola mezcla sus dos entradas |
| Dos adaptadores SingStar = 4 jugadores | con un hub **multi-TT** | sí (en pruebas) | previsto | no |

- **El juego asigna los jugadores**, igual que en la Switch: el primero que canta es el jugador 1, el siguiente el 2.
- **Un micrófono por adaptador:** el canal sin micrófono queda en silencio y nunca toma un jugador.
- **Android y el hub:** con el hub actual (`214b:7250`, de un solo TT) el controlador USB del celular solo transmite
  un adaptador a la vez; en la laptop, el mismo hub con los mismos adaptadores funciona. Hace falta un hub USB
  multi-TT (muchos hubs USB 3.0 lo son: por ejemplo con chips VIA VL817 o Genesys GL3523).
- El juego por sí solo usa 2 micrófonos como máximo. Los parches de Android y PC, y el mod de la Switch, suben ese
  límite a 4, los mismos huecos que tiene la selección de jugadores.

## Mods

| | Switch 1 | PC | Android |
|---|---|---|---|
| Saltar intro y final, canción aleatoria, 4 micrófonos | sí | sí (la AppImage lo instala y lo actualiza) | sí (variante de ganchos fijos dentro del paquete) |
| Celular como micrófono del juego y salas | sí | sí | sí |
| Amigos de la sala como jugadores (voz dibujada y puntaje), Classic y Feat | sí | sí | sí |
| Pausa común, azar de la sala, reconexión sola, elección de idioma (v10) | sí | sí | sí |

## Celular como micrófono (CantaMic)

El juego ya trae su propio sistema de celular como micrófono: muestra un código en el menú principal (arriba a la
derecha, "Code appli") y recibe la voz por la red de la casa (`docs/05_COMPANION_RE.md`). Ese código lo daba un servidor
oficial; **con el mod v8 el código lo genera la propia consola** y CantaMic se conecta como un micrófono real del juego:
el juego le asigna el jugador y su color, la pide cuando hace falta y la puntúa igual que un micrófono USB.

1. Instalar `CantaMic.apk` en el celular (`mic/android/build.sh`). Celular y consola (o PC) en la misma Wi-Fi.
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

Servidor: `room/lsroom_server.py` (TCP 47900, sin dependencias). Protocolo y detalles: `docs/04_MODO_DUO.md`.

## Pendiente

1. Una partida real con amigos desde otra casa y otro proveedor de internet.
2. Switch 2 (kaiHEN), Windows en un PC real, Android de 6 GB, micrófonos USB de nuevo (y un hub multi-TT en Android).
3. HOME en la Switch congela el juego antes de que la pausa común llegue a los demás (ver `docs/09_SALAS_PRUEBAS.md`).
4. APK de Android que importa el volcado sin la PC.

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
de Python con `import lsconf`. El servidor que CantaMic trae de fábrica es `LS_APP_SERVER` (se fija al compilar; vacío,
cada usuario lo escribe en Ajustes).

## Compilar

Todo lo de terceros (Lichii, peanuts-native, zona horaria) se descarga en `third_party/` con
`scripts/preparar_dependencias.sh`, en los commits probados y con nuestros parches. El mod es el submódulo
`mods/skip_intro` ([letssing2026-skip-intro](https://github.com/leleletus/letssing2026-skip-intro)).

| Qué | Script | Notas |
|---|---|---|
| Todo, con interfaz | `./constructor.sh` | `docs/CONSTRUCTOR.md` |
| Dependencias de terceros | `scripts/preparar_dependencias.sh [pc\|android]` | se puede repetir |
| Kit de Windows | `scripts/kit_windows.sh` | luego `go.bat` en Windows |
| Lichii (PC) con el parche de micrófonos | `scripts/build_lichii.sh` | `patches/lichii/`; unos 9 GB de RAM con 6 hilos |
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
