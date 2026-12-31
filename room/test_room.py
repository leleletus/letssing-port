#!/usr/bin/env python3
"""Pruebas del servidor de salas. Arranca su propio servidor en un puerto libre y recorre los casos de uso:
dos casas con celular y juego cada una, canción equivocada, salida desde el celular, puntuaciones, cambio de canción,
reconexión, anfitrión que se va, compatibilidad con el mod v7 (grupo fijo) y mensajes inválidos.

Uso: test_room.py [-v]      sale con código 0 si todo pasa
"""
import asyncio
import json
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsroom_server as srvmod  # noqa: E402

VERBOSE = '-v' in sys.argv


class Peer:
    def __init__(self, name, kind='game', link=''):
        self.name, self.kind, self.link = name, kind, link
        self.inbox = asyncio.Queue()
        self.id = None

    async def connect(self, port, **hello):
        self.r, self.w = await asyncio.open_connection('127.0.0.1', port)
        self.task = asyncio.create_task(self.read())
        await self.send(t='hello', v=2, kind=self.kind, name=self.name, link=self.link, **hello)
        self.id = (await self.wait('welcome'))['id']
        return self

    async def read(self):
        try:
            while line := await self.r.readline():
                m = json.loads(line)
                if VERBOSE:
                    print(f'   {self.name} <- {line.decode().strip()[:160]}')
                await self.inbox.put(m)
        except (ConnectionError, asyncio.CancelledError):
            pass

    async def send(self, **m):
        self.w.write((json.dumps(m) + '\n').encode())
        await self.w.drain()

    async def raw(self, data):
        self.w.write(data)
        await self.w.drain()

    async def wait(self, t, pred=lambda m: True, timeout=3):
        end = time.monotonic() + timeout
        while True:
            m = await asyncio.wait_for(self.inbox.get(), max(0.01, end - time.monotonic()))
            if m['t'] == t and pred(m):
                return m

    async def none(self, t, pred=lambda m: True, timeout=0.4):
        try:
            m = await self.wait(t, pred, timeout)
        except asyncio.TimeoutError:
            return
        raise AssertionError(f'{self.name} no debía recibir {m}')

    def drain(self):
        while not self.inbox.empty():
            self.inbox.get_nowait()

    async def close(self):
        self.w.close()
        self.task.cancel()


def game_in(room, peer):
    return next(g for g in room['games'] if g['id'] == peer.id)


