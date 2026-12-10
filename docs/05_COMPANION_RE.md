# 05 · App companion (celular como micrófono) en Let's Sing 2026 para Switch (2026-12-08)

Estudio estático del binario `main` (IL2CPP, Unity 6000.0.25f1) y de `dump.cs`. Sin tráfico de red hacia
servidores de Voxler/Plaion y sin compilar nada. Todas las direcciones son RVA de `main` (las mismas que usa el mod
`skip_intro`). Los desensamblados anotados de trabajo se regeneran con `tools/dis_annot.py`.

## Resumen

1. **Qué hace**: el celular es un **micrófono** (audio PCM crudo por la red local) con algo de control: pausa,
   calibración, número/color de jugador, aviso de canción iniciada/terminada. No es mando ni sirve para pedir canciones.
   El código de red no tiene ninguna condición de plataforma: `CompanionAppManager.InitVx/StartVx` se llaman siempre
   desde `GameManagerAddressables.Awake`, y el servidor UDP arranca en cuanto la Switch tiene la red aceptada.
   Falta confirmar en los assets en qué pantalla está el componente que muestra el código (`LiteNetCodeGenerator`).
2. **Emparejamiento**: la consola hace `POST https://pet-2.voxler.fr/consoleconnect` con sus datos (IP local, puerto,
   título, SKU) en Base64 y recibe un **código**, que muestra tal cual en pantalla. La app del celular manda ese código
   a `POST /companionconnect` y recibe la IP local y el puerto de la consola. El servidor de Voxler solo hace de
   **punto de encuentro**: guarda la relación código → consola.
3. **Transporte**: directo por la red local, **UDP con LiteNetLib 0.9.5.x** (ProtocolId 11). La consola es el
   servidor. La clave de conexión de LiteNetLib es el propio código. Mensajes: 1 byte de tipo + carga útil, **sin
   cifrar** (el cifrado AES existe pero nunca se activa). Audio: **PCM con signo de 16 bits, little-endian, mono, a
   24 kHz** (el valor está fijo en el juego; el mensaje MIC_SPECS del celular se ignora). El juego lo remuestrea a la
   frecuencia del detector de tono.
4. **Servidor oficial**: sin él no se obtiene un código válido y la consola no acepta conexiones nuevas. Un sustituto
   solo necesita `POST /consoleconnect` (y `/companionconnect` si se quiere el mismo esquema para el celular). La URL
   base es un literal de cadena en los metadatos (`"https://pet-2.voxler.fr"`). Redirigirla no basta: es HTTPS con
   validación de certificado normal, y Unity 6 rechaza `http://` salvo que el proyecto lo permita (está el mensaje
   `"Insecure connection not allowed"` en `main`).
5. **Recomendación**: un gancho exlaunch pequeño sobre `WebCodeRequestRequest.HandleResponse` (`0x47508F0`) que
   sustituya la respuesta por una fabricada localmente (código propio). Con eso el juego hace el resto él solo:
   muestra el código, autoriza la conexión, crea el micrófono, lo asigna a un jugador y recuerda el emparejamiento.
   Nuestra app habla LiteNetLib 0.9.5 con la consola, en hardware y en emuladores. Detalles en "Plan propuesto".

## 1. Qué hace el companion

Interfaz `IMobile` (TypeDefIndex 3605) implementada por `Voxler.LiteNetNetworking.LiteNetMobile`. Métodos:
`SendStartMicrophone`, `SendStopMicrophone`, `SendAssignNum(string, Color)`, `SendUnassign`, `SendCalibration(float)`,
`SendSynchronizationSuccess/Error`, `SendShouldOverrideDevice`, `SendShouldUpdateLinkedAccount`, `SendPing`,
`SendStartSong(artist, title)`, `SendStopSong`, `SendEvent(NetworkMessageType, bool)`, eventos `OnAudioData` y
`OnReceiveMicSpecs`. Todo gira alrededor del micrófono; no hay entrada de botones ni selección de canciones.

Cadena de arranque (sin `#if` de plataforma en el código compilado):

