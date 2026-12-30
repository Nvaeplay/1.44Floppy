"""Phase 7 asset pack: the five legendary raid bosses (5 GLBs + proof sheet 34).

    blender --background --factory-startup --python build_legendary_bosses_pack.py                      # build + sheet
    blender --background --factory-startup --python build_legendary_bosses_pack.py -- build [names]     # GLBs only
    blender --background --factory-startup --python build_legendary_bosses_pack.py -- sheet             # sheet only
    blender --background --factory-startup --python build_legendary_bosses_pack.py -- close=DIR [names] # front/back views

Modelled in Godot metres: Y up, front toward +Z. Only bc() changes axes, on the final mesh.
Pieces meant to orbit or swing are separate nodes with their own pivots.
Shared materials keep the names and values of blender_v3/build_v3.py.
"""
import bpy, sys, random, itertools, traceback
import numpy as np
from contextlib import contextmanager
from pathlib import Path
from math import sin, cos, pi, tau, hypot, radians
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/legendary_bosses'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_34_legendary_bosses.png'
BUDGET = (1400, 6500)

# ---------------------------------------------------------------- materials
# name, texture, colour, metallic, roughness, emission
PALETTE = dict(
    COBBLE=('Cobble', 'mossy_cobble', 'ffffff', 0, .82, 0),
    TRIM=('Cornice', 'trim_stone', 'ffffff', 0, .65, 0),
    SLATE=('Fishscale', 'slate_roof', 'ffffff', .08, .51, 0),
    WOOD=('Walnut', 'plank_wood', 'ffffff', 0, .67, 0),
    BARK=('Bark', 'bark_wood', 'ffffff', 0, .85, 0),
    IRON=('Wrought', None, '281839', .7, .39, 0),
    GOLD=('Orichalcum', None, 'ffb335', .68, .33, .22),
    HONEY=('Honey', None, 'ffb434', 0, .32, 5.2),
    ONYX=('Onyx', None, '19132c', .15, .64, 0),
    RUNE=('Runelight', None, '43e6ff', .12, .25, 2.5),
    WINE=('Wine', None, 'ac1637', 0, .7, 0),
    IOL=('Iolite', None, 'b05aff', .2, .33, 1.7),
    COALS=('Coals', None, 'ff4915', 0, .52, 3.1),
    BLUE=('Ultramarine', None, '243996', .06, .5, 0),
    OAK=('HoneyOak', None, '9c5f3c', 0, .62, 0),
    ROPE=('Rope', None, 'c0935a', 0, .92, 0),
    PARCH=('Parchment', None, 'f0d9a6', 0, .9, 0),
    # new for the bosses
    ROBE=('ObsidianRobe', None, '2b1f4d', .1, .55, 0),
    FOLD=('ObsidianFold', None, '4a3585', .1, .5, 0),
    MASK=('SectorMask', None, '2fd4f2', .1, .22, 1.25),
    BRASS=('OldBrass', None, 'b87a2c', .75, .4, 0),
    STEEL=('ShutterSteel', None, 'b9bfe0', .8, .3, 0),
    MARBLE=('Marble', None, 'e4def0', 0, .3, 0),
    MARBLE2=('MarbleShade', None, 'a59cc9', 0, .4, 0),
    SCUTE=('DeepSlate', None, '35305e', .25, .4, 0),
    BELLY=('WyrmBelly', None, '8a6cc0', 0, .55, 0),
    AMETHYST=('Amethyst', None, '7f35d6', .1, .2, .45),
    GEM_V=('CrestViolet', None, '8f2cf5', .1, .2, .75),
    GEM_C=('CrestCyan', None, '12b4e8', .1, .2, 1.1),
    TOOTH=('Ivory', None, 'efe3c8', 0, .45, 0),
    HIDE=('BogHide', None, '5d6f3f', 0, .8, 0),
    HIDE2=('BogHideDark', None, '3c4a34', 0, .85, 0),
    MOSS=('Moss', None, '86ad45', 0, .9, 0),
    WILLOW=('Willow', None, '2f9c70', 0, .8, .22),
    WILLOW2=('WillowLight', None, '74d068', 0, .8, .35),
    GOBLIN=('GoblinSkin', None, '74b83c', 0, .6, 0),
    POT=('CauldronIron', None, '3a3352', .6, .45, 0),
    DISK=('FloppyShell', None, '3b46b8', .05, .45, 0),
    DISK2=('FloppyCrimson', None, 'b8304e', .05, .45, 0),
)
made = {}


def relief(tex, albedo):
    """Same height-from-luminance normal map as v3, packed into the GLB."""
    img = bpy.data.images.get(tex + '_relief')
    if img:
        return img
    w, hgt = albedo.size
    px = np.array(albedo.pixels[:], dtype='f').reshape(hgt, w, 4)
    h = px[:, :, :3].mean(2) ** .55
    v = np.stack([*(1.8 * (np.roll(h, 1, k) - np.roll(h, -1, k)) for k in (1, 0)), np.ones_like(h)], axis=2)
    px[:, :, :3] = .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
    img = bpy.data.images.new(tex + '_relief', width=w, height=hgt, alpha=False)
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
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    rgb = [(v / 255) ** 2.2 for v in bytes.fromhex(color)] + [1]
    for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                 ('Emission Color', rgb), ('Emission Strength', emit)]:
        p.inputs[k].default_value = v
    if tex:
        albedo = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
        a, t, nm = (nt.nodes.new('ShaderNode' + k) for k in ('TexImage', 'TexImage', 'NormalMap'))
        a.image, t.image = albedo, relief(tex, albedo)
        nt.links.new(a.outputs[0], p.inputs['Base Color'])
        nt.links.new(t.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], p.inputs['Normal'])
    return m


# ---------------------------------------------------------------- mesh core
rng = random.Random(1447)
parts = {}
batch = None
M = [Matrix.Identity(4)]
serial = itertools.count()
STRIPS = [127, 297, 127, 297, 40, 467]  # plank centres in p_plank_wood


def part(name, pivot=(0, 0, 0)):
    global batch
    batch = parts.setdefault(name, (Vector(pivot), []))[1]


@contextmanager
def at(x=0, y=0, z=0, ry=0, rx=0, rz=0, s=1):
    s = s if isinstance(s, tuple) else (s, s, s)
    M.append(M[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(ry, 4, 'Y')
             @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Diagonal((*s, 1)))
    yield
    M.pop()


@contextmanager
def frame(p, y, z=(0, 0, 1), s=1):
    """Local axes at p: Y along y, Z as near z as it can be."""
    y, z = Vector(y).normalized(), Vector(z)
    z = z - y * z.dot(y)
    z = z.normalized() if z.length > 1e-4 else y.orthogonal().normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    M.append(M[-1] @ Matrix.Translation(p) @ m @ Matrix.Scale(s, 4))
    yield
    M.pop()


def mirrored():
    """Both sides of a symmetric body, modelled once on +X."""
    for s in (1, -1):
        with at(s=(s, 1, 1)):
            yield s


def newell(q):
    n = Vector()
    for a, b in zip(q, q[1:] + q[:1]):
        n += a.cross(b)
    return n


def auto_uv(m, polys):
    pts = [p for q in polys for p in q]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    size = [b - a for a, b in zip(lo, hi)]
    mid = [(a + b) / 2 for a, b in zip(lo, hi)]
    out = []
    if m == 'WOOD':  # grain down the longest side, one board per piece
        g = max(range(3), key=lambda i: size[i])
        side = [i for i in range(3) if i != g]
        k = min(1.15, .062 / max(1e-6, max(size[i] / 2 for i in side)))
        c, v0 = rng.choice(STRIPS) / 512, rng.random()
        for q in polys:
            n = newell(q)
            if abs(n[g]) > .8 * n.length:
                out.append([(c + (p[side[0]] - mid[side[0]]) * k, v0 + (p[side[1]] - mid[side[1]]) * k) for p in q])
            else:
                a = min(side, key=lambda i: abs(n[i]))
                out.append([(c + (p[a] - mid[a]) * k, v0 + p[g]) for p in q])
        return out
    for q in polys:
        n = newell(q)
        a, b = [(2, 1), (0, 2), (0, 1)][max(range(3), key=lambda i: abs(n[i]))]
        out.append([(p[a] / 1.2, p[b] / 1.2) for p in q])
    return out


def piece(m, polys, uvs=None, smooth=35):
    """One closed part, turned right side out whatever the local axes. m may be one key per polygon."""
    polys = [[Vector(p) for p in q] for q in polys]
    ms = m if isinstance(m, list) else [m] * len(polys)
    uvs = uvs or auto_uv(ms[0], polys)
    W, key, keep = M[-1], next(serial), []
    for q, uv, mm in zip(polys, uvs, ms):
        pts, tc = [], []
        for p, t in zip(q, uv):
            if not pts or (p - pts[-1]).length > 1e-6:
                pts.append(p), tc.append(t)
        if len(pts) > 1 and (pts[0] - pts[-1]).length <= 1e-6:
            pts.pop(), tc.pop()
        if len(pts) >= 3 and newell(pts).length > 1e-9:
            keep.append(([W @ p for p in pts], tc, mm))
    every = [p for pts, _, _ in keep for p in pts]
    mid = sum(every, Vector()) / max(1, len(every))
    vol = sum((q[0] - mid).dot((q[i] - mid).cross(q[i + 1] - mid)) for q, _, _ in keep for i in range(1, len(q) - 1))
    for pts, tc, mm in keep:
        batch.append((key, mm, pts[::-1] if vol < 0 else pts, tc[::-1] if vol < 0 else tc, smooth))


def bc(p):
    return (p[0], -p[2], p[1])


def finish(fit):
    objs = []
    for name, (pivot, faces) in parts.items():
        piv = fit(pivot)
        index, verts, polys, uv, ids, slots, limit = {}, [], [], [], [], [], []
        for key, m, pts, tc, smooth in faces:
            ring = []
            for p in pts:
                k = (key, round(p.x, 5), round(p.y, 5), round(p.z, 5))
                if k not in index:
                    index[k] = len(verts)
                    verts.append(bc(fit(p) - piv))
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
        across = {}
        for p in me.polygons:
            for e in p.edge_keys:
                across.setdefault(e, []).append(p.normal.copy())
        hard = me.attributes.get('sharp_edge') or me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')
        flags = []
        for e in me.edges:
            ns = across[e.key]
            flags.append(len(ns) != 2 or ns[0].angle(ns[1], 0) > radians(limit[e.vertices[0]]))
        hard.data.foreach_set('value', flags)
        o = bpy.data.objects.new(name, me)
        o.location = bc(piv)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def export(stem, height, width=None):
    """Fit to the brief's height (and X width), feet on y = 0, then write the GLB."""
    pts = [p for _, faces in parts.values() for f in faces for p in f[2]]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    sy = height / (hi[1] - lo[1])
    sx = width / (hi[0] - lo[0]) if width else sy
    sz = (sx + sy) / 2
    cx = (hi[0] + lo[0]) / 2 if width else 0
    objs = finish(lambda p: Vector(((p[0] - cx) * sx, (p[1] - lo[1]) * sy, p[2] * sz)))
    for o in objs:
        o.data.calc_loop_triangles()
    count = sum(len(o.data.loop_triangles) for o in objs)
    print(f'BUILT {stem}: {count} tris, raw {[round(b - a, 2) for a, b in zip(lo, hi)]} low {lo[1]:.3f}, fit x{sx:.3f} y{sy:.3f}, {len(objs)} nodes')
    assert BUDGET[0] <= count <= BUDGET[1], (stem, count, [(o.name, len(o.data.loop_triangles)) for o in objs])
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
    n = len(rings[0])
    out = [[a[j - 1], a[j], b[j], b[j - 1]] for a, b in zip(rings, rings[1:]) for j in range(0 if wrap else 1, n)]
    return out + ([rings[0][::-1]] if caps[0] else []) + ([rings[-1]] if caps[1] else [])


def octa(w, d, c=.3):
    """Chamfered rectangle outline, half sizes w and d."""
    k = c * min(w, d) * 2 * .5
    return [(w, -d + k), (w, d - k), (w - k, d), (-w + k, d), (-w, d - k), (-w, -d + k), (-w + k, -d), (w - k, -d)]


def stack(m, levels, c=.45, smooth=35):
    """Chamfered column: levels of (y, half width, half depth[, z offset[, x offset]])."""
    piece(m, loft([[(x + (l[4] if len(l) > 4 else 0), l[0], z + (l[3] if len(l) > 3 else 0))
                    for x, z in octa(l[1], l[2], c)] for l in levels]), smooth=smooth)


def bx(m, x, y, z, w, h, d, bev=0.0):
    """Box about its centre, chamfered along its longest side."""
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
    piece(m, loft(rings))


def strut(m, p, q, w, d=None, bev=.012, over=0.0):
    p, q = Vector(p), Vector(q)
    v = q - p
    with frame((p + q) / 2, v):
        bx(m, 0, 0, 0, w, v.length + over * 2, d or w, bev)


def inset(poly, d):
    out = []
    for i, p in enumerate(poly):
        a, b, p = Vector(poly[i - 1]), Vector(poly[(i + 1) % len(poly)]), Vector(p)
        e, f = (p - a).normalized(), (b - p).normalized()
        n1, n2 = Vector((-e.y, e.x)), Vector((-f.y, f.x))
        out.append(tuple(p + (n1 + n2) * d / max(.45, 1 + n1.dot(n2))))
    return out


def ccw(poly):
    return poly if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(poly, poly[1:] + poly[:1])) > 0 else poly[::-1]


