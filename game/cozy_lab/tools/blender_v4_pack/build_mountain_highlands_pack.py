"""Phase 7 asset pack, sheet 21: alpine peaks, cliffs and highland flora.

  blender --background --factory-startup --python build_mountain_highlands_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
Mesh core and studio follow build_wilderness_pack.py; shared material names keep the v3 values.
"""
import bpy, bmesh, sys, random, math
import numpy as np
from math import sin, cos, pi, tau
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent/'province/assets/textures'
OUT = LAB/'assets/models_v4_pack/mountain_highlands'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_21_mountain_highlands.png'
BUDGET = (600, 4800)

# name: texture, tint, metallic, roughness, emission, metres per texture tile, smoothing angle
MATS = {
    'Cornice':   ('trim_stone', 'ffffff', 0, .65, 0, 1.6, 55),
    'Porphyry':  ('amethyst_stone', 'ffffff', 0, .86, 0, 1.9, 24),
    'Slate':     ('@slate', 'ffffff', 0, .8, 0, 2.3, 24),
    'Trailstone':('@slate', 'ffffff', 0, .85, 0, 1.3, 62),
    'Trailplum': ('amethyst_stone', 'ffffff', 0, .86, 0, 1.6, 62),
    'Bark':      ('bark_wood', 'ffffff', 0, .85, 0, 1.3, 65),
    'Walnut':    ('plank_wood', 'ffffff', 0, .67, 0, 1.8, 40),
    'Needle':    ('@needle', 'ffffff', 0, .9, 0, 1.15, 80),
    'NeedleDeep':(None, '141a42', 0, .95, 0, 1, 80),
    'NeedleTip': (None, '5468b4', 0, .85, 0, 1, 20),
    'Wrought':   (None, '281839', .7, .39, 0, 1, 35),
    'Orichalcum':(None, 'ffb335', .68, .33, .22, 1, 38),
    'Honey':     (None, 'ffb434', 0, .32, 5.2, 1, 30),
    'Runelight': (None, '43e6ff', .12, .25, 2.5, 1, 20),
    'RuneDeep':  (None, '1c86c4', .12, .25, .7, 1, 20),
    'Lavender':  (None, 'b98cff', .1, .25, 1.9, 1, 20),
    'LavenderDeep': (None, '6f3fd0', .1, .25, .6, 1, 20),
    'Heartwood': (None, 'b0805c', 0, .8, 0, 1, 40),
    'Ringwood':  (None, '7d5145', 0, .85, 0, 1, 40),
    'Rope':      (None, 'b5935f', 0, .95, 0, 1, 50),
    'Wine':      (None, 'c4183c', 0, .85, .12, 1, 60),
    'Moonpetal': (None, 'bcd6ff', 0, .45, 1.15, 1, 25),
    'MoonpetalDeep': (None, '5f86e6', 0, .5, .6, 1, 25),
    'Moonglow':  (None, 'eaf5ff', 0, .3, 4.2, 1, 50),
    'Stem':      (None, '2f6a72', 0, .8, 0, 1, 70),
    'Leaf':      (None, '3b7f86', 0, .7, 0, 1, 20),
    'Heather':   (None, '9476d8', 0, .85, .08, 1, 20),
    'Frost':     (None, 'e2dcff', 0, .75, .25, 1, 20),
    'Nightchart':(None, '1b2360', .1, .4, .1, 1, 40),
    'Lens':      (None, '6fd4ff', .1, .08, 1.1, 1, 60),
}
REGRADE = {  # source texture, then shadow, middle and highlight colours
    '@slate': ('amethyst_stone', (.07, .06, .15), (.27, .25, .46), (.60, .57, .82)),
    '@needle': ('bog_foliage', (.03, .045, .15), (.13, .18, .45), (.40, .50, .88)),
}
rng = random.Random(1447)
faces = []
XF = [Matrix.Identity(4)]

# ---------------------------------------------------------------- materials
def pixels(tex):
    im = bpy.data.images.load(str(TEX/f'p_{tex}.png'), check_existing=True)
    return np.array(im.pixels[:], dtype='f').reshape(im.size[1], im.size[0], 4)