| Paso | RVA | Nota |
|---|---|---|
| `GameManagerAddressables.Awake` → `CompanionAppManager.InitVx` | `0x4582674` → `0x48121F0` | siempre |
| `GameManagerAddressables.Awake` → `CompanionAppManager.StartVx` | `0x458269C` → `0x4812420` | espera el estado de red |
| lambda `<StartVx>b__6_0` | `0x4812810` | si `ConnectionStates.Connected (0)` y no arrancado: `NetworkController.Instance.StartVx()` |
| `User_OnNetworkErrorEvent` | `0x4812630` | si la red cae: `StopCompanionApp` (`0x4812500`) |
| `NetworkController.get_Instance` | `0x47FD9C0` | `GetComponentInChildren<LiteNetNetworkController>` del objeto de `CompanionAppManager` |
| `LiteNetNetworkController.StartVx` | `0x474B710` | `StartServer`, crea `ConsoleConnector`, lanza `AllowPairedInfos` |
| `LiteNetNetworkController.StartServer` | `0x474B980` | `NetManager.Start(puerto)` (`0x44ADDE0`) |
| `MicrophoneManagerLetsSing.InitVx` | `0x4598F60` | se suscribe a `OnMobileConnected/Disconnected/Paused/Resumed/Calibrated` |
| `MicrophoneManagerLetsSing.OnMobileConnect` | `0x4598900` | `new MicrophoneMobile(mobile)` (`0x4702330`), lo añade y llama a `MicrophoneConnect` |

En Switch, "Connected" es `ServicesManagerSwitch.CheckInternetConnection` (`MoveNext` `0x465ECA0`):
`NetworkInterfaceWrapper.IsNetworkAvailable/IsNetworkAccepted` (petición nifm aceptada). Sin red aceptada, el
servidor UDP no arranca.

Comparación con 2019 (PC, `re/pc2019/decomp`): `UNetDiscoveryServer` con UNet, descubrimiento por difusión en UDP
25000 (clave 59414264, JSON `{"gameId":"LS_2019",...}`), servidor en el puerto 4444, audio int16 crudo por un canal
`UnreliableSequenced`. Los números de mensaje ya eran los mismos (48 MIC_ON, 49 MIC_OFF, 50 PAUSE, 51 RESUME,
54 ASSIGN, 56 DISCONNECT). En 2026 el descubrimiento por difusión se reemplazó por el código del servidor y UNet por
LiteNetLib. `NetworkController` conserva las constantes `"LS_2019"`, `"TV_2019"` y `"LS_2018"` como restos.

## 2. Emparejamiento (consola ↔ servidor ↔ celular)

### Consola: `LiteNetCodeGenerator` (MonoBehaviour de la pantalla del código)

| Método | RVA | Comportamiento |
|---|---|---|
| `OnEnable` | `0x47FD7C0` | se suscribe al estado de red y a `OnMobileConnected`; si hace falta, genera código |
| `GenerateNewCode` | `0x47FDD70` | `codeState = Pending (1)`, espera red (`b__20_0` `0x47FE740`) y sesión iniciada (`b__20_1` `0x47FE870`) |
| `<GenerateNewCode>b__20_1` | `0x47FE870` | `ConsoleConnector.RequestCode(HandleResponse, GameGlobals.CurrentSku.ToString(), new string[0])` |
| `HandleResponse` | `0x47FE330` | si error o `success == false`: `codeState = Error (4)` y muestra `errorServer`; si va bien: `codeState = Valid (2)`, `pairingCode = Result.code`, `codeValidityStart = realtimeSinceStartup`, `connectionMessage = code` (sin formato), `AllowConnection(response)`, `currentData = response` |
| `Update` | `0x47FE1C0` | a los `CODETIMEOUT_S = 280` s (ctor `0x47FE730`) pasa a `Waiting (3)`, muestra `regenerateCode` y espera el botón 10 para pedir otro |
| `OnMobileConnected` | `0x47FDF30` | si el móvil entró con el código actual y no estaba guardado: `AddToLocalPersistance(currentData)` y pide un código nuevo |

Campos (estáticos): `pairingCode` (+0x0), `codeValidityStart` (+0x8), `codeState` (+0xC).
Instancia: `connectionMessage` LinkableString +0x20, `consoleConnector` +0x48, `CODETIMEOUT_S` +0x50,
`currentData` +0x58.

### Petición de la consola

- URL: `Connector.UpdateURLS` (`0x474E990`) y `ConsoleConnector.UpdateURLS` (`0x4750180`):
  `"https://pet-2.voxler.fr" + "/consoleconnect"`; ping: `"https://pet-2.voxler.fr" + "/ping"`
  (`Connector.Ping` `0x474EA70` no tiene llamadas).
