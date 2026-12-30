"""Phase 7 asset pack, sheet 27: Moonfall crypts, lantern tombs and haunted moor props.

  blender --background --factory-startup --python build_crypt_gothic_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR] [backfaces]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
Mesh core follows build_wilderness_pack.py; shared material names keep that pack's values.
closeups + backfaces paints every inward-facing polygon red, to catch winding mistakes.
"""
import bpy, bmesh, sys, random, math, traceback
import numpy as np
from math import sin, cos, pi, tau, sqrt, atan2, acos
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent/'province/assets/textures'
OUT = LAB/'assets/models_v4_pack/crypt_gothic'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_27_crypt_gothic.png'
BUDGET = (600, 4500)

# name: texture, tint, metallic, roughness, emission, metres per texture tile, smoothing angle
MATS = {
    'Ashlar':    ('castle_brick', 'ffffff', 0, .78, 0, 1.6, 50),
    'Porphyry':  ('amethyst_stone', 'ffffff', 0, .86, 0, 1.3, 50),
    'Fishscale': ('slate_roof', 'ffffff', .08, .51, 0, 1.6, 40),
    'Walnut':    ('plank_wood', 'ffffff', 0, .67, 0, 1.8, 40),
    'Mud':       ('bog_mud', 'ffffff', 0, .9, 0, 1.4, 70),
    'Moss':      ('@moss', 'ffffff', 0, .95, 0, .8, 85),
    'Dressed':   ('@dressed', 'ffffff', 0, .7, 0, 1.0, 48),
    'Bronze':    ('@bronze', 'ffffff', .6, .46, 0, .9, 50),
    'Wrought':   (None, '281839', .7, .39, 0, 1, 40),
    'Orichalcum':(None, 'ffb335', .68, .33, .22, 1, 40),
    'Onyx':      (None, '19132c', .15, .64, 0, 1, 40),
    'Rope':      (None, '8f6a3e', 0, .95, 0, 1, 40),
    'Ivory':     (None, 'eadcbc', 0, .55, 0, 1, 60),
    'Alabaster': (None, 'c9bce6', 0, .5, 0, 1, 70),
    'Stalk':     (None, 'a8d8e4', 0, .7, .25, 1, 70),
    'Ivy':       (None, '1c4a3a', 0, .72, 0, 1, 20),
    'IvyLit':    (None, '2f6b48', 0, .72, 0, 1, 20),
    'Vine':      (None, '3a2738', 0, .9, 0, 1, 60),
    'WaxGlow':   (None, 'ffa040', 0, .5, .9, 1, 60),
    'SoulGlass': (None, '3fd6cf', 0, .12, .12, 1, 20),
    # Painted gradients that drive both colour and emission.
    'AmberFlame':('@flame', 'ffffff', 0, .5, 2.2, 1, 80),
    'SoulFlame': ('@soul', 'ffffff', 0, .5, 2.0, 1, 80),
    'GhostFlame':('@ghost', 'ffffff', 0, .5, 1.6, 1, 80),
    'Haunt':     ('@haunt', 'ffffff', 0, .8, 1.0, 1, 30),
    'Aura':      ('@aura', 'ffffff', 0, .5, 2.0, 1, 60),
    'TombCap':   ('@cap', 'ffffff', 0, .45, 1.15, 1, 75),
}
RAMPS = {   # bottom of the image to the top
    '@flame': [(0, 'e03c04'), (.16, 'ff8a18'), (.34, 'ffd060'), (.55, 'ffb02c'), (.8, 'ff7a10'), (1, 'f04a04')],
    '@soul':  [(0, '0a50b8'), (.16, '18b4e0'), (.34, 'b8fff0'), (.55, '3cecd8'), (.8, '10b8b0'), (1, '067e90')],
    '@ghost': [(0, '4a18a8'), (.3, 'e0b0ff'), (.6, 'a050ff'), (1, '5a1cc0')],
    '@aura':  [(0, 'ffc850'), (.3, 'ffe6a0'), (.55, '80f4f0'), (1, '18b8f0')],
    '@cap':   [(0, '2a9cc0'), (.45, '62d8ec'), (.8, 'b8f8ff'), (1, 'd8fcff')],
}
rng = random.Random(2727)
faces = []
XF = [Matrix.Identity(4)]

# ---------------------------------------------------------------- materials
def hexa(c): return np.array([v/255 for v in bytes.fromhex(c)], 'f')
def pixels(tex):
    im = bpy.data.images.load(str(TEX/f'p_{tex}.png'), check_existing=True)
    return np.array(im.pixels[:], dtype='f').reshape(im.size[1], im.size[0], 4)
