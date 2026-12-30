"""Pack 10: modular environmental & architectural kits.

  blender --background --factory-startup --python build_modular_kits_pack.py [-- build,sheet,preview,winding]

build    six GLBs into cozy_lab/assets/models_v4_pack/modular_kits
sheet    1600x900 Cycles lineup, rendered from the exported GLBs
preview  one close render per kit into the system temp folder (not a deliverable)
winding  same, with back faces painted red

Coordinates are Godot metres: X right, Y up, +Z towards the viewer.
"""
import bpy, bmesh, math, random, sys, os, tempfile
import numpy as np
from math import sin, cos, pi, tau
from pathlib import Path
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
ROOT = LAB.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/modular_kits'
SHEET = ROOT / 'docs/phase7_asset_pack/sheet_10_modular_kits.png'
TMP = Path(tempfile.gettempdir()) / 'modular_kits_preview'
BUDGET = (600, 4200)


def H(code, k=1.0):
    """sRGB hex to linear RGB."""
    return tuple(min(1, k * ((v / 255) ** 2.2)) for v in bytes.fromhex(code))


def mul(a, b):
    return tuple(x * y for x, y in zip(a, b)) if isinstance(b, tuple) else tuple(x * b for x in a)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# ---------------------------------------------------------------- materials
# name: texture, metallic, roughness, emission colour, emission strength, two-sided.
# Colour lives in COLOR_0 (tint, per-stone variation, painted edges, ground occlusion).
MATS = {
    'Ashlar':     ('trim_stone', 0, .74, None, 0, 0),
    'Fieldstone': ('castle_brick', 0, .84, None, 0, 0),
    'Porphyry':   ('amethyst_stone', 0, .8, None, 0, 0),
    'Walnut':     ('plank_wood', 0, .7, None, 0, 0),
    'Blossom':    ('violet_foliage', 0, .85, None, 0, 0),
    'Burlap':     ('*weave', 0, .95, None, 0, 0),
    'Wrought':    (None, .7, .42, None, 0, 0),
    'Orichalcum': (None, .68, .32, 'ffb335', .16, 0),
    'Matte':      (None, 0, .88, None, 0, 0),
    'Greenery':   (None, 0, .8, None, 0, 1),
    'Honey':      (None, 0, .4, 'ff9226', 1.9, 0),
    'Flame':      (None, 0, .4, 'ffc25a', 5.0, 0),
    'Iolite':     (None, .1, .24, 'a04dff', .85, 0),
    'Runelight':  (None, .1, .24, '36dcff', 1.25, 0),
}


