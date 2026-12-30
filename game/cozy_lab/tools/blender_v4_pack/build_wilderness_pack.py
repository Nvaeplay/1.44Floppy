"""Phase 7 asset pack, sheet 03: Fen, Moor, Briarwood and Moonfall landmarks.

  blender --background --factory-startup --python build_wilderness_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
Material names shared with blender_v3/build_v3.py keep that file's values.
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
OUT = LAB/'assets/models_v4_pack/wilderness'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_03_wilderness.png'
BUDGET = (600, 4500)

# name: texture, tint, metallic, roughness, emission, metres per texture tile, smoothing angle
MATS = {
    'Ashlar':    ('castle_brick', 'ffffff', 0, .78, 0, 1.6, 62),
    'Cornice':   ('trim_stone', 'ffffff', 0, .65, 0, 1.6, 62),
    'Porphyry':  ('amethyst_stone', 'ffffff', 0, .86, 0, 1.9, 50),
    'Cobble':    ('mossy_cobble', 'ffffff', 0, .84, 0, 1.5, 62),
    'Bark':      ('bark_wood', 'ffffff', 0, .85, 0, 1.3, 58),
    'Walnut':    ('plank_wood', 'ffffff', 0, .67, 0, 1.8, 40),
    'Moss':      ('@moss', 'ffffff', 0, .95, 0, .8, 85),
    'Wrought':   (None, '281839', .7, .39, 0, 1, 35),
    'Orichalcum':(None, 'ffb335', .68, .33, .22, 1, 35),
    'Onyx':      (None, '19132c', .15, .64, 0, 1, 40),
    # Glows sit deeper than v3's Honey, Runelight, Iolite and Coals so they keep their hue at prop scale.
    'AmberPane': (None, 'ff9d2e', 0, .32, 2.6, 1, 30),
    'RuneCyan':  (None, '18c4ee', .05, .3, 1.5, 1, 55),
    'Geode':     (None, '9a3cff', .1, .22, .95, 1, 25),
    'GeodeDeep': (None, '5a18b4', .1, .2, .35, 1, 25),
    'FungusDeep':(None, '12788f', 0, .5, .45, 1, 60),
    'EmberGlow': (None, 'ff3d00', 0, .52, 1.3, 1, 30),
    'Flame':     (None, 'ff8210', 0, .5, 1.7, 1, 30),
    'Dressed':   ('@dressed', 'ffffff', 0, .7, 0, 1.0, 27),
    'Ultramarine':(None, '243996', .06, .5, 0, 1, 50),
    'Char':      (None, '1d1420', 0, .95, 0, 1, 40),
    'Heartwood': (None, 'b0805c', 0, .8, 0, 1, 40),
    'Ringwood':  (None, '7d5145', 0, .85, 0, 1, 40),
    'Rope':      (None, '8f6a3e', 0, .95, 0, 1, 60),
    'Leather':   (None, '7a4030', 0, .7, 0, 1, 60),
    'Wine':      (None, 'ac1637', 0, .89, 0, 1, 50),
    'Broth':     (None, 'd9862e', 0, .25, .5, 1, 50),
    'Reed':      (None, '2f7d5a', 0, .85, 0, 1, 60),
}
rng = random.Random(1447)
faces = []
XF = [Matrix.Identity(4)]

# ---------------------------------------------------------------- materials
def pixels(tex):
    im = bpy.data.images.load(str(TEX/f'p_{tex}.png'), check_existing=True)
    return im, np.array(im.pixels[:], dtype='f').reshape(im.size[1], im.size[0], 4)
def bake(name, px, data=False):
    im = bpy.data.images.new(name, width=px.shape[1], height=px.shape[0], alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(px.astype('f').ravel()); im.pack()
    return im
def maps(tex):
    """Albedo plus the relief map derived from it, as v3 does. Relief is halved to 256 px."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    _, px = pixels({'@moss': 'bog_foliage', '@dressed': 'trim_stone'}.get(tex, tex))
    if tex == '@moss':   # bog foliage leaves, regraded from violet to emerald
        v = px[:, :, :3].mean(2); v = np.clip((v-v.min())/(np.percentile(v, 99)-v.min()), 0, 1)[:, :, None]
        dark, mid, lit = (np.array(c, 'f') for c in ((.03, .13, .13), (.12, .40, .25), (.50, .78, .36)))
        px[:, :, :3] = np.where(v < .5, dark+(mid-dark)*v*2, mid+(lit-mid)*(v*2-1))
        px = px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    if tex == '@dressed':   # the face of one trim block, mirrored to tile, with faint amethyst veining
        t = px[512-240:512-140, 100:228, :3]; t = np.concatenate([t, t[:, ::-1]], 1); t = np.concatenate([t, t[::-1]], 0)
        t = t[np.linspace(0, t.shape[0]-1, 256).astype(int)]
        v = pixels('amethyst_stone')[1][::2, ::2, :3].mean(2); v = np.clip(v/np.percentile(v, 70), 0, 1.1)[:, :, None]
        px = np.ones((256, 256, 4), 'f'); px[:, :, :3] = np.clip(t*(.72+.28*v), 0, 1)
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
def line(tree, pts, w, m, d, lift=.006):
    """Jagged tapering crack projected along d onto the built surface."""
    d = Vector(d).normalized(); pts = [Vector(p) for p in pts]; row = []
    for i, p in enumerate(pts):
        t = pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]; s = t.cross(d).normalized()*w*(.15 if i in (0, len(pts)-1) else rng.uniform(.6, 1.2))
        e = []
        for q in (p-s, p+s):
            h = tree.ray_cast(q-d*2, d)
            if h[0] is None: return
            e.append(h[0]-d*lift)
        row.append(e)
    for a, b in zip(row, row[1:]):
        q = [a[0], a[1], b[1], b[0]]
        if (q[1]-q[0]).cross(q[2]-q[0]).dot(d) > 0: q.reverse()
        faces.append((m, q, [(0, 0)]*4))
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
def lantern(s=1.):
    """Hex lantern, foot at y=0, 0.62 m tall at s=1. Emissive panes only."""
    P = lambda l: [(y*s, r*s) for y, r in l]
    lathe('Wrought', P([(0, .07), (.05, .17), (.09, .17)]), 6)
    lathe('AmberPane', P([(.09, .125), (.34, .155)]), 6, cap=(False, False))
    for a, b in zip(ring(.08*s, .145*s, 6), ring(.35*s, .175*s, 6)): tube('Wrought', [a, b], .014*s, 3, None)
    lathe('Orichalcum', P([(.335, .185), (.36, .19)]), 6)
    lathe('Wrought', P([(.36, .225), (.385, .215), (.45, .10), (.53, .055), (.55, .075), (.58, .02)]), 6)
def mushroom(h, r, m, lean=0):
    with at(0, 0, 0, rng.uniform(0, tau), lean):
        lathe('Heartwood', [(-.02, r*.24), (h*.8, r*.17)], 5, cap=(False, False))
        lathe(m, [(h*.74, r*.95), (h*.82, r), (h*.95, r*.72), (h*1.05, r*.2)], 7)
def shelf(p, n, r, m):
    """Bracket fungus: half dome growing out of a wall at p along n."""
    n = Vector(n); n.y = 0; n.normalize()
    with at(m=frame(Vector(p)-n*r*.18, (0, 1, 0), n)):
        k = 7; arc = lambda q, y: [Vector((q*sin((i/(k-1)-.5)*pi*1.06), y, q*cos((i/(k-1)-.5)*pi*1.06)*1.05)) for i in range(k)]
        a, b, c, d = arc(r*.45, -r*.2), arc(r*.97, -r*.02), arc(r, r*.09), arc(r*.6, r*.3)
        grid('Heartwood', [a, b], False); grid(m, [b, c], False)
        grid('FungusDeep' if m == 'RuneCyan' else 'GeodeDeep', [c, d], False)
        face('FungusDeep' if m == 'RuneCyan' else 'GeodeDeep', d); face('Heartwood', a[::-1])
