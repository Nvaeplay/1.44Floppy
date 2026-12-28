"""Builds the nature and camp kit: tree_jungle_hero, tree_jungle_med, tree_bog_cypress,
cliff_boulder, crystal_node, camp_lantern and camp_brazier (.glb), then renders the four
preview panels that stitch_nature_kit.py joins into one sheet.

The files hold no textures. Every material has a contracted PM_* name, which
province_materials.gd swaps for the shared painterly one. UVs run in metres. The previews
wear the province's own textures, put on after the export.

All geometry is written in Godot axes: x right, y up, z towards the viewer, with the ground
at y = 0. Only to_blender() knows about Blender's Z-up; the glTF exporter turns it back.
"""

import itertools
import math
import os
import random
import traceback

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS = os.path.join(ROOT, "assets", "models")
PANELS = os.path.join(MODELS, "previews")
TEXTURES = os.path.join(ROOT, "assets", "textures")
REPORT = os.path.join(ROOT, "tools", "blender", "nature_kit_report.txt")

WOOD, LEAF, BOG, ROCK = "PM_DarkWood", "PM_JungleFoliage", "PM_BogFoliage", "PM_AmethystStone"
CRYSTAL, IRON, AMBER = "PM_Crystal", "PM_Iron", "PM_AmberGlow"
# name: (colour, metallic, roughness, emission strength, texture worn in the previews)
MATERIALS = {
    WOOD: ("#4D2442", 0.0, 0.92, 0, "p_bark_wood"), LEAF: ("#9E29E8", 0.0, 0.82, 0, "p_violet_foliage"),
    BOG: ("#49347A", 0.0, 0.86, 0, "p_bog_foliage"), ROCK: ("#543987", 0.0, 0.92, 0, "p_amethyst_stone"),
    CRYSTAL: ("#24C8FF", 0.0, 0.20, 1.6, None), IRON: ("#221638", 0.55, 0.55, 0, None),
    AMBER: ("#FFC828", 0.0, 0.60, 2.2, None)}
# Texture repeats per metre.
DENSITY = {WOOD: 0.30, LEAF: 0.30, BOG: 0.32, ROCK: 0.28, CRYSTAL: 0.40, IRON: 0.33, AMBER: 0.33}
UP = Vector((0, 1, 0))

lines = []


def log(text=""):
    lines.append(str(text))
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def lerp(a, b, t):
    return a + (b - a) * t


def to_blender(p):
    return (p[0], -p[2], p[1])


def srgb(code):
    c = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def newell(pts):
    """A polygon's normal, as long as its area."""
    n = Vector((0, 0, 0))
    for i in range(1, len(pts) - 1):
        n += (pts[i] - pts[0]).cross(pts[i + 1] - pts[0])
    return n / 2


def ring_dir(a):
    return Vector((math.cos(a), 0, math.sin(a)))


class Shape:
    """One closed solid. It finds its own outside. Edges flatter than `soft` degrees are
    smoothed. `bend` = (centre, weight) leans the normals away from a point, so a leafy
    cushion takes the light as one round mass."""

    def __init__(self, soft=40, bend=None):
        self.v, self.f, self.soft, self.bend = [], [], soft, bend

    def face(self, idx, mat, uv=None):
        self.f.append((list(idx), mat, uv))

    def loft(self, rings, mat, uvs=None, caps=(True, True)):
        """Skins a stack of rings. A ring of one point closes the end."""
        starts = []
        for ring in rings:
            starts.append(len(self.v))
            self.v += [Vector(p) for p in ring]
        n = max(len(r) for r in rings)
        for j in range(len(rings) - 1):
            a, b = starts[j], starts[j + 1]
            for i in range(n):
                q = (i + 1) % n
                corners = [(j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i)]
                idx = [a + i, a + q, b + q, b + i]
                if len(rings[j]) == 1:
                    idx, corners = [a, b + q, b + i], [corners[0], corners[2], corners[3]]
                elif len(rings[j + 1]) == 1:
                    idx, corners = [a + i, a + q, b], corners[:3]
                self.face(idx, mat, [uvs(*c) for c in corners] if uvs else None)
        if caps[0] and len(rings[0]) > 1:
            self.face(range(n - 1, -1, -1), mat)
        if caps[1] and len(rings[-1]) > 1:
            self.face(range(starts[-1], starts[-1] + n), mat)
        return self


class Part:
    """One exported mesh object."""

    def __init__(self, name):
        self.name, self.tris = name, []   # (points, normals, uvs, material)

    def add(self, s):
        faces = [(idx, mat, uv, newell([s.v[i] for i in idx])) for idx, mat, uv in s.f]
        # Signed volume: negative means the shape was wound inside out.
        if sum(s.v[idx[0]].dot(n) for idx, _, _, n in faces) < 0:
            faces = [(idx[::-1], mat, uv[::-1] if uv else None, -n) for idx, mat, uv, n in faces]
        faces = [f for f in faces if f[3].length > 1e-8]
        near = {}
        for f in faces:
            for i in f[0]:
                near.setdefault(i, []).append(f[3])
        limit = math.cos(math.radians(s.soft))
        for idx, mat, uv, area in faces:
            n = area.normalized()
            pts = [s.v[i] for i in idx]
            uv = uv or self.project(pts, n, DENSITY[mat])
            for t in [(0, 1, 2)] if len(pts) == 3 else tessellate_polygon([pts]):
                tri = list(t)
                size = (pts[tri[1]] - pts[tri[0]]).cross(pts[tri[2]] - pts[tri[0]])
                if size.length < 1e-7:
                    continue
                if size.dot(n) < 0:
                    tri.reverse()
                    size = -size
                flat = size.normalized()
                normals = [self.normal(s, near[idx[i]], n, flat, pts[i], limit) for i in tri]
                self.tris.append(([pts[i] for i in tri], normals, [uv[i] for i in tri], mat))

    @staticmethod
    def normal(s, around, n, flat, p, limit):
        total = sum((m for m in around if m.normalized().dot(n) > limit), Vector((0, 0, 0)))
        out = total.normalized() if total.length > 1e-9 else n.copy()
        if s.bend:
            out = out.lerp((p - s.bend[0]).normalized(), s.bend[1]).normalized()
        if out.dot(flat) < 0.12:          # never let a normal turn its back on its own face
            out = (out + flat * (0.14 - out.dot(flat))).normalized()
        return out

    @staticmethod
    def project(pts, n, density):
        """Lays the texture flat on the face, level and upright."""
        if abs(n.y) > 0.95:
            return [(p.x * density, -p.z * density) for p in pts]
        right = Vector((n.z, 0, -n.x)).normalized()
        up = n.cross(right)
        return [(p.dot(right) * density, p.dot(up) * density) for p in pts]

    def build(self, mats):
        names = sorted({t[3] for t in self.tris})
        index, verts, faces, loops_n, loops_uv, slots = {}, [], [], [], [], []
        for pts, normals, uvs, mat in self.tris:
            face = []
            for p in pts:
                key = tuple(round(c, 5) for c in p)
                if key not in index:
                    index[key] = len(verts)
                    verts.append(to_blender(p))
                face.append(index[key])
            if len(set(face)) < 3:
                continue
            faces.append(face)
            slots.append(names.index(mat))
            loops_n += [to_blender(n) for n in normals]
            loops_uv += uvs
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], faces)
        for n in names:
            mesh.materials.append(mats[n])
        mesh.polygons.foreach_set("material_index", slots)
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for uv in loops_uv for c in uv])
        mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
        mesh.normals_split_custom_set(loops_n)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        self.count = len(faces)
        return obj


