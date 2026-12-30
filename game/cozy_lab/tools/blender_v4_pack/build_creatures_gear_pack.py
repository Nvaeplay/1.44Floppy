"""Phase 7 asset pack, sheet 05: creatures and wizard gear.

    blender.exe --background --factory-startup --python build_creatures_gear_pack.py

GEAR_MODE    build | proof | both (default)
GEAR_ONLY    comma-separated asset stems, limits build to those
GEAR_REVIEW  a folder: also writes a close-up of each asset there (development aid)

Construction is in Blender axes, metres: x right, -y toward the viewer, z up.
The exporter turns that into Godot's Y-up, with characters facing +Z like the v2 set.
"""
import bmesh
import bpy
import json
import os
import random
import struct
from contextlib import contextmanager
from math import acos, cos, pi, radians, sin, tau
from pathlib import Path

import numpy as np
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
GAME = HERE.parents[2]
OUT = GAME / 'cozy_lab/assets/models_v4_pack/creatures_gear'
SHEET = GAME.parent / 'docs/phase7_asset_pack/sheet_05_creatures_gear.png'
BUDGET = (800, 5000)

# --------------------------------------------------------------------- palette
# 8 x 4 swatches of 64 x 128 px. The last row only feeds the glowing material.
SWATCH = dict(
    void='0d0a1c', iron='4b4a68', steel='7f8caa', rust='7d5247', brass='b17a36', gold='f6b851',
    gold_hi='ffe39a', slate='5a5480',
    bone='d9c49c', bone_hi='f5e6c0', bone_lo='94795f', wine='8e1c3c', wine_hi='bd3350', wine_lo='54122f',
    walnut='69402f', walnut_hi='96603f',
    leather='7c4527', strap='4a2a26', indigo='352f86', indigo_hi='5349b8', indigo_lo='1e1a55', plum='74408f',
    violet='7c58cf', lilac='b394ee',
    vi_lo='4c18bd', vi='8636f2', vi_hi='c088ff', cy_lo='0762bd', cy='12b4dc', cy_hi='7cecfb', au='ff9d1c', au_hi='ffd873')
# Obsidian shares the budget by taking over little-used neighbours in one asset only.
OBSIDIAN = dict(bone='322b56', bone_hi='554c8c', bone_lo='1d1838', wine='231d3f', wine_hi='383061', wine_lo='120e25')
METAL = {'iron', 'steel', 'brass', 'gold', 'gold_hi'}
WOOD = {'walnut', 'walnut_hi'}
GLOW = {'vi_lo', 'vi', 'vi_hi', 'cy_lo', 'cy', 'cy_hi', 'au', 'au_hi'}
NAMES = list(SWATCH)


