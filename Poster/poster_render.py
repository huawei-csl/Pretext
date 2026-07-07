#!/usr/bin/env python3
"""Render a viewable preview of the Pretext poster (PNG + PDF) from poster_spec.

LibreOffice is not installed here, so PPTX->PDF is not available and this is the
preview surface; the editable master is Pretext-poster.pptx (same geometry/copy),
built by build_pptx.py. Mirrors the RAG-Pull poster renderer.
"""
import os
import textwrap

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.image import imread
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
from matplotlib.textpath import TextToPath

import poster_spec as S

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda f: os.path.join(HERE, "assets", f)
P = S.PAL
FONT = "DejaVu Sans"
MONO = "DejaVu Sans Mono"
mpl.rcParams["font.family"] = FONT


def c(k):
    if k is None:
        return None
    return "#" + P[k] if k in P else k


fig = plt.figure(figsize=(S.W, S.H), dpi=150)
bg = fig.add_axes([0, 0, 1, 1])
bg.set_xlim(0, S.W)
bg.set_ylim(0, S.H)
bg.invert_yaxis()
bg.axis("off")
bg.set_facecolor(c("PAPER"))
fig.patch.set_facecolor(c("PAPER"))

# ------------------------------------------------------------------ helpers
_ttp = TextToPath()


def advance(s, fs, bold=False, face=FONT):
    """Advance width of a string in inches."""
    fp = FontProperties(family=face, weight="bold" if bold else "normal", size=fs)
    return _ttp.get_text_width_height_descent(s, fp, ismath=False)[0] / 72.0


def rect(x, y, w, h, fill, line=None, lw=1, round=True, z=2):
    style = "round,pad=0,rounding_size=0.14" if round else "square,pad=0"
    bg.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style,
                                fc=c(fill) if fill else "none",
                                ec=c(line) if line else "none", lw=lw, zorder=z))


def srect(x, y, w, h, fill, z=1):
    bg.add_patch(Rectangle((x, y), w, h, fc=c(fill), ec="none", zorder=z))


def wrap(s, w_in, fs, bold=False):
    adv = (0.56 if bold else 0.52) * fs / 72.0
    n = max(4, int(w_in / adv))
    return "\n".join(textwrap.wrap(s, n)) if s else s


def text(x, y, s, fs, color="INK", bold=False, italic=False, ha="left", va="top",
         face=FONT, wrapw=None, line=1.12, z=5):
    if wrapw:
        s = wrap(s, wrapw, fs, bold)
    bg.text(x, y, s, fontsize=fs, color=c(color), ha=ha, va=va, family=face,
            fontweight="bold" if bold else "normal",
            style="italic" if italic else "normal", linespacing=line, zorder=z)
    return s.count("\n") + 1


# style ids used by the rich-text runs in poster_spec:
#   0 = body ink, 1 = bold red highlight, 2 = bold ink
STYLES = {0: ("INK", False), 1: ("RED", True), 2: ("INK", True)}


def richtext(x, y, runs, fs, maxw, line=1.14, base_bold=False, z=5, face=FONT,
             draw=True):
    """Lay out mixed-style runs as wrapped lines. Returns the height in inches."""
    words = []
    for txt, sty in runs:
        parts = txt.split(" ")
        for k, wd in enumerate(parts):
            if wd:
                words.append([wd, sty, False])
            if k < len(parts) - 1 and words:
                words[-1][2] = True
    spc = advance("a a", fs, base_bold, face) - advance("aa", fs, base_bold, face)
    # keep a word and its trailing punctuation on one line
    units, u = [], []
    for wd, sty, sp in words:
        col, bold = STYLES[sty]
        u.append((wd, col, bold or base_bold, advance(wd, fs, bold or base_bold, face), sp))
        if sp:
            units.append(u)
            u = []
    if u:
        units.append(u)
    lines, cur, cw = [], [], 0.0
    for u in units:
        uw = sum(p[3] for p in u)
        if cur and cw + uw > maxw:
            lines.append(cur)
            cur, cw = [], 0.0
        cur.extend(u)
        cw += uw + spc
    if cur:
        lines.append(cur)
    lh = fs / 72.0 * line
    if not draw:
        return len(lines) * lh
    for li, ln in enumerate(lines):
        cx = x
        for wd, col, bold, w, sp in ln:
            text(cx, y + li * lh + lh * 0.78, wd, fs, color=col, bold=bold,
                 va="baseline", z=z, face=face)
            cx += w + (spc if sp else 0)
    return len(lines) * lh