# --- Building blocks ----------------------------------------------------------

def spline(keys, t):
    """Catmull-Rom through a list of numbers or vectors, t from 0 to 1."""
    at = t * (len(keys) - 1)
    i = min(int(at), len(keys) - 2)
    u = at - i
    b, c = keys[i], keys[i + 1]
    a = keys[i - 1] if i else b * 2 - c
    d = keys[i + 2] if i + 2 < len(keys) else c * 2 - b
    return (b * 2 + (c - a) * u + (a * 2 - b * 5 + c * 4 - d) * u * u + (b * 3 - a - c * 3 + d) * u ** 3) * 0.5


def tube(part, path, radii, sides, segs, mat=WOOD, flute=0.0, twist=0.0, floor=None, point=False, soft=75, phase=0.0,
         squash=1.0):
    """A limb along a path. `flute` alternates ridge and groove, `twist` winds them, `point`
    closes the far end to a tip, `floor` levels everything under a height."""
    keys = [Vector(p) for p in path]
    pts = [spline(keys, k / segs) for k in range(segs + 1)]
    size = [max(0.004, spline(list(radii), k / segs)) for k in range(segs + 1)]
    side, rings = None, []
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, segs)] - pts[max(k - 1, 0)]).normalized()
        if side is None:
            side = t.cross(Vector((0, 0, 1)) if abs(t.z) < 0.8 else Vector((1, 0, 0)))
        side = (side - t * side.dot(t)).normalized()
        up = side.cross(t)
        if point and k == segs:
            rings.append([p])
            continue
        ring = []
        for i in range(sides):
            a = i * math.tau / sides + phase + twist * k / segs
            r = size[k] * (1 + (flute if i % 2 == 0 else -flute))
            ring.append(p + side * (math.cos(a) * r) + up * (math.sin(a) * r * squash))
        rings.append(ring)
    if floor is not None:
        for p in itertools.chain(*rings):
            p.y = max(p.y, floor)
    along = [0.0]
    for p, q in zip(pts, pts[1:]):
        along.append(along[-1] + (q - p).length * DENSITY[mat])
    # Whole repeats round a thick limb hide the seam; a thin one keeps its scale instead.
    turns = math.tau * sum(size) / len(size) * DENSITY[mat]
    turns = round(turns) if turns > 0.75 else turns
    part.add(Shape(soft).loft(rings, mat, lambda j, i: (i / sides * turns, along[j])))
    return pts


