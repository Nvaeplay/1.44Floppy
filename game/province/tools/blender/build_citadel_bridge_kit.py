"""Builds the Grand Citadel and lantern bridge kit: citadel_wall, citadel_tower,
citadel_gatehouse, citadel_keep and bridge_span (.glb), then renders the four preview
panels that stitch_citadel_kit.py joins into one sheet.

The files hold no textures. Every material has a contracted PM_* name, which
province_materials.gd swaps for the shared painterly one. Stone is unwrapped at 0.25
repeats a metre; panes run 0..1. The brick and slate patterns in the previews are
procedural stand-ins added after the export.

All geometry is written in Godot axes: x right, y up, z towards the viewer. Only
to_blender() knows about Blender's Z-up; the glTF exporter turns it back.
"""

import math
import os
import random
import traceback

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MODELS = os.path.join(ROOT, "assets", "models")
PANELS = os.path.join(MODELS, "previews")
REPORT = os.path.join(ROOT, "tools", "blender", "citadel_bridge_report.txt")

BRICK, TRIM, SLATE, ROCK = "PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_AmethystStone"
IRON, GOLD, AMBER = "PM_Iron", "PM_Gold", "PM_AmberGlow"
TECH, CIRCUIT = "PM_ObsidianTech", "PM_CircuitGlow"
# name: (colour, metallic, roughness, emission strength)
MATERIALS = {
    BRICK: ("#543987", 0.0, 0.86, 0), TRIM: ("#8B70BC", 0.0, 0.78, 0), SLATE: ("#362066", 0.0, 0.62, 0),
    ROCK: ("#432B70", 0.0, 0.92, 0), IRON: ("#221638", 0.55, 0.55, 0), GOLD: ("#E8A828", 0.65, 0.42, 0),
    AMBER: ("#FFC828", 0.0, 0.5, 2.2), TECH: ("#1C1630", 0.35, 0.38, 0), CIRCUIT: ("#68FFAE", 0.0, 0.5, 2.5)}
DENSITY = 0.25                            # texture repeats per metre
GROUND = -0.8                             # how far foundations reach below the ground
BUDGETS = {"citadel_wall": (600, 1400), "citadel_tower": (1200, 2200), "citadel_gatehouse": (1800, 3200),
           "citadel_keep": (4000, 6500), "bridge_span": (1800, 3200)}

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


def shrink(ring, d):
    """Moves a polygon's sides in by d."""
    n = len(ring)
    area = sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))
    s = 1 if area > 0 else -1
    edges = []
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        size = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / size * s, (bx - ax) / size * s
        edges.append((nx, ny, nx * ax + ny * ay + d))
    out = []
    for i in range(n):
        a, b = edges[i - 1], edges[i]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-6:
            out.append((ring[i][0] + a[0] * d, ring[i][1] + a[1] * d))
        else:
            out.append(((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det))
    return out


class Frame:
    """A wall to build on: x to the right along it, y up, d out of it."""

    def __init__(self, x, y, z, turn=0.0):
        self.o = Vector((x, y, z))
        self.out = Vector((math.sin(turn), 0, math.cos(turn)))
        self.right = Vector((math.cos(turn), 0, -math.sin(turn)))

    def __call__(self, x, y, d=0.0):
        return self.o + self.right * x + Vector((0, y, 0)) + self.out * d


class Shape:
    """A few faces that belong together. Closed shapes find their own outside; hidden faces
    help with that and are then left out."""

    def __init__(self, soft=32, fixed=False):
        self.v, self.f, self.soft, self.fixed = [], [], soft, fixed

    def face(self, idx, mat, uv=None, hidden=False):
        self.f.append((list(idx), mat, uv, hidden or mat is None))

    def poly(self, pts, mat, uv=None):
        k = len(self.v)
        self.v += [Vector(p) for p in pts]
        self.face(range(k, k + len(pts)), mat, uv)

    def loft(self, rings, mats, caps=(None, None), side_mats=None, uvs=None):
        """Skins a stack of matching rings. `mats` names one material per storey, or one for
        all; `side_mats` overrides it per side (None hides that side)."""
        k, n = len(self.v), len(rings[0])
        for ring in rings:
            self.v += [Vector(p) for p in ring]
        for j in range(len(rings) - 1):
            for i in range(n):
                q = (i + 1) % n
                a, b = k + j * n, k + (j + 1) * n
                mat = side_mats[i] if side_mats else mats if isinstance(mats, (str, type(None))) else mats[j]
                self.face((a + i, a + q, b + q, b + i), mat, uvs(j, i) if uvs else None)
        self.face(range(k + n - 1, k - 1, -1), caps[0])
        self.face(range(k + (len(rings) - 1) * n, k + len(rings) * n), caps[1])
        return self


class Part:
    """One exported mesh object."""

    def __init__(self, name):
        self.name, self.tris = name, []   # (points, normals, uvs, material)

    def add(self, s):
        faces = [(idx, mat, uv, hidden, newell([s.v[i] for i in idx])) for idx, mat, uv, hidden in s.f]
        if not s.fixed:
            mid = sum(s.v, Vector((0, 0, 0))) / len(s.v)
            if sum((sum((s.v[i] for i in idx), Vector((0, 0, 0))) / len(idx) - mid).dot(n) for idx, _, _, _, n in faces) < 0:
                faces = [(idx[::-1], mat, uv[::-1] if uv else None, hidden, -n) for idx, mat, uv, hidden, n in faces]
        faces = [f for f in faces if f[4].length > 1e-7]
        near = {}
        for f in faces:
            for i in f[0]:
                near.setdefault(i, []).append(f[4])
        limit = math.cos(math.radians(s.soft))
        for idx, mat, uv, hidden, area in faces:
            if hidden:
                continue
            n = area.normalized()
            pts = [s.v[i] for i in idx]
            normals = []
            for i in idx:
                total = sum((m for m in near[i] if m.normalized().dot(n) > limit), Vector((0, 0, 0)))
                normals.append(total.normalized() if total.length > 1e-9 else n)
            uv = uv or self.project(pts, n)
            for t in [(0, 1, 2)] if len(pts) == 3 else tessellate_polygon([pts]):
                tri = list(t)
                size = (pts[tri[1]] - pts[tri[0]]).cross(pts[tri[2]] - pts[tri[0]])
                if size.length < 1e-7:
                    continue
                if size.dot(n) < 0:
                    tri.reverse()
                self.tris.append(([pts[i] for i in tri], [normals[i] for i in tri], [uv[i] for i in tri], mat))

    @staticmethod
    def project(pts, n):
        """Lays the stone flat on the face, courses level and upright."""
        if abs(n.y) > 0.95:
            return [(p.x * DENSITY, -p.z * DENSITY) for p in pts]
        right = Vector((n.z, 0, -n.x)).normalized()
        up = n.cross(right)
        return [(p.dot(right) * DENSITY, p.dot(up) * DENSITY) for p in pts]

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

def extrude(part, outline, place, d0, d1, mats, cap=None, caps=(True, True), soft=32):
    """Carries an outline through d. `mats` names one material per side, or one for all."""
    n = len(outline)
    s = Shape(soft)
    rings = [[place(a, b, d) for a, b in outline] for d in (d0, d1)]
    along = [0.0]
    for i in range(n):
        along.append(along[-1] + math.dist(outline[i], outline[(i + 1) % n]))

    def uvs(_, i):                        # v always climbs, so slates point down the roof
        way = 1 if rings[0][(i + 1) % n].y >= rings[0][i].y else -1
        a, b = along[i] * way * DENSITY, along[i + 1] * way * DENSITY
        return [(d0 * DENSITY, a), (d0 * DENSITY, b), (d1 * DENSITY, b), (d1 * DENSITY, a)]
    sides = [mats] * n if isinstance(mats, str) else mats
    s.loft(rings, None, (cap if caps[0] else None, cap if caps[1] else None), sides, uvs)
    part.add(s)


def across(x, y, d):
    """Outline in x and y, carried through z."""
    return Vector((x, y, d))


def along_x(z, y, d):
    """Outline in z and y, carried through x."""
    return Vector((d, y, z))


def lathe(part, cx, cz, sides, profile, mats, cap=None, soft=32, foot=None):
    """Turns (apothem, height) pairs about an upright axis, a flat side facing +z."""
    s = Shape(soft)
    k = 1 / math.cos(math.pi / sides)
    turn = math.pi / sides
    rings = [[Vector((cx + math.sin(turn + i * math.tau / sides) * a * k, y, cz + math.cos(turn + i * math.tau / sides) * a * k))
              for i in range(sides)] for a, y in profile]
    along = [0.0]
    for p, q in zip(profile, profile[1:]):
        along.append(along[-1] + math.dist(p, q))
    wide = max(a for a, _ in profile) * 2 * math.tan(math.pi / sides)

    def uvs(j, i):
        out = []
        for jj, ii in ((j, 0), (j, 1), (j + 1, 1), (j + 1, 0)):
            half = profile[jj][0] * math.tan(math.pi / sides)
            out.append(((i * wide + (half if ii else -half)) * DENSITY, along[jj] * DENSITY))
        return out
    s.loft(rings, mats, (foot, cap), None, uvs)
    part.add(s)


def rect(x0, x1, z0, z1, y, grow=0.0):
    return [Vector((x0 - grow, y, z1 + grow)), Vector((x1 + grow, y, z1 + grow)),
            Vector((x1 + grow, y, z0 - grow)), Vector((x0 - grow, y, z0 - grow))]


def block(part, x0, x1, y0, y1, z0, z1, mat, bevel=0.06, foot=False):
    """A stone with its top edges worn off."""
    rings = [rect(x0, x1, z0, z1, y0), rect(x0, x1, z0, z1, y1 - bevel)] + ([rect(x0, x1, z0, z1, y1, -bevel)] if bevel else [])
    part.add(Shape().loft(rings, mat, (mat if foot else None, mat)))


def merlon(part, cx, cz, y, w, depth, h, turn=0.0, lip=0.05):
    f = Frame(cx, 0, cz, turn)

    def ring(at, grow):
        a, b = w / 2 + grow, depth / 2 + grow
        return [f(-a, at, b), f(a, at, b), f(a, at, -b), f(-a, at, -b)]
    top = y + h
    rings = [ring(y, 0), ring(top - 0.22, 0), ring(top - 0.20, lip), ring(top, -min(w, depth) * 0.18)]
    if not lip:
        del rings[2]
    part.add(Shape().loft(rings, [BRICK, TRIM, TRIM], (None, TRIM)))


def plate(part, f, outline, d0, d1, mat, bevel=0.05, soft=20):
    """A flat stone set on a wall, its front edges bevelled."""
    part.add(Shape(soft).loft([[f(x, y, d0) for x, y in outline], [f(x, y, d1) for x, y in shrink(outline, bevel)]],
                              mat, (None, mat)))


def corbel(part, f, x, y, w, h, reach, mat=TRIM):
    """A bracket: its top at y, reaching out from the wall."""
    outline = [(-0.02, 0), (-0.02, -h), (reach, -h * 0.35), (reach, 0)]
    extrude(part, outline, lambda u, v, d: f(x + d, y + v, u), -w / 2, w / 2, [None, mat, mat, None], mat)


def tube(part, path, radii, sides, mat, soft=80):
    path = [Vector(p) for p in path]
    side, rings = None, []
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if side is None:
            side = t.cross(Vector((0, 0, 1)) if abs(t.z) < 0.8 else Vector((1, 0, 0)))
        side = (side - t * side.dot(t)).normalized()
        up = side.cross(t)
        rings.append([p + (side * math.cos(k * math.tau / sides) + up * math.sin(k * math.tau / sides)) * radii[i]
                      for k in range(sides)])
    part.add(Shape(soft).loft(rings, mat, (mat, mat)))


# --- Arches -------------------------------------------------------------------

def pointed(hw, spring, apex, n):
    """Half of a two-centred arch, from the right springing to the apex."""
    rise = apex - spring
    r = (rise * rise + hw * hw) / (2 * hw)
    top = math.atan2(rise, r - hw)
    if r < hw:
        top = math.pi - math.atan2(rise, hw - r)
    return [(hw - r + r * math.cos(top * k / n), spring + r * math.sin(top * k / n)) for k in range(n + 1)]


def tudor(hw, spring, r, end, apex, n):
    """Half of a four-centred arch: tight shoulders, then a long easy rise to the point."""
    turn = math.radians(end)
    pts = [(hw - r + r * math.cos(turn * k / 12), spring + r * math.sin(turn * k / 12)) for k in range(13)]
    x, y = pts[-1]
    pull = (x * 0.5, y + x * 0.5 * math.cos(turn) / math.sin(turn))
    for k in range(1, 13):
        t = k / 12
        pts.append(tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in zip((x, y), pull, (0, apex))))
    return resample(pts, n)


