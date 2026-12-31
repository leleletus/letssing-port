"""Textos para el usuario: el LEEME.md de la carpeta de salida y la ayuda de "¿dónde va cada cosa?" de la interfaz."""
from __future__ import annotations

from datetime import date

from nucleo import CONVERTER_URL, DESTINOS, MOD_URL, ROOT, SONGS_DLC, TITLE, UPDATE_VERSION, VERSION

FUNCIONES = """- **Saltar intro y final**: ZR o ZL durante la intro; mantener ZL o ZR 1,5 s al final.
- **Canción aleatoria**: ZL+ZR en la lista de canciones.
- **Hasta 4 micrófonos USB** (adaptadores SingStar en modo SingStar).
- **El celular como micrófono** con la app CantaMic y el "Código de la aplicación" del menú principal.
- **Salas para cantar a distancia**: cada uno en su casa con su juego; tus amigos son un jugador más, con su voz y su
  puntaje en tu pantalla. En Feat cantan juntos en el mismo equipo.
- **Idioma**: una partida nueva empieza en el idioma de la consola."""

COMO = {
    'switch': f"""Descomprime `LetsSing2026_mod_v{VERSION}_Switch.zip` en la **raíz de la SD** (crea
`atmosphere/contents/{TITLE}/exefs/`). Si antes usabas la variante de ganchos fijos, borra
`atmosphere/exefs_patches/letssing_mod`. Hace falta la actualización v{UPDATE_VERSION} del juego instalada.""",
    'switch2': f"""- **Switch 2 con kaiHEN** (solo firmware 23.0.1): descomprime `..._Switch2_kaiHEN.zip` en la raíz de la SD
  (crea `kaihen/contents/...` y `kaihen/exefs_patches/...`).
- **Switch 1 sin `main.npdm`**: el zip `..._ganchos_fijos_Atmosphere.zip` es la misma variante para Atmosphère.""",
    'switch2_nro': """Para una Switch 2 con **kaiHEN** (solo firmware 23.0.1). El juego no se instala: es una app del hbmenu.
1. Copia la carpeta `switch` a la **raíz de la SD** (queda `switch/peanuts/`; son varios GB).
2. En el menú HOME, mantén **R** y pulsa **A** sobre cualquier juego de 64 bits, sin soltar R hasta ver el hbmenu.
   Vale un juego de Switch 2 (probado: Nintendo Switch Sports Resort) o de Switch 1 (probado: Mario Kart 8 Deluxe con su
   actualización 4.0 o posterior, que lo convierte a 64 bits; sin ella no sirve).
3. Abre **Let's Sing (peanuts)**. Para salir, **HOME**.
- **+ y − durante 1,5 s**: muestra u oculta el panel de rendimiento (fps, núcleos, memoria).
- **Micrófonos**: la consola solo da **uno físico a la vez** (el integrado, la toma de auriculares o el último USB que
  conectes). Los demás jugadores, con CantaMic o en una sala.
- Para actualizar basta con cambiar `LetsSing-Peanuts.nro`; si la versión nueva trae otro mod, cambia también `game/pack`.""",
    'pc_linux': """Dale permiso de ejecución a `LetsSing-PC-x86_64.AppImage` y ábrelo. La primera vez, en su menú:
**Herramientas > Instalar claves** (tu `prod.keys`) e **Instalar firmware** (el de tu consola); después
**Archivo > Agregar carpeta de juegos** con tu Let's Sing 2026 (juego, actualización y DLC). El mod se instala solo.
El botón **"Instalar en este PC"** del constructor copia tus claves y enlaza tus canciones por ti.""",
    'pc_windows': """Descomprime `LetsSing-PC-Windows.zip` donde quieras y abre **`LetsSing.bat`** (siempre por ahí:
activa los micrófonos automáticos). La primera vez: Herramientas > Instalar claves y firmware, y Archivo > Agregar
carpeta de juegos. Todo se guarda dentro de la carpeta, en `user`.""",
    'android': f"""Requisitos: Android 13 o más nuevo, GPU Adreno con Vulkan 1.3 (8 GB de RAM o más; con 6 GB usa el
perfil `env-gama-baja.txt`).
1. Con el celular conectado por adb (USB o depuración inalámbrica), el botón **"Enviar al celular"** del constructor
   instala el APK y copia los ajustes, el juego importado y el paquete con el mod. A mano:
   - `adb install LetsSing-Android-peanuts.apk`
   - `env-normal.txt` → `Android/data/dev.nxnative.android.lstest/files/env-{TITLE}.txt`
   - la carpeta `sdmc` → `Android/data/dev.nxnative.android.lstest/files/`
   - el `.nup` y la carpeta `{TITLE}-work/android-pack` (de tu carpeta de trabajo de peanuts) →
     `/sdcard/Peanut Roms/Let's Sing 2026/`
2. En la app, elige el driver **Turnip** (el de Qualcomm de serie se cierra al compilar shaders).
3. Permite el micrófono. Los micrófonos USB piden permiso uno por uno al conectarlos.""",
    'cantamic': """Instala el APK en cada celular que se vaya a usar como micrófono o para las salas. Para las salas a
distancia, la CantaMic publicada ya usa el servidor público; si compilas la tuya o tu grupo tiene servidor propio, su dirección
va en **Ajustes**.""",
    'servidor': """Solo si vas a alojar salas: `deploy.sh <host>` instala `lsroom_server.py` como servicio (systemd) en
un equipo Linux tuyo; luego abre el puerto **TCP 47900** en el router hacia ese equipo y pasa tu dominio o IP pública a
tus amigos (va en Ajustes de CantaMic). Para probar en casa basta con `python3 lsroom_server.py`.""",
}

