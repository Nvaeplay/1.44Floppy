"""Gothic multi-spire castle: masonry, roofs, glowing windows and doorway. Blender 4.5 LTS, headless.

Run through ../run_blender.ps1, then `python stitch_previews.py castle`.
Writes assets/models/castle.glb and the preview views; progress goes to
castle_report.txt next to this file.

Everything below is laid out in the game's own axes, so the numbers can be checked
against island_layout.gd: x right, y up, z toward the viewer, in metres from world
(7.0, 1.85, -8.1), which is the terrace under the castle. Only gl() knows Blender's.
"""
import json
import math
import os
import struct
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

OUT = os.path.dirname(os.path.abspath(__file__))
TEXTURES = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "textures"))
MODELS = os.path.normpath(os.path.join(OUT, "..", "..", "assets", "models"))
PREVIEWS = os.path.join(MODELS, "previews")
REPORT = os.path.join(OUT, "castle_report.txt")
GLB = os.path.join(MODELS, "castle.glb")

TAU = math.tau
UP = Vector((0, 1, 0))
FRONT, BACK, LEFT, RIGHT = Vector((0, 0, 1)), Vector((0, 0, -1)), Vector((-1, 0, 0)), Vector((1, 0, 0))
FOOT = -0.30            # how far the foundations go into the rock
EIGHTH = math.pi / 8    # turns an octagon so its flats face the axes

# From island_layout.gd: x0, z0, x1, z1, wall height; and x, z, radius, wall height.
ORIGIN = Vector((7.0, 1.85, -8.1))
WORLD_BLOCKS = {"gate": (5.72, -7.95, 7.08, -6.75, 2.75), "keep": (5.95, -9.15, 8.75, -7.45, 3.25),
                "east": (7.38, -8.0, 8.92, -7.12, 1.75), "west": (4.62, -8.5, 5.80, -7.40, 1.60)}
WORLD_TOWERS = [(7.35, -8.35, 0.74, 5.1), (4.72, -7.36, 0.44, 2.7), (9.12, -7.30, 0.44, 2.4),
                (8.85, -8.95, 0.44, 4.0), (5.20, -8.95, 0.44, 3.5)]
BLOCKS = {k: (a - ORIGIN.x, b - ORIGIN.z, c - ORIGIN.x, d - ORIGIN.z, h) for k, (a, b, c, d, h) in WORLD_BLOCKS.items()}
TOWERS = [(x - ORIGIN.x, z - ORIGIN.z, r, h) for x, z, r, h in WORLD_TOWERS]

DOOR_X, DOOR_Z = 6.4 - ORIGIN.x, -6.75 - ORIGIN.z
DOOR_HALF, DOOR_SPRING = 0.44, 1.02
DOOR_DEEP = 0.12        # the planks sit this far behind the wall face

BRICK, TRIM, SLATE, SLATE_TRIM, IRON, GOLD, WINDOW, DOOR_DARK, DOOR_LIT, DOOR_HOT = (
    "Mat_CastleBrick", "Mat_CastleTrim", "Mat_CastleSlate", "Mat_CastleSlateTrim", "Mat_CastleIron",
    "Mat_CastleGold", "Mat_CastleWindow", "Mat_CastleDoorDark", "Mat_CastleDoorLit", "Mat_CastleDoorHot")
# name: colour, texture, glow
MATERIALS = {
    BRICK: ("ffffff", "castle_brick.png", 0), TRIM: ("ffffff", "cliff_stone.png", 0), SLATE: ("ffffff", "castle_brick.png", 0),
    SLATE_TRIM: ("2b184f", None, 0), IRON: ("1e103b", None, 0), GOLD: ("e09818", None, 0),
    WINDOW: ("ffffff", "castle_window.png", 1.7),
    DOOR_DARK: ("b83b08", None, 0.55), DOOR_LIT: ("f27410", None, 0.85), DOOR_HOT: ("ffc828", None, 1.0)}
# Slates share the brick picture, so a cool tint sets the roofs apart from the walls.
TINT = {SLATE: (0.50, 0.56, 1.0, 1.0)}
SHADOWED = (BRICK, TRIM, SLATE, SLATE_TRIM)
# Texture repeats per metre: ten brick courses in 2.4 m, shingles a third smaller.
DENSITY = {BRICK: 0.42, TRIM: 0.42, SLATE: 0.62}


def log(*parts):
    with open(REPORT, "a", encoding="utf-8") as f:
        f.write(" ".join(str(p) for p in parts) + "\n")


def lerp(a, b, t):
    return a + (b - a) * t


def V(x, y, z):
    return Vector((x, y, z))


def gl(p):
    """Game axes to Blender's: glTF export turns (x, -z, y) back into (x, y, z)."""
    return Vector((p.x, -p.z, p.y))


# ------------------------------------------------------------------ geometry kit

polygons = []       # (points, uvs, material), wound counter-clockwise seen from outside
part_counts = {}
part_name = ""


def part(title):
    global part_name
    part_name = title


def poly(points, uvs, out, mat):
    """One convex polygon facing `out`."""
    points, uvs = list(points), list(uvs)
    n = Vector()
    for a, b in zip(points, points[1:] + points[:1]):
        n += a.cross(b)
    if n.length < 1e-9:
        return
    if n.dot(out) < 0:
        points.reverse()
        uvs.reverse()
    polygons.append((points, uvs, mat))
    part_counts[part_name] = part_counts.get(part_name, 0) + len(points) - 2


def face(points, out, mat):
    """A flat polygon textured in world metres, courses level."""
    density = DENSITY.get(mat, 0.42)
    n = Vector()
    for a, b in zip(points, points[1:] + points[:1]):
        n += a.cross(b)
    n.normalize()
    if n.dot(out) < 0:
        n = -n
    if abs(n.y) > 0.75:
        uvs = [(p.x * density, -p.z * density) for p in points]
    else:
        side = UP.cross(n).normalized()
        rise = n.cross(side)
        uvs = [(p.dot(side) * density, p.dot(rise) * density) for p in points]
    poly(points, uvs, out, mat)


def skirt(b, levels, mat, sides="FBLR", lid=False):
    """Walls round a block (x0, z0, x1, z1): levels are (margin, height), bottom to top."""
    def ring(m, y):
        return [V(b[0] - m, y, b[3] + m), V(b[2] + m, y, b[3] + m), V(b[2] + m, y, b[1] - m), V(b[0] - m, y, b[1] - m)]
    outs = dict(zip("FRBL", ((FRONT, 0), (RIGHT, 1), (BACK, 2), (LEFT, 3))))
    for (m0, y0), (m1, y1) in zip(levels, levels[1:]):
        lo, hi = ring(m0, y0), ring(m1, y1)
        for s in sides:
            out, i = outs[s]
            j = (i + 1) % 4
            face([lo[i], lo[j], hi[j], hi[i]], out * (y1 - y0 + 1e-4) + UP * (m0 - m1), mat)
    if lid:
        face(ring(*levels[-1]), UP, mat)


