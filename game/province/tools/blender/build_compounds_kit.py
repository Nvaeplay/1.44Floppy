"""Builds the province compound and landmark kit: seven .glb files plus preview panels.

Run it through run_blender.ps1, then join the panels with stitch_compounds_kit.py.
Everything here is written in Godot axes (+Y up, -Z north) in meters; to_blender()
turns points Z-up on the way out and the glTF exporter turns them back.

The .glb files carry no images. province_materials.gd binds the shared textures by
material name; the previews read the same textures straight from assets/textures.
"""

import math
import os
import random
import traceback

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "..", "assets"))
MODELS = os.path.join(ASSETS, "models")
TEXTURES = os.path.join(ASSETS, "textures")
PANELS = os.path.join(MODELS, "previews")
REPORT = os.path.join(HERE, "compounds_report.txt")

BRICK, TRIM, SLATE, AMETHYST = "PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_AmethystStone"
DARK, PLANK, BOG, IRON, GOLD = "PM_DarkWood", "PM_PlankWood", "PM_BogFoliage", "PM_Iron", "PM_Gold"
AMBER, CRYSTAL, TECH, CIRCUIT = "PM_AmberGlow", "PM_Crystal", "PM_ObsidianTech", "PM_CircuitGlow"

# name: (colour, metallic, roughness, emission strength, preview texture)
MATERIALS = {
    BRICK: ("#4B3568", 0.0, 0.85, 0.0, "p_castle_brick"),
    TRIM: ("#7560A6", 0.0, 0.75, 0.0, "p_trim_stone"),
    SLATE: ("#4A2C84", 0.0, 0.70, 0.0, "p_slate_roof"),
    AMETHYST: ("#583C90", 0.0, 0.80, 0.0, "p_amethyst_stone"),
    DARK: ("#4E2C3C", 0.0, 0.88, 0.0, "p_bark_wood"),
    PLANK: ("#5C3E4A", 0.0, 0.85, 0.0, "p_plank_wood"),
    BOG: ("#3E5A46", 0.0, 0.95, 0.0, "p_bog_foliage"),
    IRON: ("#221638", 0.55, 0.55, 0.0, None),
    GOLD: ("#E8A828", 0.65, 0.42, 0.0, None),
    AMBER: ("#FFC828", 0.0, 0.50, 2.0, None),
    CRYSTAL: ("#24C8FF", 0.0, 0.20, 1.6, None),
    TECH: ("#1C1630", 0.25, 0.55, 0.0, "p_obsidian_tech"),
    CIRCUIT: ("#68FFAE", 0.0, 0.50, 1.2, None),
}

UV = 0.25                       # texture repeats per meter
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


# --- Geometry -----------------------------------------------------------------

def newell(pts):
    n = Vector((0, 0, 0))
    for i, a in enumerate(pts):
        n += a.cross(pts[(i + 1) % len(pts)])
    return n


def grain_frame(n, grain):
    """Texture axes on a face: V follows the grain (or gravity), U x V = normal."""
    g = Vector(grain) if grain is not None else UP
    v = g - n * g.dot(n)
    if v.length < 0.3 * g.length:
        g = Vector((0, 0, -1)) if abs(n.z) < 0.7 else Vector((1, 0, 0))
        v = g - n * g.dot(n)
    v.normalize()
    return v.cross(n), v


class Part:
    """One mesh: flat-shaded polygons, each with a material and its own UVs."""

    def __init__(self, name, seed=1):
        self.name, self.faces, self.rng = name, [], random.Random(seed)

    def face(self, pts, mat, toward=None, grain=None, off=(0, 0), uv=None, tint=None):
        pts = [Vector(p) for p in pts]
        keep = [i for i in range(len(pts)) if (pts[i] - pts[i - 1]).length > 1e-5]
        pts = [pts[i] for i in keep]
        if len(pts) < 3:
            return
        uv = [uv[i] for i in keep] if uv else None
        n = newell(pts)
        if n.length < 1e-6:
            return
        if toward is not None and n.dot(Vector(toward)) < 0:
            pts.reverse()
            n = -n
            uv = uv[::-1] if uv else None
        n.normalize()
        if uv is None:
            uv = self.world_uv(pts, mat, n, grain, off)
        flat = all(abs((p - pts[0]).dot(n)) < 1e-4 for p in pts)
        tris = [(0, i, i + 1) for i in range(1, len(pts) - 1)]
        for pick in ([tuple(range(len(pts)))] if flat else tris):
            q = [pts[i] for i in pick]
            if newell(q).length > 1e-6:
                self.faces.append((q, mat, [uv[i] for i in pick], tint))

    def world_uv(self, pts, mat, n, grain, off):
        u, v = grain_frame(n, grain)
        k = UV / 2 if mat == TECH else UV          # the hexes read as scales at full rate
        us, vs = [p.dot(u) * k + off[0] for p in pts], [p.dot(v) * k + off[1] for p in pts]
        du = dv = 0.0
        mu, mv = (min(us) + max(us)) / 2, (min(vs) + max(vs)) / 2
        if mat == TRIM:
            # Settle small dressed stones on the middle of a painted block.
            if max(vs) - min(vs) < 0.24:
                row = 1 - 62 / 512
                dv = row + round((mv - row) * 4) / 4 - mv
                if max(us) - min(us) < 0.27:
                    dv = row - mv
                    du = self.rng.choice((93, 264, 432)) / 512 - mu
        elif mat == PLANK and max(us) - min(us) < 0.17:
            du = self.rng.choice((42, 130, 214, 298, 384, 468)) / 512 - mu
        return [(a + du, b + dv) for a, b in zip(us, vs)]

    def solid(self, faces, mat, grain=None, off=(0, 0), drop=None, hidden=(), tint=None):
        """Adds a closed shape whose faces wind one way, turned so that it faces out."""
        volume = sum(f[0].dot(f[i].cross(f[i + 1])) for f in faces for i in range(1, len(f) - 1))
        for k, f in enumerate(faces):
            f = f if volume > 0 else f[::-1]
            n = newell(f)
            if k in hidden or n.length < 1e-6 or (drop is not None and drop(n.normalized())):
                continue
            self.face(f, mat, None, grain, off, None, tint)

    def loft(self, mat, rings, grain=None, off=(0, 0), drop=None, caps=(True, True), tint=None):
        rings = [[Vector(p) for p in r] for r in rings]
        n = len(rings[0])
        faces = [[a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]]
                 for a, b in zip(rings, rings[1:]) for j in range(n)]
        faces += [rings[0][::-1], rings[-1]]
        hidden = [len(faces) - 2 + k for k in (0, 1) if not caps[k]]
        self.solid(faces, mat, grain, off, drop, hidden, tint)

    def block(self, mat, lo, hi, bevel=0.0, both=False, drop=None, turn=None, grain=None):
        """An upright box with a chamfered top edge (and bottom edge if both)."""
        x0, y0, z0 = lo
        x1, y1, z1 = hi
        b = bevel
        rings = [rect(x0, x1, z0, z1, y0)]
        if b:
            rings = [rect(x0 + b, x1 - b, z0 + b, z1 - b, y0), rect(x0, x1, z0, z1, y0 + b)] if both else rings
            rings += [rect(x0, x1, z0, z1, y1 - b), rect(x0 + b, x1 - b, z0 + b, z1 - b, y1)]
        else:
            rings.append(rect(x0, x1, z0, z1, y1))
        if turn is not None:
            rings = [[turn @ p for p in r] for r in rings]
        self.loft(mat, rings, grain, self.loose(mat), drop)

    def loose(self, mat):
        """Wood pieces each get their own patch of grain."""
        return (self.rng.random(), self.rng.random()) if mat in (DARK, PLANK) else (0, 0)

    def beam(self, mat, a, b, w, h, corner=0.0, up=UP, taper=1.0, drop=None, caps=(True, True), rod=False):
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        if abs(d.dot(up)) > 0.98:
            up = Vector((1, 0, 0)) if abs(d.x) < 0.9 else Vector((0, 0, 1))
        side = d.cross(up).normalized()
        top = side.cross(d)
        outline = cut_corners([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], corner)
        if rod:                                     # thin ironwork: three sides, one facing up
            outline = [(-w / 2, -h / 2), (w / 2, -h / 2), (0, h / 2)]
        rings = [[c + side * (x * k) + top * (y * k) for x, y in outline] for c, k in ((a, 1.0), (b, taper))]
        self.loft(mat, rings, d, self.loose(mat), drop, caps)

    def rope(self, mat, pts, w, h):
        for a, b in zip(pts, pts[1:]):
            self.beam(mat, a, b, w, h, caps=(False, False), rod=True)

    @property
    def count(self):
        return sum(len(f[0]) - 2 for f in self.faces)

    def points(self):
        return [p for f in self.faces for p in f[0]]

    def build(self, mats):
        verts, index, polys = [], {}, []
        for pts, *_ in self.faces:
            poly = []
            for p in pts:
                key = tuple(round(c, 5) for c in p)
                if key not in index:
                    index[key] = len(verts)
                    verts.append(to_blender(p))
                poly.append(index[key])
            polys.append(poly)
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], polys)
        if len(mesh.polygons) != len(self.faces):
            raise RuntimeError(f"{self.name}: Blender dropped faces")
        used = sorted({f[1] for f in self.faces})
        for name in used:
            mesh.materials.append(mats[name])
        # Each write below can add an attribute and leave earlier references stale,
        # so every layer is made and filled in one go.
        mesh.polygons.foreach_set("material_index", [used.index(f[1]) for f in self.faces])
        mesh.polygons.foreach_set("use_smooth", [False] * len(self.faces))
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for f in self.faces for at in f[2] for c in at])
        if any(f[3] for f in self.faces):
            shade = mesh.color_attributes.new("Tint", "FLOAT_COLOR", "CORNER")
            shade.data.foreach_set("color", [c for f in self.faces for _ in f[0] for c in (*(f[3] or (1, 1, 1)), 1)])
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def rect(x0, x1, z0, z1, y):
    return [Vector((x0, y, z0)), Vector((x1, y, z0)), Vector((x1, y, z1)), Vector((x0, y, z1))]


def ngon(apothem, y, sides=8, at=(0, 0), phase=0.5):
    """A regular ring; the default phase turns flats toward the X and Z axes."""
    r = apothem / math.cos(math.pi / sides)
    return [Vector((at[0] + r * math.cos((i + phase) * math.tau / sides), y,
                    at[1] + r * math.sin((i + phase) * math.tau / sides))) for i in range(sides)]


def cut_corners(outline, c):
    if not c:
        return outline
    out = []
    for i, p in enumerate(outline):
        p = Vector(p)
        for q in (Vector(outline[i - 1]), Vector(outline[(i + 1) % len(outline)])):
            d = q - p
            out.append(p + d * min(c / d.length, 0.4))
    return out


def pointed(a, spring, apex, n=3):
    """Half of a Gothic arch, from the springing (a, spring) up to (0, apex)."""
    rise = apex - spring
    r = (a * a + rise * rise) / (2 * a)
    end = math.asin(min(1.0, rise / r)) if r >= a else math.pi - math.asin(min(1.0, rise / r))
    return [(a - r + r * math.cos(end * i / n), spring + r * math.sin(end * i / n)) for i in range(n)] + [(0.0, apex)]


def outline_of(a, sill, spring, apex, n=3):
    half = pointed(a, spring, apex, n)
    return [(-a, sill)] + [(-x, y) for x, y in half] + [(x, y) for x, y in half[-2::-1]] + [(a, sill)]


class Plane:
    """A wall face: u runs along it, y up it, d out of it."""

    def __init__(self, origin, u, n, v=UP):
        self.o, self.u, self.n, self.v = Vector(origin), Vector(u).normalized(), Vector(n).normalized(), Vector(v).normalized()

    def at(self, u, y, d=0.0):
        return self.o + self.u * u + self.v * y + self.n * d

    def box(self, part, mat, u0, u1, y0, y1, d0, d1, bevel=0.0, back=False, ends=(0, 0)):
        """A box on the wall; ends pull the top edge in, sloping its outer face."""
        b = bevel
        rings = [[self.at(u0, y, d0), self.at(u1, y, d0), self.at(u1, y, d1), self.at(u0, y, d1)] for y in (y0, y1 - b)]
        if b:
            rings.append([self.at(u0 + b, y1, d0), self.at(u1 - b, y1, d0), self.at(u1 - b, y1, d1 - b), self.at(u0 + b, y1, d1 - b)])
        part.loft(mat, rings, None, part.loose(mat), None if back else (lambda n: n.dot(self.n) < -0.99))