def cushion(part, c, r, h, lobes, rng, mat, tilt=(0, 0), zig=0.19, droop=0.09, leaf=0.42, slim=0.85, flat=False, tufts=5):
    """A clump of canopy: ragged leafy tiers lapped like shingles over a hanging belly, with
    leaves fringing the rims and standing up from the crown. c is the middle of its rim."""
    c, n = Vector(c), lobes * 2
    lean = Matrix.Rotation(tilt[0], 3, "X") @ Matrix.Rotation(tilt[1], 3, "Z")
    turn = rng.uniform(0, math.tau)
    wide = [rng.uniform(0.88, 1.12) for _ in range(lobes)]
    # (reach, height, how ragged, half-lobe turn)
    tiers = [(1.0, 0.08, 1.0, 0), (0.70, 0.46, 0.2, 0), (0.87, 0.60, 1.0, 1), (0.50, 0.95, 0.6, 0)]
    if flat:
        tiers = [(1.0, 0.0, 1.0, 0), (0.52, 0.72, 0.6, 0)]

    rings, buds = [[c + lean @ Vector((0, -0.30 * h, 0))]], []
    for j, (reach, high, rag, shift) in enumerate(tiers):
        ring = []
        for i in range(n):
            a = turn + (i + shift) * math.tau / n + rng.uniform(-0.07, 0.07) * rag
            tip = i % 2 == 0
            w = wide[(i // 2) % lobes]
            far = r * reach * w * (1 + rag * (rng.uniform(-0.05, 0.07) if tip else -zig + rng.uniform(-0.04, 0.04)))
            y = h * high + rag * r * ((-droop if tip else droop * 0.35) + rng.uniform(-0.04, 0.04))
            p = c + lean @ (ring_dir(a) * far + UP * y)
            ring.append(p)
            if rag == 1.0 and (tip or (j == 0 and not flat)):
                buds.append((p, a, rng.uniform(-1.5, -0.5), 0.45))
            elif j == len(tiers) - 1 and i < tufts * 2 and tip:
                buds.append((p, a, rng.uniform(-0.2, 0.35), 0.35))
        rings.append(ring)
    rings.append([c + lean @ Vector((rng.uniform(-0.1, 0.1) * r, h * 1.04, rng.uniform(-0.1, 0.1) * r))])

    # The cloth is laid out from the crown, so neither the tiers nor the rim show a seam.
    spread = [0.0] + ([0.95, 0.52] if flat else [1.0, 0.72, 0.62, 0.42]) + [0.0]
    scale = DENSITY[mat] * (1.0 if flat else 1.1)

    def uvs(j, i):
        a = i * math.tau / n
        return (c.x * 0.37 + math.cos(a) * spread[j] * r * scale, c.z * 0.37 + math.sin(a) * spread[j] * r * scale)
    part.add(Shape(70, (c - UP * h * 0.5, 0.45)).loft(rings, mat, uvs))
    for p, a, pitch, tuck in buds:
        out = (lean @ (ring_dir(a + rng.uniform(-0.6, 0.6)) + UP * pitch)).normalized()
        size = leaf * rng.uniform(0.8, 1.25)
        frond(part, p - out * size * tuck, out, size, size * slim, c - UP * h * 0.5, mat)
    return [b[0] for b in buds if b[3] > 0.4]


def frond(part, base, way, long, wide, centre, mat):
    """One folded leaf, four triangles: a ridge on top and a flat back."""
    way = way.normalized()
    side = way.cross(UP).normalized()
    up = side.cross(way).normalized()
    s = Shape(20, (centre, 0.35))
    mid = base + way * long * 0.52 - up * wide * 0.22
    s.v = [base, mid - side * wide / 2, base + way * long, mid + side * wide / 2]
    for f in ((0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)):
        s.face(f, mat)
    part.add(s)


def ribbon(part, top, long, wide, rng, mat=BOG):
    """A hanging strand of moss."""
    a = rng.uniform(0, math.tau)
    sway = ring_dir(rng.uniform(0, math.tau)) * long * 0.07
    rings, reach = [], [0.0, 0.34, 0.70]
    for t, w in zip(reach, (0.55, 1.0, 0.62)):
        p = top - UP * long * t + sway * math.sin(t * 4)
        turn = a + t * 0.9
        across, out = ring_dir(turn), ring_dir(turn + math.pi / 2)
        rings.append([p + across * wide * w / 2, p + out * wide * w * 0.24, p - across * wide * w / 2])
    rings.append([top - UP * long + sway * 0.4])
    d = DENSITY[mat]
    drop = (*reach, 1.0)
    part.add(Shape(75).loft(rings, mat, lambda j, i: (top.x + i * wide * 0.72 * d, top.z - drop[j] * long * d)))


def hull(planes):
    """Corners and faces of the solid behind a set of (normal, distance) planes."""
    pts, sides = [], [[] for _ in planes]
    for i, j, k in itertools.combinations(range(len(planes)), 3):
        (a, da), (b, db), (c, dc) = planes[i], planes[j], planes[k]
        det = a.dot(b.cross(c))
        if abs(det) < 1e-5:
            continue
        p = (b.cross(c) * da + c.cross(a) * db + a.cross(b) * dc) / det
        if any(n.dot(p) > d + 1e-5 for n, d in planes):
            continue
        at = next((q for q, old in enumerate(pts) if (old - p).length < 2e-3), None)
        if at is None:
            at = len(pts)
            pts.append(p)
        for f in (i, j, k):
            if at not in sides[f]:
                sides[f].append(at)
    out = []
    for (n, _), idx in zip(planes, sides):
        if len(idx) < 3:
            out.append([])
            continue
        mid = sum((pts[i] for i in idx), Vector((0, 0, 0))) / len(idx)
        u = (pts[idx[0]] - mid).normalized()
        v = n.cross(u)
        out.append(sorted(idx, key=lambda i: math.atan2((pts[i] - mid).dot(v), (pts[i] - mid).dot(u))))
    return pts, out


def stone(part, planes, bevel=0.0, mat=ROCK, soft=50, uv=None, keep=()):
    """A cut block. Each edge gets a chamfer plane of its own. Planes in `keep` stay sharp."""
    planes = [(Vector(n).normalized(), d) for n, d in planes]
    if bevel:
        pts, faces = hull(planes)
        cuts = []
        for i, j in itertools.combinations(range(len(planes)), 2):
            shared = set(faces[i]) & set(faces[j])
            if len(shared) != 2 or i in keep or j in keep:
                continue
            p, q = (pts[k] for k in shared)
            n = planes[i][0] + planes[j][0]
            if (p - q).length < bevel * 1.5 or n.length > 1.93:   # short or nearly flat edges need none
                continue
            n.normalize()
            cuts.append((n, n.dot(p) - bevel * (1 - planes[i][0].dot(n)) ** 0.5))
        planes = planes + cuts
    pts, faces = hull(planes)
    s = Shape(soft)
    s.v = pts
    for k, idx in enumerate(faces):
        if len(idx) > 2:
            s.face(idx, mat, uv(k, planes[k][0], [pts[i] for i in idx]) if uv else None)
    part.add(s)
    return pts


def boulder(part, at, size, top, rng, floor, turn=0.0, sides=6, flare=0.22, bevel=0.07, chips=2, height=None, mat=ROCK):
    """A chunky amethyst block: flared cut sides, a tilted top, a few knocked-off corners.
    `size` is its half widths, `top` the slope of its lid."""
    at = Vector(at)
    h = height or size[1]
    planes = [(Vector((0, -1, 0)), -floor)]
    rot = Matrix.Rotation(turn, 3, "Y")
    for i in range(sides):
        a = (i + rng.uniform(-0.22, 0.22)) * math.tau / sides
        n = Vector((math.cos(a), flare * rng.uniform(0.4, 1.5), math.sin(a))).normalized()
        reach = math.hypot(size[0] * math.cos(a), size[2] * math.sin(a)) * rng.uniform(0.92, 1.05)
        n = rot @ n
        planes.append((n, n.dot(at) + reach))
    lid = (rot @ Vector((top[0], 1, top[1]))).normalized()
    planes.append((lid, lid.dot(at + UP * h)))
    for i in range(chips):
        a = rng.uniform(0, math.tau)
        n = (rot @ Vector((math.cos(a), rng.uniform(0.7, 1.3), math.sin(a)))).normalized()
        support = lid.dot(n) * h + min(size[0], size[2]) * math.sqrt(max(0, 1 - n.y ** 2)) * 0.80
        planes.append((n, n.dot(at) + support * rng.uniform(0.88, 0.98)))
    return stone(part, planes, bevel, mat, keep=(0,))


def lathe(part, cx, cz, sides, profile, mat, soft=32, turn=0.0, caps=(True, True)):
    """Turns (radius, height) pairs about an upright axis. Radius 0 closes to a point."""
    rings = [[Vector((cx, y, cz))] if r == 0 else
             [Vector((cx, y, cz)) + ring_dir(turn + i * math.tau / sides) * r for i in range(sides)] for r, y in profile]
    along = [0.0]
    for p, q in zip(profile, profile[1:]):
        along.append(along[-1] + math.dist(p, q) * DENSITY[mat])
    wide = max(r for r, _ in profile) * math.tau / sides * DENSITY[mat]
    part.add(Shape(soft).loft(rings, mat, lambda j, i: (i * wide, along[j]), caps))


def beam(part, path, w, d, mat=WOOD, bevel=0.03, across=None, soft=30):
    """A squared timber with worn corners, through a list of points. `across` is the way its
    width runs."""
    pts = [Vector(p) for p in path]
    outline = [(-w / 2 + bevel, -d / 2), (w / 2 - bevel, -d / 2), (w / 2, -d / 2 + bevel), (w / 2, d / 2 - bevel),
               (w / 2 - bevel, d / 2), (-w / 2 + bevel, d / 2), (-w / 2, d / 2 - bevel), (-w / 2, -d / 2 + bevel)]
    if not bevel:
        outline = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    rings = []
    for k, p in enumerate(pts):
        t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        u = Vector(across or (1, 0, 0))
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        rings.append([p + u * a + v * b for a, b in outline])
    along = [0.0]
    for p, q in zip(pts, pts[1:]):
        along.append(along[-1] + (q - p).length * DENSITY[mat])
    round_ = [0.0]
    for i in range(len(outline)):
        round_.append(round_[-1] + math.dist(outline[i], outline[(i + 1) % len(outline)]) * DENSITY[mat])
    part.add(Shape(soft).loft(rings, mat, lambda j, i: (round_[i], along[j])))


# --- Trees --------------------------------------------------------------------

def core_at(pts, y):
    """The middle of a trunk at a height."""
    for p, q in zip(pts, pts[1:]):
        if p.y <= y <= q.y:
            return p.lerp(q, (y - p.y) / (q.y - p.y))
    return pts[0] if y < pts[0].y else pts[-1]


def gripping_root(part, core, girth, a, wind, start, reach, floor, r, rng, sides=6, segs=9, knee=0.0):
    """A strand that winds down the trunk, leaves it at the flare and digs into the ground."""
    path = []
    for t in (1.0, 0.62, 0.30):
        y = start * t
        path.append(core_at(core, y) + ring_dir(a + wind * t) * girth * (0.62 + 0.75 * (1 - t) ** 2) + UP * (y - core_at(core, y).y))
    bend = rng.uniform(-0.35, 0.35)
    out = ring_dir(a + bend * 0.4)
    foot = core_at(core, 0) * 1.0
    foot.y = 0
    path.append(foot + out * lerp(girth, reach, 0.42) + UP * (0.20 * start * 0.45 + knee))
    path.append(foot + ring_dir(a + bend * 0.9) * reach * 0.74 + UP * (r * 0.30 + knee * 0.4))
    path.append(foot + ring_dir(a + bend * 1.5) * reach * 0.95 + UP * floor * 0.34)
    path.append(foot + ring_dir(a + bend * 1.7) * reach + UP * floor)
    tube(part, path, (r * 0.62, r * 0.95, r * 1.08, r * 0.92, r * 0.64, r * 0.42, r * 0.22), sides, segs, flute=0.10, floor=floor,
         phase=a, soft=60)
    return path


def tree_hero(trunk, canopy):
    rng = random.Random(1441)
    core = tube(trunk, [(0.40, -0.7, 0), (0.12, 0.5, 0.05), (-0.58, 2.0, 0.15), (-0.32, 3.7, -0.05), (0.50, 5.6, 0)],
                (1.05, 0.95, 0.74, 0.68, 0.58), 12, 9, flute=0.14, twist=3.0)
    for k in range(7):
        a = k * math.tau / 7 + rng.uniform(-0.2, 0.2)
        r = rng.uniform(0.34, 0.46)
        reach = rng.uniform(3.2, 4.4)
        path = gripping_root(trunk, core, 0.82, a, -1.15, rng.uniform(2.8, 4.5), reach, -1.2, r, rng, 6, 7)
        if k % 2 == 0:                    # some roots fork before they go under
            fork = path[3].lerp(path[4], 0.35)
            out = ring_dir(a + rng.choice((-0.62, 0.62)))
            tube(trunk, [fork - out * 0.15, fork + out * 0.75 - UP * 0.10, fork + out * 1.35 - UP * 0.55, fork + out * 1.5 - UP * 1.3],
                 (r * 0.62, r * 0.50, r * 0.34, r * 0.18), 4, 3, floor=-1.2)
    limbs = [
        # The five boughs, each starting inside the trunk.
        ([(-0.1, 4.0, 0.05), (0.95, 5.25, 0.25), (2.05, 5.75, 0.55), (2.95, 6.9, 0.65), (3.6, 8.6, 0.8)], (0.52, 0.44, 0.35, 0.25, 0.10), 7, 6),
        ([(-0.2, 3.3, 0), (-1.0, 4.7, 0.35), (-1.55, 5.7, 0.75), (-2.55, 6.5, 0.95), (-2.9, 8.4, 1.1)], (0.46, 0.42, 0.33, 0.23, 0.10), 7, 6),
        ([(0.3, 5.0, 0), (0.95, 6.7, -0.3), (0.35, 8.2, -0.35), (0.75, 9.8, 0.05), (0.8, 11.9, 0.1)], (0.56, 0.44, 0.33, 0.23, 0.10), 7, 6),
        ([(0.1, 4.6, 0), (0.55, 5.7, 1.2), (0.55, 6.8, 2.1), (1.05, 8.6, 2.9)], (0.40, 0.34, 0.24, 0.09), 6, 5),
        ([(0.1, 4.5, 0), (-0.3, 5.8, -1.25), (0.25, 6.9, -2.4), (0.1, 8.5, -3.2)], (0.40, 0.34, 0.24, 0.09), 6, 5),
        # Twigs that carry the clumps between them.
        ([(2.0, 5.8, 0.5), (2.55, 7.4, -0.55), (2.65, 9.7, -1.3)], (0.24, 0.18, 0.07), 4, 3),
        ([(-1.5, 5.7, 0.7), (-1.85, 7.5, -0.2), (-1.9, 9.7, -1.0)], (0.24, 0.18, 0.07), 4, 3),
        ([(0.4, 8.0, -0.3), (-0.45, 9.0, 0.9), (-0.8, 10.4, 1.7)], (0.22, 0.16, 0.06), 4, 3),
        ([(0.55, 8.5, -0.2), (1.8, 9.3, 0.9), (2.6, 10.4, 1.6)], (0.22, 0.16, 0.06), 4, 3),
        ([(2.6, 6.4, 0.6), (3.5, 6.2, -0.1), (4.3, 6.6, -0.7)], (0.22, 0.16, 0.06), 4, 3),
        ([(-2.1, 6.1, 0.85), (-2.9, 5.9, 0.1), (-3.8, 6.55, -0.6)], (0.20, 0.15, 0.06), 4, 3)]
    for path, radii, sides, segs in limbs:
        tube(trunk, path, radii, sides, segs, flute=0.10 if sides == 6 else 0.0)
    for c, r, h, lobes, tilt in [
            ((3.35, 8.0, 0.85), 2.15, 1.6, 8, (0.05, -0.20)), ((-2.95, 7.85, 1.15), 2.1, 1.55, 8, (0.08, 0.20)),
            ((0.95, 7.95, 2.9), 2.05, 1.5, 8, (0.22, 0.0)), ((0.1, 7.95, -3.05), 2.1, 1.55, 8, (-0.22, 0.0)),
            ((2.5, 9.45, -1.3), 2.2, 1.65, 8, (-0.12, -0.16)), ((-1.85, 9.5, -0.9), 2.2, 1.65, 8, (-0.10, 0.16)),
            ((-0.75, 10.1, 1.6), 2.0, 1.55, 8, (0.18, 0.12)), ((2.35, 10.1, 1.5), 1.95, 1.5, 8, (0.16, -0.16)),
            ((0.6, 11.25, -0.1), 2.45, 1.95, 8, (0, 0)),
            ((4.25, 6.35, -0.75), 1.25, 0.9, 6, (0, -0.10)), ((-3.8, 6.3, -0.65), 1.2, 0.9, 6, (0, 0.12))]:
        cushion(canopy, c, r, h, lobes, rng, LEAF, tilt, leaf=0.80)


def tree_med(trunk, canopy):
    rng = random.Random(77)
    core = tube(trunk, [(0.12, -0.5, 0), (-0.05, 0.4, 0), (-0.68, 1.55, 0.1), (-0.42, 2.8, 0.05), (0.42, 3.75, -0.08), (0.75, 4.9, 0)],
                (0.50, 0.43, 0.33, 0.29, 0.25, 0.17), 10, 10, flute=0.13, twist=2.0)
    for k in range(5):
        a = k * math.tau / 5 + 0.3 + rng.uniform(-0.25, 0.25)
        gripping_root(trunk, core, 0.38, a, -1.0, rng.uniform(1.2, 1.9), rng.uniform(1.35, 1.9), -0.9, rng.uniform(0.15, 0.20), rng, 5, 7)
    for path, radii, sides, segs in [
            ([(0.2, 3.5, -0.05), (1.0, 3.75, 0.2), (1.55, 4.3, 0.35), (1.75, 5.3, 0.4)], (0.22, 0.18, 0.13, 0.05), 5, 5),
            ([(-0.5, 2.5, 0.05), (-1.05, 3.2, -0.1), (-1.6, 3.6, -0.25), (-1.75, 4.7, -0.3)], (0.23, 0.18, 0.13, 0.05), 5, 5),
            ([(0.7, 4.6, 0), (0.55, 5.4, -0.05), (0.2, 6.6, -0.1)], (0.17, 0.13, 0.05), 5, 3),
            ([(0.4, 3.7, -0.05), (0.35, 4.2, 0.75), (0.35, 5.1, 1.4)], (0.17, 0.12, 0.05), 5, 3),
            ([(0.5, 3.8, -0.1), (0.3, 4.4, -0.85), (0.15, 5.3, -1.5)], (0.17, 0.12, 0.05), 5, 3)]:
        tube(trunk, path, radii, sides, segs)
    for c, r, h, lobes, tilt in [
            ((1.75, 4.75, 0.45), 1.38, 1.05, 7, (0.06, -0.20)), ((-1.75, 4.15, -0.3), 1.35, 1.0, 7, (0, 0.20)),
            ((0.35, 4.75, 1.45), 1.35, 1.05, 7, (0.22, 0)), ((0.1, 4.95, -1.5), 1.35, 1.05, 7, (-0.22, 0)),
            ((-0.65, 5.35, 0.25), 1.35, 1.05, 7, (0.05, 0.14)), ((0.45, 6.05, -0.1), 1.70, 1.45, 8, (0, -0.06))]:
        cushion(canopy, c, r, h, lobes, rng, LEAF, tilt, leaf=0.60)


def tree_cypress(trunk, canopy):
    rng = random.Random(909)
    core = tube(trunk, [(0.05, -0.9, 0), (0.05, 0.6, 0), (0.38, 1.9, 0.2), (-0.12, 3.4, 0.22), (0.26, 5.0, -0.12), (-0.10, 6.7, 0.02), (0.12, 8.5, 0)],
                (0.62, 0.52, 0.40, 0.31, 0.25, 0.17, 0.06), 10, 9, flute=0.16, twist=4.2)
    for k in range(8):                    # knees: up and over, then down through the water
        a = k * math.tau / 8 + rng.uniform(-0.18, 0.18)
        gripping_root(trunk, core, 0.46, a, -1.2, rng.uniform(1.7, 2.6), rng.uniform(1.7, 2.5), -1.4, rng.uniform(0.17, 0.25), rng, 5, 5,
                      knee=rng.uniform(0.18, 0.50))
    for k in range(3):
        a, far, h = 0.8 + k * 2.2, rng.uniform(1.9, 2.5), rng.uniform(0.45, 0.8)
        p = ring_dir(a) * far
        tube(trunk, [p - UP * 0.7, p + UP * h * 0.3, p + UP * h], (0.20, 0.14, 0.05), 5, 2, point=True)
    a = 0.5
    # (height on the trunk, reach, spray radius)
    for k, (y, reach, r) in enumerate([(4.0, 2.25, 1.25), (4.35, 2.05, 1.15), (4.95, 1.95, 1.15), (5.55, 1.55, 1.05), (6.15, 1.40, 1.0),
                                       (6.8, 1.05, 0.90), (7.35, 0.70, 0.80)]):
        a += 2.4 + rng.uniform(-0.2, 0.2)
        out, start = ring_dir(a), core_at(core, y)
        side = ring_dir(a + math.pi / 2) * rng.uniform(-0.3, 0.3)
        tip = start + out * reach + UP * rng.uniform(0.75, 0.95)
        fat = 0.17 - 0.012 * k
        tube(trunk, [start, start + out * reach * 0.38 + UP * 0.10 + side, start + out * reach * 0.72 + UP * 0.72 + side, tip + UP * 0.12],
             (fat, fat * 0.82, fat * 0.55, fat * 0.25), 4, 4)
        lean = (out.z * 0.14, -out.x * 0.14)
        tips = cushion(canopy, tip, r * 0.92, 0.62, 6, rng, BOG, lean, zig=0.36, droop=0.16, leaf=0.72, slim=0.62, flat=True, tufts=2)
        if k < 5:                         # a second, smaller spray riding the same bough
            low = start + out * reach * 0.52 + ring_dir(a + math.pi / 2) * rng.choice((-0.5, 0.5)) + UP * rng.uniform(0.95, 1.25)
            cushion(canopy, low, r * 0.68, 0.50, 5, rng, BOG, lean, zig=0.36, droop=0.16, leaf=0.60, slim=0.62, flat=True, tufts=2)
        for p in rng.sample(tips, 3 if k < 5 else 1):
            at = p.lerp(tip, rng.uniform(0.02, 0.16)) + UP * 0.08
            for _ in range(2):
                top = at + ring_dir(rng.uniform(0, math.tau)) * rng.uniform(0.0, 0.16)
                long = min(rng.uniform(0.7, 1.9), top.y - 3.6)
                if long > 0.35:
                    ribbon(canopy, top, long, rng.uniform(0.17, 0.28), rng)
    cushion(canopy, (0.12, 8.05, 0), 0.85, 0.95, 6, rng, BOG, zig=0.30, droop=0.14, leaf=0.60, slim=0.62, flat=True, tufts=4)


# --- Rock and crystal ---------------------------------------------------------

def cliff(body, _):
    rng = random.Random(31)
    # The great wedge, split by a leaning crack; the right half has slipped.
    crack = Vector((1, 0.20, 0.28)).normalized()
    lid = Vector((-0.42, 1, 0.16)).normalized()
    wedge = [(Vector((0, -1, 0)), 0.9), (Vector((-1, 0.34, 0.12)), 1.62), (Vector((-0.55, 0.22, 0.9)), 1.50), (Vector((0.35, 0.16, 1)), 1.28),
             (Vector((1, 0.12, 0.30)), 1.32), (Vector((0.75, 0.20, -0.8)), 1.42), (Vector((-0.35, 0.18, -1)), 1.30)]
    left = wedge + [(crack, -0.02), (lid, 2.10), (Vector((-0.5, 0.75, 0.75)), 1.78), (Vector((-0.8, 0.8, -0.5)), 1.72)]
    right = wedge + [(-crack, -0.05), (Vector((-0.50, 1, 0.24)), 2.52), (Vector((0.8, 0.85, 0.35)), 2.34), (Vector((0.2, 0.9, -0.85)), 2.18)]
    shift = Vector((-0.35, 0, -0.25))
    for planes in (left, right):
        planes = [(n.normalized(), d) for n, d in planes]
        stone(body, [(n, d + n.dot(shift)) for n, d in planes], 0.085, keep=(0,))
    boulder(body, (1.62, 0, 0.55), (0.88, 1.35, 0.80), (0.22, 0.20), rng, -0.9, turn=0.5, bevel=0.06)
    boulder(body, (-1.75, 0, 0.95), (0.68, 0.80, 0.62), (-0.20, 0.24), rng, -0.9, turn=1.2, bevel=0.05, chips=1)
    boulder(body, (0.55, 0, 1.45), (0.42, 0.42, 0.36), (0.12, 0.25), rng, -0.5, turn=0.2, sides=5, bevel=0.035, chips=0)
    boulder(body, (-1.05, 0, 1.55), (0.30, 0.28, 0.28), (0.2, 0.1), rng, -0.5, turn=0.8, sides=5, bevel=0.03, chips=0)
    boulder(body, (1.35, 0, -0.95), (0.60, 0.72, 0.52), (0.18, -0.25), rng, -0.7, turn=0.9, sides=5, bevel=0.045, chips=1)


def crystals(base, shards):
    rng = random.Random(12)
    # (foot, lean, height above the ground, half width, turn)
    for foot, lean, h, w, turn in [((-0.02, 0, -0.04), (0.05, -0.03), 2.18, 0.215, 0.2), ((0.24, 0, 0.10), (0.25, 0.08), 1.50, 0.165, 0.7),
                                   ((-0.25, 0, 0.10), (-0.24, 0.12), 1.28, 0.160, 1.1), ((0.10, 0, -0.25), (0.16, -0.30), 1.05, 0.135, 0.4),
                                   ((-0.04, 0, 0.30), (0.16, 0.48), 0.80, 0.125, 0.0)]:
        foot = Vector(foot)
        axis = Vector((lean[0], 1, lean[1])).normalized()
        u = axis.cross(Vector((0, 0, 1))).normalized()
        v = axis.cross(u)
        long = h / axis.y
        planes = [(-axis, -axis.dot(foot) + 0.25)]
        for i in range(6):
            a = turn + i * math.tau / 6
            n = (u * math.cos(a) + v * math.sin(a) - axis * 0.055).normalized()   # widens a little to the shoulder
            planes.append((n, n.dot(foot) + w * rng.uniform(0.86, 1.0)))
        tip = foot + axis * long + (u * math.cos(turn + 1) + v * math.sin(turn + 1)) * w * 0.35
        for i, rise in enumerate((0.50, 0.72, 0.62, 0.95)):    # a chisel: one long cut and three steep ones
            a = turn + 0.5 + i * math.tau / 4 + rng.uniform(-0.2, 0.2)
            n = (u * math.cos(a) + v * math.sin(a) + axis * rise).normalized()
            planes.append((n, n.dot(tip)))

        def uv(k, n, pts):                # one tone of the facet strip per side, pale at the tip
            side = axis.cross(n)
            side = side.normalized() if side.length > 0.01 else u
            return [((k * 3 % 8) / 8 + 0.06 + p.dot(side) * 0.4, 0.98 - (tip - p).dot(axis) * 0.4) for p in pts]
        stone(shards, planes, 0.022 if w > 0.15 else 0.0, CRYSTAL, soft=8, uv=uv, keep=(0, 7, 8, 9, 10))
    for k in range(7):                    # the broken collar
        a = k * math.tau / 7 + rng.uniform(-0.15, 0.15)
        big = k % 2 == 0
        size = rng.uniform(0.21, 0.26) if big else rng.uniform(0.15, 0.20)
        far = 0.58 - size
        tall = rng.uniform(0.34, 0.50) if big else rng.uniform(0.17, 0.28)
        boulder(base, ring_dir(a) * far, (size, tall, size * 0.9), (math.cos(a) * 0.5, math.sin(a) * 0.5), rng, -0.4, sides=5,
                flare=0.30, bevel=0.028 if big else 0.0, chips=1 if big else 0)
    boulder(base, (0, 0, 0), (0.42, 0.20, 0.42), (0.05, 0.05), rng, -0.4, sides=6, bevel=0.0, chips=0)


# --- Camp ---------------------------------------------------------------------

def camp_lantern(body, glow):
    # A crooked post, a crossbeam let into its head, and a strut under the beam.
    beam(body, [(0.02, -0.5, 0), (0.0, 0.25, 0.0), (-0.055, 1.0, 0.02), (-0.015, 1.75, 0.03), (0.03, 2.35, 0.0), (0.015, 2.72, -0.01)],
         0.19, 0.19, bevel=0.035)
    lathe(body, 0.013, -0.01, 4, [(0.155, 2.69), (0.155, 2.73), (0.0, 2.80)], WOOD, turn=math.pi / 4)
    beam(body, [(-0.24, 2.40, 0.0), (0.25, 2.47, 0.0), (0.80, 2.50, 0.02)], 0.13, 0.13, bevel=0.025, across=(0, 0, 1))
    beam(body, [(0.02, 1.90, 0.02), (0.22, 2.14, 0.015), (0.46, 2.44, 0.01)], 0.085, 0.085, bevel=0, across=(0, 0, 1))
    beam(body, [(0.17, -0.45, 0.13), (0.13, 0.12, 0.10), (0.06, 0.52, 0.06)], 0.10, 0.08, bevel=0)      # wedges driven in at the foot
    beam(body, [(-0.18, -0.45, -0.08), (-0.14, 0.10, -0.06), (-0.07, 0.40, -0.03)], 0.09, 0.09, bevel=0)
    for y, x in ((2.30, 0.027), (0.62, -0.03)):     # iron bands
        lathe(body, x, 0.01, 4, [(0.157, y), (0.157, y + 0.07)], IRON, turn=math.pi / 4)
    lathe(body, 0.68, 0.015, 4, [(0.112, 2.425), (0.112, 2.435), (0.112, 2.57), (0.112, 2.575)], IRON, turn=math.pi / 4)
    x, z, low = 0.68, 0.015, 1.76
    tube(body, [(x, 2.44, z), (x + 0.045, 2.375, z), (x, 2.31, z), (x - 0.035, 2.34, z)], (0.014, 0.014, 0.014, 0.012), 4, 5, IRON)
    tube(body, [(x - 0.055, 2.18, z), (x - 0.05, 2.29, z), (x + 0.05, 2.29, z), (x + 0.055, 2.18, z)], (0.012,) * 4, 4, 5, IRON)
    top = low + 0.36
    lathe(body, x, z, 6, [(0.10, low - 0.05), (0.165, low - 0.03), (0.165, low + 0.015), (0.12, low + 0.03)], IRON)
    lathe(body, x, z, 6, [(0.13, top - 0.02), (0.205, top - 0.025), (0.19, top + 0.015), (0.075, top + 0.10), (0.05, top + 0.135), (0.0, top + 0.16)], IRON)
    for i in range(6):
        a = i * math.tau / 6
        p, q = ring_dir(a) * 0.145, ring_dir(a) * 0.152
        beam(body, [Vector((x, low, z)) + p, Vector((x, top, z)) + q], 0.026, 0.026, IRON, 0, across=ring_dir(a + math.pi / 2))
    lathe(glow, x, z, 8, [(0.07, low + 0.02), (0.112, low + 0.07), (0.116, low + 0.20), (0.085, low + 0.30), (0.06, top - 0.012)], AMBER, soft=60)


def camp_brazier(body, glow):
    rng = random.Random(6)
    # Iron bowl with a thick rolled rim, hollow down to the coals.
    lathe(body, 0, 0, 12, [(0.10, 0.34), (0.27, 0.39), (0.41, 0.53), (0.435, 0.69), (0.475, 0.71), (0.475, 0.77), (0.41, 0.775), (0.375, 0.66), (0.0, 0.62)],
          IRON, soft=38)
    for i in range(6):                    # ribs, curling out over the rim
        a = i * math.tau / 6 + math.pi / 6
        out = ring_dir(a)
        beam(body, [out * 0.17 + UP * 0.34, out * 0.415 + UP * 0.505, out * 0.462 + UP * 0.71, out * 0.435 + UP * 0.86], 0.055, 0.035, IRON, 0,
             across=ring_dir(a + math.pi / 2))
    for i in range(3):                    # squat forged legs
        a = i * math.tau / 3 + math.pi / 2
        out = ring_dir(a)
        beam(body, [out * 0.16 + UP * 0.44, out * 0.37 + UP * 0.36, out * 0.40 + UP * 0.20, out * 0.32 + UP * 0.07, out * 0.43 - UP * 0.02,
                    out * 0.44 - UP * 0.2], 0.085, 0.07, IRON, 0, across=ring_dir(a + math.pi / 2), soft=50)
    ring = [ring_dir(i * math.tau / 6 + math.pi / 6) * 0.36 + UP * 0.17 for i in range(6)]
    s = Shape(50)
    for p in ring:
        out = Vector((p.x, 0, p.z)).normalized()
        s.v += [p + out * 0.022, p + UP * 0.022, p - out * 0.022, p - UP * 0.022]
    for i in range(6):
        for k in range(4):
            a, b = i * 4, (i + 1) % 6 * 4
            s.face((a + k, a + (k + 1) % 4, b + (k + 1) % 4, b + k), IRON)
    body.add(s)
    # Coals, then tongues of flame leaning together.
    lathe(glow, 0, 0, 9, [(0.36, 0.64), (0.37, 0.70), (0.24, 0.755), (0.0, 0.77)], AMBER, soft=25, turn=0.2)
    for i in range(6):
        a = i * math.tau / 6 + rng.uniform(-0.2, 0.2)
        p = ring_dir(a) * rng.uniform(0.23, 0.29)
        size = rng.uniform(0.055, 0.075)
        boulder(body, (p.x, 0.735, p.z), (size, 0.05, size), (0.2, 0.1), rng, 0.69, turn=a, sides=4, bevel=0, chips=0, mat=IRON)
    for x, z, h, w, lean in [(0.0, 0.0, 1.20, 0.115, 0.05), (0.17, 0.05, 1.04, 0.075, 0.06), (-0.17, 0.05, 1.09, 0.08, -0.06),
                             (0.04, -0.19, 1.00, 0.075, 0.04), (0.02, 0.20, 0.97, 0.07, -0.05)]:
        low = 0.71
        rise = h - low
        tube(glow, [(x, low, z), (x + lean * 1.1, low + rise * 0.26, z), (x - lean * 0.7, low + rise * 0.62, z), (x + lean * 1.2, h, z)],
             (w * 0.8, w * 1.05, w * 0.55, 0.0), 6, 4, AMBER, twist=0.9, point=True, flute=0.12)


# --- Export -------------------------------------------------------------------

def make_materials():
    mats = {}
    for name, (colour, metal, rough, strength, _) in MATERIALS.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if strength:
            bsdf.inputs["Emission Color"].default_value = (*srgb(colour), 1)
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[name] = mat
    return mats


def check_faces(parts):
    """Looks in from all round, and counts how often a triangle's back is what is seen."""
    pts, faces, owner = [], [], []
    for part in parts:
        for t in part.tris:
            faces.append((len(pts), len(pts) + 1, len(pts) + 2))
            pts += t[0]
            owner.append(t[3])
    tree = BVHTree.FromPolygons(pts, faces)
    lo = Vector([min(p[k] for p in pts) for k in range(3)])
    hi = Vector([max(p[k] for p in pts) for k in range(3)])
    rng = random.Random(5)
    hits, bad = 0, []
    for _ in range(40000):
        away = Vector([rng.gauss(0, 1) for _ in range(3)]).normalized()
        aim = Vector([rng.uniform(lo[k], hi[k]) for k in range(3)])
        at, n, k, _ = tree.ray_cast(aim + away * 80, -away)
        if at is None:
            continue
        hits += 1
        if n.dot(away) < -1e-4:
            bad.append((owner[k], tuple(round(c, 2) for c in at)))
    log(f"  rays that met a back face: {len(bad)} of {hits}  {bad[:6]}")
    turned = sum(1 for part in parts for t in part.tris
                 if any((t[0][1] - t[0][0]).cross(t[0][2] - t[0][0]).dot(n) <= 0 for n in t[1]))
    log(f"  triangles with a normal that opposes their winding: {turned}")


def uv_scale(part, mat):
    real = flat = 0.0
    for p, _, uv, m in part.tris:
        if m == mat:
            real += (p[1] - p[0]).cross(p[2] - p[0]).length
            flat += abs((uv[1][0] - uv[0][0]) * (uv[2][1] - uv[0][1]) - (uv[1][1] - uv[0][1]) * (uv[2][0] - uv[0][0]))
    return math.sqrt(flat / real)


def make(name, names, job, budget, mats):
    log(f"\n== {name}.glb ==")
    parts = [Part(n) for n in names]
    job(*parts, *([None] * (2 - len(parts))))
    check_faces(parts)
    objs = [p.build(mats) for p in parts]
    total = sum(p.count for p in parts)
    lo, hi = budget
    log(f"  triangles: {' + '.join(f'{p.count} {p.name}' for p in parts)} = {total}  (budget {lo}..{hi}: {'ok' if lo <= total <= hi else 'OUT'})")
    for title, chosen in [("all", parts)] + ([(p.name, [p]) for p in parts] if len(parts) > 1 else []):
        pts = [p for part in chosen for t in part.tris for p in t[0]]
        log(f"  {title}: " + ", ".join(f"{axis} {min(p[k] for p in pts):+.3f}..{max(p[k] for p in pts):+.3f}" for k, axis in enumerate("xyz")))
    for p in parts:
        log(f"  {p.name}: " + ", ".join(f"{m} ({uv_scale(p, m):.2f} repeats/m)" for m in sorted({t[3] for t in p.tris})))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(MODELS, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_texcoords=True,
                              export_normals=True, export_materials="EXPORT", export_animations=False)
    log(f"  exported {os.path.getsize(path)} bytes")
    return objs


# --- Previews -----------------------------------------------------------------

def dress(mats):
    """Puts the province's painted textures on. Runs after the export, so none of it ships."""
    for name, (colour, _, _, _, tex) in MATERIALS.items():
        nodes, links = mats[name].node_tree.nodes, mats[name].node_tree.links
        bsdf = nodes["Principled BSDF"]
        if tex:
            img = nodes.new("ShaderNodeTexImage")
            img.image = bpy.data.images.load(os.path.join(TEXTURES, tex + ".png"))
            links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
            dent = nodes.new("ShaderNodeBump")
            dent.inputs["Strength"].default_value = 0.35
            dent.inputs["Distance"].default_value = 0.06
            links.new(img.outputs["Color"], dent.inputs["Height"])
            links.new(dent.outputs[0], bsdf.inputs["Normal"])
        if name == CRYSTAL:               # facets by the way they face, as crystal_glow.gdshader does
            geo, dot, ramp = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeVectorMath"), nodes.new("ShaderNodeValToRGB")
            dot.operation = "DOT_PRODUCT"
            dot.inputs[1].default_value = (-0.55, -0.45, 0.70)
            links.new(geo.outputs["Normal"], dot.inputs[0])
            links.new(dot.outputs["Value"], ramp.inputs["Fac"])
            ramp.color_ramp.interpolation = "CONSTANT"
            stops = ramp.color_ramp.elements
            stops[0].color, stops[1].color, stops[1].position = (*srgb("#0E6ED6"), 1), (*srgb("#24C8FF"), 1), 0.12
            stops.new(0.58).color = (*srgb("#8CF0FF"), 1)
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Base Color"].default_value = (*srgb("#0A3C8C"), 1)
            bsdf.inputs["Emission Strength"].default_value = 0.62
        if name == AMBER:                 # at full strength it clips to flat yellow; the game tone-maps it
            look, ramp = nodes.new("ShaderNodeLayerWeight"), nodes.new("ShaderNodeValToRGB")
            look.inputs["Blend"].default_value = 0.4
            links.new(look.outputs["Facing"], ramp.inputs["Fac"])
            stops = ramp.color_ramp.elements
            stops[0].color, stops[1].color = (*srgb("#FFD860"), 1), (*srgb("#E8600C"), 1)
            links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Base Color"].default_value = (*srgb("#7A3408"), 1)
            bsdf.inputs["Emission Strength"].default_value = 0.95


class Studio:
    def __init__(self):
        self.scene = scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 32
        scene.cycles.use_denoising = True
        scene.render.resolution_x = scene.render.resolution_y = 512
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.view_settings.view_transform = "Standard"
        world = bpy.data.worlds.new("Studio")
        scene.world = world
        world.use_nodes = True
        nodes, links = world.node_tree.nodes, world.node_tree.links
        seen, fill = nodes["Background"], nodes.new("ShaderNodeBackground")
        seen.inputs["Color"].default_value = (*srgb("#120A2E"), 1)
        fill.inputs["Color"].default_value = (*srgb("#8E84E8"), 1)
        fill.inputs["Strength"].default_value = 1.0
        ray, blend = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
        links.new(ray.outputs["Is Camera Ray"], blend.inputs[0])
        links.new(fill.outputs[0], blend.inputs[1])
        links.new(seen.outputs[0], blend.inputs[2])
        links.new(blend.outputs[0], nodes["World Output"].inputs["Surface"])
        self.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        self.camera.data.clip_end = 500
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera
        self.extra = []
        # Emission alone does not bloom in Cycles; the game's glow pass is stood in for here.
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        layers, glare, out = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
        glare.glare_type = "BLOOM"
        glare.inputs["Threshold"].default_value = 1.0
        glare.inputs["Strength"].default_value = 0.25
        glare.inputs["Size"].default_value = 0.35
        tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], out.inputs["Image"])

    def keep(self, obj):
        self.scene.collection.objects.link(obj)
        self.extra.append(obj)
        return obj

    def clear(self):
        for o in self.extra:
            bpy.data.objects.remove(o)
        self.extra = []

    def stand(self, objs, x=0.0, y=0.0, z=0.0, turn=0.0, size=1.0):
        for o in objs:
            c = self.keep(bpy.data.objects.new(o.name + "Shown", o.data))
            c.location = to_blender((x, y, z))
            c.rotation_euler = (0, 0, turn)
            c.scale = (size,) * 3

    def floor(self, colour, rough, size):
        mesh = bpy.data.meshes.new("Floor")
        n = 64
        mesh.from_pydata([to_blender((math.cos(-i * math.tau / n) * size, 0, math.sin(-i * math.tau / n) * size)) for i in range(n)], [], [range(n)])
        mat = bpy.data.materials.new("Floor")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1)
        bsdf.inputs["Roughness"].default_value = rough
        mesh.materials.append(mat)
        self.keep(bpy.data.objects.new("Floor", mesh))

    def sun(self, colour, power, towards, size=0.06):
        data = bpy.data.lights.new("Sun", "SUN")
        data.color, data.energy, data.angle = srgb(colour), power, size
        o = self.keep(bpy.data.objects.new("Sun", data))
        o.rotation_euler = (-Vector(to_blender(towards))).to_track_quat("-Z", "Y").to_euler()

    def shoot(self, name, eye, target, lens):
        """Warm key from the camera's left, cyan rim from behind on its right."""
        look = (Vector(target) - Vector(eye))
        look.y = 0
        look.normalize()
        right = Vector((-look.z, 0, look.x))
        self.sun("#FFC07A", 7.0, -right * 0.95 - look * 0.75 + UP * 0.85)
        self.sun("#4FD0FF", 5.5, right * 1.0 + look * 0.65 + UP * 0.55, 0.12)
        self.camera.location = to_blender(eye)
        self.camera.rotation_euler = (Vector(to_blender(target)) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.lens = lens
        self.scene.render.filepath = os.path.join(PANELS, f"_nature_{name}.png")
        bpy.ops.render.render(write_still=True)
        log(f"rendered _nature_{name}")
        self.clear()


def previews(kit):
    for objs in kit.values():
        for o in objs:
            o.hide_render = True
    s = Studio()
    s.stand(kit["tree_jungle_hero"], 2.2, 0, -2.0)
    s.stand(kit["tree_jungle_med"], -6.2, 0, 2.6)
    s.floor("#2A1A4E", 0.95, 30)
    s.shoot("1", (-3, 5.0, 30), (-1.35, 6.1, 0), 59)

    s.stand(kit["tree_bog_cypress"])
    s.floor("#141C46", 0.16, 30)
    s.shoot("2", (-4, 4.2, 17), (0, 4.35, 0), 55)

    s.stand(kit["cliff_boulder"], -1.2)
    s.stand(kit["crystal_node"], 2.75, 0, 1.1)
    s.floor("#2A1A4E", 0.95, 16)
    s.shoot("3", (-1.2, 3.2, 10.5), (0.2, 1.05, 0), 46)

    s.stand(kit["camp_lantern"], -0.75)
    s.stand(kit["camp_brazier"], 0.95, 0, 0.5)
    s.floor("#2A1A4E", 0.95, 12)
    s.shoot("4", (0.6, 2.0, 6.6), (0.12, 1.3, 0), 62)


def main():
    log(f"Blender {bpy.app.version_string}")
    os.makedirs(PANELS, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    kit = {}
    for name, names, job, budget in (
            ("tree_jungle_hero", ("TreeTrunk", "TreeCanopy"), tree_hero, (2600, 4200)),
            ("tree_jungle_med", ("TreeTrunk", "TreeCanopy"), tree_med, (1400, 2400)),
            ("tree_bog_cypress", ("TreeTrunk", "TreeCanopy"), tree_cypress, (1400, 2500)),
            ("cliff_boulder", ("BoulderBody",), cliff, (500, 1000)),
            ("crystal_node", ("CrystalBase", "CrystalShards"), crystals, (400, 800)),
            ("camp_lantern", ("LanternBody", "LanternGlow"), camp_lantern, (350, 700)),
            ("camp_brazier", ("BrazierBody", "BrazierGlow"), camp_brazier, (450, 900))):
        kit[name] = make(name, names, job, budget, mats)
        for o in kit[name]:               # so that the next file's TreeTrunk is not TreeTrunk.001
            o.name = o.data.name = f"{name}_{o.name}"
    log("\n== previews ==")
    dress(mats)
    previews(kit)
    log("\nDONE")


try:
    main()
except Exception:
    log("\nFAILED\n" + traceback.format_exc())
    raise
