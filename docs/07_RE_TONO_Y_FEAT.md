# 07 · Tono de cada jugador, voz del amigo a distancia y modo Feat (RE estático, 2026-12-08)

Build: Let's Sing 2026, actualización v131072, Build ID `1C344DD17322D4FA3E8F50063340C7D0`, Unity 6000.0.25f1,
IL2CPP metadatos v31. Todas las direcciones son RVA del módulo principal (desplazamientos para exlaunch).

Método: `dump.cs` (Il2CppDumper) + desensamblado con `tools/dis_il2cpp.py` y `aarch64-none-elf-objdump`.
Nada se probó en consola ni emulador: lo que aquí dice "comprobado" está leído en el código máquina; lo que dice
"[sin verificar]" es deducción.

**Mapeo de los binarios (comprobado).** `herramientas_analisis/il2cpp_work/main.raw` (y el enlace
`re/sw2026/main.raw`) = cabecera de 0x100 bytes + imagen: `archivo = RVA + 0x100`. `re/sw2026/v131072/main.img` es la
misma imagen con `archivo = RVA` (comparados byte a byte en todo el archivo: idénticos tras quitar la cabecera).
`dis2.py`/`dis_il2cpp.py`/`xrefs.py` ya restan la cabecera, así que sus direcciones son RVA correctas. Para objdump
directo usar `main.img`.

---

## 1. Dónde vive el tono detectado de cada jugador

### 1.1 Arquitectura (distinta del PC 2019)

En 2026 la librería nativa SGE ("VoxEngine/VoiceMelodyScoring", `KaraokeEngine.cpp`) **solo analiza la voz**: recibe
muestras (`SGESetUserSamples`) y devuelve tres rasgos por jugador. Toda la lógica de nota, octava, estado, curva y
puntuación está en C# (`PlayerController`). En el PC 2019 SGE puntuaba; aquí no.

| Función | RVA gestionada (stub) | RVA nativa | Devuelve |
|---|---|---|---|
| `SGEWrapper.SGEGetPitch(int i)` | `0x47F99B0` (`b` + 3 `nop`) | `0xAE6430` | frecuencia en **Hz** (≤0 = sin tono) |
| `SGEWrapper.SGEGetQuality(int i)` | `0x47F99C0` | `0xAE6460` | calidad/voicing (umbral 0,7) |
| `SGEWrapper.SGEGetEnergy(int i)` | `0x47F99D0` | `0xAE6490` | energía (umbral 0,05) |

Las nativas: `engine = 0xAEF75C()`; `engine->players[i & 0xFF]->featCalc->GetFeature(id)` con id 2 = tono, 4 = calidad,
8 = energía (`0xAF0D80`/`0xAF0DA0`/`0xAF0D60`). Único llamador de los tres stubs (y de las nativas): el cálculo por
fotograma de `PlayerController` (abajo). Comprobado con `xrefs.py`.

### 1.2 Flujo por fotograma (comprobado)

```
InGameSimple.UpdateVx 0x47A4700 / InGameClassic.UpdateVx 0x47A2E50   (ganchos ya existentes del mod)
  └ vtable 0x408 = UpdateTime → InGame.UpdateTime 0x479FED0
      ├ KaraokeManager.UpdateVx 0x4591270      setUserSamples(i, mic) + SGE.update  (doc 03 §1.4)
      ├ para cada TeamList[i] (InGame+0x70): TeamController.UpdateVx (vtable 0x1C8)  0x47ECA70
      │    └ para cada Team.PlayerList (+0x28): PlayerController.UpdateVx (vtable 0x208)  0x47CE3A0
      └ PianoRollController.UpdateVx 0x47BB060 ...
```

`PlayerController.UpdateVx` (0x47CE3A0):
1. Si `Player.CursorCtrl` (+0x58) es nulo, nada.
2. `MicrophoneManager.Instance.MicrophonesAssigned.TryGetValue(Player.Index)`: **sin micrófono asignado no se analiza**
   (por eso el teléfono virtual tiene que estar asignado al jugador).
