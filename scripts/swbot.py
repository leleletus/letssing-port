#!/usr/bin/env python3
"""Cliente mínimo de sys-botbase (sysmodule de Atmosphère, TCP 6000 en la IP de la Switch) para las pruebas.

  swbot.py ping                       versión de sys-botbase
  swbot.py click A [B ...]            pulsa botones de uno en uno (A B X Y L R ZL ZR PLUS MINUS HOME CAPTURE
                                      LSTICK RSTICK DUP DDOWN DLEFT DRIGHT)
  swbot.py hold BOTON [ms=1000]       mantiene un botón
  swbot.py combo BOTON BOTON [ms=400] varios botones a la vez
  swbot.py shot archivo.jpg           captura de pantalla
  swbot.py title                      id del programa en primer plano
  swbot.py raw "<comando>"            cualquier comando de sys-botbase

La IP sale de LS_SWITCH_IP (config.env) o se descubre en la red (scripts/lsconf.py).
"""
import os
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsconf  # noqa: E402

PORT = 6000
ANSWERS = ('getVersion', 'pixelPeek', 'getTitleID', 'isProgramRunning', 'charge', 'info')


class Bot:
    def __init__(self, ip=None, timeout=10.0):
        self.s = socket.create_connection((ip or lsconf.get('LS_SWITCH_IP'), PORT), timeout=timeout)
        self.s.settimeout(timeout)

    def send(self, cmd):
        self.s.sendall((cmd + '\r\n').encode())

    def line(self):
        buf = b''
        while not buf.endswith(b'\n'):
            chunk = self.s.recv(1 << 20)
            if not chunk:
                break
            buf += chunk
        return buf.strip()

    def ask(self, cmd):
        self.send(cmd)
        return self.line()

    def click(self, *buttons):
        for b in buttons:
            self.send(f'click {b}')
            time.sleep(0.25)

    def hold(self, buttons, ms):
        for b in buttons:
            self.send(f'press {b}')
        time.sleep(ms / 1000)
        for b in buttons:
            self.send(f'release {b}')
        time.sleep(0.2)

    def shot(self, path):
        data = self.ask('pixelPeek')
        with open(path, 'wb') as f:
            f.write(bytes.fromhex(data.decode()))
        return path

    def close(self):
        self.s.close()


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    bot = Bot()
    try:
        if cmd == 'ping':
            print('sys-botbase', bot.ask('getVersion').decode(errors='replace'))
        elif cmd == 'click':
            bot.click(*args)
        elif cmd == 'hold':
            bot.hold([args[0]], int(args[1]) if len(args) > 1 else 1000)
        elif cmd == 'combo':
            ms = next((int(a) for a in args if a.isdigit()), 400)
            bot.hold([a for a in args if not a.isdigit()], ms)
        elif cmd == 'shot':
            print(bot.shot(args[0] if args else 'switch.jpg'))
        elif cmd == 'title':
            print(bot.ask('getTitleID').decode(errors='replace'))
        elif cmd == 'raw':
            c = ' '.join(args)
            bot.send(c)
            if c.split()[0] in ANSWERS:
                print(bot.line().decode(errors='replace'))
        else:
            print(__doc__)
            return 2
    finally:
        bot.close()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