def box(lo, hi, mat, bevel=0.0, skip=""):
    """An upright box between two corners, its top edge bevelled when asked. `skip` drops
    sides nobody can see: F B L R, U for the top, D for the underside."""
    b = (min(lo[0], hi[0]), min(lo[2], hi[2]), max(lo[0], hi[0]), max(lo[2], hi[2]))
    y0, y1 = min(lo[1], hi[1]), max(lo[1], hi[1])
    levels = [(0, y0), (0, y1)] if not bevel else [(0, y0), (0, y1 - bevel), (-bevel, y1)]
    skirt(b, levels, mat, "".join(s for s in "FBLR" if s not in skip), lid="U" not in skip)
    if "D" not in skip:
        face([V(b[0], y0, b[1]), V(b[2], y0, b[1]), V(b[2], y0, b[3]), V(b[0], y0, b[3])], -UP, mat)


def turned(at, levels, sides, mat, rot=None, lean=None):
    """A lathe stack: levels are (radius, height above `at`). Courses wrap round it.
    `lean(y)` shifts each ring sideways."""
    rot = EIGHTH if rot is None else rot
    density = DENSITY.get(mat, 0.42)
    widest = max(r for r, _ in levels)
    along = 0.0

    def corner(level, i):
        r, y = level
        a = rot + i * TAU / sides
        return at + V(math.cos(a) * r, y, math.sin(a) * r) + (lean(y) if lean else Vector())

    for lo, hi in zip(levels, levels[1:]):
        step = math.dist(lo, hi)
        for i in range(sides):
            mid = rot + (i + 0.5) * TAU / sides
            out = V(math.cos(mid) * (hi[1] - lo[1]), lo[0] - hi[0], math.sin(mid) * (hi[1] - lo[1]))
            u0, u1 = (-k * TAU / sides * widest * density for k in (i, i + 1))
            v0, v1 = along * density, (along + step) * density
            ends = [(corner(lo, i), (u0, v0)), (corner(lo, i + 1), (u1, v0)), (corner(hi, i + 1), (u1, v1)), (corner(hi, i), (u0, v1))]
            if hi[0] < 1e-4:
                ends[2:] = [(corner(hi, i), ((u0 + u1) / 2, v1))]
            elif lo[0] < 1e-4:
                ends[:2] = [(corner(lo, i), ((u0 + u1) / 2, v0))]
            poly([p for p, _ in ends], [t for _, t in ends], out, mat)
        along += step


# --------------------------------------------------------------- Gothic details

def finial(at, s, crescent=False):
    """Dark collar, gold ball and spike; the great spire's carries a crescent moon."""
    turned(at, [(0.055 * s, -0.10 * s), (0.030 * s, 0.10 * s)], 4, SLATE_TRIM)
    if not crescent:
        turned(at, [(0.0, 0.07 * s), (0.075 * s, 0.15 * s), (0.028 * s, 0.24 * s), (0.0, 0.50 * s)], 4, GOLD)
        return
    turned(at, [(0.0, 0.06 * s), (0.075 * s, 0.14 * s), (0.020 * s, 0.23 * s), (0.020 * s, 0.31 * s)], 6, GOLD)
    # Horns up and to the side, like the one on the wizard's cloak, facing the camera's
    # front-right corner so no quarter turn ever sees it edge on.
    out = V(0.5, 0, 0.8).normalized()
    side = UP.cross(out)
    middle, r, n = at + UP * 0.47 * s, 0.170 * s, 9
    outer, inner = [], []
    for i in range(n + 1):
        a = math.radians(lerp(-200, 70, i / n))
        b = lerp(-1, 1, i / n)
        thick = 0.42 * math.sqrt(max(0.0, 1 - b * b))
        spoke = side * math.cos(a) + UP * math.sin(a)
        outer.append(middle + spoke * r)
        inner.append(middle + spoke * r * (1 - thick))
    for flip in (1, -1):
        deep = out * 0.022 * s * flip
        for i in range(n):
            poly([outer[i] + deep, outer[i + 1] + deep, inner[i + 1] + deep, inner[i] + deep], [(0, 0)] * 4, out * flip, GOLD)
    deep = out * 0.022 * s
    for ring, sign in ((outer, 1), (inner, -1)):
        for p, q in zip(ring, ring[1:]):
            poly([p + deep, q + deep, q - deep, p - deep], [(0, 0)] * 4, ((p + q) / 2 - middle) * sign, GOLD)


# Lancet outline from bottom left round to bottom right: x across -0.5..0.5, y up 0..1.
LANCET = [(-0.5, 0), (-0.5, 0.64), (-0.42, 0.79), (-0.25, 0.91), (0, 1.0), (0.25, 0.91), (0.42, 0.79), (0.5, 0.64), (0.5, 0)]
SLIT = [(-0.5, 0), (-0.5, 0.66), (-0.33, 0.85), (0, 1.0), (0.33, 0.85), (0.5, 0.66), (0.5, 0)]


def window(at, out, width, height, frame=0.06, deep=0.075, rich=True, sill=True):
    """A lancet of lit glass sunk behind a moulded stone surround. `at` is the middle of
    the glass, on the wall. The glass uses the panes of castle_window.png, not its border."""
    side = UP.cross(out)
    base = at - UP * height / 2
    shape = LANCET if rich else SLIT

    def put(p, z):
        return base + side * p[0] + UP * p[1] + out * z

    glass = [(x * width, y * height) for x, y in shape]
    # Pane area of the 64 x 96 picture: x 12.5..51.5, y 89 at the sill to 9 at the point.
    uvs = [((32 + x * 39) / 64, 1 - (89 - y * 80) / 96) for x, y in shape]
    poly([put(p, 0.018) for p in glass], uvs, out, WINDOW)
    if not frame:
        return
    rim = []
    for i, p in enumerate(glass):
        a, b = Vector(glass[max(i - 1, 0)]), Vector(glass[min(i + 1, len(glass) - 1)])
        n = Vector((a.y - b.y, b.x - a.x)).normalized()
        stretch = 1.25 if i == len(glass) // 2 else 1.0
        rim.append((p[0] + n.x * frame * stretch, p[1] + n.y * frame * stretch))
    crest = [((p[0] * 2 + q[0]) / 3, (p[1] * 2 + q[1]) / 3) for p, q in zip(glass, rim)]
    for i in range(len(glass) - 1):
        j = i + 1
        away = put(((rim[i][0] + rim[j][0]) / 2, (rim[i][1] + rim[j][1]) / 2), 0) - put((0, height * 0.45), 0)
        face([put(rim[i], -0.02), put(rim[j], -0.02), put(rim[j], deep), put(rim[i], deep)], away, TRIM)
        face([put(rim[i], deep), put(rim[j], deep), put(crest[j], deep), put(crest[i], deep)], out, TRIM)
        face([put(crest[i], deep), put(crest[j], deep), put(glass[j], 0.0), put(glass[i], 0.0)], out - away * 0.5, TRIM)
    if sill:
        wide = width / 2 + frame + 0.03
        slab = [(-0.075, 0), (-0.055, deep + 0.05), (0.0, deep + 0.05), (0.025, 0.0)]      # height, reach
        for (y0, z0), (y1, z1) in zip(slab, slab[1:]):
            face([put((-wide, y0), z0), put((wide, y0), z0), put((wide, y1), z1), put((-wide, y1), z1)],
                 out * (y1 - y0) + UP * (z0 - z1), TRIM)
        for s in (-1, 1):
            face([put((s * wide, y), z) for y, z in slab], side * s, TRIM)