def bake(name, px, data=False):
    im = bpy.data.images.new(name, width=px.shape[1], height=px.shape[0], alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(px.astype('f').ravel()); im.pack()
    return im
def half(px): return px.reshape(px.shape[0]//2, 2, px.shape[1]//2, 2, 4).mean((1, 3))
def maps(tex):
    """Albedo plus the relief map derived from it, as v3 does. Relief is halved to 256 px."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    if tex in REGRADE:
        src, *ramp = REGRADE[tex]; dark, mid, lit = (np.array(c, 'f') for c in ramp)
        px = pixels(src); v = px[:, :, :3].mean(2)
        v = np.clip((v-v.min())/(np.percentile(v, 99)-v.min()), 0, 1)[:, :, None]
        px[:, :, :3] = np.where(v < .5, dark+(mid-dark)*v*2, mid+(lit-mid)*(v*2-1))
    else: px = pixels(tex)
    alb = bake(tex+'_albedo', px); px = half(px)
    h = px[:, :, :3].mean(2)**.55
    n = np.stack([*(1.8*(np.roll(h, 1, k)-np.roll(h, -1, k)) for k in (1, 0)), np.ones_like(h)], axis=2)
    px[:, :, :3] = .5+.5*n/np.linalg.norm(n, axis=2)[:, :, None]
    return alb, bake(tex+'_relief', px, True)
def material(name):
    m = bpy.data.materials.get(name)
    if m: return m
    tex, tint, metal, rough, emit, _, _ = MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    rgb = [(v/255)**2.2 for v in bytes.fromhex(tint)]+[1]
    for k, v in (('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                 ('Emission Color', rgb), ('Emission Strength', emit)): p.inputs[k].default_value = v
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
def at(x=0, y=0, z=0, yaw=0, pitch=0, roll=0, m=None):
    """Nested local frame. yaw about Y, pitch about X, roll about Z."""
    f = m or (Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Y')
              @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Z'))
    XF.append(XF[-1] @ f)
    try: yield
    finally: XF.pop()
def frame(origin, up, facing=None):
    """Matrix whose Y axis is up; Z leans toward facing."""
    y = Vector(up).normalized()
    f = Vector(facing) if facing else y.orthogonal()
    x = y.cross(f)
    x = (x if x.length > 1e-5 else y.orthogonal()).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4()
    m.translation = Vector(origin)
    return m
def face(m, pts, uv=None, off=(0, 0)):
    pts = [Vector(p) for p in pts]
    n = Vector()
    for i in range(len(pts)): n += pts[i-1].cross(pts[i])
    if n.length < 1e-8: return
    if uv is None:
        s = MATS[m][5]; k = max(range(3), key=lambda j: abs(n[j]))
        uv = [((p.z if k == 0 else p.x)/s+off[0], (-p.z if k == 1 else p.y)/s+off[1]) for p in pts]
    faces.append((m, [XF[-1] @ p for p in pts], uv))
def out(m, pts, c, uv=None, off=(0, 0)):
    """face() wound so that it looks away from c."""
    pts = [Vector(p) for p in pts]
    n = Vector()
    for i in range(len(pts)): n += pts[i-1].cross(pts[i])
    if n.dot(sum(pts, Vector())/len(pts)-Vector(c)) < 0:
        pts.reverse(); uv = uv[::-1] if uv else None
    face(m, pts, uv, off)
def bvh():
    v = []; p = []
    for _, pts, _ in faces: p.append(range(len(v), len(v)+len(pts))); v.extend(pts)
    return BVHTree.FromPolygons(v, [tuple(q) for q in p])
# One stone or board of each texture, in texture percent (left, right, top, bottom).
CELLS = {
    'Cornice': [(2, 32, 1, 23), (36, 66, 1, 23), (15, 50, 26, 48), (53, 81, 26, 48), (23, 51, 51, 73), (54, 96, 51, 73), (19, 54, 76, 98), (56, 87, 76, 98)],
    'Walnut': [(2, 15, 0, 100), (19, 32, 0, 100), (36, 47, 0, 100), (51, 65, 0, 100), (69, 81, 0, 100), (85, 98, 0, 100)],
}
def block(m, w, h, d, bev=.03, jit=.012, cell=True, base=0):
    """Chamfered, slightly irregular stone standing on y=base. 44 triangles."""
    c = Vector((0, base+h/2, 0)); half = Vector((w/2, h/2, d/2))
    rect = rng.choice(CELLS[m]) if cell and m in CELLS else None
    off = (rng.random(), rng.random())
    P = {}
    for s in [(a, b, e) for a in (-1, 1) for b in (-1, 1) for e in (-1, 1)]:
        q = Vector([rng.uniform(-jit, jit) for _ in range(3)])
        if s[1] < 0: q.y = 0
        b = bev*rng.uniform(.7, 1.5)
        for k in range(3):
            P[s, k] = c+q+Vector([s[j]*(half[j]-(0 if j == k else b)) for j in range(3)])
    def emit(pts):
        uv = None
        if rect:
            n = (pts[1]-pts[0]).cross(pts[2]-pts[0]); k = max(range(3), key=lambda j: abs(n[j]))
            i, j = ((2, 1), (0, 2), (0, 1))[k]
            f = lambda p, a: min(1, max(0, .5+(p[a]-c[a])/(2*half[a])))
            uv = [((rect[0]+(rect[1]-rect[0])*f(p, i))/100, 1-(rect[3]-(rect[3]-rect[2])*f(p, j))/100) for p in pts]
        out(m, pts, c, uv, off)
    S = (-1, 1)
    for k in range(3):
        i, j = [a for a in range(3) if a != k]
        def key(sk, si, sj): t = [0]*3; t[k] = sk; t[i] = si; t[j] = sj; return tuple(t)
        for s in S: emit([P[key(s, a, b), k] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for a in S:
            for b in S: emit([P[key(-1, a, b), i], P[key(1, a, b), i], P[key(1, a, b), j], P[key(-1, a, b), j]])
    for s in [(a, b, e) for a in S for b in S for e in S]: emit([P[s, 0], P[s, 1], P[s, 2]])
def board(L, w, t, sag=0, snap=False, seg=2):
    """Plank along X, top at y=0, grain following the board. snap: splintered +X end."""
    c = rng.choice(CELLS['Walnut']); v0 = rng.random(); b = min(w, t)*.18
    prof = [(-w/2, -t), (w/2, -t), (w/2, -b), (w/2-b, 0), (-w/2+b, 0), (-w/2, -b)]
    rows = []
    for i in range(seg+1):
        x = -L/2+L*i/seg
        rows.append([Vector((x+(rng.uniform(-.10, .08) if snap and i == seg else rng.uniform(-.006, .006)),
                             y-sag*(1-(2*i/seg-1)**2)+rng.uniform(-.004, .004), z)) for z, y in prof])
    U = lambda z: (c[0]+(c[1]-c[0])*(z/w+.5))/100
    for i in range(seg):
        for k in range(6):
            q = (k+1) % 6
            pts = [rows[i][k], rows[i+1][k], rows[i+1][q], rows[i][q]]
            out('Walnut', pts, (sum((p.x for p in pts))/4, -t/2, 0), [(U(p.z), v0+p.x/1.8) for p in pts])
    for r in (rows[0], rows[-1]): out('Heartwood' if snap and r is rows[-1] else 'Walnut', r, (0, -t/2, 0), [(U(p.z), v0+p.y) for p in r])
def grid(m, rows, closed=True, scale=None, cyl=True, v0=0.):
    """Skin consecutive rows (each a ring, counter-clockwise from outside when stacked upward)."""
    s = scale or MATS[m][5]; n = len(rows[0])
    per = max(sum((rows[len(rows)//2][k]-rows[len(rows)//2][k-1]).length for k in range(n)), .01)
    reps = max(1, round(per/s)); v = v0
    for a, b in zip(rows, rows[1:]):
        dv = sum((a[k]-b[k]).length for k in range(0, n, max(1, n//6)))/len(range(0, n, max(1, n//6)))/s
        for k in range(n if closed else n-1):
            q = (k+1) % n
            uv = [(k/n*reps, v), ((k+1)/n*reps, v), ((k+1)/n*reps, v+dv), (k/n*reps, v+dv)] if cyl else None
            face(m, [a[k], a[q], b[q], b[k]], uv)
        v += dv
def ring(y, r, n, turn=0, wob=0): return [Vector(((r*(1+rng.uniform(-wob, wob)))*sin(a*tau/n+turn), y, r*(1+rng.uniform(-wob, wob))*cos(a*tau/n+turn))) for a in range(n)]
def lathe(m, prof, n=10, turn=0, wob=0, cap=(True, True), capm=None):
    rows = [ring(y, r, n, turn, wob) for y, r in prof]
    grid(m, rows)
    if cap[0]: face(capm or m, rows[0][::-1])
    if cap[1]: face(capm or m, rows[-1])
def tube(m, pts, r, n=6, cap='same', wob=0, ridge=0, scale=None):
    """Sweep along pts. r: number or list. cap 'cut' draws end-grain rings, 'top' only on the last end."""
    pts = [Vector(p) for p in pts]; R = r if isinstance(r, (list, tuple)) else [r]*len(pts)
    u = None; rows = []; ends = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized() if u else t.orthogonal().normalized()
        w = t.cross(u)
        row = []
        for k in range(n):
            a = k*tau/n
            q = R[i]*(1+rng.uniform(-wob, wob)+(ridge if k % 2 else -ridge))
            row.append(p+(u*cos(a)+w*sin(a))*q)
        rows.append(row)
    grid(m, rows, scale=scale, v0=rng.random())
    if not cap: return
    for row, c in ((rows[0][::-1], pts[0]), (rows[-1], pts[-1])):
        if cap == 'top' and c is pts[0]: continue
        if cap in ('cut', 'top'):
            prev = row
            for f, mm in ((.84, m), (.58, 'Heartwood'), (.3, 'Ringwood')):
                nx = [c.lerp(p, f) for p in row]
                for k in range(n): face(mm, [prev[k-1], prev[k], nx[k], nx[k-1]])
                prev = nx
            face('Heartwood', prev)
        else: face(m if cap == 'same' else cap, row)
def helix(m, r, y0, y1, turns, th, seg=10, n=4, x=0, z=0):
    N = int(turns*seg)
    tube(m, [(x+r*sin(i/seg*tau), y0+(y1-y0)*i/N, z+r*cos(i/seg*tau)) for i in range(N+1)], th, n)
def ico(sub):
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
    v = [q.co.copy() for q in b.verts]; f = [[q.index for q in p.verts] for p in b.faces]; b.free()
    return v, f
ICO = {k: ico(k) for k in (1, 2)}
def rock(m, w, h, d, rough=.22, sub=2, sink=.25):
    """Faceted boulder sitting on y=0 with its underside flattened."""
    v, f = ICO[sub]; s = Vector((rng.uniform(0, 99), rng.uniform(0, 99), 3)); off = (rng.random(), rng.random())
    P = []
    for p in v:
        # squash toward a cube for a quarried, hand-painted mass
        q = p/max(abs(p.x), abs(p.y), abs(p.z))**.45*(1+rough*noise.noise(p*1.4+s)*2)
        P.append(Vector((q.x*w/2*.86, max(0, (q.y*.5+.5-sink)/(1-sink)*h), q.z*d/2*.86)))
def spline(pts, n):
    """Catmull-Rom through pts, n samples per span. Extra components (radii) are carried along."""
    P = [tuple(p) for p in pts]; P = [tuple(2*a-b for a, b in zip(P[0], P[1]))]+P+[tuple(2*a-b for a, b in zip(P[-1], P[-2]))]
    res = []
    for i in range(1, len(P)-2):
        for k in range(n+(i == len(P)-3)):
            t = k/n
            res.append(tuple(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3) for a, b, c, d in zip(*P[i-1:i+3])))
    return res
def limb(m, pts, n=6, span=3, wob=.05, ridge=.05, cap='same'):
    """Tapered tube through (x, y, z, radius) control points."""
    s = spline(pts, span); tube(m, [p[:3] for p in s], [max(.006, p[3]) for p in s], n, cap, wob, ridge)
def strand(m, pts, r, n=6, twist=.55, lobes=3, gap=.7):
    """Laid rope: a lobed section turning along the path, so the strands read."""
    pts = [Vector(p) for p in pts]; u = None; rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized() if u else t.orthogonal().normalized(); w = t.cross(u)
        rows.append([p+(u*cos(k*tau/n+i*twist)+w*sin(k*tau/n+i*twist))*r*(1 if k % 2 else gap) for k in range(n)])
    grid(m, rows); face(m, rows[0][::-1]); face(m, rows[-1])
def crystal(h, r, n=6, m=('Lavender', 'LavenderDeep')):
    """Prism with an off-centre point; alternating facets keep the glow readable."""
    a, b = ring(-.05, r*.8, n), ring(h*rng.uniform(.6, .72), r, n)
    tip = Vector((rng.uniform(-.3, .3)*r, h, rng.uniform(-.3, .3)*r)); f = rng.randrange(2)
    for k in range(n):
        q = (k+1) % n
        face(m[(k+f) % 2], [a[k], a[q], b[q], b[k]]); face(m[(k+f) % 3 == 0], [b[k], b[q], tip])
    face(m[1], a[::-1])
LAV, CYAN = ('Lavender', 'LavenderDeep'), ('Runelight', 'RuneDeep')
def shard(m, base, top, r0, r1, n=6, rows=5, slant=.5, depth=1.):
    """Slate column: vertical arrises, stepped cleavage ledges, one slanted split face at the tip."""
    base, top = Vector(base), Vector(top); ax = top-base; H = ax.length; off = (rng.random(), rng.random())
    a0 = rng.random()*tau; ang = [a0+(k+rng.uniform(-.24, .24))*tau/n for k in range(n)]; cr = [rng.uniform(.8, 1.12) for _ in ang]
    d = rng.random()*tau; prev = None; s = 1.
    for i in range(rows+1):
        t = i/rows; lv = []
        if i == rows: lv = [(1, 1)]
        elif i and rng.random() < .62: lv = [(t, 1), (t+.012, rng.uniform(.80, .9))]    # ledge
        else: lv = [(t, 1)]
        for tt, q in lv:
            s *= q; r = (r0+(r1-r0)*tt**.85)*max(s, .62); row = []
            for a, c in zip(ang, cr):
                p = base+ax*tt+Vector((sin(a)*c*r, 0, cos(a)*c*r*depth))
                if 0 < i: p.y += rng.uniform(-.035, .035)*H*(.5 if i < rows else 0)*(1/rows)*2
                if i == rows: p.y -= slant*r*(1+cos(a-d))
                row.append(p)
            if prev:
                for k in range(n):
                    j = (k+1) % n; face(m, [prev[k], prev[j], row[j], row[k]], None, off)
            else: face(m, row[::-1], None, off)
            prev = row
    c = sum(prev, Vector())/n; k = max(range(n), key=lambda k: prev[k].y); tip = prev[k].lerp(c, .55)+Vector((0, r1*.55, 0))
    for k in range(n): face(m, [prev[k], prev[(k+1) % n], tip], None, off)
def pebble(m, w, h, d, n=13, sq=2.5):
    """Water-worn stone, flattened top and bottom, standing on y=0."""
    s = Vector((rng.uniform(0, 99), rng.uniform(0, 99), 7)); rows = []; ph = rng.random()*tau
    for t in (-1, -.86, -.45, .05, .5, .87, 1):
        r = (1-abs(t)**sq*.62)**.5 if abs(t) < 1 else .5; row = []
        for k in range(n):
            a = k*tau/n+ph; u = Vector((sin(a), t*.6, cos(a))); q = r*(1+.26*noise.noise(u*1.25+s)+.07*noise.noise(u*3.1+s))
            row.append(Vector((w/2*q*sin(a), h/2*(t+1)+(.09*h*noise.noise(u*1.6-s) if abs(t) < .9 else 0), d/2*q*cos(a))))
        rows.append(row)
    grid(m, rows, v0=rng.random()); face(m, rows[0][::-1]); face(m, rows[-1])
def ribbon(pts, w, side, span=4, flut=.03, twist=.4, fork=.35, m='Wine', edge='Orichalcum'):
    """Cloth strip with gilt hems, rippling more toward its swallow-tailed end."""
    P = [Vector(p) for p in spline(pts, span)]; side = Vector(side); ph = rng.random()*tau; rows = []; N = len(P)-1
    for i, p in enumerate(P):
        t = (P[min(i+1, N)]-P[max(i-1, 0)]).normalized(); s = (side-t*side.dot(t)).normalized(); n = t.cross(s)
        a = twist*sin(i*.75+ph)*i/N; v = s*cos(a)+n*sin(a); p = p+n*flut*sin(i*1.25+ph)*(i/N)
        rows.append([p+v*w*q for q in (-.5, -.33, 0, .33, .5)])
    if fork: rows[-1][2] -= (P[-1]-P[-2]).normalized()*w*fork*2
    for a, b in zip(rows, rows[1:]):
        for k, mm in enumerate((edge, m, m, edge)): face(mm, [a[k], a[k+1], b[k+1], b[k]], [(0, 0)]*4)
def hug(tree, y, n, lift, c=(0, 0), R=3, tilt=0., ph=0):
    """Closed loop of points lying on the built surface around a vertical axis."""
    res = []
    for k in range(n+1):
        a = k*tau/n; d = Vector((sin(a), 0, cos(a))); yy = y+tilt*sin(a+ph)
        h = tree.ray_cast(Vector((c[0], yy, c[1]))+d*R, -d)
        res.append((h[0] if h[0] else Vector((c[0], yy, c[1]))+d*.1)+d*lift)
    return res
def crescent(m, r, th, n=10):
    """Upright moon in the local XY plane, extruded th along Z, horns up."""
    o = [Vector((r*sin(a), -r*cos(a), 0)) for a in [(i/n-.5)*4.4 for i in range(n+1)]]
    q = [Vector((.80*r*sin(a), .30*r-.80*r*cos(a), 0)) for a in [(i/n-.5)*4.4*1.12 for i in range(n+1)]]
    q[0], q[-1] = o[0].copy(), o[-1].copy(); z = Vector((0, 0, th)); c = [(a+b)/2 for a, b in zip(o, q)]
    for i in range(n):
        face(m, [o[i]+z, o[i+1]+z, q[i+1]+z, q[i]+z]); face(m, [o[i], q[i], q[i+1], o[i+1]])
        face(m, [o[i], o[i+1], o[i+1]+z, o[i]+z]); face(m, [q[i+1], q[i], q[i]+z, q[i+1]+z])
def spark(m, r, points=4, inner=.32, z=0):
    """Flat star in the local XY plane facing +Z."""
    p = [Vector((sin(k*pi/points)*r*(1 if k % 2 == 0 else inner), cos(k*pi/points)*r*(1 if k % 2 == 0 else inner), z)) for k in range(points*2)]
    for k in range(points*2): face(m, [(0, 0, z+r*.12), p[(k+1) % (2*points)], p[k]])
def lantern(s=1.):
    """Hex lantern, foot at y=0, 0.62 m tall at s=1. Emissive panes only."""
    P = lambda l: [(y*s, r*s) for y, r in l]
    lathe('Wrought', P([(0, .07), (.05, .17), (.09, .17)]), 6)
    lathe('Honey', P([(.09, .125), (.34, .155)]), 6, cap=(False, False))
    for a, b in zip(ring(.08*s, .145*s, 6), ring(.35*s, .175*s, 6)): tube('Wrought', [a, b], .014*s, 3, None)
    lathe('Orichalcum', P([(.335, .185), (.36, .19)]), 6)
    lathe('Wrought', P([(.36, .225), (.385, .215), (.45, .10), (.53, .055), (.55, .075), (.58, .02)]), 6)

# ---------------------------------------------------------------- export
def bc(p): return Vector((p.x, -p.z, p.y))
def finish(name):
    """Weld, turn closed shells outward, centre on the origin and settle onto the brief's size."""
    want = SIZE[name]; lo = [min(p[k] for _, q, _ in faces for p in q) for k in range(3)]; hi = [max(p[k] for _, q, _ in faces for p in q) for k in range(3)]
    fit = [w/(b-a) if w else 0 for w, a, b in zip(want, lo, hi)]; fit = [f or fit[0] for f in fit]
    print(f'  {name} raw', [round(b-a, 2) for a, b in zip(lo, hi)], 'fit', [round(f, 3) for f in fit])
    assert 'loose' in sys.argv or all(.86 < f < 1.16 for f in fit), f'{name} is far from the brief size'
    mid = Vector(((lo[0]+hi[0])/2, lo[1], (lo[2]+hi[2])/2))
    used = list(dict.fromkeys(m for m, _, _ in faces))
    me = bpy.data.meshes.new(name); v = []; f = []
    for _, q, _ in faces: f.append(tuple(range(len(v), len(v)+len(q)))); v.extend(bc(Vector(a*b for a, b in zip(p-mid, fit))) for p in q)
    me.from_pydata(v, [], f)
    for m in used: me.materials.append(material(m))
    me.polygons.foreach_set('material_index', [used.index(m) for m, _, _ in faces])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for _, _, uv in faces for p in uv for c in p])
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.triangulate(b, faces=[p for p in b.faces if len(p.verts) > 3])
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=2e-4)
    bmesh.ops.dissolve_degenerate(b, dist=1e-5, edges=b.edges)
    seen = set(); turned = 0; b.faces.ensure_lookup_table()
    for s in b.faces:
        if s in seen: continue
        isle = [s]; seen.add(s); shut = True
        for p in isle:
            for e in p.edges:
                shut = shut and len(e.link_faces) == 2
                for q in e.link_faces:
                    if q not in seen: seen.add(q); isle.append(q)
        if shut and sum(p.verts[0].co.dot(p.verts[1].co.cross(p.verts[2].co)) for p in isle) < 0:
            turned += 1; bmesh.ops.reverse_faces(b, faces=isle)
    if turned: print(f'  {name}: turned {turned} shells outward')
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
    o = finish(name); tris = len(o.data.polygons)
    assert BUDGET[0] <= tris <= BUDGET[1] or 'loose' in sys.argv, f'{name}: {tris} triangles'
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    path = OUT/(name+'.glb')
    # JPEG images keep each file near a quarter of the PNG size; Godot reads both.
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
        export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    d = o.dimensions
    print(f'BUILT {name} tris={tris} size={d.x:.2f}x{d.z:.2f}x{d.y:.2f} (w,h,d) bytes={path.stat().st_size}')
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- 1 cypress
def pad(c, L, W, H, yaw=0., roll=0., n=18, tips=12):
    """One wind-combed foliage shelf: lobed dome, ragged rim, leeward (+X) tail."""
    s1, s2 = rng.random()*tau, rng.random()*tau; s = Vector((rng.uniform(0, 99), 5, rng.uniform(0, 99)))
    with at(*c, yaw, 0, roll):
        def spot(k, f, y, rag=0.):
            a = k*tau/n; q = f*(1+.13*sin(3*a+s1)+.08*sin(5*a+s2))*(1+(rag if k % 2 else -rag))
            x, z = L*q*sin(a), W*q*cos(a)
            x += max(0, x)*.22*q; z *= 1-.22*max(0, sin(a))
            return Vector((x, H*(y+.5*noise.noise(Vector((x*2.6, y, z*2.6))+s)*(f < .98)), z))
        uv = lambda p: (p.x/1.15+s.x, (p.z-p.y*.8)/1.15+s.z)
        rim = [spot(k, 1, -.10-.16*(k % 2), .11) for k in range(n)]
        rows = [rim]+[[spot(k, f, y) for k in range(n)] for f, y in ((.84, .42), (.56, .82), (.26, 1.0))]
        for a, b in zip(rows, rows[1:]):
            for k in range(n):
                q = [a[k], a[(k+1) % n], b[(k+1) % n], b[k]]; face('Needle', q, [uv(p) for p in q])
        face('Needle', rows[-1], [uv(p) for p in rows[-1]])
        low = [spot(k, .5, -.34) for k in range(n)]
        grid('NeedleDeep', [low, rim]); face('NeedleDeep', low[::-1])
        for i in range(tips):                        # needle sprays breaking the outline
            k = rng.randrange(n); f = rng.choice((.6, .84, .97)); y = {.6: .8, .84: .42, .97: .02}[f]
            p = spot(k, f, y); a = k*tau/n; d = Vector((sin(a)*.6+.75, .28 if f < .9 else .02, cos(a)*.6)).normalized()
            l = rng.uniform(.16, .27)*(L/.75)**.5; w = d.cross((0, 1, 0)).normalized()*l*.24
            q = [p-d*.05, p+d*l*.42-w, p+d*l, p+d*l*.42+w]; q[1].y += .02; q[3].y += .02
            if rng.random() < .3: face('NeedleTip', q, [(0, 0)]*4)
            else: face('Needle', q, [uv(p) for p in q])
