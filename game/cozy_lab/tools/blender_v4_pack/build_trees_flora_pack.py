"""v4 pack: trees and biome vegetation. Builds seven GLBs, reads them back, renders the lineup.

  blender --background --factory-startup --python build_trees_flora_pack.py [-- options]
    --only a,b     build only assets whose name contains one of these
    --no-build     reuse the GLBs on disk
    --no-proof     skip the lineup sheet
    --qa DIR       also render one close-up per asset into DIR

Coordinates are Godot metres (Y up). Only the final mesh conversion changes axes.
Hue lives in the vertex colours, leaf and bark detail in the embedded textures, so one
picture serves a whole canopy. Vertex colours only darken, so textures are kept light.
"""
import bpy, sys, random, traceback
import numpy as np
from math import sin, cos, pi, tau, sqrt
from pathlib import Path
from mathutils import Vector

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/trees_flora'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_06_trees_flora.png'

UP = np.array([0., 1., 0.])
rng = random.Random(1444)


# ---------------------------------------------------------------- small maths
def V(*p): return np.array(p, dtype=float)
def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-12)
def mix(a, b, t): return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t
def step(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)
def lin(h):
    return np.array([(v / 255) ** 2.2 for v in bytes.fromhex(h)])
def wob(p, seed=0., f=1.):
    """Smooth cheap noise, about -1..1."""
    x, y, z = np.asarray(p, float) * f
    return (sin(1.7 * x + 2.3 * z + seed) + sin(2.1 * y - 1.3 * x + 1.7 * seed)
            + sin(2.6 * z + 1.9 * y + 2.9 * seed)) / 3
def curve(ctrl, n):
    """n+1 points on a Catmull-Rom spline through ctrl."""
    c = [np.asarray(p, float) for p in ctrl]
    c = [2 * c[0] - c[1]] + c + [2 * c[-1] - c[-2]]
    out = []
    for i in range(n + 1):
        t = i / n * (len(c) - 3)
        k = min(int(t), len(c) - 4)
        t -= k
        a, b, d, e = c[k:k + 4]
        out.append(.5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t
                         + (3 * b - a - 3 * d + e) * t ** 3))
    return out
def bend(p0, p1, p2, p3, n):
    out = []
    for i in range(n + 1):
        t = i / n
        s = 1 - t
        out.append(s**3 * p0 + 3 * s * s * t * p1 + 3 * s * t * t * p2 + t**3 * p3)
    return out


# ---------------------------------------------------------------- materials
MATS = {}
PIX = {}
def picture(name):
    if name not in PIX:
        im = bpy.data.images.load(str(TEX / f'p_{name}.png'))
        w, h = im.size
        PIX[name] = np.array(im.pixels[:], 'f').reshape(h, w, 4)[:, :, :3]
        bpy.data.images.remove(im)
    return PIX[name]
def half(a):
    return (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
def image(name, px, data=False):
    h, w = px.shape[:2]
    im = bpy.data.images.new(name, width=w, height=h, alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    full = np.ones((h, w, 4), 'f')
    full[:, :, :3] = np.clip(px, 0, 1)
    im.pixels.foreach_set(full.ravel())
    im.update()
    im.pack()
    return im
def ramp(px, stops):
    """Repaint a texture's light and dark through a list of colours."""
    g = px.mean(2)
    lo, hi = np.percentile(g, (2, 98.5))
    g = np.clip((g - lo) / (hi - lo), 0, 1)
    cols = np.array([[v / 255 for v in bytes.fromhex(s)] for s in stops])
    at = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(g, at, cols[:, k]) for k in range(3)], 2)
def relief(px, strength):
    h = half(px).mean(2)
    v = np.stack([strength * (np.roll(h, 1, 1) - np.roll(h, -1, 1)),
                  strength * (np.roll(h, 1, 0) - np.roll(h, -1, 0)), np.ones_like(h)], 2)
    return .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]
def mossed(px, moss, amount):
    """Grow moss over a texture with a mask that tiles."""
    n = px.shape[0]
    y, x = np.mgrid[0:n, 0:n] * tau / n
    m = (np.sin(x + 1.3 * np.sin(2 * y)) + np.sin(2 * y + 1.1 * np.sin(x) + 1)
         + .6 * np.sin(3 * x - 2 * y + 2) + .4 * np.sin(5 * y + 4 * x))
    m = m / 3 + (moss.mean(2) - .5) * .9 + amount
    m = np.clip(m * 3.2, 0, 1)[:, :, None]
    return px * (1 - m) + moss * m
def material(name, px=None, rough=.8, metal=0., bump=0., glow=0., colour='ffffff', tint=True):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    rgb = [*lin(colour), 1]
    p.inputs['Base Color'].default_value = rgb
    src = None
    if px is not None:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(name + '_pigment', px)
        src = t.outputs[0]
    if tint:
        vc = nt.nodes.new('ShaderNodeVertexColor')
        vc.layer_name = 'Color'
        if src is None:
            nt.links.new(vc.outputs[0], p.inputs['Base Color'])
        else:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs[0].default_value = 1
            nt.links.new(src, mx.inputs[6])
            nt.links.new(vc.outputs[0], mx.inputs[7])
            nt.links.new(mx.outputs[2], p.inputs['Base Color'])
    elif src is not None:
        nt.links.new(src, p.inputs['Base Color'])
    if glow:
        p.inputs['Emission Strength'].default_value = glow
        if src is not None: nt.links.new(src, p.inputs['Emission Color'])
        else: p.inputs['Emission Color'].default_value = rgb
    if bump:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = image(name + '_relief', relief(px, bump), True)
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(t.outputs[0], nm.inputs['Color'])
        nt.links.new(nm.outputs[0], p.inputs['Normal'])
    MATS[name] = m
def gradient(stops, w=8, h=64):
    cols = np.array([[v / 255 for v in bytes.fromhex(s)] for s in stops])
    g = np.linspace(0, 1, h)
    row = np.stack([np.interp(g, np.linspace(0, 1, len(stops)), cols[:, k]) for k in range(3)], 1)
    return np.repeat(row[:, None, :], w, 1)
def facets(stops):
    """Six crystal faces side by side, each with its own value and lit edges."""
    g = gradient(stops, 192, 128).copy()
    for i, k in enumerate((1, .62, .86, .5, .94, .7)):
        g[:, i * 32:i * 32 + 32] *= k
        for e in (0, 1, 30, 31):
            g[:, i * 32 + e] = g[:, i * 32 + e] * .45 + .55 * np.array([.92, .95, 1])
    y, x = np.mgrid[0:128, 0:192]
    vein = np.clip(1 - np.abs(((x * .9 + y * .55) % 47) - 6) / 2.2, 0, 1)[:, :, None]
    return g + vein * .16
def gills(stops):
    g = gradient(stops, 64, 64)
    x = np.arange(64) * tau / 64
    return g * (.52 + .48 * np.abs(np.cos(x * 2)))[None, :, None]
def paint():
    leaf, fen, bark = picture('violet_foliage'), picture('bog_foliage'), picture('bark_wood')
    moss = ramp(leaf, ['0c2b22', '2f7a4c', '9bd77a'])
    material('Twilight_Bark', np.clip(bark * 1.35, 0, 1), .86, bump=2.6)
    material('Fen_Bark', mossed(np.clip(bark * 1.3, 0, 1), moss, .12), .9, bump=2.4)
    material('Moor_Bark', ramp(bark, ['1c1622', '6d5a68', 'b9a7ab']), .88, bump=2.8)
    material('Aether_Bark', ramp(bark, ['4a3f72', 'a79fcb', 'f1edff']), .55, .12, bump=2.2)
    material('Twilight_Leaf', ramp(leaf, ['33238a', '9a80ee', 'f3ebff']), .78, bump=1.6)
    material('Fen_Leaf', ramp(leaf, ['0b4a44', '45b58c', 'd9ffd2']), .74, bump=1.6)
    material('Moor_Needle', ramp(fen, ['2b5a70', '92c3cf', 'f6ffff']), .72, bump=1.4)
    material('Moss', moss, .95, bump=1.6)
    material('Fen_Stone', mossed(ramp(picture('amethyst_stone'), ['2b2447', '7d74a3', 'cfc8e6']), moss, -.22), .84, bump=2.4)
    material('Velvet', None, .62)
    material('Cap_Skin', None, .38)
    material('Amber_Blossom', gradient(['ff7a1c', 'ffb648', 'ffe9a6']), .5, glow=2.1, tint=False)
    material('Aether_Cyan', facets(['1489c9', '3fdcf5', 'd6fbff']), .16, .05, glow=1.05, tint=False)
    material('Aether_Amethyst', facets(['5a24c4', 'a566ff', 'f0dcff']), .16, .05, glow=.95, tint=False)
    material('Star_Glint', gradient(['b9d8ff', 'fbf6ff']), .4, glow=2.2, tint=False)
    material('Starbloom', gradient(['f0a53a', 'ffdf8c', 'fff8dc']), .5, glow=.85, tint=False)
    material('Duskberry', gradient(['6a1fd6', 'b455ff', 'f3c4ff']), .22, glow=1.25, tint=False)
    material('Gill_Cyan', gills(['12b7d6', '4ff0f0', 'd2fff4']), .5, glow=1.7, tint=False)
    material('Gill_Amber', gills(['ff7f1f', 'ffb73f', 'ffedb0']), .5, glow=1.7, tint=False)


