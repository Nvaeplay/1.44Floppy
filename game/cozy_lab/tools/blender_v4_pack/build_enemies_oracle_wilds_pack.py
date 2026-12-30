"""Oracle bastion constructs, Moonfall undead and wild guardians (v4 pack, sheet 33).

  blender --background --factory-startup --python build_enemies_oracle_wilds_pack.py -- [build] [sheet] [close=DIR] [name ...]

With no words after `--` it builds all six GLBs and photographs the exported files.
`close=DIR` saves a front/back plate per enemy for review; short names (lich, treant ...)
limit build and close-ups. Coordinates are Godot metres: Y up, facing +Z, the
character's right hand on -X. Only the final mesh conversion changes axes.

Every primitive is a closed solid and is turned outward by its signed volume, so mirrored
limbs need no special care. Each face takes a whole painted swatch, as in blender_v2.
"""
import bpy, random, sys, traceback
import numpy as np
from contextlib import contextmanager
from math import sin, cos, pi, tau, radians
from mathutils import Matrix, Vector as V
from mathutils.geometry import tessellate_polygon
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB / 'assets/models_v4_pack/enemies_oracle_wilds'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_33_enemies_oracle_wilds.png'
BUDGET = (900, 5500)
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))

# Light carried by the material only: colour, emission strength.
GLOW = {
    'gold*': ('ffa51e', 2.0), 'amber*': ('ff7208', 2.1), 'ember*': ('d63a08', 1.2),
    'violet*': ('8428f5', 1.6), 'violetD*': ('4a16b8', .8), 'violetH*': ('b266ff', 2.0),
    'cyan*': ('12a6e6', 1.3), 'fen*': ('30f58a', 1.7),
}

rng = random.Random(33)
parts, mats, slots, counts = {}, {}, {}, {}
XF = [Matrix.Identity(4)]
over = []


def bc(p):
    return V((p[0], -p[2], p[1]))


def srgb(h):
    c = [v / 255 for v in bytes.fromhex(h)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c] + [1]


# ---------------------------------------------------------------- painted swatches

def swatch(kind, hexcol, seed):
    """One 128 px tile, brighter towards the top, with a worn light edge."""
    r = np.random.default_rng(seed)
    y, x = np.mgrid[:128, :128] / 127.
    base = np.array(list(bytes.fromhex(hexcol))) / 255.

    def noise(fx, fy, n=5):
        s = sum(np.sin(x * fx * r.uniform(.5, 1.5) + y * fy * r.uniform(-1.4, 1.4) + r.uniform(0, tau)
                       + 1.3 * np.sin(y * fy * .4 * r.uniform(.5, 1.5) + x * fx * .3 + r.uniform(0, tau))) for _ in range(n))
        return s / n
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y))
    wobble = .012 * np.round(noise(30, 30) * 3)
    rough, metal, tint = .8, 0., np.zeros((128, 128))
    light = .74 + .34 * y + .10 * np.round(noise(13, 9) * 4) / 4
    rim = .10 * (edge < .045 + wobble)
    if kind == 'cloth':
        light += .11 * noise(26, 3) + .03 * np.sin(x * 260) * np.sin(y * 260)
        light -= .22 * (y - .5)
        rim *= .12
        rough = .88
    elif kind == 'metal':
        light += .13 * np.sin(x * 9 + y * 6) + .05 * noise(90, 5)
        rim *= 2
        rough, metal = .34, .72
    elif kind == 'bark':
        g = noise(46, 4, 4)
        light += .20 * g - .30 * (g < -.42) + .06 * noise(120, 8) - .30 * (y - .5)
        rim *= 0
        rough = .92
    elif kind == 'stone':
        light += .10 * noise(38, 34) - .20 * (np.abs(noise(9, 11, 3)) < .025) + .05 * (r.random((128, 128)) - .5)
        rim *= 1.4
        rough = .86
    elif kind == 'bone':
        light += .07 * noise(12, 26) - .24 * (np.abs(noise(7, 15, 3)) < .016)
        rough = .62
    elif kind == 'scale':
        d = np.hypot((x - .5) * 1.1, y - .42)
        light = .66 + .62 * np.clip(d, 0, .7) + .07 * noise(30, 30)
        rim *= 1.6
        rough = .42
    elif kind == 'moss':
        light += .22 * noise(60, 34) + .10 * (r.random((128, 128)) - .5)
        rim *= .3
        rough = .95
    elif kind == 'page':
        light = .86 + .12 * y - .20 * ((np.floor(y * 26) % 2 == 0))
        rough = .9
    rgb = np.clip(base * np.round(light * 26)[:, :, None] / 26 + (rim * (.5 + y))[:, :, None], 0, 1)
    mr = np.zeros((128, 128, 3))
    mr[:, :, 1] = np.clip(rough + .05 * np.round(noise(14, 14) * 3), .15, 1)
    mr[:, :, 2] = metal
    return rgb, mr


