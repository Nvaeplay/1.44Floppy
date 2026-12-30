"""V4 asset pack, sheet 02: Oracle's Bastion interior and arcane study props.

  blender --background --factory-startup --python build_citadel_pack.py -- [build] [sheet] [qa=DIR]

`build` exports the GLBs, `sheet` renders the lineup from the exported files (both by
default). `qa=DIR` also writes one close-up per asset to DIR.

Everything is modelled in Godot metres: X right, Y up, +Z is the front. bc() is the only
place the axes change. Palette, textures and relief maps follow blender_v3/build_v3.py.
"""
import bpy, bmesh, random, sys
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, sqrt, radians
from pathlib import Path
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/citadel'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_02_citadel.png'
BUDGET = (600, 4500)

# name, texture, tint, metallic, roughness, emission. The first block is v3's palette.
PALETTE = {
    'B': ('Ashlar', 'castle_brick', 'ffffff', 0, .78, 0),
    'T': ('Cornice', 'trim_stone', 'ffffff', 0, .65, 0),
    'I': ('Wrought', None, '281839', .7, .39, 0),
    'G': ('Orichalcum', None, 'ffb335', .68, .33, .22),
    'A': ('Honey', None, 'ffb434', 0, .32, 5.2),
    'D': ('Onyx', None, '19132c', .15, .64, 0),
    'C': ('Runelight', None, '43e6ff', .12, .25, 2.5),
    'RED': ('Wine', None, 'ac1637', 0, .89, 0),
    'WOOD': ('Walnut', 'plank_wood', 'ffffff', 0, .67, 0),
    'VIOLET': ('Iolite', None, 'b05aff', .2, .33, 1.7),
    'EMBER': ('Coals', None, 'ff4915', 0, .52, 3.1),
    'BLUE': ('Ultramarine', None, '243996', .06, .5, 0),
    'LEAF': ('Jade', None, '157574', .1, .52, 0),
    # Additions this pack needs.
    'SUN': ('Sunfire', None, 'ff8f12', 0, .4, 1.5),
    'CINDER': ('Cinder', None, 'ff2f06', 0, .6, .95),
    'AMETHYST': ('Amethyst', None, '8b35ff', .1, .3, .75),
    'LAGOON': ('Lagoon', None, '14b4e8', .1, .3, .8),
    'PAPER': ('Parchment', None, 'e6cb98', 0, .85, 0),
    'STEEL': ('Moonsteel', None, 'a9a6cc', .8, .3, 0),
    'NIGHT': ('Midnight', None, '18205e', 0, .86, 0),
}
B, T, I, G, A, D, C, RED, WOOD, VIOLET, EMBER, BLUE, LEAF, SUN, CINDER, AMETHYST, LAGOON, PAPER, STEEL, NIGHT = PALETTE
DARK = 'DARK'  # Walnut again, unwrapped onto the texture's dark boards.
TILE = {B: 1.25, T: 1.0}
# Clean strips inside single boards of p_plank_wood (u0, v0, width, height): no moss, no seams.
BOARD = {WOOD: [(.518, .17, .125, .80), (.195, .40, .118, .58)], DARK: [(.36, .02, .115, .54), (.86, .02, .11, .85)]}

rng = random.Random(1447)
materials = {}
groups = {}
M = Matrix.Identity(4)


# ---------------------------------------------------------------- materials
def paint():
    materials.clear()
    for key, (name, tex, tint, metal, rough, emit) in PALETTE.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        p = nodes.get('Principled BSDF')
        rgb = [(v / 255) ** 2.2 for v in bytes.fromhex(tint)] + [1]
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                     ('Emission Color', rgb), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if tex:
            albedo = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
            a = nodes.new('ShaderNodeTexImage')
            a.image = albedo
            link(a.outputs[0], p.inputs['Base Color'])
            t = nodes.new('ShaderNodeTexImage')
            t.image = relief(albedo, tex)
            nm = nodes.new('ShaderNodeNormalMap')
            link(t.outputs[0], nm.inputs['Color'])
            link(nm.outputs[0], p.inputs['Normal'])
        materials[key] = m
    materials[DARK] = materials[WOOD]


def relief(albedo, tex):
    w, h = albedo.size
    px = np.array(albedo.pixels[:], dtype='f').reshape(h, w, 4)
    height = px[:, :, :3].mean(2) ** .55
    n = np.stack([*(1.8 * (np.roll(height, 1, k) - np.roll(height, -1, k)) for k in (1, 0)),
                  np.ones_like(height)], axis=2)
    px[:, :, :3] = .5 + .5 * n / np.linalg.norm(n, axis=2)[:, :, None]
    img = bpy.data.images.new(tex + '_relief', width=w, height=h, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


# ---------------------------------------------------------------- transforms and groups
def bc(p):
    return Vector((p[0], -p[2], p[1]))


def mv(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def rot(axis, deg):
    return Matrix.Rotation(radians(deg), 4, axis)


@contextmanager
def at(*steps):
    """Model inside a local frame, so a tilted part keeps its own UV grain."""
    global M
    before = M
    for s in steps:
        M = M @ s
    yield
    M = before


def spoke(y, r, deg):
    """A frame on a cylinder of radius r, facing outward."""
    return mv(0, y, 0) @ rot('Y', deg) @ mv(0, 0, r)


def group(name, pivot=(0, 0, 0)):
    global batch
    batch = groups.setdefault(name, (Vector(pivot), []))[1]


# ---------------------------------------------------------------- surface primitives
def newell(pts):
    n = Vector((0, 0, 0))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(b)
    return n


def face(m, pts, uv=None):
    pts = [Vector(p) for p in pts]
    n = newell([p - pts[0] for p in pts])
    if n.length < 1e-8:
        return
    if uv is None:
        axis = max(range(3), key=lambda j: abs(n[j]))
        flat = [((p.z if axis == 0 else p.x), (-p.z if axis == 1 else p.y)) for p in pts]
        if m in BOARD:
            uv = plank(m, flat)
        else:
            s = TILE.get(m, 1)
            uv = [(u / s, v / s) for u, v in flat]
    batch.append((m, [M @ p for p in pts], uv))


def plank(m, flat):
    """Grain along the longer side, squeezed to stay inside one board."""
    lo = [min(p[k] for p in flat) for k in (0, 1)]
    ext = [max(p[k] for p in flat) - lo[k] for k in (0, 1)]
    g = 0 if ext[0] > ext[1] else 1
    u0, v0, w, h = rng.choice(BOARD[m])
    su, sv = min(.62, w / max(ext[1 - g], 1e-4)), min(.62, h / max(ext[g], 1e-4))
    v0 += rng.random() * (h - ext[g] * sv)
    u0 += rng.random() * (w - ext[1 - g] * su)
    return [(u0 + (p[1 - g] - lo[1 - g]) * su, v0 + (p[g] - lo[g]) * sv) for p in flat]


def strip(m, a, b, closed=True, across=None, along=None):
    n = len(a)
    for j in range(0 if closed else 1, n):
        uv = None
        if across and along:
            i = j - 1 if j else n - 1
            u0, u1 = across[i], across[i + 1]
            uv = [(u0, along[0]), (u1, along[0]), (u1, along[1]), (u0, along[1])]
        face(m, [a[j - 1], a[j], b[j], b[j - 1]], uv)


def wrap(m, n, girth):
    """U coordinates around a turned or swept part."""
    if m in BOARD:
        u0, _, w, _ = BOARD[m][0]
        return [u0 + w * abs(1 - 2 * j / n) for j in range(n + 1)]
    return [j * girth / n / TILE.get(m, 1) for j in range(n + 1)]


def run(m, s):
    if m in BOARD:
        _, v0, _, h = BOARD[m][0]
        t = (s * .62 / h) % 2
        return v0 + h * (t if t < 1 else 2 - t)
    return s / TILE.get(m, 1)


def ring(y, r, n, turn=0.):
    return [(r * sin(j * tau / n + turn), y, r * cos(j * tau / n + turn)) for j in range(n)]


def lathe(m, prof, n=12, turn=0., x=0, z=0):
    """Revolve (y, r) pairs, bottom to top, capped."""
    girth = tau * max(r for _, r in prof)
    # ring j=0 sits at the end of wrap's first cell
    around = wrap(m, n, girth)
    rows = [[(x + p[0], p[1], z + p[2]) for p in ring(y, r, n, turn)] for y, r in prof]
    s = prof[0][0]
    for i in range(1, len(prof)):
        d = sqrt((prof[i][0] - prof[i - 1][0]) ** 2 + (prof[i][1] - prof[i - 1][1]) ** 2)
        strip(m, rows[i - 1], rows[i], True, around, (run(m, s), run(m, s + d)))
        s += d
    if prof[0][1] > 1e-4: face(m, rows[0][::-1])
    if prof[-1][1] > 1e-4: face(m, rows[-1])


def box(m, x, y, z, w, h, d, c=0.):
    """Box standing on y, centred in x and z. c chamfers every edge."""
    H = (w / 2, h / 2, d / 2)
    o = Vector((x, y + h / 2, z))
    if not c:
        for k in range(3):
            i, j = (k + 1) % 3, (k + 2) % 3
            for s in (1, -1):
                q = []
                for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)][::s]:
                    v = [0, 0, 0]
                    v[k], v[i], v[j] = s * H[k], a * H[i], b * H[j]
                    q.append(o + Vector(v))
                face(m, q)
        return

    def pt(k, sg):
        return o + Vector([sg[a] * (H[a] - (0 if a == k else c)) for a in range(3)])
    for k in range(3):
        i, j = (k + 1) % 3, (k + 2) % 3
        for s in (1, -1):
            q = []
            for a, b in [(-1, -1), (1, -1), (1, 1), (-1, 1)][::s]:
                sg = [0, 0, 0]
                sg[k], sg[i], sg[j] = s, a, b
                q.append(pt(k, sg))
            face(m, q)
        for a in (1, -1):
            for b in (1, -1):
                sg = lambda e: [e if t == k else a if t == i else b for t in range(3)]
                q = [pt(i, sg(-1)), pt(j, sg(-1)), pt(j, sg(1)), pt(i, sg(1))]
                face(m, q if a * b < 0 else q[::-1])
    for a in (1, -1):
        for b in (1, -1):
            for e in (1, -1):
                q = [pt(k, (a, b, e)) for k in range(3)]
                face(m, q if a * b * e > 0 else q[::-1])


