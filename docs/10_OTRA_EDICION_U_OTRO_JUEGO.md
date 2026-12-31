# Repetir el port con otra edición (Let's Sing 2027) u otro juego

Esta guía recoge, en orden, todo lo que hizo falta para Let's Sing 2026 en Android, PC, Switch y Switch 2, para repetirlo
con una edición nueva o con otro juego. Cada paso dice qué hay que rehacer y qué se reutiliza tal cual. Los detalles de
cada parte están en los documentos enlazados.

## Lo que depende del juego y lo que no

| Pieza | ¿Cambia con otra edición? | Dónde está |
|---|---|---|
| Motor peanuts-native (Android) y su port a Switch 2 | No: se reutiliza | `third_party/peanuts-native`, `third_party/peanuts-switch2` (rama `switch2-host-020`) |
| Perfil del juego (`game.tsv`, `patches.py`, tablas de shaders) | **Sí**: se hace de nuevo | `dm/games/<title ID>/` en peanuts |
| Micrófonos (`hle_audin.c`), red LAN (`hle_lan.c`), capa de canciones (`DM_AOC_OVERLAY`) | No: son del motor | `dm/host/` |
| Mod (saltar intro, aleatorio, 4 micros, salas, idioma) | **Sí**: las direcciones de los ganchos cambian con cada ejecutable | `~/ultrastar_official/mods/skip_intro` |
| Servidor de salas y CantaMic | No, salvo que cambie el protocolo del juego | `room/`, `mic/` |
| Conversor de canciones | Revisar el formato (VXLA, JSON) de la edición nueva | `~/ultrastar_official` |
| Herramientas de Switch 2 (overlay de devkitPro, copia por MTP) | No | `~/switch-builds/switch2` |

Regla para el mod: todo cambio específico de una edición va condicionado a esa edición (la de 2026 no debe cambiar al
añadir la de 2027), y el esquema de `name_id` de las canciones no se toca.

## Paso a paso

### 1. Volcado y paquete .nup
- Volcado propio del juego base, la actualización y los DLC (`.nsp`/`.xci`), con las claves de la consola. Las claves no
  se copian, ni se imprimen, ni se suben a ningún sitio.
- Convertir a `.nup` con `nximport` (el constructor lo hace: `docs/CONSTRUCTOR.md`). El `.nup` sale descifrado: ni
  Android ni la Switch 2 necesitan las claves después.

### 2. Perfil del juego en peanuts
- Generar el perfil provisional: `scripts/build_ipa_from_nsp.py` + `dm/games/profile_guess.py` crean `game.tsv` a partir
  del survey del volcado. Revisar a mano: módulos (`modules`), memoria (`mem_reserve`, `mem_alias`, `app_pool`), build IDs.
- Copiar de `dm/games/0100EE4020D18000/` lo que sea del motor del juego (Unity IL2CPP + FMOD + Bink 2): los cortes de
  `patches.py` (p. ej. `MaxMicrophones` a 4, que en 2026 está en `main+0x4597460`) hay que buscarlos de nuevo en el
  ejecutable nuevo (`docs/01_HALLAZGOS_RE.md`, `docs/07_RE_TONO_Y_FEAT.md`, `docs/08_RE_IDIOMA.md` explican cómo se encontraron).
- Shaders: `scripts/peanuts_pack.sh` los traduce la primera vez (horas); después solo se traducen los que cambian.

### 3. El mod
- Recompilar con las direcciones de la edición nueva (`build.sh`, y `build.sh --static` para Android/Switch 2: variante de
  ganchos fijos con `subsdk9` + parche `.ips` del ejecutable). El nombre del `.ips` es el build ID de `main`.
- Nunca declarar funciones del SDK (`nn::...`) dentro de los namespaces del mod, ni estáticos locales con inicializador en
  tiempo de ejecución (colgaban los hilos en la consola).

### 4. Android
- `scripts/peanuts_pack_mod_full.sh` (paquete con el mod), `scripts/peanuts_apk.sh` (app de prueba `dev.nxnative.android.lstest`).
  Las variables `LS_PEANUTS_DIR` y `LS_PACK_SUFFIX` permiten compilar con otra copia de peanuts sin pisar la que funciona.
- Entorno del juego: `profiles/android-env/env-normal.txt` (o `env-gama-baja.txt`) con `scripts/android_env.sh`.
  Con peanuts 0.2.0 hay que dejar `DM_VK_TEX_FOLLOW=0`: activado, el vídeo Bink de las canciones sale con bloques.
