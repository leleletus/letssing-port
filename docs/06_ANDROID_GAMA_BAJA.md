# 06 · Let's Sing 2026 en Android de gama baja y media (peanuts-native)

Fecha: 2026-12-08. Alcance: estudio de lectura y medidas sobre archivos locales (sin compilar, sin teléfono, sin red).
Objetivo: que Let's Sing 2026 (`0100EE4020D18000`, Unity IL2CPP + FMOD + Bink 2) funcione con peanuts-native en teléfonos
de 6 GB con Snapdragon de la serie 6 (Galaxy A36: Snapdragon 6 Gen 3, Adreno 710) y, si es posible, en la clase Adreno 6xx.
Punto de partida: 60 FPS en el Galaxy S24 Ultra (12 GB, Adreno 750) con Turnip 27.0.0-R2 (`00_PLAN.md:68-72`).

Rutas abreviadas: `PN/` = `third_party/peanuts-native/`; `WORK/` = `$LS_PEANUTS_WORK` (ver `config.env.example`).

## Resumen

- **Los 12 GB son una recomendación del README, no una comprobación.** La app solo informa de la RAM; un juego puede
  pedir un mínimo con una fila `ram_gib` en su `readiness.tsv`, y el perfil de Let's Sing no tiene ese archivo. Nada
  impide arrancar en 6 GB.
- **El juego es ligero en memoria**: el S24 Ultra marcó ~1.1-1.5 GB para todo el proceso (CPU + GPU). Los 5 GB de
  espacio de direcciones invitado se reservan con `MAP_NORESERVE` y no consumen RAM. Los riesgos en 6 GB son los
  picos al compilar pipelines (cientos de MB por compilación en el driver) y la caché de texturas, no el juego.
- **El driver es el punto crítico.** Hace falta Vulkan 1.3 y mapas de memoria "placed"; los drivers de sistema antiguos
  de Adreno 6xx no suelen traerlos y el de Qualcomm del S24 Ultra se cierra en `libllvm-qgl.so`. El Turnip R2 que
  tenemos incluye en su tabla de dispositivos FD610 y FD710, pero su autor lo etiqueta "A7xx" y nadie lo ha probado
  en esas GPU: hay que comprobarlo con la comprobación de preparación (Readiness check) en el aparato real.
- **La CPU no limita al juego** (su código corre nativo y la Switch tiene 3 núcleos A57 a 1 GHz). El coste propio del
  host está en preparar shaders/pipelines con el driver, en grabar los comandos Vulkan y en el desentrelazado de
  texturas. El empaquetado ya se hace en el PC (APK con `-PnxPackEngine=fake`).
- **Palancas principales, de mayor a menor efecto**: Turnip; modo portátil (720p); tope de 30 FPS con `DM_FPS_LIMIT=30`;
  `PN_AUDIO_FOLLOW=0` (necesario para el karaoke, no por rendimiento); pipelines en segundo plano; escala de resolución.
- **Simulación en el S24 Ultra**: posible para memoria (umbrales del host y presión artificial) y núcleos de CPU
  (`DM_VK_AFF_ALL`), aproximada para GPU (no se pueden bajar relojes sin root). El driver del Adreno 710 no se puede
  simular: la prueba final necesita el aparato.

## 1. Memoria

### 1.1 De dónde sale "12 GB"

| Evidencia | Qué dice |
|---|---|
| `PN/README.md:135` | "Android 13 or later, a Snapdragon GPU with Vulkan 1.3, and 12 GB of RAM or more": texto del apartado *What you need*. |
| `PN/android/app/src/main/java/dev/nxnative/android/ReadinessActivity.java:394-398` | La fila "Memory" de la comprobación es `Readiness.Status.INFO`: muestra total y libre, no bloquea. `:283`: "memory: nothing on the phone changes it". |
| `PN/android/app/src/main/java/dev/nxnative/android/Readiness.java:57-70` | Requisitos `HOST` para todos los juegos: Android 13, Vulkan 1.3, cola gráfica+cómputo, semáforos de línea de tiempo, *dynamic rendering*, swapchain, `VK_KHR_map_memory2`, `VK_EXT_map_memory_placed`, tablas de texturas *update-after-bind*. **Ninguno es de RAM.** |
| `PN/dm/games/01008C0016544000/readiness.tsv:6` | Ejemplo de mínimo por juego: `degraded ram_gib 10` (Sea of Stars). Es un aviso ("degraded"), no un bloqueo. Let's Sing no tiene `readiness.tsv`. |
| `PN/android/app/src/main/java/dev/nxnative/android/Prefs.java:472-478`, `PN/dm/gfx/vk_android/vka_lowram.h:12` | La clase "poca RAM" del host es `MemTotal <= 12 GiB`: **el S24 Ultra (≈11 GiB visibles) ya está en ella**, igual que un teléfono de 6 GB. Solo cambia algo si el perfil define claves `low_ram_*`. |

