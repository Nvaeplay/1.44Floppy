"""Look-dev v2: stylized painterly skeleton warrior. Blender 4.5 LTS, headless.

Run through ../run_blender.ps1, then `python stitch_skeleton_v2.py`.
Writes assets/lookdev_v2/skeleton_stylized.glb, its textures (textures/skel_*.png)
and the preview views; progress goes to skeleton_v2_report.txt next to this file.

How it works: every bone is sculpted as a signed distance field, meshed finely,
then decimated to its triangle budget. The textures are painted per texel in 3D
model space against the same fields, so normals, occlusion and edge wear come from
the full-detail sculpt and brush strokes run across UV seams.

Blender space: Z up, feet at Z = 0, facing -Y (glTF/Godot +Z), left hand at +X.
"""
import json
import math
import os
import struct
import sys
import time
import traceback
import zlib
from concurrent.futures import ThreadPoolExecutor

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

OUT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "lookdev_v2"))
TEXTURES = os.path.join(ASSETS, "textures")
REPORT = os.path.join(OUT, "skeleton_v2_report.txt")
GLB = os.path.join(ASSETS, "skeleton_stylized.glb")

FPS = 24
SIZE = 512              # texture size
SUPER = 2               # painted at SIZE * SUPER, then averaged down
TAU = math.tau

BONES = ["Root", "Pelvis", "Spine", "Skull", "Arm_L", "Torch", "Arm_R", "Sword", "Leg_L", "Leg_R"]
PARENT = {"Pelvis": "Root", "Leg_L": "Root", "Leg_R": "Root", "Spine": "Pelvis", "Skull": "Spine",
          "Arm_L": "Spine", "Arm_R": "Spine", "Torch": "Arm_L", "Sword": "Arm_R"}

START = time.time()


def log(*parts):
    with open(REPORT, "a", encoding="utf-8") as f:
        f.write(" ".join(str(p) for p in parts) + "\n")


def stamp(what):
    log(f"[{time.time() - START:6.1f} s] {what}")


# ----------------------------------------------------------------- landmarks

def vec(*p):
    return np.array(p, dtype=np.float64)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def flip(p, side):
    return vec(p[0] * side, p[1], p[2])


HIP = vec(0.098, 0.004, 0.600)
KNEE = vec(0.262, -0.105, 0.372)
ANKLE = vec(0.232, 0.022, 0.078)
SHOULDER = vec(0.188, 0.012, 1.098)
ELBOW_L, GRIP_L = vec(0.322, 0.050, 0.872), vec(0.428, -0.120, 1.085)
ELBOW_R, GRIP_R = vec(-0.322, 0.055, 0.880), vec(-0.446, -0.128, 1.005)
TORCH_AXIS = unit((0.12, -0.10, 1.0))
SWORD_AXIS = unit((-0.13, -0.14, 1.0))
CUP_AT = 0.205          # brazier above the grip, along the torch
SPINE = [(0, 0.052, 0.640), (0, 0.034, 0.715), (0, 0.032, 0.790), (0, 0.060, 0.880), (0, 0.082, 0.970),
         (0, 0.076, 1.060), (0, 0.044, 1.140), (0, 0.012, 1.205), (0, 0.004, 1.275)]
SKULL_TOP = 1.550
EYE = vec(0.055, -0.108, 0.158)      # in the skull's frame


def wrist(elbow, grip):
    return grip + unit(elbow - grip) * 0.070


WRIST_L, WRIST_R = wrist(ELBOW_L, GRIP_L), wrist(ELBOW_R, GRIP_R)


def spline(points, k):
    """Catmull-Rom through points; k counts control points."""
    n = len(points) - 1
    i = max(0, min(int(k), n - 1))
    t = k - i
    p0, p1, p2, p3 = (np.asarray(points[max(0, min(n, i + d))], dtype=np.float64) for d in (-1, 0, 1, 2))
    return 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                  + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)


def resample(points, count):
    n = len(points) - 1
    return [spline(points, n * i / (count - 1)) for i in range(count)]


def spine_at(z):
    lo, hi = 0.0, len(SPINE) - 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if spline(SPINE, mid)[2] < z else (lo, mid)
    return spline(SPINE, lo)


def frame(origin, z, y):
    """4x4 with the given Z axis and Y as near as it goes to `y`."""
    z = unit(z)
    y = unit(np.asarray(y) - z * np.dot(y, z))
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = np.cross(y, z), y, z, origin
    return m


def euler(x=0.0, y=0.0, z=0.0):
    return np.array(Matrix.Rotation(math.radians(z), 3, "Z") @ Matrix.Rotation(math.radians(y), 3, "Y")
                    @ Matrix.Rotation(math.radians(x), 3, "X"))


# ----------------------------------------------------- signed distance fields

class Field:
    """A distance function with the box it lives in."""

    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, np.asarray(lo, float), np.asarray(hi, float)

    def __call__(self, p):
        return self.f(p)


def length(v):
    return np.sqrt(np.einsum("ij,ij->i", v, v))


def f32(v):
    return np.asarray(v, dtype=np.float32)


def cone(a, b, ra, rb=None):
    """Round cone, or a capsule."""
    rb = ra if rb is None else rb
    return tube([a, b], [ra, rb])


def ball(c, r):
    c = f32(c)
    return Field(lambda p: length(p - c) - np.float32(r), c - r, c + r)


def ell(c, radii, rot=None):
    c, r = f32(c), f32(radii)
    m = None if rot is None else f32(rot)

    def f(p):
        q = p - c
        if m is not None:
            q = q @ m
        k0, k1 = length(q / r), length(q / (r * r))
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
    big = np.full(3, float(max(radii))) if m is not None else r
    return Field(f, c - big, c + big)


def tube(points, radii, up=None, tall=1.0):
    """Tube along a polyline. With `up`, the section is stretched `tall` times that way."""
    pts = [f32(p) for p in points]
    if np.isscalar(radii):
        radii = [radii] * len(pts)
    if len(radii) != len(pts):
        radii = [float(np.interp(i / (len(pts) - 1), np.linspace(0, 1, len(radii)), radii)) for i in range(len(pts))]
    top = None if up is None else f32(unit(up))

    def f(p):
        best = None
        for a, b, ra, rb in zip(pts, pts[1:], radii, radii[1:]):
            ab = b - a
            t = np.clip((p - a) @ ab / max(float(ab @ ab), 1e-12), 0.0, 1.0)
            q = p - a - t[:, None] * ab
            r = ra + (rb - ra) * t
            if top is None:
                d = length(q) - r
            else:
                h = q @ top
                side = np.maximum(np.einsum("ij,ij->i", q, q) - h * h, 0.0)
                d = np.sqrt(side + (h / tall) ** 2) - r
            best = d if best is None else np.minimum(best, d)
        return best.astype(np.float32)
    big = max(radii) * max(tall, 1.0)
    return Field(f, np.min(pts, axis=0) - big, np.max(pts, axis=0) + big)


def plate(a, b, c, thick):
    """A triangle with rounded thickness."""
    a, b, c = f32(a), f32(b), f32(c)
    n = np.cross(b - a, c - a)
    n = n / np.linalg.norm(n)

    def f(p):
        inside = np.ones(len(p), bool)
        edge = np.full(len(p), 9.0, np.float32)
        for u, v in ((a, b), (b, c), (c, a)):
            uv = v - u
            inside &= ((p - u) @ np.cross(n, uv)) >= 0
            t = np.clip((p - u) @ uv / float(uv @ uv), 0, 1)
            edge = np.minimum(edge, length(p - u - t[:, None] * uv))
        return np.where(inside, np.abs((p - a) @ n), edge) - np.float32(thick)
    pts = np.array([a, b, c])
    return Field(f, pts.min(0) - thick, pts.max(0) + thick)


def box(c, half, round_, rot=None):
    c, h = f32(c), f32(half) - np.float32(round_)
    m = None if rot is None else f32(rot)

    def f(p):
        q = p - c
        if m is not None:
            q = q @ m
        q = np.abs(q) - h
        return length(np.maximum(q, 0)) + np.minimum(q.max(axis=1), 0) - np.float32(round_)
    big = np.full(3, float(np.linalg.norm(half))) if m is not None else np.asarray(half)
    return Field(f, c - big, c + big)


def smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def join(k, *fields):
    def f(p):
        d = fields[0](p)
        for g in fields[1:]:
            d = smin(d, g(p), k)
        return d
    return Field(f, np.min([g.lo for g in fields], axis=0) - k * 0.25, np.max([g.hi for g in fields], axis=0) + k * 0.25)


def cut(k, body, *tools):
    def f(p):
        d = body(p)
        for g in tools:
            d = -smin(-d, g(p), k)
        return d
    return Field(f, body.lo, body.hi)


def mirror(g):
    """The field and its reflection in x = 0."""
    def f(p):
        q = p.copy()
        q[:, 0] = np.abs(q[:, 0])
        return g(q)
    reach = max(abs(g.lo[0]), abs(g.hi[0]))
    return Field(f, (-reach, g.lo[1], g.lo[2]), (reach, g.hi[1], g.hi[2]))


