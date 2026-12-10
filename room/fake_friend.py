#!/usr/bin/env python3
"""Amigo de prueba para el modo dúo: se une a la sala de la canción que otro jugador del grupo acaba de empezar,
queda listo, y durante la canción manda puntuaciones y muestra las que recibe.

La canción la toma del registro del servidor en modo --verbose (la primera línea "enter"), porque el servidor no anuncia
las salas a quien no está en ellas.

Uso: fake_friend.py --log pc-test/room.log [--group FAMILIA] [--name Beto] [--seconds 200]
"""
import argparse
import asyncio
import json
import re
import time


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--log', required=True)
    ap.add_argument('--host', default='127.0.0.1')
    ap.add_argument('--port', type=int, default=47900)
    ap.add_argument('--group', default='FAMILIA')
    ap.add_argument('--name', default='Beto')
    ap.add_argument('--seconds', type=float, default=200)
    a = ap.parse_args()

    song = title = None
    deadline = time.monotonic() + a.seconds
    while song is None and time.monotonic() < deadline:
        try:
            for line in open(a.log, encoding='utf-8', errors='replace'):
                m = re.search(r'\{"t": "enter".*\}', line)
                if m:
                    msg = json.loads(m.group(0))
                    song, title = msg['song'], msg.get('title', '')
                    break
        except FileNotFoundError:
            pass
        await asyncio.sleep(1)
    if song is None:
        print('nadie empezó una canción')
        return

    r, w = await asyncio.open_connection(a.host, a.port)

    def send(**m):
        w.write((json.dumps(m) + '\n').encode())

    send(t='hello', name=a.name, group=a.group, v=1)
    send(t='enter', song=song, title=title)
    send(t='ready', players=1)
    print(f'{a.name}: en la sala de "{title}", listo', flush=True)
    score, started, last = 0, None, 0.0
    while time.monotonic() < deadline:
        try:
            line = await asyncio.wait_for(r.readline(), 1.0)
        except asyncio.TimeoutError:
            line = b''
        if line:
            m = json.loads(line)
            if m['t'] == 'go':
                started = time.monotonic()
                print(f'{a.name}: salida recibida', flush=True)
            elif m['t'] == 'scores':
                print(f'{a.name} ve a {m["name"]}: {m["p"]}{" (final)" if m.get("final") else ""}', flush=True)
            elif m['t'] == 'room':
                print(f'{a.name}: sala {m["state"]}, {[x["name"] for x in m["members"]]}', flush=True)
        if started and time.monotonic() - last >= 1.0:
            score += 150
            send(t='score', time=round(time.monotonic() - started, 1), p=[{'i': 0, 's': score, 'pct': 0.0}])
            last = time.monotonic()
    w.close()


if __name__ == '__main__':
    asyncio.run(main())
