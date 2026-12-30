"""Phase 7 asset pack, worker 1: Sanctuary & village craft props (6 GLBs + proof sheet).

    blender --background --factory-startup --python build_sanctuary_pack.py            # build + sheet
    blender --background --factory-startup --python build_sanctuary_pack.py -- build    # GLBs only
    blender --background --factory-startup --python build_sanctuary_pack.py -- sheet    # sheet only
    blender --background --factory-startup --python build_sanctuary_pack.py -- close DIR [well,...]

Everything is modelled in Godot metres: Y up, front of the prop toward +Z. The wagon runs
along X with its handle toward +X. Only the final mesh conversion (bc) changes axes.
Materials share names and values with blender_v3/build_v3.py wherever v3 has them.
"""
import bpy, sys, random, itertools
import numpy as np
from contextlib import contextmanager
from pathlib import Path
from math import sin, cos, pi, tau, atan2, hypot, radians
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/sanctuary'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_01_sanctuary.png'
BUDGET = (600, 4500)

# ---------------------------------------------------------------- materials
# name, texture, colour, metallic, roughness, emission
PALETTE = dict(
    # shared with v3
    BRICK=('Ashlar', 'castle_brick', 'ffffff', 0, .78, 0),
    TRIM=('Cornice', 'trim_stone', 'ffffff', 0, .65, 0),
    SLATE=('Fishscale', 'slate_roof', 'ffffff', .08, .51, 0),
    IRON=('Wrought', None, '281839', .7, .39, 0),
    GOLD=('Orichalcum', None, 'ffb335', .68, .33, .22),
    HONEY=('Honey', None, 'ffb434', 0, .32, 5.2),
    RUNE=('Runelight', None, '43e6ff', .12, .25, 2.5),
    WINE=('Wine', None, 'ac1637', 0, .6, 0),
    WOOD=('Walnut', 'plank_wood', 'ffffff', 0, .67, 0),
    BLUE=('Ultramarine', None, '243996', .06, .5, 0),
    # new for the pack
    COBBLE=('Cobble', 'mossy_cobble', 'ffffff', 0, .82, 0),
    AMBER=('LanternAmber', None, 'ff9422', 0, .3, 2.1),
    OAK=('HoneyOak', None, '9c5f3c', 0, .62, 0),
    MORTAR=('Mortar', None, '1d1433', 0, .95, 0),
    STONE=('PaleStone', None, '8d7fc0', 0, .7, 0),
    PARCH=('Parchment', None, 'f0d9a6', 0, .9, 0),
    PARCH2=('ParchmentAged', None, 'd6ae74', 0, .9, 0),
    INK=('Ink', None, '35203f', 0, .85, 0),
    CANVAS=('Canvas', None, 'e2cda2', 0, .92, 0),
    ROPE=('Rope', None, 'c0935a', 0, .92, 0),
    CLOTH=('NightCloth', None, '3a37a8', 0, .85, 0),
    LINING=('CloakLining', None, '7a4bc4', 0, .8, 0),
    LEATHER=('Leather', None, '7a3d27', 0, .6, 0),
    CORK=('Cork', None, 'b98552', 0, .9, 0),
    SAGE=('Sage', None, '5f9150', 0, .8, 0),
    MOSS=('Moss', None, '8fae58', 0, .9, 0),
    HEATHER=('Heather', None, 'a56fd0', 0, .8, 0),
    P_AMBER=('PhialAmber', None, 'ff8a1e', 0, .14, .9),
    P_EMERALD=('PhialEmerald', None, '1fd181', 0, .14, .75),
    P_VIOLET=('PhialViolet', None, 'a045ff', 0, .14, .9),
    GLASS=('PhialGlass', None, 'c3d0f4', .05, .12, .08),
    WATER=('MoonWater', None, '14789f', .1, .12, .55),
)
globals().update({k: k for k in PALETTE})
made = {}


def relief(tex, albedo):
    """Same height-from-luminance normal map as v3, packed into the GLB."""
    img = bpy.data.images.get(tex + '_relief')
    if img:
        return img
    px = np.array(albedo.pixels[:], dtype='f').reshape(512, 512, 4)
    h = px[:, :, :3].mean(2) ** .55
    v = np.stack([*(1.8 * (np.roll(h, 1, k) - np.roll(h, -1, k)) for k in (1, 0)), np.ones_like(h)], axis=2)
    px[:, :, :3] = .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
    img = bpy.data.images.new(tex + '_relief', width=512, height=512, alpha=False)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def material(key):
    if key in made:
        return made[key]
    name, tex, color, metal, rough, emit = PALETTE[key]
    m = made[key] = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    rgb = [(v / 255) ** 2.2 for v in bytes.fromhex(color)] + [1]
    for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                 ('Emission Color', rgb), ('Emission Strength', emit)]:
        p.inputs[k].default_value = v
    if tex:
        albedo = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
        a = nt.nodes.new('ShaderNodeTexImage')
        a.image = albedo
        nt.links.new(a.outputs[0], p.inputs['Base Color'])
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = relief(tex, albedo)
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(t.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], p.inputs['Normal'])
    return m


# ---------------------------------------------------------------- mesh core
rng = random.Random(1447)
groups = {}
batch = None
M = [Matrix.Identity(4)]
serial = itertools.count()


def group(name):
    global batch
    batch = groups.setdefault(name, [])


@contextmanager
def glowing():
    """Faces that shine go to <Asset>_Glow, which the game's loader keeps shadowless."""
    global batch
    old, name = batch, next(k for k, v in groups.items() if v is batch)
    group(name.split('_')[0] + '_Glow')
    yield
    batch = old


@contextmanager
def at(x=0, y=0, z=0, ry=0, rx=0, rz=0, s=1):
    M.append(M[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(ry, 4, 'Y')
             @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(s, 4))
    yield
    M.pop()


def newell(q):
    n = Vector()
    for a, b in zip(q, q[1:] + q[:1]):
        n += a.cross(b)
    return n


# Clean painted pieces inside each 512 px texture (x0, y0, x1, y1 from the top left).
RECTS = dict(
    TRIM=[(12, 4, 172, 122), (184, 4, 342, 122), (354, 4, 508, 122), (76, 132, 264, 250), (272, 132, 422, 250),
          (114, 260, 262, 378), (274, 260, 488, 378), (96, 388, 280, 506), (288, 388, 442, 506)],
    BRICK=[(4, 5, 130, 57), (146, 6, 254, 58), (272, 6, 404, 57), (66, 70, 172, 117), (308, 70, 426, 121),
           (132, 134, 236, 187), (254, 134, 400, 187), (290, 198, 418, 247), (132, 262, 232, 311),
           (80, 328, 188, 375), (204, 326, 338, 375), (22, 390, 158, 439)],
    SLATE=[(4 + 64 * k + 32 * (r % 2), 24 + 64 * r, 60 + 64 * k + 32 * (r % 2), 82 + 64 * r)
           for r in range(6) for k in range(7)],
)
STRIPS = [127, 297, 127, 297, 297, 40, 467]  # plank centres, mostly the light boards


def rect_uv(r, u, v):
    return ((r[0] + (r[2] - r[0]) * u) / 512, 1 - (r[3] - (r[3] - r[1]) * v) / 512)


def auto_uv(m, polys):
    """Wood runs its grain down the longest side; dressed stone wears one painted block."""
    pts = [p for q in polys for p in q]
    lo = Vector(min(p[i] for p in pts) for i in range(3))
    hi = Vector(max(p[i] for p in pts) for i in range(3))
    ext, mid = hi - lo, (hi + lo) / 2
    out = []
    if m == 'WOOD':
        g = max(range(3), key=lambda i: ext[i])
        side = [i for i in range(3) if i != g]
        k = min(1.15, .062 / max(ext[i] / 2 for i in side))
        c, v0 = rng.choice(STRIPS) / 512, rng.random()
        for q in polys:
            n = newell(q)
            if abs(n[g]) > .8 * n.length:
                out.append([(c + (p[side[0]] - mid[side[0]]) * k, v0 + (p[side[1]] - mid[side[1]]) * k) for p in q])
            else:
                a = min(side, key=lambda i: abs(n[i]))
                out.append([(c + (p[a] - mid[a]) * k, v0 + p[g]) for p in q])
        return out
    r = rng.choice(RECTS[m]) if m in ('TRIM', 'BRICK') else None
    for q in polys:
        n = newell(q)
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [(2, 1), (0, 2), (0, 1)][ax]
        if r:
            out.append([rect_uv(r, (p[a] - lo[a]) / max(ext[a], 1e-6), (p[b] - lo[b]) / max(ext[b], 1e-6)) for p in q])
        else:
            out.append([(p[a] / 1.5, p[b] / 1.5) for p in q])
    return out


def piece(m, polys, uvs=None, closed=True, smooth=40):
    """One watertight part (or open sheet). Closed parts are turned right side out."""
    polys = [[Vector(p) for p in q] for q in polys]
    if uvs is None:
        uvs = auto_uv(m, polys)
    W = M[-1]
    key, keep, vol = next(serial), [], 0
    for q, uv in zip(polys, uvs):
        pts, tc = [], []
        for p, t in zip(q, uv):
            if not pts or (p - pts[-1]).length > 1e-6:
                pts.append(p)
                tc.append(t)
        if len(pts) > 1 and (pts[0] - pts[-1]).length <= 1e-6:
            pts.pop(), tc.pop()
        if len(pts) < 3 or newell(pts).length < 1e-9:
            continue
        pts = [W @ p for p in pts]
        keep.append((pts, tc))
    # Signed volume about the part's own centre, so that open-ended bars count too.
    every = [p for pts, _ in keep for p in pts]
    mid = sum(every, Vector()) / max(1, len(every))
    for pts, _ in keep:
        for i in range(1, len(pts) - 1):
            vol += (pts[0] - mid).dot((pts[i] - mid).cross(pts[i + 1] - mid))
    for pts, tc in keep:
        if closed and vol < 0:
            pts, tc = pts[::-1], tc[::-1]
        batch.append((key, m, pts, tc, smooth))


def bc(p):
    return (p[0], -p[2], p[1])


def finish():
    objs = []
    for name, faces in groups.items():
        if not faces:
            continue
        index, verts, polys, uv, ids, slots, limit = {}, [], [], [], [], [], []
        for key, m, pts, tc, smooth in faces:
            ring = []
            for p in pts:
                k = (key, round(p.x, 5), round(p.y, 5), round(p.z, 5))
                if k not in index:
                    index[k] = len(verts)
                    verts.append(bc(p))
                    limit.append(smooth)
                ring.append(index[k])
            if len(set(ring)) != len(ring):
                continue
            if m not in slots:
                slots.append(m)
            polys.append(ring)
            uv += tc
            ids.append(slots.index(m))
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        for k in slots:
            me.materials.append(material(k))
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', [True] * len(polys))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [v for t in uv for v in t])
        me.update()
        # Hard edges by angle, with each part's own limit.
        across = {}
        for p in me.polygons:
            for e in p.edge_keys:
                across.setdefault(e, []).append(p.normal.copy())
        hard = me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE') if 'sharp_edge' not in me.attributes else me.attributes['sharp_edge']
        flags = []
        for e in me.edges:
            ns = across[e.key]
            flags.append(len(ns) != 2 or ns[0].angle(ns[1], 0) > radians(limit[e.vertices[0]]))
        hard.data.foreach_set('value', flags)
        o = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    groups.clear()
    return objs


def export(stem):
    objs = finish()
    for o in objs:
        o.data.calc_loop_triangles()
    count = sum(len(o.data.loop_triangles) for o in objs)
    pts = [v.co for o in objs for v in o.data.vertices]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    print(f'BUILT {stem}: {count} tris  x {lo[0]:.2f}..{hi[0]:.2f}  y {lo[2]:.3f}..{hi[2]:.2f}  z {-hi[1]:.2f}..{-lo[1]:.2f}')
    assert BUDGET[0] <= count <= BUDGET[1], (stem, count)
    assert abs(lo[2]) < .005, (stem, 'not grounded', lo[2])
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / (stem + '.glb')), export_format='GLB', use_selection=True,
                              export_lights=False, export_cameras=False, export_animations=False,
                              export_yup=True, export_materials='EXPORT')
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- primitives
def loft(rings, caps=(1, 1), wrap=True):
    """Quads between equal-length rings, plus end caps."""
    n = len(rings[0])
    out = [[a[j - 1], a[j], b[j], b[j - 1]] for a, b in zip(rings, rings[1:]) for j in range(0 if wrap else 1, n)]
    if caps[0]:
        out.append(rings[0][::-1])
    if caps[1]:
        out.append(rings[-1])
    return out


