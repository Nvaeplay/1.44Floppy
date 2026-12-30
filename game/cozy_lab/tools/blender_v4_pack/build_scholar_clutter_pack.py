"""Cozy scholar clutter (v4 pack, sheet 26). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_scholar_clutter_pack.py -- [build] [sheet] [close=DIR] [names]

With no words after `--` it builds and renders the sheet. `close=DIR` saves one review plate per
prop, painting any back face magenta because Godot would cull it. Names are the middle of the
file name, e.g. `tea_service`. All coordinates are Godot metres, Y up, front facing +Z; only the
final mesh conversion changes axes. Mesh plumbing is shared by copy with build_hacker_lore_pack.py.
"""
import bpy, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, atan2, radians, degrees, sqrt, acos
from mathutils import Matrix, Vector
from mathutils.geometry import tessellate_polygon
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/scholar_clutter'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_26_scholar_clutter.png'
BUDGET = (600, 12000)

# name: texture, colour, metal, rough, emission, metres per texture tile, albedo gain[, alpha]
PAINT = {
    'Walnut':     ('plank_wood', 'ffffff', 0, .58, 0, .62, 1.9),
    'Obsidian':   ('obsidian_tech', 'ffffff', .10, .34, 0, .55, 1.9),
    'Cornice':    ('trim_stone', 'ffffff', 0, .66, 0, .6, 1),
    'Hammered':   ('*hammered', 'e8982f', .72, .34, .10, .16, 1),
    'Leaves':     ('*leaves', 'ffffff', 0, .85, 0, .05, 1),
    'BasinMap':   ('*map', 'ffffff', 0, .82, 0, 1, 1),
    'TomePages':  ('*pages', 'ffffff', 0, .80, 0, 1, 1),
    'Orichalcum': (None, 'ffb335', .68, .30, .20, 1, 1),
    'OldGold':    (None, 'a8641f', .60, .45, .08, 1, 1),
    'Onyx':       (None, '21183a', .15, .38, 0, 1, 1),
    'OnyxEdge':   (None, '6a5a9e', .25, .34, 0, 1, 1),
    'RibDark':    (None, '6b3528', 0, .38, 0, 1, 1),
    'RibLight':   (None, 'b5683a', 0, .36, 0, 1, 1),
    'Spruce':     (None, 'e6b06a', 0, .50, 0, 1, 1),
    'Parchment':  (None, 'ecd3a0', 0, .85, 0, 1, 1),
    'WineHide':   (None, '9c1c40', 0, .60, 0, 1, 1),
    'IndigoHide': (None, '2c3f9e', 0, .58, 0, 1, 1),
    'JadeHide':   (None, '17736f', 0, .58, 0, 1, 1),
    'PlumHide':   (None, '6a34a0', 0, .58, 0, 1, 1),
    'UmberHide':  (None, '7c4429', 0, .62, 0, 1, 1),
    'IndigoGlaze':(None, '232a86', .10, .12, 0, 1, 1),
    'PlumGlaze':  (None, '6d35ab', .05, .14, 0, 1, 1),
    'JadeGlaze':  (None, '1b8a85', .05, .14, 0, 1, 1),
    'CreamGlaze': (None, 'eadcd0', 0, .22, 0, 1, 1),
    'Tea':        (None, 'd2691c', 0, .08, .25, 1, 1),
    'Honey':      (None, 'ffac26', 0, .16, 1.1, 1, 1),
    'Crust':      (None, 'dc9240', 0, .55, 0, 1, 1),
    'CrustDark':  (None, 'a85a22', 0, .60, 0, 1, 1),
    'Steam':      (None, 'dcd2ff', 0, .90, .35, 1, 1, .34),
    'Lens':       (None, 'a8e6ff', .0, .06, .05, 1, 1, .26),
    'HourGlass':  (None, '9fdcff', .0, .05, .04, 1, 1, .20),
    'Runelight':  (None, '43e6ff', .12, .25, 2.5, 1, 1),
    'TimeSand':   (None, '1fbdf0', 0, .50, 1.5, 1, 1),
    'IcePale':    (None, '35b8e8', .05, .20, 1.0, 1, 1),
    'IceDeep':    (None, '1f7fd0', .05, .20, .8, 1, 1),
    'Iolite':     (None, 'b05aff', .10, .25, 1.7, 1, 1),
    'IolitePale': (None, 'd49bff', .05, .22, 1.5, 1, 1),
    'IoliteDeep': (None, '7a34e0', .05, .22, 1.1, 1, 1),
}
(WOOD, OBS, TRIM, HAM, LEAVES, MAP, PAGES, GOLD, BRASS, ONYX, EDGE, DARK, OAK, SPRUCE, PARCH, WINE, INDIGO, JADE, PLUM, UMBER,
 G_IND, G_PLUM, G_JADE, G_CREAM, TEA, HONEY, CRUST, CRUST2, STEAM, LENS, GLASS, RUNE, SAND, ICE1, ICE2, IOL, IOL1, IOL2) = PAINT
VIOLET = [IOL, IOL1, IOL2]
CYAN = [RUNE, ICE1, ICE2]
GEM, V3 = VIOLET, IOL2

rng = random.Random(2626)
mats = {}
parts = {}          # name -> (pivot, faces)
XF = [Matrix.Identity(4)]
counts = {}
DENSE = 1
GRAIN = [False]     # True turns the texture a quarter, so planks run along X


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- painted pictures
# Arrays are bottom row first, like Blender's pixels and the V axis.

class Canvas:
    def __init__(self, w, h, base):
        self.w, self.h = w, h
        self.y, self.x = np.mgrid[0:h, 0:w].astype('f')
        self.px = np.ones((h, w, 3), 'f') * self.rgb(base)

    @staticmethod
    def rgb(h):
        return np.array([v / 255 for v in bytes.fromhex(h)], 'f')

    def mix(self, mask, col):
        m = np.clip(mask, 0, 1)[:, :, None]
        self.px = self.px * (1 - m) + self.rgb(col) * m

    def line(self, pts, w, col, k=1):
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            dx, dy = bx - ax, by - ay
            t = np.clip(((self.x - ax) * dx + (self.y - ay) * dy) / max(1e-6, dx * dx + dy * dy), 0, 1)
            d = np.hypot(self.x - ax - t * dx, self.y - ay - t * dy)
            self.mix((w / 2 + .5 - d) * k, col)

    def disc(self, x, y, r, col, k=1):
        self.mix((r + .5 - np.hypot(self.x - x, self.y - y)) * k, col)

    def circle(self, x, y, r, w, col, k=1):
        self.mix((w / 2 + .5 - abs(np.hypot(self.x - x, self.y - y) - r)) * k, col)

    def rect(self, x0, y0, x1, y1, col, k=1):
        self.mix(((self.x >= x0) & (self.x <= x1) & (self.y >= y0) & (self.y <= y1)) * float(k), col)

    def frame(self, d, w, col):
        a, b = self.w - 1 - d, self.h - 1 - d
        self.line([(d, d), (a, d), (a, b), (d, b), (d, d)], w, col)

    def noise(self, cell, seed):
        r = np.random.default_rng(seed)
        gw, gh = int(self.w / cell) + 3, int(self.h / cell) + 3
        g = r.random((gh, gw)).astype('f')
        u, v = self.x / cell, self.y / cell
        i, j = u.astype(int), v.astype(int)
        s = lambda t: t * t * (3 - 2 * t)
        fu, fv = s(u - i), s(v - j)
        return ((g[j, i] * (1 - fu) + g[j, i + 1] * fu) * (1 - fv) + (g[j + 1, i] * (1 - fu) + g[j + 1, i + 1] * fu) * fv)

    def age(self):
        n = self.noise(90, 1) * .6 + self.noise(24, 2) * .3 + self.noise(5, 3) * .1
        self.px *= (.86 + .24 * n)[:, :, None]
        e = np.minimum(np.minimum(self.x, self.w - self.x), np.minimum(self.y, self.h - self.y))
        self.mix(.55 * (1 - e / 26) + .25 * (n - .5), '9a5a34')

    def rose(self, x, y, r, a, b):
        for ring_r, w in [(r * .72, 2), (r * .60, 1.4)]:
            self.circle(x, y, ring_r, w, a)
        for k in range(8):
            t = k * tau / 8
            l = r if k % 2 == 0 else r * .62
            for q in np.linspace(0, 1, 14):
                self.disc(x + l * q * sin(t), y + l * q * cos(t), (1 - q) * r * .11, a if k % 2 == 0 else b)