def relief(name, height, gain):
    h = height
    v = np.stack([gain * (np.roll(h, 1, 1) - np.roll(h, -1, 1)),
                  gain * (np.roll(h, 1, 0) - np.roll(h, -1, 0)), np.ones_like(h)], axis=2)
    v /= np.linalg.norm(v, axis=2)[:, :, None]
    px = np.ones((*h.shape, 4), 'f')
    px[:, :, :3] = .5 + .5 * v
    img = bpy.data.images.new(name, width=h.shape[1], height=h.shape[0], alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def make_materials():
    out = {}
    for name, (tex, metal, rough, glow, power, two) in MATS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = not two
        nt = m.node_tree
        p = nt.nodes.get('Principled BSDF')
        p.inputs['Metallic'].default_value = metal
        p.inputs['Roughness'].default_value = rough
        if glow:
            p.inputs['Emission Color'].default_value = (*H(glow), 1)
            p.inputs['Emission Strength'].default_value = power
        tint = nt.nodes.new('ShaderNodeVertexColor')
        tint.layer_name = 'Col'
        nm = None
        if tex == '*weave':
            y, x = np.mgrid[0:128, 0:128] * tau / 16
            nm = relief('burlap_weave', (np.where(np.sin(x / 2) * np.sin(y / 2) > 0, np.abs(np.sin(x)), np.abs(np.sin(y)))).astype('f'), .9)
        elif tex:
            img = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = img
            mix = nt.nodes.new('ShaderNodeMix')
            mix.data_type = 'RGBA'
            mix.blend_type = 'MULTIPLY'
            mix.inputs['Factor'].default_value = 1
            a, b = [s for s in mix.inputs if s.type == 'RGBA']
            nt.links.new(t.outputs['Color'], a)
            nt.links.new(tint.outputs['Color'], b)
            nt.links.new([s for s in mix.outputs if s.type == 'RGBA'][0], p.inputs['Base Color'])
            w, h = img.size
            px = np.array(img.pixels[:], 'f').reshape(h, w, 4)
            nm = relief(tex + '_relief', px[:, :, :3].mean(2) ** .55, 1.7)
        if not tex or tex == '*weave':
            nt.links.new(tint.outputs['Color'], p.inputs['Base Color'])
        if nm:
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = nm
            n = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(t.outputs['Color'], n.inputs['Color'])
            nt.links.new(n.outputs['Normal'], p.inputs['Normal'])
        out[name] = m
    return out


# ---------------------------------------------------------------- painted texture cells
# Pixel rectangles (x0, x1, y0, y1 from the top) of single painted bricks, so one block of
# geometry wears exactly one painted block.
TRIM = [(12, 175, 6, 118), (183, 345, 6, 118), (355, 508, 6, 118), (76, 262, 131, 247),
        (271, 420, 131, 247), (115, 262, 260, 376), (273, 487, 260, 374), (95, 278, 390, 505), (288, 445, 390, 505)]
BRICK = [(4, 126, 8, 54), (144, 250, 8, 54), (270, 385, 8, 54), (62, 172, 70, 116), (180, 286, 70, 116),
         (305, 425, 70, 116), (20, 118, 134, 184), (130, 236, 134, 184), (250, 400, 134, 184), (82, 178, 198, 244),
         (290, 415, 198, 244), (4, 114, 262, 312), (128, 232, 262, 312), (242, 340, 262, 312), (358, 505, 264, 312),
         (78, 188, 328, 376), (202, 334, 328, 376), (348, 470, 328, 376), (20, 156, 392, 438), (168, 282, 392, 438),
         (294, 415, 392, 438), (66, 200, 456, 502), (216, 316, 456, 502)]
PLANK = [(6, 74), (94, 160), (180, 248), (262, 330), (346, 416), (434, 502)]


def cell(c, s, t, inset=0):
    x0, x1, y0, y1 = c
    x0, x1, y0, y1 = x0 + inset, x1 - inset, y0 + inset, y1 - inset
    return ((x0 + (x1 - x0) * s) / 512, 1 - (y1 - (y1 - y0) * t) / 512)


# ---------------------------------------------------------------- geometry kernel
rng = random.Random(1447)
faces = {}
stack = [Matrix.Identity(4)]
part = 'Body'


class at:
    """Nested local frame."""
    def __init__(self, x=0, y=0, z=0, yaw=0, pitch=0, roll=0, s=1):
        self.m = Matrix.Translation((x, y, z)) @ Euler((pitch, yaw, roll), 'ZXY').to_matrix().to_4x4() @ Matrix.Scale(s, 4)

    def __enter__(self):
        stack.append(stack[-1] @ self.m)

    def __exit__(self, *a):
        stack.pop()


def face(m, pts, uv=None, col=(1, 1, 1), n=None):
    """n: optional outward hint, the face is flipped to agree with it."""
    pts = [Vector(p) for p in pts]
    cols = list(col) if isinstance(col[0], (tuple, list)) else [col] * len(pts)
    uv = list(uv) if uv else None
    norm = Vector((0, 0, 0))
    for a, b in zip(pts, pts[1:] + pts[:1]):
        norm += a.cross(b)
    if norm.length < 1e-9:
        return
    if n is not None and norm.dot(Vector(n)) < 0:
        pts.reverse(); cols.reverse(); norm.negate()
        if uv: uv.reverse()
    if uv is None:
        ax = max(range(3), key=lambda j: abs(norm[j]))
        uv = [((p.z if ax == 0 else p.x) / 1.7, (-p.z if ax == 1 else p.y) / 1.7) for p in pts]
    M = stack[-1]
    faces.setdefault(part, []).append((m, [M @ p for p in pts], uv, cols))


def ring(y, r, n, turn=0, x=0, z=0):
    return [Vector((x + r * sin(k * tau / n + turn), y, z + r * cos(k * tau / n + turn))) for k in range(n)]


def lathe(m, prof, n=8, turn=0, col=(1, 1, 1), cap=True, base=False, uvc=None, inset=0, x=0, z=0, wob=None):
    """prof: (y, r) or (y, r, colour). uvc wraps each facet in one painted cell."""
    rows, cs = [], []
    for e in prof:
        rows.append(ring(e[0], e[1], n, turn, x, z))
        cs.append(mul(e[2], col) if len(e) > 2 else col)
    if wob:
        rows = [[wob(p, i, k) for k, p in enumerate(r)] for i, r in enumerate(rows)]
    ln = [0]
    for a, b in zip(prof, prof[1:]):
        ln.append(ln[-1] + math.hypot(a[0] - b[0], a[1] - b[1]))
    ln = [v / ln[-1] for v in ln]
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        for k in range(n):
            j = (k + 1) % n
            uv = [cell(uvc, s, t, inset) for s, t in ((0, ln[i]), (1, ln[i]), (1, ln[i + 1]), (0, ln[i + 1]))] if uvc else \
                 [(s * 4 / n, t * 1.6) for s, t in ((k, ln[i]), (k + 1, ln[i]), (k + 1, ln[i + 1]), (k, ln[i + 1]))]
            pts, cc = [a[k], a[j], b[j], b[k]], [cs[i], cs[i], cs[i + 1], cs[i + 1]]
            if prof[i][1] < 1e-5: pts, uv, cc = pts[1:], uv[1:], cc[1:]
            elif prof[i + 1][1] < 1e-5: pts, uv, cc = pts[:3], uv[:3], cc[:3]
            face(m, pts, uv, cc)
    flat = lambda r: [cell(uvc, .5 + .5 * sin(k * tau / n), .5 + .5 * cos(k * tau / n), inset + 6) for k in range(n)] if uvc else None
    if cap and prof[-1][1] > 1e-5: face(m, rows[-1], flat(0), cs[-1])
    if base and prof[0][1] > 1e-5: face(m, rows[0][::-1], flat(0), cs[0])


def tube(m, path, r, n=5, col=(1, 1, 1), closed=False, caps=True, uvc=None, flat=1):
    """Swept tube, r may be a list; flat squashes it along the frame's second axis."""
    path = [Vector(p) for p in path]
    N = len(path)
    rs = r if isinstance(r, (list, tuple)) else [r] * N
    cs = col if isinstance(col[0], (tuple, list)) else [col] * N
    tang = []
    for i in range(N):
        a = path[(i - 1) % N] if closed or i else path[0]
        b = path[(i + 1) % N] if closed or i < N - 1 else path[-1]
        tang.append((b - a).normalized())
    u = tang[0].cross(Vector((0, 0, 1)))
    if u.length < .1: u = tang[0].cross(Vector((0, 1, 0)))
    u.normalize()
    rows = []
    for i in range(N):
        u = (u - tang[i] * u.dot(tang[i])).normalized()
        w = tang[i].cross(u)
        rows.append([path[i] + (u * cos(k * tau / n) + w * sin(k * tau / n) * flat) * rs[i] for k in range(n)])
    for i in range(N if closed else N - 1):
        a, b, j2 = rows[i], rows[(i + 1) % N], (i + 1) % N
        shift = 0
        if closed and i == N - 1:
            shift = min(range(n), key=lambda s: sum((a[k] - b[(k + s) % n]).length for k in range(n)))
        for k in range(n):
            j = (k + 1) % n
            uv = [cell(uvc, s, t) for s, t in ((k / n, i / N), ((k + 1) / n, i / N), ((k + 1) / n, (i + 1) / N), (k / n, (i + 1) / N))] if uvc else None
            pts = [a[k], a[j], b[(j + shift) % n], b[(k + shift) % n]]
            face(m, pts, uv, [cs[i], cs[i], cs[j2], cs[j2]])
    if caps and not closed:
        if rs[0] > 1e-3: face(m, rows[0][::-1], None, cs[0])
        if rs[-1] > 1e-3: face(m, rows[-1], None, cs[-1])


def hexa(m, c8, ch=.02, col=(1, 1, 1), sit=False, uvc=None, carve=True, edge=1.35, grain=None):
    """Chamfered hexahedron. c8[(sx,sy,sz)] with signs 0/1. sit drops the hidden underside."""
    c8 = {k: Vector(v) for k, v in c8.items()}
    mid = sum(c8.values(), Vector()) / 8
    size = [sum((c8[tuple(1 if a == i else v for a, v in enumerate(k))] - c8[k]).length for k in c8 if k[i] == 0) / 4 for i in range(3)]
    ch = min(ch, min(size) * .3)
    V, P = {}, {}
    for k, p in c8.items():
        d = []
        for i in range(3):
            q = c8[tuple(1 - v if a == i else v for a, v in enumerate(k))]
            d.append((q - p).normalized() * ch)
        if sit and k[1] == 0: d[1] = Vector()
        for i in range(3):
            V[k, i] = p + sum((d[j] for j in range(3) if j != i), Vector())
            P[k, i] = [k[j] + (0 if j == i or (sit and k[1] == 0 and j == 1) else (1 - 2 * k[j]) * ch / max(size[j], 1e-6)) for j in range(3)]

    def emit(keys, ax, tone):
        pts = [V[k] for k in keys]
        uv = None
        if uvc:
            uv = []
            for k in keys:
                s, h, t = P[k]
                if grain is not None:           # planks: the grain follows the long axis
                    l = P[k][grain]
                    o = P[k][[j for j in range(3) if j not in (grain, ax)][0]] if ax != grain else t
                    uv.append(cell(uvc, o, l if ax != grain else s * .15))
                else:
                    a, b = ((s, h), (s, t), (t, h))[{2: 0, 1: 1, 0: 2}[ax]]
                    uv.append(cell(uvc, a, b, 0 if carve and ax != 1 else (30 if carve else 7)))
        c = sum(pts, Vector()) / len(pts)
        face(m, pts, uv, mul(col, tone) if tone <= 1 else tuple(min(1, v * tone) for v in col), n=c - mid)

    cyc = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for ax in range(3):
        o = [j for j in range(3) if j != ax]
        for s in (0, 1):
            if sit and ax == 1 and s == 0: continue
            keys = []
            for a, b in cyc:
                k = [0, 0, 0]; k[ax] = s; k[o[0]] = a; k[o[1]] = b
                keys.append((tuple(k), ax))
            emit(keys, ax, 1)
    if ch < 1e-4: return
    for ax in range(3):                         # edges running along ax
        o = [j for j in range(3) if j != ax]
        for a, b in cyc:
            k0 = [0, 0, 0]; k0[o[0]] = a; k0[o[1]] = b
            k1 = list(k0); k1[ax] = 1
            k0, k1 = tuple(k0), tuple(k1)
            if sit and ax != 1 and k0[1] == 0: continue
            emit([(k0, o[0]), (k1, o[0]), (k1, o[1]), (k0, o[1])], 2 if 2 in o else o[0], edge)
    for k in c8:
        if sit and k[1] == 0: continue
        emit([(k, 0), (k, 1), (k, 2)], 2, edge)


def block(m, x, y, z, w, h, d, ch=.02, col=(1, 1, 1), jit=0, taper=(1, 1), **kw):
    """Chamfered box standing on y."""
    c = {}
    for sx in (0, 1):
        for sy in (0, 1):
            for sz in (0, 1):
                tx, tz = taper if sy else (1, 1)
                c[sx, sy, sz] = (x + (sx - .5) * w * tx + rng.uniform(-jit, jit), y + sy * h + (rng.uniform(-jit, jit) if y + sy > .01 else 0),
                                 z + (sz - .5) * d * tz + rng.uniform(-jit, jit))
    hexa(m, c, ch, col, **kw)


def ashlar(x, y, z, w, h, d, tint=None, ch=.022, sit=True, **kw):
    t = tint or STONE
    block('Ashlar', x, y, z, w, h, d, ch, mul(t, rng.uniform(.84, 1)), sit=sit, uvc=rng.choice(TRIM), **kw)


def plank(a, b, w, h, up=(0, 1, 0), ch=.008, col=(1, 1, 1), cut=0, end=1):
    """Timber from a to b. cut slants the lower edge of both ends, end narrows the far one."""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    v = Vector(up); v = (v - t * v.dot(t)).normalized()
    s = v.cross(t)
    c = {}
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                e = end if i else 1
                c[i, j, k] = (b if i else a) + v * (j - .5) * h * e + s * (k - .5) * w * e + t * ((1 if i else -1) * (cut if j else 0))
    l = rng.choice(PLANK)
    y0 = rng.uniform(0, 512 - min(500, (b - a).length * 230 + 40))
    hexa('Walnut', c, ch, mul(col, rng.uniform(.82, 1)), uvc=(l[0], l[1], y0, y0 + min(500, (b - a).length * 230 + 40)), grain=0, edge=1.3)


def hull(m, pts, col, bev=.02, scale=1.5, jag=.16):
    """Convex rock with bevelled, painted edges; faces towards the sky catch the light."""
    bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    junk = list({v for v in r['geom_interior'] + r['geom_unused'] if isinstance(v, bmesh.types.BMVert)})
    if junk: bmesh.ops.delete(bm, geom=junk, context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=.16, verts=bm.verts[:], edges=bm.edges[:])
    trim = set()
    if bev:
        low = lambda e: all(v.co.y < 1e-4 for v in e.verts)
        r = bmesh.ops.bevel(bm, geom=[e for e in bm.edges if not low(e)], offset=bev, segments=1, affect='EDGES', clamp_overlap=True)
        trim = set(r['faces'])
    bm.normal_update()
    mid = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    ox, oy = rng.random(), rng.random()
    for f in bm.faces:
        n = f.normal
        if n.dot(f.calc_center_median() - mid) < 0: n = -n
        if n.y < -.9 and f.calc_center_median().y < .01: continue
        ax = max(range(3), key=lambda j: abs(n[j]))
        uv = [((v.co.z if ax == 0 else v.co.x) / scale + ox, (-v.co.z if ax == 1 else v.co.y) / scale + oy) for v in f.verts]
        tone = (.62 + .34 * max(0, n.y) + .12 * n.z) * rng.uniform(1 - jag, 1)
        c = tuple(min(1, v * (tone * 1.45 + .12 if f in trim else tone)) for v in col)
        face(m, [v.co for v in f.verts], uv, c, n=n)
    bm.free()


def crescent(m, r, w, t, N=14, L=2.35, col=(1, 1, 1), x=0, y=0, z=0, roll=0):
    """Ridge-backed crescent moon in the XY plane, horns up, w wide at the belly."""
    c, s = -r * cos(L), r * sin(L)
    e = (r * r - (r - w) ** 2) / (2 * (r - w + c))
    q = e + r - w
    pm = math.atan2(s, e - c)
    out = [Vector((r * sin(L * k), -r * cos(L * k), 0)) for k in [i * 2 / N - 1 for i in range(N + 1)]]
    inn = [Vector((q * sin(pm * k), e - q * cos(pm * k), 0)) for k in [i * 2 / N - 1 for i in range(N + 1)]]
    with at(x, y, z, roll=roll):
        for sg in (1, -1):
            hi = [(a + b) / 2 + Vector((0, 0, sg * t / 2 * min(1, 2.2 * (a - b).length / w))) for a, b in zip(out, inn)]
            for i in range(N):
                for a, b, k in ((out, hi, .78), (hi, inn, 1)):
                    face(m, [a[i], a[i + 1], b[i + 1], b[i]], None, mul(col, k), n=(0, 0, sg))


def starburst(m, r, t, pts=8, inner=.4, col=(1, 1, 1), x=0, y=0, z=0):
    tips = [Vector((x + sin(k * pi / pts) * r * (inner if k % 2 else (1 if k % 4 == 0 else .66)), y + cos(k * pi / pts) * r * (inner if k % 2 else (1 if k % 4 == 0 else .66)), z)) for k in range(2 * pts)]
    for sg in (1, -1):
        for k in range(2 * pts):
            face(m, [(x, y, z + sg * t / 2), tips[k - 1], tips[k]], None, mul(col, 1 if k % 2 else .7), n=(0, 0, sg))


def crystal(p, d, l, r, m='Iolite', n=6):
    d = Vector(d).normalized()
    q = d.to_track_quat('Y', 'Z').to_matrix().to_4x4()
    stack.append(stack[-1] @ Matrix.Translation(p) @ q)
    a, b, c = {'Iolite': ('4a1690', '9a4cf0', 'ecc8ff'), 'Runelight': ('0f5f86', '37c5ea', 'd8fbff')}[m]
    lathe(m, [(0, r * .72, H(a)), (l * .66, r, H(b)), (l, 0, H(c))], n, rng.random(), cap=False)
    stack.pop()


def soup_bvh(only=None):
    vs, ps = [], []
    for part_faces in faces.values():
        for m, pts, _, _ in part_faces:
            if only and m not in only: continue
            ps.append(tuple(range(len(vs), len(vs) + len(pts))))
            vs.extend(pts)
    return BVHTree.FromPolygons(vs, ps)


MOSS = [H('0e3d2c'), H('1f7a48'), H('5cc35a')]


def moss(bvh, x, z, rx, rz, top=9, h=.05, drop=.16, n=9, rows=3):
    """Cushion draped over whatever is below, hanging over the edges it meets."""
    hit = bvh.ray_cast(Vector((x, top, z)), Vector((0, -1, 0)))[0]
    if hit is None: hit = Vector((x, 0, z))
    cy = hit.y
    a0 = rng.random() * tau
    prev = [Vector((x, cy + h, z))]
    pc = [MOSS[2]]
    wob = [rng.uniform(.72, 1.12) for _ in range(n)]
    for i in range(1, rows + 1):
        f = i / rows
        row = []
        for k in range(n):
            a = a0 + k * tau / n + (i % 2) * .3
            px, pz = x + rx * f * wob[k] * sin(a), z + rz * f * wob[k] * cos(a)
            g = bvh.ray_cast(Vector((px, cy + .16, pz)), Vector((0, -1, 0)))[0]
            gy = max(g.y if g else -9, cy - drop * wob[k], 0)
            row.append(Vector((px, gy + (h * (1 - f * f) * rng.uniform(.7, 1.3) if i < rows else -.006), pz)))
        cc = [lerp(MOSS[2], MOSS[0], f ** 1.3 * rng.uniform(.8, 1.1)) for _ in row]
        for k in range(n):
            j = (k + 1) % n
            if i == 1: face('Greenery', [prev[0], row[k], row[j]], None, [pc[0], cc[k], cc[j]], n=(0, 1, 0))
            else: face('Greenery', [prev[k], row[k], row[j], prev[j]], None, [pc[k], cc[k], cc[j], pc[j]])
        prev, pc = row, cc
    return Vector((x, cy + h * .6, z))


def tuft(p, s=.14, n=6, spread=.8, lo='0e4a34', hi='7be06a'):
    for k in range(n):
        a = k * tau / n + rng.uniform(-.5, .5)
        d = Vector((sin(a), 0, cos(a)))
        w = Vector((d.z, 0, -d.x)) * s * .075
        l = s * rng.uniform(.7, 1.15)
        p0 = Vector(p) + d * s * .08
        p1 = p0 + d * l * .22 * spread + Vector((0, l * .6, 0))
        p2 = p0 + d * l * .66 * spread + Vector((0, l, 0))
        c0, c1, c2 = H(lo), lerp(H(lo), H(hi), .5), H(hi)
        face('Greenery', [p0 - w, p0 + w, p1 + w, p1 - w], None, [c0, c0, c1, c1])
        face('Greenery', [p1 - w, p1 + w, p2], None, [c1, c1, c2])


IVY = [H('11583a'), H('1d8048'), H('3aa556'), H('176b58')]
VIO = [H('6a2bc4'), H('8f45e6'), H('b56af5'), H('5136b8')]


def leaf(p, out, size, violet=False, down=.55):
    """Folded leaf growing from p, facing out, drooping."""
    p, out = Vector(p), Vector(out).normalized()
    side = out.cross(Vector((0, 1, 0)))
    side = side.normalized() if side.length > .1 else Vector((cos(p.x * 40), 0, sin(p.x * 40)))
    tipd = (side * rng.uniform(-.9, .9) + Vector((0, -down, 0)) + out * rng.uniform(.15, .6)).normalized()
    w = tipd.cross(out)
    w = w.normalized() if w.length > .1 else side
    n = w.cross(tipd)
    if n.dot(out) < 0: n.negate()
    b, t = p + out * .012, p + out * .012 + tipd * size
    c = rng.choice(VIO if violet else IVY)
    lo, hi = mul(c, .5), tuple(min(1, v * 1.5 + .02) for v in c)
    if violet:
        for s in (-1, 1):
            face('Greenery', [b, b.lerp(t, .45) + w * s * size * .32 + n * size * .13, t], None, [lo, c, hi], n=n)
    else:
        for s in (-1, 1):
            face('Greenery', [b, b.lerp(t, .22) + w * s * size * .5 + n * size * .12, b.lerp(t, .5) + w * s * size * .2 + n * .02 * size, t], None, [lo, c, c, hi], n=n)


IRON, IRONHI, GOLD = H('3a2a58'), H('6d58a0'), H('ffb93f')
STONE, STONE2, AMETHYST = H('fff3dc'), H('d9cdd0'), H('d9a8ff')
TIMBER = H('fff0dc')
AMB, CORE = H('ff9c30'), H('ffd98a')


def lantern(s=1, hook=True, n=6):
    """Hexagonal storm lantern, .36 m to the finial at s=1, standing on the origin."""
    global part
    with at(s=s):
        lathe('Wrought', [(0, .075, IRON), (.018, .105, IRONHI), (.05, .085, IRON)], n)
        keep, part = part, 'Glow'
        lathe('Honey', [(.05, .07, AMB), (.2, .092, AMB)], n, cap=False)
        for k in range(n):
            a = (k + .5) * tau / n
            o, w = Vector((sin(a), 0, cos(a))), Vector((cos(a), 0, -sin(a)))
            r0, up = .0665, Vector((0, 1, 0)) + o * .127
            pt = lambda u, v: o * r0 + w * u + up * v + o * -.002 + Vector((0, .05, 0))
            face('Flame', [pt(-.013, .03), pt(.013, .03), pt(.021, .06), pt(0, .122), pt(-.021, .06)], None, CORE, n=o)
        part = keep
        for k in range(n):
            a = k * tau / n
            tube('Wrought', [(.082 * sin(a), .045, .082 * cos(a)), (.104 * sin(a), .205, .104 * cos(a))], .0095, 4, IRONHI, caps=False)
        lathe('Orichalcum', [(.198, .098, GOLD), (.202, .125, GOLD), (.216, .125, GOLD)], n, cap=False)
        lathe('Wrought', [(.21, .138, IRONHI), (.235, .098, IRON), (.275, .05, IRON), (.315, .026, IRONHI)], n, base=True)
        lathe('Orichalcum', [(.312, .014, GOLD), (.332, .026, GOLD), (.362, 0, GOLD)], 5, cap=False)
        if hook:
            tube('Wrought', [(.03 * cos(k * tau / 7), .375 + .03 * sin(k * tau / 7), 0) for k in range(7)], .007, 3, IRONHI, closed=True)


def chain(a, b, links, r=.024):
    a, b = Vector(a), Vector(b)
    l = (b - a).length / links
    for i in range(links):
        c = a.lerp(b, (i + .5) / links)
        tube('Wrought', [c + (Vector((cos(t) * r, 0, 0)) if i % 2 else Vector((0, 0, cos(t) * r))) + Vector((0, sin(t) * l * .62, 0))
                         for t in [k * tau / 6 for k in range(6)]], .0075, 3, IRONHI, closed=True)


# ---------------------------------------------------------------- 1 gothic fence
def fence():
    global part
    W = 1.6
    for i in range(4):                                       # footing and carved course
        ashlar(-.93 + i * .62, 0, 0, .612, .15, .46, STONE2)
    for i in range(3):
        ashlar(-.8267 + i * .8267, .15, 0, .815, .19, .34)
    for i in range(3):
        block('Porphyry', -.8267 + i * .8267, .34, 0, .8267, .075, .42, .022, AMETHYST, sit=False, uvc=(262, 372, 340, 460), carve=False)
    for s in (-1, 1):
        x = s * (W - .2)
        ashlar(x, 0, 0, .4, .2, .5, STONE2, ch=.03)
        ashlar(x, .2, 0, .33, .24, .4, ch=.03, taper=(.94, .94))
        block('Porphyry', x, .44, 0, .29, .62, .31, .035, AMETHYST, sit=True, uvc=(8, 120, 10, 150), carve=False, taper=(.88, .88))
        for sg in (1, -1):                                   # sunk panel with a gold moon
            crescent('Orichalcum', .075, .042, .035, 10, col=GOLD, x=x, y=.79, z=sg * .146, roll=-.5 * sg)
            starburst('Orichalcum', .03, .02, 4, .35, GOLD, x + .03 * sg, .835, sg * .142)
        ashlar(x, 1.06, 0, .37, .1, .39, ch=.03, sit=False)
        lathe('Ashlar', [(1.16, .235, STONE2), (1.2, .235, STONE), (1.36, .07, STONE)], 4, pi / 4, uvc=TRIM[4], x=x)
        lathe('Orichalcum', [(1.35, .062, GOLD), (1.375, .085, GOLD), (1.4, .05, GOLD)], 8, x=x)
        crystal((x, 1.39, 0), (0, 1, 0), .25, .062)
        for k in range(3):
            a = k * tau / 3 + .4
            crystal((x + .03 * sin(a), 1.39, .03 * cos(a)), (sin(a) * .55, 1, cos(a) * .55), .13, .032, n=5)
    # Railings. The tops sweep up to the moon.
    x1 = 1.27
    for y in (.52, 1.13):
        block('Wrought', 0, y - .02, 0, 2 * x1, .04, .05, .01, IRON)
    crest = lambda x: 1.34 + .22 * (1 - abs(x) / x1) ** 1.6
    R, cy = .36, .87
    xs = [s * (.45 + i * .147) for i in range(6) for s in (-1, 1)] + [-.225, 0, .225]
    for x in xs:
        h = 1.5 if x == 0 else crest(x)
        y0 = .415 if abs(x) > R else cy + math.sqrt(R * R - x * x)
        if abs(x) < R:
            tube('Wrought', [(x, .415, 0), (x, cy - math.sqrt(R * R - x * x), 0)], .0135, 5, IRON, caps=False)
        tube('Wrought', [(x, y0, 0), (x, h, 0)], .0135, 5, IRON, caps=False)
        k = 1.25 if x == 0 else 1
        lathe('Orichalcum', [(h - .012, .016, GOLD), (h + .008, .03, GOLD), (h + .028, .014, GOLD)], 6, x=x, cap=False)
        with at(x, h + .02, 0):                              # spear blade, flat like a leaf
            q = [Vector((0, 0, 0)), Vector((-.036 * k, .07 * k, 0)), Vector((0, .235 * k, 0)), Vector((.036 * k, .07 * k, 0))]
            for sg in (1, -1):
                o = Vector((0, .08 * k, sg * .017))
                for i in range(4):
                    face('Wrought', [o, q[i - 1], q[i]], None, IRONHI if i in (1, 2) else IRON, n=(0, .1, sg))
    # Scrolls between pickets under the top rail.
    for s in (-1, 1):
        for i in range(3):
            cx = s * (.45 + (i * 2 + .5) * .147)
            for v in (1, -1):
                pts = []
                for k in range(9):
                    t = k / 8 * 4.6
                    r = .062 * (1 - .13 * t)
                    pts.append((cx + v * s * (r * cos(t) - .0), .985 + .0 + v * (.068 + r * sin(t)) - v * .01, 0))
                tube('Wrought', pts, .0095, 3, IRONHI, caps=False)
            lathe('Orichalcum', [(.965, 0, GOLD), (.985, .022, GOLD), (1.005, 0, GOLD)], 5, x=cx)
    tube('Orichalcum', [(R * cos(k * tau / 28), cy + R * sin(k * tau / 28), 0) for k in range(28)], .022, 5, GOLD, closed=True)
    tube('Wrought', [((R - .05) * cos(k * tau / 24), cy + (R - .05) * sin(k * tau / 24), 0) for k in range(24)], .0095, 3, IRONHI, closed=True)
    crescent('Orichalcum', .235, .115, .085, 20, 2.45, GOLD, 0, cy - .015, 0, roll=-.42)
    starburst('Orichalcum', .098, .05, 8, .36, GOLD, .045, cy + .085, 0)
    for k in range(8):                                       # filigree curls tying moon to ring
        a = k * tau / 8 + .2
        pts = []
        for j in range(7):
            t = j / 6
            rr, aa = R - .055 - .07 * sin(t * pi * .9), a + t * .6
            pts.append((rr * sin(aa), cy + rr * cos(aa), 0))
        tube('Orichalcum', pts, [.004 + .007 * sin(pi * min(1, j / 6 + .1)) for j in range(7)], 3, GOLD, caps=False)
    keep, part = part, 'Glow'
    lathe('Iolite', [(cy - .285, 0, H('6a2ad0')), (cy - .262, .024, H('b878ff')), (cy - .235, 0, H('f0d8ff'))], 6)
    part = keep
    b = soup_bvh()
    for x, z, r in ((-1.33, .2, .13), (-.52, .19, .16), (1.0, .2, .15), (1.52, -.17, .12), (.15, -.19, .15)):
        moss(b, x, z, r, .09, .5, .035, .1, 8, 2)
    for x, z in ((-1.1, .25), (.45, .25), (1.18, .25), (-.2, -.25)):
        tuft((x, 0, z), .13, 5)


# ---------------------------------------------------------------- 2 sanctuary arch gate
def gate():
    global part
    a, sp, rise = 1.12, 2.02, 1.42
    c = (rise * rise - a * a) / (2 * a)
    R = a + c
    top = math.acos(c / R)
    D = .66
    for s in (-1, 1):
        X = s * 1.55
        ashlar(X, 0, 0, .9, .22, .92, STONE2, ch=.04)
        ashlar(X, .22, 0, .84, .13, .82, ch=.05, taper=(.95, .95))
        y = .35
        for i, h in enumerate((.29, .25, .3, .24, .28, .22)):
            if i % 2 == 0:
                ashlar(X, y, 0, .74, h, D, ch=.028)
            else:
                w = .32 if i % 4 == 1 else .42
                ashlar(X - s * (.37 - (.74 - w) / 2), y, 0, .74 - w, h, D - .02, ch=.028)
                block('Porphyry', X + s * (.37 - w / 2), y, 0, w, h, D + .03, .035, AMETHYST, sit=True, uvc=(262, 380, 330, 470), carve=False)
            y += h
        ashlar(X, y, 0, .84, .1, .8, ch=.035, sit=False)       # impost
        for z in (-.36, .36):                                  # amethyst colonettes on the jambs
            x = X - s * .36
            lathe('Ashlar', [(.35, .1, STONE2), (.42, .1, STONE), (.47, .065, STONE2)], 8, pi / 8, uvc=TRIM[5], inset=30, cap=False, x=x, z=z)
            lathe('Porphyry', [(.46, .056, AMETHYST), (1.74, .052, AMETHYST)], 8, pi / 8, uvc=(200, 236, 330, 480), cap=False, x=x, z=z)
            lathe('Orichalcum', [(1.09, .054, GOLD), (1.095, .07, GOLD), (1.125, .07, GOLD), (1.13, .054, GOLD)], 8, pi / 8, cap=False, x=x, z=z)
            lathe('Ashlar', [(1.72, .055, STONE2), (1.8, .068, STONE), (1.9, .115, STONE), (1.94, .115, STONE)], 8, pi / 8, uvc=TRIM[5], inset=30, x=x, z=z)
        # Pinnacle on the shoulder.
        px = s * 1.79
        ashlar(px, 2.03, 0, .32, .36, .46, ch=.03)
        block('Porphyry', px, 2.39, 0, .26, .3, .34, .03, AMETHYST, sit=True, uvc=(8, 120, 10, 150), carve=False)
        ashlar(px, 2.69, 0, .33, .08, .42, ch=.025, sit=False)
        lathe('Ashlar', [(2.77, .19, STONE2), (3.12, .035, STONE)], 4, pi / 4, uvc=TRIM[7], x=px)
        lathe('Orichalcum', [(3.1, .03, GOLD), (3.13, .055, GOLD), (3.16, .02, GOLD), (3.27, 0, GOLD)], 6, x=px, cap=False)
        for z in (-.172, .172):
            crystal((px, 2.46, z * .93), (0, 1, 0), .18, .045, n=4)

        def pt(rho, f, z):
            return (s * (-c + rho * cos(f)), sp + .01 + rho * sin(f), z)
        N = 6
        for i in range(N):                                     # voussoirs, then the hood mould
            f0, f1 = top * i / N, top * (i + 1) / N
            for r0, r1, d, am in ((R, R + .33, D / 2 - .02 + .025 * (i % 2), i % 2), (R + .33, R + .47, D / 2 + .07, 2)):
                k = {(i0, j, l): pt(r1 if j else r0, f1 if i0 else f0, (l * 2 - 1) * d) for i0 in (0, 1) for j in (0, 1) for l in (0, 1)}
                if am == 1: hexa('Porphyry', k, .03, AMETHYST, uvc=(262, 380, 330, 470), carve=False)
                else: hexa('Ashlar', k, .026, mul(STONE if am == 0 else STONE2, rng.uniform(.85, 1)), uvc=rng.choice(TRIM), carve=am == 0)
    # Keystone and crest.
    k = {(i, j, l): ((i * 2 - 1) * (.23 if j else .13), 3.98 if j else sp + rise - .06, (l * 2 - 1) * (.44 if j else .4)) for i in (0, 1) for j in (0, 1) for l in (0, 1)}
    hexa('Ashlar', k, .035, STONE, uvc=TRIM[4])
    crescent('Orichalcum', .262, .13, .13, 20, 2.4, GOLD, 0, 4.225, 0)
    lathe('Orichalcum', [(3.95, .13, GOLD), (3.985, .13, GOLD), (4.01, .07, GOLD)], 8, pi / 8)
    keep, part = part, 'Glow'
    starburst('Iolite', .12, .09, 8, .42, H('d9a8ff'), 0, 4.245, 0)
    part = keep
    for sg in (1, -1):
        crescent('Orichalcum', .095, .05, .05, 12, col=GOLD, x=0, y=3.72, z=sg * .425)
    # Timber keystone beam: tie, king post, braces.
    by = 2.9
    plank((-1.22, by, 0), (1.22, by, 0), .2, .2, ch=.022, col=TIMBER)
    plank((0, by + .1, 0), (0, sp + rise + .02, 0), .17, .17, up=(0, 0, 1), ch=.018, col=TIMBER)
    for s in (-1, 1):
        plank((s * .5, by + .08, 0), (s * .07, 3.3, 0), .1, .09, ch=.01, col=TIMBER)
        lathe('Wrought', [(-.03, .152, IRONHI), (.03, .152, IRONHI)], 4, pi / 4) if False else None
        block('Wrought', s * .42, by - .108, 0, .06, .216, .216, .01, IRONHI)
        chain((s * .42, by - .1, 0), (s * .42, by - .28, 0), 3)
        with at(s * .42, by - .28 - .405 * 1.38, 0, yaw=.3 * s, s=1.38):
            lantern()
    for sg in (1, -1):
        starburst('Orichalcum', .085, .05, 8, .4, GOLD, 0, by, sg * .108)
    b = soup_bvh()
    spots = [(-1.86, .36, .2, .14, .3, .2), (-1.3, .4, .2, .1, .3, .2), (1.75, .4, .24, .1, .3, .2), (1.2, .38, .13, .12, .3, .16),
             (-1.62, -.4, .24, .1, .3, .2), (1.6, -.4, .24, .1, .3, .2), (-1.83, .26, .15, .13, 2.6, .3), (1.9, .1, .1, .22, 2.6, .28)]
    for x, z, rx, rz, t, drop in spots:
        moss(b, x, z, rx, rz, t + .1, .05, drop, 9, 3)
    for f, s, z in ((.62, -1, .18), (.85, -1, -.05), (.7, 1, .2)):
        x = s * (-c + (R + .47) * cos(f))
        moss(b, x, z, .2, .22, 5, .05, .3, 9, 3)
    for x, z in ((-1.95, .5), (-1.25, .53), (1.9, .5), (1.3, .53), (-1.6, -.52)):
        tuft((x * .985, 0, z * .97), .17, 5)
    # A few creeping strands on the left pillar.
    for s, z0, x0 in ((-1, .36, -1.75), (-1, .37, -1.5), (1, .36, 1.72)):
        path = [(x0 + .06 * sin(i * 1.3), .3 + i * .2, z0 + (.0 if i else .06)) for i in range(6 if s < 0 else 4)]
        tube('Greenery', path, .011, 3, H('2b5a34'), caps=False)
        for p in path[1:]:
            for _ in range(3): leaf((p[0] + rng.uniform(-.05, .05), p[1] + rng.uniform(-.08, .08), p[2]), (rng.uniform(-.4, .4), .1, 1), rng.uniform(.08, .125))


# ---------------------------------------------------------------- 3 mossy stone wall
def wall():
    x0, x1, xp = -1.8, 1.32, 1.56
    y = 0
    steps = lambda x: 4 if x < -.75 else 3
    for r, h in enumerate((.21, .19, .18, .17)):
        x = x0
        end = x1 if r < 3 else -.75
        while x < end - .02:
            w = min(rng.uniform(.3, .56), end - x)
            if end - x - w < .2: w = end - x
            d = .5 - r * .035 + rng.uniform(-.02, .05)
            j = .016
            tint = lerp(H('ffe9cf'), H('c9b6ff'), rng.random())
            pop = rng.random() < .24
            block('Fieldstone', x + w / 2, y, rng.uniform(-.015, .015) + (.035 if pop else 0), w - .012, h - .008, d + (.07 if pop else 0), .034,
                  mul(tint, rng.uniform(.8, 1)), jit=j, uvc=rng.choice(BRICK), carve=False, edge=1.25)
            x += w
        y += h
    block('Matte', (x0 + x1) / 2, 0, 0, x1 - x0 - .06, .56, .36, 0, H('1d1430'))
    # Stepped capstones.
    for x, w, yy in ((-1.52, .56, .75), (-.99, .5, .75), (-.44, .58, .58), (.14, .56, .58), (.70, .55, .58), (1.14, .34, .58)):
        ashlar(x, yy, 0, w - .008, .115 + rng.uniform(0, .02), .56 + rng.uniform(-.02, .03), lerp(STONE, STONE2, rng.random()), ch=.032, sit=False, jit=.01, carve=False)
    # Lantern pedestal.
    ashlar(xp, 0, 0, .48, .2, .6, STONE2, ch=.035)
    ashlar(xp, .2, 0, .4, .3, .5, ch=.03)
    block('Porphyry', xp, .5, 0, .37, .28, .46, .035, AMETHYST, sit=True, uvc=(262, 380, 330, 470), carve=False)
    ashlar(xp, .78, 0, .47, .09, .56, ch=.03, sit=False)
    ashlar(xp, .87, 0, .3, .04, .34, ch=.015)
    for sg in (1, -1):
        crescent('Orichalcum', .085, .045, .04, 12, col=GOLD, x=xp, y=.655, z=sg * .236)
    with at(xp, .91, 0, yaw=.2, s=1.17): lantern()
    # Fallen stones and pebbles at the foot.
    for x, z, s in ((-1.25, .42, .11), (-.98, .46, .065), (.52, .43, .12), (.72, .47, .06), (-.3, -.42, .11)):
        pts = [(x + s * rng.uniform(.75, 1.1) * sin(k * tau / 7) * q, hh * s, z + s * rng.uniform(.75, 1.1) * cos(k * tau / 7) * q) for hh, q in ((0, 1), (.5, 1.05), (.95, .6)) for k in range(7)]
        hull('Fieldstone', pts, H('f0dcd8'), .014, .5)
    b = soup_bvh()
    for x, z, rx, rz, h, drop in ((-1.58, .12, .2, .24, .06, .26), (-1.12, -.1, .22, .2, .055, .24), (-.72, .14, .13, .2, .06, .3), (-.3, .16, .24, .18, .06, .24),
                              (.28, -.12, .22, .2, .05, .24), (.62, .17, .2, .16, .06, .26), (1.12, .1, .17, .22, .055, .2), (1.36, .22, .1, .1, .04, .2)):
        moss(b, x, z, rx, rz, 1.0, h, drop, 10, 3)
    for x, z, r in ((-1.6, .32, .15), (-.6, .33, .2), (.95, .33, .18), (1.62, .33, .13), (.1, .34, .13), (-1.0, -.32, .2), (.7, -.33, .2)):
        moss(b, x, z, r, .1, .12, .05, .1, 8, 2)
    for x, yy, z, s in ((-1.7, 0, .36, .18), (-.75, 0, .4, .2), (.25, 0, .38, .17), (1.2, 0, .37, .2), (-1.45, .87, .1, .12), (-.35, .69, .14, .12), (.62, .69, .15, .11), (-.1, 0, -.38, .18), (1.1, 0, -.38, .17)):
        tuft((x, yy, z), s, 6)


# ---------------------------------------------------------------- 4 ivy lantern trellis
def trellis():
    global part
    rib = lambda x: 2.32 + .56 * (1 - (x / 1.4) ** 2)
    PX, PZ = 1.2, .4
    for sx in (-1, 1):
        for sz in (-1, 1):
            ashlar(sx * PX, 0, sz * PZ, .27, .2, .27, STONE2, ch=.03, taper=(.86, .86))
            plank((sx * PX, .18, sz * PZ), (sx * PX, rib(PX) + .02, sz * PZ), .125, .125, up=(0, 0, 1), ch=.016, col=TIMBER)
            plank((sx * PX, 1.95, sz * PZ), (sx * .72, rib(.72) - .03, sz * PZ), .07, .08, up=(-sx, 1, 0), ch=0, col=TIMBER)
        for y in (.42, 1.32, 2.12):
            plank((sx * PX, y, -PZ - .1), (sx * PX, y, PZ + .1), .07, .08, ch=0, col=TIMBER)
        for i in range(3):                                     # diagonal lattice
            y = .46 + i * .3
            for f in (1, -1):
                plank((sx * PX + f * .014, y, -f * PZ), (sx * PX + f * .014, y + .52, f * PZ), .022, .045, ch=0, col=TIMBER)
    for z in (-PZ, PZ):                                        # arched ribs
        xs = [-1.42 + i * .284 for i in range(11)]
        l = PLANK[3]
        for i in range(10):
            f = [[Vector((x, rib(x) + dy, z + dz)) for dy, dz in ((-.075, -.05), (-.075, .05), (.075, .05), (.075, -.05))] for x in xs[i:i + 2]]
            for k in range(4):
                j = (k + 1) % 4
                nrm = Vector([(0, -1, 0), (0, 0, 1), (0, 1, 0), (0, 0, -1)][k])
                uv = [cell((l[0], l[1], 40, 440), s, t) for s, t in ((0, i / 10), (1, i / 10), (1, (i + 1) / 10), (0, (i + 1) / 10))]
                face('Walnut', [f[0][k], f[0][j], f[1][j], f[1][k]], uv, mul(TIMBER, (.7, .9, 1, .9)[k]), n=nrm)
        for i, e in ((0, -1), (10, 1)):
            face('Walnut', [(xs[i], rib(xs[i]) + dy, z + dz) for dy, dz in ((-.075, -.05), (-.075, .05), (.075, .05), (.075, -.05))], None, mul(TIMBER, .8), n=(e, 0, 0))
    for i in range(9):
        x = -1.3 + i * .325
        plank((x, rib(x) + .115, -.6), (x, rib(x) + .115, .6), .06, .09, ch=0, col=TIMBER, cut=.05)
    # Lantern string.
    sag = lambda x: 2.33 - .17 * (1 - (x / PX) ** 2)
    zf = PZ + .1
    tube('Matte', [(x, sag(x), zf) for x in [-PX + i * PX / 5 for i in range(11)]], .009, 3, H('d9b27a'), caps=False)
    for x, s in ((-.66, .92), (0, 1.12), (.66, .92)):
        with at(x, sag(x) - .035, zf, s=s):
            tube('Matte', [(0, .04, 0), (0, -.02, 0)], .006, 3, H('d9b27a'), caps=False)
            lathe('Orichalcum', [(-.045, .07, GOLD), (-.02, .07, GOLD), (-.004, .03, GOLD)], 8, base=True)
            keep, part = part, 'Glow'
            pr = [(-.36, .07), (-.32, .125), (-.26, .158), (-.145, .158), (-.085, .125), (-.045, .07)]
            for (y0, r0), (y1, r1), m in zip(pr, pr[1:], ('Honey', 'Honey', 'Flame', 'Honey', 'Honey')):
                lathe(m, [(y0, r0, AMB if m == 'Honey' else CORE), (y1, r1, AMB if m == 'Honey' else CORE)], 10, cap=False)
            part = keep
            for y, r in ((-.26, .16), (-.145, .16)):
                lathe('Orichalcum', [(y - .006, r, GOLD), (y, r + .006, GOLD), (y + .006, r, GOLD)], 10, cap=False)
            lathe('Orichalcum', [(-.385, .04, GOLD), (-.36, .07, GOLD)], 8, base=True, cap=False)
            lathe('Matte', [(-.5, .028, H('8a2bd0')), (-.41, .014, H('b56af5')), (-.38, .014, H('ffcf70'))], 5, base=True, cap=False)
    # Vines climb the posts; blossom masses sit over the shoulders and thin out at the crown.
    spine = []
    for sx in (-1, 1):
        for sz in (-1, 1):
            path = []
            for i in range(11):
                t = i / 10
                a = i * 1.05 + sx + sz
                path.append((sx * PX + .09 * sin(a), .1 + 2.05 * t, sz * PZ + .09 * cos(a)))
            tube('Matte', path, [.022 - .001 * i for i in range(11)], 3, H('5a3a2c'), caps=False)
            spine += [(Vector(p), Vector((p[0] - sx * PX, .1, p[2] - sz * PZ)).normalized()) for p in path]
    blobs = [(-1.2, 2.5, .3, .3, .24, .33), (-1.17, 2.5, -.32, .28, .23, .3), (1.2, 2.5, .3, .29, .25, .33), (1.18, 2.5, -.3, .3, .22, .3),
             (-.72, 2.83, .06, .34, .17, .42), (.74, 2.83, -.04, .33, .17, .42), (.02, 2.98, .0, .4, .15, .4)]
    skin = []
    for bx, by, bz, rx, ry, rz in blobs:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
        bmesh.ops.unsubdivide(bm, verts=bm.verts[:], iterations=1) if False else None
        ox = rng.random()
        for v in bm.verts:
            k = 1 + .13 * sin(v.co.x * 5 + bx * 9) * cos(v.co.z * 5 + ox * 6) + rng.uniform(-.06, .06)
            v.co = Vector((bx + v.co.x * rx * k, by + v.co.y * ry * k, bz + v.co.z * rz * k))
        for f in bm.faces:
            f.normal_update()
            cn = f.calc_center_median()
            n = f.normal
            if n.dot(cn - Vector((bx, by, bz))) < 0: n = -n
            cc = [mul(lerp(H('6d5bd8'), H('ffffff'), max(0, min(1, .5 + .5 * (v.co.y - by) / ry))), 1) for v in f.verts]
            ax = max(range(3), key=lambda j: abs(n[j]))
            uv = [((v.co.z if ax == 0 else v.co.x) / .8 + ox, (-v.co.z if ax == 1 else v.co.y) / .8) for v in f.verts]
            face('Blossom', [v.co for v in f.verts], uv, cc, n=n)
            skin.append((cn.copy(), n.copy()))
        bm.free()
    for i in range(190):                                       # leaves on the crown
        p, n = rng.choice(skin)
        leaf(p + Vector([rng.uniform(-.05, .05) for _ in range(3)]), n + Vector((0, .15, 0)), rng.uniform(.1, .17), violet=rng.random() < .6)
    for i in range(150):                                       # ivy on the posts, denser up high
        p, n = spine[min(len(spine) - 1, int(rng.random() * len(spine)))]
        if rng.random() > .35 + p.y * .4: continue
        leaf(p + Vector([rng.uniform(-.05, .05) for _ in range(3)]), n + Vector((0, 0, .3 if p.z > 0 else -.3)), rng.uniform(.09, .15), violet=rng.random() < .2)
    for x, z, n in ((-1.38, .42, 7), (-1.0, .5, 5), (1.36, .45, 7), (1.02, .5, 5), (-.45, .5, 3), (.42, .5, 3), (-1.3, -.5, 6), (1.3, -.5, 6)):
        y = rib(x) - .08                                       # hanging trails
        for j in range(n):
            for s in (-1, 1):
                leaf((x + .03 * s, y - j * .07, z), (s * .5, 0, 1 if z > 0 else -1), .115 - j * .008, violet=True, down=1.1)
    for x, z in ((-1.32, .52), (1.3, .53), (-1.1, -.52), (1.12, -.52)):
        tuft((x, 0, z), .18, 6)


# ---------------------------------------------------------------- 5 stepping stones & boulders
def stones():
    dusk = H('d6b4ff')

    def shard(x, z, rx, rz, h, lx=0, lz=0, n=7, bev=.028):
        pts, a0 = [], rng.random()
        for f, q in ((0, 1), (.28, 1.04), (.66, .8), (.9, .42)):
            for k in range(n):
                a = a0 + k * tau / n + f * .5
                j = rng.uniform(.8, 1.08)
                pts.append((x + rx * q * j * sin(a) + lx * f, h * f * (rng.uniform(.88, 1.1) if f else 0), z + rz * q * j * cos(a) + lz * f))
        for k in range(2):
            pts.append((x + lx + rng.uniform(-.12, .12) * rx, h * (1 - .05 * k), z + lz + rng.uniform(-.12, .12) * rz))
        hull('Porphyry', pts, dusk, bev, 1.5)
    # Left tower, right split crag.
    shard(-1.42, -.28, .36, .4, 1.6, .1, -.06)
    shard(-1.12, -.02, .27, .3, 1.02, .1, .06)
    shard(-1.6, .2, .26, .29, .72, -.04, .08)
    shard(-1.2, .38, .2, .18, .36, .03, .04, 6, .02)
    shard(1.4, -.22, .38, .36, 1.34, -.1, -.02)
    shard(1.62, .1, .24, .32, .98, .02, .1)
    shard(1.14, .16, .25, .24, .6, -.05, .1)
    shard(1.5, .5, .2, .17, .3, .02, .03, 6, .02)
    # The crossing winds from front to back between them.
    path = [(-.42, .78, .33, .27, .15), (.28, .5, .36, .29, .19), (-.3, .1, .37, .3, .24), (.4, -.18, .32, .27, .21), (-.16, -.56, .35, .28, .26), (.52, -.78, .27, .22, .17)]
    for x, z, rx, rz, h in path:
        n, a0, pts = 9, rng.random(), []
        w = [rng.uniform(.84, 1.08) for _ in range(n)]
        for f, q in ((0, .97), (.5, 1.06), (.86, 1), (1, .86)):
            for k in range(n):
                a = a0 + k * tau / n
                pts.append((x + rx * q * w[k] * sin(a), h * f, z + rz * q * w[k] * cos(a)))
        hull('Porphyry', pts, H('f2dcee'), .022, 1.1, .1)
    for _ in range(9):
        x, z, s = rng.uniform(-.85, .85), rng.uniform(-.85, .95), rng.uniform(.045, .085)
        if any(((x - p[0]) / (p[2] + s)) ** 2 + ((z - p[1]) / (p[3] + s)) ** 2 < 1.1 for p in path): continue
        hull('Porphyry', [(x + s * q * sin(k * tau / 6), s * f, z + s * q * cos(k * tau / 6) * .8) for f, q in ((0, 1), (.5, 1), (.85, .55)) for k in range(6)], H('d8c8ee'), 0, .6)
    rock = soup_bvh()
    global part
    keep, part = part, 'Glow'

    def vein(pts, w):
        """Glowing ribbon laid on the rock face, seen from the front."""
        dense = []
        for a, b in zip(pts, pts[1:]):
            for i in range(4): dense.append(Vector((*a, 0)).lerp(Vector((*b, 0)), i / 4))
        dense.append(Vector((*pts[-1], 0)))
        rows = []
        for i, p in enumerate(dense):
            t = (dense[min(i + 1, len(dense) - 1)] - dense[max(i - 1, 0)]).normalized()
            s = Vector((-t.y, t.x, 0)) * w * (.25 + sin(pi * (i + .35) / (len(dense) + .2)) * rng.uniform(.7, 1.2))
            hits = [rock.ray_cast(Vector((q.x, q.y, 4)), Vector((0, 0, -1))) for q in (p - s, p, p + s)]
            rows.append([h[0] + h[1] * (.004 + .014 * (j == 1)) if h[0] and h[0].z > -.6 else None for j, h in enumerate(hits)])
        for a, b in zip(rows, rows[1:]):
            for j in (0, 1):
                q = [a[j], a[j + 1], b[j + 1], b[j]]
                if all(q) and max(v.z for v in q) - min(v.z for v in q) < .14:
                    face('Iolite', q, None, H('d49bff') if j else H('8a3df0'), n=(0, 0, 1))
    vein([(-1.62, .62), (-1.5, .82), (-1.52, 1.0), (-1.36, 1.2), (-1.33, 1.42)], .03)
    vein([(-1.5, .82), (-1.36, .88), (-1.3, 1.02)], .02)
    vein([(-1.22, .2), (-1.1, .42), (-1.13, .6), (-1.02, .82)], .026)
    vein([(1.12, .5), (1.26, .72), (1.22, .88), (1.36, 1.05), (1.34, 1.22)], .03)
    vein([(1.26, .72), (1.42, .8), (1.46, .95)], .02)
    vein([(1.52, .2), (1.64, .42), (1.6, .6), (1.7, .8)], .025)
    for x, y, d, l in ((-1.36, .66, (-.1, 1, .9), .36), (-1.5, .7, (-.7, 1, .7), .24), (-1.27, .6, (.6, .7, 1), .22), (-1.0, .24, (.5, .8, 1), .24), (-1.09, .2, (0, .7, 1), .17),
                       (1.34, .5, (.1, 1, .9), .36), (1.44, .56, (.7, 1, .8), .24), (1.24, .5, (-.6, .8, 1), .23), (1.0, .2, (-.6, .8, .9), .22), (1.1, .17, (-.1, .7, 1), .17)):
        h = rock.ray_cast(Vector((x, y, 4)), Vector((0, 0, -1)))
        crystal(h[0] - h[1] * .04, d, l, l * .17)
    for x, z, d, l in ((-1.55, -.62, (-.3, 1, -.8), .34), (-1.35, -.64, (.3, 1, -.8), .26), (1.45, -.5, (.2, 1, -.8), .34), (1.25, -.5, (-.4, 1, -.7), .25)):
        crystal((x, .04, z), d, l, l * .17)
    part = keep
    for i, (x, z, rx, rz, h) in enumerate(path):
        a = (2.4, .4, 3.6, 1.2, 5.2, .2)[i]
        for da in (0, 2.6):
            moss(rock, x + rx * .74 * sin(a + da), z + rz * .74 * cos(a + da), .14 if da else .19, .12 if da else .15, h + .1, .032, .16, 9, 2)
    for x, z, rx, rz, t, dr in ((-1.12, .02, .17, .16, 2, .28), (-1.63, .24, .17, .16, 2, .26), (-1.33, -.36, .15, .17, 2, .24), (1.32, -.26, .19, .18, 2, .3), (1.64, .18, .13, .16, 2, .28), (1.12, .24, .15, .14, 2, .24), (-1.17, .42, .13, .1, 2, .16), (1.52, .52, .12, .1, 2, .14)):
        moss(rock, x, z, rx, rz, t, .05, dr, 9, 3)
    for x, z, s in ((-.92, .5, .22), (-1.42, .55, .18), (.92, .42, .22), (1.24, .56, .18), (-.8, -.35, .24), (.92, -.42, .24), (.05, .84, .13), (-.62, .4, .13)):
        tuft((x, 0, z), s, 6)


# ---------------------------------------------------------------- 6 market clutter
def barrel(x, z, h, r, yaw=0, lid=True):
    n = 14
    bulge = lambda t: r * (.84 + .16 * sin(pi * t))
    with at(x, 0, z, yaw=yaw):
        lv = [0, .22, .5, .78, 1]
        for k in range(n):
            a0, a1 = k * tau / n, (k + 1) * tau / n
            l, tone, y0 = rng.choice(PLANK), rng.uniform(.68, 1), rng.uniform(0, 200)
            for t0, t1 in zip(lv, lv[1:]):
                p = [(bulge(t) * sin(a), t * h, bulge(t) * cos(a)) for a, t in ((a0, t0), (a1, t0), (a1, t1), (a0, t1))]
                face('Walnut', p, [cell((l[0], l[1], y0, y0 + 300), s, t) for s, t in ((0, t0), (1, t0), (1, t1), (0, t1))], mul(H('ffe9cc'), tone))
        r1 = bulge(1)
        d = .045 if lid else .1
        lathe('Walnut', [(h, r1, H('ffe9cc')), (h, r1 - .03, H('ffe9cc')), (h - d, r1 - .032, H('8a7060'))], n, uvc=(262, 330, 100, 300), cap=False)
        top = ring(h - d, r1 - .032, n)
        if lid: face('Walnut', top, [(.5 + p.x * .75, .5 + p.z * .75) for p in top], H('ffe4c4'))
        for t0, w in ((.03, .05), (.24, .042), (.7, .042), (.905, .05)):
            t1 = t0 + w / h
            lathe('Wrought', [(t0 * h, bulge(t0) - .004, IRON), (t0 * h, bulge(t0) + .012, IRONHI), (t1 * h, bulge(t1) + .012, IRONHI), (t1 * h, bulge(t1) - .004, IRON)], n, cap=False)
            for a in (.22, .22 + pi):
                q = (t0 + t1) / 2
                with at((bulge(q) + .008) * sin(a), q * h, (bulge(q) + .008) * cos(a), yaw=a, pitch=pi / 2):
                    lathe('Orichalcum', [(0, .014, GOLD), (.014, 0, GOLD)], 5)


def sack(x, z, r, h, yaw=0, lean=(0, 0), tint='c99a5e', open_=False):
    c = H(tint)
    dk, hi = mul(c, .5), tuple(min(1, v * 1.35) for v in c)
    ph = rng.random() * 6

    def wob(p, i, k):
        f = p.y / h
        a = k * tau / 12
        q = 1 + .06 * sin(3 * a + ph + f * 2) * (1 if f < .7 else 0) + (.12 * (-1) ** k if (not open_ and f > .84) else 0) + (.035 * (-1) ** k if (not open_ and .5 < f < .8) else 0)
        return Vector((p.x * q + lean[0] * f * f, p.y, p.z * q + lean[1] * f * f))
    with at(x, 0, z, yaw=yaw):
        if open_:
            pr = [(0, .84 * r, dk), (.07 * h, 1.0 * r, c), (.38 * h, 1.07 * r, c), (.78 * h, .93 * r, c), (.93 * h, 1.0 * r, hi), (h, .97 * r, hi), (.97 * h, .84 * r, c), (.86 * h, .8 * r, dk)]
            lathe('Burlap', pr, 12, cap=False, wob=wob)
        else:
            pr = [(0, .84 * r, dk), (.06 * h, 1.02 * r, c), (.27 * h, 1.1 * r, c), (.5 * h, .96 * r, c), (.68 * h, .6 * r, c), (.76 * h, .27 * r, dk), (.8 * h, .27 * r, dk), (.91 * h, .5 * r, hi), (1.0 * h, .6 * r, hi), (.9 * h, .2 * r, dk)]
            lathe('Burlap', pr, 12, wob=wob)
            o = Vector((lean[0] * .6, .78 * h, lean[1] * .6))
            for dy in (-.012, .012):
                tube('Matte', [o + Vector((.3 * r * sin(k * tau / 9), dy, .3 * r * cos(k * tau / 9))) for k in range(9)], .014, 4, H('ecc887'), closed=True)
            for s in (-1, 1):
                tube('Matte', [o + Vector((s * .02, 0, .3 * r)), o + Vector((s * .06, -.05, .52 * r)), o + Vector((s * .07, -.13, .8 * r))], [.011, .01, .014], 3, H('ecc887'))


def jar(x, y, z, r, h, m, a, b):
    global part
    keep, part = part, 'Glow'
    lathe(m, [(y, r * .82, H(a)), (y + .12 * h, r, H(a)), (y + .6 * h, r, H(b)), (y + .78 * h, r * .55, H(b))], 9, x=x, z=z, cap=False)
    part = keep
    lathe('Orichalcum', [(y + .76 * h, r * .62, GOLD), (y + .83 * h, r * .62, GOLD)], 9, x=x, z=z)
    lathe('Matte', [(y + .82 * h, r * .46, H('8a5a3a')), (y + h, r * .56, H('d09a68'))], 7, x=x, z=z)


def clutter():
    barrel(-.81, -.14, .95, .385, .1)
    barrel(-.02, -.36, .78, .31, .5, lid=False)
    # Apples of the season in the open cask.
    for k in range(9):
        a, q = k * 2.4, .075 * math.sqrt(k)
        c = ('d8324a', 'f08a3a', 'b8255a')[k % 3]
        with at(-.02 + q * sin(a), .715 + .02 * rng.random() + .05 * (k < 3), -.36 + q * cos(a), pitch=rng.uniform(-.4, .4)):
            lathe('Matte', [(0, .02, H(c, .5)), (.035, .062, H(c)), (.075, .058, H(c)), (.1, .02, H(c, .7))], 7)
    with at(-.86, .905, -.2, yaw=.35, s=1.12): lantern()
    # Slatted crate.
    cx, cz, w, d, h = .74, -.16, .84, .56, .5
    with at(cx, 0, cz, yaw=-.1):
        for sx in (-1, 1):
            for sz in (-1, 1):
                plank((sx * (w / 2 - .035), 0, sz * (d / 2 - .035)), (sx * (w / 2 - .035), h + .03, sz * (d / 2 - .035)), .065, .065, up=(0, 0, 1), ch=.007, col=TIMBER)
        for i in range(3):
            y = .085 + i * .165
            for s in (-1, 1):
                plank((-w / 2 - .01, y, s * (d / 2 + .008)), (w / 2 + .01, y + rng.uniform(-.008, .008), s * (d / 2 + .008)), .024, .125, ch=.006, col=TIMBER)
                plank((s * (w / 2 + .006), y, -d / 2), (s * (w / 2 + .006), y, d / 2), .024, .125, ch=0, col=TIMBER)
        block('Matte', 0, .03, 0, w - .06, .27, d - .06, 0, H('2a1836'))
        for k in range(30):                                    # straw packing
            p = Vector((rng.uniform(-.36, .36), .3, rng.uniform(-.23, .23)))
            v = Vector((rng.uniform(-1, 1), rng.uniform(.4, 1.3), rng.uniform(-1, 1))).normalized() * rng.uniform(.1, .2)
            s = Vector((v.z, 0, -v.x)).normalized() * .011
            face('Greenery', [p - s, p + s, p + v], None, [H('9a6a2c'), H('b8843a'), H('ffdf8a')])
        C, V = ('Runelight', '1b86b8', 'b8f6ff'), ('Iolite', '6a24c8', 'e2b4ff')
        for x, z, r, hh, j in ((-.27, .12, .088, .36, C), (-.05, .13, .072, .28, V), (.18, .1, .095, .33, C), (-.14, -.11, .082, .42, V), (.1, -.12, .07, .36, C), (.29, -.1, .078, .4, V)):
            jar(x, .29, z, r, hh, *j)
        for sg in (1,):
            crescent('Orichalcum', .062, .034, .026, 10, col=GOLD, x=.0, y=.26, z=d / 2 + .024)
    sack(-.3, .3, .265, .66, .3, (.03, -.02))
    sack(.98, .4, .19, .44, -.4, (-.05, .02), 'a98a78')
    sack(.29, .43, .205, .36, 0, tint='dbb074', open_=True)
    with at(.29, 0, .43):                                      # grain heap with lavender sprigs
        lathe('Matte', [(.305, .175, H('b87a28')), (.36, .12, H('e8b04a')), (.392, .045, H('ffd87a'))], 10)
        for k in range(8):
            a = k * tau / 8 + .3
            p0 = Vector((.06 * sin(a), .33, -.03 + .06 * cos(a)))
            p1 = p0 + Vector((.09 * sin(a), .21 + .05 * (k % 3), .07 * cos(a) - .02))
            tube('Greenery', [p0, p1], .006, 3, H('3a9a50'), caps=False)
            crystalish = [(0, .008, H('6a35c8')), (.035, .024, H('a565f2')), (.11, 0, H('ecc4ff'))]
            with at(*p1, roll=-.4 * sin(a), pitch=.4 * cos(a)): lathe('Matte', crystalish, 5, cap=False)
            leaf(p0.lerp(p1, .45), (sin(a), .4, cos(a)), .075, down=-.5)
    # Broom, bristles up, resting on the open cask.
    foot, head = Vector((.21, 0, .1)), Vector((-.0, 1.05, -.13))
    ax = head - foot
    bend = [foot + ax * t + Vector((.018 * sin(t * 7), 0, .012 * sin(t * 5))) for t in (0, .2, .4, .6, .8, 1)]
    tube('Matte', bend, [.019, .018, .02, .018, .019, .018], 6, [H('7a4a34'), H('9a6244'), H('8a553a'), H('a56c4a'), H('8a553a'), H('7a4a34')])
    q = ax.normalized().to_track_quat('Y', 'Z').to_matrix().to_4x4()
    stack.append(stack[-1] @ Matrix.Translation(head) @ q)
    rag = lambda p, i, k: Vector((p.x, p.y + (.035 * (-1) ** k + .02 * sin(k * 2.7) if i == 4 else 0), p.z))
    lathe('Matte', [(-.1, .022, H('7a5220')), (-.06, .05, H('b88436')), (.0, .046, H('a87430')), (.12, .108, H('d8a448')), (.335, .088, H('ffdc86')), (.24, .03, H('6a4418'))], 14, wob=rag, base=True)
    for y in (-.035, -.008):
        tube('Matte', [(.052 * sin(k * tau / 8), y, .052 * cos(k * tau / 8)) for k in range(8)], .012, 4, H('9a3df0'), closed=True)
    for k in range(12):
        a = k * tau / 12 + .2
        o, s = Vector((sin(a), 0, cos(a))), Vector((cos(a), 0, -sin(a))) * .009
        p = o * .1 + Vector((0, .12, 0))
        face('Greenery', [p - s, p + s, p + o * .035 + Vector((0, rng.uniform(.17, .26), 0))], None, [H('b88436'), H('b88436'), H('ffe39a')])
    stack.pop()
    # Crescent guild mark dyed onto the big sack.
    b = soup_bvh({'Burlap'})
    r, L, N = .085, 2.3, 12
    o = Vector((-.29, .24))
    for i in range(N):
        q = []
        for k, inn in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
            t = (k * 2 / N - 1)
            w = .052 * (1 - t * t) * inn
            u = Vector((sin(L * t), -cos(L * t))) * (r - w)
            u = Vector((u.x * cos(.5) - u.y * sin(.5), u.x * sin(.5) + u.y * cos(.5)))
            h_ = b.ray_cast(Vector((o.x + u.x, o.y + u.y, 3)), Vector((0, 0, -1)))
            q.append(h_[0] + Vector((0, 0, .007)) if h_[0] else None)
        if all(q): face('Matte', q, None, H('5a2a9a'), n=(0, 0, 1))


KITS = [('kit_gothic_fence_v4', 'GothicFence', fence, (3.2, 1.8), 1447),
        ('kit_sanctuary_arch_gate_v4', 'SanctuaryGate', gate, (4.0, 4.4), 2101),
        ('kit_mossy_stone_wall_v4', 'MossyWall', wall, (3.6, 1.35), 77),
        ('kit_ivy_lantern_trellis_v4', 'IvyTrellis', trellis, (3.0, 3.2), 404),
        ('kit_stepping_stones_boulders_v4', 'SteppingStones', stones, (3.8, 1.6), 512),
        ('kit_market_clutter_cluster_v4', 'MarketClutter', clutter, (2.4, 1.45), 99)]


# ---------------------------------------------------------------- mesh output
def finish(prefix, mats):
    objs = []
    occluded = set(MATS) - {'Honey', 'Flame', 'Iolite', 'Runelight'}
    for key, fs in faces.items():
        verts, polys, uvs, cols, ids, slots = [], [], [], [], [], []
        for m, pts, uv, cc in fs:
            if m not in slots: slots.append(m)
            polys.append(tuple(range(len(verts), len(verts) + len(pts))))
            ids.append(slots.index(m))
            for p, t, c in zip(pts, uv, cc):
                y = max(0, p.y)
                k = .5 + .5 * min(1, y / .32) ** .7 if m in occluded else 1
                verts.append((p.x, -p.z, y))
                uvs += t
                cols += [c[0] * k, c[1] * k, c[2] * k, 1]
        me = bpy.data.meshes.new(f'{prefix}_{key}')
        me.from_pydata(verts, [], polys)
        for m in slots: me.materials.append(mats[m])
        me.polygons.foreach_set('material_index', ids)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uvs)
        me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', cols)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-4)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.dissolve_degenerate(bm, dist=1e-5, edges=bm.edges[:])
        bm.to_mesh(me)
        bm.free()
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(38))
        o = bpy.data.objects.new(me.name, me)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    faces.clear()
    return objs