# ---------------------------------------------------------------- mesh kit
class Kit:
    """Named groups of (material, points, faces, uv, colour, normal) with explicit normals."""
    def __init__(self): self.groups = {}
    def group(self, name): self.now = self.groups.setdefault(name, [])
    def add(self, mat, pts, faces, uv, col, nrm='smooth'):
        """uv: one list of (u,v) per face. col: rgb or one per point. nrm: smooth, flat or
        one per point; given normals also decide which way each face is wound."""
        pts = np.array(pts, float).reshape(-1, 3)
        pts[:, 1] = np.maximum(pts[:, 1], 0)
        col = np.asarray(col, float)
        if col.ndim == 1: col = np.tile(col, (len(pts), 1))
        given = None if isinstance(nrm, str) else np.asarray(nrm, float)
        fs, us, geo = [], [], []
        for f, u in zip(faces, uv):
            n = np.cross(pts[f[1]] - pts[f[0]], pts[f[2]] - pts[f[0]])
            if len(f) == 4: n = n + np.cross(pts[f[2]] - pts[f[0]], pts[f[3]] - pts[f[0]])
            if np.linalg.norm(n) < 1e-9: continue
            f, u = list(f), list(u)
            if given is not None and n @ given[f].sum(0) < 0:
                f, u, n = f[::-1], u[::-1], -n
            fs.append(f); us.append(u); geo.append(n)
        if given is None:
            given = np.zeros_like(pts)
            if nrm == 'smooth':
                for f, n in zip(fs, geo): given[f] += n
        flat = isinstance(nrm, str) and nrm == 'flat'
        ns = [[unit(g)] * len(f) if flat else [unit(given[i]) for i in f] for f, g in zip(fs, geo)]
        self.now.append((mat, pts, fs, us, np.clip(col, 0, 1), ns))
    def fit(self, height, width):
        """Scale to the stated size: height on Y, the wider of X and Z to width."""
        pts = np.concatenate([p[1] for g in self.groups.values() for p in g])
        lo, hi = pts.min(0), pts.max(0)
        k = width / max(hi[0] - lo[0], hi[2] - lo[2])
        s = V(k, height / hi[1], k)
        mid = V((lo[0] + hi[0]) / 2, 0, (lo[2] + hi[2]) / 2)
        print(f'  fit scale {s.round(3)}')
        for g in self.groups.values():
            for p in g: p[1][:] = (p[1] - mid) * s
    def objects(self):
        made = []
        for name, parts in self.groups.items():
            pts, faces, uv, col, nrm, ids, slots = [], [], [], [], [], [], []
            base = 0
            for mat, p, fs, us, c, ns in parts:
                if mat not in slots: slots.append(mat)
                pts.extend((x, -z, y) for x, y, z in p)
                for f, u, n in zip(fs, us, ns):
                    faces.append([i + base for i in f])
                    uv.extend(u)
                    col.extend((*c[i], 1) for i in f)
                    nrm.extend((x, -z, y) for x, y, z in n)
                    ids.append(slots.index(mat))
                base += len(p)
            me = bpy.data.meshes.new(name)
            me.from_pydata(pts, [], faces)
            for s in slots: me.materials.append(MATS[s])
            me.polygons.foreach_set('material_index', ids)
            me.polygons.foreach_set('use_smooth', [True] * len(faces))
            me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(uv, 'f').ravel())
            at = me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER')
            at.data.foreach_set('color', np.array(col, 'f').ravel())
            me.color_attributes.active_color = at
            me.update()
            me.normals_split_custom_set([tuple(n) for n in nrm])
            o = bpy.data.objects.new(name, me)
            bpy.context.collection.objects.link(o)
            made.append(o)
        return made
K = Kit()

def frames(path):
    """Tangent and two sides at each point, carried along without spinning."""
    out = []
    t = unit(path[1] - path[0])
    u = unit(np.cross(t, V(0, 0, 1) if abs(t[2]) < .9 else V(1, 0, 0)))
    for i in range(len(path)):
        t = unit(path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)])
        u = unit(u - t * (u @ t))
        out.append((t, u, np.cross(t, u)))
    return out
def tube(mat, path, radii, sides=8, twist=0., shape=None, col=(1, 1, 1), tile=1.5, tip=False, cap=None):
    """Swept branch. shape(t, angle) swells it; col is rgb or f(point, t, swell)."""
    n = len(path)
    if callable(radii): radii = [radii(i / (n - 1)) for i in range(n)]
    pts, cs = [], []
    run = 0
    vs = []
    for i, (p, (t, u, w)) in enumerate(zip(path, frames(path))):
        if i: run += np.linalg.norm(p - path[i - 1])
        vs.append(run / tile)
        for j in range(sides):
            a = j * tau / sides + twist * i / (n - 1)
            k = 1 + (shape(i / (n - 1), a) if shape else 0)
            q = p + (u * cos(a) + w * sin(a)) * radii[i] * k
            pts.append(q)
            cs.append(col(q, i / (n - 1), k) if callable(col) else col)
    wrap = max(1, round(tau * max(radii) / tile))
    faces, uv = [], []
    for i in range(n - 1):
        for j in range(sides):
            a, b = i * sides + j, i * sides + (j + 1) % sides
            faces.append([a, b, b + sides, a + sides])
            uv.append([(j / sides * wrap, vs[i]), ((j + 1) / sides * wrap, vs[i]),
                       ((j + 1) / sides * wrap, vs[i + 1]), (j / sides * wrap, vs[i + 1])])
    if tip:
        pts.append(path[-1] + unit(path[-1] - path[-2]) * radii[-1] * 1.6)
        cs.append(cs[-1])
        for j in range(sides):
            faces.append([(n - 1) * sides + j, (n - 1) * sides + (j + 1) % sides, len(pts) - 1])
            uv.append([(j / sides * wrap, vs[-1]), ((j + 1) / sides * wrap, vs[-1]), ((j + .5) / sides * wrap, vs[-1] + .1)])
    K.add(mat, pts, faces, uv, cs)
    if cap is not None:   # sawn or snapped ends, lighter than the bark
        for i, turn in ((0, -1), (n - 1, 1)):
            r = pts[i * sides:(i + 1) * sides]
            K.add('Velvet', [*r, path[i]], [[j, (j + 1) % sides, sides] for j in range(sides)],
                  [[(0, 0)] * 3] * sides, [*[np.asarray(cap) * .55] * sides, cap],
                  [turn * frames(path)[i][0]] * (sides + 1))

def _ico(sub):
    g = (1 + sqrt(5)) / 2
    p = [unit(v) for v in [(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g),
                           (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)]]
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(sub):
        seen, nf = {}, []
        def m(a, b):
            k = (min(a, b), max(a, b))
            if k not in seen:
                seen[k] = len(p)
                p.append(unit(p[a] + p[b]))
            return seen[k]
        for a, b, c in f:
            x, y, z = m(a, b), m(b, c), m(c, a)
            nf += [(a, x, z), (b, y, x), (c, z, y), (x, y, z)]
        f = nf
    return np.array(p), f
ICO = [_ico(i) for i in range(3)]
def boxmap(pts, faces, tile):
    uv = []
    for f in faces:
        n = np.abs(np.cross(pts[f[1]] - pts[f[0]], pts[f[2]] - pts[f[0]]))
        k = int(n.argmax())
        a, b = [(2, 1), (0, 2), (0, 1)][k]
        uv.append([(pts[i][a] / tile, pts[i][b] / tile) for i in f])
    return uv

class Leaves:
    """Folded two-triangle leaves gathered into one part."""
    def __init__(self, mat): self.mat, self.p, self.f, self.uv, self.c, self.n = mat, [], [], [], [], []
    def put(self, at, along, face, length, width, c0, c1, belly=.42, fold=.16, soft=None):
        along = unit(along)
        side = unit(np.cross(along, face))
        up = np.cross(side, along)
        if up @ face < 0: up = -up
        i = len(self.p)
        mid = at + along * length * belly - up * width * fold
        self.p += [at, mid + side * width / 2, at + along * length, mid - side * width / 2]
        self.f += [[i, i + 1, i + 2], [i, i + 2, i + 3]]
        u, v, s = rng.random(), rng.random(), .055
        a, b, c, d = (u, v), (u + s, v + s), (u, v + 2.2 * s), (u - s, v + s)
        self.uv += [[a, b, c], [a, c, d]]
        m = mix(c0, c1, .5)
        self.c += [c0, m, c1, m]
        n = up if soft is None else unit(up * .45 + unit(soft))
        self.n += [n, unit(n + side * .3), n, unit(n - side * .3)]
    def done(self):
        if self.p: K.add(self.mat, self.p, self.f, self.uv, self.c, self.n)

def inside(p, puffs, skip):
    """How deep p sits in the other puffs: 0 clear, 1 buried."""
    d = 0
    for i, (c, r) in enumerate(puffs):
        if i != skip: d = max(d, step(1.28, .9, float(np.linalg.norm((p - c) / r))))
    return d
