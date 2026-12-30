"""Hacker-lore relics (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_hacker_lore_pack.py -- [build] [sheet] [close=DIR]

With no words after `--` it builds and renders the sheet. `close=DIR` also saves one
plate per relic for review. All coordinates are Godot metres, Y up, front facing +Z;
only the final mesh conversion changes axes.
"""
import bpy, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, atan2, radians, sqrt
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/hacker_lore'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_04_hacker_lore.png'
BUDGET = (600, 4500)

# name: texture, colour, metal, rough, emission, metres per texture tile, albedo gain
PAINT = {
    'Obsidian':   ('obsidian_tech', 'ffffff', .10, .34, 0, 1.15, 1.9),
    'Porphyry':   ('amethyst_stone', 'ffffff', 0, .70, 0, 1.5, 1),
    'Cornice':    ('trim_stone', 'ffffff', 0, .66, 0, 1.3, 1),
    'Mossy':      ('mossy_cobble', 'ffffff', 0, .84, 0, 1.25, 1),
    'Onyx':       (None, '19132c', .15, .40, 0, 1, 1),
    'OnyxEdge':   (None, '6a5a9e', .25, .34, 0, 1, 1),
    'Wrought':    (None, '3a4454', .70, .39, 0, 1, 1),
    'Orichalcum': (None, 'ffb335', .68, .33, .22, 1, 1),
    'OldGold':    (None, 'a8641f', .60, .45, .10, 1, 1),
    'Runelight':  (None, '43e6ff', .12, .25, 2.5, 1, 1),
    'DataGlass':  (None, '27b4e0', .10, .16, .55, 1, 1),
    'DataDeep':   (None, '1a6fb8', .10, .16, .40, 1, 1),
    'Iolite':     (None, 'b05aff', .20, .30, 1.4, 1, 1),
    'VoidLight':  (None, '8648e6', .10, .18, .26, 1, 1),
    'VoidMid':    (None, '5c2bb8', .10, .18, .18, 1, 1),
    'VoidDeep':   (None, '32157a', .10, .18, .10, 1, 1),
    'ScryGlass':  (None, '07544c', .10, .14, .80, 1, 1),
    'Emerald':    (None, '3dffa8', .10, .25, 2.2, 1, 1),
    'Moss':       (None, '41683f', 0, .95, 0, 1, 1),
}
OBS, STONE, TRIM, COB, ONYX, EDGE, IRON, GOLD, BRASS, RUNE, DATA, DEEP, IOL, V1, V2, V3, SCRY, EMER, MOSS = PAINT
GEM = [V1, V1, V2, V2, V3]

rng = random.Random(1440)
mats = {}
parts = {}          # name -> (pivot, faces)
XF = [Matrix.Identity(4)]
counts = {}
DENSE = 1          # texture repeats, raised for the small relics


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- materials

def tex_pair(tex, gain):
    """The province albedo (levels lifted if asked) and a relief map read off it."""
    src = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
    w, h = src.size
    px = np.array(src.pixels[:], dtype='f').reshape(h, w, 4)
    albedo = src
    if gain != 1:
        lit = px.copy()
        lit[:, :, :3] = np.clip(lit[:, :, :3] * gain, 0, 1)
        albedo = bpy.data.images.new(tex + '_lit', w, h, alpha=False)
        albedo.pixels.foreach_set(lit.ravel())
        albedo.pack()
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
    for name, (tex, color, metal, rough, emit, _, gain) in PAINT.items():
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
            albedo, relief = tex_pair(tex, gain)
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


def face(m, pts, smooth=0):
    pts = [Vector(p) for p in pts]
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(b)
    if n.length < 1e-9:
        return
    k = PAINT[m][5] / DENSE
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
    assert BUDGET[0] <= tris <= BUDGET[1], (name, tris)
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


def shard(m, edge, w, h, d):
    """Flat broken triangle of stone, centred."""
    tri = [(-w * .5, -h * .42), (w * .5, -h * .3), (-w * .12, h * .55)]
    plate(m, tri, -d / 2, d / 2, d * .22, edge, bback=d * .22)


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
        rock(MOSS, r, h, r * rng.uniform(.55, .8), 8, .95)


# ---------------------------------------------------------------- 1. floppy monolith

