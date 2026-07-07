#!/usr/bin/env python3
"""Build the editable Pretext poster (PPTX) from poster_spec.

Same geometry and copy as poster_render.py, so the preview and the editable
master cannot drift. RAG-Pull builds its PPTX with pptxgenjs; we use python-pptx
instead because it is already in the project venv and needs no node_modules.

Every element is a native PowerPoint shape or text box: open the result and edit
it directly. Only the figures are images.
"""
import os

from PIL import Image
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextToPath
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

import poster_spec as S

HERE = os.path.dirname(os.path.abspath(__file__))
A = lambda f: os.path.join(HERE, "assets", f)
OUT = os.path.join(HERE, "Pretext-poster.pptx")

FONT = "Arial"
MONO = "Courier New"
# measurement font: the preview renders in DejaVu Sans, close enough to Arial
# for deciding where the next element starts.
_ttp = TextToPath()


def rgb(key):
    return RGBColor.from_string(S.PAL[key] if key in S.PAL else key.lstrip("#"))


def advance(s, fs, bold=False, face="DejaVu Sans"):
    fp = FontProperties(family=face, weight="bold" if bold else "normal", size=fs)
    return _ttp.get_text_width_height_descent(s, fp, ismath=False)[0] / 72.0


prs = Presentation()
prs.slide_width = Emu(int(round(S.W * 914400)))
prs.slide_height = Emu(int(round(S.H * 914400)))
slide = prs.slides.add_slide(prs.slide_layouts[6])
slide.background.fill.solid()
slide.background.fill.fore_color.rgb = rgb("PAPER")

# style ids shared with poster_spec: 0 = body ink, 1 = bold red, 2 = bold ink
STYLES = {0: ("INK", False), 1: ("RED", True), 2: ("INK", True)}


# ------------------------------------------------------------------ shapes
def rrect(x, y, w, h, fill, line=None, lw=1.0, radius=0.055, sharp=False):
    shape = MSO_SHAPE.RECTANGLE if sharp else MSO_SHAPE.ROUNDED_RECTANGLE
    sp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        sp.fill.solid()
        sp.fill.fore_color.rgb = rgb(fill)
    else:
        sp.fill.background()
    if line:
        sp.line.color.rgb = rgb(line)
        sp.line.width = Pt(lw)
    else:
        sp.line.fill.background()
    if not sharp:
        try:
            sp.adjustments[0] = radius
        except Exception:
            pass
    sp.shadow.inherit = False
    sp.text_frame.word_wrap = True
    return sp


def oval(cx, cy, d, fill, line=None, lw=1.0):
    sp = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - d / 2), Inches(cy - d / 2),
                                Inches(d), Inches(d))
    sp.fill.solid()
    sp.fill.fore_color.rgb = rgb(fill)
    if line:
        sp.line.color.rgb = rgb(line)
        sp.line.width = Pt(lw)
    else:
        sp.line.fill.background()
    sp.shadow.inherit = False
    return sp


def tbox(x, y, w, h):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    return tb, tf


def style_run(r, fs, color, bold=False, italic=False, face=FONT):
    f = r.font
    f.size = Pt(fs)
    f.bold = bold
    f.italic = italic
    f.name = face
    f.color.rgb = rgb(color)


def wrap_lines(s, w_in, fs, bold=False):
    """How many lines PowerPoint will need. Mirrors the preview's estimate."""
    import textwrap
    adv = (0.56 if bold else 0.52) * fs / 72.0
    n = max(4, int(w_in / adv))
    return max(1, len(textwrap.wrap(s, n)) or 1)


def put_text(x, y, w, s, fs, color="INK", bold=False, italic=False,
             align=PP_ALIGN.LEFT, line=1.14, face=FONT, anchor=None):
    nl = wrap_lines(s, w, fs, bold)
    h = nl * fs / 72.0 * line + 0.06
    tb, tf = tbox(x, y, w, h)
    if anchor:
        tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line
    style_run(p.add_run(), fs, color, bold, italic, face)
    p.runs[0].text = s
    return nl * fs / 72.0 * line


def put_runs(x, y, w, runs, fs, line=1.14, base_bold=False, align=PP_ALIGN.LEFT):
    """Mixed-style runs in one auto-wrapping paragraph. Returns its height."""
    plain = "".join(t for t, _ in runs)
    nl = wrap_lines(plain, w, fs, base_bold)
    h = nl * fs / 72.0 * line + 0.06
    tb, tf = tbox(x, y, w, h)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line
    for txt, sty in runs:
        col, bold = STYLES[sty]
        r = p.add_run()
        r.text = txt
        style_run(r, fs, col, bold or base_bold)
    return nl * fs / 72.0 * line