def palette(name, inks):
    """Up to sixteen inks, 'key': (kind, colour), packed into one 512 px atlas."""
    slots.clear()
    mats.clear()
    rgb, mr = np.ones((512, 512, 4), 'f'), np.ones((512, 512, 4), 'f')
    assert len(inks) <= 16
    for i, (k, (kind, col)) in enumerate(inks.items()):
        slots[k] = i
        p = np.s_[i // 4 * 128:i // 4 * 128 + 128, i % 4 * 128:i % 4 * 128 + 128, :3]
        rgb[p], mr[p] = swatch(kind, col, i * 7 + len(name))
    m = bpy.data.materials.new('Pigment_' + name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

    def tex(label, buf, data):
        img = bpy.data.images.new(f'{name}_{label}', 512, 512, alpha=False, is_data=data)
        img.pixels.foreach_set(buf.ravel())
        img.pack()
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = img
        return n.outputs[0]
    nt.links.new(tex('pigment', rgb, False), p.inputs['Base Color'])
    sep = nt.nodes.new('ShaderNodeSeparateColor')
    nt.links.new(tex('gloss', mr, True), sep.inputs[0])
    nt.links.new(sep.outputs[1], p.inputs['Roughness'])
    nt.links.new(sep.outputs[2], p.inputs['Metallic'])
    mats['atlas'] = m
    for k, (col, power) in GLOW.items():
        g = bpy.data.materials.new('Glow_' + k[:-1])
        g.use_nodes = True
        g.use_backface_culling = True
        p = next(n for n in g.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        c = srgb(col)
        p.inputs['Base Color'].default_value = [v * .5 for v in c[:3]] + [1]
        p.inputs['Roughness'].default_value = .3
        p.inputs['Emission Color'].default_value = c
        p.inputs['Emission Strength'].default_value = power
        mats[k] = g


# ---------------------------------------------------------------- plumbing

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1):
    """Move everything built inside. Degrees; applied Z, X, then Y. `s` may be a triple."""
    m = (Matrix.Translation((x, y, z)) @ Matrix.Rotation(radians(ry), 4, 'Y')
         @ Matrix.Rotation(radians(rx), 4, 'X') @ Matrix.Rotation(radians(rz), 4, 'Z'))
    if s != 1:
        m = m @ Matrix.Diagonal((*(s if isinstance(s, tuple) else (s, s, s)), 1))
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


@contextmanager
def facing(p, n, up=Y):
    """Local +Z looks along n, local +Y roughly along up."""
    z = V(n).normalized()
    x = V(up).cross(z)
    x = (x if x.length > 1e-4 else X.cross(z)).normalized()
    y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = V(p)
    XF.append(XF[-1] @ m)
    try:
        yield
    finally:
        XF.pop()


def part(name, pivot=(0, 0, 0)):
    """Start a mesh node with its own pivot, so the game can swing or spin it."""
    global batch
    batch = parts.setdefault(name, (V(pivot), []))[1]


def emit(faces):
    """One closed solid: [(key, points[, points to fit the swatch on])]."""
    m, out, vol = XF[-1], [], 0
    for key, pts, *fit in faces:
        ps = []
        for p in pts:
            q = m @ V(p)
            if not ps or (q - ps[-1]).length > 1e-5:
                ps.append(q)
        if len(ps) > 1 and (ps[0] - ps[-1]).length < 1e-5:
            ps.pop()
        if len(ps) > 2:
            out.append((key, ps, [m @ V(p) for p in fit[0]] if fit else None))
    if not out:
        return
    c = sum((f[1][0] for f in out), V((0, 0, 0))) / len(out)
    for _, ps, _ in out:
        for a, b in zip(ps[1:], ps[2:]):
            vol += (ps[0] - c).dot((a - c).cross(b - c))
    batch.extend((k, ps if vol > 0 else ps[::-1], f) for k, ps, f in out)


def key(k, j, i):
    return k(j, i) if callable(k) else k


# ---------------------------------------------------------------- solids

def loft(rows, k, caps=None):
    rows = [[V(p) for p in r] for r in rows]
    n, fs = len(rows[0]), []
    for j, (a, b) in enumerate(zip(rows, rows[1:])):
        fs += [(key(k, j, i), [a[i - 1], a[i], b[i], b[i - 1]]) for i in range(n)]
    c0, c1 = caps or (key(k, 0, 0), key(k, len(rows) - 2, 0))
    emit(fs + [(c0, rows[0][::-1]), (c1, rows[-1])])


def polar(a, y, r, sx=1, sz=1):
    """Angle measured from the front (+Z) towards the character's left (+X)."""
    return V((sin(a) * r * sx, y, cos(a) * r * sz))


def lathe(prof, k, n=12, sx=1, sz=1, turn=0, folds=0, caps=None):
    """prof: (y, radius[, dx, dz[, fold depth]])."""
    rows = []
    for y, r, *e in prof:
        dx, dz, f = (*e, 0, 0, 0)[:3]
        rows.append([polar(a, y, r * (1 + f * cos(folds * a)), sx, sz) + V((dx, 0, dz))
                     for a in [tau * i / n + turn for i in range(n)]])
    loft(rows, k, caps)


def ball(r, k, n=8, l=5, s=(1, 1, 1), c=(0, 0, 0)):
    with at(*c, s=s):
        lathe([(-r * cos(pi * i / l), r * sin(pi * i / l) if 0 < i < l else 0) for i in range(l + 1)], k, n)


def curve(pts, m):
    """Catmull-Rom through pts, m segments in all."""
    p = [V(q) for q in pts]
    p = [p[0] * 2 - p[1], *p, p[-1] * 2 - p[-2]]
    out = []
    for j in range(m + 1):
        t = j / m * (len(p) - 3)
        i = min(int(t), len(p) - 4)
        t -= i
        a, b, c, d = p[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out


def tube(pts, r, k, n=6, flat=1, ref=None, lump=0, turn=0, caps=None):
    """Swept solid. r: number, (start, end) or one per point. flat squashes across ref."""
    pts = [V(p) for p in pts]
    m = len(pts)
    if not isinstance(r, (list, tuple)):
        r = [r] * m
    elif len(r) == 2 and m != 2:
        r = [r[0] + (r[1] - r[0]) * i / (m - 1) for i in range(m)]
    elif len(r) != m:
        r = [float(v) for v in np.interp(np.linspace(0, 1, m), np.linspace(0, 1, len(r)), r)]
    rows, u = [], V(ref) if ref else None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]).normalized()
        if u is None:
            u = d.orthogonal()
        u = (u - d * u.dot(d)).normalized()
        w = d.cross(u)
        rows.append([p + (u * cos(a) + w * (sin(a) * flat)) * (r[i] * (1 + (rng.uniform(-lump, lump) if lump else 0)))
                     if r[i] > 1e-4 else p for a in [tau * q / n + turn for q in range(n)]])
    loft(rows, k, caps)


def spike(a, b, r, k, n=4, bend=None):
    a, b = V(a), V(b)
    if bend is None:
        tube([a, b], (r, 0), k, n)
    else:
        tube([a, (a + b) / 2 + V(bend), b], (r, r * .62, 0), k, n)


def sheet(P, k, th=.012, back=None, rim=None, c=None, closed=False):
    """A grid P[row][col] given thickness. c is a point behind the outer side."""
    P = [[V(p) for p in r] for r in P]
    J, I = len(P), len(P[0])
    nb = lambda i: (i % I) if closed else min(max(i, 0), I - 1)
    F, B = [], []
    for j in range(J):
        f, b = [], []
        for i in range(I):
            du = P[j][nb(i + 1)] - P[j][nb(i - 1)]
            dv = P[min(j + 1, J - 1)][i] - P[max(j - 1, 0)][i]
            n = du.cross(dv)
            n = n.normalized() if n.length > 1e-9 else Z
            if c is not None and n.dot(P[j][i] - V(c)) < 0:
                n = -n
            f.append(P[j][i] + n * th / 2)
            b.append(P[j][i] - n * th / 2)
        F.append(f)
        B.append(b)
    back, fs = back or k, []
    rim = rim or k
    for j in range(J - 1):
        for i in range(I if closed else I - 1):
            q = nb(i + 1)
            fs.append((key(k, j, i), [F[j][i], F[j][q], F[j + 1][q], F[j + 1][i]]))
            fs.append((key(back, j, i), [B[j][i], B[j + 1][i], B[j + 1][q], B[j][q]]))
        if not closed:
            fs.append((key(rim, j, 0), [F[j][0], F[j + 1][0], B[j + 1][0], B[j][0]]))
            fs.append((key(rim, j, I - 2), [F[j + 1][-1], F[j][-1], B[j][-1], B[j + 1][-1]]))
    for i in range(I if closed else I - 1):
        q = nb(i + 1)
        fs.append((key(rim, 0, i), [F[0][q], F[0][i], B[0][i], B[0][q]]))
        fs.append((key(rim, J - 2, i), [F[-1][i], F[-1][q], B[-1][q], B[-1][i]]))
    emit(fs)


def ring(r, w, h, k, n=24, a0=0, a1=tau, inner=None):
    """Flat hoop in the local XY plane: radial width w, thickness h along Z."""
    full = abs(a1 - a0 - tau) < 1e-6
    m = n if full else n + 1
    sec = [[V((cos(a) * q, sin(a) * q, z)) for q, z in [(r - w / 2, -h / 2), (r + w / 2, -h / 2), (r + w / 2, h / 2), (r - w / 2, h / 2)]]
           for a in [a0 + (a1 - a0) * i / n for i in range(m)]]
    fs, ks = [], [inner or k, k, k, k]
    for j in range(n):
        a, b = sec[j], sec[(j + 1) % m]
        fs += [(key(ks[i], j, i), [a[i - 1], a[i], b[i], b[i - 1]]) for i in range(4)]
    if not full:
        fs += [(key(k, 0, 0), sec[0][::-1]), (key(k, n - 1, 0), sec[-1])]
    emit(fs)


def crescent(r, a0, a1, w, th, kout, kin, n=12, pw=.75, t0=0, t1=1):
    """Moon blade in local XY, sharp on its outer edge. t0..t1 keeps only a piece of it."""
    rows = []
    for i in range(n + 1):
        t = t0 + (t1 - t0) * i / n
        a, q = radians(a0 + (a1 - a0) * t), max(0, sin(pi * t)) ** pw
        d = V((cos(a), sin(a), 0))
        rows.append([d * r, d * (r - w * q * .5) + Z * th * q, d * (r - w * q), d * (r - w * q * .5) - Z * th * q])
    loft(rows, lambda j, i: kout if i < 2 else kin, caps=(kin, kin))


def plate(outline, z0, z1, k, edge=None, bev=.01):
    """An outline (x, y) given thickness, front edge chamfered."""
    n = len(outline)
    area = sum(outline[i - 1][0] * outline[i][1] - outline[i][0] * outline[i - 1][1] for i in range(n))
    o = [V((x, y)) for x, y in (outline if area > 0 else outline[::-1])]
    ins = []
    for i, p in enumerate(o):
        u, v = (p - o[i - 1]).normalized(), (o[(i + 1) % n] - p).normalized()
        a, b = V((-u.y, u.x)), V((-v.y, v.x))
        ins.append(p + (a + b) * (bev / max(.3, 1 + a.dot(b))))
    rows = [[V((*p, z)) for p in q] for q, z in [(o, z0), (o, z1 - bev), (ins, z1)]]
    fs = []
    for j in (0, 1):
        fs += [((edge or k), [rows[j][i - 1], rows[j][i], rows[j + 1][i], rows[j + 1][i - 1]]) for i in range(n)]
    for row, up in [(rows[2], True), (rows[0], False)]:
        for t in tessellate_polygon([[V((p.x, p.y, 0)) for p in row]]):
            a, b, c = (row[i] for i in t)
            ccw = (b - a).cross(c - a).z > 0
            fs.append((k, [a, b, c] if ccw == up else [a, c, b], row))
    emit(fs)


def block(w, h, d, k, edge=None, bev=.012):
    """Box centred on the local origin, chamfered top and bottom."""
    lay = lambda y, q: [(sx * (w / 2 - q), y, sz * (d / 2 - q)) for sx, sz in [(-1, 1), (1, 1), (1, -1), (-1, -1)]]
    if not bev:
        loft([lay(-h / 2, 0), lay(h / 2, 0)], k)
    else:
        loft([lay(-h / 2, bev), lay(-h / 2 + bev, 0), lay(h / 2 - bev, 0), lay(h / 2, bev)],
             lambda j, i: k if j == 1 else (edge or k), caps=(k, k))


def gem(w, h, d, k, star=0, low=None, flat=False):
    """Kite (or four-point star) in local XY with a raised centre front and back."""
    n = 8 if star else 4
    ps = [V((cos(a) * w, sin(a) * (h if sin(a) > 0 else (low or h)), 0)) * (star if star and i % 2 else 1)
          for i in range(n) for a in [tau * i / n]]
    if flat:
        return decal([(key(k, 1, i), [ps[i - 1], ps[i], Z * d]) for i in range(n)])
    emit([(key(k, s, i), [ps[i - 1], ps[i], Z * d * (1 if s else -1)][::1 if s else -1]) for i in range(n) for s in (0, 1)])


def decal(faces):
    """Flat marks on the local XY plane, seen from +Z only."""
    batch.extend((k, [XF[-1] @ V(p) for p in ps], None) for k, ps in faces)


def moon(r, a0, a1, w, k, n=7):
    q = [(V((cos(a), sin(a), 0)), w * max(.03, sin(pi * i / n)) ** .75) for i in range(n + 1) for a in [radians(a0 + (a1 - a0) * i / n)]]
    decal([(k, [u * r, v * r, v * (r - wv), u * (r - wu)]) for (u, wu), (v, wv) in zip(q, q[1:])])


def shard(a, b, r, ks, n=5, waist=.62, turn=0, lean=.35):
    """Crystal from a to b. ks: inks from root to tip (per-row), or a callable."""
    a, b = V(a), V(b)
    d = (b - a).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    L = (b - a).length
    tip = u * r * lean
    off = lambda q, t: [a + d * (L * t) + (u * cos(p) + w * sin(p)) * q * (1 + .16 * (-1) ** i)
                        for i in range(n) for p in [tau * i / n + turn]]
    k = ks if callable(ks) else (lambda j, i: ks[min(len(ks) - 1, j + (i % 2 if j else 0))])
    loft([off(r * .72, 0), off(r, waist * .45), off(r * .86, waist), [b + tip * .3] * n], k)


GLYPHS = [[(0, -1, 0, 1), (0, .9, .5, .4), (0, .1, .5, -.4)], [(-.45, -1, -.45, 1), (-.45, .3, .45, .9), (.45, .9, .45, -.6)],
          [(-.5, -.8, 0, .9), (0, .9, .5, -.8), (-.25, -.1, .25, -.1)], [(-.5, .8, .5, .8), (0, .8, 0, -1), (-.45, -.2, .45, -.6)],
          [(-.5, 0, 0, .9), (0, .9, .5, 0), (.5, 0, 0, -.9), (0, -.9, -.5, 0)], [(-.4, 1, .4, .2), (.4, .2, -.4, -.2), (-.4, -.2, .4, -1)]]


def glyph(i, s, k, w=.16, th=.006):
    """Rune strokes lying on the local XY plane."""
    for x0, y0, x1, y1 in GLYPHS[i % len(GLYPHS)]:
        a, b = V((x0, y0, 0)) * s, V((x1, y1, 0)) * s
        d = (b - a).normalized() * w * s
        q = V((-d.y, d.x, 0)) * .5
        decal([(k, [p + Z * th for p in (a - d * .3 + q, a - d * .3 - q, b + d * .3 - q, b + d * .3 + q)])])


def grip(c, out, k, r=.028, n=4, size=1):
    """A fist around a local vertical shaft at c; `out` points from shaft to wrist."""
    c, o = V(c), V(out).normalized()
    s = Y.cross(o)
    with facing(c + o * .045 * size, o):
        block(.075 * size, .105 * size, .05 * size, k, bev=.012)
    for i in range(n):
        y = Y * (.026 * (i - (n - 1) / 2)) * size
        arc = [c + y + (o * cos(a) + s * sin(a)) * (r + .012) for a in [.9, 1.9, 2.9, 3.9]]
        tube(arc, .014 * size, k, 4)
    tube([c + o * .05 - s * .035 * size + Y * .03, c - s * (r + .012) + Y * .055, c - o * (r + .01) + Y * .05], (.017 * size, .010 * size), k, 4)


def hand(c, fwd, palm, size, k, curl=.5, spread=.25, count=4, tip=None, r=.013, thumb=True):
    """Open claw: fingers run along fwd and curl towards palm."""
    c, f = V(c), V(fwd).normalized()
    n = (V(palm) - f * V(palm).dot(f)).normalized()
    s = f.cross(n)
    tube([c - f * .02 * size, c + f * .05 * size, c + f * .09 * size], [.026 * size, .044 * size, .040 * size], k, 6, flat=.6, ref=s)
    for i in range(count):
        t = i - (count - 1) / 2
        L = size * (.17 - .014 * t * t)
        d = (f + s * t * spread).normalized()
        a = c + f * .08 * size + s * t * .024 * size
        b = a + d * L * .45 - n * L * .08
        e = b + (d * (1 - curl * .5) + n * curl * .7).normalized() * L * .38
        g = e + (d * (1 - curl) + n * curl * 1.2).normalized() * L * .36
        tube([a, b, e, g], [r * size, r * size * 1.02, r * size * .8, r * .1 * size], (lambda j, i: tip if tip and j == 2 else k), 4)
    if thumb:
        a = c + s * .035 * size + f * .02 * size
        b = a + (s + f * .6 + n * .5).normalized() * .07 * size
        tube([a, b, b + (f + n * (.3 + curl)).normalized() * .07 * size], [r * 1.2 * size, r * size, r * .1 * size], k, 4)


# ---------------------------------------------------------------- finish

def finish(target, axis):
    """Ground the figure and scale it exactly to the brief's height (or length)."""
    pts = [p for _, faces in parts.values() for _, ps, _ in faces for p in ps]
    lo, hi = (V([f(p[i] for p in pts) for i in range(3)]) for f in (min, max))
    s = target / (hi - lo)[axis]
    shift = V((0, lo.y, (lo.z + hi.z) / 2 if axis == 2 else 0))
    print('  raw size', [round(v, 3) for v in hi - lo], 'scale', round(s, 3))
    objs = []
    for name, (pivot, faces) in parts.items():
        pivot = (pivot - shift) * s
        verts, polys, uvs, ids, used, weld = [], [], [], [], [], {}
        flat = []
        for k, ps, fit in faces:
            if len(ps) == 4:
                a, b = (ps[1] - ps[0]).cross(ps[2] - ps[0]), (ps[2] - ps[0]).cross(ps[3] - ps[0])
                if a.dot(b) < .5 * a.length * b.length:
                    flat += [(k, ps[:3], fit or ps), (k, [ps[0], ps[2], ps[3]], fit or ps)]
                    continue
            flat.append((k, ps, fit))
        for k, ps, fit in flat:
            ps = [(p - shift) * s - pivot for p in ps]
            m = k if k in GLOW else 'atlas'
            if m not in used:
                used.append(m)
            nrm = V((0, 0, 0))
            for a, b in zip(ps, ps[1:] + ps[:1]):
                nrm += a.cross(b)
            if nrm.length < 1e-8:
                continue
            nrm.normalize()
            idx = []
            for p in ps:
                q = tuple(round(v, 5) for v in p)
                if q not in weld:
                    weld[q] = len(verts)
                    verts.append(bc(q))
                if weld[q] not in idx:
                    idx.append(weld[q])
            if len(idx) != len(ps):
                if len(idx) < 3:
                    continue
                ps = [V((verts[i].x, verts[i].z, -verts[i].y)) for i in idx]
            polys.append(idx)
            ids.append(used.index(m))
            ref = [(p - shift) * s - pivot for p in fit] if fit else ps
            ax = max((ref[i] - ref[i - 1] for i in range(len(ref))), key=lambda e: e.length_squared) if not fit else (Y if abs(nrm.y) < .8 else Z)
            ax = (ax - nrm * ax.dot(nrm)).normalized()
            if ax.y < 0:
                ax = -ax
            pp = nrm.cross(ax)
            us, vs = [p.dot(pp) for p in ref], [p.dot(ax) for p in ref]
            c = slots.get(k, 0)
            f = lambda v, r: min(1, max(0, (v - min(r)) / max(1e-7, max(r) - min(r))))
            for p in ps:
                uvs += [(c % 4 * 128 + 3 + 122 * f(p.dot(pp), us)) / 512, (c // 4 * 128 + 3 + 122 * f(p.dot(ax), vs)) / 512]
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], polys)
        for m in used:
            me.materials.append(mats[m])
        assert len(me.polygons) == len(ids)
        me.polygons.foreach_set('material_index', ids)
        me.uv_layers.new(name='Pigment').data.foreach_set('uv', uvs)
        me.update()
        o = bpy.data.objects.new(name, me)
        o.location = bc(pivot)
        bpy.context.collection.objects.link(o)
        objs.append(o)
    parts.clear()
    return objs


def export(name, target, axis=1):
    objs, tris = finish(target, axis), {}
    for o in objs:
        o.data.calc_loop_triangles()
        tris[o.name] = len(o.data.loop_triangles)
    total = counts[name] = sum(tris.values())
    print(f'BUILT {name} {total} tris', tris, flush=True)
    if not BUDGET[0] <= total <= BUDGET[1]:
        over.append((name, total))
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT / (name + '.glb')), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_image_format='JPEG', export_image_quality=88)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


# ---------------------------------------------------------------- 1. Oracle Vault Inquisitor

def bell(a, b, r0, r1, drop, k, lip, lining, n=12):
    """A hanging bell sleeve from a to b."""
    a, b = V(a), V(b)
    d = (b - a).normalized()
    side = d.cross(Y).normalized()
    up = side.cross(d)
    rows = []
    for t, q in [(0, 1), (.45, 1), (.88, 1), (1, 1.03), (1, .84), (.7, .5)]:
        r = (r0 + (r1 - r0) * t) * q
        row = []
        for i in range(n):
            p = tau * i / n
            v = sin(p)
            row.append(a + d * ((b - a).length * t) + side * cos(p) * r * .8 + up * v * r + (Y * v * drop * t ** 1.6 * q if v < 0 else Y * 0))
        rows.append(row)
    loft(rows, lambda j, i: [k, k, lip, lip, lining][j])