def build():
    global part
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    bad = []
    for name, prefix, fn, (w, h), seed in KITS:
        rng.seed(seed)
        part = 'Body'
        fn()
        objs = finish(prefix, mats)
        tris = sum(len(o.data.polygons) for o in objs)
        vs = [v.co for o in objs for v in o.data.vertices]
        lo, hi = [Vector([f(v[i] for v in vs) for i in range(3)]) for f in (min, max)]
        size = hi - lo
        by = {}
        for o in objs:
            for p in o.data.polygons: by[o.data.materials[p.material_index].name] = by.get(o.data.materials[p.material_index].name, 0) + 1
        print(f'KIT {name} tris={tris} W={size.x:.3f} H={size.z:.3f} D={size.y:.3f} x=[{lo.x:.3f},{hi.x:.3f}] miny={lo.z:.4f} {by}')
        if not BUDGET[0] <= tris <= BUDGET[1]: bad.append(f'{name}: {tris} tris')
        if abs(size.x - w) > .06 * w or abs(size.z - h) > .04 * h: bad.append(f'{name}: {size.x:.2f}x{size.z:.2f}, wanted {w}x{h}')
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs: o.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_lights=False,
                                  export_cameras=False, export_animations=False, export_yup=True, export_materials='EXPORT',
                                  export_vertex_color='MATERIAL', export_image_format='JPEG', export_image_quality=88)
        for o in objs: bpy.data.objects.remove(o, do_unlink=True)
    for b in bad: print('OUT OF SPEC', b)
    return not bad