# Bell-cast slope: share of the half span from the ridge, share of the rise. Steep above,
# kicked out over the eave.
CAST_ROOF = [(1.0, 0.0), (0.80, 0.105), (0.56, 0.355), (0.30, 0.660), (0.0, 1.0)]


def slope_at(share):
    for (a, y0), (b, y1) in zip(CAST_ROOF, CAST_ROOF[1:]):
        if share >= b:
            return lerp(y1, y0, (share - b) / (a - b))
    return 1.0


def gable(middle, along, span, back, front, rise, over=0.13, tail=0.13, walls="F", finials="F", barges="F", cresting=True):
    """A curved slate roof over gable walls. `middle` is on the ridge line at wall height,
    `along` the way the front looks, and the walls end `back` and `front` metres from it."""
    across = UP.cross(along)
    thick = 0.10
    wide = span + over
    g = slope_at(span / wide)
    peak = rise + thick
    eave = (thick - peak * g) / (1 - g)      # so the slates clear the wall head by their own thickness

    def at(d, y, l):
        return middle + across * d + UP * y + along * l

    top = [(s * wide, lerp(eave, peak, y)) for s, y in CAST_ROOF]
    z0, z1 = -back - (tail if "B" in barges else 0), front + tail

    def shell(profile, thick, a, b, cover, edge, whole=True):
        """A bent slab over both slopes, from a to b along the ridge. The slates leave out
        what the walls and verges hide: the end under a verge, and the underside past the eave."""
        run = 0.0
        for (d0, y0), (d1, y1) in zip(profile, profile[1:]):
            step = math.dist((d0, y0), (d1, y1))
            for s in (-1, 1):
                out = across * s * (y1 - y0) + UP * (d0 - d1)
                k = DENSITY.get(cover, 0.42)
                poly([at(s * d0, y0, a), at(s * d0, y0, b), at(s * d1, y1, b), at(s * d1, y1, a)],
                     [(a * k, run * k), (b * k, run * k), (b * k, (run + step) * k), (a * k, (run + step) * k)], out, cover)
                if whole or d0 == profile[0][0]:
                    face([at(s * d0, y0 - thick, a), at(s * d0, y0 - thick, b), at(s * d1, y1 - thick, b), at(s * d1, y1 - thick, a)], -out, edge)
                for l, way in ((a, -1), (b, 1)) if whole else ((a, -1),) if "B" not in barges else ():
                    face([at(s * d0, y0, l), at(s * d1, y1, l), at(s * d1, y1 - thick, l), at(s * d0, y0 - thick, l)], along * way, edge)
            run += step
        d, y = profile[0]
        for s in (-1, 1):
            face([at(s * d, y, a), at(s * d, y, b), at(s * d, y - thick, b), at(s * d, y - thick, a)], across * s, edge)

    shell(top, thick, z0, z1, SLATE, SLATE_TRIM, whole=False)
    ends = [("F", z1, 1, front), ("B", z0, -1, back)]
    for key, l, way, wall in ends:
        if key in barges:       # a raised verge of pale stone over each gable
            shell([(d * 1.02, y + 0.045) for d, y in top], 0.165, l - (0.075 if way > 0 else 0.01), l + (0.01 if way > 0 else 0.075), TRIM, TRIM)
        if key in walls:
            half = [(span * k, lerp(eave, peak, slope_at(span * k / wide)) - thick * 0.6) for k in (0.98, 0.72, 0.44, 0.2)]
            outline = [(-d, y) for d, y in half] + [(0, peak - thick * 0.6)] + [(d, y) for d, y in reversed(half)]
            outline = [(-span, 0)] + outline + [(span, 0)]
            for p, q in zip(outline, outline[1:]):      # the roof line bends inward, so fan from the sill
                face([at(0, 0, way * wall), at(*p, way * wall), at(*q, way * wall)], along * way, BRICK)
    if cresting:
        for s in (-1, 1):
            face([at(s * 0.055, peak - 0.04, z0), at(s * 0.055, peak - 0.04, z1), at(s * 0.022, peak + 0.055, z1), at(s * 0.022, peak + 0.055, z0)], across * s, SLATE_TRIM)
        face([at(-0.022, peak + 0.055, z0), at(-0.022, peak + 0.055, z1), at(0.022, peak + 0.055, z1), at(0.022, peak + 0.055, z0)], UP, SLATE_TRIM)
        for l, way in ((z0, -1), (z1, 1)):
            face([at(-0.055, peak - 0.04, l), at(0.055, peak - 0.04, l), at(0.022, peak + 0.055, l), at(-0.022, peak + 0.055, l)], along * way, SLATE_TRIM)
    for key, l, way, _ in ends:
        if key in finials:
            finial(at(0, peak + 0.07, l - way * 0.04), 0.72)
    return peak


def spire(at, wide, height, rows=6, sides=8, over=0.17, lean=V(0, 0, 0), size=1.0, crescent=False):
    """A flared witch-hat of slates in overlapping skirts, bent a touch at the tip."""
    eave = wide + over
    shape = [(1.0, 0.0), (0.76, 0.075), (0.585, 0.20), (0.44, 0.37), (0.30, 0.56), (0.165, 0.77), (0.0, 1.0)]
    if rows < 6:
        shape = [(1.0, 0.0), (0.72, 0.10), (0.46, 0.34), (0.24, 0.65), (0.0, 1.0)]
    tip = 0.022

    def bend(y):
        return lean * max(0.0, y / height) ** 2

    turned(at, [(wide - 0.02, -0.03), (eave, -0.055), (eave, 0.0)], sides, SLATE_TRIM)
    for k, ((r0, y0), (r1, y1)) in enumerate(zip(shape, shape[1:])):
        # Each skirt hangs a lip over the one below.
        lip = 0.0 if k == 0 else 0.034 * size
        lo = (tip + (eave - tip) * r0 + lip, y0 * height - lip * 0.9)
        hi = (tip + (eave - tip) * r1, y1 * height)
        turned(at, [lo, hi], sides, SLATE, lean=bend)
    finial(at + UP * height + lean, 0.72 + 0.42 * wide, crescent)