3. Si `remainingFramesToIgnore` (+0x38) > 0 lo decrementa y no analiza (StartVx lo pone a 10).
4. Si no: vacía `karaokePoints` (+0x140) y llama `get_KaraokePoints` (0x47CFA40), que **es el analizador**.
5. Para cada punto: `prevPoint (+0x5C) = currPoint (+0x70)`, `currPoint = punto`; si `Status ≥ 5` (VoiceOk/Perfect)
   → `AddNotePoint` (vtable 0x248, 0x47D08C0): añade el punto a los `ChunkModel` de la nota (el trazo verde/dorado
   sobre la nota, base de la puntuación).
6. `UpdateFeedbackMic(mic)` 0x47D0070 y `UpdateAvatar(mic)` 0x47D0320 (leen `Microphone.Energy` +0x18: barra de nivel y
   avatar cantando), `UpdateCursorPos` (vtable 0x218), `UpdateStatus(currPoint)` 0x47D0540, y
   `KaraokeObjectManager(+0xA0)` vtable 0x188 con `KTime − MicrophoneOffset`.

`PlayerController.get_KaraokePoints` (0x47CFA40) — el análisis, si la lista está vacía:
```
m_fCurrentKaraokeTime (+0xB0) = KaraokeManager.Instance.kTime (+0x30) − Player.get_MicrophoneOffset()   (vtable 0x198)
avanza m_iCurrentNoteIndex (+0xB8) por NotePresenterList (+0x98); m_iCurrentNoteValue (+0xB4) = nota MIDI objetivo
     (0 = sin nota, 1 = rap); zona de consonante: primeros F_CONSONANTZONE_DURATION = 0,15 s de la nota
si bot: ComputeBotMidiPitch 0x47D14E0
si no:  m_fEnergy  (+0xC4) = SGEGetEnergy(Player.Index)          0x47cfefc
        m_fQuality (+0xC8) = SGEGetQuality(Player.Index)         0x47cff10
        hz              = SGEGetPitch(Player.Index)              0x47cff24
        ComputeVoiceMidiPitch(hz)   0x47D1E60  → m_fRawMidiPitch (+0xC0) = hz>0 ? 12·log2(hz/440)+69 : 0
ruido/traza = AnalyzeNoiseAndTrace() 0x47D1FC0
pitch = no ruido ? raw + m_iOctaveCorrection (+0xD0, tras UpdateOctaveCorrection 0x47D46F0)
      : traza   ? m_fPreviousMidiPitchAfterTrackAndOctave (+0xD8)     (mantiene el último tono ≤ 0,18 s)
      : 0
+0xD8 = pitch
status = ComputeVoiceStatus(pitch) 0x47D21F0 ;  ComputeCurve(status, pitch) 0x47D2390 (curva + AddKaraokePoint)
UpdateHumming(status) 0x47D3F30 ; guarda previos (+0xDC, +0xE0, +0xE4, +0x114/+0x118 = energía/calidad previas)
```

### 1.3 Campos para leer el tono (clase `PlayerController`, TypeDefIndex 3522)

| Campo | Off. | Tipo | Qué es |
|---|---|---|---|
| `Model` | 0x20 | `Player` | `Player.Index` (+0x38) = índice de jugador 0–3 = clave de micrófono = índice SGE |
| `singingStatus` | 0xAC | `eSingingStatus` | 0 Silence, 1 Singing, 2 Ok, 3 Perfect (el "está cantando") |
| `m_fCurrentKaraokeTime` | 0xB0 | float | tiempo de canción de este análisis (s), **ya restado el MicrophoneOffset** |
| `m_iCurrentNoteValue` | 0xB4 | int | nota MIDI que toca cantar (0 sin nota, 1 rap) |
| `m_fRawMidiPitch` | 0xC0 | float | tono crudo en MIDI (0 = sin tono) |
| `m_fEnergy` | 0xC4 | float | energía SGE del fotograma |
| `m_fQuality` | 0xC8 | float | calidad SGE del fotograma |
| `m_fAdaptiveEnergyThreshold` | 0xCC | float | umbral de energía: siempre 0,05 (ctor, StartVx, Reset) |
| `m_iOctaveCorrection` | 0xD0 | int | −24, −12, 0, +12, +24 |
| `m_fLastVoiceTime` | 0xD4 | float | último instante con voz válida |
| `m_fPreviousMidiPitchAfterTrackAndOctave` | 0xD8 | float | **tono mostrado** (tras octava y traza; 0 = nada) |
| `karaokePoints` | 0x140 | `List<KaraokePoint>` | puntos del fotograma (`Time` +0, `Pitch` +4, `Status` +8, `NoteIndex` +0xC, `NoteTime` +0x10; 0x14 bytes) |

