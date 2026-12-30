"""Phase 7 asset pack, sheet 29: companions, magical critters, elder NPC and boss units.

    blender.exe --background --factory-startup --python build_companions_units_pack.py

UNITS_MODE    build | proof | both (default)
UNITS_ONLY    comma-separated asset stems, limits build to those
UNITS_REVIEW  a folder: also writes a close-up of each asset there (development aid)

Construction is in Blender axes, metres: x right, -y toward the viewer, z up.
The exporter turns that into Godot's Y-up, with characters facing +Z like the v2 set.
The modelling toolkit follows build_creatures_gear_pack.py, copied so this file stands alone.
"""
import bmesh
import bpy
import json
import os
import random
import struct
from contextlib import contextmanager
from math import cos, degrees, pi, radians, sin, tau
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector as V

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME / 'cozy_lab/assets/models_v4_pack/companions_units'
SHEET = GAME.parent / 'docs/phase7_asset_pack/sheet_29_companions_units.png'
BUDGET = (900, 5200)

# --------------------------------------------------------------------- palette
# Each asset bakes only the swatches it uses, up to 32 cells of 64 x 128 px.
SWATCH = dict(
    # metal and armour
    brass='b17a36', gold='f6b851', gold_hi='ffe39a', slate_lo='34325a', slate='565a86', slate_hi='8289b4',
    # glossy: voidglass, eyes, horn
    void='0d0a1c', glass_lo='2a1a5e', glass='4a2f9c', glass_hi='7a5be0', horn='b9a9cf',
    # wood and leather
    walnut='69402f', walnut_hi='96603f', bark='4d3544', leather='7c4527', leather_hi='a8623a', strap='4a2a26',
    # cloth, fur, skin, paper
    night_lo='15132f', night='262458', night_hi='3a3a80', wine='8e1c3c', wine_hi='bd3350',
    indigo_lo='1e1a55', indigo='352f86', indigo_hi='5349b8', plum_lo='43205e', plum='74408f', plum_hi='a062b8', lilac='b394ee',
    fur_lo='1d183c', fur='332b66', fur_hi='5a4d9c', dust='f0b04e',
    moss_lo='2c4a2c', moss='4f7d3a', moss_hi='8fb552', leaf='6fa04a', sage='a9bd8c',
    linen='e6d5b0', linen_lo='b89f7c', page='f3e3bd', page_lo='c9ab7c', ink='54305e',
    skin='e0a07c', blush='d9705f', hair='d9d3e6', hair_lo='a59dc0', stem='eadcf0', stem_lo='bda5d2', berry='d8324a',
    # softly lit from within
    cap_top='8a43dc', cap_mid='6f5cf0', cap_low='3f9bea', cap_rim='5fe0ee', lens='bfeaf2',
    # arcane light
    vi_lo='5a1fd0', vi='9a4bff', vi_hi='dcb4ff', cy_lo='0a72c4', cy='1fd0ee', cy_hi='b4fbff',
    au='ffa01e', au_hi='ffe488', gr='56d63c', gr_hi='d2ff9a', ro='ff4a8c')
METAL = {'brass', 'gold', 'gold_hi'}
ARMOUR = {'slate_lo', 'slate', 'slate_hi'}
GLOSS = {'void', 'glass_lo', 'glass', 'glass_hi', 'horn'}
WOOD = {'walnut', 'walnut_hi', 'bark'}
HIDE = {'leather', 'leather_hi', 'strap'}
SOFT = {'cap_top', 'cap_mid', 'cap_low', 'cap_rim', 'lens'}
GLOW = {'vi_lo', 'vi', 'vi_hi', 'cy_lo', 'cy', 'cy_hi', 'au', 'au_hi', 'gr', 'gr_hi', 'ro'}
HARD = METAL | ARMOUR


def paint(names):
    """One posterised pigment atlas, one small roughness/metal atlas, three materials."""
    assert len(names) <= 32, len(names)
    rgb = np.zeros((512, 512, 4), dtype=np.float32)
    orm = np.ones((64, 64, 4), dtype=np.float32)
    rgb[..., 3] = 1
    y, x = np.mgrid[:128, :64] / np.array([127, 63])[:, None, None]
    for i, name in enumerate(names):
        base = np.array(list(bytes.fromhex(SWATCH[name]))) / 255
        warp = x + .035 * np.sin(8 * y + i + 4 * x) + .018 * np.cos(12 * x + 9 * y)
        brush = np.floor(4 * (np.sin(y * 44 + warp * 8 + i) + np.sin(warp * 18 + y * 11)
                              + np.cos(y * 81 - warp * 21))) / 4
        rim = np.minimum(np.minimum(x, 1 - x) * .63, np.minimum(y, 1 - y)) < .04 + .008 * brush
        edge = np.zeros_like(x)
        if name in GLOW:
            light = .9 + .16 * y + .02 * brush
        elif name in SOFT:
            light = .88 + .16 * y + .02 * brush + .04 * np.sin(warp * 26)
        elif name in HARD:
            light = .74 + .30 * y + .035 * brush + .10 * np.cos(warp * 10 + y * 7)
            edge = rim * (.09 + .09 * y)
        elif name in WOOD:
            light = .80 + .16 * y + .10 * np.sin(warp * 50) + .07 * np.sin(warp * 93) + .07 * np.sin(warp * 21)
        elif name in HIDE or name in GLOSS:
            light = .78 + .27 * y + .035 * brush + .05 * np.sin(5 * warp + 2 * y)
            edge = rim * (.05 + .05 * y) * (name != 'void')
        elif name in ('skin', 'blush'):
            light = .93 + .1 * y + .012 * brush
        else:  # cloth, fur, leaf and paper: soft streaks along the drape, darker toward the hem
            light = .74 + .34 * y + .025 * brush + .07 * np.sin(warp * 26 + i) + .035 * np.sin(warp * 61)
        light = np.round(light * 22) / 22
        r, c = divmod(i, 8)
        rgb[r * 128:r * 128 + 128, c * 64:c * 64 + 64, :3] = np.clip(base * light[..., None] + edge[..., None], 0, 1)
        cell = orm[r * 16:r * 16 + 16, c * 8:c * 8 + 8]
        cell[:, :, 1] = .36 if name in METAL else .42 if name in ARMOUR else .2 if name in GLOSS else .5 if name in GLOW else .82
        cell[:, :, 2] = .72 if name in METAL else .42 if name in ARMOUR else 0

    def picture(name, data, is_data):
        img = bpy.data.images.new(name, data.shape[1], data.shape[0], alpha=False, is_data=is_data)
        img.pixels.foreach_set(data.ravel())
        img.pack()
        return img
    pigment, surface = picture('unit_pigment', rgb, False), picture('unit_surface', orm, True)

    mats = []
    for name, glow in (('Unit pigment', 0), ('Unit arcane light', 1.7), ('Unit soft light', .38)):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        pin = nodes['Principled BSDF'].inputs
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = pigment
        link(tex.outputs[0], pin['Base Color'])
        if glow:
            link(tex.outputs[0], pin['Emission Color'])
            pin['Emission Strength'].default_value = glow
            pin['Roughness'].default_value = .3 if glow > 1 else .45
        else:
            tex = nodes.new('ShaderNodeTexImage')
            tex.image = surface
            tex.interpolation = 'Closest'
            split = nodes.new('ShaderNodeSeparateColor')
            link(tex.outputs[0], split.inputs[0])
            link(split.outputs[1], pin['Roughness'])
            link(split.outputs[2], pin['Metallic'])
        mats.append(mat)
    return mats



# --------------------------------------------------------------------- toolkit
groups, stack = {}, [Matrix()]


def group(name, origin=(0, 0, 0)):
    global batch
    batch = groups.setdefault(name, (stack[0] @ V(origin), []))[1]


@contextmanager
def at(*steps):
    m = stack[-1]
    for s in steps:
        m = m @ s
    stack.append(m)
    yield
    stack.pop()


def T(x, y, z): return Matrix.Translation((x, y, z))
def R(deg, axis): return Matrix.Rotation(radians(deg), 4, axis)


def face(points, key, uv=None):
    batch.append(([stack[-1] @ V(p) for p in points], key, uv))


def tri(x): return 1 - abs(x % 2 - 1)


def skin(rows, key, cap=True, ring=True, reps=3, flow=False):
    """Quads between rows of points. Cloth-like swatches run unbroken along the rows."""
    n, m = len(rows[0]), len(rows) - 1
    for j in range(m):
        for i in range(n if ring else n - 1):
            k = key(j, i) if callable(key) else key
            i2 = (i + 1) % n
            uv = None
            if flow or k not in HARD:
                u0, u1 = tri(2 * reps * i / n), tri(2 * reps * (i + 1) / n)
                uv = [(u0, j / m), (u1, j / m), (u1, (j + 1) / m), (u0, (j + 1) / m)]
            face([rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]], k, uv)
    if cap and ring:
        face(rows[0][::-1], key(0, 0) if callable(key) else key)
        face(rows[-1], key(m - 1, 0) if callable(key) else key)
    return rows


def lat(profile, key, n=12, ratio=1, phase=0, fold=0, cap=True, p=(0, 0, 0)):
    """Lathe around z. A profile row is (height, radius[, dx, dy])."""
    rows = []
    for h, r, *off in profile:
        c = V(p) + V((*(off or (0, 0)), h))
        rows.append([c + V((cos(a), ratio * sin(a), 0)) * r * (1 + fold * (-1) ** i)
                     for i in range(n) for a in [tau * i / n + phase]])
    return skin(rows, key, cap)


def ball(p, size, key, n=8, l=5, keep=None):
    s = V((size,) * 3) if isinstance(size, (int, float)) else V(size)
    rows = []
    for j in range(l + 1):
        a = pi * (j / l - .5)
        c = cos(a) if 0 < j < l else 0      # true poles, no hidden caps
        rows.append([V(p) + V((s.x * c * cos(tau * i / n), s.y * c * sin(tau * i / n), s.z * sin(a))) for i in range(n)])
    first = len(batch)
    skin(rows, key, True)
    if keep:    # drop the part buried under something else
        inside = stack[-1].inverted()
        batch[first:] = [f for f in batch[first:] if keep(inside @ (sum(f[0], V()) / len(f[0])) - V(p))]
    return rows


