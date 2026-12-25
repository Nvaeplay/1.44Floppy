"""Hero purple wizard: sculpt, rig, animate, export and render. Blender 4.5 LTS, headless.

Run through ../run_blender.ps1, then `python stitch_previews.py wizard`.
Writes assets/models/wizard.glb and the preview views; progress goes to
wizard_report.txt next to this file.

Blender space: Z up, feet at Z = 0, the wizard faces -Y (glTF/Godot +Z) and the
right hand is at -X. An angle `a` round the body points at (sin a, -cos a):
0 is the front, PI the back.
"""
import json
import math
import os
import struct
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
TEXTURES = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "textures"))
MODELS = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "models"))
PREVIEWS = os.path.join(MODELS, "previews")
REPORT = os.path.join(OUT, "wizard_report.txt")
GLB = os.path.join(MODELS, "wizard.glb")

TAU = math.tau
FPS = 24
CYCLE = 16      # frames in a loop
HOLD = 2        # frames each pose is held
CAST = 10       # frames in the one-shot cast
# Godot's loader throws away tracks that never leave the rest pose, and a bone without a
# track keeps whatever the last clip did: a cast begun mid-stride would leave the boots
# there. A tenth of a millimetre on the second key keeps every track in every clip.
NUDGE = 0.0001

BONES = ["Root", "Pelvis_Cloak", "Foot_L", "Foot_R", "Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"]
PARENT = {"Pelvis_Cloak": "Root", "Foot_L": "Root", "Foot_R": "Root", "Head": "Pelvis_Cloak",
          "Hat_Mid": "Head", "Hat_Tip": "Hat_Mid", "Arm_R": "Pelvis_Cloak", "Staff": "Arm_R"}

# Material slots.
CLOTH, GOLD, LINING, FACE, SKIN, EYE, WOOD, CRYSTAL, BOOT = range(9)

HAND = Vector((-0.390, -0.275, 0.600))
SHOULDER_R = Vector((-0.130, 0.0, 0.655))
FOOT_X, FOOT_Y = 0.095, -0.180
CRYSTAL_Z = 1.222
FACE_AT, FACE_R = Vector((0.0, -0.022, 0.772)), 0.120
BRIM_Z = 0.835
COLLAR_Z = 0.745

# Hat spine above the brim, and its radius. It leans left and back, then hooks over.
HAT = [((0.000, 0.000, 0.000), 0.170), ((0.000, 0.004, 0.090), 0.150), ((0.004, 0.018, 0.180), 0.123),
       ((0.012, 0.052, 0.268), 0.096), ((0.036, 0.104, 0.345), 0.073), ((0.078, 0.164, 0.406), 0.054),
       ((0.128, 0.220, 0.420), 0.038), ((0.168, 0.258, 0.377), 0.022), ((0.182, 0.268, 0.314), 0.000)]
HAT_MID_K, HAT_TIP_K = 2.9, 4.9     # where the two joints sit on the spine


def log(*parts):
    with open(REPORT, "a", encoding="utf-8") as f:
        f.write(" ".join(str(p) for p in parts) + "\n")


# ---------------------------------------------------------------- small maths

def clamp01(x):
    return max(0.0, min(1.0, x))


def smooth(lo, hi, x):
    t = clamp01((x - lo) / (hi - lo))
    return t * t * (3.0 - 2.0 * t)


def bump(x, centre, width):
    return math.exp(-((x - centre) / width) ** 2)


def lerp(a, b, t):
    return a + (b - a) * t


def table(rows, x):
    """Piecewise-linear lookup in [(x, y), ...]."""
    for (x0, y0), (x1, y1) in zip(rows, rows[1:]):
        if x <= x1:
            return lerp(y0, y1, clamp01((x - x0) / (x1 - x0)))
    return rows[-1][1]


def spline(points, k):
    """Catmull-Rom through points; k counts control points."""
    n = len(points) - 1
    i = min(int(k), n - 1)
    t = k - i
    p0, p1, p2, p3 = (Vector(points[max(0, min(n, i + d))]) for d in (-1, 0, 1, 2))
    return 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t
                  + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)


def around(a, r=1.0, z=0.0):
    return Vector((math.sin(a) * r, -math.cos(a) * r, z))


# ------------------------------------------------------------------ sculpting

def cloth_uv(s, t):
    """Folds of wizard_cloak.png above the stars: five of the seven painted pleats."""
    return 0.65 + s * 5.0 / 7.0, lerp(0.50, 0.93, t)


