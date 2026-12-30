"""Spell VFX, portals and rune circles (v4 pack). Builds six GLBs, then photographs the exported files.

  blender --background --factory-startup --python build_spell_vfx_pack.py -- [build] [sheet] [close=DIR]

With no words after `--` it builds and renders the sheet. `close=DIR` also saves one plate
per spell for review. All coordinates are Godot metres, Y up, front facing +Z; only the
final mesh conversion changes axes. Every solid is a closed loft, turned outward by its
own signed volume. Moving pieces are separate nodes with their own pivots.
"""
import bpy, bmesh, random, sys, traceback
from contextlib import contextmanager
from math import sin, cos, pi, tau, atan2, radians, sqrt, exp
from mathutils import Matrix, Vector
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB / 'assets/models_v4_pack/spell_vfx'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_20_spell_vfx.png'
BUDGET = (500, 3800)

# name: colour, metal, rough, emission, alpha
PAINT = {
    'Orichalcum':  ('ffb335', .68, .33, .22, 1),
    'OldGold':     ('b06a20', .62, .42, .12, 1),
    'Starfire':    ('ffb63a', 0, .30, 1.7, 1),
    'Onyx':        ('19132c', .15, .42, 0, 1),
    'OnyxFacet':   ('30244f', .20, .36, 0, 1),
    'OnyxEdge':    ('6a5a9e', .25, .32, 0, 1),
    'Starwhite':   ('c4f6ff', 0, .25, 2.4, 1),
    'Runelight':   ('2fdcff', .05, .25, 1.75, 1),
    'RuneMid':     ('129fe8', .05, .25, 1.05, 1),
    'RuneDeep':    ('0d57b4', .05, .28, .60, 1),
    'Iolite':      ('a94dff', .05, .28, 1.55, 1),
    'IoliteMid':   ('7a30ea', .05, .28, .90, 1),
    'IoliteDeep':  ('43189c', .05, .30, .45, 1),
    'WardVeil':    ('4aa8ff', 0, .10, .35, .17),
}
GOLD, BRASS, SUN, ONYX, FACET, EDGE, WHITE, CY, CY2, CY3, VI, VI2, VI3, VEIL = PAINT
CYAN, VIOLET = [CY, CY2, CY3], [VI, VI2, VI3]

rng = random.Random(144)
mats, parts, counts = {}, {}, {}
XF = [Matrix.Identity(4)]
_sid = 0


