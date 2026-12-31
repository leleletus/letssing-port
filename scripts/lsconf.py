#!/usr/bin/env python3
"""Configuración local de letssing-port: config.env (fuera de git), variables de entorno y descubrimiento en la red.

Orden de prioridad: variable de entorno > config.env > descubrimiento en la red de casa > valor por defecto.
Ningún script del repositorio lleva direcciones ni rutas personales: todas salen de aquí.

  lsconf.py descubrir [--guardar]   busca la Switch, el celular y los juegos con el mod; --guardar lo escribe en config.env
  lsconf.py get CLAVE               imprime un valor (descubre si hace falta); sale con error si no se encuentra
  lsconf.py shell [CLAVE...]        líneas "export" para bash con todas las rutas y las claves de red pedidas
                                    (la usa scripts/lsenv.sh)
  lsconf.py ver                     muestra la configuración completa y de dónde sale cada valor

Desde Python:  import lsconf; lsconf.get('LS_SWITCH_IP')
"""
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get('LS_CONFIG') or ROOT / 'config.env')   # LS_CONFIG: otro archivo de configuración
EXAMPLE = ROOT / 'config.env.example'
LINK_PORT = 47810          # UDP del mod (LSLINK1)
BOTBASE_PORT = 6000        # TCP de sys-botbase en la Switch
CACHE_TTL = 600            # segundos que vale lo descubierto
NETWORK = ('LS_SWITCH_IP', 'LS_ANDROID_SERIAL', 'LS_PHONE_IP', 'LS_ROOM_LAN', 'LS_ROOM_PUBLIC')


def _read_config():
    values = {}
    if CONFIG.is_file():
        for line in CONFIG.read_text(encoding='utf-8').splitlines():
            m = re.match(r'\s*([A-Z][A-Z0-9_]*)=(.*)$', line)
            if not m:
                continue
            v = m.group(2).strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                v = v[1:-1]
            elif ' #' in v:
                v = v.split(' #', 1)[0].rstrip()
            if v:
                values[m.group(1)] = os.path.expandvars(os.path.expanduser(v))
    return values


_FILE = _read_config()


def _given(key):
    """Valor escrito por el usuario (entorno o config.env), o None."""
    v = os.environ.get(key)
    if v:
        return v
    return _FILE.get(key)


def given(key):
    """Valor que escribió el usuario (entorno o config.env), sin descubrir nada; '' si no hay."""
    return _given(key) or ''


def _cache_dir():
    return Path(_given('LS_TMP') or Path(os.environ.get('XDG_RUNTIME_DIR') or tempfile.gettempdir()) / 'letssing-port')


def defaults():
    """Valores por defecto de las rutas (dependen unos de otros)."""
    cache = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'letssing-port'
    d = {'LS_ROOT': str(ROOT), 'LS_ROOM_PORT': '47900', 'LS_TMP': str(_cache_dir())}
    d['LS_GAME_DIR'] = _given('LS_GAME_DIR') or str(ROOT / 'juego')
    d['LS_MOD_DIR'] = str(ROOT / 'mods' / 'skip_intro')
    d['LS_PEANUTS_WORK'] = str(Path(d['LS_GAME_DIR']) / 'peanuts-work')
    d['LS_OUT_DIR'] = _given('LS_OUT_DIR') or str(ROOT / 'salida')
    d['LS_WIN_ZIP'] = str(Path(d['LS_OUT_DIR']) / 'build' / 'kit-windows' / 'out' / 'LetsSing-PC-Windows.zip')
    d['LS_WIN_PKG'] = str(cache / 'LetsSing-PC')
    d['LS_WINEPREFIX'] = str(cache / 'wineprefix')
    for k in ('LS_DEPLOY_HOST', 'LS_APP_SERVER', 'LS_APP_UPDATE_REPO', 'LS_SWITCH_FTPD_CMD', 'LS_CONVERTER_DIR', 'LS_SONGS_DIR'):
        d[k] = ''
    return d


