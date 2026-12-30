"""V4 asset pack, sheet 19: cozy sanctuary hearth and tavern/inn props.

  blender --background --factory-startup --python build_tavern_inn_pack.py -- [build] [sheet] [qa=DIR] [only=NAME]

`build` exports the GLBs, `sheet` renders the lineup from the exported files (both by
default). `qa=DIR` also writes close-ups to DIR; `only=` limits those to matching names.

Everything is modelled in Godot metres: X right, Y up, +Z is the front. bc() is the only
place the axes change. Palette, textures and relief maps follow blender_v3/build_v3.py;
the modelling helpers are the ones from build_citadel_pack.py.
"""
import bpy, bmesh, random, sys
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, sqrt, radians, atan2, degrees
from pathlib import Path
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/tavern_inn'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_19_tavern_inn.png'
BUDGET = (600, 4200)

# name, texture, tint, metallic, roughness, emission. The first block is v3's palette.
PALETTE = {
    'B': ('Ashlar', 'castle_brick', 'ffffff', 0, .78, 0),
    'T': ('Cornice', 'trim_stone', 'ffffff', 0, .65, 0),
    'R': ('Porphyry', 'amethyst_stone', 'ffffff', 0, .86, 0),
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
    # Shared with the citadel pack.
    'SUN': ('Sunfire', None, 'ff9a1c', 0, .4, 2.6),
    'PAPER': ('Parchment', None, 'e6cb98', 0, .85, 0),
    'STEEL': ('Pewter', None, 'a9a6cc', .8, .3, 0),
    'NIGHT': ('Midnight', None, '18205e', 0, .86, 0),
    # The inn's own.
    'WAX': ('Beeswax', None, 'f6c465', 0, .42, .55),
    'COPPER': ('Copper', None, 'd9683a', .75, .28, .05),
    'CHEESE': ('Cheese', None, 'f7c04e', 0, .55, 0),
    'RIND': ('Rind', None, 'c4611f', 0, .6, 0),
    'LINEN': ('Linen', None, 'ecdcc6', 0, .9, 0),
    'CLAY': ('Stoneware', None, 'b99a86', 0, .45, 0),
    'CUT': ('Heartwood', None, 'c48250', 0, .75, 0),
    'MORTAR': ('Mortar', None, '241634', 0, .95, 0),
    'INK': ('Ink', None, '3d1f45', 0, .8, 0),
    'HERB': ('Herb', None, '4c9250', 0, .7, 0),
    'SAGE': ('Sage', None, '86b59a', 0, .75, 0),
    'LAV': ('Lavender', None, 'a873ea', 0, .75, .1),
    'TWI': ('TwilightVelvet', None, '6a35b5', 0, .82, .04),
    'DUSK': ('DuskVelvet', None, '3a2180', 0, .86, 0),
    'GILT': ('GoldThread', None, 'f0a42c', .1, .6, .08),
}
for _k in PALETTE: globals()[_k] = _k
DARK = 'DARK'  # Walnut again, unwrapped onto the texture's dark boards.
S1, S2, S3 = 'S1', 'S2', 'S3'  # Single fieldstones, cut from clean blocks of the stone sheets.
ALIAS = {DARK: 'WOOD', S1: 'T', S2: 'R', S3: 'T'}
TILE = {B: 1.25, T: 1.0, R: 1.2}
# Clean strips inside single boards of p_plank_wood (u0, v0, width, height): no moss, no seams.
BOARD = {WOOD: [(.518, .17, .125, .80), (.195, .40, .118, .58)], DARK: [(.36, .02, .115, .54), (.86, .02, .11, .85)]}
CELL = {S1: [(.20, .555, .26, .14), (.56, .30, .33, .14), (.21, .055, .30, .13)],
        S2: [(.20, .34, .19, .26), (.45, .55, .22, .15), (.89, .42, .10, .20)],
        S3: [(.575, .555, .20, .14)]}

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
    for alias, key in ALIAS.items(): materials[alias] = materials[key]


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
        elif m in CELL:
            uv = block(m, flat)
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


def block(m, flat):
    """Fit one stone face inside one clean block of its texture."""
    lo = [min(p[k] for p in flat) for k in (0, 1)]
    ext = [max(p[k] for p in flat) - lo[k] for k in (0, 1)]
    u0, v0, w, h = rng.choice(CELL[m])
    su, sv = min(.8, w / max(ext[0], 1e-4)), min(.8, h / max(ext[1], 1e-4))
    u0 += rng.random() * (w - ext[0] * su)
    v0 += rng.random() * (h - ext[1] * sv)
    return [(u0 + (p[0] - lo[0]) * su, v0 + (p[1] - lo[1]) * sv) for p in flat]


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


def nail(m, x, y, z, r=.011, n=5):
    P = [(x + r * cos(a), y + r * sin(a), z) for a in (j * tau / n for j in range(n))]
    for j in range(n):
        face(m, [P[j - 1], P[j], (x, y, z + r * .8)])


def flame(x, y, z, h, lean=0.):
    pts = [(x, y, z), (x, y + h * .22, z), (x + lean * .4, y + h * .55, z), (x + lean, y + h, z)]
    tube(A, curve(pts, 2), lambda t: h * .235 * sin(pi * min(1, t * .86 + .14)) ** .8 * (1 - t) ** .45, 7)


# ---------------------------------------------------------------- inn helpers
@contextmanager
def into(name):
    """Drop a few faces into another node, then carry on with the current one."""
    global batch
    before = batch
    group(name)
    yield
    batch = before


def disc(m, r, z0, z1, n=24, x=0, y=0):
    with at(mv(x, y, 0), rot('X', 90)): lathe(m, [(z0, r), (z1, r)], n)


def annulus(m, r0, r1, z, n=32):
    a = [(r1 * cos(j * tau / n), r1 * sin(j * tau / n), z) for j in range(n)]
    b = [(r0 * cos(j * tau / n), r0 * sin(j * tau / n), z) for j in range(n)]
    strip(m, a, b)


def lune(m, R, z=0., n=7, thin=.62):
    """Flat crescent decal in XY, horns towards +Y."""
    a, b = [], []
    for i in range(n + 1):
        t = radians(50 + 260 * i / n)
        a.append((-sin(t) * R, cos(t) * R, z))
        u = radians(75 + 210 * i / n)
        b.append((-sin(u) * R * .80, (.36 + .80 * thin / .62 * cos(u)) * R, z))
    strip(m, a, b, False)


def ink(m, pts, w, z=.002):
    for p, q in zip(pts, pts[1:]):
        p, q = Vector((*p, z)), Vector((*q, z))
        d = (q - p).normalized() * w / 2
        s = Vector((-d.y, d.x, 0))
        face(m, [p - d - s, q + d - s, q + d + s, p - d + s])


def clip(poly, p, n):
    """Keep the part of a convex polygon on the side of p that n points to."""
    out = []
    for a, b in zip(poly[-1:] + poly[:-1], poly):
        da = (a[0] - p[0]) * n[0] + (a[1] - p[1]) * n[1]
        db = (b[0] - p[0]) * n[0] + (b[1] - p[1]) * n[1]
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
        if db >= 0: out.append(b)
    return out


def fieldstones(region, nx, ny, depth, gap=.018, around=None, cut=True, slope=.022):
    """Lay rubble over a convex XY region: jittered Voronoi cells, each a bevelled stone.
    `around` is a convex counter-clockwise outline the stones keep clear of."""
    x0, x1 = min(p[0] for p in region), max(p[0] for p in region)
    y0, y1 = min(p[1] for p in region), max(p[1] for p in region)
    inside = lambda q, poly: all((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0]) > 0
                                 for a, b in zip(poly, poly[1:] + poly[:1]))
    seeds = []
    for j in range(ny):
        for i in range(nx + j % 2):
            q = (x0 + (x1 - x0) * (i + .5 - .5 * (j % 2) + rng.uniform(-.24, .24)) / nx,
                 y0 + (y1 - y0) * (j + .5 + rng.uniform(-.2, .2)) / ny)
            if inside(q, region) and not (around and inside(q, around)): seeds.append(q)
    for s in seeds:
        cell = list(region)
        for t in seeds:
            if t is s: continue
            d = Vector((s[0] - t[0], s[1] - t[1])).normalized()
            cell = clip(cell, ((s[0] + t[0]) / 2 + d.x * gap / 2, (s[1] + t[1]) / 2 + d.y * gap / 2), d)
        if around:
            best = None
            for a, b in zip(around, around[1:] + around[:1]):
                n = Vector((b[1] - a[1], a[0] - b[0])).normalized()
                far = (s[0] - a[0]) * n.x + (s[1] - a[1]) * n.y
                if best is None or far > best[0]: best = (far, a, n)
            _, a, n = best
            cell = clip(cell, (a[0] + n.x * gap, a[1] + n.y * gap), n)
        cell = [p for i, p in enumerate(cell) if (Vector(p) - Vector(cell[i - 1])).length > .02]
        if len(cell) < 3: continue
        if cut:
            cell = [q for i, p in enumerate(cell) for o in (cell[i - 1], cell[(i + 1) % len(cell)])
                    for q in [tuple(Vector(p).lerp(Vector(o), min(.3, .035 / (Vector(o) - Vector(p)).length)))]]
        cx, cy = [sum(p[k] for p in cell) / len(cell) for k in (0, 1)]
        size = min((Vector(p) - Vector((cx, cy))).length for p in cell)
        if size < .03: continue
        k = 1 - min(.45, slope / size)
        z = depth * rng.uniform(.75, 1.1)
        tx, ty = rng.uniform(-.05, .05), rng.uniform(-.05, .05)
        m = rng.choice([S1, S1, S2, S2, S3])
        lo = [(x, y, 0) for x, y in cell]
        hi = [(cx + (x - cx) * k, cy + (y - cy) * k, z + (x - cx) * tx + (y - cy) * ty) for x, y in cell]
        strip(m, lo, hi)
        face(m, hi)