def bake(name, px, data=False):
    im = bpy.data.images.new(name, width=px.shape[1], height=px.shape[0], alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(px.astype('f').ravel()); im.pack()
    return im
def cloud(n, soft, seed, sx=1.):
    """Tiling noise, 0..1. sx < 1 stretches it into vertical streaks."""
    g = np.random.default_rng(seed).normal(size=(n, n)); fy, fx = np.meshgrid(np.fft.fftfreq(n)*n, np.fft.fftfreq(n)*n, indexing='ij')
    v = np.real(np.fft.ifft2(np.fft.fft2(g)*np.exp(-((fx*sx)**2+fy**2)/(2*soft**2))))
    lo, hi = np.percentile(v, (2, 98)); return np.clip((v-lo)/(hi-lo), 0, 1).astype('f')
def glow(tex):
    im = bpy.data.images.get(tex)
    if im: return im
    px = np.ones((64, 64, 4), 'f')
    if tex == '@haunt':
        y, x = np.mgrid[0:64, 0:64]/63.; t = np.clip(np.hypot(x-.5, (y-.42)*.9)/.5, 0, 1)
        ramp = [(0, 'a050f4'), (.35, '6a26c8'), (.7, '30106c'), (1, '0e0624')]
    else: t = np.repeat(np.linspace(0, 1, 64)[:, None], 64, 1); ramp = RAMPS[tex]
    for k in range(3): px[:, :, k] = np.interp(t, [r[0] for r in ramp], [hexa(r[1])[k] for r in ramp])
    return bake(tex, px)
def maps(tex):
    """Albedo plus the relief map derived from it, as v3 does. Relief is halved to 256 px."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    if tex == '@bronze':   # warm bronze browned by age, verdigris running down in streaks
        a, b = cloud(256, 9, 3)[:, :, None], np.clip(cloud(256, 16, 8, .28)*1.7-.78, 0, 1)[:, :, None]
        c = hexa('6e4522')*(1-a)+hexa('c98a3e')*a
        px = np.ones((256, 256, 4), 'f'); px[:, :, :3] = c*(1-b*.8)+hexa('4fa08a')*b*.8
    else: px = pixels({'@moss': 'bog_foliage', '@dressed': 'trim_stone'}.get(tex, tex))
    if tex == '@moss':   # bog foliage leaves, regraded from violet to emerald
        v = px[:, :, :3].mean(2); v = np.clip((v-v.min())/(np.percentile(v, 99)-v.min()), 0, 1)[:, :, None]
        dark, mid, lit = (np.array(c, 'f') for c in ((.03, .13, .13), (.12, .40, .25), (.50, .78, .36)))
        px[:, :, :3] = np.where(v < .5, dark+(mid-dark)*v*2, mid+(lit-mid)*(v*2-1))
        px = px.reshape(256, 2, 256, 2, 4).mean((1, 3))
    if tex == '@dressed':   # the face of one trim block, mirrored to tile, with faint amethyst veining
        t = px[512-240:512-140, 100:228, :3]; t = np.concatenate([t, t[:, ::-1]], 1); t = np.concatenate([t, t[::-1]], 0)
        t = t[np.linspace(0, t.shape[0]-1, 256).astype(int)]
        v = pixels('amethyst_stone')[::2, ::2, :3].mean(2); v = np.clip(v/np.percentile(v, 70), 0, 1.1)[:, :, None]
        px = np.ones((256, 256, 4), 'f'); px[:, :, :3] = np.clip(t*(.45+.55*v), 0, 1)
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
    m.use_backface_culling = name not in ('Ivy', 'IvyLit', 'SoulGlass')
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    rgb = [(v/255)**2.2 for v in bytes.fromhex(tint)]+[1]
    for k, v in (('Base Color', rgb), ('Roughness', rough), ('Metallic', metal),
                 ('Emission Color', rgb), ('Emission Strength', emit)): p.inputs[k].default_value = v
    if name == 'SoulGlass': p.inputs['Alpha'].default_value = .22; m.surface_render_method = 'BLENDED'
    if tex in RAMPS or tex == '@haunt':
        a = nt.nodes.new('ShaderNodeTexImage'); a.image = glow(tex); a.extension = 'EXTEND'
        for k in ('Base Color', 'Emission Color'): nt.links.new(a.outputs[0], p.inputs[k])
    elif tex:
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
    y = Vector(up).normalized(); f = Vector(facing) if facing else y.orthogonal(); x = y.cross(f)
    x = (x if x.length > 1e-5 else y.orthogonal()).normalized()
    m = Matrix((x, y, x.cross(y))).transposed().to_4x4(); m.translation = Vector(origin)
    return m
def newell(pts):
    n = Vector()
    for i in range(len(pts)): n += pts[i-1].cross(pts[i])
    return n
def face(m, pts, uv=None, off=(0, 0)):
    pts = [Vector(p) for p in pts]; n = newell(pts)
    if n.length < 1e-8: return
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
def bvh():
    v = []; p = []
    for _, pts, _ in faces: p.append(range(len(v), len(v)+len(pts))); v.extend(pts)
    return BVHTree.FromPolygons(v, [tuple(q) for q in p])

# One stone or board of each texture, in texture percent (left, right, top, bottom).
CELLS = {
    'Ashlar': [(28, 49, 2, 11), (53, 78, 2, 11), (13, 34, 13, 23), (37, 55, 13, 23), (60, 83, 13, 23), (28, 53, 38, 47), (56, 80, 38, 47), (35, 62, 76, 85)],
    'Walnut': [(2, 15, 0, 100), (19, 32, 0, 100), (36, 47, 0, 100), (51, 65, 0, 100), (69, 81, 0, 100), (85, 98, 0, 100)],
    'Fishscale': [(13, 24.6, 29, 41.6), (25.4, 37, 29, 41.6), (38, 49.6, 29, 41.6), (50.4, 62, 29, 41.6), (63, 74.4, 29, 41.6), (19.4, 30.6, 42, 53.6), (56.6, 68, 42, 53.6), (69, 80.6, 42, 53.6)],
}
def block(m, w, h, d, bev=.03, jit=.012, cell=True, base=0):
    """Chamfered, slightly irregular stone standing on y=base. 44 triangles."""
    c = Vector((0, base+h/2, 0)); half = Vector((w/2, h/2, d/2)); S = (-1, 1); P = {}
    rect = rng.choice(CELLS[m]) if cell and m in CELLS else None
    off = (rng.random(), rng.random())
    corners = [(a, b, e) for a in S for b in S for e in S]
    for s in corners:
        q = Vector([rng.uniform(-jit, jit) for _ in range(3)])
        if s[1] < 0: q.y = 0
        b = bev*rng.uniform(.7, 1.4)
        for k in range(3): P[s, k] = c+q+Vector([s[j]*(half[j]-(0 if j == k else b)) for j in range(3)])
    def emit(pts):
        uv = None
        if rect:
            n = newell(pts); k = max(range(3), key=lambda j: abs(n[j])); i, j = ((2, 1), (0, 2), (0, 1))[k]
            f = lambda p, a: min(1, max(0, .5+(p[a]-c[a])/(2*half[a])))
            if m == 'Walnut' and w > h: i, j = j, i     # grain follows the long axis
            uv = [((rect[0]+(rect[1]-rect[0])*f(p, i))/100, 1-(rect[3]-(rect[3]-rect[2])*f(p, j))/100) for p in pts]
        out(m, pts, c, uv, off)
    for k in range(3):
        i, j = [a for a in range(3) if a != k]
        def key(sk, si, sj): t = [0]*3; t[k] = sk; t[i] = si; t[j] = sj; return tuple(t)
        for s in S: emit([P[key(s, a, b), k] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for a in S:
            for b in S: emit([P[key(-1, a, b), i], P[key(1, a, b), i], P[key(1, a, b), j], P[key(-1, a, b), j]])
    for s in corners: emit([P[s, 0], P[s, 1], P[s, 2]])
def grid(m, rows, closed=True, scale=None, cyl=True, v0=0., vs=None):
    """Skin rows (each a ring, counter-clockwise from above when stacked upward). vs: explicit v per row."""
    s = scale or MATS[m][5]; n = len(rows[0]); mid = rows[len(rows)//2]
    reps = max(1, round(sum((mid[k]-mid[k-1]).length for k in range(n))/s)); v = v0
    for r, (a, b) in enumerate(zip(rows, rows[1:])):
        dv = sum((p-q).length for p, q in zip(a, b))/n/s
        lo, hi = (vs[r], vs[r+1]) if vs else (v, v+dv)
        for k in range(n if closed else n-1):
            q = (k+1) % n
            uv = [(k/n*reps, lo), ((k+1)/n*reps, lo), ((k+1)/n*reps, hi), (k/n*reps, hi)] if cyl or vs else None
            pts, u = [], []
            for p, t in zip((a[k], a[q], b[q], b[k]), uv or [None]*4):   # drop collapsed corners at tips
                if not pts or min((p-o).length for o in pts) > 1e-6: pts.append(p); u.append(t)
            if len(pts) > 2: face(m, pts, u if uv else None)
        v += dv
def ring(y, r, n, turn=0, wob=0):
    k = [r*(1+rng.uniform(-wob, wob)) for _ in range(n)]
    return [Vector((k[a]*sin(a*tau/n+turn), y, k[a]*cos(a*tau/n+turn))) for a in range(n)]
def lathe(m, prof, n=10, turn=0, wob=0, cap=(True, True), vs=None):
    rows = [ring(y, r, n, turn, wob) for y, r in prof]
    grid(m, rows, vs=vs)
    for on, row, v in ((cap[0], rows[0][::-1], 0), (cap[1], rows[-1], -1)):
        if on and prof[v][1] > 1e-5: face(m, row, [(.5, vs[v])]*n if vs else None)
def tube(m, pts, r, n=6, cap=True, wob=0, ridge=0, spin=0.):
    """Sweep along pts. r: number or list. ridge alternates the radius; spin twists it, radians per point."""
    pts = [Vector(p) for p in pts]; R = r if isinstance(r, (list, tuple)) else [r]*len(pts); u = None; rows = []
    for i, p in enumerate(pts):
        t = (pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized() if u else t.orthogonal().normalized()
        w = t.cross(u)
        rows.append([p+(u*cos(k*tau/n+i*spin)+w*sin(k*tau/n+i*spin))*R[i]*(1+rng.uniform(-wob, wob)+(ridge if k % 2 else -ridge)) for k in range(n)])
    grid(m, rows, v0=rng.random())
    if cap: face(m, rows[0][::-1]); face(m, rows[-1])
def loop(m, c, r, th, n=10, k=3, axis='z', a0=0.):
    """Closed ring of round bar, standing in the plane across axis."""
    c = Vector(c); rows = []
    for i in range(n+1):
        a = a0+i*tau/n; d = {'z': Vector((cos(a), sin(a), 0)), 'y': Vector((sin(a), 0, cos(a))), 'x': Vector((0, cos(a), sin(a)))}[axis]
        e = Vector([float(q == axis) for q in 'xyz'])
        rows.append([c+d*(r+th*cos(j*tau/k))+e*th*sin(j*tau/k) for j in range(k)])
    a, b = rows[0], rows[1]; ctr = c+(rows[0][0]-c).normalized()*r
    flip = newell([a[0], a[1], b[1], b[0]]).dot((a[0]+a[1])/2-ctr) < 0
    grid(m, [q[::-1] for q in rows] if flip else rows)
def spline(pts, per=4):
    pts = [Vector(p) for p in pts]; o = []
    for i in range(len(pts)-1):
        a, b, c, d = pts[max(i-1, 0)], pts[i], pts[i+1], pts[min(i+2, len(pts)-1)]
        for k in range(per):
            t = k/per; o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return o+[pts[-1]]
def ico(sub):
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
    v = [q.co.copy() for q in b.verts]; f = [[q.index for q in p.verts] for p in b.faces]; b.free(); return v, f
ICO = {k: ico(k) for k in (1, 2)}
def rock(m, w, h, d, rough=.22, sub=2, sink=.25):
    """Faceted boulder sitting on y=0 with its underside flattened."""
    v, f = ICO[sub]; s = Vector((rng.uniform(0, 99), rng.uniform(0, 99), 3)); off = (rng.random(), rng.random()); P = []
    for p in v:
        q = p/max(abs(p.x), abs(p.y), abs(p.z))**.45*(1+rough*noise.noise(p*1.4+s)*2)
        P.append(Vector((q.x*w/2*.86, max(0, (q.y*.5+.5-sink)/(1-sink)*h), q.z*d/2*.86)))
    for t in f: face(m, [P[i] for i in t], None, off)
def drape(tree, c, r, d=(0, -1, 0), lift=.045, n=9, rings=3, drop=.35, m='Moss', stretch=1.):
    """Moss mat projected along d onto whatever has been built, spilling over edges."""
    c = Vector(c); d = Vector(d).normalized(); u = d.orthogonal().normalized(); w = d.cross(u); hit = tree.ray_cast(c, d)
    if hit[0] is None: return
    mid = hit[0]; prev = [mid-d*lift*1.15]*n; ph = rng.uniform(0, 9)
    jag = [rng.uniform(.68, 1.2) for _ in range(n)]; rows = []
    for k in range(1, rings+1):
        f = k/rings; row = []
        for i in range(n):
            a = i*tau/n+ph; o = (u*cos(a)*stretch+w*sin(a))*r*f*jag[i]; h = tree.ray_cast(c+o, d)
            up = lift*(1-f**2.2)*rng.uniform(.75, 1.3)-(.014 if k == rings else 0)
            if h[0] is not None and (h[0]-mid).dot(d) < drop: p = h[0]-d*up+h[1]*max(0, up)*.35
            else: p = prev[i]+d*r*.3*rng.uniform(.6, 1.6)+(prev[i]-mid).normalized()*.012
            row.append(p)
        rows.append(row); prev = row
    top = mid-d*lift*1.15; s = MATS[m][5]
    uv = lambda p: ((p-c).dot(u)/s+ph, (p-c).dot(w)/s+(p-c).dot(d)/s*.7)
    def put(q): faces.append((m, q, [uv(p) for p in q]))
    for i in range(n):          # u, w, d is right-handed, so rising i runs clockwise seen from outside
        j = (i+1) % n; put([top, rows[0][j], rows[0][i]])
        for a, b in zip(rows, rows[1:]): put([a[i], a[j], b[j], b[i]])
def crack(tree, pts, w, d, m='Onyx', lift=.005):
    """Jagged tapering crack projected along d onto the built surface."""
    d = Vector(d).normalized(); pts = [Vector(p) for p in pts]; row = []
    for i, p in enumerate(pts):
        t = pts[min(i+1, len(pts)-1)]-pts[max(i-1, 0)]; s = t.cross(d).normalized()*w*(.15 if i in (0, len(pts)-1) else rng.uniform(.6, 1.2)); e = []
        for q in (p-s, p+s):
            h = tree.ray_cast(q-d*2, d)
            if h[0] is None: return
            e.append(h[0]-d*lift)
        row.append(e)
    for a, b in zip(row, row[1:]):
        q = [a[0], a[1], b[1], b[0]]
        faces.append((m, q[::-1] if newell(q).dot(d) > 0 else q, [(0, 0)]*4))

# ---------------------------------------------------------------- carved outlines
def inset(P, d):
    o = []
    for i, p in enumerate(P):
        a, b = (Vector(p)-Vector(P[i-1])).normalized(), (Vector(P[(i+1) % len(P)])-Vector(p)).normalized()
        n0, n1 = Vector((-a.y, a.x)), Vector((-b.y, b.x))
        k = (n0+n1)/max(1+n0.dot(n1), .45); o.append((p[0]+k.x*d, p[1]+k.y*d))
    return o
def plate(m, P, z0, z1, bev=.02, panel=None, back=True, pm=None):
    """Extrude a counter-clockwise outline from z0 to z1 with a chamfered face. panel: (margin, depth) sinks a field."""
    off = (rng.random(), rng.random()); L = lambda q, z: [(x, y, z) for x, y in q]; n = len(P)
    def skin(a, b, mm=m):
        for i in range(n): face(mm, [a[i-1], a[i], b[i], b[i-1]], None, off)
    f = inset(P, bev); rows = [L(P, z0+(bev if back else 0)), L(P, z1-bev), L(f, z1)]
    if back: rows.insert(0, L(f, z0)); face(m, rows[0][::-1], None, off)
    for a, b in zip(rows, rows[1:]): skin(a, b)
    if panel:
        g, h = inset(P, bev+panel[0]), inset(P, bev+panel[0]+panel[1]*.7)
        skin(rows[-1], L(g, z1)); skin(L(g, z1), L(h, z1-panel[1]), pm or m); face(m, L(h, z1-panel[1]), None, off)
    else: face(m, rows[-1], None, off)
def gothic(w, h, t=0, n=6):
    """Left half of a two-centred pointed arch, foot to apex, offset outward by t."""
    c = (h*h-w*w)/(2*w); R = w+c+t; e = acos(c/R)
    return [(c-R*cos(e*i/n), R*sin(e*i/n)) for i in range(n+1)]
def lancet(w, y0, spring, apex, t=0, n=6):
    """Open path up the left jamb, over the point, down the right jamb."""
    a = [(x, y+spring) for x, y in gothic(w, apex-spring, t, n)]
    return [(-w-t, y0)]+a+[(-x, y) for x, y in a[-2::-1]]+[(w+t, y0)]
def mould(m, w, y0, spring, apex, prof, n=6):
    """Sweep prof [(outward, z), ...] round the lancet; list it from the opening outward."""
    rows = [[(x, y, z) for x, y in lancet(w, y0, spring, apex, t, n)] for t, z in prof]
    for a, b in zip(rows, rows[1:]):
        for i in range(len(a)-1): face(m, [a[i], a[i+1], b[i+1], b[i]])
def pierced(m, W, y0, eave, top, w, spring, apex, z, n=6, foot=None):
    """Wall face at z with a lancet opening, looking toward +Z."""
    h = [(x, y+spring) for x, y in gothic(w, apex-spring, 0, n)]
    P = [(-W, y0), (-w, y0)]+h+[(0, top), (-W, eave)]
    P = [p for i, p in enumerate(P) if (Vector(p)-Vector(P[i-1])).length > 1e-5]
    face(m, [(x, y, z) for x, y in P]); face(m, [(-x, y, z) for x, y in P[::-1]])
def moon(r, T=2.42, k=.36, n=12):
    """Crescent, horns up: outer and inner arcs from left tip to right tip."""
    P = atan2(r*sin(T), k*r+r*cos(T)); q = r*sin(T)/sin(P)
    return ([(r*sin(T*(2*i/n-1)), -r*cos(T*(2*i/n-1))) for i in range(n+1)],
            [(q*sin(P*(2*i/n-1)), k*r-q*cos(P*(2*i/n-1))) for i in range(n+1)])
def crescent(m, r, d, n=12, T=2.42, k=.36):
    """Knife-edged crescent, horns up, centred on the origin."""
    A, B = moon(r, T, k, n)
    mid = [((a[0]+b[0])/2, (a[1]+b[1])/2) for a, b in zip(A, B)]
    for s in (1, -1):
        for i in range(n):
            t = [d*sqrt(max(0, 1-(2*j/n-1)**2)) for j in (i, i+1)]
            a, b, c, e = (*A[i], 0), (*A[i+1], 0), (*mid[i+1], s*t[1]), (*mid[i], s*t[0]); f, g = (*B[i+1], 0), (*B[i], 0)
            for q in ([a, b, c, e], [e, c, f, g]): face(m, q[::s])
def ball(m, r, n=8, y=0, sq=1.): lathe(m, [(y+r*sq*-cos(pi*i/5), r*sin(pi*i/5)) for i in range(6)], n)
def flame(m, h, r, n=6, sway=.5, turn=0.):
    prof = [(0, .22), (.12, .78), (.27, 1), (.46, .8), (.66, .45), (.85, .17), (1, 0)]
    rows = [[p+Vector((sway*r*sin(y*4.2+turn)*y*1.6, 0, sway*r*cos(y*3+turn)*y*.7)) for p in ring(y*h, q*r, n, turn)] for y, q in prof]
    grid(m, rows, vs=[y for y, _ in prof]); face(m, rows[0][::-1], [(.5, 0)]*n)
def mushroom(h, r, lean=0.):
    with at(yaw=rng.uniform(0, tau), roll=lean):
        lathe('Stalk', [(-.03, r*.27), (h*.45, r*.16), (h*.8, r*.2)], 5, cap=(False, False))
        lathe('TombCap', [(h*.80, r*.2), (h*.70, r*.93), (h*.77, r), (h*.93, r*.78), (h*1.04, r*.42), (h*1.08, r*.12)], 8, cap=(False, True), vs=[1, .96, .85, .45, .15, 0])
def leaf(p, n, s, down=(0, -1, 0)):
    """Folded five-point ivy leaf lying against a surface with normal n. 6 triangles, double sided."""
    n = Vector(n).normalized(); m = rng.choice(('Ivy', 'Ivy', 'IvyLit'))
    g = Vector(down)+Vector([rng.uniform(-.7, .7) for _ in range(3)])
    y = (g-n*g.dot(n)).normalized(); x = y.cross(n); p = Vector(p)
    f = lambda a, b, c: p+(x*a+y*b+n*c)*s
    P = [f(0, -.1, .06), f(-.52, -.12, .1), f(-.42, .42, .16), f(0, 1, .02), f(.42, .42, .16), f(.52, -.12, .1)]; c = f(0, .28, .34)
    for i in range(6): face(m, [c, P[i-1], P[i]])

# ---------------------------------------------------------------- export
def bc(p): return Vector((p[0], -p[2], p[1]))
def finish(name):
    for _, q, _ in faces:                                 # anything sunk below grade ends at grade
        for p in q: p.y = max(0, p.y)
    used = list(dict.fromkeys(m for m, _, _ in faces)); me = bpy.data.meshes.new(name); v = []; f = []
    for _, q, _ in faces: f.append(tuple(range(len(v), len(v)+len(q)))); v.extend(bc(p) for p in q)
    me.from_pydata(v, [], f)
    for m in used: me.materials.append(material(m))
    me.polygons.foreach_set('material_index', [used.index(m) for m, _, _ in faces])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for _, _, uv in faces for p in uv for c in p])
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.triangulate(b, faces=[p for p in b.faces if len(p.verts) > 3])
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=2e-4)
    bmesh.ops.dissolve_degenerate(b, dist=1e-5, edges=b.edges)
    bmesh.ops.delete(b, geom=[p for p in b.faces if p.calc_area() < 1e-9 or all(q.co.z < 1e-5 for q in p.verts)], context='FACES')  # buried undersides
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
    o = finish(name); tris = len(o.data.polygons); path = OUT/(name+'.glb'); d = o.dimensions
    print(f'BUILT {name} tris={tris} size={d.x:.2f}x{d.z:.2f}x{d.y:.2f} (w,h,d)')
    assert BUDGET[0] <= tris <= BUDGET[1] or 'loose' in sys.argv, f'{name}: {tris} triangles'
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    # JPEG images keep each file near a quarter of the PNG size; Godot reads both.
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
        export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- 1 mausoleum
def mausoleum():
    W, Z, Y0, EAVE, TOP = 1.12, .95, .34, 1.92, 3.15
    for x in (-1.07, 0, 1.07):
        for z in (1.15, -1.15):
            with at(x, 0, z): block('Dressed', 1.05, .17, .44, .03, .014)
    for s in (-1, 1):
        for z in (-.47, .47):
            with at(s*1.385, 0, z): block('Dressed', .42, .17, .92, .03, .014)
    with at(0, .15, 0): block('Dressed', 2.74, .19, 2.36, .035, .008)
    # walls, lancet doorway and the haunted room behind it
    pierced('Ashlar', W, Y0, EAVE, TOP, .5, 1.25, 2.1, Z)
    with at(yaw=pi): face('Ashlar', [(-W, Y0, Z), (W, Y0, Z), (W, EAVE, Z), (0, TOP, Z), (-W, EAVE, Z)])
    for s in (-1, 1): out('Ashlar', [(s*W, Y0, Z), (s*W, Y0, -Z), (s*W, EAVE, -Z), (s*W, EAVE, Z)], (0, 1, 0))
    mould('Dressed', .5, Y0, 1.25, 2.1, [(0, .72), (0, 1.02), (.04, 1.07), (.13, 1.07), (.17, 1.02), (.17, Z)])
    a, zb, zf, lo, hi = .8, -.45, .9, Y0, 2.3
    face('Haunt', [(-a, lo, zb), (a, lo, zb), (a, hi, zb), (-a, hi, zb)], [(.12, .12), (.88, .12), (.88, .9), (.12, .9)])
    face('Haunt', [(-a, lo, zf), (-a, lo, zb), (-a, hi, zb), (-a, hi, zf)], [(0, .12), (.12, .12), (.12, .9), (0, .9)])
    face('Haunt', [(a, lo, zb), (a, lo, zf), (a, hi, zf), (a, hi, zb)], [(.88, .12), (1, .12), (1, .9), (.88, .9)])
    face('Haunt', [(-a, lo, zf), (a, lo, zf), (a, lo, zb), (-a, lo, zb)], [(.2, 0), (.8, 0), (.8, .2), (.2, .2)])
    with at(0, Y0, .02): block('Dressed', .74, .34, .42, .03, .006)
    for x, y, h, r, t in ((0, .72, .74, .15, .4), (-.24, .70, .36, .07, 2.), (.23, .70, .44, .08, 4.)):
        with at(x, y, .04): flame('GhostFlame', h, r, 7, .55, t)
    # corner buttresses
    for sx in (-1, 1):
        for sz in (-1, 1):
            with at(sx*1.16, Y0, sz*.99):
                block('Dressed', .42, .2, .42, .03, .008)
                with at(0, .2): block('Ashlar', .3, .84, .3, .03, .008, cell=False)
                lathe('Dressed', [(1.03, .25), (1.09, .25), (1.32, .07)], 4, pi/4)
    # colonnettes either side of the door
    for s in (-1, 1):
        with at(s*.79, Y0, 1.03):
            lathe('Dressed', [(0, .115), (.07, .115), (.11, .075), (.13, .062), (.88, .058), (.9, .08), (1.0, .115), (1.05, .115)], 8, cap=(False, True))
            lathe('Orichalcum', [(.86, .072), (.90, .072)], 8, cap=(True, True))
    # gable oculus
    with at(0, 2.57, Z):
        face('GhostFlame', [(.12*sin(-i*tau/10), .12*cos(-i*tau/10), .012) for i in range(10)], [(.5, .45+.12*cos(i*tau/10)) for i in range(10)])
        loop('Dressed', (0, 0, .02), .15, .042, 10, 4)
        for i in range(2):
            with at(0, 0, .025, roll=pi/4+i*pi/2): tube('Wrought', [(-.13, 0, 0), (.13, 0, 0)], .012, 3, False)
    # wrought gates, the right leaf ajar
    c = (.85**2-.46**2)/(2*.46)
    head = lambda x: 1.25+sqrt(max(0, (.46+c)**2-(x+c)**2))
    for s, swing in ((-1, 0), (1, .62)):
        with at(s*.47, 0, .97, yaw=-s*swing):
            X = lambda x: -s*(.47-x)
            for i, x in enumerate((.03, .135, .24, .345, .45)):
                tube('Wrought', [(X(x), Y0+.03, 0), (X(x), head(x), 0)], .017 if i in (0, 4) else .013, 4, False)
                if 0 < i < 4:
                    with at(X(x), 1.33): lathe('Orichalcum', [(-.03, .004), (.0, .028), (.09, .002)], 4, cap=(False, False))
            for y in (.45, 1.0, 1.25): tube('Wrought', [(X(.02), y, 0), (X(.46), y, 0)], .017, 4, False)
            tube('Wrought', [(X(x), head(x), 0) for x in (.46, .42, .34, .24, .13, .02)], .02, 4, False)
            loop('Wrought', (X(.24), .725, 0), .15, .013, 10, 3)
            with at(X(.24), .725, .02, roll=s*pi/2): crescent('Orichalcum', .09, .016, 8)
    # slate roof: real overlapping scales over a deck
    run = 1.46; A = atan2(TOP-EAVE, W); L = run/cos(A); half = .9
    for s in (-1, 1):
        d = Vector((s*cos(A), -sin(A), 0)); n = Vector((s*sin(A), cos(A), 0))
        M = Matrix((d, n, d.cross(n))).transposed().to_4x4(); M.translation = Vector((0, TOP+.09, 0))
        with at(m=M):
            with at(L/2, -.1): block('Porphyry', L, .1, half*2, .02, 0, cell=False)
            nc, w = 6, .3; step = (L+.02)/nc
            for i in range(nc):
                x0, x1 = i*step-.02, (i+1)*step+.05; k = 0; z = -half+(w/2 if i % 2 else 0)
                while z < half+w/2-.01:
                    lost = rng.random(); slip = rng.uniform(.03, .08) if lost > .93 else 0; tw = rng.uniform(-.02, .02) if not slip else rng.uniform(-.06, .06)
                    if lost > .035 or i in (0, nc-1):
                        c = rng.choice(CELLS['Fishscale']); h = rng.uniform(.055, .075)
                        P = [(x0, -w/2, .012), (x0, w/2, .012), (x1-.085, w/2, h), (x1-.01, w*.24, h+.004), (x1-.01, -w*.24, h+.004), (x1-.085, -w/2, h)]
                        Q = [Vector((a+slip+tw*b*3, e, min(half, max(-half, z+b*.97+tw*(a-x0))))) for a, b, e in P]
                        uv = [((c[0]+(c[1]-c[0])*(b/w+.5))/100, 1-(c[2]+(c[3]-c[2])*(a-x0)/(x1-x0))/100) for a, b, e in P]
                        out('Fishscale', Q, ((x0+x1)/2, -1, z), uv)
                        for a, b in ((2, 3), (3, 4), (4, 5)):
                            lo = Vector((0, .05, 0)); e = uv[a]; g = uv[b]
                            out('Fishscale', [Q[a], Q[b], Q[b]-lo, Q[a]-lo], (x0, 0, z), [e, g, (g[0], g[1]+.02), (e[0], e[1]+.02)])
                    z += w
            for zz, cuts in ((d.cross(n).z*1.02, 3), (-d.cross(n).z*1.02, 2)):       # gable copings
                for j in range(cuts):
                    q = (L+.02-.1)/cuts
                    with at(.1+q*(j+.5), -.09, zz): block('Dressed', q-.012, .23, .25, .03, .008)
            with at(L+.02, -.13, d.cross(n).z*1.02, roll=0): block('Dressed', .22, .3, .32, .035, .008)
        x = s*(run+.0)
        with at(x-.03*s, TOP+.09-run*math.tan(A)+.14, 1.02): lathe('Dressed', [(0, .13), (.1, .13), (.13, .09), (.42, .012)], 4, pi/4, cap=(False, True))
    for z in (-.58, 0, .58):
        with at(0, TOP+.08, z): block('Dressed', .22, .14, .57, .035, .008)
    with at(0, TOP+.02, -1.02): block('Dressed', .3, .24, .28, .035, .006)
    with at(0, TOP+.02, 1.02):
        block('Dressed', .34, .26, .3, .04, .006)
        lathe('Orichalcum', [(.25, .075), (.29, .08), (.32, .035), (.36, .03)], 6)
        with at(0, .355+.158): crescent('Orichalcum', .168, .05, 12)
    t = bvh()
    for x, z, r in ((-.75, .5, .30), (-1.25, -.35, .32), (.55, -.4, .28), (1.2, .45, .30), (1.0, -.7, .22), (0, .35, .19)): drape(t, (x, 5, z), r, lift=.05, drop=.4)
    for x, z, r in ((-1.42, 1.2, .24), (1.44, .9, .2), (-1.45, -.5, .26), (.95, 1.28, .16)): drape(t, (x, .8, z), r, drop=.2)
    drape(t, (-1.0, 1.35, 3), .26, (0, 0, -1), .035, drop=.3); drape(t, (1.02, .62, 3), .24, (0, 0, -1), .035, drop=.3)
    drape(t, (3, .75, .3), .34, (-1, 0, 0), .035, drop=.3); drape(t, (-3, .8, -.3), .36, (1, 0, 0), .035, drop=.3)
    drape(t, (.3, .8, -3), .4, (0, 0, 1), .035, drop=.3)

# ---------------------------------------------------------------- 2 headstones
def headstones():
    n = 22; jag = [rng.uniform(.9, 1.06) for _ in range(n)]
    H = lambda f: .13*(1-f**2.4)
    rows = [[Vector((1.17*f*jag[i]*sin(i*tau/n), H(f)+(rng.uniform(-.012, .012) if f < 1 else 0), .8*f*jag[i]*cos(i*tau/n))) for i in range(n)] for f in (1, .84, .5)]
    grid('Mud', rows[:2], cyl=False); grid('Moss', rows[1:], cyl=False); face('Moss', rows[-1])
    ground = lambda x, z: H(min(1, sqrt((x/1.17)**2+(z/.8)**2)))
    # crescent stele
    with at(-.02, .04, -.2, yaw=.06, roll=.075, pitch=-.05):
        block('Dressed', .96, .24, .44, .035, .014)
        body = [(-.36, .2), (.36, .2), (.335, .92), (.30, 1.0), (.2, 1.04), (.17, 1.12), (-.17, 1.12), (-.2, 1.04), (-.30, 1.0), (-.335, .92)]
        plate('Dressed', body, -.1, .1, .028, (.045, .03))
        A, B = moon(.355, 2.35, .34, 14)
        with at(0, 1.40): plate('Dressed', A+B[-2:0:-1], -.085, .085, .022)
        with at(0, 1.27): lathe('Orichalcum', [(-.1, .05), (-.02, .03), (.04, .03)], 6, cap=(False, False)); ball('Orichalcum', .085, 8, .115)
        with at(0, .74, .075, roll=0): crescent('Orichalcum', .135, .03, 10); ball('Orichalcum', .035, 6, .03)
        for y, w in ((.5, .17), (.43, .2), (.36, .13)):
            for s in (-1, 1): face('Onyx', [(s*w/2-w*.42, y, .074), (s*w/2+w*.42, y, .074), (s*w/2+w*.42, y+.022, .074), (s*w/2-w*.42, y+.022, .074)])
    # cross-slab
    with at(.72, .03, -.02, yaw=-.22, roll=-.17, pitch=-.06):
        block('Dressed', .84, .2, .42, .035, .014)
        P = lancet(.33, .16, .86, 1.36, 0, 5); plate('Porphyry', P[::-1], -.09, .09, .028, (.035, .025))
        with at(0, .86, .055):
            q = [(.034, .045), (.2, .075), (.2, -.075), (.034, -.045)]
            arm = [(-.075, .27), (-.036, .05), (-.23, .075), (-.23, -.075), (-.036, -.05), (-.06, -.56), (.06, -.56), (.036, -.05), (.23, -.075), (.23, .075), (.036, .05), (.075, .27)]
            plate('Dressed', arm, 0, .06, .014, back=False)
            for a in range(12):         # wheel head
                g = lambda r, k: (r*sin(k*tau/12), r*cos(k*tau/12))
                for r0, r1, z0, z1 in ((.185, .175, 0, .035), (.175, .125, .035, .035), (.125, .115, .035, 0)):
                    face('Dressed', [(*g(r0, a+1), z0), (*g(r0, a), z0), (*g(r1, a), z1), (*g(r1, a+1), z1)])
            with at(0, 0, .055, pitch=pi/2): lathe('Orichalcum', [(0, .042), (.018, .03), (.03, .006)], 8, cap=(False, True))
    # urn on a pedestal
    with at(-.76, .04, .12, yaw=.3, roll=.085, pitch=.03):
        block('Dressed', .54, .16, .54, .03, .01)
        for a in range(4):
            with at(yaw=a*pi/2): plate('Porphyry', [(-.19, .14), (.19, .14), (.18, .52), (-.18, .52)], .1, .19, .018, (.03, .018), back=False)
        with at(0, .5): block('Dressed', .5, .09, .5, .025, .006)
        with at(0, .59):
            lathe('Dressed', [(0, .12), (.03, .12), (.07, .055), (.1, .07), (.18, .165), (.27, .2), (.34, .185), (.4, .13), (.43, .13), (.45, .16)], 12)
            lathe('Orichalcum', [(.255, .203), (.285, .204)], 12, cap=(False, False))
            lathe('Dressed', [(.45, .175), (.475, .17), (.53, .1), (.56, .04)], 12, .1); ball('Orichalcum', .045, 6, .595)
            for s in (-1, 1): tube('Dressed', spline([(s*.17, .2, 0), (s*.265, .27, 0), (s*.25, .39, 0), (s*.13, .4, 0)], 2), .02, 5, False)
    for x, z, w in ((.28, .42, .2), (-.35, .5, .16), (1.0, .22, .17), (-1.02, -.12, .19), (.35, -.55, .22)):
        with at(x, ground(x, z)-.03, z, rng.uniform(0, 6)): rock('Porphyry', w, w*.6, w*.85, sub=1)
    t = bvh()
    for x, z, r in ((-.02, -.02, .16), (.92, .1, .15), (-.55, .28, .15), (-.35, -.2, .15), (.42, .02, .13)): drape(t, (x, .55, z), r, drop=.25)
    drape(t, (-.27, 3, -.2), .14, drop=.35); drape(t, (.96, 3, 0), .15, drop=.4, lift=.035); drape(t, (.62, 3, -.02), .12, drop=.4, lift=.035); drape(t, (-.9, 3, .1), .13, drop=.3)
    drape(t, (.3, .45, 3), .15, (0, 0, -1), .03, drop=.2); drape(t, (.98, .5, 3), .15, (0, 0, -1), .03, drop=.2)
    drape(t, (0, .7, -3), .24, (0, 0, 1), .03, drop=.2); drape(t, (.7, .6, -3), .22, (0, 0, 1), .03, drop=.2)
    crack(t, [(.2, 1.0, 0), (.16, .9, 0), (.22, .8, 0), (.17, .68, 0), (.2, .6, 0)], .009, (0, 0, -1))
    crack(t, [(.95, 1.06, 0), (.93, .94, 0), (.98, .84, 0), (.94, .7, 0)], .009, (0, 0, -1))
    for x, z, h, r, l in ((-.42, .36, .27, .085, .1), (-.33, .45, .19, .06, -.2), (-.47, .47, .13, .045, .25), (.2, .28, .23, .075, -.1), (.31, .24, .32, .09, .12), (.12, .36, .14, .05, .2),
                          (1.0, .34, .21, .07, .15), (.88, .42, .15, .055, -.15), (-1.03, .24, .22, .07, .16), (-1.02, .38, .13, .045, -.2), (-.62, -.3, .27, .08, .1), (.4, -.42, .25, .08, -.1), (.52, -.5, .16, .055, .2)):
        with at(x, ground(x, z)-.01, z): mushroom(h, r, l)

# ---------------------------------------------------------------- 3 sarcophagus
def slab(m, rows, off=0., **k):
    """Rectangular courses [(half x, half z, y), ...] skinned from the ground up."""
    R = [[Vector(p) for p in ((-x, y, z), (x, y, z), (x, y, -z), (-x, y, -z))] for x, z, y in rows]
    grid(m, R, cyl=False, **k); return R
def sarcophagus():
    block('Dressed', 2.3, .1, 1.2, .025, .008)
    with at(0, .1): block('Dressed', 2.16, .07, 1.05, .02, .004)
    X, Z = 1.0, .44; B, S, T = .235, .43, .635
    slab('Porphyry', [(X-.07, Z-.07, .16), (X-.07, Z-.07, .7)])
    slab('Dressed', [(X+.04, Z+.04, .16), (X+.04, Z+.04, .2), (X, Z, .235)])
    slab('Orichalcum', [(X+.012, Z+.012, .655), (X+.03, Z+.03, .665), (X+.03, Z+.03, .68), (X+.012, Z+.012, .69)])
    r = slab('Dressed', [(X, Z, .635), (X, Z, .66), (X+.045, Z+.045, .685), (X+.05, Z+.05, .72), (X+.04, Z+.04, .73), (X-.05, Z-.06, .73)])
    slab('Aura', [(X-.05, Z-.06, .73), (X-.05, Z-.06, .67)], vs=[1, .5])
    a = X-.05; b = Z-.06
    for z0, z1, v0, v1 in ((b, 0, .75, 0), (0, -b, 0, .75)): face('Aura', [(-a, .67, z0), (a, .67, z0), (a, .67, z1), (-a, .67, z1)], [(0, v0), (1, v0), (1, v1), (0, v1)])
    def bay(w, kind):
        pierced('Dressed', w, B, .636, .636, w-.055, S, T-.02, 0, 4)
        mould('Dressed', w-.055, B, S, T-.02, [(0, -.07), (0, 0)], 4)
        mould('Orichalcum', w-.055, B, S, T-.02, [(0, 0), (.006, .016), (.026, .016), (.034, 0)], 4)
        with at(0, .41, -.07):
            if kind == 0: crescent('Orichalcum', .075, .028, 8)
            if kind == 1:
                e = .1; P = [(-e, 0), (-.05, -.036), (0, -.05), (.05, -.036), (e, 0), (.05, .036), (0, .05), (-.05, .036)]
                plate('Orichalcum', P, 0, .02, .008, back=False)
                with at(0, 0, .018, pitch=pi/2): lathe('Aura', [(0, .034), (.014, .024), (.022, .004)], 8, cap=(False, True), vs=[.7, .5, .35])
            if kind == 2:
                P = [((.1 if i % 2 == 0 else .038)*sin(-i*tau/8), (.1 if i % 2 == 0 else .038)*cos(i*tau/8)) for i in range(8)]
                for i in range(8): face('Orichalcum', [(*P[i-1], 0), (*P[i], 0), (0, 0, .03)])
    for side in (0, pi):
        with at(yaw=side):
            for i in range(5):
                with at(-.72+.36*i, 0, Z): bay(.18, (2, 0, 1, 0, 2)[i])
            for s in (-1, 1): face('Dressed', [(s*.95-.05, B, Z), (s*.95+.05, B, Z), (s*.95+.05, .636, Z), (s*.95-.05, .636, Z)])
        with at(yaw=side+pi/2):
            for s in (-1, 1):
                with at(s*.19, 0, X): bay(.19, 0 if s > 0 else 2)
                face('Dressed', [(s*.41-.03, B, X), (s*.41+.03, B, X), (s*.41+.03, .636, X), (s*.41-.03, .636, X)])
    for x in (-X, X):
        for z in (-Z, Z):
            with at(x, .17, z):
                lathe('Dressed', [(0, .075), (.05, .075), (.08, .05), (.38, .05), (.42, .075), (.47, .075)], 8, cap=(False, False))
                for y in (.09, .355): lathe('Orichalcum', [(y, .052), (y+.012, .062), (y+.024, .052)], 8, cap=(False, False))
    # aura spilling through the gap the lid has left
    for i in range(9):
        x = -.84+i*.2+rng.uniform(-.04, .04); w = .35-.06*x
        with at(x, .68, .325+.0*w): flame('Aura', rng.uniform(.1, .2), rng.uniform(.022, .034), 4, .8, i*1.3)
    with at(.03, .755, -.15, yaw=.062):
        U, V = 1.05, .435
        slab('Aura', [(U-.09, V-.055, -.03), (U-.09, V-.055, .005)], vs=[.35, .7])
        q = slab('Dressed', [(U-.04, V-.04, 0), (U, V, .03), (U, V, .085)]); face('Dressed', q[0][::-1])
        slab('Orichalcum', [(U, V, .085), (U-.012, V-.012, .102)])
        q = slab('Dressed', [(U-.012, V-.012, .102), (U-.09, V-.07, .14), (U-.12, V-.10, .125)]); face('Dressed', q[-1])
        with at(0, .122): effigy()
    t = bvh()
    for x, z, r in ((-1.0, .52, .15), (1.06, -.4, .17), (.35, .56, .11), (-.5, -.56, .15)): drape(t, (x, .3, z), r, drop=.2, lift=.035)
    for x, z, r in ((.98, -.42, .13), (-.95, -.05, .11), (.75, .12, .09)): drape(t, (x, 3, z), r, drop=.25, lift=.03)
    crack(t, [(.5, 0, .22), (.56, 0, .1), (.52, 0, .0), (.6, 0, -.12)], .008, (0, -1, 0))
def effigy():
    """The hooded Oracle asleep on the lid, head toward -X, eye-orb held on the breast."""
    n = 11
    with at(-.70, 0, 0): block('Alabaster', .38, .07, .46, .03, .004)
    def loft(m, rows, base=0., fold=0.):
        R = []
        for i, (x, w, h, f) in enumerate(rows):
            R.append([Vector((x, base+h*max(0, sin(pi*k/(n-1)))**.8*(1+f*(1 if k % 2 else -1)), w*cos(pi*k/(n-1)))) for k in range(n)])
        for a, b in zip(R, R[1:]):
            for k in range(n-1): out(m, [a[k], a[k+1], b[k+1], b[k]], ((a[5].x+b[5].x)/2, -.05, 0))
    loft('Dressed', [(-.47, .10, .11, 0), (-.41, .23, .125, 0), (-.30, .27, .15, .02), (-.12, .235, .15, .04), (.1, .20, .135, .08), (.36, .205, .125, .12), (.6, .235, .12, .15), (.70, .235, .15, .06), (.78, .19, .15, 0), (.81, .10, .05, 0)])
    loft('Dressed', [(-.90, .03, .06, 0), (-.87, .10, .13, 0), (-.78, .145, .185, 0), (-.66, .15, .19, 0), (-.54, .125, .16, 0), (-.44, .15, .13, 0)], .02)
    # face, veil band and closed eyes
    with at(-.66, .165, 0):
        F = [[Vector((.105*q*cos(a*tau/10)*1.12, y, .078*q*sin(a*tau/10))) for a in range(10)] for q, y in ((1, 0), (.86, .034), (.5, .054))]
        for a, b in zip(F, F[1:]):
            for k in range(10): out('Alabaster', [a[k-1], a[k], b[k], b[k-1]], (0, -.1, 0))
        out('Alabaster', F[-1], (0, -.1, 0))
        rim = [(.128*cos(a*tau/12), .008, .094*sin(a*tau/12)) for a in range(13)]; tube('Orichalcum', rim, .013, 4, False)
        P = [Vector(p) for p in ((-.035, .05, 0), (.03, .052, .014), (.03, .052, -.014), (.028, .074, 0))]
        for f in ((0, 1, 3), (0, 3, 2), (1, 2, 3)): out('Alabaster', [P[i] for i in f], (0, .04, 0))
        for s in (-1, 1): tube('Onyx', [(-.022, .049, s*.018), (-.014, .053, s*.034), (-.022, .044, s*.052)], .005, 3)
        tube('Onyx', [(.055, .049, -.017), (.058, .051, 0), (.055, .049, .017)], .004, 3)
        with at(-.145, .012, 0, yaw=pi/2, pitch=-.5): crescent('Orichalcum', .05, .014, 8)
    for s in (-1, 1):           # sleeves folded over the breast
        tube('Dressed', spline([(-.36, .08, s*.235), (-.18, .12, s*.245), (-.10, .155, s*.15), (-.14, .17, s*.06)], 2), [.05, .056, .06, .062, .066, .064, .05], 6)
        with at(-.15, .178, s*.045): ball('Alabaster', .036, 6, 0, .8)
    with at(-.16, .185, 0): loop('Orichalcum', (0, 0, 0), .06, .012, 10, 4, 'y'); lathe('Aura', [(0, .054), (.035, .046), (.055, .025), (.06, .004)], 10, cap=(False, True), vs=[.95, .75, .5, .2])
    tube('Orichalcum', [(-.05, .158, 0), (.12, .148, 0), (.36, .142, 0), (.6, .138, 0)], [.02, .024, .022, .03], 4)

# ---------------------------------------------------------------- 4 candelabra
def candle(h, r):
    lathe('Ivory', [(0, r*1.25), (.02, r*1.05), (h*.5, r), (h-.012, r*.97), (h, r*.8)], 9, wob=.05, cap=(False, False))
    lathe('WaxGlow', [(h, r*.8), (h-.012, r*.35)], 9, cap=(False, True))
    for i in range(4):
        a = i*tau/4+rng.uniform(-.5, .5); l = h*rng.uniform(.35, .8); d = Vector((sin(a), 0, cos(a)))
        tube('Ivory', [d*r*.8+Vector((0, h, 0)), d*r*1.03+Vector((0, h-.02, 0)), d*r*1.08+Vector((0, h-l*.7, 0)), d*r*1.1+Vector((0, h-l, 0))], [r*.18, r*.26, r*.24, r*.34], 4)
    tube('Onyx', [(0, h-.015, 0), (.002, h+.028, 0)], .004, 3)
    with at(0, h+.012): flame('AmberFlame', .125, .027, 7, .5, rng.uniform(0, 6))
def pan(r):
    lathe('Wrought', [(-.05, .016), (-.02, .03), (0, r*.8), (.018, r), (.026, r*.96), (.012, r*.7)], 10, cap=(False, True))
    for i in range(5):          # thorn crown
        a = i*tau/5; d = Vector((sin(a), 0, cos(a))); tube('Wrought', [d*r*.95+Vector((0, .01, 0)), d*r*1.06+Vector((0, .065, 0))], [.011, .002], 3, False)
    for i in range(3):
        a = rng.uniform(0, tau); d = Vector((sin(a), 0, cos(a)))*r*.93; tube('Ivory', [d+Vector((0, .024, 0)), d*1.09+Vector((0, .005, 0)), d*1.09-Vector((0, rng.uniform(.03, .07), 0))], [.012, .012, .004], 4)
def candelabra():
    for i in range(3):          # clawed tripod
        with at(yaw=i*tau/3+pi):
            tube('Wrought', spline([(0, .30, .02), (0, .27, .11), (0, .13, .2), (0, .045, .27), (0, .03, .325)], 3), [.026]*8+[.024, .024, .024, .028, .034], 6)
            tube('Wrought', spline([(0, .12, .205), (0, .17, .26), (0, .225, .235), (0, .21, .19), (0, .18, .205)], 2), [.016, .015, .014, .013, .012, .011, .01, .009, .006], 5)
            with at(0, .0, .325): ball('Orichalcum', .034, 6, .034)
    lathe('Wrought', [(.2, .012), (.235, .05), (.28, .065), (.32, .05), (.36, .03)], 8)
    lathe('Orichalcum', [(.34, .042), (.355, .052), (.37, .042)], 8)
    N = 20; tube('Wrought', [(0, .36+(1.02-.36)*i/N, 0) for i in range(N+1)], .034, 4, False, spin=.36)     # twisted bar
    for y, r in ((.72, .058), (1.02, .062)):
        lathe('Wrought', [(y-.035, .03), (y-.01, r), (y+.01, r), (y+.035, .03)], 8); lathe('Orichalcum', [(y-.008, r+.004), (y+.008, r+.004)], 8)
    tube('Wrought', [(0, 1.04+(1.50-1.04)*i/12, 0) for i in range(13)], .027, 4, False, spin=.36)
    for i in range(6):          # gothic cresting round the knop
        a = i*tau/6; d = Vector((sin(a), 0, cos(a))); tube('Wrought', [d*.05+Vector((0, 1.03, 0)), d*.10+Vector((0, 1.075, 0)), d*.085+Vector((0, 1.15, 0))], [.012, .013, .002], 4, False)
    with at(0, 1.52): pan(.095); candle(.27, .036)
    for i in range(4):
        with at(yaw=i*pi/2+.42):
            tube('Wrought', spline([(0, 1.02, .02), (0, .95, .13), (0, .98, .27), (0, 1.12, .36), (0, 1.25+.05*(i % 2), .365)], 3), .019, 6)
            tube('Wrought', spline([(0, 1.0, .29), (0, 1.09, .25), (0, 1.13, .19), (0, 1.09, .15), (0, 1.055, .18), (0, 1.075, .205)], 2), [.014]*6+[.013, .012, .011, .010, .008], 5)
            tube('Wrought', [(0, .955, .15), (0, .90, .165)], [.012, .002], 4, False)
            with at(0, .885, .165): lathe('Orichalcum', [(-.03, .002), (0, .015), (.025, .002)], 5, cap=(False, False))
            with at(0, 1.27+.05*(i % 2), .365): pan(.085); candle((.2, .165, .22, .135)[i], .034)

# ---------------------------------------------------------------- 5 bell archway
def archway():
    for s in (-1, 1):
        with at(s*.93, 0, 0): block('Dressed', .74, .24, .9, .04, .014)
        with at(s*.925, .24, 0): block('Dressed', .62, .16, .76, .035, .01)
        y = .4
        for j in range(6):
            h = 1.62/6
            if j % 2 == 0:
                with at(s*.92, y, 0, rng.uniform(-.015, .015)): block('Ashlar', .5, h-.008, .62, .028, .012)
            else:
                k = .3 if j % 4 == 1 else .2
                for x0, w in ((.67, k), (.67+k, .5-k)):
                    with at(s*(x0+w/2), y, 0): block('Ashlar', w-.008, h-.008, .62+rng.uniform(-.02, .03), .025, .01)
            y += h
        with at(s*.92, 2.02, 0): block('Dressed', .62, .13, .74, .035, .008)
        out('Ashlar', [(s*1.12, 2.15, -.25), (s*1.12, 2.15, .25), (s*1.12, 2.36, .25), (s*1.12, 2.36, -.25)], (0, 2.2, 0))
        with at(s*.9, 2.14, .30): lathe('Dressed', [(0, .09), (.05, .09), (.07, .05)], 8, cap=(False, True))
    for a in (0, pi):
        with at(yaw=a): pierced('Ashlar', 1.12, 2.15, 2.36, 3.28, .69, 2.15, 2.86, .25)
    # voussoirs and crescent keystone
    c = (.71**2-.67**2)/(2*.67); R0, R1 = .67+c, .67+c+.21; n = 5
    for s in (-1, 1):
        for j in range(n):
            e0, e1 = acos(min(1, c/R0)), acos(min(1, c/R1)); f0, f1 = j/n*.93, (j+1)/n*.93
            pt = lambda R, t: (s*(R*cos(t)-c), 2.15+R*sin(t))
            q = [pt(R0, e0*f0+.006), pt(R1, e1*f0+.006), pt(R1, e1*f1-.006), pt(R0, e0*f1-.006)]
            q = [(x+rng.uniform(-.006, .006), y+rng.uniform(-.006, .006)) for x, y in q]
            k = .31+rng.uniform(-.012, .012); plate('Dressed', q if s > 0 else q[::-1], -k, k, .022)
    plate('Dressed', [(-.075, 2.79), (0, 2.755), (.075, 2.79), (.135, 3.10), (-.135, 3.10)], -.36, .36, .025)
    for a in (0, pi):
        with at(0, 2.955, 0, yaw=a):
            with at(0, 0, .36): crescent('Orichalcum', .075, .025, 10)
    # gable copings and finial
    A = atan2(3.28-2.36, 1.12); L = 1.27/cos(A)
    for s in (-1, 1):
        for j in range(3):
            q = (L-.05)/3; m = .07+q*(j+.5)
            with at(s*m*cos(A), 3.27-m*sin(A), 0, roll=-s*A): block('Dressed', q-.012, .13, .66+(.08 if j == 2 else 0), .032, .01)
        with at(s*1.17, 2.40, 0): lathe('Dressed', [(0, .14), (.08, .14), (.12, .09), (.4, .012)], 4, pi/4, cap=(False, True))
    with at(0, 3.25, 0):
        block('Dressed', .3, .2, .7, .035, .006); lathe('Orichalcum', [(.19, .07), (.225, .075), (.25, .03), (.28, .028)], 6)
        with at(0, .275+.148): crescent('Orichalcum', .158, .045, 12)
    # yoke, straps and bell
    with at(0, 2.14, 0):
        block('Walnut', 1.5, .19, .22, .025, .008)
        plate('Walnut', [(-.3, .17), (.3, .17), (.24, .27), (.1, .34), (-.1, .34), (-.24, .27)], -.085, .085, .02)
        for x in (-.55, -.17, .17, .55):
            r = [[Vector((x+e, y, z)) for y, z in ((-.012, .122), (-.012, -.122), (.202, -.122), (.202, .122))] for e in (-.028, .028)]
            grid('Wrought', r, cyl=False)
            for q in r: out('Wrought', q, (x, .1, 0))
            for z in (-.125, .125):
                with at(x, .095, z, pitch=pi/2 if z > 0 else -pi/2): lathe('Orichalcum', [(-.01, .018), (.012, .012), (.016, .003)], 6, cap=(False, True))
    for a in (0, pi/2):
        with at(0, 2.055, 0, yaw=a): tube('Wrought', spline([(-.085, -.02, 0), (-.08, .06, 0), (0, .10, 0), (.08, .06, 0), (.085, -.02, 0)], 2), .02, 5, False)
    with at(0, 1.37, 0, roll=.05):
        prof = [(0, .345), (.012, .372), (.05, .368), (.10, .325), (.2, .275), (.34, .24), (.48, .222), (.58, .19), (.645, .12), (.665, .04)]
        lathe('Bronze', prof, 16, cap=(False, True)); lathe('Bronze', [(.56, .15), (.3, .21), (.1, .285), (0, .345)], 16, cap=(True, False))
        for y, r in ((.125, .318), (.455, .229), (.51, .219)): lathe('Orichalcum', [(y-.012, r), (y, r+.012), (y+.012, r-.002)], 16, cap=(False, False))
        for i in range(4):
            with at(yaw=i*pi/2+.35): 
                with at(0, .30, .247, pitch=-.12): crescent('Orichalcum', .062, .016, 8)
        tube('Wrought', [(0, .57, 0), (0, .08, 0)], .017, 5, False)
        with at(0, .02): ball('Wrought', .062, 8)
    rope = spline([(-.02, 1.35, .0), (.0, 1.2, .02), (.035, 1.0, .05), (.01, .8, .07), (.03, .62, .08)], 4)
    tube('Rope', rope, .021, 6, True, ridge=.16, spin=.5)
    for y, r, h in ((.66, .042, .05), (.94, .034, .04)):
        p = min(rope, key=lambda q: abs(q.y-y))
        with at(*p): lathe('Rope', [(-h/2, r*.6), (-h/5, r), (h/5, r), (h/2, r*.6)], 7, wob=.1)
    lathe_at = Vector((.03, .62, .08))
    with at(*lathe_at): lathe('Rope', [(-.13, .045), (-.05, .032), (.0, .024)], 8, wob=.18)
    # worn threshold and fallen stone
    for x, w in ((-.31, .5), (.24, .56)):
        with at(x, 0, rng.uniform(-.03, .03), rng.uniform(-.04, .04)): block('Dressed', w, .07, .66, .025, .012)
    for x, z, w, yaw in ((.5, .47, .26, .5), (-.55, -.44, .22, 2.)):
        with at(x, 0, z, yaw, roll=.06): block('Ashlar', w, .15, .18, .03, .015)
    with at(-1.02, 0, .52, 1.): rock('Porphyry', .26, .15, .2, sub=1)
    t = bvh()
    for x, z, r in ((-.62, .05, .28), (.35, -.1, .22), (1.02, .05, .24), (-.98, -.1, .2)): drape(t, (x, 5, z), r, drop=.45, lift=.05)
    for x, z, r in ((-1.15, .4, .18), (.95, .42, .2), (.72, -.4, .17), (-.8, -.42, .2)): drape(t, (x, 1.0, z), r, drop=.3)
    for s, y, r in ((-1, 1.05, .22), (1, .62, .24), (1, 1.75, .17)):
        drape(t, (s*.95, y, 3), r, (0, 0, -1), .035, drop=.25); drape(t, (s*.9, y+.15, -3), r, (0, 0, 1), .035, drop=.25)
    drape(t, (-3, .95, 0), .26, (1, 0, 0), .035, drop=.25); drape(t, (3, 1.3, .05), .28, (-1, 0, 0), .035, drop=.25)

# ---------------------------------------------------------------- 6 soul lantern post
def soul_lantern():
    """Hex lantern hung from the origin; 0.7 m from ring to drop finial."""
    with at(0, -.70):
        lathe('Wrought', [(0, .004), (.035, .024), (.055, .012), (.075, .05), (.10, .155), (.135, .165), (.145, .14)], 6)
        lathe('Orichalcum', [(.112, .168), (.128, .172)], 6)
        lathe('SoulGlass', [(.145, .125), (.44, .165)], 6, cap=(False, False))
        for a, b in zip(ring(.14, .138, 6), ring(.445, .178, 6)): tube('Wrought', [a, b], .013, 4, False)
        g, h = ring(.30, .153, 6), ring(.30, .153, 6)
        for k in range(6): tube('Wrought', [g[k-1], h[k]], .007, 3, False)
        lathe('Orichalcum', [(.435, .192), (.455, .196)], 6)
        lathe('Wrought', [(.452, .19), (.462, .222), (.475, .222), (.53, .12), (.575, .085), (.585, .10), (.6, .06), (.64, .02), (.66, .018)], 6)
        for a, d in zip(ring(.465, .215, 6), ring(.545, .228, 6)): tube('Wrought', [a, d], [.014, .002], 3, False)
        with at(0, .15): lathe('Wrought', [(0, .06), (.015, .06), (.03, .03)], 6); 
        with at(0, .175): flame('SoulFlame', .25, .066, 8, .75, .8)
        loop('Wrought', (0, .685, 0), .026, .008, 8, 4)
def lantern_post():
    bx = -.2
    with at(bx, 0, 0):
        lathe('Dressed', [(0, .30), (.09, .30), (.12, .27)], 8, pi/8, wob=.02)
        lathe('Wrought', [(.11, .225), (.17, .225), (.2, .18), (.27, .165), (.42, .10), (.46, .115), (.5, .115), (.54, .07)], 8, pi/8)
        lathe('Orichalcum', [(.465, .12), (.48, .126), (.495, .12)], 8, pi/8)
        for i in range(4):      # gothic toes
            with at(yaw=i*pi/2+pi/4): tube('Wrought', spline([(0, .33, .13), (0, .24, .19), (0, .15, .235), (0, .125, .275)], 2), [.02, .02, .021, .021, .022, .024, .026], 5)
    path = spline([(bx, .5, 0), (bx-.035, .85, .02), (bx+.045, 1.25, -.015), (bx-.045, 1.68, .02), (bx+.01, 2.1, 0), (bx+.0, 2.45, -.01), (bx+.07, 2.76, 0), (.04, 2.95, 0), (.2, 2.965, 0), (.295, 2.86, 0), (.285, 2.755, 0)], 4)
    N = len(path)-1; rad = lambda i: .058-.032*(i/N)**1.1
    tube('Wrought', path, [rad(i) for i in range(N+1)], 8, ridge=.13)
    for i, k in ((4, 1.55), (12, 1.6), (20, 1.65)):
        d = path[i+1]-path[i-1]; r = rad(i)*k
        with at(m=frame(path[i], d)): lathe('Wrought', [(-.04, r*.7), (-.015, r), (.015, r), (.04, r*.7)], 8); lathe('Orichalcum', [(-.008, r*1.05), (.008, r*1.05)], 8)
    # spear finial on the shoulder of the crook, curled brace beneath it
    with at(m=frame(path[25], (-.25, 1, 0))): lathe('Wrought', [(0, .03), (.06, .022), (.075, .042), (.09, .042), (.105, .02), (.16, .05), (.34, .002)], 6)
    tube('Wrought', spline([(bx+.02, 2.3, 0), (bx+.12, 2.42, 0), (bx+.2, 2.6, 0), (bx+.27, 2.74, 0), (bx+.34, 2.72, 0), (bx+.33, 2.65, 0), (bx+.285, 2.665, 0)], 3), [.02]*8+[.018, .017, .016, .015, .014, .013, .012, .011, .011, .010, .008], 5)
    tube('Wrought', spline([path[19], path[19]+Vector((-.1, .1, 0)), path[19]+Vector((-.13, .22, 0)), path[19]+Vector((-.07, .26, 0)), path[19]+Vector((-.06, .2, 0))], 2), [.017, .016, .015, .014, .013, .012, .011, .010, .007], 5)
    x, y = path[-1].x, path[-1].y
    loop('Wrought', (x, y-.015, 0), .026, .008, 8, 4, 'x'); loop('Wrought', (x, y-.052, 0), .024, .007, 8, 4, 'z')
    with at(x, y-.055, 0, yaw=.26, roll=.04): soul_lantern()
    # ivy: two stems wind up the post, leaves lie off them
    def climb(lo, hi, turns, ph, per):
        pts = []; steps = int(turns*8)
        for j in range(steps+1):
            f = lo+(hi-lo)*j/steps; i = min(int(f), N-1); p = path[i].lerp(path[i+1], f-i); d = (path[i+1]-path[i]).normalized()
            u = d.cross(Vector((0, 0, 1))).normalized(); w = d.cross(u); a = ph+turns*tau*j/steps; e = u*cos(a)+w*sin(a)
            q = p+e*(rad(f)*1.12+.012); pts.append(q)
            for _ in range(per if rng.random() < .85 else per-1):
                g = (e+Vector([rng.uniform(-.8, .8) for _ in range(3)])).normalized(); g = g if g.dot(e) > .2 else e
                leaf(q+g*.012+Vector((0, rng.uniform(-.04, .04), 0)), g, rng.uniform(.062, .1)*(1-.3*f/N))
        tube('Vine', pts, [.013*(1-.5*j/steps) for j in range(steps+1)], 4)
    climb(.0, 24, 4.6, .4, 3); climb(.5, 15, 2.6, 3.4, 2)
    for a, r0 in ((.9, .30), (2.6, .28), (-.5, .29), (4.2, .3)):        # runners over the foot
        d = Vector((sin(a), 0, cos(a))); pts = spline([Vector((bx, .5, 0))+d*.09, Vector((bx, .3, 0))+d*.18, Vector((bx, .15, 0))+d*.24, Vector((bx, .03, 0))+d*r0], 2)
        tube('Vine', pts, .010, 3, False)
        for p in pts[1:]: leaf(p+d*.012, d+Vector((0, .5, 0)), rng.uniform(.06, .09))
    for x0, l in ((path[27], .34), (path[30], .22), (path[22], .28)):          # trailing strands from the crook
        pts = [x0+Vector((.012*sin(j*1.3), -.02-l*j/4, .035+.008*cos(j))) for j in range(5)]; tube('Vine', [x0]+pts, .006, 3, False)
        for p in pts: leaf(p, (rng.uniform(-.6, .6), .1, 1), rng.uniform(.05, .075)); leaf(p, (rng.uniform(-.6, .6), .1, -1), rng.uniform(.05, .07))
    t = bvh()
    for a, r in ((.5, .13), (3.6, .14)): drape(t, (bx+.26*sin(a), .4, .26*cos(a)), r, drop=.2, lift=.03)

ASSETS = {'crypt_gothic_mausoleum_v4': mausoleum, 'crypt_headstone_cluster_v4': headstones, 'crypt_sarcophagus_v4': sarcophagus,
          'crypt_iron_candelabra_v4': candelabra, 'crypt_bell_archway_v4': archway, 'crypt_soul_lantern_post_v4': lantern_post}

# ---------------------------------------------------------------- proof sheet
def studio(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6; sc.cycles.sample_clamp_indirect = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = 'GPU'; sc.cycles.denoiser = 'OPTIX'
    except TypeError: pass          # no OptiX here: Cycles stays on the CPU
    print('CYCLES device', sc.cycles.device, prefs.compute_device_type)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Moonfall'); sc.world.use_nodes = True
    nt = sc.world.node_tree; bg = nt.nodes.get('Background') or nt.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.20, .22, .48, 1); bg.inputs[1].default_value = .6
    return sc
def lamp(kind, pos, target, power, col, size=1.):
    d = bpy.data.lights.new('Studio', kind); d.energy = power; d.color = col
    if kind == 'AREA': d.shape = 'DISK'; d.size = size
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o); o.location = bc(pos)
    if target: o.rotation_euler = (bc(target)-o.location).to_track_quat('-Z', 'Y').to_euler()
def plain(name, col, rough=.8, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    for k, v in (('Base Color', (*col, 1)), ('Roughness', rough), ('Emission Color', (*col, 1)), ('Emission Strength', emit)): p.inputs[k].default_value = v
    return m
def backdrop():
    prof = [(16, 0), (-9, 0), (-12, .5), (-14.5, 2.2), (-16, 5), (-17, 14)]; v = []; f = []
    for z, y in prof: v += [bc((x, y-.002, z)) for x in (-40, 40)]
    for i in range(len(prof)-1): f.append((2*i, 2*i+1, 2*i+3, 2*i+2))
    me = bpy.data.meshes.new('Cyc'); me.from_pydata(v, [], f); me.materials.append(plain('Cyc', (.040, .046, .105), .9))
    for p in me.polygons: p.use_smooth = True
    bpy.context.collection.objects.link(bpy.data.objects.new('Cyc', me))
def place(stem, x=0, z=0, yaw=0):
    """Round trip: the sheet shows the exported file, not the builder's mesh."""
    bpy.ops.import_scene.gltf(filepath=str(OUT/(stem+'.glb')))
    mat = Matrix.Translation(bc((x, 0, z))) @ Matrix.Rotation(yaw, 4, 'Z')
    for o in list(bpy.context.selected_objects):
        assert o.type != 'LIGHT', stem
        if not o.parent: o.matrix_world = mat @ o.matrix_world
def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam'); o = bpy.data.objects.new('Cam', d); bpy.context.collection.objects.link(o)
    d.lens = lens; o.location = bc(eye); o.rotation_euler = (bc(target)-o.location).to_track_quat('-Z', 'Y').to_euler(); sc.camera = o
def caption(text, x, z, m, size=.24):
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = 'CENTER'; c.materials.append(m)
    o = bpy.data.objects.new(text, c); bpy.context.collection.objects.link(o); o.location = bc((x, .006, z))
WARM, COOL, MAUVE = (1, .72, .46), (.34, .66, 1), (.62, .38, 1)
def lights(cx, cz, r):
    lamp('AREA', (cx-r*.9, r*1.15, cz+r*1.0), (cx, .8, cz), 58*r*r, WARM, r*.45)     # warm key
    lamp('AREA', (cx+r*1.0, r*.9, cz-r*.95), (cx, 1, cz), 85*r*r, COOL, r*.35)       # moonlit rim
    lamp('AREA', (cx-r*1.1, r*.7, cz-r*.8), (cx, 1, cz), 34*r*r, MAUVE, r*.35)
LAYOUT = {  # stem: x, z, yaw, caption, caption z
    'crypt_bell_archway_v4': (-4.55, -2.9, .30, 'BELL ARCHWAY', -1.85), 'crypt_gothic_mausoleum_v4': (0, -3.0, .22, 'GOTHIC MAUSOLEUM', -1.1),
    'crypt_soul_lantern_post_v4': (4.3, -2.9, -.1, 'SOUL LANTERN POST', -2.1), 'crypt_headstone_cluster_v4': (-3.35, 1.7, .15, 'HEADSTONE CLUSTER', 3.0),
    'crypt_sarcophagus_v4': (.35, 1.8, .22, 'ORACLE SARCOPHAGUS', 3.0), 'crypt_iron_candelabra_v4': (3.35, 1.8, .1, 'IRON CANDELABRA', 3.0)}
def proof():
    sc = studio(1600, 900); backdrop(); ink = plain('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, x, tz, ink)
    lights(0, -1, 10)
    camera(sc, (0, 6.6, 16.6), (0, 1.02, -.9), 50)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
VIEW = {'crypt_gothic_mausoleum_v4': (3.2, 1.8), 'crypt_headstone_cluster_v4': (1.75, .75), 'crypt_sarcophagus_v4': (1.7, .55),
        'crypt_iron_candelabra_v4': (1.55, 1.0), 'crypt_bell_archway_v4': (3.1, 1.85), 'crypt_soul_lantern_post_v4': (2.5, 1.6)}
def closeups(folder, names):
    Path(folder).mkdir(parents=True, exist_ok=True)
    for s in names:
        r, y = VIEW[s]
        for tag, a, up in (('a', .42, .75), ('b', pi+.6, .75)):
            sc = studio(1000, 1000); backdrop(); place(s)
            if 'backfaces' in sys.argv:
                for m in bpy.data.materials:
                    nt = m.node_tree; o = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None) if nt else None
                    if not o or m.name.startswith(('Ivy', 'SoulGlass', 'Cyc')): continue
                    g, e, x = (nt.nodes.new('ShaderNode'+k) for k in ('NewGeometry', 'Emission', 'MixShader'))
                    e.inputs[0].default_value = (1, 0, 0, 1); e.inputs[1].default_value = 4
                    nt.links.new(g.outputs['Backfacing'], x.inputs[0]); nt.links.new(o.inputs[0].links[0].from_socket, x.inputs[1])
                    nt.links.new(e.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0])
            lights(0, 0, 5); camera(sc, (sin(a)*r*2.4, y+r*up, cos(a)*r*2.4), (0, y, 0), 48)
            sc.render.filepath = str(Path(folder)/f'{s}_{tag}.png'); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    words = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    opt = dict(w.split('=', 1) for w in words if '=' in w); names = opt['only'].split(',') if 'only' in opt else list(ASSETS)
    whole = not {'build', 'proof'} & set(words) and 'closeups' not in opt
    try:
        if whole or 'build' in words:
            OUT.mkdir(parents=True, exist_ok=True); bpy.ops.wm.read_factory_settings(use_empty=True)
            for s in names: rng.seed(s); ASSETS[s](); export(s)
        if 'closeups' in opt: closeups(opt['closeups'], names)
        if whole or 'proof' in words: proof()
        print('PACK DONE')
    except Exception:
        traceback.print_exc(); sys.exit(1)
