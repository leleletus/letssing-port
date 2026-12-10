#!/usr/bin/env python3
"""Pulsa varios botones de la Switch A LA VEZ (sys-botbase): sw_combo.py ZL ZR [segundos=0.4]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from swbot import Bot  # noqa: E402

btns = [a for a in sys.argv[1:] if not a.replace('.', '').isdigit()]
secs = next((float(a) for a in sys.argv[1:] if a.replace('.', '').isdigit()), 0.4)
bot = Bot()
try:
    bot.hold(btns, int(secs * 1000))
finally:
    bot.close()