def wall(part, plane, mat, u0, u1, y0, top, openings=(), breaks=()):
    """A wall face with pointed openings (centre, half width, sill, spring, apex)."""
    cuts = {round(u, 5) for u in (u0, u1, *breaks)}
    holes = []
    for c, a, sill, spring, apex in openings:
        half = pointed(a, spring, apex)
        arch = sorted({(round(c + s * x, 5), y) for x, y in half for s in (-1, 1)})
        holes.append((c, a, sill, arch))
        cuts |= {u for u, _ in arch}
        part.face([plane.at(c - a, y0), plane.at(c + a, y0), plane.at(c + a, sill), plane.at(c - a, sill)], mat, plane.n)
    cuts = sorted(cuts)

    def height(arch, u):
        for (ua, ya), (ub, yb) in zip(arch, arch[1:]):
            if ua - 1e-6 <= u <= ub + 1e-6:
                return lerp(ya, yb, (u - ua) / (ub - ua))

    for ua, ub in zip(cuts, cuts[1:]):
        mid = (ua + ub) / 2
        la = lb = y0
        for c, a, sill, arch in holes:
            if abs(mid - c) < a:
                la, lb = height(arch, ua), height(arch, ub)
        part.face([plane.at(ua, la), plane.at(ub, lb), plane.at(ub, top(ub)), plane.at(ua, top(ua))], mat, plane.n)


def lancet(body, glow, plane, opening, depth=0.4, band=0.2, proud=0.1, frame=TRIM, bars=2, mullions=1,
           pane=AMBER, sill=True, bar=0.09, bar_mat=None, arc=3):
    """Dressed surround, deep reveal, tracery and the lit pane at the back."""
    c, a, low, spring, apex = opening
    inner = [(c + x, y) for x, y in outline_of(a, low, spring, apex, arc)]
    outer = [(c + x, y) for x, y in outline_of(a + band, low, spring, apex + band * 1.35, arc)]
    middle = plane.at(c, (low + apex) / 2)
    for (p, q), (r, s) in zip(zip(inner, inner[1:]), zip(outer, outer[1:])):
        face = [plane.at(*p, proud), plane.at(*q, proud), plane.at(*s, proud), plane.at(*r, proud)]
        body.face(face, frame, plane.n, off=body.loose(frame))
        side = plane.at((r[0] + s[0]) / 2, (r[1] + s[1]) / 2) - middle
        body.face([plane.at(*r, proud), plane.at(*s, proud), plane.at(*s, -0.02), plane.at(*r, -0.02)], frame, side)
        body.face([plane.at(*p, proud), plane.at(*q, proud), plane.at(*q, -depth), plane.at(*p, -depth)], frame, -side)
    body.face([plane.at(c - a, low, proud), plane.at(c + a, low, proud), plane.at(c + a, low, -depth), plane.at(c - a, low, -depth)], frame, plane.v)
    if sill:
        plane.box(body, frame, c - a - band - 0.06, c + a + band + 0.06, low - 0.26, low, -0.02, proud + 0.12, 0.06)
    if pane:
        card = [((x - c + a) / (2 * a), (y - low) / (apex - low)) for x, y in inner]
        glow.face([plane.at(x, y, -depth) for x, y in inner], pane, plane.n, uv=card)
    d0, d1, m = -depth + 0.01, -depth + 0.14, bar_mat or frame
    half = pointed(a, spring, apex)

    def crown(x):
        for (xa, ya), (xb, yb) in zip(half, half[1:]):
            if xb <= x <= xa:
                return lerp(ya, yb, (xa - x) / (xa - xb))
        return spring

    def strip(p, q, w):
        """A flat tracery bar: a face and two edges."""
        dx, dy = q[0] - p[0], q[1] - p[1]
        k = w / 2 / math.hypot(dx, dy)
        nx, ny = -dy * k, dx * k
        ends = [(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny), (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)]
        body.face([plane.at(*e, d1) for e in ends], m, plane.n, grain=plane.u * dx + plane.v * dy)
        for i, s in ((0, 1), (2, -1)):
            e, f = ends[i], ends[i + 1]
            body.face([plane.at(*e, d1), plane.at(*f, d1), plane.at(*f, d0), plane.at(*e, d0)], m, plane.u * nx * s + plane.v * ny * s)

    posts = [a * (2 * (i + 1) / (mullions + 1) - 1) for i in range(mullions)]
    for x in posts:
        strip((c + x, low), (c + x, crown(abs(x))), bar * 1.15)
    for i in range(bars):
        y = lerp(low, spring, (i + 1) / (bars + (0 if mullions > 1 else 0.6)))
        strip((c - a, y), (c + a, y), bar)
    if mullions > 1:                                # small lancet heads between the posts
        stops = [-a, *posts, a]
        for l, r in zip(stops, stops[1:]):
            peak = (c + (l + r) / 2, spring + (r - l) * 0.75)
            if peak[1] < crown(abs((l + r) / 2)) - 0.05:
                strip((c + l, spring), peak, bar)
                strip(peak, (c + r, spring), bar)


def pinnacle(part, x, z, half, y0, y1, collar=0.12):
    """A square Gothic pinnacle: necking, steep spire and a knop."""
    h = y1 - y0
    def ring(k, y):
        return rect(x - k, x + k, z - k, z + k, y)
    part.loft(TRIM, [ring(half + collar, y0 + 0.1), ring(half + collar, y0 + 0.28), ring(half * 0.82, y0 + 0.42),
                     ring(half * 0.2, y0 + h * 0.80)], caps=(True, False))
    part.loft(TRIM, [ring(half * 0.2, y0 + h * 0.76), ring(half * 0.5, y0 + h * 0.84), ring(0, y1)])


def lantern(body, glow, hook, size=0.36, chain=0.25):
    """A hanging jar lantern: chain, cap, four bars, base and an amber core."""
    x, y, z = hook
    s = size / 2
    if chain:
        body.beam(IRON, (x, y, z), (x, y - chain, z), 0.04, 0.04, caps=(False, False))
    top = y - chain
    def ring(k, h):
        return rect(x - k, x + k, z - k, z + k, h)
    body.loft(IRON, [ring(s * 1.15, top - size * 0.45), ring(s * 1.15, top - size * 0.36), ring(s * 0.2, top)])
    low = top - size * 1.55
    body.loft(IRON, [ring(s * 0.8, low - size * 0.16), ring(s * 1.05, low - size * 0.08), ring(s * 1.05, low)])
    for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        k = s * 0.86
        body.beam(IRON, (x + i * k, low, z + j * k), (x + i * k, top - size * 0.45, z + j * k), 0.05, 0.05, caps=(False, False))
    jar(glow, (x, low, z), s * 0.72, size * 1.1)