def placed(g, m):
    """A field built in a local frame, moved by the rigid 4x4 `m`."""
    r, o = f32(m[:3, :3]), f32(m[:3, 3])
    corners = np.array([[(g.lo, g.hi)[i][0], (g.lo, g.hi)[j][1], (g.lo, g.hi)[k][2]]
                        for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ m[:3, :3].T + m[:3, 3]
    return Field(lambda p: g((p - o) @ r), corners.min(0), corners.max(0))


def bumped(g, height, reach):
    """Adds a carved relief; `height(p)` is in metres, outwards."""
    return Field(lambda p: g(p) - height(p), g.lo - reach, g.hi + reach)


def above_ground(g):
    return Field(lambda p: np.maximum(g(p), -p[:, 2]), (g.lo[0], g.lo[1], max(g.lo[2], -0.004)), g.hi)


# --------------------------------------------------------------------- noise

def hashed(i, j, k, seed):
    n = (i.astype(np.uint32) * np.uint32(374761393)) ^ (j.astype(np.uint32) * np.uint32(668265263)) \
        ^ (k.astype(np.uint32) * np.uint32(2246822519)) ^ np.uint32((seed * 2654435761) & 0xffffffff)
    n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
    n = (n ^ (n >> np.uint32(16))) * np.uint32(2246822519)
    return ((n ^ (n >> np.uint32(15))) >> np.uint32(8)).astype(np.float32) / np.float32(1 << 24)


def noise(p, seed=0):
    """Smooth value noise, 0 to 1."""
    base = np.floor(p)
    t = p - base
    t = t * t * (3.0 - 2.0 * t)
    i, j, k = (base[:, a].astype(np.int32) for a in range(3))
    out = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (t[:, 0] if a else 1 - t[:, 0]) * (t[:, 1] if b else 1 - t[:, 1]) * (t[:, 2] if c else 1 - t[:, 2])
                out = out + w * hashed(i + a, j + b, k + c, seed)
    return out


def fbm(p, seed=0, octaves=3):
    total, scale = 0.0, 0.0
    for o in range(octaves):
        total = total + noise(p * (2.0 ** o), seed + o * 17) * 0.5 ** o
        scale += 0.5 ** o
    return total / scale


def cells(p, seed=0):
    """Voronoi: nearest and second distances and a random tone per cell."""
    base = np.floor(p)
    i, j, k = (base[:, a].astype(np.int32) for a in range(3))
    f1 = np.full(len(p), 9.0, np.float32)
    f2 = f1.copy()
    tone = np.zeros(len(p), np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                ia, jb, kc = i + a, j + b, k + c
                d = ((base[:, 0] + a + hashed(ia, jb, kc, seed) - p[:, 0]) ** 2
                     + (base[:, 1] + b + hashed(ia, jb, kc, seed + 1) - p[:, 1]) ** 2
                     + (base[:, 2] + c + hashed(ia, jb, kc, seed + 2) - p[:, 2]) ** 2)
                near = d < f1
                f2 = np.where(near, f1, np.minimum(f2, d))
                tone = np.where(near, hashed(ia, jb, kc, seed + 3), tone)
                f1 = np.where(near, d, f1)
    return np.sqrt(f1), np.sqrt(f2), tone


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------- meshing

def surface_nets(field, voxel):
    """Meshes a field: one vertex per crossed cell, slid onto the surface afterwards."""
    lo = field.lo - voxel * 2.5
    n = np.ceil((field.hi - field.lo) / voxel).astype(int) + 6
    # Sample the middle of every 4x4x4 block, then fill in only the blocks near the surface.
    blocks = -(-n // 4)
    grid = np.stack(np.meshgrid(*(np.arange(b) for b in blocks), indexing="ij"), -1).reshape(-1, 3)
    rough = field(f32(lo + (grid * 4 + 1.5) * voxel))
    v = rough.reshape(blocks).repeat(4, 0).repeat(4, 1).repeat(4, 2)[:n[0], :n[1], :n[2]].astype(np.float32)
    inner = np.stack(np.meshgrid(*[np.arange(4)] * 3, indexing="ij"), -1).reshape(-1, 3)
    fine = (grid[np.abs(rough) < voxel * 5.5][:, None] * 4 + inner).reshape(-1, 3)
    fine = fine[(fine < n).all(1)]
    for part in np.array_split(fine, len(fine) // 300000 + 1):
        v[tuple(part.T)] = field(f32(lo + part * voxel))
    inside = v < 0
    m = n - 1
    total, count = np.zeros((*m, 3), np.float32), np.zeros(m, np.float32)
    corner = lambda g, c: g[c[0]:c[0] + m[0], c[1]:c[1] + m[1], c[2]:c[2] + m[2]]
    for axis in range(3):
        others = [a for a in range(3) if a != axis]
        for b in (0, 1):
            for c in (0, 1):
                c0 = [0, 0, 0]
                c0[others[0]], c0[others[1]] = b, c
                c1 = list(c0)
                c1[axis] = 1
                v0, v1 = corner(v, c0), corner(v, c1)
                hit = corner(inside, c0) != corner(inside, c1)
                t = np.where(hit, v0 / np.where(hit, v0 - v1, 1), 0)
                at = np.zeros((*m, 3), np.float32) + f32(c0)
                at[..., axis] = t
                total += at * hit[..., None]
                count += hit
    live = count > 0
    index = np.full(m, -1, np.int64)
    index[live] = np.arange(live.sum())
    where = np.argwhere(live)
    verts = (where + total[live] / count[live][:, None]) * voxel + lo
    quads = []
    for axis in range(3):
        b, c = (axis + 1) % 3, (axis + 2) % 3
        a0 = [slice(1, None)] * 3
        a0[axis] = slice(None, -1)
        a1 = list(a0)
        a1[axis] = slice(1, None)
        i0, i1 = inside[tuple(a0)], inside[tuple(a1)]
        cross = np.argwhere(i0 != i1)
        out = i0[tuple(cross.T)]
        cross[:, b] += 1
        cross[:, c] += 1
        eb, ec = np.eye(3, dtype=int)[b], np.eye(3, dtype=int)[c]
        ring = [index[tuple((cross - o).T)] for o in (eb + ec, ec, 0 * eb, eb)]
        q = np.stack(ring, 1)
        q[~out] = q[~out][:, ::-1]
        quads.append(q)
    verts = f32(verts)
    for _ in range(3):
        d = field(verts)
        verts = verts - gradient(field, verts, voxel * 0.25) * np.clip(d, -voxel, voxel)[:, None]
    return verts, np.concatenate(quads)


def gradient(field, p, h):
    """Unit gradient from four samples at the corners of a tetrahedron."""
    g = np.zeros_like(p)
    for s in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
        s = f32(s)
        g += s * field(p + s * np.float32(h))[:, None]
    return g / np.maximum(length(g), 1e-9)[:, None]


# -------------------------------------------------------------------- pieces

class Piece:
    """One rigid lump: a field to mesh, or a ready mesh with a painted parameter pair."""

    def __init__(self, name, atlas, bone, paint, field=None, tris=100, voxel=0.004, mesh=None, m=None, grain=None, extra=None):
        self.name, self.atlas, self.bone, self.paint = name, atlas, bone, paint
        self.field, self.tris, self.voxel, self.mesh = field, tris, voxel, mesh
        self.m = np.eye(4) if m is None else m                  # local frame, for the painter
        self.grain = None if grain is None else f32(unit(grain))  # brush direction
        self.extra = extra


PIECES = []


def add(*args, **kw):
    PIECES.append(Piece(*args, **kw))
    return PIECES[-1]


def surface_line(field, points, seed, jitter=0.004, count=26):
    """A jagged polyline lying on a field's surface, for cracks and sutures."""
    rng = np.random.default_rng(seed)
    p = f32(resample([np.asarray(q, float) for q in points], count))
    p[1:-1] += f32(rng.normal(0, jitter, (count - 2, 3)))
    for _ in range(6):
        p = p - gradient(field, p, 0.001) * field(p)[:, None]
    return p


def build_skull():
    m = np.eye(4)
    m[:3, :3] = euler(x=5)
    m[:3, 3] = (0, -0.022, SKULL_TOP - 0.3705)

    brow = tube(resample([(0.006, -0.146, 0.186), (0.042, -0.160, 0.202), (0.088, -0.142, 0.217), (0.118, -0.100, 0.200),
                          (0.117, -0.082, 0.172)], 9), [0.012, 0.0185, 0.0175, 0.011, 0.006])
    cheek = tube(resample([(0.046, -0.136, 0.116), (0.090, -0.122, 0.118), (0.125, -0.066, 0.134), (0.130, 0.004, 0.150)], 8),
                 [0.013, 0.021, 0.014, 0.008])
    half = join(0.022, ell((0, 0.032, 0.236), (0.141, 0.160, 0.1345)), ell((0, -0.070, 0.240), (0.118, 0.078, 0.088)),
                ell((0, -0.085, 0.150), (0.088, 0.066, 0.075)), ell((0, -0.098, 0.098), (0.060, 0.058, 0.036)))
    half = join(0.028, half, brow, cheek, cone((0, -0.146, 0.192), (0, -0.166, 0.146), 0.013, 0.008))
    half = cut(0.030, half, ell((0.164, -0.040, 0.206), (0.029, 0.055, 0.046)), ell((0.098, -0.095, 0.074), (0.032, 0.060, 0.026)))
    half = cut(0.009, half, ell((0.057, -0.152, 0.159), (0.0405, 0.066, 0.0365), euler(y=14)))
    half = cut(0.005, half, cone((0.003, -0.176, 0.138), (0.012, -0.162, 0.103), 0.007, 0.0135))
    whole = mirror(half)
    # Battle damage: a bite out of the crown and a chip in one brow.
    whole = cut(0.006, whole, ell((-0.100, -0.020, 0.372), (0.030, 0.042, 0.024), euler(y=-34, z=20)),
                ell((0.103, -0.168, 0.232), (0.009, 0.030, 0.016), euler(y=25)))

    lines = [surface_line(whole, p, s) for s, p in enumerate((
        [(-0.090, -0.050, 0.350), (-0.075, -0.110, 0.310), (-0.050, -0.135, 0.265), (-0.062, -0.145, 0.225)],
        [(-0.070, -0.115, 0.300), (-0.030, -0.130, 0.290), (-0.012, -0.140, 0.262)],
        [(0.060, 0.170, 0.280), (0.085, 0.120, 0.330), (0.110, 0.060, 0.310), (0.135, 0.030, 0.260)],
        [(-0.100, 0.030, 0.345), (-0.105, 0.090, 0.310), (-0.085, 0.150, 0.270), (-0.095, 0.160, 0.215)]))]
    suture = [surface_line(whole, [(-0.138, 0.040, 0.250), (-0.09, 0.035, 0.345), (0, 0.030, 0.372), (0.09, 0.035, 0.345),
                                   (0.138, 0.040, 0.250)], 9, 0.0025, 60)]
    extra = {"cracks": lines, "sutures": suture, "eyes": f32([flip(EYE, -1), EYE])}
    add("Skull", "skull", "Skull", "bone", placed(whole, m), 900, 0.0032, m=m, extra=extra)

    # Upper teeth, one lost.
    def tooth(angle, wide, front, deep, z0, z1, r):
        a = math.radians(angle)
        x, y = wide * math.sin(a), front - deep * math.cos(a)
        return box((x, y, (z0 + z1) / 2), (r, r * 0.72, abs(z1 - z0) / 2), r * 0.55, euler(z=angle))
    gum = tube(resample([(0.050, -0.092, 0.080), (0.036, -0.134, 0.080), (0, -0.152, 0.080), (-0.036, -0.134, 0.080),
                         (-0.050, -0.092, 0.080)], 9), 0.0095)
    upper = [tooth(a, 0.052, -0.092, 0.060, 0.086, z, r) for a, z, r in
             ((-84, 0.058, 0.0085), (-58, 0.055, 0.0090), (-34, 0.050, 0.0098), (-11, 0.053, 0.0105),
              (12, 0.052, 0.0105), (58, 0.056, 0.0090), (84, 0.058, 0.0085))]
    upper.append(tooth(35, 0.052, -0.092, 0.060, 0.086, 0.071, 0.0094))     # snapped off
    add("TeethUpper", "skull", "Skull", "teeth", placed(join(0.004, gum, *upper), m), 200, 0.0024, m=m)

    # Jaw, hanging a little open.
    hinge = np.eye(4)
    hinge[:3, :3] = euler(x=-9)
    pivot = vec(0, 0.002, 0.125)
    hinge[:3, 3] = pivot - hinge[:3, :3] @ pivot
    jm = m @ hinge
    side = tube(resample([(0, -0.134, 0.022), (0.032, -0.122, 0.022), (0.064, -0.078, 0.028), (0.086, -0.030, 0.042),
                          (0.099, -0.004, 0.078), (0.102, 0.002, 0.126)], 12), [0.0165, 0.0165, 0.0150, 0.0165, 0.0140, 0.0115],
                up=(0, 0, 1), tall=1.18)
    jaw = mirror(join(0.016, side, ell((0.011, -0.146, 0.015), (0.020, 0.016, 0.017)), ball((0.088, -0.016, 0.036), 0.018)))
    add("Jaw", "skull", "Skull", "bone", placed(jaw, jm), 280, 0.0030, m=jm)
    lower = [tooth(a, 0.046, -0.086, 0.054, 0.030, z, r) for a, z, r in
             ((-78, 0.050, 0.0085), (-52, 0.053, 0.0088), (-30, 0.058, 0.0085), (-10, 0.055, 0.0088), (10, 0.056, 0.0088),
              (30, 0.053, 0.0085), (52, 0.054, 0.0088), (78, 0.050, 0.0085))]
    add("TeethLower", "skull", "Skull", "teeth", placed(join(0.004, *lower), jm), 170, 0.0024, m=jm)

    for x in (-1, 1):
        add(f"Eye{x}", "skull", "Skull", "eye", placed(ball(flip(EYE, x), 0.0130), m), 32, 0.0022, m=m)


def build_spine():
    top = len(SPINE) - 1
    count = 14
    for i in range(count):
        k = 0.95 + (top - 1.0) * i / (count - 1)
        at = spline(SPINE, k)
        along = spline(SPINE, min(k + 0.1, top)) - spline(SPINE, k - 0.1)
        z = at[2]
        neck = float(smooth(1.10, 1.17, z))
        s = 1.08 - 0.22 * neck - 0.06 * i / count
        m = frame(at, along, (0, 1, 0))
        drum = join(0.006, box((0, 0, 0), (0.0255 * s, 0.0235 * s, 0.0150 * s), 0.0085 * s),
                    box((0, 0, 0.0115 * s), (0.0290 * s, 0.0265 * s, 0.0050 * s), 0.0045 * s),
                    box((0, 0, -0.0115 * s), (0.0290 * s, 0.0265 * s, 0.0050 * s), 0.0045 * s))
        thorn = cone((0, 0.016 * s, 0), (0, 0.066 * s, -0.020 * s), 0.0110 * s, 0.0075 * s)
        wing = cone((0.016 * s, 0.012 * s, 0.002), (0.049 * s, 0.026 * s, 0.006 * s), 0.0095 * s, 0.0080 * s)
        bone = "Pelvis" if i < 2 else "Skull" if i == count - 1 else "Spine"
        add(f"Vertebra{i}", "torso", bone, "bone", placed(join(0.010, drum, thorn, mirror(wing)), m), 42, 0.0030, m=m)


RIBS = [  # back height, half width, front, drop, how far round, height at the breastbone
    (1.092, 0.094, -0.084, 0.026, 158, 1.058), (1.050, 0.130, -0.106, 0.040, 160, 1.022), (1.006, 0.150, -0.122, 0.052, 160, 0.988),
    (0.961, 0.156, -0.128, 0.060, 158, 0.957), (0.916, 0.148, -0.120, 0.062, 146, 0.932), (0.873, 0.126, -0.098, 0.044, 112, None)]


def build_ribs():
    for i, (z, w, front, drop, round_, join_z) in enumerate(RIBS):
        back = spine_at(z)[1] + 0.004
        path = []
        for t in np.linspace(0, math.radians(round_), 11):
            path.append((w * math.sin(t) ** 0.8, (back + front) / 2 + (back - front) / 2 * math.cos(t),
                         z - drop * (1 - math.cos(t)) / 2 - 0.016 * math.sin(t)))
        if join_z:
            path.append((0.014, front - 0.002, join_z))
        for side in (1, -1):
            pts = resample([flip(p, side) for p in path], 17)
            r = [0.0090, 0.0088, 0.0090, 0.0088, 0.0074, 0.0084] if join_z else [0.0090, 0.0088, 0.0086, 0.0080, 0.0095]
            rib = tube(pts, r, up=(0, 0.12, 1), tall=1.50)
            add(f"Rib{i}{'L' if side > 0 else 'R'}", "torso", "Spine", "bone", rib, 62 if join_z else 50, 0.0032)

    # Breastbone: broad handle, waisted blade, pointed tip.
    top, low = vec(0, -0.090, 1.082), vec(0, -0.134, 0.925)
    m = frame((top + low) / 2, top - low, (0, 1, 0))
    blade = join(0.010, box((0, 0, 0.056), (0.031, 0.011, 0.022), 0.008), box((0, 0, 0.004), (0.0185, 0.0105, 0.044), 0.008),
                 box((0, 0, -0.043), (0.0225, 0.0105, 0.018), 0.008), cone((0, 0.002, -0.058), (0, 0.006, -0.090), 0.0105, 0.006))
    add("Sternum", "torso", "Spine", "bone", placed(blade, m), 90, 0.0032, m=m)

    for side in (1, -1):
        tag = "L" if side > 0 else "R"
        collar = tube(resample([flip(p, side) for p in ((0.022, -0.092, 1.092), (0.075, -0.098, 1.106), (0.130, -0.050, 1.128),
                                                        (0.182, -0.004, 1.140))], 9), [0.0155, 0.0105, 0.0110, 0.0160])
        add("Collar" + tag, "torso", "Spine", "bone", collar, 54, 0.0032)
        a, b, c = (flip(p, side) for p in ((0.060, 0.106, 1.090), (0.172, 0.052, 1.104), (0.082, 0.116, 0.950)))
        blade = join(0.014, plate(a, b, c, 0.0068), tube([a, c], 0.0088),
                     tube([flip((0.062, 0.114, 1.066), side), flip((0.130, 0.098, 1.100), side), flip((0.190, 0.040, 1.142), side)], [0.0085, 0.0115, 0.0140]),
                     ball(flip((0.170, 0.036, 1.098), side), 0.022))
        add("Shoulder" + tag, "torso", "Spine", "bone", blade, 100, 0.0034)


def build_pelvis():
    crest = tube(resample([(0.030, 0.076, 0.690), (0.070, 0.074, 0.742), (0.128, 0.040, 0.752), (0.166, -0.014, 0.722),
                           (0.154, -0.058, 0.676), (0.128, -0.054, 0.640)], 13), [0.014, 0.0165, 0.0165, 0.0165, 0.0160, 0.0130])
    wing = join(0.012, plate((0.040, 0.070, 0.690), (0.128, 0.040, 0.745), (0.095, 0.010, 0.612), 0.0090),
                plate((0.128, 0.040, 0.745), (0.162, -0.018, 0.715), (0.095, 0.010, 0.612), 0.0090),
                plate((0.162, -0.018, 0.715), (0.128, -0.052, 0.645), (0.095, 0.010, 0.612), 0.0100))
    socket = ball(HIP + vec(-0.002, 0, 0.004), 0.046)
    ring = join(0.010, tube(resample([(0.090, -0.022, 0.604), (0.052, -0.066, 0.598), (0.004, -0.072, 0.580)], 6), [0.019, 0.015, 0.017]),
                tube(resample([(0.090, 0.020, 0.580), (0.076, 0.026, 0.530), (0.050, -0.010, 0.516), (0.010, -0.062, 0.562)], 8),
                     [0.018, 0.021, 0.016, 0.014]))
    sacrum = join(0.014, box((0, 0.064, 0.672), (0.046, 0.018, 0.040), 0.014, euler(x=-10)),
                  cone((0, 0.070, 0.640), (0, 0.066, 0.566), 0.024, 0.010), cone((0.018, 0.066, 0.690), (0.052, 0.068, 0.690), 0.020, 0.018))
    knobs = join(0.004, *(ball((0, 0.087 + 0.002 * i, 0.694 - 0.026 * i), 0.0095) for i in range(4)))
    half = join(0.016, wing, crest, socket, ring, sacrum)
    half = join(0.008, half, knobs)
    half = cut(0.008, half, ball(HIP + vec(0.022, -0.004, -0.008), 0.040), cone((0.022, 0.12, 0.668), (0.022, 0.06, 0.668), 0.0065),
               cone((0.019, 0.12, 0.640), (0.019, 0.06, 0.640), 0.0055))
    add("Pelvis", "torso", "Pelvis", "bone", mirror(half), 460, 0.0036)


def build_leg(side):
    tag = "L" if side > 0 else "R"
    bone = "Leg_" + tag
    hip, knee, ankle = (flip(p, side) for p in (HIP, KNEE, ANKLE))
    out = vec(side, 0, 0)

    thigh = unit(knee - hip)
    across = unit(np.cross(thigh, np.cross(out, thigh)))        # knee hinge, roughly sideways
    mid = (hip + knee) / 2 + vec(side * 0.012, -0.016, 0.010)
    femur = join(0.018, ball(hip, 0.036), cone(hip, hip + vec(side * 0.040, 0.004, -0.018), 0.021, 0.024),
                 ell(hip + vec(side * 0.054, 0.006, -0.012), (0.026, 0.024, 0.032)),
                 tube(resample([hip + vec(side * 0.044, 0.004, -0.030), mid, knee - thigh * 0.030], 8), [0.0245, 0.0200, 0.0240]),
                 ell(knee - thigh * 0.014 + across * 0.021 + vec(0, 0.006, 0), (0.028, 0.034, 0.029)),
                 ell(knee - thigh * 0.014 - across * 0.021 + vec(0, 0.006, 0), (0.028, 0.034, 0.029)))
    add("Femur" + tag, "limbs", bone, "bone", femur, 140, 0.0040, grain=thigh)
    add("Patella" + tag, "limbs", bone, "bone", ell(knee + vec(side * 0.004, -0.040, 0.006), (0.024, 0.014, 0.027), euler(x=-14)), 28, 0.0036)

    shin = unit(ankle - knee)
    top, low = knee + shin * 0.030, ankle - shin * 0.004
    front = vec(0, -1, 0)
    tibia = join(0.016, ell(top + across * 0.019, (0.029, 0.031, 0.021)), ell(top - across * 0.019, (0.029, 0.031, 0.021)),
                 tube(resample([top + shin * 0.012, (top + low) / 2 + front * 0.012 - out * 0.006, low], 8), [0.0270, 0.0190, 0.0215]),
                 ball(low - out * 0.012, 0.0255), cone(top + shin * 0.03 + front * 0.020, top + shin * 0.055 + front * 0.014, 0.012, 0.009))
    fibula = tube(resample([top + out * 0.040 + shin * 0.014 + vec(0, 0.014, 0), (top + low) / 2 + out * 0.040 + vec(0, 0.012, 0),
                            low + out * 0.026 + vec(0, 0.004, -0.006)], 9), [0.0155, 0.0098, 0.0098, 0.0165])
    add("Tibia" + tag, "limbs", bone, "bone", join(0.008, tibia, fibula), 170, 0.0036, grain=shin)

    a = math.radians(36) * side
    ahead = vec(math.sin(a), -math.cos(a), 0)
    lat = vec(math.cos(a), math.sin(a), 0) * side
    base = vec(ankle[0], ankle[1], 0)
    parts = [ell(base - ahead * 0.048 + vec(0, 0, 0.031), (0.028, 0.032, 0.031)), ell(base + vec(0, 0, 0.056), (0.031, 0.034, 0.024)),
             cone(base - ahead * 0.02 + vec(0, 0, 0.048), base + ahead * 0.045 + vec(0, 0, 0.044), 0.027, 0.025)]
    foot = join(0.018, *parts)
    toes = []
    for i, (spread, reach, r) in enumerate(((-0.040, 0.112, 0.0155), (-0.019, 0.120, 0.0122), (0.001, 0.116, 0.0118),
                                            (0.020, 0.106, 0.0114), (0.038, 0.092, 0.0110))):
        start = base + ahead * 0.036 + lat * spread * 0.55 + vec(0, 0, 0.040)
        ball_ = base + ahead * reach + lat * spread * 1.15 + vec(0, 0, r + 0.004)
        tip = ball_ + ahead * (0.052 - 0.005 * i) + lat * spread * 0.32
        curl = (ball_ + tip) / 2 + vec(0, 0, 0.010)
        tip[2] = r * 0.72
        toes.append(join(0.004, tube([start, ball_], [r, r * 0.82]), ball(ball_, r * 1.18), tube([ball_, curl, tip], [r * 0.82, r * 0.92, r * 0.80])))
    add("Foot" + tag, "limbs", bone, "bone", above_ground(join(0.008, foot, *toes)), 240, 0.0032, grain=ahead)


def build_arm(side):
    tag = "L" if side > 0 else "R"
    bone, tool = "Arm_" + tag, "Torch" if side > 0 else "Sword"
    shoulder = flip(SHOULDER, side)
    elbow, grip, hand, axis = (ELBOW_L, GRIP_L, WRIST_L, TORCH_AXIS) if side > 0 else (ELBOW_R, GRIP_R, WRIST_R, SWORD_AXIS)
    along = unit(elbow - shoulder)
    fore = unit(hand - elbow)
    hinge = unit(np.cross(along, fore))
    humerus = join(0.016, ball(shoulder, 0.0345), ball(shoulder + vec(side * 0.016, -0.004, -0.012), 0.027),
                   tube(resample([shoulder + along * 0.02, (shoulder + elbow) / 2 + vec(side * 0.008, 0.006, 0), elbow - along * 0.024], 8),
                        [0.0240, 0.0172, 0.0190]),
                   ball(elbow - along * 0.008 + hinge * 0.022, 0.0215), ball(elbow - along * 0.008 - hinge * 0.022, 0.0215))
    add("Humerus" + tag, "limbs", bone, "bone", humerus, 110, 0.0038, grain=along)
    bow = np.cross(fore, hinge)
    ulna = tube(resample([elbow - fore * 0.022 + bow * 0.006, elbow + fore * 0.03 - hinge * 0.012, (elbow + hand) / 2 - hinge * 0.021, hand - hinge * 0.014], 9),
                [0.0200, 0.0175, 0.0110, 0.0105, 0.0145])
    radius = tube(resample([elbow + fore * 0.018 + hinge * 0.014, (elbow + hand) / 2 + hinge * 0.024 + bow * 0.004, hand + hinge * 0.012], 9),
                  [0.0165, 0.0112, 0.0118, 0.0185])
    add("Forearm" + tag, "limbs", bone, "bone", join(0.006, ulna, radius), 120, 0.0034, grain=fore)

    # The fist belongs to the prop's bone, so the wrist is what bends.
    back = elbow - grip
    back = unit(back - axis * np.dot(back, axis))
    lateral = np.cross(axis, back)
    lateral = lateral if lateral[0] * side > 0 else -lateral
    hold = 0.0195                                              # handle radius under the fingers

    def at(degrees, r, h):
        a = math.radians(degrees)
        return grip + (back * math.cos(a) + lateral * math.sin(a)) * r + axis * h
    parts = [ell(hand - fore * -0.004, (0.0235, 0.0235, 0.0235))]
    fingers = []
    for h, r in ((0.0360, 0.0118), (0.0122, 0.0122), (-0.0120, 0.0118), (-0.0352, 0.0108)):
        ring = hold + r * 0.86
        knuckle = at(84, ring + 0.010, h * 1.06)
        parts.append(tube([hand + axis * h * 0.35, knuckle], [r * 1.02, r * 0.84]))
        bend, last, tip = at(158, ring + 0.007, h), at(218, ring + 0.001, h * 0.97), at(268, ring, h * 0.95)
        fingers.append(join(0.004, ball(knuckle, r * 1.24), tube([knuckle, bend], [r * 0.90, r * 0.86]), ball(bend, r * 1.10),
                            tube([bend, last, tip], [r * 0.86, r * 0.90, r * 0.78])))
    t0, t1, t2 = at(-34, hold + 0.026, 0.012), at(-84, hold + 0.016, 0.036), at(-136, hold + 0.012, 0.050)
    thumb = join(0.004, tube([hand, t0], [0.016, 0.013]), ball(t0, 0.0150), tube([t0, t1, t2], [0.0118, 0.0125, 0.0095]))
    add("Hand" + tag, "limbs", tool, "bone", join(0.004, join(0.010, *parts), *fingers, thumb), 280, 0.0028, grain=axis)


# --------------------------------------------------------------- torch, sword

def build_torch():
    m = frame(GRIP_L, TORCH_AXIS, (0, 1, 0))
    path = [(0.000, 0.004, -0.225), (0.007, 0.000, -0.150), (-0.004, 0.002, -0.070), (0, 0, 0), (0.003, 0.001, 0.075),
            (-0.004, -0.004, 0.140), (0, 0, CUP_AT + 0.010)]
    shaft = tube(resample(path, 15), [0.0190, 0.0225, 0.0180, 0.0170, 0.0180, 0.0205, 0.0225])

    def gnarl(p):
        a = np.arctan2(p[:, 1], p[:, 0]) - p[:, 2] * 11.0
        z = p[:, 2]
        h = 0.0022 * np.cos(3 * a) + 0.0012 * np.cos(7 * a + 1.0)
        for at, turn, size in ((-0.165, 0.6, 0.011), (-0.095, 3.4, 0.009), (0.105, 4.6, 0.009), (0.150, 1.4, 0.007)):
            h = h + size * np.exp(-((z - at) / 0.017) ** 2) * np.maximum(np.cos(np.arctan2(p[:, 1], p[:, 0]) - turn), 0) ** 2
        return h.astype(np.float32)
    stub = tube([(0.012, 0.006, -0.172), (0.034, 0.018, -0.150)], [0.011, 0.008])
    wood = join(0.005, bumped(shaft, gnarl, 0.013), stub)
    add("TorchShaft", "gear", "Torch", "wood", placed(wood, m), 160, 0.0034, m=m, grain=TORCH_AXIS)

    # Forged brazier: collar, bowl, five claws and a rim.
    c = CUP_AT
    bowl = cut(0.004, ell((0, 0, c + 0.056), (0.058, 0.058, 0.050)), ell((0, 0, c + 0.074), (0.050, 0.050, 0.050)),
               box((0, 0, c + 0.110), (0.09, 0.09, 0.046), 0.002))

    def hoop(z, r, thick, tall):
        return tube([(r * math.cos(t), r * math.sin(t), z) for t in np.linspace(0, TAU, 17)], thick, up=(0, 0, 1), tall=tall)
    iron = [bowl, box((0, 0, c + 0.004), (0.0285, 0.0285, 0.0130), 0.007), hoop(c - 0.020, 0.0225, 0.0062, 1.5), hoop(c + 0.066, 0.0565, 0.0060, 1.6)]
    for i in range(5):
        a = TAU * i / 5 + 0.3
        ray = vec(math.cos(a), math.sin(a), 0)
        up = vec(0, 0, 1)
        iron.append(tube([ray * 0.026 + up * (c + 0.004), ray * 0.056 + up * (c + 0.030), ray * 0.066 + up * (c + 0.068),
                          ray * 0.070 + up * (c + 0.098), ray * 0.058 + up * (c + 0.124)], [0.0080, 0.0085, 0.0085, 0.0072, 0.0030]))
        iron.append(ball(ray * 0.066 + up * (c + 0.066), 0.0110))
    add("Brazier", "gear", "Torch", "iron", placed(join(0.004, *iron), m), 340, 0.0030, m=m)
    return m


def tongue(points, radii, sides, layer, flat=0.75, turn=0.0):
    """A lofted lick of fire closed to a point; parameters are (height 0-1, layer)."""
    n = len(points)
    verts, params, faces = [], [], []
    u = vec(math.cos(turn), math.sin(turn), 0)
    for i, p in enumerate(points):
        along = unit(np.asarray(points[min(i + 1, n - 1)]) - np.asarray(points[max(i - 1, 0)]))
        u = unit(u - along * np.dot(u, along))
        v = np.cross(along, u)
        for s in range(sides):
            a = TAU * s / sides
            verts.append(np.asarray(p) + (u * math.cos(a) + v * math.sin(a) * flat) * radii[i])
            params.append((i / (n - 1), layer))
    # Pointed ends: the first and last ring shrink to single vertices.
    rows = [[i * sides + s for s in range(sides)] for i in range(n)]
    for low, high in zip(rows, rows[1:]):
        for s in range(sides):
            d = (s + 1) % sides
            faces.append((low[s], low[d], high[d], high[s]))
    verts, params = list(verts), list(params)
    for row, end in ((rows[0], points[0]), (rows[-1], points[-1])):
        for i in row:
            verts[i] = np.asarray(end, float)
    return weld(verts, faces, params)


def weld(verts, faces, params):
    """Merges coincident points and drops what collapses."""
    keys, remap, out, keep = {}, [], [], []
    for v, q in zip(verts, params):
        key = tuple(np.round(v, 6))
        if key not in keys:
            keys[key] = len(out)
            out.append(v)
            keep.append(q)
        remap.append(keys[key])
    polys = []
    for f in faces:
        ring = []
        for i in f:
            if remap[i] not in ring:
                ring.append(remap[i])
        if len(ring) >= 3:
            polys.append(tuple(ring))
    return np.array(out), polys, np.array(keep)


def build_flame(m):
    """Cream core, golden licks round it, amber tongues outside, two sparks."""
    base = CUP_AT + 0.040

    def lick(name, layer, foot, height, lean, swirl, wide, sides, rows, flat=0.8):
        pts, radii = [], []
        for i in range(rows):
            t = i / (rows - 1)
            a = lean + swirl * t
            r = foot * (1.0 + 1.0 * math.sin(math.pi * min(t * 1.25, 1.0))) * (1.0 - 0.35 * t) + 0.016 * t * t
            sway = 0.010 * math.sin(t * 5.0 + lean) * t
            pts.append(vec(math.cos(a) * r + sway, math.sin(a) * r, base + height * t))
            radii.append(wide * math.sin(math.pi * (0.10 + 0.90 * t) ** 0.72) * (1.0 - 0.25 * t) if 0 < i < rows - 1 else 0.0)
        v, f, q = tongue(pts, radii, sides, layer, flat, lean)
        v = v @ m[:3, :3].T + m[:3, 3]
        add(name, "flame", "Torch", "flame", mesh=(v, f, q), m=m)
    lick("FlameCore", 0.0, 0.000, 0.262, 0.4, 0.0, 0.050, 7, 7, 1.0)
    for i, (a, h) in enumerate(((0.9, 0.215), (3.0, 0.235), (5.1, 0.190))):
        lick(f"FlameMid{i}", 0.5, 0.022, h, a, 1.0, 0.032, 6, 6)
    for i, (a, h) in enumerate(((0.0, 0.150), (1.3, 0.178), (2.4, 0.135), (3.8, 0.185), (4.9, 0.150))):
        lick(f"FlameOuter{i}", 1.0, 0.032, h, a, 0.75, 0.027, 5, 5)
    for i, (x, y, z, r) in enumerate(((0.030, -0.012, 0.268, 0.0085), (-0.026, 0.014, 0.292, 0.0065))):
        pts = [vec(x, y, base + z - r * 1.5), vec(x + 0.002, y, base + z), vec(x + 0.004, y, base + z + r * 2.4)]
        v, f, q = tongue(pts, [0, r, 0], 5, 0.8, 1.0)
        add(f"Spark{i}", "flame", "Torch", "flame", mesh=(v @ m[:3, :3].T + m[:3, 3], f, q), m=m)


BLADE_FROM, BLADE_LONG = 0.072, 0.500


def blade_shape(u):
    """Curved falchion: (middle offset toward the edge, back, edge) at u along it, in metres.
    The edge side is +X in the sword's frame."""
    curve = -0.062 * u * u + 0.020 * u
    wide = float(np.interp(u, (0, 0.08, 0.35, 0.62, 0.80, 0.90, 0.97, 1.0), (0.047, 0.050, 0.055, 0.068, 0.076, 0.062, 0.030, 0.0)))
    back = curve - 0.022 + (0.0 if u < 0.80 else -0.012 * (u - 0.80) / 0.20 * (1 - u) * 5)
    return back, back + wide


def build_sword():
    # Edge out to the side and a little forward, so the curve reads from front and back.
    edge = unit((-0.86, -0.50, 0))
    z = SWORD_AXIS
    x = unit(edge - z * np.dot(edge, z))
    m = np.eye(4)
    m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = x, np.cross(z, x), z, GRIP_R

    # Stations, with three notches knocked out of the edge.
    notches = {0.30: 0.011, 0.47: 0.015, 0.70: 0.010}
    us = [0.0, 0.07, 0.17, 0.38, 0.58, 0.79, 0.86, 0.93, 0.975, 1.0]
    for u in notches:
        us += [u - 0.016, u, u + 0.012]
    us = sorted(us)
    verts, faces, params = [], [], []
    for u in us:
        back, front = blade_shape(u)
        bite = notches.get(u, 0.0)
        thick = 0.0078 * (1.0 - 0.45 * u) * (1.0 if u < 0.97 else (1.0 - u) / 0.03 * 0.9 + 0.1)
        wide = front - back
        zed = BLADE_FROM + BLADE_LONG * u
        bevel = back + wide * 0.60
        for px, py, v in ((back, -0.55, 0.0), (back + wide * 0.10, -1.0, 0.10), (min(bevel, front - bite - 0.001), -0.86, 0.60), (front - bite, 0.0, 1.0),
                          (min(bevel, front - bite - 0.001), 0.86, 0.60), (back + wide * 0.10, 1.0, 0.10), (back, 0.55, 0.0)):
            verts.append(vec(px, py * thick, zed))
            params.append((u, v))
    k = 7
    for i in range(len(us) - 1):
        for s in range(k):
            d = (s + 1) % k
            faces.append((i * k + s, i * k + d, (i + 1) * k + d, (i + 1) * k + s))
    faces.append(tuple(reversed(range(k))))
    v, f, q = weld(verts, faces, params)
    add("Blade", "gear", "Sword", "steel", mesh=(v @ m[:3, :3].T + m[:3, 3], f, q), m=m, grain=SWORD_AXIS)

    guard = join(0.008, box((0, 0, 0.060), (0.030, 0.0165, 0.0125), 0.007),
                 tube(resample([(-0.088, 0, 0.040), (-0.055, 0, 0.060), (0, 0, 0.060), (0.060, 0, 0.060), (0.094, 0, 0.086)], 11),
                      [0.0095, 0.0105, 0.0130, 0.0110, 0.0095], up=(0, 1, 0), tall=1.15),
                 ball((-0.091, 0, 0.036), 0.0165), ball((0.097, 0, 0.092), 0.0165), ell((0, 0, 0.060), (0.018, 0.0215, 0.018)))
    pommel = join(0.005, ell((0, 0, -0.082), (0.0235, 0.0235, 0.0195)), ball((0, 0, -0.103), 0.0095),
                  box((0, 0, -0.062), (0.0185, 0.0185, 0.0055), 0.005))
    add("Guard", "gear", "Sword", "gold", placed(guard, m), 160, 0.0030, m=m)
    add("Pommel", "gear", "Sword", "gold", placed(pommel, m), 60, 0.0030, m=m)

    def wrap(p):
        a = np.arctan2(p[:, 1], p[:, 0])
        return (0.0020 * np.abs(np.sin(p[:, 2] * 210 + a * 0.5))).astype(np.float32)
    add("Grip", "gear", "Sword", "leather", placed(bumped(tube([(0, 0, -0.060), (0, 0, 0.052)], 0.0165), wrap, 0.002), m), 60, 0.0030, m=m)


# --------------------------------------------------------------------- cloth

def sheet(shape, cols, rows, thick=0.0028):
    """A closed two-sided cloth from shape(u, v); parameters are (u, v)."""
    grid = [[np.asarray(shape(c / cols, r / rows), float) for c in range(cols + 1)] for r in range(rows + 1)]
    g = np.array(grid)
    du, dv = np.gradient(g, axis=1), np.gradient(g, axis=0)
    n = np.cross(du, dv)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    verts = np.concatenate([(g + n * thick).reshape(-1, 3), (g - n * thick).reshape(-1, 3)])
    uv = [(c / cols, r / rows) for r in range(rows + 1) for c in range(cols + 1)] * 2
    w, half = cols + 1, (cols + 1) * (rows + 1)
    faces = []
    for r in range(rows):
        for c in range(cols):
            q = (r * w + c, r * w + c + 1, (r + 1) * w + c + 1, (r + 1) * w + c)
            faces += [q, tuple(half + i for i in reversed(q))]
    rim = [c for c in range(cols)] + [r * w + cols for r in range(rows)] + [rows * w + c for c in range(cols, 0, -1)] \
        + [r * w for r in range(rows, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]):
        faces.append((b, a, half + a, half + b))
    return verts, faces, np.array(uv)


def build_cloth():
    def jag(u, teeth):
        i = min(int(u * (len(teeth) - 1) + 1e-6), len(teeth) - 2)
        t = u * (len(teeth) - 1) - i
        return teeth[i] * (1 - t) + teeth[i + 1] * t

    # Rope of twisted cloth slung round the hips, lower on the left.
    def sling(t):
        x, y = 0.172 * math.sin(t), 0.012 - 0.092 * math.cos(t)
        return vec(x, y, 0.700 - 0.028 * math.sin(t) + 0.012 * math.cos(2 * t))
    loop = [sling(t) for t in np.linspace(0, TAU, 25)]

    def twist(p):
        a = np.arctan2(p[:, 0], -p[:, 1])
        return (0.0022 * np.sin(a * 26 + p[:, 2] * 260)).astype(np.float32)
    knot = join(0.006, ell(sling(0.42) + vec(0, -0.010, -0.002), (0.024, 0.018, 0.020)), ell(sling(0.62) + vec(0, -0.010, -0.004), (0.017, 0.014, 0.022)))
    belt = join(0.004, bumped(tube(loop, 0.0115, up=(0, 0, 1), tall=1.30), twist, 0.003), knot)
    add("Belt", "gear", "Pelvis", "cloth", belt, 160, 0.0036, extra="belt")

    front = [0.86, 1.00, 0.70, 0.93, 0.62, 0.80, 0.55]

    def flap(u, v):
        t = -0.42 + 0.98 * u
        top = sling(t)
        drop = 0.285 * v * jag(u, front)
        fold = math.sin(u * 13.0 + 0.6) * (0.004 + 0.016 * v)
        return vec(top[0] * (1 - 0.10 * v) + 0.012 * v, top[1] - 0.010 - 0.020 * math.sin(v * 2.4) + fold, top[2] - 0.004 - drop)
    v, f, q = sheet(flap, 6, 5)
    add("Loincloth", "gear", "Pelvis", "cloth", mesh=(v, f, q))

    rear = [0.60, 0.95, 0.66, 1.0, 0.72]

    def tail(u, v):
        t = 2.15 + 0.62 * u
        top = sling(t)
        drop = 0.215 * v * jag(u, rear)
        fold = math.sin(u * 9.0 + 1.0) * (0.003 + 0.013 * v)
        return vec(top[0] + 0.022 * v, top[1] + 0.010 + 0.022 * v + fold, top[2] - 0.004 - drop)
    v, f, q = sheet(tail, 4, 4)
    add("Tail", "gear", "Pelvis", "cloth", mesh=(v, f, q))

    # Shoulder scrap: over the left collarbone, torn front and back.
    over = [(0.156, 0.945), (0.157, 1.030), (0.134, 1.122), (0.072, 1.174), (-0.010, 1.182), (-0.086, 1.154), (-0.132, 1.082), (-0.146, 0.995)]
    ends_back, ends_front = [0.0, 0.9, 0.2, 1.5, 0.5, 1.3, 0.7], [1.1, 0.2, 0.9, 0.0, 0.7, 0.3, 1.2]

    def scrap(u, v):
        lo, hi = 1.0 * jag(u, ends_back), 7.0 - 1.5 * jag(u, ends_front)
        k = lo + (hi - lo) * v
        y, z = spline([(0, *p) for p in over], k)[1:]
        x = 0.052 + 0.182 * u
        z -= 0.044 * smooth(0.72, 1.0, u) + 0.012 * smooth(0.35, 0.0, u)
        end = abs(v - 0.5) * 2
        fold = math.sin(u * 14.0 + v * 2.0) * (0.004 + 0.014 * end)
        shrink = 1.0 - 0.16 * float(smooth(0.4, 1.0, u)) * end
        return vec(x + 0.010 * end * math.sin(u * 6), y * shrink + math.copysign(fold, y), z + fold * (1 - end))
    v, f, q = sheet(scrap, 6, 6)
    add("ShoulderScrap", "gear", "Spine", "cloth", mesh=(v, f, q))


# ------------------------------------------------------------------ assembly

def mesh_from(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    mesh.update()
    return mesh


def volume(mesh):
    mesh.calc_loop_triangles()
    co = [v.co for v in mesh.vertices]
    return sum(co[a].dot(co[b].cross(co[c])) for a, b, c in (t.vertices for t in mesh.loop_triangles)) / 6.0


def make_mesh(piece):
    """Low-poly triangles for a piece."""
    if piece.field:
        verts, quads = surface_nets(piece.field, piece.voxel)
        mesh = mesh_from(piece.name, verts, quads)
        obj = bpy.data.objects.new(piece.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        mod = obj.modifiers.new("Decimate", "DECIMATE")
        mod.ratio = min(1.0, piece.tris / (2.0 * len(quads)))
        mod.use_collapse_triangulate = True
        deps = bpy.context.evaluated_depsgraph_get()
        low = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), depsgraph=deps)
        bpy.data.objects.remove(obj)
        params = np.zeros((len(low.vertices), 2))
    else:
        verts, faces, params = piece.mesh
        low = mesh_from(piece.name, verts, faces)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(low)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-6)
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="SHORT_EDGE")     # last: the painter counts on triangles
    if volume(low) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(low)
    bm.free()
    if len(low.vertices) != len(params):
        params = np.zeros((len(low.vertices), 2))
        assert piece.field, piece.name + " lost its parameters"
    if piece.bone.startswith("Leg"):            # flat soles exactly on the ground
        for v in low.vertices:
            if v.co.z < 0.0012:
                v.co.z = 0.0
    return low, params


CREASE = {"steel": 26, "cloth": 60}      # degrees between faces that split the shading; 75 elsewhere


def crease(mesh, ids, atlas):
    """Crisp corners on forged steel, soft ones elsewhere, and never a normal behind its face."""
    sides = {}
    for f in mesh.polygons:
        for key in f.edge_keys:
            sides.setdefault(key, []).append(f.index)
    edges = {e.key: e for e in mesh.edges}

    def bend(key):
        pair = sides[key]
        return math.degrees(mesh.polygons[pair[0]].normal.angle(mesh.polygons[pair[1]].normal, 0)) if len(pair) == 2 else 180.0
    for key, e in edges.items():
        e.use_edge_sharp = bend(key) > CREASE.get(PIECES[ids[sides[key][0]]].paint, 75)
    for limit in (45, 30, 15, 0):
        mesh.update()
        normals = mesh.corner_normals
        bad = [f for f in mesh.polygons if any(normals[i].vector.dot(f.normal) < 0.15 for i in f.loop_indices)]
        if not bad:
            break
        for f in bad:
            for key in f.edge_keys:
                if bend(key) > limit:
                    edges[key].use_edge_sharp = True
    inward = {}
    for i in set(ids):
        if PIECES[i].field:
            own = [f for f in mesh.polygons if ids[f.index] == i]
            middle, normal = f32([f.center for f in own]), f32([f.normal for f in own])
            lost = int((np.einsum("ij,ij->i", gradient(PIECES[i].field, middle, 0.001), normal) < 0).sum())
            if lost:
                inward[PIECES[i].name] = lost
    log(f"  {atlas}: {len(bad)} faces shaded from behind, faces turned against the sculpt {inward}")


def assemble(atlas):
    """One object per atlas, carrying piece ids and paint parameters."""
    verts, faces, ids, params, spans = [], [], [], [], []
    for i, piece in enumerate(PIECES):
        if piece.atlas != atlas:
            continue
        low, q = make_mesh(piece)
        base = len(verts)
        verts += [v.co.copy() for v in low.vertices]
        faces += [tuple(base + v for v in f.vertices) for f in low.polygons]
        ids += [i] * len(low.polygons)
        params.append(q)
        spans.append((piece, base, len(verts)))
        piece.count = len(low.polygons)
    mesh = mesh_from("Skel_" + atlas, verts, faces)
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for bone in BONES:
        obj.vertex_groups.new(name=bone)
    for piece, lo, hi in spans:
        obj.vertex_groups[piece.bone].add(list(range(lo, hi)), 1.0, "REPLACE")
    mesh.shade_smooth()
    crease(mesh, ids, atlas)

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    mesh.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(74), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    pack(obj, atlas)
    return obj, np.array(ids), np.concatenate(params)


def overlap(mesh, size=512):
    """Share of covered texels claimed by more than one triangle, and the share covered."""
    uv = np.empty(len(mesh.loops) * 2, np.float32)
    mesh.uv_layers["UVMap"].data.foreach_get("uv", uv)
    hits = np.zeros((size, size), np.int32)
    for a, b, c in uv.reshape(-1, 3, 2) * size:
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-6:
            continue
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int), size)
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + 0.5, np.arange(lo[1], hi[1]) + 0.5)
        w1 = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / area
        hits[lo[1]:hi[1], lo[0]:hi[0]] += (w1 > 1e-4) & (w2 > 1e-4) & (w1 + w2 < 1 - 1e-4)
    return float((hits > 1).sum() / max((hits > 0).sum(), 1)), float((hits > 0).mean())


