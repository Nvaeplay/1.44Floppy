"""Phase 7 asset pack, sheet 14: seven hero relics.

  blender --background --factory-startup --python build_relics_pack.py            export + proof sheet
  blender ... --python build_relics_pack.py -- --only crown,floppy                export some, no sheet
  blender ... --python build_relics_pack.py -- --closeups <dir>                   also render each alone

Modelled in Godot metres, Y up, front facing +Z. Only finish() changes axes.
Floating or turning pieces are their own nodes, with the pivot where they would spin.
"""
import bpy, bmesh, math, random, sys, zlib
import numpy as np
from math import sin, cos, pi, tau, radians
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/relics'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_14_relics.png'

rng = random.Random(1440)

# ---------------------------------------------------------------- painted surfaces

N = 256


def hexc(h):
    return np.array([v / 255 for v in bytes.fromhex(h)])


def ramp(t, stops):
    t = np.clip(t, 0, 1)
    xs = [s[0] for s in stops]
    cs = np.array([hexc(s[1]) for s in stops])
    return np.stack([np.interp(t, xs, cs[:, k]) for k in range(3)], -1)


def cloud(seed, power=1.6, sx=1.0, sy=1.0):
    """Tiling noise, 0..1. sx or sy above 1 stretches it into a grain."""
    white = np.random.default_rng(seed).normal(size=(N, N))
    fy, fx = np.meshgrid(np.fft.fftfreq(N) * N, np.fft.fftfreq(N) * N, indexing='ij')
    f = np.sqrt((fx * sx) ** 2 + (fy * sy) ** 2)
    f[0, 0] = 1e9
    v = np.fft.ifft2(np.fft.fft2(white) / f ** power).real
    lo, hi = np.percentile(v, [2, 98])
    return np.clip((v - lo) / (hi - lo), 0, 1)


def cells(seed, count):
    """Tiling Voronoi: distance to nearest seed, and gap to the second nearest."""
    pts = np.random.default_rng(seed).random((count, 2))
    y, x = np.mgrid[0:N, 0:N] / N
    d = []
    for px, py in pts:
        dx = np.abs(x - px)
        dy = np.abs(y - py)
        d.append(np.hypot(np.minimum(dx, 1 - dx), np.minimum(dy, 1 - dy)))
    d = np.sort(np.array(d), axis=0)[:2] * math.sqrt(count)
    return d[0], d[1] - d[0]


def project_tex(name, box=None, mirror=False):
    img = bpy.data.images.load(str(TEX / f'p_{name}.png'), check_existing=True)
    w, h = img.size
    a = np.array(img.pixels[:], dtype='f').reshape(h, w, 4)[::-1, :, :3]
    if box:
        x0, y0, x1, y1 = box
        a = a[y0:y1, x0:x1]
    size = N // 2 if mirror else N
    iy = np.linspace(0, a.shape[0] - 1, size)
    ix = np.linspace(0, a.shape[1] - 1, size)
    if a.shape[0] == 2 * size and a.shape[1] == 2 * size:
        a = a.reshape(size, 2, size, 2, 3).mean((1, 3))
    else:
        y0, x0 = iy.astype(int), ix.astype(int)
        y1, x1 = np.minimum(y0 + 1, a.shape[0] - 1), np.minimum(x0 + 1, a.shape[1] - 1)
        ty, tx = (iy - y0)[:, None, None], (ix - x0)[None, :, None]
        a = ((a[y0][:, x0] * (1 - tx) + a[y0][:, x1] * tx) * (1 - ty)
             + (a[y1][:, x0] * (1 - tx) + a[y1][:, x1] * tx) * ty)
    if mirror:
        a = np.concatenate([a, a[:, ::-1]], 1)
        a = np.concatenate([a, a[::-1]], 0)
    return a


GEMS = {  # painted ramps, one column each: shadow, body, light, spark
    'cyan': ['06325e', '0f8fd0', '4fe6ff', 'eaffff'],
    'violet': ['2a0a5e', '7a24d6', 'c46bff', 'fbe6ff'],
    'void': ['3a0f8c', '5a45ee', '3fd0ff', 'e6ffff'],
    'emerald': ['04382c', '0c9a5c', '4df59a', 'eafff0'],
    'amber': ['7a2404', 'e8780c', 'ffc23c', 'fff6cc'],
    'steel': ['4a4378', '8f8cc4', 'cfd3f4', 'ffffff'],
}


def pictures():
    """name -> (albedo HxWx3 sRGB top row first, height or None)"""
    out = {}
    a = project_tex('amethyst_stone')
    out['stone'] = (a, a.mean(2))
    out['darkstone'] = (np.clip(a * np.array([.50, .46, .60]) + .012, 0, 1), a.mean(2))
    a = project_tex('trim_stone', (288, 276, 462, 356), True)
    out['trim'] = (np.clip(a * 1.12, 0, 1), None)
    a = project_tex('obsidian_tech')
    out['hex'] = (np.clip(a * np.array([1.35, 1.25, 1.55]), 0, 1), a.mean(2))
    a = project_tex('plank_wood', (268, 20, 328, 410), True)
    g = a.mean(2)
    g = (g - g.min()) / (g.max() - g.min())
    out['mahogany'] = (ramp(g, [(0, '2d0c12'), (.45, '7a2c1e'), (.8, 'b5532f'), (1, 'e08c50')]), None)

    d, gap = cells(3, 90)
    dent = np.clip(d * 1.1, 0, 1)
    t = .50 * dent + .55 * cloud(11, 1.7) - .05
    gold = [(0, '7a3a12'), (.35, 'cf8420'), (.68, 'f7b93e'), (1, 'ffeaa6')]
    out['gold'] = (ramp(t, gold), dent)
    d, gap = cells(5, 60)
    dent = np.clip(d * 1.15, 0, 1)
    t = .6 * dent + .45 * cloud(12, 1.7) - .08
    out['brass'] = (ramp(t, [(0, '5a2a1c'), (.4, 'a8662a'), (.75, 'd99a44'), (1, 'ffdc98')]), dent)
    t = .25 + .5 * cloud(13, 1.1, 1, 14) + .25 * cloud(14, 1.8)
    out['brushed'] = (ramp(t, gold), None)
    t = .7 * cloud(15, 1.7) + .3 * cloud(16, .6)
    out['velvet'] = (ramp(t, [(0, '4e0a2c'), (.5, '951440'), (1, 'cf3560')]), None)
    d, gap = cells(7, 260)
    t = np.clip(gap * 1.8, 0, 1) * .55 + .45 * cloud(17, 1.6)
    out['leather'] = (ramp(t, [(0, '150c30'), (.5, '34245f'), (1, '5d469a')]), np.clip(gap * 2, 0, 1))
    t = .65 * cloud(18, 1.8) + .35 * cloud(19, 1.2, 1, 7)
    out['parchment'] = (ramp(t, [(0, 'c9a06a'), (.35, 'ead0a0'), (1, 'fff5da')]), None)
    t = .6 * cloud(20, 1.2, 9, 1) + .4 * cloud(21, 1.8)
    out['silk'] = (ramp(t, [(0, '6e0820'), (.5, 'c4183a'), (1, 'ff6272')]), None)
    t = .7 * cloud(22, 1.9, 1, 2.5) + .3 * cloud(23, 1.3)
    out['onyx'] = (ramp(t, [(0, '120b26'), (.6, '2a1c50'), (1, '5a45a0')]), None)
    t = .5 * cloud(24, 1.0) + .5 * cloud(25, 1.8)
    out['cork'] = (ramp(t, [(0, '6b3d24'), (.5, 'b07a48'), (1, 'e2b47c')]), None)

    g = np.zeros((N, N, 3))
    wide = N // 8
    v = np.linspace(1, 0, N)
    for i, stops in enumerate(GEMS.values()):
        c = ramp(v, list(zip((0, .38, .76, 1), stops)))
        g[:, i * wide:(i + 1) * wide] = c[:, None]
    out['gems'] = (g, None)
    return out


# name: picture, metres per repeat, tint, metallic, roughness, emission, alpha
LOOK = {
    'Stone': ('stone', .62, None, 0, .82, 0, 1),
    'DarkStone': ('darkstone', .62, None, .05, .66, 0, 1),
    'TrimStone': ('trim', .40, None, 0, .62, 0, 1),
    'HexObsidian': ('hex', .40, None, .25, .36, 0, 1),
    'Onyx': ('onyx', .35, None, .2, .28, 0, 1),
    'Orichalcum': ('gold', .30, None, .72, .31, .10, 1),
    'Brass': ('brass', .42, None, .75, .36, .06, 1),
    'BrushedGold': ('brushed', .30, None, .72, .28, .10, 1),
    'Velvet': ('velvet', .35, None, 0, .92, 0, 1),
    'Leather': ('leather', .30, None, .05, .55, 0, 1),
    'Parchment': ('parchment', .45, None, 0, .80, .05, 1),
    'Mahogany': ('mahogany', .30, None, 0, .42, 0, 1),
    'Silk': ('silk', .25, None, .05, .38, .05, 1),
    'Cork': ('cork', .15, None, 0, .85, 0, 1),
    'Gemfire': ('gems', 1, None, .1, .16, .85, 1),
    'Wax': (None, 1, 'b3122e', 0, .34, .06, 1),
    'Ink': (None, 1, '4a2658', 0, .8, 0, 1),
    'Leaf': (None, 1, '3fb655', 0, .5, .08, 1),
    'Runelight': (None, 1, '43e6ff', 0, .3, 2.4, 1),
    'Glint': (None, 1, 'fff4e0', 0, .3, 1.2, 1),
    'Glass': (None, 1, 'cfc4ff', 0, .06, 0, .20),
}
IDS = {k: i for i, k in enumerate(LOOK)}
UNSHADED = {'Gemfire', 'Runelight', 'Glint', 'Glass'}   # no baked shade on these
mats = []


def image(name, arr, data=False):
    im = bpy.data.images.new(name, N, N, alpha=False)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    px = np.ones((N, N, 4), 'f')
    px[:, :, :3] = np.clip(arr, 0, 1)[::-1]
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im


