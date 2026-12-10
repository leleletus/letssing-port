# 08 — Idioma del juego: cómo se elige, por qué sale en francés y cómo arreglarlo

Análisis estático de Let's Sing 2026 (Switch, update v131072, Unity 6000.0.25f1, IL2CPP v31). Las direcciones son
RVA. Cómo se leyó el binario: `il2cpp_work/main.raw` es `re/sw2026/v131072/main.img` con 0x100 bytes de cabecera
delante; se comprobó que todo el `.text` coincide byte a byte con `main.img`, así que las direcciones de este documento
valen en los dos ficheros. (`dis2.py` muestra mal la página de `adrp` cuando la instrucción está en los últimos 0x100
bytes de una página de 4 KB; aquí se usó un desensamblador corregido con el mismo `names.json` y el mismo `got.py`.)

Las marcas **[verificado]** significan comprobado en el código o en ficheros. **[deducido]** quiere decir que encaja
con todo lo que se ha visto pero no se ha probado ejecutando el juego.

## 0. Resumen

- El juego **no** confunde «es» con francés. `GameGlobals.GetSystemLanguage` convierte «es» en `Language.Es` (5) y
  `SetupLocalization` pone el idioma I2 «SPANISH». Por eso la pantalla de título sale en español («EMPEZAR»).
- Con una partida nueva, el propio juego enseña **una vez** un selector de idioma («Idioma del juego»), justo después
  del título y antes del contrato de licencia. Tiene cinco botones en este orden: **FRANÇAIS, ENGLISH, DEUTSCH,
  ESPAÑOL, POLSKI**. El cursor empieza siempre en FRANÇAIS, sea cual sea el idioma del sistema. Si se pulsa A sin
  moverse (el TAS de las pruebas lo hace), se guarda `SaveCore.language = Fr (2)` y el resto del juego sale en francés.
  **[verificado]** con la captura `pc-test/run-1208-202509/shot_07.png` y con las partidas guardadas (apartado 1.5).
- El juego solo tiene cinco idiomas de interfaz: francés, inglés, alemán, español y polaco. No distingue entre español
  de España y de Latinoamérica, ni entre francés de Francia y de Canadá, ni entre inglés de EE. UU. y del Reino Unido.
  Más aún: con la consola en «es-419» o «fr-CA», `GetSystemLanguage` devuelve **inglés**.
- Arreglo mínimo: enganchar `TutorialPopUp.InitVx` (`0x46C8860`) y poner `firstSelectedIndex` (`+0x140`) en el
  botón del idioma del sistema. Así el selector del propio juego empieza en ESPAÑOL. Opcionalmente, enganchar
  `GameGlobals.GetSystemLanguage` (`0x4652F30`) para que «es-419» y «fr-CA» den Es y Fr.

## 1. Cómo decide el idioma el juego

### 1.1 Dónde se guarda

| Dato | Dónde | Nota |
|---|---|---|
| Idioma de la interfaz | `SaveCore.language` (`Voxler.Language`, int) **+0x24** | 0 = None en una partida recién creada (el constructor `SaveCore..ctor` `0x46ADB80` no escribe ahí) |
| Camino hasta él | `GameSaveManager.Instance` (estático +0x0; `get_Instance` `0x4582FB0`) → `saveGlobals` +0x10 → `SaveGlobals.SaveCore` +0x10 | `GameSaveManager.get_SaveCore` `0x4583510` = `ldr x8,[x0,#0x10]; ldr x0,[x8,#0x10]` |
| Primera sesión | `SaveCore.first_launch` +0x8C (el constructor lo pone a 1) | `StartupLoading.OnSaveProcessDone` lo copia a `GameGlobals.IsFirstSession` (estático +0x3A; getter `0x4653890`) |
| Idioma de las voces de la carrera | `SaveCore.career_data` +0x38 → `CareerSavedData.vo_language` +0x14 | lo rellena `CareerManager.get_SavedData` (`0x480EF60`) |
| Fichero | `save:/save0`: BinaryFormatter de `SaveGlobals` con 4 bytes de longitud delante (`GameSaveManagerLetsSing.OnLoaded` `0x4586BB0`) | |