def holed(m, W, y0, y1, w, spring, top, z, n=5):
    """Flat wall with a pointed opening of half-width w that starts at the wall's foot."""
    right = gothic(w, y0, spring, top, n)[1:n + 3]
    for (xa, ya), (xb, yb) in zip(right, right[1:]):
        face(m, [(xa, ya, z), (W, ya, z), (W, yb, z), (xb, yb, z)])
        face(m, [(-W, ya, z), (-xa, ya, z), (-xb, yb, z), (-W, yb, z)])
    face(m, [(-W, top, z), (W, top, z), (W, y1, z), (-W, y1, z)])


def recess(m, w, y0, spring, top, z0, z1, n=5, back=None):
    """The inside of that opening, seen from the front."""
    path = gothic(w, y0, spring, top, n)
    a, b = [(x, y, z0) for x, y in path], [(x, y, z1) for x, y in path]
    strip(m, b, a)
    face(back or m, a)


def candle(x, y, z, h, r=.026, node='Candle_Glow', drips=2):
    with at(mv(x, y, z)):
        lathe(WAX, [(0, r * 1.12), (h * .12, r), (h - .006, r * .97), (h, r * .8), (h - .008, r * .45)], 9)
        for k in range(drips):
            a = rng.uniform(-1, 1) + k * pi
            u, v = r * 1.0 * sin(a), r * 1.0 * cos(a)
            tube(WAX, [(u, h * 1.0, v), (u * 1.08, h * rng.uniform(.4, .65), v * 1.08)], lambda t: .004 + .004 * t, 4)
        rod(D, (0, h - .01, 0), (.002, h + .014, 0), .0028, 3)
        with into(node): flame(0, h + .004, 0, .098, rng.uniform(-.006, .006))


def mug(m, x, y, z, yaw=0, h=.115, r=.043, trim=None, fill=LINEN, foam=False):
    """Flared tankard, handle towards local +X."""
    with at(mv(x, y, z), rot('Y', yaw)):
        lathe(m, [(0, r * 1.12), (h * .1, r * 1.14), (h * .18, r), (h * .92, r * .9), (h, r * .98), (h, r * .84), (h * .88, r * .8)], 11)
        for t in (.28, .74):
            if trim: hoop(trim, r * (1.02 - .1 * t) + .003, .011, .008, 11, h * t)
        tube(m, curve([(r * .9, h * .8, 0), (r * 1.55, h * .82, 0), (r * 1.75, h * .52, 0), (r * 1.4, h * .22, 0), (r * .95, h * .22, 0)], 2), .0075, 5)
        if foam:
            for k in range(4): ball(fill, r * .4 * sin(k * 1.9), h * .97, r * .4 * cos(k * 1.9), r * rng.uniform(.42, .56), 6, 3, .7)
        else: lathe(fill, [(h * .87, r * .82), (h * .9, r * .82)], 11)


def onto(x, y, z, yaw=0):
    """A frame lying on a horizontal surface: local XY is the page, local Z is up."""
    return mv(x, y, z) @ rot('Y', yaw) @ rot('X', -90)


# ---------------------------------------------------------------- 1. round table
def table():
    top = .745
    group('Table_Pedestal')
    lathe(DARK, [(.12, .13), (.16, .165), (.20, .165), (.24, .10), (.30, .085), (.36, .125), (.43, .15), (.50, .125), (.55, .085), (.60, .10), (.64, .20), (.672, .22)], 12)
    hoop(G, .152, .028, .02, 12, .43)
    hoop(G, .172, .022, .02, 12, .18)
    for j in range(4):
        with at(rot('Y', 45 + 90 * j)):
            tube(WOOD, curve([(0, .20, .10), (0, .27, .22), (0, .19, .36), (0, .075, .46), (0, .052, .55)], 3), lambda t: .058 - .014 * t, 6, spin=pi / 6)
            ball(G, 0, .045, .565, .045, 8, 5)
            tube(WOOD, curve([(0, .50, .10), (0, .55, .24), (0, .66, .40), (0, .68, .52)], 2), lambda t: .036 - .008 * t, 5)
            with at(mv(0, .305, .235), rot('X', -25)): star(G, 4, .034, .012, .012)
    group('Table_Top')
    R, n = .775, 7
    edges = [-R + 2 * R * k / n for k in range(n + 1)]
    with at(onto(0, 0, 0)):
        for k in range(n):
            a, b = edges[k] + .004, edges[k + 1] - .004
            arc = [(x, sqrt(max(0, R * R - x * x))) for x in (a + (b - a) * j / 4 for j in range(5))]
            if k == 0: arc[0] = (a, .05)
            if k == n - 1: arc[-1] = (b, .05)
            low = [(x, -y) for x, y in arc]
            prism(WOOD if k % 2 else DARK, low + arc[::-1], top - .05, top - rng.uniform(0, .003), .006)
    with at(mv(0, top - .032, 0)):
        hoop(WOOD, .80, .066, .034, 32)
        hoop(G, .803, .016, .012, 32)
    with at(mv(0, .672, 0)): hoop(DARK, .70, .06, .03, 24)
    for j in range(8):
        with at(spoke(.672, .70, j * 45 + 22.5)):
            if j % 2: star(G, 4, .024, .009, .008)
            else: lune(G, .024, .004)

    group('Table_Map')
    with at(onto(-.05, top + .003, .36, 9)):
        w, h = .31, .205
        nx = 6
        lift = lambda u: .003 + .010 * (u * u)
        rows = [[(w * (2 * i / nx - 1), v * h * (1 + .02 * ((i * 7) % 3 - 1)), lift(2 * i / nx - 1)) for i in range(nx + 1)] for v in (-1, 1)]
        strip(PAPER, rows[0], rows[1], False)
        strip(PAPER, [(x, y, 0) for x, y, _ in rows[0]], rows[0], False)
        for s in (-1, 1):
            with at(mv(s * (w + .008), 0, .024)):
                lathe(PAPER, [(-h * 1.0, .023), (h * 1.0, .023)], 9)
                lathe(RIND, [(-h - .002, .014), (h + .002, .014)], 7)
                for t in (-1, 1): ball(G, 0, t * (h + .012), 0, .014, 6, 4)
        z = .015
        ink(INK, [(-.26, .15), (-.20, .11), (-.21, .05), (-.14, .02), (-.15, -.05), (-.08, -.09), (-.09, -.16)], .007, z)
        ink(BLUE, [(-.27, .02), (-.235, .035), (-.20, .02)], .006, z)
        ink(BLUE, [(-.26, -.05), (-.225, -.035), (-.19, -.05)], .006, z)
        ink(BLUE, [(-.23, -.12), (-.195, -.105), (-.16, -.12)], .006, z)
        for x, y in ((-.02, .10), (.04, .115), (.01, .055)): ink(INK, [(x - .035, y - .025), (x, y + .03), (x + .035, y - .025)], .007, z)
        for k in range(6):
            t = k / 5
            x, y = -.05 + .23 * t, -.09 + .05 * sin(t * 5)
            ink(RED, [(x - .010, y), (x + .010, y + .008 * cos(t * 5))], .008, z)
        for s in (-1, 1): ink(RED, [(.205, -.075 - .022 * s), (.245, -.075 + .022 * s)], .010, z)
        with at(mv(.19, .095, z - .002)):
            star(GILT, 4, .055, .014, .005)
            with at(rot('Z', 45)): star(TWI, 4, .030, .010, .004)
    group('Table_Spread')
    # Candle cluster on a pewter dish.
    with at(mv(-.02, top, -.12)):
        lathe(STEEL, [(0, .10), (.008, .135), (.022, .15), (.022, .138), (.012, .12)], 16)
        candle(-.055, .012, .02, .185, .031)
        candle(.035, .012, -.045, .135, .029)
        candle(.05, .012, .05, .085, .031)
    # Cheese wheel with one wedge pulled out.
    with at(mv(.44, top, -.10), rot('Y', -20)):
        with at(rot('Y', 45)): lathe(CUT, [(0, .195), (.004, .20), (.020, .20), (.024, .192)], 18)
        y0, r, h = .024, .150, .092
        def wedge(a0, a1, n):
            P = [(r * sin(radians(a0 + (a1 - a0) * j / n)), r * cos(radians(a0 + (a1 - a0) * j / n))) for j in range(n + 1)]
            q = lambda s, y: [(x * s, y, z) for x, z in P]
            strip(RIND, q(1, y0), q(1.03, y0 + h * .5), False)
            strip(RIND, q(1.03, y0 + h * .5), q(1, y0 + h - .01), False)
            strip(RIND, q(1, y0 + h - .01), q(.94, y0 + h), False)
            face(RIND, [(0, y0 + h, 0)] + q(.94, y0 + h))
            for (x, z), flip in ((P[0], False), (P[-1], True)):
                c = [(0, y0, 0), (x, y0, z), (x * .99, y0 + h - .008, z * .99), (x * .94, y0 + h, z * .94), (0, y0 + h, 0)]
                face(CHEESE, c if not flip else c[::-1])
        wedge(78, 390, 15)
        with at(mv(.055, 0, .045)): wedge(33, 72, 3)
        with at(onto(0, y0 + h, 0)): lune(GILT, .066, .002, 8)
    mug(STEEL, -.46, top, .06, 150, trim=G, foam=True)
    mug(STEEL, .30, top, .50, -30, trim=G, fill=SUN)
    mug(STEEL, -.30, top, -.46, 80, trim=G, foam=True)
    # Dagger-shaped cheese knife and a scatter of coins.
    with at(onto(.60, top + .006, .20, 65)):
        prism(STEEL, [(-.012, 0), (.012, 0), (.014, .10), (0, .15), (-.012, .10)], -.003, .004)
        rod(DARK, (0, 0, 0), (0, -.075, 0), .010, 6)
        box(G, 0, -.004, -.008, .042, .009, .016)
    for x, z, k in ((-.52, .32, 3), (-.575, .27, 1), (-.47, .365, 1)):
        with at(mv(x, top, z)): lathe(G, [(0, .021), (.007 * k, .021)], 9)


