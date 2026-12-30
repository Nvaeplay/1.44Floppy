"""Horizon landmarks (v4 pack). Builds five GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_horizon_landmarks_pack.py -- [build] [sheet] [names]

With no words after `--` it builds everything and renders the sheet. A name (lunar_arch,
windmill_tower, ...) rebuilds just that landmark.
All coordinates are Godot metres, Y up, front facing +Z; only the final mesh conversion
changes axes. The mesh plumbing is shared by copy with build_hacker_lore_pack.py so that
each pack rebuilds on its own.
"""
import bpy, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, acos, atan2, hypot, radians
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/horizon_landmarks'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_28_horizon_landmarks.png'
BUDGET = (1200, 6000)

# name: texture, colour, metal, rough, emission, metres per texture tile, albedo gain, desaturation
PAINT = {
    'Moonfall':   ('amethyst_stone', 'ffffff', 0, .62, 0, 1.9, 1.75, .50),
    'Ashlar':     ('castle_brick', 'ffffff', 0, .78, 0, 1.9, 1.35, 0),
    'Cornice':    ('trim_stone', 'ffffff', 0, .66, 0, 1.7, 1, 0),
    'Mossy':      ('mossy_cobble', 'ffffff', 0, .84, 0, 1.6, 1, 0),
    'Porphyry':   ('amethyst_stone', 'ffffff', 0, .70, 0, 1.8, 1, 0),
    'Obsidian':   ('obsidian_tech', 'ffffff', .10, .34, 0, 1.3, 1.9, 0),
    'Fishscale':  ('slate_roof', 'ffffff', .08, .51, 0, 1.25, 1.15, 0),
    'Walnut':     ('plank_wood', 'ffffff', 0, .67, 0, 1.2, 1.25, 0),
    'Plaster':    (None, 'b79ac4', 0, .85, 0, 1, 1, 0),
    'Timber':     (None, '4a2636', 0, .75, 0, 1, 1, 0),
    'Sailcloth':  (None, 'f0d9b8', 0, .90, .10, 1, 1, 0),
    'Wine':       (None, 'ac1637', 0, .89, .06, 1, 1, 0),
    'Onyx':       (None, '19132c', .15, .40, 0, 1, 1, 0),
    'Wrought':    (None, '3a3352', .70, .39, 0, 1, 1, 0),
    'Orichalcum': (None, 'ffb335', .68, .33, .22, 1, 1, 0),
    'OldGold':    (None, 'a8641f', .60, .45, .10, 1, 1, 0),
    'Honey':      (None, 'ffb434', 0, .32, 4.2, 1, 1, 0),
    'Starlight':  (None, 'ffd267', .10, .30, 1.7, 1, 1, 0),
    'Runelight':  (None, '43e6ff', .12, .25, 2.5, 1, 1, 0),
    'AetherPale': (None, '6fdcf5', .10, .16, .75, 1, 1, 0),
    'DataGlass':  (None, '27b4e0', .10, .16, .55, 1, 1, 0),
    'DataDeep':   (None, '1a6fb8', .10, .16, .40, 1, 1, 0),
    'Azure':      (None, '4a86ff', .10, .20, 1.5, 1, 1, 0),
    'Iolite':     (None, 'b05aff', .20, .30, 1.4, 1, 1, 0),
    'VoidLight':  (None, '8648e6', .10, .18, .26, 1, 1, 0),
    'VoidMid':    (None, '5c2bb8', .10, .18, .18, 1, 1, 0),
    'VoidDeep':   (None, '32157a', .10, .18, .10, 1, 1, 0),
    'Moss':       (None, '4f7a49', 0, .95, 0, 1, 1, 0),
}
(MOON, ASH, TRIM, COB, STONE, OBS, SLATE, WOOD, PLASTER, TIMBER, CLOTH, WINE, ONYX, IRON, GOLD, BRASS, HONEY, STAR,
 RUNE, PALE, DATA, DEEP, AZURE, IOL, V1, V2, V3, MOSS) = PAINT
GEM = [V1, V1, V2, V2, V3]
AETHER = [PALE, DATA, DATA, DEEP]

rng = random.Random(1440)
mats = {}
parts = {}          # name -> (pivot, faces)
XF = [Matrix.Identity(4)]
counts = {}
over = []           # landmarks outside the triangle budget
ONLY = []


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- materials

def tex_pair(name, tex, gain, grey):
    """The province albedo (levels lifted if asked) and a relief map read off it."""
    src = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
    w, h = src.size
    px = np.array(src.pixels[:], dtype='f').reshape(h, w, 4)
    albedo = src
    if gain != 1 or grey:
        lit = px.copy()
        mean = lit[:, :, :3].mean(2, keepdims=True)
        lit[:, :, :3] = np.clip((lit[:, :, :3] * (1 - grey) + mean * grey) * gain, 0, 1)
        albedo = bpy.data.images.new(name + '_lit', w, h, alpha=False)
        albedo.pixels.foreach_set(lit.ravel())
        albedo.pack()
    relief = bpy.data.images.get(tex + '_relief')
    if relief:
        return albedo, relief
    e = px[:, :, :3].mean(2) ** .55
    v = np.stack([*(1.8 * (np.roll(e, 1, k) - np.roll(e, -1, k)) for k in (1, 0)), np.ones_like(e)], axis=2)
    px[:, :, :3] = .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
    relief = bpy.data.images.new(tex + '_relief', w, h, alpha=False)
    relief.colorspace_settings.name = 'Non-Color'
    relief.pixels.foreach_set(px.ravel())
    relief.pack()
    return albedo, relief