def monolith():
    part('Monolith_Pedestal')
    block(COB, 0, 0, 0, 2.44, .22, 1.36, .04, cut=.16)
    block(TRIM, 0, .22, 0, 2.34, .17, 1.10, .035, cut=.12)
    block(COB, 0, .39, 0, 2.25, .19, .86, .035, cut=.08)
    for s in (-1, 1):
        for x in (.42, .84):
            block(GOLD, s * x, .245, .55, .05, .10, .03, .008, cut=.007)
    for x, y, z, r in [(-1.02, .20, .52, .17), (-.55, .20, .59, .11), (.95, .38, .44, .13), (1.05, .20, -.4, .17),
                       (-.98, .56, .34, .12), (.3, .56, .37, .10), (-.7, .20, -.55, .18), (.45, .37, -.46, .13)]:
        moss(x, y, z, r, .055)

    part('Monolith_Disk')
    W, H, C, F = 1.1, 2.86, .44, .25
    body = [(-W + .07, 0), (W - .07, 0), (W, .07), (W, .98), (W - .045, 1.05), (W - .03, 1.12), (W, 1.20), (W, H - C), (W - C, H), (-W + .07, H), (-W, H - .07),
            (-W, 1.98), (-W + .055, 1.92), (-W + .035, 1.83), (-W, 1.76), (-W, .07)]
    track = rect(-.66, H - 1.06, .60, H - .09)
    crack = [(.985, H - .50), (.93, H - .74), (.965, H - .90), (.80, H - 1.22), (.42, H - 1.17), (.16, H - 1.30),
             (.44, H - 1.235), (.78, H - 1.30), (.90, H - 1.14), (1.01, H - .90), (.975, H - .73)]
    if area(crack) < 0:
        crack.reverse()
    circuit = trace([(-.89, H - .24), (-.89, H - .62), (-.80, H - .74), (-.80, H - 1.02), (-.90, H - 1.14), (-.90, 1.62)], .032)
    node = disc(-.89, H - .155, .048, 4)
    foot = [rect(.70, .09, .87, .26), rect(-.87, .09, -.70, .26)]
    with at(0, .56, 0):
        plate(OBS, body, 0, F, .06, EDGE, back=False, pockets=[
            (track, .055, ONYX), (crack, .05, IOL, V3), (circuit, .03, RUNE, ONYX), (node, .03, RUNE, ONYX),
            (foot[0], .10, RUNE, EDGE), (foot[1], .10, ONYX, EDGE)])
        # Folded shutter: wraps over the top edge like the real sheet of metal.
        S0, S1 = -.52, .50
        window = rect(.10, H - .90, .36, H - .20, .03)
        combs = [(rect(-.40, H - .30 - i * .105, -.04, H - .275 - i * .105), .014, BRASS) for i in range(6)]
        plate(GOLD, rect(S0, H - 1.0, S1, H + .045, .02), 0, F + .035, .022, pockets=[(window, .06, DEEP, BRASS)] + combs)
        with at(.23, H - .55, F - .025):
            for r, a0, a1 in [(.17, -.55, .55), (.24, -.42, .42)]:
                for t in (0, pi):
                    cap(RUNE, sector(r - .018, r + .018, pi / 2 + t + a0, pi / 2 + t + a1, 4), .004)
            plate(RUNE, disc(0, 0, .092, 4), 0, .022, .015, back=False)
            for s in (-1, 1):
                bar(RUNE, 0, s * .27, 0, s * .315, .05, .004)
        # Stone label in a gold frame.
        plate(GOLD, rect(-.80, .33, .80, 1.44, .05), F - .02, F + .04, .02, back=False,
              pockets=[(rect(-.745, .385, .745, 1.385, .03), .022, TRIM, BRASS)])
        with at(0, 0, F + .018):
            runes(RUNE, 'c0ab', -.66, 1.145, .19, weight=.15)
            runes(IOL, 'gdh', .24, 1.145, .19, weight=.15)
            for y in (1.085, .845, .625):
                bar(BRASS, -.66, y, .66, y, .012, .004)
            for y, text in [(.905, 'fe1b 0dha ceg'), (.675, 'b0ga hfe 1dca'), (.455, 'ad0h gbc')]:
                runes(RUNE, text, -.66, y, .115)
            plate(EMER, rect(.40, .455, .66, .55), 0, .012, .006, back=False)
        # Reverse: the drive hub.
        with at(ry=180):
            hub = (0, 1.28)
            plate(OBS, [(-x, y) for x, y in body[::-1]], 0, F, .06, EDGE, back=False,
                  pockets=[(disc(*hub, .46, 20), .05, ONYX, EDGE), (rect(-.60, H - 1.06, .66, H - .09), .055, ONYX)])
            plate(GOLD, rect(-S1, H - 1.0, -S0, H + .045, .02), 0, F + .034, .022,
                  pockets=[(rect(-.36, H - .90, -.10, H - .20, .03), .06, DEEP, BRASS)])
            with at(*hub):
                plate(GOLD, disc(0, 0, .40, 20), F - .06, F + .012, .02, back=False,
                      pockets=[(disc(0, 0, .27, 12), .03, V2, BRASS)])
                plate(RUNE, rect(-.05, -.05, .05, .05), F - .02, F + .012, .012, back=False)
                plate(RUNE, rect(.12, -.035, .20, .035), F - .02, F, .008, back=False)
        # Hammered cramps where the disk meets the pedestal.
        for s in (-1, 1):
            block(GOLD, s * 1.06, 0, 0, .17, .20, .60, .025)
            for z in (.302, -.302):
                with at(s * 1.06, .11, z, ry=0 if z > 0 else 180):
                    lathe_z(BRASS, .032, .018)

    part('Monolith_Crystals')
    for x, y, z, h, r, rz, rx in [(-1.02, .20, .60, .84, .115, 6, 7), (-.84, .09, .72, .46, .085, 12, 20), (-1.12, .24, .36, .42, .07, 8, 4),
                                  (1.04, .20, .60, .56, .10, -7, 12), (.86, .09, .70, .32, .075, -16, 22),
                                  (1.0, .20, -.58, .76, .11, -6, -8), (-.96, .20, -.60, .46, .09, 6, -14)]:
        with at(x, y, z, rx=rx, rz=rz):
            spire(h, r, turn=x)

    part('Monolith_GlowShards', (.98, 3.32, 0))
    # The missing corner has come loose from the world and gone cubic.
    with at(.93, .56 + H - .16, .02, rz=-45):
        plate(OBS, [(-.21, -.02), (.19, -.02), (.02, .17)], -.16, .16, .03, RUNE, bback=.03)
    for x, y, z, s, m in [(1.15, 3.14, .12, .12, DATA), (1.02, 3.53, .05, .11, DATA), (.80, 3.52, -.10, .075, IOL),
                          (1.18, 3.38, -.08, .07, DATA), (1.19, 2.95, -.02, .055, IOL)]:
        with at(x, y, z):
            cube(m, s, edge=RUNE)
    export('hacker_floppy_monolith_v4')


def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def lathe_z(m, r, h, n=6):
    """Rivet head: domed stud facing +Z."""
    plate(m, disc(0, 0, r, n), 0, h, min(h, r) * .6, back=False)


# ---------------------------------------------------------------- 2. data shrine

