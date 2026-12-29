#!/usr/bin/env python3
"""Check small sizes in FreeType's full hinting mode, using the copy in Pillow.

Widths: only rounded to whole pixels, never widened by the autohinter.
Heights: letters fill exactly the pixel rows listed in the recipe.
Bars: straight horizontal strokes are drawn at full strength, not smeared over two rows.
In the bold, those strokes also have no faint rows next to them."""
import pathlib, sys, tomllib
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, features

ROOT = pathlib.Path(__file__).resolve().parent.parent
STYLES = {"Regular": "recipe.toml", "Bold": "recipe-bold.toml"}
wrong = []


def solid_rows(font, char):
    im = Image.new("L", (100, 100))
    ImageDraw.Draw(im).text((30, 60), char, font=font, fill=255, anchor="ls")
    ys = np.where(np.asarray(im).max(1) > 100)[0]
    return 60 - ys[0], 59 - ys[-1]              # top and bottom, measured up from the baseline


def full_rows(font, char):
    """Number of rows with at least three solid pixels side by side."""
    im = Image.new("L", (100, 100))
    ImageDraw.Draw(im).text((30, 60), char, font=font, fill=255, anchor="ls")
    solid = np.asarray(im) >= 250
    return int((solid[:, 2:] & solid[:, 1:-1] & solid[:, :-2]).any(1).sum())


BARS = {"4": 1, "=": 2, "#": 2, "+": 1, "e": 1, "E": 3, "F": 2, "H": 1, "T": 1, "Z": 2}

for style, recipe in STYLES.items():
    path = ROOT / "fonts" / f"DecafSans-{style}.ttf"
    rows = tomllib.loads((ROOT / recipe).read_text(encoding="utf-8"))["hinting"]["pixels"]
    tt = TTFont(path)
    upem = tt["head"].unitsPerEm
    for size in range(10, 17):
        font = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)
        for code in range(33, 127):
            exact = tt["hmtx"][tt.getBestCmap()[code]][0] * size / upem
            if abs(font.getlength(chr(code)) - exact) > .51:
                wrong.append(f"width of {chr(code)} at {size}px in {style}: {font.getlength(chr(code)):g}, expected about {exact:.1f}")
        x, cap, asc, desc, dot, _ = rows[str(size)]
        for chars, expected in (("acemnorsuvwxz", (x, 0)), ("ABCDEFGHIKLMNOPRSTUVWXYZ023456789", (cap, 0)),
                                ("bdhkl", (asc, 0)), ("pq", (x, desc)), (".", (dot, 0))):
            for char in chars:
                got = solid_rows(font, char)
                if got != expected:
                    wrong.append(f"rows of {char} at {size}px in {style}: {got}, expected {expected}")
        for char, expected in BARS.items():
            if full_rows(font, char) < expected:
                wrong.append(f"bars of {char} at {size}px in {style}: {full_rows(font, char)} at full strength, expected {expected}")
    if style == "Bold":
        for size in range(9, 30):
            font = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)
            for char in "-=_EFL":
                im = Image.new("L", (100, 100))
                ImageDraw.Draw(im).text((30, 60), char, font=font, fill=255, anchor="ls")
                pixels = np.asarray(im).astype(int)
                # read down the middle, or right of the stem
                x = 30 + int(font.getlength(char) * (.62 if char in "EFL" else .5))
                column = pixels[:, x:x + 2].max(1) if char in "EFL" else pixels[:, x - 1:x + 2].max(1)
                if ((column > 0) & (column < 250)).any():
                    wrong.append(f"faint rows in {char} at {size}px in {style}: {column[column > 0].tolist()}")
if wrong:
    sys.exit("\n".join(wrong))
print(f"ok: widths, heights and bars are right at 10-16px (FreeType {features.version('freetype2')})")