def corbels(at, r, y, count, rot, size=1.0):
    """Little brackets carrying an overhang."""
    for i in range(count):
        a = rot + i * TAU / count
        out = V(math.cos(a), 0, math.sin(a))
        bracket(at + out * r + UP * y, out, 0.095 * size, 0.17 * size, 0.085 * size)


def bracket(at, out, width, drop, reach):
    """A wedge hanging under `at`, growing out of the wall toward the top."""
    side = UP.cross(out) * width / 2
    foot, knee, nose = at - UP * drop - out * 0.03, at - UP * drop * 0.45 + out * reach, at + out * reach
    head = at - out * 0.03
    face([foot - side, foot + side, knee + side, knee - side], out - UP * 0.5, TRIM)
    face([knee - side, knee + side, nose + side, nose - side], out, TRIM)
    for s in (-1, 1):
        face([foot + side * s, knee + side * s, nose + side * s, head + side * s], side * s, TRIM)


def quoins(x, z, dx, dz, y0, y1):
    """Long and short corner stones; (dx, dz) points away from the block."""
    n = max(1, round((y1 - y0) / 0.24))
    step = (y1 - y0) / n
    for k in range(n):
        a, b = (0.23, 0.13) if k % 2 else (0.13, 0.23)
        lo = V(x + dx * 0.028, y0 + k * step + 0.012, z + dz * 0.028)
        hi = V(x - dx * a, y0 + (k + 1) * step - 0.012, z - dz * b)
        hidden = ("L" if dx > 0 else "R") + ("B" if dz > 0 else "F") + "UD"
        box(lo, hi, TRIM, skip=hidden)
        # Only the narrow top ledges show, so close those and nothing else.
        box(V(lo.x, hi.y - 0.002, lo.z), V(hi.x, hi.y, hi.z), TRIM, skip="FBLRD")


def buttress(x, z, out, width, reach, heights, pinnacle=0.0):
    """A stepped pier against a wall: each stage is set back under a sloping stone."""
    side = UP.cross(out)

    def at(a, y, d):
        return V(x, y, z) + side * a + out * d

    def stage(a, d, y0, y1, mat, a1=None, d1=None):
        a1, d1 = a if a1 is None else a1, d if d1 is None else d1
        lo = [at(-a, y0, -0.06), at(-a, y0, d), at(a, y0, d), at(a, y0, -0.06)]
        hi = [at(-a1, y1, -0.06), at(-a1, y1, d1), at(a1, y1, d1), at(a1, y1, -0.06)]
        for i, way in ((0, -side), (1, out), (2, side), (3, -out))[:4 if pinnacle else 3]:
            j = (i + 1) % 4
            face([lo[i], lo[j], hi[j], hi[i]], way * (y1 - y0) + UP * 0.02, mat)

    low, high = heights
    w = width / 2
    stage(w + 0.05, reach + 0.05, FOOT, 0.13, TRIM)
    stage(w + 0.05, reach + 0.05, 0.13, 0.21, TRIM, w, reach)
    stage(w, reach, 0.21, low, BRICK)
    stage(w + 0.025, reach + 0.025, low, low + 0.05, TRIM)
    stage(w + 0.025, reach + 0.025, low + 0.05, low + 0.20, TRIM, w * 0.80, reach * 0.62)
    stage(w * 0.80, reach * 0.62, low + 0.20, high, BRICK)
    if not pinnacle:
        stage(w * 0.80 + 0.02, reach * 0.62 + 0.02, high, high + 0.22, TRIM, w * 0.80, 0.0)
        return
    # Freestanding top: a square shaft clear of the wall, capped by a slate needle.
    top = at(0, high, reach * 0.62 - w * 0.80)
    turned(top, [(w * 0.80 * 1.414 + 0.02, -0.10), (w * 0.80 * 1.414 + 0.07, 0.0), (w * 0.80 * 1.414 + 0.07, 0.07), (w * 0.9, 0.09)], 4, TRIM, math.pi / 4)
    turned(top, [(w * 1.40, 0.075), (w * 0.72, 0.075 + pinnacle * 0.28), (w * 0.33, 0.075 + pinnacle * 0.62), (0.02, 0.075 + pinnacle)], 4, SLATE, math.pi / 4)
    finial(top + UP * (0.075 + pinnacle), 0.52)


# ---------------------------------------------------------------- the buildings

def hall(b, sides, cornice):
    """Battered walls on a moulded plinth; the cornice only runs under the eaves."""
    h = b[4]
    skirt(b, [(0.11, FOOT), (0.11, 0.10), (0.085, 0.15), (0.085, 0.19), (0.03, 0.25)], TRIM, sides)
    skirt(b, [(0.03, 0.22), (0.012, 0.60), (0.0, 1.10), (0.0, h)], BRICK, sides)
    skirt(b, [(0.0, h - 0.17), (0.055, h - 0.09), (0.055, h - 0.03), (0.0, h)], TRIM, cornice)


def tower(t, cone, lean, plinth=True, slits=(), blind=None):
    """`blind` is a side buried in a neighbouring roof or wall: no window there."""
    x, z, r, h = t
    at = V(x, 0, z)
    wide = r * 1.12
    great = r > 0.6
    if plinth:
        turned(at, [(r + 0.13, FOOT), (r + 0.13, 0.13), (r + 0.075, 0.22), (r + 0.01, 0.33)], 8, TRIM)
        turned(at, [(r, 0.28), (r * 0.94, h - 0.90)], 8, BRICK)
        band = lerp(0.95, h - 1.0, 0.5)
        turned(at, [(r * 0.94, band - 0.05), (r * 0.94 + 0.05, band), (r * 0.94, band + 0.06)], 8, TRIM)
    else:       # the great tower stands inside the keep: start it under the roof
        turned(at, [(r * 0.94, 2.9), (r * 0.94, h - 0.9)], 8, BRICK)
    # Belfry on brackets, then a wall-head moulding under the eaves.
    y = h - 0.90
    corbels(at, r * 0.94 * math.cos(EIGHTH), y + 0.01, 8, 0.0, 1.0 + 0.5 * great)
    if great:
        corbels(at, r * 0.93, y + 0.01, 8, EIGHTH, 1.5)
    turned(at, [(r * 0.94, y - 0.03), (wide + 0.045, y), (wide + 0.045, y + 0.065), (wide, y + 0.095)], 8, TRIM)
    turned(at, [(wide, y + 0.09), (wide, h)], 8, BRICK)
    turned(at, [(wide, h - 0.13), (wide + 0.05, h - 0.08), (wide + 0.05, h - 0.02)], 8, TRIM)
    flat = wide * math.cos(EIGHTH)
    glass = (0.40, 0.60) if great else (0.225, 0.50)
    for out in (FRONT, RIGHT, BACK, LEFT):
        if out is blind:
            continue
        window(at + UP * (h - 0.445) + out * flat, out, *glass, frame=0.055 if great else 0.045, deep=0.06, rich=False, sill=great)
    if great:
        for a in range(4):
            out = V(math.cos((a + 0.5) * TAU / 4), 0, math.sin((a + 0.5) * TAU / 4))
            window(at + UP * (h - 0.445) + out * flat, out, *glass, frame=0.055, deep=0.06, rich=False)
    for out, height in slits:
        window(at + UP * height + out * r * 0.95 * math.cos(EIGHTH), out, 0.13, 0.40, frame=0.04, deep=0.045, rich=False, sill=False)
    spire(at + UP * h, wide, cone, rows=6 if great else 4, lean=lean, crescent=great)
    if great:       # lucarnes: little lit gables on the flanks of the spire
        for out in (FRONT, RIGHT, BACK, LEFT):
            lucarne(at + UP * (h + cone * 0.125), out, 0.40)