def bc(p):
    return Vector((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


def paint():
    mats.clear()
    for name, (color, metal, rough, emit, alpha) in PAINT.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        m.use_backface_culling = True
        p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
        rgb = srgb(color)
        for k, v in [('Base Color', rgb), ('Roughness', rough), ('Metallic', metal), ('Emission Strength', emit), ('Alpha', alpha)]:
            p.inputs[k].default_value = v
        if emit:
            p.inputs['Emission Color'].default_value = rgb
        if alpha < 1:
            m.surface_render_method = 'BLENDED'
        mats[name] = m


# ---------------------------------------------------------------- mesh plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Everything built inside is moved. Angles in degrees, applied Z, X, then Y."""
    m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
         @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z') @ Matrix.Scale(s, 4))
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def part(name, pivot=(0, 0, 0)):
    """Start a mesh node. Pivots let the game spin, bob or scatter that piece alone."""
    global batch
    batch = parts.setdefault(name, (Vector(pivot), []))[1]


def emit_faces(faces):
    """Store the faces of one closed solid, flipped as a whole if it is inside out."""
    clean = []
    for m, pts, key in faces:
        p = [q for i, q in enumerate(pts) if (q - pts[i - 1]).length > 1e-6]
        if len(p) < 3:
            continue
        n = Vector()
        for a, b in zip(p, p[1:] + p[:1]):
            n += a.cross(b)
        if n.length > 1e-9:
            clean.append((m, p, key))
    c = clean[0][1][0]
    vol = sum((p[0] - c).dot((p[i] - c).cross(p[i + 1] - c)) for _, p, _ in clean for i in range(1, len(p) - 1))
    batch.extend((m, p if vol > 0 else p[::-1], key) for m, p, key in clean)


def loft(m, rings, closed=False, smooth=False, tri=False, ends=(None, None)):
    """Skin a run of equal-length loops. `m` is a name or f(i, j); i = step, j = side.

    `smooth` rounds along the run while the lengthwise edges stay crisp.
    """
    global _sid
    _sid += 1
    pick = m if callable(m) else lambda i, j: m
    rings = [[XF[-1] @ Vector(p) for p in r] for r in rings]
    n, k, faces = len(rings), len(rings[0]), []
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(k):
            q = [a[j - 1], a[j], b[j], b[j - 1]]
            key = (_sid, j) if smooth else None
            if tri:
                faces += [(pick(i, j), q[:3], key), (pick(i, j), [q[2], q[3], q[0]], key)]
            else:
                faces.append((pick(i, j), q, key))
    if not closed:
        faces.append((ends[0] or pick(0, 0), rings[0][::-1], None))
        faces.append((ends[1] or pick(n - 2, 0), rings[-1], None))
    emit_faces(faces)


def basis(axis, turn=0):
    a = Vector(axis).normalized()
    u = a.cross(Vector((0, 1, 0)) if abs(a.y) < .95 else Vector((1, 0, 0))).normalized()
    v = a.cross(u)
    return a, u * cos(turn) + v * sin(turn), v * cos(turn) - u * sin(turn)


def spike(tones, base, axis, length, r, n=4, turn=0, belly=.3, tail=0, kink=0, flat=1):
    """A crystal. `tail` is the length of the lower point; 0 leaves a cut foot. `kink` makes it jagged."""
    a, u, v = basis(axis, turn)
    base = Vector(base)
    loop = lambda c, q: [c + (u * cos(t * tau / n) + v * sin(t * tau / n) * flat) * q for t in range(n)]
    rows = [loop(base - a * tail, 0) if tail else loop(base, r * .55)]
    rows.append(loop(base + a * length * belly, r))
    if kink:
        off = (u * rng.uniform(-1, 1) + v * rng.uniform(-1, 1) * flat) * r * kink
        rows.append(loop(base + a * length * .62 + off, r * .50))
    rows.append(loop(base + a * length, 0))
    k = len(tones)
    loft(lambda i, j: tones[(j + (i > 0)) % k], rows, tri=n > 4 and not kink)


def gem(tones, p, h, r, axis=(0, 1, 0), n=4, turn=0):
    """A bipyramid centred on p."""
    a = Vector(axis).normalized()
    spike(tones, p, a, h / 2, r, n, turn, 0, h / 2)


def cube(m, p, s, rx=0, ry=0, rz=0, d=None):
    s = (s, s, s) if isinstance(s, (int, float)) else s
    with at(*p, rx=rx, ry=ry, rz=rz):
        x, y, z = (v / 2 for v in s)
        sq = lambda h: [(-x, h, -z), (x, h, -z), (x, h, z), (-x, h, z)]
        tone = m if isinstance(m, str) else (lambda i, j: m[j % 2])
        loft(tone, [sq(-y), sq(y)], ends=(None, m if isinstance(m, str) else m[0]))


def bar(m, p, q, w, h, y=0):
    """A flat stroke in the local XZ plane, from (x, z) to (x, z)."""
    p, q = Vector(p), Vector(q)
    u = (q - p).normalized()
    s = Vector((-u.y, u.x)) * w / 2
    c = [p - u * w * .3 - s, q + u * w * .3 - s, q + u * w * .3 + s, p - u * w * .3 + s]
    loft(m, [[(v.x, y, v.y) for v in c], [(v.x, y + h, v.y) for v in c]])


def ccw(poly):
    return poly if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) > 0 else poly[::-1]


def inset(poly, d):
    out = []
    for i, p in enumerate(poly):
        p, a, b = Vector(p), Vector(poly[i - 1]), Vector(poly[(i + 1) % len(poly)])
        u, v = (p - a).normalized(), (b - p).normalized()
        n1, n2 = Vector((-u.y, u.x)), Vector((-v.y, v.x))
        out.append(p + (n1 + n2) * (d / max(.35, 1 + n1.dot(n2))))
    return out


def plate(m, poly, levels, top=None):
    """An outline carried through (inset, height) levels along local Y."""
    poly = ccw(poly)
    loft(m, [[(p.x, y, p.y) for p in inset(poly, d)] for d, y in levels], ends=(None, top))


@contextmanager
def upright(x=0, y=0, z=0, rz=0):
    """Plates drawn as (x, -y) stand up and face +Z."""
    with at(x, y, z, rz=rz):
        with at(rx=90):
            yield


def hoop(m, r, prof, n=40, a0=0, a1=tau, jitter=0, wave=None, smooth=False):
    """Sweep a (radial offset, height) section round the Y axis; a partial arc gets end faces."""
    full = abs(a1 - a0 - tau) < 1e-6
    rows = []
    for i in range(n if full else n + 1):
        a = a0 + (a1 - a0) * i / n
        row = []
        for dr, y in prof:
            f = wave(i, dr, y) if wave else (dr, y)
            q = r + f[0] + rng.uniform(-jitter, jitter)
            row.append((q * sin(a), f[1] + (rng.uniform(-jitter, jitter) if y > .02 else 0), q * cos(a)))
        rows.append(row)
    loft(m, rows, closed=full, smooth=smooth)


def lozenge(w, h, y=0):
    return [(-w, y), (0, y - h), (w, y), (0, y + h)]


def ribbon(tones, path, wide, thick, width):
    """A blade-edged band. `wide(i)` is the width direction, `width(t)` the half width, t in 0..1."""
    n, rows = len(path), []
    for i, p in enumerate(path):
        t = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        w = Vector(wide(i))
        w = (w - t * w.dot(t)).normalized()
        b = t.cross(w)
        k = max(.004, width(i / (n - 1)))
        h = min(thick, k * .6)
        rows.append([p + w * k * x + b * h * y for x, y in [(-1, 0), (-.50, 1), (.50, 1), (1, 0), (.50, -1), (-.50, -1)]])
    edge, core, side = tones          # leading bevel, broad face, trailing bevel
    loft(lambda i, j: core if j in (2, 5) else edge if j in (3, 4) else side, rows, smooth=True)


def fit(w, h):
    """Settle the piece on y = 0, centre it, and trim it to the brief's width and height."""
    pts = [p for _, faces in parts.values() for _, f, _ in faces for p in f]
    lo = [min(p[k] for p in pts) for k in range(3)]
    hi = [max(p[k] for p in pts) for k in range(3)]
    sx, sy, mx = w / (hi[0] - lo[0]), h / (hi[1] - lo[1]), (hi[0] + lo[0]) / 2
    print('  FIT drawn %.3f x %.3f x %.3f  scale %.3f %.3f' % (*(hi[k] - lo[k] for k in range(3)), sx, sy))
    assert .85 < sx < 1.18 and .85 < sy < 1.18, 'drawn too far off the brief'
    go = lambda p: Vector(((p.x - mx) * sx, (p.y - lo[1]) * sy, p.z * sx))
    for key, (pivot, faces) in list(parts.items()):
        parts[key] = (go(pivot) if pivot.length else pivot, [(m, [go(p) for p in f], k) for m, f, k in faces])


def finish():
    objs = []
    for key, (pivot, faces) in parts.items():
        verts, polys, ids, slots, soft, weld = [], [], [], [], [], {}
        for m, pts, smooth in faces:
            if m not in slots:
                slots.append(m)
            idx = []
            for p in pts:
                k = (smooth, *(round(v, 5) for v in p))
                if smooth and k in weld:
                    idx.append(weld[k])
                    continue
                if smooth:
                    weld[k] = len(verts)
                idx.append(len(verts))
                verts.append(bc(p - pivot))
            if len(set(idx)) < 3:
                continue
            polys.append(idx)
            ids.append(slots.index(m))
            soft.append(bool(smooth))
        me = bpy.data.meshes.new(key)
        me.from_pydata(verts, [], polys)
        for s in slots:
            me.materials.append(mats[s])
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', soft)
        me.update()
        assert not me.validate(verbose=True), key
        o = bpy.data.objects.new(key, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def export(name, w, h):
    fit(w, h)
    objs = finish()
    tris = 0
    for o in objs:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
    print(f'BUILT {name}  {tris} tris', {o.name: len(o.data.loop_triangles) for o in objs})
    assert BUDGET[0] <= tris <= BUDGET[1], (name, tris)
    counts[name] = tris
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT')
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- shared ornament

# Strokes in a unit cell, x right, y up.
GLYPHS = [
    [((0, -.5), (0, .5)), ((0, .5), (.34, .16)), ((0, .1), (.34, -.24))],
    [((-.3, -.5), (0, .5)), ((0, .5), (.3, -.5)), ((-.16, -.08), (.16, -.08))],
    [((-.3, .5), (-.3, -.5)), ((-.3, .1), (.3, .5)), ((-.3, .1), (.3, -.5))],
    [((-.3, .5), (.3, .1)), ((.3, .1), (-.3, -.1)), ((-.3, -.1), (.3, -.5))],
    [((0, .5), (0, -.5)), ((-.32, .5), (0, .12)), ((.32, .5), (0, .12))],
    [((-.3, -.5), (-.3, .5)), ((.3, -.5), (.3, .5)), ((-.3, .2), (.3, -.2))],
]


def glyph(m, k, size, w, h):
    """Rune k laid flat, its top pointing along local -Z."""
    for a, b in GLYPHS[k % len(GLYPHS)]:
        bar(m, (a[0] * size, -a[1] * size), (b[0] * size, -b[1] * size), w, h)


def polar(r, a, y=0):
    return Vector((r * sin(a), y, r * cos(a)))


def channel(w, h):
    """Section of a gold rail whose sunken bed (side 6) is lit."""
    return [(-w, 0), (w, 0), (w, h * .55), (w * .72, h), (w * .42, h), (w * .34, h * .74),
            (-w * .34, h * .74), (-w * .42, h), (-w * .72, h), (-w, h * .55)]


def rail(r, w, h, lit, n=40, jitter=0):
    hoop(lambda i, j: lit if j == 6 else BRASS if j in (5, 7, 2, 0) else GOLD, r, channel(w, h), n, jitter=jitter)


# ---------------------------------------------------------------- 1. Waystone

def waystone():
    part('Waystone_Rail')
    rail(1.405, .095, .105, CY, 44, .004)
    for i in range(12):             # studs hammered over the rail
        a = i * tau / 12
        with at(*polar(1.405, a), ry=i * 30):
            w = .062 if i % 2 else .085
            plate(GOLD, [(-w, -.115), (w, -.115), (w, .115), (-w, .115)], [(0, 0), (0, .10), (.03, .145)], top=BRASS)
            if not i % 2:
                gem([WHITE, CY], (0, .148, 0), .07, .040)

    part('Waystone_Glyphs', (0, .16, 0))
    for i in range(6):
        with at(*polar(1.045, i * tau / 6, .17), ry=i * 60, rx=-13):
            tri = [(0, .235), (-.235, -.165), (.235, -.165)]       # local +Z points outward
            plate(lambda k, j: [GOLD, GOLD, GOLD, CY2][k], tri, [(.03, -.03), (0, 0), (.012, .030), (.040, .030), (.048, .010)], top=ONYX)
            with at(0, .008, -.045, ry=180):
                glyph(CY, i, .15, .026, .030)

    part('Waystone_GlowRing', (0, .19, 0))
    for i in range(6):              # broken ring, clasped in gold
        a = (i + .5) * tau / 6
        hoop(lambda k, j: [CY2, CY, WHITE, CY][j], .775, lozenge(.040, .034, .19), 5, a - .43, a + .43)
        with at(*polar(.775, i * tau / 6, .19), ry=i * 60):
            gem([GOLD, BRASS], (0, 0, 0), .20, .055, (1, 0, 0))

    part('Waystone_Sigil', (0, .12, 0))
    for turn, tones, y in [(0, [GOLD, BRASS], .115), (pi, [VI, VI2], .145)]:
        rows = []
        for i in range(3):          # interlaced triangles; mitred, so three corners are enough
            a = turn + i * tau / 3
            rows.append([polar(.70 + dr, a, y + dy) for dr, dy in lozenge(.066, .024)])
        loft(lambda i, j: tones[j in (0, 1)], rows, closed=True)
    hoop(lambda i, j: [BRASS, GOLD, GOLD, BRASS][j], .315, lozenge(.034, .034, .135), 24)

    part('Waystone_GlowStar', (0, .14, 0))
    for i in range(8):
        a = i * tau / 8
        spike([WHITE, CY] if i % 2 == 0 else [VI, VI2], (0, .14, 0), polar(1, a), .245 if i % 2 == 0 else .15, .042, belly=.25)
    gem([WHITE, SUN], (0, .15, 0), .15, .062)

    part('Waystone_GlowDiamonds', (0, .29, 0))
    for i in range(6):
        a = (i + .5) * tau / 6
        c = polar(1.12, a, .295)
        gem([WHITE, CY, CY2, CY], c, .31, .078, turn=a + .5)
        with at(*c, ry=(i + .5) * 60):
            hoop(lambda k, j: [BRASS, GOLD, GOLD, BRASS][j], .108, lozenge(.013, .011), 8)
        for s in (-1, 1):           # two motes trailing each stone round its orbit
            gem([VI, VI2], polar(1.12, a + s * .155, .235), .11, .030, turn=a)
    export('vfx_waystone_rune_ring_v4', 3.0, .45)


# ---------------------------------------------------------------- 2. Aegis

def aegis():
    cy, rx, ry, floor = .74, 1.085, 1.32, .055
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
    warp = lambda c, k=1: Vector((c.x * rx * k, cy + c.z * ry * k, c.y * rx * k))
    node = {f.index: warp(f.calc_center_median().normalized()) for f in bm.faces}
    tone = lambda y: [CY, CY2] if y < .62 else [CY, VI2] if y < 1.2 else [VI, VI2]

    part('Aegis_GlowRibs')
    lit = set()
    for e in bm.edges:
        a, b = (node[f.index] for f in e.link_faces)
        if max(a.y, b.y) <= floor + .02:
            continue
        lo, hi = (a, b) if a.y < b.y else (b, a)
        if lo.y < floor:
            lo = hi.lerp(lo, (hi.y - floor) / (hi.y - lo.y))
        lit.update(k for k in (f.index for f in e.link_faces) if node[k].y > floor)
        mid = (lo + hi) / 2
        out = Vector((mid.x / rx ** 2, (mid.y - cy) / ry ** 2, mid.z / rx ** 2)).normalized()
        ax = (hi - lo).normalized()
        side = ax.cross(out).normalized()
        hot, cool = tone(mid.y)
        sec = lambda p, k: [p + out * .042 * k, p + side * .034 * k, p - out * .030, p - side * .034 * k]
        loft(lambda i, j: hot if j in (0, 1) else cool, [sec(lo, 1), sec((lo + hi) / 2 + out * .012, .72), sec(hi, 1)])

    part('Aegis_Junctions')
    for k in sorted(lit):
        p = node[k]
        out = Vector((p.x / rx ** 2, (p.y - cy) / ry ** 2, p.z / rx ** 2)).normalized()
        spike([GOLD, GOLD, BRASS], p, out, .075, .068, 5, belly=.25, tail=.045)

    part('Aegis_Veil')
    crown = []
    for v in bm.verts:
        n = v.normal.normalized()
        _, u, w = basis(warp(n) - Vector((0, cy, 0)))
        c = warp(n)
        cell = sorted((node[f.index] for f in v.link_faces), key=lambda p: atan2((p - c).dot(w), (p - c).dot(u)))
        mid = sum(cell, Vector()) / len(cell)
        if len(cell) == 5 and mid.y > .3:
            crown.append((mid, (warp(n) - Vector((0, cy, 0))).normalized()))
        cut = []
        for a, b in zip(cell[-1:] + cell[:-1], cell):
            if (a.y >= floor) != (b.y >= floor):
                cut.append(a.lerp(b, (floor - a.y) / (b.y - a.y)))
            if b.y >= floor:
                cut.append(b)
        if len(cut) < 3:
            continue
        mid = sum(cut, Vector()) / len(cut)
        tip = mid + (mid - Vector((0, cy, 0))).normalized() * .035
        for a, b in zip(cut, cut[1:] + cut[:1]):        # one-sided on purpose: clear from within
            tri = [a, b, tip]
            if (b - a).cross(tip - a).dot(mid - Vector((0, cy, 0))) < 0:
                tri.reverse()
            batch.append((VEIL, tri, None))
    bm.free()

    part('Aegis_GlowStuds')          # a ward stone hangs in every five-sided cell
    for p, out in crown:
        top = out.y > .98
        spike([WHITE, CY, VI] if top else [CY, VI, VI2], p, out, .13 if top else .085, .115 if top else .095, 5, belly=.18, tail=.05)

    part('Aegis_Base')
    r = rx * sqrt(1 - (cy / ry) ** 2)
    rail(r, .085, .10, CY, 28)
    for i in range(10):
        with at(*polar(r, i * tau / 10), ry=i * 36):
            plate(lambda k, j: [BRASS, GOLD][k > 0], [(-.075, -.10), (.075, -.10), (.045, .14), (-.045, .14)], [(0, 0), (0, .09), (.03, .14)], top=GOLD)
            gem([CY, WHITE], (0, .14, .01), .08, .036)
    export('vfx_arcane_aegis_dome_v4', 2.2, 2.1)


# ---------------------------------------------------------------- 3. Nova

def nova():
    def crest(amp):
        def wave(i, dr, y):
            k = (1, -.25, .45, -.25)[i % 4]
            return dr + amp * k * (.35 + y * 3), y * (1 + .38 * k)
        return wave
    lip = lambda w, h: [(-w, 0), (w * .75, 0), (w * .35, h * .45), (w, h), (w * .15, h * .80), (-w * .5, h * .38)]

    part('Nova_GlowOuter')
    hoop(lambda i, j: [VI3, VI3, VI2, VI, CY, VI2][j], 1.24, lip(.135, .20), 56, wave=crest(.050))
    part('Nova_GlowMid')
    hoop(lambda i, j: [CY3, CY3, CY2, CY, WHITE, CY2][j], .86, lip(.110, .18), 48, wave=crest(.040))
    part('Nova_GlowInner')
    hoop(lambda i, j: [BRASS, BRASS, GOLD, SUN, SUN, GOLD][j], .52, lip(.090, .16), 36, wave=crest(.030))

    part('Nova_Lances')              # flat gold rays racing along the ground
    for i in range(8):
        a = (i + .5) * tau / 8
        spike([SUN, GOLD], polar(.30, a, .035), polar(1, a), 1.36 if i % 2 else 1.22, .058, belly=.42)

    part('Nova_GlowSpikes', (0, .12, 0))
    for count, r, tilt, length, fat, tones, off in [(16, 1.16, 27, .60, .085, VIOLET, 0), (12, .80, 48, .66, .090, CYAN, .13),
                                                   (8, .42, 66, .74, .095, [SUN, GOLD, SUN], .2)]:
        for i in range(count):
            a = i * tau / count + off
            k = 1 if i % 2 == 0 else .62
            t = radians(tilt + rng.uniform(-4, 4))
            axis = polar(cos(t), a + rng.uniform(-.05, .05), sin(t))
            hot = [WHITE] + tones[:2] if k == 1 else tones
            spike(hot, polar(r, a, .06), axis, length * k * rng.uniform(.94, 1.05), fat * (.72 + .28 * k), 5, rng.random() * 6, .24, kink=.42)

    part('Nova_GlowCore', (0, .5, 0))
    spike([WHITE, SUN], (0, .30, 0), (0, 1, 0), 1.0, .15, 4, pi / 4, .22, tail=.28)
    for i in range(4):               # the four-armed star itself
        a = i * tau / 4 + pi / 4
        spike([WHITE, SUN], (0, .52, 0), polar(1, a, .0), .42, .085, 4, 0, .16)
        spike([CY, WHITE], (0, .52, 0), polar(1, a + pi / 4, .75), .34, .055, 4, 0, .2)

    part('Nova_GlowMotes', (0, .5, 0))
    for i in range(18):
        a = i * 2.399963
        r = .62 + .92 * ((i * .618) % 1)
        y = .52 + .44 * exp(-(r - .5) * 1.6) + rng.uniform(-.06, .10)
        s = rng.uniform(.75, 1.25)
        gem([[WHITE, CY], [VI, VI2], [SUN, GOLD]][i % 3], polar(r, a, y), .15 * s, .042 * s, turn=a)
    export('vfx_starlight_nova_burst_v4', 3.4, 1.3)


# ---------------------------------------------------------------- 4. Snare

def snare():
    P = [Vector(p) for p in [(1.12, .05), (1.50, .50), (1.18, 1.30), (.44, .90)]]
    bez = lambda t: P[0] * (1 - t) ** 3 + P[1] * 3 * t * (1 - t) ** 2 + P[2] * 3 * t * t * (1 - t) + P[3] * t ** 3
    fat = lambda t: .150 * (1 - t) ** .62 + .006

    def section(t, k=1):
        c, d = bez(t), (bez(min(1, t + .01)) - bez(max(0, t - .01))).normalized()
        n = Vector((d.y, -d.x))      # away from the trap's centre
        w = fat(t) * k
        return [(b * w, c.y + n.y * o * w * 1.15, c.x + n.x * o * w * 1.15)
                for b, o in [(-.26, 1), (.26, 1), (.84, .15), (.16, -1), (-.16, -1), (-.84, .15)]]

    part('Snare_Claws')
    for q in range(4):
        with at(ry=q * 90 + 32):
            ts = [i / 11 for i in range(12)]
            loft(lambda i, j: [EDGE, GOLD, EDGE, FACET, VI, FACET][j], [section(t) for t in ts])
            for t0, t1, k in [(.10, .17, 1.24), (.40, .455, 1.24), (.66, .70, 1.28)]:
                loft(lambda i, j: GOLD if j != 4 else BRASS, [section(t0, k * .9), section((t0 + t1) / 2, k), section(t1, k * .9)])
            with at(0, 0, 1.12):     # split obsidian foot
                plate(lambda i, j: [ONYX, FACET, EDGE][i], [(-.25, -.14), (-.10, -.25), (.13, -.23), (.27, -.04), (.17, .17), (-.05, .23), (-.24, .11)],
                      [(0, 0), (.015, .085), (.065, .14)], top=FACET)
                for s in (-1, 1):
                    spike([EDGE, FACET, ONYX], (s * .20, .01, .06), (s * .55, 1, .35), .30, .070, 5, s, .3)
            for t in (.27, .55):     # rune stones set into the ridge
                c, d = bez(t), (bez(t + .01) - bez(t - .01)).normalized()
                n = Vector((d.y, -d.x))
                p = c + n * fat(t) * 1.15
                spike([CY, WHITE], (0, p.y - d.y * .075, p.x - d.x * .075), (0, d.y, d.x), .17, .038, 4, 0, .5)

    part('Snare_Seal')
    rail(.93, .050, .065, VI, 30)
    plate(lambda i, j: [ONYX, FACET, GOLD, BRASS, CY2][i], [(.36 * sin(i * tau / 8), .36 * cos(i * tau / 8)) for i in range(8)],
          [(0, 0), (.0, .05), (.03, .085), (.065, .085), (.075, .06)], top=ONYX)
    for i in range(8):
        with at(*polar(.645, (i + .5) * tau / 8, 0), ry=(i + .5) * 45):
            glyph(CY if i % 2 else VI, i, .20, .030, .035)

    for name, off, tones in [('Snare_GlowRibbonsCyan', 0, (WHITE, CY, CY2)), ('Snare_GlowRibbonsViolet', pi / 2, (CY, VI, VI2))]:
        part(name, (0, .4, 0))
        for q in range(2):
            path = []
            for i in range(27):
                t = i / 26
                a = off + q * pi + radians(32) + t * tau * 1.15
                r = .84 * (1 - t) ** 1.15 + .10 + .04 * sin(t * tau * 2)
                path.append(polar(r, a, .09 + .80 * t ** 1.25))
            ribbon(tones, path, lambda i: (0, 1, 0), .014, lambda t: .085 * sin(pi * min(1, .06 + t * .97)) ** .6 + .004)

    part('Snare_GlowHeart', (0, .55, 0))
    gem([WHITE, CY, VI, CY, VI2], (0, .56, 0), .46, .125, n=5)
    for i in range(5):
        a = i * tau / 5
        gem([VI, CY], polar(.27, a, .60 + .12 * (i % 2)), .13, .034, turn=a)
    export('vfx_aether_snare_trap_v4', 2.4, 1.1)


# ---------------------------------------------------------------- 5. Rift

FONT = {'1': ['010', '110', '010', '010', '111'], '.': ['0', '0', '0', '0', '1'], '4': ['101', '101', '111', '001', '001'],
        'M': ['10001', '11011', '10101', '10001', '10001'], 'B': ['110', '101', '110', '101', '110'], ' ': ['0'] * 5}


def pixels(m, text, px, depth):
    """Pixel lettering on the local XY plane, centred. Rows of lit cells share one block."""
    x = -(sum(len(FONT[c][0]) + 1 for c in text) - 1) / 2
    for c in text:
        for row, line in enumerate(FONT[c]):
            i = 0
            while i < len(line):
                j = i
                while j < len(line) and line[j] == '1':
                    j += 1
                if j > i:
                    cube(m, ((x + (i + j) / 2) * px, (2 - row) * px, depth / 2), ((j - i) * px * .97, px * .90, depth))
                i = max(j, i + 1)
        x += len(FONT[c][0]) + 1


def rift():
    CY0 = 1.64
    oval = lambda a, w, h: (w * sin(a) * (1 - .10 * cos(a)), -h * cos(a))      # drawn (x, -y): a = 0 is the top

    part('Rift_Frame', (0, CY0, 0))
    n = 15
    cuts = [(i + rng.uniform(-.16, .16)) * tau / n for i in range(n)]
    for i in range(n):
        a, b = cuts[i], cuts[(i + 1) % n] + (tau if i == n - 1 else 0)
        mid = (a + b) / 2
        loose = exp(-((mid - .95) / .55) ** 2)     # the upper right is coming apart
        a, b = a + .022 + .05 * loose, b - .022 - .05 * loose
        fat = .235 + .05 * (i % 2) - .07 * loose
        spur = fat + (.17 if i % 2 else .07) + .10 * (abs(cos(mid)) > .85)
        lean = rng.uniform(.3, .7)
        out = lambda t, k: tuple(Vector(oval(t, .70, 1.22)) + Vector((sin(t), -cos(t))) * k)
        poly = [out(a, 0), out((a + b) / 2, rng.uniform(-.05, .02)), out(b, 0), out(b, fat * rng.uniform(.8, 1.05)), out(a + (b - a) * lean, spur), out(a, fat * rng.uniform(.8, 1.05))]
        push = Vector((sin(mid), cos(mid))) * .13 * loose
        d = .15 + rng.uniform(-.02, .05)
        with upright(push.x, CY0 + push.y, rng.uniform(-.03, .05) + .06 * loose, rng.uniform(-3, 3) * loose):
            lit = 0 if ccw(poly) is poly else 1
            inner = {1, 2} if not lit else {4, 5}
            plate(lambda k, j: (CY if k == 1 else CY2) if j in inner else [EDGE, FACET, EDGE][k], poly,
                  [(.045, -d), (0, -d + .05), (0, d - .05), (.045, d)], top=ONYX if i % 3 else FACET)

    part('Rift_GlowSeam', (0, CY0, 0))        # shows through the fractures
    with upright(0, CY0, 0):
        rows = []
        for i in range(30):
            a = i * tau / 30
            c, u = Vector(oval(a, .70, 1.22)), Vector((sin(a), -cos(a)))
            rows.append([(c.x + u.x * (.11 + dr), y, c.y + u.y * (.11 + dr)) for dr, y in lozenge(.06, .07)])
        loft(CY, rows, closed=True)

    part('Rift_Void', (0, CY0, 0))
    with upright(0, CY0, 0):
        for k, (w, h, d, m, side, jag) in enumerate([(.76, 1.28, .030, VI3, VI3, 0), (.60, 1.10, .055, CY3, CY2, .06), (.45, .98, .080, VI2, VI, .09),
                                                     (.29, .84, .105, ONYX, VI, .07)]):
            pts = []
            for i in range(24):
                p = Vector(oval(i * tau / 24, w, h))
                pts.append(tuple(p * (1 + (jag * (1 if i % 2 else -1) * rng.uniform(.5, 1.2)))))
            plate(lambda i, j: side, pts, [(0, -d), (0, d)], top=m)
    part('Rift_GlowTear', (0, CY0, 0))        # the crack itself, a lightning-shaped sliver
    zig = [(.02, -1.02), (-.05, -.74), (.07, -.62), (-.02, -.36), (.10, -.24), (-.01, .02), (.09, .16), (-.06, .42), (.05, .54), (-.03, .80), (.01, 1.02)]
    with upright(0, CY0, 0):
        rows = [[(x - w, 0, z), (x, -.135, z), (x + w, 0, z), (x, .135, z)] for (x, z), w in zip(zig, [.004, .05, .07, .09, .105, .115, .105, .09, .07, .045, .004])]
        loft(lambda i, j: WHITE if j in (0, 3) else CY, rows)

    part('Rift_GlowDataRings', (0, CY0, .22))  # disk tracks: three rings of uneven sectors round a gold hub
    with upright(0, CY0, .22):
        for r, w, y, tones, blocks in [(.315, .030, .00, [SUN, SUN], [5, 2, 4, 3, 6]), (.450, .036, .035, [CY, CY2], [3, 7, 2, 5, 3, 6]), (.600, .040, .07, [CY, VI], [6, 2, 3, 8, 2, 4, 5])]:
            total, a = sum(blocks) + .9 * len(blocks), r * 9
            for i, b in enumerate(blocks):
                span = b / total * tau
                hoop(tones[i % 2], r, [(-w, y - .018), (w, y - .018), (w, y + .018), (-w, y + .018)], max(2, round(span / .30)), a, a + span)
                a += (b + .9) / total * tau
        hoop(lambda i, j: GOLD, .165, [(-.045, -.03), (.045, -.03), (.045, .02), (.0, .04), (-.045, .02)], 16)
        bar(GOLD, (.0, 0), (.0, -.13), .05, .03, -.01)
        gem([WHITE, SUN], (0, .01, 0), .12, .07, n=4)

    part('Rift_GlowVoxels', (.55, 2.35, .1))
    for i in range(34):               # thrown from the broken corner, thinning as they go
        t = (i / 33) ** .8
        a = .95 + rng.uniform(-.62, .62) * (1 - .35 * t)
        k = .92 + .42 * t + rng.uniform(-.06, .06)
        s = (.175 - .115 * t) * rng.uniform(.75, 1.2)
        x, y = oval(a, .70 * k + .10, 1.22 * k + .04)
        x = min(x, 1.17 - s / 2)
        tone = [[CY, CY2], [WHITE, CY], [CY2, CY3], [CY, CY3], [VI, VI2]][i % 5]
        cube(tone, (x, min(CY0 - y, 3.12 - s / 2), .17 + rng.uniform(-.30, .42) * (.5 + t)), s, *((0, 0, 0) if i % 3 else (rng.uniform(-30, 30), rng.uniform(0, 80), 0)))
    part('Rift_GlowStrays', (0, CY0, .3))
    for i in range(16):               # and a few spilling forward from the tear
        a, q = i * 2.399963, .30 + .62 * ((i * .618) % 1)
        s = rng.uniform(.05, .11)
        cube([[CY, CY2], [WHITE, CY], [VI, VI2]][i % 3], (-.12 + q * .95 * sin(a), CY0 + q * 1.15 * cos(a), .34 + .34 * ((i * .37) % 1)), s, 0, rng.choice([0, 0, 25, 45]), 0)

    part('Rift_Plinth')
    with upright(0, 0, 0):
        plate(lambda i, j: [EDGE, ONYX, EDGE][i], [(-.86, 0), (.84, 0), (.77, -.27), (.60, -.37), (-.63, -.35), (-.79, -.24)], [(.03, -.30), (0, -.27), (0, .29), (.03, .32)], top=ONYX)
        # a gold sill round the lettering
        plate(lambda i, j: [BRASS, GOLD, GOLD, BRASS][i], [(-.64, -.045), (.64, -.045), (.60, -.325), (-.60, -.325)], [(0, .30), (0, .335), (.022, .345), (.030, .325)], top=ONYX)
    with at(0, .183, .322):
        pixels(CY, '1.44 MB', .043, .045)
    for x, z, h, ax in [(-.90, .10, .62, -.42), (.90, .05, .50, .45), (-.72, .30, .34, -.5), (.74, .29, .30, .5), (-.98, -.12, .36, -.6), (.70, -.27, .48, .3), (-.60, -.28, .42, -.3)]:
        spike([FACET, EDGE, ONYX], (x, .0, z), (ax, 1, .25 * (1 if z > 0 else -1)), h, h * .20, 5, x * 7, .3)
    export('vfx_hacker_ascii_rift_v4', 2.4, 3.2)


# ---------------------------------------------------------------- 6. Phase blink

def blink():
    mid = .80
    swell = lambda t: .10 + .62 * sin(pi * min(1, t * .98) ** 1.35) ** .9        # tail to head
    X = lambda t: -1.36 + 2.50 * t

    def coil(off, turns, k=1, t0=0, t1=1, n=56):
        pts = []
        for i in range(n + 1):
            t = t0 + (t1 - t0) * i / n
            a, r = off + turns * tau * t, swell(t) * k
            pts.append(Vector((X(t), mid + r * cos(a), r * sin(a))))
        return pts
    for name, off, tones in [('Blink_GlowRibbonCyan', 0, (WHITE, CY, CY2)), ('Blink_GlowRibbonGold', pi, (SUN, GOLD, SUN))]:
        part(name, (0, mid, 0))
        ribbon(tones, coil(off, 2.1), lambda i: (1, 0, 0), .020, lambda t: .165 * sin(pi * min(1, t * .985 + .015)) ** .75)
    part('Blink_GlowRibbonViolet', (0, mid, 0))
    for off in (pi / 2, 3 * pi / 2):         # thin inner echoes, half as wide
        ribbon((VI, VI, VI2), coil(off, 2.1, .52, .08, .90, 36), lambda i: (1, 0, 0), .014, lambda t: .060 * sin(pi * min(1, t * .97 + .02)) ** .7)

    part('Blink_GlowHeading', (.4, mid, 0))   # chevrons read as direction at any range
    for i in range(4):
        s, x = .10 + .052 * i, -.62 + .47 * i
        with upright(x, mid, 0):
            v = [(-1, -1), (-.25, -1), (.75, 0), (-.25, 1), (-1, 1), (0, 0)]
            plate(lambda k, j: [CY2, CY, CY2][k], [(a * s, b * s) for a, b in v], [(.012, -.035), (0, -.018), (0, .018), (.012, .035)], top=WHITE if i == 3 else CY)
    spike([WHITE, CY, WHITE, CY2], (1.02, mid, 0), (1, 0, 0), .40, .105, 4, 0, .22, tail=.12)

    part('Blink_Gate', (.98, mid, 0))         # the ring the wizard steps out of
    with at(.98, mid, 0, rz=-90):
        hoop(lambda i, j: [BRASS, GOLD, SUN, GOLD][j], .375, lozenge(.036, .040), 28)
        for i in range(6):
            gem([CY, WHITE], polar(.375, i * tau / 6), .17, .042, polar(1, i * tau / 6))

    part('Blink_GlowSparks', (0, mid, 0))
    for i in range(22):
        t = .04 + .90 * ((i * .618034) % 1)
        a = i * 2.399963
        r = min(.70, swell(t) * 1.0 + rng.uniform(.02, .16))
        l = rng.uniform(.16, .36) * (1.15 - .5 * t)
        gem([[WHITE, CY], [SUN, GOLD], [VI, VI2], [CY, CY2]][i % 4], (X(t), mid + r * cos(a), r * sin(a)), l, .024 + l * .085, (1, 0, 0), turn=a)
    export('vfx_phase_blink_trail_v4', 2.8, 1.6)


ALL = {'vfx_waystone_rune_ring_v4': waystone, 'vfx_arcane_aegis_dome_v4': aegis, 'vfx_starlight_nova_burst_v4': nova,
       'vfx_aether_snare_trap_v4': snare, 'vfx_hacker_ascii_rift_v4': rift, 'vfx_phase_blink_trail_v4': blink}


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.sample_clamp_indirect = 4
    device = 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            device = 'GPU'
    except Exception as e:
        print('OPTIX unavailable:', e)
    sc.cycles.device = device
    print('CYCLES device', device)
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .29, .62, 1)
    bg.inputs[1].default_value = .50
    bloom(sc)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(14, 0), (-7, 0), (-8.5, .25), (-9.6, 1), (-10.2, 2.4), (-10.4, 16)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.045, .036, .100, 1)
    p.inputs['Roughness'].default_value = .45
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


