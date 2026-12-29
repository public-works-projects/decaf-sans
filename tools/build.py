#!/usr/bin/env python3
"""Build Decaf Sans from Selawik and its donor fonts, following recipe.toml and recipe-bold.toml.

    pip install -r requirements.txt
    python tools/fetch.py          # download the pinned source fonts
    python tools/build.py          # write the fonts in fonts/
    python tools/build.py --check  # build and compare with the committed fonts

Steps for each glyph, in this order (all optional):
    draw / copy / parts   start from points, another glyph, or placed glyphs
    donor + box           take the glyph from a donor, scaled to fit the box. `wght` picks
                          the weight of a variable donor. The bold can use the finished
                          regular as a donor, under the name "Decaf Sans"
    from + flip           use another letter of the donor, mirrored left-right and / or
                          top-bottom: "d" flipped both ways is a "p"
    tune = [x, y]         trim that many units from vertical / horizontal strokes
    move                  [x, y, new x, new y] for single points
    splice                replace a run of points in one contour, or a list of such runs
    add                   extra contours, merged into the shape
    merge = true          merge overlapping parts
    mark = [x, y]         move the accent of an accented letter
    shift = [x, y]        move the whole glyph
A glyph with no start or donor is Selawik's. Advance widths never change.
Accented letters pick up the finished base letter automatically.
Units are 1/2048 em. Points are [x, y] on the curve, [x, y, 0] off it.
"""
import argparse, io, pathlib, sys, tomllib, unicodedata
import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import removeOverlaps
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.varLib import instancer

from hinting import hint
from kerning import kern

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = ROOT / "sources" / "cache"
RECIPES = ("recipe.toml", "recipe-bold.toml")      # the bold uses the finished regular
CAP_HEIGHT = 1434
FLAT_CAPITALS = "ABDEFHIJKLMNPRTUVWXYZ"  # the rest are round and overshoot
HINTING = ("fpgm", "prep", "cvt ", "hdmx", "VDMX", "LTSH", "DSIG")


# --- outlines ---------------------------------------------------------------

def contours(glyph):
    out, start = [], 0
    for end in glyph.endPtsOfContours:
        pts = zip(glyph.coordinates[start:end + 1], glyph.flags[start:end + 1])
        out.append([(x, y, f & 1) for (x, y), f in pts])
        start = end + 1
    return out


def from_contours(cons):
    pen = TTGlyphPen(None)
    for con in cons:
        first = next(i for i, p in enumerate(con) if p[2])
        con = con[first:] + con[:first]
        pen.moveTo(con[0][:2])
        off = []
        for x, y, on in con[1:]:
            if not on:
                off.append((x, y))
            elif off:
                pen.qCurveTo(*off, (x, y)); off = []
            else:
                pen.lineTo((x, y))
        if off:
            pen.qCurveTo(*off, con[0][:2])
        pen.closePath()
    return pen.glyph()


def points(raw):
    return [[(p[0], p[1], p[2] if len(p) > 2 else 1) for p in con] for con in raw]


def inset(P, wx, wy):
    """Move each point inward: wx across vertical strokes, wy across horizontal ones."""
    n, out, limit = len(P), P.copy(), 1.6 * max(abs(wx), abs(wy), 1e-9)

    def normal(i, step):
        j = i
        for _ in range(n):
            j = (j + step) % n
            d = (P[j] - P[i]) * step
            if np.hypot(*d) > .5:
                d = d / np.hypot(*d)
                return np.array([d[1], -d[0]])
        return np.zeros(2)

    for i in range(n):
        a, b = normal(i, -1), normal(i, 1)
        det = a[0] * b[1] - a[1] * b[0]
        ra, rb = (wx * v[0] ** 2 + wy * v[1] ** 2 for v in (a, b))
        if abs(det) < .35:                      # smooth point
            m = a + b
            m = m / (np.hypot(*m) or 1)
            o = np.array([wx * m[0], wy * m[1]])
        else:                                   # corner
            o = np.array([(ra * b[1] - rb * a[1]) / det, (a[0] * rb - b[0] * ra) / det])
        length = np.hypot(*o)
        if length:
            out[i] += o * min(1, limit / length)
    return out


def tune(glyf, name, wx, wy):
    """Change stroke weight, then stretch back to the original bounds."""
    g = glyf[name]
    if not (wx or wy):
        return
    P = np.array(g.coordinates, float)
    g.recalcBounds(glyf)
    before = g.xMin, g.yMin, g.xMax, g.yMax
    parts, start = [], 0
    for end in g.endPtsOfContours:
        parts.append(inset(P[start:end + 1], wx, wy)); start = end + 1
    g.coordinates = GlyphCoordinates([(round(x), round(y)) for x, y in np.vstack(parts)])
    g.recalcBounds(glyf)
    after = g.xMin, g.yMin, g.xMax, g.yMax

    def back(v, i):
        return before[i] + (v - after[i]) * (before[i + 2] - before[i]) / max(1, after[i + 2] - after[i])

    g.coordinates = GlyphCoordinates([(round(back(x, 0)), round(back(y, 1))) for x, y in g.coordinates])
    g.recalcBounds(glyf)


