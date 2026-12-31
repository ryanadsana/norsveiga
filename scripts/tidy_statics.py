import itertools
import math
import sys
from concurrent.futures import ProcessPoolExecutor

import cffsubr
import pathops
from fontTools.misc.bezierTools import _curve_curve_intersections_t, cubicPointAtT, segmentSegmentIntersections
from fontTools.misc.roundTools import otRound
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

SHARP = 90.0
NEAR = 1e-3
STRAIGHT = 0.01
MARGIN = 3.0
INK = 40.0
SPECK = 20.0
COLINEAR = 0.1
BEND = 4.0


def draw(pen, contours):
    for c in contours:
        n = len(c)
        ons = [i for i, p in enumerate(c) if p[2] is not None]
        if not ons:
            pen.qCurveTo(*[(p[0], p[1]) for p in c], None)
            continue
        s = ons[0]
        pen.moveTo((c[s][0], c[s][1]))
        offs = []
        for k in range(1, n + 1):
            p = c[(s + k) % n]
            if p[2] is None:
                offs.append((p[0], p[1]))
                continue
            xy = (p[0], p[1])
            if p[2] == "line" or not offs:
                pen.lineTo(xy)
            elif p[2] == "curve" and len(offs) == 2:
                pen.curveTo(offs[0], offs[1], xy)
            else:
                pen.qCurveTo(*offs, xy)
            offs = []
        pen.closePath()


def from_recording(rec):
    out, cur = [], None
    for op, args in rec.value:
        if op == "moveTo":
            cur = [[args[0][0], args[0][1], "line"]]
        elif op == "lineTo":
            cur.append([args[0][0], args[0][1], "line"])
        elif op == "curveTo":
            cur += [[args[0][0], args[0][1], None], [args[1][0], args[1][1], None],
                    [args[2][0], args[2][1], "curve"]]
        elif op == "qCurveTo":
            if args[-1] is None:
                cur = [[a[0], a[1], None] for a in args[:-1]]
                continue
            cur += [[a[0], a[1], None] for a in args[:-1]] + [[args[-1][0], args[-1][1], "qcurve"]]
        elif op in ("closePath", "endPath"):
            if len(cur) > 1 and cur[-1][2] is not None and cur[-1][:2] == cur[0][:2]:
                cur[0][2] = cur[-1][2]
                cur.pop()
            out.append(cur)
            cur = None
    return out


def pieces(c):
    n = len(c)
    ons = [i for i, p in enumerate(c) if p[2] is not None]
    out = []
    if not ons:
        mids = [((c[i][0] + c[(i + 1) % n][0]) / 2, (c[i][1] + c[(i + 1) % n][1]) / 2) for i in range(n)]
        return [(mids[i - 1], (c[i][0], c[i][1]), mids[i]) for i in range(n)]
    for k, i in enumerate(ons):
        j = ons[(k + 1) % len(ons)]
        offs = []
        m = (i + 1) % n
        while m != j:
            offs.append(m)
            m = (m + 1) % n
        s, e = (c[i][0], c[i][1]), (c[j][0], c[j][1])
        if not offs:
            out.append((s, e))
        elif c[j][2] == "curve" and len(offs) == 2:
            out.append((s, (c[offs[0]][0], c[offs[0]][1]), (c[offs[1]][0], c[offs[1]][1]), e))
        else:
            start = s
            for q, oi in enumerate(offs):
                cc = (c[oi][0], c[oi][1])
                end = e if q == len(offs) - 1 else ((cc[0] + c[offs[q + 1]][0]) / 2, (cc[1] + c[offs[q + 1]][1]) / 2)
                out.append((start, cc, end))
                start = end
    return out


def _cubic(piece):
    if len(piece) == 3:
        p0, c, p1 = piece
        return (p0, (p0[0] + 2 / 3 * (c[0] - p0[0]), p0[1] + 2 / 3 * (c[1] - p0[1])),
                (p1[0] + 2 / 3 * (c[0] - p1[0]), p1[1] + 2 / 3 * (c[1] - p1[1])), p1)
    return piece