def cypress():
    # Cliff lip the tree has split open.
    shard('Slate', (-1.05, 0, -.05), (-1.12, .62, -.05), .72, .52, 7, 2, .10)
    shard('Porphyry', (-.35, 0, .22), (-.32, .40, .2), .55, .42, 6, 2, .12)
    shard('Porphyry', (-1.55, 0, .28), (-1.58, .36, .28), .42, .30, 6, 2, .2)
    shard('Slate', (-.5, 0, -.45), (-.5, .33, -.45), .5, .36, 6, 1, .12)
    shard('Slate', (.28, 0, -.02), (.3, .2, -.02), .36, .26, 5, 1, .1)
    t = bvh()
    # Four strands wind up the trunk, then each becomes a main limb.
    trunk = [(-1.02, .42, 0), (-1.22, 1.05, .06), (-1.12, 1.75, -.04), (-.62, 2.4, .02), (.0, 3.0, .04)]
    ends = [[(.36, 3.75, -.02, .125), (.30, 4.45, .02, .085), (.62, 5.0, .0, .04)],
            [(.62, 3.38, .10, .115), (1.15, 3.62, .16, .075), (1.7, 3.95, .18, .035)],
            [(-.32, 3.35, .02, .10), (-.78, 3.5, .08, .07), (-1.1, 3.68, .1, .035)],
            [(.22, 3.35, .32, .10), (.32, 3.5, .62, .065), (.5, 3.62, .85, .03)]]
    for j, e in enumerate(ends):
        pts = []
        for i, p in enumerate(trunk):
            a = j*tau/4+i*.95; o = (.19, .15, .125, .115, .09)[i]
            pts.append((p[0]+o*cos(a), p[1], p[2]+o*sin(a), (.205, .165, .15, .14, .125)[i]))
        limb('Bark', pts+e, 6, 2)
    limb('Bark', [(-.35, 2.65, 0, .11), (.35, 2.62, .12, .085), (.95, 2.72, .18, .06), (1.6, 2.92, .15, .03)], 5, 2)
    limb('Bark', [(-.1, 2.9, 0, .1), (.25, 3.15, -.35, .07), (.55, 3.3, -.75, .03)], 5, 2)
    limb('Bark', [(-1.15, 1.6, 0, .10), (-1.45, 1.95, .1, .07), (-1.65, 2.25, .12, .03)], 5, 2)
    limb('Bark', [(-1.1, 1.2, .05, .085), (-.7, 1.42, .28, .055), (-.42, 1.4, .36, .035)], 5, 2, cap='cut')   # snapped snag
    for a, L in ((.2, .8), (1.3, .95), (2.5, .75), (3.6, .8), (4.9, .72), (5.7, .6)):       # roots gripping the rock
        pts = []
        for i in range(6):
            f = i/5; x, z = -1.03+sin(a+.35*sin(i))*(.16+L*f), cos(a+.35*sin(i))*(.16+L*f)*.85
            h = t.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0))); y = h[0].y if h[0] else .0
            pts.append((x, max(y+.02, .78-.75*f) if i < 2 else y+.02, z, .115*(1-f)+.022))
        limb('Bark', pts, 5, 1)
    for c, L, W, H, yaw, roll in (
            ((.62, 5.12, 0), .92, .62, .40, .0, .10), ((1.32, 4.72, .22), .78, .55, .30, -.1, .04), ((-.12, 4.62, -.12), .68, .56, .32, .1, .16),
            ((1.75, 4.0, .30), .80, .56, .31, -.1, .08), ((1.12, 3.82, -.42), .72, .54, .29, .2, .05),
            ((1.72, 2.96, .10), .74, .50, .27, .0, -.04), ((1.02, 2.80, .48), .50, .40, .22, -.2, .02),
            ((-1.12, 3.72, .12), .60, .52, .30, .0, .16), ((-.55, 4.02, -.30), .55, .46, .26, .1, .14),
            ((.55, 3.72, .92), .66, .48, .27, -.25, .05), ((.62, 3.42, -.92), .62, .46, .26, .25, .05),
            ((-1.68, 2.34, .13), .40, .34, .20, .0, .12)): pad(c, L, W, H, yaw, roll)