def jar(glow, at, half, tall):
    x, y, z = at
    ring = [(x - half, z - half), (x + half, z - half), (x + half, z + half), (x - half, z + half)]
    for (xa, za), (xb, zb) in zip(ring, ring[1:] + ring[:1]):
        out = ((xa + xb) / 2 - x, 0, (za + zb) / 2 - z)
        glow.face([(xa, y, za), (xb, y, zb), (xb, y + tall, zb), (xa, y + tall, za)], AMBER, out,
                  uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def gem(part, mat, at, radius, low, high, sides=6, lean=(0, 0, 0), waist=(0.32, 0.62), turn=0.0):
    """A long faceted crystal: point, waist, shoulder, point."""
    c, lean = Vector(at), Vector(lean)
    levels = [(0.0, 0.0), (waist[0], 1.0), (waist[1], 0.92), (1.0, 0.0)]
    rings = []
    for t, k in levels:
        mid = c + UP * lerp(low, high, t) + lean * (t - 0.4)
        rings.append([mid + Vector((math.cos(i * math.tau / sides + turn), 0, math.sin(i * math.tau / sides + turn))) * radius * k
                      for i in range(sides)])
    for a, b, (ta, _), (tb, _) in zip(rings, rings[1:], levels, levels[1:]):
        for i in range(sides):
            j = (i + 1) % sides
            quad = [a[i], a[j], b[j], b[i]]
            out = sum(quad, Vector()) / 4 - (c + UP * lerp(low, high, (ta + tb) / 2) + lean * ((ta + tb) / 2 - 0.4))
            part.face(quad, mat, out, uv=[(i / sides, ta), ((i + 1) / sides, ta), ((i + 1) / sides, tb), (i / sides, tb)])


def rock(part, mat, at, size, rng, sides=6, sink=0.35):
    """A faceted boulder with a flat broken top."""
    x, y, z = at
    sx, sy, sz = size
    turn = rng.random() * math.tau
    tilt = rng.uniform(-0.25, 0.25)
    wild = [rng.uniform(0.8, 1.15) for _ in range(sides)]
    rings = []
    for h, k in ((-sink, 1.0), (0.45, 1.02), (0.82, 0.86), (1.0, 0.52)):
        ring = []
        for i in range(sides):
            a = turn + i * math.tau / sides
            dx, dz = math.cos(a) * sx * k * wild[i], math.sin(a) * sz * k * wild[i]
            ring.append(Vector((x + dx, y + sy * h + (dx * tilt if h > 0 else 0), z + dz)))
        rings.append(ring)
    part.loft(mat, rings, caps=(False, True))


# --- 1. Collegium hall ----------------------------------------------------------

ROW = (1 - 22 / 512) % 0.125           # where the painted slates' lower edges sit in V


def slate_side(part, frame, x0, x1, reach, slope, ridge, courses, lift=0.09):
    """Stepped slate courses. frame(x, out, y) places them; out is the distance from the ridge."""
    run = reach / courses
    fall = math.hypot(1, slope)
    nx, ny = slope / fall, 1 / fall
    for i in range(courses):
        o0, o1 = reach - run * i, reach - run * (i + 1)
        low = [frame(x, o0 + nx * lift, ridge - slope * o0 + ny * lift) for x in (x0, x1)]
        base = [frame(x, o0, ridge - slope * o0) for x in (x0, x1)]
        high = [frame(x, o1, ridge - slope * o1) for x in (x0, x1)]
        out = (base[0] - high[0]).cross(base[1] - base[0])
        out = out if out.y > 0 else -out
        shift, tall = (i % 2) * 0.0625, run * fall * UV
        part.face([low[0], low[1], high[1], high[0]], SLATE, out,
                  uv=[(x0 * UV + shift, ROW), (x1 * UV + shift, ROW), (x1 * UV + shift, ROW + tall), (x0 * UV + shift, ROW + tall)])
        part.face([low[0], low[1], base[1], base[0]], SLATE, base[0] - high[0])


def raised_slate(part, frame, x, out, slope, ridge, w, l, h):
    """One proud slate, tilted a little, that breaks the course line."""
    fall = math.hypot(1, slope)
    nx, ny = slope / fall, 1 / fall
    def at(dx, dl, d):
        o = out + dl / fall
        return frame(x + dx, o + nx * d, ridge - slope * o + ny * d)
    skew = part.rng.uniform(-0.05, 0.05)
    part.loft(SLATE, [[at(-w / 2, 0, 0), at(w / 2, 0, 0), at(w / 2 + skew, l, 0), at(-w / 2 + skew, l, 0)],
                      [at(-w / 2, 0, 0.05), at(w / 2, 0, 0.05), at(w / 2 + skew, l, h), at(-w / 2 + skew, l, h)]],
              caps=(False, True))


def buttress(body, plane, u):
    """A two-stage buttress whose weathered cap runs up to the eave."""
    def stage(mat, levels, caps=(False, True)):
        rings = [[plane.at(u - w, y, 0), plane.at(u + w, y, 0), plane.at(u + w, y, d), plane.at(u - w, y, d)] for y, w, d in levels]
        body.loft(mat, rings, drop=lambda n: n.dot(plane.n) < -0.99, caps=caps)
    stage(TRIM, [(-0.6, 0.56, 1.1), (0.55, 0.56, 1.1), (0.75, 0.45, 0.94)], (False, False))
    stage(BRICK, [(0.75, 0.45, 0.94), (3.35, 0.45, 0.94)], (False, False))
    stage(TRIM, [(3.3, 0.53, 1.04), (3.5, 0.53, 1.04), (4.1, 0.40, 0.60)], (True, False))
    stage(BRICK, [(4.1, 0.40, 0.58), (5.1, 0.40, 0.58)], (False, False))
    stage(TRIM, [(5.05, 0.49, 0.72), (5.25, 0.49, 0.72), (6.15, 0.42, 0.14)], (True, True))


def gable_coping(body, place, reach, slope, peak, width, thick=0.5):
    """Two raking copings; place(out, y, across) positions them, out signed."""
    for s in (-1, 1):
        rings = []
        fall = math.hypot(1, slope)
        nx, ny = slope / fall, 1 / fall
        c = 0.08
        for o in (reach, 0.0):
            def at(d, w):
                # The two halves meet on the centre line, so the head slides along the rake.
                q = o + nx * d
                return place(s * (q if o else 0.0), peak - slope * o + ny * d + (0 if o else slope * nx * d), w)
            rings.append([at(-thick, -width / 2), at(-thick, width / 2), at(-c, width / 2), at(0, width / 2 - c),
                          at(0, -width / 2 + c), at(-c, -width / 2)])
        body.loft(TRIM, rings, caps=(True, False))


def build_collegium():
    body, glow = Part("CollegiumBody", 11), Part("CollegiumGlow", 12)
    zc, hw, floor, ridge, slope = -0.4, 3.5, 0.5, 11.15, 1.27
    south, north = Plane((0, 0, zc + hw), (1, 0, 0), (0, 0, 1)), Plane((0, 0, zc - hw), (-1, 0, 0), (0, 0, -1))
    down = lambda n: n.y < -0.9

    body.loft(TRIM, [rect(-8.75, 8.75, zc - hw - 0.28, zc + hw + 0.28, y) for y in (-0.6, 0.4)]
              + [rect(-8.6, 8.6, zc - hw - 0.1, zc + hw + 0.1, 0.6)], caps=(False, True))

    window = (0.62, 1.95, 4.15, 5.3)
    fronts = [(x, *window) for x in (-6.7, -3.5, 3.5, 6.7)]
    backs = [(x, *window) for x in (-6.6, -3.35, 0, 3.35, 6.6)]
    eave = lambda u: 6.55
    wall(body, south, BRICK, -8.4, 8.4, 0.55, eave, fronts)
    wall(body, north, BRICK, -8.4, 8.4, 0.55, eave, backs)
    for plane, openings in ((south, fronts), (north, backs)):
        for o in openings:
            lancet(body, glow, plane, o, bars=2 if plane is south else 1)
    for u in (-5.05, 5.05):
        buttress(body, south, u)
    for u in (-5.0, -1.7, 1.7, 5.0):
        buttress(body, north, u)
    for plane in (south, north):                    # eave cornice
        plane.box(body, TRIM, -8.2, 8.2, 5.95, 6.3, -0.02, 0.32)

    # Main roof, open to the gable parapets at either end.
    for s in (-1, 1):
        frame = lambda x, o, y, s=s: Vector((x, y, zc + s * o))
        slate_side(body, frame, -8.15, 8.15, 4.0, slope, ridge, 6)
        body.face([frame(-8.15, 4.0, ridge - slope * 4), frame(8.15, 4.0, ridge - slope * 4),
                   frame(8.15, 3.4, ridge - slope * 4), frame(-8.15, 3.4, ridge - slope * 4)], SLATE, (0, -1, 0))
        for k in range(7 if s > 0 else 0):
            x, o = body.rng.uniform(-7.4, 7.4), body.rng.choice((0.6, 1.2, 1.75, 2.3, 2.9, 3.4))
            if s > 0 and abs(x) < 2.7:
                continue
            raised_slate(body, frame, x, o, slope, ridge, body.rng.uniform(0.45, 0.62), 0.55, body.rng.uniform(0.13, 0.19))
    body.loft(TRIM, [[Vector((x, ridge + y, zc + z)) for y, z in ((-0.2, -0.3), (0.12, -0.1), (0.12, 0.1), (-0.2, 0.3))] for x in (-8.15, 8.15)],
              caps=(False, False), drop=down)

    # End gables with grand traceried windows.
    for s in (-1, 1):
        end = Plane((s * 8.5, 0, zc), (0, 0, -s), (s, 0, 0))
        grand = (0, 1.25, 3.1, 6.2, 8.35)
        peak = ridge + 0.42
        wall(body, end, BRICK, -hw, hw, 0.55, lambda u: peak - 0.3 - slope * abs(u), [grand], (0,))
        lancet(body, glow, end, grand, 0.5, 0.26, 0.13, bars=3, mullions=2, bar=0.12)
        end.box(body, TRIM, -hw, hw, 1.9, 2.15, -0.02, 0.16, 0.07)
        gable_coping(body, lambda o, y, w, s=s: Vector((s * 8.38 + w, y, zc + o)), 3.75, slope, peak, 0.74)
        pinnacle(body, s * 8.38, zc, 0.26, peak - 0.22, 12.5)
        for t in (-1, 1):                           # corner towers
            x, z = s * 8.42, zc + t * 3.78
            def tier(hx, hz, y):
                return rect(x - hx, x + hx, z - hz, z + hz, y)
            body.loft(TRIM, [tier(0.58, 0.82, -0.6), tier(0.58, 0.82, 0.6), tier(0.48, 0.70, 0.82)], caps=(False, False))
            body.loft(BRICK, [tier(0.48, 0.70, 0.82), tier(0.48, 0.70, 4.2)], caps=(False, False))
            body.loft(TRIM, [tier(0.56, 0.78, 4.15), tier(0.56, 0.78, 4.38), tier(0.42, 0.55, 4.85)], caps=(True, False))
            body.loft(BRICK, [tier(0.42, 0.55, 4.85), tier(0.42, 0.50, 7.3)], caps=(False, False))
            pinnacle(body, x, z, 0.42, 7.25, 9.9, 0.10)

    # Entrance bay: a cross gable with its own window, over a projecting porch.
    zf, half, peak, pitch = 3.85, 1.95, 10.1, 1.4
    bay = Plane((0, 0, zf), (1, 0, 0), (0, 0, 1))
    over = (0, 0.95, 5.2, 7.0, 8.55)
    wall(body, bay, BRICK, -half, half, 0.55, lambda u: peak - 0.25 - pitch * abs(u), [over], (0,))
    lancet(body, glow, bay, over, 0.4, 0.22, 0.12, bars=2, mullions=2, bar=0.1)
    for s in (-1, 1):
        body.face([(s * half, 0.55, 2.9), (s * half, 0.55, zf), (s * half, 7.2, zf), (s * half, 7.2, 2.9)], BRICK, (s, 0, 0))
        slate_side(body, lambda x, o, y, s=s: Vector((s * o, y, x)), 0.45, zf - 0.2, 2.2, pitch, peak - 0.35, 4)
        def tier(w, d, y):
            x = s * 2.12
            return rect(x - w, x + w, zf - 0.6, zf + d, y)
        body.loft(TRIM, [tier(0.46, 0.62, -0.6), tier(0.46, 0.62, 0.6), tier(0.38, 0.52, 0.8)], caps=(False, False))
        body.loft(BRICK, [tier(0.38, 0.52, 0.8), tier(0.38, 0.52, 4.2)], caps=(False, False))
        body.loft(TRIM, [tier(0.45, 0.60, 4.15), tier(0.45, 0.60, 4.36), tier(0.34, 0.34, 4.8)], caps=(True, False))
        body.loft(BRICK, [tier(0.34, 0.34, 4.8), tier(0.34, 0.34, 6.9)], caps=(False, False))
        pinnacle(body, s * 2.12, zf - 0.08, 0.34, 6.85, 9.0, 0.09)
    gable_coping(body, lambda o, y, w: Vector((o, y, zf - 0.08 + w)), 2.0, pitch, peak, 0.56, 0.42)
    pinnacle(body, 0, zf - 0.08, 0.2, peak - 0.18, 11.3, 0.08)

    porch = Plane((0, 0, 4.42), (1, 0, 0), (0, 0, 1))
    door = (0, 0.92, floor, 2.25, 3.55)
    wall(body, porch, BRICK, -1.5, 1.5, -0.6, lambda u: 4.75 - 1.15 * abs(u), [door], (0,))
    lancet(body, glow, porch, door, 0.55, 0.26, 0.1, bars=0, mullions=0, pane=None, sill=False)
    for s in (-1, 1):
        body.face([(s * 1.5, -0.6, 3.8), (s * 1.5, -0.6, 4.42), (s * 1.5, 3.1, 4.42), (s * 1.5, 3.1, 3.8)], BRICK, (s, 0, 0))
    gable_coping(body, lambda o, y, w: Vector((o, y, 4.18 + w)), 1.72, 1.15, 5.0, 0.72, 0.34)
    pinnacle(body, 0, 4.2, 0.14, 4.95, 5.85, 0.06)

    # Double door, straps and rings.
    leaf = Plane((0, 0, 3.88), (1, 0, 0), (0, 0, 1))
    outline = outline_of(0.92, floor, 2.25, 3.55)
    for s in (-1, 1):
        half_leaf = [p for p in outline if p[0] * s >= 0]
        half_leaf += [(0, floor)]
        body.face([leaf.at(*p, 0.0) for p in half_leaf], PLANK, (0, 0, 1), off=(0.33 * s, 0.1))
        for y in (1.05, 2.15):
            leaf.box(body, IRON, min(s * 0.12, s * 0.9), max(s * 0.12, s * 0.9), y, y + 0.13, 0, 0.05)
        leaf.box(body, GOLD, s * 0.17 - 0.06, s * 0.17 + 0.06, 1.5, 1.72, 0, 0.09)
    leaf.box(body, DARK, -0.05, 0.05, floor, 3.45, 0, 0.07)

    for k, (w, z, y) in enumerate(((1.95, 5.0, 0.17), (1.72, 4.82, 0.335), (1.5, 4.64, floor))):
        body.block(TRIM, (-w, -0.6 if k == 0 else y - 0.17, 3.9), (w, y, z), 0.04, drop=lambda n: n.y < -0.9 or n.z < -0.9)
    for s in (-1, 1):                               # brazier pedestals
        x, z = s * 2.45, 4.62
        def ring(k, y):
            return rect(x - k, x + k, z - k, z + k, y)
        body.loft(TRIM, [ring(0.37, -0.6), ring(0.37, 0.3), ring(0.28, 0.42), ring(0.28, 1.05), ring(0.36, 1.13), ring(0.36, 1.27), ring(0.3, 1.33)],
                  caps=(False, True))
        body.loft(IRON, [ngon(0.12, 1.33, 6, (x, z)), ngon(0.30, 1.56, 6, (x, z)), ngon(0.24, 1.56, 6, (x, z)), ngon(0.05, 1.46, 6, (x, z))],
                  caps=(False, False))
        gem(glow, AMBER, (x, 1.45, z), 0.19, 0, 0.62, 5, (0.05 * s, 0, 0), (0.25, 0.5), s)
    return body, glow


# --- 2. Aqueduct bay ------------------------------------------------------------

def build_aqueduct_bay():
    body = Part("AqueductBayBody", 21)
    r, spring, half = 2.75, 2.85, 1.32
    steps = 11
    ring = [(r * math.cos(math.pi * i / steps), spring + r * math.sin(math.pi * i / steps)) for i in range(steps + 1)]
    for s in (-1, 1):
        side = Plane((0, 0, s * half), (1, 0, 0), (0, 0, s))
        for (xa, ya), (xb, yb) in zip(ring, ring[1:]):
            body.face([side.at(xa, ya), side.at(xb, yb), side.at(xb, 6.5), side.at(xa, 6.5)], BRICK, side.n)
        for t in (-1, 1):
            body.face([side.at(t * r, spring), side.at(t * 5, spring), side.at(t * 5, 6.5), side.at(t * r, 6.5)], BRICK, side.n)
            body.face([side.at(t * r, 0.5), side.at(t * 5, 0.5), side.at(t * 5, spring), side.at(t * r, spring)], AMETHYST, side.n)
    for (xa, ya), (xb, yb) in zip(ring, ring[1:]):  # soffit
        body.face([(xa, ya, -half), (xb, yb, -half), (xb, yb, half), (xa, ya, half)], BRICK, (-(xa + xb), 2 * spring - ya - yb - 0.01, 0))

    # Voussoirs: proud wedges on both faces, every other one longer.
    for i in range(steps):
        a0, a1 = math.pi * i / steps + 0.012, math.pi * (i + 1) / steps - 0.012
        key = i == steps // 2
        out = r + (0.86 if key else 0.68 if i % 2 else 0.56)
        proud, b = (0.27 if key else 0.17), 0.05
        for s in (-1, 1):
            def wedge(r0, r1, pad, d):
                return [Vector((q * math.cos(a), spring + q * math.sin(a), s * (half + d)))
                        for q, a in ((r0, a0 + pad), (r1, a0 + pad * 0.8), (r1, a1 - pad * 0.8), (r0, a1 - pad))]
            body.loft(TRIM, [wedge(r - 0.05, out, 0, -0.01), wedge(r - 0.05, out, 0, proud - b), wedge(r - 0.05 + b, out - b, 0.017, proud)],
                      caps=(False, True), grain=(math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2), 0))

    for t in (-1, 1):                               # piers, impost and seam pilasters
        inner = t * r
        body.face([(inner, 0.5, -half), (inner, 0.5, half), (inner, spring, half), (inner, spring, -half)], AMETHYST, (-t, 0, 0))
        ends = lambda n: n.x * t > 0.99
        x0, x1 = sorted((t * 2.45, t * 5))
        foot = lambda k, y: rect(*sorted((t * (2.45 + k), t * 5)), -1.6 + k, 1.6 - k, y)
        body.loft(AMETHYST, [foot(0, -1.0), foot(0, 0.32)], caps=(False, False), drop=ends)
        body.loft(TRIM, [foot(-0.0, 0.32), foot(-0.0, 0.52), foot(0.2, 0.72)], caps=(False, True), drop=ends)
        cap = lambda k, y: rect(*sorted((t * (2.52 + k), t * 5)), -1.56 + k, 1.56 - k, y)
        body.loft(TRIM, [cap(0.18, 2.42), cap(0, 2.56), cap(0, 2.78), cap(0.12, 2.86)], drop=ends)
        for s in (-1, 1):
            post = Plane((0, 0, s * half), (1, 0, 0), (0, 0, s))
            u0, u1 = sorted((t * 4.45, t * 5))
            for mat, lo, hi, d in ((AMETHYST, 0.6, 2.5, 0.2), (BRICK, 2.8, 6.5, 0.2)):
                rings = [[post.at(u0, y, 0), post.at(u1, y, 0), post.at(u1, y, d), post.at(u0, y, d)] for y in (lo, hi)]
                body.loft(mat, rings, caps=(False, False), drop=lambda n: ends(n) or n.dot(post.n) < -0.99)
        # The joining face is flat, so neighbours butt together without a gap.
        body.face([(t * 5, -1, -1.6), (t * 5, -1, 1.6), (t * 5, 0.6, 1.6), (t * 5, 0.6, -1.6)], AMETHYST, (t, 0, 0))
        body.face([(t * 5, 0.6, -1.52), (t * 5, 0.6, 1.52), (t * 5, 7.05, 1.52), (t * 5, 7.05, -1.52)], BRICK, (t, 0, 0))

    # String course, trough and coping.
    for s in (-1, 1):
        band = [(-0.0, 1.30, 6.42), (0, 1.54, 6.5), (0, 1.54, 6.7), (0, 1.42, 6.8)]
        body.loft(TRIM, [[Vector((x, y, s * z)) for _, z, y in band] + [Vector((x, 6.8, s * 1.3))] for x in (-5, 5)], caps=(False, False),
                  drop=lambda n: n.z * s < -0.9)
        body.face([(-5, 6.75, s * 1.42), (5, 6.75, s * 1.42), (5, 7.75, s * 1.42), (-5, 7.75, s * 1.42)], BRICK, (0, 0, s))
        body.face([(-5, 7.05, s * 0.86), (5, 7.05, s * 0.86), (5, 7.75, s * 0.86), (-5, 7.75, s * 0.86)], AMETHYST, (0, 0, -s))
        for t in (-1, 1):
            body.face([(t * 5, 7.05, s * 0.86), (t * 5, 7.05, s * 1.42), (t * 5, 7.75, s * 1.42), (t * 5, 7.75, s * 0.86)], BRICK, (t, 0, 0))
        for k in range(5):
            x0, x1 = -5 + 2 * k, -3 + 2 * k
            g = 0.02
            tall = 8.0 if k % 2 == 0 else 7.95
            y0, z0, z1, b = 7.72, 0.78, 1.6, 0.07
            lo = lambda y, i: rect(x0 + (0 if k == 0 else g) + (0 if k == 0 else i), x1 - (0 if k == 4 else g) - (0 if k == 4 else i),
                                   *sorted((s * (z0 + i), s * (z1 - i))), y)
            body.loft(TRIM, [lo(y0, 0), lo(tall - b, 0), lo(tall, b)])
            for x in (x0 + 0.5, x0 + 1.5):          # corbels under the coping
                side = Plane((x, 0, s * 1.42), (1, 0, 0), (0, 0, s))
                body.loft(TRIM, [[side.at(-0.13, 7.3, 0), side.at(0.13, 7.3, 0), side.at(0.13, 7.3, 0.04), side.at(-0.13, 7.3, 0.04)],
                                 [side.at(-0.13, 7.52, 0), side.at(0.13, 7.52, 0), side.at(0.13, 7.52, 0.15), side.at(-0.13, 7.52, 0.15)],
                                 [side.at(-0.13, 7.72, 0), side.at(0.13, 7.72, 0), side.at(0.13, 7.72, 0.15), side.at(-0.13, 7.72, 0.15)]],
                          drop=lambda n, m=side.n: n.dot(m) < -0.99, caps=(True, False))
    body.face([(-5, 7.05, -0.86), (5, 7.05, -0.86), (5, 7.05, 0.86), (-5, 7.05, 0.86)], AMETHYST, UP)
    return (body,)