# ---------------------------------------------------------------- 2. stone hearth
def hearth():
    group('Hearth_Stonework')
    box(MORTAR, 0, 0, .07, 2.12, .10, 1.02)
    # Flagged plinth: a rim of separate slabs round the core.
    for k, (x, w) in enumerate([(-.86, .48), (-.36, .50), (.17, .54), (.775, .65)]):
        box([S1, S2, S3, S1][k], x, 0, .43, w - .014, .15, .38, .018)
    for s in (-1, 1):
        box(S2 if s > 0 else S1, s * .93, 0, .01, .34, .135, .44, .018)
        box(S1, s * .93, 0, -.33, .34, .14, .23, .018)
    zf, zb, base, waist = .16, -.40, .13, 1.44
    w, spring, peak, t = .50, .72, 1.16, .15
    # Core: front wall with the pointed firebox, then sides and back.
    holed(MORTAR, .90, base, waist, w, spring, peak, zf)
    recess(B, w, base, spring, peak, -.30, zf)
    for s in (-1, 1):
        with at(mv(s * .90, 0, (zf + zb) / 2), rot('Y', 90 * s)):
            d = (zf - zb) / 2
            face(MORTAR, [(-d, base, 0), (d, base, 0), (d, waist, 0), (-d, waist, 0)])
            fieldstones([(-d - .02, base), (d + .02, base), (d + .02, waist), (-d - .02, waist)], 2, 5, .055, cut=False)
    with at(mv(0, 0, zb), rot('Y', 180)):
        face(MORTAR, [(-.9, base, 0), (.9, base, 0), (.9, waist, 0), (-.9, waist, 0)])
        fieldstones([(-.93, base), (.93, base), (.93, waist), (-.93, waist)], 5, 4, .05, cut=False)
    ringout = gothic(w + t * .8, base - .3, spring, peak + t * 1.1, 5)
    with at(mv(0, 0, zf)):
        fieldstones([(-.93, base), (.93, base), (.93, waist), (-.93, waist)], 7, 6, .06, around=ringout)
        # Dressed voussoirs and quoins round the opening.
        a = [(w, y) for y in (base, .33, .53)] + gothic(w, base, spring, peak, 5)[2:8]
        b = [(w + t, y) for y in (base, .33, .53)] + gothic(w + t, base, spring, peak + t * 1.25, 5)[2:8]
        for i in range(len(a) - 1):
            q = [a[i], b[i], b[i + 1], a[i + 1]]
            cx, cy = [sum(p[k] for p in q) / 4 for k in (0, 1)]
            q = [(cx + (x - cx) * .955, cy + (y - cy) * .955) for x, y in q]
            for f in (1, -1):
                o = q if f > 0 else [(-x, y) for x, y in q[::-1]]
                prism(S1 if (i + (f > 0)) % 3 else S3, o, -.04, .085 + .012 * (i % 2), .016, False)
        with at(mv(0, peak + .085, .07)):
            prism(T, [(-.075, -.10), (.075, -.10), (.105, .13), (-.105, .13)], -.05, .05, .015, False)
            with at(mv(0, .02, .05)): star(G, 4, .066, .024, .022)
    # Chimney breast, tapering to a corniced cap.
    lo, hi, y0, y1, zc = .74, .47, 1.58, 2.30, .06
    trap = [(-lo, y0), (lo, y0), (hi, y1), (-hi, y1)]
    prism(MORTAR, trap, -.38, zc)
    with at(mv(0, 0, zc)): fieldstones([(-lo - .02, y0), (lo + .02, y0), (hi + .02, y1), (-hi - .02, y1)], 5, 4, .055,
                                       around=[(.23 * cos(k * tau / 10), 1.93 + .23 * sin(k * tau / 10)) for k in range(10)])
    with at(mv(0, 0, -.38), rot('Y', 180)): fieldstones(trap, 4, 3, .045, cut=False)
    lean = degrees(atan2(lo - hi, y1 - y0))
    for s in (-1, 1):
        with at(mv(s * lo, y0, (zc - .38) / 2), rot('Y', 90 * s), rot('X', -lean)):
            L = sqrt((lo - hi) ** 2 + (y1 - y0) ** 2)
            fieldstones([(-.23, 0), (.23, 0), (.23, L), (-.23, L)], 2, 3, .045, cut=False)
    box(T, 0, 2.285, -.16, 1.10, .07, .60, .02)
    box(T, 0, 2.355, -.16, 1.22, .085, .70, .025)
    box(G, 0, 2.352, -.16, 1.16, .014, .655)
    box(S2, 0, 2.44, -.16, .98, .075, .50, .02)
    for s in (-1, 1):
        for z in (.13, -.45):
            with at(mv(s * .53, 2.44, z)):
                lathe(T, [(0, .055), (.04, .055), (.05, .035), (.12, 0)], 4, pi / 4)
    with at(mv(0, 2.38, .16)):
        prism(T, gothic(.155, 0, .05, .185, 4), -.06, .035, .012)
        with at(mv(0, .082, .036)): crescent(G, .052, .014, 8, False)

    group('Hearth_Mantel')
    box(WOOD, 0, 1.435, -.03, 2.12, .055, .74, .012)
    box(DARK, 0, 1.488, -.02, 2.20, .085, .82, .018)
    box(WOOD, 0, 1.572, -.02, 2.16, .024, .79, .008)
    for s in (-1, 1):
        for y in (1.498, 1.560): rod(G, (-1.06, y, .392), (1.06, y, .392), .0055, 4) if s > 0 else None
        with at(mv(s * .80, 0, zf + .03), rot('Y', -90)):
            prism(WOOD, [(-.02, 1.08), (.05, 1.09), (.085, 1.16), (.075, 1.24), (.10, 1.31), (.175, 1.36), (.195, 1.44), (-.02, 1.44)], -.065, .065)
        with at(mv(s * .80, 1.155, zf + .118)): star(G, 4, .046, .016, .016)
    for k in range(9):
        with at(mv(-.92 + .23 * k, 1.529, .392)):
            if k % 2 == 0: star(G, 4, .024, .009, .010)
            else:
                with at(mv(0, .002, .001), rot('Z', -35)): lune(G, .025, .002)
    # Moon medallion on the breast.
    with at(mv(0, 1.93, zc + .02)):
        disc(NIGHT, .185, 0, .05, 20)
        with at(rot('X', 90)): hoop(G, .212, .075, .032, 20, .03)
        with at(mv(-.01, -.01, .052), rot('Z', -35)): crescent(G, .125, .026, 12, False)
        with at(mv(.055, .045, .051)): star(G, 5, .036, .015, .012)
    with into('Hearth_Runes_Glow'):
        for j in range(8):
            with at(mv(0, 1.93, zc + .074), rot('Z', 45 * j + 22.5), mv(0, .158, 0)): rune(C, j, .024, .032, .0035, .0)
    # Things kept on the shelf.
    y = 1.596
    for x, z, h in ((-.93, .20, .15), (-.84, .27, .10)):
        lathe(STEEL, [(y, .045), (y + .008, .048), (y + .012, .03)], 10, 0, x, z)
        candle(x, y + .01, z, h, .026, 'Hearth_Candle_Glow')
    for k, (m, h, d) in enumerate([(RED, .036, .16), (BLUE, .032, .145)]):
        with at(mv(.88, y + .037 * k, .19), rot('Y', 12 - 25 * k)):
            box(PAPER, 0, .005, 0, .20, h - .01, d - .012)
            for yy in (0, h - .006): box(m, 0, yy, 0, .212, .006, d)
            box(m, -.103, 0, 0, .008, h, d)
            box(G, 0, h, 0, .03, .0015, .03)
    with at(mv(.90, y + .069, .19)):
        lathe(LEAF, [(0, .026), (.008, .036), (.035, .034), (.055, .012), (.075, .012), (.079, .017)], 9)
        lathe(CUT, [(.079, .010), (.095, .011)], 6)

    group('Hearth_Fire')
    for s in (-1, 1):  # andirons
        rod(I, (s * .24, .20, -.24), (s * .24, .20, .13), .012, 4)
        tube(I, curve([(s * .24, .13, .13), (s * .24, .22, .13), (s * .24, .34, .15)], 2), .013, 5)
        ball(G, s * .24, .36, .152, .028, 7, 4)
        rod(I, (s * .24, .13, -.24), (s * .24, .20, -.24), .012, 4)
    logs = [((-.34, .245, -.03), (.33, .25, -.07), .056), ((-.31, .245, -.17), (.35, .245, -.15), .052), ((-.24, .335, -.13), (.26, .345, -.05), .050)]
    for p, q, r in logs: tube(DARK, [p, q], r, 8)
    with into('Hearth_Embers_Glow'):
        for p, q, r in logs:
            p, q = Vector(p), Vector(q)
            d = (q - p).normalized()
            tube(EMBER, [p - d * .004, p + d * .012], r * .82, 7)
            tube(EMBER, [q - d * .012, q + d * .004], r * .82, 7)
            for k in range(3):
                a = p.lerp(q, .2 + .25 * k)
                for g in (0, 1):
                    n = Vector((0, sin(.5 + g), cos(.5 + g))) * (r * 1.02)
                    e = a + d * .11 + Vector((0, sin(.8 + g * .8), cos(.8 + g * .8))) * (r * 1.02)
                    u = Vector((0, .008, -.004))
                    face(EMBER, [a + n - u, e - u * .3, e + u * .3, a + n + u])
        for k in range(15):
            x, z = rng.uniform(-.36, .36), rng.uniform(-.23, .07)
            with at(mv(x, .125, z), rot('Y', rng.uniform(0, 90))):
                lathe(rng.choice([EMBER, EMBER, SUN, D]), [(0, .05), (.03, .044), (rng.uniform(.045, .07), .016)], 5)
        for x, z, h in ((-.19, -.10, .25), (-.07, -.07, .31), (.06, -.12, .29), (.18, -.08, .23), (.0, -.02, .19)):
            flame(x, .30, z, h, rng.uniform(-.03, .03))
        for x, z, h in ((-.25, -.05, .17), (.11, -.02, .20), (-.12, -.0, .18), (.25, -.12, .16)):
            tube(SUN, curve([(x, .28, z), (x + .01, .28 + h * .5, z), (x - .01, .28 + h, z)], 2), lambda t: h * .21 * sin(pi * min(1, t * .86 + .14)) ** .8 * (1 - t) ** .45, 6)

    group('Hearth_Crane')
    tube(I, curve([(-.47, .92, .06), (-.2, .985, .06), (.02, .985, .06), (.07, .96, .06)], 3), .013, 5)
    rod(I, (-.47, .80, .06), (-.24, .965, .06), .010, 4)
    rod(I, (-.47, .74, .06), (-.47, .97, .06), .018, 5)
    group('Hearth_Kettle', (0, .985, .06))
    with at(mv(0, .60, .06)):
        lathe(COPPER, [(0, .085), (.012, .115), (.06, .145), (.105, .138), (.145, .10), (.16, .072), (.168, .076)], 14)
        lathe(COPPER, [(.168, .074), (.185, .05), (.192, .015)], 12)
        ball(G, 0, .205, 0, .016, 7, 4)
        hoop(G, .148, .014, .01, 14, .072)
        tube(COPPER, curve([(.12, .06, 0), (.19, .085, 0), (.205, .14, 0), (.245, .165, 0)], 2), lambda t: .026 - .013 * t, 6)
        bail = [(.115 * cos(a), .125 + .185 * sin(a), 0) for a in (pi * j / 8 for j in range(9))]
        tube(I, bail, .007, 4)
        tube(I, curve([(0, .305, 0), (.018, .33, 0), (0, .355, 0), (0, .385, 0)], 2), .006, 4)

    group('Hearth_Firewood')
    r = .062
    for row in range(3):
        for k in range(3 - row):
            x, y = .70 + r * 2.04 * k + r * 1.02 * row, .15 + r + r * 1.76 * row
            L, j = rng.uniform(.27, .32), rng.uniform(-.012, .012)
            tube(DARK if (k + row) % 2 else WOOD, [(x, y, .44 - L / 2 + j), (x, y, .44 + L / 2 + j)], r * .97, 8, spin=rng.random())
            for z, f in ((.44 + L / 2 + j + .001, 1), (.44 - L / 2 + j - .001, -1)):
                for m, s in ((CUT, .84), (RIND, .42)) if f > 0 else ((CUT, .84),):
                    P = [(x + r * s * cos(a), y + r * s * sin(a), z + (.001 if s < .5 else 0)) for a in (tau * i / 8 for i in range(8))]
                    face(m, P[::f])
    # Copper coal bucket with a poker standing in it.
    with at(mv(-.84, .15, .44)):
        lathe(COPPER, [(0, .075), (.01, .082), (.15, .112), (.158, .118), (.158, .106), (.12, .10)], 12)
        hoop(G, .100, .014, .008, 12, .085)
        for k in range(5):
            with at(mv(.055 * sin(k * 1.3), .10, .055 * cos(k * 1.3)), rot('Y', 40 * k)): lathe(D, [(0, .045), (.04, .04), (.065, .015)], 5)
        rod(I, (.03, .05, -.02), (-.06, .56, -.10), .009, 5)
        ball(G, -.064, .575, -.104, .021, 7, 4)
        rod(I, (.0, .05, -.05), (.05, .50, -.11), .008, 5)
        with at(mv(.052, .52, -.113)): lathe(G, [(-.03, .009), (0, .018), (.03, 0)], 6)