def picture(kind):
    if kind == 'map':       # the Moonlit Basin: a crescent lake ringed by hills, sea to the south
        c = Canvas(896, 640, 'e9cd95')
        c.age()
        x, y = c.x, c.y
        n = c.noise(120, 7) * .55 + c.noise(48, 8) * .3 + c.noise(18, 9) * .15
        sea = 150 + 110 * (n - .5) + 34 * np.sin(x / 95) - y           # > 0 is water
        lake = np.minimum(118 - np.hypot(x - 455, y - 375), np.hypot(x - 500, y - 412) - 88) + 26 * (n - .5)
        water = np.maximum(sea, lake)
        c.mix(np.clip(water / 3, 0, 1) * .80, '4a55b4')
        c.mix(np.clip(water / 40, 0, 1) * .45, '2b2f86')
        for d in (0, -9, -18):
            c.mix((1.5 + (d == 0) * 1.0 - abs(water - d)) * (1 if d == 0 else .35), '3a1f4a')
        hill = c.noise(150, 21) * .7 + c.noise(50, 22) * .3
        for lv in (.42, .5, .58, .66, .74):
            c.mix((1 - abs(hill - lv) * 170) * .30 * (water < -20), '8a4a2c')
        dry = lambda px, py: water[int(py), int(px)] < -22 and 60 < px < 836 and 60 < py < 590
        r = random.Random(5)
        for _ in range(150):       # mountains north, trees elsewhere
            px, py = r.uniform(60, 830), r.uniform(150, 585)
            if not dry(px, py) or abs(px - 455) < 135 and abs(py - 375) < 130:
                continue
            if py > 460 or px < 170:
                s = r.uniform(13, 24)
                c.line([(px - s, py - s * .7), (px, py + s * .7), (px + s, py - s * .7)], 2.8, '3a1f4a')
                c.line([(px, py + s * .6), (px + s * .35, py - s * .5)], 4.5, '7a4a86', .7)
            else:
                s = r.uniform(5, 8)
                c.disc(px, py, s, '2f7a68', .85)
                c.line([(px, py - s), (px, py - s - 5)], 2, '3a1f4a')
        river = [(455, 262), (430, 235), (452, 205), (425, 175), (440, 140)]
        c.line(river, 8, '3a1f4a')
        c.line(river, 5, '4a55b4')
        for k, (px, py) in enumerate([(250, 300), (520, 430), (690, 330)]):       # keeps
            c.rect(px - 14, py - 10, px + 14, py + 8, '7a1534')
            for q in (-12, 0, 12):
                c.rect(px + q - 3, py + 8, px + q + 3, py + 15, '7a1534')
        way = [(150, 250), (195, 275), (250, 285), (300, 262), (350, 255), (400, 236), (470, 226), (540, 240), (600, 275), (650, 300), (690, 318), (735, 380), (745, 440)]
        for (ax, ay), (bx, by) in zip(way, way[1:]):
            for q in (0, .5):
                c.line([(ax + (bx - ax) * q, ay + (by - ay) * q), (ax + (bx - ax) * (q + .28), ay + (by - ay) * (q + .28))], 5, 'b3123c')
        for s in (-1, 1):
            c.line([(745 - 13, 462 - 13 * s), (745 + 13, 462 + 13 * s)], 6, 'b3123c')
        c.rose(735, 100, 62, 'ffcf62', 'f0e2ff')
        for px in range(90, 620, 62):       # swell marks
            for py in (60, 92):
                q = px + (py % 7) * 9
                c.line([(q, py), (q + 8, py + 6), (q + 16, py)], 2, 'aebcff', .7)
        c.frame(14, 6, '5a2a5a')
        c.frame(25, 2, 'b9802c')
        return c.px
    if kind == 'pages':     # one spread: illuminated initial on the left, moon diagram on the right
        c = Canvas(640, 400, 'f0dcae')
        c.age()
        ink = '3f2550'
        r = random.Random(3)
        def text(x0, x1, y0, rows, step=17):
            for i in range(rows):
                x = x0
                end = x1 - (r.uniform(20, 90) if i == rows - 1 else 0)
                while x < end - 8:
                    w = min(r.uniform(10, 34), end - x)
                    c.line([(x, y0 - i * step), (x + w, y0 - i * step)], 5, ink, .8)
                    x += w + 8
        for a in (0, 320):
            c.line([(a + 22, 22), (a + 298, 22), (a + 298, 378), (a + 22, 378), (a + 22, 22)], 3, 'c98a24')
        c.rect(38, 262, 128, 362, '2c3f9e')
        c.line([(38, 262), (128, 262), (128, 362), (38, 362), (38, 262)], 5, 'e0a030')
        c.disc(83, 312, 34, 'ffc648')
        c.disc(96, 320, 28, '2c3f9e')
        for q in [(55, 345), (112, 280), (108, 350)]:
            c.disc(*q, 4, 'fff0c0')
        text(142, 286, 352, 6)
        text(38, 286, 240, 12)
        c.circle(480, 255, 92, 4, ink)
        c.circle(480, 255, 78, 2, 'c98a24')
        for k in range(8):
            t = k * tau / 8
            c.disc(480 + 85 * sin(t), 255 + 85 * cos(t), 11, 'f0dcae')
            c.disc(480 + 85 * sin(t), 255 + 85 * cos(t), 9, '6a34a0' if k % 2 else '17736f')
            c.line([(480 + 30 * sin(t), 255 + 30 * cos(t)), (480 + 70 * sin(t), 255 + 70 * cos(t))], 2, ink)
        c.disc(480, 255, 28, 'e0a030')
        c.disc(490, 262, 22, 'f0dcae')
        text(360, 600, 132, 6)
        for a, k in [(320, 1)]:     # gutter shade
            c.mix(np.clip(1 - abs(c.x - a) / 26, 0, 1) * .55, '7a4a3a')
        return c.px
    if kind == 'leaves':    # stacked page edges
        c = Canvas(64, 128, 'e2c48e')
        g = np.random.default_rng(4).random(128).astype('f')
        c.mix((g[:, None] > .62) * np.ones((1, 64), 'f') * .55, '8f6238')
        c.mix((g[:, None] < .22) * np.ones((1, 64), 'f') * .5, 'f8e6bc')
        return c.px
    raise KeyError(kind)


def dimples(size=256, n=70):
    """Tiling hammer marks as a normal map."""
    r = np.random.default_rng(11)
    p = r.random((n, 2)) * size
    y, x = np.mgrid[0:size, 0:size].astype('f')
    best = np.full((size, size), 1e9, 'f')
    for px, py in p:
        dx, dy = abs(x - px), abs(y - py)
        best = np.minimum(best, np.minimum(dx, size - dx) ** 2 + np.minimum(dy, size - dy) ** 2)
    e = best / 60
    v = np.stack([*(.55 * (np.roll(e, 1, k) - np.roll(e, -1, k)) for k in (1, 0)), np.ones_like(e)], axis=2)
    return .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None]


def image(name, rgb, data=False):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(np.dstack([np.clip(rgb, 0, 1), np.ones((h, w), 'f')]).astype('f').ravel())
    im.pack()
    return im


# ---------------------------------------------------------------- materials

def tex_pair(tex, gain):
    """Albedo and relief map; either may be None."""
    if tex == '*hammered':
        return None, image('hammered_relief', dimples(), True)
    if tex[0] == '*':
        return image(tex[1:], picture(tex[1:])), None
    src = bpy.data.images.load(str(TEX / f'p_{tex}.png'), check_existing=True)
    w, h = src.size
    px = np.array(src.pixels[:], dtype='f').reshape(h, w, 4)[:, :, :3]
    if tex == 'plank_wood':     # indoor furniture: turn the moss between the boards into shadow
        green = np.clip((px[:, :, 1] - px[:, :, 0]) * 14 + .5, 0, 1)[:, :, None]
        px = px * (1 - green) + px * np.array([.55, .28, .30], 'f') * green
        px = px * np.array([1.12, .98, .86], 'f')
    e = px.mean(2) ** .55
    v = np.stack([*(1.8 * (np.roll(e, 1, k) - np.roll(e, -1, k)) for k in (1, 0)), np.ones_like(e)], axis=2)
    return (image(tex + '_lit', px * gain) if gain != 1 else src), image(tex + '_relief', .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None], True)


def paint():
    mats.clear()
    for name, (tex, color, metal, rough, emit, _, gain, *alpha) in PAINT.items():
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
        if alpha:
            p.inputs['Alpha'].default_value = alpha[0]
            m.surface_render_method = 'BLENDED'
        if tex:
            link = m.node_tree.links.new
            albedo, relief = tex_pair(tex, gain)
            if albedo:
                a = n.new('ShaderNodeTexImage')
                a.image = albedo
                link(a.outputs[0], p.inputs['Base Color'])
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
        uv = box_uv(m, pts, n)
    batch.append((m, [XF[-1] @ p for p in pts], uv, smooth))


def box_uv(m, pts, n):
    k = PAINT[m][5] / DENSE
    ax = max(range(3), key=lambda j: abs(n[j]))
    uv = [((p.z if ax == 0 else p.x) / k, (-p.z if ax == 1 else p.y) / k) for p in pts]
    return [(v, u) for u, v in uv] if GRAIN[0] else uv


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
    # stand the prop on y = 0 with its footprint centred
    every = [p for _, faces in parts.values() for f in faces for p in f[1]]
    lo, hi = (Vector(g(p[k] for p in every) for k in range(3)) for g in (min, max))
    shift = Vector((-(lo.x + hi.x) / 2, -lo.y, -(lo.z + hi.z) / 2))
    for pivot, faces in parts.values():
        pivot += shift
        for f in faces:
            for p in f[1]:
                p += shift
    print('SIZE', name, [round(v, 3) for v in hi - lo], 'was off by', [round(v, 3) for v in shift])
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