# --- 3. Cistern -----------------------------------------------------------------

COBALT = (0.10, 0.55, 1.0)


def build_cistern():
    body = Part("CisternBody", 31)
    no_floor = lambda n: n.y < -0.9
    body.loft(TRIM, [ngon(3.5, -0.6), ngon(3.5, 0.08), ngon(3.38, 0.2), ngon(3.1, 0.2)], caps=(False, False))
    # Tank wall: outer face, inner face down to the sunken floor. The floor stays just
    # above the ground line, or level terrain would cover it.
    outer, inner, floor = 3.16, 2.78, 0.12
    for i in range(8):
        j = (i + 1) % 8
        a, b = ngon(outer, 0), ngon(inner, 0)
        out = a[i] + a[j]
        lift = lambda p, y: Vector((p.x, y, p.z))
        body.face([lift(a[i], 0.2), lift(a[j], 0.2), lift(a[j], 0.82), lift(a[i], 0.82)], BRICK, out)
        cobalt = tuple(lerp(1, c, 0.55) for c in COBALT)
        body.face([lift(b[i], floor), lift(b[j], floor), lift(b[j], 0.82), lift(b[i], 0.82)], TRIM, -out, tint=cobalt)
    body.face([Vector((p.x, floor, p.z)) for p in ngon(inner, 0)], TRIM, UP, tint=COBALT)
    body.loft(TRIM, [ngon(1.15, floor), ngon(1.05, floor + 0.12)], caps=(False, True), tint=COBALT)

    for i in range(8):
        mid = i * math.tau / 8                     # flats: one faces +X
        n = Vector((math.cos(mid), 0, math.sin(mid)))
        side = Plane((0, 0, 0), (-n.z, 0, n.x), n)
        run = 0.93
        # Coping in two stones, then the wrought-iron fence.
        for u0, u1 in ((-1.12, -0.012), (0.012, 1.12)):
            rings = [[side.at(u0, y, d0), side.at(u1, y, d0), side.at(u1, y, d1), side.at(u0, y, d1)]
                     for y, d0, d1 in ((0.78, 2.70, 3.26), (0.94, 2.70, 3.26), (1.0, 2.77, 3.19))]
            body.loft(TRIM, rings)
        c = 2.98
        for y, h in ((1.07, 0.05), (1.56, 0.07)):
            body.beam(IRON, side.at(-run, y, c), side.at(run, y, c), 0.08, h * 1.4, caps=(False, False), rod=True)
        posts = [-run + 0.02 + (2 * run - 0.04) * k / 5 for k in range(6)]
        for u in posts[1:-1]:
            body.beam(IRON, side.at(u, 1.0, c), side.at(u, 1.54, c), 0.045, 0.045, caps=(False, False))
            tip = [side.at(u + du, 1.59, c + dd) for du, dd in ((-0.055, -0.04), (0.055, -0.04), (0, 0.06))]
            body.loft(IRON, [tip, [side.at(u, 1.75, c)] * 3], caps=(False, False))
        for ua, ub in zip(posts, posts[1:]):       # pointed heads between the bars
            peak = side.at((ua + ub) / 2, 1.52, c)
            for u in (ua, ub):
                body.beam(IRON, side.at(u, 1.3, c), peak, 0.05, 0.045, up=n, caps=(False, False), rod=True)

        corner = mid + math.tau / 16
        turn = Matrix.Translation((math.cos(corner) * 3.24, 0, math.sin(corner) * 3.24)) @ Matrix.Rotation(-corner, 4, "Y")
        k = 0.30
        def ring(h, y):
            return [turn @ p for p in rect(-h, h, -h, h, y)]
        body.loft(TRIM, [ring(k + 0.02, 0.1), ring(k + 0.02, 0.32), ring(k - 0.03, 0.4)], caps=(False, False))
        body.loft(BRICK, [ring(k - 0.03, 0.4), ring(k - 0.03, 1.42)], caps=(False, False))
        body.loft(TRIM, [ring(k - 0.03, 1.38), ring(k + 0.02, 1.44), ring(k + 0.02, 1.6), ring(k - 0.1, 1.8)])
    return (body,)


# --- 4. Stilt hut ---------------------------------------------------------------

DECK = 1.6


def piling(body, x, z, low, top, half, rng, moss=True, water=0.0):
    """A hewn log: six sides, off plumb, with a skirt of moss where it stands in the bog."""
    lean = Vector((rng.uniform(-0.10, 0.10), 0, rng.uniform(-0.10, 0.10)))
    phase = rng.random()
    def ring(y, k):
        t = (top - y) / (top - low)
        return [p + lean * t for p in ngon(half * k, y, 6, (x, z), phase)]
    body.loft(DARK, [ring(low, 1.18), ring(lerp(low, top, 0.55), 1.0), ring(top, 0.94)], off=(rng.random(), rng.random()), caps=(False, True))
    if moss:
        foot = ring(low + 0.02, 1.75)
        mid = [p + UP * rng.uniform(-0.12, 0.2) for p in ring(water, 1.5)]
        head = [p + UP * rng.uniform(-0.22, 0.36) for p in ring(water + 0.38, 1.06)]
        body.loft(BOG, [foot, mid, head], caps=(False, True))