def pack(obj, atlas):
    """Tries the quick packers and keeps the fullest result without overlaps."""
    best = None
    start = np.empty(len(obj.data.loops) * 2, np.float32)
    obj.data.uv_layers["UVMap"].data.foreach_get("uv", start)
    for shape, method in (("CONCAVE", "ADD"), ("AABB", "ADD")):
        obj.data.uv_layers["UVMap"].data.foreach_set("uv", start)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method=method, margin=0.002, shape_method=shape)
        bpy.ops.object.mode_set(mode="OBJECT")
        double, filled = overlap(obj.data)
        stamp(f"{atlas} packed {shape}/{method}: {filled:.1%} filled, {double:.2%} overlapping")
        score = filled if double < 0.004 else -double
        if best is None or score > best[0]:
            uv = np.empty(len(start), np.float32)
            obj.data.uv_layers["UVMap"].data.foreach_get("uv", uv)
            best = (score, uv)
    obj.data.uv_layers["UVMap"].data.foreach_set("uv", best[1])


# ------------------------------------------------------------------- baking

def rasterise(obj, ids, params, size):
    """Per covered texel: position, normal, tangent frame, parameters, piece id."""
    mesh = obj.data
    mesh.calc_tangents(uvmap="UVMap")
    n = len(mesh.loops)
    uv, nor, tan, sign, vi = np.empty(n * 2, np.float32), np.empty(n * 3, np.float32), np.empty(n * 3, np.float32), np.empty(n, np.float32), np.empty(n, np.int32)
    mesh.uv_layers["UVMap"].data.foreach_get("uv", uv)
    mesh.loops.foreach_get("normal", nor)
    mesh.loops.foreach_get("tangent", tan)
    mesh.loops.foreach_get("bitangent_sign", sign)
    mesh.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(mesh.vertices) * 3, np.float32)
    mesh.vertices.foreach_get("co", co)
    uv, nor, tan, co = uv.reshape(-1, 2), nor.reshape(-1, 3), tan.reshape(-1, 3), co.reshape(-1, 3)
    px = np.stack([uv[:, 0] * size, (1 - uv[:, 1]) * size], 1)
    where, tri, bary = [], [], []
    for t in range(len(mesh.polygons)):
        a, b, c = px[t * 3], px[t * 3 + 1], px[t * 3 + 2]
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(area) < 1e-9:
            continue
        x0, y0 = np.floor(np.minimum(np.minimum(a, b), c) - 0.5).astype(int)
        x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c) + 0.5).astype(int)
        x, y = np.meshgrid(np.arange(max(x0, 0), min(x1, size - 1) + 1), np.arange(max(y0, 0), min(y1, size - 1) + 1))
        x, y = x.ravel(), y.ravel()
        qx, qy = x + 0.5, y + 0.5
        w1 = ((qx - a[0]) * (c[1] - a[1]) - (qy - a[1]) * (c[0] - a[0])) / area
        w2 = ((b[0] - a[0]) * (qy - a[1]) - (b[1] - a[1]) * (qx - a[0])) / area
        w = np.stack([1 - w1 - w2, w1, w2], 1)
        slack = 0.35 * max(np.abs(b - a).max(), np.abs(c - a).max(), np.abs(c - b).max()) / abs(area)
        ok = w.min(1) >= -min(slack, 0.5)
        where.append(y[ok] * size + x[ok])
        tri.append(np.full(ok.sum(), t))
        bary.append(np.clip(w[ok], 0, 1))
    where, tri, bary = np.concatenate(where), np.concatenate(tri), f32(np.concatenate(bary))
    where, first = np.unique(where, return_index=True)
    tri, bary = tri[first], bary[first]
    bary /= bary.sum(1, keepdims=True)
    loops = tri[:, None] * 3 + np.arange(3)

    def mix(values):
        return np.einsum("ij,ijk->ik", bary, values[loops])

    def norm(v):
        return v / np.maximum(length(v), 1e-9)[:, None]
    normal, tangent = norm(mix(nor)), mix(tan)
    tangent = norm(tangent - normal * np.einsum("ij,ij->i", tangent, normal)[:, None])
    data = {"at": where, "P": mix(co[vi]), "N": normal, "T": tangent,
            "B": np.cross(normal, tangent) * sign[loops[:, 0]][:, None], "Q": mix(f32(params)[vi]), "id": ids[tri]}
    mesh.free_tangents()
    return data