def bx(m, x, y, z, w, h, d, bev=0.0, uv=None, ends=1):
    """Box about its centre. A bevel chamfers the four long edges; ends=0 leaves buried ends open."""
    size = (w, h, d)
    g = max(range(3), key=lambda i: size[i])
    a, b = [i for i in range(3) if i != g]
    A, B = size[a] / 2, size[b] / 2
    k = min(bev, .45 * min(size[a], size[b]))
    sec = [(-A, -B), (A, -B), (A, B), (-A, B)] if not k else [
        (-A + k, -B), (A - k, -B), (A, -B + k), (A, B - k), (A - k, B), (-A + k, B), (-A, B - k), (-A, -B + k)]
    rings = []
    for e in (-1, 1):
        ring = []
        for u, v in sec:
            p = [x, y, z]
            p[a] += u
            p[b] += v
            p[g] += e * size[g] / 2
            ring.append(p)
        rings.append(ring)
    polys = loft(rings, (ends, ends))
    piece(m, polys, uv and [[uv(p) for p in q] for q in polys])


def strut(m, p, q, w, d=None, bev=.01, roll=0):
    """Beam from p to q; w is its width across, d its depth."""
    p, q = Vector(p), Vector(q)
    v = q - p
    rot = v.to_track_quat('Y', 'Z').to_matrix().to_4x4()
    M.append(M[-1] @ Matrix.Translation((p + q) / 2) @ rot @ Matrix.Rotation(roll, 4, 'Y'))
    bx(m, 0, 0, 0, w, v.length, d or w, bev)
    M.pop()


def inset(poly, d):
    out = []
    for i, p in enumerate(poly):
        a, b = Vector(poly[i - 1]), Vector(poly[(i + 1) % len(poly)])
        p = Vector(p)
        e, f = (p - a).normalized(), (b - p).normalized()
        n1, n2 = Vector((-e.y, e.x)), Vector((-f.y, f.x))
        out.append(tuple(p + (n1 + n2) * d / max(.35, 1 + n1.dot(n2))))
    return out


def ext(m, poly, z0, z1, bev=0.0, back=0.0, uv=None, smooth=40):
    """Extrude an XY outline from z0 to z1, chamfering the front (and back) rim."""
    if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(poly, poly[1:] + poly[:1])) < 0:
        poly = poly[::-1]
    rings = [(inset(poly, back), z0), (poly, z0 + back)] if back else [(poly, z0)]
    rings += [(poly, z1 - bev), (inset(poly, bev), z1)] if bev else [(poly, z1)]
    polys = loft([[(x, y, z) for x, y in r] for r, z in rings])
    piece(m, polys, uv and [[uv(p) for p in q] for q in polys], smooth=smooth)


