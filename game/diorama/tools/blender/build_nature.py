"""Pack C: two gnarled purple trees and two crystal clusters, as GLBs.

Run through tools/run_blender.ps1. Everything is authored in Godot axes (Y up,
+Z toward the viewer, metres) and turned to Blender's only when a mesh is made.
Results and measurements go to nature_report.txt; preview panels go to the temp
folder, where stitch_pack_c.py picks them up.
"""
import itertools
import json
import math
import os
import random
import struct
import tempfile
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "..", "assets"))
TEXTURES = os.path.join(ASSETS, "textures")
MODELS = os.path.join(ASSETS, "models")
PANELS = os.path.join(tempfile.gettempdir(), "floppy_pack_c")
REPORT = os.path.join(HERE, "nature_report.txt")

UP = Vector((0, 1, 0))
BARK_TEX = 0.5          # texture repeats per metre
LEAF_TEX = 0.42
ROCK_TEX = 0.9
# Middles of the bright leaf clumps in foliage.png, in pixels from the top left.
CLUMPS = [(95, 91), (63, 123), (63, 59), (31, 27), (102, 23), (31, 91)]

BARK, LOW, MID, HIGH = "Mat_Bark", "Mat_CanopyLow", "Mat_CanopyMid", "Mat_CanopyHigh"
CRYSTAL, ROCK = "Mat_Crystal", "Mat_CrystalRock"

lines = []


def log(*words):
    lines.append(" ".join(str(w) for w in words))
    print(lines[-1])
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def V(x, y, z):
    return Vector((x, y, z))


def around(a, r=1.0, y=0.0):
    return Vector((math.cos(a) * r, y, math.sin(a) * r))


def mix(a, b, t):
    return a + (b - a) * t


