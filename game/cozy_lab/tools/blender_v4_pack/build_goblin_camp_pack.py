"""Phase 7 asset pack, sheet 23: Goblin Hollow camp, burrow and plunder.

  blender --background --factory-startup --python build_goblin_camp_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR] [inside]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
`closeups=DIR` saves front and rear plates per prop; adding `inside` paints back faces magenta.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
"""
import bpy, bmesh, sys, random, math, traceback
import numpy as np
from math import sin, cos, pi, tau, sqrt, exp
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent/'province/assets/textures'
OUT = LAB/'assets/models_v4_pack/goblin_camp'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_23_goblin_camp.png'
BUDGET = (600, 4200)

# name: texture, tint, metallic, roughness, emission, metres per texture tile, smoothing angle
MATS = {
    'Driftwood': ('@drift', 'ffffff', 0, .86, 0, .9, 58),
    'Bark':      ('bark_wood', 'ffffff', 0, .85, 0, 1.1, 58),
    'Walnut':    ('@plank', 'ffffff', 0, .70, 0, 1.5, 40),
    'Moss':      ('@moss', 'ffffff', 0, .95, 0, .8, 85),
    'Earth':     ('@earth', 'ffffff', 0, .95, 0, 1.5, 70),
    'Cobble':    ('mossy_cobble', 'ffffff', 0, .84, 0, 1.5, 55),
    'Wrought':   (None, '2b3440', .70, .42, 0, 1, 40),
    'PotIron':   (None, '3a4a50', .55, .50, 0, 1, 50),
    'Rust':      (None, '8a4a2c', .45, .62, 0, 1, 45),
    'Tin':       (None, '9aa6b4', .75, .36, 0, 1, 40),
    'Orichalcum':(None, 'ffb335', .68, .33, .22, 1, 40),
    'OldBrass':  (None, 'b87a2a', .65, .42, .08, 1, 50),
    'Onyx':      (None, '150f22', 0, .75, 0, 1, 40),
    'Heartwood': (None, 'c79a6c', 0, .8, 0, 1, 40),
    'Ringwood':  (None, '8a5c48', 0, .85, 0, 1, 40),
    'Bone':      (None, 'eadcb6', 0, .62, 0, 1, 50),
    'Rope':      (None, 'a88450', 0, .95, 0, 1, 60),
    'Burlap':    (None, 'a07c50', 0, .95, 0, 1, 65),
    'Plaid':     (None, '7c4a62', 0, .95, 0, 1, 65),
    'PaintRed':  (None, 'c23a26', 0, .72, 0, 1, 50),
    'PaintTeal': (None, '1f9488', 0, .72, 0, 1, 50),
    'PaintOchre':(None, 'e0992a', 0, .72, 0, 1, 50),
    'PaintPlum': (None, '5a2a6e', 0, .75, 0, 1, 50),
    'Wine':      (None, 'ac1637', 0, .85, 0, 1, 60),
    'Ultramarine':(None, '2c46c0', 0, .80, 0, 1, 60),
    'HatViolet': (None, '7a35c4', 0, .80, 0, 1, 60),
    'Char':      (None, '1d1420', 0, .95, 0, 1, 40),
    # Lit materials keep their hue at prop scale: strong colour, modest strength.
    'AmberPane': (None, 'ff9d2e', 0, .32, 2.6, 1, 30),
    'EmberGlow': (None, 'ff5208', 0, .52, 1.8, 1, 30),
    'StewGlow':  (None, '19ff6a', 0, .20, 1.7, 1, 70),
    'StewDeep':  (None, '06b84e', 0, .20, .9, 1, 70),
    'StewFoam':  (None, 'b4ff9a', 0, .20, 1.9, 1, 70),
    'GoldGlow':  (None, 'ffae1c', .10, .20, 1.7, 1, 20),
    'GoldDeep':  (None, 'e07406', .15, .22, .9, 1, 20),
    'Potion':    (None, '2fe0ff', 0, .15, 1.8, 1, 60),
    'FungusGlow':(None, '16c9c0', 0, .45, 1.1, 1, 70),
    'FungusSpot':(None, 'c8fff0', 0, .45, 2.2, 1, 70),
    'FungusGill':(None, '7dffc8', 0, .50, 1.3, 1, 70),
    'Geode':     (None, 'a24bff', .1, .22, 1.0, 1, 20),
    'GeodeDeep': (None, '5a18b4', .1, .2, .4, 1, 20),
    'RuneCyan':  (None, '18c4ee', .05, .3, 1.5, 1, 20),
    'RuneDeep':  (None, '1267b0', .05, .3, .6, 1, 20),
}
rng = random.Random(2323)
faces = []
XF = [Matrix.Identity(4)]
V = lambda *a: Vector(a)

# ---------------------------------------------------------------- materials
# Regrades of the province textures: source, dark, middle, light.
GRADE = {'@moss': ('bog_foliage', (.03, .13, .11), (.13, .40, .20), (.55, .78, .30)),
         '@drift': ('bark_wood', (.20, .13, .17), (.56, .43, .38), (.86, .75, .62)),
         '@earth': ('bog_mud', (.10, .06, .09), (.27, .17, .17), (.48, .33, .27))}
def pixels(tex):
    im = bpy.data.images.load(str(TEX/f'p_{tex}.png'), check_existing=True)
    return np.array(im.pixels[:], dtype='f').reshape(im.size[1], im.size[0], 4)
