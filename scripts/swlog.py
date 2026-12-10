#!/usr/bin/env python3
"""Las últimas líneas del registro del mod en la consola (LSLINK1 LOG por UDP 47810).
  swlog.py [primera línea] [ip]     (ip por defecto: LS_SWITCH_IP de config.env, o la Switch que se descubra)"""
import os, socket, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsconf  # noqa: E402
first = sys.argv[1] if len(sys.argv) > 1 else '0'
ip = sys.argv[2] if len(sys.argv) > 2 else lsconf.get('LS_SWITCH_IP')
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.settimeout(2)
nxt = int(first)
for _ in range(20):
    s.sendto(f'LSLINK1 LOG {nxt}\n'.encode(), (ip, 47810))
    try: r = s.recvfrom(4000)[0].decode(errors='replace')
    except Exception as e: print('sin respuesta', e); break
    lines = r.split('\n')[1:]
    n = [l for l in lines if l.startswith('next=')]
    body = [l for l in lines if l and not l.startswith('next=')]
    for l in body: print(l)
    new = int(n[0][5:]) if n else nxt
    if new == nxt or not body: break
    nxt = new
print(f'(siguiente: {nxt})')