`VoiceStatus`: 0 Silence, 1 Noise, 2 VoiceOut (hay voz y no hay nota), 3 VoiceLow, 4 VoiceHigh, 5 VoiceOk, 6 VoicePerfect.

Constantes estáticas de `PlayerController` (cctor 0x47D4890, leídas de la imagen; estáticos en `klass+0xB8`):
`F_PITCHMIDIMINTHRESH` 35, `F_ENERGY_THRESHOLD` 0,006, `F_ENERGY_SMARTPHONE_THRESHOLD` 0,05, `F_QUALITY_THRESHOLD` 0,7,
`F_MAX_TRACE_DURATION` 0,18, `I_MIN_MIDIPITCH_H` 37, `I_MAX_MIDIPITCH_H` 73, `I_MIN_MIDIPITCH_F` 53,
`I_MAX_MIDIPITCH_F` 87, `F_DELTAMIDIPITCH_TOLERANCE_OK` 4,5, `F_CUT_THRESHOLD` 4,0, `F_CONSONANTZONE_DURATION` 0,15,
bots 0,1 / 0,1 / 0,9 / 0,9.

Reglas (comprobado):
- **Ruido** si `calidad < 0,7` o `energía < 0,05` o `raw > 87` o `raw < 37` (MIDI 37–87 ≈ 69 Hz – 1245 Hz).
  Con ruido, si hace < 0,18 s de la última voz se mantiene el tono anterior (traza); si no, 0.
- **Estado**: pitch 0 → Silence; nota 0 → VoiceOut; nota 1 (rap) → Perfect; `|pitch − nota| ≤ GameConfig.PerfectTolerance
  (+0x1C) × 0,5` → Perfect; `≤ 4,5` → Ok; si no Low/High.
- **Octava** (`UpdateOctaveCorrection`, solo con nota ≥ 2): prueba `d = raw − nota` con k = −24, −12, 0, +12, +24 en ese
  orden y se queda con el primero que deja `|d + k|` estrictamente menor que con la corrección actual (histéresis).
  O sea: **sí pliega octavas** hacia la nota objetivo (hasta ±2 octavas).
- `Player.get_MicrophoneOffset` (0x47D8A80, virtual ranura 6, vtable 0x198) = `max(CalibrationMicrophoneOffset.Value
  (Player+0x68), GameConfig.Instance.AnnotationOffset (+0x9C))`. `Player.get_Time` (0x47D0770) = `kTime − offset`.

### 1.4 Índices y cómo llegar desde lo que el mod ya tiene

- Índice de jugador = `Player.Index` (+0x38), 0–3, orden de asignación en la selección de jugadores; es también la clave
  de `MicrophoneManager.MicrophonesAssigned` (+0x48) y el índice SGE. `remote.cpp` ya lo usa (`Mic.player`).
- Desde el `self` de los ganchos `ClassicUpdate`/`SimpleUpdate` (un `InGame`):
  `InGame+0x70` `TeamList` (`List<TeamController>`: `_items` +0x10, `_size` +0x18, datos del array +0x20) →
  `TeamController+0x20` `Team` → `Team+0x28` `PlayerList` (`List<PlayerController>`) → `PlayerController`
  (`+0x20` → `Player`, `+0x38` Index). En Classic hay un equipo por jugador; en Feat un solo equipo con todos.
- Alternativa ya usada: `InGame+0xB8` `IngameLayoutSetter` → `+0x28` `List<Player>` (da `Player`, no el controlador).
- `InGame.Instance` (estático +0x0, getter 0x479D450); `KaraokeManager.Instance` getter 0x45908B0, `kTime` +0x30.