def _box(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _filled(contours, rule=pathops.FillType.WINDING):
    p = pathops.Path()
    draw(p.getPen(), contours)
    p.fillType = rule
    return p


def overlaps(contours):
    try:
        d = pathops.op(pathops.simplify(_filled(contours), fix_winding=False, keep_starting_points=False),
                       pathops.simplify(_filled(contours, pathops.FillType.EVEN_ODD), fix_winding=False,
                                        keep_starting_points=False), pathops.PathOp.XOR)
    except pathops.PathOpsError:
        return None
    if not (abs(d.area) > 0 or list(d.segments)):
        return []
    boxes = []
    for cont in d.contours:
        r = RecordingPen()
        cont.draw(r)
        pts = [p for _, args in r.value for p in args if p is not None]
        if pts:
            boxes.append(_box(pts))
    return boxes or [d.bounds]


def _meet(A, B):
    A, B = _cubic(A), _cubic(B)
    if len(A) == 4 and len(B) == 4:
        try:
            ts = _curve_curve_intersections_t(A, B, precision=1e-7)
        except (ZeroDivisionError, ValueError):
            return []
        return [(cubicPointAtT(*A, t1), t1, t2) for t1, t2 in ts]
    try:
        hits = segmentSegmentIntersections(A, B)
    except (ZeroDivisionError, ValueError):
        return []
    return [(h.pt, h.t1, h.t2) for h in hits if h.t1 is not None and h.t2 is not None]


def _direction(piece, at_end):
    pts = piece[::-1] if at_end else piece
    for q in pts[1:]:
        d = (q[0] - pts[0][0], q[1] - pts[0][1]) if not at_end else (pts[0][0] - q[0], pts[0][1] - q[1])
        if math.hypot(*d) > 1e-9:
            return d
    return None


def _at(piece, t):
    if len(piece) == 2:
        return (piece[0][0] + t * (piece[1][0] - piece[0][0]), piece[0][1] + t * (piece[1][1] - piece[0][1]))
    return cubicPointAtT(*_cubic(piece), t)


def _winding(contours, pt):
    pen = PointInsidePen(None, pt)
    draw(pen, contours)
    return pen.getWinding()


def folds(contours):
    out = []
    for c in contours:
        ps = pieces(c)
        if len(ps) < 2:
            continue
        for k in range(len(ps)):
            A, B = ps[k - 1], ps[k]
            if A[0] == A[-1] or B[0] == B[-1]:
                continue
            u, v = _direction(A, True), _direction(B, False)
            if u is None or v is None:
                continue
            cos = (u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
            if math.degrees(math.acos(max(-1.0, min(1.0, cos)))) <= SHARP:
                continue
            corner = A[-1]
            far = None
            for pt, t1, t2 in _meet(A, B):
                if -1e-9 <= t1 <= 1 + 1e-9 and -1e-9 <= t2 <= 1 + 1e-9:
                    d = math.hypot(pt[0] - corner[0], pt[1] - corner[1])
                    if d >= NEAR and (far is None or d > far[0]):
                        far = (d, pt, t1, t2)
            if far is None:
                continue
            _, pt, t1, t2 = far
            a, b = _at(A, (t1 + 1) / 2), _at(B, t2 / 2)
            inside = [(a[0] * w + b[0] * (1 - w), a[1] * w + b[1] * (1 - w)) for w in (0.5, 0.35, 0.65)]
            if any(abs(_winding(contours, q)) >= 2 for q in inside):
                out.append(_box([pt, corner]))
    return out


def _straight(piece):
    p0, p1 = piece[0], piece[-1]
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy)
    if L == 0:
        return "back" if any(q[:2] != p0[:2] for q in piece[1:-1]) else None
    back = False
    for q in piece[1:-1]:
        if abs((q[0] - p0[0]) * dy - (q[1] - p0[1]) * dx) / L > STRAIGHT:
            return None
        t = ((q[0] - p0[0]) * dx + (q[1] - p0[1]) * dy) / (L * L)
        back = back or t < -1e-9 or t > 1 + 1e-9
    return "back" if back else (p0, p1)


def _common(a, b):
    (a0, a1), (b0, b1) = a, b
    dx, dy = a1[0] - a0[0], a1[1] - a0[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    for q in (b0, b1):
        if abs((q[0] - a0[0]) * uy - (q[1] - a0[1]) * ux) > STRAIGHT:
            return 0.0
    s0 = (b0[0] - a0[0]) * ux + (b0[1] - a0[1]) * uy
    s1 = (b1[0] - a0[0]) * ux + (b1[1] - a0[1]) * uy
    if s1 >= s0:
        return 0.0
    return max(0.0, min(L, s0) - max(0.0, s1))


def needles(contours):
    out = []
    for c in contours:
        ps = pieces(c)
        lines = []
        for piece in ps:
            st = _straight(piece)
            if st == "back":
                out.append(_box(piece))
            elif st is not None:
                lines.append(st)
        for A, B in itertools.combinations(lines, 2):
            ba, bb = _box(A), _box(B)
            if bb[2] < ba[0] - 1 or bb[0] > ba[2] + 1 or bb[3] < ba[1] - 1 or bb[1] > ba[3] + 1:
                continue
            if _common(A, B) > 1e-6:
                xs, ys = sorted(p[0] for p in A + B), sorted(p[1] for p in A + B)
                out.append((xs[1], ys[1], xs[2], ys[2]))
    return out


def slips(contours):
    boxes = overlaps(contours)
    out = [("overlap", None)] if boxes is None else [("overlap", b) for b in boxes]
    out += [("fold", b) for b in folds(contours)]
    out += [("needle", b) for b in needles(contours)]
    return out


def shape(contours):
    try:
        s = pathops.simplify(_filled(contours), fix_winding=True)
    except pathops.PathOpsError:
        return None, None
    kinds = []
    for cont in s.contours:
        q = pathops.Path()
        cont.draw(q.getPen())
        if abs(q.area) >= SPECK:
            kinds.append(0 if q.clockwise else 1)
    return s.area, tuple(sorted(kinds))


def ink(a, b):
    try:
        return abs(pathops.op(_filled(a), _filled(b), pathops.PathOp.XOR).area)
    except pathops.PathOpsError:
        return float("inf")


def _near(contours, box):
    x0, y0, x1, y1 = box[0] - MARGIN, box[1] - MARGIN, box[2] + MARGIN, box[3] + MARGIN
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    out = [(ci, pi) for ci, c in enumerate(contours) for pi, p in enumerate(c) if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
    out.sort(key=lambda k: (math.hypot(contours[k[0]][k[1]][0] - cx, contours[k[0]][k[1]][1] - cy), k))
    return out


def _targets(contours, key, reach):
    c = contours[key[0]]
    x, y = c[key[1]][0], c[key[1]][1]
    out = {(round(x) + dx, round(y) + dy) for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)}
    for k in (-1, 1):
        q = c[(key[1] + k) % len(c)]
        if math.hypot(q[0] - x, q[1] - y) <= 4:
            out.add((round(q[0]), round(q[1])))
    out.discard((x, y))
    return sorted(out)


def _collapses(contours, near):
    keys = set(near)
    out = []
    for ci, c in enumerate(contours):
        n = len(c)
        for start in range(n):
            if (ci, start) not in keys:
                continue
            for length in range(1, min(4, n - 2) + 1):
                run = [(ci, (start + k) % n) for k in range(length)]
                for anchor in ((start - 1) % n, (start + length) % n):
                    to = (round(c[anchor][0]), round(c[anchor][1]))
                    if math.hypot(to[0] - c[start][0], to[1] - c[start][1]) > 2 * MARGIN:
                        continue
                    moves = tuple((key, to) for key in run
                                  if (contours[key[0]][key[1]][0], contours[key[0]][key[1]][1]) != to)
                    if moves:
                        out.append(moves)
    return sorted(set(out))


def _moved(contours, moves):
    new = [[list(p) for p in c] for c in contours]
    for (ci, pi), (x, y) in moves:
        new[ci][pi][0], new[ci][pi][1] = x, y
    return new


def _same(f, g):
    if f[0] != g[0] or f[1] is None or g[1] is None:
        return f == g
    return all(abs(a - b) <= 2.0 for a, b in zip(f[1], g[1]))


def repair(contours):
    if not slips(contours):
        return contours, [], []
    base = shape(contours)
    if base[1] is None:
        return contours, [], slips(contours)
    cur, done = contours, []
    for _ in range(12):
        now = slips(cur)
        if not now:
            break
        kind, box = now[0]
        if box is None:
            break
        near = _near(cur, box)[:10]
        best = None
        for reach, paired in ((1, False), (2, False), (1, True)):
            if paired:
                options = [((k1, t1), (k2, t2)) for k1, k2 in itertools.combinations(near[:6], 2)
                           for t1 in _targets(cur, k1, 1) for t2 in _targets(cur, k2, 1)]
            else:
                options = [((k, t),) for k in near for t in _targets(cur, k, reach)]
                if reach == 1:
                    options += _collapses(cur, near)
            for moves in options:
                new = _moved(cur, moves)
                left = slips(new)
                if len(left) >= len(now) or not all(any(_same(f, g) for g in now) for f in left):
                    continue
                if shape(new)[1] != base[1]:
                    continue
                cost = ink(contours, new)
                if cost > INK:
                    continue
                dist = sum(math.hypot(t[0] - cur[k[0]][k[1]][0], t[1] - cur[k[0]][k[1]][1]) for k, t in moves)
                rank = (len(left), round(cost, 6), round(dist, 6), moves)
                if best is None or rank < best[0]:
                    best = (rank, new, moves, cost)
            if best is not None:
                break
        if best is None:
            break
        done.append((kind, [(k, tuple(cur[k[0]][k[1]][:2]), t) for k, t in best[2]], best[3]))
        cur = best[1]
    return cur, done, slips(cur)


def _heading(a, b):
    return math.atan2(b[1] - a[1], b[0] - a[0])


def _sag(a, b, c):
    span = math.hypot(c[0] - a[0], c[1] - a[1])
    return abs((c[0] - a[0]) * (a[1] - b[1]) - (a[0] - b[0]) * (c[1] - a[1])) / span if span else 0.0


def _semi(a, b):
    deg = math.degrees(_heading(a, b))
    return any(deg != e and abs(deg - e) <= 0.5 for e in (-180, -90, 0, 90, 180))


def _near_straight(a, b, d):
    return (a[2] is not None and b[2] == "line" and d[2] == "line"
            and abs(_heading(a, b) - _heading(b, d)) < COLINEAR)


def straighten(contours):
    out, cut, bent = [], 0, 0
    for c in contours:
        c = [list(p) for p in c]
        i = 0
        while len(c) > 3 and i < len(c):
            a, b, d = c[i - 1], c[i], c[(i + 1) % len(c)]
            if _near_straight(a, b, d):
                if _sag(a, b, d) <= BEND and not _semi(a, d):
                    del c[i]
                    cut += 1
                else:
                    c[i:i + 1] = [[a[0] + (b[0] - a[0]) * 2 / 3, a[1] + (b[1] - a[1]) * 2 / 3, None],
                                  [d[0] + (b[0] - d[0]) * 2 / 3, d[1] + (b[1] - d[1]) * 2 / 3, None]]
                    c[(i + 2) % len(c)][2] = "curve"
                    bent += 1
                i = 0
                continue
            i += 1
        out.append(c)
    return out, cut, bent


def soften(contours):
    out, moved = [[list(p) for p in c] for c in contours], []
    for ci, c in enumerate(out):
        n, i = len(c), 0
        while n > 3 and i < n:
            a, b, d, e = c[i - 1], c[i], c[(i + 1) % n], c[(i + 2) % n]
            off = None
            if b[2] is not None and d[2] == "line" and b[:2] == d[:2]:
                if e[2] == "line" and e[:2] != d[:2]:
                    off, e[2] = (i + 1) % n, "qcurve"
                elif b[2] == "line" and a[2] is not None and a[:2] != b[:2]:
                    off, d[2] = i, "qcurve"
            elif _near_straight(a, b, d) and a[:2] != b[:2]:
                off, d[2] = i, "qcurve"
            if off is None:
                i += 1
                continue
            c[off][2] = None
            moved.append((ci, off))
            i = 0
    return out, moved


def _tt_contours(glyph):
    out, start = [], 0
    for end in glyph.endPtsOfContours:
        idx = list(range(start, end + 1))
        c = []
        for k, i in enumerate(idx):
            on = glyph.flags[i] & 1
            prev_on = glyph.flags[idx[k - 1]] & 1
            c.append([glyph.coordinates[i][0], glyph.coordinates[i][1],
                      ("line" if prev_on else "qcurve") if on else None])
        out.append(c)
        start = end + 1
    return out


class _Lengthy:
    def __init__(self, pen):
        self.pen, self.cur = pen, None

    def moveTo(self, p):
        self.pen.moveTo(p)
        self.cur = p

    def lineTo(self, p):
        if p != self.cur:
            self.pen.lineTo(p)
            self.cur = p

    def curveTo(self, *pts):
        if any(q != self.cur for q in pts):
            self.pen.curveTo(*pts)
            self.cur = pts[-1]

    def closePath(self):
        self.pen.closePath()


def _bounds(contours):
    pen = BoundsPen(None)
    draw(pen, contours)
    return pen.bounds


def tidy(path):
    font = TTFont(path)
    if "fvar" in font:
        return path, None, []
    notes, changed = [], False
    hmtx = font["hmtx"]
    if "glyf" in font:
        glyf = font["glyf"]
        for name in font.getGlyphOrder():
            g = glyf[name]
            if g.isComposite() or g.numberOfContours <= 0:
                continue
            contours = _tt_contours(g)
            new, done, left = repair(contours)
            if left:
                notes.append(f"{name}: not repaired: {[k for k, _ in left]}")
            _, soft = soften(new)
            if not done and not soft:
                continue
            if done:
                g.coordinates = GlyphCoordinates([(int(p[0]), int(p[1])) for c in new for p in c])
                g.recalcBounds(glyf)
                hmtx[name] = (hmtx[name][0], g.xMin)
            if soft:
                starts = [0] + [end + 1 for end in g.endPtsOfContours]
                for ci, i in soft:
                    g.flags[starts[ci] + i] &= ~1
                done = done + [f"colinear points: {len(soft)} off the curve"]
            notes.append(f"{name}: {done}")
            changed = True
    elif "CFF " in font:
        cff = font["CFF "].cff
        top = cff[cff.fontNames[0]]
        strings = top.CharStrings
        private = top.Private
        for name in font.getGlyphOrder():
            rec = RecordingPen()
            strings[name].draw(rec)
            if not rec.value:
                continue
            contours = from_recording(rec)
            new, done, left = repair(contours)
            if left:
                notes.append(f"{name}: not repaired: {[k for k, _ in left]}")
            new, cut, bent = straighten(new)
            if not done and not cut and not bent:
                continue
            if cut or bent:
                done = done + [f"colinear points: {cut} removed, {bent} bent"]
            width = hmtx[name][0]
            pen = T2CharStringPen(None if width == private.defaultWidthX else width - private.nominalWidthX, None)
            draw(_Lengthy(pen), [[[int(p[0]), int(p[1]), p[2]] for p in c] for c in new])
            strings[name] = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs)
            b = _bounds(new)
            hmtx[name] = (width, otRound(b[0]) if b else 0)
            notes.append(f"{name}: {done}")
            changed = True
        if changed:
            cffsubr.subroutinize(font)
    if changed:
        font.save(path)
    return path, changed, notes


def main(paths):
    with ProcessPoolExecutor() as ex:
        for path, changed, notes in ex.map(tidy, paths):
            if changed is None:
                print(f"{path}: variable font, left as it is")
                continue
            print(f"{path}: {sum(1 for n in notes if 'not repaired' not in n)} glyphs tidied", flush=True)
            for n in notes:
                print(f"    {n}")


if __name__ == "__main__":
    main(sys.argv[1:])
