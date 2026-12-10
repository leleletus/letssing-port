#!/bin/bash
# Abre el constructor de Let's Sing 2026 (interfaz gráfica). Ver docs/CONSTRUCTOR.md.
#   ./constructor.sh             interfaz
#   ./constructor.sh --revisar   qué le falta a este equipo para cada destino
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Falta Python 3"; exit 1; }
python3 -c 'import tkinter' 2>/dev/null || [ "${1:-}" = --revisar ] || [ "${1:-}" = --cli ] || {
  echo "Falta Tkinter para la interfaz (Arch: pacman -S tk; Debian/Ubuntu: apt install python3-tk; Fedora: dnf install python3-tkinter)"; exit 1; }
[ -f mods/skip_intro/build.sh ] || git submodule update --init mods/skip_intro
exec python3 builder/letssing_builder.py "$@"