def ext(m, poly, z0, z1, bev=0.0, back=0.0, smooth=35):
    """Extrude an XY outline from z0 to z1, chamfering the front (and back) rim."""
    poly = ccw(poly)
    rings = [(inset(poly, back), z0), (poly, z0 + back)] if back else [(poly, z0)]
    rings += [(poly, z1 - bev), (inset(poly, bev), z1)] if bev else [(poly, z1)]
    piece(m, loft([[(x, y, z) for x, y in r] for r, z in rings]), smooth=smooth)


def edged(m, trim, poly, half, lip=.03, thin=.6, bev=.03):
    """Plate with a contrasting rim showing all the way round."""
    poly = ccw(poly)
    ext(trim, inset(poly, -lip), -half * thin, half * thin, bev * .4, bev * .4)
    ext(m, poly, -half, half, bev, bev)


def rect(x0, y0, x1, y1, c=0.0):
    if not c:
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]


def lathe(m, prof, n=8, turn=0.0, caps=(1, 1), smooth=None):
    """Spin a (y, radius) profile about local Y."""
    rings = [[(r * sin(a * tau / n + turn), y, r * cos(a * tau / n + turn)) for a in range(n)] for y, r in prof]
    piece(m, loft(rings, caps), smooth=smooth or (50 if n >= 8 else 35))


def ball(m, x, y, z, r, n=7, ry=None, rz=None, smooth=60):
    with at(x, y, z, s=(r, ry or r, rz or r)):
        lathe(m, [(-1, 0), (-.62, .78), (.12, 1), (.72, .7), (1, 0)], n, caps=(0, 0), smooth=smooth)


def spline(pts, step=3):
    """Catmull-Rom through tuples of any length."""
    P = [np.array(p, dtype=float) for p in pts]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for i in range(step):
            t = i / step
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


def tangents(pts, loop=False):
    k = len(pts)
    return [(pts[(i + 1) % k if loop else min(k - 1, i + 1)] - pts[i - 1 if loop else max(0, i - 1)]).normalized() for i in range(k)]


def tube(m, pts, r, n=6, loop=False, smooth=60, squash=1.0):
    """Round bar along a path; r is one radius or one per point, m one key or one per segment."""
    pts = [Vector(p) for p in pts]
    rad = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    tan = tangents(pts, loop)
    u = tan[0].orthogonal().normalized()
    rings = []
    for p, t, q in zip(pts, tan, rad):
        u = (u - t * u.dot(t)).normalized()
        w = t.cross(u)
        rings.append([p + (u * cos(j * tau / n) + w * sin(j * tau / n) * squash) * q for j in range(n)])
    if loop:
        best = min(range(n), key=lambda s: (rings[-1][s] - rings[0][0]).length)
        polys = loft(rings, (0, 0)) + [[rings[-1][(j - 1 + best) % n], rings[-1][(j + best) % n], rings[0][j], rings[0][j - 1]] for j in range(n)]
    else:
        polys = loft(rings)
    if isinstance(m, list):
        m = [k for k in m for _ in range(n)] + [m[0], m[-1]]
    piece(m, polys, smooth=smooth)


def ribbon(m, pts, w, t, out=(0, 0, 1)):
    """Flat strap along a path, facing out."""
    pts = [Vector(p) for p in pts]
    w = w if isinstance(w, (list, tuple)) else [w] * len(pts)
    rings = []
    for p, d, k in zip(pts, tangents(pts), w):
        s = d.cross(Vector(out)).normalized()
        o = s.cross(d)
        rings.append([p - s * k / 2 - o * t / 2, p + s * k / 2 - o * t / 2, p + s * k / 2 + o * t / 2, p - s * k / 2 + o * t / 2])
    piece(m, loft(rings))


def arc(m, r0, r1, h, a0=0.0, a1=tau, n=24, y=0.0):
    """Flat ring or arc about local Y. r0 may be a function of 0..1 along the arc: that makes crescents."""
    f = r0 if callable(r0) else (lambda t: r0)
    loop = a1 - a0 > tau - 1e-6
    rings = []
    for i in range(n if loop else n + 1):
        t = i / n
        a = a0 + (a1 - a0) * t
        rings.append([(q * sin(a), y + v, q * cos(a)) for q, v in ((f(t), -h / 2), (r1, -h / 2), (r1, h / 2), (f(t), h / 2))])
    if loop:
        rings.append(rings[0])
    piece(m, loft(rings, (0, 0) if loop else (1, 1)))


def crescent(m, r, thick, h, sweep=290, n=20):
    """Horned moon in the local XY plane, open at the top."""
    half = radians(sweep / 2)
    with at(rx=pi / 2):
        arc(m, lambda t: r - max(.004, thick * sin(pi * t)), r, h, -half, half, n)


def crystal(m, L, r, n=5, tip=.35, m2=None, flat=1.0, lean=0.0, sink=.08):
    """Cut gem growing along local +Y; flat squeezes X, lean drags the point along -Z."""
    big = dict(IOL='GEM_V', RUNE='GEM_C')         # broad facets need less light to keep their colour
    m, m2 = big.get(m, m), big.get(m2, m2)
    turn = pi / n if n != 4 else 0
    ring = lambda y, k: [(k * r * flat * sin(j * tau / n + turn), y, k * r * cos(j * tau / n + turn) - lean * (y / L) ** 2 * L) for j in range(n)]
    a, b, c = ring(-sink * L, .72), ring((1 - tip) * L, 1), (0, L, -lean * L)
    polys = loft([a, b], (1, 0)) + [[b[j - 1], b[j], c] for j in range(n)]
    piece([m] * (n + 1) + [m2 or m] * n, polys, smooth=5)


def cone(m, p, d, r, n=4):
    with frame(p, d):
        L = Vector(d).length
        lathe(m, [(-.06 * L, r), (L, 0)], n, caps=(1, 0), smooth=50)


def rock(m, x, y, z, r, h, n=6):
    a0, rings = rng.random() * tau, []
    for v, k in ((0, 1), (.55, .9), (1, .45)):
        rings.append([(x + r * k * rng.uniform(.8, 1.05) * sin(a0 + j * tau / n), y + h * v, z + r * k * rng.uniform(.8, 1.05) * cos(a0 + j * tau / n)) for j in range(n)])
    piece(m, loft(rings), smooth=25)


