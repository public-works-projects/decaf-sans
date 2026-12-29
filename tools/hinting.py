"""Generate TrueType instructions that fit letter heights to whole pixels.

Only vertical positions move. For each glyph the script finds the flat or
curved edges at the top and bottom of its strokes, then:
    - puts edges at the baseline, x-height, capital height, ascender or
      descender on the pixel row given by [hinting] in recipe.toml
    - keeps every horizontal stroke at least one pixel thick
    - gives dots a whole number of rows
    - in the bold, gives every horizontal stroke a whole number of rows too.
      Without that, strokes about one and a half pixels thick have a blurry edge
    - rounds the remaining strokes, such as the bar of "e", to whole pixels
    - rounds the inner corner where a stroke ends in a vertical cut, so that the
      end doesn't spill into the next row.
      [hinting.nudge] moves a stroke up or down a row at sizes where plain
      rounding picks the wrong one. Strokes are numbered from the top,
      then stroke ends from the top.
    - moves accents above capitals along with the letter, without reshaping them
Widths and vertical strokes are left alone.
"""
from array import array
import unicodedata

from fontTools.ttLib import newTable
from fontTools.ttLib.tables.ttProgram import Program

ZONES = ("base", "x", "cap", "asc", "desc")
DOT, SMALL_DOT = 5, 6                    # control values after the zones: periods, and dots on i and j
FIRST_SIZE = 9                          # nudges cover 9 to 24 pixels
LAST_ROWS = 29                          # above this, strokes in the bold keep their own thickness
PLAIN_MARKS = "\u0304\u0307\u0308"     # macron and dots; the others are too small to reshape
TOP, BOTTOM = 1, -1                     # is the edge the top or the bottom of its stroke?

# Sizes in font units, for the regular. [hinting] in the bold recipe has its own.
SIZES = {"stroke": [60, 240],            # thickness of horizontal strokes
         "dots": [195, 240],             # height of dots
         "dot_heights": [225, 214]}      # periods, and dots on i and j


def accents(glyph, cap):
    """Contours that lie entirely above the capital height."""
    out, start = [], 0
    for contour, end in enumerate(glyph.endPtsOfContours):
        if min(y for _, y in list(glyph.coordinates)[start:end + 1]) > cap + 20:
            out.append(contour)
        start = end + 1
    return out


def edges(glyph, ignore=()):
    """Group the points that sit on horizontal edges: [(y, side, xmin, xmax, points)]"""
    found, start = {}, 0
    xy = list(glyph.coordinates)
    for contour, end in enumerate(glyph.endPtsOfContours):
        n = end - start + 1
        for i in range(0 if contour in ignore else n):
            a, b = start + i, start + (i + 1) % n
            dx, dy = xy[b][0] - xy[a][0], xy[b][1] - xy[a][1]
            if abs(dx) >= 24 and abs(dy) <= (4 if abs(dx) < 100 else max(4, .06 * abs(dx))):
                side = TOP if dx > 0 else BOTTOM        # ink is to the right of the path
                found.setdefault(side, []).append((a, b))
        start = end + 1
    out = []
    for side, pairs in found.items():
        groups = []
        for a, b in pairs:
            y = (xy[a][1] + xy[b][1]) / 2
            g = next((g for g in groups if abs(g[0] - y) <= 8), None)
            if g:
                g[1].update((a, b))
            else:
                groups.append((y, {a, b}))
        for y, pts in groups:
            xs = [xy[p][0] for p in pts]
            out.append((y, side, min(xs), max(xs), sorted(pts)))
    return sorted(out, key=lambda e: e[0])


def stroke_ends(glyph, es, partner, ignore=(), thick=240):
    """Inner corners of strokes that end in a vertical cut, such as the top of "s"."""
    used = {p for e in es for p in e[4]}
    strokes = [(es[i][0] + es[j][0]) / 2 for i, j in partner.items() if i < j]
    out, start = [], 0
    for contour, end in enumerate(glyph.endPtsOfContours):
        n = end - start + 1
        for i in range(0 if contour in ignore else n):
            a, b = start + i, start + (i + 1) % n
            (xa, ya), (xb, yb) = glyph.coordinates[a], glyph.coordinates[b]
            if (strokes and glyph.flags[a] & glyph.flags[b] & 1 and abs(xa - xb) <= 6
                    and 90 <= abs(ya - yb) <= thick and a not in used and b not in used):
                middle = (ya + yb) / 2
                if any(abs(y - e[0]) <= 8 for y in (ya, yb) for e in es):
                    continue            # the end of a straight bar
                hangs = middle < min(strokes, key=lambda y: abs(y - middle))
                out.append(a if (ya < yb) == hangs else b)
        start = end + 1
    return sorted(out, key=lambda p: -glyph.coordinates[p][1])