### 1.5 Leer el tono del jugador local en la consola del amigo (~20 Hz)

Lo más barato y sin ganchos nuevos: en los ganchos existentes, **después de `Orig`** de `InGameClassic.UpdateVx` /
`InGameSimple.UpdateVx` (todo el análisis del fotograma ya corrió dentro, vía `UpdateTime`), recorrer
`TeamList → PlayerList` y, para cada jugador local (no `remote::IsFriendPlayer`), leer
`(+0xB0 tiempo, +0xC0 raw MIDI, +0xC4 energía, +0xC8 calidad)` y opcionalmente `+0xD8` y `+0xAC`.
Guardar una muestra por fotograma solo si `+0xB0` cambió (si no cambió, ese fotograma no se analizó: sin micrófono o
`remainingFramesToIgnore`). Enviar en paquetes cada 50 ms con todas las muestras acumuladas (2–3 por paquete a 60 fps
[fps sin verificar]). Hz = `raw > 0 ? 440·2^((raw−69)/12) : 0`.

Alternativa (si se instala el gancho del §2.2 en todas las consolas): capturar en el propio gancho de
`ComputeVoiceMidiPitch` los argumentos crudos (Hz exactos) — mismo dato sin conversión.

---

## 2. Mostrar el tono del amigo en el anfitrión

### 2.1 (a) Sintetizar audio por el teléfono virtual — no recomendado

Lo que haría falta y lo que pasaría (comprobado salvo lo marcado):
- Frecuencia dentro de MIDI 37–87 (69–1245 Hz); fuera es ruido. La octava importa poco: el juego la pliega ±12/±24 hacia
  la nota.
- Calidad ≥ 0,7 (un seno limpio debería darla [sin verificar: escala nativa]); energía ≥ 0,05 en unidades SGE
  [sin verificar: probablemente RMS normalizado, ≈ −26 dBFS]. Los 15000 de amplitud actuales (≈ −7 dBFS pico) sobran.
- Fase continua entre paquetes de 20 ms y entre cambios de nota, o el detector verá transitorios (ruido).
- Doble detección (amigo → Hz → seno → SGE del anfitrión → Hz): errores y retardo de arranque del detector nativo
  [suavizado nativo sin verificar]. En C# no hay filtro de tono: solo la traza de 0,18 s y la zona de consonante de 0,15 s.
- Latencia: red + búfer del micrófono de celular del juego [tamaño sin verificar] + el offset de calibración del jugador.
  Habría que compensarla igual con el gancho de `get_MicrophoneOffset` (§2.2), así que no ahorra ganchos.

### 2.2 (b) Inyectar el tono en el analizador del anfitrión — **recomendado**

Punto de inyección: **`PlayerController.ComputeVoiceMidiPitch(float fPitchHzRaw)` @ `0x47D1E60`**
(firma IL2CPP `void (PlayerController* self, float hz, const MethodInfo* m)`; prólogo normal `str d8,[sp,#-0x30]!`;
único llamador `0x47cff2c` dentro de `get_KaraokePoints`). Cuando se llama, `get_KaraokePoints` ya escribió
`m_fCurrentKaraokeTime` (+0xB0), `m_fEnergy` (+0xC4) y `m_fQuality` (+0xC8), y justo después de volver lee
`AnalyzeNoiseAndTrace` (que usa +0xC0, +0xC4, +0xC8). Por eso un solo gancho basta:

```cpp
// HOOK_DEFINE_TRAMPOLINE(VoicePitch) en 0x47D1E60
static void Callback(void *self, float hz, void *method) {
    void *player = *(void **)((uintptr_t)self + 0x20);
    int index = player ? *(int *)((uintptr_t)player + 0x38) : -1;
    if (remote::IsFriendPlayer(index)) {
        float t = *(float *)((uintptr_t)self + 0xB0);           // tiempo de este análisis (ya con el offset)
        remote::Sample s;
        if (remote::PitchAt(index, t, &s)) {                    // muestra del amigo con tiempo ≈ t
            *(float *)((uintptr_t)self + 0xC4) = s.energy;
            *(float *)((uintptr_t)self + 0xC8) = s.quality;
            hz = s.hz;
        } else {                                                // sin datos a tiempo: silencio limpio
            *(float *)((uintptr_t)self + 0xC4) = 0; *(float *)((uintptr_t)self + 0xC8) = 0; hz = 0;
        }
    } else if (remote::Streaming()) {
        remote::RecordLocal(index, *(float *)((uintptr_t)self + 0xB0), hz,     // lado del amigo: capturar
                            *(float *)((uintptr_t)self + 0xC4), *(float *)((uintptr_t)self + 0xC8));
    }
    Orig(self, hz, method);
}
```

Con eso corre **todo el camino normal** del juego para ese jugador: octava, estado, curva, `AddNotePoint` (trazo y
puntuación), cursor, comentarios, combo y, en Feat, el medidor del equipo. Como el amigo envía los mismos tres valores
crudos que su SGE le dio y las notas son las mismas, el anfitrión recalcula lo mismo que la consola del amigo.

Alternativa equivalente: ganchos en las tres nativas `0xAE6430/0xAE6460/0xAE6490` (`float f(int index)`, prólogo
normal de 0x30 bytes con `bl` en +0x10) devolviendo los valores del amigo para su índice; pero ahí falta el tiempo
(habría que leer `KaraokeManager.kTime − offset`). **No** enganchar los stubs gestionados `0x47F99B0/C0/D0`: son un `b`
y 3 `nop` (16 bytes) y el siguiente stub empieza justo después.

**Latencia — `Player.get_MicrophoneOffset` @ `0x47D8A80`** (`float (Player* self, const MethodInfo*)`, solo se llama por
la vtable, ranura 6, `+0x198`; enganchar el cuerpo cubre todas las llamadas). Para el índice del amigo devolver una
constante `D` (p. ej. 0,4–0,5 s) en lugar del valor original:
- El amigo graba muestras con su `+0xB0 = t` (su tiempo ya compensado por su propia calibración). La muestra sale cuando
  su `kTime ≈ t + offset_amigo` y llega al anfitrión con latencia `L`.
- El anfitrión analiza con `τ = kTime − D` y pide la muestra de tiempo `τ` (la más cercana o la última ≤ τ). Hace falta
  `D ≥ offset_amigo + L + 50 ms (paquete) + margen`. Las salidas de canción ya están sincronizadas por la sala (duo.cpp).
- Efecto visible: el cursor y el trazo del amigo van `D` por detrás de la línea de tiempo, como un micrófono con
  calibración alta. La nota se evalúa contra lo que el amigo cantó en ese instante de la canción: justo.

**Otros detalles**
- El teléfono virtual tiene que seguir **asignado** (sin `MicrophonesAssigned[i]` no hay análisis). El audio que mande ya
  no afecta al tono (lo pisamos); solo alimenta `Microphone.Energy` (+0x18), que usan la barra de nivel y el avatar.
  Opcional: mandar un tono con amplitud proporcional a la energía del amigo para que su avatar "cante".
- Si no llegan muestras: hz = 0 → Silence/Noise; la traza mantiene 0,18 s; nunca rompe el juego.
- En Classic, el puntaje propio del anfitrión para el amigo saldrá parecido al real; `ApplyScores`/`BeforeCompile`/
  `BeforeTeamCompile` pueden seguir imponiendo el puntaje del amigo (autoritativo) sin cambios.
- Puntuación del anfitrión para el amigo: sí corre (el `PlayerController` del amigo hace lo mismo que con un micrófono).

---

## 3. Modo Feat (y Duel)

### 3.1 Enum `GameModes` (TypeDefIndex 5025, comprobado)

