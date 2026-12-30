"""Sector-Zero corrupted enemies (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_enemies_hacker_pack.py -- [build] [sheet] [close=DIR] [name ...]

With no words after `--` it builds everything and renders the sheet. Names are the middle of the
file name (sector_warden, hex_hound, ...) and limit build and close-ups to those enemies.
Godot metres, Y up, every enemy faces +Z. The palette, plates, lathes, crystals and runes come from
the hacker-lore relic builder next door, so the enemies match the props they haunt.
"""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bmesh, bpy, traceback
from contextlib import contextmanager
from math import sin, cos, pi, tau, radians
from mathutils import Matrix, Vector
import build_hacker_lore_pack as kit
from build_hacker_lore_pack import (
    OBS, STONE, TRIM, COB, ONYX, EDGE, IRON, GOLD, BRASS, RUNE, DATA, DEEP, IOL, V1, V2, V3,
    at, part, plate, block, cube, lathe, lathe_z, hoop, spire, gem, trace, rect, disc, inset, area,
    bar, runes, rune_width, spline, moss, bc)

LAB = HERE.parents[1]
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_31_enemies_hacker.png'
kit.OUT = LAB / 'assets/models_v4_pack/enemies_hacker'
kit.BUDGET = (900, 12000)
# texture, colour, metal, rough, emission, metres per tile, gain
kit.PAINT.update({
    'OnyxMid':    (None, '3b2f6b', .20, .36, 0, 1, 1),
    'IndigoSilk': (None, '1c1a5c', 0, .62, 0, 1, 1),
    'IndigoFold': (None, '312c93', 0, .58, 0, 1, 1),
    'ShadowGlow': (None, '3a1f9a', 0, .50, .55, 1, 1),
})
MID, SILK, FOLD, HAZE = 'OnyxMid', 'IndigoSilk', 'IndigoFold', 'ShadowGlow'


# ---------------------------------------------------------------- extra tools for bodies

_face = kit.face
def face(m, pts, smooth=0):
    """kit.face, tolerant of collapsed corners and of mirrored frames."""
    q = []
    for p in map(Vector, pts):
        if not q or (p - q[-1]).length > 1e-5:
            q.append(p)
    if len(q) > 1 and (q[0] - q[-1]).length < 1e-5:
        q.pop()
    if len(q) < 3:
        return
    if kit.XF[-1].determinant() < 0:
        q.reverse()
    _face(m, q, smooth)
kit.face = face


@contextmanager
def frame(m):
    kit.XF.append(kit.XF[-1] @ m)
    try:
        yield
    finally:
        kit.XF.pop()


def side(s):
    """side(-1) mirrors everything inside across x = 0."""
    return frame(Matrix.Diagonal((s, 1, 1, 1)))


def look(pos, normal, up=(0, 1, 0)):
    """A frame at pos whose +Z runs along normal and whose +Y leans to up."""
    z = Vector(normal).normalized()
    x = Vector(up).cross(z).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(pos)
    return frame(m)


def aim(a, b, front=(0, 0, 1)):
    """A frame at a whose +Y points at b."""
    y = (Vector(b) - Vector(a)).normalized()
    x = y.cross(Vector(front)).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = Vector(a)
    return frame(m)


def obsid(n):       # plain volcanic glass, brighter on top
    return EDGE if n.y > .62 else MID if n.y > .05 else ONYX


def ame(n):
    return V1 if n.y > .35 else V2 if n.y > -.25 else V3


def hexed(n):       # hex-plated flanks with polished top planes
    return EDGE if n.y > .80 else OBS


def turned(m, pts, c):
    """Face looking away from c; m may choose a material from the model-space normal."""
    pts = [Vector(p) for p in pts]
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(b)
    if n.length < 1e-10:
        return
    if n.dot(sum(pts, Vector()) / len(pts) - Vector(c)) < 0:
        pts.reverse()
        n = -n
    face(m((kit.XF[-1].to_3x3() @ n).normalized()) if callable(m) else m, pts)


def hull(m, pts, pair=False):
    """Convex solid round the points. pair=True adds their mirror images in x."""
    pts = [Vector(p) for p in pts]
    if pair:
        pts += [Vector((-p.x, p.y, p.z)) for p in pts if abs(p.x) > 1e-6]
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts, edges=bm.edges)
    c = sum(pts, Vector()) / len(pts)
    for f in bm.faces:
        turned(m, [v.co for v in f.verts], c)
    bm.free()


def skin(m, rows, caps=True):
    rows = [[Vector(p) for p in r] for r in rows]
    mid = [sum(r, Vector()) / len(r) for r in rows]
    for i in range(len(rows) - 1):
        a, b, c = rows[i], rows[i + 1], (mid[i] + mid[i + 1]) / 2
        for j in range(len(a)):
            turned(m[i] if isinstance(m, list) else m, [a[j - 1], a[j], b[j], b[j - 1]], c)
    if caps:
        for r, c, k in ((rows[0], mid[1], 0), (rows[-1], mid[-2], -1)):
            turned(m[k] if isinstance(m, list) else m, r, c)


def limb(m, path, r, n=6, front=(0, 0, 1), turn=0):
    """Faceted tapering tube. A radius may be (across, along front)."""
    path = [Vector(p) for p in path]
    rows = []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        u = Vector(front) - t * t.dot(Vector(front))
        u.normalize()
        w = u.cross(t)
        q = r[i] if isinstance(r, (list, tuple)) else r
        a, b = q if isinstance(q, tuple) else (q, q)
        rows.append([p + w * a * sin(j * tau / n + turn) + u * b * cos(j * tau / n + turn) for j in range(n)])
    skin(m, rows)


def cuff(m, a, b, t, r, h=.05, n=6, turn=0):
    """Metal band round a limb, at fraction t from a to b."""
    a, b = Vector(a), Vector(b)
    p, d = a.lerp(b, t), (b - a).normalized() * h / 2
    limb(m, [p - d, p + d], [r, r], n, turn=turn)


def ribbon(pts, outs, widths, m=SILK, trim=GOLD, back=FOLD, th=.012, rim=.014, text='', tm=RUNE, start=.1, size=.6):
    """Cloth strip with metal hems; `outs` say which way its lettered side looks."""
    pts, outs = [Vector(p) for p in pts], [Vector(o) for o in outs]
    N = len(pts)
    fr = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, N - 1)] - pts[max(i - 1, 0)]).normalized()
        w = t.cross(outs[i]).normalized()
        fr.append((p, w, w.cross(t)))
    rows = []
    for (p, w, n), wd in zip(fr, widths):
        h, e = wd / 2, min(rim, wd * .3)
        rows.append([[p + w * s + n * k * th / 2 for s in (-h, -h + e, h - e, h)] for k in (1, -1)])
    for i in range(N - 1):
        (af, ab), (bf, bb) = rows[i], rows[i + 1]
        for j in range(3):
            face(m if j == 1 else trim, [af[j], af[j + 1], bf[j + 1], bf[j]])
            face(back if j == 1 else trim, [ab[j + 1], ab[j], bb[j], bb[j + 1]])
        c = (pts[i] + pts[i + 1]) / 2
        for j in (0, 3):
            turned(trim, [af[j], ab[j], bb[j], bf[j]], c)
    for k, q in ((0, 1), (-1, -2)):
        f, b = rows[k]
        turned(trim, [f[0], f[3], b[3], b[0]], pts[q])
    if text:
        run = [0]
        for a, b in zip(pts, pts[1:]):
            run.append(run[-1] + (b - a).length)
        def surf(x, y, z):
            x = min(max(x, 0), run[-1] - 1e-4)
            i = next(i for i in range(N - 1) if run[i + 1] >= x)
            f = (x - run[i]) / (run[i + 1] - run[i])
            p, w, n = (u.lerp(v, f) for u, v in zip(fr[i], fr[i + 1]))
            return p - w * y + n * (z + th / 2)
        h = min(widths[1:-2]) * size
        runes(tm, text, run[-1] * start, -h / 2, h, .005, surf, .15)


def lerp(a, b, t):
    return Vector(a).lerp(Vector(b), t)


def bits(spots, m=DATA):
    """Loose cubes: the places where the body has stopped being solid."""
    for x, y, z, s in spots:
        with at(x, y, z, ry=20 * x, rx=8):
            cube(m, s, edge=RUNE)


def framed(outline, floor=OBS, w=.02, z0=-.02, z1=.02, metal=GOLD):
    """Metal-rimmed plate with a sunken centre."""
    plate(metal, outline, z0, z1, .007, pockets=[(inset(outline, w), .008, floor, BRASS)])


# ---------------------------------------------------------------- 1. sector warden

