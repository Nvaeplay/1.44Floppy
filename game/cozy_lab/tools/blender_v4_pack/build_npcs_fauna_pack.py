"""W2-4 | Trio wizards, sanctuary tailor, goblin tinkerer and twilight wildlife.

    blender --background --factory-startup --python build_npcs_fauna_pack.py -- [options]
      --only a,b    build just these assets (file stems)
      --no-build    reuse the GLBs on disk
      --no-sheet    skip the lineup sheet
      --turn DIR    also write front/back study renders of every asset into DIR

Every coordinate is a Godot metre: x right, y up, z toward the viewer. Characters face +Z.
Only bc() changes axes. Models are static; parts that a script may want to move are separate
nodes with their own pivot, and everything emissive sits in a node named *Glow.
"""
import argparse
import math
import sys
from math import cos, pi, radians, sin, tau
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector as V
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB / 'assets/models_v4_pack/npcs_fauna'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_09_npcs_fauna.png'
BUDGET = (900, 14000)
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def bc(p):
    return V((p[0], -p[2], p[1]))


def gd(p):
    return V((p[0], p[2], -p[1]))


# ------------------------------------------------------------------ paint

def rgb(h):
    return np.array(list(bytes.fromhex(h))) / 255.


def ramp(t, inks):
    """Three encoded colours, shadow to light."""
    a, b, c = (rgb(h) for h in inks.split())
    t = np.clip(t, 0, 1)[..., None] * 2
    return a + (b - a) * np.minimum(t, 1) + (c - b) * np.maximum(t - 1, 0)


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def swatch(kind, inks, size, seed):
    """One painted tile. v runs from shadow to light, so occlusion can slide down it."""
    y, x = np.mgrid[:size, :size] / (size - 1)
    k = seed * 1.7
    warp = x + .03 * np.sin(7 * y + k) + .012 * np.sin(19 * y - k + 9 * x)
    stroke = (np.sin(warp * 31 + k) + np.sin(warp * 57 - 2 * y + k) + np.sin(y * 23 + warp * 13)) / 3
    t = .16 + .60 * y + .075 * np.round(stroke * 3) / 3
    rough, metal = np.full_like(x, .8), np.zeros_like(x)
    h = .25 * stroke
    if kind == 'wood':
        g = np.sin(warp * 40 + 3 * np.sin(y * 9 + k)) * .5 + np.sin(warp * 91 + y * 5) * .3
        t += .17 * g
        h += g
    elif kind == 'metal':
        t = .30 + .42 * y + .17 * np.sin(warp * 17 + k) + .07 * np.sin(y * 41 + warp * 6)
        edge = np.minimum(np.minimum(y, 1 - y), .08) / .08
        t += .16 * (1 - edge)
        rough, metal = .36 + .1 * stroke, metal + .72
    elif kind == 'leather':
        c = np.sin(x * 37 + 4 * np.sin(y * 11)) * np.sin(y * 33 + 3 * np.sin(x * 13))
        t += .09 * c
        h += .7 * c
        rough -= .16
    elif kind == 'leaf':
        rib = np.abs(x - .5)
        vein = np.abs(((y - rib * .9) * 7) % 1 - .5)
        t += .30 * (1 - smooth(.012, .05, rib)) + .13 * smooth(.36, .5, vein) - .12 * smooth(.3, .5, rib)
        h += smooth(.36, .5, vein) + 1 - smooth(.012, .05, rib)
        rough -= .1
    elif kind == 'fur':
        g = np.sin(warp * 63 + 5 * np.sin(y * 14)) + np.sin(warp * 101 + 4 * y)
        t += .10 * g
        h += .6 * g
    elif kind == 'velvet':
        t = .10 + .55 * y + .08 * stroke + .22 * np.abs(np.sin(warp * 4 * pi)) ** 3
        rough += .12
    elif kind == 'spots':
        rng = np.random.default_rng(seed)
        m = np.zeros_like(x)
        for px, py, r in zip(rng.random(26), rng.uniform(.05, .97, 26), rng.uniform(.02, .062, 26)):
            m = np.maximum(m, 1 - smooth(r * .72, r, np.hypot(x - px, (y - py) * .8)))
        t = t * (1 - m) * .82 + m * (.80 + .2 * y)
        h += m * 2
    elif kind == 'weave':
        c = np.sin(x * 14 * pi) * np.sin(y * 14 * pi)
        g = np.where(c > 0, np.abs(np.sin(x * 42 * pi)), np.abs(np.sin(y * 42 * pi)))
        t = .22 + .34 * y + .22 * np.where(c > 0, 1, 0) + .15 * g
        h = np.abs(c) ** .4 + .3 * g
    elif kind == 'gills':
        g = np.abs(np.sin(x * 26 * pi))
        t = .12 + .45 * y + .38 * g
        h = g
    elif kind == 'roll':
        d = np.hypot(x - .5, y - .5) * 2
        a = np.arctan2(y - .5, x - .5) / tau
        g = np.abs(((d * 5 - a) % 1) - .5) * 2
        t = .18 + .75 * smooth(.15, .6, g)
        h = g
    elif kind == 'stripe':
        t = .30 + .25 * y + .42 * (np.abs(((y * 6) % 1) - .5) < .13) + .05 * stroke
    elif kind == 'tape':
        tick = (y * 26) % 1 < .22
        long = (y * 26) % 5 < .30
        ink = (tick & (x > .66)) | (long & (x > .36))
        t = np.where(ink, .02, .72 + .12 * x + .05 * stroke)
    elif kind == 'floppy':
        return floppy(inks, size)
    col = ramp(t, inks)
    return col, h, rough, metal


def floppy(inks, size):
    """Front of a 3.5 inch disk: label below, shutter recess above, write-protect notch."""
    y, x = np.mgrid[:size, :size] / (size - 1)
    n = np.sin(x * 40 + y * 13) * np.sin(y * 31)
    col = ramp(.45 + .2 * y + .06 * n, inks)
    h = np.zeros_like(x)

    def rect(a, b, c, d):
        return (x > a) & (x < b) & (y > c) & (y < d)
    label = rect(.14, .86, .05, .52)
    col[label] = ramp(.6 + .3 * y + .06 * n, 'b98a5a f2dfae fff6d6')[label]
    col[rect(.14, .86, .44, .52)] = rgb('d8503a')
    for i, w in enumerate((.70, .58, .66)):
        col[rect(.21, .21 + w * .8, .335 - i * .085, .36 - i * .085)] = rgb('5a4668')
    col[rect(.20, .80, .64, .97)] = rgb('15122c')
    col[rect(.05, .11, .06, .13)] = rgb('0b0918')
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) < .022
    col[edge] = col[edge] * .6 + .4 * rgb('8f98dc')
    h[label] = 1
    return col, h, np.where(label, .85, .42), np.zeros_like(x)


def picture(name, arr, data=False):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(arr, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im


def relief(h, strength):
    dy, dx = np.gradient(h)
    n = np.stack((-dx * strength, -dy * strength, np.ones_like(h)), -1)
    return .5 + .5 * n / np.linalg.norm(n, axis=-1, keepdims=True)


def orm(rough, metal):
    return np.stack((np.ones_like(rough), np.clip(rough, .05, 1), metal), -1)


def pbr(name, albedo, orm_map=None, normal=None, glow=0.):
    m = bpy.data.materials.new(name)
    if not m.node_tree:
        m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

    def tex(im):
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = im
        return n.outputs[0]
    base = tex(picture(name + '_albedo', albedo))
    nt.links.new(base, bs.inputs['Base Color'])
    if orm_map is not None:
        sep = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(tex(picture(name + '_orm', orm_map, True)), sep.inputs[0])
        nt.links.new(sep.outputs[1], bs.inputs['Roughness'])
        nt.links.new(sep.outputs[2], bs.inputs['Metallic'])
    else:
        bs.inputs['Roughness'].default_value = .4
    if normal is not None:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(tex(picture(name + '_normal', normal, True)), nm.inputs['Color'])
        nt.links.new(nm.outputs[0], bs.inputs['Normal'])
    if glow:
        nt.links.new(base, bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = glow
    return m


# ------------------------------------------------------------------ geometry

class Asset:
    """Loose parts per node, painted from a 4x4 tile atlas, one glow atlas and full sheets."""

    def __init__(self, name, height, tiles, glows, sheets=None, glow=1.9):
        self.name, self.height = name, height
        self.tiles, self.glows, self.sheets = tiles, glows, sheets or {}
        self.glow = glow
        self.nodes, self.sculpts = {}, {}
        assert len(tiles) <= 16 and len(glows) <= 4

    def node(self, name, pivot=(0, 0, 0)):
        self.cur = self.nodes.setdefault(name, dict(pivot=V(pivot), v=[], f=[], uv=[], k=[]))

    def sculpt(self, name, pivot=(0, 0, 0), **spec):
        """Parts added next are fused into a single skin, then painted by position."""
        self.cur = self.sculpts.setdefault(name, dict(pivot=V(pivot), v=[], f=[], uv=[], k=[], **spec))

    def face(self, idx, uv, key):
        self.cur['f'].append(tuple(idx))
        self.cur['uv'].append(uv)
        self.cur['k'].append(key)

    def poly(self, key, pts, uv):
        b = len(self.cur['v'])
        self.cur['v'].extend(V(p) for p in pts)
        self.face(range(b, b + len(pts)), uv, key)

    def grid(self, key, rows, closed=True, caps=False, v=(0, 1), u=(0, 1), key2=None):
        """Rows climb, points turn from +z to +x, normals face out."""
        n, m = len(rows[0]), len(rows)
        wrap = key in self.sheets
        ids = []
        for row in rows:
            b = len(self.cur['v'])
            if n > 1 and max((V(p) - V(row[0])).length for p in row) < 1e-5:
                self.cur['v'].append(V(row[0]))
                ids.append([b] * n)
            else:
                self.cur['v'].extend(V(p) for p in row)
                ids.append(list(range(b, b + n)))

        def s(i):
            t = i / (n if closed else n - 1)
            if closed and not wrap:
                t = 1 - abs(2 * t - 1)
            return u[0] + (u[1] - u[0]) * t
        for j in range(m - 1):
            t0, t1 = (v[0] + (v[1] - v[0]) * q / (m - 1) for q in (j, j + 1))
            k = key(j) if callable(key) else key
            for i in range(n if closed else n - 1):
                i2 = (i + 1) % n
                quad = [(ids[j][i], (s(i), t0)), (ids[j][i2], (s(i + 1), t0)),
                        (ids[j + 1][i2], (s(i + 1), t1)), (ids[j + 1][i], (s(i), t1))]
                keep = [q for a, q in enumerate(quad) if q[0] != quad[a - 1][0]]
                if len(keep) >= 3:
                    self.face([q[0] for q in keep], [q[1] for q in keep], k)
        if caps:
            for j, order in ((0, -1), (m - 1, 1)):
                if ids[j][0] != ids[j][1]:
                    k = key2 or (key(min(j, m - 2)) if callable(key) else key)
                    ring = [(.5 + .48 * sin(tau * i / n), .5 + .48 * cos(tau * i / n)) for i in range(n)]
                    b = len(self.cur['v'])
                    self.cur['v'].extend(V(p) for p in rows[j])
                    self.face(list(range(b, b + n))[::order], ring[::order], k)

    def sweep(self, key, path, rad, n=8, res=0, up=None, flat=1., caps=True, v=(0, 1), key2=None, bump=None):
        path = [V(p) for p in path]
        rad = list(rad) if isinstance(rad, (list, tuple)) else [rad] * len(path)
        if len(rad) != len(path):
            rad = list(np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(rad)), rad))
        if res:
            at = np.linspace(0, len(path) - 1, res)
            rad = list(np.interp(at, range(len(path)), rad))
            path = curve(path, res)
        rows, u = [], None
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            if u is None:
                u = V(up) if up else (Z if abs(t.z) < .9 else X)
            u = (u - t * u.dot(t)).normalized()
            w = t.cross(u)
            r = rad[i]
            rows.append([p + (u * cos(a) + w * (sin(a) * flat)) * (r * (1 + (bump(i, a) if bump else 0)))
                         for a in (tau * k / n for k in range(n))])
        self.grid(key, rows, True, caps, v, key2=key2)
        return path

    def lathe(self, key, prof, n=12, c=(0, 0, 0), sx=1., sz=1., fn=None, arc=None, caps=False, v=(0, 1), turn=0.,
              basis=None):
        rows = []
        for j, (y, r, *off) in enumerate(prof):
            ox, oz = off or (0, 0)
            row = []
            for i in range(n + (1 if arc else 0)):
                a = arc[0] + (arc[1] - arc[0]) * i / n if arc else tau * i / n + turn
                rr, yy = fn(a, j, r, y) if fn else (r, y)
                q = V((ox + rr * sx * sin(a), yy, oz + rr * sz * cos(a)))
                row.append(V(c) + (basis @ q if basis else q))
            rows.append(row)
        self.grid(key, rows, arc is None, caps, v)

    def ball(self, key, c, r, n=8, m=5, rot=None, v=(0, 1)):
        r = r if isinstance(r, (list, tuple)) else (r, r, r)
        prof = [(sin(a), max(0, cos(a)) if 0 < i < m else 0) for i in range(m + 1) for a in [pi * (i / m - .5)]]
        scale = Matrix.Diagonal(r)
        self.lathe(key, prof, n, c, basis=(rot @ scale) if rot else scale, v=v)

    def torus(self, key, c, R, r, axis=Y, n=20, m=5, ratio=1., arc=tau, start=0., up=None, flat=1.):
        axis = V(axis).normalized()
        u = V(up) if up else (Z if abs(axis.z) < .8 else X)
        u = (u - axis * u.dot(axis)).normalized()
        w = axis.cross(u)
        full = arc > tau - 1e-6
        rows = []
        for i in range(n + 1):
            a = start + arc * i / n
            d = u * cos(a) + w * (sin(a) * ratio)
            rows.append([V(c) + d * R + (d * cos(b) - axis * (sin(b) * flat)) * r
                         for b in (tau * k / m + pi / m for k in range(m))])
        self.grid(key, rows, True, not full, (.15, 1))

    def gem(self, key, c, size, rot=None):
        w, h, d = size
        rot = rot or Matrix.Identity(3)
        self.grid(key, [[V(c) + rot @ V(p) for p in row] for row in
                        ([(0, -h, 0)] * 4, [(0, 0, d), (w, 0, 0), (0, 0, -d), (-w, 0, 0)], [(0, h, 0)] * 4)])

    def star(self, key, c, R, depth, points=4, inner=.34, u=X, v=Y, tall=1.):
        c, u, v = V(c), V(u).normalized(), V(v).normalized()
        w = u.cross(v)
        rim = []
        for i in range(points * 2):
            a = pi * i / points
            r = R * (inner if i % 2 else (tall if i % points == 0 else 1))
            rim.append(c + (u * sin(a) + v * cos(a)) * r)
        self.grid(key, [[c - w * depth] * len(rim), rim[::-1], [c + w * depth] * len(rim)], v=(.2, 1))

    def leaf(self, key, a, b, nrm, width, bend=0., fold=.18, shape=((0, .22), (.34, 1), (.7, .68), (1, 0)), v=(0, 1)):
        a, b, nrm = V(a), V(b), V(nrm).normalized()
        d = b - a
        side = d.cross(nrm).normalized() * (width / 2)
        nrm = side.cross(d).normalized()
        rows = []
        for t, w in shape:
            m = a + d * t + nrm * (bend * sin(pi * min(t, 1) * .85))
            rows.append([m - side * w - nrm * (fold * width * w), m, m + side * w - nrm * (fold * width * w)]
                        if w else [m] * 3)
        self.grid(key, rows, False, v=v)

    def box(self, key, c, size, rot=None, bevel=0., front=None):
        c, rot = V(c), rot or Matrix.Identity(3)
        w, h, d = (s / 2 for s in size)

        def at(x, y, z):
            return c + rot @ V((x, y, z))
        full = [(0, 0), (1, 0), (1, 1), (0, 1)]
        if bevel:
            b = min(bevel, w * .9, h * .9)

            def ring(z, i):
                x, y, q = w - i, h - i, b
                return [at(*p, z) for p in ((-x + q, -y), (x - q, -y), (x, -y + q), (x, y - q), (x - q, y),
                                            (-x + q, y), (-x, y - q), (-x, -y + q))]
            i = b * .5
            rows = [ring(-d, i), ring(-d + i, 0), ring(d - i, 0), ring(d, i)]
            self.grid(key, rows, True, v=(.3, .9))
            for row, order in ((rows[0], -1), (rows[-1], 1)):
                uv = [((q[0]) / (2 * w) + .5, q[1] / (2 * h) + .5) for q in
                      [rot.transposed() @ (p - c) for p in row]]
                self.poly(front if front and order == 1 else key, row[::order], uv[::order])
            return
        faces = [((-w, -h, d), (w, -h, d), (w, h, d), (-w, h, d)), ((w, -h, -d), (-w, -h, -d), (-w, h, -d), (w, h, -d)),
                 ((w, -h, d), (w, -h, -d), (w, h, -d), (w, h, d)), ((-w, -h, -d), (-w, -h, d), (-w, h, d), (-w, h, -d)),
                 ((-w, h, d), (w, h, d), (w, h, -d), (-w, h, -d)), ((-w, -h, -d), (w, -h, -d), (w, -h, d), (-w, -h, d))]
        for i, f in enumerate(faces):
            self.poly(front if front and i == 0 else key, [at(*p) for p in f], full)

    def ribbon(self, key, path, width, nrm, thick=.004, v=(0, 1)):
        """Flat strap. nrm gives the outward direction at each point."""
        path = [V(p) for p in path]
        rows = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            k = V(nrm(p) if callable(nrm) else nrm)
            s = t.cross(k).normalized() * (width / 2)
            k = s.cross(t).normalized() * thick
            rows.append([p - s - k, p - s + k, p + s + k, p + s - k])
        for a, b in ((0, 1), (1, 2), (2, 3)):
            self.grid(key, [[r[a], r[b]] for r in rows], False, v=v, u=((0, .02), (0, 1), (.98, 1))[a])

    # hands -----------------------------------------------------------------

    def grip(self, key, c, axis, back, r, s=1., n=5, claw=None):
        """A fist closed round a shaft of radius r. `back` points to the wrist."""
        c, axis = V(c), V(axis).normalized()
        back = V(back)
        back = (back - axis * back.dot(axis)).normalized()
        side = axis.cross(back)
        q = r + .013 * s
        rot = Matrix((side, axis, back)).transposed()
        self.ball(key, c + back * (q + .012 * s), (.036 * s, .050 * s, .026 * s), 8, 5, rot)
        for i in range(4):
            o = c + axis * ((i - 1.5) * .025 * s)
            arc = [o + (back * cos(a) + side * sin(a)) * q * (1.12 if j == 0 else 1)
                   for j, a in enumerate(np.linspace(.5, 4.1, 5))]
            self.sweep(claw if False else key, arc, [.015 * s, .0155 * s, .015 * s, .014 * s, .008 * s], n)
        thumb = [c + axis * (.038 * s) + (back * cos(a) - side * sin(a)) * (q + .003) for a in (.5, 1.4, 2.3)]
        self.sweep(key, thumb, [.017 * s, .016 * s, .009 * s], n)

    def palm(self, key, c, out, nrm, s=1., spread=.32, curl=.03, n=5, thumb=1):
        """Open hand reaching along `out`, palm facing nrm."""
        c, out = V(c), V(out).normalized()
        nrm = V(nrm)
        nrm = (nrm - out * nrm.dot(out)).normalized()
        side = out.cross(nrm)
        rot = Matrix((side, out, nrm)).transposed()
        self.ball(key, c, (.040 * s, .044 * s, .021 * s), 8, 5, rot)
        for i in range(4):
            a = (i - 1.5) * spread
            d = out * cos(a) + side * sin(a)
            base = c + out * (.026 * s) + side * ((i - 1.5) * .021 * s)
            long = (.056, .066, .064, .050)[i] * s
            self.sweep(key, [base, base + d * long * .55 + nrm * (curl * .25 * s), base + d * long + nrm * (curl * s)],
                       [.0145 * s, .0135 * s, .007 * s], n)
        d = (side * -thumb + out * .55).normalized()
        self.sweep(key, [c + d * (.02 * s), c + d * (.056 * s) + nrm * (.012 * s), c + d * (.078 * s) + nrm * (.03 * s)],
                   [.017 * s, .0155 * s, .008 * s], n)