def canopy(mat, puffs, count, size, tint, droop=.55, lump=.13, tile=1.5):
    """Leafy clouds: a lumpy core shingled with leaves. tint(point, light) gives the colour,
    light running from 0 (buried or underneath) to 1 (crown)."""
    puffs = [(V(*p[:3]), V(*p[3:6])) for p in puffs]
    ip, jf = ICO[1]
    lv = Leaves(mat)
    big = max(r.mean() for _, r in puffs)
    for k, (c, r) in enumerate(puffs):
        pts, cs = [], []
        for d in ip:
            q = c + d * r * (.92 + lump * wob(d, k * 2.1, 2.2))
            pts.append(q)
            cs.append(tint(q, (.1 + .62 * step(-.7, 1, d[1])) * (1 - .6 * inside(q, puffs, k))))
        pts = np.array(pts)
        K.add(mat, pts, jf, boxmap(pts, jf, tile), cs, [unit(d / r + UP * .25) for d in ip])
        n = int(count * (r.mean() / big) ** 1.6)
        for i in range(n):
            y = 1 - 2 * (i + .5) / n
            a = i * 2.39996 + k
            d = V(sqrt(1 - y * y) * cos(a), y, sqrt(1 - y * y) * sin(a))
            q = c + d * r * (.9 + lump * wob(d, k * 2.1, 2.2))
            hid = inside(q, puffs, k)
            if hid > .8: continue
            out = unit(d / r)
            down = -UP - out * (-UP @ out)
            along = unit(unit(down + V(rng.uniform(-.5, .5), 0, rng.uniform(-.5, .5))) * droop + out * (.62 + .3 * rng.random()))
            face = unit(out + UP * .35)
            if abs(along @ face) > .96: face = unit(np.cross(along, V(rng.random(), .3, 1)))
            light = (.22 + .7 * step(-.8, .95, d[1])) * (1 - .5 * hid) * rng.uniform(.85, 1.12)
            s = size * rng.uniform(.75, 1.25) * (.75 + .25 * r.mean() / big)
            lv.put(q, along, face, s, s * .62, tint(q, light * .55), tint(q, min(1, light * 1.18)), soft=unit(out + UP * .2))
    lv.done()
