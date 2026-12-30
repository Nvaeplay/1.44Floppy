"""Subterranean cavern & dungeon props (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_cavern_pack.py -- [build] [sheet] [close=DIR] [names...]

With no words after `--` it builds everything and renders the sheet. `close=DIR` saves one
review plate per prop. Names (arch, cart, cage, bridge, spire, hoard) limit build and close-ups.
All coordinates are Godot metres, Y up, front facing +Z; only the final mesh conversion
changes axes. Every primitive is a closed solid, so normals are recalculated, never guessed.
"""
import bpy, bmesh, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, radians, sqrt, exp
from mathutils import Matrix, Vector, noise
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/cavern'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_11_cavern.png'
BUDGET = (700, 4500)

# name: texture, tint, metal, rough, emission, metres per tile
PAINT = {
    'Porphyry':     ('amethyst_stone', 'ffffff', 0, .80, 0, 1.7),
    'PorphyryDeep': ('amethyst_stone', '9a8fb8', 0, .88, 0, 1.3),
    'Cornice':      ('trim_stone', 'ffffff', 0, .66, 0, 1.5),
    'Walnut':       ('plank_wood', 'ffffff', 0, .68, 0, 1.5),
    'Wrought':      (None, '343e52', .70, .38, 0, 1),
    'WroughtEdge':  (None, '6d7896', .72, .32, 0, 1),
    'Orichalcum':   (None, 'ffb335', .68, .30, .22, 1),
    'OldGold':      (None, 'b06a20', .62, .42, .10, 1),
    'HoardCoins':   ('@coins', 'ffffff', .60, .36, .12, .62),
    'Onyx':         (None, '1d1533', .15, .36, 0, 1),
    'Hemp':         (None, 'b98a55', 0, .92, 0, 1),
    'Aetherite':    ('@cyan', 'ffffff', .05, .16, 1.15, 1),
    'Amethyst':     ('@violet', 'ffffff', .05, .16, 1.10, 1),
    'Runelight':    (None, '43e6ff', .12, .25, 2.4, 1),
    'WispCore':     (None, 'b8fbff', 0, .30, 3.2, 1),
    'Ember':        (None, 'ff9a2e', 0, .32, 3.6, 1),
    'GlowMoss':     ('@moss', 'ffffff', 0, .90, .75, .42),
    'SporePod':     (None, '7dffb0', 0, .30, 2.3, 1),
    'PodStem':      (None, '2f8f6a', 0, .70, .25, 1),
    'Ruby':         (None, 'd8204a', .10, .14, .45, 1),
}
STONE, DEEP, TRIM, WOOD, IRON, EDGE, GOLD, BRASS, COINS, ONYX, ROPE, CYAN, VIOLET, RUNE, WISP, EMBER, MOSS, POD, STEM, RUBY = PAINT
# Clean board strips inside p_plank_wood, as u ranges
STRIPS = [(.02, .15), (.18, .32), (.35, .48), (.51, .65), (.68, .82), (.85, .98)]

rng = random.Random(1440)
R = rng.uniform
mats, parts, counts, over = {}, {}, {}, []
XF = [Matrix.Identity(4)]
UP = Vector((0, 1, 0))
_solid = 0


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- textures

