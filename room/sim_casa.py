#!/usr/bin/env python3
"""Simula lo que hace la app en casa y una amiga a distancia, para probar el mod v8 sin celulares:
  - "celular de Ana": crea una sala en el servidor y le pasa el código a su consola por la red local (LSLINK1 ROOM);
    cuando todos los juegos de la canción están listos, da la salida (como el botón de la app);
  - "juego de Beto": otro juego (simulado) que se une con el código, entra a la misma canción que elija Ana, queda listo
    y manda puntuaciones hasta el final.
Imprime todo lo que pasa en la sala.

Uso: sim_casa.py --server 127.0.0.1 --console 127.0.0.1 [--port 47900] [--seconds 400]
"""
import argparse
import asyncio
import json
import random
import socket
import time

T0 = time.time()


def log(who, text):
    print(f'{time.time() - T0:6.1f}s {who}: {text}', flush=True)


class Conn:
    def __init__(self, who):
        self.who, self.q = who, asyncio.Queue()

    async def open(self, host, port, **hello):
        self.r, self.w = await asyncio.open_connection(host, port)
        asyncio.create_task(self.read())
        await self.send(t='hello', v=2, **hello)

    async def read(self):
        while line := await self.r.readline():
            await self.q.put(json.loads(line))

    async def send(self, **m):
        self.w.write((json.dumps(m) + '\n').encode())
        await self.w.drain()

    async def ping_forever(self):
        while True:
            await self.send(t='ping', c=int(time.time() * 1000))
            await asyncio.sleep(2)