# ---------------------------------------------------------------- 2 crystal crag
def vein(tree, path, w, h, mats, axis=(0, 0)):
    """Quartz rib: a jagged raised seam cast onto the crag, with prisms bursting from it. path: (angle, y)."""
    P = [q for q in spline(path, 3)]; rows = []; spots = []
    for i, (a, y) in enumerate(P):
        d = Vector((sin(a), 0, cos(a))); u = Vector((cos(a), 0, -sin(a)))
        k = .12 if i in (0, len(P)-1) else rng.uniform(.65, 1.25); row = []
        for s in (-1, 0, 1):
            o = Vector((axis[0], y+rng.uniform(-.03, .03), axis[1]))+u*s*w*k; hit = tree.ray_cast(o+d*4, -d)
            if hit[0] is None: row = None; break
            row.append(hit[0]+d*(h*k*rng.uniform(.8, 1.3) if s == 0 else -.03)); nrm = hit[1]
        if row: rows.append(row); spots.append((row[1], d))
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        if (a[1]-b[1]).length > 1.1: continue        # jumped to another column
        face(mats[i % 2], [a[0], a[1], b[1]]); face(mats[(i+1) % 2], [a[0], b[1], b[0]])
        face(mats[(i+1) % 2], [a[1], a[2], b[2]]); face(mats[1], [a[1], b[2], b[1]])
    return spots