# ---------------------------------------------------------------- outlines and solids

def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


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


def lathe_z(m, r, h, n=6):
    """Rivet head: domed stud facing +Z."""
    plate(m, disc(0, 0, r, n), 0, h, min(h, r) * .6, back=False)


def tube(m, path, r, k=6, closed=False):
    """Round pipe along a path; r may be a list, m may name one paint per segment."""
    path = [Vector(p) for p in path]
    paints = m if isinstance(m, list) else [m] * len(path)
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
            join(paints[0], a, b, smooth=s)
        join(paints[0], rows[-1], [first[(j - shift) % k] for j in range(k)], smooth=s)
    else:
        for q, a, b in zip(paints, rows, rows[1:]):
            join(q, a, b, smooth=s)
        face(paints[0], rows[0][::-1])
        face(paints[len(rows) - 2], rows[-1])


def spline(pts, n):
    p = [Vector(v) for v in pts]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for i in range(n):
            t = i / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [p[-2]]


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


def gem(h, r, n=4, tones=(IOL, IOL2), rim=RUNE, waist=.045):
    """Bipyramid with a bright girdle."""
    top, bot = Vector((0, h / 2, 0)), Vector((0, -h / 2, 0))
    a, b = ring(-waist / 2, r, n), ring(waist / 2, r, n)
    join(rim, a, b)
    for j in range(n):
        face(tones[j % len(tones)], [b[j - 1], b[j], top])
        face(tones[(j + 1) % len(tones)], [a[j], a[j - 1], bot])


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


# ---------------------------------------------------------------- pack helpers

def grid(m, rows, uv=None, smooth=0, both=False, back=None):
    """Quads over rows of points; front side is (along a row) x (row to row)."""
    n, k = len(rows) - 1, len(rows[0]) - 1
    pick = m if callable(m) else lambda i, j: m
    uv = uv or (lambda i, j: None)
    s2 = solid() if both and smooth else 0
    for i in range(n):
        for j in range(k):
            ids = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
            pts = [rows[a][b] for a, b in ids]
            t = [uv(a, b) for a, b in ids]
            t = None if t[0] is None else t
            face(pick(i, j), pts, smooth, t)
            if both:
                face(back or pick(i, j), pts[::-1], s2, t and t[::-1])


@contextmanager
def rest(y=0):
    """Whatever is built inside is dropped until its lowest point touches y (world)."""
    start = len(batch)
    yield
    new = batch[start:]
    dy = y - min(p.y for f in new for p in f[1])
    batch[start:] = [(f[0], [p + Vector((0, dy, 0)) for p in f[1]], *f[2:]) for f in new]


def ccw(p):
    return p if area(p) > 0 else p[::-1]


def crescent(R, d=.42, k=.8, n=14, turn=0):
    """Moon outline, horns toward +Y before turning."""
    a = acos((1 + d * d - k * k) / (2 * d))
    b = atan2(sin(a), cos(a) - d)
    out = [(sin(t), cos(t)) for t in [-a - (tau - 2 * a) * i / n for i in range(n + 1)]]
    inn = [(k * sin(t), d + k * cos(t)) for t in [b + (tau - 2 * b) * i / n for i in range(1, n)]]
    c, s = cos(radians(turn)), sin(radians(turn))
    return ccw([(R * (x * c - y * s), R * (x * s + y * c)) for x, y in out + inn])


def starry(r, n=5, k=.45, turn=0):
    return [((r if i % 2 == 0 else r * k) * cos(pi / 2 + turn + i * pi / n), (r if i % 2 == 0 else r * k) * sin(pi / 2 + turn + i * pi / n)) for i in range(2 * n)]


def arcpts(x, y, r, a0, a1, n, z=0):
    return [(x + r * cos(radians(a0 + (a1 - a0) * i / n)), y + r * sin(radians(a0 + (a1 - a0) * i / n)), z) for i in range(n + 1)]


@contextmanager
def grain():
    GRAIN[0] = True
    yield
    GRAIN[0] = False


# ---------------------------------------------------------------- 1. books

def book(L, D, T, hide, trim=GOLD, deco=False, bands=3, page=LEAVES):
    """Lying flat, spine toward +Z, centred, bottom at 0."""
    b = .011
    for y in (0, T - b):
        slab(hide, rect(-L / 2, -D / 2, L / 2, D / 2), y, y + b, .003)
    with at(0, b, -.004):
        slab(page, rect(-L / 2 + .012, -D / 2 + .01, L / 2 - .012, D / 2 - .004), 0, T - 2 * b, 0, back=False)
    phi = [-pi / 2 + pi * i / 6 for i in range(7)]
    prof = lambda k: [(T / 2 + (T / 2 + k) * sin(t), D / 2 - .004 + (.022 + k) * cos(t)) for t in phi]
    p0 = prof(0)
    grid(hide, [[(-L / 2, y, z), (L / 2, y, z)] for y, z in p0], smooth=solid())
    for x in (-L / 2, L / 2):
        outward(hide, [(x, y, z) for y, z in p0], (0, T / 2, 0))
    p1 = prof(.004)
    xs = {2: (-.36, .36), 3: (-.38, 0, .38), 4: (-.4, -.2, .2, .4)}[bands]
    for k in xs:
        x, w = k * L, .008
        grid(trim, [[(x - w, y, z), (x - w, v, u), (x + w, v, u), (x + w, y, z)] for (y, z), (v, u) in zip(p0, p1)])
    if bands != 3:      # title plate
        with at(0, T / 2, D / 2 + .017):
            plate(trim, rect(-L * .13, -T * .22, L * .13, T * .22), -.004, .004, .002, back=False)
    if deco:
        e = L * .13
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = ccw([(sx * L / 2, sy * D / 2), (sx * (L / 2 - e), sy * D / 2), (sx * L / 2, sy * (D / 2 - e))])
                slab(trim, q, T - .004, T + .003, .002, back=False)
        r = min(L, D) * .25
        slab(trim, disc(0, 0, r, 14), T - .002, T + .004, .002, back=False, pockets=[(disc(0, 0, r * .84, 14), .003, hide)])
        slab(trim, crescent(r * .62, turn=-70, n=9), T, T + .005, 0, back=False)


def quill(h, lean, vane='IolitePale'):
    pts = lambda t: Vector((lean * t ** 1.7, h * t, .05 * sin(t * pi) * h))
    tube(PARCH, [pts(i / 6) for i in range(7)], [.0045, .004, .0035, .003, .0025, .002, .0008], 4)
    n = 11
    rows = []
    for i in range(n + 1):
        t = .26 + .76 * i / n
        w = h * .15 * sin(min(1, (i + .35) / 3.2) * pi / 2) * (1 - (i / n) ** 3.2) * (1 - .22 * (i % 3 == 2))
        p = pts(t)
        u = Vector((1, -.55 * lean / h * t, 0)).normalized()
        rows.append([p - u * w * .75 + Vector((0, -.012, .012)), p, p + u * w + Vector((0, -.02, .016))])
    grid(lambda i, j: IOL1 if i > n - 4 else (PLUM if j == 0 else G_PLUM), rows, both=True)


def books():
    part('Books_StackLeft')
    y = 0
    shelf = [(.37, .275, .088, WINE, 3, 3, 0), (.345, .26, .070, JADE, -5, 4, .008), (.355, .265, .094, INDIGO, 4, 3, .022),
             (.31, .235, .060, UMBER, -8, 2, .030), (.325, .245, .078, PLUM, 6, 4, .046)]
    for i, (L, D, T, hide, ry, bands, dx) in enumerate(shelf):
        with at(-.265 + dx, y, -.02, ry=ry):
            book(L, D, T, hide, deco=i == 4, bands=bands)
        y += T
    part('Books_Inkwell')
    with at(-.265, y + .003, .015):
        lathe(ONYX, [(0, .040, GOLD), (.010, .044, GOLD), (.013, .040), (.034, .046), (.050, .034), (.054, .022), (.060, .022, GOLD), (.066, .027, GOLD), (.072, .027, GOLD), (.072, .017, GOLD), (.062, .015, ONYX)], 10)
        with at(.004, .03, 0, rz=-9):
            quill(.27, .075)
    part('Books_StackRight')
    with at(.255, 0, -.015, ry=-6):
        book(.40, .30, .084, UMBER, bands=4)
    with at(.245, .084, -.01, ry=5):
        book(.375, .285, .070, INDIGO, bands=3)
    with at(.25, .154, -.105, ry=2):
        book(.30, .085, .046, WINE, bands=2)
    part('Books_LeaningTome')
    with rest():         # standing on its tail, leaning on the tall stack
        with at(.0, .2, -.045, rz=12):
            with at(rz=90):
                book(.355, .25, .062, JADE, bands=4)
    part('Books_OpenTome')
    with rest(.156):
        with at(.25, .2, .012, rx=15, ry=-4):
            open_tome(.43, .285)
    part('Books_Magnifier')
    with rest():
        with at(.12, .16, .235, rx=-24, rz=-38):
            r = .070
            tube(GOLD, [(r * cos(i * tau / 22), r * sin(i * tau / 22), 0) for i in range(22)], .0095, 6, closed=True)
            for s in (0, 180):
                with at(ry=s):
                    cap(LENS, disc(0, 0, r, 22), .003)
            lathe(BRASS, [(-.108, .010, GOLD), (-.100, .014, GOLD), (-.088, .009, GOLD), (-.072, .008)], 8)
            lathe(WOOD, [(-.225, .006), (-.222, .013, GOLD), (-.212, .014, GOLD), (-.208, .012), (-.180, .0155), (-.140, .012), (-.108, .010)], 8)
    export('clutter_book_stacks_v4')


