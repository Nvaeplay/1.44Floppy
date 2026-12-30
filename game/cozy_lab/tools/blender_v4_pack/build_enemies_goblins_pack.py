"""Goblin Hollow clan and Plunder Court (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_enemies_goblins_pack.py -- [build] [sheet] [only=shaman,king] [review=DIR]

With no words after `--` it builds everything and renders the sheet. `review=DIR` also saves a
front and back plate per goblin. Sculpted like the v2 goblins: millimetres, Z up, looking
along -Y (Godot +Z), goblin's left hand at +X. Each figure is scaled to its brief height last.
"""
import bpy, bmesh, json, random, struct, sys
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, radians, sqrt
from pathlib import Path
from mathutils import Vector as V, Matrix, Euler

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB / 'assets/models_v4_pack/enemies_goblins'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_32_enemies_goblins.png'
BUDGET = (900, 5200)
GLOW_POWER = 1.5

# ------------------------------------------------------------------ paint
# name: brush, dark cut, local colour, exposed ridge. The first rows are the v2 goblin inks.
INKS = dict(
    bark=('bark', '301927', '855248', 'daa270'), sap=('bark', '371e2a', 'a66c50', 'f1bc82'),
    shade=('bark', '170f20', '482737', '986049'), void=('void', '0a0712', '1c101f', '381c2a'),
    plum=('leaf', '1b1731', '663267', 'c46abd'), moss=('leaf', '12272b', '2f694b', '8fb74d'),
    lime=('leaf', '293422', '8aa942', 'e8e977'), rust=('leaf', '3f111e', 'b8402a', 'ff9a4c'),
    hide=('hide', '291627', '714131', 'bf7546'), tan=('hide', '492021', 'ab5231', 'f1ac5c'),
    belt=('hide', '190f21', '3c2127', '834b37'), gold=('metal', '51242a', 'c88839', 'ffe291'),
    thread=('thread', '70311a', 'e6af69', 'ffe5ae'), ivory=('bone', '6b4a3c', 'dfc596', 'fff3cf'),
    iron=('iron', '15131f', '474a5c', '9a9fb2'), steel=('iron', '393044', 'a8a9ad', 'fcf9ee'),
    wood=('plank', '2a1524', '7d4a35', 'cf8f55'), scarlet=('cloth', '270c1c', 'a81c28', 'f2523a'),
    cloth=('cloth', '1a2524', '476b37', 'bacc68'), dusk=('cloth', '0f1430', '2b3f72', '6f9ac4'),
    violet=('cloth', '1c103d', '563092', 'af71dc'), orange=('cloth', '4a1420', 'd0581f', 'ffb54a'),
    cap=('cap', '4c0f3a', 'b52a68', 'ff7a92'), gill=('gill', '3a2350', '9a6a9a', 'f2cfc4'),
    fur=('fur', '17132f', '453c78', '8f86c4'), furlo=('fur', '2a2142', '7a6a96', 'cfbcd2'),
    pink=('hide', '4a2036', 'b0647a', 'f0aca6'), ermine=('fur', '6b5a70', 'd8c8c8', 'fff8ea'),
    capeA=('moon', '1c103d', '5a34a0', 'a878e0'), capeB=('star', '0b2a3c', '14707f', '56c8c0'),
    capeC=('rune', '330d22', '9c2340', 'e8604e'), capeD=('star', '33200f', '9c6a22', 'eab550'),
    amber=('glow', 'cc510a', 'ffa51e', 'fff0a0'), eye=('glow', 'cc510a', 'ffc828', 'fff6ab'),
    ember=('glow', 'aa0b04', 'ff3a0a', 'ffc348'), cyan=('glow', '0062cd', '10d8ff', 'd0ffff'),
    emerald=('glow', '04754a', '1cf08c', 'd0ffd8'), gem=('glow', '4a18a0', 'a444ff', 'f4c0ff'),
    white=('glow', 'ffd060', 'fff0b0', 'ffffff'))


def rgb(code):
    return np.array(list(bytes.fromhex(code))) / 255.