def resample(pts, n):
    along = [0.0]
    for p, q in zip(pts, pts[1:]):
        along.append(along[-1] + math.dist(p, q))
    out, j = [], 0
    for k in range(n + 1):
        s = along[-1] * k / n
        while j < len(pts) - 2 and along[j + 1] < s:
            j += 1
        t = (s - along[j]) / (along[j + 1] - along[j])
        out.append(tuple(lerp(a, b, t) for a, b in zip(pts[j], pts[j + 1])))
    return out


def mirror(half):
    """The whole arch, right springing over to the left one."""
    return half + [(-x, y) for x, y in half[-2::-1]]


def voussoirs(part, f, path, long, short, proud, mat=TRIM, key=None, d0=-0.02, bevel=0.045):
    """Wedge stones round an arch. The two at the point become a keystone reaching `key` out."""
    n = len(path) - 1
    norms = []
    for i in range(n + 1):
        (ax, ay), (bx, by) = path[max(i - 1, 0)], path[min(i + 1, n)]
        size = math.hypot(bx - ax, by - ay)
        norms.append(((by - ay) / size, -(bx - ax) / size))
    mid = n // 2 if key and n % 2 == 0 else None
    for i in range(n):
        if mid is not None and i in (mid - 1, mid):
            continue
        reach = long if (min(i, n - 1 - i)) % 2 == 0 else short
        (ax, ay), (bx, by), (nx, ny), (mx, my) = path[i], path[i + 1], norms[i], norms[i + 1]
        plate(part, f, [(ax, ay), (ax + nx * reach, ay + ny * reach), (bx + mx * reach, by + my * reach), (bx, by)],
              d0, proud, mat, bevel)
    if mid is not None:
        (ax, ay), (tx, ty), (bx, by) = path[mid - 1:mid + 2]
        nx, ny = norms[mid - 1]
        top = ty + key
        spread = ax + nx * key * 0.8
        plate(part, f, [(ax, ay), (spread, top), (tx, top + key * 0.18), (-spread + 2 * tx, top), (bx, by), (tx, ty)],
              d0, proud * 1.7, mat, bevel * 1.2)