def build_hut():
    body, glow = Part("HutBody", 41), Part("HutGlow", 42)
    rng = random.Random(44)

    for x in (-2.5, 2.5):
        for z in (-2.5, 2.5):
            piling(body, x, z, -2.2, DECK - 0.12, 0.25, rng, water=-0.55)
    for a, b in (((-2.5, -2.5), (2.5, -2.5)), ((-2.5, 2.5), (2.5, 2.5)), ((-2.5, -2.5), (-2.5, 2.5)), ((2.5, -2.5), (2.5, 2.5))):
        off = Vector((0, 0, 0.17 * math.copysign(1, a[1]))) if a[1] == b[1] else Vector((0.17 * math.copysign(1, a[0]), 0, 0))
        for k, (p, q) in enumerate(((a, b), (b, a))):
            o = off * (1.0 if k else 1.45)
            body.beam(DARK, Vector((p[0], -0.45, p[1])) + o, Vector((q[0], 1.2, q[1])) + o, 0.13, 0.2, 0.0)

    # Deck: planks run across, over a frame of heavy joists.
    for z in (-2.82, 2.82):
        body.beam(DARK, (-2.96, DECK - 0.27, z), (2.96, DECK - 0.27, z), 0.26, 0.3)
    for x in (-2.8, 0, 2.8):
        body.beam(DARK, (x, DECK - 0.27, -2.7), (x, DECK - 0.27, 2.7), 0.24, 0.28, caps=(False, False))
    n = 13
    for i in range(n):
        z0, z1 = -3 + 6 * i / n + 0.012, -3 + 6 * (i + 1) / n - 0.012
        x0, x1 = -3 + rng.uniform(0, 0.12), 3 - rng.uniform(0, 0.12)
        cut = rng.uniform(-1.5, 1.5) if i % 3 == 1 else None
        for xa, xb in (((x0, cut - 0.012), (cut + 0.012, x1)) if cut is not None else ((x0, x1),)):
            body.block(PLANK, (xa, DECK - 0.12, z0), (xb, DECK, z1), grain=(1, 0, 0))

    # Cabin: board walls under a sway-backed roof.
    cx, hw, zb, zf, reach, eave = 0.1, 2.1, -2.7, 0.75, 2.85, 3.62
    front, back = zf + 0.72, zb - 0.28

    def ridge(z):
        t = (z - back) / (front - back)
        return 6.15 + 0.62 * (2 * t - 1) ** 2 + 0.22 * t * t

    def skin(z, s, side):
        """Roof surface: steep at the ridge, flaring out at the eave. s runs 0..1 down it."""
        low = eave + 0.16 * math.sin(z * 1.7 + side) + (0.14 if side < 0 else -0.10)
        lean = 0.12 * (1 - s)
        return Vector((cx + lean + side * reach * s, lerp(low, ridge(z), max(0.0, 1 - s) ** 1.32), z))

    def roof_top(z, x):
        side = 1 if x >= cx else -1
        s = 0.0
        for _ in range(30):
            s = min(1.0, max(0.0, s + (abs(x - cx) - abs(skin(z, s, side).x - cx)) / reach))
        return skin(z, s, side).y - 0.08

    south = Plane((cx, 0, zf), (1, 0, 0), (0, 0, 1))
    north = Plane((cx, 0, zb), (-1, 0, 0), (0, 0, -1))
    breaks = (-1.6, -1.05, -0.5, 0.12, 0.6, 1.1, 1.65)
    door = (0.55, 0.52, DECK, 2.95, 3.6)
    peep = (-1.0, 0.36, 2.55, 3.0, 3.42)
    wall(body, south, PLANK, -hw, hw, DECK, lambda u: roof_top(zf, cx + u), [door, peep], breaks)
    lancet(body, glow, south, door, 0.12, 0.16, 0.1, DARK, 0, 0, None, False)
    lancet(body, glow, south, peep, 0.14, 0.12, 0.08, DARK, 1, 1, AMBER, True, 0.07)
    wall(body, north, PLANK, -hw, hw, DECK, lambda u: roof_top(zb, cx - u), (), breaks)
    for s in (-1, 1):
        flank = Plane((cx + s * hw, 0, (zb + zf) / 2), (0, 0, -s), (s, 0, 0))
        long = (zf - zb) / 2
        window = (0.1, 0.52, 2.2, 2.85, 3.38)
        tops = lambda u, s=s, f=flank: roof_top(f.at(u, 0).z, cx + s * hw)
        wall(body, flank, PLANK, -long, long, DECK, tops, [window], (-0.9, 0.9))
        lancet(body, glow, flank, window, 0.14, 0.14, 0.09, DARK, 1, 1, AMBER, True, 0.08)
        for z in (zb, zf):                          # crooked corner posts
            body.beam(DARK, (cx + s * hw, DECK, z), (cx + s * (hw + 0.05), roof_top(z, cx + s * hw) + 0.05, z), 0.26, 0.26, 0.05, caps=(False, False))
        flank.box(body, DARK, -long, long, DECK, DECK + 0.24, 0, 0.1)
    for plane in (south, north):
        for u0, u1 in (((-hw, -0.2), (1.25, hw)) if plane is south else ((-hw, hw),)):
            plane.box(body, DARK, u0, u1, DECK, DECK + 0.24, 0, 0.1)
        plane.box(body, DARK, -hw, hw, 3.92, 4.12, 0, 0.12)
    leaf = Plane((cx + 0.55, 0, zf - 0.11), (1, 0, 0), (0, 0, 1))
    body.face([leaf.at(*p) for p in outline_of(0.52, DECK, 2.95, 3.6)], PLANK, (0, 0, 1), off=(0.4, 0))
    for y in (2.0, 2.85):
        leaf.box(body, IRON, -0.5, 0.34, y, y + 0.11, 0, 0.04)
    leaf.box(body, GOLD, 0.3, 0.4, 2.42, 2.56, 0, 0.09)

    # Slate courses.
    cols, rows = 6, 5
    zs = [lerp(back, front, i / cols) for i in range(cols + 1)]
    for side in (-1, 1):
        for r in range(rows):
            s1, s0 = 1 - r / rows, 1 - (r + 1) / rows
            drop = [rng.uniform(0.005, 0.045) for _ in range(cols + 1)]
            ends = rng.uniform(-0.07, 0.07)
            for i in range(cols):
                quad, edge = [], []
                for k in (i, i + 1):
                    z = zs[k] + (ends if k in (0, cols) else 0)
                    top, bot = skin(z, s0, side), skin(z, s1 + drop[k], side)
                    n_ = Vector((side * 0.7, 0.72, 0))
                    quad.append((bot + n_ * 0.12, top))
                    # The lowest course reaches down to the boarded underside.
                    edge.append((bot + n_ * 0.12, bot - n_ * 0.04 if r else skin(z, 1.0, side) - UP * 0.13))
                (a, b), (c, d) = quad
                span = (a - b).length * UV
                uv = [(a.z * UV + r * 0.0625, ROW), (c.z * UV + r * 0.0625, ROW), (d.z * UV + r * 0.0625, ROW + span), (b.z * UV + r * 0.0625, ROW + span)]
                body.face([a, c, d, b], SLATE, (side, 1, 0), uv=uv)
                (a, b), (c, d) = edge
                body.face([a, c, d, b], SLATE, (side, -0.3, 0))
        for i in range(0, cols, 2):                 # boarded underside
            for s0, s1 in ((0.0, 0.2), (0.2, 0.45), (0.45, 0.7), (0.7, 1.0)):
                pts = [skin(z, s, side) - UP * 0.11 for z, s in ((zs[i], s0), (zs[i + 2], s0), (zs[i + 2], s1), (zs[i], s1))]
                body.face(pts, PLANK, (-side * 0.3, -1, 0), grain=(1, 0, 0))
        for z, tip in ((front + 0.02, 0.36), (back - 0.02, 0.16)):  # barge boards, crossed at the ridge
            stops = [1.05, 0.66, 0.32, 0.0]
            for s0, s1 in zip(stops, stops[1:]):
                a, b = skin(z, s0, side), skin(z, s1, side)
                if s1 == 0:
                    b = b + (b - a).normalized() * tip
                body.beam(DARK, a - UP * 0.02, b - UP * 0.02, 0.14 if side > 0 else 0.12, 0.28, caps=(s0 > 1, s1 == 0))
        for _ in range(5):                          # slipped slates
            z, s = rng.uniform(back + 0.4, front - 0.5), rng.uniform(0.25, 0.85)
            p, q = skin(z, s, side), skin(z, s + 0.18, side)
            d, across = q - p, Vector((0.05 * side, 0, 0.27))
            n_ = d.cross(across).normalized()
            n_ = n_ if n_.y > 0 else -n_
            body.loft(SLATE, [[p - across, p + across, q + across, q - across],
                              [p - across + n_ * 0.12, p + across + n_ * 0.12, q + across + n_ * 0.21, q - across + n_ * 0.21]], caps=(False, True))
        for _ in range(3):                          # moss pads
            z, s = rng.uniform(back + 0.3, front - 0.8), rng.uniform(0.35, 0.75)
            ring = []
            for k in range(6):
                a = k * math.tau / 6
                size = rng.uniform(0.75, 1.2)
                ring.append(skin(z + 0.42 * size * math.cos(a), s + 0.13 * size * math.sin(a), side))
            n_ = Vector((side * 0.72, 0.7, 0))
            mid = sum(ring, Vector()) / 6
            body.loft(BOG, [[p + n_ * 0.02 for p in ring], [lerp(mid, p, 0.72) + n_ * 0.17 for p in ring]], caps=(False, True))
    for za, zb_ in zip(zs[::2], zs[2::2]):          # ridge log
        body.beam(DARK, skin(za, 0, 1) + UP * 0.05, skin(zb_, 0, 1) + UP * 0.05, 0.24, 0.2, 0.05, caps=(za == zs[0], zb_ == zs[-1]))

    # Porch lean-to on the west side, with the lanterns hanging at its corners.
    ax0, ax1, zt, zl = -2.86, 0.02, zf + 0.02, 2.82
    def awning(x, t):
        u = (x - ax0) / (ax1 - ax0)
        return Vector((x, lerp(4.35, 3.58, t ** 0.8) + 0.12 * math.sin(u * 3.1 + 2.2) + 0.10 * t * (1 - u), lerp(zt, zl, t)))
    xs = [lerp(ax0, ax1, i / 3) for i in range(4)]
    for r in range(3):
        t1, t0 = 1 - r / 3, 1 - (r + 1) / 3
        for xa, xb in zip(xs, xs[1:]):
            lift = Vector((0, 0.10, 0.03))
            a, b, c, d = awning(xa, t1) + lift, awning(xb, t1) + lift, awning(xb, t0), awning(xa, t0)
            body.face([a, b, c, d], SLATE, UP, uv=[(xa * UV + r * 0.0625, ROW), (xb * UV + r * 0.0625, ROW), (xb * UV + r * 0.0625, ROW + 0.18), (xa * UV + r * 0.0625, ROW + 0.18)])
            lip = UP * (0.03 if r else 0.10)
            body.face([a, b, awning(xb, t1) - lip, awning(xa, t1) - lip], SLATE, (0, 0, 1))
    for xa, xb in zip(xs, xs[1:]):
        for t0, t1 in ((0, 0.33), (0.33, 1)):
            body.face([awning(x, t) - UP * 0.09 for x, t in ((xa, t0), (xb, t0), (xb, t1), (xa, t1))], PLANK, (0, -1, 0), grain=(0, 0, 1))
    for x in (ax0, ax1):
        body.beam(DARK, awning(x, 0) - UP * 0.03, awning(x, 1.06) - UP * 0.03, 0.12, 0.24)
    body.beam(DARK, awning(ax0, 0.93) - UP * 0.2, awning(ax1, 0.93) - UP * 0.2, 0.17, 0.2)
    for x, lean in ((-2.66, 0.09), (-0.34 - 1.2, -0.07)):
        top = awning(x, 0.93) - UP * 0.25
        body.beam(DARK, (x + lean, DECK, 2.62), top, 0.21, 0.21, 0.04, caps=(False, False))
        body.beam(DARK, (x + lean * 0.4, 2.85, 2.62), top + Vector((0.55, 0.02, 0)), 0.11, 0.13, caps=(False, False))
    for x, z in ((-2.3, 2.66), (-0.12, 2.6)):
        lantern(body, glow, (x, awning(x, 0.93).y - 0.26, z), 0.36, 0.16)

    # Rails around the porch, open where the boardwalk lands.
    posts = [(-2.84, 2.84, 1.02), (-2.84, 1.2, 0.92), (2.84, 2.84, 1.1), (2.84, 0.95, 0.95), (1.62, 2.84, 0.98)]
    for x, z, h in posts:
        body.block(DARK, (x - 0.12, DECK - 0.3, z - 0.12), (x + 0.12, DECK + h, z + 0.12), 0.05)
    for (xa, za), (xb, zb_) in (((-2.84, 2.84), (-2.84, 1.2)), ((2.84, 2.84), (2.84, 0.95)), ((2.84, 2.84), (1.62, 2.84))):
        for y, sag in ((0.78, 0.05), (0.42, -0.06)):
            body.beam(DARK, (xa, DECK + y + sag, za), (xb, DECK + y - sag, zb_), 0.09, 0.12, caps=(False, False))

    # Chimney, crooked, standing on the north-east slope.
    base = Vector((1.35, 0, -1.7))
    def stack(h, y, dx=0.0):
        return [p + Vector((dx, 0, dx * 0.4)) for p in rect(base.x - h, base.x + h, base.z - h, base.z + h, y)]
    body.loft(BRICK, [stack(0.42, 3.9), stack(0.40, 5.4, 0.03), stack(0.34, 6.85, 0.13)], caps=(False, False))
    body.loft(TRIM, [stack(0.36, 6.8, 0.13), stack(0.47, 6.9, 0.14), stack(0.47, 7.06, 0.14), stack(0.34, 7.16, 0.15)])
    body.loft(IRON, [stack(0.17, 7.14, 0.15), stack(0.14, 7.42, 0.18)])

    # A barrel, two jars and hanging moss.
    for x, z, r, h, mat in ((-2.25, 1.55, 0.30, 0.78, PLANK), (-1.62, 1.18, 0.19, 0.46, AMETHYST), (2.35, 1.35, 0.24, 0.58, AMETHYST)):
        wide = 1.18 if mat == PLANK else 1.3
        body.loft(mat, [ngon(r * 0.85, DECK, 7, (x, z)), ngon(r * wide, DECK + h * 0.48, 7, (x, z)), ngon(r * (0.88 if mat == PLANK else 0.6), DECK + h, 7, (x, z))],
                  caps=(False, True), off=(rng.random(), rng.random()))
        if mat == PLANK:
            for y in (0.2, 0.74):
                k = lerp(0.85, wide, min(y, 1 - y) * 2.05) * r + 0.02
                body.loft(IRON, [ngon(k, DECK + h * y, 7, (x, z)), ngon(k, DECK + h * y + 0.07, 7, (x, z))])
    for z, side, long in ((-2.4, 1, 0.8), (-1.2, 1, 0.55), (0.3, 1, 0.9), (-1.9, -1, 0.7), (-0.5, -1, 0.95), (1.1, -1, 0.6)):
        p = skin(z, 0.97, side) - UP * 0.02
        ring = [p + Vector((dx, 0, dz)) for dx, dz in ((-0.04, -0.15), (0.05, 0.0), (-0.04, 0.16))]
        body.loft(BOG, [ring, [lerp(p, q, 0.75) - UP * long * 0.55 for q in ring], [p - UP * long] * 3], caps=(False, False))
    return body, glow