def open_tome(W, D):
    h = [(0, .020), (.010, .040), (.035, .056), (.075, .058), (.13, .047), (W / 2 - .012, .032)]
    for s in (-1, 1):
        with at(s * .004, .004, 0, rz=s * 3):
            x0, x1 = sorted((0, s * (W / 2)))
            slab(WINE, rect(x0, -D / 2, x1, D / 2), 0, .011, .003)
            for sy in (-1, 1):
                q = ccw([(s * (W / 2 + .001), sy * (D / 2 + .001)), (s * (W / 2 - .04), sy * (D / 2 + .001)), (s * (W / 2 + .001), sy * (D / 2 - .04))])
                slab(GOLD, q, -.002, .014, .002)
        prof = h if s > 0 else [(-x, y) for x, y in h[::-1]]
        d = D / 2 - .012
        zs = (d, -d)
        u = lambda x: .5 + x / (W - .024) * 1.0
        grid(PAGES, [[(x, y, z) for x, y in prof] for z in zs], lambda i, j: (u(prof[j][0]), i), solid())
        for z in zs:
            row = [[(x, .008, z) for x, _ in prof], [(x, y, z) for x, y in prof]]
            grid(LEAVES, row if z > 0 else row[::-1])
        xo, yo = h[-1]
        outward(LEAVES, [(s * xo, .008, d), (s * xo, .008, -d), (s * xo, yo, -d), (s * xo, yo, d)], (0, .02, 0))
    # one leaf caught mid-turn
    d = D / 2 - .016
    leaf = [(.002, .03), (.012, .075), (.035, .108), (.070, .125), (.105, .122)]
    grid(PARCH, [[(x, y + .010 * (z < 0) * j / 4, z) for j, (x, y) in enumerate(leaf)] for z in (d, 0, -d)], smooth=solid(), both=True)
    ribbon = [(-.02, .050, d - .05), (-.018, .053, d - .01), (-.018, .046, d + .012), (-.02, .018, d + .020), (-.026, -.010, d + .026)]
    grid(WINE, [[(x - .009, y, z), (x + .009, y, z)] for x, y, z in ribbon[::-1]], both=True)


# ---------------------------------------------------------------- 2. bard corner

def lute():
    pear = [(.0, .004), (.012, .070), (.045, .125), (.10, .165), (.17, .182), (.25, .172), (.33, .138), (.40, .096), (.46, .060), (.52, .036)]
    ribs = 9
    rows = [[(-w * cos(pi * j / ribs), y, -w * .88 * sin(pi * j / ribs)) for j in range(ribs + 1)] for y, w in pear]
    for j in range(ribs):       # each stave its own smooth strip
        grid(DARK if j % 2 else OAK, [[r[j + 1], r[j]] for r in rows], smooth=solid())
    side = [(w + .004, y) for y, w in pear]
    outline = side + [(-x, y) for x, y in side[::-1]]
    plate(SPRUCE, outline, -.002, .010, .003, DARK, back=False, pockets=[(disc(0, .30, .048, 18), .008, ONYX, GOLD)])
    with at(0, .30, .0108):     # carved rose
        plate(GOLD, disc(0, 0, .056, 18), -.004, .002, .001, back=False, pockets=[(disc(0, 0, .046, 18), .004, ONYX)])
        for k in range(6):
            t = k * tau / 6
            bar(GOLD, .044 * cos(t), .044 * sin(t), .044 * cos(t + tau / 3), .044 * sin(t + tau / 3), .004, .0015)
        cap(GOLD, starry(.018, 6), .002)
    with at(0, 0, .0108):       # pale crescents inlaid on the belly
        for s in (-1, 1):
            with at(s * .105, .175, 0):
                cap(DARK, crescent(.024, turn=-90 * s, n=8), .0006)
    plate(DARK, rect(-.075, .095, .075, .115, .004), .008, .022, .004, back=False)
    # neck: rounded back, ebony board, brass frets
    y0, y1 = .49, .90
    wide = lambda y: .034 - .009 * (y - y0) / (y1 - y0)
    rows = [[(-wide(y) * cos(pi * j / 5), y, -.75 * wide(y) * sin(pi * j / 5)) for j in range(6)] for y in (y0, y1)]
    grid(DARK, [r[::-1] for r in rows], smooth=solid())
    plate(ONYX, [(-.034, .43), (.034, .43), (.0255, y1), (-.0255, y1)], -.002, .015, .002, back=False)
    for k in range(8):
        y = y1 - .40 * (1 - 2 ** (-(k + 1) / 7.5)) * 1.55
        bar(GOLD, -wide(y) + .002, y, wide(y) - .002, y, .0035, .0158)
    for k in range(6):
        t = (k - 2.5) / 2.5
        tube(PARCH, [(t * .050, .108, .023), (t * .019, y1, .022)], .0011, 3)
    plate(PARCH, rect(-.026, y1 - .004, .026, y1 + .006), -.01, .021, .002)
    with at(0, y1, -.004, rx=-52):
        plate(DARK, [(-.027, 0), (.027, 0), (.018, .20), (-.018, .20)], -.026, .012, .004, bback=.004)
        plate(ONYX, [(-.017, .02), (.017, .02), (.010, .17), (-.010, .17)], .010, .0135, 0, back=False)
        for k in range(6):
            s = -1 if k % 2 else 1
            with at(0, .035 + .026 * k, -.007, rz=-90 * s):
                lathe(OAK, [(.012, .004), (.046, .005), (.052, .013, GOLD), (.068, .012, OAK), (.072, .005, OAK)], 6)
        with at(0, .228, -.006):
            plate(GOLD, crescent(.034, n=10), -.007, .007, .003, bback=.003)


def horn():
    R = .125
    path, rad = [(.150, R + .004, -.030), (.075, R, -.028)], [.007, .008]
    n = 44
    for i in range(n + 1):
        t = i / n
        a = radians(90 + 900 * t)
        path.append((R * cos(a) * (1 + .05 * t), R * sin(a) * (1 + .05 * t), -.026 + .058 * t))
        rad.append(.0085 + .010 * t ** 1.5)
    path.append((.045, -R * 1.05, .034))
    rad.append(.021)
    tube([GOLD if i in (1, 12, 13, 30, 31, n + 1) else HAM for i in range(len(path) - 1)], path, rad, 7)
    with at(.165, R + .0045, -.0302, rz=90):
        lathe(GOLD, [(-.014, .013), (-.004, .012), (.016, .007)], 8)
    with at(.040, -R * 1.05, .034, rz=-84):
        lathe(HAM, [(0, .021), (.05, .027), (.10, .043), (.135, .070), (.150, .098), (.155, .104, GOLD), (.152, .098, GOLD), (.135, .062, ONYX), (.10, .030, ONYX), (.07, .001, ONYX)], 18, smooth=True)
    for a in (35, 160, 265):    # stays between the coils
        x, y = R * cos(radians(a)), R * sin(radians(a))
        with at(x, y, .003, rz=a):
            cube(GOLD, .030, .014, .052, .004)
    cord = spline([(-.12, .06, .04), (-.14, .02, .045), (-.17, -.06, .05), (-.15, -.13, .055), (-.09, -.06, .05), (-.10, .05, .045)], 3)
    tube(WINE, cord, .0055, 4)


def flute():
    lathe(OAK, [(0, .011, GOLD), (.008, .017, GOLD), (.024, .017, GOLD), (.028, .014), (.17, .0145), (.172, .0175, GOLD), (.188, .0175, GOLD), (.19, .0145),
                (.38, .013), (.382, .016, GOLD), (.396, .016, GOLD), (.398, .013), (.47, .0135), (.478, .017, GOLD), (.490, .015, GOLD)], 8)
    for y in (.215, .245, .275, .315, .345):
        with at(0, y, .0128):
            cap(ONYX, disc(0, 0, .0052, 6), .0008)
    with at(0, .06, .0128):
        cap(ONYX, rect(-.006, -.010, .006, .010), .0008)


