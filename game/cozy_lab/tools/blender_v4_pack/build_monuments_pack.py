"""Monumental statues (v4 pack). Builds five GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_monuments_pack.py -- [build] [sheet] [close=DIR] [names]

With no words after `--` it builds and renders the sheet. `close=DIR` also saves review
plates. Names (wizards fountain sundial gargoyle guardian) limit the work to those statues.
All coordinates are Godot metres, Y up, front facing +Z; only finish() changes axes.
Vertex colours carry baked occlusion and moss, multiplied over the stone textures.
"""
import bpy, bmesh, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, atan2, radians, sqrt
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/monuments'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_24_monuments.png'
BUDGET = (1000, 5500)

# name: texture ('p:' province file, 'g:' generated below), colour, metal, rough, emission, metres per tile
PAINT = {
    'Moonstone':  ('g:moonstone', 'ffffff', 0, .52, 0, 1.1),
    'Amethyst':   ('g:amethyst', 'ffffff', 0, .56, 0, 1.0),
    'Ancient':    ('g:ancient', 'ffffff', 0, .88, 0, 1.4),
    'Cornice':    ('p:trim_stone', 'ffffff', 0, .66, 0, 1.5),
    'Porphyry':   ('p:amethyst_stone', 'ffffff', 0, .74, 0, 1.5),
    'Ashlar':     ('p:castle_brick', 'ffffff', 0, .78, 0, 1.25),
    'MossBed':    ('g:moss', 'ffffff', 0, .96, 0, .9),
    'Water':      ('g:water', 'ffffff', 0, .12, 1.15, 1.3),
    'Onyx':       (None, '1d1638', .10, .42, 0, 1),
    'Enamel':     (None, '27348f', .15, .34, 0, 1),
    'Wrought':    (None, '35304f', .70, .40, 0, 1),
    'Orichalcum': (None, 'ffb335', .68, .33, .16, 1),
    'OldGold':    (None, 'b06f22', .66, .42, .06, 1),
    'Runelight':  (None, '22cfff', 0, .25, 2.2, 1),
    'MoonOrb':    (None, '3fdcf7', 0, .16, 1.5, 1),
    'Moonglow':   (None, 'ffc868', .1, .30, 1.1, 1),
    'Honey':      (None, 'ffa126', 0, .30, 3.0, 1),
    'Iolite':     (None, 'a45aff', .1, .30, 1.6, 1),
    'Foam':       (None, 'b8fff4', 0, .30, 1.3, 1),
}
MOON, AME, OLD, TRIM, PORP, BRICK, BED, WATER, ONYX, ENAM, IRON, GOLD, BRASS, RUNE, ORB, GLOW, HONEY, IOL, FOAM = PAINT
LIT = {WATER, RUNE, ORB, GLOW, HONEY, IOL, FOAM}
SHADE = Vector((.13, .09, .32))      # what full occlusion multiplies the stone by
MOSS = Vector((.34, .78, .30))

rng = random.Random(1440)
mats, parts, counts = {}, {}, {}
XF = [Matrix.Identity(4)]
serial = 0


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- materials

def cells(n, seed, warp=0, size=256):
    """Tiling Worley field: nearest distance, gap to the second, owning cell."""
    r = np.random.default_rng(seed)
    p = r.random((n, 2))
    g = (np.arange(size) + .5) / size
    x, y = np.meshgrid(g, g)
    if warp:
        x, y = (x + warp * np.sin(tau * (2 * y + .3)) + warp * .6 * np.sin(tau * (3 * x + y)),
                y + warp * np.cos(tau * (2 * x + .1)) + warp * .6 * np.sin(tau * (x - 3 * y)))
    dx = np.abs(x[..., None] - p[:, 0]) % 1
    dy = np.abs(y[..., None] - p[:, 1]) % 1
    d = np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy))
    o = np.sort(d, axis=2)
    return o[..., 0], o[..., 1] - o[..., 0], np.argmin(d, axis=2), r


def cloud(r, lo, hi, n=26, size=256):
    g = np.arange(size) / size
    x, y = np.meshgrid(g, g)
    out = np.zeros((size, size))
    for _ in range(n):
        a, b = r.integers(-hi, hi + 1, 2)
        if max(abs(a), abs(b)) >= lo:
            out += np.cos(tau * (a * x + b * y + r.random())) / (1 + .3 * np.hypot(a, b))
    return (out - out.min()) / np.ptp(out)


def ramp(v, stops):
    c = np.array([[b / 255 for b in bytes.fromhex(s)] for s in stops])
    k = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(v, k, c[:, i]) for i in range(3)], axis=2)


def generated(kind):
    """Painted 256 px tiles: chiselled facets for the carved stones, clumps for moss, caustics for water."""
    if kind == 'water':
        _, gap, _, r = cells(26, 7, .018)
        v = np.clip(.18 + .30 * cloud(r, 1, 3) + .75 * np.exp(-gap * 34), 0, 1)
        return ramp(v, ['04537c', '0a8fae', '1fc9cf', '7df5e6', 'd6fff5']), v
    if kind == 'moss':
        f1, gap, own, r = cells(170, 11, .012)
        v = np.clip(.95 - f1 * 11 + .35 * (r.random(170)[own] - .5) + .35 * (cloud(r, 1, 4) - .5), 0, 1)
        return ramp(v, ['0e2c30', '1b4d4a', '2f7058', '57955c', '8fb768']), v
    n, seed, stops, seam = {
        'moonstone': (34, 3, ['7f7fc0', 'a5a4dc', 'c3c2ee', 'dcdcf8', 'f2f0ff'], .07),
        'amethyst': (30, 5, ['4c3796', '6b52bb', '8a6fd6', 'a98eea', 'c9b2f6'], .28),
        'ancient': (38, 9, ['3f3c5c', '625d80', '837d9f', 'a199b8', 'bfb6cc'], .50)}[kind]
    _, gap, own, r = cells(n, seed, .02)
    v = .58 + .26 * (r.random(n)[own] - .5) + .42 * (cloud(r, 1, 5) - .5) + .16 * (cloud(r, 9, 30, 60) - .5)
    v -= seam * np.exp(-gap * 95)
    v += .10 * np.exp(-((gap - .035) * 70) ** 2)
    return ramp(np.clip(v, 0, 1), stops), np.clip(v, 0, 1)


def tex_pair(tex):
    where, name = tex.split(':')
    if where == 'p':
        src = bpy.data.images.load(str(TEX / f'p_{name}.png'), check_existing=True)
        src.scale(256, 256)
        px = np.array(src.pixels[:], dtype='f').reshape(256, 256, 4)
        rgb = np.clip(px[:, :, :3] * 1.18, 0, 1)
        high = px[:, :, :3].mean(2) ** .55
    else:
        rgb, high = generated(name)
    v = np.stack([*(2.0 * (np.roll(high, 1, k) - np.roll(high, -1, k)) for k in (1, 0)), np.ones_like(high)], axis=2)
    relief = .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
    out = []
    for tag, data, space in (('', rgb, 'sRGB'), ('_relief', relief, 'Non-Color')):
        im = bpy.data.images.new(name + tag, 256, 256, alpha=False)
        im.colorspace_settings.name = space
        im.pixels.foreach_set(np.dstack([data, np.ones((256, 256))]).astype('f').ravel())
        im.pack()
        out.append(im)
    return out


def paint():
    mats.clear()
    for name, (tex, color, metal, rough, emit, _) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
        n = m.node_tree.nodes
        p = next(v for v in n if v.type == 'BSDF_PRINCIPLED')
        rgb = srgb(color)
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if emit:
            p.inputs['Emission Color'].default_value = rgb
        if tex:
            link = m.node_tree.links.new
            albedo, relief = tex_pair(tex)
            a = n.new('ShaderNodeTexImage')
            a.image = albedo
            link(a.outputs[0], p.inputs['Base Color'])
            if emit:
                link(a.outputs[0], p.inputs['Emission Color'])
            t = n.new('ShaderNodeTexImage')
            t.image = relief
            nm = n.new('ShaderNodeNormalMap')
            link(t.outputs[0], nm.inputs['Color'])
            link(nm.outputs[0], p.inputs['Normal'])
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1, flip=False):
    """Everything built inside is moved. Degrees, applied Z, X, then Y. flip mirrors X first."""
    m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
         @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z')
         @ Matrix.Diagonal((-s if flip else s, s, s, 1)))
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def part(name, pivot=(0, 0, 0), mossy=0):
    """Start a mesh node. Floating pieces get their own pivot so the game can spin them."""
    global batch
    batch = parts.setdefault(name, (Vector(pivot), [], mossy))[1]


def newell(pts):
    n = Vector()
    for a, b in zip(pts, pts[1:] + pts[:1]):
        n += a.cross(b)
    return n


def emit(faces, closed=True, crease=40, raw=False):
    """Add one solid: welded within itself, turned outward by its signed volume."""
    global serial
    serial += 1
    moved = []
    vol = 0
    for m, pts in faces:
        pts = [Vector(p) for p in pts]
        n = newell(pts)
        if n.length < 1e-8:
            continue
        k = PAINT[m][5]
        ax = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if ax == 0 else p.x) / k, (-p.z if ax == 1 else p.y) / k) for p in pts]
        if not raw:
            pts = [XF[-1] @ p for p in pts]
        moved.append([m, pts, uv])
    if not moved:
        return
    o = moved[0][1][0]
    for _, pts, _ in moved:
        for b, c in zip(pts[1:], pts[2:]):
            vol += (pts[0] - o).dot((b - o).cross(c - o))
    turn = vol < 0 if closed else (not raw and XF[-1].determinant() < 0)
    for m, pts, uv in moved:
        batch.append((serial, crease, m, pts[::-1] if turn else pts, uv[::-1] if turn else uv))