def clip(polys, co, no, capm):
    """Cut a convex solid, keeping the side behind no. polys: [(mat, pts)]."""
    co, no = Vector(co), Vector(no).normalized(); keep = []; rim = []
    for m, p in polys:
        q = []
        for a, b in zip(p[-1:]+p[:-1], p):
            da, db = (a-co).dot(no), (b-co).dot(no)
            if (da > 0) != (db > 0): x = a.lerp(b, da/(da-db)); q.append(x); rim.append(x)
            if db <= 0: q.append(b)
        if len(q) > 2: keep.append((m, q))
    if rim:
        c = sum(rim, Vector())/len(rim); u = no.orthogonal().normalized(); w = no.cross(u)
        rim.sort(key=lambda p: math.atan2((p-c).dot(w), (p-c).dot(u)))
        cap = [p for i, p in enumerate(rim) if (p-rim[i-1]).length > 1e-5]
        keep.append((capm, cap))
    return keep
def solid(polys):
    c = sum((p for _, q in polys for p in q), Vector())/sum(len(q) for _, q in polys)
    for m, q in polys: out(m, q, c)

# ---------------------------------------------------------------- export
def bc(p): return Vector((p.x, -p.z, p.y))
def finish(name):
    for _, q, _ in faces:                                 # anything sunk below grade ends at grade
        for p in q: p.y = max(0, p.y)
    used = list(dict.fromkeys(m for m, _, _ in faces))
    me = bpy.data.meshes.new(name); v = []; f = []
    for _, q, _ in faces: f.append(tuple(range(len(v), len(v)+len(q)))); v.extend(bc(p) for p in q)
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
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    w = o.modifiers.new('Weighted', 'WEIGHTED_NORMAL'); w.keep_sharp = True
    faces.clear()
    return o
def export(name):
    o = finish(name); o.data.calc_loop_triangles(); tris = len(o.data.loop_triangles)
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

# ---------------------------------------------------------------- 1 obelisk
GLYPHS = [  # strokes on a 2 x 4 grid: half rune, half circuit trace
    [(0, 0, 0, 4), (0, 4, 2, 3), (2, 3, 0, 2)], [(1, 0, 1, 4), (1, 3, 2, 4), (1, 2, 0, 3), (0, 0, 2, 0)],
    [(0, 0, 0, 3), (0, 3, 2, 3), (2, 3, 2, 1)], [(0, 4, 2, 2), (2, 2, 0, 0), (0, 2, 1, 2)],
    [(0, 0, 2, 4), (0, 4, 2, 0)], [(1, 0, 1, 4), (0, 1, 1, 0), (2, 1, 1, 0), (0, 4, 2, 4)],
    [(0, 1, 1, 4), (1, 4, 2, 1), (0, 1, 2, 1), (1, 0, 1, 1)]]
def glyph(x, y, s, w=.011, m='RuneCyan'):
    for a, b, c, d in rng.choice(GLYPHS):
        p, q = Vector((x+(a-1)*s/4, y+b*s/4, .007)), Vector((x+(c-1)*s/4, y+d*s/4, .007))
        t = (q-p).normalized()*w; n = Vector((-t.y, t.x, 0)); p -= t*.8; q += t*.8
        face(m, [p-n, q-n, q+n, p+n])
