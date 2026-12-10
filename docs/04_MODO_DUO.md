# 04 · Salas a distancia y celulares como micrófono (2026-12-08)

## Celular como micrófono: dos caminos

| Camino | Con qué | Cómo llega la voz | Estado |
|---|---|---|---|
| **Micrófono propio del juego** (recomendado) | Switch o PC con el mod v8 | el juego tiene un servidor UDP (LiteNetLib 0.9.5) para celulares; el mod le da el código sin el servidor oficial; CantaMic habla ese protocolo | probado en Lichii con la clase Java de la app: J1, canción entera puntuada |
| Receptor LSMIC | PC sin el mod (Lichii con `EDEN_MICS=auto` y `mic/host/lsmic_host.py`) o el Android de pruebas (peanuts, fuente "wifi" de `hle_audin.c`) | el emulador ve al celular como un micrófono USB más | probado con celulares simulados |

**Micrófono propio del juego** (detalles de ingeniería inversa en `docs/05_COMPANION_RE.md`):
- El juego muestra el código en el menú principal, arriba a la derecha ("Code appli"); sin red dice "Hors ligne".
- Mod v8 (`source/companion.cpp`): gancho en `ConsoleConnector.RequestCode` (0x4750280) que apunta la petición a
  `https://127.0.0.1:9` (nunca sale al servidor oficial) y guarda el puerto (`localPort`, 3074); gancho en
  `WebCodeRequestRequest.HandleResponse` (0x47508F0) que sustituye la respuesta por una de éxito con un código propio:
  `<último número de la IP>-<3 cifras al azar>`, por ejemplo `48-570`. El juego hace el resto: lo muestra, lo autoriza,
  acepta la conexión, crea el micrófono, asigna el jugador y recuerda el emparejamiento.
- CantaMic (`CompanionClient.java`, y `mic/companion/ls_companion.py` para pruebas): ConnectRequest con el código como
  clave, ack del canal fiable, pong, audio `[59][int16 960][480 muestras PCM16 mono 24 kHz]` cada 20 ms solo mientras el
  juego pidió `MIC_ON`. Captura a 48 kHz y baja a 24 kHz con un filtro de 3 coeficientes. Nunca manda `DEVICE_ID` (60),
  que vincularía el teléfono con la cuenta en línea del jugador.
- La app encuentra la consola sola (difusión `LSLINK1 FIND` al puerto 47810, que el mod contesta con `cport` y `ccode`);
  si la red filtra la difusión, se escribe el código y la app saca la IP de la primera parte (misma red que el celular).
- El juego tiene un umbral de voz para asignar: un tono a -11 dBFS no bastó, a -8,7 dBFS sí. CantaMic tiene control de
  volumen (×0,5 a ×4).
- Con el mod, la app oficial de celular deja de poder emparejarse (el código ya no viene de su servidor); los
  emparejamientos que ya tenía guardados siguen valiendo.

**En Lichii** (parche `patches/lichii/0003-network-fionread-and-defaults.patch`):
- El juego lee su socket en "modo manual": cada fotograma pregunta cuántos bytes hay (`Ioctl FIONREAD`) y solo lee si no
  es 0. Lichii no implementaba `Ioctl` (devolvía siempre 0), así que el juego nunca recibía nada del celular aunque la
  conexión pareciera abierta. Ahora `FIONREAD` y `FIONBIO` funcionan; en UDP cuenta todos los datagramas en cola, como
  la consola (Linux cuenta solo el siguiente).
- Lichii viene en modo avión: sin red el juego no abre su servidor de celulares. La compilación de Let's Sing lo trae
  apagado y elige la interfaz con ruta por defecto.

## Salas (cada uno con su copia, como Just Dance Now)

```
 Casa de Ana                                   Casa de Beto
  CantaMic ── LSLINK1 (UDP 47810) ──> consola     CantaMic ──> consola
     │            (le pasa la sala)       │           │            │
     └────────── TCP 47900, JSON ──> lsroom_server.py <───────────┘
```

**Servidor** (`room/lsroom_server.py`, protocolo 2; `room/test_room.py` recorre 18 casos):
- Salas con código de 4 caracteres sin ambigüedades (`CODE_CHARS`). Una sala vacía se guarda 10 minutos; quien vuelve
  con el código la recupera aunque se haya borrado.
- Clientes "game" (el mod) y "phone" (la app). Un celular y su consola comparten una ficha (`link`) que la app genera:
  así el servidor sabe qué celular controla qué consola, y el celular del anfitrión puede dar la salida.
- La canción de la sala es la que abre el juego del anfitrión. Los demás entran a la misma; si abren otra, el servidor
  les contesta `song ok:false` y el mod los deja cantar solos. Si el anfitrión sale de la canción, la sala vuelve a elegir.
- Salida: el anfitrión (app o ZL+ZR) o la sala sola con `--auto-start-all-ready`; instante común a 3 s, que cada juego
  convierte a su reloj con ping/pong. Puntuaciones cada segundo y final; la sala queda "terminada" con el podio.
- Límites contra abusos: 8 juegos y 16 celulares por sala, 200 salas, 400 clientes, 40 mensajes por segundo, líneas de
  8 KB, 45 s sin mensajes cierra la conexión. Un mensaje raro nunca tira el servidor.
- Compatibilidad: el mod v7 (`hello` con `group`) sigue funcionando: el grupo es el código de la sala.