def lathe(m, prof, n=8, turn=0.0, caps=(1, 1), smooth=None):
    """Spin a (y, radius) profile about local Y."""
    rings = [[(r * sin(a * tau / n + turn), y, r * cos(a * tau / n + turn)) for a in range(n)] for y, r in prof]
    polys, uvs = [], []
    along = [0]
    for (y, r), (y2, r2) in zip(prof, prof[1:]):
        along.append(along[-1] + hypot(y2 - y, r2 - r))
    c, v0 = rng.choice(STRIPS[:5]) / 512, rng.random()
    turns = max(1, round(tau * max(r for _, r in prof) / 1.5 * 2)) if m != 'WOOD' else 0

    def tc(j, i):
        if m == 'WOOD':
            return (c + .058 * (abs((j / n * 4) % 2 - 1) * 2 - 1), v0 + along[i])
        return (j / n * turns, along[i] / 1.5 * 2)
    for i in range(len(prof) - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(n):
            k = (j + 1) % n
            polys.append([a[j], a[k], b[k], b[j]])
            uvs.append([tc(j, i), tc(j + 1, i), tc(j + 1, i + 1), tc(j, i + 1)])
    for flag, ring, flip in ((caps[0], rings[0], True), (caps[1], rings[-1], False)):
        if flag:
            q = ring[::-1] if flip else ring
            s = .06 / max(.06, max(hypot(p[0], p[2]) for p in q)) if m == 'WOOD' else 1 / 1.5
            polys.append(q)
            uvs.append([(c + p[0] * s, v0 + p[2] * s) for p in q])
    if smooth is None:
        smooth = 58 if n >= 7 else 40
    piece(m, polys, uvs, closed=all(caps), smooth=smooth)


def tube(m, pts, r, n=5, loop=False, smooth=80, ends=1):
    """Round bar along a path. r may be one radius or one per point."""
    pts = [Vector(p) for p in pts]
    k = len(pts)
    rad = r if isinstance(r, (list, tuple)) else [r] * k
    tan = []
    for i in range(k):
        a = pts[i - 1] if i or loop else pts[0]
        b = pts[(i + 1) % k] if i < k - 1 or loop else pts[-1]
        tan.append((b - a).normalized())
    u = tan[0].orthogonal().normalized()
    rings = []
    for p, t, q in zip(pts, tan, rad):
        u = (u - t * u.dot(t)).normalized()
        w = t.cross(u)
        rings.append([p + (u * cos(j * tau / n + pi / n) + w * sin(j * tau / n + pi / n)) * q for j in range(n)])
    if loop:
        # Close with the twist that lines the last ring up with the first.
        best = min(range(n), key=lambda s: (rings[-1][s] - rings[0][0]).length)
        polys = loft(rings, (0, 0)) + [[rings[-1][(j - 1 + best) % n], rings[-1][(j + best) % n], rings[0][j], rings[0][j - 1]] for j in range(n)]
    else:
        polys = loft(rings, (ends, ends))
    piece(m, polys, smooth=smooth)


def curve(pts, step=3):
    """Catmull-Rom through the points."""
    P = [Vector(p) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for i in range(step):
            t = i / step
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


def hoop(m, R, r, N=10, n=4):
    """Torus lying in the local XZ plane."""
    tube(m, [(R * sin(i * tau / N), 0, R * cos(i * tau / N)) for i in range(N)], r, n, loop=True)


def ball(m, x, y, z, r, n=6):
    with at(x, y, z):
        lathe(m, [(-r, 0), (-.6 * r, .8 * r), (.25 * r, .97 * r), (.8 * r, .6 * r), (r, 0)], n, caps=(0, 0), smooth=70)


def stud(x, y, z, r=.014, m='GOLD'):
    """Nail head facing +Z."""
    with at(x, y, z, rx=pi / 2):
        lathe(m, [(0, r), (.45 * r, .75 * r), (.8 * r, 0)], 5, caps=(0, 0), smooth=70)


def flat(m, poly, z=0.0):
    piece(m, [[(x, y, z) for x, y in poly]], closed=False)


def stroke(m, a, b, w, z=0.0):
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized() * w / 2
    n = Vector((-t.y, t.x))
    flat(m, [a - t - n, b + t - n, b + t + n, a - t + n], z)


RUNES = [[((0, 0), (0, 1)), ((0, 1), (.5, .7)), ((0, .62), (.5, .32))],
         [((0, 0), (0, 1)), ((.5, 0), (.5, 1)), ((0, .75), (.5, .4))],
         [((.25, 0), (.25, 1)), ((0, .7), (.25, 1)), ((.5, .7), (.25, 1))],
         [((0, .1), (.5, .9)), ((0, .9), (.5, .1))],
         [((0, 0), (0, 1)), ((0, 1), (.5, .5)), ((.5, .5), (0, 0))],
         [((.5, 1), (0, .6)), ((0, .6), (.5, .35)), ((.5, .35), (0, 0))]]


def rune(m, k, x, y, h, z=0.0, w=None):
    """A letter built from bars, foot at (x, y)."""
    for a, b in RUNES[k % len(RUNES)]:
        stroke(m, (x + (a[0] - .25) * h, y + a[1] * h), (x + (b[0] - .25) * h, y + b[1] * h), w or h * .15, z)


def crescent(r, turn=0.0, k=9):
    """Moon outline, horns up, centred on its circle."""
    pts = [(r * sin(a), -r * cos(a)) for a in [(i / k - .5) * 4.5 for i in range(k + 1)]]
    tip = pts[-1]
    # Inner arc: a smaller circle through both horns.
    r2 = r * .80
    cy = tip[1] + (r2 * r2 - tip[0] ** 2) ** .5
    half = pi - atan2(tip[0], cy - tip[1]) if tip[1] > cy else atan2(tip[0], cy - tip[1])
    pts += [(r2 * sin(a), cy - r2 * cos(a)) for a in [half * (1 - 2 * i / k) for i in range(1, k)]]
    return [(x * cos(turn) - y * sin(turn), x * sin(turn) + y * cos(turn)) for x, y in pts]


def moon(x, y, z, r, turn=0.0, depth=.02, m='GOLD', k=6):
    with at(x, y, z):
        ext(m, crescent(r, turn, k), -depth / 2, depth / 2, bev=depth * .3)


def star(r, points=4, waist=.32):
    return [((r if i % 2 == 0 else r * waist) * sin(i * pi / points), (r if i % 2 == 0 else r * waist) * cos(i * pi / points))
            for i in range(points * 2)]


def leaf(m, p, d, w, fold=.35):
    """Creased leaf from p along d."""
    p, d = Vector(p), Vector(d)
    side = d.cross(Vector((.13, .3, 1))).normalized() * w
    up = side.cross(d).normalized() * w * fold
    mid = p + d * .45
    tip = p + d
    piece(m, [[p, mid + side + up, mid], [mid, mid + side + up, tip], [p, mid, mid - side + up], [mid, tip, mid - side + up]], closed=False)


def rock(m, x, y, z, r, h, n=6):
    a0, prev, polys = rng.random() * tau, None, []
    rings = []
    for v, k in ((0, 1), (.5, .92), (.85, .62), (1, .2)):
        rings.append([(x + r * k * rng.uniform(.85, 1.05) * sin(a0 + j * tau / n), y + h * v, z + r * k * rng.uniform(.85, 1.05) * cos(a0 + j * tau / n)) for j in range(n)])
    piece(m, loft(rings), smooth=30)


def mushroom(x, y, z, s, m='RUNE'):
    with at(x, y, z, rz=rng.uniform(-.2, .2), s=s):
        lathe('PARCH', [(0, .022), (.09, .014)], 5)
        lathe(m, [(.075, .03), (.085, .062), (.115, .045), (.135, 0)], 7, caps=(1, 0))


def lantern(x, y, z, s=1.0, ry=0.0):
    """Hangs from (x, y, z); .46 m tall at s = 1."""
    with at(x, y, z, ry=ry, s=s):
        with at(0, -.026, 0, rx=pi / 2):
            hoop('IRON', .026, .007, 7, 3)
        lathe('IRON', [(-.172, .118), (-.16, .142), (-.147, .142), (-.105, .07), (-.075, .038), (-.05, .012)], 6)
        lathe('GOLD', [(-.186, .112), (-.172, .118)], 6, caps=(0, 0))
        with glowing():
            lathe('AMBER', [(-.372, .078), (-.18, .102)], 6, caps=(0, 0))
            for j in range(6):
                with at(ry=(j + .5) * tau / 6):
                    # Painted flame on every pane, a hair in front of the glass.
                    lean = lambda px, py: (px, py, (.078 + (.102 - .078) * (py + .372) / .192) * cos(pi / 6) + .0015)
                    piece('HONEY', [[lean(*p) for p in [(0, -.356), (.023, -.325), (.019, -.285), (0, -.215), (-.019, -.285), (-.023, -.325)]]], closed=False)
        for j in range(6):
            a = j * tau / 6
            tube('IRON', [(.081 * sin(a), -.375, .081 * cos(a)), (.106 * sin(a), -.17, .106 * cos(a))], .0085, 4, ends=0)
        lathe('IRON', [(-.425, .022), (-.405, .062), (-.385, .1), (-.368, .1)], 6)
        lathe('GOLD', [(-.46, 0), (-.446, .02), (-.425, .012)], 6, caps=(0, 0))


def shingles(width, run, rows, cols, jag=.012):
    """Overlapping slates on a slope: x across, y up the slope from the eave, z out."""
    pitch, w0 = run / rows, width / cols
    for r in range(rows):
        cells = [(-width / 2 + w0 * (c + .5), w0) for c in range(cols)] if r % 2 == 0 else (
            [(-width / 2 + w0 / 4, w0 / 2)] + [(-width / 2 + w0 * (c + 1), w0) for c in range(cols - 1)] + [(width / 2 - w0 / 4, w0 / 2)])
        for x, w in cells:
            L = min(pitch * 1.5, run - r * pitch)
            y0 = r * pitch - rng.uniform(0, jag * 2)
            th, lift = .02, .034 + rng.uniform(0, .008)
            g = w - .007
            out = [(-g / 2, L), (-g / 2, .24 * w0), (-g * .27, .03 * w0), (g * .27, .03 * w0), (g / 2, .24 * w0), (g / 2, L)]
            top = [(x + a, y0 + b, lift * (1 - b / L) + th) for a, b in out]
            low = [(a, b, c - th) for a, b, c in top]
            rect = rng.choice(RECTS['SLATE'])
            tc = [rect_uv(rect, a / g + .5, min(1, b / L)) for a, b in out]
            polys = [top] + [[low[i], low[i + 1], top[i + 1], top[i]] for i in (1, 2, 3)]
            piece('SLATE', polys, [tc] + [[tc[i], tc[i + 1], tc[i + 1], tc[i]] for i in (1, 2, 3)], closed=False, smooth=30)


def arcstone(m, section, a0, a1, k=2, pinch=0.0, caps=(1, 1), bulge=0.0):
    """Curved masonry block: a (radius, y) section swept from a0 to a1."""
    e = min(.22 * (a1 - a0), .05)
    ang = [a0 + (a1 - a0) * i / k for i in range(k + 1)]
    marks = [(a, 0) for a in ang]
    if pinch:
        marks = [(a0, pinch), (a0 + e, 0)] + [(a, 0) for a in ang[1:-1]] + [(a1 - e, 0), (a1, pinch)]
    cr = sum(r for r, _ in section) / len(section)
    cy = sum(y for _, y in section) / len(section)
    rect = rng.choice(RECTS[m])
    along = [0]
    for p, q in zip(section, section[1:]):
        along.append(along[-1] + hypot(q[0] - p[0], q[1] - p[1]))
    rings, tc = [], []
    for a, d in marks:
        ring = []
        for r, y in section:
            r2 = r + bulge - (d if r > cr - 1e-6 else 0)
            y2 = y + (d * .6 if y < cy else -d * .6)
            ring.append((r2 * sin(a), y2, r2 * cos(a)))
        rings.append(ring)
        tc.append([rect_uv(rect, (a - a0) / (a1 - a0), t / along[-1]) for t in along])
    wrap = all(caps)
    polys, uvs = [], []
    for i in range(len(rings) - 1):
        for j in range(0 if wrap else 1, len(section)):
            polys.append([rings[i][j - 1], rings[i][j], rings[i + 1][j], rings[i + 1][j - 1]])
            uvs.append([tc[i][j - 1], tc[i][j], tc[i + 1][j], tc[i + 1][j - 1]])
    if wrap:
        polys += [rings[0][::-1], rings[-1]]
        uvs += [tc[0][::-1], tc[-1]]
    piece(m, polys, uvs, closed=wrap, smooth=22)


def scroll(x, y, z, L, r=.03, m='PARCH', ribbon='WINE', ry=0.0):
    """Rolled parchment lying along local X."""
    with at(x, y, z, ry=ry, rz=pi / 2):
        lathe(m, [(-L / 2, r * .8), (-L / 2 + .012, r), (L / 2 - .012, r), (L / 2, r * .8)], 7)
        for e in (-1, 1):
            with at(0, e * (L / 2 + .001), 0, rx=-e * pi / 2):
                flat('OAK', [(r * .56 * sin(i * tau / 6), r * .56 * cos(i * tau / 6)) for i in range(6)][::-1])
                flat(m, [(r * .3 * sin(i * tau / 5), r * .3 * cos(i * tau / 5)) for i in range(5)][::-1], .001)
        if ribbon:
            lathe(ribbon, [(-.018, r * 1.09), (.018, r * 1.09)], 7, caps=(0, 0))


def bucket(s=1.0):
    with at(s=s):
        lathe('WOOD', [(0, .105), (.02, .112), (.22, .142)], 8, caps=(1, 0), smooth=20)
        lathe('OAK', [(.22, .142), (.228, .135), (.22, .124)], 8, caps=(0, 0))
        lathe('MORTAR', [(.22, .124), (.10, .112)], 8, caps=(0, 1))
        for y in (.045, .165):
            lathe('IRON', [(y, .117 + y * .135), (y + .003, .122 + y * .135), (y + .026, .125 + y * .135), (y + .03, .12 + y * .135)], 8, caps=(0, 0))
        tube('IRON', [(.137 * cos(a), .2 + .15 * sin(a), 0) for a in [i * pi / 6 for i in range(7)]], .008, 4)


# ---------------------------------------------------------------- 1. wishing well
def well():
    group('Well_Body')
    lathe('COBBLE', [(0, 1.1), (.07, 1.1), (.115, 1.045)], 16)
    lathe('MORTAR', [(.1, .905), (.79, .905)], 12, caps=(0, 0))
    for c in range(3):
        y0, y1 = .108 + .226 * c, .108 + .226 * (c + 1) - .014
        for j in range(12):
            a = (j + .5 * (c % 2) - .5) * tau / 12
            out = .945 + (0 if c == 1 else rng.uniform(-.008, .016))
            b = .022
            arcstone('BRICK', [(out - b, y0), (out, y0 + b), (out, y1 - b), (out - b, y1)],
                     a + .008, a + tau / 12 - .008, 1, pinch=b, caps=(0, 0))
    for j in range(6):
        with at(ry=j * tau / 6):
            with glowing():
                rune('RUNE', j, 0, .385, .115, .945 * cos(tau / 24 - .04) + .012)
    for j in range(10):
        lift = rng.uniform(-.005, .008)
        y0, y1, b = .782, .915 + lift, .026
        a = j * tau / 10
        arcstone('TRIM', [(.655, y0), (1.0, y0), (1.03, y0 + b), (1.03, y1 - b), (1.03 - b, y1), (.655, y1)],
                 a + .012, a + tau / 10 - .012, 2)
    # Water sits high so it can be seen from walking height.
    lathe('BRICK', [(.70, .67), (.80, .67)], 16, caps=(0, 0))
    with glowing():
        piece('WATER', [[(.68 * sin(a * tau / 20), .80, .68 * cos(a * tau / 20)) for a in range(20)]], closed=False)
        for r, w in ((.56, .016), (.30, .012)):
            for j in range(20):
                if r > .5 and j % 5 == 4:
                    continue
                a, b = j * tau / 20, (j + 1) * tau / 20
                piece('RUNE', [[(q * sin(t), .803, q * cos(t)) for q, t in ((r, a), (r, b), (r - w, b), (r - w, a))]], closed=False)
        with at(0, .803, 0, rx=-pi / 2):
            flat('RUNE', star(.24, 4, .2))
            for j in range(8):
                with at(rz=j * tau / 8 + .2):
                    rune('RUNE', j, 0, .375, .1)
    # Frame
    for s in (-1, 1):
        x = s * .83
        bx('IRON', x, .955, 0, .2, .09, .2, .015)
        bx('WOOD', x, 1.55, 0, .145, 1.27, .145, .02)
        for e in (-1, 1):
            stud(x, .955, e * .1 if e > 0 else -.1)
            strut('WOOD', (x, 1.72, e * .05), (x, 2.08, e * .40), .085, .085, 0)
            strut('WOOD', (x, 2.06, e * .70), (x, 2.75, 0), .09, .09, .012)
        bx('WOOD', x, 2.12, 0, .12, .12, 1.32, .016)
        strut('WOOD', (x - s * .02, 1.78, 0), (x - s * .34, 2.1, 0), .08, .08, 0)
        bx('IRON', x, 1.56, 0, .165, .11, .165, .012)
    bx('WOOD', 0, 2.12, 0, 1.6, .11, .11, .016)
    # Roof
    eave, ridge, zed = 2.02, 2.80, .82
    run, tilt = hypot(ridge - eave, zed), -atan2(zed, ridge - eave)
    for ry in (0, pi):
        with at(0, eave, zed if ry == 0 else -zed, ry=ry, rx=tilt):
            bx('WOOD', 0, run / 2, -.012, 2.02, run, .03, uv=lambda p: (p[1] * .55, p[0] * .55))
            shingles(2.06, run, 5, 8)
            for s in (-1, 1):
                bx('WOOD', s * 1.06, run / 2 - .01, .01, .05, run + .06, .13, .012)
                stud(s * 1.06, .06, .077, .016)
    bx('IRON', 0, ridge + .045, 0, 2.18, .07, .11, .028)
    for s in (-1, 1):
        ball('GOLD', s * 1.06, ridge + .11, 0, .038)
        # Crescent and king post in each gable
        bx('WOOD', s * .97, 2.42, 0, .06, .62, .08, .01)
        with at(s * 1.012, 2.40, 0, ry=s * pi / 2):
            lathe_disc('BLUE', .13, .03)
            moon(0, .0, .025, .095, -.35, .022)
    with at(0, ridge + .08, 0):
        lathe('GOLD', [(0, .035), (.02, .02), (.04, .012)], 6)
    moon(0, ridge + .15 - .024, 0, .074, 0, .03)
    # Windlass
    y = 1.56
    with at(0, y, 0, rz=pi / 2):
        lathe('WOOD', [(-.75, .062), (.75, .062)], 9)
        for s in (-1, 1):
            lathe('IRON', [(s * .27, .10), (s * .295, .10)], 9)
        coil = []
        for k in range(7):
            v = -.21 + k * .06
            coil += [(v, .068), (v + .03, .092)]
        lathe('ROPE', coil + [(.21, .068)], 7, smooth=70)
    tube('IRON', [(.74, y, 0), (.955, y, 0), (.955, y - .22, .11), (.985, y - .245, .12)], .017, 6, smooth=30)
    with at(1.035, y - .245, .12, rz=pi / 2):
        lathe('OAK', [(-.062, .018), (-.05, .026), (.04, .024), (.062, .018)], 7)
    tube('ROPE', [(.05, y - .02, .085), (.05, 1.375, .085)], .013, 5)
    ball('ROPE', .05, 1.375, .085, .027, 5)
    with at(.05, 1.022, .085, ry=.5, rz=.05):
        bucket()
    # Lived-in touches: wishes, ivy, glowcaps
    for a, r in ((.35, .84), (.52, .9), (.44, .78), (-.6, .87)):
        with at(r * sin(a), .92, r * cos(a), rx=rng.uniform(-.06, .06)):
            lathe('GOLD', [(0, .032), (.009, .032)], 8)
    for k in range(15):
        t = k / 14
        a = -.95 + .35 * sin(t * 5)
        p = (.965 * sin(a), .12 + t * .68, .965 * cos(a))
        d = Vector((sin(a), .1, cos(a))) * .05 + Vector((cos(a), .35 - rng.random() * .5, -sin(a))) * (.11 if k % 2 else -.11)
        leaf('SAGE' if k % 3 else 'MOSS', p, d, .045)
    for a, r, s in ((.62, 1.02, 1.0), (.72, 1.0, .7), (.54, .995, .6)):
        mushroom(r * sin(a), .10, r * cos(a), s)
    export('sanctuary_well_v4')


def lathe_disc(m, r, d, rim='GOLD', n=11):
    """Round boss facing +Z, back on z = 0, with a metal rim."""
    with at(rx=pi / 2):
        lathe(m, [(d * .5, r * .9), (d * .55, r * .9)], n, caps=(0, 1))
        lathe(rim, [(0, r), (d * .8, r), (d, r * .95), (d * .55, r * .87)], n, caps=(0, 0), smooth=50)


# ---------------------------------------------------------------- 2. notice board
def curl(v):
    """How far a flyer lifts off the board; v runs 0 at the foot to 1 at the nail."""
    return .034 * (1 - v) ** 2.4 + .004


def flyer(x, y, w, h, rot, m, kind, z, seal=None):
    with at(x, y, z, rz=rot):
        vs = [0, .16, .4, 1]
        polys = [[(-w / 2, (a - .5) * h, curl(a)), (w / 2, (a - .5) * h, curl(a)), (w / 2, (b - .5) * h, curl(b)), (-w / 2, (b - .5) * h, curl(b))] for a, b in zip(vs, vs[1:])]
        piece(m, polys, closed=False, smooth=60)

        def ink(u0, u1, v, t=.011, c='INK'):
            b = v + t / h
            piece(c, [[(u0 * w, (v - .5) * h, curl(v) + .003), (u1 * w, (v - .5) * h, curl(v) + .003),
                       (u1 * w, (b - .5) * h, curl(b) + .003), (u0 * w, (b - .5) * h, curl(b) + .003)]], closed=False)
        zz = curl(.6) + .0035
        c = (.12 if kind != 'wanted' else .06) * h
        if kind == 'wanted':
            # The Hacker Man: hood, shadow, two lit eyes.
            ink(-.38, .38, .84, .034, 'WINE')
            with at(0, c, zz):
                flat('INK', [(-.105, -.11), (.105, -.11), (.088, -.02), (.058, .062), (0, .108), (-.058, .062), (-.088, -.02)])
                flat('LINING', [(-.05, -.045), (.05, -.045), (.042, .03), (0, .066), (-.042, .03)], .002)
                flat('MORTAR', [(-.041, -.045), (.041, -.045), (.033, .024), (0, .052), (-.033, .024)], .004)
                with glowing():
                    for s in (-1, 1):
                        flat('RUNE', [(s * .008, -.004), (s * .027, .006), (s * .025, -.01), (s * .01, -.014)][::s], .006)
            ink(-.36, .36, .20)
            ink(-.28, .28, .13)
        else:
            s = min(w, h) * .3
            with at(0, c, zz):
                if kind == 'moon':
                    flat('CLOTH', crescent(s * .8, -.7, 7))
                    flat('CLOTH', [(a + s * .35, b + s * .25) for a, b in star(s * .3)])
                elif kind == 'potion':
                    flat('INK', [(-.16 * s, .9 * s), (-.16 * s, .3 * s), (-.62 * s, -.45 * s), (-.45 * s, -.72 * s), (.45 * s, -.72 * s), (.62 * s, -.45 * s), (.16 * s, .3 * s), (.16 * s, .9 * s)])
                    flat('P_EMERALD', [(-.32 * s, -.12 * s), (-.48 * s, -.42 * s), (-.36 * s, -.6 * s), (.36 * s, -.6 * s), (.48 * s, -.42 * s), (.32 * s, -.12 * s)], .002)
                elif kind == 'map':
                    for i in range(5):
                        stroke('INK', (-.8 * s + i * .3 * s, -.5 * s + .3 * s * sin(i * 1.5)), (-.65 * s + i * .3 * s, -.42 * s + .3 * s * sin(i * 1.5 + .7)), .012)
                    stroke('WINE', (.45 * s, .2 * s), (.95 * s, .7 * s), .018, .001)
                    stroke('WINE', (.45 * s, .7 * s), (.95 * s, .2 * s), .018, .002)
                    flat('SAGE', [(-.9 * s, .1 * s), (-.3 * s, .1 * s), (-.6 * s, .85 * s)])
                elif kind == 'sword':
                    with at(rz=-.7):
                        flat('BLUE', [(-.09 * s, -.3 * s), (.09 * s, -.3 * s), (.09 * s, .8 * s), (0, s), (-.09 * s, .8 * s)])
                        stroke('INK', (-.35 * s, -.32 * s), (.35 * s, -.32 * s), .016, .001)
                        stroke('INK', (0, -.32 * s), (0, -.75 * s), .014, .001)
                elif kind == 'crystal':
                    flat('LINING', [(0, -.7 * s), (.45 * s, -.2 * s), (.35 * s, .4 * s), (0, .95 * s), (-.35 * s, .4 * s), (-.45 * s, -.2 * s)])
                    flat('HEATHER', [(0, -.7 * s), (.12 * s, .1 * s), (0, .95 * s), (-.35 * s, .4 * s), (-.45 * s, -.2 * s)], .001)
            if kind == 'text':
                for i in range(4):
                    ink(-.36, .36 - .1 * (i % 2), .82 - i * .1)
            ink(-.36, .36, .27)
            ink(-.36, .22, .18)
        if seal:
            sx, sv = seal
            with at(sx * w, (sv - .5) * h, curl(sv) + .002):
                flat('WINE', [(-.004, 0), (-.022, -.055), (-.008, -.047), (.004, -.056), (.006, 0)], .001)
                flat('WINE', [(-.004, 0), (.008, -.05), (.018, -.043), (.028, -.048), (.012, 0)], .002)
                with at(rx=pi / 2):
                    lathe('WINE', [(0, .027), (.007, .029), (.011, .024), (.008, .016)], 9, caps=(0, 1), smooth=50)
        stud(0, .43 * h, curl(.93), .011)


def notice_board():
    group('Board_Body')
    for s in (-1, 1):
        x = s * .64
        with at(x, .09, 0):
            ext('TRIM', [(-.15, -.09), (.15, -.09), (.15, .09), (-.15, .09)], -.24, .24, .022, .022)
        with at(x, .21, 0):
            ext('BRICK', [(-.115, -.035), (.115, -.035), (.115, .035), (-.115, .035)], -.16, .16, .015, .015)
        bx('WOOD', x, 1.12, 0, .125, 1.8, .125, .018)
        for e in (-1, 1):
            strut('WOOD', (x, .24, e * .17), (x, .60, e * .03), .06, .06, .008)
        bx('WOOD', x, 2.0, 0, .09, .09, .56, .012)
        bx('IRON', x, .74, 0, .14, .035, .14, .006)
        bx('IRON', x, 1.93, 0, .14, .035, .14, .006)
    for k in range(6):
        w = 1.17 / 6
        with at(-.585 + w * (k + .5), 1.33, rng.uniform(-.006, .006)):
            ext('WOOD', [(-w / 2 + .003, -.53), (w / 2 - .003, -.53), (w / 2 - .003, .53), (-w / 2 + .003, .53)], -.03, .01, .007)
    for y in (.80, 1.87):
        bx('WOOD', 0, y, 0, 1.40, .11, .115, .016)
    # Inner bead
    for y in (.865, 1.805):
        bx('OAK', 0, y, .045, 1.16, .022, .03)
    for x in (-.57, .57):
        bx('OAK', x, 1.335, .045, .022, .94, .03)
    for sx in (-1, 1):
        for y in (.80, 1.87):
            stud(sx * .64, y, .0635, .017)
            bx('IRON', sx * .565, y, .058, .11, .03, .012)
    # Ledge with writing things
    bx('WOOD', 0, .845, .115, 1.24, .035, .16, .01)
    for x in (-.45, .45):
        strut('IRON', (x, .83, .17), (x, .73, .06), .025, .025, 0)
    scroll(-.33, .893, .125, .24, .03, ry=.15)
    scroll(-.31, .888, .165, .18, .024, 'PARCH2', 'CLOTH', ry=-.1)
    with at(.40, .863, .12):
        lathe('BLUE', [(0, .038), (.035, .042), (.05, .02), (.068, .024)], 8)
        with at(0, .05, 0, rz=-.35, ry=.5):
            tube('PARCH', [(0, 0, 0), (0, .09, 0)], .004, 4)
            piece('PARCH', [[(0, .06, 0), (.035, .11, .008), (.03, .2, .004), (0, .255, 0)], [(0, .06, 0), (0, .255, 0), (-.022, .19, .008), (-.02, .11, .01)]], closed=False)
    # Flyers, back to front
    flyer(-.375, 1.575, .29, .35, -.07, 'PARCH2', 'moon', .012, (.30, .16))
    flyer(.375, 1.60, .27, .32, .08, 'PARCH', 'potion', .012, (-.3, .16))
    flyer(-.40, 1.14, .27, .33, .06, 'PARCH', 'map', .014, (.3, .14))
    flyer(.445, 1.21, .21, .30, -.09, 'PARCH2', 'text', .016, (.2, .14))
    flyer(-.13, 1.05, .23, .27, -.10, 'PARCH2', 'crystal', .024)
    flyer(.205, 1.06, .28, .28, .06, 'PARCH', 'sword', .026, (.32, .16))
    flyer(.0, 1.44, .35, .47, .025, 'PARCH', 'wanted', .034, (.33, .12))
    # Crest on the top rail
    crest = [(-.24, -.06), (.24, -.06), (.27, 0), (.21, .055), (.11, .07), (0, .10), (-.11, .07), (-.21, .055), (-.27, 0)]
    with at(0, 1.875, .055):
        ext('WOOD', crest, 0, .035, .01)
        moon(0, .012, .042, .046, 0, .016)
        for s in (-1, 1):
            with at(s * .13, 0, .036):
                ext('GOLD', star(.032), 0, .01)
    # Rooflet
    eave, ridge, zed = 1.985, 2.235, .36
    run, tilt = hypot(ridge - eave, zed), -atan2(zed, ridge - eave)
    for ry in (0, pi):
        with at(0, eave, zed if ry == 0 else -zed, ry=ry, rx=tilt):
            bx('WOOD', 0, run / 2, -.010, 1.62, run, .028)
            shingles(1.64, run, 3, 8)
            for s in (-1, 1):
                bx('WOOD', s * .825, run / 2, .012, .04, run + .04, .10, .01)
    for s in (-1, 1):
        with at(s * .70, 0, 0, ry=pi / 2):
            ext('WOOD', [(-.30, 2.02), (.30, 2.02), (0, 2.225)], -.018, .018)
        ball('GOLD', s * .825, 2.285, 0, .026)
    bx('IRON', 0, 2.262, 0, 1.70, .05, .08, .02)
    # Lantern on its scroll hook
    bx('IRON', .708, 1.64, 0, .016, .34, .07, .004)
    tube('IRON', curve([(.71, 1.75, 0), (.82, 1.80, 0), (.94, 1.80, 0), (1.025, 1.745, 0), (1.0, 1.685, 0), (.955, 1.70, 0)], 2), .013, 5)
    tube('IRON', curve([(.71, 1.50, 0), (.79, 1.56, 0), (.80, 1.66, 0), (.75, 1.68, 0), (.745, 1.63, 0)], 2), .010, 5)
    lantern(.90, 1.79, 0, .92, .3)
    export('sanctuary_notice_board_v4')


# ---------------------------------------------------------------- 3. apothecary cabinet
def phial(kind, x, y, z, s, m, ry=0.0):
    with at(x, y, z, ry=ry, s=s):
        n = 7
        if kind == 'round':
            lathe(m, [(0, .045), (.015, .072), (.055, .092), (.095, .082), (.118, .058)], n, caps=(0, 0))
            lathe('GLASS', [(.118, .058), (.145, .03), (.19, .027), (.197, .037), (.208, .037)], n, caps=(0, 0), smooth=55)
            top, r = .208, .024
        elif kind == 'cone':
            lathe(m, [(0, .078), (.012, .088), (.115, .046)], n, caps=(0, 0))
            lathe('GLASS', [(.115, .046), (.165, .026), (.21, .026), (.216, .036), (.226, .036)], n, caps=(0, 0), smooth=55)
            top, r = .226, .022
        elif kind == 'tall':
            lathe(m, [(0, .04), (.01, .048), (.19, .048)], n, caps=(0, 0))
            lathe('GLASS', [(.19, .048), (.235, .046), (.262, .026), (.29, .026), (.298, .034)], n, caps=(0, 0), smooth=55)
            top, r = .298, .021
        elif kind == 'gem':
            lathe('GOLD', [(0, .05), (.014, .05), (.03, .025)], 6)
            lathe(m, [(.022, .025), (.095, .078), (.15, .062), (.19, .026)], 6, caps=(0, 0), smooth=10)
            lathe('GLASS', [(.19, .026), (.225, .022), (.23, .032), (.24, .032)], 6, caps=(0, 0), smooth=10)
            top, r = .24, .02
        else:  # cloth-capped jar
            lathe(m, [(0, .068), (.012, .078), (.10, .078), (.118, .066)], n, caps=(0, 0))
            lathe('PARCH', [(.108, .084), (.122, .074), (.142, .07), (.15, .045)], n, caps=(0, 1), smooth=70)
            lathe('WINE', [(.118, .079), (.13, .076)], n, caps=(0, 0))
            return
        lathe('CORK', [(top - .004, r), (top + .032, r * 1.25)], 6, caps=(0, 1))


def herbs(x, y, z, s, m, bloom=None, n=9, sp0=1.0):
    """Bundle hanging head down from a nail."""
    with at(x, y, z, s=s):
        tube('ROPE', [(0, 0, 0), (0, -.06, 0)], .005, 4)
        lathe('SAGE', [(-.05, .030), (-.09, .015), (-.14, .032)], 6)
        lathe('ROPE', [(-.10, .021), (-.085, .023), (-.07, .021)], 6, caps=(0, 0))
        for k in range(n):
            a = k * 2.4
            sp = (.35 + .4 * ((k * 7) % 5) / 5) * sp0
            q = Vector((sin(a) * .02, -.12, cos(a) * .02))
            d = Vector((sin(a) * sp * .16, -.16 - .07 * ((k * 3) % 4) / 3, cos(a) * sp * .16))
            leaf(m if k % 3 else 'MOSS', q, d, .026)
            if bloom and k % 2:
                e = q + d
                ball(bloom, e.x, e.y, e.z, .017, 4)


def potion_rack():
    group('Rack_Body')
    bx('WOOD', 0, .05, 0, 1.50, .10, .50, .018)
    bx('WOOD', 0, .118, 0, 1.44, .04, .46, .012)
    bx('GOLD', 0, .099, .232, 1.40, .012, .012)
    for k in range(7):
        w = 1.30 / 7
        bx('WOOD', -.65 + w * (k + .5), .96, -.19 + .004 * (k % 2), w - .004, 1.66, .025)
    for s in (-1, 1):
        for z in (-.13, .02):
            bx('WOOD', s * .67, .96, z + .03, .05, 1.66, .148, .006)
        with at(s * .665, .135, .185):
            lathe('WOOD', [(0, .048), (.05, .048), (.065, .034), (.10, .042), (.13, .030), (.78, .036), (.80, .046), (.83, .046), (.85, .036), (1.52, .028), (1.55, .044), (1.63, .048)], 6, smooth=30)
        lathe_at('GOLD', s * .665, .945, .185, [(-.012, .047), (.012, .047)], 6, caps=(0, 0))
    SHELF = (.16, .70, 1.23)
    for y in SHELF[1:]:
        bx('WOOD', 0, y - .02, -.005, 1.28, .04, .37, .008)
        bx('OAK', 0, y - .02, .185, 1.27, .05, .022, .006)
        for x in (-.42, 0, .42):
            bx('GOLD', x, y - .02, .199, .10, .028, .008)
        for x in (-.60, .60):
            ext_bracket(x, y - .04)
    # Scalloped valance
    top = 1.765
    pts = [(-.63, top), (-.63, 1.64)]
    for k in range(5):
        for i in range(1, 5):
            t = i / 4
            pts.append((-.63 + 1.26 * (k + t) / 5, 1.64 + .055 * sin(pi * t)))
    pts += [(.63, top)]
    with at(0, 0, .175):
        ext('WOOD', pts, 0, .022, .005, uv=lambda p: (297 / 512 + (p[1] - 1.70) * .8, p[0]))
    for k in range(4):
        stud(-.63 + 1.26 * (k + 1) / 5, 1.665, .197, .012)
    # Cornice and pediment
    bx('WOOD', 0, 1.79, 0, 1.46, .055, .47, .014)
    bx('OAK', 0, 1.828, 0, 1.50, .022, .50)
    bx('WOOD', 0, 1.862, 0, 1.56, .05, .54, .016)
    half = [(.60, 0), (.60, .035), (.52, .05), (.42, .055), (.33, .085), (.25, .13), (.15, .165), (0, .18)]
    ped = [(-x, y) for x, y in half] + half[::-1][1:]
    with at(0, 1.886, .19):
        ext('WOOD', ped, -.05, .02, .014, uv=lambda p: (127 / 512 + (p[1] - .09) * .55, p[0]))
        with at(0, .085, .02):
            lathe_disc('BLUE', .074, .018, n=12)
            moon(0, .0, .018, .05, -.3, .014)
        for s in (-1, 1):
            with at(s * .20, .05, .02):
                ext('GOLD', star(.034), 0, .008)
            tube('GOLD', [(s * (.565 - .03 * cos(a) * (1 - a / 12)), .045 + .03 * sin(a) * (1 - a / 12) + .012, .022) for a in [i * .9 for i in range(6)]], .007, 3)
    lathe_at('GOLD', 0, 2.064, .175, [(0, .022), (.014, .012), (.026, .02), (.045, 0)], 6)
    for s in (-1, 1):
        lathe_at('GOLD', s * .70, 1.886, .19, [(0, .03), (.02, .014), (.04, .032), (.065, .03), (.095, 0)], 6)
    # Bottom shelf: books, mortar, big flask, scroll pile
    y = SHELF[0] - .02
    for k, (h, w, m) in enumerate([(.30, .055, 'CLOTH'), (.27, .045, 'WINE'), (.31, .06, 'LEATHER'), (.25, .04, 'LINING')]):
        x = -.585 + sum((.055, .045, .06, .04)[:k]) + k * .004 + w / 2
        bx(m, x, y + h / 2, .02, w, h, .21, .008)
        for v in (.2, .8):
            bx('GOLD', x, y + h * v, .125, w * .96, .012, .008)
    phial('round', -.26, y, .03, 1.55, 'P_AMBER')
    with at(.05, y, .06):
        lathe('STONE', [(0, .07), (.02, .075), (.04, .05), (.06, .062), (.11, .105), (.165, .118), (.175, .112), (.165, .096), (.10, .07), (.09, 0)], 9, caps=(1, 0), smooth=45)
        lathe('SAGE', [(.13, .085), (.142, .04), (.146, 0)], 8, caps=(0, 0))
        tube('STONE', [(.0, .11, 0), (.07, .22, .02), (.105, .285, .03)], [.026, .014, .02], 7)
    for dx, dy, r in ((0, .034, .034), (.072, .034, .034), (.144, .034, .034), (.036, .096, .034), (.108, .096, .034)):
        with at(.30 + dx, y + dy, .02, ry=pi / 2):
            scroll(0, 0, 0, .28, r, 'PARCH' if (dx * 1000) % 5 else 'PARCH2', 'WINE' if dy < .05 else 'CLOTH')
    phial('gem', .555, y, .04, 1.25, 'P_EMERALD')
    # Middle shelf
    y = SHELF[1]
    for kind, x, z, s, m in [('tall', -.55, -.02, 1.12, 'P_VIOLET'), ('round', -.39, .04, 1.15, 'P_EMERALD'), ('cone', -.185, .05, 1.2, 'P_AMBER'),
                             ('tall', .05, -.02, 1.25, 'P_EMERALD'), ('gem', .245, .05, 1.15, 'P_VIOLET'),
                             ('round', .475, .02, 1.35, 'P_AMBER')]:
        phial(kind, x, y, z, s, m)
    # Top shelf
    y = SHELF[2]
    for kind, x, z, s, m in [('jar', -.53, .0, 1.0, 'P_AMBER'), ('cone', -.05, .02, 1.15, 'P_VIOLET'), ('tall', .13, -.02, 1.05, 'P_AMBER'),
                             ('round', .31, .03, 1.1, 'P_EMERALD'), ('cone', .52, .0, 1.05, 'P_VIOLET')]:
        phial(kind, x, y, z, s, m)
    herbs(-.36, 1.66, .10, 1.25, 'SAGE', 'HEATHER')
    herbs(-.19, 1.66, .07, 1.05, 'HEATHER')
    # Bundles on the cabinet's flanks
    for s in (-1, 1):
        tube('IRON', [(s * .69, 1.62, .03), (s * .745, 1.62, .03), (s * .755, 1.65, .03)], .008, 4)
        herbs(s * .748, 1.62, .03, 1.35 if s > 0 else 1.2, 'SAGE' if s > 0 else 'HEATHER', None, 9, .42)
    export('sanctuary_potion_rack_v4')


def lathe_at(m, x, y, z, prof, n=8, **kw):
    with at(x, y, z):
        lathe(m, prof, n, **kw)


def ext_bracket(x, y):
    """Little ogee corbel under a shelf end."""
    s = 1 if x > 0 else -1
    with at(x + s * .04, y, .165):
        ext('OAK', [(0, 0), (0, -.10), (-s * .02, -.09), (-s * .03, -.05), (-s * .09, -.02), (-s * .10, 0)], -.012, .012)


# ---------------------------------------------------------------- 4. courtyard bench
def bench():
    group('Bench_Body')
    for s in (-1, 1):
        x = s * .86

        def bar(path, r=.0165, step=2):
            tube('IRON', curve([(x, y, z) for z, y in path], step), r, 5)
        bar([(.315, .095), (.345, .055), (.31, .024), (.255, .035), (.235, .11), (.262, .25), (.25, .37), (.205, .435)])
        bar([(-.345, .095), (-.375, .055), (-.34, .024), (-.285, .035), (-.255, .11), (-.25, .27), (-.235, .43), (-.262, .62), (-.33, .93)])
        bar([(-.245, .432), (.0, .425), (.235, .432)], .015, 1)
        bar([(-.272, .665), (-.12, .70), (.10, .70), (.235, .665), (.285, .595), (.245, .54), (.195, .565), (.215, .605)])
        bar([(.235, .432), (.165, .50), (.155, .60), (.175, .69)], .014)
        bar([(-.25, .16), (-.17, .26), (-.03, .285), (.03, .24), (0, .20), (-.035, .225)], .012)
        bar([(.24, .16), (.16, .30), (.06, .36), (.0, .33)], .012)
        for z in (.285, -.315):
            with at(x, 0, z):
                lathe('IRON', [(0, .034), (.012, .034), (.02, .02)], 7)
        bx('WOOD', x, .722, -.045, .075, .03, .36, .01)
        # Crescent medallion filling the arm
        for e in (-1, 1):
            with at(x + e * .002, .565, -.045, ry=e * pi / 2):
                lathe_disc('BLUE', .105, .022, n=14)
                moon(0, 0, .02, .073, -.35 * e, .018)
                with at(.018 * e, .022, .012):
                    ext('GOLD', star(.024), 0, .008)
    # Seat
    for k in range(5):
        z = -.205 + .108 * k
        dip = .008 * (abs(k - 2) - 1)
        bx('WOOD', 0, .462 + dip, z, 1.80, .034, .092, .010)
        for s in (-1, 1):
            with at(s * .86, .479 + dip, z, rx=-pi / 2):
                stud(0, 0, 0, .012)
    # Back
    for v in (.58, .705):
        z = -.262 - (v - .62) * .22
        with at(0, v, z + .025, rx=-.2):
            ext('WOOD', [(-.89, -.045), (.89, -.045), (.89, .045), (-.89, .045)], -.014, .014, .008, .008)
            for s in (-1, 1):
                stud(s * .86, 0, .014, .012)
    crest = [(-.93, -.055), (.93, -.055), (.95, .0), (.90, .042), (.62, .045), (.40, .065), (.20, .115), (0, .135)]
    crest += [(-x, y) for x, y in crest[2:-1][::-1]]
    with at(0, .862, -.29, rx=-.2):
        ext('WOOD', crest, -.02, .018, .012, .008, uv=lambda p: (297 / 512 + (p[1] - .04) * .6, p[0]))
        with at(0, .04, .018):
            lathe_disc('BLUE', .066, .016, n=12)
            moon(0, 0, .015, .044, 0, .012)
        for s in (-1, 1):
            stud(s * .86, 0, .018, .014)
            with at(s * .15, .025, .018):
                ext('GOLD', star(.028), 0, .007)
            stroke_bar(s * .22, s * .70, 0, .018)
    # Scrollwork apron
    for s in (-1, 1):
        tube('IRON', curve([(s * .845, .40, .215), (s * .70, .30, .215), (s * .50, .29, .215), (s * .33, .37, .215), (s * .20, .385, .215), (s * .13, .33, .215), (s * .18, .29, .215), (s * .225, .325, .215)], 2), .011, 5)
        tube('IRON', curve([(s * .60, .435, .215), (s * .55, .37, .215), (s * .61, .335, .215), (s * .65, .37, .215)], 2), .009, 4)
    with at(0, .37, .215, rx=pi / 2):
        hoop('GOLD', .052, .009, 10, 4)
    with at(0, .37, .215):
        ext('GOLD', star(.045), -.006, .006)
    tube('IRON', [(-.85, .435, .215), (.85, .435, .215)], .011, 4)
    cloak()
    export('sanctuary_wood_bench_v4')


def stroke_bar(a, b, y, z):
    bx('GOLD', (a + b) / 2, y, z, abs(b - a), .010, .006)


def cloak():
    """Folded wizard cloak at the bench's right end, one fold spilling over the seat."""
    x0, w, y0 = .50, .44, .488
    for k, (m, ww, d, h, yaw, zc) in enumerate([('CLOTH', w, .40, .058, .05, .0), ('LINING', w - .025, .37, .034, -.02, -.005), ('CLOTH', w - .01, .385, .06, .015, .0)]):
        y = y0 + (0, .054, .084)[k]
        sec = [(d / 2 - .02, 0), (d / 2, h * .3), (d / 2, h * .7), (d / 2 - .02, h), (0, h * 1.12), (-d / 2 + .02, h), (-d / 2, h * .5), (-d / 2 + .02, 0)]
        with at(x0, y, .0 + zc, ry=yaw - pi / 2):
            # sections across X, softened at both ends
            rings = [[(sx * .96, sy * .8 + h * .1, z) for sx, sy in sec] if abs(z) > ww / 2 - .001 else [(sx, sy * (1 + .05 * sin(z * 21 + k)), z) for sx, sy in sec]
                     for z in (-ww / 2, -ww / 2 + .02, -ww / 6, ww / 6, ww / 2 - .02, ww / 2)]
            rings = [[(-a, b, c) for a, b, c in r] for r in rings]
            piece(m, loft(rings), smooth=70)
    # Spill: from under the top fold, over the slats, down past the apron
    path = [(.02, y0 + .152), (.15, y0 + .150), (.21, y0 + .128), (.255, y0 + .06), (.292, y0 - .01), (.300, y0 - .09), (.305, y0 - .18)]
    nx, sw = 8, .34

    def cl(i, j, lift=0.0):
        u = i / nx - .5
        z, y = path[j]
        t = max(0, j - 2) / 4
        wave = .014 * t * cos(u * 5 * pi) + lift
        flare = 1 + .12 * t
        return (x0 - .01 + u * sw * flare, y + (wave if j < 2 else wave * .3) + (.004 if j < 2 else 0), z + (wave if j >= 2 else 0))
    for i in range(nx):
        pass
    piece('CLOTH', [[cl(i, j + 1), cl(i + 1, j + 1), cl(i + 1, j), cl(i, j)] for j in range(6) for i in range(nx)], closed=False, smooth=70)
    # Gold hem and piping, standing a little proud
    lo = [Vector(cl(i, 6)) for i in range(nx + 1)]
    hi = [Vector(cl(i, 6)).lerp(Vector(cl(i, 5)), .24) for i in range(nx + 1)]
    out = Vector((0, 0, .004))
    piece('GOLD', [[lo[i] + out, lo[i + 1] + out, hi[i + 1] + out, hi[i] + out] for i in range(nx)], closed=False, smooth=70)
    for i in (0, nx):
        tube('GOLD', [cl(i, j, .002) for j in range(7)], .006, 4)
    with at(x0 - .01, y0 - .055, .318):
        flat('GOLD', crescent(.045, -.5, 6))
        flat('GOLD', [(a + .02, b + .022) for a, b in star(.02)], .001)
    # Clasp and chain on top
    with at(x0 - .01, y0 + .158, .06, rx=-pi / 2):
        ext('GOLD', star(.05, 4, .4), 0, .012, .004)
        with glowing():
            with at(0, 0, .012, rx=pi / 2):
                lathe('RUNE', [(0, .015), (.01, .010), (.014, 0)], 6, caps=(0, 0))


# ---------------------------------------------------------------- 5. signpost
def signpost():
    group('Signpost_Body')
    for tier, (r, y0, y1, n, m) in enumerate([(.37, 0, .165, 7, 'TRIM'), (.265, .155, .315, 6, 'BRICK')]):
        for j in range(n):
            a = (j + .4 * tier) * tau / n
            q, h, b = r + rng.uniform(-.02, .015), y1 + rng.uniform(-.015, .015), .032
            arcstone(m, [(.07, y0), (q, y0), (q, h - b), (q - b, h), (.07, h)], a + .035, a + tau / n - .035, 2, pinch=.02)
    lathe('MORTAR', [(0.001, .33), (.12, .33), (.13, .23), (.28, .22), (.285, .1)], 12)
    # Post, a touch crooked
    with at(0, .2, 0, rz=.012):
        lathe('WOOD', [(0, .112), (.25, .100), (.9, .094), (1.5, .086), (2.02, .082), (2.10, .090), (2.15, .088), (2.23, .03)], 8, turn=pi / 8, smooth=20)
        for y, r in ((.17, .107), (2.05, .094)):
            lathe('IRON', [(y - .022, r), (y - .017, r + .006), (y + .017, r + .006), (y + .022, r)], 8, turn=pi / 8, smooth=20)
        for y in (.17, 2.05):
            for j in range(4):
                with at(ry=j * pi / 2):
                    stud(0, y, .097 if y < 1 else .092, .012)
    # Direction boards: y, way, yaw, roll, glyph colour, icon
    for k, (y, way, yaw, roll, c, icon) in enumerate([(1.84, 1, .28, .025, 'GOLD', 'castle'), (1.52, -1, .22, .03, 'GOLD', 'tree'), (1.20, 1, -.26, -.04, 'RUNE', 'spiral')]):
        with at(0, y, 0, ry=yaw, rz=roll):
            L, H = .50, .112
            pts = [(-.30, -H), (.33, -H), (.335, -H - .022), (L, 0), (.335, H + .022), (.33, H), (-.30, H), (-.285, .05), (-.245, .012), (-.275, -.04)]
            with at(0, 0, .092):
                ext('WOOD', [(way * a, b) for a, b in pts], 0, .05, .013, .008)
                rim = .0515
                # carved border, letters and a picture
                stroke('OAK', (way * -.21, -.085), (way * .32, -.085), .008, rim)
                stroke('OAK', (way * -.21, .085), (way * .32, .085), .008, rim)
                ctx = glowing if c == 'RUNE' else no_op
                with ctx():
                    for i in range(3):
                        rune(c, i + 2 * k, way * (.125 + .062 * (i - 1)) + way * .02, -.04, .08, rim + .001, .0125)
                    with at(way * .30, 0, rim + .001):
                        if icon == 'castle':
                            flat(c, [(-.04, -.045), (.04, -.045), (.04, .03), (.024, .03), (.024, .012), (.01, .012), (.01, .05), (-.01, .05), (-.01, .012), (-.024, .012), (-.024, .03), (-.04, .03)])
                        elif icon == 'tree':
                            flat(c, [(-.008, -.05), (.008, -.05), (.008, -.025), (.042, -.025), (.018, .008), (.03, .008), (0, .055), (-.03, .008), (-.018, .008), (-.042, -.025), (-.008, -.025)])
                        else:
                            flat(c, star(.052, 4, .3))
                for s in (-1, 1):
                    bx('IRON', s * .075, 0, .027, .032, .245, .062, .006)
                    for v in (-.075, .075):
                        stud(s * .075, v, .058, .011)
            # strap round the post
            for v in (-.075, .075):
                bx('IRON', 0, v, -.10, .19, .03, .012)
                for s in (-1, 1):
                    bx('IRON', s * .094, v, .0, .012, .03, .20)
    # Crook and wayfinder lantern
    tube('IRON', curve([(-.028, 2.36, 0), (-.028, 2.52, 0), (.03, 2.645, 0), (.14, 2.683, 0), (.255, 2.645, 0), (.31, 2.56, 0), (.285, 2.49, 0), (.235, 2.505, 0), (.24, 2.55, 0)], 3), .0165, 6)
    tube('IRON', curve([(-.03, 2.43, 0), (-.10, 2.51, 0), (-.165, 2.48, 0), (-.155, 2.415, 0), (-.11, 2.425, 0)], 2), .011, 5)
    tube('IRON', curve([(-.028, 2.47, 0), (.05, 2.50, 0), (.10, 2.56, 0), (.10, 2.67, 0)], 2), .010, 5)
    lathe_at('GOLD', -.03, 2.40, 0, [(0, .032), (.012, .036), (.03, .024)], 7)
    lantern(.285, 2.488, 0, .95, .2)
    # Growth round the foot
    for a, r, s in ((.3, .36, .075), (1.9, .34, .06), (-1.0, .35, .07), (3.6, .35, .07)):
        rock('MOSS' if s > .065 else 'SAGE', r * sin(a), 0, r * cos(a), s, s * .7)
    for a, r, y, s in ((-.55, .27, .16, .9), (-.72, .30, .155, .65), (.95, .30, .155, .75)):
        mushroom(r * sin(a), y, r * cos(a), s, 'WINE' if s > .7 else 'RUNE')
    for k in range(7):
        a = .1 + k * .13
        leaf('SAGE', (.38 * sin(a + .6), 0, .38 * cos(a + .6)), (.03 * sin(k * 3), .13 + .04 * (k % 3), .03 * cos(k * 2)), .014)
    export('sanctuary_signpost_v4')


@contextmanager
def no_op():
    yield


# ---------------------------------------------------------------- 6. supply wagon
def wheel(x, z, r, N=12, spokes=8):
    s = 1 if z > 0 else -1
    with at(x, r, z, ry=0 if s > 0 else pi):
        def circ(q, w):
            return [(q * sin(i * tau / N + pi), q * cos(i * tau / N + pi), w) for i in range(N)]
        r1, r0 = r - .016, r - .075
        rings = [circ(r0, -.028), circ(r1, -.028), circ(r1, .028), circ(r0, .028)]
        polys, uvs = [], []
        for a, b in ((0, 1), (2, 3), (3, 0)):
            for i in range(N):
                k = (i + 1) % N
                polys.append([rings[a][i], rings[a][k], rings[b][k], rings[b][i]])
                u0, u1 = (127 - 28) / 512, (127 + 28) / 512
                uvs.append([(u0, i * .17), (u0, i * .17 + .17), (u1, i * .17 + .17), (u1, i * .17)])
        # flip by hand: the hoop is open where the tyre covers it
        piece('WOOD', [q[::-1] for q in polys], [t[::-1] for t in uvs], closed=False, smooth=35)
        tyre = [circ(r1 - .004, -.036), circ(r, -.036), circ(r, .036), circ(r1 - .004, .036)]
        piece('IRON', [q[::-1] for q in loft(tyre, (0, 0))], closed=False, smooth=35)
        for i in range(spokes):
            with at(rz=(i + .5) * tau / spokes):
                bx('OAK', 0, (r0 + .05) / 2, 0, .034, r0 - .03, .03, ends=0)
        with at(rx=pi / 2):
            lathe('WOOD', [(-.055, .05), (-.03, .075), (.03, .075), (.06, .05)], 8)
            lathe('GOLD', [(.056, .042), (.07, .042), (.084, .02)], 6, caps=(0, 1))


def crate(x, y, z, w, h, d, ry=0.0, strap='IRON', tag=None, plain=False):
    with at(x, y, z, ry=ry):
        planks = lambda p: ((p[0] + p[2]) * .62 + .03, p[1] * .62)
        bx('WOOD', 0, h / 2, 0, w - .03, h - .02, d - .03, uv=planks)
        t = .034
        for sx in (-1, 1):
            for sz in (-1, 1):
                bx('OAK', sx * (w - t) / 2, h / 2, sz * (d - t) / 2, t, h, t)
        for v in () if plain else (t / 2, h - t / 2):
            for e in (-1, 1):
                bx('OAK', 0, v, e * (d - t) / 2, w - 2 * t, t, t * .9, ends=0)
                bx('OAK', e * (w - t) / 2, v, 0, t * .9, t, d - 2 * t, ends=0)
        bx(strap, 0, h / 2, 0, w * .13, h + .012, d + .012)
        if tag:
            moon(0, h * .52, d / 2 + .010, w * .15, 0, .012, tag, 6)


def wagon():
    group('Wagon_Body')
    back, front, half = -1.06, .84, .47
    rx_, fx = -.62, .50
    R, F = .40, .33
    for z in (-.675, .675):
        wheel(rx_, z, R, 14)
        wheel(fx, z, F, 12)
    # Running gear
    for x, r in ((rx_, R), (fx, F)):
        with at(x, r, 0, rx=pi / 2):
            lathe('IRON', [(-.64, .026), (.64, .026)], 6)
        bx('WOOD', x, r + .03, 0, .11, .10, 1.12, .016)
        bx('WOOD', x, (r + .08 + .50) / 2, 0, .13, max(.03, .50 - r - .08), .62)
    for z in (-.28, .28):
        bx('WOOD', (back + front) / 2, .525, z, front - back - .06, .07, .08, .012)
    for z in (-1, 0, 1):
        bx('WOOD', (back + front) / 2, .578, z * .32, front - back, .035, .314)
    # Sides, flared a little
    for s in (-1, 1):
        with at(0, .59, s * half, ry=0 if s > 0 else pi, rx=.10):
            mid = (back + front) / 2 * s
            L = front - back
            for k in range(2):
                bx('WOOD', mid, .085 + .165 * k, 0, L - .02 * k, .155, .032, .008)
            bx('OAK', mid, .345, .004, L + .06, .034, .06, .01)
            for x in (back + .08, -.33, .22, front - .08):
                bx('OAK', s * x, .16, .026, .05, .36, .028)
                stud(s * x, .25, .040, .012)
    for x, h in ((back, .33), (front, .25)):
        bx('WOOD', x, .59 + h / 2, 0, .034, h, .94, .008)
        for z in (-.25, .25):
            bx('IRON', x + (.02 if x > 0 else -.02), .59 + h / 2, z, .01, h + .01, .035)
    bx('OAK', front, .855, 0, .055, .03, .98, .008)
    # Canopy: bows, canvas, rolled front, hems

    def bow(a, k=1.0, x=0):
        """a runs 0..pi over the top."""
        c, sn = cos(a), sin(a)
        return (x, 1.18 + .70 * k * sn, .56 * k * (abs(c) ** .82) * (1 if c > 0 else -1))
    for x in (back + .05, front - .04):
        path = [(x, .90, .535)] + [bow(a, 1, x) for a in [i * pi / 8 for i in range(9)]] + [(x, .90, -.535)]
        tube('OAK', path, .0165, 4)
    st = [back - .06, back + .05, -.74, -.42, -.11, .20, .27]
    sag = [1.045, 1.035, .985, 1.035, .985, 1.035, 1.045]
    na = 10
    a0, a1 = -.10, pi + .10

    def cv(i, j, off=0.0):
        a = a0 + (a1 - a0) * j / na
        k = sag[i] + off
        x, y, z = bow(min(max(a, 0), pi), k, st[i])
        if j in (0, na):
            y -= .05 + (.05 if i in (2, 4) else 0)
        return (x, y, z)
    for i in range(6):
        for j in range(na):
            m = 'CLOTH' if i == 0 else 'CANVAS'
            batch_quad(m, [cv(i, j), cv(i + 1, j), cv(i + 1, j + 1), cv(i, j + 1)][::-1])
    tube('CANVAS', [cv(6, j, .02) for j in range(na + 1)], .036, 5)
    for j in (2, 5, 8):
        p, q = Vector(cv(6, j, .02)), (Vector(cv(6, j, .02)) - Vector((.27, 1.18, 0)))
        ang = atan2(q.y, q.z)
        with at(p.x, p.y, p.z, rx=-ang):
            with at(rx=pi / 2):
                lathe('LEATHER', [(-.018, .041), (.018, .041)], 6, caps=(0, 0))
    tube('GOLD', [cv(1, j, .006) for j in range(na + 1)], .009, 4)
    for j in (0, na):
        tube('CLOTH', [cv(i, j, .004) for i in range(7)], .013, 4)
        s = 1 if j == 0 else -1
        for i in (1, 3, 5):
            p = cv(i, j, .012)
            tube('ROPE', [p, (st[i], .93, s * .545)], .008, 3, ends=0)
    for s in (1, -1):
        with at(-.42, 1.45, s * .562, ry=0 if s > 0 else pi, rx=-.34):
            ext('CLOTH', [(.155 * sin(i * tau / 12), .155 * cos(i * tau / 12)) for i in range(12)], -.03, .012)
            moon(0, 0, .02, .105, -.35 * s, .016, 'GOLD', 6)
            with at(.03, .035, .012):
                ext('GOLD', star(.036), 0, .008)
    # Cargo
    crate(.52, .596, .19, .36, .34, .36, .06, 'IRON', 'GOLD')
    crate(.44, .596, -.22, .40, .44, .38, -.05)
    crate(.50, .938, .15, .25, .21, .25, .35, 'LEATHER', plain=True)
    crate(-.12, .596, .16, .44, .42, .44, .02, plain=True)
    crate(-.72, .596, .10, .46, .44, .50, -.04, 'LEATHER', plain=True)
    # Rope coil on the flank
    with at(-.055, .80, .578, rx=pi / 2 - .1):
        for k, (q, h) in enumerate(((.105, 0), (.092, .024))):
            with at(0, h, 0, ry=k):
                hoop('ROPE', q, .019, 9, 4)
    bx('LEATHER', -.055, .905, .585, .035, .07, .075, .008)
    # Bedroll across the front board
    with at(front - .055, .963, 0, rx=pi / 2):
        lathe('CLOTH', [(-.40, .07), (-.385, .092), (.385, .092), (.40, .07)], 10)
        for v in (-.40, .40):
            lathe('LINING', [(v, .066), (v + (.008 if v > 0 else -.008), .05)], 8)
        for v in (-.33, .33):
            lathe('LINING', [(v - .025, .0945), (v + .025, .0945)], 10, caps=(0, 0))
        for v in (-.2, .2):
            lathe('LEATHER', [(v - .017, .099), (v + .017, .099)], 10, caps=(0, 0))
    # Shafts and pull bar
    for z in (-.21, .21):
        tube_wood = [(fx + .03, .365, z), (.92, .40, z * 1.05), (1.18, .56, z * 1.12), (1.36, .74, z * 1.15)]
        tube('OAK', tube_wood, [.030, .028, .025, .022], 6)
    with at(1.36, .745, 0, rx=pi / 2):
        lathe('WOOD', [(-.33, .021), (.33, .021)], 7)
        lathe('LEATHER', [(-.13, .026), (-.11, .031), (.11, .031), (.13, .026)], 7)
    # Front lantern on the bare bow
    x = front - .04
    tube('IRON', curve([(x, 1.76, 0), (x + .04, 1.865, 0), (x + .15, 1.875, 0), (x + .235, 1.81, 0), (x + .205, 1.75, 0), (x + .165, 1.775, 0)], 2), .012, 5)
    lathe_at('IRON', x, 1.86, 0, [(-.028, .03), (.028, .03)], 6)
    lantern(x + .205, 1.748, 0, .95, .25)
    # Tin pan on the tail stake
    with at(back + .28, .80, .578, rx=pi / 2 - .1):
        lathe('IRON', [(0, .055), (.012, .078), (.035, .085), (.014, .06)], 9, caps=(1, 1))
    tube('IRON', [(back + .28, .87, .60), (back + .28, .985, .575)], .009, 4)
    export('sanctuary_supply_wagon_v4')


_sheet_keys = {}


def batch_quad(m, q):
    """Canvas quads share one smoothing part."""
    key = _sheet_keys.setdefault((id(batch), 'canvas' + m), next(serial))
    batch.append((key, m, [M[-1] @ Vector(p) for p in q], [(p[0], p[1]) for p in q], 75))


ASSETS = dict(well=well, notice_board=notice_board, potion_rack=potion_rack, wood_bench=bench, signpost=signpost, supply_wagon=wagon)


# ---------------------------------------------------------------- proof renders
def studio(samples=16):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made.clear()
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
        if any(d.use for d in prefs.devices):
            sc.cycles.device = 'GPU'
            sc.cycles.denoiser = 'OPTIX'
    except TypeError:
        pass
    print('RENDER device', sc.cycles.device, prefs.compute_device_type, sc.cycles.denoiser)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = 'AgX'
    try:
        sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value = (.20, .24, .62, 1)
    bg.inputs[1].default_value = .55
    # A little bloom, as the game has. Blender 5 keeps the compositor in a node group.
    nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    src, glare, dst = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.8), ('Strength', .22), ('Size', .45)):
        try:
            glare.inputs[k].default_value = v
        except (KeyError, TypeError) as err:
            print('glare', k, err)
    nt.links.new(src.outputs['Image'], glare.inputs['Image'])
    nt.links.new(glare.outputs[0], dst.inputs[0])
    sc.compositing_node_group = nt
    return sc