def bake(name, px, data=False):
    im = bpy.data.images.new(name, width=px.shape[1], height=px.shape[0], alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(px.astype('f').ravel()); im.pack()
    return im
def maps(tex):
    """256 px albedo plus the relief map derived from it, as build_v3 does."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    px = pixels(GRADE[tex][0] if tex in GRADE else 'plank_wood' if tex == '@plank' else tex)
    if tex == '@plank': px[:, :, :3] = np.clip(px[:, :, :3]*np.array((1.75, 1.5, 1.25), 'f'), 0, 1)
    if tex in GRADE:
        v = px[:, :, :3].mean(2); lo = np.percentile(v, 2)
        v = np.clip((v-lo)/(np.percentile(v, 98)-lo), 0, 1)[:, :, None]
        dark, mid, lit = (np.array(c, 'f') for c in GRADE[tex][1:])
        px[:, :, :3] = np.where(v < .5, dark+(mid-dark)*v*2, mid+(lit-mid)*(v*2-1))
    px = px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    alb = bake(tex+'_albedo', px)
    h = px[:, :, :3].mean(2)**.55
    n = np.stack([*(1.8*(np.roll(h, 1, k)-np.roll(h, -1, k)) for k in (1, 0)), np.ones_like(h)], axis=2)
    px = px.copy(); px[:, :, :3] = .5+.5*n/np.linalg.norm(n, axis=2)[:, :, None]
    return alb, bake(tex+'_relief', px, True)
def material(name):
    m = bpy.data.materials.get(name)
    if m: return m
    tex, tint, metal, rough, emit, _, _ = MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; m.use_backface_culling = True
    nt = m.node_tree; p = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    rgb = [(v/255)**2.2 for v in bytes.fromhex(tint)]+[1]
    for k, v in (('Base Color', rgb), ('Roughness', rough), ('Metallic', metal)): p.inputs[k].default_value = v
    if emit: p.inputs['Emission Color'].default_value = rgb
    p.inputs['Emission Strength'].default_value = emit
    if tex:
        alb, rel = maps(tex)
        a = nt.nodes.new('ShaderNodeTexImage'); a.image = alb
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = rel
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(a.outputs[0], p.inputs['Base Color'])
        nt.links.new(t.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], p.inputs['Normal'])
    return m

# ---------------------------------------------------------------- mesh core
@contextmanager
def at(x=0, y=0, z=0, yaw=0, pitch=0, roll=0, m=None, s=1):
    """Nested local frame. yaw about Y, pitch about X, roll about Z (radians)."""
    f = m or (Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Y')
              @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Z'))
    if s != 1: f = f @ Matrix.Scale(s, 4)
    XF.append(XF[-1] @ f)
    try: yield
    finally: XF.pop()
def frame(origin, up, facing=None):
    """Matrix whose Y axis is up; Z leans toward facing."""
    y = Vector(up).normalized(); f = Vector(facing) if facing else y.orthogonal()
    x = y.cross(f); x = (x if x.length > 1e-5 else y.orthogonal()).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4(); m.translation = Vector(origin)
    return m
def newell(pts):
    n = Vector()
    for i in range(len(pts)): n += pts[i-1].cross(pts[i])
    return n
def face(m, pts, uv=None, off=(0, 0)):
    pts = [Vector(p) for p in pts]; n = newell(pts)
    if n.length < 1e-9: return
    if uv is None:
        s = MATS[m][5]; k = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if k == 0 else p.x)/s+off[0], (-p.z if k == 1 else p.y)/s+off[1]) for p in pts]
    faces.append((m, [XF[-1] @ p for p in pts], uv))
def out(m, pts, c, uv=None, off=(0, 0)):
    """face() wound so that it looks away from c."""
    pts = [Vector(p) for p in pts]
    if newell(pts).dot(sum(pts, Vector())/len(pts)-Vector(c)) < 0:
        pts.reverse(); uv = uv[::-1] if uv else None
    face(m, pts, uv, off)
def bvh(only=None):
    v = []; p = []
    for m, pts, _ in faces:
        if only and m not in only: continue
        p.append(range(len(v), len(v)+len(pts))); v.extend(pts)
    return BVHTree.FromPolygons(v, [tuple(q) for q in p])
def spline(pts, n):
    """Catmull-Rom through pts, n points out."""
    P = [Vector(p) for p in pts]; P = [P[0]*2-P[1]]+P+[P[-1]*2-P[-2]]; o = []
    for i in range(n):
        t = i/(n-1)*(len(P)-3); k = min(int(t), len(P)-4); f = t-k; a, b, c, d = P[k:k+4]
        o.append(.5*(2*b+(c-a)*f+(2*a-5*b+4*c-d)*f*f+(3*b-a-3*c+d)*f**3))
    return o
def ramp(vals, n):
    """Resample a list of numbers to n entries."""
    return [float(np.interp(i/(n-1)*(len(vals)-1), range(len(vals)), vals)) for i in range(n)]

# One board of the plank texture, in texture percent (left, right).
PLANKS = [(3, 14.5), (19.5, 31.5), (36.5, 46.5), (51.5, 64.5), (69.5, 80.5), (85.5, 97)]
def boxy(m, w, h, d, bev=.01):
    """Chamfered block centred on the origin. 44 triangles."""
    H = (w/2, h/2, d/2); S = (-1, 1); sg = [(a, b, c) for a in S for b in S for c in S]; o = (0, 0, 0)
    P = {(s, k): V(*(s[j]*(H[j]-(0 if j == k else bev)) for j in range(3))) for s in sg for k in range(3)}
    for k in range(3):
        i, j = [a for a in range(3) if a != k]
        def key(sk, si, sj): t = [0]*3; t[k] = sk; t[i] = si; t[j] = sj; return tuple(t)
        for s in S: out(m, [P[key(s, a, b), k] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], o)
        for a in S:
            for b in S: out(m, [P[key(-1, a, b), i], P[key(1, a, b), i], P[key(1, a, b), j], P[key(-1, a, b), j]], o)
    for s in sg: out(m, [P[s, k] for k in range(3)], o)
def plain(m, w, h, d):
    """Twelve-triangle box centred on the origin."""
    c = lambda a, b, e: V(a*w/2, b*h/2, e*d/2); o = (0, 0, 0)
    for s in (-1, 1):
        out(m, [c(s, -1, -1), c(s, 1, -1), c(s, 1, 1), c(s, -1, 1)], o)
        out(m, [c(-1, s, -1), c(1, s, -1), c(1, s, 1), c(-1, s, 1)], o)
        out(m, [c(-1, -1, s), c(1, -1, s), c(1, 1, s), c(-1, 1, s)], o)
def board(L, w, t, seg=2, warp=.012, snap=0, m='Walnut'):
    """Warped plank along X, centred, face toward +Z. snap: splintered end (-1, 1 or 2 for both)."""
    c = rng.choice(PLANKS); v0 = rng.random(); b = min(w, t)*.22
    prof = [(-w/2, -t/2), (w/2, -t/2), (w/2, t/2-b), (w/2-b, t/2), (-w/2+b, t/2), (-w/2, t/2-b)]   # (y, z)
    rows = []; ph = rng.uniform(0, 6)
    for i in range(seg+1):
        x = -L/2+L*i/seg; e = -1 if i == 0 else 1 if i == seg else 0; k = 1+rng.uniform(-.06, .06)
        torn = e and (snap == e or snap == 2)
        rows.append([V(x+(rng.uniform(-.07, .05)*e if torn else 0), y*k+warp*sin(ph+i*1.7), z+warp*cos(ph*2+i*2.1)) for y, z in prof])
    U = lambda y: (c[0]+(c[1]-c[0])*min(1, max(0, y/w+.5)))/100
    for a, b2 in zip(rows, rows[1:]):
        mid = (sum(a, Vector())+sum(b2, Vector()))/12
        for k in range(6):
            q = (k+1) % 6; pts = [a[k], b2[k], b2[q], a[q]]
            out(m, pts, mid, [(U(p.y), v0+p.x/1.5) for p in pts] if m == 'Walnut' else None)
    o = sum((p for r in rows for p in r), Vector())/(6*len(rows))
    for i in (0, -1): out('Heartwood' if snap else m, rows[i], o, [(U(p.y), v0+p.z) for p in rows[i]] if m == 'Walnut' else None)
def grid(m, rows, closed=True, v0=0.):
    """Skin consecutive rows (each a ring, counter-clockwise from outside when stacked upward)."""
    s = MATS[m][5]; n = len(rows[0]); mid = rows[len(rows)//2]
    reps = max(1, round(sum((mid[k]-mid[k-1]).length for k in range(n))/s)); v = v0
    for a, b in zip(rows, rows[1:]):
        dv = sum((p-q).length for p, q in zip(a, b))/n/s
        for k in range(n if closed else n-1):
            q = (k+1) % n
            face(m, [a[k], a[q], b[q], b[k]], [(k/n*reps, v), ((k+1)/n*reps, v), ((k+1)/n*reps, v+dv), (k/n*reps, v+dv)])
        v += dv
def ring(y, r, n, turn=0, wob=0):
    return [V(r*(1+rng.uniform(-wob, wob))*sin(a*tau/n+turn), y, r*(1+rng.uniform(-wob, wob))*cos(a*tau/n+turn)) for a in range(n)]
def lathe(m, prof, n=10, turn=0, wob=0, cap=(True, True)):
    """prof: (height, radius[, material of the band below this level])."""
    rows = [ring(p[0], p[1], n, turn, wob) for p in prof]
    for a, b, p in zip(rows, rows[1:], prof[1:]): grid(p[2] if len(p) > 2 else m, [a, b])
    if cap[0]: face(m, rows[0][::-1])
    if cap[1]: face(prof[-1][2] if len(prof[-1]) > 2 else m, rows[-1])
def tube(m, pts, r, n=6, cap='same', wob=0, squash=None):
    """Sweep along pts. r: number or list. cap 'cut' draws end grain, 'top' only on the last end.
    squash: (axis, factor) flattens the section along a fixed direction."""
    pts = [Vector(p) for p in pts]; R = r if isinstance(r, (list, tuple)) else [r]*len(pts); u = None; rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized() if u else t.orthogonal().normalized()
        w = t.cross(u); row = []
        for k in range(n):
            a = k*tau/n; q = (u*cos(a)+w*sin(a))*R[i]*(1+rng.uniform(-wob, wob))
            if squash: ax = Vector(squash[0]).normalized(); q -= ax*q.dot(ax)*(1-squash[1])
            row.append(p+q)
        rows.append(row)
    grid(m, rows, v0=rng.random())
    if not cap: return
    for row, c, last in ((rows[0][::-1], pts[0], 0), (rows[-1], pts[-1], 1)):
        if cap == 'top' and not last: continue
        if cap in ('cut', 'top'):
            a = [c.lerp(p, .8) for p in row]; b = [c.lerp(p, .42) for p in row]
            for x, y, mm in ((row, a, m), (a, b, 'Heartwood')):
                for k in range(n): face(mm, [x[k-1], x[k], y[k], y[k-1]])
            face('Ringwood', b)
        else: face(m if cap == 'same' else cap, row)
def loop(m, c, axis, r, th, n=10, k=4, sx=1.):
    """Torus round axis at c; sx stretches it sideways."""
    with at(m=frame(c, axis)):
        rows = [[V((r+th*cos(j*tau/k))*sin(i*tau/n)*sx, th*sin(j*tau/k), (r+th*cos(j*tau/k))*cos(i*tau/n)) for j in range(k)] for i in range(n)]
        for i in range(n):
            for j in range(k):
                face(m, [rows[i][j], rows[(i+1) % n][j], rows[(i+1) % n][(j+1) % k], rows[i][(j+1) % k]])
def coil(c, axis, r, wraps=3, th=.013, n=8, m='Rope'):
    """Rope lashing: a ridged sleeve, cheaper than separate torus wraps."""
    with at(m=frame(c, axis)):
        rows = []; y = -wraps*th
        for i in range(wraps*2+1): rows.append(ring(y+i*th, r+(th*1.25 if i % 2 else -.004), n))
        grid(m, rows)
def ico(sub):
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
    v = [q.co.copy() for q in b.verts]; f = [[q.index for q in p.verts] for p in b.faces]; b.free()
    return v, f
ICO = {k: ico(k) for k in (1, 2)}
def rock(m, w, h, d, rough=.22, sub=2, sink=.25):
    """Faceted boulder sitting on y=0 with its underside flattened."""
    v, f = ICO[sub]; s = V(rng.uniform(0, 99), rng.uniform(0, 99), 3); off = (rng.random(), rng.random()); P = []
    for p in v:
        q = p/max(abs(p.x), abs(p.y), abs(p.z))**.45*(1+rough*noise.noise(p*1.4+s)*2)
        P.append(V(q.x*w/2*.86, max(0, (q.y*.5+.5-sink)/(1-sink)*h), q.z*d/2*.86))
    for t in f: face(m, [P[i] for i in t], None, off)
def dome(m, r, h=None, n=8, rows=3):
    """Half ball on y=0."""
    h = h or r; R = [ring(h*sin(i/rows*pi/2), r*cos(i/rows*pi/2), n) for i in range(rows)]
    grid(m, R); top = V(0, h, 0)
    for k in range(n): face(m, [R[-1][k-1], R[-1][k], top])
def leaf(m, path, widths, thick, side, n=6, inner=None):
    """Flattened tapering blade along path. side: rough direction of the wide axis. inner: colour laid on the front."""
    P = [Vector(p) for p in path]; rows = []; skin = []
    for i, p in enumerate(P):
        t = (P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized()
        s = Vector(side); s = (s-t*s.dot(t)).normalized(); f = t.cross(s)   # right-handed ring about t
        rows.append([p+s*cos(k*tau/n)*widths[i]/2+f*sin(k*tau/n)*thick/2 for k in range(n)])
        skin.append((p, s, f))
    grid(m, rows); face(m, rows[0][::-1]); face(m, rows[-1])
    if inner:
        sg = 1 if skin[0][2].z > 0 else -1
        L = [[p+s*k*w*.30+f*sg*(thick*(.5 if k == 0 else .47)+.004) for k in (-1, 0, 1)] for (p, s, f), w in zip(skin, widths)]
        for a, b in zip(L, L[1:]):
            for k in (0, 1):
                q = [a[k], a[k+1], b[k+1], b[k]]
                face(inner, q if newell(q).z > 0 else q[::-1])
def prism(m, poly, z0, z1, bev=.01, uvf=None, side=None):
    """CCW outline in XY given thickness along Z, chamfered in front."""
    c = sum((V(x, y, 0) for x, y in poly), Vector())/len(poly); r = max((V(x, y, 0)-c).length for x, y in poly)
    k = 1-bev/r; f = [V(x, y, 0) for x, y in poly]; g = [c+(p-c)*k for p in f]
    lift = lambda ps, z: [V(p.x, p.y, z) for p in ps]
    A, B, C = lift(f, z0), lift(f, z1-bev), lift(g, z1)
    uv = (lambda ps: [uvf(p) for p in ps]) if uvf else (lambda ps: None)
    for a, b, mm in ((A, B, side or m), (B, C, m)):
        for i in range(len(a)):
            q = [a[i-1], a[i], b[i], b[i-1]]; face(mm, q, uv(q))
    face(m, C, uv(C)); face(side or m, A[::-1], uv(A[::-1]))
def star(m, r, n=5, puff=.25, waist=.45):
    """Puffed star facing +Z."""
    p = [V(sin(i*pi/n)*r*(waist if i % 2 else 1), cos(i*pi/n)*r*(waist if i % 2 else 1), 0) for i in range(2*n)]
    for i in range(2*n): face(m, [p[i], p[i-1], (0, 0, r*puff)])
def drape(tree, c, r, d=(0, -1, 0), lift=.045, n=9, rings=3, drop=.35, m='Moss', stretch=1.):
    """Moss mat projected along d onto what has been built, spilling over edges."""
    c = Vector(c); d = Vector(d).normalized(); u = d.orthogonal().normalized(); w = d.cross(u)
    hit = tree.ray_cast(c, d)
    if hit[0] is None: print('  drape missed', tuple(c)); return
    mid = hit[0]; top = mid-d*lift*1.15; prev = [top]*n; ph = rng.uniform(0, 9); rows = []
    jag = [rng.uniform(.66, 1.25) for _ in range(n)]
    for k in range(1, rings+1):
        f = k/rings; row = []
        for i in range(n):
            a = i*tau/n+ph; o = (u*cos(a)*stretch+w*sin(a))*r*f*jag[i]; h = tree.ray_cast(c+o, d)
            up = lift*(1-f**2.2)*rng.uniform(.75, 1.3)-(.012 if k == rings else 0)
            if h[0] is not None and (h[0]-mid).dot(d) < drop: p = h[0]-d*up+h[1]*max(0, up)*.35
            else: p = prev[i]+d*r*.25*rng.uniform(.6, 1.5)+(prev[i]-mid).normalized()*.012
            row.append(p)
        rows.append(row); prev = row
    s = MATS[m][5]; uv = lambda p: ((p-c).dot(u)/s+ph, (p-c).dot(w)/s+(p-c).dot(d)/s*.7)
    def put(q, away=None):
        nn = newell(q); flat = abs(nn.normalized().dot(d)) < .05 if nn.length else 0
        bad = nn.dot(sum(q, Vector())/len(q)-mid) < 0 if flat else nn.dot(d) > 0
        q = q[::-1] if bad else q; faces.append((m, q, [uv(p) for p in q]))
    for i in range(n):
        j = (i+1) % n; put([top, rows[0][i], rows[0][j]])
        for a, b in zip(rows, rows[1:]): put([a[i], b[i], b[j], a[j]])

# ---------------------------------------------------------------- goblin stock
def mushroom(h, r, lean=0, yaw=None, n=9, spots=4, cap='FungusGlow', stem='Bone'):
    with at(0, 0, 0, rng.uniform(0, tau) if yaw is None else yaw, lean):
        lathe(stem, [(-.03, r*.30), (h*.45, r*.18), (h*.86, r*.20)], 6, cap=(False, False))
        prof = [(h-r*.28, r*.22, None), (h-r*.42, r*.94, 'FungusGill'), (h-r*.30, r, cap), (h+r*.06, r*.80, cap), (h+r*.32, r*.42, cap), (h+r*.40, r*.10, cap)]
        lathe(cap, [p if p[2] else p[:2] for p in prof], n, wob=.03, cap=(False, True))
        for k in range(spots):
            a = k*tau/spots+.4; q = .60+.12*(k % 2)
            with at(m=frame((sin(a)*r*q, h+r*.19-.05*r*(k % 2), cos(a)*r*q), (sin(a)*.6, 1, cos(a)*.6))): dome('FungusSpot', r*(.14+.05*(k % 2)), r*.07, 5, 1)
def lantern(s=1.):
    """Hex lantern, foot at y=0, 0.60 m tall at s=1. Emissive panes only."""
    P = lambda l: [(y*s, r*s) for y, r in l]
    lathe('Wrought', P([(0, .07), (.05, .17), (.09, .17)]), 6)
    lathe('AmberPane', P([(.09, .125), (.34, .155)]), 6, cap=(False, False))
    for a, b in zip(ring(.08*s, .145*s, 6), ring(.35*s, .175*s, 6)): tube('Wrought', [a, b], .014*s, 3, None)
    lathe('Orichalcum', P([(.335, .185), (.36, .19)]), 6)
    lathe('Wrought', P([(.36, .225), (.385, .215), (.45, .10), (.53, .055), (.55, .02)]), 6)
    loop('Wrought', (0, .585*s, 0), (0, 0, 1), .04*s, .011*s, 6, 3)
def crystal(h, r, n=6, a='Geode', b='GeodeDeep', shoulder=None):
    """Prism with an off-centre point, alternating facets."""
    lo, hi = ring(-.05, r*.78, n), ring(h*(shoulder or rng.uniform(.58, .70)), r, n)
    tip = V(rng.uniform(-.3, .3)*r, h, rng.uniform(-.3, .3)*r)
    for k in range(n):
        q = (k+1) % n
        face(a if k % 2 else b, [lo[k], lo[q], hi[q], hi[k]]); face(b if k % 2 else a, [hi[k], hi[q], tip])
def nail(bend=.02, r=.014, m='Tin'):
    """Hammered-in nail pointing +Z, its head knocked sideways."""
    a = rng.uniform(0, tau); e = V(cos(a)*bend, sin(a)*bend, .035)
    tube(m, [(0, 0, -.01), (0, 0, .018), e], r*.45, 4, None)
    with at(m=frame(e, e+V(0, 0, .02))): lathe(m, [(-.003, r), (.008, r*.85)], 6)
def hat(m, h=.5, r=.17, flop=(.1, 0), band='Orichalcum', stars=2, trim='Orichalcum'):
    """Wizard hat on y=0, tip bent toward flop (x, z)."""
    n = 10; f = V(flop[0], 0, flop[1]); ph = rng.uniform(0, 6)
    wave = lambda i, a: a*sin(i*tau/n*2+ph)
    B = lambda y, R, a=0: [p+V(0, wave(i, a), 0) for i, p in enumerate(ring(y, R, n))]
    rim, top, foot = B(.012, r*1.85, .022), B(.030, r*1.80, .022), B(.045, r)
    grid(m, [B(.012, r*.7), rim][::-1] if False else [B(.004, r*.6), rim]); grid(trim, [rim, top]); grid(m, [top, foot])
    P = [(.10, .97, 0), (.36, .72, .05), (.62, .46, .30), (.84, .26, .78), (.93, .10, 1.35)]
    rows = [[p+f*k for p in ring(h*y, r*q, n)] for y, q, k in P]
    grid(band, [foot, [p*1.0 for p in rows[0]]]); grid(m, rows); tip = f*1.8+V(0, h*.90, 0)
    for k in range(n): face(m, [rows[-1][k-1], rows[-1][k], tip])
    for j in range(stars):
        a = (.25, -1.0, 1.7, 2.9)[j]; y = (.34, .24, .28, .4)[j]*h; R = r*np.interp(y/h, [.10, .36, .62], [.97, .72, .46])
        d = V(sin(a), .35, cos(a))
        with at(m=frame(V(sin(a)*R, y, cos(a)*R)+f*.05+d*.004, (0, 1, 0), d)): star('Orichalcum', r*.30)
def kettle(r=.15, m='OldBrass'):
    """Brass kettle, foot at y=0, spout toward +X."""
    lathe(m, [(0, r*.72), (r*.18, r*.95), (r*.62, r*1.04), (r*1.05, r*.82), (r*1.25, r*.48), (r*1.30, r*.52, 'Orichalcum'), (r*1.42, r*.34), (r*1.48, r*.10)], 11, cap=(True, False))
    with at(0, r*1.46, 0): dome('Orichalcum', r*.13, r*.2, 6, 2)
    tube(m, [(r*.80, r*.45, 0), (r*1.30, r*.70, 0), (r*1.50, r*1.18, 0), (r*1.78, r*1.30, 0)], [r*.24, r*.16, r*.11, r*.13], 6, 'Onyx')
    tube('Wrought', [(r*.72*cos(t), r*1.15+r*.95*sin(t), 0) for t in [pi*k/8 for k in range(9)]], r*.065, 4)
def bundle(m, r, h=None, rope='Rope', n=9):
    """Tied swag sack on y=0 with a ruffled neck."""
    h = h or r*1.6; ph = rng.uniform(0, 6)
    def R(y, q, puck): return [p*(1+puck*sin(i*tau/n*3+ph))+V(0, y-p.y, 0) for i, p in enumerate(ring(y, q, n))]
    grid(m, [R(0, r*.7, .02), R(h*.16, r, .04), R(h*.45, r*1.02, .05), R(h*.70, r*.62, .08), R(h*.80, r*.22, .1), R(h*.93, r*.36, .28), R(h*1.02, r*.50, .34)])
    face(m, R(0, r*.7, .02)[::-1]); lip = R(h*1.02, r*.50, 0); c = V(0, h*.82, 0)
    for k in range(n): face(m, [lip[k-1], lip[k], c])
    coil((0, h*.80, 0), (0, 1, 0), r*.24, 2, r*.07, 7, rope)
def key(L=.2, m='Orichalcum'):
    """Old key hanging down from y=0."""
    loop(m, (0, -L*.17, 0), (0, 0, 1), L*.13, L*.045, 8, 4, 1.25)
    tube(m, [(0, -L*.32, 0), (0, -L, 0)], L*.045, 5)
    for y, w in ((.78, .20), (.94, .26)):
        with at(L*w*.5, -L*y, 0): plain(m, L*w, L*.10, L*.06)
def floppy(s=.2):
    """The other thing goblins steal. Stands on y=0 facing +Z."""
    prism('PaintPlum', [(-s/2, 0), (s/2, 0), (s/2, s*.88), (s*.40, s), (-s/2, s)], -s*.05, s*.05, s*.03)
    prism('Tin', [(-s*.28, s*.64), (s*.28, s*.64), (s*.28, s*1.005), (-s*.28, s*1.005)], 0, s*.065, s*.01)
    face('Onyx', [V(x*s, y*s, s*.068) for x, y in ((.06, .70), (.18, .70), (.18, .95), (.06, .95))])
    face('Bone', [V(x*s, y*s, s*.053) for x, y in ((-.36, .06), (.36, .06), (.36, .50), (-.36, .50))])

def mask(w, h, d, m, trim, jaw=.85, brow=1.0, eyes=(.17, .07, .085, .075), look=((.3, -.2), (-.4, .3)), nose=(.18, .05, 0), grin=(.34, .16, .10),
         teeth=((-.6, 1, 1), (-.2, 1, .7), (.35, 1, 1.2), (.05, -1, 1)), ears=None, tongue=False, stripes=()):
    """Carved goblin face about the origin, looking along +Z.
    eyes: spread, height, left radius, right radius. nose: length, girth, droop. grin: half width, opening, curl."""
    hw = lambda v: w/2*(jaw+(brow-jaw)*(v+1)/2)*max(0, 1-abs(v)**2.8)**.5
    def S(x, y, lift=0.):
        v = max(-.96, min(.96, 2*y/h)); u = max(-1, min(1, x/max(hw(v), 1e-4)))
        z = d*(1-abs(u)**2.4)**.6*(1-.35*v*v)
        z += (.20*d*exp(-((v-.42)/.16)**2)+.16*d*exp(-((abs(u)-.55)/.28)**2-((v+.10)/.22)**2))*(1-u*u)
        return V(x, y, z+lift)
    cols = [-1, -.88, -.58, -.25, .0, .25, .58, .88, 1]; vs = [-.97, -.80, -.52, -.24, .04, .30, .46, .72, .97]; rows = []
    for v in vs:
        r = [S(u*hw(v), v*h/2) for u in cols]; rows.append([r[0]-V(0, 0, .06)]+r+[r[-1]-V(0, 0, .06)])
    grid(m, rows, False)
    back = [r[-1] for r in rows]+[r[0] for r in rows[::-1]]; back = [V(p.x, p.y, -.06) for p in back]; face('Ringwood', back[::-1])
    for r, s in ((rows[0], 1), (rows[-1], -1)): face(m, (r if s < 0 else r[::-1]))
    sp, ey, rl, rr = eyes
    for sx, r, lk in ((-1, rl, look[0]), (1, rr, look[1])):
        c = S(sx*sp, ey); nrm = V(sx*.18, 0, 1).normalized()
        e = [S(c.x+r*1.42*sin(k*tau/10), c.y+r*1.35*cos(k*tau/10), .006) for k in range(10)]; e2 = S(c.x, c.y, .012)
        for k in range(10): face('Onyx', [e[k], e[k-1], e2])
        with at(m=frame(c-nrm*r*.10, nrm, (0, 1, 0))):
            dome('Bone', r, r*.80, 9, 3); q = V(-lk[0], 2.0, lk[1]).normalized()
            with at(m=frame(V(q.x*r, q.y*r*.80, q.z*r)*.97, q)): dome('Onyx', r*.36, r*.13, 6, 1)
        b = [S(sx*(sp-r*1.25), ey+r*(1.15+look[0][1]*.2), .02), S(sx*sp, ey+r*1.65, .035), S(sx*(sp+r*1.35), ey+r*1.35, .0)]
        tube(trim, b, [r*.34, r*.42, r*.16], 5)
    L, g, droop = nose; a = S(0, ey-.01)
    tube(m, [a-V(0, -.03, .03), a+V(0, -.02, L*.45), a+V(.015, -.05-droop*.5, L*.85), a+V(.02, -.07-droop, L)], [g*.7, g, g*1.25, g*.55], 7)
    W, op, cu = grin; my = -h*.23; N = 8
    up = lambda t: my+cu*t*t; lo = lambda t: my+cu*t*t-op*(1-t*t)**.7
    T = [-1+2*i/N for i in range(N+1)]
    for a, b in zip(T, T[1:]):
        for f0, f1 in ((0, .5), (.5, 1)):
            q = [S(t*W, lo(t)+(up(t)-lo(t))*f, .007) for t, f in ((a, f0), (b, f0), (b, f1), (a, f1))]; face('Onyx', q)
    for f in (up, lo): tube(trim, [S(t*W*1.03, f(t), .010) for t in T], ramp([.008, .017, .020, .017, .008], N+1), 4, None)
    for t, sgn, k in teeth:
        y = (up if sgn > 0 else lo)(t); c = S(t*W, y, .004); q = op*.30*k; l = op*.62*k*sgn; tw = rng.uniform(-.25, .25)*q
        top = [c+V(x*q, 0, z) for x, z in ((-1, -.01), (1, -.01), (.9, .032), (-.9, .032))]
        bot = [S(t*W+x*q*.62+tw, y-l, .004)+V(0, 0, z) for x, z in ((-1, -.01), (1, -.01), (1, .022), (-1, .022))]
        o = sum(top+bot, Vector())/8
        for i in range(4): out('Bone', [top[i-1], top[i], bot[i], bot[i-1]], o)
        out('Bone', bot, o)
    if tongue:
        c = S(W*.18, my-op*.45, .012); leaf('Wine', [c, c+V(.01, -.05, .05), c+V(.02, -.16, .045), c+V(.045, -.25, .02), c+V(.055, -.28, .015)], [.10, .13, .13, .10, .03], .035, (1, 0, 0))
    for sx, (l, rise, wd) in zip((-1, 1), ears or ()):
        x = hw(.16)*.93; p = V(sx*x, h*.08, .02)
        leaf(m, [p, p+V(sx*l*.35, rise*.3, .02), p+V(sx*l*.7, rise*.65, .015), p+V(sx*l, rise, -.02)], [wd*.62, wd, wd*.62, .012], .05, (0, 1, 0), inner=trim)
    for pts, wd in stripes:
        for sx in (-1, 1):
            for a, b in zip(pts, pts[1:]):
                a2, b2 = V(sx*a[0], a[1], 0), V(sx*b[0], b[1], 0); s = (b2-a2).cross(V(0, 0, 1)).normalized()*wd/2
                q = [S(p.x, p.y, .006) for p in (a2-s, b2-s, b2+s, a2+s)]; face(trim, q if newell(q).z > 0 else q[::-1])

# ---------------------------------------------------------------- 1 totem
def totem():
    ctrl = [(-.02, 0, 0), (.06, .55, 0), (-.05, 1.15, -.01), (.07, 1.80, 0), (-.05, 2.35, 0), (.03, 2.80, -.02)]
    P = spline(ctrl, 13); tube('Driftwood', P, ramp([.23, .17, .155, .15, .135, .13], 13), 9, 'top', .07)
    on = lambda y: min(spline(ctrl, 60), key=lambda p: abs(p.y-y))
    for a, l in ((.5, .40), (1.9, .44), (3.2, .38), (4.4, .46), (5.6, .36)):     # clutching roots
        d = V(sin(a), 0, cos(a)); tube('Driftwood', [d*.08+V(0, .34, 0), d*.22+V(0, .16, 0), d*l*.8+V(0, .05, 0), d*l*1.12+V(0, .0, 0)], [.10, .085, .055, .02], 6, wob=.08)
    for a, r, s in ((.95, .36, .24), (2.6, .36, .27), (3.9, .38, .22), (5.05, .36, .26), (0.0, .40, .17)):
        with at(sin(a)*r, 0, cos(a)*r, a): rock('Cobble', s*1.2, s*.8, s, .22, 1)
    p = on(.74)                                                                  # the boss, very pleased
    with at(p.x, .76, .06, -.10, -.04, .07):
        mask(.78, .72, .24, 'PaintRed', 'PaintOchre', 1.0, .86, (.165, .10, .085, .105), ((.5, -.3), (-.5, .1)), (.20, .055, .06), (.29, .17, .12),
             ((-.75, 1, .8), (-.38, 1, 1.1), (.10, 1, .8), (.62, 1, 1.2), (-.12, -1, 1.1), (.42, -1, .8)), ((.27, .16, .24), (.25, .07, .22)), stripes=(([(.27, .02), (.34, -.06)], .03), ([(.24, -.02), (.31, -.10)], .03)))
    p = on(1.44)                                                                 # the rude one
    with at(p.x, 1.45, .06, .16, .02, -.09):
        mask(.56, .72, .22, 'PaintTeal', 'PaintPlum', .74, 1.0, (.125, .12, .095, .06), ((.1, .5), (.6, -.4)), (.27, .042, .10), (.19, .14, .05),
             ((-.55, 1, 1), (.0, 1, 1.0), (.55, 1, .8)), tongue=True, stripes=(([(0, .30), (.05, .24)], .03),))
        for s in (-1, 1): tube('Bone', [(s*.17, .27, .06), (s*.27, .36, .07), (s*.29, .47, .10)], [.045, .032, .006], 6)
    p = on(2.18)                                                                 # the lookout, not looking
    with at(p.x, 2.19, .05, -.14, -.05, .11):
        mask(.60, .54, .20, 'PaintOchre', 'PaintRed', .80, 1.0, (.135, .05, .10, .08), ((-.8, .5), (.8, -.6)), (.15, .05, .0), (.20, .11, -.04),
             ((-.5, -1, 1.2), (.45, -1, 1.4), (0, 1, .8)), ((.20, .20, .20), (.22, .03, .20)), stripes=(([(.0, .16), (.07, .21)], .025),))
    # Crossbeam with the takings.
    tube('Bark', spline([(-.56, 1.86, .00), (-.2, 1.80, -.08), (.2, 1.86, -.08), (.57, 1.96, .02)], 6), [.03, .042, .05, .048, .04, .025], 6, 'cut', .08)
    coil(on(1.84), (.1, 1, 0), .175, 3, .018, 10); coil(on(.32), (0, 1, 0), .215, 3, .018, 10)
    tube('Rope', [(-.50, 1.86, 0), (-.50, 1.70, .03)], .009, 3, None)
    loop('OldBrass', (-.50, 1.635, .03), (.25, 0, 1), .062, .010, 10, 4)
    for x, r, l, y in ((-.535, -.28, .25, .35), (-.495, .05, .30, -.25), (-.46, .34, .22, .2)):
        with at(x, 1.59, .035, y, 0, r): key(l)
    tube('Rope', [(.50, 1.94, .01), (.50, 1.74, .03)], .009, 3, None)
    with at(.50, 1.38, .03, 0, .06, .10):                                        # stolen potion, still lit
        lathe('Potion', [(0, .06), (.02, .092), (.10, .102), (.17, .075), (.22, .036)], 9, cap=(True, False))
        lathe('Tin', [(.215, .036), (.30, .034), (.305, .046), (.325, .046)], 8, cap=(False, True)); lathe('Heartwood', [(.32, .028), (.365, .034)], 6)
        coil((0, .25, 0), (0, 1, 0), .036, 2, .009, 7)
        with at(0, .09, .100): star('FungusSpot', .045, 4, .2, .3)
    top = on(2.8)                                                                # mushroom crown
    with at(top.x, 2.76, -.01, 0, 0, -.07): mushroom(.53, .27, .02, 0, 12, 7)
    for a, h, r, l in ((.3, .30, .125, .50), (1.45, .24, .105, .75), (2.7, .33, .12, .55), (3.9, .25, .10, .75), (5.2, .36, .13, .50)):
        with at(top.x+sin(a)*.09, 2.70, -.01+cos(a)*.09, a): mushroom(h, r, l, 0, 8, 3)
    t = bvh()
    for x, y, z, r, d in ((.0, 3, -.12, .10, (0, -1, 0)), (-.34, .7, -.24, .15, (0, -1, 0)), (.34, .6, .24, .13, (0, -1, 0)), (-.05, .85, -1, .16, (0, 0, 1)), (.02, 1.95, -1, .13, (0, 0, 1))): drape(t, (x, y, z), r, d, .03, 8, 2, .15)

# ---------------------------------------------------------------- 2 loot cart
def cart():
    wx = .10
    def wheel_rim(r, w, th, m, n=16, egg=.0):
        prof = [(r, -w/2), (r, w/2), (r-th, w/2), (r-th, -w/2)]
        rows = [[V(q*(1+egg*sin(2*i*tau/n))*sin(i*tau/n), q*(1+egg*sin(2*i*tau/n))*cos(i*tau/n), z) for q, z in prof] for i in range(n)]
        for i in range(n):
            for j in range(4):
                a, b = rows[i-1], rows[i]; q = [a[j-1], a[j], b[j], b[j-1]]; o = V(sin((i-.5)*tau/n), cos((i-.5)*tau/n), 0)*(r-th/2)
                out(m, q, o)
    with at(wx, .425, .52, 0, 0, .2):                                            # wheel one: spokes, a patch and an iron tyre
        wheel_rim(.395, .07, .07, 'Driftwood', 16); wheel_rim(.42, .05, .028, 'Rust', 16)
        for k in range(7):
            a = k*tau/7
            if k == 2: tube('Bone', [(0, 0, 0), (sin(a)*.19, cos(a)*.19, .012), (sin(a+.05)*.36, cos(a+.05)*.36, 0)], [.03, .020, .034], 5)   # repair
            else: tube('Driftwood', [(0, 0, 0), (sin(a)*.35, cos(a)*.35, 0)], [.026, .020], 5, None)
        with at(pitch=pi/2): lathe('Bark', [(-.07, .07), (.05, .075), (.09, .05)], 9); lathe('OldBrass', [(.085, .04), (.12, .03)], 7)
        with at(.375*sin(.9), .375*cos(.9), .035, 0, 0, -.9): plain('Tin', .16, .085, .02)
    with at(wx, .345, -.50):                                                     # wheel two: a barrel lid
        for i, (x0, x1) in enumerate(((-.34, -.13), (-.12, .09), (.10, .34))):
            R = .34; arc = lambda x: sqrt(max(0, R*R-x*x)); xs = [x0+(x1-x0)*k/4 for k in range(5)]; c = PLANKS[i*2]
            poly = [(x, -arc(x)) for x in xs]+[(x, arc(x)) for x in xs[::-1]]; poly = [p for k, p in enumerate(poly) if k == 0 or (V(*p, 0)-V(*poly[k-1], 0)).length > 1e-3]
            if (V(*poly[0], 0)-V(*poly[-1], 0)).length < 1e-3: poly.pop()
            prism('Walnut', poly, -.03, .03, .008, lambda p: ((c[0]+(c[1]-c[0])*(p.x-x0)/(x1-x0))/100, p.y/1.5))
        with at(0, .0, -.045, 0, 0, .5): board(.62, .10, .035, 1, .004)
        with at(pitch=-pi/2): lathe('OldBrass', [(.02, .06), (.10, .045)], 8)
    tube('Bark', [(wx, .345, -.53), (wx, .425, .55)], .038, 6)
    with at(0, .47, 0, 0, -.08, .035):                                           # everything above the axle leans
        for z, k in ((.27, 0), (-.27, 1)):
            tube('Driftwood', spline([(.80, -.01, z), (.2, .0, z*1.02), (-.55, .03, z*1.0), (-.85, .10+.03*k, z*1.15), (-1.17, .17-.05*k, z*1.05)], 8), ramp([.042, .045, .042, .036, .030], 8), 6, 'cut', .06)
            coil((-1.03, .148-.03*k, z*1.09), (1, -.25, 0), .036, 4, .012, 7, 'Wine' if k else 'Rope')
        tube('Bark', [(-.52, .02, .27), (-.60, -.24, .30), (-.60, -.475+.022, .30)], [.036, .032, .036], 6)
        tube('Bark', [(-.52, .02, -.27), (-.60, -.24, -.30), (-.60, -.475-.026, -.30)], [.036, .032, .036], 6)
        tube('Driftwood', [(-.59, -.17, .33), (-.59, -.20, -.33)], .024, 5)
        for i in range(5):                                                       # floor
            with at(-.50+i*.27, .055, 0, pi/2, -pi/2): board(.72, .245, .035, 1, .006)
        for s in (-1, 1):                                                        # raked slat sides, none of them matching
            for j, (L, w, dx, m) in enumerate(((1.36, .16, .05, 'Walnut'), (1.44, .13, .06, 'Walnut'))):
                with at(dx, .15+j*.17, s*(.385+j*.045), 0 if s > 0 else pi, -.26, rng.uniform(-.045, .045)): board(L, w, .032, 3, .010, 1 if j else 0)
            for x in (-.50, .10, .66): tube('Driftwood', [(x, .02, s*.385), (x+.01, .42+.05*(x > .5), s*.50)], [.027, .022], 5, 'cut', .06)
        for x, dirx in ((-.60, -1), (.78, 1)):
            for j in (0, 1):
                with at(x+dirx*j*.035, .15+j*.165, 0, pi/2*dirx, -.2, rng.uniform(-.04, .04)): board(.76+j*.08, .15, .03, 2, .008)
        with at(.40, .24, .455, 0, -.26, .12): plain('Tin', .23, .20, .012); [None for _ in ()]
        for x, y in ((.30, .33), (.50, .31), (.31, .16), (.49, .15)):
            with at(x, y, .455+(y-.24)*.27, 0, -.26): nail(.012, .013, 'OldBrass')
        # Plunder. A sagging blanket under everything, then the good stuff.
        with at(.08, .06, 0): rock('Plaid', 1.38, .42, .92, .16, 2, .2)
        with at(-.36, .32, .10, .3, 0, .22): bundle('Burlap', .20, .33)
        with at(.55, .30, -.10, .5, .1, -.25): bundle('PaintTeal', .19, .32)
        with at(.02, .38, -.24, 1, -.2, 0): bundle('Burlap', .19, .30)
        with at(.02, .40, .16, .3, .16, .10): hat('Ultramarine', .46, .175, (.09, .03), stars=3)
        with at(-.36, .57, -.12, -.4, -.10, .20): hat('HatViolet', .34, .145, (-.09, .02), 'Wine', 2)
        with at(.50, .44, .25, -.5, .50, -.20): hat('Wine', .36, .135, (.08, -.02), stars=2)
        with at(.30, .53, -.16, .5, .1, -.12): kettle(.135)
        for x, y, z, h, r, d, c in ((.28, .33, .34, .30, .055, (.25, 1, .5), 0), (.20, .34, .36, .20, .042, (-.4, 1, .6), 1), (-.17, .36, .32, .27, .05, (-.25, 1, .5), 1), (.70, .30, .16, .30, .055, (.5, 1, .1), 1), (.72, .30, .04, .22, .045, (.7, 1, -.3), 0), (-.18, .40, -.34, .28, .05, (0, 1, -.5), 0)):
            with at(m=frame((x, y, z), d)): crystal(h, r, 6, *(('RuneCyan', 'RuneDeep') if c else ('Geode', 'GeodeDeep')))
        with at(-.52, .33, .30, .35, -.25, .30): floppy(.23)
        tube('Rope', [(-.18, .42, .50), (-.18, .34, .545)], .010, 3, None)        # spare kettle, swinging
        with at(-.18, .135, .60, .2, .04, .1): kettle(.095, 'Orichalcum')

# ---------------------------------------------------------------- 3 snare trap
STROKES = {'F': [(0, 0, 0, 4), (0, 4, 2, 4), (0, 2.1, 1.5, 2.1)], 'Я': [(2, 0, 2, 4), (2, 4, 0, 3.6), (0, 3.6, 0, 2.4), (0, 2.4, 2, 2), (1.2, 2, 0, 0)],
           'E': [(0, 0, 0, 4), (0, 4, 1.9, 4), (0, 2.1, 1.5, 2), (0, 0, 2, .2)], '!': [(1, 4, 1, 1.4), (1, .5, 1, 0)]}
def scrawl(text, h, m, w=.02, z=0.):
    """Wobbly brush lettering on the XY plane, centred."""
    k = h/4; adv = k*2.9; x0 = -adv*len(text)/2+k*.45
    for i, ch in enumerate(text):
        dy = rng.uniform(-.12, .12)*h
        for a, b, c, d in STROKES[ch]:
            p, q = V(x0+i*adv+a*k, b*k-h/2+dy, z), V(x0+i*adv+c*k, d*k-h/2+dy, z); t = (q-p).normalized(); s = V(-t.y, t.x, 0)*w/2; p -= t*w*.3; q += t*w*.3
            face(m, [p-s*1.15, q-s*.8, q+s*.8, p+s*1.15])
def snare():
    tilt = .56; L, H, W = 1.24, .86, .56
    stick = lambda a, b, r=.032, m='Driftwood', bow=(0, 0, 0), n=6: tube(m, [Vector(a), (Vector(a)+Vector(b))/2+Vector(bow), Vector(b)], [r*1.08, r, r*.9], n, 'cut' if m != 'Rust' else 'same', .07 if m != 'Rust' else 0)
    with at(-.74, .035, 0, 0, 0, tilt):
        for z in (-W, W):
            stick((-.10, 0, z), (L+.10, .02, z), .042, bow=(0, .015, 0)); stick((-.08, H, z*.94), (L+.12, H-.02, z*.94), .038, bow=(0, .03, 0))
        for x in (0, L):
            stick((x, .045, -W-.10), (x, .055, W+.10), .038); stick((x, H+.045, -W-.06), (x, H+.04, W+.08), .036)
            for z in (-W, W): stick((x, -.05 if x else 0, z), (x, H+.15, z*.93), .042, bow=(.02 if x else -.02, 0, 0))
        for z in (-W, W):                                                        # bars: branch, bent iron, branch...
            s = 1 if z > 0 else -1
            for i, x in enumerate((.22, .43, .64, .85, 1.05)):
                if i % 2 == 0: stick((x+.02, -.03, z*.97), (x-.02, H+.05, z*.92), .022, 'Bark', (rng.uniform(-.03, .03), 0, 0), 5)
                else: tube('Rust', [(x, 0, z), (x+(.07 if i == 1 else -.05), H*.36, z+s*.055), (x-.04, H*.68, z+s*.01), (x, H, z*.94)], .015, 5)
        for x in (0, L):
            for i, z in enumerate((-.28, 0, .28)):
                if i == 1: tube('Rust', [(x, .03, 0), (x+(.09 if x else -.05), H*.5, .05), (x, H+.03, 0)], .015, 5)
                else: stick((x, 0, z), (x, H+.06, z*1.1), .022, 'Bark', n=5)
        for i, z in enumerate((-.30, -.04, .24)):                                # lid
            if i == 1: tube('Rust', [(-.03, H+.06, z), (L*.4, H+.075, z+.09), (L+.05, H+.05, z)], .015, 5)
            else: stick((-.06, H+.06, z), (L+.06, H+.06, z*.8), .024, 'Bark', n=5)
        with at(.40, H+.105, .02, .12, -pi/2): board(.98, .19, .032, 2, .01, 2)
        with at(.80, H+.10, .03, pi/2-.15, -pi/2): board(1.12, .17, .03, 2, .01, 1)
        with at(.60, H+.10, 0, .4): rock('Cobble', .42, .24, .36, .2, 1, .15)     # weight, strapped on
        for a in (0, 1.35): tube('Rope', [V(.60, H+.09, 0)+V(cos(a)*.24*cos(t), .262*sin(t), sin(a)*.24*cos(t))+V(sin(a)*.23*cos(t)*0, 0, 0) for t in [pi*k/6 for k in range(7)]], .014, 4, None)
        for x in (0, L):
            for z in (-W, W):
                coil((x, .025, z), (0, 1, 0), .058, 3, .014, 7); coil((x, H+.02, z*.94), (1, 0, 0) if x else (0, 1, 0), .056, 3, .014, 7)
    # Forked prop, trip line and the world's most suspicious treasure.
    e = V(-.74+cos(tilt)*L-sin(tilt)*.0, .035+sin(tilt)*L, .30)
    tube('Driftwood', [(.42, 0, .36), (.37, .34, .32), (e.x-.01, e.y-.07, e.z)], [.034, .028, .032], 6, 'cut', .07)
    for s in (-1, 1): tube('Driftwood', [(e.x-.005, e.y-.11, e.z), (e.x+.0, e.y-.01, e.z+s*.085), (e.x+.0, e.y+.08, e.z+s*.10)], [.028, .022, .014], 5)
    tube('Rope', spline([(.39, .20, .345), (.28, .10, .30), (.13, .16, .16)], 6), .010, 4, None); coil((.392, .20, .345), (-.1, 1, 0), .034, 3, .011, 6)
    with at(.02, 0, .02):
        for x, a in ((-.13, .06), (.13, -.05)):
            with at(x, .025, 0, pi/2+a, -pi/2): board(.52, .23, .045, 1, .004)
        with at(0, .07, 0): rock('Moss', .44, .10, .40, .2, 1, .3)
        with at(0, .10, 0, .35, 0, -.10):
            crystal(.70, .17, 6, 'GoldGlow', 'GoldDeep', .66); coil((0, .13, 0), (0, 1, 0), .152, 2, .015, 8, 'Wine')
            for s in (-1, 1): leaf('Wine', [(s*.01, .13, .165), (s*.08, .18, .20), (s*.14, .14, .19), (s*.05, .11, .18)], [.02, .07, .07, .02], .015, (0, 1, 0))   # a bow. of course
        for x, z, h, r, d in ((.17, .14, .22, .05, (.5, 1, .4)), (-.17, .12, .26, .055, (-.5, 1, .3)), (-.08, -.18, .22, .05, (-.2, 1, -.6))):
            with at(m=frame((x, .08, z), d)): crystal(h, r, 5, 'GoldGlow', 'GoldDeep')
    with at(.70, 0, -.05, -.16, .03, -.09):                                       # honest signage
        tube('Bark', [(0, 0, 0), (.02, .5, 0), (-.01, 1.02, 0)], [.038, .032, .030], 6, 'cut', .07)
        with at(-.02, .80, .05, 0, 0, .10):
            prism('Heartwood', [(-.20, -.12), (.17, -.13), (.19, .11), (-.19, .12), (-.31, .0)], -.018, .02, .010, side='Ringwood')
            with at(-.01, .02, .0225): scrawl('FЯEE!', .115, 'PaintRed', .021)
            with at(.0, -.085, .0225): face('PaintRed', [(-.16, -.01, 0), (.12, -.012, 0), (.12, .006, 0), (-.16, .008, 0)]); face('PaintRed', [(-.22, 0, 0), (-.15, -.032, 0), (-.15, .032, 0)])
            for x, y in ((.02, .09), (.03, -.045)):
                with at(x, y, .018): nail(.015, .014)
    for x, z, s in ((-.80, .40, .2), (.62, .32, .17), (-.72, -.62, .22), (.74, -.22, .18)):
        with at(x, 0, z, x*9): rock('Cobble', s, s*.6, s*.85, .2, 1)
    t = bvh()
    for x, z, r in ((-.55, .52, .14), (-.35, -.50, .15), (.0, .53, .11)): drape(t, (x, 2.4, z), r, (0, -1, 0), .03, 8, 2, .12)
    for x, z, w in ((-.70, .14, .30), (.58, .12, .22), (.30, -.52, .30)):
        with at(x, 0, z, z*7): rock('Moss', w, .07, w*.8, .3, 1, .3)
    with at(-.78, .02, .16): mushroom(.17, .07, .1, 0, 7, 3)

# ---------------------------------------------------------------- 4 stew cauldron
def cauldron():
    n = 12
    lathe('Char', [(0, .70), (.035, .62), (.06, .3)], 14, wob=.05)
    for k in range(n):
        a = k*tau/n+.13; s = rng.uniform(.82, 1.15); r = .70
        with at(sin(a)*r, 0, cos(a)*r, a+rng.uniform(-.2, .2)): rock('Cobble', .33*s, .21*s, .25, .2, 1, .22)
    for k in range(17):                                                          # ember stones
        a = k*2.4; r = .52*sqrt((k+.7)/17)
        with at(sin(a)*r, .035, cos(a)*r, a): rock('EmberGlow' if k % 3 else 'Char', .19, .14, .16, .35, 1, .1)
    for a in (.4, 2.5, 4.3):
        d = V(sin(a), 0, cos(a)); q = V(d.z, 0, -d.x)*.08
        tube('Bark', [d*.62+q+V(0, .20, 0), d*.34+q+V(0, .15, 0)], [.055, .05], 6, 'cut', .08); tube('EmberGlow', [d*.35+q+V(0, .152, 0), d*.22+q+V(0, .13, 0)], [.047, .03], 6)
    y0 = .29
    with at(0, y0, 0, 0, .015, -.035):
        prof = [(0, .16), (.035, .32), (.14, .475), (.30, .555), (.46, .55), (.60, .485), (.665, .450), (.69, .53), (.735, .55), (.755, .53)]
        lathe('PotIron', prof, 18, wob=.012, cap=(True, False))
        rows = [ring(y, r, 18) for y, r in ((.755, .53), (.75, .465), (.66, .435))]; grid('PotIron', rows)
        for y, r in ((.385, .562),): lathe('OldBrass', [(y-.022, r-.012), (y-.015, r+.010), (y+.015, r+.010), (y+.022, r-.012)], 18, cap=(False, False))
        for k in range(9):
            a = k*tau/9+.35
            with at(m=frame((sin(a)*.572, .385, cos(a)*.572), (sin(a), 0, cos(a)))): dome('Orichalcum', .022, .016, 5, 1)
        for a in (.62, 2.72, 4.80): tube('PotIron', [(.36*sin(a), .06, .36*cos(a)), (.42*sin(a), -.07, .42*cos(a)), (.46*sin(a), -.21, .46*cos(a))], [.07, .05, .065], 6)
        # Stew: lumpy skin, foam at the rim, fat bubbles.
        R = [[p+V(0, .014*sin(i*2.1+k), 0) for i, p in enumerate(ring(.70, r, 16))] for k, r in enumerate((.452, .39, .25))]
        for a, b, m in ((R[0], R[1], 'StewFoam'), (R[1], R[2], 'StewGlow')): grid(m, [a, b])
        c = V(0, .715, 0)
        for k in range(16): face('StewDeep' if k % 5 == 0 else 'StewGlow', [R[2][k-1], R[2][k], c])
        for x, z, r, m in ((-.20, .20, .115, 'StewGlow'), (-.04, .30, .07, 'StewFoam'), (.13, .22, .09, 'StewGlow'), (-.31, .05, .075, 'StewFoam'), (-.14, -.02, .09, 'StewGlow'), (.02, .10, .055, 'StewFoam'), (.05, -.27, .10, 'StewGlow'), (-.22, -.22, .08, 'StewFoam'), (.30, .02, .05, 'StewFoam')):
            with at(x, .70, z): dome(m, r, r*1.05, 9, 3)
            with at(x-r*.35, .70+r*.86, z+r*.35): dome('FungusSpot', r*.2, r*.12, 5, 1)
        for a, l, w in ((.35, .34, .085), (.62, .17, .05), (-.62, .24, .07), (2.6, .28, .08), (4.2, .20, .06)):   # boiled over
            d = V(sin(a), 0, cos(a)); path = [d*.45+V(0, .72, 0), d*.50+V(0, .772, 0), d*.562+V(0, .735, 0)]; pr = [(y, r) for y, r in prof[::-1]]
            ys = np.linspace(.69, .69-l, 4); path += [d*(float(np.interp(y, [p[0] for p in prof], [p[1] for p in prof]))+.012)+V(0, float(y), 0) for y in ys]
            leaf('StewGlow', path, [w*.8, w*1.1, w, w*.62, w*.55, w*.75, w*.85], .032, (d.z, 0, -d.x))
        # Cast goblin nose with a ring through it, front and centre-left.
        for a in (-.12, pi-.12):
            with at(m=frame((sin(a)*.545, .53, cos(a)*.545), (0, 1, 0), (sin(a), .2, cos(a)))):
                for s in (-1, 1):
                    with at(s*.085, .055, .0, pitch=pi/2): dome('OldBrass', .045, .03, 7, 2)
                    with at(s*.082, .05, .028, pitch=pi/2): dome('Onyx', .018, .010, 5, 1)
                    leaf('PotIron', [(s*.12, .03, .0), (s*.20, .08, .03), (s*.28, .13, .01)], [.07, .08, .01], .03, (0, 1, 0))
                tube('PotIron', [(0, .06, -.02), (0, .0, .07), (0, -.05, .085)], [.03, .042, .025], 6)
                loop('Orichalcum', (0, -.105, .085), (0, .25, 1), .068, .012, 10, 4)
        # Ladle fit for a bigger goblin.
        tube('Driftwood', spline([(.17, .62, -.06), (.36, .80, -.12), (.62, 1.02, -.18), (.86, 1.17, -.22)], 7), [.032, .036, .036, .034, .036, .042, .036], 7, 'cut', .05)
        coil((.70, 1.075, -.195), (.8, .55, -.13), .037, 4, .012, 7, 'Wine')
        with at(m=frame((.12, .705, -.09), (-.25, 1, .15))):
            b = [ring(y, r, 10) for y, r in ((-.10, .05), (-.05, .125), (.045, .155), (.055, .13), (.0, .10))]; grid('Driftwood', b); face('Driftwood', b[0][::-1]); face('StewFoam', b[-1])
        with at(-.33, .69, -.20, .6, .5, .35):                                   # soup bone
            tube('Bone', [(0, 0, 0), (0, .20, 0)], [.028, .024], 6)
            for s in (-1, 1):
                with at(s*.026, .20, 0): dome('Bone', .034, .036, 6, 2)
    # Skewered mushrooms, toasting.
    for a, l, h, caps in ((-1.25, .92, .78, 3), (1.18, .92, .62, 2), (-2.2, .90, .70, 2), (-.72, .90, .52, 2)):
        d = V(sin(a), 0, cos(a)); foot = d*l; tip = d*.60+V(0, h, 0); u = (tip-foot).normalized()
        if a == -1.25: tip = d*.72+V(0, h, 0); u = (tip-foot).normalized()
        tube('Driftwood', [foot, foot.lerp(tip, .5)+d*.015, tip+u*.05], [.017, .015, .004], 5)
        for k in range(caps):
            with at(m=frame(tip-u*(.05+.125*k), u, d)):
                r = .068+.010*((k+caps) % 2)
                lathe('Bone', [(-.055, .026), (-.02, .022)], 6, cap=(True, False)); lathe('PaintOchre' if k % 2 else 'PaintRed', [(-.022, .022), (-.024, r, 'Bone'), (.008, r*.96), (.035, r*.66), (.048, r*.2)], 8, cap=(False, True))
                for j in range(3):
                    b = j*tau/3+k
                    with at(m=frame((sin(b)*r*.72, .026, cos(b)*r*.72), (sin(b)*.6, 1, cos(b)*.6))): dome('Bone', .013, .008, 4, 1)
    t = bvh()
    for x, y, z, r, d in ((-.42, .82, 1, .15, (0, 0, -1)), (.36, .56, 1, .13, (0, 0, -1)), (1.4, .72, .1, .17, (-1, 0, 0)), (-1.4, .60, -.15, .17, (1, 0, 0)), (.2, .72, -1.4, .20, (0, 0, 1)), (-.2, 2, .72, .15, (0, -1, 0)), (.68, 2, -.16, .16, (0, -1, 0)), (-.50, 2, -.50, .16, (0, -1, 0)), (.55, 2, .45, .13, (0, -1, 0))): drape(t, (x, y, z), r, d, .026, 9, 2, .16)

# ---------------------------------------------------------------- 5 burrow door
def burrow():
    cy, z0 = .86, .50; N = 24
    def bank(a, r, z, k):
        """One ring of the mound around the doorway."""
        x = sin(a)*r*1.0; y = cy+cos(a)*r*(1. if cos(a) > 0 else .95)
        if r > .9: q = noise.noise(V(x*1.5, y*1.5, z*1.5+4)); x *= 1+.07*q; y += .13*q*(y > .3); z += .09*q
        lim = 1.10; x = max(-lim, min(lim, x*(1+.10*max(0, 1-y)*(r > .9))))
        return V(x, max(0, y), z)
    prof = [(.80, z0-.20), (.81, z0), (.93, z0+.02), (1.05, z0-.16), (1.10, z0-.50), (1.05, z0-.86), (.82, z0-1.18), (.45, z0-1.36)]
    rows = [[bank(-i*tau/N, r, z, k) for i in range(N)] for k, (r, z) in enumerate(prof)]
    for k in range(len(rows)-1):
        for i in range(N):
            j = (i+1) % N; q = [rows[k][i], rows[k+1][i], rows[k+1][j], rows[k][j]]
            if max(p.y for p in q) < 1e-4: continue
            face('Bark' if k == 0 else 'Earth', q)
    c = sum(rows[-1], Vector())/N
    for i in range(N): face('Earth', [rows[-1][i], c, rows[-1][(i+1) % N]])
    # Door of clipped planks.
    R = .79; zd = z0-.10; arc = lambda x: sqrt(max(0, R*R-x*x)); X = [-.79, -.50, -.24, .03, .27, .53, .79]
    with at(0, cy, zd):
        for i, (a, b) in enumerate(zip(X, X[1:])):
            a += .006; b -= .006; xs = [a+(b-a)*k/4 for k in range(5)]; c = PLANKS[(i*5+2) % 6]; v0 = rng.random(); poly = [(x, -arc(x)) for x in xs]+[(x, arc(x)) for x in xs[::-1]]
            clean = []
            for p in poly:
                if not clean or (V(*p, 0)-V(*clean[-1], 0)).length > .012: clean.append(p)
            if (V(*clean[0], 0)-V(*clean[-1], 0)).length < .012: clean.pop()
            dz = rng.uniform(-.008, .012); prism('Walnut', clean, -.05, .02+dz, .012, lambda p: ((c[0]+(c[1]-c[0])*(p.x-a)/(b-a))/100, v0+p.y/1.5))
        for y, r, w in ((.40, .05, .10), (-.42, -.07, .11)):                       # crossbars, one snapped
            with at(-.02, y, .045, 0, 0, r): board(1.28, w, .045, 3, .008, 1 if y > 0 else 0)
        for y, r in ((.40, .05), (-.42, -.07)):                                   # bent strap hinges
            with at(-.62, y-r*.6, .078, 0, 0, r): leaf('Wrought', [(-.10, 0, -.01), (.05, 0, .0), (.24, .0, .008), (.36, .04, .012), (.43, .10, .02)], [.075, .07, .055, .05, .01], .022, (0, 1, 0), 4)
        # Peephole, occupied.
        prism('Wrought', [(-.19, .10), (.13, .10), (.13, .22), (.07, .285), (-.13, .285), (-.19, .22)], 0, .045, .012)
        with at(-.03, .185, .0465):
            face('Onyx', [(-.135, -.062, 0), (.135, -.062, 0), (.135, .032, 0), (.085, .078, 0), (-.085, .078, 0), (-.135, .032, 0)])
            for s, r in ((-1, .034), (1, .042)):
                with at(s*.060, .002, .001, pitch=pi/2): dome('AmberPane', r, .012, 8, 2)
                with at(s*.060+.010, -.004, .012, pitch=pi/2): dome('Onyx', r*.36, .005, 5, 1)
            for x in (-.105, .0, .11): tube('Rust', [(x, -.07, .012), (x*1.1, .07, .012)], .007, 4, None)
        # The handle is somebody's floppy shutter: sliding plate, read window, spring rail.
        with at(.42, -.02, .02, 0, 0, -.10):
            prism('OldBrass', [(-.135, -.175), (.135, -.175), (.135, .175), (-.135, .175)], 0, .022, .008)
            prism('Orichalcum', [(-.105, -.145), (.075, -.145), (.075, .145), (-.105, .145)], .02, .056, .010)
            for q in ([(-.060, -.095), (-.005, -.095), (-.005, .095), (-.060, .095)],):
                face('Onyx', [V(x, y, .0575) for x, y in q])
                for i in range(4): a, b = V(*q[i-1], .058), V(*q[i], .058); tube('OldBrass', [a, b], .007, 4, None)
            for k in range(3): face('OldBrass', [V(x, y, .0575) for x, y in ((.022, -.10+k*.085), (.055, -.10+k*.085), (.055, -.085+k*.085), (.022, -.085+k*.085))])
            tube('Orichalcum', spline([(.105, .125, .02), (.118, .10, .085), (.118, -.10, .085), (.105, -.125, .02)], 8), .016, 6)
            for x, y in ((-.12, .16), (.12, .16), (-.12, -.16), (.12, -.16)):
                with at(x, y, .022, pitch=pi/2): dome('Tin', .012, .008, 5, 1)
        for x, y, b in ((-.40, .62, .02), (-.12, .70, .03), (.16, .66, .02), (.40, .60, .035), (.62, .30, .02), (.66, .06, .03), (.58, -.44, .035), (.40, .43, .03), (.14, .425, .02), (-.10, .41, .03), (.24, -.44, .02), (.0, -.41, .03), (-.16, -.39, .02), (.18, -.70, .03), (-.18, -.70, .02), (-.70, .10, .03)):
            with at(x, y, .072 if abs(abs(y)-.42) < .035 else .024): nail(b, .018)
    # Root frame: three roots wrestling round the hole.
    for ph, r, th, a0, a1 in ((0, .865, .085, -2.55, 2.45), (2.1, .885, .065, -2.35, 2.62), (4.2, .90, .055, -2.65, 2.2)):
        pts = []; rr = []
        for i in range(17):
            t = i/16; a = a0+(a1-a0)*t; w = a*3+ph
            q = r+.050*sin(w); pts.append(V(sin(a)*q, cy+cos(a)*q, z0+.045+.050*cos(w))); rr.append(th*(1+.18*sin(i*2.3+ph)))
        for e, s in ((0, -1), (-1, 1)):
            p = pts[e]; f = [V(p.x+s*.10, .06, p.z+.10+.05*ph/4), V(p.x+s*(.26-.05*ph/4), .02, p.z+.20)]
            pts = f[::-1]+pts if e == 0 else pts+f; rr = [.02, th*.7]+rr if e == 0 else rr+[th*.7, .02]
        pts = [V(max(-1.12, min(1.12, p.x)), max(.015, p.y), p.z) for p in pts]; tube('Driftwood' if ph else 'Bark', pts, rr, 7, wob=.08)
    for x, y, dx, l in ((-.66, 1.60, -.5, .32), (.30, 1.80, .4, .28), (.74, 1.46, .8, .28)):
        tube('Driftwood', spline([(x, y, z0-.04), (x+dx*.25, y+.04, z0+.05), (x+dx*.5, y-.14, z0+.08), (x+dx*.45, y-l, z0+.10)], 6), ramp([.05, .035, .02, .006], 6), 5, wob=.08)
    for i, (x, w, z) in enumerate(((-.30, .52, z0+.22), (.26, .56, z0+.20), (.02, .50, z0+.42))):      # doorstep
        with at(x, 0, z, rng.uniform(-.2, .2)): rock('Cobble', w, .10 if i < 2 else .06, .34, .12, 1, .35)
    with at(.0, .08, z0-.02): plain('Bark', .98, .16, .16)
    # Crooked lantern on a crooked root.
    tube('Bark', spline([(.70, 1.50, z0-.05), (.80, 1.60, z0+.16), (.86, 1.58, z0+.30), (.88, 1.50, z0+.34)], 7), ramp([.055, .042, .03, .022], 7), 6, wob=.06)
    tube('Rope', [(.88, 1.52, z0+.34), (.885, 1.43, z0+.34)], .010, 3, None); coil((.865, 1.565, z0+.31), (.3, -.3, 1), .030, 3, .011, 6)
    with at(.94, 1.02, z0+.35, .3, .06, .20, s=.70): lantern()
    # Stovepipe, because somebody lives here.
    tube('Rust', [(-.42, 1.55, -.22), (-.43, 1.90, -.22), (-.38, 2.02, -.20), (-.37, 2.10, -.20)], [.075, .070, .068, .068], 8); lathe
    with at(-.365, 2.10, -.20, 0, .06, -.14):
        for a in (0, 2.1, 4.2): tube('Wrought', [(sin(a)*.05, -.02, cos(a)*.05), (sin(a)*.06, .045, cos(a)*.06)], .008, 3, None)
        lathe('Tin', [(.040, .115), (.050, .115), (.110, .02)], 8)
    coil((-.425, 1.93, -.22), (.1, 1, 0), .072, 1, .02, 8, 'OldBrass')
    t = bvh(('Earth', 'Bark', 'Driftwood'))
    for x, z, r, st in ((0, -.02, .42, 1.1), (-.62, .06, .36, 1), (.60, -.02, .38, 1), (.25, -.45, .42, 1), (-.45, -.45, .36, 1), (-.92, -.10, .26, 1), (.92, -.22, .26, 1)): drape(t, (x, 3, z), r, (0, -1, 0), .055, 11, 3, .30, stretch=st)
    for x, y, r in ((-.30, 1.88, .17), (.42, 1.80, .15), (-.98, .95, .17), (.99, .72, .15), (-.93, .42, .13)): drape(t, (x, y, 2), r, (0, 0, -1), .035, 9, 2, .25)
    for x, z, h, r in ((-.86, z0+.20, .24, .085), (-.99, z0+.10, .16, .06), (-.74, z0+.32, .14, .055), (1.0, z0+.12, .15, .06)):
        with at(x, .0, z): mushroom(h, r, .1, None, 8, 3)
    for x, z, w in ((-.88, z0+.14, .40), (.94, z0+.14, .34)):
        with at(x, 0, z): rock('Moss', w, .09, w*.8, .3, 1, .3)

# ---------------------------------------------------------------- 6 scrap barricade
def shield():
    """Knight's kite shield about the origin, facing +Z, dented and folded at one shoulder."""
    H = .80; cols = [-1, -.6, -.2, .2, .6, 1]; rows = []
    def pt(u, v, lift=0):
        w = .28*(1 if v > .35 else (max(0, (v+1)/1.35))**.62); x = u*w; y = v*H/2+(.045*(1-u*u) if v > .95 else 0)
        z = .085*(1-u*u)*(1-.3*v*v)-.085*exp(-((u+.35)/.35)**2-((v+.10)/.25)**2)
        if u > .3 and v > .4: z += .16*(u-.3)*(v-.4); x -= .06*(u-.3)*(v-.4)*2
        return V(x, y, z+lift)
    vs = [-.97, -.75, -.45, -.15, .15, .45, .72, 1]
    F = [[pt(u, v, .012) for u in cols] for v in vs]; B = [[p-V(0, 0, .03) for p in r] for r in F]
    for j in range(len(vs)-1):
        for i in range(5):
            q = [F[j][i], F[j][i+1], F[j+1][i+1], F[j+1][i]]; face('Ultramarine' if (i < 2 or i > 2) else 'Bone', q)
            face('Tin', [p-V(0, 0, .03) for p in q[::-1]])
    edge = [r[-1] for r in F]+F[-1][::-1][1:]+[r[0] for r in F[::-1]][1:]; edge = [p-V(0, 0, .012) for p in edge]+[F[0][-1]-V(0, 0, .012)]
    tube('Orichalcum', edge, .019, 5, None)
    with at(0, .13, pt(0, .32).z+.016): star('Orichalcum', .135, 5, .22)
    for x, y in ((-.2, .32), (.2, .30), (0, -.24)):
        with at(x, y, pt(x/.28, y/.4).z+.01, pitch=pi/2): dome('Orichalcum', .02, .016, 5, 1)
    for a, b in (((-.17, .10), (-.03, -.10)), ((-.21, .04), (-.09, -.13))):          # claw marks
        p, q = [V(x, y, pt(x/.26, y/.4).z+.020) for x, y in (a, b)]; s = V(.010, .007, 0); face('Tin', [p, q-s*.4, q+s*.4, p+s*2])
def tin(s=1., m='Tin', dent=.1):
    """Warning tin hanging mouth down from y=0, pebble clapper inside."""
    lathe('OldBrass' if m == 'Tin' else 'Tin', [(-.20*s, .070*s), (-.185*s, .077*s), (-.17*s, .070*s)], 8, cap=(False, False))
    lathe(m, [(-.18*s, .068*s), (-.10*s, .066*s), (-.03*s, .068*s), (-.022*s, .058*s)], 8, wob=dent, cap=(False, True))
    face('Onyx', ring(-.185*s, .066*s, 8)[::-1])
    tube('Rope', [(0, -.18*s, 0), (.005, -.235*s, 0)], .006, 3, None)
    with at(.005, -.265*s, 0): rock('Cobble', .05*s, .05*s, .05*s, .2, 1, 0)
def barricade():
    X = [-1.46, -1.19, -.93, -.62, -.36, -.08, .20, .47, .76, 1.05, 1.27, 1.48]; H = [1.18, 1.52, 1.30, 1.66, 1.36, 1.50, 1.22, 1.62, 1.40, 1.68, 1.28, 1.46]
    tips = []
    for i, (x, h) in enumerate(zip(X, H)):
        z = -.02+.05*(-1)**i; lean = rng.uniform(-.07, .07) if 0 < i < 11 else 0; r = rng.uniform(.072, .098); f = rng.uniform(.03, .10)
        P = [V(x, 0, z), V(x+lean*.5+rng.uniform(-.03, .03), h*.36, z+.01), V(x+lean+rng.uniform(-.03, .03), h*.70, z+f*.4), V(x+lean*1.3, h-.17, z+f), V(x+lean*1.5+.01, h, z+f*1.3)]
        m = 'Bark' if i % 3 == 1 else 'Driftwood'
        tube(m, P[:4], [r*1.12, r, r*.96, r*.86], 7, None, .08); tube('Heartwood', P[3:], [r*.86, .008], 7, None, .03); tips.append(P[3])
        if i in (3, 9, 6):                                                      # snag branches
            s = 1 if i != 9 else -1; q = P[2]; tube(m, [q, q+V(s*.10, .07, .05), q+V(s*.13, .19, .08)], [.038, .028, .006], 5)
    for y, z, r in ((.38, .115, .02), (1.0, .135, -.025)):                         # rails
        tube('Driftwood', spline([(-1.58, y-r*2, z), (-.5, y+.03, z+.02), (.6, y-.03, z), (1.58, y+r*2, z+.01)], 7), ramp([.055, .062, .052], 7), 7, 'cut', .07)
        for i in ((1, 4, 7, 10) if y < .5 else (0, 3, 6, 9, 11)): coil((X[i], y, z*.55), (.25*(-1)**i, 1, 0), .115, 3, .016, 8)
    for x, y, L, w, r, z, sn in ((-1.02, .70, .98, .20, .20, .215, 1), (-.98, .30, .80, .17, -.12, .215, 0), (.02, .72, .74, .25, -.06, .225, -1), (.98, .33, .92, .19, .10, .215, 2), (1.18, .72, .72, .18, -.30, .235, 1)):
        with at(x, y, z, 0, 0, r):
            board(L, w, .036, 3, .010, sn)
            for s in (-1, 1):
                for q in (-.05, .045):
                    with at(s*L*.40, q, .022): nail(.02, .017)
    with at(-.62, .335, .240, 0, 0, .15): plain('Rust', .25, .20, .014)            # tin patch
    with at(.03, .73, .254, 0, 0, -.06):                                          # luminous KEEP OUT face
        for s in (-1, 1):
            c = V(s*.115, .035, 0); q = [c+V(sin(k*tau/8)*(.040+.008*s), cos(k*tau/8)*(.040+.008*s), 0) for k in range(8)]; face('StewGlow', q[::-1])
            face('Onyx', [c+V(sin(k*tau/5)*.015+.008*s, cos(k*tau/5)*.015-.005, .003) for k in range(5)][::-1])
        T = [i/8 for i in range(9)]; Z = [V(-.21+.42*t, -.050-.030*sin(pi*t)+(.016 if i % 2 else -.016), 0) for i, t in enumerate(T)]
        for a, b in zip(Z, Z[1:]): face('StewGlow', [a-V(0, .010, 0), b-V(0, .010, 0), b+V(0, .010, 0), a+V(0, .010, 0)])
    with at(.60, .80, .30, .10, -.10, -.24): shield()
    tube('Rope', [(.47, 1.24, .10), (.52, 1.18, .30), (.62, 1.12, .36)], .014, 4, None)
    # Trip rope with warning tins.
    def swag(a, b, dip, items):
        a, b = Vector(a), Vector(b); f = lambda t: a.lerp(b, t)-V(0, dip*4*t*(1-t), 0); tube('Rope', [f(i/8) for i in range(9)], .011, 4, None)
        for t, s, m, r in items:
            p = f(t); tube('Rope', [p, p-V(0, .05, 0)], .007, 3, None)
            with at(p.x, p.y-.045, p.z, t*5, 0, r): tin(s, m)
    swag((-1.20, 1.30, .17), (-.05, 1.30, .17), .13, ((.17, 1.05, 'Tin', .15), (.40, 1.25, 'OldBrass', -.10), (.64, .95, 'Tin', .2), (.86, 1.1, 'Rust', -.1)))
    swag((.86, 1.26, .20), (1.50, 1.22, .19), .09, ((.36, 1.1, 'Tin', -.15), (.74, .95, 'OldBrass', .12)))
    for x, l, a in ((-1.25, .62, -.10), (-.42, .58, .08), (.28, .62, -.06), (1.30, .60, .06)):   # outward spikes
        d = V(a, .72, .80).normalized(); p = V(x, .02, .10); q = p+d*l
        tube('Bark', [p, p.lerp(q, .5)+V(0, -.015, 0), q], [.055, .050, .042], 6, None, .07); tube('Heartwood', [q, q+d*.13], [.042, .005], 6, None)
    for x in (-.95, .90): tube('Driftwood', [(x, 1.04, -.08), (x+.03, .5, -.34), (x, .02, -.60)], [.050, .055, .06], 6, 'cut', .07); coil((x, .98, -.11), (0, 1, -.5), .07, 3, .015, 7)
    for x, z, s in ((-1.38, .22, .26), (-.72, .24, .22), (.0, .20, .24), (.62, .24, .28), (1.40, .18, .22), (-.25, -.20, .28), (.45, -.22, .24), (1.2, -.2, .25), (-1.3, -.2, .24)):
        with at(x, 0, z, x*5): rock('Cobble', s*1.15, s*.66, s, .22, 1)
    t = bvh()
    for x, z, r in ((-1.38, .22, .13), (.62, .24, .14), (-.25, -.20, .15), (1.2, -.2, .13)): drape(t, (x, .6, z), r, (0, -1, 0), .028, 8, 2, .12)
    for x, y, r in ((-.36, .85, .13), (.20, .45, .12), (1.27, 1.08, .11)): drape(t, (x, y, 2), r, (0, 0, -1), .028, 8, 2, .10)
    for x, y, r in ((-.62, .7, .16), (.47, .8, .16), (1.27, .55, .14)): drape(t, (x, y, -2), r, (0, 0, 1), .03, 8, 2, .12)

ALL = {'goblin_totem_pole_v4': totem, 'goblin_loot_cart_v4': cart, 'goblin_snare_trap_v4': snare,
       'goblin_stew_cauldron_v4': cauldron, 'goblin_burrow_door_v4': burrow, 'goblin_scrap_barricade_v4': barricade}

# ---------------------------------------------------------------- export
def bc(p): return Vector((p.x, -p.z, p.y))
def finish(name):
    for _, q, _ in faces:                                 # anything sunk below grade ends at grade
        for p in q: p.y = max(0, p.y)
    cx = (max(p.x for _, q, _ in faces for p in q)+min(p.x for _, q, _ in faces for p in q))/2   # pivot under the middle
    used = list(dict.fromkeys(m for m, _, _ in faces))
    me = bpy.data.meshes.new(name); v = []; f = []
    for _, q, _ in faces: f.append(tuple(range(len(v), len(v)+len(q)))); v.extend(bc(p-V(cx, 0, 0)) for p in q)
    me.from_pydata(v, [], f)
    for m in used: me.materials.append(material(m))
    me.polygons.foreach_set('material_index', [used.index(m) for m, _, _ in faces])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for _, _, uv in faces for p in uv for c in p])
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.triangulate(b, faces=[p for p in b.faces if len(p.verts) > 3])
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=2e-4)
    bmesh.ops.dissolve_degenerate(b, dist=1e-5, edges=b.edges)
    bmesh.ops.delete(b, geom=[p for p in b.faces if p.calc_area() < 1e-8 or max(q.co.z for q in p.verts) < 1e-5], context='FACES')   # slivers and hidden undersides
    for p in b.faces: p.smooth = True
    for e in b.edges:
        l = e.link_faces
        e.smooth = len(l) == 2 and l[0].material_index == l[1].material_index and \
            math.degrees(e.calc_face_angle(pi)) < MATS[used[l[0].material_index]][6]
    b.to_mesh(me); b.free(); me.validate(); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    w = o.modifiers.new('Weighted', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    faces.clear()
    return o
def export(name):
    split = {}
    for m, q, _ in faces: split[m] = split.get(m, 0)+len(q)-2
    o = finish(name); tris = len(o.data.polygons); d = o.dimensions; path = OUT/(name+'.glb')
    print(f'BUILT {name} tris={tris} size={d.x:.2f}x{d.z:.2f}x{d.y:.2f} (w,h,d)', dict(sorted(split.items(), key=lambda k: -k[1])[:6]))
    assert BUDGET[0] <= tris <= BUDGET[1] or 'loose' in sys.argv, f'{name}: {tris} triangles'
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
        export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- proof sheet
def studio(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5; sc.cycles.sample_clamp_indirect = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = 'GPU'; sc.cycles.denoiser = 'OPTIX'
    except TypeError: pass                                # no OptiX here: stay on the CPU
    print('CYCLES device', sc.cycles.device, prefs.compute_device_type)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight'); sc.world.use_nodes = True
    nt = sc.world.node_tree; bg = nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.20, .20, .46, 1); bg.inputs[1].default_value = .75
    return sc
def lamp(kind, pos, target, power, col, size=1.):
    d = bpy.data.lights.new('Studio', kind); d.energy = power; d.color = col
    if kind == 'AREA': d.shape = 'DISK'; d.size = size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o); o.location = bc(Vector(pos))
    if target: o.rotation_euler = (bc(Vector(target))-o.location).to_track_quat('-Z', 'Y').to_euler()