def curve(pts, count):
    """Catmull-Rom through every point."""
    pts = [V(p) for p in pts]
    out = []
    for q in np.linspace(0, len(pts) - 1, count):
        i = min(int(q), len(pts) - 2)
        t = float(q - i)
        a, b, c, d = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


# ------------------------------------------------------------------ realisation

def shade(tree, points, normals, reach):
    """Openness of each point, 0 buried to 1 clear."""
    rng = np.random.default_rng(4)
    dirs = rng.normal(size=(28, 3))
    dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
    dirs = [V(d) for d in dirs]
    out = []
    for p, n in zip(points, normals):
        o, free = p + n * .006, 0.
        for d in dirs:
            r = (d + n * 1.02).normalized()
            hit = tree.ray_cast(o, r, reach)
            free += 1 if hit[0] is None else (hit[3] / reach) ** .7
        out.append(free / len(dirs))
    return np.array(out)


def link(ob):
    bpy.context.collection.objects.link(ob)
    return ob


def fuse(name, part):
    """Voxel union, relax and reduce the loose volumes of a sculpt."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([bc(p) for p in part['v']], [], part['f'])
    ob = link(bpy.data.objects.new(name, me))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    mod = ob.modifiers.new('fuse', 'REMESH')
    mod.mode, mod.voxel_size = 'VOXEL', part['voxel']
    mod = ob.modifiers.new('relax', 'SMOOTH')
    mod.factor, mod.iterations = .5, part.get('relax', 6)

    def bake():
        dg = bpy.context.evaluated_depsgraph_get()
        new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        ob.data = new
        return new
    me = bake()
    have = sum(len(p.vertices) - 2 for p in me.polygons)
    mod = ob.modifiers.new('reduce', 'DECIMATE')
    mod.ratio = min(1, part['tris'] / have)
    mod.use_collapse_triangulate = True
    bake().name = name
    return ob


def skin(ob, part, tree):
    """Unwrap a sculpt and paint it texel by texel from position, normal and occlusion."""
    me = ob.data
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(72), island_margin=.006)
    bpy.ops.object.mode_set(mode='OBJECT')
    size = part.get('size', 512)
    pos = np.array([gd(v.co) for v in me.vertices])
    nor = np.array([gd(v.normal) for v in me.vertices])
    occ = shade(tree, [v.co.copy() for v in me.vertices], [v.normal.copy() for v in me.vertices], part.get('reach', .3))
    attr = np.concatenate([pos, nor, occ[:, None]], 1)
    buf = np.zeros((size, size, 7))
    hit = np.zeros((size, size), bool)
    me.calc_loop_triangles()
    uvs = me.uv_layers.active.data
    for tri in me.loop_triangles:
        p = np.array([uvs[i].uv for i in tri.loops]) * size - .5
        lo = np.maximum(np.floor(p.min(0)).astype(int) - 1, 0)
        hi = np.minimum(np.ceil(p.max(0)).astype(int) + 2, size)
        yy, xx = np.mgrid[lo[1]:hi[1], lo[0]:hi[0]]
        e1, e2 = p[1] - p[0], p[2] - p[0]
        det = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(det) < 1e-9:
            continue
        qx, qy = xx - p[0][0], yy - p[0][1]
        b = (qx * e2[1] - qy * e2[0]) / det
        c = (e1[0] * qy - e1[1] * qx) / det
        a = 1 - b - c
        ok = (a > -.02) & (b > -.02) & (c > -.02)
        w = np.stack((a, b, c), -1)[ok]
        buf[lo[1]:hi[1], lo[0]:hi[0]][ok] = w @ attr[list(tri.vertices)]
        hit[lo[1]:hi[1], lo[0]:hi[0]] |= ok
    for _ in range(10):
        for ax, st in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near = np.roll(hit, st, ax) & ~hit
            buf[near] = np.roll(buf, st, ax)[near]
            hit |= near
    P, N, A = buf[..., :3], buf[..., 3:6], buf[..., 6]
    col, rough = part['paint'](P, N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-6), A)
    col[~hit] = col[hit].mean(0)
    rough = np.where(hit, rough, .8)
    if size > 512:
        rough = rough[::2, ::2]
    me.materials.clear()
    me.materials.append(pbr(ob.name + ' hide', col, orm(rough, np.zeros_like(rough))))


def noise(P, f, seed=0.):
    x, y, z = (P[..., i] * f for i in range(3))
    s = seed * 3.1
    return (np.sin(x * 1.3 + 2.1 * np.sin(y * .9 + s) + s) + np.sin(y * 1.7 + 1.7 * np.sin(z * 1.1 - s) + 2 * s)
            + np.sin(z * 1.5 + 1.9 * np.sin(x * .8 + 2 * s) - s)) / 3


def atlas(asset):
    size, tile = 512, 128
    col, h = np.zeros((size, size, 3)), np.zeros((size, size))
    ro, me = np.ones((size, size)), np.zeros((size, size))
    for i, (kind, inks) in enumerate(asset.tiles.values()):
        at = np.s_[i // 4 * tile:i // 4 * tile + tile, i % 4 * tile:i % 4 * tile + tile]
        col[at], h[at], ro[at], me[at] = swatch(kind, inks, tile, i + 3)
    return pbr('Folk paint', col, orm(ro, me), relief(h, .5))


def lamp(asset):
    """2x2 emissive tiles. Deep at the foot, pale at the crown."""
    tile = 64
    img = np.zeros((tile * 2, tile * 2, 3))
    y, x = np.mgrid[:tile, :tile] / (tile - 1)
    for i, (kind, inks) in enumerate(asset.glows.values()):
        col = ramp(.12 + .86 * y ** 1.2, inks)
        if kind == 'circuit':
            d = np.hypot(x - .5, y - .5) * 2
            col = ramp(.40 + .35 * y - .2 * d, inks)
            trace = np.zeros_like(x, bool)
            for a, lo, hi in ((.3, .1, .62), (.5, .42, .95), (.7, .2, .75)):
                trace |= (np.abs(x - a) < .026) & (y > lo) & (y < hi)
            for b, lo, hi in ((.62, .3, .5), (.42, .5, .7), (.75, .7, .95), (.2, .08, .3)):
                trace |= (np.abs(y - b) < .026) & (x > lo) & (x < hi)
            for a, b in ((.3, .1), (.5, .95), (.7, .2), (.95, .75), (.08, .2), (.5, .42)):
                trace |= np.hypot(x - a, y - b) < .06
            col[trace] = rgb(inks.split()[2])
            col[d > .93] = rgb(inks.split()[0])
        img[i // 2 * tile:i // 2 * tile + tile, i % 2 * tile:i % 2 * tile + tile] = col
    return pbr('Lumen', img, glow=asset.glow)


def build(asset):
    objs = []
    for name, part in asset.sculpts.items():
        objs.append((fuse(name, part), part, True))
    for name, part in asset.nodes.items():
        me = bpy.data.meshes.new(name)
        me.from_pydata([bc(p) for p in part['v']], [], part['f'])
        objs.append((link(bpy.data.objects.new(name, me)), part, False))
    verts, polys = [], []
    for ob, _, _ in objs:
        ob.data.update()
        b = len(verts)
        verts += [v.co.copy() for v in ob.data.vertices]
        polys += [tuple(b + i for i in p.vertices) for p in ob.data.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    paint, glow = atlas(asset), lamp(asset)
    sheets = {k: pbr(k, *fn()) for k, fn in asset.sheets.items()}
    tiles, lights = list(asset.tiles), list(asset.glows)
    for ob, part, fused in objs:
        me = ob.data
        if fused:
            skin(ob, part, tree)
        else:
            occ = shade(tree, [v.co.copy() for v in me.vertices], [v.normal.copy() for v in me.vertices], .22)
            slots, layer = {}, me.uv_layers.new(name='UVMap').data
            for poly, uv, key in zip(me.polygons, part['uv'], part['k']):
                mat = sheets.get(key) or (glow if key in asset.glows else paint)
                if mat not in slots:
                    slots[mat] = len(slots)
                    me.materials.append(mat)
                poly.material_index = slots[mat]
                for li, vi, (s, t) in zip(poly.loop_indices, poly.vertices, uv):
                    if key in sheets:
                        pass
                    elif key in asset.glows:
                        i = lights.index(key)
                        s, t = (i % 2 + .06 + .88 * s) / 2, (i // 2 + .06 + .88 * t) / 2
                    else:
                        i = tiles.index(key)
                        if asset.tiles[key][0] not in ('floppy', 'tape', 'roll', 'stripe'):
                            t *= .30 + .70 * smooth(.12, .85, occ[vi])
                        s, t = (i % 4 + .035 + .93 * s) / 4, (i // 4 + .035 + .93 * t) / 4
                    layer[li].uv = (s, t)
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        if not fused:
            me.set_sharp_from_angle(angle=radians(44))
        me.update()
    # Stand on the floor at the briefed height, then move every node to its pivot.
    ys = [v.co.z for ob, _, _ in objs for v in ob.data.vertices]
    lo, k = min(ys), asset.height / (max(ys) - min(ys))
    count = 0
    for ob, part, _ in objs:
        at = (bc(part['pivot']) - V((0, 0, lo))) * k if part['pivot'].length else V((0, 0, 0))
        ob.data.transform(Matrix.Translation(-at) @ Matrix.Scale(k, 4) @ Matrix.Translation((0, 0, -lo)))
        ob.location = at
        ob.data.calc_loop_triangles()
        n = len(ob.data.loop_triangles)
        count += n
        print(f'   {ob.name:<16}{n:>6}')
    print(f'{asset.name}: {count} tris, scale {k:.3f}', flush=True)
    assert BUDGET[0] <= count <= BUDGET[1], (asset.name, count)
    bpy.ops.object.select_all(action='SELECT')
    OUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(OUT / (asset.name + '.glb')), export_format='GLB', use_selection=True,
                              export_yup=True, export_lights=False, export_cameras=False, export_animations=False,
                              export_materials='EXPORT', export_image_format='AUTO')


# ------------------------------------------------------------------ shared wizard parts

class Cloak:
    """Open-fronted pleated bell. at(t, u): t climbs from hem to collar, u runs round the back."""

    def __init__(self, prof, gap, pleats, amp, sz=.9, hem=None):
        self.ys, self.rs = zip(*prof)
        self.gap, self.pleats, self.amp, self.sz, self.hem = gap, pleats, amp, sz, hem

    def at(self, t, u, out=0.):
        q = t * (len(self.ys) - 1)
        y, r = (float(np.interp(q, range(len(self.ys)), s)) for s in (self.ys, self.rs))
        g = self.gap[1] + (self.gap[0] - self.gap[1]) * (1 - t) ** 1.6
        a = g + (tau - 2 * g) * u
        k, fade = self.pleats, (1 - t) ** .9
        r *= 1 + self.amp * fade * (.62 * cos(k * a) + .38 * cos((k + 3) * a + 1.3))
        if self.hem:
            y += self.hem(a) * max(0, 1 - 4 * t)
        r += out
        return V((r * sin(a), y, r * self.sz * cos(a)))

    def draw(self, A, key, cols, rows):
        A.grid(key, [[self.at(j / rows, i / cols) for i in range(cols + 1)] for j in range(rows + 1)], False)

    def pipe(self, A, key, cols, rows, r=.011, hem=True):
        if hem:
            A.sweep(key, [self.at(0, i / cols) for i in range(cols + 1)], r, 4)
        for u in (0, 1):
            A.sweep(key, [self.at(j / rows, u) for j in range(rows + 1)], r, 4)


def sleeve(A, key, trim, inner, skin_key, path, radii, n=12, deep=.09):
    path = curve(path, 6)
    d = (path[-1] - path[-2]).normalized()
    A.sweep(key, path, radii, n, up=Y, flat=.9, caps=False, v=(.05, .95))
    end, r = path[-1], radii[-1]
    A.sweep(inner, [end - d * .002, end - d * deep], [r * .97, r * .35], n, up=Y, flat=.9)
    A.torus(trim, end, r, .011, d, n, 4, up=Y, ratio=.9)
    A.sweep(skin_key, [end - d * deep, end + d * .035], [.03, .027], 7)
    return end + d * .035, d


def boots(A, key, sole, x=.105, z=.12, s=1.):
    for k in (-1, 1):
        A.ball(key, (k * x, .062 * s, z + .015), (.074 * s, .066 * s, .115 * s), 9, 5)
        A.lathe(sole, [(0, .068 * s), (.022 * s, .076 * s)], 9, (k * x, 0, z + .015), sz=1.5, caps=True)
        A.sweep(key, [(k * x, .05, z - .05), (k * x * .95, .24, z - .09)], [.06 * s, .055 * s], 8)


def visage(A, void, eye, y, z=.165, gap=.062, size=(.026, .040, .016), tilt=0.):
    """The trio share one face: a pool of shadow and two tall lamps."""
    A.node('EyesGlow', (0, y, 0))
    for k in (-1, 1):
        rot = Matrix.Rotation(k * tilt, 3, 'Z') @ Matrix.Rotation(k * .3, 3, 'Y')
        A.ball(eye, (k * gap, y, z), size, 8, 5, rot, v=(.3, 1))


def silk(inks, metal_inks, seed, motif, folds=13):
    """Embroidered cloth sheet. motif(u, v, fill) draws thread as signed distances."""
    def paint():
        n = 512
        v, u = np.indices((n, n)) / n
        x = u + .005 * np.sin(v * 7 + u * 29) + .003 * np.cos(v * 15 - u * 44)
        q = .34 + .24 * v + .13 * np.sin(folds * tau * x) + .06 * np.sin((2 * folds + 1) * tau * x + v * 10)
        q += .03 * np.sin(92 * tau * x + v * 26) + .02 * np.cos(123 * tau * x - v * 8)
        q -= .22 * smooth(.86, 1., v)
        ink = np.zeros_like(q)

        def fill(d, soft=420):
            np.maximum(ink, np.clip(.5 - d * soft, 0, 1), out=ink)
        motif(u, v, fill)
        thread = ramp(.52 + .2 * np.cos(u * 780 + v * 280) + .16 * np.sin(v * 22), metal_inks)
        col = ramp(q, inks)
        col += (thread - col) * ink[..., None]
        return col, orm(.84 - .40 * ink, .45 * ink), relief(q * 3 + 1.1 * ink, .55)
    return paint


def spark(u, v, cu, cv, r, asp=2.1):
    """Four-point star, signed distance in v units."""
    dx, dy = np.abs(u - cu) * asp + 1e-6, np.abs(v - cv) + 1e-6
    return ((dx / r) ** .62 + (dy / r) ** .62 - 1) * r * .7


def stroke(u, v, a, b, w, asp=2.1):
    px, py = (u - a[0]) * asp, v - a[1]
    bx, by = (b[0] - a[0]) * asp, b[1] - a[1]
    t = np.clip((px * bx + py * by) / (bx * bx + by * by + 1e-9), 0, 1)
    return np.hypot(px - bx * t, py - by * t) - w


def blade(u, v, c, ang, length, width, asp=2.1):
    """Leaf shape growing from c."""
    px, py = (u - c[0]) * asp, v - c[1]
    s, t = px * cos(ang) + py * sin(ang), -px * sin(ang) + py * cos(ang)
    k = np.clip(s / length, 0, 1)
    d = np.abs(t) - width * np.sin(pi * k ** .75)
    return np.where((s > 0) & (s < length), np.where(np.abs(t) < .0016, .004, d), .05)


# ------------------------------------------------------------------ 1. the herbalist

def fern_embroidery(u, v, fill):
    fill(np.abs(v - .028) - .007)
    wave = .125 + .030 * np.sin(u * tau * 9)
    fill(np.abs(v - wave) - .0036)
    for i in range(36):
        cu = (i + .5) / 36
        cv = .125 + .030 * sin(cu * tau * 9)
        up = 1 if i % 2 else -1
        fill(blade(u, v, (cu, cv), up * (1.0 + .25 * sin(i)), .062, .015))
    # A tall fern on the back, two smaller at the front panels.
    for cu, base, tall in ((.5, .20, .44), (.13, .20, .27), (.87, .20, .27), (.31, .20, .20), (.69, .20, .20)):
        fill(stroke(u, v, (cu, base), (cu, base + tall), .0034))
        rows = int(tall / .042)
        for j in range(rows):
            y = base + .02 + j * .042
            size = .105 * (1 - j / rows) ** .8 * (tall / .44) ** .5 + .018
            for s in (.62, pi - .62):
                fill(blade(u, v, (cu, y), s, size, size * .17))


def herbalist():
    A = Asset('wizard_herbalist_v4', 1.72, dict(
        cap=('spots', '1c3a22 4a7a34 f0e6b0'), gill=('gills', '4a3322 b58a5e f7dfae'),
        moss=('cloth', '1d3b1e 5f8f33 bcd65c'), leaf=('leaf', '1a4a2a 4b9a3e c9e66a'),
        pale=('leaf', '2f5a2a 8fb83e f1ee8c'), robe=('cloth', '2a1a20 5a3a34 9a6c4c'),
        wood=('wood', '2e1a1c 7a4a30 c98f58'), bark=('leather', '2a1820 5c3428 96603c'),
        weave=('weave', '5a3420 b98346 f3cf86'), brass=('metal', '6e3a18 d99a3a ffe9a0'),
        skin=('skin', '7a4030 cf8f68 f3c79a'), void=('skin', '05030c 0b0716 140d22'),
        scarf=('cloth', '6a2a1c c2602c f3a854'), petal=('leaf', '4a2a6e a86ad0 f3c6ff'),
        stem=('skin', '8a7458 dcc9a0 fff4d8')),
        dict(amber=('grad', 'ff8a14 ffc040 fff0b0'), cyan=('grad', '0a9ad0 2ce6ff d8ffff'),
             bloom=('grad', '18b04a 5cff6a e8ffc0')),
        dict(Cloak=silk('0e2618 28603a 6fa24a', '7a7a2a cfd05a fbf6b4', 5, fern_embroidery, 11)))
    A.node('Body')
    boots(A, 'bark', 'void', .10, .13)
    A.lathe('robe', [(.05, .33), (.10, .335), (.35, .27), (.62, .22), (.86, .15)], 18, sz=.88,
            fn=lambda a, j, r, y: (r * (1 + .05 * cos(9 * a) * (1 - j / 4)), y + (.05 * max(0, cos(a)) ** 3 if j < 2 else 0)))
    long = Cloak([(.045, .43), (.12, .415), (.28, .365), (.46, .315), (.64, .265), (.78, .205), (.87, .13)],
                 (.62, .16), 9, .075, .92, lambda a: .022 * sin(7 * a))
    long.draw(A, 'Cloak', 44, 8)
    long.pipe(A, 'brass', 44, 8, .009)
    # Middle layer, cut in leaf points.
    k = 11
    rows = []
    for y, r, drop in ((.44, .372, .115), (.53, .345, .035), (.67, .292, 0), (.80, .215, 0), (.885, .135, 0)):
        rows.append([V((r * sin(a) * (1 + .02 * cos(k * a)), y - drop * (1 - abs(cos(k * a / 2)) ** .8) + drop * .3,
                        r * .94 * cos(a) * (1 + .02 * cos(k * a))))
                     for i in range(45) for a in [.42 + (tau - .84) * i / 44]])
    A.grid('moss', rows, False, v=(.95, .2))
    A.sweep('brass', rows[0], .007, 3)
    # Shoulder mantle of real leaves, two courses.
    for course, (n, y, r, length, w, key) in enumerate(((15, .815, .205, .20, .15, 'leaf'), (12, .875, .150, .165, .125, 'pale'))):
        for i in range(n):
            a = tau * (i + .5 * course) / n
            d = V((sin(a), 0, cos(a) * .95))
            s = 1 + .13 * sin(i * 2.4 + course)
            A.leaf(key, d * r + Y * y, d * (r + .125 * s) + Y * (y - length * s * .82), d + Y * .55, w * s, .028)
    for i, (r, y, thick) in enumerate(((.150, .895, .038), (.128, .930, .033))):
        A.torus('scarf', (0, y, .012), r, thick, Y + X * (.12 - .2 * i), 16, 6, flat=.8)
    A.star('brass', (0, .845, .232), .058, .016, 5, .5)
    A.gem('leaf', (0, .845, .245), (.018, .024, .012))
    A.node('Head', (0, .93, 0))
    A.ball('void', (0, 1.02, .01), (.172, .150, .160), 14, 7)
    visage(A, 'void', 'amber', 1.02, .158)

    # Hat: drooping mushroom brim that remembers it is a witch hat.
    A.node('Hat', (0, 1.10, 0))

    def wobble(a, j, r, y):
        k = max(0, 1 - j / 5)
        return r * (1 + .035 * k * sin(3 * a + .7)), y - .040 * k * cos(2 * a + .3) + .018 * k * sin(5 * a)
    A.lathe('gill', [(1.125, .17, 0, .01), (1.150, .33), (1.105, .470)], 28, fn=lambda a, j, r, y: wobble(a, 0, r, y) if j == 2 else (r, y), v=(.1, 1))
    A.lathe('cap', [(1.105, .470), (1.128, .497), (1.175, .487), (1.235, .425), (1.290, .335), (1.345, .250, 0, -.005),
                    (1.42, .188, .008, -.012), (1.50, .140, .024, -.026), (1.575, .098, .052, -.040),
                    (1.635, .066, .092, -.046), (1.668, .040, .142, -.044), (1.655, .016, .182, -.038), (1.64, 0, .195, -.035)],
            28, fn=wobble, v=(.05, 1))
    A.lathe('scarf', [(1.338, .262), (1.352, .280), (1.400, .222, .006, -.01), (1.408, .198, .006, -.01)], 18)
    for i in range(9):
        a = tau * i / 9 + .3
        d = V((sin(a), 0, cos(a)))
        A.leaf('leaf' if i % 2 else 'pale', d * .245 + Y * 1.365, d * (.40 + .03 * sin(i * 3)) + Y * (1.335 + .05 * (i % 2)),
               d + Y * 1.3, .115, .03)
    # Toadstools settled on the brim.
    for x, z, y, s in ((-.30, .22, 1.245, 1.), (-.375, .12, 1.215, .66), (.29, -.20, 1.25, .8)):
        A.sweep('stem', [(x, y - .03, z), (x * 1.03, y + .055 * s, z * 1.03)], [.017 * s, .012 * s], 6)
        A.lathe('scarf', [(y + .045 * s, .02 * s), (y + .040 * s, .052 * s), (y + .068 * s, .044 * s), (y + .088 * s, 0)],
                9, (x * 1.03, 0, z * 1.03), v=(.2, 1))
    A.node('SporeGlow', (0, 1.10, 0))
    berries = []
    for i, a in enumerate((-.95, -.62, .50, .86, 1.25, 2.2, 3.0, 3.9, 4.6)):
        r, y = wobble(a, 0, .470, 1.108)
        drop = .045 + .05 * abs(sin(i * 2.3))
        p = V((r * sin(a), y, r * cos(a)))
        berries.append((p, drop))
        A.ball('cyan', p - Y * (drop + .012), (.021, .024, .021), 7, 4)
    for x, y, z in ((.12, 1.405, .235), (.155, 1.375, .225), (.105, 1.365, .262)):
        A.ball('cyan', (x, y, z), .023, 7, 4)
    A.node('Hat')
    for p, drop in berries:
        A.sweep('leaf', [p + Y * .004, p - Y * drop], .0045, 3)

    # Staff: roots, a gnarled trunk and a crook that shelters the bloom.
    fx, fz = -.505, .175
    A.node('Staff', (fx, 0, fz))
    spine = [(0, .02, 0), (.014, .22, .008), (-.014, .46, -.004), (.012, .72, .008), (-.010, .96, 0), (-.006, 1.18, -.004),
             (-.065, 1.38, 0), (-.050, 1.56, .004), (.060, 1.640, .006), (.165, 1.575, .008), (.175, 1.455, .012), (.105, 1.405, .016)]
    A.sweep('wood', [(fx + x, y, fz + z) for x, y, z in spine],
            [.040, .031, .034, .028, .032, .036, .034, .030, .027, .022, .016, .007], 8, 30,
            bump=lambda i, a: .13 * sin(2 * a + i * .9) + .09 * sin(3 * a - i * 1.4))
    for i in range(5):
        a = tau * i / 5 + .4
        d = V((sin(a), 0, cos(a)))
        o = V((fx, 0, fz))
        A.sweep('wood', [o + Y * .20 + d * .012, o + Y * .085 + d * .042, o + Y * .018 + d * .085, o + Y * .010 + d * .125],
                [.012, .019, .015, .004], 5)
    vine = [V((fx, 0, fz)) + V((.040 * cos(q * 5.2), .80 + q * .42, .040 * sin(q * 5.2))) for q in np.linspace(0, 1.35, 15)]
    A.sweep('leaf', vine, .0065, 4)
    for i in (3, 6, 9, 12):
        d = (vine[i] - V((fx, vine[i].y, fz))).normalized()
        A.leaf('pale', vine[i], vine[i] + d * .085 + Y * .035, Y + d * .2, .055, .012)
    A.sweep('wood', [(fx - .02, 1.30, fz), (fx - .115, 1.36, fz + .01), (fx - .135, 1.42, fz)], [.018, .012, .003], 5)
    b = V((fx + .072, 1.468, fz + .012))
    for ring, (n, out, up, size, w) in enumerate(((6, .090, .012, 1, .062), (5, .055, .058, 1, .050))):
        for i in range(n):
            a = tau * (i + ring * .5) / n
            d = V((sin(a), 0, cos(a)))
            A.leaf('petal', b - Y * .035 + d * .012, b + d * out + Y * (up - .01), Y - d * .3, w, -.016, .10, v=(.15, 1))
    A.sweep('leaf', [(fx + .105, 1.405, fz + .016), b - Y * .055, b - Y * .02], [.008, .012, .022], 6)
    A.node('BloomGlow', b)
    A.ball('bloom', b + Y * .022, (.040, .048, .040), 9, 6)
    for i in range(5):
        a = tau * i / 5
        A.gem('bloom', b + V((.10 * sin(a), .055 + .045 * (i % 2), .10 * cos(a))), (.008, .012, .008))

    A.node('ArmR', (-.19, .80, .02))
    at, d = sleeve(A, 'moss', 'brass', 'robe', 'skin', [(-.15, .82, .02), (-.275, .745, .05), (-.375, .700, .115)],
                   [.085, .098, .100, .106, .118, .136])
    A.grip('skin', (fx, .690, fz), Y, (.85, .05, -.42), .031, 1.12)
    A.sweep('skin', [at, (fx + .058, .692, fz - .022)], [.027, .028], 7)
    A.node('ArmL', (.19, .80, .02))
    at, d = sleeve(A, 'moss', 'brass', 'robe', 'skin', [(.15, .82, .02), (.285, .735, .045), (.355, .625, .130)],
                   [.085, .098, .102, .108, .118, .134])
    A.palm('skin', at + d * .03, d + Z * .4, (-.2, -1, .1), 1.1, .22, .04, thumb=-1)

    # Woven satchel on the hip, stuffed with cuttings.
    A.node('Satchel', (.36, .56, .12))
    rot = Matrix.Rotation(.62, 3, 'Y') @ Matrix.Rotation(-.06, 3, 'Z')
    c = V((.345, .415, .215))
    A.box('weave', c, (.205, .180, .095), rot, .03)
    A.box('bark', c + rot @ V((0, .052, .012)), (.215, .092, .102), rot, .02)
    A.gem('brass', c + rot @ V((0, .012, .068)), (.017, .021, .010), rot)
    strap = [(.36, .50, .17), (.30, .62, .245), (.17, .76, .275), (0, .875, .20), (-.13, .925, .06)]
    A.ribbon('bark', curve(strap, 9), .034, lambda p: V((p.x, .25, p.z)), .005)
    for i in range(6):
        o = c + rot @ V((-.07 + .028 * i, .085, -.012))
        tip = o + rot @ V((-.05 + .021 * i, .115 + .03 * (i % 2), .035 * cos(i * 2)))
        A.leaf(('leaf', 'pale', 'petal')[i % 3], o, tip, Z + X * .3, .044, .012)
    return A


# ------------------------------------------------------------------ 2. the astromancer

def star_chart(u, v, fill):
    fill(np.abs(v - .030) - .008)
    fill(np.abs(v - .072) - .0028)
    fill(np.abs(v - .115 - .015 * np.cos(tau * u * 26)) - .0028)
    asp = 2.1
    # The sun fills the back panel.
    du, dv = (u - .5) * asp, v - .43
    r, a = np.hypot(du, dv), np.arctan2(dv, du)
    fill(np.abs(r - .074) - .006)
    fill(r - .046)
    fill(np.abs(r - .196) - .0032)
    saw = np.abs((a / tau * 12) % 1 - .5) * 2
    fill(np.where((r > .088) & (r < .185), (.42 - saw) * -.05 + (r - .088) * .24 - .014, .05))
    pts = {0: (.12, .30), 1: (.17, .42), 2: (.11, .53), 3: (.21, .60), 4: (.27, .47), 5: (.29, .28)}
    for mirror in (False, True):
        q = {i: (1 - p[0], p[1] - .02) if mirror else p for i, p in pts.items()}
        for i, j in ((0, 1), (1, 2), (1, 4), (4, 3), (4, 5)):
            fill(stroke(u, v, q[i], q[j], .0018))
        for i, p in q.items():
            fill(spark(u, v, *p, .046 if i in (1, 4) else .031))
    for i in range(18):
        fill(spark(u, v, (i + .5) / 18, .175 + .02 * (i % 2), .030 if i % 2 else .019))
    for i in range(16):
        fill(spark(u, v, (i * .618) % 1, .70 + .17 * ((i * .37) % 1), .018))


def astromancer():
    A = Asset('wizard_astromancer_v4', 1.82, dict(
        wine=('velvet', '3a0a22 9a1c3c e8583e'), blue=('velvet', '10104a 2a3cae 6c8cf2'),
        brass=('metal', '74380f e8a030 fff0a8'), gold=('metal', '9a5418 ffc23e fffad0'),
        robe=('cloth', '0c0c38 24309a 5c78e6'), lining=('cloth', '2c0a28 6a1a48 a83c5c'),
        wood=('wood', '24101e 5a2430 9c4c40'), hide=('leather', '1e1020 4a2436 7a4448'),
        skin=('skin', '6a3830 b87858 e8b48a'), void=('skin', '05030c 0b0716 140d22'),
        trim=('stripe', '3a1040 7a2060 ffd060')),
        dict(sun=('grad', 'ff9a10 ffd040 fffad0'), ice=('grad', '2a6aff 6ac8ff f0ffff')),
        dict(Cloak=silk('30061e 8c1838 e0583c', '8a4a12 f5b83a fff4b0', 9, star_chart, 13)))
    A.node('Body')
    boots(A, 'hide', 'void', .092, .12)
    A.lathe('robe', [(.05, .30), (.11, .305), (.40, .235), (.66, .195), (.88, .14)], 18, sz=.88,
            fn=lambda a, j, r, y: (r * (1 + .05 * cos(9 * a) * (1 - j / 4)), y + (.05 * max(0, cos(a)) ** 3 if j < 2 else 0)))
    # Gold-edged stole hanging down the opening.
    A.ribbon('trim', [(0, .20, .285), (0, .42, .222), (0, .64, .190), (0, .82, .165)], .085, Z, .006)
    A.gem('gold', (0, .185, .292), (.036, .046, .012))
    bell = Cloak([(.035, .42), (.11, .400), (.28, .335), (.47, .280), (.66, .232), (.80, .182), (.90, .115)],
                 (.60, .15), 10, .070, .92)
    bell.draw(A, 'Cloak', 46, 8)
    bell.pipe(A, 'gold', 46, 8, .012)
    # Eight-pointed shoulder mantle.
    k, rows = 8, []
    for y, r, drop in ((.735, .290, .120), (.790, .272, .02), (.855, .218, 0), (.915, .125, 0)):
        rows.append([V((r * sin(a), y - drop * (1 - abs(((a * k / tau) % 1) - .5) * 2) + drop * .5, r * .94 * cos(a)))
                     for i in range(32) for a in [tau * i / 32 + pi / 8]])
    A.grid('blue', rows, True, v=(1, .25))
    A.torus('gold', (0, .925, 0), .118, .014, Y, 14, 4)
    A.grid('gold', [[p + V((p.x, 0, p.z)).normalized() * o + Y * h for p in rows[0]] for o, h in
                    ((-.004, .006), (.010, -.010), (.012, .010), (0, .018))])
    for i in range(8):
        a = tau * (i + .0) / 8
        A.star('gold', (.262 * sin(a), .800, .262 * .94 * cos(a)), .030, .010, 4, .34, V((cos(a), 0, -sin(a))), V((sin(a) * -.35, 1, cos(a) * -.35)))
    # Tall collar standing open behind the head.
    fan = lambda a, j, r, y: (r, y + (0, .045, .075)[j] * -cos(a) + .012 * j * cos(8 * a))
    prof = [(.905, .125), (.985, .190), (1.045, .248)]
    A.lathe('lining', prof, 18, fn=fan, arc=(.95, tau - .95), v=(.2, 1))
    A.lathe('wine', [(y - .004, r + .012) for y, r in prof], 18, fn=fan, arc=(.95, tau - .95), v=(.2, .9))
    top = []
    for i in range(19):
        a = .95 + (tau - 1.9) * i / 18
        r, y = fan(a, 2, .254, 1.045)
        top.append((r * sin(a), y, r * cos(a)))
    A.sweep('gold', top, .010, 4)
    A.star('gold', (0, .865, .245), .072, .022, 8, .55)
    A.node('Head', (0, .93, 0))
    A.ball('void', (0, 1.02, .01), (.160, .150, .152), 14, 7)
    visage(A, 'void', 'sun', 1.025, .150, .058, (.021, .044, .016), -.16)

    # Spire hat: panelled, banded, with a wing-swept brim.
    A.node('Hat', (0, 1.11, 0))

    def wing(a, j, r, y):
        k = (1, 1, .5, 0)[min(j, 3)]
        return r * (1 + .05 * k * cos(2 * a + pi)), y + k * (.050 * sin(a) ** 2 - .030 * cos(a) ** 2)
    A.lathe('lining', [(1.125, .155), (1.112, .390)], 26, fn=lambda a, j, r, y: wing(a, 0, r, y) if j else (r, y))
    cone = [(1.112, .390), (1.126, .392), (1.140, .285), (1.158, .182), (1.27, .150), (1.39, .118, 0, -.004),
            (1.51, .086, .004, -.010), (1.62, .057, .012, -.018), (1.71, .030, .022, -.024), (1.765, .010, .028, -.026)]
    A.lathe(lambda j: 'wine' if j < 4 or j in (6, 8) else 'blue' if j in (5, 7) else 'wine', cone, 24, fn=wing, v=(.15, 1))
    A.lathe('gold', [(1.112, .386), (1.106, .398), (1.119, .404), (1.130, .392)], 26, fn=lambda a, j, r, y: wing(a, 0, r, y))
    A.lathe('blue', [(1.160, .190), (1.168, .200), (1.232, .176), (1.236, .162)], 18)
    for y, r, z in ((1.163, .199, 0), (1.236, .176, 0), (1.39, .120, -.004), (1.51, .088, -.010), (1.62, .060, -.018)):
        A.torus('gold', (.0 if y < 1.5 else .008, y, z), r, .0095 if y < 1.3 else .007, Y, 18, 4)
    # Gilt seams and a sunburst at the brow.
    for i in range(6):
        a = tau * i / 6 + pi / 6
        A.sweep('gold', [(r * 1.02 * sin(a) + (o[0] if o else 0), y, r * 1.02 * cos(a) + (o[1] if o else 0))
                         for y, r, *o in cone[3:9]], [.007, .007, .006, .006, .005, .004], 3)
    A.star('gold', (0, 1.208, .196), .062, .018, 8, .5)
    A.node('StarGlow', (0, 1.77, -.026))
    A.star('sun', (.028, 1.785, -.026), .040, .014, 4, .36, tall=1.35)
    A.ball('sun', (0, 1.208, .212), .017, 7, 4)

    c = V((0, 1.435, -.005))
    A.node('Halo', c)
    tilt = V((.16, 1, .30)).normalized()
    A.torus('brass', c, .305, .0125, tilt, 40, 5)
    A.torus('gold', c, .262, .006, tilt, 32, 4)
    u = (Z - tilt * Z.dot(tilt)).normalized()
    w = tilt.cross(u)
    for i in range(12):
        a = tau * i / 12
        d = u * cos(a) + w * sin(a)
        if i % 3 == 0:
            A.star('gold', c + d * .335, .040, .012, 4, .36, tilt.cross(d), d)
        else:
            A.sweep('brass', [c + d * .262, c + d * .333], [.0055, .008], 4)
    A.node('PlanetGlow', c)
    for a, r, key in ((.55, .027, 'ice'), (2.75, .021, 'sun'), (4.75, .024, 'ice')):
        A.ball(key, c + (u * cos(a) + w * sin(a)) * .305, r, 9, 6)

    # Astrolabe staff.
    fx, fz = -.490, .170
    A.node('Staff', (fx, 0, fz))
    A.sweep('wood', [(fx, .05, fz), (fx, 1.31, fz)], [.021, .018], 8)
    A.lathe('gold', [(0, .008), (.045, .026), (.10, .030), (.115, .022)], 8, (fx, 0, fz), caps=True)
    for y in (.44, .60, .82, 1.02):
        A.lathe('brass', [(y - .017, .021), (y - .008, .032), (y + .008, .032), (y + .017, .021)], 8, (fx, 0, fz))
    A.sweep('hide', [(fx, .625, fz), (fx, .795, fz)], .0245, 8)
    A.lathe('gold', [(1.24, .019), (1.265, .038), (1.29, .024), (1.325, .050), (1.345, .020)], 8, (fx, 0, fz), caps=True)
    o = V((fx, 1.508, fz))
    face = V((.25, 0, 1)).normalized()
    side = Y.cross(face).normalized()
    A.torus('brass', o, .160, .014, face, 32, 5)
    A.torus('gold', o, .126, .007, face, 26, 4)
    A.torus('gold', o, .142, .0075, (face + side * 1.3 + Y * .5), 26, 4)
    A.torus('brass', o, .110, .0075, (Y + face * .45), 22, 4)
    for i in range(16):
        a = tau * i / 16
        d = side * sin(a) + Y * cos(a)
        if i % 4 == 0 and i != 8:
            A.star('gold', o + d * .192, .036, .012, 4, .38, face.cross(d) * -1, d)
        elif i != 8:
            A.sweep('gold', [o + d * .128, o + d * .160], .0045, 3)
    A.sweep('gold', [o - side * .105 - Y * .06, o + side * .105 + Y * .06], [.004, .008], 4)
    A.node('AstrolabeGlow', o)
    A.ball('sun', o, .037, 10, 6)
    A.star('sun', o, .076, .018, 4, .36, side, Y)

    A.node('ArmR', (-.17, .82, .02))
    at, d = sleeve(A, 'wine', 'gold', 'robe', 'skin', [(-.13, .84, .02), (-.255, .765, .05), (-.355, .720, .110)],
                   [.078, .088, .092, .102, .122, .148])
    A.grip('skin', (fx, .710, fz), Y, (.85, .05, -.42), .0245, 1.08)
    A.sweep('skin', [at, (fx + .050, .712, fz - .022)], [.026, .027], 7)
    A.node('ArmL', (.17, .82, .02))
    at, d = sleeve(A, 'wine', 'gold', 'robe', 'skin', [(.13, .84, .02), (.265, .730, .055), (.375, .745, .185)],
                   [.078, .088, .094, .104, .122, .146])
    A.palm('skin', at + d * .03, d + Y * .15, (-.1, 1, .1), 1.06, .30, .035, thumb=1)
    s = at + d * .055 + Y * .145
    A.node('PalmGlow', s)
    A.star('ice', s, .062, .024, 4, .34, V((1, 0, -.3)), Y, 1.3)
    for i in range(3):
        a = tau * i / 3 + .5
        A.gem('ice', s + V((.082 * cos(a), .028 * sin(2 * a) - .01, .082 * sin(a))), (.009, .013, .009))
    return A


# ------------------------------------------------------------------ 3. the quartermaster

def tailor():
    A = Asset('npc_tailor_quartermaster_v4', 1.68, dict(
        shirt=('cloth', '9a7a68 ecd2a6 fff6da'), vest=('velvet', '2c1240 6c2c80 b868bc'),
        pants=('cloth', '14183c 303c84 5e72c0'), hide=('leather', '3c1c18 8c4a28 d08a4a'),
        pocket=('leather', '4c241a a85c30 e8a660'), skin=('skin', 'a0503c eaa678 ffdcb0'),
        rosy=('skin', 'b84c3c f08464 ffb48c'), hair=('fur', '8a4a2c e8a45c fff0c0'),
        gold=('metal', '8a4a14 f5b83a fff6bc'), iron=('metal', '1c1830 48466c a0a4cc'),
        cap=('velvet', '3c0a2c a01c48 f0586c'), tape=('tape', '3a1a20 f5c84a fff0a8'),
        wine=('stripe', '6a1430 c0304c ffd27a'), teal=('stripe', '0c4450 1f97a0 f3e6b0'),
        ochre=('cloth', '7c4414 e0962c ffe08a'), roll=('roll', '4a1c38 d86a5c ffe6b4')),
        dict(lamp=('grad', 'ff7a10 ffb83a fff2b8'), lens=('grad', '5aa0d0 a8e4ff f4ffff')))
    A.node('Body')
    # Curled boots and short full trousers.
    for k in (-1, 1):
        x = k * .15
        A.sweep('hide', [(x, .07, -.06), (x, .065, .04), (x * 1.12, .062, .15), (x * 1.2, .085, .225), (x * 1.2, .135, .245)],
                [.066, .080, .072, .038, .012], 9, 8, up=Y, flat=1.12)
        A.lathe('iron', [(0, .070), (.020, .080)], 9, (x * 1.05, 0, .03), sz=1.75, caps=True)
        A.sweep('hide', [(x, .06, -.02), (x, .20, -.02)], [.070, .076], 9)
        A.lathe('pocket', [(.172, .080), (.180, .092), (.222, .096), (.228, .080)], 10, (x, 0, -.02))
        A.lathe('pants', [(.20, .082), (.26, .128), (.36, .150), (.48, .140)], 11, (x * .95, 0, 0), sz=1.05)
        A.gem('gold', (x, .200, .078), (.018, .020, .010))
    prof = [(.36, .235), (.42, .312), (.52, .352), (.63, .362), (.74, .342), (.85, .295), (.95, .232), (1.02, .150), (1.05, .09)]

    def belly(y, a, out=0.):
        r = float(np.interp(y, *zip(*prof))) + out
        push = .035 * math.exp(-((y - .60) / .17) ** 2) * max(0, cos(a))
        return V((r * sin(a), y, (r * .92 + push) * cos(a)))
    A.grid(lambda j: 'pants' if j == 0 else 'vest', [[belly(y, tau * i / 24) for i in range(24)] for y, _ in prof])
    # Shirt front showing between vest and apron bib.
    A.grid('shirt', [[belly(y, a, .008) for a in np.linspace(-.62 * w, .62 * w, 7)] for y, w in ((.80, .62), (.90, .85), (.98, 1.1), (1.035, 1.5))], False, v=(.3, 1))

    def patch(key, y0, y1, a0, a1, out, rows=5, cols=8, taper=0., lip=True):
        q = [[belly(y, a * (1 - taper * t), out) for a in np.linspace(a0, a1, cols + 1)]
             for t in np.linspace(0, 1, rows + 1) for y in [y0 + (y1 - y0) * t]]
        A.grid(key, q, False, v=(.15, .95))
        if lip:
            edge = [r[0] for r in q] + q[-1][1:-1] + [r[-1] for r in q[::-1]] + q[0][1:-1][::-1]
            A.sweep('pocket' if key == 'hide' else 'hide', edge + edge[:1], .0075, 4, caps=False)
    patch('hide', .335, .90, -.92, .92, .020, 7, 10, .52)
    patch('pocket', .43, .575, -.66, -.10, .040, 2, 4)
    patch('pocket', .43, .575, .10, .66, .040, 2, 4)
    patch('pocket', .70, .80, -.24, .24, .038, 2, 4)
    A.torus('hide', (0, .625, .012), .384, .022, Y, 22, 5, ratio=1, flat=1.4)
    A.box('gold', belly(.625, 0, .062), (.085, .066, .018), None, .014)
    for s in (-1, 1):
        A.ribbon('hide', curve([belly(.89, s * .43, .022), belly(.97, s * .52, .025), (s * .15, 1.055, .03), (s * .13, 1.0, -.16)], 7), .042,
                 lambda p: V((p.x * .3, .8, p.z)), .005)
        A.gem('gold', belly(.885, s * .42, .034), (.017, .017, .012))
    # Golden shears riding in the hip pocket.
    o = belly(.605, -.38, .062)
    for s in (-1, 1):
        A.torus('gold', o + V((s * .034, .078, -.004)), .029, .0085, V((-.35, .12, 1)), 12, 5, ratio=1.25)
        A.sweep('gold', [o + V((s * .020, .046, 0)), o + V((-s * .004, -.004, .004)), o + V((-s * .012, -.07, .004))], [.010, .013, .007], 5, up=Z, flat=.55)
    A.gem('iron', o + V((0, .004, .014)), (.010, .010, .007))
    # Chalk, thimble and spools in the other pockets.
    for i, (a, key) in enumerate(((.24, 'teal'), (.42, 'ochre'), (.58, 'wine'))):
        p = belly(.590, a, .052)
        A.lathe(key, [(-.03, .021), (.022, .021)], 7, p, caps=True)
        A.lathe('pocket', [(.022, .027), (.034, .027)], 7, p, caps=True)
    A.sweep('shirt', [belly(.79, -.10, .045), belly(.845, -.12, .05)], .010, 5)
    A.sweep('gold', [belly(.79, .05, .045), belly(.85, .07, .05)], [.006, .004], 4)
    # The tape round the neck.
    tape = [belly(.665, .60, .055), belly(.76, .56, .052), belly(.87, .56, .046), belly(.97, .66, .046), V((.165, 1.085, .02)), V((.09, 1.10, -.12)),
            V((-.09, 1.10, -.12)), V((-.165, 1.085, .02)), belly(.97, -.66, .046), belly(.87, -.56, .046), belly(.78, -.56, .052)]
    A.ribbon('tape', curve(tape, 24), .040, lambda p: V((p.x, .5 if p.y > 1.03 else .1, p.z)), .004)

    A.node('Head', (0, 1.06, .02))
    A.ball('skin', (0, 1.205, .035), (.185, .175, .172), 16, 9, v=(.25, 1))
    A.sweep('skin', [(0, 1.02, .0), (0, 1.12, .01)], .095, 9)
    A.ball('skin', (0, 1.205, .222), (.044, .040, .046), 9, 6, v=(.4, 1))
    A.ball('rosy', (0, 1.198, .250), (.026, .022, .020), 7, 4, v=(.3, .9))
    for s in (-1, 1):
        A.ball('rosy', (s * .098, 1.178, .158), (.050, .042, .040), 8, 5, v=(.25, .8))
        A.ball('skin', (s * .188, 1.205, .02), (.028, .048, .034), 7, 5)
        # Eyes folded shut by the smile, brows riding high.
        A.sweep('iron', [(s * (.066 + .032 * cos(q)), 1.232 + .024 * sin(q), .198 - .020 * abs(cos(q)) - (.012 if s * cos(q) * s > .5 else 0)) for q in np.linspace(.05, pi - .05, 6)],
                [.004, .008, .009, .009, .008, .004], 5)
        A.sweep('hair', [(s * .030, 1.283, .203), (s * .078, 1.300, .190), (s * .128, 1.275, .148)], [.010, .017, .006], 6, 5)
        # Moustache in two curls.
        A.sweep('hair', [(s * .006, 1.156, .222), (s * .065, 1.132, .220), (s * .128, 1.122, .186), (s * .182, 1.158, .140), (s * .176, 1.196, .134), (s * .150, 1.188, .152)],
                [.024, .036, .029, .018, .011, .004], 7, 10)
        A.sweep('hair', [(s * .172, 1.275, .06), (s * .186, 1.19, .055), (s * .150, 1.10, .075)], [.022, .034, .018], 6, 5)
    A.ball('hair', (0, 1.075, .140), (.082, .062, .062), 9, 5, v=(.1, .9))
    A.ball('cap', (0, 1.122, .196), (.034, .014, .012), 7, 4, v=(0, .4))
    # Slouched velvet cap with the spectacles parked on its rim.
    A.node('Cap', (0, 1.32, 0))
    tilt = Matrix.Rotation(-.10, 3, 'X') @ Matrix.Rotation(-.07, 3, 'Z')
    A.lathe('gold', [(-.030, .186), (-.024, .200), (.030, .200), (.036, .186)], 20, (0, 1.322, .022), basis=tilt)
    A.lathe('cap', [(.030, .192), (.052, .262, .02, 0), (.098, .296, .036, -.012), (.150, .262, .050, -.022), (.186, .165, .056, -.024), (.194, .045, .056, -.022), (.186, 0, .056, -.022)],
            22, (0, 1.322, .022), basis=tilt, fn=lambda a, j, r, y: (r * (1 + .045 * cos(8 * a) * (j in (1, 2, 3))), y), v=(.1, 1))
    top = V((.055, 1.512, -.005))
    A.ball('gold', top, (.026, .018, .026), 7, 4)
    A.sweep('teal', [(.17, 1.345, .10), (.235, 1.47, .08), (.255, 1.60, .02), (.225, 1.68, -.05)], [.016, .046, .040, .004], 6, 8, up=Z, flat=.22)
    for s in (-1, 1):
        A.torus('gold', (s * .066, 1.336, .238 - .010), .052, .0085, V((s * .22, .12, 1)), 18, 5)
        A.sweep('gold', [(s * .117, 1.340, .212), (s * .180, 1.336, .120), (s * .206, 1.330, .02)], .006, 4)
    A.sweep('gold', [(-.020, 1.345, .234), (0, 1.356, .240), (.020, 1.345, .234)], .007, 4)
    A.node('LensGlow', (0, 1.336, .23))
    for s in (-1, 1):
        A.ball('lens', (s * .066, 1.336, .224), (.046, .046, .010), 10, 4, Matrix.Rotation(s * .22, 3, 'Y'), v=(0, .75))

    # Three bolts of cloth on a carrying strap.
    A.node('Bolts', (0, .85, -.34))
    axis = V((.86, .50, 0)).normalized()
    for (y, z, half, r), key in zip(((.80, -.385, .50, .078), (.945, -.375, .46, .072), (.885, -.500, .43, .070)), ('wine', 'teal', 'ochre')):
        c = V((.02, y, z))
        A.sweep(key, [c - axis * half, c - axis * half * .33, c + axis * half * .33, c + axis * half], r, 12, key2='roll')
        A.sweep('pocket', [c - axis * (half + .025), c + axis * (half + .025)], .016, 6)
    for q in (-.23, .23):
        c = V((.02, .876, -.42)) + axis * q
        n = V((-axis.y, axis.x, 0))
        A.torus('hide', c, .163, .013, axis, 14, 4, up=n, ratio=.86)
    sash = [(.20, 1.03, -.26), (.235, 1.06, -.08), (.20, 1.045, .12), belly(.86, .20, .055), belly(.74, -.30, .055), belly(.64, -.95, .040), (-.36, .62, -.12), (-.22, .72, -.32)]
    A.ribbon('hide', curve(sash, 16), .046, lambda p: V((p.x, .5 if p.y > 1 else .05, p.z)), .005)

    # Lantern arm.
    A.node('ArmR', (-.24, .95, 0))
    A.sweep('shirt', [(-.17, .955, 0), (-.29, .90, .02), (-.375, .80, .07), (-.40, .76, .11)], [.095, .108, .098, .086], 10, 7)
    A.torus('shirt', (-.402, .755, .115), .074, .023, V((-.30, -.35, .5)), 11, 5)
    A.sweep('skin', [(-.395, .765, .105), (-.440, .745, .21), (-.462, .765, .285)], [.052, .046, .034], 8)
    h = V((-.468, .772, .325))
    A.grip('skin', h, X, (.05, .1, -1), .016, 1.22)
    A.node('Lantern', h)
    A.sweep('hide', [h - X * .07, h + X * .07], .016, 7)
    A.sweep('iron', [h - X * .07, h + V((-.075, -.06, 0)), h + V((0, -.135, 0)), h + V((.075, -.06, 0)), h + X * .07], .007, 4, 11)
    c = h - Y * .27
    A.torus('gold', c + Y * .128, .017, .006, Z, 8, 4)
    A.lathe('iron', [(.112, 0), (.105, .022), (.082, .040), (.052, .100), (.040, .104)], 6, c)
    A.lathe('iron', [(-.128, .070), (-.122, .092), (-.100, .092), (-.092, .076)], 6, c, caps=True)
    A.torus('gold', c + Y * .044, .097, .007, Y, 6, 4)
    A.torus('gold', c - Y * .096, .090, .007, Y, 6, 4)
    for i in range(6):
        a = tau * i / 6
        d = V((sin(a), 0, cos(a)))
        A.sweep('iron', [c + d * .080 - Y * .10, c + d * .092 + Y * .045], .0075, 4)
    A.node('LanternGlow', c)
    A.lathe('lamp', [(-.094, .066), (-.03, .074), (.044, .080)], 6, c, v=(0, .85))
    # Free hand planted on the hip.
    A.node('ArmL', (.24, .95, 0))
    A.sweep('shirt', [(.17, .955, 0), (.31, .90, 0), (.435, .79, .0), (.462, .735, .02)], [.095, .108, .098, .086], 10, 7)
    A.torus('shirt', (.462, .728, .022), .074, .023, V((-.1, -1, .25)), 11, 5)
    A.sweep('skin', [(.462, .745, .02), (.450, .665, .06), (.410, .640, .120)], [.052, .046, .034], 8)
    A.palm('skin', (.388, .632, .150), (-.55, -.12, .62), (-.6, 0, -.6), 1.2, .18, .03, thumb=1)
    A.ball('wine', (.468, .700, .075), (.034, .026, .024), 7, 4)
    return A


# ------------------------------------------------------------------ 4. the tinkerer

def tinkerer_paint(P, N, A):
    x, y, z = (P[..., i] for i in range(3))
    n = noise(P, 34) * .6 + noise(P, 80, 2) * .4
    t = .16 + .52 * smooth(.15, .9, A) + .10 * N[..., 1] + .08 * n
    col = ramp(t, '1a3324 5c9438 cbe070')
    ear = smooth(.23, .33, np.abs(x)) * smooth(.80, .88, y)
    warm = np.clip(ear * smooth(-.1, .5, N[..., 2]) + .55 * smooth(.33, .40, z) * smooth(.62, .68, y) * smooth(.80, .74, y), 0, 1)
    col += (ramp(t, '4a2438 b86a50 f3b880') - col) * (warm * .75)[..., None]
    spot = smooth(.46, .62, noise(P, 47, 5)) * smooth(.3, -.2, N[..., 2])
    col *= (1 - .32 * spot)[..., None]
    limb = np.maximum(smooth(.30, .05, y), smooth(.46, .30, y) * smooth(.26, .34, np.abs(x)))
    col += (ramp(t, '14241f 3c6638 9cb858') - col) * (limb * .7)[..., None]
    return col, np.full_like(t, .72) - .1 * n


def tinkerer():
    A = Asset('goblin_tinkerer_v4', 1.15, dict(
        hide=('leather', '2c161c 6c3828 b87444'), rag=('leaf', '2a1a30 6c4058 c08468'),
        cloth=('cloth', '1c2a44 3c5c80 86aeb8'), brass=('metal', '6c3414 e09c34 ffeea4'),
        iron=('metal', '1a1a2e 50587a b4c0dc'), rust=('metal', '3c1418 a8502c f3a05c'),
        floppy=('floppy', '15183e 2c3a86 5870cc'), shell=('cloth', '10122e 28347a 5068c4'),
        steel=('metal', '505a78 b4c0d4 f8fcff'), tooth=('skin', 'a88860 f3e2b4 fffbe4'),
        void=('skin', '0a0612 160c1c 24142a'), hair=('fur', '6c1c14 d85820 ffb84a'),
        wood=('wood', '2c1a1c 70442e c08c58'), wire=('cloth', '7a1428 d8303c ff7c5c')),
        dict(lens=('circuit', '0484a4 16c8e8 dcffff'), arc=('grad', '18b0ff 6cf0ff ffffff'),
             coil=('grad', 'ff7a14 ffb83c fff0b0')), glow=1.7)
    A.sculpt('Skin', voxel=.0085, relax=4, tris=2150, paint=tinkerer_paint, reach=.2)
    s = 'void'
    # A hunched torso with the head slung low in front.
    A.sweep(s, [(0, .33, -.05), (0, .46, -.06), (0, .60, -.02), (0, .68, .08)], [.115, .150, .165, .105], 14, 8, flat=1.2)
    A.ball(s, (0, .775, .165), (.200, .150, .165), 16, 10)
    A.ball(s, (0, .690, .215), (.135, .085, .125), 14, 8)
    A.sweep(s, [(0, .800, .30), (0, .770, .375), (0, .715, .425), (0, .675, .415)], [.036, .040, .032, .010], 9, 7)
    for k in (-1, 1):
        # Long blade ears, cupped forward.
        A.sweep(s, [(k * .14, .800, .13), (k * .25, .835, .10), (k * .36, .895, .05), (k * .475, .985, -.015)],
                [.055, .078, .052, .006], 10, 8, up=(0, 1, 0), flat=.30)
        A.sweep(s, [(k * .08, .37, -.03), (k * .165, .27, .055), (k * .150, .14, -.02), (k * .155, .06, 0)], [.092, .062, .045, .046], 10, 8)
        A.sweep(s, [(k * .155, .045, -.055), (k * .160, .042, .03), (k * .168, .032, .10)], [.040, .050, .046], 9, 5, up=Y, flat=1.25)
        for i in (-1, 0, 1):
            A.sweep(s, [(k * .168 + i * .036, .032, .08), (k * .170 + i * .048, .034, .145), (k * .171 + i * .050, .016, .178)], [.025, .023, .009], 7)
    hand = V((-.375, .475, .285))
    shaft = V((-.20, 1, -.12)).normalized()
    A.sweep(s, [(-.12, .60, 0), (-.245, .555, -.02), (-.335, .435, .03), (-.360, .450, .165), (-.368, .470, .240)],
            [.066, .056, .045, .050, .034], 10, 10)
    A.grip(s, hand, shaft, (.1, 0, -1), .020, 1.45, 7)
    A.sweep(s, [(.12, .60, 0), (.25, .545, -.02), (.350, .420, .0), (.375, .355, .115), (.378, .335, .175)],
            [.066, .056, .045, .050, .034], 10, 10)
    A.palm(s, (.380, .325, .205), (.08, -.55, .8), (-.25, -.8, -.5), 1.45, .30, .045, 7, thumb=-1)

    A.node('Gear')
    # Ragged kilt, belt, pouches.
    for i in range(13):
        a = tau * i / 13
        d = V((sin(a), 0, cos(a)))
        r = .150 + .012 * (i % 2)
        A.leaf(('rag', 'cloth')[i % 3 == 0], d * r + V((0, .405, -.045)), d * (r + .055) + V((0, .235 - .03 * (i % 2), -.045)), d, .092, .012, v=(1, .1))
    A.torus('hide', (0, .400, -.045), .158, .021, Y, 18, 5, flat=1.3)
    A.box('hide', (.175, .345, .035), (.075, .090, .055), Matrix.Rotation(1.0, 3, 'Y'), .014)
    A.box('brass', (.198, .355, .052), (.026, .026, .012), Matrix.Rotation(1.0, 3, 'Y'))
    # Bib: a 3.5 inch relic hung on red wire.
    rot = Matrix.Rotation(-.16, 3, 'X') @ Matrix.Rotation(.07, 3, 'Z')
    c = V((0, .470, .215))
    A.box('shell', c, (.268, .268, .026), rot, .020, 'floppy')
    A.box('steel', c + rot @ V((.012, .083, .016)), (.150, .082, .012), rot, .005)
    A.box('void', c + rot @ V((.040, .083, .0235)), (.034, .060, .003), rot)
    for k in (-1, 1):
        for y in (-.11, .11):
            A.ball('brass', c + rot @ V((k * .117, y, .014)), (.010, .010, .007), 6, 3)
        A.sweep('wire', [c + rot @ V((k * .117, .11, .016)), V((k * .165, .640, .13)), V((k * .125, .690, -.03))], .0085, 5, 6)
    # A patched shoulder pad on the free arm.
    A.lathe('rust', [(-.02, .098), (.025, .092), (.060, .058), (.074, 0)], 9, (.205, .585, -.005), basis=Matrix.Rotation(-.75, 3, 'Z'))
    for i in range(3):
        a = -1 + i
        A.ball('steel', V((.255 + .01 * abs(a), .575, a * .058)), .011, 6, 3)
    for y in (.455, .478):
        A.torus('brass', (-.349, y - .012, .075 + (y - .455) * .3), .052, .008, V((-.15, .25, 1)), 10, 4)

    A.node('Head', (0, .70, .10))
    # Jagged grin.
    grin = [(k * .125, .668 + .038 * abs(k) ** 2, .322 - .075 * k * k) for k in np.linspace(-1, 1, 9)]
    A.sweep('void', grin, [.004, .013, .018, .020, .021, .020, .018, .013, .004], 6, up=Y, flat=.75)
    for i, k in enumerate((-.72, -.42, -.14, .16, .44, .70)):
        up = 1 if i % 2 else -1
        p = V((k * .125, .668 + .038 * k * k, .337 - .075 * k * k))
        A.sweep('tooth', [p - Y * (.013 * up), p + Y * ((.020 + .006 * (i % 3)) * up)], [.0115, .001], 5)
    # Goggles: two cannon-barrel eyepieces on a hide strap.
    for k in (-1, 1):
        n = V((k * .20, .06, 1)).normalized()
        basis = Matrix.Rotation(k * .20, 3, 'Y') @ Matrix.Rotation(pi / 2 - .06, 3, 'X')
        o = V((k * .101, .818, .280))
        A.lathe('brass', [(-.03, .080), (.030, .088), (.036, .104), (.072, .108), (.082, .098), (.066, .084)], 16, o, basis=basis)
        for i in range(8):
            a = tau * i / 8 + .2
            A.ball('steel', o + basis @ V((.109 * sin(a), .054, .109 * cos(a))), .010, 5, 3)
        A.sweep('hide', [o + V((k * .085, 0, -.03)), (k * .205, .815, .17), (k * .196, .815, .06), (k * .10, .820, -.012), (0, .822, -.022)], .030, 6, 8, up=Y, flat=.32)
    A.sweep('brass', [(-.03, .835, .345), (0, .845, .352), (.03, .835, .345)], .014, 6)
    A.torus('brass', (.342, .858, .075), .024, .006, V((1, .3, .3)), 10, 4)
    A.torus('brass', (.386, .893, .050), .020, .005, V((1, .3, .3)), 10, 4)
    # A flare of singed hair.
    for i in range(7):
        a = (i - 3) * .30
        A.sweep('hair', [(sin(a) * .06, .905, .12 - .02 * (i % 2)), (sin(a) * .115, .975, .09), (sin(a) * .19, 1.02 + .035 * cos(a * 2), .03 - .03 * (i % 2))],
                [.026, .022, .002], 5, 4)
    A.node('GogglesGlow', (0, .818, .33))
    for k in (-1, 1):
        basis = Matrix.Rotation(k * .20, 3, 'Y') @ Matrix.Rotation(-.06, 3, 'X')
        o = V((k * .101, .818, .280)) + basis @ V((0, 0, .066))
        rim = [o + basis @ V((.088 * sin(a), .088 * cos(a), 0)) for a in (tau * i / 14 for i in range(14))]
        mid = [o + basis @ V((.055 * sin(a), .055 * cos(a), .016)) for a in (tau * i / 14 for i in range(14))]
        for i in range(14):
            q = [(.5 + .5 * r * sin(tau * j / 14), .5 + .5 * r * cos(tau * j / 14)) for r, j in ((1, i), (1, i + 1), (.62, i + 1), (.62, i))]
            j = (i + 1) % 14
            A.poly('lens', [rim[j], rim[i], mid[i], mid[j]], [q[1], q[0], q[3], q[2]])
        A.poly('lens', mid[::-1], [(.5 + .31 * sin(tau * i / 14), .5 + .31 * cos(tau * i / 14)) for i in range(14)][::-1])

    # Scrap pack: crate, boiler, gears, chimney and an aerial.
    A.node('Pack', (0, .60, -.20))
    rot = Matrix.Rotation(.16, 3, 'X')
    A.box('wood', (0, .620, -.285), (.330, .300, .180), rot, .022)
    for y in (.535, .715):
        A.box('iron', (0, y, -.285 + (y - .62) * .16), (.344, .030, .194), rot)
    A.sweep('rust', [(-.19, .800, -.27), (.13, .845, -.29)], .076, 10)
    for q in (.15, .85):
        A.torus('brass', V((-.19, .800, -.27)).lerp(V((.13, .845, -.29)), q), .078, .010, V((.32, .045, -.02)), 12, 4)

    def cog(c, R, axis, teeth, key):
        axis = V(axis).normalized()
        u = axis.orthogonal().normalized()
        w = axis.cross(u)
        ring = []
        for i in range(teeth * 4):
            r = R * (1 if i % 4 < 2 else .78)
            a = tau * i / (teeth * 4)
            ring.append((u * cos(a) + w * sin(a)) * r)
        A.grid(key, [[V(c) + p * k + axis * h for p in ring] for h, k in ((-.013, 0), (-.013, 1), (.013, 1), (.013, .45), (.003, .40), (.003, 0))], v=(.2, 1))
    cog((.185, .930, -.27), .098, (.25, .12, 1), 8, 'brass')
    cog((-.200, .665, -.25), .070, (-1, .1, .35), 7, 'steel')
    A.sweep('iron', [(-.10, .84, -.29), (-.115, .960, -.30), (-.165, 1.030, -.29)], [.030, .028, .028], 8, 6)
    A.torus('brass', (-.168, 1.033, -.289), .030, .009, V((-.6, .8, .1)), 10, 4)
    A.sweep('iron', [(.03, .87, -.31), (.045, 1.02, -.32), (.03, 1.125, -.31)], [.008, .006, .004], 4)
    A.sweep('wire', [(-.03, .86, -.22), (.05, .95, -.20), (.12, .88, -.20), (.15, .78, -.19)], .009, 5, 8)
    for k in (-1, 1):
        A.sweep('hide', [(k * .115, .74, -.20), (k * .150, .735, -.06), (k * .165, .635, .085), (k * .140, .50, .10), (k * .15, .46, -.16)], .024, 5, 9, up=X, flat=.4)
    A.node('PackGlow', (0, .95, -.3))
    A.ball('arc', (.03, 1.130, -.31), .020, 7, 4)
    A.lathe('coil', [(-.05, 0), (-.05, .030), (.05, .030), (.05, 0)], 8, (-.03, .822, -.196), basis=Matrix.Rotation(pi / 2, 3, 'Z'))

    # Wrench-rod with live current between the jaws.
    A.node('Wrench', hand)
    A.sweep('iron', [hand - shaft * .30, hand + shaft * .44], [.0175, .0175], 8)
    A.sweep('hide', [hand - shaft * .11, hand + shaft * .10], .0205, 8)
    A.sweep('brass', [hand - shaft * .33, hand - shaft * .30, hand - shaft * .27], [.014, .028, .020], 7)
    for q in (.19, .27, .35):
        A.torus('brass', hand + shaft * q, .021, .009, shaft, 9, 4)
    side = shaft.cross(Z).normalized()
    front = side.cross(shaft)
    o = hand + shaft * .475
    jaw = [(-.045, -.045), (.045, -.045), (.082, .005), (.088, .070), (.066, .118), (.040, .098), (.046, .048), (.022, .018),
           (-.022, .018), (-.046, .048), (-.040, .098), (-.066, .118), (-.088, .070), (-.082, .005)]
    for a, b, key in ((-.024, .024, 'steel'),):
        back, fore = ([o + side * x + shaft * y + front * z for x, y in jaw] for z in (a, b))
        A.grid(key, [back, fore], v=(.2, .7))
        uv = [(x * 5 + .5, y * 5 + .3) for x, y in jaw]
        for i0, i1, i2, i3 in ((0, 1, 7, 8), (1, 2, 6, 7), (2, 3, 5, 6), (3, 4, 5, 5), (8, 9, 13, 0), (9, 10, 12, 13), (10, 11, 12, 12)):
            ix = list(dict.fromkeys((i0, i1, i2, i3)))
            A.poly(key, [fore[i] for i in ix], [uv[i] for i in ix])
            A.poly(key, [back[i] for i in ix[::-1]], [uv[i] for i in ix[::-1]])
    A.torus('brass', o + front * .026, .026, .008, front, 10, 4)
    A.node('SparkGlow', o + shaft * .09)
    for j, (y, z) in enumerate(((.062, 0), (.100, .008))):
        bolt = [o + side * x + shaft * (y + (.018 if i % 2 else -.012) * (0 < i < 5)) + front * z for i, x in enumerate(np.linspace(-.048, .048, 6))]
        A.sweep('arc', bolt, [.003, .008, .007, .008, .007, .003], 4)
    for x, y, r in ((-.10, .15, .020), (.02, .185, .028), (.115, .135, .018), (.075, .205, .014)):
        A.star('arc', o + side * x + shaft * y, r, .006, 4, .3, side, shaft)
    A.ball('coil', o + front * .030, (.017, .017, .010), 7, 4)
    return A


# ------------------------------------------------------------------ 5. the lantern stag

def stag_paint(P, N, A):
    x, y, z = (P[..., i] for i in range(3))
    n = noise(P, 13) * .55 + noise(P, 31, 3) * .45
    t = .12 + .46 * smooth(.2, .95, A) + .15 * N[..., 1] + .07 * n
    col = ramp(t, '1c1450 4a38a8 a08cf0')
    # Violet flush over the rump and withers, midnight stockings.
    flush = smooth(-.1, .8, noise(P, 4.2, 1)) * smooth(.7, 1.1, y)
    col += (ramp(t, '32125c 7c40b4 d090ec') - col) * (.55 * flush)[..., None]
    sock = smooth(.62, .30, y)
    col += (ramp(t, '0c0c30 242470 5c68c0') - col) * (.85 * sock)[..., None]
    # Silver: throat, breast, belly, rump patch, muzzle.
    throat = smooth(.05, .55, N[..., 2] * .8 - N[..., 1] * .5) * smooth(.30, .46, z) * smooth(.86, 1.0, y) * smooth(1.50, 1.38, y)
    belly = smooth(.45, .9, -N[..., 1]) * smooth(.74, .80, y) * smooth(1.2, 1.0, y)
    rump = smooth(.25, .75, -N[..., 2]) * smooth(-.78, -.88, z) * smooth(.86, .95, y)
    muzzle = smooth(.965, 1.02, z) * smooth(1.44, 1.40, y)
    pale = np.clip(np.maximum.reduce([throat, belly * .8, rump, muzzle]) + .12 * n * (throat > .1), 0, 1)
    col += (ramp(t + .18, '6c64a8 c4c4ec ffffff') - col) * pale[..., None]
    # Starlit dapples along the back.
    rng = np.random.default_rng(12)
    for i in range(46):
        c = np.array([rng.choice((-1, 1)) * rng.uniform(.05, .26), 0, rng.uniform(-.82, .34)])
        c[1] = 1.205 - 1.9 * abs(c[0]) ** 1.7 - rng.uniform(0, .05)
        d = np.linalg.norm(P - c, axis=-1)
        r = rng.uniform(.018, .036)
        m = smooth(r, r * .6, d)
        col += (rgb('cfe4ff') - col) * (.85 * m)[..., None]
    nose = smooth(1.075, 1.095, z) * smooth(1.36, 1.39, y)
    col += (rgb('150e30') - col) * nose[..., None]
    ear = smooth(.13, .17, np.abs(x)) * smooth(1.5, 1.55, y) * smooth(.1, .6, N[..., 2])
    col += (ramp(t + .1, '6c3c80 d88cc0 ffd8e8') - col) * (.8 * ear)[..., None]
    return col, .78 - .08 * n - .35 * nose


def stag():
    A = Asset('fauna_lantern_stag_v4', 2.35, dict(
        gold=('metal', '7c4014 eeaa38 fff4b4'), brass=('metal', '5c2c18 b87430 ffd880'),
        silver=('fur', '7c78bc d4d4f6 ffffff'), mist=('fur', '4c44a0 9c94e0 e0dcff'),
        hoof=('metal', '241438 6c4470 dca060'), void=('skin', '08061c 120c30 241c50'),
        leaf=('leaf', '164a54 2c9c8c a8f0c0'), vine=('wood', '1c3c3c 3c7c5c 94c878')),
        dict(amber=('grad', 'ff7a10 ffb430 fff0b0'), moon=('grad', '4c8cff a8dcff ffffff')))
    A.sculpt('Hide', voxel=.017, relax=7, tris=2250, paint=stag_paint, reach=.45, size=1024)
    s = 'void'
    A.sweep(s, [(0, 1.02, -.84), (0, 1.045, -.66), (0, 1.00, -.30), (0, .995, .05), (0, 1.02, .34), (0, 1.06, .50)],
            [.130, .222, .228, .240, .250, .165], 16, 14, up=Y, flat=.84)
    A.sweep(s, [(0, 1.05, .34), (0, 1.20, .52), (0, 1.36, .665), (0, 1.50, .755)], [.215, .172, .122, .100], 14, 10, flat=.86)
    # Head carried level, long tapering muzzle.
    A.ball(s, (0, 1.525, .800), (.092, .096, .120), 14, 9)
    A.sweep(s, [(0, 1.525, .82), (0, 1.480, .93), (0, 1.430, 1.030), (0, 1.408, 1.075)], [.090, .070, .053, .036], 12, 8, flat=.92)
    A.sweep(s, [(0, 1.45, .83), (0, 1.405, .96), (0, 1.385, 1.045)], [.052, .040, .024], 10, 6)
    for k in (-1, 1):
        A.sweep(s, [(k * .065, 1.575, .755), (k * .145, 1.625, .735), (k * .235, 1.640, .700)], [.026, .052, .006], 10, 7, up=Y, flat=.42)
        A.ball(s, (k * .066, 1.560, .860), (.030, .022, .045), 8, 5)
        # Hind leg: deep thigh, sharp hock.
        A.sweep(s, [(k * .105, 1.02, -.62), (k * .145, .80, -.52), (k * .150, .64, -.60), (k * .140, .500, -.755), (k * .140, .30, -.725), (k * .140, .09, -.690)],
                [.185, .150, .088, .050, .037, .040], 12, 16, flat=.80)
    A.sweep(s, [(-.125, .97, .36), (-.130, .76, .385), (-.128, .52, .400), (-.128, .47, .400), (-.128, .27, .392), (-.128, .09, .405)],
            [.150, .096, .055, .053, .036, .039], 12, 15, flat=.84)
    # Lifted foreleg.
    A.sweep(s, [(.125, .97, .36), (.132, .84, .500), (.130, .715, .680), (.130, .655, .690), (.130, .50, .610), (.130, .385, .545)],
            [.150, .096, .056, .052, .036, .038], 12, 15, flat=.84)
    A.sweep(s, [(0, 1.09, -.82), (0, 1.07, -.94), (0, .96, -.995)], [.060, .052, .02], 9, 7)

    A.node('Hooves')
    for x, z in ((.140, -.675), (-.140, -.675), (-.128, .418)):
        for k in (-1, 1):
            A.lathe('hoof', [(0, .034, 0, .012), (.060, .029, 0, .002), (.105, .020, 0, -.012)], 7, (x + k * .022, 0, z), sz=1.45, caps=True)
        A.torus('gold', (x, .118, z - .012), .043, .008, Y, 10, 4)
    basis = Matrix.Rotation(.95, 3, 'X')
    for k in (-1, 1):
        A.lathe('hoof', [(-.095, .034, 0, .012), (-.035, .029, 0, .002), (.010, .020, 0, -.012)], 7, V((.130 + k * .022, .368, .532)), sz=1.45, caps=True, basis=basis)
    A.torus('gold', (.130, .392, .549), .043, .008, basis @ Y, 10, 4)

    # Silver breast: overlapping locks, longest at the keel.
    A.node('Mane', (0, 1.2, .55))
    for row, (y, z, n, wide, long, w) in enumerate(((1.375, .765, 5, .80, .20, .10), (1.27, .712, 6, .98, .235, .115), (1.155, .640, 7, 1.10, .26, .125), (1.045, .560, 6, 1.0, .25, .125))):
        for i in range(n):
            q = (i / (n - 1) - .5) * 2
            a = q * wide
            r = .118 + .030 * row
            d = V((sin(a), 0, cos(a)))
            o = V((0, y + .035 * q * q, z - .105 - .02 * row)) + V((d.x * r, 0, d.z * r * .95))
            tip = o + d * (.045 + .02 * (i % 2)) - Y * (long * (1 - .22 * abs(q)) * (1 + .1 * sin(i * 3 + row))) - Z * .02
            A.leaf('silver' if (i + row) % 3 else 'mist', o, tip, d + Y * .35, w, .035, .22, ((0, .5), (.4, 1), (.75, .55), (1, 0)), v=(1, .25))
    for i in range(5):
        q = (i - 2) / 2
        A.leaf('silver', (q * .03, 1.085, -.90), (q * .075, .86 + .035 * abs(q), -1.045), (q * .5, .3, -1), .075, .03, .2, v=(.3, 1))
    for i in range(6):
        o = V((0, 1.62 - .052 * i, .742 - .058 * i - .01 * i))
        A.leaf('mist', o + V((0, -.02, -.02)), o + V((.012 * (-1) ** i, .025, -.135)), (0, 1, -.4), .055, .02, .25)

    # Antlers: one long sweep each side, tines all on the outer curve.
    A.node('Antlers', (0, 1.60, .76))
    lamps = []
    for k in (-1, 1):
        beam = curve([(k * .042, 1.595, .775), (k * .115, 1.71, .720), (k * .270, 1.83, .640), (k * .430, 1.985, .615), (k * .480, 2.165, .660), (k * .400, 2.330, .725)], 17)
        A.sweep('gold', beam, [.034, .030, .028, .025, .021, .018, .013, .003], 7, bump=lambda i, a: .10 * sin(2 * a + i))
        A.torus('brass', beam[0] + Y * .012, .036, .013, (beam[1] - beam[0]), 9, 4)
        for i, mid, tip, r in ((2, (.040, .100, .110), (.030, .215, .165), .020), (5, (.055, .110, .080), (.020, .255, .125), .019),
                               (7, (-.050, .115, .020), (-.120, .260, .030), .018), (9, (.080, .055, -.010), (.165, .175, -.020), .017),
                               (12, (.075, .065, .010), (.115, .185, .030), .014)):
            o = beam[i]
            A.sweep('gold', [o, o + V((k * mid[0], mid[1], mid[2])), o + V((k * tip[0], tip[1], tip[2]))], [r, r * .72, .0025], 6, 6)
        a = beam[9] + V((k * .080, .055 - .006, -.010))
        lamps.append(a)
        # Trailing leaves near the crown.
        for i in (3, 6, 10):
            A.leaf('leaf', beam[i], beam[i] + V((k * (.03 + .02 * (i % 2)), -.085, .045)), (k * .3, .3, 1), .048, .012)
        A.sweep('vine', [beam[1], beam[3] - Y * .028, beam[6] - Y * .026, beam[8]], .0065, 4, 9)
    A.node('Lanterns')
    for a in lamps:
        c = a - Y * .275
        A.sweep('brass', [a, c + Y * .105], .0045, 4)
        A.torus('gold', c + Y * .098, .014, .0045, Z, 8, 4)
        A.lathe('gold', [(.086, .006), (.074, .030), (.058, .040), (.050, .028)], 8, c)
        A.torus('gold', c, .068, .0055, X + Z * .15, 16, 4)
        A.torus('gold', c, .068, .0055, Z - X * .15, 16, 4)
        for i in range(8):
            t = tau * i / 8
            d = V((sin(t), 0, cos(t)))
            if i % 2 == 0:
                A.gem('gold', c + d * .085, (.012, .012, .030), Matrix((Y.cross(d), Y, d)).transposed())
        A.gem('gold', c - Y * .098, (.012, .038, .012))
    A.node('LanternGlow')
    for a in lamps:
        A.ball('amber', a - Y * .275, .050, 10, 7)
    A.node('EyesGlow', (0, 1.555, .85))
    for k in (-1, 1):
        A.ball('amber', (k * .088, 1.543, .868), (.011, .020, .025), 8, 5, Matrix.Rotation(k * .35, 3, 'Y'), v=(.35, 1))
    A.node('CrestGlow', (0, 1.60, .87))
    A.star('moon', (0, 1.592, .890), .036, .012, 4, .36, X, V((0, .8, -.55)), 1.4)
    return A


# ------------------------------------------------------------------ 6. the glow-toad

def toad_mouth(x):
    return .268 + .30 * np.abs(x) ** 1.5 - .012 * np.cos(x * 24)


def toad_paint(P, N, A):
    x, y, z = (P[..., i] for i in range(3))
    n = noise(P, 24) * .6 + noise(P, 60, 2) * .4
    t = .14 + .50 * smooth(.15, .95, A) + .15 * N[..., 1] + .08 * n
    col = ramp(t, '08302c 1a7a5c 7cd89c')
    # Mossy blotches with a dark ring, on whatever faces the sky.
    f = noise(P, 21, 7) + .35 * noise(P, 44, 4)
    sky = smooth(-.25, .25, N[..., 1])
    ring = smooth(.24, .32, f) * sky
    blot = smooth(.38, .46, f) * sky
    col *= (1 - .42 * ring)[..., None]
    col += (ramp(t + .1, '3c5c18 94b830 e8f078') - col) * (.92 * blot)[..., None]
    under = smooth(.15, -.45, N[..., 1]) * smooth(.36, .28, y) + smooth(.20, .26, z) * smooth(toad_mouth(x) + .002, toad_mouth(x) - .012, y) * smooth(.24, .18, np.abs(x))
    under = np.clip(under, 0, 1)
    col += (ramp(t + .16, '3c7468 a8d8a4 f4ffd0') - col) * (.85 * under)[..., None]
    lip = np.exp(-((y - toad_mouth(x)) / .0062) ** 2) * smooth(.12, .22, z) * smooth(.255, .235, np.abs(x))
    col += (rgb('04181c') - col) * np.clip(lip * 1.2, 0, 1)[..., None]
    shine = np.exp(-((y - toad_mouth(x) - .018) / .008) ** 2) * smooth(.12, .22, z) * smooth(.25, .22, np.abs(x))
    col += (rgb('a8f0b0') - col) * (.35 * shine)[..., None]
    toes = smooth(.05, .02, y) * smooth(.05, .3, N[..., 1])
    col += (rgb('c8e070') - col) * (.35 * toes)[..., None]
    return col, .46 + .16 * blot - .06 * n


def toad():
    A = Asset('fauna_fen_glow_toad_v4', .72, dict(
        jade=('spots', '0a3c34 208c64 d0ec80'), moss=('leaf', '1c4a1c 5ca038 d4ec70'),
        stem=('gills', '5c7c84 c4dcc8 fffff0'), gill=('gills', '1c6c8c 74dce4 f0ffff'),
        void=('skin', '04040c 0a0a18 141428'), gold=('metal', '7c4410 eaa82c fff0a0'),
        lid=('skin', '0a3830 1c7c58 78d090'), fern=('leaf', '0c3c3c 1c8c74 90ecb4')),
        dict(gold_eye=('grad', 'ff9c10 ffd02c fff6a0'), sac=('grad', '0894b8 30e0f0 d8ffff'),
             cap=('grad', '1098e0 34e0ff e8ffff')), glow=1.45)
    A.sculpt('Hide', voxel=.0095, relax=5, tris=2500, paint=toad_paint, reach=.22, size=1024)
    s = 'void'
    A.ball(s, (0, .235, -.075), (.255, .200, .285), 20, 12, Matrix.Rotation(-.16, 3, 'X'))
    A.ball(s, (0, .275, .150), (.225, .130, .185), 18, 10)
    A.ball(s, (0, .205, .135), (.190, .120, .170), 16, 10)
    A.sweep(s, [(0, .24, -.30), (0, .16, -.385), (0, .10, -.425)], [.115, .075, .03], 12, 6)
    for k in (-1, 1):
        A.ball(s, (k * .122, .385, .165), (.074, .074, .076), 12, 8)
        A.ball(s, (k * .165, .345, -.02), (.055, .038, .085), 10, 7, Matrix.Rotation(k * .35, 3, 'Y'))
        # Folded haunch, shin and a long webbed foot.
        A.ball(s, (k * .245, .165, -.205), (.090, .125, .165), 14, 9, Matrix.Rotation(-.45, 3, 'X') @ Matrix.Rotation(k * .30, 3, 'Y'))
        A.sweep(s, [(k * .27, .20, -.08), (k * .315, .095, -.16), (k * .315, .045, -.26)], [.060, .048, .036], 10, 7)
        A.sweep(s, [(k * .305, .040, -.29), (k * .330, .032, -.17), (k * .355, .024, -.075)], [.036, .040, .034], 9, 6, up=Y, flat=1.4)
        for a, long in ((-.25, .085), (.12, .110), (.50, .095)):
            o = V((k * .352, .024, -.085))
            d = V((k * sin(a + .15), 0, cos(a + .15)))
            A.sweep(s, [o, o + d * long * .7, o + d * long], [.020, .015, .015], 7)
            A.ball(s, o + d * (long + .006), (.022, .015, .022), 8, 5)
        # Foreleg braced outward.
        A.sweep(s, [(k * .165, .215, .125), (k * .245, .140, .150), (k * .225, .040, .225)], [.070, .050, .036], 10, 8)
        for a, long in ((-.55, .075), (-.05, .095), (.42, .090), (.95, .070)):
            o = V((k * .228, .024, .235))
            d = V((k * sin(a + .1), 0, cos(a + .1)))
            A.sweep(s, [o - d * .02, o + d * long * .7, o + d * long], [.026, .015, .014], 7)
            A.ball(s, o + d * (long + .006), (.021, .015, .021), 8, 5)
    rng = np.random.default_rng(8)
    for i in range(24):
        a, b = rng.uniform(-1.2, 1.2), rng.uniform(-.32, .02)
        r = rng.uniform(.013, .026)
        p = V((.238 * sin(a), .235 + .190 * cos(a) - .12 * (b + .06) ** 2 * 6, b))
        A.ball(s, p, r, 8, 5)

    A.node('Features')
    for k in (-1, 1):
        # Heavy lids give the toad its unbothered look.
        rot = Matrix.Rotation(k * .55, 3, 'Y')
        c = V((k * .136, .392, .200))
        A.lathe('lid', [(0, .0605), (.030, .054), (.052, .032), (.060, 0)], 12, c + V((0, .012, -.004)), basis=rot @ Matrix.Rotation(-.28, 3, 'X'))
        A.torus('gold', c + rot @ V((0, .004, .004)), .057, .005, rot @ V((0, .30, 1)), 14, 4, arc=pi * 1.1, start=pi * .95, up=rot @ V((-1, 0, 0)))
        n = rot @ V((0, .05, 1)).normalized()
        side = Y.cross(n).normalized()
        A.ball('void', c + n * .046, (.029, .0115, .013), 10, 5, Matrix((side, Y, n)).transposed())
        A.ball('void', (k * .030, .345, .322), (.007, .005, .005), 6, 3)
    # Moss saddle and fern shoots around the mushrooms.
    for i in range(12):
        a = tau * i / 12 + .2
        d = V((sin(a), 0, cos(a)))
        o = V((-.01, .425, -.105)) + V((d.x * .032, -.004, d.z * .036))
        A.leaf(('moss', 'fern')[i % 2], o, o + d * (.085 + .025 * (i % 3)) + Y * (-.012 if i % 2 == 0 else .040), Y + d * .1, .052, .022)

    def shroom(x, y, z, h, r, lean):
        top = V((x + lean[0], y + h, z + lean[1]))
        A.node('Features')
        A.sweep('stem', [(x, y - .03, z), (x + lean[0] * .3, y + h * .45, z + lean[1] * .3), top + Y * .004], [r * .30, r * .20, r * .17], 8, 5)
        A.lathe('gill', [(.002, r * .16), (.010, r * .60), (-.012, r)], 14, top, v=(.2, 1))
        A.torus('stem', top - Y * h * .22, r * .24, r * .055, Y, 9, 4)
        A.node('MushroomGlow', (-.01, .43, -.105))
        A.lathe('cap', [(-.012, r), (.006, r * 1.045), (.030 * r / .1, r * .97), (.062 * r / .1, r * .70), (.082 * r / .1, r * .34), (.088 * r / .1, 0)], 14, top, v=(0, 1))
        A.node('Features')
        for i in range(5):
            a = tau * i / 5 + .4
            A.ball('stem', top + V((r * .72 * sin(a), .058 * r / .1, r * .72 * cos(a))), (r * .10, r * .055, r * .10), 6, 3)
    shroom(-.012, .425, -.105, .165, .102, (.018, .012))
    shroom(.082, .410, -.060, .078, .050, (.030, .014))
    shroom(-.088, .405, -.150, .095, .046, (-.032, -.010))

    A.node('EyesGlow', (0, .39, .20))
    for k in (-1, 1):
        A.ball('gold_eye', (k * .136, .392, .200), .054, 12, 8, v=(.15, 1))
    A.node('ThroatGlow', (0, .17, .28))
    A.ball('sac', (0, .158, .262), (.128, .098, .100), 16, 9, v=(0, .82))
    return A


MAKERS = dict(wizard_herbalist_v4=herbalist, wizard_astromancer_v4=astromancer, npc_tailor_quartermaster_v4=tailor,
              goblin_tinkerer_v4=tinkerer, fauna_lantern_stag_v4=stag, fauna_fen_glow_toad_v4=toad)


# ------------------------------------------------------------------ studio

def studio(width, height, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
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
            sc.cycles.denoiser = 'OPTIX'
    except Exception as e:
        print('OPTIX unavailable, using the CPU:', e)
    print('Cycles on', sc.cycles.device, flush=True)
    sc.render.resolution_x, sc.render.resolution_y = width, height
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    world = sc.world = bpy.data.worlds.new('Dusk')
    if not world.node_tree:
        world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.16, .17, .42, 1)
    bg.inputs[1].default_value = .55
    # A seamless cove, ink above and lilac at the floor.
    me = bpy.data.meshes.new('Cove')
    prof = [(12, 0), (-3.2, 0)] + [(-3.2 - 2.4 * sin(a), 2.4 - 2.4 * cos(a)) for a in np.linspace(.15, pi / 2, 10)] + [(-5.6, 14)]
    vs = [bc((x, y, z)) for z, y in prof for x in (-26, 26)]
    me.from_pydata(vs, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Cove')
    if not m.node_tree:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (.115, .105, .235, 1)
    b.inputs['Roughness'].default_value = .62
    me.materials.append(m)
    link(bpy.data.objects.new('Cove', me))
    return sc


def area(at, to, power, colour, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = power, colour, 'DISK', size
    o = link(bpy.data.objects.new('Studio', d))
    o.location = bc(at)
    o.rotation_euler = (bc(to) - o.location).to_track_quat('-Z', 'Y').to_euler()


def place(stem, x=0., z=0., yaw=0.):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in bpy.context.selected_objects:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


def camera(sc, eye, to, lens, shift=0.):
    d = bpy.data.cameras.new('Lens')
    d.lens, d.shift_y = lens, shift
    o = link(bpy.data.objects.new('Lens', d))
    o.location = bc(eye)
    o.rotation_euler = (bc(to) - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o


def bloom(sc):
    """A breath of glow round the lamps. Blender 5 keeps the compositor in a node group."""
    try:
        t = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = (t.nodes.new(k) for k in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput'))
        for k, val in (('Type', 'Bloom'), ('Quality', 'High'), ('Threshold', 1.1), ('Strength', .32), ('Size', .45)):
            gl.inputs[k].default_value = val
        t.links.new(rl.outputs[0], gl.inputs[0])
        t.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = t
    except Exception as e:
        print('No bloom:', e)


def rig(span=1.):
    area((-4.2, 5.2, 5.0), (0, .9, 0), 620 * span, (1, .80, .60), 2.6)
    area((5.5, 3.4, 3.8), (0, .9, 0), 250 * span, (.50, .62, 1), 3.4)
    area((3.2, 4.4, -2.9), (0, 1.0, 0), 420 * span, (.46, .56, 1), 2.0)
    area((-3.6, 3.8, -2.9), (0, 1.0, 0), 330 * span, (.86, .46, 1), 2.0)


def sheet():
    sc = studio(1600, 900, 16)
    for stem, x, z, yaw in (('goblin_tinkerer_v4', -2.86, .34, 14), ('npc_tailor_quartermaster_v4', -1.83, -.10, 12),
                            ('wizard_herbalist_v4', -.62, .06, 6), ('wizard_astromancer_v4', .55, .06, -4),
                            ('fauna_lantern_stag_v4', 2.02, -.55, -58), ('fauna_fen_glow_toad_v4', 2.62, .98, -30)):
        place(stem, x, z, yaw)
    rig(1.75)
    camera(sc, (0, 1.55, 11.2), (0, 1.09, 0), 58)
    bloom(sc)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('SHEET', SHEET, flush=True)


def turn(folder, stems):
    for stem in stems:
        sc = studio(1500, 900, 24)
        big = stem == 'fauna_lantern_stag_v4'
        low = stem == 'fauna_fen_glow_toad_v4'
        k = 1.55 if big else .62 if low else 1.
        for x, yaw in ((-1.12, 18), (0, -72 if big or low else 90), (1.12, 200)):
            place(stem, x * k, 0, yaw)
        rig()
        mid = dict(fauna_lantern_stag_v4=1.18, fauna_fen_glow_toad_v4=.34, goblin_tinkerer_v4=.58).get(stem, .87)
        dist = {1.55: 7.4, .62: 3.0}.get(k, 5.2)
        camera(sc, (0, mid + .3 * k, dist), (0, mid, 0), 50)
        bloom(sc)
        sc.render.filepath = str(Path(folder) / (stem + '.png'))
        bpy.ops.render.render(write_still=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--no-build', action='store_true')
    ap.add_argument('--no-sheet', action='store_true')
    ap.add_argument('--turn')
    o = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    stems = [s for s in MAKERS if not o.only or s in o.only.split(',')]
    if not o.no_build:
        for s in stems:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            build(MAKERS[s]())
    if o.turn:
        turn(o.turn, stems)
    if not o.no_sheet:
        sheet()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