def scene_distance(p, reach):
    d = np.full(len(p), 1.0, np.float32)
    for piece in PIECES:
        if piece.field is None or piece.paint == "eye":
            continue
        near = np.all((p > piece.field.lo - reach) & (p < piece.field.hi + reach), axis=1)
        if near.any():
            d[near] = np.minimum(d[near], piece.field(p[near]))
    return d


def line_distance(p, line):
    """Distance to a polyline, exact within 8 mm of each segment."""
    best = np.full(len(p), 9.0, np.float32)
    for a, b in zip(line, line[1:]):
        near = np.flatnonzero(((p > np.minimum(a, b) - 0.008) & (p < np.maximum(a, b) + 0.008)).all(1))
        q, ab = p[near] - a, b - a
        t = np.clip(q @ ab / max(float(ab @ ab), 1e-12), 0, 1)
        best[near] = np.minimum(best[near], length(q - t[:, None] * ab))
    return best


# ------------------------------------------------------------------ painting

def rgb(code):
    return np.array([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def ramp(t, stops):
    """Colour ramp of (position, hex)."""
    xs = [s[0] for s in stops]
    cs = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(t, xs, cs[:, a]) for a in range(3)], 1).astype(np.float32)


def blend(a, b, t):
    b = rgb(b) if isinstance(b, str) else b
    return a + (b - a) * t[:, None]


