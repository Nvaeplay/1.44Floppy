"""Waterfront, boats and Waystone Cove (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_cove_pack.py -- [build] [sheet] [close=DIR] [only=NAME,NAME]

With no words after `--` it builds everything and renders the sheet. `close=DIR` saves one
review plate per asset, plus a plate where any inside-out face shows red.
All coordinates are Godot metres, Y up, front facing +Z. The rowboat is the exception: its
bow points down -Z, which is "forward" for a Godot node that has to move.
Only the final mesh conversion changes axes.
"""
import bpy, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, atan2, radians, sqrt, hypot
from mathutils import Matrix, Vector
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/cove'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_12_cove.png'
BUDGET = (700, 12000)

# name: (texture, tint, metal, rough, emission, metres per tile)
PAINT = {
    'Timber':     ('plank_wood', 'ffffff', 0, .72, 0, 1.4),
    'Walnut':     ('plank_wood', 'b09a9c', 0, .74, 0, 1.4),
    'Driftwood':  ('bark_wood', 'ffffff', 0, .86, 0, 1.1),
    'Ashlar':     ('trim_stone', 'ffffff', 0, .74, 0, 1.3),
    'Porphyry':   ('amethyst_stone', 'ffffff', 0, .80, 0, 1.1),
    'Cobble':     ('mossy_cobble', 'ffffff', 0, .86, 0, 1.2),
    'Slate':      ('slate_roof', 'ffffff', .05, .55, 0, .9),
    'Mortar':     (None, '2c2346', 0, .95, 0, 1),
    'Silt':       (None, '4a3a5c', 0, .92, 0, 1),
    'Wrought':    (None, '3a4454', .70, .42, 0, 1),
    'Orichalcum': (None, 'ffb335', .68, .33, .22, 1),
    'Brass':      (None, 'd98a2b', .75, .30, .10, 1),
    'Rope':       (None, 'd8b283', 0, .92, 0, 1),
    'Moss':       (None, '5f8a45', 0, .95, 0, 1),
    'MossDeep':   (None, '3f6b46', 0, .95, 0, 1),
    'Honey':      (None, 'ffb040', 0, .32, 2.6, 1),
    'Runelight':  (None, '43e6ff', .10, .25, 2.2, 1),
    'Aqua':       (None, '35c9cf', .05, .10, .55, 1),
    'AquaDeep':   (None, '1b86a8', .05, .12, .35, 1),
    'Iolite':     (None, 'a56bff', .10, .22, .85, 1),
    'IoliteDeep': (None, '6a38c8', .10, .25, .45, 1),
    'Water':      (None, '2a9fc4', 0, .12, .30, 1),
}
(TIMBER, WALNUT, DRIFT, ASHLAR, PORPH, COBBLE, SLATE, MORTAR, SILT, IRON, GOLD, BRASS, ROPE,
 MOSS, MOSS2, AMBER, RUNE, AQUA, AQUA2, IOL, IOL2, WATER) = PAINT
WOODS = (TIMBER, WALNUT)

# Levels baked into the province paintings: per-channel gain, then pull toward grey.
GRADE = {
    'plank_wood': ((1.95, 1.62, 1.22), 0),
    'bark_wood': ((1.35, 1.45, 1.35), .25),
    'trim_stone': ((1.14, 1.10, .98), .42),
    'amethyst_stone': ((1.10, 1.12, 1.08), .05),
    'mossy_cobble': ((1.15, 1.18, 1.12), .15),
    'slate_roof': ((1.05, 1.35, 1.25), .12),
}
# One board of the plank painting, and one carved block of the trim painting, in tile units.
BOARDS = [(a / 300, b / 300) for a, b in [(5, 45), (57, 97), (107, 145), (157, 195), (206, 245), (259, 295)]]
BLOCKS = [(a / 300, 1 - d / 300, b / 300, 1 - c / 300) for a, b, c, d in
          [(10, 99, 6, 68), (110, 199, 6, 68), (47, 151, 80, 143), (162, 245, 80, 143),
           (72, 152, 156, 217), (164, 282, 156, 217), (10, 91, 232, 294), (105, 203, 232, 294)]]

rng = random.Random(1444)
mats = {}
parts = {}                    # name -> (pivot, faces)
XF = [Matrix.Identity(4)]
sid = [0]                     # every smooth surface gets its own welding group


def V(*p):
    return Vector(p)


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- materials