def paint(override):
    """One posterised pigment atlas, one flat roughness/metal atlas, two materials."""
    tones = dict(SWATCH, **override)
    rgb = np.ones((512, 512, 4), dtype=np.float32)
    orm = np.ones((512, 512, 4), dtype=np.float32)
    y, x = np.mgrid[:128, :64] / np.array([127, 63])[:, None, None]
    for i, (name, tone) in enumerate(tones.items()):
        base = np.array(list(bytes.fromhex(tone))) / 255
        warp = x + .035 * np.sin(8 * y + i + 4 * x) + .018 * np.cos(12 * x + 9 * y)
        brush = np.floor(4 * (np.sin(y * 44 + warp * 8 + i) + np.sin(warp * 18 + y * 11)
                              + np.cos(y * 81 - warp * 21))) / 4
        rim = np.minimum(np.minimum(x, 1 - x) * .63, np.minimum(y, 1 - y)) < .04 + .008 * brush
        edge = np.zeros_like(x)
        if name in GLOW:
            light = .9 + .16 * y + .02 * brush
        elif name in METAL:
            light = .78 + .30 * y + .010 * brush + .045 * np.cos(warp * 9)
            edge = rim * (.05 + .08 * y)
        elif name in WOOD:
            light = .80 + .16 * y + .10 * np.sin(warp * 50) + .07 * np.sin(warp * 93) + .07 * np.sin(warp * 21)
        elif name in ('slate', 'strap', 'leather') or (override and name in OBSIDIAN):
            light = .78 + .27 * y + .035 * brush + .05 * np.sin(5 * warp + 2 * y)
            edge = rim * (.05 + .05 * y)
        else:  # cloth and bone: soft streaks along the drape, darker toward the hem
            light = .72 + .36 * y + .025 * brush + .075 * np.sin(warp * 26 + i) + .04 * np.sin(warp * 61)
        light = np.round(light * 22) / 22
        cell = np.s_[i // 8 * 128:i // 8 * 128 + 128, i % 8 * 64:i % 8 * 64 + 64]
        rgb[cell][:, :, :3] = np.clip(base * light[..., None] + edge[..., None], 0, 1)
        glossy = override and name in OBSIDIAN
        orm[cell][:, :, 1] = .36 if name in METAL else .38 if glossy else .5 if name in GLOW else .8
        orm[cell][:, :, 2] = .5 if name in METAL else .25 if glossy else 0

    def picture(name, data, is_data):
        img = bpy.data.images.new(name, 512, 512, alpha=False, is_data=is_data)
        img.pixels.foreach_set(data.ravel())
        img.pack()
        return img
    pigment, surface = picture('gear_pigment', rgb, False), picture('gear_surface', orm, True)

    mats = []
    for name in ('Gear pigment', 'Gear arcane light'):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
        pin = nodes['Principled BSDF'].inputs
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = pigment
        link(tex.outputs[0], pin['Base Color'])
        if mats:
            link(tex.outputs[0], pin['Emission Color'])
            pin['Emission Strength'].default_value = 1.15
            pin['Roughness'].default_value = .3
        else:
            tex = nodes.new('ShaderNodeTexImage')
            tex.image = surface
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
    batch = groups.setdefault(name, (V(origin), []))[1]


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
            if flow or k not in METAL:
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
        c = max(.002, cos(a))
        rows.append([V(p) + V((s.x * c * cos(tau * i / n), s.y * c * sin(tau * i / n), s.z * sin(a))) for i in range(n)])
    first = len(batch)
    skin(rows, key, True)
    if keep:    # drop the part buried under something else
        inside = stack[-1].inverted()
        batch[first:] = [f for f in batch[first:] if keep(inside @ (sum(f[0], V()) / len(f[0])) - V(p))]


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
        q = max(lerp(widths, j / m), .0006)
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


def sheet(fn, nu, nv, key, lining=None, gap=.012, reps=3):
    """Cloth. fn(u, v) gives a point, u and v in 0..1, v = 0 at the bottom."""
    rows = [[V(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    skin(rows, key, ring=False, reps=reps)
    if lining:
        back = [[p - normal(rows, i, j) * gap for i, p in enumerate(row)] for j, row in enumerate(rows)]
        skin(back, lining, ring=False, reps=reps)
        edge = [(0, i) for i in range(nu + 1)] + [(j, nu) for j in range(1, nv + 1)]
        edge += [(nv, i) for i in range(nu - 1, -1, -1)] + [(j, 0) for j in range(nv - 1, 0, -1)]
        for (j, i), (j2, i2) in zip(edge, edge[1:] + edge[:1]):
            face([rows[j][i], rows[j2][i2], back[j2][i2], back[j][i]], lining)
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


def bone(a, b, r, n=6, key='bone'):
    a, b = V(a), V(b)
    marks = [(0, .9), (.09, 1.6), (.3, .92), (.7, .86), (.9, 1.5), (1, .9)]
    rows = []
    u, v = frames([a, b])[0]
    for t, s in marks:
        rows.append([a.lerp(b, t) + (u * cos(tau * i / n) + v * sin(tau * i / n)) * r * s for i in range(n)])
    skin(rows, lambda j, i: 'bone_hi' if j in (0, 4) else key, reps=1)


SPHERE = [V((sin(b) * cos(a), sin(b) * sin(a), cos(b))) for i in range(90)
          for a, b in [(i * 2.399963, acos(1 - 2 * (i + .5) / 90))]]


def exposed(bm):
    """Faces some outside viewpoint can see. Judged per part, so limbs stay whole if posed."""
    tree = BVHTree.FromBMesh(bm)
    dead = []
    for f in bm.faces:
        c = f.calc_center_median()
        spots = [c] + [c.lerp(q.co, t) for q in f.verts for t in (.5, .93)]
        if not any(tree.ray_cast(q + d * 3e-4, d)[0] is None for q in spots for d in SPHERE):
            dead.append(f)
    return dead


def realize(mats):
    """Weld, orient, shade and ground the collected faces. Returns the objects."""
    low = min(p.z for _, faces in groups.values() for ps, _, _ in faces for p in ps)
    objects = []
    for name, (origin, faces) in groups.items():
        shift = V((0, 0, low)) + origin
        bm = bmesh.new()
        layer = bm.loops.layers.uv.new('Pigment')
        for ps, key, uv in faces:
            if any((ps[i] - ps[i - 1]).length < 1e-6 for i in range(len(ps))):
                keep = [i for i in range(len(ps)) if (ps[i] - ps[i - 1]).length >= 1e-6]
                ps, uv = [ps[i] for i in keep], uv and [uv[i] for i in keep]
            if len(ps) < 3:
                continue
            f = bm.faces.new([bm.verts.new(p - shift) for p in ps])
            f.normal_update()
            f.material_index = int(key in GLOW)
            f.smooth = key not in GLOW
            if uv is None:  # fit the whole swatch, grain along the longest edge
                axis = max((ps[i] - ps[i - 1] for i in range(len(ps))), key=lambda e: e.length_squared).normalized()
                if axis.z < 0:
                    axis = -axis
                across = f.normal.cross(axis)
                us, vs = [p.dot(across) for p in ps], [p.dot(axis) for p in ps]
                uv = [((u - min(us)) / max(1e-7, max(us) - min(us)), (v - min(vs)) / max(1e-7, max(vs) - min(vs)))
                      for u, v in zip(us, vs)]
            idx = NAMES.index(key)
            for loop, (u, v) in zip(f.loops, uv):
                loop[layer].uv = ((idx % 8 * 64 + 3 + 58 * u) / 512, (idx // 8 * 128 + 4 + 120 * v) / 512)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=2e-6)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.delete(bm, geom=exposed(bm), context='FACES')
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        for m in mats:
            mesh.materials.append(m)
        mesh.set_sharp_from_angle(angle=radians(34))
        ob = bpy.data.objects.new(name, mesh)
        ob.location = origin     # vertices were already lowered to the floor
        bpy.context.collection.objects.link(ob)
        objects.append(ob)
    return objects


# --------------------------------------------------------------------- 1. skeleton sentinel
def skeleton():
    rng = random.Random(11)
    for s in (-1, 1):
        group('LegL' if s > 0 else 'LegR', (s * .1, 0, .8))
        hip, knee, ankle = V((s * .095, 0, .79)), V((s * .15, -.055, .45)), V((s * .17, .02, .11))
        bone(hip, knee, .03)
        bone(knee + V((-s * .012, 0, 0)), ankle, .026)
        if s > 0:
            tube([knee + V((s * .03, .02, -.05)), ankle + V((s * .032, .01, .04))], .012, 'bone_lo', 5)
            for t in (.42, .53, .64):   # field dressing in place of the lost greave
                with at(T(*knee.lerp(ankle, t)), R(8 * (t * 20 % 3 - 1), 'Y')):
                    lat([(-.024, .042), (.02, .046)], 'wine' if t != .53 else 'wine_hi', 7)
        else:
            axis = knee.lerp(ankle, .5)
            with at(T(*axis), R(-12, 'X')):
                lat([(-.14, .052), (-.115, .058), (.03, .068), (.12, .058), (.15, .064)],
                    lambda j, i: 'brass' if j in (0, 3) else 'steel' if i % 4 == 0 else 'iron', 8, 1.1, pi / 8)
        with at(T(*knee), R(-8, 'X')):
            ball((0, -.008, 0), (.062, .06, .068), 'steel', 7, 4)
            spike((0, -.05, -.01), (s * .015, -.125, .075), .026, 'brass')
        x = ankle.x
        rows = [[(x + a * w, y, b * h) for a, b in ((-1, 0), (1, 0), (1, .55), (.45, 1), (-.45, 1), (-1, .55))]
                for y, w, h in ((.085, .035, .06), (.05, .052, .105), (-.01, .06, .13), (-.075, .066, .085), (-.12, .064, .055))]
        skin(rows, lambda j, i: 'steel' if i == 3 else 'brass' if j == 3 else 'iron')
        for i in range(3):
            q = x + (i - 1) * .04
            tube([(q, -.11, .03), (q + (i - 1) * .008, -.16, .034), (q + (i - 1) * .014, -.205, .012)], [.02, .017, .006], 'bone', 5)

    group('Pelvis', (0, 0, .82))
    for s in (-1, 1):
        with at(T(s * .085, .01, .81), R(s * 28, 'Y')):
            ball((0, 0, 0), (.055, .07, .09), 'bone', 6, 3)
    lat([(.815, .15), (.835, .163), (.88, .16), (.895, .145)], lambda j, i: 'strap' if j != 1 else 'leather', 14, .78)
    with at(T(0, -.135, .858)):
        plate([(-.052, -.045), (.052, -.045), (.066, 0), (.052, .045), (-.052, .045), (-.066, 0)], .013, .016, 'brass', 'gold')
        gem((0, -.02, 0), .021, .032, 'vi', 'vi_hi')
    drop = [.40, .33, .43, .31, .37, .28, .42, .35, .45]

    def tabard(u, v):
        z = drop[round(u * 8)] + (.85 - drop[round(u * 8)]) * v
        k = 1 - v
        x = 2 * u - 1
        x = (-1, -.9, -.55, -.27, 0, .27, .55, .9, 1)[round(u * 8)]
        return (x * (.105 + .05 * k), -.137 - .055 * k + .03 * x * x - .012 * cos(x * 8) * k, z)
    rows = sheet(tabard, 8, 4, lambda j, i: 'wine_lo' if j == 0 else 'gold' if i in (0, 7) and j > 1 else 'wine_hi' if i in (3, 4) else 'wine', 'wine_lo')
    with at(on(rows, .5, .56, .008)):
        blade(circle((0, 0, 0), .042, 8, a0=radians(-215), a1=radians(35)), [0, .013, .017, .013, 0],
              circle((0, 0, 0), 1, 8, a0=radians(-215), a1=radians(35)), .006, 'gold')
        with at(T(0, 0, .02)):
            star(.02, .03, 'gold', .007)
    for s in (-1, 1):
        for y, tilt, deep in ((-.05, 20, .2), (.06, 14, .17)):  # layered hip plates
            with at(T(s * .15, y, .85), R(-s * tilt, 'Y'), R(s * 82, 'Z')):
                plate([(-.055, 0), (-.06, -deep * .6), (0, -deep), (.06, -deep * .6), (.055, 0)], .013, .01, 'iron', 'rust' if y > 0 else 'brass')
    for x, y, h, w in ((-.115, .1, .42, .05), (.12, .1, .36, .055)):  # shreds below the belt
        blade([(x, y, .84), (x * 1.25, y + .03, .64), (x * 1.5, y + .02, h)], [w, w * 1.1, .004], (1, .4, 0), .01, 'wine')

    group('Ribcage', (0, 0, .9))
    for i in range(6):
        z = .885 + i * .06
        lat([(-.02, .026), (0, .038), (.02, .028)], 'bone_lo' if i % 2 else 'bone', 6, p=(0, .055 + .03 * sin(i * .5), z), cap=False)
    for i, (w, d, far) in enumerate(((.125, .085, .95), (.158, .105, .95), (.174, .115, .94), (.166, .112, .9), (.142, .1, .66))):
        z = 1.215 - .058 * i
        for s in (-1, 1):
            path = [(s * w * sin(a), .012 + d * cos(a), z - .05 * sin(a * .62) + .014 * (a / pi) ** 3)
                    for a in (pi * (.05 + (far - .05) * k / 6) for k in range(7))]
            tube(path, [.013, .02, .021, .02, .014], 'bone' if i % 2 else 'bone_hi', 5)
    blade([(0, -.1, 1.215), (0, -.118, 1.13), (0, -.118, 1.0), (0, -.1, .955)], [.036, .026, .03, .008], (1, 0, 0), .016, 'bone_hi')
    gem((0, -.01, 1.09), .058, .088, 'vi', 'vi_lo', 6)
    tube([(0, .03, 1.2), (0, .02, 1.27), (0, 0, 1.36)], [.035, .032, .035], 'bone_lo', 7)

    # Ragged cape, longest at one corner.
    ends = [rng.uniform(.3, .52) - .1 * (i % 2) for i in range(13)]

    def cape(u, v):
        x, z = 2 * u - 1, ends[round(u * 12)]
        k = 1 - v
        fold = .026 * sin(x * 13) * k ** .6
        return (x * (.2 + .15 * k ** .7) + .03 * k, .105 + .15 * k ** .8 - .05 * x * x + fold, z + (1.25 - z) * v)
    sheet(cape, 12, 4, lambda j, i: 'wine_lo' if j == 0 else 'wine' if i % 3 else 'wine_hi')

    for s in (-1, 1):
        shoulder = V((s * .25, 0, 1.2))
        elbow = V((-.425, .035, .955)) if s < 0 else V((.365, .045, .94))
        wrist = V((-.455, -.15, 1.03)) if s < 0 else V((.4, -.075, .745))
        group('ArmL' if s > 0 else 'ArmR', shoulder)
        tube([(s * .02, -.085, 1.235), (s * .13, -.08, 1.255), shoulder + V((0, -.01, .03))], [.018, .015, .021], 'bone', 5)
        bone(shoulder, elbow, .027, 6)
        bone(elbow, wrist, .02, 6)
        tube([elbow + V((s * .028, 0, -.01)), wrist + V((s * .024, 0, 0))], .012, 'bone_lo', 4)
        if s < 0:
            tube([elbow.lerp(wrist, t) for t in (.22, .32, .78, .88)], [.064, .058, .05, .057],
                 lambda j, i: 'brass' if j != 1 else 'steel' if i % 3 == 0 else 'iron', 8)
            hx, hy = -.47, -.215
            ball((hx + .035, hy + .045, 1.045), (.03, .035, .05), 'bone', 6, 4)
            for i in range(4):
                tube([V((hx + .04 * cos(a), hy + .04 * sin(a), 1.008 + i * .027)) for a in (radians(k) for k in (75, 165, 245, 325))],
                     [.014, .014, .012, .008], 'bone_hi' if i % 2 else 'bone', 5)
            tube([(hx + .045, hy + .02, 1.075), (hx + .045, hy - .03, 1.1), (hx + .005, hy - .048, 1.105)], [.014, .013, .008], 'bone_hi', 5)
        else:
            ball(wrist + V((.004, -.012, -.035)), (.022, .036, .042), 'bone', 6, 4)
            for i in range(4):
                b = wrist + V((.004, -.04 + i * .019, -.062))
                tube([b, b + V((.022, -.01 + i * .004, -.045)), b + V((.006, -.022 + i * .003, -.09))], [.011, .012, .004], 'bone_hi' if i % 2 else 'bone', 5)
            tube([wrist + V((-.01, -.035, -.02)), wrist + V((-.02, -.068, -.045)), wrist + V((-.012, -.075, -.085))], [.012, .012, .004], 'bone', 5)
        with at(T(s * .262, 0, 1.2), R(s * 26, 'Y')):   # three fluted lames and a swept flange
            for j, (z, r) in enumerate(((-.13, .112), (-.07, .128), (-.005, .142))):
                top = [(z + .1, r * .68), (z + .125, r * .3), (z + .132, .004)] if j == 2 else [(z + .07, r * .82)]
                lat([(z, r * .93), (z + .012, r * 1.03), (z + .032, r)] + top,
                    lambda q, i, j=j: ('gold' if j == 2 else 'brass') if q == 0 else 'steel' if i % 3 == 0 else 'iron',
                    10, 1.12, 0, .02, cap=False)
            blade([(-s * .085, 0, .05), (-s * .075, .005, .15), (-s * .02, .012, .235), (s * .075, .015, .32)], [.075, .08, .045, 0], (0, 1, 0), .016,
                  lambda j, i: 'steel' if i in (0, 3) else 'iron')
            spike((s * .1, -.03, .05), (s * .23, -.05, .13), .026, 'brass', (0, 1, 0))
            with at(T(0, -.142, .03), R(-20, 'X')):
                star(.034, .045, 'gold', .014)

    group('Head', (0, 0, 1.33))
    with at(T(0, -.02, 1.495), R(-6, 'Z'), R(5, 'X')):
        ball((0, 0, 0), (.15, .168, .15), 'bone', 12, 7, keep=lambda q: q.y < .06 and q.z < .085)
        lat([(-.152, .064, 0, -.09), (-.11, .078, 0, -.088), (-.05, .1, 0, -.075), (0, .11, 0, -.066)], 'bone', 10, .86)
        for s in (-1, 1):
            with at(T(s * .062, -.148, -.012), R(s * 20, 'Z'), R(-s * 14, 'Y')):
                ball((0, 0, 0), (.046, .026, .043), 'void', 9, 4, keep=lambda q: q.y < .002)
                tube(circle((0, -.01, 0), .05, 9), .0125, 'bone_hi', 4, closed=True)
                ball((0, -.024, 0), (.025, .014, .025), 'vi', 7, 4, keep=lambda q: q.y < .004)
                ball((0, -.034, .003), (.011, .008, .011), 'vi_hi', 6, 3, keep=lambda q: q.y < .002)
            tube([(0, -.184, .012), (s * .062, -.19, .038), (s * .125, -.128, .06)], [.017, .021, .012], 'bone_hi', 5)
            tube([(s * .04, -.165, -.068), (s * .1, -.138, -.066), (s * .138, -.05, -.035)], [.012, .02, .013], 'bone_hi', 5)
        with at(T(0, -.172, -.062)):
            plate([(-.022, -.022), (0, -.012), (.022, -.022), (0, .03)], .002, .006, 'void', 'void')
        for i in range(6):
            a = radians(-50 + 20 * i)
            for z, r, h in ((-.166, .062, .034), (-.202, .06, .026)):
                with at(T(r * sin(a), -.09 - r * .98 * cos(a) + (.012 if h < .03 else 0), z), R(degrees(a), 'Z')):
                    box((0, 0, 0), (.019, .014, h), 'bone_hi')
        jaw = [(.122, .01, -.06), (.118, -.02, -.16), (.085, -.105, -.218), (.035, -.158, -.232)]
        tube(spline(jaw + [(-x, y, z) for x, y, z in jaw[::-1]], 10), [.016, .021, .023, .026, .023, .021, .016], 'bone', 5)

        # Torn hood under a crowned, cracked iron helm.
        tears = [-.30, -.22, -.33, -.25, -.31, -.2, -.35, -.24, -.32, -.22, -.29]

        def hood(u, v):
            a = radians(-52 + 284 * u)
            z = tears[round(u * 10)] + (.05 - tears[round(u * 10)]) * v
            r = .178 + .075 * (1 - v) ** 1.5
            return (r * cos(a), .012 + r * 1.06 * sin(a), z)
        sheet(hood, 10, 3, lambda j, i: 'wine_hi' if i % 3 == 0 else 'wine')
        lat([(.052, .182), (.064, .196), (.092, .194), (.1, .183)], lambda j, i: 'brass' if j == 1 else 'rust', 14, 1.07, pi / 14, cap=False)
        lat([(.094, .185), (.135, .166), (.175, .115), (.202, .045), (.212, .004)],
            lambda j, i: 'steel' if i in (2, 6, 10, 13) else 'rust' if (i * 5 + j) % 11 == 0 else 'iron', 14, 1.07, pi / 14, cap=False)
        for k in range(9):      # crown of thorns, tallest over the brow
            a = radians(-90 + 40 * k)
            h = .17 - .03 * abs(k if k < 5 else 9 - k) ** .7 - (.07 if k == 2 else 0)
            p = V((.193 * cos(a), .206 * sin(a), .085))
            spike(p, p + V((.045 * cos(a), .045 * sin(a), h)), .031, 'iron' if k % 2 else 'steel', (-sin(a), cos(a), 0))
        blade([(0, -.212, .1), (0, -.216, .05), (0, -.2, .0)], [.022, .019, .006], (1, 0, 0), .012, 'steel')
        for s in (-1, 1):       # chipped cheek guards
            with at(T(s * .168, -.055, .06), R(s * 72, 'Z')):
                plate([(-.05, 0), (-.052, -.09), (-.02, -.165), (.005, -.12), (.03, -.135), (.05, -.05), (.05, 0)], .012, .009, 'iron', 'rust')
        gem((0, -.225, .078), .017, .026, 'vi', 'vi_hi')

    x, y = -.47, -.215
    group('Halberd', (x, y, 1.045))
    with at(T(x, y, 0)):
        tube([(0, 0, .05), (.003, 0, .5), (-.003, 0, 1.0), (0, 0, 1.5)], .021, 'walnut', 7)
        lat([(0, .006), (.05, .03), (.09, .034), (.105, .027)], 'iron', 7)
        for z, r, h, k in ((.24, .03, .025, 'brass'), (.9, .029, .02, 'brass'), (1.2, .03, .02, 'brass'), (1.33, .035, .035, 'iron'), (1.47, .037, .17, 'iron'), (1.565, .043, .025, 'brass')):
            lat([(z - h / 2, r), (z + h / 2, r)], k, 7)
        for i in range(3):
            lat([(-.02, .026), (0, .031), (.02, .026)], 'leather', 7, p=(0, 0, .945 + i * .048 + (.12 if i == 2 else 0)), cap=False)
        blade([(0, 0, 1.57), (0, 0, 1.63), (0, 0, 1.74), (0, 0, 1.87)], [.03, .05, .034, 0], (1, 0, 0), .02, lambda j, i: 'steel' if i in (0, 2) else 'iron')
        plate([(-.03, 1.41), (-.1, 1.4), (-.2, 1.275), (-.255, 1.36), (-.278, 1.45), (-.262, 1.475), (-.281, 1.51), (-.268, 1.6), (-.21, 1.69),
               (-.115, 1.56), (-.03, 1.54)][::-1], .024, .02, 'iron', 'steel')
        blade([(.02, 0, 1.475), (.09, 0, 1.49), (.155, 0, 1.455), (.18, 0, 1.37)], [.045, .036, .024, 0], (0, 0, 1), .018, lambda j, i: 'steel' if i in (0, 2) else 'rust')
        with at(T(-.13, -.02, 1.475)):
            star(.03, .055, ('vi', 'vi_hi'), .012)
        for dx, dz, dy in ((.05, .26, -.02), (.02, .32, -.035)):
            blade([(0, dy, 1.33), (dx * .7, dy - .012, 1.33 - dz * .45), (dx * 1.3, dy + .008, 1.33 - dz)], [.014, .026, .002], (1, .3, 0), .005, 'wine_hi')


def degrees(a): return a * 180 / pi


# --------------------------------------------------------------------- 2. wisp lantern familiar
def wisp():
    group('RuneRing')
    lat([(0, .285), (.012, .3), (.04, .3), (.055, .28)], lambda j, i: 'slate' if j == 1 and i % 2 else 'indigo_lo' if j != 1 else 'plum', 20)
    tube(circle((0, 0, .056), .262, 24, v=(0, 1, 0)), .011, 'gold', 4, closed=True)
    tube(circle((0, 0, .057), .172, 20, v=(0, 1, 0)), .006, 'cy', 3, closed=True)
    for i in range(8):
        with at(R(45 * i, 'Z'), T(0, -.217, .06), R(-90, 'X')):
            if i % 2:
                star(.021, .034, 'cy_hi', .006, .38)
            else:       # alternating hooked glyph
                for z in (-.016, .008):
                    blade([(-.022, 0, z - .012), (0, 0, z + .012), (.022, 0, z - .012)], [.004, .005, .004], (0, 0, 1), .004, 'au')
    lat([(.055, .1), (.068, .085), (.075, .06)], 'gold', 8, cap=True)
    gem((0, 0, .09), .03, .035, 'cy', 'cy_hi')
    group('Motes', (0, 0, .25))
    for i in range(8):
        a, z = i * 1.9, .15 + i * .042
        r = .15 - .011 * i
        gem((r * cos(a), r * sin(a), z), .009 + .004 * (i % 3), .016 + .007 * (i % 3), 'au' if i % 3 == 0 else 'cy_hi')

    group('Cage', (0, 0, .82))
    mid = .82
    for i in range(9):
        a = tau * (i + .5) / 9 + pi / 2
        path = [(.192 * sin(b) * cos(a), .175 * sin(b) * sin(a), mid + .215 * cos(b)) for b in (pi * (.13 + .74 * k / 7) for k in range(8))]
        tube(path, [.0075, .0095, .0075], 'gold', 4)
    for z, q in ((.07, .945), (-.07, .945)):
        tube([V((x * q, y * q, mid + z)) for x, y in ((.194 * cos(t), .177 * sin(t)) for t in (tau * k / 18 for k in range(18)))], .007, 'gold_hi', 4, closed=True)
    for i in range(5):      # little filigree stars where the hoops cross
        a = radians(-90 + (i - 2) * 36)
        with at(T(.196 * cos(a), .179 * sin(a), mid), R(degrees(a) + 90, 'Z')):
            star(.026, .04, 'gold_hi', .009)
    # Crescent cradle: horns reach up beside the owl's face.
    angles = [radians(-232 + 284 * k / 22) for k in range(23)]
    arc = [V((.262 * cos(a), 0, .85 + .262 * sin(a))) for a in angles]
    blade(arc, [0, .02, .036, .05, .056, .05, .036, .02, 0], [V((cos(a), 0, sin(a))) for a in angles], .036,
          lambda j, i: 'gold_hi' if i == 1 else 'gold')
    for k in (-2, -1, 1, 2):
        a = radians(-90 + k * 27)
        with at(T(.262 * cos(a), -.034, .85 + .262 * sin(a))):
            star(.017, .024, 'cy_hi', .008)
    lat([(.485, .004), (.52, .03), (.545, .022), (.565, .05), (.6, .06), (.625, .045)], 'gold', 8)
    gem((0, 0, .455), .024, .036, 'cy', 'cy_hi', 6, 1.5)
    lat([(1.0, .085), (1.012, .118), (1.03, .118), (1.05, .1)], lambda j, i: 'gold_hi' if j == 1 else 'gold', 12, .92)
    for i in range(5):      # tail
        k = i - 2
        blade([(k * .022, .05, .62), (k * .05, .085, .53), (k * .075, .1, .41 + .025 * abs(k))], [.016, .03, .002], (1, 0, 0), .009, 'violet' if k % 2 else 'indigo_hi')
        blade([(k * .022, .05, .62), (k * .05, .085, .53), (k * .077, .1, .395 + .025 * abs(k))], [.02, .036, .002], (1, 0, 0), .003, 'gold')
    for s in (-1, 1):       # talons folded under the moon
        for d in (-1, 0, 1):
            tube([(s * .085, -.035, .625), (s * .085 + d * .02, -.07, .6), (s * .085 + d * .024, -.066, .555)], [.012, .01, .002], 'gold_hi', 4)

    group('OwlHead', (0, 0, 1.05))
    with at(T(0, 0, 1.14)):
        ball((0, .012, 0), (.15, .13, .125), lambda j, i: 'indigo_hi' if j in (2, 5) else 'indigo', 12, 7)
        for s in (-1, 1):
            with at(T(s * .064, -.108, .004), R(s * 20, 'Z')):
                lat_disc(.064, 'plum')
                tube(circle((0, -.01, 0), .062, 14), .011, 'gold', 4, closed=True)
                ball((0, -.01, 0), (.045, .02, .045), 'cy', 10, 4, keep=lambda q: q.y < 0)
                ball((0, -.026, 0), (.02, .012, .026), 'void', 7, 4, keep=lambda q: q.y < 0)
                with at(T(-.014, -.04, .018)):
                    star(.012, .012, 'cy_hi', .004, .5)
            # Brow sweeps from the beak out into an ear tuft.
            brow = spline([(s * .008, -.158, .028), (s * .05, -.155, .07), (s * .105, -.105, .1), (s * .15, -.045, .165)], 6)
            blade(brow, [.012, .024, .03, .024, 0], (0, .25, 1), .016, 'gold')
            blade([(s * .1, -.05, .085), (s * .135, -.03, .125), (s * .165, -.01, .2)], [.035, .03, 0], (1, 0, -.6), .02, 'violet')
            for k in range(3):      # cheek ruff
                a = radians(-20 - 28 * k)
                p = V((s * .115 * cos(a), -.085, .115 * sin(a) - .005))
                spike(p, p + V((s * .062 * cos(a), .035, .062 * sin(a) - .012)), .022, 'lilac' if k % 2 else 'violet', (0, 0, 1))
        blade([(0, -.15, .028), (0, -.176, -.01), (0, -.166, -.052)], [.012, .02, .001], (1, 0, 0), .016, 'gold_hi')
        blade(circle((0, -.118, .098), .026, 8, a0=radians(-215), a1=radians(35)), [0, .009, .011, .009, 0],
              circle((0, 0, 0), 1, 8, a0=radians(-215), a1=radians(35)), .007, 'gold_hi')
        lat([(.12, .035), (.135, .028), (.145, .012)], 'gold', 8)
        tube(circle((0, 0, .173), .03, 12), .0075, 'gold', 5, closed=True)

    for s in (-1, 1):
        group('WingL' if s > 0 else 'WingR', (s * .19, .03, .98))
        root = V((s * .185, .035, .97))
        for i, (deg, length) in enumerate(((66, .33), (45, .335), (24, .3), (3, .27), (-19, .27), (-41, .27), (-62, .25))):
            a = radians(deg)
            way, side = V((s * cos(a), 0, sin(a))), V((-s * sin(a), 0, cos(a)))
            path = [root + way * length * t + side * (.03 * sin(pi * t) + .035 * t * t) + V((0, .07 * t * t + .006 * i, 0)) for t in (.12, .4, .65, .85, 1)]
            blade(path, [.016, .034, .038, .026, 0], side, .009, lambda j, q, i=i: ('violet' if q in (0, 1) else 'indigo_hi') if i % 2 else ('indigo_hi' if q in (0, 1) else 'indigo'))
            blade(path[:-1] + [path[-1] + way * .018], [.021, .042, .046, .034, 0], side, .0035, 'gold')
            blade([p + V((0, -.0095, 0)) for p in path[:-1]], [.003, .0045, .001], side, .004, 'cy')
        for i, (deg, length) in enumerate(((58, .17), (28, .165), (-2, .155), (-34, .15))):
            a = radians(deg)
            way, side = V((s * cos(a), 0, sin(a))), V((-s * sin(a), 0, cos(a)))
            blade([root + way * length * t + side * .02 * t + V((0, -.022 + .03 * t, 0)) for t in (0, .5, 1)], [.022, .036, 0], side, .012, 'gold' if i % 2 else 'gold_hi')
        with at(T(*(root + V((0, -.038, .005))))):
            star(.034, .046, 'gold_hi', .014)
            gem((0, -.016, 0), .011, .016, 'cy_hi')

    group('WispCore', (0, 0, mid))
    with at(T(0, 0, mid)):
        ball((0, 0, 0), .058, lambda j, i: 'cy_hi' if (i * 3 + j * 5) % 4 < 2 else 'cy', 8, 5)
        for q in (0, 60, 120):
            with at(R(q, 'Z')):
                star(.075, .125, ('au', 'au_hi'), .02, .33)
        for q in (0, pi):
            tube([(.105 * cos(q + t * 5), .1 * sin(q + t * 5), -.1 + .2 * t) for t in (k / 14 for k in range(15))], [.001, .007, .006, .001], 'cy', 4)


def lat_disc(r, key, n=12):
    ring = circle((0, 0, 0), r, n)
    face(ring, key)


# --------------------------------------------------------------------- 3. aetherite staff
def staff():
    group('Shaft')
    spine = spline([(0, 0, .02), (.03, .006, .24), (-.032, .016, .54), (.004, 0, .85), (.034, -.012, 1.14), (.004, 0, 1.38), (0, 0, 1.5)], 28)

    def along(z):
        for a, b in zip(spine, spine[1:]):
            if a.z <= z <= b.z:
                return a.lerp(b, (z - a.z) / (b.z - a.z))
        return spine[-1]
    tube(spine, [.034, .04, .036, .044, .036, .033, .034, .034, .04, .035, .043, .058, .052], lambda j, i: 'walnut_hi' if i % 3 == 0 else 'walnut', 9,
         lobes=lambda t, a: 1 + .17 * cos(3 * a + t * 15) + .06 * sin(5 * a - t * 31), reps=2)
    for z, deg, l in ((.36, 20, .07), (.62, 200, .055), (1.2, 150, .06)):   # snapped twigs
        a, p = radians(deg), along(z)
        tube([p, p + V((cos(a) * .035, sin(a) * .035, .02)), p + V((cos(a) * l, sin(a) * l, .055))], [.024, .015, .007], 'walnut', 5)
    for q in range(3):      # rootlets gripping the ferrule
        a = tau * q / 3 + .5
        tube([along(z) + V((cos(a + z * 4), sin(a + z * 4), 0)) * r for z, r in ((.07, .044), (.13, .042), (.2, .037), (.29, .028))], [.008, .013, .012, .004], 'walnut_hi', 5)
    lat([(0, .02), (.018, .036), (.05, .04), (.085, .05), (.097, .044)], lambda j, i: 'gold_hi' if j == 2 else 'gold', 9)
    for i in range(8):      # leather grip, each lap leaning on the next
        z = .74 + i * .043
        with at(T(*along(z)), R(9, 'Y'), R(5, 'X')):
            lat([(-.025, .037), (-.004, .05), (.02, .045), (.027, .037)], 'leather' if i % 2 else 'strap', 9, cap=False)
    for z in (.70, 1.09):
        with at(T(*along(z))):
            lat([(-.02, .042), (-.012, .056), (.012, .056), (.02, .042)], lambda j, i: 'gold_hi' if j == 1 else 'gold', 9)
    for dx, l in ((-.012, .16), (.014, .11)):       # tied thong with beads
        p = along(.70) + V((dx, -.046, -.01))
        tube([p, p + V((dx * .8, -.008, -l * .5)), p + V((dx * 1.4, .002, -l))], .0055, 'leather', 4)
        gem(p + V((dx * 1.4, .002, -l - .018)), .013, .022, 'cy', 'cy_hi')
    p = along(1.09)
    with at(T(p.x, p.y - .05, p.z)):
        star(.032, .045, 'gold_hi', .014)
        gem((0, -.014, 0), .011, .016, 'cy_hi')
    coil = [along(z) + V((cos(a), sin(a), 0)) * (.05 + .012 * ((z - 1.16) / .28)) for z, a in ((1.16 + .28 * k / 32, k * tau / 10) for k in range(33))]
    tube(coil, [.004, .011, .011, .011, .007], 'gold', 4)

    group('Crown', (0, 0, 1.45))
    for q in range(4):      # living wood tines
        a = tau * q / 4 + pi / 4
        pts = [(.02, 1.42), (.07, 1.485), (.112, 1.56), (.122, 1.635), (.098, 1.70)]
        tube(spline([(r * cos(a + .25 * (z - 1.42)), r * sin(a + .25 * (z - 1.42)), z) for r, z in pts], 6), [.03, .024, .018, .012, .003], 'walnut', 6)
    for s in (-1, 1):
        beam = spline([(s * .03, -.01, 1.42), (s * .1, -.015, 1.475), (s * .17, -.01, 1.57), (s * .19, 0, 1.69), (s * .155, .005, 1.81), (s * .15, 0, 1.9), (s * .18, -.01, 1.995)], 16)
        tube(beam, [.024, .024, .023, .021, .017, .012, .002], 'gold', 6)
        for i, tip in ((5, [(.03, .01, .015), (.045, .01, .10)]), (8, [(.028, -.02, .05), (.03, -.02, .13)]), (11, [(-.035, .0, .035), (-.075, 0, .11)]), (13, [(.04, .01, .03), (.055, .01, .085)])):
            b, (m, e) = beam[i], tip
            e = V((min(s * b.x + e[0], .224) - s * b.x, e[1], e[2]))
            tube([b, b + V((s * m[0] * .6, m[1], m[2])), b + V((s * e.x, e.y, e.z))], [.016, .013, .001], 'gold_hi' if i % 2 else 'gold', 5)
        # Filigree volutes at the root of each antler.
        c = V((s * .062, -.058, 1.525))
        tube([c + V((s * cos(t), 0, sin(t))) * (.042 - .0062 * t) for t in (-1.9 + k * 7.2 / 18 for k in range(19))], [.011, .010, .004], 'gold_hi', 4)
        tube(spline([(0, s * .03, 1.43), (0, s * .1, 1.5), (0, s * .135, 1.6), (.02, s * .11, 1.7), (.045, s * .125, 1.78)], 9), [.02, .017, .013, .001], 'gold', 5)
    with at(T(0, -.056, 1.455)):
        star(.036, .05, 'gold_hi', .016)
        gem((0, -.016, 0), .012, .019, 'vi_hi')
    lat([(1.40, .05), (1.412, .062), (1.432, .062), (1.445, .052)], 'gold', 10)

    group('Crystal', (0, 0, 1.735))
    with at(T(0, 0, 1.735), R(6, 'Y'), R(12, 'Z')):
        # Wide facets divided by narrow bright bevels.
        def ring(z, r): return [V((r * cos(a), r * sin(a), z)) for q in range(6) for a in (tau * q / 6 - .13, tau * q / 6 + .13)]
        shades = ['cy_hi', 'cy', 'cy_hi', 'vi', 'vi_hi', 'cy_lo', 'cy_hi', 'vi', 'cy_hi', 'cy', 'vi_hi', 'vi_lo']
        skin([ring(-.19, .004), ring(-.09, .078), ring(.075, .088), ring(.2, .004)],
             lambda j, i: shades[(i + 2 * j) % 12] if i % 2 else ('cy_hi' if j != 1 else 'vi_hi'))
    tube([V((.128 * cos(a), .128 * sin(a), 1.755 + .035 * sin(a + 1))) for a in (tau * k / 24 for k in range(24))], .006, 'gold_hi', 4, closed=True)
    for i in range(6):
        a = i * 2.2
        with at(T(.135 * cos(a), .13 * sin(a) - .01, 1.60 + .05 * i), R(25 * sin(i * 3), 'Y')):
            gem((0, 0, 0), .011 + .003 * (i % 2), .026 + .008 * (i % 2), 'vi' if i % 2 else 'cy', 'vi_hi' if i % 2 else 'cy_hi')


# --------------------------------------------------------------------- 4. relic hat
def hat():
    group('Hat')
    spine = spline([(0, 0, .05), (.0, .01, .16), (-.014, .018, .28), (-.012, .02, .4), (.03, .016, .52), (.105, .005, .612), (.19, -.01, .63), (.255, -.02, .575), (.275, -.028, .5)], 30)
    widths = [.186, .178, .158, .136, .116, .094, .07, .046, .026, .006]

    def crinkle(t, a):
        slump = sin(pi * min(1, max(0, (t - .22) / .6)))
        return 1 + .035 * sin(4 * a + 7 * t) + slump * (.085 * abs(sin(t * 19 + .55 * sin(a + .6))) ** .7 * 1.6 - .07 + .025 * sin(7 * a + t * 20))
    cone = tube(spine, widths, 'indigo', 22, lobes=crinkle, cap=False)

    def front(deg, v, lift=.006):
        """Seat on the cone at a compass bearing. 0 faces the viewer, positive goes right."""
        want = V((sin(radians(deg)), -cos(radians(deg))))
        best = max(range(110), key=lambda k: (lambda p: V((p.x - c0.x, p.y - c0.y)).normalized().dot(want))(on(cone, k / 110, v, 0, True).translation)
                   if (c0 := lerpv(spine, v)) else 0)
        m = on(cone, best / 110, v, 0, True)
        c = lerpv(spine, v)
        if (m.translation - c).dot(m @ V((0, -1, 0)) - m.translation) < 0:
            m = m @ R(180, 'Z')
        return m @ T(0, -lift, 0)

    def rim(a):
        wave = .034 * sin(2 * a + .9) + .021 * sin(3 * a - .5) + .010 * sin(5 * a)
        return .372 + .010 * sin(3 * a + 1) + .008 * sin(5 * a), wave

    def brim(q, a, drop=0):
        r, wave = rim(a)
        r = .168 + (r - .168) * q
        return V((r * cos(a), r * sin(a) * .97, .062 - .03 * q + wave * q ** 1.5 + .006 * sin(9 * a) * q - drop))
    turn = [tau * i / 40 for i in range(40)]
    top = [[brim(q, a) for a in turn] for q in (0, .28, .56, .8, 1)]
    skin(top, lambda j, i: 'indigo' if j < 3 else 'indigo_hi', cap=False, reps=5)
    skin([[brim(q, a, .014) for a in turn] for q in (0, .4, .75, 1)], 'plum', cap=False, reps=5)
    face([brim(0, a, .004) for a in turn], 'void')
    tube([brim(1, a, .007) for a in turn], .0105, lambda j, i: 'gold' if (j + i) % 2 else 'gold_hi', 5, closed=True)
    for i in range(30):     # running stitch
        a = tau * i / 30
        p, q = brim(.86, a), brim(.86, a + .1)
        w = V((cos(a), sin(a), 0)) * .0035
        up = V((0, 0, .0035))
        face([p - w + up, q - w + up, q + w + up, p + w + up], 'gold')

    group('Band')
    centre = lerpv(spine, .09)

    def hoop(t, lift):
        j = t * 30
        k = int(j)
        rows = [a.lerp(b, j - k) for a, b in zip(cone[k], cone[k + 1])]
        c = lerpv(spine, t)
        return [p + (p - c).normalized() * lift for p in rows]
    skin([hoop(.012, .002), hoop(.017, .012), hoop(.125, .013), hoop(.13, .001)], lambda j, i: 'leather' if j == 1 else 'strap', cap=False)
    for t in (.02, .122):
        tube(hoop(t, .012), .007, 'gold', 4, closed=True)
    with at(front(-8, .075, .018)):
        for a, b in (((-.042, -.034), (.042, -.034)), ((.042, -.034), (.042, .034)), ((.042, .034), (-.042, .034)), ((-.042, .034), (-.042, -.034))):
            w = V((b[0] - a[0], 0, b[1] - a[1])).normalized() * .006
            tube([V((a[0], 0, a[1])) - w, V((b[0], 0, b[1])) + w], .0085, 'gold_hi', 6)
        tube([(-.044, -.006, 0), (0, -.013, .002), (.05, -.006, 0)], [.006, .006, .003], 'gold', 5)
    for deg in (24, 38, 52, 66, -42, -58, -74):
        with at(front(deg, .072, .013)):
            star(.012, .012, 'gold_hi', .009, .7)

    group('Badges')

    def badge_moon(deg, v, r, tilt, key='gold'):
        base = front(deg, v, 0)
        path, sides = [], []
        for k in range(13):
            a = radians(-125 + 250 * k / 12 + tilt)
            q = V((r * cos(a), 0, r * sin(a)))
            # Bend onto the cone: fall away by the local curvature.
            q.y = q.x * q.x / (2 * .125) - .008
            path.append(base @ q)
            sides.append(base.to_3x3() @ V((cos(a), 0, sin(a))))
        blade(path, [0, .34 * r, .46 * r, .34 * r, 0], sides, .007, key)
    badge_moon(-24, .36, .047, 160, 'gold')
    with at(front(-8, .375, .008), R(8, 'Y')):
        star(.021, .028, 'gold_hi', .008)
    for deg, v, w in ((22, .3, .036), (2, .21, .018), (-52, .27, .02), (44, .42, .018), (12, .5, .022), (88, .3, .03), (140, .32, .028), (190, .28, .036), (-100, .35, .028), (236, .42, .02)):
        with at(front(deg, v, .007), R(deg % 23 - 8, 'Y')):
            star(w * .85, w * 1.1, 'gold_hi' if w > .025 else 'gold', .009, .36)
    for deg in (-64, -20, 25, 74, 130, 185, 235):       # brim constellations
        a = radians(deg - 90)
        with at(T(*brim(.56, a)), T(0, 0, .004), R(degrees(a) + 90, 'Z'), R(-90, 'X')):
            star(.024, .032, 'gold_hi', .007, .36)
    with at(front(50, .2, .005)):      # a mended corner
        plate([(-.03, -.03), (.028, -.035), (.033, .026), (-.026, .031)], .003, .005, 'plum', 'violet')
        for x, z, r in ((-.031, 0, 90), (.033, -.004, 90), (0, -.034, 0), (.002, .031, 0)):
            with at(T(x, -.005, z), R(r, 'Y')):
                box((0, 0, 0), (.004, .004, .02), 'gold_hi')

    group('Charm', spine[-1])
    tip = spine[-1]
    ball(tip, .013, 'gold', 7, 4)
    for i in range(4):
        tube(circle(tip + V((0, 0, -.022 - .017 * i)), .0095, 6, u=(1, 0, 0) if i % 2 else (0, 1, 0)), .0028, 'gold_hi', 3, closed=True)
    with at(T(tip.x, tip.y, tip.z - .118)):
        lat([(.012, .017), (.025, .013), (.036, .004)], 'gold', 6)
        gem((0, 0, .008), .021, .012, 'cy', 'cy_hi', 6, 3.6)
        tube(circle((0, 0, -.006), .032, 10, a0=radians(-205), a1=radians(25)), [.001, .005, .001], 'gold', 4)


def lerpv(path, t):
    s = min(max(t, 0), 1) * (len(path) - 1)
    i = min(int(s), len(path) - 2)
    return path[i].lerp(path[i + 1], s - i)


# --------------------------------------------------------------------- 5. hacker phantom
def cube(p, s, key, spin=0):
    with at(T(*p), R(spin, 'Z'), R(spin * .6, 'X')):
        box((0, 0, 0), (s, s, s), key)


def phantom():
    # Obsidian lives in the bone/wine swatches here (see OBSIDIAN).
    ob, ob_hi, ob_lo, robe, robe_hi, robe_lo = 'bone', 'bone_hi', 'bone_lo', 'wine', 'wine_hi', 'wine_lo'
    rng = random.Random(144)
    group('Robe')
    lat([(.03, .25), (.3, .215), (.8, .165), (1.15, .165), (1.42, .15)], lambda j, i: robe_hi if i % 4 == 0 else robe, 18, .82, fold=.05)
    ends = [.22, .1, .03, .1, .22]

    def stole(u, v):
        x = (-1, -.84, 0, .84, 1)[round(u * 4)]
        z = ends[round(u * 4)] + (1.4 - ends[round(u * 4)]) * v
        return (x * (.075 + .035 * (1 - v)), -.148 - .105 * (1 - v) ** 1.3 + .02 * x * x, z)
    panel = sheet(stole, 4, 6, lambda j, i: 'gold' if i in (0, 3) else robe_lo, robe_lo, .01)
    for v, w in ((.16, .03), (.36, .024), (.54, .02)):
        with at(on(panel, .5, v, .008)):
            star(w, w * 1.7, 'cy', .01)
    for x in (-.13, .13):
        wire(panel, [(.5 + x, .02), (.5 + x, .22), (.5 + x * .4, .28), (.5 + x * .4, .44), (.5 + x, .5), (.5 + x, .7)], .0042, 'cy')

    group('Cloak')
    nu = 44
    hem = [(0 if i % 4 == 0 else .13 + rng.uniform(0, .13) if i % 4 == 2 else .07 + rng.uniform(-.02, .04)) for i in range(nu + 1)]

    def cloak(u, v):
        i = round(u * nu)
        a = radians(-90 + 27 + 306 * u)
        k = 1 - v
        r = .175 + .085 * k ** .5 + .235 * k ** 2.1
        crease = (1 if i % 2 else -1) * (.012 + .03 * k) + .035 * k * sin(i * .9)
        r += crease + (.05 * k ** 3 if i % 4 == 0 else 0)
        z = hem[i] + (1.46 - hem[i]) * v
        return (r * cos(a) + .075 * k * k, r * .88 * sin(a) + .02 + .1 * k * k, z)
    outer = sheet(cloak, nu, 6, lambda j, i: ob_hi if i % 4 == 0 and j < 5 else ob if j else ob_lo, reps=11)
    skin([[p.lerp(V((.03, .05, p.z)), .045) for p in row] for row in outer], 'indigo_lo', ring=False)
    for i, end in ((0, -1), (nu, -1)):     # gilt front edges
        tube([row[i] for row in outer], [.008, .011, .011, .008], 'gold', 4)
    # Circuit traces crawl up from the hem, ending in solder stars.
    for ridge, reach, jog in ((3, .52, 2), (7, .34, -2), (11, .46, 2), (15, .3, 2), (19, .5, -2), (23, .6, 2), (27, .4, 2), (31, .3, -2), (35, .48, -2), (39, .34, 2), (43, .52, -2)):
        u, e = ridge / nu, (ridge + jog) / nu       # ride the outward creases
        trace = [(u, .14), (u, .14 + reach * .3), (e, .2 + reach * .3), (e, .14 + reach * .7), (u, .2 + reach * .7), (u, .14 + reach)]
        wire(outer, trace, .005, 'cy', .01)
        with at(on(outer, u, .14 + reach, .016)):
            star(.017, .024, 'cy_hi', .008)

    group('Mantle', (0, 0, 1.45))
    cut = [1.2 - (.12 if i % 2 == 0 else 0) + .05 * sin(i * 2.1) for i in range(23)]

    def mantle(u, v):
        i = round(u * 22)
        a = radians(-90 + 16 + 328 * u)
        k = 1 - v
        r = .13 + .2 * k ** .75 + (.018 if i % 2 else -.012) * k
        return (r * cos(a) * 1.16, r * .86 * sin(a) + .015, cut[i] + (1.53 - cut[i]) * v - .02 * k)
    cape = sheet(mantle, 22, 3, lambda j, i: ob_hi if j == 1 and i % 2 else ob, 'indigo_lo', .014)
    tube([p for p in cape[0]], .0075, 'gold', 4)
    for s in (-1, 1):       # volcanic-glass shoulder shards
        for x, y, z, dx, dy, dz, w in ((.24, -.05, 1.4, .13, -.05, .2, .05), (.26, .03, 1.4, .2, .02, .28, .062), (.2, .1, 1.42, .13, .08, .3, .05), (.29, -.01, 1.33, .19, -.02, .1, .045), (.16, -.1, 1.45, .07, -.07, .13, .036)):
            a = V((s * x, y, z))
            blade([a, a + V((s * dx * .45, dy * .4, dz * .32)), a + V((s * dx, dy, dz))], [w * .8, w, 0], (0, 1, .15), w * .6,
                  lambda j, i: 'violet' if i == 0 and j else ob_hi if i in (1, 2) else ob)
    with at(T(0, -.165, 1.42)):
        star(.06, .082, 'gold', .022)
        gem((0, -.022, 0), .02, .032, 'cy', 'cy_hi')
    for s in (-1, 1):
        tube(spline([(s * .04, -.17, 1.42), (s * .12, -.225, 1.35), (s * .2, -.2, 1.4)], 6), .007, 'gold', 4)

    group('Cowl', (0, 0, 1.5))
    arch = [(-.085, 1.43), (-.15, 1.49), (-.178, 1.59), (-.165, 1.7), (-.115, 1.81), (-.05, 1.895), (0, 1.945)]
    arch += [(-x, z) for x, z in arch[-2::-1]]
    lean = lambda z: -.045 * max(0, (z - 1.45) / .5) ** 1.5

    def hoodrow(scale, y, lift=0, keep=1.0, mid=1.6):
        return [V((x * scale, y + lean(z) * keep + .05 * (1.6 - z) * (z < 1.6), mid + (z - mid) * scale + lift * max(0, (z - 1.6) / .345))) for x, z in arch]
    shell = [hoodrow(1, -.205, .02), hoodrow(1.1, -.15, .015), hoodrow(1.15, -.03), hoodrow(1.1, .08, .0, 1, 1.55), hoodrow(.93, .165, .02, .5, 1.5), hoodrow(.6, .225, .02, 0, 1.46), hoodrow(.2, .25, 0, 0, 1.42)]
    skin(shell, lambda j, i: ob_hi if i in (5, 6) or (j == 0 and i % 2) else ob, ring=False)
    skin([hoodrow(1, -.205, .02), hoodrow(.86, -.18), hoodrow(.82, -.08), hoodrow(.74, .03)], lambda j, i: 'indigo_lo' if j == 0 else 'void', ring=False)
    face(hoodrow(.75, .03), 'void')
    tube(hoodrow(1, -.21, .02), [.007, .011, .013, .011, .007], 'gold', 5)
    spike((0, -.235, 1.94), (0, -.3, 2.0), .02, 'gold')
    # Mask: a kite of black glass with a visor of raised pixels.
    with at(T(0, -.115, 1.625), R(6, 'X')):
        plate([(0, -.165), (.085, -.075), (.118, .03), (.085, .125), (0, .165), (-.085, .125), (-.118, .03), (-.085, -.075)], .02, .022, robe_lo, robe_hi)
        for r, line in enumerate(('#.......#', '###...###', '#########', '.###.###.', '..#...#..', '..#......', '......#..')):
            for c, ch in enumerate(line):
                if ch == '#':
                    x, z = (c - 4) * .0235, .055 - r * .0235
                    hot = r in (1, 2) and c in (1, 2, 6, 7)
                    box((x, -.033 + abs(x) * .12, z), (.0195, .014, .0195), 'cy_hi' if hot else 'cy' if r < 4 else 'cy_lo')

    group('DataHalo', (0, .2, 1.56))
    with at(T(0, .2, 1.56), R(-4, 'Y')):
        def arc(a0, a1, r, w, d, key, slip=(0, 0)):
            n = max(2, round((a1 - a0) / 11))
            rows = []
            for k in range(n + 1):
                a = radians(a0 + (a1 - a0) * k / n)
                q = V((cos(a), 0, sin(a)))
                c = V((slip[0], 0, slip[1]))
                rows.append([c + q * (r - w) + V((0, -d, 0)), c + q * (r + w) + V((0, -d, 0)), c + q * (r + w) + V((0, d, 0)), c + q * (r - w) + V((0, d, 0))])
            skin(rows, key)
        for a0, a1, slip in ((-38, 8, (.014, -.012)), (14, 47, (.0, .0)), (53, 84, (.012, .016)), (91, 128, (0, .006)), (134, 163, (-.016, .01)), (169, 222, (-.004, -.006))):
            arc(a0, a1, .44, .021, .014, lambda j, i: 'gold_hi' if i == 0 else 'gold', slip)
        for a0, a1 in ((-30, -4), (4, 38), (58, 70), (76, 112), (118, 126), (140, 176), (184, 214)):
            arc(a0, a1, .388, .0085, .008, 'cy')
        for a in range(-20, 216, 20):       # ticks, like sectors on a disk
            q = V((cos(radians(a)), 0, sin(radians(a))))
            long = a % 40 == 20
            spike(q * .455, q * (.53 if long else .492), .017 if long else .011, 'gold_hi' if long else 'cy_hi', (0, 1, 0))
        for a, r, s in ((11, .47, .03), (50, .425, .026), (87, .47, .032), (131, .43, .028), (166, .475, .03), (30, .33, .02), (150, .34, .02), (72, .52, .018), (112, .515, .02), (-8, .55, .02)):
            cube((r * cos(radians(a)), -.01, r * sin(radians(a))), s, 'cy_hi' if s < .021 else 'cy', a)

    def sleeve(points, radii, droop, name, origin):
        group(name, origin)
        path = [V(p) for p in points]
        rows = tube(path, radii, lambda j, i: ob_hi if i % 4 == 0 else ob, 12, lobes=lambda t, a: 1 + (.09 if round(a / tau * 12) % 2 else -.05) * t, cap=False)
        cuff = []
        for i, p in enumerate(rows[-1]):        # torn bell cuff
            c = path[-1]
            w = (path[-1] - path[-2]).normalized()
            low = max(0, (c.z - p.z) / radii[-1])
            cuff.append(p + (p - c) * .12 + w * (.05 if i % 2 else -.015) + V((0, 0, -droop * low)))
        skin([rows[-1], cuff], 'gold', cap=False)
        skin([[c.lerp(p, .93) for p in cuff], [c.lerp(p, .8) for p in rows[-2]]], 'indigo_lo', cap=False)

    def claw(wrist, m, spread, curl):
        """Gauntlet in local axes: fingers along +x, palm up +z."""
        with at(T(*wrist), m):
            tube([(-.1, 0, -.005), (-.02, 0, 0)], [.034, .028], robe_hi, 7)
            tube([(-.03, 0, 0), (-.012, 0, 0)], .036, 'gold', 7)
            ball((.028, 0, 0), (.05, .046, .02), ob_hi, 8, 4)
            for i in range(4):
                y = (i - 1.5) * .024
                l = 1 - .1 * abs(i - 1.4)
                q = y * spread
                tube([(.06, y, 0), (.1 * l + .01, y + q * .5, .004 + curl * .3), (.145 * l, y + q, .02 + curl * .8), (.158 * l, y + q * 1.1, .05 + curl * 1.3)], [.014, .0135, .011, .001], ob_hi if i % 2 else ob, 5)
            tube([(.005, -.035, .005), (.035, -.075, .02), (.065, -.085, .06)], [.016, .013, .001], ob_hi, 5)

    sleeve([(-.2, 0, 1.4), (-.31, -.05, 1.3), (-.41, -.15, 1.23), (-.47, -.25, 1.225)], [.085, .1, .105, .115], .13, 'ArmR', (-.2, 0, 1.4))
    way = V((-.5, -.85, .05)).normalized()
    across = V((0, 0, 1)).cross(way).normalized()
    m = Matrix((way, across, way.cross(across))).transposed().to_4x4()
    claw((-.52, -.335, 1.232), m, .7, .025)
    sleeve([(.2, 0, 1.4), (.32, -.02, 1.25), (.38, -.08, 1.08), (.4, -.15, .98)], [.085, .1, .105, .11], .08, 'ArmL', (.2, 0, 1.4))
    way = V((.12, -.5, -.85)).normalized()
    across = V((1, 0, .1)).cross(way).normalized().cross(way).normalized()
    m = Matrix((way, across, way.cross(across))).transposed().to_4x4()
    claw((.412, -.195, .9), m, .9, .015)

    group('FloppyCube', (-.575, -.43, 1.42))
    with at(T(-.575, -.43, 1.42), R(24, 'Z'), R(-12, 'X')):
        h = .078
        box((0, 0, 0), (h * 2, h * 2, h * 2), 'cy_lo')
        for a in range(3):
            for u in (-h, h):
                for v in (-h, h):
                    p, q = [0, 0, 0], [0, 0, 0]
                    p[a], q[a] = -h - .006, h + .006
                    p[(a + 1) % 3] = q[(a + 1) % 3] = u
                    p[(a + 2) % 3] = q[(a + 2) % 3] = v
                    tube([p, q], .009, 'gold', 4)
        for turn in (R(0, 'Z'), R(90, 'Z'), R(180, 'Z'), R(-90, 'Z'), R(-90, 'X')):
            with at(turn, T(0, -h, 0)):
                def tile(pts, key, d): face([(x * h, -d, z * h) for x, z in pts], key)
                def rect(x0, z0, x1, z1): return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
                tile([(-.68, -.7), (.68, -.7), (.68, .5), (.48, .7), (-.68, .7)], 'cy', .004)
                tile(rect(-.36, .18, .34, .7), 'cy_hi', .007)
                tile(rect(.06, .28, .22, .6), 'void', .009)
                tile(rect(-.48, -.7, .48, -.06), 'cy_hi', .007)
                for z in (-.24, -.44):
                    tile(rect(-.34, z - .035, .34, z + .035), 'cy_lo', .009)
    for i in range(6):
        a = i * 2.4
        cube((-.575 + .14 * cos(a), -.43 + .12 * sin(a), 1.33 + .045 * i), .012 + .005 * (i % 3), 'cy_hi' if i % 2 else 'au', i * 31)

    group('Glitch', (.45, .1, .5))       # the cloak's trailing side breaks into pixels
    for i in range(20):
        t = i / 19
        p = (.5 + .16 * t + rng.uniform(-.06, .07), .12 + rng.uniform(-.16, .14), .1 + .95 * t ** 1.2 + rng.uniform(-.04, .04))
        cube(p, .055 * (1 - .72 * t) * rng.uniform(.75, 1.15), ('cy' if i % 3 == 1 else ob_hi if i % 3 else 'violet'), rng.uniform(0, 60))


def wire(rows, uvs, w, key, lift=.008):
    """Thin raised trace drawn in a surface's own (u, v), subdivided to follow the folds."""
    pts = [uvs[0]]
    for (a, b), (c, d) in zip(uvs, uvs[1:]):
        n = max(1, round(max(abs(c - a) * 88, abs(d - b) * 6)))
        pts += [(a + (c - a) * k / n, b + (d - b) * k / n) for k in range(1, n + 1)]
    seats = [on(rows, u, v, lift) for u, v in pts]
    path = [m.translation for m in seats]
    for i in range(len(path) - 1):
        way = (path[i + 1] - path[i]).normalized()
        out = -(seats[i].to_3x3() @ V((0, 1, 0)))
        side = way.cross(out).normalized() * w
        over = way * w * .6
        a, b = path[i] - over, path[i + 1] + over
        face([a - side, a + side, b + side, b - side], key)


# --------------------------------------------------------------------- export
ASSETS = dict(
    skeleton_sentinel_v4=(skeleton, {}), wisp_lantern_familiar_v4=(wisp, {}), wizard_staff_aetherite_v4=(staff, {}),
    wizard_hat_relic_v4=(hat, {}), hacker_phantom_v4=(phantom, OBSIDIAN))


def document(path):
    buf = path.read_bytes()
    return json.loads(buf[20:20 + struct.unpack_from('<I', buf, 12)[0]])


def triangles(path):
    doc = document(path)
    return sum(doc['accessors'][p['indices']]['count'] // 3 for m in doc['meshes'] for p in m['primitives'])


def build(name):
    make, override = ASSETS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups.clear()
    make()
    objects = realize(paint(override))
    path = OUT / (name + '.glb')
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
                              export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT')
    count = triangles(path)
    corners = [ob.matrix_world @ v.co for ob in objects for v in ob.data.vertices]
    size = [max(p[i] for p in corners) - min(p[i] for p in corners) for i in range(3)]
    print('GEAR', name, count, 'tris', 'WxHxD %.2f %.2f %.2f' % (size[0], size[2], size[1]), 'floor %.4f' % min(p.z for p in corners),
          path.stat().st_size // 1024, 'KiB', {ob.name: sum(len(f.vertices) - 2 for f in ob.data.polygons) for ob in objects})
    if not BUDGET[0] <= count <= BUDGET[1]:
        print('GEAR OVER BUDGET', name, count)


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
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    if not any(d.use for d in prefs.devices):
        raise RuntimeError('No OPTIX device')
    sc.cycles.device = 'GPU'
    sc.cycles.denoiser = 'OPTIX'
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
    prof = [(-6, 0), (1.6, 0)] + [(1.6 + 1.6 * sin(a), 1.6 - 1.6 * cos(a)) for a in (pi / 2 * k / 10 for k in range(1, 11))] + [(3.2, 9)]
    verts = [(x, y, z) for y, z in prof for x in (-14, 14)]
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


LINEUP = [('skeleton_sentinel_v4', -2.12, 0, 14, 'Skeleton Sentinel'), ('wisp_lantern_familiar_v4', -.92, 0, 8, 'Wisp Lantern Familiar'),
          ('wizard_staff_aetherite_v4', -.02, 0, -8, 'Aetherite Staff'), ('wizard_hat_relic_v4', .84, .62, 0, 'Relic Hat'),
          ('hacker_phantom_v4', 2.08, 0, -8, 'Hacker Phantom')]


def proof():
    sc = studio(1600, 900)
    backdrop()
    for name, x, plinth, yaw, _ in LINEUP:
        place(name, x, 0, plinth, yaw)
        if plinth:
            stone, trim = matte('Plinth', (.12, .10, .24), .7), matte('Plinth trim', (.62, .36, .1), .4)
            for r, z0, z1, m in ((.36, 0, .09, stone), (.29, .09, plinth - .09, stone), (.335, plinth - .09, plinth - .065, trim), (.36, plinth - .065, plinth, stone)):
                ring = [(x + r * cos(tau * i / 8 + pi / 8), r * sin(tau * i / 8 + pi / 8)) for i in range(8)]
                solid('Plinth', [(*p, z0) for p in ring] + [(*p, z1) for p in ring],
                      [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)] + [tuple(range(8, 16))], m)
    lamp((-3.6, -4.6, 4.4), (-.2, 0, .9), 520, 2.4, (1, .74, .48))
    lamp((4.2, -4.2, 2.4), (.6, 0, .9), 170, 3.2, (.62, .66, 1))
    lamp((3.4, 2.4, 3.6), (.8, 0, 1.1), 420, 1.8, (.32, .78, 1))
    lamp((-3.6, 2.4, 3.2), (-1, 0, 1.1), 330, 1.8, (.62, .42, 1))
    cam = camera((0, -9.2, 1.75), (0, 0, .97), 62)
    font = Path('C:/Windows/Fonts/georgia.ttf')
    face_font = bpy.data.fonts.load(str(font)) if font.exists() else None
    ink, small = matte('Caption', (1, .83, .55), 1, .85), matte('Caption small', (.5, .85, .95), 1, .6)
    for name, x, _, _, title in LINEUP:
        for text, size, drop, mat in ((title, .098, 0, ink), (f'{triangles(OUT / (name + ".glb")):,} tris', .068, .105, small)):
            curve = bpy.data.curves.new(text, 'FONT')
            curve.body, curve.size, curve.align_x = text, size, 'CENTER'
            if face_font:
                curve.font = face_font
            curve.materials.append(mat)
            ob = bpy.data.objects.new(text, curve)
            bpy.context.collection.objects.link(ob)
            ob.location = (x * .9, -.95 - drop * 2.2, .12 - drop * .95)
            ob.rotation_euler = cam.rotation_euler
            ob.visible_shadow = False
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('GEAR sheet', SHEET, sc.cycles.device)


def review(folder, names):
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name in names:
        sc = studio(1500, 1000)
        backdrop()
        tall = {'skeleton_sentinel_v4': 1.9, 'wisp_lantern_familiar_v4': 1.4, 'wizard_staff_aetherite_v4': 2.0, 'wizard_hat_relic_v4': .75, 'hacker_phantom_v4': 2.1}[name]
        for x, yaw in ((-.62, 16), (.62, 155)):
            place(name, x * tall * .72, yaw=yaw)
        k = tall / 2
        lamp((-3 * k, -4 * k, 4 * k), (0, 0, k), 330 * k * k, 2 * k, (1, .76, .5))
        lamp((3.6 * k, -3.4 * k, 2 * k), (0, 0, k), 120 * k * k, 2.6 * k, (.62, .66, 1))
        lamp((2.4 * k, 2 * k, 3.2 * k), (0, 0, k), 260 * k * k, 1.5 * k, (.32, .78, 1))
        camera((0, -7 * k, 2.1 * k), (0, 0, .98 * k), 70)
        sc.render.filepath = str(Path(folder) / (name + '.png'))
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    mode = os.getenv('GEAR_MODE', 'both')
    chosen = [n for n in ASSETS if n in os.getenv('GEAR_ONLY', ','.join(ASSETS)).split(',')]
    OUT.mkdir(parents=True, exist_ok=True)
    if mode in ('build', 'both'):
        for asset in chosen:
            build(asset)
    if os.getenv('GEAR_REVIEW'):
        review(os.environ['GEAR_REVIEW'], chosen)
    if mode in ('proof', 'both'):
        proof()
    print('GEAR done')