`settings_languages` (`text_lang`, `vo_lang`) **no** es un ajuste. Es un evento de telemetría que se crea en
`LanguageSettingsPopup.StopVx` (`0x4649580`) y se envía con `AnalyticsManager.SubmitEvent`. El juego tampoco guarda el
idioma en PlayerPrefs: I2 escribe «I2 Language» al cambiar de idioma, pero `SetupLocalization` lo sobrescribe siempre.

### 1.2 `GameGlobals.GetSystemLanguage` — `0x4652F30`, `int32 (MethodInfo*)` [verificado]

Llama a `nn.oe.Language.GetDesired` (`0x44DA440`, `Il2CppString* (MethodInfo*)`), que es un envoltorio de
`nn::oe::GetDesiredLanguage`, y compara la cadena **exacta** (`String.op_Equality`):

| Cadena del sistema | Resultado |
|---|---|
| `"en-GB"` | 1 En |
| `"fr"` | 2 Fr |
| `"it"` | 3 It |
| `"de"` | 4 De |
| `"es"` | 5 Es |
| `"ja"` | 7 Ja |
| cualquier otra: `"en-US"`, `"es-419"`, `"fr-CA"`, `"pt"`, `"pt-BR"`, `"nl"`, `"ru"`, `"ko"`, `"zh-*"` | **1 En** |

No hay comprobación de región. «pl» no aparece en la tabla, pero la Switch tampoco tiene polaco como idioma del sistema.

### 1.3 `GameManagerAddressables.SetupLocalization` — `0x45830C0`, ranura virtual 29 [verificado]

```
core = GameSaveManager.Instance.SaveCore          // crea GameSaveManagerSwitch si aún no existe
if core.language == None: core.language = GameGlobals.GetSystemLanguage()
switch core.language:                              // tabla de saltos en 0x64476DC
    Fr → "FRENCH"   De → "GERMAN"   Es → "SPANISH"   Pl → "POLISH"
    En, It, Ja, otros → "ENGLISH"
I2.Loc.LocalizationManager.set_CurrentLanguage(...)   // 0x45274F0
ExtensionMethods.ResetCultureInfo(); Debug.Log("SetupLocalization find supported language {0}")
GameManager.+0x170 (GameEvent).Raise(); UIManager.Instance.UpdateTerms()   // 0x45AD350
```

Se llama por la vtable: `GameManager.Instance` (estático +0x0 de `GameManager`), luego `klass+0x308` (método) y
`klass+0x310` (MethodInfo*). Ranura 29: 0x138 + 16·29. Quién la llama:

| Llamador | Cuándo |
|---|---|
| `GameManagerAddressables.Awake` (`0x4582320`) | al arrancar, antes de cargar la partida → título en el idioma del sistema |
| `StartupLoading.GoTo` (`0x480A7A0`) | al salir de la carga, ya con la partida cargada |
| `TutorialPopUp.SetLanguage` (`0x46C9190`) | selector de idioma del primer arranque |
| `LanguagePopupButton.Select` (`0x46492A0`) | menú Opciones → Idioma |
| `SongScoreCheatScreen.Confirm` | depuración |

### 1.4 Quién escribe `SaveCore.language` (+0x24) [verificado]

Se revisaron los 132 llamadores de `get_SaveCore`. Solo tres sitios escriben el campo, aparte de cargar el fichero
(`OnLoaded`) o la copia de PlayFab (`ApplySave`):

1. `SetupLocalization`: escribe el idioma del sistema, pero solo si el campo vale None.
2. `TutorialPopUp.SetLanguage(string)` (`0x46C9190`):
   `core.language = (Language)Enum.Parse(typeof(Language), arg)`, luego `GameManager.Instance.SetupLocalization()` y
   `GameManager.RemoveLayer(this, true, null, null, true)`. No tiene llamadores `bl`: lo invoca un `UnityEvent` de los
   botones del popup, cuyo argumento será «Fr», «En», «De», «Es» o «Pl» **[deducido]**.
3. `LanguagePopupButton.Select` (`0x46492A0`, ranura 8): `toggle(+0x58).isOn = true`,
   `core.language = this.language (+0x60)`, `SetupLocalization()`, `GameSaveManager.Instance.Save()` (ranura 8,
   `+0x1B8`), `languageEvent(+0x68).Raise()` y `UIManager.UpdateTerms()`.