def strokes(p, grain, scale, seed, stretch=0.30):
    """Overlapping flat daubs, longer along `grain`. Returns a tone from -1 to 1."""
    if grain is not None:
        p = p - (p @ grain)[:, None] * grain * (1 - stretch)
    q = p * scale
    q = q + (np.stack([noise(q * 0.9 + 5, seed + 31), noise(q * 0.9 + 9, seed + 32), noise(q * 0.9 + 13, seed + 33)], 1) - 0.5) * 1.1
    f1, f2, tone = cells(q, seed)
    return (tone * 2 - 1) * smooth(0.0, 0.16, f2 - f1)


def relief(piece, p, local, q):
    """Height in metres of detail too fine for the sculpt, for the normal map."""
    kind = piece.paint
    if kind == "bone":
        g = p if piece.grain is None else p - (p @ piece.grain)[:, None] * piece.grain * 0.75
        h = 0.0011 * fbm(g * 95, 3, 2) + 0.0012 * strokes(p, piece.grain, 62, 11, 0.34) * 0.5
        h -= 0.0016 * crack_mask(piece, p, local)
        if piece.extra and "sutures" in piece.extra:
            for line in piece.extra["sutures"]:
                h -= 0.0016 * np.exp(-(line_distance(local, line) / 0.0020) ** 2)
        return h
    if kind == "teeth":
        return 0.0005 * fbm(p * 180, 4, 2)
    if kind == "wood":
        a = np.arctan2(local[:, 1], local[:, 0]) - local[:, 2] * 11
        ring = np.stack([np.cos(a) * 3.4, np.sin(a) * 3.4, local[:, 2] * 16], 1)
        return 0.0022 * np.abs(fbm(ring * 1.6, 5, 3) * 2 - 1)
    if kind in ("iron", "gold"):
        f1, _, tone = cells(p * (120 if kind == "iron" else 90), 6)
        return 0.0010 * np.minimum(f1, 0.8) + 0.0004 * tone
    if kind == "steel":
        fuller = np.exp(-((q[:, 1] - 0.30) / 0.055) ** 2) * smooth(0.02, 0.06, q[:, 0]) * smooth(0.74, 0.66, q[:, 0])
        line = np.stack([local[:, 2] * 26, local[:, 0] * 520, local[:, 1] * 90], 1)
        return 0.00030 * noise(line, 8) - 0.0018 * fuller + 0.0005 * fbm(p * 60, 9, 2)
    if kind == "leather":
        return 0.0006 * fbm(p * 220, 10, 2)
    if kind == "cloth":
        return 0.0012 * fbm(p * 70, 12, 2) + 0.00022 * (np.sin(p[:, 0] * 1500 + p[:, 1] * 1100) + np.sin(p[:, 2] * 1500))
    return np.zeros(len(p), np.float32)


def crack_mask(piece, p, local):
    """Hairlines: a warped Voronoi net shown only in patches, plus the skull's drawn cracks."""
    q = p * 21 + (fbm(p * 85, 41, 2)[:, None] - 0.5) * 0.9
    f1, f2, _ = cells(q, 40)
    patch = smooth(0.60, 0.70, fbm(p * 15, 44, 2))
    mask = (1 - smooth(0.008, 0.034, f2 - f1)) * patch
    if piece.extra and "cracks" in piece.extra:
        for line in piece.extra["cracks"]:
            mask = np.maximum(mask, 1 - smooth(0.0006, 0.0024, line_distance(local, line)))
    return mask


BONE = [(0.0, "24143f"), (0.16, "452d68"), (0.32, "7d6392"), (0.48, "b39db0"), (0.62, "d8c6bd"), (0.78, "efe2cb"), (1.0, "fffaea")]
VIOLET = "2c1850"