- Constructor `ConsoleConnector(holder, titleId, localPort)` (`0x474BA50`), llamado desde `StartVx` con
  `titleId = GameConstants.GameName_Short` (= `"LetsSing2026"`, `GameConstants..cctor` `0x46D52E0`) y
  `localPort = LiteNetServerConfig.Port.ToString()`.
- Cuerpo (`GetPostDataForConsoleConnect` `0x4750380`; `GetPlatformSpecificPostData` `0x47506B0` está vacío):

```
Base64(UTF8("titleId=LetsSing2026&clientVersion=1.0&platform=<RuntimePlatform>"
            "&localIp=<a.b.c.d>&localPort=<puerto>&sku=<Base|Int|Fr|Ger|Spa|Aus|Uk>"))
```

  `platform` es `Application.platform.ToString()` (en Switch, `"Switch"`). `localIp` viene de `IPManager.GetIP(IPv4)`
  (`0x474F9E0`) → `SGEWrapper.GetLocalIp()` (`0x47FA290`, nativa; IP actual de nifm).
- Envío: `WebRequest<T>.GetWebRequestObject` (`0x39BBB10`): con cuerpo, `UnityWebRequest.PostWwwForm(url, cuerpo)`
  (`0x613B780`; `Content-Type: application/x-www-form-urlencoded`, Unity escapa el texto, así que `+ / =` del Base64
  llegan como `%2B %2F %3D`); sin cuerpo, `UnityWebRequest.Get` (`0x613B480`). Sin cabeceras propias (`headers = null`),
  sin `timeout` ni `CertificateHandler` (`<SendAsyncCoroutine>d__8.MoveNext` `0x3605CC0`).
- Errores (`HandleResponseInternal` `0x39BB990`): texto de error `"503 Service Unavailable"` → `Maintenance (1)`,
  `"403 Forbidden"` → `BadParameter (3)`, cualquier otro → `UnknownError (4)`.

### Respuesta que espera la consola

`WebCodeRequestRequest.HandleResponse` (`0x47508F0`): `JsonUtility.FromJson<ConsoleConnectResponse>(texto)`; si
`success`, `Decode()` (`0x47506C0`): `Result = JsonUtility.FromJson<ConsoleConnectResult>(UTF8(Base64Decode(result)))`.

```json
{ "success": true, "message": "", "result": "<Base64 de {\"code\":\"...\",\"seed\":0,\"encKey\":\"\",\"authKey\":\"\"}>" }
```

| Clase | Campos (desplazamiento) |
|---|---|
| `VoxlerCompanionResponse` | `bool success` 0x10, `string message` 0x18 |
| `ConsoleConnectResponse` | `string result` 0x20 (Base64), `ConsoleConnectResult Result` 0x28 |
| `ConsoleConnectResult` | `string code` 0x10, `int seed` 0x18, `string encKey` 0x20, `string authKey` 0x28 |

`seed`, `encKey` y `authKey` se guardan pero no se usan para nada en esta versión (ver sección 3).

### Lado del celular (código de la app oficial presente en el binario, sin llamadas desde el juego)

- `AppConnector.UpdateURLS` (`0x4750CF0`): `"https://pet-2.voxler.fr" + "/companionconnect"`.
- `AppConnector.GetPostDataForCompanionConnect` (`0x4750EE0`):
  `Base64(UTF8("pairingCode=<código>&companionCode=<appId>&clientVersion=1.0&platform=<RuntimePlatform>"))`.
- Respuesta: igual que la anterior, con `result` en Base64 de `CompanionConnectResult`:
  `code` 0x10, `gameLocalIp` 0x18, `gameLocalPort` 0x20 (int), `seed` 0x24, `encKey` 0x28, `authKey` 0x30,
  `platform` 0x38, `titleId` 0x40, `sku` 0x48, `version` 0x50.

### Emparejamientos guardados

