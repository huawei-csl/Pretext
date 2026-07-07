#!/usr/bin/env python3
"""Render the Pretext logo mark -> assets/logo_mark.png.

A red rounded-square app-icon holding the project glyph in white: a detector
shield with two chevrons punching through it (the payload slipping past the
scan). Same mark the README uses, redrawn as a solid square badge so it reads
at poster scale — it sits top-right in the header and in the centre of each QR.

Transparent outside the rounded square, so it drops cleanly onto the white page
or onto a QR (make_qr.py adds a small white backing there).

Needs matplotlib. Override colour/size with MARK_RED / MARK_PX.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, PathPatch
from matplotlib.path import Path

import poster_spec as S

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")

RED = "#" + os.environ.get("MARK_RED", S.PAL["RED"])
PX = int(os.environ.get("MARK_PX", "600"))


# SVG shield coords (viewBox space) -> normalised 0..1 square, centred, y-flipped.
def _t(x, y):
    return (0.14 + (x - 18) / 68 * 0.72, 0.86 - (y - 15) / 83 * 0.72)


def _shield():
    v = [_t(52, 15), _t(86, 27), _t(86, 55),
         _t(86, 78), _t(70, 92), _t(52, 98),      # curve 1 (2 ctrl + end)
         _t(34, 92), _t(18, 78), _t(18, 55),      # curve 2 (2 ctrl + end)
         _t(18, 27), (0, 0)]
    c = [Path.MOVETO, Path.LINETO, Path.LINETO,
         Path.CURVE4, Path.CURVE4, Path.CURVE4,
         Path.CURVE4, Path.CURVE4, Path.CURVE4,
         Path.LINETO, Path.CLOSEPOLY]
    return Path(v, c)


def _chevron(x0):
    return Path([_t(x0, 41), _t(x0 + 17, 55), _t(x0, 69)],
                [Path.MOVETO, Path.LINETO, Path.LINETO])


def main():
    os.makedirs(ASSETS, exist_ok=True)
    fig = plt.figure(figsize=(PX / 100, PX / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    ax.set_aspect("equal")

    ax.add_patch(FancyBboxPatch(
        (0.08, 0.08), 0.84, 0.84,
        boxstyle="round,pad=0,rounding_size=0.15",
        linewidth=0, facecolor=RED, mutation_aspect=1))
    ax.add_patch(PathPatch(_shield(), fill=False, edgecolor="white",
                           linewidth=PX * 0.030, joinstyle="round",
                           capstyle="round"))
    for x0 in (39, 58):
        ax.add_patch(PathPatch(_chevron(x0), fill=False, edgecolor="white",
                               linewidth=PX * 0.038, joinstyle="round",
                               capstyle="round"))

    path = os.path.join(ASSETS, "logo_mark.png")
    fig.savefig(path, transparent=True)
    plt.close(fig)
    print(f"logo_mark.png  {PX}x{PX} px  -> {path}")


if __name__ == "__main__":
    sys.exit(main())