def crag():
    for m, b, t, r0, r1, n, k in (
            ('Slate', (0, 0, -.05), (.22, 4.88, -.12), .92, .20, 7, 7), ('Porphyry', (.42, 0, .25), (.60, 3.95, .10), .66, .17, 6, 6),
            ('Porphyry', (-.52, 0, .10), (-.42, 3.45, .02), .66, .19, 6, 5), ('Slate', (.98, 0, .02), (1.05, 2.75, .05), .56, .15, 6, 4),
            ('Slate', (-1.02, 0, .12), (-1.06, 2.15, .10), .52, .16, 6, 4), ('Slate', (.05, 0, .80), (.02, 2.35, .62), .56, .15, 6, 4),
            ('Porphyry', (.70, 0, .82), (.78, 1.35, .74), .44, .14, 6, 3), ('Porphyry', (-.62, 0, .85), (-.68, 1.5, .76), .44, .13, 6, 3),
            ('Porphyry', (.1, 0, -.72), (.02, 3.1, -.52), .62, .16, 6, 5), ('Slate', (.72, 0, -.62), (.8, 1.9, -.55), .5, .14, 6, 3),
            ('Slate', (-.68, 0, -.6), (-.74, 1.75, -.52), .5, .15, 6, 3), ('Porphyry', (1.36, 0, .42), (1.4, .85, .4), .30, .10, 5, 2),
            ('Porphyry', (-1.36, 0, .52), (-1.42, .7, .5), .28, .10, 5, 2)): shard(m, b, t, r0, r1, n, k, .55)
    for x, z, w, h in ((1.18, .92, .5, .3), (-.15, 1.28, .56, .3), (-1.15, .95, .42, .26), (.5, 1.3, .34, .2)):
        with at(x, 0, z, rng.random()*6): rock('Slate', w, h, w*.85, .3, 1)
    t = bvh()
    for path, w, h, m, ax in (
            ([(.0, .5), (.18, 1.2), (-.05, 1.9), (.12, 2.6), (-.05, 3.3), (.1, 4.0), (0, 4.5)], .10, .11, LAV, (.12, 0)),
            ([(.75, .35), (.62, 1.1), (.80, 1.8), (.62, 2.6), (.72, 3.3)], .085, .10, CYAN, (.45, .1)),
            ([(-.75, .3), (-.6, 1.0), (-.78, 1.7), (-.6, 2.4), (-.7, 3.0)], .085, .10, CYAN, (-.42, .05)),
            ([(1.75, .3), (1.6, .9), (1.75, 1.6), (1.6, 2.2)], .08, .09, LAV, (.9, 0)),
            ([(-1.7, .25), (-1.55, .8), (-1.7, 1.4), (-1.6, 1.8)], .075, .09, LAV, (-.95, .1)),
            ([(3.0, .4), (3.25, 1.2), (3.05, 2.0), (3.2, 2.7)], .09, .10, CYAN, (.05, -.3)),
            ([(2.45, .3), (2.3, .9), (2.45, 1.5)], .075, .09, LAV, (.6, -.4)), ([(3.9, .3), (4.05, .9), (3.9, 1.4)], .075, .09, LAV, (-.6, -.4))):
        sp = vein(t, path, w, h, m, ax)
        for i, (p, d) in enumerate(sp):               # prisms fan out along the rib
            if i % 3 != 1 or p.y > 4.2: continue
            up = Vector((rng.uniform(-.45, .45), 1, rng.uniform(-.2, .2)))+d*rng.uniform(.45, .85)
            with at(m=frame(p-d*.09-Vector((0, .05, 0)), up, d)): crystal(rng.uniform(.26, .46), rng.uniform(.055, .08), 5, m)
    for x, y, z, h, r, tilt, yaw, m in (              # geodes at the foot and one crown point
            (.36, .05, 1.12, .95, .13, .28, .4, LAV), (.56, .02, 1.16, .60, .10, .5, 1.1, LAV), (.20, .02, 1.22, .5, .085, .5, -.5, CYAN),
            (-1.02, .05, .72, .72, .11, .35, -.6, CYAN), (-.88, .02, .92, .46, .085, .55, .1, CYAN), (-1.2, .02, .78, .4, .075, .6, -1.2, LAV),
            (1.22, .1, .62, .66, .10, .35, .8, CYAN), (1.38, .05, .74, .4, .075, .6, 1.2, LAV)):
        with at(x, y, z, yaw, tilt): crystal(h, r, 6, m)

# ---------------------------------------------------------------- 3 cairn shrine
def cairn():
    y = 0
    with at(0, 0, 0, .3): pebble('Trailstone', 1.30, .24, 1.12, 16, 3)
    with at(.03, .20, .0, 1.2): pebble('Trailplum', 1.02, .20, .94, 15, 3)
    for x, z, w, h, d, m in ((-.36, .02, .32, .30, .56, 'Trailstone'), (.37, .02, .31, .34, .54, 'Trailplum')):
        with at(x, .37, z, rng.uniform(-.15, .15)): pebble(m, w, h, d, 11)
        with at(x*.98, .37+h-.03, z-.01, rng.uniform(-.2, .2)): pebble('Trailplum' if m == 'Trailstone' else 'Trailstone', w*.94, .66-h, d*.94, 11)
    with at(0, .36, -.24): pebble('Trailstone', .66, .66, .30, 11)
    y = .97
    for w, h, d, x, m in ((1.06, .25, .78, .01, 'Trailstone'), (.80, .23, .66, -.03, 'Trailplum'), (.62, .19, .52, .03, 'Trailstone'),
                          (.45, .17, .40, -.015, 'Trailplum'), (.30, .15, .27, .015, 'Trailstone')):
        with at(x, y, 0, rng.random()*6 if w < .7 else rng.uniform(-.2, .2), 0, rng.uniform(-.03, .03)): pebble(m, w, h, d, 13 if w > .5 else 10)
        y += h-.022
    with at(.01, y-.01, 0): lathe('Orichalcum', [(0, .07), (.03, .075), (.05, .035), (.07, .03)], 8)
    with at(.01, y+.135, -.014): crescent('Orichalcum', .085, .028, 8)
    with at(0, .392, .10, .2): lantern(.86)
    with at(0, .375, .10): lathe('Wrought', [(0, .13), (.02, .13)], 8)
    with at(0, 1.09, .385, 0, -.06): crescent('Orichalcum', .075, .03, 8)
    for x in (-.15, .15):
        with at(x, 1.095, .37, x*1.2): spark('Orichalcum', .04, 4, .4, .02)
    t = bvh(); loops = []
    for yy, r, tilt in ((1.085, .022, .018), (1.31, .02, -.025), (1.52, .017, .02)):
        loop = hug(t, yy, 26, r*.55, tilt=tilt); loops.append(loop); tube('Rope', loop, r, 5, None, scale=1)
    def knot(p):
        with at(*p): lathe('Orichalcum', [(-.032, .012), (-.012, .034), (.012, .034), (.032, .012)], 7)
    def streamer(lp, a, path, w, **k):
        i = round((a % tau)/tau*26) % 26; p = Vector(loops[lp][i]); d = Vector((p.x, 0, p.z)).normalized(); s = Vector((d.z, 0, -d.x)); p += d*.02
        knot(p); ribbon([p+d*x+Vector((0, yy, 0))+s*z for x, yy, z in path], w, s, **k)
    streamer(0, 1.05, [(0, 0, 0), (.05, -.20, .02), (.07, -.42, .06), (.13, -.64, .10)], .12)
    streamer(0, -1.0, [(0, 0, 0), (.05, -.22, -.01), (.05, -.45, .01), (.12, -.66, .03)], .12)
    streamer(0, 1.75, [(0, 0, 0), (.06, -.12, .03), (.14, -.32, .0), (.13, -.52, -.05)], .10)
    streamer(0, -1.8, [(0, 0, 0), (.06, -.15, .0), (.10, -.36, .05), (.16, -.50, .1)], .10)
    streamer(1, .55, [(0, 0, 0), (.09, -.10, .06), (.13, -.22, .16), (.20, -.26, .30)], .095, flut=.04)
    streamer(1, -.5, [(0, 0, 0), (.09, -.12, .0), (.11, -.27, .02), (.15, -.42, .07)], .095)
    streamer(1, 1.6, [(0, 0, 0), (.14, .02, .0), (.27, -.07, -.03), (.40, -.02, -.05)], .10, flut=.05)
    streamer(1, 3.1, [(0, 0, 0), (.1, -.14, .0), (.12, -.34, .02), (.18, -.55, .07)], .11)
    streamer(2, 1.35, [(0, 0, 0), (.13, .05, .02), (.27, .0, .05), (.42, .09, .05)], .085, flut=.05)
    streamer(2, -1.4, [(0, 0, 0), (.09, -.06, .0), (.15, -.2, .02), (.25, -.27, .06)], .085, flut=.04)
    streamer(2, 2.6, [(0, 0, 0), (.1, -.1, .0), (.14, -.26, .04), (.21, -.4, .05)], .085)
    for x, z, w, h in ((.55, .42, .20, .12), (-.53, .45, .24, .14), (-.25, .60, .15, .08), (.33, .58, .11, .06)):
        with at(x, 0, z, rng.random()*6): pebble('Trailplum' if x > 0 else 'Trailstone', w, h, w*.8, 8)