def matte(name, col, rough=.8, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    for k, v in (('Base Color', (*col, 1)), ('Roughness', rough), ('Emission Color', (*col, 1)), ('Emission Strength', emit)): p.inputs[k].default_value = v
    return m
def backdrop():
    prof = [(16, 0), (-9, 0), (-12, .5), (-14.5, 2.2), (-16, 5), (-17, 14)]; v = []; f = []
    for z, y in prof: v += [bc(V(x, y-.002, z)) for x in (-40, 40)]
    for i in range(len(prof)-1): f.append((2*i, 2*i+1, 2*i+3, 2*i+2))
    me = bpy.data.meshes.new('Cyc'); me.from_pydata(v, [], f); me.materials.append(matte('Cyc', (.040, .046, .105), .9))
    for p in me.polygons: p.use_smooth = True
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyc', me))
def place(stem, x=0, z=0, yaw=0):
    """Round trip: the sheet shows the exported file, not the builder's mesh."""
    bpy.ops.import_scene.gltf(filepath=str(OUT/(stem+'.glb')))
    mat = Matrix.Translation(bc(V(x, 0, z))) @ Matrix.Rotation(yaw, 4, 'Z')
    for o in list(bpy.context.selected_objects):
        assert o.type != 'LIGHT'
        if not o.parent: o.matrix_world = mat @ o.matrix_world
def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam'); o = bpy.data.objects.new('Cam', d); bpy.context.collection.objects.link(o)
    d.lens = lens; o.location = bc(Vector(eye)); o.rotation_euler = (bc(Vector(target))-o.location).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o
def caption(text, x, z, m, size=.23):
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = 'CENTER'; c.materials.append(m)
    o = bpy.data.objects.new(text, c); bpy.context.collection.objects.link(o); o.location = bc(V(x, .006, z))
def magenta():
    """Review aid: anything seen from behind glows pink."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.startswith('Cyc'): continue
        nt = m.node_tree; o = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
        if not o or not o.inputs[0].links: continue
        g = nt.nodes.new('ShaderNodeNewGeometry'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, 0, .6, 1); e.inputs[1].default_value = 4
        x = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(g.outputs['Backfacing'], x.inputs[0]); nt.links.new(o.inputs[0].links[0].from_socket, x.inputs[1]); nt.links.new(e.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0])
WARM, COOL = (1, .72, .46), (.34, .62, 1)
def lights(cx, cz, r):
    lamp('AREA', (cx-r*.7, r*1.05, cz+r*1.15), (cx, .8, cz), 70*r*r, WARM, r*.45)    # warm key
    lamp('AREA', (cx+r*1.0, r*.9, cz-r*.95), (cx, 1, cz), 85*r*r, COOL, r*.35)       # cool rim
    lamp('AREA', (cx-r*1.1, r*.7, cz-r*.8), (cx, 1, cz), 34*r*r, (.62, .38, 1), r*.35)
LAYOUT = {  # stem: x, z, yaw, caption, caption z
    'goblin_totem_pole_v4': (-3.75, -2.9, .22, 'TOTEM POLE', -1.95), 'goblin_burrow_door_v4': (-.55, -3.1, .06, 'BURROW DOOR', -1.80),
    'goblin_scrap_barricade_v4': (3.15, -2.9, -.14, 'SCRAP BARRICADE', -1.80), 'goblin_loot_cart_v4': (-3.35, 1.35, .28, 'LOOT CART', 2.75),
    'goblin_stew_cauldron_v4': (.0, 1.45, 0, 'STEW CAULDRON', 2.85), 'goblin_snare_trap_v4': (3.25, 1.35, -.22, 'SNARE TRAP', 2.75)}
def proof():
    sc = studio(1600, 900); backdrop(); ink = matte('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, x, tz, ink)
    lights(0, -.5, 9)
    camera(sc, (0, 6.3, 15.2), (0, .98, -.75), 50)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
def closeups(folder, names, inside):
    for s in names:
        for tag, a in (('a', .35), ('b', pi+.6)):
            sc = studio(1000, 900); backdrop(); place(s)
            if inside: magenta()
            r, y = {'goblin_totem_pole_v4': (3.7, 1.72), 'goblin_burrow_door_v4': (2.8, 1.0), 'goblin_scrap_barricade_v4': (3.2, .8)}.get(s, (2.3, .7))
            lights(0, 0, 5); camera(sc, (sin(a)*r*1.9, y+r*.55, cos(a)*r*1.9), (0, y, 0), 60)
            sc.render.filepath = str(Path(folder)/f'{s}_{tag}.png'); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    pick = lambda k: next((w[len(k):] for w in words if w.startswith(k)), None)
    names = pick('only=').split(',') if pick('only=') else list(ALL)
    try:
        if not words or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
            for s in names: rng.seed(s); ALL[s](); export(s)
        if pick('closeups='): closeups(pick('closeups='), names, 'inside' in words)
        if not words or 'proof' in words: proof()
        print('PACK DONE')
    except Exception:
        traceback.print_exc(); sys.exit(1)