# ---------------------------------------------------------------- descubrimiento

def local_ip():
    """IP de este PC en la red de casa (la interfaz que sale a internet; no envía nada)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


def find_games(timeout=1.5):
    """Juegos con el mod en la red (Switch, Android o PC): {ip: {platform, name, room, ...}}."""
    me = local_ip()
    targets = {'255.255.255.255', '127.0.0.1'}
    if me != '127.0.0.1':
        targets.add(me.rsplit('.', 1)[0] + '.255')
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(0.2)
    found = {}
    try:
        for t in targets:
            try:
                s.sendto(b'LSLINK1 FIND\n', (t, LINK_PORT))
            except OSError:
                pass
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            text = data.decode(errors='replace')
            if not text.startswith('LSLINK1 HERE'):
                continue
            info = dict(l.split('=', 1) for l in text.splitlines()[1:] if '=' in l)
            if ip == me:
                ip = '127.0.0.1'
            found[ip] = info
    finally:
        s.close()
    return found


def _is_botbase(ip):
    try:
        with socket.create_connection((ip, BOTBASE_PORT), timeout=0.5) as c:
            c.settimeout(1.5)
            c.sendall(b'getVersion\r\n')
            return bool(re.match(rb'\s*\d+\.\d+', c.recv(64)))
    except OSError:
        return False


def find_botbase():
    """IP de una Switch con sys-botbase en la subred /24 de este PC (sirve aunque el juego esté cerrado)."""
    me = local_ip()
    if me == '127.0.0.1':
        return None
    net = me.rsplit('.', 1)[0]
    ips = [f'{net}.{i}' for i in range(1, 255) if f'{net}.{i}' != me]
    with ThreadPoolExecutor(64) as ex:
        for ip, ok in zip(ips, ex.map(_is_botbase, ips)):
            if ok:
                return ip
    return None


def find_adb():
    """Serie del primer dispositivo adb listo; si no hay, intenta conectar con el que anuncia la depuración inalámbrica."""
    def devices():
        try:
            out = subprocess.run(['adb', 'devices'], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return []
        return [l.split()[0] for l in out.splitlines()[1:] if l.strip().endswith('\tdevice')]
    found = devices()
    if found:
        return found[0]
    try:
        out = subprocess.run(['adb', 'mdns', 'services'], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for m in re.finditer(r'_adb-tls-connect\._tcp\.?\s+(\d+\.\d+\.\d+\.\d+:\d+)', out):
        subprocess.run(['adb', 'connect', m.group(1)], capture_output=True, timeout=10)
        found = devices()
        if found:
            return found[0]
    return None


def _cache_file():
    return _cache_dir() / 'descubierto.json'


def _load_cache():
    try:
        c = json.loads(_cache_file().read_text())
        if time.time() - c.get('_t', 0) < CACHE_TTL:
            return c
    except (OSError, ValueError):
        pass
    return {}


def _save_cache(c):
    try:
        _cache_file().parent.mkdir(parents=True, exist_ok=True)
        c['_t'] = time.time()
        _cache_file().write_text(json.dumps(c))
    except OSError:
        pass


def discover(keys=NETWORK, fresh=False):
    """Descubre las claves de red pedidas que el usuario no escribió. Devuelve {clave: valor} (solo las encontradas)."""
    cache = {} if fresh else _load_cache()
    out, games = {}, None
    for key in keys:
        if key in cache:
            out[key] = cache[key]
            continue
        v = None
        if key in ('LS_SWITCH_IP', 'LS_PHONE_IP'):
            if games is None:
                games = find_games()
            want = 'switch' if key == 'LS_SWITCH_IP' else 'android'
            v = next((ip for ip, i in games.items() if i.get('platform') == want and ip != '127.0.0.1'), None)
            if v is None and key == 'LS_SWITCH_IP':
                v = find_botbase()
            if v is None and key == 'LS_PHONE_IP':
                serial = get('LS_ANDROID_SERIAL', required=False)
                if serial and re.match(r'\d+\.\d+\.\d+\.\d+:\d+$', serial):
                    v = serial.split(':')[0]
        elif key == 'LS_ANDROID_SERIAL':
            v = find_adb()
        elif key == 'LS_ROOM_LAN':
            v = local_ip()
        elif key == 'LS_ROOM_PUBLIC':
            v = get('LS_ROOM_LAN', required=False)
        if v:
            out[key] = cache[key] = v
    _save_cache(cache)
    return out


# ---------------------------------------------------------------- consulta

HINTS = {
    'LS_SWITCH_IP': 'enciende la Switch en la misma Wi-Fi (con el juego abierto o sys-botbase activo)',
    'LS_ANDROID_SERIAL': 'conecta el celular por USB o activa la depuración inalámbrica (adb pair / adb connect)',
    'LS_PHONE_IP': 'abre Let\'s Sing en el celular, o define LS_ANDROID_SERIAL como ip:puerto',
}


def get(key, required=True):
    v = _given(key)
    if v:
        return v
    if key in NETWORK:
        v = discover((key,)).get(key)
    else:
        v = defaults().get(key)
    if v is None and required:
        hint = HINTS.get(key, 'escríbelo en config.env')
        sys.exit(f'lsconf: no encontré {key}: {hint}, o escríbelo en {CONFIG}')
    return v


def _shell(keys):
    vals = dict(defaults())
    vals.update({k: v for k, v in _FILE.items()})
    vals.update({k: os.environ[k] for k in vals if os.environ.get(k)})
    for k in keys:
        vals[k] = get(k)
    for k, v in vals.items():
        if k in NETWORK and k not in keys and not _given(k):
            continue
        print(f'export {k}={shlex.quote(str(v))}')


def _save(found):
    text = CONFIG.read_text(encoding='utf-8') if CONFIG.is_file() else EXAMPLE.read_text(encoding='utf-8')
    for k, v in found.items():
        if re.search(rf'^{k}=.*$', text, flags=re.M):
            text = re.sub(rf'^{k}=$', f'{k}={v}', text, flags=re.M)
        else:
            text += f'\n{k}={v}\n'
    CONFIG.write_text(text, encoding='utf-8')
    print(f'guardado en {CONFIG}')


def main(argv):
    if not argv or argv[0] in ('-h', '--help', 'ayuda'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == 'get' and rest:
        print(get(rest[0]))
    elif cmd == 'shell':
        _shell(rest)
    elif cmd == 'descubrir':
        print('Buscando en la red de casa...')
        games = find_games()
        for ip, i in sorted(games.items()):
            print(f'  juego con el mod: {ip:15}  {i.get("platform", "?"):8} nombre={i.get("name", "")} '
                  f'sala={i.get("room", "") or "-"}')
        if not games:
            print('  ningún juego con el mod abierto contestó (LSLINK1, UDP 47810)')
        found = discover(fresh=True)
        for k in NETWORK:
            src = 'config.env/entorno' if _given(k) else ('descubierto' if k in found else 'no encontrado')
            print(f'  {k:18} {_given(k) or found.get(k, "-"):22} ({src})')
        if '--guardar' in rest:
            _save({k: v for k, v in found.items() if not _given(k)})
    elif cmd == 'ver':
        d = defaults()
        for k in sorted(set(d) | set(_FILE) | set(NETWORK)):
            if os.environ.get(k):
                print(f'{k:18} {os.environ[k]}   (entorno)')
            elif k in _FILE:
                print(f'{k:18} {_FILE[k]}   (config.env)')
            elif k in NETWORK:
                print(f'{k:18} -   (se descubre al usarlo)')
            else:
                print(f'{k:18} {d[k]}   (por defecto)')
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
