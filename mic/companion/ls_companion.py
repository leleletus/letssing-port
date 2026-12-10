#!/usr/bin/env python3
"""Cliente de prueba del micrófono de celular PROPIO del juego (companion de Let's Sing 2026), en Python.

El juego abre un servidor UDP con LiteNetLib 0.9.5 (ProtocolId 11). La clave de conexión es el código que muestra la
pantalla de emparejamiento (con el mod, un código local; sin el mod, el del servidor oficial). Mensajes de usuario:
[byte tipo][carga]. Audio: tipo 59, int16 n + n bytes de PCM16 LE mono a 24 kHz (20 ms = 960 bytes).
Ver docs/05_COMPANION_RE.md.

  ls_companion.py IP PUERTO CÓDIGO [--tone 440 | --wav archivo.wav] [--seconds 60] [--probe]
  --probe: solo intenta conectar y dice qué contestó el servidor (acepta, rechaza o nada).
"""
import argparse
import math
import random
import socket
import struct
import sys
import time
import wave

# PacketProperty de LiteNetLib 0.9.5
UNRELIABLE, CHANNELED, ACK, PING, PONG, CONNECT_REQUEST, CONNECT_ACCEPT, DISCONNECT = range(8)
UNCONNECTED, MTU_CHECK, MTU_OK, BROADCAST, MERGED, SHUTDOWN_OK, PEER_NOT_FOUND, INVALID_PROTOCOL = range(8, 16)
PROTOCOL_ID = 11
WINDOW = 64
MAX_SEQ = 32768

# NetworkMessageType del juego
MSG = {48: 'MIC_ON', 49: 'MIC_OFF', 50: 'PAUSE', 51: 'RESUME', 54: 'ASSIGN', 56: 'DISCONNECT', 57: 'CALIBRATION_NEW',
       58: 'CALIBRATION_SAVED', 59: 'AUDIO_DATA', 61: 'LINK_SUCCESS', 62: 'LINK_ERROR', 63: 'SHOULD_OVERRIDE_DEVICE',
       67: 'UNASSIGN', 68: 'PING', 69: 'NETWORK_QUALITY', 70: 'MIC_SPECS', 71: 'START_SONG', 72: 'STOP_SONG',
       73: 'VIP', 74: 'PAUSE_INGAME', 75: 'LOADING_INGAME', 76: 'RESULT_INGAME', 77: 'CALIBRATING'}
MIC_ON, MIC_OFF, AUDIO_DATA, MSG_PING, MIC_SPECS, MSG_DISCONNECT = 48, 49, 59, 68, 70, 56
RATE = 24000
FRAME = 480     # 20 ms


def lnl_string(s):
    b = s.encode('utf-8')
    return struct.pack('<i', len(b)) + b


def read_string(data, pos):
    n = struct.unpack_from('<i', data, pos)[0]
    return data[pos + 4:pos + 4 + n].decode('utf-8', 'replace'), pos + 4 + n


def socket_address(ip, port):
    """SocketAddress.Serialize() de .NET para IPv4: familia (2, LE), puerto (BE), 4 bytes de IP, 8 de relleno."""
    return struct.pack('<H', 2) + struct.pack('>H', port) + socket.inet_aton(ip) + b'\0' * 8