# --- 5. Boardwalk ---------------------------------------------------------------

def build_boardwalk():
    body, glow = Part("BoardwalkBody", 51), Part("BoardwalkGlow", 52)
    rng = random.Random(55)
    n = 14
    for i in range(n):
        x0, x1 = -3 + 6 * i / n, -3 + 6 * (i + 1) / n
        x0, x1 = x0 + (0.0 if i == 0 else 0.014), x1 - (0.0 if i == n - 1 else 0.014)
        z0, z1 = -1.4 + rng.uniform(0, 0.09), 1.4 - rng.uniform(0, 0.09)
        body.block(PLANK, (x0, -0.11, z0), (x1, 0, z1), grain=(0, 0, 1))
    for z in (-0.95, 0.95):
        body.beam(DARK, (-3, -0.24, z), (3, -0.24, z), 0.2, 0.26)
    for x in (-2.7, 0, 2.7):
        body.beam(DARK, (x, -0.33, -1.36), (x, -0.33, 1.36), 0.2, 0.2)
    for x in (-2.55, 2.55):
        for z in (-1.0, 1.0):
            piling(body, x, z, -2.5, -0.12, 0.17, rng, water=-0.95)
        for s in (-1, 1):
            body.beam(DARK, (x + s * 0.12, -1.35, -1.0 * s), (x + s * 0.12, -0.42, 1.0 * s), 0.09, 0.15, caps=(False, False))
    for s in (-1, 1):
        body.beam(DARK, (-2.5, -1.3, 1.0 * s), (-0.7, -0.36, 0.98 * s), 0.12, 0.14, caps=(False, False))
        body.beam(DARK, (2.5, -1.3, 1.0 * s), (0.7, -0.36, 0.98 * s), 0.12, 0.14, caps=(False, False))
    lit = (2.7, 1)
    for s in (-1, 1):
        tops = {}
        for x in (-2.7, 0, 2.7):
            tall = 1.05 if (x, s) == lit else 0.78 + rng.uniform(-0.06, 0.08)
            w, z = 0.115, s * 1.27
            tops[x] = tall
            dx = rng.uniform(-0.03, 0.03)
            body.loft(DARK, [rect(x - w, x + w, z - w, z + w, -0.5), rect(x - w + dx, x + w + dx, z - w, z + w, tall - 0.06),
                             rect(x - w * 0.6 + dx, x + w * 0.6 + dx, z - w * 0.6, z + w * 0.6, tall)], off=(rng.random(), rng.random()))
            y = min(tall, 0.8) - 0.17
            k = w + 0.025
            body.loft(PLANK, [rect(x - k + dx, x + k + dx, z - k, z + k, y - 0.05), rect(x - k + dx, x + k + dx, z - k, z + k, y + 0.05)])
        for xa, xb in ((-2.7, 0), (0, 2.7)):
            ya, yb = min(tops[xa], 0.8) - 0.17, min(tops[xb], 0.8) - 0.17
            pts = [Vector((lerp(xa, xb, t), lerp(ya, yb, t) - 0.16 * 4 * t * (1 - t), s * 1.27)) for t in (0, 0.25, 0.5, 0.75, 1)]
            body.rope(PLANK, pts, 0.085, 0.075)
    lantern(body, glow, (2.7, 1.05 + 0.36 * 1.71, 1.27), 0.36, 0.0)
    return body, glow


# --- 6. Monolith wreck ----------------------------------------------------------

def build_monolith():
    body, glow = Part("MonolithBody", 61), Part("MonolithGlow", 62)
    rng = random.Random(67)
    pitch = math.radians(25)
    along, over = Vector((math.cos(pitch), math.sin(pitch), 0)), Vector((-math.sin(pitch), math.cos(pitch), 0))
    origin = Vector((-12.55, -1.1, 0))

    # Cross-section as (z, h): one slanted top plate, a sharp front edge, an undercut flank and a keel.
    hull = [(-3.0, 0.75), (3.2, -1.35), (3.45, -1.95), (1.5, -3.75), (-1.9, -4.1), (-3.75, -1.3)]
    sides = len(hull)

    def size(s):
        return 0.16 + 0.84 * min(1.0, max(0.0, s / 19))

    def bulk(s):
        """The upper end is one heavy block, so its keel drops lower."""
        return 1 + 0.30 * max(0.0, min(1.0, (s - 15) / 5))

    def outline(s, k=1.0, cut=0.0):
        pts = [(z * size(s), h * size(s) * (bulk(s) if h < -2 else 1)) for z, h in hull]
        mid = (sum(p[0] for p in pts) / sides, sum(p[1] for p in pts) / sides)
        pts = [(lerp(mid[0], z, k), lerp(mid[1], h, k)) for z, h in pts]
        return cut_corners(pts, cut)

    def place(s, z, h):
        return origin + along * s + over * h + Vector((0, 0, z))

    # start, end, slant over z and h at either end, slip (h, z), roll. The two highest
    # splits open downward, so the circuits only show in the undercut.
    chunks = [
        (0.35, 7.6, (0.0, 0.0), (0.24, 0.10), (0.0, 0.0), 0.0),
        (7.95, 14.0, (0.24, 0.02), (0.16, 0.20), (0.16, 0.05), 0.02),
        (14.4, 16.6, (0.16, 0.12), (0.30, 0.34), (-0.10, -0.10), -0.03),
        (17.2, 25.4, (0.26, -0.22), (0.05, 0.62), (0.14, 0.06), 0.02),
    ]
    for k, (s0, s1, slant0, slant1, slip, roll) in enumerate(chunks):
        rings = []
        rim = 0.13
        inner = [lerp(s0, s1, t) for t in ((0.35, 0.68) if s1 - s0 > 4 else (0.5,))]
        stops = [(s0, slant0, 0.955), (s0 + rim, slant0, 1.0), *[(s, None, 1.0) for s in inner], (s1 - rim, slant1, 1.0), (s1, slant1, 0.955)]
        chips = {}
        for n, (s, slant, grow) in enumerate(stops):
            pts = outline(s, grow, 0.07 + 0.11 * size(s))
            edge = 0 if n < 2 else 9 if n > len(stops) - 3 else n
            wild = chips.setdefault(edge, [(rng.uniform(-0.16, 0.16), rng.uniform(-0.06, 0.06), rng.uniform(-0.045, 0.045)) for _ in pts])
            ring = []
            for (z, h), (ws, wz, wh) in zip(pts, wild):
                t = (s - s0) / (s1 - s0)
                m = slant or tuple(lerp(a, b, t) for a, b in zip(slant0, slant1))
                ds = m[0] * z + m[1] * h + ws
                q = z * math.cos(roll) - h * math.sin(roll)
                h = h * math.cos(roll) + z * math.sin(roll)
                ring.append(place(s + ds, q + slip[1] + wz, h + slip[0] + wh))
            rings.append(ring)
        body.loft(TECH, rings, grain=over, off=(0.17 * k, 0.31 * k))

    # Core: a smaller hull behind the splits; the circuits run on it.
    stops = [1.5, 8.0, 15.0, 19.0, 23.0]
    core = [[place(s, z, h) for z, h in outline(s, 0.86)] for s in stops]
    body.loft(TECH, core, grain=over)

    def frame(s, side):
        """A flat frame on one flank of the core: origin at s, e1 along, e2 down the flank, n out."""
        i = max(j for j in range(len(stops) - 1) if stops[j] <= s)
        t = (s - stops[i]) / (stops[i + 1] - stops[i])
        p, q = (lerp(core[i][j % sides], core[i + 1][j % sides], t) for j in (side, side + 1))
        e2 = (q - p).normalized()
        e1 = core[i + 1][side] - core[i][side]
        n = e1.cross(e2).normalized()
        middle = sum((lerp(a, b, t) for a, b in zip(core[i], core[i + 1])), Vector()) / sides
        n = n if n.dot(p - middle) > 0 else -n
        return p, (e1 - e2 * e1.dot(e2)).normalized(), e2, n

    def trace(s, side, points, w=0.13, dots=()):
        """An angular inlay on one flank: points are meters (along, down) from the flank's top edge at s."""
        o, e1, e2, n = frame(s, side)
        at = lambda p: o + e1 * p[0] + e2 * p[1] + n * 0.04
        card = [(0, 0), (1, 0), (1, 1), (0, 1)]
        for p, q in zip(points, points[1:]):
            a, b = at(p), at(q)
            d = (b - a).normalized()
            e = d.cross(n) * (w / 2)
            a, b = a - d * w * 0.4, b + d * w * 0.4
            glow.face([a - e, b - e, b + e, a + e], CIRCUIT, n, uv=card)
        for p in dots:
            c, r = at(p) + n * 0.01, w * 1.25
            glow.face([c + e1 * r, c + e2 * r, c - e1 * r, c - e2 * r], CIRCUIT, n, uv=card)

    trace(16.9, 2, [(0.10, 0.15), (0.10, 0.62), (0.38, 0.95), (0.10, 1.25), (0.45, 1.72), (0.18, 2.1), (0.62, 2.62)], dots=[(0.10, 0.15), (0.62, 2.62)])
    trace(16.9, 2, [(0.38, 0.95), (0.72, 1.12), (0.80, 1.45)], 0.10, [(0.80, 1.45)])
    trace(16.9, 2, [(0.18, 2.1), (-0.35, 2.3), (-0.45, 2.65)], 0.10, [(-0.45, 2.65)])
    trace(16.9, 2, [(0.10, 1.25), (-0.22, 1.42), (-0.22, 1.75)], 0.10, [(-0.22, 1.75)])
    trace(14.2, 2, [(0.0, 0.2), (0.0, 0.7), (-0.16, 0.95), (-0.02, 1.3), (-0.2, 1.7)], 0.11, [(0.0, 0.2), (-0.2, 1.7)])
    trace(7.8, 2, [(0.0, 0.1), (0.05, 0.45), (-0.08, 0.7), (0.0, 1.05)], 0.09, [(0.0, 1.05)])
    trace(16.9, 4, [(0.1, 0.5), (0.1, 1.2), (0.35, 1.5), (0.1, 1.9), (0.1, 2.4)], 0.12, [(0.1, 0.5), (0.1, 2.4)])

    # One long crack-like trace in the shadow of the upper block, laid onto the hull itself.
    tris = [(f[0], f[i], f[i + 1]) for f, *_ in body.faces for i in range(1, len(f) - 1)]
    skin = BVHTree.FromPolygons([p for t in tris for p in t], [(i, i + 1, i + 2) for i in range(0, len(tris) * 3, 3)])
    o, e1, e2, n = frame(19.6, 2)

    def vein(points, w):
        spots = []
        for p, q in zip(points, points[1:]):
            spots += [Vector(p).lerp(Vector(q), t / 3) for t in range(3)]
        spots.append(Vector(points[-1]))
        hits = [skin.ray_cast(o + e1 * p.x + e2 * p.y + n * 4, -n) for p in spots]
        for (a, na, *_), (b, nb, *_) in zip(hits, hits[1:]):
            out = (na + nb).normalized()
            out = out if out.dot(n) > 0 else -out
            d = (b - a).normalized()
            e = d.cross(out) * (w / 2)
            a, b = a + out * 0.035 - d * w * 0.3, b + out * 0.035 + d * w * 0.3
            glow.face([a - e, b - e, b + e, a + e], CIRCUIT, out, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])

    vein([(0.0, 1.95), (0.55, 1.75), (0.75, 1.35), (1.45, 1.45), (1.75, 0.95), (2.35, 0.85), (2.6, 0.45)], 0.12)
    vein([(0.75, 1.35), (0.45, 1.0), (0.6, 0.65)], 0.09)
    vein([(1.45, 1.45), (1.75, 1.8), (2.25, 1.75)], 0.09)

    # Ribs: broken arches that carry the front edge. Each springs from under the hull
    # and lands further out and up the slope than the one below it.
    def rib(centre, yaw, a, rise, w, t, breaks, start=3, stop=177, segs=9):
        d = Vector((math.cos(yaw), 0, math.sin(yaw)))
        across = Vector((-d.z, 0, d.x))
        foot = -0.9
        stops = [lerp(start, stop, i / segs) for i in range(segs + 1)]
        pieces, piece = [], [stops[0]]
        for lo, hi in zip(stops, stops[1:]):
            cut = next((b for b in breaks if lo < b <= hi), None)
            if cut:
                pieces.append(piece + [cut - 0.9])
                piece = [cut + 0.9]
            if not cut or hi - cut > 4:
                piece.append(hi)
        pieces.append(piece)
        for angles in pieces:
            shove = across * rng.uniform(-0.13, 0.13) + UP * rng.uniform(-0.05, 0.05)
            rings = []
            for i, deg in enumerate(angles):
                q = math.radians(deg)
                mid = Vector((centre[0], foot, centre[1])) + d * (a * math.cos(q)) + UP * ((rise - foot) * math.sin(q))
                out = (d * (math.cos(q) / a) + UP * (math.sin(q) / (rise - foot))).normalized()
                k = lerp(1.25, 0.95, math.sin(q))
                lip = 0.95 if i in (0, len(angles) - 1) else 1.0
                pts = cut_corners([(-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2)], 0.13)
                rings.append([mid + shove + across * (x * k * lip + rng.uniform(-0.04, 0.04)) + out * (y * k * lip + rng.uniform(-0.04, 0.04)) for x, y in pts])
            body.loft(TECH, rings, grain=d.cross(UP), off=(rng.random(), rng.random()))

    rib((-3.9, 1.75), 0.40, 2.45, 2.35, 1.9, 0.72, (46, 100))
    rib((0.9, 1.95), 0.40, 3.05, 4.15, 2.2, 0.88, (40, 84, 128))
    rib((6.3, 2.05), 0.40, 3.75, 6.10, 2.4, 1.05, (34, 72, 120), segs=10)

    # Two fallen slabs prop the north flank.
    for a, b, w, t in (((1.4, -1.0, -4.0), (2.3, 3.6, -1.9), 2.2, 0.85), ((7.4, -1.0, -4.1), (6.6, 5.4, -1.7), 2.6, 1.0)):
        body.beam(TECH, a, b, w, t, 0.13, up=(0, 0, -1), taper=0.8)

    # Rubble: a mound where the tip ploughed in, broken blocks between the feet.
    heaps = ((-10.9, 1.3, 1.1, 1.0, 0.8), (-9.3, 2.1, 1.3, 0.9, 0.9), (-7.6, 2.7, 0.9, 1.1, 0.8), (-6.6, 3.5, 0.6, 0.5, 0.5),
             (-8.6, -1.9, 1.2, 1.1, 1.0), (-10.8, -1.4, 0.9, 0.7, 0.8), (-6.2, -2.7, 1.0, 0.8, 0.8), (-12.2, 0.6, 0.6, 0.5, 0.5),
             (0.2, 4.2, 0.65, 0.55, 0.55), (-1.4, 3.7, 0.45, 0.35, 0.4), (4.6, 4.2, 0.75, 0.7, 0.6), (5.5, 3.4, 0.4, 0.35, 0.4),
             (10.9, 3.0, 1.2, 1.5, 1.1), (11.6, 0.9, 1.1, 1.0, 1.1), (9.6, -2.9, 1.5, 1.7, 1.3), (11.5, -1.6, 1.0, 1.3, 1.0),
             (4.3, -4.0, 0.8, 0.7, 0.7), (-1.5, -3.6, 0.8, 0.6, 0.7))
    for n, (x, z, sx, sy, sz) in enumerate(heaps):
        rock(body, TECH, (x, 0, z), (sx, sy, sz), rng, 5 + n % 2, 0.9 / sy)
    return body, glow


