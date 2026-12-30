"""Phase 7 asset pack, sheet 22: Sanctuary greenhouse, herb garden and alchemy props.

  blender --background --factory-startup --python build_garden_alchemy_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
The mesh toolkit is the one build_wilderness_pack.py uses, carried here so each pack
builds alone. Material names shared with blender_v3/build_v3.py keep that file's look.
"""
import bpy, bmesh, sys, random, math
import numpy as np
from math import sin, cos, pi, tau, sqrt
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent/'province/assets/textures'
OUT = LAB/'assets/models_v4_pack/garden_alchemy'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_22_garden_alchemy.png'
BUDGET = (600, 4200)

# name: texture, tint, metallic, roughness, emission, metres per texture tile, smoothing angle
MATS = {
    'Ashlar':    ('castle_brick', 'ffffff', 0, .78, 0, 1.6, 40),
    'Cornice':   ('trim_stone', 'ffffff', 0, .65, 0, 1.6, 40),
    'Porphyry':  ('amethyst_stone', 'ffffff', 0, .86, 0, 1.0, 50),
    'Walnut':    ('plank_wood', 'ffffff', 0, .67, 0, 1.8, 40),
    'Timber':    ('@grain', 'ffffff', 0, .67, 0, .7, 50),
    'Moss':      ('@moss', 'ffffff', 0, .95, 0, .8, 85),
    'Loam':      ('@loam', 'ffffff', 0, .95, 0, .7, 80),
    'Wicker':    ('@wicker', 'ffffff', 0, .85, 0, .16, 80),
    'Copper':    ('@hammered', 'ffffff', .55, .34, 0, .30, 60),
    'CopperPipe':(None, 'd9743f', .6, .30, 0, 1, 70),
    'Wrought':   (None, '281839', .7, .39, 0, 1, 40),
    'Orichalcum':(None, 'ffb335', .68, .33, .22, 1, 50),
    'Onyx':      (None, '19132c', .15, .64, 0, 1, 40),
    'Heartwood': (None, 'b0805c', 0, .8, 0, 1, 40),
    'Ringwood':  (None, '7d5145', 0, .85, 0, 1, 40),
    'Rope':      (None, 'b98a4e', 0, .95, 0, 1, 70),
    'Leather':   (None, '7a4030', 0, .7, 0, 1, 60),
    'Wine':      (None, 'ac1637', 0, .89, 0, 1, 50),
    'Stem':      (None, '3c8463', 0, .8, 0, 1, 70),
    'Silverleaf':(None, 'b4dcdc', .05, .5, .06, 1, 25),
    'SilverDeep':(None, '6ba4b4', .05, .55, .03, 1, 25),
    'Emerald':   (None, '2f9d6b', 0, .7, .04, 1, 25),
    'DuskLeaf':  (None, '4a45a8', 0, .7, .03, 1, 25),
    'Duskberry': (None, 'a02be0', .05, .22, .35, 1, 80),
    'Blossom':   (None, 'b862ff', 0, .6, .30, 1, 45),
    'BlossomDeep':(None, '7436d6', 0, .6, .22, 1, 45),
    'DriedCap':  (None, 'd08a5c', 0, .85, 0, 1, 60),
    'StarPetal': (None, 'a9ecff', 0, .4, .85, 1, 40),
    'StarThroat':(None, 'b07cff', 0, .4, .80, 1, 40),
    'AmberPane': (None, 'ff9d2e', 0, .32, 2.6, 1, 80),
    'HoneyGlaze':(None, 'ff9a14', .05, .16, .75, 1, 70),
    'HoneyDeep': (None, 'c05c08', .05, .3, .30, 1, 40),
    'RuneCyan':  (None, '18c4ee', .05, .3, 1.5, 1, 55),
    'ElixirViolet':(None, 'a23cff', .05, .2, 1.5, 1, 70),
    'Geode':     (None, '9a3cff', .1, .22, .95, 1, 25),
    'GeodeDeep': (None, '5a18b4', .1, .2, .35, 1, 25),
    'EmberGlow': (None, 'ff5208', 0, .52, 1.7, 1, 40),
    'Glass':     (None, 'a8e6f2', 0, .06, .05, 1, 35),
    'Water':     (None, '2aa7d8', 0, .1, .25, 1, 60),
}
ALPHA = {'Glass': .20, 'Water': .38}
TWO_SIDED = {'Silverleaf', 'SilverDeep', 'Emerald', 'DuskLeaf', 'StarPetal', 'StarThroat', 'Blossom', 'BlossomDeep'}
rng = random.Random(1447)
faces = []
parts = {}
XF = [Matrix.Identity(4)]
def part(name, pivot=(0, 0, 0)):
    """Start a mesh node. Hovering pieces get their own pivot so the game can spin or bob them."""
    global faces
    faces = parts.setdefault(name, (Vector(pivot), []))[1]

# ---------------------------------------------------------------- materials
def pixels(tex):
    im = bpy.data.images.load(str(TEX/f'p_{tex}.png'), check_existing=True)
    return im, np.array(im.pixels[:], dtype='f').reshape(im.size[1], im.size[0], 4)