class Client:
    def __init__(self, ip, port, code, verbose=True):
        self.addr = (ip, port)
        self.code = code
        self.verbose = verbose
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.settimeout(0.02)
        self.conn_num = random.randrange(4)
        self.connected = False
        self.connect_time = int(time.time() * 1e7) + 621355968000000000   # DateTime.UtcNow.Ticks
        self.mic_on = False
        self.player = None
        self.windows = {}          # canal fiable -> [inicio de ventana, set de recibidos]
        self.last_rx = time.time()
        self.events = []

    def log(self, text):
        if self.verbose:
            print(f'{time.strftime("%H:%M:%S")} {text}', flush=True)

    def header(self, prop):
        return bytes([(prop & 0x1F) | (self.conn_num << 5)])

    def send_raw(self, data):
        try:
            self.s.sendto(data, self.addr)
        except (BlockingIOError, InterruptedError):
            pass   # el búfer de envío lleno un instante (Wi-Fi o VPN): se pierde un paquete, como en un celular real

    def connect_request(self):
        pkt = bytearray(self.header(CONNECT_REQUEST))
        pkt += struct.pack('<iq', PROTOCOL_ID, self.connect_time)
        sa = socket_address(*self.addr)
        pkt += bytes([len(sa)]) + sa + lnl_string(self.code)
        self.send_raw(bytes(pkt))

    def send_user(self, payload):
        self.send_raw(self.header(UNRELIABLE) + payload)

    def send_message(self, typ, body=b''):
        self.send_user(bytes([typ]) + body)

    def connect(self, timeout=5.0):
        end = time.time() + timeout
        next_try = 0
        while time.time() < end:
            if time.time() >= next_try:
                self.connect_request()
                next_try = time.time() + 0.5
            batch = self.recv_all()
            for k, data in enumerate(batch):
                prop = data[0] & 0x1F
                if prop == CONNECT_ACCEPT and len(data) >= 11:
                    self.conn_num = data[9]
                    self.connected = True
                    self.log(f'conectado (conexión {self.conn_num}, reutilizado={data[10]})')
                    for rest in batch[k + 1:]:     # lo que llegó junto con la aceptación
                        self.handle(rest)
                    return 'accepted'
                if prop == DISCONNECT:
                    extra = data[9:]
                    self.log(f'el servidor rechazó la conexión ({len(data)} bytes, datos {extra[:40]!r})')
                    return 'rejected'
                if prop == INVALID_PROTOCOL:
                    self.log('el servidor dice: protocolo inválido (no es LiteNetLib 0.9.5)')
                    return 'invalid_protocol'
                self.log(f'respuesta inesperada al conectar: propiedad {prop}, {len(data)} bytes')
        return 'timeout'

    def recv_all(self):
        out = []
        while True:
            try:
                data, _ = self.s.recvfrom(2048)
            except (socket.timeout, BlockingIOError):
                return out
            except ConnectionResetError:
                return out
            self.last_rx = time.time()
            out.append(data)

    def handle(self, data):
        prop = data[0] & 0x1F
        if prop == MERGED:
            pos = 1
            while pos + 2 <= len(data):
                n = struct.unpack_from('<H', data, pos)[0]
                self.handle(data[pos + 2:pos + 2 + n])
                pos += 2 + n
        elif prop == PING:
            seq = struct.unpack_from('<H', data, 1)[0]
            self.send_raw(self.header(PONG) + struct.pack('<Hq', seq, int(time.time() * 1e7) + 621355968000000000))
        elif prop == UNRELIABLE:
            self.user(data[1:])
        elif prop == CHANNELED:
            seq, chan = struct.unpack_from('<H', data, 1)[0], data[3]
            method = chan % 4
            if method in (0, 2):       # fiable (desordenado u ordenado): ventana con mapa de bits
                start, got = self.windows.setdefault(chan, [0, set()])
                rel = (seq - start) % MAX_SEQ
                if rel >= MAX_SEQ // 2:
                    self.send_ack(chan)
                    return
                if rel >= WINDOW:
                    new_start = (seq - WINDOW + 1) % MAX_SEQ
                    got = {s for s in got if (s - new_start) % MAX_SEQ < WINDOW}
                    self.windows[chan] = [new_start, got]
                dup = seq in self.windows[chan][1]
                self.windows[chan][1].add(seq)
                self.send_ack(chan)
                if not dup:
                    self.user(data[4:])
            elif method == 3:          # fiable en secuencia: ack con la última secuencia
                self.send_raw(bytes(self.header(ACK)) + struct.pack('<H', seq) + bytes([chan]))
                self.user(data[4:])
            else:
                self.user(data[4:])
        elif prop == MTU_CHECK:
            ok = bytearray(data)
            ok[0] = (ok[0] & 0xE0) | MTU_OK
            self.send_raw(bytes(ok))
        elif prop == DISCONNECT:
            self.log('el juego cerró la conexión')
            self.connected = False
        elif prop in (ACK, PONG, CONNECT_ACCEPT):
            pass
        else:
            self.log(f'paquete {prop} ({len(data)} bytes)')

    def send_ack(self, chan):
        start, got = self.windows[chan]
        bits = bytearray(WINDOW // 8)
        for s in got:
            idx = s % WINDOW
            bits[idx // 8] |= 1 << (idx % 8)
        self.send_raw(self.header(ACK) + struct.pack('<H', start) + bytes([chan]) + bytes(bits))

    def user(self, payload):
        if not payload:
            return
        typ = payload[0]
        name = MSG.get(typ, str(typ))
        body = payload[1:]
        detail = ''
        if typ == MIC_ON:
            self.mic_on = True
        elif typ == MIC_OFF:
            self.mic_on = False
        elif typ == 54:
            label, pos = read_string(body, 0)
            rgba = struct.unpack_from('<4f', body, pos) if len(body) >= pos + 16 else ()
            self.player = label
            detail = f'{label} color {tuple(round(c, 2) for c in rgba)}'
        elif typ == 71:
            artist, pos = read_string(body, 0)
            title, _ = read_string(body, pos)
            detail = f'{artist} - {title}'
        elif typ == MSG_PING:
            self.send_message(MSG_PING, body[:4])
            return
        elif typ == 57 and len(body) >= 4:
            detail = f'{struct.unpack_from("<f", body)[0]:.3f}'
        elif typ in (73, 74, 75, 76, 77) and body:
            detail = f'{"inicio" if body[0] else "fin"}'
        self.events.append(name)
        self.log(f'juego -> {name} {detail}'.rstrip())


def audio_source(args):
    if args.wav:
        w = wave.open(args.wav)
        assert w.getsampwidth() == 2, 'el WAV debe ser de 16 bits'
        ch, rate = w.getnchannels(), w.getframerate()
        raw = w.readframes(w.getnframes())
        samples = struct.unpack(f'<{len(raw) // 2}h', raw)[::ch]
        if rate != RATE:
            step = rate / RATE
            samples = [samples[int(i * step)] for i in range(int(len(samples) / step))]
        pos = 0
        while True:
            chunk = samples[pos:pos + FRAME]
            if len(chunk) < FRAME:
                pos = 0
                continue
            pos += FRAME
            yield struct.pack(f'<{FRAME}h', *chunk)
    phase = 0.0
    while True:
        freq = args.tone
        out = []
        for _ in range(FRAME):
            out.append(int(args.amp * math.sin(phase)))
            phase += 2 * math.pi * freq / RATE
        yield struct.pack(f'<{FRAME}h', *out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ip')
    ap.add_argument('port', type=int)
    ap.add_argument('code')
    ap.add_argument('--tone', type=float, default=440.0)
    ap.add_argument("--amp", type=float, default=12000)
    ap.add_argument("--wav")
    ap.add_argument('--seconds', type=float, default=60)
    ap.add_argument('--probe', action='store_true')
    ap.add_argument('--always-send', action='store_true', help='mandar audio aunque el juego no haya pedido MIC_ON')
    a = ap.parse_args()
    c = Client(a.ip, a.port, a.code)
    result = c.connect()
    print('RESULTADO', result, flush=True)
    if a.probe or result != 'accepted':
        sys.exit(0 if result in ('accepted', 'rejected') else 1)
    c.s.settimeout(0)            # desde aquí, leer sin esperar: el envío marca el ritmo (50 paquetes/s)
    c.send_message(MIC_SPECS, struct.pack('<ib', RATE, 1))
    src = audio_source(a)
    end = time.time() + a.seconds
    next_frame = time.time()
    next_ping = 0
    sent = 0
    while time.time() < end and c.connected:
        for data in c.recv_all():
            c.handle(data)
        now = time.time()
        if now >= next_ping:
            c.send_message(MSG_PING, struct.pack('<i', int(now) & 0x7FFFFFFF))
            next_ping = now + 1
        if now >= next_frame:
            pcm = next(src)
            if c.mic_on or a.always_send:
                c.send_message(AUDIO_DATA, struct.pack('<h', len(pcm)) + pcm)
                sent += 1
            next_frame += FRAME / RATE
        if time.time() - c.last_rx > 8:
            c.log('sin noticias del juego desde hace 8 s')
            break
        time.sleep(0.002)
    c.send_message(MSG_DISCONNECT)
    c.send_raw(c.header(DISCONNECT) + struct.pack('<q', c.connect_time))
    print(f'FIN: {sent} paquetes de audio, eventos: {sorted(set(c.events))}, jugador: {c.player}', flush=True)


if __name__ == '__main__':
    main()
