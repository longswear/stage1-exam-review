# -*- coding: utf-8 -*-
"""Generate PWA icons for 一阶段考试复习 (book + medical plus badge)."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "icons"
OUT.mkdir(exist_ok=True)
S = 4096  # draw at 4x for antialiasing
TEAL = (15, 48, 44, 255)
CREAM = (244, 241, 232, 255)
ORANGE = (217, 138, 43, 255)

img = Image.new("RGBA", (S, S), TEAL)
d = ImageDraw.Draw(img)

def rr(box, radius, fill):
    x0, y0, x1, y1 = [int(v * S / 1024) for v in box]
    d.rounded_rectangle([x0, y0, x1, y1], radius=int(radius * S / 1024), fill=fill)

# book: top bar + cover
rr((320, 236, 704, 360), 48, CREAM)
rr((252, 352, 772, 808), 58, CREAM)
# inner subtle page block line
rr((312, 412, 712, 748), 36, (232, 226, 211, 255))
rr((336, 436, 688, 724), 26, CREAM)
# medical plus
rr((466, 434, 558, 730), 26, ORANGE)
rr((360, 536, 664, 628), 26, ORANGE)

master = img.resize((1024, 1024), Image.LANCZOS)
master.resize((512, 512), Image.LANCZOS).save(OUT / "icon-512.png")
master.resize((512, 512), Image.LANCZOS).save(OUT / "icon-maskable-512.png")
master.resize((192, 192), Image.LANCZOS).save(OUT / "icon-192.png")
master.resize((180, 180), Image.LANCZOS).save(OUT / "apple-touch-icon.png")
print("icons written to", OUT)