### 1.5 Por qué sale en francés en una partida nueva

Secuencia con «es» y sin fichero de guardado:

1. `Awake` → `SetupLocalization`: `language` vale None, así que se usa `GetSystemLanguage()` = Es → SPANISH. El título
   sale en español.
2. Carga → `DOES_NOT_EXIST` (`StartupLoading.GameSaveManager_OnGameLoaded` `0x480A380`, caso 1):
   `JustLaunchedNewSaveMainMenu = true`. Si la copia de PlayFab tiene `header.number != 0` se llama a
   `ApplySave(false)`; si no, a `NewSave()` (`0x4586580`: log, `ResetCache`, `Save`). `ResetCache` no toca
   `SaveGlobals`, así que `language` sigue valiendo Es.
3. `OnSaveProcessDone` (`0x4809FC0`): como `first_launch` vale 1 → `IsFirstSession = true` → tutoriales del primer
   arranque (`TutorialsManager.CheckTutorial`/`StartTutorial`).
4. Aparece «Idioma del juego» (captura del 8-12 a las 20:25:47, `run-1208-202509/shot_07.png`): título y ayudas
   («EXPLORAR», «CONFIRMAR») en español, opciones FRANÇAIS / ENGLISH / DEUTSCH / ESPAÑOL / POLSKI y **el cursor en
   FRANÇAIS**. El TAS pulsa A → `SetLanguage("Fr")` → `language = 2`. Desde ahí, el contrato de licencia («Contrat
   de Licence Utilisateur Final»), la privacidad, la telemetría y el resto ya salen en francés (shot_08 a shot_12).

Pruebas en los ficheros [verificado]:
- `pc-test/save_backup/nueva_espanol/.../save0`: `SaveCore.language` = **2** (objeto `Voxler.Language`, valor en el
  byte 0x7B7) y `career_data.vo_language` = **5**. Ese 5 solo puede venir de `GetSystemLanguage()` (ver 1.6), así
  que el sistema sí devolvió «es». El francés se escribió después.
- La partida actual de Lichii (`lichii-data/.../save0`): `language` = 2 y `vo_language` = 1. Se creó con la consola en
  otro idioma o en «en-US» **[deducido]**.

Por qué es un `TutorialPopUp` y no el `LanguageSettingsPopup` de Opciones [deducido, falta confirmarlo con los assets o
con un log]: `LanguageSettingsPopup.StartVx` (`0x46493A0`) recorre sus botones y llama a `Select()` en el que coincide
con `SaveCore.language`, y además lo deja como seleccionado (`this+0x20`). Con `language = Es` el cursor habría
empezado en ESPAÑOL. `TutorialPopUp.InitVx` (`0x46C8860`), en cambio, selecciona
`choiceButtonParent(+0x178).GetChild(firstSelectedIndex +0x140)`, un número fijo del prefab, que aquí vale 0
(FRANÇAIS). El orden de los botones coincide con la cabecera de Gridly (apartado 2).

### 1.6 Voces de la carrera (`CareerManager.get_SavedData`) [verificado]

Con `CurrentSku == Ger (3)` hay un caso especial para el alemán. En el resto: si `GetSystemLanguage()` ∈ {Fr, De, Es}
(máscara 0x34) se usa ese idioma para `vo_language`; si no, inglés. `CurrentSku` no tiene llamadores de su setter y
`GameManager.SetupSku` (`0x4580700`) es un `ret`, así que en Switch vale Base (0).

## 2. Idiomas que trae el juego

