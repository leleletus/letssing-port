#!/usr/bin/env python3
"""Botones en pantalla de peanuts en el celular (en horizontal), con esperas, y una captura reducida al final.
  abtn.py A:6 DRIGHT:1 ...      (celular: LS_ANDROID_SERIAL de config.env, o el que encuentre adb)
Las posiciones son proporciones de la pantalla (medidas en 2340x1080), así sirven en cualquier resolución."""
import os, re, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsconf  # noqa: E402

S = lsconf.get('LS_ANDROID_SERIAL')
REF_W, REF_H = 2340, 1080
P = {'A': (2229, 489), 'B': (2112, 603), 'X': (2112, 375), 'Y': (1995, 489), 'DUP': (180, 820), 'DDOWN': (180, 985),
     'DLEFT': (95, 900), 'DRIGHT': (265, 900), 'ZL': (108, 99), 'ZR': (2229, 99), 'PLUS': (1908, 99), 'MINUS': (430, 99),
     'L': (276, 96), 'R': (2061, 96),
     'JUEGO': (291, 735)}             # JUEGO: el primer juego de la lista de peanuts (lo abre)


def screen():
    out = subprocess.run(['adb', '-s', S, 'shell', 'wm', 'size'], capture_output=True, text=True).stdout
    sizes = re.findall(r'(\d+)x(\d+)', out)
    if not sizes:
        return REF_W, REF_H
    w, h = map(int, sizes[-1])
    return max(w, h), min(w, h)          # el juego corre en horizontal


if sys.argv[1:]:
    W, H = screen()
    for a in sys.argv[1:]:
        b, _, wait = a.partition(':')
        x, y = P[b]
        x, y = round(x * W / REF_W), round(y * H / REF_H)
        subprocess.run(['adb', '-s', S, 'shell', 'input', 'swipe', str(x), str(y), str(x), str(y), '150'])
        time.sleep(float(wait or 1))
subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)), 'android_peek.sh'), '1'], capture_output=True)
print(os.path.join(lsconf.get('LS_TMP'), 'ph_s.png'))