def warden():
    part('Warden_Body')
    for s in (1, -1):
        with side(s):
            hull(hexed, [(.10, 0, .30), (.35, 0, .30), (.40, 0, -.17), (.08, 0, -.17), (.13, .09, .31), (.32, .09, .31),
                         (.13, .21, .10), (.33, .21, .10), (.12, .21, -.13), (.35, .21, -.13)])
            hull(GOLD, [(.09, 0, .22), (.36, 0, .22), (.12, 0, .36), (.33, 0, .36), (.11, .115, .24), (.34, .115, .24), (.15, .07, .36), (.30, .07, .36)])
            block(RUNE, .235, .19, -.01, .17, .06, .18, .01)
            hull(hexed, [(.13, .24, .10), (.34, .24, .10), (.13, .24, -.12), (.34, .24, -.12), (.235, .26, .15),
                         (.09, .52, .13), (.38, .52, .13), (.10, .54, -.15), (.37, .54, -.15), (.235, .60, .19)])
            block(GOLD, .235, .235, -.01, .25, .04, .26, .01, cut=.04)
            limb(ONYX, [(.23, .54, -.01), (.17, .92, 0)], [.115, .14])
            with look((.235, .60, .165), (.12, .12, 1)):
                plate(GOLD, disc(0, 0, .105, 6), -.05, .035, .02)
                plate(RUNE, disc(0, 0, .042, 4), .03, .052, .015, back=False)
            with look((.265, .82, .165), (.45, .16, 1)):       # tassets
                framed([(-.125, .13), (-.115, -.14), (0, -.21), (.115, -.14), (.125, .13)][::1], OBS)
                bar(RUNE, 0, -.12, 0, .04, .014, .016)
                bar(RUNE, 0, .04, .05, .08, .014, .016)
            with look((.31, .82, -.10), (1, .14, -.45)):
                framed([(-.12, .12), (-.10, -.15), (.10, -.15), (.12, .12)], OBS)
    block(ONYX, 0, .84, 0, .44, .16, .30, .03, cut=.06)
    block(GOLD, 0, .93, 0, .60, .075, .40, .015, cut=.09)
    with at(0, .968, .20):
        plate(BRASS, disc(0, 0, .075, 8), -.02, .025, .01)
        plate(IOL, disc(0, 0, .040, 4), .02, .042, .012, back=False)
    with look((0, .74, .20), (0, .06, 1)):          # tabard, split like a torn label
        plate(V3, [(-.11, .19), (-.105, -.22), (-.05, -.17), (.0, -.30), (.05, -.20), (.10, -.26), (.11, .19)], -.008, .012, .006, GOLD)
        runes(RUNE, '0', -.043, .02, .12, .016, weight=.16)
        runes(IOL, 'e', -.043, -.14, .12, .016, weight=.16)
    limb(IRON, [(0, .99, 0), (0, 1.12, 0)], [(.20, .15), (.22, .16)], 8)
    block(RUNE, 0, 1.035, 0, .43, .022, .32, .003, cut=.11)
    # Cuirass
    hull(hexed, [(.24, 1.08, .17), (.20, 1.08, -.17), (.40, 1.36, .25), (.44, 1.38, -.05), (.37, 1.38, -.27),
                 (.33, 1.62, .15), (.36, 1.62, -.12), (.18, 1.66, .13), (.18, 1.67, -.18), (.12, 1.32, .285)], True)
    limb(GOLD, [(0, 1.08, 0), (0, 1.13, 0)], [(.285, .205), (.305, .215)], 8, turn=pi / 8)
    limb(GOLD, [(0, 1.63, -.01), (0, 1.70, -.01)], [.215, .175], 8, turn=pi / 8)
    with look((0, 1.37, .268), (0, .03, 1)):        # the drive hub it has for a heart
        plate(GOLD, disc(0, 0, .155, 12), -.05, .035, .015, pockets=[(disc(0, 0, .118, 12), .022, ONYX, BRASS)])
        plate(DATA, disc(0, 0, .062, 6), .01, .055, .025, RUNE, back=False)
        for k in range(3):
            plate(RUNE, kit.sector(.082, .102, k * tau / 3 + .3, k * tau / 3 + 1.7, 3), .012, .020, .003, back=False)
    for s in (1, -1):
        with side(s):
            limb(GOLD, [(.15, 1.45, .270), (.25, 1.52, .235), (.31, 1.60, .175)], [.018, .018, .014], 4)
            limb(RUNE, [(.16, 1.30, .275), (.25, 1.26, .245), (.27, 1.15, .212)], [.011, .011, .009], 4)
            hull(GOLD, [(.38, 1.56, .13), (.38, 1.56, -.14), (.42, 1.36, .11), (.42, 1.36, -.12), (.52, 1.55, .09), (.52, 1.55, -.10), (.53, 1.44, 0)])
    limb(IOL, [(.36, 1.55, .17), (.30, 1.44, .245), (.34, 1.37, .25), (.27, 1.25, .235), (.29, 1.17, .205)], [.004, .017, .010, .016, .003], 4)
    with at(0, 1.38, -.25, ry=180):                 # vented back
        plate(IRON, rect(-.17, -.18, .17, .18, .04), -.03, .06, .02, pockets=[(rect(-.12, .09 - .085 * i, .12, .125 - .085 * i), .03, RUNE, ONYX) for i in range(3)])

    part('Warden_Helm', (0, 1.68, 0))
    block(ONYX, 0, 1.66, .0, .22, .36, .23, .02, cut=.05)
    block(RUNE, 0, 1.815, .02, .285, .055, .275, .004, cut=.06)
    hull(hexed, [(.10, 1.67, .15), (.12, 1.67, -.13), (.165, 1.81, .12), (.165, 1.81, -.15), (0, 1.69, .22), (0, 1.81, .225), (.10, 1.81, -.18)], True)
    hull(hexed, [(.17, 1.873, .12), (.17, 1.873, -.15), (0, 1.873, .235), (.10, 1.873, -.18), (.125, 2.01, .06), (.12, 2.02, -.12), (0, 2.045, .09), (0, 2.05, -.13)], True)
    hull(GOLD, [(.178, 1.868, .12), (.178, 1.91, .115), (0, 1.862, .262), (0, 1.925, .245), (.10, 1.868, .10), (0, 1.88, .12)], True)
    hull(GOLD, [(.020, 1.70, .225), (.020, 1.87, .24), (.012, 1.70, .255), (.012, 1.88, .268), (.02, 1.68, .19)], True)
    for i in range(3):
        for s in (1, -1):
            with look((s * (.075 + .0 * i), 1.785 - .035 * i, .19 - .004 * i), (s * .62, -.12, 1)):
                bar(ONYX if i else RUNE, -.035, 0, .035, 0, .011, .006)
    with at(0, 0, 0, ry=90):                        # crest cut like a sector out of a platter
        plate(GOLD, [(-.13, 1.98), (.17, 1.94), (.235, 2.03), (.16, 2.05), (.15, 2.12), (.055, 2.12), (.03, 2.16), (-.12, 2.16), (-.16, 2.06)], -.018, .018, .008, BRASS, bback=.008)
    for s in (1, -1):
        with side(s):
            limb(V1, [(.14, 1.95, -.03), (.225, 2.00, -.05), (.245, 2.12, -.09)], [.040, .030, .002], 4)

    def arm(s, name, shoulder, elbow, wrist, grip):
        part(name, (s * shoulder[0], shoulder[1], shoulder[2]))
        with side(s):
            limb(ONYX, [shoulder, elbow], [.095, .085])
            cuff(GOLD, shoulder, elbow, .45, .112, .05)
            hull(GOLD, [Vector(elbow) + Vector(p) * .115 for p in [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (.2, .1, -1.5), (.7, .7, 0), (.7, -.7, 0)]])
            e, w = lerp(elbow, wrist, .16), Vector(wrist)
            limb(OBS, [e, lerp(e, w, .55), w], [.095, .155, .135], 6)
            cuff(GOLD, e, w, .12, .12, .04)
            cuff(GOLD, e, w, .93, .152, .055)
            cuff(RUNE, e, w, .60, .160, .018)
            with aim(w, w + (w - e), grip):
                hull(obsid, [(.095, 0, .09), (.095, 0, -.09), (.115, .11, .085), (.115, .11, -.075), (.08, .17, .06), (.08, .17, -.05)], True)
                for k in range(4):
                    x = -.081 + .054 * k
                    hull(EDGE if k % 2 else MID, [(x + a, y, z) for a in (-.024, .024) for y, z in ((.09, .075), (.16, .06), (.175, .115), (.10, .145), (.07, .12))])
                    plate_at = (x, .165, .09)
                    with look(plate_at, (0, 1, .4), (0, 0, 1)):
                        plate(GOLD, rect(-.020, -.022, .020, .022), 0, .018, .008, back=False)
    arm(1, 'Warden_ArmL', (.50, 1.47, 0), (.66, 1.17, -.02), (.69, .90, .14), (-.5, 0, 1))
    arm(-1, 'Warden_ArmR', (.50, 1.47, 0), (.70, 1.21, .02), (.775, 1.055, .22), (.1, 1, .3))

    for s, name in ((1, 'Warden_PauldronL'), (-1, 'Warden_PauldronR')):
        pos = (s * .64, 1.735, .06)
        part(name, pos)
        with look(pos, (s * .62, .40, .80), (-s * .42, 1, 0)):
            W = .235
            body = [(-W, -W), (W, -W), (W, W - .075), (W - .075, W), (-W, W)]
            plate(OBS, body, -.05, .032, .02, EDGE, bback=.02, pockets=[(rect(-W + .025, -W + .025, -W + .058, -W + .058), .03, RUNE, EDGE), (rect(W - .058, -W + .025, W - .025, -W + .058), .03, ONYX, EDGE)])
            plate(GOLD, rect(-.125, .035, .115, W + .014, .01), -.03, .055, .012, pockets=[(rect(.020, .070, .080, W - .02), .018, RUNE, BRASS)])
            for i in range(3):
                bar(BRASS, -.10, .085 + .045 * i, -.02, .085 + .045 * i, .012, .0565)
            plate(GOLD, rect(-.150, -.185, .150, .000, .015), .02, .046, .008, back=False, pockets=[(rect(-.134, -.169, .134, -.016), .008, V3, BRASS)])
            runes(RUNE, 'b0d' if s > 0 else '1ec', -rune_width('b0d', .10) / 2, -.143, .10, .042, weight=.17)
            with at(0, 0, -.05, ry=180):
                plate(BRASS, disc(0, 0, .11, 8), -.01, .02, .01, back=False)
                plate(RUNE, disc(0, 0, .045, 4), .018, .030, .008, back=False)
        bits([(s * .515, 1.60, .05, .045), (s * .60, 1.565, -.04, .035), (s * .87, 1.90, -.08, .055), (s * .93, 1.79, -.13, .035)])

    part('Warden_Halberd', (-.83, 1.10, .36))
    with at(-.83, 0, .36, ry=-14):
        lathe(IRON, [(0, .012, GOLD), (.07, .042, GOLD), (.12, .030, GOLD), (.13, .024), (1.44, .024), (1.45, .044, GOLD), (1.49, .050, GOLD), (1.54, .034, GOLD), (1.94, .030, OBS), (1.96, .046, GOLD), (2.00, .030, GOLD)], 6)
        for y in (.42, .74, 1.27):
            lathe_y(GOLD, y, .034, .045)
        blade = [(-.02, 1.55), (-.02, 1.91), (-.13, 1.93), (-.15, 1.99), (-.23, 1.98), (-.36, 2.10), (-.385, 1.95), (-.345, 1.93), (-.42, 1.83), (-.425, 1.70), (-.375, 1.68), (-.40, 1.55), (-.33, 1.37), (-.255, 1.47), (-.20, 1.46), (-.16, 1.56)]
        pock = []
        for p in ([(-.06, 1.80), (-.16, 1.80), (-.22, 1.87), (-.31, 1.87)], [(-.06, 1.73), (-.24, 1.73), (-.29, 1.78), (-.36, 1.78)], [(-.06, 1.66), (-.18, 1.66), (-.24, 1.59), (-.33, 1.59)]):
            q = trace(p, .020)
            pock.append((q if area(q) > 0 else q[::-1], .010, RUNE, ONYX))
        plate(OBS, blade, 0, .030, .020, RUNE, pock, back=False)
        with at(ry=180):
            flip = [(-x, y) for x, y in blade[::-1]]
            plate(OBS, flip, 0, .030, .020, RUNE, back=False, pockets=[([(-x, y) for x, y in h[::-1]], d, a, b) for h, d, a, b in pock])
        plate(GOLD, [(.02, 1.62), (.12, 1.63), (.16, 1.55), (.27, 1.52), (.20, 1.66), (.24, 1.74), (.10, 1.77), (.02, 1.84)], -.020, .020, .010, BRASS, bback=.010)
        with at(0, 1.99, 0):
            spire(.25, .042, 4, .72, (DATA, RUNE), 0)
    kit.export('enemy_sector_warden_v4')


