"""V4 asset pack, sheet 18: staves, wands, buckler and pocket grimoire.

  blender --background --factory-startup --python build_weapons_foci_pack.py -- [build] [sheet] [qa=DIR] [only=NAME]

`build` exports the GLBs, `sheet` renders the lineup from the exported files (both by
default). `qa=DIR` writes a front and a back close-up per asset to DIR.

Everything is modelled in Godot metres: X right, Y up, +Z is the front. bc() is the only
place the axes change. Presentation stands are their own mesh nodes (`*_Stand`), and every
staff foot touches y = 0 without one, so the game can hide the stand and hold the staff.
"""
import bpy, bmesh, random, sys
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, sqrt, radians, atan2
from pathlib import Path
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/weapons_foci'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_18_weapons_foci.png'
BUDGET = (700, 4200)

# name: texture, colour (or albedo gain when textured), metal, rough, emission, metres per tile, two-sided
PALETTE = {
    # v3 names and values
    'Wrought':    (None, '281839', .70, .39, 0, 1, 0),
    'Orichalcum': ('*hammer', 'ffb335', .72, .31, .16, .17, 0),
    'Brass':      (None, 'c07a2c', .72, .38, .08, 1, 0),
    'Onyx':       (None, '19132c', .15, .50, 0, 1, 0),
    'Runelight':  (None, '43e6ff', .12, .25, 2.3, 1, 0),
    'Iolite':     (None, 'a04cff', .20, .22, 1.25, 1, 0),
    'Wine':       (None, 'ac1637', 0, .80, .06, 1, 1),
    'Walnut':     ('plank_wood', (1.75, 1.42, 1.12), 0, .60, 0, 1, 0),
    # this pack
    'LivingRoot': ('bark_wood', (1.35, 1.38, 1.05), 0, .82, 0, .42, 0),
    'BriarWood':  ('bark_wood', (.85, .62, .95), 0, .70, 0, .20, 0),
    'MossStone':  ('mossy_cobble', (1.1, 1.2, 1.1), 0, .88, 0, .55, 0),
    'Midnight':   ('amethyst_stone', (.42, .50, 1.15), .10, .42, 0, .45, 0),
    'Obsidian':   ('obsidian_tech', (1.9, 1.9, 1.9), .15, .30, 0, .34, 0),
    'Creeper':    (None, '4c8a34', 0, .95, .03, 1, 0),
    'Vine':       (None, '1f7a45', 0, .60, .05, 1, 0),
    'LeafBright': (None, '35c46a', 0, .45, .12, 1, 1),
    'LeafDeep':   (None, '12804f', 0, .45, .08, 1, 1),
    'Starbloom':  ('*petal', None, 0, .40, 1.45, 1, 1),
    'Pollen':     (None, 'ffe58a', 0, .35, 2.6, 1, 0),
    'AstralPale': (None, 'd39bff', .15, .16, 1.35, 1, 0),
    'AstralDeep': (None, '6a22d8', .20, .20, .85, 1, 0),
    'Enamel':     (None, '1d2a86', .25, .28, .06, 1, 0),
    'DataGlass':  (None, '1fa6dc', .10, .16, .70, 1, 0),
    'DataDeep':   (None, '125a9c', .10, .16, .45, 1, 0),
    'Ivory':      (None, 'f3e2c4', 0, .38, .05, 1, 0),
    'PurpleHide': ('*leather', '6a2aa0', 0, .58, .03, .16, 0),
    'HideLight':  ('*leather', '9145c9', 0, .52, .04, .16, 0),
    'Pages':      ('*pages', None, 0, .88, 0, 1, 0),
    'Amber':      (None, 'ff9a1c', .05, .16, 1.9, 1, 0),
    'AmberPale':  (None, 'ffc65a', .05, .16, 2.1, 1, 0),
    'AmberDeep':  (None, 'd65a08', .05, .16, 1.2, 1, 0),
}
(IRON, GOLD, BRASS, ONYX, RUNE, IOL, WINE, WOOD, ROOT, BRIAR, COB, MID, OBS, MOSS, VINE, LEAF, LEAF2, PETAL, POLLEN,
 APALE, ADEEP, NAVY, DATA, DEEP, IVORY, HIDE, HIDE2, PAGES, AMB, AMB1, AMB2) = PALETTE
ASTRAL, CYAN, AMBER = [IOL, APALE, ADEEP], [RUNE, DATA, DEEP], [AMB, AMB1, AMB2]
# Clean strips inside single boards of p_plank_wood (u0, v0, width, height): no moss, no seams.
BOARD = [(.518, .17, .125, .80), (.195, .40, .118, .58)]

rng = random.Random(1818)
materials, groups = {}, {}
M = Matrix.Identity(4)


# ---------------------------------------------------------------- materials
def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


