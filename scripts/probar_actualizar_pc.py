#!/usr/bin/env python3
"""Prueba los actualizadores de PC (appimage/actualizar.sh y windows/payload/actualizar.ps1) contra un GitHub de mentira en este PC.
El de Windows se prueba si hay pwsh; aquí no se comprueban sus ventanas, solo la búsqueda, la descarga y el cambio de archivos."""
import hashlib, http.server, io, json, os, pathlib, shutil, subprocess, sys, tempfile, threading, zipfile
from concurrent.futures import ThreadPoolExecutor
R = pathlib.Path(__file__).resolve().parent.parent
APP, ZIP = 'LetsSing-PC-x86_64.AppImage', 'LetsSing-PC-Windows.zip'
MOD = 'user/load/0100EE4020D18000/letssing_mod/exefs/subsdk9'
b = io.BytesIO()
with zipfile.ZipFile(b, 'w') as z:
    for n, t in {'lichii.exe': 'nuevo', 'LetsSing.bat': 'nuevo', 'update.txt': 'repo=a/b\r\nversion=11.2.0\r\n', MOD: 'nuevo'}.items():
        z.writestr('LetsSing-PC/' + n, t)
FILES = {APP: b'#!/bin/sh\necho nuevo\n', ZIP: b.getvalue()}

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):   # /<caso>/repos/a/b/releases/latest  o  /<caso>/f/<archivo>
        caso, name = self.path.split('/')[1], self.path.split('/')[-1]
        if name == 'latest':
            tag = {'misma': 'v11.1.0', 'vieja': 'v11.0.0', 'rara': 'nightly'}.get(caso, 'v11.10.0')
            url = f'http://127.0.0.1:{S.server_port}/{caso}/f/'
            body = json.dumps({'tag_name': tag, 'name': APP, 'assets': [{'name': n, 'uploader': {'login': 'x'}, 'size': len(d),
                'digest': 'sha256:' + hashlib.sha256(d).hexdigest(), 'browser_download_url': url + n} for n, d in FILES.items()]}, indent=2).encode()
        else:
            body = FILES[name][:-3] if caso == 'cortada' else FILES[name]
        self.send_response(200); self.send_header('Content-Type', 'application/json' if name == 'latest' else 'application/octet-stream')
        self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

S = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=S.serve_forever, daemon=True).start()

def caso(win, name):
    d = pathlib.Path(tempfile.mkdtemp(prefix='ls_act_'))
    try:
        port = 9 if name == 'sin_red' else S.server_port
        env = dict(os.environ, LETSSING_UPDATE_API=f'http://127.0.0.1:{port}/{name}', LETSSING_UPDATE_YES='1', XDG_CACHE_HOME=str(d / 'cache'))
        if name == 'apagada': env['LETSSING_UPDATE'] = '0'
        (d / 'update.txt').write_text('repo=a/b\nversion=11.1.0\n')
        if win:
            shutil.copy(R / 'windows/payload/actualizar.ps1', d)
            for n in ('lichii.exe', 'LetsSing.bat', MOD, 'user/keys/prod.keys', 'user/nand/partida'):
                (d / n).parent.mkdir(parents=True, exist_ok=True); (d / n).write_text('viejo')
            cmd, main = ['pwsh', '-NoProfile', '-File', str(d / 'actualizar.ps1')], d / 'lichii.exe'
        else:
            main = d / 'mi juego.AppImage'; main.write_text('viejo'); main.chmod(0o755)
            cmd = [str(R / 'appimage/actualizar.sh'), str(d / 'update.txt'), str(main)]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=50)
        nueva = name == 'nueva'
        ok = r.returncode == (10 if nueva else 1 if name == 'cortada' else 0) and ('nuevo' in main.read_text()) == nueva
        ok = ok and not (d / '_nueva').exists() and not list(d.glob('*.new'))
        if win:
            ok = ok and all((d / n).read_text() == 'viejo' for n in ('user/keys/prod.keys', 'user/nand/partida'))
            ok = ok and ((d / MOD).read_text() == 'nuevo') == nueva and ('11.2.0' in (d / 'update.txt').read_text()) == nueva
        elif nueva: ok = ok and os.access(main, os.X_OK)
        return ok, f'{"windows" if win else "linux"} {name}', '' if ok else f'salida {r.returncode}: {r.stdout}{r.stderr}'
    finally: shutil.rmtree(d)

names = ['nueva', 'misma', 'vieja', 'rara', 'cortada', 'sin_red', 'apagada']
jobs = [(w, n) for w in ([False, True] if shutil.which('pwsh') else [False]) for n in names]
with ThreadPoolExecutor(4) as ex: res = list(ex.map(lambda j: caso(*j), jobs))
for ok, n, e in res: print('OK   ' if ok else 'FALLA', n, e)
sys.exit(not all(r[0] for r in res))