def place(stem, x=0, y=0, z=0, yaw=0.0):
    """Bring an exported GLB back in, so the picture proves the file and not the scene."""
    bpy.ops.import_scene.gltf(filepath=str(OUT / f'sanctuary_{stem}_v4.glb'))
    mat = Matrix.Translation(bc((x, y, z))) @ Matrix.Rotation(yaw, 4, 'Z')
    for o in list(bpy.context.selected_objects):
        if not o.parent:
            o.matrix_world = mat @ o.matrix_world


def lamp(pos, power, col, size=1.0, target=None):
    d = bpy.data.lights.new('Studio', 'AREA' if target else 'POINT')
    d.energy, d.color = power, col
    if target:
        d.shape, d.size = 'DISK', size
    else:
        d.shadow_soft_size = size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    if target:
        o.rotation_euler = (Vector(bc(target)) - o.location).to_track_quat('-Z', 'Y').to_euler()


def shoot(sc, path, eye, target, lens, w, h):
    d = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.location = bc(eye)
    cam.rotation_euler = (Vector(bc(target)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    d.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


WARM, COOL = (1, .72, .42), (.36, .55, 1)


def stage_material(name, rgb, rough=.8):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb, 1)
    p.inputs['Roughness'].default_value = rough
    return m


def slab(m, lo, hi):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.location = bc([(a + b) / 2 for a, b in zip(lo, hi)])
    o.scale = (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])
    o.data.materials.append(m)