def shade(objs):
    """Bake occlusion and moss into the active colour attribute."""
    verts, polys = [], []
    for o, still, _ in objs:
        if still:
            base = len(verts)
            verts += [o.matrix_world @ v.co for v in o.data.vertices]
            polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    verts += [Vector(p) for p in ((-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0))]
    polys.append([len(verts) - 4 + i for i in range(4)])
    tree = BVHTree.FromPolygons(verts, polys)
    rays = []
    for i in range(40):
        z = 1 - (i + .5) / 40
        a = i * 2.39996
        rays.append(Vector((sqrt(1 - z * z) * cos(a), sqrt(1 - z * z) * sin(a), z)))
    for o, still, mossy in objs:
        me = o.data
        lit = [False] * len(me.vertices)
        for p in me.polygons:
            if me.materials[p.material_index].name in LIT:
                for v in p.vertices:
                    lit[v] = True
        att = me.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')
        for v in me.vertices:
            c = Vector((1, 1, 1))
            if still and not lit[v.index]:
                q = v.normal.to_track_quat('Z', 'Y')
                p = o.matrix_world @ v.co + v.normal * .012
                seen = tot = 0
                for r in rays:
                    hit = tree.ray_cast(p, q @ r, 1.1)[3]
                    w = r.z + .15
                    tot += w
                    seen += w * (1 if hit is None else min(1, hit / 1.1) ** .8)
                ao = min(1, max(0, seen / tot * 1.18)) ** 1.5
                c = SHADE.lerp(c, .12 + .88 * ao)
                if mossy:
                    f = noise.noise(p * 2.3) * .55 + noise.noise(p * 6) * .25
                    t = max(0, min(1, (v.normal.z - .30 + f) * 1.7 + (.5 - p.z) * .5)) * mossy
                    c = Vector(a * b for a, b in zip(c, Vector((1, 1, 1)).lerp(MOSS, t)))
            att.data[v.index].color = (*c, 1)
        me.color_attributes.active_color = att


def finish():
    objs = []
    for key, (pivot, faces, mossy) in parts.items():
        verts, polys, uvs, ids, slots, weld, bend = [], [], [], [], [], {}, []
        for sid, crease, m, pts, uv in faces:
            if m not in slots:
                slots.append(m)
            idx, cos_ = [], []
            for p, c in zip(pts, uv):
                k = (sid, *(round(v, 5) for v in p))
                i = weld.setdefault(k, len(verts))
                if i == len(verts):
                    verts.append(bc(Vector((p.x, max(0, p.y), p.z)) - pivot))      # buried stone stops at the floor
                if i not in idx:
                    idx.append(i)
                    cos_.extend(c)
            if len(idx) < 3:
                continue
            polys.append(idx)
            uvs.extend(cos_)
            ids.append(slots.index(m))
            bend.append(crease)
        me = bpy.data.meshes.new(key)
        me.from_pydata(verts, [], polys)
        for s in slots:
            me.materials.append(mats[s])
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', [True] * len(polys))
        me.uv_layers.new().data.foreach_set('uv', uvs)
        me.update()
        assert not me.validate(verbose=True), key
        sides = {}
        for p in me.polygons:
            for e in p.edge_keys:
                sides.setdefault(e, []).append(p.index)
        hard = me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')
        for e in me.edges:
            f = sides.get(e.key, [])
            hard.data[e.index].value = (len(f) != 2 or me.polygons[f[0]].normal.angle(me.polygons[f[1]].normal, 0)
                                        > radians(bend[f[0]]))
        o = bpy.data.objects.new(key, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append((o, pivot.length == 0, mossy))
    parts.clear()
    bpy.context.view_layer.update()
    shade(objs)
    return [o for o, *_ in objs]


def export(name):
    objs = finish()
    tris = {}
    lo, hi = Vector((9, 9, 9)), Vector((-9, -9, -9))
    for o in objs:
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
        for v in o.data.vertices:
            p = o.matrix_world @ v.co
            for k in range(3):
                lo[k], hi[k] = min(lo[k], p[k]), max(hi[k], p[k])
    n = sum(tris.values())
    size = hi - lo
    print(f'BUILT {name}  {n} tris  W {size.x:.2f}  H {size.z:.2f}  D {size.y:.2f}  floor {lo.z:.4f}  X {lo.x:.2f}..{hi.x:.2f}', tris)
    assert BUDGET[0] <= n <= BUDGET[1], (name, n)
    counts[name] = n
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_vertex_color='ACTIVE', export_image_format='JPEG', export_image_quality=86)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- solids

def loft(m, rows, crease=40, caps=True):
    """Skin a stack of point rings. A ring of one point closes to a tip. m may be f(row, col)."""
    pick = m if callable(m) else lambda j, i: m
    rows = [[Vector(p) for p in r] for r in rows]
    F = []
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        n = max(len(a), len(b))
        for i in range(n):
            k = (i + 1) % n
            if len(a) == 1:
                F.append((pick(j, i), [a[0], b[k], b[i]]))
            elif len(b) == 1:
                F.append((pick(j, i), [a[i], a[k], b[0]]))
            else:
                F.append((pick(j, i), [a[i], a[k], b[k], b[i]]))
    if caps:
        if len(rows[0]) > 2:
            F.append((pick(0, 0), rows[0][::-1]))
        if len(rows[-1]) > 2:
            F.append((pick(len(rows) - 2, 0), rows[-1]))
    emit(F, crease=crease)


def oval(y, rx, rz=None, n=12, turn=0, x=0, z=0, fold=0, drop=0):
    """Horizontal ring. fold pushes alternate points in, drop lowers them: pleats and scallops."""
    rz = rx if rz is None else rz
    out = []
    for i in range(n):
        a = i * tau / n + turn
        k = 1 - fold * (i % 2)
        out.append((x + rx * k * sin(a), y - drop * (i % 2), z + rz * k * cos(a)))
    return out


def turned(m, profile, n=12, turn=0, crease=40, x=0, z=0):
    """profile: (height, radius[, material of the band below this level])."""
    pick = (lambda j, i: profile[min(j + 1, len(profile) - 1)][2] if len(profile[min(j + 1, len(profile) - 1)]) > 2 else m)
    loft(pick, [oval(p[0], p[1], n=n, turn=turn, x=x, z=z) if p[1] > 1e-4 else [(x, p[0], z)] for p in profile], crease)


EIGHT = pi / 8


def octo(m, *levels, crease=20):
    """Octagonal courses, flats to the front; radius is given to the flat."""
    turned(m, [(l[0], l[1] / cos(EIGHT), *l[2:]) for l in levels], 8, EIGHT, crease)