`Career = 0`, `Classic = 1`, `Feat = 2`, `Fest = 3`, `Any = −1`.
`GameManager`: `CurrentGameMode` +0x50 (getter virtual ranura 8, vtable 0x1B8), `CurrentInGameMode` +0x54 (ranura 10,
0x1D8), `IsCurrentInGameModeDuel` +0x58 (ranura 12, 0x1F8). **Duel no es un modo**: es la bandera +0x58 y solo existe en
Carrera (`InGameCareerDuel : InGameCareerFeat`, `TeamCareerDuel.OpponentPlayer` +0xF0, `PlayerDuel(Controller)`); el mod
ya excluye Carrera por nombre de clase. Fuera de alcance.

### 3.2 Estructura (comprobado)

- `InGameFeat : InGameSimple` — sin `StartSong` ni `UpdateVx` propios: **`StartSong` = `InGameSimple.StartSong`
  `0x47A3590`** (el que ya retiene duo.cpp) y `UpdateVx` = `0x47A4700`. `get_NumTeams` (0x47A49E0) **devuelve 1**;
  `get_NumPianoRolls` (0x47A49F0) devuelve 2. `SwitchToResult` (0x47A4A00) va a la escena `ResultFeat`.
- **Un solo equipo** (`TeamFeat`, índice 0, `TeamFeatController`) con los 2–4 jugadores en `Team.PlayerList`. Es
  cooperativo: no hay "equipos de dos" (el comentario de `remote.cpp` está equivocado). Dos pianos (dos voces).
- `PlayerFeat : Player` (sin campos), `PlayerFeatController : PlayerController` (`isPlaying` +0x148); el análisis de voz
  es el mismo `PlayerController.UpdateVx`.
- `TeamFeat : Team`: `VoxScore` +0xA0 (medidor), `ScoreGauge` +0xA8 (`ScoreFeedbackGauge`), `PerformanceGaugeChorus`
  +0xB0, `FeatSectionList` +0xE0, `BestScoreSave` +0xE8 (`Nullable<int>`, valor +0xEC). `Team`: `Index` +0x20,
  `PlayerList` +0x28, `VoxScoreMax` +0x30, `Stats` +0x50 (`TeamStatsVariable`, valor por vtable 0x1B8 o campo +0x18).
- `TeamFeatController`: `currentFeatSection` +0x60, `featItemIndex` +0x68, `activeFeatItem` +0x70 (`FeatItemController`
  → `Model` +0x10 → `StartingScore` +0x10, `TargetScore` +0x14), `FeatSectionPresenterList` +0x90.
- Reparto de partes: `KaraokeSong.FeatSegments` (+0x40, `FeatSegment[]`). `FeatSegment : KaraokeObject`
  (`StartTime` +0x10, `EndTime` +0x14), `Info` (`SegmentInfo`) en +0x30: `Type` +0x30 (byte: 0 Basic, 1 Chorus, 2 Empty),
  **`Distribution` +0x31** (byte, banderas `P1=1, P2=2, P3=4, P4=8`; P1 = índice 0), `ForcedVoice` +0x34,
  `VoiceSwapped` +0x38, `_players` +0x40 (`List<byte>`, índices), `_pages` +0x48; `TotalStartTime/EndTime` +0x70/+0x74.
  `FeatSectionModel`: `FeatSegment` +0x38, `NbItems` +0x40. `FeatSegment.ContainsPlayer(int)` 0x478AFA0,
  `TryGetPagesForPlayer` 0x478AFB0.
- **El reparto es determinista**: `KaraokeSong.InitFeatSegments` (0x4593C70) llama
  `SegmentsDistributor.Distribute(segments, GameGlobals.NumTotalPlayers, allowHarmony, canSwapVoices = true, seed = 0)`
  (0x478FA70, llamada en 0x4593f0c con `w5 = wzr`), que crea `new System.Random(0)`. Mismo resultado en todas las
  consolas si coinciden canción, número total de jugadores y `allowHarmony`. Con ≤1 jugador va por otra rama; ≥5 falla.

### 3.3 Puntuación en Feat (comprobado)

En Feat **el puntaje del equipo no son puntos sino objetos ("items")**:
- `TeamFeatController.PreAwake` (0x47E5130, `set_Value` en 0x47e53ec): `TeamStats.ScoreTeamMax` (+0x38) =
  `GameConfig.Instance+0x188` (número de objetos).
