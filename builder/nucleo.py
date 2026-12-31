"""Lógica del constructor de Let's Sing (sin interfaz).

Revisa el volcado del juego y las claves, dice qué le falta a este equipo para cada destino y arma los paquetes con
los scripts del repositorio. La interfaz gráfica (letssing_builder.py) y el modo de terminal usan solo esto.
Nada del juego se descarga ni se incluye: todo sale del volcado y las claves del propio usuario.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import lsconf  # noqa: E402

TITLE = '0100EE4020D18000'          # Let's Sing 2026
UPDATE_TITLE = '0100EE4020D18800'   # su actualización
UPDATE_VERSION = 131072             # la única versión con la que funcionan el mod y los parches (0.2.0)
DLC_PREFIX = '0100EE4020D19'        # los DLC del juego
SONGS_DLC = '0100EE4020D19003'      # el DLC que lleva las canciones convertidas (LayeredFS)
VERSION = (ROOT / 'VERSION').read_text().strip()
CONVERTER_URL = 'https://github.com/leleletus/ultrastar2singIt'
MOD_URL = 'https://github.com/leleletus/letssing2026-skip-intro'
ANDROID_PKG = 'dev.nxnative.android.lstest'

DESTINOS = {
    'switch': ('Switch (Atmosphère)', 'El mod en un zip para la raíz de la SD. No necesita el volcado.'),
    'switch2': ('Switch 2 (kaiHEN) y Switch sin main.npdm',
                'La variante de ganchos fijos del mod. Se compila con el volcado (exefs de la actualización).'),
    'switch2_nro': ('Switch 2 (NRO homebrew)', 'El juego como app del hbmenu (kaiHEN), hecho con tu volcado. No hace falta '
                    'instalar el juego en la consola.'),
    'pc_linux': ('PC Linux (AppImage)', 'Lichii con los parches y el mod. Se compila en un contenedor (podman, ~1 h).'),
    'pc_windows': ('PC Windows', 'Con el zip ya compilado se arma al momento; si no, se prepara el kit para compilarlo '
                                 'en un Windows (go.bat).'),
    'android': ('Android (peanuts-native)', 'APK + paquete del juego con el mod, hecho con tu volcado (varias horas '
                                            'la primera vez: traduce los shaders).'),
    'cantamic': ('CantaMic (app del celular)', 'El celular como micrófono y para las salas.'),
    'servidor': ('Servidor de salas', 'Para alojar salas propias (Python 3, sin dependencias).'),
}


# ------------------------------------------------------------------------------------------------ volcado y claves

@dataclass
class Archivo:
    ruta: Path
    tipo: str            # base | update | dlc | otro
    titulo: str = ''
    version: int | None = None


@dataclass
class Volcado:
    base: Archivo | None = None
    update: Archivo | None = None
    dlc: list[Archivo] = field(default_factory=list)
    otros: list[Archivo] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def archivos(self):
        return [a for a in [self.base, self.update, *self.dlc] if a]

    @property
    def completo(self):
        return bool(self.base and self.update and self.update.version in (UPDATE_VERSION, None))


EXTS = ('.nsp', '.xci', '.nsz', '.xcz')


def _pfs0_names(path):
    """Nombres de los archivos dentro de un NSP (contenedor PFS0, cabecera sin cifrar)."""
    try:
        with open(path, 'rb') as f:
            head = f.read(16)
            if len(head) < 16 or head[:4] != b'PFS0':
                return []
            n, size = struct.unpack_from('<II', head, 4)
            if n > 4096 or size > 1 << 20:
                return []
            f.seek(16 + n * 0x18)
            return [s.decode(errors='replace') for s in f.read(size).split(b'\0') if s]
    except OSError:
        return []


def clasificar(path: Path) -> Archivo:
    """Qué es un archivo del volcado: por el nombre ([título][vN]) o por el ticket que lleva dentro (<rights id>.tik)."""
    name = path.name
    tid = next(iter(re.findall(r'\[([0-9A-Fa-f]{16})\]', name)), '').upper()
    ver = re.search(r'\[v(\d+)\]', name)
    version = int(ver.group(1)) if ver else None
    if not tid:
        tiks = [n for n in _pfs0_names(path) if n.lower().endswith('.tik')]
        if tiks:
            tid = tiks[0][:16].upper()
    if tid == TITLE:
        return Archivo(path, 'base', tid, version)
    if tid == UPDATE_TITLE or (tid == TITLE and version):
        return Archivo(path, 'update', tid, version)
    if tid.startswith(DLC_PREFIX):
        return Archivo(path, 'dlc', tid, version)
    return Archivo(path, 'otro', tid, version)


def analizar_volcado(entradas) -> Volcado:
    """entradas: archivos o carpetas (se miran sus .nsp/.xci/.nsz/.xcz, sin entrar en subcarpetas)."""
    v = Volcado()
    files = []
    for e in entradas:
        e = Path(e).expanduser()
        if e.is_dir():
            files += sorted(p for p in e.iterdir() if p.suffix.lower() in EXTS)
        elif e.is_file():
            files.append(e)
    for f in files:
        a = clasificar(f)
        if a.tipo == 'base' and a.version:            # [0100EE4020D18000][v131072] también es la actualización
            a.tipo = 'update'
        if a.tipo == 'base':
            if v.base:
                v.avisos.append(f'hay dos archivos del juego base; uso {v.base.ruta.name}')
            else:
                v.base = a
        elif a.tipo == 'update':
            if v.update is None or (a.version or 0) > (v.update.version or 0):
                v.update = a
        elif a.tipo == 'dlc':
            v.dlc.append(a)
        else:
            v.otros.append(a)
    if not v.base:
        v.avisos.append('falta el juego base (0100EE4020D18000)')
    if not v.update:
        v.avisos.append('falta la actualización v131072: sin ella no funcionan ni el mod ni los parches')
    elif v.update.version is None:
        v.avisos.append(f'no sé la versión de {v.update.ruta.name}: tiene que ser la v131072 (0.2.0)')
    elif v.update.version != UPDATE_VERSION:
        v.avisos.append(f'la actualización es la v{v.update.version}; el mod solo funciona con la v{UPDATE_VERSION}')
    for o in v.otros:
        v.avisos.append(f'{o.ruta.name} no es de Let\'s Sing 2026 (se ignora)')
    return v


def revisar_claves(prod_keys) -> list[str]:
    """Problemas del prod.keys (lista vacía si está bien). No muestra ni copia ninguna clave."""
    p = Path(prod_keys).expanduser() if prod_keys else None
    if not p or not p.is_file():
        return ['falta el archivo prod.keys']
    names = set()
    for line in p.read_text(errors='replace').splitlines():
        m = re.match(r'\s*([a-z0-9_]+)\s*=\s*[0-9A-Fa-f]{32,}', line)
        if m:
            names.add(m.group(1))
    faltan = [k for k in ('header_key', 'key_area_key_application_00') if k not in names]
    return [f'al prod.keys le falta {k}' for k in faltan]


# ------------------------------------------------------------------------------------------------ requisitos

@dataclass
class Requisito:
    ok: bool
    texto: str
    ayuda: str = ''


def _cmd(name):
    return shutil.which(name) is not None


def _mod_listo(variante='dist'):
    d = Path(lsconf.get('LS_MOD_DIR')) / variante / 'atmosphere'
    if variante == 'dist':
        return (d / 'contents' / TITLE / 'exefs' / 'subsdk9').is_file() and \
               (d / 'contents' / TITLE / 'exefs' / 'main.npdm').is_file()
    return (d / 'contents' / TITLE / 'exefs' / 'subsdk9').is_file() and \
        any((d / 'exefs_patches' / 'letssing_mod').glob('*.ips'))


def _devkitpro():
    dkp = Path(os.environ.get('DEVKITPRO', '/opt/devkitpro'))
    return (dkp / 'devkitA64' / 'bin' / 'aarch64-none-elf-gcc').is_file()


def _android_sdk():
    return Path(os.environ.get('ANDROID_HOME') or Path.home() / 'Android' / 'Sdk')


def _java_home():
    j = os.environ.get('JAVA_HOME')
    if j:
        return Path(j)
    for c in ('/usr/lib/jvm/java-21-openjdk', '/usr/lib/jvm/java-21-openjdk-amd64', '/usr/lib/jvm/default'):
        if Path(c, 'bin', 'javac').exists():
            return Path(c)
    return None


def _python314():
    for name in ('python3.14', 'python3'):
        exe = shutil.which(name)
        if exe:
            r = subprocess.run([exe, '-c', 'import sys; print(sys.version_info >= (3, 14))'],
                               capture_output=True, text=True)
            if r.stdout.strip() == 'True':
                return exe
    return None


def requisitos(destino) -> list[Requisito]:
    r = []
    mod = Path(lsconf.get('LS_MOD_DIR'))
    if destino in ('switch', 'pc_linux', 'pc_windows'):
        r.append(Requisito(_mod_listo('dist') or _devkitpro(),
                           'mod compilado' if _mod_listo('dist') else 'mod: se compila con devkitPro',
                           'instala devkitPro (devkitA64 y switch-tools) o pon el mod compilado en ' + str(mod / 'dist')))
    if destino in ('switch2', 'switch2_nro', 'android'):
        listo = _mod_listo('dist-static')
        r.append(Requisito(listo or _devkitpro(),
                           'mod de ganchos fijos compilado' if listo else 'mod de ganchos fijos: se compila con '
                                                                          'devkitPro y el exefs de tu volcado',
                           'instala devkitPro o pon el mod compilado en ' + str(mod / 'dist-static')))
    if (destino == 'switch2' and not _mod_listo('dist-static')) or destino in ('android', 'switch2_nro'):
        r.append(Requisito(_cmd('cmake') and (_cmd('cc') or _cmd('gcc') or _cmd('clang')),
                           'cmake y un compilador de C (importador de peanuts)', 'instala cmake y gcc o clang'))
        r.append(Requisito(_python314() is not None, 'Python 3.14 o más nuevo (peanuts)', 'instala python3.14'))
    if destino == 'pc_linux':
        r.append(Requisito(_cmd('podman'), 'podman (compila en un contenedor Ubuntu 24.04)', 'instala podman'))
        r.append(Requisito(_cmd('git') and _cmd('curl'), 'git y curl', 'instala git y curl'))
    if destino == 'pc_windows':
        zip_ok = Path(lsconf.get('LS_WIN_ZIP')).is_file()
        r.append(Requisito(True, 'zip de Windows ya compilado' if zip_ok else
                           'sin zip de Windows: se arma el kit y se compila en un Windows con go.bat (una vez)'))
        if not zip_ok:
            r.append(Requisito(_cmd('git') and _cmd('curl') and _cmd('zstd'), 'git, curl y zstd', 'instálalos'))
    if destino == 'switch2_nro':
        r.append(Requisito(_cmd('podman'), 'podman (compila el NRO en el contenedor ounce-devkit)', 'instala podman'))
        r.append(Requisito(_cmd('git'), 'git', 'instala git'))
        r.append(Requisito(_cmd('dotnet'), '.NET SDK (traduce los shaders)', 'instala dotnet-sdk 10'))
    if destino == 'android':
        r.append(Requisito(_cmd('dotnet'), '.NET SDK (traduce los shaders)', 'instala dotnet-sdk 10'))
        r.append(Requisito(_java_home() is not None, 'Java 21 (JDK)', 'instala java-21-openjdk o define JAVA_HOME'))
        r.append(Requisito(_android_sdk().is_dir(), 'SDK de Android', 'instala el SDK (Android Studio o '
                                                                         'commandline-tools) o define ANDROID_HOME'))
    if destino == 'cantamic':
        bt = _android_sdk() / 'build-tools' / '36.0.0'
        r.append(Requisito(bt.is_dir(), 'SDK de Android con build-tools 36.0.0',
                           'sdkmanager "build-tools;36.0.0" "platforms;android-36"'))
        r.append(Requisito(_java_home() is not None, 'Java 21 (JDK)', 'instala java-21-openjdk o define JAVA_HOME'))
    return r


def ruta_nup() -> Path:
    """El juego importado; si ya está, no hacen falta ni el volcado ni las claves."""
    return Path(lsconf.get('LS_PEANUTS_WORK')).expanduser() / f"Let's Sing 2026 [{TITLE}][v{UPDATE_VERSION}].nup"


def necesita_volcado(destinos) -> bool:
    if ruta_nup().is_file():
        return False
    return any(d in destinos for d in ('android', 'switch2_nro')) or ('switch2' in destinos and not _mod_listo('dist-static'))


# ------------------------------------------------------------------------------------------------ ejecución

class Cancelado(Exception):
    pass


class FalloPaso(Exception):
    pass


@dataclass
class Opciones:
    juego: list = field(default_factory=list)       # archivos o carpetas del volcado
    prod_keys: str = ''
    title_keys: str = ''
    salida: str = ''
    destinos: set = field(default_factory=set)
    canciones: str = ''                             # carpeta de salida del conversor (contiene 0100EE4020D19003)
    conversor: str = ''                             # carpeta del conversor ultrastar2singIt
    servidor_app: str = ''                          # servidor de fábrica de CantaMic
    limitar_memoria: bool = True                    # pasos pesados con MemoryMax (systemd-run)
    hilos: int = max(1, min(6, (os.cpu_count() or 2) - 2))


class Constructor:
    """Arma los destinos elegidos. log(texto) recibe cada línea; estado(paso, i, total) el avance."""

    def __init__(self, op: Opciones, log=print, estado=None):
        self.op = op
        self.log = log
        self.estado = estado or (lambda *a: None)
        self.parar = threading.Event()
        self.proc = None
        self.hechos = []          # (destino, texto) para el resumen
        self.pendientes = []      # lo que el usuario tiene que hacer a mano
        self.out = Path(op.salida or lsconf.get('LS_OUT_DIR')).expanduser() / f'LetsSing_v{VERSION}'
        self.work = Path(lsconf.get('LS_PEANUTS_WORK')).expanduser()
        self._volcado = None

    # ---- utilidades

    def cmd(self, args, cwd=None, env=None, pesado=False):
        if self.parar.is_set():
            raise Cancelado()
        args = [str(a) for a in args]
        if pesado and self.op.limitar_memoria and shutil.which('systemd-run'):
            args = ['systemd-run', '--user', '--scope', '--quiet', '-p', 'MemoryMax=10G', '-p', 'MemorySwapMax=2G',
                    *args]
        e = dict(os.environ)
        e.update({k: str(v) for k, v in (env or {}).items()})
        self.log('$ ' + ' '.join(args))
        self.proc = subprocess.Popen(args, cwd=cwd, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, errors='replace', bufsize=1, start_new_session=True)
        for line in self.proc.stdout:
            self.log(line.rstrip('\n'))
            if self.parar.is_set():
                self._matar()
                raise Cancelado()
        rc = self.proc.wait()
        self.proc = None
        if self.parar.is_set():
            raise Cancelado()
        if rc != 0:
            raise FalloPaso(f'el comando terminó con error {rc}: {args[0]}')

    def _matar(self):
        p = self.proc
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, 15)
            except OSError:
                pass

    def cancelar(self):
        self.parar.set()
        self._matar()

    def carpeta(self, nombre):
        d = self.out / nombre
        d.mkdir(parents=True, exist_ok=True)
        return d

    @staticmethod
    def zip_dir(src: Path, dst: Path, raiz: str):
        """Comprime src como la carpeta raiz/ dentro de dst."""
        tmp = dst.with_suffix('.tmp')
        with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
            for p in sorted(src.rglob('*')):
                if p.is_file():
                    z.write(p, Path(raiz) / p.relative_to(src))
        tmp.replace(dst)

    @property
    def mod(self):
        return Path(lsconf.get('LS_MOD_DIR'))

    @property
    def volcado(self):
        if self._volcado is None:
            self._volcado = analizar_volcado(self.op.juego)
        return self._volcado

    # ---- pasos comunes

    def paso_mod(self):
        if _mod_listo('dist'):
            self.log(f'mod ya compilado en {self.mod / "dist"}')
            return
        self.log('compilando el mod (devkitPro)...')
        self.cmd(['bash', self.mod / 'build.sh'], cwd=self.mod)

    @staticmethod
    def peanuts():
        """La copia de peanuts con el importador: la de Android o, si solo se hizo Switch 2, la suya."""
        tp = ROOT / 'third_party'
        s2 = tp / 'peanuts-switch2-src'
        return s2 if s2.is_dir() and not (tp / 'peanuts-native').is_dir() else tp / 'peanuts-native'

    def importador(self):
        pn = self.peanuts()
        exe = pn / 'peanuts' / '.build' / 'nximport' / 'nximport_cli'
        if not exe.is_file():
            self.log('compilando el importador de peanuts (nximport_cli)...')
            b = exe.parent
            self.cmd(['cmake', '-S', pn / 'dm' / 'peanuts' / 'import', '-B', b, '-DCMAKE_BUILD_TYPE=Release'])
            self.cmd(['cmake', '--build', b, '--target', 'nximport_cli', '-j', self.op.hilos])
        return exe

    def nup(self):
        """El juego importado (.nup, sin comprimir) en LS_PEANUTS_WORK; se reutiliza si ya existe."""
        out = ruta_nup()
        if out.is_file():
            self.log(f'juego ya importado: {out}')
            return out
        v = self.volcado
        if not v.completo:
            raise FalloPaso('el volcado está incompleto: ' + '; '.join(v.avisos))
        if revisar_claves(self.op.prod_keys):
            raise FalloPaso('; '.join(revisar_claves(self.op.prod_keys)))
        self.work.mkdir(parents=True, exist_ok=True)
        exe = self.importador()
        self.log('importando tu volcado (base + actualización + DLC) a un .nup...')
        self.cmd([exe, '--keys', Path(self.op.prod_keys).expanduser(), 'nup', out, TITLE,
                  *[a.ruta for a in v.archivos]], pesado=True)
        return out

    def exefs(self):
        """El exefs de la actualización (main, subsdk0, sdk ...) sacado del .nup, para el mod de ganchos fijos."""
        d = self.work / 'exefs-v131072'
        if (d / 'main').is_file():
            return d
        nup = self.nup()
        exe = self.importador()
        d.mkdir(parents=True, exist_ok=True)
        for f in ('main', 'main.npdm', 'rtld', 'sdk', 'subsdk0'):
            self.cmd([exe, 'cat', nup, f'update/{UPDATE_VERSION}/exefs/{f}', d / f])
        return d

    def paso_mod_estatico(self):
        if _mod_listo('dist-static'):
            self.log(f'mod de ganchos fijos ya compilado en {self.mod / "dist-static"}')
            return
        if not self.peanuts().is_dir():
            self.cmd(['bash', ROOT / 'scripts' / 'preparar_dependencias.sh', 'android'])
        exefs = self.exefs()
        self.log('compilando el mod de ganchos fijos con el exefs de tu volcado...')
        self.cmd(['bash', self.mod / 'build.sh', '--static'], cwd=self.mod, env={'GAME_EXEFS': exefs})

    # ---- destinos

    def destino_switch(self):
        self.paso_mod()
        d = self.carpeta('1_Switch')
        dst = d / f'LetsSing2026_mod_v{VERSION}_Switch.zip'
        self.zip_dir(self.mod / 'dist' / 'atmosphere', dst, 'atmosphere')
        self.hechos.append(('switch', f'{dst.name}: descomprímelo en la raíz de la SD'))

    def destino_switch2(self):
        self.paso_mod_estatico()
        d = self.carpeta('2_Switch2_kaiHEN')
        s = self.mod / 'dist-static' / 'atmosphere'
        tmp = Path(lsconf.get('LS_TMP')) / 'kaihen'
        shutil.rmtree(tmp, ignore_errors=True)
        (tmp / 'contents' / TITLE / 'exefs').mkdir(parents=True)
        # kaiHEN no acepta un main.npdm propio: solo subsdk9 y el parche del ejecutable
        shutil.copy2(s / 'contents' / TITLE / 'exefs' / 'subsdk9', tmp / 'contents' / TITLE / 'exefs' / 'subsdk9')
        shutil.copytree(s / 'exefs_patches' / 'letssing_mod', tmp / 'exefs_patches' / 'letssing_mod')
        self.zip_dir(tmp, d / f'LetsSing2026_mod_v{VERSION}_Switch2_kaiHEN.zip', 'kaihen')
        self.zip_dir(s, d / f'LetsSing2026_mod_v{VERSION}_ganchos_fijos_Atmosphere.zip', 'atmosphere')
        shutil.rmtree(tmp, ignore_errors=True)
        self.hechos.append(('switch2', 'zip de kaiHEN y zip de ganchos fijos para Atmosphère'))

    @staticmethod
    def enlazar(src: Path, dst: Path):
        """Enlace duro si se puede (los archivos del juego pesan varios GB); si no, copia."""
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.unlink(missing_ok=True)
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)

    def destino_switch2_nro(self):
        self.cmd(['bash', ROOT / 'scripts' / 'preparar_dependencias.sh', 'switch2'])
        self.paso_mod_estatico()
        nup = self.nup()
        s = self.mod / 'dist-static' / 'atmosphere'
        pn = ROOT / 'third_party' / 'peanuts-switch2-src'
        py = ROOT / '.venv-peanuts' / 'bin' / 'python'
        pack = self.work / f'{TITLE}-work' / 'switch2-pack'
        self.log('preparando el paquete de Switch 2 con el mod (código y shaders; la primera vez puede tardar horas)...')
        self.cmd([py, pn / 'peanuts' / 'scripts' / 'peanuts_build.py', nup, '--',
                  '--out', pack, '--modules', 'main,subsdk0,sdk,subsdk9',
                  '--mod-exefs', f'subsdk9={s / "contents" / TITLE / "exefs" / "subsdk9"}',
                  '--mod-patches', f'main={s / "exefs_patches" / "letssing_mod"}'],
                 cwd=pn, env={'PATH': f'{ROOT / ".venv-peanuts" / "bin"}:{os.environ.get("PATH", "")}',
                              'PEANUTS_DOTNET_SDK': shutil.which('dotnet') or ''}, pesado=True)
        self.log('compilando el NRO (contenedor ounce-devkit)...')
        self.cmd(['sh', pn / 'switch2' / 'build.sh'], cwd=pn, env={'GAME': TITLE, 'JOBS': self.op.hilos, 'PYTHON': py},
                 pesado=True)
        d = self.carpeta('2_Switch2_NRO') / 'switch' / 'peanuts'
        for sub in ('game/aoc', 'game/aoc3_overlay', 'game/fonts', 'save', 'temp', 'root', 'sdmc'):
            (d / sub).mkdir(parents=True, exist_ok=True)
        shutil.copy2(pn / 'switch2' / 'peanuts.nro', d / 'LetsSing-Peanuts.nro')
        for f in ('env.txt', 'host_args.txt'):
            shutil.copy2(ROOT / 'profiles' / 'switch2-nro' / f, d / f)
        shutil.copy2(pn / 'dm' / 'third_party' / 'fonts' / 'NotoSans-Regular-subset.ttf', d / 'game' / 'fonts' / 'standard.ttf')
        shutil.rmtree(d / 'game' / 'pack', ignore_errors=True)      # solo enlaces o copias de esta carpeta de salida
        for f in sorted(pack.rglob('*')):
            rel = f.relative_to(pack)
            if f.is_file() and not any(p.startswith('.') for p in rel.parts):   # .mod-src: solo lo usa el empaquetador
                self.enlazar(f, d / 'game' / 'pack' / rel)
        self.enlazar(nup, d / 'game' / 'aoc' / '3.nup')             # el mismo archivo es el juego y su DLC 3
        self.hechos.append(('switch2_nro', 'copia la carpeta switch a la raíz de la SD y abre "Let\'s Sing (peanuts)"'))

    def destino_pc_linux(self):
        self.paso_mod()
        self.cmd(['bash', ROOT / 'scripts' / 'preparar_dependencias.sh', 'pc'])
        self.log('compilando Let\'s Sing PC (Lichii) en podman: la primera vez tarda (~1 h)...')
        self.cmd(['bash', ROOT / 'appimage' / 'build.sh'], env={'JOBS': self.op.hilos}, pesado=True)
        d = self.carpeta('3_PC_Linux')
        app = ROOT / 'appimage' / 'out' / 'LetsSing-PC-x86_64.AppImage'
        shutil.copy2(app, d / app.name)
        (d / app.name).chmod(0o755)
        self.hechos.append(('pc_linux', f'{app.name}: ábrelo; la primera vez, claves y firmware desde su menú'))

    def destino_pc_windows(self):
        self.paso_mod()
        win_zip = Path(lsconf.get('LS_WIN_ZIP')).expanduser()
        if not win_zip.is_file():
            self.cmd(['bash', ROOT / 'scripts' / 'preparar_dependencias.sh', 'pc'])
            self.cmd(['bash', ROOT / 'scripts' / 'kit_windows.sh'])
            kit = Path(lsconf.get('LS_OUT_DIR')).expanduser() / 'build' / 'kit-windows'
            self.pendientes.append(f'Windows: copia la carpeta {kit} a un Windows 10/11 (o compártela con una máquina '
                                   f'virtual) y abre go.bat. Cuando termine, vuelve a construir "PC Windows": el zip '
                                   f'queda en {kit / "out"}.')
            return
        d = self.carpeta('4_PC_Windows')
        dst = d / 'LetsSing-PC-Windows.zip'
        exefs = self.mod / 'dist' / 'atmosphere' / 'contents' / TITLE / 'exefs'
        base = f'LetsSing-PC/user/load/{TITLE}/letssing_mod/exefs/'
        nuevos = {base + f.name: f for f in [exefs / 'subsdk9', exefs / 'main.npdm',
                                             *sorted((ROOT / 'mods_pc' / 'max_mics' / 'exefs').glob('*.ips'))]}
        tmp = dst.with_suffix('.tmp')
        with zipfile.ZipFile(win_zip) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():                  # todo el paquete, menos el mod viejo
                if item.filename not in nuevos:
                    with zin.open(item) as fi, zout.open(item, 'w') as fo:
                        shutil.copyfileobj(fi, fo, 1 << 20)
            for name, f in nuevos.items():               # el mod de hoy
                zout.write(f, name)
        tmp.replace(dst)
        self.hechos.append(('pc_windows', 'LetsSing-PC-Windows.zip: descomprímelo y abre LetsSing.bat'))

    def destino_android(self):
        self.cmd(['bash', ROOT / 'scripts' / 'preparar_dependencias.sh', 'android'])
        self.paso_mod_estatico()
        nup = self.nup()
        s = self.mod / 'dist-static' / 'atmosphere'
        pack = self.work / f'{TITLE}-work' / 'android-pack'
        pn = ROOT / 'third_party' / 'peanuts-native'
        py = ROOT / '.venv-peanuts' / 'bin' / 'python'
        self.log('preparando el paquete de Android con el mod (código y shaders; la primera vez tarda horas)...')
        self.cmd([py, pn / 'peanuts' / 'scripts' / 'peanuts_build.py', nup, '--',
                  '--out', pack, '--modules', 'main,subsdk0,sdk,subsdk9',
                  '--mod-exefs', f'subsdk9={s / "contents" / TITLE / "exefs" / "subsdk9"}',
                  '--mod-patches', f'main={s / "exefs_patches" / "letssing_mod"}'],
                 cwd=pn, env={'PATH': f'{ROOT / ".venv-peanuts" / "bin"}:{os.environ.get("PATH", "")}',
                              'PEANUTS_DOTNET_SDK': shutil.which('dotnet') or ''}, pesado=True)
        java = _java_home()
        self.cmd(['bash', ROOT / 'scripts' / 'peanuts_apk.sh'],
                 env={'JAVA_HOME': java, 'ANDROID_HOME': _android_sdk()}, pesado=True)
        d = self.carpeta('5_Android')
        apk = pn / 'android' / 'app' / 'out' / 'nxnative-android-peanuts.apk'
        shutil.copy2(apk, d / 'LetsSing-Android-peanuts.apk')
        for kind in ('normal', 'gama-baja'):
            txt = (ROOT / 'profiles' / 'android-env' / f'env-{kind}.txt').read_text()
            txt += '# Canciones propias (parche del conversor): la carpeta romfs va aquí\n' \
                   'DM_AOC_OVERLAY=/storage/emulated/0/LetsSingSongs/dlc3\n'
            (d / f'env-{kind}.txt').write_text(txt)
        ini = d / 'sdmc' / 'letssing' / 'duo.ini'
        ini.parent.mkdir(parents=True, exist_ok=True)
        ini.write_text('platform=android\n')
        self.log(f'paquete del juego: {pack} (se copia al celular con "Enviar al celular")')
        self.hechos.append(('android', 'APK, ajustes y el paquete del juego (en tu carpeta de trabajo de peanuts)'))

    def destino_cantamic(self):
        env = {'JAVA_HOME': _java_home(), 'ANDROID_HOME': _android_sdk()}
        if self.op.servidor_app:
            env['LS_APP_SERVER'] = self.op.servidor_app
        self.cmd(['bash', ROOT / 'mic' / 'android' / 'build.sh'], env=env)
        ver = re.search(r'versionName="([^"]+)"', (ROOT / 'mic' / 'android' / 'AndroidManifest.xml').read_text())
        d = self.carpeta('6_CantaMic_celular')
        name = f'CantaMic-{ver.group(1) if ver else VERSION}.apk'
        shutil.copy2(ROOT / 'mic' / 'android' / 'out' / 'CantaMic.apk', d / name)
        self.hechos.append(('cantamic', f'{name}: instálalo en cada celular'))

    def destino_servidor(self):
        d = self.carpeta('7_Servidor_salas')
        for f in ('room/lsroom_server.py', 'room/deploy/lsroom.service', 'room/deploy/deploy.sh'):
            shutil.copy2(ROOT / f, d / Path(f).name)
        self.hechos.append(('servidor', 'lsroom_server.py y su servicio; deploy.sh <host> lo instala'))

    # ---- todo

    ORDEN = ('switch', 'switch2', 'switch2_nro', 'pc_linux', 'pc_windows', 'android', 'cantamic', 'servidor')

    def construir(self):
        """Arma los destinos elegidos en orden. Devuelve (hechos, pendientes, fallos)."""
        fallos = []
        elegidos = [d for d in self.ORDEN if d in self.op.destinos]
        self.out.mkdir(parents=True, exist_ok=True)
        for i, d in enumerate(elegidos):
            self.estado(DESTINOS[d][0], i, len(elegidos))
            self.log(f'\n===== {DESTINOS[d][0]} =====')
            try:
                getattr(self, 'destino_' + d)()
            except Cancelado:
                self.log('cancelado')
                fallos.append((d, 'cancelado'))
                break
            except (FalloPaso, OSError, subprocess.SubprocessError) as e:
                self.log(f'ERROR: {e}')
                fallos.append((d, str(e)))
        from instrucciones import escribir_leeme  # noqa: E402 (evita importarlo en el modo de terminal sin salida)
        escribir_leeme(self, fallos)
        self._sumas()
        self.estado('listo', len(elegidos), len(elegidos))
        return self.hechos, self.pendientes, fallos

    def _sumas(self):
        lines = []
        for p in sorted(self.out.rglob('*')):
            if p.is_file() and p.name != 'SHA256SUMS.txt':
                h = hashlib.sha256()
                with open(p, 'rb') as f:
                    for chunk in iter(lambda: f.read(1 << 20), b''):
                        h.update(chunk)
                lines.append(f'{h.hexdigest()}  {p.relative_to(self.out)}')
        (self.out / 'SHA256SUMS.txt').write_text('\n'.join(lines) + '\n')


# ------------------------------------------------------------------------------------------------ instalar

class Instalador(Constructor):
    """Acciones sobre los equipos del usuario: siempre explícitas (botones), nunca dentro de "Construir"."""

    def pc_linux(self, keys_dir=None):
        """Claves y canciones para el AppImage en este PC (carpeta de datos de Lichii). No sobrescribe claves."""
        data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share') / 'lichii'
        kd = Path(keys_dir) if keys_dir else data / 'keys'
        kd.mkdir(parents=True, exist_ok=True)
        for src in (self.op.prod_keys, self.op.title_keys):
            if not src:
                continue
            src = Path(src).expanduser()
            dst = kd / src.name
            if dst.exists() and dst.read_bytes() != src.read_bytes():
                self.log(f'{dst} ya existe y es distinto: no lo toco')
            elif not dst.exists():
                shutil.copy2(src, dst)
                dst.chmod(0o600)
                self.log(f'claves copiadas: {dst}')
        romfs = self._romfs()
        if romfs:
            link = data / 'load' / SONGS_DLC / 'canciones' / 'romfs'
            link.parent.mkdir(parents=True, exist_ok=True)
            if link.is_symlink() or not link.exists():
                if link.is_symlink():
                    link.unlink()
                link.symlink_to(romfs)
                self.log(f'canciones enlazadas: {link} -> {romfs}')
            else:
                self.log(f'{link} ya existe y no es un enlace: no lo toco')

    def _romfs(self):
        c = self.op.canciones or lsconf.given('LS_SONGS_DIR')
        if not c:
            return None
        r = Path(c).expanduser() / SONGS_DLC / 'romfs'
        return r if r.is_dir() else None

    def android(self, serial=None, perfil='normal'):
        """APK, ajustes, paquete del juego y canciones al celular por adb."""
        serial = serial or lsconf.get('LS_ANDROID_SERIAL')
        adb = ['adb', '-s', serial]
        d = self.out / '5_Android'
        self.cmd([*adb, 'install', '-r', d / 'LetsSing-Android-peanuts.apk'])
        files = f'/sdcard/Android/data/{ANDROID_PKG}/files'
        self.cmd([*adb, 'shell', 'mkdir', '-p', f'{files}/sdmc/letssing'])
        self.cmd([*adb, 'push', d / f'env-{perfil}.txt', f'{files}/env-{TITLE}.txt'])
        self.cmd([*adb, 'push', d / 'sdmc' / 'letssing' / 'duo.ini', f'{files}/sdmc/letssing/duo.ini'])
        juego = "/sdcard/Peanut Roms/Let's Sing 2026"
        nup = self.work / f"Let's Sing 2026 [{TITLE}][v{UPDATE_VERSION}].nup"
        self.cmd([*adb, 'shell', 'mkdir', '-p', f'"{juego}/{TITLE}-work"'])
        self.cmd([*adb, 'push', '--sync', nup, f'{juego}/{nup.name}'])
        self.cmd([*adb, 'push', '--sync', self.work / f'{TITLE}-work' / 'android-pack', f'{juego}/{TITLE}-work/'])
        romfs = self._romfs()
        if romfs:
            self.cmd([*adb, 'shell', 'mkdir', '-p', '/sdcard/LetsSingSongs/dlc3'])
            self.cmd([*adb, 'push', '--sync', f'{romfs}/.', '/sdcard/LetsSingSongs/dlc3/'])
        self.log('listo: abre "LetsSing test", elige el driver Turnip y permite el micrófono')

    def canciones_switch(self, ip=None):
        """Sube el parche de canciones a la SD por FTP (ftpd abierto) con la herramienta del conversor."""
        conv = self.op.conversor or lsconf.given('LS_CONVERTER_DIR')
        tool = Path(conv).expanduser() / 'tools' / 'pasar_a_switch.sh' if conv else None
        if not tool or not tool.is_file():
            raise FalloPaso(f'falta el conversor (LS_CONVERTER_DIR): {CONVERTER_URL}')
        ip = ip or lsconf.get('LS_SWITCH_IP')
        self.cmd(['bash', tool, f'{ip}:5000'], cwd=tool.parent.parent)