# ---------------------------------------------------------------- 4 rope bridge
def square(y, hw, ch=.3):
    c = hw*(1-ch); return [Vector((x, y, z)) for x, z in ((-c, hw), (c, hw), (hw, c), (hw, -c), (c, -hw), (-c, -hw), (-hw, -c), (-hw, c))]
def bridge():
    sag = lambda x, a, b: b+(a-b)*(x/2.5)**2
    deck = lambda x: sag(x, .47, .085); hand = lambda x: sag(x, 1.36, .93); mid = lambda x: sag(x, .92, .50)
    sway = lambda x: .05*cos(x*1.25+.4)*(1-(x/2.5)**2)
    X = 2.53
    for sx in (-1, 1):
        for sz in (-1, 1):
            with at(sx*X, 0, sz*.835, 0 if sx > 0 else pi):
                rows = [square(y, h, c) for y, h, c in ((0, .150, .2), (.24, .158, .2), (.26, .128, .3), (.30, .128, .3), (.32, .142, .25), (.80, .134, .25),
                        (.82, .158, .3), (.90, .158, .3), (.92, .122, .3), (1.02, .118, .3), (1.21, .118, .3), (1.42, .112, .3), (1.45, .165, .25), (1.55, .165, .25), (1.70, .07, .4))]
                grid('Walnut', rows); face('Walnut', rows[0][::-1])
                lathe('Orichalcum', [(1.67, .10), (1.70, .112), (1.725, .08), (1.80, .012)], 8, pi/8)
                for a in (0, pi/2, pi, -pi/2):          # carved moon and chevrons on every face
                    with at(0, 0, 0, a):
                        if a in (0, pi/2): 
                            with at(0, .58, .134): crescent('Orichalcum', .062, .014, 6)
                        face('Heartwood', [(-.05, 1.50, .167), (0, 1.46, .167), (.05, 1.50, .167), (0, 1.54, .167)])
                for y0, k in ((1.09, 2), (.335, 2)): helix('Rope', .128 if y0 > 1 else .163, y0, y0+k*.052, k, .025, 8, 4)
        with at(sx*(X-.02), .30, 0): 
            with at(0, 0, 0, pi/2): board(1.56, .20, .17, 0, False, 1)
    n = 23
    for i in range(n):
        x = -2.36+4.72*i/(n-1); slope = math.atan(2*(.47-.085)*x/6.25)
        if i == 15: continue                            # one plank lost to the chasm
        with at(x+rng.uniform(-.008, .008), deck(x), sway(x), 0, 0, slope+rng.uniform(-.03, .03)):
            with at(0, 0, 0, pi/2+rng.uniform(-.05, .05), 0, rng.uniform(-.015, .015)): board(1.44+rng.uniform(-.07, .07), .178, .052, 0, i in (6, 14), 1)
    for s in (-1, 1):
        path = lambda f, z, k: [(-X+.1+(2*X-.2)*i/k, f(-X+.1+(2*X-.2)*i/k), s*z+sway(-X+.1+(2*X-.2)*i/k)) for i in range(k+1)]
        strand('Rope', path(hand, .80, 50), .040); tube('Rope', path(mid, .79, 14), .021, 4)
        tube('Rope', path(lambda x: deck(x)-.075, .60, 14), .036, 5)
        for i in range(11):                             # net lacing: slanted hangers with a knot on the hand rope
            x = -2.15+4.3*i/10; z = s*.80+sway(x); x2 = x+(.13 if i % 2 else -.13)
            tube('Rope', [(x, hand(x), z), ((x+x2)/2, mid((x+x2)/2), s*.79+sway(x)), (x2, deck(x2)-.05, s*.66+sway(x2))], .016, 3, None)
            with at(x, hand(x), z, 0, 0, pi/2): lathe('Rope', [(-.045, .035), (0, .062), (.045, .035)], 6)
    # Two prayer ribbons left by travellers.
    for x, s in ((-1.2, 1), (1.05, 1), (.35, -1)):
        z = s*.80+sway(x); p = Vector((x, hand(x)+.03, z+s*.045)); ribbon([p, p+Vector((.02, -.16, .03*s)), p+Vector((.07, -.32, .02*s)), p+Vector((.16, -.44, .06*s))], .085, (1, 0, 0), 3, .025)

# ---------------------------------------------------------------- 5 moonflower clump
def blossom(r, open_=1.):
    """Moonblossom facing +Y: two whorls of creased, pointed petals round a glowing heart."""
    for whorl, (k, s, lift) in enumerate(((6, 1., .10), (5, .66, .42))):
        for i in range(k):
            with at(0, .02*r+.04*r*whorl, 0, i*tau/k+whorl*.5+rng.uniform(-.08, .08), -lift*open_+rng.uniform(-.09, .09)):
                L = r*s*rng.uniform(.92, 1.08); y = lambda t: L*(.50*t-.52*t*t)
                row = lambda t, w: [Vector((-w*L, y(t)+.06*L, t*L)), Vector((0, y(t), t*L)), Vector((w*L, y(t)+.06*L, t*L))]
                a, b, c = row(.05, .07), row(.42, .235), row(.74, .20); tip = Vector((0, y(1), L))
                for p, q, m in ((a, b, 'MoonpetalDeep'), (b, c, 'Moonpetal')):
                    face(m, [p[0], p[1], q[1], q[0]]); face(m, [p[1], p[2], q[2], q[1]])
                face('Moonpetal', [c[0], c[1], tip]); face('Moonpetal', [c[1], c[2], tip])
    lathe('Moonglow', [(.02*r, .10*r), (.16*r, .17*r), (.30*r, .12*r), (.36*r, .03*r)], 7)
    lathe('Stem', [(-.16*r, .05*r), (.03*r, .20*r)], 6)
def blade(L, w, m='Leaf'):
    """Arching strap leaf, root at origin, bending toward +Z."""
    P = [Vector((0, L*(.95*t-.62*t*t), L*(.25*t+.62*t*t))) for t in (0, .35, .7, 1)]; W = (.5, 1, .8, 0); row = [[p+Vector((s*w*k/2, .22*w*k*(s != 0), 0)) for s in (-1, 0, 1)] for p, k in zip(P, W)]
    for a, b in zip(row, row[1:]):
        for k in (0, 1): face(m, [a[k], a[k+1], b[k+1], b[k]])
def heather(L, bend):
    """Flowering spike: whorls of small bells, violet below and frosted at the tip."""
    c = lambda t: Vector((0, L*t-bend*L*.25*t*t, bend*L*t*t*.6))
    tube('Stem', [c(0), c(.25), c(.5)], .008, 3, None); k = 6
    for i in range(k):
        t = .30+.70*i/k; p = c(t); u = c(t+.05)-p; r = .042*(1-.6*i/k)*(L/.45)**.5; h = .72*L/k*1.45
        with at(m=frame(p, u)):
            with at(0, 0, 0, i*.8):
                a, b = ring(0, r*.45, 5), ring(h*.42, r*1.25, 5); m = 'Frost' if i > 2 else 'Heather'
                grid('Heather', [a, b], cyl=False)
                for j in range(5): face(m, [b[j], b[(j+1) % 5], (0, h, 0)])