def bloom(sc):
    """A breath of glow on the lit parts. Skipped if this Blender names things otherwise."""
    try:
        nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
        gl.inputs['Type'].default_value = 'Bloom'
        gl.inputs['Threshold'].default_value = 1.3
        gl.inputs['Strength'].default_value = .16
        gl.inputs['Size'].default_value = .40
        nt.links.new(rl.outputs[0], gl.inputs[0])
        nt.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = nt
    except Exception as e:
        print('BLOOM skipped:', e)


def lamp(pos, target, watts, col, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, col, 'DISK', size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam')
    d.lens = lens
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o


def place(stem, x, z, yaw):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE = (1, .62, .33), (.22, .62, 1), (.62, .36, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path)


def sheet():
    sc = studio(1600, 900, 16)
    # tall pieces behind, ground circles in front where the camera looks down into them
    for stem, x, z, yaw in [('vfx_arcane_aegis_dome_v4', -3.55, -1.9, 12), ('vfx_hacker_ascii_rift_v4', 0, -2.2, 8), ('vfx_phase_blink_trail_v4', 3.55, -1.8, 14),
                            ('vfx_waystone_rune_ring_v4', -3.60, 1.55, 0), ('vfx_aether_snare_trap_v4', 0, 1.60, 0), ('vfx_starlight_nova_burst_v4', 3.60, 1.45, 0)]:
        place(stem, x, z, yaw)
    lamp((-6.5, 8, 8), (-.5, .8, 0), 1100, WARM, 3.2)
    lamp((8, 5, 8), (2, 1, 0), 350, (.72, .66, 1), 5)
    lamp((7.5, 6.5, -7), (1, 1, 0), 1000, ICE, 2.5)
    lamp((-8, 6, -7), (-2, 1, 0), 900, MAUVE, 2.5)
    camera(sc, (0, 7.4, 13.6), (0, .72, -.15), 44)
    shoot(sc, SHEET)


def closeups(folder):
    for stem, (d, y, eye) in {'vfx_waystone_rune_ring_v4': (4.6, .15, 3.2), 'vfx_arcane_aegis_dome_v4': (5.2, 1.0, 1.4), 'vfx_starlight_nova_burst_v4': (5.4, .45, 2.4),
                              'vfx_aether_snare_trap_v4': (4.1, .45, 1.9), 'vfx_hacker_ascii_rift_v4': (6.6, 1.6, .5), 'vfx_phase_blink_trail_v4': (4.9, .8, .7)}.items():
        if ONLY and stem not in ONLY:
            continue
        sc = studio(1200, 800, 12)
        place(stem, 0, 0, 14)
        lamp((-4, 5, 5), (0, y, 0), 380, WARM, 2)
        lamp((5, 3, 5), (0, y, 0), 130, (.72, .66, 1), 3)
        lamp((3.5, 4.5, -3.5), (0, y, 0), 340, ICE, 1.6)
        camera(sc, (0, y + eye, d), (0, y, 0), 38)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    close = [w[6:] for w in words if w.startswith('close=')]
    ONLY = [w for w in words if w in ALL]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.read_factory_settings(use_empty=True)
            paint()
            for name, make in ALL.items():
                rng.seed(name)
                if not ONLY or name in ONLY:
                    make()
        for folder in close:
            closeups(folder)
        if not words or 'sheet' in words:
            sheet()
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