**Mod v8** (`source/duo.cpp`):
- Sin `duo.ini` ni app no hace nada: sus dos hilos esperan. Arrancan cuando el juego tiene red (pide el código) o en la
  primera lista de canciones, nunca desde `exl_main` (el juego aborta con 2002-6459 si se toca fs antes de `nnMain`).
- Hilo de la red local: UDP 47810, `LSLINK1 FIND` (contesta plataforma, nombre, sala, puerto y código del micrófono del
  juego), `LSLINK1 ROOM` (servidor por IP, puerto, código, ficha, nombre: la app resuelve el nombre del servidor),
  `LSLINK1 LEAVE`.
- Hilo del servidor: se reconecta solo; con otra sala, cierra y entra a la nueva. JSON con o sin espacios.
- Retiene `StartSong` (Classic 0x47A3C90, Feat/Simple 0x47A3590) hasta la salida; ZL+ZR del anfitrión = salida, de un
  invitado = cantar solo; nunca más de 10 minutos.
- Puntos en vivo: `IngameLayoutSetter` (+0xB8) → `NbPlayers` (+0x20) y `Players` (+0x28) → `Player.Stats` (+0x90) →
  `Score` (+0x20) / `ScoreMax` (+0x28).

**Prueba completa en Lichii** (`scripts/test_sala.sh`, 2026-12-08, sin `duo.ini`): el celular simulado creó la sala
FE9D y se la pasó a la consola por la red local; la consola abrió "BIRDS OF A FEATHER" (canción de la sala), el amigo
simulado entró a la misma, los dos listos, el celular dio la salida y la consola empezó a los 2998 ms; 479
puntuaciones y el final (36,1 %). La voz entró por el micrófono propio del juego con el cliente de prueba.

## Amigos como jugadores de tu juego (mod v9)

Cada amigo de la sala aparece en el juego de los demás como un jugador más, con su puntaje real:

- `source/remote.cpp`: un "teléfono virtual" por amigo (hasta 3), un cliente LiteNetLib del propio mod que se conecta a
  `127.0.0.1:<puerto del juego>` con el código del menú, como cualquier celular. Hilo propio, paquetes cada 20 ms.
- Selección de jugadores (`PlayerSelection4P.UpdateVx`, 0x4620DB0): a los 5 s sin ventanas (los de casa cantan
  primero) o con ZL+ZR o `LSLINK1 ADD` (botón "Sumar amigos" de CantaMic), cada teléfono virtual canta 330 Hz a
  unos -7 dBFS durante 4 s y el juego le asigna el siguiente jugador; el anfitrión acepta el avatar con A. Solo en
  Classic (`GameManager.CurrentGameMode` +0x50 == 1): en Feat los equipos son de dos.
- Durante la canción el teléfono virtual manda silencio (solo una vez asignado: un micrófono sin jugador nunca se lee
  y llenar su búfer congeló el juego una vez) y el mod escribe el puntaje del amigo:
  - `PlayerStats.Score/ScoreMax` y `TeamStats.ScoreTeam/ScoreTeamMax` (en Classic cada jugador es un equipo del
    mismo índice) con `Linkable<int>.set_Value` llamado por la tabla virtual (ranura 5, con su `MethodInfo`; con
    `MethodInfo` nulo el juego se cerró);
  - el máximo es el mayor `ScoreMax` de la canción (el del amigo se quedaba en 0 porque no canta aquí);
  - al final, justo antes de `PlayerStats.CompileData` (0x46B6740) y `TeamStats.CompileData` (0x46B6EE0), se
    escriben los valores sin `set_Value` (la pantalla de la canción ya se está yendo: llamarlo congeló el juego).
    La pantalla de resultados lee `TeamStats` (`PlayerResultClassic.InitVx`), y `CompileData` calcula
    `porcentaje = ScoreTeam / ScoreTeamMax × 100` y la medalla.
- Los puntajes que manda cada consola excluyen a sus amigos (cada consola informa solo de los suyos); cada medio
  segundo.

Prueba (`scripts/test_sala.sh`, 2026-12-08): el amigo simulado entró solo como J2 a los 5 s, en la canción la barra de
abajo mostró a J1 y J2 avanzando, y en los resultados: J1 25 032 (bronce) y J2 97 000 (medalla máxima), lo que mandó
su consola.

**Bloqueos encontrados y corregidos.** Los hilos del mod (prioridad mayor que la del juego) compartían datos con
cerrojos de espera activa: si el hilo que tenía el cerrojo era de menor prioridad y del mismo núcleo, no volvía a
correr y la consola dejaba de mandar puntajes (el servidor la desconectaba). `nn::os::Mutex` con el `MutexType` de
exlaunch también se colgó. Ahora `net::Lock`: si está ocupado duerme 50 µs, lo que deja correr al que lo tiene.

## Pendiente

- Probar el mod v8 en la Switch (permiso de SD con `MountSdCardForDebug`, red real) y CantaMic en un celular real.
- Instalar el servidor en un equipo propio con el puerto TCP 47900 abierto: `room/deploy/deploy.sh` (host en `LS_DEPLOY_HOST`).
- La voz del amigo no viaja (su línea de notas queda vacía): solo su puntaje.
- Android (peanuts-native): cargar el mod, y que su red tenga `FIONREAD` como la consola.
