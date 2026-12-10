#!/usr/bin/env python3
"""Intermediario TCP para simular cortes de internet de una consola: escucha en :PUERTO y reenvía al servidor de salas.
   corte_red.py [puerto=47901] [servidor=LS_ROOM_LAN:LS_ROOM_PORT]
   Señales: SIGUSR1 corta todas las conexiones y deja de aceptar (sin internet); SIGUSR2 vuelve a aceptar."""
import asyncio, os, signal, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsconf  # noqa: E402
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 47901
HOST, SPORT = (sys.argv[2] if len(sys.argv) > 2 else f"{lsconf.get('LS_ROOM_LAN')}:{lsconf.get('LS_ROOM_PORT')}").split(':')
up = True
conns = set()

async def pipe(r, w):
    try:
        while True:
            d = await r.read(65536)
            if not d: break
            w.write(d); await w.drain()
    except Exception: pass
    finally:
        try: w.close()
        except Exception: pass

async def handle(cr, cw):
    if not up:
        cw.close(); return
    try: sr, sw = await asyncio.open_connection(HOST, int(SPORT))
    except Exception:
        cw.close(); return
    pair = (cw, sw); conns.add(pair)
    print('conexión', cw.get_extra_info('peername'), flush=True)
    await asyncio.gather(pipe(cr, sw), pipe(sr, cw))
    conns.discard(pair)

def cut():
    global up
    up = False
    for a, b in list(conns):
        for w in (a, b):
            try: w.transport.abort()
            except Exception: pass
    print('CORTE: sin internet', flush=True)

def restore():
    global up
    up = True
    print('RED DE VUELTA', flush=True)

async def main():
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGUSR1, cut)
    loop.add_signal_handler(signal.SIGUSR2, restore)
    srv = await asyncio.start_server(handle, '0.0.0.0', PORT)
    print('intermediario en', PORT, '->', HOST, SPORT, flush=True)
    async with srv: await srv.serve_forever()
asyncio.run(main())
