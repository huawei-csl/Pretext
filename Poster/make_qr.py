#!/usr/bin/env python3
"""Generate the poster's two QR codes from the URLs in poster_spec.py.

Generating them here instead of committing fixed images means the printed link
and the code behind it cannot disagree: change the URL in the spec, rebuild,
and both the label and the QR follow.

Branded in the RAG-Pull style: the three finder patterns (the big corner
"alignment blocks") are red instead of black, and the Pretext logo mark sits in
the centre. Error correction is "h" (~30%), which covers the centre logo with
margin to spare so the code still scans.

Needs segno and pillow (and assets/logo_mark.png from make_logo.py).
"""
import os
import sys

import segno
from PIL import Image, ImageDraw

import poster_spec as S

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

JOBS = [(S.PAPER_LINK, S.QR_PAPER_IMG), (S.CODE_LINK, S.QR_CODE_IMG)]
SCALE = int(os.environ.get("QR_SCALE", "20"))   # px per module
BORDER = 3                                       # quiet zone, in modules
RED = (0xCE, 0x0E, 0x2D)
BLACK = (0x00, 0x00, 0x00)
WHITE = (0xFF, 0xFF, 0xFF)
LOGO_FRAC = 0.26        # logo width as a fraction of the symbol (sans quiet zone)


def _in_finder(r, c, n):
    """True if module (r, c) belongs to one of the three finder patterns."""
    return ((r < 7 and c < 7)              # top-left
            or (r < 7 and c >= n - 7)      # top-right
            or (r >= n - 7 and c < 7))     # bottom-left


def _finder(draw, r0, c0):
    """Draw one rounded-red finder pattern with top-left module at (r0, c0):
    a red rounded ring (7x7), white gap (5x5), red rounded centre (3x3)."""
    def box(inset, rad_f):
        x0 = (c0 + BORDER + inset) * SCALE
        y0 = (r0 + BORDER + inset) * SCALE
        side = (7 - 2 * inset) * SCALE
        draw.rounded_rectangle([x0, y0, x0 + side, y0 + side],
                               radius=int(side * rad_f), fill=_c)
    _c = RED
    box(0, 0.28)
    _c = WHITE
    box(1, 0.30)
    _c = RED
    box(2, 0.34)


def render(data, path):
    qr = segno.make(data, error="h")
    matrix = [list(row) for row in qr.matrix]
    n = len(matrix)
    size = (n + 2 * BORDER) * SCALE
    img = Image.new("RGB", (size, size), WHITE)
    draw = ImageDraw.Draw(img)

    # data modules as rounded dots (RAG-Pull style); finders drawn separately.
    dot = int(SCALE * 0.95)
    off = (SCALE - dot) // 2
    for r in range(n):
        for c in range(n):
            if not matrix[r][c] or _in_finder(r, c, n):
                continue
            x0 = (c + BORDER) * SCALE + off
            y0 = (r + BORDER) * SCALE + off
            draw.ellipse([x0, y0, x0 + dot, y0 + dot], fill=BLACK)

    for r0, c0 in ((0, 0), (0, n - 7), (n - 7, 0)):
        _finder(draw, r0, c0)

    # centre logo: a white rounded backing (clears the modules under it) with
    # the mark on top, both centred.
    logo_w = int(n * LOGO_FRAC) * SCALE
    pad = SCALE                       # white gap around the mark, 1 module
    back = logo_w + 2 * pad
    cx = (size - back) // 2
    rad = int(back * 0.22)
    draw.rounded_rectangle([cx, cx, cx + back, cx + back], radius=rad, fill=WHITE)

    mark = Image.open(os.path.join(ASSETS, "logo_mark.png")).convert("RGBA")
    mark = mark.resize((logo_w, logo_w), Image.LANCZOS)
    img.paste(mark, ((size - logo_w) // 2, (size - logo_w) // 2), mark)

    img.save(path)
    return n, size


def main():
    os.makedirs(ASSETS, exist_ok=True)
    for data, name in JOBS:
        path = os.path.join(ASSETS, name)
        n, px = render(data, path)
        print(f"{name}  {px}x{px} px  {n} modules  -> {data}")


if __name__ == "__main__":
    sys.exit(main())