def zone_of(y, side, heights, lowercase=True):
    for name in ZONES:
        if name == "x" and not lowercase:
            continue
        h = heights[name]
        if name in ("base", "desc"):
            if side == BOTTOM and h - 34 <= y <= h + (34 if name == "desc" else 6):
                return name
        elif side == TOP and h - 12 <= y <= h + 34:
            return name


def program(glyph, heights, lowercase=True, nudges=(), sizes=SIZES, rows=()):
    thin, thick = sizes["stroke"]
    small_dot, large_dot = sizes["dots"]
    above = accents(glyph, heights["cap"])
    if len(above) == len(glyph.endPtsOfContours):
        above = []
    es = edges(glyph, above)
    if not es:                          # all diagonals, such as "<": use the highest and lowest points
        pts = sorted((y, x, i) for i, (x, y) in enumerate(glyph.coordinates))
        es = [(pts[0][0], BOTTOM, pts[0][1], pts[0][1], [pts[0][2]]),
              (pts[-1][0], TOP, pts[-1][1], pts[-1][1], [pts[-1][2]])]
    zones = [zone_of(e[0], e[1], heights, lowercase) for e in es]
    partner = {}                        # top edge <-> bottom edge of the same stroke
    for i, (y, side, x0, x1, _) in enumerate(es):
        if side == TOP:
            below = [j for j, e in enumerate(es) if e[1] == BOTTOM and thin <= y - e[0] <= max(thick, large_dot)
                     and min(x1, e[3]) - max(x0, e[2]) > 0 and j not in partner]
            if below:
                j = max(below, key=lambda j: es[j][0])
                partner[i], partner[j] = j, i

    code, done = ["SVTCA[0]"], set()

    def align(i):
        for p in es[i][4][1:]:
            code.extend(["PUSH[ ]", str(p), "ALIGNRP[ ]"])
        done.add(i)

    def follow(i):
        """Place the other edge of a stroke, at least one pixel away."""
        j = partner.get(i)
        if j is not None and j not in done:
            if small_dot <= abs(es[i][0] - es[j][0]) <= large_dot:
                small = min(es[i][0], es[j][0]) > heights["x"] + 100
                code.extend(["PUSH[ ]", f"{es[j][4][0]} {SMALL_DOT if small else DOT}", "MIRP[11000]"])
            elif rows:                          # the first class that is thin enough
                thickness = abs(es[i][0] - es[j][0])
                value = next(v for v, most in rows if thickness <= most)
                code.extend(["PUSH[ ]", str(es[j][4][0]), "MPPEM[ ]", "PUSH[ ]", str(LAST_ROWS), "LTEQ[ ]", "IF[ ]",
                             "PUSH[ ]", str(value), "MIRP[11000]", "ELSE[ ]", "MDRP[11000]", "EIF[ ]"])
            else:
                code.extend(["PUSH[ ]", str(es[j][4][0]), "MDRP[11000]"])
            align(j)

    def nudge(p, stroke):
        moves = [(size, rows) for size, which, rows in nudges if which == stroke]
        if moves:
            args = " ".join(f"{(size - FIRST_SIZE) * 16 + (8 if rows > 0 else 7)} {p}" for size, rows in moves)
            code.extend(["PUSH[ ]", f"{args} {len(moves)}", "DELTAP1[ ]"])

    fixed = []
    for i, z in enumerate(zones):
        if z and not (partner.get(i) in done):
            code.extend(["PUSH[ ]", f"{es[i][4][0]} {ZONES.index(z)}", "MIAP[0]"])
            align(i); fixed.append(i); follow(i)
    stroke = 0
    for i in range(len(es) - 1, -1, -1):
        if i in done or (es[i][1] == BOTTOM and i in partner):
            continue
        p, y = es[i][4][0], es[i][0]
        low = [j for j in fixed if es[j][0] < y]
        high = [j for j in fixed if es[j][0] > y]
        if i not in partner and low and high:
            continue                    # part of a curve or diagonal: leave it to IUP
        if low and high:
            code.extend(["PUSH[ ]", str(es[low[-1]][4][0]), "SRP1[ ]", "PUSH[ ]", str(es[high[0]][4][0]), "SRP2[ ]",
                         "PUSH[ ]", str(p), "IP[ ]"])
        code.extend(["PUSH[ ]", str(p), "MDAP[1]"])
        nudge(p, stroke)
        align(i); follow(i)
        stroke += 1
    for p in stroke_ends(glyph, es, partner, above, thick):
        code.extend(["PUSH[ ]", str(p), "MDAP[1]"])
        nudge(p, stroke)
        stroke += 1
    if not done:
        return []
    caps = [i for i in fixed if zones[i] == "cap"]
    if caps:
        for contour in above:
            code.extend(["PUSH[ ]", str(es[caps[0]][4][0]), "SRP1[ ]", "PUSH[ ]", str(contour), "SHC[1]"])
    return code + ["IUP[0]"]