Conclusión: el requisito de 12 GB es una recomendación general pensada para juegos 3D grandes. Para Let's Sing no
hay ninguna comprobación que impida arrancar.

### 1.2 Lo que pide el juego

- NPDM: 16 MB de *system resource*; el juego no fija montón (heap) con `svcSetHeapSize`: reserva su memoria en la
  región alias (`WORK/dump/0100EE4020D18000_survey/survey.md:18` y `:128-132`; `PN/dm/games/0100EE4020D18000/game.tsv:25-33`).
- Perfil: `mem_reserve 0x140000000` (5 GiB de espacio de direcciones), `mem_alias 0x118000000` (4.375 GiB),
  `mem_stack 0x10000000` (256 MiB), `app_pool 0xCD500000` (3285 MB, la cifra que se informa al juego como total),
  `sys_resource 0x1000000`.
- Esa reserva no ocupa RAM: `PN/dm/host/plat/plat_android.c:96` ("MAP_NORESERVE: the block is address space only,
  nothing is charged until it is mapped"). Solo cuentan las páginas que el juego toca.
- `app_pool` es solo el total que se informa (`PN/dm/host/hle_svc.c:88-117`); con `low_ram_app_pool_mb` o
  `DM_APP_POOL_MB` se informa menos sin cambiar los límites reales.

### 1.3 Qué ocupa RAM en ejecución

| Componente | Tamaño | Dónde vive | Evidencia |
|---|---|---|---|
| RomFS (actualización 131072) | 2.56 GB, 1355 archivos: `.bundle` 1265 MiB, `.bk2` 873 MiB, `.bank` FMOD 369 MiB, `.ogg` 57 MiB | En el `.nup`, leído bajo demanda; no se carga entero | `survey.md:22-39`, `romfs_manifest.tsv` (suma por extensión) |
| Bancos FMOD | Master 73 MB + uno de voces por idioma (~75-81 MB) | Memoria invitada (parte de los ~1.1-1.5 GB medidos) | `romfs_manifest.tsv` |
| Vídeos Bink 2 | Oficiales 1280x720 a 25 FPS; los del conversor 480-720 x 360 a 25 FPS | Decodificador del propio juego, búferes de pocos MB | Cabeceras de `Songs/videos/*.bk2` (oficiales y `<salida del conversor>/0100EE4020D19003`) |
| `.nup` | 3 567 516 203 bytes a partir de 3401 MiB: **sin comprimir** (escrito en 4.3 s) | Archivo en almacenamiento | `WORK/nup.log` |
| Pack (código reescrito + shaders SPIR-V) | 216.9 MiB: `main.patched.bin` 138 MiB, `dmsh_vk.lib` 58 MiB, `sdk` 13 MiB, `subsdk0` 7 MiB | Mapeado desde el almacenamiento | `peanuts_pack.log`, `du` de `android-pack/` |
| Caché de texturas Vulkan | Variable, mínimo 512 MiB de límite | RAM del proceso / driver | `PN/dm/gfx/vk_android/vka_texlimit.h:19-21, 69-80` |
| Compilación de pipelines | "cientos de MB" por compilación en el driver | RAM del driver, transitoria | `PN/dm/gfx/vk_android/vka_psogate.h:9,19` |

Medida disponible: en el S24 Ultra el juego usó ~1.1-1.5 GB (`00_PLAN.md:70`). La página de estadísticas suma CPU y
GPU del proceso (`PN/android/app/src/main/java/dev/peanuts/ui/StatsView.java:762-766`), así que la cifra incluye texturas
y memoria del driver. Falta medir el pico en una canción completa con vídeo y cuatro micrófonos.

Presupuesto estimado en 6 GB (por verificar en el aparato): Android informa ~5.3-5.6 GiB de `MemTotal` y One UI deja
al juego en primer plano del orden de 2-2.5 GB antes de que lmkd empiece a cerrar procesos. El juego cabe; el margen
depende de los picos de compilación de pipelines y de no tener otras apps pesadas abiertas.

Que el `.nup` esté sin comprimir es importante: un archivo comprimido con zstd se descomprimiría en memoria (hasta
`DM_NUP_DISK_MB`=64 MiB por archivo, más una caché de 128 MiB) o en un temporal (`PN/docs/reference/memory.md:372-376`,
`PN/docs/env_switches.tsv:175-176`). **Mantener el `.nup` sin comprimir** (como ahora) ahorra RAM y CPU en el teléfono.

### 1.4 Interruptores de memoria

| Interruptor (`PN/docs/env_switches.tsv`) | Efecto | Uso en gama baja |
|---|---|---|
| `DM_MEM_FILEBACK` (:148), `DM_MEM_FILEBACK_RAM_GB` (:151) | Pools de shaders respaldados por archivo (el núcleo los descarta y relee en vez de guardarlos en zram). Activo por defecto con menos de 11 GiB | Ya activo en 6 GB. "RAM saver" del lanzador añade texturas: `DM_MEM_FILEBACK_KINDS=shader,texture` (:149), solo si lmkd cierra el juego (escribe en flash en cada carga) |
| `DM_VK_IMG_LIMIT_MB` (:581), `DM_VK_IMG_RESERVE_MB` (:586) | Límite fijo de la caché de texturas / reserva de RAM libre. Por defecto el límite se mide (RAM disponible, presupuesto Vulkan, presión PSI) | Dejar por defecto; usar `DM_VK_IMG_DIAG=10` (:579) para ver el límite real |
| `DM_VK_LOW_RAM` (:595) | Aplica las claves `low_ram_*` del perfil (si las hay) en cualquier aparato | Para pruebas A/B en el S24 Ultra |
| `DM_APP_POOL_MB` (:22) | Total de memoria que se informa al juego | A/B: ver si Unity dimensiona cachés por el total (no comprobado) |
| `DM_VK_PSO_PREP_MEM_MB` (:689) | Por debajo de 10 000 MiB de RAM, el paso "Preparing shaders" solo prepara programas ya vistos, no las listas del perfil (`PN/dm/gfx/vk_android/vka_pso.c:1556-1565`) | En 6 GB se aplica solo; `DM_VK_PSO_PREP=2` fuerza la lista completa (más RAM del driver) |
| `DM_VK_PREWARM_MEM_MB` (:676) | Los hilos de precalentamiento, salvo uno, esperan mientras `MemAvailable` < 2048 MiB | Se adapta solo |
| `DM_VK_PSO_SLOTS` (:691) | Compilaciones simultáneas; 1 en Turnip | Dejar en 1 |

## 2. GPU y driver

### 2.1 Requisitos duros

`Readiness.java:57-70` (tabla de 1.1). Sin `VK_EXT_map_memory_placed` el juego corre con sonido y pantalla negra
(`PN/android/README.md`, apartado "GPUs other than Adreno", punto 1); existe una alternativa por memoria exportada
(`DM_VK_FD_ALIAS`, `PN/docs/env_switches.tsv:521`) que solo se ha visto funcionar en el driver de sistema del Adreno 830.
Los drivers Qualcomm de teléfonos Adreno 6xx con Android 11-13 suelen ser Vulkan 1.1 y no traen mapas placed:
**en esa clase Turnip no es opcional**.

### 2.2 Turnip disponible (`drivers/`)

| Archivo | Contenido |
|---|---|
| `Turnip_v27.0.0-R2.zip` | `meta.json`: "Turnip 27.0.0-R2", descripción "StevenMXZ A7xx Android/Bionic", Vulkan 1.4.367, `minApi 28`. Biblioteca: Mesa 27.0.0-devel (git-2648b2059f) |
| `Turnip_v27.0.0-R2-Oneui.zip` | Mismo build; la biblioteca difiere en 21 bytes (variante del autor para One UI) |

- La tabla de dispositivos dentro de la biblioteca contiene `FD610`, `FD612`, `FD613`, `FD615`-`FD690` y `FD702`,
  `FD710`, `FD720`-`FD750` (cadenas de `libvulkan_freedreno.so`). Es decir, el código reconoce el Adreno 710 y el 610.
  Pero el autor lo publica como build "A7xx" y no hay prueba en esas GPU; el caso contrario ya se vio con otro build
  "a7xx-only" que daba `no Vulkan physical device` (`PN/android/README.md:202`).
- Builds conocidos como malos: solo Turnip v27.0.0-R3 (git-c5ef4bdfab) en Adreno 7xx; el R2 está limpio en el Adreno
  740 (`PN/android/app/src/main/java/dev/nxnative/android/KnownDrivers.java:40-45`). No usar R3.
- Alternativa para 6xx: el lanzador puede descargar "Mr. Purple Turnip", "in one build for Adreno 6xx, 7xx and 8xx"
  (`PN/android/app/src/main/java/dev/peanuts/ui/DriverActivity.java:68`, `DriverFetch.java:40`).
- Valores automáticos por driver (no hay ajustes por modelo de GPU): con Turnip, `DM_VK_PSO_SLOTS=1`,
  `DM_VK_SUBGROUP_GS=0`, `DM_VK_SHUFFLE_LDS=1`, etc.; el log los escribe como líneas `[auto]` (`PN/android/README.md`,
  "Per-driver defaults"). El reloj mínimo de GPU en Turnip va por KGSL (`DM_VK_GPU_FLOOR_KGSL`, `env_switches.tsv:552`).
- Rendimiento relativo: en el mismo juego la grabación de comandos cuesta 4.2-4.4 µs por draw en Turnip frente a 2.4
  en el driver Qualcomm (`PN/android/README.md:205`). Es coste de CPU; en Let's Sing (interfaz 2D y vídeo) el número de
  draws es bajo.

### 2.3 El cierre del driver de sistema

- Medido en el S24 Ultra con Qualcomm 762.1: cierre a los ~10 s en `libllvm-qgl.so` (`00_PLAN.md:71`). El mismo fallo
  está documentado para Batman: Arkham Knight en el mismo teléfono ("crashes (SIGSEGV) compiling a pipeline",
  `PN/dm/games/0100ACD0163D0000/README.md:58`). Es un fallo del compilador del driver, no del juego.
- No hay en peanuts un interruptor que lo evite; la solución documentada es Turnip. El lanzador ya avisa al jugar con
  el driver de sistema (`PN/docs/guides/gpu-drivers.md`, aviso "system-driver launch warning").
- En el A36 el driver de sistema es otra versión: vale la pena una prueba, pero planificar con Turnip.

### 2.4 Sobre "Snapdragon 610"

No existe un Snapdragon 610. Si se refiere a la serie 615/616/617 (2015, Adreno 405) no es viable: Turnip solo cubre
Adreno 6xx en adelante y esos teléfonos no llegan a Android 13. Si se refiere a un teléfono con **Adreno 610**
(Snapdragon 665/680/685): Turnip reconoce la GPU, pero su potencia es de otro orden (estimación de pruebas públicas:
menos de una décima parte del Adreno 750; no medido aquí) y suelen tener 4-6 GB. Objetivo realista ahí: 30 FPS a
720p o menos, sin garantía.

## 3. CPU, frecuencia de imagen y resolución

### 3.1 Dónde gasta CPU peanuts

| Trabajo | Dónde | Coste en gama baja | Control |
|---|---|---|---|
| Código del juego (Unity, FMOD, Bink) | Nativo ARM64 en hilos `0x<id>` | Bajo: un A78 a 2.4 GHz rinde varias veces un A57 a 1 GHz de la Switch | — |
| Empaquetado (reescritura del código, traducción de shaders) | **En el PC**: el APK de prueba se construye con `-PnxPackEngine=fake` (`scripts/peanuts_apk.sh`; `PN/android/app/build.gradle:60-65`) | Cero en el teléfono | Mantener así |
| "Preparing shaders" (partes de shader al caché del driver) | Teléfono, una vez por driver y biblioteca | Alto la primera vez (Super Mario Odyssey: 20 740 programas, 123 s en 4 hilos en un AYN Thor) | `DM_VK_PSO_PREP` (:687), `DM_VK_PSO_PREP_THREADS` (:690, 4 por defecto) |
| Pipelines nuevas durante el juego | Teléfono | Tirones si se compilan en el hilo de imagen | `DM_VK_PSO_ASYNC` (:682, 0 por defecto), precalentamiento `DM_VK_PREWARM` (:671) |
| Grabación Vulkan (hilo `vk-replay`) | Teléfono | Proporcional a los draws | Fijar núcleos rápidos ("Use fast cores") |
| Desentrelazado de texturas | Teléfono, 3 hilos auxiliares | Picos al cargar | `DM_VK_UPLOAD_MT` (:790) |
| Audio (renderizador en CPU + seguimiento de ritmo) | Teléfono | Bajo: remuestreador de 16 coeficientes; el estiramiento WSOLA solo con `PN_AUDIO_FOLLOW=2` | `PN_AUDIO_FOLLOW` |
| Micrófonos (`hle_audin.c`, USB isócrono) | Teléfono | Bajo | — |

Colocación de hilos: "Use fast cores" está apagado por defecto (`PN/android/app/src/main/java/dev/nxnative/android/Prefs.java:56`).
Encendido, `vk-replay` va a los núcleos de reloj máximo y el juego y el codificador a los de ≥75 % de ese reloj, nunca a
los pequeños (`PN/android/app/src/main/cpp/nxlaunch.c:570-611`). En un Snapdragon 6 Gen 3 (4 grandes + 4 pequeños) todo
quedaría en los 4 grandes: probar encendido y apagado.

### 3.2 Frecuencia de imagen

- `DM_FPS_TARGET` (:89) **no sirve aquí**: solo actúa en juegos con paso de imagen del reescritor (`FRAME_STEP`) o con
  límite de motor conocido (Unreal, etc.) (`PN/dm/games/README.md:289`). Unity no está entre ellos.
- `DM_FPS_LIMIT` (:85) **sí sirve**: espera antes de cada presentación, para cualquier juego en Android
  (`PN/dm/host/hle_fpslock.c:632-641, 714-725`). Unity avanza por tiempo real (`deltaTime`), así que a 30 FPS el juego
  debe mantener la velocidad; hay que verificar que letra, vídeo y puntuación sigan sincronizados y recalibrar la
  latencia del micrófono con el tope elegido.
- El lanzador muestra "Frame rate cap" por juego solo si el perfil tiene `fps_limit_present 1`
  (`PN/dm/games/README.md:319`); sin eso se fija con `DM_FPS_LIMIT` en el archivo de entorno o en Advanced.
- `DM_THERMAL_CAP=1` (:439): baja a 30 FPS mientras Android informa estado térmico severo; en Android es opcional por
  perfil (`thermal_cap 1`, `PN/dm/games/README.md:321`).
- Reloj mínimo de GPU: por defecto 100 % (`DM_VK_GPU_FLOOR`, :548). Con `DM_VK_GPU_FLOOR_AUTO=1` (:550) sigue la carga
  real: menos calor en un teléfono que ya va a 30 FPS.

### 3.3 Resolución

- Let's Sing no tiene filas `window_fn`, `res_levels` ni `render_cfg`, así que `DM_WINDOW_SIZE` (:818) no hace nada.
- **Modo consola**: `DM_OPMODE=0` (:293) o la fila "Console mode" del lanzador ("Handheld: up to 720p, lighter on the
  GPU", `PN/android/app/src/main/java/dev/nxnative/android/ScreenMode.java:21`). Es la palanca de resolución principal;
  falta confirmar que el reproductor Unity de Let's Sing cambia de 1080p a 720p con el modo (captura o líneas del log).
- **Escala de resolución**: `DM_RES_SCALE=0.75` o `0.5` (:373; fila "Resolution scale" del lanzador). Escala los
  destinos de render que llena la GPU; la interfaz y la letra pierden nitidez. Segunda opción tras el modo portátil.

### 3.4 Audio en el karaoke

`PN_AUDIO_FOLLOW` (por defecto 1) ajusta la salida de audio hasta un 1 % al ritmo de imágenes del juego
(`PN/dm/peanuts/peanuts_audiosync.h:9-12`). En un teléfono que no llega a su objetivo, eso desplaza tono y tiempo de la
canción respecto al reloj real, justo lo que mide la puntuación. Para Let's Sing conviene `PN_AUDIO_FOLLOW=0`, también
en el S24 Ultra. El log lo confirma con la línea `peanuts: the sound follows the game's pace: off`.

## 4. Perfil de gama baja propuesto

### 4.1 Archivo de entorno

Ruta en el teléfono (APK de prueba `dev.nxnative.android.lstest`):
`/sdcard/Android/data/dev.nxnative.android.lstest/files/env-0100EE4020D18000.txt`. Una línea `CLAVE=valor` por ajuste,
`#` para comentarios (`PN/android/app/src/main/java/dev/nxnative/android/GameActivity.java:1019, 1405-1411`); este
archivo se aplica después de los ajustes del lanzador y gana sobre ellos. Tras escribirlo con adb, `chmod 666`
(`GameActivity.java:1399`). El driver se elige mejor en el lanzador (Game settings > GPU driver), porque `DM_VK_DRIVER`
necesita la carpeta privada donde la app descomprime el zip.

Ordenado por efecto esperado:

```
# 1. Driver: Turnip 27.0.0-R2 elegido en Game settings > GPU driver (no en este archivo).
#    Si no aparece la GPU: probar la variante -Oneui, luego Mr. Purple Turnip (A6XX/A7XX/A8XX).

# 2. Modo portátil: 720p en lugar de 1080p (confirmar el cambio de resolución en el log o una captura)
DM_OPMODE=0

# 3. Tope de 30 FPS (solo si no se sostienen 60; comprobar sincronía de letra y puntuación)
DM_FPS_LIMIT=30

# 4. Audio siempre a velocidad real (karaoke): sin remuestreo ni estiramiento
PN_AUDIO_FOLLOW=0

# 5. Pipelines nuevas en segundo plano: sin tirones; un elemento puede faltar unos fotogramas
DM_VK_PSO_ASYNC=2

# 6. Reloj de GPU según la carga real (menos calor a 30 FPS) y tope térmico
DM_VK_GPU_FLOOR_AUTO=1
DM_THERMAL_CAP=1

# 7. Solo si 2 y 3 no bastan
#DM_RES_SCALE=0.75

# 8. Solo si lmkd cierra el juego (escribe texturas en el almacenamiento en cada carga)
#DM_MEM_FILEBACK_KINDS=shader,texture

# Diagnóstico durante las pruebas (quitar después)
DM_SHOW_FPS=1
DM_VK_IMG_DIAG=10
```

Notas:
- No hace falta tocar `DM_MEM_FILEBACK`, `DM_VK_PSO_SLOTS`, `DM_VK_PREWARM_MEM_MB` ni `DM_VK_PSO_PREP_MEM_MB`: con
  6 GB y Turnip ya toman los valores conservadores.
- "Use fast cores": probar encendido y apagado y quedarse con el que dé menos fotogramas largos (líneas `[longframe]`,
  `DM_LONGFRAME_THREADS`, :133).
- La primera partida en el teléfono nuevo será más lenta (preparación de shaders con su driver). Hacerla sin otras apps
  abiertas.

### 4.2 Cambios de perfil (`PN/dm/games/0100EE4020D18000/`, solo para el título 2026)

Por orden de interés; las filas `recommend` y `readiness` exigen un hecho medido y citado (`PN/dm/games/README.md:353`):

1. **`vk_prewarm.bin`**: semilla de precalentamiento con las claves de pipeline de partidas en el S24 Ultra con Turnip
   (`dm/tools/vk_prewarm.py seed 0100EE4020D18000 <run>.keys …`; `PN/dm/games/README.md:9`). El teléfono nuevo
   compila esas pipelines mientras muestra logos y menús en lugar de al entrar en una canción. Debe venir del mismo
   build del host y del mismo tipo de driver (Turnip) que se usará en el A36.
2. **`fps_limit_present 1`**: muestra "Frame rate cap" en Game settings para elegir 30/60 sin editar archivos.
3. **`thermal_cap 1`**: activa el tope térmico de serie para este juego.
4. **`recommend gpu.vendor=0x5143 driver=18`** (Turnip en Adreno), citando el cierre medido en el S24 Ultra.
5. **`readiness.tsv`** con `degraded ram_gib <n>` solo después de medir en un aparato de 6 GB.
6. **Claves `low_ram_*`** (`low_ram_img_cache_max_mb`, `low_ram_app_pool_mb`; `PN/dm/games/README.md:332-334`) solo
   si una prueba A/B (`DM_VK_LOW_RAM=1`, `DM_APP_POOL_MB`) muestra ahorro real; se aplicarían también al S24 Ultra.
7. **Modo portátil por defecto en poca RAM**: no es una clave del perfil sino la lista `PREFER_HANDHELD_LOW_RAM` de
   `ScreenMode.java:37-41` (cambio en Java). Alternativa sin código: elegirlo en el lanzador.

### 4.3 Qué se prepara en el PC y qué no

| Paso | Dónde | Estado |
|---|---|---|
| Importar el volcado a `.nup` (sin comprimir) | PC (`nximport`, `peanuts_build.py` paso 1) | Hecho (`WORK/nup.log`) |
| Reescribir código y traducir shaders a SPIR-V (pack) | PC (`scripts/peanuts_pack.sh` → `pack_android.py`; o `PN/peanuts/scripts/peanuts_build.py`, `PN/peanuts/docs/BUILDER.md`) | Hecho, 216.9 MiB |
| APK sin empaquetador en el teléfono | PC (`-PnxPackEngine=fake`) | Hecho (`scripts/peanuts_apk.sh`) |
| Semilla de precalentamiento | PC, a partir de partidas en el S24 Ultra | Pendiente (4.2, punto 1) |
| Copia al teléfono | adb (`push_pack*.log`) | Probado en el S24 Ultra |
| Caché de pipelines del driver (`vk_pipelines-<driver>-fp0.bin`) | **Solo en el teléfono**: es binario de la GPU concreta | Se genera en la primera partida; solo sería copiable entre aparatos con la misma GPU, el mismo driver y el mismo APK |

## 5. Simular gama baja en el S24 Ultra

El S24 Ultra no tiene root; eso marca qué se puede simular.

### 5.1 Memoria (posible)

1. Llevar al S24 Ultra a las ramas de código de un teléfono de 6 GB:
   ```
   DM_VK_PSO_PREP_MEM_MB=16000   # preparación de shaders como con menos de 10 000 MiB
   DM_MEM_FILEBACK=1             # pools de shaders respaldados por archivo, como con menos de 11 GiB
   DM_VK_LOW_RAM=1               # claves low_ram_* del perfil, si se añaden
   DM_VK_IMG_LIMIT_MB=768        # caché de texturas pequeña, prueba de esfuerzo
   DM_VK_IMG_DIAG=10
   ```
2. Presión real: ocupar RAM con un proceso "lastre" de datos aleatorios (para que zram no los comprima) hasta dejar
   `MemAvailable` al nivel de un teléfono de 6 GB con el sistema cargado (~2-2.5 GB libres). Requiere una herramienta
   pequeña que no está escrita. Riesgo: lmkd cerrará otras apps; reiniciar el teléfono después.
3. Medir: pico de RAM del juego en la página de estadísticas, `dumpsys meminfo` del proceso `:game`, líneas
   `image cache pressure`, y los cierres por memoria que lista el informe de preparación (`ReadinessActivity.java`,
   historial `ApplicationExitInfo`).

### 5.2 CPU (posible, optimista)

- Apagar "Use fast cores" (si no, la colocación periódica de `nxlaunch.c` deshace la máscara).
- `DM_VK_AFF_ALL=<máscara en decimal>` (:462; `PN/dm/gfx/vk_android/vka_worker.c:58-70`) fija todos los hilos del
  proceso a esos núcleos; los hilos creados después la heredan. Leer antes los relojes:
  `cat /sys/devices/system/cpu/cpu*/cpufreq/cpuinfo_max_freq`. Ejemplo: núcleos 0-3 → `DM_VK_AFF_ALL=15`.
- Para un Snapdragon 6 Gen 3, usar los 2 núcleos pequeños y los 2 intermedios más lentos. Sigue siendo optimista: un
  Cortex-A720 a ~3 GHz rinde más que un A78 a 2.4 GHz, y sin root no se pueden bajar frecuencias.
- `DM_LONGFRAME_THREADS` (:133) y la página de estadísticas dicen qué hilo se queda corto.

### 5.3 GPU (aproximada)

- `DM_VK_GPU_FLOOR=0` (:548): reloj según el regulador del sistema, sin mínimo forzado.
- `DM_VK_GPUPROF=120` (:545): tiempo de GPU por fotograma. Multiplicarlo por la diferencia estimada (del orden de 4-5
  para el Adreno 710 y más de 10 para el Adreno 610, cifras de pruebas públicas, no medidas aquí); para 30 FPS el
  resultado debe quedar por debajo de ~33 ms.
- `DM_RES_SCALE=2` (:373): cuatro veces más píxeles, como prueba de esfuerzo del relleno; no reproduce la geometría ni
  el ancho de banda de un chip menor.
- Opción sin verificar: Game Booster de Samsung ("Light" en el modo de rendimiento) si acepta la app como juego.

### 5.4 Lo que no se puede simular

El comportamiento del driver en el Adreno 710 o 610 (si Turnip R2 crea el dispositivo, si ofrece mapas placed, fallos
de dibujo propios de esa generación) y el driver de sistema del A36. Eso solo se resuelve con el aparato o con alguien
que lo tenga y comparta el informe de la comprobación de preparación (Settings > Readiness check > compartir).

## 6. Plan de prueba en el aparato real

1. Readiness check con el driver de sistema y con Turnip R2 (y la variante -Oneui): comprobar `vk.api` ≥ 1.3,
   `ext.VK_EXT_map_memory_placed`, `feature.memoryMapPlaced` y RAM informada.
2. Primera partida con el archivo de 4.1 sin las líneas 3, 7 y 8: medir FPS en menú, lista de canciones (vista previa
   Bink) y una canción completa.
3. Si baja de 60: añadir `DM_FPS_LIMIT=30`; si baja de 30: `DM_RES_SCALE=0.75`.
4. Una canción completa con puntuación y uno o dos micrófonos, recalibrando la latencia en el juego.
5. Anotar pico de RAM, temperatura y cierres; con esos datos, filas `readiness`/`recommend` del perfil (4.2).

## 5. Los mods en Android (2026-12-08: mismo mod que la Switch, con ganchos fijos)

peanuts-native no ejecuta los ganchos de exlaunch en tiempo de ejecución: reescribe `main`, la deja de solo lectura y no
implementa `svcSetProcessMemoryPermission` (`PEANUTS.md:228-230`). En vez de reescribir cada función en C, el mismo mod se
compila en una variante de **ganchos fijos** (`mods/skip_intro/build.sh --static`, `tools/static_hooks.py`):

- Un parche del ejecutable (`exefs_patches/letssing_mod/1C344DD17322D4FA3E8F50063340C7D0.ips`, formato IPS32) cambia la
  primera instrucción de cada función enganchada (13 en la v10) por un salto al `Callback` del mod, a la distancia que
  hay en la consola entre `main` y `subsdk9` (`main` 0x9857000 + `subsdk0` 0x681000 = 0x9ED8000).
- El módulo trae el trampolín de cada gancho (su `Orig`): la instrucción original (comprobada: no depende de dónde
  corre ni usa x16/x17) y un salto a la segunda por la base de `main`, que sale de una reubicación
  `R_AARCH64_RELATIVE` con sumando -0x9ED8000.
- peanuts ya sabe recolocar las dos cosas (`dm/tools/xmod.py`, filas b y ptr), como hace con Luminescent Platinum.
- En la consola y en Lichii la misma variante funciona igual (el cargador pone los módulos seguidos). Se probó
  completa en Lichii con `scripts/test_sala.sh` (`MOD=... MOD_IPS=...`).
- En Android no se instalan los ganchos de micrófonos de nn::audio: peanuts tiene los suyos (`hle_audin.c`) y el corte
  de 4 micrófonos va en `patches.py`.

**Red real** (`dm/host/hle_lan.c`, prueba `dm/host/tests/t_lan.c`): con `DM_NET=lan` (ya en los perfiles
`profiles/android-env/env-*.txt`) los sockets del juego son los de Android, con las estructuras y números de FreeBSD
del lado del juego (sockaddr con longitud, errores 35/36/61..., banderas, opciones de SOL_SOCKET, `FIONREAD`,
`O_NONBLOCK` 4). nifm informa la red como disponible y da la IP de la Wi-Fi. Cubre las dos rutas que usa el juego
(`nnsocket*`, `nn::socket::*` y los nombres de C `socket`, `recvfrom`, `sendto`, `ioctl`, `getifaddrs`...) y las firmas
antiguas que importa el mod. Sin `DM_NET` todo queda como antes (sin red).

| Función | Estado |
|---|---|
| 4 micrófonos | corte en `profiles/0100EE4020D18000/patches.py` |
| Saltar intro y final, canción aleatoria, amigos como jugadores, idioma | mod con ganchos fijos |
| Micrófono del celular del juego (CantaMic) y salas | mod + `DM_NET=lan` |
