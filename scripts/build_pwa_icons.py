#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate PWA icons for 一阶段考试复习 (run once; outputs to ./icons)."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "icons"
OUT.mkdir(exist_ok=True)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def make_icon(size, rounded=True, inset=1.0):
    s = 4
    S = size * s
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bg = hex_rgb("#0f302c")
    if rounded:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.24), fill=bg + (255,))
    else:
        d.rectangle([0, 0, S, S], fill=bg + (255,))

    # scale inner glyph around center (maskable icons need breathing room)
    def P(x, y):
        return (S / 2 + (x - 0.5) * S * inset, S / 2 + (y - 0.5) * S * inset)

    cream = hex_rgb("#f4f1e8") + (255,)
    amber = hex_rgb("#d98a2b") + (255,)
    # top bar
    d.rounded_rectangle([P(0.295, 0.225)[0], P(0.295, 0.225)[1], P(0.705, 0.305)[0], P(0.705, 0.305)[1]],
                        radius=int(S * 0.02 * inset), fill=cream)
    # book body
    d.rounded_rectangle([P(0.235, 0.305)[0], P(0.235, 0.305)[1], P(0.765, 0.79)[0], P(0.765, 0.79)[1]],
                        radius=int(S * 0.055 * inset), fill=cream)
    # plus
    d.rounded_rectangle([P(0.455, 0.405)[0], P(0.455, 0.405)[1], P(0.545, 0.69)[0], P(0.545, 0.69)[1]],
                        radius=int(S * 0.015 * inset), fill=amber)
    d.rounded_rectangle([P(0.375, 0.505)[0], P(0.375, 0.505)[1], P(0.625, 0.585)[0], P(0.625, 0.585)[1]],
                        radius=int(S * 0.015 * inset), fill=amber)
    return img.resize((size, size), Image.LANCZOS)


for size in (192, 512):
    make_icon(size, rounded=True, inset=1.0).save(OUT / f"icon-{size}.png", optimize=True)
for size in (192, 512):
    make_icon(size, rounded=False, inset=0.80).save(OUT / f"icon-maskable-{size}.png", optimize=True)
make_icon(180, rounded=False, inset=0.88).save(OUT / "apple-touch-icon.png", optimize=True)
print("ICONS BUILT", sorted(p.name for p in OUT.glob("*.png")))