CANCIONES = f"""## Tus canciones

Las canciones propias se hacen con el conversor **ultrastar2singIt** ({CONVERTER_URL}): descarga canciones de USDB
o usa las tuyas (formato UltraStar), conviértelas y te deja el parche `{SONGS_DLC}/romfs` (aparecen en el juego
como un DLC más; hace falta tener el DLC `{SONGS_DLC}`). Dónde va ese `romfs`:

| Plataforma | Dónde | Cómo |
|---|---|---|
| Switch / Switch 2 | `atmosphere/contents/{SONGS_DLC}/romfs` en la SD | botón "Canciones a la Switch" (FTP con ftpd abierto) o `tools/pasar_a_switch.sh <ip>:5000` del conversor |
| Switch 2 (NRO) | `switch/peanuts/game/aoc3_overlay` en la SD | copia dentro el contenido de la carpeta `romfs` del parche |
| PC Linux | `~/.local/share/lichii/load/{SONGS_DLC}/canciones/romfs` | botón "Instalar en este PC" (un enlace: se actualiza solo) |
| PC Windows | `LetsSing-PC\\user\\load\\{SONGS_DLC}\\canciones\\romfs` | copia la carpeta `romfs` del parche |
| Android | `/sdcard/LetsSingSongs/dlc3/` | botón "Enviar al celular", o `adb push --sync <romfs>/. /sdcard/LetsSingSongs/dlc3/` |

Los paquetes no llevan las canciones (pueden ser decenas de GB): se ponen una vez y se actualizan con lo que cambió."""

CLAVES = """## Tus claves

`prod.keys` y `title.keys` son de **tu** consola y solo sirven para leer **tu** volcado. Nunca están dentro de los
paquetes ni se suben a ningún sitio; no los compartas."""


def ayuda_destinos():
    """Texto de "¿dónde va cada cosa?" para la interfaz."""
    partes = [f'Let\'s Sing 2026 · v{VERSION}\n']
    for k, (nombre, _) in DESTINOS.items():
        partes.append(f'■ {nombre}\n{_plano(COMO[k])}\n')
    partes.append(_plano(CANCIONES))
    return '\n'.join(partes)


def _plano(md):
    return md.replace('**', '').replace('`', '')


def escribir_leeme(c, fallos):
    hechos = dict(c.hechos)
    lines = [f'# Let\'s Sing 2026 · v{VERSION} ({date.today().isoformat()})', '',
             'Hecho con el constructor de letssing-port a partir de tu propio volcado. Mod: ' + MOD_URL, '',
             FUNCIONES, '']
    carpetas = {'switch': '1_Switch', 'switch2': '2_Switch2_kaiHEN', 'switch2_nro': '2_Switch2_NRO',
                'pc_linux': '3_PC_Linux',
                'pc_windows': '4_PC_Windows', 'android': '5_Android', 'cantamic': '6_CantaMic_celular',
                'servidor': '7_Servidor_salas'}
    for k in c.ORDEN:
        if k not in c.op.destinos:
            continue
        estado = '' if k in hechos else ' (no se armó: ver "Lo que falta")'
        lines += [f'## {DESTINOS[k][0]} · `{carpetas[k]}`{estado}', '', COMO[k], '']
    lines += [CANCIONES, '', CLAVES, '']
    if c.pendientes or fallos:
        lines += ['## Lo que falta', '']
        lines += [f'- {p}' for p in c.pendientes]
        lines += [f'- {DESTINOS[d][0]}: {e}' for d, e in fallos]
        lines.append('')
    (c.out / 'LEEME.md').write_text('\n'.join(lines), encoding='utf-8')
    src = ROOT / 'docs' / 'GUIA_RAPIDA.md'
    if src.is_file():
        (c.out / 'GUIA_RAPIDA.md').write_text(src.read_text(encoding='utf-8'), encoding='utf-8')
