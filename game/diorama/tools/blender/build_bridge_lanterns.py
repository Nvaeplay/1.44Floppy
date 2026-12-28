"""Builds bridge.glb and pedestal_lantern.glb, plus the preview panels.

All geometry is written in Godot axes, (u, y, v): u along the bridge, y up and v
downstream. Only to_blender() knows about Blender's Z-up, and the glTF exporter
turns that back into exactly the numbers written here.
"""

import math
import os
import random
import traceback

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
TEX_DIR = os.path.join(ROOT, "assets", "textures")
MODEL_DIR = os.path.join(ROOT, "assets", "models")
PANEL_DIR = os.path.join(MODEL_DIR, "previews", "_pack_b_panels")
REPORT = os.path.join(ROOT, "tools", "blender", "bridge_lanterns_report.txt")

# --- Copied from island_layout.gd ---------------------------------------------
SQ = 0.70710678
U0, U1 = -5.6 * SQ, 4.4 * SQ
DECK_HALF, WALL_OUT = 1.05, 1.24
PARAPET_U0, PARAPET_U1 = -3.55, 2.95
ARCH_U, ARCH_Y, ARCH_RU, ARCH_RY = -0.2, -1.75, 2.4, 2.10
FOOT = -2.35
PIER_V = 1.185
PIERS = [(-3.55, -1), (-1.25, -1), (1.25, -1), (-2.95, 1), (2.95, 1)]

COBBLE, BRICK, TRIM = "Mat_Cobble", "Mat_BridgeBrick", "Mat_BridgeTrim"
SLATE, IRON, PANE = "Mat_Slate", "Mat_Iron", "Mat_LanternPane"

# Texture repeats per metre, as island_builder.gd has them (trim a little finer).
DENSITY = {COBBLE: 0.46, BRICK: 0.30, TRIM: 0.34, SLATE: 0.5, IRON: 1.0, PANE: 1.0}

# The game's per-surface tints, for the previews only. The GLBs carry none.
PREVIEW_TINT = {COBBLE: (1.06, 1.02, 1.04), BRICK: (1.36, 1.30, 1.28),
                TRIM: (1.36, 1.30, 1.32), SLATE: (1.02, 0.74, 1.42)}

# Where castle_brick.png paints its joints: ten rows down the image, the first five
# repeated, each row 64 pixels long before it repeats too.
JOINTS = [(8, 24, 40, 56, 72), (0, 16, 32, 48, 64), (8, 24, 40, 56, 72),
          (8, 21.5, 39.5, 57, 72), (0, 16, 28, 47.5, 64)]
COURSE = 0.1 / DENSITY[BRICK]
# Texture point in the middle of one painted brick, and on the joint below it.
BRICK_MIDDLE, BRICK_FOOT = (8 / 128, 0.85), (8 / 128, 0.80)

UP = Vector((0, 1, 0))
lines = []


def log(text=""):
    lines.append(str(text))
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def bridge_height(u):
    end = 0.0 if u < 0 else 0.35
    t = min(max(u / (U0 if u < 0 else U1), 0.0), 1.0)
    return end + (0.72 - end) * math.cos(t * math.pi * 0.5)


def lerp(a, b, t):
    return a + (b - a) * t


def to_blender(p):
    return (p[0], -p[2], p[1])


# --- Geometry -----------------------------------------------------------------

