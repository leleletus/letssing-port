#!/usr/bin/env python3
"""LetsSing Mic, receptor de PC (Linux, PipeWire/PulseAudio).

Cada celular con la app LetsSing Mic se convierte en un micrófono del sistema llamado "LetsSingMic_<n>_<nombre>"
(n = 1..4). El Lichii parcheado (EDEN_MICS=auto) lo ve como un micrófono más al conectarse y lo retira al irse.

Protocolo (UDP, versión 1):
  Descubrimiento, puerto 47800
    celular -> difusión   "LSMIC1 HELLO <id> <nombre>"
    PC      -> celular    "LSMIC1 HOST <nombre de la PC> <puerto de audio>"
  Audio, puerto 47801
    celular -> PC   b"LSM1" + u32 sesión + u32 secuencia + u16 marcas + u16 muestras + PCM s16le mono 48 kHz
                    (10 ms = 480 muestras por paquete; marca 1 = adiós)
    PC -> celular   b"LSMS" + u32 sesión + u8 número de micrófono (cada segundo; 0 = sin hueco libre)

Uso: lsmic_host.py [--name NOMBRE] [--latency MS]     Ctrl+C para salir (quita los micrófonos).
"""
import argparse
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

DISCOVERY_PORT = 47800
AUDIO_PORT = 47801
RATE = 48000
MAX_SLOTS = 4
TIMEOUT = 3.0           # segundos sin paquetes: el celular se fue
MAX_GAP = 10            # paquetes perdidos que se rellenan con silencio; más, se resincroniza
HDR = struct.Struct('<4sIIHH')


def pactl(*args):
    return subprocess.run(['pactl', *args], capture_output=True, text=True).stdout.strip()


def remove_stale_modules():
    """Quita micrófonos que dejó una ejecución anterior que no terminó bien."""
    for line in pactl('list', 'short', 'modules').splitlines():
        if 'lsmic_' in line:
            pactl('unload-module', line.split()[0])


class Mic:
    def __init__(self, slot, session, addr, name, latency):
        self.slot, self.session, self.addr = slot, session, addr
        self.name = re.sub(r'[^A-Za-z0-9]+', '_', name)[:24].strip('_') or 'Celular'
        self.last = time.monotonic()
        self.expected = None
        self.peak = 0
        self.lost = 0
        sink = f'lsmic_{slot}'
        desc = f'LetsSingMic_{slot}_{self.name}'
        self.modules = [
            pactl('load-module', 'module-null-sink', f'sink_name={sink}',
                  f'sink_properties=device.description={desc}_out'),
        ]
        self.modules.append(pactl('load-module', 'module-remap-source', f'master={sink}.monitor',
                                  f'source_name={sink}_src', f'source_properties=device.description={desc}'))
        self.player = subprocess.Popen(
            ['pacat', '--playback', '--raw', f'--device={sink}', '--format=s16le', f'--rate={RATE}',
             '--channels=1', f'--latency-msec={latency}', f'--process-time-msec={max(5, latency // 4)}',
             f'--client-name=LetsSingMic{slot}'],
            stdin=subprocess.PIPE)
        print(f'micrófono {slot}: {self.name} ({addr[0]}) conectado', flush=True)

    def feed(self, seq, pcm):
        self.last = time.monotonic()
        if self.expected is not None:
            gap = (seq - self.expected) & 0xFFFFFFFF
            if gap >= 0x80000000:          # paquete atrasado o repetido: ya pasó su turno
                return
            if 0 < gap <= MAX_GAP:         # perdidos: silencio en su lugar, para no correr el tiempo
                self.lost += gap
                pcm = bytes(len(pcm)) * gap + pcm
        self.expected = (seq + 1) & 0xFFFFFFFF
        for i in range(0, len(pcm) - 1, 64):
            v = abs(int.from_bytes(pcm[i:i + 2], 'little', signed=True))
            if v > self.peak:
                self.peak = v
        try:
            self.player.stdin.write(pcm)
            self.player.stdin.flush()
        except BrokenPipeError:
            pass

    def close(self, why):
        try:
            self.player.stdin.close()
        except OSError:
            pass
        self.player.terminate()
        for m in reversed(self.modules):
            if m:
                pactl('unload-module', m)
        print(f'micrófono {self.slot}: {self.name} desconectado ({why})', flush=True)


def main():
    ap = argparse.ArgumentParser(description='LetsSing Mic: celulares como micrófonos de la PC')
    ap.add_argument('--name', default=socket.gethostname())
    ap.add_argument('--latency', type=int, default=40, help='búfer de reproducción en ms (por defecto 40)')
    args = ap.parse_args()

    remove_stale_modules()
    disc = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    disc.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    disc.bind(('', DISCOVERY_PORT))
    audio = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    audio.bind(('', AUDIO_PORT))
    audio.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 1 << 20)

    mics = {}  # (ip, puerto, sesión) -> Mic
    running = True

    def stop(*_):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    print(f'LetsSing Mic: esperando celulares en "{args.name}" (UDP {DISCOVERY_PORT}/{AUDIO_PORT})', flush=True)
    last_status = last_level = time.monotonic()
    try:
        while running:
            try:
                ready, _, _ = select.select([disc, audio], [], [], 0.25)
            except InterruptedError:
                continue
            now = time.monotonic()
            for s in ready:
                data, addr = s.recvfrom(4096)
                if s is disc:
                    if data.startswith(b'LSMIC1 HELLO'):
                        disc.sendto(f'LSMIC1 HOST {args.name} {AUDIO_PORT}'.encode(), addr)
                    continue
                if len(data) < HDR.size:
                    continue
                magic, session, seq, flags, n = HDR.unpack_from(data)
                if magic != b'LSM1':
                    continue
                key = (addr[0], addr[1], session)
                mic = mics.get(key)
                if flags & 1:
                    if mic:
                        mic.close('la app se detuvo')
                        del mics[key]
                    continue
                if mic is None:
                    used = {m.slot for m in mics.values()}
                    free = [k for k in range(1, MAX_SLOTS + 1) if k not in used]
                    if not free:
                        audio.sendto(struct.pack('<4sIB', b'LSMS', session, 0), addr)
                        continue
                    name = data[HDR.size + n * 2:].decode('utf-8', 'replace') or 'Celular'
                    mic = mics[key] = Mic(free[0], session, addr, name, args.latency)
                    audio.sendto(struct.pack('<4sIB', b'LSMS', session, mic.slot), addr)
                mic.feed(seq, data[HDR.size:HDR.size + n * 2])
            for key, mic in list(mics.items()):
                if now - mic.last > TIMEOUT:
                    mic.close('sin señal')
                    del mics[key]
            if now - last_status >= 1.0:
                for mic in mics.values():
                    audio.sendto(struct.pack('<4sIB', b'LSMS', mic.session, mic.slot), mic.addr)
                last_status = now
            if now - last_level >= 5.0 and mics:
                print('  ' + '  '.join(f'{m.slot}:{m.name} pico {m.peak * 100 // 32768}% perdidos {m.lost}'
                                       for m in sorted(mics.values(), key=lambda m: m.slot)), flush=True)
                for m in mics.values():
                    m.peak = 0
                last_level = now
    finally:
        for mic in mics.values():
            mic.close('receptor cerrado')


if __name__ == '__main__':
    sys.exit(main())