def image(name, rgb, data=False):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    if data: img.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), 'f')
    px[:, :, :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def normals(height, k):
    n = np.stack([*(k * (np.roll(height, 1, a) - np.roll(height, -1, a)) for a in (1, 0)), np.ones_like(height)], axis=2)
    return .5 + .5 * n / np.linalg.norm(n, axis=2)[:, :, None]


def cells(size, count, seed):
    """Distance to the nearest and second nearest of some tiling random points."""
    r = np.random.default_rng(seed)
    side = int(sqrt(count))
    gx, gy = np.meshgrid(np.arange(side), np.arange(side))
    pts = np.stack([gx, gy], 2).reshape(-1, 2) + r.uniform(.1, .9, (side * side, 2))
    pts *= size / side
    y, x = np.mgrid[:size, :size]
    d = [np.hypot(*(((a - b + size / 2) % size) - size / 2 for a, b in ((x, p[0]), (y, p[1])))) for p in pts]
    d = np.sort(np.stack(d), axis=0)[:2] * side / size
    return d[0], d[1]


def picture(kind, tint):
    """(albedo or None, normal or None) for a palette entry."""
    if kind == '*hammer':       # overlapping peen marks
        a, _ = cells(128, 49, 3)
        return None, image('hammer_relief', normals(a ** 2, 1.7), True)
    if kind == '*leather':      # pebbled grain
        a, b = cells(128, 256, 5)
        return None, image('leather_relief', normals(np.minimum(b - a, .35), 1.2), True)
    if kind == '*petal':        # throat at the bottom of the picture, tip at the top
        v = np.linspace(0, 1, 64)[:, None, None]
        u = np.abs(np.linspace(-1, 1, 32))[None, :, None]
        stops = [np.array(srgb_(c)) for c in ('f6ffd0', '8dffc4', '2fdcb4', '6a7cf0')]
        t = v * 3
        i = np.clip(t.astype(int), 0, 2)
        ramp = np.array(stops)
        rgb = ramp[i[:, 0, 0]][:, None, :] * (1 - (t - i)) + ramp[i[:, 0, 0] + 1][:, None, :] * (t - i)
        return image('starbloom', rgb * (1 - .38 * u ** 3) * (1 + .15 * (u < .12))), None
    if kind == '*pages':
        r = np.random.default_rng(9)
        lines = r.uniform(.72, 1, 64)[:, None, None] * np.ones((64, 16, 1))
        return image('pages', lines * np.array([.93, .82, .62])), None
    src = bpy.data.images.load(str(TEX / f'p_{kind}.png'), check_existing=True).copy()
    src.scale(256, 256)
    px = np.array(src.pixels[:], dtype='f').reshape(256, 256, 4)[:, :, :3]
    return image(kind + '_tint', px * np.array(tint)), image(kind + '_relief', normals(px.mean(2) ** .55, 1.5), True)


def srgb_(h):
    return [v / 255 for v in bytes.fromhex(h)]


def paint():
    materials.clear()
    for name, (tex, tint, metal, rough, emit, _, two) in PALETTE.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = not two
        nodes, link = m.node_tree.nodes, m.node_tree.links.new
        p = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
        rgb = srgb(tint) if isinstance(tint, str) else [1, 1, 1, 1]
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                     ('Emission Color', rgb), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if tex:
            albedo, relief = picture(tex, tint)
            if albedo:
                a = nodes.new('ShaderNodeTexImage')
                a.image = albedo
                link(a.outputs[0], p.inputs['Base Color'])
                if emit: link(a.outputs[0], p.inputs['Emission Color'])
            if relief:
                t = nodes.new('ShaderNodeTexImage')
                t.image = relief
                nm = nodes.new('ShaderNodeNormalMap')
                link(t.outputs[0], nm.inputs['Color'])
                link(nm.outputs[0], p.inputs['Normal'])
        materials[name] = m


# ---------------------------------------------------------------- transforms and groups
def bc(p):
    return Vector((p[0], -p[2], p[1]))


def mv(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def rot(axis, deg):
    return Matrix.Rotation(radians(deg), 4, axis)


def aim(p, up, front=(0, 0, 1)):
    """A frame at p whose +Y runs along `up` and whose +Z leans towards `front`."""
    y = Vector(up).normalized()
    z = Vector(front)
    z = z - y * z.dot(y)
    z = z.normalized() if z.length > 1e-4 else y.orthogonal().normalized()
    x = y.cross(z)
    return Matrix.Translation(p) @ Matrix((x, y, z)).transposed().to_4x4()


@contextmanager
def at(*steps):
    global M
    before = M
    for s in steps: M = M @ s
    yield
    M = before


def group(name, pivot=(0, 0, 0)):
    """Start a mesh node. Floating pieces get their own pivot so the game can spin them."""
    global batch
    batch = groups.setdefault(name, (Vector(pivot), []))[1]


# ---------------------------------------------------------------- surfaces
def newell(pts):
    n = Vector((0, 0, 0))
    for a, b in zip(pts, pts[1:] + pts[:1]): n += a.cross(b)
    return n


def face(m, pts, uv=None):
    pts = [Vector(p) for p in pts]
    n = newell([p - pts[0] for p in pts])
    if n.length < 1e-9: return
    if uv is None:
        ax = max(range(3), key=lambda j: abs(n[j]))
        flat = [((p.z if ax == 0 else p.x), (-p.z if ax == 1 else p.y)) for p in pts]
        uv = plank(flat) if m == WOOD else [(u / PALETTE[m][5], v / PALETTE[m][5]) for u, v in flat]
    batch.append((m, [M @ p for p in pts], uv))


def plank(flat):
    """Grain along the longer side, squeezed to stay inside one board."""
    lo = [min(p[k] for p in flat) for k in (0, 1)]
    ext = [max(p[k] for p in flat) - lo[k] for k in (0, 1)]
    g = 0 if ext[0] > ext[1] else 1
    u0, v0, w, h = BOARD[0]
    su, sv = min(.8, w / max(ext[1 - g], 1e-4)), min(.8, h / max(ext[g], 1e-4))
    v0 += rng.random() * (h - ext[g] * sv)
    u0 += rng.random() * (w - ext[1 - g] * su)
    return [(u0 + (p[1 - g] - lo[1 - g]) * su, v0 + (p[g] - lo[g]) * sv) for p in flat]


def strip(m, a, b, closed=True, across=None, along=None):
    n = len(a)
    for j in range(0 if closed else 1, n):
        uv = None
        if across and along:
            i = j - 1 if j else n - 1
            uv = [(across[i], along[0]), (across[i + 1], along[0]), (across[i + 1], along[1]), (across[i], along[1])]
        face(m, [a[j - 1], a[j], b[j], b[j - 1]], uv)


def wrap(m, n, girth):
    if m == WOOD:
        u0, _, w, _ = BOARD[0]
        return [u0 + w * abs(1 - 2 * j / n) for j in range(n + 1)]
    turns = max(1, round(girth / PALETTE[m][5]))
    return [j * turns / n for j in range(n + 1)]


def run(m, s):
    if m == WOOD:
        _, v0, _, h = BOARD[0]
        t = (s * .8 / h) % 2
        return v0 + h * (t if t < 1 else 2 - t)
    return s / PALETTE[m][5]


def circle(n, turn=0.):
    return [(sin(j * tau / n + turn), cos(j * tau / n + turn)) for j in range(n)]


def fluted(flutes, depth):
    """Arris, arris, valley, once per flute."""
    out = []
    for j in range(flutes):
        for f, r in ((-.27, 1), (.27, 1), (.5, 1 - depth)):
            a = (j + f) * tau / flutes
            out.append((r * sin(a), r * cos(a)))
    return out


def chamfered(sides, deg=9, turn=0.):
    return [(sin(a), cos(a)) for j in range(sides) for a in (j * tau / sides + turn - radians(deg), j * tau / sides + turn + radians(deg))]


def column(m, sec, prof, x=0, z=0, twist=0.):
    """Stack a unit section up the Y axis. prof: (y, radius[, material of the band below])."""
    n = len(sec)
    rows = []
    for y, r, *_ in prof:
        t = twist * (y - prof[0][0])
        rows.append([(x + r * (u * cos(t) + v * sin(t)), y, z + r * (v * cos(t) - u * sin(t))) for u, v in sec])
    s = prof[0][0]
    girth = tau * max(p[1] for p in prof)
    for i in range(1, len(prof)):
        k = prof[i][2] if len(prof[i]) > 2 else m
        d = sqrt((prof[i][0] - prof[i - 1][0]) ** 2 + (prof[i][1] - prof[i - 1][1]) ** 2)
        strip(k, rows[i - 1], rows[i], True, wrap(k, n, girth), (run(k, s), run(k, s + d)))
        s += d
    if prof[0][1] > 1e-4: face(prof[1][2] if len(prof[1]) > 2 else m, rows[0][::-1])
    if prof[-1][1] > 1e-4: face(prof[-1][2] if len(prof[-1]) > 2 else m, rows[-1])


def lathe(m, prof, n=12, turn=0., x=0, z=0):
    column(m, circle(n, turn), prof, x, z)


def annulus(m, prof, sec):
    """Revolve a closed (y, r[, material]) loop: foot, outside, top, back down the bore."""
    rows = [[(r * u, y, r * v) for u, v in sec] for y, r, *_ in prof]
    for i in range(len(prof)):
        strip(prof[i][2] if len(prof[i]) > 2 else m, rows[i - 1], rows[i])


def ball(m, x, y, z, r, n=8, k=4, squash=1.):
    lathe(m, [(y - r * squash * cos(pi * i / k), r * sin(pi * i / k)) for i in range(k + 1)], n, 0, x, z)


def curve(pts, k=4, closed=False):
    """Catmull-Rom through pts, k steps per span."""
    P = [Vector(p) for p in pts]
    P = [P[-1]] + P + P[:2] if closed else [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for j in range(k):
            t = j / k
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [P[-2]]


def frames(P, closed=False):
    """Position and two carried normals at every point of a path."""
    N, u, out = len(P), None, []
    for i, p in enumerate(P):
        d = P[(i + 1) % N] - P[i - 1] if closed else P[min(i + 1, N - 1)] - P[max(i - 1, 0)]
        d = d.normalized()
        u = (u - d * u.dot(d)).normalized() if u else d.orthogonal().normalized()
        out.append((p, u, d.cross(u), d))
    return out


def tube(m, pts, r, n=6, closed=False, flat=1., spin=0., lobe=None):
    """Sweep a round section along pts. r: number or f(t). flat squashes, lobe(a, t) scales."""
    P = [Vector(p) for p in pts]
    N = len(P)
    rad = r if callable(r) else lambda t: r
    rows = []
    for i, (p, u, w, d) in enumerate(frames(P, closed)):
        t = i / max(N - 1, 1)
        q = max(rad(t), 1e-5)
        rows.append([p + (u * cos(a) + w * sin(a) * flat) * q * (lobe(a, t) if lobe else 1)
                     for a in (spin + j * tau / n for j in range(n))])
    around = wrap(m, n, tau * max(rad(.05), rad(.5)))
    s = 0
    for i in range(1, N):
        d = (P[i] - P[i - 1]).length
        strip(m, rows[i - 1], rows[i], True, around, (run(m, s), run(m, s + d)))
        s += d
    if closed:
        k = min(range(n), key=lambda q: (rows[-1][q] - rows[0][0]).length)
        strip(m, rows[-1], [rows[0][(j - k) % n] for j in range(n)])
    else:
        if rad(0) > 1e-4: face(m, rows[0][::-1])
        if rad(1) > 1e-4: face(m, rows[-1])


def helix(P, R, turns, phase=0., t0=0., t1=1.):
    """A path winding round another one. R: f(t) offset from its centre line."""
    F = frames(P)
    out = []
    for i, (p, u, w, d) in enumerate(F):
        t = i / (len(F) - 1)
        if t0 <= t <= t1:
            a = phase + turns * tau * t
            out.append(p + (u * cos(a) + w * sin(a)) * R(t))
    return out


# ---------------------------------------------------------------- plates (counter-clockwise outlines in XY)
def inset(poly, d):
    out = []
    for i, (x, y) in enumerate(poly):
        (ax, ay), (bx, by) = poly[i - 1], poly[(i + 1) % len(poly)]
        u, v = Vector((x - ax, y - ay)).normalized(), Vector((bx - x, by - y)).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        k = d / max(.3, 1 + n1.dot(n2))
        out.append((x + (n1.x + n2.x) * k, y + (n1.y + n2.y) * k))
    return out


def plate(m, poly, z0, z1, bev=0., back=True, bback=0., edge=None):
    L = lambda p, z: [(x, y, z) for x, y in p]
    edge = edge or m
    rows = ([L(inset(poly, bback), z0)] if bback else []) + [L(poly, z0 + bback), L(poly, z1 - bev)]
    if bev: rows.append(L(inset(poly, bev), z1))
    for a, b in zip(rows, rows[1:]): strip(edge, a, b)
    face(m, rows[-1])
    if back: face(m, rows[0][::-1])


def slab(m, poly, y0, y1, bev=.005, edge=None):
    """A plate lying down: outline in (x, -z), thickness upward."""
    with at(rot('X', -90)): plate(m, poly, y0, y1, bev, True, 0, edge)


def rect(x0, y0, x1, y1, c=0.):
    if not c: return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def disc(x, y, r, n=12, turn=0.):
    return [(x + r * cos(i * tau / n + turn), y + r * sin(i * tau / n + turn)) for i in range(n)]


def trace(path, w):
    """A constant-width channel along an open polyline."""
    path = [Vector(p) for p in path]
    left, right = [], []
    for i, p in enumerate(path):
        u = (p - path[i - 1]).normalized() if i else (path[1] - p).normalized()
        v = (path[i + 1] - p).normalized() if i < len(path) - 1 else u
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        k = (n1 + n2) * (w / 2 / max(.3, 1 + n1.dot(n2)))
        left.append(tuple(p + k)); right.append(tuple(p - k))
    return right + left[::-1]


def moulding(m, poly, w, z0, z1):
    """A raised line following a closed outline, w wide inwards, ridge-topped."""
    L = lambda p, z: [(x, y, z) for x, y in p]
    a, b, c = L(poly, z0), L(inset(poly, w / 2), z1), L(inset(poly, w), z0)
    strip(m, a, b); strip(m, b, c)


def star(m, k, R, r, thick, both=False, turn=0.):
    P = [((R if j % 2 == 0 else r) * -sin(j * pi / k + turn), (R if j % 2 == 0 else r) * cos(j * pi / k + turn)) for j in range(2 * k)]
    for j in range(2 * k):
        a, b = P[j - 1], P[j]
        face(m, [(0, 0, thick), (*a, 0), (*b, 0)])
        if both: face(m, [(0, 0, -thick), (*b, 0), (*a, 0)])


def moon(R, r, up, n):
    """Outer and inner arc of a crescent with its horns towards +Y, left horn to right."""
    y = (up * up + R * R - r * r) / (2 * up)
    A, B = atan2(sqrt(max(R * R - y * y, 0)), -y), atan2(sqrt(max(R * R - y * y, 0)), -(y - up))
    T = [2 * i / n - 1 for i in range(n + 1)]
    return ([Vector((R * sin(A * t), -R * cos(A * t), 0)) for t in T],
            [Vector((r * sin(B * t), up - r * cos(B * t), 0)) for t in T])


def crescent(m, R, thick, n=12, r=.8, up=.36, both=False):
    O, N = moon(R, r * R, up * R, n)
    K = [(a + b) / 2 + Vector((0, 0, thick * sin(pi * i / n) ** .6)) for i, (a, b) in enumerate(zip(O, N))]
    strip(m, O, K, False); strip(m, K, N, False)
    if both:
        J = [Vector((p.x, p.y, -p.z)) for p in K]
        strip(m, N, J, False); strip(m, J, O, False)


def picks(tones, n):
    out = [rng.choice(tones) for _ in range(n)]
    for i in range(1, n):
        while out[i] == out[i - 1]: out[i] = rng.choice(tones)
    return out


def cutgem(poly, depth, table=.56, tones=ASTRAL, back=True, c=None, top=None):
    """Brilliant cut on any star-shaped outline: girdle, crown facets, table; the same behind."""
    n = len(poly)
    cx, cy = c or (sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n)
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(poly, poly[1:] + poly[:1])]
    inner = [(cx + (x - cx) * table, cy + (y - cy) * table) for x, y in mid]
    for s in ((1, -1) if back else (1,)):
        tone, tone2 = picks(tones, n), picks(tones, n)
        def tri(m, *q): face(m, [(x, y, s * z) for x, y, z in (q if s > 0 else q[::-1])])
        for j in range(n):
            a, b = poly[j], poly[(j + 1) % n]
            p, q = inner[j - 1], inner[j]
            tri(tone[j], (*a, 0), (*b, 0), (*q, depth))
            tri(tone2[j], (*a, 0), (*q, depth), (*p, depth))
        face(top or tones[1], [(x, y, s * depth) for x, y in (inner if s > 0 else inner[::-1])])


def shard(h, r, n=6, tip=.3, tones=ASTRAL, y0=0., point=False):
    """A crystal prism along +Y; point sharpens the foot too."""
    tone, tone2 = picks(tones, n), picks(tones, n)
    row = lambda y, k: [(k * r * u, y, k * r * v) for u, v in circle(n, .3)]
    lo = row(y0 + (h * tip if point else 0), 1 if point else .8)
    hi = row(y0 + h * (1 - tip), 1)
    for j in range(n):
        if hi[0][1] - lo[0][1] > 1e-4: face(tone[j], [lo[j - 1], lo[j], hi[j], hi[j - 1]])
        face(tone2[j], [hi[j - 1], hi[j], (0, y0 + h, 0)])
        if point: face(tone2[j - 1], [lo[j], lo[j - 1], (0, y0, 0)])
    if not point: face(tone[0], lo[::-1])


def chain(m, pts, L, r, n=8, k=3):
    """Alternating oval links threaded on a path, one every ~0.72 L."""
    P = [Vector(p) for p in pts]
    S = [0]
    for a, b in zip(P, P[1:]): S.append(S[-1] + (b - a).length)
    count = max(2, round(S[-1] / (L * .72)))
    for i in range(count):
        s = S[-1] * (i + .5) / count
        j = max(1, next(q for q in range(1, len(S)) if S[q] >= s))
        p = P[j - 1].lerp(P[j], (s - S[j - 1]) / (S[j] - S[j - 1]))
        with at(aim(p, P[j] - P[j - 1], (0, 0, 1)), rot('Y', 0 if i % 2 else 90)):
            tube(m, [(.33 * L * cos(a), .5 * L * sin(a), 0) for a in (q * tau / n for q in range(n))], r, k, True)


def collar(m, y, r, h, n=16):
    """A swelling metal ring on a shaft."""
    lathe(m, [(y - h / 2, r * .96), (y - h * .32, r * 1.13), (y - h * .1, r * 1.27), (y + h * .1, r * 1.27), (y + h * .32, r * 1.13), (y + h / 2, r * .96)], n)


# ---------------------------------------------------------------- 1. herbalist root crook
def leaf(L, W, bend=.25, m=None):
    """Folded leaf growing along +Y with its face to +Z."""
    m = m or (LEAF if rng.random() < .6 else LEAF2)
    rib = [(0, y * L, -bend * L * y * y) for y in (0, .3, .66, 1)]
    for s in (-1, 1):
        side = [(s * W * w, y * L, .16 * W - bend * L * y * y) for y, w in ((.26, .46), (.60, .38))]
        for q in ([rib[0], rib[1], side[0]], [rib[1], rib[2], side[1], side[0]], [rib[2], rib[3], side[1]]):
            face(m, q if s < 0 else q[::-1])


def lily(R, L, petals=6, turn=0., flare=1.):
    """Bell flower hanging down from the origin; petals curl out into a star."""
    prof = [(0, .20, .30), (-.34, .46, .50), (-.68, .62, .52), (-.92, .84 * flare, .30), (-1.0, 1.12 * flare, .02)]
    for j in range(petals):
        with at(rot('Y', 360 * j / petals + turn)):
            rows = [[(-w * R, y * L, r * R - .06 * R), (0, y * L, r * R + .05 * R), (w * R, y * L, r * R - .06 * R)] for y, r, w in prof]
            for i in range(1, len(rows)):
                v0, v1 = (i - 1) / 4, i / 4
                for k, u in ((1, 0), (2, .5)):
                    face(PETAL, [rows[i][k - 1], rows[i][k], rows[i - 1][k], rows[i - 1][k - 1]], [(u, v1), (u + .5, v1), (u + .5, v0), (u, v0)])


def blossom(R):
    """Small open starbloom facing +Z."""
    for j in range(5):
        with at(rot('Z', 72 * j)):
            q = [(0, 0, 0), (.30 * R, .5 * R, .16 * R), (0, R, .30 * R), (-.30 * R, .5 * R, .16 * R)]
            face(PETAL, q, [(.5, 0), (1, .5), (.5, 1), (0, .5)])
    ball(POLLEN, 0, 0, .06 * R, .17 * R, 5, 3)


def root_staff():
    group('Herbalist_Shaft')
    keys = [(0, 0, 0), (.012, .2, .006), (-.018, .46, -.01), (.016, .76, .012), (-.014, 1.02, -.008), (.014, 1.24, .004),
            (-.035, 1.40, 0), (-.135, 1.53, 0), (-.222, 1.67, 0), (-.232, 1.82, 0), (-.150, 1.95, 0), (0, 1.998, 0),
            (.150, 1.95, 0), (.232, 1.83, .004), (.222, 1.70, .012), (.155, 1.635, .02), (.092, 1.665, .03), (.096, 1.735, .036), (.145, 1.752, .04)]
    P = curve(keys, 4)
    N = len(P) - 1
    knots = [(.10, .006), (.215, .009), (.335, .012), (.47, .010), (.60, .006)]
    def R(t):
        base = .017 + .017 * min(1, t / .06) if t < .06 else .034 - .023 * max(0, (t - .42) / .58) ** 1.15
        return base + sum(h * 2.718 ** (-((t - c) / .014) ** 2) for c, h in knots)
    tube(ROOT, P, R, 8, lobe=lambda a, t: 1 + .15 * sin(3 * a + 16 * t) + .06 * sin(5 * a - 30 * t))
    # Two rootlets wound round the shaft, then the living vine the other way.
    tube(ROOT, helix(P, lambda t: R(t) * 1.02 + .004, 3.2, .4, .02, .60), lambda t: .013 * sin(pi * min(.97, .06 + t * .94)) ** .5, 5)
    tube(ROOT, helix(P, lambda t: R(t) * 1.0 + .003, 3.2, 2.9, .05, .50), lambda t: .010 * sin(pi * min(.97, .06 + t * .94)) ** .5, 4)
    vine = helix(P, lambda t: R(t) + .008, -4.6, 1.2, .12, .97)
    tube(VINE, vine, lambda t: .0065 * (1 - .55 * t), 4)
    # A burl below the hand-hold and three snapped twigs.
    for t, a, l in ((.17, 40, .07), (.40, 200, .085), (.505, -60, .06)):
        p, u, w, d = frames(P)[int(t * N)]
        out = u * cos(radians(a)) + w * sin(radians(a))
        tube(ROOT, [p + out * R(t) * .4, p + out * (R(t) + l * .45) + d * l * .3, p + out * (R(t) + l * .7) + d * l], lambda s: .013 * (1 - .62 * s), 5)

    group('Herbalist_Moss')
    F = frames(P)
    def patch(t, a0, L, W, h):
        i = int(t * N)
        p, u, w, d = F[i]
        r = R(t)
        def pt(s, a, lift):
            q = P[max(0, min(N, i + round(s / (P[1] - P[0]).length)))] if False else p + d * s
            return q + (u * cos(a) + w * sin(a)) * (r + lift)
        rows = [[pt(.5 * L * k * sin(b), a0 + .5 * W * k * cos(b) * rng.uniform(.8, 1.15), z * rng.uniform(.8, 1.2)) for b in (j * tau / 8 for j in range(8))]
                for k, z in ((1, -.008), (.74, h * .75))]
        strip(MOSS, *rows)
        top = pt(0, a0, h * 1.25)
        for j in range(8): face(MOSS, [rows[1][j - 1], rows[1][j], top])
    for t, a, L, W, h in ((.05, 1.0, .11, 2.6, .010), (.09, 4.0, .10, 2.4, .010), (.15, 2.2, .12, 2.2, .011), (.23, .3, .13, 2.5, .012),
                          (.28, 3.6, .10, 2.0, .010), (.345, 1.5, .12, 2.6, .013), (.42, 4.6, .10, 2.4, .012), (.50, 2.4, .085, 2.8, .012),
                          (.565, .8, .08, 2.6, .012), (.635, 3.4, .08, 2.6, .011), (.70, 1.8, .07, 2.8, .010)):
        patch(t, a, L, W, h)
    for x, l in ((-.205, .10), (-.165, .15), (-.115, .08), (.085, .07), (.175, .12), (.215, .075)):    # hanging beards
        y = min((p for p in P[int(.5 * N):int(.82 * N)]), key=lambda p: abs(p.x - x) + (0 if p.y > 1.80 else 9)).y - .012
        tube(MOSS, [(x, y, .004), (x + .006, y - .5 * l, .01), (x - .003, y - l, .006)], lambda t: .0085 * (1 - .93 * t), 4)

    group('Herbalist_Leaves')
    V = frames([Vector(v) for v in vine])
    for k in range(34):
        i = int((k + .5) / 34 * (len(V) - 1))
        p, u, w, d = V[i]
        c = min(P, key=lambda q: (q - p).length)
        out = (p - c).normalized()
        side = d.cross(out) * (1 if k % 2 else -1)
        grow = side * .75 + d * .55 + out * .55
        with at(aim(p, grow, out + Vector((0, 0, .25)))): leaf(rng.uniform(.062, .092) * (1.12 if i > len(V) * .5 else 1), rng.uniform(.040, .052), rng.uniform(.15, .4))
    for x, y, a in ((-.030, 2.016, 30), (.032, 2.014, -38), (-.262, 1.80, 62), (.262, 1.86, -55)):
        with at(mv(x, y - .008, .006), rot('Z', a), rot('X', 18)): leaf(.075, .050, .3)

    group('Herbalist_Blossoms_Glow')
    for x, y, z, s, ry in ((-.168, 1.560, .036, .034, -12), (-.205, 1.905, .026, .030, -8), (.128, 1.975, .024, .032, 10), (.035, 1.245, .034, .028, 12)):
        with at(mv(x, y, z), rot('Y', ry), rot('X', -12)): blossom(s)

    group('Starbloom_Lantern_Glow', (-.058, 1.985, 0))
    with at(mv(-.058, 1.852, 0)):
        lily(.102, .172)
        with at(mv(0, -.004, 0)): lily(.070, .128, 6, 30, .8)
        lathe(POLLEN, [(-.135, .003), (-.112, .028), (-.070, .038), (-.030, .024), (0, .010)], 8)
        for j in range(5):
            a = j * tau / 5 + .3
            q = Vector((.030 * sin(a), -.190 - .012 * (j % 2), .030 * cos(a)))
            tube(PETAL, [(.012 * sin(a), -.12, .012 * cos(a)), q], .0022, 3)
            ball(POLLEN, *q, .0085, 6, 4)
    group('Starbloom_Hanger', (-.058, 1.985, 0))
    with at(mv(-.058, 1.852, 0)):
        lathe(LEAF2, [(-.030, .040), (.004, .036), (.022, .017), (.030, .008)], 10)
        for j in range(6):
            with at(rot('Y', 60 * j + 30), mv(0, .010, .026), rot('X', 128)): leaf(.058, .036, .25, LEAF)
        lathe(GOLD, [(.024, .012), (.030, .018), (.038, .018), (.044, .010)], 10)
    chain(GOLD, [(-.058, 1.892, 0), (-.058, 1.985, 0)], .030, .0034, 8, 3)

    group('Herbalist_Stand')
    sec = [(u * k, v * k) for (u, v), k in zip(circle(12), [1, .93, 1.05, .97, 1.02, .92, 1.04, .96, 1, .94, 1.05, .97])]
    annulus(COB, [(0, .036), (0, .165), (.022, .172), (.040, .152), (.046, .052), (.040, .036)], sec)
    for j in range(4):
        a = j * tau / 4 + .5
        s, c = sin(a), cos(a)
        tube(ROOT, curve([(.158 * s, .020, .158 * c), (.115 * s, .056, .115 * c), (.062 * s, .078, .062 * c), (.036 * s, .130, .036 * c), (.041 * s, .165, .041 * c)], 2), lambda t: .017 - .009 * t, 5)
    for a, r, k in ((.05, .13, .042), (1.35, .135, .034), (2.9, .13, .040), (4.4, .125, .036)):
        ball(MOSS, r * sin(a), .040, r * cos(a), k, 7, 4, .42)


# ---------------------------------------------------------------- 2. oracle crescent
def heart(w, h, n=16):
    P = []
    for j in range(n):
        t = -j * tau / n
        P.append((w * .5 * sin(t) ** 3, h * (.5 + (13 * cos(t) - 5 * cos(2 * t) - 2 * cos(3 * t) - cos(4 * t) - 12) / 29.5)))
    return P


def oracle_staff():
    group('Oracle_Shaft')
    flute, stone = fluted(8, .20), fluted(8, .15)
    lathe(GOLD, [(0, .005), (.030, .016), (.080, .024), (.092, .036), (.108, .038), (.122, .028)], 12)
    column(WOOD, flute, [(.12, .027), (.60, .030)])
    column(MID, stone, [(.60, .031), (.98, .034)])
    column(WOOD, circle(12), [(.98, .031), (1.06, .034), (1.18, .035), (1.30, .031)])
    column(MID, stone, [(1.30, .033), (1.50, .038)])
    for y, r, h in ((.60, .031, .050), (.98, .034, .056), (1.30, .034, .056)): collar(GOLD, y, r, h)
    for y, r in ((.24, .0285), (.555, .030), (.645, .0315), (.935, .034), (1.022, .032), (1.258, .033), (1.345, .035)): collar(GOLD, y, r, .016, 12)
    grip = [Vector((0, 1.035 + .21 * i / 8, 0)) for i in range(33) if i <= 8]
    wire = [Vector((.0365 * sin(a), 1.04 + .20 * a / (5 * tau), .0365 * cos(a))) for a in (i * 5 * tau / 40 for i in range(41))]
    tube(GOLD, wire, .0032, 3)
    for y in (.60, .98, 1.30):      # cabochons on the big rings
        for j in range(4):
            with at(rot('Y', 90 * j), mv(0, y, .041 if y == .60 else .0445)): cutgem(disc(0, 0, .0105, 6), .007, .5, ASTRAL, False)

    group('Oracle_Bastion')
    oct_ = circle(8, pi / 8)
    column(GOLD, oct_, [(1.49, .038), (1.512, .056), (1.526, .056), (1.536, .049)])
    column(MID, oct_, [(1.530, .049), (1.612, .047)])
    column(GOLD, oct_, [(1.608, .049), (1.622, .064), (1.640, .064), (1.640, .046), (1.632, .044)])
    for j in range(8):
        with at(rot('Y', 45 * j), mv(0, 0, 0)):
            with at(mv(0, 1.638, .0535)): plate(GOLD, [(-.0125, 0), (.0125, 0), (.0125, .018), (0, .027), (-.0125, .018)], -.005, .005)
            if j % 2 == 0:
                with at(mv(0, 1.545, .0452)): plate(APALE, [(-.008, 0), (.008, 0), (.008, .032), (0, .046), (-.008, .032)], 0, .0025, 0, False)
    lathe(GOLD, [(1.630, .040), (1.662, .030), (1.700, .021)], 10)

    group('Oracle_Crescent')
    C, n = 1.948, 30
    O, I = moon(.272, .214, .088, n)
    lanes = [(0, .30), (.13, 1), (.27, 1), (.32, .62), (.68, .62), (.73, 1), (.87, 1), (1, .30)]
    def rail(s, k, side):
        out = []
        for i, (a, b) in enumerate(zip(O, I)):
            g = min(1, 1.25 * sin(pi * i / n) ** .75)
            p = a.lerp(b, s)
            out.append(Vector((p.x, C + p.y, side * (.0015 + .029 * g * k))))
        return out
    for side in (1, -1):
        R = [rail(s, k, side) for s, k in lanes]
        for q in range(7):
            for i in range(1, n + 1):
                m = NAVY if q == 3 and 5 <= i <= n - 4 else GOLD
                f = [R[q][i - 1], R[q][i], R[q + 1][i], R[q + 1][i - 1]]
                face(m, f if side > 0 else f[::-1])
    for s, flip in ((0, 1), (1, 0)):
        a, b = rail(s, .30, -1), rail(s, .30, 1)
        strip(GOLD, *((a, b) if flip else (b, a)), False)
    for i, k, R1 in ((8, 4, .013), (11, 4, .017), (15, 8, .024), (19, 4, .017), (22, 4, .013)):
        p = O[i].lerp(I[i], .5)
        for side in (0, 180):
            x = p.x if side == 0 else -p.x
            with at(rot('Y', side), mv(x, C + p.y, .018)): star(GOLD, k, R1, R1 * .36, .009)
    for s in (-1, 1):       # flying buttresses from the bastion, and a star drop under each flank
        tube(GOLD, curve([(s * .046, 1.640, 0), (s * .105, 1.655, 0), (s * .150, 1.700, 0), (s * .182, 1.752, 0)], 3), lambda t: .010 * (1 - .35 * t), 6)
        ball(GOLD, s * .112, 1.652, 0, .012, 8, 4)
        x, y = s * .222, C - .160
        tube(GOLD, [(x, y - .004, 0), (x, y - .062, 0)], .0024, 4)
        with at(mv(x, y - .092, 0)): star(GOLD, 4, .032, .010, .009, True)
        with at(mv(x, y - .168, 0)): shard(.050, .010, 5, .45, ASTRAL, 0, True)

    group('Astral_Heart_Glow', (0, 2.002, 0))
    with at(mv(0, 2.002, 0)): cutgem(heart(.150, .178), .040, .52, ASTRAL, True, (0, .012), APALE)
    group('Astral_Orbit', (0, 2.002, 0))
    with at(mv(0, 2.002, 0), rot('Z', 20), rot('X', 14)):
        tube(GOLD, [(.128 * sin(a), 0, .128 * cos(a)) for a in (j * tau / 32 for j in range(32))], .0036, 4, True)
        for j, k in ((0, .013), (12, .010), (21, .010)):
            a = j * tau / 32
            ball(APALE if j else GOLD, .128 * sin(a), 0, .128 * cos(a), k, 8, 4)

    group('Oracle_Stand')
    annulus(MID, [(0, .042), (0, .150, GOLD), (.012, .158, GOLD), (.020, .150, GOLD), (.022, .128), (.038, .112), (.040, .100, GOLD), (.048, .092, GOLD), (.048, .048, GOLD), (.040, .042, GOLD)], circle(16))
    for j in range(4):
        with at(rot('Y', 90 * j + 45)):
            tube(GOLD, curve([(0, .030, .118), (0, .066, .092), (0, .092, .060), (0, .118, .042)], 2), lambda t: .009 - .003 * t, 5)
            ball(GOLD, 0, .034, .124, .012, 6, 4)
        with at(rot('Y', 90 * j), mv(0, .0385, .110), rot('X', -52)): cutgem(disc(0, 0, .011, 6), .006, .5, ASTRAL, False)


# ---------------------------------------------------------------- 3. sector-zero rod
def floppy(s):
    """A square disk in the XY plane, both faces dressed, shutter at +Y."""
    h = s / 2
    c = .16 * s
    body = [(-h, -h), (h, -h), (h, h - c), (h - c, h), (-h, h)]
    plate(DEEP, body, -.011, .011, .004, True, .004, RUNE)
    for side in (0, 180):
        with at(rot('Y', side)):
            f = 1 if side == 0 else -1
            X = lambda p: p if f > 0 else [(-x, y) for x, y in p][::-1]
            plate(GOLD, X(rect(-.24 * s, .20 * s, .24 * s, .485 * s)), .010, .0155, .002, False)
            plate(ONYX, X(rect(.06 * s, .24 * s, .16 * s, .44 * s)), .0155, .0165, 0, False)
            plate(DATA, X(rect(-.36 * s, -.46 * s, .36 * s, -.13 * s, .02)), .010, .0135, .002, False)
            for j, w in enumerate((.30, .22, .27)): plate(RUNE, X(rect(-.30 * s, (-.21 - .085 * j) * s, (-.30 + 2 * w) * s, (-.185 - .085 * j) * s)), .0135, .0145, 0, False)
            plate(GOLD, disc(0, .035 * s, .118 * s, 12), .010, .0150, .002, False)
            plate(RUNE, disc(0, .035 * s, .070 * s, 8), .0150, .0185, .003, False)
            for path in ([(-.44, .42), (-.44, .10), (-.36, .02), (-.13, .02)], [(.42, .28), (.42, .10), (.34, .02), (.13, .02)], [(-.34, .42), (-.34, .16), (-.28, .10), (-.10, .10)]):
                plate(RUNE, trace(X([(x * s, y * s) for x, y in path]) if f > 0 else [(-x * s, y * s) for x, y in path], .0042), .010, .0125, 0, False)


def sector_staff():
    hexa, tri = chamfered(6, 9), [(radians(a)) for a in (0, 120, 240)]
    group('Sector_Rod')
    column(BRASS, circle(6), [(0, .006), (.045, .022), (.060, .036), (.082, .036), (.092, .029)])
    seg = lambda y0, y1, r: column(OBS, hexa, [(y0, r * .86, BRASS), (y0 + .010, r), (y1 - .010, r), (y1, r * .86)])
    seg(.09, .40, .031); seg(.54, .84, .033)
    column(IRON, circle(10), [(.90, .029), (.93, .034), (1.23, .036), (1.26, .031)])
    for j in range(9): lathe(IRON, [(.945 + j * .032, .034), (.953 + j * .032, .0405), (.963 + j * .032, .0405), (.971 + j * .032, .034)], 10)
    seg(1.40, 1.50, .034)
    # Finned heat sinks.
    for y0, k, r in ((.40, 7, .056), (1.26, 7, .062)):
        lathe(BRASS, [(y0, .034), (y0 + .14, .034)], 10)
        for j in range(k):
            y, q = y0 + .010 + j * .0186, r * (1 - .07 * abs(j - (k - 1) / 2))
            lathe(GOLD if j in (0, k - 1) else BRASS, [(y, q * .93), (y + .003, q), (y + .007, q), (y + .010, q * .93)], 12)
    # The vented throat shows the current.
    group('Sector_Conduit_Glow')
    lathe(RUNE, [(.835, .018), (.905, .018)], 8)
    for a in tri:
        with at(rot('Y', a * 360 / tau), mv(0, 0, .0272)):
            for y0, y1, d in ((.115, .375, 1), (.565, .815, -1)):
                x = .0055 * d
                plate(RUNE, trace([(-x, y0), (-x, y0 + .09), (x, y0 + .115), (x, y1)], .0050), -.002, .0022 if y0 < .5 else .0040, 0, False)
                plate(RUNE, disc(x, y1, .0062, 6), -.002, .0026 if y0 < .5 else .0044, 0, False)
    group('Sector_Rod')
    for a in range(3):
        with at(rot('Y', 120 * a + 60)): tube(BRASS, [(0, .832, .029), (0, .845, .033), (0, .895, .033), (0, .908, .029)], .0055, 4)

    group('Sector_Bracket')
    oct_ = circle(8, pi / 8)
    column(OBS, oct_, [(1.490, .034, GOLD), (1.505, .056, GOLD), (1.517, .056, GOLD), (1.522, .050), (1.575, .050), (1.580, .058, GOLD), (1.594, .058, GOLD), (1.606, .040, GOLD)])
    for j in range(4):
        with at(rot('Y', 90 * j), mv(0, 1.549, .0455)): plate(RUNE, rect(-.012, -.010, .012, .010, .004), 0, .003, 0, False)
    lathe(GOLD, [(1.600, .032), (1.625, .020), (1.648, .013), (1.668, .003)], 8)
    arm = [(.018, 1.588), (.100, 1.600), (.262, 1.765), (.262, 1.965), (.150, 2.080)]
    for s in (1, -1):
        path = [(s * x, y) for x, y in arm]
        lane = [(s * x, y) for x, y in [(.112, 1.622), (.252, 1.767), (.252, 1.960), (.165, 2.050)]]
        lane = [(s * x, y) for x, y in [(.104, 1.604), (.262, 1.765), (.262, 1.965), (.160, 2.070)]]
        wide = trace(path, .038)
        plate(GOLD, wide, -.019, .019, .006, True, .006)
        for ry in (0, 180):
            with at(rot('Y', ry)):
                f = 1 if ry == 0 else -1
                plate(OBS, trace([(f * x, y) for x, y in lane], .016), .018, .0205, 0, False)
        with at(mv(s * .262, 1.865, 0)):        # clamps and field emitters
            with at(rot('Z', s * 90)): lathe(BRASS, [(-.030, .024), (-.022, .029), (.016, .029), (.028, .017), (.044, .008)], 8)
        for y, x, a in ((1.682, .181, 45), (2.022, .205, -45)):
            with at(mv(s * x, y, 0), rot('Z', s * a)): plate(BRASS, rect(-.013, -.026, .013, .026, .005), -.024, .024, .004, True, .004)
        tube(IRON, curve([(s * .030, 1.44, .012), (s * .085, 1.475, .022), (s * .110, 1.545, .020), (s * .094, 1.600, .010)], 3), .0068, 5)
        ball(GOLD, s * .032, 1.440, .012, .012, 6, 4)
    group('Sector_Emitters_Glow')
    for s in (1, -1):
        with at(mv(s * .262, 1.865, 0), rot('Z', s * 90)): shard(.034, .009, 6, .7, CYAN, .040)
        with at(mv(s * .150, 2.080, 0), rot('Z', s * 45)): plate(RUNE, rect(-.012, .000, .012, .010, .003), -.010, .010, .002, True, .002)

    group('Sector_Core_Glow', (0, 1.865, 0))
    with at(mv(0, 1.865, 0), rot('Z', 45)): floppy(.215)
    group('Sector_Bits_Glow', (0, 1.865, 0))
    for x, y, z, k in ((.120, 1.985, .030, .014), (-.125, 1.965, -.020, .011), (.110, 1.735, -.024, .010), (-.108, 1.745, .034, .013)):
        with at(mv(x, y, z), rot('Y', 30), rot('X', 35)): plate(RUNE, rect(-k / 2, -k / 2, k / 2, k / 2), -k / 2, k / 2)

    group('Sector_Stand')
    sec = chamfered(6, 7, pi / 6)
    annulus(OBS, [(0, .044), (0, .158), (.010, .164), (.030, .152), (.034, .128, GOLD), (.034, .118, GOLD), (.048, .104), (.050, .050, GOLD), (.042, .044, GOLD)], sec)
    for j in range(3):
        with at(rot('Y', 120 * j)):
            with at(rot('Y', 90)): plate(GOLD, [(-.118, .036), (-.052, .048), (-.036, .150), (-.048, .156), (-.072, .086), (-.122, .058)][::1], -.009, .009, .003, True, .003)
        with at(rot('Y', 120 * j + 60), mv(0, .0422, .112), rot('X', -49)): plate(RUNE, rect(-.030, -.004, .030, .004), 0, .002, 0, False)


# ---------------------------------------------------------------- 4. wand duo
def along_x(x, y, z, flip=False):
    """Frame whose +Y points along +X (or -X), for things turned on a lathe and laid down."""
    return mv(x, y, z) @ rot('Z', 90 if flip else -90)


def wand_duo():
    group('Wand_Cradle')
    slab(WOOD, rect(-.330, -.125, .330, .125, .022), .016, .034, .005)
    slab(WOOD, rect(-.305, -.103, .305, .103, .018), .034, .056, .008)
    slab(NAVY, rect(-.170, -.070, .170, .070, .014), .056, .0585, .001)
    with at(rot('X', -90)): moulding(BRASS, rect(-.178, -.078, .178, .078, .016), .010, .0560, .0625)
    for x in (-.285, .285):
        for z in (-.088, .088): lathe(BRASS, [(0, .012), (.004, .019), (.012, .019), (.018, .012)], 10, 0, x, z)
    with at(mv(0, .036, .1035)):        # name plate
        plate(BRASS, rect(-.075, -.010, .075, .010, .005), -.002, .005, .002, False)
    with at(mv(0, .036, .1085)):
        star(GOLD, 8, .0085, .0032, .003)
        for s in (-1, 1):
            with at(mv(s * .034, 0, 0), rot('Z', s * 90)): crescent(GOLD, .0065, .002, 6)
    lo, hi = (.232, .066), (.432, -.040)    # height and depth of the two tiers
    step = [(-.082, .054), (.092, .054), (.094, .085), (.082, .110), (.080, .205), (.052, .205), (.046, .150), (.026, .150), (-.012, .215),
            (-.026, .300), (-.026, .405), (-.054, .405), (-.058, .280), (-.070, .150), (-.066, .090)]
    for x in (-.215, .215):
        with at(mv(x, 0, 0), rot('Y', -90)):
            plate(WOOD, step, -.016, .016, .005, True, .005)
            for s in (0, 180):
                f = 1 if s == 0 else -1
                with at(rot('Y', s), mv(f * -.014, .118, .015)): star(BRASS, 8, .024, .009, .006)
        for y, z in (lo, hi):
            lathe(BRASS, [(y - .034, .017), (y - .030, .021), (y - .022, .021), (y - .018, .013)], 10, 0, x, z)
            U = [(x, y + .026, z - .032), (x, y + .006, z - .030), (x, y - .016, z - .016), (x, y - .020, z), (x, y - .016, z + .016), (x, y + .006, z + .030), (x, y + .026, z + .032)]
            tube(BRASS, curve(U, 2), .0062, 6)
            for s in (-1, 1): ball(GOLD, x, y + .032, z + s * .033, .0095, 8, 4)
    with at(along_x(-.200, .128, -.022)): column(BRASS, circle(8), [(0, .007), (.170, .007), (.185, .012), (.215, .012), (.230, .007), (.400, .007)])

    group('Starlight_Wand')
    y, z = hi
    with at(along_x(-.345, y, z)):
        lathe(GOLD, [(0, .004), (.006, .014), (.018, .019), (.030, .014), (.036, .010), (.042, .016), (.050, .016), (.056, .012)], 12)
        column(IVORY, fluted(6, .16), [(.054, .0135), (.100, .0185), (.150, .0165), (.188, .0125)])
        lathe(GOLD, [(.184, .0125), (.190, .021), (.200, .023), (.210, .017), (.222, .0125)], 12)
        lathe(IVORY, [(.220, .0125), (.300, .0118), (.306, .0145), (.318, .0145), (.324, .0110), (.450, .0095), (.560, .0075)], 10)
        tube(GOLD, [(.0125 * sin(a), .335 + .185 * a / (4 * tau), .0125 * cos(a)) for a in (i * 4 * tau / 28 for i in range(29))], .0026, 3)
        lathe(GOLD, [(.545, .0085), (.556, .0150), (.566, .0150), (.584, .0070), (.600, .0060)], 10)
    with at(mv(.300, y, z)):
        with at(rot('Z', -18)): star(GOLD, 5, .076, .033, .017, True)
        with at(rot('Z', 18)): star(GOLD, 5, .050, .020, .012, True)
        for s in (0, 180):
            with at(rot('Y', s), mv(0, 0, .010)): cutgem(disc(0, 0, .021, 8), .012, .5, AMBER, False)
    with at(mv(.215, y, z)):        # a small moon riding the shaft behind the star
        with at(rot('Z', -90)): crescent(GOLD, .032, .007, 12, both=True)

    group('Briar_Wand')
    y, z = lo
    core = curve([(.345, y - .003, z), (.24, y + .003, z + .002), (.10, y - .002, z - .002), (-.05, y + .003, z + .002), (-.18, y - .002, z), (-.262, y, z)], 6)
    for j in range(3):
        tube(BRIAR, helix(core, lambda t: .0095 * (1.15 - .45 * t), 4.2, j * tau / 3), lambda t: .0098 * (1.1 - .42 * t), 5)
    ball(BRIAR, .347, y - .003, z, .022, 8, 5)
    with at(mv(.366, y - .003, z), rot('Z', -90)): shard(.026, .010, 6, .55, ASTRAL)
    F = frames(core)
    for i in range(3, 29, 2):       # thorns
        p, u, w, d = F[i]
        a = i * 2.4
        out = u * cos(a) + w * sin(a)
        with at(aim(p + out * .013, out - d * -.5)): lathe(BRIAR, [(0, .0052), (.019, 0)], 4)
    for i, a in ((7, 1.2), (8, 2.2), (17, .9), (24, 1.8), (25, .6)):
        p, u, w, d = F[i]
        out = Vector((0, sin(a), .6 * cos(a) + .3)).normalized()
        with at(aim(p + out * .012, out + d * .5, (0, .3, 1))): leaf(.036, .024, .3)
    for x in (.150, .262): 
        with at(along_x(x, y + .001, z)): lathe(BRASS, [(-.009, .018), (-.004, .0225), (.004, .0225), (.009, .018)], 10)
    for j in range(4):              # tendrils gripping the crystal
        a = j * tau / 4 + .4
        s, c = sin(a), cos(a)
        tube(BRIAR, curve([(-.246, y + .008 * s, z + .008 * c), (-.272, y + .026 * s, z + .026 * c), (-.302, y + .024 * s, z + .024 * c), (-.322, y + .013 * s, z + .013 * c)], 2), lambda t: .0072 * (1 - .75 * t), 4)
    group('Briar_Amethyst_Glow')
    with at(along_x(-.262, y, z, True)):
        shard(.108, .0195, 6, .42)
        for a, k, l in ((20, .010, .060), (140, .009, .052), (260, .010, .056)):
            with at(rot('Y', a), mv(0, .010, .014), rot('X', 26)): shard(l, k, 5, .42)


# ---------------------------------------------------------------- 5. aegis buckler
def aegis():
    # Heater outline, resampled so each of the 14 scallops gets six points, foot first.
    flank = curve([(0, -.455, 0), (.105, -.392, 0), (.235, -.270, 0), (.345, -.095, 0), (.396, .100, 0), (.398, .270, 0), (.372, .395, 0)], 12)
    brow = curve([(.372, .395, 0), (.250, .372, 0), (.120, .392, 0), (0, .430, 0)], 12)
    def sample(P, k):
        S = [0]
        for a, b in zip(P, P[1:]): S.append(S[-1] + (b - a).length)
        out = []
        for i in range(k):
            s = S[-1] * i / k
            j = next(q for q in range(1, len(S)) if S[q] >= s)
            out.append(P[j - 1].lerp(P[j], (s - S[j - 1]) / (S[j] - S[j - 1])))
        return out
    K = 6
    right = sample(flank, 5 * K) + sample(brow, 2 * K)
    base = [(p.x, p.y) for p in right] + [(0, .430)] + [(-p.x, p.y) for p in right[:0:-1]]
    n = len(base)
    lobed = []
    for i, (p, q) in enumerate(zip(base, inset(base, -1e-3))):
        d = Vector((q[0] - p[0], q[1] - p[1])).normalized()
        k = .027 * sin(pi * (i % K) / K) ** .75
        lobed.append((p[0] + d.x * k, p[1] + d.y * k))
    c = Vector((0, .055))           # centre of the ward
    HEX = .165
    def hexr(a):
        a = (a - pi / 2) % (pi / 3) - pi / 6
        return cos(pi / 6) / cos(a)
    ang = [atan2(y - c.y, x - c.x) for x, y in base]
    for k in range(6):              # put a vertex on every corner
        g = pi / 2 + k * pi / 3
        j = min(range(n), key=lambda i: abs((ang[i] - g + pi) % tau - pi))
        ang[j] = g
    unit = [(cos(a) * hexr(a), sin(a) * hexr(a)) for a in ang]
    hx = lambda r, z: [(c.x + u * r, c.y + v * r, z) for u, v in unit]
    sc = lambda P, k, z: [(c.x + (x - c.x) * k, c.y + (y - c.y) * k, z) for x, y in P]
    def mix(f, z):
        return [tuple(Vector(a).lerp(Vector(b), 1 - f)) for a, b in zip(sc(base, .885, z), hx(HEX * 1.30, z))]
    lift = [(1, .016), (.66, .044), (.33, .060), (0, .066)]
    def zf(x, y):                   # height of the domed field under a point
        d = Vector((x - c.x, y - c.y))
        a = atan2(d.y, d.x)
        i = min(range(n), key=lambda j: abs((ang[j] - a + pi) % tau - pi))
        r1 = (Vector(base[i]) - c).length * .885
        r0 = HEX * 1.30 * hexr(a)
        f = max(0, min(1, (d.length - r0) / (r1 - r0)))
        for (f1, z1), (f0, z0) in zip(lift, lift[1:]):
            if f >= f0: return z0 + (z1 - z0) * (f - f0) / (f1 - f0)
        return .066

    tilt = [mv(0, .505, 0), mv(0, -.455, 0), rot('X', -5), mv(0, .455, 0)]
    group('Aegis_Shield')
    with at(*tilt):
        rows = [(GOLD, sc(base, .94, -.014)), (GOLD, [(x, y, .000) for x, y in lobed]), (GOLD, [(x, y, .016) for x, y in lobed]), (GOLD, sc(lobed, .962, .036)),
                (GOLD, sc(base, .915, .036)), (GOLD, sc(base, .885, .016))]
        rows += [(NAVY, mix(f, z)) for f, z in lift[1:]]
        rows += [(GOLD, hx(HEX * 1.25, .088)), (GOLD, hx(HEX * 1.08, .088)), (BRASS, hx(HEX, .074)), (ONYX, hx(HEX * .98, .040))]
        for (_, a), (m, b) in zip(rows, rows[1:]): strip(m, a, b)
        face(ONYX, rows[-1][1])
        face(WOOD, rows[0][1][::-1])
        for i in range(0, n, K):    # a rivet between scallops
            x, y = c + (Vector(base[i]) - c) * .938
            with at(mv(x, y, .034), rot('X', 90)): lathe(BRASS, [(0, .0125), (.006, .0105), (.011, 0)], 7)
        ghost = [(p[0], p[1]) for p in mix(.80, 0)][::2]
        tube(GOLD, [(x, y, zf(x, y) + .002) for x, y in ghost], .0042, 4, True)
        for k in range(6):          # ribs from the ward's corners to the rim
            a = pi / 2 + k * pi / 3
            i = min(range(n), key=lambda j: abs(ang[j] - a) if abs(ang[j] - a) < pi else 9)
            d = Vector((cos(a), sin(a)))
            r1 = (Vector(base[i]) - c).length * .90
            P = [c + d * (HEX * 1.22 + (r1 - HEX * 1.22) * t) for t in (0, .33, .66, 1)]
            tube(GOLD, [(*p, zf(*p) + .003) for p in P], lambda t: .0125 - .0045 * t, 6)
        for k in range(6):          # and an inlay in every bay
            a = k * pi / 3
            i = min(range(n), key=lambda j: abs((ang[j] - a + pi) % tau - pi))
            p = c + (Vector(base[i]) - c) * (.885 * .60 + .40 * HEX * 1.2 / (Vector(base[i]) - c).length)
            with at(mv(*p, zf(*p) - .001), rot('X', -10 * sin(a)), rot('Y', 14 * cos(a))):
                if k in (0, 3):
                    with at(rot('Z', 90 if k == 0 else -90)): crescent(GOLD, .040, .009, 12)
                else: star(GOLD, 8, .034, .012, .009)
        with at(mv(0, .372, .030)): cutgem([(-.021, 0), (0, -.030), (.021, 0), (0, .030)], .015, .5, CYAN, False)
        # Behind: grip and forearm strap.
        with at(rot('Y', 180)):
            tube(GOLD, curve([(-.075, .055, .010), (-.070, .055, .050), (0, .055, .062), (.070, .055, .050), (.075, .055, .010)], 2), .011, 6)
            tube(WINE, [(-.045, .055, .058), (0, .055, .063), (.045, .055, .058)], .0155, 8)
            tube(WINE, curve([(-.125, -.10, .012), (-.105, -.10, .062), (0, -.10, .082), (.105, -.10, .062), (.125, -.10, .012)], 2), .026, 6, flat=.22)
            for s in (-1, 1):
                for y in (.055, -.10): 
                    with at(mv(s * (.077 if y > 0 else .127), y, .013), rot('X', 90)): lathe(BRASS, [(0, .020), (.006, .018), (.010, 0)], 8)

    group('Aegis_Ward_Glow', (0, .505 + c.y, 0))
    with at(*tilt), at(mv(c.x, c.y, .040)):
        P = lambda r, off=0.: [Vector((r * cos(pi / 2 + k * pi / 3 + off), r * sin(pi / 2 + k * pi / 3 + off))) for k in range(6)]
        hexo = lambda r, off=0.: [tuple(p) for p in P(r, off)]
        def ringline(m, r, w, h, off=0.):
            a, b = hexo(r, off), hexo(r - w, off)
            L = lambda q, z: [(x, y, z) for x, y in q]
            strip(m, L(a, 0), L(a, h)); strip(m, L(a, h), L(b, h)); strip(m, L(b, h), L(b, 0))
        plate(DEEP, hexo(.150), 0, .004, 0, False)
        ringline(RUNE, .143, .013, .011)
        ringline(DATA, .108, .008, .008, pi / 6)
        ringline(RUNE, .070, .009, .012)
        for p, q in zip(P(.066), P(.134)):
            plate(RUNE, trace([p, q], .0075), .003, .009, 0, False)
        for q in P(.101): plate(RUNE, disc(*q, .0135, 6, pi / 6), .003, .013, .003, False)
        for q, r in zip(P(.094, pi / 6), P(.094, pi / 6)[1:] + P(.094, pi / 6)[:1]): plate(DATA, disc(*((q + r) / 2 * .62), .006, 4), .003, .008, 0, False)
        with at(mv(0, 0, .005)): cutgem(hexo(.045), .026, .5, CYAN, False, None, RUNE)

    group('Aegis_Stand')
    slab(WOOD, rect(-.250, -.115, .250, .125, .040), 0, .024, .006)
    slab(WOOD, rect(-.215, -.085, .215, .095, .034), .024, .046, .008)
    with at(mv(0, .024, .0855)):
        plate(BRASS, rect(-.060, -.0, .060, .018, .004), -.002, .004, .002, False)
    for s in (-1, 1):               # brass claws under the flanks, a strut behind
        x = s * .165
        lathe(BRASS, [(.040, .026), (.052, .024), (.060, .014), (.128, .011)], 8, 0, x, -.004)
        tube(BRASS, curve([(x + s * .012, .222, .070), (x + s * .004, .176, .074), (x, .138, .046), (x, .124, -.004), (x, .150, -.050), (x + s * .010, .200, -.060)], 2), .0095, 6)
        ball(GOLD, x + s * .012, .228, .070, .0145, 8, 4)
    lathe(BRASS, [(.044, .052), (.052, .050), (.060, .040)], 12, 0, 0, .004)
    tube(BRASS, [(0, .040, -.088), (0, .200, -.060), (0, .330, -.052)], .0095, 6)


# ---------------------------------------------------------------- 6. belt grimoire
def grimoire():
    X, H, Z = .180, .500, .050     # half width, height, half thickness to the cover's inside
    Y0 = .085
    group('Grimoire_Book')
    with at(mv(0, Y0, 0)):
        cover = rect(-X, 0, X, H, .012)
        for ry in (0, 180):
            with at(rot('Y', ry)):
                f = 1 if ry == 0 else -1
                plate(HIDE, cover, Z, Z + .017, .005, True, .002)
                moulding(GOLD, rect(-X + .016, .016, X - .016, H - .016, .010), .006, Z + .0165, Z + .0205)
                moulding(HIDE2, rect(-X + .034, .034, X - .034, H - .034, .034), .016, Z + .0165, Z + .0235)
                R, w = .092, .024
                for cx, cy, a in ((-X, 0, 0), (X, 0, 90), (X, H, 180), (-X, H, 270)):     # crescent corners
                    arc = [(R * .98 - R * .80 * sin(t), R * .98 - R * .80 * cos(t)) for t in (radians(q) for q in range(0, 91, 15))]
                    arc = [(R + .012 - .078 * cos(radians(q)), R + .012 - .078 * sin(radians(q))) for q in range(0, 91, 15)]
                    poly = [(-.003, -.003), (R + .010, -.003), (R + .016, .010)] + arc[::-1][0:] + [(.010, R + .016), (-.003, R + .010)]
                    with at(mv(cx, cy, 0), rot('Z', a)):
                        plate(GOLD, poly, Z - .001, Z + .023, .004)
                        with at(mv(.026, .026, Z + .0225), rot('X', 90)): lathe(BRASS, [(0, .0095), (.004, .0080), (.008, 0)], 7)
                if f > 0:
                    for y in (.105, H - .105):
                        with at(mv(0, y, Z + .0165)): star(GOLD, 8, .036, .012, .009)
                        for s in (-1, 1):
                            with at(mv(s * .062, y, Z + .0165)): star(HIDE2, 4, .020, .007, .007)
                else:
                    with at(mv(0, H / 2, Z + .0165)):
                        with at(rot('Z', -35)): crescent(GOLD, .070, .010, 16)
                        with at(mv(.022, .030, 0)): star(GOLD, 8, .034, .011, .009)
        # Pages: hollow fore-edge, stripes running with the leaves.
        px = [(-X + .004, -Z), (X - .016, -Z), (X - .024, -Z * .5), (X - .027, 0), (X - .024, Z * .5), (X - .016, Z), (-X + .004, Z)]
        lo, hi = .012, H - .012
        uv = lambda q: [((p[0] + p[1]) * 2, p[2] / (2 * Z) + .5) for p in q]
        for (x0, z0), (x1, z1) in zip(px, px[1:]):
            q = [(x0, lo, z0), (x0, hi, z0), (x1, hi, z1), (x1, lo, z1)]
            if x0 > 0 and x1 > 0: face(PAGES, q, uv(q))
        for y, s in ((lo, 1), (hi, -1)):
            q = [(x, y, z) for x, z in px][::s]
            face(PAGES, q, uv(q))
        # Rounded spine with raised bands.
        E = Z + .015
        arc = [(-X + .010 - .046 * cos(radians(q)), E * sin(radians(q))) for q in range(-90, 91, 18)]
        rows = [[(x, y, z) for x, z in arc] for y in (0, H)]
        strip(HIDE, rows[0], rows[1], False)
        for y, s in ((0, 1), (H, -1)): face(HIDE, [(x, y, z) for x, z in arc][::s])
        for y in (.060, .155, .250, .345, .440):
            m = GOLD if y in (.060, .440) else HIDE2
            band = lambda k, y: [(-X + .010 + (x + X - .010) * (1 + k), y, z * (1 + k * .55)) for x, z in arc]
            q = [band(0, y - .011), band(.16, y - .006), band(.16, y + .006), band(0, y + .011)]
            for a, b in zip(q, q[1:]): strip(m, a, b, False)

    group('Grimoire_Clasp')
    cy = Y0 + H / 2
    with at(mv(0, cy, 0)):
        T = Z + .017
        path = [(.030, T + .003), (X - .002, T + .003), (X + .009, T - .006), (X + .009, -T + .006), (X - .002, -T - .003), (.030, -T - .003)]
        for hw, dz, m in ((.030, 0, HIDE2), (.0235, .0035, HIDE)):
            pass
        for y0, y1, k, m in ((-.030, .030, 0, HIDE2), (-.031, -.022, .003, GOLD), (.022, .031, .003, GOLD)):
            off = [(x + (k if i in (2, 3) else 0), z + (k if i < 2 else -k if i > 3 else 0)) for i, (x, z) in enumerate(path)]
            inn = [(x - (.012 if i in (2, 3) else 0), z - (.006 if i < 2 else -.006 if i > 3 else 0)) for i, (x, z) in enumerate(path)]
            a, b = [(x, y0, z) for x, z in off], [(x, y1, z) for x, z in off]
            c, d = [(x, y0, z) for x, z in inn], [(x, y1, z) for x, z in inn]
            strip(m, a, b, False); strip(m, b, d, False); strip(m, c, a, False)
            face(m, [a[0], b[0], d[0], c[0]]); face(m, [b[-1], a[-1], c[-1], d[-1]])
        with at(mv(X + .012, 0, 0), rot('Y', 90)): plate(GOLD, rect(-.026, -.038, .026, .038, .010), -.004, .005, .003)
        with at(mv(0, 0, T)):       # the lock: a moon holding the amber
            plate(GOLD, disc(0, 0, .076, 20), 0, .009, .004, False)
            plate(BRASS, disc(0, 0, .058, 20), .009, .012, .002, False)
            with at(mv(0, -.002, .010), rot('Z', -90)): crescent(GOLD, .068, .013, 16, .74, .40)
            for j in range(10):
                a = j * tau / 10 + .31
                with at(mv(.067 * cos(a), .067 * sin(a), .008), rot('X', 90)): lathe(GOLD, [(0, .0062), (.006, 0)], 6)
            with at(mv(.016, 0, .010)): plate(GOLD, disc(0, 0, .042, 12), 0, .010, .004, False)
    group('Grimoire_Amber_Glow')
    with at(mv(.016, cy, Z + .017 + .018)): cutgem(disc(0, 0, .034, 10), .018, .55, AMBER, False, None, AMB1)

    group('Grimoire_Ribbon')
    T = Y0 + H
    x = -.080
    path = [(T - .030, .012), (T + .010, .016), (T + .016, .040), (T + .010, .068), (T - .030, .0745), (T - .095, .0760)]
    for (y0, z0), (y1, z1) in zip(path, path[1:]):
        face(WINE, [(x - .015, y1, z1), (x + .015, y1, z1), (x + .015, y0, z0), (x - .015, y0, z0)])
    y, z = path[-1]
    face(WINE, [(x - .015, y - .034, z), (x, y - .016, z), (x, y, z), (x - .015, y, z)])
    face(WINE, [(x, y - .016, z), (x + .015, y - .034, z), (x + .015, y, z), (x, y, z)])
    x = .055                        # its tail, out of the foot of the pages
    q = [(Y0 + .02, .010), (Y0 - .010, .020), (Y0 - .022, .062), (Y0 - .042, .088), (Y0 - .056, .100)]
    for (y0, z0), (y1, z1) in zip(q, q[1:]): face(WINE, [(x - .013, y1, z1), (x + .013, y1, z1), (x + .013, y0, z0), (x - .013, y0, z0)])

    group('Grimoire_Chain')
    sx = -X - .036
    for y in (Y0 + .440, Y0 + .060):
        with at(mv(sx - .010, y, 0)): tube(GOLD, [(.016 * cos(a), .016 * sin(a), 0) for a in (j * tau / 10 for j in range(10))], .0048, 5, True)
    loop = curve([(sx - .022, Y0 + .434, 0), (sx - .060, Y0 + .395, .010), (sx - .088, Y0 + .300, .020), (sx - .092, Y0 + .200, .022), (sx - .068, Y0 + .100, .012), (sx - .022, Y0 + .054, 0)], 4)
    chain(GOLD, loop, .036, .0044, 8, 4)
    with at(mv(sx - .093, Y0 + .250, .022), rot('Z', 2)):      # belt hook riding the chain
        tube(BRASS, curve([(.006, .040, 0), (-.014, .030, 0), (-.020, 0, 0), (-.012, -.034, 0), (.008, -.040, 0), (.020, -.022, 0), (.016, .000, 0)], 2), lambda t: .0070 - .003 * t, 6)
        ball(GOLD, .008, .042, 0, .009, 7, 4)

    group('Grimoire_Stand')
    for sx_ in (-.150, .150):
        for sz in (-.075, .075): lathe(BRASS, [(0, .012), (.004, .018), (.012, .018), (.016, .012)], 10, 0, sx_, sz)
    slab(BRASS, rect(-.190, -.105, .190, .105, .030), .014, .032, .006)
    slab(NAVY, rect(-.165, -.080, .165, .080, .022), .032, .036, .002)
    for s in (-1, 1):
        for ry in (0, 180):         # jaws front and back, with a lip under the boards
            with at(rot('Y', ry), mv(s * .105, 0, 0)):
                plate(GOLD, [(-.026, .030), (.026, .030), (.020, .092), (.012, .118), (0, .134), (-.012, .118), (-.020, .092)], Z + .022, Z + .033, .004, True, .002)
                with at(mv(0, .076, Z + .033)): star(BRASS, 4, .018, .007, .005)
        with at(mv(s * .105, 0, 0)): slab(BRASS, rect(-.024, -Z - .026, .024, Z + .026, .004), .034, Y0 + .0005, .003)


ASSETS = [('staff_herbalist_root_v4', root_staff), ('staff_oracle_crescent_v4', oracle_staff), ('staff_hacker_sector_v4', sector_staff),
          ('wand_starlight_duo_v4', wand_duo), ('shield_aegis_buckler_v4', aegis), ('tome_belt_grimoire_v4', grimoire)]


# ---------------------------------------------------------------- export
def inside_out(bm):
    """Closed shells whose faces point inwards."""
    bad, seen = 0, set()
    for f in bm.faces:
        if f in seen: continue
        shell, todo = [], [f]
        seen.add(f)
        while todo:
            g = todo.pop()
            shell.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); todo.append(h)
        if all(len(e.link_faces) == 2 for g in shell for e in g.edges):
            o = shell[0].verts[0].co
            vol = sum((v[0].co - o).dot((v[i].co - o).cross(v[i + 1].co - o)) for g in shell for v in [g.verts[:]] for i in range(1, len(v) - 1))
            if vol < -1e-12: bad += 1
    return bad


def finish():
    objs = []
    for name, (pivot, faces) in groups.items():
        verts, polys, uvs, ids, slots = [], [], [], [], []
        for m, pts, uv in faces:
            if m not in slots: slots.append(m)
            polys.append(tuple(range(len(verts), len(verts) + len(pts))))
            verts += [bc(p - pivot) for p in pts]
            uvs += uv
            ids.append(slots.index(m))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        for m in slots: me.materials.append(materials[m])
        me.polygons.foreach_set('material_index', ids)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for p in uvs for c in p])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        bad = inside_out(bm)
        if bad: print('INSIDE OUT', name, bad)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.set_sharp_from_angle(angle=radians(36))
        me.update()
        o = bpy.data.objects.new(name, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    groups.clear()
    return objs


def build(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint()
    for name, make in ASSETS:
        if only and only not in name: continue
        rng.seed(name)
        make()
        objs = finish()
        bpy.context.view_layer.update()
        tris = sum(len(o.data.polygons) for o in objs)
        P = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        lo, hi = [[f(p[k] for p in P) for k in range(3)] for f in (min, max)]
        print(f'BUILT {name}: {tris} tris, w{hi[0]-lo[0]:.3f} h{hi[2]-lo[2]:.3f} d{hi[1]-lo[1]:.3f} floor {lo[2]:.4f}', [(o.name, len(o.data.polygons)) for o in objs])
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True,
                                  export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
                                  export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
        for o in objs: bpy.data.objects.remove(o, do_unlink=True)
        if not BUDGET[0] <= tris <= BUDGET[1]: print('OVER BUDGET', name, tris)


# ---------------------------------------------------------------- proof
def flat_material(name, col, rough, metal=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    return m


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if not any(d.use for d in prefs.devices): raise RuntimeError('no OPTIX device')
        sc.cycles.device = 'GPU'
        sc.cycles.denoiser = 'OPTIX'
    except Exception as e:
        print('CPU fallback:', e)
        sc.cycles.device = 'CPU'
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .28, .62, 1)
    bg.inputs[1].default_value = .55
    ng = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    src, glare, out = [ng.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput')]
    for k, v in [('Type', 'Fog Glow'), ('Quality', 'High'), ('Threshold', 1.5), ('Strength', .20), ('Size', .4)]:
        if glare.inputs.get(k): glare.inputs[k].default_value = v
    ng.links.new(src.outputs[0], glare.inputs[0])
    ng.links.new(glare.outputs[0], out.inputs[0])
    sc.compositing_node_group = ng
    prof = [(9, 0), (-1.4, 0)] + [(-1.4 - 1.2 * sin(a), 1.2 - 1.2 * cos(a)) for a in (radians(9 * j) for j in range(1, 11))] + [(-2.6, 9)]
    vs = [bc((x, y, z)) for z, y in prof for x in (-14, 14)]
    me = bpy.data.meshes.new('Cyc')
    me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.shade_smooth()
    me.materials.append(flat_material('Cyc', (.050, .040, .105), .55))
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyc', me))
    return sc


def lamp(pos, target, power, col, size):
    data = bpy.data.lights.new('Studio', 'AREA')
    data.energy, data.color, data.shape, data.size = power, col, 'DISK', size
    o = bpy.data.objects.new('Studio', data)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def place(name, x, y, z, yaw):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    mat = mv(x, -z, y) @ rot('Z', yaw)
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


WARM, SOFT, COOL = (1, .70, .42), (.76, .68, 1), (.36, .55, 1)
# name, x, height of the proof-only plinth, z, yaw, plinth radius. All at one scale.
LINEUP = [('staff_herbalist_root_v4', -1.86, 0, 0, 0, 0), ('staff_oracle_crescent_v4', -1.20, 0, 0, 0, 0), ('staff_hacker_sector_v4', -.54, 0, 0, 0, 0),
          ('shield_aegis_buckler_v4', .30, .72, .10, 8, .40), ('wand_starlight_duo_v4', 1.17, 1.02, .10, 0, .40), ('tome_belt_grimoire_v4', 1.95, .72, .10, -10, .36)]


def plinth(x, h, z, r):
    me = bpy.data.meshes.new('Plinth')
    prof = [(0, r * 1.04), (.03, r * 1.04), (.05, r), (h - .04, r), (h - .012, r * 1.03), (h, r * 1.02)]
    n = 48
    vs = [bc((x + q * sin(j * tau / n), y, z + q * .72 * cos(j * tau / n))) for y, q in prof for j in range(n)]
    fs = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(prof) - 1) for j in range(n)]
    me.from_pydata(vs, [], fs + [tuple(range(len(vs) - n, len(vs)))])
    me.shade_smooth()
    me.set_sharp_from_angle(angle=radians(30))
    me.materials.append(flat_material('Plinth', (.085, .068, .17), .6))
    bpy.context.collection.objects.link(bpy.data.objects.new('Plinth', me))


def sheet():
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc = studio()
    for name, x, y, z, yaw, r in LINEUP:
        place(name, x, y, z, yaw)
        if y: plinth(x, y, z, r)
    lamp((-3.6, 4.2, 4.8), (-.3, 1.1, 0), 330, WARM, 1.8)
    lamp((3.6, 2.8, 5.0), (.6, 1.0, 0), 150, SOFT, 2.6)
    lamp((-3.4, 3.4, -1.0), (-1.0, 1.3, 0), 150, COOL, 1.2)
    lamp((3.8, 3.4, -1.0), (1.0, 1.1, 0), 170, COOL, 1.2)
    shoot(sc, SHEET, (.02, 1.42, 9.4), (.02, 1.10, 0), 76, 1600, 900, .45)


def qa(folder, only=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    # tag, aim height, frame height
    views = {'staff': [('full', 1.05, 2.4), ('head', 1.80, .85), ('mid', 1.05, .8), ('foot', .25, .75)], 'wand': [('front', .27, .72)], 'shield': [('front', .48, 1.1)], 'tome': [('front', .32, .78)]}
    for name, _ in ASSETS:
        if only and only not in name: continue
        for tag, y, h in views[name.split('_')[0]]:
            for side, yaw in (('a', 18), ('b', 200)):
                if side == 'b' and tag in ('mid', 'foot'): continue
                sc = studio()
                place(name, 0, 0, 0, yaw)
                k = max(h, .8)
                lamp((-1.6 * k, y + 1.5 * k, 2 * k), (0, y, 0), 85 * k * k, WARM, .8 * k)
                lamp((1.8 * k, y + .6 * k, 2 * k), (0, y, 0), 32 * k * k, SOFT, 1.2 * k)
                lamp((1.3 * k, y + 1.4 * k, -1.2), (0, y, 0), 45 * k * k, COOL, .6 * k)
                shoot(sc, folder / f'{name}_{tag}_{side}.png', (0, y + .30 * h, 4 * h), (0, y, 0), 135, 900, 900, .35)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    only = next((a[5:] for a in args if a.startswith('only=')), None)
    words = [a for a in args if not a.startswith('only=')]
    if not words or 'build' in words: build(only)
    if not words or 'sheet' in words: sheet()
    for a in words:
        if a.startswith('qa='): qa(a[3:], only)
