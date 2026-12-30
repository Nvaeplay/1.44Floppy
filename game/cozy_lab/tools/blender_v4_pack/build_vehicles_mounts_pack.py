"""Caravans, skiffs, pack mounts and brooms (v4 pack). Builds five GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_vehicles_mounts_pack.py -- [build] [sheet] [close=DIR] [caravan skiff mule sled rack]

With no words after `--` it builds everything and renders the sheet. `close=DIR` saves review
plates. Coordinates are Godot metres, Y up. Vehicles are drawn nose to +X and turned on export
so that the finished models travel along +Z; the broom rack faces +Z. Only finish() changes axes.
"""
import bpy, bmesh, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, radians, atan2, degrees
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/vehicles_mounts'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_25_vehicles_mounts.png'
BUDGET = (1000, 5500)

# name: texture, colour, metal, rough, emission, metres per tile across and along the grain
PAINT = {
    'Walnut':     ('timber', 'ffffff', 0, .62, 0, .34, 1.5),
    'Planks':     ('planks', 'ffffff', 0, .70, 0, .95, .95),
    'IndigoPaint': ('paint', 'ffffff', .05, .48, 0, 1.0, 1.0),
    'Shingle':    ('shingle', 'ffffff', .06, .50, 0, 1, 1),
    'Porphyry':   ('stone', 'ffffff', 0, .80, 0, 1.2, 1.2),
    'Wrought':    (None, '333c52', .70, .40, 0, 1, 1),
    'Orichalcum': (None, 'ffb335', .68, .33, .22, 1, 1),
    'OldBrass':   (None, 'b8762c', .72, .38, .06, 1, 1),
    'Ink':        (None, '17122e', .05, .60, 0, 1, 1),
    'Runelight':  (None, '2fd8ff', .12, .25, 1.8, 1, 1),
    'CyanSilk':   (None, '1fc4ea', 0, .45, .35, 1, 1),
    'IndigoCloth': (None, '3340a8', 0, .85, 0, 1, 1),
    'NightCloth': (None, '1c2263', 0, .88, 0, 1, 1),
    'Wine':       (None, 'a81c40', 0, .80, 0, 1, 1),
    'Leather':    (None, '96502f', 0, .58, 0, 1, 1),
    'LeatherDark': (None, '532a2b', 0, .62, 0, 1, 1),
    'Hemp':       (None, 'd3a868', 0, .92, 0, 1, 1),
    'Straw':      (None, 'e0a94c', 0, .85, 0, 1, 1),
    'StrawDeep':  (None, 'a66a30', 0, .88, 0, 1, 1),
    'Briar':      (None, '6a4152', 0, .85, 0, 1, 1),
    'BriarDeep':  (None, '40283f', 0, .90, 0, 1, 1),
    'Pearl':      (None, 'e9def5', .10, .35, 0, 1, 1),
    'Hair':       (None, '2f2342', 0, .80, 0, 1, 1),
    'Jade':       (None, '2b9a86', 0, .70, 0, 1, 1),
    'Coat':       ('coat', 'ffffff', 0, .82, 0, 1, 1),
    'Honey':      ('honey', 'ffffff', 0, .30, 1.9, 1, 1),
    'Aetherite':  ('aether', 'ffffff', .05, .16, .80, 1, 1),
    'Amethyst':   ('amethyst', 'ffffff', .05, .16, .60, 1, 1),
}
(WAL, PLK, PNT, SHG, POR, IRON, GOLD, BRASS, INK, RUNE, SILK, CLOTH, NIGHT, WINE, LEA, LEAD, HEMP, STRAW, STRAWD,
 BRI, BRID, PEARL, HAIR, JADE, COAT, HONEY, AETH, AMET) = PAINT

RAMPS = {   # U runs dark to bright, or shadow to pale for the coat
    'honey':    ['c2410a', 'f07a12', 'ffa42c', 'ffcf6e'],
    'aether':   ['062f5c', '0873a8', '18bde6', '86f0ff'],
    'amethyst': ['2a0d62', '5f24bc', '9a50f5', 'd49cff'],
    'coat':     ['3b2b45', '6d5468', '9b7d88', 'f0ddc9'],
}

rng = random.Random(25)
mats, parts, counts = {}, {}, {}
XF = [Matrix.Identity(4)]
GROUP = ['Body']


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def rgb(h):
    return np.array([v / 255 for v in bytes.fromhex(h)], dtype='f')


def linear(h):
    return [float(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in rgb(h)] + [1]


# ---------------------------------------------------------------- materials

def province(name):
    """A province albedo at half size, as rows from the bottom up."""
    im = bpy.data.images.load(str(TEX / f'p_{name}.png'), check_existing=True)
    w, h = im.size
    px = np.array(im.pixels[:], dtype='f').reshape(h, w, 4)[:, :, :3]
    return px.reshape(h // 2, 2, w // 2, 2, 3).mean((1, 3))


def bitmap(name, px, data=False):
    h, w, _ = px.shape
    im = bpy.data.images.new(name, w, h, alpha=False)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.dstack([np.clip(px, 0, 1), np.ones((h, w))]).astype('f').ravel())
    im.pack()
    return im


def ramp(t, stops):
    cols = np.array([rgb(s) for s in stops])
    at_ = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(t, at_, cols[:, k]) for k in range(3)], axis=-1)


def texture(kind):
    """Albedo and relief images for one material family."""
    if kind in RAMPS:
        t = np.tile(np.linspace(0, 1, 64), (8, 1))
        return bitmap(kind, ramp(t, RAMPS[kind])), None
    if kind == 'timber':        # one clean board, mirrored so that it tiles
        px = province('plank_wood')[42:250, 131:165]
        px = np.concatenate([px, px[:, ::-1]], 1)
        px = np.concatenate([px, px[::-1]], 0)
        row = np.linspace(0, len(px) - 1, 256).astype(int)
        col = np.linspace(0, px.shape[1] - 1, 64).astype(int)
        px = np.clip(px[row][:, col] * np.array([1.72, 1.38, 1.12]), 0, 1)
    elif kind == 'planks':
        px = np.clip(province('plank_wood') * np.array([1.6, 1.32, 1.15]), 0, 1)
    elif kind == 'paint':
        lum = province('plank_wood').mean(2)
        px = ramp(np.clip((lum - .06) / .40, 0, 1), ['0b0f33', '222b80', '3946ab', '6170d8'])
    elif kind == 'shingle':
        px = np.clip(province('slate_roof') * np.array([.98, 1.08, 1.22]), 0, 1)
    elif kind == 'stone':
        px = province('amethyst_stone')
    e = px.mean(2) ** .55
    n = np.stack([*(1.5 * (np.roll(e, 1, k) - np.roll(e, -1, k)) for k in (1, 0)), np.ones_like(e)], axis=2)
    n = .5 + .5 * n / np.linalg.norm(n, axis=2)[:, :, None]
    return bitmap(kind, px), bitmap(kind + '_relief', n, True)


