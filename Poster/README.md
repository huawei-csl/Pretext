# Pretext poster — portrait (NeurIPS 2026 workshop spec)

**Size:** 61 cm x 85 cm portrait. Theme: white + Huawei red, plain white blocks with a gray
outline. Layout and build architecture follow the group's RAG-Pull poster, so both
posters read as one series.

## Files
| File | What |
|---|---|
| `Pretext-poster.pptx` | **Editable master**. Open in PowerPoint; every element is a native shape or text box, only the figures are images. |
| `Pretext-poster-preview.pdf` / `.png` | Rendered preview (review / quick print check). |
| `build.sh` | One command: preview first, then the PPTX. |
| `poster_spec.py` -> `poster_spec.json` | Single source of truth: geometry, palette, all copy and the headline numbers. Both builders read it. |
| `poster_render.py` | Builds the preview PNG/PDF with matplotlib (mirrors the PPTX). |
| `build_pptx.py` | Builds the editable PPTX. |
| `make_charts.py` | Rasterizes the paper's result figures into `assets/`. |
| `make_qr.py` | Generates both QR codes from the URLs in the spec. |
| `assets/` | Diagrams, hero figure, result charts, the two QR codes. |

## Rebuild
```bash
PY=../.venv/bin/python ./build.sh                                  # preview + PPTX
PY=../.venv/bin/python CHARTS=1 FIGDIR=<paper-figures> ./build.sh   # also re-rasterize the charts
```
Needs `matplotlib`, `pillow`, `python-pptx` and `segno` (the QR codes are regenerated on
every build). `CHARTS=1` additionally needs `pdftoppm` (poppler-utils).

## Notes / decisions
- **Result charts come from the paper, as vector.** `make_charts.py` rasterizes
  `asr_overgen.pdf` and `fp_overgen.pdf` from the paper's figure directory (`FIGDIR`)
  at 400 dpi and trims the white border. The poster therefore cannot drift from the camera-ready numbers, and the
  per-model colours are those of `asr_overgen.pdf` / `fp_overgen.pdf`: **qwen3t blue, glm
  orange, gpt-oss green**. Note that `combined_dynamics.pdf` in the paper uses the opposite
  assignment (glm blue, qwen3t orange) - the paper itself is inconsistent here.
- **No institutional logo and no workshop tag** in the header, as in RAG-Pull. The
  affiliation appears only in the author line.
- **The PPTX is built with python-pptx, not pptxgenjs.** RAG-Pull uses pptxgenjs; python-pptx
  is already in the project venv and needs no `node_modules`. The geometry is identical
  because both builders read `poster_spec.py`.
- **The preview is rendered with matplotlib** because LibreOffice is not installed here, so
  PPTX->PDF is unavailable. It uses DejaVu Sans where the PPTX uses Arial, so line breaks can
  differ by a word. To get a PDF from the PPTX itself, open it in PowerPoint/Keynote and export.
- **Two QR codes, and both are generated, not drawn.** `make_qr.py` builds them with segno
  from `PAPER_URL` / `CODE_URL` in `poster_spec.py`, so the printed link and the code
  behind it cannot disagree - change the URL and rebuild. **Paper**
  (`arxiv.org/abs/2609.39607`) sits in the free top right of the header, **Code**
  (`github.com/huawei-csl/KillSkillSpector`) stays in the Takeaway box.
  *Deviation from RAG-Pull:* it carries both codes side by side in the Takeaway box and a
  project mark in the header. We have no mark, and two codes beside the references would
  have to shrink to about 1.8 in to fit, so the paper code went to the header at full
  size. To follow the template instead, move it back and shrink `QR_SZ`.
  Scan both once off the printed proof: nothing here can decode a QR to check them.
- The two attacker levers and the code-to-prose example share one box at the end of block 2:
  they are the outcome of the attack, not a separate conclusion.