| Qué | Valores | Fuente |
|---|---|---|
| `Voxler.Language` (partida y código) | None 0, **En 1, Fr 2, It 3, De 4, Es 5, Pl 6, Ja 7**, Count 8 | dump.cs, TypeDefIndex 5027 |
| Idiomas I2 de la interfaz | **FRENCH, ENGLISH, GERMAN, SPANISH, POLISH** (5) | `SetupLocalization` solo usa esos cinco literales. Gridly (`GridlyFunction.SetupDatabases` `0x4546370`) exporta la cabecera CSV `"Key,Type,Description,FRENCH,ENGLISH,GERMAN,SPANISH,POLISH"` |
| Selector del primer arranque | FRANÇAIS, ENGLISH, DEUTSCH, ESPAÑOL, POLSKI (índices 0 a 4) | captura [verificado] |
| It y Ja | están en el enum, pero `SetupLocalization` los trata como **ENGLISH**. No hay textos en italiano ni en japonés | [verificado en el código; el contenido del LanguageSource no se ha extraído] |
| Variantes regionales | **ninguna**: no hay es-ES/es-419, fr/fr-CA ni en-US/en-GB | — |
| Idioma de las canciones (`KaraokeLanguage.Languages`) | English, French, Spanish, German, Korean, Other | categorías del filtro de canciones, no de la interfaz |
| `Gridly.Languages` | más de 100 códigos (enUS, esES, esMX, frCA…) | enum genérico del plugin Gridly. `GridlyLocal.GetStringData` no tiene llamadores `bl`, así que no se usa en ejecución |
| `I2.Loc.GoogleLanguages` | nombres como «Spanish (Mexico)» | tabla genérica de I2, no indica idiomas incluidos |

El contenido real del `LanguageSource` (asset «I2Languages») no se ha podido abrir porque el RomFS base no está
extraído. La lista de cinco idiomas sale del código, del literal de Gridly y de la captura.

## 3. Arreglo en el mod (exlaunch)

Reglas: solo instalar hooks en `exl_main` (`HOOK_DEFINE_TRAMPOLINE` + `InstallAtOffset`). **Nunca usar nn::fs desde
`exl_main`** (el juego aborta con 2002-6459). Todo lo demás se hace dentro de los hooks, que corren en el hilo
principal de Unity.

### 3.1 Recomendado: que el selector del juego empiece en el idioma del sistema

Se respeta la elección del usuario y se sigue enseñando el selector una sola vez, como ya hace el juego. Solo cambia el
botón inicial.

```cpp
namespace lang {
    constexpr uintptr_t TutorialPopUp_InitVx   = 0x46C8860;  // void (TutorialPopUp*, MethodInfo*), ranura 11
    constexpr uintptr_t GameGlobals_IsFirstSes = 0x4653890;  // bool (MethodInfo*)
    constexpr uintptr_t oe_Language_GetDesired = 0x44DA440;  // Il2CppString* (MethodInfo*)
    constexpr uintptr_t Object_get_name        = 0x5D87630;  // Il2CppString* (Object*, MethodInfo*), para el log
    constexpr uintptr_t Transform_childCount   = 0x5D9E780;  // int (Transform*, MethodInfo*), para el log
    // TutorialPopUp: popUpType +0x124 (1 Choice, 3 Illustrated_Choice), ChoicesButtons +0x138 (List: _size +0x18),
    // firstSelectedIndex +0x140, choiceButtonParent +0x178; Tutorial.Id +0x110 (string)
    static bool done = false;

    static int IndexForSystem() {            // orden del selector: FR 0, EN 1, DE 2, ES 3, PL 4
        auto *s = Game<void *(*)(void *)>(oe_Language_GetDesired)(nullptr);
        const char16_t *c = s ? (const char16_t *)((u8 *)s + 0x14) : u"";   // Il2CppString: length +0x10, chars +0x14
        if (c[0] == 'e' && c[1] == 's') return 3;      // es, es-419
        if (c[0] == 'f' && c[1] == 'r') return 0;      // fr, fr-CA
        if (c[0] == 'd' && c[1] == 'e') return 2;
        if (c[0] == 'p' && c[1] == 'l') return 4;
        return 1;                                      // en-*, it, ja, pt, nl, ru, ko, zh...: inglés, como el juego
    }
}
HOOK_DEFINE_TRAMPOLINE(TutorialPopUpInit) {
    static void Callback(u8 *self, void *method) {
        int type = *(int *)(self + 0x124);
        u8 *list = *(u8 **)(self + 0x138);
        int n = list ? *(int *)(list + 0x18) : 0;
        if (!lang::done && (type == 1 || type == 3) && n == 5
            && Game<bool (*)(void *)>(lang::GameGlobals_IsFirstSes)(nullptr)) {
            *(int *)(self + 0x140) = lang::IndexForSystem();
            lang::done = true;
        }
        Orig(self, method);   // InitVx lee +0x140 y deja ese botón como seleccionado (this+0x20)
    }
};
// en exl_main: TutorialPopUpInit::InstallAtOffset(lang::TutorialPopUp_InitVx);
```