- Prueba: arranque, canciones (capa `DM_AOC_OVERLAY`), micrófono del móvil y adaptadores SingStar USB, 4 jugadores,
  saltar intro (ZR en la intro), aleatorio (ZL+ZR), sala por LAN y por el servidor público (`docs/09_SALAS_PRUEBAS.md`;
  `scripts/abtn.py` pulsa botones en pantalla: con peanuts 0.2.0, `LS_ABTN=020`).
- El puerto de la depuración inalámbrica cambia cada vez: se encuentra probando 30000–50000 en la IP del móvil.

### 5. PC
- Lichii (`scripts/build_lichii.sh`, `scripts/eden_letssing.sh`) con el mod en `load/<title ID>/`; sirve de segunda o tercera
  consola en las pruebas de sala (`scripts/pc_a_sala.sh`).

### 6. Switch 1
- Mod en `atmosphere/contents/<title ID>/exefs` y canciones en `atmosphere/contents/<DLC ID>/romfs`.

### 7. Switch 2 como juego normal (kaiHEN)
- LayeredFS solo lee `sdmc:/kaihen/contents/<id>` y `kaihen/exefs_patches/<nombre>/<buildid>.ips`. Un juego de Switch 1 sin
  edición de Switch 2 usa su ID `01…`. Canciones en `kaihen/contents/<DLC ID>/romfs`.
- Copia retomable por MTP: `~/switch-builds/switch2/copiar_canciones_s2.py <parche> <destino>`.

### 8. Switch 2 como NRO propio (peanuts)
Fases y estado en `third_party/peanuts-switch2/peanuts-docs/SWITCH2.md`; lo aprendido sobre la consola, en
`~/switch-builds/switch2/PORTAR_A_SWITCH2.md`. Para otro juego:
- Compilar con su perfil: `GAME=<title ID> sh switch2/build.sh`.
- El paquete de Android sirve tal cual en la Switch 2 (mismo esquema de ranuras por hilo en `tpidr_el0`).
- `host_args.txt` lleva la carpeta del paquete **y la lista de módulos** si el paquete trae más que el perfil (con un mod:
  `/switch/peanuts/game/pack main subsdk0 sdk subsdk9`).
- Copia a la consola: `~/switch-builds/switch2/copiar_peanuts_f2.py` (MTP o SD montada).
- Abrir el hbmenu desde un juego de **Switch 2**: da ~9 GB al NRO (uno de Switch 1 como Mario Kart 8 Deluxe da ~6,2 GB).
  El NRO reparte la memoria solo.
- Un solo NRO (`LetsSing-Peanuts.nro`) con sonido (audren), red local (`DM_NET=lan`, solo direcciones de casa) y micrófonos: los móviles por
  wifi y los que lista el servicio de audio de la consola (`audin:u`: micrófono propio y USB de clase audio; un adaptador SingStar
  estéreo da dos jugadores). En el dock la consola solo lista la toma de auriculares. `env.txt` necesita `HZ_SD_KICK_MS=5`.
- Si un vídeo de canción sale verde o sin texturas, mirar las líneas `texture ID ... not registered`: los IDs de textura no deben
  llevar la base del pool sumada dos veces (al grabar y al reproducir).
- Si el juego lee el mando varias veces por fotograma y va lento, las pulsaciones cortas se pierden: el cerrojo de pulsación dura
  todo el fotograma (`DM_PAD_LATCH_FRAME`).
- En la parada, los hilos propios del driver de GPU (los que crea al abrirse) no se pausan: su gancho de salida los espera.
- Canciones convertidas en el NRO: la capa del contenido extra va en `DM_AOC_OVERLAY<índice>` (para Let's Sing 2026, `DM_AOC_OVERLAY3`; no la de los
  mods, `DM_AOC_OVERLAY_3`), con su `songs_int.json`; el registro dice `add-on content 3 reads ... first`.
- Rendimiento: sin fallos de escritura no hay seguimiento de páginas, así que las texturas que escribe la CPU se comparan por un hash de su contenido; las que
  escribe la GPU (vídeo Bink, render targets) no pueden usar ese atajo. La limpieza de caché de la memoria importada es lo siguiente que pesa.
- Salas y mando por red local: un servidor de salas en la misma red de casa (`room/lsroom_server.py`) y `room/sim_casa.py` bastan para probar el modo
  "a distancia" sin internet.

### Reglas de la consola que costó encontrar
- `svcMapPhysicalMemory` al principio de la región alias mata el proceso: se empieza a 1 GB del inicio, alineado a 1 GB.
- Ningún manejador de excepciones recibe los fallos de memoria: cualquier fallo cierra la app. Antes de cada paso arriesgado,
  el registro se escribe y se sincroniza (`hz_log_sync`); en newlib cada hilo tiene su propio búfer de `stderr`, por eso el
  registro de la Switch 2 escribe cada línea de una vez (`hz_logf`).