def shrine():
    part('Shrine_Base')
    lathe(COB, [(0, 1.10), (.15, 1.10), (.19, 1.06)], 8, pi / 8)
    lathe(TRIM, [(.19, .95), (.32, .95), (.36, .91)], 8, pi / 8)
    ped = disc(0, 0, .82, 8, pi / 8)
    # Top step is one slab of obsidian, split by a lit fault.
    fault = [(-.60, .10), (-.34, .16), (-.16, .02), (.12, .12), (.34, -.04), (.62, .02),
             (.34, -.085), (.12, .06), (-.15, -.05), (-.33, .10)]
    if area(fault) < 0:
        fault.reverse()
    slab(OBS, ped, .36, .52, .035, EDGE, pockets=[(fault, .05, RUNE, ONYX)], back=False)
    for i in range(8):          # carved gothic niches round the middle step
        with at(ry=i * 45):
            with at(0, 0, .95 * cos(pi / 8)):
                arch = [(-.13, .205), (.13, .205), (.13, .26), (0, .325), (-.13, .26)]
                plate(GOLD if i % 2 else BRASS, arch, -.02, .012, .006, back=False,
                      pockets=[(inset(arch, .022), .008, RUNE if i % 2 == 0 else ONYX)])
    for x, y, z, r in [(-.62, .17, .80, .15), (.85, .17, .55, .13), (.1, .17, -.98, .16), (-.96, .17, -.2, .13)]:
        moss(x, y, z, r, .05)
    lathe(STONE, [(.50, .40), (.58, .40), (.64, .27), (.86, .20), (.98, .30), (1.04, .34)], 8, pi / 8)
    lathe(GOLD, [(.70, .262), (.72, .275), (.75, .275), (.77, .25)], 8, pi / 8)
    lathe(GOLD, [(1.02, .35), (1.05, .39), (1.10, .39), (1.12, .36), (1.12, .30), (1.07, .0)], 8, pi / 8)
    with at(0, 1.10, 0):
        lathe(RUNE, [(-.02, .285), (.015, .285), (.02, .245), (.05, .21, DEEP), (.052, .10, DEEP), (.075, .06, RUNE)], 8, pi / 8)

    part('Shrine_Pylons')
    tips = []
    for i in range(4):
        broken = i == 1
        with at(ry=45 + 90 * i):
            with at(0, .34, .84):
                block(TRIM, 0, 0, 0, .40, .14, .40, .025, cut=.07)
                block(GOLD, 0, .14, 0, .31, .06, .31, .015, cut=.05)
                pylon_shaft(.13, .09, .20, 1.02 if broken else 1.52, cut=.16 if broken else 0)
                if broken:      # sheared off: the crown hangs above its own stump
                    with at(.035, .10, .03, rz=-9, rx=5):
                        pylon_shaft(.105, .088, 1.12, 1.50, foot=True)
                        crown(1.50)
                    with at(-.09, 1.10, .10, ry=20):
                        cube(DATA, .07, edge=RUNE)
                    with at(.12, 1.18, -.05, ry=50, rx=30):
                        cube(OBS, .06, edge=EDGE)
                else:
                    crown(1.52)
            # Conduit from the foot of the pylon into the altar stem.
            tube(BRASS, [(0, .60, .70), (0, .72, .62), (0, .77, .48), (0, .70, .36), (0, .66, .22)], .032, 5)

    part('Shrine_GlowPlatter', (0, 1.72, 0))
    with at(0, 1.72, 0, rx=13, rz=-7, s=.87):
        for i in range(8):
            a = (i - .5) * tau / 8
            out = .17 if i == 6 else 0          # one sector has been pulled from the track
            lift = .05 if i == 6 else 0
            mid = a + tau / 16
            with at(out * cos(mid), lift, -out * sin(mid)):
                sec = sector(.40, .78, a + .035, a + tau / 8 - .035, 3)
                groove = sector(.665, .70, a + .09, a + tau / 8 - .09, 3)
                fine = sector(.50, .52, a + .11, a + tau / 8 - .11, 3)
                slab(DATA if i == 6 else V2 if i % 2 else V3, sec, -.03, .03, .014, RUNE if i == 6 else V1,
                     bback=.014, pockets=[] if i == 6 else [(groove, .012, RUNE)] + ([(fine, .012, IOL)] if i % 2 else []))
        hoop(GOLD, RUNE, GOLD, .325, .375, .075, n=16)

    part('Shrine_GlowCore', (0, 2.22, 0))
    with at(0, 2.22, 0, rx=14, ry=22, rz=16):
        gem(1.02, .33)
        for s in (-1, 1):       # thin gold caps grip the poles
            with at(rx=0 if s > 0 else 180):
                lathe(GOLD, [(.36, .115), (.385, .115), (.54, .012)], 4)
    for x, y, z, s, m in [(.36, 2.76, .10, .085, DATA), (-.30, 2.86, -.12, .10, OBS), (.05, 2.955, .16, .07, DATA), (-.42, 2.56, .2, .06, IOL)]:
        with at(x, y, z):
            cube(m, s, edge=RUNE)
    export('hacker_data_shrine_v4')


def pylon_shaft(r0, r1, y0, y1, foot=False, cut=0):
    """Tapered square post with a lit seam sunk in each face. `cut` leaves a slanted break."""
    h = y1 - y0
    lean = math_deg(atan2(r0 - r1, h))
    for k in range(4):
        with at(ry=90 * k):
            with at(0, y0, r0, rx=-lean):
                tl, tr = (h + cut * q for q in [(1, 1), (1, -1), (-1, -1), (-1, 1)][k])
                shape = [(-r0, 0), (r0, 0), (r1, tr), (-r1, tl)]
                top = min(tl, tr)
                seam = trace([(0, .10), (0, top * .42), (r1 * .32, top * .42 + r1 * .4), (r1 * .32, top - .10)], .030)
                plate(OBS, shape, -.01, .012, .012, EDGE, back=False, pockets=[(seam, .012, RUNE, ONYX)])
    face(RUNE if cut else OBS, [(-r1, y1 + cut, r1), (r1, y1 + cut, r1), (r1, y1 - cut, -r1), (-r1, y1 - cut, -r1)])
    if foot:
        face(RUNE, [(-r0, y0, -r0), (r0, y0, -r0), (r0, y0, r0), (-r0, y0, r0)])