# ---------------------------------------------------------------- proof renders
def studio(samples=16):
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
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = 'GPU'
    except Exception as e:
        print('OPTIX unavailable, CPU render:', e)
    print('RENDER DEVICE', sc.cycles.device)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background') or sc.world.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.27, .25, .58, 1)
    bg.inputs[1].default_value = .55
    # Soft bloom.
    nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl, gl, go = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.6), ('Strength', .3), ('Size', .45)):
        if gl.inputs.get(k): gl.inputs[k].default_value = v
    nt.links.new(rl.outputs['Image'], gl.inputs['Image'])
    nt.links.new(gl.outputs['Image'], go.inputs[0])
    sc.compositing_node_group = nt
    return sc


def bc(p): return Vector((p[0], -p[2], p[1]))


def lamp(kind, pos, power, col, size=1, target=None):
    d = bpy.data.lights.new('Proof', kind)
    d.energy, d.color = power, col
    if kind == 'SUN': d.angle = size
    elif kind == 'AREA': d.shape, d.size = 'DISK', size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Proof', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    if target: o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def plain(name, col, rough=.8, emit=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*H(col), 1)
    p.inputs['Roughness'].default_value = rough
    if emit:
        p.inputs['Emission Color'].default_value = (*H(col), 1)
        p.inputs['Emission Strength'].default_value = emit
    return m


