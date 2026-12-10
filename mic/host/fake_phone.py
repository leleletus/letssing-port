#!/usr/bin/env python3
"""Celular de prueba para lsmic_host.py: busca la PC como la app y le manda un tono (o silencio) por el mismo protocolo.

Uso: fake_phone.py [--name Prueba] [--hz 440] [--seconds 20] [--host IP] [--loss 0.0]
"""
import argparse
import math
import random
import socket
import struct
import time

HDR = struct.Struct('<4sIIHH')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='Prueba')
    ap.add_argument('--hz', type=float, default=440.0, help='0 = silencio')
    ap.add_argument('--seconds', type=float, default=20.0)
    ap.add_argument('--host', help='IP de la PC; sin ella se busca por difusión')
    ap.add_argument('--loss', type=float, default=0.0, help='fracción de paquetes que se pierden a propósito')
    args = ap.parse_args()

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.settimeout(1.0)
    host, port = args.host, 47801
    if host is None:
        for _ in range(5):
            s.sendto(f'LSMIC1 HELLO {random.getrandbits(32):08x} {args.name}'.encode(), ('255.255.255.255', 47800))
            try:
                data, addr = s.recvfrom(512)
            except socket.timeout:
                continue
            if data.startswith(b'LSMIC1 HOST'):
                host, port = addr[0], int(data.split()[-1])
                print(f'PC encontrada: {data.decode().split(" ", 2)[2]} en {host}')
                break
        if host is None:
            raise SystemExit('no se encontró la PC (¿está lsmic_host.py abierto?)')

    session = random.getrandbits(32)
    name = args.name.encode()
    n, seq, phase = 480, 0, 0.0
    start = time.monotonic()
    s.setblocking(False)
    slot = None
    while time.monotonic() - start < args.seconds:
        samples = bytearray()
        for _ in range(n):
            v = int(9000 * math.sin(phase)) if args.hz else 0
            phase += 2 * math.pi * args.hz / 48000
            samples += struct.pack('<h', v)
        if random.random() >= args.loss:
            s.sendto(HDR.pack(b'LSM1', session, seq, 0, n) + samples + name, (host, port))
        seq += 1
        try:
            data = s.recv(64)
            if data[:4] == b'LSMS' and data[8] != slot:
                slot = data[8]
                print(f'micrófono número {slot}' if slot else 'la PC no tiene micrófonos libres')
        except BlockingIOError:
            pass
        delay = start + seq * 0.010 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    s.sendto(HDR.pack(b'LSM1', session, seq, 1, 0), (host, port))
    print('fin')


if __name__ == '__main__':
    main()