# stem, x, z, yaw, lantern position in the prop's own space
BACK_ROW = [('signpost', -3.15, 0, .12, (.285, 2.2, 0)), ('well', -.55, 0, -.52, None), ('notice_board', 2.75, 0, -.20, (.9, 1.5, 0))]
FRONT_ROW = [('potion_rack', -3.25, 0, .24, None), ('wood_bench', -.75, .15, .22, None), ('supply_wagon', 2.55, .1, -.50, (1.0, 1.42, 0))]


def sheet():
    sc = studio(16)
    floor = stage_material('Stage', (.028, .032, .115))
    riser = stage_material('Riser', (.036, .036, .14))
    top, step = 2.30, -1.45
    slab(floor, (-40, -.2, step), (40, 0, 20))
    slab(riser, (-40, -.2, -5), (40, top, step))
    slab(floor, (-40, -.2, -5.4), (40, 30, -5))
    for row, y, dz in ((BACK_ROW, top, step - 1.35), (FRONT_ROW, 0, 0)):
        for stem, x, z, yaw, glow in row:
            place(stem, x, y, z + dz, yaw)
            if glow:
                g = Matrix.Rotation(yaw, 3, 'Y') @ Vector(glow)
                lamp((x + g.x + .05, y + g.y, z + dz + g.z + .28), 9, WARM, .12)
    lamp((-7, 8.5, 9), 1150, (1, .80, .58), 3.2, (0, 2, -1))
    lamp((8, 6, 7), 330, (.55, .62, 1), 5, (0, 2, -1))
    lamp((6.5, 8, -4.2), 620, COOL, 2.5, (0, 2.5, -1.5))
    lamp((-7.5, 7.5, -4.2), 520, COOL, 2.5, (-1, 2.5, -1.5))
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    shoot(sc, SHEET, (0, 4.6, 15.5), (0, 2.47, -1.2), 61, 1600, 900)