def curve(pts, k=4):
    """Catmull-Rom through pts, k steps per span."""
    P = [Vector(p) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(k):
            t = j / k
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                             + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


def tube(m, pts, r, n=6, closed=False, flat=1., spin=0.):
    """Sweep a round (or flattened) section along pts. r is a number or a profile f(t)."""
    P = [Vector(p) for p in pts]
    N = len(P)
    rad = r if callable(r) else lambda t: r
    around = wrap(m, n, tau * max(rad(.01), rad(.5)))
    u = None
    rows = []
    for i, p in enumerate(P):
        if closed:
            d = P[(i + 1) % N] - P[i - 1]
        else:
            d = P[min(i + 1, N - 1)] - P[max(i - 1, 0)]
        d.normalize()
        u = (u - d * u.dot(d)).normalized() if u else d.orthogonal().normalized()
        w = d.cross(u)
        q = max(rad(i / max(N - 1, 1)), 1e-5)
        rows.append([p + (u * cos(a) + w * sin(a) * flat) * q
                     for a in (spin + j * tau / n for j in range(n))])
    s = 0
    for i in range(0 if closed else 1, N):
        d = (P[i] - P[i - 1]).length
        strip(m, rows[i - 1], rows[i], True, around, (run(m, s), run(m, s + d)))
        s += d
    if not closed:
        if rad(0) > 1e-4: face(m, rows[0][::-1])
        if rad(1) > 1e-4: face(m, rows[-1])


def rod(m, p, q, r, n=5):
    tube(m, [p, q], r, n)


def hoop(m, R, w, t, n=36, y=0.):
    """Flat metal band round the Y axis: axial width w, radial thickness t."""
    a, b = ring(y - w / 2, R, n), ring(y + w / 2, R, n)
    c, d = ring(y + w / 2, R - t, n), ring(y - w / 2, R - t, n)
    for p, q in [(a, b), (b, c), (c, d), (d, a)]:
        strip(m, p, q)


def ball(m, x, y, z, r, n=10, k=6, squash=1.):
    lathe(m, [(y - r * squash * cos(pi * i / k), r * sin(pi * i / k)) for i in range(k + 1)], n, 0, x, z)


def prism(m, outline, z0, z1, bevel=0., back=True):
    """Extrude a counter-clockwise XY outline. bevel pulls the front rim in towards the middle."""
    lo = [(x, y, z0) for x, y in outline]
    if bevel:
        cx = sum(p[0] for p in outline) / len(outline)
        cy = sum(p[1] for p in outline) / len(outline)
        mid = [(x, y, z1 - bevel) for x, y in outline]
        hi = []
        for x, y in outline:
            L = sqrt((x - cx) ** 2 + (y - cy) ** 2) or 1
            hi.append((x - (x - cx) / L * bevel, y - (y - cy) / L * bevel, z1))
        strip(m, lo, mid)
        strip(m, mid, hi)
    else:
        hi = [(x, y, z1) for x, y in outline]
        strip(m, lo, hi)
    face(m, hi)
    if back: face(m, lo[::-1])


def pad(m, outline, centre, levels):
    """Upholstery: shrink an outline about centre through (scale, z) levels, then cap it."""
    cx, cy = centre
    rows = [[(cx + (x - cx) * s, cy + (y - cy) * s, z) for x, y in outline] for s, z in levels]
    for a, b in zip(rows, rows[1:]):
        strip(m, a, b)
    face(m, rows[-1])


def gothic(w, y0, spring, top, n=6):
    """Counter-clockwise pointed-arch outline, half-width w, starting bottom-left."""
    h = top - spring
    if h < w * 1.02:  # too low for two arcs: a depressed arch that still comes to a point
        right = [(w * (1 - (j / n) ** 2), spring + h * (j / n) ** 1.25) for j in range(n + 1)]
        return [(-w, y0), (w, y0)] + right + [(-x, y) for x, y in right[-2::-1]]
    k = (h * h - w * w) / (2 * w)
    R = w + k
    right = []
    end = np.arctan2(h, k)
    for j in range(n + 1):
        a = end * j / n
        right.append((R * cos(a) - k, spring + R * sin(a)))
    right[-1] = (0, top)
    return [(-w, y0), (w, y0)] + right + [(-x, y) for x, y in right[-2::-1]]


def archframe(m, w, y0, spring, top, t, z0, z1, n=6, peak=1.35, sides=4):
    """Pointed-arch moulding of thickness t, open at the foot. sides=3 omits the back."""
    inner = gothic(w, y0, spring, top, n)[1:] + [(-w, y0)]
    outer = gothic(w + t, y0, spring, top + t * peak, n)[1:] + [(-w - t, y0)]
    lift = lambda path, z: [(x, y, z) for x, y in path]
    a, b, c, d = lift(outer, z0), lift(outer, z1), lift(inner, z1), lift(inner, z0)
    for p, q in [(a, b), (b, c), (c, d), (d, a)][:sides]:
        strip(m, p, q, False)
    for i in (0, -1):
        q = [a[i], b[i], c[i], d[i]]
        face(m, q[::-1] if i else q)


# ---------------------------------------------------------------- shared ornament
def crescent(m, R, thick, n=14, both=True):
    """Faceted moon in the XY plane, horns towards +Y."""
    a0, b0 = 48.4, 69.2
    O, N, K = [], [], []
    for i in range(n + 1):
        t = i / n
        a, b = radians(a0 + t * (360 - 2 * a0)), radians(b0 + t * (360 - 2 * b0))
        o = Vector((-sin(a) * R, cos(a) * R, 0))
        q = Vector((-sin(b) * .8 * R, (.38 + .8 * cos(b)) * R, 0))
        O.append(o); N.append(q); K.append((o + q) / 2)
    z = lambda path, f: [p + Vector((0, 0, f * sin(pi * i / n) ** .6)) for i, p in enumerate(path)]
    e = thick * .35
    for s in ((1, -1) if both else (1,)):
        for p, q in [(z(O, s * e), z(K, s * thick)), (z(K, s * thick), z(N, s * e))]:
            strip(m, *((p, q) if s > 0 else (q, p)), False)
    low = -e if both else 0
    strip(m, z(O, low), z(O, e), False)
    strip(m, z(N, e), z(N, low), False)


def star(m, k, R, r, thick, both=False, turn=0.):
    P = [((R if j % 2 == 0 else r) * -sin(j * pi / k + turn), (R if j % 2 == 0 else r) * cos(j * pi / k + turn))
         for j in range(2 * k)]
    for j in range(2 * k):
        a, b = P[j - 1], P[j]
        face(m, [(0, 0, thick), (*a, 0), (*b, 0)])
        if both: face(m, [(0, 0, -thick), (*b, 0), (*a, 0)])


RUNES = [
    [(.2, 0, .2, 1), (.2, 1, .8, .7), (.8, .7, .2, .45)],
    [(.5, 0, .5, 1), (.1, .7, .5, 1), (.9, .7, .5, 1)],
    [(.15, 0, .15, 1), (.85, 0, .85, 1), (.15, .65, .85, .35)],
    [(.5, 0, .1, .5), (.1, .5, .5, 1), (.5, 1, .9, .5), (.9, .5, .5, 0)],
    [(.2, 0, .2, 1), (.2, .55, .8, 1), (.2, .55, .8, 0)],
    [(.8, 1, .25, .62), (.25, .62, .75, .4), (.75, .4, .2, 0)],
]


def rune(m, k, w, h, t=None, z=.002):
    t = t or w * .13
    for x0, y0, x1, y1 in RUNES[k % len(RUNES)]:
        a, b = Vector(((x0 - .5) * w, (y0 - .5) * h, z)), Vector(((x1 - .5) * w, (y1 - .5) * h, z))
        d = (b - a).normalized() * t
        s = Vector((-d.y, d.x, 0))
        a, b = a - d * .6, b + d * .6
        face(m, [a - s, b - s, b + s, a + s])


def gem(m, x, y, z, r, up, down, n=6, turn=0.):
    lathe(m, [(y - down, 0), (y, r), (y + up * .45, r * .82), (y + up, 0)], n, turn, x, z)


def nail(m, x, y, z, r=.011, n=5):
    P = [(x + r * cos(a), y + r * sin(a), z) for a in (j * tau / n for j in range(n))]
    for j in range(n):
        face(m, [P[j - 1], P[j], (x, y, z + r * .8)])


def flame(x, y, z, h, lean=0.):
    pts = [(x, y, z), (x, y + h * .22, z), (x + lean * .4, y + h * .55, z), (x + lean, y + h, z)]
    tube(A, curve(pts, 2), lambda t: h * .235 * sin(pi * min(1, t * .86 + .14)) ** .8 * (1 - t) ** .45, 7)


# ---------------------------------------------------------------- 1. orrery
def orrery():
    hub = 1.53
    group('Orrery_Pedestal')
    f = pi / 8
    lathe(B, [(0, .70), (.10, .70), (.13, .665)], 8, f)
    lathe(G, [(.128, .672), (.155, .672)], 8, f)
    lathe(T, [(.155, .625), (.24, .60), (.27, .49), (.31, .43), (.34, .40), (.60, .37), (.635, .41), (.68, .49), (.735, .50)], 8, f)
    lathe(G, [(.64, .46), (.665, .505), (.69, .505)], 8, f)
    lathe(G, [(.735, .47), (.755, .47), (.775, .34)], 8, f)
    lathe(I, [(.77, .26), (.82, .22), (.86, .13)], 12)
    for j in range(8):
        # Pointed niches cut the ashlar drum, a rune burning in each.
        with at(spoke(0, .352, j * 45)):
            with at(mv(0, .345, .012), rot('X', -4.5)):
                archframe(G, .078, 0, .13, .225, .016, -.01, .022, 3, sides=3)
                face(D, [(x, y, .006) for x, y in gothic(.078, 0, .13, .225, 3)])
        with at(spoke(.198, .575, j * 45), rot('X', -16)):
            for s in (-1, 1): nail(G, s * .17, 0, .004, .016)
        with at(spoke(0, .632, j * 45 + 22.5)):
            box(G, 0, .155, .02, .045, .05, .045)
    group('Orrery_Runes_Glow')
    for j in range(8):
        with at(spoke(.425, .37, j * 45), rot('X', -4.5)):
            rune(C if j % 2 == 0 else VIOLET, j, .075, .12, .008, .003)
        with at(spoke(.198, .582, j * 45), rot('X', -16)):
            rune(C, j + 3, .042, .048, .0045, .003)

    group('Orrery_Cradle')
    for j in range(4):
        with at(rot('Y', 45 + 90 * j)):
            path = curve([(0, .74, .36), (0, .80, .55), (0, .98, .63), (0, 1.18, .66), (0, 1.36, .76), (0, hub - .03, .865)], 2)
            tube(G, path, lambda t: .028 - .008 * t, 4)
            tube(G, curve([(0, 1.0, .635), (0, 1.02, .74), (0, 1.11, .77), (0, 1.15, .71), (0, 1.10, .69)], 2), lambda t: .017 * (1 - .6 * t), 3)
            ball(I, 0, .775, .47, .04, 6, 4)
    with at(mv(0, hub, 0)):
        hoop(G, .90, .045, .04, 32)
        for j in range(24):
            with at(spoke(.0235, .88, j * 15), rot('X', -90)):
                if j % 3: face(I, [(-.005, -.014, 0), (.005, -.014, 0), (.005, .014, 0), (-.005, .014, 0)])
                else: star(VIOLET, 4, .024, .009, .008)
        with at(rot('X', 90)):
            hoop(G, .815, .05, .03, 32)
    with at(mv(0, hub + .815, 0)):
        lathe(G, [(-.005, .05), (.02, .05), (.035, .02), (.06, .022)], 8)
        with at(mv(0, .115, 0)): crescent(G, .062, .018, 10)

    c = (0, hub, 0)
    group('Orrery_Gimbal_Outer', c)
    with at(mv(*c), rot('Y', 25), rot('Z', 28), rot('X', 14)):
        hoop(G, .755, .04, .022, 28)
        for s in (-1, 1): ball(I, s * .765, 0, 0, .026, 6, 4)
        for j in range(8):
            with at(spoke(0, .755, 22.5 + 45 * j)): star(C if j % 2 == 0 else VIOLET, 4, .021, .008, .008)
    group('Orrery_Gimbal_Inner', c)
    with at(mv(*c), rot('Y', -30), rot('X', 62), rot('Z', 10)):
        hoop(G, .655, .036, .02, 28)
        for s in (-1, 1): ball(I, s * .665, 0, 0, .022, 6, 4)

    group('Orrery_Sun', c)
    with at(mv(*c), rot('Z', -18), rot('X', 10)):
        rod(G, (0, -.70, 0), (0, .70, 0), .009, 5)
        for s in (0, 180):
            with at(rot('Z', s)): gem(G, 0, .69, 0, .022, .075, .03, 4)
        hoop(G, .212, .02, .012, 16)
        with at(rot('X', 90)): hoop(G, .212, .02, .012, 16)
        with at(rot('X', 90)):
            for j in range(12):
                with at(spoke(0, .20, j * 30 + 15), rot('X', 90)):
                    lathe(G, [(0, .026), (.12 if j % 2 else .075, 0)], 4)
    group('Orrery_Sun_Glow', c)
    with at(mv(*c)): ball(SUN, 0, 0, 0, .2, 14, 8)
    for name, tilt, r, moons in [
            ('Orrery_Orbit_A', (rot('Y', 10), rot('X', 14)), .39, [(35, .068, AMETHYST, 0), (205, .045, LAGOON, 0)]),
            ('Orrery_Orbit_B', (rot('Y', 60), rot('X', -17)), .53, [(-20, .062, LAGOON, 0), (120, .080, BLUE, 1), (235, .050, AMETHYST, 0)])]:
        group(name, c)
        with at(mv(*c), *tilt):
            tube(G, ring(0, r, 28), .0065, 3, True)
            for deg, size, mat, belt in moons:
                with at(spoke(0, r, deg)):
                    ball(mat, 0, 0, 0, size, 8, 5)
                    if belt:
                        with at(rot('Z', 24)): hoop(G, size * 1.75, .006, size * .42, 14)


# ---------------------------------------------------------------- 2. desk
def book(x, y, z, w, h, d, cover, yaw):
    """Lying grimoire, spine towards +Z."""
    with at(mv(x, y, z), rot('Y', yaw)):
        t = .009
        box(PAPER, 0, t, -.006, w - .03, h - 2 * t, d - .022)
        for b in (0, h - t): box(cover, 0, b, 0, w, t, d)
        tube(cover, [(-w / 2, h / 2, d / 2 - .004), (w / 2, h / 2, d / 2 - .004)], h / 2, 8, spin=pi / 8, flat=.999)
        for k in (-.3, 0, .3):
            tube(G, [(k * w - .006, h / 2, d / 2 - .004), (k * w + .006, h / 2, d / 2 - .004)], h / 2 + .004, 8, spin=pi / 8)
        for sx in (-1, 1):
            box(G, sx * (w / 2 - .02), h - .002, -d / 2 + .02, .046, .005, .046)
        box(G, 0, .004, -d / 2 - .001, .035, h - .004, .008)


def desk():
    top = .80
    group('Desk_Carcass')
    for i in range(5):
        box(WOOD if i % 2 else DARK, 0, top - .05, -.386 + .193 * i, 1.94, .05 + .001 * (i % 2), .191)
    for s in (-1, 1):  # breadboard ends and moulded brass lip
        box(DARK, s * .98, top - .055, 0, .04, .058, 1.0, .008)
        box(G, s * .985, top - .072, 0, .022, .016, .985)
        box(DARK, 0, top - .055, s * .482, 1.93, .058, .036, .008)
        box(G, 0, top - .072, s * .485, 1.96, .016, .022)
    box(DARK, 0, top - .10, 0, 1.86, .05, .90)
    for s in (-1, 1):
        x = s * .64
        box(DARK, x, 0, 0, .56, .07, .88, .014)
        box(WOOD, x, .07, 0, .50, top - .17, .80)
        box(G, x, .07, 0, .515, .014, .815)
        for cx in (-1, 1):
            for cz in (-1, 1):
                lathe(DARK, [(.07, .038), (.14, .038), (.16, .024), (.34, .034), (.55, .024), (.57, .038), (.70, .038)], 6, 0, x + cx * .245, cz * .405)
                for h in (.145, .555): lathe(G, [(h, .040), (h + .016, .040)], 6, 0, x + cx * .245, cz * .405)
        for k, (y, h) in enumerate([(.10, .23), (.345, .18), (.54, .145)]):
            box(DARK, x, y, .405, .40, h, .02)
            box(WOOD, x, y + .02, .418, .355, h - .04, .022, .009)
            with at(mv(x, y + h / 2, .43)):
                star(G, 4, .042, .018, .008)
                tube(G, [(.032 * cos(a), -.012 + .030 * sin(a), .012 + .006 * abs(sin(a))) for a in (radians(180 + 36 * j) for j in range(6))], .006, 3)
        # Carved pointed panels on the flank.
        with at(mv(x + s * .25, 0, 0), rot('Y', 90 * s)):
            for u in (-.19, .19):
                with at(mv(u, 0, 0)):
                    archframe(DARK, .125, .12, .42, .60, .024, -.002, .02, 4, sides=3)
                    archframe(G, .112, .12, .42, .583, .008, -.002, .012, 4, sides=3)
                    with at(mv(0, .37, .002)): star(G, 4, .055, .02, .012)
    # Kneehole: a flattened pointed arch, front and back, and the visitor's panel.
    w = .39
    arch = gothic(w, .47, .47, .64, 5)[2:]
    prism(DARK, [(w, .72), (-w, .72)] + arch[::-1], .375, .41)
    archframe(G, .378, .46, .47, .628, .012, .405, .418, 5, 1.1, 3)
    with at(mv(0, .682, .411)): crescent(G, .026, .008, 6, False)
    box(WOOD, 0, .10, -.385, .80, .60, .03)
    with at(rot('Y', 180)):
        for x in (-.64, 0, .64):
            with at(mv(x, 0, .40)):
                archframe(DARK, .17, .12, .40, .62, .03, -.002, .022, 5, sides=3)
                archframe(G, .155, .12, .40, .60, .009, -.002, .013, 5, sides=3)
        with at(mv(0, .37, .402), rot('Z', -35)): crescent(G, .085, .018, 12, False)
    # Writing leather.
    box(NIGHT, 0, top + .003, .03, 1.34, .006, .70)
    for s in (-1, 1):
        box(G, s * .665, top + .003, .03, .012, .009, .71)
        box(G, 0, top + .003, .03 + s * .345, 1.33, .009, .012)

    y = top + .009
    group('Desk_Study')
    book(-.68, top + .003, -.16, .40, .075, .30, RED, 6)
    book(-.675, top + .078, -.165, .36, .06, .27, BLUE, -9)
    book(-.69, top + .138, -.155, .31, .055, .235, LEAF, 14)
    with at(mv(-.69, top + .195, -.155), rot('Y', 14), rot('X', -90), rot('Z', 20)): crescent(G, .052, .008, 10, False)
    book(.80, top + .003, .22, .27, .05, .21, RED, 100)
    # Star chart: a sheet with both ends still curled.
    with at(mv(-.02, y, .06), rot('Y', -5)):
        prof = [(-.385 + .034 * cos(a), .036 + .034 * sin(a)) for a in (radians(20 + 41.5 * j) for j in range(7))]
        prof[-1] = (-.375, .002)
        half = prof + [(-.19, .003)]
        rows = half + [(0, .003)] + [(-x, h) for x, h in half[::-1]]
        W = .245
        for (x0, h0), (x1, h1) in zip(rows, rows[1:]):
            face(PAPER, [(x0, h0, W), (x1, h1, W), (x1, h1, -W), (x0, h0, -W)])
            face(PAPER, [(x0, h0 - .0015, -W), (x1, h1 - .0015, -W), (x1, h1 - .0015, W), (x0, h0 - .0015, W)])
        for R, m in [(.205, BLUE), (.15, G), (.085, RED)]:
            a, b = ring(.0055, R, 24), ring(.0055, R - .007, 24)
            strip(m, a, b)
        with at(mv(0, .0055, 0), rot('X', -90)):
            star(G, 8, .075, .026, .004)
            pts = [Vector((r * cos(radians(d)), r * sin(radians(d)), .001)) for d, r in [(20, .18), (62, .12), (95, .185), (140, .115), (170, .18), (215, .12), (262, .18), (310, .12)]]
            for a, b in zip(pts, pts[1:]):
                q = (b - a).normalized() * .0018
                n = Vector((-q.y, q.x, 0))
                face(NIGHT, [a - n, b - n, b + n, a + n])
            for k, p in enumerate(pts):
                with at(mv(*p)): star(RED if k % 2 else BLUE, 4, .016, .006, .003)
            for sx in (-1, 1):
                for k in range(4):
                    with at(mv(sx * .27, -.15 + .1 * k, 0)): rune(NIGHT, k + sx, .035, .05, .003, .0015)
    # Twin candlestick.
    x, z = .60, -.22
    lathe(G, [(top + .003, .085), (top + .018, .085), (top + .03, .055), (top + .045, .022), (top + .075, .03), (top + .10, .014), (top + .20, .013), (top + .215, .026), (top + .235, .013), (top + .30, .011), (top + .315, .022), (top + .355, 0)], 8, 0, x, z)
    for s in (-1, 1):
        tube(G, curve([(x, top + .215, z), (x + s * .06, top + .175, z), (x + s * .125, top + .195, z), (x + s * .13, top + .25, z)], 2), .010, 4)
        lathe(G, [(top + .245, .014), (top + .262, .044), (top + .270, .044)], 8, 0, x + s * .13, z)
        h = .135 if s < 0 else .10
        lathe(PAPER, [(top + .27, .025), (top + .27 + h * .8, .023), (top + .27 + h, .019)], 7, 0, x + s * .13, z)
        lathe(PAPER, [(top + .27, .008), (top + .27 + h * .5, .010), (top + .27 + h * .62, 0)], 4, 0, x + s * .13 + .02, z + .012)
    # Ink and quill.
    x, z = .49, .22
    lathe(D, [(y, .042), (y + .012, .046), (y + .04, .040), (y + .055, .022), (y + .066, .025)], 8, 0, x, z)
    lathe(G, [(y + .010, .0475), (y + .018, .0475)], 8, 0, x, z)
    lathe(G, [(y + .058, .0265), (y + .070, .0265)], 8, 0, x, z)
    spine = curve([(x, y + .03, z), (x + .035, y + .13, z - .01), (x + .085, y + .24, z - .02), (x + .165, y + .33, z - .03)], 3)
    tube(PAPER, spine, .0035, 4)
    vane = [0, 0, 0, .012, .030, .036, .036, .030, .018, .002]
    for s in (-1, 1):
        for i in range(3, len(spine)):
            a, b = spine[i - 1], spine[i]
            side = Vector((.80, -.45, s * .35)) * s
            q = [a, b, b + side * vane[i] - Vector((.01, .014, 0)), a + side * vane[i - 1] - Vector((.01, .014, 0))]
            up = Vector((0, 0, .001))
            face(RED if i % 3 == 0 else PAPER, [p + up for p in (q if s < 0 else q[::-1])])
            face(RED if i % 3 == 0 else PAPER, [p - up for p in (q[::-1] if s < 0 else q)])
    group('Desk_Candles_Glow')
    flame(.47, top + .402, -.22, .098, .006)
    flame(.73, top + .367, -.22, .098, -.008)
    group('Desk_Crystal_Glow')
    for dx, dz, h in [(0, 0, .11), (.03, .018, .07), (-.026, .02, .055)]:
        lathe(VIOLET, [(y - .003, .014), (y + h * .6, .02), (y + h, 0)], 5, dx * 9, -.53 + dx, .24 + dz)


# ---------------------------------------------------------------- 3. council chair
def throne():
    seat = .50
    group('Throne_Frame')
    # Rear posts become pinnacles either side of the arch.
    for s in (-1, 1):
        x, z = s * .465, -.34
        lathe(DARK, [(.05, .05), (.13, .058), (.15, .044), (.48, .044), (.50, .058), (.60, .058), (.62, .044), (1.40, .038), (1.42, .054), (1.47, .054)], 8, pi / 8, x, z)
        lathe(WOOD, [(1.47, .046), (1.56, .036), (1.74, 0)], 4, pi / 4, x, z)
        for h, r in [(.135, .06), (.61, .05), (1.41, .058), (1.465, .057)]:
            lathe(G, [(h - .008, r), (h + .008, r)], 8, pi / 8, x, z)
        ball(G, x, 1.745, z, .022, 8, 5)
        # Front legs.
        z = .32
        lathe(DARK, [(.05, .036), (.09, .055), (.13, .03), (.16, .05), (.30, .056), (.34, .034), (.36, .056), (.44, .056)], 8, pi / 8, x, z)
        for h, r in [(.145, .044), (.35, .058)]: lathe(G, [(h - .008, r), (h + .008, r)], 8, pi / 8, x, z)
        for zz in (.32, -.34): lathe(G, [(0, .034), (.02, .054), (.045, .054), (.062, .034)], 8, pi / 8, x, zz)
        box(DARK, x, .17, -.01, .05, .05, .62, .01)
        # Arms.
        arm = curve([(x, .84, -.33), (x, .845, -.10), (x, .83, .14), (x, .845, .30), (x, .82, .40)], 2)
        tube(DARK, arm, .043, 6)
        lathe(DARK, [(.55, .05), (.58, .03), (.66, .046), (.76, .028), (.80, .042)], 8, pi / 8, x, .30)
        lathe(G, [(.565, .046), (.578, .046)], 8, pi / 8, x, .30)
        with at(mv(x, .815, .395), rot('Y', 90)):
            with at(rot('X', 90)): lathe(DARK, [(-.05, .055), (.05, .055)], 10)
            for q in (0, 180):
                with at(rot('Y', q), mv(0, 0, .05)): star(G, 6, .045, .02, .014)
        # Side filigree between arm and seat.
        with at(mv(x, .70, -.03), rot('Y', 90)):
            hoop_pts = [(.095 * cos(a), .095 * sin(a), 0) for a in (j * tau / 14 for j in range(14))]
            tube(G, hoop_pts, .008, 3, True)
            star(G, 4, .09, .024, .012, True)
        for zz in (-.22, .16): lathe(DARK, [(.55, .02), (.68, .026), (.81, .02)], 6, 0, x, zz)
    box(DARK, 0, .175, 0, .90, .045, .045, .008)
    # Seat rails with pointed apron.
    for z, d in [(.32, .07), (-.34, .07)]: box(WOOD, 0, .43, z, .86, .10, d, .010)
    for s in (-1, 1): box(WOOD, s * .465, .43, -.01, .075, .10, .60, .010)
    box(DARK, 0, .49, -.01, .92, .035, .72, .008)
    ap = gothic(.36, .33, .33, .425, 5)[2:]
    prism(DARK, [(.41, .30), (.41, .435), (-.41, .435), (-.41, .30)] + ap[::-1], .31, .345)
    box(G, 0, .432, .357, .86, .012, .008)
    with at(mv(0, .478, .356)): star(G, 6, .036, .016, .012)
    for s in (-1, 1):
        for k in range(1, 7): nail(G, s * (.03 + .058 * k), .478, .356, .012)

    # Back: walnut arch, brass bead, ultramarine border, wine heart.
    zb = -.335
    arch = lambda w, top, n=7: gothic(w, .53, 1.34, top, n)
    prism(WOOD, arch(.385, 1.86), zb - .03, zb + .01)
    archframe(DARK, .385, .53, 1.34, 1.86, .05, zb - .045, zb + .055, 7, 1.5)
    archframe(G, .373, .56, 1.34, 1.842, .012, zb, zb + .064, 7, 1.4)
    group('Throne_Velvet')
    pad(BLUE, gothic(.372, .56, 1.34, 1.84, 7), (0, 1.12), [(1, zb), (1, zb + .03), (.95, zb + .048)])
    heart = gothic(.275, .64, 1.28, 1.64, 7)
    pad(RED, heart, (0, 1.08), [(1, zb + .046), (1, zb + .058)])
    # Diamond tufting: the cushion dips to a button wherever both lattice terms are whole.
    def width(y):
        for (x0, y0), (x1, y1) in zip(heart[1:], heart[2:]):
            if y0 <= y <= y1 and y1 > y0: return x0 + (x1 - x0) * (y - y0) / (y1 - y0)
        return 0
    def tuft(x, y):
        a, b = (x + y - .74) / .24, (x - y + .74) / .24
        puff = max(abs(sin(pi * a)), abs(sin(pi * b))) * .55 + abs(sin(pi * a) * sin(pi * b)) * .45
        rim = min(1, max(0, min(width(y) - abs(x), y - .64, (1.64 - y) * .6)) / .05) ** .5
        return zb + .058 + rim * (.018 + .034 * puff)
    ys = [.64] + [.68 + .06 * k for k in range(16)] + [1.64]
    quilt = []
    for y in ys:
        w = width(y)
        us = [-w] + [x if abs(x) < w - .012 else (w - .012) * (1 if x > 0 else -1) for x in (.06 * k for k in range(-4, 5))] + [w]
        quilt.append([(x, y, tuft(x, y)) for x in us])
    for a, b in zip(quilt, quilt[1:]): strip(RED, a, b, False)
    with at(mv(0, seat + .02, 0), rot('X', -90)):  # seat cushion, local Y points back
        sq = [(-.42, -.34), (.42, -.34), (.42, .28), (-.42, .28)]
        rim = []
        for (x, y), (sx, sy) in zip(sq, [(1, 1), (-1, 1), (-1, -1), (1, -1)]):
            c = [(x + sx * .05, y), (x + sx * .015, y + sy * .015), (x, y + sy * .05)]
            rim += c[::-1] if sx * sy > 0 else c
        pad(BLUE, rim, (0, -.03), [(1, 0), (1.01, .022), (.98, .036)])
        pad(RED, rim, (0, -.03), [(.95, .034), (.955, .058), (.90, .082), (.72, .096), (.4, .102)])
    for s in (-1, 1):
        with at(mv(s * .465, .872, -.02), rot('X', -90)):
            pad(RED, [(-.045, -.22), (.045, -.22), (.045, .24), (-.045, .24)], (0, .01), [(1, 0), (1, .016), (.8, .032)])
    group('Throne_Brass')
    # Piping round the heart, buttons in a diamond, nailheads round the arch.
    tube(G, [(x, y, zb + .054) for x, y in heart], .008, 4, True)
    for r, row in enumerate([(0,), (-.12, .12), (0,), (-.12, .12), (0,), (-.12, .12), (0,)]):
        for x in row:
            nail(G, x, .74 + r * .12, zb + .076, .015, 6)
    for s in (-1, 1):
        for k in range(12): nail(G, s * .41, .60 + k * .062, zb + .055, .0125)
        for q in gothic(.41, .53, 1.34, 1.90, 8)[3:10]: nail(G, s * q[0], q[1], zb + .055, .0125)
        # Crockets climbing the arch.
        for q, a in [((.355, 1.60), 50), ((.225, 1.785), 35)]:
            with at(mv(s * (q[0] + .028), q[1] + .012, zb), rot('Z', -s * a)): gem(G, 0, 0, 0, .024, .062, .03, 4)
    with at(mv(0, 1.985, zb)):
        lathe(G, [(-.075, .05), (-.05, .055), (-.035, .025), (-.01, .032), (.005, .014), (.04, .014)], 8)
        with at(mv(0, .125, 0)): crescent(G, .098, .03, 16)
    with at(mv(0, 1.735, zb + .046)): star(G, 8, .05, .02, .02)
    # Rear carving, seen when the chair stands free.
    with at(mv(0, 1.25, zb - .03), rot('Y', 180)):
        with at(rot('Z', -30)): crescent(G, .15, .02, 12, False)
        with at(mv(.045, .065, 0)): star(G, 5, .055, .022, .014)


# ---------------------------------------------------------------- 4. brazier
def brazier():
    group('Brazier_Iron')
    for j in range(3):
        with at(rot('Y', 120 * j)):
            leg = curve([(0, 1.10, .055), (0, .98, .15), (0, .78, .135), (0, .52, .10), (0, .28, .19), (0, .12, .315), (0, .075, .37)], 3)
            tube(I, leg, lambda t: .027 + .010 * t, 5)
            tube(I, curve([(0, .70, .125), (0, .72, .21), (0, .64, .235), (0, .615, .19), (0, .65, .175)], 2), lambda t: .015 * (1 - .5 * t), 4)
            ball(I, 0, .075, .372, .050, 8, 4, .9)
            lathe(G, [(.112, .046), (.128, .040)], 8, 0, 0, .330)
            for a in (-34, 0, 34):
                with at(mv(0, .06, .365), rot('Y', a)):
                    toe = [(0, .012, .02), (0, .024, .045), (0, .008, .072), (0, -.038, .088 if a else .094)]
                    tube(I, toe, lambda t: .023 * (1 - t) ** .5 + .003, 5)
    lathe(I, [(.33, 0), (.38, .03), (.41, .016), (.45, .045), (.49, .03), (.55, .024), (.66, .036), (.80, .026), (.93, .036), (1.02, .06), (1.08, .085), (1.13, .10)], 10)
    for h, r in [(.45, .050), (.66, .041), (.93, .042)]: lathe(G, [(h - .01, r), (h + .01, r)], 10)
    gem(G, 0, .34, 0, .022, .03, .06, 5)
    hoop(I, .135, .03, .018, 18, .50)
    # Flared bowl, open at the top.
    rim, n = 1.425, 20
    lathe(I, [(1.13, .10), (1.155, .17), (1.20, .235), (1.29, .30), (1.375, .345), (1.40, .385), (rim, .39)], n)
    for a, b in [((rim, .39), (rim, .35)), ((rim, .35), (1.36, .31))]: strip(I, ring(*a, n), ring(*b, n))
    hoop(G, .398, .020, .02, n, 1.412)
    hoop(G, .312, .014, .02, n, 1.297)
    for j in range(12):
        with at(spoke(rim, .372, j * 30)):
            tall = .075 if j % 2 == 0 else .045
            with at(rot('X', 12)): prism(I, [(-.028, -.01), (.028, -.01), (.016, tall * .5), (0, tall), (-.016, tall * .5)], -.008, .008)
        with at(spoke(1.392, .388, j * 30 + 15)): nail(G, 0, 0, -.004, .012)
    for j in range(8):  # brass tracery round each vent
        with at(spoke(1.235, .262, j * 45 + 22.5), rot('X', 37)):
            archframe(G, .032, -.03, .01, .058, .008, -.012, .012, 3, sides=3)

    group('Brazier_Collar')
    lathe(D, [(1.035, .172), (1.115, .172)], 20)
    for h in (1.026, 1.124): hoop(G, .186, .018, .034, 20, h)
    for j in range(6):
        with at(spoke(1.075, .13, j * 60 + 30)): box(I, 0, -.012, 0, .02, .024, .07)

    group('Brazier_Coals_Glow')
    for j in range(8):
        with at(spoke(1.235, .262, j * 45 + 22.5), rot('X', 37)):
            face(EMBER, [(x, y, .004) for x, y in gothic(.032, -.03, .01, .058, 3)])
    for j in range(12):
        with at(spoke(1.075, .172, j * 30)):
            rune(VIOLET, j, .044, .056, .0055, .002)
    for i in range(38):
        ringno = 0 if i < 16 else 1 if i < 28 else 2 if i < 35 else 3
        cnt, r, h = [(16, .285, 1.40), (12, .205, 1.475), (7, .115, 1.55), (3, .045, 1.61)][ringno]
        a = i * tau / cnt + ringno * .5 + rng.uniform(-.1, .1)
        s = rng.uniform(.050, .066)
        m = D if rng.random() < .2 else SUN if (ringno >= 1 and rng.random() < .18) else EMBER if rng.random() < .22 else CINDER
        with at(mv(r * sin(a), h + rng.uniform(-.012, .012), r * cos(a)), rot('Y', rng.uniform(0, 360)), rot('X', rng.uniform(-35, 35))):
            q = [rng.uniform(.82, 1.12) for _ in range(3)]
            lathe(m, [(-s * .8, s * .45), (-s * .1, s * q[0]), (s * .5, s * .85 * q[1]), (s * .85 * q[2], s * .35)], 5)
    lathe(EMBER, [(1.36, .31), (1.43, .25), (1.52, .14), (1.58, .03)], 10)


# ---------------------------------------------------------------- 5. armoury rack
def blade():
    """Halberd axe-head: thin grid from socket to a curved zero-thickness edge, facing +X."""
    k = 8
    cols = []
    for x, half, t, bow in [(.015, .055, .014, 0), (.075, .05, .012, 0), (.15, .10, .008, .012), (.19, .165, 0, .05)]:
        cols.append([(x + bow * (1 - (2 * i / k - 1) ** 2), half * (2 * i / k - 1) - (.02 if x > .1 else 0), t) for i in range(k + 1)])
    for a, b in zip(cols, cols[1:]):
        mat = STEEL
        for s in (1, -1):
            p, q = [(x, y, s * t) for x, y, t in a], [(x, y, s * t) for x, y, t in b]
            strip(mat, *((q, p) if s > 0 else (p, q)), False)
        for i in (0, -1):
            q = [(*a[i][:2], -a[i][2]), (*b[i][:2], -b[i][2]), (*b[i][:2], b[i][2]), (*a[i][:2], a[i][2])]
            face(mat, q if i == 0 else q[::-1])


def halberd(x, s):
    with at(mv(x, 0, .02)):
        tube(DARK, [(0, .20, 0), (0, 1.62, 0)], .019, 7)
        lathe(I, [(.17, .012), (.20, .025), (.26, .022)], 8)
        for h in (.62, 1.12, 1.44): lathe(G, [(h, .024), (h + .016, .024)], 8)
        lathe(G, [(1.55, .026), (1.575, .034), (1.60, .026)], 8)
        lathe(I, [(1.59, .027), (1.80, .027), (1.83, .036), (1.85, .022)], 8)
        lathe(STEEL, [(1.845, .014), (1.90, .032), (2.10, 0)], 4)
        with at(mv(0, 1.71, 0), rot('Y', 0 if s > 0 else 180)):
            blade()
            tube(STEEL, curve([(-.015, 0, 0), (-.07, .012, 0), (-.100, -.012, 0), (-.115, -.055, 0)], 2), lambda t: .024 * (1 - t) + .001, 4, flat=.5)
            for q in (0, 180):
                with at(rot('Y', q), mv(0, 0, .027)): star(G, 4, .034, .013, .01)
        # Warden pennon.
        with at(mv(0, 1.50, .022)):
            for z, f in ((.003, 1), (.0, -1)):
                q = [(-.055, .03, z), (-.045, -.13, z), (0, -.09, z), (.045, -.13, z), (.055, .03, z)]
                face(RED, q[::f])
        lathe(G, [(1.522, .030), (1.538, .030)], 8)


def staff(x, kind):
    mat = C if kind == 0 else VIOLET
    group('Rack_Weapons')
    with at(mv(x, 0, .02)):
        wob = [(0, .20, 0), (.008, .55, .004), (-.008, .95, 0), (.006, 1.3, -.004), (0, 1.58, 0)]
        tube(WOOD, curve(wob, 2), lambda t: .017 + .008 * t, 6)
        lathe(G, [(.17, .010), (.20, .026), (.25, .021)], 8)
        for h in (.60, 1.22, 1.52): lathe(G, [(h, .030), (h + .02, .030)], 8)
        lathe(BLUE if kind == 0 else RED, [(.90, .024), (.915, .030), (1.085, .031), (1.10, .025)], 8)
        for h in (.90, 1.088): lathe(G, [(h, .033), (h + .014, .033)], 8)
        if kind == 0:  # four claws grip the crystal
            lathe(G, [(1.57, .026), (1.60, .045), (1.625, .03)], 8)
            for j in range(4):
                with at(rot('Y', 45 + 90 * j)):
                    tube(G, curve([(0, 1.60, .025), (0, 1.66, .085), (0, 1.76, .088), (0, 1.84, .045)], 2), lambda t: .015 * (1 - .75 * t), 4)
        else:  # a crescent cradle
            lathe(G, [(1.57, .026), (1.59, .042), (1.62, .024)], 8)
            with at(mv(0, 1.755, 0)): crescent(G, .142, .024, 14)
            with at(mv(0, 1.645, .02)): star(G, 6, .034, .015, .016)
    group('Rack_Crystals_Glow')
    with at(mv(x, 0, .02)):
        if kind == 0:
            gem(mat, 0, 1.715, 0, .052, .20, .09, 6)
        else:
            gem(mat, 0, 1.775, 0, .046, .165, .085, 6)
            for s in (-1, 1): gem(mat, s * .098, 1.90, 0, .013, .035, .025, 4)


def rack():
    group('Rack_Frame')
    for s in (-1, 1):
        x = s * .80
        box(DARK, x, .06, -.06, .13, 1.44, .13, .014)
        box(WOOD, x, 0, 0, .15, .10, .58, .016)
        for z in (-.27, .27): box(I, x, .0, z, .165, .115, .045, .008)
        lathe(I, [(1.49, .088), (1.53, .088), (1.55, .06), (1.63, 0)], 4, pi / 4, x, -.06)
        lathe(G, [(1.478, .098), (1.492, .098)], 4, pi / 4, x, -.06)
        for h in (.30, 1.24): box(I, x, h - .012, -.06, .145, .134, .145, .006)
        # Knee braces.
        with at(mv(x, .10, .185), rot('X', -38)): box(WOOD, 0, 0, 0, .06, .30, .05, .008)
        for h in (.36, 1.30):
            for dx in (-.04, .04): nail(G, x + dx, h - .004, .0125, .013)
    # Foot tray and two rails, strapped in iron.
    box(WOOD, 0, .12, .02, 1.50, .06, .26, .010)
    box(DARK, 0, .18, .135, 1.50, .055, .03, .008)
    box(DARK, 0, .18, -.095, 1.50, .055, .03, .008)
    for h, m in ((.32, WOOD), (1.26, WOOD)): box(m, 0, h, -.06, 1.50, .11, .06, .010)
    # Back boards behind the shield.
    for i in range(6): box(DARK if i % 2 else WOOD, -.40 + .16 * i, .43, -.066, .155, .83, .026, .006)
    for s in (-1, 1):
        with at(mv(s * .60, .43, -.075), rot('Z', s * 15.5)): box(DARK, 0, .0, 0, .055, .84, .03, .006)
    group('Rack_Iron')
    for x in (-.60, -.385, .385, .60):
        box(I, x, 1.285, -.025, .085, .06, .012, .003)
        # U hook closing round each shaft.
        tube(I, curve([(x - .036, 1.315, -.03), (x - .040, 1.315, .035), (x, 1.315, .064), (x + .040, 1.315, .035), (x + .036, 1.315, -.03)], 2), .010, 3)
        lathe(I, [(.18, .046), (.205, .046), (.205, .030)], 8, 0, x, .02)
    for x in (-.70, 0, .70): box(I, x, .112, .02, .035, .134, .29, .004)
    for x in (-.24, .24): box(I, x, 1.25, -.06, .04, .13, .072, .004)

    group('Rack_Weapons')
    halberd(-.60, -1)
    halberd(.60, 1)
    staff(-.385, 0)
    staff(.385, 1)

    # Heater shield, bowed about its vertical axis.
    group('Rack_Shield')
    W, H, cols = .29, .74, 10
    y0 = 1.245
    half = lambda v: W * (1 if v < .36 else 1 - ((v - .36) / .64) ** 2.1)
    zz = lambda x: .165 - .75 * x * x
    topy = lambda u: -.035 * (1 - (2 * abs(abs(u) - .5)) ** 2) if abs(u) <= 1 else 0
    vs = [0, .18, .36, .5, .63, .75, .85, .93, 1]

    def pt(u, v, lift=0):
        x = u * half(v)
        return (x, y0 - H * v + topy(u) * (1 - v) ** 3, zz(x) + lift)
    us = [2 * i / cols - 1 for i in range(cols + 1)]
    for a, b in zip(vs, vs[1:]):
        for i in range(cols):
            u0, u1 = us[i], us[i + 1]
            quarter = BLUE if (u0 < -.01) == (a < .5) else NIGHT
            face(quarter, [pt(u0, b), pt(u1, b), pt(u1, a), pt(u0, a)])
        for u0, u1 in zip(us[:-1:2], us[2::2]):
            face(DARK, [pt(u0, a, -.018), pt(u1, a, -.018), pt(u1, b, -.018), pt(u0, b, -.018)])
    edge = [pt(u, 0) for u in us[::-1]] + [pt(-1, v) for v in vs[1:]] + [pt(1, v) for v in vs[-2:0:-1]]
    tube(G, [(x, y, z - .006) for x, y, z in edge], .017, 5, True)
    # Gold pale and fess split the quarters.
    for u0, u1, v0, v1 in [(-.055, .055, .02, .97), (-.97, .97, .47, .515)]:
        k = 8
        for i in range(k):
            f = lambda t: i / k * (1 - t) + (i + 1) / k * t
            if v1 - v0 > .5:
                a, b = v0 + (v1 - v0) * f(0), v0 + (v1 - v0) * f(1)
                q = [(-.014, b), (.014, b), (.014, a), (-.014, a)]
                face(G, [(x, pt(0, v)[1], zz(x) + .005) for x, v in q])
            else:
                a, b = u0 + (u1 - u0) * f(0), u0 + (u1 - u0) * f(1)
                face(G, [pt(a, v1, .005), pt(b, v1, .005), pt(b, v0, .005), pt(a, v0, .005)])
    with at(mv(0, .885, zz(0) + .004)):
        with at(rot('X', 90)): lathe(G, [(0, .155), (.012, .148), (.014, .135)], 18)
        with at(rot('X', 90)): lathe(BLUE, [(.012, .134), (.018, .128)], 18)
        with at(mv(0, -.012, .018)): crescent(G, .098, .022, 12, False)
        with at(mv(0, .036, .018)): star(G, 5, .042, .017, .020)
    for s in (-1, 1):
        for v, du in [(.05, .88), (.30, .90)]:
            x, y, z = pt(s * du, v)
            nail(G, x, y, z + .001, .014, 6)
        with at(mv(*pt(s * .55, .17, .003)), rot('Y', s * 12)): star(G, 4, .042, .014, .012)
        with at(mv(*pt(s * .42, .72, .003)), rot('Y', s * 7)): star(G, 4, .030, .010, .010)
    for x in (-.16, .16): box(I, x, 1.13, .045, .03, .05, .19)


# ---------------------------------------------------------------- 6. tapestry
def tapestry():
    px, pole = .72, 2.72
    group('Tapestry_Frame')
    for s in (-1, 1):
        x = s * px
        lathe(I, [(.10, .030), (2.86, .030)], 8, pi / 8, x)
        lathe(I, [(.05, .062), (.12, .062), (.15, .036), (.20, .046), (.23, .03)], 8, pi / 8, x)
        for h in (.62, 1.65, 2.40):
            lathe(I, [(h - .035, .032), (h - .012, .046), (h + .012, .046), (h + .035, .032)], 8, pi / 8, x)
            strip(G, *[[(x + q[0], q[1], q[2]) for q in ring(h + d, .048, 8, pi / 8)] for d in (-.011, .011)])
        # Spear finial.
        lathe(I, [(2.84, .034), (2.87, .054), (2.90, .054), (2.93, .024), (2.95, .034), (2.97, .022)], 8, pi / 8, x)
        lathe(G, [(2.875, .059), (2.893, .059)], 8, pi / 8, x)
        lathe(I, [(2.965, .016), (3.03, .046), (3.20, 0)], 4, 0, x)
        for q in (-1, 1):
            tube(I, curve([(x, 2.965, 0), (x + q * .045, 2.985, 0), (x + q * .062, 3.03, 0), (x + q * .045, 3.05, 0)], 1), lambda t: .011 * (1 - .6 * t), 4)
        # Feet run forward; the back stays flush for a wall.
        tube(I, curve([(x, .16, .02), (x, .13, .16), (x, .055, .28), (x, .028, .38), (x, .045, .42), (x, .075, .405)], 2), lambda t: .029 - .010 * t, 5)
        tube(I, curve([(x, .16, -.01), (x, .08, -.045), (x, .022, -.062)], 2), lambda t: .028 - .006 * t, 6)
        tube(I, curve([(x, .52, .02), (x, .40, .07), (x, .22, .20), (x, .075, .27)], 2), .014, 4)
        # Scroll brackets under the arch.
        tube(I, curve([(x, 2.45, 0), (x - s * .06, 2.56, 0), (x - s * .15, 2.60, 0), (x - s * .17, 2.54, 0), (x - s * .12, 2.525, 0)], 2), lambda t: .014 * (1 - .5 * t), 4)
    # Pointed crown between the posts.
    a = [(x, y, 0) for x, y in gothic(px, 2.80, 2.80, 3.06, 7)[2:]]
    tube(I, a, .021, 6)
    b = [(x, y, 0) for x, y in gothic(px, 2.76, 2.76, 2.96, 7)[2:]]
    tube(G, b, .009, 4)
    for x in (-.36, -.18, .18, .36):
        y = 2.80 + .26 * (1 - abs(x) / px) ** .625
        rod(I, (x, pole, 0), (x, y, 0), .010, 5)
    with at(mv(0, 2.86, 0)):
        tube(G, [(.085 * cos(t), .085 * sin(t), 0) for t in (j * tau / 14 for j in range(14))], .011, 4, True)
        star(G, 4, .078, .026, .016, True)
    gem(G, 0, 3.075, 0, .024, .075, .03, 4)
    rod(I, (-px, pole, 0), (px, pole, 0), .020, 8)
    rod(I, (-px, .30, 0), (px, .30, 0), .016, 6)
    for x in (-.40, 0, .40): gem(G, x, .30, 0, .032, .04, .04, 4)

    # Cloth: soft folds that open towards the hem, five scallops.
    group('Tapestry_Cloth')
    W, top, hem, n, N = .60, 2.62, .72, 40, 5
    off = .045

    def fold(u, v):
        return off + (.002 + .026 * v) * cos(u * pi * N) + .008 * v * sin(u * 7 + 1)

    def low(u):
        return hem - .13 * abs(cos(u * pi * N / 2 + (0 if N % 2 else pi / 2))) ** .75

    def pt(u, v, lift=0.):
        y = top + (low(u) - top) * v if v > .75 else top + (hem - .06 - top) * v
        if v > .75:
            base = top + (hem - .06 - top) * .75
            y = base + (low(u) - base) * (v - .75) / .25
        return Vector((W * u * (1 - .012 * sin(pi * v)), y, fold(u, v) + lift))
    us = [2 * i / n - 1 for i in range(n + 1)]
    vs = [0, .08, .2, .32, .44, .56, .68, .75, .87, 1]
    for a, b in zip(vs, vs[1:]):
        for i in range(n):
            u0, u1 = us[i], us[i + 1]
            edge = min(i, n - 1 - i) < 4 or a >= .75 or b <= .08
            face(NIGHT if edge else RED, [pt(u0, b), pt(u1, b), pt(u1, a), pt(u0, a)])
    back = [0, .32, .75, .87, 1]
    for a, b in zip(back, back[1:]):  # plain lining
        for i in range(0, n, 2):
            u0, u1 = us[i], us[i + 2]
            face(NIGHT, [pt(u0, a, -.012), pt(u1, a, -.012), pt(u1, b, -.012), pt(u0, b, -.012)])
    for s, k in ((-1, 0), (1, n)):
        e = [pt(us[k], v) for v in vs]
        f = [pt(us[k], v, -.012) for v in vs]
        strip(NIGHT, *((e, f) if s < 0 else (f, e)), False)
    group('Tapestry_Gold')
    # Braid along the border, following the folds.
    for s in (-1, 1):
        for v0, v1 in zip(vs[1:8], vs[2:8]):
            a, b = sorted((s * .80, s * .775))
            face(G, [pt(a, v1, .004), pt(b, v1, .004), pt(b, v0, .004), pt(a, v0, .004)])
    for v, d in ((.08, .009), (.75, .011)):
        for i in range(4, n - 4):
            face(G, [pt(us[i], v + d, .004), pt(us[i + 1], v + d, .004), pt(us[i + 1], v - d, .004), pt(us[i], v - d, .004)])
    # Fringe follows the scallops; a tassel hangs from each point between them and at each tip.
    for i in range(n):
        a, b = pt(us[i], 1, .003), pt(us[i + 1], 1, .003)
        dn, up, z = Vector((0, -.055, 0)), Vector((0, .018, 0)), Vector((0, 0, -.018))
        mid = (a + b) / 2 + dn
        face(G, [a, b, b + up, a + up])
        face(G, [a, mid, b])
        face(G, [b + z, mid + z, a + z])
    for k in range(N):
        u = (2 * k - (N - 1)) / N
        p = pt(u, 1, -.006)
        with at(mv(*p)):
            lathe(G, [(-.175, .027), (-.075, .018), (-.062, .009), (-.042, .021), (-.022, .007), (.01, .005)], 6)
    for k in range(7):  # hanging rings
        x = -.54 + .18 * k
        with at(mv(x, pole - .015, .006), rot('Y', 90)):
            tube(G, [(.036 * cos(t), .042 * sin(t), 0) for t in (j * tau / 8 for j in range(8))], .007, 3, True)
        box(G, x, top - .045, off + .001, .034, .085, .030)
    rod(I, (-.62, top, off - .004), (.62, top, off - .004), .014, 6)
    # Emblem.
    with at(mv(0, 1.82, off + .018)):
        with at(rot('Z', -38)): crescent(G, .265, .040, 18, False)
        with at(mv(.075, .10, 0)): star(G, 8, .125, .042, .034)
        for j in range(10):
            t = radians(36 * j + 8)
            with at(mv(.375 * cos(t), .43 * sin(t), .004)): star(G, 4, .030 if j % 2 else .018, .008, .010)
    with at(mv(0, 1.24, off + .02)):
        star(G, 4, .085, .022, .022)
        for s in (-1, 1):
            with at(mv(s * .135, .02, 0)): star(G, 4, .045, .013, .014)
            tube(G, curve([(s * .19, .02, 0), (s * .26, .06, 0), (s * .33, .02, 0), (s * .30, -.03, 0), (s * .265, .005, 0)], 2), lambda t: .009 * (1 - .5 * t), 3)
    for k in range(N):
        u = (2 * k - (N - 1)) / N
        with at(mv(*pt(u, .90, .004))): star(G, 4, .040, .013, .010)
    group('Tapestry_Gem_Glow')
    with at(mv(0, 2.86, 0)): ball(C, 0, 0, 0, .024, 8, 5)
    with at(mv(.075, 1.92, off + .046)): ball(C, 0, 0, 0, .016, 8, 4)


ASSETS = [('citadel_orrery_v4', orrery), ('citadel_alchemy_desk_v4', desk), ('citadel_throne_chair_v4', throne),
          ('citadel_brazier_stand_v4', brazier), ('citadel_weapon_rack_v4', rack), ('citadel_tapestry_frame_v4', tapestry)]


# ---------------------------------------------------------------- export
RAYS = [Vector((sqrt(1 - z * z) * cos(k * 2.399963), sqrt(1 - z * z) * sin(k * 2.399963), z))
        for k in range(128) for z in [1 - (2 * k + 1) / 128]]


def cull():
    """Drop faces nothing can see: joints buried in other parts, backs against panels, soles
    on the floor. A face goes only if every ray from every sample point is blocked."""
    verts, polys = [], []
    for _, faces in groups.values():
        for _, pts, _ in faces:
            polys.append(tuple(range(len(verts), len(verts) + len(pts))))
            verts += pts
    low = min(p.y for p in verts)
    polys.append(tuple(range(len(verts), len(verts) + 4)))
    verts += [Vector((x, low - 1e-4, z)) for x, z in [(-9, -9), (-9, 9), (9, 9), (9, -9)]]
    tree = BVHTree.FromPolygons(verts, polys)
    for key, (pivot, faces) in groups.items():
        keep = []
        for f in faces:
            pts = f[1]
            n = newell(pts).normalized()
            mid = sum(pts, Vector()) / len(pts)
            rays = [r for r in RAYS if r.dot(n) > .03]
            spots = [mid] + [p.lerp(mid, .06) for p in pts] + [a.lerp(b, .5).lerp(mid, .06) for a, b in zip(pts, pts[1:] + pts[:1])]
            if any(tree.ray_cast(q + n * 4e-4, r)[0] is None for q in spots for r in rays): keep.append(f)
        groups[key] = (pivot, keep)
    for pivot, faces in groups.values():
        pivot.y -= low
        for f in faces:
            for p in f[1]: p.y -= low


def finish():
    objs = []
    for name, (pivot, faces) in groups.items():
        if not faces: continue
        verts, polys, uvs, ids, slots = [], [], [], [], []
        for m, pts, uv in faces:
            mat = materials[m]
            if mat not in slots: slots.append(mat)
            polys.append(range(len(verts), len(verts) + len(pts)))
            verts += [bc(p - pivot) for p in pts]
            uvs += uv
            ids.append(slots.index(mat))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], [tuple(p) for p in polys])
        for mat in slots: me.materials.append(mat)
        me.polygons.foreach_set('material_index', ids)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for p in uvs for c in p])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.set_sharp_from_angle(angle=radians(38))
        me.update()
        o = bpy.data.objects.new(name, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    groups.clear()
    return objs


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint()
    for name, make in ASSETS:
        rng.seed(name)
        make()
        cull()
        objs = finish()
        bpy.context.view_layer.update()
        tris = 0
        for o in objs:
            o.data.calc_loop_triangles()
            tris += len(o.data.loop_triangles)
        P = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        lo, hi = [[f(p[k] for p in P) for k in range(3)] for f in (min, max)]
        print(f'BUILT {name}: {tris} tris, w{hi[0]-lo[0]:.3f} h{hi[2]-lo[2]:.3f} d{hi[1]-lo[1]:.3f} floor {lo[2]:.4f}', [(o.name, len(o.data.loop_triangles)) for o in objs])
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True,
                                  export_lights=False, export_cameras=False, export_animations=False,
                                  export_yup=True, export_materials='EXPORT')
        for o in objs: bpy.data.objects.remove(o, do_unlink=True)
        if not BUDGET[0] <= tris <= BUDGET[1]: print('OVER BUDGET', name, tris)