`LiteNetNetworkController.<AllowPairedInfos>d__65.MoveNext` (`0x474E750`), lanzado en `StartVx`: lee la lista
guardada (`Connector.GetPersistedPairingInfos<ConsoleConnectResponse>`) y vuelve a autorizar cada `Result.code`
(`AddAutorizedConnectionCode`). Por eso un celular ya emparejado puede reconectarse con su código antiguo sin pasar
por el servidor (mientras la IP de la consola siga siendo la misma). Se guarda en PlayerPrefs, en una lista JSON
cifrada con 3DES; la clave es el MD5 de `"%v3xb9dB}dPPtk,!"` (`Encryption..cctor` `0x474F960`, `Encrypt`
`0x474F120`). La cadena `"VoxlerCompanionPairingInfos"` (literal `0x852A0A0`) es casi seguro la clave de
PlayerPrefs. Este cifrado solo protege lo guardado en local, no la red.

## 3. Transporte después de emparejar

### Conexión

- Biblioteca: LiteNetLib, `NetConstants.ProtocolId = 11`, con `IPv6Mode`, `MtuOverride`, `UseSafeMtu` y
  `DisconnectOnUnreachable` → rama 0.9.5 (probablemente 0.9.5.2). La 1.x usa otro ProtocolId y no conectaría.
- La consola es el servidor: `LiteNetServer` (`StartServer` `0x4747F80`, puerto en +0xA8, copiado por
  `ConfigureEntity` `0x4747F50` de `LiteNetServerConfig.Port` +0x18). El **número de puerto está en el asset**
  `LiteNetServerConfig` (ScriptableObject en romfs) y no en el código. Lo envía la consola al servidor (`localPort`).
  Formas de saberlo: extraer el asset de romfs, leerlo en tiempo de ejecución (`ConsoleConnector.localPort` +0x40,
  cadena) o, en emulador, ver el puerto UDP que abre el proceso al llegar al menú (`ss -ulpn`).
- `LiteNetEntity.OnConnectionRequest` (`0x4746860`): rechaza si la entidad no acepta conexiones; pasa los
  `IRequestControl` del asset (`ClientNumberRequestControl` limita el número de peers con `_maxUserCount`;
  `AuthorizedCodeRequestControl` compara con un `_code` fijo del asset, si es que alguno lo usa); lee
  `request.Data.PeekString()` y, si `_checkConnectionCodes`, exige que esté en `_acceptedCodes`. Luego
  `RegisterCode(endpoint, código)` y `Accept()`. **La clave de conexión de LiteNetLib (`Connect(ip, puerto, clave)`)
  es el código emparejado.** Lo confirma `LiteNetClient.Connect(string ip, int port, string code)` (`0x4743090`).
- `LiteNetEntity.OnNetworkReceiveUnconnected` (`0x4747DD0`) es un `ret`: no hay descubrimiento por difusión. La IP
  solo llega por el emparejamiento.
- Al conectar: `LiteNetNetworkController.OnPeerConnected` (`0x474C370`) crea `LiteNetMobile(peer, this)` (`0x4748B20`),
  le pone `ConnectionCode`, lo registra y dispara `OnMobileConnected` → `MicrophoneManagerLetsSing.OnMobileConnect`
  crea el `MicrophoneMobile`. No hay ninguna comprobación de cuenta ni de PlayFab en este camino.

### Formato de los mensajes

Cada datagrama de usuario es `[byte tipo][carga]` (`LiteNetEntity.Send` `0x4746120` / `0x47463E0`, `Send<T>`
`0x2444AA0` = `Put(tipo)` + `INetSerializable.Serialize`). Tipos de datos según `NetDataWriter/Reader` de LiteNetLib
(little-endian; `float` IEEE 754; `string` con el formato de cadena de LiteNetLib 0.9.5, conviene usar la propia
biblioteca). Cifrado: `EncryptAndSend` (`0x4746610`) y `OnNetworkReceive` (`0x4747410`) solo cifran si hay un
`IEncryptor` registrado para el peer; `RegisterEncryptorForPeer` (`0x4744EA0`) y el constructor de
`AES256AuthEncryptor` (`0x4740460`) **no tienen ninguna llamada**, así que el tráfico va en claro.

`NetworkMessageType` (TypeDefIndex 3629) y quién lo usa:

| Valor | Nombre | Sentido | Carga | Manejo en la consola |
|---|---|---|---|---|
| 48 | MIC_ON | consola → cel. | — | `MicrophoneMobile.Start` (`0x4702610`): empezar a enviar audio |
| 49 | MIC_OFF | consola → cel. | — | parar el audio |
| 50 | PAUSE | cel. → consola | — | `OnMobilePaused` |
| 51 | RESUME | cel. → consola | — | `OnMobileResumed` |
| 54 | ASSIGN | consola → cel. | string `"J1"`… (término `Players/Info_J{n}`), Color = 4 float RGBA | jugador asignado |
| 56 | DISCONNECT | cel. → consola | — | `OnMobileDisconnected` |
| 57 | CALIBRATION_NEW | consola → cel. | float | calibración propuesta |
| 58 | CALIBRATION_SAVED | cel. → consola | float | `OnMobileCalibrated(mobile, valor)` |
| 59 | AUDIO_DATA | cel. → consola | int16 n_bytes + n_bytes de PCM | `LiteNetMobile.OnReceiveData` (`0x4748E00`) |
| 60 | DEVICE_ID | cel. → consola | `MobileData`: byte tipo (0 Android, 1 iOS), string DeviceID, Device, OS | vincula el teléfono a la cuenta PlayFab del jugador |
| 61/62 | LINK_SUCCESS/ERROR | consola → cel. | — / error PlayFab | resultado de la vinculación |
| 63 | SHOULD_OVERRIDE_DEVICE | consola → cel. | string | el teléfono ya está en otra cuenta |
| 64 | OVERRIDE_DEVICE | cel. → consola | datos del dispositivo | desvincula y vuelve a vincular |
| 65/66 | (SHOULD_)UPDATE_LINKED_ACCOUNT | ambos | byte tipo + string id | `LinkDevice(..., forceLink = true)` |
| 67 | UNASSIGN | consola → cel. | — | jugador quitado |
| 68 | PING | ambos | int | la consola devuelve el mismo int (`SendPing`) |
| 69 | NETWORK_QUALITY | cel. → consola | int | `OnMobileNetworkQualityChanged(mobile, valor == 0)` |
| 70 | MIC_SPECS | cel. → consola | int frecuencia, byte canales | se registra en el log; el manejador del micrófono (`0x4702890`) es un `ret` |
| 71 | START_SONG | consola → cel. | string artista, string título | |
| 72 | STOP_SONG | consola → cel. | — | |
| 73–77 | VIP, PAUSE_INGAME, LOADING_INGAME, RESULT_INGAME, CALIBRATING | consola → cel. | bool inicio | `SendEvent` |

Despacho: `LiteNetNetworkController.OnMessageReceived` (`0x474C830`), tabla de saltos de 21 entradas en
`0x644794E` (archivo `+0x100`). 52, 53, 55, 57, 61–63, 65 y 67 no tienen manejador al recibir (53 INFOS ya no se usa).

### Audio

- `AUDIO_DATA`: `[0x3B][int16 LE n][n bytes PCM16 LE]`. El lector copia los n bytes en un búfer fijo de 4096
  (`LiteNetMobile` ctor: `byte[0x1000]` en +0x58 y `byte[2]` en +0x60), así que **n ≤ 4096** (≤ 2048 muestras).
  Recomendado: 20 ms = 480 muestras = 960 bytes por paquete, que entra en un datagrama sin fragmentar.
- `MicrophoneMobile` ctor (`0x4702330`): `Type = Mobile (1)`, `infos.channels = 1`, `infos.systemrate = 24000`.
  `GetData` (`0x4702BF0`): si `systemrate / channels` (24000) difiere de `GameConfig.MicrophoneFrameRate` (+0x98),
  llama a `Microphone.Resample` (`0x4702FF0`). Por lo tanto el celular debe mandar **mono a 24 kHz**; otra
  frecuencia daría un tono equivocado porque `MIC_SPECS` se ignora.
- `UpdateAudioData` (`0x47034B0`) acumula hasta 48000 muestras; la energía se calcula por paquete
  (`AudioData.Energy`). `KaraokeManager.UpdateVx` (`0x4591368`) pasa las muestras a `SGEWrapper.setUserSamples`
  igual que con un micro FMOD. `SGEWrapper.initLibrary(GameConfig.MicrophoneFrameRate)` (`0x45829DC`).
- Sin compresión (ni Opus ni otro códec) y sin tono precalculado: el detector de tono corre en la consola.

## 4. ¿Hace falta el servicio oficial? ¿Qué tendría que hacer un sustituto?

Sin una respuesta válida a `/consoleconnect` no hay código, `AllowConnection` no se llama y ninguna conexión nueva pasa
el control de código. Lo único que lo evita son los emparejamientos guardados de sesiones anteriores. El servicio
oficial es imprescindible para emparejar con el juego sin modificar.