class Part:
    """A bmesh being sculpted, one deform weight dict per vertex."""

    def __init__(self, title):
        self.title = title
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.deform = self.bm.verts.layers.deform.verify()

    def vert(self, co, weights):
        v = self.bm.verts.new(co)
        total = sum(weights.values())
        for bone, w in weights.items():
            if w > 1e-4:
                v[self.deform][BONES.index(bone)] = w / total
        return v

    def face(self, verts, uvs, mat, soft=True):
        if len({v.index if v.index >= 0 else id(v) for v in verts}) < 3:
            return None
        f = self.bm.faces.new(verts)
        f.material_index = mat
        f.smooth = soft
        for loop, uv in zip(f.loops, uvs):
            loop[self.uv].uv = uv
        return f

    def loft(self, rings, weigh, mat, uv=None, closed=True, soft=True):
        """Skins rings of points; a one-point ring closes the end. The surface faces
        out when rings run counter-clockwise seen from the last ring. `weigh(co, r)`
        gives weights, `mat` a slot or a function of the row, `uv(s, t, row)` a point."""
        uv = uv or (lambda s, t, row: cloth_uv(s, t))
        rows = [[self.vert(p, weigh(p, r)) for p in ring] for r, ring in enumerate(rings)]
        cols = max(len(r) for r in rows)
        spans = cols if closed else cols - 1
        last = len(rows) - 1
        for r in range(last):
            low, high = rows[r], rows[r + 1]
            slot = mat(r) if callable(mat) else mat
            for c in range(spans):
                d = (c + 1) % cols
                s0, s1, sm = c / spans, (c + 1) / spans, (c + 0.5) / spans
                t0, t1 = r / last, (r + 1) / last
                if len(low) == 1:
                    self.face([low[0], high[d], high[c]], [uv(sm, t0, r), uv(s1, t1, r + 1), uv(s0, t1, r + 1)], slot, soft)
                elif len(high) == 1:
                    self.face([low[c], low[d], high[0]], [uv(s0, t0, r), uv(s1, t0, r), uv(sm, t1, r + 1)], slot, soft)
                else:
                    self.face([low[c], low[d], high[d], high[c]],
                              [uv(s0, t0, r), uv(s1, t0, r), uv(s1, t1, r + 1), uv(s0, t1, r + 1)], slot, soft)
        return rows

    def finish(self, subdivide=0, tweak=None):
        """Turns the sculpt into an object, with a real Subdivision modifier applied."""
        mesh = bpy.data.meshes.new(self.title)
        self.bm.normal_update()
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(self.title, mesh)
        bpy.context.scene.collection.objects.link(obj)
        for bone in BONES:
            obj.vertex_groups.new(name=bone)
        if subdivide:
            mod = obj.modifiers.new("Subdivision", "SUBSURF")
            mod.levels = mod.render_levels = subdivide
            deps = bpy.context.evaluated_depsgraph_get()
            baked = bpy.data.meshes.new_from_object(obj.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
            obj.modifiers.clear()
            obj.data = baked
        if tweak:
            for v in obj.data.vertices:
                v.co = tweak(v.co.copy())
        return obj


def tube_rings(path, radii, segments, shape=None, start=Vector((0, -1, 0))):
    """Rings along a path. The frame is carried, so bends never twist the tube.
    `shape(a, i)` scales the radius; radius 0 gives a point."""
    path = [Vector(p) for p in path]
    rings, u = [], Vector(start)
    for i, p in enumerate(path):
        along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        u = (u - along * u.dot(along)).normalized()
        v = along.cross(u)
        if radii[i] == 0.0:
            rings.append([p])
            continue
        ring = []
        for s in range(segments):
            a = s * TAU / segments
            ring.append(p + (u * math.cos(a) + v * math.sin(a)) * radii[i] * (shape(a, i) if shape else 1.0))
        rings.append(ring)
    return rings


def only(bone):
    return lambda co, r: {bone: 1.0}


# Cloak. Row heights run 0 at the hem to 1 at the collar.
CLOAK_ROWS = [0.0, 0.07, 0.17, 0.30, 0.44, 0.58, 0.72, 0.84, 0.93, 1.0]
CLOAK_COLS = 44
CLOAK_R = [(0.0, 0.384), (0.07, 0.354), (0.17, 0.321), (0.30, 0.290), (0.44, 0.264), (0.58, 0.240),
           (0.72, 0.213), (0.84, 0.177), (0.93, 0.138), (1.0, 0.100)]
# Folds: angle, drift toward the collar, half width, depth, height where each one dies.
FOLDS = [(0.66, 0.10, 0.17, 0.13, 0.62), (1.16, -0.06, 0.18, 0.19, 0.86), (1.70, 0.05, 0.16, 0.14, 0.58),
         (2.18, 0.06, 0.18, 0.18, 0.80), (2.66, 0.10, 0.15, 0.09, 0.42), (3.13, 0.02, 0.17, 0.045, 0.28),
         (3.60, -0.12, 0.16, 0.10, 0.46), (4.08, -0.06, 0.18, 0.19, 0.84), (4.58, 0.04, 0.16, 0.13, 0.55),
         (5.08, 0.05, 0.18, 0.18, 0.90), (5.62, -0.10, 0.17, 0.14, 0.64)]


def cloak_gap(t):
    """Half angle of the parting in front, wide at the hem and shut at the chest."""
    return 0.012 + 0.40 * clamp01(1.0 - t / 0.60) ** 1.1


def cloak_radius(t, a):
    fold = sum(depth * clamp01(1.0 - t / top) ** 0.75 * bump(a, at + drift * t, width)
               for at, drift, width, depth, top in FOLDS)
    return table(CLOAK_R, t) * (1.0 - fold)


def cloak_point(t, a, inset=0.0, lift=0.0):
    r = cloak_radius(t, a) - inset
    back = 0.5 - 0.5 * math.cos(a)
    hem = 0.037 + 0.034 * smooth(0.45, 1.0, math.cos(a)) + 0.009 * math.sin(3.0 * a + 1.0)
    p = around(a, r, lerp(hem, COLLAR_Z, t) + lift)
    p.x *= 1.0 + 0.07 * bump(t, 0.80, 0.20)          # shoulders
    p.y += 0.022 * back * (1.0 - t) ** 2             # the train sweeps behind
    return p


def cloak_weights(co, r=0):
    """The hem follows whichever boot kicks it; the collar follows the head a little."""
    low = clamp01(1.0 - co.z / 0.24) * smooth(0.02, 0.26, -co.y)
    left = smooth(-0.10, 0.10, co.x)
    return {"Pelvis_Cloak": 1.0, "Foot_L": 0.45 * low * left, "Foot_R": 0.45 * low * (1.0 - left)}


def build_cloak():
    part = Part("Cloak")

    def ring(t, inset=0.0, lift=0.0):
        g = cloak_gap(t)
        return [cloak_point(t, lerp(g, TAU - g, c / CLOAK_COLS), inset, lift) for c in range(CLOAK_COLS + 1)]

    # Painted columns stay put while the parting eats into them, and the picture is
    # cropped a little at the collar, which makes the moon round and big.
    def picture(s, t, row):
        g = cloak_gap(CLOAK_ROWS[row])
        return lerp(g, TAU - g, s) / TAU, CLOAK_ROWS[row] * 0.90

    part.loft([ring(t) for t in CLOAK_ROWS], cloak_weights, CLOTH, picture, closed=False)
    # The lining turns under at the hem. Top to bottom, so it faces in.
    part.loft([ring(0.44, 0.016), ring(0.24, 0.020), ring(0.10, 0.020), ring(0.0)], cloak_weights, LINING, closed=False)

    # Gold braid down both edges of the parting.
    for side in (1, -1):
        rows = []
        for t in CLOAK_ROWS[:8]:
            a = side * cloak_gap(t)
            wide = side * 0.021 / cloak_radius(t, a % TAU)
            edge = cloak_point(t, a % TAU, 0.014)
            crest = cloak_point(t, (a + wide * 0.35) % TAU, -0.010)
            lap = cloak_point(t, (a + wide) % TAU, -0.002)
            rows.append([edge, crest, lap] if side > 0 else [lap, crest, edge])
        part.loft(rows, cloak_weights, GOLD, closed=False)

    # The dark robe seen through the parting.
    robe = []
    for t in (0.10, 0.28, 0.46, 0.66):
        # Kept inside the deepest fold, so it never shows through the cloak.
        r = min(cloak_radius(t, a / 10) for a in range(12)) - lerp(0.045, 0.022, t / 0.66)
        robe.append([around(a, r * (1.0 + 0.02 * math.cos(9.0 * a)), lerp(0.045, COLLAR_Z, t))
                     for a in (lerp(-1.05, 1.05, c / 8) for c in range(9))])
    part.loft(robe, cloak_weights, LINING, closed=False)

    # Neck: a dark sleeve that bridges body and head however far the head reaches.
    neck = [[around(c * TAU / 8, 0.104, z) for c in range(8)] for z in (0.700, 0.780)]
    part.loft(neck, lambda co, r: {"Head": float(r), "Pelvis_Cloak": 1.0 - r}, FACE)
    return part.finish()


def build_cowl():
    """Cloth bunched round the neck, dipping in front of the face. A coarse cage
    that the Subdivision modifier rounds off."""
    part = Part("Cowl")
    segments, section = 10, 3
    rows = []
    for c in range(segments):
        a = c * TAU / segments
        lump = 1.0 + 0.14 * math.sin(3.0 * a + 0.5) + 0.10 * math.sin(4.0 * a)
        back = 0.5 - 0.5 * math.cos(a)
        ring = []
        for s in range(section):
            b = s * TAU / section + 0.5
            r = 0.146 + 0.074 * lump * math.cos(b)
            z = 0.672 + 0.060 * back + 0.062 * lump * math.sin(b)
            ring.append(Vector((math.sin(a) * r * 1.08, -math.cos(a) * r - 0.004, z)))
        rows.append([part.vert(p, {"Pelvis_Cloak": 0.72, "Head": 0.28}) for p in ring])
    for c in range(segments):
        for s in range(section):
            d, e = (c + 1) % segments, (s + 1) % section
            corners = ((c, s), (c + 1, s), (c + 1, s + 1), (c, s + 1))
            part.face([rows[c][s], rows[d][s], rows[d][e], rows[c][e]],
                      [cloth_uv(i / segments, j / section) for i, j in corners], CLOTH)
    bmesh.ops.recalc_face_normals(part.bm, faces=part.bm.faces)
    return part.finish(subdivide=1)


def build_clasp():
    """A four-point gold star, like the ones on the cloak, pinned under the chin."""
    part = Part("Clasp")
    at = Vector((0.0, -0.212, 0.640))
    weigh = {"Pelvis_Cloak": 0.8, "Head": 0.2}
    rim = []
    for i in range(8):
        a, r = i * TAU / 8, 0.050 if i % 2 == 0 else 0.019
        rim.append(part.vert(at + Vector((math.sin(a) * r, 0.018, math.cos(a) * r)), weigh))
    peak = part.vert(at + Vector((0, -0.014, 0)), weigh)
    for i in range(8):
        part.face([peak, rim[(i + 1) % 8], rim[i]], [(0.5, 0.5)] * 3, GOLD, soft=False)
    return part.finish()


def hat_ring(k, segments, grow=0.0):
    """Hat cross-section at k on the spine, crumpled where the cloth buckles."""
    centres = [p for p, _ in HAT]
    at = spline(centres, k)
    n = len(HAT) - 1
    along = (spline(centres, min(k + 0.05, n)) - spline(centres, max(k - 0.05, 0))).normalized()
    turn = Vector((0, 0, 1)).rotation_difference(along)
    radius = spline([(r, 0, 0) for _, r in HAT], k).x + grow
    radius *= 1.0 + 0.09 * bump(k, 2.55, 0.40) - 0.13 * bump(k, 3.15, 0.26) \
        + 0.08 * bump(k, 3.75, 0.35) - 0.14 * bump(k, 4.45, 0.26) + 0.08 * bump(k, 5.0, 0.3)
    loose = smooth(0.8, 2.5, k)
    ring = []
    for s in range(segments):
        a = s * TAU / segments
        lump = 1.0 + loose * (0.050 * math.sin(2.0 * a + 0.9 * k) + 0.040 * math.sin(3.0 * a - 1.4 * k))
        ring.append(Vector((0, 0, BRIM_Z)) + at + turn @ around(a, radius * lump))
    return ring


def hat_weights(k):
    mid = smooth(HAT_MID_K - 0.9, HAT_MID_K + 0.7, k)
    tip = smooth(HAT_TIP_K - 0.8, HAT_TIP_K + 0.7, k)
    return {"Head": 1.0 - mid, "Hat_Mid": mid * (1.0 - tip), "Hat_Tip": mid * tip}


def build_hat():
    part = Part("Hat")
    segments = 24

    def brim(k, drop=0.0):
        ring = []
        for s in range(segments):
            a = s * TAU / segments
            front = smooth(0.2, 1.0, math.cos(a))
            wide = 0.336 * (1.0 + 0.040 * math.sin(2.0 * a + 0.6) + 0.030 * math.sin(3.0 * a + 2.0)) - 0.050 * front
            # Tipped up over the eyes, drooping at the sides and behind.
            lift = -0.024 + 0.084 * front + 0.022 * math.sin(2.0 * a + 0.9) + 0.016 * math.sin(3.0 * a + 0.4)
            ring.append(around(a, lerp(0.166, wide, k), BRIM_Z + lift * max(k, 0.0) ** 1.5 - drop))
        return ring

    rows = [brim(-0.55, 0.012), brim(0.45, 0.014), brim(0.985, 0.013), brim(1.0, -0.003), brim(0.72), brim(0.36, 0.004), brim(0.0, 0.002)]
    part.loft(rows, only("Head"), lambda r: LINING if r < 2 else CLOTH, lambda s, t, row: cloth_uv(s, 0.9 * t))

    ks = [0.0, 0.8, 1.55, 2.15, 2.6, 3.1, 3.65, 4.05, 4.45, 5.0, 5.7, 6.4, 7.2, 8.0]
    crown = [hat_ring(k, 14) for k in ks[:-1]] + [[Vector((0, 0, BRIM_Z)) + Vector(HAT[-1][0])]]
    part.loft(crown, lambda co, r: hat_weights(ks[r]), CLOTH)

    band = [hat_ring(0.02, 18, 0.004), hat_ring(0.07, 18, 0.013), hat_ring(0.62, 18, 0.012), hat_ring(0.68, 18, -0.002)]
    part.loft(band, only("Head"), GOLD)
    return part.finish()


def build_face():
    part = Part("Face")
    rings = [[FACE_AT - Vector((0, 0, FACE_R))]]
    for i in range(1, 5):
        e = i * math.pi / 5
        rings.append([FACE_AT + around(s * TAU / 10, math.sin(e) * FACE_R, -math.cos(e) * FACE_R) for s in range(10)])
    rings.append([FACE_AT + Vector((0, 0, FACE_R))])
    part.loft(rings, only("Head"), FACE)
    # Tall glowing eyes, domed a little so they keep their shape from the side.
    for side in (-1, 1):
        out = Vector((side * 0.39, -0.92, -0.10)).normalized()
        across = Vector((0, 0, 1)).cross(out).normalized()
        up = out.cross(across)
        at = FACE_AT + out * (FACE_R - 0.001)
        rim = [part.vert(at + across * math.cos(i * TAU / 8) * 0.0235 + up * math.sin(i * TAU / 8) * 0.0345, {"Head": 1})
               for i in range(8)]
        peak = part.vert(at + out * 0.013, {"Head": 1})
        for i in range(8):
            part.face([rim[i], rim[(i + 1) % 8], peak], [(0.5, 0.5)] * 3, EYE)
    return part.finish()


def sleeve(part, path, radii, weigh, droop):
    """A bell sleeve: hanging cuff, gold hem, dark hollow."""
    ks = [0.0, 0.9, 1.7, 2.3, 2.78, 3.0]
    points = [spline(path, k) for k in ks]
    wides = [spline([(r, 0, 0) for r in radii], k).x for k in ks]
    rings = tube_rings(points, wides, 12, start=Vector((0, 0, 1)),
                       shape=lambda a, i: 1.0 + 0.05 * ks[i] / 3.0 * math.sin(3.0 * a + 1.0))
    for k, ring in zip(ks, rings):      # the open end sags
        for p in ring:
            p.z -= droop * (k / 3.0) ** 3 * clamp01(0.5 - (p.z - spline(path, k).z) / (2.0 * radii[-1]))
    part.loft(rings, lambda co, r: weigh(ks[r]), lambda r: GOLD if r == 4 else CLOTH)
    mouth = sum(rings[-1], Vector()) / 12
    hollow = [rings[-1], [mouth.lerp(p, 0.80) + (points[3] - points[5]) * 0.35 for p in rings[-1]], [points[2]]]
    part.loft(hollow, lambda co, r: weigh(3.0), LINING)


def build_arms():
    part = Part("Arms")
    right = [SHOULDER_R, (-0.222, -0.050, 0.612), (-0.292, -0.135, 0.592), (-0.350, -0.222, 0.600)]
    left = [(0.130, 0.0, 0.655), (0.222, -0.032, 0.590), (0.285, -0.080, 0.505), (0.315, -0.132, 0.425)]
    bell = [0.066, 0.076, 0.093, 0.122]

    def swing(k):
        w = smooth(0.0, 1.1, k)
        return {"Arm_R": w, "Pelvis_Cloak": 1.0 - w}

    sleeve(part, right, bell, swing, 0.075)
    sleeve(part, left, bell, lambda k: {"Pelvis_Cloak": 1.0}, 0.035)

    # A fist round the staff: each swelling is a finger.
    grip = [(-0.052, 0.0), (-0.046, 0.043), (-0.031, 0.056), (-0.016, 0.047), (0.0, 0.058), (0.016, 0.048), (0.031, 0.055), (0.048, 0.040), (0.052, 0.0)]
    fist = tube_rings([HAND + Vector((0.008, 0.006, z)) for z, _ in grip], [r for _, r in grip], 8)
    part.loft(fist, only("Arm_R"), SKIN)
    wrist = tube_rings([right[2], HAND], [0.036, 0.040], 6, start=Vector((0, 0, 1)))
    part.loft(wrist, only("Arm_R"), SKIN)
    return part.finish()


def build_left_hand():
    """A mitten hand hanging out of the left sleeve: a cage, subdivided."""
    part = Part("HandL")
    path = [(0.308, -0.116, 0.440), (0.320, -0.146, 0.372), (0.317, -0.156, 0.338)]
    rings = tube_rings(path, [0.050, 0.060, 0.030], 4, start=Vector((1, -1, 0)))
    rows = part.loft(rings, only("Pelvis_Cloak"), SKIN)
    part.face(list(rows[-1]), [(0, 0)] * 4, SKIN)
    return part.finish(subdivide=1)


def build_boots():
    """Stubby boots with an upturned toe, from a coarse cage."""
    out = []
    for name, x in (("Foot_L", FOOT_X), ("Foot_R", -FOOT_X)):
        part = Part("Boot" + name[-2:])
        # Heel to toe: distance ahead of the ankle, half width, sole, top.
        cage = [(-0.078, 0.050, -0.012, 0.120), (-0.010, 0.064, -0.016, 0.150), (0.066, 0.070, -0.014, 0.100), (0.150, 0.056, 0.006, 0.098)]
        turn = 0.10 if x > 0 else -0.10
        rows = []
        for ahead, half, low, high in cage:
            centre = Vector((x + turn * ahead, FOOT_Y - ahead, 0))
            rows.append([centre + Vector(c) for c in ((-half, 0, low), (half, 0, low), (half * 0.8, 0, high), (-half * 0.8, 0, high))])
        verts = [[part.vert(p, {name: 1.0}) for p in row] for row in rows]
        for a, b in zip(verts, verts[1:]):
            for s in range(4):
                part.face([a[s], a[(s + 1) % 4], b[(s + 1) % 4], b[s]], [(0, 0)] * 4, BOOT)
        part.face(verts[0], [(0, 0)] * 4, BOOT)
        part.face(verts[-1], [(0, 0)] * 4, BOOT)
        bmesh.ops.recalc_face_normals(part.bm, faces=part.bm.faces)
        out.append(part.finish(subdivide=1, tweak=lambda co: Vector((co.x, co.y, max(co.z, 0.0)))))
    return out


STAFF_SPINE = [(0, 0, 0), (0.014, 0.010, 0.15), (-0.014, 0.014, 0.31), (0.008, -0.004, 0.48), (0.0, 0.0, 0.60),
               (-0.018, 0.008, 0.76), (0.014, 0.014, 0.92), (-0.004, -0.004, 1.06)]
STAFF_R = [0.027, 0.034, 0.029, 0.032, 0.030, 0.031, 0.034, 0.050]
KNOTS = [(0.245, 0.9, 0.5), (0.405, 3.6, 0.55), (0.845, 5.0, 0.65)]     # height, side, size


def build_staff():
    part = Part("Staff")
    foot = Vector((HAND.x, HAND.y, 0))
    count = 16
    ks = [7.0 * i / count for i in range(count + 1)]
    path = [foot + spline(STAFF_SPINE, k) for k in ks]
    radii = [spline([(r, 0, 0) for r in STAFF_R], k).x for k in ks]

    # Three strands wound round each other, with knots pushed out of them.
    def grain(a, i):
        z = path[i].z
        turn = a - z * 6.5
        swell = sum(size * bump(z, at, 0.034) * bump(math.remainder(a - side, TAU), 0, 0.75) for at, side, size in KNOTS)
        return 1.0 + 0.17 * math.cos(3.0 * turn) + swell

    def bark(s, t, row):
        return s, t * 5.0

    rings = tube_rings(path, radii, 9, shape=grain)
    for p in rings[0]:
        p.z = 0.0
    rings.insert(0, [Vector((foot.x, foot.y, 0.0))])
    top = foot + Vector((0, 0, 1.085))
    part.loft(rings + [[top]], only("Staff"), WOOD, bark, soft=False)

    def branch(points, radii_, segments):
        n = len(points) - 1
        part.loft(tube_rings([foot + Vector(p) for p in points], radii_, segments), only("Staff"), WOOD,
                  lambda s, t, row: (s * 0.5, t * n * 0.25), soft=False)

    # A forked cradle: three uneven prongs curling over the crystal.
    for i, (a, reach) in enumerate(((0.55, 1.0), (2.75, 0.94), (4.75, 1.10))):
        def at(r, z, lean=0.0):
            return around(a + lean, r, z)
        branch([at(0.010, 1.020), at(0.058, 1.062, 0.05), at(0.098, 1.120, 0.15), at(0.108, 1.120 + 0.080 * reach, 0.28),
                at(0.082, 1.120 + 0.150 * reach, 0.42), at(0.050, 1.120 + 0.176 * reach, 0.62)],
               [0.034, 0.029, 0.023, 0.018, 0.012, 0.0], 5)
    # A broken twig on the upper knot.
    branch([around(5.0, 0.015, 0.835), around(5.0, 0.062, 0.862), around(5.15, 0.088, 0.905)], [0.021, 0.015, 0.0], 4)
    return part.finish()


def build_crystal():
    part = Part("Crystal")
    at = Vector((HAND.x, HAND.y, CRYSTAL_Z))
    half, belt, r = 0.158, 0.034, 0.080

    def ring(z):
        return [at + around(s * TAU / 6 + 0.25, r, z) for s in range(6)]

    heights = [0.02, 0.40, 0.60, 0.98]
    part.loft([[at - Vector((0, 0, half))], ring(-belt), ring(belt), [at + Vector((0, 0, half))]],
              only("Staff"), CRYSTAL, lambda s, t, row: (s, heights[row]), soft=False)
    return part.finish()


# ------------------------------------------------------------------ materials

def linear(hex_code):
    out = []
    for i in (0, 2, 4):
        c = int(hex_code[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def make_materials():
    def material(title, colour="ffffff", texture=None, glow=0.0, rough=0.9, lit=True):
        m = bpy.data.materials.new(title)
        m.use_nodes = True
        m.use_backface_culling = True       # exported as single-sided
        shader = m.node_tree.nodes["Principled BSDF"]
        shader.inputs["Base Color"].default_value = linear(colour if lit else "120826")
        shader.inputs["Roughness"].default_value = rough
        shader.inputs["Specular IOR Level"].default_value = 0.25
        if texture:
            node = m.node_tree.nodes.new("ShaderNodeTexImage")
            node.image = bpy.data.images.load(os.path.join(TEXTURES, texture), check_existing=True)
            node.interpolation = "Closest"
            m.node_tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
        if glow:
            shader.inputs["Emission Strength"].default_value = glow
            shader.inputs["Emission Color"].default_value = linear(colour)
            if texture:
                m.node_tree.links.new(node.outputs["Color"], shader.inputs["Emission Color"])
        return m

    return [material("Cloak", texture="wizard_cloak.png"),
            material("Gold", "ffd648", rough=0.45),
            material("Lining", "2b184f"),
            material("Face", "120826"),
            material("Skin", "b56e6e"),
            material("Eye", "ffc828", glow=1.0, lit=False),
            material("Wood", texture="bark.png"),
            material("Crystal", texture="crystal_facet.png", glow=0.9, rough=0.25),
            material("Boots", "2d142c", rough=0.6)]


def assemble(parts, materials):
    """Joins the parts into one skinned mesh."""
    bm = bmesh.new()
    counts = {}
    for obj in parts:
        obj.data.calc_loop_triangles()
        counts[obj.name] = len(obj.data.loop_triangles)
        bm.from_mesh(obj.data)
    mesh = bpy.data.meshes.new("Wizard")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="SHORT_EDGE")
    bm.to_mesh(mesh)
    bm.free()
    for m in materials:
        mesh.materials.append(m)
    wizard = bpy.data.objects.new("Wizard", mesh)
    bpy.context.scene.collection.objects.link(wizard)
    for bone in BONES:
        wizard.vertex_groups.new(name=bone)
    for obj in parts:
        bpy.data.objects.remove(obj)
    log("Triangles by part:", counts)
    return wizard


# ------------------------------------------------------------------ armature

def build_rig(wizard):
    base = Vector((0, 0, BRIM_Z))
    spine = [p for p, _ in HAT]
    joints = {
        "Root": (Vector((0, 0, 0)), Vector((0, 0, 0.12))),
        "Pelvis_Cloak": (Vector((0, 0, 0.660)), Vector((0, 0, 0.200))),     # hangs from the shoulders, so it swings like a bell
        "Foot_L": (Vector((FOOT_X, FOOT_Y, 0.060)), Vector((FOOT_X, FOOT_Y - 0.12, 0.060))),
        "Foot_R": (Vector((-FOOT_X, FOOT_Y, 0.060)), Vector((-FOOT_X, FOOT_Y - 0.12, 0.060))),
        "Head": (Vector((0, 0, 0.700)), base + spline(spine, 1.0)),
        "Hat_Mid": (base + spline(spine, HAT_MID_K), base + spline(spine, HAT_TIP_K)),
        "Hat_Tip": (base + spline(spine, HAT_TIP_K), base + spline(spine, 8.0)),
        "Arm_R": (SHOULDER_R, HAND),
        "Staff": (HAND, Vector((HAND.x, HAND.y, CRYSTAL_Z))),
    }
    rig = bpy.data.objects.new("WizardRig", bpy.data.armatures.new("WizardRig"))
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name in BONES:
        bone = rig.data.edit_bones.new(name)
        bone.head, bone.tail = joints[name]
        if name in PARENT:
            bone.parent = rig.data.edit_bones[PARENT[name]]
    bpy.ops.object.mode_set(mode="OBJECT")
    wizard.parent = rig
    skin = wizard.modifiers.new("Armature", "ARMATURE")
    skin.object = rig
    for pose_bone in rig.pose.bones:
        pose_bone.rotation_mode = "QUATERNION"
    return rig


def move(offset=(0, 0, 0), pitch=0.0, roll=0.0, yaw=0.0):
    """A bone's motion: offset in metres, turns in degrees about its own joint.
    +pitch nods forward, +yaw turns the front toward the left hand (+X)."""
    turn = Quaternion((0, 0, 1), math.radians(yaw)) @ Quaternion((0, 1, 0), math.radians(roll)) \
        @ Quaternion((1, 0, 0), math.radians(pitch))
    return Vector(offset), turn


def solve(rig, wizard, pose):
    """Pose in armature space to {bone: basis matrix}. Entries in `pose` are relative
    to the parent, except where the third item says "world"."""
    deltas, bases = {}, {}
    for name in BONES:
        rest = rig.data.bones[name].matrix_local
        joint = Matrix.Translation(rest.translation)
        offset, turn, *space = pose.get(name, move())
        delta = Matrix.Translation(offset) @ joint @ turn.to_matrix().to_4x4() @ joint.inverted()
        above = deltas[PARENT[name]] if name in PARENT else Matrix()
        if space:
            delta = above.inverted() @ delta
        deltas[name] = above @ delta
        bases[name] = rest.inverted() @ delta @ rest
    return bases


def grounded(points, joint, motion, clearance=0.0):
    """Shifts a motion up or down so the lowest of `points` sits at `clearance`."""
    offset, turn = motion
    low = min((joint + turn @ (p - joint)).z for p in points) + offset.z
    return offset + Vector((0, 0, clearance - low)), turn, "world"


def walk_pose(i, rig, points):
    """Pose i of 8. The left boot lands on 0, the right on 4; the head reaches on both."""
    phase, q = i / 8.0, i % 4
    turn = TAU * phase
    side = 1 if i < 4 else -1
    bones = rig.data.bones
    pose = {}
    bounce = (-0.004, -0.014, 0.008, 0.013)[q]
    pose["Pelvis_Cloak"] = move((0.010 * math.sin(turn), 0, bounce), pitch=(1.5, 4.0, 3.0, 0.5)[q],
                                roll=2.6 * math.sin(turn), yaw=-4.0 * math.cos(turn))

    # Boots: four poses on the ground sliding back at walking pace, four in the air.
    for name, at in (("Foot_L", i), ("Foot_R", (i + 4) % 8)):
        stride = (-0.170, -0.085, 0.0, 0.085, 0.170, 0.110, -0.020, -0.135)[at]
        lift = (0, 0, 0, 0, 0, 0.040, 0.058, 0.034)[at]
        pitch = (-16, 0, 0, 5, 24, 34, 10, -14)[at]
        pose[name] = grounded(points[name], bones[name].head_local, move((0, stride + 0.035, 0), pitch=pitch), lift)

    # The pigeon: reach, then hold still over the ground while the body catches up.
    reach = (0.076, 0.004, -0.072, 0.014)[q]
    offset, turned = move((0.006 * math.sin(turn), -reach, bounce * 0.5 + (-0.004, 0.0, 0.006, 0.002)[q]),
                          pitch=(7.0, 2.0, -5.0, 1.0)[q], roll=1.5 * math.sin(turn))
    pose["Head"] = (offset, turned, "world")
    # The crook trails the head, the tip a pose behind the middle.
    pose["Hat_Mid"] = move(pitch=(-7.0, 5.0, 6.0, -4.0)[q], roll=side * (1.0, 3.0, 2.0, 0.0)[q])
    pose["Hat_Tip"] = move(pitch=(-13.0, -9.0, 15.0, 9.0)[q], roll=side * (0.0, 3.0, 5.0, 3.0)[q])

    # The staff goes forward with the left boot, is planted, and is lifted on the way back.
    swing = math.cos(turn)
    pose["Arm_R"] = move(yaw=15.0 * swing, pitch=-3.0 * math.sin(turn))
    above = solve_delta(rig, pose, "Arm_R") @ bones["Staff"].head_local
    lean = move(above - bones["Staff"].head_local, pitch=(-7.0, -3.0, 2.0, 6.0, 8.0, 3.0, -3.0, -7.0)[i], roll=1.5 * math.sin(turn))
    pose["Staff"] = grounded(points["Staff"], bones["Staff"].head_local, lean, (0, 0, 0, 0, 0, 0.022, 0.034, 0.018)[i])
    return pose


def idle_pose(i, rig, points):
    """Pose i of 8: one breath, the hat settling after it. Boots and staff stay planted."""
    def breath(lag):
        return math.sin(TAU * (i - lag) / 8.0)
    return {
        "Pelvis_Cloak": move((0, 0, 0.0065 * breath(0)), pitch=0.7 * breath(1)),
        "Foot_L": (*move(), "world"), "Foot_R": (*move(), "world"),
        "Head": move((0, 0.004 * breath(1), 0.006 * breath(1)), pitch=-1.4 * breath(1)),
        "Hat_Mid": move(pitch=1.8 * breath(2), roll=0.8 * breath(2)),
        "Hat_Tip": move(pitch=3.6 * breath(3), roll=1.8 * breath(3)),
        "Arm_R": move(yaw=0.8 * breath(1)),
        "Staff": (*move(), "world"),
    }


# Cast poses. The body and head columns are move() arguments; the staff is how far the
# grip travels, its forward tilt, and the height of its foot (None leaves it in the air).
CAST_POSES = [
    # Anticipation: sink, draw the staff back, hat tipped behind.
    {"body": ((0, 0.016, -0.014), 1.5), "head": ((0, 0.030, -0.008), -5.0), "hat": (-7.0, -10.0),
     "staff": ((-0.010, 0.050, 0.0), -9.0, 0.0)},
    # Release: everything goes at the target, the hat whips back.
    {"body": ((0, -0.022, 0.006), 5.0), "head": ((0, -0.052, -0.004), 9.0), "hat": (-22.0, -36.0),
     "staff": ((0.020, -0.075, 0.185), 22.0, None)},
    # Follow-through: the crystal at its highest, the hat tip still trailing.
    {"body": ((0, -0.014, 0.010), 3.0), "head": ((0, -0.034, 0.004), 3.0), "hat": (-11.0, -38.0),
     "staff": ((0.022, -0.060, 0.235), 13.0, None)},
    # Settle: the staff comes down and the hat nods over.
    {"body": ((0, -0.004, -0.008), 1.5), "head": ((0, -0.010, -0.006), 5.0), "hat": (8.0, 15.0),
     "staff": ((0.004, -0.018, 0.0), 5.0, 0.040)},
    # Recovery: home, but for a last flick of the hat tip.
    {"body": ((0, 0, 0), 0.0), "head": ((0, 0, 0), 0.0), "hat": (-1.0, -4.0), "staff": ((0, 0, 0), 0.0, 0.0)},
]


def cast_pose(i, rig, points):
    """Pose i of 5; anything past the last is the rest pose. The boots never leave the ground."""
    pose = {"Foot_L": (*move(), "world"), "Foot_R": (*move(), "world")}
    if i >= len(CAST_POSES):
        return pose
    row = CAST_POSES[i]
    pose["Pelvis_Cloak"] = move(row["body"][0], pitch=row["body"][1])
    pose["Head"] = (*move(row["head"][0], pitch=row["head"][1]), "world")
    pose["Hat_Mid"], pose["Hat_Tip"] = (move(pitch=a) for a in row["hat"])

    offset, tilt, foot = row["staff"]
    staff = move(offset, pitch=tilt)
    if foot is not None:
        staff = grounded(points["Staff"], HAND, staff, foot)[:2]
    pose["Staff"] = (*staff, "world")
    # Swing the arm at the grip, then reach the last centimetres so the fist stays on the staff.
    grip = HAND + staff[0]
    shoulder = solve_delta(rig, pose, "Pelvis_Cloak") @ SHOULDER_R
    swing = (HAND - SHOULDER_R).rotation_difference(grip - shoulder)
    pose["Arm_R"] = (grip - SHOULDER_R - swing @ (HAND - SHOULDER_R), swing, "world")
    return pose


def solve_delta(rig, pose, name):
    """Where a chain of parent-relative motions carries a bone, in armature space."""
    chain = [name]
    while chain[-1] in PARENT:
        chain.append(PARENT[chain[-1]])
    total = Matrix()
    for bone in reversed(chain):
        joint = Matrix.Translation(rig.data.bones[bone].head_local)
        offset, turn, *_ = pose.get(bone, move())
        total = total @ Matrix.Translation(offset) @ joint @ turn.to_matrix().to_4x4() @ joint.inverted()
    return total


def animate(rig, wizard):
    points = {name: [] for name in BONES}
    for v in wizard.data.vertices:
        for g in v.groups:
            if g.weight > 0.99:
                points[BONES[g.group]].append(v.co.copy())
    rig.animation_data_create()
    actions = {}
    for title, pose_at, length, poses in (("Walk", walk_pose, CYCLE, 8), ("Idle", idle_pose, CYCLE, 8),
                                          ("Cast", cast_pose, CAST, CAST // HOLD + 1)):
        action = bpy.data.actions.new(title)
        action.use_fake_user = True
        action.use_frame_range = True
        action.use_cyclic = title != "Cast"
        action.frame_start, action.frame_end = 0, length
        rig.animation_data.action = action
        # The key on a loop's last frame repeats the first pose and closes it; the cast ends at rest.
        for i in range(length // HOLD + 1):
            bases = solve(rig, wizard, pose_at(i % poses, rig, points))
            for name, basis in bases.items():
                bone = rig.pose.bones[name]
                bone.location, bone.rotation_quaternion, _ = basis.decompose()
                if i == 1:
                    bone.location.x += NUDGE
                    bone.rotation_quaternion = Quaternion((0, 1, 0), NUDGE * 2) @ bone.rotation_quaternion
                bone.keyframe_insert("location", frame=i * HOLD, group=name)
                bone.keyframe_insert("rotation_quaternion", frame=i * HOLD, group=name)
        keys = [k for curve in action.fcurves for k in curve.keyframe_points]
        for k in keys:
            k.interpolation = "CONSTANT"
        log(f"Action {title}: {len(action.fcurves)} curves, {len(keys)} keys, all CONSTANT:",
            all(k.interpolation == "CONSTANT" for k in keys))
        actions[title] = action
    return actions


# --------------------------------------------------------------------- checks

def posed(wizard):
    deps = bpy.context.evaluated_depsgraph_get()
    obj = wizard.evaluated_get(deps)
    return [v.co.copy() for v in obj.data.vertices]


def play(rig, action, frame):
    rig.animation_data.action = action
    if action and action.slots:
        rig.animation_data.action_slot = action.slots[0]
    bpy.context.scene.frame_set(frame)


def rest(rig):
    rig.animation_data.action = None
    for bone in rig.pose.bones:
        bone.location = (0, 0, 0)
        bone.rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()


def spans(points):
    return [(round(min(p[i] for p in points), 3), round(max(p[i] for p in points), 3)) for i in range(3)]


def by_material(wizard):
    out = {}
    for f in wizard.data.polygons:
        out.setdefault(wizard.data.materials[f.material_index].name, set()).update(f.vertices)
    return out


def check_shape(wizard):
    mesh = wizard.data
    mats = by_material(wizard)
    co = [v.co for v in mesh.vertices]
    log("Triangles:", len(mesh.polygons), " vertices:", len(mesh.vertices))
    held = mats["Wood"] | mats["Crystal"]
    body = [p for i, p in enumerate(co) if i not in held]
    log("Body x/y/z:", spans(body), " staff x/y/z:", spans([co[i] for i in held]))
    skirt = [co[i] for i in mats["Cloak"] if co[i].z < 0.12]
    log("Hem x/y/z:", spans(skirt))
    top = max(p.z for p in body)
    log(f"Height {top:.3f} m, hat share {(top - BRIM_Z) / top:.1%}")
    unweighted = sum(1 for v in mesh.vertices if abs(sum(g.weight for g in v.groups) - 1.0) > 0.01)
    log("Vertices whose weights do not sum to 1:", unweighted, " most influences:", max(len(v.groups) for v in mesh.vertices))


def check_facing(wizard):
    """Looks at the wizard from all round and counts hits on the back of a face:
    those would be holes in an engine that culls."""
    tree = BVHTree.FromPolygons([v.co for v in wizard.data.vertices], [tuple(f.vertices) for f in wizard.data.polygons])
    hits, wrong = 0, {}
    for elevation in (0, 30, 55):
        for turn in range(0, 360, 30):
            toward = around(math.radians(turn), math.cos(math.radians(elevation)), math.sin(math.radians(elevation)))
            right = Vector((0, 0, 1)).cross(toward).normalized()
            up = toward.cross(right)
            for x in range(-34, 35):
                for y in range(-34, 35):
                    start = Vector((0, 0, 0.68)) + right * x * 0.022 + up * y * 0.022 + toward * 3.0
                    _, normal, face, _ = tree.ray_cast(start, -toward)
                    if face is None:
                        continue
                    hits += 1
                    if normal.dot(toward) < -0.02:
                        name = wizard.data.materials[wizard.data.polygons[face].material_index].name
                        wrong[name] = wrong.get(name, 0) + 1
    log(f"Back faces seen from outside: {sum(wrong.values())} of {hits} rays", wrong)


def check_motion(rig, wizard, actions):
    mats = by_material(wizard)
    for title, action in actions.items():
        reach, tips, lows, staff_low, boots = [], [], [], [], []
        for frame in range(0, CAST + 1 if title == "Cast" else CYCLE, HOLD):
            play(rig, action, frame)
            co = posed(wizard)
            reach.append(-rig.pose.bones["Head"].matrix.translation.y)
            tips.append(-rig.pose.bones["Hat_Tip"].tail.y)
            lows.append(min(p.z for p in co))
            staff_low.append(min(co[i].z for i in mats["Wood"]))
            boots.append(min(co[i].z for i in mats["Boots"]))
        log(f"{title}: head travel {max(reach) - min(reach):.3f} m, hat tip travel {max(tips) - min(tips):.3f} m,",
            f"lowest point {min(lows):.4f}, staff foot {['%.3f' % z for z in staff_low]}, boots {['%.3f' % z for z in boots]}")


def check_cast(rig, wizard, action):
    mats = by_material(wizard)
    rest(rig)
    still = posed(wizard)

    def middle(co):
        return Vector([(min(co[i][k] for i in mats["Crystal"]) + max(co[i][k] for i in mats["Crystal"])) / 2 for k in range(3)])

    centre = middle(still)
    bone = rig.data.bones["Staff"]
    local = bone.matrix_local.inverted() @ centre
    offset = centre - bone.head_local
    log("Crystal centre at rest, Godot Y-up model space: (%.6f, %.6f, %.6f)" % (centre.x, centre.z, -centre.y))
    log("Staff bone head at rest, Godot Y-up model space: (%.6f, %.6f, %.6f)" % (bone.head_local.x, bone.head_local.z, -bone.head_local.y))
    log("CRYSTAL OFFSET from the Staff bone head, Godot Y-up: (%.6f, %.6f, %.6f)" % (offset.x, offset.z, -offset.y))
    log("  the same point in the bone's own axes (Y along the bone): (%.6f, %.6f, %.6f)" % tuple(local))
    log("  crystal_world_position = skeleton.global_transform * skeleton.get_bone_global_pose(Staff) * offset")
    for frame in range(0, CAST + 1, HOLD):
        play(rig, action, frame)
        co = posed(wizard)
        bones = rig.pose.bones
        at = bones["Staff"].matrix @ local
        grip = (bones["Staff"].head - bones["Arm_R"].tail).length
        drift = max((a - b).length for a, b in zip(co, still))
        log(f"  Cast frame {frame:2d}: crystal lift {at.z - centre.z:+.3f}, forward {centre.y - at.y:+.3f} m,",
            f"grip lift {bones['Staff'].head.z - HAND.z:+.3f}, fist off the staff {grip:.5f},",
            f"lowest {min(p.z for p in co):+.4f}, furthest vertex from rest {drift:.5f}")


def check_glb():
    with open(GLB, "rb") as f:
        data = f.read()
    size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20:20 + size])
    log(f"wizard.glb: {len(data)} bytes, images", [i.get("name") for i in doc["images"]],
        "samplers", doc.get("samplers"), "joints", len(doc["skins"][0]["joints"]))
    for a in doc["animations"]:
        times = [doc["accessors"][s["input"]] for s in a["samplers"]]
        log(f"  {a['name']}: {len(a['channels'])} channels, interpolation", sorted({s.get("interpolation", "LINEAR") for s in a["samplers"]}),
            "keys", sorted({t["count"] for t in times}), "seconds", min(t["min"][0] for t in times), "to", max(t["max"][0] for t in times))


# --------------------------------------------------------------------- output

def export(rig, wizard):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    wizard.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_skins=True, export_animations=True,
                              export_animation_mode="ACTIONS", export_force_sampling=False,
                              export_optimize_animation_size=False, export_image_format="AUTO",
                              export_materials="EXPORT")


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

    # Midnight to the eye, a soft violet sky to the wizard.
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    seen, sky = tree.nodes["Background"], tree.nodes.new("ShaderNodeBackground")
    seen.inputs[0].default_value = linear("120a2e")
    sky.inputs[0].default_value = linear("a48ad4")
    sky.inputs[1].default_value = 0.42
    mix, path = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeLightPath")
    tree.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(sky.outputs[0], mix.inputs[1])
    tree.links.new(seen.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["World Output"].inputs[0])

    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.64, depth=0.06, location=(0, 0, -0.030))
    plinth = bpy.context.object
    bevel = plinth.modifiers.new("Bevel", "BEVEL")
    bevel.width, bevel.segments = 0.018, 2
    stone = bpy.data.materials.new("Plinth")
    stone.use_nodes = True
    stone.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = linear("3d236b")
    stone.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    plinth.data.materials.append(stone)

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 1.78
    scene.collection.objects.link(camera)
    scene.camera = camera

    lights = {}
    for name, colour, watts, size in (("Key", "ff9e2c", 85, 0.7), ("Fill", "fff0e0", 58, 1.6), ("Rim", "24c8ff", 85, 0.6)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        light.data.color = linear(colour)[:3]
        light.data.energy, light.data.size = watts, size
        scene.collection.objects.link(light)
        lights[name] = light
    glow = bpy.data.objects.new("CrystalGlow", bpy.data.lights.new("CrystalGlow", "POINT"))
    glow.data.color = linear("24c8ff")[:3]
    glow.data.energy, glow.data.shadow_soft_size = 2.2, 0.12
    scene.collection.objects.link(glow)
    return camera, lights, glow


def shoot(rig, wizard, actions):
    camera, lights, glow = studio()
    focus = Vector((0, 0, 0.65))

    def place(obj, turn, elevation, distance):
        """`turn` counts from the front (0) through the left hand (90) to the back."""
        a, e = math.radians(turn), math.radians(elevation)
        toward = around(a, math.cos(e), math.sin(e))
        obj.location = focus + toward * distance
        obj.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()

    views = [("back", 180 + 28, 30, None, 0), ("front", 30, 26, None, 0),
             ("walk", 62, 14, "Walk", 0), ("cast", 62, 14, "Cast", HOLD)]
    for title, turn, elevation, action, frame in views:
        if action:
            play(rig, actions[action], frame)
        else:
            rest(rig)
        place(camera, turn, elevation, 6.0)
        if title == "cast":     # room for the raised staff
            camera.data.ortho_scale = 2.0
            camera.location.z += 0.10
        # The rig of lights goes round with the camera: amber left, cyan behind right.
        place(lights["Key"], turn - 62, 28, 2.4)
        place(lights["Fill"], turn - 8, 42, 3.0)
        place(lights["Rim"], turn + 118, 34, 2.4)
        staff = rig.pose.bones["Staff"]
        glow.location = staff.tail + (camera.location - focus).normalized() * 0.17
        bpy.context.scene.render.filepath = os.path.join(PREVIEWS, f"wizard_{title}.png")
        bpy.ops.render.render(write_still=True)
        log("Rendered", title)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 0, CYCLE - 1
    parts = [build_cloak(), build_cowl(), build_clasp(), build_hat(), build_face(), build_arms(),
             build_left_hand(), *build_boots(), build_staff(), build_crystal()]
    wizard = assemble(parts, make_materials())
    check_shape(wizard)
    check_facing(wizard)
    rig = build_rig(wizard)
    actions = animate(rig, wizard)
    check_motion(rig, wizard, actions)
    check_cast(rig, wizard, actions["Cast"])
    log("Bones:", len(rig.data.bones), [b.name for b in rig.data.bones])
    rest(rig)
    scene.frame_set(0)
    os.makedirs(PREVIEWS, exist_ok=True)
    export(rig, wizard)
    check_glb()
    shoot(rig, wizard, actions)
    log("DONE")


if __name__ == "__main__":
    open(REPORT, "w").close()
    try:
        log("Blender", bpy.app.version_string)
        main()
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)