def bard():
    sx, sz, H = .14, -.10, .47
    part('Bard_Stool')
    with at(sx, 0, sz):
        lathe(WOOD, [(H - .055, .165), (H - .045, .190), (H - .030, .195), (H - .026, .200, GOLD), (H - .014, .200, GOLD), (H - .010, .196), (H, .186)], 18)
        for k in range(8):      # carved tabs under the seat
            a = 22.5 + 45 * k
            with at(ry=a):
                with at(0, H - .085, .158, rx=6):
                    plate(DARK, [(-.045, .045), (-.030, .008), (0, -.022), (.030, .008), (.045, .045)], -.006, .012, .005, back=False)
        for a in (45, 135, 225, 315):
            with at(ry=a):
                P = [(0, H - .05, .115), (0, H - .10, .125), (0, H - .13, .131), (0, H - .16, .137), (0, .25, .152), (0, .20, .160), (0, .17, .165), (0, .14, .170), (0, .05, .184), (0, .02, .189), (0, 0, .192)]
                tube([DARK, DARK, OAK, OAK, DARK, GOLD, OAK, DARK, DARK, DARK], P, [.022, .024, .030, .022, .028, .019, .019, .028, .017, .024, .020], 7)
        c = [(.168 * sin(radians(a)), .185, .168 * cos(radians(a))) for a in (45, 135, 225, 315)]
        for p, q in [(0, 1), (1, 2), (2, 3), (3, 0)]:
            tube(DARK, [c[p], Vector(c[p]).lerp(Vector(c[q]), .5) + Vector((0, 0, 0)), c[q]], [.010, .016, .010], 6)
        lathe(WINE, [(H, .150), (H + .012, .172), (H + .026, .176), (H + .042, .150), (H + .050, .085), (H + .044, .018), (H + .046, .017, GOLD), (H + .053, .010, GOLD)], 16, smooth=True)
        for a in (20, 110, 200, 290):
            with at(ry=a):
                with at(0, H + .020, .178):
                    lathe(GOLD, [(-.052, .013), (-.018, .007), (-.012, .010), (0, .007), (.006, .002)], 6)
    part('Bard_Lute')
    with rest():
        with at(-.215, .1, .135, ry=8):
            with at(rx=-13, rz=-13):
                with at(s=1.105):
                    lute()
    part('Bard_Horn')
    with rest():
        with at(.33, .2, .20, ry=-14, rx=-16):
            horn()
    part('Bard_Flute')
    with rest(H + .044):
        with at(.06, 0, .00, ry=-24):
            with at(rz=-86):
                with at(ry=-35):
                    flute()
    export('clutter_bard_instruments_v4')


# ---------------------------------------------------------------- 3. map table

def castle(s, roof, tall):
    """A turned and whittled gaming piece."""
    with at(s=s):
        lathe(WOOD, [(0, .056), (.008, .058), (.014, .052)], 6, pi / 6)
        for x in (-.030, .030):
            for z in (-.020, .024):
                h = .058
                with at(x, 0, z):
                    lathe(OAK, [(.012, .015), (h, .013), (h + .003, .018), (h + .012, .018)], 6)
                    lathe(roof, [(h + .012, .019), (h + .046, .0005)], 6)
        block(SPRUCE, 0, .012, .002, .058, .040, .046, .003, cut=0)
        with at(0, 0, .0265):
            cap(ONYX, [(-.008, .013), (.008, .013), (.008, .028), (0, .037), (-.008, .028)], .0012)
        with at(0, 0, -.004):
            lathe(SPRUCE, [(.04, .021), (tall, .018), (tall + .004, .025), (tall + .016, .025)], 8)
            lathe(roof, [(tall + .016, .027), (tall + .070, .0005)], 8)
            tube(GOLD, [(0, tall + .060, 0), (0, tall + .096, 0)], .0018, 4)
            grid(GOLD, [[(0, tall + .078, 0), (.026, tall + .082, .004)], [(0, tall + .095, 0), (.026, tall + .091, .004)]], both=True)


def map_table():
    L, D, H = 2.0, 1.2, .84
    part('Table_Frame')
    with grain():
        slab(WOOD, rect(-L / 2, -D / 2, L / 2, D / 2, .05), H - .065, H, .012, OAK)
    slab(BRASS, rect(-L / 2 + .035, -D / 2 + .035, L / 2 - .035, D / 2 - .035, .05), H - .085, H - .064, .004)
    with grain():
        block(WOOD, 0, H - .15, 0, L - .34, .07, D - .34, .008)
    for sx in (-1, 1):
        with at(sx * .70, 0, 0, ry=90 * sx):     # end trestle, moon cut through it
            side = [(.20, .10), (.155, .22), (.15, .36), (.20, .50), (.34, .70)]
            out = ccw(side + [(-x, y) for x, y in side[::-1]])
            plate(WOOD, out, -.045, .045, .012, OAK, bback=.012, pockets=[(crescent(.092, turn=0, n=10) if False else [(x, y + .40) for x, y in crescent(.095, turn=0, n=10)], .014, IOL, GOLD)])
            block(WOOD, 0, .035, 0, .92, .075, .16, .014, OAK)
            for s in (-1, 1):
                block(BRASS, s * .40, 0, 0, .15, .045, .19, .008)
                with at(s * .47, .072, 0, ry=90 * s):
                    lathe_z(GOLD, .026, .014, 8)
    with grain():
        block(WOOD, 0, .30, 0, 1.62, .10, .055, .010, OAK)
    for sx in (-1, 1):
        with at(sx * .775, .35, 0):
            cube(BRASS, .032, .15, .026, .005)
        for sz in (-1, 1):      # corner caps
            with at(sx * (L / 2 - .058), H - .032, sz * (D / 2 - .058), ry=45 if sx * sz > 0 else -45):
                with at(0, 0, .042 * sz):
                    cube(GOLD, .10, .074, .030, .006)
    # A drawer and pull in the apron
    with at(0, H - .115, (D - .34) / 2):
        plate(OAK, rect(-.20, -.030, .20, .030, .006), 0, .012, .004, back=False)
        with at(0, 0, .012):
            lathe_z(GOLD, .014, .016, 8)

    part('Table_Map')
    # The sheet is one profile run along X: rolled at the back, flat, then over the front edge.
    W, eps = 1.46, .004
    ys = H + eps
    prof = []
    for i in range(12):         # roll, from the inside out
        a = radians(-440 + 40 * i)
        r = .019 + .0016 * i
        prof.append((-.43 + r * sin(-a) * -1, ys + .036 - r * cos(a)))
    prof += [(-.425, ys), (-.30, ys + .002), (-.10, ys), (.10, ys), (.30, ys), (.44, ys), (.585, ys), (.604, ys - .006), (.612, ys - .022), (.614, ys - .10), (.617, ys - .19), (.632, ys - .225), (.652, ys - .232)]
    prof = prof[::-1]           # front hem first, so V climbs with the map
    lens = [0]
    for a, b in zip(prof, prof[1:]):
        lens.append(lens[-1] + sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2))
    n = 10
    def pt(i, j):
        z, y = prof[i]
        x = -W / 2 + W * j / n
        if y < H - .03:
            z += .010 * sin(j * 1.9) * (H - y) / .2
        return (x, y, z)
    rows = [[pt(i, j) for j in range(n + 1)] for i in range(len(prof))]
    grid(MAP, rows, lambda i, j: (j / n, lens[i] / lens[-1]), solid(), both=True, back=PARCH)

    part('Table_GlowWeights')
    for k, (x, z, tones) in enumerate([(-.64, .46, CYAN), (.64, .46, VIOLET), (-.62, -.33, VIOLET), (.62, -.33, CYAN)]):
        with at(x, ys, z, ry=40 * k):
            lathe(BRASS, [(0, .054), (.012, .056, GOLD), (.018, .048), (.026, .036), (.034, .040, GOLD), (.040, .034, GOLD)], 8)
            with at(0, .036, 0):
                spire(.135, .030, 6, .36, tones, y0=-.004)
            for a in (40, 200):
                with at(ry=a):
                    with at(0, .034, .020, rx=24):
                        spire(.070, .015, 5, .4, tones, y0=-.004)
    part('Table_Tools')
    with at(.30, ys, .16, ry=28):       # dividers walking across the basin
        top = Vector((0, .195, 0))
        for s in (-1, 1):
            foot = Vector((s * .080, .001, 0))
            tube([GOLD, HAM, HAM, GOLD, EDGE], [top.lerp(foot, t) + Vector((s * .012 * sin(t * pi), 0, 0)) for t in (0, .12, .40, .66, .72, 1)], [.009, .010, .008, .009, .005, .0008], 6)
        tube(GOLD, arcpts(0, .195, .105, 247, 293, 5), .003, 4)
        for s in (0, 180):
            with at(0, .195, 0, ry=s):
                with at(0, 0, .004):
                    lathe_z(GOLD, .021, .012, 10)
        lathe(GOLD, [(.212, .006), (.220, .009), (.230, .004), (.238, .001)], 6)
    for x, z, s, roof, tall, ry in [(-.33, .02, 1.12, WINE, .085, 14), (.05, -.12, 1.0, INDIGO, .070, -12), (.40, -.10, .92, PLUM, .062, 25)]:
        with at(x, ys, z, ry=ry):
            castle(s, roof, tall)
    export('clutter_map_table_v4')


# ---------------------------------------------------------------- 4. tea service

def steam(h, w, phase=0):
    n = 9
    def c(t):
        return Vector((w * 1.1 * sin(t * 5.2 + phase) * (.3 + t), h * t, w * .6 * cos(t * 4 + phase)))
    path = [c(i / n) for i in range(n + 1)]
    tube(STEAM, path, [w * (.12 + .60 * sin(pi * min(1, (i + .4) / n)) ** 1.0 * (1 - .45 * i / n)) if i < n else .0006 for i in range(n + 1)], 6)


