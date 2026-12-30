"""V4 pack, W3-3: storybook buildings, tents and frontier POIs.

  blender --background --factory-startup --python build_buildings_pack.py -- [options]
    --only cottage,tent,tower,gazebo,hut   build a subset
    --no-sheet                             skip the Cycles proof sheet
    --preview DIR                          also write front/back close-ups to DIR

All coordinates are Godot metres (Y up, front faces +Z); only finish() converts axes.
Ambient occlusion and per-stone tint are baked into COLOR_0, which Godot's glTF importer
multiplies into albedo, so the models need no extra textures or lights for depth.
"""
import bpy, math, random, sys, struct, json
import numpy as np
from math import sin, cos, pi, tau, sqrt
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent / 'province/assets/textures'
OUT = LAB / 'assets/models_v4_pack/buildings'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_13_buildings.png'
V = Vector

# ---------------------------------------------------------------- materials
# name: (texture, grade rgb gain, flat colour, metallic, roughness, emission, metres per tile)
MATS = {
    'Ashlar':     ('castle_brick',   (1.42, 1.42, 1.36), None,     0,   .78, 0,   2.0),
    'Cornice':    ('trim_stone',     (1.15, 1.17, 1.10), None,     0,   .65, 0,   2.0),
    'Porphyry':   ('amethyst_stone', (1.35, 1.38, 1.25), None,     0,   .84, 0,   1.7),
    'Cobble':     ('mossy_cobble',   (1.50, 1.55, 1.42), None,     0,   .84, 0,   1.9),
    'Fishscale':  ('slate_roof',     (1.50, 1.55, 1.34), None,     .05, .52, 0,   2.0),
    'Walnut':     ('plank_wood',     (2.15, 2.00, 1.45), None,     0,   .70, 0,   1.3),
    'Bark':       ('bark_wood',      (1.65, 1.75, 1.35), None,     0,   .82, 0,   1.0),
    'Tint':       (None, None, 'ffffff', 0,   .82, 0,   1),
    'Wrought':    (None, None, '3a2a52', .65, .42, 0,   1),
    'Orichalcum': (None, None, 'ffb335', .68, .33, .20, 1),
    'Honey':      (None, None, 'ffa62e', 0,   .35, 2.6, 1),
    'Runelight':  (None, None, '43e6ff', 0,   .28, 2.2, 1),
    'Coals':      (None, None, 'ff4d12', 0,   .50, 3.2, 1),
}
GLOW = {'Honey', 'Runelight', 'Coals'}
GRADED = {}                     # texture datablocks, rebuilt after every scene reset

# Painted blocks inside the 512px province textures, (x0, y0, x1, y1) from the top left.
# Real geometry is mapped onto single painted bricks, panels and shingles.
RECTS = {
    'Ashlar': [(2,8,128,58),(144,8,254,58),(271,8,402,58),(66,68,171,120),(182,68,288,120),
               (302,68,428,120),(21,132,121,185),(132,132,238,185),(252,132,400,185),
               (82,198,178,248),(190,198,280,248),(290,198,420,248),(4,260,116,313),
               (128,260,232,313),(243,260,342,313),(78,324,190,377),(202,324,338,377),
               (350,324,473,377),(19,389,156,440),(168,389,282,440),(294,389,417,440),
               (69,452,204,505),(216,452,316,505),(330,452,414,505)],
    'Cornice': [(13,4,170,121),(184,4,346,121),(78,132,260,250),(272,132,420,250),
                (116,260,260,378),(274,260,488,378),(98,390,282,505),(290,390,442,505)],
    'Fishscale': [(64*i+(32 if j % 2 else 0)+3, 84+64*j-52, 64*i+(32 if j % 2 else 0)+61, 84+64*j-2)
                  for j in range(6) for i in range(7)],
}

def lin(h):
    return tuple((v/255)**2.2 for v in bytes.fromhex(h))

def image_from(name, rgb, data=False):
    h, w = rgb.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    px = np.ones((h, w, 4), 'f'); px[:, :, :3] = np.clip(rgb, 0, 1)
    im.pixels.foreach_set(px.ravel()); im.update(); im.pack()
    return im

def textures(tex, gain):
    src = bpy.data.images.load(str(TEX/f'p_{tex}.png'))
    px = np.empty(512*512*4, 'f'); src.pixels.foreach_get(px)
    rgb = px.reshape(512, 512, 4)[:, :, :3].copy()
    bpy.data.images.remove(src)
    h = rgb.mean(2)**.55
    h = (h[0::2, 0::2]+h[1::2, 0::2]+h[0::2, 1::2]+h[1::2, 1::2])/4
    n = np.stack([1.6*(np.roll(h, 1, 1)-np.roll(h, -1, 1)),
                  1.6*(np.roll(h, 1, 0)-np.roll(h, -1, 0)), np.ones_like(h)], 2)
    n /= np.linalg.norm(n, axis=2)[:, :, None]
    x = rgb*np.array(gain)
    x = np.where(x > .75, .75+.25*np.tanh((x-.75)/.25), x)     # soft shoulder
    return image_from(tex+'_albedo', x), image_from(tex+'_relief', .5+.5*n, True)

def pane_glow():
    """Candle falloff for windows and lamps: hot low centre, honeyed edges."""
    y, x = np.mgrid[0:64, 0:64]/63.
    d = np.clip(np.hypot((x-.5)*1.5, (y-.42)*1.25), 0, 1)[:, :, None]
    c = (1-d)*np.array([1, .80, .42])+d*np.array([.93, .40, .09])
    return image_from('pane_glow', c)

def make_materials():
    out = {}
    for name, (tex, gain, col, metal, rough, emit, _) in MATS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree; N = nt.nodes; L = nt.links.new
        p = N.get('Principled BSDF')
        p.inputs['Metallic'].default_value = metal
        p.inputs['Roughness'].default_value = rough
        rgb = (*lin(col), 1) if col else (1, 1, 1, 1)
        p.inputs['Base Color'].default_value = rgb
        if emit:
            p.inputs['Emission Color'].default_value = rgb
            p.inputs['Emission Strength'].default_value = emit
        if name == 'Honey':
            if 'pane' not in GRADED: GRADED['pane'] = pane_glow()
            t = N.new('ShaderNodeTexImage'); t.image = GRADED['pane']
            L(t.outputs[0], p.inputs['Emission Color'])
            L(t.outputs[0], p.inputs['Base Color'])
        if name not in GLOW:
            vc = N.new('ShaderNodeVertexColor'); vc.layer_name = 'Color'
            mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
            mx.inputs[0].default_value = 1
            mx.inputs[6].default_value = rgb
            L(vc.outputs[0], mx.inputs[7])
            L(mx.outputs[2], p.inputs['Base Color'])
            if tex:
                if tex not in GRADED: GRADED[tex] = textures(tex, gain)
                a, r = GRADED[tex]
                t = N.new('ShaderNodeTexImage'); t.image = a
                L(t.outputs[0], mx.inputs[6])
                t = N.new('ShaderNodeTexImage'); t.image = r
                nm = N.new('ShaderNodeNormalMap')
                L(t.outputs[0], nm.inputs['Color']); L(nm.outputs[0], p.inputs['Normal'])
        out[name] = m
    return out

# ---------------------------------------------------------------- mesh kit
rng = random.Random(1443)
FACES = []                      # (material, world points, uvs, tint, smooth id)
STACK = [Matrix.Identity(4)]
SMOOTH = [0]                    # 0 is flat; every smooth part gets its own id
WHITE = (1, 1, 1)

@contextmanager
def at(x=0, y=0, z=0, rx=0, ry=0, rz=0, s=1, m=None):
    k = m if m is not None else (Matrix.Translation((x, y, z)) @ Matrix.Rotation(ry, 4, 'Y')
        @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Scale(s, 4))
    STACK.append(STACK[-1] @ k)
    try: yield
    finally: STACK.pop()

def frame(o, y, z):
    """Matrix at o whose Y follows y and whose Z leans towards z."""
    y = V(y).normalized(); x = y.cross(V(z))
    x = x.normalized() if x.length > 1e-5 else y.orthogonal().normalized()
    z = x.cross(y)
    return Matrix(((x.x, y.x, z.x, o[0]), (x.y, y.y, z.y, o[1]), (x.z, y.z, z.z, o[2]), (0, 0, 0, 1)))

def hexc(h): return lin(h)
def shade(c, k): return tuple(min(1, max(0, v*k)) for v in c)
def vary(c, a=.12, hue=.05):
    k = rng.uniform(1-a, 1)
    return tuple(min(1, v*k*rng.uniform(1-hue, 1)) for v in c)

def newell(p):
    n = V((0, 0, 0))
    for a, b in zip(p, p[1:]+p[:1]):
        n += V(((a.y-b.y)*(a.z+b.z), (a.z-b.z)*(a.x+b.x), (a.x-b.x)*(a.y+b.y)))
    return n

def face(m, pts, uv=None, tint=WHITE, away=None, off=(0, 0)):
    pts = [V(p) for p in pts]
    n = newell(pts)
    if n.length < 1e-8: return
    if uv is None:
        k = 1/MATS[m][6]
        ax = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if ax == 0 else p.x)*k+off[0], (-p.z if ax == 1 else p.y)*k+off[1]) for p in pts]
    if away is not None:
        c = sum(pts, V((0, 0, 0)))/len(pts)
        if n.dot(c-V(away)) < 0: pts = pts[::-1]; uv = list(uv)[::-1]
    w = [STACK[-1] @ p for p in pts]
    if all(p.y <= .002 for p in w): return              # buried or lying on the ground
    for p in w: p.y = max(0, p.y)                       # everything is cut flush at y = 0
    FACES.append((m, w, list(uv), tint, SMOOTH[0]))

_sid = [0]
@contextmanager
def smooth():
    _sid[0] += 1; old = SMOOTH[0]; SMOOTH[0] = _sid[0]
    try: yield
    finally: SMOOTH[0] = old

def cen(p): return sum((V(q) for q in p), V((0, 0, 0)))/len(p)

def loft(m, rings, caps=(1, 1), tint=WHITE, closed=True, uv=True):
    """Skin convex-ish rings. UVs run around the ring (u) and along the path (v)."""
    rings = [[V(p) for p in r] for r in rings]
    k = 1/MATS[m][6]; o = (rng.random(), rng.random()); v0 = 0
    n = len(rings[0])
    per = [0]
    big = max(rings, key=lambda r: sum((r[i]-r[i-1]).length for i in range(n)))
    for i in range(n): per.append(per[-1]+(big[(i+1) % n]-big[i]).length)
    for a, b in zip(rings, rings[1:]):
        ca, cb = cen(a), cen(b); c = (ca+cb)/2
        v1 = v0+max((cb-ca).length, (a[0]-b[0]).length)
        for i in range(n if closed else n-1):
            j = (i+1) % n
            q = [a[i], a[j], b[j], b[i]]
            t = [(per[i]*k+o[0], v0*k+o[1]), (per[i+1]*k+o[0], v0*k+o[1]),
                 (per[i+1]*k+o[0], v1*k+o[1]), (per[i]*k+o[0], v1*k+o[1])]
            face(m, q, t if uv else None, tint, c)
        v0 = v1
    if closed:
        inner = cen(sum(rings, []))
        for want, r, nb in ((caps[0], rings[0], rings[1]), (caps[1], rings[-1], rings[-2])):
            if want:
                s = SMOOTH[0]; SMOOTH[0] = 0
                face(m, r, None, tint, cen(nb) if (cen(nb)-cen(r)).length > 1e-5 else inner, o)
                SMOOTH[0] = s

def ring(r, n, y=0, turn=0, rz=None):
    return [(r*sin(i*tau/n+turn), y, (rz or r)*cos(i*tau/n+turn)) for i in range(n)]

def lathe(m, prof, n=8, turn=0, caps=(0, 1), tint=WHITE):
    loft(m, [ring(max(r, .001), n, y, turn) for y, r in prof], caps, tint)