def obelisk():
    y = 0
    for w, h, n in ((1.74, .24, 3), (1.32, .22, 2)):       # stepped plinth, individually settled stones
        s = w/n
        for i in range(n):
            for k in range(n):
                if n == 3 and i == k == 1: continue
                with at((i-(n-1)/2)*s, y, (k-(n-1)/2)*s, rng.uniform(-.03, .03), rng.uniform(-.012, .012)):
                    block('Cornice' if n == 2 else 'Cobble', s*.985, h+rng.uniform(-.018, .012), s*.985, .035, .014)
        y += h-.012
    with at(0, y, 0): block('Cornice', 1.08, .15, 1.08, .05, .01)
    y += .14
    hw = lambda v: .425-.045*(v-.6)
    chips = [((.42, 1.62, .40), .20), ((-.36, 2.30, .36), .17), ((.33, 2.95, -.33), .19), ((-.40, .95, -.38), .2), ((.30, 3.45, .32), .24)]
    def row(v, inset=0, slant=0, shift=(0, 0), twist=0):
        r = []
        for s in range(4):
            for t in (-.8, -.42, 0, .42, .8):
                a = hw(v)-inset; e = hw(v)-inset*.6
                p = Matrix.Rotation(s*pi/2+twist, 3, 'Y') @ Vector((t*e, 0, a))
                p.y = v+slant*(p.x*.9-p.z*.35)+(rng.uniform(-.07, .07) if slant else 0)
                if not inset:
                    for c, q in chips:
                        o = p-Vector(c)
                        if o.length < q: p = p.lerp(Vector((0, p.y, 0)), (q-o.length)*.85/hw(v)*.8)
                    p += Vector((noise.noise(p*3), 0, noise.noise(p*3+Vector((9, 9, 9)))))*.018
                p.x += shift[0]; p.z += shift[1]; r.append(p)
        return r
    A = [row(v) for v in (y, .84, 1.04)]; B = [row(v, .05) for v in (1.04, 1.31)]
    C = [row(v) for v in (1.31, 1.62, 1.95, 2.3, 2.56)]; D = [row(v, .045) for v in (2.56, 2.80)]
    E = [row(v) for v in (2.80, 2.98)]+[row(3.1, 0, .35)]
    F = [row(3.125, .05, .35, (.012, 0), .03), row(3.19, .05, .35, (.02, 0), .06)]
    G_ = [row(3.215, 0, .35, (.03, .01), .07), row(3.36, 0, .2, (.035, .01), .07), row(3.6, .02, .55, (.04, .01), .07)]
    for part, m in ((A, 'Porphyry'), (B, 'Onyx'), (C, 'Porphyry'), (D, 'Onyx'), (E, 'Porphyry'), (F, 'RuneCyan'), (G_, 'Porphyry')): grid(m, part)
    for a, b in ((A, B), (B, C), (C, D), (D, E), (E, F), (F, G_)): grid('Cornice', [a[-1], b[0]])
    top = G_[-1]; mid = sum(top, Vector())/20-Vector((0, .1, 0)); inner = [mid.lerp(p, .55)+Vector((0, rng.uniform(-.04, .05), 0)) for p in top]
    grid('Porphyry', [top, inner]); [face('Porphyry', [inner[i-1], inner[i], mid]) for i in range(20)]
    for s in range(4):
        with at(yaw=s*pi/2):
            for v, inset, h in ((1.175, .05, .27), (2.68, .045, .24)):        # recessed rune bands
                with at(0, v, hw(v)-inset, pitch=-.042):
                    for k in (-1, 0, 1): glyph(k*.17*hw(v)/.36, -.07, .145)
                    for e in (-1, 1): face('RuneCyan', [(-.29*hw(v)/.36, e*(h/2-.03)-.004, .007), (.29*hw(v)/.36, e*(h/2-.03)-.004, .007), (.29*hw(v)/.36, e*(h/2-.03)+.004, .007), (-.29*hw(v)/.36, e*(h/2-.03)+.004, .007)])
            if s % 2 == 0:                                                      # tall framed inscription, front and back
                with at(0, 1.42, hw(1.42)+.004, pitch=-.042):
                    face('Onyx', [(-.13, 0, .006), (.13, 0, .006), (.13, 1.02, .006), (-.13, 1.02, .006)])
                    for x in (-.15, .15):
                        with at(x, 0, .0): block('Cornice', .05, 1.02, .07, .012, .004)
                    for v in (-.05, 1.0):
                        with at(0, v, .0): block('Cornice', .37, .065, .085, .014, .004)
                    for k in range(4):
                        with at(z=.006): glyph(0, .07+k*.235, .185, .013)
    t = bvh()
    line(t, [(.37, 2.5, 0), (.36, 2.27, .06), (.36, 2.12, -.05), (.36, 1.9, .02), (.36, 1.7, -.1), (.36, 1.5, -.06)], .014, 'Onyx', (-1, 0, 0))
    line(t, [(.36, 2.12, -.05), (.36, 1.98, -.14), (.36, 1.86, -.2)], .010, 'Onyx', (-1, 0, 0))
    line(t, [(-.37, 1.4, .1), (-.36, 1.62, .02), (-.36, 1.8, .1), (-.36, 2.05, -.03), (-.36, 2.3, .04)], .013, 'RuneCyan', (1, 0, 0))
    line(t, [(.24, 2.54, .3), (.2, 2.42, .3), (.23, 2.28, .3), (.18, 2.2, .3)], .009, 'Onyx', (0, 0, -1))
    line(t, [(-.3, 1.0, .4), (-.2, .9, .4), (-.23, .78, .4), (-.12, .66, .4)], .011, 'Onyx', (0, 0, -1))
    # Capstone: one pyramidion, broken in three and held apart by the ward.
    b, h = .36, .62; y0 = 3.98
    lo = [Vector((x*b*.72, y0-.10, z*b*.72)) for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    md = [Vector((x*b, y0, z*b)) for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1))]; ap = Vector((0, y0+h, 0))
    P = [('Cornice', lo)]+[('Cornice', [lo[i-1], lo[i], md[i], md[i-1]]) for i in range(4)]+[('Porphyry', [md[i-1], md[i], ap]) for i in range(4)]
    n1, c1 = Vector((1, .55, .35)), Vector((.10, y0+.2, .04)); n2, c2 = Vector((-.8, 1, .5)), Vector((-.02, y0+.34, 0))
    def shard(polys, x=0, y=0, z=0, pitch=0, roll=0):
        pv = (0, y0+.2, 0)
        with at(*pv, .3), at(x, y, z, 0, pitch, roll), at(0, -pv[1], 0): solid(polys)
    shard(clip(clip(P, c1, n1, 'Porphyry'), c2, n2, 'Porphyry'))
    shard(clip(P, c1, -n1, 'Porphyry'), .075, .015, .03, .06, -.12)
    shard(clip(clip(P, c1, n1, 'Porphyry'), c2, -n2, 'Porphyry'), -.045, .0, .02, 0, .05)
    k = Vector((0, y0+.16, 0)); shard([('RuneCyan', [k+(p-k)*.72 for p in q]) for _, q in P])
    core = [Vector(p) for p in ((0, 3.59, 0), (0, 3.84, 0))]; eq = [p+Vector((.03, 3.72, 0)) for p in ring(0, .075, 4)]
    for i in range(4): out('RuneCyan', [eq[i-1], eq[i], core[0]+Vector((.03, 0, 0))], (.03, 3.72, 0)); out('RuneCyan', [eq[i-1], eq[i], core[1]+Vector((.03, 0, 0))], (.03, 3.72, 0))
    for x, v, z, s in ((.40, 3.72, .1, .11), (-.36, 3.86, .16, .09), (-.27, 3.66, -.25, .1), (.30, 3.98, -.28, .07), (.44, 4.12, .12, .06)):
        with at(x, v, z, rng.random()*3, .5, .4): rock('Porphyry', s, s*1.3, s, .3, 1, 0)
    for x, z, s in ((.60, .74, .24), (-.72, .60, .2), (.76, -.35, .2), (.38, .80, .13)):
        with at(x, .0 if s < .2 else .0, z, rng.random()*6): rock('Porphyry', s, s*.75, s, .25, 1)
    t = bvh()
    for x, z, r in ((-.70, .70, .26), (.12, .77, .2), (.76, .28, .22), (-.76, -.2, .24), (.55, -.74, .26), (-.55, .50, .17), (.56, .52, .16), (-.1, -.58, .2), (-.74, .2, .15)):
        drape(t, (x, 1.0, z), r, lift=.05, drop=.1)
    drape(t, (-1, .92, .1), .17, (1, 0, 0), .03, drop=.1)

# ---------------------------------------------------------------- 2 dock
def cattail(h, lean):
    for k in range(3):
        a = rng.uniform(0, tau); l = lean*rng.uniform(.5, 1.3); H = h*rng.uniform(.65, 1)
        p = [Vector((sin(a)*l*(t**2)+.03*sin(a), H*t, cos(a)*l*(t**2)+.03*cos(a))) for t in (0, .5, 1)]
        tube('Reed', p, [.014, .012, .003], 3, None)
        if k == 0: tube('Ringwood', [p[1].lerp(p[2], .45), p[1].lerp(p[2], .85)], .028, 5)