def moonflower():
    for x, z, w, h, d, m in ((-.42, -.05, .74, .40, .60, 'Porphyry'), (.30, -.18, .80, .48, .60, 'Slate'), (.62, .22, .52, .27, .46, 'Porphyry'),
                             (-.08, .34, .50, .22, .38, 'Slate'), (-.72, .26, .38, .20, .34, 'Slate'), (-.02, -.42, .55, .30, .42, 'Porphyry'), (.24, .50, .22, .11, .2, 'Porphyry')):
        with at(x, 0, z, rng.uniform(-.5, .5)): rock(m, w, h, d, .30, 2 if w > .45 else 1)
    t = bvh()
    def ground(x, z):
        h = t.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0))); return h[0].y if h[0] else 0.
    for x, z, X, Y, Z, r, m in ((-.05, .05, -.10, .97, .12, .235, 0), (.10, .02, .36, .82, .16, .215, 0), (-.14, .08, -.48, .76, .20, .215, 0), (.02, .16, .10, .60, .42, .20, 0),
                                (.16, -.05, .66, .60, .20, .18, 0), (-.2, .0, -.76, .50, .22, .17, 0), (-.10, .18, -.30, .47, .50, .17, 0), (.05, -.10, .16, .84, -.34, .19, 0), (-.12, -.1, -.40, .66, -.36, .18, 0), (.2, .2, .48, .38, .50, .14, 0)):
        y = ground(x, z)-.05; o = Vector((X-x, 0, Z-z)); d = (o.normalized()*.95+Vector((0, .75, .55 if Z > 0 else -.35))).normalized(); p = Vector((X, Y, Z))
        tube('Stem', [q[:3] for q in spline([(x, y, z), (x+o.x*.35, y+(Y-y)*.55, z+o.z*.35), tuple(p-d*r*.12)], 3)], [.018, .017, .016, .015, .014, .013, .013], 4, None)
        with at(m=frame(p, d)): blossom(r)
    for x, z, X, Y, Z in ((-.08, .12, -.62, .92, -.02), (.12, .0, .56, 1.0, -.1), (.1, .15, .30, .34, .62)):    # furled buds
        y = ground(x, z)-.05; tube('Stem', [q[:3] for q in spline([(x, y, z), ((x+X)/2-.03, (y+Y)/2+.08, (z+Z)/2), (X, Y, Z)], 3)], .011, 4, None)
        with at(X, Y-.01, Z, rng.random()*6, .3): lathe('Stem', [(-.03, .008), (.012, .03)], 6, cap=(False, False)); lathe('MoonpetalDeep', [(.0, .022), (.045, .038)], 6, cap=(False, False)); lathe('Moonpetal', [(.045, .038), (.10, .022), (.14, .002)], 6, cap=(False, False))
    for cx, cz, k, L in ((-.66, .04, 10, .46), (.60, -.02, 10, .50), (.02, .42, 6, .30), (-.18, -.30, 7, .52), (.74, .34, 5, .3), (-.52, .36, 5, .28)):
        y = ground(cx, cz)-.03
        for i in range(k):
            a = i*2.4; q = (i/k)**.5
            with at(cx+.09*q*sin(a), y, cz+.09*q*cos(a), a+rng.uniform(-.3, .3), .12+.55*q): heather(L*rng.uniform(.8, 1.1), rng.uniform(.2, .6))
    for i in range(30):
        a = i*2.399; r = .16+.46*(i/30); x, z = r*sin(a)*1.05, r*cos(a)*.72
        with at(x, ground(x, z)-.03, z, a+rng.uniform(-.4, .4)): blade(rng.uniform(.26, .42), .062)

# ---------------------------------------------------------------- 6 telescope
def gear(r, th, teeth, spokes=0, m='Orichalcum'):
    """Toothed wheel in the XY plane, centred on z=0. Spoked wheels have an open rim."""
    c = []
    for i in range(teeth):
        for f, q in ((-.30, .88), (-.17, 1), (.17, 1), (.30, .88)): a = (i+f)*tau/teeth; c.append(Vector((sin(a)*r*q, cos(a)*r*q, 0)))
    N = len(c); z = Vector((0, 0, th/2)); ri = r*(.70 if spokes else .3)
    I = [Vector((sin((i+.5)*tau/teeth)*ri, cos((i+.5)*tau/teeth)*ri, 0)) for i in range(teeth)]
    for i in range(N): face(m, [c[i]-z, c[i]+z, c[(i+1) % N]+z, c[(i+1) % N]-z])
    for i in range(teeth):
        poly = [I[i-1], *c[4*i:4*i+4], c[(4*i+4) % N], I[i]]
        for s in (1, -1): face(m, [p+z*s for p in (poly[::-1] if s > 0 else poly)])
        if spokes: face(m, [I[i-1]+z, I[i-1]-z, I[i]-z, I[i]+z])
        else:
            face(m, [I[i-1]+z, I[i]+z, z][::-1]); face(m, [I[i-1]-z, I[i]-z, -z])
    for i in range(spokes):
        a = i*tau/spokes; d = Vector((sin(a), cos(a), 0)); w = Vector((d.y, -d.x, 0))*r*.055
        p, q = d*r*.1, d*ri*1.03; k = z*.7
        for a1, b1 in ((w+k, -w+k), (-w+k, -w-k), (-w-k, w-k), (w-k, w+k)): face(m, [p+b1, q+b1, q+a1, p+a1])
    if spokes:
        with at(0, 0, -th*.8, 0, pi/2): lathe(m, [(0, r*.17), (th*1.6, r*.17)], 8)
def telescope():
    T = Vector((-.20, 0, 0)); O, W = 'Orichalcum', 'Walnut'
    with at(*T):
        for i in range(3):                              # splayed walnut legs with brass knuckles and claw feet
            a = .5+i*tau/3; d = Vector((sin(a), 0, cos(a))); top, foot = d*.10+Vector((0, 1.10, 0)), d*.56+Vector((0, .06, 0)); ax = foot-top
            with at(m=frame(foot, -ax, d)):
                L = ax.length; rows = [square(y, h, .28) for y, h in ((.03, .034), (.10, .036), (L*.40, .048), (L*.46, .056), (L*.54, .056), (L*.60, .046), (L*.93, .042), (L, .038))]
                grid(W, rows)
                for y, h in ((.0, .045), (L*.485, .064), (L*.90, .054)): lathe(O, [(y, h*.95), (y+.012, h*1.12), (y+.04, h*1.12), (y+.052, h*.95)], 8, pi/8)
            with at(*(d*.575), a): lathe(O, [(0, .075), (.025, .08), (.05, .05), (.085, .035)], 8)
            tube(O, [d*.32+Vector((0, .575, 0)), Vector((0, .545, 0))], .013, 5, None)
        lathe(O, [(.52, .03), (.53, .13), (.55, .145), (.565, .13), (.57, .05), (.62, .025)], 12)   # spreader tray
        tube('Wrought', [(0, .60, 0), (0, 1.0, 0)], .016, 6, None)
        lathe(O, [(.985, .02), (1.0, .055), (1.04, .10), (1.06, .155), (1.12, .16), (1.135, .11), (1.15, .11)], 12)
        with at(0, 1.175, 0, 0, pi/2): gear(.215, .042, 22)                                          # azimuth ring
        lathe(O, [(1.19, .10), (1.23, .085), (1.27, .10), (1.285, .10)], 12)
        with at(.20, 1.175, .135, .98, pi/2): gear(.062, .05, 8, m='Wrought')
        tube(O, [(.20, 1.10, .135), (.20, 1.26, .135)], .014, 6); 
        with at(.20, 1.26, .135): lathe(W, [(0, .018), (.015, .036), (.045, .036), (.06, .015)], 8)
    piv = T+Vector((0, 1.50, 0)); aim = Vector((-.80, .56, .30)).normalized(); side = aim.cross((0, 1, 0)).normalized()    # +side faces away from the viewer
    if side.z < 0: side = -side
    with at(m=frame(T+Vector((0, 1.27, 0)), (0, 1, 0), side)):          # yoke: arms on local +-Z
        block(O, .15, .04, .36, .012, 0, False)
        for s in (-1, 1):
            with at(0, .02, s*.165):
                P = [square(y, .5, .2) for y in (0, .10, .20, .27, .31)]
                for row, w in zip(P, (.13, .075, .075, .11, .05)):
                    for p in row: p.x *= w; p.z *= .036
                grid(O, P); face(O, P[-1])
        tube('Wrought', [(0, .23, -.215), (0, .23, .26)], .024, 8)
        with at(0, .23, .222): gear(.205, .034, 22, 5)                   # altitude wheel, viewer side
        with at(.0, -.005, .222): gear(.052, .04, 8, m='Wrought')
        tube(O, [(0, -.005, .18), (0, -.005, .30)], .012, 6)
        tube(O, [(0, -.005, .29), (.075, .03, .29)], .010, 5)
        with at(.075, .03, .28, 0, pi/2): lathe(W, [(0, .012), (.012, .02), (.06, .022), (.07, .01)], 7)
        with at(0, .23, .248): spark(O, .035, 4, .4)
    with at(m=frame(piv, aim, side)):                                    # the refractor itself, along local +Y
        n = 16
        lathe(W, [(-.50, .096), (.52, .118)], n, cap=(False, False))
        for y, r, h in ((-.50, .099, .05), (-.13, .106, .035), (.10, .110, .035), (.44, .117, .04)): lathe(O, [(y-.008, r), (y, r+.014), (y+h, r+.014), (y+h+.008, r)], n, cap=(False, False))
        lathe(O, [(.50, .115), (.52, .138), (.55, .142), (.80, .152), (.815, .166), (.85, .166), (.852, .143), (.79, .138)], n, cap=(False, False))
        lathe('Lens', [(.785, .139), (.80, .095), (.808, .04)], n, cap=(False, True))
        lathe(O, [(-.72, .030), (-.70, .044), (-.66, .044), (-.655, .036), (-.60, .036), (-.595, .062), (-.565, .062), (-.55, .085), (-.50, .102), (-.49, .10)], 12, cap=(False, False))
        lathe('Wrought', [(-.80, .036), (-.785, .052), (-.735, .046), (-.715, .030)], 12)
        with at(0, -.58, .0, 0, 0, pi/2): lathe(O, [(-.13, .012), (-.128, .030), (-.105, .030), (-.10, .012), (.10, .012), (.105, .030), (.128, .030), (.13, .012)], 8)
        f = Vector((-.165, 0, -.0))
        with at(-.172, 0, 0):                                            # finder scope
            lathe(W, [(-.36, .024), (-.02, .026)], 8, cap=(False, False)); lathe(O, [(-.42, .020), (-.41, .030), (-.36, .030), (-.355, .024)], 8)
            lathe(O, [(-.025, .026), (-.01, .038), (.05, .042), (.052, .032)], 8, cap=(False, False)); lathe('Lens', [(.03, .036), (.036, .008)], 8, cap=(False, True))
        for y in (-.30, -.08): tube(O, [(-.09, y, 0), (-.172, y, 0)], .014, 5, None)
        for k in range(5):                                               # gilt stars let into the walnut
            with at(0, .19+.05*k, 0, .75-.33*k): spark(O, .022+.008*(k % 2), 4, .35, .112)
    with at(.68, 0, .30, .2):                                            # star-chart stool
        lathe('Cornice', [(0, .27), (.055, .28), (.075, .245), (.11, .215), (.15, .165), (.27, .150), (.33, .185), (.365, .25), (.385, .285), (.455, .29), (.475, .272)], 16, capm='Cornice')
        lathe(O, [(.150, .172), (.163, .178), (.176, .170)], 16, cap=(False, False))
        lathe(O, [(.474, .272), (.484, .262), (.484, .240), (.477, .236)], 16, cap=(False, False)); lathe('Nightchart', [(.476, .24), (.479, .12)], 16, cap=(False, True))
        for a in range(6):
            with at(0, .42, 0, a*tau/6+.1): spark(O, .034, 4, .35, .288)
        S = [(-.15, .06), (-.09, -.03), (-.01, -.05), (.05, .02), (.13, .0), (.15, -.09), (.04, .13), (-.05, .16), (-.06, -.15)]
        for i, (x, z) in enumerate(S):
            with at(x, .481, z, 0, -pi/2): spark(O if i % 3 else 'Lens', .026 if i % 3 else .036, 4, .35)
        for i, j in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (3, 6), (6, 7), (2, 8)):
            a, b = (Vector((S[k][0], .4825, S[k][1])) for k in (i, j)); w = (b-a).cross((0, 1, 0)).normalized()*.0035; face('Lens', [a-w, b-w, b+w, a+w])