def math_deg(a):
    return a * 180 / pi


def crown(y):
    """Brass cap with a claw leaning at the altar and a crystal bead."""
    with at(0, y, 0):
        block(GOLD, 0, -.01, 0, .25, .07, .25, .015, cut=.04)
        with at(0, .06, 0):
            spire(.30, .062, 4, .55, (DATA, DEEP), 0)
        for s in (-1, 1):
            tube(GOLD, [(s * .085, .05, 0), (s * .125, .15, -.02), (s * .09, .26, -.07), (s * .035, .33, -.14)], [.026, .024, .018, .006], 4)


# ---------------------------------------------------------------- 3. glitch crystal

def glitch():
    part('Glitch_Root')
    for x, z, r, h, d, m in [(0, 0, .62, .26, .52, STONE), (-.52, .16, .33, .20, .30, COB), (.52, .08, .34, .22, .32, COB), (.12, .46, .36, .17, .26, COB),
                             (-.16, -.46, .40, .20, .27, STONE), (.42, -.36, .28, .15, .25, COB), (-.36, .48, .20, .12, .17, STONE)]:
        with at(x, 0, z):
            rock(m, r, h, d, 8)
    for x, y, z, r in [(-.55, .17, .20, .14), (.28, .15, .50, .13), (.60, .18, .06, .12), (-.2, .17, -.5, .14)]:
        moss(x, y, z, r, .045)

    part('Glitch_Spires')
    for x, z, h, r, rz, rx, n in [(-.50, .08, 1.02, .15, 25, 5, 6), (.54, .06, .84, .15, -30, 6, 6), (-.25, .36, .66, .125, 13, 26, 6), (.24, .38, .54, .11, -13, 30, 5),
                                  (-.30, -.34, .92, .14, 14, -20, 6), (.36, -.30, .72, .13, -20, -22, 6), (-.66, .25, .42, .09, 40, 16, 5),
                                  (.67, .27, .38, .085, -40, 18, 5), (.02, .54, .32, .08, 2, 42, 5)]:
        with at(x, .10, z, rx=rx, rz=rz):
            spire(h, r, n, turn=x * 3)
    # Two great spires. Each is one crystal sawn into slices that no longer agree where they are.
    big = [((-.10, .10, -.02), 5, 0, 2.05, .25, .3), ((.24, .10, .02), -13, 3, 1.52, .19, 1.1)]
    for (x, y, z), rz, rx, L, r, turn in big:
        with at(x, y, z, rx=rx, rz=rz):
            spire(L, r, 6, y1=L * .50, slant1=.30, turn=turn)
    part('Glitch_GlowSlices', (-.1, 1.5, 0))
    for k, ((x, y, z), rz, rx, L, r, turn) in enumerate(big):
        with at(x, y, z, rx=rx, rz=rz):
            for (a, b, dx, dz, lift, ry, s0, s1) in [(.52, .62, .07, .02, .05, 9, .24, 0), (.64, .72, -.06, .03, .08, -14, 0, .14)]:
                with at(dx, lift, dz, ry=ry):
                    spire(L, r, 6, y0=L * a, y1=L * b, slant0=s0, slant1=s1, turn=turn, tones=[V1, V2, IOL])
            with at(.02, .22, 0, ry=20):
                spire(L * .97, r, 6, y0=L * .68, slant0=.12, turn=turn, tones=[V1, V2, IOL])

    part('Glitch_GlowCubes', (0, 1.5, 0))
    # Everything square shares one axis: the grid shows through where the crystal stops.
    cubes = [(.50, 1.28, .16, .19, DATA), (.68, 1.52, .02, .13, DATA), (.36, 1.74, .13, .15, DATA), (.58, 1.86, -.06, .10, DEEP), (.26, 2.02, .02, .085, DATA),
             (-.50, 1.42, .14, .16, DATA), (-.70, 1.22, .04, .10, DEEP), (-.62, 1.70, -.05, .115, DATA), (-.42, 1.92, .08, .075, IOL), (.80, 1.24, .12, .075, IOL),
             (-.82, 1.50, .10, .06, DATA), (.10, 1.36, .30, .085, DATA), (.74, 1.76, .10, .055, DATA), (.44, 2.14, -.04, .05, IOL)]
    for x, y, z, s, m in cubes:
        with at(x, y, z):
            cube(m, s, edge=RUNE)
    for x, y, z, w, h, d in [(.62, 1.04, .20, .06, .26, .06), (-.60, .98 + .08, .24, .05, .20, .05), (.86, 1.46, -.05, .035, .22, .035)]:
        with at(x, y, z):
            cube(DEEP, w, h, d, edge=RUNE)
    part('Glitch_Matrix', (0, 1.4, 0))
    for x, y, z, w, ry, rx, rz in [(-.76, 1.02, .22, .24, 20, 14, 18), (.80, .92, .22, .25, -24, 10, -14), (-.36, 1.60, .27, .15, 12, -12, 40)]:
        with at(x, y, z, ry=ry, rx=rx, rz=rz):
            q = w / 2
            cells = [(rect(-q * .62 + i * q * .46, -q * .62 + j * q * .46, -q * .30 + i * q * .46, -q * .30 + j * q * .46), .012,
                      RUNE if (i * 2 + j) % 3 == 0 else IOL if (i + j) % 3 == 1 else ONYX) for i in range(3) for j in range(3)]
            plate(OBS, rect(-q, -q, q, q, q * .16), -.03, .03, .014, EDGE, pockets=cells, bback=.014)
    for x, y, z, w, ry, rz in [(.46, 1.48, .26, .17, 30, 60), (-.20, 1.98, .16, .13, -20, 130), (.12, 1.72, -.22, .20, 10, 20)]:
        with at(x, y, z, ry=ry, rz=rz):
            shard(OBS, EDGE, w, w * 1.5, .045)
    export('hacker_glitch_crystal_v4')