def mug(glaze, ry):
    with at(ry=ry):
        lathe(glaze, [(0, .027), (.004, .032), (.012, .036), (.045, .041), (.070, .040), (.074, .041, GOLD), (.079, .040, GOLD), (.079, .035, GOLD), (.066, .0345), (.064, .0345), (.064, .0005, TEA)], 12, smooth=True)
        lathe(GOLD, [(.012, .0355), (.013, .0385), (.018, .0385), (.019, .0365)], 12)
        tube(glaze, [(.036, .060, 0), (.056, .062, 0), (.067, .048, 0), (.060, .030, 0), (.036, .022, 0)], [.006, .0062, .0062, .0062, .006], 6)
        with at(0, .042, .0385, rx=-3):
            plate(GOLD, starry(.013, 5), 0, .0032, .001, back=False)


def croissant(ry, s=1):
    with at(ry=ry, s=s):
        n = 9
        path, rad = [], []
        for i in range(n + 1):
            t = i / n
            a = radians(200 - 220 * t)
            path.append((.036 * cos(a), .018, -.036 * sin(a)))
            rad.append(max(.003, .0225 * sin(pi * (t * .94 + .03)) ** .75 * (1.10 if i % 2 else .86)))
        tube([CRUST if i % 2 else CRUST2 for i in range(n)], path, rad, 7)


def tea():
    part('Tea_Tray')
    ell = lambda a, b, n=28: [(a * cos(i * tau / n), b * sin(i * tau / n)) for i in range(n)]
    with grain():
        slab(WOOD, ell(.375, .255), .008, .032, .005, GOLD, pockets=[(ell(.352, .232), .013, WOOD, OAK)])
    for a in (35, 145, 215, 325):
        with at(.31 * cos(radians(a)), 0, .20 * sin(radians(a))):
            lathe(GOLD, [(0, .010), (.006, .015), (.012, .010)], 6)
    for s in (-1, 1):
        P = spline([(s * .345, .026, -.085), (s * .385, .050, -.070), (s * .416, .058, 0), (s * .385, .050, .070), (s * .345, .026, .085)], 2)
        tube(GOLD, P, .0085, 6)
    y = .019
    part('Tea_Pot')
    with at(-.035, y, -.075):
        lathe(G_IND, [(0, .070, GOLD), (.010, .074, GOLD), (.016, .066, GOLD), (.030, .092), (.060, .118), (.100, .130), (.140, .124), (.175, .100), (.196, .074), (.200, .070)], 20, smooth=True)
        lathe(GOLD, [(.196, .074), (.200, .080), (.208, .080), (.212, .070)], 20)
        lathe(G_IND, [(.210, .070), (.226, .062), (.244, .040), (.252, .016), (.256, .012, GOLD), (.262, .018, GOLD), (.270, .010, GOLD)], 16, smooth=True)
        lathe(GOLD, [(.0985, .1290), (.0995, .1325), (.1045, .1325), (.1055, .1290)], 20)
        with at(0, .299, 0):
            plate(GOLD, crescent(.032, turn=-35, n=12), -.007, .007, .003, bback=.003)
        S = spline([(.105, .070, 0), (.150, .085, 0), (.176, .130, 0), (.190, .180, 0), (.222, .208, 0)], 2)
        tube(GOLD, S, [.030, .027, .024, .021, .0185, .016, .014, .0135, .015], 8)
        with at(.2215, .2075, 0, rz=-49):
            cap_y = [(0, .0135), (.004, .0165), (.006, .010)]
            lathe(GOLD, [*cap_y, (.002, .001, ONYX)], 8)
        P = spline([(-.090, .172, 0), (-.150, .196, 0), (-.196, .160, 0), (-.186, .098, 0), (-.112, .064, 0)], 3)
        tube(GOLD, P, [.009 + .003 * sin(pi * i / (len(P) - 1)) for i in range(len(P))], 6)
        for a, h, r, k in [(0, .145, .036, 'm'), (-38, .150, .016, 's'), (36, .148, .018, 's'), (-22, .068, .014, 's'), (20, .070, .012, 's'), (62, .078, .014, 's'), (-64, .080, .013, 's')]:
            with at(ry=a):
                R, lean = (.1215, -28) if h > .12 else (.1215, 22)
                with at(0, h, R, rx=lean):
                    plate(GOLD, crescent(r, turn=-60, n=10) if k == 'm' else starry(r, 4, .36), -.012, .0045, .0012, back=False)
    part('Tea_Mugs')
    seats = [(-.232, .100, G_JADE, 200), (-.085, .160, G_PLUM, 215), (.075, .150, G_IND, -20)]
    for x, z, g, ry in seats:
        with at(x, y, z):
            mug(g, ry)
    part('Tea_Honey')
    with at(-.285, y, -.040):
        lathe(HONEY, [(0, .034, BRASS), (.006, .040, BRASS), (.016, .046), (.026, .041, BRASS), (.038, .050), (.050, .044, BRASS), (.062, .049), (.074, .040, BRASS), (.086, .038), (.090, .043, G_CREAM), (.098, .043, G_CREAM), (.098, .034, G_CREAM), (.090, .032, HONEY)], 12)
        with at(.006, .085, 0, rz=-20, rx=-8):
            tube(OAK, [(0, 0, 0), (0, .100, 0)], [.004, .005], 5)
            lathe(OAK, [(.100, .006), (.106, .010), (.114, .006), (.118, .001)], 6)
        drip = spline([(.026, .101, .030), (.034, .098, .035), (.036, .080, .036), (.036, .062, .040)], 2)
        tube(HONEY, drip, [.005, .007, .007, .006, .006, .0065, .009][:len(drip)], 5)
    part('Tea_Plate')
    with at(.235, y, -.010):
        lathe(G_CREAM, [(0, .050), (.004, .056), (.012, .085), (.020, .102), (.023, .104, GOLD), (.0245, .100, GOLD), (.014, .080), (.008, .054)], 20, smooth=True)
        for x, z, ry, lift in [(-.040, .024, 20, 0), (.042, .030, 130, 0), (.004, -.042, 255, 0)]:
            with rest(y + .009):
                with at(x, 0, z):
                    croissant(ry, 1.12)
        with rest(y + .043):
            with at(.004, 0, .004, rx=8):
                croissant(-20, 1.12)
    part('Tea_Steam')
    for i, (x, z, g, ry) in enumerate(seats):
        with at(x, y + .068, z):
            steam([.17, .19, .16][i], .017, i * 1.7)
    with at(.196, y + .222, -.075):
        steam(.255, .019, .8)
    export('clutter_tea_service_v4')


# ---------------------------------------------------------------- 5. crystal scales

def pan(x, y, drop):
    """Dish on three chains; (x, y) is the hook."""
    with at(x, y, 0):
        tube(GOLD, [(.012 * cos(t), .012 * sin(t) - .010, 0) for t in [i * tau / 8 for i in range(8)]], .003, 4, closed=True)
        lathe(GOLD, [(-.040, .003), (-.034, .012), (-.026, .010), (-.020, .004)], 6)
        for k in range(3):
            a = radians(60 + 120 * k)
            p, q = Vector((.006 * sin(a), -.032, .006 * cos(a))), Vector((.106 * sin(a), -drop, .106 * cos(a)))
            tube(GOLD, [p, q], .0024, 4)
            for t in (.25, .5, .75):
                with at(*p.lerp(q, t)):
                    gem(.016, .0062, 4, (GOLD, BRASS), GOLD, .003)
        with at(0, -drop, 0):
            lathe(HAM, [(-.044, .012, GOLD), (-.040, .024, GOLD), (-.036, .046), (-.022, .084), (-.004, .110), (.002, .115, GOLD), (.006, .113, GOLD), (.004, .107, GOLD), (-.014, .080), (-.027, .044), (-.030, .001)], 18, smooth=True)


def weight(r, h):
    lathe(BRASS, [(0, r * .94), (h * .05, r, GOLD), (h * .58, r, BRASS), (h * .64, r * .86, GOLD), (h * .68, r * .30, GOLD), (h * .76, r * .26, GOLD), (h * .86, r * .46, GOLD), (h, r * .24, GOLD)], 10)