class Part:
    """Flat-shaded polygons for one mesh object."""

    def __init__(self, name):
        self.name = name
        self.faces = []          # (points, uvs, material)
        self.paint()

    def paint(self, shift=(0.0, 0.0), origin=(0, 0, 0)):
        """Puts texture point `shift` at `origin` for the faces that follow."""
        self.shift, self.origin = shift, Vector(origin)

    def poly(self, pts, out, mat, uvs=None):
        """Adds a convex polygon, wound so that it faces `out`."""
        pts = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for i, p in enumerate(pts):
            n += p.cross(pts[(i + 1) % len(pts)])
        if n.length < 1e-9:
            return
        n.normalize()
        if n.dot(Vector(out)) < 0:
            n = -n
            pts.reverse()
            uvs = uvs[::-1] if uvs else None
        if uvs is None:
            d = DENSITY[mat]
            if abs(n.y) > 0.62:
                uvs = [((p.x - self.origin.x) * d, (self.origin.z - p.z) * d) for p in pts]
            else:
                side = UP.cross(n).normalized()
                uvs = [((p - self.origin).dot(side) * d, (p.y - self.origin.y) * d) for p in pts]
        if mat != PANE:
            uvs = [(a + self.shift[0], b + self.shift[1]) for a, b in uvs]
        self.faces.append((pts, uvs, mat))

    def loft(self, rings, mat, bottom=False, top=False):
        """Walls through a stack of matching rings; works for ledges and flares alike."""
        for lo, hi in zip(rings, rings[1:]):
            ca = sum(lo, Vector()) / len(lo)
            cb = sum(hi, Vector()) / len(hi)
            for i in range(len(lo)):
                j = (i + 1) % len(lo)
                ma, mb = (lo[i] + lo[j]) / 2 - ca, (hi[i] + hi[j]) / 2 - cb
                ma.y = mb.y = 0
                radial = (ma + mb).normalized()
                out = radial * (cb.y - ca.y) + UP * (ma.length - mb.length)
                if (hi[i] - hi[j]).length < 1e-6:
                    self.poly([lo[i], lo[j], hi[i]], out, mat)
                else:
                    self.poly([lo[i], lo[j], hi[j], hi[i]], out, mat)
        if bottom:
            self.poly(rings[0], -UP, mat)
        if top:
            self.poly(rings[-1], UP, mat)

    def stone(self, ring, v_in, v_out, bevel, mat, sides=None, both=False):
        """A dressed stone: an outline in (u, y) carried from v_in to v_out, with its
        face edges bevelled. `sides` says which outline edges need a side wall."""
        n = len(ring)
        inner = inset(ring, bevel)
        s = 1 if v_out > v_in else -1
        mid = (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)
        shoulder = v_out - s * bevel
        back = v_in + s * bevel if both else v_in
        self.poly([(p[0], p[1], v_out) for p in inner], (0, 0, s), mat)
        if both:
            self.poly([(p[0], p[1], v_in) for p in inner], (0, 0, -s), mat)
        for i in range(n):
            j = (i + 1) % n
            a, b, c, d = ring[i], ring[j], inner[j], inner[i]
            normal = Vector((b[1] - a[1], a[0] - b[0], 0)).normalized()
            if normal.x * ((a[0] + b[0]) / 2 - mid[0]) + normal.y * ((a[1] + b[1]) / 2 - mid[1]) < 0:
                normal = -normal
            for on, v0, v1, z in ((True, shoulder, v_out, s), (both, back, v_in, -s)):
                if on:
                    self.poly([(a[0], a[1], v0), (b[0], b[1], v0), (c[0], c[1], v1), (d[0], d[1], v1)],
                              normal + Vector((0, 0, z)), mat)
            if sides is None or sides[i]:
                self.poly([(a[0], a[1], back), (b[0], b[1], back), (b[0], b[1], shoulder), (a[0], a[1], shoulder)],
                          normal, mat)

    def bar(self, a, b, half, mat):
        """An upright or level square bar without end caps."""
        a, b = Vector(a), Vector(b)
        along = (b - a).normalized()
        x = UP if abs(along.y) < 0.5 else Vector((1, 0, 0))
        y = along.cross(x)
        corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        for i in range(4):
            p, q = corners[i], corners[(i + 1) % 4]
            o0, o1 = (x * p[0] + y * p[1]) * half, (x * q[0] + y * q[1]) * half
            self.poly([a + o0, a + o1, b + o1, b + o0], o0 + o1, mat)

    def tris(self):
        return sum(len(f[0]) - 2 for f in self.faces)

    def build(self, mats):
        verts, polys, uvs, index = [], [], [], []
        names = sorted({f[2] for f in self.faces})
        for pts, uv, mat in self.faces:
            # Cut to triangles here, so what is measured is what is exported.
            for i in range(1, len(pts) - 1):
                k = len(verts)
                verts += [to_blender(p) for p in (pts[0], pts[i], pts[i + 1])]
                polys.append((k, k + 1, k + 2))
                uvs += [uv[0], uv[i], uv[i + 1]]
                index.append(names.index(mat))
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], polys)
        for n in names:
            mesh.materials.append(mats[n])
        layer = mesh.uv_layers.new(name="UVMap")
        for k, uv in enumerate(uvs):
            layer.data[k].uv = uv
        mesh.polygons.foreach_set("material_index", index)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj


def inset(ring, d):
    """A convex outline moved in by d on every side."""
    n = len(ring)
    cx, cy = sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n
    edges = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        size = math.hypot(dx, dy)
        nx, ny = -dy / size, dx / size
        if nx * (cx - a[0]) + ny * (cy - a[1]) < 0:
            nx, ny = -nx, -ny
        edges.append((nx, ny, nx * a[0] + ny * a[1] + d))
    out = []
    for i in range(n):
        a, b = edges[i - 1], edges[i]
        det = a[0] * b[1] - a[1] * b[0]
        out.append(((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det))
    return out


def rect(cu, cv, hu, hv, y, chamfer=0.0):
    if chamfer <= 0:
        pts = [(-hu, -hv), (hu, -hv), (hu, hv), (-hu, hv)]
    else:
        c = chamfer
        pts = [(-hu + c, -hv), (hu - c, -hv), (hu, -hv + c), (hu, hv - c),
               (hu - c, hv), (-hu + c, hv), (-hu, hv - c), (-hu, -hv + c)]
    return [Vector((cu + p[0], y, cv + p[1])) for p in pts]


def turned(cu, cv, levels, sides):
    """Rings for a turned shape, from (radius, height) pairs."""
    return [[Vector((cu + r * math.cos(i * math.tau / sides), y, cv + r * math.sin(i * math.tau / sides)))
             for i in range(sides)] for r, y in levels]


# The four sides of a square thing, as (across, outward) directions.
SIDES = [(Vector((1, 0, 0)), Vector((0, 0, 1))), (Vector((0, 0, -1)), Vector((1, 0, 0))),
         (Vector((-1, 0, 0)), Vector((0, 0, -1))), (Vector((0, 0, 1)), Vector((-1, 0, 0)))]


def temple_roof(part, at, profile, cuts, upturn, flare, inner, thick, rib=0.0):
    """A square roof with sagging slopes and upturned corners. `profile` runs from the
    eave to the top as (half width, height)."""
    eave = profile[0][0]
    d = DENSITY[SLATE]

    def point(side, s, w, y):
        across, out = side
        t = (w / eave) ** 3
        reach = w * (1 + flare * abs(s) ** 3 * t)
        return at + across * (s * reach) + out * reach + UP * (y + upturn * abs(s) ** 2.4 * t)

    steps = [-1 + 2 * i / cuts for i in range(cuts + 1)]
    for side in SIDES:
        along = 0.0
        for (w0, y0), (w1, y1) in zip(profile, profile[1:]):
            size = math.hypot(w1 - w0, y1 - y0)
            hint = side[1] * (y1 - y0) + UP * (w0 - w1)
            for s0, s1 in zip(steps, steps[1:]):
                a, b = point(side, s0, w0, y0), point(side, s1, w0, y0)
                c, e = point(side, s1, w1, y1), point(side, s0, w1, y1)
                ta, tb = (s0 * w0 * d, along * d), (s1 * w0 * d, along * d)
                tc, te = (s1 * w1 * d, (along + size) * d), (s0 * w1 * d, (along + size) * d)
                # The fold runs towards the corner, so each hip stays crisp.
                if s0 < 0:
                    part.poly([a, b, c], hint, SLATE, [ta, tb, tc])
                    part.poly([a, c, e], hint, SLATE, [ta, tc, te])
                else:
                    part.poly([a, b, e], hint, SLATE, [ta, tb, te])
                    part.poly([b, c, e], hint, SLATE, [tb, tc, te])
            along += size
        w0, y0 = profile[0]
        for s0, s1 in zip(steps, steps[1:]):
            a, b = point(side, s0, w0, y0), point(side, s1, w0, y0)
            a2, b2 = a - UP * thick, b - UP * thick
            part.poly([a, b, b2, a2], side[1], SLATE)
            c = at + side[0] * (s1 * inner) + side[1] * inner + UP * (y0 - thick)
            e = at + side[0] * (s0 * inner) + side[1] * inner + UP * (y0 - thick)
            part.poly([a2, b2, c], -UP, SLATE)
            part.poly([a2, c, e], -UP, SLATE)
        if rib:
            # A rolled ridge down the hip, ending in a lifted tip.
            hip = [point(side, 1.0, w, y) for w, y in profile]
            corner = (side[0] + side[1]).normalized()
            wing = (side[0] - side[1]).normalized()
            hip.insert(0, hip[0] + corner * rib * 0.7 + UP * rib * 0.8)
            # The slates fall away on both sides, so the ridge reaches down to meet them.
            steep = [abs((y1 - y0) / (w1 - w0)) for (w0, y0), (w1, y1) in zip(profile, profile[1:])]
            drop = [0.0] + [rib * (0.4 + 0.75 * max(steep[max(i - 1, 0):i + 1])) for i in range(len(profile))]
            foot = {k: [p + wing * k * rib - UP * h for p, h in zip(hip, drop)] for k in (-1, 1)}
            crest = [p + UP * rib * 1.2 for p in hip]
            for i in range(len(hip) - 1):
                for k in (-1, 1):
                    part.poly([foot[k][i], foot[k][i + 1], crest[i + 1], crest[i]],
                              wing * k + UP * 0.6 + corner * 0.2, TRIM)
            part.poly([foot[-1][0], foot[1][0], crest[0]], corner, TRIM)
            part.poly([foot[-1][0], foot[1][0], foot[1][1], foot[-1][1]], corner - UP, TRIM)


def pointed_head(part, corner_l, corner_r, drop, rise, out, mat):
    """Two curved plates that turn a square pane top into a pointed arch."""
    middle = (corner_l + corner_r) / 2
    top = middle - UP * rise
    for a in (corner_l, corner_r):
        low = a - UP * drop
        bulge = low.lerp(top, 0.5).lerp(a, 0.24)
        part.poly([a, low, bulge], out, mat)
        part.poly([a, bulge, top], out, mat)
        part.poly([a, top, middle], out, mat)


# --- The bridge ---------------------------------------------------------------

def arch_point(a, extra=0.0):
    return (ARCH_U - math.cos(a) * (ARCH_RU + extra), ARCH_Y + math.sin(a) * (ARCH_RY + extra))


def clear_of_arch(u, y, w, h):
    """True if a u, y box stays outside the ring of voussoirs."""
    return all(math.hypot((x - ARCH_U) / (ARCH_RU + 0.32), max(z - ARCH_Y, 0) / (ARCH_RY + 0.32)) >= 1.0
               for x in (u, u + w) for z in (y, y + h))


def build_bridge():
    body, glow = Part("BridgeBody"), Part("BridgeLanternGlow")
    rng = random.Random(1440)

    def shuffle():
        body.paint((rng.random(), rng.random()))

    # Roadway: strips that share the crown, where the two curves meet.
    cuts = [lerp(U0, 0.0, i / 16) for i in range(16)] + [lerp(0.0, U1, i / 12) for i in range(13)]
    for a, b in zip(cuts, cuts[1:]):
        ya, yb = bridge_height(a), bridge_height(b)
        body.poly([(a, ya, -WALL_OUT), (b, yb, -WALL_OUT), (b, yb, WALL_OUT), (a, ya, WALL_OUT)], UP, COBBLE)

    # Flanks and soffit share the voussoirs' joints, so the arch has no cracks.
    stones = 21
    joints = [math.pi * i / stones for i in range(stones + 1)]
    arc, d = 0.0, DENSITY[BRICK]
    for a0, a1 in zip(joints, joints[1:]):
        p, q = arch_point(a0), arch_point(a1)
        size = math.dist(p, q)
        body.poly([(p[0], p[1], -WALL_OUT), (q[0], q[1], -WALL_OUT), (q[0], q[1], WALL_OUT), (p[0], p[1], WALL_OUT)],
                  (ARCH_U - (p[0] + q[0]) / 2, ARCH_Y - (p[1] + q[1]) / 2, 0), BRICK,
                  [(-WALL_OUT * d, arc * d), (-WALL_OUT * d, (arc + size) * d),
                   (WALL_OUT * d, (arc + size) * d), (WALL_OUT * d, arc * d)])
        arc += size
    left, right = ARCH_U - ARCH_RU, ARCH_U + ARCH_RU
    west = [lerp(U0, left, i / 5) for i in range(6)]
    east = [lerp(right, U1, i / 4) for i in range(5)]
    columns = [((a, FOOT), (b, FOOT)) for us in (west, east) for a, b in zip(us, us[1:])]
    columns += [(arch_point(a), arch_point(b)) for a, b in zip(joints, joints[1:])]
    for s in (-1, 1):
        v = WALL_OUT * s
        for p, q in columns:
            body.poly([(p[0], p[1], v), (q[0], q[1], v), (q[0], bridge_height(q[0]), v), (p[0], bridge_height(p[0]), v)],
                      (0, 0, s), BRICK)
    for u, top, out in ((U0, 0.0, -1), (left, ARCH_Y, 1), (right, ARCH_Y, -1), (U1, 0.35, 1)):
        body.poly([(u, FOOT, -WALL_OUT), (u, FOOT, WALL_OUT), (u, top, WALL_OUT), (u, top, -WALL_OUT)], (out, 0, 0), BRICK)
    for a, b in ((U0, left), (right, U1)):
        body.poly([(a, FOOT, -WALL_OUT), (b, FOOT, -WALL_OUT), (b, FOOT, WALL_OUT), (a, FOOT, WALL_OUT)], -UP, BRICK)

    for s in (-1, 1):
        # Voussoirs, long and short by turns, about a tall keystone.
        for i in range(stones):
            key, long = i == stones // 2, i % 2 == 0
            depth, proud = (0.37, 1.372) if key else (0.29, 1.335) if long else (0.24, 1.322)
            splay = 0.03 if key else 0.0
            a0, a1 = joints[i], joints[i + 1]
            ring = [arch_point(a0), arch_point(a1), arch_point(a1 + splay, depth), arch_point(a0 - splay, depth)]
            shuffle()
            body.stone(ring, WALL_OUT * s, proud * s, 0.024, TRIM, [True, long or key, True, long or key])
        # Footings under the springers.
        for a, b in ((left - 0.33, left), (right, right + 0.33)):
            shuffle()
            body.stone([(a, FOOT), (b, FOOT), (b, ARCH_Y), (a, ARCH_Y)], WALL_OUT * s, 1.355 * s, 0.03, TRIM)

        # Some of the painted bricks stand proud of the flank, so it catches light unevenly.
        body.paint()
        for row in range(-3, 8):
            y0, y1 = -(row + 1) * COURSE + 0.018, -row * COURSE - 0.018
            for repeat in range(-3, 3):
                for a, b in zip(JOINTS[row % 5], JOINTS[row % 5][1:]):
                    u0, u1 = sorted(s * (x + repeat * 64) / 128 / DENSITY[BRICK] for x in (a, b))
                    u0, u1 = u0 + 0.018, u1 - 0.018
                    jut = rng.uniform(0.02, 0.036)
                    if rng.random() > 0.42 or u0 < U0 or u1 > U1 or y0 < FOOT:
                        continue
                    if y1 > min(bridge_height(u0), bridge_height(u1)) - 0.15 or not clear_of_arch(u0, y0, u1 - u0, y1 - y0):
                        continue
                    if any(side == s and u0 < pu + 0.18 and u1 > pu - 0.18 for pu, side in PIERS):
                        continue
                    body.stone([(u0, y0), (u1, y0), (u1, y1), (u0, y1)],
                               WALL_OUT * s, (WALL_OUT + jut) * s, jut, BRICK, [False] * 4)

        # String course: a moulding swept along under the parapet.
        body.paint()
        mould = [(1.24, -0.155), (1.275, -0.125), (1.305, -0.115), (1.305, -0.055), (1.24, -0.015)]
        runs = [lerp(U0, U1, i / 16) for i in range(17)]
        for a, b in zip(runs, runs[1:]):
            ya, yb = bridge_height(a), bridge_height(b)
            for (v0, h0), (v1, h1) in zip(mould, mould[1:]):
                body.poly([(a, ya + h0, v0 * s), (b, yb + h0, v0 * s), (b, yb + h1, v1 * s), (a, ya + h1, v1 * s)],
                          (0, v0 - v1, (h1 - h0) * s), TRIM)
        for u, out in ((U0, -1), (U1, 1)):
            body.poly([(u, bridge_height(u) + h, v * s) for v, h in mould], (out, 0, 0), TRIM)

        # Parapet: bevelled blocks under coping stones of two heights.
        blocks = 15
        for i in range(blocks):
            a, b = (lerp(PARAPET_U0, PARAPET_U1, k / blocks) for k in (i, i + 1))
            ya, yb = bridge_height(a), bridge_height(b)
            body.paint(BRICK_MIDDLE, ((a + b) / 2, (ya + yb) / 2 + 0.11, 0))
            body.stone([(a, ya - 0.045), (b, yb - 0.045), (b, yb + 0.26), (a, ya + 0.26)],
                       DECK_HALF * s, (WALL_OUT + 0.004) * s, 0.016, BRICK, [False, i == blocks - 1, False, i == 0], both=True)
            # Only the tall stones show their ends; both sides of the wall end on one.
            tall = i % 2 == 0
            rise = 0.25 + (0.14 if tall else 0.075) + rng.uniform(-0.008, 0.008)
            shuffle()
            body.stone([(a, ya + 0.245), (b, yb + 0.245), (b, yb + rise), (a, ya + rise)],
                       1.022 * s, 1.268 * s, 0.024, TRIM, [True, tall, True, tall], both=True)
        # A plain end block where no lantern closes the wall.
        u = PARAPET_U1 if s < 0 else PARAPET_U0
        y = bridge_height(u)
        shuffle()
        body.loft([rect(u, 1.145 * s, hu, hv, y + h) for hu, hv, h in
                   ((0.13, 0.135, -0.16), (0.13, 0.135, 0.34), (0.15, 0.15, 0.36), (0.15, 0.15, 0.41), (0.09, 0.09, 0.455))],
                  TRIM, bottom=True, top=True)

    for u, s in PIERS:
        lantern_pier(body, glow, u, s)
    return body, glow


def lantern_pier(body, glow, u, s):
    v = PIER_V * s
    deck = bridge_height(u)
    top = deck + 0.46
    hu, hv, cut = 0.18, 0.168, 0.016
    joint = deck + 0.10
    body.paint(BRICK_FOOT, (u, joint, v))
    if abs(u) > 2.0:
        # Coursed down to the bank, with a groove at every joint.
        rings = [rect(u, v, hu, hv, FOOT)]
        courses = int((joint - FOOT - 0.05) / COURSE)
        for k in range(courses, -1, -1):
            y = joint - k * COURSE
            rings += [rect(u, v, hu, hv, y - cut), rect(u, v, hu - cut, hv - cut, y), rect(u, v, hu, hv, y + cut)]
    else:
        # Carried on a corbel that rests on the arch ring.
        rings = [rect(u, s * 1.25, 0.07, 0.05, deck - 0.44), rect(u, s * 1.262, 0.11, 0.075, deck - 0.36),
                 rect(u, s * 1.268, 0.12, 0.085, deck - 0.33), rect(u, v, hu, hv, deck - 0.20),
                 rect(u, v, hu, hv, joint - cut), rect(u, v, hu - cut, hv - cut, joint),
                 rect(u, v, hu, hv, joint + cut)]
    body.loft(rings + [rect(u, v, hu, hv, top)], BRICK, bottom=True)
    body.loft([rect(u, v, hu + w, hv + w, top + h, 0.03) for w, h in
               ((-0.01, -0.035), (0.026, 0.005), (0.026, 0.045), (-0.012, 0.075))], TRIM, bottom=True, top=True)

    # Lantern: the glass is centred 0.31 above the shaft, where the lamps already hang.
    at = Vector((u, top, v))
    glow.loft([rect(u, v, w, w, top + h) for w, h in ((0.145, 0.072), (0.145, 0.10), (0.118, 0.13))], IRON, top=True)
    glow.loft([rect(u, v, w, w, top + h) for w, h in ((0.118, 0.485), (0.142, 0.505), (0.142, 0.535))], IRON, bottom=True)
    w, y0, y1 = 0.108, 0.125, 0.495
    for across, out in SIDES:
        q = [at + across * x * w + out * w + UP * y for x, y in ((-1, y0), (1, y0), (1, y1), (-1, y1))]
        glow.poly(q, out, PANE, [(0, 0), (1, 0), (1, 1), (0, 1)])
        lift = out * 0.007
        pointed_head(glow, q[3] + lift, q[2] + lift, 0.10, 0.025, out, IRON)
        corner = at + (across + out) * 0.113
        glow.bar(corner + UP * 0.12, corner + UP * 0.50, 0.017, IRON)
    temple_roof(body, at, [(0.186, 0.535), (0.140, 0.575), (0.088, 0.655), (0.046, 0.755), (0.022, 0.84)],
                4, 0.055, 0.03, 0.12, 0.018)
    body.loft(turned(u, v, [(0.022, top + 0.825), (0.044, top + 0.865), (0.020, top + 0.90), (0.0, top + 1.03)], 6), TRIM)


# --- The pedestal lantern -----------------------------------------------------

def build_pedestal():
    body, glow = Part("PedestalBody"), Part("PedestalLanternGlow")

    def tier(levels, chamfer, **caps):
        body.loft([rect(0, 0, w, w, y, chamfer) for w, y in levels], TRIM, **caps)

    tier([(0.560, -0.15), (0.560, 0.055), (0.525, 0.095)], 0.045, bottom=True, top=True)
    body.paint((0.37, 0.21))
    tier([(0.465, 0.095), (0.465, 0.190), (0.432, 0.225)], 0.04, top=True)
    body.paint((0.11, 0.63))
    tier([(0.375, 0.225), (0.375, 0.285), (0.300, 0.365), (0.300, 0.385)], 0.03, top=True)

    # Column: tapered, with a pointed niche sunk into each side.
    body.paint()
    y0, y1, w0, w1 = 0.38, 0.775, 0.285, 0.238
    niche = [(-0.135, 0.43), (-0.135, 0.585), (-0.112, 0.645), (-0.065, 0.695), (0, 0.735),
             (0.065, 0.695), (0.112, 0.645), (0.135, 0.585), (0.135, 0.43)]
    for across, out in SIDES:
        def at(a, y, sunk=0.0):
            return across * a + UP * y + out * (lerp(w0, w1, (y - y0) / (y1 - y0)) - sunk)
        bl, br, tl, tr = at(-w0, y0), at(w0, y0), at(-w1, y1), at(w1, y1)
        rim = [at(*p) for p in niche]
        deep = [at(p[0] * 0.90, lerp(0.57, p[1], 0.93), 0.05) for p in niche]
        body.poly([bl, br, rim[8], rim[0]], out, BRICK)
        for corner, foot, run in ((tl, bl, rim[:5]), (tr, br, rim[:3:-1])):
            fan = [foot] + run + [at(0, y1)]
            for p, q in zip(fan, fan[1:]):
                body.poly([corner, p, q], out, BRICK)
        middle = at(0, 0.57)
        for i in range(9):
            j = (i + 1) % 9
            body.poly([rim[i], rim[j], deep[j], deep[i]], middle - (rim[i] + rim[j]) / 2 + out * 0.05, TRIM)
        body.poly(deep, out, BRICK)
        # A raised lozenge inside the niche.
        gem = [at(0, 0.485, 0.051), at(0.055, 0.565, 0.051), at(0, 0.645, 0.051), at(-0.055, 0.565, 0.051)]
        for i in range(4):
            p, q = gem[i], gem[(i + 1) % 4]
            body.poly([p, q, at(0, 0.565, 0.018)], (p + q) / 2 - at(0, 0.565, 0.09), TRIM)

    body.paint((0.52, 0.08))
    tier([(0.232, 0.745), (0.268, 0.760), (0.268, 0.785), (0.300, 0.815), (0.375, 0.845), (0.420, 0.855),
          (0.420, 0.905), (0.385, 0.935)], 0.03, bottom=True, top=True)

    # Chamber: two tall lights a side, in an iron cage. The glass is centred at 1.30.
    def cage(levels, **caps):
        glow.loft([rect(0, 0, w, w, y) for w, y in levels], IRON, **caps)

    cage([(0.335, 0.934), (0.335, 0.965), (0.300, 0.995)], top=True)
    cage([(0.300, 1.605), (0.325, 1.625), (0.325, 1.650)], bottom=True, top=True)
    w, g0, g1 = 0.275, 0.99, 1.61
    for across, out in SIDES:
        for a, b in ((-w, 0.0), (0.0, w)):
            q = [across * x + out * w + UP * y for x, y in ((a, g0), (b, g0), (b, g1), (a, g1))]
            glow.poly(q, out, PANE, [(0, 0), (1, 0), (1, 1), (0, 1)])
            pointed_head(glow, q[3] + out * 0.011, q[2] + out * 0.011, 0.17, 0.035, out, IRON)
        glow.bar(out * w + UP * g0, out * w + UP * g1, 0.019, IRON)
        glow.bar(out * w - across * w + UP * 1.30, out * w + across * w + UP * 1.30, 0.012, IRON)
        corner = (across + out) * 0.283
        glow.bar(corner + UP * 0.985, corner + UP * 1.615, 0.029, IRON)

    # Stone wall plate, then the roof: shingle courses with a small lip at each.
    body.paint((0.2, 0.7))
    tier([(0.315, 1.650), (0.360, 1.670), (0.360, 1.705)], 0.02, bottom=True, top=True)
    body.paint()

    def shingled(points, lip):
        out = [points[0]]
        for r, y in points[1:-1]:
            out += [(r, y), (r + lip, y + lip * 0.35)]
        return out + [points[-1]]

    centre = Vector((0, 0, 0))
    temple_roof(body, centre, shingled([(0.490, 1.715), (0.375, 1.765), (0.270, 1.850), (0.185, 1.965)], 0.014),
                6, 0.105, 0.05, 0.33, 0.028, rib=0.024)
    tier([(0.165, 1.945), (0.165, 2.015), (0.185, 2.030)], 0.02, top=True)
    temple_roof(body, centre, shingled([(0.262, 2.045), (0.165, 2.095), (0.090, 2.190), (0.034, 2.330)], 0.010),
                4, 0.070, 0.05, 0.16, 0.022, rib=0.017)
    body.loft(turned(0, 0, [(0.036, 2.315), (0.066, 2.335), (0.030, 2.360), (0.062, 2.405), (0.054, 2.440),
                            (0.022, 2.465), (0.0, 2.60)], 8), TRIM)
    return body, glow


# --- Checks -------------------------------------------------------------------

def tree_of(parts, only=None):
    verts, faces = [], []
    for part in parts:
        for pts, _, mat in part.faces:
            if only and mat != only:
                continue
            for i in range(1, len(pts) - 1):
                k = len(verts)
                verts += [pts[0], pts[i], pts[i + 1]]
                faces.append((k, k + 1, k + 2))
    return BVHTree.FromPolygons(verts, faces)


def log_back_faces(parts, box, seed, low):
    """Looks in at points of `box` from all round, and counts triangles met on their back."""
    tree = tree_of(parts)
    rng = random.Random(seed)
    hits, bad = 0, []
    for _ in range(20000):
        a, h = rng.uniform(0, math.tau), rng.uniform(low, 0.98)
        flat = math.sqrt(1 - h * h)
        away = Vector((flat * math.cos(a), h, flat * math.sin(a)))
        at, n, _, _ = tree.ray_cast(Vector([rng.uniform(*b) for b in box]) + away * 20, -away)
        if at is None:
            continue
        hits += 1
        if n.dot(away) < -1e-4:
            bad.append(tuple(round(c, 3) for c in at))
    log(f"rays that met a back face: {len(bad)} of {hits}  {bad[:12]}")


def log_size(body, glow):
    log(f"triangles: {body.tris()} + {glow.tris()} = {body.tris() + glow.tris()}")
    pts = [p for part in (body, glow) for f in part.faces for p in f[0]]
    for name, i in (("u (x)", 0), ("y", 1), ("v (z)", 2)):
        log(f"{name}: {min(p[i] for p in pts):+.4f} .. {max(p[i] for p in pts):+.4f}")
    return pts


def report_bridge(body, glow):
    pts = log_size(body, glow)
    log(f"max |v|: {max(abs(p.z) for p in pts):.4f}")
    tree = tree_of([body], COBBLE)
    worst = 0.0
    log("deck samples (u: mesh y, layout y, worst error over v = -1.05, 0, 1.05):")
    for i in range(25):
        u = min(max(lerp(U0, U1, i / 24), U0 + 1e-5), U1 - 1e-5)
        want, err = bridge_height(u), 0.0
        for v in (-1.05, 0.0, 1.05):
            hit = tree.ray_cast(Vector((u, 5, v)), Vector((0, -1, 0)))[0]
            err = max(err, abs(hit.y - want))
        worst = max(worst, err)
        log(f"  {u:+.4f}: {hit.y:.5f}  {want:.5f}  {err:.6f}")
    log(f"max deck error: {worst:.6f} m")
    panes = [f for f in glow.faces if f[2] == PANE]
    for k, (u, s) in enumerate(PIERS):
        c = sum((p for f in panes[k * 4:k * 4 + 4] for p in f[0]), Vector()) / 16
        log(f"pier {k + 1}: wanted ({u:+.2f}, {PIER_V * s:+.3f})  glass centre x {c.x:+.4f}, y {c.y:.4f}, z {c.z:+.4f}")
    log_back_faces([body, glow], ((U0, U1), (-1.9, 1.6), (-1.3, 1.3)), 1, 0.02)


def report_pedestal(body, glow):
    pts = log_size(body, glow)
    glass = [p.y for f in glow.faces if f[2] == PANE for p in f[0]]
    log(f"max radius: {max(math.hypot(p.x, p.z) for p in pts):.4f}")
    log(f"flame centre y: {(min(glass) + max(glass)) / 2:.4f}")
    log_back_faces([body, glow], ((-0.5, 0.5), (-0.1, 2.5), (-0.5, 0.5)), 2, -0.5)


# --- Materials, export, previews ----------------------------------------------

def srgb(code):
    c = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def make_materials():
    mats = {}
    for name, image in ((COBBLE, "cobble"), (BRICK, "castle_brick"), (TRIM, "cliff_stone"),
                        (SLATE, "castle_brick"), (IRON, None), (PANE, "lantern_pane")):
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 1.0
        bsdf.inputs["Metallic"].default_value = 0.0
        if image is None:
            bsdf.inputs["Base Color"].default_value = (*srgb("#1E103B"), 1)
        else:
            tex = nodes.new("ShaderNodeTexImage")
            tex.name = "Paint"
            tex.image = bpy.data.images.load(os.path.join(TEX_DIR, image + ".png"), check_existing=True)
            tex.interpolation = "Closest"
            links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            if name == PANE:
                links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
                bsdf.inputs["Emission Strength"].default_value = 1.0
        mats[name] = mat
    return mats


def export(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = os.path.join(MODEL_DIR, name)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT",
                              export_image_format="AUTO", export_animations=False)
    log(f"exported {name}: {os.path.getsize(path)} bytes")


def set_up_studio(mats):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "Standard"
    for name, tint in PREVIEW_TINT.items():
        nodes, links = mats[name].node_tree.nodes, mats[name].node_tree.links
        mul = nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = tint
        links.new(nodes["Paint"].outputs["Color"], mul.inputs[0])
        links.new(mul.outputs[0], nodes["Principled BSDF"].inputs["Base Color"])

    # The camera sees the plain backdrop; the model gets a soft violet fill.
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    nodes, links = world.node_tree.nodes, world.node_tree.links
    seen = nodes["Background"]
    seen.inputs["Color"].default_value = (*srgb("#120A2E"), 1)
    fill = nodes.new("ShaderNodeBackground")
    fill.inputs["Color"].default_value = (*srgb("#9E8CFF"), 1)
    fill.inputs["Strength"].default_value = 0.95
    path, mix = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(fill.outputs[0], mix.inputs[1])
    links.new(seen.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.type = "ORTHO"
    camera.data.clip_end = 200
    scene.collection.objects.link(camera)
    scene.camera = camera
    suns = []
    for color, power in (("#FFB850", 7.5), ("#5CE8FF", 5.0)):
        light = bpy.data.lights.new("Sun", "SUN")
        light.color, light.energy, light.angle = srgb(color), power, 0.09
        suns.append(bpy.data.objects.new("Sun", light))
        scene.collection.objects.link(suns[-1])
    return camera, suns


def shoot(studio, name, target, away, scale):
    """Renders one panel, looking at `target` from the direction `away` (both Godot axes)."""
    camera, (key, rim) = studio
    target, away = Vector(to_blender(target)), Vector(to_blender(away)).normalized()
    camera.location = target + away * 30
    camera.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler()
    camera.data.ortho_scale = scale
    flat = Vector((away.x, away.y, 0)).normalized()
    right = Vector((-flat.y, flat.x, 0))
    for sun, at in ((key, flat * 0.75 - right + Vector((0, 0, 0.95))),
                    (rim, right - flat * 0.15 + Vector((0, 0, 0.55)))):
        sun.rotation_euler = (-at).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = os.path.join(PANEL_DIR, name + ".png")
    bpy.ops.render.render(write_still=True)
    log(f"rendered {name}")


def add_flames(spots, power):
    made = []
    for p in spots:
        light = bpy.data.lights.new("Flame", "POINT")
        light.color, light.energy, light.shadow_soft_size = srgb("#FFA030"), power, 0.05
        made.append(bpy.data.objects.new("Flame", light))
        made[-1].location = to_blender(p)
        bpy.context.scene.collection.objects.link(made[-1])
    return made


def main():
    log(f"Blender {bpy.app.version_string}")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(PANEL_DIR, exist_ok=True)
    mats = make_materials()

    log("\n== bridge.glb ==")
    bridge = build_bridge()
    report_bridge(*bridge)
    bridge_objs = [p.build(mats) for p in bridge]
    export(bridge_objs, "bridge.glb")

    log("\n== pedestal_lantern.glb ==")
    pedestal = build_pedestal()
    report_pedestal(*pedestal)
    pedestal_objs = [p.build(mats) for p in pedestal]
    export(pedestal_objs, "pedestal_lantern.glb")

    log("\n== previews ==")
    studio = set_up_studio(mats)
    for o in pedestal_objs:
        o.hide_render = True
    # Lamps hang just off the glass over the deck, as island_builder.gd places them.
    flames = add_flames([(u, bridge_height(u) + 0.77, (PIER_V - 0.30) * s) for u, s in PIERS], 16)
    middle = (-0.42, -0.15, 0.0)
    shoot(studio, "bridge_1", middle, (-0.75, 0.80, 1.0), 8.3)
    shoot(studio, "bridge_2", middle, (-0.75, 0.62, -1.0), 8.3)
    shoot(studio, "bridge_3", middle, (0, 0.04, 1), 7.6)
    shoot(studio, "bridge_4", (2.72, 0.72, 1.18), (-0.55, 0.42, 1.0), 2.0)
    for o in bridge_objs + flames:
        o.hide_render = True
    for o in pedestal_objs:
        o.hide_render = False
    add_flames([(0.42, 1.30, 0.42), (-0.42, 1.30, -0.42)], 9)
    shoot(studio, "pedestal_1", (0, 1.20, 0), (-0.8, 0.72, 1.0), 3.15)
    shoot(studio, "pedestal_2", (0, 1.20, 0), (0.7, 0.45, -1.0), 3.15)
    shoot(studio, "pedestal_3", (0, 1.22, 0), (0, 0.03, 1), 3.05)
    shoot(studio, "pedestal_4", (0, 1.45, 0), (-0.55, 0.22, 1.0), 1.5)
    log("\nDONE")


try:
    main()
except Exception:
    log("\nFAILED\n" + traceback.format_exc())
    raise