Un sustituto mínimo:

- `POST /consoleconnect`: decodificar el formulario (urldecode + Base64), guardar
  `{código → localIp, localPort, titleId, sku, platform}` y responder el JSON de la sección 2 con un código nuevo.
  HTTP 200; en errores, 503/403 producen los mensajes que el juego conoce.
- `POST /companionconnect` (solo para nuestra app; el formato es libre si la app también es nuestra):
  buscar el código y devolver `gameLocalIp` y `gameLocalPort`.
- `GET /ping`: no lo usa nadie en esta versión.

Dónde está la URL y cómo redirigirla:

| Vía | Detalle | Problema |
|---|---|---|
| Literal en metadatos | `"https://pet-2.voxler.fr"` (slot `0x8533C38`; `"/consoleconnect"` `0x850E270`, `"/companionconnect"` `0x850E260`, `"/ping"` `0x850E298`). Las constantes C# `SERVER_ADRESS`, `ADDRESS_PREFIX` y `PING_ENDPOINT` se plegaron en el literal ya concatenado | se puede cambiar en `global-metadata.dat` (romfs, LayeredFS) o escribiendo otro `Il2CppString*` en el slot en tiempo de ejecución (como hace `skip_intro` con `0x85204E0`) |
| DNS (hosts de Atmosphère o del PC) | `pet-2.voxler.fr` → servidor propio | HTTPS: el certificado tiene que validar contra los CA de la consola; en hardware no es viable sin parchear `ssl` |
| `http://` | evita TLS | Unity 6 bloquea HTTP sin cifrar salvo que el proyecto lo permita (no se sabe; está el texto `"Insecure connection not allowed"`) |
| Emulador | hosts del PC + CA propia en el almacén de confianza del sistema | depende de cómo valide certificados el `ssl` del emulador; **por verificar** |

No hay ninguna configuración en romfs ni descargada (`ls2026-open.voxler.fr/config/{0}.json`) que contenga esta URL:
está en el código.

## 5. Plan propuesto: nuestra app como micrófono real, con la pantalla de código del juego

### Gancho (exlaunch, sirve igual en Switch y en emuladores)

**Opción A (recomendada): sustituir la respuesta.** Gancho trampolín en
`WebCodeRequestRequest.HandleResponse` (`0x47508F0`, `object HandleResponse(this, CompanionErrors p_error,
string p_text, MethodInfo*)`): ignorar `p_error` y `p_text`, crear con `String.CreateString(sbyte*)` (`0x49B8410`,
`this = null`) el JSON

```json
{"success":true,"message":"","result":"<Base64 de {\"code\":\"<CÓDIGO>\",\"seed\":0,\"encKey\":\"\",\"authKey\":\"\"}>"}
```

y llamar al original con `p_error = 0`. A partir de ahí el juego hace todo: decodifica, muestra el código, lo autoriza
(`AllowConnection` → `AddAutorizedConnectionCode`), crea el micro al conectar, lo guarda y pide otro código.
- `<CÓDIGO>` lo elige el mod. Para que la app no necesite servidor, conviene meter en el código la dirección: por
  ejemplo, último octeto de la IP + 4 dígitos al azar (`23-4817`), o IP y puerto completos en base 32. La IP la da
  `IPManager.GetIP(0)` (`0x474F9E0`, devuelve `string`) y el puerto, `ConsoleConnector.localPort` (+0x40 del
  `ConsoleConnector` en `LiteNetCodeGenerator` +0x48, o `LiteNetNetworkController` +0x30).
- La petición HTTP real sigue saliendo. Para no contactar con Voxler se puede, además, cambiar el slot
  `0x8533C38` por `"https://127.0.0.1"` (falla enseguida) o enganchar `ConsoleConnector.RequestCode`.

**Opción B: saltarse la red del todo.** Gancho en `ConsoleConnector.RequestCode` (`0x4750280`): no llamar al
original y, en su lugar, llamar directamente a `LiteNetNetworkController.AuthorizeConnectionForCode(string)`
(`0x474BEE0`, público, sin llamadas en el juego) y poner el texto con `Linkable<string>.set_Value` (`0x27C7A10`), más
`codeState = 2` y `codeValidityStart`. Hace más cosas a mano que la A (estáticos de `LiteNetCodeGenerator`,
persistencia), así que la A es más simple y robusta.