def brush(kind, u, v, rand):
    """One 128 px tile. Returns height, roughness, metal, glow and an optional gilt motif."""
    def bell(d, w):
        return np.exp(-(d / w) ** 2)

    def flecks(s, t, n):
        grid = rand.random((n + 2, n + 2)) - .5
        return grid[(s * n).astype(int) % n, (t * n).astype(int) % n]
    x = u + .016 * np.sin(8 * v + u * 14) + .008 * np.cos(14 * v - 21 * u)
    grain = .055 * flecks(x, v * .37, 24) + .04 * flecks(x, v * .33, 55) + .018 * flecks(x, v, 112)
    q = .48 + .12 * np.sin(x * 22 + 2 * v) + grain
    rough, metal, light, motif = .77, 0, None, None
    if kind == 'bark':
        q = .49 + .13 * v + grain
        for a, b in ((.32, .39), (.77, .74)):
            r = np.hypot(x - a, (v - b) * .45)
            x = x + .057 * np.sign(x - a) * bell(r, .074)
            q += .23 * bell(r - .034, .007) - .37 * bell(r - .023, .011)
        for j in range(10):
            d = x - (j + .15) / 10 - .021 * np.sin(v * 5 + j) - .006 * np.abs(np.sin(24 * v + j))
            w = .003 + .015 * (.5 + .5 * np.sin(6 * v + j * 5)) ** 2
            q += .15 * bell(d - .026, .03) + .23 * bell(d - w - .006, .006) - .44 * bell(d, w) - .15 * bell(d + .014, .032)
        q += .05 * np.cos(211 * x + v * 6) + .085 * np.sin(114 * x + v * 8)
    elif kind == 'plank':
        q = .5 + grain + .07 * np.sin(90 * x + 5 * v) + .06 * np.sin(37 * x - 4 * v)
        for j in range(5):
            d = u - j / 4
            q += -.5 * bell(d, .014) + .2 * bell(np.abs(d) - .03, .012)
    elif kind == 'leaf':
        d = np.abs(u - .5)
        t = (v - d * .68 + .06 * np.cos(12 * d)) * 4.7
        q = .38 + .26 * v + .065 * np.sin(t * 6.28) + grain - .15 * d + .085 * (u > .5)
        q += .31 * bell(d, .022) + .18 * bell(t - np.round(t), .06) + .27 * bell(d - .49, .028)
    elif kind in ('hide', 'cloth'):
        q += .13 * np.sin(43 * x) + .06 * np.sin(81 * x) if kind == 'cloth' else .1 * flecks(x, v, 45)
        q += .26 * bell(v - .97, .022) + .18 * bell(v - .025, .017) - .17 * bell(v - .09, .027)
    elif kind in ('moon', 'star', 'rune'):
        q = .46 + .10 * np.sin(x * 40 + 3 * v) + .05 * np.sin(97 * x) + grain
        edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
        q += -.3 * bell(edge, .016) + .12 * bell(edge - .045, .014)
        run = np.where((edge == u) | (edge == 1 - u), v, u)
        ink = np.where((np.abs(edge - .085) < .013) & (np.sin(run * tau * 9) > -.1), 1., 0.)    # tacking stitches
        X, Y = u - .5, v - .52
        def sparkle(cx, cy, s):
            return np.clip((s - (np.sqrt(np.abs(X - cx) + 1e-6) + np.sqrt(np.abs(Y - cy) + 1e-6)) ** 2) * 60, 0, 1)
        if kind == 'moon':
            ink = np.maximum(ink, np.clip(np.minimum(.25 - np.hypot(X, Y), np.hypot(X - .12, Y - .07) - .21) * 60, 0, 1))
            ink = np.maximum(ink, sparkle(.17, .1, .13))
        elif kind == 'star':
            for a in ((0, 0, .34), (-.24, .23, .13), (.25, -.21, .15), (.23, .25, .10)):
                ink = np.maximum(ink, sparkle(*a))
        else:       # a glyph that reads as a circuit
            for x0, y0, x1, y1 in ((-.2, -.24, -.2, .24), (-.2, .24, .08, .24), (.08, .24, .08, .02), (-.2, .02, .22, .02), (.22, .02, .22, -.24), (0, -.24, .22, -.24)):
                t = np.clip(((X - x0) * (x1 - x0) + (Y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
                ink = np.maximum(ink, np.clip((.026 - np.hypot(X - x0 - t * (x1 - x0), Y - y0 - t * (y1 - y0))) * 90, 0, 1))
        q += .25 * ink
        motif = ink
    elif kind in ('metal', 'thread'):
        q += .33 * np.cos(12 * v + 3 * x) + .14 * np.sin(33 * x - 7 * v)
        rough, metal = (.34, .78) if kind == 'metal' else (.65, 0)
    elif kind == 'iron':
        q = .46 + .14 * flecks(x, v, 9) + .10 * flecks(v, x, 19) + grain + .16 * np.cos(9 * v + 2 * x)
        for a, b, c in ((.2, .3, 2.2), (.6, .7, -1.4), (.8, .2, .8), (.4, .85, -2.6)):
            q += .3 * bell((u - a) * c - (v - b), .012) * bell(u - a, .12)
        rough, metal = .46, .62
    elif kind == 'bone':
        q = .62 + .16 * np.sin(9 * v + 5 * x) + grain
        for a in (.22, .55, .83):
            q -= .3 * bell(u - a - .03 * np.sin(23 * v + a * 40), .008) * bell(v - a, .3)
        rough = .6
    elif kind == 'cap':
        q = .30 + .42 * v + .06 * np.sin(x * 60) + grain + .1 * flecks(x, v, 14)
        rough = .42
    elif kind == 'gill':
        q = .45 + .42 * np.cos(u * tau * 14) + .12 * v
    elif kind == 'fur':
        q = .40 + .12 * v + .5 * flecks(x + .05 * np.sin(v * 20), v * .22, 38) + .35 * flecks(x, v * .30, 70)
        q += .10 * np.sin(v * tau * 5 + 4 * np.sin(u * 19))
        rough = .9
    elif kind == 'glow':
        q = np.clip(.28 + .5 * v + .2 * np.cos(25 * u + v * 2), 0, 1)
        light, rough = .35 + .65 * q, .28
    else:
        q, rough = q * .57, .97
    return np.broadcast_to(q, u.shape), rough, metal, light, motif


def rows_for(names):
    return max(4, (len(names) + 3) // 4)


def paint(names):
    deep = 128 * rows_for(names)
    maps = {k: np.zeros((deep, 512, 3)) for k in ('albedo', 'orm', 'normal', 'emissive')}
    maps['normal'][:] = (.5, .5, 1)
    v, u = (np.indices((128, 128)) - 6) / 115
    rand = np.random.default_rng(41)
    for i, name in enumerate(names):
        kind, *swatch = INKS[name]
        low, mid, high = map(rgb, swatch)
        q, rough, metal, light, motif = brush(kind, u, v, rand)
        zone = np.s_[i // 4 * 128:i // 4 * 128 + 128, i % 4 * 128:i % 4 * 128 + 128]
        h = np.clip(q, 0, 1)[..., None] * 2
        col = low + (mid - low) * np.minimum(h, 1) + (high - mid) * np.maximum(h - 1, 0)
        if motif is not None:
            col = col + (rgb('ffd27a') * (.8 + .2 * np.sin(u * 60))[..., None] - col) * motif[..., None]
        maps['albedo'][zone] = col
        if light is not None:      # light carries the colour, so lamps cannot wash it out
            maps['albedo'][zone] = col * .45
            maps['emissive'][zone] = (mid + (high - mid) * np.maximum(h - 1, 0) * .8) * light[..., None]
        maps['orm'][zone] = np.stack((np.clip(.75 + .35 * q, 0, 1), rough + .13 * (.5 - q), q * 0 + metal), -1)
        dy, dx = np.gradient(q)
        n = np.stack((-dx, -dy, np.ones_like(dx) * .62), -1)
        maps['normal'][zone] = .5 + .5 * n / np.linalg.norm(n, axis=-1, keepdims=True)
    # Relief and albedo keep the grain; the soft maps ship at half size.
    for k in ('orm', 'emissive'):
        maps[k] = maps[k].reshape(deep // 2, 2, 256, 2, 3).mean((1, 3))
    return maps


def materials(title, names):
    maps, art = paint(names), {}
    for key, colors in maps.items():
        high, wide = colors.shape[:2]
        im = bpy.data.images.new(f'{title}_{key}', wide, high, alpha=False)
        im.colorspace_settings.name = 'Non-Color' if key in ('normal', 'orm') else 'sRGB'
        px = np.ones((high, wide, 4), dtype=np.float32)
        px[:, :, :3] = np.clip(colors, 0, 1)
        im.pixels.foreach_set(px.ravel())
        im.update()
        im.pack()
        art[key] = im
    group = bpy.data.node_groups.new('glTF Material Output', 'ShaderNodeTree')
    group.interface.new_socket('Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
    made = []
    for name, power in ((title + '_Paint', 0), (title + '_Glow', GLOW_POWER)):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = mat.use_backface_culling = True
        tree = mat.node_tree
        pins, link = tree.nodes['Principled BSDF'].inputs, tree.links.new

        def tex(key):
            node = tree.nodes.new('ShaderNodeTexImage')
            node.image = art[key]
            return node.outputs[0]
        link(tex('albedo'), pins['Base Color'])
        if power:
            pins['Roughness'].default_value = .3
            link(tex('emissive'), pins['Emission Color'])
            pins['Emission Strength'].default_value = power
        else:
            split = tree.nodes.new('ShaderNodeSeparateColor')
            link(tex('orm'), split.inputs[0])
            link(split.outputs[1], pins['Roughness'])
            link(split.outputs[2], pins['Metallic'])
            ao = tree.nodes.new('ShaderNodeGroup')
            ao.node_tree = group
            link(split.outputs[0], ao.inputs[0])
            bump = tree.nodes.new('ShaderNodeNormalMap')
            bump.inputs['Strength'].default_value = .5
            link(tex('normal'), bump.inputs['Color'])
            link(bump.outputs[0], pins['Normal'])
        made.append(mat)
    return made


# ------------------------------------------------------------------ mesh kit
rng = random.Random(44)
XF = [Matrix.Identity(4)]
groups = {}         # node name -> dict(pivot, v, f, uv, ink)
cur = None
DETAIL = 1          # thins the small round pieces of the busier figures


def seg(n, size, least=3):
    return max(least, round(n * DETAIL)) if size < 46 else n


def rot(x=0, y=0, z=0):
    return Euler(tuple(map(radians, (x, y, z)))).to_matrix()


@contextmanager
def at(p=(0, 0, 0), r=(0, 0, 0), s=1):
    XF.append(XF[-1] @ Matrix.Translation(V(p)) @ rot(*r).to_4x4() @ Matrix.Scale(s, 4))
    try:
        yield
    finally:
        XF.pop()


@contextmanager
def frame(p, z, x=(1, 0, 0), s=1):
    """Local +Z along `z`, local +X near `x`."""
    z = V(z).normalized()
    y = z.cross(V(x))
    y = (y if y.length > 1e-4 else z.orthogonal()).normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    XF.append(XF[-1] @ Matrix.Translation(V(p)) @ m @ Matrix.Scale(s, 4))
    try:
        yield
    finally:
        XF.pop()


@contextmanager
def part(name, pivot=(0, 0, 0)):
    """A separate node, so the game can swing, spin or drop it."""
    global cur
    before = cur
    cur = groups.setdefault(name, dict(pivot=XF[-1] @ V(pivot), v=[], f=[], uv=[], ink=[]))
    try:
        yield
    finally:
        cur = before


def tri_wave(x):
    return 1 - abs(x % 2 - 1)


def loft(rings, ink, caps=True, reps=1, leafy=False, cyclic=False):
    """Skin closed cross sections. A ring of one point closes to a tip."""
    base, starts = len(cur['v']), []
    for row in rings:
        starts.append(len(cur['v']))
        cur['v'].extend(XF[-1] @ V(p) for p in row)
    n, m = max(map(len, rings)), len(rings)
    pick = ink if callable(ink) else lambda k, j: ink

    def face(idx, uvs, name):
        cur['f'].append(idx)
        cur['uv'].append(uvs)
        cur['ink'].append(name)
    for k in range(1, m + cyclic):
        A, B = rings[k - 1], rings[k % m]
        a0, b0 = starts[k - 1], starts[k % m]
        v0, v1 = (k - 1) / (m - 1 + cyclic), k / (m - 1 + cyclic)
        for j in range(n):
            i = (j + 1) % n
            if leafy:
                u0, u1 = (0, .5, 1, .5, 0)[j:j + 2]
            elif reps == 1:
                u0, u1 = j / n, (j + 1) / n
            else:
                u0, u1 = tri_wave(reps * j / n), tri_wave(reps * (j + 1) / n)
            if len(A) == 1:
                face([a0, b0 + i, b0 + j], [((u0 + u1) / 2, v0), (u1, v1), (u0, v1)], pick(k, j))
            elif len(B) == 1:
                face([a0 + j, a0 + i, b0], [(u0, v0), (u1, v0), ((u0 + u1) / 2, v1)], pick(k, j))
            else:
                face([a0 + j, a0 + i, b0 + i, b0 + j], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], pick(k, j))
    if caps and not cyclic:
        for k in (0, m - 1):
            if len(rings[k]) > 1:
                face([starts[k] + j for j in range(n)],
                     [(.5 + .4 * cos(tau * j / n), .5 + .4 * sin(tau * j / n)) for j in range(n)], pick(max(k, 1), 0))


def spline(points, steps):
    """Catmull-Rom through the points, `steps` spans in all."""
    P = [V(p) for p in points]
    P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]
    out = []
    for i in range(steps + 1):
        t = i / steps * (len(P) - 3)
        k = min(int(t), len(P) - 4)
        t -= k
        a, b, c, d = P[k:k + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def sweep(ink, points, widths, n=6, flat=1, axis=(1, 0, 0), grain=0, reps=1, caps=True, cyclic=False):
    path, rows, a = [V(p) for p in points], [], V(axis)
    m = len(path)
    if not isinstance(widths, (list, tuple)):
        widths = [widths] * m
    n = seg(n, max(widths), 4 if n > 4 or flat < .7 else 3)
    if len(widths) != m:
        widths = list(np.interp(np.linspace(0, 1, m), np.linspace(0, 1, len(widths)), widths))
    for k, (p, w) in enumerate(zip(path, widths)):
        if cyclic:
            d = (path[(k + 1) % m] - path[k - 1]).normalized()
        else:
            d = (path[min(m - 1, k + 1)] - path[max(k - 1, 0)]).normalized()
        if abs(d.dot(a)) > .98:
            a = d.orthogonal()
        b = d.cross(a).normalized()
        a = b.cross(d).normalized()
        if w <= .01:
            rows.append([p])
        else:
            rows.append([p + (a * cos(tau * j / n) + b * flat * sin(tau * j / n)) * w * (1 + grain * rng.uniform(-1, 1)) for j in range(n)])
    loft(rows, ink, caps, reps, cyclic=cyclic)


def twig(ink, points, widths, n=5):
    sweep(ink, points, widths, n, axis=(0, 1, 0), grain=.09)


def oval(ink, c, r, n=8, m=5, R=None):
    R = R or Matrix.Identity(3)
    rows, n = [], seg(n, max(r), 4)
    m = 4 if m == 5 and DETAIL < 1 and max(r) < 60 else m
    for k in range(m):
        t = pi * (k / (m - 1) - .5)
        ring = [V(c) + R @ V((r[0] * cos(t) * cos(tau * j / n), r[1] * cos(t) * sin(tau * j / n), r[2] * sin(t))) for j in range(n)]
        rows.append(ring if 0 < k < m - 1 else [V(c) + R @ V((0, 0, r[2] * sin(t)))])
    loft(rows, ink)


def leaf(ink, base, end, width, up):
    a, b = V(base), V(end)
    d = b - a
    side = d.cross(V(up)).normalized()
    nor = side.cross(d.normalized())
    rows = []
    for f, w in ((0, .22), (.36, .97), (.66, .62)) if DETAIL == 1 else ((0, .24), (.46, 1)):
        c = a + d * f + nor * (sin(pi * f) * d.length * .115) + side * (sin(pi * f) * width * .22)
        rows.append([c - side * w * width, c + nor * w * width * .32, c + side * w * width, c - nor * width * .10 * w])
    loft(rows + [[b]], ink, leafy=True)


def lathe(ink, profile, n=10, turn=0, ratio=1, reps=1):
    """profile: (height, radius), around local Z. Radius 0 closes to a point."""
    n = seg(n, max(r for _, r in profile), 5 if n > 5 else 4)
    loft([[(r * sin(tau * j / n + turn), -r * ratio * cos(tau * j / n + turn), z) for j in range(n)] if r else [(0, 0, z)]
          for z, r in profile], ink, reps=reps)


def hoop(ink, c, r, w, n=12, k=4, u=(1, 0, 0), v=(0, 1, 0), flat=1):
    """A closed ring; r may be a pair of radii."""
    rx, ry = r if isinstance(r, tuple) else (r, r)
    n, k = seg(n, max(rx, ry), 6), 3 if DETAIL < .8 and w < 12 else k
    sweep(ink, [V(c) + V(u) * rx * cos(tau * j / n) + V(v) * ry * sin(tau * j / n) for j in range(n)], w, k,
          flat, axis=V(u).cross(V(v)), cyclic=True)


def slab(ink, outline, thick, bevel=.88):
    """An outline in local XZ given thickness along Y with a worn rim."""
    cx, cz = (sum(p[i] for p in outline) / len(outline) for i in (0, 1))
    rows = [[(cx + (x - cx) * s, y, cz + (z - cz) * s) for x, z in outline]
            for y, s in ((-thick / 2, bevel), (-thick * .1, 1), (thick / 2, bevel))]
    loft(rows, ink)


def box(ink, c, size, R=None, bevel=.84):
    R, (w, d, h) = R or Matrix.Identity(3), size
    loft([[V(c) + R @ V((x * w / 2 * s, y * d / 2 * s, z * h / 2)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
          for z, s in (((-1, bevel), (-.8, 1), (.8, 1), (1, bevel)) if max(size) > 80 else ((-1, 1), (1, 1)))], ink)


def sheet(fn, nu, nv, ink, lining, gap=12, patch=(1, 1), centre=(0, 0)):
    """Cloth with thickness. fn(u, v), v running down. Patches are whole tiles."""
    P = [[V(fn(j / nu, k / nv)) for j in range(nu + 1)] for k in range(nv + 1)]
    Q = []
    for k in range(nv + 1):
        row = []
        for j in range(nu + 1):
            du = P[k][min(j + 1, nu)] - P[k][max(j - 1, 0)]
            dv = P[min(k + 1, nv)][j] - P[max(k - 1, 0)][j]
            n = du.cross(dv).normalized()
            if n.dot(P[k][j] - V((*centre, P[k][j].z))) < 0:
                n = -n
            row.append(P[k][j] - n * gap)
        Q.append(row)
    base, w = len(cur['v']), nu + 1
    cur['v'].extend(XF[-1] @ p for grid in (P, Q) for row in grid for p in row)
    off = w * (nv + 1)
    pick = ink if callable(ink) else lambda k, j: ink

    def quad(idx, uvs, name):
        cur['f'].append([base + i for i in idx])
        cur['uv'].append(uvs)
        cur['ink'].append(name)
    pu, pv = patch
    for k in range(nv):
        for j in range(nu):
            a, b, c, d = k * w + j, k * w + j + 1, (k + 1) * w + j + 1, (k + 1) * w + j
            u0, v0 = (j % pu) / pu, 1 - (k % pv) / pv
            u1, v1 = u0 + 1 / pu, v0 - 1 / pv
            uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            quad([a, b, c, d], uv, pick(k // pv, j // pu))
            quad([off + d, off + c, off + b, off + a], uv[::-1], lining)
    rim = [(j, j + 1) for j in range(nu)] + [(k * w + nu, (k + 1) * w + nu) for k in range(nv)]
    rim += [(nv * w + j + 1, nv * w + j) for j in range(nu)] + [((k + 1) * w, k * w) for k in range(nv)]
    for a, b in rim:
        quad([b, a, off + a, off + b], [(.1, .9), (.9, .9), (.9, .97), (.1, .97)], lining)


# ------------------------------------------------------------------ goblin anatomy
def mirror(s, *ps):
    return [(s * x, y, z) for x, y, z in ps]


def leg(s, hip, knee, ankle, r=1, ink='bark', hi='sap', yaw=8, pitch=0, toes=4, foot=1):
    h, k, a = (V((s * p[0], p[1], p[2])) for p in (hip, knee, ankle))
    out = V((s * 10, -6, 0)) * r
    sweep(ink, [h, h.lerp(k, .55) + out, k, k.lerp(a, .45) + V((0, 14, 0)) * r, a, a + V((0, -4, -14)) * r],
          [46 * r, 50 * r, 42 * r, 37 * r, 28 * r, 30 * r], 7 if DETAIL > .65 else 6, grain=.1)
    twig(hi, [k + V((-s * 12, -22, 34)) * r, k + V((s * 4, -40, -2)) * r, k.lerp(a, .4) + V((0, -20, 0)) * r], [4 * r, 19 * r, 0])
    twig(ink, [k + V((s * 16, 10, 4)) * r, k + V((s * 44, 30, 26)) * r, k + V((s * 50, 40, 52)) * r], [18 * r, 13 * r, 0], 4)
    r *= foot
    with at((a.x, a.y, a.z - 40 * r), (pitch, 0, s * yaw), r):
        sweep(ink, [(0, 40, 26), (0, 4, 38), (0, -56, 33), (0, -92, 24)], [18, 50, 60, 44], 8 if DETAIL > .65 else 6, flat=.6, grain=.07)
        for j in range(toes):
            dx = (j - (toes - 1) / 2) * 124 / toes
            y = -138 + abs(j - 1) * 13
            sweep(hi if j == 0 else ink, [(dx * .8, -60, 28), (dx * 1.1, y + 28, 27), (dx * 1.24, y - 14, 6)], [20, 23, 9], 5, grain=.06)


def hand(wrist, f, n, thumb=1, curl=20, r=1, ink='sap', hi='bark', spread=9, fingers=4, start=None):
    """f runs to the fingertips, n out of the palm. Curl bends each joint toward n."""
    w, f, n = V(wrist), V(f).normalized(), V(n)
    n = (n - f * n.dot(f)).normalized()
    side = f.cross(n) * thumb          # toward the thumb
    rows = []
    for d, a in ((-14, 27), (22, 40), (58, 48), (80, 36)):
        rows.append([w + (f * d + side * a * cos(tau * j / 7) + n * a * .55 * sin(tau * j / 7)) * r for j in range(7)])
    loft(rows, ink)

    def digit(p, d, lens, widths, bends, tone):
        pts, ang = [V(p)], 0
        for l, b in zip(lens, bends):
            ang += radians(b)
            pts.append(pts[-1] + (d * cos(ang) + n * sin(ang)) * l * r)
        sweep(tone, pts, [x * r for x in widths], 5, axis=side, grain=.08)
    begin = curl * .5 if start is None else start
    for j in range(fingers):
        o = (j - (fingers - 1) / 2) * 100 / fingers
        a = radians(o / 25 * spread)
        digit(w + (f * 66 + side * o) * r, f * cos(a) + side * sin(a), [44 - abs(o) * .1, 40, 34], [17, 19, 14, 3], [begin, curl, curl], hi if j % 2 else ink)
    digit(w + (f * 16 + side * 30) * r, (f * .62 + side * .8).normalized(), [40, 36, 28], [20, 19, 13, 3], [begin * .9, curl * .7, curl * .7], ink)


def arm(s, shoulder, wrist, bend, r=1, ink='bark', hi='sap'):
    a, w = V((s * shoulder[0], *shoulder[1:])), V(wrist)
    e = a.lerp(w, .5) + V(bend)
    sweep(ink, [a, a.lerp(e, .5) + V((s * 6, 0, 8)) * r, e, e.lerp(w, .5), w], [46 * r, 40 * r, 34 * r, 36 * r, 27 * r], 7 if DETAIL > .65 else 6, grain=.1)
    d = (e - a.lerp(w, .5)).normalized()
    twig(ink, [e - d * 6 * r, e + d * 40 * r, e + d * 62 * r + V((0, 0, 14)) * r], [22 * r, 14 * r, 0], 4)
    twig(hi, [a.lerp(e, .15) + V((0, -34, 6)) * r, a.lerp(e, .6) + V((0, -31, 0)) * r, e.lerp(w, .3) + V((0, -24, 0)) * r], [4 * r, 14 * r, 0], 4)
    return e


def grip(s, shoulder, point, axis, palm, bend, r=1, ink='bark', hi='sap', armr=None, fingers=4):
    """Close a fist round a shaft through `point`. Thumb lies toward `axis`, the palm looks along `palm`."""
    p, a, n = V(point), V(axis).normalized(), V(palm)
    n = (n - a * n.dot(a)).normalized()
    f = a.cross(n)
    if f.dot(p - V((s * shoulder[0], *shoulder[1:]))) < 0:
        f = -f
    w = p - f * 54 * r - n * 38 * r
    arm(s, shoulder, w - f * 10 * r, bend, armr or r, ink, hi)
    hand(w, f, n, 1 if f.cross(n).dot(a) > 0 else -1, 74, r, hi, ink, spread=1, start=28, fingers=fingers)


def ear(s, w, reach, tip, droop=0, ink='bark', inner='shade', hi='sap', ring=False):
    pts = [(.70 * w, -16, 6), (.98 * w, -47, -14), (reach * .75, -13, 34 + droop * .5), (reach * .93, 30, tip - 58), (reach, 56, tip),
           (reach * .72, 9, tip * .4 + 78), (.98 * w, -20, 98), (.70 * w, -14, 80)]
    c = V((.42 * (w + reach), 7, 44 + tip * .22))
    rows = [[V((s * p.x, p.y, p.z)) for p in (c + (V(q) - c) * f + V((0, y, 0)) for q in pts)] for f, y in ((.2, 24), (1, 4), (.8, -16), (.3, 2))]
    loft(rows, lambda k, j: (ink, hi, inner)[k - 1])
    if ring:
        hoop('gold', (s * w * 1.24, -46, 0), 20, 5, 8, 4, (1, 0, 0), (0, 0, 1))


def eyes(w, z, y, size, slant, ink, x=.36, socket=1.5, big=(1, 1)):
    for s, b in ((-1, big[0]), (1, big[1])):
        R = rot(0, -s * slant, s * 11)
        if socket:
            oval('void', (s * w * x, y + 16, z), (size[0] * socket * b, 20, size[1] * socket * b), 9, 4, R)
        oval(ink, (s * w * x, y, z), (size[0] * b, 14, size[1] * b), 9, 5, R)


def brow(w, z, y, slant, thick=15, ink='shade', x0=8, x1=.80, lift=(0, 0)):
    for s, up in ((-1, lift[0]), (1, lift[1])):
        twig(ink, mirror(s, (x0, y - 4, z - slant + up), (w * .36, y - 26, z + up), (w * x1, y + 22, z + slant * 1.2 + up)), [thick * .7, thick * 1.2, 0], 5)


def nose(y, z, long=1, ink='sap', tip='bark', bend=0):
    sweep(ink, [(0, y + 16, z + 26 * long), (-3, y - 24, z), (0, y - 66 * long, z - 22 * long), (6 + bend, y - 88 * long, z - 58 * long), (4 + bend, y - 74 * long, z - 92 * long)],
          [11, 27, 33, 21, 2], 7, grain=.09)
    for s in (-1, 1):
        oval(tip, (s * 24, y - 28 * long, z - 26 * long), (17, 21, 15), 6, 4)


def teeth(xs, surf, size=(9, 24), ink='ivory', lower=True, curve=0):
    """Snaggled teeth. surf(x) gives the point on the lip."""
    for i, x in enumerate(xs):
        p, up = V(surf(x)), i % 2 and lower
        l = size[1] * rng.uniform(.75, 1.2) * (.8 if up else 1)
        d = V((0, -4, l if up else -l))
        sweep(ink, [p - d * .3, p + d * .75], [size[0], 0], 4, flat=.7)


def hood(w, shell, lip, rows=None, n=20, hollow='void', tall=1):
    """The v2 cowl: heart-shaped mouth, lip folded into a real shadow well."""
    border = [V((w * sin(a) * (1 - .09 * cos(a)), -125 - 42 * cos(a) + 18 * abs(sin(a)),
                 (143 * cos(a) - 24 * abs(sin(2 * a)) + 14 * cos(3 * a)) * (tall if cos(a) > 0 else 1))) for a in (tau * j / n for j in range(n))]
    rings = []
    for y, z, f in rows or [(-54, 0, .62), (-138, 0, .95), (-116, 0, 1.09), (-50, 25, 1.15), (28, 56, 1.09), (100, 69, .94), (166, 81, .70), (204, 92, .30)]:
        rings.append([(q.x * f, y + (q.y + 125) * max(0, 1 - abs(y + 125) / 156), z + q.z * f) for q in border])
    loft(rings, lambda k, j: hollow if k < 2 else lip if k == 2 else shell, reps=4 if n % 4 == 0 else 1)
    oval(hollow, (0, -70, 0), (w * .84, 60, 130), *((12, 6) if DETAIL == 1 else (10, 5)))


class Bare:
    """An uncovered goblin head: broad cheeks, narrow chin."""
    TABLE = [(-158, .22, .42, -34), (-128, .56, .72, -26), (-72, .92, .93, -10), (-10, 1.03, 1.0, 0), (52, .96, 1.0, 0), (108, .76, .84, 6), (146, .40, .46, 12)]

    def __init__(self, w=185, d=150, ink='bark', jowl=1, table=None, n=14):
        self.w, self.d = w, d
        t = table or self.TABLE
        t = [(z, a * (jowl if z < -40 else 1), b, c) for z, a, b, c in t]
        self.t = np.array(t)
        loft([[(w * a * sin(tau * j / n + pi), c - d * b * cos(tau * j / n + pi), z) for j in range(n)] for z, a, b, c in t], ink, reps=2)

    def __call__(self, x, z, out=0):
        a, b, c = (np.interp(z, self.t[:, 0], self.t[:, i]) for i in (1, 2, 3))
        k = max(.02, 1 - (x / (self.w * a)) ** 2)
        return V((x, c - self.d * b * sqrt(k) - out, z))

    def grin(self, half, z, bow, open_, skew=0, n=8, lip='sap', count=9):
        """A crescent mouth cut on the face, snaggled teeth along both lips."""
        line = lambda x: z + bow * (x / half) ** 2 + skew * x / half
        rows = []
        for i in range(n + 1):
            x = -half + 2 * half * i / n
            o = open_ * (1 - (x / half) ** 2)
            if i in (0, n):
                rows.append([self(x, line(x), 2)])
            else:
                rows.append([self(x, line(x) + o * .5, 5), self(x, line(x), 9), self(x, line(x) - o, 5), self(x, line(x), -22)])
        loft(rows, 'void')
        sweep(lip, [self(x, line(x) + open_ * .5 * (1 - (x / half) ** 2) + 5, 6) for x in np.linspace(-half * 1.12, half * 1.12, 7)], [0, 9, 10, 9, 10, 9, 0], 5)
        sweep(lip, [self(x, line(x) - open_ * (1 - (x / half) ** 2) - 6, 6) for x in np.linspace(-half * .86, half * .86, 6)], [0, 10, 12, 12, 10, 0], 5)
        for i in range(count):
            x = half * .82 * (2 * i / (count - 1) - 1)
            o = open_ * (1 - (x / half) ** 2)
            up = i % 2
            p = self(x, line(x) + (-o if up else o * .5), 9)
            l = min(o * 1.05 + 6, open_ * rng.uniform(.75, 1.05))
            sweep('ivory', [p, p + V((0, -1, l if up else -l))], [11, 0], 4, flat=.6)


def torso(ink, rows, n=10, flat=.84):
    sweep(ink, [r[0] for r in rows], [r[1] for r in rows], n, flat=flat, grain=.04, reps=2)


def belt(z, rx, ry, h=42, buckle=True, ink='belt', y=0):
    loft([[(a * rx * cos(tau * j / 12), y + a * ry * sin(tau * j / 12), z + dz) for j in range(12)] for dz, a in ((0, .95), (4, 1.02), (h - 4, 1.0), (h, .93))], ink, reps=2)
    if buckle:
        f = y - ry * 1.05
        for s in (-1, 1):
            box('gold', (s * 28, f, z + h / 2), (13, 14, h + 14))
            box('gold', (0, f, z + h / 2 + s * (h / 2 + 2)), (66, 13, 12))
        box('gold', (8, f - 6, z + h / 2), (42, 8, 9))


def rags(z, r, drop, n, inks, width=62, y=0, ratio=.86, flare=1.8, skip=None):
    for j in range(n):
        a = tau * j / n
        if skip and skip(a):
            continue
        x, k = sin(a), -cos(a) * ratio
        leaf(inks[j % len(inks)], (x * r, y + k * r, z), (x * r * flare, y + k * r * flare, z - drop * rng.uniform(.7, 1.1)), width, (x, k, .2))


def crystal(ink, h, r, n=6, low=.25, cap=None):
    """A bipyramid shard standing on local Z."""
    lathe(ink, [(0, 0), (h * low, r), (h * (low + .28), r * .86), (h, 0)], n)
    if cap:
        lathe(cap, [(-h * .06, r * .5), (h * .06, r * .72), (h * .16, r * .84), (h * .2, r * .7)], n)


def spark(c, r, ink='white', n=6):
    """A faceted burst."""
    for j in range(n):
        a = tau * j / n
        l = r * (1 if j % 2 else .68)
        sweep(ink, [V(c) - V((cos(a), 0, sin(a))) * r * .1, V(c) + V((cos(a), -.12, sin(a))) * r * .25, V(c) + V((cos(a), -.1, sin(a))) * l], [r * .08, r * .16, 0], 4)


def skull(s=1, ink='ivory', eye=None, snout=1):
    """An animal skull without its jaw, looking along -Y."""
    oval(ink, (0, 18, 14), (84, 92, 72), 9, 6)
    sweep(ink, [(0, -30, 8), (0, -92, -6), (0, -150 * snout, -22), (0, -188 * snout, -34)], [70, 54, 40, 24], 7, flat=.72, grain=.05)
    for k in (-1, 1):
        oval('void', (k * 48, -56, 24), (25, 23, 26), 7, 4)
        if eye:
            oval(eye, (k * 51, -70, 25), (12, 12, 13), 6, 4)
        oval('void', (k * 13, -178 * snout, -18), (9, 16, 9), 5, 3)
        sweep(ink, mirror(k, (28, -30, 58), (62, -72, 52), (80, -34, 30)), [8, 15, 4], 5)
        for j in range(3):
            p = V((k * (42 - j * 9), -76 - j * 40 * snout, -34 - j * 5))
            sweep(ink, [p + V((0, 0, 14)), p + V((0, -3, -26))], [9, 0], 4)


# ------------------------------------------------------------------ the clan
def shaman():
    """Root-Shaman: the hat is alive and possibly in charge."""
    for s in (-1, 1):
        leg(s, (72, 4, 316), (166, -88, 208), (182, 26, 44))
    torso('cloth', [((0, 5, 285), 112), ((0, 5, 345), 134), ((0, 0, 420), 118), ((0, -14, 500), 138), ((0, -40, 565), 162), ((0, -84, 620), 74)])
    belt(332, 138, 118, ink='belt')
    rags(362, 104, 170, 9, ('moss', 'plum', 'moss'), 62, skip=lambda a: cos(a) < -.3)
    # Cloak: a ragged moss blanket with shingled leaves over the shoulders.
    def cloak(u, v):
        a = radians(-138 + 276 * u)
        flute = 1 + .07 * cos(a * 8) * v
        r = (120 + 235 * v ** .8) * flute
        z = 628 - 555 * v + (46 * (int(round(u * 14)) % 2) if v == 1 else 0) + 70 * v * (1 - cos(a / 1.55)) * .7
        return (r * sin(a), -30 + r * .84 * cos(a) + 26 * v, z)
    with part('Shaman_Cloak', (0, 0, 620)):
        sheet(cloak, 14, 4, lambda k, j: 'cloth' if k < 3 else 'moss', 'shade', 13)
        for row, (n, r, z, l) in enumerate(((9, 250, 330, 200), (9, 196, 450, 190), (7, 138, 560, 170))):
            for j in range(n):
                a = radians(-118 + 236 * j / (n - 1)) + .1 * (row % 2)
                x, y = sin(a), cos(a) * .86
                leaf(('moss', 'lime', 'moss', 'plum')[(j + row * 2) % 4], (x * (r - 34), y * (r - 34) - 24, z + 74), (x * (r + 74), y * (r + 74) - 20, z - l * .62), 62, (x, y, .9))
    # Tooth necklace.
    for j in range(7):
        a = radians(-54 + 18 * j)
        p = V((172 * sin(a), -70 - 118 * cos(a), 486 + 60 * (1 - cos(a)) * 2))
        sweep('ivory', [p, p + V((0, -8, -18)), p + V((0, -4, -48))], [11, 11, 0], 4)
    sweep('thread', [(172 * sin(a), -68 - 116 * cos(a), 492 + 120 * (1 - cos(a))) for a in np.linspace(-1.35, 1.35, 9)], 6, 4)
    with at((0, -150, 652), (4, -5, 6)):
        with part('Shaman_Head', (0, 60, -80)):
            hood(176, 'moss', 'sap')
            for s in (-1, 1):
                ear(s, 176, 372, 120, ring=s > 0)
            eyes(176, 8, -152, (35, 37), 8, 'eye', big=(1.18, .74), socket=1.42)
            for x, r in ((-63, 9), (63, 6)):
                oval('void', (x + 4, -168, 8), (r, 8, r), 6, 4)
            brow(176, 62, -160, 16, 13, lift=(12, -12))
            nose(-146, -6)
            lip = lambda x: (x, -158 + abs(x) * .22, -86 + .0042 * x * x)
            teeth([-84, -62, -40, -20, 0, 20, 40, 62, 84], lip, (10, 26))
            sweep('sap', [V(lip(x)) + V((0, 2, 12)) for x in (-112, -70, -25, 25, 70, 112)], [0, 9, 9, 9, 9, 0], 4)
        # Headdress: beast skull on the brow, great cap rooted behind it.
        with part('Shaman_Headdress', (0, 0, 130)):
            with at((0, -66, 142), (-6, 0, 0), .98):
                skull(eye='emerald')
                for s in (-1, 1):
                    sweep('hide', mirror(s, (58, 30, 48), (128, 26, 84), (176, 0, 70), (196, -44, 96), (190, -66, 146)), [26, 25, 20, 13, 0], 6, grain=.08)
            with at((8, 50, 190), (5, 9, 0)):
                sweep('gill', [(0, 8, -40), (4, 4, 40), (-4, 0, 110), (0, 0, 168)], [92, 74, 62, 76], 9, grain=.05)
                lathe('ivory', [(66, 66), (52, 104), (60, 110), (84, 68)], 10)
                with at((0, 0, 132), (-5, 0, 0)):
                    cap(338, 232, 18)
                    dots = [(12, 205, 46), (62, 160, 38), (58, 225, 42), (70, 108, 30), (72, 268, 34), (74, 197, 27), (40, 262, 27), (38, 90, 38), (58, 20, 42), (70, 318, 31)]
                    for polar, turn, r in dots:
                        spot(338, 232, polar, turn, r)
            for x, y, z, tx, ty, r in ((-150, 10, 96, 6, -34, 78), (158, 26, 110, 4, 30, 62), (-96, 90, 88, -24, -22, 52)):
                with at((x, y, z), (tx, ty, 0)):
                    sweep('gill', [(0, 0, -44), (0, 0, 14), (0, 0, r * .95)], [r * .34, r * .24, r * .26], 6)
                    with at((0, 0, r * .8)):
                        cap(r, r * .82, 9, 3)
                        spot(r, r * .82, 35, 150, r * .2)
                        spot(r, r * .82, 48, 230, r * .15)
    # Crooked totem staff.
    with part('Shaman_Staff', (-398, -200, 500)):
        spine = spline([(-428, -170, 4), (-392, -188, 210), (-420, -206, 430), (-384, -196, 640), (-432, -186, 850), (-404, -200, 1010), (-440, -204, 1130), (-530, -206, 1176), (-598, -208, 1118), (-574, -208, 1046)], 17)
        sweep('bark', spine, [19, 25, 24, 27, 24, 28, 25, 30, 27, 32, 31, 30, 28, 25, 22, 18, 12, 4], 7, grain=.14)
        for i, d in ((3, (46, -8, 34)), (8, (-52, 4, 40)), (12, (58, 0, 48))):
            twig('sap', [spine[i], spine[i] + V(d) * .7, spine[i] + V(d) * 1.3], [17, 11, 0], 4)
        with at((-410, -232, 868), (4, 0, 0), .70):
            skull(eye='emerald', snout=.62)
        for i in range(5):
            leaf(('plum', 'lime', 'rust')[i % 3], (-410 + (i - 2) * 20, -212, 806), (-410 + (i - 2) * 58, -226, 660 + 18 * abs(i - 2)), 24, (0, -1, 0))
        for z in (786, 812):
            hoop('thread', (-416, -190, z), 33, 9, 8)
        sweep('thread', [(-576, -208, 1060), (-578, -210, 1002)], 5, 4)
        with at((-578, -210, 846)):
            crystal('emerald', 166, 46, 6, .34, None)
            lathe('gold', [(120, 32), (134, 30), (160, 8)], 6)
            for j in range(3):
                a = tau * j / 3 + .4
                sweep('gold', [(20 * cos(a), 20 * sin(a), 146), (54 * cos(a), 54 * sin(a), 78), (30 * cos(a), 30 * sin(a), 12), (4 * cos(a), 4 * sin(a), -14)], [5, 7, 6, 0], 4)
    grip(-1, (150, -30, 548), (-409, -204, 500), (0, 0, 1), (-.75, -.5, 0), (-40, 60, -46))
    w = V((352, -262, 560))
    arm(1, (150, -30, 548), w, (66, 60, -70))
    hand(w, (.22, -.30, .9), (-.25, -.9, -.1), -1, 26, spread=17)
    with part('Shaman_Spores', (372, -330, 740)):
        for x, y, z, r in ((372, -332, 746, 24), (330, -350, 806, 14), (424, -318, 812, 17), (380, -340, 868, 10)):
            oval('emerald', (x, y, z), (r, r, r * 1.15), 6, 4)


def cap(r, h, n=16, rows=5):
    """Mushroom cap: dome, rolled rim, gills folding back to the stem."""
    dome = [(h * cos(pi / 2 * k / rows), r * sin(pi / 2 * k / rows)) for k in range(rows + 1)]
    prof = dome + [(-h * .13, r * .97), (-h * .10, r * .84), (h * .10, r * .22)]
    lathe(lambda k, j: 'cap' if k <= rows + 1 else 'gill', [(z, q if q > 1e-3 else 0) for z, q in prof], n, reps=1)


def spot(r, h, polar, turn, size, ink='emerald'):
    """A luminous wart sitting on a cap. Turn 180 faces the viewer."""
    p, t = radians(polar), radians(turn)
    q = V((r * sin(p) * sin(t), r * sin(p) * cos(t), h * cos(p)))
    n = V((q.x / r ** 2, q.y / r ** 2, q.z / h ** 2))
    with frame(q * .985, n):
        lathe(ink, [(-4, size), (size * .22, size * .82), (size * .36, 0)], 7)


def bomber():
    """Alchemist: goggles, grin, no eyebrows left."""
    leg(-1, (66, 4, 312), (150, -96, 206), (150, 24, 44), .96)
    leg(1, (66, 4, 312), (212, -150, 292), (268, -40, 150), .96, yaw=26, pitch=-14)
    torso('tan', [((0, 5, 285), 96), ((0, 5, 345), 116), ((0, 0, 420), 104), ((0, -12, 500), 124), ((0, -32, 560), 144), ((0, -66, 622), 66)])
    # Scorched apron.
    sheet(lambda u, v: ((u - .5) * (170 + 60 * v), -92 - 44 * sin(pi * u) - 26 * v, 372 - 196 * v - (24 * (int(round(u * 6)) % 2) if v == 1 else 0)), 6, 4, 'hide', 'belt', 11)
    belt(326, 124, 108, buckle=False)
    rags(352, 92, 150, 8, ('orange', 'hide'), 56, skip=lambda a: cos(a) > .5)
    # Bandolier, over the right shoulder and round to the left hip.
    def strap(a, out=0):
        k = 1.04 + out
        return V((150 * k * sin(a), -14 - 142 * k * cos(a), 472 - 118 * sin(a) + 24 * cos(a)))
    with part('Bomber_Bandolier', (0, 0, 470)):
        path = [strap(tau * j / 16) for j in range(16)]
        sweep('belt', path, 25, 4, flat=.36, axis=(0, 0, 1), cyclic=True)
        for i, a in enumerate(np.linspace(-1.12, 1.12, 6)):
            p, big = strap(a, .12), 1 if i in (1, 3, 5) else .84
            with at(p + V((0, 0, -44 * big)), (6, 0, a * 40), big):
                crystal('amber' if i % 2 else 'emerald', 116, 31, 6, .30)
                lathe('gold', [(78, 24), (84, 27), (102, 22), (112, 9)], 6)
                hoop('gold', (0, 0, 34), 33, 5, 6)
    # A powder keg on the back with more shards jammed in it.
    with part('Bomber_Keg', (0, 150, 460)):
        with at((0, 172, 372), (-8, 0, 0)):
            lathe('wood', [(0, 78), (60, 98), (120, 100), (180, 80), (180, 66), (160, 62)], 10, reps=2)
            for z, r in ((36, 95), (142, 96)):
                hoop('iron', (0, 0, z), r, 9, 10)
            for x, y, t, ink in ((-30, 0, -14, 'amber'), (28, 14, 16, 'emerald'), (4, -22, 3, 'amber')):
                with at((x, y, 122), (0, t, 0)):
                    crystal(ink, 176, 28, 5, .5)
    with at((0, -138, 640), (-6, 7, -4)):
        with part('Bomber_Head', (0, 60, -80)):
            f = Bare(172, 142)
            f.grin(118, -92, 46, 40, 6, count=9)
            nose(-140, -8, .92, bend=6)
            for s in (-1, 1):
                ear(s, 168, 386, 92 if s > 0 else 128, ring=s < 0)
                oval('sap', f(s * 112, -44, -8), (32, 22, 24), 7, 4)
            # Leather flying cap with flaps and a stitched ridge.
            n = 14
            shell = [(-26, 1.04, 0), (30, 1.10, 0), (84, .98, 6), (130, .70, 12), (164, .30, 16)]
            rows = []
            for i, (z, k, c) in enumerate(shell):
                rows.append([(172 * k * sin(a), c - 146 * k * cos(a), z + (70 * max(0, cos(a)) ** .6 if i == 0 else 22 * max(0, cos(a)) if i == 1 else 0)) for a in (tau * j / n for j in range(n))])
            loft(rows, 'hide', reps=2)
            sweep('thread', [(0, -146, 78), (0, -112, 128), (0, -30, 170), (0, 70, 158), (0, 136, 80)], 9, 4)
            for s in (-1, 1):
                sweep('hide', mirror(s, (164, -22, -4), (180, -44, -66), (164, -70, -124), (178, -84, -158)), [40, 34, 22, 0], 5, flat=.36, axis=(0, 1, 0))
            # Goggles: mismatched, brimming with light.
            sweep('belt', [(182 * sin(a), 4 - 156 * cos(a), 40 + 8 * cos(a)) for a in (tau * j / 14 for j in range(14))], 17, 4, flat=.4, axis=(0, 0, 1), cyclic=True)
            for s, r, ink in ((-1, 66, 'amber'), (1, 52, 'emerald')):
                with frame((s * 66, -132, 34), (s * .22, -1, .06)):
                    lathe('gold', [(-14, r * .94), (24, r * 1.08), (36, r * 1.02), (36, r * .82), (26, r * .78)], 11)
                    lathe(ink, [(22, r * .80), (32, r * .74), (44, r * .42), (48, 0)], 9)
                    lathe('void', [(40, r * .24), (50, r * .22), (53, 0)], 6)
                    for j in range(3):
                        a = tau * j / 3 + .5
                        oval('gold', (r * 1.0 * cos(a), r * 1.0 * sin(a), 36), (8, 8, 8), 5, 3)
            box('gold', (6, -160, 40), (34, 16, 16))
            for j, (x, z, l) in enumerate(((-40, 156, 96), (0, 168, 120), (38, 158, 84), (14, 160, 70))):       # singed hair through the cap
                twig('shade', [(x, 20, z - 14), (x * 1.5 + 8, 40, z + l * .5), (x * 2.2 + 26, 74, z + l * .8)], [16, 12, 0], 4)
    # Scarf, caught by the hop.
    sweep('orange', [(142 * sin(a), -62 - 128 * cos(a), 548 + 10 * cos(3 * a)) for a in (tau * j / 12 for j in range(12))], 30, 5, flat=.8, axis=(0, 0, 1), cyclic=True)
    sweep('orange', [(110, 40, 552), (190, 128, 570), (276, 170, 530), (372, 196, 566)], [26, 40, 40, 6], 5, flat=.25, axis=(0, 0, 1))
    # The good one.
    orb = V((-262, -96, 1074))
    w = orb + V((-20, 34, -168))
    arm(-1, (138, -30, 560), w, (-92, 16, -34), .94)
    hand(w, (.02, -.10, 1), (.12, -.7, .2), 1, 20, .98, spread=22, start=-22)
    with part('Bomber_FuseOrb', orb):
        oval('amber', orb, (98, 98, 98), 12, 7)
        for u, v in (((1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1)), ((1, 0, 0), (0, 1, 0))):
            hoop('iron', orb, 101, 10, 14, 4, u, v)
        for d in ((0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 1, 0)):
            oval('gold', orb + V(d) * 104, (15, 15, 15), 6, 4)
        with at(orb + V((0, 0, 92))):
            lathe('gold', [(-6, 46), (10, 46), (18, 36), (44, 32), (46, 0)], 9)
        tip = orb + V((86, -20, 206))
        sweep('thread', [orb + V((0, 0, 128)), orb + V((6, 0, 170)), orb + V((38, -8, 200)), tip], [10, 9, 9, 7], 5)
        spark(tip, 74, 'white', 8)
        oval('amber', tip, (24, 24, 24), 6, 4)
        for x, z, r in ((62, 40, 8), (18, 70, 9), (92, -18, 7)):
            oval('amber', tip + V((x, -10, z)), (r, r, r), 4, 3)
    # Spare flask in the other hand.
    p = V((348, -238, 478))
    grip(1, (138, -30, 552), p, (0, 0, 1), (.2, -1, 0), (52, 40, -40), .94)
    with part('Bomber_Flask', p):
        with at(p + V((0, 0, -84)), (0, 10, 0)):
            lathe('emerald', [(0, 26), (16, 46), (62, 34), (84, 20), (122, 20)], 8)
            lathe('gold', [(110, 24), (128, 27), (136, 24)], 8)
            lathe('hide', [(134, 16), (164, 19), (166, 0)], 6)


def brute():
    """Scrap-Brute: wore the soup, kept the pot."""
    for s in (-1, 1):
        leg(s, (112, 6, 330), (212, -88, 214), (226, 22, 50), 1.34, foot=1.02)
    # A slab of a torso, all back and shoulders.
    rows = []
    for y, z, w, d in ((8, 262, 128, 112), (6, 330, 186, 156), (-6, 430, 206, 176), (10, 560, 256, 184), (22, 690, 300, 178), (14, 780, 262, 160), (-20, 846, 150, 110)):
        rows.append([(w * sin(a) * (1 + .03 * rng.uniform(-1, 1)), y - d * cos(a), z) for a in (tau * j / 14 for j in range(14))])
    loft(rows, 'bark', reps=2)
    oval('sap', (0, -96, 420), (138, 98, 108), 10, 6)
    for s in (-1, 1):       # pectoral plates of root, and moss gone to seed on the back
        oval('sap', (s * 104, -126, 636), (106, 56, 74), 8, 5, rot(0, s * 12, s * 16))
        for j in range(3):
            leaf(('moss', 'lime', 'moss')[j], (s * (40 + j * 74), 120, 800 - j * 14), (s * (70 + j * 92), 262, 660 - j * 40), 66, (s * .2, 1, .4))
    for j in range(3):
        twig('shade', [(0, 176, 730 - j * 96), (4, 236, 762 - j * 96), (0, 258, 812 - j * 96)], [38, 24, 0], 5)
    # Loincloth: torn, red, hung on a rope with a stolen padlock.
    sheet(lambda u, v: ((u - .5) * (250 - 30 * v), -168 - 26 * sin(pi * u) + 4 * v - 20 * v * v, 352 - 262 * v + (52 * ((int(round(u * 8)) * 5) % 3) / 2 if v == 1 else 0)), 8, 3, 'scarlet', 'belt', 12)
    sheet(lambda u, v: ((u - .5) * (290 - 20 * v), 160 + 26 * sin(pi * u) + 30 * v, 352 - 250 * v + (46 * ((int(round(u * 7)) * 5) % 3) / 2 if v == 1 else 0)), 7, 3, 'scarlet', 'belt', 12)
    for s in (-1, 1):
        leaf('scarlet', (s * 172, -60, 352), (s * 236, -96, 196), 60, (s, -.3, .2))
        leaf('scarlet', (s * 176, 50, 352), (s * 240, 80, 206), 60, (s, .3, .2))
    for z in (344, 372):
        hoop('thread', (0, 0, z), (198, 180), 17, 16, 5)
    box('gold', (62, -204, 322), (62, 26, 54), rot(0, 8, 14))
    hoop('iron', (62, -204, 356), 22, 6, 8, 4, (1, 0, 0), (0, 0, 1))
    # Head: jaw first, everything else under the pot.
    with at((0, -196, 828), (6, 0, 0)):
        with part('Brute_Head', (0, 90, -40)):
            oval('void', (0, -30, 6), (138, 106, 104), 12, 6)
            loft([[(x * k, y0 + y * k, z) for x, y in ((-150, 30), (-140, -60), (-84, -116), (0, -134), (84, -116), (140, -60), (150, 30), (0, 70))]
                  for z, k, y0 in ((-132, .52, -20), (-108, .86, -18), (-62, 1.02, -14), (-42, .92, -8))], 'sap', reps=2)
            for s in (-1, 1):
                sweep('ivory', mirror(s, (104, -96, -66), (122, -128, -24), (128, -138, 16), (118, -138, 52)), [21, 23, 15, 0], 6)
                ear(s, 138, 306, 34, -20, ring=s < 0)
            for x in (-42, -14, 14, 42):
                sweep('ivory', [(x, -134 + abs(x) * .3, -58), (x, -138 + abs(x) * .3, -20)], [12, 0], 4)
            eyes(138, 14, -146, (34, 20), 20, 'ember', x=.44, socket=1.35)
            nose(-124, 6, .74)
        # The cauldron, feet in the air.
        with part('Brute_Cauldron', (0, 0, 120)):
            with at((0, -14, 26), (-7, 7, 0)):
                lathe('iron', [(36, 150), (14, 178), (16, 196), (40, 198), (52, 180), (112, 196), (176, 186), (232, 146), (266, 82), (276, 0)], 16, reps=2)
                for j in range(3):
                    a = tau * j / 3 + pi / 2 + .52
                    with at((112 * cos(a), 112 * sin(a), 236), (0, 0, 0)):
                        sweep('iron', [(0, 0, -10), (12 * cos(a), 12 * sin(a), 40), (26 * cos(a), 26 * sin(a), 76)], [28, 22, 26], 6)
                for s in (-1, 1):
                    hoop('steel', (s * 206, -6, 92), (40, 46), 10, 9, 4, (.5 * s, 0, -.86), (0, 1, 0))
                    oval('steel', (s * 190, -6, 124), (20, 26, 20), 6, 4)
                for j in range(7):
                    a = -pi / 2 + (j - 3) * .42
                    oval('steel', (199 * cos(a), 199 * sin(a), 28), (10, 10, 10), 5, 3)
                # Old soup down one side.
                sweep('emerald', [(-134, -140, 62), (-141, -150, 32), (-141, -158, 2), (-139, -156, -20)], [15, 17, 11, 14], 6)
                # A patch bolted over a dent.
                with frame((86, -170, 138), (.45, -.87, .1), (1, 0, 0)):
                    box('steel', (0, 0, 2), (86, 70, 14))
                    for x, y in ((-30, -22), (30, -22), (30, 22), (-30, 22)):
                        oval('gold', (x, y, 10), (8, 8, 8), 5, 3)
    # Barrel over the left shoulder.
    with part('Brute_BarrelPad', (330, 0, 760)):
        with at((336, 4, 700), (0, 28, 0)):
            lathe('wood', [(-88, 176), (0, 192), (88, 176), (148, 138), (148, 0)], 12, reps=4)
            for z, r in ((-78, 183), (76, 184)):
                hoop('iron', (0, 0, z), r, 15, 14, 4, flat=1)
            for j in range(4):
                a = -pi / 2 + (j - 1) * .72
                oval('gold', (196 * cos(a), 196 * sin(a), 76), (12, 12, 12), 5, 3)
                oval('gold', (195 * cos(a), 195 * sin(a), -78), (12, 12, 12), 5, 3)
            for x, y, l in ((0, 0, 116), (78, -44, 88), (62, 66, 80), (-70, -40, 76)):
                sweep('steel', [(x, y, 142), (x * 1.1, y * 1.1, 166), (x * 1.4, y * 1.4, 148 + l)], [30, 24, 0], 6)
    # Belt of hide holding the barrel on.
    sweep('belt', [(210, -120, 800), (90, -196, 706), (-60, -196, 590), (-190, -110, 470)], [26, 30, 30, 26], 4, flat=.4, axis=(0, 0, 1))
    # Club: a gatepost with opinions.
    a, b = V((-452, -250, 306)), V((-640, -196, 1160))
    d = (b - a).normalized()
    p = a + d * 128
    with part('Brute_Club', p):
        with frame(a, d):
            L = (b - a).length
            lathe('wood', [(-20, 30), (0, 38), (40, 30), (260, 36), (340, 62), (480, 98), (L - 90, 122), (L - 20, 116), (L, 84)], 9, reps=3)
            for z in (70, 92, 114, 136, 158, 180):
                hoop('belt', (0, 0, z), 36, 11, 7)
            for z, r in ((430, 92), (L - 200, 112), (L - 66, 124)):
                lathe('iron', [(z - 26, r * .9), (z - 24, r + 10), (z + 24, r + 14), (z + 26, r * .95)], 9)
            for i in range(11):
                a0, z = i * 2.4, 380 + i * (L - 430) / 11
                r = np.interp(z, (340, 480, L - 90, L), (62, 98, 122, 90))
                u = V((cos(a0), sin(a0), .12))
                sweep('steel', [V((0, 0, z)) + u * (r - 14), V((0, 0, z)) + u * (r + 18), V((0, 0, z)) + u * (r + 82)], [25, 20, 0], 5)
            sweep('steel', [(0, 0, L - 10), (0, 0, L + 26), (6, 0, L + 92)], [34, 28, 0], 6)
    oval('bark', (-268, -4, 738), (112, 116, 104), 9, 6, rot(0, -24, 0))
    grip(-1, (262, -10, 728), p, d, (-.2, -1, 0), (-92, 40, -30), 1.36, armr=1.62)
    w = V((470, -210, 400))
    arm(1, (300, -10, 700), w, (70, 60, 10), 1.62)
    hand(w, (-.02, -.34, -.94), (-.35, .9, -.2), 1, 14, 1.36, spread=15)
    for s, q in ((-1, None), (1, w)):
        if q:
            hoop('iron', q + V((0, 22, 42)), 54, 14, 9, 4, (1, 0, 0), V((0, .9, -.42)))


def trapper():
    """Snare-Trapper: low, patient, wearing the trap."""
    for s in (-1, 1):
        leg(s, (78, 60, 196), (232, -120, 262), (206, 34, 44), .98, yaw=16)
    with at((0, 58, 196), (34, 0, 0)):
        torso('cloth', [((0, 4, -36), 104), ((0, 4, 40), 128), ((0, 0, 120), 112), ((0, -8, 200), 134), ((0, -20, 262), 150), ((0, -40, 318), 66)])
        belt(26, 132, 116)
        rags(48, 100, 168, 9, ('moss', 'hide', 'moss'), 58, skip=lambda a: cos(a) > .2)
        # Straps to the frame.
        for s in (-1, 1):
            sweep('belt', mirror(s, (96, 90, 292), (92, -60, 306), (84, -124, 210), (92, -112, 90), (108, 60, 46)), [18, 20, 20, 18], 4, flat=.4, axis=(1, 0, 0))
    # Leaf mantle over the shoulders.
    for j in range(11):
        a = radians(-125 + 25 * j)
        x, y = sin(a), cos(a)
        leaf(('moss', 'plum', 'lime', 'moss')[j % 4], (x * 62, -96 + y * 44, 466), (x * 258, -96 + y * 214, 320 - 26 * y), 64, (x * .6, y * .6, 1))
    with at((0, -268, 478), (6, 6, -8)):
        with part('Trapper_Head', (0, 90, -40)):
            hood(168, 'cloth', 'hide')
            # Long hood tail flopping to one side.
            sweep('cloth', [(0, 0, 92), (0, 40, 136), (24, 96, 176), (82, 156, 186), (150, 206, 142), (190, 226, 66)], [146, 124, 88, 58, 32, 0], 11, flat=.84, grain=.05, reps=1)
            twig('thread', [(0, -136, 158), (18, -40, 206), (54, 80, 236), (128, 170, 200)], [2, 7, 8, 0], 4)
            for s in (-1, 1):
                ear(s, 168, 352, 66, ring=s > 0)
            eyes(168, 12, -152, (40, 17), 20, 'cyan', socket=1.35)
            brow(168, 40, -158, 14, 13)
            nose(-146, -8, 1.06)
            lip = lambda x: (x + 14, -160 + abs(x) * .22, -88 + .0040 * x * x + .12 * x)
            teeth([-52, -34, -16, 2, 20, 38, 56, 74], lip, (9, 20))
            for s in (-1, 1):
                leaf('lime', (s * 60, -130, 138), (s * 178, -146, 172), 34, (0, -.8, 1))
    # The snare: two sprung jaws on an iron cradle, wide open behind the head.
    with part('Trapper_Snare', (0, 170, 470)):
        with at((0, 196, 500), (-10, 0, 0)):
            R = 330
            for lo, hi in ((-88, 88), (92, 268)):
                A = [radians(lo + (hi - lo) * i / 10) for i in range(11)]
                sweep('iron', [(R * sin(a), 0, R * cos(a)) for a in A], 20, 5, axis=(0, 1, 0))
                n = 8
                for i in range(n):
                    a = radians(lo + (hi - lo) * (i + .5) / n)
                    u = V((sin(a), 0, cos(a)))
                    side = V((cos(a), 0, -sin(a)))
                    skew = side * (16 if i % 2 else -12)
                    sweep('steel', [u * (R + 8), u * (R - 26) + skew * .4, u * (R - 96 - 16 * (i % 3)) + skew], [25, 22, 0], 4, flat=.55)
                    if lo < 0 and i % 2:
                        sweep('iron', [u * (R + 4), u * (R + 26), u * (R + 62) - skew], [19, 15, 0], 4)
            for s in (-1, 1):
                box('iron', (s * R, 0, 0), (62, 64, 92))
                oval('gold', (s * (R + 2), -36, 0), (19, 14, 19), 7, 4)
                hoop('steel', (s * (R + 46), 0, -34), (24, 32), 8, 8, 4, (1, 0, 0), (0, 0, 1))
            box('iron', (0, 6, 0), (2 * R, 22, 34))
            box('wood', (0, 2, -40), (46, 34, 560))
            lathe_at('iron', (0, -14, 0), (0, -1, 0), [(0, 74), (14, 74), (20, 60), (22, 0)], 10)
            # Rope lashed round the crossing.
            for r in (56, 74, 92):
                hoop('thread', (0, 30, -128), (r, r * 1.2), 10, 10, 4, (1, 0, 0), (0, 0, 1))
    # Decoy: a pretty thing on a string.
    p = V((330, -372, 470))
    grip(1, (140, -96, 420), p, (.25, -.9, .3), (-.1, -.3, -1), (90, 60, -34), .96)
    with part('Trapper_Decoy', p):
        rod = [p + V((-26, 94, -30)), p, p + V((26, -110, 62)), p + V((34, -196, 78))]
        sweep('bark', rod, [15, 14, 11, 6], 5, grain=.1)
        end = rod[-1]
        sweep('thread', [end + V((0, 6, 4)), end + V((2, 0, -84))], 5, 4)
        with at(end + V((2, 0, -262)), (0, 5, 0)):
            crystal('cyan', 180, 52, 6, .36)
            lathe('gold', [(140, 28), (150, 30), (176, 9)], 6)
            hoop('gold', (0, 0, 64), 55, 7, 6)
            for s in (-1, 1):
                leaf('rust', (s * 10, 0, 170), (s * 72, -8, 104), 20, (0, -1, .1))
    # Notched dagger, held low and backwards.
    p = V((-338, -300, 250))
    d = V((-.34, -.86, .30))
    grip(-1, (140, -96, 420), p, d, (.55, -.1, -.8), (-96, 50, 20), .96)
    with part('Trapper_Dagger', p):
        with frame(p, d, (1, 0, .3)):
            sweep('belt', [(0, 0, -74), (0, 0, 56)], [19, 20], 6)
            oval('gold', (0, 0, -84), (24, 24, 20), 7, 4)
            box('gold', (0, 0, 66), (112, 32, 24))
            slab('steel', [(-34, 76), (34, 76), (38, 150), (20, 164), (40, 182), (36, 232), (18, 246), (34, 264), (24, 320), (-14, 392), (-32, 300), (-40, 180)], 17, .80)


def lathe_at(ink, p, z, profile, n):
    with frame(p, z):
        lathe(ink, profile, n)


def key(h, ink='gold'):
    """A brass key standing on its bit, bow at the top."""
    sweep(ink, [(0, 0, 0), (0, 0, h * .66)], [9, 9], 5)
    hoop(ink, (0, 0, h * .82), h * .16, 9, 9, 4, (1, 0, 0), (0, 0, 1))
    for z, w in ((h * .16, 30), (h * .30, 24)):
        box(ink, (w * .62, 0, z), (w, 11, h * .085))


def shutter(w, h):
    """A floppy disk's sliding shutter, worn as a crown point."""
    slab('steel', [(-w / 2, 0), (w / 2, 0), (w / 2, h - 12), (w / 2 - 12, h), (-w / 2 + 12, h), (-w / 2, h - 12)], 16, .92)
    box('void', (-w * .16, -7, h * .56), (w * .30, 8, h * .58), bevel=1)
    for j in range(3):
        box('iron', (w * .26, -8, h * (.36 + .16 * j)), (w * .26, 6, 6), bevel=1)


def king():
    """Rattlebag: by the grace of other people's pockets."""
    for s in (-1, 1):
        leg(s, (100, 6, 262), (186, -92, 196), (188, 14, 46), 1.12, toes=3)
    # Belly.
    rows = []
    for y, z, w, d in ((4, 196, 128, 116), (-6, 250, 218, 206), (-22, 340, 262, 252), (-20, 430, 256, 240), (-4, 520, 212, 188), (-6, 600, 176, 148), (-30, 664, 112, 100)):
        rows.append([(w * sin(a), y - d * cos(a), z) for a in (tau * j / 12 for j in range(12))])
    loft(rows, 'violet', reps=4)
    belt(286, 262, 254, 46, y=-14)
    for z in (398, 458, 514):       # straining buttons, all from different coats
        y = np.interp(z, (340, 430, 520), (-274, -260, -192))
        oval(('gold', 'cyan', 'gold')[(z // 58) % 3], (0, y - 6, z), (17, 12, 17), 7, 4)
    # Patchwork of stolen wizard capes, wrapped and trailing.
    quilt = ['capeA', 'capeB', 'capeC', 'capeD']
    order = [0, 1, 2, 0, 3, 1, 0, 2, 1, 3, 0, 1, 2, 0, 3, 2, 0, 1, 2, 3, 0]
    def robe(u, v):
        a = radians(-152 + 304 * u)
        r = 176 + 224 * v ** .72 + 14 * cos(a * 7) * v
        back = max(0, cos(a))
        z = 660 - 590 * v + 96 * v * (1 - cos(a * .5)) + (26 * (int(round(u * 14)) % 2) if v == 1 else 0)
        return (r * sin(a) * (1 + .05 * v), -10 + r * .92 * cos(a) + 70 * v * v * back, max(z, 6))
    with part('King_Cape', (0, 0, 640)):
        sheet(robe, 14, 4, lambda k, j: quilt[order[k * 7 + j]], 'scarlet', 14, patch=(2, 2))
        # Moth-eaten collar with dark tails.
        ring = [(226 * sin(a), -26 - 178 * cos(a), 648 + 34 * -cos(a) - 58 * max(0, cos(a)) ** 3) for a in (tau * j / 16 for j in range(16))]
        sweep('ermine', ring, [58, 50] * 8, 7, flat=.86, axis=(0, 0, 1), cyclic=True)
        for j in range(6):
            a = tau * (j + .5) / 6
            q = V((262 * sin(a), -26 - 214 * cos(a), 640 + 34 * -cos(a) - 58 * max(0, cos(a)) ** 3))
            sweep('void', [q, q + V((14 * sin(a), -14 * cos(a), -20)), q + V((10 * sin(a), -10 * cos(a), -52))], [6, 11, 0], 4)
        star = V((0, -236, 588))
        slab_at = [(0, 62), (14, 16), (50, 0), (14, -16), (0, -62), (-14, -16), (-50, 0), (-14, 16)]
        with at(star):
            slab('gold', slab_at, 20, .8)
            oval('gem', (0, -14, 0), (17, 10, 17), 6, 4)
    with at((0, -128, 786), (-7, 0, 3)):
        with part('King_Head', (0, 90, -80)):
            f = Bare(198, 158, jowl=1.24, n=16)
            # Jowls, chins and heavy lids.
            oval('bark', (0, -56, -146), (146, 96, 52), 10, 5)
            f.grin(112, -92, 30, 30, 16, count=8)
            nose(-154, 8, 1.16)
            for s in (-1, 1):
                oval('sap', f(s * 132, -58, -14), (54, 40, 46), 8, 5)
                ear(s, 192, 398, 40, -10, ring=True)
            for s, lid in ((-1, 20), (1, 6)):       # one eyebrow is always unimpressed
                e = f(s * 74, 34, -4)
                oval('void', e, (50, 22, 42), 9, 5)
                oval('eye', e + V((0, -14, -4)), (34, 13, 25), 9, 5)
                oval('void', e + V((s * -3, -27, -8)), (8, 5, 12), 6, 4)
                oval('bark', e + V((0, -10, lid + 10)), (46, 24, 22), 8, 5, rot(0, -s * 7, 0))
                twig('shade', mirror(s, (18, e.y - 14, 66 + (s > 0) * 30), (74, e.y - 24, 84 + (s > 0) * 42), (150, e.y + 26, 66 + (s > 0) * 22)), [14, 19, 0], 5)
                sweep('shade', mirror(s, (12, -196, -56), (64, -204, -70), (122, -184, -52), (166, -168, -14), (150, -170, 14)), [10, 17, 14, 9, 0], 5)      # waxed moustache
            twig('shade', [(0, -140, -170), (6, -166, -214), (-8, -160, -262)], [26, 17, 0], 6)
        # Crown: keys to places he has already been, shutters from things he cannot read.
        with part('King_Crown', (0, 0, 120)):
            with at((14, 4, 108), (-4, 11, 0)):
                lathe('gold', [(0, 146), (4, 162), (46, 158), (58, 166), (66, 158), (60, 140), (10, 138)], 16)
                lathe('scarlet', [(30, 138), (84, 128), (120, 74), (128, 0)], 8, reps=2)
                spec = ['key', 'shut', 'key', 'shut', 'key', 'shut', 'key', 'shut', 'key', 'shut']
                for j, kind in enumerate(spec):
                    a = tau * j / len(spec)
                    front = cos(a)
                    tall = 1 + .26 * front + rng.uniform(-.06, .06)
                    with at((152 * sin(a), -152 * cos(a), 52), (7 * cos(a), 7 * sin(a) + rng.uniform(-7, 7), 0)):
                        with at(r=(0, 0, 360 * j / len(spec))):
                            key(214 * tall) if kind == 'key' else shutter(76, 128 * tall)
                for j in range(5):
                    a = tau * (j + .5) / 10 * 2 - tau * .2
                    oval(('gem', 'cyan', 'ember')[j % 3], (163 * sin(a), -163 * cos(a), 26), (15, 15, 17), 6, 4)
    # Plunder sceptre.
    p = V((-420, -286, 540))
    d = V((-.13, -.05, 1)).normalized()
    with part('King_Sceptre', p):
        with frame(p, d):
            lathe('gold', [(-330, 0), (-300, 26), (-276, 15), (-20, 15), (150, 16), (238, 17), (252, 34), (270, 34), (284, 20), (300, 56), (316, 58), (324, 30)], 8)
            for z in (-120, 196):
                hoop('scarlet', (0, 0, z), 18, 8, 7)
            with at((0, 0, 316)):
                crystal('gem', 198, 78, 7, .40)
            for j in range(4):
                a = tau * j / 4 + .4
                c, s = cos(a), sin(a)
                sweep('gold', [(42 * c, 42 * s, 308), (104 * c, 104 * s, 370), (98 * c, 98 * s, 440), (62 * c, 62 * s, 488)], [13, 13, 10, 0], 5)
                oval('cyan' if j % 2 else 'ember', (60 * c, 60 * s, 306), (13, 13, 13), 6, 4)
            for a, l in ((-.6, 96), (.4, 120)):      # trophies tied under the head
                x, y = 30 * sin(a), -30 * cos(a)
                sweep('thread', [(x * .6, y * .6, 246), (x * 2, y * 1.6, 200)], 4, 4)
                with at((x * 2, y * 1.6, 200 - l), s=1):
                    key(l) if a != .4 else shutter(52, l * .72)
    grip(-1, (168, -36, 584), p, d, (-.45, -1, 0), (-70, 40, -52), 1.12)
    # The bag that rattles.
    p = V((412, -262, 420))
    grip(1, (168, -36, 584), p, (0, 0, 1), (.3, -1, 0), (74, 40, -20), 1.12)
    with part('King_Rattlebag', p):
        with at(p):
            sweep('hide', [(6, 0, -296), (6, 0, -278), (8, 0, -200), (4, 0, -110), (0, 0, -44), (0, 0, 10), (6, 0, 66)], [40, 96, 128, 102, 42, 30, 58], 10, grain=.05, reps=2)
            hoop('thread', (0, 0, -40), 44, 9, 9)
            for x, y, z, t in ((-30, -26, 60, -20), (26, -20, 66, 18)):
                with at((x, y, z - 40), (8, t, 0)):
                    key(120)
            crystal_at('cyan', (4, 10, 30), (0, 6, 0), 100, 24)
            with at((-24, -122, -186), (8, 0, -8)):     # patch over the last hole
                box('capeB', (0, 0, 0), (84, 14, 84), bevel=.9)
            for x, y in ((62, -96), (-96, -60)):
                lathe_at('gold', (x, y, -286), (.1, -.1, 1), [(0, 28), (10, 28), (10, 0)], 8)


def crystal_at(ink, p, r, h, w):
    with at(p, r):
        crystal(ink, h, w, 5)


def rat_rider():
    """Briar-Rat and scout. The rat is the professional."""
    # Rat, nose to rump, one skin.
    ribs = [(548, 372, 62, 74), (486, 382, 156, 172), (360, 400, 216, 226), (190, 424, 226, 226), (10, 440, 206, 212), (-160, 456, 184, 196), (-292, 492, 158, 170),
            (-392, 528, 152, 150), (-486, 538, 146, 138), (-580, 514, 112, 108), (-676, 478, 74, 72), (-756, 456, 46, 44), (-792, 454, 26, 26)]
    n = 12
    loft([[(rx * sin(a), y, z - rz * cos(a) * (1.0 if cos(a) < 0 else .94)) for a in (tau * j / n for j in range(n))] for y, z, rx, rz in ribs],
         lambda k, j: 'furlo' if j in (0, 1, n - 1, n - 2) else 'fur', reps=2)
    oval('pink', (0, -800, 464), (30, 22, 24), 8, 5)
    for s in (-1, 1):
        # Haunch, hock and long foot; slimmer foreleg.
        oval('fur', (s * 186, 330, 336), (92, 178, 184), 9, 5, rot(14, 0, 0))
        sweep('fur', mirror(s, (222, 300, 216), (236, 392, 150), (233, 356, 32)), [74, 46, 32], 7, grain=.06)
        sweep('fur', mirror(s, (136, -190, 420), (182, -168, 286), (190, -212, 166), (187, -222, 30)), [92, 70, 42, 30], 8, grain=.06)
        for y, l, r in ((352, 1.35, 1.05), (-216, 1, .9)):
            with at((s * (234 if y > 0 else 188), y, 0), (0, 0, s * 9), r):
                sweep('pink', [(0, 34, 26), (0, -20 * l, 32), (0, -84 * l, 24)], [26, 42, 46], 7, flat=.6)
                for j in range(3):
                    x = (j - 1) * 38
                    sweep('pink', [(x * .8, -70 * l, 24), (x * 1.45, -140 * l, 12)], [18, 13], 4)
                    sweep('ivory', [(x * 1.45, -138 * l, 12), (x * 1.6, -178 * l, 2)], [9, 0], 4)
        # Ears like torn sails.
        c = V((s * 150, -372, 690))
        pts = [(-54, -84), (18, -98), (92, -40), (118, 46), (78, 124), (44, 108), (30, 138), (-34, 112), (-72, 24)]
        rows = [[c + V((s * x * f, y + abs(x) * .14, z * f)) for x, z in pts] for f, y in ((.3, 34), (1, 10), (.82, -10), (.3, 10))]
        loft(rows, lambda k, j: ('fur', 'furlo', 'pink')[k - 1])
        # Eyes, brow, buck teeth and whiskers.
        oval('void', (s * 106, -556, 566), (32, 38, 34), 8, 5)
        oval('ember', (s * 118, -570, 570), (24, 28, 23), 8, 5)
        sweep('fur', mirror(s, (60, -628, 580), (118, -590, 618), (142, -510, 606)), [10, 22, 6], 5)
        sweep('ivory', [(s * 13, -752, 424), (s * 13, -772, 384), (s * 12, -752, 340)], [14, 15, 5], 4, flat=.7)
        for j in range(3):
            sweep('ivory', mirror(s, (40, -742, 462 - j * 8), (128, -752, 484 - j * 30), (222, -716, 500 - j * 56)), [4, 4, 0], 3)
        # Ruff and flank tufts.
        for j, (x, y, z, dx, dy, dz, w) in enumerate(((128, -430, 470, 70, 96, -74, 46), (132, -400, 566, 74, 120, -10, 44), (100, -380, 400, 54, 110, -80, 44),
                                                      (196, 470, 420, 60, 120, -40, 50))):
            leaf('furlo' if j % 2 else 'fur', (s * x, y, z), (s * (x + dx), y + dy, z + dz), w, (s, -.2, .4))
    sweep('void', [(-62, -696, 432), (-20, -752, 424), (20, -752, 424), (62, -696, 432)], [0, 10, 10, 0], 4)
    with part('Rat_Tail', (0, 530, 380)):
        tail = spline([(0, 500, 390), (0, 660, 330), (-60, 840, 262), (-190, 972, 240), (-310, 930, 290), (-300, 820, 380), (-200, 806, 430), (-150, 866, 408)], 13)
        sweep('pink', tail, [60, 48, 42, 38, 35, 32, 30, 27, 25, 22, 20, 17, 14, 11, 8, 0], 7)
        for i in range(2, 10, 2):       # thorns
            d = (tail[i + 1] - tail[i]).normalized()
            sweep('shade', [tail[i] + V((0, 0, 14)), tail[i] + V((0, 0, 84)) + d * 34], [18, 0], 4)
    # Briar growing out of the rat's spine.
    with part('Rat_Briar', (0, 0, 640)):
        for path in ([(40, -330, 664), (-50, -250, 676), (50, -170, 668)], [(-50, 330, 640), (56, 400, 616), (-30, 474, 566), (30, 540, 470)]):
            sweep('shade', spline(path, 6), [8, 20, 22, 22, 20, 16, 0], 5, grain=.12)
        for y, z, l, lean in ((-334, 660, 84, 40), (-262, 668, 96, 40), (300, 632, 92, 60), (382, 610, 116, 80), (462, 560, 104, 90)):
            sweep('shade', [(0, y, z - 24), (0, y + lean * .3, z + l * .5), (0, y + lean, z + l)], [30, 19, 0], 5)
        for j, (x, y, z) in enumerate(((60, -290, 672), (-70, -230, 668), (70, 360, 622), (-76, 430, 580), (50, 500, 520))):
            leaf(('moss', 'lime')[j % 2], (x * .4, y, z), (x * 2.1, y + 60, z + 30), 44, (0, 0, 1))
            oval('gem', (x * .8, y - 18, z + 24), (15, 15, 16), 6, 4)
    # Saddle, girth and reins.
    with part('Rider_Saddle', (0, 60, 660)):
        def seat(u, v):
            a = radians(-104 + 208 * u)
            y = -96 + 330 * v
            return ((226 + 6 * sin(pi * v)) * sin(a), y, 436 + (232 + 46 * (2 * v - 1) ** 2 * max(0, cos(a))) * cos(a))
        sheet(seat, 8, 3, 'hide', 'belt', -16)
        sweep('tan', [(-92, 232, 690), (-60, 246, 752), (0, 250, 778), (60, 246, 752), (92, 232, 690)], [22, 27, 30, 27, 22], 6)
        sweep('tan', [(0, -94, 690), (0, -112, 744), (0, -120, 768)], [36, 26, 34], 7)
        for y in (60,):
            sweep('belt', [(240 * sin(a), y, 432 + 236 * cos(a)) for a in (tau * j / 12 for j in range(12))], 17, 4, flat=.45, axis=(0, 1, 0), cyclic=True)
        for s in (-1, 1):
            box('hide', (s * 262, 218, 484), (72, 150, 128), rot(0, 0, 0))
            box('tan', (s * 270, 216, 536), (78, 160, 40))
            oval('gold', (s * 310, 216, 512), (9, 16, 16), 6, 4)
            hoop('gold', (s * 254, -20, 356), (36, 42), 9, 6, 3, (0, 1, 0), (0, 0, 1))
            sweep('belt', mirror(s, (52, -690, 470), (132, -540, 480), (150, -330, 610), (64, -190, 850)), 8, 4)
        sweep('belt', [(82 * sin(a), -676 + 0 * a, 478 + 80 * cos(a)) for a in (tau * j / 8 for j in range(8))], 12, 4, flat=.45, axis=(0, 1, 0), cyclic=True)
    # Lantern pole sprung from the cantle.
    with part('Rider_Lantern', (120, 40, 1500)):
        pole = spline([(74, 250, 700), (108, 330, 1010), (124, 316, 1300), (150, 160, 1500), (190, -10, 1510), (212, -90, 1452)], 9)
        sweep('bark', pole, [24, 22, 21, 20, 19, 18, 16, 14, 12, 9], 6, grain=.1)
        q = pole[-1]
        sweep('thread', [q + V((0, 0, 8)), q + V((0, 0, -40))], 5, 4)
        with at(q + V((0, 0, -214)), (0, 0, 20)):
            lathe('gold', [(-10, 30), (0, 60), (20, 60), (24, 48)], 6)
            lathe('eye', [(18, 34), (60, 46), (118, 34)], 6)
            lathe('gold', [(120, 46), (124, 64), (134, 60), (164, 24), (176, 12), (184, 0)], 6)
            for j in range(3):
                a = tau * j / 3 + .5
                sweep('gold', [(56 * cos(a), 56 * sin(a), 12), (62 * cos(a), 62 * sin(a), 70), (54 * cos(a), 54 * sin(a), 128)], 6, 4)
    # The scout, up on the stirrups.
    with at((0, 62, 432)):
        for s in (-1, 1):
            leg(s, (70, 10, 300), (252, -110, 222), (276, -62, 16), .88, yaw=10, toes=3)
        torso('dusk', [((0, 5, 262), 100), ((0, 0, 340), 118), ((0, -4, 420), 104), ((0, -16, 500), 126), ((0, -34, 556), 142), ((0, -70, 612), 64)], 9)
        belt(318, 120, 104)
        rags(346, 88, 120, 7, ('rust', 'plum'), 54, skip=lambda a: cos(a) > .8)
        for j in range(8):
            a = radians(-112 + 32 * j)
            x, y = sin(a), cos(a)
            leaf(('rust', 'plum', 'rust')[j % 3], (x * 52, y * 38 - 50, 606), (x * 232, y * 210 - 30, 450), 60, (x * .6, y * .6, 1))
        with at((0, -140, 640), (4, 0, 8)):
            with part('Rider_Head', (0, 70, -80)):
                hood(166, 'dusk', 'tan', n=16)
                sweep('dusk', [(0, -10, 96), (0, 50, 150), (-14, 130, 190), (-30, 220, 196), (-40, 290, 150)], [140, 110, 70, 38, 0], 8, flat=.84)
                for s in (-1, 1):
                    ear(s, 166, 384, 168, ring=s < 0)
                    leaf('rust', (s * 24, -110, 136), (s * 80, 10, 266), 32, (0, -1, .4))
                eyes(166, 10, -150, (34, 25), 16, 'eye', socket=1.4)
                brow(166, 50, -156, 20, 13)
                nose(-144, -6)
                lip = lambda x: (x, -156 + abs(x) * .22, -90 + .0046 * x * x)
                teeth([-60, -36, -12, 12, 36, 60], lip, (11, 24))
        # Lance: a bedpost, a pan and half a sword.
        p, d = V((-296, -196, 452)), V((.10, -.92, .30)).normalized()
        grip(-1, (138, -30, 540), p, d, (-.4, -.1, -1), (-86, 70, -20), .94, fingers=3)
        with part('Rider_Lance', p):
            with frame(p, d, (1, 0, 0)):
                lathe('wood', [(-560, 20), (-540, 30), (-500, 22), (-60, 20), (60, 21), (380, 17), (396, 26), (420, 26)], 6)
                lathe('gold', [(70, 22), (84, 92), (92, 94), (130, 20)], 8)
                for z in (404, 424):
                    hoop('thread', (0, 0, z), 28, 8, 6)
                slab('steel', [(-30, 400), (30, 400), (34, 470), (20, 486), (34, 504), (26, 570), (0, 650), (-26, 580)], 16, .8)
        q = p + d * 330
        sheet(lambda u, v: q + V((-4 + 16 * sin(u * 7) * u, 30 + 250 * u, -22 - 100 * u * .5 + (v - .5) * -96 * (1 - .75 * u))), 3, 1, 'rust', 'rust', 8, centre=(q.x + 400, q.y))
        # Reins in the other fist.
        grip(1, (138, -30, 540), (120, -262, 410), (.2, -.4, 1), (-.8, -.5, 0), (96, 50, -40), .94, fingers=3)


# name: maker, height in metres, detail of small pieces (length for the rider is checked in the verifier)
CLAN = dict(shaman=(shaman, 1.38, .64), bomber=(bomber, 1.18, .9), brute=(brute, 1.72, .9), trapper=(trapper, 1.15, 1), king=(king, 1.78, .6), rat_rider=(rat_rider, 1.55, .6))
glb = lambda k: OUT / f'enemy_goblin_{k}_v4.glb'


def realize(title, height):
    """Turn the lofted groups into nodes, scaled to the brief and planted on the floor."""
    pts = [p for g in groups.values() for p in g['v']]
    low = min(p.z for p in pts)
    for g in groups.values():       # flatten soles
        for p in g['v']:
            p.z = 0 if p.z < 9 else p.z
    k = height / max(p.z for p in pts)
    names = sorted({i for g in groups.values() for i in g['ink']})
    deep = 128 * rows_for(names)
    mats, objs = materials(title, names), []
    for name, g in groups.items():
        me = bpy.data.meshes.new(name)
        pivot = V() if name.endswith('_Body') else g['pivot']
        me.from_pydata([(p - pivot) * k for p in g['v']], [], g['f'])
        for m in mats:
            me.materials.append(m)
        uv = [c for f, ink in zip(g['uv'], g['ink']) for c in
              (((128 * (names.index(ink) % 4) + 6 + 115 * u) / 512, (128 * (names.index(ink) // 4) + 6 + 115 * v) / deep) for u, v in f)]
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [x for c in uv for x in c])
        me.polygons.foreach_set('material_index', [INKS[i][0] == 'glow' for i in g['ink']])
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        dead = [f for f in bm.faces if f.calc_area() < 1e-9]
        bmesh.ops.delete(bm, geom=dead, context='FACES_ONLY')
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=radians(36))
        ob = bpy.data.objects.new(name, me)
        ob.location = pivot * k
        bpy.context.collection.objects.link(ob)
        objs.append(ob)
    print(f'CLAN {title}: scale {k * 1000:.2f}, lowest raw point {low:.0f} mm, {len(names)} inks')
    return objs


def build(key_):
    global DETAIL
    make, height, DETAIL = CLAN[key_]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups.clear()
    rng.seed(44)
    title = key_.title().replace('_', '')
    with part(title + '_Body'):
        make()
    objs = realize(title, height)
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objs:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(glb(key_)), export_format='GLB', use_selection=True, export_yup=True, export_lights=False, export_cameras=False,
                              export_animations=False, export_materials='EXPORT', export_image_format='JPEG', export_image_quality=86)
    size = [max(c) - min(c) for c in zip(*[ob.matrix_world @ v.co + ob.location * 0 for ob in objs for v in ob.data.vertices])]
    n = triangles(key_)
    print('CLAN %s: %d tris, W %.2f H %.2f L %.2f, %d KiB' % (key_, n, size[0], size[2], size[1], glb(key_).stat().st_size // 1024),
          {ob.name: len(ob.data.polygons) for ob in objs}, '' if BUDGET[0] <= n <= BUDGET[1] else 'OVER BUDGET')


def triangles(key_):
    buf = glb(key_).read_bytes()
    doc = json.loads(buf[20:20 + struct.unpack_from('<I', buf, 12)[0]])
    return sum(doc['accessors'][p['indices']]['count'] // 3 for m in doc['meshes'] for p in m['primitives'])


# ------------------------------------------------------------------ photographs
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
        assert any(d.use for d in prefs.devices)
        sc.cycles.device, sc.cycles.denoiser = 'GPU', 'OPTIX'
    except Exception as why:
        print('CLAN no OPTIX, using the CPU:', why)
        sc.cycles.device, sc.cycles.denoiser = 'CPU', 'OPENIMAGEDENOISE'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = width, height, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = .25
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    sky = sc.world.node_tree.nodes.get('Background') or sc.world.node_tree.nodes.new('ShaderNodeBackground')
    sky.inputs[0].default_value = (.13, .14, .36, 1)
    sky.inputs[1].default_value = .6
    tree = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    layers, glare, out = (tree.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
    for k, v in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.3), ('Strength', .2), ('Size', .4)):
        if k in glare.inputs:
            glare.inputs[k].default_value = v
    tree.links.new(layers.outputs[0], glare.inputs[0])
    tree.links.new(glare.outputs[0], out.inputs[0])
    sc.compositing_node_group = tree
    # Dusk sweep.
    prof = [(-7, 0), (2.4, 0)] + [(2.4 + 1.8 * sin(a), 1.8 - 1.8 * cos(a)) for a in (pi / 2 * i / 10 for i in range(1, 11))] + [(4.2, 9)]
    ob = solid('Backdrop', [(x, y, z) for y, z in prof for x in (-15, 15)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)], matte('Dusk', (.034, .030, .092), .9))
    for f in ob.data.polygons:
        f.use_smooth = True
    return sc


def matte(name, color, rough=.8, emit=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    pin = mat.node_tree.nodes['Principled BSDF'].inputs
    pin['Base Color'].default_value = pin['Emission Color'].default_value = (*color, 1)
    pin['Roughness'].default_value, pin['Emission Strength'].default_value = rough, emit
    return mat


def solid(name, verts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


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


def place(key_, x, y=0, yaw=0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb(key_)))
    move = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for ob in set(bpy.data.objects) - before:
        if ob.parent is None:
            ob.matrix_world = move @ ob.matrix_world


LINEUP = [('bomber', -3.16, -.45, 14, 'Alchemist Bomber'), ('shaman', -2.12, .05, 14, 'Root-Shaman'), ('brute', -.72, .45, 10, 'Scrap-Brute'),
          ('king', .88, .30, -5, 'King Rattlebag'), ('trapper', 2.22, -.40, -12, 'Snare-Trapper'), ('rat_rider', 3.42, .10, -54, 'Briar-Rat Rider')]


def sheet_render():
    sc = studio(1600, 900)
    for key_, x, y, yaw, _ in LINEUP:
        place(key_, x, y, yaw)
    lamp((-4.2, -5.2, 4.8), (-.4, 0, .9), 760, 2.6, (1, .76, .50))
    lamp((4.8, -4.8, 2.6), (.9, 0, .9), 330, 3.4, (.70, .70, 1))
    lamp((4.0, 2.2, 3.8), (1, 0, 1.1), 480, 1.8, (.32, .78, 1))
    lamp((-4.2, 2.2, 3.4), (-1.4, 0, 1.1), 430, 1.8, (.66, .42, 1))
    cam = camera((.1, -12.3, 1.9), (.1, 0, .74), 56)
    font = Path('C:/Windows/Fonts/georgia.ttf')
    font = bpy.data.fonts.load(str(font)) if font.exists() else None
    ink, small = matte('Caption', (1, .83, .55), 1, .85), matte('Caption small', (.5, .85, .95), 1, .6)
    for key_, x, _, _, title in LINEUP:
        for text, size, y, mat in ((title, .115, -1.45, ink), (f'{triangles(key_):,} tris', .078, -2.05, small)):
            curve = bpy.data.curves.new(text, 'FONT')
            curve.body, curve.size, curve.align_x = text, size, 'CENTER'
            if font:
                curve.font = font
            curve.materials.append(mat)
            ob = bpy.data.objects.new(text, curve)
            bpy.context.collection.objects.link(ob)
            ob.location = (x * (.86 if y > -2 else .815), y, .02)
            ob.rotation_euler = cam.rotation_euler
            ob.visible_shadow = False
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('CLAN sheet', SHEET, sc.cycles.device)


def review(folder, names):
    Path(folder).mkdir(parents=True, exist_ok=True)
    for key_ in names:
        sc = studio(1500, 900)
        k = CLAN[key_][1] / 2
        rat = key_ == 'rat_rider'
        for x, yaw in ((-1, 62 if rat else 14), (1, -132 if rat else 158)):
            place(key_, x * k * (1.25 if rat else 1.05), yaw=yaw)
        lamp((-3 * k, -4 * k, 4 * k), (0, 0, k), 340 * k * k, 2 * k, (1, .78, .54))
        lamp((3.6 * k, -3.4 * k, 2 * k), (0, 0, k), 170 * k * k, 2.6 * k, (.70, .70, 1))
        lamp((2.4 * k, 2 * k, 3.2 * k), (0, 0, k), 260 * k * k, 1.5 * k, (.32, .78, 1))
        camera((0, -8 * k, 2.2 * k), (0, 0, .97 * k), 72 if not rat else 66)
        sc.render.filepath = str(Path(folder) / f'{key_}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    opts = dict(w.split('=', 1) for w in words if '=' in w)
    flags = [w for w in words if '=' not in w]
    chosen = [k for k in CLAN if k in opts.get('only', ','.join(CLAN)).split(',')]
    OUT.mkdir(parents=True, exist_ok=True)
    if 'build' in flags or not words:
        for k in chosen:
            build(k)
    if 'review' in opts:
        review(opts['review'], chosen)
    if 'sheet' in flags or not words:
        sheet_render()
    print('CLAN done')
