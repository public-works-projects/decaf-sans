#!/usr/bin/env python3
"""Check small sizes in FreeType's full hinting mode, using the copy in Pillow.

Widths: only rounded to whole pixels, never widened by the autohinter.
Heights: letters fill exactly the pixel rows listed in recipe.toml."""
import pathlib, sys, tomllib
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, features

ROOT = pathlib.Path(__file__).resolve().parent.parent
FONT = ROOT / "fonts" / "DecafSans-Regular.ttf"
rows = tomllib.loads((ROOT / "recipe.toml").read_text(encoding="utf-8"))["hinting"]["pixels"]
tt = TTFont(FONT)
upem, wrong = tt["head"].unitsPerEm, []


def solid_rows(font, char):
    im = Image.new("L", (100, 100))
    ImageDraw.Draw(im).text((30, 60), char, font=font, fill=255, anchor="ls")
    ys = np.where(np.asarray(im).max(1) > 100)[0]
    return 60 - ys[0], 59 - ys[-1]              # top and bottom, measured up from the baseline


for size in range(10, 17):
    font = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    for code in range(33, 127):
        exact = tt["hmtx"][tt.getBestCmap()[code]][0] * size / upem
        if abs(font.getlength(chr(code)) - exact) > .51:
            wrong.append(f"width of {chr(code)} at {size}px: {font.getlength(chr(code)):g}, expected about {exact:.1f}")
    x, cap, asc, desc, dot, _ = rows[str(size)]
    for chars, expected in (("acemnorsuvwxz", (x, 0)), ("ABCDEFGHIKLMNOPRSTUVWXYZ023456789", (cap, 0)),
                            ("bdhkl", (asc, 0)), ("pq", (x, desc)), (".", (dot, 0))):
        for char in chars:
            got = solid_rows(font, char)
            if got != expected:
                wrong.append(f"rows of {char} at {size}px: {got}, expected {expected}")
if wrong:
    sys.exit("\n".join(wrong))
print(f"ok: widths and heights are right at 10-16px (FreeType {features.version('freetype2')})")