# ---------------------------------------------------------------- proof
def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices: d.use = d.type == 'OPTIX'
    assert any(d.use for d in prefs.devices), 'no OPTIX device'
    sc.cycles.device = 'GPU'
    sc.cycles.denoiser = 'OPTIX'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.30, .28, .62, 1)
    bg.inputs[1].default_value = .55
    # Bloom, as in the v3 plates.
    ng = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    src, glare, out = [ng.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput')]
    for k, v in [('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 1.6), ('Strength', .22), ('Size', .45)]:
        if glare.inputs.get(k): glare.inputs[k].default_value = v
    ng.links.new(src.outputs[0], glare.inputs[0])
    ng.links.new(glare.outputs[0], out.inputs[0])
    sc.compositing_node_group = ng
    # Seamless plum backdrop.
    prof = [(9, 0), (-2.2, 0)] + [(-2.2 - 1.6 * sin(a), 1.6 - 1.6 * cos(a)) for a in (radians(9 * j) for j in range(1, 11))] + [(-3.8, 12)]
    vs = [bc((x, y, z)) for z, y in prof for x in (-20, 20)]
    me = bpy.data.meshes.new('Cyc')
    me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.shade_smooth()
    m = bpy.data.materials.new('Cyc')
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (.055, .042, .115, 1)
    p.inputs['Roughness'].default_value = .55
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyc', me))
    return sc


def lamp(pos, target, power, col, size):
    data = bpy.data.lights.new('Studio', 'AREA')
    data.energy, data.color, data.shape, data.size = power, col, 'DISK', size
    o = bpy.data.objects.new('Studio', data)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def place(name, x, z, yaw):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    mat = mv(x, -z, 0) @ rot('Z', yaw)
    for o in set(bpy.data.objects) - before:
        if not o.parent: o.matrix_world = mat @ o.matrix_world


def shoot(sc, path, eye, target, lens, w, h, exposure=0.):
    data = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', data)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.location = bc(eye)
    cam.rotation_euler = (bc(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    data.lens = lens
    sc.view_settings.exposure = exposure
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path, sc.cycles.device)


WARM, COOL = (1, .66, .36), (.36, .55, 1)
LINEUP = [('citadel_orrery_v4', -4.32, 0, 0), ('citadel_alchemy_desk_v4', -2.12, .25, 14), ('citadel_throne_chair_v4', -.38, .15, 16),
          ('citadel_tapestry_frame_v4', 1.12, -.25, 0), ('citadel_brazier_stand_v4', 2.42, .35, 0), ('citadel_weapon_rack_v4', 3.98, 0, -8)]


def sheet():
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc = studio()
    for item in LINEUP: place(*item)
    lamp((-6, 6.5, 7), (-.5, 1, 0), 900, WARM, 3)
    lamp((6, 4, 8), (1, 1.2, 0), 260, (.72, .62, 1), 4)
    lamp((-5.5, 5, -3), (-1.5, 1, 0), 520, COOL, 2)
    lamp((6.5, 5, -3), (1.5, 1, 0), 620, COOL, 2)
    shoot(sc, SHEET, (0, 2.0, 16.5), (0, 1.52, 0), 55, 1600, 900, .35)


def qa(folder, only=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    size = dict(zip([a[0] for a in ASSETS], [2.5, 1.75, 2.3, 1.75, 2.2, 3.3]))
    for name, h in size.items():
        if only and not any(k in name for k in only.split(',')): continue
        for tag, yaw in (('front', 22), ('back', 205)):
            sc = studio()
            place(name, 0, 0, yaw)
            lamp((-4, 5, 5), (0, h / 2, 0), 420, WARM, 2)
            lamp((4, 3, 5), (0, h / 2, 0), 130, (.72, .62, 1), 3)
            lamp((3, 4, -3), (0, h / 2, 0), 300, COOL, 1.5)
            shoot(sc, folder / f'{name}_{tag}.png', (0, h * .5 + 1.1, h * 2.55), (0, h * .47, 0), 78, 900, 900, .35)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if not args or 'build' in args: build()
    if not args or 'sheet' in args: sheet()
    only = next((a[5:] for a in args if a.startswith('only=')), None)
    for a in args:
        if a.startswith('qa='): qa(a[3:], only)