Otras RVA útiles para el mod y para depurar:

| Qué | RVA |
|---|---|
| `LiteNetEntity.AddAutorizedConnectionCode(string, bool)` | `0x4745C20` |
| `LiteNetEntity.OnConnectionRequest` (registrar código o IP rechazados) | `0x4746860` |
| `LiteNetNetworkController.OnPeerConnected` / `OnMessageReceived` | `0x474C370` / `0x474C830` |
| `LiteNetMobile.OnReceiveData` / `HandleMicSpecs` | `0x4748E00` / `0x4748EF0` |
| `MicrophoneMobile` ctor (24000 Hz) / `GetData` / `Microphone.Resample` | `0x4702330` / `0x4702BF0` / `0x4702FF0` |
| `MicrophoneManagerLetsSing.OnMobileConnect` | `0x4598900` |
| `LiteNetCodeGenerator.HandleResponse` / `GenerateNewCode` / `Update` | `0x47FE330` / `0x47FDD70` / `0x47FE1C0` |
| `LiteNetServer.ConfigureEntity` (puerto en +0xA8) | `0x4747F50` |
| `GameConstants..cctor` (`"LetsSing2026"`, `"0100ee4020d18000"`) | `0x46D52E0` |

Para la edición: el mod solo afecta a la edición 2026 (comprobar el ID de título, como el resto de mods).

### App del celular (puede ampliar `mic/android/` "LetsSing Mic" con un modo "Companion")

1. Obtener IP y puerto: a partir del código (si el mod los mete en él) o de un servidor propio.
2. Cliente **LiteNetLib 0.9.5.2** (MIT): `Connect(ip, puerto, clave = código)`. En Kotlin habría que portar la parte
   mínima del protocolo (ConnectRequest/Accept, Ping/Pong, Ack del canal fiable, Disconnect). Es más seguro usar el
   código C# de la biblioteca (.NET para Android) o portar comprobando contra él.
3. Tras conectar: opcionalmente `MIC_SPECS` (70: int 24000, byte 1) y `PING` (68) cada segundo; la consola lo devuelve.
4. Al recibir `MIC_ON` (48), enviar `AUDIO_DATA` (59): `[0x3B][int16 960][480 muestras int16 LE, mono, 24 kHz]` cada
   20 ms, con entrega Unreliable o Sequenced. Parar con `MIC_OFF` (49).
5. Mostrar jugador y color con `ASSIGN` (54) y `UNASSIGN` (67); `START_SONG`/`STOP_SONG` (71/72) para la interfaz.
6. Enviar `PAUSE`/`RESUME` (50/51) al pasar a segundo plano y `DISCONNECT` (56) al salir.
7. **No enviar `DEVICE_ID` (60)**: dispara la vinculación del teléfono con la cuenta PlayFab del jugador, y para el
   micrófono no hace falta.

### Condiciones y riesgos

- La consola necesita la red aceptada por nifm (`IsNetworkAccepted`) y la sesión iniciada (`UserProfile.SIGNINSTATUS`)
  para generar un código; sin red, el servidor UDP no arranca. Una Wi-Fi sin salida a internet puede fallar la prueba
  de conexión de la Switch.
- Consola y celular deben estar en la misma red local y sin aislamiento entre clientes (el aislamiento de AP corta UDP).
- Emuladores: el servidor UDP se abre con los sockets del emulador (puerto del host) y `GetLocalIp` devuelve la IP que
  da su nifm; hay que comprobar que coincide con la IP del PC en la LAN y abrir el puerto en el cortafuegos.
- `MicrophoneFrameRate` (GameConfig +0x98) y el puerto (LiteNetServerConfig +0x18) están en assets: **pendiente**
  confirmarlos (romfs o en tiempo de ejecución). Si `MicrophoneFrameRate` vale 24000, no hay remuestreo.
- Falta encontrar en los assets la pantalla que contiene `LiteNetCodeGenerator`, es decir, desde qué menú se ve el
  código en la versión de Switch.

## Evidencias

### Cadenas (stringliteral.json, dirección del slot)