def dock():
    top = .82; X = (-1.82, 0, 1.78)
    for i, x in enumerate(X):                              # driven pilings, no two at one height
        for s in (-1, 1):
            H = {(0, 1): 1.24, (2, -1): 1.12, (1, -1): 1.0}.get((i, s), .90)
            if (i, s) == (2, 1): H = 1.3
            z = s*.93
            tube('Bark', [(x+rng.uniform(-.04, .04), 0, z*1.03), (x, top*.55, z), (x+rng.uniform(-.02, .02), H, z)], [.135, .118, .108], 9, 'top', .05)
        with at(x, top-.075, 0, pi/2): board(2.06, .13, .13)          # cross-bearer
        with at(x+.09, .42, 0, pi/2, 0, .28 if i % 2 else -.28): board(1.8, .10, .045)
    for z in (-.62, .62):
        with at(0, top-.03, z): board(4.0, .12, .12, .012)            # stringers
    n = 17; w = 4.2/n
    for i in range(n):                                     # deck, laid by hand
        x = -2.1+w*(i+.5)
        if i == 11: continue
        broken = i == 12
        L = 1.36 if broken else 2.16*rng.uniform(.955, 1.0)
        with at(x+rng.uniform(-.008, .008), top+.05+rng.uniform(-.012, .014), (-.40 if broken else rng.uniform(-.03, .03)), -pi/2+rng.uniform(-.03, .03), rng.uniform(-.045, .045), rng.uniform(-.012, .012)):
            board(L, w*rng.uniform(.86, .95), .055, rng.uniform(0, .015), broken)
    # Mooring post: rope lashing, a cleat and a line running to the next piling.
    helix('Rope', .125, .98, 1.17, 4.4, .021, 9, 4, 1.78, .93)
    helix('Rope', .125, .97, 1.08, 2.4, .02, 9, 4, -1.82, .93)
    tube('Rope', [(1.72+(-1.82-1.66)*t, 1.07-.30*4*t*(1-t), .96+.05*sin(pi*t)) for t in [k/10 for k in range(11)]], .021, 4)
    tube('Rope', [(1.88, 1.0, .98), (1.95, .82, 1.03), (1.93, .55, 1.06), (1.97, .3, 1.05)], [.021, .021, .021, .03], 4)
    # Lantern post on the far corner.
    tube('Bark', [(-1.82, .8, -.93), (-1.84, 1.35, -.93), (-1.79, 1.9, -.90)], [.075, .065, .05], 7, 'top', .06)
    tube('Walnut', [(-1.86, 1.74, -.92), (-1.55, 1.80, -.74), (-1.30, 1.78, -.58)], [.04, .036, .03], 5)
    tube('Walnut', [(-1.80, 1.42, -.91), (-1.52, 1.77, -.73)], .024, 4)
    tube('Wrought', [(-1.35, 1.79, -.61), (-1.35, 1.62, -.61)], .012, 4)
    with at(-1.35, 1.07, -.61, .3): lantern(1.0)
    # Cargo.
    with at(-.95, top+.055, -.52, .22):
        s = .50
        with at(y=.02): block('Walnut', s*.9, s*.9, s*.9, .01, 0, False)
        for f in range(4):
            with at(yaw=f*pi/2):
                for v in (.05, s-.05):
                    with at(0, v, s/2, pitch=pi/2): board(s, .085, .035, seg=1)
                with at(0, s/2, s/2-.005, 0, pi/2): 
                    with at(yaw=.78): board(s*1.08, .07, .028, seg=1)
                with at(s/2-.02, s/2, s/2-.02, 0, 0, pi/2): board(s, .075, .075, seg=1)
        for k in range(3):
            with at(0, s+.012, (k-1)*.165): board(s*1.0, .155, .03, seg=1)
    with at(-.38, top+.055, -.66, -.3):
        with at(y=0): block('Walnut', .3, .28, .3, .012, 0, False)
        for v in (.035, .245):
            for f in range(4):
                with at(yaw=f*pi/2):
                    with at(0, v, .155, pitch=pi/2): board(.33, .055, .022, seg=1)
    with at(.62, top+.06, -.5):                            # coiled line
        for k, (r, v) in enumerate(((.235, .03), (.215, .075), (.19, .118))): helix('Rope', r, v, v+.03, 1.02, .032, 13, 5)
        tube('Rope', [(.0, .14, .19), (.16, .15, .12), (.27, .10, .2), (.36, .025, .34), (.52, .02, .36)], .03, 5)
    for x, z in ((-1.82, .95), (1.80, .95), (0, -.95), (.02, .93), (1.78, -.93)):
        with at(x+.02, 0, z, rng.random()*6): rock('Moss', .46, .15, .38, .3, 1, .3)
    for x, z, h in ((-1.58, 1.0, .85), (1.5, 1.0, .75), (1.92, -.78, .95), (.22, -1.0, .8), (-2.0, .7, .7)):
        with at(x, 0, z): cattail(h, .13)
    t = bvh()
    for x, z, r in ((-1.55, .48, .27), (-.35, .82, .26), (1.35, -.72, .32), (1.88, .35, .24), (-1.2, .1, .15), (.2, .15, .14), (.30, -.88, .14)):
        drape(t, (x, 1.6, z), r, lift=.035, drop=.12, n=10)
    for x, z in ((1.78, .93), (0, -.93), (1.78, -.93)): drape(t, (x+.03, 2, z), .10, lift=.035, drop=.12)

# ---------------------------------------------------------------- 3 stump
def stump():
    cx = -.43; N, M = 36, 11; twist = .55
    def H(a): return 1.95+.30*sin(a-.4)+.13*sin(3*a+1)+.10*noise.noise(Vector((cos(a)*4, sin(a)*4, 5)))*2
    def R(a, y):
        flare = .54+.46*math.exp(-y*2.5)+.07*max(0, y-1.6)
        b = a+twist*y
        rib = abs(sin(b*4+.6*sin(b*2)))**.65
        root = .22*math.exp(-y*2.1)*(.5+.5*sin(b*5+.7))
        return (flare+root)*(.87+.17*rib)+.05*noise.noise(Vector((cos(a)*2, y*1.3, sin(a)*2)))
    # Doorway: an ellipse in (angle, height). Boundary vertices are pulled onto it.
    a0, y0, ra, rh = .28, .62, .52, .56
    def q(a, y): d = (a-a0+pi) % tau-pi; return d/ra, (y-y0)/rh
    ang = [k*tau/N for k in range(N)]
    par = [[(a, H(a)*(k/M)**1.12) for a in ang] for k in range(M+1)]
    gone = {(k, i) for k in range(M) for i in range(N)
            if sum(Vector(q(*par[a][b % N])).length_squared < 1 for a in (k, k+1) for b in (i, i+1)) >= 3}
    for k in range(M+1):
        for i in range(N):
            near = [((k+a), (i+b) % N) in gone for a in (-1, 0) for b in (-1, 0) if 0 <= k+a < M]
            if any(near) and not all(near) and k > 0:
                u, v = q(*par[k][i]); l = sqrt(u*u+v*v)
                par[k][i] = (a0+u/l*ra, max(.0, y0+v/l*rh))
    P = lambda a, y, f=1.: Vector((R(a, y)*f*sin(a), y, R(a, y)*f*cos(a)))
    O = [[P(*par[k][i]) for i in range(N)] for k in range(M+1)]
    I = [[P(par[k][i][0], par[k][i][1]*.985+.012, .70 if k < M else .78) for i in range(N)] for k in range(M+1)]
    with at(cx, 0, 0):
        V = lambda k, i: (i/N*4, par[k % (M+1)][i % N][1]/1.3)
        for k in range(M):
            for i in range(N):
                if (k, i) in gone: continue
                j = (i+1) % N; uv = [V(k, i), V(k, i+1), V(k+1, i+1), V(k+1, i)]
                uv = [(u, par[a][b][1]/1.3) for (u, _), (a, b) in zip(uv, ((k, i), (k, j), (k+1, j), (k+1, i)))]
                face('Bark', [O[k][i], O[k][j], O[k+1][j], O[k+1][i]], uv)
                face('Ringwood', [I[k][j], I[k][i], I[k+1][i], I[k+1][j]])
                for (dk, di), (p, r) in {(0, -1): ((k+1, i), (k, i)), (0, 1): ((k, j), (k+1, j)), (-1, 0): ((k, i), (k, j)), (1, 0): ((k+1, j), (k+1, i))}.items():
                    if (k+dk, (i+di) % N) in gone or k+dk == M:
                        a, b = p, r
                        face('Heartwood', [O[a[0]][a[1]], I[a[0]][a[1]], I[b[0]][b[1]], O[b[0]][b[1]]][::-1])
        face('Onyx', [(.62*sin(a), .035, .62*cos(a)) for a in ang[::3]])
        for a, l, r, lift in ((1.25, .55, .17, .10), (2.35, .42, .16, .12), (3.4, .4, .17, .10), (4.35, .26, .19, .11), (5.45, .42, .17, .11), (-.42, .52, .15, .10)):
            d = Vector((sin(a), 0, cos(a))); s = Vector((d.z, 0, -d.x)); b = R(a, .3)*.74
            l += .12; pts = [d*b+Vector((0, .30, 0)), d*(b+l*.38)+s*.03+Vector((0, .21, 0)), d*(b+l*.68)-s*.06+Vector((0, lift, 0)), d*(b+l)-s*.02+Vector((0, .03, 0))]
            tube('Bark', pts, [r, r*.85, r*.55, r*.18], 7, None, .06)
    # Fallen limb leaning out of the stump: the arch.
    arch = [(-.25, 1.30, -.02), (.12, 1.60, .02), (.52, 1.76, .06), (.90, 1.62, .05), (1.18, 1.22, .0), (1.32, .74, -.05), (1.38, .30, -.03), (1.42, 0, 0)]
    tube('Bark', arch, [.30, .27, .245, .235, .225, .22, .25, .33], 14, None, .035, .055)
    t = bvh()
    for x, z, r in ((.50, .05, .30), (.95, .03, .20), (.18, .06, .20)): drape(t, (x, 3, z), r, lift=.06, drop=.2, n=10)
    for p, r in (([(.52, 1.86, .05), (.64, 2.08, .10), (.82, 2.20, .08)], [.10, .07, .045]), ([(1.12, 1.35, .1), (1.30, 1.50, .27), (1.36, 1.68, .36)], [.08, .055, .035]),
                 ([(1.36, .3, .1), (1.40, .13, .38), (1.36, .03, .62)], [.15, .09, .02]), ([(1.40, .26, -.1), (1.50, .1, -.35), (1.40, .02, -.60)], [.14, .09, .02])):
        tube('Bark', p, r, 7, 'cut' if p[2][1] > .5 else None, .05)
    # Briar runner twisting up over the arch.
    b = []
    for k in range(25):
        t = k/24*(len(arch)-1.001); i = int(t); p = Vector(arch[i]).lerp(Vector(arch[i+1]), t-i); d = (Vector(arch[i+1])-Vector(arch[i])).normalized()
        s = d.cross(Vector((0, 0, 1))).normalized(); b.append(p+(s*cos(k*.8)+Vector((0, 0, 1))*sin(k*.8))*.262)
    tube('Ringwood', b, .026, 4)
    for k in range(1, 24, 3):
        d = (b[k]-b[k-1]).orthogonal().normalized(); tube('Ringwood', [b[k], b[k]+(d+Vector((0, .5, .4))).normalized()*.085], [.018, .002], 3, None)
    t = bvh()
    for x, y, z, r, dr in ((-1.22, 1.0, .40, .22, .2), (-1.15, 1.0, -.5, .24, .2), (1.42, .6, .34, .17, .16), (.20, .55, .42, .17, .16)):
        drape(t, (x, y, z), r, lift=.055, drop=dr, n=10)
    for a, y, r in ((-.75, 1.45, .24), (-1.4, .9, .26), (.62, 1.02, .19), (-.62, 1.62, .15), (2.6, 1.3, .3), (3.9, .8, .28)):
        d = Vector((sin(a), 0, cos(a))); drape(t, Vector((cx, y, 0))+d*2, r, -d, .05, 10, drop=.2)
    def grow(a, y, r, m):
        d = Vector((sin(a), 0, cos(a))); h = t.ray_cast(Vector((cx, y, 0))+d*2, -d)
        if h[0]: shelf(h[0], d, r, m)
    for a, y, r, m in ((-.38, 1.42, .19, 'RuneCyan'), (-.22, 1.22, .14, 'RuneCyan'), (-.50, 1.18, .12, 'RuneCyan'), (-.30, 1.64, .11, 'RuneCyan'),
                       (-1.05, .98, .17, 'Geode'), (-.90, .78, .13, 'Geode'), (-1.22, 1.16, .11, 'Geode'), (.72, 1.66, .13, 'Geode'), (.88, 1.50, .09, 'Geode'),
                       (2.9, 1.2, .18, 'RuneCyan'), (3.1, .95, .13, 'RuneCyan'), (4.4, 1.35, .15, 'Geode')): grow(a, y, r, m)
    for x, y, r, m in ((1.20, .92, .13, 'RuneCyan'), (1.25, .72, .10, 'RuneCyan'), (.98, 1.32, .10, 'Geode')):
        h = t.ray_cast(Vector((x, y, 2)), Vector((0, 0, -1)))
        if h[0]: shelf(h[0], (.15, 0, 1), r, m)
    for x, z, h, r, m in ((-.42, .30, .30, .11, 'Geode'), (-.27, .36, .19, .08, 'RuneCyan'), (-.56, .38, .16, .07, 'RuneCyan'), (1.12, .30, .22, .09, 'RuneCyan'), (1.02, .40, .13, .06, 'Geode'), (.42, .74, .17, .08, 'Geode'), (.32, .84, .11, .055, 'Geode')):
        with at(x, .03, z): mushroom(h, r, m, rng.uniform(-.15, .15))

