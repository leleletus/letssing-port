# Constructor: de tu volcado a tus paquetes

El constructor arma, a partir de **tu propia copia** de Let's Sing 2026 y de **las claves de tu consola**, los paquetes
para las plataformas que elijas, todos con el mod (saltar intro y final, canción aleatoria, hasta 4 micrófonos,
celular como micrófono, salas para cantar a distancia, idioma). Además indica dónde va cada cosa y pone tus
canciones en cada equipo.

Nada del juego se descarga ni se incluye en el repositorio: todo sale de tu volcado. Tus claves solo se leen en tu
equipo y nunca van dentro de un paquete.

## Qué necesitas

- **Un PC con Linux** (o Windows con WSL2) y Python 3 con Tkinter.
- **Tu volcado**: el juego base `0100EE4020D18000`, la actualización **v131072** (0.2.0) y, si los tienes, los DLC
  (`.nsp`, `.xci`, `.nsz` o `.xcz`). Con otra versión de la actualización el mod no funciona.
- **`prod.keys`** de tu consola (y `title.keys` si lo tienes).
- Para algunos destinos, herramientas de compilación. El constructor revisa qué tienes y te dice qué falta:

| Destino | Qué hace falta en tu PC | Tiempo |
|---|---|---|
| Switch | nada si el mod ya está compilado; si no, devkitPro (devkitA64) | segundos |
| Switch 2 (NRO homebrew) | podman, git, Python 3.14, cmake y un compilador de C, .NET SDK 10 y tu volcado | varias horas la primera vez; después, minutos |
| Switch 2 (kaiHEN) | devkitPro y tu volcado (si la variante de ganchos fijos no está compilada) | minutos |
| PC Linux | podman, git, curl | ~1 h la primera vez |
| PC Windows | el zip ya compilado; si no hay, un Windows 10/11 (o una máquina virtual) para compilarlo una vez | ~2 h la primera vez |
| Android | Python 3.14, cmake y un compilador de C, .NET SDK 10, Java 21 y el SDK de Android | varias horas la primera vez |
| CantaMic | Java 21 y el SDK de Android (build-tools 36.0.0) | 1 minuto |
| Servidor de salas | nada | segundos |

## Empezar

```
git clone --recursive https://github.com/leleletus/letssing-port
cd letssing-port
./constructor.sh
```

(`--recursive` trae también el mod, que está en su propio repositorio. Si ya lo clonaste sin esa opción,
`./constructor.sh` lo descarga solo.)

### 1. Tu juego

**Agregar carpeta…** con la carpeta donde tienes el juego, la actualización y los DLC (o **Agregar archivos…**). El
constructor reconoce cada archivo por su nombre (`[0100EE4020D18000][v0]`, `[v131072]` …) o, si no lo dice, por el
ticket que lleva dentro, y avisa si falta algo. Elige tu `prod.keys` (si está en `~/.switch/prod.keys` ya aparece).

### 2. Qué construir

Marca los destinos. Debajo de cada uno se ve qué tiene tu PC (**listo**) y qué le falta (**FALTA**, con cómo
instalarlo). **Revisar este equipo de nuevo** vuelve a mirarlo después de instalar algo.

### 3. Canciones

