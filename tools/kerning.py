"""Kerning, worked out from the gaps between Decaf Sans's own letters.

For each pair, the space between the two outlines is measured on many rows. Close
parts count more than distant ones, as they do to the eye. A pair that looks more
open than HH is tightened until it doesn't. The settings are in recipe.toml:

    slack        how much more open than HH a pair may look before it is tightened
    reach        how far up and down an outline counts, for shapes that overhang
    outside      weight of the rows above x-height and below the baseline
    clearance    smallest distance allowed between two letters, accents included
    capitals     strength between two capitals (1 is full)
    step         values are rounded to this many units
    left, right  letters that share one value, the average for the group
    adjust       [left letters, right letters, units] added by eye

Only pairs starting with a capital are kerned. Lowercase, digits and punctuation are not.
"""
import unicodedata
import numpy as np
from fontTools.otlLib.builder import PairPosBuilder, buildValue
from fontTools.pens.basePen import BasePen
from fontTools.ttLib.tables import otTables

ROWS = np.arange(-473, 1900, 20)
FAR = 5000.0


class Lines(BasePen):
    """Record an outline as short straight lines."""
    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.lines = []

    def _moveTo(self, p):
        self.start = self.at = p

    def _lineTo(self, p):
        self.lines.append((self.at, p)); self.at = p

    def _qCurveToOne(self, b, c):
        a = self.at
        for t in np.linspace(0, 1, 9)[1:]:
            self._lineTo(tuple((1 - t) ** 2 * a[i] + 2 * t * (1 - t) * b[i] + t * t * c[i] for i in (0, 1)))

    def _closePath(self):
        self._lineTo(self.start)


def sides(glyphs, name, reach):
    """Free space left and right of the ink on each row, out to the edges of the letter's width."""
    pen = Lines(glyphs); glyphs[name].draw(pen)
    left, right = np.full(len(ROWS), FAR), np.full(len(ROWS), FAR)
    for (x0, y0), (x1, y1) in pen.lines:
        if y0 != y1:
            on = (ROWS >= min(y0, y1)) & (ROWS < max(y0, y1))
            x = x0 + (ROWS[on] - y0) * (x1 - x0) / (y1 - y0)
            left[on] = np.minimum(left[on], x)
            right[on] = np.minimum(right[on], glyphs[name].width - x)
    away = np.abs(ROWS[:, None] - ROWS[None])
    away = np.where(away <= reach, away, FAR)
    return (left[None] + away).min(1), (right[None] + away).min(1)


def squeeze(gap, weight, limit):
    """How far a pair can close up before it looks as tight as `limit`."""
    low, high = 0.0, 500.0
    if (weight / np.maximum(gap, 30) ** 2).sum() >= limit:
        return 0.0
    for _ in range(30):
        mid = (low + high) / 2
        if (weight / np.maximum(gap - mid, 30) ** 2).sum() < limit:
            low = mid
        else:
            high = mid
    return low


def pairs(font, settings):
    """{(left glyph, right glyph): units}, all negative."""
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    letters = {}                                # base letter: [glyph names with that base]
    for code, name in cmap.items():
        base = unicodedata.normalize("NFD", chr(code))[0]
        if base.isascii() and base.isalpha() and unicodedata.category(chr(code)) in ("Lu", "Ll"):
            letters.setdefault(base, []).append(name)
    side = {n: sides(glyphs, n, settings["reach"]) for names in letters.values() for n in names}

    def gap(a, b):
        return side[a][1] + side[b][0]

    weight = np.where((ROWS >= 0) & (ROWS < font["OS/2"].sxHeight), 1, settings["outside"])
    limit = (weight / gap(cmap[ord("H")], cmap[ord("H")]) ** 2).sum()
    extra = {(a, b): v for lefts, rights, v in settings["adjust"] for a in lefts for b in rights}

    def groups(listed, chars):
        listed = [g for g in listed if g[0] in chars]
        return listed + [c for c in chars if c not in "".join(listed)]

    capitals = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    out = {}
    for lefts in groups(settings["left"], capitals):
        for rights in groups(settings["right"], capitals) + groups(settings["right"], capitals.lower()):
            mean = np.mean([squeeze(gap(cmap[ord(a)], cmap[ord(b)]), weight, limit) for a in lefts for b in rights])
            value = max(0, mean - settings["slack"]) * (settings["capitals"] if rights.isupper() else 1)
            for a in lefts:
                for b in rights:
                    for left in letters[a]:
                        for right in letters[b]:
                            room = gap(left, right).min() - settings["clearance"]
                            v = min(value - extra.get((a, b), 0), room)
                            v = int(v // settings["step"] * settings["step"] if v == room else
                                    round(v / settings["step"]) * settings["step"])
                            if v >= 2 * settings["step"]:
                                out[left, right] = -v
    return out


def kern(font, settings):
    """Add the pairs to the font as a `kern` feature. Returns them."""
    found, order = pairs(font, settings), font.getReverseGlyphMap()
    rights = {}
    for (a, b), v in sorted(found.items()):
        rights.setdefault(b, {})[a] = v

    def alike(names, row):                      # glyphs with identical values share a class
        same = {}
        for n in sorted(names, key=order.get):
            same.setdefault(tuple(sorted(row(n).items())), []).append(n)
        return [tuple(g) for g in same.values()]

    lefts = alike({a for a, _ in found}, lambda n: {b: v for (a, b), v in found.items() if a == n})
    builder = PairPosBuilder(font, None)
    builder.lookupflag = 8 if "GDEF" in font else 0     # ignore combining marks
    for first in lefts:
        for second in alike(rights, rights.get):
            v = found.get((first[0], second[0]))
            if v:
                builder.addClassPair(None, first, buildValue({"XAdvance": v}), second, None)
    table = font["GPOS"].table
    table.LookupList.Lookup.append(builder.build())
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
    record = otTables.FeatureRecord()
    record.FeatureTag, record.Feature = "kern", otTables.Feature()
    record.Feature.FeatureParams = None
    record.Feature.LookupListIndex = [table.LookupList.LookupCount - 1]
    record.Feature.LookupCount = 1
    table.FeatureList.FeatureRecord.insert(0, record)   # tags are kept in order: kern, mark, mkmk
    table.FeatureList.FeatureCount += 1
    for script in table.ScriptList.ScriptRecord:
        for lang in [script.Script.DefaultLangSys] + [r.LangSys for r in script.Script.LangSysRecord]:
            if lang:
                lang.FeatureIndex = [0] + [i + 1 for i in lang.FeatureIndex]
                lang.FeatureCount = len(lang.FeatureIndex)
    return found