# ---------------------------------------------------------------- 4 bridge
def bridge():
    deck = lambda x: .13+.80*cos(pi*x/5.0)**1.15 if abs(x) < 2.499 else .13
    a, b, th = 1.36, .66, .20; W = 1.02
    ext = lambda x: (b+th)*sqrt(max(0, 1-(x/(a+th))**2))
    xs = sorted({round(-2.5+k*5/20, 4) for k in range(21)} | {-a-th, a+th, -2.5, 2.5})
    for s in (-1, 1):                                     # spandrel walls
        for p, q in zip(xs, xs[1:]):
            f = [(p, ext(p), s*W), (q, ext(q), s*W), (q, deck(q), s*W), (p, deck(p), s*W)]
            out('Ashlar', f, (0, .3, 0))
    n = 12; arcp = lambda k, e: (cos(pi-pi*k/n)*(a+e), sin(pi*k/n)*(b+e))
    for k in range(n):                                    # barrel vault
        (x, y), (u, v) = arcp(k, .012), arcp(k+1, .012)
        for z0, z1 in ((-W, 0), (0, W)): face('Cobble', [(x, y, z0), (u, v, z0), (u, v, z1), (x, y, z1)][::-1])
    n = 13
    for s in (-1, 1):                                     # voussoirs, keystone proud
        for k in range(n):
            t0, t1 = pi*k/n+.012, pi*(k+1)/n-.012; key = k == n//2
            e = th+(.07 if key else rng.uniform(-.015, .02)); d0, d1 = W-.10, W+(.115 if key else .055+rng.uniform(-.012, .012))
            q = lambda t, r: Vector((-cos(t)*(a+r), max(0, sin(t)*(b+r)), 0)); g = .022
            base = [q(t0, 0), q(t1, 0), q(t1, e), q(t0, e)]; c = sum(base, Vector())/4
            lo, hi = [p+Vector((0, 0, s*d0)) for p in base], [p+Vector((0, 0, s*(d1-g))) for p in base]
            fr = [p+(c-p).normalized()*g*1.4+Vector((0, 0, s*d1)) for p in base]; o = c+Vector((0, 0, s*(d0+d1)/2))
            r = CELLS['Cornice'][rng.randrange(8)]; C = [(r[0], r[3]), (r[1], r[3]), (r[1], r[2]), (r[0], r[2])]; C = [(u/100, 1-v/100) for u, v in C]
            M = [((u*.8+(r[0]+r[1])/200*.2), (v*.8+(1-(r[2]+r[3])/200)*.2)) for u, v in C]
            out('Cornice', fr, o, M)
            for i in range(4):
                j = (i+1) % 4
                out('Cornice', [hi[i], hi[j], fr[j], fr[i]], o, [C[i], C[j], M[j], M[i]]); out('Cornice', [lo[i], lo[j], hi[j], hi[i]], o, [M[i], M[j], C[j], C[i]])
    m = 24                                                # walking surface, worn hollow along the middle
    pt = lambda i, k: Vector((-2.5+5*i/m, deck(-2.5+5*i/m)+(.018*noise.noise(Vector((i*.9, k*1.7, 2)))-.022*(1-(k/2.5-1)**2) if 0 < k < 5 else 0), -W+2*W*k/5))
    for i in range(m):
        for k in range(5): p = [pt(i, k), pt(i, k+1), pt(i+1, k+1), pt(i+1, k)]; face('Cobble', p, [(q.x/1.5, -q.z/1.5) for q in p])
    for s in (-1, 1): face('Ashlar', [(s*2.5, 0, -W), (s*2.5, 0, W), (s*2.5, .13, W), (s*2.5, .13, -W)][::-s])
    N = 9; w = 4.36/N
    for s in (-1, 1):                                     # parapet course and pointed merlons
        for k in range(N):
            x = -2.18+w*(k+.5); sl = math.atan((deck(x+.1)-deck(x-.1))/.2)
            with at(x, deck(x)-.07, s*(W+.02), 0, 0, sl):
                with at(roll=rng.uniform(-.02, .02), yaw=rng.uniform(-.03, .03)): block('Ashlar', w*1.0/cos(sl)*.985, .27, .25, .026, .01)
                if k % 2 == 0 and not (s == 1 and k == 6):
                    with at(0, .19, 0, rng.uniform(-.04, .04), 0, -sl*.35):
                        lw, ld = .32, .205; pr = [(-lw/2, 0), (lw/2, 0), (lw/2, .19), (0, .33), (-lw/2, .19)]
                        A, B = [Vector((x, y, -ld/2)) for x, y in pr], [Vector((x, y, ld/2)) for x, y in pr]; o = (0, .1, 0)
                        g = [Vector((x*.82, .1+(y-.1)*.86, z*1.13)) for z in (-ld/2, ld/2) for x, y in pr]
                        out('Cornice', g[:5], o); out('Cornice', g[5:], o)
                        for i in range(5):
                            j = (i+1) % 5; out('Cornice', [A[i], A[j], B[j], B[i]], o); out('Cornice', [A[i], A[j], g[j], g[i]], o); out('Cornice', [B[i], B[j], g[5+j], g[5+i]], o)
    for x in (-2.29, 2.29):                               # end posts; the +Z pair carries the lanterns
        for s in (-1, 1):
            with at(x, 0, s*1.0, rng.uniform(-.03, .03)):
                block('Cobble', .42, .20, .40, .03, .01, False)
                with at(y=.19): block('Ashlar', .33, .56 if s > 0 else .48, .33, .035, .008)
                with at(y=.74 if s > 0 else .66): block('Cornice', .41, .10, .39, .03, .006)
                if s > 0:
                    with at(y=.835): block('Cornice', .29, .06, .29, .02, .004)
                    with at(y=.885, yaw=pi/6): lantern(1.23)
                else:
                    r = [Vector((a*.16, .755, b*.16)) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
                    for i in range(4): out('Cornice', [r[i-1], r[i], (0, 1.0, 0)], (0, .8, 0))
    for x, z, q in ((-1.72, 1.10, .30), (1.66, 1.12, .26), (1.95, 1.12, .2), (-1.62, -1.10, .28), (1.75, -1.10, .3), (-2.0, 1.13, .17)):
        with at(x, 0, z, rng.random()*6): rock('Cobble', q, q*.7, q*.8, .25, 1)
    t = bvh()
    for x, z, r in ((-1.75, 1.02, .22), (-.2, 1.04, .25), (.95, 1.05, .24), (1.35, -1.0, .26), (-.9, -1.02, .25), (.4, -1.0, .2), (-1.3, -.55, .28), (.6, .45, .24), (1.9, .35, .28), (-2.1, .3, .24), (-.45, -.2, .15)):
        drape(t, (x, 1.75, z), r, lift=.04, drop=.15, n=10)
    for x, y, r, s in ((-1.75, .28, .22, 1), (.62, .80, .15, 1), (1.85, .22, .2, 1), (-1.9, .25, .2, -1), (1.6, .3, .24, -1), (0, .9, .2, -1)):
        drape(t, (x, y, s*2), r, (0, 0, -s), .035, 9, drop=.14)

# ---------------------------------------------------------------- 5 campfire
def campfire():
    fx, fz = -.40, .16
    with at(fx, 0, fz):
        lathe('Char', [(0, .52), (.035, .47), (.06, .2)], 14, wob=.05)
        n = 11
        for k in range(n):
            a = k*tau/n+.1; s = rng.uniform(.84, 1.12)
            with at(sin(a)*.53, 0, cos(a)*.53, a+rng.uniform(-.2, .2)): rock('Cobble' if k % 3 else 'Porphyry', .31*s, .23*s, .24, .2, 1, .22)
        for k in range(20):                               # ember bed
            a, r = rng.uniform(0, tau), .34*sqrt(rng.random())
            with at(sin(a)*r, .035, cos(a)*r, a): rock('EmberGlow' if k % 4 else 'Char', .13, .09, .11, .35, 1, .1) if k < 11 else lathe('EmberGlow', [(0, .05), (.05, .03)], 4)
        for k, a in enumerate((.35, 1.55, 2.75, 3.95, 5.2)):   # charred logs, embers at the hot ends
            d = Vector((sin(a), 0, cos(a))); s = Vector((d.z, 0, -d.x))*.05
            p, m, q = d*.44+s+Vector((0, .13, 0)), d*.18+s+Vector((0, .21, 0)), d*-.05+s+Vector((0, .29+.015*k, 0))
            tube('Bark', [p, m], [.062, .058], 7, 'cut', .08); tube('Char', [m, m.lerp(q, .75)], [.060, .05], 7, None, .12); tube('EmberGlow', [m.lerp(q, .74), q], [.048, .028], 6)
        for x, z, h, r in ((0, .02, .40, .085), (.10, .06, .30, .06), (-.10, .05, .33, .065), (.02, -.10, .30, .06)):   # low flames
            y = .19; prev = None; tw = rng.random()
            with at(x, y, z):
                for m, f in (('Flame', 1), ('AmberPane', .62)):
                    if m == 'AmberPane' and h < .31: continue
                    rows = [[p+Vector((.05*sin(t*5+tw*6)*t, 0, .03*t))+(Vector((0, 0, .055)) if m == 'AmberPane' else Vector()) for p in ring(t*h*f, r*f*w, 5, t*.8)] for t, w in ((0, .7), (.28, 1), (.62, .55), (1, .04))]
                    grid(m, rows)
        apex = Vector((0, 1.50, 0))                       # wrought tripod
        for a in (1.0, 1.0+tau/3, 1.0+2*tau/3):
            d = Vector((sin(a), 0, cos(a))); f = d*.70
            tube('Wrought', [f+Vector((0, .02, 0)), f.lerp(apex, .5)+d*.012, apex-d*.045+Vector((0, .09, 0))], [.021, .019, .016], 5)
            tube('Wrought', [f+d*.05+Vector((0, .012, 0)), f-d*.04+Vector((0, .03, 0))], [.034, .026], 5)
        helix('Wrought', .038, 1.47, 1.53, 2, .012, 7, 3)
        for k in range(5):                                # chain
            with at(0, 1.46-.065*k, 0, k*pi/2): tube('Wrought', [(.020*sin(j*tau/6), -.03+.042*cos(j*tau/6), 0) for j in range(7)], .0075, 3, None)
        with at(0, .60, 0):                               # hammered stewpot
            prof = [(0, .09), (.03, .19), (.11, .262), (.21, .275), (.30, .235), (.345, .218), (.36, .262), (.385, .262)]
            lathe('Wrought', prof, 14, wob=.02, cap=(True, False))
            rows = [ring(y, r, 14) for y, r in ((.385, .262), (.385, .225), (.325, .205))]; grid('Wrought', rows); face('Broth', rows[-1])
            for x, z, r in ((.07, .05, .035), (-.08, .02, .045), (.0, -.09, .03)):
                with at(x, .318, z): rock('Reed' if x else 'Wine', r*2, r*1.2, r*2, .2, 1)
            tube('Orichalcum', [(.268*sin(k*tau/14), .222, .268*cos(k*tau/14)) for k in range(15)], .011, 4, None)
            tube('Wrought', [(.262*cos(t*pi), .36+.21*sin(t*pi), 0) for t in [k/8 for k in range(9)]], .012, 4)
            for a in (.55, 2.64, 4.74): tube('Wrought', [(.17*sin(a), .04, .17*cos(a)), (.21*sin(a), -.05, .21*cos(a))], [.026, .016], 4)
            tube('Heartwood', [(.10, .30, .05), (.24, .47, .10), (.33, .60, .13)], [.014, .013, .017], 5)
    with at(.60, 0, -.56, -.62):                          # split-log bench
        L = 1.30; n = 7; rows = []
        for i in range(5):
            x = -L/2+L*i/4
            rows.append([Vector((x, .40-.19*sin(k/(n-1)*pi)*(1+rng.uniform(-.06, .06))+rng.uniform(-.006, .006), -.18*cos(k/(n-1)*pi))) for k in range(n)])
        for a, b in zip(rows, rows[1:]):
            for k in range(n-1): out('Bark', [a[k], a[k+1], b[k+1], b[k]], ((a[0].x+b[0].x)/2, .40, 0), [(k/6*.6, a[k].x/1.3), ((k+1)/6*.6, a[k].x/1.3), ((k+1)/6*.6, b[k].x/1.3), (k/6*.6, b[k].x/1.3)])
        for z0, z1 in ((-.18, -.004), (.004, .18)):
            with at(0, .425, (z0+z1)/2): board(L*rng.uniform(.98, 1.01), z1-z0, .035, seg=3)
        for r, s in ((rows[0], -1), (rows[-1], 1)):
            c = Vector((r[0].x, .36, 0)); out('Heartwood', [p.lerp(c, .12)+Vector((s*.006, 0, 0)) for p in r], (0, .35, 0)); out('Bark', r, (0, .35, 0))
        for x in (-.42, .42):
            tube('Bark', [(x, .125, -.21), (x, .125, .21)], [.135, .13], 10, 'cut', .04)
    # Expedition pack, leaning on the bench end, with bedroll and canteen.
    with at(.99, .02, .10, -.35, -.20, .04):
        v, f = ICO[2]
        def bag(w, h, d, m, sq=.62):
            P = [Vector([math.copysign(abs(c)**sq, c)*s/2 for c, s in zip(p, (w, h, d))]) for p in v]
            P = [Vector((p.x*(1-.18*(p.y/h)), p.y, p.z*(1-.22*(p.y/h)))) for p in P]
            for t in f: face(m, [P[i] for i in t])
        with at(0, .24, 0): bag(.42, .50, .30, 'Leather')
        with at(0, .13, .15): bag(.27, .21, .12, 'Ringwood')
        flap = [[Vector((x*(1+.04*k), y, z)) for x in (-.18, -.09, 0, .09, .18)] for k, (y, z) in enumerate(((.455, -.08), (.50, .02), (.46, .125), (.36, .172), (.285, .178)))]
        for r in flap: r[0].y -= .02; r[4].y -= .02; r[0].z -= .018; r[4].z -= .018
        flap[-1][2].y -= .03; grid('Wine', flap, False)
        for x in (-.09, .09):
            tube('Heartwood', [(x, .47, .115), (x, .34, .186), (x, .20, .215), (x, .10, .218)], .013, 4)
            with at(x, .225, .215): block('Orichalcum', .045, .045, .018, .006, 0, False)
        tube('Ultramarine', [(-.26, .545, -.01), (0, .55, -.01), (.26, .545, -.01)], .083, 9, 'cut', .03)
        for x in (-.14, .14): tube('Heartwood', [(x, .545+.09*cos(k*tau/8), -.01+.09*sin(k*tau/8)) for k in range(9)], .012, 3, None)
    with at(.70, .115, .38, -.25, -.16):
        rows = [[Vector((p.x, p.z, z)) for p in ring(0, r, 11)] for z, r in ((-.055, .06), (-.045, .105), (0, .12), (.045, .105), (.055, .06))]
        for a, b in zip(rows, rows[1:]):
            for k in range(11): out('Reed', [a[k-1], a[k], b[k], b[k-1]], (0, 0, 0))
        out('Orichalcum', rows[-1], (0, 0, 0)); out('Reed', rows[0], (0, 0, 0))
        tube('Wrought', [(0, .11, 0), (0, .15, 0)], .024, 6); tube('Heartwood', [(0, .145, 0), (0, .18, 0)], .03, 6)
        tube('Leather', [(-.115, .02, 0), (-.09, .13, -.03), (.03, .215, -.05), (.12, .12, -.03), (.115, .02, 0)], .011, 4)
    t = bvh()
    for x, z, r in ((fx-.5, fz+.2, .13), (fx+.15, fz+.55, .12), (fx+.42, fz-.32, .12), (fx-.25, fz-.5, .14)): drape(t, (x, .5, z), r, lift=.03, drop=.09, n=8)
    drape(t, (.98, .8, -.82), .15, lift=.03, drop=.16)
    for x, z, w in ((-1.0, -.36, .34), (.22, .86, .28), (1.02, .52, .26)):
        with at(x, 0, z, rng.random()*6): rock('Moss', w, .10, w*.8, .3, 1, .3)
    with at(-1.02, .05, -.36): mushroom(.17, .07, 'RuneCyan'); 
    with at(-.93, .03, -.30): mushroom(.11, .05, 'RuneCyan', .2)

# ---------------------------------------------------------------- 6 pillar
def flute(a, n=12):
    """Fluted section: narrow fillets between scooped channels."""
    t = (a*n/tau) % 1; return 0 if t < .12 or t > .88 else sin((t-.12)/.76*pi)**.7
def fluted(r, rows, y_of, seg=60, chips=()):
    out_ = []
    for k in range(rows):
        row = []
        for i in range(seg):
            j = i/5; a = (int(j)+(0.0, .16, .36, .64, .84)[i % 5]+.08)*tau/12
            y = y_of(a, k/(rows-1)); q = r(k/(rows-1))*(1-.16*flute(a))
            p = Vector((q*sin(a), y, q*cos(a)))
            for c, s in chips:
                l = (p-Vector(c)).length
                if l < s: p = Vector((p.x*(1-(s-l)*.9), p.y, p.z*(1-(s-l)*.9)))
            row.append(p)
        out_.append(row)
    return out_
def rubble_cap(row, dip, up=1):
    c = sum(row, Vector())/len(row); a = row; rings = []
    for f, s in ((.72, .5), (.38, .9)):
        rings.append([c.lerp(p, f)+Vector((0, up*(-dip*s+rng.uniform(-.055, .055)), 0)) for p in row[::3]])
    n = len(row); b = rings[0]; o = lambda p: face('Porphyry', p if up > 0 else p[::-1])
    for i in range(len(b)):
        j = (i+1) % len(b); o([a[3*i], a[3*i+1], b[i]]); o([a[3*i+1], a[3*i+2], b[i]]); o([a[3*i+2], a[(3*i+3) % n], b[j], b[i]])
        o([b[i], b[j], rings[1][j], rings[1][i]]); o([rings[1][i], rings[1][j], c+Vector((0, -up*dip, 0))])
def pillar():
    cx = -.62
    with at(cx, 0, 0):
        y = 0
        for w, h in ((1.52, .23), (1.22, .20)):
            for i in (-.5, .5):
                for k in (-.5, .5):
                    with at(i*w/2, y, k*w/2, rng.uniform(-.025, .025), rng.uniform(-.01, .01)): block('Cobble' if w > 1.4 else 'Cornice', w/2*.99, h+rng.uniform(-.014, .01), w/2*.99, .04, .014)
            y += h-.01
        lathe('Cornice', [(y-.02, .56), (y+.09, .56), (y+.13, .52), (y+.17, .535), (y+.23, .52), (y+.27, .45), (y+.33, .465), (y+.36, .43)], 16, pi/16, cap=(False, True))
        y += .34
        top = lambda a: 3.16+.46*sin(a-2.1)+.13*sin(2*a+.4)+.10*sin(5*a)+.07*sin(9*a+1)
        gash = ((.30, 1.92, .42), .34)
        J = 1.62                                          # drum joint
        low = fluted(lambda t: .425-.012*t, 4, lambda a, t: y+(J-y)*t, chips=[((-.2, J, .42), .2), ((.42, .95, -.1), .16)])
        grid('Dressed', low)
        neck = [[Vector((p.x*.93, p.y+d, p.z*.93)) for p in low[-1]] for d in (0, .035)]
        grid('Onyx', [low[-1], neck[0], neck[1]])
        up = fluted(lambda t: .412-.022*t, 6, lambda a, t: J+.035+(top(a)-J-.035)*t, chips=[gash, ((-.42, 2.5, .15), .2), ((.1, 2.6, -.42), .22)])
        up = [[Matrix.Rotation(.07, 3, 'Y') @ p+Vector((.014, 0, .008)) for p in r] for r in up]
        grid('Onyx', [neck[1], up[0]]); grid('Dressed', up); rubble_cap(up[-1], .10)
        # Amethyst breaking out of the crown and out of the gash in the flank.
        cluster([(.05, 2.92, .06, .80, .10, .15, 1, .22), (-.12, 2.90, .12, .56, .078, -.45, 1, .35), (.20, 2.84, .08, .58, .08, .62, 1, .3), (.10, 2.82, .22, .46, .066, .25, 1, .85), (-.02, 2.98, -.12, .52, .07, -.15, 1, -.35), (-.12, 2.84, .24, .32, .05, -.5, .8, .9)])
        cluster([(.20, 1.84, .28, .52, .078, .5, .75, .75), (.27, 1.86, .20, .42, .062, 1, .75, .35), (.10, 1.86, .31, .40, .06, .0, .7, 1), (.22, 1.74, .27, .34, .055, .7, .15, .9), (.18, 2.00, .27, .36, .05, .35, 1.2, .5)])
        t = bvh()
        line(t, [(.18, 1.72, .5), (.10, 1.5, .5), (.16, 1.32, .5), (.06, 1.12, .5), (.09, .95, .5)], .013, 'Onyx', (0, 0, -1), .012)
        line(t, [(.18, 2.12, .5), (.10, 2.3, .5), (.13, 2.46, .5), (.03, 2.62, .5)], .013, 'Geode', (0, 0, -1), .012)
        line(t, [(-.5, 2.4, .1), (-.5, 2.15, .02), (-.5, 1.95, .1), (-.5, 1.75, .0)], .012, 'Onyx', (1, 0, 0), .012)
    # The fallen drum: one clean bed, one shattered end.
    with at(.80, .40, .20, .42, 0, -pi/2):
        brk = lambda a: .40+.11*sin(a*2+1)+.07*sin(5*a)+.05*sin(9*a)
        d = fluted(lambda t: .405, 4, lambda a, t: -.42+(brk(a)+.42)*t, chips=[((.3, .3, .3), .24)])
        grid('Dressed', d); rubble_cap(d[-1], .08)
        c = [Vector((p.x*.9, p.y-.02, p.z*.9)) for p in d[0]]; grid('Dressed', [c, d[0]]); face('Porphyry', c[::-1])
        cluster([(.05, .28, .0, .36, .062, -.2, 1, .2), (-.12, .28, .08, .27, .05, -.6, 1, .4), (.1, .28, .14, .26, .046, .1, 1, .7)])
    cluster([(.24, 0, .60, .46, .072, .12, 1, .15), (.13, 0, .66, .30, .056, -.5, 1, .4), (.35, 0, .68, .28, .054, .6, 1, .5)])
    for x, z, s in ((.28, -.42, .34), (.55, -.62, .24), (.02, .78, .22), (.62, .80, .19), (1.22, -.38, .2), (-1.2, .82, .16), (.30, .78, .13)):
        with at(x, 0, z, rng.random()*6, 0, 0): rock('Porphyry' if s > .2 else 'Cornice', s, s*.72, s*.85, .28, 1)
    t = bvh()
    for x, z, r, y in ((cx-.66, .62, .24, 1), (cx+.56, .68, .20, 1), (cx-.66, -.5, .24, 1), (cx+.55, -.66, .24, 1), (cx-.1, .69, .18, 1), (cx-.5, .52, .16, 1), (.72, .20, .28, 2), (.98, .10, .17, 2), (cx-.25, -.12, .18, 5), (cx+.22, -.1, .16, 5)):
        drape(t, (x, y, z), r, lift=.05, drop=.2 if y > 1 else .1, n=10)
    for a, y, r in ((.95, 1.72, .15), (.25, 1.72, .16), (-1.0, .98, .2), (-.6, 2.5, .17), (2.8, 1.2, .26), (4, 2.2, .24)):
        d = Vector((sin(a), 0, cos(a))); drape(t, Vector((cx, y, 0))+d*2, r, -d, .04, 9, drop=.2)

ASSETS = {'ruin_stone_obelisk_v4': obelisk, 'fen_wooden_dock_v4': dock, 'briar_gnarled_stump_v4': stump,
          'moor_stone_bridge_v4': bridge, 'wild_campfire_ring_v4': campfire, 'ruin_broken_pillar_v4': pillar}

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
    'ruin_stone_obelisk_v4': (-4.75, -5.4, .42, 'STONE OBELISK', -3.85), 'briar_gnarled_stump_v4': (.05, -5.2, 0, 'GNARLED STUMP', -3.55),
    'ruin_broken_pillar_v4': (4.95, -5.4, -.05, 'BROKEN PILLAR', -3.85), 'fen_wooden_dock_v4': (-4.55, 1.5, .26, 'WOODEN DOCK', 3.65),
    'wild_campfire_ring_v4': (-.10, 1.7, 0, 'CAMPFIRE RING', 3.65), 'moor_stone_bridge_v4': (4.55, 1.5, -.24, 'STONE BRIDGE', 3.65)}
def proof():
    sc = studio(1600, 900); backdrop()
    ink = plain('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, x, tz, ink)
    lights(0, -1, 10)
    lamp('POINT', (-.50, .75, 2.15), None, 45, (1, .45, .14), .25)
    camera(sc, (0, 8.4, 19.0), (0, .95, -1.2), 41)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
def closeups(folder, names):
    for s in names:
        for tag, a in (('a', .5), ('b', pi+.6)):
            sc = studio(900, 800); backdrop(); place(s)
            big = {'ruin_stone_obelisk_v4': (4.6, 2.3), 'ruin_broken_pillar_v4': (4.0, 1.8), 'moor_stone_bridge_v4': (4.6, .7), 'fen_wooden_dock_v4': (4.1, .8), 'briar_gnarled_stump_v4': (3.4, 1.1)}.get(s, (2.5, .7))
            r, y = big; lights(0, 0, 5); camera(sc, (sin(a)*r*1.9, y+r*.75, cos(a)*r*1.9), (0, y, 0), 50)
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
    print('WILDERNESS DONE')