- Cada vox de jugador acertada: `TeamFeatController.OnPlayerVoxEnd` (0x47F0B60, delegado): `TeamFeat.VoxScore` (+0xA0) +=
  `GetWeight(tipo) × GameConfig+0xD0`. Si `VoxScore ≥ activeFeatItem.TargetScore`: `featItemIndex++`, siguiente objeto
  con objetivo `GetFeatItemScoreMaxPercent(i) × Team.VoxScoreMax`, y 1 s después (DOTween) `CollectItem`.
- `CollectItem` (0x47F1920, `set_Value` en 0x47f19ec): **`TeamStats.ScoreTeam` (+0x30) += 1**, y
  `ScoreGauge.SetNbWinItem(ScoreTeam)`.
- `OnSectionEnd` (0x47F1630): en secciones no solistas `scoresDuo[i,j]` (+0xA8, `int[,]`) += `FilledItems`; en coros
  `ScoreChorusTeam` (+0x88) += `FilledItems`.
- `TeamFeatController.OnVoxEnd` (0x47F0B50) es un `ret`: el reparto genérico de `TeamController.OnVoxEnd` (0x47EEFF0,
  `ScoreTeam += GameConfig+0xD0` y `PlayerList[0].Stats.Score += ...`) **no corre en Feat**.
- `PlayerFeatController.PreAwake` (0x47D5AA0, `set_Value` en 0x47d5cb8): `PlayerStats.ScoreMax` += `NbItems` de cada
  sección que canta. No encontré ninguna escritura de `PlayerStats.Score` en Feat (de los llamadores de
  `Linkable<int>.set_Value` 0x27C4E30, solo esos cinco son de Feat) → probablemente queda 0 y no se muestra
  (`PlayerResultFeat.InitVx` 0x4636520 solo pone número y avatar) [lo de "no se muestra" sin verificar del todo].
- Fin de canción: `TeamStats.CompileData` (0x46B6EE0): `ScoreTeamPercentage` (+0x40) = `ScoreTeam / ScoreTeamMax × 100`
  (sin tope), luego por modo → `CompileDataFeat` (0x46B72D0): `hasWin` = 1, `NbHearts` (+0x98) = `NbStarsDuel` (+0xB0) =
  `(int)pct / 20`, `MedalTeam` (+0x44) = `StatsManager.GetMedal(modo, out NbMedalsTeam +0x48, pct)`, y con ≥3 jugadores
  `BestDuo_FirstIndex/SecondIndex` (+0x9C/+0xA0) = máximo de `scoresDuo`. `PlayerStats.CompileData` (0x46B6740):
  `ScorePercentage` = `clamp(Score/ScoreMax×100, 0, 100)` → `CompileDataFeat` (0x46B6AC0): medalla.
- Resultados: `ResultFeat`/`ScoreLayerFeat`/`RaceLineResultsFeat` (medidor de corazones `HeartsGauge`) leen el
  `TeamStats` del equipo 0 [qué campo exacto lee la pantalla: sin verificar; por `CompileDataFeat` deben ser
  `ScoreTeamPercentage`, `NbHearts`, `MedalTeam`]. Referencias: `StatsManager.Instance` (0x45A8260) → `TeamsStats`
  +0x20, `PlayerStats` +0x28.

### 3.4 Plan para que el amigo sea el 2.º del equipo Feat

Con la inyección del §2.2 **no hay que escribir puntajes en Feat**: el medidor (`VoxScore`), los objetos
(`ScoreTeam`), los duos y los corazones salen solos en el anfitrión porque las voxes del amigo se evalúan allí.
Condiciones:

1. **Mismo número total de jugadores y mismos índices en todas las consolas.** El reparto depende solo de
   `NumTotalPlayers`; el amigo debe tener el mismo índice en su consola y en la del anfitrión, si no canta en su casa las
   partes de otro. Ejemplo para 2: anfitrión = J1 (índice 0) en ambas consolas, amigo = J2 (índice 1) en ambas. En la
   consola del amigo el J1 es el teléfono virtual del anfitrión. Como el índice es el orden de asignación en la selección:
   en Feat, cada consola debe asignar primero los teléfonos virtuales de los jugadores con índice global menor que el
   suyo (orden global = orden de la sala, anfitrión primero) y el cantante local después. [Sin verificar que la selección
   de Feat asigne por voz igual que la de Classic.] Alternativa más robusta [sin verificar]: intercambiar las entradas de
   `MicrophonesAssigned` (+0x48) y `Microphone._PlayerIndex` (+0x1C) al salir de la selección.