def paint(piece, p, n, ao, curve, local, q, base_n):
    """Base colour (sRGB), roughness, metallic, emission."""
    kind, grain = piece.paint, piece.grain
    big, small = strokes(p, grain, 30, 20), strokes(p, grain, 74, 24)
    edge = smooth(75, 230, curve)
    pit = smooth(-25, -190, curve)
    shade = 1 - ao
    up = base_n[:, 2]
    emit = np.zeros((len(p), 3), np.float32)
    metal = np.zeros(len(p), np.float32)
    broken = smooth(0.30, 0.62, fbm(p * 55, 60, 2))

    if kind in ("bone", "teeth"):
        tone = 0.665 + 0.075 * up + 0.060 * big + 0.045 * small + 0.10 * (fbm(p * 13, 61) - 0.5) * 2
        tone = tone + 0.24 * edge * (0.45 + 0.55 * broken) - 0.24 * pit - 0.62 * shade ** 1.15
        if kind == "teeth":
            low = local[:, 2]
            tone = tone + 0.06 - 0.30 * pit
        colour = ramp(np.clip(tone, 0, 1), BONE)
        old = smooth(0.50, 0.72, fbm(p * 17 + 3, 62)) * (1 - 0.8 * edge)
        colour = blend(colour, colour * np.array([0.93, 0.79, 0.58], np.float32), old * (0.62 if kind == "bone" else 0.85))
        # Violet dirt climbing out of the ground and settling in the cracks.
        grime = smooth(0.16, 0.0, p[:, 2]) * smooth(0.25, 0.6, fbm(p * 40, 63))
        colour = blend(colour, "5b3f7c", grime * 0.55)
        rough = 0.62 + 0.10 * small + 0.22 * shade - 0.20 * edge * broken + 0.08 * old
        if kind == "bone":
            crack = crack_mask(piece, p, local)
            halo = smooth(0.25, 1.0, crack)
            colour = blend(colour, VIOLET, halo * 0.80)
            rough = rough + 0.2 * halo
        if piece.extra and "eyes" in piece.extra:
            for line in piece.extra["sutures"]:
                d = line_distance(local, line)
                colour = blend(colour, "6d5480", (1 - smooth(0.0008, 0.0034, d)) * 0.62)
            # Sockets sink to near black, lit from within by the eyes.
            for eye in piece.extra["eyes"]:
                rel = (local - eye) / f32([1.0, 1.35, 1.0])
                hollow = smooth(0.044, 0.034, length(rel[:, [0, 2]])) * smooth(-0.158, -0.140, local[:, 1]) * smooth(-0.03, -0.06, local[:, 1])
                colour = blend(colour, "140722", hollow * 0.94)
                glow = np.exp(-np.maximum(length(rel) - 0.013, 0) / 0.0070) * hollow
                emit += rgb("ff1838") * (glow * 0.30)[:, None]
            nose = smooth(0.026, 0.017, length((local - f32([0, -0.150, 0.114])) * f32([1.0, 0.45, 0.72])))
            colour = blend(colour, "1a0a2c", nose * smooth(-0.166, -0.150, local[:, 1]) * 0.92)
    elif kind == "eye":
        centre = f32(flip(EYE, math.copysign(1, float(local[:, 0].mean()))))
        rel = unit_rows(local - centre)
        hot = smooth(0.70, 0.98, rel @ f32(unit((0, -1, 0.15))))
        colour = blend(np.tile(rgb("ff1838"), (len(p), 1)), "ffd0c0", hot)
        emit = colour.copy()
        colour = colour * 0.25
        rough = np.full(len(p), 0.5, np.float32)
    elif kind == "wood":
        a = np.arctan2(local[:, 1], local[:, 0]) - local[:, 2] * 11
        ring = np.stack([np.cos(a) * 3.4, np.sin(a) * 3.4, local[:, 2] * 16], 1)
        line = np.abs(fbm(ring * 1.6, 5, 3) * 2 - 1)
        tone = 0.34 + 0.95 * line + 0.10 * big + 0.09 * small + 0.20 * edge - 0.16 * pit - 0.55 * shade + 0.05 * up
        colour = ramp(np.clip(tone, 0, 1), [(0, "1d0b22"), (0.25, "40203a"), (0.5, "6d3a4c"), (0.75, "99604f"), (1, "cf9468")])
        char = smooth(CUP_AT - 0.075, CUP_AT, local[:, 2] + 0.02 * big)
        colour = blend(colour, "1b0d20", char * 0.75)
        rough = 0.80 - 0.18 * edge + 0.10 * small
    elif kind == "iron":
        tone = 0.36 + 0.10 * big + 0.09 * small + 0.50 * edge * (0.4 + 0.6 * broken) - 0.18 * pit - 0.45 * shade + 0.08 * up
        colour = ramp(np.clip(tone, 0, 1), [(0, "120c1f"), (0.3, "2f2a44"), (0.55, "565472"), (0.8, "8f92ab"), (1, "d5dbe6")])
        rust = smooth(0.52, 0.68, fbm(p * 38, 64)) * (1 - edge)
        colour = blend(colour, "7d3d2c", rust * 0.50)
        heat = smooth(CUP_AT + 0.050, CUP_AT + 0.115, local[:, 2])
        colour = blend(colour, "e07a2c", heat * 0.42)
        rough = 0.56 + 0.30 * rust - 0.20 * edge * broken + 0.08 * small
        metal = 0.65 * (1 - rust * 0.8)
    elif kind == "gold":
        tone = 0.56 + 0.10 * big + 0.08 * small + 0.36 * edge * (0.4 + 0.6 * broken) - 0.25 * pit - 0.55 * shade + 0.10 * up
        colour = ramp(np.clip(tone, 0, 1), [(0, "2d1233"), (0.25, "6b3428"), (0.5, "b8742a"), (0.75, "eab643"), (1, "fff0ad")])
        worn = smooth(0.55, 0.70, fbm(p * 45, 65)) * (1 - edge)
        colour = blend(colour, "553457", worn * 0.55)
        rough = 0.40 + 0.32 * worn - 0.12 * edge + 0.10 * small
        metal = 0.70 * (1 - worn * 0.7)
    elif kind == "leather":
        band = np.abs(np.sin(local[:, 2] * 210 + np.arctan2(local[:, 1], local[:, 0]) * 0.5))
        tone = 0.22 + 0.45 * band + 0.10 * small + 0.08 * big - 0.35 * shade
        colour = ramp(np.clip(tone, 0, 1), [(0, "1c0b20"), (0.4, "4e2637"), (0.75, "84503f"), (1, "b98558")])
        rough = 0.72 - 0.15 * band
    elif kind == "steel":
        u, v = q[:, 0], q[:, 1]
        brush = noise(np.stack([local[:, 2] * 24, local[:, 0] * 300, local[:, 1] * 60], 1), 70) - 0.5
        ground = smooth(0.57, 0.62, v)
        fuller = np.exp(-((v - 0.30) / 0.060) ** 2) * smooth(0.02, 0.06, u) * smooth(0.74, 0.66, u)
        lip = np.exp(-((v - 0.41) / 0.025) ** 2) * smooth(0.02, 0.06, u) * smooth(0.74, 0.66, u)
        tone = 0.40 + 0.24 * ground + 0.18 * brush + 0.09 * big + 0.05 * small - 0.24 * fuller + 0.16 * lip
        tone = tone + 0.34 * smooth(0.90, 0.985, v + 0.05 * brush) + 0.26 * smooth(0.055, 0.0, np.abs(v - 0.60)) * (0.4 + 0.6 * broken) \
            + 0.22 * smooth(0.07, 0.0, v) + 0.10 * smooth(0.55, 1.0, u) - 0.40 * shade
        colour = ramp(np.clip(tone, 0, 1), [(0, "1f1c3a"), (0.25, "484a70"), (0.5, "8490ae"), (0.75, "c3d0de"), (1, "fbffff")])
        tarnish = smooth(0.55, 0.70, fbm(p * 28, 66)) * (1 - 0.7 * ground) + smooth(0.10, 0.0, u) * 0.6
        colour = blend(colour, "5a4470", np.clip(tarnish, 0, 1) * 0.50)
        scratch = smooth(0.80, 0.86, noise(np.stack([local[:, 2] * 34 + local[:, 0] * 190, local[:, 0] * 260 - local[:, 2] * 20, local[:, 1] * 9], 1), 71))
        colour = blend(colour, "eef4fb", scratch * 0.40)
        rough = 0.40 + 0.28 * np.clip(tarnish, 0, 1) - 0.14 * ground + 0.22 * brush
        metal = np.full(len(p), 0.62, np.float32) * (1 - 0.4 * np.clip(tarnish, 0, 1))
    elif kind == "cloth":
        u, v = q[:, 0], q[:, 1]
        weave = 0.5 + 0.25 * (np.sin(p[:, 0] * 1500 + p[:, 1] * 1100) + np.sin(p[:, 2] * 1500))
        tone = 0.42 + 0.12 * big + 0.09 * small + 0.06 * (weave - 0.5) + 0.16 * (fbm(p * 24, 67) - 0.5) * 2 + 0.10 * up - 0.45 * shade
        if piece.extra == "belt":
            tone = tone + 0.12 * np.sin(np.arctan2(p[:, 0], -p[:, 1]) * 26 + p[:, 2] * 260) + 0.10 * edge
            rim = np.zeros(len(p), np.float32)
        elif piece.name == "ShoulderScrap":
            tone = tone + 0.15 * np.sin(u * 14 + v * 2)
            rim = smooth(0.10, 0.0, np.minimum(np.minimum(v, 1 - v), np.minimum(u, 1 - u)) + 0.05 * (broken - 0.5))
        else:
            tone = tone + 0.17 * np.sin(u * (13 if piece.name == "Loincloth" else 9) + 1.6) - 0.10 * v
            rim = smooth(0.12, 0.0, np.minimum(1 - v, np.minimum(u, 1 - u)) + 0.05 * (broken - 0.5))
        colour = ramp(np.clip(tone, 0, 1), [(0, "150834"), (0.25, "2a0f5e"), (0.5, "46288a"), (0.75, "6a4bab"), (1, "9c7fd2")])
        colour = blend(colour, "8f74bd", rim * 0.60)
        rough = 0.88 + 0.06 * small
    else:   # flame
        t, layer = q[:, 0], q[:, 1]
        heat = 1.02 - 0.80 * t - 0.30 * layer + 0.09 * big + 0.05 * small + 0.10 * (1 - layer)
        lines = strokes(p, f32(TORCH_AXIS), 52, 28, 0.16)
        heat = heat + 0.08 * lines
        colour = ramp(np.clip(heat, 0, 1), [(0, "d8400c"), (0.18, "f27410"), (0.42, "ff9f1c"), (0.62, "ffc828"), (0.85, "ffe978"), (1, "fff5a0")])
        emit = colour.copy()
        colour = colour * 0.35
        rough = np.full(len(p), 0.9, np.float32)
    return np.clip(colour, 0, 1), np.clip(rough, 0.18, 1.0), np.clip(metal, 0, 1), np.clip(emit, 0, 1)


def unit_rows(v):
    return v / np.maximum(length(v), 1e-9)[:, None]


