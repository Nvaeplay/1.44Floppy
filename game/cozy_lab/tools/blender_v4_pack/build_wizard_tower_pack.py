"""Phase 7 asset pack, sheet 35: Wizard Tower and Sanctuary Wardrobe interiors.

  blender --background --factory-startup --python build_wizard_tower_pack.py -- [build] [proof] [only=stem,...] [closeups=DIR]

No arguments: build all six GLBs, then render the proof sheet from the exported files.
Geometry is written in Godot metres (Y up, front = +Z); only finish() changes axes.
"""
import bpy, bmesh, sys, random, math
import numpy as np
from math import sin, cos, pi, tau, sqrt, acos, atan2
from pathlib import Path
from contextlib import contextmanager
from mathutils import Vector, Matrix

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
TEX = LAB.parent/'province/assets/textures'
OUT = LAB/'assets/models_v4_pack/wizard_tower'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_35_wizard_tower.png'
BUDGET = (700, 4200)

# name: texture, tint, metallic, roughness, emission, metres per texture tile (u, v), smoothing angle
MATS = {
    'Ashlar':     ('castle_brick', 'ffffff', 0, .78, 0, (1.6, 1.6), 50),
    'Cornice':    ('trim_stone', 'ffffff', 0, .65, 0, (1.6, 1.6), 50),
    'Dressed':    ('@dressed', 'ffffff', 0, .7, 0, (1, 1), 45),
    'Cobble':     ('mossy_cobble', 'ffffff', 0, .84, 0, (1.5, 1.5), 50),
    'Obsidian':   ('obsidian_tech', 'ffffff', .25, .38, 0, (.9, .9), 30),
    'Walnut':     ('@walnut', 'ffffff', 0, .6, 0, (.36, 1.3), 40),
    'WalnutDark': ('@walnut', '9a8894', 0, .68, 0, (.36, 1.3), 40),
    'Wrought':    (None, '281839', .7, .39, 0, (1, 1), 45),
    'Orichalcum': (None, 'ffb335', .68, .33, .22, (1, 1), 45),
    'Brass':      (None, 'd99434', .75, .36, .08, (1, 1), 45),
    'Copper':     (None, 'd8693a', .75, .34, .06, (1, 1), 50),
    'Onyx':       (None, '19132c', .15, .55, 0, (1, 1), 40),
    'Wine':       (None, 'ac1637', 0, .89, 0, (1, 1), 65),
    'Ultramarine':(None, '243996', .0, .8, 0, (1, 1), 65),
    'Plum':       (None, '6a2a9c', 0, .85, 0, (1, 1), 65),
    'PlumDeep':   (None, '3d1a68', 0, .9, 0, (1, 1), 65),
    'Jade':       (None, '157574', 0, .8, 0, (1, 1), 65),
    'Leaf':       (None, '3c8a4c', 0, .85, 0, (1, 1), 30),
    'Sage':       (None, '7fa86a', 0, .85, 0, (1, 1), 30),
    'Lavender':   (None, '9a6fe0', 0, .8, .1, (1, 1), 30),
    'Rope':       (None, '9a7040', 0, .95, 0, (1, 1), 60),
    'Parchment':  (None, 'e6cb98', 0, .85, 0, (1, 1), 40),
    'Wax':        (None, 'f0dcb8', 0, .6, .12, (1, 1), 60),
    'Char':       (None, '1d1420', 0, .95, 0, (1, 1), 40),
    # Emissive, kept deep enough that AgX and Godot's tonemapper hold the hue.
    'RuneCyan':   (None, '18c4ee', .05, .3, 1.5, (1, 1), 25),
    'CyanDeep':   (None, '0c6fc0', .05, .25, .8, (1, 1), 25),
    'GoldGlow':   (None, 'ffa62e', 0, .3, 1.7, (1, 1), 25),
    'GoldDeep':   (None, 'e87a12', 0, .3, 1.0, (1, 1), 25),
    'MirrorGlow': (None, 'ffbe58', 0, .12, .75, (1, 1), 30),
    'MirrorLit':  (None, 'fff0c4', 0, .12, 1.7, (1, 1), 30),
    'Starlight':  (None, 'a8d8ff', 0, .2, 1.6, (1, 1), 60),
    'Flame':      (None, 'ff8210', 0, .5, 2.2, (1, 1), 60),
    'EmberGlow':  (None, 'ff3d00', 0, .52, 1.5, (1, 1), 30),
    'Brew':       (None, '0fae58', 0, .2, .9, (1, 1), 60),
    'BrewLit':    (None, '58f07c', 0, .2, 1.2, (1, 1), 60),
    'PotRose':    (None, 'e8186a', 0, .18, .7, (1, 1), 60),
    'PaneBlue':   (None, '1636c4', 0, .2, .85, (1, 1), 20),
    'PaneNight':  (None, '0e1860', 0, .2, .8, (1, 1), 20),
    'PaneAmethyst':(None, '7418dc', 0, .2, .8, (1, 1), 20),
    'PaneEmerald':(None, '078a48', 0, .2, .8, (1, 1), 20),
}
rng = random.Random(3500)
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
def maps(tex):
    """Albedo plus the relief derived from it, as v3 does, both at 256 px."""
    hit = bpy.data.images.get(tex+'_relief')
    if hit: return bpy.data.images[tex+'_albedo'], hit
    if tex == '@walnut':      # the clean light board, mirrored to tile, graded from violet to warm walnut
        t = pixels('plank_wood')[90:512, 264:332, :3]
        t = t[np.linspace(0, t.shape[0]-1, 128).astype(int)][:, np.linspace(0, t.shape[1]-1, 128).astype(int)]
        t = np.concatenate([t, t[:, ::-1]], 1); t = np.concatenate([t, t[::-1]], 0)
        px = np.ones((256, 256, 4), 'f'); px[:, :, :3] = np.clip((t-.06)*np.array([1.36, 1.16, .84], 'f'), 0, 1)
    elif tex == '@dressed':   # the face of one trim block, mirrored to tile
        t = pixels('trim_stone')[272:372, 100:228, :3]; t = np.concatenate([t, t[:, ::-1]], 1); t = np.concatenate([t, t[::-1]], 0)
        px = np.ones((256, 256, 4), 'f'); px[:, :, :3] = t[np.linspace(0, t.shape[0]-1, 256).astype(int)]
    else: px = pixels(tex).reshape(256, 2, 256, 2, 4).mean((1, 3))
    alb = bake(tex+'_albedo', px)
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
        a = nt.nodes.new('ShaderNodeTexImage'); a.image = alb; src = a.outputs[0]
        if tint != 'ffffff':  # exported as baseColorFactor
            x = nt.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs[0].default_value = 1
            nt.links.new(src, x.inputs[6]); x.inputs[7].default_value = rgb; src = x.outputs[2]
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = rel
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(src, p.inputs['Base Color'])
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
def newell(pts):
    n = Vector()
    for i in range(len(pts)): n += pts[i-1].cross(pts[i])
    return n
AXES = {'y': ((2, 1), (0, 2), (0, 1)), 'x': ((2, 1), (2, 0), (1, 0)), 'z': ((1, 2), (0, 2), (0, 1))}
def face(m, pts, uv=None, off=(0, 0), grain='y'):
    pts = [Vector(p) for p in pts]; n = newell(pts)
    if n.length < 1e-9: return
    if uv is None:
        su, sv = MATS[m][5]; k = max(range(3), key=lambda j: abs(n[j])); a, b = AXES[grain][k]
        uv = [(p[a]/su+off[0], p[b]/sv+off[1]) for p in pts]
    faces.append((m, [XF[-1] @ p for p in pts], uv))
def out(m, pts, c, uv=None, off=(0, 0), grain='y'):
    """face() wound so that it looks away from c."""
    pts = [Vector(p) for p in pts]
    if newell(pts).dot(sum(pts, Vector())/len(pts)-Vector(c)) < 0:
        pts.reverse(); uv = uv[::-1] if uv else None
    face(m, pts, uv, off, grain)
def roff(): return rng.random(), rng.random()

CELLS = {  # one stone of each texture, in percent (left, right, top, bottom)
    'Cornice': [(2, 32, 1, 23), (36, 66, 1, 23), (15, 50, 26, 48), (53, 81, 26, 48), (23, 51, 51, 73), (54, 96, 51, 73), (19, 54, 76, 98), (56, 87, 76, 98)],
    'Ashlar': [(28, 49, 2, 11), (53, 78, 2, 11), (13, 34, 13, 23), (37, 55, 13, 23), (28, 53, 38, 47), (56, 80, 38, 47), (35, 62, 76, 85)],
}
def bx(m, x, y, z, w, h, d, bev=.012):
    """Bar on y with its four long edges chamfered (28 triangles; 12 with bev=0). Grain runs lengthwise."""
    D = (w, h, d); L = max(range(3), key=lambda k: D[k]); i, j = [k for k in range(3) if k != L]
    c = Vector((x, y+h/2, z)); a, b = D[i]/2, D[j]/2; o = roff(); g = 'xyz'[L]
    P = [(a, -b+bev), (a, b-bev), (a-bev, b), (-a+bev, b), (-a, b-bev), (-a, -b+bev), (-a+bev, -b), (a-bev, -b)] if bev else [(a, -b), (a, b), (-a, b), (-a, -b)]
    def row(s):
        r = []
        for u, v in P: q = Vector(c); q[L] += s*D[L]/2; q[i] += u; q[j] += v; r.append(q)
        return r
    A, B = row(-1), row(1)
    for k in range(len(P)): out(m, [A[k-1], A[k], B[k], B[k-1]], c, None, o, g)
    out(m, A, c, None, o, g); out(m, B, c, None, o, g)
