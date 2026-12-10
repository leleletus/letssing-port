#!/usr/bin/env python3
"""Guion TAS para Lichii: tas_pc.py <carpeta tas> "seg:TECLAS seg:TECLAS ..."   (TECLAS = KEY_A o KEY_ZL;KEY_ZR)
   El emulador va unos 7 s detrás del reloj; los segundos son del juego (60 cuadros por segundo)."""
import sys
lines = []
for item in sys.argv[2].split():
    s, keys = item.split(':')
    f = int(float(s) * 60)
    lines.extend(f'{f + i} {keys} 0;0 0;0' for i in range(8))
lines.append(f'{900 * 60} NONE 0;0 0;0')
open(f'{sys.argv[1]}/script0-1.txt', 'w').write('\n'.join(sorted(lines, key=lambda l: int(l.split()[0]))) + '\n')