def scales():
    w, d, y0 = .37, .23, .022
    part('Scales_Drawers')
    for sx in (-1, 1):
        for sz in (-1, 1):
            with at(sx * (w / 2 - .022), 0, sz * (d / 2 - .022)):
                lathe(GOLD, [(0, .012), (.008, .020), (.016, .018), (.024, .010)], 8)
    with grain():
        block(WOOD, 0, y0, 0, w, .018, d, .005, OAK, cut=0)
        block(WOOD, 0, y0 + .018, 0, w - .026, .112, d - .026, .003, cut=0)
        block(WOOD, 0, y0 + .130, 0, w, .020, d, .006, OAK, cut=0)
    zf = d / 2 - .013
    for s in (0, 180):
        with at(ry=s):
            for x0, x1, a, b in [(-.165, -.006, .078, .124), (.006, .165, .078, .124), (-.165, .165, .024, .070)]:
                with at(0, y0, zf):
                    plate(OAK, rect(x0, a, x1, b), -.002, .009, .003, DARK, back=False, pockets=[(rect(x0 + .009, a + .009, x1 - .009, b - .009), .003, WOOD, DARK)])
                    for k in ([.5] if x1 - x0 < .2 else [.25, .75]):
                        with at(x0 + (x1 - x0) * k, (a + b) / 2, .005):
                            lathe_z(GOLD, .0095, .014, 8)
    for sx in (-1, 1):
        with at(sx * zf, y0 + .074, 0, ry=90 * sx) if False else at(sx * (w / 2 - .013), y0 + .074, 0, ry=90 * sx):
            plate(OAK, rect(-.085, -.045, .085, .045, .012), -.002, .007, .003, DARK, back=False)
            with at(0, 0, .007):
                plate(GOLD, crescent(.026, turn=0, n=10), -.002, .003, .001, back=False)
    base = y0 + .150
    part('Scales_Column')
    top = .625
    lathe(GOLD, [(base, .062), (base + .010, .064), (base + .016, .054), (base + .028, .034, HAM), (base + .046, .022, HAM), (base + .056, .026, GOLD), (base + .066, .018, GOLD),
                 (base + .13, .024, HAM), (base + .22, .015, HAM), (base + .232, .024, GOLD), (base + .244, .024, GOLD), (base + .256, .014, GOLD), (base + .36, .012, HAM), (top - .05, .018, GOLD), (top - .036, .011, GOLD)], 10)
    for s in (0, 180):          # fork that carries the beam
        with at(0, 0, 0, ry=s):
            plate(GOLD, ccw([(-.012, top - .055), (.012, top - .055), (.019, top), (.010, top + .024), (-.010, top + .024), (-.019, top)]), .017, .025, .003, bback=.002)
            with at(0, top, .025):
                lathe_z(IOL, .009, .007, 8)
            arc = [(-.010, top - .115, .028), (.010, top - .115, .028)]
    for s in (-1, 1):           # scrolled brackets up the post
        P = spline([(s * .014, base + .245, 0), (s * .050, base + .275, 0), (s * .062, base + .325, 0), (s * .036, base + .345, 0), (s * .030, base + .315, 0), (s * .044, base + .306, 0)], 2)
        tube(GOLD, P, [.0065] * (len(P) - 1) + [.003], 5)
    lathe(GOLD, [(top + .020, .010), (top + .028, .020), (top + .036, .008), (top + .042, .012), (top + .050, .006)], 8)
    with at(0, top + .084, 0):
        plate(GOLD, crescent(.038, n=14), -.007, .007, .003, bback=.003)
        with at(0, .016, 0):
            gem(.034, .012, 6, VIOLET, IOL, .003)

    tilt = 5.5
    arm = .305
    part('Scales_Beam', (0, top, 0))
    with at(0, top, 0, rz=tilt):
        half = [(0, -.020), (.05, -.017), (.13, -.004), (.22, -.004), (.285, -.009), (.305, .002)]
        up = [(.298, .013), (.22, .010), (.13, .014), (.06, .026), (.025, .030)]
        right = half + up
        out = right + [(-x, y) for x, y in right[::-1] if x > 0]
        plate(GOLD, ccw(out), -.009, .009, .003, bback=.003)
        for s in (-1, 1):
            P = spline([(s * .06, -.014, 0), (s * .10, -.040, 0), (s * .150, -.036, 0), (s * .158, -.014, 0), (s * .138, -.016, 0)], 2)
            tube(BRASS, P, [.005] * (len(P) - 1) + [.0025], 5)
            with at(s * arm, -.006, 0):
                lathe(GOLD, [(-.012, .004), (-.006, .010), (.010, .010), (.022, .004), (.034, .001)], 6)
        for s in (0, 180):
            with at(ry=s):
                with at(0, 0, .009):
                    plate(EDGE, [(-.007, -.016), (0, -.125), (.007, -.016)][::1] if area([(-.007, -.016), (0, -.125), (.007, -.016)]) > 0 else [(.007, -.016), (0, -.125), (-.007, -.016)], .010, .015, .001)
    ends = []
    for s in (-1, 1):
        a = radians(tilt)
        ends.append((s * arm * cos(a) + .010 * sin(a), top + s * arm * sin(a) - .010))
    drop = .270
    (lx, ly), (rx_, ry_) = ends
    part('Scales_PanLeft', (lx, ly, 0))
    pan(lx, ly, drop)
    part('Scales_GlowShards', (lx, ly - drop, 0))
    with at(lx, ly - drop - .024, 0):
        for a, r, h, w_, lean in [(0, .000, .175, .029, 3), (50, .036, .115, .022, 20), (170, .036, .125, .023, 17), (285, .038, .098, .021, 24), (110, .052, .062, .016, 34), (235, .048, .070, .017, 30)]:
            with at(ry=a):
                with at(0, 0, r, rx=lean):
                    spire(h, w_, 6, .36, VIOLET, y0=-.004, turn=a)
    part('Scales_PanRight', (rx_, ry_, 0))
    pan(rx_, ry_, drop)
    with at(rx_, ry_ - drop - .029, 0):
        for x, z, r, h in [(-.034, -.012, .031, .088), (.034, -.016, .025, .068), (.004, .040, .020, .052)]:
            with at(x, 0, z):
                weight(r, h)
    part('Scales_Spares')
    for x, z, r, h in [(.105, .055, .021, .054), (.150, .070, .015, .038)]:
        with at(x, base, z):
            weight(r, h)
    with rest(base):
        with at(-.110, base, .070, ry=30, rz=80):
            spire(.060, .013, 5, .4, VIOLET)
    export('clutter_crystal_scales_v4')


# ---------------------------------------------------------------- 6. arcane hourglass

def twist(m, y0, y1, r, turns, levels=9, n=4):
    rows = [ring(y0 + (y1 - y0) * i / levels, r, n, turns * tau * i / levels) for i in range(levels + 1)]
    for a, b in zip(rows, rows[1:]):
        join(m, a, b)


def lancet(w, h, n=5):
    """Pointed arch outline, foot at y = 0."""
    s = h - w * .85
    R = w * 1.0
    right = [(w / 2, 0), (w / 2, s)]
    e = acos(.5)
    for i in range(1, n):
        t = e * i / n
        right.append((-w / 2 + R * cos(t), s + R * sin(t)))
    apex = [(0, s + R * sin(e))]
    return right + apex + [(-x, y) for x, y in right[::-1]]