Cómo se reconoce el popup: tiene elección (tipo 1 o 3), cinco botones y aparece en la primera sesión. El popup de
telemetría tiene 2 botones y el contrato y la privacidad son de tipo Simple. Para comprobarlo antes de dar por buena
la condición, en la primera prueba conviene registrar con `svcOutputDebugString` el nombre (`Object.get_name`),
`Tutorial.Id` (+0x110), `popUpType`, `n` y `choiceButtonParent.childCount`, y quedarse con el nombre o el Id exactos
**[pendiente de una ejecución]**. Si el padre tiene más hijos que botones, el índice habría que ajustarlo.

Con esto, el TAS que pulsa A elige ESPAÑOL. Al confirmar, `SetLanguage("Es")` guarda 5 y todo sigue en español.

### 3.2 Opcional: «es-419» y «fr-CA» → Es y Fr

Hook de `GameGlobals.GetSystemLanguage` (`0x4652F30`, `int32 (MethodInfo*)`): llamar a `Orig`. Si devuelve 1 (En),
volver a leer `nn.oe.Language.GetDesired` (`0x44DA440`) y devolver 5 si empieza por «es» o 2 si empieza por «fr». Este
cambio afecta al idioma del título (`Awake`), al valor por defecto de `SaveCore.language` y a `vo_language`. No cambia
el comportamiento con «es» ni con «fr», que ya funcionan bien.

### 3.3 Alternativa forzada, sin selector [no probada]

Para no enseñar el selector: en el hook de 3.1, en vez de cambiar el índice, guardar `self` y en el siguiente
`Tutorial.UpdateVx` (`0x46C7A60`, ranura 18; la comparten todos los tutoriales, así que hay que comprobar
`self == guardado`) llamar una vez a `TutorialPopUp.SetLanguage(self, CreateString("Es"), nullptr)` (`0x46C9190`;
`String.CreateString(sbyte*)` `0x49B8410`, como en `companion.cpp`). Eso guarda el idioma, llama a
`SetupLocalization` y cierra el popup con `RemoveLayer`, igual que si se pulsara el botón. No está comprobado si así el
tutorial se marca como hecho y deja de salir en el siguiente arranque. Por eso se recomienda 3.1.

### 3.4 Abrir el `LanguageSettingsPopup` de Opciones al arrancar: no conviene

- `Settings.OpenLanguagePopup` (`0x464AD70`, `void (Settings*, MethodInfo*)`):
  `this+0x28 = GameManager.Instance.(+0x30).(+0x40)`. Si `languageSettingsPopup` (+0x98) es nulo, lo crea con
  `Object.Instantiate<LanguageSettingsPopup>(LanguageSettingsPopupPrefab +0x88, ParentPopUp +0xB0)` (lo guarda en
  +0x98) y después llama a `GameManager.SwitchLayer(popup, null, false, false)` (`0x4581390`). En el prefab hay además
  una variante alemana (`LanguageSettingsGerPopupPrefab` +0x90).
- Hace falta un objeto `Settings` vivo, con el prefab y el padre serializados. Solo existe cuando la pantalla de
  Opciones está cargada. Al arrancar no existe y no hay otra referencia al prefab.
- Se podría enganchar `Settings.StartVx` (`0x464A930`) y llamar a `OpenLanguagePopup(this)` después de `Orig` cuando
  haya una marca puesta, pero el usuario tendría que entrar en Opciones. Como el juego ya enseña su propio selector la
  primera vez (1.5), basta con 3.1.
- Si se abre, `LanguageSettingsPopup.StartVx` ya deja seleccionado el idioma guardado. Al confirmar se llama a
  `LanguagePopupButton.Select`, que guarda la partida.

### 3.5 Arreglar una partida que ya está en francés

En el juego: Opciones → Idioma → ESPAÑOL. Eso llama a `LanguagePopupButton.Select`, que escribe 5 y guarda. No
conviene parchear `save0` a mano: el valor está en un BinaryFormatter y su posición cambia de una partida a otra
(0x7B7 solo vale para las dos partidas de prueba).