def lathe_y(m, y, r, h, n=6):
    with at(0, y - h / 2, 0):
        lathe(m, [(0, r * .85), (h * .3, r), (h * .7, r), (h, r * .85)], n)


# ---------------------------------------------------------------- 2. bit crawler

def crawler():
    part('Crawler_Thorax')
    hull(obsid, [(.10, .22, .22), (.15, .30, .16), (.09, .41, .15), (.12, .22, -.10), (.17, .31, -.06), (.10, .43, -.05), (.06, .19, .05), (.06, .34, .26)], True)
    for i, (z, y, w, k) in enumerate([(.14, .375, .155, 16), (.045, .41, .185, 4), (-.055, .425, .165, -10)]):    # overlapping scutes
        with at(0, y, z, rx=k):
            hull(lambda n: GOLD if n.y > .25 else BRASS, [(w, -.075, .02), (w * .96, -.06, -.06), (w * .62, .035, .045), (w * .60, .040, -.075), (0, .062, .070), (0, .070, -.085), (w * .5, -.02, .075)], True)
        with at(0, y + .066 * cos(radians(k)), z, rx=k - 88):
            plate(RUNE, disc(0, -.0, .026, 4), 0, .014, .008, back=False)
    limb(BRASS, [(0, .34, -.10), (0, .36, -.19)], [.10, .085], 8)
    limb(RUNE, [(0, .35, -.125), (0, .355, -.145)], [.105, .105], 8)

    part('Crawler_Head', (0, .31, .22))
    limb(ONYX, [(0, .31, .18), (0, .30, .28)], [.08, .08], 6, (0, 1, 0))
    hull(lambda n: GOLD if n.y > .3 else BRASS if n.y > -.2 else ONYX,
         [(.09, .25, .25), (.135, .31, .27), (.075, .385, .24), (.10, .25, .37), (.115, .31, .39), (.05, .36, .38), (.04, .25, .43), (.04, .31, .44)], True)
    for s in (1, -1):
        with side(s):
            for x, y, z, r in [(.112, .330, .355, .030), (.080, .358, .375, .021), (.055, .322, .432, .019), (.127, .305, .305, .017)]:
                with look((x, y, z), (x * 7, .45, .75)):
                    plate(RUNE, disc(0, 0, r, 6), -.01, r * .55, r * .4, DATA, back=False)
            # Pincers: brass knuckle, then lit crystal
            limb(GOLD, [(.09, .27, .35), (.155, .265, .42), (.175, .26, .455)], [.034, .042, .034], 6, (0, 1, 0))
            limb(lambda n: RUNE if n.y > -.3 else DATA, [(.17, .26, .44), (.195, .255, .51), (.155, .245, .59), (.045, .235, .645)],
                 [(.030, .024), (.036, .026), (.026, .018), (.002, .002)], 4, (0, 1, 0))
            hull(RUNE, [(.165, .255, .53), (.165, .240, .56), (.175, .25, .56), (.115, .245, .53)])
            limb(BRASS, [(.045, .38, .33), (.075, .50, .40), (.11, .54, .50)], [.012, .009, .005], 4)
            with at(.115, .545, .51):
                gem(.055, .018, 4, waist=.006)

    part('Crawler_Memory', (0, .38, -.20))
    prof = [(-.185, .085), (-.27, .185), (-.40, .215), (-.50, .160), (-.575, .060)]
    rows = [[(r * 1.08 * sin(a), .425 + .10 * (-z - .18) + r * .95 * cos(a), z) for a in [j * tau / 8 + pi / 8 for j in range(8)]] for z, r in prof]
    tones = [V1, V2, DATA, V2, V3, V2, DEEP, V3]
    c = [sum(map(Vector, r), Vector()) / 8 for r in rows]
    for i in range(4):
        for j in range(8):
            q = [Vector(v) for v in (rows[i][j - 1], rows[i][j], rows[i + 1][j], rows[i + 1][j - 1])]
            mid, cc = sum(q, Vector()) / 4, (c[i] + c[i + 1]) / 2
            turned(tones[(j + 3 * i) % 8], q, cc)
            if i in (1, 2) and (j + i) % 2:         # stored bits, lit behind the facet
                n = (q[1] - q[0]).cross(q[3] - q[0]).normalized()
                n = n if n.dot(mid - cc) > 0 else -n
                turned(RUNE, [mid + (v - mid) * .48 + n * .004 for v in q], cc)
    turned(V3, rows[0], c[1])
    for i in (1, 2, 3):
        z, r = prof[i]
        y = .425 + .10 * (-z - .18)
        limb(GOLD, [(0, y, z - .013), (0, y, z + .013)], [(r * 1.08 + .012, r * .95 + .012)] * 2, 8, (0, 1, 0), pi / 8)
    limb(GOLD, [(0, .462, -.555), (0, .475, -.60)], [.068, .045], 8, (0, 1, 0), pi / 8)
    for a in (0, 52, -52):
        with at(0, .445, -.40, rz=a):
            with at(0, .19, 0, rx=-24):
                spire(.115 if not a else .10, .036, 5, .6, (RUNE, DATA, V1), -.03)
    bits([(.24, .60, -.52, .032), (.17, .66, -.56, .022), (-.25, .56, -.55, .026)])

    for i, (z, kz, fz, kx, fx) in enumerate([(.13, .24, .40, .36, .50), (.03, .02, .02, .41, .60), (-.07, -.24, -.40, .37, .53)]):
        for s in (1, -1):
            hip, knee = Vector((.13, .285, z)), Vector((kx, .50 + .02 * (i == 1), kz))
            shin, foot = Vector((fx * .93, .20, lerp((0, 0, kz), (0, 0, fz), .72).z)), Vector((fx, 0, fz))
            part(f'Crawler_Leg{"LR"[s < 0]}{i + 1}', (s * hip.x, hip.y, hip.z))
            with side(s):
                limb(MID, [hip, knee], [.036, .027], 5, (0, 1, 0))
                cuff(GOLD, hip, knee, .22, .045, .045)
                with aim(hip, knee, (0, 1, 0)):
                    hull(GOLD, [(.030, .12, .015), (-.030, .12, .015), (.034, .27, .02), (-.034, .27, .02), (0, .14, .052), (0, .33, .046)])
                hull(BRASS, [knee + Vector(p) * .043 for p in [(1, 0, 0), (-1, 0, 0), (0, 1.5, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]])
                limb(obsid, [knee, shin], [.030, .034], 5, (1, 0, 0))
                cuff(RUNE, knee, shin, .55, .037, .016, 5)
                cuff(GOLD, knee, shin, .97, .040, .035, 5)
                limb(V1, [shin, foot], [.029, .0015], 4, (1, 0, 0))
    kit.export('enemy_bit_crawler_v4')


# ---------------------------------------------------------------- 3. cipher shade

def oval(y, rx, rz, n, z=0, turn=0, wob=0):
    return [((rx + wob * (j % 2)) * sin(j * tau / n + turn), y - .6 * wob * (j % 2), z + (rz + wob * (j % 2)) * cos(j * tau / n + turn)) for j in range(n)]


def shade():
    part('Shade_ShadowBase')
    star = [(.44 + .05 * sin(3 * a) + (.055 if k % 2 else 0)) for k, a in enumerate(i * tau / 24 for i in range(24))]
    pt = lambda k, f, y: (star[k] * f * sin(k * tau / 24), y, star[k] * f * cos(k * tau / 24))
    skin([ONYX, HAZE, ONYX], [[pt(k, f, y) for k in range(24)] for f, y in ((1, 0), (.985, .010), (.90, .016), (.60, .022))])
    for r, n, m in ((.385, 24, IOL), (.255, 18, RUNE)):
        for i in range(n):
            if i % 6 != 5:          # broken summoning ring
                a, b = i * tau / n, (i + 1) * tau / n
                y = .0245 if r < .3 else .0215
                face(m, [(q * sin(t), y, q * cos(t)) for q, t in ((r - .007, a), (r + .007, a), (r + .007, b), (r - .007, b))])

    part('Shade_Body', (0, 1.2, 0))
    skin([SILK, SILK, FOLD, SILK, ONYX, ONYX], [oval(1.66, .10, .10, 10), oval(1.50, .20, .14, 10), oval(1.28, .19, .14, 10), oval(1.02, .13, .10, 10, -.02),
         oval(.74, .15, .12, 10, -.05), oval(.50, .10, .08, 10, -.10), oval(.30, .012, .012, 10, -.17)])
    # Robe: two layers of hanging code strips that peel away at the hem.
    words = ['c0de1f', '1ab0fe', 'h0g1ca', 'fe0dba', 'b1c0eg', '0f1hd', 'dab0c1']
    for layer, count, w, y1, lift, r1 in ((0, 7, .185, .30, 0, .30), (1, 7, .15, .52, .035, .40)):
        for i in range(count):
            a0 = (i + .5 * layer) * tau / count
            y_end = y1 + .10 * sin(i * 2.4 + layer)
            pts, outs, wid = [], [], []
            for k in range(10):
                t = k / 9
                a = a0 + .75 * t * t
                r = lift + (.155 + .075 * sin(pi * min(1, t * 1.9)) + (r1 - .13) * t ** 2.4)
                e = 1.32 - .12 * t
                pts.append((r * e * sin(a), 1.54 + (y_end - 1.54) * t, r * cos(a) - .17 * t * t))
                outs.append((sin(a), .25 * t, cos(a)))
                wid.append(w * (1 + .35 * t) if t < .8 else w * 1.28 * (1.02 - t) / .24 + .004)
            ribbon(pts, outs, wid, SILK if layer else FOLD, GOLD if layer else BRASS, ONYX, text=words[i] if layer or i in (0, 6, 1) else '', tm=RUNE if layer else GOLD, start=.16, size=.50)
    # Mantle and gold collar
    skin([FOLD, SILK, GOLD], [oval(1.70, .115, .125, 14, -.01), oval(1.58, .25, .18, 14), oval(1.455, .355, .235, 14, 0, 0, .0), oval(1.43, .365, .245, 14, 0, 0, .022)], False)
    skin(ONYX, [[(x, y - .012, z) for x, y, z in oval(1.44, .35, .23, 14)], oval(1.50, .02, .02, 14)], False)
    for r, y, h in ((.150, 1.655, .028), (.185, 1.625, .018)):
        with at(0, y, 0, rx=6):
            hoop(GOLD, GOLD, BRASS, r - .02, r + .012, h, n=14)
    with look((0, 1.52, .225), (0, .35, 1)):
        plate(GOLD, disc(0, 0, .070, 6), -.02, .02, .012, pockets=[(disc(0, 0, .046, 6), .010, ONYX, BRASS)])
        plate(RUNE, disc(0, 0, .028, 4), .01, .034, .018, DATA, back=False)

    part('Shade_Hood', (0, 1.66, 0))
    def arc(w, h, cy, z, peak=0, back=0, a1=2.45, n=11):
        out = []
        for j in range(n):
            a = -a1 + 2 * a1 * j / (n - 1)
            top = max(0, cos(a)) ** 3
            out.append(Vector((w * sin(a), cy + h * cos(a) + peak * top, z + back * top)))
        return out
    def shell(m, a, b, c, inward=False):
        for j in range(1, len(a)):
            q = [a[j - 1], a[j], b[j], b[j - 1]]
            n = (q[2] - q[0]).cross(q[3] - q[1])
            out = n.dot(sum(q, Vector()) / 4 - Vector(c)) > 0
            face(m, q if out != inward else q[::-1])
    rim0, rim1 = arc(.150, .180, 1.815, .155, .02, .045), arc(.178, .210, 1.81, .165, .03, .055)
    rim2, mid = arc(.192, .218, 1.805, .135, .035, .05), arc(.205, .205, 1.79, .0, .055, .02)
    rear, tail = arc(.150, .160, 1.79, -.135, .085, -.02), arc(.030, .035, 1.86, -.245, .13, -.03)
    ctr = (0, 1.79, 0)
    shell(GOLD, rim0, rim1, ctr); shell(GOLD, rim1, rim2, ctr)
    shell(SILK, rim2, mid, ctr); shell(FOLD, mid, rear, ctr); shell(SILK, rear, tail, ctr)
    turned(FOLD, tail, ctr)
    deep = arc(.125, .150, 1.815, .045, .01, 0)
    shell(ONYX, rim0, deep, ctr, True)
    # No face. A polished blank, faintly lit from below, with one unread mark.
    ov = lambda f, z: [Vector((.128 * f * sin(j * tau / 12), 1.795 + .158 * f * cos(j * tau / 12), z)) for j in range(12)]
    a, b = ov(1, .040), ov(.62, .088)
    for j in range(12):
        face(ONYX if 3 < j < 10 else MID, [a[j], a[j - 1], b[j - 1], b[j]])
    face(MID, b[::-1])
    with at(0, 1.80, .090):
        for r, k in ((.050, 0), (.030, 2)):
            for q in range(4):
                if q != k:
                    kit.cap(RUNE, kit.sector(r - .005, r + .005, q * pi / 2 + .18, (q + 1) * pi / 2 - .18, 3), .002)
        bar(RUNE, 0, -.085, 0, -.062, .009, .002)
        bar(RUNE, 0, .062, 0, .085, .009, .002)
    for s in (1, -1):               # cheek ribbons falling off the cowl
        o = [(s * .3, .1, 1)] * 6
        ribbon([(s * .125, 1.665, .175), (s * .135, 1.56, .245), (s * .13, 1.44, .285), (s * .15, 1.31, .275), (s * .165, 1.18, .265), (s * .20, 1.06, .285)], o,
               [.065, .07, .07, .07, .07, .004], FOLD, GOLD, ONYX, rim=.010, text='a0fb' if s > 0 else '1ce0', start=.22, size=.6)

    for s, name, elbow, wrist in ((1, 'Shade_ArmL', (.43, 1.23, .10), (.50, 1.27, .40)), (-1, 'Shade_ArmR', (.46, 1.30, .02), (.60, 1.50, .24))):
        part(name, (s * .27, 1.47, 0))
        with side(s):
            sh, e, w = Vector((.25, 1.48, 0)), Vector(elbow), Vector(wrist)
            d = (w - e).normalized()
            limb([SILK, FOLD, SILK, GOLD], [sh, e, lerp(e, w, .55) - Vector((0, .02, 0)), w - Vector((0, .035, 0)), w + d * .022 - Vector((0, .037, 0))], [.085, .080, (.095, .11), (.115, .150), (.118, .155)], 8, (0, 1, 0))
            limb(ONYX, [w + d * .015, w + d * .03], [.09, .085], 8, (0, 1, 0))
            p = w + d * .10
            limb(obsid, [w, p], [.030, .036], 5, (0, 1, 0))
            with look(p, d):
                for k, (x, y, sp) in enumerate([(-.036, .012, -.05), (-.013, .024, -.015), (.013, .022, .02), (.036, .010, .06)]):
                    limb(MID, [(x, y, -.02), (x + sp * .6, y + .035, .055), (x + sp, y - .005, .115)], [.013, .012, .010], 4, (0, 1, 0))
                    limb(RUNE, [(x + sp, y - .005, .110), (x + sp * 1.1, y - .065, .165)], [.0115, .001], 4, (0, 0, 1))
                limb(MID, [(-.03, -.02, 0), (-.055, -.055, .04)], [.013, .010], 4, (0, 1, 0))
                limb(RUNE, [(-.055, -.055, .037), (-.035, -.09, .085)], [.010, .001], 4, (0, 1, 0))
            # A long pennant trails from each cuff.
            base = w - Vector((0, .17, 0))
            ribbon([base + Vector((.02 * k + .05 * sin(k * 1.1), -.105 * k, -.055 * k + .02 * k * k * .3)) for k in range(7)], [(.55, .1, 1)] * 7,
                   [.10, .11, .11, .11, .11, .10, .004], SILK, GOLD, FOLD, text='e0b1da', start=.12, size=.55)

    for name, a0, turn, y0, y1, r0, r1, txt in (('Shade_SashHigh', 1.9, 4.3, 1.26, .92, .36, .60, 'c0de0fa1b0d1ge0'), ('Shade_SashLow', -1.6, 4.6, .92, .42, .46, .62, '0b1ade0fch10de0')):
        part(name, (0, (y0 + y1) / 2, 0))
        pts, outs = [], []
        for k in range(19):
            t = k / 18
            a, r = a0 + turn * t, r0 + (r1 - r0) * t
            pts.append((r * sin(a), y0 + (y1 - y0) * t + .055 * sin(t * 9), r * cos(a) - .05))
            outs.append((sin(a), .30, cos(a)))
        wid = [.105 * min(1, .12 + 3.2 * t, .04 + 3.2 * (1 - t)) for t in (k / 18 for k in range(19))]
        ribbon(pts, outs, wid, SILK, GOLD, FOLD, rim=.012)
        h = .058
        run = [0]
        for p, q in zip(pts, pts[1:]):
            run.append(run[-1] + (Vector(q) - Vector(p)).length)
        def surf(x, y, z):
            t = min(max(x / run[-1], 0), .9999) * 18
            i, f = int(t), t - int(t)
            o, d = lerp(outs[i], outs[i + 1], f).normalized(), (Vector(pts[i + 1]) - Vector(pts[i])).normalized()
            up = o.cross(d)
            return lerp(pts[i], pts[i + 1], f) + up * y + (d.cross(up)) * (z + .007)
        runes(RUNE, txt, run[-1] * .20, -h / 2, h, .004, surf, .15)
    kit.export('enemy_cipher_shade_v4')


# ---------------------------------------------------------------- 4. syntax gargoyle

def gargoyle():
    part('Gargoyle_Body')
    limb(hexed, [(0, .30, -.24), (0, .50, -.25), (0, .74, -.13), (0, .93, .02), (0, 1.02, .13)], [(.17, .13), (.24, .19), (.28, .21), (.30, .20), (.15, .12)], 8, turn=pi / 8)
    hull(ame, [(.07, .60, .06), (.19, .80, .17), (.16, .97, .21), (.05, 1.0, .25), (.05, .78, .235), (.03, .56, .06), (.14, .80, .02)], True)
    with look((0, .885, .247), (0, .06, 1)):        # { ; }
        for s in (1, -1):
            for p, q in (((.055, .065), (.085, .050)), ((.085, .050), (.085, .018)), ((.085, .018), (.108, 0)), ((.108, 0), (.085, -.018)), ((.085, -.018), (.085, -.050)), ((.085, -.050), (.055, -.065))):
                bar(RUNE, s * p[0], p[1], s * q[0], q[1], .014, .006)
        plate(RUNE, disc(0, .028, .018, 4), 0, .010, .004, back=False)
        bar(RUNE, .004, -.012, -.014, -.045, .016, .006)
    for i, (y, z, h) in enumerate([(1.05, -.02, .15), (.95, -.17, .17), (.80, -.30, .16), (.62, -.40, .13), (.45, -.40, .10)]):
        with at(0, y - .03, z, rx=-38 - 16 * i):
            spire(h, .045, 4, .75, (V1, V2, IOL), -.03)
    for s in (1, -1):
        with side(s):
            # Folded haunches
            limb(hexed, [(.13, .36, -.20), (.32, .50, -.04), (.45, .60, .13)], [.13, .145, .095], 6)
            hull(ame, [(.45, .69, .16), (.53, .60, .13), (.38, .62, .19), (.46, .53, .23), (.46, .57, .02), (.45, .60, .25)])
            limb(obsid, [(.45, .58, .12), (.42, .32, .0), (.40, .11, -.02)], [.085, .070, .055], 6)
            cuff(GOLD, (.45, .58, .12), (.40, .11, -.02), .72, .082, .055)
            hull(obsid, [(.33, 0, -.08), (.47, 0, -.08), (.32, 0, .16), (.52, 0, .16), (.36, .13, -.05), (.45, .13, -.05), (.37, .09, .13), (.47, .09, .13)])
            for x, z in ((.335, .29), (.42, .32), (.505, .29)):
                limb(V1, [(x * .97 + .012, .040, .13), (x, .050, .21), (x, .004, z)], [.034, .029, .001], 4, (0, 1, 0))
            # Arms planted inside the knees
            limb(hexed, [(.27, .92, .05), (.31, .72, .13), (.25, .50, .24)], [.115, .105, .078], 6)
            limb(obsid, [(.25, .52, .23), (.20, .28, .33), (.165, .10, .38)], [.078, .085, .055], 6)
            cuff(GOLD, (.25, .52, .23), (.165, .10, .38), .74, .084, .06)
            cuff(RUNE, (.25, .52, .23), (.165, .10, .38), .55, .088, .014)
            hull(obsid, [(.09, 0, .33), (.24, 0, .33), (.08, 0, .45), (.25, 0, .45), (.12, .12, .35), (.21, .12, .35), (.11, .075, .44), (.22, .075, .44)])
            for x, z in ((.075, .57), (.165, .60), (.255, .57)):
                limb(V1, [(x * .9 + .017, .035, .42), (x, .052, .49), (x, .004, z)], [.032, .027, .001], 4, (0, 1, 0))
            hull(ame, [(.27, 1.05, .04), (.40, .95, .05), (.37, .82, .10), (.22, .98, .17), (.27, .98, -.10), (.36, .84, -.05), (.20, 1.04, .02)])
            with at(.355, 1.0, .05, rz=-38):
                spire(.13, .038, 4, .7, (V1, IOL), -.03)
    tail = spline([(0, .34, -.36), (.12, .13, -.52), (.42, .06, -.50), (.66, .055, -.24), (.68, .10, .02)], 4)
    limb(obsid, tail, [.085 - .055 * i / (len(tail) - 1) for i in range(len(tail))], 6, (0, 1, 0))
    for i in (5, 8, 11, 14):
        with at(tail[i].x, tail[i].y + .02, tail[i].z):
            spire(.085, .026, 4, .7, (V1, V2), 0)
    with aim(tail[-2], tail[-1] + Vector((0, .02, .02)), (0, 1, 0)):
        plate(DATA, [(-.02, .05), (.02, .05), (.085, .16), (.035, .17), (0, .31), (-.035, .17), (-.085, .16)], -.016, .016, .013, RUNE, bback=.013)

    part('Gargoyle_Head', (0, 1.04, .14))
    limb(obsid, [(0, .97, .06), (0, 1.12, .20)], [.135, .115], 7)
    hull(hexed, [(.115, 1.27, .17), (.135, 1.16, .20), (.10, 1.09, .16), (.125, 1.245, .33), (.13, 1.15, .33), (.07, 1.29, .28),
                 (.060, 1.15, .53), (.065, 1.085, .53), (.03, 1.165, .555), (.03, 1.10, .565), (.10, 1.09, .34)], True)
    hull(ame, [(.05, 1.30, .27), (.135, 1.275, .33), (.150, 1.235, .28), (.035, 1.215, .435), (.10, 1.235, .39), (0, 1.27, .40)], True)
    with at(0, 1.075, .27, rx=17):
        hull(obsid, [(.10, 0, 0), (.095, -.05, .02), (.055, -.005, .23), (.05, -.045, .22), (.02, -.01, .255), (.02, -.05, .245)], True)
        hull(IOL, [(.07, .004, .02), (.04, .004, .21), (.05, -.01, .1)], True)
        for s in (1, -1):
            limb(DATA, [(s * .043, -.01, .215), (s * .046, .065, .225)], [.017, .001], 4)
    for s in (1, -1):
        with side(s):
            with look((.118, 1.198, .378), (.75, .10, .72)):
                plate(RUNE, [(-.050, -.018), (.030, -.022), (.052, .024), (-.030, .006)], -.02, .010, .006, back=False)
            for x, z, l in ((.050, .525, .075), (.058, .455, .050), (.066, .395, .040)):
                limb(DATA, [(x, 1.095, z), (x, 1.095 - l, z + .012)], [.016, .001], 4)
            horn = spline([(.085, 1.27, .24), (.185, 1.37, .17), (.255, 1.50, .06), (.225, 1.645, .02)], 3)
            limb(lambda n: V1 if n.y > .1 else V2, horn, [.056 - .0052 * i for i in range(9)] + [.002], 5)
            for i in (2, 4, 6):
                cuff(GOLD, horn[i], horn[i + 1], .3, .060 - .0052 * i, .022, 5)
            limb(ame, [(.12, 1.19, .20), (.21, 1.215, .10), (.285, 1.27, .02)], [(.05, .022), (.045, .018), .002], 4, (0, 0, 1))
    for z, y, h, rx in ((.31, 1.285, .13, -8), (.235, 1.285, .19, -20), (.165, 1.25, .16, -38)):
        with at(0, y, z, rx=rx):
            spire(h, .036, 4, .75, (V1, RUNE, V2), -.03)

    for s, name in ((1, 'Gargoyle_WingL'), (-1, 'Gargoyle_WingR')):
        part(name, (s * .14, .92, -.18))
        with side(s):
            P = lambda q, lift=0: Vector((q[0], q[1], -.15 - .42 * q[0] + .34 * q[0] ** 2 + lift))
            S, W, R = Vector((.13, .94)), Vector((.44, 1.47)), Vector((.12, .66))
            tips = [Vector(v) for v in ((.79, 1.848), (.948, 1.53), (.93, 1.12), (.70, .80))]
            G = [W.lerp(t, k) for t, k in zip(tips, (.60, .62, .62, .72))]
            M = [(a + b) / 2 * .80 + W * .20 for a, b in zip(G, G[1:])]
            def pane(a, b, c, m):
                q = [P(v) for v in (a, b, c)]
                n = (q[1] - q[0]).cross(q[2] - q[0])
                if n.z < 0:
                    q.reverse()
                face(m, [v + Vector((0, 0, .007)) for v in q])
                face(V3 if m != V3 else V2, [v - Vector((0, 0, .007)) for v in q[::-1]])
            def hem(a, b):
                limb(IOL, [P(a), P(b)], [.0085, .0085], 3)
            for i in range(3):
                pane(W, G[i], M[i], (V2, V1, V2)[i])
                pane(W, M[i], G[i + 1], (V3, V2, V3)[i])
                hem(G[i], M[i]); hem(M[i], G[i + 1])
            low = (G[3] + R) / 2 * .86 + W * .14
            for a, b, c, m in ((W, G[3], low, V1), (W, low, S, V2), (S, low, R, V3)):
                pane(a, b, c, m)
            hem(G[3], low); hem(low, R)
            limb(hexed, [P(S) + Vector((0, -.04, .02)), P(S.lerp(W, .55)), P(W)], [.075, .050, .052], 6)
            limb(obsid, [P(R), P(S)], [.03, .05], 5)
            for i, g in enumerate(G):
                limb(obsid, [P(W), P(W.lerp(g, .5)), P(g)], [.036, .027, .021], 5)
                with look(P(g), (0, 0, 1)):
                    for k in (0, 180):
                        with at(ry=k):
                            plate(GOLD, disc(0, 0, .030, 6), 0, .028, .010, back=False)
            with aim(P(W), P(W) + Vector((-.05, .17, .05))):
                spire(.19, .042, 5, .8, (V1, V2, IOL), -.02)
            cuff(GOLD, P(S), P(W), .62, .062, .045)
            # Past the last joint only the wireframe is left.
            def wire(a, b, r=.0088):
                limb(RUNE, [P(a), P(b)], [r, r], 3)
            for i, (g, t) in enumerate(zip(G, tips)):
                wire(g, t, .011)
                with look(P(t) + Vector((0, 0, 0)), (0, 0, 1), (.3, 1, 0)):
                    cube(DATA, .030, edge=RUNE)
            for i in range(3):
                n1 = (tips[i] + tips[i + 1]) / 2 * .80 + W * .20
                h0, h1 = G[i].lerp(tips[i], .52), G[i + 1].lerp(tips[i + 1], .52)
                k = M[i].lerp(n1, .5)
                for a, b in ((tips[i], n1), (n1, tips[i + 1]), (M[i], n1), (h0, k), (k, h1), (G[i], k), (k, G[i + 1]), (h0, n1), (n1, h1)):
                    wire(a, b)
    kit.export('enemy_syntax_gargoyle_v4')


# ---------------------------------------------------------------- 5. checksum mimic

CRACK = [(-.10, .40), (-.15, .60), (-.02, .84), (-.09, 1.04), (.07, 1.27), (-.01, 1.49), (.13, 1.74), (.05, 1.93), (.17, 2.17)]

def mimic():
    part('Mimic_Plinth')
    block(COB, 0, 0, 0, 1.10, .15, .92, .035, cut=.13)
    block(TRIM, 0, .15, 0, .98, .13, .80, .03, cut=.10)
    block(STONE, 0, .28, 0, .88, .10, .68, .025, cut=.08)
    for x, z, ry in ((-.33, .405, 0), (.33, .405, 0)):
        with at(x, .212, z - .006):
            plate(GOLD, rect(-.075, -.032, .075, .032, .015), 0, .016, .006, back=False, pockets=[(rect(-.06, -.018, .06, .018), .008, RUNE, BRASS)])
    for s in (1, -1):               # crystal claws lifting the plinth's skirt
        with side(s):
            for z, k in ((.36, 1), (-.30, .8)):
                for dx, dz in ((0, .10), (.10, .05), (.13, -.05)):
                    limb(ame, [(.42 + dx * .3, .10, z), (.47 + dx * .8, .13, z + dz * .8), (.49 + dx, .004, z + dz * 1.4)], [.045 * k, .034 * k, .001], 5, (.3, 1, 0))
    for x, y, z, r in ((-.43, .14, .35, .10), (.38, .275, .26, .08), (.45, .14, -.30, .11), (-.34, .275, -.24, .10)):
        moss(x, y, z, r, .04)

    def half(name, s, pivot, lean):
        L = s < 0
        outer = [(s * .40, .38), (s * .385, 1.32), (s * .41, 1.36), (s * .40, 1.45), (s * .375, 1.50), (s * .36, 2.17)]
        poly = outer + CRACK[::-1] if not L else outer[::-1] + CRACK
        if area(poly) < 0:
            poly = poly[::-1]
        part(name, (pivot[0], pivot[1], 0))
        with at(pivot[0], pivot[1], 0, rz=lean):
            with at(-pivot[0], -pivot[1], 0):
                D = .27
                # Waystone script on the face, read top to bottom, with the sums no longer matching.
                runs = [trace(q, .024) for q in ([(s * .325, .52), (s * .325, .86), (s * .285, .92), (s * .285, 1.20)], [(s * .315, 1.60), (s * .315, 1.80), (s * .275, 1.85), (s * .275, 2.02)])]
                pock = [(q if area(q) > 0 else q[::-1], .012, RUNE, ONYX) for q in runs]
                pock += [(disc(s * .285, 1.262, .030, 4), .012, IOL, ONYX), (disc(s * .275, 2.07, .026, 4), .012, IOL, ONYX)]
                plate(STONE, poly, -D, D, .028, TRIM, pock, bback=.028)
                for y, t in ((.50, '0'), (.68, 'a')) if not L else ((1.50, 'f'), (1.71, '1'), (1.28, 'c')):
                    runes(RUNE if t != 'a' else IOL, t, s * .20 - .04, y, .13, D + .004, weight=.16)
                # Gold cramps and the half capital
                xs = sorted((s * .425, s * .17))
                block(GOLD, sum(xs) / 2 + s * .008, 1.375, 0, xs[1] - xs[0], .075, 2 * D + .06, .014, cut=.02)
                for x in xs:
                    for z in (1, -1):
                        with at(x + (.035 if x == xs[0] else -.035), 1.412, z * (D + .03), ry=0 if z > 0 else 180):
                            lathe_z(BRASS, .018, .012)
                a, b = sorted((s * .43, .195 if not L else .115))
                block(TRIM, (a + b) / 2, 2.14, 0, b - a, .07, 2 * D + .10, .018, cut=.02)
                pt = [(a + .02, 2.21), (b - .015, 2.21), ((b - .05) if L else (a + .05), 2.33 if L else 2.31), ((a + .14) if L else (b - .16), 2.27)]
                pt = pt if area(pt) > 0 else pt[::-1]
                plate(OBS, pt, -D + .04, D - .04, .02, EDGE, bback=.02)
                # Crystal jaw rooted in the break
                dirx = -s
                rows = list(zip(CRACK, CRACK[1:]))
                for i, (p, q) in enumerate(rows[1:]):
                    for j, (f, z, k) in enumerate(((.28, .17, 1), (.78, .10, .74), (.5, -.12, .8))):
                        x, y = lerp((*p, 0), (*q, 0), f).xy
                        ln = (.12 + .115 * sin(pi * (i + .9) / 7.6)) * k * (1.12 if (i + j) % 2 else .9)
                        with at(x - dirx * .035, y, z, rz=-dirx * (78 if L else 72), rx=0):
                            spire(ln + .035, .046 * (.8 + .3 * k), 5, .74, (DATA, RUNE, DEEP) if (i + j) % 2 else (V1, IOL, V2), 0)
    half('Mimic_JawL', -1, (-.12, .40), 4.5)
    half('Mimic_JawR', 1, (-.08, .40), -9.5)

    part('Mimic_Throat', (0, .9, 0))
    gullet = [(-.20, .37), (-.02, .37), (.10, .90), (.26, 1.40), (.47, 1.98), (.40, 2.06), (.12, 1.98), (-.06, 1.94), (-.12, 1.40), (-.16, .90)]
    plate(V3, gullet, -.20, -.07, .02, IOL, bback=.02)
    with at(0, 0, -.064):
        for path in ([(-.08, .55), (-.05, .80), (.02, 1.00), (.0, 1.20), (.08, 1.38)], [(.16, 1.95), (.12, 1.84), (.18, 1.74), (.14, 1.66)], [(.30, 1.98), (.27, 1.82), (.21, 1.70)]):
            for a, b in zip(path, path[1:]):
                bar(IOL, *a, *b, .016, .002)
    with at(.13, 1.52, -.03):       # the eye that was behind the stone all along
        plate(GOLD, disc(0, 0, .125, 10), -.05, .035, .015, pockets=[(disc(0, 0, .098, 10), .018, ONYX, BRASS)])
        plate(DATA, disc(0, 0, .076, 8), .01, .062, .032, RUNE, back=False)
        plate(ONYX, [(0, -.050), (.014, 0), (0, .050), (-.014, 0)], .055, .072, .004, back=False)
    # Tongue: a printout that never stops
    line = spline([(-.05, .74, -.05), (-.02, .69, .16), (0, .58, .335), (.03, .43, .39), (.06, .30, .47), (.09, .16, .53), (.13, .045, .60), (.17, .022, .70)], 2)
    outs = [(0, 1, .35)] * 3 + [(0, .75, 1)] * 3 + [(0, .30, 1)] * 6 + [(0, 1, .7), (0, 1, .4), (0, 1, .05)]
    ribbon(line, outs, [.11] * 3 + [.13] * 9 + [.12, .10, .035], V2, IOL, V3, th=.022, rim=.014, text='0fe1ab0', start=.25, size=.55)

    part('Mimic_GlowTeeth', (.12, 1.3, .33))
    for x, y, z, w, rz, t in ((-.02, 1.02, .34, .075, 14, '0'), (.09, 1.20, .38, .085, -10, 'e'), (.02, 1.86, .35, .070, 18, 'g'), (.21, 1.76, .39, .090, -16, 'a'), (.27, 2.00, .35, .080, 9, '1'), (.12, 2.13, .37, .060, -22, 'f'), (-.07, .86, .37, .055, 26, 'b')):
        with at(x, y, z, rz=rz, ry=-8 + 60 * x, rx=-4):
            tooth = [(-w * .55, w * .62), (-w * .62, -.1 * w), (0, -w * 1.05), (w * .62, -.1 * w), (w * .55, w * .62)]
            plate(GOLD, tooth, -.018, .018, .008, bback=.008, pockets=[(inset(tooth, w * .15), .006, V3, BRASS)])
            h = w * .80
            runes(RUNE, t, -h * .27, -h * .40, h, .015, weight=.17)
    kit.export('enemy_checksum_mimic_v4')


# ---------------------------------------------------------------- 6. hex hound

BODY = [(-.56, .765, .055, .055), (-.46, .735, .135, .145), (-.33, .735, .135, .150), (-.14, .755, .098, .112), (.08, .705, .150, .185), (.28, .690, .172, .225), (.43, .765, .125, .180), (.53, .85, .085, .115)]

def flank(z, a, lift=0):
    """Point on the hound's barrel; a runs in degrees from the spine down the +X side."""
    i = next(i for i in range(len(BODY) - 1) if BODY[i + 1][0] >= z)
    p, q = BODY[i], BODY[i + 1]
    f = (z - p[0]) / (q[0] - p[0])
    _, y, w, h = (u + (v - u) * f for u, v in zip(p, q))
    a = radians(a)
    k = cos(pi / 8) / cos((a + pi / 8) % (pi / 4) - pi / 8) if 0 else 1
    return Vector((w * k * sin(a) + lift * sin(a), y + h * k * cos(a) + lift * cos(a), z))


def hound():
    part('Hound_Body')
    skin(hexed, [[(w * sin(j * pi / 4), y + h * cos(j * pi / 4), z) for j in range(8)] for z, y, w, h in BODY])
    zs = [-.50, -.40, -.27, -.14, .0, .13, .25, .36, .45]
    limb(RUNE, [flank(z, 0, .008) for z in zs], [.014] + [.021] * 7 + [.016], 6, (0, 1, 0))
    for i, z in enumerate(zs[:-1]):         # vertebra clamps and crystal quills
        z = (z + zs[i + 1]) / 2
        p = flank(z, 0)
        with at(0, p.y - .012, z):
            hull(GOLD if i % 2 else BRASS, [(.045, 0, .022), (.045, 0, -.022), (.026, .045, .016), (.026, .045, -.016)], True)
        with at(0, p.y + .02, z, rx=-46 + 3 * i):
            spire(.075 + .014 * i, .026 + .002 * i, 4, .8, (V1, V2, IOL), 0)
    for s in (1, -1):
        with side(s):
            for z, dz in ((.20, -.05), (.07, -.05), (-.05, -.045)):      # conduits running down the ribs
                limb(RUNE, [flank(z, 4, .004), flank(z, 45, .004), flank(z + dz * .5, 90, .004), flank(z + dz, 122, .000)], [.0105, .0105, .0095, .002], 4, (.6, .4, 1))
            # Amethyst plate over shoulder and haunch, each with a lit hexagon
            hull(ame, [(.10, .90, .33), (.185, .80, .24), (.20, .70, .36), (.17, .60, .28), (.15, .84, .46), (.17, .64, .44), (.10, .70, .35)])
            hull(ame, [(.09, .86, -.36), (.155, .82, -.48), (.185, .70, -.40), (.165, .60, -.32), (.155, .78, -.27), (.10, .62, -.46), (.09, .72, -.40)])
            for p, n in (((.196, .735, .345), (1, .30, .10)), ((.178, .735, -.395), (1, .28, -.05))):
                with look(p, n):
                    plate(GOLD, disc(0, 0, .052, 6), -.03, .014, .007, pockets=[(disc(0, 0, .036, 6), .008, RUNE, BRASS)])
            f = .10 if s > 0 else -.05      # stalking stride
            sh, el, wr = Vector((.135, .70, .33)), Vector((.155, .44, .27 + f * .5)), Vector((.15, .14, .33 + f))
            limb(obsid, [sh, el], [(.075, .11), (.050, .060)], 6)
            limb(obsid, [el, lerp(el, wr, .4), wr], [.050, .044, .033], 6)
            cuff(GOLD, el, wr, .70, .048, .05)
            cuff(RUNE, el, wr, .48, .046, .014)
            limb(V1, [el + Vector((0, 0, -.03)), el + Vector((.0, .05, -.13))], [.026, .001], 4, (1, 0, 0))
            paw(.15, .33 + f)
            f = -.10 if s > 0 else .06
            hp, kn, hk, an = Vector((.115, .71, -.40)), Vector((.155, .48, -.27 + f)), Vector((.145, .27, -.53 + f)), Vector((.145, .08, -.47 + f))
            limb(obsid, [hp, kn], [(.085, .125), (.055, .065)], 6)
            limb(obsid, [kn, hk], [.056, .036], 6)
            limb(obsid, [hk + Vector((0, .02, 0)), an], [.038, .032], 6)
            cuff(GOLD, hk, an, .45, .044, .045)
            limb(V1, [hk + Vector((0, .01, -.02)), hk + Vector((0, .075, -.10))], [.026, .001], 4, (1, 0, 0))
            paw(.145, -.45 + f)
    # Tail: loose crystal segments strung on one live wire
    tail = spline([(0, .765, -.54), (0, .80, -.64), (0, .74, -.76), (0, .78, -.875)], 3)
    limb(RUNE, tail, [.013] * (len(tail) - 1) + [.002], 4, (1, 0, 0))
    for i, r in ((0, .042), (2, .040), (4, .036), (6, .031), (7, .026)):
        limb(ame, [tail[i], lerp(tail[i], tail[i + 1], .45), tail[i + 1]], [r * .7, r, r * .25], 5, (1, 0, 0))

    part('Hound_Head', (0, .86, .50))
    a, b = Vector((0, .82, .46)), Vector((0, .995, .625))
    limb(hexed, [a, b], [(.105, .135), (.080, .095)], 8, (0, 1, 0), pi / 8)
    with aim(a, b, (0, 0, 1)):              # spiked brass collar
        with at(0, .115, 0):
            hoop(GOLD, BRASS, BRASS, .088, .126, .060, n=12)
            for k in range(9):
                with at(ry=k * 40):
                    with at(0, 0, .120, rx=90):
                        spire(.075, .021, 4, .9, (BRASS, GOLD), 0)
    with look((0, .80, .635), (0, .1, 1)):
        plate(GOLD, disc(0, 0, .040, 6), -.012, .012, .006, pockets=[(disc(0, 0, .027, 6), .006, RUNE, BRASS)])
    hull(hexed, [(.075, .97, .57), (.085, 1.045, .60), (.045, 1.085, .59), (.082, .985, .69), (.070, 1.06, .69), (.030, 1.085, .69),
                 (.036, .965, .865), (.034, 1.005, .865), (.018, 1.015, .872), (.05, .955, .70)], True)
    hull(ame, [(.030, 1.095, .63), (.078, 1.075, .665), (.055, 1.055, .745), (.012, 1.035, .80), (.015, 1.10, .68), (.03, 1.04, .70)], True)
    hull(ONYX, [(.020, .985, .868), (.020, 1.010, .862), (.012, .990, .880), (.012, 1.008, .878), (.02, .99, .85)], True)
    with at(0, .955, .62, rx=15):
        hull(obsid, [(.055, .0, .0), (.050, -.040, .03), (.030, -.002, .215), (.026, -.026, .205), (.05, -.005, .09)], True)
        hull(IOL, [(.035, .005, .02), (.022, .005, .19), (.03, -.01, .1)], True)
        for s in (1, -1):
            for z, l in ((.200, .050), (.155, .032), (.115, .026)):
                limb(RUNE, [(s * .026, -.008, z), (s * .029, l, z + .006)], [.0095, .001], 4)
    for s in (1, -1):
        with side(s):
            with look((.071, 1.028, .728), (.85, .25, .45)):
                plate(RUNE, [(-.034, -.006), (.024, -.013), (.036, .013), (-.018, .010)], -.015, .008, .004, back=False)
            for z, l in ((.850, .068), (.805, .040), (.765, .032), (.725, .026)):
                limb(RUNE, [(.032 + (.86 - z) * .20, .972, z), (.034 + (.86 - z) * .20, .972 - l, z + .010)], [.0110, .001], 4)
            limb(ame, [(.050, 1.065, .615), (.075, 1.115, .565), (.085, 1.150, .47)], [(.030, .022), (.026, .016), .001], 4, (1, 0, 0))
            limb(ame, [(.075, 1.00, .60), (.115, 1.01, .53), (.135, 1.035, .44)], [(.026, .018), (.022, .014), .001], 4, (1, 0, 0))
    kit.export('enemy_hex_hound_v4')


def paw(x, z):
    hull(obsid, [(x - .045, 0, z - .045), (x + .045, 0, z - .045), (x - .052, 0, z + .055), (x + .052, 0, z + .055),
                 (x - .032, .085, z - .035), (x + .032, .085, z - .035), (x - .035, .055, z + .055), (x + .035, .055, z + .055)])
    for d in (-.034, 0, .034):
        limb(DATA, [(x + d, .026, z + .045), (x + d * 1.15, .030, z + .080), (x + d * 1.25, .003, z + .118)], [.016, .013, .001], 4, (0, 1, 0))


ALL = {'sector_warden': (warden, 1.5), 'bit_crawler': (crawler, 2.2), 'cipher_shade': (shade, 1.5),
       'syntax_gargoyle': (gargoyle, 1.7), 'checksum_mimic': (mimic, 1.3), 'hex_hound': (hound, 2.2)}
stem = 'enemy_{}_v4'.format


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        gpu = any(d.use for d in prefs.devices)
    except Exception as e:
        print('OPTIX unavailable:', e)
        gpu = False
    sc.cycles.device = 'GPU' if gpu else 'CPU'
    print('RENDER DEVICE', 'OPTIX' if gpu else 'CPU')
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.34, .32, .66, 1)
    bg.inputs[1].default_value = .75
    kit.bloom(sc)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(12, 0), (-4, 0), (-5.5, .25), (-6.6, 1), (-7.2, 2.4), (-7.4, 14)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.105, .085, .20, 1)
    p.inputs['Roughness'].default_value = .62
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