VIEWS = dict(well=(2.2, 5.6), notice_board=(1.35, 4.2), potion_rack=(1.1, 3.9), wood_bench=(.55, 3.3), signpost=(1.45, 4.6), supply_wagon=(.95, 5.0))


def close(folder, names=None):
    """Large working views for inspection, front quarter and rear quarter."""
    for stem in names or ASSETS:
        mid, dist = VIEWS[stem]
        for tag, a in (('a', .5), ('b', pi + .6)):
            sc = studio(16)
            slab(stage_material('Stage', (.05, .055, .16)), (-20, -.2, -20), (20, 0, 20))
            place(stem)
            key = lambda r, t: (r * sin(a + t), r * cos(a + t))
            for r, h, t, p, c, s in ((6, 5.5, -.7, 420, (1, .82, .62), 2.5), (6, 4, .9, 130, (.6, .66, 1), 3), (5, 5, 2.7, 330, COOL, 2)):
                x, z = key(r, t)
                lamp((x, h, z), p, c, s, (0, mid, 0))
            x, z = key(dist, 0)
            shoot(sc, Path(folder) / f'{stem}_{tag}.png', (x, mid + dist * .30, z), (0, mid * .97, 0), 38, 1000, 900)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['all']
    if args[0] in ('all', 'build'):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for name, fn in ASSETS.items():
            rng.seed('sanctuary ' + name)
            fn()
    if args[0] in ('all', 'sheet'):
        sheet()
    if args[0] == 'close':
        close(args[1], args[2].split(',') if len(args) > 2 else None)
    print('PACK DONE')