2. **Intercambio simétrico del tono**: cada consola manda el de sus jugadores locales y recibe el de los demás; si solo el
   anfitrión inyecta, la consola del amigo verá al anfitrión en silencio y sus objetos/corazones serán menos.
3. `remote.cpp`: quitar el bloqueo de Feat en `PlayerSelectionFrame`/`RequestJoin`; en `ApplyScores(…, false)` no
   escribir `PlayerStats` (en Feat su `ScoreMax` depende de las secciones; tomar el máximo de los jugadores es incorrecto y
   no aporta nada visible); `BeforeTeamCompile` sigue limitado a Classic.
4. Conciliación opcional al final (Feat, equipo 0, en `BeforeTeamCompile` 0x46B6EE0, con escritura cruda como hoy): si
   las consolas mandan su `ScoreTeam`, poner `ScoreTeam = max(local, recibidos)` (mismo `ScoreTeamMax` en todas,
   `GameConfig+0x188`). Durante la canción no hace falta tocar nada (`CollectItem` ya usa `set_Value`).

Sin intercambio de tono (solo puntajes) no hay una equivalencia simple: los objetos dependen del medidor conjunto
(`VoxScore` de todos), y `CollectItem` solo se dispara dentro de `OnPlayerVoxEnd` de una vox local. Lo menos malo sería
sumar al `TeamFeat.VoxScore` (+0xA0) la parte que informa el amigo antes de `Orig` en un gancho de `OnPlayerVoxEnd`
(0x47F0B60) y, al final, imponer `ScoreTeam` como arriba. No recomendado.

---

## 4. Resumen de direcciones nuevas

| Qué | RVA |
|---|---|
| `PlayerController.UpdateVx` | 0x47CE3A0 |
| `PlayerController.get_KaraokePoints` (analizador por fotograma) | 0x47CFA40 |
| `PlayerController.ComputeVoiceMidiPitch(float hz)` — **gancho de inyección/captura** | **0x47D1E60** |
| `PlayerController.AnalyzeNoiseAndTrace` / `UpdateOctaveCorrection` / `ComputeVoiceStatus` / `ComputeCurve` | 0x47D1FC0 / 0x47D46F0 / 0x47D21F0 / 0x47D2390 |
| `PlayerController.AddNotePoint` (vtable 0x248) | 0x47D08C0 |
| `Player.get_MicrophoneOffset` (vtable 0x198) — **gancho de latencia** | **0x47D8A80** |
| SGE nativo GetPitch / GetQuality / GetEnergy | 0xAE6430 / 0xAE6460 / 0xAE6490 |
| `InGame.UpdateTime` (KaraokeManager → equipos → jugadores) | 0x479FED0 |
| `TeamController.UpdateVx` | 0x47ECA70 |
| `InGameFeat.get_NumTeams` (=1) / `get_NumPianoRolls` (=2) / `SwitchToResult` | 0x47A49E0 / 0x47A49F0 / 0x47A4A00 |
| `TeamFeatController.PreAwake` / `OnPlayerVoxEnd` / `OnSectionEnd` / `CollectItem` | 0x47E5130 / 0x47F0B60 / 0x47F1630 / 0x47F1920 |
| `PlayerFeatController.PreAwake` | 0x47D5AA0 |
| `TeamStats.CompileDataFeat` / `PlayerStats.CompileDataFeat` | 0x46B72D0 / 0x46B6AC0 |
| `KaraokeSong.InitFeatSegments` / `SegmentsDistributor.Distribute` | 0x4593C70 / 0x478FA70 |
| `Linkable<int>.set_Value` (directo, con `MethodInfo`) | 0x27C4E30 |
