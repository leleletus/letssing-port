#!/usr/bin/env python3
"""Servidor de salas de Let's Sing: cada persona canta con su propia copia del juego, la misma canción a la vez.

Cómo se usa
  - Alguien crea una sala desde la app del celular (o desde el juego) y recibe un código de 4 letras, por ejemplo K7P2.
  - Los amigos se unen con ese código desde su app. La app de cada uno le pasa el código a su juego por la red de la casa
    (Switch con el mod, PC o Android), así que nadie escribe nada en la consola.
  - Quien creó la sala es el anfitrión: la canción que abre su juego es la canción de la sala. Los demás entran a la
    misma canción; si alguien abre otra, canta solo.
  - Cada juego queda "listo" en la selección de jugadores. El anfitrión da la salida desde la app o con ZL+ZR (o la sala
    sale sola cuando todos están listos): el servidor fija un instante común 3 s en el futuro y cada juego empieza en ese
    instante según su reloj corregido (ping/pong).
  - Durante la canción cada juego manda sus puntuaciones cada segundo; las apps y los otros juegos las reciben.
  - Si se cae la conexión, el juego y la app vuelven a entrar solos con el mismo código. Una sala vacía se guarda
    10 minutos.

Protocolo: TCP, un objeto JSON por línea (UTF-8), puerto 47900.
  cliente -> servidor
    {"t":"hello","v":2,"kind":"game|phone","name":"Ana","code":"K7P2","link":"<ficha>"}
        code: entra a esa sala (opcional; si ya no existe, la vuelve a crear con ese código). link: ficha que comparten
        un celular y su juego (la app la genera y se la pasa al juego por la red local); con ella el servidor sabe qué
        celular controla qué juego.
        v1: {"t":"hello","name":..,"group":"FAMILIA"} entra (o crea) la sala de código FAMILIA.
    {"t":"create"}                             crea una sala nueva y entra (sale de la anterior)
    {"t":"join","code":"K7P2"}                 entra a una sala que existe
    {"t":"leave_room"}
    {"t":"ping","c":<ms del cliente>}
    solo juegos:
    {"t":"enter","song":"<id>","title":"<artista - título>"}   está en la selección de jugadores de una canción
    {"t":"leave"}                                              salió de esa canción
    {"t":"ready","players":2}                                  el juego va a empezar: retenido hasta "go"
    {"t":"score","time":42.3,"p":[{"i":0,"s":12345,"pct":45.1}]}
    {"t":"ev","k":"<clave>","a":..,"b":..,"s":".."}   evento libre para los otros juegos de la sala (se reparte tal cual)
    {"t":"end","p":[...]}
    {"t":"tone","v":"<t>,<hz>,<e>,<q>;..."}                     la voz de su primer jugador, ~10 veces por segundo
                                                               (tiempo del análisis en ms, Hz x10, energía y calidad x1000)
    anfitrión (su juego o su celular):
    {"t":"start"}                                              dar la salida ya
  servidor -> cliente
    {"t":"welcome","id":"<id>","v":2}
    {"t":"joined","code":"K7P2","host":true|false}
    {"t":"left"}
    {"t":"pong","c":<eco>,"s":<ms del servidor>}
    {"t":"room", ...}                          estado completo de la sala (ver Room.info)
    {"t":"song","ok":true|false,"song":..}     si la canción en la que está el juego es la de la sala
    {"t":"go","at":<ms del servidor>}          empezar en ese instante
    {"t":"scores","from":"<id>","name":..,"time":..,"p":[...],"final":bool}
    {"t":"tone","from":"<id>","v":".."}        la voz de otro juego (solo a los juegos)
    {"t":"error","msg":".."}

Uso: lsroom_server.py [--port 47900] [--auto-start-all-ready] [--verbose]
"""
import argparse
import asyncio
import ipaddress
import itertools
import json
import secrets
import time

VERSION = 2
START_DELAY_MS = 3000
MAX_GAMES = 8               # juegos por sala (cada uno con hasta 4 jugadores)
MAX_PHONES = 16
MAX_CLIENTS = 400
MAX_ROOMS = 200
MAX_PER_IP = 40             # conexiones de una misma dirección de internet (las de la red local no cuentan)
MAX_TRIES = 30              # códigos equivocados y salas nuevas por minuto y dirección: nadie adivina salas ajenas ni llena el servidor
MAX_PENDING = 256 * 1024    # bytes sin recoger: quien no lee sus mensajes se desconecta (no llena la memoria)
EMPTY_ROOM_KEEP_S = 600
IDLE_TIMEOUT_S = 45         # sin ningún mensaje (los clientes mandan ping cada 2 s)
MAX_LINE = 8192
RATE_PER_S = 40             # mensajes por segundo; los que pasan de ahí se descartan
CODE_CHARS = 'ACDEFGHJKLMNPQRTUVWXY3479'   # sin caracteres que se confunden (0/O, 1/I, 5/S, 8/B...)