GLYPHS = dict(
    a=[((0, 0), (0, 1)), ((0, 1), (.5, .7)), ((0, .55), (.5, .25))], b=[((0, 0), (0, 1)), ((.5, 0), (.5, 1)), ((0, .75), (.5, .35))],
    c=[((.25, 0), (.25, 1)), ((0, .65), (.25, 1)), ((.5, .65), (.25, 1))], d=[((0, .1), (.5, .9)), ((0, .9), (.5, .1))],
    e=[((.5, 1), (0, .65)), ((0, .65), (.5, .35)), ((.5, .35), (0, 0))], f=[((0, 0), (0, 1)), ((0, 1), (.5, 1)), ((.5, 1), (.5, 0)), ((0, 0), (.5, 0))],
    g=[((.25, 0), (.25, 1)), ((0, .5), (.5, .5))])


def glyph(m, k, x, y, h, z=0.0, t=.014, w=.13):
    """Rune built from solid bars, foot at (x, y), readable from both sides when t is centred."""
    for a, b in GLYPHS[k]:
        a, b = Vector(a) * h + Vector((x - .25 * h, y)), Vector(b) * h + Vector((x - .25 * h, y))
        e = (b - a).normalized() * w * h / 2
        s = Vector((-e.y, e.x))
        ext(m, [tuple(q) for q in (a - e - s, b + e - s, b + e + s, a - e + s)], z, z + t)


def floppy(body, H, d, label='PARCH', shutter='STEEL', trim=None, back=False):
    """3.5 inch disk in the local XY plane, face toward +Z, shutter at the top; H is its half size."""
    c = .2 * H
    out = [(-H, -H), (H, -H), (H, H - c), (H - c, H), (-H, H)]
    ext(body, out, -d, d, .035 * H, .035 * H)
    if trim:
        ext(trim, inset(out, -.03 * H), -d * .45, d * .45, .012 * H, .012 * H)
    for sz in ((1, -1) if back else (1,)):
        with at(s=(1, 1, sz)):
            ext(shutter, rect(-.46 * H, .34 * H, .34 * H, 1.02 * H), d * .8, d + .05 * H, .015 * H)
            ext('ONYX', rect(.02 * H, .45 * H, .22 * H, .9 * H), d + .045 * H, d + .058 * H)
    ext(label, rect(-.72 * H, -.95 * H, .72 * H, -.06 * H, .06 * H), d * .8, d + .02 * H)
    for x in (-.86, .86):
        ext('ONYX', rect(x * H - .06 * H, -.92 * H, x * H + .06 * H, -.8 * H), d * .9, d + .012 * H)


# ---------------------------------------------------------------- 1. the Hacker Man