def linear(hex_code):
    out = []
    for i in (0, 2, 4):
        c = int(hex_code[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


# ---------------------------------------------------------------- mesh builder

class Part:
    """Triangles with their own UVs and one normal per vertex, in Godot axes."""

    def __init__(self):
        self.points, self.normals, self.faces, self.uvs, self.mats = [], [], [], [], []

    def spot(self, p, n=None):
        self.points.append(p.copy())
        self.normals.append(n.normalized() if n else None)
        return len(self.points) - 1

    def tri(self, corners, uvs, mat, out):
        """Adds a triangle wound to face `out`."""
        a, b, c = (self.points[i] for i in corners)
        n = (b - a).cross(c - a)
        if n.length < 1e-9:
            return
        if n.dot(out) < 0:
            corners, uvs = corners[::-1], uvs[::-1]
        self.faces.append(tuple(corners))
        self.uvs.append(uvs)
        self.mats.append(mat)

    def smooth(self, first_spot, first_face):
        """Area-weighted normals for everything added since the given marks."""
        total = [Vector((0, 0, 0)) for _ in range(len(self.points) - first_spot)]
        for face in self.faces[first_face:]:
            a, b, c = (self.points[i] for i in face)
            n = (b - a).cross(c - a)
            for i in face:
                total[i - first_spot] += n
        for i, n in enumerate(total):
            self.normals[first_spot + i] = n.normalized() if n.length > 1e-12 else UP.copy()

    def build(self, title, materials):
        used = [m for m in materials if m in self.mats]
        # In a tight fold the shared normal can face away from a triangle. Give that
        # corner its own, turned just far enough back.
        for i, face in enumerate(self.faces):
            a, b, c = (self.points[k] for k in face)
            n = (b - a).cross(c - a).normalized()
            self.faces[i] = tuple(k if self.normals[k].dot(n) > 0.05 else
                self.spot(self.points[k], self.normals[k] + n * (0.15 - self.normals[k].dot(n))) for k in face)
        mesh = bpy.data.meshes.new(title)
        mesh.from_pydata([(p.x, -p.z, p.y) for p in self.points], [], self.faces)
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, uvs, mat in zip(mesh.polygons, self.uvs, self.mats):
            poly.use_smooth = True
            poly.material_index = used.index(mat)
            for loop, uv in zip(poly.loop_indices, uvs):
                layer.data[loop].uv = uv
        for m in used:
            mesh.materials.append(materials[m])
        mesh.normals_split_custom_set_from_vertices([(n.x, -n.z, n.y) for n in self.normals])
        obj = bpy.data.objects.new(title, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


# ----------------------------------------------------------------------- limbs

def curve(path, t):
    """Catmull-Rom through `path`; t counts control points."""
    i = min(int(t), len(path) - 2)
    f = t - i
    a, b, c, d = path[max(i - 1, 0)], path[i], path[i + 1], path[min(i + 2, len(path) - 1)]
    return 0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3)


def limb(part, path, radii, fine, profile, flute, twist, phase=0.0):
    """A fluted tube. `profile` is how far each side stands out (-1..1), and the
    flutes spiral by `twist` radians per control point, like wrung cloth.
    `flute` runs from its first value at the foot to its second at the tip."""
    first_spot, first_face = len(part.points), len(part.faces)
    sides = len(profile)
    count = (len(path) - 1) * fine
    spots = [curve(path, i / fine) for i in range(count + 1)]
    wraps = max(0.5, round(math.tau * max(radii) * BARK_TEX * 2.0) * 0.5)
    side, along, before = V(1, 0, 0), 0.0, None
    for i, at in enumerate(spots):
        heading = (spots[min(i + 1, count)] - spots[max(i - 1, 0)]).normalized()
        side = side - heading * side.dot(heading)
        side = side.normalized() if side.length > 0.05 else heading.cross(V(0, 0, 1)).normalized()
        up = heading.cross(side)
        t = i / fine
        k0 = min(int(t), len(radii) - 2)
        size = mix(radii[k0], radii[k0 + 1], t - k0)
        depth = mix(flute[0], flute[1], i / count)
        ring = []
        for k in range(sides):
            a = phase + k * math.tau / sides + t * twist
            ring.append(part.spot(at + (side * math.cos(a) + up * math.sin(a)) * size * (1.0 + depth * profile[k])))
        if before:
            step = along + (at - spots[i - 1]).length
            middle = (at + spots[i - 1]) * 0.5
            for k in range(sides):
                n = (k + 1) % sides
                u0, u1 = k / sides * wraps, (k + 1) / sides * wraps
                v0, v1 = along * BARK_TEX, step * BARK_TEX
                p = part.points
                out = (p[before[k]] + p[before[n]] + p[ring[n]] + p[ring[k]]) * 0.25 - middle
                # Cut across the shorter diagonal, so flutes stay crisp.
                if (p[before[k]] - p[ring[n]]).length <= (p[before[n]] - p[ring[k]]).length:
                    part.tri([before[k], before[n], ring[n]], [(u0, v0), (u1, v0), (u1, v1)], BARK, out)
                    part.tri([before[k], ring[n], ring[k]], [(u0, v0), (u1, v1), (u0, v1)], BARK, out)
                else:
                    part.tri([before[k], before[n], ring[k]], [(u0, v0), (u1, v0), (u0, v1)], BARK, out)
                    part.tri([before[n], ring[n], ring[k]], [(u1, v0), (u1, v1), (u0, v1)], BARK, out)
            along = step
        before = ring
    # A blunt point on the end.
    heading = (spots[-1] - spots[-2]).normalized()
    tip = part.spot(spots[-1] + heading * radii[-1] * 0.8)
    for k in range(sides):
        n = (k + 1) % sides
        part.tri([before[k], before[n], tip], [(k / sides, along * BARK_TEX), ((k + 1) / sides, along * BARK_TEX),
            ((k + 0.5) / sides, (along + radii[-1]) * BARK_TEX)], BARK, heading)
    part.smooth(first_spot, first_face)


TRUNK_15 = [1.0, 0.05, -0.85] * 5
TRUNK_12 = [1.0, 0.05, -0.85] * 4
ROUND_7 = [0.9, -0.5, 0.4, -0.7, 0.8, -0.4, 0.2]
ROUND_6 = [0.9, -0.5, 0.5, -0.6, 0.7, -0.5]
ROUND_5 = [0.6, -0.4, 0.3, -0.4, 0.1]


# --------------------------------------------------------------------- foliage

class Puff:
    def __init__(self, at, size, crown):
        self.at, self.size, self.crown = at, size, crown

    def holds(self, p, slack=0.92):
        q = p - self.at
        s = self.size * slack
        if q.y < -0.35 * s.y:
            return False
        return (q.x / s.x) ** 2 + (q.y / s.y) ** 2 + (q.z / s.z) ** 2 < 1.0


def pad(rng, at, r, squash, crown, satellites):
    """One foliage cloud: a raised middle puff with lower ones bunched round it."""
    puffs = [Puff(at + UP * r * 0.10, V(r * 0.74, r * squash, r * 0.70), crown)]
    turn = rng.random() * math.tau
    for i in range(satellites):
        a = turn + (i + rng.uniform(-0.18, 0.18)) * math.tau / satellites
        size = r * rng.uniform(0.46, 0.56)
        spot = at + around(a, r - size, -r * rng.uniform(0.10, 0.26))
        puffs.append(Puff(spot, V(size, size * squash * 1.12, size), False))
    return puffs


def draw_puff(part, rng, puff, lobes):
    """A scalloped dome: ruffled skirt, dark hollow underneath."""
    first_spot, first_face = len(part.points), len(part.faces)
    sides = lobes * 2
    turn = rng.random() * math.tau
    swell = [rng.uniform(0.88, 1.10) for _ in range(lobes)]
    # Radius, height, and how deep the scallops cut in, from the crown down.
    levels = [(0.52, 0.88, 0.14), (0.94, 0.42, 0.25), (1.06, -0.14, 0.34)]
    rings = []
    for level, (r, y, cut) in enumerate(levels):
        ring = []
        for k in range(sides):
            notch = k % 2 == 1
            a = turn + k * math.tau / sides + level * 0.09
            wide = r * (1.0 - cut if notch else mix(1.0, swell[k // 2], min(1.0, r)))
            high = y + ((-0.13, -0.10, 0.20)[level] if notch else rng.uniform(-0.08, 0.06))
            ring.append(part.spot(puff.at + V(math.cos(a) * wide * puff.size.x, high * puff.size.y, math.sin(a) * wide * puff.size.z)))
        rings.append(ring)
    top = part.spot(puff.at + V(0, puff.size.y, 0))
    base = part.spot(puff.at - V(0, puff.size.y * 0.42, 0))

    def leaf_uv(i, flat):
        q = part.points[i]
        return (q.x * LEAF_TEX, q.z * LEAF_TEX) if flat else ((q.x + q.z * 0.6) * LEAF_TEX, q.y * 1.3 * LEAF_TEX)

    def face(corners, mat, flat):
        middle = sum((part.points[i] for i in corners), Vector()) / 3.0
        part.tri(corners, [leaf_uv(i, flat) for i in corners], mat, middle - (puff.at - V(0, puff.size.y * 0.1, 0)))

    for k in range(sides):
        n = (k + 1) % sides
        face([top, rings[0][k], rings[0][n]], HIGH if puff.crown else MID, True)
        face([base, rings[2][k], rings[2][n]], LOW, True)
        for level in (0, 1):
            mat = MID if level == 0 or puff.crown else LOW
            a, b = rings[level], rings[level + 1]
            # Every quad folds along the lobe's ridge.
            if k % 2:
                face([a[k], b[k], b[n]], mat, False)
                face([a[k], b[n], a[n]], mat, False)
            else:
                face([a[k], b[k], a[n]], mat, False)
                face([a[n], b[k], b[n]], mat, False)
    part.smooth(first_spot, first_face)


def rosettes(part, rng, puffs, count, sizes, high_line):
    """Whorls of blunt leaves spread evenly over the puffs, overhanging the rims."""
    spots = []
    weights = [p.size.x * p.size.z for p in puffs]
    while len(spots) < count * 14:
        puff = rng.choices(puffs, weights)[0]
        d = Vector((rng.gauss(0, 1), rng.gauss(0.12, 0.70), rng.gauss(0, 1))).normalized()
        if d.y < -0.22:
            continue
        at = puff.at + V(d.x * puff.size.x, d.y * puff.size.y, d.z * puff.size.z)
        if any(p is not puff and p.holds(at) for p in puffs):
            continue
        n = V(d.x / puff.size.x, d.y / puff.size.y, d.z / puff.size.z).normalized()
        spots.append((at, n, puff))
    # Farthest point first: even cover without a visible grid.
    chosen = [spots[0]]
    gaps = [(s[0] - chosen[0][0]).length for s in spots]
    while len(chosen) < count:
        i = max(range(len(spots)), key=gaps.__getitem__)
        chosen.append(spots[i])
        gaps = [min(g, (s[0] - spots[i][0]).length) for g, s in zip(gaps, spots)]

    tally = {LOW: 0, MID: 0, HIGH: 0}
    for at, n, puff in chosen:
        light = n.y + 0.55 * (at.y - high_line) + rng.uniform(-0.28, 0.28) + (0.15 if puff.crown else 0.0)
        mat = HIGH if light > 0.88 else MID if light > -0.20 else LOW
        tally[mat] += 1
        size = rng.uniform(*sizes)
        # Leaves on the skirt tip up and outward, so they break the silhouette.
        out = (n + UP * (0.75 if n.y < 0.45 else 0.15)).normalized()
        side = out.cross(UP if abs(out.y) < 0.9 else V(1, 0, 0)).normalized()
        turn = rng.random() * math.tau
        clump = rng.choice(CLUMPS)
        closed = n.y < 0.55
        for i in range(5):
            a = turn + (i + rng.uniform(-0.12, 0.12)) * math.tau / 5
            long = size * rng.uniform(0.88, 1.12)
            along = side * math.cos(a) + out.cross(side) * math.sin(a)
            across = out.cross(along) * long * 0.29
            shape = [at + out * size * 0.20,
                at + along * long * 0.62 - across + out * size * 0.10,
                at + along * long + out * size * 0.04,
                at + along * long * 0.62 + across + out * size * 0.10]
            # Mostly the puff's own normal: leaves catch light as one cloud.
            normals = [n * 0.75 + out * 0.4, n * 0.75 + out * 0.3 - across * 0.9 / long, n * 0.75 + out * 0.2 + along * 0.4,
                n * 0.75 + out * 0.3 + across * 0.9 / long]
            uvs = [((clump[0] + math.cos(a) * r + math.cos(a + 1.571) * w) / 128.0,
                1.0 - (clump[1] + math.sin(a) * r + math.sin(a + 1.571) * w) / 128.0)
                for r, w in ((0, 0), (5, -3), (8, 0), (5, 3))]
            q = [part.spot(p, m) for p, m in zip(shape, normals)]
            part.tri([q[0], q[1], q[2]], uvs[:3], mat, out)
            part.tri([q[0], q[2], q[3]], [uvs[0], uvs[2], uvs[3]], mat, out)
            if closed:
                # The underside shows on the skirt, a shade darker.
                under = LOW if mat != HIGH else MID
                b = [part.spot(p, -out) for p in (shape[0] - out * size * 0.06, shape[1], shape[2], shape[3])]
                part.tri([b[0], b[1], b[2]], uvs[:3], under, -out)
                part.tri([b[0], b[2], b[3]], [uvs[0], uvs[2], uvs[3]], under, -out)
    return tally


# ----------------------------------------------------------------------- trees

def reach_root(rng, spine, a, length, s, start, sway):
    """A root that leaves the trunk as one of its flutes, snakes over the rock,
    then dives. Never further than `length` from the axis."""
    bend = rng.choice((-1, 1)) * sway
    hug = curve(spine, start[0])
    knee = curve(spine, start[1])
    path = [hug + around(a - 0.40, 0.17 * s), knee + around(a - 0.18, 0.34 * s)]
    for share, turn, y in ((0.47, 0.5, 0.20), (0.65, -1.0, 0.10), (0.83, 1.0, 0.09), (0.95, -0.4, -0.10)):
        path.append(around(a + bend * turn, length * share, y * s))
    path.append(around(a, length * 0.985, -0.62 * (1.0 if s > 0.8 else 0.82)))
    return path


def hero_tree(materials):
    rng = random.Random(1144)
    bark, leaves = Part(), Part()

    spine = [V(0.10, -0.55, 0), V(0.12, 0.05, 0.02), V(-0.16, 0.58, 0.10), V(-0.36, 1.12, 0.10), V(-0.10, 1.70, -0.04),
        V(0.36, 2.18, -0.10), V(0.44, 2.72, -0.04), V(0.06, 3.26, 0.04), V(0.00, 3.90, -0.06), V(0.34, 4.45, -0.08)]
    limb(bark, spine[:7], [0.60, 0.52, 0.38, 0.32, 0.30, 0.265, 0.20], 2, TRUNK_15, (0.26, 0.14), 0.46)
    limb(bark, spine[5:], [0.20, 0.20, 0.155, 0.10, 0.05], 2, ROUND_7, (0.12, 0.08), 0.4)

    # Boughs: path, radii, sides.
    boughs = [
        ([curve(spine, 3.7), V(-0.52, 2.12, 0.16), V(-0.98, 2.30, 0.30), V(-1.22, 2.72, 0.16), V(-1.62, 3.02, 0.02), V(-1.98, 3.50, 0.10)],
            [0.25, 0.20, 0.17, 0.14, 0.10, 0.05], ROUND_7),
        ([V(-1.02, 2.32, 0.30), V(-1.34, 2.30, 0.52), V(-1.56, 2.50, 0.84), V(-1.78, 2.80, 0.86)], [0.13, 0.10, 0.08, 0.04], ROUND_5),
        ([V(-1.20, 2.70, 0.16), V(-1.12, 3.05, -0.30), V(-1.42, 3.25, -0.72), V(-1.30, 3.62, -1.10)], [0.12, 0.10, 0.07, 0.04], ROUND_5),
        ([curve(spine, 4.9), V(0.76, 2.52, 0.06), V(1.12, 2.44, 0.28), V(1.48, 2.70, 0.36), V(1.80, 2.72, 0.26), V(2.10, 3.24, 0.32)],
            [0.23, 0.18, 0.15, 0.12, 0.09, 0.05], ROUND_7),
        ([V(1.16, 2.45, 0.28), V(1.26, 2.90, 0.02), V(1.02, 3.35, 0.02), V(1.38, 3.98, 0.06)], [0.13, 0.11, 0.08, 0.04], ROUND_5),
        ([curve(spine, 5.6), V(0.46, 3.02, -0.46), V(0.18, 3.32, -0.78), V(0.16, 3.92, -1.14)], [0.17, 0.13, 0.10, 0.04], ROUND_6),
        ([V(0.42, 3.05, -0.50), V(0.80, 3.05, -0.76), V(1.26, 3.36, -1.10)], [0.10, 0.08, 0.04], ROUND_5),
        ([curve(spine, 6.0), V(0.12, 3.02, 0.36), V(0.34, 3.30, 0.62), V(0.24, 3.84, 0.96)], [0.16, 0.12, 0.09, 0.04], ROUND_6),
        ([curve(spine, 6.7), V(-0.42, 3.38, 0.22), V(-0.62, 3.76, 0.04), V(-1.00, 4.22, 0.10)], [0.15, 0.11, 0.08, 0.04], ROUND_6),
    ]
    for path, radii, profile in boughs:
        limb(bark, path, radii, 2, profile, (0.16, 0.08), 0.5, rng.random() * math.tau)

    # Angles count from +X toward +Z. Roots facing the overlook stay short of it.
    for a, length in ((0.06, 1.52), (0.80, 1.60), (1.55, 1.50), (2.30, 1.72), (3.10, 1.90), (3.92, 1.92), (4.70, 1.80), (5.48, 1.66)):
        path = reach_root(rng, spine, a, length, 1.0, (2.75, 1.85), 0.22)
        limb(bark, path, [0.12, 0.20, 0.19, 0.155, 0.12, 0.09, 0.04], 2, ROUND_5, (0.16, 0.26), 0.35, a)
        # A rootlet splits off at the second bend.
        if a in (0.80, 2.30, 3.92):
            fork = curve(path, 3.1)
            b = a + 0.42
            limb(bark, [fork, around(b, length * 0.80, 0.06), around(b + 0.10, length * 0.93, -0.40)], [0.09, 0.07, 0.03],
                2, ROUND_5, (0.1, 0.1), 0.3)

    puffs = []
    for at, r, squash, crown, satellites in (
            (V(0.36, 4.62, -0.06), 1.12, 0.50, True, 3), (V(-1.02, 4.32, 0.12), 0.98, 0.50, True, 2),
            (V(1.44, 4.12, 0.06), 0.94, 0.50, True, 2), (V(-2.02, 3.62, 0.08), 0.90, 0.50, True, 2),
            (V(2.14, 3.34, 0.32), 0.78, 0.52, False, 2), (V(0.24, 3.96, 1.02), 0.88, 0.48, False, 2),
            (V(0.14, 4.02, -1.20), 0.96, 0.50, True, 2), (V(1.32, 3.44, -1.16), 0.78, 0.50, False, 2),
            (V(-1.34, 3.72, -1.14), 0.84, 0.50, False, 2), (V(-1.84, 2.92, 0.90), 0.72, 0.48, False, 2)):
        puffs += pad(rng, at, r, squash, crown, satellites)
    for i, puff in enumerate(puffs):
        draw_puff(leaves, rng, puff, 6 if puff.size.x > 0.6 else 5)
    tally = rosettes(leaves, rng, puffs, 126, (0.23, 0.38), 4.05)
    log(f"tree_hero: {len(puffs)} puffs, leaf whorls {tally}")
    return [bark.build("TreeTrunk", materials), leaves.build("TreeCanopy", materials)]


def small_tree(materials):
    rng = random.Random(515)
    bark, leaves = Part(), Part()

    spine = [V(0, -0.45, 0), V(0, 0.02, 0), V(-0.05, 0.36, 0.02), V(-0.06, 0.72, 0.02), V(0.05, 1.06, -0.01), V(0.24, 1.38, -0.03),
        V(0.22, 1.76, 0.0), V(0.30, 2.30, -0.04)]
    limb(bark, spine, [0.31, 0.275, 0.215, 0.185, 0.17, 0.14, 0.10, 0.04], 2, TRUNK_12, (0.20, 0.10), 0.5)

    boughs = [
        ([curve(spine, 3.8), V(-0.26, 1.22, 0.10), V(-0.46, 1.24, 0.22), V(-0.66, 1.50, 0.16), V(-0.98, 1.66, 0.22)], [0.12, 0.09, 0.075, 0.055, 0.03], ROUND_6),
        ([V(-0.62, 1.46, 0.17), V(-0.48, 1.72, 0.00), V(-0.62, 2.10, 0.04)], [0.06, 0.05, 0.025], ROUND_5),
        ([curve(spine, 4.8), V(0.52, 1.44, 0.10), V(0.72, 1.62, 0.02), V(0.92, 1.62, 0.10), V(1.08, 2.00, 0.08)], [0.11, 0.085, 0.07, 0.055, 0.03], ROUND_6),
        ([curve(spine, 5.3), V(0.36, 1.66, 0.28), V(0.22, 1.80, 0.46), V(0.30, 2.02, 0.72)], [0.09, 0.07, 0.05, 0.025], ROUND_5),
        ([curve(spine, 5.5), V(0.10, 1.76, -0.28), V(0.26, 1.92, -0.48), V(0.14, 2.16, -0.76)], [0.09, 0.07, 0.05, 0.025], ROUND_5),
    ]
    for path, radii, profile in boughs:
        limb(bark, path, radii, 2, profile, (0.16, 0.08), 0.5, rng.random() * math.tau)

    for a, length in ((0.35, 0.86), (1.35, 0.90), (2.35, 0.84), (3.30, 0.92), (4.40, 0.86), (5.45, 0.84)):
        path = reach_root(rng, spine, a, length, 0.55, (2.6, 1.75), 0.24)
        limb(bark, path, [0.07, 0.10, 0.09, 0.075, 0.06, 0.05, 0.025], 2 if a in (0.35, 1.35) else 1, ROUND_5, (0.10, 0.16), 0.35, a)

    puffs = []
    for at, r, squash, crown, satellites in (
            (V(0.28, 2.58, -0.04), 0.80, 0.50, True, 3), (V(-0.62, 2.24, 0.06), 0.66, 0.50, True, 2),
            (V(1.02, 2.14, 0.06), 0.66, 0.50, True, 2), (V(0.28, 2.10, 0.78), 0.62, 0.48, False, 2),
            (V(0.12, 2.26, -0.80), 0.66, 0.50, False, 2), (V(-1.04, 1.74, 0.24), 0.52, 0.46, False, 2)):
        puffs += pad(rng, at, r, squash, crown, satellites)
    for puff in puffs:
        draw_puff(leaves, rng, puff, 5)
    tally = rosettes(leaves, rng, puffs, 69, (0.17, 0.27), 2.20)
    log(f"tree_small: {len(puffs)} puffs, leaf whorls {tally}")
    # The trunk alone, for the 0.36 m limit.
    trunk = 0.0
    for i in range(0, (len(spine) - 1) * 2 + 1):
        for p in bark.points[i * 12:(i + 1) * 12]:
            if 0.0 <= p.y <= 1.0:
                trunk = max(trunk, math.hypot(p.x, p.z))
    log(f"tree_small: trunk radius from the axis, y 0..1, roots aside: {trunk:.3f} m")
    if trunk > 0.36:
        raise ValueError("small trunk too thick")
    return [bark.build("TreeTrunk", materials), leaves.build("TreeCanopy", materials)]


# -------------------------------------------------------------------- crystals

def polyhedron(planes):
    """Corners and faces of the convex solid inside `planes` (normal, distance)."""
    corners, owners = [], []
    for trio in itertools.combinations(range(len(planes)), 3):
        m = Matrix([planes[i][0] for i in trio])
        if abs(m.determinant()) < 1e-6:
            continue
        p = m.inverted() @ Vector([planes[i][1] for i in trio])
        if any(n.dot(p) > d + 1e-6 for n, d in planes):
            continue
        for q, own in zip(corners, owners):
            if (q - p).length < 1e-5:
                own.update(trio)
                break
        else:
            corners.append(p)
            owners.append(set(trio))
    faces = []
    for i, (n, _) in enumerate(planes):
        mine = [k for k, own in enumerate(owners) if i in own]
        if len(mine) < 3:
            faces.append([])
            continue
        middle = sum((corners[k] for k in mine), Vector()) / len(mine)
        x = (corners[mine[0]] - middle).normalized()
        y = n.cross(x)
        faces.append(sorted(mine, key=lambda k: math.atan2((corners[k] - middle).dot(y), (corners[k] - middle).dot(x))))
    return corners, faces


def shard(target, rng, foot, lean_to, lean, length, r, turn, bevel):
    """A hexagonal quartz point from `foot`, tilted `lean` toward angle `lean_to`.
    Its six end faces have different slopes and meet in an off-centre chisel edge.
    `bevel` is "all" edges, the six "long" ones, or none."""
    planes = []
    chisel = rng.random() * math.tau
    ridge = Vector((math.cos(chisel), math.sin(chisel), 0)) * r * 0.20
    for i in range(6):                                  # sides, swelling a little to the shoulder
        a = turn + i * math.tau / 6 + rng.uniform(-0.07, 0.07)
        n = Vector((math.cos(a), math.sin(a), -0.05)).normalized()
        planes.append((n, r * rng.uniform(0.84, 1.0)))
    for i in range(6):                                  # tip
        a = turn + i * math.tau / 6 + rng.uniform(-0.10, 0.10)
        n = Vector((math.cos(a), math.sin(a), rng.uniform(0.36, 0.62))).normalized()
        side = 1 if math.cos(a - chisel) > 0 else -1
        planes.append((n, n.dot(Vector((0, 0, length)) + ridge * side)))
    planes.append((Vector((0, 0, -1)), 0.0))
    corners, faces = polyhedron(planes)

    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in corners]
    for i, face in enumerate(faces[:-1]):               # the foot is buried, so it stays open
        if face:
            bm.faces.new([verts[k] for k in face])
    bm.normal_update()

    def plane_of(face):
        middle = face.calc_center_median()
        for i, (n, d) in enumerate(planes[:-1]):
            if face.normal.dot(n) > 0.9995 and abs(n.dot(middle) - d) < 1e-4:
                return i
        return -1

    if bevel:
        edges = [e for e in bm.edges if len(e.link_faces) == 2
            and (bevel == "all" or all(plane_of(f) in range(6) for f in e.link_faces))]
        bmesh.ops.bevel(bm, geom=edges, offset=r * 0.10, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
        bm.normal_update()
    bmesh.ops.dissolve_degenerate(bm, dist=1e-4, edges=bm.edges)
    bm.normal_update()

    tall = max(v.co.z for v in bm.verts)
    shoulder = tall - r * 1.9
    axis = around(lean_to, math.sin(lean), math.cos(lean))
    right = axis.cross(V(0, 0, 1) if abs(axis.z) < 0.9 else V(1, 0, 0)).normalized()
    ahead = axis.cross(right)
    # Columns of crystal_facet.png, one to a side: lit, pale, deep, and again.
    columns = [(1, 12), (11, 22), (22, 33), (32, 43), (43, 54), (53, 64)]
    for face in bm.faces:
        i = plane_of(face)
        points = [v.co.copy() for v in face.verts]
        if i < 0:                                       # bevels take the white ink line
            uvs = [(1.0 / 64, 1.0 - mix(30.0, 3.0, p.z / tall) / 64) for p in points]
        else:
            n = planes[i][0]
            across = Vector((-n.y, n.x, 0)).normalized()
            low = min(p.dot(across) for p in points)
            span = max(max(p.dot(across) for p in points) - low, 1e-5)
            if i < 6:
                u0, u1 = columns[i]
                rows = [mix(55.5, 12.0, p.z / shoulder) for p in points]
            else:                                       # tip: a neighbouring tone, white at the point
                u0, u1 = columns[(i + 1) % 6]
                bottom = min(p.z for p in points)
                rows = [mix(24.0, 5.0, (p.z - bottom) / max(tall - bottom, 1e-5)) for p in points]
            uvs = [(mix(u0, u1, (p.dot(across) - low) / span) / 64, 1.0 - max(row, 1.0) / 64) for p, row in zip(points, rows)]
        turned = lambda q: right * q.x + ahead * q.y + axis * q.z
        out = turned(face.normal)
        q = [target.spot(foot + turned(p), out) for p in points]
        for k in range(1, len(q) - 1):
            target.tri([q[0], q[k], q[k + 1]], [uvs[0], uvs[k], uvs[k + 1]], CRYSTAL, out)
    bm.free()


def rock(part, rng, at, size, limit):
    """An angular lump: the hull of a jittered, skewed block."""
    bm = bmesh.new()
    turn = rng.random() * math.tau
    for x, y, z in itertools.product((-1, 1), (-1, 1), (-1, 1)):
        q = V(x * rng.uniform(0.55, 1.0) * (0.72 if y > 0 else 1.0), rng.uniform(0.25, 1.15) if y > 0 else -1.0, z * rng.uniform(0.55, 1.0) * (0.72 if y > 0 else 1.0))
        q = Matrix.Rotation(turn, 3, "Y") @ q
        p = at + V(q.x * size.x, q.y * size.y, q.z * size.z)
        p.y = max(p.y, -0.20)
        out = math.hypot(p.x, p.z)
        if out > limit:
            p.x, p.z = p.x * limit / out, p.z * limit / out
        bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.normal_update()
    middle = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
    for face in bm.faces:
        n = face.normal if face.normal.dot(face.calc_center_median() - middle) > 0 else -face.normal
        flat(part, [v.co.copy() for v in face.verts], n)
    bm.free()


def flat(part, points, out):
    """A flat-shaded rock face, textured along the axis it faces most."""
    big = max(range(3), key=lambda k: abs(out[k]))
    pick = {0: (2, 1), 1: (0, 2), 2: (0, 1)}[big]
    uvs = [(p[pick[0]] * ROCK_TEX + 0.37, p[pick[1]] * ROCK_TEX + 0.21) for p in points]
    q = [part.spot(p, out) for p in points]
    for k in range(1, len(q) - 1):
        part.tri([q[0], q[k], q[k + 1]], [uvs[0], uvs[k], uvs[k + 1]], ROCK, out)


def collar(rng, turn, blocks):
    """Rubble round the foot, on a mound that closes the gaps between."""
    part = Part()
    sides = 8
    foot = [around(turn + i * math.tau / sides, rng.uniform(0.40, 0.46), -0.20) for i in range(sides)]
    lip = [around(turn + (i + 0.3) * math.tau / sides, rng.uniform(0.27, 0.33), rng.uniform(0.0, 0.07)) for i in range(sides)]
    top = V(0, 0.10, 0)
    for i in range(sides):
        n = (i + 1) % sides
        for tri in ((foot[i], foot[n], lip[i]), (foot[n], lip[n], lip[i]), (lip[i], lip[n], top)):
            normal = (tri[1] - tri[0]).cross(tri[2] - tri[0]).normalized()
            middle = (tri[0] + tri[1] + tri[2]) / 3.0
            flat(part, list(tri), normal if normal.dot(middle + V(0, 0.4, 0)) > 0 else -normal)
    for i in range(blocks):
        a = turn + (i + rng.uniform(-0.22, 0.22)) * math.tau / blocks
        big = rng.uniform(0.095, 0.145)
        rock(part, rng, around(a, rng.uniform(0.30, 0.37), rng.uniform(-0.05, 0.02)), V(big, big * rng.uniform(0.85, 1.25), big), 0.488)
    return part


def cluster(title, seed, shards, splinters, turn, materials):
    rng = random.Random(seed)
    glass = Part()
    for degrees, off, length, r, lean, bevel in shards:
        a = math.radians(degrees)
        shard(glass, rng, around(a, off, -0.08), a, math.radians(lean), length, r, rng.random() * 1.04, bevel)
    for degrees, off, length, r, lean in splinters:
        a = math.radians(degrees)
        shard(glass, rng, around(a, off, -0.06), a, math.radians(lean), length, r, rng.random(), None)
    base = collar(rng, turn, 9)
    log(f"{title}: shards {len(glass.faces)}, base {len(base.faces)} triangles")
    return [glass.build("CrystalShards", materials), base.build("CrystalBase", materials)]


def cluster_a(materials):
    # Angle (from +X toward +Z), distance out, length, radius, lean in degrees, bevels.
    return cluster("crystal_cluster", 1144, [
        (200, 0.02, 1.35, 0.140, 3.5, "all"),
        (12, 0.15, 0.86, 0.105, 15, "long"),
        (168, 0.16, 0.74, 0.100, 21, "long"),
        (78, 0.17, 0.60, 0.092, 24, "long"),
        (262, 0.16, 0.66, 0.090, 22, "long"),
        (322, 0.17, 0.48, 0.078, 33, "long")],
        [(128, 0.27, 0.32, 0.042, 38), (42, 0.28, 0.30, 0.040, 40), (222, 0.28, 0.29, 0.040, 40)], 0.2, materials)


def cluster_b(materials):
    return cluster("crystal_cluster_alt", 90210, [
        (190, 0.08, 1.30, 0.128, 9, "all"),
        (8, 0.11, 1.00, 0.112, 17, "all"),
        (62, 0.17, 0.52, 0.084, 27, "long"),
        (285, 0.16, 0.62, 0.088, 23, "long"),
        (150, 0.19, 0.48, 0.076, 31, "long")],
        [(100, 0.29, 0.28, 0.040, 40), (228, 0.28, 0.33, 0.044, 38), (335, 0.29, 0.27, 0.038, 42)], 0.7, materials)


# ------------------------------------------------------------------- materials

TINTS = {LOW: "6a1bb2", MID: "9e29e8", HIGH: "ee8bff"}


def make_materials():
    out = {}
    for title, texture in ((BARK, "bark"), (LOW, "foliage"), (MID, "foliage"), (HIGH, "foliage"), (CRYSTAL, "crystal_facet"), (ROCK, "cliff_stone")):
        m = bpy.data.materials.new(title)
        m.use_nodes = True
        m.use_backface_culling = True                   # exported single-sided
        nodes, links = m.node_tree.nodes, m.node_tree.links
        shader = nodes["Principled BSDF"]
        shader.inputs["Roughness"].default_value = 0.25 if title == CRYSTAL else 0.95
        shader.inputs["Specular IOR Level"].default_value = 0.4 if title == CRYSTAL else 0.1
        image = nodes.new("ShaderNodeTexImage")
        image.image = bpy.data.images.load(os.path.join(TEXTURES, texture + ".png"), check_existing=True)
        image.interpolation = "Closest"
        colour = image.outputs["Color"]
        if title in TINTS:
            tint = nodes.new("ShaderNodeMix")
            tint.name = "Tint"
            tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
            tint.inputs["Factor"].default_value = 1.0
            links.new(colour, tint.inputs["A"] if tint.inputs["A"].type == "RGBA" else tint.inputs[6])
            tint.inputs[7].default_value = linear(TINTS[title])
            colour = tint.outputs[2]
        links.new(colour, shader.inputs["Base Color"])
        if title == CRYSTAL:
            links.new(image.outputs["Color"], shader.inputs["Emission Color"])
            shader.inputs["Emission Strength"].default_value = 0.8
        out[title] = m
    return out


def brighten_for_preview(materials):
    """The tint is exported as the plain hex. foliage.png is itself dark purple, so
    the preview lifts it until the leaves come out at that hex, not hex times purple."""
    # foliage.png in linear light: a typical lit texel, and the bright ones leaves use.
    typical, bright = (0.170, 0.013, 0.500), (0.342, 0.022, 0.807)
    for title, code in TINTS.items():
        leaf = bright if title == HIGH else typical
        lift = [min(4.0, c / t) for c, t in zip(linear(code), leaf)]
        materials[title].node_tree.nodes["Tint"].inputs[7].default_value = (*lift, 1.0)
        log(f"preview tint {title}: {[round(c, 2) for c in lift]}")


# -------------------------------------------------------------- export, measure

def export(title, objects):
    bpy.ops.object.select_all(action="DESELECT")
    names = [o.name.split(".")[0] for o in objects]
    for o in bpy.data.objects:                          # exact node names in every file
        o.name = "_" + o.name if o.name in names else o.name
    for o, name in zip(objects, names):
        o.name = name
        o.data.name = name
        o.select_set(True)
    path = os.path.join(MODELS, title + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
        export_animations=False, export_skins=False, export_image_format="AUTO", export_materials="EXPORT")
    with open(path, "rb") as f:
        data = f.read()
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
    log(f"{title}.glb: {len(data)} bytes, nodes {[n['name'] for n in doc['nodes']]}, images {[i['name'] for i in doc['images']]}, samplers {doc['samplers']}")
    for m in doc["materials"]:
        pbr = m["pbrMetallicRoughness"]
        log(f"   {m['name']}: factor {[round(c, 3) for c in pbr.get('baseColorFactor', [1, 1, 1, 1])]}, textured {'baseColorTexture' in pbr},"
            f" emissive {m.get('emissiveFactor', 0)}")


def measure(title, objects, budget):
    total = 0
    for o in objects:
        mesh = o.data
        points = [V(v.co.x, v.co.z, -v.co.y) for v in mesh.vertices]
        by_mat = {}
        against = 0
        for poly in mesh.polygons:
            name = mesh.materials[poly.material_index].name
            by_mat[name] = by_mat.get(name, 0) + len(poly.vertices) - 2
            against += sum(1 for i in poly.loop_indices if mesh.corner_normals[i].vector.dot(poly.normal) < 0)
        total += sum(by_mat.values())
        low = [min(p[k] for p in points) for k in range(3)]
        high = [max(p[k] for p in points) for k in range(3)]
        log(f"{title}/{o.name.lstrip('_')}: {sum(by_mat.values())} triangles {by_mat}, {len(points)} vertices")
        log(f"   x {low[0]:.3f}..{high[0]:.3f}  y {low[1]:.3f}..{high[1]:.3f}  z {low[2]:.3f}..{high[2]:.3f}"
            f"  radius {max(math.hypot(p.x, p.z) for p in points):.3f}  corner normals against their face: {against}")
        if "Trunk" in o.name:
            foot = [p for p in points if p.y < 0.6]
            log(f"   roots reach +X {max(p.x for p in foot):.3f}, +Z {max(p.z for p in foot):.3f}, -X {-min(p.x for p in foot):.3f}, -Z {-min(p.z for p in foot):.3f}")
    log(f"{title}: {total} triangles, budget {budget[0]}..{budget[1]} {'OK' if budget[0] <= total <= budget[1] else 'OUT OF BUDGET'}")


# --------------------------------------------------------------------- preview

def studio():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.seed = 7
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"

    # Midnight to the camera, a soft violet sky to the models.
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    seen, sky = tree.nodes["Background"], tree.nodes.new("ShaderNodeBackground")
    seen.inputs[0].default_value = linear("120a2e")
    sky.inputs[0].default_value = linear("b49ae4")
    sky.inputs[1].default_value = 0.55
    mixer, path = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeLightPath")
    tree.links.new(path.outputs["Is Camera Ray"], mixer.inputs[0])
    tree.links.new(sky.outputs[0], mixer.inputs[1])
    tree.links.new(seen.outputs[0], mixer.inputs[2])
    tree.links.new(mixer.outputs[0], tree.nodes["World Output"].inputs[0])

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=1.0)
    ground = bpy.context.object
    stone = bpy.data.materials.new("Ground")
    stone.use_nodes = True
    stone.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = linear("35205c")
    stone.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0
    ground.data.materials.append(stone)

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.type = "ORTHO"
    scene.collection.objects.link(camera)
    scene.camera = camera
    lights = []
    # Name, colour, strength, angle right of the camera, elevation.
    for name, colour, power, turn, high in (("Key", "ffc78a", 2.9, -58, 38), ("Fill", "e8dcff", 1.1, 12, 50), ("Rim", "4fd8ff", 3.2, 142, 32)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        light.data.color = linear(colour)[:3]
        light.data.energy, light.data.angle = power, 0.12
        scene.collection.objects.link(light)
        lights.append((light, turn, high))
    return camera, lights, ground


def shoot(sets):
    camera, lights, ground = studio()
    os.makedirs(PANELS, exist_ok=True)

    def toward(turn, high):
        """Unit vector to something `turn` degrees round from +Z toward +X (Blender axes)."""
        a, e = math.radians(turn), math.radians(high)
        return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))

    # File, model, turn, elevation, focus (Godot axes), width of view, ground radius and height.
    for title, model, turn, high, focus, width, floor in (
            ("trees_0", "tree_hero", 24, 20, V(0, 2.45, 0), 6.7, (2.15, -0.02)),
            ("trees_1", "tree_hero", 204, 20, V(0, 2.45, 0), 6.7, (2.15, -0.02)),
            ("trees_2", "tree_small", 24, 20, V(0.05, 1.42, 0), 4.0, (1.20, -0.02)),
            ("trees_3", "tree_hero", 8, 10, V(-0.25, 2.05, 0), 3.7, (2.15, -0.02)),
            ("crystals_0", "crystal_cluster", 24, 20, V(0, 0.52, 0), 1.62, (0.60, -0.10)),
            ("crystals_1", "crystal_cluster", 204, 20, V(0, 0.52, 0), 1.62, (0.60, -0.10)),
            ("crystals_2", "crystal_cluster_alt", 24, 20, V(0, 0.52, 0), 1.62, (0.60, -0.10)),
            ("crystals_3", "crystal_cluster_alt", 204, 20, V(0, 0.52, 0), 1.62, (0.60, -0.10))):
        for name, objects in sets.items():
            for o in objects:
                o.hide_render = name != model
        eye = toward(turn, high)
        camera.location = Vector((focus.x, -focus.z, focus.y)) + eye * 14.0
        camera.rotation_euler = eye.to_track_quat("Z", "Y").to_euler()
        camera.data.ortho_scale = width
        for light, off, up in lights:
            light.rotation_euler = toward(turn + off, up).to_track_quat("Z", "Y").to_euler()
        ground.scale = (floor[0], floor[0], 0.12)
        ground.location = (0, 0, floor[1] - 0.06)
        bpy.context.scene.render.filepath = os.path.join(PANELS, title + ".png")
        bpy.ops.render.render(write_still=True)
        log("Rendered", title)


def main():
    log("Blender", bpy.app.version_string)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    os.makedirs(os.path.join(MODELS, "previews"), exist_ok=True)
    materials = make_materials()
    sets = {}
    for title, make, budget in (("tree_hero", hero_tree, (4000, 6500)), ("tree_small", small_tree, (2000, 3500)),
            ("crystal_cluster", cluster_a, (400, 800)), ("crystal_cluster_alt", cluster_b, (400, 800))):
        sets[title] = make(materials)
        measure(title, sets[title], budget)
        export(title, sets[title])
    brighten_for_preview(materials)
    shoot(sets)
    log("DONE")


try:
    main()
except Exception:
    log(traceback.format_exc())
    raise