def pic(path, x, y, w, h):
    return slide.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))


def pic_fit(path, cx, y, max_w, max_h=None):
    with Image.open(path) as im:
        ar = im.width / im.height
    w = max_w
    h = w / ar
    if max_h and h > max_h:
        h, w = max_h, max_h * ar
    pic(path, cx - w / 2, y, w, h)
    return h


def sec_head(x, y, n, title):
    rrect(x, y, 0.95, 0.95, "RED", radius=0.14)
    tb, tf = tbox(x, y + 0.14, 0.95, 0.7)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    style_run(p.add_run(), 40, "WHITE", bold=True)
    p.runs[0].text = str(n)
    put_text(x + 1.15, y + 0.17, 6.0, title, 34, bold=True)
    return 0.95


def bubble(cx, cy, n, d=None, pt=None):
    d = d or S.BUBBLE_D
    oval(cx, cy, d, "WHITE", "RED", S.BUBBLE_LW)
    tb, tf = tbox(cx - d / 2, cy - d / 2 + 0.02, d, d)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    style_run(p.add_run(), pt or S.BUBBLE_PT, "RED", bold=True)
    p.runs[0].text = str(n)


def stat(x, y, w, h, big, label, accent):
    rrect(x, y, w, h, "WHITE", "BOX")
    tb, tf = tbox(x, y + 0.22, w, 0.62)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    style_run(p.add_run(), S.STAT_PT, accent, bold=True)
    p.runs[0].text = big
    tb, tf = tbox(x + 0.1, y + 0.98, w - 0.2, h - 1.0)
    for i, ln in enumerate(label.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        p.line_spacing = 1.2
        style_run(p.add_run(), S.STAT_LABEL_PT, "MUTE", bold=True)
        p.runs[0].text = ln


def caption(x, y, w, s, fs=15):
    return put_text(x, y, w, s, fs, color="MUTE", italic=True, line=1.18)


# ------------------------------------------------------------------ header
rrect(0, 0, S.W, 0.16, "RED", sharp=True)
tb, tf = tbox(S.TITLE_X, 0.62, S.HDR_QR_X - S.TITLE_X, 0.9)   # right of the left badge
p = tf.paragraphs[0]
style_run(p.add_run(), S.TITLE_PT, "RED", bold=True)
p.runs[0].text = S.TITLE_MARK
style_run(p.add_run(), S.TITLE_PT, "INK", bold=True)
p.runs[1].text = S.TITLE_REST

tb, tf = tbox(0.8, 1.78, S.W - 1.6, 0.55)
p = tf.paragraphs[0]
for i, (name, mark) in enumerate(S.AUTHORS):
    r = p.add_run()
    r.text = ("" if i == 0 else "      ") + name
    style_run(r, 25, "INK", bold=True)
    r = p.add_run()
    r.text = mark
    style_run(r, 16, "INK", bold=True)
    r.font._rPr.set("baseline", "30000")       # superscript
put_text(0.8, 2.42, S.W - 1.6, S.AFFIL, 19)

# project logo mark, left of the title, centred on the title line
pic(A(S.LOGO_IMG), S.HDR_LOGO_X, S.HDR_LOGO_Y, S.HDR_LOGO_SZ, S.HDR_LOGO_SZ)
# NeurIPS venue logo, right-aligned in the header below the title
pic_fit(A(S.NEURIPS_IMG), S.NEURIPS_CX, S.NEURIPS_Y, S.NEURIPS_W)

rrect(0.7, 3.30, S.W - 1.4, 0.03, "LINE", sharp=True)

# ------------------------------------------------------------------ thesis
t = S.THESIS
rrect(t["x"], t["y"], t["w"], t["h"], "PANEL2", "RED", lw=2.5)
sw, sg = S.STAT_W, S.STAT_GAP
sx0 = t["x"] + t["w"] - 0.3 - (4 * sw + 3 * sg)
sy = t["y"] + (t["h"] - S.STAT_H) / 2
_runs = [(S.THESIS_LEAD, 2), (S.THESIS_MARK, 1), (S.THESIS_TAIL, 2)]
_maxw = sx0 - t["x"] - 0.75
_nl = wrap_lines("".join(x for x, _ in _runs), _maxw, 30, True)
_h = _nl * 30 / 72.0 * 1.14
put_runs(t["x"] + 0.4, t["y"] + (t["h"] - _h) / 2, _maxw, _runs, 30, base_bold=True)
for i, (big, lab, acc) in enumerate(S.STATS):
    stat(sx0 + i * (sw + sg), sy, sw, S.STAT_H, big, lab, acc)

Lx, Rx, cw, pad = S.LX, S.RX, S.CW, S.PAD
cxL = Lx + pad + cw / 2
cxR = Rx + pad + cw / 2

# ============================================================== LEFT COLUMN
ly = S.COL_TOP

# --- 1 The Problem ---------------------------------------------------------
rrect(Lx, ly, S.COL_W, S.H_PROBLEM, "WHITE", "BOX", lw=1.5)
y = ly + 0.35
sec_head(Lx + pad, y, 1, "The Problem")
y += 1.10
y += put_runs(Lx + pad, y, cw, [(S.PROBLEM_INTRO, 0)], 21)

y += 0.12
hero_w = 4.45
hero_h = pic_fit(A(S.HERO_IMG), Lx + pad + hero_w / 2, y, hero_w)
by = y + 0.05
bx = Lx + pad + hero_w + 0.45
bw = cw - hero_w - 0.45
for runs in S.PROBLEM_BULLETS:
    oval(bx + 0.09, by + 0.16, 0.15, "RED")
    by += put_runs(bx + 0.33, by, bw - 0.33, runs, 19) + 0.30
y += hero_h + 0.10
y += caption(Lx + pad, y, hero_w, S.HERO_CAP) + 0.12

rrect(Lx + pad, y, cw, 0.02, "LINE", sharp=True)
y += 0.18
put_text(Lx + pad, y, 6.0, S.DEFENDER_HEAD, 24, bold=True)
put_text(Lx + pad + advance(S.DEFENDER_HEAD, 24, True) + 0.25, y + 0.07, 4.0,
         "· " + S.DEFENDER_SUB, 19, color="MUTE")
y += 0.45
y += pic_fit(A(S.PIPE_IMG), cxL, y, 7.3) + 0.08
caption(Lx + pad, y, cw, S.PIPE_CAP)

ly += S.H_PROBLEM + S.GAP

# --- 2 The Attack ----------------------------------------------------------
rrect(Lx, ly, S.COL_W, S.H_ATTACK, "WHITE", "BOX", lw=1.5)
y = ly + 0.35
sec_head(Lx + pad, y, 2, "The Attack")
y += 1.10
y += put_runs(Lx + pad, y, cw, S.ATTACK_INTRO, 21) + 0.20

mw = (cw - 0.4) / 2
mh = 1.72
for i, (num, name, kicker, body) in enumerate(S.MODES):
    mx = Lx + pad + i * (mw + 0.4)
    rrect(mx, y, mw, mh, "PANEL", "LINE", lw=1.2)
    bubble(mx + 0.48, y + 0.45, num)
    put_text(mx + 0.90, y + 0.20, mw - 1.0, name, 25, bold=True)
    put_text(mx + 0.28, y + 0.80, mw - 0.56, kicker, 19, color="RED", bold=True)
    put_text(mx + 0.28, y + 1.08, mw - 0.56, body, 17, color="MUTE")
y += mh + 0.24

y += pic_fit(A(S.RUN_IMG), cxL, y, 6.8) + 0.08
y += caption(Lx + pad, y, cw, S.RUN_CAP) + 0.20
y += pic_fit(A(S.GEN_IMG), cxL, y, 7.2) + 0.08
y += caption(Lx + pad, y, cw, S.GEN_CAP) + 0.24

put_text(Lx + pad, y, 6.0, S.LEVER_HEAD, 24, bold=True)
y += 0.52
lh = ly + S.H_ATTACK - 0.35 - y
rrect(Lx + pad, y, cw, lh, "PANEL", "LINE", lw=1.2)
lev_w = cw * 0.47
ty = y + 0.26
for num, txt_ in S.LEVERS:
    bubble(Lx + pad + 0.26 + 0.22, ty + 0.22, num, d=0.44, pt=21)
    ty += put_runs(Lx + pad + 0.86, ty, lev_w - 0.90, [(txt_, 2)], 20) + 0.34
rrect(Lx + pad + lev_w + 0.15, y + 0.22, 0.02, lh - 0.44, "LINE", sharp=True)
ex_x = Lx + pad + lev_w + 0.50
ex_w = cw - lev_w - 0.70
put_text(ex_x, y + 0.24, ex_w, S.EXAMPLE_HEAD, 18, color="MUTE", bold=True)
ty = y + 0.68
for code, prose in S.EXAMPLES:
    chip_w = min(ex_w, advance(code, S.CODE_PT, face="DejaVu Sans Mono") + 0.40)
    rrect(ex_x, ty, chip_w, 0.46, "PANEL2", radius=0.12)
    tb, tf = tbox(ex_x + 0.17, ty + 0.06, chip_w - 0.2, 0.34)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    style_run(p.add_run(), S.CODE_PT, "REDDK", face=MONO)
    p.runs[0].text = code
    put_text(ex_x + 0.06, ty + 0.60, ex_w, "→ " + prose, 16)
    ty += 1.04

# ============================================================= RIGHT COLUMN
ry = S.COL_TOP

# --- 3 Results -------------------------------------------------------------
rrect(Rx, ry, S.COL_W, S.H_RESULTS, "WHITE", "BOX", lw=1.5)
y = ry + 0.35
sec_head(Rx + pad, y, 3, "Results")
y += 1.25
y += pic_fit(A(S.ASR_IMG), cxR, y, 9.9) + 0.12
y += caption(Rx + pad, y, cw, S.ASR_CAP) + 0.28
put_text(Rx + pad, y, 7.0, S.RESULTS_HEAD, 24, bold=True)
y += 0.56
for head, body in S.RESULTS_POINTS:
    rrect(Rx + pad, y + 0.10, 0.17, 0.17, "RED", sharp=True)
    put_text(Rx + pad + 0.36, y, cw - 0.36, head, 20, bold=True)
    y += 0.36
    y += put_runs(Rx + pad + 0.36, y, cw - 0.36, [(body, 0)], 18) + 0.22

ry += S.H_RESULTS + S.GAP

# --- 4 Defense -------------------------------------------------------------
rrect(Rx, ry, S.COL_W, S.H_DEFENSE, "WHITE", "BOX", lw=1.5)
y = ry + 0.35
sec_head(Rx + pad, y, 4, "Defense")
y += 1.25
y += pic_fit(A(S.FP_IMG), cxR, y, 5.8) + 0.10
y += caption(Rx + pad, y, cw, S.FP_CAP) + 0.26

_plain = "".join(x for x, _ in S.DEFENSE_BOX)
_nl = wrap_lines(_plain, cw - 0.56, 20)
_h = _nl * 20 / 72.0 * 1.14
rrect(Rx + pad, y, cw, _h + 0.52, "PANEL2", "RED", lw=1.8)
put_runs(Rx + pad + 0.28, y + 0.26, cw - 0.56, S.DEFENSE_BOX, 20)
y += _h + 0.52 + 0.20

put_text(Rx + pad, y, 7.0, S.FUTURE_HEAD, 24, bold=True)
y += 0.46
put_runs(Rx + pad, y, cw,
         [(S.FUTURE_TEXT[0], 0), (S.FUTURE_TEXT[1], 1), (S.FUTURE_TEXT[2], 0)], 19)

ry += S.H_DEFENSE + S.GAP

# --- Takeaway --------------------------------------------------------------
rrect(Rx, ry, S.COL_W, S.H_TAKE, "WHITE", "RED", lw=2.5)
y = ry + 0.35
put_text(Rx + pad, y, 5.0, S.TAKE_HEAD, 32, color="RED", bold=True)
y += 0.68
put_runs(Rx + pad, y, S.TAKE_TEXT_W, S.TAKE_BODY, 21)

qy = ry + 0.45
# both QR codes side by side: paper then code, right-aligned in the box
code_x = Rx + S.COL_W - pad - S.QR_SZ
paper_x = code_x - S.QR_GAP - S.QR_SZ
for qx, img_name, label, url in (
        (paper_x, S.QR_PAPER_IMG, S.QR_PAPER_LABEL, S.PAPER_URL),
        (code_x, S.QR_CODE_IMG, S.QR_CODE_LABEL, S.CODE_URL)):
    pic(A(img_name), qx, qy, S.QR_SZ, S.QR_SZ)
    put_text(qx, qy + S.QR_SZ + 0.12, S.QR_SZ, label, 18, bold=True,
             align=PP_ALIGN.CENTER)
    put_text(qx - 0.4, qy + S.QR_SZ + 0.44, S.QR_SZ + 0.8, url, S.CODE_URL_PT,
             color="MUTE", align=PP_ALIGN.CENTER)

ry_refs = ry + S.H_TAKE - 0.35 - len(S.REFS) * 0.215
tb, tf = tbox(Rx + pad, ry_refs, S.TAKE_TEXT_W + 0.4, len(S.REFS) * 0.215 + 0.1)
for i, r in enumerate(S.REFS):
    p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    p.line_spacing = 1.25
    style_run(p.add_run(), 11.5, "MUTE")
    p.runs[0].text = r

prs.save(OUT)
print("wrote", OUT)
print(f"slide {prs.slide_width / 914400:.4f} x {prs.slide_height / 914400:.4f} in"
      f"  ({prs.slide_width / 914400 * 2.54:.1f} x {prs.slide_height / 914400 * 2.54:.1f} cm)")
print(f"shapes: {len(slide.shapes)}")