def tube(m, path, r, n=6, tint=WHITE, caps=(1, 1)):
    path = [V(p) for p in path]
    rad = r if isinstance(r, (list, tuple)) else [r]*len(path)
    t = (path[1]-path[0]).normalized(); u = t.orthogonal().normalized(); rings = []
    for i, p in enumerate(path):
        t = (path[min(i+1, len(path)-1)]-path[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized(); w = t.cross(u)
        rings.append([p+(u*cos(a*tau/n)+w*sin(a*tau/n))*rad[i] for a in range(n)])
    loft(m, rings, caps, tint)

def beam(m, p, q, w, d, z=(0, 0, 1), ch=.2, seg=1, bow=(0, 0), wob=0, tint=WHITE, taper=1, caps=(1, 1)):
    """Hewn timber from p to q, w across and d deep towards z, optionally bowed and wobbly."""
    p, q = V(p), V(q); h = (q-p).length; rs = []
    c = ch*min(w, d)
    for i in range(seg+1):
        t = i/seg; k = 1+(taper-1)*t; b = sin(pi*t)
        a, e = w/2*k*(1+rng.uniform(-wob, wob)), d/2*k*(1+rng.uniform(-wob, wob))
        ox, oz = bow[0]*b, bow[1]*b
        if ch:
            s = [(-a+c, e), (a-c, e), (a, e-c), (a, -e+c), (a-c, -e), (-a+c, -e), (-a, -e+c), (-a, e-c)]
        else:
            s = [(-a, e), (a, e), (a, -e), (-a, -e)]
        rs.append([(x+ox, h*t, y+oz) for x, y in s])
    with at(m=frame(p, q-p, z)): loft(m, rs, caps, tint)

def prism(m, poly, z0, z1, bev=.02, tint=WHITE, sides=True, back=False, rect=None, jit=0):
    """Extrude a convex XY polygon along +Z with a bevelled front, mapped to one painted block."""
    poly = [V((x+rng.uniform(-jit, jit), y+rng.uniform(-jit, jit))) for x, y in poly]
    lo = V((min(p.x for p in poly), min(p.y for p in poly)))
    hi = V((max(p.x for p in poly), max(p.y for p in poly)))
    if rect is None and m in RECTS: rect = rng.choice(RECTS[m])
    if rect and (hi.y-lo.y) > 1.25*(hi.x-lo.x) and m != 'Fishscale': turn = True
    else: turn = False
    o = (rng.random(), rng.random())
    def uvs(ps):
        if not rect:
            k = 1/MATS[m][6]
            return [(p.x*k+o[0], p.y*k+o[1]) for p in ps]
        r = []
        for p in ps:
            a = (p.x-lo.x)/max(1e-6, hi.x-lo.x); b = (p.y-lo.y)/max(1e-6, hi.y-lo.y)
            if turn: a, b = b, 1-a
            r.append(((rect[0]+a*(rect[2]-rect[0]))/512, 1-(rect[3]-b*(rect[3]-rect[1]))/512))
        return r
    c = sum(poly, V((0, 0)))/len(poly); n = len(poly)
    size = min((p-c).length for p in poly)
    inn = [c+(p-c)*(1-min(.6, bev*1.35/size)) for p in poly]
    P = lambda ps, z: [(p.x, p.y, z) for p in ps]
    mid = (c.x, c.y, (z0+z1)/2-.5*(z1-z0))
    up, ui = uvs(poly), uvs(inn)
    A, B, C = P(poly, z0), P(poly, z1-bev), P(inn, z1)
    for i in range(n):
        j = (i+1) % n
        if sides: face(m, [A[i], A[j], B[j], B[i]], [ui[i], ui[j], up[j], up[i]], tint, (c.x, c.y, (z0+z1-bev)/2))
        face(m, [B[i], B[j], C[j], C[i]], [up[i], up[j], ui[j], ui[i]], tint, mid)
    face(m, C, ui, tint, mid)
    if back: face(m, A, up, tint, (c.x, c.y, z1))

def quad(cx, cy, w, h): return [(cx-w/2, cy-h/2), (cx+w/2, cy-h/2), (cx+w/2, cy+h/2), (cx-w/2, cy+h/2)]

def block(m, x, y, z, w, h, d, ch=.03, tint=WHITE, ry=0, rz=0, jit=.0, bottom=False):
    """Free-standing block on y, with a softened top edge."""
    def r(a, b, yy):
        return [(sx*a+rng.uniform(-jit, jit), yy, sz*b+rng.uniform(-jit, jit))
                for sx, sz in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    base = r(w/2, d/2, 0); top = [(p[0], h-ch, p[2]) for p in base]
    cap = [(p[0]*(1-2*ch/w), h, p[2]*(1-2*ch/d)) for p in base]
    with at(x, y, z, ry=ry, rz=rz): loft(m, [base, top, cap], (bottom, 1), tint)

def skin(m, fn, nu, nv, tint=WHITE, thick=0, uv=True):
    """Parametric sheet; with thick it becomes a closed slab offset against its own normal."""
    g = [[V(fn(i/nu, j/nv)) for j in range(nv+1)] for i in range(nu+1)]
    k = 1/MATS[m][6]; o = (rng.random(), rng.random())
    L = [0]
    for i in range(nu): L.append(L[-1]+(g[i+1][nv//2]-g[i][nv//2]).length)
    H = [0]
    for j in range(nv): H.append(H[-1]+(g[nu//2][j+1]-g[nu//2][j]).length)
    t = lambda i, j: (L[i]*k+o[0], H[j]*k+o[1])
    col = tint if callable(tint) else lambda u, v: tint
    for i in range(nu):
        for j in range(nv):
            ij = [(i, j), (i+1, j), (i+1, j+1), (i, j+1)]
            face(m, [g[a][b] for a, b in ij], [t(a, b) for a, b in ij] if uv else None, col((i+.5)/nu, (j+.5)/nv))
    if thick:
        def back(i, j):
            du = g[min(i+1, nu)][j]-g[max(i-1, 0)][j]; dv = g[i][min(j+1, nv)]-g[i][max(j-1, 0)]
            n = du.cross(dv)
            return g[i][j]-(n.normalized()*thick if n.length > 1e-9 else V((0, 0, 0)))
        b = [[back(i, j) for j in range(nv+1)] for i in range(nu+1)]
        for i in range(nu):
            for j in range(nv):
                ij = [(i, j+1), (i+1, j+1), (i+1, j), (i, j)]
                face(m, [b[p][q] for p, q in ij], [t(p, q) for p, q in ij], col((i+.5)/nu, (j+.5)/nv))
        s = SMOOTH[0]; SMOOTH[0] = 0
        edge = [(i, 0) for i in range(nu)]+[(nu, j) for j in range(nv)]+[(i, nv) for i in range(nu, 0, -1)]+[(0, j) for j in range(nv, 0, -1)]
        for (a, c), (d, e) in zip(edge, edge[1:]+edge[:1]):
            face(m, [b[a][c], b[d][e], g[d][e], g[a][c]], [t(a, c), t(d, e), t(d, e), t(a, c)], col(a/nu, c/nv))
        SMOOTH[0] = s

# ---------------------------------------------------------------- shared details
MOSS = [hexc(h) for h in ('6fa562', '578f5c', '86b765')]
LEAF = [hexc(h) for h in ('3f8f72', '56a36a', '2f7a78', '77b56a')]
BLOOM = [hexc(h) for h in ('ff7fb8', 'ffd45e', 'c58bff', '7fe0ff', 'ff9b6b')]
PLASTER = hexc('d9bfc6')
INDIGO, INDIGO2, WINE = hexc('343b9e'), hexc('4a3fb4'), hexc('b3244e')

def moss(x, y, z, r, h=.05, m=None):
    n = 6; a = rng.random()*6
    rs = [[(x+s*r*rng.uniform(.8, 1.1)*sin(i*tau/n+a), y+h*k, z+s*r*rng.uniform(.8, 1.1)*cos(i*tau/n+a))
           for i in range(n)] for s, k in ((1, 0), (.72, .8))]
    with smooth(): loft('Tint', rs, (0, 1), vary(rng.choice(MOSS), .2))

def rock(m, x, y, z, r, h, squash=1, tint=WHITE):
    n = rng.randint(5, 7); a = rng.random()*6; rs = []
    for k, s in ((0, 1), (.45, 1.02), (.85, .7), (1, .3)):
        rs.append([(x+r*s*rng.uniform(.82, 1.1)*sin(i*tau/n+a), y+h*k, z+r*squash*s*rng.uniform(.82, 1.1)*cos(i*tau/n+a)) for i in range(n)])
    loft(m, rs, (0, 1), tint)

def leaf(p, d, n, l, w, tint):
    p, d, n = V(p), V(d).normalized(), V(n)
    s = d.cross(n); s = s.normalized() if s.length > 1e-4 else d.orthogonal().normalized()
    up = s.cross(d)
    tip = p+d*l-up*l*.18; mid = p+d*l*.45+up*l*.06
    face('Tint', [p, mid+s*w/2-up*w*.25, tip, mid], tint=tint)
    face('Tint', [p, mid, tip, mid-s*w/2-up*w*.25], tint=shade(tint, .86))

def tuft(p, n, l, spread=.05, up=.7, tints=LEAF):
    for _ in range(n):
        a = rng.random()*tau
        d = V((cos(a), rng.uniform(up-.5, up+.4), sin(a)))
        leaf(V(p)+V((cos(a)*spread*rng.random(), 0, sin(a)*spread*rng.random())), d, (0, 1, 0),
             l*rng.uniform(.7, 1.15), l*.45, vary(rng.choice(tints)))

def bloom(p, n, r, tint):
    with at(m=frame(p, V(n).orthogonal(), n)):
        a0 = rng.random()
        for i in range(5):
            a = a0+i*tau/5; q = lambda d, t, z: (d*r*cos(t), d*r*sin(t), z*r)
            face('Tint', [(0, 0, .1*r), q(.72, a-.42, .28), q(1, a, .16), q(.72, a+.42, .28)], tint=vary(tint, .12))
        face('Orichalcum', [(r*.26*cos(i*tau/5), r*.26*sin(i*tau/5), r*.3) for i in range(5)])

def crescent(r, th=.16, seg=12, m='Orichalcum'):
    """Horns-up crescent in the XY plane, resting on the origin; lens section, tapered horns."""
    rs = []
    for i in range(seg+1):
        a = (i/seg-.5)*4.5
        o = V((sin(a)*r, r-cos(a)*r, 0))
        b = a*.80
        q = V((sin(b)*r*.80, r*1.30-cos(b)*r*.95, 0))
        if i in (0, seg): q = o+V((0, .002, 0))
        c = (o*.62+q*.38); t = th*r*max(.04, cos((i/seg-.5)*pi))
        rs.append([o, c+V((0, 0, t)), q, c-V((0, 0, t))])
    loft(m, rs, (0, 0))

def lantern(s=1, chain=0, glow='Honey', n=6):
    """Hangs from the origin when chain > 0, otherwise stands on it. About .46 m tall at s = 1."""
    with at(y=-(chain+.50*s) if chain else 0):
        if chain: tube('Wrought', [(0, .46*s, 0), (0, .5*s+chain, 0)], .012*s+.004, 4, caps=(0, 0))
        S = lambda pr: [(y*s, r*s) for y, r in pr]
        lathe('Wrought', S([(0, .05), (.035, .13), (.07, .12)]), n)
        a, b = ring(.105*s, n, .07*s), ring(.125*s, n, .29*s)
        for i in range(n):
            j = (i+1) % n
            face(glow, [a[i], a[j], b[j], b[i]], [(0, 0), (1, 0), (1, 1), (0, 1)], away=(0, .18*s, 0))
            tube('Wrought', [V(a[i])*1.0, V(b[i])*1.0], .013*s, 3, caps=(0, 0))
        lathe('Wrought', S([(.285, .17), (.31, .165), (.40, .05), (.46, .022)]), n)
        lathe('Orichalcum', S([(.275, .155), (.295, .175)]), n, caps=(0, 0))

def outline(poly, width):
    """Offset an open polyline outwards (to its left, walking clockwise over an arch)."""
    P = [V(p) for p in poly]; out = []
    for i, p in enumerate(P):
        d = V((0, 0))
        for a, b in ((i-1, i), (i, i+1)):
            if a >= 0 and b < len(P):
                e = (P[b]-P[a]).normalized(); d += V((-e.y, e.x))
        d.normalize()
        e = (P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized()
        out.append(p+d*width/max(.6, d.dot(V((-e.y, e.x)))))
    return out

def arch_path(w, spring, rise, n=8, point=.0):
    """From the left foot over the crown to the right foot."""
    p = [(-w/2, 0)]
    for i in range(n+1):
        a = pi*(1-i/n)
        x = cos(a)*w/2; y = sin(a)**(1-.25*point)*rise
        y += point*rise*.32*(1-abs(2*i/n-1))**1.5
        p.append((x, spring+y))
    return p+[(w/2, 0)]

def surround(m, path, width, z0, z1, bev=.02, jit=0, tints=(WHITE,), split_legs=1):
    """A frame of separate bevelled blocks along a polyline."""
    P = [V(p) for p in path]
    if split_legs > 1:
        P = [P[0].lerp(P[1], i/split_legs) for i in range(split_legs)]+P[1:-1]+[P[-2].lerp(P[-1], (i+1)/split_legs) for i in range(split_legs)]
    O = outline(P, width)
    for i in range(len(P)-1):
        g = .004
        a, b, c, d = P[i], P[i+1], O[i+1], O[i]
        prism(m, [a.lerp(b, g), b.lerp(a, g), c.lerp(d, g), d.lerp(c, g)], z0, z1+rng.uniform(0, jit), bev, vary(rng.choice(tints), .14))

def window(w, h, arched=False, frame_m='Walnut', fw=.09, depth=.14, cols=2, rows=2, sill=True, point=0, trim=(1, .9, .85)):
    """Glowing mullioned window standing on the origin and facing +Z."""
    if arched: path = arch_path(w, h-w/2*(1+.3*point), w/2, 6, point)
    else: path = [(-w/2, 0), (-w/2, h), (w/2, h), (w/2, 0)]
    face('Honey', [(x, y, .03) for x, y in path], [(x/w+.5, y/h) for x, y in path], away=(0, h/2, -1))
    for i in range(1, cols):
        x = -w/2+w*i/cols
        hh = h if not arched else h-w/2+sqrt(max(0, 1-(2*x/w)**2))*w/2
        beam('Walnut', (x, 0, .05), (x, hh, .05), .035, .05, ch=0, caps=(0, 0), tint=(.6, .5, .5))
    for j in range(1, rows):
        beam('Walnut', (-w/2, h*j/rows*(.92 if arched else 1), .05), (w/2, h*j/rows*(.92 if arched else 1), .05), .035, .05, ch=0, caps=(0, 0), tint=(.6, .5, .5))
    surround(frame_m, path, fw, -.05, depth, .02, .012, (trim,))
    if sill: block(frame_m, 0, -.09, depth/2, w+fw*2+.12, .1, depth+.12, .02, trim)

def flower_box(w, d=.2, n=8):
    """Mossy trough with spilling leaves; its top back edge sits on the origin."""
    block('Walnut', 0, -.17, d/2, w, .17, d, .015, (.95, .85, .8), bottom=True)
    for i in range(3): moss(-w/2+w*(i+.5)/3, -.02, d/2, w/5, .06)
    for i in range(n):
        x = -w/2+w*(i+.5)/n+rng.uniform(-.02, .02)
        tuft((x, 0, d*.6), 3, .15, .04, .55)
        leaf((x, -.01, d), (rng.uniform(-.4, .4), -1, .3), (0, 0, 1), rng.uniform(.13, .26), .075, vary(rng.choice(LEAF)))
        bloom((x+rng.uniform(-.03, .03), rng.uniform(.07, .15), d*rng.uniform(.6, 1.1)), (rng.uniform(-.4, .4), .7, 1), .058, BLOOM[i % 5])

def shingle(P, up, n, w, l, th, tint, m='Fishscale'):
    """Rounded slate: bottom edge at P, lifted by its own thickness, tucked under above."""
    r = rng.choice(RECTS['Fishscale'])
    pts = [(-.5, 1), (-.5, .24), (-.27, .03), (.27, .03), (.5, .24), (.5, 1)]
    k = [rng.uniform(-.02, .02) for _ in pts]
    top = [(x*w, y*l+e*l, th*(1.55-1.45*y)) for (x, y), e in zip(pts, k)]
    uv = [((r[0]+(x+.5)*(r[2]-r[0]))/512, 1-(r[3]-y*(r[3]-r[1]))/512) for x, y in pts]
    with at(m=frame(P, up, n)), at(rz=rng.uniform(-.035, .035)):
        face(m, top, uv, tint, (0, l/2, -1))
        for i in range(1, 4):
            a, b = top[i], top[i+1]
            face(m, [a, b, (b[0], b[1], -.01), (a[0], a[1], -.01)], [uv[i], uv[i+1], uv[i+1], uv[i]], shade(tint, .75), (0, l/2, 0))

SLATE = [(1, 1, 1), (.84, .80, .98), (1, .86, .96), (.74, .78, 1), (.9, .95, 1)]
def slate_tint(mossy=0):
    if rng.random() < mossy: return (.62, .95, .55)
    return vary(rng.choice(SLATE), .2)

# ---------------------------------------------------------------- 1. herbalist cottage
def cottage():
    W, D, OV = 1.80, 1.75, 2.12                          # half body width, half depth, half roof length
    def roof(s, t, z):
        e = max(-1, min(1, z/OV))
        y = 1.40+2.92*(1-t)**1.24-.27*(1-e*e)*(1-.6*t)+.02*sin(3.1*z+4*t+s)
        return V((s*2.46*t, y, z*(1+.035*(1-t))))
    def roof_y(x, z): return roof(1 if x >= 0 else -1, min(1, abs(x)/2.46), z).y
    # walls: mossy cobble below, plaster between timbers above
    faces4 = [(0, D, W), (pi/2, W, D), (pi, D, W), (-pi/2, W, D)]
    for q, (a, off, half) in enumerate(faces4):
        gable = q % 2 == 0
        with at(ry=a):
            skin('Cobble', lambda u, v: ((u*2-1)*(half+.09), v*1.08, off+.09+.05*(1-v)**2+.015*sin(9*u+4*v)), 8, 3, (1, .97, 1))
            face('Cobble', [(-half-.09, 1.08, off+.09), (half+.09, 1.08, off+.09), (half, 1.13, off), (-half, 1.13, off)], tint=(.75, 1, .7))
            top = (lambda x: roof_y(x, OV*.8)-.10) if gable else (lambda x: roof(1, W/2.46, 0).y+.05)
            skin('Tint', lambda u, v: ((u*2-1)*half, 1.05+v*(top((u*2-1)*half)-1.05), off), 14 if gable else 6, 5 if gable else 2,
                 lambda u, v: shade(PLASTER, .92+.08*sin(17*u+5*v)))
            wood = (1, .86, .80)
            beam('Walnut', (-half-.08, 1.13, off+.05), (half+.08, 1.13, off+.05), .15, .16, wob=.06, seg=3, tint=wood)
            if gable:
                beam('Walnut', (-half-.16, 2.12, off+.06), (half+.16, 2.10, off+.06), .17, .18, seg=4, bow=(.045, 0), wob=.05, tint=wood)
                for s in (-1, 1):
                    beam('Walnut', (s*.58, 2.15, off+.03), (s*.50, roof_y(.52, 0)+.18, off+.03), .12, .11, tint=wood)
                    beam('Walnut', (s*1.42, 2.15, off+.03), (s*.62, 2.86, off+.03), .11, .10, seg=3, bow=(s*.07, 0), tint=wood)
                beam('Walnut', (-.60, 3.40, off+.04), (.60, 3.40, off+.04), .12, .12, tint=wood)
            else:
                for x in (-.62, .62): beam('Walnut', (x, 1.15, off+.03), (x, 2.0, off+.03), .12, .10, tint=wood)
                for s in (-1, 1): beam('Walnut', (s*.70, 1.2, off+.02), (s*1.55, 1.95, off+.02), .10, .08, seg=3, bow=(.05*s, 0), tint=wood)
    for sx in (-1, 1):
        for sz in (-1, 1):
            beam('Walnut', (sx*W, 1.08, sz*D), (sx*(W+.03), 2.15, sz*(D+.02)), .20, .20, wob=.05, seg=2, tint=(1, .86, .80))
            for i in range(4):                           # quoins
                a, b = (.40, .28) if i % 2 else (.28, .40)
                block('Cornice', sx*(W+.03), i*.265, sz*(D+.03), a, .255, b, .025, vary((.95, .9, 1), .2), jit=.018)
    # roof: underlay, shingles, barge boards, ridge
    for s in (-1, 1):
        skin('Tint', lambda u, v: roof(s, .015+(v if s > 0 else 1-v)*.985, (u*2-1)*OV)-V((0, .05, 0)), 6, 6, hexc('3b2a5c'), .05)
        L = [0]
        for i in range(60): L.append(L[-1]+(roof(s, (i+1)/60, 0)-roof(s, i/60, 0)).length)
        def t_at(d):
            for i in range(60):
                if L[i+1] >= d: return (i+(d-L[i])/(L[i+1]-L[i]))/60
            return 1
        rows, cols = 10, 12
        for r in range(rows):
            t = t_at(L[-1]*(r+1)/rows)
            for c in range(cols+r % 2):
                z = -OV+(c+(.5 if r % 2 == 0 else 0))*2*OV/cols
                if r % 2 and c in (0, cols): z *= .965
                P = roof(s, t, z); up = roof(s, t-.05, z)-P; al = roof(s, t, z+.05)-roof(s, t, z-.05)
                n = up.cross(al)*(1 if s < 0 else -1)
                if n.y < 0: n = -n
                w = 2*OV/cols*rng.uniform(.95, 1.04)*(.62 if r % 2 and c in (0, cols) else 1)
                shingle(P-up.normalized()*.03+n.normalized()*rng.uniform(0, .014), up, n, w, L[-1]/rows*1.36, .05, slate_tint(.05+.17*(r/rows)**2))
        for e in (-1, 1):
            pts = [roof(s, k/5, e*(OV+.04))+V((0, -.05, 0)) for k in range(6)]
            pts[0].x = -s*.05
            for a, b in zip(pts, pts[1:]): beam('Walnut', a, b+(b-a)*.04, .19, .09, tint=(1, .84, .76))
    for i in range(9):
        z = -OV-.02+(i+.5)*(2*OV+.04)/9; p = roof(1, 0, z); q = roof(1, 0, z+.1)-roof(1, 0, z-.1)
        with at(m=frame(p+V((0, .02, 0)), q, (0, 1, 0))):
            h = OV*2/9*1.12; o = rng.uniform(-.012, .012)
            loft('Fishscale', [[(-.17, y, -.13+o), (-.08, y, .05+o), (.08, y, .05+o), (.17, y, -.13+o)] for y in (-h/2, h/2)], (1, 1), slate_tint(.15), closed=True)
    for e in (-1, 1):                                    # curled ridge horns
        p = roof(1, 0, e*(OV+.06))
        with smooth():
            tube('Walnut', [p+V((0, -.14, 0)), p+V((0, .06, e*.05)), p+V((0, .22, e*.13)), p+V((0, .33, e*.10)), p+V((0, .34, e*.02))],
                 [.085, .08, .06, .04, .012], 6, (1, .84, .76))
    # crooked chimney, hugging the east wall
    y, x = 0, 2.06
    course = 0
    while y < 4.42:
        h = rng.uniform(.24, .30); k = max(0, min(1, (y-1.25)/.75))
        w, d = .80-.26*k, 1.02-.46*k
        x = 2.06-.02*k+.075*sin(y*1.7)*(y > 1.5)
        z = -.72+.05*sin(y*2.3+1); a = rng.uniform(-.045, .045)
        with at(x, y, z, ry=a, rz=rng.uniform(-.018, .018)):
            f = rng.uniform(.38, .62)
            mat = lambda: rng.choice(('Cobble', 'Porphyry', 'Cobble'))
            if course % 2:
                block(mat(), 0, 0, -d/2+d*f/2, w, h, d*f-.012, .035, vary((1, .96, 1), .22), jit=.012)
                block(mat(), 0, 0, d/2-d*(1-f)/2, w, h*.99, d*(1-f)-.012, .035, vary((1, .96, 1), .22), jit=.012)
            else:
                block(mat(), -w/2+w*f/2, 0, 0, w*f-.012, h, d, .035, vary((1, .96, 1), .22), jit=.012)
                block(mat(), w/2-w*(1-f)/2, 0, 0, w*(1-f)-.012, h*.99, d, .035, vary((1, .96, 1), .22), jit=.012)
        y += h-.004; course += 1
    block('Cornice', x, y-.03, z, .72, .13, .74, .03, (.95, .9, 1), .05)
    lathe_at = lambda px, pz, h: None
    for dz, h in ((-.15, .25), (.16, .19)):
        with at(x, y+.09, z+dz, rz=rng.uniform(-.08, .08)):
            lathe('Tint', [(0, .12), (h*.75, .095), (h*.78, .125), (h, .12)], 7, caps=(0, 0), tint=hexc('b5624f'))
            lathe('Tint', [(h*.6, .09), (h*.62, .001)], 7, caps=(0, 0), tint=hexc('1a1020'))
    for k in range(3): moss(2.1+rng.uniform(-.1, .1), 1.72+.27*k, -.45+.05*k, .13, .05)
    # arched door
    zf = D+.10
    with at(-.78, 0, zf):
        path = arch_path(.94, 1.12, .52, 8)
        face('Tint', [(px, py, .04) for px, py in path], tint=hexc('2a1830'), away=(0, 1, -1))
        def top(px): return 1.12+.52*sqrt(max(0, 1-(px/.47)**2))
        for i in range(5):
            a, b = -.46+i*.184+.005, -.46+(i+1)*.184-.005
            prism('Walnut', [(a, .02), (b, .02), (b, top(b*.985)), (a, top(a*.985))], .03, .085+rng.uniform(0, .012), .014, vary((.72, .98, .95), .16))
        for hy in (.42, 1.10):
            beam('Wrought', (-.44, hy, .105), (.22, hy+.01, .105), .055, .03, ch=0)
            lathe_pt = (.24, hy+.01, .105)
            with at(*lathe_pt, rx=pi/2): lathe('Wrought', [(-.01, .05), (.02, .035)], 6)
        with at(.33, .74, .10, rx=pi/2): lathe('Orichalcum', [(0, .03), (.03, .025), (.05, .05), (.085, .04)], 8)
        with at(0, 1.33, .06): window(.22, .22, True, 'Wrought', .035, .06, 2, 1, False)
        surround('Cornice', path, .19, -.12, .17, .03, .03, ((1, .95, 1), (.86, .8, .95), (.9, .97, .88)), split_legs=3)
        prism('Cornice', [(-.10, 1.60), (.10, 1.60), (.14, 1.90), (-.14, 1.90)], -.05, .24, .03, (1, .97, 1))
        with at(0, 1.70, .245, s=.75): crescent(.075, .3, 8)
        block('Porphyry', 0, 0, .36, 1.36, .10, .52, .03, (1, .95, 1), jit=.03)
        for i, (sx, sz, r) in enumerate(((.05, .92, .26), (-.12, 1.40, .22))):
            with at(sx, 0, sz): lathe('Porphyry', [(0, r), (.035, r*.98), (.05, r*.86)], 7, rng.random(), tint=vary(WHITE, .15))
    # lantern on a curled bracket by the door
    with at(-.12, 1.72, zf-.04):
        tube('Wrought', [(0, 0, 0), (0, .10, .14), (0, .08, .30), (0, .0, .32)], .018, 5)
        with at(0, .02, .31): lantern(.72, .03)
    # windows and boxes
    with at(.88, 1.24, D+.02):
        window(.88, .72, False, cols=4, rows=3)
        with at(0, -.05, .16): flower_box(1.12, .2, 9)
        for s in (-1, 1):                                # shutters
            with at(s*.54, -.03, .06, ry=-s*.30):
                for k in range(2): prism('Walnut', quad(s*(.075+.135*k), .39, .128, .80), 0, .045, .012, vary((.62, .82, 1), .1))
                beam('Walnut', (s*.01, .62, .055), (s*.27, .62, .055), .05, .03, ch=0, tint=(.6, .8, .95))
                beam('Walnut', (s*.01, .16, .055), (s*.27, .16, .055), .05, .03, ch=0, tint=(.6, .8, .95))
    with at(0, 2.52, D+.02):
        window(.60, .80, True, cols=2, rows=3)
        with at(0, -.05, .15): flower_box(.78, .17, 6)
    for a, off, x, w in ((pi/2, W, -.86, .62), (-pi/2, W, 0, .80)):
        with at(ry=a), at(x if a > 0 else 0, 1.26, off+.02):
            window(w, .60, False, cols=2, rows=2)
            with at(0, -.05, .15): flower_box(w+.2, .18, 6)
    with at(ry=pi), at(0, 2.60, D+.02): window(.50, .50, True, cols=2, rows=2)
    with at(ry=pi), at(-.6, 1.28, D+.02): window(.70, .62, False, cols=2, rows=2)
    # drying herbs under the front eave
    for i, hx in enumerate((-1.62, -1.30, .30, 1.58)):
        t = V((hx, 2.04 if abs(hx) > 1 else 2.02, D+.20))
        tube('Tint', [t, t-V((0, .13, 0))], .008, 3, hexc('cbb089'), (0, 0))
        for _ in range(9):
            a = rng.random()*tau
            leaf(t-V((0, .11, 0)), (cos(a)*.45, -1, sin(a)*.45), (cos(a), .2, sin(a)), rng.uniform(.17, .27), .06,
                 vary((LEAF[1], hexc('b48be0'), hexc('d8a35a'), LEAF[2])[i]))
    # hanging sign: a gold leaf on a slice of wood
    with at(-1.72, 1.80, D+.12):
        beam('Walnut', (0, 0, -.05), (0, .02, .62), .07, .07, (0, 1, 0), tint=(1, .84, .76))
        for dz in (.26, .52): tube('Wrought', [(0, 0, dz), (0, -.13, dz)], .009, 3, caps=(0, 0))
        with at(0, -.33, .39, ry=-pi/2, rz=.06):
            prism('Walnut', [(.23*cos(i*tau/8+.39), .19*sin(i*tau/8+.39)) for i in range(8)], -.03, .03, .015, (1, .8, .7), back=True)
            for k in (-1, 1):
                face('Orichalcum', [(0, -.12, .036*k), (.085, .0, .036*k), (0, .13, .045*k), (-.085, .0, .036*k)])
    # potted herbs, boulders and mushrooms at the foot of the walls
    for px, pz, r in ((.42, D+.42, .15), (1.02, D+.46, .19), (1.46, D+.40, .13)):
        with at(px, 0, pz):
            lathe('Tint', [(0, r*.7), (r*1.3, r), (r*1.32, r*1.14), (r*1.6, r*1.12), (r*1.45, r*.9)], 8, tint=vary(hexc('b5624f'), .2))
        tuft((px, r*1.4, pz), 11, r*1.7, r*.6, .75)
        if r > .14:
            for _ in range(3): bloom((px+rng.uniform(-r, r), r*2.4+rng.uniform(0, .08), pz+rng.uniform(0, r)), (rng.uniform(-.5, .5), .8, .8), .06, rng.choice(BLOOM))
    for px, pz, r in ((-1.9, D+.16, .22), (2.0, D+.10, .20), (-2.02, .5, .2), (-2.0, -1.5, .26), (1.95, -1.75, .24)):
        rock('Cobble', px, 0, pz, r, r*1.0, tint=vary((1, .97, 1), .15)); moss(px, r*.86, pz, r*.62, .06)
    for px, pz, h in ((-1.55, D+.34, .26), (-1.70, D+.42, .17), (2.18, .30, .24), (2.27, .44, .16)):
        with at(px, 0, pz, rz=rng.uniform(-.15, .15)), smooth():
            lathe('Tint', [(0, .035), (h*.7, .026)], 5, tint=hexc('f0dcd8'), caps=(0, 0))
            lathe('Tint', [(h*.62, .10*h/.24), (h*.72, .125*h/.24), (h*.95, .075*h/.24), (h*1.04, .01)], 8, tint=hexc('8a5bff'))
        for _ in range(3):
            a = rng.random()*tau
            with at(px+.075*h/.24*cos(a), h*.86, pz+.075*h/.24*sin(a)): rock('Runelight', 0, 0, 0, .014, .012)
    for i in range(16):                                  # ivy up the west corner
        yy = .15+i*.115
        for _ in range(2):
            leaf((-W-.14+rng.uniform(-.02, .25), yy+rng.uniform(-.05, .05), D+.14), (rng.uniform(-1, 1), rng.uniform(-.7, .4), .35), (0, 0, 1), .15, .12, vary(rng.choice(LEAF)))

# ---------------------------------------------------------------- 2. wayfarer pavilion tent
def tent():
    A, B = 1.52, 1.40                                    # pole half spacing
    OA, OB = 1.64, 1.52                                  # canopy rim
    cor = [(-1, 1), (1, 1), (1, -1), (-1, -1)]           # front-left, front-right, ...
    def rim(t):
        i = int(t) % 4; u = t-int(t); a, b = cor[i], cor[(i+1) % 4]
        x = (a[0]+(b[0]-a[0])*u); z = (a[1]+(b[1]-a[1])*u); pull = 1-.05*sin(pi*u)
        return V((x*OA*pull, 2.02-.13*sin(pi*u), z*OB*pull)), u
    def canopy(t, r):
        p, u = rim(t)
        y = p.y+(2.70-p.y)*(1-r)**1.75-.09*sin(pi*u)*sin(pi*r)
        return V((p.x*r, y, p.z*r))
    N = 12
    dye = lambda t: INDIGO if int(t*N/3) % 2 else INDIGO2
    with smooth():
        for j in range(6):
            r0, r1 = [.035+.965*(k/6)**.85 for k in (j, j+1)]
            for i in range(4*N):
                a, b = i/N, (i+1)/N
                face('Tint', [canopy(a, r1), canopy(b, r1), canopy(b, r0), canopy(a, r0)], tint=dye((i+.5)/N))
    with smooth():                                       # lining, so the roof has thickness from inside
        for i in range(4*N//2):
            a, b = i*2/N, (i+1)*2/N
            for r0, r1 in ((.05, .5), (.5, .985)):
                q = [canopy(b, r1), canopy(a, r1), canopy(a, r0), canopy(b, r0)]
                face('Tint', [p-V((0, .035, 0)) for p in q], tint=hexc('7a4fa8'))
    # scalloped valance with a gold hem
    hem = []
    for i in range(4*N*2):
        t = i/(2*N); p, u = rim(t); k = abs(sin(pi*u*6))
        o = V((p.x, 0, p.z)).normalized()
        hem.append((p, p+o*(.03+.02*sin(u*37))-V((0, .15+.11*k, 0))))
    with smooth():
        for i in range(len(hem)):
            (a, c), (b, d) = hem[i], hem[(i+1) % len(hem)]
            face('Tint', [c, d, b, a], tint=INDIGO2 if int(i/4) % 2 else INDIGO)
    ring_ = [h[1] for h in hem]
    for i in range(len(ring_)): tube('Orichalcum', [ring_[i], ring_[(i+1) % len(ring_)]], .015, 3, caps=(0, 0))
    top = [rim(i/6)[0]+V((0, .012, 0)) for i in range(24)]
    for i in range(24): tube('Orichalcum', [top[i], top[(i+1) % 24]], .022, 4, caps=(0, 0))
    for k in range(4):                                   # hip piping
        tube('Orichalcum', [canopy(k+.0001, r)+V((0, .012, 0)) for r in (1, .8, .6, .4, .22, .05)], .018, 4, caps=(0, 0))
    # embroidered moons and stars, floated just off the cloth
    def patch(t, r, size, moon):
        p = canopy(t, r); du = canopy(t+.04, r)-canopy(t-.04, r); dv = canopy(t, r-.05)-canopy(t, r+.05)
        n = du.cross(dv); n = n if n.y > 0 else -n
        with at(m=frame(p+n.normalized()*.03, dv, n)):
            if moon:
                with at(0, -size, 0): crescent(size, .10, 8)
            else:
                pts = [((size if i % 2 == 0 else size*.38)*sin(i*pi/4), (size if i % 2 == 0 else size*.38)*cos(i*pi/4), 0) for i in range(8)]
                for i in range(8): face('Orichalcum', [(0, 0, .015), pts[i], pts[(i+1) % 8]], away=(0, 0, -1))
    for k in range(4):
        patch(k+.5, .62, .15, True)
        for du, r, s in ((.27, .80, .06), (.73, .80, .06), (.36, .47, .045), (.64, .47, .045)): patch(k+du, r, s, False)
    # carved poles
    lean = {}
    for x, z in cor:
        with at(x*A, 0, z*B, rz=-x*.012):
            lathe('Porphyry', [(0, .16), (.09, .155), (.13, .11)], 8, tint=(1, .96, 1))
            rs = [ring(r, 6, y, turn) for y, r, turn in ((.12, .075, 0), (.30, .062, .5), (.60, .060, 1.4), (.95, .058, 2.4), (1.35, .056, 3.5), (1.75, .058, 4.6), (2.12, .062, 5.5))]
            loft('Walnut', rs, (0, 1), (1, .86, .72))
            for y in (.17, 1.02, 1.80): lathe('Orichalcum', [(y, .068), (y+.02, .088), (y+.05, .088), (y+.07, .068)], 8, caps=(0, 0))
            lathe('Orichalcum', [(2.10, .07), (2.14, .095), (2.19, .055), (2.24, .03)], 8)
            with at(0, 2.225, 0): crescent(.105, .22, 9)
    # apex: vent collar and the tall finial
    lathe('Orichalcum', [(2.60, .15), (2.68, .115), (2.72, .07), (2.755, .085), (2.79, .03)], 8)
    with at(0, 2.775, 0): crescent(.115, .22, 10)
    # pleated walls on three sides
    def wall(a, b, inward):
        a, b = V(a), V(b); L = (b-a).length; n = (b-a).normalized().cross(V((0, 1, 0)))
        def fn(u, v):
            p = a.lerp(b, u); k = 1-v
            return p+V((0, .02+1.92*v-.10*sin(pi*u)*v, 0))+n*((.022+.05*k)*sin(u*L*11+1.4*sin(3*v))+.07*k)
        with smooth(): skin('Tint', fn, int(L*9.5), 3, lambda u, v: INDIGO if int(u*6) % 2 else shade(INDIGO2, .92))
        for i in range(10):
            p, q = fn(i/10, 0), fn((i+1)/10, 0)
            tube('Orichalcum', [p+V((0, .05, 0)), q+V((0, .05, 0))], .017, 3, caps=(0, 0))
    wall((A, 0, B), (A, 0, -B), -1); wall((A, 0, -B), (-A, 0, -B), -1); wall((-A, 0, -B), (-A, 0, B), -1)
    # rolled-back door flaps, tied to the poles
    for s in (-1, 1):
        def flap(u, v):
            y = .03+1.86*v; tie = .98
            w = .20+1.05*max(0, (y-tie)/(1.89-tie))**1.6 if y > tie else .20+.24*((tie-y)/tie)**1.3
            x = s*(A-.06)-s*u*w
            f = .055*sin(u*17)*(.45+.55*min(1, w))+.05
            return (x, y, B+f+.04*(1-abs(y-tie)/tie))
        with smooth(): skin('Tint', flap, 12, 9, lambda u, v: hexc('6a4fd0') if u > .82 else INDIGO)
        for i in range(9): tube('Orichalcum', [flap(1, i/9), flap(1, (i+1)/9)], .016, 3, caps=(0, 0))
        with at(s*(A-.13), .98, B+.05):
            lathe('Orichalcum', [(-.045, .135), (0, .155), (.045, .135)], 8, caps=(0, 0))
            tuft((s*-.02, -.05, .13), 5, .16, .01, -1.0, [hexc('ffc24a')])
    # guy ropes and pegs
    for x, z in cor:
        a, b = V((x*A, 2.10, z*B)), V((x*1.86, .06, z*(B+.42)))
        tube('Tint', [a, a.lerp(b, .5)-V((0, .05, 0)), b], .013, 3, hexc('d9bf93'), (0, 0))
        beam('Walnut', b+V((-x*.03, .10, -z*.03)), b+V((x*.02, -.06, z*.02)), .05, .05, ch=0, tint=(1, .85, .7))
    # inside: rug, chests, bedroll, books
    for r, c, h in ((1, WINE, .022), (.84, hexc('ffc35a'), .027), (.77, hexc('59309c'), .032)):
        face('Tint', [(1.18*r*sin(i*pi/8+pi/16), h, -.02+1.05*r*cos(i*pi/8+pi/16)) for i in range(16)], tint=c, away=(0, -1, 0))
    def chest(x, y, z, w, h, d, ry, tint):
        with at(x, y, z, ry=ry):
            block('Walnut', 0, 0, 0, w, h*.62, d, .01, tint)
            rs = [[(sx*w/2, h*.62+.36*h*sin(k*pi/5), -d/2*cos(k*pi/5)) for k in range(6)] for sx in (-1, 1)]
            loft('Walnut', rs, (1, 1), shade(tint, .92))
            for bx in (-.36, .36):
                for sx in (0,):
                    pts = [(bx*w, .0, d/2+.008), (bx*w, h*.62, d/2+.008)]+[(bx*w, h*.62+.38*h*sin(k*pi/5), d/2*1.03*cos(k*pi/5)) for k in range(1, 5)]
                    for a, b in zip(pts, pts[1:]): beam('Orichalcum', a, b, .05, .018, (0, .3, 1), ch=0, caps=(0, 0))
            block('Orichalcum', 0, h*.48, d/2+.012, .10, .13, .03, .01)
    chest(-.66, .02, -.66, .92, .50, .56, .16, (1, .72, .62))
    chest(-.70, .50, -.68, .68, .40, .46, -.10, (.72, .72, 1))
    chest(.10, .02, -.86, .60, .38, .42, -.25, (.8, 1, .85))
    with at(.86, .13, -.25, rx=pi/2, rz=.0), smooth():
        lathe('Tint', [(-.45, .10), (-.44, .135), (.44, .135), (.45, .10)], 9, tint=WINE, caps=(1, 1))
    for i, c in enumerate(('c0563f', '3f8fae', 'e0b45a')): block('Tint', .12+.02*i, .40+.055*i, -.86, .30, .05, .22, .006, hexc(c), .3*i)
    with at(0, 1.93, .50): lantern(1.05, .10)
    tube('Walnut', [(-A, 1.90, .50), (0, 1.93, .50), (A, 1.90, .50)], .03, 5, (1, .85, .7), (0, 0))
    # travel gear outside
    with at(1.30, 0, B+.36, s=.95): lantern(.92)
    rock('Cobble', -1.22, 0, B+.36, .13, .13); rock('Cobble', -1.42, 0, B+.30, .10, .09)
    tube('Bark', [(-1.18, 0, B+.34), (-1.30, .95, B+.17), (-1.36, 1.42, B+.10)], [.032, .028, .034], 5, (1, .85, .7))
    with at(-1.36, 1.40, B+.10):                         # a staff left leaning by the door
        rock('Runelight', 0, .02, 0, .055, .17)
        for a in range(3): tube('Bark', [(0, 0, 0), (.08*cos(a*2.1), .08, .08*sin(a*2.1)), (.05*cos(a*2.1), .19, .05*sin(a*2.1))], [.02, .016, .006], 4, caps=(0, 0))

# ---------------------------------------------------------------- 3. watchtower ruin
def tower():
    CX = -.42
    def R(y): return 1.13+.30*math.exp(-y/.75)+(.15 if y > 4.55 else 0)
    def crown(a):                                        # broken silhouette, highest at the back left
        a = (a+pi) % tau-pi
        h = 4.75+.95*cos(a+.95)+.32*sin(3*a+.6)+.18*sin(7*a)
        return max(3.7, min(5.55, h))
    ST = 14; H = .355; rows = 16
    front = lambda a: abs((a+pi) % tau-pi)
    slits = [(-.62, 2.95), (.80, 3.75), (2.6, 2.4), (-1.9, 1.7)]
    side_a = pi/2                                        # doorway onto the stair landing
    with at(CX, 0, 0):
        # mortar core and inner wall
        def core(u, v):
            a = u*tau; y = v*3.72
            return (sin(a)*(R(y)-.10), y, cos(a)*(R(y)-.10))
        skin('Tint', core, 28, 5, hexc('3a2c50'))
        for i in range(ST*2):
            a, b = i*tau/28, (i+1)*tau/28; y1 = crown((a+b)/2)-.12
            q = [(sin(t)*.84, y, cos(t)*.84) for t, y in ((b, 3.55), (a, 3.55), (a, y1), (b, y1))]
            face('Ashlar', q, tint=(.72, .7, .85))
        for r in range(rows):
            y0 = r*H; yc = y0+H/2; high = y0 > 3.3
            for i in range(ST):
                a = (i+(.5 if r % 2 else 0))*tau/ST+.05*sin(r*2.1); w = tau/ST
                if yc > crown(a)+rng.uniform(-.10, .10): continue
                if front(a) < .38 and y0 < 1.98: continue
                if front(a) < .52 and y0 < 1.4: continue
                if front(a-side_a) < .36 and 1.95 < y0 < 3.7: continue
                if any(front(a-s) < .20 and abs(yc-sy-.35) < .42 for s, sy in slits): continue
                if y0 > 4.95 and i % 3 == 1: continue    # crenels
                rad = R(yc); half = rad*math.tan(w/2)
                m = rng.choice(('Ashlar', 'Ashlar', 'Porphyry', 'Cornice'))
                t = vary((1, .97, 1) if rng.random() > .13 else (.72, 1, .70), .24)
                with at(sin(a)*rad, yc, cos(a)*rad, ry=a):
                    prism(m, quad(0, 0, 2*half-.028, H-.026), -.34 if high else -.14, rng.uniform(-.015, .05), .035, t,
                          sides=True, back=high, jit=.012)
        # corbel ring under the parapet
        for i in range(ST):
            a = i*tau/ST
            if crown(a) < 4.75: continue
            with at(sin(a)*1.10, 4.28, cos(a)*1.10, ry=a):
                loft('Cornice', [[(-.09, y, -.05), (.09, y, -.05), (.09, y, d), (-.09, y, d)] for y, d in ((0, .04), (.14, .10), (.30, .25))], (1, 1), vary((1, .95, 1), .15))
        # lookout floor
        for i in range(7):
            x = -.78+i*.26; hz = sqrt(max(0, .86**2-x*x))
            if i == 5: hz *= .45
            beam('Walnut', (x, 3.98, -hz), (x, 3.98+rng.uniform(-.02, .02), hz), .24, .06, (0, 1, 0), ch=0, tint=vary((1, .85, .75), .2))
        # gothic entry
        with at(0, 0, 1.17):
            path = arch_path(.98, 1.18, .55, 8, .55)
            face('Tint', [(x, y, -.16) for x, y in path], tint=hexc('1c1230'), away=(0, 1, -1))
            surround('Cornice', path, .25, -.32, .27, .04, .05, ((1, .96, 1), (.85, .8, 1), (.8, 1, .8)), split_legs=3)
            prism('Cornice', [(-.12, 1.90), (.12, 1.90), (.17, 2.28), (-.17, 2.28)], -.2, .33, .04)
            with at(0, 2.02, .335): crescent(.085, .3, 8)
            for x in (-.33, -.11, .11, .33):             # half-raised portcullis
                e = .62+.05*rng.random()
                beam('Wrought', (x, e, -.02), (x, 1.8-abs(x)*.6, -.02), .055, .05, ch=0)
                loft('Wrought', [[(x-.03, e, .005), (x+.03, e, .005), (x+.03, e, -.045), (x-.03, e, -.045)], [(x, e-.13, -.02)]*4], (0, 0))
            for y in (.80, 1.14, 1.46): beam('Wrought', (-.48, y, .01), (.48, y, .01), .05, .035, ch=0, caps=(0, 0))
            with at(0, 1.18, -.12): lantern(.5, .05)
            block('Porphyry', 0, 0, .30, 1.55, .12, .50, .035, jit=.03)
            block('Porphyry', .05, 0, .62, 1.75, .06, .36, .02, jit=.04, tint=(.8, 1, .8))
        # tattered crescent banner
        a = -.62
        for s in slits:
            with at(sin(s[0])*(R(s[1])-.02), s[1], cos(s[0])*(R(s[1])-.02), ry=s[0]):
                window(.20, .62, True, 'Cornice', .12, .10, 1, 3, True, .8, (1, .95, 1))
        with at(sin(.12)*1.16, 3.72, cos(.12)*1.16, ry=.12):
            beam('Walnut', (-.42, 0, .14), (.42, .02, .14), .06, .06, tint=(1, .8, .7))
            for s in (-1, 1):
                with at(s*.44, .01, .14, rz=s*pi/2*-1): lathe('Orichalcum', [(-.03, .03), (.0, .05), (.06, .01)], 6)
                tube('Wrought', [(s*.3, 0, .14), (s*.3, .03, -.05)], .02, 4, caps=(0, 0))
            tail = [.95, .80, 1.08, .92, 1.16, .86, 1.0, .72, .90]
            def cloth(u, v):
                l = tail[round(u*8)]
                return ((u-.5)*.70, -v*l, .16+.05*sin(u*8+3*v)*v+.03*v)
            with smooth(): skin('Tint', cloth, 8, 5, lambda u, v: WINE if .12 < u < .88 else hexc('e2a640'), .012)
            with at(0, -.60, .245): crescent(.15, .12, 10)
        # stepped buttresses
        for a, k in ((-pi/2+.12, 1), (pi+.35, 1.15), (-.95, .72)):
            with at(sin(a)*1.10, 0, cos(a)*1.10, ry=a):
                y = 0
                for h, d, w in ((.55*k, .40, .50), (.62*k, .30, .44), (.60*k, .20, .38)):
                    loft('Ashlar', [[(sx*w/2, yy, dd) for sx, dd in ((-1, -.1), (1, -.1), (1, e), (-1, e))] for yy, e in ((y, d), (y+h, d), (y+h+.16, d-.13))], (0, 1), vary((1, .97, 1), .15))
                    moss(0, y+h+.05, d-.03, .12, .05); y += h
        # signal brazier on the front-left parapet
        a = -.55; br = 1.12
        with at(sin(a)*br, crown(a)-.10, cos(a)*br, ry=a):
            block('Cornice', 0, -.05, -.03, .54, .16, .50, .035, (1, .96, 1))
            for i in range(3):
                t = i*tau/3
                tube('Wrought', [(.17*sin(t), .10, .17*cos(t)), (.07*sin(t), .24, .07*cos(t)), (.20*sin(t), .43, .20*cos(t))], .022, 4)
            lathe('Wrought', [(.22, .06), (.27, .18), (.40, .29), (.46, .30), (.45, .25), (.38, .20)], 9)
            lathe('Orichalcum', [(.395, .295), (.415, .312), (.44, .305)], 9, caps=(0, 0))
            for i in range(7): rock('Coals', .15*sin(i*2.4)*(i > 0), .38, .15*cos(i*2.4)*(i > 0), .07, .10)
            for (fx, fz, h, r, m) in ((0, 0, .56, .15, 'Coals'), (.10, .05, .36, .09, 'Coals'), (-.10, .04, .42, .09, 'Coals'), (.01, .12, .34, .08, 'Honey'), (-.02, -.02, .44, .10, 'Honey')):
                with at(fx, .40, fz), smooth():
                    loft(m, [[(x+.05*sin(yy*7+fx*20)*yy/h, yy, z) for x, _, z in ring(rr, 5)] for yy, rr in ((0, r*.7), (h*.28, r), (h*.62, r*.55), (h, .004))], (0, 0))
    # timber stair along the east flank, up to the landing door
    LY = 2.16; x0, x1 = 1.02, 1.82; xm = (x0+x1)/2
    wood = (1, .84, .74)
    n = 9; zs, ze = 1.92, .42
    for i in range(n):
        t = (i+.5)/n
        beam('Walnut', (x0-.02, LY*(i+1)/(n+1), zs+(ze-zs)*t), (x1+.02, LY*(i+1)/(n+1)+rng.uniform(-.015, .015), zs+(ze-zs)*t), .23, .06, (0, 1, 0), tint=vary(wood, .2))
    for x in (x0+.02, x1-.02): beam('Walnut', (x, .0, zs+.10), (x, LY-.09, ze-.02), .20, .07, (1, 0, 0), tint=shade(wood, .85))
    for i in range(5):
        z = ze-.14-i*.215
        beam('Walnut', (x0-.36, LY, z), (x1+.05, LY+rng.uniform(-.015, .015), z), .20, .065, (0, 1, 0), tint=vary(wood, .2))
    zb = ze-.14-4*.215
    for z in (ze-.10, zb):
        beam('Walnut', (x0-.30, LY-.10, z), (x1+.04, LY-.10, z), .12, .12, (0, 1, 0), tint=shade(wood, .85))
        beam('Bark', (x1-.06, 0, z+.02), (x1-.05, LY+.88, z), .14, .14, seg=4, wob=.10, bow=(.02, 0), tint=(1, .88, .8))
        with at(x1-.05, LY+.88, z): lathe('Orichalcum', [(0, .05), (.03, .07), (.09, .045), (.13, .01)], 6)
        beam('Walnut', (x1-.08, 1.35, z), (x0-.1, LY-.14, z), .09, .09, seg=2, bow=(.05, 0), tint=shade(wood, .9))
        rock('Cobble', x1-.05, 0, z+.02, .17, .14)
    beam('Walnut', (x1-.05, .55, ze-.10), (x1-.05, LY-.15, zb), .08, .06, (1, 0, 0), tint=shade(wood, .85))
    beam('Bark', (x1-.05, 0, zs+.02), (x1-.05, 1.05, zs+.02), .12, .12, seg=2, wob=.1, tint=(1, .88, .8))
    for h in (.45, .80):
        beam('Walnut', (x1-.05, h+.02, zs), (x1-.05, LY+h, ze-.10), .07, .06, (1, 0, 0), tint=wood)
        beam('Walnut', (x1-.05, LY+h, ze-.08), (x1-.05, LY+h-(.10 if h < .5 else 0), zb-.02), .07, .06, (1, 0, 0), tint=wood)
        beam('Walnut', (x1-.03, LY+h, zb), (x0-.02, LY+h, zb), .07, .06, tint=wood)
    with at(x1-.05, 1.16, zs+.02): lantern(.62)
    with at(CX+1.12, LY+.03, 0, ry=pi/2):                # landing doorway, lit from within
        path = arch_path(.62, .92, .34, 6, .5)
        face('Honey', [(x, y, -.03) for x, y in path], [(x/.62+.5, y/1.4) for x, y in path], away=(0, .6, -1))
        surround('Cornice', path, .16, -.25, .13, .03, .03, ((1, .96, 1), (.85, .8, 1)), split_legs=2)
        for i in range(3):                               # door left ajar
            with at(-.31, 0, .02, ry=-.85): prism('Walnut', quad(.10+i*.185, .52+.05*(i < 2), .175, 1.02+.1*(i < 2)), 0, .05, .012, vary((.75, .75, 1), .12))
    # fallen masonry, moss and ivy
    for x, z, s in ((-1.62, 1.18, .36), (-1.25, 1.50, .28), (-1.70, 1.52, .20), (.62, 1.72, .26), (-1.55, -1.10, .34), (.55, -1.42, .30), (.95, -1.20, .22), (-.95, 1.72, .18)):
        with at(x, 0, z, rz=rng.uniform(-.35, .35), ry=rng.random()*3): block(rng.choice(('Ashlar', 'Porphyry', 'Cornice')), 0, -.05, 0, s*1.25, s*.8, s, .035, vary(WHITE, .15), jit=.02)
        if s > .25: moss(x, s*.66, z, s*.45, .05)
    for i in range(54):
        a = -1.05+rng.gauss(0, .17)+.25*sin(i*.3); y = rng.random()**1.3*3.6
        rr = R(y)+.08
        leaf((CX+sin(a)*rr, y, cos(a)*rr), (cos(a)*rng.uniform(-1, 1)+sin(a)*.3, rng.uniform(-1, .3), -sin(a)*rng.uniform(-1, 1)+cos(a)*.3), (sin(a), .2, cos(a)), .19, .15, vary(rng.choice(LEAF)))
    for x, z in ((-1.4, 1.35), (.35, 1.55), (1.45, -.95), (-1.75, -.2)): tuft((x, 0, z), 8, .26, .10, 1.0)

# ---------------------------------------------------------------- 4. moonlit shrine gazebo
def gazebo():
    K = 1/cos(pi/8)                                      # apothem to corner radius
    def octa(ap, y): return [(ap*K*sin(i*pi/4+pi/8), y, ap*K*cos(i*pi/4+pi/8)) for i in range(8)]
    # stepped plinth: individual kerb stones over cobble risers
    for ap, y, n in ((2.20, 0, 5), (1.97, .16, 4), (1.74, .32, 4)):
        loft('Cobble', [octa(ap-.05, y), octa(ap-.05, y+.10)], (0, 0))
        for i in range(8):
            with at(ry=i*pi/4):
                L = 2*ap*math.tan(pi/8); d = .30
                for k in range(n):
                    a, b = -L/2+L*k/n+.006, -L/2+L*(k+1)/n-.006
                    ia = max(-L/2+d*math.tan(pi/8), a) if k == 0 else a
                    ib = min(L/2-d*math.tan(pi/8), b) if k == n-1 else b
                    m = 'Cobble' if rng.random() < .45 else 'Cornice'
                    with at(0, y, ap, rx=-pi/2):         # local Z is up, local Y runs inwards
                        prism(m, [(a, 0), (b, 0), (ib, d), (ia, d)], .0, .16, .022, vary((1, .97, 1) if rng.random() > .15 else (.75, 1, .72), .18))
    floor = .480
    pts = octa(1.50, floor-.012)
    for i in range(8):
        a, b = V(pts[i]), V(pts[(i+1) % 8]); o = V((0, floor-.012, 0))
        for k0, k1 in ((.0, .34), (.34, .67), (.67, 1)):
            if k0 == 0: face('Porphyry', [o, o.lerp(a, k1), o.lerp(b, k1)], tint=(.80, .78, 1), away=(0, -1, 0))
            else: face('Porphyry', [o.lerp(a, k0), o.lerp(a, k1), o.lerp(b, k1), o.lerp(b, k0)], tint=(.80, .78, 1), away=(0, -1, 0))
    # starlight medallion
    def inlay(m, r0, r1, h, n=32):
        A, B_ = ring(r0, n, floor+h), ring(r1, n, floor+h)
        for i in range(n): face(m, [A[i], B_[i], B_[(i+1) % n], A[(i+1) % n]], away=(0, -1, 0))
    lathe('Tint', [(floor-.02, 1.06), (floor+.012, 1.05)], 32, tint=hexc('2b2a78'), caps=(0, 1))
    inlay('Orichalcum', .98, 1.05, .016); inlay('Runelight', .86, .89, .016); inlay('Orichalcum', .40, .43, .016, 24)
    for i in range(16):                                  # compass star, faceted
        a = i*tau/16; r = (.84 if i % 4 == 0 else .62 if i % 2 == 0 else .40); w = .20
        p = lambda d, t, h: (d*sin(t), floor+h, d*cos(t))
        for s, m in ((1, 'Orichalcum'), (-1, 'Runelight')):
            face(m, [p(0, 0, .05), p(r, a, .018), p(w, a+s*pi/16*(1 if i % 2 else 1), .020)], away=(0, -1, 0))
    for i in range(8):                                   # moon phases between the star points
        a = i*pi/4+pi/8
        with at(.73*sin(a), floor+.018, .73*cos(a), ry=a+pi, rx=-pi/2), at(0, -.06): crescent(.06, .10, 6, 'Runelight')
    # pillars
    CR = 1.66
    for i in range(8):
        a = i*pi/4+pi/8
        with at(CR*sin(a), floor, CR*cos(a), ry=a):
            block('Cornice', 0, 0, 0, .36, .15, .36, .025, vary((1, .97, 1), .1))
            lathe('Cornice', [(.15, .155), (.20, .155), (.25, .115), (.28, .10)], 8, pi/8, caps=(0, 0))
            with smooth():
                loft('Porphyry', [ring(r, 8, y, pi/8+t) for y, r, t in ((.27, .098, 0), (.70, .100, .35), (1.15, .094, .75), (1.62, .084, 1.15))], (0, 0), (1, .97, 1))
            lathe('Orichalcum', [(.30, .105), (.325, .125), (.35, .105)], 8, pi/8, caps=(0, 0))
            lathe('Orichalcum', [(1.56, .092), (1.585, .115), (1.61, .092)], 8, pi/8, caps=(0, 0))
            lathe('Cornice', [(1.60, .09), (1.70, .13), (1.76, .185), (1.80, .185)], 8, pi/8, tint=(1, .96, 1))
            block('Cornice', 0, 1.80, 0, .36, .10, .36, .02, (1, .96, 1), bottom=True)
            with at(0, 1.30, .10): crescent(.05, .25, 6)
    # pointed arches and entablature
    AP = CR/K; L = 2*CR*sin(pi/8); base = floor+1.90
    for i in range(8):
        with at(ry=i*pi/4), at(0, 0, AP):
            seg = 8; w = L-.24
            low = [(x, base-.36+.36*(1-abs(2*k/seg-1)**2.1)+.05*(1-abs(2*k/seg-1))**2) for k, x in ((k, -w/2+w*k/seg) for k in range(seg+1))]
            for (xa, ya), (xb, yb) in zip(low, low[1:]):
                yt = base+.14
                face('Cornice', [(xa, ya, .10), (xb, yb, .10), (xb, yt, .10), (xa, yt, .10)], tint=(1, .95, 1))
                face('Cornice', [(xb, yb, -.10), (xa, ya, -.10), (xa, yt, -.10), (xb, yt, -.10)], tint=(.9, .86, 1))
                face('Cornice', [(xb, yb, .10), (xa, ya, .10), (xa, ya, -.10), (xb, yb, -.10)], tint=(.9, .86, 1))
                tube('Orichalcum', [(xa, ya+.035, .105), (xb, yb+.035, .105)], .014, 3, caps=(0, 0))
            bw = L/2+.10
            beam('Cornice', (-bw, base+.18, .02), (bw, base+.18, .02), .13, .34, ch=.25, tint=(1, .96, 1))
            if i not in (0, 1, 7):                       # low balustrade; the front three bays stay open
                beam('Cornice', (-L/2+.12, floor+.52, 0), (L/2-.12, floor+.52, 0), .09, .16, tint=(1, .96, 1))
                for k in range(4):
                    with at(-L/2+.30+k*(L-.60)/3, floor, 0): lathe('Porphyry', [(0, .055), (.10, .04), (.24, .065), (.40, .035), (.48, .055)], 6, caps=(0, 0))
            else:
                with at(0, base-.02, 0): lantern(.55, .06, 'Honey')
    # ogee cupola in fishscale slate
    E = base+.22; TOP = 3.74
    prof = [(0, 2.12), (.08, 1.96), (.22, 1.70), (.42, 1.36), (.66, 1.02), (.90, .70), (1.08, .44), (1.20, .26), (TOP-E, .16)]
    Ls = [0]
    for (y0, r0), (y1, r1) in zip(prof, prof[1:]): Ls.append(Ls[-1]+math.hypot(y1-y0, r1-r0))
    def slope(d):
        for i in range(len(prof)-1):
            if d <= Ls[i+1] or i == len(prof)-2:
                t = (d-Ls[i])/(Ls[i+1]-Ls[i])
                return E+prof[i][0]+(prof[i+1][0]-prof[i][0])*t, prof[i][1]+(prof[i+1][1]-prof[i][1])*t
    loft('Tint', [octa(r-.035, E+y-.02) for y, r in prof], (0, 0), hexc('35245c'))
    loft('Tint', [octa(2.06, E-.035), octa(1.45, E+.16), octa(.5, E+.55), octa(.02, E+.70)], (0, 0), hexc('403a9a'))
    NR = 9
    for j in range(NR):
        d = Ls[-1]*j/NR; y, r = slope(d); y2, r2 = slope(d+.08)
        side = 2*r*math.tan(pi/8); c = max(1, round(side/.33)); w = side/c
        for i in range(8):
            with at(ry=i*pi/4):
                up = V((0, y2-y, r2-r)); n = V((0, r-r2, y2-y))
                for k in range(c+(j % 2)):
                    x = -side/2+w*(k+(.5 if j % 2 == 0 else 0)); ww = w
                    if j % 2 and k in (0, c):
                        ww = w*.52; x += w*.25*(1 if k == 0 else -1)
                    shingle(V((x, y, r))-up.normalized()*.02, up, n, ww*.99, Ls[-1]/NR*1.42, .042, slate_tint(.05))
    for i in range(8):
        a = i*pi/4+pi/8
        path = [V((sin(a)*(r*K+.02), E+y+.045, cos(a)*(r*K+.02))) for y, r in prof[::1]]
        tube('Cornice', path, [.06, .058, .055, .052, .048, .044, .04, .036, .034], 5, (1, .95, 1))
        with at(*path[0], ry=a):
            tube('Orichalcum', [(0, -.02, -.04), (0, .0, .07), (0, .09, .12), (0, .16, .07)], [.045, .04, .028, .006], 5)
    # golden spire
    lathe('Orichalcum', [(TOP-.09, .24), (TOP-.03, .21), (TOP+.0, .10), (TOP+.06, .075), (TOP+.10, .115), (TOP+.15, .115), (TOP+.19, .05), (TOP+.30, .035), (TOP+.33, .06), (TOP+.36, .03), (TOP+.39, .02)], 10)
    with at(0, TOP+.375, 0): crescent(.165, .20, 14)
    with at(0, TOP+.45, 0): rock('Runelight', 0, 0, 0, .04, .12)
    # hanging starlight over the medallion
    tube('Orichalcum', [(0, E+.62, 0), (0, 2.40, 0)], .014, 4, caps=(0, 0))
    lathe('Orichalcum', [(2.36, .06), (2.40, .075), (2.44, .02)], 6)
    lathe('Runelight', [(1.92, .004), (2.20, .11), (2.37, .05)], 6)
    for i in range(3):
        a = i*tau/3
        tube('Orichalcum', [(.17*sin(a+t), 2.18+.07*sin(3*t), .17*cos(a+t)) for t in (0, .7, 1.4, 2.1)], .011, 3, caps=(0, 0))
    # moss and offerings
    for i in range(13):
        a = rng.random()*tau; s = rng.choice((0, 1))
        moss(sin(a)*(2.12-.24*s), .16*(s+1)-.012, cos(a)*(2.12-.24*s), rng.uniform(.09, .16), .045)
    for i in (2, 3, 5, 6):
        a = i*pi/4+pi/8; p = (sin(a)*1.99, .16, cos(a)*1.99)
        tuft(p, 7, .20, .08, .8)
        for _ in range(3): bloom((p[0]+rng.uniform(-.1, .1), .32+rng.uniform(0, .08), p[2]+rng.uniform(-.1, .1)), (sin(a), .9, cos(a)), .055, rng.choice(BLOOM[2:4]))
    for x, z, h in ((.86, 1.78, .17), (.98, 1.72, .11), (-.92, 1.76, .14)):
        with at(x, .32, z): lathe('Tint', [(0, .045), (h, .04), (h+.004, .01)], 7, tint=hexc('f6e6d2')); rock('Honey', 0, h, 0, .016, .06)

# ---------------------------------------------------------------- 5. goblin scrap hut
def hut():
    HW, HD = 1.32, 1.12
    lean = lambda x, y, z: V((x*(1-.05*y)+.09*y, y, z*(1-.04*y)-.03*y))
    def roof(u, v):                                      # u: -1 west .. 1 east, v: -1 back .. 1 front
        x = u*1.60+.06
        y = 1.02+1.10*(1-abs(u-.10)**2.0/1.12)-.10*u-.13*v*v+.05*sin(5*u+2*v)
        return V((x, y, v*1.50+.08))
    def rf(u, v):
        p = roof(u, v); a = roof(u+.02, v)-roof(u-.02, v); b = roof(u, v+.02)-roof(u, v-.02)
        n = b.cross(a).normalized()
        return p, a.normalized(), b.normalized(), n if n.y > 0 else -n
    drift = [(1, .92, .95), (.82, .72, .80), (1, .82, .70), (.78, .80, .92), (.92, 1, .82)]
    # board walls
    skin('Tint', lambda u, v: lean((u*2-1)*(HW-.09), v*1.75, HD-.10), 6, 3, hexc('241631'))
    skin('Tint', lambda u, v: lean((1-u*2)*(HW-.09), v*1.75, -HD+.10), 6, 3, hexc('241631'))
    for s in (-1, 1): skin('Tint', lambda u, v: lean(s*(HW-.09), v*1.35, (1-u*2)*s*(HD-.10)), 5, 2, hexc('241631'))
    def boards(fn, L, zsign, skip=lambda x: False):
        x = -L
        while x < L-.05:
            w = rng.uniform(.17, .27); c = x+w/2; x += w+.012
            if skip(c): continue
            p, q, z = fn(c)
            m = rng.choice(('Walnut', 'Bark', 'Bark'))
            beam(m, p+V((rng.uniform(-.03, .03), -.03, 0)), q+V((rng.uniform(-.04, .04), rng.uniform(-.04, .05), 0)), w, rng.uniform(.06, .10), z, .16, 2, (rng.uniform(-.025, .025), rng.uniform(-.01, .03)), .08, vary(rng.choice(drift), .2))
    ytop = lambda x, z: roof((x-.06)/1.6, (z-.08)/1.5).y-.02
    DX = -.18
    boards(lambda x: (lean(x, 0, HD), lean(x, ytop(x, HD), HD), (0, 0, 1)), HW, 1, lambda x: abs(x-DX) < .47)
    boards(lambda x: (lean(x, 0, -HD), lean(x, ytop(x, -HD), -HD), (0, 0, -1)), HW, -1)
    for s in (-1, 1): boards(lambda z: (lean(s*HW, 0, z), lean(s*HW, ytop(s*HW, z), z), (s, 0, 0)), HD, s)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p = lean(sx*HW, 0, sz*HD); q = lean(sx*HW, 1.50, sz*HD)
            with smooth(): tube('Bark', [p, p.lerp(q, .35)+V((.05*sx, 0, .03)), p.lerp(q, .7)-V((.04*sx, 0, 0)), q], [.13, .10, .11, .08], 7, (1, .85, .82))
    for a, b in (((.40, .55), (1.30, .82)), ((.36, 1.20), (1.28, 1.02))):
        beam('Walnut', lean(a[0], a[1], HD+.09), lean(b[0], b[1], HD+.09), .13, .05, tint=vary(drift[2], .2))
        for (x, y) in (a, b):
            with at(*lean(x+(.08 if x < 1 else -.08), y+(b[1]-a[1])*.05, HD+.115), rx=pi/2): lathe('Wrought', [(0, .03), (.02, .022)], 5)
    # low arched door: stone-lined, a goblin peering out
    with at(DX+.03, 0, HD+.02, rz=-.03):
        path = arch_path(.74, .66, .36, 8)
        face('Tint', [(x, y, -.04) for x, y in path], tint=hexc('150c22'), away=(0, .5, -1))
        surround('Bark', path, .13, -.08, .14, .03, .05, ((1, .85, .8), (.85, .72, .75)))
        for ex in (.02, .19):
            loft('Honey', [[(ex+.050*cos(t)*k, .60+.034*sin(t)*k+(.3*(ex-.105))*.0, zz) for t in (i*tau/6 for i in range(6))] for k, zz in ((1, -.03), (.5, -.012))], (0, 1), uv=False)
            face('Tint', [(ex-.008, .572, -.005), (ex+.008, .572, -.005), (ex+.008, .628, -.005), (ex-.008, .628, -.005)], tint=hexc('0c0614'))
        with at(-.36, 0, .10, ry=-.95):
            for i, h in enumerate((.86, .98, .90)): prism('Walnut', quad(.12+i*.205, .03+h/2, .19, h), 0, .05, .014, vary(drift[i], .12), back=True)
            beam('Wrought', (.02, .26, .065), (.62, .30, .065), .06, .025, ch=0)
            beam('Bark', (.03, .72, .065), (.62, .66, .065), .07, .03, ch=0)
        block('Porphyry', 0, 0, .20, .92, .07, .34, .02, jit=.04)
    # patched roof
    def deck(u, v):
        p, _, _, n = rf(u*2-1, 1-v*2); return p-n*.04
    skin('Tint', deck, 10, 6, hexc('2c1c40'), .06)
    IRON = [hexc('a8694c'), hexc('7e6fa0'), hexc('c58a55'), hexc('6a86a4'), hexc('8d5570')]
    def plate(u, v, w, l, spin, kind, lift):
        """A sheet draped over the roof, one corner always curling."""
        p, a, b, n = rf(u, v); c0 = rng.randint(0, 3); curl = rng.uniform(.03, .09)
        ca, sa = cos(spin), sin(spin)
        def fn(s, t):
            x, y = (s-.5)*w, (t-.5)*l; du, dv = (x*ca-y*sa)/1.75, (x*sa+y*ca)/1.5
            q, _, _, m = rf(max(-1.12, min(1.12, u+du)), max(-1.1, min(1.1, v+dv)))
            k = ((s if c0 % 2 else 1-s)*(t if c0 > 1 else 1-t))**2.5
            rib = .018*cos(s*pi*6) if kind == 'rib' else 0
            return q+m*(lift+curl*k+rib)
        if kind == 'slate': skin('Fishscale', fn, 2, 2, vary(SLATE[rng.randint(0, 4)], .15), .035)
        elif kind == 'rib': skin('Tint', fn, 12, 1, vary(rng.choice(IRON), .15), .012)
        elif kind == 'wood': skin('Walnut', fn, 2, 2, vary(drift[2], .15), .035)
        else: skin('Tint', fn, 2, 2, vary(rng.choice(IRON), .15), .018)
        if kind in ('iron', 'rib'):
            for s, t in ((.10, .12), (.90, .12), (.10, .88), (.90, .88)):
                q = fn(s, t)
                with at(m=frame(q, rf(u, v)[3], (0, 0, 1))): lathe('Orichalcum' if rng.random() < .4 else 'Wrought', [(-.01, .028), (.022, .016)], 5)
    kinds = ['slate', 'iron', 'slate', 'rib', 'slate', 'wood', 'iron', 'slate']
    k = 0
    for j, v in enumerate((.86, .42, -.02, -.46, -.86)):
        for i in range(6):
            u = -.94+i*.375+(.10 if j % 2 else -.02)
            if abs(u) > 1.02: continue
            plate(u+rng.uniform(-.04, .04), v+rng.uniform(-.04, .04), rng.uniform(.66, .80), rng.uniform(.72, .86), rng.uniform(-.22, .22), kinds[k % 8], .012+.022*((k*3) % 4)); k += 1
    # slate patch shingles scattered along the front eave
    for i in range(11):
        u = -.92+i*.18; p, a, b, n = rf(u, 1.0)
        shingle(p+n*.07+b*.05+V((0, rng.uniform(-.02, .02), 0)), -b, n, rng.uniform(.24, .31), .36, .035, slate_tint(.15))
    # bent awning on forked sticks
    def awn(s, t): return V((DX+(s-.5)*1.30, 1.50-.20*t+.05*sin(s*pi*4)*.4-.10*(2*s-1)**2+.03*s, HD+.02+.60*t))
    skin('Tint', lambda s, t: awn(1-s, t), 14, 2, lambda u, v: hexc('c07a4e') if int(u*7) % 3 else hexc('9a5a5c'), .015)
    for s in (.06, .94):
        p = awn(s, .88)
        tube('Bark', [(p.x+(.10 if s > .5 else -.08), 0, p.z+.06), (p.x+.02, .7, p.z+.03), (p.x, p.y-.01, p.z)], [.045, .036, .032], 5, (1, .85, .8))
    # floppy-disk plaque, stolen and hung crooked
    with at(DX+.02, 1.44, HD+.68, rz=.20, rx=-.10):
        w = .30
        prism('Tint', [(-w, -w), (w, -w), (w, w*.74), (w*.76, w), (-w, w)], -.035, .035, .015, hexc('3f56d8'), back=True)
        prism('Tint', quad(.0, .185, .32, .20), .03, .052, .008, hexc('c9cbe6'))
        prism('Tint', quad(.075, .185, .075, .145), .05, .058, .003, hexc('2a2f7c'))
        prism('Tint', quad(0, -.135, .44, .27), .03, .046, .006, hexc('fff0d6'))
        for i in range(3): beam('Runelight' if i == 0 else 'Tint', (-.17, -.065-.062*i, .049), (.17-.06*i, -.065-.062*i+.006, .049), .018, .008, ch=0, tint=hexc('6d5aa8'))
        for x in (-.24, .24): tube('Tint', [(x, w*.86, 0), (x*.8, w+.20, -.12)], .012, 3, hexc('d9bf93'), (0, 0))
    # crooked stovepipe
    pipe = [V(p) for p in ((.72, 1.55, -.38), (.72, 2.12, -.38), (.92, 2.30, -.36), (.90, 2.55, -.36), (.80, 2.66, -.36), (.80, 2.72, -.36))]
    tube('Tint', pipe, [.14, .14, .13, .13, .125, .125], 8, hexc('7e6fa0'), (0, 0))
    for y, x in ((1.98, .72), (2.10, .72), (2.42, .91)):
        with at(x, y, -.38 if x < .8 else -.36): lathe('Wrought', [(-.03, .145), (-.025, .165), (.025, .165), (.03, .145)], 8, caps=(0, 0))
    with at(.80, 2.70, -.36, rz=.16):
        lathe('Coals', [(.0, .10), (.03, .06)], 8)
        for i in range(3): tube('Wrought', [(.11*sin(i*2.1), -.02, .11*cos(i*2.1)), (.12*sin(i*2.1), .10, .12*cos(i*2.1))], .012, 3, caps=(0, 0))
        lathe('Tint', [(.075, .22), (.09, .225), (.18, .02)], 8, tint=hexc('a8694c'), caps=(1, 1))
    # stolen light, jarred and strung along the eaves
    def jar(s, glow):
        with at(s=s):
            tube('Tint', [(0, 0, 0), (0, .16, 0)], .012, 3, hexc('d9bf93'), (0, 0))
            lathe('Walnut', [(-.055, .055), (0, .058), (.01, .04)], 7, tint=(1, .8, .6))
            lathe(glow, [(-.27, .07), (-.24, .098), (-.11, .098), (-.05, .055)], 8, caps=(1, 0))
            lathe('Wrought', [(-.125, .100), (-.115, .106), (-.10, .099)], 8, caps=(0, 0))
    for i, (u, v) in enumerate(((-.96, 1.0), (-.66, 1.03), (.52, 1.03), (.78, 1.02), (1.0, .92), (1.02, .30), (1.02, -.35), (-1.02, .35), (-1.02, -.3))):
        p = roof(u, v)
        with at(p.x*1.0, p.y-.20-.05*(i % 3), p.z+(.06 if v > .9 else 0), rz=rng.uniform(-.1, .1), ry=i): jar(1.05 if i % 2 else .9, 'Runelight' if i % 2 else 'Honey')
    # hoard: a drowned old monitor, barrel, gear, scrap flag
    with at(1.12, 0, HD+.52, ry=-.38, rz=-.10):
        loft('Tint', [[(sx*w, y, z) for sx, y in ((-1, .02), (1, .02), (1, h), (-1, h))] for w, h, z in ((.17, .34, -.24), (.27, .46, -.04), (.28, .48, .10))], (1, 1), hexc('cdbfae'))
        surround('Tint', [(-.21, .09), (-.21, .41), (.21, .41), (.21, .09)], .045, .09, .135, .01, 0, (hexc('b8a897'),))
        prism('Tint', quad(0, .065, .50, .06), .09, .135, .01, hexc('b8a897'))
        face('Runelight', [(-.21, .09, .108), (.21, .09, .108), (.21, .41, .108), (-.21, .41, .108)], away=(0, .2, -1))
        for i, (x, y, w) in enumerate(((-.10, .33, .16), (-.06, .26, .24), (-.12, .19, .12))): beam('Tint', (x-w/2, y, .112), (x+w/2, y, .112), .022, .006, ch=0, tint=hexc('14506e'))
        with smooth(): tube('Tint', [(.2, .10, -.2), (.42, .03, -.12), (.36, .03, .16), (.52, .03, .30)], .022, 5, hexc('3a2a52'))
    with at(-1.18, 0, HD+.36):
        with smooth(): lathe('Walnut', [(0, .20), (.14, .245), (.30, .245), (.46, .20)], 10, tint=(1, .8, .7))
        for y, r in ((.08, .228), (.34, .240)): lathe('Wrought', [(y, r), (y+.01, r+.014), (y+.045, r+.014), (y+.055, r)], 10, caps=(0, 0))
        rock('Orichalcum', .05, .43, .04, .11, .10); rock('Runelight', -.08, .43, -.02, .07, .16)
        tube('Bark', [(-.06, .4, -.08), (-.13, .78, -.12)], .022, 4)
    with at(-1.40, .0, HD+.06, rx=-.22, ry=-.35), at(0, .27, 0):
        n = 9
        for i in range(n):
            a, b = i*tau/n, (i+1)*tau/n; P = lambda r, t: (r*cos(t), r*sin(t))
            prism('Tint', [P(.09, a), P(.20, a), P(.20, b), P(.09, b)], -.03, .03, .008, vary(hexc('c58a55'), .12))
            m = (a+b)/2; prism('Tint', [P(.19, a+.12), P(.27, m-.13), P(.27, m+.13), P(.19, b-.12)], -.028, .028, .008, vary(hexc('c58a55'), .12))
    p = roof(-.42, -.1)
    tube('Bark', [p-V((0, .1, 0)), p+V((-.05, .32, 0)), p+V((-.02, .66, .02))], [.035, .028, .02], 5, (1, .85, .8))
    def flag(u, v): return p+V((-.03-u*.46, .63-v*(.30-.22*u)-.05*u, .04+.05*sin(u*7)))
    with smooth(): skin('Tint', flag, 6, 2, WINE, .01)
    for a, h in ((-.5, .34), (.15, .42), (.62, .30)):    # spikes along the ridge
        q = roof(a+.10, .55 if a > 0 else .3)
        with smooth(): tube('Tint', [q-V((0, .05, 0)), q+V((.06*(1 if a > 0 else -1), h*.5, .03)), q+V((.01, h, .10))], [.055, .04, .004], 6, hexc('efe0c6'))
    for x, z, r in ((.62, HD+.22, .13), (-1.45, -.4, .2), (1.45, .2, .18), (1.35, -1.05, .2)): rock('Cobble', x, 0, z, r, r*.9); moss(x, r*.78, z, r*.6, .04)
    for x, z in ((.75, HD+.34), (-1.5, .45), (1.5, -.5)): tuft((x, 0, z), 8, .22, .07, 1.0)

BUILD = {   # key: (file, node name, builder, target width, target height)
    'cottage': ('bldg_herbalist_cottage_v4', 'HerbalistCottage', cottage, 5.0, 4.8),
    'tent':    ('bldg_wayfarer_tent_v4', 'WayfarerTent', tent, 3.8, 3.0),
    'tower':   ('bldg_watchtower_ruin_v4', 'WatchtowerRuin', tower, 3.8, 6.4),
    'gazebo':  ('bldg_shrine_gazebo_v4', 'ShrineGazebo', gazebo, 4.4, 4.4),
    'hut':     ('bldg_goblin_scrap_hut_v4', 'GoblinScrapHut', hut, 3.4, 2.9),
}

# ---------------------------------------------------------------- bake and export
def bake_ao():
    """Vertex AO per face corner against the whole model and the ground."""
    verts, polys = [], []
    for m, p, *_ in FACES:
        if m in GLOW: continue
        polys.append(range(len(verts), len(verts)+len(p))); verts.extend(p)
    k = len(verts)
    verts += [V((-20, 0, -20)), V((-20, 0, 20)), V((20, 0, 20)), V((20, 0, -20))]; polys.append((k, k+1, k+2, k+3))
    tree = BVHTree.FromPolygons(verts, [tuple(p) for p in polys])
    N = 26; reach = 1.0; g = pi*(3-sqrt(5)); hemi = []
    for i in range(N):
        r = sqrt((i+.5)/N); hemi.append((r*cos(i*g), r*sin(i*g), sqrt(1-r*r)))
    cols = []
    for m, p, uv, tint, sid in FACES:
        if m in GLOW: cols.append([WHITE]*len(p)); continue
        n = newell(p).normalized(); u = n.orthogonal().normalized(); w = n.cross(u); c = cen(p); row = []
        for q in p:
            o = q.lerp(c, .14)+n*.012; occ = 0
            for x, y, z in hemi:
                h = tree.ray_cast(o, u*x+w*y+n*z, reach)
                if h[0] is not None: occ += (1-h[3]/reach)**.8
            a = max(0, 1-1.15*occ/N)
            row.append(tuple(t*(s+(1-s)*a) for t, s in zip(tint, (.17, .13, .26))))
        cols.append(row)
    return cols

def corner_normals():
    fn = [newell(p).normalized() for _, p, *_ in FACES]; pool = {}
    key = lambda s, q: (s, round(q.x*2000), round(q.y*2000), round(q.z*2000))
    for (m, p, uv, t, s), n in zip(FACES, fn):
        if s:
            for q in p: pool.setdefault(key(s, q), []).append((n, newell(p).length))
    out = []
    for (m, p, uv, t, s), n in zip(FACES, fn):
        for q in p:
            if not s: out.append(n); continue
            v = V((0, 0, 0))
            for k, a in pool[key(s, q)]:
                if k.dot(n) > .35: v += k*a
            out.append(v.normalized() if v.length > 1e-9 else n)
    return out

def to_bl(p): return (p[0], -p[2], p[1])

def finish(name, mats):
    cols = bake_ao(); norms = corner_normals(); objs = []
    starts = []; k = 0
    for f in FACES: starts.append(k); k += len(f[1])
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    for part, test in (('Body', lambda m: m not in GLOW), ('Glow', lambda m: m in GLOW)):
        ids = [i for i, f in enumerate(FACES) if test(f[0])]
        vs, ps, uv, co, no, mi, slots = [], [], [], [], [], [], []
        for i in ids:
            m, p, t, _, _ = FACES[i]
            if m not in slots: slots.append(m)
            mi.append(slots.index(m)); ps.append(tuple(range(len(vs), len(vs)+len(p)))); vs += [to_bl(q) for q in p]
            uv += [c for q in t for c in q]
            for q in range(len(p)): co += [*cols[i][q], 1]; no.append(to_bl(norms[starts[i]+q]))
        me = bpy.data.meshes.new(f'{name}_{part}')
        me.from_pydata(vs, [], ps)
        for s in slots: me.materials.append(mats[s])
        me.polygons.foreach_set('material_index', mi)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv)
        if part == 'Body':
            c = me.color_attributes.new('Color', 'FLOAT_COLOR', 'CORNER'); c.data.foreach_set('color', co)
            me.color_attributes.active_color = c; me.color_attributes.render_color_index = 0
        me.polygons.foreach_set('use_smooth', [True]*len(ps))
        me.normals_split_custom_set(no); me.update()
        o = bpy.data.objects.new(f'{name}_{part}', me); o.parent = root
        bpy.context.collection.objects.link(o); objs.append(o)
    FACES.clear()
    return [root]+objs

def export(key, mats):
    file, name, fn, tw, th = BUILD[key]
    rng.seed(1443+list(BUILD).index(key)); fn()
    pts = [p for f in FACES for p in f[1]]
    lo = [min(p[i] for p in pts) for i in range(3)]; hi = [max(p[i] for p in pts) for i in range(3)]
    objs = finish(name, mats)
    tris = 0
    for o in objs[1:]: o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    path = OUT/(file+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT',
        export_image_format='JPEG', export_image_quality=88, export_vertex_color='ACTIVE')
    buf = path.read_bytes(); gl = json.loads(buf[20:20+struct.unpack_from('<I', buf, 12)[0]])
    vc = sum('COLOR_0' in p['attributes'] for m in gl['meshes'] for p in m['primitives'])
    print(f"BUILT {file}: tris={tris} size={hi[0]-lo[0]:.2f}x{hi[1]-lo[1]:.2f}x{hi[2]-lo[2]:.2f} (target {tw}x{th}) "
          f"x[{lo[0]:.2f},{hi[0]:.2f}] y0={lo[1]:.4f} surfaces={sum(len(m['primitives']) for m in gl['meshes'])} "
          f"vcol={vc} images={len(gl.get('images', []))} lights={'KHR_lights_punctual' in gl.get('extensionsUsed', [])} kB={len(buf)//1024}", flush=True)
    for o in objs: bpy.data.objects.remove(o, do_unlink=True)
    assert 1200 <= tris <= 18000, f'{file}: {tris} tris is outside 1200-18000'
    assert abs(lo[1]) < 1e-4, f'{file}: not grounded'

# ---------------------------------------------------------------- Cycles proof (round trip)
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); GRADED.clear()

def place(file, x=0, z=0, yaw=0):
    """Import a finished GLB and multiply COLOR_0 into albedo, as Godot does on import."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT/(file+'.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    for o in new:
        if not o.parent: o.matrix_world = Matrix.Translation(to_bl((x, 0, z))) @ Matrix.Rotation(yaw, 4, 'Z') @ o.matrix_world
        if o.type != 'MESH' or not o.data.color_attributes: continue
        layer = o.data.color_attributes[0].name
        for m in o.data.materials:
            nt = m.node_tree
            if any(n.type in ('VERTEX_COLOR', 'ATTRIBUTE') for n in nt.nodes): continue
            p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); s = p.inputs['Base Color']
            vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = layer
            mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
            if s.links: nt.links.new(s.links[0].from_socket, mx.inputs[6])
            else: mx.inputs[6].default_value = s.default_value
            nt.links.new(vc.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], s)

def studio(ground='3a3f86'):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 16; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5; sc.cycles.sample_clamp_indirect = 4
    device = 'CPU'
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        pr.compute_device_type = 'OPTIX'; pr.refresh_devices()
        for d in pr.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in pr.devices): sc.cycles.device = 'GPU'; device = 'OPTIX'
    except Exception as e: print('OPTIX unavailable, using CPU:', e)
    print('RENDER DEVICE', device, flush=True)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'
    w = bpy.data.worlds.new('Dusk'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes.get('Background')
    ray = nt.nodes.new('ShaderNodeLightPath'); mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (.36, .36, .68, 1); mix.inputs[7].default_value = (.030, .022, .105, 1)
    nt.links.new(ray.outputs[0], mix.inputs[0]); nt.links.new(mix.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = .85
    me = bpy.data.meshes.new('Ground'); me.from_pydata([(-90, -90, 0), (90, -90, 0), (90, 90, 0), (-90, 90, 0)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new('Ground', me); bpy.context.collection.objects.link(o)
    m = bpy.data.materials.new('Ground'); m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value = (*lin(ground), 1); p.inputs['Roughness'].default_value = .95
    me.materials.append(m)
    try:                                                 # soft bloom; purely cosmetic
        g = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        a = g.nodes.new('CompositorNodeRLayers'); b = g.nodes.new('CompositorNodeGlare'); c = g.nodes.new('NodeGroupOutput')
        for k, v in (('Type', 'Bloom'), ('Threshold', 1.4), ('Strength', .35), ('Size', .45)):
            if k in b.inputs: b.inputs[k].default_value = v
        g.links.new(a.outputs['Image'], b.inputs['Image']); g.links.new(b.outputs['Image'], c.inputs[0])
        sc.compositing_node_group = g
    except Exception as e: print('no bloom:', e)
    return sc

def lamp(kind, pos, power, col, size=1, target=(0, 1, 0)):
    d = bpy.data.lights.new('Proof', kind); d.energy = power; d.color = col
    if kind == 'SUN': d.angle = size
    elif kind == 'AREA': d.shape = 'DISK'; d.size = size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Proof', d); bpy.context.collection.objects.link(o)
    o.location = to_bl(pos); o.rotation_euler = (V(to_bl(target))-o.location).to_track_quat('-Z', 'Y').to_euler()

WARM = (1, .50, .17)
PRACTICAL = {   # proof-only stand-ins for the lights the game will add (x, y, z, watts)
    'cottage': [(-.1, 1.5, 2.6, 26), (.9, 1.5, 2.7, 22), (0, 2.9, 2.6, 12), (2.7, 1.5, .9, 14)],
    'tent': [(0, 1.35, .55, 46), (1.2, .5, 2.2, 7)],
    'tower': [(-1.1, 5.9, 1.2, 60), (-.4, 1.1, 1.75, 16), (1.3, 2.9, .1, 20)],
    'gazebo': [(0, 1.5, 0, 40), (0, 2.0, 1.9, 14)],
    'hut': [(-.2, .9, 2.1, 10), (1.6, 1.0, 1.6, 9), (-1.6, .9, 1.6, 9)],
}
def practicals(key, x, z, yaw):
    for px, py, pz, w in PRACTICAL[key]:
        lamp('POINT', (x+px*cos(yaw)+pz*sin(yaw), py, z-px*sin(yaw)+pz*cos(yaw)), w, (.35, .8, 1) if key == 'gazebo' and py == 1.5 else WARM, .15)

def camera(eye, target, lens, w, h, path):
    sc = bpy.context.scene
    d = bpy.data.cameras.new('Cam'); d.lens = lens; o = bpy.data.objects.new('Cam', d); bpy.context.collection.objects.link(o)
    o.location = to_bl(eye); o.rotation_euler = (V(to_bl(target))-o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o; sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100
    sc.render.filepath = str(path); bpy.ops.render.render(write_still=True); print('WROTE', path, flush=True)

def key_lights():
    lamp('SUN', (-14, 22, 18), 3.0, (.86, .80, 1), .12)
    lamp('SUN', (18, 12, -16), 2.2, (.42, .52, 1), .3)

def preview(key, folder):
    reset(); studio(); key_lights(); place(BUILD[key][0]); practicals(key, 0, 0, 0)
    h = BUILD[key][4]; d = h*1.55+3.2
    camera((d*.52, h*.62+.7, d*.95), (0, h*.46, 0), 42, 1000, 1000, Path(folder)/f'{key}_front.png')
    camera((-d*.75, h*.95+.6, -d*.8), (0, h*.45, 0), 42, 700, 700, Path(folder)/f'{key}_back.png')

LINEUP = [('cottage', -6.6, -1.9, .30), ('tower', -.35, -2.9, .0), ('gazebo', 6.2, -2.0, -.12), ('tent', -3.1, 3.0, .16), ('hut', 2.75, 3.1, -.20)]
def sheet():
    reset(); studio(); key_lights()
    for key, x, z, yaw in LINEUP: place(BUILD[key][0], x, z, yaw); practicals(key, x, z, yaw)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    camera((0, 7.6, 20.5), (0, 1.75, -.6), 42, 1600, 900, SHEET)

if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    opt = lambda k: argv[argv.index(k)+1] if k in argv else None
    keys = opt('--only').split(',') if opt('--only') else list(BUILD)
    OUT.mkdir(parents=True, exist_ok=True)
    reset(); mats = make_materials()
    for key in keys: export(key, mats)
    if opt('--preview'):
        for key in keys: preview(key, opt('--preview'))
    if '--no-sheet' not in argv: sheet()
    print('DONE', flush=True)