def lancet(body, glow, f, w, h, border=0.16, depth=0.16, n=2, pane=AMBER, sill=True, bars=1, point=0.95, mullion=True,
           flush=False):
    """A Gothic window whose sill is at f's origin: a moulded stone frame standing out of the
    wall, the lit pane at the back of it, iron bars across. A flush one has its pane level with
    the frame's edge, for windows only seen from far below."""
    hw, rise = w / 2, w * point
    spring = h - rise

    def path(grow):
        half = pointed(hw + grow, spring, h + grow * 1.3, n)
        return [(hw + grow, 0)] + mirror(half) + [(-hw - grow, 0)]
    out, ridge, inner = path(border), path(border * 0.42), path(0)
    s = Shape(48, fixed=True)
    k = len(out)
    back = 0.0
    if flush:
        inner = [(x, max(y, 0.02)) for x, y in ridge]
        back, sill, hw = depth - 0.012, False, hw + border * 0.42
    s.v = [f(x, y, 0) for x, y in out] + [f(x, y, depth) for x, y in ridge] + [f(x, y, 0.01) for x, y in inner]
    for i in range(k - 1):
        s.face((k + i, i, i + 1, k + i + 1), TRIM)
        if not flush:
            s.face((2 * k + i, k + i, k + i + 1, 2 * k + i + 1), TRIM)
    if flush:
        s.poly([f(-out[0][0], -border, 0), f(out[0][0], -border, 0), f(ridge[0][0], 0, depth), f(-ridge[0][0], 0, depth)], TRIM)
        s.poly([f(out[0][0], -border, 0), f(out[0][0], 0, 0), f(ridge[0][0], 0, depth)], TRIM)
        s.poly([f(-out[0][0], 0, 0), f(-out[0][0], -border, 0), f(-ridge[0][0], 0, depth)], TRIM)
    body.add(s)
    if pane:
        s = Shape(fixed=True)
        s.poly([f(x, y, back + 0.02) for x, y in inner], pane, [(x / hw / 2 + 0.5, y / inner[k // 2][1]) for x, y in inner])
        glow.add(s)
    bar = min(0.045, w * 0.06)
    s = Shape(10, fixed=True)
    if mullion:
        s.poly([f(-bar, 0, back + 0.05), f(bar, 0, back + 0.05), f(bar, h - bar, back + 0.05), f(-bar, h - bar, back + 0.05)], IRON)
    for b in range(bars):
        y = spring * (b + 1) / (bars + (0 if bars == 1 else 0.4)) if bars > 1 else spring * 0.98
        s.poly([f(-hw, y - bar, back + 0.045), f(hw, y - bar, back + 0.045), f(hw, y + bar, back + 0.045), f(-hw, y + bar, back + 0.045)], IRON)
    if s.f:
        body.add(s)
    if sill:
        a, t = hw + border * 1.25, border * 0.9
        extrude(body, [(-0.02, -t * 1.5), (depth * 1.4, -t * 0.4), (-0.02, 0.05)], lambda u, v, d: f(d, v, u), -a, a,
                [TRIM, TRIM, None], TRIM)


def rose(body, glow, f, r, border=0.28, depth=0.28, n=16, spokes=8):
    """A round window with stone tracery; f's origin is its centre."""
    def ring(q, d, count=n):
        return [f(math.cos(i * math.tau / count) * q, math.sin(i * math.tau / count) * q, d) for i in range(count)]
    s = Shape(48, fixed=True)
    s.v = ring(r + border, 0) + ring(r + border * 0.42, depth) + ring(r, 0.01)
    for i in range(n):
        q = (i + 1) % n
        s.face((n + i, i, q, n + q), TRIM)
        s.face((2 * n + i, n + i, n + q, 2 * n + q), TRIM)
    body.add(s)
    s = Shape(fixed=True)
    s.poly(ring(r, 0.02), AMBER, [(0.5 + 0.5 * math.cos(i * math.tau / n), 0.5 + 0.5 * math.sin(i * math.tau / n)) for i in range(n)])
    glow.add(s)
    s = Shape(10, fixed=True)
    b = 0.05
    for i in range(spokes):
        a = (i + 0.5) * math.tau / spokes
        c, t = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
        p = [c * r * 0.36, c * r]
        s.poly([f(*(p[0] - t * b), 0.08), f(*(p[1] - t * b), 0.08), f(*(p[1] + t * b), 0.08), f(*(p[0] + t * b), 0.08)], TRIM)
    k = len(s.v)
    s.v += ring(r * 0.44, 0.03, spokes) + ring(r * 0.36, 0.16, spokes) + ring(r * 0.27, 0.03, spokes)
    for i in range(spokes):
        q = (i + 1) % spokes
        s.face((k + spokes + i, k + i, k + q, k + spokes + q), TRIM)
        s.face((k + 2 * spokes + i, k + spokes + i, k + spokes + q, k + 2 * spokes + q), TRIM)
    body.add(s)


# --- Ornaments ----------------------------------------------------------------

def quoin(part, corner, a, b, la, lb, y0, y1, proud=0.06, mat=TRIM):
    """A dressed stone wrapped round a wall's corner. a and b run away from it along the walls."""
    a, b, corner = Vector((a[0], 0, a[1])).normalized(), Vector((b[0], 0, b[1])).normalized(), Vector((corner[0], 0, corner[1]))
    na = -(b - a * a.dot(b)).normalized()
    nb = -(a - b * a.dot(b)).normalized()
    tip = corner + (na + nb) * (proud / (1 + na.dot(nb)))
    inside = corner + (a + b) * 0.05
    plan = [corner + a * la - na * 0.02, corner + a * (la - 0.04) + na * proud, tip,
            corner + b * (lb - 0.04) + nb * proud, corner + b * lb - nb * 0.02, inside]
    part.add(Shape(20).loft([[p + Vector((0, y, 0)) for p in plan] for y in (y0, y1)], None, (mat, mat),
                            [mat, mat, mat, mat, None, None]))


def octagon_quoins(part, cx, cz, a, spans, long=0.62, short=0.38, sides=8, corners=None):
    r = a / math.cos(math.pi / sides)
    pts = [(cx + math.sin(math.pi / sides + i * math.tau / sides) * r, cz + math.cos(math.pi / sides + i * math.tau / sides) * r)
           for i in range(sides)]
    for i in corners if corners is not None else range(sides):
        p, q, s = pts[i], pts[i - 1], pts[(i + 1) % sides]
        for k, (y0, y1) in enumerate(spans):
            la, lb = (long, short) if (k + i) % 2 else (short, long)
            quoin(part, p, (q[0] - p[0], q[1] - p[1]), (s[0] - p[0], s[1] - p[1]), la, lb, y0, y1)


def finial(part, cx, cz, y, h, r, mat=GOLD):
    """A turned spike with a ball."""
    lathe(part, cx, cz, 5, [(r * 0.4, y), (r, y + h * 0.26), (r * 0.85, y + h * 0.40), (r * 0.25, y + h * 0.50), (0.008, y + h)], mat, soft=70)


def crescent(part, cx, cz, y, r, thick, turn=0.0):
    """A moon standing on its back, horns up; y is its lowest point."""
    f = Frame(cx, y + r, cz, turn)
    a0, n = math.radians(38), 7
    outer = [(math.cos(lerp(a0, -math.pi - a0, k / n)) * r, math.sin(lerp(a0, -math.pi - a0, k / n)) * r) for k in range(n + 1)]
    lift, q = r * 0.42, math.dist(outer[0], (0, r * 0.42))
    b0 = math.atan2(outer[0][1] - lift, outer[0][0])
    inner = [(math.cos(lerp(-math.pi - b0, b0, k / 5)) * q, lift + math.sin(lerp(-math.pi - b0, b0, k / 5)) * q) for k in range(1, 5)]
    extrude(part, outer + inner, lambda u, v, d: f(u, v, d), -thick / 2, thick / 2, GOLD, GOLD)


def spire(part, cx, cz, sides, e, y0, y1, courses=5, lip=0.09, tip=0.06, flare=0.30, hips=False, gold=0.9, ball=0.17):
    """A bell-cast roof: wide eaves, then steep, in overlapping courses of slate."""
    def at(t):
        return e * ((1 - flare) * (1 - t) + flare * (1 - t) ** 5) + tip * t, lerp(y0, y1, t)
    steps = [at((k / courses) ** 1.25) for k in range(courses + 1)]
    profile = [(e - 0.25, y0 + 0.06), (e, y0)]
    for k in range(1, courses + 1):
        a, y = steps[k]
        profile.append((a, y))
        if k < courses:
            profile.append((a + lip * (1 - k / courses * 0.55), y - 0.03))
    lathe(part, cx, cz, sides, profile, [TRIM] + [SLATE] * (len(profile) - 2), SLATE)
    if hips:
        k = 1 / math.cos(math.pi / sides)
        for i in range(sides):
            g = math.pi / sides + i * math.tau / sides
            c, t = Vector((math.sin(g), 0, math.cos(g))), Vector((math.cos(g), 0, -math.sin(g)))
            s = Shape(20, fixed=True)
            marks = [steps[0], steps[1], steps[courses // 2 + 1], steps[-1]]
            for (a0, h0), (a1, h1) in zip(marks, marks[1:]):
                w0, w1 = 0.10 * a0 / e + 0.035, 0.10 * a1 / e + 0.035
                base = Vector((cx, 0, cz))
                p = [base + c * (a0 * k + 0.12) + Vector((0, h0 + 0.10, 0)), base + c * (a1 * k + 0.07) + Vector((0, h1 + 0.10, 0))]
                l = [base + c * (a0 * k - 0.10) - t * w0 + Vector((0, h0, 0)), base + c * (a1 * k - 0.06) - t * w1 + Vector((0, h1, 0))]
                r = [base + c * (a0 * k - 0.10) + t * w0 + Vector((0, h0, 0)), base + c * (a1 * k - 0.06) + t * w1 + Vector((0, h1, 0))]
                s.poly([l[0], p[0], p[1], l[1]], TRIM)
                s.poly([p[0], r[0], r[1], p[1]], TRIM)
            part.add(s)
    if gold:
        finial(part, cx, cz, y1 - 0.06, gold + 0.06, ball)


def side_frame(cx, cz, a, i, y, sides=8):
    """The frame of a tower's i-th flat side; side 0 faces +z, then counter-clockwise from above."""
    g = i * math.tau / sides
    return Frame(cx + math.sin(g) * a, y, cz + math.cos(g) * a, g)


def turret(body, glow, cx, cz, a, g, e, y0, y1, y2, yt, plinth=None, strings=(), slits=(), belfry=None, corbels=2,
           corbel_h=0.6, courses=4, hips=False, gold=0.8, ball=0.17, flare=0.30, sides=8, lip=0.09, flush=False):
    """An octagonal tower: shaft of apothem a, a corbelled gallery g wide from y1 to y2, a
    spire to yt. slits: (y, w, h, sides); belfry: (w, h, sides)."""
    if plinth:
        prof = [(plinth, y0), (plinth - 0.05, 0.30), (a, 0.84)]
        mats = [ROCK, TRIM, BRICK]
    else:
        prof, mats = [(a, y0)], [BRICK]
    for y in strings:
        prof += [(a, y - 0.10), (a + 0.14, y + 0.04), (a, y + 0.22)]
        mats += [TRIM, TRIM, BRICK]
    prof += [(a, y1), (g + 0.08, y1), (g, y1 + 0.24), (g + 0.03, y2 + 0.05)]
    mats += [TRIM, TRIM, BRICK]
    lathe(body, cx, cz, sides, prof, mats)
    half = a * math.tan(math.pi / sides)
    for i in range(sides):
        f = side_frame(cx, cz, a, i, 0, sides)
        for k in range(corbels):
            corbel(body, f, (k + 0.5) / corbels * 2 * half - half, y1 + 0.01, half * 0.8 / corbels, corbel_h, g - a + 0.02)
    for y, w, h, which in slits:
        for i in which:
            lancet(body, glow, side_frame(cx, cz, a, i, y, sides), w, h, border=0.13, depth=0.13, flush=flush and y > 3)
    if belfry:
        w, h, which = belfry
        for i in which:
            lancet(body, glow, side_frame(cx, cz, g, i, y1 + 0.42, sides), w, h, border=0.13, depth=0.15, flush=flush)
    spire(body, cx, cz, sides, e, y2, yt, courses, hips=hips, gold=gold, ball=ball, flare=flare, lip=lip)


def pinnacle(part, cx, cz, y, w, h, gold=False):
    lathe(part, cx, cz, 4, [(w, y), (w, y + h * 0.44), (w * 1.35, y + h * 0.48), (0.02, y + h * (0.9 if gold else 1))], [BRICK, TRIM, TRIM])
    if gold:
        finial(part, cx, cz, y + h * 0.86, h * 0.16, w * 0.3)


def lantern(body, glow, cx, cz, y, s=0.26, h=0.62, turn=0.0):
    """An iron cage round four lit panes. y is the bottom of the cage."""
    f = Frame(cx, y, cz, turn)

    def ring(r, v):
        return [f(-r, v, r), f(r, v, r), f(r, v, -r), f(-r, v, -r)]
    body.add(Shape().loft([ring(s * 0.45, -s * 0.42), ring(s * 1.15, 0.05)], IRON, (IRON, IRON)))
    for sx, sz in ((1, 1), (1, -1), (-1, -1), (-1, 1)):
        b = s * 0.16
        foot = [(sx * s - sx * b, sz * s), (sx * s, sz * s), (sx * s, sz * s - sz * b)]
        body.add(Shape().loft([[f(p, v, q) for p, q in foot] for v in (0.04, h)], IRON))
    body.add(Shape().loft([ring(s * 1.3, h - 0.02), ring(s * 0.62, h + s * 0.55), ring(s * 0.16, h + s * 1.25)], IRON, (IRON, None)))
    lathe(body, cx, cz, 4, [(s * 0.10, y + h + s * 1.2), (s * 0.24, y + h + s * 1.42), (0.01, y + h + s * 1.75)], GOLD)
    g = Shape(fixed=True)
    r = s * 0.86
    for i in range(4):
        q = Frame(cx, y, cz, turn + i * math.pi / 2)
        g.poly([q(-r, 0.04, r), q(r, 0.04, r), q(r, h, r), q(-r, h, r)], AMBER, [(0, 0), (1, 0), (1, 1), (0, 1)])
    glow.add(g)


def wall_lantern(body, glow, f, x, y, reach=0.5, s=0.2, h=0.5):
    """A lantern hanging from an iron bracket."""
    tube(body, [f(x, y - 0.1, 0), f(x, y + 0.18, reach * 0.55), f(x, y + 0.04, reach)], [0.05, 0.045, 0.03], 3, IRON)
    plate(body, f, [(x - 0.09, y - 0.28), (x + 0.09, y - 0.28), (x + 0.09, y + 0.16), (x - 0.09, y + 0.16)], -0.02, 0.06, IRON, 0.02)
    at = f(x, y, reach)
    lantern(body, glow, at.x, at.z, y - h - s * 1.5, s, h, math.atan2(f.out.x, f.out.z))


def accents(part, f, spots, rng, mat=BRICK):
    """Single stones standing a little proud, so a big wall does not look sawn."""
    for x, y in spots:
        w, h = rng.uniform(0.45, 0.8), rng.uniform(0.26, 0.36)
        plate(part, f, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)], -0.02, rng.uniform(0.045, 0.08), mat, 0.035)


def slates(x0, y0, x1, y1, courses, lip=0.10, thick=0.22):
    """The outline of one roof slope from its eaves (x0, y0) to its ridge, in courses.
    Returns the outside points only."""
    out = [(x0, y0 - thick), (x0, y0)]
    size = math.hypot(x1 - x0, y1 - y0)
    nx, ny = (y1 - y0) / size, abs(x1 - x0) / size
    nx = nx if x0 > x1 else -nx
    for k in range(1, courses):
        t = k / courses
        x, y = lerp(x0, x1, t), lerp(y0, y1, t)
        out += [(x - nx * lip * 0.2, y - ny * lip * 0.2), (x + nx * lip, y + ny * lip)]
    return out + [(x1, y1)]


def gable_roof(part, place, half, eave, ridge, d0, d1, courses=5, cap=TRIM, thick=0.22):
    """Both slopes of a roof whose ridge runs along d."""
    right = slates(half, eave, 0, ridge, courses, thick=thick)
    left = [(-x, y) for x, y in right[-2::-1]]
    outline = right + left + [(-half + 0.35, eave - thick), (0, ridge - thick * 2.2), (half - 0.35, eave - thick)]
    n = len(right)
    mats = [TRIM] + [SLATE] * (2 * n - 4) + [TRIM] + [TRIM] * 4
    extrude(part, outline, place, d0, d1, mats[:len(outline)], cap)
    extrude(part, [(0.16, ridge - 0.10), (0.10, ridge + 0.14), (-0.10, ridge + 0.14), (-0.16, ridge - 0.10)], place, d0, d1,
            [TRIM, TRIM, TRIM, None], TRIM)


# --- The five pieces ----------------------------------------------------------

# The curtain wall's section, in z and y: outside face, parapet, wall-walk, courtyard face.
WALL = [((1.36, GROUND), ROCK), ((1.30, 0.30), TRIM), ((1.06, 0.64), TRIM), ((1.0, 0.70), BRICK), ((1.0, 3.98), TRIM),
        ((1.11, 4.05), TRIM), ((1.11, 4.22), TRIM), ((1.0, 4.30), BRICK), ((1.0, 5.0), TRIM), ((1.36, 5.0), TRIM),
        ((1.36, 5.18), TRIM), ((1.28, 5.28), BRICK), ((1.28, 5.72), TRIM), ((0.78, 5.72), BRICK), ((0.78, 4.78), TRIM),
        ((-1.08, 4.78), TRIM), ((-1.08, 5.08), TRIM), ((-1.34, 5.08), TRIM), ((-1.34, 4.84), TRIM), ((-1.10, 4.64), BRICK),
        ((-1.10, 0.70), TRIM), ((-1.32, 0.30), ROCK), ((-1.40, GROUND), None)]


def curtain(part, x0, x1, caps=(True, True), corbels=()):
    extrude(part, [p for p, _ in WALL], along_x, x0, x1, [m for _, m in WALL], BRICK, caps)
    f = Frame(0, 0, 1.0)
    for x in corbels:
        corbel(part, f, x, 5.01, 0.34, 0.52, 0.30)


def curtain_merlon(part, x):
    merlon(part, x, 1.03, 5.72, 1.16, 0.50, 0.78)


def build_wall(body, glow):
    rng = random.Random(7)
    curtain(body, -8, 8, corbels=[-7 + k for k in range(15)])
    for k in range(8):
        curtain_merlon(body, -7 + 2 * k)
    out, back = Frame(0, 0, 1.0), Frame(0, 0, -1.10, math.pi)
    piers = (-6, -2, 2, 6)
    for x in piers:
        extrude(body, [(0.9, GROUND), (1.4, GROUND), (1.4, 1.55), (1.22, 1.95), (1.22, 3.15), (0.9, 3.85)],
                lambda z, y, d, x=x: Vector((x + d, y, z)), -0.58, 0.58, [None, BRICK, TRIM, BRICK, TRIM, None], BRICK)
        plate(body, Frame(x, 0, 1.22), [(-0.42, 2.72), (0.42, 2.72), (0.42, 3.0), (-0.42, 3.0)], -0.02, 0.07, TRIM, 0.03)
        extrude(body, [(-1.0, GROUND), (-1.4, GROUND), (-1.4, 3.3), (-1.0, 4.0)],
                lambda z, y, d, x=x: Vector((x + d, y, z)), -0.42, 0.42, [None, BRICK, TRIM, None], BRICK)
    for x in (-4, 0, 4):
        f = Frame(x, 1.75, 1.0)
        lancet(body, body, f, 0.30, 1.55, border=0.20, depth=0.15, pane=IRON, bars=0, mullion=False)
        voussoirs(body, Frame(x, 0, 1.0), mirror(pointed(1.15, 2.1, 3.7, 4)), 0.34, 0.24, 0.10, key=0.24)
        for s in (-1, 1):
            block(body, x + s * 1.32 - 0.22, x + s * 1.32 + 0.22, 0.5, 2.1, 0.9, 1.10, TRIM, 0.04)
        voussoirs(body, Frame(x, 0, -1.10, math.pi), mirror(pointed(1.45, 2.0, 3.85, 4)), 0.36, 0.26, 0.10, key=0.26)
    accents(body, out, [(-7.7, 1.4), (-7.4, 3.2), (-3.4, 1.2), (0.7, 3.35), (4.9, 1.3), (6.9, 2.3), (7.0, 3.4), (-1.3, 3.4), (3.0, 4.45),
                        (-5.4, 4.45)], rng)
    accents(body, back, [(-7.6, 1.6), (-4.4, 1.2), (-0.5, 1.7), (3.6, 1.5), (6.9, 2.6), (0.4, 3.0), (-3.6, 2.7)], rng)


def build_tower(body, glow):
    a, e = 2.72, 3.29
    turret(body, glow, 0, 0, a, 3.12, e, GROUND, 6.05, 8.05, 11.72, plinth=3.38, strings=(3.05,),
           slits=((1.35, 0.42, 1.35, (0, 2, 4, 6)), (3.75, 0.50, 1.55, (1, 3, 5, 7))), belfry=(0.86, 1.42, range(8)), corbels=2,
           courses=6, hips=True, gold=0.78, ball=0.2, flare=0.36, corbel_h=0.72)
    octagon_quoins(body, 0, 0, a, [(1.0, 1.52), (1.92, 2.44), (3.55, 4.07), (4.47, 4.99)])
    # Lit dormers half way up the slates.
    for i in (0, 2, 4, 6):
        dormer(body, glow, side_frame(0, 0, 1.62, i, 9.02), 0.62, 1.05)


def dormer(body, glow, f, w, h, back=0.9):
    """A little gabled window standing out of a roof; f's origin is its sill."""
    hw = w / 2 + 0.14
    extrude(body, [(-hw, -0.25), (hw, -0.25), (hw, h * 0.62), (0, h + 0.12), (-hw, h * 0.62)], f, -back, 0, [None, TRIM, None, None, TRIM],
            TRIM, (False, True))
    lancet(body, glow, f, w, h * 0.86, border=0.08, depth=0.08, n=1, sill=False, mullion=True)
    e = hw + 0.13
    extrude(body, [(e, h * 0.52), (0, h + 0.30), (-e, h * 0.52), (-hw + 0.02, h * 0.55), (0, h + 0.08), (hw - 0.02, h * 0.55)], f, -back, 0.14,
            [SLATE, SLATE, TRIM, TRIM, TRIM, TRIM], TRIM)


GATE = dict(hw=3.0, spring=4.2, apex=6.65)


def build_gatehouse(body, glow):
    rng = random.Random(21)
    zf, zb, half = 1.75, -2.0, 4.05
    arch = mirror(tudor(GATE["hw"], GATE["spring"], 1.6, 60, GATE["apex"], 6))
    top = 8.05
    # The gate block, its passage cut right through.
    outline = [(half, GROUND), (half, top), (-half, top), (-half, GROUND), (-3.0, GROUND)] + arch[::-1] + [(3.0, GROUND)]
    mats = [BRICK, None, BRICK, None] + [BRICK] * (len(arch) + 1) + [None]
    extrude(body, outline, across, zb, zf, mats, BRICK)
    block(body, -2.98, 2.98, GROUND, 0.04, -2.72, 2.72, TRIM, 0.03)
    front, rear = Frame(0, 0, zf), Frame(0, 0, zb, math.pi)
    for f in (front, rear):
        voussoirs(body, f, arch, 0.72, 0.52, 0.17, key=0.62, bevel=0.06)
        for s in (-1, 1):
            for k in range(4):
                y, w = 0.62 + k * 0.895, 0.74 if k % 2 else 0.52
                plate(body, f, [(s * 3.0, y), (s * (3.0 + w), y), (s * (3.0 + w), y + 0.895), (s * 3.0, y + 0.895)], -0.02, 0.17, TRIM, 0.06)
            extrude(body, [(-0.05, GROUND), (0.42, GROUND), (0.38, 0.30), (0.18, 0.62), (-0.05, 0.62)],
                    lambda u, v, d, f=f: f(d, v, u), *sorted((s * 3.0, s * half)), [None, ROCK, TRIM, TRIM, None], TRIM)
        at = f(0, GATE["apex"] + 0.12, 0.31)
        crescent(body, at.x, at.z, at.y, 0.24, 0.12, math.atan2(f.out.x, f.out.z))
        # Machicolations carry the fighting deck.
        for k in range(7):
            corbel(body, f, -3.45 + k * 1.15, top + 0.01, 0.46, 0.78, 0.52)
    # Fighting deck, parapets all round it.
    lip = [(4.05, zb, zf, top, 0.0), (4.05, zb, zf, top, 0.56), (4.05, zb, zf, top + 0.22, 0.50),
           (4.05, zb, zf, top + 0.62, 0.50), (4.05, zb, zf, top + 0.62, 0.10), (4.05, zb, zf, top + 0.12, 0.10)]
    body.add(Shape().loft([rect(-x, x, z0, z1, y, g * 0.99) for x, z0, z1, y, g in lip], [TRIM, TRIM, BRICK, TRIM, BRICK], (None, TRIM)))
    for z, turn in ((zf + 0.29, 0), (zb - 0.29, math.pi)):
        for k in range(5):
            merlon(body, -3.5 + k * 1.75, z, top + 0.60, 0.98, 0.42, 0.86, turn, 0)
    for s in (-1, 1):
        merlon(body, s * 4.34, zb + 0.95, top + 0.60, 0.98, 0.42, 0.86, s * math.pi / 2, 0)
    # The winch house behind the parapet, lit from inside.
    w, z0, z1 = 2.55, -1.45, 0.95
    extrude(body, [(z0, top), (z1, top), (z1, 9.35), ((z0 + z1) / 2, 10.45), (z0, 9.35)], along_x, -w, w, [None, BRICK, None, None, BRICK], BRICK)
    mid = (z0 + z1) / 2
    gable_roof(body, lambda x, y, d: Vector((d, y, mid - x)), 1.48, 9.30, 10.62, -w - 0.22, w + 0.22, 3)
    for x in (-1.2, 1.2):
        lancet(body, glow, Frame(x, 8.42, z1), 0.62, 1.05, border=0.12, depth=0.12, n=1, sill=False)
        lancet(body, glow, Frame(x, 8.42, z0, math.pi), 0.62, 1.05, border=0.12, depth=0.12, n=1, sill=False)
    # Raised portcullis: only its teeth show, 5.2 m clear of the road.
    z = 0.75
    curve = sorted(arch)
    for k in range(7):
        x = -2.1 + k * 0.7
        roof = next(lerp(p[1], q[1], (x - p[0]) / (q[0] - p[0])) for p, q in zip(curve, curve[1:]) if p[0] <= x <= q[0])
        lathe(body, x, z, 4, [(0.015, 5.22), (0.085, 5.44), (0.06, roof + 0.1)], IRON, foot=IRON)
    for y, w in ((5.62, 2.4), (6.12, 1.5)):
        extrude(body, [(z - 0.045, y), (z + 0.045, y), (z + 0.045, y + 0.13), (z - 0.045, y + 0.13)], along_x, -w, w, IRON, IRON)
    # Curtain-wall shoulders, so the neighbouring wall pieces run straight in.
    for s in (-1, 1):
        x0, x1 = sorted((s * 3.9, s * 8.0))
        curtain(body, x0, x1, (s < 0, s > 0), corbels=(s * 7.5,))
        curtain_merlon(body, s * 7.0)
        turret(body, glow, s * 5.12, 0.92, 1.38, 1.62, 1.82, GROUND, 6.75, 8.45, 10.72, plinth=1.74, strings=(3.55,),
               slits=((1.5, 0.36, 1.3, (0,)), (4.25, 0.42, 1.55, (0, 1 if s > 0 else 7))),
               belfry=(0.56, 1.12, (0, 1, 7, 3 if s > 0 else 5)), corbels=1, corbel_h=0.55, courses=3, gold=0.78, ball=0.15, flare=0.34,
               flush=True)
        # Stepped buttresses hold up the courtyard side.
        extrude(body, [(-1.05, GROUND), (-2.75, GROUND), (-2.75, 2.2), (-2.45, 2.7), (-2.45, 3.9), (-1.05, 5.0)],
                lambda z, y, d, s=s: Vector((s * 4.25 + d, y, z)), -0.42, 0.42, [None, BRICK, TRIM, BRICK, TRIM, None], BRICK)
        lancet(body, glow, Frame(s * 6.25, 1.7, -1.10, math.pi), 0.62, 1.9, border=0.15, depth=0.14)
        wall_lantern(body, glow, front, s * 3.36, 4.0, 0.62, 0.2, 0.5)
        wall_lantern(body, glow, rear, s * 3.36, 4.0, 0.5, 0.2, 0.5)
    accents(body, front, [(-3.8, 6.35), (2.9, 6.6)], rng)
    accents(body, rear, [(-3.8, 6.35), (2.9, 6.6)], rng)


def flyer(body, s, z):
    """One flying buttress: an outer pier in stages, its pinnacle, and the half arch that
    leaps the aisle to prop the nave."""
    x0, x1 = 10.35, 12.0
    w = 0.62

    def place(x, y, d):
        return Vector((s * x, y, z + d))
    extrude(body, [(x0 - 0.12, GROUND), (x1, GROUND), (x1 - 0.06, 0.35), (x1 - 0.32, 0.75), (x1 - 0.32, 3.3), (x1 - 0.62, 3.95), (x1 - 0.62, 6.3),
                   (x1 - 0.85, 6.9), (x0, 6.9), (x0, 0.75), (x0 - 0.12, 0.4)],
            place, -w, w, [None, ROCK, TRIM, BRICK, TRIM, BRICK, TRIM, TRIM, BRICK, TRIM, ROCK], BRICK)
    pinnacle(body, s * (x0 + 0.42), z, 6.6, 0.44, 4.0)
    # The arch stands on the pier and climbs inwards, steep first, then level.
    turns = [k / 5 * math.pi / 2 for k in range(6)]
    arc = [(x0 + 0.1 - 6.25 * (1 - math.cos(t)), 4.7 + 4.55 * math.sin(t)) for t in turns]
    rib = [(x0 + 0.52 - 6.67 * (1 - math.cos(t)), 4.7 + 4.97 * math.sin(t)) for t in turns]
    extrude(body, rib + [(4.1, 10.55), (x0 + 0.1, 7.35)], place, -0.34, 0.34, [None] * 8, BRICK)
    extrude(body, arc + rib[::-1], place, -0.43, 0.43, [TRIM] * 5 + [None] + [TRIM] * 5 + [None], TRIM)
    extrude(body, [(4.1, 10.50), (x0 + 0.1, 7.30), (x0 + 0.1, 7.54), (4.1, 10.76)], place, -0.45, 0.45, [TRIM, None, TRIM, None], TRIM)
    plate(body, Frame(s * (x1 - 0.32), 0, z, s * math.pi / 2), [(-0.36, 1.2), (0.36, 1.2), (0.36, 2.7), (-0.36, 2.7)], -0.02, 0.09, TRIM)


def vault(body, glow, f):
    """The sanctum door: a slab of black machine under the monks' cloister. Its plates sit
    on a lit disc, so the light shows only in the seams."""
    arch = mirror(pointed(1.62, 2.55, 4.2, 4))
    plate(body, f, [(1.62, 0.3)] + arch + [(-1.62, 0.3)], -0.05, 0.62, TECH, 0.10)
    cy, d = 1.98, 0.625

    def ring(r, n, turn=0.0):
        return [(math.cos(turn + i * math.tau / n) * r, cy + math.sin(turn + i * math.tau / n) * r) for i in range(n)]
    s = Shape(fixed=True)
    s.poly([f(x, y, d) for x, y in ring(1.24, 16)], CIRCUIT, [(x / 2.48 + 0.5, (y - cy) / 2.48 + 0.5) for x, y in ring(1.24, 16)])
    glow.add(s)

    def segments(r0, r1, n, turn, gap, proud):
        for i in range(n):
            a, b = turn + i * math.tau / n, turn + (i + 1) * math.tau / n
            g0, g1 = gap / r0, gap / r1
            pts = [(r0, a + g0), (r1, a + g1), (r1, b - g1), (r0, b - g0)]
            plate(body, f, [(math.cos(q) * r, cy + math.sin(q) * r) for r, q in pts], d - 0.02, d + proud, TECH, 0.03)
    segments(0.76, 1.30, 8, math.pi / 8, 0.028, 0.16)
    segments(0.34, 0.70, 5, 0.3, 0.026, 0.10)
    plate(body, f, ring(0.27, 6), d - 0.02, d + 0.15, TECH, 0.05)
    s = Shape(fixed=True)
    s.poly([f(x, y, d + 0.155) for x, y in ring(0.13, 6)], CIRCUIT, [(0.5 + x * 3, 0.5 + (y - cy) * 3) for x, y in ring(0.13, 6)])

    def trace(pts, w=0.028):              # a line of light laid in the slab's face
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            size = math.hypot(bx - ax, by - ay)
            tx, ty = (bx - ax) / size * w, (by - ay) / size * w
            s.poly([f(ax - tx + ty, ay - ty - tx, d), f(bx + tx + ty, by + ty - tx, d), f(bx + tx - ty, by + ty + tx, d),
                    f(ax - tx - ty, ay - ty + tx, d)], CIRCUIT, [(0, 0), (1, 0), (1, 1), (0, 1)])
    for m in (-1, 1):
        trace([(m * 1.42, 0.45), (m * 1.42, 1.25), (m * 1.22, 1.45)][::1 if m > 0 else -1])
        trace([(m * 1.42, 2.75), (m * 1.20, 2.75)][::1 if m > 0 else -1])
        trace([(m * 0.45, 3.42), (m * 0.45, 3.24)][::1 if m > 0 else -1])
        trace([(m * 0.55, 0.45), (m * 0.55, 0.74)][::1 if m > 0 else -1])
    trace([(0, 3.34), (0, 3.86)])
    glow.add(s)
    for m in (-1, 1):                     # armoured jambs
        plate(body, f, [(m * 1.66, 0.3), (m * 2.02, 0.3), (m * 2.02, 2.7), (m * 1.84, 3.0), (m * 1.66, 2.7)], -0.05, 0.86, TECH, 0.07)


def build_keep(body, glow):
    nave, eave, ridge = 4.2, 11.0, 15.5
    zf, zb = 7.4, -7.0
    # Footings.
    body.add(Shape().loft([rect(-7.75, 7.75, -7.4, 7.7, GROUND, 0.25), rect(-7.75, 7.75, -7.4, 7.7, 0.15, 0.2), rect(-7.75, 7.75, -7.4, 7.7, 0.5, -0.1)],
                          [ROCK, TRIM], (None, TRIM)))
    body.add(Shape().loft([rect(-4.45, 4.45, -9.85, -7.0, GROUND, 0.15), rect(-4.45, 4.45, -9.85, -7.0, 0.08, 0.12), rect(-4.45, 4.45, -9.85, -7.0, 0.3, 0)],
                          [ROCK, TRIM], (None, TRIM)))
    # Nave.
    extrude(body, [(nave, 0.4), (nave, eave), (0, ridge - 0.3), (-nave, eave), (-nave, 0.4)], across, zb, zf, [BRICK, None, None, BRICK, None], BRICK)
    gable_roof(body, across, nave + 0.5, eave - 0.05, ridge, zb + 0.15, zf - 0.15, 6, None)
    for s in (-1, 1):
        extrude(body, [(nave - 0.02, eave - 0.62), (nave + 0.16, eave - 0.5), (nave + 0.24, eave - 0.2), (nave - 0.02, eave - 0.2)],
                lambda x, y, d, s=s: Vector((s * x, y, d)), zb, zf, [TRIM, TRIM, None, None])
    band = [(nave + 0.72, eave - 0.45), (0, ridge + 0.62), (-nave - 0.72, eave - 0.45), (-nave + 0.05, eave - 0.45), (0, ridge - 0.42),
            (nave - 0.05, eave - 0.45)]
    for z in (zf, zb):                    # coped gables
        extrude(body, band, across, z - 0.24, z + 0.24, TRIM, TRIM)
        for s in (-1, 1):                 # crockets climb them
            for t in (0.45, 0.72):
                x, y = lerp(nave + 0.72, 0, t) * s, lerp(eave - 0.45, ridge + 0.62, t)
                lathe(body, x, z, 4, [(0.19, y - 0.14), (0.01, y + 0.46)], TRIM)
        finial(body, 0, z, ridge + 0.5, 1.1, 0.16)
    # Aisles, each under its own lean-to.
    for s in (-1, 1):
        def side(x, y, d, s=s):
            return Vector((s * x, y, d))
        extrude(body, [(4.0, 0.3), (7.35, 0.3), (7.35, 4.7), (4.0, 6.7)], side, -5.7, 5.2, [None, BRICK, None, None], BRICK)
        roof = slates(7.8, 4.62, 4.1, 7.05, 3)
        extrude(body, roof + [(4.1, 6.6)], side, -5.75, 5.25, [TRIM] + [SLATE] * (len(roof) - 2) + [None, TRIM], TRIM)
        extrude(body, [(7.33, 3.98), (7.47, 4.08), (7.47, 4.3), (7.33, 4.4)], side, -5.7, 5.2, [TRIM, TRIM, TRIM, None], TRIM)
        for z in (2.9, -0.4, -3.7):
            flyer(body, s, z)
            f = Frame(s * 7.35, 0, z, s * math.pi / 2)     # aisle pilasters under the arches
            extrude(body, [(-0.05, 0.3), (0.42, 0.3), (0.42, 3.0), (-0.05, 3.7)], lambda d, v, u, f=f: f(u, v, d), -0.4, 0.4,
                    [None, BRICK, TRIM, None], BRICK)
        for z in (1.25, -2.05, 4.25, -4.85):
            lancet(body, glow, Frame(s * 7.35, 1.35, z, s * math.pi / 2), 0.86, 2.25, border=0.17, depth=0.17, flush=z < -4)
        for z in (1.25, -2.05):
            for k in (-0.58, 0.58):
                lancet(body, glow, Frame(s * nave, 7.45, z + k, s * math.pi / 2), 0.70, 2.75, border=0.16, depth=0.18, bars=2, flush=True)
        lancet(body, glow, Frame(s * nave, 7.45, 4.2, s * math.pi / 2), 0.70, 2.75, border=0.16, depth=0.18, bars=2, flush=True)
    # West front, and a quieter back gable.
    for x, y, h in ((-1.45, 6.55, 2.75), (0, 6.55, 3.35), (1.45, 6.55, 2.75)):
        lancet(body, glow, Frame(x, y, zf), 0.92, h, border=0.2, depth=0.24, n=3, bars=2)
        lancet(body, glow, Frame(-x, y + 0.55, zb, math.pi), 0.8, h, border=0.17, depth=0.2, n=2, bars=2, flush=True)
    rose(body, glow, Frame(0, 11.9, zf), 1.42, n=14)
    rose(body, glow, Frame(0, 12.1, zb, math.pi), 0.95, border=0.22, depth=0.22, n=12, spokes=6)
    extrude(body, [(zf - 0.02, 5.98), (zf + 0.2, 6.06), (zf + 0.2, 6.24), (zf - 0.02, 6.32)], along_x, -nave, nave, [TRIM, TRIM, TRIM, None])
    # Four corner spires.
    for s in (-1, 1):
        turret(body, glow, s * 5.85, 6.35, 1.62, 1.86, 2.1, GROUND, 11.6, 14.0, 19.4, plinth=2.0, strings=(6.2,),
               slits=((2.4, 0.56, 2.4, (0, 2 if s > 0 else 6)), (7.2, 0.62, 2.9, (0, 2 if s > 0 else 6))),
               belfry=(0.74, 1.66, (0, 2, 4, 6)), corbels=1, courses=4, gold=1.15, ball=0.19, flare=0.26, flush=True)
        turret(body, glow, s * 5.95, -6.9, 1.32, 1.52, 1.74, GROUND, 9.3, 11.4, 16.2, plinth=1.66,
               slits=((5.8, 0.52, 2.2, (4, 2 if s > 0 else 6)),), belfry=(0.62, 1.42, (4, 2 if s > 0 else 6, 3 if s > 0 else 5)),
               corbels=0, courses=3, gold=0.95, ball=0.16, flare=0.26, flush=True)
    # The bell tower over the crossing.
    cz, a, y1 = -0.4, 2.55, 18.5
    prof = [(a + 0.14, 11.5), (a + 0.14, 14.6), (a + 0.28, 14.7), (a + 0.28, 14.93), (a, 15.15), (a, y1 - 0.35), (a + 0.30, y1), (a + 0.30, y1 + 0.24), (a - 0.1, y1 + 0.4)]
    lathe(body, 0, cz, 4, prof, [BRICK, TRIM, TRIM, TRIM, BRICK, TRIM, TRIM, TRIM], TRIM)
    for i in range(4):
        for k in (-0.92, 0.92):
            f = side_frame(0, cz, a, i, 15.45, 4)
            f.o += f.right * k
            lancet(body, glow, f, 0.98, 2.62, border=0.2, depth=0.22)
        for k in range(3):
            corbel(body, side_frame(0, cz, a, i, 0, 4), -1.3 + k * 1.3, y1 - 0.02, 0.36, 0.42, 0.3)
        c = side_frame(0, cz, a, i, 0, 4)
        corner = c(a, 0, 0)
        # A clasping buttress up each corner, with its own pinnacle.
        lathe(body, corner.x, corner.z, 4, [(0.36, 11.0), (0.32, 18.7)], BRICK, TRIM)
        pinnacle(body, corner.x, corner.z, 18.6, 0.36, 2.8)
    for s in (-1, 1):
        lancet(body, glow, Frame(s * (a + 0.14), 12.95, cz, s * math.pi / 2), 0.8, 1.45, border=0.17, depth=0.18, flush=True)
    spire(body, 0, cz, 8, 2.42, 18.82, 25.65, 5, lip=0.12, flare=0.24, hips=True, gold=0.75, ball=0.24)
    crescent(body, 0, cz, 26.3, 0.42, 0.14)
    for i in (0, 4):
        dormer(body, glow, side_frame(0, cz, 1.62, i, 20.05), 0.6, 1.25)
    porch(body, glow, zf)
    cloister(body, glow, zb)


def porch(body, glow, zf):
    z1 = 9.15
    arch = mirror(pointed(1.2, 2.35, 4.15, 4))
    outline = [(2.1, 0.0), (2.1, 3.7), (0, 6.0), (-2.1, 3.7), (-2.1, 0.0), (-1.2, 0.0)] + arch[::-1] + [(1.2, 0.0)]
    extrude(body, outline, across, zf - 0.1, z1, [BRICK, None, None, BRICK, None] + [BRICK] * (len(arch) + 1) + [None], BRICK, (False, True))
    gable_roof(body, across, 2.45, 3.62, 6.15, zf - 0.1, z1 - 0.1, 3, None)
    extrude(body, [(2.62, 3.3), (0, 6.62), (-2.62, 3.3), (-2.05, 3.3), (0, 5.85), (2.05, 3.3)], across, z1 - 0.12, z1 + 0.16, TRIM, TRIM)
    finial(body, 0, z1, 6.5, 0.75, 0.13)
    f = Frame(0, 0, z1)
    voussoirs(body, f, arch, 0.42, 0.30, 0.14, key=0.34)
    for s in (-1, 1):
        for k in range(3):
            w = 0.44 if k % 2 else 0.32
            plate(body, f, [(s * 1.2, 0.5 + k * 0.62), (s * (1.2 + w), 0.5 + k * 0.62), (s * (1.2 + w), 1.12 + k * 0.62), (s * 1.2, 1.12 + k * 0.62)],
                  -0.02, 0.14, TRIM, 0.045)
        lathe(body, s * 2.12, z1 - 0.05, 4, [(0.34, GROUND), (0.34, 2.6), (0.24, 3.0), (0.24, 3.5)], [BRICK, TRIM, BRICK], TRIM)
        pinnacle(body, s * 2.12, z1 - 0.05, 3.4, 0.24, 1.9)
        wall_lantern(body, glow, f, s * 1.72, 3.05, 0.42, 0.15, 0.4)
    # The door: iron leaves under a lit fanlight.
    d = Frame(0, 0, zf + 0.02)
    door = Shape(fixed=True)
    door.poly([d(-1.2, 0.5), d(1.2, 0.5), d(1.2, 2.35), d(-1.2, 2.35)], IRON)
    for s in (-1, 1):
        plate(body, d, [(s * 0.05, 0.5), (s * 1.12, 0.5), (s * 1.12, 2.24), (s * 0.05, 2.24)], -0.02, 0.10, IRON, 0.04)
        for y in (0.85, 1.75):
            door.poly([d(s * 0.6 - 0.46, y, 0.115), d(s * 0.6 + 0.46, y, 0.115), d(s * 0.6 + 0.46, y + 0.12, 0.115), d(s * 0.6 - 0.46, y + 0.12, 0.115)], GOLD)
    body.add(door)
    lancet(body, glow, Frame(0, 2.45, zf), 2.0, 1.55, border=0.18, depth=0.14, n=2, sill=False, bars=0, point=0.76)
    for k in range(4):                    # steps down to the court
        block(body, -2.0 - k * 0.12, 2.0 + k * 0.12, GROUND, 0.52 - k * 0.13, zf, z1 + 0.22 + k * 0.21, TRIM, 0)


def cloister(body, glow, zb):
    z0, z1 = -9.9, -9.42
    wide = mirror(pointed(1.75, 2.3, 4.15, 4))
    small = mirror(pointed(0.72, 1.9, 2.95, 2))
    outline = [(4.45, 0.2), (4.45, 4.75), (-4.45, 4.75), (-4.45, 0.2)]
    mats = [BRICK, None, BRICK, None]
    for cx, arch in ((-3.12, small), (0, wide), (3.12, small)):
        hw = arch[0][0]
        outline += [(cx - hw, 0.2)] + [(cx + x, y) for x, y in arch[::-1]] + [(cx + hw, 0.2)]
        mats += [TRIM] * (len(arch) + 1) + [None]
    extrude(body, outline, across, z0, z1, mats, BRICK)
    f = Frame(0, 0, z0, math.pi)
    voussoirs(body, f, wide, 0.40, 0.29, 0.055, key=0.34)
    for cx in (-3.12, 3.12):
        voussoirs(body, Frame(cx, 0, z0, math.pi), small, 0.24, 0.24, 0.07)
    for s in (-1, 1):
        x0, x1 = sorted((s * 4.05, s * 4.45))
        extrude(body, [(zb, 0.2), (z1, 0.2), (z1, 4.6), (zb, 6.3)], along_x, x0, x1, [None, None, None, None], BRICK)
    roof = slates(-9.89, 4.72, zb, 6.55, 3)
    extrude(body, roof + [(zb, 6.1)], along_x, -4.65, 4.65, [TRIM] + [SLATE] * (len(roof) - 2) + [None, TRIM], TRIM)
    vault(body, glow, Frame(0, 0, zb, math.pi))


# --- The bridge ---------------------------------------------------------------

def deck(x):
    """The walkable height the colliders are built from."""
    return 1.35 * math.cos(x / 12.0 * math.pi * 0.5)


STATIONS = [-12 + k * 1.5 for k in range(17)]
RIVER = -6.0


def build_bridge(body, glow):
    rng = random.Random(12)
    r, cy = 5.6, -5.75
    main = [(math.cos(k * math.pi / 14) * r, cy + math.sin(k * math.pi / 14) * r) for k in range(15)]
    r2, cx2, cy2 = 1.55, 8.7, -3.35
    side = [(math.cos(k * math.pi / 6) * r2, cy2 + math.sin(k * math.pi / 6) * r2) for k in range(7)]
    outline = [(12, RIVER)] + [(x, deck(x) - 0.04) for x in STATIONS[::-1]] + [(-12, RIVER)]
    mats = [BRICK] + [None] * 16 + [BRICK, None]
    for cx, arch in ((-cx2, side), (0, main), (cx2, side)):
        hw = arch[0][0]
        outline += [(cx - hw, RIVER)] + [(cx + x, y) for x, y in arch[::-1]] + [(cx + hw, RIVER)]
        mats += [BRICK] * (len(arch) + 1) + [None]
    extrude(body, outline, across, -2.5, 2.5, mats, BRICK)
    # Roadway.
    road = Shape(40, fixed=True)
    for x in STATIONS:
        road.v += [Vector((x, deck(x), 2.24)), Vector((x, deck(x), -2.24))]
    for k in range(16):
        x0, x1 = STATIONS[k] * DENSITY, STATIONS[k + 1] * DENSITY
        road.face((2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1), TRIM, [(x0, 0), (x1, 0), (x1, 4.48 * DENSITY), (x0, 4.48 * DENSITY)])
    body.add(road)
    for s in (-1, 1):
        f = Frame(0, 0, s * 2.5, 0 if s > 0 else math.pi)
        voussoirs(body, f, main, 0.80, 0.62, 0.17, key=0.92, bevel=0.06)
        crest = f(0, -0.10 + 0.22, 0.31)
        crescent(body, crest.x, crest.z, crest.y, 0.24, 0.10, 0 if s > 0 else math.pi)
        for cx in (-cx2, cx2):
            voussoirs(body, Frame(cx, 0, s * 2.5, 0 if s > 0 else math.pi), side, 0.46, 0.34, 0.12)
        # Parapet with its string course, riding on the curve of the deck.
        rings = []
        for x in STATIONS:
            y = deck(x)
            rings.append([Vector((x, y + v, s * z)) for z, v in ((2.2, -0.04), (2.2, 0.56), (2.62, 0.56), (2.62, 0.04), (2.72, -0.12), (2.48, -0.42))])
        body.add(Shape(20).loft(rings, None, (TRIM, TRIM), [BRICK, TRIM, BRICK, TRIM, TRIM, None]))
        for x in (-10.7, -9.4, -6.6, -5.3, -4.0, -2.7, -1.4, 1.4, 2.7, 4.0, 5.3, 6.6, 9.4, 10.7):
            y = deck(x)
            lean = (deck(x + 0.4) - deck(x - 0.4)) / 0.8
            rows = [(y + 0.50, 0.0), (y + 0.96, 0.05)]
            stone = [[Vector((x + p, v + p * lean, s * z)) for p, z in ((-0.40 + g, 2.19 + g), (0.40 - g, 2.19 + g), (0.40 - g, 2.64 - g), (-0.40 + g, 2.64 - g))]
                     for v, g in rows]
            body.add(Shape().loft(stone, TRIM, (None, TRIM)))
        for x in (-11.64, 11.64):         # end posts
            y = deck(x)
            z0, z1 = sorted((s * 2.15, s * 2.74))
            block(body, x - 0.32, x + 0.32, y - 0.5, y + 1.0, z0, z1, TRIM, 0.05)
            lathe(body, x, s * 2.445, 4, [(0.24, y + 0.99), (0.36, y + 1.08), (0.36, y + 1.18), (0.03, y + 1.52)], TRIM, TRIM)
        for x in (-8, 0, 8):
            bridge_lantern(body, glow, x, deck(x), s)
        for m in (-1, 1):                 # piers: a cutwater by the arch, a pilaster at the bank
            x = m * 6.38
            z = s * 2.45
            prow = [[Vector((x - w, y, z)), Vector((x - w, y, z + s * d * 0.35)), Vector((x, y, z + s * d)), Vector((x + w, y, z + s * d * 0.35)), Vector((x + w, y, z))]
                    for w, d, y in ((0.86, 0.80, RIVER), (0.80, 0.74, -4.9), (0.70, 0.62, -4.7), (0.70, 0.62, -2.5), (0.80, 0.74, -2.3), (0.30, 0.10, -1.2))]
            pier = Shape().loft(prow, [ROCK, TRIM, BRICK, TRIM, TRIM], (None, TRIM))
            pier.f = [(idx, mat, uv, hidden or k % 5 == 4 and k < 25) for k, (idx, mat, uv, hidden) in enumerate(pier.f)]
            body.add(pier)
            x0, x1 = sorted((m * 10.55, m * 11.9))
            z0, z1 = sorted((s * 2.4, s * 2.68))
            block(body, x0, x1, RIVER, -4.8, z0, z1 + 0.1 if s > 0 else z1, ROCK, 0)
            block(body, x0 + 0.1, x1 - 0.1, -5.0, deck(11.2) - 0.35, z0, z1, BRICK, 0)
            plate(body, Frame(m * 11.22, 0, s * 2.68, 0 if s > 0 else math.pi), [(-0.42, -3.6), (0.42, -3.6), (0.42, -1.5), (0, -0.85), (-0.42, -1.5)], -0.02, 0.06, TRIM, 0.05)
        accents(body, f, [(-7.6, -0.9), (4.9, -0.1), (9.6, -1.0)], rng)


def bridge_lantern(body, glow, x, y, s):
    """A pedestal in the parapet, an iron post, and a crook that hangs the light over the road."""
    z0, z1 = sorted((s * 2.12, s * 2.76))
    block(body, x - 0.44, x + 0.44, y - 0.45, y + 0.92, z0, z1, TRIM, 0.05)
    cz = s * 2.44
    body.add(Shape().loft([rect(x - 0.30, x + 0.30, cz - 0.2, cz + 0.2, y + 0.9), rect(x - 0.44, x + 0.44, cz - 0.30, cz + 0.30, y + 1.04), rect(x - 0.16, x + 0.16, cz - 0.14, cz + 0.14, y + 1.26)], TRIM, (None, TRIM)))
    lathe(body, x, cz, 5, [(0.16, y + 1.24), (0.06, y + 1.5), (0.055, y + 2.3), (0.11, y + 2.4), (0.045, y + 2.52), (0.01, y + 4.1)],
          IRON, soft=70)

    def arm(pts):
        return [Vector((x, y + v, cz - s * d)) for d, v in pts]
    tube(body, arm([(0.0, 3.05), (0.12, 3.46), (0.42, 3.68), (0.70, 3.55), (0.72, 3.18)]), [0.055, 0.055, 0.05, 0.045, 0.035], 3, IRON)
    tube(body, arm([(0.02, 2.75), (0.30, 3.0), (0.36, 3.5)]), [0.04, 0.038, 0.03], 3, IRON)
    lantern(body, glow, x, cz - s * 0.72, y + 2.30, 0.23, 0.56)


# --- Checks, export -----------------------------------------------------------

def make_materials():
    mats = {}
    for name, (colour, metal, rough, strength) in MATERIALS.items():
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


def tree_of(parts):
    pts, faces, owner = [], [], []
    for part in parts:
        for t in part.tris:
            faces.append((len(pts), len(pts) + 1, len(pts) + 2))
            pts += t[0]
            owner.append(t[3])
    return BVHTree.FromPolygons(pts, faces), owner, pts


def check_faces(parts):
    """Looks in from all round, and counts how often a triangle's back is what is seen."""
    tree, owner, pts = tree_of(parts)
    lo = Vector([min(p[k] for p in pts) for k in range(3)])
    hi = Vector([max(p[k] for p in pts) for k in range(3)])
    rng = random.Random(5)
    hits, bad = 0, []
    for _ in range(40000):
        a, h = rng.uniform(0, math.tau), rng.uniform(-0.1, 0.98)
        flat = math.sqrt(1 - h * h)
        away = Vector((flat * math.cos(a), h, flat * math.sin(a)))
        aim = Vector([rng.uniform(lo[k], hi[k]) for k in range(3)])
        at, n, k, _ = tree.ray_cast(aim + away * 80, -away)
        if at is None or at.y < 0.05 and lo.y > -2:       # foundations are open underneath
            continue
        hits += 1
        if n.dot(away) < -1e-4:
            bad.append((owner[k], tuple(round(c, 2) for c in at)))
    log(f"  rays that met a back face: {len(bad)} of {hits}  {bad[:10]}")
    turned = sum(1 for part in parts for t in part.tris
                 if any((t[0][1] - t[0][0]).cross(t[0][2] - t[0][0]).dot(n) <= 0 for n in t[1]))
    log(f"  triangles with a normal that opposes their winding: {turned}")
    return tree


def check_gate(tree):
    """Walks a 5.6 x 4.8 m block of rays through the gate, and measures under the teeth."""
    worst = 0
    for i in range(57):
        for j in range(48):
            x, y = -2.8 + i * 0.1, 0.06 + j * 4.74 / 47
            if tree.ray_cast(Vector((x, y, -9)), Vector((0, 0, 1)), 18)[0] is not None:
                worst += 1
    log(f"  gate: {worst} of {57 * 48} rays blocked in the 5.6 x 4.8 m opening")
    teeth = tree.ray_cast(Vector((0, 0.5, 0.75)), Vector((0, 1, 0)), 20)[0]
    wide = [tree.ray_cast(Vector((0, y, 0)), Vector((s, 0, 0)), 20)[0].x for y in (1.0, 4.0) for s in (-1, 1)]
    log(f"  gate: portcullis teeth at y = {teeth.y:.3f}; jambs at x = {', '.join(f'{x:+.3f}' for x in wide)}")


def check_deck(tree):
    worst = 0
    for i in range(481):
        x = -11.999 + i * 23.998 / 480
        for z in (-2.0, 0.0, 2.0):
            hit = tree.ray_cast(Vector((x, 2.2 + deck(x) - 0.2, z)), Vector((0, -1, 0)), 20)[0]
            worst = max(worst, abs(hit.y - deck(x)))
    log(f"  deck: largest error against 1.35 cos(x / 12 * pi / 2) = {worst:.4f} m (3 x 481 rays)")
    crown = tree.ray_cast(Vector((0, -5.9, 0)), Vector((0, 1, 0)), 20)[0]
    log(f"  arch: underside at the centre y = {crown.y:.3f}")


def make(name, stem, job, mats):
    log(f"\n== {name}.glb ==")
    body, glow = Part(stem + "Body"), Part(stem + "Glow")
    job(body, glow)
    parts = [p for p in (body, glow) if p.tris]
    tree = check_faces(parts)
    if name == "citadel_gatehouse":
        check_gate(tree)
    if name == "bridge_span":
        check_deck(tree)
    objs = [p.build(mats) for p in parts]
    total = sum(p.count for p in parts)
    lo, hi = BUDGETS[name]
    log(f"  triangles: {' + '.join(f'{p.count} {p.name}' for p in parts)} = {total}  (budget {lo}..{hi}: {'ok' if lo <= total <= hi else 'OUT'})")
    pts = [p for part in parts for t in part.tris for p in t[0]]
    for k, axis in enumerate("xyz"):
        a, b = min(p[k] for p in pts), max(p[k] for p in pts)
        log(f"  {axis}: {a:+.3f} .. {b:+.3f}  ({b - a:.3f} m)")
    for p in parts:
        log(f"  {p.name}: {', '.join(sorted({t[3] for t in p.tris}))}")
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
    """Stand-ins for the game's painterly textures. Runs after the export, so none of it ships."""
    # name: (brick width m, course height m, mortar, how much tone varies, bump)
    looks = {BRICK: (0.95, 0.42, 0.030, 0.42, 0.5), TRIM: (1.5, 0.62, 0.016, 0.26, 0.3), SLATE: (0.42, 0.30, 0.035, 0.55, 0.6),
             ROCK: (1.7, 0.9, 0.05, 0.6, 0.7)}
    for name, (w, h, gap, vary, bump) in looks.items():
        nodes, links = mats[name].node_tree.nodes, mats[name].node_tree.links
        bsdf = nodes["Principled BSDF"]
        base = srgb(MATERIALS[name][0])
        uv = nodes.new("ShaderNodeTexCoord")
        metres = nodes.new("ShaderNodeMapping")
        metres.inputs["Scale"].default_value = (1 / DENSITY,) * 3
        links.new(uv.outputs["UV"], metres.inputs["Vector"])
        tex = nodes.new("ShaderNodeTexBrick")
        tex.inputs["Scale"].default_value = 1
        tex.inputs["Brick Width"].default_value = w
        tex.inputs["Row Height"].default_value = h
        tex.inputs["Mortar Size"].default_value = gap
        tex.inputs["Mortar Smooth"].default_value = 0.5
        tex.inputs["Color1"].default_value = (*[c * (1 + vary) for c in base], 1)
        tex.inputs["Color2"].default_value = (*[c * (1 - vary) for c in base], 1)
        tex.inputs["Mortar"].default_value = (*[c * 0.28 for c in base], 1)
        links.new(metres.outputs[0], tex.inputs["Vector"])
        cloud = nodes.new("ShaderNodeTexNoise")
        cloud.inputs["Scale"].default_value = 1.1
        cloud.inputs["Detail"].default_value = 6
        place = nodes.new("ShaderNodeNewGeometry")
        links.new(place.outputs["Position"], cloud.inputs["Vector"])
        tone = nodes.new("ShaderNodeMapRange")
        tone.inputs["From Min"].default_value, tone.inputs["From Max"].default_value = 0.3, 0.7
        tone.inputs["To Min"].default_value, tone.inputs["To Max"].default_value = 0.65, 1.4
        links.new(cloud.outputs["Fac"], tone.inputs["Value"])
        mul = nodes.new("ShaderNodeVectorMath")
        mul.operation = "SCALE"
        links.new(tex.outputs["Color"], mul.inputs[0])
        links.new(tone.outputs[0], mul.inputs["Scale"])
        links.new(mul.outputs[0], bsdf.inputs["Base Color"])
        dent = nodes.new("ShaderNodeBump")
        dent.invert = True
        dent.inputs["Strength"].default_value = bump
        dent.inputs["Distance"].default_value = 0.05
        links.new(tex.outputs["Fac"], dent.inputs["Height"])
        links.new(dent.outputs[0], bsdf.inputs["Normal"])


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

    def stand(self, objs, x=0.0, y=0.0, z=0.0, turn=0.0):
        for o in objs:
            c = self.keep(bpy.data.objects.new(o.name + "Shown", o.data))
            c.location = to_blender((x, y, z))
            c.rotation_euler = (0, 0, turn)

    def floor(self, y, colour, rough, size):
        mesh = bpy.data.meshes.new("Floor")
        n = 64
        mesh.from_pydata([to_blender((math.cos(-i * math.tau / n) * size, y, math.sin(-i * math.tau / n) * size)) for i in range(n)], [], [range(n)])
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
        up = Vector((0, 1, 0))
        self.sun("#FFC07A", 7.5, -right * 0.95 - look * 0.75 + up * 0.85)
        self.sun("#4FD0FF", 5.5, right * 1.0 + look * 0.65 + up * 0.55, 0.12)
        self.camera.location = to_blender(eye)
        self.camera.rotation_euler = (Vector(to_blender(target)) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.lens = lens
        self.scene.render.filepath = os.path.join(PANELS, f"_panel_{name}.png")
        bpy.ops.render.render(write_still=True)
        log(f"rendered panel {name}")
        self.clear()


def previews(kit, mats):
    # At full strength the panes clip to plain yellow here; the game tone-maps them.
    mats[AMBER].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1.0
    os.makedirs(PANELS, exist_ok=True)
    for objs in kit.values():
        for o in objs:
            o.hide_render = True
    s = Studio()
    s.stand(kit["citadel_keep"])
    s.floor(0, "#2A1A4E", 0.95, 26)
    s.shoot("1", (-30, 13, 43), (0, 12.6, 0), 56)

    s.stand(kit["citadel_gatehouse"])
    s.stand(kit["citadel_wall"], 16)
    s.stand(kit["citadel_tower"], 26.4)
    s.stand(kit["citadel_wall"], 26.4, 0, -10.4, math.pi / 2)
    s.floor(0, "#2A1A4E", 0.95, 48)
    s.shoot("2", (-14, 7.5, 24), (4.6, 4.3, 0), 36)

    s.stand(kit["bridge_span"])
    s.floor(-5.8, "#123C8C", 0.12, 40)
    s.shoot("3", (-16, 8.5, 26), (0, -0.9, 0), 43)

    s.stand(kit["citadel_keep"])
    s.floor(0, "#2A1A4E", 0.95, 26)
    s.shoot("4", (12.5, 5.6, -29), (3.4, 5.6, -5), 45)


def main():
    log(f"Blender {bpy.app.version_string}")
    os.makedirs(PANELS, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    kit = {}
    for name, stem, job in (("citadel_wall", "Wall", build_wall), ("citadel_tower", "Tower", build_tower),
                            ("citadel_gatehouse", "Gatehouse", build_gatehouse), ("citadel_keep", "Keep", build_keep),
                            ("bridge_span", "Bridge", build_bridge)):
        kit[name] = make(name, stem, job, mats)
    log("\n== previews ==")
    dress(mats)
    previews(kit, mats)
    log("\nDONE")


try:
    main()
except Exception:
    log("\nFAILED\n" + traceback.format_exc())
    raise