def paint():
    pics = pictures()
    albedo, relief = {}, {}
    for k, (a, h) in pics.items():
        albedo[k] = image('relic_' + k, a)
        if h is not None:
            h = h ** .6
            dx = np.roll(h, 1, 1) - np.roll(h, -1, 1)
            dy = np.roll(h, -1, 0) - np.roll(h, 1, 0)
            v = np.stack([1.5 * dx, 1.5 * dy, np.ones_like(h)], -1)
            relief[k] = image('relic_' + k + '_n', .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None], True)
    for name, (pic, _, tint, metal, rough, emit, alpha) in LOOK.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes.get('Principled BSDF')
        rgb = [((v / 255) ** 2.2) for v in bytes.fromhex(tint or 'ffffff')] + [1]
        for k, v in [('Base Color', rgb), ('Metallic', metal), ('Roughness', rough), ('Alpha', alpha),
                     ('Emission Color', rgb), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if pic:
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = albedo[pic]
            src = t.outputs[0]
            if emit:
                nt.links.new(src, p.inputs['Emission Color'])
            if pic in relief:
                r = nt.nodes.new('ShaderNodeTexImage')
                r.image = relief[pic]
                nm = nt.nodes.new('ShaderNodeNormalMap')
                nt.links.new(r.outputs[0], nm.inputs['Color'])
                nt.links.new(nm.outputs[0], p.inputs['Normal'])
        if name not in UNSHADED:
            c = nt.nodes.new('ShaderNodeVertexColor')
            c.layer_name = 'Shade'
            x = nt.nodes.new('ShaderNodeMix')
            x.data_type = 'RGBA'
            x.blend_type = 'MULTIPLY'
            x.inputs[0].default_value = 1
            if pic:
                nt.links.new(src, x.inputs[6])
            else:
                x.inputs[6].default_value = rgb
            nt.links.new(c.outputs[0], x.inputs[7])
            nt.links.new(x.outputs[2], p.inputs['Base Color'])
        elif pic:
            nt.links.new(src, p.inputs['Base Color'])
        mats.append(m)


# ---------------------------------------------------------------- geometry kit

groups = {}
batch = None
X = Matrix()


def group(name, pivot=(0, 0, 0)):
    global batch
    batch = groups.setdefault(name, dict(pivot=Vector(pivot), v=[], f=[], uv=[], m=[], sharp=set()))


def T(x=0, y=0, z=0):
    return Matrix.Translation((x, y, z))


def R(axis, deg):
    return Matrix.Rotation(radians(deg), 4, axis)


def S(x, y=None, z=None):
    return Matrix.Diagonal((x, x if y is None else y, x if z is None else z, 1))


class at:
    """with at(T(..) @ R(..)): everything inside is placed by it"""
    def __init__(self, m):
        self.m = m

    def __enter__(self):
        global X
        self.old = X
        X = X @ self.m

    def __exit__(self, *_):
        global X
        X = self.old


def part(mat, verts, faces, uvs=None, angle=38, solid=True):
    """One closed solid. mat is a name, or a name per face. Winding is worked out here."""
    names = [mat] * len(faces) if isinstance(mat, str) else mat
    bm = bmesh.new()
    lay = bm.loops.layers.uv.new()
    local = [Vector(v) for v in verts]
    bv = [bm.verts.new(X @ v) for v in local]
    for i, f in enumerate(faces):
        if len(set(f)) < 3:
            continue
        try:
            bf = bm.faces.new([bv[j] for j in f])
        except ValueError:
            continue
        bf.material_index = IDS[names[i]]
        bf.smooth = True
        if uvs:
            co = uvs[i]
        else:
            n = Vector()
            for a, b in zip(f, f[1:] + f[:1]):
                n += local[a].cross(local[b])
            k = max(range(3), key=lambda j: abs(n[j]))
            s = LOOK[names[i]][1]
            co = [((p.z if k == 0 else p.x) / s, (p.z if k == 1 else p.y) / s) for p in (local[j] for j in f)]
        for l, c in zip(bf.loops, co):
            l[lay].uv = c
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    if solid:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if bm.calc_volume(signed=True) < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.normal_update()
    bm.verts.index_update()
    base = len(batch['v'])
    batch['v'] += [v.co.copy() for v in bm.verts]
    for f in bm.faces:
        batch['f'].append([base + l.vert.index for l in f.loops])
        batch['uv'].append([l[lay].uv.copy() for l in f.loops])
        batch['m'].append(f.material_index)
    lim = radians(angle)
    for e in bm.edges:
        if len(e.link_faces) != 2 or e.calc_face_angle(0) > lim or \
                e.link_faces[0].material_index != e.link_faces[1].material_index:
            batch['sharp'].add(tuple(sorted(base + v.index for v in e.verts)))
    bm.free()


def loft(mat, rows, closed=False, caps=True, edge_mats=None, **kw):
    """Skin over rings that all have the same number of points."""
    n = len(rows[0])
    verts = [p for r in rows for p in r]
    faces, names = [], []
    for i in range(len(rows) if closed else len(rows) - 1):
        a, b = i * n, (i + 1) % len(rows) * n
        for j in range(n):
            k = (j + 1) % n
            faces.append([a + j, a + k, b + k, b + j])
            names.append(edge_mats[j] if edge_mats else mat)
    if caps and not closed:
        faces += [list(range(n))[::-1], [(len(rows) - 1) * n + j for j in range(n)]]
        names += [mat, mat]
    part(names, verts, faces, **kw)


def ring(r, y, n, turn=0.0, sz=1.0):
    return [(r * sin(tau * j / n + turn), y, sz * r * cos(tau * j / n + turn)) for j in range(n)]


def lathe(mat, prof, n=16, turn=0.0, sz=1.0, **kw):
    """prof: (radius, height) from bottom to top"""
    loft(mat, [ring(max(r, 1e-6), y, n, turn, sz) for r, y in prof], **kw)


def hoop(mat, radius, section, n=40, edge_mats=None, **kw):
    """Ring in the XY plane around Z. section: closed polygon of (radial, axial)."""
    rows = []
    for i in range(n):
        a = tau * i / n
        rows.append([((radius + d) * cos(a), (radius + d) * sin(a), z) for d, z in section])
    loft(mat, rows, closed=True, edge_mats=edge_mats, **kw)


def rounded(r, n=6):
    return [(r * cos(tau * j / n), r * sin(tau * j / n)) for j in range(n)]


def tube(mat, path, r, n=6, closed=False, **kw):
    """Round bar along a path. r may be a list, one per point."""
    path = [Vector(p) for p in path]
    c = len(path)
    rs = r if isinstance(r, (list, tuple)) else [r] * c
    rows = []
    u = None
    for i, p in enumerate(path):
        a = path[i - 1] if i or closed else p
        b = path[(i + 1) % c] if i < c - 1 or closed else p
        t = (b - a).normalized()
        u = t.orthogonal().normalized() if u is None else (u - t * u.dot(t)).normalized()
        w = t.cross(u)
        rows.append([p + (u * cos(tau * j / n) + w * sin(tau * j / n)) * max(rs[i], 1e-6) for j in range(n)])
    loft(mat, rows, closed=closed, angle=kw.pop('angle', 60), **kw)


def ball(mat, p, r, n=8, rows=5):
    with at(T(*p)):
        lathe(mat, [(r * sin(pi * i / rows), -r * cos(pi * i / rows)) for i in range(rows + 1)], n, caps=False, angle=60)


def inset(poly, d):
    """Move every edge of a counter-clockwise outline inwards by d."""
    out = []
    c = len(poly)
    for i in range(c):
        p, q, s = (Vector(poly[k][:2]) for k in (i - 1, i, (i + 1) % c))
        a, b = (q - p).normalized(), (s - q).normalized()
        na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x))
        m = na + nb
        k = max(m.length_squared / 2, .35)
        out.append(tuple(q + m * (d / k)))
    return out


def ccw(poly):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))
    return list(poly) if area > 0 else list(poly)[::-1]


def plate(mat, poly, z0, z1, bevel=0.0, back=False, **kw):
    """Outline in XY, thickened from z0 to z1, front edge chamfered (and back too)."""
    poly = ccw(poly)
    lift = lambda q, z: [(x, y, z) for x, y in q]
    rows = []
    if back:
        rows += [lift(inset(poly, bevel), z0), lift(poly, z0 + bevel)]
    else:
        rows += [lift(poly, z0)]
    if bevel:
        rows += [lift(poly, z1 - bevel), lift(inset(poly, bevel), z1)]
    else:
        rows += [lift(poly, z1)]
    loft(mat, rows, angle=kw.pop('angle', 25), **kw)


def border(mat, poly, width, z0, z1, bevel):
    """Picture-frame moulding following an outline."""
    poly = ccw(poly)
    a, b, c, d = poly, inset(poly, bevel), inset(poly, width - bevel), inset(poly, width)
    rows = [[(*a[i], z0), (*a[i], z1 - bevel), (*b[i], z1), (*c[i], z1), (*d[i], z1 - bevel), (*d[i], z0)]
            for i in range(len(poly))]
    loft(mat, rows, closed=True, angle=25)


def block(mat, w, h, d, bevel=.008):
    """Chamfered box, centred in x and z, sitting on y = 0."""
    def lay(k, y):
        a, b, c = w / 2 - k, d / 2 - k, min(bevel, w / 4, d / 4)
        return [(-a + c, y, b), (a - c, y, b), (a, y, b - c), (a, y, -b + c),
                (a - c, y, -b), (-a + c, y, -b), (-a, y, -b + c), (-a, y, b - c)]
    loft(mat, [lay(bevel, 0), lay(0, bevel), lay(0, h - bevel), lay(bevel, h)], angle=25)


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ngon(r, n, turn=0.0, x=0.0, y=0.0):
    return [(x + r * cos(tau * i / n + turn), y + r * sin(tau * i / n + turn)) for i in range(n)]


def starpoly(r, points=4, waist=.3, long=None):
    out = []
    for i in range(points * 2):
        d = r * waist if i % 2 else (r if long is None or i % 4 == 0 else long)
        a = pi * i / points + pi / 2
        out.append((d * cos(a), d * sin(a)))
    return out