def image(name, rgb, data=False):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), dtype='f')
    px[:, :, :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.pack()
    return im


def relief(name, height, gain):
    v = np.stack([*(gain * (np.roll(height, 1, k) - np.roll(height, -1, k)) for k in (1, 0)), np.ones_like(height)], axis=2)
    return image(name, .5 + .5 * v / np.linalg.norm(v, axis=2)[:, :, None], True)


def ramp(t, stops):
    xs = [s[0] for s in stops]
    cs = np.array([[v / 255 for v in bytes.fromhex(s[1])] for s in stops])
    return np.stack([np.interp(t, xs, cs[:, k]) for k in range(3)], axis=-1)


def crystal_tex(name, stops):
    """One facet: deep root, bright tip, lit edges and a couple of inner cleavage planes."""
    h, w = 128, 64
    v, u = np.mgrid[0:h, 0:w]
    u, v = (u + .5) / w, (v + .5) / h
    t = v * .86 + .05
    t += np.where((u * .9 + v * 2.3) % 1 < .42, .09, -.03) + np.where((1.4 * v - u * 1.1) % 1 < .22, .08, 0)
    t += .40 * np.exp(-(np.minimum(u, 1 - u) / .055) ** 2)
    return image(name, ramp(np.clip(t, 0, 1), stops))


def moss_tex():
    n = 128
    r = np.random.default_rng(7)
    y, x = np.mgrid[0:n, 0:n]
    h = np.zeros((n, n))
    for _ in range(420):
        cx, cy, s, a = r.uniform(0, n), r.uniform(0, n), r.uniform(2.5, 6), r.uniform(.3, 1)
        dx, dy = (x - cx + n / 2) % n - n / 2, (y - cy + n / 2) % n - n / 2
        h = np.maximum(h, a * np.exp(-(dx * dx + dy * dy) / s ** 2))
    return image('glow_moss', ramp(h, [(0, '06281f'), (.45, '0f6b46'), (.8, '25c878'), (1, '9dffc4')]))


def coin_tex():
    """Tileable carpet of overlapping coins, and its relief."""
    n = 256
    r = np.random.default_rng(3)
    y, x = np.mgrid[0:n, 0:n]
    tone = np.full((n, n), .12)
    height = np.zeros((n, n))
    for i in range(360):
        cx, cy, rad = r.uniform(0, n), r.uniform(0, n), r.uniform(15, 20)
        sq, a = r.uniform(.55, 1), r.uniform(0, pi)
        dx, dy = (x - cx + n / 2) % n - n / 2, (y - cy + n / 2) % n - n / 2
        p, q = dx * cos(a) + dy * sin(a), (dy * cos(a) - dx * sin(a)) / sq
        d = np.sqrt(p * p + q * q) / rad
        shadow = (d >= 1) & (d < 1.22)
        tone[shadow] *= .55
        on = d < 1
        lit = .56 + .16 * (dy - dx) / rad + r.uniform(-.1, .1)
        lit = np.where(d > .80, lit + .22, lit)
        lit = np.where((d > .70) & (d <= .80), lit - .20, lit)
        lit = np.where((abs(p) / rad + abs(q) / rad) < .34, lit + .15, lit)
        tone[on] = lit[on]
        height[on] = (np.where(d > .78, 1, .6) + .5 * p / rad)[on]
    col = ramp(np.clip(tone, 0, 1), [(0, '2a0f1e'), (.3, '8a4a12'), (.6, 'e2952a'), (.85, 'ffd25e'), (1, 'fff2b4')])
    return image('hoard_coins', col), relief('hoard_coins_relief', height, .9)


def painted(tex):
    if tex == '@cyan':
        return crystal_tex('aetherite', [(0, '0a2f7c'), (.35, '0e78c4'), (.7, '2fd2f5'), (1, 'd4ffff')]), None
    if tex == '@violet':
        return crystal_tex('amethyst', [(0, '2c0e72'), (.35, '6a26cc'), (.7, 'ad62ff'), (1, 'f6dcff')]), None
    if tex == '@moss':
        return moss_tex(), None
    if tex == '@coins':
        return coin_tex()
    src = bpy.data.images.load(str(TEX / f'p_{tex}.png'))
    w, h = src.size
    px = np.array(src.pixels[:], dtype='f').reshape(h, w, 4)
    return src, relief(tex + '_relief', px[:, :, :3].mean(2) ** .55, 1.8)


def paint():
    mats.clear()
    made = {}
    for name, (tex, tint, metal, rough, emit, _) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
        n, link = m.node_tree.nodes, m.node_tree.links.new
        p = next(v for v in n if v.type == 'BSDF_PRINCIPLED')
        rgb = srgb(tint)
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal), ('Emission Strength', emit)]:
            p.inputs[k].default_value = v
        if emit:
            p.inputs['Emission Color'].default_value = rgb
        if tex:
            if tex not in made:
                made[tex] = painted(tex)
            albedo, bump = made[tex]
            a = n.new('ShaderNodeTexImage')
            a.image = albedo
            if tint == 'ffffff':
                link(a.outputs[0], p.inputs['Base Color'])
            else:
                mix = n.new('ShaderNodeMix')
                mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
                live = [s for s in mix.inputs if s.type == 'RGBA']
                mix.inputs[0].default_value = 1
                link(a.outputs[0], live[0])
                live[1].default_value = rgb
                link(next(s for s in mix.outputs if s.type == 'RGBA'), p.inputs['Base Color'])
            if emit:
                link(a.outputs[0], p.inputs['Emission Color'])
            if bump:
                t = n.new('ShaderNodeTexImage')
                t.image = bump
                nm = n.new('ShaderNodeNormalMap')
                link(t.outputs[0], nm.inputs['Color'])
                link(nm.outputs[0], p.inputs['Normal'])
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def moved(m):
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Everything built inside is moved. Degrees, applied Z, X, then Y."""
    return moved(Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y') @ Matrix.Rotation(radians(rx), 4, 'X')
                 @ Matrix.Rotation(radians(rz), 4, 'Z') @ Matrix.Scale(s, 4))


def along(p, d, spin=0):
    """Local +Y points along d."""
    return moved(Matrix.Translation(p) @ UP.rotation_difference(Vector(d).normalized()).to_matrix().to_4x4() @ Matrix.Rotation(spin, 4, 'Y'))


def part(name, pivot=(0, 0, 0)):
    global batch
    batch = parts.setdefault(name, (Vector(pivot), []))[1]


def solid():
    global _solid
    _solid += 1


def face(m, pts, uv=None, smooth=False):
    pts = [Vector(p) for p in pts]
    if uv is None:
        n = Vector()
        for a, b in zip(pts, pts[1:] + pts[:1]):
            n += a.cross(b)
        k = PAINT[m][5]
        ax = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if ax == 0 else p.x) / k, (-p.z if ax == 1 else p.y) / k) for p in pts]
    batch.append((_solid, m, [XF[-1] @ p for p in pts], uv, smooth))


def finish():
    objs = []
    for key, (pivot, faces) in parts.items():
        bm = bmesh.new()
        lay = bm.loops.layers.uv.new('UVMap')
        slots, weld = [], {}
        for sid, m, pts, uv, smooth in faces:
            if m not in slots:
                slots.append(m)
            vs, cs = [], []
            for p, c in zip(pts, uv):
                k = (sid, *(round(v, 5) for v in p))
                if k not in weld:
                    weld[k] = bm.verts.new(p)
                if weld[k] not in vs:
                    vs.append(weld[k])
                    cs.append(c)
            if len(vs) < 3:
                continue
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            f.material_index, f.smooth = slots.index(m), smooth
            for l, c in zip(f.loops, cs):
                l[lay].uv = c
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        # Whatever was sunk into the floor is cut off flush, so every prop stands on y = 0.
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=(0, 0, 0), plane_no=(0, 1, 0), clear_inner=True)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-5)
        for e in bm.edges:
            e.smooth = len(e.link_faces) == 2 and all(f.smooth for f in e.link_faces) and e.calc_face_angle(9) < radians(42)
        for v in bm.verts:
            v.co = bc(v.co - pivot)
        me = bpy.data.meshes.new(key)
        bm.to_mesh(me)
        bm.free()
        for s in slots:
            me.materials.append(mats[s])
        o = bpy.data.objects.new(key, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def export(name):
    objs = finish()
    tris, pts = 0, []
    for o in objs:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
        pts += [o.location + v.co for v in o.data.vertices]
    lo, hi = ([f(p[k] for p in pts) for k in range(3)] for f in (min, max))
    print(f'BUILT {name} {tris} tris  W {hi[0]-lo[0]:.2f} H {hi[2]-lo[2]:.2f} D {hi[1]-lo[1]:.2f}  floor {lo[2]:.4f}  x {lo[0]:.2f}..{hi[0]:.2f}',
          {o.name: len(o.data.loop_triangles) for o in objs})
    if not BUDGET[0] <= tris <= BUDGET[1]:
        over.append((name, tris))
    assert abs(lo[2]) < 1e-3, (name, lo[2])
    counts[name] = tris
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_image_format='JPEG', export_image_quality=90)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- primitives

def loft(m, rows, smooth=False, uv=None, caps=True):
    """Closed skin over equal rings. uv(i, k) gives texture coordinates, k running 0..n."""
    solid()
    n = len(rows[0])
    for i in range(len(rows) - 1):
        for k in range(n):
            q = (k + 1) % n
            c = [uv(i, k), uv(i, k + 1), uv(i + 1, k + 1), uv(i + 1, k)] if uv else None
            face(m, [rows[i][k], rows[i][q], rows[i + 1][q], rows[i + 1][k]], c, smooth)
    if caps:
        face(m, rows[0][::-1])
        face(m, rows[-1])


def ring(y, r, n, turn=0, x=0, z=0):
    return [Vector((x + r * sin(k * tau / n + turn), y, z + r * cos(k * tau / n + turn))) for k in range(n)]


def lathe(m, prof, n=8, turn=0, smooth=False):
    loft(m, [ring(y, max(r, .0005), n, turn) for y, r in prof], smooth)


def hoop(m, y, r, w, h, n=16, turn=0, smooth=True):
    """Flat band of rectangular section around the Y axis."""
    solid()
    sec = [(y, r), (y + h, r), (y + h, r - w), (y, r - w)]
    rows = [ring(a, b, n, turn) for a, b in sec]
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for k in range(n):
            face(m, [a[k - 1], a[k], b[k], b[k - 1]], None, smooth)


def box(m, x, y, z, w, h, d, bev=0):
    """Centred on x and z, standing on y. The bevel softens the top edges."""
    def r(yy, c):
        return [Vector((x + sx * (w / 2 - c), yy, z + sz * (d / 2 - c))) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    loft(m, [r(y, 0), r(y + h - bev, 0), r(y + h, bev)] if bev else [r(y, 0), r(y + h, 0)])


def hexa(m, a, b, uv=None):
    """Solid between two quads. For walnut the first edge of `a` is the grain."""
    solid()
    a, b = [Vector(p) for p in a], [Vector(p) for p in b]
    if m == WOOD:
        lo, hi = rng.choice(STRIPS)
        g = (a[1] - a[0]).normalized()
        off, o = rng.random(), a[0]
        s1, s2 = (a[3] - a[0]), (b[0] - a[0])
        span = max(s1.length, 1e-6)
        def c(p):
            d = p - o
            t = min(1, max(0, d.dot(s1) / span ** 2 + d.dot(s2) / max(s2.length, 1e-6) * .35 / span))
            return (lo + (hi - lo) * t, off + d.dot(g) / PAINT[WOOD][5])
    else:
        c = None
    for q in [a, b[::-1]] + [[a[j - 1], a[j], b[j], b[j - 1]] for j in range(4)]:
        face(m, q, [c(p) for p in q] if c else None)


def board(x, y, z, l, h, w, bev=.012):
    """A walnut plank, grain along X, chamfered on top."""
    lo, hi = rng.choice(STRIPS)
    off, k = rng.random(), PAINT[WOOD][5]
    solid()
    def r(yy, c):
        return [Vector((x + sx * (l / 2 - c), yy, z + sz * (w / 2 - c))) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    rows = [r(y, 0), r(y + h - bev, 0), r(y + h, bev)]
    def c(p):
        return (lo + (hi - lo) * min(1, max(0, (p.z - z) / w + .5)), off + p.x / k)
    for a, b in zip(rows, rows[1:]):
        for j in range(4):
            q = [a[j - 1], a[j], b[j], b[j - 1]]
            face(WOOD, q, [(c(p)[0], c(p)[1] + (.03 if p.y > y + h / 2 else 0)) for p in q])
    for q in (rows[0][::-1], rows[-1]):
        face(WOOD, q, [c(p) for p in q])


def frames(path, closed=False):
    """Parallel-transported (u, w) axes along a path."""
    path = [Vector(p) for p in path]
    n = len(path)
    tan = []
    for i in range(n):
        a = path[i - 1] if i or closed else path[0]
        b = path[(i + 1) % n] if i < n - 1 or closed else path[-1]
        tan.append((b - a).normalized())
    ref = Vector((0, 0, 1)) if abs(tan[0].z) < .9 else Vector((1, 0, 0))
    u = (ref - tan[0] * ref.dot(tan[0])).normalized()
    out = []
    for i, t in enumerate(tan):
        if i:
            u = tan[i - 1].rotation_difference(t) @ u
            u = (u - t * u.dot(t)).normalized()
        out.append((path[i], u, t.cross(u)))
    return out


def tube(m, path, r, k=5, closed=False, twist=0, smooth=True, flat=1):
    """Round bar along a path. r may be a list; twist is radians per point."""
    fr = frames(path, closed)
    rs = r if isinstance(r, (list, tuple)) else [r] * len(fr)
    rows = [[p + (u * cos(j * tau / k + twist * i) + w * sin(j * tau / k + twist * i) * flat) * max(q, .0005) for j in range(k)]
            for i, ((p, u, w), q) in enumerate(zip(fr, rs))]
    if closed:
        rows.append(rows[0])
    loft(m, rows, smooth and k > 4, caps=not closed)


def bar(m, a, b, w, h=None):
    """Square bar between two points; h is the vertical-ish size."""
    a, b = Vector(a), Vector(b)
    t = (b - a).normalized()
    s = t.cross(UP if abs(t.y) < .95 else Vector((0, 0, 1))).normalized() * w / 2
    v = s.cross(t).normalized() * (h or w) / 2
    loft(m, [[p + s + v, p - s + v, p - s - v, p + s - v] for p in (a, b)])


def hull(m, pts):
    solid()
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.dissolve_limit(bm, angle_limit=radians(9), verts=bm.verts[:], edges=bm.edges[:])
    for f in bm.faces:
        face(m, [v.co.copy() for v in f.verts])
    bm.free()


def boulder(x, y, z, r, h=None, m=STONE, n=13, d=None):
    """Chunky broken rock: the hull of points thrown on a squashed ball."""
    h, d = h or r, d or r
    pts = []
    a0 = R(0, tau)
    for i in range(n):
        v = 1 - 2 * (i + .5) / n
        a = a0 + i * 2.39996 + R(-.25, .25)
        q = sqrt(1 - v * v)
        s = R(.84, 1.06)
        pts.append((x + r * q * cos(a) * s, y + h * v * s, z + d * q * sin(a) * s))
    hull(m, pts)


def crystal(m, p, d, l, r, n=6, sink=.12):
    """Faceted point. Each facet carries the whole painted ramp, so edges and tips glow."""
    with along(p, d, R(0, tau)):
        solid()
        rad = [r * R(.82, 1.14) for _ in range(n)]
        sh = R(.58, .74)
        tip = Vector((R(-.25, .25) * r, l, R(-.25, .25) * r))
        def rg(y, s, slant=0):
            return [Vector((q * s * sin(k * tau / n), y + slant * r * sin(k * tau / n + 1), q * s * cos(k * tau / n))) for k, q in enumerate(rad)]
        a, b = rg(-sink * l, .72), rg(sh * l, 1, .5)
        for k in range(n):
            q, w = (k + 1) % n, R(-.10, .10)
            lo, hi = (0, 1) if rng.random() < .5 else (1, 0)
            face(m, [a[k], a[q], b[q], b[k]], [(lo, max(0, w)), (hi, max(0, w)), (hi, .60 + w), (lo, .60 + w)])
            face(m, [b[k], b[q], tip], [(lo, .56 + w), (hi, .56 + w), (.5, .99)])
        face(m, a[::-1], [(.5, .02)] * n)


def cluster(m, p, axis, count, l, r, spread=.7, base=.10, alt=None, n=6):
    """One leader and shorter neighbours fanned around it."""
    axis = Vector(axis).normalized()
    u = axis.orthogonal().normalized()
    w = axis.cross(u)
    p = Vector(p)
    crystal(m, p, axis, l, r, n)
    for i in range(count - 1):
        a = i * tau / (count - 1) + R(-.3, .3)
        side = u * cos(a) + w * sin(a)
        k = R(.38, .74)
        crystal(alt if alt and i % 3 == 1 else m, p + side * base * R(.7, 1.3), axis + side * spread * R(.6, 1.2), l * k, r * R(.55, .85), n if i % 2 else n - 1)


def rocktube(m, path, radii, n=9, amp=.10, freq=2.2, depth=1, tile=None, seed=0, tip=True, jag=.06):
    """Eroded stone limb. Returns its vertex grid so moss and veins can follow the real surface."""
    fr = frames(path)
    k0 = tile or PAINT[m][5]
    rows, dist, total = [], [], 0
    for i, ((p, u, w), r) in enumerate(zip(fr, radii)):
        if i:
            total += (p - fr[i - 1][0]).length
        dist.append(total)
        row = []
        for k in range(n):
            a = k * tau / n + seed
            v = u * cos(a) * depth + w * sin(a)
            q = p + v * r
            q = q + v * (noise.noise(q * freq + Vector((seed * 7, 0, 0))) * amp * 2 + R(-jag, jag) * r)
            row.append(q)
        rows.append(row)
    turns = max(1, round(tau * max(radii) / k0))
    loft(m, rows, uv=lambda i, k: (k / n * turns, dist[i] / k0))
    return rows


def spike(m, x, y, z, r, h, n=7, lean=(0, 0), seed=None):
    """Stalagmite (h > 0) or stalactite (h < 0)."""
    s = R(0, 6) if seed is None else seed
    prof = [(-.06, 1.08), (.10, .92), (.34, .62), (.62, .36), (.86, .16), (1, .03)]
    if h < 0:
        prof = [(-.10, 1), (.22, .60), (.60, .28), (1, .02)]
    path = [(x + lean[0] * t * t, y + h * t, z + lean[1] * t * t) for t, _ in prof]
    return rocktube(m, path, [r * q for _, q in prof], n, amp=.10 * r, seed=s, tile=max(.7, tau * r))


GLYPHS = [
    [(0, 0, 0, 1), (0, 1, .6, .7), (.6, .7, 0, .45), (.3, .55, .65, 0)],
    [(.3, 0, .3, 1), (0, .75, .3, 1), (.3, 1, .6, .75), (0, .35, .6, .35)],
    [(0, 0, .6, 1), (0, 1, .6, 0), (0, 0, 0, 1)],
    [(0, .5, .3, 1), (.3, 1, .6, .5), (.6, .5, .3, 0), (.3, 0, 0, .5)],
    [(0, 0, 0, 1), (.6, 0, .6, 1), (0, .65, .6, .35)],
    [(.3, 0, .3, 1), (.3, 1, .65, .72), (.3, .62, .65, .34)],
    [(0, 0, .3, .5), (.3, .5, 0, 1), (.32, 0, .62, .5), (.62, .5, .32, 1)],
]


def glyph(i, h, m=RUNE, w=.13, t=.008):
    """A rune centred on the local origin, lying in XY and raised toward +Z."""
    for x0, y0, x1, y1 in GLYPHS[i % len(GLYPHS)]:
        a, b = Vector(((x0 - .3) * h, (y0 - .5) * h, 0)), Vector(((x1 - .3) * h, (y1 - .5) * h, 0))
        d = (b - a).normalized() * h * w / 2
        s = Vector((-d.y, d.x, 0))
        a, b = a - d, b + d
        lift = Vector((0, 0, t))
        hexa(m, [a - s, b - s, b + s, a + s], [p + lift for p in (a - s, b - s, b + s, a + s)])


def rivet(m, p, d, r=.018):
    with along(p, d):
        lathe(m, [(-.004, r), (r * .70, r * .45)], 5)


# ---------------------------------------------------------------- 1. crystal arch

def arch():
    part('Arch_Stone')
    N, K = 25, 11
    path, rad = [], []
    for i in range(N):
        t = i / (N - 1) * 2 - 1
        s = 1 if t > 0 else -1
        a = abs(t)
        # legs rise almost plumb, then lean into a pointed vault
        x = 1.46 * (1 - (max(0, 1 - a) / 1) ** 2.1) ** .92
        y = -.12 + 3.36 * (1 - a ** 2.3) ** .80
        path.append((s * x + .05 * sin(5 * t), y, .06 * sin(4 * t)))
        rad.append(.335 + .25 * a ** 5 + .05 * (1 - a) ** 3 + .035 * sin(i * 2.4))
    grid = rocktube(STONE, path, rad, K, amp=.085, freq=1.9, depth=1.32, seed=1.7, jag=.09)
    for s in (-1, 1):
        for x, z, r, h, lx in [(1.80, .32, .27, 1.72, -.05), (1.88, -.30, .24, 1.22, .02), (1.36, .66, .22, .95, .0),
                               (1.62, -.62, .23, 1.42, -.06), (1.02, .52, .14, .46, .02), (1.00, -.44, .15, .58, 0)]:
            spike(STONE if x > 1.2 else DEEP, s * x, 0, z, r * R(.92, 1.08), h * R(.88, 1.10), 7, (s * lx, 0))
        for x, z, r in [(1.93, .02, .24), (1.60, .74, .19), (1.18, .74, .13), (1.20, -.68, .18), (1.92, -.50, .16)]:
            boulder(s * x, .04, z, r, r * .8, DEEP if r < .19 else STONE)
    # Teeth of the vault. The middle of the doorway keeps 2.4 m of headroom.
    for x, z, r, h in [(-.92, .12, .12, .62), (-.66, -.16, .13, .50), (-.44, .20, .12, .60), (-.20, -.10, .10, .40), (.16, .16, .11, .46),
                       (.42, -.18, .13, .62), (.63, .16, .12, .48), (.90, -.08, .12, .66), (-.30, .02, .07, .30), (.02, .0, .08, .28)]:
        top = 3.36 * (1 - abs(x / 1.6) ** 2.5) ** .8 - .26
        spike(DEEP if z < 0 else STONE, x, top, z, r, -h, 6)
    for x, z, r, h, l in [(-.92, .02, .20, .60, -.10), (.95, -.05, .20, .52, .12), (-.52, -.18, .17, .46, -.04), (.56, .14, .16, .42, .05)]:
        spike(STONE, x, 3.36 * (1 - abs(x / 1.62) ** 2.5) ** .8 + .10, z, r, h, 7, (l, 0))

    part('Arch_Crystals')
    # Veins run along real creases of the stone, so they never float or sink.
    for i0, k, steps in [(1, 1, 7), (3, 3, 6), (1, 10, 8), (17, 1, 7), (16, 10, 6), (18, 3, 6), (9, 1, 7), (9, 3, 6), (2, 6, 7), (16, 6, 6)]:
        q, line = k, []
        for i in range(i0, min(N - 1, i0 + steps)):
            line.append(grid[i][q % K])
            q += rng.choice([0, 0, 1, -1]) if i % 2 else 0
        tube(CYAN if (i0 + k) % 3 else VIOLET, [p for p in line], [.026 * sin(pi * (j + .6) / (len(line) + .2)) + .006 for j in range(len(line))], 4, smooth=False)
    cluster(CYAN, (-1.22, .02, .62), (.10, 1, .30), 8, 1.18, .125, .62, .19, VIOLET)
    cluster(VIOLET, (1.28, .02, .60), (-.12, 1, .28), 8, 1.30, .135, .62, .19, CYAN)
    cluster(VIOLET, (-1.36, .02, -.66), (0, 1, -.30), 5, .80, .10, .6, .15)
    cluster(CYAN, (1.40, .02, -.66), (0, 1, -.28), 5, .76, .10, .6, .15)
    cluster(VIOLET, (-1.42, 2.05, .36), (-.62, .75, .62), 6, .66, .085, .8, .11, CYAN)
    cluster(CYAN, (1.44, 2.10, .34), (.62, .75, .60), 6, .70, .085, .8, .11, VIOLET)
    cluster(CYAN, (.0, 3.36, .20), (.05, 1, .30), 9, .64, .105, 1.05, .15, VIOLET)
    cluster(CYAN, (.02, 2.98, .34), (0, -1, .35), 5, .44, .065, .7, .08, VIOLET, 5)
    cluster(VIOLET, (.05, 3.25, -.36), (0, .7, -.7), 4, .50, .08, .8, .10)
    export('cavern_crystal_arch_v4')


# ---------------------------------------------------------------- 2. mine cart

def wheel(x, y, z, s):
    with moved(Matrix.Translation((x, y, z)) @ Matrix.Rotation(s * pi / 2, 4, 'X')):
        # local +Y looks outward; the flange sits on the inner side
        n = 14
        solid()
        rows = [ring(a, b, n) for a, b in [(-.035, .205), (-.015, .205), (-.010, .172), (.040, .168), (.040, .128), (-.035, .128)]]
        for a, b in zip(rows, rows[1:] + rows[:1]):
            for k in range(n):
                face(IRON, [a[k - 1], a[k], b[k], b[k - 1]], None, True)
        for k in range(6):
            a = k * tau / 6
            bar(IRON, (sin(a) * .03, 0, cos(a) * .03), (sin(a) * .14, 0, cos(a) * .14), .03, .036)
        lathe(EDGE, [(-.03, .05), (.045, .05), (.055, .036)], 8)
        lathe(GOLD, [(.05, .026), (.074, .020)], 6)


def cart():
    part('Cart_Track')
    for i, x in enumerate((-.80, -.40, 0, .40, .80)):
        with at(x, 0, R(-.02, .02), ry=90 + R(-3, 3)):
            board(0, 0, 0, 1.18 + R(-.05, .02), .078, .17, .016)
        for s in (-1, 1):
            box(IRON, x, .076, s * .36, .10, .016, .15)
            for e in (-1, 1):
                rivet(EDGE, (x, .088, s * .36 + e * .058), UP, .014)
    for s in (-1, 1):
        box(IRON, 0, .078, s * .36, 2.0, .018, .092)
        box(IRON, 0, .094, s * .36, 1.99, .030, .024)
        box(EDGE, 0, .122, s * .36, 2.0, .030, .054, .007)
    for x, z, r in [(-.60, .12, .085), (-.18, -.14, .07), (.22, .10, .08), (.62, -.10, .09), (.60, .52, .07), (-.62, -.53, .075), (-.22, .54, .06), (.18, -.54, .06)]:
        boulder(x, .02, z, r, r * .75, DEEP, 10)
    cluster(CYAN, (.61, .03, .53), (.2, 1, .5), 3, .17, .028, .7, .035)
    cluster(VIOLET, (-.60, .03, -.52), (-.2, 1, -.4), 3, .16, .028, .7, .035)

    part('Cart_Body')
    Y0, Y1, L0, L1, W0, W1 = .47, .98, 1.30, 1.70, .70, 1.05
    def side(s, u, v, out=0):
        return Vector((u * (L0 + (L1 - L0) * v) / 2, Y0 + (Y1 - Y0) * v, s * ((W0 + (W1 - W0) * v) / 2 + out)))
    def end(s, u, v, out=0):
        return Vector((s * ((L0 + (L1 - L0) * v) / 2 + out), Y0 + (Y1 - Y0) * v, u * (W0 + (W1 - W0) * v) / 2))
    for f in (side, end):
        for s in (-1, 1):
            for j in range(3):
                a, b, o = j / 3 + .012, (j + 1) / 3 - .012, R(-.005, .008)
                q = [(-1, a), (1, a), (1, b), (-1, b)]
                hexa(WOOD, [f(s, u, v, o) for u, v in q], [f(s, u * .95, v, o - .05) for u, v in q])
            # vertical straps, corner irons
            for u in ((-.98, -.36, .36, .98) if f is side else (-.96, 0, .96)):
                w = .055 if abs(u) < .9 else .075
                hw = w / (L1 if f is side else W1) * 2 / 2
                q = [(u - hw, -.02), (u + hw, -.02), (u + hw, 1.0), (u - hw, 1.0)]
                hexa(IRON, [f(s, a, v, .026) for a, v in q], [f(s, a, v, -.004) for a, v in q])
                for v in (.17, .5, .83):
                    n = Vector((0, -.32, s)) if f is side else Vector((s, -.37, 0))
                    rivet(GOLD if abs(u) > .9 else EDGE, f(s, u, v, .024), n, .019)
    # bottom, rolled rim, chassis
    box(WOOD, 0, Y0 - .012, 0, L0 - .02, .03, W0 - .02)
    for s in (-1, 1):
        bar(EDGE, (-L1 / 2 - .035, Y1 + .012, s * (W1 / 2 + .008)), (L1 / 2 + .035, Y1 + .012, s * (W1 / 2 + .008)), .062, .055)
        bar(EDGE, (s * (L1 / 2 + .008), Y1 + .010, -W1 / 2), (s * (L1 / 2 + .008), Y1 + .010, W1 / 2), .060, .052)
        bar(IRON, (-.72, .43, s * .23), (.72, .43, s * .23), .07, .075)
        bar(IRON, (s * .69, .43, -.28), (s * .69, .43, .28), .06, .075)
        for e in (-1, 1):
            box(IRON, e * .44, .27, s * .23, .13, .16, .055)
            wheel(e * .44, .322, s * .36, s)
        with moved(Matrix.Translation((s * .44, .322, -.36)) @ Matrix.Rotation(pi / 2, 4, 'X')):
            lathe(IRON, [(0, .026), (.72, .026)], 6)
        # couplers
        bar(IRON, (s * .70, .43, 0), (s * .86, .43, 0), .07, .06)
        tube(EDGE, [(s * .90 + .062 * cos(a * tau / 8), .43, .055 * sin(a * tau / 8)) for a in range(8)], .016, 4, closed=True)
        with at(s * (L0 / 2 + .115), .715, 0, rz=-s * 21, ry=0):
            with moved(Matrix.Rotation(s * pi / 2, 4, 'Y')):
                lathe_disc(GOLD, .095, .022)
                with at(0, 0, .022):
                    glyph(3, .10, RUNE, .15)
    # hand brake
    bar(IRON, (.30, .43, .30), (.30, .43, .56), .035)
    tube(IRON, [(.30, .40, .57), (.36, .70, .60), (.44, 1.02, .59)], .019, 5)
    tube(WOOD, [(.435, .99, .59), (.485, 1.17, .588)], [.030, .025], 6)
    # ember lantern on the front corner
    with at(-.86, 0, .575):
        tube(IRON, [(.02, .93, -.05), (-.01, 1.0, .02), (-.02, 1.0, .035), (-.02, .955, .035)], .012, 4)
        with at(-.02, .70, .035):
            lathe(IRON, [(0, .02), (.018, .070), (.036, .070)], 6)
            lathe(EMBER, [(.034, .048), (.15, .056)], 6)
            lathe(IRON, [(.148, .082), (.162, .080), (.215, .022), (.255, .012)], 6)
            for a in ring(0, .058, 6):
                bar(IRON, (a.x, .03, a.z), (a.x * 1.1, .155, a.z * 1.1), .010)

    part('Cart_Ore')
    pts = [(sx * .76 * a, .86, sz * .44 * a) for a in (1,) for sx in (-1, 1) for sz in (-1, 1)]
    pts += [(R(-.62, .62), R(.96, 1.04), R(-.32, .32)) for _ in range(9)] + [(-.2, 1.08, .02), (.22, 1.09, -.04)]
    hull(DEEP, pts)
    for i in range(30):
        a = i * 2.39996
        q = sqrt((i + .5) / 30)
        x, z = .70 * q * cos(a), .40 * q * sin(a)
        y = 1.05 - .13 * q * q
        l = (.33 - .13 * q) * R(.72, 1.05)
        d = Vector((x * 1.15 + R(-.3, .3), .74, z * 1.7 + R(-.3, .3)))
        crystal([CYAN, VIOLET, CYAN][i % 3] if i % 7 else VIOLET, (x, y - .05, z), d, l, l * R(.21, .29), 6 if i < 10 else 5)
    for x, z, r in [(-.45, .30, .075), (.52, -.24, .08), (.08, .34, .065), (-.1, -.33, .07), (.62, .2, .06)]:
        boulder(x, .985, z, r, r * .8, STONE, 9)
    export('cavern_mine_cart_v4')


def lathe_disc(m, r, h, n=12):
    """Medallion facing +Z."""
    with moved(Matrix.Rotation(pi / 2, 4, 'X')):
        lathe(m, [(-.01, r), (h * .6, r), (h, r * .86)], n)


# ---------------------------------------------------------------- 3. suspended cage

def spiral(c, r0, r1, a0, turns, n):
    """Flat scroll in XY."""
    return [(c[0] + (r0 + (r1 - r0) * i / n) * cos(a0 + turns * tau * i / n), c[1] + (r0 + (r1 - r0) * i / n) * sin(a0 + turns * tau * i / n), c[2]) for i in range(n + 1)]


def cage():
    PX, CX = -.19, .175
    part('Cage_Stand')
    with at(PX, 0, 0):
        lathe(TRIM, [(0, .265), (.07, .265), (.095, .24)], 8, pi / 8)
        lathe(STONE, [(.09, .215), (.17, .20), (.19, .175)], 8, pi / 8)
        hoop(GOLD, .100, .232, .03, .018, 8, pi / 8, False)
        lathe(IRON, [(.185, .115), (.21, .115), (.235, .070), (.30, .046), (.33, .060), (.35, .040)], 8, smooth=True)
        for k in range(4):
            with at(ry=k * 90 + 45):
                p = [(.035, .47, 0), (.075, .40, 0), (.115, .30, 0), (.165, .235, 0), (.205, .215, 0), (.222, .235, 0), (.205, .255, 0)]
                tube(IRON, p, [.012, .014, .016, .016, .015, .013, .010], 5)
        for k in range(8):
            with at(ry=k * 45, y=.05):
                with at(0, 0, .245):
                    glyph(k * 3 + 1, .055, RUNE, .16, .006)
        # post: round, twisted square bar, round
        tube(IRON, [(0, .33, 0), (0, .72, 0)], [.033, .028], 6)
        tube(IRON, [(0, .72 + i * .06, 0) for i in range(12)], .036, 4, twist=pi / 7, smooth=False)
        for y in (.70, 1.37):
            lathe(GOLD, [(y, .034), (y + .015, .050), (y + .035, .050), (y + .05, .034)], 8, smooth=True)
        lathe(EDGE, [(1.05 - .03, .038), (1.05, .056), (1.05 + .03, .038)], 8, smooth=True)
    # crook
    mid, half = (PX + CX) / 2, (CX - PX) / 2
    p = [(PX, 1.40, 0), (PX, 1.75, 0), (PX, 2.06, 0)]
    p += [(mid - half * cos(a * pi / 10), 2.08 + .40 * sin(a * pi / 10), 0) for a in range(1, 10)]
    p += [(CX, 2.09, 0)]
    tube(IRON, p, [.029, .028, .027] + [.026 - .0012 * i for i in range(9)] + [.013], 6)
    # scrollwork inside the bend and a thorn-leaf crest above it
    tube(IRON, spiral((mid - .055, 2.17, 0), .118, .022, pi * .97, -1.55, 16), [.014] * 13 + [.012, .011, .010, .009], 5)
    tube(IRON, spiral((mid + .095, 2.29, 0), .070, .016, pi * .45, 1.3, 11), .010, 4)
    for a, l in [(30, .06), (58, .07), (122, .07), (150, .06)]:
        t = radians(a)
        q = Vector((mid - half * cos(t), 2.08 + .40 * sin(t), 0))
        with along(q, (-cos(t), .9 * sin(t) + .3, 0)):
            lathe(GOLD, [(.012, .012), (.03, .020), (l + .02, .001)], 4)
    with at(mid, 2.48, 0):
        lathe(GOLD, [(.0, .030), (.022, .036), (.040, .016), (.058, .024), (.12, .001)], 6)
    tube(IRON, [(PX, 1.56, 0), (PX + .05, 1.80, 0), (PX + .085, 1.93, 0), (PX + .075, 2.02, 0)], [.011, .012, .011, .008], 4)
    for x, z, r in [(PX - .13, .16, .06), (PX + .17, .16, .05), (PX + .05, -.20, .065)]:
        boulder(x, .02, z, r, r * .8, DEEP, 9)
    cluster(VIOLET, (PX - .115, .06, .205), (-.25, 1, .45), 4, .20, .028, .7, .035, CYAN)
    cluster(CYAN, (PX + .19, .06, -.13), (.4, 1, -.35), 3, .16, .025, .7, .03)

    HANG = 2.085
    part('Cage_Lantern', (CX, HANG, 0))
    with at(CX, 0, 0):
        for j, y in enumerate((HANG - .022, HANG - .068)):
            q = [(.020 * cos(a * tau / 8), y + .032 * sin(a * tau / 8), 0) for a in range(8)]
            with at(ry=90 * j):
                tube(EDGE, q, .0075, 4, closed=True)
        with at(0, .935, 0):
            prof = [(.050, .10), (.112, .178), (.185, .235), (.29, .252), (.44, .252), (.62, .246), (.735, .215), (.84, .135), (.92, .055), (.98, .026)]
            for k in range(8):
                a = k * tau / 8
                tube(IRON, [(r * sin(a), y, r * cos(a)) for y, r in prof], [.010, .012, .013, .013, .013, .013, .013, .012, .011, .010], 4)
                with along((.262 * sin(a), .625, .262 * cos(a)), (sin(a), .2, cos(a))):
                    lathe(GOLD, [(-.012, .018), (.008, .018), (.032, .001)], 4)
                # pointed gothic tracery between the bars
                def on(t, y, r=.250):
                    b = a + t * tau / 8
                    q = r * cos(pi / 8) / cos((t - .5) * tau / 8)
                    return (q * sin(b), y, q * cos(b))
                tube(IRON, [on(.02, .43), on(.16, .53), on(.36, .59), on(.5, .635), on(.64, .59), on(.84, .53), on(.98, .43)], .0080, 3)
                with along(on(.5, .545, .244), (0, 1, 0)):
                    lathe(GOLD, [(-.022, .001), (0, .014), (.022, .001)], 4)
            for y, r, h, m in [(.165, .247, .034, IRON), (.612, .262, .034, IRON), (.300, .264, .014, GOLD), (.052, .125, .024, GOLD)]:
                hoop(m, y, r, .024 if h > .02 else .016, h, 16, pi / 16 if h < .02 else 0)
            # bottom boss and pendant, crown
            lathe(IRON, [(-.02, .02), (.02, .075), (.055, .115), (.075, .115)], 8, smooth=True)
            lathe(GOLD, [(-.045, .012), (-.03, .024), (-.012, .018)], 6)
            crystal(CYAN, (0, -.030, 0), (0, -1, 0), .11, .024, 5)
            lathe(GOLD, [(.915, .066), (.935, .074), (.955, .050), (.99, .034), (1.01, .040), (1.03, .014), (1.065, .010)], 8, smooth=True)
            # padlock on the front bar
            with at(0, .36, .275):
                box(GOLD, 0, -.035, 0, .056, .052, .024, .006)
                tube(EDGE, [(-.017, .014, 0), (-.015, .036, 0), (0, .046, 0), (.015, .036, 0), (.017, .014, 0)], .006, 4)

    C = Vector((CX, 1.335, 0))
    part('Cage_Wisp', C)
    with at(*C):
        lathe(WISP, [(.082 * -cos(i * pi / 8), .082 * sin(i * pi / 8)) for i in range(9)], 12, smooth=True)
        # trailing licks of light, and two orbit rings
        for k in range(5):
            a = k * tau / 5
            path = []
            for i in range(8):
                t = i / 7
                r = .088 + .034 * sin(pi * t)
                b = a + t * 2.3
                path.append((r * (1 - .80 * t) * sin(b), -.055 + .245 * t, r * (1 - .80 * t) * cos(b)))
            tube(RUNE, path, [.004 + .013 * sin(pi * (i + .4) / 7.6) for i in range(8)], 4)
        for rx, rz, r in [(62, 12, .150), (-58, 24, .168)]:
            with at(rx=rx, rz=rz):
                hoop(RUNE, -.003, r, .007, .006, 24, 0, False)
                for a in (.4, 2.6, 4.7):
                    with at(r * sin(a), 0, r * cos(a)):
                        lathe(WISP, [(-.014, .001), (0, .011), (.014, .001)], 4)
    export('cavern_suspended_cage_v4')


# ---------------------------------------------------------------- 4. rune bridge

def bridge():
    def deck(x):
        return .37 + .27 * (1 - (x / 1.95) ** 2)
    ZG = .66
    part('Bridge_Abutments')
    for s in (-1, 1):
        for row, (y, h, w, d, x) in enumerate([(0, .17, .62, 1.90, 2.08), (.17, .17, .52, 1.78, 2.10)]):
            cuts = [-.5, -.17, .16, .5] if row else [-.5, -.24, .02, .27, .5]
            for a, b in zip(cuts, cuts[1:]):
                box(TRIM, s * (x + R(-.012, .012)), y, (a + b) / 2 * d, w, h - .006, (b - a) * d - .014, .018)
        box(TRIM, s * 2.09, .335, 0, .60, .055, 1.62, .015)
        for e in (-1, 1):
            # carved end pillar with a rune and a gold belt
            with at(s * 2.10, 0, e * .80):
                box(TRIM, 0, .33, 0, .30, .08, .30, .02)
                box(STONE, 0, .40, 0, .225, .42, .225, .012)
                box(GOLD, 0, .775, 0, .245, .024, .245)
                box(TRIM, 0, .815, 0, .30, .075, .30, .028)
                with at(0, .60, e * .113, ry=0 if e > 0 else 180):
                    glyph(s + e + 3, .19, RUNE, .13)
                with at(s * .113, .60, 0, ry=s * 90):
                    glyph(s * 2 + e + 4, .19, RUNE, .13)
                for k in range(4):
                    a = k * pi / 2 + pi / 4
                    tube(IRON, [(.095 * sin(a), .88, .095 * cos(a)), (.115 * sin(a), .97, .115 * cos(a)), (.070 * sin(a), 1.075, .070 * cos(a))], [.017, .014, .004], 4)
                crystal(CYAN if s * e > 0 else VIOLET, (0, .90, 0), UP, .40, .078, 6, .03)
        for x, z, r in [(2.12, .88, .17), (1.90, -.90, .17), (2.26, -.72, .17), (2.28, .55, .14), (1.76, .74, .15), (1.74, -.62, .13)]:
            boulder(s * min(x, 2.38 - r * .9), .04, max(-1.05 + r, min(1.05 - r, z)), r, r * .95, DEEP if r < .16 else STONE, 12)
        cluster(VIOLET if s > 0 else CYAN, (s * 1.80, .03, .84), (-s * .3, 1, .25), 4, .34, .05, .7, .06, n=5)

    part('Bridge_Span')
    n = 12
    xs = [-1.86 + 3.72 * i / n for i in range(n + 1)]
    for e in (-1, 1):
        z = e * ZG
        up = [Vector((x, deck(x) - .075, z)) for x in xs]
        lo = [Vector((x, .10 + .33 * (1 - (x / 1.95) ** 2), z)) for x in xs]
        for line, w, h, m in [(up, .085, .045, IRON), (lo, .095, .050, IRON)]:
            loft(m, [[p + Vector((0, a, b)) for a, b in ((h / 2, w / 2), (h / 2, -w / 2), (-h / 2, -w / 2), (-h / 2, w / 2))] for p in line])
        for i in range(n):
            a, b = (lo[i], up[i + 1]) if i < n / 2 else (up[i], lo[i + 1])
            bar(EDGE, a, b, .026)
        for i in range(0, n + 1, 2):
            bar(IRON, lo[i], up[i], .040)
            rivet(GOLD, lo[i] + Vector((0, 0, e * .046)), (0, 0, e), .024)
    for i in (2, 5, 7, 10):
        bar(IRON, (xs[i], .11 + .33 * (1 - (xs[i] / 1.95) ** 2), -ZG), (xs[i], .11 + .33 * (1 - (xs[i] / 1.95) ** 2), ZG), .045)

    part('Bridge_Deck')
    count = 21
    pitch = 3.66 / count
    for i in range(count):
        x = -1.83 + pitch * (i + .5)
        tilt = -math_atan(2 * .27 * x / 1.95 ** 2)
        with at(x, deck(x) - .052 + R(-.004, .006), R(-.025, .025), rz=tilt):
            with at(ry=90 + R(-1.6, 1.6)):
                board(0, 0, 0, 1.66 + R(-.07, .06), .052, pitch - .016, .010)
            if i % 4 == 2:
                with at(0, .052, 0, rx=-90):
                    glyph(i // 4 + 1, .125, RUNE, .15, .006)
                    for q in (-.30, .30):
                        with at(0, q, 0):
                            with at(rz=45):
                                hexa(GOLD, [(-.028, -.028, 0), (.028, -.028, 0), (.028, .028, 0), (-.028, .028, 0)],
                                     [(-.022, -.022, .008), (.022, -.022, .008), (.022, .022, .008), (-.022, .022, .008)])

    part('Bridge_Rails')
    posts = [-1.12, 0, 1.12]
    for e in (-1, 1):
        z = e * .775
        for j, x in enumerate(posts):
            y = deck(x)
            with at(x, y - .16, z):
                with at(rz=90):
                    board(.32, -.039, 0, .64, .078, .078, .008)
                box(IRON, 0, .10, 0, .100, .055, .100)
                box(IRON, 0, .575, 0, .098, .045, .098)
                box(GOLD, 0, .620, 0, .108, .020, .108, .006)
                for k in range(4):
                    a = k * pi / 2 + pi / 4
                    tube(IRON, [(.050 * sin(a), .625, .050 * cos(a)), (.064 * sin(a), .69, .064 * cos(a)), (.040 * sin(a), .745, .040 * cos(a))], [.010, .008, .003], 3)
                crystal(VIOLET if (j + e) % 2 else CYAN, (0, .635, 0), UP, .26, .044, 6, .03)
        ends = [(-2.10, .76, e * .80)] + [(x, deck(x) + .36, z) for x in posts] + [(2.10, .76, e * .80)]
        for level, drop, r in [(0, .10, .020), (-.21, .08, .015)]:
            for a, b in zip(ends, ends[1:]):
                a, b = Vector(a) + UP * level, Vector(b) + UP * level
                m = 6
                tube(ROPE, [a.lerp(b, t / m) - UP * drop * 4 * (t / m) * (1 - t / m) for t in range(m + 1)], r, 5)
            for p in ends[1:-1]:
                with at(p[0], p[1] + level - .022, p[2]):
                    lathe(ROPE, [(0, .058), (.022, .066), (.044, .058)], 6, pi / 6)
    export('cavern_rune_bridge_v4')


def math_atan(v):
    from math import atan, degrees
    return degrees(atan(v))


# ---------------------------------------------------------------- 5. stalagmite spire

def tiers(x, z, r, h, levels, n, lean=(0, 0), seed=0, m=STONE):
    """Drip-stone tower: every tier flares into an overhanging lip above the neck below."""
    path, rad, lips = [(x, -.05, z)], [r * 1.12], []
    for j in range(levels):
        t0, t1 = j / levels, (j + 1) / levels
        t0, t1 = t0 ** .90, t1 ** .90
        lip = r * (1 - t0) ** .86 + .02
        def add(t, q):
            path.append((x + lean[0] * t ** 1.6, h * t, z + lean[1] * t ** 1.6))
            rad.append(q)
        if j:
            add(t0 + .012, lip * .98)
            lips.append(len(path))
        add(t0 + (.055 if j else .05) * (1 - t0 * .5), lip * (1.12 if j else 1.0))
        if j < levels - 1:
            add(t0 + (t1 - t0) * .48, lip * .80)
            add(t1 - .004, lip * .60)
        else:
            add(t0 + (t1 - t0) * .5, lip * .55)
            add(1, .012)
    grid = rocktube(m, path, rad, n, amp=.13 * r, freq=2.4, seed=seed, tile=1.25, jag=.055)
    return grid, lips


def moss_patch(grid, i0, k0, wide, off=.035, reach=1.0):
    """A cushion lying on real cells of the stone, scalloped at the lower edge. Returns seats for pods."""
    n = len(grid[0])
    cx = [sum((r[k] for k in range(n)), Vector()) / n for r in grid]
    U, V = wide * 2, 4
    top, bot, seats = [], [], []
    for v in range(V + 1):
        a, b = [], []
        for u in range(U + 1):
            edge = min(u, U - u) / 1.0
            fi = i0 + (v / V) * reach * (1 if edge else .55) - (R(.05, .5) if v == 0 and edge else 0)
            fi = max(0, min(len(grid) - 1.001, fi))
            i, f = int(fi), fi - int(fi)
            k, g = divmod(k0 * 2 + u, 2)
            q0, q1 = [grid[i + d][k % n].lerp(grid[i + d][(k + 1) % n], g / 2) for d in (0, 1)]
            p = q0.lerp(q1, f)
            c = cx[i].lerp(cx[i + 1], f)
            o = (p - c)
            o = (Vector((o.x, 0, o.z)).normalized() + UP * .55).normalized()
            rim = u in (0, U) or v in (0, V)
            a.append(p + o * (off * (.35 if rim else R(.9, 1.7))))
            b.append(p - o * .05)
            if not rim:
                seats.append((a[-1], o))
        top.append(a)
        bot.append(b)
    solid()
    for v in range(V):
        for u in range(U):
            face(MOSS, [top[v][u], top[v][u + 1], top[v + 1][u + 1], top[v + 1][u]], None, True)
            face(MOSS, [bot[v + 1][u], bot[v + 1][u + 1], bot[v][u + 1], bot[v][u]], None, True)
    for v in range(V):
        for u in (0, U):
            face(MOSS, [top[v][u], top[v + 1][u], bot[v + 1][u], bot[v][u]], None, True)
    for u in range(U):
        for v in (0, V):
            face(MOSS, [top[v][u], top[v][u + 1], bot[v][u + 1], bot[v][u]], None, True)
    return seats


def pod(p, d, h, r):
    d = Vector(d) + Vector((R(-.35, .35), R(.2, .6), R(-.35, .35)))
    d.normalize()
    p = Vector(p)
    q = p + d * h * .55 + Vector((R(-.1, .1), 0, R(-.1, .1))) * h
    e = q + (d * .4 + UP * .6).normalized() * h * .5
    tube(STEM, [p - d * .015, q, e], [r * .34, r * .24, r * .22], 3, smooth=False)
    with along(e, d * .4 + UP):
        lathe(POD, [(-r * .55, r * .45), (r * .1, r), (r * .8, r * .72), (r * 1.35, r * .08)], 6, smooth=True)


def spire():
    part('Spire_Stone')
    main, lips = tiers(-.06, -.05, .60, 3.62, 5, 11, (.10, 0), .6)
    limbs = [(main, lips)]
    for x, z, r, h, lv, ln in [(.62, .06, .36, 2.20, 4, (.10, .02)), (-.70, .10, .33, 1.72, 3, (-.09, .04)), (.20, .58, .29, 1.22, 3, (.02, .08)),
                               (-.34, .60, .22, .82, 2, (-.03, .06)), (-.42, -.58, .29, 1.36, 3, (-.05, -.07)), (.42, -.56, .27, 1.02, 2, (.05, -.05))]:
        limbs.append(tiers(x, z, r, h, lv, 8, ln, x * 5 + z))
    for x, z, r, h in [(.90, .36, .12, .52), (-.92, -.24, .13, .60), (.80, -.32, .13, .44), (-.02, .86, .09, .30), (-.80, .46, .10, .34)]:
        spike(DEEP, x, 0, z, r, h, 6, (x * .06, 0))
    for x, z, r in [(.62, .60, .20), (-.66, .62, .15), (-.92, .16, .17), (.94, -.02, .16), (0, -.80, .19), (.24, .84, .12), (-.90, -.52, .13), (.72, -.62, .15)]:
        boulder(x, .02, z, r, r * .75, DEEP if r < .16 else STONE, 11)
    # drips hanging off the lips
    for (grid, lp), step in zip(limbs[:4], (2, 3, 3, 3)):
        n = len(grid[0])
        for i in lp:
            for k in range(i % 2, n, step):
                p = grid[i][k]
                c = sum(grid[i], Vector()) / n
                w = (p - c).length
                q = c.lerp(p, .86)
                spike(DEEP, q.x, q.y + .02, q.z, .045 + .06 * w, -(.10 + .28 * w) * R(.7, 1.3), 5)

    part('Spire_Glow')
    seats = []
    for limb, i, k, w in [(0, 1, 0, 3), (0, 5, 8, 4), (0, 5, 3, 3), (0, 9, 0, 3), (0, 9, 6, 3), (0, 13, 9, 3), (0, 17, 2, 3),
                          (1, 5, 0, 3), (1, 9, 5, 2), (1, 1, 7, 3), (2, 5, 6, 3), (2, 1, 1, 2), (3, 5, 7, 3), (3, 1, 0, 2), (5, 5, 3, 3)]:
        grid = limbs[limb][0]
        i = min(i, len(grid) - 3)
        got = moss_patch(grid, i, k, w, .030 if limb else .038, 1.15)
        seats.append(rng.sample(got, min(len(got), 3 if w > 2 else 2)))
    for x, z, r in [(.40, .80, .15), (-.52, .78, .12), (.90, .16, .11)]:
        with at(x, 0, z):
            solid()
            rows = [[Vector((r * s * R(.85, 1.15) * sin(a * tau / 8), y, r * s * R(.85, 1.15) * cos(a * tau / 8))) for a in range(8)] for y, s in ((-.02, 1.05), (.035, .95), (.065, .5))]
            loft(MOSS, rows, True)
        seats.append([(Vector((x + R(-.5, .5) * r, .05, z + R(-.5, .5) * r)), UP) for _ in range(3)])
    for j, group in enumerate(seats):
        for p, d in group:
            s = R(.75, 1.25)
            pod(p, d, .105 * s, .026 * s)
    cluster(VIOLET, (.36, .03, .84), (.15, 1, .4), 4, .30, .045, .7, .05, n=5)
    export('cavern_stalagmite_spire_v4')


# ---------------------------------------------------------------- 6. treasure pile

def coin(m, r=.046, h=.012, n=9):
    lathe(m, [(0, r), (h, r), (h, r * .78), (h * .72, r * .74)], n)


def goblet(s=1, m=GOLD, gems=RUBY):
    with at(s=s):
        lathe(m, [(0, .075), (.012, .078), (.024, .050), (.045, .018), (.085, .014), (.10, .026), (.115, .014), (.135, .024),
                  (.16, .062), (.20, .086), (.265, .092), (.278, .096), (.278, .084), (.215, .076), (.175, .040), (.168, .002)], 12, smooth=True)
        hoop(BRASS, .214, .0935, .012, .018, 12)
        for k in range(6):
            a = k * tau / 6 + .26
            with along((.092 * sin(a), .223, .092 * cos(a)), (sin(a), 0, cos(a))):
                lathe(gems, [(-.004, .013), (.006, .011), (.013, .001)], 4)


def geode(r, m=VIOLET):
    """Half a nodule, hollow side up along +Y, lined with points."""
    n = 10
    rows = []
    for y, q in [(-.86, .30), (-.62, .74), (-.22, 1.0), (.04, .98), (.05, .82), (-.18, .74), (-.42, .42), (-.48, .05)]:
        rows.append([Vector((r * q * s * sin(k * tau / n), r * y, r * q * s * cos(k * tau / n))) for k in range(n) for s in [1 + .10 * noise.noise(Vector((k * 1.7, r * 9, 0)))]])
    loft(DEEP, rows[:5] + rows[5:], False)
    hoop(BRASS, r * .02, r * .90, r * .06, r * .05, n, 0, False)
    for i in range(15):
        a, q = i * 2.39996, sqrt((i + .4) / 15) * .74
        p = Vector((r * q * sin(a), -r * (.44 - .42 * q * q), r * q * cos(a)))
        crystal(m if i % 5 else CYAN, p, (-p.x * .7, r * 1.0, -p.z * .7), r * R(.42, .66) * (1.15 - .45 * q), r * R(.095, .135), 5)


def tablet(h, seed=0):
    """A floppy disk kept as a relic: gold rim, onyx face, sliding shutter, runes for a label. Stands on y = 0."""
    w, t, c = h * .94, h * .085, h * .12
    def outline(g, z):
        a, b = w / 2 - g, h - g
        k = c - g * .42
        return [Vector(p) for p in [(-a, g, z), (a, g, z), (a, b - k, z), (a - k, b, z), (-a, b, z)]]
    loft(GOLD, [outline(h * .018, -t * .62), outline(0, -t * .40), outline(0, t * .40), outline(h * .018, t * .62)])
    loft(ONYX, [outline(h * .062, -t * .82), outline(h * .050, -t * .60), outline(h * .050, t * .60), outline(h * .062, t * .82)])
    f = t * .80
    with at(-w * .03, 0, 0):
        box(EDGE, 0, h * .655, f, w * .56, h * .285, t * .28)
        box(ONYX, w * .13, h * .70, f + t * .10, w * .13, h * .20, t * .18)
    # label: gold frame, glowing script
    box(BRASS, 0, h * .085, f, w * .74, h * .46, t * .16)
    box(ONYX, 0, h * .110, f + t * .05, w * .68, h * .41, t * .16)
    for j in range(3):
        with at((j - 1) * w * .20, h * .355, f + t * .13):
            glyph(seed + j * 2, h * .19, RUNE, .15, t * .12)
    for j, l in enumerate((.50, .36)):
        box(RUNE, -w * (.25 - l / 2), h * (.185 - j * .055), f + t * .10, w * l, h * .018, t * .16)
    with at(-w * .36, h * .90, f):
        lathe_disc(RUNE, h * .022, t * .10, 6)


def ingot(m=GOLD):
    loft(m, [[Vector((sx * a, y, sz * b)) for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))] for y, a, b in ((0, .105, .048), (.045, .085, .032))])


def hoard():
    def top(x, z):
        a, b = x / .84, z / .70
        d = a * a + b * b
        v = .50 * exp(-2.3 * ((x + .05) ** 2 / .42 + (z + .12) ** 2 / .32)) + .13 * exp(-((x - .42) ** 2 + (z - .10) ** 2) / .05) + .10 * exp(-((x + .45) ** 2 + (z - .12) ** 2) / .05)
        v += .025 * noise.noise(Vector((x * 5, z * 5, 1)))
        return max(-.03, (v + .075) * min(1, max(0, (1 - d) * 3.0)) - (.03 if d > .98 else 0))
    def lean(x, z):
        e = .03
        return Vector((top(x - e, z) - top(x + e, z), 2 * e, top(x, z - e) - top(x, z + e))).normalized()
    part('Hoard_Gold')
    solid()
    nr, na = 8, 24
    rows = [[Vector((.86 * i / nr * sin(a * tau / na), 0, .72 * i / nr * cos(a * tau / na))) for a in range(na)] for i in range(1, nr + 1)]
    for row in rows:
        for p in row:
            p.y = top(p.x, p.z)
    peak = Vector((0, top(0, 0), 0))
    k = PAINT[COINS][5]
    uv = lambda p: (p.x / k * 1.15, (-p.z + p.y * .8) / k * 1.15)
    for a in range(na):
        q = [peak, rows[0][a - 1], rows[0][a]]
        face(COINS, q, [uv(p) for p in q], True)
        for i in range(nr - 1):
            q = [rows[i][a - 1], rows[i + 1][a - 1], rows[i + 1][a], rows[i][a]]
            face(COINS, q, [uv(p) for p in q], True)
    face(COINS, [Vector((p.x, -.06, p.z)) for p in rows[-1]])
    for a in range(na):
        p, q = rows[-1][a - 1], rows[-1][a]
        face(COINS, [p, Vector((p.x, -.06, p.z)), Vector((q.x, -.06, q.z)), q])
    # loose coins lying on the slope
    for i in range(66):
        a, q = i * 2.39996 + .5, sqrt((i + .5) / 66) * .98
        x, z = .84 * q * sin(a), .70 * q * cos(a)
        d = lean(x, z) + Vector((R(-.30, .30), 0, R(-.30, .30)))
        with along((x, max(.002, top(x, z)) + .002, z), d):
            coin(BRASS if i % 4 == 0 else GOLD, R(.042, .054), n=8)
    # spill and stacks on the floor
    for i in range(13):
        a = i * tau / 13 + R(-.15, .15)
        q = R(1.04, 1.14)
        with at(.86 * q * sin(a), 0, .72 * q * cos(a), rx=R(-4, 0)):
            coin(GOLD if i % 3 else BRASS, .048, n=8)
    for x, z, c in [(.80, .42, 5), (.70, .52, 3), (-.74, .50, 4)]:
        for j in range(c):
            with at(x + R(-.006, .006), j * .0125, z + R(-.006, .006), ry=R(0, 40)):
                coin(BRASS if j % 3 == 1 else GOLD, .048, n=8)
    for x, z, ry, rx in [(-.40, .50, 20, 14), (.16, .56, -34, 16)]:
        with at(x, top(x, z) + .008, z, ry=ry, rx=rx):
            ingot()

    part('Hoard_Relics')
    y = top(-.03, -.12)
    with at(-.03, y - .10, -.14, rx=-11, ry=-6, rz=4):
        tablet(.60, 0)
    with at(.50, top(.50, .22) - .06, .24, ry=24, rx=-34, rz=-13):
        tablet(.36, 3)
    with at(-.62, top(-.62, .18) - .04, .24, ry=-38, rx=-48, rz=12):
        tablet(.32, 5)
    with at(-.38, top(-.38, -.02) - .02, .02, rx=6, rz=6):
        goblet(1.12)
    with at(.36, top(.36, -.14) - .015, -.12, rx=-4, rz=-9):
        goblet(1.25, GOLD, CYAN if False else RUBY)
    with at(.04, top(.04, .44) + .075, .40, rz=78, ry=28, rx=8):
        goblet(.90, BRASS)
    with at(-.20, top(-.20, .30) + .07, .31, rx=34, rz=10):
        geode(.165)
    with at(.72, .13, -.08, rx=22, rz=-28):
        geode(.15)
    with at(-.70, .12, -.18, rx=16, rz=26):
        geode(.135)
    for x, z, m, r in [(.24, .34, RUBY, .030), (-.05, .52, CYAN, .028), (.40, .42, VIOLET, .030), (-.52, .36, RUBY, .026), (.62, .46, CYAN, .024), (-.32, .60, VIOLET, .024)]:
        with along((x, max(0, top(x, z)) + .018, z), lean(x, z) + Vector((.2, 0, .2))):
            lathe(m, [(-.8 * r, .1 * r), (.15 * r, r), (.55 * r, .62 * r)], 6)
    export('cavern_treasure_pile_v4')


ALL = {'arch': arch, 'cart': cart, 'cage': cage, 'bridge': bridge, 'spire': spire, 'hoard': hoard}
FILES = {'arch': 'cavern_crystal_arch_v4', 'cart': 'cavern_mine_cart_v4', 'cage': 'cavern_suspended_cage_v4',
         'bridge': 'cavern_rune_bridge_v4', 'spire': 'cavern_stalagmite_spire_v4', 'hoard': 'cavern_treasure_pile_v4'}


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.max_bounces, sc.cycles.sample_clamp_indirect = samples, True, 5, 4
    sc.cycles.device = 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            sc.cycles.device = 'GPU'
    except Exception as e:
        print('OPTIX unavailable, using CPU:', e)
    print('CYCLES device', sc.cycles.device)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Underdark')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .29, .62, 1)
    bg.inputs[1].default_value = .55
    nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl, gl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
    for k, v in [('Type', 'Bloom'), ('Threshold', 1.2), ('Strength', .22), ('Size', .45)]:
        gl.inputs[k].default_value = v
    nt.links.new(rl.outputs[0], gl.inputs[0])
    nt.links.new(gl.outputs[0], out.inputs[0])
    sc.compositing_node_group = nt
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(14, 0), (-7, 0), (-8.5, .25), (-9.6, 1), (-10.2, 2.4), (-10.4, 16)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.050, .040, .115, 1)
    p.inputs['Roughness'].default_value = .45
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


def place(key, x, z, yaw):
    """Bring back the exported file, not the working mesh."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (FILES[key] + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE, SOFT = (1, .62, .33), (.22, .62, 1), (.62, .36, 1), (.72, .66, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def sheet():
    sc = studio(1600, 900, 16)
    for key, x, z, yaw in [('arch', -4.15, -2.3, 14), ('spire', -.35, -2.6, 0), ('bridge', 3.95, -2.0, -20),
                           ('cart', -2.75, 1.75, 24), ('cage', .10, 1.55, 14), ('hoard', 2.75, 2.0, -8)]:
        place(key, x, z, yaw)
    lamp((-7, 8.5, 9), (-.5, 1.2, -.5), 1900, WARM, 3.2)
    lamp((8, 5, 9), (2, 1, 0), 620, SOFT, 5)
    lamp((8, 7.5, -6.5), (1, 1.4, -1), 1900, ICE, 2.5)
    lamp((-9, 6.5, -6), (-2, 1.6, -1), 1500, MAUVE, 2.5)
    camera(sc, (0, 4.6, 15.4), (0, 1.32, -.6), 45)
    shoot(sc, SHEET)


