#!/usr/bin/env python3
"""Check that FreeType's full hinting only rounds advance widths to whole pixels.

If the font loses its hinting declaration, FreeType's autohinter takes over and
widens the text. Uses the FreeType bundled with Pillow."""
import pathlib, sys
from fontTools.ttLib import TTFont
from PIL import ImageFont, features

FONT = pathlib.Path(__file__).resolve().parent.parent / "fonts" / "DecafSans-Regular.ttf"
tt = TTFont(FONT)
upem, wrong = tt["head"].unitsPerEm, []
for size in range(10, 17):
    font = ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC)
    for code in range(33, 127):
        exact = tt["hmtx"][tt.getBestCmap()[code]][0] * size / upem
        if abs(font.getlength(chr(code)) - exact) > .51:
            wrong.append(f"{chr(code)} at {size}px: {font.getlength(chr(code)):g}, expected about {exact:.1f}")
if wrong:
    sys.exit("\n".join(wrong))
print(f"ok: widths are right at 10-16px (FreeType {features.version('freetype2')})")
