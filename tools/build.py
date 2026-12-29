#!/usr/bin/env python3
"""Build fonts/DecafSans-Regular.ttf from sources/DecafSans-Regular.ttx.

    pip install -r requirements.txt
    python tools/build.py
"""
import pathlib
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "sources" / "DecafSans-Regular.ttx"
OUT = ROOT / "fonts" / "DecafSans-Regular.ttf"

font = TTFont(recalcTimestamp=False)
font.importXML(SRC)
OUT.parent.mkdir(exist_ok=True)
font.save(OUT)
print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")