# --- 7. Astral spire ------------------------------------------------------------

def build_spire():
    body, glow = Part("SpireBody", 71), Part("SpireGlow", 72)
    for low, high, a in ((-0.8, 0.3, 3.5), (0.3, 0.75, 3.12), (0.75, 1.2, 2.76)):
        body.loft(TRIM if a != 3.12 else AMETHYST, [ngon(a, low), ngon(a, high - 0.1), ngon(a - 0.1, high)], caps=(False, True))

    # Shaft: apothem falls in a straight taper between carved collars.
    def apothem(y):
        return lerp(2.3, 1.32, (y - 1.2) / 13.2)
    bands = [(1.2, 5.6), (6.1, 10.2), (10.7, 14.3)]
    for low, high in bands:
        body.loft(AMETHYST, [ngon(apothem(low), low), ngon(apothem(high), high)], caps=(False, False))
        for i in range(8):                          # carved ribs up the corners
            a, b = ngon(apothem(low) + 0.02, low)[i], ngon(apothem(high) + 0.02, high)[i]
            body.beam(TRIM, a, b, 0.34, 0.34, 0.0, up=Vector((a.x, 0, a.z)), taper=0.78, caps=(False, False),
                      drop=lambda n, o=Vector((a.x, 0, a.z)).normalized(): n.dot(o) < -0.8)
    body.loft(TRIM, [ngon(2.52, 1.2), ngon(2.52, 1.5), ngon(2.32, 1.72)], caps=(False, True))
    for y in (5.6, 10.2):
        a = apothem(y) + 0.05
        body.loft(TRIM, [ngon(a, y - 0.22), ngon(a + 0.28, y), ngon(a + 0.28, y + 0.2), ngon(a + 0.12, y + 0.3), ngon(a + 0.12, y + 0.46), ngon(a - 0.12, y + 0.62)])

    def facet(i, low, high):
        """The plane of one tapered face, with y measured up the slope."""
        q = i * math.tau / 8
        n = Vector((math.cos(q), 0, math.sin(q)))
        a, b = n * apothem(low) + UP * low, n * apothem(high) + UP * high
        v = (b - a).normalized()
        u = Vector((-n.z, 0, n.x))
        return Plane(a, u, u.cross(v) if u.cross(v).dot(n) > 0 else v.cross(u), v)

    for i in range(8):
        lancet(body, glow, facet(i, 10.7, 14.3), (0, 0.27, 0.75, 2.2, 2.85), -0.03, 0.13, 0.15, bars=2, mullions=0, bar=0.06, bar_mat=IRON, sill=False, arc=2)
        if i % 2 == 0:
            lancet(body, glow, facet(i, 6.1, 10.2), (0, 0.34, 0.9, 2.5, 3.25), -0.03, 0.15, 0.17, bars=2, mullions=0, bar=0.07, bar_mat=IRON, arc=2)

    # South door.
    south = facet(2, 1.2, 5.6)
    lancet(body, glow, south, (0, 0.55, 0.3, 1.75, 2.65), -0.03, 0.2, 0.26, bars=0, mullions=0, pane=None, sill=False)
    body.face([south.at(x, y, 0.03) for x, y in outline_of(0.55, 0.3, 1.75, 2.65)], PLANK, south.n)
    for y in (0.75, 1.6):
        south.box(body, IRON, -0.5, 0.5, y, y + 0.12, 0.02, 0.08)
    for k, (w, z, y) in enumerate(((1.15, 3.46, 0.6), (1.0, 3.18, 0.9), (0.85, 2.92, 1.45))):
        body.block(TRIM, (-w, 0.2, 2.2), (w, y, z), 0.05, drop=lambda n: n.y < -0.9 or n.z < -0.9)

    # Corbelled observatory gallery and its iron rail.
    body.loft(TRIM, [ngon(1.36, 14.0), ngon(1.5, 14.3), ngon(1.5, 14.5), ngon(2.02, 15.0), ngon(2.02, 15.3), ngon(1.92, 15.4)], caps=(False, True))
    for i in range(8):
        q = (i + 0.5) * math.tau / 8
        n = Vector((math.cos(q), 0, math.sin(q)))
        c = n * 1.98
        turn = Matrix.Translation((c.x, 0, c.z)) @ Matrix.Rotation(-q, 4, "Y")
        ring = lambda k, y: [turn @ p for p in rect(-k, k, -k, k, y)]
        body.loft(TRIM, [ring(0.13, 15.2), ring(0.19, 16.05), ring(0, 16.65)], caps=(False, False))
        a, b = ngon(1.86, 15.88)[i], ngon(1.86, 15.88)[(i + 1) % 8]
        body.beam(IRON, a, b, 0.06, 0.07, caps=(False, False))
    body.loft(AMETHYST, [ngon(1.2, 15.38), ngon(1.0, 16.4)], caps=(False, False))
    body.loft(TRIM, [ngon(1.05, 16.35), ngon(1.2, 16.45), ngon(1.2, 16.62), ngon(0.45, 17.0)])

    # Open crown: four claws, three interlocking rings and the beacon.
    heart = Vector((0, 19.45, 0))
    for i in range(4):
        q = (i + 0.5) * math.tau / 4
        n = Vector((math.cos(q), 0, math.sin(q)))
        pts = [n * r + UP * y for r, y in ((0.85, 16.5), (1.75, 17.15), (2.28, 18.2), (2.42, 19.3), (2.2, 20.5))]
        for k, (a, b) in enumerate(zip(pts, pts[1:])):
            last = k == 3
            body.beam(IRON, a, b, 0.17 if k < 2 else 0.14, 0.24 if k < 2 else 0.18, up=n, taper=0.25 if last else 1.0, caps=(False, last))
        body.loft(GOLD, [ngon(r, 19.3 + y, 4, (n.x * 2.42, n.z * 2.42)) for r, y in ((0.05, -0.2), (0.15, 0.0), (0.05, 0.2))])

    def hoop(mat, radius, tilt, w, t, sides=20):
        """A flat-forged ring; its axis is +Y turned by tilt."""
        rings = []
        for i in range(sides):
            q = i * math.tau / sides
            d = Vector((math.cos(q), 0, math.sin(q)))
            rings.append([heart + tilt @ (d * (radius + x) + UP * y) for x, y in ((-t / 2, -w / 2), (t / 2, -w / 2), (t / 2, w / 2), (-t / 2, w / 2))])
        for a, b in zip(rings, rings[1:] + rings[:1]):
            for j in range(4):
                k = (j + 1) % 4
                quad = [a[j], a[k], b[k], b[j]]
                middle = (sum(a, Vector()) + sum(b, Vector())) / 8
                body.face(quad, mat, sum(quad, Vector()) / 4 - middle)

    hoop(IRON, 2.28, spin(("X", 90), ("Y", 20)), 0.26, 0.13)
    hoop(IRON, 2.02, spin(("X", 14), ("Z", 12)), 0.22, 0.12)
    hoop(GOLD, 1.74, spin(("X", 58), ("Y", -48)), 0.17, 0.10)
    for y0, y1 in ((17.0, 17.35), (21.6, 21.85)):
        body.loft(GOLD, [ngon(0.10, y0, 6), ngon(0.2, (y0 + y1) / 2, 6), ngon(0.10, y1, 6)])
    body.loft(GOLD, [ngon(0.10, 21.8, 6), ngon(0, 22.0, 6)], caps=(False, False))
    body.beam(IRON, (0, 17.3, 0), (0, 18.0, 0), 0.07, 0.07, caps=(False, False))
    body.beam(IRON, (0, 20.95, 0), (0, 21.65, 0), 0.05, 0.05, caps=(False, False))
    gem(glow, CRYSTAL, (0, 0, 0), 0.62, 18.0, 21.0, 6, turn=0.3)
    for q, r, y, h in ((0.6, 1.0, 19.0, 0.62), (2.7, 1.05, 19.5, 0.75), (4.8, 0.98, 19.2, 0.55)):
        gem(glow, CRYSTAL, (r * math.cos(q), y, r * math.sin(q)), 0.13, 0, h, 5, turn=q)
    return body, glow