# ---------------------------------------------------------------- 4. terminal lectern

def lectern():
    part('Lectern_Pedestal')
    lathe(COB, [(0, .60), (.09, .60), (.12, .57)], 8, pi / 8)
    lathe(TRIM, [(.12, .46), (.20, .46), (.24, .42)], 8, pi / 8)
    lathe(OBS, [(.24, .36), (.30, .36, OBS), (.34, .30, EDGE), (.40, .17, OBS), (.80, .13, OBS), (.90, .22, OBS), (.96, .30, EDGE)], 8, pi / 8)
    lathe(GOLD, [(.385, .205), (.40, .225), (.435, .225), (.45, .19)], 8, pi / 8)
    lathe(GOLD, [(.775, .17), (.79, .195), (.82, .195), (.835, .17)], 8, pi / 8)
    for i in range(4):
        with at(ry=45 + i * 90):
            with at(0, 0, .215):
                lathe(GOLD, [(.32, .042), (.36, .026), (.82, .024), (.88, .045)], 6)
            fin = [(-.40, .24), (-.20, .24), (-.20, .52), (-.27, .40), (-.40, .32)]
            with at(ry=90):     # little flying buttress
                plate(TRIM, fin, -.035, .035, .012, bback=.012)
    for i in range(4):
        with at(ry=i * 90):
            with at(0, .60, .142, rx=-5):
                bar(RUNE, 0, -.12, 0, .10, .022, .006)
                bar(RUNE, -.03, -.01, .03, .05, .014, .007)
    for x, z, r in [(-.38, .34, .10), (.42, .2, .09), (.1, -.47, .11)]:
        moss(x, .10, z, r, .04)

    part('Lectern_Desk')
    with at(0, .985, .12, rx=20):
        body = rect(-.58, -.25, .58, .25, .07)
        slab(OBS, body, -.06, .035, .02, EDGE, bback=.025)
        with at(rx=-90):
            plate(GOLD, rect(-.62, -.285, .62, -.235, .009), -.075, .055, .012, bback=.012)
        for s in (-1, 1):
            block(GOLD, s * .59, -.07, 0, .05, .125, .44, .014)
        for row in range(3):    # keystones climb toward the glass
            y = .035 + row * .028
            z = .155 - row * .118
            block(ONYX, 0, y - .028 if row else .02, z, .99, .03 + (.0 if row else -.012), .118, .004, back=False)
            n = 8 - row % 2
            for i in range(n):
                x = (i - (n - 1) / 2) * .120
                hot = (i * 3 + row * 5) % 7
                m = RUNE if hot == 0 else EMER if hot == 3 and row else V1 if hot % 2 else V2
                top = y + (.034 if row else .030)
                keycap(m, x, y + .001, z, .095, top - y, .084)

    part('Lectern_Screen')
    R, HW, V0, V1_, PEAK = .70, .60, 0, .48, .645
    half = HW / R
    def surf(u, v, off=0):
        """u in arc metres from the centre line, v up; edges curl toward the reader."""
        t = u / R
        return ((R - off) * sin(t), v, R - (R - off) * cos(t))
    top = lambda u: V1_ + (PEAK - V1_) * (1 - abs(u) / HW) ** .8
    N = 14
    us = [-HW + 2 * HW * i / N for i in range(N + 1)]
    with at(0, 1.075, -.155, rx=-13):
        s = solid()
        lo, hi = [surf(u, V0) for u in us], [surf(u, top(u)) for u in us]
        blo, bhi = [surf(u, V0, -.07) for u in us], [surf(u, top(u), -.07) for u in us]
        for i in range(N):
            face(SCRY, [lo[i], lo[i + 1], hi[i + 1], hi[i]], s)
        join(OBS, blo + bhi[::-1], lo + hi[::-1])
        s = solid()
        for i in range(N):
            face(OBS, [blo[i + 1], blo[i], bhi[i], bhi[i + 1]], s)
        rim = lo + hi[::-1]
        tube(GOLD, [Vector(p) + Vector((0, 0, -.03)) for p in rim], .038, 6, closed=True)
        inner = [surf(u * .925, .045, .006) for u in us] + [surf(u * .925, top(u) - .055, .006) for u in us[::-1]]
        for a, b in zip(inner, inner[1:] + inner[:1]):      # thin lit border inside the frame
            a, b = Vector(a), Vector(b)
            c = Vector((0, .27, R * .12))
            face(EMER, [a, b, b.lerp(c, .022), a.lerp(c, .022)])
        # Left: a sector scope. Right: lines of script and a waiting cursor.
        cx, cy = -.285, .30
        for r, gap in [(.155, 0), (.105, 1), (.055, 0)]:
            for i in range(16):
                if gap and i in (3, 4, 5):
                    continue
                a, b = i * tau / 16, (i + 1) * tau / 16
                p = [surf(cx + q * cos(t), cy + q * sin(t), .009) for q, t in [(r, a), (r, b), (r - .013, b), (r - .013, a)]]
                face(RUNE, p)
        for t in (.5, 2.1, 3.7, 5.2):
            bar(EMER, cx + .062 * cos(t), cy + .062 * sin(t), cx + .15 * cos(t), cy + .15 * sin(t), .010, .009, surf)
        face(RUNE, [surf(cx + .024 * cos(t), cy + .024 * sin(t), .009) for t in (0, pi / 2, pi, 3 * pi / 2)])
        for y, text, m in [(.445, 'c0ab', RUNE), (.355, 'fe1b0dh', EMER), (.275, 'gd0ace', EMER), (.195, 'h1fbe0c', EMER), (.115, 'a0', EMER)]:
            x = runes(m, text, -.045, y, .056 if m == EMER else .066, .009, surf, .15)
        face(RUNE, [surf(x + .01, .11, .009), surf(x + .05, .11, .009), surf(x + .05, .175, .009), surf(x + .01, .175, .009)])
        # Spine and finials.
        with at(0, PEAK + .015, -.03):
            lathe(GOLD, [(0, .05), (.03, .06), (.05, .03)], 6)
            with at(0, .035, 0):
                spire(.095, .032, 4, .5, (DATA, DEEP), 0)
        for sgn in (-1, 1):
            x, _, z = surf(sgn * HW, 0, 0)
            with at(x, -.05, z - .03):
                lathe(GOLD, [(0, .03), (.04, .05), (V1_ + .05, .042), (V1_ + .08, .06), (V1_ + .11, .035)], 6)
                with at(0, V1_ + .10, 0):
                    spire(.13, .036, 5, .5, (V1, V2, IOL), 0)
        with at(0, .02, -.075, ry=180):
            plate(GOLD, rect(-.10, -.10, .10, .42, .04), -.03, .03, .015, pockets=[(rect(-.05, -.03, .05, .35, .02), .02, IOL, BRASS)])

    part('Lectern_Conduits')
    coil = [(.275 * sin(t), .40 + .40 * t / (4 * tau), .275 * cos(t)) for t in [i * tau / 14 for i in range(4 * 14 + 1)]]
    tube(BRASS, [(-.34, .22, .30), (-.24, .29, .315), (-.12, .355, .295)] + coil + [(.13, .82, .26), (.22, .87, .20), (.25, .95, .10)], .019, 5)
    for s in (-1, 1):
        run = [(s * .40, .20, -.18), (s * .47, .34, -.24), (s * .42, .58, -.33), (s * .30, .80, -.34), (s * .27, 1.0, -.31), (s * .22, 1.16, -.27)]
        tube(GOLD if s > 0 else IRON, spline(run, 4), .026, 6)
        for i in (0, 2, 3):
            p = run[i]
            with at(p[0], p[1] - .015, p[2]):
                lathe(GOLD if s < 0 else BRASS, [(0, .038), (.03, .038)], 6)
    export('hacker_terminal_lectern_v4')