def accented(font):
    """Accented letters drawn as one glyph with a separate base letter inside: {name: (base, marks)}"""
    glyf, cmap, out = font["glyf"], font.getBestCmap(), {}

    def same_start(con):                        # outlines can start at any point
        i = con.index(min(con))
        return con[i:] + con[:i]

    for code, name in cmap.items():
        parts = unicodedata.normalize("NFD", chr(code))
        if len(parts) == 2 and unicodedata.category(chr(code))[0] == "L" and glyf[name].numberOfContours > 0:
            base, whole = ([same_start(c) for c in contours(glyf[n])] for n in (cmap[ord(parts[0])], name))
            if all(c in whole for c in base):
                out[name] = cmap[ord(parts[0])], [c for c in whole if c not in base]
    return out


def check_capitals(font):
    """Stop if a flat-topped capital doesn't line up with the others."""
    glyf, cmap = font["glyf"], font.getBestCmap()
    tops = {c: glyf[cmap[ord(c)]].yMax for c in FLAT_CAPITALS}
    wrong = {c: y for c, y in tops.items() if abs(y - CAP_HEIGHT) > 4}
    if wrong:
        sys.exit(f"capitals should be {CAP_HEIGHT} units tall: {wrong}")


# --- recipe -----------------------------------------------------------------

def load_donor(path):
    font = TTFont(path)
    if "fvar" in font:
        font = instancer.instantiateVariableFont(
            font, {a.axisTag: 400 if a.axisTag == "wght" else a.defaultValue for a in font["fvar"].axes})
    return font


def from_donor(font, char, box, wght=None, flip=(False, False)):
    glyphs, name = font.getGlyphSet(location={"wght": wght} if wght else None), font.getBestCmap()[ord(char)]
    pen = BoundsPen(glyphs); glyphs[name].draw(pen)
    x0, y0, x1, y1 = pen.bounds
    X0, Y0, X1, Y1 = box
    sx, sy = (X1 - X0) / (x1 - x0), (Y1 - Y0) / (y1 - y0)
    rec, out = DecomposingRecordingPen(glyphs), TTGlyphPen(None)
    glyphs[name].draw(rec)
    if flip[0]:
        x0, sx = x1, -sx
    if flip[1]:
        y0, sy = y1, -sy
    if flip[0] != flip[1]:                      # mirroring once reverses the direction of the path
        pen, out = out, ReverseContourPen(out)
    rec.replay(TransformPen(out, (sx, 0, 0, sy, X0 - x0 * sx, Y0 - y0 * sy)))
    out = pen if flip[0] != flip[1] else out
    g = out.glyph(); g.coordinates.toInt()
    return g


def raise_lowercase(font, old, new):
    """Stretch the lowercase from its drawn x-height to its declared one."""
    glyf, cmap = font["glyf"], font.getBestCmap()
    top = glyf[cmap[ord("d")]].yMax

    def warp(y):
        if y <= 0 or y >= top and y > old:
            return y
        return y * new / old if y <= old else new + (y - old) * (top - new) / (top - old)

    for name in {n for u, n in cmap.items() if unicodedata.category(chr(u)) == "Ll"}:
        g = glyf[name]
        if g.numberOfContours > 0:
            g.coordinates = GlyphCoordinates([(x, round(warp(y))) for x, y in g.coordinates])
            g.recalcBounds(glyf)