def avatar():
    part('Avatar_Sigil')
    lathe('ONYX', [(0, .74), (.05, .74), (.085, .66)], 12)
    arc('GOLD', .56, .61, .03, n=24, y=.09)
    with at(0, .09, 0, rx=-pi / 2):
        for k in range(8):
            with at(rz=k * tau / 8):
                glyph('RUNE', 'abcdefgd'[k], 0, .38, .12, 0, .015)
    for k in range(6):
        a = k * tau / 6 + .3
        with frame((.68 * sin(a), .02, .68 * cos(a)), (.5 * sin(a), 1, .5 * cos(a))):
            crystal('ONYX', .22 + .1 * (k % 2), .06, 4, .5, 'IOL')

    part('Avatar_Robe', (0, 1.2, 0))
    n = 22
    prof = [(.62, .22, .20, 0), (.40, .72, .64, .10), (.66, .60, .53, .10), (.95, .47, .40, .09), (1.25, .35, .29, .06),
            (1.55, .42, .30, .04), (1.84, .52, .31, .02), (2.02, .46, .26, 0), (2.14, .2, .16, 0)]
    rings = []
    for i, (y, rx, rz, amp) in enumerate(prof):
        ring = []
        for j in range(n):
            a, k = j * tau / n, 1 + amp * (-1) ** j
            drop = (-.17 if j % 2 == 0 else .07) + .05 * sin(3 * a) if i == 1 else 0
            ring.append((rx * k * sin(a), y + drop, rz * k * cos(a)))
        rings.append(ring)
    polys = loft(rings)
    piece(['ONYX'] * n + ['FOLD' if (j // 1) % 2 and i < 4 else 'ROBE' for i in range(1, len(prof) - 1) for j in range(n)] + ['ONYX', 'ROBE'], polys, smooth=25)
    with frame((0, .62, 0), (0, -1, 0)):          # the core that holds it off the ground
        crystal('IOL', .46, .13, 6, .75, 'RUNE')
    front = [(0, .36, .72), (0, .66, .60), (0, .95, .455), (0, 1.25, .325), (0, 1.55, .325), (0, 1.84, .33), (0, 2.0, .28)]
    ribbon('IRON', front, [.30, .27, .23, .19, .22, .26, .2], .05)
    for s in (-1, 1):
        ribbon('GOLD', [(s * w, y, z + .012) for (_, y, z), w in zip(front, [.155, .14, .12, .10, .115, .135, .10])], .028, .06)
    ribbon('RUNE', [(x, y, z + .024) for x, y, z in front[:-1]], .026, .02)
    for y, z in ((.52, .675), (.82, .54), (1.62, .345), (1.78, .345)):
        with at(0, y, z, rz=pi / 4):
            bx('RUNE', 0, 0, .012, .085, .085, .03)
    with at(0, 1.27, 0, s=(1, 1, .84)):
        lathe('GOLD', [(-.05, .385), (-.03, .41), (.03, .41), (.05, .385)], 16)
    with at(0, 1.27, .36):                        # belt buckle: one small disk
        floppy('ONYX', .1, .03, 'RUNE', 'GOLD')
    for s in mirrored():                          # blade pauldrons
        for dy, k, rz in ((0, 1, 0), (-.13, .78, -.28)):
            with at(.27, 1.92 + dy, 0, rz=rz, s=k):
                edged('ROBE', 'GOLD', [(-.05, .06), (.28, .2), (.86, .62), (.62, .12), (.42, -.15), (.12, -.18)], .19, .028, .55, .05)
        ribbon('RUNE', [(.36, 2.0, .185), (.62, 2.12, .185), (.86, 2.31, .13)], [.03, .024, .012], .03)

    part('Avatar_Head', (0, 2.2, 0))
    half = [(0, 1.12), (.40, .74), (.76, .32), (.88, -.15), (.70, -.6), (.34, -.92)]
    full = half + [(-x, y) for x, y in half[:0:-1]]
    shape = lambda k, z, lift=0: [(x * .30 * k, (y * .37 + lift * max(0, y)) * k, z) for x, y in full]
    with at(0, 2.38, .04):
        hood = [shape(.6, .06), shape(.80, .30, .02), shape(1.0, .34, .05), shape(1.12, .12, .02), shape(1.05, -.10), shape(.74, -.27), shape(.3, -.35)]
        polys = loft(hood)
        k = len(full)
        piece(['ONYX'] * k + ['FOLD'] * k + ['ROBE'] * (k * 4) + ['ONYX', 'ROBE'], polys, smooth=30)
        tube('GOLD', shape(1.0, .35, .05), .02, 4, loop=True)
        ribbon('GOLD', [(0, .47, .28), (0, .435, .1), (0, .40, -.1), (0, .28, -.28)], .035, .03, (0, 1, 0))
        mask = [(0, .25), (.13, .215), (.19, .07), (.145, -.12), (0, -.29), (-.145, -.12), (-.19, .07), (-.13, .215)]
        ext('MASK', mask, .10, .30, .05)
        for s in mirrored():
            ext('ONYX', [(.028, .012), (.135, .085), (.125, .03), (.045, -.03)], .29, .312)
            ext('RUNE', [(.055, .012), (.115, .055), (.108, .034), (.06, -.006)], .31, .318)
            ext('ONYX', [(.045, -.075), (.062, -.075), (.05, -.165), (.036, -.165)], .29, .310)
        ext('ONYX', [(-.008, .2), (.008, .2), (.008, -.21), (-.008, -.21)], .29, .310)
        ext('GOLD', [(0, .20), (.036, .15), (0, .10), (-.036, .15)], .30, .325, .008)

    for side, s in (('L', 1), ('R', -1)):
        part('Avatar_Arm' + side, (s * .5, 1.92, 0))
        with at(s=(s, 1, 1)):
            path = [(.42, 1.92, 0), (.70, 1.72, .04), (.95, 1.55, .18), (1.14, 1.63, .42)]
            tube(['ROBE', 'ROBE', 'FOLD'], path, [.15, .16, .2, .27], 9, smooth=40)
            d = Vector(path[3]) - Vector(path[2])
            with frame(path[3], d):
                lathe('GOLD', [(-.045, .272), (-.03, .29), (.02, .292), (.03, .27)], 9)
                lathe('ONYX', [(.02, .235), (.034, .235)], 9)
            with at(1.18, 1.70, .52, ry=-.3):
                bx('IRON', 0, .02, 0, .13, .08, .2, .02)
                for k in range(4):
                    x = -.075 + k * .05
                    tube(['IRON', 'IRON', 'RUNE'], [(x, .03, .06), (x * 1.5, .07, .17), (x * 1.8, .17, .22), (x * 1.6, .27, .18)], [.024, .021, .016, .002], 4)
                tube(['IRON', 'RUNE'], [(-.06, .03, -.04), (-.16, .12, .02), (-.15, .24, .05)], [.024, .018, .002], 4)
        part('Avatar_Cube' + side, (s * 1.2, 2.1, .56))
        with at(s * 1.2, 2.1, .56, ry=.6, rx=.6):
            bx('IOL' if s > 0 else 'RUNE', 0, 0, 0, .13, .13, .13)
            for e in (-1, 1):
                for ax in range(3):
                    p = [0, 0, 0]
                    p[ax] = e * .10
                    w = [.075] * 3
                    w[ax] = .03
                    bx('GOLD', *p, *w)

    part('Avatar_FloppyHalo', (0, 2.24, -.5))
    H = 1.08
    with at(0, 2.24, -.5, rx=-.10, rz=-.21):
        floppy('GOLD', H, .07, 'ONYX', 'STEEL', 'BRASS', back=True)
        with at(rx=pi / 2):
            arc('ONYX', .1, .70, .03, n=28, y=.075)
            arc('RUNE', .655, .69, .05, n=28, y=.075)
            arc('GOLD', .50, .53, .05, n=24, y=.075)
            arc('BRASS', .14, .40, .06, n=20, y=-.075)
            lathe('IRON', [(-.13, .1), (-.05, .1)], 8)
        for k, x in enumerate((-.62, -.44, .46, .62)):
            glyph('RUNE', 'aefc'[k], x, -.86, .15, .088, .015)
        for y in (-.35, .02, .36):
            for x in (-.83, .83):
                ext('IOL', rect(x - .035, y - .1, x + .035, y + .1, .02), .06, .085)

    for name, y, r, rx, rz, m, m2 in (('Avatar_RuneRingLow', .74, 1.04, .20, .16, 'RUNE', 'IOL'), ('Avatar_RuneRingHigh', 1.22, .84, -.24, -.16, 'IOL', 'RUNE')):
        part(name, (0, y, 0))
        with at(0, y, 0, rx=rx, rz=rz):
            for k in range(3):
                a = k * tau / 3 + y
                arc(m, r - .018, r + .018, .035, a, a + 1.65, 10)
                with at(ry=a + 1.87, z=0):
                    with at(0, 0, r, rz=pi / 4):
                        bx('GOLD', 0, 0, 0, .085, .085, .04)
                for j in range(4):
                    with at(ry=a + .2 + j * .42):
                        with at(0, .05, r):
                            glyph(m2, 'abcdefg'[(j * 3 + k) % 7], 0, 0, .14, -.008, .016)
    part('Avatar_Bits', (0, 1.6, 0))
    for k in range(12):
        a, r = k * 2.4, rng.uniform(.85, 1.2)
        with at(r * sin(a), rng.uniform(.35, 1.4), r * cos(a) * .8, ry=a):
            s = rng.uniform(.035, .07)
            bx(('RUNE', 'IOL', 'ONYX')[k % 3], 0, 0, 0, s, s, s)
    export('boss_hacker_avatar_v4', 3.2)


# ---------------------------------------------------------------- 2. the Amethyst Basin Wyrm

def snout(m, levels, smooth=32):
    """Head shape along +Z: (z, half width, top, bottom)."""
    piece(m, loft([[(w * .5, t, z), (w, t * .4, z), (w * .96, -b * .5, z), (w * .6, -b, z),
                    (-w * .6, -b, z), (-w * .96, -b * .5, z), (-w, t * .4, z), (-w * .5, t, z)] for z, w, t, b in levels]), smooth=smooth)


def wyrm():
    # position, dorsal direction, radius: tail tip, once round the floor, over itself, up into the neck
    ctrl = [(-2.35, 1.12, .35, .4, 1, 0, .03), (-2.2, .62, .60, .5, 1, 0, .09), (-1.65, .27, .98, .2, 1, 0, .17),
            (-.75, .28, 1.22, 0, 1, .2, .25), (.4, .33, 1.12, 0, 1, .2, .32), (1.25, .38, .5, .2, 1, 0, .37),
            (1.25, .41, -.5, .2, 1, 0, .40), (.35, .44, -1.05, 0, 1, -.2, .43), (-.7, .52, -.9, -.1, 1, -.2, .44),
            (-1.15, .80, -.2, -.3, 1, 0, .41), (-.72, 1.05, .32, -.4, 1, -.3, .38), (-.05, 1.20, .52, -.7, .7, -.5, .38),
            (.24, 1.52, .54, -.8, .05, -.6, .335), (.12, 1.86, .34, -.75, .1, -.65, .295), (.14, 2.14, .28, -.65, .6, -.5, .27),
            (.54, 2.22, .60, -.4, 1, -.4, .25)]
    pts = spline(ctrl, 4)
    for _ in range(12):                           # ease the bends so the inside of a coil never folds
        pts = [pts[0]] + [(a + 2 * b + c) / 4 for a, b, c in zip(pts, pts[1:], pts[2:])] + [pts[-1]]
    pos = [Vector(p[:3]) for p in pts]
    tan = tangents(pos)
    up = []
    for p, t in zip(pts, tan):
        h = Vector(p[3:6])
        up.append((h - t * h.dot(t)).normalized())
    rad = [max(.02, p[6]) for p in pts]

    part('Wyrm_Body')
    n, rings, uvs, ms, run = 12, [], [], [], [0]
    for i, (p, t, u, r) in enumerate(zip(pos, tan, up, rad)):
        w = t.cross(u)
        ring = []
        for j in range(n):
            a = j * tau / n
            q = r * (1 if cos(a) > -.4 or i % 2 else .9)
            ring.append(p + u * cos(a) * q + w * sin(a) * q * 1.04)
        rings.append(ring)
        if i:
            run.append(run[-1] + (p - pos[i - 1]).length)
    for i in range(len(rings) - 1):
        for j in range(n):
            a = (j - .5) * tau / n
            ms.append('BELLY' if cos(a) < -.6 else 'SLATE')
            k = 2 * max(.4, rad[i])
            uvs.append([((j - 1) / n * 2, run[i] / 1.3), (j / n * 2, run[i] / 1.3), (j / n * 2, run[i + 1] / 1.3), ((j - 1) / n * 2, run[i + 1] / 1.3)])
    polys = loft(rings)
    uvs += [[(0, 0)] * n] * 2
    piece(ms + ['SLATE', 'SLATE'], polys, uvs, smooth=50)
    for i in range(7, len(pos) - 2, 2):           # overlapping shoulder scutes
        p, t, u, r = pos[i], tan[i], up[i], rad[i]
        w = t.cross(u)
        for s in (-1, 1):
            o = u * cos(.78) + w * s * sin(.78)
            with frame(p + o * r * .93 + t * r * .4, -t + o * .16, o):
                k = r * .62
                ext('SCUTE', [(-k, 0), (k, 0), (k * 1.05, k * .9), (0, k * 2.1), (-k * 1.05, k * .9)], 0, .07, .03)

    part('Wyrm_Crest')
    top = len(pos) - 2
    for i in range(3, top, 2):
        p, t, u, r = pos[i], tan[i], up[i], rad[i]
        f = i / top
        L = (.20 + 1.45 * r) * (1.12 if i % 4 == 1 else .78) * (1 + .25 * max(0, f - .6))
        w = t.cross(u)
        with frame(p + u * r * .85, u - t * .42, t):
            crystal('AMETHYST' if f < .75 else 'IOL', L, .13 + r * .3, 4, .72, 'IOL' if f < .5 else 'RUNE', .38, .28)
        if i % 4 == 1 and i > 10:
            for s in (-1, 1):
                with frame(p + (u * .85 + w * s * .5) * r * .9, u * .8 + w * s * .75 - t * .5, t):
                    crystal('AMETHYST', L * .55, .06 + r * .16, 4, .6, 'IOL', .55, .15)
    with at(*pos[0]):
        for d, L in (((-.35, 1, 0), .55), ((-1, .45, .25), .42), ((.45, .8, -.3), .36), ((-.2, .4, 1), .3)):
            with frame((0, -.05, 0), d):
                crystal('IOL', L, .09, 5, .55, 'RUNE')

    fwd = Vector((.62, -.20, .76))
    part('Wyrm_Head', pos[-1])
    with frame(pos[-1] + Vector((.04, .0, .05)), (.12, 1, .15), fwd, 1.12):
        snout('SCUTE', [(-.34, .17, .17, .17), (-.1, .27, .25, .17), (.12, .27, .25, .10), (.34, .18, .15, .07), (.62, .15, .13, .06), (.78, .08, .06, .04)])
        for s in mirrored():
            tube('SLATE', [(.09, .13, .60), (.17, .20, .34), (.26, .30, .08), (.31, .33, -.22)], [.03, .055, .07, .02], 5)
            ball('RUNE', .222, .125, .235, .062, 6, .042, .085)
            horn = [(.15, .2, -.06), (.27, .40, -.26), (.42, .48, -.56), (.52, .58, -.86), (.50, .74, -1.10)]
            tube(['SCUTE', 'AMETHYST', 'IOL', 'RUNE'], horn, [.10, .088, .068, .042, .004], 6, smooth=30)
            tube(['SCUTE', 'IOL', 'RUNE'], [(.22, .02, -.12), (.42, .0, -.3), (.56, .08, -.52), (.6, .24, -.7)], [.065, .05, .032, .003], 5, smooth=30)
            for k, d in enumerate(((.7, -.5, -.5), (.75, -.15, -.8), (.45, -.8, -.5))):
                with frame((.2, -.08 - .04 * (k == 2), -.12), d):
                    crystal('AMETHYST', .34 - .05 * k, .055, 4, .6, 'IOL', .5)
            for k in range(6):
                z = .20 + k * .1
                cone('TOOTH', (.215 - .024 * k, -.055, z), (.01, -.10 - .05 * (k in (1, 4)), .02), .024)
            tube(['IOL', 'RUNE', 'RUNE'], [(.1, .0, .70), (.34, -.12, .84), (.52, -.02, .70), (.62, .2, .5)], [.022, .018, .013, .002], 4)
            ball('IOL', .06, .075, .735, .02, 5)
        for z, L in ((.60, .2), (.42, .28), (.2, .36)):
            with frame((0, .11 + (.6 - z) * .22, z), (0, 1, -.55), (0, 0, 1)):
                crystal('IOL', L, .055, 4, .7, 'RUNE', .5)
        ball('IOL', 0, -.09, .10, .15, 7, .07, .32)
    part('Wyrm_Jaw', pos[-1])
    with frame(pos[-1] + Vector((.04, .0, .05)), (.12, 1, .15), fwd, 1.12):
        with at(0, -.13, -.08, rx=.42):
            snout('SCUTE', [(-.1, .18, .06, .08), (.12, .21, .05, .09), (.38, .155, .04, .075), (.62, .115, .035, .06), (.76, .05, .03, .03)])
            snout('BELLY', [(-.08, .12, -.05, .115), (.36, .10, -.05, .10), (.66, .05, -.03, .07)])
            snout('WINE', [(.05, .09, .07, 0), (.35, .08, .09, 0), (.55, .03, .08, 0)])
            for s in mirrored():
                for k in range(5):
                    cone('TOOTH', (.175 - .023 * k, .035, .24 + k * .105), (.01, .09 + .05 * (k == 3), 0), .022)
                cone('SCUTE', (.10, -.06, .1), (.12, -.2, -.12), .05)

    part('Wyrm_Basin')
    for x, z, r in ((-1.75, .35, .3), (-.2, 1.65, .24), (1.72, .95, .26), (1.75, -.75, .32), (-1.35, -1.25, .34), (.2, .05, .5)):
        rock('ONYX', x, 0, z, r, r * .75)
        for k in range(3):
            a = rng.random() * tau
            with frame((x + .12 * sin(a), r * .3, z + .12 * cos(a)), (.5 * sin(a), 1, .5 * cos(a))):
                crystal('AMETHYST', r * (1.9 - .45 * k), .085 - .012 * k, 5, .4, 'IOL')
    export('boss_amethyst_wyrm_v4', 2.8, 4.2)


# ---------------------------------------------------------------- 3. the Astral Archon Sentinel

def limb(shoulder, elbow, wrist, r):
    """Marble arm with brass joints; ends in a gauntleted fist at the wrist."""
    s, e, w = map(Vector, (shoulder, elbow, wrist))
    tube('MARBLE', [s, s.lerp(e, .5), e], [r * .9, r, r * .75], 7)
    ball('GOLD', *e, r * 1.12, 8)
    with frame(e, w - e):
        L = (w - e).length
        lathe('MARBLE', [(.06, r * .8), (L * .4, r * 1.22), (L * .82, r * .9)], 8)
        lathe('GOLD', [(L * .74, r * 1.08), (L * .80, r * 1.2), (L * .88, r * 1.05)], 8)
        lathe('BRASS', [(L * .18, r * 1.05), (L * .22, r * 1.14), (L * .27, r * 1.14)], 8)
        stack('BRASS', [(L * .86, r * .75, r * .75), (L * 1.0, r * 1.0, r * .95), (L * 1.18, r * .85, r * .8)])


def archon():
    part('Archon_Body')
    for s in mirrored():
        with at(.27, 0, 0, ry=.16):
            stack('MARBLE', [(0, .14, .25, .07), (.08, .14, .25, .07), (.17, .10, .14, 0)])
            stack('GOLD', [(0, .115, .07, .31), (.075, .11, .07, .30), (.12, .07, .03, .27)])
            stack('MARBLE', [(.14, .085, .095), (.32, .125, .135, -.02), (.52, .12, .125, -.01), (.62, .09, .1)])
            stack('BRASS', [(.13, .105, .115), (.19, .115, .125), (.22, .10, .11)])
            ext('GOLD', [(0, .24), (.06, .42), (.085, .62), (0, .76), (-.085, .62), (-.06, .42)], .08, .165, .03)
            ext('RUNE', [(0, .36), (.022, .47), (0, .60), (-.022, .47)], .155, .178)
        tube('MARBLE', [(.26, .66, .02), (.21, .88, .03), (.15, 1.12, 0)], [.10, .14, .13], 8)
        ball('GOLD', .262, .655, .02, .115, 8)
        for k, (a, L) in enumerate(((.62, .50), (1.45, .56), (2.35, .5))):   # tassets
            with at(0, 1.16, 0, ry=a):
                with at(0, 0, .25, rx=-.24):
                    edged('MARBLE' if k != 1 else 'MARBLE2', 'GOLD', [(-.12, .04), (.12, .04), (.15, -L * .6), (0, -L), (-.15, -L * .6)], .026, .018, .5, .012)
    stack('GOLD', [(1.05, .20, .17), (1.12, .27, .22), (1.2, .27, .22), (1.25, .2, .17)])
    with at(0, 1.13, .235, rx=-.10):
        edged('BLUE', 'GOLD', [(-.12, .04), (.12, .04), (.15, -.55), (0, -.72), (-.15, -.55)], .018, .018, .6, .006)
        with at(0, -.30, .022):
            crescent('GOLD', .085, .035, .02, 270, 12)
            ext('RUNE', [(0, .08), (.025, 0), (0, -.08), (-.025, 0)], -.005, .015)
        glyph('GOLD', 'c', 0, -.56, .11, .016, .012)
    ball('RUNE', 0, 1.31, 0, .125, 8)                                      # the turning waist
    for y in (1.255, 1.365):
        lathe('BRASS', [(y - .02, .16), (y, .18), (y + .02, .16)], 10)
    stack('MARBLE', [(1.38, .18, .15), (1.55, .30, .22), (1.80, .43, .27), (1.95, .38, .22), (2.02, .2, .14)], .5)
    stack('BRASS', [(1.36, .17, .14), (1.42, .225, .185), (1.46, .235, .19)])
    for s in mirrored():                                                   # gold ribs and collar
        ribbon('GOLD', [(.06, 1.44, .205), (.2, 1.58, .235), (.30, 1.78, .268), (.24, 1.93, .235), (.10, 2.0, .165)], [.03, .04, .045, .04, .03], .035)
        ribbon('BRASS', [(.05, 1.44, -.205), (.2, 1.62, -.24), (.28, 1.85, -.26), (.12, 1.99, -.18)], .04, .03, (0, 0, -1))
    with at(0, 1.76, .262):
        with at(rx=pi / 2):
            arc('GOLD', .095, .13, .05, n=16)
            lathe('RUNE', [(-.02, .1), (.02, .1), (.07, .045)], 8)
        for k in range(8):
            with at(rz=k * tau / 8):
                ext('GOLD', [(-.022, .12), (.022, .12), (0, .22 if k % 2 == 0 else .175)], -.03, .012)
    for s in mirrored():                                                   # pauldrons
        with at(.55, 1.96, 0, rz=-.35):
            lathe('MARBLE', [(-.10, .22), (.02, .225), (.12, .16), (.17, .04)], 10)
            lathe('GOLD', [(-.13, .22), (-.11, .245), (-.06, .245), (-.05, .22)], 10)
            with at(0, .14, 0):
                crescent('GOLD', .12, .05, .04, 220, 12)
        ball('BRASS', .40, 1.60, .06, .115, 8)

    part('Archon_Head', (0, 2.05, 0))
    lathe('GOLD', [(1.98, .12), (2.04, .13), (2.08, .085), (2.16, .085)], 8)
    stack('MARBLE', [(2.11, .06, .08, .03), (2.18, .115, .13, .015), (2.32, .14, .15), (2.43, .125, .13, -.01), (2.49, .06, .07, -.02)], .55)
    with at(0, 2.31, .10):
        ext('MARBLE', [(0, -.21), (.07, -.13), (.105, .02), (.09, .13), (-.09, .13), (-.105, .02), (-.07, -.13)], 0, .085, .03)
        for s in mirrored():
            ext('ONYX', [(.018, -.005), (.085, .02), (.082, .05), (.02, .028)], .07, .092)
            ext('RUNE', [(.028, .006), (.078, .026), (.076, .042), (.03, .024)], .088, .097)
            ext('GOLD', [(.015, .04), (.095, .068), (.095, .085), (.015, .06)], .07, .1)
        ext('GOLD', [(-.012, .05), (.012, .05), (.018, -.07), (0, -.085), (-.018, -.07)], .07, .108, .008)
        ext('IOL', [(0, .165), (.024, .11), (0, .07), (-.024, .11)], .07, .112, .01)
    lathe('GOLD', [(2.405, .15), (2.42, .165), (2.45, .165), (2.465, .145)], 10)
    for k in range(-3, 4):
        with at(0, 2.42, -.06, rz=-k * .40):
            ext('GOLD', [(-.03, .09), (.03, .09), (.02, .2), (0, .40 - .035 * abs(k)), (-.02, .2)], -.02, .02, .008)

    for side, s in (('L', 1), ('R', -1)):
        part('Archon_ArmUpper' + side, (s * .55, 1.92, 0))
        with at(s=(s, 1, 1)):
            limb((.55, 1.90, 0), (.88, 1.60, .02), (1.0, 1.60, .34), .098)
        part('Archon_ArmLower' + side, (s * .40, 1.60, .06))
        with at(s=(s, 1, 1)):
            limb((.40, 1.58, .08), (.60, 1.24, .20), (.27, 1.17, .50), .078)
            for k in range(3):                                             # open palm under the orb
                a = -.5 + k * .5
                tube('GOLD', [(.23, 1.19, .55), (.20 - .02 * k, 1.21 + .01 * k, .62 - .07 * k), (.155, 1.29, .66 - .08 * k)], [.024, .02, .008], 4)
        part('Archon_Halberd' + side, (s * 1.0, 1.60, .40))
        with at(s * 1.0, 0, .40, s=(s, 1, 1)):
            with at(rz=-.045, x=-.07):
                lathe('BLUE', [(.10, .03), (2.30, .03)], 7)
                lathe('GOLD', [(0, .012), (.10, .05), (.16, .042), (.2, .032)], 7)
                for y in (.75, 1.25, 1.95):
                    lathe('GOLD', [(y - .035, .034), (y - .015, .046), (y + .015, .046), (y + .035, .034)], 7)
                with at(0, 2.28, 0):
                    lathe('GOLD', [(-.16, .035), (-.12, .06), (.12, .06), (.17, .035)], 7)
                    axe = [(.03, -.13), (.13, -.17), (.24, -.34), (.38, -.20), (.44, .0), (.40, .20), (.27, .38), (.14, .19), (.03, .13)]
                    ext('RUNE', axe, -.014, .014, .006, .006)
                    ext('GOLD', [(.02, -.10), (.13, -.12), (.23, -.24), (.32, -.14), (.35, .0), (.33, .15), (.245, .27), (.14, .13), (.02, .10)], -.03, .03, .012, .012)
                    for e in (-.036, .024):
                        ext('RUNE', [(.14, 0), (.21, .06), (.28, 0), (.21, -.06)], e, e + .012)
                    ext('GOLD', [(-.02, -.08), (-.16, -.03), (-.30, -.13), (-.20, .05), (-.02, .08)], -.025, .025, .01, .01)
                    with at(0, .14, 0):
                        crystal('RUNE', .52, .072, 4, .75, None, .45)
    part('Archon_Orb', (0, 1.36, .58))
    ball('IOL', 0, 1.36, .58, .115, 9)
    for rx, rz in ((.5, .3), (-.7, .9)):
        with at(0, 1.36, .58, rx=rx, rz=rz):
            arc('GOLD', .155, .175, .02, n=20)
    part('Archon_CrescentBack', (0, 2.05, -.32))
    with at(0, 2.05, -.34):
        crescent('GOLD', .72, .20, .06, 300, 24)
        crescent('RUNE', .53, .025, .03, 250, 14)
        for k in range(-3, 4):
            a = k * .52
            with at(.80 * sin(a), -.80 * cos(a), 0, rz=a):
                ext('GOLD', [(0, -.10), (.035, 0), (0, .06), (-.035, 0)], -.02, .02, .008)
    part('Archon_CrescentOrbit', (0, 1.02, 0))
    with at(0, .98, 0, rx=.20, rz=-.20):
        arc('GOLD', lambda t: .80 - max(.004, .13 * sin(pi * t)), .80, .035, -2.5, 2.5, 24)
        for a in (-1.6, -.8, 0, .8, 1.6):
            with at(.735 * sin(a), .018, .735 * cos(a), ry=a):
                with at(rx=-pi / 2, rz=pi / 4):
                    bx('RUNE', 0, 0, 0, .05, .05, .02)
        ball('RUNE', 0, 0, -.76, .07, 7)
    export('boss_astral_archon_v4', 2.9)


# ---------------------------------------------------------------- 4. the Elder Fen Bog-Titan

def dome(az, el, lift=0.0):
    k = 1 + lift
    return Vector((1.32 * k * cos(el) * sin(az), .74 + .80 * k * sin(el), 1.46 * k * cos(el) * cos(az)))


def scute(m, top, corners, lift, peak):
    """Raised shell plate over a patch of the dome, given as (azimuth, elevation) corners."""
    c = (sum(a for a, _ in corners) / len(corners), sum(e for _, e in corners) / len(corners))
    crown = max(a for a, _ in corners) - min(a for a, _ in corners) > pi   # circles the pole
    if crown:
        c = (0, pi / 2)
    ring = lambda k, h: [dome(a if crown else c[0] + (a - c[0]) * k, c[1] + (e - c[1]) * k, h) for a, e in corners]
    a, b, d = ring(1, -.04), ring(.97, lift * .7), ring(.74, lift)
    apex = dome(*c, peak)
    n = len(corners)
    polys = loft([a, b, d], (1, 0)) + [[d[j - 1], d[j], apex] for j in range(n)]
    piece([m] * (2 * n + 1) + [top] * n, polys, smooth=20)


def little_lantern(x, y, z, s=1.0):
    with at(x, y, z, s=s):
        lathe('IRON', [(-.05, .085), (-.035, .095), (.05, .015)], 5)
        lathe('HONEY', [(-.20, .055), (-.05, .078)], 5, caps=(0, 0))
        lathe('IRON', [(-.24, .03), (-.20, .07)], 5)


def titan():
    part('Titan_Shell')
    n, rows = 16, [(-.16, .92), (0, 1), (.3, 1), (.62, 1), (.95, 1), (1.3, 1), (pi / 2, 1)]
    rings = [[Vector((p.x * k, p.y, p.z * k)) for p in (dome(j * tau / n, e, -.02) for j in range(n))] for e, k in rows]
    piece('HIDE2', loft(rings), smooth=50)
    piece('HIDE', loft([[(.92 * cos(a) , y, 1.05 * sin(a)) if y < .5 else (1.18 * cos(a), y, 1.3 * sin(a)) for a in [j * tau / 12 for j in range(12)]] for y in (.40, .68)]), smooth=30)
    scute('COBBLE', 'COBBLE', [(k * tau / 6, 1.2) for k in range(6)], .09, .12)
    for k in range(8):
        a, w = k * tau / 8, tau / 16 * .95
        scute('COBBLE', 'MOSS' if k in (1, 4, 6) else 'COBBLE', [(a - w, .66), (a, .62), (a + w, .66), (a + w * .92, 1.13), (a - w * .92, 1.13)], .10, .17)
    for k in range(12):
        a, w = (k + .5) * tau / 12, tau / 24 * .95
        scute('COBBLE', 'MOSS' if k % 5 == 1 else 'COBBLE', [(a - w, .15), (a, .12), (a + w, .15), (a + w * .97, .59), (a, .57), (a - w * .97, .59)], .10, .18)
    for k in range(18):                           # upturned rim plates
        a, w = k * tau / 18, tau / 36 * .96
        scute('TRIM', 'TRIM', [(a - w, -.20), (a + w, -.20), (a + w, .10), (a - w, .10)], .13, .17)
    for a, e, r in ((.35, .62, .24), (1.7, .4, .28), (2.6, .7, .26), (3.7, .35, .3), (4.6, .72, .28), (5.6, .42, .3), (.9, .1, .22), (4.2, .08, .22)):
        p = dome(a, e, .12)
        with frame(p, p - Vector((0, .35, 0))):
            lathe('MOSS', [(-.08, r * .9), (.03, r), (.11, 0)], 7, caps=(1, 0), smooth=60)
        for k in range(3):
            q = dome(a + (k - 1) * .13, max(.02, e - .16), .15)
            cone('MOSS', q, (q.x * .06, -.24 - .07 * (k == 1), q.z * .06), .055, 4)
    for a, e in ((.75, .38), (2.0, .5), (5.2, .25), (5.45, .3), (3.1, .3), (1.0, .42)):
        p = dome(a, e, .13)
        with frame(p, (p.x * .3, 1, p.z * .3), s=rng.uniform(.9, 1.5)):
            lathe('PARCH', [(-.03, .024), (.10, .016)], 4)
            lathe('RUNE', [(.085, .075), (.13, .05), (.15, 0)], 6, caps=(1, 0))

    part('Titan_Legs')
    for s in mirrored():
        for zz, out in ((1.02, 1), (-1.0, -1)):
            tube(['HIDE', 'HIDE', 'HIDE', 'HIDE2'], [(.80, .74, zz * .8), (1.12, .58, zz * .98), (1.26, .34, zz * 1.06), (1.29, .14, zz * 1.09), (1.29, 0, zz * 1.09)], [.36, .37, .30, .31, .36], 10, smooth=40)
            with at(1.29, 0, zz * 1.09):
                for k in range(4):
                    a = (.05 + k * .52) if out > 0 else (pi - .05 - k * .52)
                    with at(ry=a, y=.0):
                        stack('TOOTH', [(0, .068, .11, .36), (.17, .035, .04, .31)])
                with at(0, .30, 0, ry=.6 * out):
                    for k in range(3):
                        with at(ry=k * .75 - .1):
                            with at(0, .02 + .08 * (k % 2), .27, rx=.25):
                                ext('COBBLE', [(-.11, .12), (.11, .12), (.08, -.10), (-.08, -.10)], 0, .07, .025)
    tube('HIDE', [(0, .62, -1.3), (0, .48, -1.62), (.08, .40, -1.9), (.12, .46, -2.1)], [.2, .14, .08, .01], 7)

    part('Titan_Head', (0, .82, 1.3))
    tube('HIDE', [(0, .66, 1.05), (0, .70, 1.42), (0, .82, 1.72), (0, .94, 1.92)], [.36, .30, .27, .27], 10, smooth=40)
    for z, y, r in ((1.42, .70, .315), (1.58, .76, .30), (1.74, .83, .285)):
        with frame((0, y, z), (0, .4, 1)):
            lathe('HIDE2', [(-.035, r * .95), (0, r * 1.05), (.035, r * .95)], 10)
    with at(0, 1.0, 1.98, rx=.10, s=1.1):
        snout('HIDE', [(-.24, .22, .20, .2), (-.04, .33, .30, .22), (.20, .32, .27, .12), (.40, .23, .17, .07), (.50, .16, .11, .05)])
        snout('TOOTH', [(.36, .215, .13, .10), (.50, .175, .13, .13), (.61, .09, .07, .24), (.645, .03, .0, .28)])
        with at(0, -.13, -.05, rx=.20):
            snout('HIDE2', [(-.1, .24, .05, .1), (.2, .25, .04, .1), (.42, .15, .03, .08), (.52, .07, .03, .05)])
        ext('COALS', rect(-.18, -.13, .18, -.02), .1, .36)
        for s in mirrored():
            ball('HONEY', .275, .10, .24, .062, 7)
            with at(.24, .20, .20, ry=.5, rx=-.2, rz=-.35):
                stack('COBBLE', [(-.045, .13, .13), (.03, .15, .15), (.09, .08, .10)])
            tube('BARK', spline([(.20, .24, -.02), (.38, .46, -.14), (.62, .56, -.12), (.72, .80, -.02)], 2), [.075, .068, .06, .05, .04, .025, .005], 6)
            tube('BARK', [(.44, .50, -.14), (.46, .68, -.24), (.40, .84, -.26)], [.045, .03, .004], 5)
            tube('BARK', [(.60, .55, -.12), (.80, .54, -.02), (.92, .64, .04)], [.04, .025, .004], 5)
            for k in range(3):
                cone('MOSS', (.05 + .08 * k, -.23, .34 - .12 * k), (0, -.34 + .07 * k, .03), .06)
        with at(0, .27, 0):
            lathe('MOSS', [(-.06, .22), (.02, .23), (.08, .12), (.10, 0)], 8, caps=(1, 0), smooth=60)

    part('Titan_Shrine', (.28, 1.5, .25))
    with at(.30, 1.50, .28, ry=.10, rz=-.05, s=.78):
        bx('COBBLE', 0, .03, 0, 1.06, .16, .78, .03)
        bx('TRIM', 0, .14, 0, .90, .09, .60, .02)
        for s in mirrored():
            bx('TRIM', .33, .24, 0, .23, .12, .26, .03)
            with at(.33, 0, 0):
                stack('TRIM', [(.29, .075, .085), (.74, .068, .078)])
                stack('GOLD', [(.72, .085, .095), (.755, .10, .11), (.79, .10, .11)])
            with at(.40, 0, -.02):
                stack('TRIM', [(.18, .05, .12, 0), (.55, .045, .09, 0), (.64, .02, .03, 0)])
        g = lambda w, h, y0: [(w * (1 - (k / 6) ** 1.7), y0 + h * sin(k / 6 * pi / 2) ** .9) for k in range(7)]
        outer, inner = g(.44, .56, .78), g(.25, .36, .78)
        for s in mirrored():
            band = outer + inner[::-1]
            ext('TRIM', band, -.10, .10, .015, .015)
            ribbon('GOLD', [(x * 1.0, y + .0, .115) for x, y in g(.275, .39, .78)], .022, .03)
            with at(.24, 1.17, 0, rz=-.86):
                bx('SLATE', 0, .05, 0, .60, .05, .36, .01)
        with at(0, 1.50, 0):
            crescent('GOLD', .09, .035, .03, 270, 12)
        ball('RUNE', 0, 1.20, .11, .035, 6)
        little_lantern(0, 1.02, 0, 1.25)
        lathe('GOLD', [(.18, .11), (.22, .14), (.26, .07), (.36, .06), (.41, .11), (.43, .11)], 8)
        with at(0, .42, 0):
            crystal('IOL', .17, .05, 5, .5, 'RUNE')

    part('Titan_Willow', (-.5, 1.4, -.45))
    trunk = spline([(-.52, 1.30, -.42), (-.66, 1.72, -.52), (-.50, 2.10, -.46), (-.58, 2.42, -.40)], 2)
    tube('BARK', trunk, [.21, .16, .14, .125, .115, .10, .08], 7)
    for d in ((.45, .28), (-.4, .1), (.05, -.45), (-.1, .42)):
        tube('BARK', [(-.52, 1.44, -.42), (-.52 + d[0] * .5, 1.44, -.42 + d[1] * .5), (-.52 + d[0], 1.30, -.42 + d[1])], [.09, .07, .02], 5)
    tips = [(-1.05, 2.42, -.30), (-.15, 2.46, -.62), (-.72, 2.44, .05), (-.62, 2.40, -.95), (-.55, 2.62, -.42)]
    for t in tips:
        tube('BARK', [(-.54, 2.15, -.44), ((t[0] - .54) / 2, (t[1] + 2.2) / 2, (t[2] - .44) / 2), t], [.075, .05, .03], 5)
    for k, (t, r) in enumerate(zip(tips, (.34, .33, .32, .32, .42))):
        ball('WILLOW2' if k == 4 else 'WILLOW', *t, r, 8, r * .52, smooth=30)
    for k in range(24):                           # weeping strands off the crown's rim
        a = k * tau / 24
        t = min(tips[:4], key=lambda q: -((q[0] + .6) * sin(a) + (q[2] + .45) * cos(a)))
        x, z = t[0] + .28 * sin(a), t[2] + .28 * cos(a)
        L = rng.uniform(.45, .85)
        tube('WILLOW2' if k % 3 else 'WILLOW', [(x, 2.45, z), (x + .07 * sin(a), 2.42 - L * .5, z + .07 * cos(a)), (x + .05 * sin(a), 2.42 - L, z + .05 * cos(a))], [.055, .062, .004], 4, smooth=30)
        if k % 5 == 1:
            u, v = x + .13 * sin(a), z + .13 * cos(a)
            tube('IRON', [(u, 2.42, v), (u, 1.98, v)], .008, 3)
            little_lantern(u, 1.95 + .06 * (k % 3), v, .95)
    export('boss_fen_bog_titan_v4', 2.7, 3.4)


# ---------------------------------------------------------------- 5. King Rattlebag's Floppy-Scrap Walker

def gear(m, r, h, teeth=9):
    """Cogwheel on local Z."""
    ext(m, [(q * sin((k + o) * tau / teeth), q * cos((k + o) * tau / teeth)) for k in range(teeth)
            for q, o in ((r * .82, -.28), (r, -.17), (r, .17), (r * .82, .28))], -h / 2, h / 2)


def gear_joint(p, r, h):
    with at(*p, ry=pi / 2):
        gear('BRASS', r, h * .55)
        with at(rx=pi / 2):
            lathe('IRON', [(-h * .55, r * .6), (h * .55, r * .6)], 8)
            lathe('GOLD', [(-h * .7, r * .28), (h * .7, r * .28)], 6)


def walker():
    for side, s in (('L', 1), ('R', -1)):
        part('Walker_Leg' + side, (s * .55, 1.12, 0))
        with at(0, 0, 0, s=(s, 1, 1)):
            hip, knee, hock, foot = (.60, 1.12, .0), (.72, .82, .36), (.74, .42, -.26), (.76, .10, .06)
            for e in (-.075, .075):
                a = lambda p: (p[0] + e, p[1], p[2])
                strut('WOOD', a(hip), a(knee), .06, .15, .015, .08)
                strut('WOOD', a(knee), a(hock), .06, .14, .015, .08)
            strut('WOOD', hock, foot, .15, .13, .02, .05)
            gear_joint(hip, .20, .30)
            gear_joint(knee, .15, .28)
            gear_joint(hock, .13, .28)
            strut('IRON', (.72, 1.0, .06), (.74, .52, -.16), .05, None, .01)     # piston
            strut('GOLD', (.72, .80, -.03), (.74, .52, -.16), .032, None, 0)
            with at(.76, 0, .06):
                stack('IRON', [(0, .18, .20), (.07, .18, .20), (.15, .09, .10)])
                for k in range(3):
                    with at(ry=(k - 1) * .5):
                        strut('WOOD', (0, .065, .12), (0, .05, .40), .11, .09, .015)
                        stack('IRON', [(0, .05, .09, .46), (.07, .045, .08, .45), (.11, .02, .03, .41)])
                with at(ry=pi):
                    stack('IRON', [(0, .05, .12, .24), (.06, .045, .11, .23), (.10, .02, .04, .18)])
            for k in range(3):                                                    # rope lashing
                with frame((.74, .60 + k * .035, .02 + k * .055), (0, .55, .83)):
                    stack('ROPE', [(-.012, .125, .09), (.012, .125, .09)])
            with at(.89, .72, .10, ry=pi / 2, rx=.0, rz=.18 * s):                  # disk greave
                floppy('DISK2' if s > 0 else 'DISK', .20, .02)

    part('Walker_Cauldron', (0, 1.2, 0))
    bx('WOOD', 0, 1.06, 0, 1.22, .15, .20, .02)
    for z in (-.24, .24):
        bx('WOOD', 0, 1.10, z, 1.0, .11, .12, .015)
    lathe('POT', [(1.08, .30), (1.18, .50), (1.36, .64), (1.56, .67), (1.76, .59), (1.86, .56), (1.90, .63), (1.98, .64), (2.0, .56), (1.90, .50), (1.86, .2)], 16, smooth=40)
    for k in range(10):
        a = (k + .5) * tau / 10
        ball('GOLD', .64 * sin(a), 1.94, .64 * cos(a), .034, 5)
    def onpot(x, y, out=0.0):                     # the cauldron's front, for its painted scowl
        r = float(np.interp(y, [1.18, 1.36, 1.56, 1.76, 1.86], [.50, .64, .67, .59, .56])) * .985 + out
        return Vector((x, y, (max(.01, r * r - x * x)) ** .5))
    def decal(m, poly, out):
        poly = ccw(poly)
        a, b = [onpot(x, y, -.03) for x, y in poly], [onpot(x, y, out) for x, y in poly]
        piece(m, loft([a, b]), smooth=20)
    for s in mirrored():
        decal('IRON', [(.06, 1.60), (.31, 1.79), (.36, 1.62), (.20, 1.53)], .016)
        decal('COALS', [(.10, 1.612), (.28, 1.735), (.315, 1.63), (.20, 1.56)], .024)
    top = [(-.40, 1.46), (-.27, 1.40), (-.135, 1.385), (0, 1.38), (.135, 1.385), (.27, 1.40), (.40, 1.46)]
    low = [(.30, 1.285), (.15, 1.21), (0, 1.19), (-.15, 1.21), (-.30, 1.285)]
    for k in range(6):                            # furnace grin, split so it follows the belly
        lo = [(-.40, 1.45)] + low[::-1] + [(.40, 1.45)]
        quad = [top[k], top[k + 1], lo[k + 1], lo[k]]
        decal('COALS', quad, .012)
        x0, x1 = top[k][0], top[k + 1][0]
        decal('IRON', [(x0 + .012, (top[k][1]) + .02), (x1 - .012, top[k + 1][1] + .02), ((x0 + x1) / 2, (top[k][1] + top[k + 1][1]) / 2 - .085)], .035)
        if 0 < k < 5:
            decal('IRON', [(lo[k][0], lo[k][1] - .02), (lo[k + 1][0], lo[k + 1][1] - .02), ((lo[k][0] + lo[k + 1][0]) / 2, (lo[k][1] + lo[k + 1][1]) / 2 + .075)], .035)
    for x, y, z, ry, H, m in ((.46, 1.60, -.48, 2.4, .25, 'DISK'), (-.50, 1.52, -.46, -2.3, .22, 'DISK2')):
        with at(x, y, z, ry=ry, rz=.2, rx=-.05):
            floppy(m, H, .02)

    part('Walker_Loot', (0, 1.6, -.6))            # basket of stolen crystals and a stovepipe
    with at(0, 1.42, -.78, rx=-.14):
        stack('WOOD', [(-.02, .30, .17), (.38, .38, .23)], .1)
        for y in (.05, .30):
            w = .315 + y * .2
            stack('IRON', [(y, w, w * .6), (y + .05, w + .01, w * .6 + .01)], .1)
        for k in range(9):
            x, z = -.26 + .13 * (k % 5), -.08 + .16 * (k // 5)
            with frame((x, .32, z), (x * .9, 1, z - .1)):
                crystal(('RUNE', 'AMETHYST', 'IOL')[k % 3], rng.uniform(.36, .66), .075, 5, .4, ('RUNE', 'IOL', 'RUNE')[k % 3])
    tube('IRON', [(-.42, 1.66, -.34), (-.62, 1.78, -.48), (-.66, 2.05, -.50), (-.64, 2.44, -.50)], .085, 8, smooth=40)
    with at(-.64, 2.44, -.50):
        lathe('BRASS', [(-.06, .10), (-.02, .12), (.04, .12), (.06, .10)], 8)
        lathe('COALS', [(.05, .08), (.075, .08)], 8)
        with at(.02, .14, 0, rz=.25):
            lathe('IRON', [(0, .15), (.02, .15), (.09, .02)], 8)
        strut('IRON', (.07, .03, 0), (.08, .16, 0), .02, None, 0)

    part('Walker_ShieldArm', (.66, 1.62, 0))
    strut('WOOD', (.52, 1.66, .0), (1.02, 1.52, .18), .13, .13, .02)
    strut('WOOD', (1.02, 1.56, .14), (1.08, 1.36, .56), .12, .12, .02, .04)
    gear_joint((.64, 1.64, .03), .17, .22)
    ball('IRON', 1.03, 1.53, .18, .12, 7)
    with at(1.05, 1.32, .68, ry=.32, rx=-.06, rz=-.10):
        floppy('DISK', .46, .045, 'PARCH', 'STEEL', 'IRON')
        for k, c in enumerate('gabe'):
            glyph('WINE', c, -.23 + k * .15, -.24, .13, .055, .008)
        bx('WINE', 0, -.33, .058, .54, .03, .012)
        for x, y in ((-.38, .38), (-.38, -.02), (.38, -.02), (.38, .2)):
            with at(x, y, .04, rx=pi / 2):
                lathe('GOLD', [(0, .035), (.03, .02)], 6)
        with at(.3, .46, .0, rz=-.25):
            cone('IRON', (0, 0, 0), (0, .2, 0), .05)
        cone('IRON', (-.44, .44, 0), (-.12, .16, 0), .05)
        cone('IRON', (-.44, -.44, 0), (-.13, -.13, 0), .05)
        cone('IRON', (.44, -.44, 0), (.13, -.13, 0), .05)

    part('Walker_MaceArm', (-.66, 1.62, 0))
    strut('WOOD', (-.52, 1.66, .0), (-1.02, 1.78, .10), .13, .13, .02)
    gear_joint((-.64, 1.68, .03), .17, .22)
    ball('IRON', -1.04, 1.78, .10, .12, 7)
    strut('WOOD', (-1.02, 1.64, .06), (-1.22, 2.18, .34), .115, .115, .02, .04)
    for k in range(3):
        d = Vector((-.2, .54, .28))
        with frame(Vector((-1.02, 1.64, .06)) + d * (.45 + k * .07), d):
            stack('ROPE', [(-.014, .07, .07), (.014, .07, .07)])
    with frame((-1.26, 2.30, .40), (-.2, .54, .28)):
        lathe('IRON', [(-.18, .13), (-.10, .23), (.12, .23), (.2, .13)], 8)
        lathe('BRASS', [(-.03, .235), (-.015, .25), (.035, .25), (.05, .235)], 8)
        with frame((0, .16, 0), (0, 1, 0)):
            crystal('RUNE', .34, .095, 6, .5)
        for k in range(6):
            a = k * tau / 6
            with frame((.2 * sin(a), .0, .2 * cos(a)), (sin(a), .25, cos(a))):
                crystal('RUNE' if k % 2 else 'IOL', .26, .06, 5, .6)

    part('Walker_King', (0, 1.95, 0))
    with at(0, 1.90, .02):
        lathe('WINE', [(-.04, .22), (.12, .21), (.26, .13), (.30, .06)], 8)
        lathe('PARCH', [(.20, .17), (.24, .20), (.29, .17), (.31, .08)], 9)
        for s in mirrored():
            tube(['WINE', 'GOBLIN'], [(.13, .22, .02), (.29, .16, .14), (.27, .20, .33)], [.065, .05, .035], 6)
            ball('GOBLIN', .27, .215, .35, .048, 6)
            strut('IRON', (.27, .02, .40), (.27, .28, .345), .025, None, 0)
            ball('WINE' if s > 0 else 'RUNE', .27, .305, .34, .04, 6)
    with at(0, 2.36, .08, rx=.06, rz=.07, s=1.12):
        ball('GOBLIN', 0, 0, 0, .20, 10, .175, .18)
        for s in mirrored():
            tube('GOBLIN', [(.15, .02, -.02), (.32, .08, -.05), (.52, .19, -.10)], [.07, .085, .004], 5, squash=.45)
            ball('HONEY', .075, .035, .155, .043, 7)
            ball('ONYX', .073, .033, .192, .016, 5)
            with at(.082, .085, .165, rz=.38, rx=-.1):
                bx('GOBLIN', 0, 0, 0, .12, .035, .06, .01)
            cone('TOOTH', (.06, -.085, .15), (.006, .065, .02), .016)
        cone('GOBLIN', (0, .01, .16), (0, -.05, .20), .045, 5)
        ext('ONYX', [(-.115, -.06), (0, -.085), (.115, -.06), (.07, -.115), (0, -.13), (-.07, -.115)], .10, .168)
        with at(0, .13, -.01, rx=-.08):
            lathe('GOLD', [(0, .155), (.0, .165), (.055, .172), (.055, .15)], 10)
            for k in range(5):
                with at(ry=k * tau / 5):
                    with at(0, .05, .158, rx=.12):
                        ext('GOLD', [(-.075, -.01), (.075, -.01), (.05, .07), (0, .16), (-.05, .07)], -.012, .012)
                        ball('RUNE' if k % 2 else 'WINE', 0, .05, .014, .022, 5)
            ball('WINE', 0, .05, 0, .13, 7, .08)
    export('boss_goblin_scrap_walker_v4', 2.9)


ALL = {'boss_hacker_avatar_v4': avatar, 'boss_amethyst_wyrm_v4': wyrm, 'boss_astral_archon_v4': archon,
       'boss_fen_bog_titan_v4': titan, 'boss_goblin_scrap_walker_v4': walker}


# ---------------------------------------------------------------- photography
def studio(w, h, samples=12):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.cycles.sample_clamp_indirect = 4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        assert any(d.use for d in prefs.devices)
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('OPTIX unavailable, rendering on CPU:', repr(e))
        sc.cycles.device = 'CPU'
    print('CYCLES device', sc.cycles.device)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .29, .62, 1)
    bg.inputs[1].default_value = .6
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(24, 0), (-9, 0), (-11, .4), (-12.5, 1.6), (-13.3, 3.6), (-13.6, 26)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-45, 45)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.045, .034, .11, 1)
    p.inputs['Roughness'].default_value = .6
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


def lamp(pos, target, watts, col, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, col, 'DISK', size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (Vector(bc(target)) - o.location).to_track_quat('-Z', 'Y').to_euler()


def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam')
    d.lens = lens
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (Vector(bc(target)) - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o


def place(stem, x, z, yaw):
    """Round trip: what is photographed is the exported GLB."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE = (1, .66, .38), (.25, .62, 1), (.66, .38, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def sheet():
    sc = studio(1600, 900)
    for stem, x, z, yaw in (('boss_amethyst_wyrm_v4', -4.95, .7, 4), ('boss_astral_archon_v4', -2.6, -.9, 12), ('boss_hacker_avatar_v4', .0, .2, 0),
                            ('boss_goblin_scrap_walker_v4', 2.62, -.7, -14), ('boss_fen_bog_titan_v4', 5.45, .3, -34)):
        place(stem, x, z, yaw)
    lamp((-7, 8, 11), (-1, 1.3, 0), 2300, WARM, 3.5)
    lamp((8, 6, 11), (2, 1.2, 0), 1300, (.86, .78, 1), 5)
    lamp((7.5, 8, -6), (2, 1.4, 0), 1900, ICE, 3)
    lamp((-7.5, 8, -6), (-3, 1.6, 0), 1900, MAUVE, 3)
    lamp((0, 7, -7), (0, 3, -13), 900, (.40, .28, 1), 5)
    camera(sc, (.1, 3.0, 19), (.1, 1.42, 0), 44.5)
    shoot(sc, SHEET)


def closeups(folder, names):
    for stem in names:
        sc = studio(1500, 750)
        place(stem, -2.3, 0, 18 if 'wyrm' not in stem else 0)
        place(stem, 2.3, 0, 200)
        lamp((-4, 6, 8), (0, 1.3, 0), 1000, WARM, 2.5)
        lamp((6, 4, 8), (0, 1.3, 0), 500, (.8, .74, 1), 4)
        lamp((4, 6, -5), (0, 1.3, 0), 900, ICE, 2)
        camera(sc, (0, 2.3, 11), (0, 1.45, 0), 44)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    picked = [n for n in ALL if any(w in n for w in words if w not in ('build', 'sheet') and '=' not in w)] or list(ALL)
    try:
        if not words or 'build' in words:
            for name in picked:
                bpy.ops.wm.read_factory_settings(use_empty=True)
                made.clear()
                rng.seed(name)
                ALL[name]()
        for w in words:
            if w.startswith('close='):
                closeups(w[6:], picked)
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE')
    except Exception:
        traceback.print_exc()
        sys.exit(1)