def img(path, x, y, w, h, z=4):
    ax = fig.add_axes([x / S.W, 1 - (y + h) / S.H, w / S.W, h / S.H])
    ax.axis("off")
    arr = imread(path)
    if arr.ndim == 2:
        ax.imshow(arr, cmap="gray", vmin=0, vmax=1)
    else:
        ax.imshow(arr)
    ax.set_zorder(z)
    return ax


def img_fit(path, cx, y, max_w, max_h=None):
    """Place an image centred on cx, scaled to max_w (and capped at max_h).
    Returns its height."""
    from PIL import Image
    with Image.open(path) as im:
        ar = im.width / im.height
    w = max_w
    h = w / ar
    if max_h and h > max_h:
        h = max_h
        w = h * ar
    img(path, cx - w / 2, y, w, h)
    return h


def sec_head(x, y, n, title, accent="RED"):
    rect(x, y, 0.95, 0.95, accent, round=True)
    text(x + 0.475, y + 0.475, str(n), 40, color="WHITE", bold=True, ha="center",
         va="center")
    text(x + 1.15, y + 0.48, title, 34, color="INK", bold=True, va="center")
    return 0.95


def bubble(cx, cy, n, d=None, pt=None):
    d = d or S.BUBBLE_D
    bg.add_patch(Circle((cx, cy), d / 2, fc=c("WHITE"), ec=c("RED"),
                        lw=S.BUBBLE_LW, zorder=6))
    text(cx, cy, str(n), pt or S.BUBBLE_PT, color="RED", bold=True, ha="center",
         va="center", z=7)


def stat(x, y, w, h, big, label, accent):
    rect(x, y, w, h, "WHITE", "BOX")
    text(x + w / 2, y + 0.53, big, S.STAT_PT, color=accent, bold=True, ha="center",
         va="center")
    text(x + w / 2, y + 0.98, label, S.STAT_LABEL_PT, color="MUTE", bold=True,
         ha="center", va="top", line=1.2)


def caption(x, y, s, w, fs=15):
    n = text(x, y, s, fs, color="MUTE", italic=True, wrapw=w, line=1.18)
    return n * fs / 72.0 * 1.18


# ------------------------------------------------------------------- header
srect(0, 0, S.W, 0.16, "RED")
tx = 0.8
# title indented right of the left badge; byline stays at the left margin
text(S.TITLE_X, 1.05, S.TITLE_MARK, S.TITLE_PT, color="RED", bold=True, va="center")
text(S.TITLE_X + advance(S.TITLE_MARK, S.TITLE_PT, True), 1.05, S.TITLE_REST,
     S.TITLE_PT, color="INK", bold=True, va="center")
ax_ = tx
for name, mark in S.AUTHORS:
    text(ax_, 2.05, name, 25, color="INK", bold=True, va="center")
    w_ = advance(name, 25, True)
    text(ax_ + w_, 1.90, mark, 16, color="INK", va="center")
    ax_ += w_ + advance(mark, 16) + 0.55
text(tx, 2.60, S.AFFIL, 19, color="INK", va="center")

# project logo mark, left of the title, centred on the title line
img(A(S.LOGO_IMG), S.HDR_LOGO_X, S.HDR_LOGO_Y, S.HDR_LOGO_SZ, S.HDR_LOGO_SZ)
# NeurIPS venue logo, right-aligned in the header below the title
img_fit(A(S.NEURIPS_IMG), S.NEURIPS_CX, S.NEURIPS_Y, S.NEURIPS_W)

srect(0.7, 3.30, S.W - 1.4, 0.03, "LINE")

# ------------------------------------------------------------------- thesis
t = S.THESIS
rect(t["x"], t["y"], t["w"], t["h"], "PANEL2", "RED", lw=2.5)
sw, sg = S.STAT_W, S.STAT_GAP
sx0 = t["x"] + t["w"] - 0.3 - (4 * sw + 3 * sg)
sy = t["y"] + (t["h"] - S.STAT_H) / 2
_runs = [(S.THESIS_LEAD, 2), (S.THESIS_MARK, 1), (S.THESIS_TAIL, 2)]
_maxw = sx0 - t["x"] - 0.75
_h = richtext(0, 0, _runs, 30, _maxw, base_bold=True, draw=False)   # measure
richtext(t["x"] + 0.4, t["y"] + (t["h"] - _h) / 2, _runs, 30, _maxw, base_bold=True)
for i, (big, lab, acc) in enumerate(S.STATS):
    stat(sx0 + i * (sw + sg), sy, sw, S.STAT_H, big, lab, acc)