def inquisitor():
    palette('inquisitor', dict(
        crim=('cloth', 'a5162b'), crimL=('cloth', 'd2293a'), wine=('cloth', '5b0f24'), ink=('cloth', '231426'),
        gold=('metal', 'f0b24a'), brass=('metal', 'a8692c'), iron=('metal', '4a4a63'), ironD=('metal', '2a2840'),
        steel=('metal', 'a9b3cb'), wood=('bark', '3b2130'), void=('cloth', '0d0a14'), ivory=('cloth', 'e9d2a4')))
    part('Robe')
    lathe([(0, .43, 0, 0, .07), (.045, .44, 0, 0, .07), (.28, .37, 0, 0, .075), (.62, .27, 0, 0, .06), (.95, .185, 0, 0, .03), (1.05, .17)],
          lambda j, i: 'brass' if j == 0 else ('ink' if i % 3 else 'wine'), 30, 1, .9, folds=10)
    # Overskirt: open at the front, dagged gold hem, two slim gold borders.
    us = [0, .022] + [.022 + .956 * i / 20 for i in range(1, 20)] + [.978, 1]
    vs = [(1.05, .178, 0), (.86, .235, .02), (.56, .335, .045), (.26, .435, .06), (.13, .475, .065), (.085, .487, .065)]
    P = []
    for j, (y, r, f) in enumerate(vs):
        row = []
        for u in us:
            a = radians(24 + 312 * u)
            dag = abs(((u * 9) % 1) - .5) * 2
            dy = -.075 * (1 - dag) if j > 3 else 0
            train = .10 * max(0, -cos(a)) * (1 - y) ** 2
            row.append(polar(a, y + dy, r * (1 + f * cos(9 * tau * u)) + train, 1, .93))
        P.append(row)
    sheet(P, lambda j, i: 'gold' if j == 4 or i in (0, len(us) - 2) else 'crimL' if (i // 1) % 3 == 1 else 'crim', .016, back='wine', rim='gold', c=(0, .6, 0))
    # Tabard with the vault's crescent seal.
    ts = [(1.03, .075, .215), (.8, .082, .285), (.5, .092, .375), (.24, .10, .455), (.17, .10, .47)]
    P = [[V((w * u, y - (.075 * (1 - abs(u)) if j > 2 else 0), z - .025 * u * u)) for u in (-1, -.8, 0, .8, 1)] for j, (y, w, z) in enumerate(ts)]
    sheet(P, lambda j, i: 'gold' if j == 3 or i in (0, 3) else 'ink', .012, rim='gold', c=(0, .6, 0))
    slope = V((0, .28, 1))
    with facing((0, .665, .339), slope):
        with at(0, 0, .010):
            moon(.062, 150, 390, .03, 'gold', 9)
        with at(0, .012, .009):
            gem(.022, .034, .012, 'ivory', .4, flat=True)
    for y, z, s in [(.50, .390, .030), (.40, .420, .024), (.31, .448, .018)]:
        with facing((0, y, z), slope):
            gem(s * .7, s * 1.3, .014, 'gold', flat=True)
    # Belt, buckle, vault keys.
    lathe([(.985, .19), (1.0, .2), (1.055, .197), (1.07, .186)], lambda j, i: 'ironD' if j == 1 else 'gold', 16, 1, .93)
    with at(0, 1.03, .2):
        crescent(.062, 200, 520, .03, .014, 'gold', 'brass', 12)
        gem(.022, .03, .02, 'gold*')
    with at(.215, .93, .11, ry=60):
        ring(.055, .012, .012, 'steel', 12)
        for q, a in enumerate((-22, 3, 27)):
            with at(0, -.05, .012 * (q - 1), rz=a):
                tube([(0, 0, 0), (0, -.17 - .02 * q, 0)], .009, ['gold', 'steel', 'brass'][q], 5)
                with at(.022, -.15 - .02 * q):
                    block(.04, .03, .009, ['gold', 'steel', 'brass'][q], bev=0)
    # Bodice under the mantle.
    lathe([(1.04, .17), (1.2, .195), (1.38, .235), (1.5, .17), (1.56, .09)], lambda j, i: 'iron' if i % 2 else 'ironD', 14, 1.05, .76)
    for s in (-1, 1):
        for q in range(3):
            tube([(0, 1.11 + q * .085, .165 + q * .01), (s * .10, 1.16 + q * .085, .135 + .01 * q), (s * .19, 1.24 + q * .085, .04)], .010, 'gold', 4)

    part('Mantle', (0, 1.5, 0))
    for tier, (y0, w, d, drop) in enumerate([(1.50, .43, .30, .17), (1.615, .325, .250, .075)]):
        n = 24
        rows = []
        for q, dy, lip in [(.30, .035, 0), (.62, .02, 0), (.92, -.05, 1), (1, -.075, 1), (.96, -.085, 1), (.3, -.02, 0)]:
            row = []
            for i in range(n):
                a = tau * i / n
                dag = 1 - abs((i % 4) - 2) / 2
                lift = .055 * abs(sin(a)) ** 6 * q
                row.append(V((sin(a) * w * q, y0 + dy - (drop * (.35 + dag * .65) * lip) + lift - .02 * lip * abs(cos(a)), cos(a) * d * q)))
            rows.append(row)
        loft(rows, lambda j, i: 'gold' if j in (2, 3) else 'wine' if j > 3 else ['crim', 'crimL'][tier] if i % 4 in (1, 2) else ['wine', 'crim'][tier])
    for s in (-1, 1):
        with at(s * .345, 1.60, 0, ry=s * 90, rz=0):
            with at(0, .045, 0, rx=12):
                crescent(.125, 190, 350, .055, .02, 'gold', 'iron', 10)
        spike((s * .33, 1.52, 0), (s * .47, 1.80, -.02), .036, 'iron', 5, (s * .035, -.02, 0))
        spike((s * .27, 1.55, -.06), (s * .37, 1.79, -.09), .026, 'gold', 5, (s * .025, -.02, 0))
    # Fan collar rising behind the head.
    P = []
    for j, (r, y) in enumerate([(.115, 1.55), (.17, 1.68), (.225, 1.80), (.243, 1.835)]):
        row = []
        for i in range(13):
            a = radians(75 + 210 * i / 12)
            pt = 1 - abs(i % 4 - 2) / 2
            row.append(polar(a, y + (.085 * pt + .05 * max(0, -cos(a))) * (j / 3) ** 2, r + (.02 * pt if j > 1 else 0), 1.08, .9))
        P.append(row)
    sheet(P, lambda j, i: 'gold' if j == 2 else 'wine', .014, back=lambda j, i: 'gold' if j == 2 or i % 4 == 0 else 'crimL', rim='gold', c=(0, 1.7, 0))

    part('Head', (0, 1.56, 0))
    lathe([(1.52, .10), (1.60, .125, 0, -.01), (1.74, .142, 0, -.015), (1.85, .118, 0, -.025), (1.925, .06, 0, -.05), (1.95, 0, 0, -.075)],
          lambda j, i: 'crim' if i % 2 else 'wine', 14, .95, 1.02)
    mask = [(1.435, .004, .135), (1.50, .040, .158), (1.58, .072, .160), (1.68, .092, .155), (1.77, .092, .146), (1.84, .062, .128), (1.90, .004, .10)]
    P = [[V((w * u, y, z - .055 * abs(u) ** 1.7 + (.030 if u == 0 else 0))) for u in (-1, -.5, 0, .5, 1)] for y, w, z in mask]
    sheet(P, lambda j, i: 'steel' if (i in (1, 2) and j > 2) else 'iron' if i in (1, 2) or j > 3 else 'ironD', .022, back='void', c=(0, 1.68, 0))
    for s in (-1, 1):
        tube([V((s * w, y, z - .050)) for y, w, z in mask], .0095, 'gold', 4)
        # Slanted glowing slits under a heavy brow.
        tube([(s * .024, 1.676, .184), (s * .050, 1.690, .172), (s * .084, 1.716, .138)], (.010, .0105, .002), 'gold*', 5)
        tube([(s * .004, 1.708, .200), (s * .046, 1.727, .184), (s * .098, 1.765, .130)], (.014, .014, .006), 'gold', 5)
        for q in range(3):
            x = .013 + .017 * q
            tube([(s * x, 1.625 + .006 * q, .186 - .010 * q), (s * x * .92, 1.52 + .020 * q, .180 - .010 * q)], (.0052, .002), 'void', 4)
    with at(0, 1.955, .105, s=(1, 1.12, 1)):
        crescent(.170, 125, 415, .078, .024, 'steel', 'iron', 18, .8)
        crescent(.112, 170, 370, .018, .030, 'gold', 'gold', 8)
    tube([(0, 1.80, .155), (0, 1.90, .125), (0, 2.06, .10)], (.020, .015, 0), 'gold', 4)
    with at(0, 1.845, .155):
        gem(.020, .036, .018, 'gold*')

    part('ArmR', (-.26, 1.46, 0))
    sh, el, wr = V((-.25, 1.45, 0)), V((-.40, 1.17, .03)), V((-.515, 1.145, .18))
    tube([sh, el], (.085, .075), 'crim', 9)
    bell(sh.lerp(el, .55), wr.lerp(el, .22), .085, .125, .20, 'crim', 'gold', 'ink')
    tube([el, wr, wr.lerp(V((-.53, 1.14, .24)), .4)], (.050, .042, .036), 'ironD', 7)
    tube([wr.lerp(el, .30), wr.lerp(el, .04)], (.055, .050), 'gold', 7)
    grip((-.53, 1.14, .245), wr - V((-.53, 1.14, .245)), 'iron', .024)

    part('Glaive', (-.53, 1.14, .245))
    with at(-.53, 0, .245):
        tube([(0, .10, 0), (0, 1.62, 0)], .019, 'wood', 8)
        for y, r, h in [(.13, .031, .05), (.42, .026, .022), (.98, .027, .025), (1.30, .027, .025), (1.60, .034, .07)]:
            lathe([(y - h, r * .8), (y - h * .4, r), (y + h * .4, r), (y + h, r * .8)], 'gold', 8)
        spike((0, .12, 0), (0, 0, 0), .026, 'steel', 6)
        with at(0, .12, 0):
            crescent(.075, 190, 350, .034, .012, 'steel', 'gold', 10)
        for q in range(5):
            a = q * 2.2
            tube([(cos(a) * .02, 1.03 + q * .025, sin(a) * .02), (cos(a + 2.2) * .02, 1.055 + q * .025, sin(a + 2.2) * .02)], .007, 'crim', 4)
        with at(0, 1.80, 0):
            crescent(.235, 78, 282, .098, .020, 'steel', 'iron', 16, .7)
            crescent(.165, 75, -75, .070, .018, 'steel', 'iron', 13, .7)
            crescent(.140, 100, 260, .018, .024, 'gold', 'brass', 10)
            tube([(-.15, 0, 0), (.11, 0, 0)], .015, 'gold', 5)
            tube([(0, -.19, 0), (0, .13, 0)], (.022, .015), 'gold', 6)
            gem(.042, .060, .036, 'gold*')
            with at(0, .13):
                gem(.030, .17, .013, 'steel', low=.03)
        for s, l in ((-1, .20), (1, .16)):
            tube([(s * .02, 1.60, 0), (s * .05, 1.50, .02), (s * .035, 1.60 - l, .03)], (.014, .019, .003), 'crimL', 4, flat=.4)

    part('ArmL', (.26, 1.46, 0))
    sh, el, wr = V((.25, 1.45, 0)), V((.42, 1.19, .07)), V((.475, 1.29, .27))
    tube([sh, el], (.085, .078), 'crim', 9)
    bell(sh.lerp(el, .6), wr.lerp(el, .15), .085, .125, .26, 'crim', 'gold', 'ink')
    tube([el, wr], (.05, .036), 'ironD', 7)
    tube([wr.lerp(el, .32), wr.lerp(el, .04)], (.052, .046), 'gold', 7)
    hand(wr, (.05, .75, .55), (-.1, .5, -.8), 1.05, 'iron', .35, .32, tip='gold')

    part('Sigil', (.50, 1.62, .39))
    with at(.50, 1.62, .39, ry=-8, rx=-8):
        ring(.125, .011, .011, 'gold*', 18)
        crescent(.070, 150, 390, .030, .009, 'gold*', 'gold*', 10)
        gem(.018, .030, .012, 'gold*', .4)
        for q in range(8):
            with at(rz=45 * q):
                with at(.147):
                    gem(.020 if q % 2 else .010, .007, .006, 'gold', flat=True)
    export('enemy_oracle_inquisitor_v4', 2.10)


# ---------------------------------------------------------------- 2. Grand Library Tome-Golem

def tome(w, h, t, cover, trim='brass', emblem=None, corners=True):
    """A closed book standing up, front cover to +Z, spine on -X."""
    for s in (-1, 1):
        with at(0, 0, s * (t / 2 - .011)):
            block(w, h, .022, cover, bev=0)
    with at(.008):
        block(w - .036, h - .034, t - .036, 'page', bev=0)
    tube([(-w / 2, -h / 2, 0), (-w / 2, h / 2, 0)], t / 2, cover, 8, flat=1)
    for y in ((-.33, 0, .33) if corners else (-.28, .28)):
        with at(-w / 2, y * h):
            lathe([(-.012, t / 2 + .007), (.012, t / 2 + .007)], trim, 6)
    for sx in (-1, 1) if corners else ():
        for sy in (-1, 1):
            with at(sx * (w / 2 - .028), sy * (h / 2 - .028), t / 2 + .002):
                q = .032
                plate([(sx * q, sy * q), (sx * q, -sy * q), (-sx * q, sy * q)], -.008, .008, trim, bev=.004)
    if emblem:
        with at(0, 0, t / 2 + .004):
            emblem()


def tablet(w, h, t, glyphs, k='stone', lit='violet*', chip=0):
    """An arched runestone with a sunken-looking dark face and lit runes."""
    o = [(-w / 2, -h / 2 + .02), (-w * .38, -h / 2), (w * .38, -h / 2 + chip), (w / 2, -h / 2 + .03 + chip), (w / 2, h * .28),
         (w * .36, h * .42), (0, h / 2), (-w * .36, h * .42), (-w / 2, h * .28)]
    plate(o, -t / 2, t / 2, k, 'stoneL', .016)
    plate([(x * .72, y * .76) for x, y in o], t / 2 - .004, t / 2 + .006, 'stoneD', 'brass', .005)
    m = len(glyphs)
    for q, g in enumerate(glyphs):
        col, row = (q % 2, q // 2) if m > 3 else (0, q)
        rows = (m + 1) // 2 if m > 3 else m
        with at((col - .5) * w * .34 if m > 3 else 0, h * (.25 - .52 * (row / max(1, rows - 1))) if rows > 1 else 0, t / 2 + .009):
            glyph(g, h * .085 if m > 3 else h * .10, lit, .22, .004)


def golem():
    palette('golem', dict(
        brass=('metal', 'd99a3c'), brassD=('metal', '86532a'), gold=('metal', 'ffd071'), iron=('metal', '3a3450'),
        stone=('stone', '7f7a96'), stoneL=('stone', 'a49db8'), stoneD=('stone', '2f2a45'), wine=('cloth', '8c1f3c'),
        blue=('cloth', '28408f'), plum=('cloth', '52296f'), page=('page', 'efdcae'), ribbon=('cloth', 'c62a44'), leaf=('cloth', 'f1e2bb')))
    part('RuneRing')
    for q in range(10):
        a0, a1 = q * 36 + 2.2, q * 36 + 33.8
        r0, r1, h = .43 + rng.uniform(-.012, .012), .665 + rng.uniform(-.02, .02), .115 + rng.uniform(-.018, .018)
        t = [radians(a0 + (a1 - a0) * i / 3) for i in range(4)]
        with at(rx=-90):
            plate([(r1 * cos(a), r1 * sin(a)) for a in t] + [(r0 * cos(a), r0 * sin(a)) for a in t[::-1]], 0, h, 'stone', 'stoneL' if q % 2 else 'stoneD', .018)
        a = radians((a0 + a1) / 2)
        with facing((cos(a) * .55, h + .003, -sin(a) * .55), Y, (-cos(a), 0, sin(a))):
            glyph(q, .062, 'violet*', .20, .005)
    with at(0, .045, 0, rx=-90):
        ring(.405, .03, .05, 'brass', 20)
        ring(.375, .016, .03, 'violet*', 20)

    part('Spindle', (0, .6, 0))
    lathe([(.27, 0), (.36, .035), (.40, .055), (.425, .035)], 'brass', 8)
    lathe([(.44, .055), (.48, .105), (.56, .125), (.59, .095)], lambda j, i: 'stoneD' if i % 2 else 'stone', 10)
    lathe([(.60, .10), (.615, .155), (.65, .160), (.67, .12)], lambda j, i: 'gold' if j == 1 else 'brassD', 14)
    lathe([(.68, .11), (.74, .185), (.83, .215), (.865, .17)], lambda j, i: 'stone' if i % 2 else 'stoneL', 12)
    lathe([(.86, .175), (.875, .235), (.905, .235), (.92, .15), (.90, .10)], lambda j, i: 'gold' if j == 1 else 'brass', 16)
    for q in range(6):
        a = tau * q / 6
        with facing(polar(a, .785, .203), polar(a, .1, .3)):
            glyph(q, .034, 'violet*', .24, .012)
    for q in range(5):
        a = q * 2.5
        p = polar(a, .13 + .055 * q, .20 - .024 * q)
        shard(p, p + V((.01, .085, 0)), .015, ['violetD*', 'violet*', 'violet*'], 4)

    core = V((0, 1.17, .02))
    part('Core', core)
    with at(*core):
        lathe([(-.17, 0), (-.05, .105), (.05, .105), (.19, 0)], lambda j, i: 'violetH*' if (i + j) % 3 == 0 else 'violet*', 8)
        for q in range(9):
            a, b = q * 2.4, (-.75, .1, .8)[q % 3]
            d = V((sin(a) * cos(b), sin(b), cos(a) * cos(b)))
            shard(d * .115, d * (.185 + .03 * (q % 2)), .026, ['violetD*', 'violet*', 'violet*'], 4)

    def hoop(r, w, h, ticks, beads=0):
        ring(r, w, h, 'brass', 24, inner='gold')
        for q in range(ticks):
            with at(rz=360 * q / ticks):
                with at(r, 0, 0):
                    block(w * (1.5 if q % 3 == 0 else .7), .010, h * 1.45, 'gold' if q % 3 == 0 else 'brassD', bev=0)
        for q in range(beads):
            with at(rz=360 * q / beads + 40):
                ball(.032, 'gold', 6, 3, c=(r, 0, 0))
    part('AstrolabeOuter', core)
    with at(*core, rx=-14, ry=16):
        hoop(.345, .034, .030, 12, 2)
    part('AstrolabeMid', core)
    with at(*core, rx=68, ry=-14):
        hoop(.300, .030, .026, 12, 2)
    part('AstrolabeInner', core)
    with at(*core, ry=68, rx=22):
        hoop(.252, .024, .022, 6, 1)

    part('Head', (0, 1.56, .02))
    lathe([(1.505, .05), (1.52, .10), (1.545, .10), (1.56, .05)], 'gold', 12)

    def face_plate():
        for s in (-1, 1):
            with at(s * .063, .035, .004, rz=s * 14):
                plate([(-.052, -.019), (.048, -.021), (.052, .021), (-.046, .012)], -.004, .006, 'iron', bev=.003)
                gem(.043, .013, .015, 'violetH*')
            tube([(s * .010, .050, .010), (s * .065, .073, .014), (s * .130, .110, .004)], (.012, .013, .005), 'gold', 5)
        gem(.024, .062, .024, 'gold', low=.07)
        for q in range(5):
            with at((q - 2) * .033, -.095 + .005 * abs(q - 2), .003):
                block(.019, .052 - .008 * abs(q - 2), .016, 'brass' if q % 2 else 'gold', bev=.004)
        with at(0, .128, .002):
            crescent(.036, 200, 340, .016, .008, 'gold', 'gold', 8)
    with at(0, 1.755, .03, rx=6):
        tome(.315, .375, .125, 'wine', 'brass', face_plate)
        tube([(.05, -.18, .02), (.07, -.27, .06), (.055, -.35, .055)], (.018, .018, .012), 'ribbon', 4, flat=.25)
        with at(0, .20, -.01):
            ring(.150, .020, .022, 'gold', 16, radians(8), radians(172))
            for q in range(7):
                a = radians(18 + 24 * q)
                spike((cos(a) * .15, sin(a) * .15, 0), (cos(a) * (.20 if q % 2 else .225), sin(a) * (.20 if q % 2 else .225), 0), .014, 'brass', 4)
            shard((0, .025, 0), (0, .12, 0), .024, ['violetD*', 'violet*', 'violetH*'], 5)

    for s, name in ((1, 'ArmL'), (-1, 'ArmR')):
        part(name, (s * .43, 1.44, 0))

        def seal():
            with at(z=.012):
                moon(.075, 150, 390, .034, 'gold', 8)
                gem(.026, .038, .012, 'violet*', .45, flat=True)
        with at(s * .475, 1.49, .02, rz=-s * 20, ry=s * 20):
            with at(rx=-38):
                tome(.33, .37, .115, 'blue' if s > 0 else 'plum', 'brass', seal)
        with at(s * .42, 1.60, -.10, rz=-s * 12, ry=s * 60):
            with at(rx=-86):
                tome(.20, .24, .06, 'plum' if s > 0 else 'blue', 'brassD', corners=False)
        ball(.050, 'gold', 8, 5, c=(s * .50, 1.335, .02))
        tube([(s * .28, 1.40, -.02), (s * .40, 1.38, 0), (s * .50, 1.335, .02)], .020, 'brassD', 6)
        tube([(s * .50, 1.33, .02), (s * .56, 1.23, .06)], (.030, .016), 'brass', 6)
        raise_ = .17 if s < 0 else 0
        with at(s * .60, .985 + raise_, .13 + raise_ * .6, rz=s * 9, ry=s * 16, rx=-raise_ * 110):
            tablet(.265, .44, .085, [0, 1, 2, 3, 4, 5] if s > 0 else [4, 2, 5, 0, 3, 1], chip=.03 if s < 0 else 0)
            for y in (-.215, .185):
                with at(0, y + .02, 0):
                    block(.285, .026, .105, 'brass', bev=0)
            for q in range(3):
                with at((q - 1) * .092, -.33 - .02 * (q == 1), .02, rz=(q - 1) * 12):
                    lathe([(-.105, 0, 0, .05), (-.03, .034, 0, .015), (.05, .042), (.07, .025)], 'stoneL' if q == 1 else 'stone', 5)
                    with at(0, .012, .042):
                        gem(.012, .022, .012, 'violet*')

    part('OrbitTablets', core)
    for a, y, w, h, g, t in [(205, 1.66, .16, .25, [3, 0], 10), (152, 1.72, .15, .23, [1, 5], -12), (232, 1.10, .15, .22, [2], 16), (134, 1.06, .16, .24, [4], -14)]:
        p = polar(radians(a), y, .50, 1.08)
        with facing(p, V((p.x * .6, 0, .9)), V((radians(t), 1, 0))):
            tablet(w, h, .05, g)
    part('LoosePages', core)
    for q in range(6):
        a = 1.0 + q * 1.13
        with at(*polar(a, .74 + .17 * q, .57), ry=q * 77, rx=30 * sin(q * 2), rz=20 * cos(q * 3)):
            sheet([[V((x * .06, y * .08, .018 * sin(x * 2 + y * 2))) for x in (-1, 0, 1)] for y in (-1, 1)], 'page', .004)
    export('enemy_library_sentinel_v4', 2.05)


# ---------------------------------------------------------------- 3. Briarwood Root-Walker

def strands(anchors, k, r=.022, lo=.12, hi=.3, sway=.03, n=3, seg=2):
    """Hanging moss: one tapered thread under each anchor."""
    for p in anchors:
        p, L = V(p), rng.uniform(lo, hi)
        q = [p - Y * L * t + V((rng.uniform(-1, 1), 0, rng.uniform(-1, 1))) * sway * t for t in [i / seg for i in range(seg + 1)]]
        tube(q, [r * .45] + [r * 1.15] * (seg - 1) + [0], rng.choice(k), n, turn=rng.random() * 6)


def tuft(r, c=(0, 0, 0), out=Y):
    """A ragged moss cushion, domed along `out`."""
    with facing(c, out, X if abs(V(out).normalized().y) > .8 else Y):
        rows = []
        for z, q in [(-.35, 0), (-.05, 1), (.30, .62), (.42, 0)]:
            rows.append([V((cos(a) * r * q * w, sin(a) * r * q * w * 1.25 - (.25 * r * q if sin(a) < 0 else 0), z * r)) for a in [tau * i / 6 + .3 for i in range(6)] for w in [rng.uniform(.75, 1.2)]])
        loft(rows, lambda j, i: ('moss', 'mossD', 'mossL')[(i * 2 + j) % 3])


def along(path, t):
    t = min(max(t, 0), 1) * (len(path) - 1)
    i = min(int(t), len(path) - 2)
    return path[i].lerp(path[i + 1], t - i)


def bough(pts, r0, k, tines=(), seg=8, n=6, thorns=0, tk='thorn', r1=.004):
    """A tapering limb with side branches: (position, offset, radius)."""
    c = curve(pts, seg)
    tube(c, [r0 * (1 - t) ** .8 + r1 for t in [i / seg for i in range(seg + 1)]], k, n, lump=.10)
    for t, off, r in tines:
        a = along(c, t)
        off = V(off)
        tube(curve([a, a + off * .5 + Y * -.018, a + off], 3), (r * 1.1, .003), k, 3, lump=.08)
        if thorns:
            m = a + off * .55
            spike(m, m + V((rng.uniform(-1, 1), rng.uniform(.1, 1), rng.uniform(-1, 1))).normalized() * .05, .009, tk, 3)
    for q in range(thorns):
        a = along(c, .12 + .8 * q / max(1, thorns))
        d = V((rng.uniform(-1, 1), rng.uniform(-.3, 1), rng.uniform(-1, 1))).normalized()
        spike(a, a + d * (r0 * .8 + .045), .012, tk, 3)
    return c


def treant():
    palette('treant', dict(
        bark=('bark', '5a3d3a'), barkD=('bark', '38262f'), barkL=('bark', '80594a'), heart=('bark', 'a8714a'), void=('bark', '120a10'),
        moss=('moss', '5d7f36'), mossD=('moss', '35552f'), mossL=('moss', '8fae48'), thorn=('bone', 'b08a68'), bramble=('bark', '4e2a36'),
        leaf=('moss', 'a8442c'), cap=('bone', 'c9502f'), stem=('bone', 'e6cfa6')))
    part('Trunk', (0, .6, 0))
    prof = [(.42, .22, -.02), (.56, .30, -.03), (.74, .260, -.03), (.96, .262, -.01), (1.18, .325, .02), (1.36, .40, .045), (1.47, .405, .06),
            (1.57, .385, .075), (1.67, .36, .085), (1.77, .325, .09), (1.88, .285, .085), (2.0, .235, .07), (2.06, .20, .06)]
    n = 24

    def trunk(a, j):
        y, r, dz = prof[j]
        r *= 1 + .075 * sin(3 * a + y * 2.3) + .06 * sin(7 * a - y * 3) + .03 * sin(11 * a + 1)
        # A true hollow where the face sits.
        q = 1 - (min(abs(a), tau - abs(a)) / .60) ** 2 - ((y - 1.66) / .235) ** 2
        r -= .19 * max(0, min(1, q * 2.2))
        if j == len(prof) - 1:
            y += .10 * abs(sin(4.5 * a))
        return polar(a, y, r, 1.08, .92) + V((0, 0, dz))

    def bark(j, i):
        a = tau * (i - .5) / n
        a = min(a, tau - a)
        y = (prof[j][0] + prof[j + 1][0]) / 2
        if (a / .56) ** 2 + ((y - 1.66) / .21) ** 2 < 1:
            return 'void'
        return ('barkD', 'bark', 'bark', 'barkL', 'bark')[(i + (j > 5)) % 5]
    loft([[trunk(tau * i / n, j) for i in range(n)] for j in range(len(prof))], bark, caps=('barkD', 'heart'))
    # Bark ribs twisting up the bole.
    for q in range(8):
        a = tau * (q + .5) / 8 + .1
        path = []
        for j in range(1, 12, 2 if q % 2 else 3):
            b = a + .10 * sin(j + q)
            y, r, dz = prof[j]
            if abs((b + pi) % tau - pi) < .78 and y > 1.38:
                break
            path.append(polar(b, y, r * 1.03, 1.08, .92) + V((0, 0, dz)))
        if len(path) > 2:
            tube(curve(path, 5), [.030, .052, .044, .012], 'barkL' if q % 3 == 0 else 'bark', 4, lump=.2)
    for q in range(9):     # splintered crown
        a = tau * q / 9 + .3
        p = polar(a, 1.99, .19) + V((0, 0, .06))
        spike(p, p + V((sin(a) * .03, rng.uniform(.12, .24), cos(a) * .03)), .045, 'heart' if q % 2 else 'bark', 4)

    part('Face', (0, 1.64, .3))
    lip = []
    for q in range(18):
        a = tau * q / 18
        w = .215 + .02 * sin(3 * a + 1)
        x, y = cos(a) * w, 1.655 + sin(a) * (.215 + .018 * sin(4 * a))
        lip.append(V((x, y, .455 - 1.05 * x * x - .30 * max(0, y - 1.6) + .02 * sin(5 * a))))
    tube(lip + lip[:1], [.044 + .013 * sin(q * 2.1) for q in range(18)] + [.044], lambda j, i: ('barkL', 'bark', 'heart')[(j // 2) % 3], 6, lump=.12)
    ball(.105, lambda j, i: ('bark', 'barkL')[(i + j) % 2], 7, 4, (1.15, .85, .75), (0, 1.812, .335))      # brow burl
    for s in (-1, 1):
        # Brow roots pressing down on the eyes.
        tube(curve([(s * .02, 1.70, .43), (s * .11, 1.755, .425), (s * .24, 1.86, .33), (s * .30, 1.97, .20)], 6), (.030, .052, .046, .012), 'bark', 6, lump=.12)
        with at(s * .088, 1.678, .385, rz=s * 20):
            gem(.060, .034, .034, 'amber*', low=.030)
            with at(0, 0, .022):
                gem(.013, .032, .020, 'ember*')
        for x, h in [(.035, .07), (.095, .085), (.150, .06)]:
            spike((s * x, 1.462 + x * .22, .405 - x * .3), (s * (x + .008), 1.462 + h + x * .22, .425 - x * .3), .022, 'stem', 3)
            spike((s * (x + .018), 1.635 - x * .1, .37 - x * .2), (s * (x + .012), 1.575 - x * .02, .40 - x * .25), .018, 'heart', 3)
        with at(s * .06, 1.535, .345, rz=s * 8):
            gem(.085, .040, .02, 'ember*')
    tube(curve([(0, 1.745, .42), (.015, 1.67, .475), (-.005, 1.60, .47)], 4), (.022, .036, .016), 'barkL', 5, lump=.1)

    part('Roots', (0, .55, 0))
    for s in (-1, 1):
        for q, (dx, dz) in enumerate([(.30, .28), (.44, .02), (.27, -.27)]):
            f = V((s * dx, 0, dz + (.05 if s > 0 else -.02)))
            c = curve([(s * .10, .72, dz * .25), (s * (.17 + .03 * q), .50, dz * .45), f + V((-s * .03, .22, -dz * .1)), f + V((s * .06, .055, dz * .25)), f + V((s * .19, .018, dz * .75))], 7)
            tube(c, [.13, .125, .105, .085, .010], ('bark', 'barkD', 'barkL')[q], 6, lump=.10)
            for w in (-1, 1):
                a = along(c, .74)
                e = f + V((s * (.13 - .07 * w * (q - 1)), .010, dz * .55 + w * .15))
                tube(curve([a, (a + e) / 2 + Y * .025, e], 3), (.05, .006), 'bark' if w > 0 else 'barkD', 4, lump=.1)
        tube(curve([(s * .22, .80, .12), (s * .29, .55, .20), (s * .20, .34, .24), (s * .31, .12, .33), (s * .40, .02, .44)], 6), (.035, .045, .035, .006), 'barkL', 4, lump=.12)

    for s, name in ((1, 'ArmL'), (-1, 'ArmR')):
        part(name, (s * .38, 1.42, .02))
        if s > 0:
            pts = [(.24, 1.42, .02), (.52, 1.45, .02), (.75, 1.17, .08), (.77, .84, .22), (.70, .60, .32)]
        else:
            pts = [(-.24, 1.42, .02), (-.54, 1.44, .06), (-.79, 1.24, .20), (-.74, 1.05, .44), (-.64, .93, .60)]
        c = curve(pts, 9)
        tube(c, [.15, .165, .125, .150, .165, .11], lambda j, i: ('bark', 'barkD', 'bark', 'barkL')[i % 4], 8, lump=.09)
        # A second root winds around the limb.
        w = []
        for i in range(10):
            t = .08 + .86 * i / 9
            d = (along(c, t + .04) - along(c, t - .04)).normalized()
            u = d.orthogonal().normalized()
            a = i * .95
            w.append(along(c, t) + (u * cos(a) + d.cross(u) * sin(a)) * .135)
        tube(w, [.038, .048, .048, .02], 'barkL', 4, lump=.1)
        for t in (.22, .34):
            p = along(c, t)
            spike(p + Y * .10, p + V((s * .10, .30, -.04)), .035, 'heart', 4, (0, .02, 0))
        end, d = c[-1], (c[-1] - c[-2]).normalized()
        side = d.cross(V((s, 0, 0))).normalized()
        for q in range(5):     # root claws
            o = side * (q - 2) * .062 + X * s * (.035 if q % 2 else -.02)
            tip = end + o * 2.1 + d * (.30 - .025 * abs(q - 2)) - V((s * .07, .05, 0))
            tube(curve([end - d * .05 + o * .6, end + o * 1.9 + d * .12 + X * s * .035, tip], 4), (.058, .048, .006), 'bark' if q % 2 else 'barkL', 4, lump=.1)
        # Moss sleeves.
        for t, r in [(.18, .15), (.55, .13), (.68, .13)]:
            p = along(c, t)
            with at(p.x + s * .02, p.y + .095, p.z, rz=-s * 28 * (t < .5), ry=rng.uniform(0, 90)):
                tuft(r * 1.05)
        strands([along(c, t) + V((0, -.02, dz)) for t in [.10 + .17 * i for i in range(5)] for dz in (-.11, .12)],
                ['moss', 'mossD', 'mossL'], .042, .16, .38, .03)

    part('BrambleCrown', (0, 1.98, .06))
    for s in (-1, 1):
        bough([(s * .12, 1.95, .05), (s * .26, 2.12, .03), (s * .47, 2.24, .06), (s * .56, 2.42, .10), (s * .50, 2.56, .16)], .058, 'bramble',
              [(.30, (s * .06, .24, .08), .026), (.48, (s * .20, .06, .08), .024), (.62, (-s * .08, .20, -.05), .022), (.78, (s * .16, .10, -.04), .018)], 8, 5, 6)
        bough([(s * .10, 1.96, -.04), (s * .22, 2.16, -.16), (s * .34, 2.38, -.24)], .040, 'barkD',
              [(.45, (s * .16, .08, -.08), .018), (.65, (-s * .10, .16, .02), .016)], 5, 4, 3)
        bough([(s * .05, 1.97, .13), (s * .10, 2.14, .22), (s * .05, 2.30, .28)], .030, 'bramble', [(.5, (s * .11, .07, .04), .013)], 4, 4, 2)
    for w in range(2):
        loop = [polar(tau * i / 12, 2.03 + .035 * sin(3 * tau * i / 12 + w * pi), .25 + .025 * cos(3 * tau * i / 12 + w * pi)) + V((0, 0, .065)) for i in range(13)]
        tube(loop, .026, 'bramble' if w else 'barkD', 3)
        for q in range(9):
            p = loop[(q * 3 + w + q // 4) % 12]
            d = V((p.x, rng.uniform(.02, .16), p.z - .065)).normalized()
            spike(p, p + d * .085, .013, 'thorn', 3)
    for q in range(12):
        s = -1 if q % 2 else 1
        p = V((s * rng.uniform(.28, .56), rng.uniform(2.14, 2.44), rng.uniform(-.06, .16)))
        with at(*p, rx=rng.uniform(-60, 60), ry=rng.uniform(0, 180), rz=rng.uniform(0, 360)):
            gem(.022, .055, .008, 'leaf')

    part('Moss', (0, 1.4, 0))
    for a, y, r in [(2.2, 1.52, .15), (-2.3, 1.50, .16), (pi, 1.62, .17), (1.35, 1.30, .11), (-1.2, 1.12, .10), (.75, .80, .10)]:
        j = min(range(len(prof)), key=lambda i: abs(prof[i][0] - y))
        p = polar(a, y, prof[j][1] * 1.0, 1.08, .92) + V((0, 0, prof[j][2]))
        tuft(r, p, polar(a, .25, 1))
        strands([p + V((rng.uniform(-.1, .1), -.03, rng.uniform(-.05, .05))) for _ in range(4)], ['moss', 'mossD'], .034, .14, .34)
    for x, y, z, r in [(.36, 1.62, .12, .055), (.42, 1.555, .16, .038), (.31, 1.68, .02, .042)]:
        with at(x, y, z, rz=-28):
            lathe([(-.06, .016), (.02, .013)], 'stem', 6)
            lathe([(.008, r), (.022, r * 1.02), (.022 + r * .55, r * .6), (.022 + r * .8, 0)], 'cap', 7)
    export('enemy_briar_treant_v4', 2.55)


# ---------------------------------------------------------------- 4. Emerald Fen Lantern-Stalker

def lantern(k='brass', d='iron'):
    """Hangs from the local origin; about .30 tall."""
    ring(.024, .008, .008, k, 8)
    with at(0, -.325, 0):
        lathe([(0, .012), (.03, .045), (.045, .078), (.06, .078)], lambda j, i: k if j else d, 6)
        lathe([(.06, .050), (.10, .062), (.18, .058), (.215, .045)], lambda j, i: 'amber*', 6)
        lathe([(.212, .088), (.225, .090), (.265, .042), (.285, .026), (.302, .010)], lambda j, i: k if j == 0 else d, 6)
        for i in range(6):
            a = tau * i / 6
            tube([polar(a, .055, .070), polar(a, .14, .078), polar(a, .218, .072)], .0065, k, 4)


def stalker():
    palette('stalker', dict(
        bark=('bark', '4c5444'), barkD=('bark', '2a352f'), barkL=('bark', '7c8262'), willow=('bark', '6b6a3c'), void=('bark', '0a1212'),
        moss=('moss', '3f7a4e'), mossD=('moss', '1f4a40'), mossL=('moss', '79a850'), teal=('moss', '2a6a64'), leaf=('moss', 'a4bf52'),
        bone=('bone', 'c9c79a'), boneD=('bone', '8f9270'), brass=('metal', 'c88a3a'), iron=('metal', '2b2f3a')))
    def twine(c, r, k='willow', turns=2.5, w=.012):
        m = 11
        path = []
        for i in range(m + 1):
            t = i / m
            d = (along(c, t + .03) - along(c, t - .03)).normalized()
            u = (X - d * d.x).normalized()
            a = tau * turns * t
            path.append(along(c, t) + (u * cos(a) + d.cross(u) * sin(a)) * (r[0] + (r[1] - r[0]) * t))
        tube(path, (w * 1.1, w * .7), k, 3)

    part('Body', (0, 1.05, -.03))
    spine = curve([(0, .98, -.06), (0, 1.16, -.11), (0, 1.36, -.13), (0, 1.54, -.06), (0, 1.66, .06)], 9)
    tube(spine, [.085, .060, .085, .125, .060], lambda j, i: ('bark', 'barkD', 'barkL')[(i + j) % 3], 8, lump=.10)
    twine(spine, (.10, .10), turns=2)
    for q in range(5):     # willow ribs
        y, w = 1.18 + q * .075, .115 + .022 * q
        for s in (-1, 1):
            tube(curve([(s * .02, y + .02, -.19 + .01 * q), (s * w, y + .02, -.12), (s * w * .95, y - .015, .0), (s * .025, y - .055, .055 + .008 * q)], 4), (.013, .017, .007), 'willow' if q % 2 else 'barkL', 4)
    ball(.055, 'fen*', 6, 4, c=(0, 1.36, -.02))
    ball(.10, lambda j, i: 'barkD' if i % 2 else 'bark', 8, 4, (1.25, .75, 1), (0, .985, -.05))

    for s, name in ((1, 'LegL'), (-1, 'LegR')):
        part(name, (s * .09, 1.0, -.05))
        fz = .10 if s > 0 else -.10
        hip, knee = V((s * .09, 1.0, -.05)), V((s * .185, .60, .17 + fz))
        heel, toe = V((s * .19, .24, -.09 + fz)), V((s * .21, .045, .02 + fz))
        c = [*curve([hip, hip.lerp(knee, .5) + V((s * .02, 0, .03)), knee], 4), *curve([knee, knee.lerp(heel, .5) - V((0, 0, .015)), heel], 3)[1:], heel.lerp(toe, .55), toe]
        tube(c, [.062, .052, .044, .040, .052, .036, .028, .030, .032, .030], lambda j, i: ('bark', 'barkD', 'barkL', 'bark')[i % 4], 7, lump=.10)
        twine(c, (.066, .040), turns=3)
        spike(knee, knee + V((s * .02, .07, .09)), .026, 'barkL', 4)
        spike(heel, heel + V((0, .03, -.11)), .022, 'barkL', 4)
        for a in (-38, -8, 24, 165):
            d = V((sin(radians(a) * s), 0, cos(radians(a))))
            L = .20 if abs(a) < 90 else .11
            tube(curve([toe, toe + d * L * .5 + Y * .028, toe + d * L - Y * .043], 4), (.026, .019, .003), 'barkD' if a % 2 else 'bark', 5)

    for s, name in ((1, 'ArmL'), (-1, 'ArmR')):
        part(name, (s * .15, 1.52, -.05))
        if s > 0:     # beckoning
            pts, f, pl = [(.13, 1.52, -.05), (.34, 1.36, -.06), (.47, 1.15, .02), (.52, 1.26, .24), (.50, 1.36, .40)], (-.05, .55, .75), (-.2, .8, -.6)
        else:         # trailing
            pts, f, pl = [(-.13, 1.52, -.05), (-.33, 1.33, -.09), (-.44, 1.05, -.10), (-.47, .80, .04), (-.46, .62, .15)], (0, -.95, .3), (.3, -.2, -1)
        c = curve(pts, 9)
        tube(c, [.055, .042, .046, .032, .026], lambda j, i: ('bark', 'barkD', 'barkL', 'bark')[i % 4], 7, lump=.10)
        twine(c, (.060, .036), turns=3.5)
        spike(c[5], c[5] + V((s * .10, .02, -.09)), .024, 'barkL', 4)
        hand(c[-1], f, pl, 1.75, 'bark', .45, .30, tip='bone', r=.0095)
        strands([along(c, .12 + .10 * i) - Y * .02 for i in range(8)], ['moss', 'mossD', 'mossL', 'teal'], .026, .16, .42, .03)

    # Mantle of bog moss: a lumpy yoke and two layers of long hanging sheets.
    part('MossCloak', (0, 1.55, -.05))
    lathe([(1.40, .22, 0, -.08), (1.47, .255, 0, -.08), (1.57, .20, 0, -.06), (1.67, .10, 0, .0), (1.69, .05, 0, .02)],
          lambda j, i: ('mossD', 'moss', 'mossL', 'teal')[(i * 3 + j) % 4], 14, 1.12, .82, folds=7)
    for layer in range(2):
        m = 21 if layer == 0 else 12
        for i in range(m):
            a = radians(48 + 264 * i / (m - 1)) + rng.uniform(-.05, .05)
            back = max(0, -cos(a))
            top = polar(a, 1.46 + .05 * layer, .235 + .02 * layer, 1.15, .85) + V((0, 0, -.08))
            L = (rng.uniform(.58, .98) + .24 * back) if layer == 0 else rng.uniform(.26, .50)
            o = polar(a, 0, 1)
            w = rng.uniform(.030, .050)
            rows = [top - Y * L * t + o * (.075 * sin(t * 2.4) + .03 * layer) + V((.02 * sin(t * 6 + i), 0, .02 * cos(t * 5 + i))) for t in (0, .34, .74, 1)]
            tube(rows, [w * .8, w * 1.12, w * .9, 0], rng.choice(['moss', 'mossD', 'teal'] if layer == 0 else ['moss', 'mossL', 'mossL', 'teal']), 4, flat=.30, ref=Y.cross(o))
    for s in (-1, 1):
        for q in range(4):
            p = V((s * (.14 + .05 * q), 1.60 - .03 * q, -.10 - .03 * q))
            spike(p, p + V((s * (.10 + .03 * q), .17 - .02 * q, -.10)), .020, 'willow', 4, (0, .03, 0))
    strands([(rng.uniform(-.13, .13), 1.02, rng.uniform(-.12, .04)) for _ in range(9)], ['mossD', 'teal', 'moss'], .024, .22, .48, .04)

    head = V((0, 1.735, .15))
    part('Head', (0, 1.66, .06))
    tube([(0, 1.62, .03), (0, 1.70, .08)], (.060, .055), 'barkD', 7)
    # Long bone mask, tipped down, bark cowl behind.
    with at(*head, rx=24):
        rows = []
        for y, w, z0, z1 in [(.135, .040, -.09, .015), (.105, .088, -.11, .055), (.035, .108, -.115, .082), (-.045, .088, -.085, .090), (-.12, .052, -.03, .098), (-.215, .036, .015, .092), (-.285, .013, .045, .076)]:
            rows.append([(0, y, z1 + .012), (w * .55, y, z1), (w, y, z1 - (z1 - z0) * .42), (w * .7, y, z0), (0, y, z0 - .01),
                         (-w * .7, y, z0), (-w, y, z1 - (z1 - z0) * .42), (-w * .55, y, z1)])
        loft(rows, lambda j, i: ('barkD' if i in (3, 4, 5, 6) else 'boneD' if (i + j) % 3 == 0 else 'bone'))
        for s in (-1, 1):
            with at(s * .056, .012, .085, ry=s * 28, rz=-s * 24):
                gem(.030, .044, .016, 'void')
                with at(0, .002, .012):
                    gem(.013, .021, .014, 'fen*')
            with at(s * .017, -.19, .102, rz=-s * 12):
                gem(.007, .030, .006, 'void')
            tube([(s * .018, .042, .105), (s * .070, .072, .082), (s * .122, .058, .02)], (.012, .017, .005), 'boneD', 5)
            for q in range(3):
                spike((s * (.030 - .005 * q), -.13 - .045 * q, .060), (s * (.036 - .005 * q), -.175 - .045 * q, .075), .009, 'bone', 3)
    strands([(rng.uniform(-.06, .06), 1.60 + rng.uniform(-.02, .02), rng.uniform(.08, .17)) for _ in range(9)], ['moss', 'mossL', 'teal'], .017, .16, .36, .02)
    strands([polar(radians(100 + 160 * i / 8), 1.80, .10) + V((0, 0, .09)) for i in range(9)], ['mossD', 'moss', 'teal'], .030, .16, .30, .03)

    part('AntlerBoughs', (0, 1.84, .1))
    tips = []
    for s in (-1, 1):
        c = bough([(s * .045, 1.83, .09), (s * .17, 1.95, .04), (s * .36, 2.02, .0), (s * .52, 2.13, .02), (s * .56, 2.27, .06)], .032, 'barkL',
                  [(.28, (s * .01, .20, .03), .017), (.46, (s * .09, .19, -.03), .016), (.66, (s * .15, .02, .06), .014), (.80, (-s * .07, .13, .03), .011)], 8, 5)
        tips += [(along(c, t), s) for t in (.34, .50, .64, .78, .92)]
        bough([(s * .05, 1.82, .02), (s * .13, 1.96, -.11), (s * .22, 2.12, -.18)], .022, 'bark', [(.6, (s * .12, .05, -.03), .010)], 5, 5)
    for p, s in tips:      # weeping willow switches
        L = rng.uniform(.18, .34)
        q = [p, p + V((s * .02, -L * .5, .01)), p + V((s * .005, -L, .02))]
        tube(q, (.006, .003), 'willow', 3)
        for i in range(2):
            r = along(q, .42 + .50 * i)
            with at(*r, rz=(28 if i % 2 else -28), ry=rng.uniform(0, 90)):
                with at(0, -.03):
                    gem(.015, .044, .005, 'leaf' if i % 2 else 'mossL')

    # The lure: one long bough reaching ahead, its lamp hung beside the face.
    part('LureBough', (-.02, 1.85, .12))
    c = bough([(-.02, 1.84, .11), (-.07, 2.05, .20), (-.19, 2.17, .38), (-.31, 2.13, .56), (-.36, 2.03, .64)], .030, 'willow',
              [(.35, (.06, .10, .03), .012), (.62, (-.03, .10, .07), .010)], 9, 6)
    hook = c[-1]
    part('LureLantern', hook)
    for q in range(4):
        with at(hook.x, hook.y - .016 - .042 * q, hook.z, ry=90 * (q % 2)):
            ring(.021, .008, .008, 'iron', 4)
    with at(hook.x, hook.y - .19, hook.z, s=1.12):
        lantern()
    export('enemy_fen_stalker_v4', 2.25)


# ---------------------------------------------------------------- 5. Moonfall Crypt-Lich

def lich():
    palette('lich', dict(
        indigo=('cloth', '29307c'), indigoL=('cloth', '4450ac'), night=('cloth', '161640'), void=('cloth', '0a0816'), plum=('cloth', '4a2470'),
        gold=('metal', 'f2bb52'), goldD=('metal', '9a6428'), bone=('bone', 'e2d8bd'), boneD=('bone', 'a79a8c'), boneL=('bone', 'f6efd8'),
        star=('metal', 'ffdf8c'), iron=('metal', '3a3856')))
    hem = [rng.uniform(0, 1) for _ in range(64)]

    def torn(i, deep):
        """Long rags between deep rips."""
        return deep * (abs(i % 4 - 2) / 2) * (.45 + .75 * hem[i % 64]) + .10 * deep * hem[(i * 7) % 64]

    part('Robe', (0, 1.0, 0))
    n = 28

    hemline = lambda i, n: 0 if i == 0 else 1 if i == n else .016 + .968 * (i - 1) / (n - 2)

    def gown(a, j, i):
        y, r, f, dz = [(1.08, .150, 0, 0), (.86, .203, .04, -.01), (.54, .295, .085, -.045), (.20, .375, .12, -.10), (.0, .41, .12, -.15)][j]
        if j > 2:
            y += torn(i, .40) * (.45 if j == 3 else 1)
        return polar(a, y, r * (1 + f * cos(8 * a + j * .35)), 1, .88) + V((0, 0, dz * (1 + .4 * -cos(a))))
    P = [[gown(radians(16 + 328 * hemline(i, n)), j, i) for i in range(n + 1)] for j in range(5)]
    sheet(P, lambda j, i: 'gold' if i in (0, n - 1) else ('indigoL', 'indigo', 'night', 'indigo')[i % 4], .013, back='void', rim='indigoL', c=(0, .6, 0))
    # Inner shroud, and soul-fire where legs should be.
    lathe([(.16, .10, 0, -.07), (.40, .20, 0, -.05, .1), (.75, .19, 0, -.02, .08), (1.05, .12)], lambda j, i: 'void' if i % 2 else 'night', 12, 1, .85, folds=6)
    for q in range(5):
        a = -.9 + q * .45
        p = polar(a, .06 + .03 * (q % 2), .20) + V((0, 0, .02))
        tube(curve([p, p + V((.03 * sin(q * 2), .13, .03)), p + V((-.02, .27 + .05 * (q % 3), .01))], 4), (.004, .036, .022, 0), 'violet*' if q % 2 == 0 else 'violetD*', 5)
    for q in range(13):      # embroidered stars
        a = radians(34 + 292 * ((q * .382) % 1))
        j = 1 + q % 3
        k = (a - radians(16)) / radians(328) * n
        p = gown(a, j - 1, int(k)).lerp(gown(a, j, int(k)), .55)
        o = polar(a, .25, 1)
        s = .040 if q % 3 == 0 else .026
        with facing(p + o * .030, o):
            if q % 4 == 1:
                moon(.036, 140, 400, .018, 'star')
            else:
                gem(s * .75, s, .010, 'star', .32, flat=True)
    # Girdle, with hanging moon charms.
    lathe([(1.03, .155), (1.045, .172), (1.095, .170), (1.11, .15)], lambda j, i: 'iron' if j == 1 else 'gold', 14, 1, .9)
    with at(0, 1.06, .165):
        gem(.05, .062, .02, 'gold', .45)
        gem(.016, .022, .034, 'violet*')
    P = [[V((w * u, y - (.10 * (1 - abs(u)) if j > 2 else 0), z)) for u in (-1, -.76, 0, .76, 1)]
         for j, (y, w, z) in enumerate([(1.03, .050, .165), (.80, .058, .215), (.52, .066, .275), (.33, .070, .305), (.28, .070, .312)])]
    sheet(P, lambda j, i: 'gold' if i in (0, 3) or j == 3 else 'plum', .010, rim='gold', c=(0, .6, 0))
    for y, z, q in [(.86, .215, 0), (.72, .246, 1), (.58, .275, 0), (.44, .300, 1)]:
        with facing((0, y, z), (0, .2, 1)):
            if q:
                with at(z=.010):
                    moon(.030, 150, 390, .015, 'star')
            else:
                gem(.022, .032, .014, 'star', .34, flat=True)

    part('Ribs', (0, 1.2, 0))
    lathe([(1.06, .105), (1.25, .115), (1.42, .13), (1.50, .10)], 'void', 10, 1, .6, caps=('void', 'void'))
    for q in range(5):
        y, w = 1.17 + q * .062, .120 + .030 * sin(q * .75 + .3)
        for s in (-1, 1):
            tube(curve([(s * .03, y + .045, -.09), (s * w, y + .035, -.03), (s * w * .92, y, .075), (s * .020, y - .012, .135)], 4), (.014, .017, .011), 'bone' if q % 2 else 'boneL', 3)
    for q in range(4):
        with at(0, 1.18 + q * .075, .140):
            block(.030, .060, .022, 'boneD', bev=0)
    ball(.050, 'violetD*', 6, 4, c=(0, 1.30, .035))
    for s in (-1, 1):
        tube(curve([(s * .015, 1.475, .125), (s * .11, 1.50, .10), (s * .24, 1.49, .01)], 4), (.016, .013), 'bone', 5)

    part('Mantle', (0, 1.5, 0))
    # Winged shoulders, open over the ribs, ending in ragged points.
    m = 18
    P = []
    for j, (r, y) in enumerate([(.10, 1.575), (.20, 1.565), (.31, 1.50), (.365, 1.41), (.39, 1.29)]):
        row = []
        for i in range(m + 1):
            a = radians(34 + 292 * hemline(i, m))
            wing = abs(sin(a)) ** 3
            row.append(polar(a, y + .050 * wing * (j in (2, 3)) - (torn(i + 3, .15) * -.8 + .05 if j == 4 else 0), r, 1.10, .74))
        P.append(row)
    sheet(P, lambda j, i: 'gold' if i in (0, m - 1) else 'indigoL' if (i // 2 + j) % 3 == 0 else 'indigo' if j < 3 else 'night', .015, back='void', rim='gold', c=(0, 1.3, 0))
    for s in (-1, 1):
        for x, h, z, r in [(.33, .23, 0, .034), (.27, .17, -.09, .026), (.29, .14, .09, .022)]:
            spike((s * x, 1.525, z), (s * (x + .11), 1.525 + h, z * 1.4), r, 'gold' if z == 0 else 'goldD', 5, (s * .035, -.025, 0))
        with facing((s * .325, 1.50, .085), (s * .7, .35, .7)):
            crescent(.052, 140, 400, .025, .010, 'gold', 'gold', 7)
            gem(.014, .020, .012, 'violet*')
    # Standing cowl behind the skull.
    P = []
    for j, (r, y) in enumerate([(.10, 1.55), (.155, 1.68), (.185, 1.81), (.175, 1.92)]):
        P.append([polar(radians(82 + 196 * i / 10), y + (.055 * (i % 2) * (j == 3) - .10 * (j / 3) * (abs(i - 5) / 5) ** 2), r + .012 * (i % 2) * (j > 1), 1.0, .86) for i in range(11)])
    sheet(P, 'indigo', .014, back='night', rim='indigoL', c=(0, 1.7, 0))
    # Tattered cape, blown wide.
    m = 16
    P = []
    for j, (y, w, z) in enumerate([(1.52, .25, -.17), (1.20, .36, -.25), (.82, .47, -.34), (.46, .57, -.43), (.14, .64, -.53)]):
        P.append([V(((2 * i / m - 1) * w, y + (torn(i + 11, .46) if j == 4 else torn(i + 11, .46) * .25 if j == 3 else 0),
                     z - .05 * cos(i * 1.57) * j / 4 + .16 * (2 * i / m - 1) ** 2)) for i in range(m + 1)])
    sheet(P, lambda j, i: 'night' if (i + j) % 3 else 'indigo', .013, back=lambda j, i: 'plum' if (i + j) % 3 else 'night', rim='indigoL', c=(0, 1, 0))

    part('Skull', (0, 1.60, .02))
    for q in range(3):
        with at(0, 1.525 + .036 * q, .0 + .008 * q):
            lathe([(-.016, .026), (0, .036), (.016, .026)], 'boneD', 6)
    with at(0, 1.755, .045, rx=8, s=1.12):
        rows = []
        for y, w, zb, zf in [(-.045, .055, -.060, .060), (-.020, .082, -.092, .086), (.020, .090, -.108, .094), (.060, .092, -.108, .098), (.098, .076, -.088, .080), (.122, .040, -.050, .045), (.130, 0, 0, 0)]:
            c, d = (zb + zf) / 2, (zf - zb) / 2
            rows.append([(sin(a) * w, y, c + cos(a) * d) for a in [tau * i / 12 for i in range(12)]])
        loft(rows, lambda j, i: 'boneL' if j > 2 else 'bone')
        # Upper jaw, brow, cheeks.
        loft([[(x * w, y, z0 + z) for x, z in [(-1, -.05), (-.8, .02), (-.35, .045), (.35, .045), (.8, .02), (1, -.05)]] for y, w, z0 in [(-.088, .040, .052), (-.050, .052, .056), (-.012, .058, .052)]], 'bone')
        for s in (-1, 1):
            tube([(s * .004, .034, .105), (s * .045, .046, .100), (s * .088, .030, .055)], (.013, .017, .010), 'boneL', 5)
            tube([(s * .040, -.028, .090), (s * .078, -.018, .060), (s * .090, .0, .005)], (.012, .014, .008), 'bone', 5)
            with at(s * .040, .008, .089, ry=s * 20, rz=s * 12):
                gem(.030, .027, .016, 'void')
                with at(0, -.001, .014):
                    gem(.014, .013, .014, 'violetH*')
            with at(s * .008, -.030, .102, rz=s * 16):
                gem(.008, .020, .006, 'void')
        for q in range(6):
            x = (q - 2.5) * .0125
            with at(x, -.097, .092 - x * x * 14):
                block(.0095, .024, .009, 'boneL', bev=0)
        # Jaw hanging open.
        with at(0, -.045, .0, rx=13):
            tube([(-.066, .030, -.010), (-.062, -.055, .012), (-.034, -.092, .078), (0, -.096, .094), (.034, -.092, .078), (.062, -.055, .012), (.066, .030, -.010)],
                 (.011, .016, .018, .021, .018, .016, .011), 'bone', 5)
            for q in range(5):
                x = (q - 2) * .013
                with at(x, -.070, .090 - x * x * 14):
                    block(.0095, .020, .008, 'boneL', bev=0)

    part('Crown', (0, 1.84, .04))
    with at(0, 1.848, .040, rx=6):
        lathe([(-.018, .112), (-.012, .120), (.020, .123), (.028, .114)], lambda j, i: 'goldD' if j == 1 and i % 2 else 'gold', 16, .96, 1.06)
        for q in range(9):
            a = radians(58 + 244 * q / 8)
            p = polar(a, .020, .118, .96, 1.06)
            spike(p, p * 1.10 + Y * (.075 if q % 2 else .050), .015, 'gold', 4)
        with at(0, .118, .118):
            crescent(.150, 132, 408, .070, .020, 'gold', 'goldD', 13, .8, 0, .70)
            with at(.026, .012, .006, rz=7):      # the snapped horn, still hanging in the air
                crescent(.150, 132, 408, .070, .018, 'gold', 'goldD', 5, .8, .755, 1)
            a = radians(132 + 276 * .725)
            for r in (.095, .125):
                with at(cos(a) * r + .012, sin(a) * r, .004, rz=20):
                    gem(.010, .016, .010, 'violet*')
            tube([(-.045, -.150, .013), (-.030, -.118, .021), (-.044, -.100, .021), (-.026, -.078, .010)], .0042, 'violet*', 4)
        with at(0, -.002, .128):
            gem(.020, .030, .018, 'violetH*')

    for s, name in ((1, 'ArmL'), (-1, 'ArmR')):
        part(name, (s * .27, 1.48, 0))
        sh = V((s * .27, 1.47, 0))
        if s > 0:
            el, wr = V((.42, 1.17, .05)), V((.255, 1.125, .30))
        else:
            el, wr = V((-.47, 1.28, .09)), V((-.60, 1.50, .27))
        tube([sh, el], (.070, .062), 'indigo', 8)
        # Ragged sleeve hanging from the forearm.
        q0, q1 = sh.lerp(el, .55), el.lerp(wr, .52)
        d = (q1 - q0).normalized()
        side = d.cross(Y).normalized()
        P = []
        for t, r, drop in [(0, .070, 0), (.85, .125, .15), (1, .140, .24)]:
            row = []
            for i in range(12):
                a = tau * i / 12
                v = sin(a)
                rag = .13 * (i % 2) * (t == 1) * (1.2 if v < 0 else .35)
                row.append(q0.lerp(q1, t) + side * cos(a) * r * .75 + side.cross(d) * v * r * .8 + (Y * v * drop if v < 0 else Y * 0) - (Y * rag if v < 0 else d * rag))
            P.append(row)
        sheet(P, lambda j, i: 'gold' if j == 1 and i % 2 else 'indigoL' if (i + j) % 4 == 0 else 'indigo', .012, back='void', rim='indigoL', c=q0.lerp(q1, .5), closed=True)
        d = (wr - el).normalized()
        u = d.cross(Y).normalized() * .017
        tube([el + u, el.lerp(wr, .5) + u * 1.4, wr + u * .8], (.016, .011, .014), 'bone', 5)
        tube([el - u, el.lerp(wr, .5) - u * 1.4, wr - u * .8], (.014, .010, .014), 'boneD', 5)
        ball(.026, 'boneD', 6, 4, c=el)
        tube([wr - d * .055, wr - d * .02], .034, 'gold', 8)
        if s > 0:
            hand(wr, (-.62, .10, .62), (.35, .90, .25), 1.30, 'bone', .80, .30, r=.0105)
        else:
            hand(wr, (-.15, .85, .45), (.4, .1, .8), 1.40, 'bone', .40, .36, r=.0100)

    orb = V((.145, 1.245, .455))
    part('Phylactery', orb)
    with at(*orb):
        ball(.088, lambda j, i: 'violetH*' if (i + j) % 5 == 0 else 'violet*', 8, 6)
        with at(rx=-72, ry=15):
            ring(.106, .014, .016, 'gold', 14)
        with at(ry=35, rz=12):
            ring(.103, .011, .013, 'goldD', 14)
        with at(0, .100):
            lathe([(-.012, .036), (0, .038), (.016, .016), (.034, .020), (.045, 0)], 'gold', 8)
            with at(0, .075):
                crescent(.032, 130, 410, .015, .007, 'gold', 'gold', 7)
        with at(0, -.100):
            lathe([(-.06, 0), (-.02, .016), (0, .034), (.012, .030)], 'gold', 8)
    part('SoulWisps', (-.62, 1.75, .36))
    for q in range(3):
        a = q * tau / 3
        c = V((-.625 + .085 * cos(a), 1.74 + .03 * q, .36 + .085 * sin(a)))
        t = V((-sin(a), .5, cos(a)))
        tube(curve([c - t * .06, c, c + t * .07 + Y * .04, c + t * .06 + Y * .11], 4), (.003, .017, .010, 0), 'violet*' if q else 'violetH*', 5)
    export('enemy_moonfall_lich_v4', 2.10)


# ---------------------------------------------------------------- 6. Cavern Amethyst Basilisk

def basilisk():
    palette('basilisk', dict(
        porph=('scale', '55345f'), porphD=('scale', '33233f'), porphL=('scale', '835083'), plate=('scale', '46406a'), belly=('scale', 'a98098'),
        amD=('scale', '4c2192'), am=('scale', '7d3fd0'), amL=('scale', 'b27cf0'), claw=('bone', 'd9c8d8'), maw=('cloth', '7a1f45'), void=('cloth', '100916')))
    ice = ['amD', 'violet*', 'cyan*']
    dusk = ['amD', 'am', 'violet*']
    line = curve([(.36, .30, -1.20), (.40, .15, -1.02), (.24, .15, -.80), (.0, .25, -.55), (-.09, .37, -.28), (-.05, .41, .02), (.03, .43, .30), (.05, .49, .52), (.02, .55, .68)], 24)
    rad = [float(v) for v in np.interp(np.linspace(0, 1, 25), [0, .12, .25, .38, .5, .62, .76, .88, 1], [.030, .062, .100, .150, .215, .245, .235, .165, .130])]

    def skin(t, a, lift=1.0):
        """Point on the body. a = 0 along the back, positive to the left."""
        j = min(max(t, 0), 1) * 24
        i = min(int(j), 23)
        p, r = along(line, t), rad[i] + (rad[i + 1] - rad[i]) * (j - i)
        d = (along(line, t + .03) - along(line, t - .03)).normalized()
        side = Y.cross(d).normalized()
        up = d.cross(side)
        o = side * sin(a) + up * cos(a) * (.86 if cos(a) > 0 else .74)
        return p + o * r * lift, (side * sin(a) + up * cos(a)).normalized(), d

    part('Body', (0, .4, 0))
    n = 14
    rows = [[skin(j / 24, tau * (i + .5 * (j % 2)) / n)[0] for i in range(n)] for j in range(25)]
    fs = []
    for j in range(24):      # staggered triangles read as scales
        a, b = rows[j], rows[j + 1]
        for i in range(n):
            q = (i + 1) % n
            tri = [[a[i], a[q], b[i]], [a[q], b[q], b[i]]] if j % 2 == 0 else [[a[i], a[q], b[q]], [a[i], b[q], b[i]]]
            low = 4 <= i <= 9
            for w, t in enumerate(tri):
                fs.append(('belly' if low else ('porph', 'porphD', 'porphL', 'porph')[(i * 3 + j + w) % 4], t))
    fs += [('porphD', rows[0][::-1]), ('porphD', rows[-1])]
    emit(fs)
    # Overlapping armour plates, raised at the trailing edge.
    for j in range(17):
        t = .17 + .80 * j / 16
        for a in ((-.42, .42, -1.12, 1.12) if j % 2 else (-.78, .78, -1.48, 1.48)):
            j_ = t * 24
            r = rad[min(24, int(j_))]
            w = .26
            p0 = skin(t + .040, a, 1.0)[0]
            l, m = skin(t, a - w, 1.01)[0], skin(t, a + w, 1.01)[0]
            mid = skin(t - .008, a, 1.0)[0] + skin(t, a)[1] * (.022 + r * .11)
            tip = skin(t - .062, a, 1.0)[0] + skin(t, a)[1] * (.014 + r * .16)
            base = skin(t, a, .90)[0]
            k = ('plate', 'porphL', 'plate', 'porph')[(j + int(a * 5)) % 4]
            emit([(k, [p0, l, mid]), (k, [p0, mid, m]), ('porphL', [mid, l, tip]), ('porphL', [mid, tip, m]),
                  ('porphD', [p0, base, l]), ('porphD', [p0, m, base]), ('porphD', [l, base, tip]), ('porphD', [m, tip, base])])

    part('CrystalSpines', (0, .6, 0))
    for q, (t, h, r) in enumerate([(.335, .19, .048), (.43, .285, .062), (.53, .385, .074), (.635, .415, .078), (.745, .345, .068), (.86, .235, .052)]):
        p, o, d = skin(t, 0, .82)
        h *= 1.24
        lean = (Y * 1.0 - d * .36).normalized()
        shard(p, p + lean * (h + .06), r, ice, 6, .60, q)
        for s, l, tw in ((-1, .60, .5), (1, .50, .2), (-1, .34, -.55), (1, .40, -.5)):
            b, o, _ = skin(t + .012 * tw, s * .42, .86)
            v = (Y * .85 + o * .75 - d * (.30 + tw * .5)).normalized()
            shard(b, b + v * (h * l * .85 + .05), r * .52, dusk if (q + tw > 2) else ice, 5, .58, q + s)
    for q in range(7):       # smaller blades run on down the tail
        t = .045 + .040 * q
        p, o, d = skin(t, 0, .7)
        shard(p, p + (o - d * .55).normalized() * (.085 + .012 * q), .020 + .002 * q, dusk if q % 2 else ice, 4)
    tail, d = line[0], (line[0] - line[2]).normalized()
    for a, b, l in [(0, 0, .21), (.62, .5, .16), (.62, 2.6, .16), (.6, 4.4, .15), (1.15, 1.5, .11), (1.15, 3.6, .11), (1.1, 5.4, .11)]:
        u = d.orthogonal().normalized()
        v = d * cos(a) + (u * cos(b) + d.cross(u) * sin(b)) * sin(a)
        shard(tail - d * .03, tail + v * l, .032 if a else .040, ice if a < 1 else dusk, 5)

    for front in (1, 0):
        for s in (-1, 1):
            hip, o, d = skin(.795 if front else .47, s * 1.45, .72)
            part(('Front' if front else 'Hind') + ('L' if s > 0 else 'R'), hip)
            step = (.07 if s > 0 else -.05) * (1 if front else -1)
            if front:
                kn, ft = hip + V((s * .235, .015, -.02 + step * .5)), hip + V((s * .235, 0, .15 + step))
            else:
                kn, ft = hip + V((s * .215, .075, .14 + step * .5)), hip + V((s * .275, 0, .02 + step))
            ft.y = .045
            c = [*curve([hip, hip.lerp(kn, .5) + Y * .045, kn], 4), *curve([kn, kn.lerp(ft, .55) + V((s * .035, 0, -.015)), ft], 3)[1:]]
            tube(c, [.120, .125, .112, .092, .080, .066, .055, .050] if front else [.140, .150, .130, .104, .084, .066, .054, .050],
                 lambda j, i: ('porph', 'porphD', 'porphL')[(i + j * 2) % 3], 8, lump=.05)
            for q in range(3):     # shoulder plates
                p = along(c, .14 + .17 * q)
                with facing(p + V((s * .055, .085 - .018 * q, 0)), (s * (.6 + .3 * q), 1, 0), (-s, .5, 0)):
                    gem(.078 - .010 * q, .085, .030, 'plate' if q % 2 else 'porphL', low=.060)
            shard(kn, kn + V((s * .10, .11, -.10)), .030, ice, 5)
            shard(kn + V((0, -.03, -.02)), kn + V((s * .12, .01, -.07)), .020, dusk, 4)
            lathe_c = ft + V((0, 0, .02))
            with at(lathe_c.x, 0, lathe_c.z):
                lathe([(0, .068), (.030, .075), (.066, .052), (.080, .02)], 'porphD', 8, 1, 1.15)
            for a in (-46, -15, 16, 48):
                v = V((sin(radians(a + s * 12)), 0, cos(radians(a + s * 12))))
                b = V((ft.x, .036, ft.z + .02)) + v * .045
                tube([b, b + v * .062 + Y * .014, b + v * .105 - Y * .006], (.029, .025, .018), 'porph', 5)
                spike(b + v * .095 - Y * .002, b + v * .175 - Y * .034, .017, 'claw', 4, (0, .013, 0))

    part('Head', (.02, .55, .66))
    neck = line[-1]
    with at(neck.x, neck.y + .012, neck.z - .02, ry=-7, rx=6, s=1.0):
        # Wedge skull: (z, half width, floor, roof)
        up = [(-.03, .115, -.060, .105), (.07, .150, -.040, .130), (.16, .150, -.030, .120), (.25, .110, -.030, .085), (.36, .078, -.034, .058), (.44, .058, -.042, .042), (.475, .030, -.040, .018)]
        loft([[(-w, lo + .01, z), (-w * .8, lo, z), (w * .8, lo, z), (w, lo + .01, z), (w * .92, lo + (hi - lo) * .55, z), (w * .45, hi, z), (-w * .45, hi, z), (-w * .92, lo + (hi - lo) * .55, z)]
              for z, w, lo, hi in up], lambda j, i: 'maw' if i in (1, 2, 3) and j > 1 else ('plate' if i in (6,) else 'porphL' if i in (5, 7) else 'porph'))
        with at(0, -.055, .03, rx=20):
            jaw = [(-.04, .095, -.055, .015), (.08, .125, -.062, .012), (.20, .098, -.055, .008), (.33, .062, -.045, .006), (.405, .034, -.030, .006), (.425, .012, -.012, .004)]
            loft([[(-w, hi, z), (-w * .85, lo * .6, z), (-w * .4, lo, z), (w * .4, lo, z), (w * .85, lo * .6, z), (w, hi, z)] for z, w, lo, hi in jaw],
                 lambda j, i: 'maw' if i == 0 else 'belly' if i in (3,) else 'porph')
            tube([(0, .018, .05), (0, .040, .20), (.012, .030, .32), (.03, .050, .39)], (.034, .030, .016, 0), 'violet*', 5, flat=.45, ref=X)
            for s in (-1, 1):
                for z, w, h in [(.375, .038, .050), (.31, .058, .040), (.25, .073, .032), (.19, .088, .028)]:
                    spike((s * w, .002, z), (s * w * .97, h, z + .010), .011, 'claw', 4)
                shard((s * .085, -.03, .09), (s * .155, -.075, .0), .022, dusk, 4)
        for s in (-1, 1):
            for z, w, h in [(.445, .044, .062), (.385, .062, .048), (.325, .078, .042), (.265, .095, .036), (.205, .118, .030)]:
                spike((s * w, -.030, z), (s * w * .97, -.030 - h, z + .008), .0125, 'claw', 4)
            with at(s * .128, .062, .195, ry=s * 62, rz=-s * 14):
                gem(.046, .030, .020, 'void')
                with at(0, 0, .010):
                    gem(.036, .021, .022, 'cyan*')
                    with at(0, 0, .014):
                        gem(.006, .020, .012, 'void')
            tube([(s * .070, .078, .315), (s * .125, .112, .205), (s * .140, .135, .080)], (.012, .030, .018), 'plate', 5)
            gemz = [(.10, .105, .060, .16, .19, -.13, .034), (.055, .125, .020, .075, .175, -.145, .026), (.130, .045, .050, .175, .055, -.155, .026), (.120, -.005, .055, .150, -.040, -.100, .020)]
            for x, y, z, dx, dy, dz, r in gemz:      # crown of horns
                shard((s * x, y, z), (s * (x + dx * .72), y + dy * .80, z + dz), r, ice if r > .025 else dusk, 5)
            with at(s * .030, .052, .435, ry=s * 30):
                gem(.010, .008, .008, 'void')
        for q in range(4):
            z = .40 - .085 * q
            y = .046 + .024 * q
            shard((0, y, z), (0, y + .045 + .016 * q, z - .045), .014 + .004 * q, dusk if q % 2 else ice, 4)
    export('enemy_crystal_basilisk_v4', 2.35, 2)


ALL = {'inquisitor': ('enemy_oracle_inquisitor_v4', inquisitor), 'golem': ('enemy_library_sentinel_v4', golem),
       'treant': ('enemy_briar_treant_v4', treant), 'stalker': ('enemy_fen_stalker_v4', stalker),
       'lich': ('enemy_moonfall_lich_v4', lich), 'basilisk': ('enemy_crystal_basilisk_v4', basilisk)}


# ---------------------------------------------------------------- photography

def studio(w, h, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        gpu = any(d.use for d in prefs.devices)
    except Exception as e:
        print('OPTIX unavailable:', e)
        gpu = False
    sc.cycles.device = 'GPU' if gpu else 'CPU'
    print('RENDER DEVICE', 'OPTIX' if gpu else 'CPU')
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = next(n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND')
    bg.inputs[0].default_value = (.30, .29, .62, 1)
    bg.inputs[1].default_value = .55
    try:       # a breath of glow on lit seams
        nt = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        nt.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        rl, gl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('CompositorNodeGlare'), nt.nodes.new('NodeGroupOutput')
        for k, v in dict(Type='Bloom', Threshold=1.3, Strength=.28, Size=.45).items():
            gl.inputs[k].default_value = v
        nt.links.new(rl.outputs[0], gl.inputs[0])
        nt.links.new(gl.outputs[0], out.inputs[0])
        sc.compositing_node_group = nt
    except Exception as e:
        print('BLOOM skipped:', e)
    me = bpy.data.meshes.new('Cyclorama')
    prof = [(14, 0), (-5, 0), (-6.5, .25), (-7.6, 1), (-8.2, 2.4), (-8.4, 14)]
    me.from_pydata([bc((x, y, z)) for z, y in prof for x in (-40, 40)], [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)])
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    m = bpy.data.materials.new('Backdrop')
    m.use_nodes = True
    p = next(v for v in m.node_tree.nodes if v.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (.050, .040, .115, 1)
    p.inputs['Roughness'].default_value = .5
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyclorama', me))
    return sc


def aim(o, eye, target):
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (bc(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


def lamp(pos, target, watts, col, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, col, 'DISK', size
    aim(bpy.data.objects.new('Studio', d), pos, target)


def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam')
    d.lens = lens
    sc.camera = bpy.data.objects.new('Cam', d)
    aim(sc.camera, eye, target)


def place(stem, x, z, yaw):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT / (stem + '.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    assert not [o for o in new if o.type == 'LIGHT']
    m = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world


WARM, ICE, MAUVE = (1, .66, .40), (.22, .62, 1), (.62, .36, 1)


def shoot(sc, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', path, flush=True)


def sheet_plate():
    sc = studio(1600, 900, 16)
    for name, x, z, yaw in [('inquisitor', -3.80, .30, 12), ('golem', -2.36, .0, 10), ('treant', -.68, -.35, 6),
                            ('stalker', .90, .05, -8), ('lich', 2.18, .10, -10), ('basilisk', 3.70, .55, -56)]:
        place(ALL[name][0], x, z, yaw)
    lamp((-6, 6.5, 8.5), (-.5, 1.1, 0), 1500, WARM, 3)
    lamp((7, 4.5, 8), (1.5, 1.0, 0), 620, (.74, .70, 1), 4.5)
    lamp((7, 6, -5), (1, 1.3, 0), 1500, ICE, 2.4)
    lamp((-7.5, 5.5, -4.8), (-1.5, 1.4, 0), 1300, MAUVE, 2.4)
    camera(sc, (.10, 2.15, 14.2), (.10, 1.22, 0), 51.5)
    shoot(sc, SHEET)


def closeups(folder):
    for name in ONLY or ALL:
        stem = ALL[name][0]
        sc = studio(1500, 1000, 16)
        wide = name == 'basilisk'
        off, y, d = (1.05, .45, 6.2) if wide else (.82 if name != 'treant' else 1.0, 1.3 if name == 'treant' else 1.07, 7.4 if name == 'treant' else 6.4)
        place(stem, -off, 0, -50 if wide else 18)
        place(stem, off, 0, 140 if wide else 205)
        lamp((-4, 5, 5), (0, y, 0), 460, WARM, 2)
        lamp((5, 3, 5), (0, y, 0), 200, (.74, .70, 1), 3)
        lamp((3.5, 4.5, -3.5), (0, y, 0), 420, ICE, 1.6)
        lamp((-3.5, 4.0, -3.5), (0, y, 0), 280, MAUVE, 1.6)
        camera(sc, (0, y + (1.3 if wide else .55), d), (0, y, 0), 58)
        shoot(sc, Path(folder) / (stem + '.png'))


if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ONLY = [w for w in words if w in ALL]
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True)
            for name in ONLY or ALL:
                bpy.ops.wm.read_factory_settings(use_empty=True)
                rng.seed(name)
                parts.clear()
                ALL[name][1]()
        for w in words:
            if w.startswith('close='):
                closeups(w[6:])
        if not words or 'sheet' in words:
            sheet_plate()
        assert not over, ('OVER BUDGET', over)
        print('PACK DONE', counts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