async def run(port):
    passed = []

    def ok(text):
        passed.append(text)
        print(f'ok  {text}')

    # 1. Casa de Ana: su celular crea la sala; su juego entra con el código y la ficha de vínculo
    ana_tel = await Peer('Ana (cel)', 'phone', 'LINKANA').connect(port)
    await ana_tel.send(t='create')
    joined = await ana_tel.wait('joined')
    code = joined['code']
    assert joined['host'] and len(code) == 4 and all(ch in srvmod.CODE_CHARS for ch in code)
    ana = await Peer('Ana', 'game', 'LINKANA').connect(port, code=code)
    j = await ana.wait('joined')
    assert j['host'], 'el juego vinculado al celular anfitrión también controla'
    ok(f'el celular crea la sala {code} y el juego vinculado entra como anfitrión')

    # 2. Casa de Beto: se une con el código
    beto_tel = await Peer('Beto (cel)', 'phone', 'LINKBETO').connect(port)
    await beto_tel.send(t='join', code=code.lower())
    assert not (await beto_tel.wait('joined'))['host']
    beto = await Peer('Beto', 'game', 'LINKBETO').connect(port, code=code)
    room = await beto.wait('room', lambda m: len(m['games']) == 2 and len(m['phones']) == 2)
    assert room['host'] == ana.id
    ok('la amiga se une con el código (sin importar mayúsculas) y aparece en la sala')

    # 3. Código inexistente
    raro = await Peer('Raro', 'phone').connect(port)
    await raro.send(t='join', code='ZZZZ')
    e = await raro.wait('error')
    assert e.get('code') == 'no_room'
    ok('unirse a un código que no existe da un error claro')

    # 4. Beto abre una canción antes que Ana con la sala libre: la elige él (si no, cantaría solo y se desfasa)
    await beto.send(t='enter', song='S2', title='Otra - Canción')
    s = await beto.wait('song')
    assert s['ok'] and s['room_song'] == 'S2'
    ok('con la sala libre, el invitado que entra primero elige la canción')

    # 5. Ana abre S1: el anfitrión manda, es la canción de la sala; Beto sigue en S2 (fuera)
    await ana.send(t='enter', song='S1', title='Artista - Uno')
    assert not (await beto.wait('song', lambda m: m['song'] == 'S2' and not m['ok']))['ok']
    assert (await ana.wait('song'))['ok']
    room = await ana_tel.wait('room', lambda m: m['song'] == 'S1')
    assert room['state'] == 'waiting' and room['title'] == 'Artista - Uno'
    assert not game_in(room, beto)['in_song']
    ok('la canción que abre el anfitrión es la de la sala; los celulares la ven')

    # 6. Beto vuelve y entra a S1
    await beto.send(t='leave')
    await beto.send(t='enter', song='S1', title='Artista - Uno')
    assert (await beto.wait('song', lambda m: m['song'] == 'S1'))['ok']
    ok('el invitado que entra a la misma canción queda dentro')

    # 7. El celular de Beto no puede dar la salida; el de Ana sí, pero solo con alguien listo
    await beto_tel.send(t='start')
    assert 'solo quien' in (await beto_tel.wait('error'))['msg']
    await ana_tel.send(t='start')
    assert 'nadie' in (await ana_tel.wait('error'))['msg']
    ok('solo el anfitrión da la salida, y solo cuando alguien está listo')

    # 8. Los dos listos; Ana da la salida desde el celular; todos reciben el mismo instante
    for p in (ana, beto):
        p.drain()
    await ana.send(t='ready', players=2)
    await beto.send(t='ready', players=1)
    await beto_tel.wait('room', lambda m: all(g['ready'] for g in m['games']))
    await ana_tel.send(t='start')
    gos = [await p.wait('go') for p in (ana, beto, ana_tel, beto_tel)]
    assert len({g['at'] for g in gos}) == 1 and gos[0]['at'] > srvmod.now_ms()
    room = await beto_tel.wait('room', lambda m: m['state'] == 'playing', timeout=5)
    ok('la salida llega a todos con el mismo instante y la sala pasa a "cantando"')

    # 9. Puntuaciones: cada juego ve las del otro y los celulares ven las de los dos
    await ana.send(t='score', time=10.0, p=[{'i': 0, 's': 1000, 'pct': 10.0}, {'i': 1, 's': 800, 'pct': 8.0}])
    await beto.send(t='score', time=10.1, p=[{'i': 0, 's': 1200, 'pct': 12.0}])
    sb = await beto.wait('scores', lambda m: m['from'] == ana.id)
    assert len(sb['p']) == 2
    await ana.wait('scores', lambda m: m['from'] == beto.id)
    await beto_tel.wait('scores', lambda m: m['from'] == ana.id)
    await ana_tel.wait('scores', lambda m: m['from'] == beto.id)
    await ana.none('scores', lambda m: m['from'] == ana.id)
    ok('las puntuaciones llegan a los otros juegos y a todos los celulares, no a uno mismo')

    # 9b. La voz (tono) de cada juego llega solo a los otros juegos
    await ana.send(t='tone', v='10000,2200,500,900;10033,2210,480,910')
    tb = await beto.wait('tone', lambda m: m['from'] == ana.id)
    assert tb['v'].startswith('10000,2200')
    await beto_tel.none('tone')
    await ana.none('tone')
    await ana.send(t='tone', v='x' * 3000)
    await beto.none('tone')
    ok('la voz de un juego llega a los otros juegos (no a los celulares ni a sí mismo) y se descarta si es enorme')

    # 10. Final
    await ana.send(t='end', p=[{'i': 0, 's': 9000, 'pct': 90.0}, {'i': 1, 's': 7000, 'pct': 70.0}])
    await beto.send(t='end', p=[{'i': 0, 's': 9500, 'pct': 95.0}])
    room = await ana_tel.wait('room', lambda m: m['state'] == 'done')
    assert game_in(room, beto)['final'][0]['pct'] == 95.0
    ok('con los finales de todos la sala queda "terminada" con los resultados')

    # 11. Ana abre otra canción: la sala pasa a esa; Beto, que seguía en S1, queda fuera hasta entrar
    beto.drain()
    await ana.send(t='enter', song='S3', title='Artista - Tres')
    room = await beto_tel.wait('room', lambda m: m['song'] == 'S3')
    assert room['state'] == 'waiting' and not game_in(room, beto)['in_song']
    await beto.send(t='enter', song='S3', title='Artista - Tres')
    assert (await beto.wait('song', lambda m: m['song'] == 'S3'))['ok']
    ok('la siguiente canción del anfitrión abre una ronda nueva')

    # 12. Si el anfitrión sale de la canción, la sala vuelve a elegir y el invitado queda libre
    beto.drain()
    await ana.send(t='leave')
    s = await beto.wait('song')
    assert not s['ok']
    room = await beto_tel.wait('room', lambda m: m['state'] == 'lobby')
    ok('si el anfitrión sale de la canción, los demás quedan libres para cantar solos')

    # 13. Invitado que entra primero a una canción y luego el anfitrión entra a la misma: queda dentro solo
    beto.drain()
    await beto.send(t='enter', song='S4', title='Artista - Cuatro')
    assert (await beto.wait('song'))['ok']
    await ana.send(t='enter', song='S4', title='Artista - Cuatro')
    s = await ana.wait('song', lambda m: m['song'] == 'S4')
    assert s['ok']
    room = await ana_tel.wait('room', lambda m: m['song'] == 'S4' and all(g['in_song'] for g in m['games']))
    ok('invitado primero y anfitrión después en la misma canción: los dos dentro, sin cantar solo')

    # 13b. Evento libre entre juegos: llega a los otros juegos con su origen, no a uno mismo ni a los celulares;
    #      se descartan claves enormes y valores raros
    beto.drain(); ana.drain(); ana_tel.drain()
    await ana.send(t='ev', k='pause', a=12.5, s='x' * 10, z='no')
    e = await beto.wait('ev')
    assert e['k'] == 'pause' and e['a'] == 12.5 and e['s'] == 'x' * 10 and 'z' not in e and e['from']
    await ana.send(t='ev', k='k' * 40)
    await ana.send(t='ev', k='ok2', s='y' * 500)
    e = await beto.wait('ev')
    assert e['k'] == 'ok2' and 's' not in e
    ok('los eventos libres llegan a los otros juegos, filtrados')

    # 14. Corte de conexión del juego de Beto: vuelve con el mismo código y sigue en la sala
    await beto.close()
    room = await ana_tel.wait('room', lambda m: len(m['games']) == 1)
    beto = await Peer('Beto', 'game', 'LINKBETO').connect(port, code=code)
    room = await ana_tel.wait('room', lambda m: len(m['games']) == 2)
    ok('un juego que pierde la conexión vuelve a la misma sala')

    # 15. El anfitrión (celular y juego de Ana) se va: el juego de Beto pasa a controlar
    await ana_tel.close()
    room = await beto_tel.wait('room', lambda m: len(m['phones']) == 1)
    assert room['host'] == ana.id, 'el juego de Ana sigue siendo anfitrión mientras esté'
    await ana.close()
    room = await beto_tel.wait('room', lambda m: len(m['games']) == 1)
    assert room['host'] == beto.id
    beto_tel.drain()
    await beto_tel.send(t='create')
    j = await beto_tel.wait('joined')
    assert j['code'] != code and j['host']
    await beto_tel.send(t='join', code=code)
    assert (await beto_tel.wait('joined'))['host'], 'el celular vinculado al nuevo anfitrión también controla'
    ok('si el anfitrión se va, el siguiente juego (y su celular) toma el control')

    # 16. Sala vacía se puede recuperar con el mismo código (vuelta tras un corte largo)
    await beto.close()
    await beto_tel.close()
    await asyncio.sleep(0.2)
    vuelve = await Peer('Beto', 'game', 'LINKBETO').connect(port, code=code)
    j = await vuelve.wait('joined')
    assert j['code'] == code and j['host']
    await vuelve.close()
    ok('una sala vacía se recupera con su código')

    # 17. Compatibilidad con el mod v7: hello v1 con grupo fijo, enter/ready/go como antes
    v1a, v1b = Peer('V1A'), Peer('V1B')
    for p in (v1a, v1b):
        p.r, p.w = await asyncio.open_connection('127.0.0.1', port)
        p.task = asyncio.create_task(p.read())
        await p.send(t='hello', name=p.name, group='familia', v=1)
        p.id = (await p.wait('welcome'))['id']
    await v1a.send(t='enter', song='X', title='x')
    room = await v1a.wait('room', lambda m: m['song'] == 'X')
    assert room['host'] == v1a.id and room['members'][0]['id'] == v1a.id
    await v1b.send(t='enter', song='X', title='x')
    await v1a.wait('room', lambda m: len(m['members']) == 2)
    await v1a.send(t='ready', players=1)
    await v1b.send(t='ready', players=1)
    await v1b.send(t='start')
    assert 'solo quien' in (await v1b.wait('error'))['msg']
    await v1a.send(t='start')
    await v1b.wait('go')
    ok('el mod v7 (grupo fijo, protocolo 1) sigue funcionando')

    # 18. Basura: JSON inválido, tipos raros y una línea enorme no tiran el servidor
    await v1a.raw(b'esto no es json\n')
    await v1a.wait('error')
    await v1a.send(t='ready', players='muchos')
    await v1a.send(t='score', p='no es lista')
    await v1a.send(t='hello', v='x', name=None)
    await v1a.wait('welcome')
    big = Peer('Grande')
    big.r, big.w = await asyncio.open_connection('127.0.0.1', port)
    big.task = asyncio.create_task(big.read())
    await big.raw(b'{"t":"ping","c":"' + b'a' * 20000 + b'"}\n')
    await asyncio.sleep(0.3)
    assert big.r.at_eof(), 'una línea enorme corta la conexión'
    await v1a.send(t='ping', c=1)
    assert (await v1a.wait('pong'))['c'] == 1
    ok('mensajes inválidos o enormes no afectan al servidor')

    for p in (v1a, v1b, raro):
        await p.close()
    return passed