def bake(name, px, data=False):
    im = bpy.data.images.new(name, width=px.shape[1], height=px.shape[0], alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(px.astype('f').ravel()); im.pack()
    return im
def tiled(px): return np.concatenate([np.concatenate([px, px[:, ::-1]], 1), np.concatenate([px, px[:, ::-1]], 1)[::-1]], 0)
def wrap(n):
    y, x = np.mgrid[0:n, 0:n]/n
    return x.astype('f'), y.astype('f')
def painted(tex):
    """Tileable swatches regraded from the province paintings, or drawn here in the same palette."""
    if tex == '@moss':       # bog foliage leaves, regraded from violet to emerald
        px = pixels('bog_foliage')[1]
        v = px[:, :, :3].mean(2); v = np.clip((v-v.min())/(np.percentile(v, 99)-v.min()), 0, 1)[:, :, None]
        dark, mid, lit = (np.array(c, 'f') for c in ((.03, .13, .13), (.12, .40, .25), (.50, .78, .36)))
        px[:, :, :3] = np.where(v < .5, dark+(mid-dark)*v*2, mid+(lit-mid)*(v*2-1))
        return px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    if tex == '@loam':       # jungle floor, lifted so the soil reads against dark timber
        px = pixels('jungle_floor')[1]; px[:, :, :3] = np.clip(px[:, :, :3]*np.array((1.75, 1.45, 1.35), 'f'), 0, 1)
        return px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    if tex == '@grain':      # one clean plank, mirrored so turned and round timber has no seams
        t = pixels('plank_wood')[1][120:450, 268:326]; t = t[np.linspace(0, 329, 128).astype(int)][:, np.linspace(0, 57, 128).astype(int)]
        t = tiled(t); t[:, :, :3] = np.clip(t[:, :, :3]*1.3, 0, 1); return t
    x, y = wrap(128); px = np.ones((128, 128, 4), 'f')
    if tex == '@wicker':     # straw rope bound with slanted ties
        straw = .5+.5*np.sin(tau*(y*9+x*2+.12*np.sin(tau*x*3))); f = (x*4+y) % 1; tie = np.clip(1-np.abs(f-.5)/.17, 0, 1)**.5
        v = .50+.34*straw; gap = np.clip(1-np.abs(np.abs(f-.5)-.21)/.06, 0, 1)
        body = np.stack([v*1.02, v*.66, v*.31], 2); bind = np.stack([.62+.36*tie, .40+.30*tie, .16+.16*tie], 2)
        px[:, :, :3] = np.where((tie > 0)[:, :, None], bind, body)*(1-.55*gap[:, :, None])
    else:                    # @hammered: overlapping planished dimples
        r = np.random.default_rng(7); d = np.full((128, 128), 9., 'f')
        for i in range(6):
            for j in range(6):
                cx, cy = (i+.5*(j % 2)+r.uniform(-.2, .2))/6, (j+r.uniform(-.2, .2))/6
                d = np.minimum(d, np.hypot((x-cx+.5) % 1-.5, (y-cy+.5) % 1-.5))
        v = np.clip(d/.11, 0, 1)**1.4; warm = .5+.5*np.sin(tau*(x+np.sin(tau*y)*.3))
        px[:, :, :3] = np.stack([.80+.20*v, .37+.22*v+.03*warm, .19+.16*v], 2)
    return px
def maps(tex):
    """Albedo plus the relief map derived from it, as v3 does. Relief is halved to 256 px."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    px = painted(tex) if tex[0] == '@' else pixels(tex)[1]
    alb = bake(tex+'_albedo', px)
    if px.shape[0] == 512: px = px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    h = px[:, :, :3].mean(2)**.55
    n = np.stack([*(1.8*(np.roll(h, 1, k)-np.roll(h, -1, k)) for k in (1, 0)), np.ones_like(h)], axis=2)
    px = px.copy(); px[:, :, :3] = .5+.5*n/np.linalg.norm(n, axis=2)[:, :, None]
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
    m.use_backface_culling = name not in TWO_SIDED
    p.inputs['Alpha'].default_value = ALPHA.get(name, 1)
    if name in ALPHA: m.surface_render_method = 'BLENDED'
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
    'Ashlar': [(28, 49, 2, 11), (53, 78, 2, 11), (13, 34, 13, 23), (37, 55, 13, 23), (60, 83, 13, 23), (28, 53, 38, 47), (56, 80, 38, 47), (35, 62, 76, 85)],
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
    for t in f: face(m, [P[i] for i in t], None, off)
def drape(tree, c, r, d=(0, -1, 0), lift=.045, n=9, rings=3, drop=.35, m='Moss', stretch=1.):
    """Moss mat projected along d onto whatever has been built, spilling over edges."""
    c = Vector(c); d = Vector(d).normalized(); u = d.orthogonal().normalized(); w = d.cross(u)
    hit = tree.ray_cast(c, d)
    if hit[0] is None: return
    mid = hit[0]; prev = [mid-d*lift*1.15]*n; ph = rng.uniform(0, 9)
    jag = [rng.uniform(.68, 1.2) for _ in range(n)]; rows = []
    for k in range(1, rings+1):
        f = k/rings; row = []
        for i in range(n):
            a = i*tau/n+ph
            o = (u*cos(a)*stretch+w*sin(a))*r*f*jag[i]
            h = tree.ray_cast(c+o, d)
            up = lift*(1-f**2.2)*rng.uniform(.75, 1.3)-(.014 if k == rings else 0)
            if h[0] is not None and (h[0]-mid).dot(d) < drop: p = h[0]-d*up+h[1]*max(0, up)*.35
            else: p = prev[i]+d*r*.3*rng.uniform(.6, 1.6)+(prev[i]-mid).normalized()*.012
            row.append(p)
        rows.append(row); prev = row
    sgn = 1 if (rows[0][1]-rows[0][0]).cross(rows[1][0]-rows[0][0]).dot(d) < 0 else -1
    top = mid-d*lift*1.15
    s = MATS[m][5]; uv = lambda p: ((p-c).dot(u)/s+ph, (p-c).dot(w)/s+(p-c).dot(d)/s*.7)
    def put(p):
        p = p[::sgn]; faces.append((m, p, [uv(q) for q in p]))
    for i in range(n):
        j = (i+1) % n; e = (rows[0][j]-rows[0][i]).cross(top-rows[0][i]).dot(d)
        t = [top, rows[0][i], rows[0][j]]; faces.append((m, t if e < 0 else t[::-1], [uv(q) for q in (t if e < 0 else t[::-1])]))
        for a, b in zip(rows, rows[1:]):
            q = [a[i], b[i], b[j], a[j]]
            nn = (q[1]-q[0]).cross(q[2]-q[0])+(q[2]-q[0]).cross(q[3]-q[0])
            q = q if nn.dot(d) < 0 or abs(nn.normalized().dot(d)) < .05 and nn.dot((a[i]+b[j])/2-mid) > 0 else q[::-1]
            faces.append((m, q, [uv(p) for p in q]))
def crystal(h, r, n=6):
    """Prism with an off-centre point; alternating facets keep the glow readable."""
    a, b = ring(-.05, r*.8, n), ring(h*rng.uniform(.6, .72), r, n)
    tip = Vector((rng.uniform(-.3, .3)*r, h, rng.uniform(-.3, .3)*r)); f = rng.randrange(2)
    for k in range(n):
        q = (k+1) % n
        face('Geode' if (k+f) % 2 else 'GeodeDeep', [a[k], a[q], b[q], b[k]])
        face('GeodeDeep' if (k+f) % 3 == 0 else 'Geode', [b[k], b[q], tip])
def cluster(items):
    """items: position, height, radius, growth direction."""
    for x, y, z, h, r, *d in items:
        with at(m=frame((x, y, z), d)): crystal(h, r)
def mushroom(h, r, m, lean=0):
    with at(0, 0, 0, rng.uniform(0, tau), lean):
        lathe('Heartwood', [(-.02, r*.24), (h*.8, r*.17)], 5, cap=(False, False))
        lathe(m, [(h*.74, r*.95), (h*.82, r), (h*.95, r*.72), (h*1.05, r*.2)], 7)
# ---------------------------------------------------------------- export
def bc(p): return Vector((p.x, -p.z, p.y))
def finish(name, pivot, faces):
    for _, q, _ in faces:                                 # anything sunk below grade ends at grade
        for p in q: p.y = max(0, p.y)
    used = list(dict.fromkeys(m for m, _, _ in faces))
    me = bpy.data.meshes.new(name); v = []; f = []
    for _, q, _ in faces: f.append(tuple(range(len(v), len(v)+len(q)))); v.extend(bc(p-pivot) for p in q)
    me.from_pydata(v, [], f)
    for m in used: me.materials.append(material(m))
    me.polygons.foreach_set('material_index', [used.index(m) for m, _, _ in faces])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for _, _, uv in faces for p in uv for c in p])
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.triangulate(b, faces=[p for p in b.faces if len(p.verts) > 3])
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=2e-4)
    bmesh.ops.dissolve_degenerate(b, dist=1e-5, edges=b.edges)
    for p in b.faces: p.smooth = True
    for e in b.edges:
        l = e.link_faces
        e.smooth = len(l) == 2 and l[0].material_index == l[1].material_index and \
            math.degrees(e.calc_face_angle(pi)) < MATS[used[l[0].material_index]][6]
    b.to_mesh(me); b.free(); me.validate(); me.update()
    o = bpy.data.objects.new(name, me); o.location = bc(pivot); bpy.context.collection.objects.link(o)
    w = o.modifiers.new('Weighted', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    return o
def export(name):
    objs = [finish(k, *v) for k, v in parts.items()]; parts.clear()
    tris = sum(len(o.data.polygons) for o in objs)
    P = [o.matrix_basis @ v.co for o in objs for v in o.data.vertices]
    lo, hi = ([f(p[k] for p in P) for k in range(3)] for f in (min, max))
    mid = Vector(((lo[0]+hi[0])/2, (lo[1]+hi[1])/2, lo[2]))      # origin: centre of the footprint, on the ground
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.location -= mid; o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    path = OUT/(name+'.glb')
    # JPEG images keep each file near a quarter of the PNG size; Godot reads both.
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
        export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    print(f'BUILT {name} tris={tris} size={hi[0]-lo[0]:.2f}x{hi[2]-lo[2]:.2f}x{hi[1]-lo[1]:.2f} (w,h,d) low={lo[2]:.4f} bytes={path.stat().st_size}', [(o.name, len(o.data.polygons)) for o in objs])
    for o in objs: bpy.data.objects.remove(o, do_unlink=True)
    assert BUDGET[0] <= tris <= BUDGET[1] or 'loose' in sys.argv, f'{name}: {tris} triangles'

# ---------------------------------------------------------------- garden vocabulary
def ball(m, p, r, sub=1, sq=(1, 1, 1)):
    v, f = ICO[sub]
    for t in f: face(m, [Vector(p)+Vector((v[i].x*r*sq[0], v[i].z*r*sq[1], -v[i].y*r*sq[2])) for i in t])
def octa(m, p, r, h=None):
    """Eight-sided spark: motes, dust and small gems."""
    p = Vector(p); e = ring(0, r, 4)
    for i in range(4):
        for s in (-1, 1): out(m, [p+e[i-1], p+e[i], p+Vector((0, s*(h or r), 0))], p)
def leaf(m, p, d, L, w, droop=.25, fold=.22, up=(0, 1, 0)):
    """Folded two-segment leaf, four triangles."""
    p = Vector(p); d = Vector(d).normalized(); up = Vector(up)
    s = d.cross(up); s = (s if s.length > 1e-3 else d.orthogonal()).normalized(); n = s.cross(d)
    c = p+d*L*.45+n*droop*L*.22; a, b = c+s*w/2+n*fold*w, c-s*w/2+n*fold*w; t = p+d*L-Vector((0, 1, 0))*droop*L
    for q in ([p, a, c], [a, t, c], [p, c, b], [c, t, b]): face(m, q)
def petal(m, p, d, L, w, curl, up, tipm=None):
    """Three-segment petal that opens and rolls back at the tip; ten triangles."""
    p = Vector(p); d = Vector(d).normalized(); up = Vector(up).normalized(); s = d.cross(up).normalized(); n = s.cross(d); rows = []
    for f, k, h in ((0, .22, 0), (.36, 1, .16), (.72, .74, .20), (1, 0, .20-curl)):
        c = p+d*L*f*(1-.12*curl*f)+n*L*h; rows.append((c+s*w/2*k+n*w*.18*k, c, c-s*w/2*k+n*w*.18*k))
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        mm = tipm if tipm and i == 0 else m
        face(mm, [a[0], b[0], b[1], a[1]]); face(mm, [a[1], b[1], b[2], a[2]])
def sprig(p, d, L, pairs=4, size=.13, ms=('Silverleaf', 'SilverDeep'), stem='Stem', w=.42):
    """Curving stem with paired leaves, largest near the foot."""
    p = Vector(p); d = Vector(d).normalized(); side = d.cross(Vector((0, 1, 0))); side = (side if side.length > .05 else Vector((1, 0, 0))).normalized()
    P = lambda f: p+d*L*f+Vector((0, L*.16*f*f, 0))
    tube(stem, [P(0), P(.55), P(1)], [.010, .008, .004], 3, None); a = rng.uniform(0, tau)
    for i in range(pairs):
        f = .22+.70*i/max(1, pairs-1); l = size*(1.08-.45*f); a += 1.35
        o = Matrix.Rotation(a, 3, d) @ side
        for k in (-1, 1): leaf(ms[(i+(k > 0)) % len(ms)], P(f), o*k+d*.55, l, l*w, .22, up=d)
    leaf(ms[0], P(1), d, size*.6, size*.6*w, .1)
def silverleaf(x, y, z, n=4, L=.3, lean=.55, size=.135, pairs=4):
    a = rng.uniform(0, tau)
    for i in range(n):
        t = a+i*tau/n+rng.uniform(-.3, .3); k = lean*rng.uniform(.6, 1.2)
        sprig((x+sin(t)*.03, y, z+cos(t)*.03), (sin(t)*k, 1, cos(t)*k), L*rng.uniform(.85, 1.12), pairs, size)
def duskberry(x, y, z, n=4, L=.28):
    """Arching canes, each ending in a hanging cluster of berries."""
    a = rng.uniform(0, tau)
    for i in range(n):
        t = a+i*tau/n+rng.uniform(-.25, .25); o = Vector((sin(t), 0, cos(t))); l = L*rng.uniform(.9, 1.15)
        P = [Vector((x, y, z)), Vector((x, y+l*.62, z))+o*l*.25, Vector((x, y+l*.80, z))+o*l*.62, Vector((x, y+l*.60, z))+o*l*.88]
        tube('Stem', P, [.011, .009, .007, .004], 3, None)
        for k, (q, s) in enumerate(((P[1], 1), (P[1], -1), (P[2], 1), (P[2], -1))): leaf('DuskLeaf' if k % 3 else 'Emerald', q, o*.6+Vector((o.z, .35, -o.x))*s, .125, .07, .3)
        for k in range(3): ball('Duskberry', P[3]+Vector((rng.uniform(-.022, .022), -.012-.03*k, rng.uniform(-.022, .022))), .029-.003*k)
def flat(m, pts, z=0): face(m, [(x, y, z) for x, y in pts])
def disc(x, y, r, n=8): return [(x+r*cos(i*tau/n), y+r*sin(i*tau/n)) for i in range(n)]
def crescent(r, th, m='Orichalcum', n=9):
    """Upward-opening moon in the XY plane, centred on its outer circle."""
    q = .83; A, B, d = 2.3, 2.024, .302
    o = [Vector((r*sin(A*(2*j/n-1)), -r*cos(A*(2*j/n-1)), 0)) for j in range(n+1)]
    i_ = [Vector((r*q*sin(B*(2*j/n-1)), r*(d-q*cos(B*(2*j/n-1))), 0)) for j in range(n+1)]; z = Vector((0, 0, th/2))
    for j in range(n):
        a, b, c, e = o[j], o[j+1], i_[j+1], i_[j]
        face(m, [a+z, b+z, c+z, e+z]); face(m, [e-z, c-z, b-z, a-z]); face(m, [a-z, b-z, b+z, a+z]); face(m, [e+z, c+z, c-z, e-z])
def rivet(x, y, z, r=.016, yaw=0):
    with at(x, y, z, yaw, pi/2): lathe('Orichalcum', [(0, r), (r*.7, r*.55)], 6, cap=(False, True))
def band(m, x, z, y0, y1, r0, r1=None, n=12, t=.008, turn=0):
    """Raised strap around a turned body."""
    r1 = r1 or r0
    with at(x, 0, z): lathe(m, [(y0, r0-t), (y0, r0+t), (y1, r1+t), (y1, r1-t)], n, turn, cap=(False, False))
def panel(m, a, b, c, d, t=.03, bev=.008):
    """Board from four outer corners (counter-clockwise from outside), grain along a-b."""
    q = [Vector(p) for p in (a, b, c, d)]; n = (q[1]-q[0]).cross(q[3]-q[0]).normalized(); mid = sum(q, Vector())/4-n*t/2
    cell = rng.choice(CELLS['Walnut']); L = (q[1]-q[0]).length; v0 = rng.random()
    f = [p+((q[(i+1) % 4]-p).normalized()+(q[i-1]-p).normalized())*bev for i, p in enumerate(q)]; e = [p-n*bev for p in q]; k = [p-n*t for p in q]
    U = [(1, 0), (1, 1), (0, 1), (0, 0)]; uv = [((cell[0]+(cell[1]-cell[0])*u)/100, v0+v*L/1.8) for u, v in U]
    out(m, f, mid, uv); out(m, k, mid, uv)
    for i in range(4):
        j = (i+1) % 4; out(m, [e[i], e[j], f[j], f[i]], mid, [uv[i], uv[j], uv[j], uv[i]]); out(m, [k[i], k[j], e[j], e[i]], mid, [uv[i], uv[j], uv[j], uv[i]])
def mound(m, w, d, y, h, nx=8, nz=5, wob=.02, power=2.4):
    """Heaped soil: a height field that falls to y at its edges."""
    def P(i, k):
        u, v = 2*i/nx-1, 2*k/nz-1; e = max(0, 1-abs(u)**power)*max(0, 1-abs(v)**power)
        return Vector((u*w/2, y+h*e**.6+(rng.uniform(-wob, wob) if e else 0), v*d/2))
    G = [[P(i, k) for i in range(nx+1)] for k in range(nz+1)]
    for k in range(nz):
        for i in range(nx): face(m, [G[k+1][i], G[k+1][i+1], G[k][i+1], G[k][i]])
def vessel(m, prof, n=12, x=0, z=0, cap=(True, True)):
    with at(x, 0, z): lathe(m, prof, n, cap=cap)
def flask(x, y, z, s, m, tall=False):
    """Glass shell over a glowing charge, gold collar and cork."""
    body = [(0, .60), (.10, .98), (.32, 1.0), (.95, .34), (1.25, .28), (1.55, .28)] if tall else [(0, .45), (.14, .82), (.48, 1), (.84, .78), (1.08, .34), (1.5, .28)]
    fill = [(.05, .52), (.14, .86), (.33, .88), (.70, .52)] if tall else [(.06, .42), (.18, .74), (.48, .88), (.70, .78)]
    with at(x, y, z):
        lathe('Glass', [(a*s, b*s) for a, b in body], 10, cap=(True, False)); lathe(m, [(a*s, b*s) for a, b in fill], 10)
        lathe('Orichalcum', [(1.42*s, .29*s), (1.44*s, .37*s), (1.54*s, .37*s), (1.56*s, .29*s)], 8, cap=(False, False))
        lathe('Heartwood', [(1.45*s, .25*s), (1.78*s, .30*s)], 6)

# ---------------------------------------------------------------- 1 raised herb bed
def stake(x, y, z, yaw, h, icon, lean=0):
    with at(x, y, z, yaw, -.10, lean):
        block('Walnut', .055, h, .04, .010, .003)
        for q in range(4):
            c = [(-.0275, h, .02), (.0275, h, .02), (.0275, h, -.02), (-.0275, h, -.02)]; face('Heartwood', [c[q], c[(q+1) % 4], (0, h+.05, 0)])
        with at(0, h-.19, .034): block('Walnut', .235, .165, .030, .014, .003)
        with at(0, h-.108, .0505):
            for q in ([(-.10, -.066), (.10, -.066), (.10, -.058), (-.10, -.058)], [(-.10, .058), (.10, .058), (.10, .066), (-.10, .066)]): flat('Orichalcum', q)
            if icon == 'leaf':
                flat('Silverleaf', [(-.055, -.028), (-.01, -.040), (.034, -.012), (.060, .038), (.012, .030), (-.030, .010)]); flat('Emerald', [(-.066, -.040), (-.058, -.044), (.040, .024), (.036, .028)], .002)
            elif icon == 'berry':
                for a, b in ((-.024, -.012), (.024, -.012), (0, -.036)): flat('Duskberry', disc(a, b+.004, .019))
                flat('Emerald', [(0, .010), (.045, .020), (.050, .044), (.012, .034)]); flat('Emerald', [(0, .010), (-.012, .034), (-.050, .044), (-.045, .020)])
            else:
                flat('RuneCyan', [(.054*cos(i*pi/6), .002+.044*sin(i*pi/6)) for i in range(7)]); flat('Heartwood', [(-.014, -.046), (.014, -.046), (.010, -.001), (-.010, -.001)])
def herb_bed():
    part('HerbBed')
    W, D = 2.36, 1.26
    for s in (-1, 1):                                             # dressed footing, individually settled
        x = -W/2
        for f in ((.27, .22, .28, .23) if s > 0 else (.22, .29, .23, .26)):
            w = W*f; 
            with at(x+w/2, 0, s*(D/2-.09), 0 if s > 0 else pi): block('Cornice', w*.985, .25+rng.uniform(-.015, .012), .19, .030, .010)
            x += w
        for z in (-.215, .215):
            with at(s*(W/2-.10), 0, z, s*pi/2): block('Cornice', .43, .25+rng.uniform(-.015, .01), .18, .030, .010)
    for yaw, half, L in ((0, D/2-.075, W-.2), (pi, D/2-.075, W-.2), (pi/2, W/2-.075, D-.2), (-pi/2, W/2-.075, D-.2)):   # two boards a side
        with at(yaw=yaw):
            for y in (.325, .475):
                with at(0, y, half, 0, pi/2, rng.uniform(-.006, .006)): board(L, .146, .05, seg=1)
    for x in (-1, 1):
        for z in (-1, 1):
            with at(x*(W/2-.075), .20, z*(D/2-.075)):
                block('Walnut', .15, .47, .15, .018, .005); lathe('Wrought', [(.47, .118), (.50, .118), (.515, .095)], 4, pi/4)
                with at(0, .505, 0): lathe('Orichalcum', [(0, .045), (.035, .062), (.075, .045), (.10, .01)], 6, cap=(False, True))
    for z in (-1, 1):
        with at(0, .578, z*(D/2-.07)): board(W-.29, .15, .04, seg=1)
        with at(z*(W/2-.07), .578, 0, pi/2): board(D-.29, .15, .04, seg=1)
    for x in (-.40, .40):                                         # iron straps
        with at(x, .26, D/2-.066): block('Wrought', .062, .295, .018, .005, 0)
        for y in (.32, .48): rivet(x, y, D/2-.057)
    mound('Loam', W-.2, D-.2, .50, .11, 9, 5)
    t = bvh()
    for x, z, r, y in ((-1.02, .62, .17, .3), (.10, .60, .15, .3), (1.10, .40, .17, .3), (-1.12, -.42, .17, .3), (.72, -.60, .16, .3)): drape(t, (x, y, z), r, lift=.03, drop=.24, n=8, rings=2)
    for x, z, r in ((-.70, .56, .15), (.62, .58, .14), (1.12, -.1, .13)): drape(t, (x, .9, z), r, lift=.028, drop=.3, n=8, rings=2)
    for x, z, n, L in ((-.86, .10, 5, .32), (-.52, .28, 4, .26), (-.62, -.30, 4, .34), (.93, -.24, 4, .32)): silverleaf(x, .57, z, n, L)
    for x, z, lx, lz in ((-.34, .46, -.2, 1), (-.95, .42, -.6, 1), (.98, .40, .7, 1)): sprig((x, .565, z), (lx, .45, lz), .27, 4, .13)   # spilling over the rail
    duskberry(.14, .57, -.22, 4, .36); duskberry(.55, .57, .14, 4, .31)
    for x, z, h, r, a in ((-.12, .24, .20, .085, .05), (.02, .33, .13, .060, -.15), (-.22, .36, .10, .048, .2), (.88, .20, .19, .078, .08), (.77, .32, .11, .052, -.2), (-.28, -.10, .16, .066, .1)):
        with at(x, .57, z): mushroom(h, r, 'RuneCyan', a)
    stake(-.20, .50, .02, .12, .43, 'leaf', .05); stake(.33, .50, .30, -.10, .37, 'berry', -.06); stake(.72, .50, -.08, -.22, .44, 'cap', .04)

# ---------------------------------------------------------------- 2 terrarium
def lancet(w, y0, y1, n=5):
    """Pointed arch outline from the left springing to the right, through the apex."""
    h = y1-y0; R = (h*h+w*w)/(2*w); a = math.asin(min(1, h/R))
    l = [(-w+R-R*cos(a*i/n), y0+R*sin(a*i/n)) for i in range(n+1)]
    return l+[(-x, y) for x, y in l[-2::-1]]
def terrarium():
    part('Terrarium'); T = pi/8
    lathe('Cornice', [(0, .75), (.10, .75), (.145, .69)], 8, T); lathe('Porphyry', [(.14, .585), (.45, .565)], 8, T, cap=(False, False))
    lathe('Cornice', [(.42, .60), (.46, .67), (.53, .67), (.565, .63)], 8, T)
    for k in range(8):
        with at(yaw=k*pi/4+T):
            with at(0, .13, .555): block('Cornice', .15, .315, .115, .02, .006)
        with at(yaw=k*pi/4):
            with at(0, .30, .527):
                if k % 2 == 0: crescent(.082, .024)
                else: octa('RuneCyan', (0, 0, .004), .034, .062)
    band('Orichalcum', 0, 0, .545, .575, .605, n=8, turn=T)
    R, y0, y1 = .53, .61, 1.24; ap, hw = R*cos(T), R*sin(T)
    lathe('Wrought', [(.56, .57), (.60, .57), (.63, .545), (.63, .45)], 8, T, cap=(False, False)); lathe('Loam', [(.60, .50), (.625, .49)], 8, T, cap=(False, True))
    ogee = [(1.27, .53), (1.42, .515), (1.56, .435), (1.67, .305), (1.75, .175), (1.83, .085), (1.90, .055)]
    lathe('Wrought', [(1.225, .52), (1.225, .555), (1.27, .555), (1.27, .52)], 8, T, cap=(False, False)); band('Orichalcum', 0, 0, 1.24, 1.255, .553, n=8, turn=T)
    def pane(glass=True):                                          # one wall bay, hinge edge at -hw
        if glass: face('Glass', [(-hw, y0, 0), (hw, y0, 0), (hw, y1, 0), (-hw, y1, 0)])
        tube('Wrought', [(x, y, .004) for x, y in lancet(hw-.02, .92, 1.215, 4)], .012, 3, None)
        with at(0, 1.205, .012): octa('Orichalcum', (0, -.115, 0), .020, .036)
    for k in range(8):
        with at(yaw=k*pi/4):
            if k:
                with at(0, 0, ap): pane()
            else:                                                  # the front bay is a door left ajar
                with at(-hw, 0, ap, -1.95), at(hw, 0, 0):
                    pane()
                    for a, b in (((-hw+.012, y0+.03), (-hw+.012, y1-.02)), ((hw-.012, y0+.03), (hw-.012, y1-.02)), ((-hw, y0+.03), (hw, y0+.03)), ((-hw, y1-.02), (hw, y1-.02))): tube('Wrought', [(*a, 0), (*b, 0)], .014, 4)
                    with at(hw-.05, .90, .02): octa('Orichalcum', (0, 0, 0), .024)
            a = k*pi/4+T
        with at(yaw=k*pi/4+T):
            tube('Wrought', [(0, y0, R), (0, y1, R)], .024, 5, None)
            tube('Wrought', [(0, y, r) for y, r in ogee], [.022, .022, .021, .019, .016, .013, .012], 4, None)
            for i in (1, 2, 3):                                    # gilded crockets climbing each rib
                y, r = ogee[i]; leaf('Orichalcum', (0, y, r+.012), (0, .75, 1), .075, .05, -.35, up=(0, 1, -1))
    lathe('Glass', ogee, 8, T, cap=(False, False))
    lathe('Orichalcum', [(1.87, .055), (1.89, .082), (1.915, .082), (1.93, .035), (1.96, .030), (1.975, .045), (1.99, .020)], 8, cap=(False, True))
    with at(0, 2.045, 0): crescent(.068, .024)
    # Emerald mound and the Starbloom Lily.
    grid('Moss', [ring(y, r, 14, 0, .07) for y, r in ((.615, .43), (.70, .39), (.775, .27), (.81, .12))]); face('Moss', ring(.812, .12, 7))
    for x, z, w in ((.27, .20, .15), (-.24, .25, .12), (-.30, -.10, .13)):
        with at(x, .61, z, rng.random()*6): rock('Porphyry', w, w*.8, w, .25, 1, .2)
    for i in range(6):
        t = i*tau/6+.35; o = Vector((sin(t), 0, cos(t))); petal('Emerald', Vector((0, .80, 0))+o*.03, o+Vector((0, .75, 0)), .34, .075, .55, (0, 1, 0))
    for a in (.7, 2.6, 4.4): silverleaf(.30*sin(a), .70, .30*cos(a), 3, .13, .6, .085, 2)
    head = Vector((.02, 1.17, .07)); ax = Vector((.05, .72, .70)).normalized()
    tube('Stem', [(0, .79, 0), (-.03, .95, -.03), (-.02, 1.08, -.01), head], [.020, .016, .015, .022], 6, None)
    tube('Stem', [(-.03, .95, -.03), (-.12, 1.09, -.05), (-.17, 1.13, -.04)], [.010, .009, .010], 4, None)
    with at(m=frame((-.17, 1.13, -.04), (-.5, .8, .1))): lathe('StarPetal', [(0, .014), (.04, .035), (.09, .028), (.14, .003)], 6)
    with at(m=frame(head, ax)):
        for lay, (n, L, w, lift, curl) in enumerate(((6, .27, .115, .28, .42), (6, .20, .085, .75, .20))):
            for i in range(n):
                t = (i+lay*.5)*tau/n; o = Vector((sin(t), lift, cos(t))); petal('StarPetal', o*.012, o, L, w, curl, (0, 1, 0), 'StarThroat')
        for i in range(5):
            t = i*tau/5; q = Vector((sin(t)*.05, .15, cos(t)*.05)); tube('StarThroat', [(0, .02, 0), q], .004, 3, None); octa('AmberPane', q, .013, .018)
        ball('AmberPane', (0, .045, 0), .030)
    part('Terrarium_GlowMotes', (0, 1.22, 0))
    for x, y, z, r in ((.20, 1.36, .14, .015), (-.18, 1.42, .10, .012), (.10, 1.52, -.05, .013), (-.26, 1.02, .22, .012), (.28, 1.06, .20, .014), (-.05, 1.60, .08, .010)): octa('RuneCyan', (x, y, z), r, r*1.5)

# ---------------------------------------------------------------- 3 wheelbarrow kit
def wheelbarrow():
    part('Barrow'); zc = -.17
    with at(0, 0, zc):
        with at(-.655, .255, 0, 0, pi/2):                           # spoked wheel, axle along z
            for m, r0, r1, h in (('Timber', .175, .238, .062), ('Wrought', .232, .255, .074)):
                lathe(m, [(-h/2, r0), (-h/2, r1), (h/2, r1), (h/2, r0), (-h/2, r0)], 18, cap=(False, False))
            for i in range(6):
                t = i*pi/3; tube('Timber', [(sin(t)*.03, 0, cos(t)*.03), (sin(t)*.19, 0, cos(t)*.19)], [.024, .017], 4, None)
            lathe('Walnut', [(-.065, .042), (-.045, .056), (.045, .056), (.065, .042)], 8)
            for s in (-1, 1): lathe('Orichalcum', [(s*.075-.012, .030), (s*.075+.012, .030)], 8)
            tube('Wrought', [(0, -.16, 0), (0, .16, 0)], .015, 6)
        for s in (-1, 1):
            tube('Timber', [(-.73, .262, s*.135), (-.30, .345, s*.19), (.30, .445, s*.27), (.62, .535, s*.30)], [.032, .036, .036, .029], 6)
            tube('Leather', [(.60, .530, s*.299), (.74, .565, s*.306), (.89, .585, s*.31)], [.031, .034, .031], 7)
            band_at = (.615, .534, s*.30)
            with at(m=frame(band_at, (1, .27, s*.05))): lathe('Orichalcum', [(-.014, .038), (.014, .038)], 7)
            tube('Timber', [(.24, .47, s*.27), (.30, .22, s*.30), (.33, 0, s*.33)], [.033, .030, .028], 6)
            with at(m=frame((-.655, .255, s*.135), (0, 0, s))): lathe('Orichalcum', [(.028, .034), (.040, .022)], 7)
        tube('Timber', [(.29, .25, -.30), (.29, .25, .30)], .021, 5)
        # Tapered tub: two boards a side, iron at the corners.
        B = [Vector(p) for p in ((-.36, .39, .20), (.31, .455, .235), (.31, .455, -.235), (-.36, .39, -.20))]
        T = [Vector(p) for p in ((-.60, .73, .31), (.45, .735, .335), (.45, .735, -.335), (-.60, .73, -.31))]
        panel('Walnut', B[3], B[2], B[1], B[0], .02)
        for i in range(4):
            j = (i+1) % 4
            for f, g in ((0, .485), (.505, 1)): panel('Walnut', B[i].lerp(T[i], f), B[j].lerp(T[j], f), B[j].lerp(T[j], g), B[i].lerp(T[i], g), .030, .009)
            n = Vector((B[i].x+T[i].x, 0, B[i].z+T[i].z)).normalized()*.004; tube('Wrought', [B[i]+n, T[i]+n+Vector((0, .012, 0))], .020, 4)
            ball('Orichalcum', T[i]+Vector((0, .022, 0)), .024)
        for x in (-.30, .16):
            for y, f in ((.50, .3), (.66, .8)): rivet(x, y, .255+.075*f, .015)
        with at(-.075, 0, 0): mound('Loam', .98, .60, .665, .20, 9, 6, .015, 2.6)
        t = bvh()
        drape(t, (-.12, 1.2, .06), .27, lift=.022, drop=.3, n=11, rings=2, m='GeodeDeep', stretch=1.25)     # spilled amethyst dust
        drape(t, (-.16, 1.2, .08), .15, lift=.045, drop=.3, n=9, rings=2, m='Geode', stretch=1.3)
        for x, z, h, r, *d in ((-.22, .04, .115, .032, -.3, 1, .2), (-.13, .13, .085, .026, .2, 1, .5), (-.31, .11, .075, .024, -.7, 1, .4), (-.05, .02, .07, .022, .5, 1, 0)):
            with at(m=frame((x, .86, z), d)): crystal(h, r, 5)
        for i in range(12):
            a = rng.random()*tau; q = rng.uniform(.13, .30); x, z = -.12+q*1.25*sin(a), .04+q*.72*cos(a); h = t.ray_cast(Vector((x, 1.2, z+zc)), Vector((0, -1, 0)))
            if h[0]: octa('Geode' if i % 3 else 'Silverleaf', (x, h[0].y+.010, z), .010, .015)
        silverleaf(-.42, .80, -.08, 3, .10, .7, .075, 2)
        with at(.24, .80, .03, .35, .10, -.24):                     # trowel, plunged to the shoulder
            tube('CopperPipe', [(0, -.02, 0), (0, .035, 0)], .011, 6, None); lathe('Timber', [(.03, .015), (.05, .023), (.09, .018), (.125, .024), (.145, .012)], 8)
            for s in (1, -1): face('Copper', [(-.045*s, .0, .004*s), (-.036*s, -.09, .002*s), (.036*s, -.09, .002*s), (.045*s, .0, .004*s)])
            for s in (1, -1): face('Copper', [(-.045*s, .0, .004*s), (.045*s, .0, .004*s), (0, .022, 0)])
    with at(.56, 0, .335, .30):                                      # hammered watering can
        lathe('Copper', [(0, .128), (.018, .140), (.11, .134), (.205, .116), (.235, .098)], 14, cap=(True, False))
        for a, b, r in ((.0, .020, .139), (.112, .130, .133), (.228, .245, .098)): band('Orichalcum', 0, 0, a, b, r, n=14, t=.006)
        lathe('Water', [(.19, .10), (.215, .098)], 10); lathe('CopperPipe', [(.180, .10), (.19, .10)], 10)
        tube('Copper', [(-.115, .060, 0), (-.20, .115, 0), (-.265, .215, 0), (-.315, .270, 0)], [.030, .023, .017, .015], 7, None)
        with at(m=frame((-.312, .266, 0), (-.72, .70, 0))): lathe('Orichalcum', [(0, .016), (.045, .044), (.056, .044), (.062, .030)], 9)
        tube('CopperPipe', [(-.085, .235, 0), (-.06, .34, 0), (.02, .395, 0), (.11, .365, 0), (.185, .27, 0), (.185, .16, 0), (.128, .085, 0)], .0125, 6, None)
        tube('Leather', [(-.035, .362, 0), (.02, .395, 0), (.075, .380, 0)], .018, 6)
        with at(0, .165, .128, 0, -.10): crescent(.034, .010, n=6)

# ---------------------------------------------------------------- 4 drying rack
def hang(x, y, z, L):
    tube('Rope', [(x, y, z), (x, y-L, z)], .006, 3, None)
def knot(x, y, z, r, m='Rope', h=.045):
    with at(x, y, z): lathe(m, [(-h/2, r*.8), (-h*.3, r), (h*.3, r), (h/2, r*.8)], 7)
def bundle(x, y, z, kind, s=1., tie='Wine'):
    """Herbs tied at the stems and hung heads down from y."""
    hang(x, y, z, .10*s); k = y-.15*s; knot(x, k, z, .034*s, tie)
    for i in range(6):
        a = i*tau/6; o = Vector((sin(a), 0, cos(a))); tube('Stem', [Vector((x, k, z))+o*.012*s, Vector((x, k+.075*s, z))+o*.040*s], .006*s, 3, 'same')
    P = Vector((x, k-.01, z)); D = Vector((0, -1, 0))
    if kind == 'silver':
        for n, sp, L, w, dy in ((6, .62, .24, .10, 0), (7, .42, .33, .105, .05), (6, .22, .40, .11, .10)):
            for i in range(n):
                a = (i+dy*7)*tau/n+rng.uniform(-.2, .2); o = Vector((sin(a), 0, cos(a)))
                leaf('Silverleaf' if (i+n) % 2 else 'SilverDeep', P+o*.018*s, D+o*sp, L*s*rng.uniform(.88, 1.08), w*s, -.05, up=o)
    else:
        for i in range(11):
            a = i*2.4; q = .05+.115*sqrt(i/10); o = Vector((sin(a), 0, cos(a))); L = (.36-.9*q+rng.uniform(-.03, .05))*s
            e = P+D*L+o*q*s; tube('Stem', [P+o*.014*s, e], .005*s, 3, None)
            ball('Blossom' if i % 3 else 'BlossomDeep', e, .046*s*rng.uniform(.85, 1.15), 1, (1, .82, 1))
        for i in range(5):
            a = i*tau/5+.3; o = Vector((sin(a), 0, cos(a))); leaf('Emerald', P+o*.02*s, D+o*.9, .16*s, .06*s, 0, up=o)
def cap_string(x, y, z, n=4, s=1.):
    """Dried mushroom caps threaded like beads, dark gills down."""
    hang(x, y, z, (.12+.115*n)*s); yy = y-.14*s
    for i in range(n):
        r = (.078-.007*i)*s*rng.uniform(.92, 1.08)
        with at(x, yy, z, rng.random()*6, rng.uniform(-.25, .25), rng.uniform(-.25, .25)):
            lathe('DriedCap', [(-.026*s, r*.93), (-.012*s, r), (.018*s, r*.74), (.036*s, r*.25)], 8, cap=(False, True)); lathe('Ringwood', [(-.075*s, r*.26), (-.026*s, r*.30), (-.026*s, r*.93)], 8, cap=(True, False))
        yy -= .112*s
def drying_rack():
    part('DryingRack'); yr, X = 1.84, .80
    for s in (-1, 1):
        for q in (-1, 1): tube('Timber', [(s*(X+.05)+q*.018, 0, q*.45), (s*(X+.025)+q*.018, .95, q*.215), (s*X+q*.018, 1.98, -q*.045)], [.048, .042, .036], 7, 'cut', .05)
        tube('Timber', [(s*(X+.04), .43, -.42), (s*(X+.04), .43, .42)], .028, 6, 'cut')
        with at(s*X, yr-.01, 0, 0, 0, pi/2): helix('Rope', .058, -.055, .055, 3, .012, 8, 3)
        with at(s*(X+.018), 1.12, .185, 0, 0, pi/2): helix('Rope', .040, -.045, .045, 2, .010, 7, 3)
        with at(s*.93, yr, 0, 0, 0, -s*pi/2): lathe('Orichalcum', [(0, .040), (.018, .046), (.034, .030)], 7, cap=(False, True))
    tube('Timber', [(-.93, yr, 0), (0, yr+.006, 0), (.93, yr, 0)], .034, 7, 'same', .04)
    tube('Timber', [(-.90, 1.12, .215), (0, 1.105, .215), (.90, 1.12, .215)], .024, 6, 'cut', .04)
    for z in (-.255, -.085, .085, .255):
        with at(0, .478, z, rng.uniform(-.008, .008)): board(1.80, .158, .026, seg=1)
    for x, k, s, tie in ((-.60, 'silver', 1.05, 'Wine'), (-.29, 'violet', 1.05, 'Orichalcum'), (.31, 'silver', 1.0, 'Orichalcum'), (.60, 'violet', 1.08, 'Wine')): bundle(x, yr-.02, 0, k, s, tie)
    cap_string(-.47, 1.10, .215, 4, .95); cap_string(.12, 1.10, .215, 3, .9); cap_string(.47, 1.10, .215, 4, 1.)
    bundle(-.16, 1.10, .215, 'silver', .72, 'Wine')
    # Amber string charm swagged across the front, moon pendant in the middle.
    for s in (-1, 1):
        P = [Vector((s*(X-.80*f), 1.70-.17*sin(f*pi*.5)-.05*sin(f*pi), .10+.03*f)) for f in [i/5 for i in range(6)]]; tube('Rope', P, .006, 3, None)
        for p in P[1:]: ball('AmberPane', p-Vector((0, .020, 0)), .021, 1, (1, 1.25, 1))
    tube('Rope', [(0, 1.53, .13), (0, 1.40, .13)], .006, 3, None)
    with at(0, 1.315, .13): crescent(.090, .022); octa('AmberPane', (0, .025, 0), .032, .050)
    for x, l in ((-.045, .09), (0, .13), (.045, .09)): tube('Rope', [(x, 1.235, .13), (x, 1.235-l, .13)], .004, 3, None); octa('RuneCyan' if x == 0 else 'AmberPane', (x, 1.225-l, .13), .014, .024)
    # Shelf: gathering basket and a jar of petals.
    with at(-.42, .478, .02):
        lathe('Wicker', [(0, .13), (.07, .165), (.14, .175)], 12, cap=(True, False)); lathe('Wicker', [(.135, .17), (.135, .192), (.165, .192), (.165, .160), (.10, .155)], 12, cap=(False, True))
        for i in range(7):
            a = i*tau/7; o = Vector((sin(a), .55, cos(a))); leaf('Silverleaf' if i % 2 else 'Emerald', (.06*sin(a), .11, .06*cos(a)), o, .19, .085, .15)
        for a in (.5, 2.6, 4.6): ball('Blossom', (.07*sin(a), .17, .07*cos(a)), .045, 1, (1, .8, 1))
    with at(.40, .478, .0):
        lathe('Glass', [(0, .085), (.02, .095), (.17, .095), (.20, .07)], 10, cap=(True, False)); lathe('ElixirViolet', [(.012, .080), (.11, .084)], 10); lathe('Timber', [(.195, .075), (.235, .078), (.245, .06)], 9)

# ---------------------------------------------------------------- 5 bee skep
def bee(x, y, z, yaw, s=1.):
    with at(x, y, z, yaw, .15):
        P = [(-.040, .006), (-.026, .021), (-.008, .026), (.012, .025), (.030, .014), (.040, .004)]
        with at(pitch=pi/2):
            for i, m in enumerate(('Onyx', 'HoneyGlaze', 'Onyx', 'HoneyGlaze', 'Onyx')): lathe(m, [(a*s, b*s) for a, b in P[i:i+2]], 6, cap=(i == 0, i == 4))
        for k in (-1, 1): leaf('Silverleaf', (k*.008*s, .022*s, 0), (k, .55, -.35), .060*s, .034*s, -.1)
def skep():
    part('BeeSkep'); y = .40
    for x in (-1, 1):
        for z in (-1, 1):
            with at(x*.41, 0, z*.30): block('Cornice', .17, .10, .17, .022, .006)
            with at(x*.41, .09, z*.30): block('Walnut', .085, 1.03, .085, .012, .004)
            tube('Timber', [(x*.41, .90, z*.30), (x*.27, 1.085, z*.30)], .022, 5, None)
        with at(x*.41, 1.115, 0, pi/2): board(.80, .085, .07, seg=1)
        with at(x*.41, .335, 0, pi/2): board(.60, .07, .05, seg=1)
    for z in (-1, 1):
        with at(0, 1.115, z*.30): board(.90, .075, .065, seg=1)
        with at(0, .345, z*.30): board(.80, .07, .06, seg=1)
    for z in (-.29, -.097, .097, .29):
        with at(0, y, z, rng.uniform(-.01, .01)): board(.96, .186, .045, seg=1)
    # Coiled straw dome.
    env = lambda h: .315*sqrt(max(0, 1-(max(0, h-.10)/.56)**2.3)); H = .60; n = 8; rows = []
    for i in range(n):
        a, b = H*i/n, H*(i+1)/n; ra, rb = env(a), env(b)
        rows += [(y+a+.002, ra*.985-.012), (y+a+(b-a)*.28, ra*.70+rb*.30+.010), (y+a+(b-a)*.72, ra*.30+rb*.70+.010)]
    top = env(H); rows += [(y+H, top)]
    with at(0, 0, -.02):
        lathe('Wicker', rows, 18, cap=(False, True)); lathe('Wicker', [(y+H-.01, .070), (y+H+.02, .082), (y+H+.05, .060), (y+H+.065, .02)], 9)
        # Honey glaze: a poured cap whose skirt runs down in drips.
        jag = [(.15, .30, .19, .13, .25, .17, .34, .20, .14, .27, .16, .22)[i % 12] for i in range(24)]; sk = []
        for f in (0, .30, .62, .88, 1):
            r = []
            for i in range(24):
                h = H-.005-jag[i]*(.55 if i % 2 else 1)*f; o = env(h)+.026-(.018 if f == 1 else 0); o = max(o, .075) if f else .072; r.append(Vector((o*sin(i*tau/24), y+h+(.018 if f == 0 else 0), o*cos(i*tau/24))))
            sk.append(r)
        grid('HoneyGlaze', sk[::-1])
        # Doorway with a straw surround and gilded comb around it.
        dz = env(.12)+.012
        arch = [(-.058, .015)]+[(.058*sin(a), .085+.062*cos(a)) for a in [(-.5+i/6)*pi for i in range(7)]]+[(.058, .015)]
        flat('Onyx', [(x, y+v) for x, v in arch[::-1]], dz+.004); tube('Wicker', [(x*1.18, y+v*1.06-.004, dz) for x, v in arch], .020, 5, 'same')
        def cell(cx, cy, r, m):
            u = lambda k, q: (lambda a, h: Vector((sin(a)*(env(h)+q), y+h, cos(a)*(env(h)+q))))((cx+r*k[0])/.31, cy+r*k[1])
            hx = [(sin(i*pi/3), cos(i*pi/3)) for i in range(6)]
            a, b, c = [u(k, .010) for k in hx], [u(k, .034) for k in hx], [u((k[0]*.70, k[1]*.70), .034) for k in hx]; d = [u((k[0]*.62, k[1]*.62), .020) for k in hx]
            for i in range(6):
                j = (i+1) % 6
                for p, q in ((a, b), (b, c), (c, d)): face('Orichalcum', [p[j], p[i], q[i], q[j]])
            face(m, d[::-1])
        for i, (cx, cy) in enumerate(((.165, .10), (.205, .172), (.123, .172), (.246, .10), (.165, .244), (.246, .244))): cell(cx, cy, .044, 'AmberPane' if i in (1, 4) else 'HoneyGlaze' if i % 2 else 'HoneyDeep')
    with at(0, y+.012, .345): board(.24, .10, .022, seg=1)                          # landing board
    drip = [(-.20, .33), (-.15, .372), (-.09, .39)]
    with at(.215, y+.004, .27): lathe('HoneyGlaze', [(0, .085), (.010, .078), (.014, .03)], 10, cap=(False, True))
    for x, l in ((.17, .13), (.215, .20), (.255, .09)): tube('HoneyGlaze', [(x, y+.006, .355), (x, y-.012, .392), (x, y-l*.6, .395), (x, y-l, .394)], [.018, .017, .010, .016], 5)
    # Rooflet: lapped boards on a steep gable, moss on the weather side.
    ang = .60; ap = 1.495
    for s in (-1, 1):
        for i in range(4):
            d = .095+i*.158
            with at(s*d*cos(ang), ap-d*sin(ang)+.012*(i % 2)+.004, 0, pi/2, 0, 0), at(pitch=s*(ang+.05)): board(.98-rng.uniform(0, .03), .182, .030, seg=1)
    with at(0, ap+.028, 0, pi/2): board(1.0, .10, .035, seg=1)
    for z in (-1, 1):
        q = [Vector(p) for p in ((-.42, 1.10, z*.31), (.42, 1.10, z*.31), (0, 1.425, z*.31))]
        for off, sgn in ((.012, 1), (-.012, -1)):
            tri = [p+Vector((0, 0, off)) for p in q]; face('Walnut', tri if sgn > 0 else tri[::-1])
        for s in (-1, 1):
            a, b = Vector((s*.535, 1.105, z*.475)), Vector((0, 1.47, z*.475)); tube('Timber', [a, b], .024, 4)
    with at(0, 1.225, .335): crescent(.075, .022); octa('AmberPane', (0, .022, 0), .026, .040)
    t = bvh()
    for x, z, r in ((-.25, .22, .20), (-.36, -.18, .17), (.22, -.24, .19), (.33, .30, .15), (-.02, .02, .14)): drape(t, (x, 2, z), r, lift=.034, drop=.22, n=9, rings=2)
    for x, z in ((-.41, .30), (.41, -.30)): drape(t, (x*1.1, .3, z*1.18), .10, lift=.02, drop=.3, n=7, rings=2)
    bee(.33, .80, .40, -.9, 1.1)
    part('BeeSkep_GlowMotes', (0, .80, 0))
    for x, yy, z, r in ((-.40, .72, .36, .017), (-.30, .98, .40, .013), (.44, .62, .42, .015), (.16, 1.03, .42, .014), (-.47, .52, .22, .012), (.48, .97, .20, .016), (-.12, .60, .47, .012), (.30, .50, .47, .011)): octa('AmberPane', (x, yy, z), r, r*1.5)
    part('BeeSkep_Bees', (0, .80, 0)); bee(-.36, .84, .38, .8, 1.2); bee(.10, .74, .44, 2.6, 1.05)

# ---------------------------------------------------------------- 6 alembic still
def alembic():
    part('Alembic'); W, D, h0 = 1.46, .70, .60
    with at(0, 0, 0): block('Cornice', 1.48, .09, .74, .025, .004)
    for x, w in ((-.63, .20), (.02, .19), (.63, .20)):              # ashlar piers
        yy = .085
        for i, h in enumerate((.17, .17, .16)):
            with at(x+rng.uniform(-.005, .005), yy, .01, rng.uniform(-.012, .012)): block('Ashlar', w, h*.985, .64, .020, .006)
            yy += h
    face('Porphyry', [(-.6, .08, -.27), (.6, .08, -.27), (.6, .60, -.27), (-.6, .60, -.27)]); face('Porphyry', [(.6, .08, -.31), (-.6, .08, -.31), (-.6, .60, -.31), (.6, .60, -.31)])
    for x, w in ((-.305, .50), (.325, .46)):
        with at(x, .475, .275): block('Cornice', w, .12, .12, .018, .005)
    with at(0, .585, 0): block('Cornice', 1.50, .115, .78, .028, .004)
    for x in (-.63, .02, .63): 
        with at(x, .645, .391): octa('RuneCyan' if x == .02 else 'Orichalcum', (0, 0, 0), .026, .034)
    # Hearth under the pot.
    for x, z, r in ((-.42, .08, .062), (-.34, .17, .058), (-.24, .07, .066), (-.17, .17, .05), (-.31, .00, .06), (-.46, .20, .045)): ball('EmberGlow' if r > .056 else 'Onyx', (x, .115, z), r, 1, (1, .7, 1))
    for a, b in (((-.47, .15, .02), (-.16, .19, .13)), ((-.44, .19, .17), (-.19, .15, .00))): tube('Timber', [a, b], .034, 6, 'cut')
    for x, z, h, r in ((-.36, .10, .22, .045), (-.27, .12, .27, .055), (-.31, .03, .17, .04)):
        with at(x, .19, z): lathe('AmberPane', [(0, r*.55), (h*.25, r), (h*.6, r*.5), (h, .002)], 5, cap=(False, False))
    y = .70
    # Copper cucurbit on an iron trivet.
    px, pz = -.36, -.02
    band('Wrought', px, pz, y+.035, y+.060, .185, n=14, t=.014)
    for i in range(3):
        a = i*tau/3+.5; tube('Wrought', [(px+.19*sin(a), y+.05, pz+.19*cos(a)), (px+.22*sin(a), y, pz+.22*cos(a))], .014, 4)
    vessel('Copper', [(y+.03, .12), (y+.07, .20), (y+.16, .262), (y+.25, .262), (y+.36, .19), (y+.41, .135), (y+.47, .125)], 16, px, pz, (True, False))
    band('Orichalcum', px, pz, y+.195, y+.225, .264, n=16); band('Orichalcum', px, pz, y+.455, y+.49, .130, n=12, t=.014)
    for i in range(8):
        a = i*tau/8+.2; rivet(px+.270*sin(a), y+.21, pz+.270*cos(a), .013, a)
    for s in (-1, 1): 
        with at(px+s*.262, y+.20, pz, 0): tube('CopperPipe', [(0, .06, 0), (s*.055, .05, 0), (s*.055, -.03, 0), (0, -.04, 0)], .012, 5, None)
    vessel('Glass', [(y+.48, .115), (y+.53, .165), (y+.62, .180), (y+.71, .130), (y+.77, .072)], 14, px, pz, (False, False))
    vessel('ElixirViolet', [(y+.485, .100), (y+.53, .142), (y+.575, .152), (y+.58, .10)], 12, px, pz)
    for x, v, z, r in ((-.02, .615, .03, .018), (.05, .65, .0, .013), (.01, .69, -.02, .010)): ball('ElixirViolet', (px+x, y+v, pz+z), r)
    vessel('Copper', [(y+.75, .085), (y+.77, .100), (y+.80, .095), (y+.85, .045), (y+.90, .030)], 12, px, pz, (False, True)); vessel('Orichalcum', [(y+.89, .034), (y+.915, .046), (y+.94, .020), (y+.985, .014)], 8, px, pz)
    with at(px, 1.76, pz): crescent(.090, .026)
    # Swan neck, condenser worm, receiver.
    cx, cz = .27, -.06
    tube('CopperPipe', [(px+.05, y+.80, pz), (px+.16, y+.865, pz), (px+.30, y+.87, pz-.01), (px+.43, y+.82, pz-.02), (cx-.09, y+.74, cz), (cx-.015, y+.68, cz), (cx, y+.60, cz)], [.046, .042, .036, .031, .027, .024, .022], 8, None)
    with at(m=frame((px+.30, y+.87, pz-.01), (1, -.12, 0))): lathe('Orichalcum', [(-.016, .044), (.016, .044)], 8)
    vessel('Cornice', [(y-.005, .215), (y+.035, .215), (y+.05, .20)], 12, cx, cz, (False, True)); band('Orichalcum', cx, cz, y+.05, y+.09, .178, n=14, t=.010); band('Orichalcum', cx, cz, y+.575, y+.60, .178, n=14, t=.010)
    vessel('Glass', [(y+.05, .176), (y+.59, .176)], 16, cx, cz, (False, False)); vessel('Water', [(y+.055, .160), (y+.46, .160)], 14, cx, cz)
    helix('CopperPipe', .112, y+.56, y+.12, 4.25, .017, 10, 5, cx, cz); tube('CopperPipe', [(cx, y+.62, cz), (cx, y+.585, cz+.05), (cx, y+.56, cz+.112)], .018, 5, None)
    q = Vector((cx+.112, y+.12, cz)); tube('CopperPipe', [q, (cx+.19, y+.125, cz+.02), (cx+.27, y+.20, cz+.07), (cx+.315, y+.262, cz+.11), (cx+.325, y+.215, cz+.125)], [.017, .018, .017, .016, .013], 6, None)
    with at(cx+.325, y, cz+.125):                                    # receiver
        lathe('Glass', [(0, .05), (.02, .088), (.075, .106), (.13, .08), (.165, .034), (.23, .030)], 12, cap=(True, False)); lathe('ElixirViolet', [(.008, .045), (.024, .078), (.075, .094), (.105, .082)], 12)
        lathe('Orichalcum', [(.216, .031), (.222, .040), (.238, .040), (.24, .031)], 8, cap=(False, False))
    flask(.02, y, .22, .088, 'RuneCyan', True); flask(.20, y, .265, .062, 'ElixirViolet'); flask(-.62, y, .22, .060, 'RuneCyan')
    # Kindling and a spare elixir in the cold bay.
    for x, z, v in ((.23, .02, .125), (.31, .03, .125), (.27, .02, .185)): tube('Timber', [(x, v, -.22), (x, v, .20)], .036, 6, 'cut')
    flask(.45, .09, .14, .085, 'RuneCyan')
    t = bvh()
    for x, z, r in ((-.72, .36, .13), (.70, -.30, .14), (.60, .38, .11)): drape(t, (x, .3, z*1.0), r, lift=.02, drop=.3, n=8, rings=2)

ASSETS = {'garden_raised_herb_bed_v4': herb_bed, 'garden_glass_terrarium_v4': terrarium, 'garden_wheelbarrow_kit_v4': wheelbarrow,
          'garden_herb_drying_rack_v4': drying_rack, 'garden_bee_skep_hive_v4': skep, 'garden_alembic_still_v4': alembic}

# ---------------------------------------------------------------- proof sheet
def studio(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 24; sc.cycles.sample_clamp_indirect = 4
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
    'garden_glass_terrarium_v4': (-2.75, -1.75, .22, 'STARBLOOM TERRARIUM', -.80), 'garden_herb_drying_rack_v4': (0, -1.75, 0, 'HERB DRYING RACK', -.98),
    'garden_alembic_still_v4': (2.75, -1.75, -.20, 'ALEMBIC STILL', -1.12), 'garden_raised_herb_bed_v4': (-2.65, 1.05, .16, 'RAISED HERB BED', 2.02),
    'garden_bee_skep_hive_v4': (.05, 1.05, 0, 'BEE SKEP HIVE', 2.02), 'garden_wheelbarrow_kit_v4': (2.55, 1.10, -.22, 'WHEELBARROW KIT', 2.02)}
def proof():
    sc = studio(1600, 900); backdrop()
    ink = plain('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, x, tz, ink, .15)
    lights(0, 0, 6)
    camera(sc, (0, 4.6, 10.6), (0, .72, -.10), 50)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
def closeups(folder, names, flipped=False):
    """Review plates, front and back. flipped paints any back face that shows in hot pink."""
    for s in names:
        for tag, a in (('a', .38), ('b', pi+.6)):
            sc = studio(1000, 900); backdrop(); place(s); lights(0, 0, 3.2)
            if flipped:
                for m in bpy.data.materials:
                    if not m.use_backface_culling or m.name.split('.')[0] in ALPHA or not m.use_nodes: continue
                    nt = m.node_tree; o = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'); src = o.inputs[0].links[0].from_socket
                    g = nt.nodes.new('ShaderNodeNewGeometry'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, 0, .3, 1); e.inputs[1].default_value = 6
                    x = nt.nodes.new('ShaderNodeMixShader'); nt.links.new(g.outputs['Backfacing'], x.inputs[0]); nt.links.new(src, x.inputs[1]); nt.links.new(e.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0])
            top = max((o.matrix_world @ Vector(c)).z for o in sc.objects if o.type == 'MESH' and o.name != 'Cyc' for c in o.bound_box)
            r = max(1.5, top*1.02); camera(sc, (sin(a)*r*2.3, top*.5+r*.95, cos(a)*r*2.3), (0, top*.47, 0), 50)
            sc.render.filepath = str(Path(folder)/f'{s}_{tag}.png'); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    opt = dict(a.split('=', 1) for a in args if '=' in a); flags = [a for a in args if '=' not in a] or ([] if 'closeups' in opt else ['build', 'proof'])
    names = opt['only'].split(',') if 'only' in opt else list(ASSETS)
    if 'build' in flags:
        OUT.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for n in names: rng.seed(n); ASSETS[n](); export(n)
    if 'closeups' in opt: closeups(opt['closeups'], names, 'flipped' in flags)
    if 'proof' in flags: proof()
    print('GARDEN DONE')