def now_ms():
    return int(time.time() * 1000)


def clean(text, n):
    return ''.join(ch for ch in str(text) if ch.isprintable())[:n].strip()


class Client:
    ids = itertools.count(1)

    def __init__(self, writer, ip=''):
        self.ip = ip
        self.id = f'c{next(Client.ids)}'
        self.writer = writer
        self.kind = 'game'
        self.name = '?'
        self.link = ''
        self.room = None
        self.v = 1
        # solo juegos
        self.song = None            # canción en la que está (selección de jugadores o cantando)
        self.in_song = False        # esa canción es la de la sala
        self.ready = False
        self.players = 1
        self.last_scores = []
        self.final = None
        self.closed = False

    def send(self, msg):
        if self.closed:
            return
        try:
            self.writer.write((json.dumps(msg, ensure_ascii=False, separators=(',', ':')) + '\n').encode())
            if self.writer.transport.get_write_buffer_size() > MAX_PENDING:
                self.closed = True
                self.writer.transport.abort()
        except (ConnectionError, RuntimeError):
            self.closed = True

    def reset_song(self):
        self.song, self.in_song, self.ready, self.final, self.last_scores = None, False, False, None, []


class Room:
    def __init__(self, code):
        self.code = code
        self.members = []           # juegos y celulares, en orden de llegada
        self.host = None            # quien la creó (juego o celular)
        self.song = None
        self.title = ''
        self.state = 'lobby'        # lobby | waiting | starting | playing | done
        self.go_at = None
        self.empty_since = None

    def games(self):
        return [c for c in self.members if c.kind == 'game']

    def phones(self):
        return [c for c in self.members if c.kind == 'phone']

    def host_game(self):
        """El juego que elige la canción: el anfitrión si es un juego, o el juego vinculado al celular anfitrión."""
        h = self.host
        if h is None:
            return None
        if h.kind == 'game':
            return h
        return next((g for g in self.games() if h.link and g.link == h.link), None)

    def can_control(self, c):
        h = self.host
        return h is not None and (c is h or bool(c.link and c.link == h.link))

    def info(self):
        hg = self.host_game()
        return {'t': 'room', 'code': self.code, 'song': self.song, 'title': self.title, 'state': self.state,
                'go_at': self.go_at, 'host': hg.id if hg else (self.host.id if self.host else None),
                'host_link': self.host.link if self.host else '',
                'games': [{'id': c.id, 'name': c.name, 'link': c.link, 'song': c.song, 'in_song': c.in_song,
                           'ready': c.ready, 'players': c.players, 'scores': c.last_scores, 'final': c.final}
                          for c in self.games()],
                'phones': [{'id': c.id, 'name': c.name, 'link': c.link} for c in self.phones()],
                # compatibilidad con el mod v7: "members" = juegos en la canción de la sala
                'members': [{'id': c.id, 'name': c.name, 'ready': c.ready, 'players': c.players,
                             'scores': c.last_scores, 'final': c.final} for c in self.games() if c.in_song]}

    def broadcast(self, msg, skip=None):
        for c in self.members:
            if c is not skip:
                c.send(msg)