# ---------------------------------------------------------------- 3. keg bar
def sprig(m, h, leaves=3, z=.0):
    """Flat pressed herb: a stem with paired diamond leaves, growing towards +Y."""
    ink(m, [(0, 0), (0, h * .82)], h * .035, z)
    for k in range(leaves):
        for s in (-1, 1):
            y, l = h * (.18 + .24 * k), h * (.36 - .07 * k)
            a, b = Vector((0, y, z)), Vector((s * l * .8, y + l * .75, z))
            n = Vector((-(b - a).y, (b - a).x, 0)) * .24
            c = a.lerp(b, .5) + Vector((0, 0, .01))
            for p, q in ((a, a.lerp(b, .5) - n), (a.lerp(b, .5) - n, b), (b, a.lerp(b, .5) + n), (a.lerp(b, .5) + n, a)): face(m, [p, q, c])
    with at(mv(0, h * .88, z)): star(m, 4, h * .16, h * .06, .008)


def bunch(m, x, y, z, L, bloom=None):
    """Herb bundle hung head-down from y, L long."""
    with at(mv(x, y, z), rot('Y', rng.uniform(0, 90)), rot('Z', rng.uniform(-4, 4))):
        rod(CUT, (0, 0, 0), (0, -L * .2, 0), .0045, 3)
        lathe(m, [(-L * .46, .034), (-L * .24, .013), (-L * .10, .024)], 5)
        hoop(RED, .020, .018, .01, 6, -L * .24)
        for k in range(8):
            a = k * tau / 8 + rng.uniform(-.2, .2)
            out = (.035 if k % 2 else .062) * (L / .3) ** .5
            tip = Vector((sin(a) * out, -L * rng.uniform(.82, 1.0), cos(a) * out))
            root = Vector((sin(a) * .012, -L * .30, cos(a) * .012))
            mid = root.lerp(tip, .55) + Vector((sin(a), 0, cos(a))) * .022
            side = Vector((cos(a), 0, -sin(a))) * .021
            back = mid - Vector((sin(a), 0, cos(a))) * .014
            for p, q in ((root, mid - side), (mid - side, tip), (tip, mid + side), (mid + side, root)):
                face(m, [p, q, mid]); face(m, [q, p, back])
            if bloom and k % 2:
                with at(mv(*tip)): lathe(bloom, [(-.022, 0), (0, .014), (.03, 0)], 4)