SIZE = {'mtn_twisted_cypress_v4': (4.2, 5.6, 0), 'mtn_crystal_spire_crag_v4': (3.2, 5.0, 0), 'mtn_stone_cairn_shrine_v4': (1.4, 2.2, 0),
        'mtn_rope_bridge_span_v4': (5.4, 1.8, 2.0), 'mtn_moonflower_clump_v4': (1.9, 1.1, 0), 'mtn_observatory_telescope_v4': (2.0, 2.3, 0)}
ASSETS = dict(zip(SIZE, (cypress, crag, cairn, bridge, moonflower, telescope)))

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
    except TypeError: pass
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
    elif kind == 'SUN': d.angle = size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o); o.location = bc(Vector(pos))
    if target: o.rotation_euler = (bc(Vector(target))-o.location).to_track_quat('-Z', 'Y').to_euler()
def plain(name, col, rough=.8, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    for k, v in (('Base Color', (*col, 1)), ('Roughness', rough), ('Emission Color', (*col, 1)), ('Emission Strength', emit)): p.inputs[k].default_value = v
    return m
def backdrop():
    prof = [(24, 0), (-11, 0), (-14, .5), (-16.5, 2.2), (-18, 5), (-19, 16)]; v = []; f = []
    for z, y in prof: v += [bc(Vector((x, y-.002, z))) for x in (-40, 40)]
    for i in range(len(prof)-1): f.append((2*i, 2*i+1, 2*i+3, 2*i+2))
    me = bpy.data.meshes.new('Cyc'); me.from_pydata(v, [], f); me.materials.append(plain('Cyc', (.020, .022, .056), .9))
    for p in me.polygons: p.use_smooth = True
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyc', me))
def place(stem, x=0, z=0, yaw=0):
    """Round trip: the sheet shows the exported file, not the builder's mesh."""
    bpy.ops.import_scene.gltf(filepath=str(OUT/(stem+'.glb')))
    mat = Matrix.Translation(bc(Vector((x, 0, z)))) @ Matrix.Rotation(yaw, 4, 'Z')
    for o in list(bpy.context.selected_objects):
        if not o.parent: o.matrix_world = mat @ o.matrix_world
def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam'); o = bpy.data.objects.new('Cam', d); bpy.context.collection.objects.link(o)
    d.lens = lens; o.location = bc(Vector(eye)); o.rotation_euler = (bc(Vector(target))-o.location).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o
def caption(text, x, z, m, size=.27):
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = 'CENTER'; c.materials.append(m)
    o = bpy.data.objects.new(text, c); bpy.context.collection.objects.link(o); o.location = bc(Vector((x, .006, z)))
WARM, COOL = (1, .70, .42), (.34, .62, 1)
def lights(cx, cz, r):
    lamp('AREA', (cx-r*.9, r*1.15, cz+r*1.0), (cx, .8, cz), 78*r*r, WARM, r*.45)     # warm key
    lamp('AREA', (cx+r*1.0, r*.9, cz-r*.95), (cx, 1, cz), 72*r*r, COOL, r*.35)       # cool rim
    lamp('AREA', (cx-r*1.1, r*.7, cz-r*.8), (cx, 1, cz), 26*r*r, (.62, .38, 1), r*.35)
LAYOUT = {  # stem: x, z, yaw, caption, caption z
    'mtn_twisted_cypress_v4': (-5.0, -3.9, 0, 'TWISTED CYPRESS', -2.2), 'mtn_crystal_spire_crag_v4': (4.9, -3.9, -.1, 'CRYSTAL SPIRE CRAG', -1.95),
    'mtn_stone_cairn_shrine_v4': (0, -2.2, 0, 'CAIRN SHRINE', -1.15), 'mtn_rope_bridge_span_v4': (-4.0, 1.7, .22, 'ROPE BRIDGE SPAN', 3.55),
    'mtn_moonflower_clump_v4': (.75, 2.3, 0, 'MOONFLOWER CLUMP', 3.55), 'mtn_observatory_telescope_v4': (4.2, 1.9, 0, 'OBSERVATORY TELESCOPE', 3.4)}
def proof():
    sc = studio(1600, 900); backdrop(); ink = plain('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, x, tz, ink)
    lights(0, -1, 10)
    camera(sc, (0, 6.6, 18.6), (0, 1.75, -1.0), 45)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
def closeups(folder, names):
    for s in names:
        for tag, a in (('a', .25), ('b', pi+.6)):
            sc = studio(900, 800); backdrop(); place(s); w, h, _ = SIZE[s]; r = max(w, h)*1.08
            lights(0, 0, 5); camera(sc, (sin(a)*r*1.75, h*.5+r*.5, cos(a)*r*1.75), (0, h*.47, 0), 50)
            sc.render.filepath = str(Path(folder)/f'{s}_{tag}.png'); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    opt = dict(a.split('=', 1) for a in args if '=' in a); flags = [a for a in args if '=' not in a] or ([] if 'closeups' in opt else ['build', 'proof'])
    names = opt['only'].split(',') if 'only' in opt else list(ASSETS)
    if 'build' in flags:
        OUT.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for n in names: rng.seed(n); ASSETS[n](); export(n)
    if 'closeups' in opt: closeups(opt['closeups'], names)
    if 'proof' in flags: proof()
    print('MOUNTAIN HIGHLANDS DONE')