def lucarne(at, out, reach):
    side = UP.cross(out)
    w, wall, peak = 0.115, 0.20, 0.40

    def put(a, y, d):
        return at + side * a + UP * y + out * d

    front = reach + 0.16
    face([put(-w, -0.06, front), put(w, -0.06, front), put(w, wall, front), put(0, peak - 0.03, front), put(-w, wall, front)], out, TRIM)
    for s in (-1, 1):
        face([put(s * w, -0.06, front), put(s * w, wall, front), put(s * w, wall, 0.12), put(s * w, -0.06, 0.30)], side * s, TRIM)
        lo0, lo1 = put(s * (w + 0.055), wall - 0.07, front + 0.05), put(s * (w + 0.055), wall - 0.07, 0.12)
        hi0, hi1 = put(0, peak, front + 0.05), put(0, peak, 0.05)
        way = side * s + UP * 0.5
        face([lo0, lo1, hi1, hi0], way, SLATE)
        drop = UP * -0.05
        face([lo0 + drop, lo1 + drop, hi1 + drop, hi0 + drop], -way, SLATE_TRIM)
        face([lo0, hi0, hi0 + drop, lo0 + drop], out, SLATE_TRIM)
        face([lo0, lo1, lo1 + drop, lo0 + drop], side * s, SLATE_TRIM)
    window(put(0, 0.10, front), out, 0.115, 0.27, frame=0, rich=False)


def bartizan(x, z, y, looks):
    """A pepper-pot turret growing out of a corner."""
    at = V(x, y, z)
    r = 0.185
    turned(at, [(0.03, -0.42), (0.10, -0.22), (r * 0.92, -0.06), (r + 0.045, 0.0), (r + 0.045, 0.06), (r, 0.085)], 8, TRIM)
    turned(at, [(r, 0.08), (r, 0.72)], 8, BRICK)
    turned(at, [(r, 0.60), (r + 0.035, 0.65), (r + 0.035, 0.71)], 8, TRIM)
    for out in looks:
        window(at + UP * 0.37 + out * r * math.cos(EIGHTH), out, 0.10, 0.34, frame=0, rich=False)
    spire(at + UP * 0.72, r, 0.92, rows=4, over=0.10, size=0.7, lean=V(0.02, 0, -0.01))


def arch(x):
    """Height of the pointed door arch, x from its middle."""
    r, d = DOOR_HALF * 1.35, abs(x) + DOOR_HALF * 0.35
    return DOOR_SPRING + math.sqrt(max(0.0, r * r - d * d))


def gatehouse(b):
    z, inner = b[3], b[3] - DOOR_DEEP
    x0, x1, h = b[0], b[2], b[4]
    # Front wall with the doorway cut out of it, and the dark reveal behind the edge.
    part("gate walls")
    left, right = DOOR_X - DOOR_HALF, DOOR_X + DOOR_HALF
    for a, c in ((x0, left), (right, x1)):
        face([V(a, FOOT, z), V(c, FOOT, z), V(c, h, z), V(a, h, z)], FRONT, BRICK)
    curve = [-DOOR_HALF * math.cos(k * math.pi / 10) for k in range(11)]
    tops = [V(DOOR_X + a, arch(a), z) for a in curve]
    for p, q in zip(tops, tops[1:]):
        face([p, q, V(q.x, h, z), V(p.x, h, z)], FRONT, BRICK)
    edge = [V(left, FOOT, z), *tops, V(right, FOOT, z)]
    for p, q in zip(edge, edge[1:]):
        into = V(DOOR_X, 0.7, z) - (p + q) / 2
        face([p, q, V(q.x, q.y, inner), V(p.x, p.y, inner)], into, TRIM)

    # Double door: an iron back panel, eight glowing planks, hottest in the middle.
    part("door")
    back = [V(p.x, max(p.y, 0.0), inner - 0.03) for p in edge]
    poly(back, [(0, 0)] * len(back), FRONT, IRON)
    heat = [DOOR_DARK, DOOR_LIT, DOOR_HOT, DOOR_HOT, DOOR_HOT, DOOR_HOT, DOOR_LIT, DOOR_DARK]
    for i, mat in enumerate(heat):
        gap = 0.009
        a, c = (lerp(-DOOR_HALF, DOOR_HALF, (i + k) / 8) for k in (0, 1))
        a, c = a + gap, c - gap * (1.8 if i == 3 else 1.0)
        a += gap * 0.8 * (i == 4)
        d = inner + (0.010 if i % 2 else 0.0)
        pts = [V(DOOR_X + a, 0.0, d), V(DOOR_X + c, 0.0, d), V(DOOR_X + c, arch(c) - 0.006, d), V(DOOR_X + a, arch(a) - 0.006, d)]
        poly(pts, [(0, 0)] * 4, FRONT, mat)
        for p, q, way in ((pts[1], pts[2], RIGHT), (pts[3], pts[0], LEFT)):
            poly([p, q, q - FRONT * 0.03, p - FRONT * 0.03], [(0, 0)] * 4, way, mat)
    for s in (-1, 1):
        for y in (0.26, 0.72, 1.14):        # straps, tapering from the hinge to a point
            reach = 0.36 if y < 1.1 else 0.24
            hinge = arch_half(y) - 0.012
            pts = [(hinge, y - 0.036), (hinge - reach * 0.78, y - 0.022), (hinge - reach, y), (hinge - reach * 0.78, y + 0.022), (hinge, y + 0.036)]
            front = [V(DOOR_X + s * a, c, inner + 0.034) for a, c in pts]
            poly(front, [(0, 0)] * 5, FRONT, IRON)
            for p, q in zip(front, front[1:]):
                poly([p, q, q - FRONT * 0.03, p - FRONT * 0.03], [(0, 0)] * 4, (p + q) / 2 - V(DOOR_X + s * (hinge - reach / 2), y, p.z), IRON)
            stud(V(DOOR_X + s * (hinge - 0.075), y, inner + 0.034), 0.020)
        # A gold ring pull on each leaf.
        stud(V(DOOR_X + s * 0.055, 0.62, inner + 0.012), 0.032)

    part("arch")
    # Jambs in long and short work, standing proud of the wall.
    for s in (-1, 1):
        for k in range(4):
            y0 = 0.02 + k * (DOOR_SPRING - 0.02) / 4
            wide = 0.155 + 0.035 * (k % 2)
            box(V(DOOR_X + s * DOOR_HALF, y0 + 0.008, z - 0.03), V(DOOR_X + s * (DOOR_HALF + wide), y0 + (DOOR_SPRING - 0.02) / 4 - 0.008, z + 0.10), TRIM, 0.015, skip="B")
        voussoirs(s, z)
    keystone(z)
    # Threshold: a worn slab running out of the doorway.
    box(V(DOOR_X - 0.64, FOOT, z - 0.01), V(DOOR_X + 0.64, 0.010, z + 0.33), TRIM, 0.022, skip="BD")
    box(V(left, -0.05, inner - 0.03), V(right, 0.008, z), TRIM, skip="FBLRD")

    part("gate ledge")
    # Battlemented ledge between the door and the great window.
    a, c, y = x0 + 0.13, x1 - 0.13, 1.775
    skirt((a, z, c, z + 0.10), [(0.0, y - 0.015), (0.035, y + 0.035), (0.035, y + 0.085), (0.0, y + 0.10)], TRIM, "FLR", lid=True)
    face([V(a, y - 0.015, z), V(c, y - 0.015, z), V(c, y - 0.015, z + 0.10), V(a, y - 0.015, z + 0.10)], -UP, TRIM)
    for k in range(7):
        if k != 3:
            bracket(V(lerp(a + 0.06, c - 0.06, k / 6), y, z), FRONT, 0.075, 0.15, 0.085)
    for k in range(6):
        m = lerp(a + 0.07, c - 0.07, k / 5)
        box(V(m - 0.062, y + 0.09, z + 0.015), V(m + 0.062, y + 0.205, z + 0.105), TRIM, 0.02, skip="D")

    part("gate windows")
    window(V(DOOR_X, 2.50, z), FRONT, 0.62, 1.06, frame=0.085, deep=0.10, sill=False)
    window(V(x0, 2.02, 0.97), LEFT, 0.30, 0.58)
    window(V(x1, 2.12, 1.02), RIGHT, 0.28, 0.54)
    part("buttresses")
    for x, s in ((x0, -1), (x1, 1)):
        buttress(x + s * 0.045, z, FRONT, 0.25, 0.155, (1.42, 2.88), pinnacle=0.80)