def lathe(mat, at, axis, prof, n, col=(1, 1, 1), nrm='smooth', scallop=0., turn=0., vspan=(0, 1), urep=1, squash=1.):
    """Spun profile of (height, radius) round any axis. col is rgb or one per ring."""
    axis = unit(axis)
    u = unit(np.cross(axis, V(0, 0, 1) if abs(axis[2]) < .9 else V(1, 0, 0)))
    w = np.cross(u, axis)
    pts, cs, faces, uv = [], [], [], []
    for i, (h, r) in enumerate(prof):
        for j in range(n):
            a = j * tau / n + turn
            k = 1 + scallop * (1 if j % 2 else -1)
            pts.append(at + axis * h + (u * cos(a) + w * sin(a) * squash) * r * k)
            cs.append(col[i] if isinstance(col, list) else col)
    m = len(prof)
    vv = [vspan[0] + (vspan[1] - vspan[0]) * i / (m - 1) for i in range(m)]
    for i in range(m - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            q = [a, a + n, b + n, b]
            t = [(j / n * urep, vv[i]), (j / n * urep, vv[i + 1]), ((j + 1) / n * urep, vv[i + 1]), ((j + 1) / n * urep, vv[i])]
            if prof[i][1] < 1e-6: q, t = q[1:] , t[1:]
            elif prof[i + 1][1] < 1e-6: q, t = [q[0], q[1], q[3]], [t[0], t[1], t[3]]
            faces.append(q)
            uv.append(t)
    if isinstance(nrm, str) and nrm == 'smooth':   # weld the normals where a ring closes to a point
        pa = np.array(pts)
        acc = np.zeros_like(pa)
        for f in faces:
            acc[f] += np.cross(pa[f[1]] - pa[f[0]], pa[f[2]] - pa[f[0]])
        for i, (h, r) in enumerate(prof):
            if r < 1e-6: acc[i * n:i * n + n] = acc[i * n:i * n + n].sum(0)
        nrm = acc
    K.add(mat, pts, faces, uv, cs, nrm)
def crystal(mat, at, axis, h, r, turn=0.):
    axis = unit(axis)
    u = unit(np.cross(axis, V(.3, .1, 1)))
    w = np.cross(axis, u)
    lean = (u * rng.uniform(-.3, .3) + w * rng.uniform(-.3, .3)) * r
    pts = []
    for y, k in ((0, .68), (h * .7, 1)):
        for j in range(6):
            a = j * tau / 6 + turn
            pts.append(at + axis * (y + (rng.uniform(-.06, .06) * h if y else 0)) + (u * cos(a) + w * sin(a)) * r * k)
    pts.append(at + axis * h + lean)
    f, uv = [], []
    for j in range(6):
        b = (j + 1) % 6
        f += [[j, b, b + 6, j + 6], [j + 6, b + 6, 12]]
        a, c = j / 6, (j + 1) / 6
        uv += [[(a, .02), (c, .02), (c, .66), (a, .66)], [(a, .66), (c, .66), ((a + c) / 2, .98)]]
    K.add(mat, pts, f, uv, (1, 1, 1), 'flat')
def star(at, face, r, mat='Star_Glint', points=4):
    face = unit(face)
    u = unit(np.cross(face, V(.2, 1, .1)))
    w = np.cross(face, u)
    ring = []
    for i in range(points * 2):
        a = i * pi / points
        ring.append(at + (u * cos(a) + w * sin(a)) * r * (.27 if i % 2 else 1))
    m = len(ring)
    K.add(mat, [*ring, at + face * r * .25], [[i, (i + 1) % m, m] for i in range(m)],
          [[(.5, .1 if i % 2 else .9), (.5, .9 if i % 2 else .1), (.5, 1)] for i in range(m)], (1, 1, 1), [face] * (m + 1))
def blob(mat, at, r, sub=0, col=(1, 1, 1), lump=0., tile=1., squash=(1, 1, 1), seed=0.):
    ip, jf = ICO[sub]
    pts = np.array([at + d * r * np.array(squash) * (1 + lump * wob(d, seed, 2.4)) for d in ip])
    uv = [[(.5, .5 + .5 * ip[i][1]) for i in f] for f in jf] if tile is None else boxmap(pts, jf, tile)
    K.add(mat, pts, jf, uv, col)
def blade(mat, path, width, face, c0, c1, fold=.25):
    """Grass blade: a creased ribbon along path. width is f(t)."""
    n = len(path)
    pts, cs, ns, f, uv = [], [], [], [], []
    for i, p in enumerate(path):
        t = i / (n - 1)
        along = unit(path[min(i + 1, n - 1)] - path[max(i - 1, 0)])
        side = unit(np.cross(along, face))
        up = np.cross(side, along)
        w = width(t) / 2
        pts += [p - side * w + up * w * fold, p, p + side * w + up * w * fold]
        c = mix(c0, c1, t)
        cs += [c, c * .72, c]
        ns += [unit(up + side * .5), up, unit(up - side * .5)]
        if i:
            for k in (0, 1):
                a = (i - 1) * 3 + k
                f.append([a, a + 1, a + 4, a + 3])
                uv.append([(k * .08, t), (k * .08 + .08, t), (k * .08 + .08, t + .1), (k * .08, t + .1)])
    K.add(mat, pts, f, uv, cs, ns)
def roots(mat, n, start, reach, r, col, seed=0., flat=.0, y0=.75):
    for i in range(n):
        a = i * tau / n + seed + rng.uniform(-.22, .22)
        d = V(cos(a), 0, sin(a))
        s = V(-sin(a), 0, cos(a)) * rng.uniform(-.35, .35)
        L = reach * rng.uniform(.78, 1.12)
        p = curve([d * start * .35 + UP * y0 * 1.25, d * start * .95 + UP * y0 * .52, d * L * .66 + s * .7 + UP * r * .62, d * L + s * 1.7 + UP * .015], 6)
        tube(mat, p, lambda t: r * (1.15 - t) ** .8 + .015, 6, col=col, tip=True, tile=1.3)
def bark(deep, lit, foot=1.2):
    """Bark tint: dark at the soil and in the flutes, lighter on the ridges."""
    return lambda q, t, k: mix(deep, lit, min(1, .3 + .5 * step(0, foot, q[1]) + 1.1 * (k - 1)))


# ---------------------------------------------------------------- the seven
def twilight_oak():
    K.group('Oak_Trunk')
    col = bark(lin('5a4a78'), lin('f3dcea'))
    trunk = curve([V(0, 0, 0), V(.16, .75, .05), V(-.12, 1.6, .06), V(.08, 2.5, -.02), V(.05, 3.0, 0)], 11)
    lobes = lambda t, a: (.36 * (1 - t) ** 2 + .11) * cos(5 * a) + .06 * sin(3 * a + 5 * t)
    tube('Twilight_Bark', trunk, lambda t: .37 + .4 * (1 - t) ** 3.2, 15, 1.5, lobes, col)
    roots('Twilight_Bark', 7, .55, 1.5, .25, col, .3, y0=.8)
    for ctrl, r, n in [
        ([(.05, 2.3, 0), (-.62, 3.0, .12), (-.95, 3.7, .02), (-1.6, 4.5, .15)], .29, 7),
        ([(.05, 2.4, 0), (.6, 3.0, .15), (1.15, 3.45, .0), (1.6, 4.6, -.1)], .28, 7),
        ([(.05, 2.6, 0), (-.05, 3.5, -.3), (.18, 4.2, -.6), (0, 5.1, -.7)], .29, 7)]:
        tube('Twilight_Bark', curve([V(*p) for p in ctrl], n), lambda t, r=r: r * (1 - .66 * t), 8, 1.1,
             lambda t, a: .11 * cos(3 * a), col)
    for a, b, c, r in [((.55, 2.95, .1), (.75, 3.5, .8), (.35, 4.4, 1.3), .15), ((-.75, 3.2, .1), (-1.3, 3.45, -.35), (-1.9, 3.9, -.5), .12),
                       ((1.0, 3.35, .05), (1.55, 3.55, .4), (2.0, 4.0, .6), .12), ((-.7, 3.1, .1), (-.8, 3.4, .8), (-.95, 4.0, 1.4), .12),
                       ((.05, 3.6, -.3), (.6, 3.6, -1.0), (1.0, 4.0, -1.5), .12)]:
        tube('Twilight_Bark', curve([V(*a), V(*b), V(*c)], 4), lambda t, r=r: r * (1 - .6 * t), 5, col=col)
    # Knothole: a swollen lip round a dark hollow.
    lathe('Twilight_Bark', V(.0, 1.62, .42), V(-.12, .12, 1), [(-.1, .27), (.07, .23), (.09, .17), (-.02, .12)], 9, lin('c8a9c4'))
    lathe('Velvet', V(.0, 1.62, .42), V(-.12, .12, 1), [(.015, .15), (.015, 0)], 9, lin('120a20'))
    K.group('Oak_Canopy')
    puffs = [(.05, 5.62, -.1, 1.22, .88, 1.15), (-1.5, 4.85, .15, 1.12, .76, 1.05), (1.5, 4.95, -.15, 1.14, .8, 1.05),
             (0, 4.95, -1.35, 1.15, .78, .95), (.25, 4.72, 1.35, 1.1, .72, .95), (-1.95, 4.05, -.6, .74, .48, .74),
             (2.05, 4.12, .6, .72, .48, .74), (-.95, 4.12, 1.6, .74, .47, .66), (1.0, 4.1, -1.65, .76, .48, .66),
             (-.95, 5.5, -.65, .86, .62, .86), (1.0, 5.6, .5, .84, .6, .84), (-.7, 5.4, .8, .82, .58, .8), (-1.45, 4.3, -1.45, .66, .46, .62)]
    lo, md, hi = lin('5a5ad8'), lin('b07af4'), lin('fff2ff')
    def tint(p, light):
        k = step(3.6, 6.3, p[1] + .5 * wob(p, 3, 1.1))
        return (mix(mix(lo, md, step(0, .55, k)), hi, step(.4, 1, k * .75 + light * .35))) * (.2 + .95 * light)
    canopy('Twilight_Leaf', puffs, 92, .43, tint)
    K.group('Oak_Lanterns')
    for x, y, z, l in [(-2.0, 3.72, -.2, .42), (-1.35, 4.2, .75, .62), (-.95, 3.72, 1.7, .45), (-.35, 4.1, 1.5, .8), (.6, 4.05, 1.6, .5), (1.2, 4.3, .85, .85),
                       (2.05, 3.76, .85, .42), (2.25, 3.8, .3, .66), (1.7, 4.3, -.6, .7), (.95, 3.72, -1.75, .45), (0, 4.25, -1.6, .8), (-1.4, 3.95, -1.55, .42), (-2.2, 3.8, -.75, .6)]:
        a, b = V(x, y + .1, z), V(x + rng.uniform(-.06, .06), y - l, z + rng.uniform(-.06, .06))
        tube('Velvet', [a, b], [.014, .01], 3, col=lin('4c3a5c'))
        s = rng.uniform(.85, 1.15)
        lathe('Velvet', b, -UP, [(-.035 * s, 0), (.03 * s, .062 * s)], 5, lin('6b4a86'))
        lathe('Amber_Blossom', b, -UP, [(.02 * s, .05 * s), (.11 * s, .1 * s), (.2 * s, .075 * s), (.255 * s, 0)], 5)
    return 6.5, 5.2

def marsh_willow():
    K.group('Willow_Trunk')
    col = bark(lin('5f6f6a'), lin('f6f4dc'), 1.6)
    trunk = curve([V(-.55, 0, .05), V(-.42, .8, .1), V(.02, 1.75, .02), V(.12, 2.7, -.08), V(.3, 3.5, 0)], 11)
    tube('Fen_Bark', trunk, lambda t: .3 + .36 * (1 - t) ** 2.6, 13, 1.2, lambda t, a: (.24 * (1 - t) ** 2 + .1) * cos(4 * a + .7) + .05 * sin(7 * a), col)
    n0 = len(K.now)
    roots('Fen_Bark', 6, .45, 1.25, .2, col, .9, y0=.6)
    for p in K.now[n0:]: p[1][:, 0] -= .52
    for ctrl, r in [([(.05, 2.4, 0), (-.5, 3.2, .3), (-1.2, 4.0, .5), (-1.7, 4.4, .55)], .23), ([(.2, 2.9, 0), (.8, 3.6, -.1), (1.3, 4.2, .2), (1.8, 4.4, .3)], .21),
                    ([(.15, 2.8, 0), (.1, 3.6, -.5), (-.2, 4.3, -1.1), (-.3, 4.5, -1.6)], .2), ([(.25, 3.2, 0), (.3, 3.9, .45), (.35, 4.4, 1.2), (.35, 4.5, 1.6)], .18),
                    ([(.28, 3.3, 0), (.2, 4.2, 0), (0, 5, 0)], .2)]:
        tube('Fen_Bark', curve([V(*p) for p in ctrl], 6), lambda t, r=r: r * (1 - .65 * t), 7, .8, lambda t, a: .1 * cos(3 * a), col)
    K.group('Willow_Crown')
    lo, md, hi = lin('1d8f8a'), lin('58c98c'), lin('f0ffd0')
    def tint(p, light):
        k = step(3.4, 6, p[1] + .45 * wob(p, 1, 1.2))
        return mix(mix(lo, md, k), hi, step(.55, 1.05, light)) * (.16 + .92 * light)
    crown = [(.05, 5.15, 0, 1.3, .8, 1.25), (-1.2, 4.75, .35, 1.0, .68, .95), (1.25, 4.8, .15, 1.0, .68, .95), (-.15, 4.75, -1.2, 1.05, .68, .9),
             (.3, 4.72, 1.2, 1.0, .64, .85), (-1.75, 4.3, -.55, .68, .46, .68), (1.8, 4.32, -.6, .68, .46, .68), (-.85, 4.35, 1.5, .62, .42, .58), (1.25, 4.35, 1.35, .62, .42, .6)]
    canopy('Fen_Leaf', crown, 60, .4, tint, droop=.95)
    # Curtains. Each clump spills from the crown's rim; the front parts to show the trunk.
    K.group('Willow_Fronds')
    lv = Leaves('Fen_Leaf')
    tips = []
    clumps = 21
    for ring, (rad, count) in enumerate([(2.2, clumps), (1.45, 11)]):
        for i in range(count):
            a = i * tau / count + .13 + ring * .2 + rng.uniform(-.07, .07)
            front = step(.75, .1, abs((a - pi * .46 + pi) % tau - pi))
            hem = mix(.55 + .75 * (.5 + .5 * sin(3 * a + 1)) + rng.uniform(0, .5), 3.0 - .5 * abs(sin(9 * a)), front) + ring * .75
            for s in range(3 if ring == 0 else 2):
                b = a + (s - 1) * .1 + rng.uniform(-.03, .03)
                R = rad + rng.uniform(-.14, .14) + .1 * s
                d, side = V(cos(b), 0, sin(b)), V(-sin(b), 0, cos(b))
                low = max(.32, hem + (.0, .5, .25)[s] + rng.uniform(-.12, .2))
                top = 4.62 - .1 * ring
                path = curve([d * (R - .62) + UP * top, d * (R + .02) + UP * (top - .22), d * (R + .28) + UP * (top - .85),
                              d * (R + .3) + side * .06 * sin(5 * b) + UP * mix(top - .85, low, .5),
                              d * (R + .17) + side * .13 * sin(3 * b) + UP * low], max(5, int((top - low) / .4)))
                n = len(path) - 1
                turn = rng.uniform(-.75, .75)
                shade = rng.uniform(.72, 1.05) * (.6 if ring else 1)
                for j in range(n):
                    t = j / n
                    along = unit(path[j + 1] - path[j])
                    out = unit(d * cos(turn) + side * sin(turn) + UP * .15)
                    wide = unit(np.cross(along, out))
                    L = np.linalg.norm(path[j + 1] - path[j])
                    w = .3 * (1 - .55 * t)
                    c0, c1 = [mix(mix(lo, md, step(0, .7, q)), hi, .75 * step(.55, 1.1, q)) * (.24 + .72 * q) * shade for q in (t, t + 1.3 / n)]
                    for g in (-1, 1):
                        lv.put(path[j] + along * L * (.18 if g > 0 else 0), along + wide * g * .42, out, L * 1.5, w * .62, c0, c1, soft=unit(d + UP * .3))
                if ring == 0 and s == 0 and i % 3 == 0: tips.append(path[-1] - UP * .12)
    lv.done()
    K.group('Willow_Glints')
    for p in tips: crystal('Star_Glint', p, -UP, .16, .035)
    return 6.0, 5.4

def moor_pine():
    K.group('Pine_Trunk')
    col = bark(lin('5b5470'), lin('fff0ea'), 1.4)
    spine = curve([V(-.35, 0, 0), V(-.42, 1.2, .05), V(-.2, 2.8, .02), V(.12, 4.6, -.04), V(.42, 6.2, 0), V(.72, 7.1, 0)], 40)
    at = lambda y: min(spine, key=lambda p: abs(p[1] - y))
    tube('Moor_Bark', spine[::3], lambda t: .3 * (1 - t) ** .85 + .1 * (1 - t) ** 9 + .015, 9, 1.6, lambda t, a: (.2 * (1 - t) ** 5 + .08) * cos(4 * a), col)
    n0 = len(K.now)
    roots('Moor_Bark', 5, .28, .8, .13, col, .5, y0=.42)
    for p in K.now[n0:]: p[1][:, 0] -= .35
    for y, a, l in [(1.0, .5, .5), (1.25, 2.9, .42), (.85, 4.3, .34)]:    # dead snags below the needles
        p, d = at(y), V(cos(a), .25, sin(a))
        tube('Moor_Bark', curve([p, p + d * l * .6, p + d * l + UP * .12], 3), [.055, .042, .028, .012], 5, col=lin('cbb8c4'), tip=True)
    K.group('Pine_Boughs')
    deep, blue, frost = lin('123c4c'), lin('3a8a96'), lin('ffffff')
    tiers = 10
    for i in range(tiers):
        t = i / (tiers - 1)
        y = 1.75 + 4.95 * t ** .93
        c = at(y)
        R = 1.62 * (1 - t) ** .78 + .2
        # A dark cone inside each skirt keeps the sky from showing through.
        ring = [(-.26 * R, R * .6), (.5 * R + .12, .04)]
        lathe('Moor_Needle', c, UP, ring, 9, [deep * .45, deep * .8], turn=i)
        for layer in (0, 1):
            m = max(5, round((11 - 5 * t) - layer * 2))
            for j in range(m):
                a = j * tau / m + i * 1.1 + layer * .3 + rng.uniform(-.12, .12)
                d, side = V(cos(a), 0, sin(a)), V(-sin(a), 0, cos(a))
                wind = 1 + .24 * cos(a) + .05 * sin(7 * a)     # the wind blows toward +X
                L = R * wind * (.72 if layer else 1) * rng.uniform(.86, 1.08)
                b = c + UP * (.2 * R * (1 + layer) + .05)
                sweep = V(.16 * L, 0, 0)
                path = bend(b, b + d * L * .4 + UP * .06 * L, b + d * L * .75 - UP * .24 * L + sweep * .4, b + d * L - UP * (.36 + .1 * rng.random()) * L + sweep, 4)
                W = .3 * L + .12
                pts, cs, ns, f, uv = [], [], [], [], []
                for k, p in enumerate(path):
                    s = k / 4
                    w = W * (.38, .95, .82, .5, 0)[k]
                    lit = mix(deep, blue, .25 + .5 * s + .2 * layer)
                    f_ = step(.45, 1.0, s) * (.75 if layer else .62) + .12 * t
                    along = unit(path[min(4, k + 1)] - path[max(0, k - 1)])
                    drop = UP * w * .42
                    back = along * L * .12                       # teeth rake forward
                    pts += [p, p + side * w / 2 - drop + back, p - side * w / 2 - drop + back, p + side * w * .24 - drop * .45, p - side * w * .24 - drop * .45]
                    edge = mix(lit, frost, min(1, f_ + .16))
                    cs += [mix(lit * .8, frost, f_ * .45), edge, edge, lit * .6, lit * .6]
                    n = unit(np.cross(along, side)); n = n if n[1] > 0 else -n
                    ns += [n, unit(n + side * .7), unit(n - side * .7), unit(n + side * .4), unit(n - side * .4)]
                    if k:
                        o, q = (k - 1) * 5, k * 5
                        u, v = rng.random(), rng.random()
                        T = lambda *ix: [(u + (pts[z] - p) @ side * .5, v + s * .3 + (pts[z] - p) @ along * .5) for z in ix]
                        for e, g in ((1, 3), (2, 4)):
                            tooth, notch = o + e, q + g
                            tris = [[o, tooth, notch], [o, notch, q]] if k < 4 else [[o, tooth, q]]
                            for tri in tris: f.append(tri); uv.append(T(*tri))
                K.add('Moor_Needle', pts, f, uv, cs, ns)
    top = spine[-1]
    lathe('Moor_Needle', top - UP * .5, unit(V(.3, 1, 0)), [(0, .17), (.2, .11), (.72, 0)], 6, [deep, blue, frost], scallop=.25)
    K.group('Pine_Cones')
    for y, a, r in [(2.3, .4, 1.1), (2.35, 2.2, .8), (3.0, 5.0, .95), (3.1, 1.3, .9), (3.9, .1, .8), (3.8, 3.6, .55), (4.6, 5.6, .55)]:
        p = at(y) + V(cos(a) * r, -.2, sin(a) * r)
        lathe('Velvet', p, -UP, [(0, .02), (.07, .075), (.17, .06), (.26, 0)], 6, [lin('4a3040'), lin('8a5a58'), lin('a9766a'), lin('d8b0a0')], scallop=.12)
    return 7.2, 3.2

def aether_crystal():
    K.group('Aether_Trunk')
    col = bark(lin('6f66a8'), lin('ffffff'), 1.3)
    for s in (0, 1, 2):     # three stems wound round each other
        path = []
        for i in range(13):
            t = i / 12
            a = s * tau / 3 + 3.6 * t
            r = .25 * (1 - t) ** 1.3 + .13 + .1 * step(.75, 1, t)
            path.append(V(cos(a) * r, 2.65 * t, sin(a) * r))
        tube('Aether_Bark', path, lambda t: .2 + .16 * (1 - t) ** 2.5, 8, .9, lambda t, a: .1 * cos(3 * a), col, tile=1.2)
    roots('Aether_Bark', 7, .42, 1.25, .17, col, .1, y0=.55)
    ends = []
    for i in range(5):      # a cradle of boughs, each forking once
        a = i * tau / 5 + .42
        d, s = V(cos(a), 0, sin(a)), V(-sin(a), 0, cos(a))
        h = (0, .3, -.12, .22, .06)[i]
        p = curve([d * .12 + UP * 2.3, d * .62 + s * .12 + UP * 2.85, d * 1.02 + s * .22 + UP * 3.55, d * .98 + s * .02 + UP * (4.35 + h), d * 1.22 - s * .2 + UP * (4.95 + h)], 9)
        tube('Aether_Bark', p, lambda t: .17 * (1 - t) ** .8 + .03, 7, 1.2, lambda t, a: .1 * cos(3 * a), col, tile=1.2, tip=True)
        q = curve([p[4], p[4] + d * .42 + s * .1 + UP * .22, p[4] + d * .72 + s * .3 + UP * (.75 + h * .5)], 4)
        tube('Aether_Bark', q, lambda t: .09 * (1 - t) + .025, 5, col=col, tile=1.2, tip=True)
        ends += [(p[-1], .56), (q[-1], .44)]
    K.group('Aether_Crystals')
    c = V(0, 2.62, 0)
    crystal('Aether_Cyan', c, V(.05, 1, .03), 2.35, .36, .2)
    for i, (a, tilt, h, r) in enumerate([(.3, .3, 1.65, .24), (1.5, .38, 1.4, .22), (2.6, .28, 1.8, .23), (3.7, .42, 1.3, .2), (4.7, .33, 1.6, .24), (5.7, .5, 1.1, .17)]):
        crystal('Aether_Amethyst' if i % 2 == 0 else 'Aether_Cyan', c + V(cos(a), 0, sin(a)) * .2, V(cos(a) * tilt, 1, sin(a) * tilt), h, r, a)
    for i in range(5):      # shards grown into the forks
        a = i * tau / 5 + .42
        d = V(cos(a), 0, sin(a))
        p = d * 1.02 + UP * 3.45 + V(-sin(a), 0, cos(a)) * .2
        for k, (h, r) in enumerate([(.62, .1), (.42, .08)]):
            crystal('Aether_Cyan' if (i + k) % 2 else 'Aether_Amethyst', p, d * (.5 - k * 1.2) + UP * (1 - k * .3) + V(sin(a), 0, -cos(a)) * (k - .4), h, r, i)
    for a, r, h in [(.9, .72, .62), (1.25, .92, .38), (3.3, .75, .5), (3.62, .95, .32), (5.3, .8, .56)]:
        crystal('Aether_Cyan' if h > .5 else 'Aether_Amethyst', V(cos(a) * r, -.04, sin(a) * r), V(cos(a) * .45, 1, sin(a) * .45), h, h * .19, a)
    K.group('Aether_Foliage')
    lo, hi = lin('8a62e0'), lin('fff0ff')
    tint = lambda p, light: mix(lo, hi, step(.2, 1, light)) * (.3 + .8 * light)
    puffs = [(*(p + UP * .12), r * 1.12, r * .74, r * 1.05) for p, r in ends]
    canopy('Twilight_Leaf', puffs, 44, .33, tint, droop=.5)
    K.group('Aether_Stars')
    for k, (p, r) in enumerate(ends):
        for j in range(3):
            a = rng.random() * tau
            d = unit(V(cos(a), rng.uniform(-.1, .9), sin(a)) + unit(V(p[0], 0, p[2])) * .6)
            star(p + UP * .12 + d * V(r * 1.12, r * .74, r * 1.05) * 1.2, d, rng.uniform(.1, .16))
    return 5.8, 4.0

def fen_reeds_lilies():
    K.group('Fen_Bank')
    ip, jf = ICO[2]
    c = V(-.42, 0, -.28)
    pts = np.array([c + d * V(.78, .2, .5) * (1 + .16 * wob(d, 2, 2.6)) for d in ip])
    jf = [f for f in jf if max(pts[i][1] for i in f) > .001]
    K.add('Moss', pts, jf, boxmap(pts, jf, .9), [mix(lin('3f5a58'), lin('d8f0b8'), step(.02, .2, p[1] + .05 * wob(p, 5, 6))) for p in pts])
    for x, z, r in [(.32, -.35, .13), (.2, .06, .09), (-1.12, .1, .12)]:
        blob('Fen_Stone', V(x, r * .35, z), r, 1, lin('e6e0f4'), .2, .7, (1.2, .75, 1), x * 9)
    K.group('Fen_Reeds')
    stem0, stem1 = lin('1f6a55'), lin('b9dc8a')
    for x, z, h, lx, lz in [(-.45, -.3, 1.5, .1, .0), (-.72, -.2, 1.28, -.2, .05), (-.25, -.38, 1.34, .24, -.06), (-.55, -.5, 1.4, -.1, -.14), (-.88, -.38, 1.08, -.3, -.08),
                            (-.1, -.2, 1.12, .3, .1), (-.38, -.08, 1.16, .05, .2), (-.65, -.02, .96, -.18, .22), (.02, -.42, .92, .34, -.12)]:
        b = V(x, .06, z)
        top = V(x + lx, h, z + lz)
        path = curve([b, mix(b, top, .5) - V(lx, 0, lz) * .24, top], 5)
        tube('Fen_Leaf', path, lambda t: .019 - .009 * t, 4, col=lambda q, t, k: mix(stem0, stem1, t), tile=.8)
        ax = unit(path[-1] - path[-2])
        s = rng.uniform(.9, 1.12)
        lathe('Velvet', path[-1] - ax * .36 * s, ax, [(0, .012), (.018, .042 * s), (.06, .05 * s), (.2 * s, .05 * s), (.235 * s, .04 * s), (.25 * s, .009)], 8,
              [lin('3a1c2c'), lin('5b2f3c'), lin('7a4448'), lin('8b5250'), lin('a86c5c'), lin('d9b27c')])
    for i in range(30):
        a = i * 2.4
        r = .1 + .42 * sqrt((i % 11) / 11)
        b = V(-.42 + cos(a) * r * 1.25, .06, -.28 + sin(a) * r * .75)
        d = unit(V(cos(a), 0, sin(a)) + V(rng.uniform(-.5, .5), 0, rng.uniform(-.5, .5)))
        L = rng.uniform(.62, 1.18) * (1.1 - r * .7)
        o = L * rng.uniform(.2, .48)
        path = bend(b, b + UP * L * .55 + d * o * .1, b + UP * L * 1.02 + d * o * .45, b + UP * L * rng.uniform(.62, .92) + d * o * 1.15, 5)
        blade('Fen_Leaf', path, lambda t: .062 * (1 - t ** 2.2) + .002, unit(d * -.7 + UP), lin('14605a') * .8, mix(lin('7fd08c'), lin('f2ffc0'), rng.random()))
    K.group('Fen_Lilypads')
    def pad(x, z, r, turn, y=.03, lift=.03):
        n = 15
        c, p, cs, f, uv = V(x, y, z), [], [], [], []
        gap = .34
        base = mix(lin('2fa07c'), lin('8fd38a'), rng.random())
        p.append(c); cs.append(lin('eaffc0'))
        for ring, (k, h) in enumerate([(.55, .004), (.93, .002), (1, lift)]):
            for j in range(n):
                a = turn + gap / 2 + (tau - gap) * j / (n - 1)
                w = 1 + .035 * sin(5 * a + x * 9)
                p.append(c + V(cos(a) * r * k * w, h + .006 * (j % 2) + lift * .5 * (ring == 2) * sin(3 * a), sin(a) * r * k * w))
                cs.append((base * (.72 if j % 2 else 1.0), base * (.6 if j % 2 else .85), mix(base, lin('d79ad0'), .65))[ring])
        for j in range(n - 1):
            f.append([0, 1 + j, 2 + j])
            for q in (0, 1):
                o = 1 + q * n + j
                f.append([o, o + n, o + n + 1, o + 1])
        uv = [[(p[i][0] * .7, p[i][2] * .7) for i in g] for g in f]
        K.add('Fen_Leaf', p, f, uv, cs, [unit(UP + (np.asarray(q) - c) * .4 / r) for q in p])
    for x, z, r, t in [(.62, .3, .36, .4), (1.12, -.08, .27, 2.6), (.05, .62, .27, 4.2), (.98, .72, .24, 5.2), (.62, -.32, .2, 1.4), (-.5, .62, .23, 3.4), (.47, .86, .15, .4), (1.42, .36, .16, 3.0), (-.9, .5, .14, 1.0)]:
        pad(x, z, r, t, .02 + .008 * rng.random(), r * .1)
    K.group('Fen_Starblooms')
    def lily(c, r, open_=1.):
        for ring, (n, l, tilt) in enumerate([(9, 1, .32), (8, .84, .72), (6, .6, 1.12)]):
            for j in range(n):
                a = j * tau / n + ring * .37
                d, s = V(cos(a), 0, sin(a)), V(-sin(a), 0, cos(a))
                e = tilt + (1 - open_) * .7
                L = r * l
                mid = c + (d * cos(e) + UP * sin(e)) * L * .55
                end = c + (d * cos(e + .28) + UP * sin(e + .28)) * L * 1.02
                w = L * .2
                p = [c + d * L * .06, mid + s * w + UP * L * .07, mid - UP * L * .03, mid - s * w + UP * L * .07, end]
                nn = unit(UP * cos(e) - d * sin(e))
                K.add('Starbloom', p, [[0, 1, 2], [0, 2, 3], [1, 4, 2], [2, 4, 3]],
                      [[(.5, .05), (.5, .55), (.5, .4)], [(.5, .05), (.5, .4), (.5, .55)], [(.5, .55), (.5, 1), (.5, .4)], [(.5, .4), (.5, 1), (.5, .55)]],
                      (1, 1, 1), [nn, unit(nn - s * .4), nn, unit(nn + s * .4), nn])
        lathe('Amber_Blossom', c, UP, [(.0, r * .15), (r * .2, r * .17), (r * .3, 0)], 7)
    lily(V(.6, .06, .34), .3)
    lily(V(1.1, .05, -.06), .235, .8)
    b = V(.2, .3, .42)          # one bud still closed
    tube('Fen_Leaf', curve([V(.12, 0, .5), V(.13, .15, .48), b], 4), [.014] * 5, 4, col=lin('7fc490'))
    lathe('Starbloom', b, V(.2, 1, -.1), [(-.01, .02), (.05, .055), (.12, .04), (.19, 0)], 6, scallop=.1)
    lathe('Fen_Leaf', b, V(.2, 1, -.1), [(-.015, .015), (.035, .06), (.085, .062)], 6, lin('4fa67c'), scallop=.2)
    return 1.5, 2.6

def fern_frond(b, a, L, H, pairs, W, c0, c1, twist=0.):
    d, side = V(cos(a), 0, sin(a)), V(-sin(a), 0, cos(a))
    path = bend(b, b + d * L * .2 + UP * H * .95, b + d * L * .62 + UP * H * 1.3 + side * twist * .5, b + d * L + UP * H * .42 + side * twist, 24)
    tube('Fen_Leaf', path[::4], lambda t: .014 * (1 - t) + .003, 3, col=mix(c0, c1, .5) * .8, tile=.7)
    lv = Leaves('Fen_Leaf')
    for i in range(pairs + 1):
        t = .13 + .87 * i / pairs
        k = min(23, int(t * 24))
        p = mix(path[k], path[k + 1], t * 24 - k)
        along = unit(path[k + 1] - path[k])
        up = np.cross(side, along); up = up if up[1] > 0 else -up
        w = W * sin(pi * min(1, .16 + .84 * t)) ** .75 + .025
        ca, cb = mix(c0, c1, t * .7) * .62, mix(c0, c1, .3 + .7 * t)
        if i == pairs:
            lv.put(p, along, up, .1, .05, ca, cb)
            continue
        for s in (-1, 1):
            lv.put(p, side * s + along * .5 - up * .22, up, w, min(.075, L * .87 / pairs * 1.25), ca, cb, belly=.36)
    lv.done()

def woodland_fern_shrub():
    K.group('Fern_Rock')
    ip, jf = ICO[2]
    c = V(-.32, .13, .02)
    def boulder(c, r, seed):
        pts = np.array([c + d * V(*r) * (1 + .17 * wob(d, seed, 2.1) + .06 * wob(d, seed + 3, 5)) for d in ip])
        mossy, bare = [], []
        for f in jf:
            q = pts[list(f)]
            if q[:, 1].max() <= 0: continue
            n = unit(np.cross(q[1] - q[0], q[2] - q[0]))
            (mossy if n[1] + .25 * wob(q.mean(0), 4, 7) > .62 else bare).append(f)
        shade = [mix(lin('6a6488'), lin('ffffff'), step(0, .3, p[1])) for p in pts]
        K.add('Fen_Stone', pts, bare, boxmap(pts, bare, .85), shade, 'flat')
        up = pts + UP * .018
        K.add('Moss', up, mossy, boxmap(up, mossy, .6), [mix(lin('7fae86'), lin('f4ffd8'), step(.1, .4, p[1])) for p in pts])
    boulder(c, (.34, .29, .29), 1.2)
    K.group('Fern_Fronds')
    dark, pale = lin('16705c'), lin('d3f5a0')
    for i in range(15):
        a = i * tau / 15 + rng.uniform(-.12, .12)
        inner = i % 3 == 0
        d = V(cos(a), 0, sin(a))
        b = c * V(1, 0, 1) + d * V(.27, 0, .24) + UP * .02
        toward = step(.9, .2, abs((a + pi) % tau - pi))            # shorter where the shrub stands
        L = rng.uniform(.62, .76) * (1 - .4 * toward) * (.8 if inner else 1)
        H = rng.uniform(.42, .56) * (1.45 if inner else 1)
        fern_frond(b, a, L, H, 13, .19, dark * rng.uniform(.75, 1.1), mix(lin('6fd08a'), pale, rng.random()), rng.uniform(-.12, .12))
    for a, h, r in [(1.2, .52, .06), (2.3, .42, .05), (.5, .36, .045)]:     # fiddleheads
        b = c * V(1, 0, 1) + V(cos(a) * .3, .0, sin(a) * .27)
        s = V(cos(a), 0, sin(a))
        path = curve([b, b + UP * h * .5 + s * .03, b + UP * h], 4)
        for k in range(1, 12):
            q = k * .62
            rr = r * (1 - k / 13)
            path.append(path[4] + s * (r - rr * cos(q)) + UP * rr * sin(q))
        tube('Fen_Leaf', path, lambda t: .019 * (1 - .55 * t), 4, col=lambda q, t, k: mix(lin('3b9a72'), lin('e6ffb0'), t), tile=.6)
    K.group('Shrub_Twigs')
    o = V(.52, 0, -.08)
    col = bark(lin('6a5a86'), lin('f0dcea'), .4)
    for x, y, z in [(-.22, .55, .1), (.22, .6, .12), (.05, .8, -.12), (.3, .42, -.18), (-.12, .5, -.22), (.05, .45, .3)]:
        tube('Twilight_Bark', curve([o + V(x * .12, 0, z * .12), o + V(x * .65, y * .45, z * .6), o + V(x, y, z)], 4), lambda t: .034 * (1 - t) + .01, 5, col=col, tile=.6)
    K.group('Shrub_Leaves')
    puffs = [(.53, .84, -.1, .33, .25, .3), (.3, .6, .06, .28, .22, .27), (.8, .64, .02, .29, .23, .28), (.56, .56, .26, .28, .2, .22), (.55, .55, -.36, .28, .21, .24), (.88, .38, -.2, .2, .15, .2)]
    lo, hi = lin('4d4ac6'), lin('f2dcff')
    tint = lambda p, light: mix(lo, hi, step(.35, 1.1, light + .15 * wob(p, 2, 6))) * (.2 + .9 * light)
    canopy('Twilight_Leaf', puffs, 62, .155, tint, tile=.7)
    K.group('Shrub_Berries')
    solid = [(V(*p[:3]), V(*p[3:])) for p in puffs]
    n = 0
    for i in range(400):
        k = rng.randrange(len(puffs))
        q, r = solid[k]
        a, y = rng.random() * tau, rng.uniform(-.35, .8)
        d = V(sqrt(1 - y * y) * cos(a), y, sqrt(1 - y * y) * sin(a))
        p = q + d * r * 1.13
        if inside(p, solid, k) > .15: continue
        for g in range(3 if n % 3 == 0 else 2):          # little sprays of two or three
            blob('Duskberry', p + V(rng.uniform(-.045, .045), -.035 * g, rng.uniform(-.045, .045)), rng.uniform(.026, .036), 0, tile=None)
        n += 1
        if n == 13: break
    return 1.2, 2.0

def mushroom(b, h, r, lean, skin, rim, gill, sides=12, dome=.62, spots=5, collar=True):
    """Curved stalk, umbrella cap with a rolled lip, glowing gills, raised spots."""
    b = np.asarray(b, float)
    lean = np.asarray(lean, float)
    top = b + UP * (h - r * dome * .8) + lean
    path = curve([b, b + UP * h * .3 - lean * .18, b + UP * h * .66 + lean * .35, top], 6)
    pale = lin('efe3f4')
    glow = lin('8ff0ee') if gill == 'Gill_Cyan' else lin('ffcf86')
    tr = r * .17 + .008
    tube('Velvet', path, lambda t: tr * (1.35 - .55 * t + .5 * (1 - t) ** 6), 7, col=lambda q, t, k: mix(mix(lin('5a4a78'), pale, step(0, .4, t)), glow, step(.6, 1, t)))
    ax = unit(path[-1] - path[-2] + UP * .5)
    prof = [(r * dome, 0), (r * dome * .93, r * .34), (r * dome * .62, r * .7), (r * dome * .2, r * .95), (-r * .06, r), (-r * .1, r * .93)]
    skin, rim = lin(skin), lin(rim)
    lathe('Cap_Skin', top, ax, prof, sides, [mix(skin, V(1, 1, 1), .35), mix(skin, V(1, 1, 1), .12), skin, mix(skin, rim, .6), rim, rim * .7])
    lathe(gill, top, ax, [(-r * .1, r * .93), (r * .02, r * .55), (r * .02, tr * .8)], sides, vspan=(0, 1), urep=sides // 2)
    if collar:
        m = path[4]
        lathe('Velvet', m, unit(path[5] - path[3]), [(.03 * h, tr * 1.0), (0, tr * 1.75), (-.035 * h, tr * 2.1)], 8, [pale, pale, glow], scallop=.09)
    u = unit(np.cross(ax, V(0, 0, 1)))
    w = np.cross(u, ax)
    for i in range(spots):
        a = i * 2.4 + h * 9
        k = (.28, .62, .55, .74, .7, .5, .78, .66)[i % 8]
        y = np.interp(k, [0, .34, .7, .95], [dome, dome * .93, dome * .62, dome * .2])
        d = u * cos(a) + w * sin(a)
        n = unit(d * k * .9 + ax * (1.05 - k * .5))
        s = r * (.15, .1, .12, .08)[i % 4]
        lathe('Star_Glint' if gill == 'Gill_Cyan' else 'Amber_Blossom', top + ax * y * r + d * k * r - n * s * .1, n, [(0, s), (s * .42, s * .62), (s * .52, 0)], 6)

def glow_fungi_cluster():
    K.group('Fungi_Log')
    log = curve([V(-.86, .13, -.2), V(-.35, .16, -.36), V(.25, .14, -.36), V(.84, .12, -.16)], 9)
    tube('Fen_Bark', log, lambda t: .135 - .03 * t, 11, .8, lambda t, a: .09 * cos(4 * a) + .06 * sin(9 * t + 2 * a), lambda q, t, k: mix(lin('56506e'), lin('fffff0'), step(.0, .26, q[1])), tile=.8, cap=lin('e0b28c'))
    tube('Fen_Bark', curve([V(.36, .2, -.36), V(.44, .36, -.44), V(.58, .46, -.46)], 3), [.055, .045, .035, .026], 6, col=lin('d8cfd8'), tile=.6, cap=lin('d8a988'))
    tube('Fen_Bark', curve([V(-.55, .16, -.32), V(-.68, .22, -.5), V(-.72, .24, -.62)], 3), [.05, .04, .032, .02], 6, col=lin('c0b8c8'), tile=.6, cap=lin('d8a988'))
    for x, z, r in [(-.62, -.24, .13), (-.12, -.34, .15), (.6, -.22, .11)]:
        blob('Moss', V(x, .24, z), r, 1, lin('dcf2c4'), .22, .45, (1.4, .42, .85), x * 5)
    K.group('Fungi_Brackets')
    def shelf(p, out, r, warm):
        out = unit(out)
        s = unit(np.cross(UP, out))
        n = 8
        bands = [lin('5a2f6c'), lin('a5588a'), lin('f0b27a'), lin('fff0cc')] if warm else [lin('263a78'), lin('4a78b8'), lin('8fd6d8'), lin('f0fff4')]
        top, cs = [], []
        for k, (q, h) in enumerate([(.06, .34), (.5, .27), (.84, .13), (1, .02)]):
            for j in range(n + 1):
                a = -pi / 2 * 1.08 + pi * 1.08 * j / n
                w = 1 + .06 * sin(4 * a + r * 40)
                top.append(p + (out * cos(a) + s * sin(a)) * r * q * w + UP * h * r)
                cs.append(bands[k])
        f = [[k * (n + 1) + j, k * (n + 1) + j + 1, (k + 1) * (n + 1) + j + 1, (k + 1) * (n + 1) + j] for k in range(3) for j in range(n)]
        K.add('Cap_Skin', top, f, [[(0, 0)] * 4] * len(f), cs, [unit(UP + (q - p) * .8 / r) for q in top])
        rim = top[3 * (n + 1):]
        g = [[j, j + 1, n + 1] for j in range(n)]
        K.add('Gill_Amber' if warm else 'Gill_Cyan', [*rim, p - UP * r * .16], g, [[(j / 2, .9), (j / 2 + .5, .9), (j / 2 + .25, 0)] for j in range(n)], (1, 1, 1), [unit(-UP + out * .35)] * (n + 2))
    for x, y, z, r, a, warm in [(-.46, .17, -.23, .17, 1.5, 1), (-.27, .25, -.27, .13, 1.4, 1), (-.62, .09, -.14, .12, 1.8, 1), (.2, .16, -.24, .15, 1.5, 0), (.4, .23, -.24, .11, 1.3, 0), (.04, .1, -.22, .1, 1.7, 0), (.62, .13, -.13, .13, 1.2, 1)]:
        shelf(V(x, y, z), V(cos(a), 0, sin(a)), r, warm)
    K.group('Fungi_Caps')
    V_, T_, R_ = ('8a48e0', '3a1c86'), ('2f8fc8', '1a3f90'), ('d8567a', '7a2468')
    mushroom((-.14, .0, -.1), 1.1, .33, (.1, 0, .02), *V_, 'Gill_Cyan', 16, .66, 8)
    mushroom((.3, .0, -.06), .82, .25, (.13, 0, .04), *R_, 'Gill_Amber', 14, .6, 7)
    mushroom((-.5, .0, .02), .72, .22, (-.13, 0, .03), *T_, 'Gill_Cyan', 14, .72, 6)
    for x, z, h, r, l, c, g in [(-.74, .24, .36, .12, -.05, R_, 'Gill_Amber'), (-.5, .46, .27, .1, -.03, V_, 'Gill_Cyan'), (-.2, .58, .34, .12, .02, T_, 'Gill_Cyan'), (.1, .56, .23, .085, .02, R_, 'Gill_Amber'),
                                (.38, .5, .38, .13, .04, V_, 'Gill_Cyan'), (.62, .32, .29, .105, .05, R_, 'Gill_Amber'), (.74, .08, .42, .125, .06, T_, 'Gill_Cyan'), (-.62, .4, .17, .06, -.03, R_, 'Gill_Amber'), (.52, .44, .16, .06, .02, T_, 'Gill_Cyan')]:
        mushroom((x, 0, z), h, r, (l, 0, .02), *c, g, 10, rng.uniform(.6, .85), 3 if r > .09 else 0, r > .11)
    K.group('Fungi_Moss')
    for x, z, r in [(-.3, .02, .34), (.34, .06, .3), (.05, .52, .22), (-.6, .3, .2), (.56, .3, .2)]:
        blob('Moss', V(x, 0, z), r, 1, lin('9cc79a'), .2, .5, (1.15, .13, .85), x * 7)
    for i in range(22):
        a = i * tau / 22 + rng.uniform(-.1, .1)
        b = V(cos(a) * rng.uniform(.5, .8), 0, .1 + sin(a) * rng.uniform(.36, .52))
        d = V(cos(a), 0, sin(a))
        L = rng.uniform(.12, .24)
        blade('Fen_Leaf', bend(b, b + UP * L * .6, b + UP * L + d * .03, b + UP * L * .9 + d * .1, 3), lambda t: .028 * (1 - t) + .002, unit(UP - d), lin('1d6a58'), lin('a8e08c'))
    return 1.1, 1.8

ASSETS = {
    'tree_twilight_oak_v4': twilight_oak, 'tree_marsh_willow_v4': marsh_willow,
    'tree_moor_pine_v4': moor_pine, 'tree_aether_crystal_v4': aether_crystal,
    'flora_fen_reeds_lilies_v4': fen_reeds_lilies, 'flora_woodland_fern_shrub_v4': woodland_fern_shrub,
    'flora_glow_fungi_cluster_v4': glow_fungi_cluster,
}
LIMITS = (600, 5500)

def build(name):
    global K, rng
    K, rng = Kit(), random.Random(name)
    K.fit(*ASSETS[name]())
    objs = K.objects()
    tris = {}
    for o in objs:
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
    total = sum(tris.values())
    print(f'BUILT {name} tris={total} {tris}')
    assert LIMITS[0] <= total <= LIMITS[1], f'{name} has {total} triangles'
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
                              export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT')
    for o in objs: bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- proof
def stage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = 'GPU'
    except Exception as e: print('OPTIX unavailable:', e)
    sc.world = bpy.data.worlds.new('Evening')
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.24, .25, .62, 1)
    bg.inputs[1].default_value = .55
    try:        # a little bloom; the plate is still valid without it
        g = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = g.nodes.new('CompositorNodeRLayers'), g.nodes.new('CompositorNodeGlare'), g.nodes.new('NodeGroupOutput')
        gl.inputs['Type'].default_value = 'Fog Glow'
        gl.inputs['Threshold'].default_value = 1.4
        gl.inputs['Strength'].default_value = .3
        g.links.new(rl.outputs[0], gl.inputs[0])
        g.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = g
    except Exception as e: print('bloom skipped:', e)
    return sc
def bc(p): return Vector((p[0], -p[2], p[1]))
def lamp(kind, pos, target, power, col, size):
    d = bpy.data.lights.new('Proof only', kind)
    d.energy, d.color = power, col
    if kind == 'SUN': d.angle = size
    else: d.shape, d.size = 'DISK', size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
def backdrop():
    """Dusk floor that curves up into the back wall."""
    prof = [(60, 0), (-7, 0)] + [(-7 - 9 * sin(a), 9 - 9 * cos(a)) for a in [i * pi / 24 for i in range(1, 13)]] + [(-16, 60)]
    pts = [(x, -z, y) for z, y in prof for x in (-90, 90)]
    me = bpy.data.meshes.new('Backdrop')
    me.from_pydata(pts, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Dusk')
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (*lin('3a3568'), 1)
    p.inputs['Roughness'].default_value = .9
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Backdrop', me))
def place(name, x=0., z=0., yaw=0.):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    new = set(bpy.data.objects) - before
    hub = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(hub)
    for o in new:
        if o.parent is None: o.parent = hub
    hub.location, hub.rotation_euler = bc((x, 0, z)), (0, 0, yaw)
def shoot(sc, path, eye, target, lens, w, h, shift=0.):
    d = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.location = bc(eye)
    cam.rotation_euler = (bc(target) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    d.lens, d.shift_y, d.clip_end = lens, shift, 500
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    try: bpy.ops.render.render(write_still=True)
    except RuntimeError as e:
        print('GPU render failed, using the CPU:', e)
        sc.cycles.device = 'CPU'
        bpy.ops.render.render(write_still=True)
    print('RENDERED', path, sc.cycles.device)
def lights(k=1.):
    lamp('SUN', (-14, 20, 16), (0, 0, 0), 3.0, (.80, .80, 1), .12)          # moon key
    lamp('SUN', (18, 9, -16), (0, 2, 0), 2.4, (.42, .55, 1), .2)            # cool rim
    lamp('AREA', (15 * k, 7 * k, 14 * k), (0, 1.5, 0), 1500 * k * k, (1, .62, .34), 6 * k)   # hearth fill
def lineup():
    sc = stage()
    backdrop()
    lights()
    for name, x, yaw in [('tree_twilight_oak_v4', -7.6, 0), ('tree_marsh_willow_v4', -1.55, 0), ('tree_moor_pine_v4', 3.35, 0), ('tree_aether_crystal_v4', 7.75, .2)]:
        place(name, x, 0, yaw)
    for name, x in [('flora_fen_reeds_lilies_v4', -3.3), ('flora_woodland_fern_shrub_v4', .05), ('flora_glow_fungi_cluster_v4', 3.1)]:
        place(name, x, 11)
    shoot(sc, SHEET, (0, 3.6, 22), (0, 3.6, 0), 36, 1600, 900, -.075)
def closeups(folder, names):
    for name in names:
        h, w = {'oak': (6.5, 5.2), 'will': (6, 5.4), 'pine': (7.2, 3.6), 'aeth': (5.8, 4), 'reed': (1.5, 2.6), 'fern': (1.2, 2), 'fung': (1.1, 1.8)}[next(k for k in ('oak', 'will', 'pine', 'aeth', 'reed', 'fern', 'fung') if k in name)]
        sc = stage()
        backdrop()
        lights()
        place(name)
        s = max(h, w * .95)
        shoot(sc, Path(folder) / (name + '.png'), (s * .5, h * .5 + s * .35, s * 2.3), (0, h * .47, 0), 62, 900, 900)

def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    pick = args[args.index('--only') + 1].split(',') if '--only' in args else ['']
    names = [n for n in ASSETS if any(p in n for p in pick)]
    if '--no-build' not in args:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        paint()
        for n in names: build(n)
    if '--qa' in args: closeups(args[args.index('--qa') + 1], names)
    if '--no-proof' not in args: lineup()

if __name__ == '__main__':
    try: main()
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        sys.exit(1)
