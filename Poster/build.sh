#!/usr/bin/env bash
# Rebuild the portrait poster end to end: preview PDF/PNG first, then the
# editable PPTX. Needs a python with matplotlib, pillow, segno and python-pptx:
#   PY=/path/to/venv/bin/python ./build.sh
# Add CHARTS=1 to re-rasterize the result charts from the Overleaf figures
# (override their location with FIGDIR=...).
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-python3}"

"$PY" poster_spec.py                 # geometry / palette / copy -> poster_spec.json
"$PY" make_logo.py                   # project badge -> assets/logo_mark.png
"$PY" make_qr.py                     # paper + code URLs -> assets/qr_*.png (red finders + logo)
if [ "${CHARTS:-0}" = "1" ]; then
  "$PY" make_charts.py               # paper result figures -> assets/
fi
"$PY" poster_render.py               # Pretext-poster-preview.pdf / .png
"$PY" build_pptx.py                  # Pretext-poster.pptx