def arch_half(y):
    """Half width of the door opening at a height."""
    if y <= DOOR_SPRING:
        return DOOR_HALF
    r = DOOR_HALF * 1.35
    return math.sqrt(max(0.0, r * r - (y - DOOR_SPRING) ** 2)) - DOOR_HALF * 0.35


def stud(at, r):
    rim = [at + V(math.cos(i * TAU / 6) * r, math.sin(i * TAU / 6) * r, 0) for i in range(6)]
    for p, q in zip(rim, rim[1:] + rim[:1]):
        poly([p, q, at + FRONT * r * 0.8], [(0, 0)] * 3, (p + q) / 2 - at + FRONT * r, GOLD)


def voussoirs(s, z):
    """Wedges struck from the arch's own centre, every other one standing proud."""
    centre, r, n = -0.35 * DOOR_HALF, 1.35 * DOOR_HALF, 5
    last = math.acos(0.35 / 1.35) - 0.10
    for k in range(n):
        t0, t1 = (lerp(0, last, (k + e) / n) for e in (0.03, 0.97))
        thick, front = (0.185, z + 0.125) if k % 2 == 0 else (0.155, z + 0.10)
        ring = [(centre + math.cos(t) * q, DOOR_SPRING + math.sin(t) * q) for t, q in ((t0, r), (t1, r), (t1, r + thick), (t0, r + thick))]
        pts = [V(DOOR_X + s * a, y, front) for a, y in ring]
        core = sum(pts, Vector()) / 4
        rim = [core.lerp(p, 0.88) for p in pts]             # chamfered face
        low = [p - FRONT * 0.018 for p in pts]
        face(rim, FRONT, TRIM)
        for i in range(4):
            j = (i + 1) % 4
            way = (pts[i] + pts[j]) / 2 - core
            face([low[i], low[j], rim[j], rim[i]], way + FRONT * 0.1, TRIM)
            face([low[i], low[j], V(low[j].x, low[j].y, z - 0.02), V(low[i].x, low[i].y, z - 0.02)], way, TRIM)


def keystone(z):
    top = arch(0)
    ring = [(-0.055, top - 0.055), (0.055, top - 0.055), (0.095, top + 0.215), (-0.095, top + 0.215)]
    pts = [V(DOOR_X + a, y, z + 0.155) for a, y in ring]
    core = sum(pts, Vector()) / 4
    face(pts, FRONT, TRIM)
    for i in range(4):
        p, q = pts[i], pts[(i + 1) % 4]
        face([p, q, q - FRONT * 0.18, p - FRONT * 0.18], (p + q) / 2 - core, TRIM)


