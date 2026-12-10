#!/usr/bin/env python3
"""Simula dos juegos (Ana, anfitriona, y Beto) en una sala para ver la app en acción: crea la sala, imprime el código,
espera a que alguien más entre (la app), y recorre una canción completa: elegir, listos, salida, puntajes, final.

Uso: sim_room.py [--host 127.0.0.1] [--port 47900] [--wait-phone]
"""
import argparse
import asyncio
import json
import random


class Game:
    def __init__(self, name, link):
        self.name, self.link, self.q = name, link, asyncio.Queue()

    async def connect(self, host, port, code=None):
        self.r, self.w = await asyncio.open_connection(host, port)
        asyncio.create_task(self.read())
        hello = dict(t='hello', v=2, kind='game', name=self.name, link=self.link)
        if code:
            hello['code'] = code
        await self.send(**hello)

    async def read(self):
        while line := await self.r.readline():
            await self.q.put(json.loads(line))

    async def send(self, **m):
        self.w.write((json.dumps(m) + '\n').encode())
        await self.w.drain()

    async def wait(self, t, pred=lambda m: True):
        while True:
            m = await self.q.get()
            if m['t'] == t and pred(m):
                return m


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=47900)
    ap.add_argument('--wait-phone', action='store_true')
    ap.add_argument('--step', type=float, default=4.0, help='segundos entre etapas (para sacar capturas)')
    a = ap.parse_args()
    ana, beto = Game('Ana', 'simana'), Game('Beto', 'simbeto')
    await ana.connect(a.host, a.port)
    await ana.send(t='create')
    code = (await ana.wait('joined'))['code']
    print('CODIGO', code, flush=True)
    await beto.connect(a.host, a.port, code)
    if a.wait_phone:
        await ana.wait('room', lambda m: len(m['phones']) >= 1)
        print('la app entró', flush=True)
    await asyncio.sleep(a.step)
    print('ETAPA elegir', flush=True)
    await ana.send(t='enter', song='0100EE4020D19003/42', title='Sabrina Carpenter - Espresso')
    await asyncio.sleep(1)
    await beto.send(t='enter', song='0100EE4020D19003/42', title='Sabrina Carpenter - Espresso')
    await ana.send(t='ready', players=2)
    await asyncio.sleep(a.step)
    print('ETAPA listos', flush=True)
    await beto.send(t='ready', players=1)
    await asyncio.sleep(a.step)
    print('ETAPA salida', flush=True)
    await ana.send(t='start')
    await ana.wait('go')
    await asyncio.sleep(3.2)
    print('ETAPA cantando', flush=True)
    pa, pb, pc = 0.0, 0.0, 0.0
    for sec in range(int(a.step * 3)):
        pa += random.uniform(2, 5)
        pb += random.uniform(1, 4)
        pc += random.uniform(2.5, 5.5)
        await ana.send(t='score', time=sec, p=[{'i': 0, 's': int(pa * 100), 'pct': round(pa, 1)},
                                               {'i': 1, 's': int(pb * 100), 'pct': round(pb, 1)}])
        await beto.send(t='score', time=sec, p=[{'i': 0, 's': int(pc * 100), 'pct': round(pc, 1)}])
        await asyncio.sleep(1)
    print('ETAPA final', flush=True)
    await ana.send(t='end', p=[{'i': 0, 's': 8740, 'pct': 87.4}, {'i': 1, 's': 7120, 'pct': 71.2}])
    await beto.send(t='end', p=[{'i': 0, 's': 9150, 'pct': 91.5}])
    await asyncio.sleep(a.step * 4)


if __name__ == '__main__':
    asyncio.run(main())
