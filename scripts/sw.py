#!/usr/bin/env python3
"""Botones de la Switch por Wi-Fi (sys-botbase) con esperas, y una captura al final.
  sw.py BOTON[:segundos] ...    p. ej.  sw.py PLUS:3 HOME:2.5 X:1.5 A:3     (captura en $LS_TMP/sw.jpg)
  sw.py hold:BOTON:segundos     mantiene un botón (saltar el final: hold:ZR:2)"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lsconf  # noqa: E402
from swbot import Bot  # noqa: E402

SHOT = os.path.join(lsconf.get('LS_TMP'), 'sw.jpg')
os.makedirs(os.path.dirname(SHOT), exist_ok=True)
bot = Bot()
try:
    for a in sys.argv[1:]:
        p = a.split(':')
        if p[0] == 'hold':
            bot.hold([p[1]], int(float(p[2]) * 1000)); time.sleep(0.3)
            continue
        bot.click(p[0])
        time.sleep(float(p[1]) if len(p) > 1 else 1.0)
    bot.shot(SHOT)
finally:
    bot.close()
print(SHOT)
