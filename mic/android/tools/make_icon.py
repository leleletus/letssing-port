#!/usr/bin/env python3
"""Dibuja el icono de CantaMic (micrófono blanco con ondas sobre degradado violeta-rosa) en todas las densidades."""
import os
from PIL import Image, ImageDraw

S = 768
base = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'res')


def gradient():
    top, bottom = (110, 52, 230), (255, 70, 160)
    g = Image.new('RGB', (S, S))
    d = ImageDraw.Draw(g)
    for y in range(S):
        t = y / (S - 1)
        d.line([(0, y), (S, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return g


def draw():
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    mask = Image.new('L', (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=S * 0.23, fill=255)
    img.paste(gradient(), (0, 0), mask)
    d = ImageDraw.Draw(img)
    w = (255, 255, 255, 255)
    cx = S // 2
    # cápsula del micrófono
    d.rounded_rectangle([cx - 92, 150, cx + 92, 430], radius=92, fill=w)
    # rejilla
    for y in (220, 270, 320):
        d.line([(cx - 60, y), (cx + 60, y)], fill=(170, 80, 220, 255), width=14)
    # horquilla
    d.arc([cx - 150, 250, cx + 150, 520], start=0, end=180, fill=w, width=30)
    d.line([(cx, 520), (cx, 600)], fill=w, width=30)
    d.rounded_rectangle([cx - 95, 590, cx + 95, 625], radius=17, fill=w)
    # ondas
    for r, a in ((215, 255), (285, 170)):
        d.arc([cx - r, 290 - r, cx + r, 290 + r], start=-40, end=40, fill=(255, 255, 255, a), width=22)
        d.arc([cx - r, 290 - r, cx + r, 290 + r], start=140, end=220, fill=(255, 255, 255, a), width=22)
    return img


img = draw()
for name, px in (('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)):
    out = os.path.join(base, f'mipmap-{name}')
    os.makedirs(out, exist_ok=True)
    img.resize((px, px), Image.LANCZOS).save(os.path.join(out, 'ic_launcher.png'))
img.resize((512, 512), Image.LANCZOS).save(os.path.join(base, '..', 'icon_512.png'))
print('iconos listos')