Lx, Rx, cw, pad = S.LX, S.RX, S.CW, S.PAD
cxL = Lx + pad + cw / 2
cxR = Rx + pad + cw / 2

# ============================================================== LEFT COLUMN
ly = S.COL_TOP

# --- 1 The Problem ---------------------------------------------------------
rect(Lx, ly, S.COL_W, S.H_PROBLEM, "WHITE", "BOX", lw=1.5)
y = ly + 0.35
sec_head(Lx + pad, y, 1, "The Problem")
y += 1.10
y += richtext(Lx + pad, y, [(S.PROBLEM_INTRO, 0)], 21, cw)

# hero figure left, bullets right
y += 0.12
hero_w = 4.45
hero_h = img_fit(A(S.HERO_IMG), Lx + pad + hero_w / 2, y, hero_w)
by = y + 0.05
bw = cw - hero_w - 0.45
for runs in S.PROBLEM_BULLETS:
    bg.add_patch(Circle((Lx + pad + hero_w + 0.45 + 0.09, by + 0.16), 0.075,
                        fc=c("RED"), ec="none", zorder=6))
    by += richtext(Lx + pad + hero_w + 0.45 + 0.33, by, runs, 19, bw - 0.33) + 0.30
y += hero_h + 0.10
y += caption(Lx + pad, y, S.HERO_CAP, hero_w) + 0.12

srect(Lx + pad, y, cw, 0.02, "LINE")
y += 0.18
text(Lx + pad, y, S.DEFENDER_HEAD, 24, color="INK", bold=True)
text(Lx + pad + advance(S.DEFENDER_HEAD, 24, True) + 0.25, y + 0.07,
     "· " + S.DEFENDER_SUB, 19, color="MUTE")
y += 0.45
y += img_fit(A(S.PIPE_IMG), cxL, y, 7.3) + 0.08
caption(Lx + pad, y, S.PIPE_CAP, cw)

ly += S.H_PROBLEM + S.GAP

# --- 2 The Attack ----------------------------------------------------------
rect(Lx, ly, S.COL_W, S.H_ATTACK, "WHITE", "BOX", lw=1.5)
y = ly + 0.35
sec_head(Lx + pad, y, 2, "The Attack")
y += 1.10
y += richtext(Lx + pad, y, S.ATTACK_INTRO, 21, cw) + 0.20

mw = (cw - 0.4) / 2
mh = 1.72
for i, (num, name, kicker, body) in enumerate(S.MODES):
    mx = Lx + pad + i * (mw + 0.4)
    rect(mx, y, mw, mh, "PANEL", "LINE", lw=1.2)
    bubble(mx + 0.48, y + 0.45, num)
    text(mx + 0.90, y + 0.45, name, 25, color="INK", bold=True, va="center")
    text(mx + 0.28, y + 0.80, kicker, 19, color="RED", bold=True)
    text(mx + 0.28, y + 1.08, body, 17, color="MUTE", wrapw=mw - 0.56, line=1.14)
y += mh + 0.24

y += img_fit(A(S.RUN_IMG), cxL, y, 6.8) + 0.08
y += caption(Lx + pad, y, S.RUN_CAP, cw) + 0.20
y += img_fit(A(S.GEN_IMG), cxL, y, 7.2) + 0.08
y += caption(Lx + pad, y, S.GEN_CAP, cw) + 0.24

text(Lx + pad, y, S.LEVER_HEAD, 24, color="INK", bold=True)
y += 0.52
lh = ly + S.H_ATTACK - 0.35 - y
rect(Lx + pad, y, cw, lh, "PANEL", "LINE", lw=1.2)
lev_w = cw * 0.47
ty = y + 0.26
for num, txt_ in S.LEVERS:
    bubble(Lx + pad + 0.26 + S.BUBBLE_D / 2, ty + 0.22, num, d=0.44, pt=21)
    ty += richtext(Lx + pad + 0.26 + 0.60, ty, [(txt_, 2)], 20, lev_w - 0.90) + 0.34
srect(Lx + pad + lev_w + 0.15, y + 0.22, 0.02, lh - 0.44, "LINE")
ex_x = Lx + pad + lev_w + 0.50
ex_w = cw - lev_w - 0.70
text(ex_x, y + 0.24, S.EXAMPLE_HEAD, 18, color="MUTE", bold=True)
ty = y + 0.68
for code, prose in S.EXAMPLES:
    chip_w = min(ex_w, advance(code, S.CODE_PT, face=MONO) + 0.34)
    rect(ex_x, ty, chip_w, 0.46, "PANEL2", None)
    text(ex_x + 0.17, ty + 0.23, code, S.CODE_PT, color="REDDK", va="center", face=MONO)
    text(ex_x + 0.06, ty + 0.60, "→ " + prose, 16, color="INK", va="top")
    ty += 1.04