def tube(m, path, r, k=6, up=None, crease=50, spin=0):
    """Pipe along a path; each radius may be a number or (across, along up)."""
    path = [Vector(p) for p in path]
    n = len(path)
    rad = list(r) if isinstance(r, list) else [r] * n
    u = q = None
    rows = []
    for i, p in enumerate(path):
        last, q = q, (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        if last and q.dot(last) < -.2:      # a cuff turning back into itself keeps its frame
            q = -q
        if u is None:
            v = Vector(up) if up else q.orthogonal()
            u = v.cross(q)
        u = (u - q * u.dot(q)).normalized()
        w = q.cross(u)
        a, b = rad[i] if isinstance(rad[i], tuple) else (rad[i], rad[i])
        if max(a, b) < 1e-4:
            rows.append([p])
        else:
            rows.append([p + u * cos((j + spin) * tau / k) * a + w * sin((j + spin) * tau / k) * b for j in range(k)])
    loft(m, rows, crease)


def strap(m, path, w, t, up, crease=40):
    """Flat ribbon with thickness; w may vary along it. up is the way its face looks."""
    ws = w if isinstance(w, list) else [w] * len(path)
    tube(m, path, [(a * .7071, t * .7071) for a in ws], 4, up, crease, .5)


def ball(m, x, y, z, r, n=10, rows=6, sy=1, sz=1, crease=60):
    lv = [[(x, y - r * sy, z)]]
    for j in range(1, rows):
        a = pi * j / rows
        lv.append(oval(y - r * sy * cos(a), r * sin(a), r * sz * sin(a), n, x=x, z=z))
    loft(m, lv + [[(x, y + r * sy, z)]], crease)


def hull(m, pts, crease=30):
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    F = [(m, [v.co.copy() for v in f.verts]) for f in bm.faces]
    bm.free()
    emit(F, crease=crease)


def twin(pts):
    return [(s * x, y, z) for x, y, z in pts for s in ((1, -1) if x else (1,))]


def boulder(m, x, y, z, w, h, d, n=13, crease=25):
    pts = []
    for i in range(n):
        v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized()
        q = [max(-.72, min(.72, c)) * 1.38 * rng.uniform(.86, 1) for c in v]
        pts.append((x + q[0] * w / 2, y + max(0, .5 + q[1] / 2) * h, z + q[2] * d / 2))
    hull(m, pts, crease)


def block(m, x, y, z, w, h, d, bev=.02, crease=20):
    """Stands on y. Upright and top edges chamfered."""
    def lay(v, i):
        a, b, c = w / 2 - i, d / 2 - i, bev
        return [(x + p, v, z + q) for p, q in [(-a + c, b), (a - c, b), (a, b - c), (a, -b + c), (a - c, -b), (-a + c, -b), (-a, -b + c), (-a, b - c)]]
    if not bev:
        q = lambda v: [(x - w / 2, v, z + d / 2), (x + w / 2, v, z + d / 2), (x + w / 2, v, z - d / 2), (x - w / 2, v, z - d / 2)]
        return loft(m, [q(y), q(y + h)], crease)
    loft(m, [lay(y, 0), lay(y + h - bev, 0), lay(y + h, bev)], crease)


def plate(m, outline, z0, z1, bev=0, crease=25, front=None):
    """Extrude an outline along Z; the front edge may be chamfered."""
    def lay(p, z):
        return [Vector((x, y, z)) for x, y in p]
    rows = [lay(outline, z0), lay(outline, z1 - bev)]
    top = outline
    if bev:
        top = inset(outline, bev)
        rows.append(lay(top, z1))
    F = []
    for a, b in zip(rows, rows[1:]):
        F += [(m, [a[i - 1], a[i], b[i], b[i - 1]]) for i in range(len(a))]
    for ring, z, up in ((outline, z0, False), (top, z1, True)):
        flat = [Vector((x, y, 0)) for x, y in ring]
        for t in tessellate_polygon([flat]):
            a, b, c = (flat[i] for i in t)
            if ((b - a).cross(c - a).z > 0) != up:
                b, c = c, b
            F.append((front or m if up else m, [(v.x, v.y, z) for v in (a, b, c)]))
    emit(F, crease=crease)


def inset(poly, d):
    out = []
    for i, (x, y) in enumerate(poly):
        (ax, ay), (bx, by) = poly[i - 1], poly[(i + 1) % len(poly)]
        u, v = Vector((x - ax, y - ay)).normalized(), Vector((bx - x, by - y)).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        k = d / max(.25, 1 + n1.dot(n2))
        out.append((x + (n1.x + n2.x) * k, y + (n1.y + n2.y) * k))
    return out


def crescent(m, R, w, t, n=14, T=2.35, edge=None):
    """A ridged moon blade in the XY plane, horns toward +X. w is its belly, t half its thickness."""
    tx, ty = -R * cos(T), R * sin(T)
    c = (R * R - (R - w) ** 2) / (2 * (R - w + tx))
    r = c + R - w
    U = atan2(ty, c - tx)
    rows = []
    for i in range(n + 1):
        s = 2 * i / n - 1
        o = Vector((-R * cos(T * s), R * sin(T * s), 0))
        p = Vector((c - r * cos(U * s), r * sin(U * s), 0))
        if i in (0, n):
            rows.append([o])
            continue
        k = t * (1 - s * s) ** .6
        mid = o.lerp(p, .45)
        rows.append([o, mid + Vector((0, 0, k)), p, mid - Vector((0, 0, k))])
    loft((lambda j, i: edge if i in (1, 2) else m) if edge else m, rows, 28)


# ---------------------------------------------------------------- surface ornament

def mark(m, pts, w, z=0):
    """Flat inlay along a polyline in the XY plane, facing +Z."""
    F = []
    for a, b in zip(pts, pts[1:]):
        a, b = Vector((*a, z)), Vector((*b, z))
        d = (b - a).normalized() * w / 2
        s = Vector((-d.y, d.x, 0))
        F.append((m, [a - d - s, b + d - s, b + d + s, a - d + s]))
    emit(F, closed=False, crease=0)


def annulus(m, r0, r1, n=32, z=0, a0=0, a1=tau):
    p = lambda r, a: (r * sin(a), r * cos(a), z)
    F = []
    for i in range(n):
        a, b = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        F.append((m, [p(r1, a), p(r1, b), p(r0, b), p(r0, a)]))
    emit(F, closed=False)


def star(m, dark, R, r, n, h, z=0, turn=0):
    """Raised compass star; each ray has a bright and a dark facet."""
    F = []
    p = lambda q, a: (q * sin(a), q * cos(a), z)
    for i in range(n):
        a = tau * i / n + turn
        e = pi / n
        F.append((m, [(0, 0, z + h), p(R, a), p(r, a - e)]))
        F.append((dark, [(0, 0, z + h), p(r, a + e), p(R, a)]))
    emit(F, closed=False, crease=5)


RUNES = [[[(0, 0), (0, 1.4), (.8, 1)], [(0, .7), (.8, .4)]], [[(0, 0), (.4, 1.4), (.8, 0)], [(.4, 1.4), (.4, 0)]],
         [[(0, 1.4), (0, .5), (.8, .9), (.8, 0)]], [[(.4, 0), (.4, 1.4)], [(0, .9), (.4, .5), (.8, .9)]],
         [[(0, 0), (.8, 1.4)], [(0, 1.4), (.8, 0)], [(0, .7), (.8, .7)]], [[(.8, 1.4), (0, .7), (.8, 0)], [(0, 0), (0, 1.4)]],
         [[(.4, 0), (.4, .5), (0, 1), (.4, 1.4), (.8, 1), (.4, .5)]], [[(0, 0), (0, 1.4), (.8, .7), (0, .7)]]]


def rune(i, x, y, h, m=RUNE, w=.022, z=0):
    k = h / 1.4
    for s in RUNES[i % len(RUNES)]:
        mark(m, [(x + (a - .4) * k, y + b * k) for a, b in s], w, z)


def tree():
    v, f = [], []
    for name, (pivot, faces, _) in parts.items():
        for _, _, m, pts, _ in faces:
            f.append(range(len(v), len(v) + len(pts)))
            v += pts
    return BVHTree.FromPolygons(v, [list(q) for q in f])


def crack(bvh, pts, w=.03, step=.07, m=RUNE, side=None):
    """A glowing seam projected onto whatever stone lies behind it, seen down local -Z."""
    way = []
    for a, b in zip(pts, pts[1:]):
        a, b = Vector(a), Vector(b)
        n = max(1, round((b - a).length / step))
        way += [a.lerp(b, i / n) for i in range(n)]
    way.append(Vector(pts[-1]))
    X = XF[-1]
    ray = (X.to_3x3() @ Vector((0, 0, -1))).normalized()
    hits = []
    for p in way:
        loc, nor, _, _ = bvh.ray_cast(X @ Vector((p.x, p.y, 4)), ray)
        if loc is None:
            break
        hits.append((loc, nor if nor.dot(ray) < 0 else -nor))
    F = []
    row = []
    for i, (p, n) in enumerate(hits):
        t = (hits[min(i + 1, len(hits) - 1)][0] - hits[max(i - 1, 0)][0]).normalized()
        s = n.cross(t).normalized() * w / 2 * (.35 + .65 * sin(pi * min(1, max(0, i / max(1, len(hits) - 1)))) ** .5)
        row.append((p + n * .014 + s, p + n * .014 - s))
    for (a, b), (c, d) in zip(row, row[1:]):
        if (c - a).length < .35:
            F.append((m, [b, d, c, a]))
    emit(F, closed=False, raw=True, crease=80)


# ---------------------------------------------------------------- owls

def feather(m, root, tip, w, face=(0, 0, 1), t=.022, bend=0):
    """A blade with a raised quill, square-shouldered like carved plumage."""
    root, tip, face = Vector(root), Vector(tip), Vector(face)
    d = tip - root
    f = (face - d * face.dot(d) / d.length_squared).normalized()
    s = d.cross(f).normalized() * w / 2
    rows = []
    for u, k in ((0, .55), (.45, 1), (.86, .8)):
        p = root + d * u + f * bend * sin(pi * u)
        rows.append([p - s * k, p + f * t, p + s * k, p - f * t * .6])
    loft(m, rows + [[tip]], 24)


def scale(m, p, n, w, h, lift=.03):
    """One breast feather: a small shield standing proud of the body."""
    p, n = Vector(p), Vector(n).normalized()
    s = Vector((0, 1, 0)).cross(n).normalized()
    u = n.cross(s)
    o = p + n * lift
    ring = [p + u * h * .5 - s * w * .42, p - u * h * .12 - s * w * .5, p - u * h * .5 + n * lift * .5, p - u * h * .12 + s * w * .5, p + u * h * .5 + s * w * .42]
    emit([(m, [o, a, b]) for a, b in zip(ring, ring[1:])], closed=False, crease=20)


def owl(m, eye, wing, horn=False, gild=GOLD):
    """1.36 m of stone owl standing on y = 0 and facing +Z. wing is a list of feather layers."""
    n = 14
    body = [(-.04, .13, .13, -.06), (.08, .25, .23, -.03), (.30, .325, .30, .01), (.55, .335, .30, .03), (.76, .285, .25, .03), (.92, .22, .20, .02)]
    loft(m, [oval(y, a, b, n, z=z) for y, a, b, z in body], 60)
    for j, (y, k) in enumerate([(.74, 6), (.62, 7), (.50, 6), (.38, 7), (.26, 6), (.15, 5)]):
        for i in range(k):
            a = (i - (k - 1) / 2) * .33
            q = next(q for q in range(5) if body[q][0] <= y <= body[q + 1][0])
            f = (y - body[q][0]) / (body[q + 1][0] - body[q][0])
            rx, rz, z = (body[q][c] + (body[q + 1][c] - body[q][c]) * f for c in (1, 2, 3))
            scale(m, (rx * sin(a), y, z + rz * cos(a)), (sin(a), .12, cos(a)), .135, .17)
    loft(m, [oval(y, a, b, n, z=z) for y, a, b, z in [(.78, .21, .19, .03), (.86, .31, .25, .04), (1.0, .36, .285, .05), (1.14, .325, .25, .04), (1.24, .20, .16, .02), (1.27, .08, .07, .01)]], 60)
    for s in (0, 1):
        with at(flip=bool(s)):
            with at(.148, 1.02, .275, ry=17, rx=-3):       # facial disc, then the lamp of the eye
                r = lambda q, z: [(q * sin(a * tau / 10), q * cos(a * tau / 10), z) for a in range(10)]
                loft(lambda j, i: gild if j == 3 else m, [r(.155, -.06), r(.165, .015), r(.145, .045), r(.098, .018), r(.082, .034)], 30)
                ball(eye, 0, 0, .028, .066, 8, 4, sz=.75)
                ball(ONYX, 0, 0, .062, .029, 6, 4, sz=.8)
            tip = (.36, 1.50, -.05) if horn else (.33, 1.42, .02)
            mid = (.30, 1.24, .20)
            tube(m, [(.012, 1.03, .36), (.13, 1.155, .335), mid, tip], [.022, (.036, .055), (.05, .075), 0], 5, (0, 0, 1), 30)
            if horn:
                tube(gild, [(.27, 1.25, .08), (.40, 1.38, .05), (.43, 1.52, .0), (.36, 1.64, -.03)], [.055, .045, .03, 0], 5, crease=50)
            for layer in wing:
                for root, tip, w in layer:
                    feather(m, root, tip, w, (.25, .1, 1))
    hull(gild, [(-.042, 1.0, .33), (.042, 1.0, .33), (0, 1.045, .35), (0, .97, .43), (0, .855, .405), (-.02, .90, .33), (.02, .90, .33)], 35)
    for x in (-.13, 0, .13):
        feather(m, (x * .6, .22, -.22), (x * 1.5, -.34 - .06 * (x == 0), -.36), .16, (0, .2, -1))


def fan(shoulder, wrist, n, a0, a1, l0, l1, w, z=0, spread=.85):
    """Feathers rooted from wrist to shoulder, sweeping from angle a0 to a1 (degrees, 0 = outward)."""
    shoulder, wrist = Vector(shoulder), Vector(wrist)
    out = []
    for i in range(n):
        t = i / (n - 1)
        p = wrist.lerp(shoulder, t * spread) + Vector((0, 0, z + .012 * (i % 2)))
        a = radians(a0 + (a1 - a0) * t ** .8)
        l = l0 + (l1 - l0) * t
        out.append((p, p + Vector((cos(a) * l, sin(a) * l, -.10 * cos(a) * l - .05)), w))
    return out


def leg(m, orb, r, x, gild=GOLD, toes=(-26, 0, 26)):
    """Feathered thigh and gripping talons wrapped over a sphere."""
    orb = Vector(orb)
    top = orb + Vector((x, r * .92, .0))
    loft(m, [oval(top.y + .20, .11, .13, 8, x=x * 1.15, z=orb.z + .02), oval(top.y + .06, .10, .11, 8, x=x * 1.1, z=orb.z + .03),
             oval(top.y - .03, .045, .05, 8, x=x, z=orb.z + .03)], 50)
    for t in toes:
        path = []
        for k, a in enumerate((8, 38, 66, 92)):
            a, b = radians(a), radians(t)
            d = Vector((sin(b) * sin(a) * .8, cos(a), cos(b) * sin(a)))
            p = orb + Vector((x * (1 - .25 * k / 3), 0, 0)) + d * (r + (.03 if k < 3 else .005))
            q = p - orb
            path.append(orb + q.normalized() * max(q.length, r + (.024 if k < 3 else .004)))
        tube(m, path[:3], [.036, .038, .030], 4, crease=60)
        tube(gild, path[2:], [.027, 0], 5, crease=60)


# ---------------------------------------------------------------- 1. the three wizards

def sleeve(m, p, q, r, w=(.10, .135, .175)):
    """Shoulder, elbow, wrist, with a hanging bell cuff that is hollow at the mouth."""
    p, q, r = map(Vector, (p, q, r))
    d = (r - q).normalized()
    drop = Vector((0, -.05, 0))
    tube(m, [p, p.lerp(q, .55), q, q.lerp(r, .72) + drop, q.lerp(r, .60) + drop * .6], [w[0], w[1] * .95, w[1], (w[2], w[2] * .85), w[2] * .62], 7, crease=35)
    tube(m, [q.lerp(r, .4), r], [.05, .042], 5)
    ball(m, *(r + d * .03), .064, 6, 3, sy=1.05)


def staff(foot, tip, gem):
    foot, tip = Vector(foot), Vector(tip)
    d = tip - foot
    tube(GOLD, [foot, foot + d * .04, foot + d * .055, tip], [.040, .040, .026, .022], 5)
    for t in (.36, .90):
        p = foot + d * t
        u = d.normalized()
        tube(BRASS, [p - u * .02, p, p + u * .02], [.028, .044, .028], 5, crease=20)
    q = d.to_track_quat('Y', 'Z')
    XF.append(XF[-1] @ Matrix.Translation(tip) @ q.to_matrix().to_4x4())
    for i in range(3):
        a = i * tau / 3
        s, c = sin(a), cos(a)
        tube(GOLD, [(0, -.02, 0), (.094 * s, .075, .094 * c), (.045 * s, .215, .045 * c)], [.02, .022, 0], 4)
    loft(gem, [[(0, .005, 0)], oval(.085, .052, n=5), [(0, .20, 0)]], 10)
    XF.pop()


def wizard(kind):
    """Aether wards, Spark strikes, Loom binds: same stone, three silhouettes. 2.3 m with the hat."""
    n = 16
    rows = [(0, .44, .42, 0, .10), (.05, .455, .435, 0, .13), (.30, .375, .36, 0, .12), (.58, .305, .29, .01, .08), (.82, .245, .225, .015, .04),
            (1.22, .27, .205, 0, 0), (1.36, .16, .15, 0, 0)]
    loft(MOON, [oval(y, a, b, n, z=z, fold=f, turn=pi / n) for y, a, b, z, f in rows], 34)
    loft(GOLD, [oval(y, a, b, 12, z=.015) for y, a, b in [(.795, .274, .252), (.86, .274, .252)]], 40)
    # Stole: two hanging bands with a gilt star on each.
    for s in (-1, 1):
        strap(AME, [(s * .10, 1.20, .215), (s * .095, .86, .272), (s * .105, .55, .325), (s * .125, .16, .420)], [.13, .12, .13, .16], .035, (0, .1, 1))
        with at(s * .117, .30, .392, rx=-16):
            star(GOLD, BRASS, .062, .024, 4, .014, .018)
    with at(0, .828, .268):
        star(GOLD, BRASS, .085, .036, 8, .025, .005)
    # Scalloped mantle.
    loft(AME, [oval(1.04, .345, .285, 12, fold=-.05, drop=.06), oval(1.22, .315, .235, 12), oval(1.34, .20, .175, 12), oval(1.42, .11, .11, 12)], 34)
    # Head and features.
    ball(MOON, 0, 1.52, .02, .165, 10, 5, sy=1.1, sz=1.02)
    hull(MOON, twin([(.022, 1.575, .175), (.042, 1.47, .175), (0, 1.475, .265), (0, 1.56, .20)]), 50)
    for s in (0, 1):
        with at(flip=bool(s)):
            tube(MOON, [(.02, 1.575, .188), (.075, 1.60, .180), (.14, 1.575, .125)], [.014, .026, 0], 5, (0, 0, 1))
            if kind != 'loom':
                tube(MOON, [(.0, 1.462, .20), (.075, 1.445, .205), (.15, 1.39, .175), (.175, 1.42, .165)], [.02, .034, .022, 0], 5, (0, 0, 1))
    if kind == 'aether':
        beard = [(1.47, .135, .085, .11), (1.36, .150, .095, .165), (1.20, .135, .085, .215), (1.03, .105, .07, .255), (.88, .07, .05, .285), (.74, 0, 0, .30)]
    elif kind == 'spark':
        beard = [(1.46, .12, .08, .12), (1.36, .10, .08, .17), (1.25, .06, .05, .215), (1.13, 0, 0, .27)]
    else:
        beard = []
    if beard:
        loft(MOON, [oval(y, a, b, 10, z=z, fold=.16, x=.03 * sin(j * 1.9)) if a else [(.03, y, z)] for j, (y, a, b, z) in enumerate(beard)], 24)
    # Headgear.
    if kind == 'loom':
        hood = [(1.27, .225, .20, -.02), (1.42, .235, .215, -.025), (1.60, .235, .215, -.03), (1.75, .195, .20, -.045), (1.87, .115, .14, -.09), (1.95, 0, 0, -.16)]
        loft(AME, [oval(y, a, b, 12, z=z) if a else [(0, y, z)] for y, a, b, z in hood], 50)
        rim = [(x * s, y, z) for s, L in ((-1, [(.16, 1.32, .16), (.205, 1.48, .165), (.18, 1.64, .165), (.10, 1.745, .165)]), (1, [(.10, 1.745, .165), (.18, 1.64, .165), (.205, 1.48, .165), (.16, 1.32, .16)])) for x, y, z in L]
        rim.insert(4, (0, 1.79, .17))
        tube(AME, rim, [.03] + [.042] * 7 + [.03], 6, (0, 0, 1))
        tube(GOLD, [(-.15, 1.64, .125), (-.08, 1.655, .185), (0, 1.64, .205), (.08, 1.655, .185), (.15, 1.64, .125)], .014, 4, (0, 1, 0))
        with at(0, 1.70, .205, rz=90):
            crescent(GOLD, .062, .034, .016, 8)
        for s in (-1, 1):                                    # braids
            path = [(s * .125, 1.42, .17), (s * .15, 1.28, .215), (s * .14, 1.12, .262), (s * .155, .97, .282), (s * .145, .83, .292)]
            tube(MOON, path, [.03, .048, .036, .046, .026], 5, crease=30)
            ball(GOLD, s * .145, .80, .295, .036, 6, 4)
    else:
        big = kind == 'spark'
        R = .43 if big else .385
        k = 14
        brim = lambda q, y, w: [(q * sin(i * tau / k), y + w * cos(2 * i * tau / k + .5) + (.03 if i % 2 else 0) * w * 8, .01 + q * cos(i * tau / k)) for i in range(k)]
        cone = [(1.66, .205, 0, .005), (1.80, .175, 0, 0), (1.95, .135, .015, -.01), (2.08, .10, .05, -.02), (2.19, .062, .12, -.02), (2.25, 0, .22, 0)] if not big else \
               [(1.66, .215, 0, .005), (1.79, .20, -.01, 0), (1.92, .165, -.04, 0), (2.02, .115, -.10, .01), (2.02, .075, -.20, .03), (1.93, 0, -.31, .05)]
        loft(AME, [brim(R * .55, 1.615, 0), brim(R, 1.612, .028), brim(R * .6, 1.655, .006)] , 45)
        loft(AME, [oval(y, a, a, 10, x=x, z=z) if a else [(x, y, z)] for y, a, x, z in cone], 45)
        q = cone[0][1]
        loft(GOLD, [oval(1.655, q + .024, n=12), oval(1.745, q + .006, n=12)], 40)
        with at(0, 1.70, q + .018, rx=-10):
            star(GLOW, GOLD, .07, .03, 5, .02, .004)
        if big:
            ball(GOLD, -.315, 1.90, .05, .036, 6, 4)
    # Raised right arm and its stave.
    foot, tip = Vector((-.62, .012, .24)), Vector((-.40, 2.42, -.10))
    hand = foot.lerp(tip, .60)
    sleeve(MOON, (-.20, 1.25, 0), (-.43, 1.14, .15), hand)
    staff(foot, tip, {'aether': RUNE, 'spark': HONEY, 'loom': IOL}[kind])
    # The other hand holds each wizard's craft.
    if kind == 'aether':
        sleeve(MOON, (.20, 1.25, 0), (.40, 1.02, .10), (.29, .93, .33))
        with at(.27, .97, .42, ry=16):
            r = lambda q, z: [(q * sin(a * tau / 12), q * cos(a * tau / 12), z) for a in range(12)]
            loft(lambda j, i: ENAM if j > 2 else GOLD, [r(.17, -.03), r(.21, -.01), r(.20, .025), r(.165, .025), r(.155, .012)], 30)
            annulus(RUNE, .112, .130, 12, .016)
            star(GOLD, BRASS, .10, .035, 6, .03, .014)
    elif kind == 'spark':
        sleeve(MOON, (.20, 1.25, 0), (.42, 1.06, .16), (.50, 1.26, .36))
        with at(.52, 1.33, .38, rz=-8, ry=10):
            plate(GOLD, [(-.02, -.02), (.10, .20), (.03, .19), (.09, .44), (-.10, .15), (-.02, .16)], -.022, .022, .008, front=HONEY)
    else:
        sleeve(MOON, (.20, 1.25, 0), (.40, 1.03, .10), (.27, .98, .35))
        with at(.27, 1.06, .40, rz=-14):
            turned(GOLD, [(-.17, 0), (-.13, .018), (-.095, .085), (-.075, .085), (-.055, .03, GOLD), (-.03, .055, IOL), (.05, .055, IOL), (.075, .03, IOL), (.095, .085), (.115, .085), (.15, .018), (.21, 0)], 6, crease=30)
        tube(IOL, [(.31, 1.07, .43), (.40, 1.0, .52), (.36, .78, .50), (.22, .66, .42), (.0, .70, .37), (-.16, .60, .40)], .012, 3)


def wizards():
    part('Wizards_Plinth')
    octo(TRIM, (0, 1.40), (.13, 1.40), (.16, 1.37))
    octo(PORP, (.10, 1.25), (.27, 1.25), (.30, 1.22))
    octo(TRIM, (.28, 1.10), (.36, 1.10), (.41, 1.02), (.78, 1.0), (.83, 1.06), (.92, 1.09), (.95, 1.06))
    octo(GOLD, (.785, 1.02), (.795, 1.045), (.822, 1.045), (.83, 1.02))
    octo(GOLD, (.415, 1.0), (.425, 1.04), (.45, 1.04), (.46, 1.0))
    for i in range(8):
        with at(ry=45 * i):
            with at(0, .60, .995):
                w = .31
                plate(BRASS, [(-w, -.115), (w, -.115), (w, .115), (-w, .115)], -.03, .035, .012, front=ONYX)
                for k in range(4):
                    rune(i * 3 + k * 5, (k - 1.5) * .148, -.065, .13, w=.018, z=.038)
        with at(ry=45 * i + 22.5):
            block(TRIM, 0, .41, 1.055, .13, .37, .10, 0)
            if i % 2 == 0:
                turned(GOLD, [(.94, .05), (1.02, .06), (1.11, 0)], 5, z=1.06)
    part('Wizards_Figures')
    with at(y=.95):
        turned(MOON, [(0, .36), (.8, .22), (1.5, .16), (1.62, 0)], 6)          # cloud of cloth joining the backs
        for i, k in enumerate(('aether', 'spark', 'loom')):
            with at(ry=120 * i):
                with at(z=.47):
                    wizard(k)
    c = (0, 3.755, 0)
    part('Wizards_GlowMoon', c)
    with at(*c, rz=62, ry=12):
        crescent(GLOW, .445, .20, .085, 16, 2.45, edge=BRASS)
    part('Wizards_GlowOrb', c)
    ball(ORB, .03, 3.80, 0, .185, 12, 7)


# ---------------------------------------------------------------- 2. the owl fountain

def ripple(r, n=20, w=.028):
    with at(rx=-90):
        annulus(FOAM, r - w / 2, r + w / 2, n)


def fountain():
    part('Fountain_Basin')
    c = 1 / cos(EIGHT)
    prof = [(0, 1.65), (.10, 1.65), (.15, 1.57), (.42, 1.53), (.47, 1.62), (.56, 1.62), (.585, 1.595), (.585, 1.38), (.55, 1.35), (.10, 1.32)]
    loft(lambda j, i: PORP if j == 2 else AME, [oval(y, r * c, n=8, turn=EIGHT) for y, r in prof], 20)
    for i in range(8):
        with at(ry=45 * i + 22.5):
            r = 1.55 * c
            block(AME, 0, 0, r, .24, .66, .22, 0)
            loft(lambda j, i: GOLD if j == 2 else AME, [oval(.66, .15, n=4, turn=pi / 4, z=r), oval(.71, .15, n=4, turn=pi / 4, z=r), oval(.76, .075, n=4, turn=pi / 4, z=r), [(0, .98, r)]], 15)
        with at(ry=45 * i):
            for s in (-1, 1):                                   # lancet pair and a gilt moon between
                with at(s * .33, .175, 1.562, rx=-8.5):
                    plate(AME, [(-.11, 0), (.11, 0), (.11, .13), (0, .235), (-.11, .13)], -.02, .035, .022, front=RUNE if i % 2 == 0 else ONYX)
            with at(.02, .295, 1.565, rx=-8.5, rz=-28):
                crescent(GOLD, .085, .045, .024, 6)
    part('Fountain_Tiers')
    turned(AME, [(.08, .62), (.30, .60), (.40, .46), (.47, .40)], 8, EIGHT, 20)
    flute = [(.40, .36, .0), (.56, .30, .14), (.95, .235, .14), (1.06, .30, .0), (1.12, .34, 0)]
    loft(AME, [oval(y, r, n=12, fold=f) for y, r, f in flute], 25)
    loft(GOLD, [oval(y, r, n=12) for y, r in [(1.02, .26), (1.03, .315), (1.065, .325), (1.075, .28)]], 40)
    for i in range(4):                                         # flying buttresses under the bowl
        with at(ry=90 * i + 45):
            tube(AME, [(0, .30, .80), (0, .62, .78), (0, .90, .66), (0, 1.10, .46)], [(.055, .085), (.05, .075), (.045, .07), (.05, .08)], 4, (0, 0, 1), 20, .5)
            loft(AME, [oval(.60, .08, n=4, turn=pi / 4, z=.82), oval(.68, .08, n=4, turn=pi / 4, z=.82), [(0, .90, .82)]], 15)
    bowl = [(1.08, .28, 0), (1.15, .58, .03), (1.26, .88, .05), (1.33, .96, .05), (1.41, 1.0, .05), (1.435, .97, .05), (1.435, .885, .05), (1.33, .82, .05)]
    loft(AME, [oval(y, r, n=20, fold=f) for y, r, f in bowl], 32)
    loft(GOLD, [oval(y, r, n=20, fold=.05) for y, r in [(1.315, .945), (1.32, .985), (1.345, .995), (1.35, .96)]], 32)
    loft(AME, [oval(y, r, n=12, fold=f) for y, r, f in [(1.30, .30, 0), (1.42, .24, .1), (1.56, .18, .1), (1.68, .40, 0), (1.76, .50, 0), (1.82, .51, 0), (1.82, .44, 0), (1.76, .40, 0)]], 32)
    loft(GOLD, [oval(y, r, n=12) for y, r in [(1.755, .485), (1.76, .525), (1.785, .535), (1.79, .50)]], 32)
    turned(GOLD, [(1.76, .20), (1.80, .22), (1.84, .19), (1.87, .20)], 10)
    part('Fountain_Owl')
    lift = 2.04
    orb = (0, 2.02, .02)
    with at(y=lift, z=-.05, s=1.0):
        sh, wr = (.24, .80, -.02), (.62, .93, -.06)
        wings = [fan(sh, wr, 8, 24, -84, .33, .70, .155, -.05), fan(sh, wr, 6, 10, -88, .24, .46, .15, .00), fan(sh, wr, 5, 4, -92, .15, .27, .14, .04)]
        owl(AME, ORB, wings)
        for s in (0, 1):
            with at(flip=bool(s)):
                tube(AME, [(.17, .78, .02), (.40, .885, .02), (.60, .95, -.02), (.70, .91, -.05)], [.09, .075, .055, 0], 6, crease=50)
    for x in (-.13, .13):
        leg(AME, orb, .25, x)
    part('Fountain_GlowWater')
    F = lambda y, r, n, f=0, t=0: emit([(WATER, [(0, y, 0), a, b]) for q in [oval(y, r, n=n, fold=f, turn=t)] for a, b in zip(q, q[1:] + q[:1])], closed=False)
    F(.47, 1.36 * c, 8, 0, EIGHT)
    F(1.385, .855, 20, .05)
    F(1.79, .425, 12)
    for y, rs in ((.476, (.78, 1.02)), (1.391, (.42, .60)), (1.796, (.33,))):
        for r in rs:
            with at(y=y):
                ripple(r, 20 if r > .5 else 14, .022)
    for i in range(8):
        with at(ry=45 * i):
            tube(WATER, [(0, 1.41, .86), (0, 1.445, .98), (0, 1.27, 1.13), (0, .47, 1.20)], [(.05, .014), (.055, .02), (.048, .022), (.065, .03)], 4, (0, 0, 1), 60)
            with at(0, .482, 1.19, rx=-90):
                annulus(FOAM, .06, .095, 7)
    for i in range(4):
        with at(ry=90 * i + 45):
            tube(WATER, [(0, 1.80, .42), (0, 1.835, .51), (0, 1.72, .60), (0, 1.39, .64)], [(.035, .012), (.04, .016), (.034, .018), (.045, .02)], 4, (0, 0, 1), 60)
    part('Fountain_GlowOrb', orb)
    ball(ORB, *orb, .25, 12, 7)


# ---------------------------------------------------------------- 3. the lunar sundial

ZODIAC = [
    [[(-.5, .5), (-.3, .8), (-.05, .5), (0, -.8), (.05, .5), (.3, .8), (.5, .5)]],
    [[(-.6, .9), (-.3, .4), (.3, .4), (.6, .9)], [(-.3, .4), (-.45, -.2), (0, -.7), (.45, -.2), (.3, .4)]],
    [[(-.6, .8), (.6, .8)], [(-.6, -.8), (.6, -.8)], [(-.25, .8), (-.25, -.8)], [(.25, .8), (.25, -.8)]],
    [[(.6, .6), (-.1, .7), (-.5, .35), (-.2, .1)], [(-.6, -.6), (.1, -.7), (.5, -.35), (.2, -.1)]],
    [[(-.4, -.4), (-.6, -.1), (-.3, .1), (-.3, .7), (.2, .8), (.35, .3), (.2, -.6), (.6, -.7)]],
    [[(-.7, .7), (-.7, -.6)], [(-.7, .7), (-.25, .7), (-.25, -.6)], [(-.25, .7), (.2, .7), (.2, -.8)], [(.2, .4), (.6, .1), (0, -.8)]],
    [[(-.7, -.7), (.7, -.7)], [(-.7, -.3), (-.25, -.3), (-.3, .4), (0, .7), (.3, .4), (.25, -.3), (.7, -.3)]],
    [[(-.7, .7), (-.7, -.6)], [(-.7, .7), (-.25, .7), (-.25, -.6)], [(-.25, .7), (.2, .7), (.2, -.6), (.7, -.7)]],
    [[(-.6, -.7), (.6, .7), (.05, .7)], [(.6, .7), (.6, .15)], [(-.45, .1), (.1, -.45)]],
    [[(-.6, .7), (-.3, .4), (-.3, -.4)], [(-.3, .5), (.15, .6), (.2, -.5), (-.1, -.8)], [(.2, -.1), (.6, -.1), (.5, -.5), (.2, -.5)]],
    [[(-.7, .2), (-.35, .55), (0, .2), (.35, .55), (.7, .2)], [(-.7, -.4), (-.35, -.05), (0, -.4), (.35, -.05), (.7, -.4)]],
    [[(-.55, .8), (-.2, 0), (-.55, -.8)], [(.55, .8), (.2, 0), (.55, -.8)], [(-.6, 0), (.6, 0)]]]


def sundial():
    part('Sundial_Base')
    turned(TRIM, [(0, 1.30), (.11, 1.30), (.14, 1.27)], 24, crease=30)
    turned(PORP, [(.12, 1.03), (.25, 1.03), (.28, 1.0)], 24, crease=30)
    turned(GOLD, [(.135, 1.055), (.145, 1.06), (.165, 1.06), (.17, 1.03)], 24, crease=30)
    turned(TRIM, [(.26, .62), (.33, .62), (.37, .54), (.42, .36), (.55, .27), (.66, .30), (.75, .48), (.80, .60)], 12, crease=30)
    turned(GOLD, [(.505, .27), (.515, .315), (.555, .325), (.565, .28)], 12, crease=30)
    for i in range(4):                                  # scrolled brackets carrying the dial
        with at(ry=90 * i + 45):
            tilt = .28 * cos(radians(90 * i + 45)) * .75
            top = .845 - tilt
            tube(TRIM, [(0, .28, .80), (0, .40, .86), (0, .52, .72), (0, .60, .60), (0, .5 + top * .3, .66), (0, top, .80)], [(.09, .06), (.085, .075), (.075, .06), (.07, .055), (.075, .06), (.09, .05)], 4, (0, 0, 1), 25, .5)
            tube(GOLD, [(-.075, .40, .815), (.075, .40, .815)], .052, 8)
    for i in range(8):                                  # the month in eight lamps
        with at(ry=45 * i + 22.5):
            turned(TRIM, [(.12, .115), (.18, .115), (.21, .07), (.33, .055), (.37, .10, GOLD), (.40, .085, GOLD)], 6, z=1.165)
            with at(0, .475, 1.165, ry=-45 * i - 22.5):
                lit = 1 - abs(i - 3.5) / 3.5                # waxes round the front, wanes behind
                n = 10
                rows = [[(0, -.105, 0)]] + [oval(-.105 * cos(pi * j / 5), .105 * sin(pi * j / 5), n=n, turn=pi / n) for j in range(1, 5)] + [[(0, .105, 0)]]
                full = [0, 3, 5, 7, 10, 7, 5, 3][i]
                loft(lambda j, q, full=full, i=i: GLOW if (q < full if i < 4 else q >= 10 - full) else ENAM, rows, 60)
    part('Sundial_Dial')
    with at(y=.93, rx=17):
        with at(rx=-90):                                # now drawing on the face: X right, Y away, Z up
            r = lambda q, z: [(q * sin(a * tau / 36), q * cos(a * tau / 36), z) for a in range(36)]
            loft(lambda j, i: [TRIM, TRIM, GOLD, GOLD, GOLD, ENAM][min(j, 5)], [r(.62, -.13), r(.94, -.07), r(1.0, -.05), r(1.03, .0), r(1.0, .035), r(.955, .035), r(.945, .012)], 30)
            annulus(TRIM, .665, .905, 36, .016)
            annulus(GOLD, .905, .925, 36, .020)
            annulus(GOLD, .640, .665, 36, .020)
            annulus(RUNE, .585, .603, 36, .017)
            for i in range(12):
                a = tau * i / 12
                mark(GOLD, [(.67 * sin(a), .67 * cos(a)), (.90 * sin(a), .90 * cos(a))], .016, .021)
                b = a + pi / 12
                with at(.785 * sin(b), .785 * cos(b), .024, rz=-degrees_(b)):
                    for s in ZODIAC[i]:
                        mark(RUNE if i % 3 == 0 else BRASS, [(x * .085, y * .085) for x, y in s], .017)
            for i in range(24):
                a = tau * i / 24
                mark(GOLD, [(.968 * sin(a), .968 * cos(a)), (.990 * sin(a), .990 * cos(a))], .02 if i % 2 else .045, .038)
            star(GOLD, BRASS, .40, .15, 8, .03, .014, pi / 8)
            star(GOLD, BRASS, .57, .13, 4, .05, .018)
            star(GOLD, BRASS, .44, .12, 4, .045, .016, pi / 4)
            star(GLOW, GOLD, .2, .07, 8, .055, .022, pi / 8)
    part('Sundial_Gnomon')
    with at(0, 1.565, 0, ry=-16):
        with at(rz=38):
            crescent(GOLD, .635, .23, .055, 24, 2.42, edge=BRASS)
        for s in (0, 1):                                # etched moonlight along the blade
            with at(ry=180 * s):
                w = []
                for k in range(9):
                    a = radians((38 if not s else -38 + 180) + 180 + (k - 4) * 21)
                    q = .635 - .055 - .035 * (1 - abs(k - 4) / 4)
                    w.append((q * cos(a), q * sin(a)))
                mark(RUNE, w, .016, .047)
        turned(BRASS, [(-.66, .17), (-.60, .16), (-.56, .10), (-.50, .085)], 8)
    p = (.10, 1.70, .02)
    part('Sundial_GlowStar', p)
    with at(*p, ry=-16):
        for s in (0, 1):
            with at(ry=180 * s):
                star(ORB, RUNE, .20, .06, 4, .055)
                star(ORB, RUNE, .125, .05, 4, .05, 0, pi / 4)


def degrees_(a):
    return a * 180 / pi


# ---------------------------------------------------------------- 4. the gargoyle perch

def lantern(top):
    """Hangs from (0, top, 0): ring, hood, six honey panes behind brass bars."""
    with at(y=top):
        ringpts = [(.055 * sin(a * tau / 8), -.055 + .055 * cos(a * tau / 8), 0) for a in range(9)]
        tube(GOLD, ringpts, .013, 4)
        turned(GOLD, [(-.70, 0), (-.655, .03), (-.625, .07), (-.60, .155), (-.565, .165), (-.55, .13)], 6, crease=25)
        turned(HONEY, [(-.56, .115), (-.30, .135)], 6, crease=20)
        turned(GOLD, [(-.305, .15), (-.29, .195), (-.265, .195), (-.19, .10), (-.15, .06), (-.125, .065), (-.105, 0)], 6, crease=25)
        for i in range(6):
            a = i * tau / 6
            tube(GOLD, [(.128 * sin(a), -.56, .128 * cos(a)), (.150 * sin(a), -.29, .150 * cos(a))], .014, 4)


def gargoyle():
    part('Gargoyle_Plinth', mossy=.55)
    block(TRIM, 0, 0, 0, 1.24, .12, 1.10, .03)
    block(PORP, 0, .10, 0, 1.10, .12, .96, .03)
    q = lambda y, r: oval(y, r * sqrt(2), n=4, turn=pi / 4)
    loft(BRICK, [q(.20, .44), q(.92, .40)], 15)
    for sx in (-1, 1):                                       # quoins
        for sz in (-1, 1):
            for j in range(5):
                k = .44 - .04 * j / 4.6
                w = .17 if j % 2 else .12
                block(TRIM, sx * (k - w / 2 + .025), .215 + j * .14, sz * (k - (.29 - w) / 2 + .025), w, .13, .29 - w, 0)
    loft(TRIM, [q(.90, .41), q(.93, .46), q(.99, .47), q(1.04, .53), q(1.12, .53), q(1.13, .52)], 15)
    loft(GOLD, [q(.925, .455), q(.935, .482), q(.965, .487), q(.975, .46)], 15)
    for i in range(4):
        with at(ry=90 * i):
            for x in (-.44, 0, .44) if i % 2 == 0 else (0,):   # merlons; the front middle one is the perch
                if i == 0 and x == 0:
                    continue
                block(TRIM, x, 1.12, .44, .20, .15, .17, .025)
            with at(0, .32, .432, rx=-3):                       # lancet niche with a glowing sigil
                plate(TRIM, [(-.19, 0), (.19, 0), (.19, .30), (.12, .43), (0, .52), (-.12, .43), (-.19, .30)], -.03, .03, .025, front=ONYX)
                if i:
                    with at(0, .25, .033, rz=-30):
                        annulus(HONEY, .085, .10, 12)
                        star(GOLD, BRASS, .07, .025, 4, .015)
    block(TRIM, 0, 1.12, .12, .50, .07, .62, .03)
    part('Gargoyle_Owl', mossy=.35)
    with at(0, 1.27, -.05, s=.80):
        with at(rx=13):
            sh, wr = (.20, .74, -.14), (.50, 1.40, -.24)
            wings = [fan(sh, wr, 8, -77, -98, 1.18, .70, .17, -.06), fan(sh, wr, 6, -78, -99, .74, .46, .16, -.01), fan(sh, wr, 5, -80, -100, .40, .28, .15, .035)]
            owl(AME, HONEY, wings, horn=True)
            for s in (0, 1):
                with at(flip=bool(s)):
                    tube(AME, [(.13, .66, -.04), (.27, .92, -.14), (.42, 1.24, -.22), (.51, 1.44, -.25), (.58, 1.42, -.26)], [.09, .085, .07, .06, .045], 6, crease=50)
                    tube(GOLD, [(.51, 1.43, -.25), (.55, 1.56, -.22), (.52, 1.65, -.16)], [.045, .03, 0], 5)
    # Left foot grips the ledge; right leg reaches out over it with the lantern.
    for t in (-28, 0, 28):
        a = radians(t)
        d = Vector((sin(a), 0, cos(a)))
        p = Vector((-.15, 1.235, .17))
        tube(AME, [p, p + d * .11 + Vector((0, .035, 0)), p + d * .21 + Vector((0, -.005, 0))], [.04, .036, .028], 5)
        tube(GOLD, [p + d * .20, p + d * .255 + Vector((0, .0, 0)), p + d * .29 + Vector((0, -.045, 0))], [.027, .02, 0], 5)
    loft(AME, [oval(1.52, .12, .15, 8, x=-.14, z=.06), oval(1.36, .10, .12, 8, x=-.145, z=.10), oval(1.21, .05, .06, 8, x=-.15, z=.15)], 50)
    knee, claw = Vector((.17, 1.44, .36)), Vector((.13, 1.36, .66))
    tube(AME, [(.13, 1.50, .04), (.17, 1.50, .22), knee, claw], [.13, .12, .075, .045], 8, crease=50)
    for t in (-1, 0, 1, 2):
        s = .055 * t
        if t == 2:
            path = [claw + Vector((0, .0, -.02)), claw + Vector((0, -.06, -.055)), claw + Vector((0, -.12, -.03)), claw + Vector((0, -.135, .02))]
        else:
            path = [claw, claw + Vector((s, .03, .075)), claw + Vector((s * .8, -.045, .115)), claw + Vector((s * .4, -.125, .075))]
        tube(AME, path[:3], [.036, .036, .027], 5)
        tube(GOLD, path[2:], [.026, 0], 5)
    tube(AME, [(0, 1.38, -.26), (.10, 1.24, -.46), (.34, 1.20, -.54), (.50, 1.05, -.50), (.55, .82, -.44), (.50, .66, -.50)], [.06, .05, .042, .036, .03, .026], 6, crease=60)
    feather(AME, (.51, .70, -.50), (.47, .44, -.56), .15, (.6, 0, -1))
    part('Gargoyle_GlowLantern', (.13, 1.27, .715))
    with at(.13, 0, .715):
        lantern(1.30)


# ---------------------------------------------------------------- 5. the sunken guardian

def drape(x, y, z, rx, ry, rz, n=12, hang=.22, m=BED):
    """A quilt of moss over a shoulder, with ragged hanging tails."""
    rows = [[(x, y + ry + .03, z)]]
    for a, j in ((.38, .04), (.72, .06)):
        rows.append([(x + rx * sin(i * tau / n) * a * rng.uniform(.9, 1.1), y + ry * sqrt(1 - a * a) + j * rng.uniform(.5, 1), z + rz * cos(i * tau / n) * a) for i in range(n)])
    low = [(-hang * rng.uniform(.6, 1.25) if i % 2 else rng.uniform(.0, .07)) for i in range(n)]
    rows.append([(x + rx * 1.05 * sin(i * tau / n), y + ry * .22 + low[i], z + rz * 1.05 * cos(i * tau / n)) for i in range(n)])
    rows.append([(x + rx * .86 * sin(i * tau / n), y + ry * .22 + low[i] * .5, z + rz * .86 * cos(i * tau / n)) for i in range(n)])
    loft(m, rows, 45)


def vine(pts, leaves=3):
    tube(BED, pts, [.02] * (len(pts) - 1) + [0], 4)
    for i in range(leaves):
        a, b = Vector(pts[i % (len(pts) - 1)]), Vector(pts[i % (len(pts) - 1) + 1])
        p = a.lerp(b, .5)
        feather(BED, p, p + Vector((rng.choice((-1, 1)) * .10, -.07, .03)), .07, (0, .3, 1), .01)


def fern(x, y, z, r, n=6):
    a0 = rng.random() * tau
    for i in range(n):
        a = a0 + i * tau / n
        d = Vector((sin(a), 0, cos(a)))
        p = Vector((x, y, z))
        q = p + d * r * .55 + Vector((0, r * .75, 0))
        e = p + d * r + Vector((0, r * .45, 0))
        s = d.cross(Vector((0, 1, 0))) * r * .13
        up = Vector((0, .012, 0))
        loft(BED, [[p - s * .4, p + up, p + s * .4, p - up], [q - s, q + up * 2, q + s, q - up], [e]], 30)


def shroom(x, y, z, h):
    turned(FOAM, [(y - .03, .3 * h * .3), (y + h * .75, .2 * h * .3)], 5, x=x, z=z)
    turned(RUNE, [(y + h * .62, h * .16), (y + h * .66, h * .38), (y + h * .85, h * .27), (y + h, 0)], 7, x=x, z=z, crease=50)


def guardian():
    part('Guardian_Mound', mossy=.0)
    n = 26
    edge = []
    for i in range(n):
        a = i * tau / n
        r = 1.60 * (1 - .10 * (.5 + .5 * sin(3 * a + 1.3)) * abs(cos(a)))
        edge.append((r * sin(a), r * .86 * cos(a)))
    rows = []
    for k, h in ((1, 0), (.95, .10), (.80, .26), (.58, .40), (.30, .50)):
        rows.append([(x * k, h + (noise.noise(Vector((x * k * 1.7, 3, z * k * 1.7))) * .13 if 0 < k < 1 else 0) * (h > 0), z * k) for x, z in edge])
    loft(BED, rows, 60)
    part('Guardian_Rubble', mossy=.9)
    for x, z, w, h, d in [(-1.22, .55, .46, .36, .40), (-.62, 1.02, .40, .26, .34), (.28, 1.12, .34, .24, .28), (1.22, .20, .40, .40, .44),
                          (1.05, -.62, .50, .46, .44), (-1.12, -.55, .52, .50, .46), (.0, -1.10, .56, .34, .40), (.70, .98, .24, .22, .22)]:
        boulder(OLD, x, .05, z, w, h, d)
    with at(-1.02, .20, .82, rz=20, ry=30, rx=12):                 # a fallen crown block with a rune
        block(OLD, 0, 0, 0, .40, .30, .28, .04)
        rune(3, 0, .07, .17, w=.022, z=.146)
    part('Guardian_Colossus', mossy=.95)
    pose = dict(x=-.05, y=.42, z=-.12, rz=15, rx=-5, ry=9, s=.985)
    with at(**pose):
        N = 16
        sq = lambda y, a, b, z=0, e=.62: [(a * abs(sin(i * tau / N)) ** e * (1 if sin(i * tau / N) >= 0 else -1), y, z + b * abs(cos(i * tau / N)) ** e * (1 if cos(i * tau / N) >= 0 else -1)) for i in range(N)]
        loft(OLD, [sq(-.50, .60, .42), sq(.45, .70, .47, .02), sq(.98, .80, .50, .03), sq(1.30, .74, .44), sq(1.50, .42, .33), sq(1.60, .30, .28)], 38)
        hull(OLD, twin([(.05, 1.22, .50), (.52, 1.24, .44), (.60, .86, .50), (.10, .62, .60), (.05, .80, .62), (.40, 1.0, .575), (.0, 1.20, .45), (.3, 1.25, .3), (.3, .7, .3)]), 24)
        loft(OLD, [sq(1.36, .52, .44), sq(1.42, .60, .52), sq(1.54, .56, .47), sq(1.62, .38, .34)], 28)       # gorget
        for s in (-1, 1):                                                                                          # lamed pauldrons
            with at(s * .76, 1.12, 0, rz=-s * 16):
                for y, r, h in ((-.30, .37, .24), (-.12, .43, .28), (.02, .47, .40)):
                    loft(OLD, [oval(y, r * .97, r * 1.0, 14), oval(y + .06, r, r * 1.05, 14), oval(y + h * .62, r * .82, r * .86, 14), oval(y + h * .92, r * .42, r * .45, 14), [(0, y + h, 0)]], 42)
                loft(OLD, [oval(-1.5, .24, .25, 10), oval(-.55, .29, .30, 10), oval(-.2, .30, .31, 10)], 45)
        # Head: a helmed face cut in broad planes.
        with at(0, 1.56, .06, rx=5, rz=-4):
            loft(OLD, [sq(.0, .27, .27), sq(.16, .37, .36, .02, .75), sq(.55, .43, .41, .01, .8), sq(.85, .43, .42, 0, .85)], 45)
            loft(OLD, [oval(.80, .47, .47, 16), oval(.86, .50, .50, 16), oval(.96, .49, .49, 16), oval(1.00, .45, .45, 16), oval(1.20, .38, .39, 16), oval(1.36, .22, .24, 16), oval(1.42, .06, .07, 16)], 34)
            hull(OLD, twin([(.0, .74, .55), (.0, .88, .53), (.40, .84, .40), (.38, .72, .36), (.20, .70, .47), (.0, .80, .30)]), 30)      # brow
            hull(OLD, twin([(.045, .76, .43), (.10, .44, .42), (.0, .42, .60), (.055, .47, .56), (.0, .74, .53)]), 40)                    # nose
            for s in (-1, 1):
                hull(OLD, [(s * a, b, c) for a, b, c in [(.12, .50, .42), (.33, .60, .33), (.37, .40, .27), (.17, .34, .42), (.24, .52, .43)]], 40)    # cheekbone
                hull(OLD, [(s * a, b, c) for a, b, c in [(.33, .92, .38), (.49, .92, .12), (.50, .30, .10), (.37, .10, .30), (.31, .30, .43), (.36, .62, .43), (.44, .30, .30), (.40, .6, .0), (.38, .2, .05)]], 26)   # cheek guard
                strap(RUNE, [(s * .085, .655, .436), (s * .19, .67, .420), (s * .275, .69, .372)], [.045, .075, .03], .05, (s * .3, 0, 1), 40)
            hull(OLD, twin([(.0, .345, .50), (.15, .325, .435), (.0, .30, .505), (.11, .295, .43), (0, .32, .35)]), 40)
            hull(OLD, twin([(.0, .275, .49), (.12, .285, .43), (.0, .235, .485), (.09, .235, .42), (0, .26, .34)]), 40)
            for x, l, w in ((-.24, .30, .13), (-.12, .43, .14), (0, .52, .15), (.12, .43, .14), (.24, .30, .13)):          # stone beard
                y = .22 + abs(x) * .3
                z = .43 - abs(x) * .45
                strap(OLD, [(x, y, z - .05), (x * 1.02, y - l * .45, z + .06), (x * .9, y - l * .85, z + .07), (x * .8, y - l, z + .05)], [w, w * 1.1, w * .8, .02], .13, (0, 0, 1), 22)
            with at(ry=-90):                                                                                                # crest, one bite missing
                plate(OLD, [(.44, .94), (.60, 1.02), (.58, 1.24), (.44, 1.48), (.27, 1.60), (.18, 1.50), (.07, 1.55), (.02, 1.72), (-.20, 1.70), (-.42, 1.52), (-.56, 1.20), (-.58, .94), (-.42, .92), (-.2, 1.2), (.2, 1.2)], -.065, .065, .02, 20)
            with at(0, .985, .545, rx=-8, rz=90):
                crescent(OLD, .15, .085, .05, 10)
        bvh = tree()
        for w, pts in [(.05, [(.10, 1.20), (.02, 1.08), (.12, .98), (.03, .84), (.16, .70), (.08, .52)]), (.036, [(.12, .98), (.27, 1.02), (.36, .92), (.50, .96)]),
                       (.034, [(.03, .84), (-.12, .80), (-.20, .66), (-.34, .62)]), (.03, [(-.20, .66), (-.18, .50), (-.26, .40)]),
                       (.044, [(-.98, 1.52), (-.88, 1.36), (-.96, 1.24), (-.82, 1.08), (-.88, .92)]), (.03, [(-.96, 1.24), (-1.10, 1.18), (-1.14, 1.06)]),
                       (.044, [(.70, 1.50), (.80, 1.36), (.74, 1.24), (.90, 1.10)]), (.03, [(.74, 1.24), (.62, 1.16)]),
                       (.034, [(.36, 2.78), (.28, 2.66), (.33, 2.56), (.24, 2.44)]), (.030, [(-.26, 2.22), (-.20, 2.10), (-.27, 2.00), (-.22, 1.90)])]:
            crack(bvh, pts, w)
        for i, x in enumerate((-.42, -.28, .30, .44)):                                                                      # name cut on the breast
            loc, nor, _, _ = bvh.ray_cast(XF[-1] @ Vector((x, 1.09, 4)), (XF[-1].to_3x3() @ Vector((0, 0, -1))).normalized())
            crack(bvh, [(x - .035, 1.16), (x - .035, 1.02), (x + .035, 1.08)] if i % 2 else [(x, 1.17), (x + .03, 1.09), (x - .03, 1.08), (x, 1.01)], .024, .05)
    part('Guardian_Sword', mossy=.9)
    with at(.88, .0, .52, rz=-15, rx=-8, ry=-14):
        dia = lambda y, a, b: [(-a, y, 0), (-a * .45, y, b), (a * .45, y, b), (a, y, 0), (a * .45, y, -b), (-a * .45, y, -b)][::-1]
        loft(OLD, [dia(.02, .20, .065), dia(.98, .215, .07)], 15)
        hull(OLD, twin([(.20, .92, .12), (.20, .92, -.12), (.14, 1.20, .13), (.14, 1.20, -.13), (0, .84, .13), (0, .84, -.13), (.24, 1.02, .0)]), 25)
        for s in (-1, 1):
            tube(OLD, [(s * .12, 1.07, 0), (s * .30, 1.07, 0), (s * .42, 1.02, 0), (s * .49, .91, 0), (s * .43, .84, 0)], [(.10, .10), (.085, .085), (.085, .085), (.07, .07), (.035, .035)], 6, (0, 0, 1), 30)
        tube(OLD, [(0, 1.15, 0), (0, 1.85, 0)], [.088, .075], 8)
        for j in range(5):
            y = 1.24 + j * .13
            turned(OLD, [(y - .04, .085), (y, .118), (y + .04, .085)], 8, crease=30)
        ball(OLD, 0, 1.98, 0, .165, 10, 6, crease=30)
        for s in (0, 1):
            with at(0, 1.98, 0, ry=180 * s):
                annulus(RUNE, .055, .085, 10, .160)
                with at(0, 1.055 - 1.98, .135):
                    star(RUNE, RUNE, .085, .03, 4, .02)
        for k in range(4):
            rune(k * 3 + 1, 0, .30 + k * .16, .115, w=.02, z=.071)
    part('Guardian_Moss')
    with at(**pose):
        with at(-.80, 1.12, 0, rz=16):
            drape(.03, .02, 0, .47, .42, .52, 14, .30)
        with at(0, 1.56, .06, rx=5, rz=-4):
            drape(-.20, .98, -.08, .36, .40, .42, 12, .20)
        with at(.80, 1.12, 0, rz=-16):
            drape(.10, .10, -.12, .34, .34, .36, 10, .20)
        vine([(-.52, 1.36, .48), (-.50, 1.18, .55), (-.55, 1.0, .56), (-.51, .82, .56)])
        vine([(-.36, 2.42, .42), (-.40, 2.22, .47), (-.37, 2.02, .46), (-.42, 1.84, .42)])
    with at(.88, .0, .52, rz=-15, rx=-8, ry=-14):
        drape(-.26, 1.06, 0, .17, .10, .13, 8, .20)
    for x, z, r in [(-1.28, .10, .26), (.42, .92, .24), (-.28, 1.12, .20), (1.30, -.20, .24)]:
        fern(x, .16, z, r)
    for x, y, z, h in [(.12, .24, 1.05, .17), (.25, .22, 1.10, .12), (-1.36, .10, .42, .15), (.62, .25, .82, .14), (-.44, .20, 1.14, .13), (-.76, .24, .92, .16)]:
        shroom(x, y, z, h)


ALL = {'statue_three_wizards_v4': wizards, 'statue_owl_fountain_v4': fountain, 'statue_lunar_sundial_v4': sundial,
       'statue_gargoyle_perch_v4': gargoyle, 'statue_sunken_guardian_v4': guardian}


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .30, .62, 1)
    bg.inputs[1].default_value = .55
    bloom(sc)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(16, 0), (-5, 0), (-7, .3), (-8.6, 1.3), (-9.4, 3), (-9.7, 18)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-50, 50)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.045, .038, .110, 1)
    p.inputs['Roughness'].default_value = .5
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
        gl.inputs['Threshold'].default_value = 1.2
        gl.inputs['Strength'].default_value = .28
        gl.inputs['Size'].default_value = .5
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


