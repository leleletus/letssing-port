# 03 · Un adaptador USB estéreo = dos jugadores (estudio, 2026-12-01)

Objetivo: que un adaptador de audio USB estéreo con dos micrófonos (izquierdo y derecho) cuente como **dos jugadores**
en Let's Sing 2026, de modo que 2 adaptadores = 4 jugadores. Se estudia como mod del juego (ganchos exlaunch en
consola/Citron/Eden) y como lógica del anfitrión en el port Android (peanuts-native).

Solo lectura: no se ha tocado ningún archivo del juego, no se ha compilado ni enviado nada a la consola.
Juego: base `0100EE4020D18000` + actualización v131072, Build ID `1C344DD17322D4FA3E8F50063340C7D0`, IL2CPP metadata v31,
Unity 6000.0.25f1. **Todas las direcciones son RVA de esta build** (en `main.raw` el archivo va +0x100). Lo que no está
comprobado se marca **[sin verificar]**.

## Conclusiones

1. **Dónde se mezcla**: en `Voxler.MicrophoneFmod.Update` (`0x4701B10`). Media de **todos** los canales por cuadro
   (`sum(c)/channels`, no solo `(L+R)/2`) escrita en `data` (+0x70), y `Energy` (+0x18) = RMS del bloque. La capa FMOD
   de Switch no mezcla nada: pasa los 2 canales de `audin` tal cual.
2. **Cómo llegan a SGE**: el único llamador de `SGEWrapper.setUserSamples` (`0x47F9F10`) es `KaraokeManager.UpdateVx`
   (`0x4591270`): para cada jugador `i < numHumanPlayers`, si `MicrophonesAssigned[i]` existe, no es `Fake` y está
   `Started`, llama a su `GetData` virtual (ranura 15) y a `setUserSamples(i, data, n)`. El índice de SGE es el
   **índice de jugador** (clave de `MicrophonesAssigned`), no el del micro.
3. **Hallazgo importante: `MaxMicrophones = 2`**. El constructor de `MicrophoneManager` (`0x4597460`: `mov w8,#2`;
   `str w8,[x19,#0x20]`) lo fija a 2, el campo **no** está serializado en la escena (comprobado en el bundle) y nadie más
   lo escribe dentro del gestor. `OnRecordListChangedImpl` no crea más micros FMOD cuando ya hay 2. Es decir: **en Switch
   el juego solo admite 2 micrófonos USB**; el 3.º y 4.º jugador solo pueden ser celulares. Esto afecta a **todas** las
   vías (mod de consola y anfitrión Android): para 4 jugadores por USB hay que subirlo a 4 (parche de 1 instrucción).