def build():
    gate, keep, east, west = (BLOCKS[k] for k in ("gate", "keep", "east", "west"))

    part("halls")
    hall(gate, "LRB", "LR")
    hall(keep, "FBLR", "FB")
    hall(east, "FBR", "R")
    hall(west, "FBL", "L")
    # The layout leaves a slot between the west wing and the keep; wall it up.
    box(V(west[2] - 0.02, FOOT, west[1] + 0.03), V(keep[0] + 0.02, west[4], gate[1] + 0.05), BRICK, skip="LRD")

    part("roofs")
    def over(b, rise, **kw):
        return gable(V((b[0] + b[2]) / 2, b[4], b[3]), FRONT, (b[2] - b[0]) / 2, b[3] - b[1], 0.0, rise, **kw)
    over(gate, 1.10, walls="FB")
    over(east, 0.98, walls="FB")
    over(west, 0.92, walls="FB", barges="FB")
    middle = V((keep[0] + keep[2]) / 2, keep[4], (keep[1] + keep[3]) / 2)
    long = (keep[2] - keep[0]) / 2
    gable(middle, RIGHT, (keep[3] - keep[1]) / 2, long, long, 1.12, walls="FB", barges="FB", finials="FB")

    part("dormer")
    # Breaks the keep's eave above the east wing.
    x, half, face_z = 1.23, 0.235, keep[3] + 0.17
    box(V(x - half, 2.92, keep[3] - 0.45), V(x + half, 3.62, face_z), BRICK, skip="BDU")
    for k in (-1, 0, 1):
        bracket(V(x + k * 0.16, 2.93, keep[3]), FRONT, 0.08, 0.20, 0.17)
    skirt((x - half, keep[3] - 0.2, x + half, face_z), [(0.0, 2.90), (0.03, 2.93), (0.03, 2.97), (0.0, 3.0)], TRIM, "FLR")
    gable(V(x, 3.62, face_z), FRONT, half, 0.80, 0.0, 0.46, over=0.08, tail=0.09, cresting=False)
    window(V(x, 3.36, face_z), FRONT, 0.235, 0.56, frame=0.05, deep=0.06, rich=False)

    gatehouse(gate)

    part("windows")
    window(V(1.045, 1.14, east[3]), FRONT, 0.66, 1.04, frame=0.08, deep=0.09)
    window(V(1.15, 2.13, east[3]), FRONT, 0.17, 0.36, frame=0.04, deep=0.05, rich=False, sill=False)
    window(V(-1.625, 1.04, west[3]), FRONT, 0.33, 0.86, frame=0.055)
    window(V(keep[2], 2.42, 0.03), RIGHT, 0.36, 0.78)
    window(V(keep[2], 1.12, -0.17), RIGHT, 0.28, 0.72)
    window(V(keep[2], 3.62, -0.20), RIGHT, 0.20, 0.46, frame=0.045, rich=False)
    window(V(keep[0], 3.62, -0.20), LEFT, 0.24, 0.52, frame=0.05, rich=False)
    window(V(keep[0], 2.72, -0.18), LEFT, 0.24, 0.50, frame=0.05, rich=False)
    window(V(west[0], 1.00, -0.02), LEFT, 0.38, 0.74)
    for x in (-0.50, 0.95):
        window(V(x, 2.20, keep[1]), BACK, 0.42, 0.90)
        window(V(x, 0.95, keep[1]), BACK, 0.26, 0.60, frame=0.05, rich=False)

    part("quoins")
    quoins(keep[0], keep[1], -1, -1, 0.26, keep[4] - 0.18)
    quoins(keep[2], keep[3], 1, 1, 1.84, 2.60)
    quoins(east[0], east[3], -1, 1, 0.26, east[4])
    quoins(east[2], east[1], 1, -1, 0.26, east[4] - 0.18)
    quoins(west[0], west[1], -1, -1, 0.26, west[4])
    part("buttresses")
    buttress(0.225, keep[1], BACK, 0.26, 0.17, (1.35, 2.70))

    part("great tower")
    tower(TOWERS[0], 2.75, V(0.05, 0, -0.03), plinth=False)
    part("towers")
    tower(TOWERS[1], 1.55, V(-0.06, 0, 0.02), slits=((FRONT, 1.05), (LEFT, 0.95)), blind=RIGHT)
    tower(TOWERS[2], 1.45, V(0.06, 0, 0.02), slits=((FRONT, 0.92), (RIGHT, 0.92)), blind=LEFT)
    tower(TOWERS[3], 1.90, V(0.05, 0, -0.04), slits=((RIGHT, 1.45), (RIGHT, 2.45), (BACK, 1.15), (BACK, 2.35)))
    tower(TOWERS[4], 1.75, V(-0.06, 0, -0.03), slits=((LEFT, 1.05), (LEFT, 2.05), (BACK, 1.55)), blind=RIGHT)
    part("turrets")
    bartizan(keep[2] - 0.03, keep[3] - 0.02, 2.98, (FRONT, RIGHT))
    bartizan(-1.13, keep[3] - 0.02, 3.22, (FRONT, LEFT))


# ------------------------------------------------------------------- materials