def paint():
    mats.clear()
    for name, (tex, color, metal, rough, emit, _, gain, grey) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
        n = m.node_tree.nodes
        p = next(v for v in n if v.type == 'BSDF_PRINCIPLED')
        rgb = srgb(color)
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal)]:
            p.inputs[k].default_value = v
        if emit:
            p.inputs['Emission Color'].default_value = rgb
        p.inputs['Emission Strength'].default_value = emit
        if tex:
            link = m.node_tree.links.new
            albedo, relief = tex_pair(name, tex, gain, grey)
            a = n.new('ShaderNodeTexImage')
            a.image = albedo
            link(a.outputs[0], p.inputs['Base Color'])
            t = n.new('ShaderNodeTexImage')
            t.image = relief
            nm = n.new('ShaderNodeNormalMap')
            link(t.outputs[0], nm.inputs['Color'])
            link(nm.outputs[0], p.inputs['Normal'])
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Everything built inside is moved. Angles in degrees, applied Z, X, then Y."""
    m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
         @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z'))
    if s != 1:
        m = m @ Matrix.Scale(s, 4)
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def part(name, pivot=(0, 0, 0)):
    """Start a mesh node. Floating pieces get their own pivot so the game can spin them."""
    global batch
    batch = parts.setdefault(name, (Vector(pivot), []))[1]


def face(m, pts, smooth=0, uv=None):
    pts = [Vector(p) for p in pts]
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(b)
    if n.length < 1e-9:
        return
    if uv is None:
        k = PAINT[m][5]
        ax = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if ax == 0 else p.x) / k, (-p.z if ax == 1 else p.y) / k) for p in pts]
    batch.append((m, [XF[-1] @ p for p in pts], uv, smooth))


_solid = 0
def solid():
    global _solid
    _solid += 1
    return _solid


def outward(m, pts, c):
    """Face of a convex solid, turned to look away from its centre."""
    pts = [Vector(p) for p in pts]
    mid = sum(pts, Vector()) / len(pts)
    n = (pts[1] - pts[0]).cross(pts[2] - pts[0])
    face(m, pts if n.dot(mid - Vector(c)) > 0 else pts[::-1])


def join(m, a, b, closed=True, smooth=0):
    pick = m if callable(m) else lambda j: m
    for j in range(0 if closed else 1, len(a)):
        face(pick(j), [a[j - 1], a[j], b[j], b[j - 1]], smooth)


def finish():
    objs = []
    for key, (pivot, faces) in parts.items():
        verts, polys, uvs, ids, slots, soft, weld = [], [], [], [], [], [], {}
        for m, pts, uv, smooth in faces:
            if m not in slots:
                slots.append(m)
            idx = []
            for p in pts:
                k = (smooth, *(round(v, 5) for v in p))
                if smooth and k in weld:
                    idx.append(weld[k])
                    continue
                if smooth:
                    weld[k] = len(verts)
                idx.append(len(verts))
                verts.append(bc(p - pivot))
            if len(set(idx)) < 3:
                continue
            polys.append(idx)
            uvs.extend(v for c in uv for v in c)
            ids.append(slots.index(m))
            soft.append(bool(smooth))
        me = bpy.data.meshes.new(key)
        me.from_pydata(verts, [], polys)
        for s in slots:
            me.materials.append(mats[s])
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', soft)
        me.uv_layers.new().data.foreach_set('uv', uvs)
        me.update()
        assert not me.validate(verbose=True), key
        o = bpy.data.objects.new(key, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def export(name):
    objs = finish()
    tris = 0
    for o in objs:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
        for t in o.data.loop_triangles:     # a folded polygon would show its back in the game
            f = o.data.polygons[t.polygon_index]
            if t.normal.dot(f.normal) < 0:
                print('FOLDED', o.name, o.data.materials[f.material_index].name, [tuple(round(c, 3) for c in o.data.vertices[v].co) for v in f.vertices])
    print(f'BUILT {name}  {tris} tris', {o.name: len(o.data.loop_triangles) for o in objs})
    if not BUDGET[0] <= tris <= BUDGET[1]:
        over.append((name, tris))
    counts[name] = tris
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_image_format='JPEG', export_image_quality=88)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- 2D outlines (CCW, seen from +Z)

def inset(poly, d):
    """Mitred offset; positive moves inward."""
    if not d:
        return [tuple(p) for p in poly]
    out = []
    for i, (x, y) in enumerate(poly):
        (ax, ay), (bx, by) = poly[i - 1], poly[(i + 1) % len(poly)]
        u = Vector((x - ax, y - ay)).normalized()
        v = Vector((bx - x, by - y)).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        k = d / max(.25, 1 + n1.dot(n2))
        out.append((x + (n1.x + n2.x) * k, y + (n1.y + n2.y) * k))
    return out


def rect(x0, y0, x1, y1, c=0):
    if not c:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
            (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def disc(x, y, r, n=16, turn=0):
    return [(x + r * cos(i * tau / n + turn), y + r * sin(i * tau / n + turn)) for i in range(n)]


def sector(r0, r1, a0, a1, n=4):
    t = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    return [(r1 * cos(a), r1 * sin(a)) for a in t] + [(r0 * cos(a), r0 * sin(a)) for a in t[::-1]]


def trace(path, w):
    """A constant-width channel along an open polyline."""
    path = [Vector(p) for p in path]
    left, right = [], []
    for i, p in enumerate(path):
        u = (p - path[i - 1]).normalized() if i else (path[1] - p).normalized()
        v = (path[i + 1] - p).normalized() if i < len(path) - 1 else u
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        k = (n1 + n2) * (w / 2 / max(.25, 1 + n1.dot(n2)))
        left.append(tuple(p + k))
        right.append(tuple(p - k))
    return right + left[::-1]


# ---------------------------------------------------------------- solids

def cap(m, poly, z, holes=(), up=True):
    loops = [[Vector((x, y, 0)) for x, y in p] for p in (poly, *holes)]
    flat = [v for l in loops for v in l]
    for t in tessellate_polygon(loops):
        a, b, c = (flat[i] for i in t)
        ccw = (b - a).cross(c - a).z > 0
        tri = [a, b, c] if ccw == up else [a, c, b]
        face(m, [(v.x, v.y, z) for v in tri])


def plate(m, outer, z0, z1, bev=.02, edge=None, pockets=(), back=True, bback=0):
    """An outline given thickness along Z, a chamfered front and sunken pockets.

    A pocket is (outline, depth, floor material[, wall material]).
    """
    at_z = lambda p, z: [(x, y, z) for x, y in p]
    edge = edge or m
    rows = [at_z(outer, z0 + bback), at_z(outer, z1 - bev)]
    if bback:
        join(edge, at_z(inset(outer, bback), z0), rows[0])
    join(m, *rows)
    top = inset(outer, bev)
    if bev:
        join(edge, rows[1], at_z(top, z1))
    cap(m, top, z1, [p[0] for p in pockets])
    if back:
        cap(m, inset(outer, bback), z0, up=False)
    for hole, depth, floor, *wall in pockets:
        join(wall[0] if wall else m, at_z(hole, z1), at_z(hole, z1 - depth))
        cap(floor, hole, z1 - depth)


def slab(m, outline, y0, y1, bev=.02, edge=None, **k):
    """A plate lying down: outline in (x, -z), thickness upward."""
    with at(rx=-90):
        plate(m, outline, y0, y1, bev, edge, **k)


def block(m, x, y, z, w, h, d, bev=.02, edge=None, cut=None, **k):
    with at(x, y, z):
        slab(m, rect(-w / 2, -d / 2, w / 2, d / 2, bev if cut is None else cut), 0, h, bev, edge, **k)


def cube(m, w, h=None, d=None, b=None, edge=None):
    """Centred on the origin, every edge chamfered."""
    h, d = h or w, d or w
    b = b or min(w, h, d) * .12
    edge = edge or m
    half = (w / 2, h / 2, d / 2)
    def v(s, ax):
        return tuple(s[k] * (half[k] - (0 if k == ax else b)) for k in range(3))
    for ax in range(3):
        i, j = (ax + 1) % 3, (ax + 2) % 3
        for s in (-1, 1):
            quad = []
            for p, q in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                t = [0, 0, 0]
                t[ax], t[i], t[j] = s, p, q
                quad.append(v(t, ax))
            outward(m, quad, (0, 0, 0))
            for r in (-1, 1):       # edge shared by the +-i and +-j faces, running along ax
                t0, t1 = [0, 0, 0], [0, 0, 0]
                t0[ax], t0[i], t0[j] = -1, s, r
                t1[ax], t1[i], t1[j] = 1, s, r
                outward(edge, [v(t0, i), v(t1, i), v(t1, j), v(t0, j)], (0, 0, 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                outward(edge, [v((sx, sy, sz), k) for k in range(3)], (0, 0, 0))


def ring(y, r, n, turn=0):
    return [(r * sin(a * tau / n + turn), y, r * cos(a * tau / n + turn)) for a in range(n)]


def lathe(m, profile, n=8, turn=0, smooth=False):
    """profile: (height, radius[, material of the band below this level])."""
    s = solid() if smooth else 0
    rows = [ring(p[0], p[1], n, turn) for p in profile]
    for a, b, p in zip(rows, rows[1:], profile[1:]):
        join(p[2] if len(p) > 2 else m, a, b, smooth=s)
    if profile[0][1] > 1e-4:
        face(m, rows[0][::-1])
    if profile[-1][1] > 1e-4:
        face(profile[-1][2] if len(profile[-1]) > 2 else m, rows[-1])


def tube(m, path, r, k=6, closed=False):
    """Round pipe along a path; r may be a list."""
    path = [Vector(p) for p in path]
    n = len(path)
    s = solid()
    rad = r if isinstance(r, (list, tuple)) else [r] * n
    def tangent(i):
        a = path[i - 1] if i or closed else path[i]
        b = path[(i + 1) % n] if i < n - 1 or closed else path[i]
        return (b - a).normalized()
    t = tangent(0)
    u = t.orthogonal().normalized()
    rows = []
    for i, p in enumerate(path):
        q = tangent(i)
        u = (u - q * u.dot(q)).normalized()
        w = q.cross(u)
        rows.append([p + (u * cos(j * tau / k) + w * sin(j * tau / k)) * rad[i] for j in range(k)])
    if closed:      # line the seam up so the last joint does not twist
        first = rows[0]
        shift = min(range(k), key=lambda q: (rows[-1][q] - first[0]).length)
        for a, b in zip(rows, rows[1:]):
            join(m, a, b, smooth=s)
        join(m, rows[-1], [first[(j - shift) % k] for j in range(k)], smooth=s)
    else:
        for a, b in zip(rows, rows[1:]):
            join(m, a, b, smooth=s)
        face(m, rows[0][::-1])
        face(m, rows[-1])


def hoop(outer, inner, side, r0, r1, h, a0=0, a1=tau, n=36):
    """Flat metal band around Y; the inside wall can glow. Partial arcs get end caps."""
    full = a1 - a0 > tau - 1e-6
    c = (r1 - r0) * .22
    prof = [(r0, -h / 2, side), (r1 - c, -h / 2, side), (r1, -h / 2 + c, side), (r1, h / 2 - c, outer),
            (r1 - c, h / 2, side), (r0, h / 2, side)]
    rows = []
    for i in range(n if full else n + 1):
        a = a0 + (a1 - a0) * i / n
        rows.append([Vector((r * sin(a), y, r * cos(a))) for r, y, _ in prof])
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % len(rows)]
        for j in range(len(prof)):
            m = inner if j == 0 else prof[j][2]
            face(m, [b[j - 1], b[j], a[j], a[j - 1]])
    if not full:
        face(side, rows[0])
        face(side, rows[-1][::-1])


def spire(length, r, n=6, tip=.26, tones=GEM, y0=-.03, y1=None, slant0=0, slant1=0, wound=RUNE, turn=0, lean=0):
    """A faceted crystal along +Y, or the slice of one between y0 and y1 (fractions kept in metres)."""
    neck = length * (1 - tip)
    prof = lambda y: r * (.82 + .18 * min(1, max(0, y) / (neck * .6)))
    pick = [rng.choice(tones) for _ in range(n)]
    for i in range(1, n):           # neighbours never share a tone
        while pick[i] == pick[i - 1]:
            pick[i] = rng.choice(tones)
    wide = [1 + .16 * sin(2.3 * i + turn) for i in range(n)]
    def row(y, slant=0, k=1):
        out = []
        for i in range(n):
            a = i * tau / n + turn
            x, z = prof(y) * k * wide[i] * sin(a), prof(y) * k * wide[i] * cos(a)
            out.append(Vector((x, y + slant * x, z)))
        return out
    a = row(y0, slant0)
    if y1 is None:
        b = row(neck)
        apex = Vector((lean * r, length, .2 * r))
        join(lambda j: pick[j], a, b)
        for j in range(n):
            face(pick[(j + 2) % n], [b[j - 1], b[j], apex])
    else:
        b = row(y1, slant1)
        join(lambda j: pick[j], a, b)
        c = sum(b, Vector()) / n
        for j in range(n):
            face(wound, [b[j - 1], b[j], c])
    face(wound if y0 > 0 else V3, a[::-1])


def gem(h, r, n=4, tones=(DATA, DEEP), rim=RUNE, waist=.045):
    """Bipyramid with a bright girdle."""
    top, bot = Vector((0, h / 2, 0)), Vector((0, -h / 2, 0))
    a, b = ring(-waist / 2, r, n), ring(waist / 2, r, n)
    join(rim, a, b)
    for j in range(n):
        face(tones[j % len(tones)], [b[j - 1], b[j], top])
        face(tones[(j + 1) % len(tones)], [a[j], a[j - 1], bot])


def rock(m, r, h, d=None, n=7, top=.62):
    """Squat boulder standing on y = 0."""
    d = d or r
    turn = rng.random() * tau
    prev = None
    for f, k in [(0, .92), (.45, 1), (.85, .8), (1, top * .6)]:
        row = []
        for i in range(n):
            a = i * tau / n + turn
            q = k * rng.uniform(.84, 1.08)
            y = h * f * (rng.uniform(.88, 1.1) if 0 < f < 1 else 1)
            row.append((r * q * sin(a), y, d * q * cos(a)))
        if prev:
            join(m, prev, row)
        else:
            face(m, row[::-1])
        prev = row
    face(m, prev)


# ---------------------------------------------------------------- runes

GLYPHS = {      # strokes on a 2 x 3 grid; half circuit diagram, half alphabet
    'a': [(0, 0, 0, 3), (0, 3, 2, 2), (2, 2, 0, 1)],
    'b': [(0, 0, 0, 3), (2, 0, 2, 3), (0, 2, 2, 1)],
    'c': [(2, 3, 0, 3), (0, 3, 0, 0), (0, 0, 2, 0), (1, 1.5, 2, 1.5)],
    'd': [(1, 0, 1, 3), (0, 2, 1, 3), (1, 3, 2, 2), (0, 0, 2, 0)],
    'e': [(0, 0, 2, 3), (0, 3, 2, 0)],
    'f': [(0, 0, 0, 3), (0, 3, 2, 3), (0, 1.6, 1.5, 1.6)],
    'g': [(1, 3, 0, 1.5), (0, 1.5, 1, 0), (1, 0, 2, 1.5), (2, 1.5, 1, 3)],
    'h': [(0, 3, 2, 3), (1, 3, 1, 0), (0, 1, 2, 1)],
    '0': [(0, 0, 0, 3), (0, 3, 2, 3), (2, 3, 2, 0), (2, 0, 0, 0), (.2, .4, 1.8, 2.6)],
    '1': [(1, 0, 1, 3), (0, 2.2, 1, 3), (0, 0, 2, 0)],
}
FLAT = lambda x, y, z: (x, y, z)


def bar(m, x0, y0, x1, y1, w, z=.008, surf=FLAT, n=1):
    """A lit line lying just above a surface."""
    d = Vector((x1 - x0, y1 - y0))
    e = d.normalized() * w / 2
    s = Vector((-e.y, e.x))
    p, q = Vector((x0, y0)) - e, Vector((x1, y1)) + e
    for i in range(n):
        a, b = p.lerp(q, i / n), p.lerp(q, (i + 1) / n)
        face(m, [surf(*v, z) for v in (a - s, b - s, b + s, a + s)])


def runes(m, text, x, y, h, z=.008, surf=FLAT, weight=.13):
    """Text with its lower left corner at (x, y); returns where it stopped."""
    u = h / 3
    for ch in text:
        for a, b, c, d in GLYPHS.get(ch, ()):
            bar(m, x + a * u * .8, y + b * u, x + c * u * .8, y + d * u, h * weight, z, surf)
        x += u * (2.5 if ch != ' ' else 1.3)
    return x


def rune_width(text, h):
    return sum(h / 3 * (2.5 if c != ' ' else 1.3) for c in text) - h / 3 * .9


def moss(x, y, z, r, h=.05):
    with at(x, y, z):
        rock(MOSS, r, h, r * rng.uniform(.55, .8), 6, .95)


# ---------------------------------------------------------------- this pack's own tools

def loft(m, rows, k=None, smooth=False, caps=(True, True), wrap=False):
    """Skin a stack of convex sections with unrolled UVs, turned outward by signed volume.

    m is a material, or a function of (band, side). wrap closes the texture on itself.
    """
    rows = [[Vector(p) for p in r] for r in rows]
    n = len(rows[0])
    pick = m if callable(m) else lambda i, j: m
    s = solid() if smooth else 0
    wide = max(rows, key=lambda r: sum((r[j] - r[j - 1]).length for j in range(n)))
    u = [0]
    for j in range(n):
        u.append(u[-1] + (wide[(j + 1) % n] - wide[j]).length)
    v = [0]
    for a, b in zip(rows, rows[1:]):
        v.append(v[-1] + sum((q - p).length for p, q in zip(a, b)) / n)
    jobs = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        for j in range(n):
            q = (j + 1) % n
            jobs.append((pick(i, j), [a[j], a[q], b[q], b[j]], [(u[j], v[i]), (u[j + 1], v[i]), (u[j + 1], v[i + 1]), (u[j], v[i + 1])], s))
    lids = [(pick(0, 0), rows[0][::-1], None, 0), (pick(len(rows) - 2, 0), rows[-1], None, 0)]
    vol = sum(p[0].dot(p[i].cross(p[i + 1])) for _, p, _, _ in jobs + lids for i in range(1, len(p) - 1))
    for mat, pts, uv, soft in jobs + [l for l, keep in zip(lids, caps) if keep]:
        if uv:
            t = k or PAINT[mat][5]
            tu = u[-1] / max(1, round(u[-1] / t)) if wrap else t
            uv = [(x / tu, y / t) for x, y in uv]
        face(mat, pts if vol > 0 else pts[::-1], soft, uv if vol > 0 or not uv else uv[::-1])


def turret(m, profile, n=12, turn=0, **kw):
    """A lathe whose masonry courses run level all the way round."""
    loft(m, [ring(y, r, n, turn) for y, r in profile], wrap=True, **kw)


def beam(m, p, q, w, d=None, up=(0, 0, 1)):
    """Squared timber from p to q; w across, d along `up`."""
    p, q, d = Vector(p), Vector(q), d or w
    t = (q - p).normalized()
    a = t.cross(Vector(up)).normalized() * w / 2
    b = a.cross(t).normalized() * d / 2
    loft(m, [[c + a + b, c - a + b, c - a - b, c + a - b] for c in (p, q)])


def inlay(m, r0, r1, n=24):
    """Flat lit band on the ground plane."""
    join(m, ring(0, r1, n), ring(0, r0, n))


def crescent(r, c=.25, gap=35, n=10):
    """Moon outline with its horns up, counter-clockwise."""
    g = radians(gap)
    e = Vector((r * sin(g), r * cos(g)))
    r2 = hypot(e.x, e.y - c * r)
    b = atan2(e.x, e.y - c * r)
    out = [(-r * sin(g + (tau - 2 * g) * i / n), r * cos(g + (tau - 2 * g) * i / n)) for i in range(n + 1)]
    inn = [(r2 * sin(b + (tau - 2 * b) * i / n), c * r + r2 * cos(b + (tau - 2 * b) * i / n)) for i in range(1, n)]
    return out + inn


def phase(r, lit, n=6):
    """The lit part of a moon, limb toward +X. lit 0 is new, 1 is full."""
    k = 1 - 2 * lit
    t = [-pi / 2 + pi * i / n for i in range(n + 1)]
    return [(r * cos(a), r * sin(a)) for a in t] + [(k * r * cos(a), r * sin(a)) for a in t[-2:0:-1]]


def lantern(s=1):
    """Gold and glass lamp standing on y = 0, 0.62 tall at s = 1."""
    with at(s=s):
        lathe(IRON, [(0, .10), (.05, .13), (.09, .11)], 6)
        lathe(HONEY, [(.09, .085), (.32, .115)], 6)
        for p, q in list(zip(ring(.08, .105, 6), ring(.33, .135, 6)))[::2]:
            beam(IRON, p, q, .022, up=(p[0], 0, p[2]))
        lathe(IRON, [(.32, .17), (.35, .17), (.50, .045)], 6)
        lathe(GOLD, [(.49, .05), (.62, .004)], 4)


def lancet(w, h):
    return [(-w / 2, 0), (w / 2, 0), (w / 2, h * .60), (w * .34, h * .84), (0, h), (-w * .34, h * .84), (-w / 2, h * .60)]


def window(w, h, frame=TRIM):
    """Lit gothic window on the plane z = 0, sill at y = 0."""
    f = .075
    plate(frame, inset(lancet(w, h), -f), -.16, .07, .02, pockets=[(lancet(w, h), .05, HONEY, BRASS)], back=False)
    with at(z=.045):
        bar(IRON, 0, 0, 0, h * .97, .028, 0)
        for y in (.27, .58):
            bar(IRON, -w * .48, h * y, w * .48, h * y, .026, .002)
    block(frame, 0, -.12, .03, w + .24, .07, .20, .015, cut=0)


def medal(r, poly, m=RUNE, n=12):
    """Gold roundel facing +Z with a lit sign on it."""
    plate(GOLD, disc(0, 0, r, n, pi / n), -.08, .035, 0, back=False, pockets=[(disc(0, 0, r * .80, n, pi / n), .02, ONYX, BRASS)])
    cap(m, poly, .024)


def shards(spec):
    """Loose splinters: (x, y, z, length, tones)."""
    for x, y, z, l, tones in spec:
        with at(x, y, z, rx=rng.uniform(-30, 30), ry=rng.uniform(0, 90), rz=rng.uniform(-30, 30)):
            gem(l, l * .28, 4, tones, tones[0], l * .10)


# ---------------------------------------------------------------- 1. lunar arch

def lunar_arch():
    R, CY, TIP = 2.9, 2.9, radians(7)

    def shape(th):
        u = max(0, (th - TIP) / (pi - TIP))
        return .98 * sin(u * pi / 2) ** .8 + .02, .02 + .56 * u ** .6

    def section(s, th, grow=0):
        t, d = shape(th)
        rc, h, d = R - t / 2, t / 2 + grow, d + grow
        c = min(h, d) * .38
        return [(s * (rc + a) * sin(th), CY + (rc + a) * cos(th), b) for a, b in
                [(h - c, d), (h, d - c), (h, c - d), (h - c, -d), (c - h, -d), (-h, c - d), (-h, d - c), (c - h, d)]]

    part('Lunar_Terrace')
    for m, w, d, y0, y1, c in [(COB, 6.4, 3.9, 0, .22, 1.15), (TRIM, 5.7, 3.3, .22, .44, .95), (TRIM, 4.95, 2.7, .44, .66, .75)]:
        slab(m, rect(-w / 2, -d / 2, w / 2, d / 2, c), y0, y1, .035)
    slab(MOON, disc(0, 0, 1.52, 16, pi / 16), .66, .98, .04, TRIM)
    with at(y=.985):
        inlay(RUNE, 1.15, 1.22)
        inlay(GOLD, .84, .92)
    with at(y=.984, rx=-90):
        cap(STAR, crescent(.60), .008)
    for sx in (-1, 1):
        for sz in (-1, 1):
            with at(sx * 2.42, .22, sz * 1.18):
                block(TRIM, 0, 0, 0, .50, .16, .50, .03)
                block(MOON, 0, .16, 0, .36, .50, .36, .03)
                block(GOLD, 0, .66, 0, .46, .08, .46, .02)
                with at(y=.74):
                    lantern(1.05)
        # Buttress shoes that carry the horns.
        with at(sx * 2.02, .60, 0, rz=-sx * 24):
            block(TRIM, 0, -.12, 0, .62, .52, 1.34, .05)
            block(GOLD, 0, .40, 0, .52, .07, 1.22, .02)
    for x, y, z, r in [(-2.6, .20, .30, .24), (2.7, .20, -.2, .22), (-1.5, .20, 1.72, .26), (1.9, .42, 1.25, .18), (-2.2, .42, -1.2, .2), (.9, .20, -1.75, .24)]:
        moss(x, y, z, r, .07)

    part('Lunar_Horns')
    cuts = [radians(a) for a in (154, 138, 122.5, 107.5, 93, 79, 65.5, 53, 41.5, 31, 21.5)]
    for s in (-1, 1):
        loft(RUNE, [section(s, cuts[0] + (cuts[-1] - cuts[0]) * i / 9, -.055) for i in range(10)], caps=(False, False))
        for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
            g, e = .007, .016
            swell = .025 if i % 2 else 0
            loft(MOON, [section(s, a - g, swell - .045), section(s, a - g - e, swell), section(s, b + g + e, swell), section(s, b + g, swell - .045)], caps=(False, False))
        for th in (cuts[2], cuts[5], cuts[8]):
            loft(GOLD, [section(s, th + q, w) for q, w in [(.026, .02), (.018, .06), (-.018, .06), (-.026, .02)]], caps=(False, False))
        loft(GOLD, [section(s, radians(a), w) for a, w in [(22.2, .02), (21.2, .05), (19.8, .05), (18.8, 0), (13, .012), (7, 0)]])
        for i, lit in [(0, 1), (2, .72), (4, .48), (6, .26)]:
            th = (cuts[i] + cuts[i + 1]) / 2
            t, d = shape(th)
            for back in (0, 180):
                with at(s * (R - t / 2) * sin(th), CY + (R - t / 2) * cos(th), -d if back else d, ry=back):
                    turn = (-s if back else s) * (pi / 2 - th)
                    side = 1 if (s > 0) != bool(back) else -1
                    r = min(.21, t * .30)
                    lamp_ = phase(r * .66, lit) if lit < 1 else disc(0, 0, r * .62, 10)
                    if side < 0:
                        lamp_ = [(-x, y) for x, y in lamp_[::-1]]
                    with at(z=.03 if i % 2 else 0, rz=turn * 180 / pi):
                        medal(r, lamp_, RUNE if lit < .9 else STAR, 9)

    C = (0, 3.36, 0)
    part('Lunar_GlowRingOuter', C)
    with at(*C, rx=90 - 8, ry=10):
        hoop(GOLD, STAR, GOLD, 1.27, 1.42, .16, n=30)
        for i in range(8):
            a = i * tau / 8
            with at(1.46 * sin(a), 0, 1.46 * cos(a), ry=a * 180 / pi, rx=90):
                gem(.36 if i % 2 == 0 else .24, .075, 4, (PALE, DATA), RUNE, .03)
    part('Lunar_GlowRingMiddle', C)
    with at(*C, rx=62, rz=30):
        hoop(RUNE, RUNE, PALE, 1.02, 1.11, .08, n=24)
    part('Lunar_GlowRingInner', C)
    with at(*C, rx=70, rz=-38):
        hoop(STAR, STAR, GOLD, .78, .86, .08, n=20)
    part('Lunar_GlowMoon', C)
    with at(*C):
        plate(STAR, crescent(.56, n=12), -.09, .09, .035, GOLD, bback=.035)
        with at(y=.12):
            gem(.66, .19, 6, (PALE, DATA, DEEP), RUNE, .05)
    export('landmark_lunar_arch_v4')


# ---------------------------------------------------------------- 2. waystone tier 2

def waystone_tier2():
    RP, W, SPRING = 1.50, 1.02, 2.62          # pillar circle, half opening, spring line

    def rib(m, d0, d1, z0, z1, foot=0, n=7, k=None):
        """Pointed two-centred arch in the XY plane, spring line at y = 0."""
        half = []
        for i in range(n + 1):
            row = []
            for d in (d0, d1):
                r = 2 * W + d
                a = acos(W / r) * i / n
                row.append((r * cos(a) - W, r * sin(a)))
            half.append(row)
        if foot:
            half.insert(0, [(x, -foot) for x, _ in half[0]])
        path = half + [[(-x, y) for x, y in row] for row in half[-2::-1]]
        loft(m, [[(p[0], p[1], z0), (q[0], q[1], z0), (q[0], q[1], z1), (p[0], p[1], z1)] for p, q in path], k)

    part('Waystone_Dais')
    lathe(COB, [(0, 1.90), (.17, 1.90), (.21, 1.86)], 12, pi / 12)
    lathe(TRIM, [(.21, 1.72), (.38, 1.72), (.42, 1.68)], 12, pi / 12)
    with at(y=.425):
        inlay(GOLD, 1.04, 1.10, 30)
        inlay(RUNE, .92, .96, 30)
        for i in range(12):
            with at(ry=i * 30, rx=-90):
                bar(RUNE if i % 3 else STAR, 0, .66, 0, .84, .05, .006)
        with at(rx=-90):
            for i in range(3):
                with at(rz=i * 120 + 60):
                    cap(IOL, [(-.10, .16), (.10, .16), (0, .58)], .006)
    for i in range(3):              # low treads between the pillars
        with at(ry=i * 120):
            slab(TRIM, rect(-.72, -1.84, .72, -1.4, .08), 0, .30, .03)

    part('Waystone_Pillars')
    for i in range(3):
        with at(ry=60 + 120 * i):
            with at(z=RP):
                lathe(TRIM, [(.36, .39), (.62, .39), (.68, .33), (.92, .31), (.98, .35)], 8, pi / 8)
                lathe(GOLD, [(.98, .36), (1.05, .36)], 8, pi / 8)
                turret(STONE, [(1.05, .22), (2.30, .20)], 8, pi / 8, k=1.4)
                for j in range(4):
                    with at(ry=45 + 90 * j):
                        with at(z=.215, y=1.05):
                            lathe(V1, [(0, .085), (.10, .062), (1.14, .056), (1.26, .085)], 6, smooth=False)
                for y in (1.62,):
                    lathe(GOLD, [(y, .27), (y + .03, .305), (y + .08, .305), (y + .11, .27)], 8, pi / 8)
                with at(y=1.70, ry=0):
                    with at(z=.30):
                        gem(.34, .085, 4, (PALE, DATA), RUNE, .03)
                lathe(GOLD, [(2.30, .29), (2.36, .31), (2.40, .29)], 8, pi / 8)
                lathe(TRIM, [(2.40, .27), (2.60, .40), (2.70, .40), (2.70, .33), (3.02, .30)], 8, pi / 8)
                lathe(GOLD, [(3.02, .35), (3.08, .35)], 8, pi / 8)
                lathe(STONE, [(3.08, .30), (3.75, .06)], 8, pi / 8)
                for j in range(4):
                    with at(ry=90 * j + 45, z=0):
                        with at(z=.29, y=3.06):
                            lathe(GOLD, [(0, .055), (.08, .065), (.26, .004)], 4)
                lathe(GOLD, [(3.70, .075), (3.76, .10), (3.82, .06)], 6)
                with at(y=3.80):
                    spire(.52, .085, 5, .45, (IOL, V1, V1), y0=0)

    part('Waystone_Arches')
    inr = RP / 2                    # the arch planes are the sides of the pillar triangle
    for i in range(3):
        with at(0, SPRING, 0, ry=120 * i):
            with at(z=inr):
                rib(STONE, .06, .30, -.15, .15, .10, k=1.5)
                rib(GOLD, 0, .08, -.19, .19, .16)
                rib(GOLD, .28, .35, -.10, .10, 0)
                for zz in (.156,):
                    rib(RUNE, .15, .20, .10, zz, 0)
                for s in (-1, 1):   # crockets climbing the back of the arch
                    for f in (.30, .50, .70, .87):
                        r = 2 * W + .34
                        a = acos(W / r) * f
                        with at(s * (r * cos(a) - W), r * sin(a), 0, rz=s * (a * 180 / pi - 90)):
                            lathe(GOLD, [(-.02, .05), (.07, .075), (.19, .004)], 4, pi / 4)
                with at(y=2.10, z=.22):
                    medal(.23, crescent(.15), STAR, 12)
        # Vault rib from each apex up to the crown.
        with at(ry=120 * i):
            pts = [(SPRING + 2.02, inr + .02), (4.70, .52), (4.74, .30), (4.76, .10)]
            loft(GOLD, [[(-.07, y - .09, z), (.07, y - .09, z), (.07, y + .06, z), (-.07, y + .06, z)] for y, z in pts])
    part('Waystone_Crown')
    lathe(GOLD, [(4.52, .05), (4.58, .20), (4.66, .28), (4.80, .28), (4.86, .20), (4.90, .20)], 9)
    lathe(STONE, [(4.90, .17), (5.00, .13)], 6)
    with at(y=4.92):
        spire(.52, .13, 6, .5, (IOL, V1, V1), y0=0)
    for i in range(6):
        a = i * tau / 6
        with at(.235 * sin(a), 4.80, .235 * cos(a), ry=a * 180 / pi, rx=16):
            lathe(GOLD, [(0, .035), (.08, .05), (.27, .004)], 4, pi / 4)

    V = (0, 2.35, 0)
    part('Waystone_GlowVeil', V)
    n = 9
    for i in range(n):              # a curtain of long crystals, violet above and cyan below
        t = (i - (n - 1) / 2) / ((n - 1) / 2)
        x = .76 * t
        top = 4.30 - 1.35 * abs(t) ** 1.7
        bot = .98 + .30 * abs(t) + (.24 if i % 2 else 0)
        z = -.16 * (1 - t * t) + (.045 if i % 2 else 0)
        w = .118
        fr = [0, .13, .36, .60, .82, 1]
        wid = [0, .8, 1, 1, .9, 0]
        tone = [(RUNE, DATA), (DATA, RUNE), (DATA, AZURE), (AZURE, V1), (IOL, V1)]
        shift = rng.uniform(-.05, .05)
        rows = []
        for f, q in zip(fr, wid):
            y = bot + (top - bot) * min(1, max(0, f + (shift if 0 < f < 1 else 0)))
            q = max(q, .02)
            rows.append([(x + w * q, y, z), (x, y, z - .10 * q), (x - w * q, y, z), (x, y, z + .10 * q)])
        loft(lambda b, j: tone[b][(j + i) % 2], rows)
    part('Waystone_GlowShards', V)
    shards([(-.98, 1.35, .30, .26, (RUNE, DATA)), (.95, 1.15, -.25, .20, (RUNE, DATA)), (1.0, 2.15, .22, .24, (IOL, V1)),
            (-.92, 2.55, -.20, .20, (IOL, V1)), (.28, .78, .42, .18, (RUNE, DATA)), (-.36, .74, -.40, .16, (RUNE, DATA))])
    export('landmark_waystone_tier2_v4')


# ---------------------------------------------------------------- 3. windmill tower

def windmill_tower():
    prof = [(.30, 1.52), (.75, 1.40), (1.62, 1.24), (2.70, 1.10), (3.86, 1.00)]
    N = 14
    def wall(y):
        for (y0, r0), (y1, r1) in zip(prof, prof[1:]):
            if y <= y1:
                f = (y - y0) / (y1 - y0)
                return r0 + (r1 - r0) * f, atan2(r0 - r1, y1 - y0) * 180 / pi

    @contextmanager
    def on_wall(ang, y, out=0):
        r, tilt = wall(y)
        with at(ry=ang):
            with at(0, y, r * cos(pi / N) + out, rx=-tilt):
                yield

    part('Windmill_Tower')
    lathe(COB, [(0, 2.05), (.10, 2.02), (.30, 1.72), (.32, 1.45)], N, pi / N)
    for i in range(12):             # hillside boulders bedding the footing
        a = i * tau / 12 + .26
        if abs(((a + pi) % tau) - pi) < .42:
            continue
        r = rng.uniform(.26, .46)
        with at(1.80 * sin(a), 0, 1.80 * cos(a)):
            rock(STONE if i % 3 else COB, r, r * rng.uniform(.9, 1.5), r * .9, 6)
    turret(ASH, prof, N, pi / N, caps=(False, False))
    for y, h, o in [(.30, .16, .09), (3.70, .10, .06)]:
        r = wall(y + h / 2)[0]
        lathe(TRIM, [(y, r + o), (y + h - .03, r + o), (y + h, r + o - .04)], N, pi / N)
    for ang, y, w, h in [(40, 2.42, .34, .82), (-42, 2.58, .34, .82), (100, 2.45, .32, .78), (-104, 2.3, .32, .78), (180, 2.55, .36, .88)]:
        with on_wall(ang, y):
            window(w, h)
    # Porch: arched plank door, steps, lamp.
    with on_wall(0, .32, .02):
        plate(TRIM, inset(lancet(.66, 1.18), -.12), -.25, .13, .03, pockets=[(lancet(.66, 1.18), .08, WOOD, BRASS)], back=False)
        with at(z=.055):
            for y in (.24, .66):
                bar(IRON, -.30, y, .24, y, .055, .004)
            with at(.21, .46, 0):
                plate(GOLD, disc(0, 0, .045, 8), 0, .04, .02, back=False)
            cap(HONEY, disc(0, .90, .10, 8), .005)
    for i, (z, w, h) in enumerate([(2.02, 1.10, .11), (1.80, .98, .22), (1.62, .90, .33)]):
        block(TRIM, 0, 0, z, w, h, .42, .025)
    for x, z, r, y0 in [(-1.02, 1.55, .20, .16), (-1.28, 1.36, .17, .16)]:      # flour sacks
        with at(x, y0, z, rz=rng.uniform(-6, 6)):
            lathe(CLOTH, [(0, r * .8), (r * .7, r), (r * 1.6, r * .75), (r * 1.9, r * .22), (r * 2.25, r * .36)], 7, smooth=True)
            lathe(WINE, [(r * 1.84, r * .27), (r * 1.98, r * .27)], 7)
    with at(1.08, .14, 1.52):       # barrel
        turret(WOOD, [(0, .19), (.22, .24), (.44, .19)], 9, k=.8)
        for y in (.07, .33):
            lathe(IRON, [(y, .225), (y + .05, .235)], 9)

    # Timber gallery with a rail.
    part('Windmill_Gallery')
    G0, GR = 1.62, 1.72
    n = 12
    lathe(WOOD, [(G0 - .10, GR - .03), (G0 - .07, GR), (G0, GR)], n, pi / n)
    lathe(TIMBER, [(G0 - .17, GR - .10), (G0 - .10, GR - .10)], n, pi / n)
    posts = ring(0, GR - .07, n, pi / n)
    for i, (x, _, z) in enumerate(posts):
        x2, _, z2 = posts[(i + 1) % n]
        beam(TIMBER, (x, G0, z), (x, G0 + .56, z), .07, up=(x, 0, z))
        beam(TIMBER, (x, G0 + .53, z), (x2, G0 + .53, z2), .055, .08, up=(0, 1, 0))
        beam(TIMBER, (x, G0 + .27, z), (x2, G0 + .27, z2), .035, .045, up=(0, 1, 0))
        if i % 2 == 0:
            beam(TIMBER, (x * .72, G0 - .72, z * .72), (x * .97, G0 - .12, z * .97), .09, up=(x, 0, z))
    for s in (-1, 1):
        with at(s * .60, G0 - .74, 1.72):
            lantern(.92)
        beam(IRON, (s * .60, G0 - .17, 1.72), (s * .60, G0 - .14, 1.40), .05, up=(0, 1, 0))

    # Jettied timber storey.
    part('Windmill_Cap')
    A, B, r = 3.86, 5.12, 1.24
    lathe(WOOD, [(A - .12, 1.04), (A, r + .06), (A + .10, r + .06)], 8, pi / 8)
    lathe(PLASTER, [(A + .10, r - .03), (B, r - .03)], 8, pi / 8)
    lathe(TIMBER, [(B - .13, r + .03), (B, r + .03)], 8, pi / 8)
    ap = (r - .03) * cos(pi / 8)
    hw = r * sin(pi / 8)
    for i in range(8):
        x, _, z = ring(0, r, 8, pi / 8)[i]
        beam(TIMBER, (x, A + .08, z), (x, B - .04, z), .15, up=(x, 0, z))
        with at(ry=45 * i):
            with at(0, A + .10, ap):
                if i in (1, 7, 3, 5, 4):
                    with at(y=.24):
                        window(.36, .70, TIMBER)
                    for s in (-1, 1):
                        beam(TIMBER, (s * .43, .02, .005), (s * .26, .34, .005), .08, .06)
                elif i:
                    beam(TIMBER, (-hw + .06, .02, 0), (hw - .06, B - A - .2, 0), .09, .07)
                    beam(TIMBER, (hw - .06, .02, 0), (-hw + .06, B - A - .2, 0), .09, .06)
        lathe_b = ring(0, 1.02, 8, 0)[i]
        beam(TIMBER, (lathe_b[0] * .98, A - .50, lathe_b[2] * .98), (lathe_b[0] * 1.17, A - .02, lathe_b[2] * 1.17), .11, up=lathe_b)

    # Fishscale dome: every course laps the one under it, with a scalloped hem.
    part('Windmill_Dome')
    line = [(5.06, 1.56), (5.25, 1.50), (5.46, 1.39), (5.68, 1.23), (5.89, 1.02), (6.08, .78), (6.25, .54), (6.42, .33), (6.60, .18), (6.78, .10)]
    n = 20
    for i, ((y0, r0), (y1, r1)) in enumerate(zip(line, line[1:])):
        dip = .055 * r0 ** .5
        turn = (i % 2) * tau / n
        hem = [Vector((x * (1 if j % 2 else .985), y0 - (dip if j % 2 else -.01), z * (1 if j % 2 else .985))) for j, (x, _, z) in enumerate(ring(0, r0 + .045, n, turn))]
        crown = ring(y1 + .02, r1 - .015, n, turn)
        reps = max(2, round(r0 * tau / PAINT[SLATE][5]))
        for j in range(n):
            q = (j + 1) % n
            face(SLATE, [hem[j], hem[q], crown[q], crown[j]], 0,
                 [(j / n * reps, i * .19), ((j + 1) / n * reps, i * .19), ((j + 1) / n * reps, i * .19 + .21), (j / n * reps, i * .19 + .21)])
        under = ring(y0 + .03, r0 - .06, n, turn)
        if i:
            join(ONYX, under, hem)
        else:
            join(TIMBER, ring(5.08, r - .1, n, turn), hem)
    lathe(GOLD, [(6.72, .10), (6.76, .15), (6.82, .15), (6.86, .06), (6.93, .03)], 8)
    with at(0, 7.035, 0):
        plate(GOLD, crescent(.165, n=10), -.03, .03, .012, bback=.012)
    # Crescent dormers either side.
    for s in (-1, 1):
        with at(ry=s * 90):
            with at(0, 5.30, 1.28):
                plate(TIMBER, inset(lancet(.32, .42), -.06), -.4, .20, .02, pockets=[(lancet(.32, .42), .05, HONEY, BRASS)], back=False)
                for t in (-1, 1):
                    loft(SLATE, [[(0, .52, z), (t * .32, .17, z), (t * .35, .22, z), (0, .60, z)] for z in (-.50, .27)])
                bar(IRON, 0, 0, 0, .40, .026, .155)

    HUB = (0, 4.70, 1.70)
    part('Windmill_Axle')
    with at(0, 4.70, 0, rx=90):
        lathe(TIMBER, [(1.02, .24), (1.24, .24), (1.24, .15), (1.62, .13)], 8)
        lathe(GOLD, [(1.20, .27), (1.27, .27)], 8)
    part('Windmill_Sails', HUB)
    L = 2.44
    with at(*HUB):
        with at(rx=90):
            lathe(TIMBER, [(-.12, .22), (.10, .22)], 8, pi / 8)
            lathe(GOLD, [(.08, .25), (.14, .25), (.17, .19), (.27, .11), (.36, .015)], 8, pi / 8)
        for q in range(4):
            with at(rz=90 * q + 36):
                with at(ry=-11):
                    beam(TIMBER, (0, .12, 0), (0, L, 0), .105, .10)
                    y0, y1, w = .52, L - .04, .66
                    for x in (.36, w):
                        beam(WOOD, (x, y0, .025), (x, y1, .025), .045)
                    m = 7
                    for i in range(m + 1):
                        y = y0 + (y1 - y0) * i / m
                        beam(WOOD, (-.10, y, .035), (w + .04, y, .035), .045)
                    # Cloth laced behind the lattice, bellied between bars; the heel stays open.
                    start = 1 if q != 2 else 3
                    xs = [.03, .24, .45, w]
                    rows = []
                    for i in range(2 * start, 2 * m + 1):
                        y = y0 + (y1 - y0) * i / (2 * m)
                        rows.append([Vector((x, y, -.012 - (.06 if i % 2 else 0) - .05 * sin(pi * j / 3))) for j, x in enumerate(xs)])
                    for i, (a, b) in enumerate(zip(rows, rows[1:])):
                        mm = WINE if (i + 2 * start) // 2 in (m - 1, m - 3) else CLOTH
                        for j in range(1, len(xs)):
                            quad = [a[j - 1], a[j], b[j], b[j - 1]]
                            face(mm, quad)
                            face(mm, [p - Vector((0, 0, .012)) for p in quad[::-1]])
    export('landmark_windmill_tower_v4')


# ---------------------------------------------------------------- 4. crystal geyser

def crystal_geyser():
    prof = [(0, 1.80), (.16, 1.70), (.36, 1.42), (.56, 1.16), (.62, 1.02), (.50, .84), (.26, .70)]

    def ground(r):
        for (y0, r0), (y1, r1) in zip(prof, prof[1:5]):
            if r >= r1:
                return y0 + (y1 - y0) * (r0 - min(r, r0)) / (r0 - r1)
        return .62

    part('Geyser_Basin')
    turret(lambda b, j: RUNE if b == 5 else (COB if b < 2 else STONE), prof, 20)
    with at(y=.262):
        cap_ = ring(0, .69, 20)
        face(RUNE, cap_)
    for i in range(11):             # crater lip, thrown up and outward
        a = i * tau / 11 + rng.uniform(-.1, .1)
        with at(1.08 * sin(a), .30, 1.08 * cos(a), ry=a * 180 / pi, rx=rng.uniform(14, 30)):
            h = rng.uniform(.50, .82)
            w = rng.uniform(.46, .60)
            poly = [(-w / 2, 0), (w / 2, 0), (w * .42, h * .62), (w * rng.uniform(-.05, .25), h), (-w * .40, h * .72)]
            plate(STONE, poly, -.13, .13, .05, bback=.05)
    for i in range(12):             # rubble skirt
        a = i * tau / 12 + .2
        r = rng.uniform(.20, .34)
        with at(1.58 * sin(a), 0, 1.58 * cos(a)):
            rock(COB if i % 2 else STONE, r, r * rng.uniform(.8, 1.3), r, 6)
    for i in range(9):
        a = i * tau / 9 + rng.uniform(-.2, .2)
        d = rng.uniform(1.25, 1.6)
        moss(d * sin(a), ground(d) - .01, d * cos(a), rng.uniform(.16, .27), .07)

    part('Geyser_GlowFissures')
    for i in range(8):              # ridged seams running out of the vent
        a = i * tau / 8 + .18
        path = []
        for k in range(7):
            d = .98 + k * .135
            b = a + (.11 if k % 2 else -.11) * (.5 + k * .08) + rng.uniform(-.03, .03)
            path.append((Vector((d * sin(b), ground(d), d * cos(b))), .058 * (1 - k / 7.5)))
        side = Vector((cos(a), 0, -sin(a)))
        foot = lambda p: Vector((p.x, max(0, p.y - .05), p.z))
        rows = [[foot(p) + side * w, p + Vector((0, .05, 0)), foot(p) - side * w] for p, w in path]
        loft(RUNE, rows)

    part('Geyser_Spires')
    big = [     # heading, lean, length, radius, tones, offset from the vent
        (20, 5, 4.20, .46, GEM, .06), (98, 25, 3.45, .34, AETHER, .28), (-82, 27, 3.30, .35, GEM, .28),
        (-28, 17, 3.45, .30, AETHER, .34), (52, 19, 2.75, .29, GEM, .46), (165, 22, 3.20, .33, AETHER, .30),
        (-140, 23, 2.75, .31, GEM, .38), (76, 34, 2.05, .24, GEM, .50), (-62, 36, 2.05, .24, AETHER, .52),
        (8, 34, 2.05, .25, AETHER, .60), (128, 40, 1.9, .23, AETHER, .55), (-172, 42, 1.75, .22, GEM, .55), (-108, 45, 1.75, .20, AETHER, .6)]
    for i, (head, lean, length, r, tones, off) in enumerate(big):
        with at(ry=head):
            with at(0, .30, off, rx=lean):
                hurt = RUNE if tones is GEM else PALE
                if i in (0, 1, 2, 5):       # cracked through, light in the wound
                    c = length * (.50 if i else .56)
                    spire(length, r, 6, .28, tones, y1=c, slant1=.35, wound=hurt, turn=i)
                    with at(.03, .10, .02, rz=1.5):
                        spire(length, r, 6, .28, tones, y0=c, slant0=.35, wound=hurt, turn=i)
                else:
                    spire(length, r, 6, .32, tones, turn=i)
    for i in range(16):             # needles crowding the lip
        a = i * tau / 16 + rng.uniform(-.12, .12)
        with at(ry=a * 180 / pi):
            with at(0, .34, rng.uniform(.84, .98), rx=rng.uniform(28, 52)):
                spire(rng.uniform(.55, 1.05), rng.uniform(.075, .12), 5, .4, AETHER if i % 2 else GEM, turn=a)

    part('Geyser_GlowShards', (0, 3.4, 0))
    shards([(.62, 4.05, .30, .34, (RUNE, DATA)), (-.62, 3.92, .1, .30, (IOL, V1)), (1.28, 3.72, -.1, .22, (IOL, V1)), (-1.30, 3.42, .2, .24, (RUNE, DATA)),
            (.30, 3.55, .75, .20, (RUNE, DATA)), (-.35, 4.38, -.2, .20, (RUNE, DATA)), (1.55, 2.5, .5, .18, (RUNE, DATA)), (-1.6, 2.35, .45, .18, (IOL, V1)), (.1, 3.5, -.85, .24, (IOL, V1))])
    export('landmark_crystal_geyser_v4')


# ---------------------------------------------------------------- 5. floating obelisk

def floating_obelisk():
    part('Obelisk_Altar')
    for m, w, y0, y1 in [(COB, 3.0, 0, .30), (COB, 2.42, .30, .58), (TRIM, 1.86, .58, .86)]:
        slab(m, rect(-w / 2, -w / 2, w / 2, w / 2, .16), y0, y1, .035)
    for q in range(4):
        with at(ry=90 * q):
            block(TRIM, 0, 0, 1.28, .86, .16, .50, .025)        # half step on each side
            with at(0, .72, .93):
                plate(GOLD, rect(-.42, -.085, .42, .085, .03), -.03, .025, .015, back=False, pockets=[(rect(-.38, -.055, .38, .055, .02), .015, ONYX, BRASS)])
                runes(RUNE, ('0xfe', 'gdb0', 'h1ca', 'feb0')[q].replace('x', 'e'), -rune_width('abcd', .085) / 2, -.042, .085, .016)
        with at(ry=90 * q + 45):    # magnet claws, bent in toward the field
            path = [(.46, 1.46), (.95, 1.62), (1.45, 1.55), (1.80, 1.30)]
            sec = [.17, .145, .115, .085]
            rows = [[(-w, y, z - w * .8), (w, y, z - w * .8), (w, y + w * .2, z + w * .8), (-w, y + w * .2, z + w * .8)] for (y, z), w in zip(path, sec)]
            loft(OBS, rows)
            for k in (0, 1):
                y, z = path[k]
                w = sec[k] + .02
                block(GOLD, 0, y - .01 + .02 * k, z, 2 * w, .08, 1.8 * w, .015)
            with at(0, 1.80, 1.30, rx=-38):
                lathe(GOLD, [(-.03, .115), (.05, .115)], 4, pi / 4)
                spire(.34, .075, 4, .5, (RUNE, PALE), y0=.04)
    lathe(OBS, [(.86, .66), (.94, .62), (1.00, .50)], 12)
    lathe(GOLD, [(.98, .47), (1.07, .44), (1.07, .33), (1.02, .30)], 12)
    lathe(RUNE, [(1.00, .30), (1.035, .29)], 12)
    for x, z, y, r in [(-1.25, 1.1, .28, .20), (1.3, .75, .28, .22), (.8, -1.3, .28, .24), (-1.05, .55, .56, .15), (.55, 1.05, .56, .15), (-1.3, -.7, .28, .2), (-.75, -.72, .84, .13), (-.6, 1.38, .28, .15)]:
        moss(x, y, z, r, .07)

    def monolith(h, w0, w1, tip=0):
        """Tapered obsidian block, gold on every arris, base at y = 0."""
        def sq(y, w, c):
            return [(x, y, z) for x, z in [(w - c, w), (w, w - c), (w, c - w), (w - c, -w), (c - w, -w), (-w, c - w), (-w, w - c), (c - w, w)]]
        c = .055
        body = lambda b, j: GOLD if b in (0, 2) or j % 2 == 0 else OBS
        loft(body, [sq(0, w0 - c, c), sq(c, w0, c), sq(h - c, w1, c), sq(h, w1 - c, c)])
        if tip:
            w = w1 - c
            loft(lambda b, j: GOLD if b == 1 or j % 2 == 0 else OBS, [sq(h, w, .04), sq(h + tip * .62, w * .42, .03), sq(h + tip * .66, w * .40, .03)])
            with at(y=h + tip * .66):
                loft(RUNE, [sq(0, w * .30, .02), sq(tip * .34, .008, .002)])

    @contextmanager
    def side(q, h, w0, w1):
        with at(ry=90 * q):
            with at(0, 0, w0, rx=-atan2(w0 - w1, h) * 180 / pi):
                yield

    def eye(r):
        plate(GOLD, disc(0, 0, r, 16), -.02, .035, .015, back=False, pockets=[(disc(0, 0, r * .84, 16), .03, ONYX, BRASS)])
        for t in range(3):
            cap(RUNE, sector(r * .56, r * .70, t * tau / 3 + .25, (t + 1) * tau / 3 - .25, 4), .012)
        with at(z=.01):
            plate(RUNE, disc(0, 0, r * .30, 4), 0, .035, .02, back=False)

    BLOCKS = [('Obelisk_BlockLow', 1.62, 1.36, .70, .62, 0, 14, 2.5, -2), ('Obelisk_BlockMid', 3.38, 1.16, .60, .53, 0, -23, -3, 3), ('Obelisk_BlockTop', 4.94, .74, .50, .455, .74, 33, 2, -2.5)]
    for i, (name, y, h, w0, w1, tip, ry, rx, rz) in enumerate(BLOCKS):
        mid = h / 2
        part(name, (0, y + mid, 0))
        with at(0, y + mid, 0, ry=ry, rx=rx, rz=rz):
            with at(y=-mid):
                monolith(h, w0, w1, tip)
                with at(y=-.05):
                    lathe(RUNE, [(0, .16), (.05, .24)], 4, pi / 4)
                for q in range(4):
                    with side(q, h, w0, w1):
                        if i == 0:
                            for yy, text in [(.96, 'e0fg'), (.68, 'c1ab'), (.40, 'hd0e')]:
                                runes(RUNE if yy != .68 else STAR, text if q % 2 == 0 else text[::-1], -rune_width(text, .20) / 2, yy, .20, .010)
                            for s in (-1, 1):
                                bar(GOLD, -.44, .27 if s < 0 else 1.24, .44, .27 if s < 0 else 1.24, .03, .010)
                        elif i == 1:
                            with at(y=.60):
                                eye(.31)
                            for s in (-1, 1):
                                cap(RUNE, trace([(s * .43, .14), (s * .43, .34), (s * .35, .44)], .035) if s < 0 else trace([(.35, .44), (.43, .34), (.43, .14)], .035), .010)
                                bar(RUNE, s * .40, .92, s * .40, 1.02, .035, .010)
                        else:
                            with at(y=.36):
                                cap(STAR, crescent(.20), .010)
                                with at(0, .07, .0):
                                    plate(RUNE, disc(0, 0, .075, 4), 0, .025, .015, back=False)
                            for s in (-1, 1):
                                bar(RUNE, s * .33, .14, s * .33, .60, .032, .010)

    for name, y, r, rx, rz in [('Obelisk_GlowRingLow', 1.36, .98, 9, 5), ('Obelisk_GlowRingMid', 3.17, .98, -11, 7), ('Obelisk_GlowRingHigh', 4.75, .82, 9, -11)]:
        part(name, (0, y, 0))
        with at(0, y, 0, rx=rx, rz=rz):
            hoop(RUNE, RUNE, PALE, r - .10, r, .10, n=32)
            for j in range(4):          # gold clamps on the ring
                with at(ry=90 * j + 20):
                    block(GOLD, 0, -.08, r - .05, .20, .16, .17, .02)
    part('Obelisk_GlowField')
    for y0, y1 in [(1.03, 1.66), (2.94, 3.42), (4.50, 4.98)]:       # the pull between the pieces
        lathe(RUNE, [(y0, .085), ((y0 + y1) / 2, .035), (y1, .085)], 6)
    part('Obelisk_Debris', (0, 3.2, 0))
    for x, y, z, w, m in [(1.12, 2.25, .3, .17, OBS), (-1.10, 2.62, .25, .14, OBS), (-.95, 3.72, -.2, .13, OBS), (.92, 4.20, .1, .15, OBS), (-.80, 5.05, .15, .11, OBS),
                          (.72, 5.55, -.1, .09, DATA), (1.18, 3.05, -.25, .09, DATA), (-1.22, 1.95, -.1, .10, DATA), (.2, 3.9, -1.0, .13, OBS)]:
        with at(x, y, z, rx=rng.uniform(0, 60), ry=rng.uniform(0, 90)):
            cube(m, w, edge=GOLD if m == OBS else RUNE)
    export('landmark_floating_obelisk_v4')


ALL = {'landmark_lunar_arch_v4': lunar_arch, 'landmark_waystone_tier2_v4': waystone_tier2, 'landmark_windmill_tower_v4': windmill_tower,
       'landmark_crystal_geyser_v4': crystal_geyser, 'landmark_floating_obelisk_v4': floating_obelisk}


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
    print('CYCLES on', sc.cycles.device)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .29, .62, 1)
    bg.inputs[1].default_value = .55
    bloom(sc)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(20, 0), (-13, 0), (-15, .4), (-16.5, 1.6), (-17.3, 3.6), (-17.6, 24)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.034, .026, .085, 1)
    p.inputs['Roughness'].default_value = .55
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


def bloom(sc):
    """A breath of glow on the lit seams. Skipped if this Blender names things otherwise."""
    try:
        nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value = 1.4
        gl.inputs['Strength'].default_value = .22
        gl.inputs['Size'].default_value = .45
        nt.links.new(rl.outputs[0], gl.inputs[0])
        nt.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = nt
    except Exception as e:
        print('BLOOM skipped:', e)


def lamp(pos, target, watts, col, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, col, 'DISK', size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam')
    d.lens = lens
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o


def place(stem, x, z, yaw):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE = (1, .62, .33), (.22, .62, 1), (.62, .36, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def sheet():
    sc = studio(1600, 900, 16)
    for stem, x, z, yaw in [('landmark_floating_obelisk_v4', -10.15, -.2, 24), ('landmark_lunar_arch_v4', -4.75, -.6, 12), ('landmark_windmill_tower_v4', 1.2, -1.0, -8),
                            ('landmark_waystone_tier2_v4', 5.75, .2, -10), ('landmark_crystal_geyser_v4', 9.85, .3, -14)]:
        place(stem, x, z, yaw)
    lamp((-13, 15, 17), (-1, 2.8, 0), 6800, WARM, 6)
    lamp((15, 9, 17), (3, 2.6, 0), 2400, (.72, .66, 1), 9)
    lamp((14, 13, -10), (2, 3.4, 0), 6500, ICE, 5)
    lamp((-15, 11, -9), (-4, 3.6, 0), 5200, MAUVE, 5)
    camera(sc, (.05, 4.6, 31), (.05, 3.35, 0), 46)
    shoot(sc, SHEET)


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ONLY = ['landmark_%s_v4' % w for w in words if 'landmark_%s_v4' % w in ALL]
    try:
        if not words or 'build' in words or ONLY:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for name, make in ALL.items():
                rng.seed(name)
                if not ONLY or name in ONLY:
                    make()
        assert not over, over
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