class Server:
    def __init__(self, auto_start, verbose=False):
        self.rooms = {}             # código -> Room
        self.clients = set()
        self.auto_start = auto_start
        self.verbose = verbose
        self.per_ip = {}            # dirección de internet -> conexiones abiertas
        self.tries = {}             # dirección -> [minuto, códigos equivocados + salas nuevas]

    def log(self, text):
        print(time.strftime('%H:%M:%S ') + text, flush=True)

    # --- límites por dirección ---

    @staticmethod
    def public_ip(peer):
        """La dirección de internet del cliente, o '' si es de la red local (sin límites)."""
        try:
            ip = ipaddress.ip_address(peer[0])
        except (TypeError, ValueError, IndexError):
            return ''
        return '' if ip.is_private or ip.is_loopback else str(ip)

    def too_many_tries(self, c, count=False):
        if not c.ip:
            return False
        minute = int(time.monotonic() // 60)
        if len(self.tries) > 1000:
            self.tries = {k: v for k, v in self.tries.items() if v[0] == minute}
        entry = self.tries.get(c.ip)
        if entry is None or entry[0] != minute:
            entry = [minute, 0]
        if count:
            entry[1] += 1
            self.tries[c.ip] = entry
        return entry[1] >= MAX_TRIES

    # --- salas ---

    def new_code(self):
        for _ in range(1000):
            code = ''.join(secrets.choice(CODE_CHARS) for _ in range(4))
            if code not in self.rooms:
                return code
        raise RuntimeError('sin códigos libres')

    def gc_rooms(self):
        t = time.monotonic()
        for code in [k for k, r in self.rooms.items()
                     if not r.members and r.empty_since and t - r.empty_since > EMPTY_ROOM_KEEP_S]:
            del self.rooms[code]

    def room_for(self, c, code, create_if_missing):
        code = clean(code, 24).upper()
        if not code:
            c.send({'t': 'error', 'msg': 'falta el código de la sala'})
            return None
        if self.too_many_tries(c):
            c.send({'t': 'error', 'msg': 'demasiados intentos, espera un minuto'})
            return None
        r = self.rooms.get(code)
        if r is None:
            if not create_if_missing:
                self.too_many_tries(c, count=True)
                c.send({'t': 'error', 'code': 'no_room', 'msg': f'no existe la sala {code}'})
                return None
            self.gc_rooms()
            if len(self.rooms) >= MAX_ROOMS:
                c.send({'t': 'error', 'msg': 'el servidor está lleno, prueba más tarde'})
                return None
            self.too_many_tries(c, count=True)
            r = self.rooms[code] = Room(code)
            self.log(f'sala {code} abierta por {c.name} ({c.kind})')
        return r

    def join(self, c, r):
        if c.room is not r:
            if (c.kind == 'game' and len(r.games()) >= MAX_GAMES) or \
               (c.kind == 'phone' and len(r.phones()) >= MAX_PHONES):
                c.send({'t': 'error', 'msg': 'la sala está llena'})
                return
            self.leave_room(c)
            r.members.append(c)
            r.empty_since = None
            c.room = r
        if r.host is None:
            r.host = c
        c.send({'t': 'joined', 'code': r.code, 'host': r.can_control(c)})
        r.broadcast(r.info())

    def create(self, c):
        if self.too_many_tries(c):
            c.send({'t': 'error', 'msg': 'demasiados intentos, espera un minuto'})
            return
        self.too_many_tries(c, count=True)
        self.gc_rooms()
        if len(self.rooms) >= MAX_ROOMS:
            c.send({'t': 'error', 'msg': 'el servidor está lleno, prueba más tarde'})
            return
        self.leave_room(c)
        code = self.new_code()
        r = self.rooms[code] = Room(code)
        r.host = c
        self.log(f'sala {code} creada por {c.name} ({c.kind})')
        self.join(c, r)

    def leave_room(self, c):
        r = c.room
        if not r:
            return
        was_in_song = c.in_song
        r.members.remove(c)
        c.room = None
        c.reset_song()
        if r.host is c:
            # el anfitrión pasa a su pareja vinculada, o al primer juego que queda, o a quien quede
            partner = next((m for m in r.members if c.link and m.link == c.link), None)
            r.host = partner or (r.games()[0] if r.games() else (r.members[0] if r.members else None))
        if not r.members:
            r.empty_since = time.monotonic()
            r.song, r.title, r.state, r.go_at, r.host = None, '', 'lobby', None, None
            return
        if was_in_song and r.state == 'waiting' and not any(g.in_song for g in r.games()):
            self.clear_song(r)
        r.broadcast(r.info())
        self.maybe_start(r)

    def clear_song(self, r):
        r.song, r.title, r.state, r.go_at = None, '', 'lobby', None
        for g in r.games():
            if g.in_song:
                g.in_song = g.ready = False
                g.send({'t': 'song', 'ok': False, 'song': g.song})

    # --- canción ---

    def enter_song(self, c, song, title):
        r = c.room
        c.reset_song()
        c.song = song
        if r is None:
            c.send({'t': 'song', 'ok': False, 'song': song})
            return
        hg = r.host_game()
        if r.state not in ('starting', 'playing'):
            free = r.state in ('lobby', 'done')
            new_song = free or (hg is c and r.song != song)
            if new_song and (hg is c or hg is None or free):
                # la canción que abre el anfitrión pasa a ser la de la sala; con la sala libre,
                # también la del primer invitado que entra (así no canta solo si llega antes)
                for g in r.games():
                    if g is not c and g.in_song:
                        g.in_song = g.ready = False
                        g.final, g.last_scores = None, []
                        g.send({'t': 'song', 'ok': False, 'song': g.song})
                r.song, r.title, r.state, r.go_at = song, clean(title, 120), 'waiting', None
                for g in r.games():     # quien ya esperaba en esa canción entra
                    if g is not c and g.song == song:
                        g.in_song = True
                        g.send({'t': 'song', 'ok': True, 'song': song})
            if r.state == 'waiting' and r.song == song:
                c.in_song = True
        c.send({'t': 'song', 'ok': c.in_song, 'song': song, 'room_song': r.song, 'title': r.title})
        r.broadcast(r.info())

    def maybe_start(self, r, forced=False):
        if r.state != 'waiting':
            return
        singers = [g for g in r.games() if g.in_song]
        ready = [g for g in singers if g.ready]
        if not ready:
            return
        if forced:
            for g in singers:
                if not g.ready:     # quien no llegó a la selección de jugadores se queda fuera de esta canción
                    g.in_song = False
                    g.send({'t': 'song', 'ok': False, 'song': g.song})
        elif not (self.auto_start and len(ready) == len(singers) and len(singers) > 1):
            return
        r.state, r.go_at = 'starting', now_ms() + START_DELAY_MS
        self.log(f'sala {r.code}: salida de "{r.title}" con {len(ready)} juego(s)')
        r.broadcast({'t': 'go', 'at': r.go_at})
        r.broadcast(r.info())
        asyncio.get_running_loop().call_later(START_DELAY_MS / 1000, self.mark_playing, r, r.go_at)

    def mark_playing(self, r, go_at):
        if r.state == 'starting' and r.go_at == go_at:
            r.state = 'playing'
            r.broadcast(r.info())

    # --- mensajes ---

    def handle(self, c, m):
        t = m.get('t')
        if self.verbose and t != 'ping':
            self.log(f'{c.id} ({c.name}): {json.dumps(m, ensure_ascii=False)}')
        if t == 'ping':
            c.send({'t': 'pong', 'c': m.get('c'), 's': now_ms()})
        elif t == 'hello':
            v = m.get('v', 1)
            c.v = v if isinstance(v, int) else 1
            c.kind = 'phone' if m.get('kind') == 'phone' else 'game'
            c.name = clean(m.get('name', '?'), 24) or '?'
            c.link = clean(m.get('link', ''), 32)
            c.send({'t': 'welcome', 'id': c.id, 'v': VERSION})
            code = m.get('code') or m.get('group')
            if code:
                # quien vuelve tras un corte recupera su sala aunque se haya vaciado y borrado
                r = self.room_for(c, code, create_if_missing=True)
                if r:
                    self.join(c, r)
        elif t == 'create':
            self.create(c)
        elif t == 'join':
            r = self.room_for(c, m.get('code', ''), create_if_missing=False)
            if r:
                self.join(c, r)
        elif t == 'leave_room':
            self.leave_room(c)
            c.send({'t': 'left'})
        elif t == 'start':
            r = c.room
            if not r:
                c.send({'t': 'error', 'msg': 'no estás en una sala'})
            elif not r.can_control(c):
                c.send({'t': 'error', 'msg': 'solo quien creó la sala puede dar la salida'})
            elif r.state != 'waiting':
                c.send({'t': 'error', 'msg': 'no hay ninguna canción esperando'})
            elif not any(g.ready for g in r.games() if g.in_song):
                c.send({'t': 'error', 'msg': 'nadie llegó todavía a la selección de jugadores'})
            else:
                self.maybe_start(r, forced=True)
        elif c.kind != 'game':
            return
        elif t == 'enter':
            self.enter_song(c, clean(m.get('song', ''), 64), m.get('title', ''))
        elif t == 'leave':
            r = c.room
            was_in = c.in_song
            c.reset_song()
            if r:
                if was_in and r.state == 'waiting' and (r.host_game() is c or
                                                         not any(g.in_song for g in r.games())):
                    self.clear_song(r)      # el anfitrión salió de la canción: la sala vuelve a elegir
                r.broadcast(r.info())
                self.maybe_start(r)
        elif t == 'ready' and c.room:
            try:
                c.players = max(1, min(4, int(m.get('players', 1))))
            except (TypeError, ValueError):
                c.players = 1
            c.ready = True
            c.room.broadcast(c.room.info())
            if c.in_song:
                self.maybe_start(c.room)
        elif t == 'tone' and c.room and c.kind == 'game':
            v = m.get('v')
            if isinstance(v, str) and len(v) <= 2000:
                msg = {'t': 'tone', 'from': c.id, 'v': v}
                for g in c.room.games():
                    if g is not c:
                        g.send(msg)
        elif t == 'ev' and c.room and c.kind == 'game':
            # evento libre entre los juegos de la sala (pausa, reanudar, canción al azar...): el servidor solo lo
            # reparte, así el mod puede añadir casos sin cambiar el servidor. Clave corta y valores pequeños.
            k = m.get('k')
            if isinstance(k, str) and 0 < len(k) <= 16:
                ev = {'t': 'ev', 'from': c.id, 'name': c.name, 'k': k}
                for key in ('a', 'b', 's'):
                    v = m.get(key)
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        ev[key] = v
                    elif isinstance(v, str) and len(v) <= 200:
                        ev[key] = v
                for g in c.room.games():
                    if g is not c:
                        g.send(ev)
        elif t in ('score', 'end') and c.room:
            p = m.get('p', [])
            p = p[:4] if isinstance(p, list) else []
            r = c.room
            c.last_scores = p
            if t == 'end':
                c.final = p
                if r.state in ('starting', 'playing') and \
                        all(g.final is not None for g in r.games() if g.in_song):
                    r.state = 'done'
            r.broadcast({'t': 'scores', 'from': c.id, 'name': c.name, 'time': m.get('time'), 'p': p,
                         'final': t == 'end'}, skip=c)
            if t == 'end':
                r.broadcast(r.info())

    async def serve_client(self, reader, writer):
        if len(self.clients) >= MAX_CLIENTS:
            writer.close()
            return
        ip = self.public_ip(writer.get_extra_info('peername'))
        if ip and self.per_ip.get(ip, 0) >= MAX_PER_IP:
            writer.close()
            return
        c = Client(writer, ip)
        self.clients.add(c)
        if ip:
            self.per_ip[ip] = self.per_ip.get(ip, 0) + 1
        self.log(f'{c.id} conectado' + (f' desde {ip or "la red local"}' if self.verbose else ''))
        window, count = time.monotonic(), 0
        try:
            while True:
                try:
                    line = await asyncio.wait_for(reader.readline(), IDLE_TIMEOUT_S)
                except (asyncio.TimeoutError, ValueError):     # sin noticias, o línea más larga que el límite
                    break
                if not line or len(line) > MAX_LINE:
                    break
                now = time.monotonic()
                if now - window >= 1:
                    window, count = now, 0
                count += 1
                if count > RATE_PER_S:
                    continue
                try:
                    m = json.loads(line)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    c.send({'t': 'error', 'msg': 'mensaje no válido'})
                    continue
                if isinstance(m, dict):
                    try:
                        self.handle(c, m)
                    except Exception as e:     # un mensaje raro nunca debe tirar el servidor
                        self.log(f'{c.id}: error con {str(m)[:200]}: {e!r}')
                await writer.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            c.closed = True
            self.clients.discard(c)
            if ip:
                self.per_ip[ip] -= 1
                if not self.per_ip[ip]:
                    del self.per_ip[ip]
            self.leave_room(c)
            writer.close()
            self.log(f'{c.id} ({c.name}) se fue')


async def main():
    ap = argparse.ArgumentParser(description="Servidor de salas de Let's Sing")
    ap.add_argument('--host', default='0.0.0.0')
    ap.add_argument('--port', type=int, default=47900)
    ap.add_argument('--auto-start-all-ready', action='store_true',
                    help='dar la salida sola cuando todos los de la sala están listos')
    ap.add_argument('--verbose', action='store_true', help='mostrar cada mensaje (salvo los ping)')
    args = ap.parse_args()
    srv = Server(args.auto_start_all_ready, args.verbose)
    server = await asyncio.start_server(srv.serve_client, args.host, args.port, limit=MAX_LINE * 2)
    srv.log(f"salas de Let's Sing v{VERSION} en {args.host}:{args.port}")
    async with server:
        await server.serve_forever()


if __name__ == '__main__':
    asyncio.run(main())
