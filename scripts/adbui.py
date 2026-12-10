#!/usr/bin/env python3
"""Ayuda para probar apps Android por adb: tocar por texto (desplazando si hace falta), escribir y capturar.

  adbui.py tap "Texto" [--contains] [--scroll]   toca el elemento con ese texto (o pista)
  adbui.py type "texto"                          escribe en el campo con el foco
  adbui.py has "Texto"                           sale 0 si el texto está en pantalla
  adbui.py shot archivo.png
"""
import re
import subprocess
import sys
import time


def adb(*a, out=False):
    r = subprocess.run(['adb', *a], capture_output=True)
    return r.stdout if out else r.returncode


def nodes():
    xml = adb('exec-out', 'uiautomator', 'dump', '/dev/tty', out=True).decode('utf-8', 'replace')
    for m in re.finditer(r'<node [^>]*>', xml):
        n = m.group(0)
        text = re.search(r' text="([^"]*)"', n)
        hint = re.search(r' hint="([^"]*)"', n)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
        if b:
            yield (text.group(1) if text else '', hint.group(1) if hint else '', tuple(map(int, b.groups())))


def find(label, contains=False):
    for text, hint, (x1, y1, x2, y2) in nodes():
        for t in (text, hint):
            if t and (label in t if contains else t == label) and y2 > y1:
                return (x1 + x2) // 2, (y1 + y2) // 2
    return None


def main():
    cmd, arg = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ''
    contains, scroll = '--contains' in sys.argv, '--scroll' in sys.argv
    if cmd == 'tap':
        for attempt in range(6 if scroll else 1):
            p = find(arg, contains)
            if p and p[1] < 2150:
                adb('shell', 'input', 'tap', str(p[0]), str(p[1]))
                return 0
            if scroll:
                adb('shell', 'input', 'swipe', '540', '1700', '540', '900', '250')
                time.sleep(0.6)
        print(f'no encontré "{arg}"', file=sys.stderr)
        return 1
    if cmd == 'type':
        adb('shell', 'input', 'text', arg.replace(' ', '%s'))
        return 0
    if cmd == 'has':
        return 0 if find(arg, True) else 1
    if cmd == 'shot':
        open(arg, 'wb').write(adb('exec-out', 'screencap', '-p', out=True))
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.exit(main())