def build(recipe, regular=None, credited=None):
    files = recipe["sources"]
    font = TTFont(CACHE / files["Selawik"]["file"], recalcTimestamp=False)
    glyf, cmap, donors, overlaps = font["glyf"], font.getBestCmap(), {"Decaf Sans": regular}, []

    for name in font.getGlyphOrder():
        if hasattr(glyf[name], "program"):
            glyf[name].program.fromBytecode(b"")
    for tag in HINTING:
        if tag in font:
            del font[tag]
    accents, char_of = accented(font), {n: chr(u) for u, n in cmap.items()}
    raise_lowercase(font, *recipe["selawik"]["x_height"])
    for char, weight in recipe["selawik"]["tune"].items():
        tune(glyf, cmap[ord(char)], *weight)

    for char, r in recipe["glyphs"].items():
        name = cmap[ord(char)]
        if "draw" in r:
            glyf[name] = from_contours(points(r["draw"]))
        elif "copy" in r:
            glyf[name] = from_contours(contours(glyf[cmap[ord(r["copy"])]]))
        elif "parts" in r:
            glyf[name] = from_contours([[(x + dx, y + dy, on) for x, y, on in con]
                for part, dx, dy in r["parts"] for con in contours(glyf[cmap[ord(part)]])])
        elif "donor" in r:
            if r["donor"] not in donors:
                path = CACHE / files[r["donor"]]["file"]
                donors[r["donor"]] = TTFont(path) if "wght" in r else load_donor(path)
            glyf[name] = from_donor(donors[r["donor"]], r.get("from", char), r["box"], r.get("wght"),
                                    r.get("flip", (False, False)))
        g = glyf[name]; g.recalcBounds(glyf)
        if "tune" in r:
            tune(glyf, name, *r["tune"])
        if "move" in r:
            moves = {(a, b): (c, d) for a, b, c, d in r["move"]}
            missing = set(moves) - {tuple(p) for p in g.coordinates}
            if missing:
                sys.exit(f"{char}: no such points: {sorted(missing)}")
            g.coordinates = GlyphCoordinates([moves.get(tuple(p), tuple(p)) for p in g.coordinates])
        if "splice" in r:
            cons = contours(g)
            for s in r["splice"] if isinstance(r["splice"], list) else [r["splice"]]:
                con = cons[s["contour"]]
                xy = [p[:2] for p in con]
                i, j = xy.index(tuple(s["after"])), xy.index(tuple(s["before"]))
                cons[s["contour"]] = con[:i + 1] + points([s["points"]])[0] + (con[j:] if j else [])
            glyf[name] = from_contours(cons)
        if "add" in r:
            glyf[name] = from_contours(contours(glyf[name]) + points(r["add"]))
        if "add" in r or r.get("merge"):
            overlaps.append(name)
        if "mark" in r:
            glyf[name].components[1].x += r["mark"][0]
            glyf[name].components[1].y += r["mark"][1]
        if "shift" in r:
            g, (dx, dy) = glyf[name], r["shift"]
            g.coordinates = GlyphCoordinates([(x + dx, y + dy) for x, y in g.coordinates])
        glyf[name].recalcBounds(glyf)
    for name, (base, marks) in accents.items():
        if char_of[name] not in recipe["glyphs"]:
            glyf[name] = from_contours(contours(glyf[base]) + marks)
    if overlaps:
        for name in overlaps:                   # merging places outlines by their left margin
            font["hmtx"][name] = (font["hmtx"][name][0], glyf[name].xMin)
        removeOverlaps(font, glyphNames=overlaps, removeHinting=False)

    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours:
            g.recalcBounds(glyf)
            font["hmtx"][name] = (font["hmtx"][name][0], g.xMin)

    check_capitals(font)
    hint(font, recipe["hinting"])
    kern(font, recipe["kerning"])

    meta = recipe["font"]
    os2, hhea = font["OS/2"], font["hhea"]
    hhea.ascent = os2.sTypoAscender = os2.usWinAscent = meta["ascent"]
    hhea.descent = os2.sTypoDescender = -meta["descent"]
    os2.usWinDescent = meta["descent"]
    hhea.lineGap = os2.sTypoLineGap = 0
    os2.achVendID, os2.fsType = "NONE", 0
    font["head"].fontRevision = float(meta["version"])
    credits = " / ".join(f"{k}: {v['copyright']}" for k, v in {**(credited or {}), **files}.items())
    style = meta.get("style", "Regular")
    full = meta["family"] + ("" if style == "Regular" else f" {style}")
    names = {0: f"{meta['copyright']}. Contains modified glyphs from: {credits}",
             1: meta["family"], 2: style, 3: f"{meta['version']};DecafSans-{style}", 4: full,
             5: f"Version {meta['version']}", 6: f"DecafSans-{style}", 10: meta["description"],
             11: meta["url"], 13: meta["license"], 14: meta["license_url"]}
    font["name"].names = []
    for i, text in names.items():
        font["name"].setName(text, i, 3, 1, 0x409)
    buf = io.BytesIO(); font.save(buf)
    return buf.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="compare with the committed fonts instead of writing them")
    args = ap.parse_args()
    regular = credited = None
    for file in RECIPES:
        recipe = tomllib.loads((ROOT / file).read_text(encoding="utf-8"))
        out = ROOT / "fonts" / f"DecafSans-{recipe['font'].get('style', 'Regular')}.ttf"
        data = build(recipe, regular, credited)
        regular, credited = regular or TTFont(io.BytesIO(data)), credited or recipe["sources"]
        if args.check:
            if data != out.read_bytes():
                sys.exit(f"{out.relative_to(ROOT)} does not match {file}")
            print(f"ok: {out.relative_to(ROOT)} matches {file}")
        else:
            out.parent.mkdir(exist_ok=True)
            out.write_bytes(data)
            print(f"wrote {out.relative_to(ROOT)} ({len(data):,} bytes)")