def moonpoly(r, bite=.80, shift=.36, n=11, turn=0.0):
    """Crescent opening towards +Y before turning."""
    top = pi / 2
    g = 2.25
    a = [(r * cos(-top + g * (2 * i / n - 1)), r * sin(-top + g * (2 * i / n - 1))) for i in range(n + 1)]
    p, q = a[0], a[-1]
    cy = shift * r
    ri = math.hypot(q[0], q[1] - cy)
    e = math.atan2(q[1] - cy, q[0])
    s = math.atan2(p[1] - cy, p[0])
    if e > 0:
        e -= tau
    if s > 0:
        s -= tau
    lo, hi = max(s, e), min(s, e)
    b = [(ri * cos(lo + (hi - lo) * i / n), cy + ri * sin(lo + (hi - lo) * i / n)) for i in range(n + 1)][1:-1]
    pts = a + b
    c, s = cos(turn), sin(turn)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def gem(col, rows, lo=.12, hi=.86, caps=True):
    """Cut stone: every facet takes its own slice of the painted ramp."""
    n = len(rows[0])
    verts = [Vector(p) for r in rows for p in r]
    faces = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j]
             for i in range(len(rows) - 1) for j in range(n)]
    if caps:
        faces += [list(range(n))[::-1], [(len(rows) - 1) * n + j for j in range(n)]]
    u = (list(GEMS).index(col) + .5) / 8
    ys = [v.y for v in verts]
    y0, y1 = min(ys), max(ys)
    uvs = []
    for k, f in enumerate(faces):
        j = k % n
        shade = (.0, .30, .12, .42, .06, .36)[(j + 2 * (k // n)) % 6]
        uvs.append([(u, min(.97, lo + (hi - lo) * (.55 * (verts[i].y - y0) / (y1 - y0) + shade + .06 * (m in (1, 2)))))
                    for m, i in enumerate(f)])
    part('Gemfire', verts, faces, uvs, angle=1)


def crystal(col, r, h, n=6, waist=.0, turn=.2, **kw):
    """Double-pointed shard, centred on the origin along Y."""
    gem(col, [ring(1e-6, -h / 2, n, turn), ring(r, -h * (.12 + waist), n, turn),
              ring(r * .92, h * (.10 + waist), n, turn), ring(1e-6, h / 2, n, turn)], caps=False, **kw)


def stud(col, r, depth, n=6, sy=1.0, turn=0.0):
    """Faceted jewel set on a surface, facing +Z."""
    with at(R('X', 90)):
        flat = lambda q, y: [(a, y, -c * sy) for a, _, c in ring(q, 0, n, turn)]
        gem(col, [flat(r, 0), flat(r, depth * .35), flat(r * .55, depth)])


def bar(mat, p, q, w, z0, z1):
    p, q = Vector(p), Vector(q)
    t = (q - p).normalized() * w / 2
    s = Vector((-t.y, t.x))
    plate(mat, [tuple(p - t - s), tuple(q + t - s), tuple(q + t + s), tuple(p - t + s)], z0, z1)


def trace(points, w, z0, z1, node=.0, mat='Runelight'):
    """Circuit line, ending in a round pad"""
    for a, b in zip(points, points[1:]):
        bar(mat, a, b, w, z0, z1)
    if node:
        plate(mat, ngon(node, 6, 0, *points[-1]), z0, z1 + .001)


DIGITS = {'1': [((1.1, 0), (1.1, 4)), ((1.1, 4), (.35, 3.2)), ((.3, 0), (1.9, 0))],
          '4': [((1.6, 0), (1.6, 4)), ((1.6, 4), (.1, 1.4)), ((.1, 1.4), (2.2, 1.4))],
          '.': [((.3, 0), (.32, 0))]}


def digits(text, x, y, h, w, z0, z1, mat='Runelight'):
    k = h / 4
    adv = {'.': 1.2}
    total = sum(adv.get(c, 3) for c in text) - .8
    x -= total * k / 2
    for c in text:
        for a, b in DIGITS[c]:
            bar(mat, (x + a[0] * k, y + a[1] * k), (x + b[0] * k, y + b[1] * k), w, z0, z1)
        x += adv.get(c, 3) * k


def leaf(mat, length, width, droop):
    rows = []
    for i in range(6):
        t = i / 5
        w = width * sin(pi * t ** .8) * .5 + 1e-5
        y = droop * t * t
        x = length * t
        rows.append([(x, y + .22 * w, w), (x, y - .1 * w, 0), (x, y + .22 * w, -w), (x, y - .1 * w - .004, 0)])
    loft(mat, rows, angle=30)


def claw(mat, path, r0, r1, n=6):
    """Tapering talon"""
    c = len(path) - 1
    tube(mat, path, [r0 + (r1 - r0) * (i / c) ** 1.3 for i in range(c + 1)], n)


def curve(points, steps=4):
    """Catmull-Rom through the points"""
    p = [Vector(q) for q in points]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for k in range(steps):
            t = k / steps
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


# ---------------------------------------------------------------- finishing

faults = []
DIRS = []
for _i in range(28):
    _z = math.sqrt(1 - (_i + .5) / 28)
    _a = _i * 2.399963
    _r = math.sqrt(1 - _z * _z)
    DIRS.append(Vector((_r * cos(_a), _r * sin(_a), _z)))


def finish():
    """Meshes from the groups, with contact shade baked into vertex colour."""
    glass = IDS['Glass']
    v, f = [], []
    for g in groups.values():
        o = len(v)
        v += g['v']
        f += [[o + i for i in q] for q, m in zip(g['f'], g['m']) if m != glass]
    tree = BVHTree.FromPolygons(v, f)
    plain = {IDS[k] for k in UNSHADED}
    objs = []
    for name, g in groups.items():
        me = bpy.data.meshes.new(name)
        p = g['pivot']
        me.from_pydata([(q.x - p.x, -(q.z - p.z), q.y - p.y) for q in g['v']], [], g['f'])
        used = sorted(set(g['m']))
        for m in used:
            me.materials.append(mats[m])
        me.polygons.foreach_set('material_index', [used.index(m) for m in g['m']])
        me.polygons.foreach_set('use_smooth', [True] * len(g['f']))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for q in g['uv'] for uv in q for c in uv])
        sharp = me.attributes.new('sharp_edge', 'BOOLEAN', 'EDGE')
        sharp.data.foreach_set('value', [tuple(sorted(e.vertices)) in g['sharp'] for e in me.edges])
        me.update()
        shade = me.color_attributes.new('Shade', 'FLOAT_COLOR', 'CORNER')
        memo = {}
        cols = []
        for poly in me.polygons:
            skip = g['m'][poly.index] in plain
            for li in poly.loop_indices:
                if skip:
                    cols += (1, 1, 1, 1)
                    continue
                n = me.corner_normals[li].vector
                n = Vector((n.x, n.z, -n.y))
                vi = me.loops[li].vertex_index
                key = (vi, round(n.x, 2), round(n.y, 2), round(n.z, 2))
                if key not in memo:
                    o = g['v'][vi] + n * .0025
                    u = n.orthogonal().normalized()
                    w = n.cross(u)
                    lit = 0
                    for d in DIRS:
                        r = u * d.x + w * d.y + n * d.z
                        hit = tree.ray_cast(o, r, .16)[3]
                        lit += 1 if hit is None else .75 * (hit / .16) ** .7
                        if hit is None and r.y < 0 and o.y / -r.y < .16:
                            lit -= .6 * (1 - o.y / -r.y / .16)
                    memo[key] = max(0, lit / len(DIRS)) ** 1.15
                a = memo[key]
                cols += (.30 + .70 * a, .22 + .78 * a, .46 + .54 * a, 1)
        shade.data.foreach_set('color', cols)
        o = bpy.data.objects.new(name, me)
        o.location = (p.x, -p.z, p.y)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    groups.clear()
    return objs


def export(name):
    objs = finish()
    bpy.context.view_layer.update()
    tris = sum(len(o.data.loop_triangles) for o in objs)
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    path = OUT / f'{name}.glb'
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
                              export_lights=False, export_cameras=False, export_animations=False,
                              export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    print(f'RELIC {name:36s} tris {tris:5d}  w {hi[0]-lo[0]:.3f} h {hi[2]:.3f} d {hi[1]-lo[1]:.3f}  '
          f'min.y {lo[2]:+.4f}  {path.stat().st_size // 1024} KB  {[(o.name, len(o.data.loop_triangles)) for o in objs]}')
    for o in objs:
        me = o.data
        bpy.data.objects.remove(o, do_unlink=True)
        bpy.data.meshes.remove(me)
    if not 600 <= tris <= 3800:
        faults.append(f'{name}: {tris} tris')
    if abs(lo[2]) > 1e-3:
        faults.append(f'{name}: lowest point {lo[2]:.4f}')


# ---------------------------------------------------------------- the relics

def astrolabe():
    group('Plinth')
    e = pi / 8
    lathe('Stone', [(.205, 0), (.215, .012), (.215, .034), (.196, .048)], 8, e)
    lathe('Stone', [(.168, .046), (.142, .066), (.132, .108), (.150, .134)], 8, e)
    lathe('TrimStone', [(.166, .130), (.182, .142), (.182, .162), (.166, .174)], 8, e)
    lathe('Orichalcum', [(.180, .044), (.186, .050), (.180, .058), (.166, .058)], 8, e)
    lathe('Orichalcum', [(.146, .172), (.150, .180), (.120, .186), (.096, .180), (.03, .176)], 16)
    for i in range(8):
        with at(R('Y', 45 * i)):
            if i % 2 == 0:
                with at(T(0, .094, .124) @ R('X', -8)):
                    plate('Orichalcum', moonpoly(.026), -.006, .008, .003)
                    with at(T(0, .008, .002)):
                        stud('cyan', .009, .009, 4)
            else:   # carved corner buttress
                with at(R('Y', 22.5)):
                    claw('TrimStone', curve([(0, .040, .186), (0, .072, .172), (0, .108, .146), (0, .134, .160)], 2), .017, .010, 5)
    with at(T(0, .181, 0) @ R('X', -90)):
        hoop('Runelight', .083, [(-.003, 0), (.003, 0), (.003, .003), (-.003, .003)], 24)

    c = (0, .475, 0)
    lean = T(*c) @ R('Y', -16)
    g, o = 'Orichalcum', 'Onyx'
    group('Ring_Outer', c)
    with at(lean):
        sec = [(.018, -.011), (.018, .011), (.012, .016), (-.009, .016), (-.015, .011), (-.015, -.011), (-.009, -.016), (.012, -.016)]
        hoop(g, .210, sec, 44, [g, g, o, g, g, g, o, g], angle=30)
        for i in range(24):
            big = i % 6 == 3
            with at(R('Z', 15 * i + 7.5)):
                plate('Runelight' if big else g, rect(.202, -.0026, .2205, .0026) if big else rect(.204, -.0016, .2195, .0016), -.0185, .0185)
        for i in range(4):
            with at(R('Z', 90 * i)):
                lathe(g, [(.012, .224), (.014, .229), (.009, .235)], 8)
                with at(T(0, .2505, 0)):
                    crystal('cyan', .0125, .039, 4, turn=0)
    mid = lean @ R('Y', 62)
    group('Ring_Mid', c)
    with at(mid):
        sec = [(.006, -.026), (.010, -.022), (.004, -.018), (.004, .018), (.010, .022), (.006, .026), (-.006, .026), (-.006, -.026)]
        hoop(o, .166, sec, 40, [g, g, o, g, g, g, o, g], angle=30)
        for i in range(12):   # star map set round the band
            with at(R('Z', 30 * i + 15) @ T(.170, 0, 0) @ R('Y', 90)):
                plate('Runelight' if i % 3 == 0 else g, starpoly(.012, 4, .32), -.001, .003)
        for s in (0, 180):    # gimbal pins to the outer ring
            with at(R('Z', s)):
                lathe(g, [(.008, .172), (.008, .197)], 6)
                ball(g, (0, .182, 0), .011, 8, 4)
    group('Ring_Inner', c)
    with at(mid @ R('X', 66)):
        sec = [(.008, -.006), (.008, .006), (0, .011), (-.008, .006), (-.008, -.006), (0, -.011)]
        hoop(g, .118, sec, 36, angle=70)
        for s in (-90, 90):
            with at(R('Z', s)):
                lathe(g, [(.006, .122), (.006, .162)], 6)
                ball('Onyx', (0, .139, 0), .010, 8, 4)
        for i in range(8):
            with at(R('Z', 45 * i + 22.5) @ T(.126, 0, 0) @ R('Z', -90)):
                lathe(g, [(.007, 0), (.0001, .014)], 4)
    group('Core', c)
    with at(T(*c) @ R('Z', -10)):
        crystal('cyan', .046, .158, 6, .06, lo=.2, hi=.95)
        with at(R('X', 90)):
            hoop(g, .052, [(.004, -.004), (.004, .004), (-.006, .004), (-.006, -.004)], 6)
        for i in range(3):
            with at(R('Y', 120 * i + 30) @ T(.070, .012 * (i - 1), 0) @ R('Z', -14)):
                crystal('void', .009, .042, 4)
    export('relic_sector_zero_astrolabe_v4')


def pillow(mat, w, d, h, n=32, trim=None):
    """Stuffed cushion, flat underneath, corners pulled out"""
    def out(t, k, y):
        c, s = cos(t), sin(t)
        sq = (abs(c) ** 5 + abs(s) ** 5) ** (-1 / 5)
        pull = 1 - .10 * (1 - abs(sin(2 * t)) ** 1.5)
        return (w / 2 * c * sq * pull * k, y, d / 2 * s * sq * pull * k)
    ts = [tau * (j + .5) / n for j in range(n)]
    prof = [(.80, 0), (.93, .10), (.99, .30), (1, .42), (.985, .55), (.92, .74), (.76, .91), (.45, .99), (.02, 1)]
    loft(mat, [[out(t, k, y * h) for t in ts] for k, y in prof], angle=75)
    if trim:
        tube(trim, [out(t, 1.005, .42 * h) for t in ts], .0075, 5, closed=True)
        for q in range(4):
            t = pi / 4 + q * pi / 2
            x, y, z = out(t, 1.0, .42 * h)
            with at(T(x, y, z) @ R('Y', math.degrees(math.atan2(x, z)))):
                ball(trim, (0, 0, .008), .016, 8, 5)
                with at(T(0, -.008, .016)):
                    lathe('Silk', [(.013, -.046), (.012, -.028), (.006, -.006), (.004, .004)], 7)
                    lathe(trim, [(.0095, -.020), (.010, -.014), (.007, -.010)], 7)


def grimoire():
    group('Cushion')
    pillow('Velvet', .755, .52, .135, 32, 'Orichalcum')
    # bolster that props up the head of the book
    with at(T(0, .172, -.148) @ R('Z', 90)):
        lathe('Velvet', [(.02, -.265), (.052, -.262), (.069, -.235), (.074, 0), (.069, .235), (.052, .262), (.02, .265)], 14, angle=60)
        for s in (-1, 1):
            lathe('Orichalcum', [(.026, s * .262), (.022, s * .272), (.002, s * .276)], 8)

    group('Grimoire')
    tilt = T(0, .205, .012) @ R('X', 27)   # page plane: x across, y up out of the page, z towards the reader
    with at(tilt):
        W, D = .315, .212
        for s in (-1, 1):
            slope = R('Z', s * 5)
            flat = T(0, 0, 0) @ slope @ R('X', -90)   # plates now lie in the cover plane, facing up
            x0, x1 = s * .016, s * (W + .020)
            lo, hi = min(x0, x1), max(x0, x1)
            with at(flat):
                plate('Leather', rect(lo, -D - .016, hi, D + .016), -.016, 0, .004, True)
                border('Orichalcum', rect(lo + .004, -D - .012, hi - .004, D + .012), .010, -.004, .004, .002)
                for t in (-1, 1):   # brass corners wrap both sides
                    cx, cy = s * (W + .025), t * (D + .021)
                    k = .066
                    plate('Brass', [(cx, cy), (cx - s * k, cy), (cx - s * k * .62, cy - t * k * .30),
                                    (cx - s * k * .30, cy - t * k * .62), (cx, cy - t * k)], -.021, .006, .003, True)
                    with at(T(cx - s * .018, cy - t * .018, .006)):
                        stud('violet', .0085, .007, 6)
                for t in (-1, 1):   # fore-edge clasps
                    bx = s * (W + .018)
                    plate('Brass', rect(min(bx, bx + s * .030), t * .088 - .017, max(bx, bx + s * .030), t * .088 + .017), -.014, .003, .003, True)
                    with at(T(bx + s * .018, t * .088, .003)):
                        plate('Orichalcum', ngon(.011, 8), 0, .004, .002)
            # page block, swelling out of the gutter
            top = lambda q: .010 + .046 * (1 - math.exp(-q * 17)) * (1 - .55 * q ** 1.5)
            qs = [0, .025, .06, .11, .19, .36, .58, .80, .94, 1]
            sec = [(s * (.004 + q * W), top(q) + q * W * sin(radians(5))) for q in qs]
            und = [(s * (.004 + q * W), .001 + q * W * sin(radians(5))) for q in (1, 0)]
            loft('Parchment', [[(x, y, z) for x, y in sec + und] for z in (-D, D)], angle=50)
            for i in range(2):   # loose upper leaves, slightly proud of the block
                g = .003 + .0035 * i
                lift = [(s * (.006 + q * (W - .008 - .014 * i)), top(q) + q * W * sin(radians(5)) + g * min(1, q * 9) + (.010 * i * max(0, q - .8) * 5)) for q in qs[1:]]
                loft('Parchment', [[(x, y, z) for x, y in lift] + [(x, y - .0014, z) for x, y in lift[::-1]]
                                   for z in (-D + .006 + .004 * i, D - .006 - .004 * i)], angle=50)
            surf = lambda q: top(q) + q * W * sin(radians(5)) + .0072 + .05 * max(0, q - .8)

            def line(mat, q0, q1, z, w):
                pts = [q0 + (q1 - q0) * i / 4 for i in range(5)]
                loft(mat, [[(s * (.006 + q * (W - .022)), surf(q) + h, z + k) for k, h in ((-w, 0), (w, 0), (w, .0016), (-w, .0016))] for q in pts])
            q = .53
            x = s * (.006 + q * (W - .022))
            slant = math.degrees(math.atan2(surf(q + .15) - surf(q - .15), .30 * (W - .022)))
            seat = T(x, surf(q) + .003, 0) @ R('Z', s * slant) @ R('X', -90)
            if s < 0:   # the ward itself
                with at(seat):
                    hoop('Orichalcum', .100, [(.007, 0), (.007, .004), (0, .009), (-.007, .004), (-.007, 0)], 32, angle=20)
                    hoop('Orichalcum', .066, [(.003, 0), (.003, .006), (-.003, .006), (-.003, 0)], 24)
                    plate('Orichalcum', starpoly(.094, 8, .42, .064), .001, .009, .003)
                    for i in range(8):
                        with at(R('Z', 45 * i + 22.5) @ T(.083, 0, 0)):
                            plate('Runelight', [(-.007, -.005), (.007, 0), (-.007, .005)], 0, .006)
                    with at(T(0, 0, .008)):
                        stud('violet', .027, .017, 8)
                for z in (-.170, -.150, .150, .170):
                    line('Ink', .22, .86, z, .0024)
            else:       # text, and a small moon chart
                for i, z in enumerate((-.172, -.150, -.128, -.106, .084, .106, .128, .150, .172)):
                    line('Ink', .20, (.88, .80, .88, .62)[i % 4], z, .0026)
                with at(seat @ T(0, .012, 0)):
                    hoop('Orichalcum', .062, [(.004, 0), (.004, .004), (-.004, .004), (-.004, 0)], 24)
                    plate('Orichalcum', moonpoly(.040, turn=pi / 5), 0, .006, .002)
                    with at(T(-.010, .013, 0)):
                        plate('Runelight', starpoly(.021, 4, .3), 0, .006)
        # spine
        loft('Leather', [[(-.024, -.014, z), (-.012, -.024, z), (.012, -.024, z), (.024, -.014, z), (.016, -.001, z), (-.016, -.001, z)]
                         for z in (-D - .016, D + .016)], angle=50)
        for z in (-.15, -.05, .05, .15):
            loft('Brass', [[(-.027, -.015, z + k), (-.013, -.028, z + k), (.013, -.028, z + k), (.027, -.015, z + k)] for k in (-.007, .007)])
        # ribbon marker spilling over the foot of the book
        path = [(.006, .024, .05), (.010, .024, .16), (.014, .026, .222), (.018, .004, .246), (.024, -.040, .252), (.034, -.080, .262)]
        path = curve(path, 2)
        loft('Silk', [[(p.x - .009, p.y, p.z), (p.x + .009, p.y, p.z), (p.x + .009, p.y + .002, p.z + .002), (p.x - .009, p.y + .002, p.z + .002)] for p in path], angle=60)

    group('Star_Glyphs', (0, .46, 0))
    for x, y, z, r, a, halo in [(0, .545, -.02, .052, 0, True), (-.175, .490, -.04, .030, 14, False), (.180, .505, -.05, .034, -12, True),
                                (-.085, .592, -.06, .020, 24, False), (.092, .610, -.05, .022, -20, False), (.265, .425, .0, .019, 30, False), (-.272, .415, .0, .021, -26, False)]:
        with at(T(x, y, z) @ R('Y', a) @ R('Z', a / 3)):
            star = starpoly(r, 4, .27, r * .72)
            mid = [(px, py, 0) for px, py in star]
            peak = r * .20
            m = len(star)
            part('Runelight', mid + [(0, 0, peak), (0, 0, -peak)],
                 [[i, (i + 1) % m, m] for i in range(m)] + [[(i + 1) % m, i, m + 1] for i in range(m)], angle=1)
            if halo:
                hoop('Orichalcum', r * .86, [(.0022, -.0022), (.0022, .0022), (-.0022, .0022), (-.0022, -.0022)], 20)
    export('relic_astral_grimoire_v4')


def shine(path, w):
    """Painted highlight lying on glass"""
    rows = []
    for i, (p, n) in enumerate(path):
        p, n = Vector(p), Vector(n).normalized()
        t = (Vector(path[min(i + 1, len(path) - 1)][0]) - Vector(path[max(i - 1, 0)][0])).normalized()
        s = t.cross(n) * w * (.35 + .65 * sin(pi * (i + .5) / len(path)))
        rows.append([p - s, p + s, p + s + n * .001, p - s + n * .001])
    loft('Glint', rows, angle=60)


def cork(y, r, h, mat='Cork'):
    lathe(mat, [(r * .86, y), (r * .92, y + h * .45), (r * 1.12, y + h * .5), (r * 1.12, y + h * .88), (r * .95, y + h)], 12)


def liquid(col, rows, lo=.18, hi=.92):
    """Smooth glowing body: ramp climbs with height"""
    n = len(rows[0])
    verts = [Vector(p) for r in rows for p in r]
    faces = [[i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j] for i in range(len(rows) - 1) for j in range(n)]
    faces += [list(range(n))[::-1], [(len(rows) - 1) * n + j for j in range(n)]]
    u = (list(GEMS).index(col) + .5) / 8
    y0, y1 = rows[0][0][1], rows[-1][0][1]
    v = lambda p: lo + (hi - lo) * max(0, min(1, (p.y - y0) / (y1 - y0))) ** 1.3
    uvs = [[(u, v(verts[i])) for i in f] for f in faces]
    uvs[-1] = [(u, .93)] * n
    part('Gemfire', verts, faces, uvs, angle=50)


def potions():
    group('Tray')
    sz = .60
    prof = [(.330, 0), (.345, .004), (.352, .012), (.384, .026), (.392, .040), (.386, .046), (.376, .040), (.345, .024), (.325, .019), (.001, .019)]
    lathe('Brass', prof, 36, sz=sz, angle=50)
    hoopz = [(x, .0225, z) for x, _, z in ring(.300, 0, 36, 0, sz)]
    tube('Orichalcum', hoopz, .0045, 4, closed=True)
    for s in (-1, 1):
        tube('Orichalcum', curve([(s * .366, .034, -.075), (s * .405, .050, -.058), (s * .419, .056, 0), (s * .405, .050, .058), (s * .366, .034, .075)], 3), .0085, 6)
        for z in (-.075, .075):
            ball('Orichalcum', (s * .366, .036, z), .015, 8, 4)

    g = .019
    # ---- Greater Salve: amber, tall in the middle
    group('Greater_Salve')
    with at(T(0, g, -.045)):
        r = [(.055, .012), (.098, .036), (.127, .080), (.136, .130), (.124, .182), (.092, .226), (.052, .258), (.036, .284), (.034, .330), (.044, .342), (.044, .352), (.032, .354)]
        lathe('Glass', r, 20, angle=60)
        inner = [(.050, .017), (.092, .041), (.119, .083), (.127, .130), (.117, .176), (.104, .196)]
        liquid('amber', [ring(a, y, 20) for a, y in inner])
        lathe('Orichalcum', [(.070, 0), (.076, .008), (.070, .022), (.058, .026)], 16)
        lathe('Orichalcum', [(.037, .286), (.046, .292), (.046, .306), (.037, .312)], 14)
        for i in range(4):   # cage straps
            with at(R('Y', 90 * i + 45)):
                tube('Orichalcum', [(0, y, a + .002) for a, y in [(.064, .016), (.098, .036), (.127, .080), (.136, .130), (.124, .182), (.092, .226), (.052, .258), (.039, .288)]],
                     [.007, .006, .005, .005, .005, .005, .006, .007], 5)
        cork(.346, .034, .070)
        ball('Wax', (0, .417, 0), .031, 10, 4)
        lathe('Orichalcum', [(.036, .404), (.039, .409), (.034, .414)], 10)
        # sun medallion on a ribbon
        with at(T(0, .150, .134) @ R('X', 4)):
            plate('Orichalcum', ngon(.034, 14), 0, .009, .003)
            plate('Orichalcum', starpoly(.029, 8, .55), .008, .013, .002)
            with at(T(0, 0, .012)):
                stud('amber', .012, .008, 6)
        tube('Silk', curve([(-.034, .294, .024), (-.040, .240, .088), (-.020, .182, .128)], 3), .0035, 4)
        tube('Silk', curve([(.034, .294, .024), (.040, .240, .088), (.020, .182, .128)], 3), .0035, 4)
        for x, y, z, b in [(.05, .215, .03, .009), (-.03, .222, .045, .007), (.012, .232, .05, .005)]:
            ball('Glint', (x, y, z), b * .7, 6, 4)
        shine([((-.106, .172, .070), (-.8, .35, .5)), ((-.114, .145, .076), (-.8, .1, .55)), ((-.114, .115, .076), (-.8, -.1, .55)), ((-.105, .088, .072), (-.8, -.3, .5))], .007)

    # ---- Moss Tonic: twisted emerald
    group('Moss_Tonic')
    with at(T(-.245, g, .030)):
        def twist(prof, k, depth=.13):
            rows = []
            for a, y in prof:
                lobes = depth * min(1, max(0, (.245 - y) / .06))
                row = []
                for j in range(20):
                    t = tau * j / 20
                    q = a * k * (1 + lobes * cos(5 * (t - y * 11)))
                    row.append((q * sin(t), y, q * cos(t)))
                rows.append(row)
            return rows
        prof = [(.060, .004), (.078, .020), (.086, .050), (.087, .085), (.081, .120), (.071, .155), (.058, .190), (.042, .222), (.029, .250), (.027, .285), (.036, .294), (.036, .303), (.026, .305)]
        loft('Glass', twist(prof, 1), angle=60)
        liquid('emerald', twist([(.056, .010), (.073, .024), (.080, .050), (.081, .085), (.075, .120), (.065, .155), (.058, .172)], .93))
        lathe('Orichalcum', [(.066, 0), (.071, .005), (.066, .013), (.050, .015)], 14)
        lathe('Orichalcum', [(.030, .254), (.037, .259), (.037, .270), (.030, .275)], 12)
        cork(.296, .028, .056)
        for a, l, d in [(20, .092, .012), (158, .086, -.004), (265, .066, .024)]:
            with at(T(0, .352, 0) @ R('Y', a) @ R('Z', 16)):
                leaf('Leaf', l, .046, d)
        ball('Orichalcum', (0, .354, 0), .010, 8, 4)
        vine = [(.032 * sin(t) * (1 + .5 * k), .286 - .16 * k ** 1.5, .032 * cos(t) * (1 + .5 * k)) for k, t in [(i / 14, i * .85) for i in range(8)]]
        tube('Leaf', vine, .0038, 5)
        with at(T(*vine[-1]) @ R('Y', -60) @ R('Z', -30)):
            leaf('Leaf', .046, .026, -.01)
        shine([((-.066, .120, .050), (-.8, .2, .6)), ((-.071, .092, .053), (-.8, 0, .6)), ((-.070, .062, .053), (-.8, 0, .6))], .005)

    # ---- Mana Phial: diamond cut, held in a claw stand
    group('Mana_Phial')
    with at(T(.245, g, .030)):
        n = 8
        h = pi / n
        shell = [ring(.012, .034, n), ring(.066, .108, n, h), ring(.094, .172, n), ring(.076, .226, n, h), ring(.034, .270, n), ring(.027, .284, n), ring(.027, .312, n), ring(.037, .320, n), ring(.037, .329, n), ring(.026, .331, n)]
        loft('Glass', shell, angle=1)
        gem('violet', [ring(.008, .045, n), ring(.058, .110, n, h), ring(.084, .171, n), ring(.073, .205, n, h)], lo=.2, hi=.9)
        lathe('Orichalcum', [(.066, 0), (.070, .006), (.064, .014), (.040, .020), (.020, .024)], 12)
        with at(T(0, .118, 0) @ R('X', 90)):
            hoop('Orichalcum', .073, [(.006, -.005), (.006, .005), (-.004, .005), (-.004, -.005)], 16)
        for i in range(4):
            with at(R('Y', 90 * i + 45)):
                claw('Orichalcum', curve([(0, .010, .056), (0, .050, .090), (0, .105, .083), (0, .160, .096), (0, .186, .088)], 2), .008, .003, 5)
        lathe('Orichalcum', [(.029, .288), (.036, .293), (.036, .303), (.029, .308)], 12)
        lathe('Orichalcum', [(.024, .328), (.030, .336), (.022, .346)], 10)
        with at(T(0, .372, 0)):
            crystal('violet', .024, .062, 6)
        shine([((-.0555, .200, .060), (-.7, .4, .7)), ((-.062, .182, .068), (-.7, .3, .7))], .006)
    export('relic_potion_trio_v4')


def focus_stand():
    group('Rack')
    with at(T()):
        block('DarkStone', .86, .042, .30, .010)
        with at(T(0, .040, 0)):
            block('DarkStone', .76, .034, .235, .010)
        with at(T(0, .0735, .1175) @ T(0, -.018, 0)):
            for i in range(-3, 4):   # rune row on the step
                with at(T(i * .096, 0, 0)):
                    if i % 2:
                        plate('Runelight', starpoly(.0095, 4, .34), -.001, .003)
                    else:
                        plate('Orichalcum', rect(-.024, -.0025, .024, .0025), -.001, .003)
    base = .072
    # gothic back panel between the posts
    arch = [(-.225, base), (.225, base), (.225, .30), (.205, .385), (.150, .455), (.070, .505), (0, .555),
            (-.070, .505), (-.150, .455), (-.205, .385), (-.225, .30)]
    plate('DarkStone', arch, -.082, -.048, .008)
    border('TrimStone', arch, .026, -.060, -.034, .006)
    with at(T(0, .475, -.047)):
        plate('Orichalcum', moonpoly(.036), 0, .010, .003)
        with at(T(0, .010, 0)):
            stud('void', .015, .013, 6)
    for s in (-1, 1):
        trace([(s * .050, .462), (s * .110, .420), (s * .165, .350), (s * .165, .245), (s * .120, .205)], .005, -.049, -.045, .010)
        trace([(s * .030, .425), (s * .030, .180), (s * .070, .140)], .004, -.049, -.045, .008)
    for s in (-1, 1):
        with at(T(s * .265, base - .002, -.045)):
            block('DarkStone', .088, .060, .110, .010)
            sq = lambda k, y: [(a * k, y, b * k) for a, b in ((-.6, 1), (.6, 1), (1, .6), (1, -.6), (.6, -1), (-.6, -1), (-1, -.6), (-1, .6))]
            loft('DarkStone', [sq(.036, .055), sq(.029, .12), sq(.025, .50), sq(.034, .555), sq(.034, .580)], angle=25)
            for y in (.062, .30, .548):
                loft('Orichalcum', [sq(.036, y), sq(.040, y + .006), sq(.036, y + .014)], angle=25)
            loft('DarkStone', [sq(.036, .580), sq(.030, .600), sq(.0005, .755)], angle=25)
            with at(T(0, .756, 0)):
                crystal('void', .011, .046, 4)
            for i in range(4):   # crockets up the pinnacle
                with at(R('Y', 90 * i + 45)):
                    claw('Orichalcum', [(0, .600, .030), (0, .622, .040), (0, .646, .034)], .007, .001, 4)
        # hooks: upper for the scepter, lower for the dagger
        for y, z, k in ((.600, .034, 1.0), (.300, .026, .78)):
            with at(T(s * .265, y, z)):
                claw('Orichalcum', curve([(0, .010 * k, -.055 * k - .012), (0, -.030 * k, -.018), (0, -.036 * k, .012), (0, -.012 * k, .036 * k), (0, .022 * k, .040 * k)], 3), .0125 * k, .003, 6)

    # ---- Voidglass scepter, lying across the upper hooks, head to the right
    group('Voidglass_Scepter', (0, .600, .034))
    with at(T(0, .592, .038) @ R('Z', -90)):     # local +Y runs to the right
        with at(T(0, 0, 0)):
            lathe('Onyx', [(.012, -.380), (.0145, -.20), (.0145, .10), (.017, .225)], 10)
            helix = [(.0155 * sin(t), -.135 + .0123 * t, .0155 * cos(t)) for t in [i * tau / 8 for i in range(25)]]
            tube('Orichalcum', helix, .0032, 4)
            for y, r in ((-.375, .017), (-.150, .019), (.115, .020), (.215, .024)):
                lathe('Orichalcum', [(r * .8, y - .010), (r, y - .005), (r, y + .005), (r * .8, y + .010)], 10)
            lathe('Orichalcum', [(.012, -.392), (.020, -.398), (.012, -.406)], 8)
            with at(T(0, -.421, 0)):
                crystal('violet', .015, .046, 6)
            lathe('Orichalcum', [(.018, .222), (.032, .240), (.036, .252), (.022, .262)], 10)
            for i in range(4):   # wing prongs round the crystal
                with at(R('Y', 90 * i)):
                    k = 1.0 if i % 2 == 0 else .78
                    path = curve([(.020, .244, 0), (.062 * k, .262, 0), (.080 * k, .305, 0), (.066 * k, .356, 0)], 2)
                    rows = []
                    for j, p in enumerate(path):
                        w = .017 * (1 - (j / (len(path) - 1)) ** 1.6) + .0006
                        rows.append([(p.x - w * .7, p.y, 0), (p.x, p.y - .2 * w, w * .5), (p.x + w * .7, p.y, 0), (p.x, p.y - .2 * w, -w * .5)])
                    loft('Orichalcum', rows, angle=30)
            gem('void', [ring(.010, .250, 6), ring(.043, .300, 6), ring(.038, .352, 6, .26), ring(.0005, .452, 6)], lo=.15, hi=.95)
            for a in (50, 170, 290):
                with at(R('Y', a) @ T(.044, .300, 0) @ R('Z', -16)):
                    crystal('violet', .011, .072, 5)

    # ---- Ritual athame, point to the left
    group('Ritual_Athame', (0, .300, .026))
    with at(T(.045, .292, .030) @ R('Z', 90)):   # local +Y runs to the left
        blade = [(.026, .030), (.021, .070), (.024, .150), (.021, .215), (.0004, .300)]
        gem('steel', [[(-w, y, 0), (0, y, .0075 * min(1, w / .02)), (w, y, 0), (0, y, -.0075 * min(1, w / .02))] for w, y in blade], lo=.15, hi=.8)
        plate('Runelight', [(-.0024, .048), (.0024, .048), (.0016, .205), (0, .222), (-.0016, .205)], -.0092, .0092)
        with at(T(0, .052, 0)):
            plate('Orichalcum', moonpoly(.062), -.010, .010, .004, True)
        with at(T(0, .006, .010)):
            stud('void', .013, .010, 6)
        with at(T(0, .006, -.010) @ R('Y', 180)):
            stud('void', .013, .010, 6)
        lathe('Leather', [(.013, -.150), (.0165, -.10), (.0165, -.055), (.013, -.010)], 10)
        for y in (-.130, -.105, -.080, -.055, -.030):
            with at(T(0, y, 0) @ R('X', 90)):
                hoop('Orichalcum', .0158, [(.0022, 0), (0, .0022), (-.0022, 0), (0, -.0022)], 10)
        lathe('Orichalcum', [(.013, -.160), (.021, -.154), (.021, -.146), (.013, -.140)], 10)
        with at(T(0, -.176, 0)):
            crystal('violet', .017, .044, 6)
    export('relic_voidglass_focus_stand_v4')


def scroll(name, m, emblem, seal_at, seal_turn, tongue=False):
    """Rolled parchment along X, radius .1, seal at angle seal_turn (0 = front, 90 = top)"""
    r = .098
    L = .235
    group(name, m.to_translation())
    with at(m):
        with at(R('Y', 90)):
            loft('Parchment', [[(x, y, z) for x, y in ngon(r - .004, 26)] for z in (-L + .004, L - .004)], angle=40)
            for s in (-1, 1):   # wound edge
                for k, q in enumerate((r, r * .74, r * .50)):
                    with at(T(0, 0, s * (L - .002))):
                        hoop('Parchment', q - .005, [(.005, -.006), (.005, .006 + .002 * k), (-.005, .006 + .002 * k), (-.005, -.006)], 22 if k == 0 else 16)
                with at(T(0, 0, s * (L - .022))):
                    hoop('Runelight', r, [(.0022, -.003), (.0022, .003), (-.003, .003), (-.003, -.003)], 26)
                with at(T(0, 0, s * (L - .034))):
                    hoop('Orichalcum', r, [(.003, -.0045), (.003, .0045), (-.003, .0045), (-.003, -.0045)], 26)
        # turned mahogany roller
        with at(R('Z', -90)):
            for s in (-1, 1):
                y = lambda v: s * v
                lathe('Mahogany', [(.030, y(L - .01)), (.030, y(L + .022)), (.042, y(L + .030)), (.046, y(L + .043)), (.040, y(L + .056)), (.022, y(L + .064)),
                                   (.020, y(L + .076)), (.033, y(L + .088)), (.035, y(L + .100)), (.024, y(L + .114)), (.006, y(L + .120))], 12, angle=45)
                lathe('Orichalcum', [(.034, y(L + .010)), (.037, y(L + .014)), (.037, y(L + .020)), (.033, y(L + .024))], 12)
                lathe('Orichalcum', [(.012, y(L + .117)), (.013, y(L + .124)), (.004, y(L + .130))], 8)
        # ribbon, knot tails and wax seal
        w = .021
        with at(T(seal_at, 0, 0) @ R('Y', 90)):
            hoop('Silk', r, [(.0045, -w), (.0065, 0), (.0045, w), (-.004, w), (-.004, -w)], 26, angle=50)
        with at(T(seal_at, 0, 0) @ R('X', -seal_turn) @ T(0, 0, r + .004)):
            for s in (-1, 1):
                pts = curve([(0, 0, .003), (s * .030, -.034, .001), (s * .036, -.074, -.020), (s * .052, -.104, -.044)], 2)
                loft('Silk', [[(p.x - .012, p.y - s * .004, p.z), (p.x + .012, p.y + s * .004, p.z), (p.x + .012, p.y + s * .004, p.z + .003), (p.x - .012, p.y - s * .004, p.z + .003)] for p in pts], angle=60)
            blob = [((.047 + .0035 * sin(3 * t + 1) + .002 * sin(7 * t)) * cos(t), (.047 + .0035 * sin(3 * t + 1) + .002 * sin(7 * t)) * sin(t)) for t in [tau * i / 20 for i in range(20)]]
            plate('Wax', blob, -.004, .013, .005, angle=60)
            with at(T(0, 0, .0125)):
                hoop('Wax', .037, [(.003, -.001), (0, .004), (-.003, -.001)], 20, angle=80)
                plate('Orichalcum', moonpoly(.031, turn=pi / 7), -.001, .0045, .0015)
                with at(T(-.004, .009, 0)):
                    plate('Runelight', emblem, -.001, .005)
        if tongue:   # loose end unrolling towards the viewer
            path = curve([(-r + .001, .000), (-r + .002, .060), (-r + .003, .130), (-r + .012, .190), (-r + .040, .222), (-r + .066, .206), (-r + .062, .182)], 3)
            half = L - .016
            strip = lambda a, b, lift, th, mat: loft(mat, [[(a, p.x + n.x * lift, p.y + n.y * lift), (b, p.x + n.x * lift, p.y + n.y * lift),
                                                            (b, p.x + n.x * (lift + th), p.y + n.y * (lift + th)), (a, p.x + n.x * (lift + th), p.y + n.y * (lift + th))]
                                                           for p, n in zip(path, norms)], angle=60)
            norms = []
            for i in range(len(path)):
                d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
                norms.append(Vector((d.y, -d.x)))
            strip(-half, half, 0, .003, 'Parchment')
            for s in (-1, 1):
                a, b = sorted((s * (half - .012), s * (half - .019)))
                strip(a, b, .0028, .0016, 'Runelight')
            for i, x in enumerate((-.12, -.06, 0, .06, .12)):
                with at(T(x, -r + .0045, .134) @ R('X', -90)):
                    shape = [starpoly(.014, 4, .3), ngon(.010, 3, pi / 2), moonpoly(.013, n=6), ngon(.010, 4), starpoly(.014, 4, .3)][i]
                    plate('Ink' if i % 2 else 'Orichalcum', shape, 0, .0025)


def scrolls():
    hourglass = [(-.013, .017), (.013, .017), (.003, 0), (.013, -.017), (-.013, -.017), (-.003, 0)]
    star = starpoly(.021, 4, .28)
    bolt = [(.007, .021), (-.012, -.002), (-.002, -.002), (-.007, -.021), (.012, .003), (.002, .003)]
    r = .1045
    scroll('Scroll_Time_Stop', T(-.004, r, .075) @ R('Y', 2), hourglass, -.105, 38, tongue=True)
    scroll('Scroll_Astral_Recall', T(.004, r, -.140) @ R('Y', -3), star, -.150, 78)
    scroll('Scroll_Chain_Surge', T(.0, .284, -.030) @ R('Y', 13) @ R('Z', 0), bolt, .060, 32)
    export('relic_forbidden_scrolls_v4')


def floppy():
    group('Claw_Cradle')
    e = pi / 8
    with at(S(1, 1, .62)):
        lathe('DarkStone', [(.332, 0), (.342, .010), (.342, .030), (.322, .042)], 8, e)
        lathe('DarkStone', [(.292, .040), (.272, .054), (.262, .078), (.280, .094), (.280, .104), (.262, .112)], 8, e)
        lathe('Orichalcum', [(.300, .038), (.310, .044), (.300, .052), (.280, .054)], 8, e)
    for s in (-1, 1):
        for z in (-1, 1):   # four talons gripping the lower edge
            claw('Orichalcum', curve([(s * .185, .096, z * .110), (s * .200, .128, z * .112), (s * .196, .168, z * .078), (s * .186, .192, z * .046)], 3), .024, .004, 7)
            ball('DarkStone', (s * .185, .104, z * .108), .031, 8, 5)
        claw('Orichalcum', curve([(s * .262, .096, 0), (s * .322, .130, 0), (s * .333, .185, 0), (s * .306, .238, 0)], 3), .024, .004, 7)
        ball('DarkStone', (s * .268, .104, 0), .032, 8, 5)
    for i in range(-2, 3):
        with at(T(i * .058, .068, .1545) @ R('X', -8)):
            if i % 2 == 0:
                plate('Runelight', starpoly(.012, 4, .32), 0, .006)
            else:
                plate('Orichalcum', ngon(.009, 4), 0, .006)

    group('Floppy_Cipher', (0, .43, 0))
    with at(T(0, .118, 0)):
        W, H, D = .300, .640, .034
        c = .052
        body = [(-W, .010), (-W + .010, 0), (W - .010, 0), (W, .010), (W, H - c), (W - c, H), (-W + .010, H), (-W, H - .010)]
        plate('HexObsidian', inset(ccw(body), .006), -D, D, .006, True)
        for f in (0, 180):
            with at(R('Y', f)):
                out = body if f == 0 else [(-x, y) for x, y in body]
                border('Orichalcum', out, .024, 0, D + .011, .006)
        top = H - .024
        # gothic cusps growing inwards from the frame
        for f in (0, 180):
            with at(R('Y', f)):
                for s in (-1, 1):
                    y = .322
                    plate('Orichalcum', [(s * .278, y - .040), (s * .262, y - .012), (s * .244, y), (s * .262, y + .012), (s * .278, y + .040)], D - .002, D + .009, .003)
        # ---- front: sliding shutter in its track
        plate('Onyx', rect(-.205, top - .232, .205, top), D - .003, D + .004, .002)
        for y in (top - .238,):
            plate('Orichalcum', rect(-.215, y - .007, .215, y + .007), D - .002, D + .012, .004)
        sx = -.040
        win = [(sx + .040, top - .195), (sx + .092, top - .195), (sx + .092, top - .036), (sx + .040, top - .036)]
        a, b = sx - .145, sx + .145
        z0, z1 = D + .002, D + .014
        for poly in (rect(a, top - .222, win[0][0], top + .004), rect(win[1][0], top - .222, b, top + .004),
                     rect(win[0][0], top - .222, win[1][0], win[0][1]), rect(win[0][0], win[2][1], win[1][0], top + .004)):
            plate('BrushedGold', poly, z0, z1)
        border('Orichalcum', rect(a - .004, top - .226, b + .004, top + .006), .010, z0, z1 + .005, .003)
        border('Orichalcum', inset(win, -.007), .009, z0, z1 + .004, .002)
        for i in range(5):   # the disc glimpsed through the window
            y = top - .180 + i * .032
            plate('Runelight', rect(win[0][0], y, win[1][0], y + .0045), D + .003, D + .0065)
        for i in range(4):   # finger ridges
            x = a + .024 + i * .014
            plate('Orichalcum', rect(x, top - .165, x + .006, top - .060), z1 - .001, z1 + .005, .002)
        trace([(b + .016, top - .200), (.178, top - .180), (.178, top - .030)], .0045, D + .003, D + .007, .009)
        # ---- front: label tablet
        lab = [(-.200, .056), (-.186, .042), (.186, .042), (.200, .056), (.200, .312), (.186, .326), (-.186, .326), (-.200, .312)]
        plate('Onyx', lab, D - .003, D + .006, .002)
        border('Orichalcum', lab, .013, D - .002, D + .013, .004)
        z = D + .0055
        with at(T(0, .206, z)):
            hoop('Orichalcum', .076, [(.007, 0), (.007, .005), (0, .010), (-.007, .005), (-.007, 0)], 28, angle=25)
            hoop('Runelight', .060, [(.0022, 0), (.0022, .004), (-.0022, .004), (-.0022, 0)], 24)
            plate('Orichalcum', starpoly(.056, 8, .40, .036), 0, .010, .004)
            with at(T(0, 0, .009)):
                stud('cyan', .017, .012, 8)
        for s in (-1, 1):
            for pts in ([(s * .088, .206), (s * .118, .206), (s * .134, .224), (s * .134, .262), (s * .160, .288)],
                        [(s * .080, .236), (s * .100, .258), (s * .100, .290)],
                        [(s * .084, .178), (s * .112, .152), (s * .160, .152)],
                        [(s * .134, .206), (s * .168, .206)]):
                trace(pts, .0045, z, z + .004, .0085)
        digits('1.44', 0, .066, .044, .0075, z, z + .006)
        for s in (-1, 1):
            trace([(s * .078, .088), (s * .150, .088)], .0045, z, z + .004, .0075)
        # ---- write-protect notch, an emerald; and its empty twin
        for s in (-1, 1):
            with at(T(s * .240, .148, D - .001)):
                border('Orichalcum', rect(-.024, -.027, .024, .027), .008, 0, .012, .003)
                if s < 0:
                    gem_box = lambda k, zz: [(-.016 * k, -.019 * k, zz), (.016 * k, -.019 * k, zz), (.016 * k, .019 * k, zz), (-.016 * k, .019 * k, zz)]
                    gem('emerald', [gem_box(1, 0), gem_box(1, .008), gem_box(.58, .018)], lo=.35, hi=.95)
                else:
                    plate('Onyx', rect(-.017, -.020, .017, .020), 0, .003)
        for x, y in ((-.240, .060), (.240, .060), (-.252, H - .055), (.240, H - .085)):
            with at(T(x, y, D - .001)):
                lathe_z('Orichalcum', .0095, .007)
        # ---- back: drive hub
        with at(R('Y', 180)):
            with at(T(0, .290, D - .001)):
                hoop('Orichalcum', .098, [(.010, 0), (.010, .006), (0, .012), (-.010, .006), (-.010, 0)], 28, angle=25)
                plate('BrushedGold', ngon(.080, 24), 0, .007, .003)
                hoop('Runelight', .118, [(.002, 0), (.002, .004), (-.002, .004), (-.002, 0)], 28)
                plate('Onyx', rect(-.013, -.013, .013, .013), .005, .010)
                plate('Onyx', rect(.036, -.020, .052, .020), .005, .010)
            plate('BrushedGold', rect(-.105, top - .200, .185, top + .004), D - .002, D + .012, .003)
            plate('Onyx', rect(-.052, top - .180, 0, top - .036), D + .010, D + .013)
    export('relic_floppy_cipher_v4')


def lathe_z(mat, r, h):
    with at(R('X', 90)):
        lathe(mat, [(r, 0), (r, h * .4), (r * .55, h)], 8)


def crown():
    group('Reliquary_Plinth')
    e = pi / 8
    k = 1 / cos(e)
    lathe('Stone', [(.300 * k, 0), (.310 * k, .010), (.310 * k, .032), (.290 * k, .044)], 8, e)
    lathe('Stone', [(.258 * k, .042), (.238 * k, .058), (.232 * k, .100), (.250 * k, .120)], 8, e)
    lathe('TrimStone', [(.262 * k, .116), (.280 * k, .128), (.280 * k, .148), (.264 * k, .160)], 8, e)
    lathe('Orichalcum', [(.262 * k, .041), (.270 * k, .047), (.262 * k, .054), (.240 * k, .056)], 8, e)
    lathe('Orichalcum', [(.262 * k, .158), (.266 * k, .163), (.258 * k, .168), (.240 * k, .166)], 8, e)
    lathe('Velvet', [(.236, .160), (.250, .174), (.240, .190), (.190, .202), (.100, .200), (.001, .196)], 24, angle=60)
    for i in range(8):
        with at(R('Y', 45 * i) @ T(0, .079, .236) @ R('X', -6)):
            if i % 2 == 0:
                plate('Orichalcum', moonpoly(.024), -.004, .008, .003)
                with at(T(0, .007, .002)):
                    stud('violet', .0085, .009, 6)
            else:
                plate('Runelight', starpoly(.017, 4, .3), -.003, .005)

    group('Crown')
    spikes, per = 8, 8
    n = spikes * per
    y0 = .200
    band = .082
    rad = lambda y: .196 + .20 * max(0, y - .02) ** 1.35
    peaks = [.345, .235, .300, .235, .315, .235, .300, .235]   # front, then round
    jag = {0: .148, 1: .118, 7: .160, 2: .105, 6: .098}         # what is left of the front spire
    prof = {0: 1, 1: .56, 2: .27, 3: .08, 4: 0}                 # gothic, concave flanks

    def height(j):
        i = (j + per // 2) // per % spikes
        d = j - round(j / per) * per
        if i == 0 and abs(d) <= 2:
            return jag[d % 8]
        return band + (peaks[i] - band) * prof[abs(d)]
    rows = []
    for j in range(n):
        a = tau * j / n
        h = height(j)
        t = .0085
        col = []
        for y, side in ((0, 1), (band * .5, 1), (h, 1), (h, -1), (0, -1)):
            r = rad(y) + (t if side > 0 else -t) * (1 if y < h or h < band + .02 else .55)
            col.append((r * sin(a), y0 + y, r * cos(a)))
        rows.append(col)
    loft('Orichalcum', rows, closed=True, angle=50)

    def around(y, d, r, sides=5, m='Orichalcum'):
        tube(m, [((rad(y) + d) * sin(tau * j / 48), y0 + y, (rad(y) + d) * cos(tau * j / 48)) for j in range(48)], r, sides, closed=True)
    around(.006, .008, .0085)
    around(band - .004, .008, .0058, 4)
    for i in range(spikes):
        with at(R('Y', 45 * i)):
            lean = 9
            # jewel in a gold collet at the foot of every spire
            big = i == 0
            q = .030 if big else .019
            with at(T(0, y0 + .043, rad(.043) + .006) @ R('X', -4)):
                plate('Orichalcum', [(x * .86, y * 1.12) for x, y in ngon(q * 1.32, 8, pi / 8)], -.003, .007, .003)
                with at(T(0, 0, .005)):
                    stud('violet', q, .016 if big else .012, 6, 1.15)
            if not big:   # raised rib and a point of amethyst
                top = peaks[i]
                ys = (band + .006, (band + top) / 2, top - .012)
                tube('Orichalcum', [(0, y0 + y, rad(y) + .008 - .003 * m) for m, y in enumerate(ys)], [.0065, .005, .003], 5)
                with at(T(0, y0 + top + .012, rad(top)) @ R('X', lean)):
                    crystal('violet', .0125, .046, 6)
            with at(R('Y', 22.5)):   # beads and runes between
                ball('Orichalcum', (0, y0 + band + .004, rad(band) + .001), .0115, 8, 5)
                with at(T(0, y0 + .043, rad(.043) + .007) @ R('X', -4)):
                    plate('Runelight', starpoly(.013, 4, .3), 0, .004)
    # the wound: violet light along the break
    pts = []
    for j in (-2, -1, 0, 1, 2):
        h = jag[j % 8]
        a = tau * j / n
        pts.append((rad(h) * sin(a), y0 + h + .001, rad(h) * cos(a)))
    u = (list(GEMS).index('violet') + .5) / 8
    rows = [[(p[0], p[1] + dy, p[2] + dz) for dy, dz in ((.004, 0), (0, .0052), (-.004, 0), (0, -.0052))] for p in pts]
    faces = [[i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j] for i in range(4) for j in range(4)] + [[3, 2, 1, 0], [16, 17, 18, 19]]
    part('Gemfire', [p for r in rows for p in r], faces, [[(u, .80)] * 4 for _ in faces])

    r0 = rad(.24)
    group('Floating_Shard', (0, .52, r0))
    with at(T(.004, 0, r0 - .003) @ T(0, .52, 0) @ R('Z', -9) @ R('X', 8) @ T(0, -.52, 0)):
        low = [(-.040, .432), (-.024, .409), (-.006, .428), (.010, .397), (.027, .417), (.036, .440)]
        shard = low + [(.021, .492), (.010, .550), (0, .632), (-.010, .550), (-.023, .492)]
        plate('Orichalcum', shard, -.0085, .0085, .003, True)
        tube('Orichalcum', [(0, .448, .008), (0, .530, .008), (0, .600, .005)], [.0065, .005, .003], 5)
        with at(T(0, .462, .009)):
            plate('Orichalcum', [(x * .86, y * 1.12) for x, y in ngon(.0195, 8, pi / 8)], -.002, .006, .002)
            with at(T(0, 0, .004)):
                stud('violet', .0145, .011, 6, 1.15)
        with at(T(0, .652, 0)):
            crystal('violet', .0135, .052, 6)
        low3 = [(x, y - .001) for x, y in low]
        rows = [[(x, y + dy, dz) for dy, dz in ((.004, 0), (0, .0095), (-.004, 0), (0, -.0095))] for x, y in low3]
        faces = [[i * 4 + j, i * 4 + (j + 1) % 4, (i + 1) * 4 + (j + 1) % 4, (i + 1) * 4 + j] for i in range(5) for j in range(4)] + [[3, 2, 1, 0], [20, 21, 22, 23]]
        part('Gemfire', [p for r in rows for p in r], faces, [[(u, .80)] * 4 for _ in faces])
    for x, y, z, s, a in [(-.022, .385, .006, .9, 20), (.020, .372, .010, .7, -30), (.046, .400, .0, .6, 40), (-.050, .408, .004, .55, -10)]:
        with at(T(x, y, r0 + z) @ R('Z', a) @ S(s)):
            crystal('violet', .0085, .032, 4)
    export('relic_fractured_crown_v4')


RELICS = [('astrolabe', astrolabe, 'relic_sector_zero_astrolabe_v4', 'Sector-Zero Astrolabe'),
          ('grimoire', grimoire, 'relic_astral_grimoire_v4', 'Astral Ward Grimoire'),
          ('potions', potions, 'relic_potion_trio_v4', 'Potion Trio'),
          ('stand', focus_stand, 'relic_voidglass_focus_stand_v4', 'Voidglass Focus Stand'),
          ('scrolls', scrolls, 'relic_forbidden_scrolls_v4', 'Forbidden Scrolls'),
          ('floppy', floppy, 'relic_floppy_cipher_v4', '1.44 Floppy Cipher'),
          ('crown', crown, 'relic_fractured_crown_v4', 'Fractured Oracle Crown')]


# ---------------------------------------------------------------- proof renders (from the GLBs)

def bc(p):
    return Vector((p[0], -p[2], p[1]))


def studio(w, h, samples=16):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 12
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
    except TypeError:
        pass
    print('PROOF device', sc.cycles.device)
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = .35
    world = bpy.data.worlds.new('Evening')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground')
    # soft gradient room so the metal has something to reflect
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    cr = nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs[1].default_value = -1
    nt.links.new(sep.outputs[2], mr.inputs[0])
    nt.links.new(mr.outputs[0], cr.inputs[0])
    el = cr.color_ramp.elements
    el[0].color = (.05, .03, .12, 1)
    el[1].color = (.62, .60, 1, 1)
    for pos, col in ((.48, (.12, .08, .30, 1)), (.56, (.50, .36, .62, 1)), (.72, (.26, .24, .62, 1))):
        el.new(pos).color = col
    nt.links.new(cr.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = .8
    # a little bloom around the runes
    g = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = g.nodes.new('CompositorNodeRLayers')
    gl = g.nodes.new('CompositorNodeGlare')
    go = g.nodes.new('NodeGroupOutput')
    for k, v in (('Type', 'Bloom'), ('Threshold', 1.4), ('Strength', .22), ('Size', .35)):
        if gl.inputs.get(k):
            gl.inputs[k].default_value = v
    g.links.new(rl.outputs[0], gl.inputs[0])
    g.links.new(gl.outputs[0], go.inputs[0])
    sc.compositing_node_group = g
    return sc


def lamp(pos, target, watts, col, size):
    d = bpy.data.lights.new('Proof only', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, col, 'DISK', size
    o = bpy.data.objects.new('Proof only', d)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.collection.objects.link(o)


def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam')
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    d.lens = lens
    sc.camera = o


def slab(w, h, d, pos, col, rough=.6):
    bpy.ops.mesh.primitive_cube_add(size=1, location=bc((pos[0], pos[1] + h / 2, pos[2])))
    o = bpy.context.object
    o.scale = (w, d, h)
    bpy.ops.object.transform_apply(location=False)
    b = o.modifiers.new('b', 'BEVEL')
    b.width = .012
    b.segments = 2
    m = bpy.data.materials.new('Set')
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*col, 1)
    p.inputs['Roughness'].default_value = rough
    o.data.materials.append(m)


def bring(stem, pos, yaw=0):
    bpy.ops.import_scene.gltf(filepath=str(OUT / f'{stem}.glb'))
    m = Matrix.Translation(bc(pos)) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in list(bpy.context.selected_objects):
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


def sheet():
    sc = studio(1600, 900)
    slab(9, .1, 6, (0, -.1, 0), (.050, .036, .115))
    slab(9, 4, .2, (0, 0, -1.35), (.060, .042, .150), .8)
    top = .80
    slab(3.10, top, .62, (0, 0, -.62), (.085, .060, .200))
    slab(3.60, .10, .74, (0, 0, .36), (.085, .060, .200))
    where = {'floppy': (0, top, -.60, 0), 'astrolabe': (-.98, top, -.60, 0), 'crown': (.98, top, -.60, 0),
             'grimoire': (-1.36, .10, .36, 9), 'potions': (-.44, .10, .36, 0), 'scrolls': (.45, .10, .36, 0), 'stand': (1.37, .10, .36, -9)}
    for key, _, stem, title in RELICS:
        x, y, z, yaw = where[key]
        bring(stem, (x, y, z), yaw)
        f = bpy.data.curves.new('Label', 'FONT')
        f.body = title.upper()
        f.size = .040
        f.align_x = 'CENTER'
        f.extrude = .001
        o = bpy.data.objects.new('Label', f)
        o.location = bc((x, y - .055 if y > .5 else .035, -.62 + .312 if y > .5 else .36 + .372))
        o.rotation_euler = (pi / 2, 0, 0)
        m = bpy.data.materials.new('Label')
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Emission Color'].default_value = (1, .66, .24, 1)
        p.inputs['Emission Strength'].default_value = .9
        f.materials.append(m)
        bpy.context.collection.objects.link(o)
    lamp((-2.6, 3.2, 3.6), (0, .6, -.1), 175, (1, .84, .66), 1.5)
    lamp((3.2, 2.2, 2.6), (.3, .6, -.1), 85, (.55, .62, 1), 1.6)
    lamp((-2.6, 2.4, -1.1), (0, .9, -.4), 45, (.72, .40, 1), .8)
    lamp((2.6, 2.4, -1.1), (0, .9, -.4), 45, (.36, .72, 1), .8)
    camera(sc, (0, 1.72, 6.4), (0, .74, -.05), 62)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('PROOF', SHEET)


def closeups(folder, only):
    for key, _, stem, _ in RELICS:
        if only and key not in only:
            continue
        for view, yaw in (('front', 0), ('turn', 145)):
            sc = studio(900, 800, 24)
            slab(6, .1, 6, (0, -.1, 0), (.060, .042, .140))
            bring(stem, (0, 0, 0), yaw)
            lamp((-1.3, 1.7, 1.7), (0, .3, 0), 42, (1, .84, .66), .8)
            lamp((1.7, 1.1, 1.2), (0, .3, 0), 20, (.55, .62, 1), .8)
            lamp((.6, 1.3, -1.5), (0, .4, 0), 26, (.72, .45, 1), .5)
            camera(sc, (.35, .98, 2.05), (0, .33, 0), 62)
            sc.render.filepath = str(Path(folder) / f'{key}_{view}.png')
            bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opt = lambda k: args[args.index(k) + 1] if k in args else ''
    only = [s for s in opt('--only').split(',') if s]
    OUT.mkdir(parents=True, exist_ok=True)
    if '--render-only' not in args:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        paint()
        for key, make, _, _ in RELICS:
            if not only or key in only:
                rng.seed(zlib.crc32(key.encode()))
                make()
        print("RELIC FAULTS", faults)
    if opt('--closeups'):
        closeups(opt('--closeups'), only)
    if not only:
        sheet()
    print('RELICS DONE')