def link_console(console, server, port, code, link, name):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.5)
    msg = f'LSLINK1 ROOM\nserver={server}\nport={port}\ncode={code}\nlink={link}\nname={name}\n'.encode()
    for _ in range(120):
        s.sendto(msg, (console, 47810))
        try:
            data, _ = s.recvfrom(512)
            return data.decode()
        except socket.timeout:
            time.sleep(1)
    return None


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--server', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=47900)
    ap.add_argument('--console', default='127.0.0.1')
    ap.add_argument('--seconds', type=float, default=400)
    ap.add_argument('--console2', help='una segunda consola real (la casa de Beto): sin el juego simulado de Beto')
    a = ap.parse_args()

    phone = Conn('celular de Ana')
    await phone.open(a.server, a.port, kind='phone', name='Ana', link='casa-ana')
    asyncio.create_task(phone.ping_forever())
    await phone.send(t='create')
    code = None
    while not code:
        m = await phone.q.get()
        if m['t'] == 'joined':
            code = m['code']
    log('celular de Ana', f'sala {code} creada; se la paso a la consola')
    reply = await asyncio.get_running_loop().run_in_executor(
        None, link_console, a.console, a.server, a.port, code, 'casa-ana', 'Ana')
    log('celular de Ana', f'la consola contesta: {reply!r}')

    if a.console2:
        # la casa de Beto con su consola de verdad: su celular le pasa el mismo código
        reply2 = await asyncio.get_running_loop().run_in_executor(
            None, link_console, a.console2, a.server, a.port, code, 'casa-beto', 'Beto')
        log('celular de Beto', f'su consola ({a.console2}) contesta: {reply2!r}')
    beto = Conn('juego de Beto')
    if not a.console2:
        await beto.open(a.server, a.port, kind='game', name='Beto', code=code, link='casa-beto')
        asyncio.create_task(beto.ping_forever())

    async def beto_loop():
        song = None
        playing = False
        score = 0.0
        while True:
            m = await beto.q.get()
            if m['t'] == 'room':
                if m.get('song') and m['song'] != song and m.get('state') == 'waiting':
                    song = m['song']
                    log('juego de Beto', f'entra a la misma canción: {m.get("title")}')
                    await beto.send(t='enter', song=song, title=m.get('title', ''))
                    await asyncio.sleep(2)
                    await beto.send(t='ready', players=1)
            elif m['t'] == 'go':
                log('juego de Beto', 'salida recibida: canta')
                playing = True
                go_at = m.get('at') or int(time.time() * 1000)
                asyncio.create_task(beto_scores(go_at))
                asyncio.create_task(beto_voice(go_at))
            elif m['t'] == 'scores' and m.get('final'):
                log('juego de Beto', f'final de {m["name"]}: {m["p"]}')

    async def beto_scores(go_at):
        # como un juego de verdad: la canción (y su reloj) empieza al final de la cuenta atrás, no al recibir la salida
        await asyncio.sleep(max(0.0, go_at / 1000 - time.time()))
        score = 0.0
        for sec in range(400):
            score = min(97.0, score + random.uniform(0.2, 0.6))
            await beto.send(t='score', time=sec, p=[{'i': 0, 's': int(score * 100), 'pct': round(score, 1)}])
            await asyncio.sleep(1)

    async def beto_voice(go_at):
        # su voz como la manda el mod (v10): tiempo del análisis en ms, Hz x10, energía y calidad x1000, ~30 por segundo
        # en tandas de 100 ms. Una melodía de notas de 0,4 s con 0,1 s de silencio entre ellas
        notes = [220.0, 246.9, 261.6, 293.7, 329.6, 293.7, 261.6, 246.9]
        sent = 0
        while True:
            batch = []
            for _ in range(3):
                t = int(time.time() * 1000) - go_at
                k, within = divmod(max(t, 0), 500)
                hz = notes[k % len(notes)]
                voiced = within < 400
                batch.append(f'{t},{int(hz * 10) if voiced else 0},{600 if voiced else 0},{920 if voiced else 0}')
                await asyncio.sleep(0.033)
            await beto.send(t='tone', v=';'.join(batch))
            sent += 1
            if sent % 300 == 1:
                log('juego de Beto', f'voz: {sent} tandas enviadas')

    if not a.console2:
        asyncio.create_task(beto_loop())

    started = False
    clocks, last_gap = {}, [0.0]   # tiempo de canción de cada juego (desfase)
    end = time.time() + a.seconds
    last_state = None
    while time.time() < end:
        try:
            m = await asyncio.wait_for(phone.q.get(), 1)
        except asyncio.TimeoutError:
            continue
        if m['t'] == 'room':
            games = [(g['name'], g['in_song'], g['ready']) for g in m['games']]
            st = (m['state'], m.get('title'), tuple(games))
            if st != last_state:
                log('celular de Ana', f'sala: {m["state"]}, canción "{m.get("title")}", juegos {games}')
                last_state = st
            if m['state'] in ('lobby', 'done'):
                started = False   # la canción siguiente vuelve a esperar la salida
            singers = [g for g in m['games'] if g['in_song']]
            if m['state'] == 'waiting' and len(singers) >= 2 and all(g['ready'] for g in singers) and not started:
                started = True
                log('celular de Ana', 'todos listos: ¡Empezar!')
                await phone.send(t='start')
        elif m['t'] == 'go':
            log('celular de Ana', f'cuenta atrás hasta {m["at"]}')
        elif m['t'] == 'scores':
            if m.get('time') is not None:   # desfase entre juegos: su tiempo de canción llevado a este instante
                now_t = time.monotonic()
                clocks[m['name']] = (float(m['time']), now_t)
                fresh = {n: t + (now_t - r) for n, (t, r) in clocks.items() if now_t - r < 1.5}
                if len(fresh) >= 2 and now_t - last_gap[0] >= 5:
                    last_gap[0] = now_t
                    names = sorted(fresh)
                    ref = fresh[names[0]]
                    log('celular de Ana', 'desfase: ' + ', '.join(f'{n} {fresh[n] - ref:+.2f} s' for n in names[1:])
                        + f' respecto a {names[0]}')
            if m.get('final') or random.random() < 0.05:
                log('celular de Ana', f'{"FINAL " if m.get("final") else ""}{m["name"]}: {m["p"]}')
        elif m['t'] == 'error':
            log('celular de Ana', f'error: {m["msg"]}')


if __name__ == '__main__':
    asyncio.run(main())