def keycap(m, x, y, z, w, h, d):
    a, b = w / 2, d / 2
    lo = [(x - a, y, z + b), (x + a, y, z + b), (x + a, y, z - b), (x - a, y, z - b)]
    k = .72
    hi = [(x + (p[0] - x) * k, y + h, z + (p[2] - z) * k) for p in lo]
    join(m, lo, hi)
    face(m, hi)


def spline(pts, n):
    p = [Vector(v) for v in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(n):
            t = i / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


# ---------------------------------------------------------------- 5. ward pylon

def pylon():
    part('Pylon_Shaft')
    block(COB, 0, 0, 0, 1.04, .16, 1.04, .03, cut=.16)
    block(TRIM, 0, .16, 0, .84, .14, .84, .03, cut=.12)
    block(OBS, 0, .30, 0, .64, .16, .64, .03, EDGE, cut=.09)
    block(GOLD, 0, .46, 0, .54, .06, .54, .015, cut=.07)
    for i in range(4):
        with at(ry=45 + 90 * i):        # gothic buttresses on the diagonals
            with at(ry=90):
                plate(TRIM, [(-.47, .29), (-.24, .29), (-.24, .98), (-.31, .74), (-.42, .56)], -.05, .05, .016, bback=.016)
            with at(0, .555, .405):
                spire(.17, .040, 4, .6, (GOLD, BRASS), 0)
    Y0, Y1, R0, R1 = .52, 2.56, .215, .125
    H = Y1 - Y0
    lean = math_deg(atan2(R0 - R1, H))
    for k in range(4):
        with at(ry=90 * k):
            with at(0, Y0, R0, rx=-lean):
                shape = [(-R0, 0), (R0, 0), (R1, H), (-R1, H)]
                f = 1 if k % 2 else -1
                pock = []
                def add(*paths, w=.034, m=RUNE):
                    for p in paths:
                        q = trace([(f * x, y) for x, y in p], w)
                        pock.append((q if area(q) > 0 else q[::-1], .012, m, ONYX))
                add([(0, .20), (0, .52), (.06, .60), (.06, .86)], [(-.09, .10), (-.09, .46), (-.055, .52), (-.055, .80)],
                    [(0, 1.06), (0, 1.26), (-.045, 1.33), (-.045, 1.84)], [(.045, 1.20), (.045, 1.58), (.012, 1.63), (.012, 1.90)])
                pock.append((disc(0, .125, .042, 4), .012, RUNE, ONYX))
                pock.append((disc(f * .10, .30, .032, 4), .012, IOL, ONYX))
                pock.append((disc(f * .045, 1.12, .030, 4), .012, IOL, ONYX))
                plate(OBS, shape, -.04, .008, .018, EDGE, back=False, pockets=pock)
    def shaft_r(y):
        return R0 + (R1 - R0) * (y - Y0) / H
    for y, h in [(1.42, .09), (2.50, .08)]:
        r = shaft_r(y)
        block(GOLD, 0, y, 0, 2 * r + .075, h, 2 * r + .075, .018, cut=.03)
        for i in range(4):
            with at(ry=90 * i):
                with at(0, y + h / 2, r + .037):
                    plate(IOL, disc(0, 0, .034, 4), 0, .014, .012, back=False)
    block(OBS, 0, 2.58, 0, .30, .07, .30, .02, EDGE, cut=.05)
    for x, z, r in [(-.36, .40, .12), (.42, .15, .10), (.2, -.43, .12)]:
        moss(x, .14, z, r, .045)
    for i in range(4):      # claw cradling the ward crystal
        with at(ry=45 + 90 * i):
            tube(GOLD, [(0, 2.60, .13), (0, 2.72, .20), (0, 2.86, .19), (0, 2.96, .12)], [.032, .030, .022, .006], 5)

    part('Pylon_GlowCrystal', (0, 3.02, 0))
    with at(0, 3.03, 0):
        lo, a, b, hi = [(0, -.32, 0)] * 6, ring(-.08, .115, 6), ring(.10, .115, 6), [(0, .37, 0)] * 6
        tone = [DATA, DEEP, RUNE, DEEP, DATA, RUNE]
        for j in range(6):
            face(tone[j], [a[j], a[j - 1], lo[0]])
            face(tone[(j + 1) % 6], [a[j - 1], a[j], b[j], b[j - 1]])
            face(tone[(j + 3) % 6], [b[j - 1], b[j], hi[0]])

    for name, y, r, rx, rz, gap in [('Pylon_GlowHaloLow', 2.90, .50, 12, 17, 0), ('Pylon_GlowHaloHigh', 3.12, .355, -15, -20, 1)]:
        part(name, (0, y, 0))
        with at(0, y, 0, rx=rx, rz=rz):
            for q in range(2):          # two poles, facing each other across a gap
                a0 = q * pi + .12 + gap * pi / 2
                hoop(GOLD, RUNE, GOLD, r - .045, r, .07, a0, a0 + pi - .24, 16)
                for e in (a0, a0 + pi - .24):
                    with at(ry=math_deg(e)):
                        with at(0, 0, r - .022):
                            cube(OBS, .05, .10, .085, b=.012, edge=EDGE)
                with at(ry=math_deg(q * pi + gap * pi / 2)):
                    with at(0, 0, r - .022):
                        cube(DATA, .045, edge=RUNE)
    export('hacker_ward_pylon_v4')


# ---------------------------------------------------------------- 6. relic crate

def crate():
    W, D = .56, .40          # half sizes of the casing
    part('Crate_Body')
    for sx in (-1, 1):
        for sz in (-1, 1):
            block(BRASS, sx * (W - .07), 0, sz * (D - .07), .17, .09, .17, .02, cut=.035)
    block(OBS, 0, .07, 0, 2 * W, .52, 2 * D, .02, EDGE, cut=.035)
    block(RUNE, 0, .585, 0, 2 * W - .05, .065, 2 * D - .05, .004, cut=.03, back=False)   # the seal
    for sx in (-1, 1):       # hammered corner irons, bottom and top of the casing
        for sz in (-1, 1):
            for y, h in [(.065, .15), (.45, .145)]:
                block(GOLD, sx * (W - .055), y, sz * (D - .055), .15, h, .15, .016, cut=.03)
                for ry, dx, dz in [(0 if sz > 0 else 180, -.012 * sx, .075 * sz), (90 * sx, .075 * sx, -.012 * sz)]:
                    with at(sx * (W - .055) + dx, y + h / 2, sz * (D - .055) + dz, ry=ry):
                        lathe_z(BRASS, .022, .014)
    for sz in (1, -1):       # sunken front and back panels
        with at(0, 0, 0, ry=0 if sz > 0 else 180):
            for sx in (-1, 1):
                x0, x1 = sorted((sx * .20, sx * .425))
                with at(0, 0, D - .004):
                    plate(BRASS, rect(x0, .20, x1, .49, .025), 0, .018, .008, back=False, pockets=[(rect(x0 + .022, .222, x1 - .022, .468, .015), .012, ONYX)])
                    with at(0, 0, .006):
                        tx = 'a0' if sx < 0 else '1c'
                        runes(RUNE, tx, (x0 + x1) / 2 - rune_width(tx, .10) / 2, .335, .10, .005, weight=.15)
                        tx = 'gdb' if sx < 0 else 'feh'
                        runes(IOL, tx, (x0 + x1) / 2 - rune_width(tx, .062) / 2, .245, .062, .005, weight=.16)

    part('Crate_Lid', (0, .64, -D))
    # Coffered lid: a six-sided vault, extruded left to right.
    prof = [(-D - .015, .64), (D + .015, .64), (D + .015, .74), (D - .10, .90), (-D + .10, .90), (-D - .015, .74)]
    lid = _lid
    lid(OBS, prof, 0, W + .01, .02, EDGE)
    for x in (-W + .045, W - .045, -.27, .27):
        w = .06 if abs(x) > .3 else .036
        lid(GOLD, inset(prof, -.02), x, w, .012, None, inset(prof, .045) if w > .05 else None)
        for y, z, rx in [(.69, D + .035, 0), (.823, D - .024, -48)]:
            for s in (-1, 1):
                with at(x, y, s * z, ry=0 if s > 0 else 180, rx=rx if s > 0 else rx):
                    lathe_z(BRASS, .019, .014)
    slab_y = .899
    with at(0, 0, 0):
        glyph = [(rect(-.15, -.15, .15, .15, .03), .016, ONYX, BRASS)]
        slab(GOLD, rect(-.19, -.19, .19, .19, .05), slab_y - .01, slab_y + .035, .014, back=False, pockets=glyph)
        with at(0, slab_y + .02, 0, ry=45):
            with at(0, .035, 0):
                lathe(RUNE, [(-.03, .075, RUNE), (.0, .085, DATA), (.05, .0001, DATA)], 4)
        with at(rx=-90):
            for r, t in [(.118, 0), (.118, pi)]:
                cap(IOL, sector(r - .009, r + .009, t + .5, t + pi - .5, 5), slab_y + .025)
    with at(0, 0, 0):       # hinge barrels
        for s in (-1, 1):
            tube(IRON, [(s * .27 - .08, .62, -D - .022), (s * .27 + .08, .62, -D - .022)], .028, 6)

    part('Crate_Clasp', (0, .5, D))
    # The lock is a floppy in miniature: notch, sliding shutter, label.
    with at(0, .335, D):
        w, h = .15, .33
        disk = [(-w, 0), (w, 0), (w, h - .055), (w - .055, h), (-w, h)]
        plate(V3, disk, -.02, .058, .014, V1, back=False, pockets=[(rect(-.105, .028, .105, .135), .010, TRIM, GOLD)])
        with at(0, 0, .058):
            plate(GOLD, rect(-.090, .172, .080, h + .010), -.03, .020, .008, back=False, pockets=[(rect(.012, .20, .052, h - .02), .014, RUNE, BRASS)])
            for i in range(3):
                bar(BRASS, -.07, .20 + i * .035, -.015, .20 + i * .035, .010, .0215)
        with at(0, 0, .050):
            for y in (.105, .080, .055):
                bar(RUNE if y > .1 else ONYX, -.085, y, .085 if y > .06 else .03, y, .009, .003)

    part('Crate_Rings')
    for s in (-1, 1):
        with at(s * (W + .0), .37, 0, ry=90 * s):
            plate(IRON, rect(-.10, -.055, .10, .075, .025), -.01, .022, .010, back=False)
            for k in (-1, 1):
                with at(k * .070, .045, .022):
                    lathe_z(GOLD, .018, .012)
            tube(IRON, [(-.045, .03, .018), (-.04, .03, .055), (.04, .03, .055), (.045, .03, .018)], .016, 5)
            with at(0, .03, .046, rx=-9):
                tube(IRON, [(.105 * sin(t), -.095 + .105 * cos(t), 0) for t in [i * tau / 18 for i in range(18)]], .019, 6, closed=True)
    export('hacker_relic_crate_v4')


def _lid(m, prof, x, w, bev, edge=None, panel=None):
    """Extrude a (z, y) section along X, both ends chamfered; the outer end may hold a sunken panel."""
    s = -1 if x < 0 else 1
    turn = lambda q: q if area(q) > 0 else q[::-1]
    with at(x, 0, 0, ry=90 * s):
        p = turn([(-s * z, y) for z, y in prof])
        hole = [(turn([(-s * z, y) for z, y in panel]), .03, OBS, BRASS)] if panel else []
        plate(m, p, -w, w, bev, edge, hole, bback=bev)



ALL = {'hacker_floppy_monolith_v4': monolith, 'hacker_data_shrine_v4': shrine, 'hacker_glitch_crystal_v4': glitch,
       'hacker_terminal_lectern_v4': lectern, 'hacker_ward_pylon_v4': pylon, 'hacker_relic_crate_v4': crate}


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
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    assert any(d.use for d in prefs.devices), 'no OptiX device'
    sc.cycles.device = 'GPU'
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
    for stem, x, z, yaw in [('hacker_ward_pylon_v4', -4.95, -.2, 18), ('hacker_data_shrine_v4', -3.18, -.35, 10), ('hacker_floppy_monolith_v4', -.68, -.5, 9),
                            ('hacker_glitch_crystal_v4', 1.68, 0, -4), ('hacker_terminal_lectern_v4', 3.32, .55, -16), ('hacker_relic_crate_v4', 4.72, .95, -24)]:
        place(stem, x, z, yaw)
    lamp((-6.5, 7.5, 9), (-.5, 1.3, 0), 1500, WARM, 3.2)
    lamp((8, 4.5, 9), (2, 1.2, 0), 420, (.72, .66, 1), 5)
    lamp((6.5, 8.5, -6.5), (1, 1.4, 0), 1300, ICE, 3)
    lamp((-7, 8, -6.5), (-2, 1.6, 0), 1000, MAUVE, 3)
    lamp((0, 7, -11), (0, 3.5, -17), 700, (.36, .26, 1), 5)
    camera(sc, (-.05, 2.45, 15.2), (-.05, 1.62, 0), 48.5)
    shoot(sc, SHEET)


def closeups(folder):
    for stem, (d, y, eye) in {'hacker_floppy_monolith_v4': (6.4, 1.8, .4), 'hacker_data_shrine_v4': (5.6, 1.45, 1.4), 'hacker_glitch_crystal_v4': (4.4, 1.1, .7),
                              'hacker_terminal_lectern_v4': (3.4, .95, .9), 'hacker_ward_pylon_v4': (6.0, 1.7, .7), 'hacker_relic_crate_v4': (2.6, .48, 1.0)}.items():
        if ONLY and stem not in ONLY:
            continue
        sc = studio(1200, 800, 12)
        off = d * .27
        place(stem, -off, 0, 22)
        place(stem, off, 0, 180 + 28)
        lamp((-4, 5, 5), (0, y, 0), 420, WARM, 2)
        lamp((5, 3, 5), (0, y, 0), 140, (.72, .66, 1), 3)
        lamp((3.5, 4.5, -3.5), (0, y, 0), 380, ICE, 1.6)
        camera(sc, (0, y + eye, d), (0, y, 0), 34)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    close = [w[6:] for w in words if w.startswith('close=')]
    ONLY = ['hacker_%s_v4' % w for w in words if 'hacker_%s_v4' % w in ALL]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for name, make in ALL.items():
                rng.seed(name)
                DENSE = {'hacker_relic_crate_v4': 1.7, 'hacker_terminal_lectern_v4': 1.4}.get(name, 1)
                if not ONLY or name in ONLY:
                    make()
        for folder in close:
            closeups(folder)
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