# ============================================================= RIGHT COLUMN
ry = S.COL_TOP

# --- 3 Results -------------------------------------------------------------
rect(Rx, ry, S.COL_W, S.H_RESULTS, "WHITE", "BOX", lw=1.5)
y = ry + 0.35
sec_head(Rx + pad, y, 3, "Results")
y += 1.25
y += img_fit(A(S.ASR_IMG), cxR, y, 9.9) + 0.12
y += caption(Rx + pad, y, S.ASR_CAP, cw) + 0.28
text(Rx + pad, y, S.RESULTS_HEAD, 24, color="INK", bold=True)
y += 0.56
for head, body in S.RESULTS_POINTS:
    srect(Rx + pad, y + 0.10, 0.17, 0.17, "RED", z=6)
    text(Rx + pad + 0.36, y, head, 20, color="INK", bold=True)
    y += 0.36
    y += richtext(Rx + pad + 0.36, y, [(body, 0)], 18, cw - 0.36) + 0.22

ry += S.H_RESULTS + S.GAP

# --- 4 Defense -------------------------------------------------------------
rect(Rx, ry, S.COL_W, S.H_DEFENSE, "WHITE", "BOX", lw=1.5)
y = ry + 0.35
sec_head(Rx + pad, y, 4, "Defense")
y += 1.25
y += img_fit(A(S.FP_IMG), cxR, y, 5.8) + 0.10
y += caption(Rx + pad, y, S.FP_CAP, cw) + 0.26

_h = richtext(0, 0, S.DEFENSE_BOX, 20, cw - 0.56, draw=False)
rect(Rx + pad, y, cw, _h + 0.52, "PANEL2", "RED", lw=1.8)
richtext(Rx + pad + 0.28, y + 0.26, S.DEFENSE_BOX, 20, cw - 0.56)
y += _h + 0.52 + 0.20

text(Rx + pad, y, S.FUTURE_HEAD, 24, color="INK", bold=True)
y += 0.46
_fr = [(S.FUTURE_TEXT[0], 0), (S.FUTURE_TEXT[1], 1), (S.FUTURE_TEXT[2], 0)]
richtext(Rx + pad, y, _fr, 19, cw)

ry += S.H_DEFENSE + S.GAP

# --- Takeaway --------------------------------------------------------------
rect(Rx, ry, S.COL_W, S.H_TAKE, "WHITE", "RED", lw=2.5)
y = ry + 0.35
text(Rx + pad, y, S.TAKE_HEAD, 32, color="RED", bold=True)
y += 0.68
richtext(Rx + pad, y, S.TAKE_BODY, 21, S.TAKE_TEXT_W)

qy = ry + 0.45
# both QR codes side by side: paper then code, right-aligned in the box
code_x = Rx + S.COL_W - pad - S.QR_SZ
paper_x = code_x - S.QR_GAP - S.QR_SZ
for qx, img_name, label, url in (
        (paper_x, S.QR_PAPER_IMG, S.QR_PAPER_LABEL, S.PAPER_URL),
        (code_x, S.QR_CODE_IMG, S.QR_CODE_LABEL, S.CODE_URL)):
    img(A(img_name), qx, qy, S.QR_SZ, S.QR_SZ)
    text(qx + S.QR_SZ / 2, qy + S.QR_SZ + 0.12, label, 18, color="INK",
         bold=True, ha="center")
    text(qx + S.QR_SZ / 2, qy + S.QR_SZ + 0.42, url, S.CODE_URL_PT,
         color="MUTE", ha="center")

ry_refs = ry + S.H_TAKE - 0.35 - len(S.REFS) * 0.215
for i, r in enumerate(S.REFS):
    text(Rx + pad, ry_refs + i * 0.215, r, 11.5, color="MUTE")

# ------------------------------------------------------------------- output
png = os.path.join(HERE, "Pretext-poster-preview.png")
pdf = os.path.join(HERE, "Pretext-poster-preview.pdf")
fig.savefig(png, dpi=150, facecolor=c("PAPER"))
fig.savefig(pdf, facecolor=c("PAPER"))
print("wrote", png)
print("wrote", pdf)