def hourglass():
    t6 = pi / 6
    part('Hourglass_Base')
    lathe(TRIM, [(0, .312), (.012, .325), (.042, .325), (.056, .305)], 6, t6)
    lathe(OBS, [(.056, .288), (.068, .280), (.168, .268)], 6, t6)
    lathe(GOLD, [(.054, .291), (.060, .294), (.068, .286)], 6, t6)
    lathe(HAM, [(.166, .272), (.172, .288, GOLD), (.186, .288), (.196, .270, GOLD), (.200, .262, GOLD)], 6, t6)
    lathe(OBS, [(.200, .255), (.208, .250)], 6, t6)
    for k in range(6):
        with at(ry=60 * k):
            with at(0, .072, .2435, rx=-6):
                for x in (-.082, 0, .082):
                    with at(x, 0, 0):
                        a = lancet(.066, .088, 3)
                        plate(GOLD, a, -.012, .008, .003, BRASS, back=False, pockets=[([(u * .72, v * .84 + .005) for u, v in a], .008, RUNE if x == 0 else IOL2, ONYX)])
        with at(ry=30 + 60 * k):        # buttress knuckles on the corners
            with at(0, 0, .285):
                lathe(GOLD, [(.054, .016), (.064, .020), (.080, .011), (.150, .010), (.162, .018), (.170, .018)], 5)

    top = .930
    part('Hourglass_Pillars')
    for k in range(3):
        with at(ry=60 + 120 * k):
            with at(0, 0, .212):
                lathe(GOLD, [(.206, .040), (.218, .040), (.230, .026), (.240, .032), (.250, .022)], 8)
                twist(ONYX, .245, top - .085, .026, .9, 10)
                twist(GOLD, .245, top - .085, .0175, .9, 10, 4) if False else None
                for h in (.40, .565, .73):
                    lathe(GOLD, [(h - .016, .024), (h - .008, .033), (h + .008, .033), (h + .016, .024)], 8)
                lathe(GOLD, [(top - .095, .022), (top - .085, .032), (top - .073, .026), (top - .050, .030), (top - .028, .044), (top - .010, .044)], 8)
                with at(0, .565, .031):
                    gem(.030, .010, 4, CYAN, RUNE, .003)
        # pointed tracery between this pillar and the next, following the rim
        a0, a1 = 60 + 120 * k, 180 + 120 * k
        def rim(t, y, r=.216):
            a = radians(a0 + (a1 - a0) * t)
            return (r * sin(a), y, r * cos(a))
        n = 6
        L = [rim(.07 + .43 * i / n, top - .115 + .098 * sin(pi / 2 * (i / n) ** .8)) for i in range(n + 1)]
        R = [rim(.93 - .43 * i / n, top - .115 + .098 * sin(pi / 2 * (i / n) ** .8)) for i in range(n + 1)]
        tube(GOLD, L, .0085, 5)
        tube(GOLD, R, .0085, 5)
        with at(ry=a0 + 60):
            with at(0, top - .058, .212):
                gem(.052, .013, 4, VIOLET, IOL, .003)

    part('Hourglass_Crown')
    lathe(HAM, [(top - .012, .262, GOLD), (top, .272, GOLD), (top + .010, .286), (top + .024, .286, GOLD), (top + .032, .270, GOLD)], 6, t6)
    lathe(OBS, [(top + .030, .262), (top + .062, .235), (top + .074, .150), (top + .078, .120)], 6, t6)
    lathe(GOLD, [(top + .074, .128), (top + .082, .130), (top + .092, .112), (top + .100, .060), (top + .116, .034), (top + .124, .040), (top + .132, .022)], 6, t6)
    for k in range(3):
        with at(ry=60 + 120 * k):
            with at(0, 0, .212):
                lathe(ONYX, [(top + .024, .034, GOLD), (top + .036, .030, GOLD), (top + .044, .022), (top + .078, .018), (top + .084, .027, GOLD), (top + .092, .025, GOLD), (top + .150, .001, GOLD)], 6)
        with at(ry=120 * k):
            with at(0, top + .017, .247):
                plate(GOLD, disc(0, 0, .021, 8), -.004, .006, .002, back=False, pockets=[(disc(0, 0, .014, 8), .003, RUNE)])
    with at(0, top + .172, 0):
        plate(GOLD, crescent(.044, n=14), -.009, .009, .004, bback=.004)
        with at(0, .014, 0):
            gem(.036, .013, 6, CYAN, RUNE, .003)

    # bulbs: radius of the glass by height, mirrored about the neck
    mid = .567
    bulb = [(.000, .017), (.018, .020), (.045, .044), (.085, .088), (.135, .126), (.190, .148), (.245, .150), (.290, .132), (.322, .100), (.340, .070)]
    def R(y):
        d = abs(y - mid)
        for (a, r), (b, s) in zip(bulb, bulb[1:]):
            if d <= b:
                return r + (s - r) * (d - a) / (b - a)
        return bulb[-1][1]
    part('Hourglass_GlowSand')
    f = .93
    lo = [mid - .338, mid - .322, mid - .290, mid - .245, mid - .205]
    prof = [(y, R(y) * f) for y in lo]
    e = lo[-1]
    prof += [(e + .012, R(e) * .80), (e + .045, R(e) * .50), (e + .078, R(e) * .20, RUNE), (e + .090, .004, RUNE)]
    lathe(SAND, prof, 16, smooth=False)
    hi = [mid + .004, mid + .018, mid + .045, mid + .085, mid + .135, mid + .165]
    s = hi[-1]
    prof = [(y, R(y) * f) for y in hi] + [(s + .004, R(s) * .74, RUNE), (s - .022, R(s) * .40, RUNE), (s - .048, .004, RUNE)]
    lathe(SAND, prof, 16)
    tube(RUNE, [(0, mid + .01, 0), (0, e + .08, 0)], .0055, 5)
    for i in range(9):          # motes adrift in the bulbs
        a, r = i * 2.4, .035 + .055 * rng.random()
        y = mid + (.205 + .085 * rng.random() if i % 2 else -.10 - .05 * rng.random())
        with at(r * sin(a) * (1 if i % 2 else .8), y, r * cos(a) * (1 if i % 2 else .8)):
            gem(.018, .006, 4, CYAN, RUNE, .002)
    part('Hourglass_Glass')
    ys = [mid - d for d, _ in bulb[::-1]] + [mid + d for d, _ in bulb[1:]]
    sm = solid()
    rows = [ring(y, R(y), 18) for y in ys]
    for a, b in zip(rows, rows[1:]):
        join(GLASS, a, b, smooth=sm)
    part('Hourglass_Collars')
    lathe(GOLD, [(.206, .092), (.224, .092), (.234, .076)], 12)
    lathe(GOLD, [(top - .036, .076), (top - .026, .092), (top - .008, .092)], 12)
    tube(GOLD, [(.025 * sin(i * tau / 12), mid, .025 * cos(i * tau / 12)) for i in range(12)], .0075, 6, closed=True)
    export('clutter_arcane_hourglass_v4')


ALL = {'clutter_book_stacks_v4': books, 'clutter_bard_instruments_v4': bard, 'clutter_map_table_v4': map_table,
       'clutter_tea_service_v4': tea, 'clutter_crystal_scales_v4': scales, 'clutter_arcane_hourglass_v4': hourglass}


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
    sc.cycles.device = 'GPU' if any(d.use for d in prefs.devices) else 'CPU'
    print('CYCLES on', sc.cycles.device, [d.name for d in prefs.devices if d.use])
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


def place(stem, x, z, yaw, y=0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, y, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE = (1, .62, .33), (.22, .62, 1), (.62, .36, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def riser(x, z, w, h, d):
    """Display step for the back row, in the backdrop's own colour."""
    me = bpy.data.meshes.new('Riser')
    v = [bc((x + a * w / 2, y, z + b * d / 2)) for y in (0, h) for a, b in [(-1, 1), (1, 1), (1, -1), (-1, -1)]]
    me.from_pydata(v, [], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)])
    m = bpy.data.materials.new('Riser')
    m.use_nodes = True
    p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.085, .066, .19, 1)
    p.inputs['Roughness'].default_value = .5
    me.materials.append(m)
    o = bpy.data.objects.new('Riser', me)
    bpy.context.collection.objects.link(o)
    b = o.modifiers.new('Bevel', 'BEVEL')
    b.width = .02
    b.segments = 2


def sheet():
    """Two tiers, all at one scale: floor pieces on the step, tabletop pieces in front."""
    sc = studio(1600, 900, 16)
    H = .80
    riser(0, -1.15, 5.3, H, 1.7)
    for stem, x, y, z, yaw in [('clutter_bard_instruments_v4', -1.62, H, -.95, 10), ('clutter_map_table_v4', .12, H, -1.12, 0), ('clutter_arcane_hourglass_v4', 1.72, H, -.95, -8),
                               ('clutter_book_stacks_v4', -1.32, 0, .42, 8), ('clutter_tea_service_v4', 0, 0, .55, 0), ('clutter_crystal_scales_v4', 1.30, 0, .42, -8)]:
        place(stem, x, z, yaw, y)
    lamp((-4.2, 5.2, 5.2), (0, .8, -.4), 430, WARM, 2.0)
    lamp((4.5, 3.2, 5.5), (.4, .7, -.3), 170, (.72, .66, 1), 3)
    lamp((4.6, 4.2, -3.2), (.4, 1.0, -.5), 420, ICE, 1.6)
    lamp((-4.8, 4.0, -3.2), (-.6, 1.0, -.5), 320, MAUVE, 1.6)
    camera(sc, (0, 3.05, 7.4), (0, .84, -.35), 51)
    shoot(sc, SHEET)


def flag_backs():
    """Review plates only: anything Godot would cull shows up magenta."""
    for m in bpy.data.materials:
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) if nt else None
        if not out or m.name.startswith(('Backdrop', 'Steam', 'Lens', 'HourGlass')):
            continue
        src = out.inputs[0].links[0].from_socket
        mix, geo, em = (nt.nodes.new('ShaderNode' + k) for k in ('MixShader', 'NewGeometry', 'Emission'))
        em.inputs[0].default_value = (1, 0, .5, 1)
        em.inputs[1].default_value = 6
        nt.links.new(geo.outputs['Backfacing'], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])


def closeups(folder):
    for stem, (d, y, eye) in {'clutter_book_stacks_v4': (2.1, .32, .75), 'clutter_bard_instruments_v4': (2.9, .55, .7), 'clutter_map_table_v4': (4.6, .55, 1.9),
                              'clutter_tea_service_v4': (1.9, .22, .8), 'clutter_crystal_scales_v4': (2.0, .37, .45), 'clutter_arcane_hourglass_v4': (2.7, .56, .7)}.items():
        if ONLY and stem not in ONLY:
            continue
        sc = studio(1500, 800, 16)
        off = d * .245
        place(stem, -off, 0, 8)
        place(stem, off, 0, 180 + 35)
        flag_backs()
        k = (d / 2.6) ** 2
        lamp((-2 * d / 2.6, y + 2 * d / 2.6, 2.2 * d / 2.6), (0, y, 0), 95 * k, WARM, .8)
        lamp((2.4 * d / 2.6, y + 1, 2.4 * d / 2.6), (0, y, 0), 40 * k, (.72, .66, 1), 1.4)
        lamp((1.6 * d / 2.6, y + 2 * d / 2.6, -1.8 * d / 2.6), (0, y, 0), 85 * k, ICE, .8)
        camera(sc, (0, y + eye, d), (0, y, 0), 34)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    close = [w[6:] for w in words if w.startswith('close=')]
    ONLY = ['clutter_%s_v4' % w for w in words if 'clutter_%s_v4' % w in ALL]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for name, make in ALL.items():
                rng.seed(name)
                DENSE = {'clutter_map_table_v4': .75}.get(name, 1.5)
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