def paint():
    mats.clear()
    for name, (tex, color, metal, rough, emit, _, _) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
        n, link = m.node_tree.nodes, m.node_tree.links.new
        p = next(v for v in n if v.type == 'BSDF_PRINCIPLED')
        p.inputs['Base Color'].default_value = linear(color)
        p.inputs['Roughness'].default_value = rough
        p.inputs['Metallic'].default_value = metal
        p.inputs['Emission Strength'].default_value = emit
        if emit:
            p.inputs['Emission Color'].default_value = linear(color)
        if tex:
            albedo, relief = texture(tex)
            a = n.new('ShaderNodeTexImage')
            a.image = albedo
            link(a.outputs[0], p.inputs['Base Color'])
            if emit:
                link(a.outputs[0], p.inputs['Emission Color'])
            if relief:
                t = n.new('ShaderNodeTexImage')
                t.image = relief
                nm = n.new('ShaderNodeNormalMap')
                link(t.outputs[0], nm.inputs['Color'])
                link(nm.outputs[0], p.inputs['Normal'])
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Everything built inside is moved. Degrees, applied Z, X, then Y. `s` may be a 3-tuple."""
    m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
         @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z'))
    m = m @ Matrix.Diagonal((*(s if isinstance(s, tuple) else (s, s, s)), 1))
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def part(name):
    GROUP[0] = name


def emit(verts, faces, fmats, uvs=None, grain=1, crease=48, out=None, hide=()):
    """Add one shell. Closed shells turn themselves outward; open ones follow `out` with face 0."""
    local = [Vector(v) for v in verts]
    world = [XF[-1] @ v for v in local]
    if out is None:
        vol = sum(world[f[0]].dot(world[f[i]].cross(world[f[i + 1]])) for f in faces for i in range(1, len(f) - 1))
        flip = vol < 0
    else:
        f = faces[0]
        o = (XF[-1].to_3x3() @ Vector(out))
        n = sum(((world[f[i]] - world[f[0]]).cross(world[f[i + 1]] - world[f[0]]) for i in range(1, len(f) - 1)), Vector())
        flip = n.dot(o) < 0
    shift = (rng.random(), rng.random())
    rows = []
    for k, f in enumerate(faces):
        if k in hide or k - len(faces) in hide:      # counted for the winding, never seen
            continue
        m = fmats if isinstance(fmats, str) else fmats[k]
        if uvs and uvs[k]:
            uv = uvs[k]
        else:
            n = sum(((local[f[i]] - local[f[0]]).cross(local[f[i + 1]] - local[f[0]]) for i in range(1, len(f) - 1)), Vector())
            ax = max(range(3), key=lambda i: abs(n[i]))
            u, v = [i for i in range(3) if i != ax]
            if grain == u:
                u, v = v, u
            uv = [(local[i][u] / PAINT[m][5] + shift[0], local[i][v] / PAINT[m][6] + shift[1]) for i in f]
        f, uv = list(f), list(uv)
        rows.append((m, f[::-1] if flip else f, uv[::-1] if flip else uv))
    parts.setdefault(GROUP[0], []).append((world, rows, crease))


def loft(m, rings, cap=True, loop=False, tone=None, crease=48, capm=None, hide=()):
    """Skin a run of equal rings. `m` may be a function of the side number, `tone(k, j)` a ramp value."""
    n, L = len(rings[0]), len(rings)
    verts = [Vector(p) for r in rings for p in r]
    pick = m if callable(m) else lambda j: m
    mid = [sum((Vector(p) for p in r), Vector()) / n for r in rings]
    run, girth = [0], [0]
    for k in range(1, L + 1):
        run.append(run[-1] + (mid[k % L] - mid[k - 1]).length)
    big = max(rings, key=lambda r: (Vector(r[0]) - Vector(r[n // 2])).length)
    for j in range(1, n + 1):
        girth.append(girth[-1] + (Vector(big[j % n]) - Vector(big[j - 1])).length)
    a, b = rng.random(), rng.random()
    faces, fm, uvs = [], [], []
    for k in range(L if loop else L - 1):
        for j in range(n):
            q = [(k, j), (k, j + 1), (k + 1, j + 1), (k + 1, j)]
            idx = [(kk % L) * n + jj % n for kk, jj in q]
            mm = pick(j)
            if tone:
                uv = [(tone(kk % L, jj % n), .5) for kk, jj in q]
            else:
                uv = [(girth[jj] / PAINT[mm][5] + a, run[kk] / PAINT[mm][6] + b) for kk, jj in q]
            faces.append(idx); fm.append(mm); uvs.append(uv)
    if cap and not loop:
        for k, idx in ((0, list(range(n))[::-1]), (L - 1, [(L - 1) * n + j for j in range(n)])):
            faces.append(idx)
            fm.append(capm or pick(0))
            uvs.append([(tone(k, i % n), .5) for i in idx] if tone else None)
    emit(verts, faces, fm, uvs, crease=crease, hide=hide)


def cull():
    """Drop every face that no eye above ground could see: buried caps, backs, soles."""
    verts, polys = [], []
    for prims in parts.values():
        for world, rows, _ in prims:
            k = len(verts)
            verts += world
            polys += [[k + i for i in f] for _, f, _ in rows]
    tree = BVHTree.FromPolygons(verts, polys)
    golden = pi * (3 - 5 ** .5)
    dome = [(((1 - ((i + .5) / 40) ** 2) ** .5) * cos(i * golden), ((1 - ((i + .5) / 40) ** 2) ** .5) * sin(i * golden), (i + .5) / 40) for i in range(40)]
    def seen(pts):
        n = sum(((pts[i] - pts[0]).cross(pts[i + 1] - pts[0]) for i in range(1, len(pts) - 1)), Vector())
        if n.length < 1e-10:
            return False
        n.normalize()
        u = n.orthogonal().normalized()
        w = n.cross(u)
        c = sum(pts, Vector()) / len(pts)
        spots = [c]
        for a, b in zip(pts, pts[1:] + pts[:1]):
            spots += [c.lerp(a, .5), c.lerp(a, .93), c.lerp(a.lerp(b, .5), .9)]
        for p in spots:
            p = p + n * 8e-4
            for x, y, z in dome:
                d = u * x + w * y + n * z
                if d.y < 0 and p.y / -d.y < .8:
                    continue
                if tree.ray_cast(p, d)[0] is None:
                    return True
        return False
    lost = 0
    for prims in parts.values():
        for world, rows, _ in prims:
            keep = [r for r in rows if seen([world[i] for i in r[1]])]
            lost += sum(len(r[1]) - 2 for r in rows) - sum(len(r[1]) - 2 for r in keep)
            rows[:] = keep
    return lost


def finish():
    objs = []
    for key, prims in parts.items():
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new('UVMap')
        slots, limit = [], {}
        for world, rows, crease in prims:
            weld, vs = {}, []
            for p in world:
                k = tuple(round(c, 5) for c in p)
                if k not in weld:
                    weld[k] = bm.verts.new(bc(p))
                vs.append(weld[k])
            for m, f, uv in rows:
                loop = [(vs[i], c) for i, c in zip(f, uv)]
                loop = [q for i, q in enumerate(loop) if q[0] is not loop[i - 1][0]]
                if len({q[0] for q in loop}) < max(3, len(loop)):
                    continue
                bf = bm.faces.new([q[0] for q in loop])
                if m not in slots:
                    slots.append(m)
                bf.material_index = slots.index(m)
                bf.smooth = True
                limit[bf] = radians(crease)
                for l, q in zip(bf.loops, loop):
                    l[uvl].uv = q[1]
        bm.normal_update()
        for e in bm.edges:
            if len(e.link_faces) == 2:
                e.smooth = e.calc_face_angle(pi) < limit[e.link_faces[0]]
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        for v in [v for v in bm.verts if not v.link_faces]:
            bm.verts.remove(v)
        me = bpy.data.meshes.new(key)
        bm.to_mesh(me)
        bm.free()
        for s in slots:
            me.materials.append(mats[s])
        assert not me.validate(verbose=True), key
        o = bpy.data.objects.new(key, me)
        bpy.context.collection.objects.link(o)
        w = o.modifiers.new('Weighted', 'WEIGHTED_NORMAL')
        w.keep_sharp = True
        objs.append(o)
    parts.clear()
    return objs


def export(name):
    lost = cull()
    objs = finish()
    tris = {}
    lo, hi = Vector([9e9] * 3), Vector([-9e9] * 3)
    for o in objs:
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
        for v in o.data.vertices:
            p = (v.co.x, v.co.z, -v.co.y)
            lo, hi = Vector(map(min, lo, p)), Vector(map(max, hi, p))
    n = sum(tris.values())
    print(f'BUILT {name} {n} tris', tris, 'culled', lost, 'size', [round(v, 2) for v in hi - lo], 'min', [round(v, 3) for v in lo])
    if not BUDGET[0] <= n <= BUDGET[1]:
        raise ValueError(f'{name}: {n} tris outside {BUDGET}')
    counts[name] = n
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_image_format='JPEG', export_image_quality=88)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- outlines, in local XY

def area(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2


def inset(poly, d):
    s = 1 if area(poly) > 0 else -1
    out = []
    for i, (x, y) in enumerate(poly):
        (ax, ay), (bx, by) = poly[i - 1], poly[(i + 1) % len(poly)]
        u, v = Vector((x - ax, y - ay)).normalized(), Vector((bx - x, by - y)).normalized()
        n1, n2 = Vector((-u.y, u.x)) * s, Vector((-v.y, v.x)) * s
        k = d / max(.35, 1 + n1.dot(n2))
        out.append((x + (n1.x + n2.x) * k, y + (n1.y + n2.y) * k))
    return out


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def disc(r, n=16, x=0, y=0, turn=0):
    return [(x + r * cos(i * tau / n + turn), y + r * sin(i * tau / n + turn)) for i in range(n)]


def arch(w, y0, spring, rise, n=8):
    return [(-w / 2, y0), (w / 2, y0)] + [(w / 2 * cos(pi * i / n), spring + rise * sin(pi * i / n)) for i in range(n + 1)]


def star(r, k=5, waist=.45, turn=pi / 2):
    return [(r * (waist if i % 2 else 1) * cos(turn + i * pi / k), r * (waist if i % 2 else 1) * sin(turn + i * pi / k)) for i in range(2 * k)]


def moon(r, n=8, sweep=2.30, bite=.80, shift=.36):
    """Crescent, horns toward +Y."""
    a = [(r * sin(t), -r * cos(t)) for t in (sweep * (2 * i / n - 1) for i in range(n + 1))]
    lim = atan2(a[-1][0], -(a[-1][1] - shift * r))
    b = [(bite * r * sin(t), shift * r - bite * r * cos(t)) for t in (lim * (1 - 2 * i / n) for i in range(1, n))]
    return a + b


def spline(pts, n=4, loop=False):
    P = [Vector(p) for p in pts]
    L = len(P)
    out = []
    for i in range(L if loop else L - 1):
        g = (lambda k: P[k % L]) if loop else (lambda k: P[max(0, min(L - 1, k))])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for j in range(n):
            t = j / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if loop else out + [P[-1]]


# ---------------------------------------------------------------- solids

def prism(m, poly, z0, z1, bev=0, edge=None, grain=1, back=False):
    """Outline given thickness along Z, front rim chamfered in `edge` (both rims with `back`)."""
    if area(poly) < 0:
        poly = poly[::-1]
    lift = lambda p, z: [(x, y, z) for x, y in p]
    rings = [lift(poly, z0), lift(poly, z1)]
    if bev:
        rings = ([lift(inset(poly, bev), z0), lift(poly, z0 + bev)] if back else [lift(poly, z0)]) + [lift(poly, z1 - bev), lift(inset(poly, bev), z1)]
    n, L = len(poly), len(rings)
    verts = [p for r in rings for p in r]
    faces, fm = [], []
    for k in range(L - 1):
        for j in range(n):
            faces.append([k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j])
            fm.append(edge if edge and bev and (k == L - 2 or (back and k == 0)) else m)
    faces += [list(range(n))[::-1], [(L - 1) * n + j for j in range(n)]]
    fm += [m, m]
    emit(verts, faces, fm, grain=grain, hide=() if back or z1 - z0 > .06 else (-2,))


def box(m, x, y, z, w, h, d, b=0, edge=None):
    """Centred box, grain along its longest side, every edge chamfered by b."""
    hx, hy, hz = w / 2, h / 2, d / 2
    if sorted((w, h, d))[1] < .17 and not (edge and max(w, h, d) > .6):
        b = 0           # a chamfer nobody would see
    grain = max(range(3), key=lambda i: (w, h, d)[i])
    if not b:
        v = [(x + sx * hx, y + sy * hy, z + sz * hz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        emit(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, grain=grain)
        return
    H = (hx, hy, hz)
    O = (x, y, z)
    verts, index = [], {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                s = (sx, sy, sz)
                for ax in range(3):
                    index[s, ax] = len(verts)
                    verts.append(tuple(O[k] + s[k] * (H[k] - (0 if k == ax else b)) for k in range(3)))
    faces, fm = [], []
    def add(f, mm):
        c = sum((Vector(verts[i]) for i in f), Vector()) / len(f) - Vector(O)
        n = (Vector(verts[f[1]]) - Vector(verts[f[0]])).cross(Vector(verts[f[2]]) - Vector(verts[f[0]]))
        faces.append(f if n.dot(c) > 0 else f[::-1])
        fm.append(mm)
    for ax in range(3):
        i, j = (ax + 1) % 3, (ax + 2) % 3
        def key(a, p, q):
            s = [0, 0, 0]
            s[ax], s[i], s[j] = a, p, q
            return tuple(s)
        for a in (-1, 1):
            add([index[key(a, p, q), ax] for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))], m)
        for p in (-1, 1):
            for q in (-1, 1):
                add([index[key(-1, p, q), i], index[key(1, p, q), i], index[key(1, p, q), j], index[key(-1, p, q), j]], edge or m)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                add([index[(sx, sy, sz), a] for a in range(3)], edge or m)
    emit(verts, faces, fm, grain=grain)


def tube(m, path, r, n=6, turn=0, hint=(0, 1, 0), flat=1, loop=False, tone=None, cap=True, crease=80, capm=None, hide=()):
    """Sweep a round section along a path. `flat` squashes it across the hint."""
    P = [Vector(p) for p in path]
    L = len(P)
    R = list(r) if isinstance(r, (list, tuple)) else [r] * L
    F = list(flat) if isinstance(flat, (list, tuple)) else [flat] * L
    u, rings = Vector(hint), []
    for i in range(L):
        t = ((P[(i + 1) % L] - P[i - 1]) if loop else (P[min(i + 1, L - 1)] - P[max(i - 1, 0)])).normalized()
        v = u - t * u.dot(t)
        if v.length < 1e-3:
            v = t.orthogonal()
        u = v.normalized()
        w = t.cross(u)
        rings.append([P[i] + R[i] * (u * cos(a) + w * sin(a) * F[i]) for a in (turn + tau * j / n for j in range(n))])
    loft(m, rings, cap, loop, tone, crease, capm, hide)


def beam(m, a, b, w, h=None, hint=(0, 1, 0), taper=1, ends=True):
    """Square timber from a to b."""
    h = h or w
    tube(m, [a, b], [h * .7071, h * .7071 * taper], 4, pi / 4, hint, w / h, crease=40, hide=() if ends else (-1, -2))


def lathe(m, prof, n=10, tone=None, crease=48, turn=0):
    """(radius, y) profile spun about local Y."""
    loft(m, [[(r * sin(a), y, r * cos(a)) for a in (turn + tau * j / n for j in range(n))] for r, y in prof], tone=tone, crease=crease)


def hoop(m, R, r, N=16, n=6, flat=1):
    """Torus about local Y."""
    tube(m, [(R * sin(tau * i / N), 0, R * cos(tau * i / N)) for i in range(N)], r, n, loop=True, flat=flat)


def frame(m, poly, w, z0, z1):
    """A moulding that follows an outline, w wide, growing outward."""
    if area(poly) < 0:
        poly = poly[::-1]
    big = inset(poly, -w)
    loft(m, [[(*a, z0), (*b, z0), (*b, z1), (*a, z1)] for a, b in zip(poly, big)], loop=True, hide=range(0, 4 * len(poly), 4))


def pane(poly, z, hot=.95, cool=.30, m=HONEY):
    """Lit glass, brightest at its heart, facing +Z."""
    if area(poly) < 0:
        poly = poly[::-1]
    cx, cy = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
    verts = [(cx, cy, z)] + [(x, y, z) for x, y in poly]
    n = len(poly)
    emit(verts, [(0, i + 1, (i + 1) % n + 1) for i in range(n)], m, [[(hot, .5), (cool, .5), (cool, .5)]] * n, out=(0, 0, 1))


def gem(m, a, b, r, n=6, tip=.24, tail=.10, low=.12, high=.62, off=.25, bevel=None, blunt=.10):
    """Faceted crystal from a to b with bright bevelled edges. Returns its world vertices' rings."""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    u = (Vector((0, 1, 0)) if abs(t.y) < .9 else Vector((1, 0, 0)))
    u = (u - t * u.dot(t)).normalized()
    w = t.cross(u)
    L = (b - a).length
    small = r < .07
    bevel = bevel or .075
    cor = [(tau * (j + rng.uniform(-.10, .10)) / n, rng.uniform(.88, 1.06)) for j in range(n)]
    pts = []
    for j in range(n):
        A, B, C = [Vector((q[1] * cos(q[0]), q[1] * sin(q[0]))) for q in (cor[j - 1], cor[j], cor[(j + 1) % n])]
        pts += [B] if small else [B.lerp(A, bevel), B.lerp(C, bevel)]
    shade = [rng.uniform(0, 1) for _ in range(n)]
    drift = Vector((rng.uniform(-off, off), rng.uniform(-off, off))) * r
    stations = [(0, r * (1 - tail * 2.4), 0), (tail, r, 0), (1 - tip, r * .94, 0), (1, r * blunt, 1)]
    glow = [0, .12, .45, 1]
    if small:
        del stations[1], glow[1]
    rings = []
    for s, rad, d in stations:
        c = a + t * (L * s) + (u * drift.x + w * drift.y) * d
        rings.append([c + (u * p.x + w * p.y) * rad for p in pts])
    N, K = len(pts), len(stations) - 1
    faces, uvs = [], []
    for k in range(K):
        for j in range(N):
            faces.append([k * N + j, k * N + (j + 1) % N, (k + 1) * N + (j + 1) % N, (k + 1) * N + j])
            if j % 2 == 0 and not small:
                val = [.68 + .26 * glow[k], .68 + .26 * glow[k + 1]]
            else:
                f = low + (high - low) * shade[j if small else j // 2]
                val = [min(.92, f + .30 * glow[k]), min(.92, f + .30 * glow[k + 1])]
            uvs.append([(val[0], .5), (val[0], .5), (val[1], .5), (val[1], .5)])
    faces += [list(range(N))[::-1], [K * N + j for j in range(N)]]
    uvs += [[(low * .6, .5)] * N, [(.98, .5)] * N]
    emit([p for q in rings for p in q], faces, m, uvs, crease=12, hide=(-2,) if small else ())
    return [[XF[-1] @ p for p in q] for q in rings]


def boulder(m, x, y, z, rx, ry, rz, n=7):
    rows = [(0, .92), (.35, 1.0), (.75, .72), (1, .34)]
    rings = []
    turn = rng.random() * tau
    for h, s in rows:
        rings.append([(x + rx * s * rng.uniform(.82, 1.08) * cos(turn + tau * j / n), y + ry * (h + (rng.uniform(-.06, .06) if 0 < h < 1 else 0)),
                       z + rz * s * rng.uniform(.82, 1.08) * sin(turn + tau * j / n)) for j in range(n)])
    loft(m, rings, crease=20)


def lantern(h=.32, n=6):
    """Hangs from the origin, h metres down."""
    with at(0, -h, 0, s=h):
        lathe(IRON, [(.10, 0), (.26, .08), (.24, .16)], n)
        lathe(HONEY, [(.17, .15), (.22, .40), (.21, .62)], n, tone=lambda k, j: (.55, .98, .55)[k])
        for j in range(n):
            a = tau * j / n
            tube(IRON, [(.20 * sin(a), .14, .20 * cos(a)), (.245 * sin(a), .64, .245 * cos(a))], .022, 3, hide=(-1, -2))
        lathe(GOLD, [(.29, .61), (.29, .66)], n)
        lathe(IRON, [(.31, .66), (.13, .82), (.045, .90)], n)
        beam(IRON, (0, .88, 0), (0, 1, 0), .035)


def coil(m, R, r, turns, lift, N=14, n=5, wob=.02):
    path = []
    for i in range(int(N * turns) + 1):
        a = tau * i / N
        rr = R + wob * sin(a * 2.7)
        path.append((rr * cos(a), r + lift * i / N, rr * sin(a)))
    tube(m, path, r, n)


# ---------------------------------------------------------------- 1. wizard caravan

HALF = 1.62         # roof half length


def roof(t, x, off=0):
    """Barrel vault with a sway back; t runs -1..1 from eave to eave."""
    def raw(t):
        a = t * radians(80)
        kick = .07 * max(0, abs(t) - .8) / .2
        c = cos(radians(80))
        return Vector((x, 1.84 + .64 * (cos(a) - c) / (1 - c) + .10 * (x / HALF) ** 2 + kick * .5, (1.0 * sin(a) / sin(radians(80))) + (kick if t > 0 else -kick)))
    p = raw(t)
    if off:
        d = raw(t + .01) - raw(t - .01)
        p = p + Vector((0, d.z, -d.y)).normalized() * off
    return p


def wheel(R, spokes=8, N=15, w=.045):
    """Spoked wheel about local Z, centred on the origin."""
    ro, rm, ri = R, R - .035, R - .115
    section = ((ri, -w), (ro, -w), (ro, w), (rm, w), (ri, w))     # the plain face looks at the wagon
    loft(lambda j: IRON if j in (1, 2) else PNT, [[(r * cos(a), r * sin(a), z) for r, z in section] for a in (tau * i / N for i in range(N))], loop=True)
    for i in range(spokes):
        a = tau * (i + .5) / spokes
        beam(GOLD if i % 2 else WAL, (.06 * cos(a), .06 * sin(a), 0), ((R - .09) * cos(a), (R - .09) * sin(a), 0), .05, .05, (0, 0, 1), .72, False)
    with at(rx=90):
        lathe(GOLD, [(.095, -.06), (.10, .04), (.055, .09), (.045, .14)], 7)


def caravan_side():
    """Local frame: Y up the leaning wall, Z out of it."""
    top = 1.15
    for x in (-1.31, -.71, .71, 1.31):
        box(WAL, x, top / 2, .02, .085, top, .07, .012)
    box(GOLD, 0, .025, .03, 2.74, .05, .08, .012)
    box(WAL, 0, .405, .05, 2.76, .07, .12, .015)
    box(GOLD, 0, .452, .05, 2.76, .025, .14)
    box(GOLD, 0, top - .03, .03, 2.74, .045, .08, .01)
    for x in (-1.01, 0, 1.01):          # painted lozenges below the ledge
        with at(x, .215, 0):
            prism(GOLD, [(-.20, 0), (0, -.10), (.20, 0), (0, .10)], 0, .03, .008)
            prism(CLOTH, [(-.12, 0), (0, -.06), (.12, 0), (0, .06)], .02, .036)
    pane_ = arch(.78, .53, .78, .27, 8)
    prism(INK, inset(pane_, -.02), 0, .012)
    pane(pane_, .02)
    frame(GOLD, pane_, .05, 0, .075)
    for x in (-.13, .13):
        box(WAL, x, .775, .035, .026, .49, .03)
    for y, w in ((.68, .78), (.84, .76)):
        box(WAL, 0, y, .036, w, .024, .028)
    for s in (-1, 1):                   # shutters, one hung a little askew
        with at(s * .455, .53, .035, ry=s * 14, rz=-2.5 if s > 0 else 0):
            box(PNT, s * .10, .22, .012, .19, .46, .03, .01, GOLD)
            with at(s * .10, .27, .028):
                prism(GOLD, star(.06, 4, .38), 0, .014)
    box(WAL, 0, .51, .13, .88, .10, .13, .014, GOLD)
    for i in range(5):                  # window box planted with little crystals and leaves
        x = -.32 + .16 * i
        if i % 2 == 0:
            gem(AETH if i % 4 == 0 else AMET, (x, .53, .13), (x + rng.uniform(-.04, .04), .67 + .03 * (i % 3), .16), .040, 5, .4)
        else:
            for k in (-1, 1):
                tube(JADE, [(x, .54, .13), (x + k * .04, .63, .16), (x + k * .10, .61, .20)], [.014, .032, .003], 3, flat=.5, crease=60, hide=(-1, -2))
    with at(-1.01, .80, .0, rz=-62):
        prism(GOLD, moon(.17, 9), 0, .03)
    with at(-.93, .83, 0):
        prism(GOLD, star(.055, 5), 0, .026)
    with at(1.0, .84, 0):
        prism(GOLD, star(.15, 8, .5), 0, .028)
        prism(CLOTH, disc(.055, 8), .02, .036)


def caravan():
    with at(-.15, 0, 0):
        part('Wagon')
        vault = [(-roof(t, 0, -.04).z, roof(t, 0, -.04).y) for t in (.85, .6, .3, 0, -.3, -.6, -.85)]
        with at(ry=90):
            prism(PNT, [(-.74, .72), (.74, .72), (.93, 1.87)] + [(-z, y) for z, y in vault] + [(-.93, 1.87)], -1.35, 1.35)
        lean = degrees(atan2(.19, 1.15))
        for ry in (0, 180):
            with at(ry=ry):
                with at(0, .72, .74, rx=lean):
                    caravan_side()
        # chassis, porch and springs
        for s in (-1, 1):
            beam(WAL, (-1.5, .655, s * .46), (1.72, .655, s * .46), .10, .13)
        box(PLK, 1.53, .725, 0, .44, .05, 1.42, .012, GOLD)
        box(PLK, -1.47, .725, 0, .28, .05, 1.0, .012, GOLD)
        for x, R in ((-.82, .55), (.92, .46)):
            beam(WAL, (x, R, -.84), (x, R, .84), .10, .10)
            for s in (-1, 1):
                tube(IRON, [(x + .34 * k / 3, .62 - .10 * (1 - (k / 3) ** 2), s * .60) for k in (-3, 0, 3)], .035, 4, pi / 4, flat=1.4)
                with at(x, R, s * .915, ry=0 if s > 0 else 180, rz=11 * s):
                    wheel(R, 8)
        # driver's bench and dashboard
        box(WAL, 1.50, 1.05, 0, .30, .05, 1.10, .012, GOLD)
        for s in (-1, 1):
            tube(WAL, [(1.62, .74, s * .48), (1.50, .90, s * .48), (1.60, 1.03, s * .48)], .035, 5)
        with at(1.75, .74, 0, ry=90, rx=12):
            prism(PNT, [(-.62, 0), (.62, 0), (.66, .22), (.36, .28), (0, .36), (-.36, .28), (-.66, .22)], 0, .035, .012, GOLD)
            with at(0, .16, .03):
                prism(GOLD, moon(.09, 8), 0, .02)
        # shafts
        for s in (-1, 1):
            p = spline([(1.45, .58, s * .42), (1.80, .56, s * .43), (2.12, .68, s * .36), (2.28, .78, s * .34)], 2)
            tube(WAL, p, [.045] * 4 + [.040, .034, .030], 5)
            with at(2.30, .785, s * .34):
                lathe(GOLD, [(.045, -.04), (.05, .02), (.02, .05)], 6)
        beam(IRON, (1.82, .55, -.44), (1.82, .55, .44), .04)
        tube(WAL, [(1.98, .60, 0.40), (2.02, .30, .42), (2.05, 0.02, .44)], [.028, .026, .032], 5)
        # rear door
        with at(-1.35, .74, 0, ry=-90):
            d = arch(.62, .02, .92, .31, 8)
            prism(PLK, d, 0, .035)
            frame(GOLD, d, .055, 0, .07)
            box(GOLD, 0, .60, .045, .60, .03, .03)
            w = disc(.15, 12, 0, .90)
            pane(w, .045)
            frame(GOLD, w, .03, .03, .07)
            box(WAL, 0, .90, .056, .022, .30, .02)
            box(WAL, 0, .90, .056, .30, .022, .02)
            with at(0, .33, .035):
                prism(GOLD, star(.12, 8, .45), 0, .022)
            with at(.23, .54, .05, rz=90):
                prism(BRASS, moon(.05, 8), 0, .04)
            for y in (.22, .82):
                box(IRON, -.18, y, .045, .22, .035, .022)
        with at(1.35, .74, 0, ry=90):
            w = arch(.40, .52, .82, .20, 8)
            pane(w, .012)
            frame(GOLD, w, .045, 0, .06)
            box(WAL, 0, .76, .025, .024, .48, .03)
            box(WAL, 0, .74, .026, .40, .024, .028)
        # steps
        for i, (x, y) in enumerate(((-1.66, .52), (-1.86, .33), (-2.05, .14))):
            with at(x, y, 0, ry=(3, -4, 2)[i], rz=(1, -1.5, 1)[i]):
                box(PLK, 0, 0, 0, .23, .05, .66 + .05 * i)
        for s in (-1, 1):
            beam(WAL, (-1.50, .70, s * .29), (-2.10, .06, s * .33), .05, .10)
            box(IRON, -2.10, .035, s * .33, .12, .07, .08, .012)
            tube(IRON, spline([(-1.56, .73, s * .40), (-1.60, 1.12, s * .42), (-1.80, 1.02, s * .43), (-1.98, .62, s * .42), (-2.06, .16, s * .40)], 1), .018, 4, hint=(0, 0, 1))

        part('Roof')
        ts = [-1 + i / 4 for i in range(9)]
        loft(WAL, [[roof(t, x, 0) for t in ts] + [roof(t, x, -.055) for t in ts[::-1]] for x in (-HALF, 0, HALF)])
        rows, cols = 4, 10
        pitch = 2 * HALF / cols
        for side in (-1, 1):
            for r in range(rows):
                t0, t1 = 1.02 - r * .25, 1.02 - (r + 1) * .25 - .07
                n = cols + r % 2
                for c in range(n):
                    x = -HALF + pitch * (c + (.5 if r % 2 == 0 else 0))
                    x0, x1 = max(-HALF, x - pitch * .485), min(HALF, x + pitch * .485)
                    xm, hw = (x0 + x1) / 2, (x1 - x0) / 2
                    lift = .040 + rng.uniform(-.004, .008)
                    rim = [(1, .13), (.46, .0), (-.46, .0), (-1, .13)]
                    front = [roof(side * t1, x0, .008), roof(side * t1, x1, .008)] + [roof(side * (t0 - q), xm + p * hw, lift) for p, q in rim]
                    under = [roof(side * (t0 - q), xm + p * hw, .004) for p, q in rim]
                    faces = [list(range(6))] + [[2 + i + 1, 2 + i, 6 + i, 7 + i] for i in range(3)]
                    cell = (rng.randrange(8) / 8 + .062, rng.randrange(4) / 4 + .055)
                    uv = [[(cell[0] + (q.x - xm) / pitch * .105, cell[1] + abs((side * t0 - tt) / .32) * .10) for q, tt in
                           zip(front, [side * t1] * 2 + [side * (t0 - q) for _, q in rim])]] + [[(cell[0], cell[1] + .012)] * 4] * 3
                    emit(front + under, faces, SHG, uv, out=roof(side * t0, x, 1) - roof(side * t0, x, 0), crease=30)
        for x in (-HALF, HALF):             # gilded barge boards
            s = 1 if x > 0 else -1
            loft(GOLD, [[roof(t, x, .06) + Vector((-.02 * s, 0, 0)), roof(t, x, .06) + Vector((.045 * s, 0, 0)), roof(t, x, -.09) + Vector((.045 * s, 0, 0)),
                         roof(t, x, -.09) + Vector((-.02 * s, 0, 0))] for t in [-1.03 + 2.06 * i / 8 for i in range(9)]])
        tube(WAL, [roof(0, x, .035) for x in (-HALF - .05, -.9, 0, .9, HALF + .05)], .055, 6, crease=40)
        for x in (-HALF, HALF):
            p = roof(0, x, .05)
            with at(x, p.y, 0):
                lathe(GOLD, [(.075, 0), (.03, .06), (.035, .10), (.02, .13)], 6)
                with at(0, .245, 0, ry=90):
                    prism(GOLD, moon(.13, 12), -.018, .018)
        # crooked chimney
        x, z = .62, .52
        tube(BRASS, [(x, 2.02, z), (x, 2.42, z), (x + .015, 2.50, z), (x + .10, 2.60, z + .02), (x + .115, 2.68, z + .02), (x + .07, 2.88, z + .01)], [.088, .085, .082, .078, .076, .072], 8)
        for p, r, tilt in (((x, 2.34, z), .115, 0), ((x + .06, 2.555, z + .01), .10, -40), ((x + .115, 2.69, z + .02), .095, 0)):
            with at(*p, rz=tilt):
                lathe(GOLD, [(r, -.02), (r, .02)], 8)
        with at(x + .062, 2.90, z + .01, rz=9):
            lathe(IRON, [(.05, -.03), (.05, .035)], 6)
            lathe(BRASS, [(.15, .02), (.135, .045), (.03, .13), (.012, .145)], 10)
        # lanterns under the roof ends
        for x, z in ((1.60, .72), (-1.60, -.72)):
            t = .62 if z > 0 else -.62
            p = roof(t, x, -.08)
            tube(IRON, [p, p - Vector((0, .08, 0))], .010, 4)
            with at(p.x, p.y - .07, p.z):
                lantern(.36)


# ---------------------------------------------------------------- 2. aether skiff

def hull(u):
    """Half beam, keel height and sheer height at u in -1..1, stern to prow."""
    f, a = max(u, 0), max(-u, 0)
    b = .60 * (1 - f ** 2.3) ** .85 + .02 if u > 0 else .62 - .30 * a ** 2.4
    return b, .55 + .60 * f ** 3 + .26 * a ** 2.6, 1.02 + .44 * f ** 2.4 + .22 * a ** 2


def hull_pt(u, q, off=0):
    b, k, s = hull(u)
    a = q * pi / 2
    return Vector((1.68 * u, k + (s - k) * (1 - cos(a)) ** .92, (b + off * min(1, b / .2)) * sin(a) ** .78 if q else 0))


def skiff():
    part('Cradle')
    oct_ = lambda a, b, c: [(-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c)]
    with at(rx=-90):
        prism(POR, oct_(1.18, .74, .36), 0, .10, .025)
        prism(POR, oct_(.98, .56, .28), .09, .18, .02)
        frame(GOLD, oct_(.98, .56, .28), .022, .095, .125)
        frame(RUNE, oct_(.72, .32, .16), .022, .17, .188)
        with at(0, 0, .178):
            prism(RUNE, star(.24, 8, .42), 0, .012)
            prism(GOLD, disc(.09, 10), 0, .022)
        for i in range(10):             # rune strokes between the bands
            a = tau * i / 10 + .3
            with at(.84 * cos(a), .43 * sin(a), .176, rz=degrees(a)):
                prism(RUNE, rect(-.045, -.008, .045, .008), 0, .010)
                if i % 2:
                    prism(RUNE, rect(-.006, -.035, .010, .035), 0, .010)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = spline([(sx * .70, .12, sz * .50), (sx * .78, .30, sz * .60), (sx * .74, .45, sz * .50), (sx * .66, .50, sz * .30)], 2)
            tube(BRASS, p, [.060, .056, .052, .048, .044, .040, .032], 5)
            with at(sx * .70, .10, sz * .50):
                lathe(GOLD, [(.11, 0), (.11, .05), (.07, .09)], 8)
            with at(sx * .66, .50, sz * .29):
                lathe(GOLD, [(.05, -.02), (.065, .01), (.02, .04)], 6)

    part('Hull')
    us = [-1, -.86, -.68, -.48, -.25, 0, .22, .42, .60, .75, .87, .95, 1]
    laps = [0, .26, .47, .66, .83, 1]
    rings = []
    for u in us:
        side = []
        for i in range(5):
            side += [hull_pt(u, laps[i] + (0 if i == 0 else -.015), 0 if i == 0 else .022), hull_pt(u, laps[i + 1], .004)]
        b, k, s = hull(u)
        dk = max(.80, k + .10)
        dk = min(dk, s - .05)
        q = next(q for q in [i / 60 for i in range(61)] if hull_pt(u, q).y >= dk)
        zi, zt = max(.006, hull_pt(u, q).z - .05), max(.006, b - .055)
        x = 1.68 * u
        flip = lambda p: Vector((p.x, p.y, -p.z))
        rings.append([flip(p) for p in side[:0:-1]] + side + [Vector((x, s, zt)), Vector((x, dk, zi)), Vector((x, dk, -zi)), Vector((x, s, -zt))])
    n = len(rings[0])
    def coat(j):
        k = min(j, 18 - j)              # strake pairs mirrored about the keel
        if j < 19:
            return PNT if k < 1 else WAL
        return PLK if j == 20 else WAL
    loft(coat, rings, crease=32)
    for s in (-1, 1):
        rail = [Vector((p.x, p.y + .012, s * (p.z - .02 if p.z > .05 else p.z * .4))) for p in (hull_pt(u, 1) for u in us)]
        tube(GOLD, rail, .036, 4)
        line = [Vector((p.x, p.y, s * p.z)) for p in (hull_pt(u, .83, .03) for u in us[:-1])]
        tube(GOLD, line, .016, 3)
    tube(GOLD, [hull_pt(u, 0) - Vector((0, .012, 0)) for u in us[1:]], .030, 5)
    # prow scroll
    stem = spline([(1.30, .84, 0), (1.60, 1.10, 0), (1.74, 1.40, 0), (1.83, 1.68, 0), (1.76, 1.89, 0), (1.60, 1.90, 0), (1.55, 1.78, 0), (1.63, 1.72, 0)], 2)
    rs = [.050 + .028 * sin(min(1, i / 6) * pi) - .002 * max(0, i - 6) for i in range(len(stem))]
    tube(WAL, stem, rs, 7, hint=(0, 0, 1), flat=1.15)
    for i in (4, 7):
        d = stem[i + 1] - stem[i - 1]
        with at(*stem[i], rz=degrees(atan2(d.y, d.x)) - 90):
            lathe(GOLD, [(rs[i] + .018, -.028), (rs[i] + .018, .028)], 8)
    gem(AETH, (1.66, 1.70, 0), (1.66, 1.90, 0), .055, 6, .45, .40)
    tube(IRON, [(1.56, 1.79, 0), (1.52, 1.72, 0)], .010, 4)
    with at(1.52, 1.73, 0):
        lantern(.27)
    # thwarts, helm and cargo
    for x, w in ((-1.18, .84), (.62, .96)):
        box(WAL, x, .97, 0, .22, .045, w, .012)
    with at(-.72, .80, 0):
        lathe(WAL, [(.13, 0), (.09, .05), (.055, .12), (.05, .26), (.09, .31)], 8)
        lathe(GOLD, [(.10, .30), (.115, .33), (.10, .36)], 10)
        with at(0, .45, 0):
            lathe(AETH, [(.02, -.10), (.085, -.055), (.105, 0), (.085, .055), (.02, .10)], 10, tone=lambda k, j: (.35, .55, .75, .9, .98)[k], crease=80)
        with at(0, .45, 0, rx=70, rz=20):
            hoop(GOLD, .135, .013, 12, 3)
        with at(0, .45, 0, rx=15):
            hoop(GOLD, .135, .013, 12, 3)
    with at(.98, .865, 0, ry=5):
        box(LEA, 0, .09, 0, .30, .18, .42, .018, LEAD)
        tube(LEA, [(0, .165, -.20), (0, .165, .20)], .15, 10, hint=(1, 0, 0), flat=.62)
        for z in (-.12, .12):
            box(GOLD, 0, .14, z, .325, .25, .035, .012)
        box(GOLD, -.16, .16, 0, .02, .07, .06, .008)
    with at(-.28, .80, .24):
        coil(HEMP, .11, .022, 2.5, .038, 9, 4)
    with at(-.32, .86, -.24, rz=0, ry=20):
        tube(PEARL, [(-.20, 0, 0), (.20, 0, 0)], .045, 8)
        tube(WINE, [(-.03, 0, 0), (.03, 0, 0)], .049, 8)
    # levitation crystals on brass outriggers
    part('LiftCrystals')
    for x in (-.80, .68):
        for s in (-1, 1):
            zc = .815
            b = hull(x / 1.68)[0]
            tube(BRASS, spline([(x, 1.03, s * (b - .03)), (x, 1.17, s * (b + .08)), (x, 1.20, s * zc)], 2), .030, 5)
            tube(BRASS, spline([(x, .78, s * (b - .10)), (x, .72, s * (b + .06)), (x, .66, s * (zc - .08))], 1), .022, 4)
            with at(x, 0, s * zc):
                lathe(GOLD, [(.035, 1.24), (.125, 1.12), (.115, 1.07)], 8)
                gem(AETH, (0, 1.12, 0), (0, .36, 0), .098, 6, .34, .06, .28, .70, .05)
                with at(0, .66, 0):
                    lathe(GOLD, [(.105, -.022), (.120, 0), (.105, .022)], 8)
    # stern: aether drive in a ring, crescent rudder
    part('Hull')
    with at(-1.76, .98, 0, rz=90):
        lathe(BRASS, [(.17, -.10), (.21, -.02), (.21, .06), (.185, .09)], 12)
        with at(0, .09, 0):
            hoop(GOLD, .195, .024, 12, 4)
        lathe(INK, [(.17, .085), (.12, .092)], 12)
        lathe(AETH, [(.13, .085), (.10, .13), (.02, .16)], 10, tone=lambda k, j: (.45, .8, .99)[k])
    with at(-1.66, 1.42, 0, rz=52):
        prism(CLOTH, moon(.34, 12, 2.1, .86, .40), -.018, .018, .010, GOLD, back=True)
    # mast and furled crescent sail
    part('Mast')
    mx = .10
    tube(WAL, [(mx, .78, 0), (mx, 1.4, 0), (mx, 2.12, 0)], [.060, .050, .036], 8)
    for y, r in ((.82, .10), (1.30, .066), (2.10, .052)):
        with at(mx, y, 0):
            lathe(GOLD, [(r, -.025), (r, .025)], 10)
    with at(mx, 2.265, 0):
        prism(GOLD, moon(.135, 10), -.022, .022, .007, back=True)
    gem(AETH, (mx, 2.24, 0), (mx, 2.38, 0), .030, 5, .5, .4)
    arc = lambda t: Vector((mx + .92 * t, 1.62 + .50 * abs(t) ** 2.1, 0))
    yard = [arc(-1 + i / 7) for i in range(15)]
    tube(WAL, [p + Vector((0, 0, .055)) for p in yard], [.014 + .026 * (1 - abs(i / 7 - 1) ** 2) for i in range(15)], 5)
    for p in (yard[0], yard[-1]):
        with at(p.x, p.y, .055):
            lathe(GOLD, [(.012, -.035), (.036, 0), (.012, .035)], 6)
    roll, rad = [], []
    for i in range(25):
        t = -.90 + 1.80 * i / 24
        roll.append(arc(t) + Vector((0, -.055 * (1 - abs(t)), -.035)))
        rad.append((.030 + .070 * (1 - abs(t) ** 1.6)) * (.70 if i % 4 == 2 else 1.0 if i % 4 == 0 else .95))
    tube(CLOTH, roll, rad, 7)
    for i in range(2, 24, 4):
        d = roll[i + 1] - roll[i - 1]
        with at(*(roll[i] + Vector((0, .008, .02))), rz=degrees(atan2(d.y, d.x)) - 90):
            lathe(GOLD, [(rad[i] + .024, -.016), (rad[i] + .024, .016)], 8)
    tail = spline([(mx + .30, 1.60, -.05), (mx + .36, 1.40, -.08), (mx + .31, 1.24, -.07), (mx + .38, 1.08, -.09)], 2)
    tube(CLOTH, tail, [.03, .05, .06, .065, .06, .05, .012], 6, hint=(1, 0, 0), flat=.28)
    for a, b in (((mx, 2.08, 0), (1.70, 1.52, 0)), ((mx, 2.08, 0), (-1.55, 1.24, .22)), ((mx, 2.08, 0), (-1.55, 1.24, -.22))):
        a, b = Vector(a), Vector(b)
        tube(HEMP, [a, a.lerp(b, .5) - Vector((0, .05, 0)), b], .009, 3)


# ---------------------------------------------------------------- 3. pack mule

def flesh(limbs, voxel, target, tone):
    """Fuse overlapping tubes into one skin: voxel remesh, relax, thin out, then shade from the ramp."""
    keep, mark = dict(parts), XF[:]
    parts.clear()
    XF[:] = [Matrix.Identity(4)]
    for limb in limbs:
        limb()
    o = finish()[0]
    XF[:] = mark
    parts.clear()
    parts.update(keep)
    o.modifiers.clear()
    r = o.modifiers.new('r', 'REMESH')
    r.mode, r.voxel_size = 'VOXEL', voxel
    s = o.modifiers.new('s', 'SMOOTH')
    s.factor, s.iterations = .5, 7
    d = o.modifiers.new('d', 'DECIMATE')
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    d.ratio = 1
    dg.update()
    me = o.evaluated_get(dg).to_mesh()
    me.calc_loop_triangles()
    d.ratio = target / len(me.loop_triangles)
    dg.update()
    me = o.evaluated_get(dg).to_mesh()
    verts = [Vector((v.co.x, v.co.z, -v.co.y)) for v in me.vertices]
    faces = [list(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o, do_unlink=True)
    emit(verts, faces, COAT, [[(tone(verts[i]), .5) for i in f] for f in faces], crease=75)


def mix(a, b, t):
    t = max(0, min(1, t))
    t = t * t * (3 - 2 * t)
    return a + (b - a) * t


def mule():
    part('Mule')
    T = lambda pts, r, flat=1, n=12: (lambda: tube(COAT, spline(pts, 3), [v for a, b in zip(r, r[1:]) for v in (a, a + (b - a) / 3, a + (b - a) * 2 / 3)] + [r[-1]], n, flat=flat))
    limbs = [
        T([(-.80, .96, 0), (-.68, .97, 0), (-.40, .92, 0), (0, .88, 0), (.32, .93, 0), (.47, .98, 0)], [.10, .245, .275, .285, .265, .13], .94),
        T([(.20, .95, 0), (.44, 1.10, 0), (.60, 1.29, 0), (.67, 1.40, 0)], [.20, .185, .145, .125], .80),
        T([(.60, 1.42, 0), (.69, 1.39, 0), (.82, 1.27, 0), (.94, 1.14, 0), (1.00, 1.08, 0)], [.09, .150, .135, .112, .075], .92),
        T([(.93, 1.13, 0), (.99, 1.10, 0), (1.01, 1.06, 0)], [.10, .115, .07], 1.05),
    ]
    legs = []
    for s in (-1, 1):
        legs += [([(.30, .95, s * .13), (.32, .70, s * .155), (.33, .43, s * .15), (.33, .20, s * .15), (.34, .08, s * .15)], [.14, .115, .072, .058, .072]),
                 ([(-.60, .95, s * .12), (-.60, .72, s * .16), (-.66, .46, s * .155), (-.63, .20, s * .155), (-.62, .08, s * .155)], [.18, .150, .078, .060, .074])]
    limbs += [T(p, r, 1, 10) for p, r in legs]

    def tone(p):
        v = .50 + .10 * sin(p.x * 9 + p.y * 5) * .4
        v = mix(v, .86, (.78 - p.y) / .16) if p.y > .55 and abs(p.x) < .55 else v                       # pale belly
        if p.y < .62 and not (abs(p.x + .1) < .28):
            v = mix(.48, .20, (.50 - p.y) / .28)                                                         # dark stockings
        v = mix(v, .30, (p.y - 1.12) / .10) if p.x < .30 else v                                          # dorsal stripe
        d = (p - Vector((1.02, 1.07, 0))).length
        if p.x > .6:
            v = mix(.97, v, (d - .13) / .10)                                                             # mealy muzzle
            for s in (-1, 1):
                v = mix(.88, v, ((p - Vector((.80, 1.335, s * .13))).length - .055) / .05)               # spectacles
        return max(.02, min(.98, v))
    flesh(limbs, .024, 1560, tone)
    for p, _ in legs:                       # hooves
        x, _, z = p[-1]
        with at(x + .012, 0, z):
            lathe(HAIR, [(.092, 0), (.072, .095)], 9)
    # ears: long, one lazy
    for s, tip, bend in ((-1, (.55, 1.65, -.17), .0), (1, (.47, 1.60, .27), .03)):
        a = Vector((.645, 1.47, s * .075))
        b = Vector(tip)
        m = a.lerp(b, .5) + Vector((.02, .02 + bend, s * .035))
        p = spline([a, m, b], 3)
        tube(COAT, p, [.034, .052, .062, .060, .052, .034, .008], 8, hint=(1, 0, .0), flat=1, tone=lambda k, j: .46 - .04 * k)
        q = [v + Vector((.034, .002, s * .006)) for v in p[1:6]]
        tube(COAT, q, [.020, .040, .040, .030, .010], 6, hint=(1, 0, 0), flat=.9, tone=lambda k, j: .80)
    # eyes with sleepy lids
    for s in (-1, 1):
        c = Vector((.800, 1.330, s * .116))
        out = Vector((.42, .20, s)).normalized()
        yaw = degrees(atan2(out.x, out.z))
        with at(*c, ry=yaw, rx=-10):
            with at(rx=90):
                lathe(INK, [(.046, -.02), (.043, .012), (.026, .030), (.006, .036)], 10, crease=80)
            with at(.012, .016, .030):
                prism(PEARL, disc(.0095, 6), 0, .008)
            tube(COAT, [(.050 * cos(a), .050 * sin(a) * .80 + .004, .016 + .012 * sin(a)) for a in [pi * i / 6 for i in range(7)]],
                 [.006, .013, .017, .018, .017, .013, .006], 5, tone=lambda k, j: .28)
        with at(1.075, 1.105, s * .058, ry=70 if s > 0 else 110, rx=0):
            prism(HAIR, disc(.016, 6), -.02, .012)
    # mane, forelock, tail
    crest = spline([(.20, 1.17, 0), (.36, 1.27, 0), (.50, 1.41, 0), (.60, 1.52, 0)], 3)
    for i, p in enumerate(crest):
        L = .10 + .02 * (i % 2)
        lean = .035 if i % 2 else -.03
        tube(HAIR, [p - Vector((-.02, .07, 0)), p + Vector((-.02, .045, lean * .5)), p + Vector((-.065, L * .75, lean * 1.5))], [.042, .042, .006], 4, flat=.75)
    for z, L in ((-.03, .11), (.012, .15), (.045, .10)):
        tube(HAIR, spline([(.63, 1.52, z * .6), (.71, 1.555, z), (.775, 1.50, z * 1.3), (.80, 1.54 - L, z * 1.5)], 2), [.02, .032, .036, .034, .028, .018, .005], 5)
    tail = spline([(-.72, 1.06, 0), (-.93, 1.06, .01), (-1.00, .86, .02), (-.99, .66, .03)], 2)
    tube(COAT, tail, [.036, .034, .031, .028, .026, .025, .024], 6, tone=lambda k, j: .40 - .03 * k)
    for dx, dz, L in ((0, 0, .36), (-.025, .035, .30), (.03, -.03, .31)):
        tube(HAIR, spline([(-.99, .72, .028), (-.995 + dx, .60, .03 + dz), (-.985 + dx * 1.6, .72 - L, .03 + dz * 1.3)], 2), [.024, .040, .050, .036, .005], 6)

    part('Tack')
    def shell(m, x0, x1, off, drop, n=9, rim=None, th=.018):
        """Cloth thrown over the barrel."""
        rows = []
        for x in (x0, (x0 + x1) / 2, x1):
            f = (x + .8) / 1.27
            R = .285 + off - .05 * abs(f - .55)
            cy = .905
            o, i = [], []
            for k in range(n):
                a = radians(-drop + 2 * drop * k / (n - 1))
                for rr, L in ((R + th, o), (R, i)):
                    L.append((x, cy + rr * cos(a), rr * .96 * sin(a)))
            rows.append(o + i[::-1])
        loft(m, rows)
    shell(GOLD, -.56, .20, .012, 97, th=.018)
    shell(CLOTH, -.525, .165, .016, 95, th=.026)
    # pack saddle: crossed timbers with a ridge pole
    for x in (-.42, .06):
        for s in (-1, 1):
            beam(WAL, (x, 1.17, s * .17), (x, 1.40, -s * .09), .045, .045)
        with at(x, 1.335, 0, rx=90):
            lathe(GOLD, [(.03, -.04), (.03, .04)], 6)
    beam(WAL, (-.54, 1.255, 0), (.18, 1.255, 0), .06, .05)
    # panniers
    for s in (1, -1):
        with at(-.18, .92, s * .29, rx=-s * 4, ry=0 if s > 0 else 180):
            box(LEA, 0, -.02, .09, .56, .42, .235, .045)
            box(LEAD, 0, -.205, .09, .575, .075, .25, .025)
            # flap drawn over the lid
            flap = [(-.30, .215, -.035), (-.30, .222, .16), (-.295, .18, .222), (-.27, .03, .228), (-.15, -.015, .226)]
            prof = [(-.045, .195), (-.03, .235), (.15, .235), (.225, .19), (.235, .02), (.218, .02), (.205, .18), (.14, .20)]
            loft(LEAD, [[(x, y, z) for z, y in prof] for x in (-.295, 0, .295)], crease=60)
            for x in (-.16, .16):
                box(LEA, x, .015, .235, .05, .33, .018, .005)
                box(GOLD, x, .035, .247, .085, .075, .016, .006)
                box(LEAD, x, .035, .254, .045, .035, .012)
            with at(0, .10, .232):
                prism(GOLD, moon(.052, 8), 0, .014)
            for x in (-.292, .292):
                box(BRASS, x, -.20, .185, .03, .07, .08, .01)
            # side pocket with a map tube or bottle in it
            if s > 0:
                box(LEAD, 0, -.13, .225, .22, .14, .07, .018)
            else:
                tube(PEARL, [(-.27, -.10, .245), (.27, -.06, .245)], .035, 8)
                for x in (-.27, .27):
                    tube(BRASS, [(x - .02, -.08 + x * .074, .245), (x + .02, -.08 + x * .074, .245)], .042, 8)
        for x in (-.34, -.02):              # hanging straps
            tube(LEAD, [(x, 1.29, s * .02), (x, 1.23, s * .16), (x, 1.13, s * .30)], .026, 4, pi / 4, hint=(1, 0, 0), flat=.4, crease=40)
    # girth, breast and breeching straps
    for x, r in ((.10, .300), (-.46, .288)):
        with at(x, .905, 0, rz=90, s=(1, 1, .96)):
            hoop(LEAD, r, .017, 16, 3, 1.7)
    # bedroll across the top, with a rolled star map under it
    with at(-.18, 1.405, 0):
        for z0, z1, m in ((-.36, .36, CLOTH),):
            tube(m, [(0, 0, z0), (0, 0, z0 + .03), (0, 0, z1 - .03), (0, 0, z1)], [.105, .128, .128, .105], 14, capm=NIGHT)
        for s in (-1, 1):
            spiral = [(.085 * (1 - i / 16) * cos(i * .85), .085 * (1 - i / 16) * sin(i * .85), s * .362) for i in range(13)]
            tube(GOLD, spiral, .009, 3)
            with at(0, 0, s * .21, rx=90):
                lathe(LEAD, [(.136, -.025), (.136, .025)], 14)
            box(GOLD, .137, 0, s * .21, .02, .06, .07, .006)
        for s in (-1, 1):
            with at(0, 0, s * .335, rx=90):
                lathe(GOLD, [(.1305, -.012), (.1305, .012)], 14)
    # lantern crook
    tube(WAL, spline([(-.50, 1.02, .30), (-.53, 1.30, .28), (-.56, 1.50, .28), (-.63, 1.585, .29), (-.71, 1.56, .31), (-.73, 1.49, .32)], 2), [.024, .023, .022, .021, .020, .020, .019, .018, .017, .015, .010], 6)
    with at(-.73, 1.495, .32):
        lantern(.31)
    # bell collar
    with at(.405, 1.055, 0, rz=-48, s=(1, 1, .82)):
        hoop(WINE, .222, .032, 16, 5, 1)
        for i in range(9):
            a = pi * (i + .5) / 9
            with at(.254 * sin(a), 0, .254 * cos(a), ry=degrees(a), rx=90):
                lathe(GOLD, [(.018, -.006), (.010, .012)], 5)
    with at(.575, .845, 0):
        lathe(GOLD, [(.075, -.10), (.066, -.085), (.050, -.02), (.030, .015), (.012, .022)], 10)
        lathe(IRON, [(.012, -.135), (.022, -.115), (.012, -.08)], 6)
        with at(0, .035, 0, rx=90):
            hoop(BRASS, .024, .008, 8, 4)
    # halter
    head = Vector((.31, -.31, 0)).normalized()
    for c, r, sq in (((.915, 1.17, 0), .124, .96), ((.70, 1.375, 0), .166, .92)):
        with at(*c, rz=degrees(atan2(head.y, head.x)) - 90, s=(1, 1, sq)):
            hoop(LEAD, r, .014, 14, 3, 1.6)
    for s in (-1, 1):
        tube(LEAD, [(.71, 1.30, s * .158), (.81, 1.235, s * .142), (.905, 1.155, s * .120)], .016, 4, pi / 4, crease=40)
        with at(.905, 1.155, s * .122, rx=90):
            hoop(GOLD, .024, .007, 8, 4)
    tube(HEMP, spline([(.90, 1.13, .125), (.74, .98, .20), (.50, 1.00, .235), (.24, 1.18, .20), (.10, 1.27, .06)], 3), .012, 4)


# ---------------------------------------------------------------- 4. crystal sledge

def ribbon(m, path, z, w, t0, t1):
    """Flat bar following an (x, y) path, between offsets t0 and t1 above it."""
    P = [Vector(p) for p in path]
    rings = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        n = Vector((-d.y, d.x))
        a, b = p + n * t0, p + n * t1
        rings.append([(a.x, a.y, z - w / 2), (a.x, a.y, z + w / 2), (b.x, b.y, z + w / 2), (b.x, b.y, z - w / 2)])
    loft(m, rings, crease=40)


def over(sections, x, rail):
    """A taut line over everything in the load at station x, tied to both rails."""
    pts = [(-rail[1], rail[0]), (rail[1], rail[0])]
    home = XF[-1].inverted()            # gem() answers in world space
    sections = [[[home @ p for p in r] for r in rings] for rings in sections]
    for rings in sections:
        for a, b in zip(rings, rings[1:]):
            for p, q in zip(a, b):
                if (p.x - x) * (q.x - x) <= 0 and abs(p.x - q.x) > 1e-6:
                    v = p.lerp(q, (x - p.x) / (q.x - p.x))
                    pts.append((v.z, v.y))
    pts = sorted(set(pts))
    up = []
    for p in pts:                           # upper hull, left to right
        while len(up) > 1 and (up[-1][0] - up[-2][0]) * (p[1] - up[-2][1]) - (up[-1][1] - up[-2][1]) * (p[0] - up[-2][0]) >= 0:
            up.pop()
        up.append(p)
    return [Vector((x, y, z)) for z, y in up]


def sled():
    part('Sledge')
    run = [Vector((*p, 0)) for p in ((-1.36, .10), (-1.24, .012), (-.6, 0), (.55, 0))]
    run = [Vector((p.x, p.y)) for p in run] + [Vector((p.x, p.y)) for p in spline([(.80, .012, 0), (1.05, .075, 0), (1.25, .23, 0), (1.35, .44, 0), (1.33, .62, 0), (1.21, .70, 0), (1.12, .63, 0)], 2)]
    for s in (-1, 1):
        z = s * .50
        ribbon(IRON, run, z, .105, 0, .032)
        ribbon(WAL, run[1:-2], z, .080, .030, .115)
        for x in (-1.0, -.38, .24, .80):
            box(WAL, x, .275, z, .11, .36, .085, .012)
            box(IRON, x, .15, z, .13, .045, .105, .008)
            box(IRON, x, .40, z, .13, .035, .105, .008)
        beam(IRON, (-.94, .15, z), (-.44, .40, z), .03)
        beam(IRON, (.74, .15, z), (.30, .40, z), .03)
        for x in (-1.0, -.38, .24, .80):    # stakes
            box(WAL, x, .74, s * .625, .075, .48, .065, .010)
            with at(x, .97, s * .625):
                lathe(IRON, [(.055, 0), (.055, .03), (.012, .065)], 4, turn=pi / 4)
        beam(WAL, (-1.12, .83, s * .665), (.92, .83, s * .665), .035, .085)
    for x in (-1.0, -.38, .24, .80):
        box(WAL, x, .485, 0, .12, .09, 1.36, .015)
        for s in (-1, 1):
            box(IRON, x, .485, s * .665, .135, .10, .05, .010)
    for i in range(6):
        z = -.50 + .20 * i
        box(PLK, -.05 + rng.uniform(-.03, .03), .552, z, 2.30, .045, .178, .010)
    tube(WAL, [(1.16, .665, -.60), (1.16, .665, .60)], .042, 8)
    for s in (-1, 1):
        tube(GOLD, [(1.16, .665, s * .60), (1.16, .665, s * .645)], .055, 8)
    beam(WAL, (1.02, .56, -.32), (1.17, .66, -.32), .05)
    beam(WAL, (1.02, .56, .32), (1.17, .66, .32), .05)

    part('Crystals')
    load = [gem(AMET, (-1.13, .855, .27), (.92, .905, .235), .315, 6, .20, .05, .08, .40, .3),
            gem(AETH, (.70, .810, -.32), (-1.10, .835, -.335), .262, 6, .22, .05, .14, .50, .3),
            gem(AMET, (-.62, 1.105, -.07), (.66, 1.085, -.105), .165, 6, .26, .06, .12, .48, .3)]
    # broken geode at the tail with standing points
    boulder(POR, -.98, .57, -.05, .22, .30, .34)
    for x, z, h, r, m, dx, dz in ((-1.00, -.02, .66, .105, AMET, -.10, .04), (-.88, -.20, .50, .080, AETH, .02, -.09), (-1.10, .12, .48, .070, AMET, -.14, .07),
                                  (-.86, .10, .55, .062, AETH, .04, .05), (-1.12, -.20, .38, .060, AMET, -.12, -.09)):
        gem(m, (x, .70, z), (x + dx, .64 + h, z + dz), r, 6, .36, .05, .25, .75, .15)
    # rough offcuts at the nose
    for x, z, h, r, m in ((.88, -.40, .20, .075, AETH), (.98, -.28, .15, .055, AMET), (.80, -.17, .15, .05, AETH)):
        gem(m, (x, .57, z), (x + .05, .57 + h, z - .03), r, 6, .5, .1, .3, .75)

    part('Ropes')
    for x in (-.60, -.02, .50):
        for dx in (-.030, .030):
            p = over(load, x + dx, (.80, .69))
            c = sum(p, Vector()) / len(p)
            p = [p[0] - Vector((0, .06, 0))] + [v + (v - c).normalized() * .012 for v in p] + [p[-1] - Vector((0, .06, 0))]
            tube(HEMP, p, .021, 5, hint=(1, 0, 0))
        for s in (-1, 1):
            with at(x, .80, s * .668, rx=90):
                hoop(HEMP, .058, .019, 8, 5)
        top = max(over(load, x, (.80, .69)), key=lambda v: v.y)
        with at(top.x, top.y + .012, top.z):
            box(IRON, 0, .01, 0, .13, .045, .07, .012, GOLD)
    with at(.93, .575, .22):                # haul rope coiled on the deck, free end over the bar
        coil(HEMP, .165, .026, 3.7, .044, 14, 5)
    tube(HEMP, spline([(.95, .72, .05), (1.08, .74, .02), (1.18, .73, .0), (1.25, .60, .01), (1.27, .40, .03), (1.32, .24, .05), (1.40, .20, .10)], 3), .026, 5)
    with at(1.415, .19, .125, rx=70, ry=35):
        hoop(IRON, .055, .014, 10, 5)
    for s, y in ((-1, .47),):               # hank hung on the off-side horn
        with at(1.20, y, s * .30, rx=90, ry=78):
            for k in range(3):
                with at(0, .024 * k, 0, s=(1, 1, 1.35 + .06 * k)):
                    hoop(HEMP, .125 + .006 * k, .022, 14, 5)
        with at(1.18, .62, s * .30, rz=90):
            lathe(HEMP, [(.055, -.055), (.062, 0), (.055, .055)], 8)


# ---------------------------------------------------------------- 5. broom rack

def bristles(prof, n, core, shell, r=.022, splay=.02, mess=.01, sides=3, layers=1):
    """A brush hanging below the origin: a turned core dressed in tapering strands. prof is (radius, y), top first."""
    lathe(core, [(a * .86, y) for a, y in prof], 9, crease=70)
    for lay in range(layers):
        for i in range(n):
            a = tau * (i + .5 * lay) / n + rng.uniform(-.1, .1)
            path, rad = [], []
            for k, (q, y) in enumerate(prof):
                f = k / (len(prof) - 1)
                b = a + rng.uniform(-mess, mess) * 4 * f
                w = q + splay * f * f + rng.uniform(-mess, mess) * f
                path.append((w * sin(b), y - (rng.uniform(0, .05) if k == len(prof) - 1 else 0), w * cos(b)))
                rad.append(r * (.75 if k == 0 else 1.25 if k < len(prof) - 1 else .22) * (max(.45, q / max(p[0] for p in prof)) if k < len(prof) - 1 else 1))
            tube(shell[(i + lay) % len(shell)], path, rad, sides, hint=(sin(a), 0, cos(a)), flat=1.35, crease=70)


def rack():
    part('Rack')
    for s in (-1, 1):
        # carved sledge foot, scrolled at both toes
        with at(s * .84, 0, 0, ry=90):
            foot = [(-.36, 0), (.36, 0), (.38, .06), (.33, .115), (.24, .10), (.14, .145), (.09, .21), (-.09, .21), (-.14, .145), (-.24, .10), (-.33, .115), (-.38, .06)]
            prism(WAL, foot, -.075, .075, .016, GOLD, grain=0, back=True)
        with at(s * .84, 0, 0):
            box(WAL, 0, .83, 0, .135, 1.30, .135, .022)
            for y in (.27, 1.13):
                box(GOLD, 0, y, 0, .165, .045, .165, .012)
            for zz in (-1, 1):
                with at(0, .70, zz * .066, ry=0 if zz > 0 else 180):
                    prism(INK, [(-.032, -.30), (.032, -.30), (.032, .26), (0, .32), (-.032, .26)], 0, .008)
                    prism(RUNE, [(-.009, -.24), (.009, -.24), (.009, .20), (-.009, .20)], 0, .013)
                    for y, w in ((-.15, .05), (.02, .05), (.12, .034)):
                        prism(RUNE, rect(-w / 2, y - .008, w / 2, y + .008), 0, .013)
                    with at(0, .245, 0):
                        prism(RUNE, star(.022, 4, .5), 0, .013)
            lathe(GOLD, [(.085, 1.565), (.095, 1.59), (.05, 1.615), (.03, 1.63)], 8)
            with at(0, 1.705, 0):
                prism(GOLD, moon(.115, 12), -.022, .022, back=True)
        for q in (-1, 1):
            tube(WAL, spline([(s * .84, .52, q * .05), (s * .84, .36, q * .11), (s * .84, .14, q * .24)], 1), .032, 5)
        tube(WAL, spline([(s * .80, 1.10, 0), (s * .70, 1.24, 0), (s * .55, 1.36, 0)], 3), .034, 6)
    # arched, carved header
    n = 14
    top = [(-.99 + 1.98 * i / n, 1.50 + .075 * cos(pi * (i / n - .5)) + (.022 if i in (0, n) else 0)) for i in range(n + 1)]
    low = [(-.92 + 1.84 * i / n, 1.345 + .065 * sin(pi * i / n) + .010 * cos(i * pi)) for i in range(n + 1)]
    prism(WAL, low + top[::-1], -.055, .055, .014, GOLD, grain=0, back=True)
    for x, m in ((-.25, 0), (.25, 0), (-.66, 1), (.66, 1)):
        with at(x, 1.475 if not m else 1.455, .055):
            if m:
                with at(rz=90 if x > 0 else -90):
                    prism(GOLD, moon(.050, 8), 0, .016)
            else:
                prism(GOLD, star(.052, 8, .45), 0, .016)
                prism(RUNE, disc(.016, 6), .01, .020)
    # tray and back rail
    box(PLK, 0, .165, .13, 1.62, .05, .36, .012, GOLD)
    beam(WAL, (-.80, .23, .315), (.80, .23, .315), .045, .085)
    beam(WAL, (-.82, .62, -.03), (.82, .62, -.03), .06, .09)
    for x in (-.52, 0, .52):                # brass crescent hitches, horns forward
        beam(BRASS, (x, 1.285, .02), (x, 1.285, .10), .045, .045)
        beam(BRASS, (x, 1.385, .03), (x, 1.285, .03), .035, .035)
        with at(x, 1.285, .165, rx=90):
            prism(BRASS, moon(.078, 8, 2.25, .76, .34), -.018, .018)
        with at(x, .62, .02):
            prism(BRASS, disc(.045, 8), -.01, .03, .008)
    # hitching tether and lantern
    tube(HEMP, spline([(-.84, 1.03, .07), (-.74, .84, .13), (-.62, .78, .16), (-.52, .98, .20)], 3), .012, 4)
    with at(-.84, 1.03, 0):
        for k in range(2):
            with at(0, -.022 + .03 * k, 0):
                hoop(HEMP, .098, .015, 10, 4)
    tube(IRON, spline([(.905, 1.24, 0), (.955, 1.27, .06), (.93, 1.27, .16), (.885, 1.23, .20)], 2), .012, 4)
    with at(.885, 1.235, .20):
        lantern(.27)

    # a. gnarled briar
    part('Broom_Briar')
    with at(-.52, .20, .165):
        with at(0, .46, 0):
            bristles([(.045, .05), (.105, -.05), (.150, -.18), (.165, -.28)], 11, BRID, (BRI, BRID, BRI), .026, .02, .030, 3, 2)
        stick = [(0, .44, 0), (.02, .60, .01), (-.035, .76, .00), (.03, .92, .012), (.012, 1.06, .0), (-.03, 1.18, .0), (.035, 1.32, .02), (.015, 1.44, .03), (-.045, 1.50, .02)]
        p = spline(stick, 2)
        tube(BRI, p, [.036, .034, .030, .036, .028, .030, .036, .028, .027, .029, .034, .026, .027, .032, .026, .020, .008], 7)
        for i, dx, dy, dz in ((3, .09, .07, .04), (7, -.10, .08, .03), (12, .11, .06, .02)):
            q = p[i]
            tube(BRI, [q, q + Vector((dx * .6, dy * .4, dz)), q + Vector((dx, dy * 1.2, dz * 1.2))], [.020, .014, .004], 5)
            for k in (-1, 1):
                tube(JADE, [q + Vector((dx, dy * 1.15, dz * 1.2)), q + Vector((dx * 1.2 + k * .02, dy * 1.15 + .035, dz)), q + Vector((dx * 1.25 + k * .05, dy * 1.2 + .045, dz))], [.006, .020, .003], 4, flat=.45)
        for i in range(8):
            q = p[1 + (i * 2) % 13]
            a = i * 2.4
            d = Vector((cos(a), .4, sin(a)))
            tube(BRID, [q + d * .02, q + d * .058], [.010, .002], 4)
        with at(0, .475, 0):
            for k in range(4):
                with at(0, -.045 + .030 * k, 0, rx=4 * (-1) ** k):
                    hoop(HEMP, .052 - .004 * k, .018, 8, 4)
    # b. starlight, ringed in gold
    part('Broom_Starlight')
    with at(0, .20, .165):
        with at(0, .52, 0):
            bristles([(.050, .04), (.115, -.05), (.135, -.17), (.105, -.29), (.150, -.33)], 12, STRAWD, (STRAW, STRAW, STRAWD), .030, .006, .006)
            for y, r in ((.045, .070), (-.225, .148)):
                with at(0, y, 0):
                    lathe(GOLD, [(r - .010, -.030), (r, -.018), (r, .018), (r - .010, .030)], 12)
        tube(NIGHT, [(0, .50, 0), (0, .9, 0), (0, 1.36, 0)], [.034, .030, .026], 10)
        for i, y in enumerate((.64, .70, .96, 1.02, 1.08, 1.28)):
            with at(0, y, 0):
                lathe(GOLD, [(.046, -.013), (.046, .013)], 8)
        for i in range(5):                  # inlaid stars climbing the shaft
            a = -.5 + .17 * i
            with at(.030 * sin(a), .76 + .028 * i + (.26 if i > 3 else 0), .030 * cos(a), ry=degrees(a)):
                prism(GOLD, star(.013, 4, .4), -.004, .005)
        with at(0, 1.36, 0):
            lathe(GOLD, [(.032, -.02), (.046, .01), (.02, .04)], 8)
            with at(0, .115, 0):
                prism(GOLD, star(.095, 5, .46), -.018, .018, .008, back=True)
                for z in (-1, 1):
                    with at(0, 0, z * .018, ry=0 if z > 0 else 180):
                        prism(RUNE, star(.036, 5, .46), 0, .008)
    # c. sleek racer with cyan ribbon
    part('Broom_Zephyr')
    with at(.52, .20, .165):
        with at(0, .50, 0):
            bristles([(.040, .06), (.092, -.06), (.108, -.17), (.070, -.28), (.018, -.33)], 11, NIGHT, (PEARL, CLOTH, PEARL), .032, 0, .002)
            with at(0, .05, 0):
                lathe(GOLD, [(.040, .06), (.056, .03), (.060, -.03), (.082, -.055)], 10)
        shaft = spline([(0, .54, 0), (.0, .80, .0), (.012, 1.08, .0), (-.005, 1.30, .02), (-.07, 1.46, .035)], 4)
        sr = [.030, .031, .031, .031, .030, .030, .029, .029, .028, .028, .027, .027, .026, .025, .023, .020, .014]
        tube(PEARL, shaft, sr, 7)
        with at(*shaft[-1], rz=38):
            lathe(GOLD, [(.020, -.03), (.027, -.01), (.024, .02)], 8)
            gem(AETH, (0, .005, 0), (0, .10, 0), .024, 6, .6, .1, .4, .8, 0)
        wrap = []
        for i in range(29):                 # ribbon wound up the shaft
            f = i / 28
            k = min(15, int(1 + f * 9))
            c = shaft[k].lerp(shaft[k + 1], (1 + f * 9) % 1)
            a = f * tau * 3.4
            wrap.append(c + Vector((cos(a), 0, sin(a))) * .036)
        tube(SILK, wrap, .020, 4, hint=(0, 1, 0), flat=.30, crease=40)
        with at(0, .615, .045):
            tube(SILK, [(-.030, 0, 0), (.030, 0, 0)], .022, 6)
            for s in (-1, 1):               # bow and trailing tails
                tube(SILK, spline([(s * .02, 0, 0), (s * .085, .045, .015), (s * .115, .0, .02), (s * .075, -.028, .015), (s * .02, 0, 0)], 3)[:-1] + [Vector((s * .021, -.002, 0))], .016, 4, hint=(0, 0, 1), flat=.35, crease=40)
                tube(SILK, spline([(s * .015, -.005, .005), (s * .07, -.09, .055), (s * .045, -.18, .085), (s * .11, -.27, .075)], 3), [.016, .018, .020, .021, .021, .021, .021, .020, .018, .008], 4, hint=(1, 0, 0), flat=.28, crease=40)


def turned(make):
    """Nose from +X to +Z."""
    def go():
        with at(ry=-90):
            make()
    return go


ALL = {'veh_wizard_caravan_v4': turned(caravan), 'veh_aether_skiff_v4': turned(skiff), 'veh_pack_mule_v4': turned(mule),
       'veh_crystal_sled_v4': turned(sled), 'veh_broomstick_rack_v4': rack}


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        assert any(d.use for d in prefs.devices), 'no OptiX device'
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU unavailable, using CPU:', e)
        sc.cycles.device = 'CPU'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.32, .31, .62, 1)
    bg.inputs[1].default_value = .65
    try:
        nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value = 1.4
        gl.inputs['Strength'].default_value = .20
        gl.inputs['Size'].default_value = .45
        nt.links.new(rl.outputs[0], gl.inputs[0])
        nt.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = nt
    except Exception as e:
        print('BLOOM skipped:', e)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(14, 0), (-6, 0), (-7.5, .25), (-8.6, 1), (-9.2, 2.4), (-9.4, 16)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.042, .036, .105, 1)
    p.inputs['Roughness'].default_value = .85
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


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
    """Re-import an exported file; yaw turns it about Y, Godot sense."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE, SOFT = (1, .66, .38), (.25, .62, 1), (.62, .36, 1), (.74, .68, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path, sc.cycles.device)


def sheet():
    sc = studio(1600, 900, 16)
    for stem, x, z, yaw in [('veh_wizard_caravan_v4', -3.35, -1.5, 60), ('veh_broomstick_rack_v4', .20, -2.3, 0), ('veh_aether_skiff_v4', 3.45, -1.7, -58),
                            ('veh_pack_mule_v4', -1.15, 1.7, 50), ('veh_crystal_sled_v4', 1.35, 2.35, -58)]:
        place(stem, x, z, yaw)
    lamp((-6, 10, 11), (-.5, .8, 0), 2300, WARM, 4)
    lamp((8, 7, 11), (2, .8, 0), 800, SOFT, 5)
    lamp((7, 8, -7), (1, 1.4, 0), 1300, ICE, 3)
    lamp((-8, 7.5, -7), (-2, 1.6, 0), 1100, MAUVE, 3)
    camera(sc, (.05, 5.0, 14.2), (.05, .98, 0), 47)
    shoot(sc, SHEET)


def closeups(folder):
    views = {'veh_wizard_caravan_v4': (6.6, 1.45, (55, 215)), 'veh_aether_skiff_v4': (6.0, 1.15, (60, 200)), 'veh_pack_mule_v4': (3.4, .85, (50, 235)),
             'veh_crystal_sled_v4': (4.0, .65, (55, 230)), 'veh_broomstick_rack_v4': (3.5, .92, (12, 195))}
    for stem, (d, y, yaws) in views.items():
        if ONLY and stem not in ONLY:
            continue
        for i, yaw in enumerate(yaws):
            sc = studio(1200, 900, 16)
            place(stem, 0, 0, yaw)
            k = (d / 5) ** 2
            lamp((-4 * d / 5, d, d), (0, y, 0), 700 * k, WARM, 2)
            lamp((d, d * .6, d), (0, y, 0), 260 * k, SOFT, 3)
            lamp((d * .7, d * .9, -d * .7), (0, y, 0), 500 * k, ICE, 1.6)
            camera(sc, (0, y + d * .26, d), (0, y, 0), 38)
            shoot(sc, Path(folder) / f'{stem}_{i}.png')


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    close = [w[6:] for w in words if w.startswith('close=')]
    ONLY = [k for k in ALL if any(w in k for w in words if '=' not in w and w not in ('build', 'sheet'))]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for name, make in ALL.items():
                rng.seed(name)
                if not ONLY or name in ONLY:
                    make()
                    export(name)
        for folder in close:
            closeups(folder)
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