def linear(hex_code):
    out = []
    for i in (0, 2, 4):
        c = int(hex_code[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return (*out, 1.0)


def make_material(name):
    colour, texture, glow = MATERIALS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True       # exported as single-sided
    shader = m.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = linear(colour)
    shader.inputs["Roughness"].default_value = 0.45 if name == GOLD else 0.9
    shader.inputs["Specular IOR Level"].default_value = 0.25
    if glow:
        shader.inputs["Emission Strength"].default_value = glow
        shader.inputs["Emission Color"].default_value = linear(colour)
    if texture:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(os.path.join(TEXTURES, texture), check_existing=True)
        node.interpolation = "Closest"
        colour_out = node.outputs["Color"]
        if name in TINT:        # exported as the material's base colour factor
            mix = m.node_tree.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = TINT[name]
            m.node_tree.links.new(colour_out, mix.inputs[6])
            colour_out = mix.outputs[2]
        m.node_tree.links.new(colour_out, shader.inputs["Base Color"])
        if glow:
            m.node_tree.links.new(node.outputs["Color"], shader.inputs["Emission Color"])
    return m


def make_object(title, names):
    mesh = bpy.data.meshes.new(title)
    bm = bmesh.new()
    layer = bm.loops.layers.uv.new("UVMap")
    for points, uvs, mat in polygons:
        if mat not in names:
            continue
        f = bm.faces.new([bm.verts.new(gl(p)) for p in points])
        f.material_index = names.index(mat)
        for loop, uv in zip(f.loops, uvs):
            loop[layer].uv = uv
    bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="SHORT_EDGE")
    bm.to_mesh(mesh)
    bm.free()
    for name in names:
        mesh.materials.append(make_material(name))
    obj = bpy.data.objects.new(title, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------- checks

def game_box(points):
    return " ".join("%s %.3f..%.3f" % (axis, min(p[i] for p in points), max(p[i] for p in points)) for i, axis in enumerate("xyz"))


def check_shape(objects):
    total = 0
    for obj in objects:
        counts = {}
        for f in obj.data.polygons:
            name = obj.data.materials[f.material_index].name
            counts[name] = counts.get(name, 0) + 1
        total += len(obj.data.polygons)
        log(f"{obj.name}: {len(obj.data.polygons)} triangles", counts)
        log("  bounds in game axes:", game_box([V(v.co.x, v.co.z, -v.co.y) for v in obj.data.vertices]))
        log("  slivers under 1 mm2:", sum(1 for f in obj.data.polygons if f.area < 1e-6))
    log("Triangles:", total, " by part:", part_counts)
    door = [p for points, _, mat in polygons if mat in (DOOR_DARK, DOOR_LIT, DOOR_HOT) for p in points]
    log("Door planks in game axes:", game_box(door), " centre x %.3f" % ((min(p.x for p in door) + max(p.x for p in door)) / 2))


def check_facing(objects):
    """Looks at the castle from all round and counts hits on the back of a face: those
    would be holes in an engine that culls."""
    points, tris, owner = [], [], []
    for obj in objects:
        base = len(points)
        points += [v.co for v in obj.data.vertices]
        for f in obj.data.polygons:
            tris.append(tuple(base + i for i in f.vertices))
            owner.append(obj.data.materials[f.material_index].name)
    tree = BVHTree.FromPolygons(points, tris)
    hits, wrong, where = 0, {}, []
    for elevation in (5, 30, 60):
        for turn in range(0, 360, 30):
            a, e = math.radians(turn), math.radians(elevation)
            toward = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
            right = Vector((0, 0, 1)).cross(toward).normalized()
            up = toward.cross(right)
            for x in range(-60, 61):
                for y in range(-75, 76):
                    start = Vector((0, 0, 4.0)) + right * x * 0.062 + up * y * 0.062 + toward * 20.0
                    at, normal, i, _ = tree.ray_cast(start, -toward)
                    if i is None or at.z < 0:       # below the terrace nobody looks
                        continue
                    hits += 1
                    if normal.dot(toward) < -0.02:
                        wrong[owner[i]] = wrong.get(owner[i], 0) + 1
                        where.append((round(at.x, 2), round(at.z, 2), round(-at.y, 2)))
    log(f"Back faces seen from outside: {len(where)} of {hits} rays", wrong, "at", where[::max(1, len(where) // 12)])


def check_footprint():
    """Brick outside the layout's solid shapes would let bolts sink in or stop short."""
    far, worst = 0.0, None
    for points, _, mat in polygons:
        if mat != BRICK:
            continue
        for p in points:
            gaps = [max(b[0] - p.x, p.x - b[2], b[1] - p.z, p.z - b[3], 0.0) for b in BLOCKS.values()]
            gaps += [max(math.hypot(p.x - x, p.z - z) - r, 0.0) for x, z, r, _ in TOWERS]
            if min(gaps) > far:
                far, worst = min(gaps), p
    log(f"Brickwork reaches at most {far:.3f} m outside the layout's solids, at {tuple(round(c, 2) for c in worst)}")


def check_glb():
    with open(GLB, "rb") as f:
        data = f.read()
    doc = json.loads(data[20:20 + struct.unpack_from("<I", data, 12)[0]])
    log(f"castle.glb: {len(data)} bytes, nodes", [n["name"] for n in doc["nodes"]], "images", [i.get("name") for i in doc["images"]],
        "samplers", doc.get("samplers"))
    log("  slate base colour factor:", next(m["pbrMetallicRoughness"].get("baseColorFactor") for m in doc["materials"] if m["name"] == SLATE))
    for m in doc["meshes"]:
        count = sum(doc["accessors"][p["attributes"]["POSITION"]]["count"] for p in m["primitives"])
        log(f"  {m['name']}: {len(m['primitives'])} surfaces, {count} exported vertices,",
            [doc["materials"][p["material"]]["name"] for p in m["primitives"]])


# ---------------------------------------------------------------------- output

def export(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=True, export_yup=True,
                              export_apply=False, export_animations=False, export_image_format="AUTO",
                              export_materials="EXPORT")


# Name, focus, turn (0 is the front, 90 the right-hand side), elevation, metres across.
VIEWS = [("front", V(0, 3.55, 0), 32, 26, 9.6), ("back", V(0, 3.55, 0), 180 + 32, 26, 9.6),
         ("side", V(0, 4.0, 0), 90, 6, 9.6), ("gate", V(-0.42, 1.95, 1.35), -16, 14, 4.5)]


def shoot():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.seed = 7
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"

    # Midnight to the eye, a soft violet sky to the stone.
    world = bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    tree = world.node_tree
    seen, sky = tree.nodes["Background"], tree.nodes.new("ShaderNodeBackground")
    seen.inputs[0].default_value = linear("120a2e")
    sky.inputs[0].default_value = linear("b09ae0")
    sky.inputs[1].default_value = 1.7
    mix, path = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeLightPath")
    tree.links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    tree.links.new(sky.outputs[0], mix.inputs[1])
    tree.links.new(seen.outputs[0], mix.inputs[2])
    tree.links.new(mix.outputs[0], tree.nodes["World Output"].inputs[0])

    # A disc standing in for the terrace: whatever is below it is buried in the game.
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=3.35, depth=0.4, location=(0, 0, -0.2))
    rock = bpy.data.materials.new("Terrace")
    rock.use_nodes = True
    rock.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = linear("2a1850")
    rock.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    bpy.context.object.data.materials.append(rock)

    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.type = "ORTHO"
    scene.collection.objects.link(camera)
    scene.camera = camera
    lights = {}
    for name, colour, strength in (("Key", "ffa858", 24.0), ("Fill", "e8dcff", 3.0), ("Rim", "24c8ff", 12.0)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        light.data.color, light.data.energy, light.data.angle = linear(colour)[:3], strength, math.radians(6)
        scene.collection.objects.link(light)
        lights[name] = light
    # Doorway and window spill, where the game hangs its own lamps.
    for at, watts in ((V(-0.60, 0.95, 1.95), 26), (V(-0.60, 2.4, 2.0), 9), (V(1.3, 1.2, 1.6), 9)):
        lamp = bpy.data.objects.new("Spill", bpy.data.lights.new("Spill", "POINT"))
        lamp.data.color, lamp.data.energy, lamp.data.shadow_soft_size = linear("ffa030")[:3], watts, 0.2
        lamp.location = gl(at)
        scene.collection.objects.link(lamp)

    def aim(obj, focus, turn, elevation, distance=20.0):
        a, e = math.radians(turn), math.radians(elevation)
        toward = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        obj.location = gl(focus) + toward * distance
        obj.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()

    for title, focus, turn, elevation, scale in VIEWS:
        camera.data.ortho_scale = scale
        aim(camera, focus, turn, elevation)
        aim(lights["Key"], focus, turn - 55, 36)
        aim(lights["Fill"], focus, turn + 10, 50)
        aim(lights["Rim"], focus, turn + 112, 32)
        scene.render.filepath = os.path.join(PREVIEWS, f"castle_{title}.png")
        bpy.ops.render.render(write_still=True)
        log("Rendered", title)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    body = make_object("CastleBody", list(SHADOWED))
    glow = make_object("CastleGlow", [m for m in MATERIALS if m not in SHADOWED])
    objects = [body, glow]
    check_shape(objects)
    check_facing(objects)
    check_footprint()
    os.makedirs(PREVIEWS, exist_ok=True)
    export(objects)
    check_glb()
    shoot()
    log("DONE")


if __name__ == "__main__":
    open(REPORT, "w").close()
    try:
        log("Blender", bpy.app.version_string)
        main()
    except Exception:
        log(traceback.format_exc())
        sys.exit(1)