def sheet():
    sc = studio(1600, 900, 16)
    for name, x, z, yaw in (('sector_warden', -3.55, -.35, 14), ('cipher_shade', -1.72, -.45, 10), ('syntax_gargoyle', .28, -.45, 4),
                            ('checksum_mimic', 2.12, -.55, -6), ('bit_crawler', -2.42, 1.15, 34), ('hex_hound', 3.45, .45, -52)):
        kit.place(stem(name), x, z, yaw)
    kit.lamp((-5, 6, 7), (-.5, 1, 0), 1050, kit.WARM, 3)
    kit.lamp((5.5, 4, 7.5), (1, 1, 0), 620, (.76, .72, 1), 5)
    kit.lamp((6, 5.5, -4.5), (1, 1.2, 0), 1250, kit.ICE, 2.5)
    kit.lamp((-6.5, 5, -4.5), (-1.5, 1.2, 0), 1000, kit.MAUVE, 2.5)
    kit.camera(sc, (0, 2.15, 11.4), (0, 1.02, 0), 44)
    kit.shoot(sc, SHEET)


def closeups(folder, names):
    for name in names:
        tall = {'bit_crawler': .8, 'hex_hound': 1.25, 'syntax_gargoyle': 1.95}.get(name, 2.35)
        sc = studio(1500, 900, 24)
        w = tall * .80 if tall > 1.3 else tall * 1.25
        for i, yaw in enumerate((8, 58 if tall < 1.3 else 42, 205)):
            kit.place(stem(name), (i - 1) * w, 0, yaw)
        kit.lamp((-3, 4, 5), (0, tall / 2, 0), 330, kit.WARM, 2)
        kit.lamp((4, 3, 5), (0, tall / 2, 0), 220, (.76, .72, 1), 3)
        kit.lamp((3.5, 4, -3.5), (0, tall / 2, 0), 380, kit.ICE, 1.6)
        d = 3.0 * w + 1.2
        kit.camera(sc, (0, tall * .5 + d * .20, d), (0, tall * .48, 0), 38)
        kit.shoot(sc, Path(folder) / (stem(name) + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    names = [w for w in words if w in ALL] or list(ALL)
    close = [w[6:] for w in words if w.startswith('close=')]
    try:
        if not words or 'build' in words:
            kit.OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            kit.paint()
            for name in names:
                make, kit.DENSE = ALL[name]
                kit.rng.seed(name)
                make()
        for folder in close:
            closeups(folder, names)
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE', kit.counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
