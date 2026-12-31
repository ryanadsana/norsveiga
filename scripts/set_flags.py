import math
import struct
import sys
from copy import copy

import pathops
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import OVERLAP_COMPOUND, GlyphCoordinates, flagOverlapSimple
from fontTools.ttLib.tables.TupleVariation import decompileSharedTuples
from fontTools.varLib.iup import iup_delta
from fontTools.varLib.models import supportScalar

WWS = 1 << 8


def half_up(v):
    return math.floor(v + 0.5)


def masters(font):
    if "fvar" not in font or "gvar" not in font:
        return [None]
    tags = [a.axisTag for a in font["fvar"].axes]
    data = font.reader["gvar"]
    _, _, _, count, offset = struct.unpack(">HHHHL", data[:12])
    locs = [{}] + decompileSharedTuples(tags, count, data, offset)
    seen = {tuple(sorted(loc.items())) for loc in locs}
    for variations in font["gvar"].variations.values():
        for var in variations:
            peak = {tag: p for tag, (lo, p, hi) in var.axes.items() if p}
            key = tuple(sorted(peak.items()))
            if key not in seen:
                seen.add(key)
                locs.append(peak)
    return locs


def varied(font, loc):
    glyf, gvar, hmtx = font["glyf"], font["gvar"], font["hmtx"].metrics
    out = {}
    for name in font.getGlyphOrder():
        coords, ctrl = glyf._getCoordinatesAndControls(name, hmtx, None)
        total = GlyphCoordinates(coords)
        ends = ctrl.endPts if ctrl.numberOfContours >= 1 else list(range(len(ctrl.endPts)))
        for var in gvar.variations.get(name, []):
            scalar = supportScalar(loc, var.axes)
            if not scalar:
                continue
            deltas = var.coordinates
            if None in deltas:
                deltas = iup_delta(deltas, coords, ends)
            total += GlyphCoordinates(deltas) * scalar
        out[name] = [(half_up(x), half_up(y)) for x, y in list(total)[:-4]]
    return out


def draw_varied(font, pts, name, pen, xf=(1, 0, 0, 1, 0, 0)):
    glyf = font["glyf"]
    glyph = glyf[name]
    if glyph.isComposite():
        A, B, C, D, E, F = xf
        for (x, y), comp in zip(pts[name], glyph.components):
            t = getattr(comp, "transform", None)
            a, b, c, d = (t[0][0], t[0][1], t[1][0], t[1][1]) if t is not None else (1, 0, 0, 1)
            draw_varied(font, pts, comp.glyphName, pen,
                        (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D,
                         x * A + y * C + E, x * B + y * D + F))
        return
    if glyph.numberOfContours <= 0:
        return
    g = copy(glyph)
    g.coordinates = GlyphCoordinates(pts[name])
    g.draw(TransformPen(pen, xf), glyf)


def overlaps(rec):
    a, b = pathops.Path(), pathops.Path()
    rec.replay(a.getPen())
    rec.replay(b.getPen())
    a.fillType = pathops.FillType.WINDING
    b.fillType = pathops.FillType.EVEN_ODD
    try:
        diff = pathops.op(pathops.simplify(a, fix_winding=False, keep_starting_points=False),
                          pathops.simplify(b, fix_winding=False, keep_starting_points=False), pathops.PathOp.XOR)
    except pathops.PathOpsError:
        return True
    return abs(diff.area) > 0 or bool(list(diff.segments))


def overlapping(font):
    found = set()
    names = font.getGlyphOrder()
    for loc in masters(font):
        if loc is None:
            gs = font.getGlyphSet()
            for name in names:
                if name in found:
                    continue
                rec = DecomposingRecordingPen(gs)
                gs[name].draw(rec)
                if rec.value and overlaps(rec):
                    found.add(name)
            continue
        pts = varied(font, loc)
        for name in names:
            if name in found:
                continue
            rec = RecordingPen()
            draw_varied(font, pts, name, rec)
            if rec.value and overlaps(rec):
                found.add(name)
    return found


def outlines_key(font):
    glyf = font["glyf"]
    rows = []
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite():
            rows.append((name, tuple((c.glyphName, getattr(c, "x", 0), getattr(c, "y", 0)) for c in g.components)))
        elif g.numberOfContours > 0:
            rows.append((name, tuple(g.coordinates), tuple(g.endPtsOfContours)))
    return hash((tuple(rows), "fvar" in font, font.reader["gvar"] if "gvar" in font.reader else b""))


def set_overlap_flags(font, found):
    glyf = font["glyf"]
    changed = 0
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite():
            for i, comp in enumerate(g.components):
                want = i == 0 and name in found
                flags = (comp.flags | OVERLAP_COMPOUND) if want else (comp.flags & ~OVERLAP_COMPOUND)
                changed += flags != comp.flags
                comp.flags = flags
        elif g.numberOfContours > 0:
            first = g.flags[0]
            g.flags[0] = (first | flagOverlapSimple) if name in found else (first & ~flagOverlapSimple)
            changed += g.flags[0] != first
    return changed


def flagged(font):
    glyf = font["glyf"]
    out = set()
    for name in font.getGlyphOrder():
        g = glyf[name]
        if g.isComposite():
            if g.components and g.components[0].flags & OVERLAP_COMPOUND:
                out.add(name)
        elif g.numberOfContours > 0 and g.flags[0] & flagOverlapSimple:
            out.add(name)
    return out


def finish(path, cache):
    font = TTFont(path)
    os2 = font["OS/2"]
    names = font["name"]
    wws_names = any(r.nameID in (21, 22) for r in names.names)
    if os2.version >= 4 and not wws_names:
        os2.fsSelection |= WWS
    note = ""
    if "glyf" in font:
        key = outlines_key(font)
        if key not in cache:
            cache[key] = overlapping(TTFont(path))
        found = cache[key]
        if "fvar" in font:
            found = found | flagged(font)
        changed = set_overlap_flags(font, found)
        note = f"{len(found)} glyphs overlap, {changed} flags changed"
    font.save(path)
    return note


def main(paths):
    cache = {}
    order = sorted(paths, key=lambda p: p.endswith(".woff2"))
    for path in order:
        print(f"{path}: WWS set; {finish(path, cache) or 'no TrueType outlines'}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