def keg(x, y, z, r=.185, half=.235):
    with at(mv(x, y, z), rot('X', 90)):
        prof = [(half * t, r * (.80 + .20 * cos(t * 1.25) ** 1.2)) for t in (-1, -.55, 0, .55, 1)]
        rows = [ring(h, q, 16) for h, q in prof]
        for a, b in zip(rows, rows[1:]):
            for j in range(16): face(WOOD if j % 3 else DARK, [a[j - 1], a[j], b[j], b[j - 1]])
        for h, m in ((-.86, I), (-.36, G), (.36, G), (.86, I)):
            hoop(m, r * (.80 + .20 * cos(h * 1.25) ** 1.2) + .008, .034, .02, 16, half * h)
        rim = prof[-1][1]
        lathe(DARK, [(-half + .02, rim * .98), (half - .022, rim * .98)], 16)
        hoop(WOOD, rim, .024, .02, 16, half - .01)
    with at(mv(x, y, z + half - .021)):
        with at(mv(0, .045, 0), rot('Z', -35)): crescent(G, .058, .014, 9, False)
        with at(mv(.026, .066, 0)): star(G, 4, .022, .008, .008)
        # Tap: barrel, spout, crossed key.
        with at(mv(0, -.078, 0)):
            with at(rot('X', 90)): lathe(G, [(0, .032), (.012, .032), (.016, .017), (.085, .017), (.09, .024), (.115, .024), (.122, .012)], 8)
            tube(G, [(0, -.005, .10), (0, -.045, .104), (0, -.062, .112)], .013, 6)
            rod(G, (0, .01, .10), (0, .058, .10), .008, 5)
            rod(RED, (-.034, .062, .10), (.034, .062, .10), .011, 6)
    for dz in (-.15, .15):  # saddle
        with at(mv(x, 0, z + dz)):
            prism(DARK, [(-.17, y - r - .06), (.17, y - r - .06), (.17, y - r + .055), (.10, y - r + .012), (0, y - r - .006), (-.10, y - r + .012), (-.17, y - r + .055)], -.024, .024)


def bar():
    group('Bar_Counter')
    top = 1.0
    box(DARK, 0, 0, 0, 2.14, .10, .56, .015)
    box(WOOD, 0, .10, 0, 2.06, .80, .46)
    xs = (-1.045, -.36, .36, 1.045)
    for x in xs:
        box(DARK, x, 0, .235, .105, .90, .085, .014)
        box(WOOD, x, 0, .24, .13, .13, .11, .014)
        box(WOOD, x, .80, .24, .13, .075, .11, .014)
        with at(mv(x, .49, .279)): star(G, 4, .046, .015, .014)
        for y in (.30, .68): 
            with at(mv(x, y, .278)): nail(G, 0, 0, 0, .012)
    for x in (-1.045, 1.045): box(DARK, x, 0, -.235, .105, .90, .085, .014)
    for a, b in zip(xs, xs[1:]):
        c, w = (a + b) / 2, b - a - .12
        for k in range(5): box(DARK if k % 2 else WOOD, c - w / 2 + w * (k + .5) / 5, .11, .235, w / 5 - .008, .77, .03)
        with at(mv(c, 0, .25)):
            archframe(WOOD, .19, .17, .47, .76, .045, 0, .035, 5)
            archframe(G, .178, .17, .47, .745, .012, 0, .026, 5)
            prism(NIGHT if c else TWI, gothic(.18, .17, .47, .748, 5), 0, .008, back=False)
            box(WOOD, 0, .135, .02, .49, .04, .05, .008)
    with at(mv(0, .47, .26)):
        with at(rot('Z', -35)): crescent(G, .115, .026, 12, False)
        with at(mv(.045, .055, 0)): star(G, 5, .036, .015, .012)
    for s in (-1, 1):
        with at(mv(s * .70, .25, .262)): sprig(GILT if s < 0 else GILT, .36, 3)
    # Back of the bar: two open shelves of crocks between planks.
    for k in range(9): box(DARK if k % 2 else WOOD, -.90 + .225 * k, .11, -.232, .215, .77, .02)
    for y in (.36, .66): box(WOOD, 0, y, -.255, 1.96, .025, .05, .006)
    box(WOOD, 0, .90, .01, 2.22, .035, .66, .01)
    for k, (z, d) in enumerate(((-.24, .22), (-.005, .235), (.24, .235))):
        box([DARK, WOOD, WOOD][k], 0, .935, z + .01, 2.30, .065, d - .006, .014)
    rod(G, (-1.13, .955, .372), (1.13, .955, .372), .008, 4)
    # Boot rail.
    tube(G, [(-1.07, .17, .37), (1.07, .17, .37)], .02, 8)
    for x in (-1.06, -.36, .36, 1.06):
        tube(I, curve([(x, .08, .27), (x, .10, .35), (x, .15, .37)], 2), .013, 4)
        with at(mv(x, .17, .37), rot('Z', 90)): hoop(I, .028, .03, .01, 8)
    for s in (-1, 1): ball(G, s * 1.08, .17, .37, .03, 8, 5)

    group('Bar_Kegs')
    for s in (-1, 1): keg(s * .345, top + .245, -.06)

    group('Bar_Herb_Rail')
    for s in (-1, 1):
        box(WOOD, s * 1.04, top, -.19, .085, .74, .085, .012)
        box(DARK, s * 1.04, top, -.19, .13, .06, .13, .014)
        with at(mv(s * 1.04, 0, -.19)):
            lathe(G, [(1.40, .062), (1.425, .062)], 4, pi / 4)
        path = [(s * 1.02, 1.47, -.19), (s * .97, 1.60, -.19), (s * .86, 1.69, -.19), (s * .74, 1.735, -.19)]
        tube(DARK, curve(path, 2), .023, 5)
    box(DARK, 0, 1.735, -.19, 2.28, .07, .13, .014)
    box(WOOD, 0, 1.803, -.19, 2.22, .024, .16, .008)
    with at(mv(0, 1.80, -.12)):
        prism(WOOD, gothic(.15, -.06, -.02, .10, 4), -.10, .012, .008)
        with at(mv(0, .012, .013)): crescent(G, .042, .010, 8, False)
    for s in (-1, 1):
        for k in range(3):
            with at(mv(s * (.32 + .26 * k), 1.77, -.124)): star(G, 4, .022, .008, .008)
    rail = 1.665
    rod(G, (-1.0, rail, -.10), (1.0, rail, -.10), .010, 6)
    for x in (-.98, -.5, 0, .5, .98): tube(I, [(x, 1.745, -.13), (x, 1.70, -.10), (x, rail, -.10)], .007, 4)
    for x, L, m, bl in ((-.87, .42, SAGE, LAV), (-.68, .34, HERB, None), (-.44, .16, LEAF, None), (-.22, .17, SAGE, LAV),
                        (.22, .17, HERB, GILT), (.44, .16, SAGE, None), (.68, .36, LEAF, LAV), (.87, .40, HERB, RED)):
        bunch(m, x, rail, -.10, L, bl)
    # Little moon lantern in the middle of the rail.
    with at(mv(0, 1.33, -.10)):
        rod(I, (0, .27, 0), (0, .335, 0), .005, 4)
        lathe(I, [(0, .035), (.012, .055), (.025, .055)], 6)
        lathe(I, [(.17, .062), (.182, .062), (.235, .018), (.27, .012)], 6)
        for p, q in zip(ring(.02, .05, 6), ring(.175, .054, 6)): rod(G, p, q, .005, 3)
        with into('Bar_Lantern_Glow'): lathe(A, [(.025, .040), (.09, .047), (.17, .042)], 6)

    group('Bar_Service')
    for x, z, yaw, foam in ((-.90, .16, 200, True), (-.755, .24, -40, False), (-.345, .215, -25, False), (.345, .215, 20, True)):
        mug(CLAY, x, top, z, yaw, .118, .046, BLUE, LINEN if foam else SUN, foam)
    # Bowl of cider apples.
    with at(mv(.72, top, .15)):
        lathe(CUT, [(0, .05), (.012, .06), (.03, .095), (.065, .125), (.07, .122), (.045, .09)], 14)
        for x, y, z, m in ((-.05, .065, .03, RED), (.05, .065, .035, RED), (.0, .068, -.055, GILT), (.0, .118, .005, RED)):
            ball(m, x, y, z, .043, 8, 5, .92)
            rod(DARK, (x, y + .034, z), (x + .008, y + .058, z), .004, 3)
    # Tincture bottles.
    for x, z, h, m in ((.93, .02, .13, C), (.88, -.08, .17, VIOLET), (.99, -.06, .10, SUN)):
        with at(mv(x, top, z)):
            with into('Bar_Tincture_Glow'): lathe(m, [(0, .026), (.006, .034), (h * .5, .034), (h * .68, .012)], 8)
            lathe(STEEL, [(h * .67, .013), (h * .88, .012), (h * .9, .017), (h * .94, .017)], 7)
            lathe(CUT, [(h * .94, .010), (h * 1.08, .011)], 6)


# ---------------------------------------------------------------- 4. bunk cot
def wizard_hat(x, y, z, s=1., yaw=0):
    with at(mv(x, y, z), rot('Y', yaw)):
        lathe(NIGHT, [(0, .165 * s), (.006, .17 * s), (.014 * s + .004, .095 * s)], 16)
        P = [(0, .008, 0), (.004, .08 * s, 0), (.018 * s, .16 * s, 0), (.055 * s, .225 * s, .01), (.115 * s, .245 * s, .02)]
        tube(NIGHT, curve(P, 2), lambda t: s * (.098 * (1 - t) ** .8 + .006), 12)
        hoop(G, .100 * s, .026 * s, .012, 14, .030 * s)
        ball(G, .118 * s, .243 * s, .02, .017 * s, 6, 4)
        with at(mv(-.0, .10 * s, .078 * s), rot('X', -14)): star(G, 5, .026 * s, .011 * s, .008)


