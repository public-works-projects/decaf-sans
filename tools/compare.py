#!/usr/bin/env python3
"""Compare Decaf Sans with a reference font, glyph by glyph.

    python tools/compare.py path/to/reference.ttf [--chars "abc123"]

overlap  shared ink / combined ink at the same size and origin (1 = identical)
ink      difference in total ink (weight)
width    difference in advance width, in 1/2048 em

Overlap measures similarity, not quality. Look at the glyph too.
The reference font is not included. Do not commit proprietary fonts.
"""
import argparse, pathlib, string
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

FONT = pathlib.Path(__file__).resolve().parent.parent / "fonts" / "DecafSans-Regular.ttf"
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
a = ap.parse_args()

ours, ref = ImageFont.truetype(str(FONT), SIZE), ImageFont.truetype(a.reference, SIZE)
to, tr = TTFont(FONT), TTFont(a.reference)
rows = []
for ch in a.chars:
    if ord(ch) not in to.getBestCmap() or ord(ch) not in tr.getBestCmap():
        print(f"{ch}  missing"); continue
    x, y = ink(ours, ch), ink(ref, ch)
    rows.append((np.minimum(x, y).sum() / np.maximum(x, y).sum(), x.sum() / y.sum() - 1,
                 advance(to, ch) - advance(tr, ch), ch))
for o, i, w, ch in sorted(rows):
    print(f"{ch}  overlap {o:.3f}  ink {i:+7.1%}  width {w:+.0f}")