4. **El juego rechaza dos micros con el mismo `DriverId`** al asignar (`AssignMicrophone`, "Microphone already assigned
   to a player : DriverId"). Un micro "virtual" para el canal derecho necesita un `DriverId` propio.
5. **Mod de consola: viable en software** con dos diseños: (A) ganchos IL2CPP en `MicrophoneFmod`/`MicrophoneManagerLetsSing`
   (8 funciones, sin crear objetos gestionados desde C++: el segundo micro lo crea el propio juego llamando dos veces a
   `CreateFmodMicrophone`), o (B) virtualizar `nn::audio::AudioIn` dentro del proceso (13 funciones del SDK: el mismo
   algoritmo que ya tiene `hle_audin.c`). B depende menos de la build.
6. **Anfitrión (Android/PC): más simple y ya casi hecho**. `hle_audin.c` (árbol de trabajo de peanuts-native) ya parte un
   dispositivo UAC estéreo en dos micrófonos (`DM_MIC_UAC_SPLIT`, y por defecto para el adaptador SingStar `1415:0000`).
   Para pasar de 2 a 4 jugadores **solo falta** el parche `MaxMicrophones 2 → 4` en el perfil del juego.
7. **Consola real: [sin verificar] si el `audin` de Horizon entrega L y R separados** de un dispositivo UAC1 estéreo.
   FMOD solo exige 48 kHz / 2 canales / PCM16 y nunca elige canales; si el sistema mezcla o duplica, ningún mod del juego
   puede separarlos. Hay que medirlo antes de escribir el mod (sección 4).

## 0. Método y herramientas nuevas (en `tools/`)

- `dis_il2cpp.py <il2cpp_work> 0xINI [0xFIN]`: como `dis2.py`, pero (1) olvida la página `adrp` cuando el registro se
  sobrescribe (dis2 anotaba cargas de campos como ranuras de la GOT: p. ej. `ldr x8,[x0,#0xb8] <== AddressablesVx...`),
  (2) recalcula la página con el pc real (objdump la calcula con el pc del ELF, +0x100), (3) nombra `bl` con `names.json`
  y los ayudantes del runtime, y (4) marca `*TypeInfo` / `->static_fields`. No importa nada de la carpeta del juego
  (se ejecuta con `python3 -I`).
- `vcall_scan.py <il2cpp_work> 0xVTABLE_OFF 0xRANURA_GOT [ventana]`: llamadas virtuales `ldp/ldr x9,[x8,#off]` cerca de
  la carga de un `TypeInfo` (heurística; hay que revisar cada resultado).
- `unity_find_component.py <aa/Switch> <Clase> <patrón>`: vuelca en crudo los MonoBehaviour de una clase en los bundles
  de Addressables (UnityPy del venv del conversor, `FALLBACK_UNITY_VERSION = 6000.0.25f1`).

Reglas IL2CPP comprobadas en esta build:
- vtable en `klass + 0x138`, 16 bytes por ranura (`methodPtr`, `MethodInfo*`): `ranura N → 0x138 + 16·N`. Confirmado en
  8 llamadas (GetData 15→`0x228`, SetVolume 16→`0x238`, IsConnected 7→`0x1a8`, Destroy 6→`0x198`, get_PlayerIndex
  4→`0x178`, set_PlayerIndex 5→`0x188`, ConvertVolume 9→`0x1c8`, GetNbFmodMicrophone 19→`0x268`).
- Estáticos: `klass + 0xb8` → bloque de estáticos; `klass + 0xe4` ≠ 0 = cctor hecho.
- Ayudantes: `0x75BE00` init de metadatos, `0x75C050` class init, `0x75BD30` write barrier, `0x75C1E0` object_new,
  `0x75BF70` array_new (`new short[n]`), `0x75C070` box.
- `List<T>`: `_items` +0x10, `_size` +0x18. Array: longitud +0x18, datos +0x20. `FMOD.Sound`/`Channel` son structs de
  un puntero (`handle`); sus métodos reciben `&campo` como `this`.

## 1. Mezcla de canales y camino hasta SGE

### 1.1 Campos

| Clase | Campo | Offset | Nota |
|---|---|---|---|
| `Voxler.Microphone` | `DriverId` (int) | 0x10 | índice de driver FMOD = posición en `ListAudioIns` |
| | `Started` (bool) | 0x14 | `UpdateVx` y `KaraokeManager` solo usan micros `Started` |
| | `Energy` (float) | 0x18 | RMS del último bloque; lo usa "Mantén la nota" |
| | `_PlayerIndex` | 0x1C | -1 = libre |
| | `Connected` (bool) | 0x20 | |
| | `Type` (enum) | 0x24 | 0 Microphone, 1 Mobile, 2 Fake, 3 None |
| | `infos` (MicrophoneInfos) | 0x28 | `channels` 0x28, `systemrate` 0x2C, `name` 0x30 |
| | `resampleddata` (short[5000]) | 0x38 | creado en `Microphone..ctor` (`0x4702480`) |
| | `volume` | 0x40 | volumen del retorno (monitor) |
| `Voxler.MicrophoneFmod` | `channel` (FMOD.Channel) | 0x48 | canal que reproduce la grabación (monitor) |
| | `Sound` (FMOD.Sound) | 0x50 | sonido usuario en bucle, 1 s |
| | `maxnumsamples1` / `maxnumsamplestotal` | 0x68 / 0x6C | estadísticas |
| | `data` (short[5000]) | 0x70 | creado en `Start`, anulado en `Stop` |
| | `datalength` (int, **bytes**) | 0x78 | `len1` (+`len2`) del lock |
| | `recorddelta`, `lastrecordpos`, `soundlength` | 0x7C, 0x80, 0x84 | en cuadros |
| | `samplesrecorded`, `samplesplayed` | 0x88, 0x8C | |
| | `adjustedlatency`, `driftthreshold`, `desiredlatency`, `actuallatency`, `minRecordDelta` | 0x90–0xA0 | `desired = rate·50/1000` |
| | `audioSpectrum`, `shouldcreateAudioSpectrum`, `nFreqBins` | 0xA8, 0xB0, 0xB4 | marcador de tono de la selección de jugadores |
| `MicrophoneManager` | `MaxMicrophones` (uint) | 0x20 | **2** |
| | `MicrophonesAssigned` (Dictionary<int,Microphone>) | 0x48 | clave = índice de jugador |
| | `Microphones` (List<Microphone>) | 0x50 | |
| `MicrophoneManagerLetsSing` | estáticos: `NbMobilesConnect` +0x0, `OnRecordListChangedEventRaised` +0x4 | | |

### 1.2 `MicrophoneFmod.Update` (`0x4701B10`, ranura 11) — aquí se mezcla

```
getRecordPosition(DriverId, out pos)                                   ; 0x4701b80
recorddelta = pos - lastrecordpos (con vuelta por soundlength); samplesrecorded += recorddelta
si recorddelta != 0xFFFFFFFF: minRecordDelta = recorddelta; adjustedlatency = max(recorddelta, desiredlatency)
si !channel.hasHandle && samplesrecorded >= adjustedlatency:
    playSound(Sound, FmodManager.Instance.micChannelGroup(+0x38), false, out channel); setVolume(volume ?: 0.001)
    si shouldcreateAudioSpectrum: audioSpectrum.Create(this, nFreqBins)
si channel.hasHandle:
    samplesplayed += pos - playpos
    Sound.lock(lastrecordpos·ch·2, recorddelta·ch·2, out p1, out p2, out len1, out len2)    ; 0x4701d1c
    datalength = 0; n1 = (len1/2)/ch; n2 = (len2/2)/ch
    si 0 < n1 < 5000:                                                     ; 0x4701d58..d98
        datalength = len1
        para i < n1: data[i] = (short)(Σ_c p1[i·ch+c] / ch); E += (data[i]/32767)²     ; 0x4701e10..e60 = MEZCLA
        si n2 ≥ 1 y n1+n2 ≤ 4999: datalength = len1+len2; igual con p2 → data[n1+i]
    Energy = sqrt(E / (n1[+n2]))
    Sound.unlock(p1, p2, len1, len2)                                      ; 0x47021f8
lastrecordpos = pos
```

Distinto del 2019: media generalizada a `ch` canales, búfer de 5000, guarda de 4999 cuadros y espectro.

### 1.3 `MicrophoneFmod.GetData(out nbsamples)` (`0x4701A60`, ranura 15)

`nbsamples = datalength / channels / 2` (cuadros). Si `GameConfig.Instance+0x98` (frecuencia que espera SGE) ≠
`infos.systemrate`, `Microphone.Resample` (`0x4702FF0`) a `resampleddata` (+0x38) y devuelve ese; si no, `data`.

### 1.4 `KaraokeManager.UpdateVx(float)` (`0x4591270`) — único llamador de `setUserSamples`

```
si SGEWrapper.isStarted():
  para i en 0 .. GameGlobals.numHumanPlayers-1 (estático +0x10):
    si MicrophoneManager.Instance.MicrophonesAssigned.ContainsKey(i):
      m = MicrophonesAssigned[i]
      si m.Type != Fake y m.Started:
        d = m.GetData(out n)                 ; vtable 0x228 (0x45914d0)
        SGEWrapper.setUserSamples(i, d, n)   ; 0x4591368
  SGEWrapper.update(dt)
```

`xrefs.py`: `setUserSamples` solo tiene ese llamador; `SGESetUserSamples` (`0x47F99A0`) se llama desde `setUserSamples`.
`SGEWrapper.init(numHumanPlayers)` sale de `KaraokeManager.Init` (`0x4590AF4`).

### 1.5 La capa FMOD de Switch no mezcla (`fmod_output_nnaudio.cpp`)

- `recordStart` (`0x95F430`): `InitializeAudioInParameter` y solo fija la frecuencia (48000, de la constante
  `{2, 48000, 2, 4096}` en `0x61FDBD0`); `OpenAudioIn(AudioIn*, nombre, param)` (versión **sin evento**); exige
  `GetAudioInSampleRate == 48000`, `GetAudioInChannelCount == 2`, `GetAudioInSampleFormat == 2`, si no devuelve 0x1C.
  Cuatro `AudioInBuffer` de `channels << 10` = 2048 bytes (512 cuadros estéreo) y `StartAudioIn`.
- `getRecordPosition` (`0x95F7A0`): vacía `GetReleasedAudioInBuffer` y cuenta búferes × 512 cuadros.
- `recordLock` (`0x95F810`): devuelve un puntero **directo** a los datos del `AudioInBuffer` actual
  (`GetAudioInBufferDataPointer`); `recordUnlock` (`0x95F8A0`) lo vuelve a encolar. Los dos canales llegan al `Sound`
  del juego tal como los da `audin`.
- Eden (copia en `third_party/eden`, `audio_in_system.cpp:77`): `channel_count = in_params.channel_count <= 2 ? 2 : 6`.

## 2. Creación, lista y asignación de micrófonos

### 2.1 Cuándo se crean: `OnRecordListChangedImpl` (`0x45978E0`)

Llamado solo desde `LateUpdate` (`0x4599AC0`) cuando el callback FMOD puso `OnRecordListChangedEventRaised`. Tres fases:

```
1) para cada m en Microphones: si !m.IsConnected() (vtable 0x1a8):
       si m.Connected: MicrophoneDisconnect(m)      ; 0x4598010
       m.Destroy() (0x198); quitar = quitar + m     ; luego Microphones.Remove(cada uno)
2) para i en 0 .. getRecordNumDrivers-1:
       getRecordDriverInfo(i, nombre(50), ..., rate, ..., channels, state)
       si !(state & CONNECTED): seguir
       si algún m.DriverId == i: seguir                       ; FmodExists en línea (0x4597e04)
       si Instance.GetNbFmodMicrophone() (vtable 0x268) >= Instance.MaxMicrophones (+0x20): seguir   ; 0x4597e5c
       CreateFmodMicrophone(i, rate, channels, nombre)        ; 0x4597e78
3) para cada m: si m.IsConnected() y !m.Connected: MicrophoneConnect(m)   ; 0x4598700
```

`GetNbFmodMicrophone` (`0x459BA20`) cuenta los `Type == 0` de la lista.

### 2.2 `CreateFmodMicrophone(int DriverId, int systemrate, int channels, string name)` (`0x4598270`)

`CREATESOUNDEXINFO{length = rate·ch·2 (1 s), numchannels = ch, defaultfrequency = rate, format = PCM16}`,
`createSound("", LOOP_NORMAL|OPENUSER (0x402))`; si OK: `new MicrophoneFmod(sound, DriverId, {ch, rate, name})`
(`object_new` + `.ctor` `0x4701510`), `Microphones.Add`, `SetVolume(ConvertVolume(SaveCore+0x1c))`. Sin comprobaciones
propias: llamarlo dos veces con el mismo `DriverId` crea dos objetos con dos `Sound` distintos.

`MicrophoneFmod..ctor`: `audioSpectrum = new AudioSpectrum()`, `Microphone..ctor` (`resampleddata = new short[5000]`,
`_PlayerIndex = -1`), `DriverId`, `Started = 0`, `Energy = 0`, `volume = 0`, `Type = 0`, `infos`.

### 2.3 `MaxMicrophones = 2`

- `MicrophoneManager..ctor` (`0x45973E0`): `0x4597460 mov w8,#0x2` (bytes `48 00 80 52`) + `0x4597464 str w8,[x19,#0x20]`.
- No es un valor de escena: el único `MicrophoneManagerLetsSing` está en `basegame_scenes_all.bundle` (path_id 1081); tras
  `m_Name` vienen directamente 4 PPtr (`OnMicrophoneDisconnectEvent`, `OnMicrophoneConnectEvent`,
  `CalibrationMicrophoneByPlayer`, `CalibrationMicrophonePresets`), sin el `uint` → campo no serializado.
- Dentro de `MicrophoneManagerLetsSing` solo se lee: tope de creación (`0x4597e58`) y `GetNumDrivers(Connected)`
  (`0x459868c`, deja de contar drivers conectados al llegar al tope). **[sin verificar]** que ninguna otra clase lo escriba.
- FMOD lista como mucho 4 dispositivos (`ListAudioIns(buf, 4)` en `getRecordNumDrivers` `0x95F2C0`) y el juego admite
  4 jugadores (`GameGlobals.MAX_PLAYERS_AMOUNT = 4`, `PlayerSelection4P`, celulares). Con 4 el resto del flujo es el mismo
  que ya usan los celulares; **[sin verificar]** en partida que nada más dependa de "≤ 2 micros FMOD".

### 2.4 Métodos de `MicrophoneFmod` que usan `DriverId`

| Método | RVA (ranura) | Qué hace |
|---|---|---|
| `IsConnected` | `0x47017A0` (7) | `getRecordDriverInfo(DriverId).state & CONNECTED` |
| `Start` | `0x4701820` (8) | si `isRecording(DriverId)` → devuelve false **sin** tocar `Started`; si no: latencias, `Started = 1`, `data = new short[5000]`, `recordStart(DriverId, Sound, loop)`, `getLength`; devuelve `res == OK` |
| `Stop` | `0x47019A0` (9) | espectro, `channel.stop`, `data = null`, `Started = 0`, `Energy = 0`, `recordStop(DriverId)` |
| `Update` | `0x4701B10` (11) | 1.2 |
| `Destroy` | `0x4701760` (6) | si `Started`: `Stop()` (virtual); `Sound.release()` |
| `SetVolume` | `0x4702240` (16) | `volume`, y el del canal monitor si existe |
| `GetSpectrum` / `GetSpectrumMaxIndex` / `CanGetAudioSpectrum` | `0x4701690` / `0x47016F0` / `0x4701700` | sin canal: null / 0 / false (comprobado `AudioSpectrum.GetSpectrumMaxIndex` `0x44C1250` con `dataLength = 0` → 0) |

FMOD con un id fuera de rango (comprobado): `SystemI::recordStart` (`0xA4A3D8`) e `isRecording` (`0xA4A648`) devuelven
`0x1F` (`FMOD_ERR_INVALID_PARAM`) si `id < 0` o `id >= numdrivers` (`[sys+0x694]`), sin tocar la salida. `recordStop` y
`getRecordDriverInfo` con id inválido: **[sin verificar]** (probablemente igual).

### 2.5 Flujo "Mantén la nota para asignarte"

- `PlayerSelectionBase.StartVx` (`0x4622E30`): `StartMicrophones(false)` (`0x4623028`) → arranca **todos** los micros
  (`StartMicrophones` `0x45998D0`: con `onlyAssigned` solo los de `PlayerIndex != -1`).
- `PlayerPSCareer.UpdateEnergyProgress` (`0x461D780`): para cada micro de `Microphones` **sin jugador**
  (`get_PlayerIndex == -1`), clave = **índice en la lista**: si `Energy < GameConfig+0x250` se borra la entrada, si no
  `EnergyProgress[idx] += deltaTime`.
- `PlayerPSCareer.UpdateVx` (`0x461D4B0`): toma la entrada de mayor progreso; barra = `2·progreso`; si
  `progreso >= GameConfig+0x254` y el micro es `Type 0` (o un celular conectado) → `AssignPlayer(kvp)` (`0x461DA30`):
  sonido, `MicrophoneManager.Instance.AssignMicrophone(this.index, Microphones[kvp.Key])` (vtable `0x1e8`), `Next()`.
- `AssignMicrophone(int PlayerIndex, Microphone)` (`0x459A600`): recorre `MicrophonesAssigned`; para un `Type 0`,
  **si otro `Type 0` asignado tiene el mismo `DriverId` → `LogError("Microphone already assigned to a player : DriverId")`
  y no asigna**; si `PlayerIndex` ya existe, error. Si no: `MicrophonesAssigned.Add`, `set_PlayerIndex`, calibración por
  jugador (`CalibrationMicrophoneByPlayer[PlayerIndex] = CalibrationMicrophonePresets[Type]`), analítica.
- `PlayerPSCareer.Update` (`0x461E670`): medidor = `clamp(sqrt(Energy)·4)`; marcador de tono con `GetSpectrum` /
  `GetSpectrumMaxIndex`.
- Número de casillas de jugador: `GetNbMicrophonesConnected` (`0x459B9B0`) = `NbMobilesConnect + GetNumDrivers(true)`,
  es decir **cuenta drivers FMOD, no objetos**. Lo usan `PlayerPS.ResetVx` (`0x461BCD4`: compara ese número con el
  índice de la casilla y los jugadores de `GameGlobals`), `PlayerPSCareer.StartVx`, `PlayerSelectionBase.StartVx/StopVx/
  OnMicrophoneConnect/OnMicrophoneDisconnect`, `PlayerSelectionManager.CheckHelper` (llamadas halladas con
  `vcall_scan.py 0x258`).
- En partida: `InGame.<StartAudio>` (`0x47A1A84`) y `InGame.ResumeVx` (`0x47A0630`) llaman `StartMicrophones(true)`:
  **solo los asignados**. `InGame.PauseVx` (`0x47A0808`) y `InGame.StopSong` (`0x47A0AB0`) llaman a `StopMicrophones`.

### 2.6 Qué necesita un micro "virtual" (canal derecho) para que la interfaz muestre J2

| Requisito | Por qué | Cómo |
|---|---|---|
| Estar en `Microphones`, `Type = 0` | "Mantén la nota" recorre esa lista; `Type 0` se asigna sin más | segundo `CreateFmodMicrophone` |
| `DriverId` distinto del real | `AssignMicrophone` rechaza el mismo `DriverId`; `FmodExists` compara con el índice de driver | `0x100 + id` (fuera de 0..3) |
| `IsConnected()` = el del maestro | si da false, la fase 1 lo destruye y lo quita | gancho |
| `Connected = true` | lo pone la fase 3 (`MicrophoneConnect`) si `IsConnected` | automático con el gancho |
| `Energy` propia (canal R) | medidor y "Mantén la nota" | el gancho de `Update` del maestro |
| `Started = 1`, `data` y `datalength` propios | `KaraokeManager` lee `Started` y `GetData` | gancho de `Start` + `Update` del maestro |
| Que el maestro grabe aunque solo el esclavo esté asignado | en partida solo arrancan los asignados | `Start` del esclavo arranca al maestro |
| Una casilla más en la pantalla | `GetNbMicrophonesConnected` cuenta drivers | gancho (+ esclavos conectados) |
| `MaxMicrophones ≥ 4` | si no, el 2.º adaptador no se crea (2 objetos ya ocupan el tope) | parche 2 → 4 |

## 3. Diseño del mod

### 3.0 Común a todas las vías: `MaxMicrophones` 2 → 4

Una instrucción: `0x4597460` `48 00 80 52` (`mov w8,#2`) → `88 00 80 52` (`mov w8,#4`). Formas:
- exlaunch: `exl::patch::CodePatcher(0x4597460).WriteInst(...)` en `exl_main`, o escribir `Instance+0x20 = 4` en el
  gancho de `CreateFmodMicrophone`/`InitVx`.
- Atmosphère sin mod: `atmosphere/exefs_patches/<nombre>/1C344DD17322D4FA3E8F50063340C7D0.ips` en formato **IPS32**
  (la dirección pasa de 16 MB), desplazamiento `0x4597460 + 0x100` = `0x4597560` (convención de Atmosphère: offsets del
  NSO descomprimido con cabecera) **[sin verificar en consola]**.
- peanuts-native: `dm/games/0100EE4020D18000/patches.py`, mismo formato que Subnautica:
  `'1c344dd17322d4fa3e8f50063340c7d0': [(0x4597460, '48008052', '88008052', 'MaxMicrophones 2 → 4')]`.
- Patrón para otras builds: en `MicrophoneManager..ctor`, `mov w8,#2` seguido de `str w8,[x19,#0x20]`. Solo 2026: el
  2019 tiene `MaxMicrophones = 4u` en C#. No se toca nada de otras ediciones.

### 3.1 Diseño A: ganchos IL2CPP (pareja maestro/esclavo)

El maestro es el `MicrophoneFmod` real (canal izquierdo, graba de FMOD); el esclavo es un segundo `MicrophoneFmod`
creado **por el propio juego** (canal derecho), que nunca toca FMOD salvo su `Sound` sin usar. Una tabla nativa de hasta
2 parejas `{master*, slave*}`; todo corre en el hilo principal de Unity (UpdateVx, LateUpdate, interfaz; el callback
FMOD solo pone un indicador).

| Gancho | RVA | Firma (C++) | Qué hace |
|---|---|---|---|
| `CreateFmodMicrophone` | `0x4598270` | `bool(Mgr*, int id, int rate, int ch, Il2CppString* name, const void* mi)` | `Max = max(Max,4)`; `ok = Orig(...)`; si `ok && ch == 2 && Partir(name) && NbFmod < Max`: `master = Microphones[last]`; `Orig(...)` otra vez → `slave = Microphones[last]`; `slave->DriverId = 0x100 + id`; alta en la tabla |
| `MicrophoneFmod.Update` | `0x4701B10` | `void(Mic*, const void*)` | esclavo: `return`. Maestro: `prev = lastrecordpos`; `Orig`; si `datalength > 0`: `Sound.lock(prev·4, recorddelta·4)` (wrapper `0x1FE3830`), mismas guardas que el juego (`0<n1<5000`, `n1+n2≤4999`), `master.data[i] = L`, `slave.data[i] = R`, dos RMS, `slave.datalength = master.datalength`, `Sound.unlock` (`0x1FE3850`). Si no hubo datos: `slave.datalength = 0` |
| `MicrophoneFmod.Start` | `0x4701820` | `bool(Mic*, const void*)` | esclavo: si `!master->Started` → `Orig(master)`; `Orig(slave)` (con id virtual FMOD responde 0x1F: el juego ya pone `Started = 1` y crea `data` él mismo, sin asignaciones desde C++); devuelve `slave->Started` |
| `MicrophoneFmod.Stop` | `0x47019A0` | `bool(Mic*, const void*)` | esclavo: sin FMOD: `Started = 0`, `Energy = 0`, `datalength = 0`, `true`. Maestro: `Orig` y deja a su esclavo con `datalength = 0`, `Energy = 0` |
| `MicrophoneFmod.IsConnected` | `0x47017A0` | `bool(Mic*, const void*)` | esclavo: `DriverId` del maestro un momento → `Orig` → restaurar; sin maestro: false |
| `MicrophoneFmod.Destroy` | `0x4701760` | `void(Mic*, const void*)` | `Orig` (el esclavo libera su propio `Sound`; su `Stop` pasa por el gancho); baja de la tabla |
| `GetNbMicrophonesConnected` | `0x459B9B0` | `int(Mgr*, const void*)` | `Orig + esclavos cuyo maestro está conectado` (tope 4) |
| (opcional) `InitVx` | `0x4598F60` | `void(Mgr*, const void*)` | `Orig`; `Max = 4`, si no se parchea el constructor |

Funciones del juego que se llaman: `FMOD.Sound.lock(Sound* this, uint off, uint len, void** p1, void** p2, uint* l1,
uint* l2, mi)` y `unlock(Sound* this, void* p1, void* p2, uint l1, uint l2, mi)` (firmas leídas de las llamadas en
`Update`: `0x4701d1c`, `0x47021f8`), con `this = mic + 0x50`.

Esbozo (mismo estilo que `skip_intro`):

```cpp
struct Mic {                      // Voxler.MicrophoneFmod, build 1C344DD1...
    void *klass, *monitor;
    s32 DriverId; bool Started; u8 _p0[3]; f32 Energy; s32 PlayerIndex; bool Connected; u8 _p1[3]; s32 Type;
    s32 channels, systemrate; void *name;          // infos 0x28
    void *resampleddata; f32 volume; u8 _p2[4];    // 0x38, 0x40
    void *channel, *Sound, *mastergroup, *dsp;     // 0x48..0x60
    s32 maxn1, maxntot; struct { void *k, *m, *bounds; u64 len; s16 v[]; } *data;   // 0x68, 0x6C, 0x70
    s32 datalength; u32 recorddelta, lastrecordpos, soundlength;                      // 0x78..0x84
};
static_assert(offsetof(Mic, data) == 0x70 && offsetof(Mic, lastrecordpos) == 0x80);

HOOK_DEFINE_TRAMPOLINE(FmodUpdate) {
    static void Callback(Mic *self, const void *mi) {
        if (IsSlave(self)) return;                    // lo llena su maestro
        Mic *slave = SlaveOf(self);
        u32 prev = self->lastrecordpos;
        Orig(self, mi);
        if (!slave) return;
        slave->datalength = 0; slave->Energy = 0;
        if (self->datalength <= 0 || self->channels != 2 || !self->data || !slave->data) return;
        void *p1, *p2; u32 l1, l2;
        if (SoundLock(&self->Sound, prev * 4, self->recorddelta * 4, &p1, &p2, &l1, &l2, nullptr)) return;
        int n1 = l1 / 4, n2 = l2 / 4, n = 0; double eL = 0, eR = 0;
        auto take = [&](const s16 *p, int k) { for (int i = 0; i < k; i++, n++) {
            s16 L = p[2 * i], R = p[2 * i + 1];
            self->data->v[n] = L; slave->data->v[n] = R;
            eL += (L / 32767.0) * (L / 32767.0); eR += (R / 32767.0) * (R / 32767.0); } };
        if (n1 > 0 && n1 < 5000) { take((const s16 *)p1, n1); if (n2 >= 1 && n1 + n2 <= 4999) take((const s16 *)p2, n2); }
        if (n) { self->Energy = sqrtf(eL / n); slave->Energy = sqrtf(eR / n); slave->datalength = self->datalength; }
        SoundUnlock(&self->Sound, p1, p2, l1, l2, nullptr);
    }
};
```

Riesgos de A:
- **Objetos gestionados desde C++**: no se crea ninguno (el esclavo, su `Sound`, `AudioSpectrum`, `resampleddata` y
  `data` los crea código del juego). Solo se escriben campos escalares (`DriverId`, `Started`, `Energy`, `datalength`,
  `MaxMicrophones`): no hace falta write barrier. Si alguna variante escribiera un puntero gestionado en un campo, usar
  `0x75BD30` como hace el juego.
- **GC**: el GC de Unity (Boehm, no mueve objetos) no recorre la memoria del mod; los punteros de la tabla son válidos
  mientras el objeto esté en `Microphones`. Se borran en `Destroy`, que el juego llama siempre antes de quitarlo
  (`OnRecordListChangedImpl` fase 1 y `DestroyMicrophones` `0x459A0D0`). Por seguridad, comprobar que el puntero sigue
  en `Microphones` antes de usarlo (≤ 4 elementos).
- **Doble lock** de la misma región del `Sound` usuario justo después del `unlock` del juego: uso normal de la API
  FMOD [sin verificar en la consola, pero es lectura de memoria propia del sonido].
- **Índices de driver**: FMOD numera por posición en `ListAudioIns`; al desenchufar un adaptador, los índices se
  corren. Es un problema que el juego ya tiene; el esclavo sigue al `DriverId` actual de su maestro.
- **Monitor**: el maestro sigue reproduciendo su grabación estéreo (cada voz por su lado); el esclavo no tiene canal,
  así que `Mute(assignedMics)` y `SetVolume` solo actúan sobre el maestro. El marcador de tono del esclavo queda en 0
  (cosmético).
- **Mono vs estéreo**: ver 3.3. Partir un micro mono crearía un J2 fantasma que canta lo mismo.
- **Build**: 8 direcciones de esta build; con otra actualización hay que volver a buscarlas (los nombres no cambian).
  Fest/online: sin probar.

### 3.2 Diseño B: virtualizar `nn::audio::AudioIn` dentro del juego (la misma lógica que el anfitrión)

FMOD solo usa 13 funciones de `audin` (importaciones PLT de `main`, `nso_imports.py`): `ListAudioIns`,
`InitializeAudioInParameter`, `OpenAudioIn(AudioIn*, const char*, const AudioInParameter&)`, `GetAudioInSampleRate`,
`GetAudioInChannelCount`, `GetAudioInSampleFormat`, `SetAudioInBufferInfo`, `AppendAudioInBuffer`, `StartAudioIn`,
`GetReleasedAudioInBuffer`, `GetAudioInBufferDataPointer`, `StopAudioIn`, `CloseAudioIn`. exlaunch puede enganchar
funciones del SDK por símbolo (el mod actual ya enlaza `nn::hid::GetNpadState`).

- `ListAudioIns`: llamar al real; cada dispositivo marcado para partir sale dos veces (`<nombre>/L`, `<nombre>/R`;
  GUID FNV-1a distinto). Máximo 4 (lo que pide FMOD).
- `OpenAudioIn` de un virtual: abre el real **una vez** (con sus propios 4 búferes) y guarda `AudioIn* → {real, canal}`.
  Las consultas de formato responden 48000 / 2 / PCM16.
- `GetReleasedAudioInBuffer` de un virtual (lo llama FMOD en `getRecordPosition`): bombea los búferes reales liberados;
  por cada uno (512 cuadros) toma un búfer encolado de cada virtual abierto, escribe el canal elegido **duplicado en L y R**
  (la media del juego da ese canal), lo pasa a su cola de liberados y vuelve a encolar el real. Con mutex (FMOD también
  lee en su hilo de mezcla).
- El juego ve dos drivers FMOD de verdad: `FmodExists`, `IsConnected`, `AssignMicrophone` y `GetNbMicrophonesConnected`
  funcionan sin tocar nada. Solo falta `MaxMicrophones = 4`.

Ventajas frente a A: nada de objetos IL2CPP, sin depender de la build (salvo el parche de `MaxMicrophones`), y es el mismo
algoritmo ya probado en el anfitrión (`hle_audin.c`), así que se puede compartir el código de partición. Riesgos: hay que
imitar bien la cola de búferes y el reloj (FMOD cuenta búferes × 512 cuadros); la estructura `AudioIn` real no se usa
con punteros virtuales (se intercepta todo); comportamiento de `audin` real al abrir un dispositivo una sola vez para
dos clientes: sin problema porque solo se abre una vez. Esfuerzo algo mayor que A, menos frágil.

### 3.3 ¿Qué dispositivos partir?

FMOD dice "2 canales" para todo (también para un micro mono). Si el sistema duplica un micro mono en L y R, partirlo crea
un jugador fantasma. Opciones, de más simple a más automática:
1. Lista de nombres de dispositivo (como el lanzador Android con el SingStar `1415:0000`). Los nombres que da
   `ListAudioIns` en consola real: **[sin verificar]** (en Eden siempre "Uac").
2. Detección: el maestro compara L y R mientras se usa; si son idénticos bit a bit con señal, la pareja se marca mono:
   `Energy` y `datalength` del esclavo a 0 (nunca alcanza "Mantén la nota") y no cuenta en `GetNbMicrophonesConnected`.
   Solo en A; en B cambiar la lista a mitad de partida corre los índices de driver.
3. Leer un archivo de la SD: el juego no importa `MountSdCardForDebug` (solo `MountRom`, `MountSaveData`,
   `MountAddOnContent`, `MountRamDisk`); haría falta añadir permisos en el `npdm`. Mejor 1 o 2.

### 3.4 Alternativa en el anfitrión (Android / PC / emulador)

- **Ya implementado** en el árbol de trabajo de peanuts-native (sin commit; no probado por mí): `dm/host/hle_audin.c`
  lee micros UAC1 por usbfs (`nxhost_usb_mic_add`), `AI_DEVMAX = 4` micros virtuales `Mic1..Mic4`, y con
  `DM_MIC_UAC_SPLIT=1` (o por defecto para el adaptador SingStar de dos puertos, `UsbMics.java`) un dispositivo de 2
  canales ocupa dos ranuras: izquierdo = un jugador, derecho = otro, cada uno entregado como estéreo duplicado.
- Por qué es más simple: el anfitrión ve el USB crudo (sabe si el dispositivo es estéreo de verdad y su VID:PID), el
  juego ve dispositivos `audin` normales y **no necesita ningún gancho del juego** salvo el parche `MaxMicrophones 2 → 4`
  (3.0). Sin él, con 2 adaptadores el juego crea solo `Mic1` y `Mic2` y J3/J4 no aparecen.
- Android de serie solo da **un** dispositivo de audio USB a la vez (medido, 00_PLAN); por eso hace falta el lector UAC
  propio para 2 adaptadores. Con 1 adaptador también serviría AAudio con `channelCount = 2` **[sin verificar]** que el
  dispositivo dé 2 canales independientes por esa vía.
- PC: Eden lista un único "Uac" (02_INVESTIGACION); haría falta un parche de Eden que liste un dispositivo por canal
  (como `hle_audin.c`) + el mismo IPS32 / trampa de `MaxMicrophones`.
- **La consola sí necesita el mod** (A o B): no hay capa de anfitrión entre el juego y `audin`. Un sysmodule MITM de
  `audin:u` sería la otra vía, bastante más compleja que B.

## 4. Viabilidad

### Consola (Switch 1 y Switch 2 en retrocompatibilidad)

- Lo que pide FMOD (comprobado): `OpenAudioIn` con 48 kHz, sin pedir canales concretos, y exige que el sistema responda
  2 canales PCM16. No hay mezcla en FMOD ni en la capa `nnaudio`: lo que entregue Horizon llega al juego.
- Lo que hace Horizon con un dispositivo UAC1 **de captura estéreo**: **[sin verificar]**. Puede entregar L/R separados,
  mezclarlos o tomar solo uno; no hay forma de saberlo desde el binario del juego.
- Hardware [sin verificar, conocimiento general]: la mayoría de los adaptadores USB baratos (C-Media CM108/CM119 y
  similares) tienen la **entrada de micro mono** aunque la salida sea estéreo; hace falta un adaptador con captura
  estéreo real a nivel de micrófono (p. ej. el adaptador SingStar de dos puertos, que ya contempla el lanzador Android,
  o una interfaz de 2 canales que funcione en modo UAC1). Un receptor de micros inalámbricos "karaoke" suele mezclar.
- Prueba recomendada **antes** de escribir el mod (barata):
  1. Homebrew (libnx, `audin`) que liste `ListAudioIns` y muestre por dispositivo el RMS de L, de R y `max|L-R|`.
     Hablar solo por el micro izquierdo. R en silencio → hay estéreo real; R = L → el sistema duplica o mezcla.
  2. Alternativa: compilación de diagnóstico del Diseño A con "partir siempre" y mirar la barra de energía de cada
     casilla en la pantalla de jugadores (no hace falta registro en la SD).
- Si la prueba sale bien: viabilidad **media-alta** (A: 8 ganchos + 1 parche; B: 13 ganchos del SDK + 1 parche).
  Si Horizon mezcla: **inviable** en consola con un adaptador estéreo; lo que sí funciona sin mod de partición es usar
  más micros USB mono con un hub + el parche `MaxMicrophones 2 → 4` [sin verificar en partida].

### Android / PC

- **Alta**: el anfitrión ve los dos canales del USB, la partición está escrita y solo falta el parche de
  `MaxMicrophones` en `patches.py` y probar con el adaptador real (y con 2 adaptadores en hub: el lector UAC propio).

| Vía | Partición | 4 jugadores USB | Riesgo principal |
|---|---|---|---|
| Android (peanuts-native) | `hle_audin.c` (hecho, sin probar con estéreo real) | + `patches.py` `MaxMicrophones` | adaptador sin captura estéreo real |
| PC (Eden) | parche de Eden por canal (por hacer) | + IPS32 / trampa | — |
| Consola, Diseño A | 8 ganchos IL2CPP | incluido (el gancho escribe 4) | lo que entregue Horizon; direcciones por build |
| Consola, Diseño B | 13 ganchos `nn::audio` | + parche | lo que entregue Horizon; reloj de búferes |

## 5. Pendiente / sin verificar

- Que Horizon entregue L/R separados de un UAC1 estéreo (prueba de la sección 4) y qué nombres da `ListAudioIns`.
- Que ninguna otra clase escriba `MaxMicrophones` y que la partida con 3-4 micros FMOD funcione (calibración por jugador,
  `MicrophoneFeedbackInGame`, modos Feat/Carrera; Fest no se toca).
- `recordStop` / `getRecordDriverInfo` con id inválido (el Diseño A no los necesita: el gancho de `Stop` no llama a FMOD y
  el de `IsConnected` usa el id del maestro).
- Formato IPS32 de Atmosphère con desplazamiento `+0x100` (o usar el parche de código en `exl_main`).
- El 2019 PC (`MicrophoneManager.cs`) servía de referencia: misma arquitectura, pero en 2026 cambian la mezcla
  (media de `ch` canales), el tope (`MaxMicrophones` 4 → 2), la limpieza de micros desconectados (fase 1) y la
  deduplicación por `DriverId` en `AssignMicrophone`.