def cot():
    group('Cot_Frame')
    head, foot = -1.0, .515
    with at(mv(head, 0, 0), rot('Y', 90)):
        out = gothic(.475, .16, .62, .925, 6)
        prism(DARK, out, -.03, .025)
        archframe(WOOD, .43, .16, .60, .875, .055, .02, .05, 6, 1.0)
        archframe(G, .418, .30, .60, .86, .010, .02, .042, 6, 1.0)
        for k in range(5): box(WOOD if k % 2 else DARK, -.32 + .16 * k, .30, .028, .152, .32, .014)
        with at(mv(0, .705, .026)):
            with at(mv(-.01, 0, 0), rot('Z', -35)): crescent(G, .095, .024, 11, False)
            with at(mv(.035, .045, 0)): star(G, 5, .030, .012, .012)
        for s in (-1, 1):
            with at(mv(s * .19, .665, .026)): star(G, 4, .038, .013, .012)
            with at(mv(s * .30, .62, .026)): star(G, 4, .024, .009, .010)
        with at(mv(0, .925, .01)):
            lathe(G, [(-.01, .032), (.01, .032), (.02, .014), (.035, .014)], 7)
            with into('Cot_Star_Glow'): lathe(C, [(.032, 0), (.052, .019), (.075, 0)], 6)
        # the back of the headboard gets its own moon
        with at(rot('Y', 180), mv(0, .62, .03)): crescent(G, .12, .02, 10, False)
    with at(mv(foot, 0, 0), rot('Y', 90)):
        out = gothic(.475, .16, .40, .545, 5)
        prism(DARK, out, -.025, .025)
        archframe(WOOD, .43, .16, .385, .50, .05, .02, .045, 5, 1.0)
        for s in (-1, 1):
            with at(mv(s * .22, .33, .026)): star(G, 4, .045, .015, .014)
        with at(mv(0, .33, .026)): crescent(G, .07, .018, 9, False)
    for x, h in ((head, .74), (foot, .53)):
        for s in (-1, 1):
            with at(mv(x, 0, s * .497)):
                box(WOOD, 0, .06, 0, .084, h - .06, .084, .012)
                lathe(DARK, [(0, .038), (.03, .05), (.065, .04)], 8)
                hoop(G, .062, .018, .02, 4, h - .05) if False else box(G, 0, h - .07, 0, .092, .016, .092)
                lathe(G, [(h, .035), (h + .012, .038), (h + .022, .02)], 8)
                ball(WOOD if x == foot else G, 0, h + .05, 0, .036, 8, 5)
    for s in (-1, 1):
        box(WOOD, (head + foot) / 2, .19, s * .488, foot - head - .06, .15, .05, .01)
        with at(mv(0, 0, 0), rot('Y', 0 if s > 0 else 180)):
            for k in range(7):
                x = ((head + foot) / 2 + (k - 3) * .2) * s
                with at(mv(x, .235, .514)): star(G, 4, .022, .009, .008)
    group('Cot_Bedding')
    box(LINEN, (head + foot) / 2, .29, 0, foot - head - .07, .19, .90, .035)
    # Blanket cross-section, from one hanging hem over the mattress to the other.
    sec = curve([(-.530, .27), (-.532, .36), (-.518, .455), (-.44, .512), (-.22, .535), (0, .542), (.22, .535), (.44, .512), (.518, .455), (.532, .36), (.530, .27)], 6)
    acc = [0]
    sec = [Vector((p[0], p[1])) for p in ([Vector((a, b, 0)) for a, b in []] or sec)]
    for a, b in zip(sec, sec[1:]): acc.append(acc[-1] + (b - a).length)
    def over(t, lift=0.):
        s = t * acc[-1]
        i = min(max(k for k in range(len(acc)) if acc[k] <= s + 1e-9), len(sec) - 2)
        f = (s - acc[i]) / (acc[i + 1] - acc[i])
        d = (sec[i + 1] - sec[i]).normalized()
        p = sec[i].lerp(sec[i + 1], f) + Vector((-d.y, d.x)) * lift
        return p, d
    x0, x1, nu, nv = -.50, .475, 22, 16
    def quilt(i, j):
        p, _ = over(i / nu, .026 if i % 2 and j % 2 else .0)
        return (x0 + (x1 - x0) * j / nv, p.y, p.x)
    for j in range(nv):
        for i in range(nu):
            m = [NIGHT, BLUE][(i // 2 + j // 2) % 2]
            face(m, [quilt(i, j), quilt(i, j + 1), quilt(i + 1, j + 1), quilt(i + 1, j)][::-1])
    for a in range(nu // 2):
        for b in range(nv // 2):
            p, d = over((2 * a + 1) / nu, .0275)
            frame = Matrix(((0, 1, 0, x0 + (x1 - x0) * (2 * b + 1) / nv), (-d.y, 0, d.x, p.y), (-d.x, 0, -d.y, p.x), (0, 0, 0, 1)))
            n = Vector((-d.y, d.x))  # outward in (z, y)
            u, v, w = Vector((0, d.y, d.x)), Vector((1, 0, 0)), Vector((0, n.y, n.x))
            if u.cross(v).dot(w) < 0: u = -u
            frame = Matrix(((u.x, v.x, w.x, frame[0][3]), (u.y, v.y, w.y, p.y), (u.z, v.z, w.z, p.x), (0, 0, 0, 1)))
            with at(frame):
                if (a + b) % 2 == 0:
                    with at(rot('Z', 55)): lune(GILT, .035, .0, 6)
                elif (a * 3 + b) % 4 == 1: star(SAGE if False else GILT, 4, .020, .007, .003)
    # Turned-down lining and the bound hems.
    n = 14
    for xa, xb, m, l in ((-.605, -.485, TWI, .030), (-.612, -.598, GILT, .034), (-.492, -.478, GILT, .034)):
        rows = [[(x, over(i / n, h)[0].y, over(i / n, h)[0].x) for i in range(n + 1)] for x, h in ((xa, .0), (xa, l), (xb, l), (xb, .0))]
        for a, b in zip(rows, rows[1:]): strip(m, a, b, False)
    for e in (0, 1):
        p, _ = over(e)
        rod(GILT, (x0, p.y, p.x), (x1, p.y, p.x), .009, 5)
    # Bolster and a small square pillow.
    with at(mv(-.835, .555, 0), rot('X', 90)):
        lathe(TWI, [(-.42, .02), (-.415, .07), (-.385, .098), (-.30, .105), (.30, .105), (.385, .098), (.415, .07), (.42, .02)], 14)
        for s in (-1, 1):
            hoop(GILT, .108, .016, .012, 14, s * .33)
            ball(G, 0, s * .42, 0, .022, 7, 4)
    cushion(-.715, .60, .08, .155, .062, LINEN, LINEN, (rot('Y', 8), rot('Z', 38)), 6, GILT, ())

    group('Cot_Footlocker')
    with at(mv(.815, 0, 0), rot('Y', 90)):
        w, d, h = .84, .36, .27
        box(D, 0, .03, 0, w - .03, h - .03, d - .03)
        for k in range(3):
            for s in (-1, 1): box(WOOD if k % 2 else DARK, 0, .035 + .08 * k, s * (d / 2 - .012), w, .074, .024, .006)
        for s in (-1, 1): box(WOOD, s * (w / 2 - .012), .035, 0, .024, .234, d - .03)
        def lid(m, x, w, grow, y0=h):
            arc = [(-(d / 2 + grow) * cos(pi * j / 8), y0 + (.15 + grow) * sin(pi * j / 8)) for j in range(9)]
            for (za, ya), (zb, yb) in zip(arc, arc[1:]):
                face(m if m != WOOD else rng.choice([WOOD, DARK]), [(x - w / 2, ya, za), (x - w / 2, yb, zb), (x + w / 2, yb, zb), (x + w / 2, ya, za)][::-1])
            for s in (-1, 1):
                q = [(x + s * w / 2, y, z) for z, y in arc]
                face(m, q[::-1] if s > 0 else q)
        lid(WOOD, 0, w, 0)
        for x in (-.36, -.13, .13, .36):
            lid(G, x, .042, .009)
            for s in (-1, 1):
                box(G, x, .03, s * (d / 2 + .002), .042, h - .03, .012)
                for y in (.075, .215): 
                    if s > 0: 
                        with at(mv(x, y, d / 2 + .008)): nail(I, 0, 0, 0, .010)
        for s in (-1, 1):
            box(G, 0, h - .018, s * (d / 2 + .002), w + .008, .024, .012)
            for t in (-1, 1): box(G, s * (w / 2 - .02), 0, t * (d / 2 - .02), .06, .055, .06, .010)
            with at(mv(s * (w / 2 + .002), .17, 0), rot('Y', 90 * s)):
                tube(I, curve([(-.06, .02, .0), (-.05, -.02, .02), (.05, -.02, .02), (.06, .02, 0)], 2), .008, 5)
        with at(mv(0, .245, d / 2 + .006)):
            prism(G, [(-.045, -.05), (0, -.075), (.045, -.05), (.045, .04), (-.045, .04)], 0, .016, .006, False)
            with into('Cot_Lock_Glow'): 
                with at(mv(0, -.012, .017)): rune(C, 3, .034, .05, .005, .001)
    wizard_hat(.80, .425, -.13, .92, 60)


# ---------------------------------------------------------------- 5. rug and cushions
def cushion(x, y, z, half, thick, m, m2, turn=(), n=10, trim=GILT, tufts=((0, 0),), button=G, tassels=False):
    """Soft square cushion with pulled corners, dimpled at each tuft."""
    def pt(i, j, s):
        a, b = 2 * i / n - 1, 2 * j / n - 1
        a, b = sin(a * pi / 2) * .35 + a * .65, sin(b * pi / 2) * .35 + b * .65
        u, v = a * (1 - .09 * (1 - b * b)), b * (1 - .09 * (1 - a * a))
        h = ((1 - a ** 4) * (1 - b ** 4)) ** .55
        for p, q in tufts: h -= .60 * np.exp(-((a - p) ** 2 + (b - q) ** 2) / .045) * h
        return (u * half, s * h * thick, v * half)
    with at(mv(x, y, z), *turn):
        for s, mat in ((1, m), (-1, m2)):
            for i in range(n):
                for j in range(n):
                    q = [pt(i, j, s), pt(i, j + 1, s), pt(i + 1, j + 1, s), pt(i + 1, j, s)]
                    face(mat, q if s > 0 else q[::-1])
        for p, q in tufts:
            h = .42 * thick
            for s in (1, -1):
                with at(mv(p * half * .97, s * h, q * half * .97), rot('X', 0 if s > 0 else 180)): lathe(button, [(-.012, .022), (.004, .020), (.012, .008)], 7)
        k = [(pt(i, 0, 1)) for i in range(n)] + [pt(n, j, 1) for j in range(n)] + [pt(n - i, n, 1) for i in range(n)] + [pt(0, n - j, 1) for j in range(n)]
        tube(trim, k, .0085, 4, True)
        if tassels:
            for sx in (-1, 1):
                for sz in (-1, 1):
                    with at(mv(sx * half, 0, sz * half), rot('Y', degrees(atan2(sx, sz))), rot('X', 90)):
                        lathe(trim, [(-.005, .008), (.012, .018), (.026, .012), (.034, .013), (.085, .024)], 6)


def pouf(x, z, R, H, m, m2, trim=GILT, n=12, y=0.):
    """Round tufted floor cushion: n swollen segments drawn in to a button."""
    with at(mv(x, y, z)):
        N = 2 * n
        prof = [(0, .80), (.10, .95), (.35, 1.03), (.62, 1.02), (.84, .90), (.97, .64), (.93, .30), (.80, .06)]
        rows = []
        for h, q in prof:
            row = []
            for j in range(N):
                g = 1 if j % 2 else 0
                a = j * tau / N
                rr = R * q * (1 if g else .925)
                row.append((rr * sin(a), H * h * (1 if g or h < .5 else .93), rr * cos(a)))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for j in range(N):
                face(m if (j - 1) // 2 % 2 else m2, [a[j - 1], a[j], b[j], b[j - 1]]) if False else face(m if ((j + 0) // 2) % 2 else m2, [a[j - 1], a[j], b[j], b[j - 1]])
        lathe(G, [(H * .74, .036), (H * .84, .040), (H * .92, .030), (H * .95, .008)], 10)
        tube(trim, [(R * 1.0 * sin(j * tau / N), H * .10, R * 1.0 * cos(j * tau / N)) for j in range(N)], .012, 4, True)


def rug():
    group('Rug_Braid')
    R, rings, y0, y1 = 1.2, 12, .016, .040
    def shade(px, pz, k):
        if k == rings - 1: return DUSK
        if k == rings - 2: return GILT
        lit = px * px + (pz - .02) ** 2 < .80 ** 2 and px * px + (pz + .34) ** 2 > .70 ** 2
        if lit: return GILT
        return TWI if k % 3 == 0 else LAV if k == rings - 4 else [DUSK, TWI][(k // 2) % 2]
    for k in range(rings):
        r0, r1 = R * k / rings, R * (k + 1) / rings
        N = max(6, round(tau * (r0 + r1) / 2 / .118))
        s = (.62 if k % 2 else -.62)
        P = lambda j, r, o: (r * sin((j + o) * tau / N), y0 if r < R else .006, r * cos((j + o) * tau / N))
        for j in range(N):
            a, b = P(j, r0, -s / 2), P(j + 1, r0, -s / 2)
            c, d = P(j + 1, r1, s / 2), P(j, r1, s / 2)
            rm, am = (r0 + r1) / 2, (j + .5) * tau / N
            top = (rm * sin(am), y1, rm * cos(am))
            m = shade(top[0], top[2], k)
            for p, q in ((a, d), (d, c), (c, b), (b, a)): face(m, [q, p, top]) if r0 or p != q else None
    tube(DUSK, [(1.188 * sin(j * tau / 40), .012, 1.188 * cos(j * tau / 40)) for j in range(40)], .012, 4, True)

    group('Rug_Cushion_Wine')
    pouf(-.56, -.38, .335, .27, RED, RED, y=.026)
    group('Rug_Cushion_Twilight')
    pouf(.50, -.50, .32, .23, TWI, DUSK, y=.026)
    group('Rug_Cushion_Jade')
    five = ((0, 0), (-.5, -.5), (.5, -.5), (-.5, .5), (.5, .5))
    cushion(.40, .235, -.02, .235, .085, LEAF, LEAF, (rot('Y', -20), rot('X', 57)), 10, GILT, five, tassels=True)


# ---------------------------------------------------------------- 6. moon clock
def clock():
    group('Clock_Case')
    box(DARK, 0, 0, 0, .84, .075, .48, .015)
    box(WOOD, 0, .075, 0, .78, .035, .44, .012)
    box(WOOD, 0, .11, 0, .70, .25, .38)
    box(G, 0, .355, 0, .725, .014, .405)
    box(DARK, 0, .368, 0, .76, .04, .43, .014)
    box(WOOD, 0, .408, 0, .66, .035, .37, .012)
    with at(mv(0, .235, .19)):
        for s in (-1, 1): box(DARK, s * .30, -.115, .008, .055, .23, .03, .008)
        prism(DARK, [(-.235, 0), (0, -.10), (.235, 0), (0, .10)], 0, .016, .010, False)
        with at(mv(0, -.004, .016)): crescent(G, .058, .016, 9, False)
        for s in (-1, 1):
            with at(mv(s * .135, 0, .016)): star(G, 4, .030, .010, .010)
            for t in (-1, 1):
                with at(mv(s * .205, t * .078, .0)): star(G, 4, .022, .008, .010)
    for s in (-1, 1):
        for z in (-.18, .18): ball(G, s * .36, .03, z, .034, 7, 4) if False else None
    # Trunk with the pendulum window.
    y0, y1, W = .443, 1.46, .27
    w, spring, peak = .165, 1.16, 1.36
    zf, zb = .15, -.16
    holed(WOOD, W, y0 + .06, y1, w, spring, peak, zf)
    recess(DARK, w, y0 + .06, spring, peak, -.10, zf, back=NIGHT)
    box(WOOD, 0, y0, (zf + zb) / 2, 2 * W, .06, zf - zb)
    for s in (-1, 1):
        with at(mv(s * W, 0, (zf + zb) / 2), rot('Y', 90 * s)):
            d = (zf - zb) / 2
            face(WOOD, [(-d, y0, 0), (d, y0, 0), (d, y1, 0), (-d, y1, 0)])
            archframe(DARK, .085, y0 + .10, 1.18, 1.34, .022, 0, .016, 4)
            with at(mv(0, .92, .001)): star(G, 4, .055, .016, .014)
    with at(mv(0, 0, zb), rot('Y', 180)):
        for k in range(4): box(WOOD if k % 2 else DARK, -W + 2 * W * (k + .5) / 4, y0, -.006, 2 * W / 4 - .006, y1 - y0, .016)
    archframe(DARK, w + .012, y0 + .06, spring, peak + .015, .034, zf - .01, zf + .034, 6)
    archframe(G, w, y0 + .06, spring, peak, .013, zf - .01, zf + .042, 6)
    box(DARK, 0, y0 + .035, zf + .008, .42, .035, .05, .008)
    for s in (-1, 1):  # corner colonnettes
        lathe(DARK, [(y0, .042), (y0 + .03, .042), (y0 + .05, .026), (.93, .024), (.94, .034), (.96, .034), (.97, .024), (y1 - .05, .026), (y1 - .02, .042), (y1, .042)], 8, 0, s * .262, .148)
        for y in (y0 + .04, .945, y1 - .045): 
            with at(mv(s * .262, y, .148)): hoop(G, .040, .014, .014, 8)
    for x, y, r in ((-.10, 1.18, .016), (.09, 1.24, .012), (-.03, 1.27, .010), (.115, .98, .012), (-.12, .86, .012), (.06, .78, .010), (-.08, .64, .014), (.10, .62, .010)):
        with at(mv(x, y, -.098)): star(GILT, 4, r * 1.4, r * .5, .004)
    for s, y in ((-1, .82), (1, .68)):  # drive weights
        rod(G, (s * .105, y + .15, -.055), (s * .105, 1.33, -.055), .0035, 3)
        lathe(G, [(y, .012), (y + .012, .026), (y + .13, .026), (y + .142, .010), (y + .155, .006)], 8, 0, s * .105, -.055)
    # Hood.
    box(WOOD, 0, y1, -.005, .64, .035, .38, .012)
    box(DARK, 0, y1 + .035, -.005, .74, .045, .44, .016)
    hy, ht, hw = y1 + .08, 2.09, .315
    box(WOOD, 0, hy, -.01, 2 * hw, ht - hy, .33)
    for s in (-1, 1):
        lathe(DARK, [(hy, .036), (hy + .025, .036), (hy + .04, .023), (ht - .04, .023), (ht - .025, .036), (ht, .036)], 8, 0, s * .325, .172)
        for y in (hy + .032, ht - .032):
            with at(mv(s * .325, y, .172)): hoop(G, .034, .012, .012, 8)
        with at(mv(s * hw, 0, -.01), rot('Y', 90 * s)):
            archframe(DARK, .075, hy + .07, hy + .30, hy + .44, .02, 0, .02, 4)
            with into('Clock_Dial_Glow'): prism(VIOLET, gothic(.075, hy + .07, hy + .30, hy + .44, 4), 0, .006, back=False)
            box(G, 0, hy + .07, .008, .010, .36, .008)
            box(G, 0, hy + .27, .008, .15, .010, .008)
    with at(mv(0, 0, -.175), rot('Y', 180)): 
        with at(mv(0, 1.82, 0)): crescent(G, .13, .022, 11, False)
    box(G, 0, ht, -.005, .72, .014, .42)
    box(DARK, 0, ht + .012, -.005, .76, .038, .45, .014)
    # Pointed gable with pinnacles and a crescent finial.
    gy = ht + .05
    with at(mv(0, gy, 0)):
        prism(WOOD, gothic(.27, 0, .0001, .215, 6), -.14, .14)
        archframe(DARK, .245, 0, .0001, .195, .036, -.15, .17, 6, 1.0)
        with at(mv(0, .075, .14)): star(G, 6, .055, .024, .020)
        for s in (-1, 1):
            with at(mv(s * .135, .035, .14)): star(G, 4, .022, .008, .008)
            for z in (.165, -.165):
                lathe(DARK, [(0, .040), (.045, .040), (.05, .026), (.075, .026)], 4, pi / 4, s * .325, z)
                lathe(G, [(.075, .030), (.085, .030), (.155, 0)], 4, pi / 4, s * .325, z)
        lathe(G, [(.205, .030), (.222, .030), (.232, .013), (.245, .013)], 8)
        with at(mv(0, .285, 0)): crescent(G, .043, .014, 10)

    group('Clock_Dial')
    c = (0, 1.815, .155)
    with at(mv(*c)):
        with at(rot('X', 90)):
            hoop(G, .272, .075, .030, 32, .030)
            hoop(WOOD, .290, .045, .024, 32, .020)
        disc(NIGHT, .245, 0, .024, 32)
        for h in range(12):
            with at(rot('Z', -30 * h), mv(0, .222, .024)):
                star(G, 4, .024 if h % 3 == 0 else .014, .008 if h % 3 == 0 else .005, .010)
        for h in range(4):
            with at(rot('Z', 45 + 90 * h), mv(0, .345, -.0)): star(G, 4, .030, .010, .012)
        annulus(G, .190, .197, .0275, 28)
        # Eight phases, new moon at the top, waxing clockwise.
        for k in range(8):
            with at(rot('Z', -45 * k), mv(0, .155, .0265), rot('Z', 45 * k)):
                annulus(G, .0255, .030, .0015, 12)
                f = 1 - abs(k - 4) / 4  # lit fraction
                side = 1 if k <= 4 else -1
                if k:
                    t = [pi * (j / 8 - .5) for j in range(9)]
                    a = [(side * .0245 * cos(v), .0245 * sin(v), .001) for v in t]
                    b = [(side * .0245 * (1 - 2 * f) * cos(v), .0245 * sin(v), .001) for v in t]
                    with into('Clock_Dial_Glow'): strip(C, *((a, b) if side > 0 else (b, a)), False)
        annulus(G, .108, .116, .0275, 28)
        with into('Clock_Dial_Glow'):
            annulus(C, .200, .206, .0275, 32)
            annulus(C, .100, .105, .0275, 28)
            with at(mv(0, -.004, .026), rot('Z', -40)): crescent(A, .086, .012, 12, False)
            with at(mv(.032, .036, .026)): star(C, 4, .030, .010, .008)
    group('Clock_Hand_Hour', (0, 1.815, .205))
    with at(mv(0, 1.815, .205), rot('Z', 58)):
        prism(G, [(-.006, -.03), (.006, -.03), (.005, .105), (-.005, .105)], -.003, .003)
        with at(mv(0, .124, 0), rot('Z', 180)): crescent(G, .024, .006, 7)
    group('Clock_Hand_Minute', (0, 1.815, .214))
    with at(mv(0, 1.815, .214), rot('Z', -52)):
        prism(G, [(-.0055, -.045), (.0055, -.045), (.0035, .175), (-.0035, .175)], -.003, .003)
        with at(mv(0, .185, 0)): star(G, 4, .026, .009, .006, True)
        disc(G, .015, -.004, .010, 10)

    group('Clock_Pendulum', (0, 1.33, .03))
    with at(mv(0, 1.33, .03), rot('Z', 5)):
        rod(G, (0, 0, 0), (0, -.55, 0), .007, 6)
        with at(mv(0, -.60, 0)):
            disc(BLUE, .066, -.010, .012, 20)
            with at(rot('X', 90)): hoop(G, .078, .034, .016, 20)
            with into('Clock_Pendulum_Moon'): pass
            with at(mv(0, -.002, .013), rot('Z', -35)): crescent(A, .046, .010, 10, False)
            with at(mv(.016, .018, .013)): star(C, 4, .016, .006, .006)
        with at(mv(0, -.46, 0)): lathe(G, [(-.025, 0), (0, .020), (.025, 0)], 6)


ASSETS = [('tavern_round_table_v4', table), ('tavern_stone_hearth_v4', hearth), ('tavern_keg_bar_v4', bar),
          ('tavern_bunk_cot_v4', cot), ('tavern_rug_cushion_set_v4', rug), ('tavern_moon_clock_v4', clock)]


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
def pick_device(sc):
    """OPTIX when there is a card for it, otherwise the CPU."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            sc.cycles.device, sc.cycles.denoiser = 'GPU', 'OPTIX'
            return
    except TypeError:
        pass
    sc.cycles.device, sc.cycles.denoiser = 'CPU', 'OPENIMAGEDENOISE'


def studio(back=-3.4):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    pick_device(sc)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.34, .29, .60, 1)
    bg.inputs[1].default_value = .6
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
    prof = [(12, 0), (back, 0)] + [(back - 2 * sin(a), 2 - 2 * cos(a)) for a in (radians(9 * j) for j in range(1, 11))] + [(back - 2, 14)]
    vs = [bc((x, y, z)) for z, y in prof for x in (-24, 24)]
    me = bpy.data.meshes.new('Cyc')
    me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.shade_smooth()
    m = bpy.data.materials.new('Cyc')
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (.075, .050, .125, 1)
    p.inputs['Roughness'].default_value = .6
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


WARM, COOL, LILAC = (1, .66, .36), (.36, .55, 1), (.72, .62, 1)
# Tall pieces behind, low ones in front, spaced so nothing hides anything.
LINEUP = [('tavern_moon_clock_v4', -3.05, -1.5, 12), ('tavern_stone_hearth_v4', -.55, -1.5, 0), ('tavern_keg_bar_v4', 2.35, -1.45, -8),
          ('tavern_round_table_v4', -2.75, 1.75, 0), ('tavern_rug_cushion_set_v4', -.1, 1.85, 0), ('tavern_bunk_cot_v4', 2.85, 1.75, -28)]


def sheet():
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc = studio()
    for item in LINEUP: place(*item)
    lamp((-6, 7, 7), (-.5, .6, 0), 950, WARM, 3)
    lamp((6, 5, 8), (1, .8, 0), 360, LILAC, 4)
    lamp((-6, 5, -3), (-1.5, 1, 0), 420, COOL, 2)
    lamp((7, 5, -3), (1.5, 1, 0), 560, COOL, 2)
    shoot(sc, SHEET, (0, 7.1, 14.2), (0, .80, -.1), 63, 1600, 900, .45)


def qa(folder, only=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    # framing height, look-at height, camera lift
    size = dict(zip([a[0] for a in ASSETS], [(1.75, .5, 1.5), (2.9, 1.3, 1.0), (2.7, .95, 1.0), (2.2, .4, 1.8), (2.3, .15, 2.4), (2.6, 1.2, .5)]))
    for name, (h, look, lift) in size.items():
        if only and only not in name: continue
        for tag, yaw in (('front', 22), ('back', 205)):
            sc = studio()
            place(name, 0, 0, yaw)
            lamp((-4, 5, 5), (0, look, 0), 420, WARM, 2)
            lamp((4, 3, 5), (0, look, 0), 150, LILAC, 3)
            lamp((3, 4, -3), (0, look, 0), 300, COOL, 1.5)
            shoot(sc, folder / f'{name}_{tag}.png', (0, look + lift, h * 2.55), (0, look, 0), 78, 900, 900, .35)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if not args or 'build' in args: build()
    if not args or 'sheet' in args: sheet()
    only = next((a[5:] for a in args if a.startswith('only=')), None)
    for a in args:
        if a.startswith('qa='): qa(a[3:], only)