def closeups(folder, only):
    for key, (d, y, eye) in {'arch': (11.5, 1.9, .6), 'cart': (4.7, .62, 1.5), 'cage': (4.9, 1.3, .3), 'bridge': (9.0, .6, 2.6),
                             'spire': (8.6, 1.75, .8), 'hoard': (4.3, .40, 1.5)}.items():
        if only and key not in only:
            continue
        sc = studio(1500, 900, 24)
        off = d * .235
        place(key, -off, 0, 20)
        place(key, off, 0, 180 + 35)
        k = (d / 6) ** 2
        lamp((-.7 * d, .9 * d, .8 * d), (0, y, 0), 620 * k, WARM, d * .3)
        lamp((.8 * d, .5 * d, .8 * d), (0, y, 0), 200 * k, SOFT, d * .5)
        lamp((.6 * d, .8 * d, -.6 * d), (0, y, 0), 560 * k, ICE, d * .25)
        camera(sc, (0, y + eye, d), (0, y, 0), 34)
        shoot(sc, Path(folder) / (key + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    only = [w for w in words if w in ALL]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for key, make in ALL.items():
                if not only or key in only:
                    rng.seed(key)
                    make()
            print('OVER BUDGET', over) if over else None
        for w in words:
            if w.startswith('close='):
                closeups(w[6:], only)
        if not words or 'sheet' in words:
            sheet()
        assert not over, over
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