Las canciones propias se hacen con el conversor **ultrastar2singIt**
(<https://github.com/leleletus/ultrastar2singIt>): descarga canciones de USDB o usa las tuyas (formato UltraStar),
revisa el tono y el ritmo, y arma un parche que el juego ve como un DLC más (hace falta tener el DLC
`0100EE4020D19003`).

- **Descargar el conversor…** lo clona; **Abrir el conversor** lo abre.
- **Canciones convertidas**: la carpeta de salida del conversor (la que contiene `0100EE4020D19003/romfs`). El
  constructor cuenta las canciones del parche.

### 4. Construir

Opciones: la carpeta de salida, el servidor de salas que CantaMic trae escrito (opcional), el límite de memoria de los
pasos pesados (recomendado con 16 GB o menos) y los hilos de compilación. **Construir** arma todo en
`<salida>/LetsSing_v<versión>/`:

```
1_Switch/            LetsSing2026_mod_v11_Switch.zip
2_Switch2_kaiHEN/    ..._Switch2_kaiHEN.zip y ..._ganchos_fijos_Atmosphere.zip
2_Switch2_NRO/       switch/peanuts/ (LetsSing-Peanuts.nro, env.txt, host_args.txt, game/ con tu juego preparado)
3_PC_Linux/          LetsSing-PC-x86_64.AppImage
4_PC_Windows/        LetsSing-PC-Windows.zip
5_Android/           LetsSing-Android-peanuts.apk, env-normal.txt, env-gama-baja.txt, sdmc/
6_CantaMic_celular/  CantaMic-<versión>.apk
7_Servidor_salas/    lsroom_server.py, lsroom.service, deploy.sh
LEEME.md             dónde va cada cosa (lo mismo que abajo), lo que faltó y por qué
GUIA_RAPIDA.md       cómo se usa todo
SHA256SUMS.txt
```

Si un destino falla, los demás siguen y el motivo queda en el registro y en `LEEME.md`. **Cancelar** detiene el paso
en curso. Volver a construir reutiliza lo ya hecho (el juego importado, los shaders traducidos, la compilación de
Lichii).

**Windows sin zip compilado:** el constructor arma un kit en `<salida>/build/kit-windows`. Cópialo a un Windows 10/11
(o compártelo con una máquina virtual) y abre `go.bat`: instala MSYS2, compila y deja
`out/LetsSing-PC-Windows.zip`. Vuelve a construir "PC Windows" y el constructor lo toma de ahí.

### 5. Instalar

Acciones sobre tus equipos, solo cuando pulsas el botón:

- **Instalar en este PC**: copia tus claves a la carpeta de Lichii (sin reemplazar unas que ya tengas) y enlaza tus
  canciones.
- **Enviar al celular** (adb por USB o depuración inalámbrica): instala el APK y copia los ajustes, el juego
  importado, el paquete con el mod y tus canciones. Perfil `gama-baja` para celulares de 6 GB.
- **Canciones a la Switch** (ftpd abierto en la consola): sube a la SD solo las canciones que cambiaron.
- **Buscar la Switch y el celular en la red** rellena la IP de la Switch y el dispositivo adb.

## Actualizar la Switch 2 (NRO)

La app y el juego preparado van separados. Para pasar a una versión nueva basta con cambiar `switch/peanuts/LetsSing-Peanuts.nro` por el de la
[versión publicada](https://github.com/leleletus/letssing-port/releases); no hace falta volver a construir ni copiar los varios GB del
juego. Solo si las notas dicen que cambia el mod hay que construir otra vez y copiar `game/pack`.

## Dónde va cada cosa

| Plataforma | Mod | Canciones (`0100EE4020D19003/romfs` del conversor) |
|---|---|---|
| Switch | zip en la raíz de la SD (`atmosphere/contents/0100EE4020D18000/exefs/`) | `atmosphere/contents/0100EE4020D19003/romfs` |
| Switch 2 (kaiHEN, FW 23.0.1) | zip de kaiHEN en la raíz de la SD | `kaihen/contents/0100EE4020D19003/romfs` |
| Switch 2 (NRO, FW 23.0.1) | dentro de `game/pack`; se copia la carpeta `switch` a la raíz de la SD | `switch/peanuts/game/aoc3_overlay` (el contenido de `romfs`) |
| PC Linux | lo instala el AppImage solo | `~/.local/share/lichii/load/0100EE4020D19003/canciones/romfs` |
| PC Windows | ya viene en el zip | `LetsSing-PC\user\load\0100EE4020D19003\canciones\romfs` |
| Android | dentro del paquete del juego | `/sdcard/LetsSingSongs/dlc3/` (lo lee por `DM_AOC_OVERLAY` del archivo de ajustes) |

En PC y Android, la primera vez: claves y firmware de tu consola desde el menú del emulador (PC) y el driver
**Turnip** en la app (Android). Todo el detalle de uso: [`GUIA_RAPIDA.md`](GUIA_RAPIDA.md).

## Sin interfaz

```
python3 builder/letssing_builder.py --revisar
python3 builder/letssing_builder.py --cli --juego "<carpeta del juego>" --keys ~/.switch/prod.keys \
        --destinos switch,switch2,switch2_nro,pc_linux,pc_windows,android,cantamic,servidor \
        --salida <carpeta> --canciones <salida del conversor>
```

## Configuración local

Las rutas y direcciones de tu casa no están en el código: el constructor y los scripts las leen de `config.env`
(copia de [`config.env.example`](../config.env.example), fuera de git) o las descubren en la red. Lo elegido en la
interfaz se recuerda en `~/.config/letssing-port/constructor.json`. Ver la sección "Configuración local" del
[README](../README.md).

## Licencias

El constructor no redistribuye nada del juego. Los programas que compila son software libre: Lichii (GPL-3, fork de
Eden/yuzu) y peanuts-native (GPL-3); sus fuentes y nuestros parches (`patches/`) son públicos. Si compartes un programa
de PC, Android o Switch 2 con otra persona, compártelo junto con esas fuentes y sin tus claves ni tu volcado. La carpeta
`game` de la Switch 2, el `.nup` y los paquetes de Android salen de tu juego: **no se comparten**. Los créditos de todos los
proyectos están en el [README](../README.es.md#créditos).