def box(p, size, key, taper=1):
    w, d, h = (q / 2 for q in size)
    skin([[V(p) + V((x * w * t, y * d * t, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
          for z, t in ((-h, 1), (h, taper))], key)


def spline(points, count):
    p = [V(q) for q in points]
    p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    out = []
    for k in range(count + 1):
        s = k / count * (len(p) - 3)
        i = min(int(s), len(p) - 4)
        t = s - i
        a, b, c, d = p[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def lerp(table, t):
    """Even interpolation over a list of numbers."""
    s = min(max(t, 0), 1) * (len(table) - 1)
    i = min(int(s), len(table) - 2)
    return table[i] + (table[i + 1] - table[i]) * (s - i)


def frames(path, closed=False):
    out, u = [], None
    for i, p in enumerate(path):
        a = path[i - 1] if i or closed else p
        b = path[(i + 1) % len(path)] if i < len(path) - 1 or closed else p
        w = (b - a).normalized()
        if u is None:
            u = w.cross(V((0, 1, 0)) if abs(w.y) < .9 else V((1, 0, 0)))
        u = (u - w * u.dot(w)).normalized()
        out.append((u, w.cross(u)))
    return out


def tube(path, r, key, n=6, closed=False, lobes=None, cap=True, reps=1):
    path = [V(p) for p in path]
    m = len(path) - 1
    rows = []
    for j, (p, (u, v)) in enumerate(zip(path, frames(path, closed))):
        s = lerp(r, j / m) if isinstance(r, (list, tuple)) else r
        rows.append([p + (u * cos(a) + v * sin(a)) * s * (lobes(j / m, a) if lobes else 1)
                     for a in (tau * i / n for i in range(n))])
    if closed:
        rows.append(rows[0])
    return skin(rows, key, cap and not closed, reps=reps, flow=True)


def circle(p, r, n, u=(1, 0, 0), v=(0, 0, 1), a0=0, a1=tau):
    """Points around a circle. A full turn leaves out the repeated end."""
    full = abs(a1 - a0 - tau) < 1e-6
    return [V(p) + (V(u) * cos(a) + V(v) * sin(a)) * r
            for a in (a0 + (a1 - a0) * i / n for i in range(n if full else n + 1))]


def blade(path, widths, side, thick, key):
    """Diamond section swept along a path: feathers, spikes, crescents, bones of light."""
    path = [V(p) for p in path]
    rows, m = [], len(path) - 1
    for j, p in enumerate(path):
        w = (path[min(j + 1, m)] - path[max(j - 1, 0)]).normalized()
        s = V(side[j] if isinstance(side, list) else side)
        s = (s - w * s.dot(w)).normalized()
        q = lerp(widths, j / m)
        q = q if q > .0011 else 0           # tips close to a point
        t = thick * min(1, q / max(widths) * 1.6)
        rows.append([p - s * q, p - w.cross(s) * t, p + s * q, p + w.cross(s) * t])
    return skin(rows, key, reps=1, flow=True)


def spike(a, b, w, key, side=(1, 0, 0), thick=None):
    blade([a, V(a).lerp(V(b), .3), b], [w * .7, w, 0], side, thick or w * .55, key)


def star(w, h, key, depth=.012, waist=.3, points=4):
    """Raised four-point star in the local xz plane, facing -y."""
    n = points * 2
    ring = [V((cos(a) * w, 0, sin(a) * h)) * (waist if i % 2 else 1) for i in range(n) for a in [tau * i / n]]
    for i in range(n):
        k = key if isinstance(key, str) else key[i % 2]
        face([ring[i - 1], ring[i], (0, -depth, 0)], k)
        face([ring[i], ring[i - 1], (0, depth, 0)], k)


def gem(p, w, h, key, key2=None, n=4, low=1):
    rows = [[V(p) + V((0, 0, -h * low))]] + [[V(p) + V((cos(a) * w, sin(a) * w, 0)) for a in
                                             (tau * i / n for i in range(n))]] + [[V(p) + V((0, 0, h))]]
    for i in range(n):
        a, b = rows[1][i - 1], rows[1][i]
        k = key2 if key2 and i % 2 else key
        face([rows[0][0], b, a], k)
        face([rows[2][0], a, b], k)


def plate(outline, inset, thick, key, rim, place=None):
    """Bevelled flat plate from an (x, z) outline, drawn anticlockwise."""
    place = place or (lambda x, z, d: V((x, d, z)))
    pts = [V((x, z)) for x, z in outline]
    inner = []
    for i, p in enumerate(pts):
        a, b = (p - pts[i - 1]).normalized(), (pts[(i + 1) % len(pts)] - p).normalized()
        q = V((-a.y - b.y, a.x + b.x))
        q = q.normalized() if q.length > 1e-5 else V((-a.y, a.x))
        inner.append(p + q * inset * min(1.7, 1 / max(.5, q.dot(V((-a.y, a.x))))))
    for side in (-1, 1):
        face([place(p.x, p.y, thick * side) for p in inner][::-side], key)
        for i in range(len(pts)):
            face([place(pts[i - 1].x, pts[i - 1].y, 0), place(pts[i].x, pts[i].y, 0),
                  place(inner[i].x, inner[i].y, thick * side), place(inner[i - 1].x, inner[i - 1].y, thick * side)], rim)


def sheet(fn, nu, nv, key, lining=None, gap=.012, reps=3, hem=None):
    """Cloth. fn(u, v) gives a point, u and v in 0..1, v = 0 at the bottom."""
    rows = [[V(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    skin(rows, key, ring=False, reps=reps)
    if lining:
        back = [[p - normal(rows, i, j) * gap for i, p in enumerate(row)] for j, row in enumerate(rows)]
        skin(back, lining, ring=False, reps=reps)
        edge = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)]
        edge += [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
        for (j, i), (j2, i2) in zip(edge, edge[1:] + edge[:1]):
            face([rows[j][i], rows[j2][i2], back[j2][i2]], hem or lining)     # split: hems twist
            face([rows[j][i], back[j2][i2], back[j][i]], hem or lining)
    return rows


def normal(rows, i, j, ring=False):
    n = len(rows[0])
    a, b = ((i - 1) % n, (i + 1) % n) if ring else (max(i - 1, 0), min(i + 1, n - 1))
    du = rows[j][b] - rows[j][a]
    dv = rows[min(j + 1, len(rows) - 1)][i] - rows[max(j - 1, 0)][i]
    q = du.cross(dv)
    return q.normalized() if q.length > 1e-9 else V((0, 0, 1))


def on(rows, u, v, lift=0, ring=False):
    """Matrix sitting on a skinned surface: local -y outward, z up the rows."""
    n, m = len(rows[0]), len(rows) - 1
    x, y = (u % 1) * n if ring else min(max(u, 0), 1) * (n - 1), min(max(v, 0), 1) * m
    i, j = min(int(x), n - 1 if ring else n - 2), min(int(y), m - 1)
    fx, fy, i2 = x - i, y - j, (i + 1) % n
    a, b, c, d = rows[j][i], rows[j][i2], rows[j + 1][i2], rows[j + 1][i]
    p = a.lerp(b, fx).lerp(d.lerp(c, fx), fy)
    out = (b - a).lerp(c - d, fy).cross((d - a).lerp(c - b, fx)).normalized()
    up = (d - a).lerp(c - b, fx)
    up = (up - out * up.dot(out)).normalized()
    side = (-out).cross(up)
    m = Matrix((side, -out, up)).transposed().to_4x4()
    m.translation = p + out * lift
    return m


def oval(profile, key, n=12, power=1, phase=0, fold=0, cap=True):
    """Loft of level ellipses. A row is (z, rx, ry[, cx, cy]); fold may vary by row."""
    rows = []
    for j, (z, rx, ry, *off) in enumerate(profile):
        cx, cy = off or (0, 0)
        f = fold[j] if isinstance(fold, (list, tuple)) else fold
        row = []
        for i in range(n):
            a = tau * i / n + phase
            c, s = cos(a), sin(a)
            k = 1 + f * (-1) ** i
            row.append(V((cx + rx * k * abs(c) ** power * (1 if c > 0 else -1),
                          cy + ry * k * abs(s) ** power * (1 if s > 0 else -1), z)))
        rows.append(row)
    return skin(rows, key, cap)


def leaf(a, b, w, key, bend=(0, 0, 0), side=(1, 0, 0), thick=.1):
    a, b = V(a), V(b)
    blade([a, a.lerp(b, .45) + V(bend), b], [w * .35, w, 0], side, w * thick, key)


def disc(r, key, h=.006, n=12, bevel=.86):
    """Low button facing local -y."""
    with at(R(90, 'X')):
        lat([(-h * .5, r), (h, r * bevel)], key, n)


def arc(r, w, key, a0, a1, n=8, thick=.006):
    """Tapered crescent in the local xz plane."""
    a0, a1 = radians(a0), radians(a1)
    blade(circle((0, 0, 0), r, n, a0=a0, a1=a1), [0, w * .8, w, w * .8, 0], circle((0, 0, 0), 1, n, a0=a0, a1=a1), thick, key)


def cog(r, key, teeth=8, h=.01):
    with at(R(90, 'X')):
        rows = [[V((cos(a), sin(a), 0)) * r * (1 if i % 4 < 2 else .78) + V((0, 0, z)) for i in range(teeth * 4)
                 for a in [tau * (i + .5) / (teeth * 4)]] for z in (-h / 2, h / 2)]
        skin(rows, key)


def flask(p, r, key, hi, tall=1.0, n=7):
    """Round potion bottle: glowing body, brass collar, cork."""
    with at(T(*p)):
        lat([(-r, r * .5), (-r * .5, r * .95), (r * .4 * tall, r * .88), (r * .95 * tall, r * .34)],
            lambda j, i: hi if j == 1 else key, n)
        lat([(r * .9 * tall, r * .44), (r * 1.35 * tall, r * .36)], 'brass', n)
        lat([(r * 1.35 * tall, r * .38), (r * 1.75 * tall, r * .3)], 'walnut_hi', 5)


FLIP = Matrix.Scale(-1, 4, (1, 0, 0))


def pair():
    """Both sides of the body: yields the sign, geometry is authored on +x and mirrored."""
    for s in (1, -1):
        with at(FLIP if s < 0 else Matrix()):
            yield s


def realize():
    """Weld, orient, shade and ground the collected faces. Returns the objects."""
    names = [k for k in SWATCH if any(k == key for _, faces in groups.values() for _, key, _ in faces)]
    mats = paint(names)
    low = min(p.z for _, faces in groups.values() for ps, _, _ in faces for p in ps)
    objects = []
    for name, (origin, faces) in groups.items():
        shift = V((0, 0, low)) + origin
        bm = bmesh.new()
        layer = bm.loops.layers.uv.new('Pigment')
        for ps, key, uv in faces:
            keep = [i for i in range(len(ps)) if (ps[i] - ps[i - 1]).length >= 1e-5]
            ps, uv = [ps[i] for i in keep], uv and [uv[i] for i in keep]
            if len(ps) < 3:
                continue
            f = bm.faces.new([bm.verts.new(p - shift) for p in ps])
            f.normal_update()
            f.material_index = 1 if key in GLOW else 2 if key in SOFT else 0
            f.smooth = key not in GLOW
            if uv is None:  # fit the whole swatch, grain along the longest edge
                axis = max((ps[i] - ps[i - 1] for i in range(len(ps))), key=lambda e: e.length_squared).normalized()
                if axis.z < 0:
                    axis = -axis
                across = f.normal.cross(axis)
                us, vs = [p.dot(across) for p in ps], [p.dot(axis) for p in ps]
                uv = [((u - min(us)) / max(1e-7, max(us) - min(us)), (v - min(vs)) / max(1e-7, max(vs) - min(vs)))
                      for u, v in zip(us, vs)]
            idx = names.index(key)
            for loop, (u, v) in zip(f.loops, uv):
                loop[layer].uv = ((idx % 8 * 64 + 3 + 58 * u) / 512, (idx // 8 * 128 + 4 + 120 * v) / 512)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=2e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.triangulate(bm, faces=bm.faces[:])        # shade what is exported: pleats are not flat
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)
        mesh.set_sharp_from_angle(angle=radians(38))
        ob = bpy.data.objects.new(name, mesh)
        ob.location = origin     # vertices were already lowered to the floor
        bpy.context.collection.objects.link(ob)
        objects.append(ob)
    return objects


# --------------------------------------------------------------------- 1. wizard's cat
def cat():
    group('Body')
    front = (11, 12)
    oval([(0, .12, .15, 0, .06), (.03, .15, .185, 0, .06), (.1, .16, .19, 0, .05), (.18, .145, .165, 0, .025), (.26, .118, .128, 0, -.02),
          (.33, .092, .1, 0, -.05), (.385, .078, .082, 0, -.065), (.42, .07, .07, 0, -.07)],
         lambda j, i: 'fur_lo' if j == 0 else 'fur_hi' if i in front and j > 2 else 'fur', 16, phase=0)
    for s in pair():
        haunch = ball((.118, .06, .112), (.078, .135, .115), 'fur', 11, 6)
        ball((.14, -.085, .026), (.043, .075, .03), 'fur', 8, 4)
        for k in (-1, 0, 1):
            ball((.14 + k * .024, -.145, .02), (.015, .02, .018), 'fur_hi', 5, 3)
        tube(spline([(.05, -.075, .27), (.06, -.125, .16), (.056, -.14, .08), (.056, -.15, .03)], 5), [.05, .044, .034, .03, .034], 'fur', 8)
        ball((.056, -.17, .024), (.038, .05, .027), 'fur_hi', 8, 4)
        for k in (-1, 0, 1):
            ball((.056 + k * .021, -.21, .018), (.013, .016, .016), 'fur_hi', 5, 3)
        # A constellation over each haunch.
        spots = [(.93, .62, .022), (.99, .72, .012), (.9, .48, .012), (.05, .55, .016), (.02, .38, .01)]
        for u, v, r in spots:
            with at(on(haunch, u, v, .002, True)):
                star(r, r * 1.35, 'dust', .005)
    for z, y, w in ((.325, -.138, 3), (.285, -.146, 4), (.24, -.15, 3)):   # chest ruff, laid like shingles
        for i in range(w):
            x = (i - (w - 1) / 2) * .036
            leaf((x, y + abs(x) * .5, z), (x * 1.15, y - .022 + abs(x) * .3, z - .078), .024, 'fur_hi' if (i + w) % 2 else 'lilac', (0, -.016, 0), thick=.35)

    group('Tail', (0, .22, .05))
    path = spline([(0, .2, .05), (.05, .34, .04), (.16, .455, .045), (.285, .44, .1), (.32, .345, .19), (.27, .285, .275), (.2, .3, .3)], 15)
    tube(path, [.04, .036, .036, .037, .04, .04, .03, .003], lambda j, i: 'lilac' if j > 11 else 'fur_hi' if j in (7, 9) else 'fur', 8, reps=2)

    group('Collar', (0, -.06, .37))
    with at(T(0, -.062, .366), R(14, 'X')):
        lat([(-.02, .086), (-.02, .1), (-.012, .105), (.012, .105), (.02, .1), (.02, .086)],
            lambda j, i: 'brass' if j == 2 else 'gold', 18, 1.03)
        for i in range(12):
            a = tau * (i + .5) / 12
            with at(R(degrees(a), 'Z'), T(.107, 0, 0)):
                box((0, 0, 0), (.014, .017, .02), 'gold_hi' if i % 3 == 0 else 'gold', .7)
        with at(T(0, -.12, -.022), R(-8, 'X')):
            cog(.037, 'gold', 8, .014)
            with at(T(0, -.009, 0)):
                cog(.023, 'brass', 6, .01)
            tube([(0, -.004, -.03), (0, -.01, -.048)], .006, 'gold_hi', 5)
            gem((0, -.012, -.078), .024, .032, 'cy', 'cy_hi', 6)
        with at(T(.055, -.103, -.004), R(28, 'Z')):
            cog(.02, 'gold_hi', 6, .012)

    group('Head', (0, -.09, .42))
    with at(T(0, -.095, .458), R(4, 'Y'), R(-5, 'X')):
        ball((0, 0, 0), (.125, .108, .1), 'fur', 14, 8)
        for s in pair():
            ball((.066, -.045, -.034), (.054, .056, .044), 'fur', 8, 5)
            for k, (x, z) in enumerate(((.115, -.03), (.105, -.058))):
                leaf((x - .03, -.03, z), (x + .035, -.012, z - .026), .017, 'fur_hi', side=(0, 0, 1), thick=.5)
            ball((.022, -.106, -.036), (.029, .024, .021), 'fur_hi', 8, 5)
            with at(T(.053, -.09, .01), R(14, 'Z'), R(12, 'Y')):
                ball((0, 0, 0), (.035, .019, .035), 'void', 10, 6)
                ball((0, -.007, 0), (.029, .018, .03), 'au', 10, 6)
                blade([(0, -.024, -.02), (0, -.0285, 0), (0, -.024, .02)], [0, .0075, 0], (1, 0, 0), .003, 'void')
                gem((-.01, -.026, .011), .005, .006, 'au_hi', n=4)
                tube([(-.036, -.012, .013), (-.012, -.024, .03), (.018, -.022, .031), (.04, -.008, .016)], [.006, .012, .012, .004], 'fur_hi', 5)
            for k in range(3):
                tube([(.034, -.118, -.034 - k * .008), (.1, -.125, -.026 - k * .02), (.165, -.1, -.03 - k * .034)], [.0028, .0024, .0008], 'lilac', 3)
            with at(T(.082, .004, .058), R(25, 'Y'), R(-10, 'Z')):
                oval([(-.01, .046, .032), (.03, .038, .026), (.075, .02, .014), (.112, .002, .002)], 'fur', 8)
                with at(T(0, -.034, .006), R(-15, 'X')):
                    plate([(-.029, 0), (.029, 0), (.011, .055), (0, .082), (-.011, .055)], .004, .005, 'plum_hi', 'fur_hi')
        ball((0, -.088, -.058), (.026, .024, .018), 'fur_hi', 7, 4)
        with at(T(0, -.131, -.02)):
            plate([(-.013, .008), (-.006, -.004), (0, -.009), (.006, -.004), (.013, .008), (0, .011)], .003, .007, 'blush', 'blush')

    group('Hat', (0, -.08, .54))
    with at(T(-.008, -.078, .546), R(-15, 'Y'), R(-7, 'X')):
        n = 20
        rows = []
        for r, dz in ((.062, 0), (.128, -.004), (.137, .003), (.13, .009), (.064, .016)):
            rows.append([V((r * cos(a), r * sin(a) * .95, dz + (.02 * cos(2 * a) + .006 * sin(5 * a)) * (r / .137) ** 2)) for a in (tau * i / n for i in range(n))])
        skin(rows, lambda j, i: 'plum' if j == 0 else 'gold' if j in (1, 2) else 'indigo_hi')
        cone = tube(spline([(0, 0, .008), (0, 0, .055), (-.004, .004, .1), (.012, .006, .14), (.05, 0, .165), (.085, -.006, .15)], 8),
                    [.07, .063, .054, .043, .033, .024, .015, .002], lambda j, i: 'indigo_hi' if i % 5 else 'lilac', 12, lobes=lambda t, a: 1 + .05 * sin(3 * a + t * 9))
        lat([(.012, .072), (.016, .076), (.038, .073), (.042, .068)], 'plum_lo', 14)
        lat([(.016, .0775), (.02, .0785), (.022, .077)], 'gold', 14, cap=False)
        with at(T(0, -.078, .029)):
            star(.02, .028, 'gold_hi', .009)
        tube([(.085, -.006, .15), (.09, -.008, .128)], .0022, 'gold', 4)
        with at(T(.09, -.01, .112)):
            star(.012, .018, 'cy_hi', .006)
        for a, z, r in ((-60, .078, .01), (-128, .09, .008), (-20, .06, .008)):
            q = radians(a)
            with at(T(.062 * cos(q), .062 * sin(q), z), R(a + 90, 'Z')):
                star(r, r * 1.4, 'dust', .004)


# --------------------------------------------------------------------- 2. sporeling sprite
def sporeling():
    rng = random.Random(5)
    group('Body')
    for s in pair():
        tube([(.062, 0, .16), (.075, -.01, .08), (.08, -.025, .035)], [.05, .042, .046], 'stem_lo', 8)
        ball((.082, -.05, .034), (.052, .078, .036), 'moss', 9, 5)
        leaf((.06, -.04, .066), (.1, -.145, .045), .034, 'moss_hi', (0, 0, .02), (1, 0, 0), .3)
        for k in range(3):      # rooty toes
            tube([(.055 + k * .027, -.1, .02), (.05 + k * .033, -.145, .012)], [.013, .003], 'stem_lo', 5)
    oval([(.1, .075, .07), (.125, .125, .115), (.19, .152, .14), (.27, .148, .135), (.35, .135, .125), (.44, .138, .13), (.52, .12, .112), (.58, .09, .085)],
         lambda j, i: 'stem_lo' if j < 2 else 'stem', 16)
    # Leaf skirt.
    for i in range(11):
        a = tau * i / 11
        c, s = cos(a), sin(a)
        leaf((.135 * c, .125 * s, .21), (.2 * c, .19 * s, .095 + .02 * (i % 2)), .046, ('moss', 'leaf', 'moss_lo')[i % 3], (.035 * c, .035 * s, .012), (-s, c, 0), .18)

    group('Face', (0, -.12, .42))
    for s in pair():
        with at(T(.058, -.112, .447), R(24, 'Z')):
            ball((0, 0, 0), (.036, .017, .044), 'void', 10, 6)
            ball((0, -.007, -.001), (.03, .016, .037), 'au', 10, 6)
            ball((-.009, -.02, .014), (.009, .005, .011), 'au_hi', 6, 4)
            tube([(-.022, -.008, .061), (.006, -.014, .062), (.034, -.002, .046)], [.003, .008, .002], 'stem_lo', 5)
        with at(T(.092, -.096, .402), R(44, 'Z')):
            disc(.019, 'blush', .006, 8)
    tube(spline([(-.028, -.132, .411), (-.013, -.138, .397), (.013, -.138, .397), (.028, -.132, .411)], 6), [.002, .006, .006, .002], 'ink', 5)

    group('Capelet', (0, 0, .33))
    for tier, (z, n, r0, r1, drop, w) in enumerate(((.318, 12, .13, .215, .115, .056), (.336, 10, .115, .185, .08, .05))):
        for i in range(n):
            a = tau * (i + .5 * tier) / n + .13
            c, s = cos(a), sin(a)
            q = 1.0 + .1 * rng.uniform(-1, 1)
            leaf((r0 * c, r0 * s, z), (r1 * q * c, r1 * q * s, z - drop * q), w, ('moss_hi', 'moss', 'leaf', 'moss_lo', 'moss')[(i * 2 + tier) % 5],
                 (.036 * c, .036 * s, .024), (-s, c, .1), .16)
    tube(circle((0, 0, .334), .13, 16, v=(0, .95, 0)), .017, 'moss_hi', 6, closed=True)
    for k in range(9):          # moss tufts on the collar
        a = tau * k / 9 + .3
        ball((.135 * cos(a), .128 * sin(a), .34), (.026, .026, .018), 'moss_hi' if k % 2 else 'leaf', 6, 3)
    with at(T(0, -.152, .33)):
        cog(.021, 'gold', 6, .012)
        gem((0, -.01, 0), .011, .014, 'cy', 'cy_hi')

    group('Arms', (0, 0, .3))
    tube(spline([(-.12, -.02, .3), (-.2, -.05, .265), (-.255, -.12, .29), (-.272, -.165, .335)], 6), [.033, .029, .026, .028], 'stem', 7)
    ball((-.276, -.178, .352), (.034, .032, .034), 'stem', 7, 4)
    for k in range(3):
        tube([(-.29, -.2 + k * .012, .33 + k * .02), (-.262, -.222 + k * .006, .333 + k * .02), (-.246, -.2, .338 + k * .02)], [.011, .012, .009], 'stem', 5)
    tube(spline([(.12, -.02, .3), (.2, -.03, .25), (.255, -.06, .285), (.28, -.08, .345)], 6), [.033, .029, .026, .026], 'stem', 7)
    ball((.284, -.084, .364), (.032, .028, .034), 'stem', 7, 4)
    for k in range(4):          # open, waving
        t = (k - 1.3) * .42
        tube([(.284 + .02 * sin(t), -.086, .378), (.284 + .062 * sin(t), -.092, .378 + .05 * cos(t))], [.012, .008], 'stem', 5)

    group('AcornLantern', (-.4, -.24, .5))
    stick = spline([(-.262, -.185, .24), (-.28, -.2, .35), (-.31, -.225, .46), (-.37, -.245, .515), (-.42, -.25, .495)], 8)
    tube(stick, [.013, .014, .012, .011, .006], 'walnut', 6)
    leaf((-.31, -.225, .46), (-.27, -.29, .51), .022, 'leaf', side=(0, 0, 1))
    tube([(-.418, -.25, .497), (-.424, -.25, .46)], .003, 'gold', 4)
    with at(T(-.424, -.25, .375)):
        tube(circle((0, 0, .076), .012, 8), .004, 'gold', 4, closed=True)
        lat([(.02, .054), (.024, .062), (.042, .056), (.058, .036), (.066, .012)], lambda j, i: 'walnut_hi' if (i + j) % 2 else 'walnut', 10)
        lat([(-.068, .003), (-.056, .012), (-.036, .036), (-.008, .048), (.022, .047)], lambda j, i: 'au_hi' if j == 2 else 'au', 10)
        for k in range(5):
            a = tau * k / 5
            tube([(.05 * cos(a), .05 * sin(a), .022), (.052 * cos(a), .052 * sin(a), -.008), (.038 * cos(a), .038 * sin(a), -.038), (.004 * cos(a), .004 * sin(a), -.066)], .0045, 'gold', 4)

    group('Cap', (0, 0, .55))
    with at(T(0, .012, .55), R(5, 'Y'), R(-9, 'X')):
        n = 26
        prof = [(.05, .1, 0), (.02, .2, 0), (-.022, .325, 1), (-.012, .352, 1), (.03, .362, 1), (.095, .345, .8), (.17, .3, .5), (.245, .228, .3), (.3, .145, .1), (.33, .065, 0), (.338, .004, 0)]
        rows = []
        for z, r, w in prof:
            rows.append([V((r * cos(a) * (1 + .025 * w * sin(3 * a + 1)), r * sin(a) * (1 + .025 * w * sin(3 * a + 1)), z + w * .02 * sin(4 * a + .6))) for a in (tau * i / n for i in range(n))])
        tones = ['cap_low', 'cap_rim', 'cap_rim', 'cap_low', 'cap_low', 'cap_mid', 'cap_mid', 'cap_top', 'cap_top', 'cap_top']
        skin(rows, lambda j, i: ('stem' if i % 2 else 'cap_rim') if j < 2 else tones[j])
        dome = rows[3:]
        for u, v, r in ((.745, .34, .058), (.655, .54, .036), (.83, .56, .042), (.9, .27, .046), (.6, .24, .042), (.99, .5, .05), (.05, .22, .036), (.13, .5, .052),
                        (.24, .3, .06), (.35, .54, .044), (.43, .28, .054), (.52, .46, .05), (.74, .74, .03), (.69, .15, .02), (.81, .16, .022), (.55, .12, .02), (.33, .13, .024)):
            with at(on(dome, u, v, -.004, True)):
                with at(R(90, 'X')):
                    lat([(-.012, r), (.006, r * .93), (.013, r * .55)], lambda j, i: 'cy' if j < 1 else 'cy_hi', 9)
        for x, y, z, h, r in ((-.2, -.17, .2, .075, .042), (-.265, -.1, .13, .055, .03), (.17, .13, .24, .08, .045)):     # little ones growing on top
            with at(T(x, y, z), R(degrees(x) * .9, 'Y'), R(-degrees(y) * .7, 'X')):
                tube([(0, 0, -.02), (0, 0, h * .6)], [.012, .009], 'stem', 6)
                lat([(h * .5, r * .5), (h * .46, r), (h * .62, r * .95), (h * .9, r * .55), (h, r * .08)], lambda j, i: 'cap_rim' if j == 0 else 'cap_top', 9)
    group('Spores', (0, 0, .5))
    for i in range(7):
        a = 2.1 * i + .4
        gem((.4 * cos(a), .1 + .2 * sin(a), .2 + .07 * i), .008 + .003 * (i % 3), .011 + .004 * (i % 3), 'cy_hi' if i % 2 else 'vi_hi')


# --------------------------------------------------------------------- 3. voidglass hollow knight
def knight():
    rng = random.Random(8)
    plates = lambda j, i: 'slate_hi' if i % 5 == 0 else 'slate'
    group('Legs')
    for s in pair():
        hip, knee, ankle = V((.125, .01, .98)), V((.185, -.04, .56)), V((.215, .02, .12))
        tube([hip, hip.lerp(knee, .5) + V((.012, -.012, 0)), knee], [.105, .112, .082], plates, 9)
        tube([knee, knee.lerp(ankle, .35) + V((.004, .012, 0)), ankle], [.078, .098, .066], plates, 9)
        blade([knee + V((0, -.08, -.03)), knee.lerp(ankle, .4) + V((0, -.095, 0)), ankle + V((0, -.075, .03))], [.012, .026, .012], (1, 0, 0), .016, 'gold')
        with at(T(*ankle), R(-4, 'Y')):
            lat([(.0, .088), (.02, .094), (.045, .08)], 'gold', 9, 1.1, cap=False)
        with at(T(*knee), R(-8, 'X')):
            ball((0, -.012, 0), (.092, .09, .095), 'slate_hi', 8, 4)
            blade([(0, -.075, -.075), (0, -.118, .0), (0, -.12, .06), (0, -.15, .17)], [.012, .045, .038, 0], (1, 0, 0), .025, 'gold')
        rows = [[(ankle.x + dx + a * w, y, b * h) for a, b in ((-1, 0), (1, 0), (1, .5), (.4, 1), (-.4, 1), (-1, .5))]
                for y, w, h, dx in ((.13, .045, .08, 0), (.08, .068, .14, 0), (-.01, .078, .165, 0), (-.09, .082, .11, .005), (-.17, .06, .07, .012), (-.25, .008, .03, .02))]
        skin(rows, lambda j, i: 'gold' if j == 3 else 'slate_hi' if i == 3 else 'slate_lo' if j % 2 else 'slate')

    group('Skirt', (0, 0, 1))
    lat([(.96, .2), (.975, .215), (1.03, .205), (1.045, .19)], lambda j, i: 'strap' if j != 1 else 'leather', 16, .8)
    with at(T(0, -.172, 1.0)):
        cog(.05, 'gold', 6, .02)
        gem((0, -.02, 0), .02, .03, 'cy', 'cy_hi')
    for tier, (z, deep, r) in enumerate(((.97, .2, .2), (.985, .12, .215))):
        for i in range(8):
            a = tau * (i + .5 * tier) / 8
            if tier == 0 and abs(sin(a) + 1) < .1:
                continue
            with at(T(r * cos(a), r * .8 * sin(a), z), R(degrees(a) + 90, 'Z'), R(-15 - 5 * tier, 'X')):
                plate([(-.075, .01), (-.086, -deep * .7), (0, -deep * 1.15), (.086, -deep * .7), (.075, .01)], .013, .011, 'slate' if tier else 'slate_lo', 'gold' if tier else 'slate_hi')
    ends = [.42, .33, .46, .3, .43, .35, .47]

    def tabard(u, v):
        z = ends[round(u * 6)] + (.97 - ends[round(u * 6)]) * v
        x, k = 2 * u - 1, 1 - v
        return (x * (.1 + .04 * k), -.17 - .06 * k + .03 * x * x - .014 * cos(x * 8) * k, z)
    sheet(tabard, 6, 3, lambda j, i: 'night_lo' if j == 0 else 'dust' if i in (0, 5) and j > 1 else 'night_hi', 'night_lo')

    group('Torso', (0, 0, 1.05))
    chest = oval([(1.0, .165, .125), (1.08, .155, .12), (1.17, .19, .15), (1.3, .235, .178, 0, -.01), (1.42, .25, .175, 0, -.005), (1.5, .215, .145), (1.56, .12, .1)],
                 lambda j, i: 'slate_lo' if j == 0 else 'slate_hi' if i in (13, 14) else 'slate', 18, .9)
    for s in pair():       # gothic ribs of gilt over the breastplate
        for (u0, v0), (u1, v1), (u2, v2) in (((.755, .3), (.81, .5), (.9, .74)), ((.757, .42), (.8, .6), (.86, .82))):
            pts = [on(chest, u, v, .004, True).translation for u, v in ((u0, v0), (u1, v1), (u2, v2))]
            tube(spline(pts, 4), [.005, .012, .013, .005], 'gold', 4)
        for u, v, u2, v2 in ((.93, .5, .955, .7), (.94, .64, .9, .56), (.955, .7, .985, .78)):      # light leaking through the cracks
            p, q = (on(chest, a, b, .003, True).translation for a, b in ((u, v), (u2, v2)))
            blade([p, p.lerp(q, .5) + V((.006, 0, .008)), q], [.001, .008, .001], (1, 0, .4), .007, 'cy')
    with at(on(chest, .75, .72, .006, True)):
        star(.035, .06, ('cy', 'cy_hi'), .02)
    lat([(1.5, .165), (1.525, .175), (1.6, .135), (1.65, .15), (1.655, .135)], lambda j, i: 'gold' if j in (0, 3) else 'slate', 10, .92, fold=.03, cap=False)

    group('Head', (0, -.02, 1.6))
    with at(T(0, -.035, 1.735), R(7, 'X')):
        oval([(-.13, .07, .085), (-.09, .1, .118), (-.02, .122, .142), (.05, .126, .146), (.11, .108, .128), (.16, .066, .085), (.185, .004, .006)],
             lambda j, i: 'slate_hi' if i % 7 == 3 else 'slate', 14, .92, tau / 28)
        # Black slot, blazing slit, and the folded beak of the visor around it.
        for key, r, lift, z in (('void', .03, 0, 0), ('cy', .0155, .012, 0), ('cy_hi', .007, .025, 0)):
            tube([(-.106 + lift * .4, -.09 - lift, .04 + z), (-.055, -.146 - lift, .028 + z), (0, -.17 - lift, .012 + z), (.055, -.146 - lift, .028 + z), (.106 - lift * .4, -.09 - lift, .04 + z)],
                 [r * .3, r, r * 1.1, r, r * .3], key, 6 if key == 'void' else 4)
        for s in pair():
            skin([[(0, -.215, -.028), (.0, -.182, -.15), (0, -.12, -.15), (0, -.12, -.02)],
                  [(.062, -.172, -.004), (.05, -.146, -.135), (.05, -.1, -.13), (.062, -.1, -.01)],
                  [(.128, -.075, .018), (.1, -.062, -.105), (.09, -.05, -.1), (.115, -.05, .01)]], lambda j, i: 'gold' if i == 3 else 'slate_hi' if j == 0 else 'slate')
            for k in range(3):
                x = .02 + k * .024
                blade([(x, -.205 + x * .62, -.05), (x, -.192 + x * .62, -.085), (x * .95, -.182 + x * .62, -.115)], [.001, .005, .001], (1, .6, 0), .004, 'void')
            tube([(0, -.196, .058), (.06, -.16, .078), (.13, -.075, .088)], [.02, .017, .012], 'gold', 5)
            # Horns sweep out, then up like a crescent.
            path = spline([(.1, .0, .085), (.19, .0, .085), (.275, -.01, .15), (.305, -.03, .255), (.265, -.05, .37)], 8)
            tube(path, [.046, .043, .037, .027, .015, .002], lambda j, i: 'slate_lo' if j < 2 else 'horn', 6)
            tube([path[1].lerp(path[2], .4), path[1].lerp(path[2], .9)], .046, 'gold', 8)
            tube([path[4], path[4].lerp(path[5], .3)], .034, 'gold', 7)
            spike((.1, .04, .1), (.17, .1, .22), .024, 'slate_hi', (0, 1, 0))
        blade([(0, -.18, .07), (0, -.135, .16), (0, -.03, .235), (0, .1, .21), (0, .15, .1)], [.012, .03, .045, .035, .005], (0, .5, 1), .012, 'gold')

    for s in (1, -1):
        group('Pauldron' + ('L' if s > 0 else 'R'), (s * .3, 0, 1.48))
        with at(FLIP if s < 0 else Matrix(), T(.315, 0, 1.455), R(24, 'Y')):
            for j, (z, r) in enumerate(((-.2, .125), (-.115, .15), (-.02, .175))):
                top = [(z + .1, r * .8), (z + .15, r * .4), (z + .163, .004)] if j == 2 else [(z + .09, r * .84)]
                lat([(z, r * .92), (z + .008, r * 1.04), (z + .034, r)] + top, lambda q, i, j=j: 'gold' if q == 0 else 'slate_hi' if i % 3 == 0 else 'slate' if j else 'slate_lo',
                    10, 1.1, 0, .03, cap=False)
            for k, (x, y, h, lean) in enumerate(((.04, -.04, .19, .1), (.09, .035, .25, .17), (-.03, .04, .14, .02))):       # voidglass growing through
                spike((x, y, .06), (x + lean, y * 1.2, .09 + h), .034, ('glass_hi', 'cy', 'glass')[k], (.6, 1, 0), .026)
            with at(T(.03, -.182, .03), R(12, 'Z')):
                arc(.045, .016, 'gold_hi', 130, 410, 7, .012)

    group('Arms', (0, 0, 1.4))
    for s, hand in ((1, V((.015, -.385, 1.262))), (-1, V((-.012, -.385, 1.165)))):
        shoulder, elbow = V((s * .33, 0, 1.42)), V((s * .43, -.13, 1.16))
        wrist = hand + V((s * .085, .045, -.015))
        tube([shoulder, elbow], [.075, .066], 'slate_lo', 8)
        ball(elbow, (.076, .076, .08), 'slate_hi', 7, 4)
        spike(elbow + V((s * .02, .04, 0)), elbow + V((s * .12, .15, .03)), .036, 'gold', (0, 0, 1))
        tube([elbow, elbow.lerp(wrist, .3), elbow.lerp(wrist, .8), elbow.lerp(wrist, .84)], [.06, .074, .062, .08], lambda j, i: 'gold' if j == 2 else plates(j, i), 9)
        ball(hand + V((s * .035, .012, 0)), (.055, .056, .044), 'slate', 8, 4)
        for i in range(4):
            z = hand.z + .032 - i * .021
            tube([(hand.x + s * .045, hand.y - .03, z), (hand.x + s * .005, hand.y - .056, z), (hand.x - s * .038, hand.y - .038, z), (hand.x - s * .046, hand.y, z)],
                 [.0145, .016, .0145, .011], 'slate_hi' if i % 2 else 'slate', 4)
        tube([(hand.x + s * .03, hand.y + .04, hand.z + .025), (hand.x - s * .02, hand.y + .048, hand.z + .015)], [.016, .011], 'slate', 5)

    group('Greatsword', (0, -.385, 1.1))
    with at(T(0, -.385, 0)):
        tube([(0, 0, 1.04), (0, 0, 1.33)], .021, 'strap', 7)
        lat([(1.325, .024), (1.335, .036), (1.35, .036), (1.36, .02)], 'gold', 8)
        gem((0, 0, 1.4), .036, .055, 'cy', 'cy_hi', 6, .75)
        for s in pair():
            blade(spline([(0, 0, 1.03), (.12, 0, 1.03), (.21, 0, 1.075), (.27, 0, 1.17)], 6), [.034, .034, .028, 0], (0, 0, 1), .03, 'gold')
            spike((.12, 0, 1.03), (.17, 0, .93), .024, 'brass')
        ball((0, 0, 1.03), (.056, .045, .056), 'brass', 8, 5)
        for f in (-1, 1):
            gem((0, f * .042, 1.03), .025, .034, 'cy', 'cy_hi')
        left = [(.0, .0), (-.055, .12), (-.035, .2), (-.105, .33), (-.075, .42), (-.12, .6), (-.085, .68), (-.125, .86), (-.07, 1.0)]
        right = [(.07, 1.0), (.105, .9), (.075, .8), (.135, .7), (.09, .55), (.11, .42), (.065, .32), (.085, .2), (.03, .1)]
        outline = left[:1] + right[::-1] + left[:0:-1]
        plate(outline, .017, .028, 'glass', 'cy')
        for f in (-1, 1):       # facets riding the spine of the blade
            for x, z0, z1, w, k in ((-.02, .62, .98, .034, 'glass_hi'), (.018, .4, .8, .03, 'glass_lo'), (-.012, .2, .56, .028, 'glass_hi'), (.0, .07, .32, .02, 'glass_lo')):
                blade([(x, f * .028, z0), (x + .004, f * .036, (z0 + z1) / 2), (x, f * .028, z1)], [0, w, 0], (1, 0, 0), .012, k)
            tube([(.004, f * .044, .95), (-.018, f * .046, .8), (.014, f * .048, .66), (-.012, f * .046, .5), (.012, f * .044, .36), (0, f * .038, .2)], [.004, .008, .006, .008, .005, .001], 'cy_hi', 4)
        for k in range(5):      # the flagstones answer in kind
            a = tau * k / 5 + .4
            c, s = cos(a), sin(a)
            h = .1 + .06 * (k % 3)
            spike((.05 * c, .05 * s, 0), (.11 * c, .1 * s, h), .024, ('glass_hi', 'cy', 'glass')[k % 3], (-s, c, 0))

    group('Cape', (0, .12, 1.48))
    rag = [rng.uniform(.06, .3) - .05 * (i % 2) for i in range(15)]

    def cape(u, v):
        x, z = 2 * u - 1, rag[round(u * 14)]
        k = 1 - v
        fold = (.03 * sin(x * 16) + .02 * sin(x * 7 + 1)) * k ** .6
        return (x * (.27 + .3 * k ** .8) + .04 * k, .12 + .24 * k ** .9 - .09 * x * x * (1 - .4 * k) + fold, z + (1.52 - z) * v)
    cloak = sheet(cape, 14, 5, lambda j, i: 'night_lo' if j == 0 else 'night_hi' if i % 4 == 1 else 'night', lambda j, i: 'plum_lo' if j else 'night_lo', .014, hem='night_lo')
    with at(on(cloak, .5, .66, -.022), R(180, 'Z')):
        arc(.12, .035, 'dust', -50, 230, 10, .008)
        star(.035, .06, 'dust', .008)
    for s in pair():
        with at(T(.185, -.12, 1.52), R(26, 'Z')):
            disc(.034, 'gold', .02, 10, .7)
        for k in range(2):
            x = .36 + .07 * k
            blade([(x, .12, 1.0 - .2 * k), (x + .06, .16, .7 - .2 * k), (x + .1 + .05 * k, .15, .42 - .14 * k)], [.045, .055, .002], (1, .5, 0), .01, 'night')


# --------------------------------------------------------------------- 4. grimoire mimic
def grimoire():
    rng = random.Random(3)
    tilt = [T(0, .02, .665), R(-9, 'X'), R(-4, 'Y')]
    H = .29                             # half height of the boards

    for s in (1, -1):
        name = 'L' if s > 0 else 'R'
        lift = 4 if s > 0 else -3        # one board caught mid flap
        hinge = [FLIP if s < 0 else Matrix(), T(.045, .1, 0), R(-27 if s > 0 else -33, 'Z'), R(-lift, 'Y')]
        with at(*tilt):
            with at(*hinge):
                group('Cover' + name, tuple(stack[-1].translation))
                W = .425
                board = [(0, -H), (.12, -H - .006), (.3, -H + .004), (W, -H - .012), (W + .006, -.1), (W - .008, .1), (W + .008, H + .014), (.28, H - .002), (0, H)]
                plate(board, .016, .016, 'wine', 'leather')
                for f in (-1, 1):
                    with at(T(0, f * .017, 0)):
                        inset = [(.05, -H + .05), (W - .05, -H + .05), (W - .05, H - .05), (.05, H - .05)]
                        for a, b in zip(inset, inset[1:] + inset[:1]):
                            tube([(a[0], 0, a[1]), (b[0], 0, b[1])], .006, 'gold', 4)
                # Gilt corners, and studs on the outer face.
                for z in (-1, 1):
                    for f in (-1, 1):
                        with at(T(W + .012, f * .01, z * (H + .014))):
                            plate([(-.13, 0), (-.085, -z * .035), (-.05, -z * .05), (-.035, -z * .085), (0, -z * .13), (.004, z * .004)][::z], .008, .017, 'gold', 'gold_hi')
                    spike((W - .01, 0, z * H), (W + .055, -.02, z * (H + .06)), .025, 'gold', (0, 1, 0))
                with at(T(.22, .02, 0), R(180, 'Z')):
                    arc(.085, .026, 'gold', -50, 230, 10, .012)
                    star(.03, .05, 'gold_hi', .012)
                    for q in range(4):
                        with at(T(.13 * (1 if q % 2 else -1), 0, .17 * (1 if q > 1 else -1))):
                            star(.018, .028, 'gold', .008)

                group('Pages' + name, tuple(stack[-1].translation))
                # Cross-section of a well-thumbed block, swelling near the gutter.
                sec = [(.0, -.018), (.375, -.018), (.38, -.05), (.33, -.082), (.24, -.108), (.14, -.118), (.05, -.1), (.0, -.05)]
                rows = []
                for q in range(6):
                    z = (q / 5 * 2 - 1) * (H - .022)
                    rows.append([(x + (.006 * (-1) ** q if x > .3 else 0), y, z) for x, y in sec])
                skin(rows, lambda j, i: 'page_lo' if i in (0, 1) else 'page', reps=4)
                for k in range(3):       # leaf edges
                    y = -.028 - k * .011
                    for z in (-1, 1):
                        tube([(.03, y, z * (H - .02)), (.36, y, z * (H - .02))], .0035, 'page_lo', 3)
                # Text in two inks. Some of it is lit.
                for row in range(7):
                    z = .185 - row * .06
                    a, b = .11 + .012 * (row % 3), .3 - .035 * ((row * 2 + s) % 3)
                    face_y = lambda x: -.1205 + max(0, x - .14) ** 1.35 * .42
                    key = 'cy' if row in (1, 4) else 'ink'
                    tube([(a, face_y(a), z), ((a + b) / 2, face_y((a + b) / 2) - .002, z), (b, face_y(b) - .002, z)], .0055, key, 3)
                # Brass teeth, long ones at the corners, curling into the bite.
                for q in range(8):
                    z = (q / 7 * 2 - 1) * (H - .04)
                    l = .115 if q in (0, 7) else .085 if q % 2 else .065
                    base = V((.352, -.062, z))
                    blade([base, base + V((.004, -l * .6, -z * .06)), base + V((-l * .55, -l * 1.15, -z * .2))], [.024, .019, 0], (0, .2, 1), .017, 'gold' if q % 2 else 'brass')
                for z in (-1, 1):
                    for q in range(3):
                        base = V((.1 + q * .085, -.085, z * (H - .035)))
                        blade([base, base + V((0, -.045, 0)), base + V((-.01, -.082, -z * .04))], [.02, .015, 0], (1, 0, 0), .014, 'brass' if q % 2 else 'gold')

    with at(*tilt):
        group('Spine', (0, .12, .74))
        oval([(-H - .01, .068, .036, 0, .105), (-H + .01, .076, .044, 0, .105), (0, .07, .046, 0, .108), (H - .01, .076, .044, 0, .105), (H + .01, .068, .036, 0, .105)], 'leather', 12)
        for z in (-.2, -.07, .07, .2):
            tube([(-.076, .1, z), (-.05, .142, z), (0, .16, z), (.05, .142, z), (.076, .1, z)], .013, 'gold', 5)

        group('Eye', (0, -.05, .74))
        ball((0, .015, .008), (.126, .085, .13), 'wine', 12, 6)
        with at(T(0, -.04, .005)):
            ball((0, 0, 0), (.098, .08, .098), 'au', 14, 9)
            with at(T(0, -.066, 0)):
                disc(.064, 'au_hi', .018, 14, .8)
                blade([(0, -.017, -.056), (0, -.026, 0), (0, -.017, .056)], [0, .019, 0], (1, 0, 0), .006, 'void')
                ball((-.028, -.02, .03), (.011, .006, .013), 'page', 6, 4)
            # Creased lids, scowling.
            for z, r in ((1, .034), (-1, .017)):
                for s in pair():
                    tube(spline([(0, -.088, z * .068 - (.014 if z > 0 else 0)), (.05, -.078, z * .078 + (.012 if z > 0 else 0)), (.1, -.036, z * .062 + (.02 if z > 0 else 0)), (.122, .0, z * .01)], 6),
                         [r * .8, r * .8, r * .7, r * .3], 'plum' if z > 0 else 'wine_hi', 6)
            for s in pair():
                blade([(.02, -.11, .085), (.08, -.1, .125), (.135, -.06, .185)], [.012, .022, 0], (0, .3, 1), .014, 'gold')
        group('Tongue', (0, -.04, .5))
        path = spline([(.0, -.02, -.17), (.012, -.11, -.225), (-.012, -.155, -.29), (.02, -.165, -.355), (.045, -.2, -.385)], 8)
        blade(path, [.03, .036, .034, .032, .036, .004], (1, .1, 0), .008, 'wine_hi')

    group('Swirl', (0, 0, .2))
    # A ribbon of pages winding up from the floor to carry the book.
    n, m = 34, 2
    for strand in range(2):
        def ribbon(u, v, strand=strand):
            a = strand * pi + u * tau * 1.15
            r = .29 - .2 * u + .05 * sin(u * pi)
            z = .008 + .35 * u ** 1.15
            flare = v - .5
            return (r * cos(a) * (1 + .16 * flare), .02 + r * sin(a) * (1 + .16 * flare) * .85, z + v * (.05 + .075 * sin(pi * min(1, u * 1.15 + .06))))
        band = sheet(ribbon, n // 2 + 3, m, lambda j, i: 'page_lo' if j == 0 and i % 4 == 0 else 'page', 'page_lo', .006, 6)
        for k in range(6):
            with at(on(band, .1 + k * .135, .55, .003)):
                blade([(-.014, 0, -.018), (-.013, 0, .018), (.012, 0, .01), (.015, 0, -.016)], [.003, .004, .004, .003], (0, 1, 0), .0045, 'cy' if k % 2 else 'ink')
    group('LooseLeaves', (0, 0, .3))
    for k in range(9):
        a = k * 2.4 + .5
        r, z = (.3 - .012 * k, .05 + .04 * k)
        with at(T(r * cos(a), r * sin(a) * .8, z), R(degrees(a) + 90 + rng.uniform(-20, 20), 'Z'), R(rng.uniform(-35, 35), 'Y'), R(rng.uniform(-40, 10), 'X')):
            w, h = .045, .06
            sheet(lambda u, v: ((u * 2 - 1) * w, .018 * cos((u * 2 - 1) * 1.4) + .012 * v, (v * 2 - 1) * h), 3, 1, 'page', 'page_lo', .004)
            tube([(-.028, .006, .02), (.026, .006, .02)], .003, 'ink', 3)
    lat([(0, .2), (.006, .2), (.01, .185)], 'plum_lo', 20)
    tube(circle((0, 0, .012), .17, 20, v=(0, 1, 0)), .006, 'au', 4, closed=True)
    tube(circle((0, 0, .012), .125, 16, v=(0, 1, 0)), .004, 'cy', 4, closed=True)
    lat([(.0, .05), (.05, .034), (.2, .018), (.36, .03)], lambda j, i: 'au' if i % 2 else 'au_hi', 6)


# --------------------------------------------------------------------- 5. alchemist elder
def elder():
    rng = random.Random(21)
    group('Dress')
    n = 22
    folds = [.035, .045, .03, .015, 0, 0, 0, 0]
    oval([(.035, .295, .275), (.08, .295, .275), (.3, .25, .235), (.6, .212, .2), (.84, .178, .165), (1.0, .19, .17, 0, -.005), (1.14, .185, .155, 0, -.015), (1.25, .11, .1, 0, -.04)],
         lambda j, i: 'dust' if j == 0 else 'plum_hi' if i % 7 == 2 else 'plum', n, fold=folds)
    for s in pair():
        ball((.105, -.255, .042), (.062, .1, .045), 'leather', 8, 4)

    def apron(u, v):
        x, k = 2 * u - 1, 1 - v
        a = x * (.62 + .1 * k) - pi / 2
        rx, ry = .19 + .112 * k ** .8, .178 + .108 * k ** .8
        f = 1.03 + .03 * cos(x * 14) * k
        return (rx * f * cos(a), ry * f * sin(a), .84 - .64 * k + .035 * x * x * k)
    skirt = sheet(apron, 8, 3, lambda j, i: 'sage' if j == 0 else 'linen', 'linen_lo', .008)
    for u, k in ((.25, 'moss'), (.5, 'moss_hi'), (.75, 'moss')):       # herb sprigs embroidered along the hem
        with at(on(skirt, u, .33, .004)):
            for t in (-1, 0, 1):
                leaf((0, 0, -.03), (t * .034, -.003, .035 - .014 * abs(t)), .011, k, side=(1, 0, 0), thick=.3)
    with at(on(skirt, .27, .74, .004)):       # patched pocket stuffed with cuttings
        plate([(-.045, -.045), (.045, -.045), (.05, .035), (-.05, .035)], .008, .012, 'sage', 'linen_lo')
        for t in (-1, 0, 1):
            leaf((t * .02, -.004, .02), (t * .042, -.02, .1 - .015 * abs(t)), .017, 'leaf' if t else 'moss_hi', thick=.3)

    group('PotionBelt', (0, 0, .87))
    lat([(.835, .19), (.842, .202), (.888, .204), (.895, .192)], lambda j, i: 'strap' if j != 1 else 'leather', 12, .93)
    with at(T(0, -.196, .866)):
        plate([(-.036, -.03), (.036, -.03), (.036, .03), (-.036, .03)], .01, .012, 'brass', 'gold')
    for deg, r, key, hi, tall, drop in ((-130, .041, 'cy', 'cy_hi', 1, .1), (-108, .032, 'vi', 'vi_hi', 1.3, .085), (-72, .036, 'gr', 'gr_hi', 1, .09), (-48, .032, 'au', 'au_hi', 1.4, .085), (-22, .036, 'cy', 'cy_hi', 1, .09)):
        a = radians(deg)
        p = V((.232 * cos(a), .218 * sin(a), .866 - drop))
        tube([(p.x * .92, p.y * .92, .85), (p.x, p.y, p.z + r * 1.25 * tall)], .007, 'strap', 4)
        flask(p, r, key, hi, tall)

    group('Shawl', (0, 0, 1.15))
    m = 18

    def wrap(drop, spread, seed):
        def fn(u, v):
            a = -pi / 2 + .16 + u * (tau - .32)
            k = 1 - v
            back = .5 - .5 * cos(u * tau)         # deepest behind
            r = .105 + (.17 + .035 * back) * spread * k ** .75 * (1 - .12 * cos(2 * a) * -1)
            z = 1.255 - (drop + .13 * back) * k ** 1.15 - (.03 * (round(u * m) % 2) if v == 0 else 0)
            return (r * 1.08 * cos(a), -.03 + .035 * k + r * .92 * sin(a), z + .01 * sin(u * 31 + seed) * k)
        return fn
    low = sheet(wrap(.34, 1.05, 0), m, 3, lambda j, i: 'moss_lo' if j == 0 else 'moss_hi' if i % 5 == 1 else 'moss', 'moss_lo', .012)
    sheet(wrap(.17, .84, 2), m, 2, lambda j, i: 'moss_hi' if (i + j) % 3 else 'leaf')
    for i in range(10):         # tufts and leaves caught in the weave
        u, v = rng.random(), rng.choice([.02, .05, .3, .45])
        with at(on(low, u, v, .004)):
            if i % 2:
                ball((0, 0, 0), (.026, .016, .02), 'moss_hi', 5, 3)
            else:
                leaf((0, 0, .02), (rng.uniform(-.02, .02), -.014, -.055), .02, 'leaf', thick=.25)
    with at(T(0, -.19, 1.115)):
        disc(.036, 'gold', .014, 9)
        with at(T(0, -.014, 0)):
            ball((0, 0, 0), (.022, .012, .022), 'au', 6, 3)

    group('Head', (0, -.06, 1.27))
    with at(T(0, -.085, 1.385), R(3, 'Y'), R(4, 'X')):
        tube([(0, .05, -.17), (0, .02, -.08)], [.06, .055], 'skin', 8)
        oval([(-.125, .04, .045, 0, -.03), (-.105, .075, .078, 0, -.02), (-.06, .11, .105, 0, -.008), (0, .124, .116), (.06, .118, .11), (.11, .08, .08), (.13, .01, .01)], 'skin', 14)
        ball((0, -.128, -.022), (.03, .042, .029), 'blush', 7, 5)
        ball((0, -.095, -.103), (.034, .03, .024), 'skin', 6, 4)
        tube(spline([(-.05, -.096, -.052), (-.025, -.118, -.071), (.025, -.118, -.071), (.05, -.096, -.052)], 5), [.003, .007, .007, .003], 'berry', 4)
        for s in pair():
            ball((.066, -.085, -.03), (.036, .028, .028), 'blush', 7, 4)
            ball((.049, -.105, .026), (.014, .01, .017), 'void', 6, 4)
            gem((.045, -.116, .032), .0045, .005, 'linen')
            with at(T(.051, -.128, .02), R(12, 'Z')):
                tube(circle((0, 0, 0), .041, 12), .0065, 'gold', 4, closed=True)
            tube([(.092, -.118, .024), (.128, -.05, .03), (.13, .01, .02)], .0045, 'gold', 3)
            tube([(.02, -.113, .072), (.05, -.114, .088), (.09, -.088, .074)], [.006, .013, .004], 'hair', 5)
            for k in range(3):       # silver curls escaping the bonnet
                ball((.108 + .008 * k, -.05 + .035 * k, .052 - .045 * k), (.03, .034, .034), 'hair' if k % 2 else 'hair_lo', 6, 4)
        tube([(-.012, -.132, .026), (0, -.138, .031), (.012, -.132, .026)], .005, 'gold', 4)
        # Bonnet: gathered crown, ruffled brim framing the face.
        with at(T(0, .022, .03), R(-32, 'X')):
            q = 20
            rows = []
            for z, r, w in ((-.01, .135, 0), (-.012, .2, 1), (.0, .215, 1), (.012, .2, 1), (.03, .15, 0), (.095, .168, .2), (.16, .152, .3), (.205, .1, .2), (.222, .02, 0)):
                rows.append([V((r * cos(a) * (1 + .03 * w * (-1) ** i), r * sin(a) * (1 + .03 * w * (-1) ** i) * .98, z + .014 * w * (-1) ** i * (z < .02))) for i in range(q) for a in [tau * i / q]])
            skin(rows, lambda j, i: 'linen_lo' if j == 0 else 'sage' if j in (1, 2) else 'moss' if j == 4 else 'linen')
            for i in range(13):      # herb garland
                a = tau * i / 13
                c, s = cos(a), sin(a)
                p = V((.165 * c, .162 * s, .036))
                leaf(p, p + V((.05 * c - .03 * s, .05 * s + .03 * c, .03 + .025 * (i % 3))), .021, ('moss_hi', 'leaf', 'moss')[i % 3], (0, 0, .012), (-s, c, .4), .25)
                if i % 3 == 0:
                    with at(T(*(p + V((.014 * c, .014 * s, .012)))), R(degrees(a) + 90, 'Z')):
                        star(.024, .024, 'lilac' if i % 2 else 'plum_hi', .01, .45, 5)
                        gem((0, -.01, 0), .008, .008, 'au')
                elif i % 3 == 1:
                    ball(p + V((.02 * c, .02 * s, .006)), .013, 'berry', 5, 4)
            for x, h in ((-.045, .085), (.01, .105)):     # sprigs standing up at one side
                tube([(x - .06, -.13, .03), (x - .075, -.14, .03 + h)], [.004, .002], 'moss', 3)
                for t in range(2):
                    p = V((x - .063 - .004 * t, -.133 - .003 * t, .045 + h * (.25 + .28 * t)))
                    for g in (-1, 1):
                        leaf(p, p + V((g * .028, -.006, .022)), .009, 'moss_hi' if t % 2 else 'leaf', thick=.4)
    group('Braid', (.12, -.12, 1.25))
    for k in range(6):
        t = k / 5
        ball((.125 + .012 * sin(k * 2.4), -.15 - .06 * sin(t * 2.2), 1.285 - .23 * t), (.027 - .006 * t, .025 - .006 * t, .029), 'hair' if k % 2 else 'hair_lo', 6, 3)
    lat([(1.022, .02), (1.036, .02)], 'gold', 7, p=(.12, -.2, 0))
    blade([(.122, -.198, 1.03), (.124, -.202, 1.0), (.12, -.2, .965)], [.014, .018, 0], (1, 0, 0), .012, 'hair')

    group('ArmSpoon', (-.17, 0, 1.15))
    tube(spline([(-.15, -.02, 1.15), (-.26, -.04, 1.03), (-.31, -.13, .97), (-.305, -.215, 1.0)], 5), [.075, .078, .08, .09], 'plum', 9)
    tube([(-.305, -.21, .998), (-.303, -.228, 1.004)], [.093, .09], 'dust', 9)
    ball((-.302, -.262, 1.012), (.036, .045, .04), 'skin', 7, 4)
    x, y = -.312, -.29
    for k in range(4):
        z = 1.045 - k * .022
        tube([(x + .034, y + .025, z), (x + .022, y - .022, z), (x - .02, y - .024, z), (x - .032, y + .012, z)], [.0125, .014, .013, .0095], 'skin', 4)
    tube([(x + .02, y + .03, 1.05), (x + .012, y - .012, 1.075), (x - .012, y - .024, 1.08)], [.014, .013, .009], 'skin', 4)
    group('Spoon', (x, y, 1.01))
    tube(spline([(x + .03, y - .01, .004), (x + .01, y, .4), (x, y, .95), (x - .012, y, 1.3)], 5), [.02, .017, .016, .02], 'walnut_hi', 6)
    with at(T(x - .018, y, 1.41), R(-4, 'Y')):
        n = 12
        rows = []
        for r, d in ((.02, .035), (.7, .024), (1, -.004), (.95, -.018), (.8, -.012), (.02, .014)):
            rows.append([V((r * .078 * cos(a), d, r * .115 * sin(a))) for a in (tau * i / n for i in range(n))])
        skin(rows, lambda j, i: 'walnut' if j == 4 else 'walnut_hi')
        ball((0, .004, -.018), (.048, .012, .058), 'gr', 9, 4)
        for q, z, r in ((-.012, -.004, .014),):
            ball((q, -.01, z), r, 'gr_hi', 5, 3)
    for t in (.7,):
        lat([(t, .02), (t + .016, .02)], 'strap', 6, p=(x + .006, y, 0))
    leaf((x, y - .012, 1.27), (x + .075, y - .03, 1.235), .022, 'moss_hi', side=(0, 0, 1))
    leaf((x, y - .012, 1.26), (x - .06, y - .03, 1.21), .02, 'leaf', side=(0, 0, 1))

    group('ArmFlask', (.17, 0, 1.15))
    tube(spline([(.15, -.02, 1.15), (.265, -.04, 1.03), (.3, -.13, .965), (.262, -.225, .985)], 5), [.075, .078, .08, .09], 'plum', 9)
    tube([(.264, -.22, .984), (.258, -.236, .988)], [.093, .09], 'dust', 9)
    ball((.246, -.272, .995), (.042, .046, .028), 'skin', 7, 4)
    for k in range(4):
        a = radians(-150 + k * 42)
        tube([(.246 + .03 * cos(a), -.285 + .03 * sin(a), 1.0), (.246 + .055 * cos(a), -.285 + .055 * sin(a), 1.02), (.246 + .05 * cos(a), -.285 + .05 * sin(a), 1.05)], [.0125, .0135, .009], 'skin', 4)
    flask((.246, -.29, 1.068), .05, 'cy', 'cy_hi', 1.1, 10)
    for k in range(3):
        gem((.246 + .02 * sin(k * 2), -.29, 1.2 + k * .035), .009 - .0015 * k, .012 - .002 * k, 'cy_hi')


# --------------------------------------------------------------------- 6. lunar moth
def moth():
    rng = random.Random(14)
    group('Perch')
    twig = spline([(-.2, .06, -.01), (-.16, .05, .1), (-.09, .02, .2), (.0, .0, .3), (.11, .0, .35), (.23, -.01, .37), (.33, -.04, .45)], 11)
    tube(twig, [.055, .04, .036, .034, .03, .026, .018, .006], 'bark', 7, lobes=lambda t, a: 1 + .13 * sin(3 * a + 11 * t))
    for a, b, c, r in (((-.12, .03, .15), (-.24, -.02, .24), (-.29, -.04, .34), .02), ((.2, -.01, .365), (.27, .03, .32), (.35, .04, .3), .014), ((-.2, .06, .02), (-.29, .0, .03), (-.37, -.04, .008), .026),
                       ((-.19, .06, .02), (-.11, -.04, .03), (-.05, -.09, .006), .026), ((-.2, .07, .02), (-.19, .16, .03), (-.13, .22, .006), .024)):
        tube(spline([a, b, c], 3), [r, r * .75, r * .2], 'bark', 4)
    lat([(0, .24), (.02, .23), (.05, .1)], lambda j, i: 'moss_lo' if j == 0 else 'moss' if i % 3 else 'leaf', 14, .72, p=(-.17, .03, 0), fold=.05)
    for i in range(8):          # moss lying along the top of the branch
        p = twig[1 + i * 8 // 7]
        w = rng.uniform(.036, .052)
        ball(p + V((rng.uniform(-.012, .012), rng.uniform(-.02, .01), .022)), (w, w * .9, w * .55), ('moss', 'moss_hi', 'leaf')[i % 3], 6, 3)
    for i in range(4):           # and hanging from it
        p = twig[3 + i]
        leaf(p + V((0, -.02, 0)), p + V((.01, -.035, -.09 - .03 * (i % 3))), .014, 'moss' if i % 2 else 'moss_hi', thick=.4)
    for x, y, h, w, lean, k in ((-.27, -.07, .2, .034, -.05, 0), (-.33, -.03, .13, .026, -.06, 1), (-.21, -.1, .12, .024, .02, 2), (-.06, .0, .1, .02, .03, 1), (-.3, .1, .16, .03, -.05, 2),
                                (-.285, -.045, .0, .018, -.05, 0)):
        z = 0
        if h == 0:                 # grown at the branch tips
            z, h = (.32, .11) if x < 0 else (.43, .12)
        rows = [[V((x + w * c * f + lean * t, y + w * s * f, z + h * t)) for c, s in ((cos(tau * i / 5), sin(tau * i / 5)) for i in range(5))] for t, f in ((0, .75), (.7, 1), (1, 0))]
        lo, hi = (('cy', 'cy_hi'), ('vi', 'vi_hi'), ('cy_lo', 'cy'))[k]
        skin(rows, lambda j, i: hi if i % 3 == 0 else lo)

    # Wings: a fan of cells from the shoulder to a drawn margin.
    steps = [.05, .28, .48, .66, .785, .835, .945, 1]
    fore = [(.52, 1.115), (.63, 1.095), (.672, 1.02), (.63, .93), (.585, .83), (.525, .745), (.43, .69), (.31, .655)]
    hind = [(.5, .69), (.545, .61), (.527, .51), (.468, .44), (.41, .37), (.385, .28), (.388, .18), (.335, .16), (.3, .26), (.262, .335), (.2, .39), (.15, .415), (.1, .43)]

    def wing(margin, root, nu, depth, bow, wave):
        rim = spline([(x, 0, z) for x, z in margin], nu)

        def fn(u, v):
            i = round(u * nu)
            t = lerp(steps, v)
            q = V(root).lerp(rim[i], t * (1 - wave * (i % 2) * (v == 1)))
            q.z += bow * sin(pi * t) * (1 - 1.6 * u)
            span = (q.x / .67)
            q.y = depth + .13 * span ** 1.4 - .05 * t * t * sin(u * pi) + .012 * cos(i * pi) * t * (1 - t) * 2
            return q
        return fn

    def tint(*inner):
        def key(j, i):
            if j > 3:
                return ('dust', 'indigo_hi', 'plum_lo')[j - 4]
            return inner[j if (i + j) % 4 else min(j + 1, 3)]
        return key

    def eyespot(rows, u, v, r, turn, light, both=True):
        for back in (0, 1) if both else (0,):
            with at(on(rows, u, v, 0), T(0, .008 * back, 0), R(180 * back, 'Z'), T(0, -.003, 0), R(turn * (1 - 2 * back), 'Y')):
                if not back:
                    disc(r, 'dust', .007, 12)
                with at(T(0, -.004, 0)):
                    disc(r * .82, 'indigo_lo', .007, 11 - back * 2)
                with at(T(0, -.0105, 0)):
                    arc(r * .54, r * .25, 'cy' if light else 'au', 25, 245, 7 - back * 2, .005)
                if not back:
                    with at(T(r * .18, -.0105, r * .02)):
                        star(r * .2, r * .3, 'au_hi' if light else 'cy_hi', .006)

    for s in (1, -1):
        side = 'L' if s > 0 else 'R'
        with at(FLIP if s < 0 else Matrix()):
            group('Forewing' + side, (s * .04, .04, .66))
            paintwork = tint('plum', 'indigo', 'indigo_hi', 'plum_hi')
            rows = sheet(wing(fore, (.035, 0, .665), 12, .035, .055, .03), 12, 7, paintwork, paintwork, .008, hem='lilac')
            tube([rows[j][0] + V((0, -.004, .002)) for j in range(8)], [.017, .014, .011, .005], 'lilac', 5)
            for i in (4, 8):        # veins
                tube([rows[j][i] + V((0, -.003, 0)) for j in range(5)], [.008, .006, .003], 'plum_lo', 3)
            eyespot(rows, .36, .55, .08, 20, True)
            eyespot(rows, .8, .53, .036, -30, False, False)
            for i in (2, 5, 8):
                with at(on(rows, i / 12, .92, .001)):
                    star(.014, .02, 'cy_hi' if i % 2 else 'dust', .005)

            group('Hindwing' + side, (s * .04, .06, .6))
            paintwork = tint('plum_lo', 'plum', 'plum_hi', 'indigo_hi')
            rows = sheet(wing(hind, (.03, 0, .59), 12, .062, .02, .03), 12, 7, paintwork, paintwork, .008, hem='lilac')
            for i in (4, 8):
                tube([rows[j][i] + V((0, -.003, 0)) for j in range(5)], [.007, .005, .003], 'plum_lo', 3)
            eyespot(rows, .24, .58, .062, -10, False, False)

    group('Body', (0, 0, .6))
    tube(spline([(0, .03, .64), (0, .035, .55), (0, .02, .46), (0, .035, .37), (0, .06, .3)], 8), [.055, .072, .075, .068, .05, .03, .004], lambda j, i: 'lilac' if j % 3 == 2 else 'indigo_hi' if j % 3 else 'plum_hi', 8)
    ball((0, .01, .645), (.082, .075, .085), 'plum_hi', 8, 4)
    for tier, (z, r, l, n) in enumerate(((.665, .06, .075, 9), (.705, .05, .07, 8), (.735, .04, .06, 7))):     # downy ruff
        for i in range(n):
            a = tau * (i + .5 * tier) / n
            c, s = cos(a), sin(a)
            leaf((r * c, .0 + r * s, z), ((r + l * .75) * c, -.005 + (r + l * .75) * s, z - l * .75), .029, ('linen', 'lilac', 'stem')[(i + tier) % 3], (.018 * c, .018 * s, .012), (-s, c, 0), .4)
    for s in pair():
        for (kx, kz), (fx, fz), y in (((.09, .56), (.075, .375), -.09), ((.13, .5), (.13, .38), -.07), ((.1, .47), (.045, .335), -.045)):
            tube([(.03, -.03, .6), (kx, y, kz), (fx, -.03, fz)], [.013, .011, .005], 'plum_lo', 3)

    group('Head', (0, -.03, .76))
    with at(T(0, -.035, .775)):
        ball((0, 0, 0), (.062, .055, .055), 'lilac', 9, 5)
        ball((0, -.045, -.022), (.022, .02, .018), 'linen', 6, 3)
        for s in pair():
            ball((.041, -.027, .006), (.031, .029, .033), 'void', 8, 4)
            ball((.045, -.034, .008), (.026, .026, .028), 'au', 7, 4)
            gem((.04, -.06, .017), .008, .009, 'linen')
            leaf((.008, -.02, .045), (.026, -.035, .092), .016, 'linen', thick=.5)
            # Feathered antennae.
            path = spline([(.02, -.01, .045), (.07, -.04, .13), (.14, -.055, .19), (.225, -.05, .215), (.285, -.035, .185)], 12)
            tube(path, [.0075, .006, .003], 'dust', 4)
            rows = []                # one serrated vane, like a moth's comb
            for j in range(1, 13):
                p, w = path[j], (path[min(j + 1, 12)] - path[j - 1]).normalized()
                out = w.cross(V((0, 1, 0))).normalized()
                l = (.05 * sin(pi * (j + .3) / 13.2) + .004) * (1 if j % 2 else .5)
                tip = p + w * .016 * (j % 2)
                rows.append([tip - out * l, p + V((0, -.004, 0)), tip + out * l, p + V((0, .004, 0))])
            skin(rows, 'linen', reps=1)
    group('Dust', (0, 0, .8))
    for i in range(3):
        a = 2.4 * i
        gem((.42 * cos(a), -.1 - .06 * (i % 3), .55 + .3 * sin(a * 1.3)), .006 + .002 * (i % 3), .009 + .003 * (i % 3), 'au_hi' if i % 2 else 'cy_hi')


# --------------------------------------------------------------------- export
ASSETS = dict(comp_wizard_cat_v4=cat, comp_sporeling_sprite_v4=sporeling, enemy_voidglass_knight_v4=knight,
              enemy_grimoire_mimic_v4=grimoire, npc_alchemist_elder_v4=elder, fauna_lunar_moth_v4=moth)

SCALE = dict(comp_sporeling_sprite_v4=1.067)       # nudges a finished figure to its brief height


def triangles(path):
    buf = path.read_bytes()
    doc = json.loads(buf[20:20 + struct.unpack_from('<I', buf, 12)[0]])
    return sum(doc['accessors'][p['indices']]['count'] // 3 for m in doc['meshes'] for p in m['primitives'])


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups.clear()
    stack[0] = Matrix.Scale(SCALE.get(name, 1), 4)
    ASSETS[name]()
    objects = realize()
    path = OUT / (name + '.glb')
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
                              export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT')
    count = triangles(path)
    corners = [ob.matrix_world @ v.co for ob in objects for v in ob.data.vertices]
    size = [max(p[i] for p in corners) - min(p[i] for p in corners) for i in range(3)]
    print('UNITS', name, count, 'tris', 'WxHxD %.2f %.2f %.2f' % (size[0], size[2], size[1]), 'floor %.4f' % min(p.z for p in corners),
          path.stat().st_size // 1024, 'KiB', {ob.name: sum(len(f.vertices) - 2 for f in ob.data.polygons) for ob in objects})
    if not BUDGET[0] <= count <= BUDGET[1]:
        print('UNITS OVER BUDGET', name, count)


# --------------------------------------------------------------------- photographs
def studio(width, height):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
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
    except TypeError:       # this build or machine has no OPTIX
        gpu = False
    sc.cycles.device = 'GPU' if gpu else 'CPU'
    sc.cycles.denoiser = 'OPTIX' if gpu else 'OPENIMAGEDENOISE'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = width, height, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    sky = sc.world.node_tree.nodes.get('Background') or sc.world.node_tree.nodes.new('ShaderNodeBackground')
    sky.inputs[0].default_value = (.13, .14, .36, 1)
    sky.inputs[1].default_value = .55
    # A soft bloom around the arcane light.
    tree = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    layers, glare, out = (tree.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
    for key, value in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.3), ('Strength', .22), ('Size', .45)):
        if key in glare.inputs:
            glare.inputs[key].default_value = value
    tree.links.new(layers.outputs[0], glare.inputs[0])
    tree.links.new(glare.outputs[0], out.inputs[0])
    sc.compositing_node_group = tree
    return sc


def matte(name, color, rough=.8, emit=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    pin = mat.node_tree.nodes['Principled BSDF'].inputs
    pin['Base Color'].default_value = pin['Emission Color'].default_value = (*color, 1)
    pin['Roughness'].default_value = rough
    pin['Emission Strength'].default_value = emit
    return mat


def solid(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def backdrop():
    prof = [(-7, 0), (4, 0)] + [(4 + 1.6 * sin(a), 1.6 - 1.6 * cos(a)) for a in (pi / 2 * k / 10 for k in range(1, 11))] + [(5.6, 12)]
    verts = [(x, y, z) for y, z in prof for x in (-16, 16)]
    ob = solid('Backdrop', verts, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)], matte('Dusk', (.085, .075, .2), .85))
    for f in ob.data.polygons:
        f.use_smooth = True


def lamp(pos, target, power, size, color):
    data = bpy.data.lights.new('Studio', 'AREA')
    data.energy, data.shape, data.size, data.color = power, 'DISK', size, color
    ob = bpy.data.objects.new('Studio', data)
    bpy.context.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = (V(target) - V(pos)).to_track_quat('-Z', 'Y').to_euler()


def camera(eye, target, lens):
    data = bpy.data.cameras.new('Lens')
    data.lens = lens
    ob = bpy.data.objects.new('Lens', data)
    bpy.context.collection.objects.link(ob)
    ob.location = eye
    ob.rotation_euler = (V(target) - V(eye)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = ob
    return ob


def place(name, x, y=0, z=0, yaw=0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (name + '.glb')))
    move = T(x, y, z) @ R(yaw, 'Z')
    for ob in set(bpy.data.objects) - before:
        if ob.parent is None:
            ob.matrix_world = move @ ob.matrix_world


# Two loose ranks: the tall pair stands behind, the small folk come forward.
LINEUP = [('comp_sporeling_sprite_v4', -2.42, -.15, 0, 14, 'Sporeling Sprite'), ('npc_alchemist_elder_v4', -1.5, .2, 0, 8, 'Alchemist Elder'),
          ('comp_wizard_cat_v4', -.76, -.4, .3, 24, "Wizard's Cat"), ('enemy_voidglass_knight_v4', .14, .35, 0, -4, 'Voidglass Knight'),
          ('enemy_grimoire_mimic_v4', 1.13, -.2, 0, -12, 'Grimoire Mimic'), ('fauna_lunar_moth_v4', 2.27, .05, 0, -8, 'Lunar Moth')]


def proof():
    """Photograph the exported GLBs, read back from disk."""
    sc = studio(1600, 900)
    backdrop()
    for name, x, y, plinth, yaw, _ in LINEUP:
        place(name, x, y, plinth, yaw)
        if plinth:
            stone, trim = matte('Plinth', (.12, .10, .24), .7), matte('Plinth trim', (.62, .36, .1), .4)
            for r, z0, z1, m in ((.38, 0, .07, stone), (.33, .07, plinth - .07, stone), (.355, plinth - .07, plinth - .05, trim), (.38, plinth - .05, plinth, stone)):
                ring = [(x + r * cos(tau * i / 8 + pi / 8), y + .06 + r * sin(tau * i / 8 + pi / 8)) for i in range(8)]
                solid('Plinth', [(*p, z0) for p in ring] + [(*p, z1) for p in ring],
                      [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)] + [tuple(range(8, 16))], m)
    lamp((-3.6, -5, 4.6), (-.2, 0, .8), 470, 2.2, (1, .78, .54))
    lamp((4.4, -4.6, 2.6), (.8, 0, .8), 210, 3, (.72, .72, 1))
    lamp((3.6, 2.4, 3.6), (1, 0, 1), 480, 1.8, (.32, .78, 1))
    lamp((-3.8, 2.4, 3.4), (-1.2, 0, 1), 420, 1.8, (.62, .42, 1))
    cam = camera((0, -9.6, 1.9), (0, 0, .84), 56)
    bpy.context.view_layer.update()
    font = Path('C:/Windows/Fonts/georgia.ttf')
    face_font = bpy.data.fonts.load(str(font)) if font.exists() else None
    ink, small = matte('Caption', (1, .8, .48), 1, 1.7), matte('Caption small', (.4, .85, 1), 1, 1.2)
    for name, x, y, _, _, title in LINEUP:
        column = cam.matrix_world.inverted() @ V((x, y, 0))
        for text, size, row, mat in ((title, .046, -.405, ink), (f'{triangles(OUT / (name + ".glb")):,} tris', .033, -.45, small)):
            curve = bpy.data.curves.new(text, 'FONT')
            curve.body, curve.size, curve.align_x = text, size, 'CENTER'
            if face_font:
                curve.font = face_font
            curve.materials.append(mat)
            ob = bpy.data.objects.new(text, curve)
            bpy.context.collection.objects.link(ob)
            d, wide = 4, 4 * 36 / cam.data.lens         # hung on a plane in front of the lens
            ob.location = cam.matrix_world @ V((-column.x / column.z * d, row * wide * 9 / 16, -d))
            ob.rotation_euler = cam.rotation_euler
            ob.visible_shadow = False
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('UNITS sheet', SHEET, sc.cycles.device)


def review(folder, names):
    Path(folder).mkdir(parents=True, exist_ok=True)
    tall = dict(comp_wizard_cat_v4=.76, comp_sporeling_sprite_v4=.98, enemy_voidglass_knight_v4=2.15, enemy_grimoire_mimic_v4=1.15,
                npc_alchemist_elder_v4=1.7, fauna_lunar_moth_v4=1.4)
    for name in names:
        sc = studio(1700, 1000)
        backdrop()
        k = tall[name] / 2
        for x, yaw in ((-1.05, 10), (1.05, 140)):
            place(name, x * k, yaw=yaw)
        lamp((-3 * k, -4 * k, 4 * k), (0, 0, k), 400 * k * k, 2 * k, (1, .8, .58))
        lamp((3.6 * k, -3.4 * k, 2 * k), (0, 0, k), 180 * k * k, 2.6 * k, (.7, .72, 1))
        lamp((2.4 * k, 2 * k, 3.2 * k), (0, 0, k), 260 * k * k, 1.5 * k, (.32, .78, 1))
        camera((0, -7 * k, 2.1 * k), (0, 0, .95 * k), 62)
        sc.render.filepath = str(Path(folder) / (name + '.png'))
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    mode = os.getenv('UNITS_MODE', 'both')
    chosen = [n for n in ASSETS if n in os.getenv('UNITS_ONLY', ','.join(ASSETS)).split(',')]
    OUT.mkdir(parents=True, exist_ok=True)
    if mode in ('build', 'both'):
        for asset in chosen:
            build(asset)
    if os.getenv('UNITS_REVIEW'):
        review(os.environ['UNITS_REVIEW'], chosen)
    if mode in ('proof', 'both'):
        proof()
    print('UNITS done')
