"""Rasterize the paper's vector result figures into assets/ for the poster.

The two result charts are taken straight from the camera-ready figures of the
paper (vector PDF), so the poster cannot drift from the paper and the per-model
colours stay identical. Point FIGDIR at the directory holding them:

    FIGDIR=/path/to/paper/figures python make_charts.py
"""
import os, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
FIGDIR = os.environ.get("FIGDIR")
DPI = int(os.environ.get("CHART_DPI", "400"))

JOBS = [("asr_overgen.pdf", "chart_asr.png"), ("fp_overgen.pdf", "chart_fp.png")]


def trim(path, pad=12):
    """Crop the uniform white border, then add a small even margin back."""
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    from PIL import ImageChops
    box = ImageChops.difference(im, bg).getbbox()
    if box:
        im = im.crop(box)
    out = Image.new("RGB", (im.width + 2 * pad, im.height + 2 * pad), (255, 255, 255))
    out.paste(im, (pad, pad))
    out.save(path)
    return out.size


def main():
    if not FIGDIR:
        sys.exit("set FIGDIR to the directory holding the paper's figure PDFs")
    os.makedirs(ASSETS, exist_ok=True)
    for src, dst in JOBS:
        srcp = os.path.join(FIGDIR, src)
        if not os.path.exists(srcp):
            sys.exit(f"missing source figure: {srcp}")
        stem = os.path.join(ASSETS, dst[:-4])
        subprocess.run(["pdftoppm", "-r", str(DPI), "-png", "-singlefile", srcp, stem],
                       check=True)
        size = trim(stem + ".png")
        print(f"{src} -> assets/{dst}  {size[0]}x{size[1]} px @ {DPI} dpi")


if __name__ == "__main__":
    main()