```
0x8533C38 "https://pet-2.voxler.fr"     0x850E270 "/consoleconnect"    0x850E260 "/companionconnect"
0x850E298 "/ping"                        0x8538538 "titleId="           0x850BD70 "&clientVersion="
0x850E458 "1.0"                          0x850BDE8 "&platform="         0x850BDC0 "&localIp="
0x850BDC8 "&localPort="                  0x850BE00 "&sku="              0x85364E8 "pairingCode="
0x850BD78 "&companionCode="              0x850EAD8 "503 Service Unavailable"   0x850EA78 "403 Forbidden"
0x852A0A0 "VoxlerCompanionPairingInfos"  0x8521E00 "RequestCode Response Error : "
0x852C248 "[LiteNetEntity].OnConnectionRequest rejected, wrong Connexion code."
0x852C2B0 "[LitenetNetworkController] Server Start"
0x851CBA8 "LiteNetMobile SendStartMicrophone - IsConnected?"
"[OnReceiveMicSpecs] Error SampleRate : {0} NumChannels : {1}"  (válido: canales 1..2 y frecuencia ≥ 8000)
```

### dump.cs (líneas)

- `CompanionAppManager` 507588; `IMobile` 504578; `AudioData` 504485; `NetworkMessageType` 505371;
  `LiteNetCodeGenerator` 505198; `MicrophoneManager` 510087; `MicrophoneMobile` 556978; `Microphone` 557416;
  `GameConfig` 557501 (`MicrophoneFrameRate` +0x98); `LiteNetEntity` 566815; `LiteNetEntityConfig` 567024
  (`Port` +0x18, `UpdateTime` +0x1C, `AcceptIncomingConnexionRequests` +0x20, `CheckConnectionCodes` +0x21,
  `ConnexionRequestControl` +0x28, `BroadcastReceiveEnabled` +0x30, `UnconnectedMessagesEnabled` +0x31,
  `OutgoingDeliveryMethod` +0x32); `LiteNetMobile` 567257; `LiteNetNetworkController` 567567;
  `Voxler.Companion.*` 567808–568430; `GameConstants` 548079; `NetConstants` (ProtocolId 11) ~1329000.

### Fragmentos de desensamblado clave

`LiteNetMobile.OnReceiveData` (`0x4748E00`):
```
GetBytes(lengthBytes, 0, 2)            ; int16 n
n = BitConverter.ToInt16(lengthBytes, 0)
GetBytes(audioDataReader, 0, n)        ; búfer de 4096
audioData.Length = n / 2
for i: audioData[i] = ToInt16(audioDataReader, 2*i)
OnAudioData(ref audioData)
```

`MicrophoneMobile..ctor` (`0x4702330`), final:
```
4702464: mov w8, #0x5dc0      ; 24000
470246c: stur w8, [x19, #-0x4] ; infos.systemrate (+0x2C); infos.channels (+0x28) = 1 más arriba
```

`LiteNetNetworkController.AllowConnection` (`0x474D340`):
```
ldr x8, [x1, #0x28]   ; response.Result
ldr x0, [x0, #0x20]   ; _liteNetServer
ldr x1, [x8, #0x10]   ; Result.code
b   AddAutorizedConnectionCode(code, false)
```

`LiteNetEntity.OnConnectionRequest` (`0x4746860`), camino de aceptación:
```
PeekString(request.Data) → código
if (_checkConnectionCodes) HashSet<string>.Contains(_acceptedCodes, código) o rechaza
RegisterCode(request.RemoteEndPoint, código); ConnectionRequest.Accept()
```

Llamadas inexistentes (búsqueda de `BL` con `xrefs.py`): `RegisterEncryptorForPeer` `0x4744EA0`,
`AES256AuthEncryptor..ctor` `0x4740460`, `AppConnector.SendCode` `0x4750DF0`, `Connector.Ping` `0x474EA70`,
`LiteNetNetworkController.AuthorizeConnectionForCode` `0x474BEE0`. `Encryption.Encrypt/Decrypt` solo se llaman
desde `Connector.SavePersistedList` / `GetPersistedPairingInfos` (persistencia local).

### Nota sobre las herramientas

`herramientas_analisis/il2cpp_work/dis2.py` resuelve mal las entradas de la GOT cuando la instrucción `adrp` está en
los últimos 0x100 bytes de una página (RVA `& 0xFFF >= 0xF00`): `main.elf` está desplazado 0x100 y `llvm-objdump`
calcula la página con la dirección desplazada. Hay que restar 0x1000 a la página en esos casos. La versión corregida
era un script temporal (`tools/dis_annot.py` hace lo mismo). Las anotaciones de este documento ya
están corregidas.