async def limits(srv, port):
    """Los topes por dirección de internet: los clientes de la prueba se hacen pasar por una de internet (RFC 5737)."""
    done = []
    srv.public_ip = lambda peer: '203.0.113.7'

    def ok(text):
        done.append(text)
        print('ok ', text)

    a = await Peer('Curioso', 'phone').connect(port)
    for _ in range(srvmod.MAX_TRIES):
        await a.send(t='join', code='ZZZZ')
        await asyncio.sleep(0.03)
    await a.wait('error', lambda m: m.get('code') == 'no_room')
    await a.send(t='join', code='ZZZZ')
    await a.wait('error', lambda m: 'demasiados' in m['msg'])
    await a.send(t='create')
    await a.wait('error', lambda m: 'demasiados' in m['msg'])
    ok('quien prueba códigos o abre salas sin parar tiene que esperar')
    srv.tries.clear()
    await a.send(t='create')
    await a.wait('joined')
    ok('pasado el minuto puede volver a crear una sala')

    others = [await Peer(f'P{i}').connect(port) for i in range(srvmod.MAX_PER_IP - 1)]
    r, w = await asyncio.open_connection('127.0.0.1', port)
    assert await asyncio.wait_for(r.read(), 3) == b'', 'una conexión de más se cierra'
    w.close()
    for p in [a, *others]:
        await p.close()
    await asyncio.sleep(0.3)
    assert not srv.per_ip, 'al irse, la cuenta vuelve a cero'
    ok('tope de conexiones por dirección, y se libera al irse')
    return done


async def main():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        port = s.getsockname()[1]
    srv = srvmod.Server(auto_start=False, verbose=VERBOSE)
    server = await asyncio.start_server(srv.serve_client, '127.0.0.1', port, limit=srvmod.MAX_LINE * 2)
    if not VERBOSE:
        srv.log = lambda text: None
    async with server:
        passed = await run(port)
        passed += await limits(srv, port)
    print(f'PRUEBA OK ({len(passed)} casos)')


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except AssertionError as e:
        print('FALLA:', e)
        raise