def hint(font, settings):
    heights = {z: settings["heights"][z] for z in ZONES}
    sizes = {k: settings.get(k, v) for k, v in SIZES.items()}
    glyf, cmap = font["glyf"], font.getBestCmap()
    skipped = {cmap[ord(c)] for c in settings["skip"]}
    skipped |= {n for u, n in cmap.items() if unicodedata.combining(chr(u)) and chr(u) not in PLAIN_MARKS}
    classes = settings.get("strokes", [])   # control values for these follow the two for dots
    names, longest = {n: chr(u) for u, n in cmap.items()}, 0
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours > 0:
            g.program = Program()
            char = unicodedata.normalize("NFD", names.get(name, " "))[0]
            rows = [(SMALL_DOT + 1 + i, c["up_to"]) for i, c in enumerate(classes)
                    if names.get(name, " ") in c.get("only", names.get(name, " "))]
            g.program.fromAssembly([] if name in skipped else program(
                g, heights, char.islower() or char in ":;", settings["nudge"].get(char, ()), sizes, rows))
            longest = max(longest, len(g.program.getBytecode()))

    cvt = font["cvt "] = newTable("cvt ")
    cvt.values = array("h", [heights[z] for z in ZONES] + sizes["dot_heights"]
                       + [round(1.5 * font["head"].unitsPerEm / c["rows_from"][0]) for c in classes])
    code = ["PUSH[ ]", "0", "SDS[ ]"]    # nudges are whole pixels
    code += ["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"]
    pixels = settings["pixels"]
    for i in range(1, len(cvt.values)):      # by default, round to the nearest pixel
        code += ["PUSH[ ]", f"{i} {i}", "RCVT[ ]", "ROUND[00]", "WCVTP[ ]"]
    for i, c in enumerate(classes, SMALL_DOT + 1):
        code += ["PUSH[ ]", f"{i} 64", "WCVTP[ ]"]
        for rows, size in enumerate(c["rows_from"], 2):
            code += ["MPPEM[ ]", "PUSH[ ]", str(size), "GTEQ[ ]", "IF[ ]", "PUSH[ ]", f"{i} {rows * 64}", "WCVTP[ ]", "EIF[ ]"]
    for size, rows in pixels.items():
        code += ["MPPEM[ ]", "PUSH[ ]", size, "EQ[ ]", "IF[ ]"]
        for i, row in enumerate(rows, 1):
            code += ["PUSH[ ]", f"{i} {row * 64}", "WCVTP[ ]"]
        code += ["EIF[ ]"]
    small, large = min(map(int, pixels)), settings["max_size"]
    code += ["MPPEM[ ]", "PUSH[ ]", str(small), "LT[ ]", "MPPEM[ ]", "PUSH[ ]", str(large), "GT[ ]", "OR[ ]",
             "IF[ ]", "PUSH[ ]", "1 1", "INSTCTRL[ ]", "EIF[ ]"]
    prep = font["prep"] = newTable("prep")
    prep.program = Program(); prep.program.fromAssembly(code)
    maxp = font["maxp"]
    maxp.maxZones, maxp.maxTwilightPoints, maxp.maxStorage, maxp.maxFunctionDefs = 2, 0, 0, 0
    maxp.maxInstructionDefs, maxp.maxStackElements, maxp.maxSizeOfInstructions = 0, 64, longest
    font["gasp"].gaspRange = {65535: 15}    # fit to the grid and smooth, at every size