- La consola de texto de libnx impide que Vulkan encuentre la GPU.
- El montón que da el hbmenu hay que devolverlo a su tamaño antes de salir.
- kaiHEN solo funciona con el sistema 23.0.1 de la Switch 2: no actualizar la consola.
- Cada prueba suelta (NRO de diagnóstico) se borra de la consola, carpeta incluida, en cuanto se ha leído su informe.

## Lista de comprobación para la edición nueva
1. Volcado + `.nup`.
2. Perfil nuevo en `dm/games/<ID>/` y su paquete Android (código + shaders).
3. Direcciones del mod para el ejecutable nuevo, condicionadas a esa edición.
4. Android: paquete con mod, app, entorno, prueba completa.
5. PC (Lichii), Switch 1 y Switch 2 (kaiHEN): mod y canciones.
6. Switch 2 NRO: `GAME=<ID> sh switch2/build.sh`, `host_args.txt` con los módulos, copiar y probar.
7. Conversor de canciones: revisar el formato de la edición nueva antes de convertir.

## Rendimiento en Switch 2: lo aprendido (vale para cualquier juego)

- Antes de optimizar el render, mirar **qué IPC hacen los hilos del juego** (`HZ_IPC_PROF=1`, línea `[F6] IPC by call site`). Dos
  sondeos tiraban el rendimiento de Let's Sing de 60 a 8-27 fps: `getifaddrs` → nifm en el hilo principal (100 ms por llamada) y un
  lector de `/proc` pensado para Android que en Switch fallaba y repetía sin parar contra el servicio de ficheros.
- La caché de CPU sobre la memoria importada no es coherente: hay que limpiarla antes de cada envío, pero **solo lo que la GPU usa
  ahora** (`HZ_VK_DC_RECENT`), no todo lo que usó alguna vez.
- Medir con la capturadora (`clip.py` y su línea de estabilidad), no con el contador del juego: el juego puede decir 60,0 fps y la tele
  repetir imágenes (vsync del host contra el de la tele).
- **No abrir una sesión de vi propia** (`HZ_VSYNC_REAL`): rompió la imagen y el arranque del hbmenu hasta intervención manual.
- **Medir con tres fuentes y un contador en pantalla.** Una capturadora barata pierde imágenes por su cuenta. `HZ_FRAME_STAMP=1` dibuja un
  contador de 12 bits en una esquina y `tools/contador.py` (en el banco de pruebas) separa "la consola repitió" de "la capturadora
  perdió". Cada medida: contador + registro del juego + capturadora, con media, mediana, 1 % bajo y mínimo (`cuadro_fps.py`).
- **El peor caso decide.** Con 4 jugadores el juego dibuja ~3 veces más que con uno (≈350 draws por imagen). Elegir la canción de peor
  caso con datos (bitrate y movimiento del vídeo, notas por segundo), no a ojo.
- **Lo que más pesaba y cómo se quitó** (Let's Sing, 43,5 → 59,5 fps con 4 jugadores):
  - comprobaciones de texturas que caían todas en la misma imagen → repartirlas y poner un tope de MB por comprobación
    (`HZ_VK_TEX_STAGGER`, `HZ_VK_TEX_BUDGET_MB`); una comprobación "por muestras" mal contada hacía la mitad enteras;
  - copias de uniformes en cada draw (el juego actualiza uniformes ~1 vez por draw) → base compartida y memo de direcciones
    (`HZ_VK_UB_BASE`, `HZ_VK_ADDR_MEMO`);
  - el audio de los micros por wifi llegaba a ráfagas y el motor de tono del juego procesaba el atasco de golpe en el hilo principal
    (tirones de 40-75 ms) → entregarlo a ritmo fijo de 10 ms por micro (`HZ_MIC_PACE`).
- **Lo que queda** cuando la CPU ya sobra: el desfase entre el reloj de vsync del host (60,000 Hz fijo) y la pantalla real.
- **Donante del hbmenu:** decide memoria, reserva del sistema, hilos y servicios. Un donante de Switch 2 grande y reciente es lo seguro;
  uno de Switch 1 da unos 6 GB y puede no tener reserva del sistema. El port se adapta solo a los dos casos: probado en la consola el 31-12 con Mario Kart 8 Deluxe (sin reserva; máximo 3,6 de 6,2 GB, 60 fps de mediana).
- **Programas de prueba en la consola:** solo escritura a fichero. Nada de `consoleInit` ni sesiones de vi o nvdrv: dejaron la imagen de
  la consola en negro hasta un reinicio.
- **Micrófonos:** audin:u da a un homebrew una sola entrada (la del último aparato enchufado) y usb:hs no es accesible: para varios
  jugadores, los móviles por la red local.