def spin(*turns):
    m = Matrix.Identity(3)
    for axis, deg in turns:
        m = Matrix.Rotation(math.radians(deg), 3, axis) @ m
    return m


# --- Checks, export and previews --------------------------------------------------

def back_faces(parts, shots=12000):
    """Rays from all round; a closed kit should only ever show fronts."""
    pts, polys, labels = [], [], []
    for part in parts:
        for f, mat, *_ in part.faces:
            for i in range(1, len(f) - 1):
                polys.append((len(pts), len(pts) + 1, len(pts) + 2))
                pts += [f[0], f[i], f[i + 1]]
                labels.append(mat)
    tree = BVHTree.FromPolygons(pts, polys)
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    rng = random.Random(1440)
    hits, backs = 0, {}
    for _ in range(shots):
        q, y = rng.uniform(0, math.tau), rng.uniform(0.03, 0.98)
        away = Vector((math.cos(q) * math.sqrt(1 - y * y), y, math.sin(q) * math.sqrt(1 - y * y)))
        aim = Vector([rng.uniform(a, b) for a, b in zip(lo, hi)])
        at, n, i, _ = tree.ray_cast(aim + away * 80, -away)
        if at is None:
            continue
        hits += 1
        if n.dot(away) < 0:
            backs.setdefault(labels[i], []).append(tuple(round(c, 1) for c in at))
    total = sum(map(len, backs.values()))
    log(f"  rays that met a back face: {total} of {hits}  " + str({k: (len(v), v[:3]) for k, v in backs.items()} if backs else ""))


def make_materials():
    mats = {}
    for name, (code, metal, rough, strength, _) in MATERIALS.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(code), 1)
        bsdf.inputs["Metallic"].default_value = metal
        bsdf.inputs["Roughness"].default_value = rough
        if strength:
            bsdf.inputs["Emission Color"].default_value = (*srgb(code), 1)
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[name] = mat
    return mats


def export(objs, name):
    path = os.path.join(MODELS, name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT",
                              export_vertex_color="ACTIVE", export_image_format="NONE", export_animations=False)
    log(f"  exported {name}.glb: {os.path.getsize(path)} bytes")


def dress(mats):
    """Puts the shared textures on the materials, for the previews only."""
    # The view transform would bleach the exported strengths; the bloom makes up for it.
    for name, strength in ((AMBER, 1.0), (CRYSTAL, 0.95), (CIRCUIT, 1.1)):
        mats[name].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = strength
        mats[name].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
    for name, (*_, picture) in MATERIALS.items():
        if not picture:
            continue
        nodes, links = mats[name].node_tree.nodes, mats[name].node_tree.links
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEXTURES, picture + ".png"), check_existing=True)
        links.new(tex.outputs["Color"], nodes["Principled BSDF"].inputs["Base Color"])
    # The cistern's cobalt vertex tint needs its own copy of the stone.
    wet = mats[TRIM].copy()
    nodes, links = wet.node_tree.nodes, wet.node_tree.links
    tint, mul = nodes.new("ShaderNodeVertexColor"), nodes.new("ShaderNodeMix")
    tint.layer_name = "Tint"
    mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    tex = next(n for n in nodes if n.type == "TEX_IMAGE")
    links.new(tex.outputs["Color"], mul.inputs[6])
    links.new(tint.outputs["Color"], mul.inputs[7])
    links.new(mul.outputs[2], nodes["Principled BSDF"].inputs["Base Color"])
    return wet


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
        scene.view_settings.view_transform = "Khronos PBR Neutral"
        self.bloom()
        world = bpy.data.worlds.new("Studio")
        scene.world = world
        world.use_nodes = True
        nodes, links = world.node_tree.nodes, world.node_tree.links
        seen, fill = nodes["Background"], nodes.new("ShaderNodeBackground")
        seen.inputs["Color"].default_value = (*srgb("#120A2E"), 1)
        fill.inputs["Color"].default_value = (*srgb("#8C86E8"), 1)
        fill.inputs["Strength"].default_value = 1.15
        ray, blend = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
        links.new(ray.outputs["Is Camera Ray"], blend.inputs[0])
        links.new(fill.outputs[0], blend.inputs[1])
        links.new(seen.outputs[0], blend.inputs[2])
        links.new(blend.outputs[0], nodes["World Output"].inputs["Surface"])
        self.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera
        self.sun("#FFB870", 6.5, (-6, 6.5, 6.5), 0.06)
        self.sun("#58CCFF", 4.2, (7, 4.5, -5), 0.12)
        self.extras = []

    def bloom(self):
        """Stands in for the glow post-effect the game adds."""
        self.scene.use_nodes = True
        tree = self.scene.node_tree
        tree.nodes.clear()
        layers, glare, out = (tree.nodes.new("CompositorNode" + n) for n in ("RLayers", "Glare", "Composite"))
        glare.glare_type = "BLOOM"
        glare.inputs["Threshold"].default_value = 0.6
        glare.inputs["Strength"].default_value = 0.45
        glare.inputs["Size"].default_value = 0.5
        tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], out.inputs["Image"])

    def sun(self, colour, power, at, angle):
        data = bpy.data.lights.new("Sun", "SUN")
        data.color, data.energy, data.angle = srgb(colour), power, angle
        o = bpy.data.objects.new("Sun", data)
        o.rotation_euler = (-Vector(to_blender(at))).to_track_quat("-Z", "Y").to_euler()
        self.scene.collection.objects.link(o)

    def ground(self, colour, y, radius, rough=0.95):
        mat = bpy.data.materials.new("Ground")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1)
        bsdf.inputs["Roughness"].default_value = rough
        mesh = bpy.data.meshes.new("Ground")
        ring = [(radius * math.cos(i * math.tau / 64), radius * math.sin(i * math.tau / 64), y) for i in range(64)]
        mesh.from_pydata(ring, [], [list(range(64))])
        mesh.materials.append(mat)
        o = bpy.data.objects.new("Ground", mesh)
        self.scene.collection.objects.link(o)
        self.extras.append(o)

    def show(self, objs, at=(0, 0, 0), yaw=0.0):
        for o in objs:
            c = o.copy()
            c.hide_render = False
            c.location = to_blender(at)
            c.rotation_euler = (0, 0, math.radians(yaw))
            self.scene.collection.objects.link(c)
            self.extras.append(c)

    def lamp(self, at, power, colour="#FF9A30", size=0.2):
        data = bpy.data.lights.new("Lamp", "POINT")
        data.color, data.energy, data.shadow_soft_size = srgb(colour), power, size
        o = bpy.data.objects.new("Lamp", data)
        o.location = to_blender(at)
        self.scene.collection.objects.link(o)
        self.extras.append(o)

    def shoot(self, name, eye, target, lens):
        self.camera.location = to_blender(eye)
        self.camera.rotation_euler = (Vector(to_blender(target)) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.lens = lens
        self.camera.data.clip_end = 400
        self.scene.render.filepath = os.path.join(PANELS, name + ".png")
        bpy.ops.render.render(write_still=True)
        log(f"rendered {name}")

    def clear(self):
        for o in self.extras:
            bpy.data.objects.remove(o)
        self.extras = []


def previews(kit, mats, only=None):
    wet = dress(mats)
    basin = kit["aqueduct_cistern"][0].data
    basin.materials[list(basin.materials).index(mats[TRIM])] = wet
    s = Studio()
    for objs in kit.values():
        for o in objs:
            o.hide_render = True

    def compounds():
        s.ground("#2A1C46", 0, 34)
        s.show(kit["collegium_hall"], (-6, 0, -1), 8)
        for k in range(3):
            s.show(kit["aqueduct_bay"], (7.6 + 9.4 * k, 0, -2.6 - 3.42 * k), 20)
        s.show(kit["aqueduct_cistern"], (7.4, 0, 6.6))
        for x in (-2.45, 2.45):
            s.lamp((x - 5.4, 2.0, 4.2), 60)
        s.lamp((7.4, 5, 8), 300, "#A890FF", 1.0)
        s.shoot("_compounds_1", (-8, 21, 38), (-1.2, 3.4, 0), 41)

    def swamp():
        s.ground("#141C44", -0.75, 24, 0.12)
        s.show(kit["stilt_hut"])
        s.show(kit["boardwalk_span"], (0, 1.6, 6.0), 90)
        for x, z in ((-2.3, 2.9), (-0.1, 2.9)):
            s.lamp((x, 2.9, z), 12)
        s.lamp((-1.27, 2.9, 8.7), 10)
        s.shoot("_compounds_2", (9.0, 6.4, 15.5), (-0.2, 2.35, 2.4), 41)

    def wreck():
        s.ground("#2A1C46", 0, 34)
        s.show(kit["monolith_wreck"])
        s.lamp((5, 2.2, 7.5), 260, "#A890FF", 1.0)
        s.lamp((-3, 3.5, 11), 420, "#A890FF", 1.5)
        s.shoot("_compounds_3", (-1.0, 7.5, 32), (0.0, 4.4, 0), 42)

    def spire():
        s.ground("#2A1C46", 0, 34)
        s.show(kit["astral_spire"])
        s.lamp((0, 19.4, 1.4), 60, "#58CCFF", 0.4)
        s.shoot("_compounds_4", (-10, 17, 36), (0, 10.7, 0), 52)

    for i, scene in enumerate((compounds, swamp, wreck, spire), 1):
        if only is None or i in only:
            scene()
            s.clear()


KIT = {
    "collegium_hall": (build_collegium, (1800, 3200)),
    "aqueduct_bay": (build_aqueduct_bay, (800, 1600)),
    "aqueduct_cistern": (build_cistern, (900, 1800)),
    "stilt_hut": (build_hut, (1500, 2800)),
    "boardwalk_span": (build_boardwalk, (400, 900)),
    "monolith_wreck": (build_monolith, (2000, 3800)),
    "astral_spire": (build_spire, (1400, 2600)),
}


def main():
    log(f"Blender {bpy.app.version_string}")
    os.makedirs(PANELS, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()
    made = {}
    for name, (build, (low, high)) in KIT.items():
        log(f"\n== {name}.glb ==")
        parts = build()
        total = sum(p.count for p in parts)
        log("  " + " + ".join(f"{p.name} {p.count}" for p in parts) + f" = {total} triangles (budget {low}-{high}{'' if low <= total <= high else ', MISSED'})")
        pts = [q for p in parts for q in p.points()]
        for k, axis in enumerate("xyz"):
            lo, hi = min(p[k] for p in pts), max(p[k] for p in pts)
            log(f"  {axis}: {lo:+.3f} .. {hi:+.3f}  ({hi - lo:.3f} m)")
        for p in parts:
            log(f"  {p.name}: " + ", ".join(sorted({f[1] for f in p.faces})))
        back_faces(parts)
        made[name] = [p.build(mats) for p in parts]
        export(made[name], name)
    log("\n== previews ==")
    previews(made, mats)
    log("\nDONE")


try:
    main()
except Exception:
    log("\nFAILED\n" + traceback.format_exc())
    raise
