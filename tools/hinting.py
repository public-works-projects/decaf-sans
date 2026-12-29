"""Generate TrueType instructions that fit letter heights to whole pixels.

Only vertical positions move. For each glyph the script finds the flat or
curved edges at the top and bottom of its strokes, then:
    - puts edges at the baseline, x-height, capital height, ascender or
      descender on the pixel row given by [hinting] in recipe.toml
    - keeps every horizontal stroke at least one pixel thick
    - rounds the remaining strokes, such as the bar of "e", to whole pixels
    - moves accents above capitals along with the letter, without reshaping them
Widths and vertical strokes are left alone.
"""
from array import array
import unicodedata

from fontTools.ttLib import newTable
from fontTools.ttLib.tables.ttProgram import Program

ZONES = ("base", "x", "cap", "asc", "desc")
PLAIN_MARKS = "\u0304\u0307\u0308"     # macron and dots; the others are too small to reshape
TOP, BOTTOM = 1, -1                     # is the edge the top or the bottom of its stroke?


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
            if abs(dx) >= 24 and abs(dy) <= 4:
                side = TOP if dx > 0 else BOTTOM        # ink is to the right of the path
                found.setdefault((contour, side), []).append((a, b))
        start = end + 1
    out = []
    for (_, side), pairs in found.items():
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


def zone_of(y, side, heights):
    for name in ZONES:
        h = heights[name]
        if name in ("base", "desc"):
            if side == BOTTOM and h - 34 <= y <= h + (34 if name == "desc" else 6):
                return name
        elif side == TOP and h - 12 <= y <= h + 34:
            return name


def program(glyph, heights):
    above = accents(glyph, heights["cap"])
    if len(above) == len(glyph.endPtsOfContours):
        above = []
    es = edges(glyph, above)
    if not es:
        return []
    zones = [zone_of(e[0], e[1], heights) for e in es]
    partner = {}                        # top edge <-> bottom edge of the same stroke
    for i, (y, side, x0, x1, _) in enumerate(es):
        if side == TOP:
            below = [j for j, e in enumerate(es) if e[1] == BOTTOM and 60 <= y - e[0] <= 240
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
            code.extend(["PUSH[ ]", str(es[j][4][0]), "MDRP[11000]"])
            align(j)

    fixed = []
    for i, z in enumerate(zones):
        if z and not (partner.get(i) in done):
            code.extend(["PUSH[ ]", f"{es[i][4][0]} {ZONES.index(z)}", "MIAP[0]"])
            align(i); fixed.append(i); follow(i)
    for i in range(len(es) - 1, -1, -1):
        if i in done or (es[i][1] == BOTTOM and i in partner):
            continue
        p, y = es[i][4][0], es[i][0]
        low = [j for j in fixed if es[j][0] < y]
        high = [j for j in fixed if es[j][0] > y]
        if low and high:
            code.extend(["PUSH[ ]", str(es[low[-1]][4][0]), "SRP1[ ]", "PUSH[ ]", str(es[high[0]][4][0]), "SRP2[ ]",
                         "PUSH[ ]", str(p), "IP[ ]"])
        if i in partner:
            code.extend(["PUSH[ ]", str(p), "MDAP[1]"])
            align(i); follow(i)
        elif low and high:
            done.add(i)
    if not done:
        return []
    caps = [i for i in fixed if zones[i] == "cap"]
    if caps:
        for contour in above:
            code.extend(["PUSH[ ]", str(es[caps[0]][4][0]), "SRP1[ ]", "PUSH[ ]", str(contour), "SHC[1]"])
    return code + ["IUP[0]"]


def hint(font, settings):
    heights = {z: settings["heights"][z] for z in ZONES}
    glyf, cmap = font["glyf"], font.getBestCmap()
    skipped = {cmap[ord(c)] for c in settings["skip"]}
    skipped |= {n for u, n in cmap.items() if unicodedata.combining(chr(u)) and chr(u) not in PLAIN_MARKS}
    longest = 0
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.numberOfContours > 0:
            g.program = Program()
            g.program.fromAssembly([] if name in skipped else program(g, heights))
            longest = max(longest, len(g.program.getBytecode()))

    cvt = font["cvt "] = newTable("cvt ")
    cvt.values = array("h", [heights[z] for z in ZONES])
    code = ["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "4", "SCANTYPE[ ]"]
    sizes = settings["pixels"]
    for i in range(1, len(ZONES)):      # by default, round to the nearest pixel
        code += ["PUSH[ ]", f"{i} {i}", "RCVT[ ]", "ROUND[00]", "WCVTP[ ]"]
    for size, rows in sizes.items():
        code += ["MPPEM[ ]", "PUSH[ ]", size, "EQ[ ]", "IF[ ]"]
        for i, row in enumerate(rows, 1):
            code += ["PUSH[ ]", f"{i} {row * 64}", "WCVTP[ ]"]
        code += ["EIF[ ]"]
    small, large = min(map(int, sizes)), settings["max_size"]
    code += ["MPPEM[ ]", "PUSH[ ]", str(small), "LT[ ]", "MPPEM[ ]", "PUSH[ ]", str(large), "GT[ ]", "OR[ ]",
             "IF[ ]", "PUSH[ ]", "1 1", "INSTCTRL[ ]", "EIF[ ]"]
    prep = font["prep"] = newTable("prep")
    prep.program = Program(); prep.program.fromAssembly(code)
    maxp = font["maxp"]
    maxp.maxZones, maxp.maxTwilightPoints, maxp.maxStorage, maxp.maxFunctionDefs = 2, 0, 0, 0
    maxp.maxInstructionDefs, maxp.maxStackElements, maxp.maxSizeOfInstructions = 0, 16, longest
    font["gasp"].gaspRange = {65535: 15}    # fit to the grid and smooth, at every size
