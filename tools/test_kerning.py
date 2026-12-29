#!/usr/bin/env python3
"""Check the kerning as HarfBuzz applies it.

Only pairs starting with a capital are kerned, and no kerned pair touches."""
import pathlib, sys, unicodedata
import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

FONTS = pathlib.Path(__file__).resolve().parent.parent / "fonts"
SIZE, PAD = 128, 60

for path in sorted(FONTS.glob("*.ttf")):
    tt, font, wrong = TTFont(path), hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), []
    widths, cmap = tt["hmtx"].metrics, tt.getBestCmap()
    unit = tt["head"].unitsPerEm / SIZE
    draw = ImageFont.truetype(str(path), SIZE, layout_engine=ImageFont.Layout.BASIC)

    def kerning(text, **features):
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
        hb.shape(font, buf, features)
        return sum(p.x_advance for p in buf.glyph_positions) - sum(widths[cmap[ord(c)]][0] for c in text)

    def ink(char, x):
        im = Image.new("L", (400, 260))
        ImageDraw.Draw(im).text((PAD + x, 180), char, font=draw, fill=255, anchor="ls")
        return np.asarray(im) > 60

    chars = [chr(c) for c in cmap if unicodedata.category(chr(c))[0] not in "MCZ"]
    kerned = 0
    for a in chars:
        for b in chars:
            value = kerning(a + b)
            if not value:
                continue
            kerned += 1
            if unicodedata.category(a) != "Lu" or unicodedata.category(b)[0] != "L" or value > 0:
                wrong.append(f"{a}{b} should not be kerned by {value}")
            if kerning(a + b, kern=False):
                wrong.append(f"{a}{b} is still kerned with kerning off")
            second = ink(b, round((widths[cmap[ord(a)]][0] + value) / unit))
            second[1:] |= second[:-1].copy(); second[:, 1:] |= second[:, :-1].copy()
            second[:-1] |= second[1:].copy(); second[:, :-1] |= second[:, 1:].copy()
            if (ink(a, 0) & second).any():
                wrong.append(f"{a}{b} touch")
    for pair in ("To", "Ta", "Yo", "AV", "LT"):
        if kerning(pair) > -60:
            wrong.append(f"{pair} should be kerned")
    if wrong:
        sys.exit(f"{path.stem}\n" + "\n".join(wrong[:40]))
    print(f"ok: {path.stem}: {kerned} pairs kerned, none touching")
