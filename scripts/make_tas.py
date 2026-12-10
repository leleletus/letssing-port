#!/usr/bin/env python3
# Guion de botones (TAS) para pruebas sin nadie: pulsa A cada pocos segundos desde el título hasta la selección de jugadores.
# Uso: make_tas.py <carpeta tas de Lichii>   (lo lee eden-cli con EDEN_TAS_AUTOSTART=1)
import sys
secs = list(range(25, 91, 8)) + list(range(100, 171, 5))
lines = [f'{f} KEY_A 0;0 0;0' for s in secs for f in range(s * 60, s * 60 + 6)]
lines.append(f'{180 * 60} NONE 0;0 0;0')
open(f'{sys.argv[1]}/script0-1.txt', 'w').write('\n'.join(lines) + '\n')