WARM, ICE, MAUVE = (1, .66, .40), (.24, .62, 1), (.62, .36, 1)


def shoot(sc, path):
    """OptiX first; the CPU takes over if there is no device or the card is out of memory."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        assert any(d.use for d in prefs.devices), 'no OptiX device'
        sc.cycles.device = 'GPU'
        bpy.ops.render.render(write_still=True)
        print('RENDERED on OPTIX', path)
    except Exception as e:
        print('OPTIX unavailable, using CPU:', e)
        sc.cycles.device = 'CPU'
        bpy.ops.render.render(write_still=True)
        print('RENDERED on CPU', path)


def sheet():
    sc = studio(1600, 900, 16)
    for stem, x, z, yaw in [('statue_sunken_guardian_v4', -5.75, -.2, 8), ('statue_lunar_sundial_v4', -2.80, .75, 8), ('statue_three_wizards_v4', .0, -.6, -8),
                            ('statue_owl_fountain_v4', 3.25, -.1, -10), ('statue_gargoyle_perch_v4', 5.95, .45, -18)]:
        place(stem, x, z, yaw)
    lamp((-7, 9.5, 11), (-1, 1.6, 0), 2600, WARM, 3.5)
    lamp((9, 6, 11), (2, 1.6, 0), 1100, (.72, .68, 1), 6)
    lamp((9, 8, -6), (2, 2, 0), 2400, ICE, 3)
    lamp((-9.5, 7.5, -6), (-3, 2, 0), 2000, MAUVE, 3)
    camera(sc, (-.35, 4.3, 17.6), (-.35, 1.92, 0), 42)
    shoot(sc, SHEET)


def closeups(folder):
    for stem, (d, y, eye) in {'statue_three_wizards_v4': (10.5, 2.1, 1.2), 'statue_owl_fountain_v4': (10.5, 1.7, 1.9), 'statue_lunar_sundial_v4': (7.6, 1.05, 1.9),
                              'statue_gargoyle_perch_v4': (6.8, 1.35, .8), 'statue_sunken_guardian_v4': (10, 1.7, 1.2)}.items():
        if ONLY and stem not in ONLY:
            continue
        sc = studio(1500, 900, 16)
        off = d * .205
        place(stem, -off, 0, 6)
        place(stem, off, 0, 130)
        lamp((-6, 7, 8), (0, y, 0), 1300, WARM, 2.5)
        lamp((7, 4, 7), (0, y, 0), 420, (.72, .66, 1), 4)
        lamp((5, 6, -4.5), (0, y, 0), 1100, ICE, 2)
        camera(sc, (0, y + eye, d), (0, y, 0), 40)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    close = [w[6:] for w in words if w.startswith('close=')]
    ONLY = [n for n in ALL for w in words if '=' not in w and w not in ('build', 'sheet') and w in n]
    try:
        if not [w for w in words if w in ('build', 'sheet') or w.startswith('close=')] or 'build' in words:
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
        if not [w for w in words if w in ('build', 'sheet') or w.startswith('close=')] or 'sheet' in words:
            sheet()
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