def tex_pair(tex):
    """The graded province albedo, and a half-size relief map read off it."""
    done = bpy.data.images.get(tex + '_albedo')
    if done:
        return done, bpy.data.images[tex + '_relief']
    src = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
    w, h = src.size
    px = np.array(src.pixels[:], dtype='f').reshape(h, w, 4)
    gain, grey = GRADE[tex]
    e = px[:, :, :3].mean(2) ** .55
    lum = px[:, :, :3].mean(2, keepdims=True)
    px[:, :, :3] = np.clip((px[:, :, :3] * (1 - grey) + lum * grey) * np.array(gain, dtype='f'), 0, 1)
    albedo = bpy.data.images.new(tex + '_albedo', w, h, alpha=False)
    albedo.pixels.foreach_set(px.ravel())
    albedo.pack()
    e = e.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
    v = np.stack([*(1.5 * (np.roll(e, 1, k) - np.roll(e, -1, k)) for k in (1, 0)), np.ones_like(e)], axis=2)
    nm = np.ones((h // 2, w // 2, 4), dtype='f')
    nm[:, :, :3] = .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
    relief = bpy.data.images.new(tex + '_relief', w // 2, h // 2, alpha=False)
    relief.colorspace_settings.name = 'Non-Color'
    relief.pixels.foreach_set(nm.ravel())
    relief.pack()
    return albedo, relief


def paint():
    mats.clear()
    for name, (tex, color, metal, rough, emit, _) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_backface_culling = True
        nt = m.node_tree
        p = next(v for v in nt.nodes if v.type == 'BSDF_PRINCIPLED')
        rgb = srgb(color)
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if emit:
            p.inputs['Emission Color'].default_value = rgb
        if tex:
            albedo, relief = tex_pair(tex)
            a = nt.nodes.new('ShaderNodeTexImage')
            a.image = albedo
            out = a.outputs[0]
            if color != 'ffffff':        # exported as baseColorFactor, so the image is shared
                mix = nt.nodes.new('ShaderNodeMix')
                mix.data_type = 'RGBA'
                mix.blend_type = 'MULTIPLY'
                mix.inputs[0].default_value = 1
                cols = [s for s in mix.inputs if s.type == 'RGBA']
                nt.links.new(out, cols[0])
                cols[1].default_value = rgb
                out = next(s for s in mix.outputs if s.type == 'RGBA')
            nt.links.new(out, p.inputs['Base Color'])
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = relief
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(t.outputs[0], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], p.inputs['Normal'])
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Everything built inside is moved. Degrees, applied Z, then X, then Y."""
    XF.append(XF[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
              @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z') @ Matrix.Scale(s, 4))
    try:
        yield
    finally:
        XF.pop()


def part(name, pivot=(0, 0, 0)):
    """Start a mesh node. Moving pieces get their own pivot so the game can spin or swing them."""
    global batch
    batch = parts.setdefault(name, (Vector(pivot), []))[1]


def face(m, pts, uv=None, out=None, smooth=0):
    """One polygon, counter-clockwise from outside. `out` turns it to face that way instead."""
    pts = [Vector(p) for p in pts]
    if uv is None:
        n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
        ax = max(range(3), key=lambda j: abs(n[j]))
        t = PAINT[m][5]
        uv = [((p.z if ax == 0 else p.x) / t, (-p.z if ax == 1 else p.y) / t) for p in pts]
    keep = [i for i in range(len(pts)) if (pts[i] - pts[i - 1]).length > 1e-5]
    if len(keep) < 3:
        return
    pts, uv = [pts[i] for i in keep], [uv[i] for i in keep]
    n = sum((a.cross(b) for a, b in zip(pts, pts[1:] + pts[:1])), Vector())
    if n.length < 1e-9:
        return
    if out is not None and n.dot(Vector(out)) < 0:
        pts, uv = pts[::-1], uv[::-1]
    batch.append((m, [XF[-1] @ p for p in pts], uv, smooth))


def new_sid():
    sid[0] += 1
    return sid[0]


def frame(path, i, up, closed):
    n = len(path)
    a = path[(i - 1) % n] if closed or i else path[0]
    b = path[(i + 1) % n] if closed or i < n - 1 else path[-1]
    t = (b - a).normalized()
    s = Vector(up).cross(t)
    s = s.normalized() if s.length > 1e-4 else t.orthogonal().normalized()
    return s, t.cross(s)


def sweep(m, path, size, up=(0, 1, 0), bev=0, n=0, closed=False, caps=True, smooth=False, board=None):
    """Push a rectangle (or an n-gon when n is set) along a path. size: (w, h) or one pair per point."""
    path = [Vector(p) for p in path]
    sizes = size if isinstance(size, list) else [size] * len(path)
    rows = []
    for i, (p, (w, h)) in enumerate(zip(path, sizes)):
        s, u = frame(path, i, up, closed)
        a, b = w / 2, h / 2
        if n:
            sec = [(a * cos(tau * k / n), b * sin(tau * k / n)) for k in range(n)]
        elif bev:
            c = min(bev, a * .8, b * .8)
            sec = [(-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c), (-a, -b + c)]
        else:
            sec = [(-a, -b), (a, -b), (a, b), (-a, b)]
        rows.append([p + s * x + u * y for x, y in sec])
    k = len(rows[0])
    tile = PAINT[m][5]
    edge = [(rows[0][(j + 1) % k] - rows[0][j]).length for j in range(k)]
    lo, hi = BOARDS[board % 6] if board is not None else rng.choice(BOARDS)
    v0 = rng.random()
    v = [v0]
    pairs = list(zip(range(len(rows)), range(1, len(rows)))) + ([(len(rows) - 1, 0)] if closed else [])
    for i, j in pairs:
        v.append(v[-1] + (path[j] - path[i]).length / tile)
    group = new_sid() if smooth else 0
    run = 0
    for j in range(k):
        if m in WOODS:
            narrow = bev and not n and j % 2
            u0, u1 = (hi - .012, hi) if narrow else (lo, hi)
        else:
            u0, u1 = run / tile, (run + edge[j]) / tile
        run += edge[j]
        for q, (a, b) in enumerate(pairs):
            face(m, [rows[a][j], rows[a][(j + 1) % k], rows[b][(j + 1) % k], rows[b][j]],
                 [(u0, v[q]), (u1, v[q]), (u1, v[q + 1]), (u0, v[q + 1])], smooth=group)
    if caps and not closed:
        for row, rev in ((rows[0], True), (rows[-1], False)):
            c = sum(row, Vector()) / k
            flat = [((p - c).dot(row[1] - row[0]) / max(edge[0], 1e-4), (p - c).dot(row[-1] - row[0]) / max(edge[-1], 1e-4)) for p in row]
            uv = [(lo + (hi - lo) * .5 + x * .05, v0 + y * .05) for x, y in flat] if m in WOODS else None
            face(m, row[::-1] if rev else row, (uv[::-1] if rev else uv) if uv else None)


def beam(m, p, q, w, h, bev=.012, up=(0, 1, 0), **kw):
    sweep(m, [p, q], (w, h), up, bev, **kw)


def rod(m, p, q, r, n=5, **kw):
    d = Vector(q) - Vector(p)
    sweep(m, [p, q], (2 * r, 2 * r), (0, 0, 1) if abs(d.y) > .7 * d.length else (0, 1, 0), n=n, **kw)


def tube(m, path, r, n=5, up=(0, 1, 0), closed=False, **kw):
    sweep(m, path, (2 * r, 2 * r), up, n=n, closed=closed, **kw)


def hoop(m, r, y, w, h, n=16, turn=0, x=0, z=0):
    """A flat strap bent into a level ring; r is its centre line."""
    sweep(m, ring(r, y, n, turn, x, z), (w, h), closed=True)


def ring(r, y, n, turn=0, x=0, z=0):
    return [V(x + r * sin(tau * k / n + turn), y, z + r * cos(tau * k / n + turn)) for k in range(n)]


def lathe(m, prof, n=8, turn=0, smooth=False, caps=True, boards=False):
    """Turn a list of (y, r) around the Y axis. Climb for an outside surface, descend for an inside one."""
    rows = [ring(r, y, n, turn) for y, r in prof]
    tile = PAINT[m][5]
    rmax = max(r for _, r in prof)
    around = max(1, round(tau * rmax / tile))
    group = new_sid() if smooth else 0
    v = 0
    picks = [rng.choice(BOARDS) for _ in range(n)]
    for (a, b), (pa, pb) in zip(zip(rows, rows[1:]), zip(prof, prof[1:])):
        w = v + hypot(pb[0] - pa[0], pb[1] - pa[1]) / tile
        for k in range(n):
            j = (k + 1) % n
            u0, u1 = picks[k] if boards else (around * k / n, around * (k + 1) / n)
            face(m, [a[k], a[j], b[j], b[k]], [(u0, v), (u1, v), (u1, w), (u0, w)], smooth=group)
        v = w
    if caps:
        if prof[0][1] > 1e-4:
            face(m, rows[0][::-1])
        if prof[-1][1] > 1e-4:
            face(m, rows[-1])


def box(m, x, y, z, w, h, d, bev=0, block=False):
    """Standing on y, centred on x and z. bev softens the top and bottom edges."""
    def rect(v, i):
        a, b = w / 2 - i, d / 2 - i
        return [V(x - a, v, z + b), V(x + a, v, z + b), V(x + a, v, z - b), V(x - a, v, z - b)]
    rows = [rect(y, 0), rect(y + h, 0)] if not bev else [rect(y, bev), rect(y + bev, 0), rect(y + h - bev, 0), rect(y + h, bev)]
    u0, v0, u1, v1 = rng.choice(BLOCKS)
    n = len(rows)
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        va, vb = [v0 + (v1 - v0) * k / (n - 1) for k in (i, i + 1)] if n == 2 else [[v0 - .015, v0 + .02, v1 - .02, v1 + .015][k] for k in (i, i + 1)]
        for k in range(4):
            j = (k + 1) % 4
            face(m, [a[k], a[j], b[j], b[k]], [(u0, va), (u1, va), (u1, vb), (u0, vb)] if block else None)
    face(m, rows[0][::-1])
    face(m, rows[-1], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)] if block else None)


def stone(m, corners, out, d=.03, bev=.022):
    """One dressed block of a wall: four corners lying on the wall, pushed out by d with soft edges."""
    out = Vector(out).normalized()
    p = [Vector(c) for c in corners]
    c = sum(p, Vector()) / 4
    q = []
    for v in p:
        e = c - v
        q.append(v + e.normalized() * bev * 1.4 + out * (d + rng.uniform(-.006, .008)))
    if m == ASHLAR:
        u0, v0, u1, v1 = rng.choice(BLOCKS)
    else:
        u0, v0 = rng.random(), rng.random()
        u1, v1 = u0 + (p[1] - p[0]).length / PAINT[m][5], v0 + (p[3] - p[0]).length / PAINT[m][5]
    g = .018
    outer = [(u0 - g, v0 - g), (u1 + g, v0 - g), (u1 + g, v1 + g), (u0 - g, v1 + g)]
    inner = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    face(m, q, inner, out)
    for i in range(4):
        j = (i + 1) % 4
        mid = (p[i] + p[j]) / 2
        face(m, [p[i], p[j], q[j], q[i]], [outer[i], outer[j], inner[j], inner[i]], (mid - c).normalized() + out * .3)


def masonry(r, y, h, n, turn, d=.035, pick=.28):
    """A ring of blocks. r is (radius at the foot, radius at the head)."""
    lo, hi = ring(r[0], y, n, turn), ring(r[1], y + h, n, turn)
    for k in range(n):
        j = (k + 1) % n
        a = turn + tau * (k + .5) / n
        stone(PORPH if rng.random() < pick else ASHLAR, [lo[k], lo[j], hi[j], hi[k]], (sin(a), .06, cos(a)), d)


def rock(x, z, r, h, m=COBBLE, moss=True, y=0, n=7):
    """A squat boulder with a mossy crown."""
    a0 = rng.random() * tau
    dx, dz = rng.uniform(-.15, .15) * r, rng.uniform(-.15, .15) * r
    rows = []
    for t, s in [(0, 1), (.38, 1.02), (.78, .72)]:
        rows.append([V(x + dx * t + r * s * rng.uniform(.84, 1) * sin(a0 + tau * k / n),
                       y + h * (t + (rng.uniform(-.06, .06) if t else 0)),
                       z + dz * t + r * s * rng.uniform(.84, 1) * cos(a0 + tau * k / n)) for k in range(n)])
    top = V(x + dx, y + h, z + dz)
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            j = (k + 1) % n
            face(m, [a[k], a[j], b[j], b[k]])
    for k in range(n):
        face(MOSS if moss and k % 4 else MOSS2 if moss else m, [rows[-1][k], rows[-1][(k + 1) % n], top])
    face(m, rows[0][::-1])


def moss(x, y, z, r, h=.03, n=6, stretch=1):
    """A flat cushion of moss sitting on something."""
    a0 = rng.random() * tau
    lo = [V(x + stretch * r * rng.uniform(.75, 1.1) * sin(a0 + tau * k / n), y, z + r * rng.uniform(.75, 1.1) * cos(a0 + tau * k / n)) for k in range(n)]
    c = V(x, y + h, z)
    hi = [c + (p - V(x, y, z)) * .55 for p in lo]
    m = rng.choice((MOSS, MOSS, MOSS2))
    for k in range(n):
        j = (k + 1) % n
        face(m, [lo[k], lo[j], hi[j], hi[k]])
    face(m, hi)


def drip(x, y, z, l, w=.07):
    """Moss hanging down the front of an edge, facing +Z."""
    m = rng.choice((MOSS, MOSS2))
    face(m, [(x - w / 2, y, z), (x + w * .1, y - l, z + .008), (x + w / 2, y, z)], out=(0, 0, 1))
    face(m, [(x - w / 2, y, z), (x + w / 2, y, z), (x + w * .1, y - l, z + .008)], out=(0, .3, -1))


def shard(x, y, z, h, r, tilt=0, yaw=0, cool=True, n=6):
    a, b = (AQUA, AQUA2) if cool else (IOL, IOL2)
    with at(x, y, z, rx=tilt, ry=yaw):
        lo, mid, tip = ring(r * .62, 0, n), ring(r, h * .66, n), V(r * .2, h, 0)
        for k in range(n):
            j = (k + 1) % n
            m = b if k % 2 else a
            face(m, [lo[k], lo[j], mid[j], mid[k]])
            face(a if k % 2 else b, [mid[k], mid[j], tip])


def cluster(x, y, z, h, cool=True, n=5, both=False):
    shard(x, y, z, h, h * .16, 4, rng.uniform(0, 360), cool)
    for k in range(n - 1):
        a = 360 * (k + rng.uniform(-.2, .2)) / (n - 1)
        l = h * rng.uniform(.42, .74)
        d = h * .13
        shard(x + d * sin(radians(a)), y, z + d * cos(radians(a)), l, l * .19, rng.uniform(20, 38), a, cool != (both and k % 2 == 0), 5)


GLYPHS = [[(0, 0, 0, 2), (0, 2, 1, 1.4), (1, 1.4, 0, .9)], [(0, 0, .5, 2), (.5, 2, 1, 0), (.25, .9, .75, .9)],
          [(.5, 0, .5, 2), (0, 1.5, .5, .9), (1, 1.5, .5, .9)], [(0, 2, 1, 1.3), (1, 1.3, 0, .7), (0, .7, 1, 0)],
          [(0, 0, 0, 2), (1, 0, 1, 2), (0, 1.3, 1, .7)], [(.5, 0, .5, .8), (.5, .8, 0, 1.4), (0, 1.4, .5, 2), (.5, 2, 1, 1.4), (1, 1.4, .5, .8)],
          [(0, 1.6, .5, 1), (.5, 1, 1, 1.6), (0, .9, .5, .3), (.5, .3, 1, .9)]]


def glyph(i, o, right, up, s, m=RUNE):
    """An angular water-rune, two units tall, centred on o and laid on the surface of right x up."""
    o, right, up = Vector(o), Vector(right).normalized(), Vector(up).normalized()
    out = right.cross(up)
    for x0, y0, x1, y1 in GLYPHS[i % len(GLYPHS)]:
        a = o + (right * (x0 - .5) * .72 + up * (y0 - 1) * .5) * s
        b = o + (right * (x1 - .5) * .72 + up * (y1 - 1) * .5) * s
        d = (b - a).normalized()
        w = out.cross(d) * s * .075
        a, b = a - d * s * .04, b + d * s * .04
        face(m, [a - w, b - w, b + w, a + w], out=out)


def moon(m, r, thick, n=12, gap=40, shift=.42):
    """A faceted crescent in the XY plane, horns up, centred on its outer circle."""
    g = radians(gap)
    hx, hy = sin(g) * r, cos(g) * r
    c = shift * r
    ri, f0 = hypot(hx, hy - c), atan2(hx, hy - c)
    row = []
    for k in range(n + 1):
        t = k / n
        a, f = g + (tau - 2 * g) * t, f0 + (tau - 2 * f0) * t
        o, i = V(r * sin(a), r * cos(a), 0), V(ri * sin(f), c + ri * cos(f), 0)
        mid = o.lerp(i, .5)
        z = thick * min(1, (o - i).length / (r * .3))
        row.append((o, mid + V(0, 0, z), i, mid - V(0, 0, z)))
    for p, q in zip(row, row[1:]):
        for j, front in ((0, 1), (1, 1), (2, -1), (3, -1)):
            face(m, [p[j], p[(j + 1) % 4], q[(j + 1) % 4], q[j]], out=(0, 0, front))


def ball(m, r, n=10, k=6, smooth=True):
    lathe(m, [(-r * cos(pi * i / k), r * sin(pi * i / k)) for i in range(k + 1)], n, smooth=smooth, caps=False)


def lantern(s=1, n=6):
    """Hangs from the origin, 0.62 m long at s=1."""
    with at(s=s):
        tube(IRON, [V(.045 * sin(a), -.045 + .045 * cos(a), 0) for a in [tau * k / 6 for k in range(6)]], .011, 3, (0, 0, 1), True)
        lathe(IRON, [(-.24, .20), (-.215, .205), (-.13, .075), (-.09, .03)], n)
        lathe(GOLD, [(-.262, .165), (-.24, .165)], n)
        lathe(AMBER, [(-.52, .115), (-.26, .155)], n, caps=False)
        lathe(IRON, [(-.62, .02), (-.565, .13), (-.52, .14)], n)
        for a, b in zip(ring(.122, -.52, n), ring(.162, -.255, n)):
            beam(IRON, a, b, .02, .02, 0, up=V(a.x, 0, a.z), caps=False)


def pointed(w, h, spring, n=5):
    """Outline of a gothic arch from the right foot, over the point, to the left foot."""
    side = [V(w / 2 * cos(t * pi / 2) ** .8, spring + (h - spring) * sin(t * pi / 2) ** 1.25, 0) for t in [k / n for k in range(n)]]
    return [V(w / 2, 0, 0)] + side + [V(0, h, 0)] + [V(-p.x, p.y, 0) for p in side[::-1]] + [V(-w / 2, 0, 0)]


def window(w, h, glow=AMBER, trim=ASHLAR):
    """A lit lancet standing on the origin, facing +Z."""
    o = pointed(w, h, h * .55, 4)
    face(glow, [p + V(0, 0, .012) for p in o], out=(0, 0, 1))
    sweep(trim, [p * 1 + V(0, 0, .03) for p in o], (.09, .06), (0, 0, 1))
    box(trim, 0, -.07, .045, w + .2, .07, .13, .012)
    beam(IRON, (0, 0, .03), (0, h, .03), .02, .02, 0, up=(0, 0, 1), caps=False)
    beam(IRON, (-w / 2, h * .5, .03), (w / 2, h * .5, .03), .02, .02, 0, caps=False)


# ---------------------------------------------------------------- 1. rowboat

def rowboat():
    def beam_at(t):
        return .675 * (1 - .36 * ((.42 - t) / .42) ** 2 if t < .42 else .035 + .965 * (1 - ((t - .42) / .58) ** 2.3))

    def keel(t):
        return .055 + (.17 * ((t - .55) / .45) ** 2 if t > .55 else 0) + (.05 * ((.3 - t) / .3) ** 2 if t < .3 else 0)

    def sheer(t):
        return .45 + (.25 * ((t - .4) / .6) ** 2 if t > .4 else .09 * ((.4 - t) / .4) ** 2)

    def skin(t, u, side, off=0.):
        """Hull surface: t runs stern to bow, u keel to gunwale."""
        def raw(t, u):
            e = 1.4
            return V(beam_at(t) * sin(u * e) / sin(e), keel(t) + (sheer(t) - keel(t)) * (1 - cos(u * e)) / (1 - cos(e)),
                     -1.6 + 2.98 * t + .2 * u * t ** 5)
        p = raw(t, u)
        if off:
            d = raw(t, min(1, u + .02)) - raw(t, max(0, u - .02))
            p += V(d.y, -d.x, 0).normalized() * off
        return V(p.x * side, p.y, p.z)

    T = [k / 13 for k in range(14)]
    N = 5
    with at(ry=180):
        part('Rowboat_Hull')
        for s in (-1, 1):
            for j in range(N):
                lo, hi = BOARDS[(j * 2 + (s > 0)) % 6]
                v0 = rng.random()
                for a, b in zip(T, T[1:]):
                    u0, u1 = j / N, (j + 1) / N
                    va, vb = v0 + a * 2.1, v0 + b * 2.1
                    out = V(s, -.4, 0)
                    face(TIMBER if j == N - 1 else WALNUT, [skin(a, u0, s, .024), skin(b, u0, s, .024), skin(b, u1, s, .002), skin(a, u1, s, .002)],
                         [(lo, va), (lo, vb), (hi, vb), (hi, va)], out)
                    if j:
                        face(WALNUT, [skin(a, u0, s, .002), skin(b, u0, s, .002), skin(b, u0, s, .024), skin(a, u0, s, .024)],
                             [(lo, va), (lo, vb), (lo + .02, vb), (lo + .02, va)], (0, -1, 0))
                    face(WALNUT, [skin(a, u0, s, -.02), skin(b, u0, s, -.02), skin(b, u1, s, -.02), skin(a, u1, s, -.02)],
                         [(lo, va), (lo, vb), (hi, vb), (hi, va)], (-s, .4, 0))
            sweep(TIMBER, [skin(t, 1, s) + V(0, .012, 0) for t in T], (.075, .055), bev=.014)
            for k in range(5):                       # water-runes along the top strake
                t = .26 + .115 * k
                o = skin(t, .895, s, .019)
                r = (skin(t + .02, .9, s) - skin(t - .02, .9, s)) * -s
                glyph(k + (s > 0) * 2, o, r, skin(t, 1, s, .002) - skin(t, .8, s, .024), .072)
            for t in (.40,):                         # oarlocks
                p = skin(t, 1, s) + V(0, .04, 0)
                box(IRON, p.x, p.y - .005, p.z, .07, .025, .15)
                tube(IRON, [p + V(0, .1 - .055 * cos(a), .055 * sin(a)) for a in [-2.3 + 4.6 * k / 6 for k in range(7)]], .012, 4, (1, 0, 0))
                rod(IRON, p, p + V(0, .05, 0), .014, 4)
        # keel and stem in one bent timber
        spine = [V(0, keel(t) - .02, skin(t, 0, 1).z) for t in T[::2]] + [skin(1, u, 1) * 1 for u in (.0, .35, .7, 1)]
        for p in spine:
            p.x = 0
        spine = spine[:-4] + [p + V(0, 0, .025) for p in spine[-4:]] + [V(0, .755, 1.655), V(0, .80, 1.67)]
        sweep(TIMBER, spine, (.075, .085), (1, 0, 0), .014)
        # transom
        rim = [skin(0, u / 6, -1) for u in range(6, 0, -1)] + [skin(0, u / 6, 1) for u in range(7)]
        top = [V(x, sheer(0) + .07 * (1 - (x / .43) ** 2) ** .7, rim[0].z) for x in (.32, .16, 0, -.16, -.32)]
        for z, d in ((-.03, -1), (.025, 1)):
            face(TIMBER, [p + V(0, 0, z) for p in rim + top], [((p.y + .05) / .62, p.x / 1.1) for p in rim + top], (0, 0, d))
        sweep(WALNUT, [p + V(0, 0, -.012) for p in rim + top], (.05, .07), (0, 0, 1), closed=True)
        with at(0, .36, -1.635, ry=180):
            moon(GOLD, .085, .018, 10)
        # frames and floor
        part('Rowboat_Fittings')
        for t in (.12, .29, .46, .63, .79):
            arc = [skin(t, u / 5, -1, -.035) for u in range(5, 0, -1)] + [skin(t, u / 5, 1, -.035) for u in range(6)]
            sweep(TIMBER, arc, (.036, .055), (0, 0, 1), caps=False)
        for k in range(5):
            x = (k - 2) * .125
            l = .1 * abs(k - 2)
            beam(TIMBER, (x, .13 + .008 * abs(k - 2), -1.38 + l), (x, .13 + .008 * abs(k - 2), .82 - 1.6 * l), .112, .022, 0, board=k)

        def half(t, y):
            u = 0
            while u < 1 and skin(t, u, 1).y < y:
                u += .02
            return skin(t, u, 1, -.02).x
        for t, y in ((.17, .375), (.44, .36), (.70, .385)):
            z = skin(t, .8, 1).z
            for k in (-1, 0, 1):
                w = half(t + k * .031, y) - .005
                beam(TIMBER, (-w, y, z + k * .1), (w, y, z + k * .1), .086, .034, .009, board=k + 3)
            w = half(t, y - .05) - .06
            for s in (-1, 1):
                beam(WALNUT, (s * w, y - .03, z - .15), (s * w, y - .03, z + .15), .035, .035, 0)
        for k in range(4):                           # little foredeck
            t = .845 + .037 * k
            w = skin(t, 1, 1).x - .012
            z = skin(t, 1, 1).z
            y = sheer(t) - .004
            beam(TIMBER, (-w, y, z), (w, y, z), .108, .026, .007, board=k)
        # rope on the bow bench, tail over the edge
        z = skin(.70, .8, 1).z
        coil = [V(-.17 + (.145 - .012 * (k // 14)) * sin(k * tau / 14), .425 + .034 * k / 14, z + (.14 - .012 * (k // 14)) * cos(k * tau / 14)) for k in range(43)]
        tube(ROPE, coil + [V(-.02, .45, z - .11), V(.03, .41, z - .17), V(.05, .27, z - .185), V(.12, .17, z - .23)], .019, 4)
        # crossed oars, blades resting on the stern quarters
        for s in (-1, 1):
            p, q = V(s * .47, .60 + (s > 0) * .03, -1.42), V(-s * .3, .435 + (s > 0) * .045, .60)
            d = (q - p).normalized()
            rod(TIMBER, p + d * .4, q - d * .14, .021, 6)
            rod(WALNUT, q - d * .15, q, .027, 6)
            sweep(TIMBER, [p, p + d * .07, p + d * .32, p + d * .46], [(.11, .018), (.145, .02), (.12, .026), (.04, .038)], bev=.006)
            for l in (.45, 1.86):
                rod(GOLD, p + d * l, p + d * (l + .035), .03, 6)
            n = d.cross(V(0, 1, 0)).normalized()
            glyph(2, p + d * .2 + n.cross(d) * (.0145 if n.cross(d).y > 0 else -.0145), n, -d if n.cross(-d).y > 0 else d, .09)
        # bow ornament and lantern
        part('Rowboat_Prow')
        lathe_at(GOLD, 0, 0, 1.672, [(.775, .055), (.80, .062), (.825, .04)], 8)
        with at(0, .935, 1.672, ry=90):
            moon(GOLD, .122, .032, 14)
        with at(0, .95, 1.672, s=1):
            lathe(RUNE, [(-.035, 0), (0, .026), (.045, 0)], 5)
        z0 = skin(.87, 1, 1).z
        lathe_at(IRON, 0, 0, z0, [(sheer(.87) + .008, .05), (sheer(.87) + .03, .045), (sheer(.87) + .05, .022)], 6)
        hook = [V(0, .60, z0), V(0, .80, z0 + .02)] + [V(0, .92 + .12 * sin(a), z0 - .095 + .125 * cos(a)) for a in [pi * k / 7 for k in range(8)]]
        tube(IRON, hook, .015, 5, (1, 0, 0))
        tip = hook[-1]
        rod(GOLD, hook[1] - V(0, .02, 0), hook[1] + V(0, .02, 0), .024, 6)
        part('Rowboat_Lantern', XF[-1] @ tip)
        with at(tip.x, tip.y + .015, tip.z):
            lantern(.46)


def lathe_at(m, x, y, z, prof, n=8, **kw):
    with at(x, y, z):
        lathe(m, prof, n, **kw)


# ---------------------------------------------------------------- 2. lighthouse

def lighthouse():
    part('Beacon_Tower')
    n = 10
    face_front = pi / n                                # a flat side, not a corner, faces +Z
    lathe(MORTAR, [(0, 1.06), (.25, 1.05), (.252, .92), (.47, .90), (.472, .74), (3.2, .5)], n, face_front)
    masonry((1.10, 1.08), 0, .25, n, face_front, .025, .15)
    masonry((.94, .92), .25, .22, n, 0, .025, .35)
    for r, rin, y, turn in ((1.09, .86, .25, face_front), (.935, .7, .47, 0)):
        a, b = ring(r, y, n, turn), ring(rin, y + .004, n, turn)
        for k in range(n):
            j = (k + 1) % n
            face(ASHLAR if (k * 7 + int(y * 9)) % 3 else PORPH, [a[k], a[j], b[j], b[k]], out=(0, 1, 0))

    def R(y):
        return .77 - .25 * ((y - .47) / 2.75) ** .85
    rows = 9
    h = 2.73 / rows
    for i in range(rows):
        y = .47 + i * h
        masonry((R(y), R(y + h)), y, h, n, face_front if i % 2 else 0, .032, .30)
    for y, r in ((1.98, R(1.98)),):                    # rune course with gold beads
        lathe(ASHLAR, [(y - .07, r + .03), (y - .045, r + .07), (y + .125, r + .062), (y + .15, r + .02)], n, face_front, caps=False)
        for dy in (-.05, .125):
            hoop(GOLD, r + .068, y + dy, .02, .022, n, face_front)
        for k in range(n):
            a = tau * k / n
            rr = (r + .066) * cos(pi / n) + .006
            glyph(k, (rr * sin(a), y + .038, rr * cos(a)), (cos(a), 0, -sin(a)), (0, 1, 0), .11)
    # steps
    box(ASHLAR, 0, 0, 1.13, .94, .16, .36, .02, True)
    box(PORPH, 0, .16, 1.04, .78, .15, .30, .02)
    box(ASHLAR, 0, .31, .93, .66, .165, .30, .02, True)
    # door
    z = .775
    with at(0, .475, z, rx=-3):
        o = pointed(.44, .84, .5, 5)
        face(TIMBER, [p + V(0, 0, .02) for p in o], [(.5 + p.x * 1.05, p.y / 1.3) for p in o], (0, 0, 1))
        sweep(ASHLAR, [p + V(p.x * .16, 0, .03) for p in o], (.13, .11), (0, 0, 1), .02)
        box(ASHLAR, 0, .80, .05, .13, .17, .15, .02)
        with at(0, .895, .135):
            lathe(RUNE, [(-.045, 0), (0, .03), (.045, 0)], 4)
        for y in (.17, .47):
            beam(IRON, (-.2, y, .032), (.13, y, .032), .012, .035, 0)
            rod(GOLD, (.13, y, .03), (.13, y, .048), .022, 5)
        rod(GOLD, (.15, .33, .03), (.15, .33, .06), .024, 6)
        with at(0, .57, .026):
            face(AMBER, [(-.055, 0, 0), (0, -.07, 0), (.055, 0, 0), (0, .07, 0)], out=(0, 0, 1))
    # lit lancets climbing round the tower
    for a, y, w, hh in ((0, 1.50, .17, .36), (72, 1.35, .17, .40), (-72, 2.28, .16, .38), (0, 2.45, .17, .42), (144, 2.3, .16, .38), (-144, 1.35, .16, .38), (72, 2.52, .15, .36)):
        r = (R(y + hh * .4) + .03) * cos(pi / n) + .012
        with at(ry=a):
            with at(0, y, r, rx=-5):
                window(w, hh)
    # lamp by the door
    with at(ry=36):
        r = R(1.3)
        tube(IRON, [V(0, 1.16, r), V(0, 1.24, r + .13), V(0, 1.36, r + .2), V(0, 1.42, r + .27), V(0, 1.37, r + .31)], .014, 4, (1, 0, 0))
        box(IRON, 0, 1.08, r + .01, .07, .18, .04)
        with at(0, 1.385, r + .31):
            lantern(.52)

    part('Beacon_Gallery')
    top = 3.20
    for k in range(n):
        with at(ry=360 * k / n):
            sweep(ASHLAR, [V(0, top - .22, .53), V(0, top - .06, .60), V(0, top + .045, .80)], [(.09, .05), (.1, .09), (.11, .10)], bev=.01)
    lathe(ASHLAR, [(top - .02, .55), (top + .04, .82), (top + .06, .92), (top + .15, .94), (top + .17, .90)], n, face_front)
    hoop(GOLD, .945, top + .105, .02, .035, n, face_front)
    y = top + .17
    posts = ring(.87, y, n, face_front)
    for k, p in enumerate(posts):
        q = posts[(k + 1) % n]
        up = V(0, 1, 0)
        beam(IRON, p, p + up * .40, .034, .034, 0, up=V(p.x, 0, p.z))
        with at(p.x, y + .435, p.z):
            lathe(GOLD, [(-.04, .012), (0, .032), (.05, 0)], 5)
        mid = p.lerp(q, .5)                            # gothic tracery in each bay
        for e in (p, q):
            rod(IRON, e + up * .08, e.lerp(mid, .62) + up * .24, .010, 3, caps=False)
            rod(IRON, e.lerp(mid, .62) + up * .24, mid + up * .35, .010, 3, caps=False)
        rod(IRON, mid + up * .03, mid + up * .35, .010, 3, caps=False)
    hoop(IRON, .87, y + .36, .042, .03, n, face_front)
    hoop(IRON, .87, y + .06, .026, .022, n, face_front)

    part('Beacon_Lamp')
    m8 = pi / 8
    lathe(ASHLAR, [(y - .01, .52), (y + .13, .50), (y + .15, .53), (y + .19, .53), (y + .20, .47)], 8, m8)
    y0, y1 = y + .20, y + .92
    for a, b in zip(ring(.47, y0, 8, m8), ring(.47, y1, 8, m8)):
        beam(IRON, a, b, .036, .045, 0, up=V(a.x, 0, a.z), caps=False)
    for yy in (y0 + .015, (y0 + y1) / 2, y1 - .01):
        hoop(IRON, .47, yy, .036, .026, 8, m8)
    lathe(BRASS, [(y0 - .01, .30), (y0 + .05, .28), (y0 + .07, .2)], 10)
    c = (y0 + y1) / 2 + .015                           # Fresnel drum: stepped prisms round a cyan bullseye
    for k in range(-3, 4):
        r = .335 - .021 * k * k
        yy = c + k * .083
        lathe(RUNE if k == 0 else AMBER, [(yy - .038, r - .045), (yy - .012 * (1 + k * .6), r), (yy + .038, r - .045)], 12, caps=abs(k) == 3)
        if k < 3:
            lathe(BRASS, [(yy + .036, r - .05), (yy + .047, r - .05)], 12, caps=False)
    part('Beacon_Roof')
    prof = [(y1 - .015, .70), (y1 + .20, .47), (y1 + .43, .285), (y1 + .66, .125), (y1 + .82, .03)]
    lathe(IRON, [(y1 - .03, .45), (y1 - .035, .71), (y1 - .012, .715)], 8, m8)
    for (ya, ra), (yb, rb) in zip(prof, prof[1:]):
        lathe(SLATE, [(ya - .025, ra * .92), (ya - .022, ra + .02), (yb, rb)], 8, m8, caps=False)
    for a in range(8):
        pts = [V((r + .012) * sin(a * pi / 4 + m8), yy + .012, (r + .012) * cos(a * pi / 4 + m8)) for yy, r in prof]
        tube(GOLD if a % 2 == 0 else IRON, pts, .016, 3, caps=False)
        with at(pts[0].x, pts[0].y, pts[0].z):
            lathe(GOLD, [(-.045, 0), (.0, .03), (.04, 0)], 5)
    ty = y1 + .80
    lathe(GOLD, [(ty - .02, .05), (ty + .02, .055), (ty + .05, .025), (ty + .09, .02)], 8)
    with at(0, ty + .165, 0):
        moon(GOLD, .10, .024, 12)
        with at(0, .012, 0):
            ball(RUNE, .027, 6, 4, False)

    part('Beacon_Shore')
    for x, z, r, h in ((-.93, .62, .26, .34), (-1.0, .18, .17, .2), (.98, .52, .22, .25), (.62, 1.0, .15, .16), (-.62, -.92, .25, .3), (.86, -.70, .26, .36)):
        rock(x, z, r, h)
    cluster(-.72, .12, .90, .42, True, 5, True)
    cluster(1.03, .08, -.12, .34, False, 4, True)
    for a, r, y, s in ((25, .98, .254, .12), (-40, .97, .254, .13), (110, .97, .254, .15), (200, .97, .254, .14), (62, .82, .474, .08), (-118, .82, .474, .09), (15, .85, y, .06)):
        moss(r * sin(radians(a)), y, r * cos(radians(a)), s, .035)


# ---------------------------------------------------------------- 3. fishing shrine

def glass_float(r, drop):
    """Aqua float in a rope cradle, hanging `drop` below the origin."""
    rod(ROPE, (0, 0, 0), (0, -drop, 0), .009, 3, caps=False)
    with at(0, -drop - r, 0):
        ball(AQUA, r, 9, 6)
        for a in (0, 60, 120):
            u = V(cos(radians(a)), 0, sin(radians(a)))
            tube(ROPE, [u * (r * 1.05 * cos(tau * k / 10)) + V(0, r * 1.05 * sin(tau * k / 10), 0) for k in range(10)], .008, 3, (-u.z, 0, u.x), True)
        lathe(ROPE, [(r * .97, .026), (r * 1.18, .03), (r * 1.3, .012)], 5)


def shrine():
    part('Shrine_Deck')
    for x in (-1.0, 0, 1.0):
        beam(WALNUT, (x, .05, -.62), (x, .05, .62), .12, .10, .012)
    for k in range(12):
        x = -1.19 + k * .2164
        beam(TIMBER if k % 3 else WALNUT, (x, .128, -.68 + rng.uniform(-.05, .04)), (x, .128, .66 + rng.uniform(-.04, .06)), .204, .056, .012, board=k * 5)
    part('Shrine_Frame')
    lean = .035
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * 1.0, sz * .43
            box(ASHLAR if sx * sz > 0 else PORPH, x, .15, z, .29, .13, .29, .025, True)
            sweep(WALNUT, [V(x, .27, z), V(x - sx * lean * .6, 1.0, z - .012 * sz), V(x - sx * lean, 1.98, z)], [(.15, .15), (.135, .135), (.125, .125)], (0, 0, 1), .02)
            hoopbox(IRON, x - sx * .006, .36, z, .168, .05)
            hoopbox(IRON, x - sx * lean * .95, 1.66, z, .152, .035)
        beam(TIMBER, (sx * .965, 1.78, -.66), (sx * .965, 1.78, .66), .09, .11, .014)
        for sz in (-1, 1):
            beam(TIMBER, (sx * .95, 1.42, sz * .43), (sx * .62, 1.82, sz * .43), .06, .07, .01, up=(0, 0, 1))
    for z in (.43, -.43):
        sweep(TIMBER, [V(-1.22, 1.945, z), V(-.7, 1.90, z), V(.7, 1.90, z), V(1.22, 1.945, z)], (.10, .13), bev=.016)
        for s in (-1, 1):
            box(GOLD, s * 1.225, 1.875, z, .03, .14, .12)
    # swept awning, three courses of slates a side
    def roof(x, t):
        """t: 0 at the ridge, 1 at the eave."""
        return 2.385 - .37 * t ** .82 + .10 * abs(x / 1.27) ** 3.2, .02 + .70 * t
    part('Shrine_Awning')
    for s in (-1, 1):
        cols = 9
        for c in range(3):
            t0, t1 = c / 3 - (.03 if c else 0), (c + 1) / 3 + .035
            for k in range(cols + c % 2):
                xs = [max(-1.27, min(1.27, -1.27 + 2.54 * (k + e - (c % 2) * .5) / cols)) for e in (.02, .98)]
                if xs[1] - xs[0] < .05:
                    continue
                j = rng.uniform(-.014, .014)
                lift = .014 + .018
                def P(x, t, o):
                    y, z = roof(x, t)
                    return V(x, y + o, s * z)
                a = [P(xs[0], t0, .008), P(xs[1], t0, .008), P(xs[1], t1 + j, lift + .012), P(xs[0], t1 + j, lift + .012)]
                b = [p - V(0, .034, 0) for p in a]
                u0 = rng.randrange(8) / 8 + .005
                uv = [(u0, .99), (u0 + .115, .99), (u0 + .115, .77), (u0, .77)]
                v = rng.randrange(8) / 8
                uv = [(p, q + v) for p, q in uv]
                face(SLATE, a, uv, (0, 1, 0))
                face(SLATE, [a[3], a[2], b[2], b[3]], [(u0, v + .8), (u0 + .11, v + .8), (u0 + .11, v + .77), (u0, v + .77)], (0, 0, s))
                for q, d in ((0, -1), (1, 1)):
                    w = 3 - q
                    face(SLATE, [a[q], a[w], b[w], b[q]], [(u0, v + .9)] * 4, (d, 0, 0))
                if c == 2:
                    face(SLATE, b, uv, (0, -1, 0))
        for x in (-1.18, -.6, 0, .6, 1.18):
            y0, z0 = roof(x, 0)
            y1, z1 = roof(x, 1.0)
            ym, zm = roof(x, .5)
            sweep(TIMBER, [V(x, y0 - .06, s * z0), V(x, ym - .055, s * zm), V(x, y1 - .05, s * (z1 - .01))], (.055, .06), caps=True)
        sweep(MORTAR, [V(x, roof(x, .5)[0] - .032, s * roof(x, .5)[1]) for x in (-1.2, -.7, 0, .7, 1.2)], (.66, .012), up=(0, 1, s * .55), caps=False)
    sweep(TIMBER, [V(x, roof(x, 0)[0] + .025, 0) for x in (-1.30, -1.05, -.6, 0, .6, 1.05, 1.30)], (.12, .085), bev=.02)
    for s in (-1, 1):
        box(GOLD, s * 1.29, roof(1.27, 0)[0] - .02, 0, .035, .09, .13)
    for x, s in ((-.85, .11), (.5, .13), (.98, .09)):
        moss(x, roof(x, .0)[0] + .066, .0, s * .5, .02, stretch=2)
    for x, t, r in ((-.95, .55, .11), (-.2, .8, .10), (.72, .45, .12), (.98, .84, .09)):
        y, z = roof(x, t)
        with at(x, y + .03, z, rx=28):
            moss(0, 0, 0, r, .028, stretch=1.3)
    for x, l in ((-1.05, .11), (-.22, .14), (.35, .08), (.93, .13)):
        drip(x, roof(x, 1)[0] + .02, .755, l)

    part('Shrine_Nets')
    def net(cols, rows, f, r=.0085):
        node = lambda i, j: f(max(0, min(1, (i + (j % 2) * .5) / cols)), j / rows)
        for j in range(rows):
            for i in range(cols + 1):
                a = node(i, j)
                for di in ((0, -1) if j % 2 == 0 else (0, 1)):
                    if 0 <= i + di <= cols:
                        b = node(i + di, j + 1)
                        if (a - b).length > .02:
                            rod(ROPE, a, b, r, 3, caps=False)
    net(10, 7, lambda u, v: V(-.9 + 1.8 * u, 1.80 - .10 * abs(sin(u * 3 * pi)) - v * (.98 + .30 * sin(pi * u * 1.1 + .1)), -.37 + .20 * v * v + .05 * sin(u * 9)))
    # a second net thrown over the front beam at the right
    net(4, 5, lambda u, v: V(.50 + .42 * u - .05 * v, 1.98 - .02 * sin(pi * u) - v * (.72 - .25 * u), .52 + .05 * sin(u * 6 + v * 3)))
    tube(ROPE, [V(-.92 + 1.84 * k / 12, 1.81 - .10 * abs(sin(k / 12 * 3 * pi)), -.36) for k in range(13)], .017, 4)
    tube(ROPE, [V(.48 + .47 * k / 4, 1.985, .52) for k in range(5)], .016, 4)

    for i, (x, r, drop) in enumerate(((-.76, .115, .17), (-.50, .085, .40), (-.27, .065, .12), (.30, .075, .16))):
        part(f'Shrine_Float_{i + 1}', (x, 1.84, .47))
        with at(x, 1.84, .47):
            glass_float(r, drop)

    part('Shrine_Charm', (0, 1.84, .43))
    for s in (-1, 1):
        rod(ROPE, (s * .12, 1.84, .43), (s * .155, 1.55, .43), .010, 3, caps=False)
    with at(0, 1.37, .43):
        moon(GOLD, .235, .045, 16)
        for k in range(5):                             # carved ripples on the belly of the moon
            a = radians(180 + (k - 2) * 33)
            glyph(k, (.172 * sin(a), .172 * cos(a) - .0, .052), (-cos(a), sin(a), 0), (-sin(a), -cos(a), 0), .075)
        rod(IRON, (0, -.06, 0), (0, .10, 0), .006, 3)
        lathe(AQUA, [(-.09, 0), (0, .055), (.10, 0)], 6)
        rod(ROPE, (-.155, .18, 0), (0, .10, 0), .007, 3, caps=False)
        rod(ROPE, (.155, .18, 0), (0, .10, 0), .007, 3, caps=False)

    part('Shrine_Altar')
    box(COBBLE, 0, .156, -.02, .66, .12, .44, .02)
    box(ASHLAR, 0, .276, -.02, .46, .34, .30, .02, True)
    box(ASHLAR, 0, .616, -.02, .58, .07, .40, .018)
    for k in range(3):
        glyph(k + 2, ((k - 1) * .13, .45, .135), (1, 0, 0), (0, 1, 0), .15)
    with at(0, .686, -.02):
        lathe(BRASS, [(0, .07), (.02, .06), (.05, .13), (.10, .165), (.115, .165), (.10, .145), (.085, .14)], 10, caps=False)
        lathe(RUNE, [(.084, .141), (.092, .06), (.09, 0)], 10, caps=False)
    for x, h in ((-.22, .10), (.21, .14), (.255, .07)):
        with at(x, .686, .05 - abs(x) * .2):
            lathe(ROPE, [(0, .026), (h, .023)], 6)
            lathe(AMBER, [(h, .004), (h + .022, .013), (h + .06, 0)], 5)

    part('Shrine_Bucket')
    with at(.72, .157, .44, ry=20):
        lathe(TIMBER, [(0, .115), (.27, .155), (.27, .132), (.05, .105)], 11, boards=True, caps=True)
        for y, r in ((.05, .127), (.21, .150)):
            hoop(IRON, r, y, .016, .03, 11)
        lathe(WATER, [(.21, .13), (.212, 0)], 11, caps=False)
        tube(ROPE, [V(.15 * cos(a), .27 + .17 * sin(a), .02) for a in [pi * k / 7 for k in range(8)]], .011, 4, (0, 0, 1))
        with at(-.02, .245, .0):
            ball(AQUA, .068, 8, 5)
    with at(-.70, .157, .46):                          # net weight and a stray float
        rope = [V((.13 - .01 * (k // 12)) * sin(k * tau / 12), .02 + .03 * k / 12, (.13 - .01 * (k // 12)) * cos(k * tau / 12)) for k in range(30)]
        tube(ROPE, rope, .018, 4)
    part('Shrine_Shore')
    for x, z, r, h in ((-1.14, .52, .16, .26), (1.15, .56, .14, .20), (-1.12, -.52, .17, .25), (1.13, -.50, .16, .28)):
        rock(x, z, r, h)
    cluster(1.10, .06, .30, .30, True, 4)
    cluster(-1.17, .05, .22, .24, False, 4)
    for x, z, r in ((-.55, -.4, .12), (.45, .58, .10), (-.2, .60, .08)):
        moss(x, .155, z, r, .022)


def hoopbox(m, x, y, z, w, h):
    """A square iron strap round a post."""
    a = w / 2
    sweep(m, [V(x - a, y, z + a), V(x + a, y, z + a), V(x + a, y, z - a), V(x - a, y, z - a)], (.018, h), closed=True)


# ---------------------------------------------------------------- 4. shipwreck

def wreck():
    part('Wreck_Shoal')
    n = 20
    rows = []
    for t in (1, .84, .6, .32):
        rows.append([V(1.84 * t * sin(tau * k / n) * rng.uniform(.95, 1.02), 0 if t == 1 else (1 - t) ** .75 * .30 * rng.uniform(.72, 1.2),
                       1.0 * t * cos(tau * k / n) * rng.uniform(.93, 1.03)) for k in range(n)])
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for k in range(n):
            j = (k + 1) % n
            m = MOSS2 if i == 1 and k in (3, 4, 12, 17) else SILT if i != 1 or k % 3 else COBBLE
            face(m, [a[k], a[j], b[j], b[k]])
    face(SILT, rows[-1])
    face(SILT, rows[0][::-1])

    part('Wreck_Timbers')
    # the hull lies heeled to the back, bow (left) riding up
    def spine(x):
        return V(x, .16 + .055 * (x + 1.5) ** 2 * (x < -1.5) + .11 * max(0, -x) ** 1.6 * .55, -.06)
    keel = [spine(x) for x in (1.72, 1.1, .4, -.3, -.9, -1.35)] + [V(-1.60, .62, -.06), V(-1.74, 1.02, -.07), V(-1.78, 1.42, -.08), V(-1.70, 1.74, -.09)]
    sweep(DRIFT, keel, [(.10, .09), (.17, .19), (.18, .21), (.18, .21), (.18, .21), (.18, .22), (.17, .21), (.16, .19), (.14, .16), (.10, .11)], (0, 0, 1), .03)
    for dy, dz, l in ((.03, .03, .20), (-.03, -.02, .14), (.05, -.05, .10)):      # splintered heel
        sweep(DRIFT, [V(1.68, .165 + dy, -.06 + dz), V(1.70 + l * .9, .19 + dy * 1.8, -.06 + dz * 1.8)], [(.06, .05), (.008, .006)], (0, 0, 1))
    with at(-1.665, 1.77, -.09, rz=-14):               # tarnished crescent still on the stem
        moon(BRASS, .125, .035, 12)

    def rib(x, side, reach, w=.1):
        """One curved frame. reach: how much of it survives, 0 to 1."""
        b = .92 * (1 - .22 * abs(x + .1) ** 1.7 / 2) * (1 if side < 0 else .97)
        H = 1.52 + .10 * (x < -.6)
        base = spine(x)
        pts, sz = [], []
        k = 7
        for i in range(k + 1):
            t = reach * i / k
            a = t * 1.75
            z = b * sin(min(a, 1.75)) * side
            y = base.y + H * (t ** 1.55) + .02
            pts.append(V(x + .05 * sin(t * 3 + x) - .16 * t, y, base.z + z - .16 * t * (side < 0) - .05 * t))
            f = 1 - .45 * t
            sz.append((w * f * 1.15, w * f * 1.35))
        sweep(DRIFT, pts, sz, (1, 0, 0), .018)
        end = pts[-1]
        d = (pts[-1] - pts[-2]).normalized()
        for o, l in (((.018, .0), .17), ((-.022, .012), .10)):
            sweep(DRIFT, [end - d * .03 + V(o[0], 0, o[1]), end + d * l + V(o[0] * 1.6, 0, o[1])], [(w * .34, w * .42), (.006, .006)], (1, 0, 0))
        return pts
    back = [rib(x, -1, r) for x, r in ((-1.22, .80), (-.74, .98), (-.24, .90), (.27, .97), (.78, .74), (1.24, .47))]
    front = [rib(x, 1, r) for x, r in ((-1.18, .72), (-.70, .56), (-.18, .84), (.33, .40), (.84, .60), (1.28, .30))]
    # planking that still clings to the far side, seen from within
    for j, (i0, i1, over0, over1) in enumerate(((0, 5, .24, .16), (0, 4, .20, .28), (0, 3, .10, .22), (1, 3, .22, .12), (0, 2, .16, .10))):
        idx = 1 + j
        pts = [back[i][idx] + V(0, .02, -.085) for i in range(i0, i1 + 1)]
        a, b = pts[0] - (pts[1] - pts[0]).normalized() * over0, pts[-1] + (pts[-1] - pts[-2]).normalized() * over1
        up = back[2][idx + 1] - back[2][idx]
        sweep(WALNUT if j % 2 else TIMBER, [a] + pts + [b], [(.05, .03)] + [(.17, .032)] * len(pts) + [(.03, .02)], up.cross(V(1, 0, 0)), board=j)
    for j, (i0, i1) in enumerate(((2, 4), (0, 1))):
        pts = [front[i][1 + j] + V(0, -.01, .085) for i in range(i0, i1 + 1)]
        a, b = pts[0] - (pts[1] - pts[0]).normalized() * .2, pts[-1] + (pts[-1] - pts[-2]).normalized() * .25
        up = front[2][2] - front[2][1]
        sweep(TIMBER, [a] + pts + [b], [(.04, .03)] + [(.16, .032)] * len(pts) + [(.03, .02)], V(1, 0, 0).cross(up), board=j + 3)
    # fallen deck beam and loose boards in the silt
    sweep(DRIFT, [V(.10, .20, .82), V(.62, .30, .50), V(1.20, .36, .02)], [(.09, .09), (.12, .12), (.10, .10)], bev=.02)
    beam(TIMBER, (-.95, .16, .74), (-.28, .24, .60), .15, .03, 0)
    beam(WALNUT, (1.0, .10, .72), (1.55, .17, .36), .14, .03, 0)
    for p in (keel[2], keel[4]):                       # iron keel straps
        with at(p.x, p.y, p.z):
            box(IRON, 0, -.10, 0, .07, .225, .205)
    hoopy = keel[7]
    with at(hoopy.x, hoopy.y, hoopy.z, rz=6):
        box(IRON, 0, -.03, 0, .205, .06, .19)
        box(IRON, -.0, .26, -.005, .185, .05, .17)
    # slack rope from the stem to the first rib
    e = front[0][6]
    s = V(-1.76, 1.28, .0)
    tube(ROPE, [s.lerp(e, t) - V(0, .30 * sin(pi * t), 0) for t in [k / 8 for k in range(9)]], .018, 4)
    tube(ROPE, [V(-1.77 + .115 * cos(a), 1.27 + .012 * a / 2, -.08 + .115 * sin(a)) for a in [k * tau / 7 for k in range(15)]], .02, 4)
    part('Wreck_Growth')
    for x, z, r, h in ((-1.38, .56, .30, .36), (-1.02, .84, .17, .19), (1.38, -.46, .30, .40), (1.62, -.10, .17, .22), (.02, -.86, .22, .30), (-1.45, -.52, .26, .30), (.55, .86, .19, .20), (.30, -.10, .15, .30)):
        rock(x, z, r, h, PORPH if r == .17 else COBBLE)
    cluster(-.62, .13, .34, .56, True, 6, True)
    cluster(1.02, .10, .42, .46, False, 6, True)
    cluster(-1.66, .02, .16, .30, False, 4)
    cluster(.66, .10, -.74, .52, True, 5, True)
    cluster(-.75, .08, -.80, .40, False, 5)
    cluster(1.62, .02, .28, .22, True, 4)
    shard(back[1][4].x, back[1][4].y + .04, back[1][4].z + .06, .17, .032, 35, 20, True, 5)
    shard(back[1][4].x + .04, back[1][4].y, back[1][4].z + .06, .12, .026, 60, 50, False, 5)
    shard(front[2][3].x, front[2][3].y, front[2][3].z + .03, .15, .03, 55, 10, True, 5)
    for pts, i in ((back[3], 6), (back[1], 6), (front[2], 5), (front[0], 4), (back[4], 5), (front[4], 4)):
        p = pts[i]
        moss(p.x, p.y + .045, p.z, .065, .03)
        drip(p.x, p.y + .04, p.z + .07, .15)
    for p in (keel[8], keel[6]):
        moss(p.x + .02, p.y + .04, p.z, .08, .05)
    for k in range(10):                                # barnacles
        p = keel[4 + k % 4]
        a = rng.uniform(-1, 1)
        with at(p.x + rng.uniform(-.06, .08), p.y + a * .06, p.z + .09, rx=90):
            lathe(ASHLAR, [(0, .024), (.022, .012)], 5)


# ---------------------------------------------------------------- 5. buoy

def buoy():
    n = 8
    turn = pi / n
    part('Buoy_Pontoon')
    R, y = .50, .155
    pts = ring(R, y, n, turn)
    for k in range(n):                                 # eight fat logs, strapped at the joints
        a, b = pts[k], pts[(k + 1) % n]
        d = (b - a).normalized()
        m = (a + b) / 2
        o = V(m.x, 0, m.z).normalized()
        sweep(TIMBER if k % 2 else WALNUT, [a + d * .012, a + d * .05, b - d * .05, b - d * .012], [(.25, .27), (.29, .31), (.29, .31), (.25, .27)], bev=.075, board=k)
        glyph(k, m + o * .1475 + V(0, .005, 0), (o.z, 0, -o.x), (0, 1, 0), .13)
    for p in pts:
        t = V(p.z, 0, -p.x).normalized()
        sweep(IRON, [p - t * .035, p + t * .035], (.312, .310), bev=.07)
        o = V(p.x, 0, p.z).normalized()
        rod(GOLD, p + o * .15, p + o * .175, .026, 6)
    for a in (0, pi):                                  # mooring eyes
        o = V(sin(a), 0, cos(a))
        c = o * .50 + V(0, .345, 0)
        tube(IRON, [c + o * .05 * cos(q) + V(0, .05 * sin(q), 0) for q in [tau * k / 7 for k in range(7)]], .012, 4, (o.z, 0, -o.x), True)
    lathe(WALNUT, [(.05, .28), (.12, .38), (.24, .38)], n, turn)
    for k in range(5):                                 # plank deck
        x = (k - 2) * .15
        l = sqrt(max(.01, .40 ** 2 - (abs(x) + .04) ** 2))
        beam(TIMBER, (x, .262, -l), (x, .262, l), .142, .04, .01, board=k)
    tube(ROPE, [V(.655 * sin(a), .20 - .06 * abs(sin(a * 4 + pi / 2 * 0)), .655 * cos(a)) if False else V((.50 + .165) * sin(a) * (1 - .03 * abs(sin(a * 4))), .235 - .075 * abs(sin(4 * (a - turn))), (.50 + .165) * cos(a) * (1 - .03 * abs(sin(a * 4)))) for a in [turn + tau * k / 24 for k in range(24)]], .013, 4, closed=True)

    part('Buoy_Cage')
    legs = 4
    def leg(t):
        return .40 - .27 * t ** 1.5, .28 + 1.40 * t    # radius, height
    for k in range(legs):
        a = tau * (k + .5) / legs
        o = V(sin(a), 0, cos(a))
        path = [o * leg(t)[0] + V(0, leg(t)[1], 0) for t in [i / 6 for i in range(7)]]
        sweep(IRON, path, (.046, .046), (o.z, 0, -o.x), .008)
        box_foot = o * .40
        with at(box_foot.x, .28, box_foot.z, ry=a * 180 / pi):
            box(IRON, 0, 0, 0, .12, .035, .12, .01)
            rod(GOLD, (0, .03, .045), (0, .05, .045), .014, 5)
        # pointed arch springing to the next leg, and a crocket on the shoulder
        b = tau * (k + 1.5) / legs
        o2 = V(sin(b), 0, cos(b))
        mid = (o + o2).normalized()
        r1, y1 = leg(.42)
        r2, y2 = leg(.80)
        apex = mid * (r2 * .78) + V(0, y2, 0)
        for q in (o, o2):
            p0 = q * r1 + V(0, y1, 0)
            p1 = p0.lerp(apex, .5) + mid * .035 + V(0, .06, 0)
            tube(IRON, [p0, p1, apex], .013, 4)
        with at(apex.x, apex.y + .02, apex.z):
            lathe(GOLD, [(-.03, 0), (0, .022), (.05, 0)], 5)
        rod(IRON, apex, mid * .10 + V(0, 1.68, 0), .010, 3, caps=False)
        c = path[4] + o * .035
        with at(c.x, c.y, c.z):
            lathe(GOLD, [(-.03, 0), (0, .024), (.055, 0)], 4)
    for t, w in ((.10, .03), (.42, .034), (.985, .04)):
        r, yy = leg(t)
        hoop(IRON, r, yy, .022, w, 12 if t < .9 else 8, pi / 12)
    lathe(IRON, [(1.655, .10), (1.67, .175), (1.70, .185), (1.80, .10), (1.90, .05), (1.94, .045)], n, turn)
    hoop(GOLD, .182, 1.685, .016, .022, n, turn)
    for k in range(4):                                 # gablets on the cap
        with at(ry=k * 90):
            with at(0, 1.70, .165, rx=-18):
                o = pointed(.10, .15, .07, 3)
                face(RUNE, [p + V(0, 0, .012) for p in o], out=(0, 0, 1))
                sweep(IRON, [p + V(0, 0, .012) for p in o], (.022, .03), (0, 0, 1))

    part('Buoy_Bell', (0, 1.60, 0))
    rod(IRON, (0, 1.68, 0), (0, 1.40, 0), .014, 5)
    with at(0, 1.40, 0):
        lathe(BRASS, [(-.40, .205), (-.375, .212), (-.33, .175), (-.22, .135), (-.10, .118), (-.04, .085), (0, .03)], 14, smooth=True, caps=False)
        lathe(BRASS, [(-.04, .07), (-.22, .115), (-.33, .15), (-.40, .205)], 14, smooth=True, caps=False)
        for y, r in ((-.335, .182), (-.115, .124)):
            hoop(GOLD, r, y, .012, .018, 14)
        lathe(GOLD, [(-.012, .04), (.02, .045), (.045, .02)], 8)
        rod(IRON, (0, -.08, 0), (0, -.44, 0), .011, 4)
        with at(0, -.45, 0):
            ball(IRON, .042, 7, 4, False)
        for k in range(4):
            a = tau * k / 4
            glyph(k + 1, (.148 * sin(a), -.225, .148 * cos(a)), (cos(a), 0, -sin(a)), (sin(a) * -.36, 1, cos(a) * -.36), .085)

    part('Buoy_Beacon', (0, 2.18, 0))
    lathe(GOLD, [(1.93, .06), (1.955, .066), (1.98, .04)], 8)
    with at(0, 2.18, 0):
        moon(GOLD, .205, .04, 16, 36, .36)
        with at(0, .055, 0):
            ball(RUNE, .085, 10, 6)
            hoop(GOLD, .10, 0, .012, .014, 12)
        for s in (-1, 1):
            with at(s * .121, .176, 0):
                lathe(RUNE, [(-.03, 0), (0, .017), (.044, 0)], 4)
    part('Buoy_Growth')
    for a, s in ((.4, .075), (1.9, .09), (3.4, .08), (5.1, .085)):
        moss(.53 * sin(a), .312, .53 * cos(a), s, .03)
        with at(ry=a * 180 / pi):
            drip(0, .29, .655, .15, .09)
            drip(.08, .28, .645, .09, .06)


# ---------------------------------------------------------------- 6. waterwheel

def mill():
    hub = V(.27, 1.20, .30)
    part('Mill_Abutment')
    # ashlar wall behind the wheel; the wheel pit is only a facing, the core is one dark block
    X0, X1, Z0, Z1 = -1.36, 1.02, -.86, -.20
    levels = [0, .27, .53, .79, 1.05, 1.31, 1.57, 1.80]
    box(MORTAR, (X0 + X1) / 2, 0, (Z0 + Z1) / 2, X1 - X0 - .03, levels[-1], Z1 - Z0 - .03)
    for i, (y0, y1) in enumerate(zip(levels, levels[1:])):
        for axis, lo, hi, w, out in ((0, X0, X1, Z1, (0, 0, 1)), (0, X0, X1, Z0, (0, 0, -1)), (2, Z0, Z1, X0, (-1, 0, 0)), (2, Z0, Z1, X1, (1, 0, 0))):
            cnt = 5 if axis == 0 else 2
            e = [lo + (hi - lo) * (k + (.5 if i % 2 else 0)) / cnt for k in range(cnt + 1)]
            e = ([lo] + e[:-1] + [hi]) if i % 2 else e
            e = [e[0]] + [v + rng.uniform(-.03, .03) for v in e[1:-1]] + [e[-1]]
            for a, b in zip(e, e[1:]):
                c = [(a, y0), (b, y0), (b, y1), (a, y1)]
                stone(PORPH if rng.random() < .24 else ASHLAR, [V(u, v, w) if axis == 0 else V(w, v, u) for u, v in c], out, .035)
    for k in range(5):                                 # coping
        x = X0 + (X1 - X0) * (k + .5) / 5
        box(ASHLAR if k % 3 else PORPH, x, 1.79, (Z0 + Z1) / 2, (X1 - X0) / 5 - .012, .12 + rng.uniform(-.012, .012), Z1 - Z0 + .16, .022, True)
    with at(-1.02, .84, Z1 + .02):
        window(.26, .52)
    for k in range(4):
        glyph(k + 1, (-1.02, .62 - .16 * k, Z1 + .048), (1, 0, 0), (0, 1, 0), .13)

    # front pier carrying the outer bearing
    part('Mill_Bearing')
    for s in (-1, 1):
        sweep(WALNUT, [V(hub.x + s * .42, .04, .86), V(hub.x + s * .075, 1.12, .80)], (.13, .13), (0, 0, 1), .02)
        box(ASHLAR if s > 0 else PORPH, hub.x + s * .43, 0, .87, .26, .15, .26, .02, True)
    beam(TIMBER, (hub.x - .37, .45, .845), (hub.x + .37, .45, .845), .075, .10, .012)
    box(TIMBER, hub.x, 1.03, .80, .34, .11, .17, .015)
    sweep(IRON, [V(hub.x + .135 * cos(a), hub.y + .135 * sin(a), .80) for a in [pi * k / 7 for k in range(8)]], (.035, .12), (0, 0, 1))
    box(IRON, hub.x - .145, 1.14, .80, .06, .06, .13)
    box(IRON, hub.x + .145, 1.14, .80, .06, .06, .13)

    part('Mill_Wheel', hub)
    r, rim, n = 1.13, .13, 16
    z0, z1 = -.21, .21
    with at(hub.x, hub.y, hub.z):
        P = lambda q, a, z: V(q * sin(a), q * cos(a), z)
        for z in (z0, z1):
            for k in range(n):                         # felloes, one timber per bay
                a, b = tau * (k + .03) / n, tau * (k + .97) / n
                sweep(TIMBER if k % 2 else WALNUT, [P(r - rim / 2, a, z), P(r - rim / 2 + .006, (a + b) / 2, z), P(r - rim / 2, b, z)],
                      (rim, .075), (0, 0, 1), board=k, caps=False)
                c = tau * k / n                        # iron strap over each joint
                with at(z=z, rz=-c * 180 / pi):
                    box(IRON, 0, r - rim - .012, 0, .05, rim + .024, .095)
                    if z > 0:
                        rod(GOLD, (0, r - rim / 2, .045), (0, r - rim / 2, .062), .02, 5)
            for k in range(8):                         # spokes
                a = tau * (k + .5) / 8
                beam(WALNUT, P(.12, a, z), P(r - rim + .01, a, z), .062, .085, .012, up=(0, 0, 1))
            sweep(TIMBER, [P(.62, tau * k / 16, z) for k in range(16)], (.055, .05), (0, 0, 1), closed=True)
        for k in range(n):                             # paddles, tipped into the flow
            a = tau * (k + .5) / n
            p, q = P(r - .24, a - .05, 0), P(r + .035, a + .045, 0)
            d = (q - p).normalized()
            t = d.cross(V(0, 0, 1))
            m = (p + q) / 2
            sweep(TIMBER, [m + V(0, 0, z0 + .035), m + V(0, 0, z1 - .035)], ((q - p).length, .032), t, board=k)
            if k % 3 == 0:
                face(MOSS2 if k % 2 else MOSS, [m + V(0, 0, .05) + d * .02 + t * .02, m + V(0, 0, z1 - .04) + d * .02 + t * .02, m + V(0, 0, .13) - d * .10 + t * .02], out=t)
        with at(rx=90):                                # axle and hub lie along Z
            lathe(WALNUT, [(-.55, .075), (.60, .075)], 8)
            lathe(TIMBER, [(-.27, .15), (-.25, .17), (.25, .17), (.27, .15)], 10, boards=True)
            for y in (-.20, .20):
                hoop(IRON, .172, y, .02, .055, 10)
            lathe(GOLD, [(.60, .095), (.63, .10), (.655, .05), (.70, 0)], 8)
        for k in range(8):
            a = tau * k / 8
            glyph(k, P(.62, a, z1 + .031), (cos(a), -sin(a), 0), (sin(a), cos(a), 0), .062)

    part('Mill_Flume')
    y = 2.46
    x0, x1 = -1.40, .20
    zc, hw = .30, .215
    lift = lambda x: y + (.20 - x) * .055               # the trough falls gently toward the wheel
    for k in range(3):
        z = zc + (k - 1) * .145
        beam(TIMBER, (x0, lift(x0), z), (x1 + .03 * (k % 2), lift(x1), z), .14, .04, 0, board=k)
    for s in (-1, 1):
        beam(WALNUT, (x0, lift(x0) + .12, zc + s * hw), (x1, lift(x1) + .12, zc + s * hw), .045, .24, .01, board=1 + s)
        beam(TIMBER, (x0, lift(x0) + .25, zc + s * hw), (x1 + .04, lift(x1) + .25, zc + s * hw), .075, .035, .008)
    for x in (-1.27, -.60, .06):                       # yokes round the trough
        q = lift(x)
        beam(WALNUT, (x, q - .055, zc - hw - .09), (x, q - .055, zc + hw + .09), .075, .08, .01)
        for s in (-1, 1):
            beam(WALNUT, (x, q - .09, zc + s * (hw + .055)), (x, q + .285, zc + s * (hw + .055)), .07, .055, .008, up=(0, 0, 1))
        beam(IRON, (x, q + .285, zc - hw - .10), (x, q + .285, zc + hw + .10), .05, .025, 0)
    # trestle: rear legs stand on the wall, front leg on its own footing
    for x in (-1.27,):
        for z, foot in ((zc + hw + .055, .12), (zc - hw - .06, .12)):
            sweep(WALNUT, [V(x + .0, foot, z), V(x, lift(x) - .09, z)], (.11, .11), (0, 0, 1), .016)
            box(ASHLAR, x, 0, z, .24, .14, .24, .02, True)
        beam(TIMBER, (x, 1.2, zc - hw - .06), (x, 2.0, zc + hw + .055), .05, .07, 0)
        beam(TIMBER, (x + .02, 1.95, zc + hw + .055), (x + .42, lift(x) - .10, zc + hw + .055), .055, .07, .008, up=(0, 0, 1))
    for x in (-.60, .06):
        beam(WALNUT, (x, 1.88, -.38), (x, lift(x) - .09, -.38), .10, .10, .014, up=(0, 0, 1))
        beam(WALNUT, (x, lift(x) - .10, -.44), (x, lift(x) - .10, zc + hw + .1), .09, .08, .012)
        beam(TIMBER, (x, 2.02, -.36), (x, lift(x) - .13, .02), .05, .06, 0, up=(1, 0, 0))
    # lantern gibbet over the trough
    lx = -1.27
    beam(TIMBER, (lx, lift(lx) + .2, zc + hw + .055), (lx, 2.965, zc + hw + .055), .075, .075, .012, up=(0, 0, 1))
    with at(lx, 2.96, zc + hw + .055):
        lathe(GOLD, [(0, .045), (.02, .05), (.04, 0)], 4, pi / 4)
    tube(IRON, [V(lx, 2.86, zc + hw + .09), V(lx, 2.93, zc + hw + .20), V(lx, 2.92, zc + hw + .30), V(lx, 2.86, zc + hw + .335)], .013, 4, (1, 0, 0))
    part('Mill_Lantern', (lx, 2.86, zc + hw + .335))
    with at(lx, 2.87, zc + hw + .335):
        lantern(.60)

    part('Mill_Water')
    w = hw - .025
    face(WATER, [(x0 + .01, lift(x0) + .14, zc + w), (x1, lift(x1) + .13, zc + w), (x1, lift(x1) + .13, zc - w), (x0 + .01, lift(x0) + .14, zc - w)], out=(0, 1, 0))
    face(WATER, [(x0 + .01, lift(x0) + .02, zc - w), (x0 + .01, lift(x0) + .02, zc + w), (x0 + .01, lift(x0) + .14, zc + w), (x0 + .01, lift(x0) + .14, zc - w)], out=(-1, 0, 0))
    # spill arcs off the lip and follows the paddles down the right side
    curve = [V(x1, lift(x1) + .13, 0), V(.33, 2.565, 0), V(.45, 2.50, 0)] + [V(hub.x + (r + .10) * sin(a), hub.y + (r + .10) * cos(a), 0) for a in (.36, .6, .84, 1.08, 1.32)]
    group = new_sid()
    back = [p - V(0, .05, 0) if i < 3 else hub + (V(p.x, p.y, 0) - V(hub.x, hub.y, 0)).normalized() * (r + .055) - V(0, 0, hub.z) for i, p in enumerate(curve)]
    for i in range(len(curve) - 1):
        t0, t1 = [w * (1 - .055 * j) * (1 if j < 7 else .55) for j in (i, i + 1)]
        a, b, c, d = curve[i], curve[i + 1], back[i + 1], back[i]
        Z = lambda p, s: V(p.x, p.y, zc + s)
        out = V((b - a).y, -(b - a).x, 0) * -1
        face(WATER, [Z(a, t0), Z(b, t1), Z(b, -t1), Z(a, -t0)], out=out, smooth=group)
        face(WATER, [Z(d, t0), Z(c, t1), Z(c, -t1), Z(d, -t0)], out=-out)
        for s in (-1, 1):
            face(WATER, [Z(a, s * t0), Z(b, s * t1), Z(c, s * t1), Z(d, s * t0)], out=(0, 0, s))
        for q, wd in ((-.55, .018), (.1, .026), (.62, .016)):   # bright current lines
            if (i + int(q * 10)) % 4:
                o = out.normalized() * .006
                face(RUNE, [Z(a, t0 * q + wd) + o, Z(b, t1 * q + wd) + o, Z(b, t1 * q - wd) + o, Z(a, t0 * q - wd) + o], out=out)
    for x, z, l in ((-1.2, .1, .4), (-.75, -.08, .5), (-.35, .06, .35), (-.95, -.12, .22), (-.12, -.05, .2)):
        yy = lambda q: lift(q) + .146 - .01 * (q - x0) / 1.6
        face(RUNE, [(x, yy(x), zc + z + .01), (x + l, yy(x + l), zc + z + .008), (x + l, yy(x + l), zc + z - .008), (x, yy(x), zc + z - .01)], out=(0, 1, 0))
    n = 14                                             # pool at the foot
    lo = [V(hub.x + .24 + 1.0 * sin(tau * k / n) * rng.uniform(.9, 1), 0, hub.z + .08 + .52 * cos(tau * k / n) * rng.uniform(.9, 1)) for k in range(n)]
    c = V(hub.x + .24, 0, hub.z + .08)
    hi = [c + (p - c) * .94 + V(0, .035, 0) for p in lo]
    for k in range(n):
        j = (k + 1) % n
        face(WATER, [lo[k], lo[j], hi[j], hi[k]])
        if k % 4 != 3:
            f = [c + (hi[q] - c) * e + V(0, .004, 0) for q, e in ((k, .84), (j, .84), (j, .80), (k, .80))]
            face(RUNE, f, out=(0, 1, 0))
    face(WATER, hi)

    part('Mill_Shore')
    for x, z, rr, h in ((1.18, .02, .21, .34), (1.08, .74, .19, .22), (-1.02, .10, .15, .22), (-.42, .78, .17, .2), (1.14, -.55, .24, .42), (-.62, -.02, .16, .28)):
        rock(x, z, rr, h)
    cluster(1.25, .03, .42, .30, True, 4, True)
    cluster(-.72, .0, .56, .28, False, 4, True)
    for x, z, s in ((-1.15, -.3, .13), (-.3, -.22, .14), (.62, -.26, .15), (.9, -.7, .12), (-.8, -.75, .14)):
        moss(x, 1.905, z, s, .04, stretch=1.3)
    for x, l, wd in ((-1.24, .20, .1), (-1.15, .13, .08), (-.42, .24, .11), (-.31, .16, .09), (.60, .28, .12), (.71, .16, .08)):
        drip(x, 1.90, Z1 + .085, l, wd)
    for x, l in ((-1.05, .14), (-.42, .11), (-.1, .16)):
        drip(x, lift(x) + .02, zc + hw + .032, l, .08)
    for x, q in ((-.9, .07), (-.3, .06)):
        moss(x, lift(x) + .266, zc + hw, q * .6, .018, stretch=2)


ASSETS = [
    ('cove_wizard_rowboat_v4', rowboat, 'Wizard rowboat'),
    ('cove_lighthouse_beacon_v4', lighthouse, 'Lighthouse beacon'),
    ('cove_fishing_shrine_v4', shrine, 'Fishing shrine'),
    ('cove_sunken_ship_rib_v4', wreck, 'Sunken ship ribs'),
    ('cove_floating_buoy_v4', buoy, 'Floating bell-buoy'),
    ('cove_waterwheel_mill_v4', mill, 'Waterwheel mill'),
]


# ---------------------------------------------------------------- export

def finish(name):
    low = min(p.y for _, faces in parts.values() for _, pts, _, _ in faces for p in pts)
    assert abs(low) < .06, f'{name}: modelled {low:.3f} m off the ground'
    for key, (pivot, faces) in parts.items():          # settle exactly on y = 0
        parts[key] = (pivot - V(0, low, 0), [(m, [p - V(0, low, 0) for p in pts], uv, s) for m, pts, uv, s in faces])
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    objs = [root]
    for key, (pivot, faces) in parts.items():
        verts, polys, uv, ids, slots, soft, weld = [], [], [], [], [], [], {}
        for m, pts, coords, smooth in faces:
            if m not in slots:
                slots.append(m)
            idx = []
            for p in pts:
                k = (smooth, round(p.x, 4), round(p.y, 4), round(p.z, 4)) if smooth else None
                if k and k in weld:
                    idx.append(weld[k])
                    continue
                if k:
                    weld[k] = len(verts)
                idx.append(len(verts))
                verts.append(bc(p - pivot))
            polys.append(idx)
            uv.extend(coords)
            ids.append(slots.index(m))
            soft.append(bool(smooth))
        me = bpy.data.meshes.new(key)
        me.from_pydata(verts, [], polys)
        for s in slots:
            me.materials.append(mats[s])
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', soft)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for p in uv for c in p])
        me.update()
        o = bpy.data.objects.new(key, me)
        o.location = bc(pivot)
        o.parent = root
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def build(only):
    OUT.mkdir(parents=True, exist_ok=True)
    bad = []
    for i, (name, make, _) in enumerate(ASSETS):
        if only and name not in only:
            continue
        rng.seed(1444 + i)
        make()
        objs = finish(name)
        tris, lo, hi = 0, V(9, 9, 9), V(-9, -9, -9)
        for o in objs[1:]:
            tris += len(o.data.loop_triangles) or sum(len(p.vertices) - 2 for p in o.data.polygons)
            for v in o.data.vertices:
                p = v.co + o.location
                q = (p.x, p.z, -p.y)
                lo, hi = V(*map(min, lo, q)), V(*map(max, hi, q))
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        path = OUT / (name + '.glb')
        bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_lights=False,
                                  export_cameras=False, export_animations=False, export_yup=True, export_materials='EXPORT',
                                  export_image_format='JPEG', export_image_quality=88)
        size = hi - lo
        print(f'BUILT {name}: {tris} tris, {size.x:.2f} x {size.y:.2f} x {size.z:.2f} m, min.y {lo.y:.4f}, '
              f'centre x {(lo.x + hi.x) / 2:.2f} z {(lo.z + hi.z) / 2:.2f}, {path.stat().st_size // 1024} KB')
        if not BUDGET[0] <= tris <= BUDGET[1]:
            print('   OVER BUDGET', {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs[1:]})
            bad.append(name)
        for o in objs:
            bpy.data.objects.remove(o, do_unlink=True)
    assert not bad, f'outside {BUDGET} tris: {bad}'


# ---------------------------------------------------------------- photography, from the exported files

WARM, ICE = (1, .48, .15), (.22, .72, 1)


def studio(w, h, samples=16):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    sc.cycles.device = 'CPU'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            sc.cycles.device = 'GPU'
    except Exception as e:
        print('OptiX unavailable, rendering on CPU:', e)
    print('CYCLES DEVICE', sc.cycles.device)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    world = bpy.data.worlds.new('Dusk')
    sc.world = world
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new('ShaderNodeBackground')
    out = nt.nodes.new('ShaderNodeOutputWorld')
    ray = nt.nodes.new('ShaderNodeLightPath')
    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    c = [s for s in mix.inputs if s.type == 'RGBA']
    c[0].default_value = (.30, .31, .60, 1)
    c[1].default_value = (.016, .014, .062, 1)
    nt.links.new(ray.outputs['Is Camera Ray'], mix.inputs[0])
    nt.links.new(next(s for s in mix.outputs if s.type == 'RGBA'), bg.inputs[0])
    bg.inputs[1].default_value = .75
    nt.links.new(bg.outputs[0], out.inputs[0])
    try:                                               # a little halation round the lamps
        g = bpy.data.node_groups.new('Halation', 'CompositorNodeTree')
        g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, go = [g.nodes.new(t) for t in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput')]
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value = 1.6
        gl.inputs['Strength'].default_value = .30
        gl.inputs['Size'].default_value = .45
        g.links.new(rl.outputs[0], gl.inputs[0])
        g.links.new(gl.outputs[0], go.inputs[0])
        sc.compositing_node_group = g
    except Exception as e:
        print('no halation:', e)
    return sc


def aim(o, eye, target):
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - bc(eye)).to_track_quat('-Z', 'Y').to_euler()


def light(pos, power, col, size=1., target=None, sun=False):
    d = bpy.data.lights.new('Proof', 'SUN' if sun else 'AREA' if target else 'POINT')
    d.energy, d.color = power, col
    if sun:
        d.angle = .2
    elif target:
        d.shape, d.size = 'DISK', size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new('Proof', d)
    bpy.context.collection.objects.link(o)
    aim(o, pos, target or (0, 0, 0))
    return o


def camera(sc, eye, target, lens=None, ortho=None):
    d = bpy.data.cameras.new('Cam')
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    aim(o, eye, target)
    if ortho:
        d.type, d.ortho_scale = 'ORTHO', ortho
    else:
        d.lens = lens
    sc.camera = o
    return o


def place(name, pos=(0, 0, 0), yaw=0):
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    objs = list(bpy.context.selected_objects)
    move = Matrix.Translation(bc(pos)) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in objs:
        if not o.parent:
            o.matrix_world = move @ o.matrix_world
    return objs


def plain(name, col, rough, metal=0, emit=0):
    m = bpy.data.materials.new(name)
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    if emit:
        p.inputs['Emission Color'].default_value = (*col, 1)
        p.inputs['Emission Strength'].default_value = emit
    return m


def slab(m, x, y, z, w, h, d, bevel=0):
    """Scenery for the plate only; never exported."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=bc((x, y + h / 2, z)))
    o = bpy.context.object
    o.scale = (w, d, h)
    o.data.materials.append(m)
    return o


def close(folder, only):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    views = {'cove_wizard_rowboat_v4': (115, 28, 3.5, .5), 'cove_lighthouse_beacon_v4': (24, 10, 5.9, 2.6), 'cove_fishing_shrine_v4': (22, 9, 3.3, 1.25),
             'cove_sunken_ship_rib_v4': (18, 20, 4.2, .75), 'cove_floating_buoy_v4': (20, 14, 2.8, 1.2), 'cove_waterwheel_mill_v4': (28, 12, 3.8, 1.5)}
    for name, (yaw, pitch, size, y) in views.items():
        if only and name not in only:
            continue
        for flip in (0, 1, 2):
            sc = studio(1100, 1000 if flip else 1000, 24)
            objs = place(name)
            slab(plain('Floor', (.10, .10, .22), .8), 0, -.1, 0, 60, .1, 60)
            light((6, 9, 7), 3.0, (.86, .84, 1), target=(0, 0, 0), sun=True)
            light((-6, 4, -5), 500, (.35, .45, 1), 3, (0, 1, 0))
            light((-4, 3, 6), 260, (.75, .45, 1), 3, (0, 1, 0))
            if flip == 1:                              # red wherever the camera sees the back of a face
                for o in objs:
                    if o.type != 'MESH':
                        continue
                    for s in o.material_slots:
                        nt = s.material.node_tree
                        end = next(v for v in nt.nodes if v.type == 'OUTPUT_MATERIAL')
                        geo, mx, red = [nt.nodes.new(t) for t in ('ShaderNodeNewGeometry', 'ShaderNodeMixShader', 'ShaderNodeEmission')]
                        red.inputs[0].default_value = (1, 0, 0, 1)
                        red.inputs[1].default_value = 6
                        gry = nt.nodes.new('ShaderNodeBsdfDiffuse')
                        nt.links.new(geo.outputs['Backfacing'], mx.inputs[0])
                        nt.links.new(gry.outputs[0], mx.inputs[1])
                        nt.links.new(red.outputs[0], mx.inputs[2])
                        nt.links.new(mx.outputs[0], end.inputs[0])
            a, b = radians(yaw + (150 if flip == 2 else 0)), radians(pitch)
            eye = V(sin(a) * cos(b), sin(b), cos(a) * cos(b)) * 14 + V(0, y, 0)
            camera(sc, eye, (0, y, 0), ortho=size)
            sc.render.filepath = str(folder / (name + ('', '_backs', '_rear')[flip] + '.png'))
            bpy.ops.render.render(write_still=True)


def sheet():
    sc = studio(1600, 900, 16)
    water = plain('Tide', (.012, .055, .105), .16)
    stone_m = plain('Quay', (.10, .085, .19), .82)
    # one cove: three pieces up on the quay, three down on the strand
    Q = .95
    slab(water, 0, -.35, 0, 90, .3, 90)
    slab(stone_m, 0, -.3, 3.3, 14.2, .3, 3.4)
    slab(stone_m, 0, -.3, -3.1, 14.2, Q + .3, 5.6)
    spots = [('cove_fishing_shrine_v4', (-4.15, Q, -1.55), 12), ('cove_lighthouse_beacon_v4', (0, Q, -2.0), 8),
             ('cove_waterwheel_mill_v4', (4.05, Q, -1.55), -14), ('cove_sunken_ship_rib_v4', (-4.0, 0, 3.15), 10),
             ('cove_floating_buoy_v4', (-.35, 0, 3.35), 18), ('cove_wizard_rowboat_v4', (3.75, 0, 3.2), 68)]
    tris = {}
    for name, pos, yaw in spots:
        objs = place(name, pos, yaw)
        tris[name] = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == 'MESH')
        assert not [o for o in objs if o.type == 'LIGHT']
    light((9, 14, 12), 2.6, (.84, .84, 1), target=(0, 0, 0), sun=True)
    light((-10, 7, -9), 1500, (.34, .44, 1), 5, (0, 2, 0))
    light((9, 6, -9), 1100, (.62, .34, 1), 5, (1, 2, 0))
    light((-7, 5, 11), 520, (.80, .60, 1), 5, (-1, 1, 1))
    for p, e, c in [((.0, Q + 3.9, -1.1), 45, WARM), ((.75, Q + 1.3, -.65), 16, WARM), ((-3.75, Q + 1.0, -.6), 16, WARM), ((3.0, Q + 2.6, -.5), 22, WARM),
                    ((4.6, .75, 3.5), 9, WARM), ((-4.2, .7, 3.9), 14, ICE), ((-.35, 2.2, 3.8), 8, ICE), ((-4.6, Q + 1.5, -.5), 9, ICE), ((4.6, Q + .6, -.3), 9, ICE)]:
        light(p, e, c, .25)
    eye, look = V(0, 6.9, 21), V(0, 2.46, 0)
    cam = camera(sc, eye, look, lens=59)
    # captions ride on the camera
    font = {'Name': plain('InkA', (.95, .80, .52), 1, 0, 1.0), 'Note': plain('InkB', (.45, .75, .85), 1, 0, .8)}

    def caption(text, x, y, size, ink, align='CENTER'):
        c = bpy.data.curves.new('Caption', 'FONT')
        c.body, c.size, c.align_x = text, size, align
        c.materials.append(font[ink])
        o = bpy.data.objects.new('Caption', c)
        bpy.context.collection.objects.link(o)
        o.parent = cam
        o.location = (x, y, -10)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
    label = {n: t for n, _, t in ASSETS}
    half = 10 * 18 / 59                                # half the frame width, ten metres out
    caption('WAYSTONE COVE', -half + .16, 1.50, .15, 'Name', 'LEFT')
    caption('Sheet 12  /  v4 pack  /  Cycles, from exported GLBs', -half + .16, 1.37, .075, 'Note', 'LEFT')
    bpy.context.view_layer.update()
    inv = cam.matrix_world.inverted()
    for name, pos, yaw in spots:
        front = pos[1] == 0
        p = inv @ bc((pos[0], 0 if front else Q, (4.78 if front else -.38)))
        k = -10 / p.z
        caption(label[name], p.x * k, p.y * k - (.045 if front else .085), .088, 'Name')
        caption(f'{tris[name]:,} tris', p.x * k, p.y * k - (.135 if front else .175), .068, 'Note')
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('SHEET', SHEET, sc.cycles.device, tris)


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = dict(w.split('=', 1) for w in words if '=' in w)
    only = set(opts.get('only', '').split(',')) - {''}
    flags = {w for w in words if '=' not in w} or ({'build', 'sheet'} if not opts else set())
    try:
        if 'build' in flags:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            build(only)
        if 'close' in opts:
            close(opts['close'], only)
        if 'sheet' in flags:
            sheet()
        print('COVE PACK DONE')
    except Exception:
        traceback.print_exc()
        sys.exit(1)