def stone(m, x, y, z, w, h, d, yaw=0, bev=.022, jit=.007):
    """Chamfered, slightly irregular quarried block wearing one stone of its texture. 44 triangles."""
    with at(x, y, z, yaw):
        c = Vector((0, h/2, 0)); half = Vector((w/2, h/2, d/2)); S = (-1, 1); P = {}
        rect = rng.choice(CELLS[m]) if m in CELLS else None; off = roff()
        for s in [(a, b, e) for a in S for b in S for e in S]:
            q = Vector([rng.uniform(-jit, jit) for _ in range(3)]); q.y = 0 if s[1] < 0 else q.y
            b = bev*rng.uniform(.8, 1.35)
            for k in range(3): P[s, k] = c+q+Vector([s[j]*(half[j]-(0 if j == k else b)) for j in range(3)])
        def emit(pts):
            uv = None
            if rect:
                n = newell(pts); i, j = AXES['y'][max(range(3), key=lambda j: abs(n[j]))]
                f = lambda p, a: min(1, max(0, .5+(p[a]-c[a])/(2*half[a])))
                uv = [((rect[0]+(rect[1]-rect[0])*f(p, i))/100, 1-(rect[3]-(rect[3]-rect[2])*f(p, j))/100) for p in pts]
            out(m, pts, c, uv, off)
        for k in range(3):
            i, j = [a for a in range(3) if a != k]
            def key(sk, si, sj): t = [0]*3; t[k] = sk; t[i] = si; t[j] = sj; return tuple(t)
            for s in S: emit([P[key(s, a, b), k] for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            for a in S:
                for b in S: emit([P[key(-1, a, b), i], P[key(1, a, b), i], P[key(1, a, b), j], P[key(-1, a, b), j]])
        for s in [(a, b, e) for a in S for b in S for e in S]: emit([P[s, 0], P[s, 1], P[s, 2]])
def grid(m, rows, closed=True, cyl=True, off=None):
    """Skin consecutive rows, each counter-clockwise from above when stacked upward."""
    su, sv = MATS[m][5]; n = len(rows[0]); u0, v = off or roff(); mid = rows[len(rows)//2]
    per = max(sum((mid[k]-mid[k-1]).length for k in range(n)), .01); reps = max(1, round(per/su))
    for a, b in zip(rows, rows[1:]):
        dv = max((a[k]-b[k]).length for k in range(0, n, max(1, n//4)))/sv
        for k in range(n if closed else n-1):
            q = (k+1) % n
            face(m, [a[k], a[q], b[q], b[k]], [(u0+k/n*reps, v), (u0+(k+1)/n*reps, v), (u0+(k+1)/n*reps, v+dv), (u0+k/n*reps, v+dv)] if cyl else None)
        v += dv
def ring(y, r, n, turn=0, sx=1, sz=1): return [Vector((r*sx*sin(a*tau/n+turn), y, r*sz*cos(a*tau/n+turn))) for a in range(n)]
def lathe(m, prof, n=10, turn=0, cap=(True, True), sx=1, sz=1):
    rows = [ring(y, max(r, 1e-4), n, turn, sx, sz) for y, r in prof]
    grid(m, rows)
    if cap[0] and prof[0][1] > .002: face(m, rows[0][::-1])
    if cap[1] and prof[-1][1] > .002: face(m, rows[-1])
def lat(m, x, y, z, prof, n=8, **k):
    with at(x, y, z): lathe(m, prof, n, **k)
def tube(m, pts, r, n=5, loop=False, cap=True, up=None):
    pts = [Vector(p) for p in pts]; N = len(pts); R = r if isinstance(r, (list, tuple)) else [r]*N
    u = Vector(up) if up else None; rows = []
    for i, p in enumerate(pts):
        t = (pts[(i+1) % N]-pts[i-1] if loop else pts[min(i+1, N-1)]-pts[max(i-1, 0)]).normalized()
        u = (u-t*u.dot(t)).normalized() if u else t.orthogonal().normalized()
        w = t.cross(u); rows.append([p+(u*cos(k*tau/n+pi/n)+w*sin(k*tau/n+pi/n))*R[i] for k in range(n)])
    if loop: rows.append(rows[0])
    grid(m, rows)
    if cap and not loop:
        if R[0] > .002: face(m, rows[0][::-1])
        if R[-1] > .002: face(m, rows[-1])
def hoop(m, R, r, N=20, n=4):
    tube(m, [(R*sin(k*tau/N), 0, R*cos(k*tau/N)) for k in range(N)], r, n, loop=True, up=(0, 1, 0))
def curve(P, k=4):
    """Catmull-Rom through P."""
    P = [Vector(p) for p in P]; Q = [2*P[0]-P[1]]+P+[2*P[-1]-P[-2]]; res = []
    for i in range(1, len(Q)-2):
        a, b, c, d = Q[i-1:i+3]
        for j in range(k):
            t = j/k; res.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return res+[P[-1]]
def prism(m, outline, z0, z1, bev=0, back=True, grain='y'):
    """Extrude a 2-D outline along Z; the front (and back) rim is chamfered by bev."""
    P = [Vector(p) for p in outline]; n = len(P); o = roff()
    if sum(P[i-1].x*P[i].y-P[i].x*P[i-1].y for i in range(n)) < 0: P.reverse()
    I = []
    for i in range(n):
        e, f = (P[i]-P[i-1]).normalized(), (P[(i+1) % n]-P[i]).normalized()
        a, b = Vector((-e.y, e.x)), Vector((-f.y, f.x)); I.append(P[i]+(a+b)*bev/max(.45, 1+a.dot(b)))
    L = [([Vector((p.x, p.y, z)) for p in q]) for q, z in ([(I, z0), (P, z0+bev), (P, z1-bev), (I, z1)] if bev and back else [(P, z0), (P, z1-bev), (I, z1)] if bev else [(P, z0), (P, z1)])]
    for A, B in zip(L, L[1:]):
        for i in range(n): face(m, [A[i-1], A[i], B[i], B[i-1]], None, o, grain)
    face(m, L[-1], None, o, grain)
    if back: face(m, L[0][::-1], None, o, grain)
def voussoir(m, q, z0, z1, bev=.02):
    """Arch stone: outline (inner a, outer a, outer b, inner b), wearing one stone of its texture."""
    P = [Vector(p) for p in q]; uv = [(0, 0), (1, 0), (1, 1), (0, 1)]
    if sum(P[i-1].x*P[i].y-P[i].x*P[i-1].y for i in range(4)) < 0: P.reverse(); uv.reverse()
    r = rng.choice(CELLS[m]); U = lambda s, t: ((r[0]+(r[1]-r[0])*s)/100, 1-(r[3]-(r[3]-r[2])*t)/100)
    c = sum(P, Vector((0, 0)))/4; I = [p+(c-p).normalized()*bev*1.4 for p in P]
    L = [[(p.x, p.y, z) for p in o] for o, z in ((I, z0), (P, z0+bev), (P, z1-bev), (I, z1))]
    sq = lambda f: [U(*(.5+(a-.5)*f for a in w)) for w in uv]
    W = [sq(.86), sq(1), sq(1), sq(.86)]
    for k in range(3):
        for i in range(4):
            w = [W[k][i-1], W[k][i], W[k+1][i], W[k+1][i-1]] if k != 1 else [U(0, 0), U(1, 0), U(1, 1), U(0, 1)]
            face(m, [L[k][i-1], L[k][i], L[k+1][i], L[k+1][i-1]], w)
    face(m, L[3], W[3]); face(m, L[0][::-1], W[0][::-1])
def ico(sub):
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1)
    v = [q.co.copy() for q in b.verts]; f = [[q.index for q in p.verts] for p in b.faces]; b.free()
    return v, f
ICO = {k: ico(k) for k in (1, 2)}
def ball(m, x, y, z, r, sub=1, sy=1):
    v, f = ICO[sub]
    for t in f: out(m, [(x+v[i].x*r, y+v[i].y*r*sy, z+v[i].z*r) for i in t], (x, y, z))

# ---------------------------------------------------------------- motifs
def crescent(r, turn=0, n=9, cx=0, cy=0):
    """Outline of a moon whose mouth opens along turn."""
    d, q = .38, .80; t = acos((1-q*q+d*d)/(2*d)); s = atan2(sin(t), cos(t)-d); P = []
    for i in range(n+1): a = t+(tau-2*t)*i/n; P.append((cos(a), sin(a)))
    for i in range(1, n): a = tau-s-(tau-2*s)*i/n; P.append((d+q*cos(a), q*sin(a)))
    return [(cx+r*(x*cos(turn)-y*sin(turn)), cy+r*(x*sin(turn)+y*cos(turn))) for x, y in P]
def moon(m, x, y, z, r, turn=0, th=.03, n=9, bev=None):
    """Solid crescent, built as strips so the horns stay sharp. Ridged faces unless bev=0."""
    P = [Vector((*p, z)) for p in crescent(r, turn, n, x, y)]; A = P[:n+1]; B = [P[0]]+P[n+1:][::-1]+[P[n]]
    c = Vector((x, y, z)); h = Vector((0, 0, th/2)); e = h if bev == 0 else h*.45
    for i in range(n):
        mid = (A[i]+A[i+1]+B[i]+B[i+1])/4
        for sg in (1, -1):
            if bev == 0: out(m, [A[i]+h*sg, A[i+1]+h*sg, B[i+1]+h*sg, B[i]+h*sg], mid)
            else:
                C, D = (A[i]+B[i])/2+(h if 0 < i else e)*sg, (A[i+1]+B[i+1])/2+(h if i+1 < n else e)*sg
                out(m, [A[i]+e*sg, A[i+1]+e*sg, D, C], mid); out(m, [C, D, B[i+1]+e*sg, B[i]+e*sg], mid)
        out(m, [A[i]-e, A[i+1]-e, A[i+1]+e, A[i]+e], mid); out(m, [B[i]-e, B[i+1]-e, B[i+1]+e, B[i]+e], mid)
def starline(r, k=5, waist=.45, turn=0, cx=0, cy=0):
    return [(cx+r*(waist if i % 2 else 1)*sin(i*pi/k+turn), cy+r*(waist if i % 2 else 1)*cos(i*pi/k+turn)) for i in range(2*k)]
def star(m, x, y, z, r, th=.012, k=5, waist=.45, turn=0):
    """Faceted star: both faces rise to a centre point."""
    P = starline(r, k, waist, turn, x, y)
    for s in (1, -1):
        for i in range(2*k): out(m, [(*P[i-1], z), (*P[i], z), (x, y, z+s*th)], (x, y, z-s*r))
def gem(m, x, y, z, r, up, dn, n=6, m2=None):
    A = [Vector((x, y, z))+p for p in ring(0, r, n)]
    for i in range(n):
        q = (i+1) % n
        face(m2 if m2 and i % 2 else m, [A[i], A[q], (x, y+up, z)]); face(m if m2 and i % 2 else m2 or m, [A[q], A[i], (x, y-dn, z)])
GLYPHS = [[(0, 0, 0, 4), (0, 4, 2, 3), (2, 3, 0, 2)], [(1, 0, 1, 4), (1, 3, 2, 4), (1, 2, 0, 3)], [(0, 0, 0, 3), (0, 3, 2, 3), (2, 3, 2, 1)],
          [(0, 4, 2, 2), (2, 2, 0, 0), (0, 2, 1, 2)], [(0, 0, 2, 4), (0, 4, 2, 0)], [(1, 0, 1, 4), (0, 1, 1, 0), (2, 1, 1, 0)], [(0, 1, 1, 4), (1, 4, 2, 1), (0, 1, 2, 1)]]
def glyph(k, x, y, s, w=.007, m='RuneCyan', z=.005):
    """Half rune, half circuit trace, on the local XY plane."""
    for a, b, c, d in GLYPHS[k % len(GLYPHS)]:
        p, q = Vector((x+(a-1)*s/4, y+b*s/4-s/2, z)), Vector((x+(c-1)*s/4, y+d*s/4-s/2, z))
        t = (q-p).normalized()*w; n = Vector((-t.y, t.x, 0)); p -= t*.7; q += t*.7
        face(m, [p-n, q-n, q+n, p+n])
def annulus(m, y, r0, r1, n=24):
    a, b = ring(y, r1, n), ring(y, r0, n)
    for k in range(n): face(m, [a[k-1], a[k], b[k], b[k-1]])
def candle(x, y, z, h, r=.022):
    with at(x, y, z):
        lathe('Wax', [(0, r*1.25), (.012, r), (h, r*.92)], 6)
        lathe('Flame', [(h+.006, .004), (h+.024, .0125), (h+.062, 0)], 5)
def flame(x, y, z, h, r, lean=0, m='Flame'):
    with at(x, y, z, rng.random()*6, 0, lean): lathe(m, [(0, r*.55), (h*.22, r), (h*.55, r*.6), (h, 0)], 5)
def flask(x, y, z, s, kind, m):
    """Glowing potion bottle; the liquid is the body itself."""
    with at(x, y, z, rng.random()*2):
        P = {'round': [(0, .05), (.03, .085), (.09, .10), (.15, .075), (.18, .032), (.235, .03)],
             'cone': [(0, .095), (.02, .1), (.14, .045), (.17, .028), (.24, .027)],
             'tall': [(0, .05), (.015, .056), (.19, .056), (.225, .026), (.27, .025)]}[kind]
        lathe(m, [(a*s, b*s) for a, b in P[:-1]], 6, cap=(True, False))
        a, b = P[-2]; h = P[-1][0]
        lathe('Orichalcum', [(a*s, b*1.35*s), ((a+.02)*s, b*1.35*s)], 5)
        lathe('Rope', [((a+.02)*s, b*s), ((h+.02)*s, b*1.15*s)], 5, cap=(False, True))
def herbs(x, y, z, L, m, n=9, bloom=None):
    """Bundle hung head-down from y."""
    with at(x, y, z, rng.random()*3):
        tube('Rope', [(0, .05, 0), (0, -.03, 0)], .005, 3, cap=False)
        lathe('Rope', [(-.065, .02), (-.02, .022)], 5, cap=(False, True))
        for i in range(n):
            a = i*2.4; r = .03+.075*((i % 3)+.4)/2.4; l = L*rng.uniform(.75, 1)
            d = Vector((cos(a), 0, sin(a))); s = Vector((-sin(a), 0, cos(a)))*.026
            p, q, e = Vector((0, -.05, 0))+d*.01, d*r+Vector((0, -.05-l*.55, 0)), d*r*1.25+Vector((0, -.05-l, 0))
            mm = bloom if bloom and i % 3 == 0 else m
            face(mm, [p, q-s, e]); face(mm, [p, e, q+s])
            if bloom and i % 3 == 0: gem(bloom, *e, .02, .03, .03, 4)
def book(x, y, z, w, h, d, m, yaw=0):
    with at(x, y, z, yaw):
        bx('Parchment', .004, h*.14, 0, w-.012, h*.72, d-.018, 0)
        for b in (0, h*.86): bx(m, 0, b, 0, w, h*.14, d, 0)
        bx(m, -w/2, 0, 0, .012, h, d, 0)
def hat(m, r=.17, h=.34, bend=1, band='Orichalcum'):
    """Pointed hat standing on its brim; radius r."""
    n = 8; rows = []
    brim = [ring(.012+.012*(k == 1), q, n) for k, q in enumerate((r*.55, r))]
    for i, p in enumerate(brim[1]): p.y += .012*sin(i*tau/n*2)
    grid(m, brim[:2])
    for t in (0, .13, .42, .7, .9, 1):
        c = Vector((bend*.42*h*max(0, t-.5)**1.6*1.6, .024+h*t*(1-.10*t), 0)); q = r*.56*(1-t)**.9 if t < 1 else 1e-4
        rows.append([c+v for v in ring(0, q, n)])
    grid(m, [brim[1], rows[0]]); grid(m, rows[1:])
    lathe(band, [(.024, r*.575), (.024+h*.13, r*.525)], n, cap=(False, False))
    star(band, 0, .024+h*.27, r*.47, .032, .01, 5)

# ---------------------------------------------------------------- export
def bc(p): return Vector((p.x, -p.z, p.y))
def finish(name):
    for _, q, _ in faces:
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
    bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4)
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
    o = finish(name); o.data.calc_loop_triangles(); tris = len(o.data.loop_triangles); d = o.dimensions
    print(f'BUILT {name} tris={tris} size={d.x:.2f}x{d.z:.2f}x{d.y:.2f} (w,h,d)', end=' ')
    assert BUDGET[0] <= tris <= BUDGET[1] or 'loose' in sys.argv, f'{name}: {tris} triangles'
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    path = OUT/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_apply=True,
        export_lights=False, export_cameras=False, export_animations=False, export_yup=True,
        export_materials='EXPORT', export_image_format='JPEG', export_image_quality=88)
    print(f'bytes={path.stat().st_size}')
    bpy.data.objects.remove(o, do_unlink=True)

# ---------------------------------------------------------------- 1 enchanting anvil
def anvil():
    t8 = pi/8
    for k in range(8):                                     # settled plinth stones between gold clasps
        a = k*pi/4
        stone('Cornice', .565*sin(a), 0, .565*cos(a), .46, .13, .2, a, .02, .004)
    lathe('Obsidian', [(.05, .54), (.15, .56), (.18, .53), (.25, .50), (.27, .44)], 8, t8)
    lathe('Orichalcum', [(.142, .575), (.172, .575), (.182, .55)], 8, t8, (True, False))
    lathe('Obsidian', [(.26, .37), (.33, .33), (.40, .245), (.52, .225), (.62, .28), (.70, .36)], 8, t8, (False, False))
    lathe('Orichalcum', [(.265, .39), (.30, .375), (.31, .35)], 8, t8, (False, False))
    lathe('Orichalcum', [(.435, .252), (.45, .27), (.475, .27), (.49, .247)], 8, t8, (False, False))
    for k in range(4):                                     # gold ribs that grow into the table
        a = k*pi/2+pi/4; P = lambda r, y: (r*sin(a), y, r*cos(a))
        tube('Orichalcum', curve([P(.52, .27), P(.36, .34), P(.262, .46), P(.31, .62), P(.42, .72)], 3), [.03, .03, .028, .026, .024, .022, .022, .022, .022, .022, .022, .022, .02], 5)
        ball('Orichalcum', *P(.545, .275), .042)
    for k in range(8):                                     # lit runes on the sloped foot and the waist
        a = k*pi/4
        with at(.525*sin(a), 0, .525*cos(a), a):
            with at(0, .217, -.03, 0, -.42): glyph(k, 0, 0, .052, .0055, z=.006)
    for k in (0, 1, 2, 3):
        with at(m=Matrix.Rotation(k*pi/2, 4, 'Y')):
            with at(0, .57, .245, 0, .42): glyph(k+2, 0, 0, .085, .0065, z=.008)
    # Anvil table: square heel to the left, drawn horn to the right.
    half = [(0, .34), (.27, .34), (.36, .25), (.46, .17), (.60, .085), (.70, .02)]
    left = [(-.27, .34), (-.36, .25), (-.42, .2), (-.66, .2), (-.70, .15)]
    line = half+[(x, -z) for x, z in half[::-1]]+[(x, -z) for x, z in left]+[(x, z) for x, z in left[::-1]]
    row = lambda y, sx, sz: [Vector((x*sx, y, z*sz)) for x, z in line]
    T = [row(.665, .50, .84), row(.745, .84, .95), row(.785, .985, 1), row(.845, 1, 1), row(.86, .982, .96)]
    grid('Obsidian', T, cyl=False); face('Obsidian', T[-1]); face('Obsidian', T[0][::-1])
    G = [row(.795, .985, 1), row(.80, 1.012, 1.03), row(.825, 1.012, 1.03), row(.83, .99, 1)]
    grid('Orichalcum', G)
    y = .8635
    annulus('Orichalcum', y, .300, .318, 32); annulus('RuneCyan', y+.001, .272, .284, 32)
    annulus('Onyx', y, .172, .272, 24); annulus('RuneCyan', y+.001, .160, .172, 24); annulus('Orichalcum', y, .135, .148, 16)
    for k in range(10):
        a = k*tau/10
        with at(.222*sin(a), y+.001, .222*cos(a), a, -pi/2): glyph(k*3+1, 0, 0, .066, .0055, z=.002)
    with at(0, y+.002, 0, 0, -pi/2):
        for k in range(8):
            a = k*pi/4; p = lambda r, t: (r*sin(t), r*cos(t), 0)
            face('RuneCyan' if k % 2 else 'CyanDeep', [p(.125, a), p(.045, a-pi/8), (0, 0, 0), p(.045, a+pi/8)][::-1])
        for s in (-1, 1):
            glyph(3 if s < 0 else 5, .485*s, 0, .11, .007, z=.001)
            tri = [(.40*s, .05, 0), (.40*s, -.05, 0), (.37*s, 0, 0)]; face('RuneCyan', tri if s < 0 else tri[::-1])
    for k in range(4):                                     # claws cradling the staff focus
        a = k*pi/2+pi/4; P = lambda r, h: (r*sin(a), h, r*cos(a))
        tube('Orichalcum', curve([P(.145, .862), P(.165, .93), P(.13, .995), P(.075, 1.035)], 3), [.02, .02, .019, .018, .017, .016, .014, .012, .010, .006], 4)
    gem('RuneCyan', 0, 1.13, 0, .085, .25, .17, 6, 'CyanDeep')
    for R, h, pitch, roll, n in ((.40, 1.235, .10, .14, 8), (.255, 1.085, -.16, -.2, 6)):
        with at(0, h, 0, 0, pitch, roll):
            hoop('Orichalcum', R, .0125, 28, 4)
            for k in range(n):
                a = (k+.5)*tau/n; x, z = R*sin(a), R*cos(a)
                l = .035+.022*(k % 2)
                if R > .3:
                    tube('Orichalcum', [(x, 0, z), (x, -l, z)], .004, 3, cap=False)
                    gem('GoldGlow', x, -l-.035, z, .023, .036, .075, 4, 'GoldDeep')
                else: gem('GoldGlow', x, .0, z, .021, .045, .045, 4, 'GoldDeep')

# ---------------------------------------------------------------- 2 spiral stair
def stair():
    N = 12; rise = .19; R = 1.13
    P = lambda t, r, y: Vector((-r*cos(t), y, -r*sin(t)))
    Y = lambda t: rise*(1+N*t/pi)
    for i in range(N):
        t0, t1 = i*pi/N, (i+1)*pi/N; tm = (t0+t1)/2; top = rise*(i+1)-.045; low = rise*(i-1)-.02
        plan = [(t0, .12), (t0, R), (tm, R), (t1, R), (t1, .12)]
        up = [P(t, r, top) for t, r in plan]
        dn = [P(t, r, 0 if i < 4 else low+(.0 if r > .5 else -.12)+(rise*.8 if t == t1 else rise*.4 if t == tm else 0)) for t, r in plan]
        c = sum(up+dn, Vector())/10
        for k in range(5):
            q = (k+1) % 5; pts = [dn[k], dn[q], up[q], up[k]]
            L = (up[q]-up[k]).length; h = [p.y for p in pts]
            # Coursed masonry: horizontal metres along the wall, true height upward.
            base = i*.37
            out('Ashlar', pts, c, [(base, h[0]/1.6), (base+L/1.6, h[1]/1.6), (base+L/1.6, h[2]/1.6), (base, h[3]/1.6)])
        out('Ashlar', dn, c)
        # Walnut tread, grain running from newel to string, with a gold-shod nosing.
        o = roff(); w0 = t0-.045
        tp = [(w0, .13), (w0, R+.035), (tm, R+.035), (t1, R+.035), (t1, .13)]
        a = [P(t, r, top) for t, r in tp]; b = [P(t, r, top+.045) for t, r in tp]; c = sum(a+b, Vector())/10
        W = lambda q: [((p.dot(P(tm+pi/2, 1, 0))-0)/.36+o[0]+p.y*2, p.dot(P(tm, 1, 0))/1.3+o[1]) for p in q]
        out('Walnut', b, c, W(b)); out('Walnut', a, c, W(a))
        for k in range(5): q = (k+1) % 5; f = [a[k], a[q], b[q], b[k]]; out('Walnut', f, c, W(f))
        tube('Orichalcum', [P(w0, .2, top+.03), P(w0, R+.02, top+.03)], .014, 4)
        if i % 2 == 0:                                      # crescent carved in every other riser
            d = P(t0-pi/2, 1, 0); m = Matrix((Vector((0, 1, 0)).cross(d), (0, 1, 0), d)).transposed().to_4x4(); m.translation = P(t0, .68, rise*(i+.36))+d*.004
            with at(m=m): moon('Orichalcum', 0, 0, .002, .052, .6, .014, 7, 0)
    # Newel drum and its lamp.
    y = 0
    lathe('Cornice', [(0, .25), (.13, .25), (.17, .20)], 8)
    lathe('Ashlar', [(.15, .165), (2.62, .165)], 8, cap=(False, False))
    for h in (.62, 1.24, 1.86, 2.44): lathe('Orichalcum', [(h, .168), (h+.012, .185), (h+.045, .185), (h+.057, .168)], 8, cap=(False, False))
    lathe('Cornice', [(2.58, .165), (2.64, .235), (2.71, .235), (2.75, .15)], 8)
    lathe('Wrought', [(2.75, .10), (2.78, .10)], 6)
    lathe('GoldGlow', [(2.78, .075), (2.93, .095)], 6, cap=(False, False))
    for p, q in zip(ring(2.77, .09, 6), ring(2.94, .108, 6)): tube('Wrought', [p, q], .010, 3, cap=False)
    lathe('Wrought', [(2.93, .135), (2.95, .13), (3.02, .05), (3.05, .015)], 6)
    moon('Orichalcum', 0, 3.105, 0, .06, pi/2, .022, 7)
    # Curved walnut string that carries the banister.
    n = 18; prof = ((R+.03, -.27), (R+.075, -.27), (R+.075, .005), (R+.03, .005)); o = roff(); S = []
    for i in range(n+1): t = pi*i/n; S.append([P(t, r, max(0, Y(t)+h)) for r, h in prof])
    for i in range(n):
        for k in range(4):
            q = (k+1) % 4; pts = [S[i][k], S[i+1][k], S[i+1][q], S[i][q]]; c = sum(S[i]+S[i+1], Vector())/8
            v = i*pi*R/n/1.3+o[1]; dv = pi*R/n/1.3; u = (k*.3+o[0], k*.3+(.75 if k % 2 else .13)+o[0])
            out('Walnut', pts, c, [(u[0], v), (u[0], v+dv), (u[1], v+dv), (u[1], v)])
    for e in (S[0], S[-1]): out('Walnut', e, sum(S[0 if e is S[0] else -1], Vector())/4+P(pi/2, .3, 0))
    tube('Orichalcum', [P(pi*i/n, R+.079, Y(pi*i/n)-.135) for i in range(n+1)], .011, 3)
    # Wrought-iron posts; crescents crown the main ones and hang inside the slim ones.
    def facing(t, r, y):
        d = P(t, 1, 0); m = Matrix((Vector((0, 1, 0)).cross(d), (0, 1, 0), d)).transposed().to_4x4(); m.translation = P(t, r, y); return m
    Rp = R+.052; rail = .585
    for i in range(N+1):
        t = pi*i/N; t = min(max(t, .02), pi-.02); y = Y(t)
        with at(m=facing(t, Rp, y)):
            if i % 3 == 0:
                lathe('Wrought', [(-.01, .042), (.04, .042), (.06, .022), (.33, .019), (.36, .034), (.39, .019), (rail+.02, .022), (rail+.05, .036), (rail+.075, .016)], 6)
                moon('Orichalcum', 0, rail+.135, 0, .072, pi/2, .026, 8)
            else:
                tube('Wrought', [(0, 0, 0), (0, rail, 0)], .0115, 4, cap=False)
                moon('Wrought', 0, .36, 0, .062, 0 if i % 3 == 1 else pi, .018, 6, 0)
    tube('Walnut', [P(pi*i/n, Rp, Y(pi*i/n)+rail) for i in range(n+1)], .034, 6, up=(0, 1, 0))
    tube('Wrought', [P(pi*i/n, Rp, Y(pi*i/n)+.09) for i in range(n+1)], .010, 3)
    # Colonnettes and pointed ribs under the flying half.
    C = [pi*.44, pi*.71, pi*.975]; rc = R-.045
    for j, t in enumerate(C):
        p = P(t, rc, 0); h = Y(t)-rise*2.0
        lat('Dressed', p.x, 0, p.z, [(0, .105), (.09, .105), (.13, .062), (h-.13, .055), (h-.09, .075), (h-.04, .10), (h+.09, .10)], 8)
        lat('Orichalcum', p.x, h-.135, p.z, [(0, .058), (.006, .07), (.028, .07), (.034, .058)], 8, cap=(False, False))
    for t0, t1, s in ((C[0], C[1], .42), (C[1], C[2], .98)):
        for k0, k1 in ((0, .5), (1, .5)):
            tube('Dressed', [P(t0+(t1-t0)*(k0+(k1-k0)*(1-cos(f*pi/2*.92))/(1-cos(pi/2*.92))), rc, s+.40*sin(f*pi/2*.92)/sin(pi/2*.92)) for f in [i/6 for i in range(7)]], .036, 4, up=(0, 1, 0), cap=False)

# ---------------------------------------------------------------- 3 stained glass arch
def lancet(w, y0, spring, apex, n=8, t=0, cx=0):
    """Two-centred pointed arch, counter-clockwise, offset outward by t."""
    h = apex-spring; c = (h*h-w*w)/(2*w); R = c+w+t; th = acos(c/R)
    P = [(cx+R*cos(th*i/n)-c, spring+R*sin(th*i/n)) for i in range(n+1)]
    return [(cx-w-t, y0), (cx+w+t, y0)]+P+[(2*cx-x, y) for x, y in P[-2::-1]]
def clip2(poly, p, n):
    res = []
    for a, b in zip(poly[-1:]+poly[:-1], poly):
        da, db = (a-p).dot(n), (b-p).dot(n)
        if (da > 0) != (db > 0): res.append(a.lerp(b, da/(da-db)))
        if db <= 0: res.append(b)
    return res
def area2(p): return sum(p[i-1].x*p[i].y-p[i].x*p[i-1].y for i in range(len(p)))/2
def shrink(poly, g):
    for a, b in list(zip(poly, poly[1:]+poly[:1])):
        d = b-a
        if d.length < 1e-6: continue
        n = Vector((d.y, -d.x)).normalized()
        poly = clip2(poly, a-n*g, n)
        if len(poly) < 3: return []
    return poly
def mosaic(region, count, z, tint, gap=.009, relax=4):
    """Leaded Voronoi panes filling a convex outline, on both sides of the came."""
    reg = [Vector(p) for p in region]; xs = [p.x for p in reg]; ys = [p.y for p in reg]
    inside = lambda q: all((b-a).cross(q-a) > 0 for a, b in zip(reg, reg[1:]+reg[:1]) if (b-a).length > 1e-6)
    S = []
    while len(S) < count:
        q = Vector((rng.uniform(min(xs), max(xs)), rng.uniform(min(ys), max(ys))))
        if inside(q): S.append(q)
    for r in range(relax+1):
        cells = []
        for s in S:
            c = reg
            for o in S:
                if o is not s: c = clip2(c, (s+o)/2, (o-s))
                if len(c) < 3: break
            cells.append(c)
        if r < relax: S = [sum(c, Vector((0, 0)))/len(c) if len(c) > 2 else s for c, s in zip(cells, S)]
    for sg in (1, -1): face('Onyx', [(p.x, p.y, sg*z) for p in reg[::sg]])
    for c, s in zip(cells, S):
        q = shrink(c, gap)
        q = [p for i, p in enumerate(q) if (p-q[i-1]).length > .008]
        if len(q) < 3: continue
        m = tint(s)
        for sg in (1, -1): face(m, [(p.x, p.y, sg*(z+.006)) for p in q[::sg]])
def glassmoon(cx, cy, r, turn, z, n=6):
    """Golden crescent of separate panes on its own lead."""
    for sg in (1, -1):
        O = [Vector(p) for p in crescent(r*1.13, turn, 12, cx, cy)]
        if area2(O) < 0: O.reverse()
        face('Onyx', [(p.x, p.y, sg*(z+.010)) for p in O[::sg]])
        P = [Vector(p) for p in crescent(r, turn, n, cx, cy)]; A = P[:n+1]; B = [P[0]]+P[n+1:][::-1]+[P[n]]
        for i in range(n):
            q = [A[i], A[i+1], B[i+1], B[i]]; q = [p for k, p in enumerate(q) if (p-q[k-1]).length > 1e-5]
            if area2(q) < 0: q.reverse()
            q = shrink(q, .006)
            if len(q) > 2: face('GoldGlow' if i % 2 else 'GoldDeep', [(p.x, p.y, sg*(z+.017)) for p in q[::sg]])
def window():
    w, sill, spring, apex, t = .66, .46, 2.10, 3.17, .235
    # Plinth, sill and the jamb and arch stones.
    for x, ww in ((-.63, .60), (0, .64), (.63, .60)): stone('Cornice', x, 0, 0, ww, .20, .46, 0, .025, .004)
    for x, ww in ((-.70, .40), (-.235, .50), (.265, .48), (.71, .38)): stone('Ashlar', x, .20, 0, ww, .17, .38, 0, .02, .003)
    stone('Cornice', 0, .365, .02, 1.90, .095, .50, 0, .028, .002)
    z0, z1 = -.15, .15
    hs = [sill, .80, 1.10, 1.46, 1.76, spring]
    for s in (-1, 1):
        for i in range(5):
            o = t+(.0 if i % 2 else -.035); voussoir('Cornice', [(s*w, hs[i]), (s*(w+o), hs[i]), (s*(w+o), hs[i+1]), (s*w, hs[i+1])], z0, z1, .018)
    h = apex-spring; c = (h*h-w*w)/(2*w); K = 6
    def arc(f, off): R = c+w+off; return Vector((R*cos(acos(c/R)*f)-c, spring+R*sin(acos(c/R)*f)))
    for s in (-1, 1):
        for i in range(K):
            o = t+(.0 if i % 2 else -.035); q = [arc(i/K, 0), arc(i/K, o), arc((i+1)/K, o), arc((i+1)/K, 0)]
            voussoir('Cornice', [(s*p.x, p.y) for p in q], z0, z1, .018)
    prism('Cornice', [(-.10, 3.10), (.10, 3.10), (.145, 3.42), (0, 3.50), (-.145, 3.42)], -.18, .19, .022)      # keystone
    moon('Orichalcum', 0, 3.525, 0, .078, pi/2, .045, 10)
    star('GoldGlow', 0, 3.28, .19, .062, .022, 4, .36)
    # Gold bead and stone tracery: two lancets under an oculus.
    for sg in (1, -1):
        tube('Orichalcum', [(x, y, sg*.125) for x, y in lancet(w-.012, sill, spring, apex-.012, 8)], .017, 4, loop=True, up=(0, 0, 1))
    ow, oy, orad = .31, 2.555, .315
    L = lambda cx, g=0: lancet(.29-g, sill+.02+g, 1.72, 2.20-g, 6, 0, cx)
    for cx in (-.335, .335): tube('Dressed', [(x, y, 0) for x, y in L(cx)], .046, 6, loop=True, up=(0, 0, 1))
    with at(0, oy, 0, 0, pi/2): hoop('Dressed', orad, .048, 20, 6)
    bx('Dressed', 0, sill, 0, .075, 1.36, .13, .02)
    # Glass. The field behind the tracery is amethyst and gold; the lights carry the picture.
    mosaic(lancet(w, sill, spring, apex, 8), 46, .008, lambda s: rng.choice(['PaneAmethyst', 'PaneAmethyst', 'PaneNight', 'PaneBlue', 'GoldDeep']))
    def light(cx):
        def tint(s):
            y = s.y+.10*sin(5*s.x+cx*6)
            if y < .82: return rng.choice(['PaneEmerald', 'PaneEmerald', 'PaneEmerald', 'GoldDeep'])
            if y < 1.02: return rng.choice(['PaneEmerald', 'PaneBlue'])
            if y < 1.72: return rng.choice(['PaneBlue', 'PaneNight', 'PaneBlue', 'PaneNight', 'PaneAmethyst'])
            return rng.choice(['PaneAmethyst', 'PaneAmethyst', 'PaneBlue', 'GoldGlow'])
        return tint
    for cx in (-.335, .335):
        mosaic(L(cx, .02), 34, .020, light(cx))
        glassmoon(cx, 1.42, .135, 0 if cx < 0 else pi, .022, 5)
        for sg in (1, -1):
            for x, y, r in ((cx, 1.80, .062), (cx, 1.05, .05)):
                q = starline(r*1.35, 4, .5, 0, x, y); face('Onyx', [(a, b, sg*.034) for a, b in q[::-sg]])
                with at(0, 0, sg*.036): star('GoldGlow', x, y, 0, r, .008, 4, .38)
    mosaic([(orad*.95*cos(a*tau/16), oy+orad*.95*sin(a*tau/16)) for a in range(16)], 24, .020, lambda s: rng.choice(['PaneNight', 'PaneNight', 'PaneBlue']))
    glassmoon(-.02, oy, .20, .45, .022, 8)
    for sg in (1, -1):
        with at(0, 0, sg*.04): star('GoldGlow', .125, oy+.055, 0, .055, .008, 5)
    # Candles and a book left on the sill.
    for x, zz, hh in ((-.74, .19, .15), (-.655, .215, .09), (.77, .2, .12)): candle(x, .455, zz, hh, .026)
    book(.60, .456, .19, .17, .04, .12, 'Wine', .3); book(.61, .497, .19, .145, .035, .105, 'Ultramarine', -.1)

# ---------------------------------------------------------------- 4 alchemy hearth
def hearth():
    # Hearth: cobbled apron, dressed kerb, low fire-back.
    for x, z, ww, dd, a in ((-.70, -.08, .56, .60, 0), (.70, -.08, .56, .60, 0), (-.63, .43, .52, .40, .32), (.63, .43, .52, .40, -.32), (0, .56, .78, .30, 0), (0, .0, .86, .80, 0)):
        stone('Cobble' if z < .3 else 'Cornice', x, 0, z, ww, .105 if z < .3 else .125, dd, a, .025, .004)
    y = .105
    for r, xs in enumerate((((-.62, .60), (0, .64), (.62, .60)), ((-.70, .44), (.02, .98), (.72, .40)), ((-.47, .90), (.46, .92)))):
        for x, ww in xs: stone('Ashlar', x, y, -.44, ww, .285, .22, 0, .02, .005)
        y += .28
    stone('Cornice', 0, y, -.42, 1.98, .085, .34, 0, .022, .003); y += .083
    # Herb rack: posts, dark boards, shelf, top rail and gable moon.
    for s in (-1, 1):
        bx('Walnut', s*.86, y, -.46, .10, 1.02, .11, .016)
        lat('Orichalcum', s*.86, y+1.02, -.46, [(0, .05), (.02, .062), (.05, .045), (.09, .012)], 6)
    for i in range(6): bx('WalnutDark', -.675+i*.27, y, -.475, .255, .93+.03*sin(i*2.1), .03, 0)
    bx('Walnut', 0, 1.335, -.36, 1.70, .045, .24, .012)
    bx('Walnut', 0, 1.90, -.40, 1.86, .075, .10, .016)
    prism('Walnut', [(-.52, 1.975), (.52, 1.975), (.30, 2.03), (.13, 2.13), (0, 2.16), (-.13, 2.13), (-.30, 2.03)], -.44, -.37, .012, False, grain='x')
    moon('Orichalcum', 0, 2.10, -.345, .078, pi/2, .035, 10)
    for s in (-1, 1): star('Orichalcum', s*.27, 1.997, -.367, .022, .008, 4)
    # Potions along the shelf.
    for x, s, k, m in ((-.73, .95, 'tall', 'RuneCyan'), (-.56, 1.05, 'round', 'PaneAmethyst'), (-.37, .92, 'cone', 'GoldGlow'), (-.19, .8, 'tall', 'PotRose'), (.17, .85, 'round', 'GoldGlow'), (.36, 1.05, 'cone', 'RuneCyan'), (.55, .95, 'tall', 'PaneAmethyst'), (.72, 1.0, 'round', 'PotRose')):
        flask(x, 1.38, -.35, s, k, m)
    book(-.01, 1.38, -.35, .17, .045, .13, 'Jade', .15); book(0, 1.425, -.35, .15, .04, .12, 'Wine', -.2); candle(0, 1.465, -.35, .085, .02)
    for x, L, m, b in ((-.66, .24, 'Leaf', 'Lavender'), (-.44, .20, 'Sage', None), (-.22, .24, 'Leaf', 'PotRose'), (.02, .19, 'Sage', 'GoldDeep'), (.24, .24, 'Leaf', None), (.46, .21, 'Sage', 'Lavender'), (.67, .24, 'Leaf', 'PotRose')):
        herbs(x, 1.90, -.31, L, m, 7, b)
    # Copper ladles and skimmers under the shelf edge.
    tube('Wrought', [(-.90, 1.27, -.215), (.90, 1.27, -.215)], .012, 5)
    for x, L, r in ((-.85, .42, .068), (-.67, .34, .055), (.67, .36, .06), (.85, .43, .068)):
        with at(x, 1.27, -.20, 0, .05):
            tube('Copper', [(0, .018, -.012), (0, .012, .012), (0, -.03, .014), (0, -L, .012)], [.007, .008, .009, .011], 3)
            with at(0, -L-.03, .03, 0, .5): lathe('Copper', [(-r*.85, r*.35), (-r*.5, r*.85), (0, r), (-r*.7, .002)], 6)
    # Fire.
    for a in (.3, 1.35, 2.4):
        d = Vector((cos(a), 0, sin(a)))*.33; tube('Char', [Vector((0, .15, .12))-d, Vector((0, .19, .12))+d], .048, 5)
    for i in range(4): a = i*2.4; r = .12+.06*i; ball('EmberGlow' if i % 3 else 'GoldDeep', r*cos(a), .135, .12+r*sin(a), .05, 1, .7)
    for i in range(6): a = i*tau/6+.3; flame(.20*cos(a), .14, .12+.20*sin(a), rng.uniform(.16, .25), .058, 0, 'Flame' if i % 2 else 'EmberGlow')
    # Cauldron on three clawed legs.
    with at(0, 0, .12):
        lathe('Wrought', [(.30, .10), (.33, .27), (.43, .41), (.57, .465), (.72, .44), (.83, .385), (.885, .435), (.92, .435), (.93, .40), (.86, .355)], 14, cap=(True, False))
        lathe('Orichalcum', [(.598, .464), (.605, .478), (.635, .476), (.642, .458)], 14, cap=(False, False))
        lathe('Brew', [(.868, .37), (.878, .2), (.884, .001)], 14, cap=(False, False))
        for a in (0, tau/3, 2*tau/3):
            P = lambda r, h: (r*sin(a+pi/3), h, r*cos(a+pi/3))
            tube('Wrought', curve([P(.33, .44), P(.47, .36), P(.47, .22), P(.52, .125)], 2), [.055, .056, .052, .044, .037, .035, .044], 5)
            ball('Orichalcum', *P(.53, .135), .045)
        for s in (-1, 1):
            with at(s*.455, .74, 0, 0, 0, pi/2): hoop('Orichalcum', .075, .014, 9, 3)
            ball('Wrought', s*.44, .80, 0, .035)
        with at(0, .495, .447, 0, .37):
            moon('Orichalcum', 0, 0, 0, .082, .5, .03, 9); star('RuneCyan', .034, .016, .004, .034, .014, 5)
        for x, z, r in ((.0, .12, .075), (.15, -.05, .055), (-.17, .06, .062), (-.08, -.16, .05), (.2, .15, .04), (-.24, -.1, .036)): ball('BrewLit' if r < .056 else 'Brew', x, .885, z, r, 1, .8)
        for x, h, z, r in ((-.07, 1.03, .04, .034), (.10, 1.10, -.04, .026), (.02, 1.20, .02, .019), (-.12, 1.17, -.06, .015)): ball('BrewLit', x, h, z, r)
        for a, l, r in ((.7, .07, .022), (5.5, .10, .025)):         # brew running over the lip
            P = lambda q, h: (q*sin(a), h, q*cos(a)); tube('Brew', [P(.36, .885), P(.42, .925), P(.448, .90), P(.447, .89-l), P(.446, .865-l)], [r*1.1, r, r, r*1.25, r*.4], 4)
        tube('Walnut', [(.12, .86, .05), (.40, 1.22, .17)], [.022, .018], 6); ball('Orichalcum', .405, 1.228, .172, .028)
    # Grimoire and mortar on the kerb.
    book(-.66, .125, .47, .24, .06, .18, 'Plum', .5)
    lat('Copper', .66, .122, .47, [(0, .05), (.02, .055), (.035, .035), (.06, .07), (.13, .085), (.13, .07), (.08, .045)], 6)
    tube('Walnut', [(.65, .20, .47), (.75, .32, .44)], [.018, .013], 5)

# ---------------------------------------------------------------- 5 outfit wardrobe
def cloak(m, trim, w=.30, L=1.12, d=.17):
    """Cloak on a hanger; the hook sits at y=0. Pleats deepen toward the hem."""
    n = 14; rows = []
    for t, sx, amp in ((0, .16, 0), (.035, .40, .0), (.10, .86, .03), (.40, .90, .08), (.80, 1, .13), (1, 1.06, .16)):
        r = []
        for k in range(n):
            a = k*tau/n; q = 1+amp*(1 if k % 2 else -1)
            r.append(Vector((w/2*sx*sin(a)*q, -.075-L*t, d/2*(.45+.55*min(1, t*6))*cos(a)*q)))
        rows.append(r)
    grid(m, rows[::-1]); face(m, rows[0])
    hem = [[p+Vector((p.x*.03, 0, p.z*.05)) for p in rows[-1]], [p.lerp(q, .16)+Vector((p.x*.03, 0, p.z*.05)) for p, q in zip(rows[-1], rows[-2])]]
    grid(trim, hem)
    tube('Brass', [(0, -.07, 0), (0, -.012, 0), (0, .014, -.012), (0, .006, -.03)], .006, 4)
    f = d*.5
    for s in (-1, 1): tube(trim, [(s*.055, -.09, f*.55), (s*.03, -.19, f*1.02), (s*.016, -.42, f*1.12), (s*.02, -.075-L*.97, f*1.24)], .009, 3)
    star(trim, 0, -.185, f*1.08, .034, .014, 5)
def door(W, H, s):
    """Leaf hinged on x=0, reaching toward -s, in the local XY plane."""
    x = -s*W/2; th = .045; st = .075
    bx('WalnutDark', x, .05, 0, W-.08, H-.1, .018, 0)
    for e in (-1, 1): bx('Walnut', x+e*(W-st)/2, 0, 0, st, H, th, .01)
    for yy, hh in ((0, .10), (H*.40, .075), (H-.10, .10)): bx('Walnut', x, yy, 0, W-2*st+.01, hh, th*.96, .008)
    for z in (-1, 1):
        a = lancet(W/2-st-.045, H*.40+.115, H*.70, H-.135, 5, 0, x)
        tube('Orichalcum', [(p, q, z*.012) for p, q in a], .0105, 3, loop=True, up=(0, 0, 1))
        with at(0, 0, z*.016): star('Orichalcum', x, H*.555, 0, .034, .010, 4, .38)
        prism('Walnut', [(x-.10, H*.23), (x, H*.115), (x+.10, H*.23), (x, H*.345)], z*.014-.008, z*.014+.008, 0)
    moon('Orichalcum', x, H*.70, 0, .082, .4 if s > 0 else pi-.4, .044, 9)
    for yy in (.16, H-.2): bx('Wrought', -s*.075, yy, 0, .16, .032, th+.012, 0)
    for z in (-1, 1): ball('Orichalcum', -s*(W-.037), H*.47, z*.034, .021)
def wardrobe():
    W, D, zc = 1.36, .56, -.06; b = .40; top = 2.06; f = zc+D/2; k = zc-D/2
    for x in (-.60, .60):                                   # bun feet and plinth
        for z in (k+.07, f-.05): lat('Walnut', x, 0, z, [(0, .045), (.025, .072), (.07, .072), (.10, .045)], 6)
    bx('Walnut', 0, .09, zc, W+.10, .06, D+.07, .016)
    bx('WalnutDark', 0, .14, zc, W, .25, D, 0)
    for s in (-1, 1):                                       # two drawers
        bx('Walnut', s*.335, .165, f+.008, .60, .20, .03, .012)
        moon('Orichalcum', s*.335, .272, f+.034, .045, pi/2, .022, 8)
        for e in (-1, 1): star('Orichalcum', s*.335+e*.21, .265, f+.024, .022, .008, 4, .4)
    bx('Walnut', 0, .385, zc+.01, W+.05, .035, D+.05, .01)
    for i in range(5): bx('WalnutDark', -.53+i*.265, b, k+.02, .26, top-b, .03, 0)
    for s in (-1, 1):
        bx('Walnut', s*(W/2-.025), b, zc, .05, top-b, D, .008)
        lat('Walnut', s*(W/2-.02), b+.01, f+.012, [(0, .038), (.05, .038), (.07, .024), (1.54, .024), (1.57, .038), (1.63, .038)], 6)
        lat('Orichalcum', s*(W/2-.02), b+.805, f+.012, [(0, .036), (.01, .04), (.03, .04), (.04, .036)], 6, cap=(False, False))
    bx('Walnut', .155, b, zc-.03, .032, 1.30, D-.08, .006)      # divider, shelf, rail
    bx('Walnut', 0, 1.70, zc-.01, W-.08, .035, D-.05, .008)
    tube('Orichalcum', [(-.63, 1.655, zc), (.145, 1.655, zc)], .014, 6)
    for x, m, tr, w, L, y in ((-.505, 'Ultramarine', 'Orichalcum', .255, 1.04, -.13), (-.245, 'Wine', 'Orichalcum', .27, 1.10, .16), (.015, 'Jade', 'Brass', .245, .98, -.1)):
        with at(x, 1.648, zc+.04, y): cloak(m, tr, w, L, .24)
    # Full-length vanity mirror in its own gilded bay.
    with at(.405, b+.03, zc+.06, -.10, -.05):
        a = lancet(.165, .03, .93, 1.215, 6); g = lancet(.165, .03, .93, 1.215, 6, .034)
        prism('Orichalcum', [(x, y-(.03 if y < .1 else 0)) for x, y in g], -.03, .012, .006)
        prism('MirrorGlow', a, .010, .018, 0, False)
        tube('Orichalcum', [(x, y, .018) for x, y in a], .017, 4, loop=True, up=(0, 0, 1))
        for q in ([(-.13, .30), (-.13, .20), (.13, .62), (.13, .72)], [(-.13, .42), (-.13, .385), (.13, .805), (.13, .84)]): prism('MirrorLit', q, .018, .0205, 0, False)
        star('GoldGlow', 0, 1.225, .035, .05, .02, 8, .5)
        for s in (-1, 1): star('Orichalcum', s*.165, .93, .036, .032, .014, 4, .4)
    # Hats: one nested stack, one leaning pair.
    with at(-.42, 1.735, zc+.07, .3):
        hat('Plum', .165, .20, 1)
        with at(.005, .075, 0, .5, .03): hat('Ultramarine', .155, .22, 1)
    with at(-.03, 1.735, zc+.08, -.35, .0, .0): hat('Wine', .165, .27, -1)
    with at(.38, 1.735, zc+.07, 2.6): hat('Jade', .17, .26, 1)
    # Crown.
    bx('Walnut', 0, top-.02, zc+.01, W+.08, .06, D+.06, .014)
    bx('Orichalcum', 0, top+.04, zc+.01, W+.10, .022, D+.075, .006)
    bx('Walnut', 0, top+.06, zc+.01, W+.16, .05, D+.11, .018)
    prism('Walnut', [(-.66, top+.105), (.66, top+.105), (.63, top+.15), (.36, top+.165), (.17, top+.25), (0, top+.285), (-.17, top+.25), (-.36, top+.165), (-.63, top+.15)], f-.06, f+.02, .014, grain='x')
    moon('Orichalcum', 0, top+.225, f+.03, .098, pi/2, .045, 11); star('GoldGlow', 0, top+.243, f+.036, .044, .016, 5)
    for s in (-1, 1):
        star('Orichalcum', s*.33, top+.134, f+.022, .02, .008, 4)
        lat('Orichalcum', s*.68, top+.108, f-.03, [(0, .03), (.015, .042), (.045, .042), (.07, .018), (.12, .002)], 6)
    for s in (-1, 1):
        with at(s*(W/2-.005), b+.02, f+.045, s*math.radians(113)): door(.62, top-b-.05, s)

# ---------------------------------------------------------------- 6 familiar corner
def familiar():
    # Round hearth-rug with a gold moon-phase border.
    lathe('PlumDeep', [(0, .70), (.014, .70), (.020, .685)], 32, cap=(False, True))
    annulus('Orichalcum', .0212, .635, .655, 32); annulus('Ultramarine', .0208, .50, .625, 32); annulus('Orichalcum', .0212, .485, .497, 32)
    with at(0, .0215, 0, 0, -pi/2):
        for k in range(16):
            a = k*tau/16; x, y = .562*sin(a), .562*cos(a)
            P = crescent(.04, -a+pi/2, 5, x, y) if k % 2 else starline(.034, 4, .4, -a, x, y)
            V = [Vector(p) for p in P]; face('Orichalcum', [(p.x, p.y, 0) for p in (V if area2(V) > 0 else V[::-1])])
    # Crescent bolster hugging a deep velvet pad.
    with at(-.22, .02, .10, .30):
        lathe('Plum', [(0, .30), (.03, .345), (.08, .345), (.125, .27), (.115, .13), (.095, .002)], 20, cap=(True, False))
        ball('Orichalcum', 0, .10, 0, .02, 1, .6)
        n = 20; a0, a1 = .62, tau-.62; pts = []; rad = []
        for i in range(n+1):
            t = i/n; a = a0+(a1-a0)*t; r = .035+.105*sin(pi*t)**.62; pts.append((.335*sin(a), r*.94+.012, .335*cos(a))); rad.append(r)
        n8 = 10; tube('Plum', pts, rad, n8, up=(0, 1, 0))
        tube('Orichalcum', [Vector(p)+Vector((p[0], 0, p[2])).normalized()*r*.72+Vector((0, r*.72, 0)) for p, r in zip(pts, rad)], .0085, 4)
        for e in (0, -1):
            p = Vector(pts[e]); d = (Vector(pts[e])-Vector(pts[1 if e == 0 else -2])).normalized()
            ball('Orichalcum', *(p+d*.018), .026)
            for j in range(4): tube('Orichalcum', [p+d*.03, p+d*.10+Vector((.022*cos(j*pi/2), -.022, .022*sin(j*pi/2)))], [.009, .012], 3)
        for a in (1.7, 2.45, 3.2, 3.95, 4.7):                # embroidered stars over the bolster's crown
            t = (a-a0)/(a1-a0); r = .035+.105*sin(pi*t)**.62; q = Vector((sin(a), 0, cos(a)))
            y = -q*.72+Vector((0, .70, 0)); zax = y.normalized(); up = q.cross(zax).cross(zax)*-1
            m = Matrix((up.cross(zax), up, zax)).transposed().to_4x4(); m.translation = q*.335+Vector((0, r*.94+.012, 0))+zax*(r*.965)
            with at(m=m): star('Orichalcum', 0, 0, 0, .034, .010, 5)
        with at(.03, .16, -.10, .35, -.95, .12):               # small moon pillow
            for s in (1, -1):
                R = [[Vector((.125*q*(1.12 if k % 4 == 2 else .92 if k % 4 == 0 else 1)*sin(k*tau/16), .10*q*(1.12 if k % 4 == 2 else .92 if k % 4 == 0 else 1)*cos(k*tau/16), s*h)) for k in range(16)] for q, h in ((1, 0), (.75, .036), (.3, .05))]
                for A, B in zip(R, R[1:]):
                    for j in range(16): out('Ultramarine', [A[j-1], A[j], B[j], B[j-1]], (0, 0, -s*.05))
                out('Ultramarine', R[-1], (0, 0, -s*.05))
            moon('Orichalcum', 0, 0, .05, .048, .3, .014, 8, 0)
    # Brass moon-owl perch.
    with at(.37, .02, -.27, -.12):
        for k in range(3):
            a = k*tau/3+pi/3; P = lambda r, h: (r*sin(a), h, r*cos(a))
            tube('Brass', curve([P(.03, .17), P(.09, .15), P(.14, .06), P(.20, .02)], 3), [.022, .022, .021, .02, .019, .018, .017, .016, .016, .018], 5); ball('Brass', *P(.205, .022), .028)
        lathe('Brass', [(.09, .012), (.11, .045), (.15, .05), (.18, .028), (.24, .02), (.40, .018), (.42, .036), (.45, .036), (.47, .018), (.72, .016), (.74, .03), (.78, .036), (.80, .02), (.90, .016)], 8)
        cy, R = 1.225, .30
        moon('Brass', 0, cy, 0, R, .30, .05, 18, .014)
        for i in range(5): a = .30+pi+(i-2)*.42; star('GoldGlow', R*.80*cos(a), cy+R*.80*sin(a), .027, .026-.003*abs(i-2), .008, 4, .4)
        tube('Walnut', [(-.17, 1.06, 0), (.33, 1.06, 0)], .021, 7)
        for x in (-.02, .06, .14, .22): tube('Rope', [(x, 1.06, 0), (x+.045, 1.06, 0)], .0265, 7)
        ball('Brass', .34, 1.06, 0, .03)
        tip = Vector((R*cos(.30+.845), cy+R*sin(.30+.845), 0))
        star('Orichalcum', tip.x, 1.545, 0, .05, .016, 5)
        tube('Brass', [tip, tip+Vector((0, -.09, 0))], .004, 3, cap=False); gem('Starlight', tip.x, tip.y-.13, 0, .028, .045, .065, 6, 'RuneCyan')
        # Owl mask on the stem, below the moon.
        with at(0, .885, .035):
            prism('Brass', [(-.085, .085), (-.045, .058), (0, .066), (.045, .058), (.085, .085), (.082, -.01), (.05, -.065), (0, -.09), (-.05, -.065), (-.082, -.01)], -.02, .022, .010)
            for s in (-1, 1):
                with at(s*.038, .012, .022, 0, pi/2): lathe('Orichalcum', [(0, .036), (.008, .036), (.010, .028)], 10, cap=(False, True)); lathe('GoldGlow', [(.010, .023), (.018, .017)], 8, cap=(False, True)); lathe('Onyx', [(.018, .010), (.0215, .008)], 6, cap=(False, True))
            prism('Orichalcum', [(-.014, -.008), (.014, -.008), (0, -.045)], .02, .038, .004)
        for s, l in ((-1, .15), (1, .12)):                   # shed feathers tied under the bar
            x = .10+.085*s
            tube('Rope', [(x, 1.04, .02), (x, .97, .02)], .004, 3, cap=False)
            q = [(x, .975), (x+.024, .93), (x+.02, .975-l*.8), (x, .975-l), (x-.02, .975-l*.8), (x-.024, .93)]; prism('Parchment' if s < 0 else 'Lavender', q, .017, .023)
    # Starlight saucer.
    with at(.36, .02, .30):
        lathe('Brass', [(0, .075), (.012, .08), (.022, .06), (.035, .10), (.065, .158), (.075, .165), (.078, .155), (.06, .13)], 18, cap=(True, False))
        lathe('Starlight', [(.062, .137), (.063, .10), (.064, .002)], 18, cap=(False, False))
        with at(0, .067, 0, .3, -pi/2): star('GoldGlow', -.02, .015, 0, .05, .010, 5); star('RuneCyan', .062, -.03, 0, .025, .008, 4, .4)
        for x, y, z, r in ((-.05, .16, .02, .026), (.06, .22, -.03, .02), (0, .30, .01, .015)): star('Starlight', x, y, z, r, .010, 4, .38)
    # Enchanted yarn, one thread wandering to the saucer.
    ball('Wine', .02, .085, .53, .068, 2)
    for p, r in ((.5, 0), (-.7, .9), (1.5, .4)):
        with at(.02, .085, .53, r, p): hoop('Orichalcum' if p == .5 else 'Wine', .0685, .0065, 14, 3)
    tube('Wine', curve([(.07, .035, .56), (.14, .027, .60), (.19, .027, .53), (.24, .027, .57)], 4), .006, 3)

ASSETS = {'tower_enchanting_anvil_v4': anvil, 'tower_spiral_stair_mod_v4': stair, 'tower_stained_glass_arch_v4': window,
          'tower_alchemy_hearth_v4': hearth, 'tower_outfit_wardrobe_v4': wardrobe, 'tower_familiar_corner_v4': familiar}

# ---------------------------------------------------------------- proof sheet
def studio(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
    sc.cycles.samples = 12; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 5; sc.cycles.sample_clamp_indirect = 4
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
    else: d.shadow_soft_size = size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o); o.location = bc(Vector(pos))
    if target: o.rotation_euler = (bc(Vector(target))-o.location).to_track_quat('-Z', 'Y').to_euler()
def plain(name, col, rough=.8, emit=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    for k, v in (('Base Color', (*col, 1)), ('Roughness', rough), ('Emission Color', (*col, 1)), ('Emission Strength', emit)): p.inputs[k].default_value = v
    return m
def backdrop():
    prof = [(24, 0), (-5, 0), (-7, .4), (-9, 2), (-10, 5), (-11, 16)]; v = []; f = []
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
def caption(text, x, z, m, size=.17):
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = 'CENTER'; c.materials.append(m)
    o = bpy.data.objects.new(text, c); bpy.context.collection.objects.link(o); o.location = bc(Vector((x, .006, z)))
WARM, COOL = (1, .70, .42), (.34, .62, 1)
def lights(cx, cz, r):
    lamp('AREA', (cx-r*.8, r*1.05, cz+r*1.1), (cx, .9, cz), 74*r*r, WARM, r*.5)
    lamp('AREA', (cx+r*1.0, r*.9, cz-r*.8), (cx, 1, cz), 66*r*r, COOL, r*.35)
    lamp('AREA', (cx+r*.9, r*.6, cz+r*1.1), (cx, 1, cz), 17*r*r, (.62, .48, 1), r*.6)
LAYOUT = {  # stem: x, z, yaw, caption, caption x, caption z
    'tower_outfit_wardrobe_v4': (-3.95, -.7, .16, 'OUTFIT WARDROBE', -3.95, .42), 'tower_stained_glass_arch_v4': (-1.35, -1.0, .08, 'STAINED GLASS ARCH', -.62, -.30),
    'tower_spiral_stair_mod_v4': (1.40, -.45, -.12, 'SPIRAL STAIR', 1.40, .22), 'tower_alchemy_hearth_v4': (4.05, -.7, -.20, 'ALCHEMY HEARTH', 4.0, .36),
    'tower_enchanting_anvil_v4': (-2.05, 2.1, .12, 'ENCHANTING ANVIL', -2.05, 3.1), 'tower_familiar_corner_v4': (2.02, 2.1, -.10, 'FAMILIAR CORNER', 2.02, 3.1)}
def proof():
    sc = studio(1600, 900); backdrop(); ink = plain('Caption', (.55, .50, .85), .6, .35)
    for s, (x, z, yaw, text, tx, tz) in LAYOUT.items(): place(s, x, z, yaw); caption(text, tx, tz, ink)
    lights(0, 0, 7)
    camera(sc, (0, 4.6, 12.6), (0, 1.22, 0), 45)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True); print('SHEET', SHEET)
def closeups(folder, names):
    for s in names:
        y, r = {'tower_spiral_stair_mod_v4': (1.5, 3.6), 'tower_stained_glass_arch_v4': (1.8, 3.9), 'tower_alchemy_hearth_v4': (1.05, 2.6), 'tower_outfit_wardrobe_v4': (1.2, 2.8)}.get(s, (.72, 1.75))
        for tag, a in (('a', .32), ('b', pi-.6)):
            sc = studio(800, 800); backdrop(); place(s); lights(0, 0, 5)
            camera(sc, (sin(a)*r*2, y+r*.75, cos(a)*r*2), (0, y, 0), 62)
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
    print('WIZARD TOWER DONE')