def slab(x, y, z, w, h, d, m, bev=.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=bc((x, y + h / 2, z)))
    o = bpy.context.object
    o.scale = (w, d, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    if bev:
        b = o.modifiers.new('b', 'BEVEL'); b.width = bev; b.segments = 3
    return o


def bring(name, x=0, y=0, z=0, yaw=0):
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    M = Matrix.Translation(bc((x, y, z))) @ Matrix.Rotation(yaw, 4, 'Z')
    objs = list(bpy.context.selected_objects)
    for o in objs:
        if not o.parent: o.matrix_world = M @ o.matrix_world
    return objs


def camera(sc, eye, target, lens, w, h, path, shift=0):
    d = bpy.data.cameras.new('cam')
    o = bpy.data.objects.new('cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    d.lens, d.shift_y, d.clip_end = lens, shift, 300
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = w, h
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


WARM = (1, .42, .12)
VIOLET = (.6, .25, 1)
GLOWS = {'kit_sanctuary_arch_gate_v4': [(-.42, 2.3, .3), (.42, 2.3, .3)], 'kit_mossy_stone_wall_v4': [(1.56, 1.1, .35)],
         'kit_ivy_lantern_trellis_v4': [(-.66, 1.95, .8), (0, 1.9, .8), (.66, 1.95, .8)], 'kit_market_clutter_cluster_v4': [(-.86, 1.15, .1)]}


def preview(winding=False):
    for name, _, _, (w, h), _ in KITS:
        sc = studio(24)
        objs = bring(name)
        if winding:
            m = bpy.data.materials.new('wind')
            m.use_nodes = True
            nt = m.node_tree
            geo, mix = nt.nodes.new('ShaderNodeNewGeometry'), nt.nodes.new('ShaderNodeMixShader')
            em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, 0, 0, 1); em.inputs[1].default_value = 4
            nt.links.new(geo.outputs['Backfacing'], mix.inputs[0])
            nt.links.new(nt.nodes.get('Principled BSDF').outputs[0], mix.inputs[1])
            nt.links.new(em.outputs[0], mix.inputs[2])
            nt.links.new(mix.outputs[0], nt.nodes.get('Material Output').inputs[0])
            for o in objs:
                if o.type == 'MESH':
                    for i, q in enumerate(o.data.materials):
                        if not q.name.startswith('Greenery'): o.data.materials[i] = m
        slab(0, -.2, 0, 30, .2, 30, plain('Floor', '2a2550'), 0)
        lamp('SUN', (-5, 9, 8), 2.6, (.86, .8, 1), .2, (0, 0, 0))
        lamp('SUN', (6, 6, -8), 2.4, (.35, .5, 1), .2, (0, 0, 0))
        for g in GLOWS.get(name, []): lamp('POINT', g, 14, WARM, .15)
        s = max(w * .62, h)
        camera(sc, (s * .75, h * .5 + s * .55, s * 2.4), (0, h * .47, 0), 45, 1200, 900, TMP / (name + ('_wind' if winding else '') + '.png'))


def sheet():
    sc = studio(16)
    stone = plain('Plinth', '37305f', .7)
    slab(0, -.3, 0, 60, .3, 40, plain('Floor', '1b1738', .55), 0)
    slab(0, 0, -11, 60, 26, .3, plain('Backdrop', '1a1540', 1), 0)
    up = 1.95
    zb, zf = -2.9, 1.0
    slab(0, 0, zb - .1, 12.9, up, 2.7, stone, .06)
    slab(0, 0, zf, 12.3, .16, 3.0, stone, .05)
    gold = plain('Trim', 'ffb335', .35, .5)
    slab(0, up - .13, zb + 1.255, 12.7, .028, .02, gold, 0)
    text = plain('Caption', 'e9dcff', .6, 1.1)
    back = [(0, -4.35), (1, -.12), (3, 4.15)]
    front = [(2, -3.85), (4, .35), (5, 4.35)]
    labels = ['Gothic fence', 'Sanctuary arch gate', 'Mossy stone wall', 'Ivy lantern trellis', 'Stepping stones & boulders', 'Market clutter cluster']
    for row, y, z, lz, ly in ((back, up, zb, zb + 1.27, up - .36), (front, .16, zf, zf + 1.9, .03)):
        for i, x in row:
            bring(KITS[i][0], x, y, z, 0 if row is back else (.0, .0, .0)[row.index((i, x))])
            for gx, gy, gz in GLOWS.get(KITS[i][0], []): lamp('POINT', (x + gx, y + gy, z + gz), 13, WARM, .15)
            cu = bpy.data.curves.new('Caption', 'FONT')
            cu.body, cu.size, cu.align_x = labels[i], .19, 'CENTER'
            cu.materials.append(text)
            o = bpy.data.objects.new('Caption', cu)
            bpy.context.collection.objects.link(o)
            o.location = bc((x, ly, lz))
            o.rotation_euler = (pi / 2, 0, 0) if row is back else (pi / 2 - .75, 0, 0)
    for x in (-3.5, .7): lamp('POINT', (x, .9, zf + 1.3), 8, VIOLET, .3)
    lamp('AREA', (-7, 9, 9), 1150, (.86, .78, 1), 5, (0, 2, -1))
    lamp('AREA', (8, 6, 7), 380, (1, .72, .6), 5, (1, 2, -1))
    lamp('AREA', (5, 10, -8), 900, (.32, .48, 1), 5, (0, 3, -2))
    lamp('AREA', (-9, 7, -7), 700, (.55, .3, 1), 4, (0, 3, -2))
    lamp('AREA', (0, 4, -7), 260, (.42, .3, 1), 8, (0, 4, -11))
    camera(sc, (0, 4.9, 19.5), (0, 2.95, -.9), 50, 1600, 900, SHEET)


if __name__ == '__main__':
    todo = (sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else 'build,sheet').split(',')
    ok = build() if 'build' in todo else True
    if 'preview' in todo: preview()
    if 'winding' in todo: preview(True)
    if 'sheet' in todo: sheet()
    print('DONE' if ok else 'DONE, OUT OF SPEC')
