#!/usr/bin/env python3
"""Compare Decaf Sans with a reference font, glyph by glyph.

    python tools/compare.py path/to/reference.ttf [--style Bold] [--chars "abc123"] [--csv]

overlap  shared ink / combined ink at the same size and origin (1 = identical)
ink      difference in total ink (weight)
width    difference in advance width, in 1/2048 em

Overlap measures similarity, not quality. Look at the glyph too.
The reference font is not included. Do not commit proprietary fonts.
"""
import argparse, csv, pathlib, string, sys
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

FONTS = pathlib.Path(__file__).resolve().parent.parent / "fonts"
SIZE = 1024

def ink(font, ch):
    im = Image.new("L", (2 * SIZE, 2 * SIZE))
    ImageDraw.Draw(im).text((SIZE // 4, int(1.4 * SIZE)), ch, font=font, fill=255, anchor="ls")
    return np.asarray(im, dtype=np.float32) / 255

def advance(tt, ch):
    return tt["hmtx"][tt.getBestCmap()[ord(ch)]][0] * 2048 / tt["head"].unitsPerEm

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("reference")
ap.add_argument("--chars", default=string.ascii_letters + string.digits + string.punctuation)
ap.add_argument("--style", default="Regular", choices=["Regular", "Bold"])
ap.add_argument("--csv", action="store_true", help="write CSV to standard output")
a = ap.parse_args()
FONT = FONTS / f"DecafSans-{a.style}.ttf"

ours, ref = ImageFont.truetype(str(FONT), SIZE), ImageFont.truetype(a.reference, SIZE)
to, tr = TTFont(FONT), TTFont(a.reference)
rows = []
for ch in a.chars:
    if ord(ch) not in to.getBestCmap() or ord(ch) not in tr.getBestCmap():
        print(f"{ch!r} is missing from one of the fonts", file=sys.stderr); continue
    x, y = ink(ours, ch), ink(ref, ch)
    if x.any() and y.any():
        overlap, weight = np.minimum(x, y).sum() / np.maximum(x, y).sum(), x.sum() / y.sum() - 1
    else:                                       # spaces have nothing to overlap
        overlap = weight = None
    rows.append((ch, overlap, weight, advance(to, ch) - advance(tr, ch)))
rows.sort(key=lambda r: (r[1] is None, r[1] or 0))

if a.csv:
    out = csv.writer(sys.stdout)
    out.writerow(["character", "overlap", "ink", "width"])
    out.writerows([ch, *("" if v is None else round(float(v), 4) for v in (o, i)), round(w)] for ch, o, i, w in rows)
else:
    for ch, o, i, w in rows:
        shape = "overlap   -    ink    -  " if o is None else f"overlap {o:.3f}  ink {i:+7.1%}"
        print(f"{ch}  {shape}  width {w:+.0f}")