def bake(obj, ids, params, atlas):
    size = SIZE * SUPER
    d = rasterise(obj, ids, params, size)
    n = len(d["at"])
    out = {"color": np.zeros((n, 3), np.float32), "orm": np.zeros((n, 3), np.float32),
           "normal": np.zeros((n, 3), np.float32), "emit": np.zeros((n, 3), np.float32)}

    def work(job):
        piece, s = job
        p, nor, q = d["P"][s], d["N"][s], d["Q"][s]
        smooth_n = nor
        curve = np.zeros(len(p), np.float32)
        if piece.field:
            for _ in range(3):      # onto the full-detail sculpt
                p = p - gradient(piece.field, p, 0.0008) * np.clip(piece.field(p), -0.004, 0.004)[:, None]
            nor = gradient(piece.field, p, 0.0010)
            # A texel that slid round a thin edge keeps the mesh normal.
            lost = np.einsum("ij,ij->i", nor, smooth_n) < 0.1
            nor[lost] = smooth_n[lost]
            h = np.float32(0.0032)
            for a in range(3):
                e = np.zeros(3, np.float32)
                e[a] = h
                curve += piece.field(p + e) + piece.field(p - e)
            curve = (curve - 6 * piece.field(p)) / (h * h)
        occluded, weights = 0.0, 0.0
        if piece.paint not in ("flame", "eye"):
            for h, w in ((0.006, 0.8), (0.014, 1.0), (0.030, 1.0), (0.060, 0.7)):
                occluded = occluded + w * np.clip((h - scene_distance(p + nor * np.float32(h), h)) / h, 0, 1)
                weights += w
            ao = 1 - np.clip(occluded / weights * 1.25, 0, 1)
        else:
            ao = np.ones(len(p), np.float32)
        m = f32(piece.m)
        inv = lambda x: (x - m[:3, 3]) @ m[:3, :3]
        local = inv(p)
        h0 = relief(piece, p, local, q)
        slope = np.zeros_like(p)
        step = np.float32(0.0011)
        for a in range(3):
            e = np.zeros(3, np.float32)
            e[a] = step
            slope[:, a] = (relief(piece, p + e, inv(p + e), q) - h0) / step
        slope -= nor * np.einsum("ij,ij->i", slope, nor)[:, None]
        slope *= np.minimum(1.0, 0.55 / np.maximum(length(slope), 1e-6))[:, None]
        fine = unit_rows(nor - slope)
        colour, rough, metal, emit = paint(piece, p, fine, ao, curve, local, q, nor)
        out["color"][s] = colour
        out["orm"][s] = np.stack([ao, rough, metal], 1)
        ts = np.stack([np.einsum("ij,ij->i", fine, d[k][s]) for k in ("T", "B", "N")], 1)
        ts[:, 2] = np.maximum(ts[:, 2], 0.12)
        out["normal"][s] = unit_rows(ts)
        out["emit"][s] = emit
    jobs = []
    for i in np.unique(d["id"]):
        s = np.flatnonzero(d["id"] == i)
        jobs += [(PIECES[i], part) for part in np.array_split(s, len(s) // 30000 + 1)]
    with ThreadPoolExecutor(12) as pool:
        list(pool.map(work, jobs))
    stamp(f"{atlas}: {n} texels painted")
    covered = np.zeros(size * size, bool)
    covered[d["at"]] = True
    log(f"  {atlas}: {covered.mean():.1%} of the atlas covered")
    fallback = {"color": None, "orm": None, "normal": (0, 0, 1), "emit": (0, 0, 0)}
    names = ["color", "orm", "normal"] + (["emit"] if atlas in ("skull", "flame") else [])
    if atlas == "flame":
        names = ["color", "emit"]
    files = {}
    for name in names:
        full = np.zeros((size * size, 3), np.float32)
        full[d["at"]] = out[name]
        image, mask = shrink(full.reshape(size, size, 3), covered.reshape(size, size))
        image = spread(image, mask, fallback[name])
        if name == "normal":
            image = image / np.maximum(np.linalg.norm(image, axis=2, keepdims=True), 1e-6) * 0.5 + 0.5
        files[name] = os.path.join(TEXTURES, f"skel_{atlas}_{'emissive' if name == 'emit' else name}.png")
        write_png(files[name], image)
    return files


def shrink(image, mask):
    s = SIZE
    m = mask.reshape(s, SUPER, s, SUPER).sum((1, 3)).astype(np.float32)
    total = (image * mask[..., None]).reshape(s, SUPER, s, SUPER, 3).sum((1, 3))
    return total / np.maximum(m, 1)[..., None], m > 0


def spread(image, mask, fallback):
    """Bleeds colours outward so filtering and mipmaps never pick up the background."""
    mean = image[mask].mean(0) if fallback is None else f32(fallback)
    image, mask = image.copy(), mask.copy()
    for _ in range(24):
        total, count = np.zeros_like(image), np.zeros(mask.shape, np.float32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                m = np.roll(mask, (dy, dx), (0, 1))
                total += np.roll(image, (dy, dx), (0, 1)) * m[..., None]
                count += m
        new = ~mask & (count > 0)
        image[new] = total[new] / count[new][:, None]
        mask |= new
    image[~mask] = mean
    return image


def write_png(path, image):
    data = (np.clip(image, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, _ = data.shape
    # Up filter: compresses painted gradients better than none.
    rows = np.concatenate([data[:1], data[1:] - data[:-1]]).reshape(h, -1)
    raw = b"".join(b"\x02" + r.tobytes() for r in rows)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ----------------------------------------------------------------- materials

def linear(code):
    c = rgb(code)
    return (*[float(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c], 1.0)


def make_material(atlas, files, glow):
    m = bpy.data.materials.new("Mat_Skel" + atlas.capitalize())
    m.use_nodes = True
    m.use_backface_culling = True
    tree = m.node_tree
    shader = tree.nodes["Principled BSDF"]
    shader.inputs["Specular IOR Level"].default_value = 0.5

    def texture(name, data):
        node = tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(files[name], check_existing=True)
        node.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        node.interpolation = "Linear"
        return node
    tree.links.new(texture("color", False).outputs["Color"], shader.inputs["Base Color"])
    if "orm" in files:
        split = tree.nodes.new("ShaderNodeSeparateColor")
        tree.links.new(texture("orm", True).outputs["Color"], split.inputs["Color"])
        tree.links.new(split.outputs["Green"], shader.inputs["Roughness"])
        tree.links.new(split.outputs["Blue"], shader.inputs["Metallic"])
        group = bpy.data.node_groups.get("glTF Material Output")
        if group is None:
            group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
            group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
        node = tree.nodes.new("ShaderNodeGroup")
        node.node_tree = group
        tree.links.new(split.outputs["Red"], node.inputs["Occlusion"])
    else:
        shader.inputs["Roughness"].default_value = 0.9
    if "normal" in files:
        bump = tree.nodes.new("ShaderNodeNormalMap")
        bump.uv_map = "UVMap"
        tree.links.new(texture("normal", True).outputs["Color"], bump.inputs["Color"])
        tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    if "emit" in files:
        tree.links.new(texture("emit", False).outputs["Color"], shader.inputs["Emission Color"])
        shader.inputs["Emission Strength"].default_value = glow
    return m


# ------------------------------------------------------------ rig and motion

def build_rig():
    joints = {
        "Root": ((0, 0, 0), (0, 0, 0.15)),
        "Pelvis": ((0, 0.03, 0.640), (0, 0.03, 0.760)),
        "Spine": (spline(SPINE, 2.0), spline(SPINE, 6.0)),
        "Skull": (spline(SPINE, 7.0), (0, 0.0, SKULL_TOP)),
        "Arm_L": (SHOULDER, WRIST_L), "Torch": (WRIST_L, WRIST_L + TORCH_AXIS * 0.25),
        "Arm_R": (flip(SHOULDER, -1), WRIST_R), "Sword": (WRIST_R, WRIST_R + SWORD_AXIS * 0.40),
        "Leg_L": (HIP, ANKLE), "Leg_R": (flip(HIP, -1), flip(ANKLE, -1)),
    }
    rig = bpy.data.objects.new("SkeletonRig", bpy.data.armatures.new("SkeletonRig"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name in BONES:
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = (Vector(p) for p in joints[name])
        if name in PARENT:
            bone.parent = rig.data.edit_bones[PARENT[name]]
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    return rig


def turned(pitch=0.0, roll=0.0, yaw=0.0):
    """+pitch nods forward, +roll tips the head to +X, +yaw turns the front toward +X."""
    return Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((0, 1, 0), math.radians(roll)) @ Quaternion((1, 0, 0), math.radians(pitch))


def about(joint, turn, offset=(0, 0, 0)):
    joint = Matrix.Translation(joint)
    return Matrix.Translation(offset) @ joint @ turn.to_matrix().to_4x4() @ joint.inverted()


class Poser:
    """Builds poses as armature-space deltas and turns them into bone channels."""

    def __init__(self, rig, points):
        self.rig, self.points = rig, points
        self.head = {b: rig.data.bones[b].head_local.copy() for b in BONES}

    def chain(self, local, legs, stretch=0.0):
        """`local` holds parent-relative (turn, offset). Legs hang from the moved hips, and
        everything rises or sinks until the lowest foot stands on the ground. The other foot
        may then slide up to `stretch` metres down its hip socket to reach the floor too."""
        world = {}
        for b in BONES:
            if b.startswith("Leg"):
                continue
            turn, offset = local.get(b, (turned(), (0, 0, 0)))
            world[b] = (world[PARENT[b]] if b in PARENT else Matrix()) @ about(self.head[b], turn, offset)
        if legs is None:            # planted: the hips give a little instead
            world["Leg_L"], world["Leg_R"] = Matrix(), Matrix()
            return world
        low = 9.0
        for b in ("Leg_L", "Leg_R"):
            hip = world["Pelvis"] @ self.head[b]
            world[b] = about(self.head[b], legs[b], hip - self.head[b])
            low = min(low, self.lowest(b, world[b]))
        lift = Matrix.Translation((0, 0, -low))
        world = {b: lift @ w if b != "Root" else w for b, w in world.items()}
        for b in ("Leg_L", "Leg_R"):
            gap = self.lowest(b, world[b])
            if stretch and gap > stretch + 0.004:
                log(f"  {b} hangs {gap - stretch:.3f} m above the ground")
            world[b] = Matrix.Translation((0, 0, -min(gap, stretch))) @ world[b]
        return world

    def lowest(self, bone, w):
        return float((self.points[bone] @ np.array(w)[2, :3]).min() + w[2][3])

    def heap(self, bone, turn, xy, lift=0.0):
        """Drops a bone's lump on the ground, its middle at xy."""
        middle = self.points[bone].mean(0)
        w = about(Vector(middle), turn)
        w = Matrix.Translation((xy[0] - middle[0], xy[1] - middle[1], 0)) @ w
        return Matrix.Translation((0, 0, lift - self.lowest(bone, w))) @ w

    def basis(self, world):
        out = {}
        for b in BONES:
            above = world[PARENT[b]] if b in PARENT else Matrix()
            rest = self.rig.data.bones[b].matrix_local
            out[b] = rest.inverted() @ above.inverted() @ world[b] @ rest
        return out


def idle_poses(poser):
    poses = []
    for i in range(8):
        a = TAU * i / 8
        dip = math.sin(a) ** 2                  # two bounces a loop
        s, c = math.sin(a), 1 - math.cos(a)
        twitch = (0, 0, 0, 0, 1, -0.6, 0, 0)[i]
        poses.append((i * 2, poser.chain({
            "Pelvis": (turned(pitch=2.0 * dip, yaw=1.5 * s), (0.004 * s, 0, -0.016 * dip)),
            "Spine": (turned(pitch=3.5 * dip, roll=1.8 * s, yaw=-2.5 * s), (0, 0, -0.003 * dip)),
            "Skull": (turned(pitch=-4.0 * dip, roll=2.5 * s + 7.0 * twitch, yaw=5.0 * s - 6.0 * twitch), (0, 0, -0.002 * dip)),
            "Arm_L": (turned(pitch=-4.0 * dip, roll=2.0 * s), (0, 0, 0)),
            "Torch": (turned(pitch=5.0 * s, roll=5.0 * math.sin(a - 0.8) + 5.0 * math.sin(0.8)), (0, 0, 0)),
            "Arm_R": (turned(pitch=5.0 * dip, roll=-2.5 * s), (0, 0, 0)),
            "Sword": (turned(pitch=6.0 * c * 0.5 + 5.0 * dip, roll=-4.0 * s), (0, 0, 0)),
        }, None)))
    return poses + [(16, poses[0][1])]


def walk_poses(poser):
    poses = []
    swing = (-19, -10, 0, 10, 19, 9, -9, -20)           # leg pitch: planted for four poses, then through the air
    splay = (0, 0, 0, 0, 0, 9, 15, 8)
    for i in range(8):
        a = TAU * i / 8
        legs = {}
        for b, side, at in (("Leg_L", 1, i), ("Leg_R", -1, (i + 4) % 8)):
            legs[b] = turned(pitch=swing[at], roll=-side * splay[at], yaw=side * 0.25 * splay[at])
        s, c = math.sin(a), math.cos(a)                  # s > 0 while the left foot carries
        jolt = (1.0, 0.45, 0.0, 0.3)[i % 4]
        poses.append((i * 2, poser.chain({
            "Pelvis": (turned(pitch=4 + 3 * jolt, roll=6.5 * s, yaw=-9 * c), (0.026 * s, -0.012, 0)),
            "Spine": (turned(pitch=4 + 5 * jolt, roll=-9.0 * s, yaw=15 * c), (0, 0, -0.004 * jolt)),
            "Skull": (turned(pitch=-6 - 7 * jolt, roll=6.0 * math.sin(a - 0.8), yaw=-6 * c), (0, 0.006 * jolt, -0.004 * jolt)),
            "Arm_L": (turned(pitch=-8 + 9 * c, roll=3 * s), (0, 0, 0)),
            "Torch": (turned(pitch=3 - 9 * math.cos(a - 0.8), roll=4 * s), (0, 0, 0)),
            "Arm_R": (turned(pitch=4 - 22 * c, roll=-4 * s, yaw=5 * c), (0, 0, 0)),
            "Sword": (turned(pitch=14 - 16 * math.cos(a - 0.8), roll=-6 * s), (0, 0, 0)),
        }, legs)))
    return poses + [(16, poses[0][1])]


def attack_poses(poser, rest):
    def pose(pelvis, spine, skull, arm_l, torch, arm_r, sword, legs, shift=(0, 0, 0)):
        return poser.chain({"Pelvis": (turned(*pelvis), shift), "Spine": (turned(*spine), (0, 0, 0)), "Skull": (turned(*skull), (0, 0, 0)),
                            "Arm_L": (turned(*arm_l), (0, 0, 0)), "Torch": (turned(*torch), (0, 0, 0)), "Arm_R": (turned(*arm_r), (0, 0, 0)),
                            "Sword": (turned(*sword), (0, 0, 0))},
                           {"Leg_L": turned(*legs[0]), "Leg_R": turned(*legs[1])}, 0.030)
    # Columns are (pitch, roll, yaw).
    draw = pose((4, 0, -8), (2, -2, -10), (-4, 0, 12), (-6, 0, 0), (4, 0, 0), (-20, 16, -3), (0, -12, 0), ((-3, 0, 0), (3, 0, 0)))
    high = pose((-5, 2, -14), (-10, -4, -18), (6, 2, 26), (6, 4, 0), (-6, 0, 0), (-38, 46, -4), (-8, -38, 0), ((-8, -2, 0), (9, 2, 0)))
    peak = pose((-7, 2, -16), (-14, -5, -21), (9, 5, 31), (10, 6, 0), (-10, 0, 0), (-50, 68, -4), (-20, -60, 0), ((-10, -2, 0), (10, 2, 0)))
    snap = pose((6, 0, 4), (12, 2, 8), (-10, 0, -8), (18, 6, -6), (-14, 0, 0), (-40, 34, 5), (80, -15, 0), ((-9, -4, 0), (15, 2, 0)))
    slash = pose((11, 0, 14), (20, 4, 20), (-20, -4, -26), (34, 10, -12), (-30, 0, 0), (-24, 0, 20), (92, 0, 4), ((-10, -5, 0), (18, 3, 0)))
    after = pose((13, 0, 18), (24, 6, 26), (-24, -5, -34), (38, 12, -14), (-34, 0, 0), (-6, 0, 30), (98, 0, 12), ((-10, -5, 0), (18, 3, 0)))
    home = pose((7, 0, 6), (9, 2, 8), (-10, -2, -12), (12, 4, -4), (-10, 0, 0), (0, 0, 10), (38, 0, 4), ((-9, 0, 0), (9, 0, 0)))
    return [(0, draw), (2, high), (3, peak), (5, snap), (6, slash), (8, after), (10, home), (12, rest)]


def collapse_poses(poser, rest):
    """Struck, then every bone drops on its own clock into a heap with the skull on show."""
    end = {
        "Pelvis": poser.heap("Pelvis", turned(pitch=-62, roll=10, yaw=24), (-0.050, 0.200)),
        "Spine": poser.heap("Spine", turned(pitch=82, roll=0, yaw=-34), (0.050, 0.100)),
        "Skull": poser.heap("Skull", turned(pitch=-10, roll=15, yaw=16), (-0.035, -0.190), 0.040),
        "Arm_L": poser.heap("Arm_L", turned(pitch=70, roll=30, yaw=70), (0.270, -0.120)),
        "Torch": poser.heap("Torch", turned(pitch=10, roll=86, yaw=-24), (0.420, -0.250)),
        "Arm_R": poser.heap("Arm_R", turned(pitch=72, roll=-20, yaw=-60), (-0.280, -0.070)),
        "Sword": poser.heap("Sword", turned(pitch=76, roll=-8, yaw=-20), (-0.330, -0.290)),
        "Leg_L": poser.heap("Leg_L", turned(pitch=84, roll=0, yaw=58), (0.300, 0.110)),
        "Leg_R": poser.heap("Leg_R", turned(pitch=84, roll=0, yaw=-52), (-0.310, 0.170)),
    }
    begin = {"Pelvis": 1, "Spine": 1, "Skull": 2, "Arm_L": 1, "Torch": 1, "Arm_R": 0, "Sword": 0, "Leg_L": 2, "Leg_R": 1}
    land = {"Pelvis": 6, "Spine": 7, "Skull": 8, "Arm_L": 7, "Torch": 8, "Arm_R": 6, "Sword": 6, "Leg_L": 7, "Leg_R": 6}
    poses = [(0, rest)]
    for f in (2, 4, 6, 8, 10):
        world = {"Root": Matrix()}
        for b, goal in end.items():
            t = max(0.0, min(1.0, (f - begin[b]) / (land[b] - begin[b])))
            middle = Vector(poser.points[b].mean(0))
            p0, p1 = middle, goal @ middle
            at = p0.lerp(p1, t ** 0.8)
            at.z = p0.z + (p1.z - p0.z) * t * t             # gravity
            if f == 8 and b != "Skull":
                at.z += 0.012                               # one rattle after landing
            turn = Quaternion().slerp(goal.to_quaternion(), t)
            if b == "Skull" and 0 < t < 1:
                turn = turned(pitch=-22 * math.sin(math.pi * t), roll=-20 * math.sin(math.pi * t)) @ turn
            w = Matrix.Translation(at) @ turn.to_matrix().to_4x4() @ Matrix.Translation(-middle)
            world[b] = Matrix.Translation((0, 0, max(0.0, -poser.lowest(b, w)))) @ w
        poses.append((f, world))
    return poses


def animate(rig, points):
    poser = Poser(rig, points)
    rest = {b: Matrix() for b in BONES}
    clips = (("Idle", 16, idle_poses(poser)), ("Walk", 16, walk_poses(poser)),
             ("Attack", 12, attack_poses(poser, rest)), ("Collapse", 10, collapse_poses(poser, rest)))
    rig.animation_data_create()
    actions = {}
    for title, long, poses in clips:
        action = bpy.data.actions.new(title)
        action.use_fake_user = True
        action.use_frame_range = True
        action.use_cyclic = title in ("Idle", "Walk")
        action.frame_start, action.frame_end = 0, long
        rig.animation_data.action = action
        for k, (f, world) in enumerate(poses):
            for b, basis in poser.basis(world).items():
                if k == 1:
                    # Godot drops tracks that never leave the rest pose. A tenth of a millimetre up
                    # and a hair of yaw on every bone keeps all twenty without sinking anything.
                    at_rest = rig.data.bones[b].matrix_local
                    basis = at_rest.inverted() @ about(poser.head[b], turned(yaw=0.03), (0, 0, 0.0001)) @ at_rest @ basis
                bone = rig.pose.bones[b]
                location, turn, _ = basis.decompose()
                if k and turn.dot(bone.rotation_quaternion) < 0:
                    turn.negate()
                bone.location, bone.rotation_quaternion = location, turn
                bone.keyframe_insert("location", frame=f, group=b)
                bone.keyframe_insert("rotation_quaternion", frame=f, group=b)
        keys = [k for curve in action.fcurves for k in curve.keyframe_points]
        for k in keys:
            k.interpolation = "CONSTANT"
        actions[title] = action
        log(f"Action {title}: {long} frames, {len(poses)} keyed poses, {len(action.fcurves)} curves, all CONSTANT")
    return actions


# -------------------------------------------------------------------- checks

def play(rig, action, f):
    rig.animation_data.action = action
    if action and action.slots:
        rig.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(f)


def rest_pose(rig):
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.location = (0, 0, 0)
        bone.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()


def posed_bounds(objects):
    deps = bpy.context.evaluated_depsgraph_get()
    co = []
    for obj in objects:
        mesh = obj.evaluated_get(deps).data
        c = np.empty(len(mesh.vertices) * 3, np.float32)
        mesh.vertices.foreach_get("co", c)
        co.append(c.reshape(-1, 3))
    co = np.concatenate(co)
    return co.min(0), co.max(0)


def check(rig, body, glow, actions):
    total = 0
    for obj in (body, glow):
        loose = sum(1 for v in obj.data.vertices if abs(sum(g.weight for g in v.groups) - 1) > 0.001)
        total += len(obj.data.polygons)
        log(f"{obj.name}: {len(obj.data.polygons)} triangles, {len(obj.data.vertices)} vertices, {loose} not fully weighted,",
            f"materials {[m.name for m in obj.data.materials]}")
    log("TOTAL TRIANGLES:", total)
    tall = max(v.co.z for v in body.data.vertices if body.vertex_groups[v.groups[0].group].name == "Skull")
    chin = min(v.co.z for v in body.data.vertices if body.vertex_groups[v.groups[0].group].name == "Skull" and v.co.y < -0.10)
    log(f"Standing height {tall:.3f} m, skull and jaw {tall - chin:.3f} m ({(tall - chin) / tall:.0%})")
    for title, action in actions.items():
        rows = []
        for f in range(0, int(action.frame_end) + 1):
            play(rig, action, f)
            lo, hi = posed_bounds((body, glow))
            rows.append((lo[2], hi[2]))
        log(f"  {title}: min_y {min(r[0] for r in rows):+.4f}, max_y {max(r[1] for r in rows):.4f}, final frame min_y {rows[-1][0]:+.4f} max_y {rows[-1][1]:.4f}")
    rest_pose(rig)
    co = np.array([v.co[:] for v in glow.data.vertices])
    centre = Vector((co.min(0) + co.max(0)) / 2)
    bone = rig.data.bones["Torch"]
    local = bone.matrix_local.inverted() @ centre
    offset = centre - bone.head_local
    log("Flame centre at rest, model space, Godot Y-up: (%.4f, %.4f, %.4f)" % (centre.x, centre.z, -centre.y))
    log("Torch bone head (left wrist), Godot Y-up: (%.4f, %.4f, %.4f)" % (bone.head_local.x, bone.head_local.z, -bone.head_local.y))
    log("  offset from the bone head in model axes, Godot Y-up: (%.4f, %.4f, %.4f)" % (offset.x, offset.z, -offset.y))
    log("  TORCH FLAME CENTRE in the Torch bone's local space: (%.4f, %.4f, %.4f)" % tuple(local))
    log("  flame_world = skeleton.global_transform * skeleton.get_bone_global_pose(Torch) * local")


def check_glb():
    with open(GLB, "rb") as f:
        data = f.read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    log(f"skeleton_stylized.glb: {len(data)} bytes, {len(doc['images'])} images, samplers {doc.get('samplers')}, joints {[len(s['joints']) for s in doc['skins']]}")
    for a in doc["animations"]:
        times = [doc["accessors"][s["input"]] for s in a["samplers"]]
        log(f"  {a['name']}: {len(a['channels'])} channels, {sorted({s.get('interpolation', 'LINEAR') for s in a['samplers']})},",
            f"{max(t['max'][0] for t in times):.4f} s")


# -------------------------------------------------------------------- output

def export(rig, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in (rig, *objects):
        obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_skins=True, export_tangents=True, export_animations=True, export_animation_mode="ACTIONS",
                              export_force_sampling=False, export_optimize_animation_size=False, export_image_format="AUTO",
                              export_materials="EXPORT")


def studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.cycles.seed = 7
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"

    # Midnight to the eye, a dim violet sky to the bones.
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    seen, sky = tree.nodes["Background"], tree.nodes.new("ShaderNodeBackground")
    seen.inputs[0].default_value = linear("120a2e")
    sky.inputs[0].default_value = linear("8f78d0")
    sky.inputs[1].default_value = 0.42
    mix, path = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeLightPath")
    tree.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(sky.outputs[0], mix.inputs[1])
    tree.links.new(seen.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["World Output"].inputs[0])

    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=0.56, depth=0.06, location=(0, 0, -0.0305))
    plinth = bpy.context.object
    bevel = plinth.modifiers.new("Bevel", "BEVEL")
    bevel.width, bevel.segments = 0.016, 3
    stone = bpy.data.materials.new("Plinth")
    stone.use_nodes = True
    stone.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = linear("40256f")
    stone.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    plinth.data.materials.append(stone)

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    lights = {}
    for name, colour, watts, size in (("Key", "ffb05c", 82, 0.7), ("Rim", "5cd0ff", 150, 0.6), ("Bounce", "9a5cff", 20, 1.4)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        light.data.color = linear(colour)[:3]
        light.data.energy, light.data.size = watts, size
        scene.collection.objects.link(light)
        lights[name] = light
    fire = bpy.data.objects.new("Fire", bpy.data.lights.new("Fire", "POINT"))
    fire.data.color = linear("ff9a30")[:3]
    fire.data.energy, fire.data.shadow_soft_size = 5.0, 0.07
    scene.collection.objects.link(fire)
    return camera, lights, fire


def shoot(rig, glow, actions):
    camera, lights, fire = studio()
    glow.visible_shadow = False         # the point light sits inside the flame
    centre = Vector(np.array([v.co[:] for v in glow.data.vertices]).mean(0))

    def place(obj, focus, turn, elevation, distance):
        """`turn` counts from the front (0) through the left hand (90) to the back."""
        a, e = math.radians(turn), math.radians(elevation)
        toward = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        obj.location = Vector(focus) + toward * distance
        obj.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()

    views = [("back", 180 - 24, 24, (0.0, -0.02, 0.77), 1.86, None, 0), ("front", 26, 20, (0.0, -0.02, 0.78), 1.86, None, 0),
             ("close", 12, 3, (0.015, -0.05, 1.235), None, None, 0), ("attack", -40, 14, (0.0, -0.14, 0.72), 1.86, "Attack", 6)]
    for title, turn, elevation, focus, scale, action, f in views:
        if action:
            play(rig, actions[action], f)
        else:
            rest_pose(rig)
        if scale:
            camera.data.type = "ORTHO"
            camera.data.ortho_scale = scale
            place(camera, focus, turn, elevation, 6.0)
        else:
            camera.data.type = "PERSP"
            camera.data.angle = math.radians(51)
            place(camera, focus, turn, elevation, 1.28)
        # The lights go round with the camera: amber left, ice behind right, violet from below.
        middle = (0, 0, 0.85)
        place(lights["Key"], middle, turn - 48, 36, 2.4)
        place(lights["Rim"], middle, turn + 128, 34, 2.3)
        place(lights["Bounce"], middle, turn + 30, -8, 2.4)
        fire.location = rig.pose.bones["Torch"].matrix @ rig.data.bones["Torch"].matrix_local.inverted() @ centre
        bpy.context.scene.render.filepath = os.path.join(ASSETS, f"_skel_view_{title}.png")
        bpy.ops.render.render(write_still=True)
        stamp("rendered " + title)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 0, 16
    os.makedirs(TEXTURES, exist_ok=True)

    build_skull()
    build_spine()
    build_ribs()
    build_pelvis()
    for side in (1, -1):
        build_leg(side)
        build_arm(side)
    build_flame(build_torch())
    build_sword()
    build_cloth()
    stamp(f"sculpted {len(PIECES)} pieces")

    objects = []
    for atlas, glow in (("skull", 2.4), ("torso", 0), ("limbs", 0), ("gear", 0), ("flame", 1.5)):
        obj, ids, params = assemble(atlas)
        stamp(f"meshed {atlas}: {len(obj.data.polygons)} triangles")
        files = bake(obj, ids, params, atlas)
        obj.data.materials.append(make_material(atlas, files, glow))
        stamp(f"painted {atlas}: {[os.path.basename(f) for f in files.values()]}")
        objects.append(obj)
    counts = {}
    for piece in PIECES:
        key = piece.name.rstrip("LR0123456789-")
        counts[key] = counts.get(key, 0) + piece.count
    log("Triangles by part:", counts)

    glow = objects.pop()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    body = objects[0]
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    for obj, name in ((body, "SkeletonBody"), (glow, "SkeletonGlow")):
        obj.name = obj.data.name = name

    rig = build_rig()
    points = {b: [] for b in BONES}
    for obj in (body, glow):
        obj.parent = rig
        obj.modifiers.new("Armature", "ARMATURE").object = rig
        for v in obj.data.vertices:
            points[obj.vertex_groups[v.groups[0].group].name].append(v.co[:])
    points = {b: np.array(p) for b, p in points.items()}
    actions = animate(rig, points)
    check(rig, body, glow, actions)
    log("Bones:", len(rig.data.bones), [b.name for b in rig.data.bones])
    rest_pose(rig)
    scene.frame_set(0)
    export(rig, (body, glow))
    check_glb()
    for name in sorted(os.listdir(TEXTURES)):
        if name.startswith("skel_"):
            log(f"  {name}: {SIZE}x{SIZE}, {os.path.getsize(os.path.join(TEXTURES, name))} bytes")
    stamp("exported")
    shoot(rig, glow, actions)
    stamp("DONE")


if __name__ == "__main__":
    open(REPORT, "w").close()
    try:
        log("Blender", bpy.app.version_string)
        main()
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)
