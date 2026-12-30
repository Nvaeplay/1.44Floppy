"""W2-2 / Backpacks & wearable progression gear. Blender 5.3 headless:
    blender --background --factory-startup --python build_backpacks_gear_pack.py
W22_MODE   build | proof | both (default)
W22_ONLY   comma-separated name fragments to rebuild a subset
W22_QA     folder for optional front/rear close-ups of each round-tripped GLB

Drawn in Godot metres, Y up, decorated side towards +Z. Backpacks are turned on
export so they mount like backpack_v2: wearer plane at z = 0, decorated side on -Z.
The belt keeps its buckle on +Z, the way the wizard faces. All stand on y = 0.
"""
import bpy, os, struct, sys, tempfile, zlib, random, json
from collections import defaultdict
from contextlib import contextmanager
from functools import wraps
from math import sin, cos, pi, tau, atan2, copysign, radians, sqrt
from pathlib import Path
from mathutils import Vector as V, Matrix, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
import numpy as np

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB/'assets/models_v4_pack/backpacks_gear'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_07_backpacks_gear.png'
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
BUDGET = (700, 12000)

# ------------------------------------------------------------------ pigments
# key: tile size in metres, dark, mid, light, metallic, roughness, emission, pattern, relief
INK = {
 'Linen':        (.15, '5c4a48','a48c74','dcc8a0', 0, .92, 0, 'cloth', 1.0),
 'PatchTeal':    (.11, '153a46','2f7476','72b3a0', 0, .92, 0, 'cloth', 1.0),
 'PatchOchre':   (.09, '7c3f22','c98336','f2c36a', 0, .92, 0, 'cloth', 1.0),
 'Canvas':       (.15, '4b3b5c','85709a','bfa9c4', 0, .93, 0, 'cloth', 1.0),
 'SaddleLeather':(.17, '5a2820','a4552c','d98a48', 0, .60, 0, 'hide', .8),
 'OiledLeather': (.17, '34181c','6e3423','a85c34', 0, .46, 0, 'hide', .8),
 'DarkLeather':  (.15, '1c1019','432229','74413a', 0, .55, 0, 'hide', .8),
 'Wicker':       (.115,'4a2618','b87434','f0c276', 0, .78, 0, 'wicker', 2.2),
 'Willow':       (.08, '5a2f1c','b97a3a','eec27c', 0, .72, 0, 'grain', .9),
 'Walnut':       (.20, '2c1519','6b3726','a7633b', 0, .50, 0, 'grain', .8),
 'Velvet':       (.21, '0d0c30','221f63','4a43a4', 0, .95, 0, 'velvet', .5),
 'StarVelvet':   (.17, '12103c','2a2672','5a50b4', 0, .92, 0, 'stars', .5),
 'Piping':       (.10, '3a1a5e','6b3aa0','a878d8', 0, .90, 0, 'velvet', .5),
 'Brass':        (.12, '7a3f1c','d0912f','ffdc7e', .86,.34, 0, 'brushed', .35),
 'HammeredGold': (.13, 'a8641c','f0b23c','ffeaa0', .90,.30, 0, 'hammer', 1.1),
 'Steel':        (.12, '3b4058','8790a6','d5dce6', .88,.32, 0, 'brushed', .35),
 'Obsidian':     (.24, '0b0916','1b1730','3a3260', .22,.24, 0, 'facet', .35),
 'Parchment':    (.14, 'a87048','ecd09a','fff3cc', 0, .86, 0, 'paper', .5),
 'Thread':       (.05, 'd09a5a','f2d49a','fff0c8', 0, .85, 0, None, 0),
 'Moss':         (.10, '16352f','3f6b34','9bb450', 0, .95, 0, 'moss', 1.2),
 'Silverleaf':   (1,   '34645f','86b3a2','e2f4dc', 0, .62, 0, 'leaf', .7),
 'FernLeaf':     (1,   '123f3c','327a50','a4cc68', 0, .68, 0, 'leaf', .7),
 'DriedBloom':   (1,   '8c3450','dc7c6c','ffd09c', 0, .88, 0, 'leaf', .5),
 'WaxRed':       (.05, '5e1028','b02236','ea5a50', 0, .38, 0, None, 0),
 'MoonveilGlow': (1,   '3a62d8','74b8ff','d4fbff', 0, .45, 1.15,'cap', .3),
 'AmberGlow':    (1,   'e0560c','ffa024','ffe27a', 0, .20, 1.7, 'glow', 0),
 'EmeraldGlow':  (1,   '06804e','1cd880','a4ffc4', 0, .20, 1.25,'glow', 0),
 'VioletGlow':   (1,   '6420c8','a850ff','e8b4ff', 0, .20, 1.6, 'glow', 0),
 'CyanGlow':     (1,   '0890c4','26dcf4','b4fcff', 0, .20, 1.6, 'glow', 0),
 'Glass':        (1,   'c8e6ee','c8e6ee','c8e6ee', 0, .06, 0, None, 0),
}
N = 128
vv, uu = np.mgrid[0:N, 0:N]/N          # row 0 is the bottom of the tile

def fog(seed, power=1.6, low=1):
    """Tileable noise, unit deviation. Higher power gives softer clouds."""
    k = np.hypot(*np.meshgrid(np.fft.fftfreq(N)*N, np.fft.fftfreq(N)*N))
    spec = np.fft.fft2(np.random.default_rng(seed).normal(size=(N,N)))
    spec *= np.where(k < low, 0, 1/np.maximum(k,1)**power)
    a = np.fft.ifft2(spec).real
    return a/a.std()

def cells(seed, n):
    p = np.random.default_rng(seed).random((n,2))
    d = np.stack([np.hypot((uu-x+.5)%1-.5, (vv-y+.5)%1-.5) for x,y in p])
    d.sort(0)
    return d[0]*sqrt(n), (d[1]-d[0])*sqrt(n), d

def pattern(kind, seed):
    """Returns ramp position 0..1 and surface height."""
    soft = fog(seed, 2)
    if kind == 'cloth':
        a, b = np.sin(tau*uu*20), np.sin(tau*vv*20)
        over = np.sign(np.sin(tau*uu*10))*np.sign(np.sin(tau*vv*10))
        h = np.where(over > 0, np.abs(a), np.abs(b))
        return .42+.15*soft+.20*(h-.5)+.05*fog(seed+1,.6), h
    if kind == 'hide':
        d, edge, _ = cells(seed, 150)
        h = np.clip(edge*3, 0, 1)
        crease = np.exp(-(fog(seed+2,1.9)/.05)**2)
        return .47+.17*soft+.10*(h-.6)-.17*crease+.05*fog(seed+1,.8), h-.7*crease
    if kind == 'wicker':
        row = np.floor(vv*6)
        across = np.sin(pi*(vv*6 % 1))
        along = np.cos(tau*uu*2+pi*row)
        stake = np.maximum(0, np.abs(np.sin(tau*uu*2))*-1+.42)/.42
        h = across**.6*(.60+.40*along)
        f = .10+.62*h+.07*np.sin(tau*(vv*36+.3*np.sin(tau*uu)))*across+.07*soft
        hide = (along < -.35)
        f = np.where(hide, np.maximum(f, .34*stake+.10), f)
        return f+.05*((row%3)-1), np.where(hide, .55*stake, h)
    if kind == 'grain':
        w = vv*1.0+.045*np.sin(tau*uu)+.03*fog(seed,2.4)
        h = np.sin(tau*w*9)+.5*np.sin(tau*(w*23+.2*np.sin(tau*uu*2)))
        return .46+.13*h+.10*soft, h*.5
    if kind == 'velvet':
        return .40+.16*soft+.05*np.sin(tau*(uu*7+.08*np.sin(tau*vv*2)))+.03*fog(seed+1,.5), .3*fog(seed+1,.6)
    if kind == 'stars':
        return .36+.13*soft+.03*fog(seed+1,.5), .3*fog(seed+1,.6)
    if kind == 'brushed':
        w = np.random.default_rng(seed).normal(size=(N,1))
        w = (w+np.roll(w,1,0)+np.roll(w,-1,0))/2
        return .50+.075*w+.13*soft, .4*np.repeat(w,N,1)
    if kind == 'hammer':
        d, edge, _ = cells(seed, 46)
        return .34+.34*np.clip(edge*1.5,0,1)+.10*soft, np.minimum(1,d*1.2)**2*-1
    if kind == 'facet':
        d, edge, _ = cells(seed, 9)
        g = np.exp(-(edge/.035)**2)
        return .34+.13*soft+.30*g, -g*.3+.1*soft
    if kind == 'paper':
        return .58+.13*soft+.06*np.sin(tau*(vv*15+.1*np.sin(tau*uu*2)))+.04*fog(seed+1,.7), fog(seed+1,1)*.3
    if kind == 'moss':
        h = fog(seed, 1.0)
        return .42+.20*h, h*.5
    if kind == 'leaf':       # u across, v root to tip
        x = np.abs(uu-.5)
        vein = np.abs((vv-x*.8)*7 % 1-.5) < .08
        f = .20+.50*vv+.14*(uu > .5)+.24*(x < .03)+.12*vein+.20*(x > .44)+.05*soft
        return f, 1.0*(x < .03)+.5*vein
    if kind == 'cap':
        f = .25+.48*vv+.05*soft
        for x, y, r in ((.12,.34,.055),(.37,.58,.075),(.62,.30,.05),(.86,.55,.065),(.50,.80,.045),(.24,.12,.035),(.75,.12,.035)):
            f = np.where(np.hypot((uu-x+.5)%1-.5, vv-y) < r, .97, f)
        return f, 0*uu
    if kind == 'glow':
        return .20+.62*vv+.09*np.sin(tau*(uu+.35*np.sin(tau*vv)))+.10*(np.abs(uu-.30) < .05), 0*uu
    return .5+0*uu, 0*uu

def rgb(h): return np.array(list(bytes.fromhex(h)), float)
def png(px):
    """8-bit PNG, rows given bottom-up. Palette form when there are few colours."""
    def chunk(k, d): return struct.pack('>I',len(d))+k+d+struct.pack('>I',zlib.crc32(k+d))
    px = px[::-1]
    pal, idx = np.unique(px.reshape(-1,3), axis=0, return_inverse=True)
    flat = len(pal) <= 256
    rows = idx.reshape(N,N,1).astype('u1') if flat else px
    raw = b''.join(b'\0'+r.tobytes() for r in rows)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',N,N,8,3 if flat else 2,0,0,0))
            +(chunk(b'PLTE',pal.astype('u1').tobytes()) if flat else b'')
            +chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))
def picture(name, px, data=False):
    fd, path = tempfile.mkstemp('.png'); os.write(fd, png(px)); os.close(fd)
    im = bpy.data.images.load(path)
    im.name = name
    if data: im.colorspace_settings.name = 'Non-Color'
    im.pack()
    os.unlink(path)
    return im

def material(key):
    m = bpy.data.materials.get(key)
    if m: return m
    size, dark, mid, light, metal, rough, glow, kind, relief = INK[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Metallic'].default_value = metal
    p.inputs['Roughness'].default_value = rough
    lin = [(c/255)**2.2 for c in rgb(mid)]+[1]
    p.inputs['Base Color'].default_value = lin
    if kind:
        seed = 40+list(INK).index(key)*7
        f, h = pattern(kind, seed)
        q = np.clip(np.round(np.clip(f,0,1)*40)/40, 0, 1)[...,None]
        a, b, c = map(rgb, (dark, mid, light))
        col = np.where(q < .5, a+(b-a)*q*2, b+(c-b)*(q-.5)*2)
        if kind == 'stars':
            rng = random.Random(seed)
            for i in range(9):
                x, y, r = (i%3+.5+rng.uniform(-.25,.25))/3, (i//3+.5+rng.uniform(-.25,.25))/3, rng.choice((.035,.05,.08))
                d = np.abs((uu-x+.5)%1-.5)**.55+np.abs((vv-y+.5)%1-.5)**.55
                col = np.where((d < r**.55)[...,None], rgb('ffd77c'), col)
        im = picture(key+'_albedo', np.clip(np.round(col),0,255).astype('u1'))
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = im
        nt.links.new(t.outputs[0], p.inputs['Base Color'])
        if glow: nt.links.new(t.outputs[0], p.inputs['Emission Color'])
        if relief:
            gx = (np.roll(h,-1,1)-np.roll(h,1,1))*relief
            gy = (np.roll(h,-1,0)-np.roll(h,1,0))*relief
            n = np.stack((-gx,-gy,np.ones_like(h)),-1)
            n = .5+.5*n/np.linalg.norm(n,axis=-1,keepdims=True)
            n = np.round(n*31)/31        # few enough steps to deflate well
            t = nt.nodes.new('ShaderNodeTexImage')
            t.image = picture(key+'_normal', np.round(n*255).astype('u1'), True)
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nt.links.new(t.outputs[0], nm.inputs['Color'])
            nt.links.new(nm.outputs[0], p.inputs['Normal'])
    if glow: p.inputs['Emission Strength'].default_value = glow
    if key == 'Glass':
        p.inputs['Alpha'].default_value = .26
        m.surface_render_method = 'BLENDED'
    return m

# ------------------------------------------------------------------ drawing
groups, pivots = defaultdict(list), {}
active, M = 'Pack', Matrix()

def part(name, pivot=None):
    """Following faces go to this node. A pivot makes it easy to swing or bob."""
    global active
    active = name
    if pivot is not None: pivots[name] = V(pivot)
@contextmanager
def at(o, rot=None):
    global M
    old = M
    M = M @ Matrix.Translation(V(o)) @ (rot.to_4x4() if rot else Matrix())
    try: yield
    finally: M = old
def turn(deg, axis='Z'): return Matrix.Rotation(radians(deg), 3, axis)

def face(pts, key, uv=None, g=None, n=None):
    keep = [i for i in range(len(pts)) if (V(pts[i])-V(pts[i-1])).length > 1e-6]
    if len(keep) < 3: return
    pts = [V(pts[i]) for i in keep]
    norm = V((0,0,0))
    for i in range(1,len(pts)-1): norm += (pts[i]-pts[0]).cross(pts[i+1]-pts[0])
    if norm.length < 1e-10: return
    if uv is None:
        s = INK[key][0]
        ax = max(range(3), key=lambda i: abs(norm[i]))
        uv = [((p.z if ax == 0 else p.x)/s, (p.z if ax == 1 else p.y)/s) for p in pts]
    else: uv = [uv[i] for i in keep]
    if n is not None and norm.dot(V(n)) < 0: pts, uv = pts[::-1], uv[::-1]
    groups[active].append((key, [M@p for p in pts], uv, g))

def solid(fn):
    """Turns whatever closed form a primitive just drew the right way out."""
    @wraps(fn)
    def draw(*a, **k):
        fs = groups[active]; start = len(fs)
        res = fn(*a, **k)
        new = fs[start:]
        if new:
            pts = [p for f in new for p in f[1]]
            c = sum(pts, V((0,0,0)))/len(pts)
            vol = sum((f[1][0]-c).dot((f[1][i]-c).cross(f[1][i+1]-c)) for f in new for i in range(1,len(f[1])-1))
            if vol < 0: fs[start:] = [(m,p[::-1],u[::-1],g) for m,p,u,g in new]
        return res
    return draw

def skin(rings, key, wrap=True, smooth=True, fit=False):
    """Quads between successive rings. UVs follow real arc length, so tiles never stretch."""
    n = len(rings[0]); m = n if wrap else n-1
    s = INK[key][0]
    g = object() if smooth else None
    mid = rings[len(rings)//2]
    us = [0]
    for i in range(m): us.append(us[-1]+(V(mid[(i+1)%n])-V(mid[i])).length)
    if wrap and not fit:                     # whole tiles around, so the seam closes
        k = max(1, round(us[-1]/s)); us = [u*k/us[-1] for u in us]
    else: us = [u/(us[-1] if fit else s) for u in us]
    vs = [0]
    for a, b in zip(rings, rings[1:]):
        vs.append(vs[-1]+sum((V(q)-V(p)).length for p,q in zip(a,b))/n)
    vs = [v/((vs[-1] or 1) if fit else s) for v in vs]
    for k, (a, b) in enumerate(zip(rings, rings[1:])):
        for i in range(m):
            j = (i+1)%n
            face([a[i],a[j],b[j],b[i]], key, [(us[i],vs[k]),(us[i+1],vs[k]),(us[i+1],vs[k+1]),(us[i],vs[k+1])], g)
def lid(ring, key, n=None): face(ring, key, n=n)

@solid
def lathe(p, prof, key, n=8, axis=Y, smooth=True, caps=True, squash=1, off=0, fit=False):
    axis = V(axis).normalized()
    u = (X if abs(axis.x) < .9 else Y).cross(axis).normalized()
    w = axis.cross(u)*squash
    rings = [[V(p)+axis*h+(u*cos(a)+w*sin(a))*r for a in (off+i*tau/n for i in range(n))] for h, r in prof]
    skin(rings, key, smooth=smooth, fit=fit)
    if caps:
        lid(rings[0][::-1], key); lid(rings[-1], key)
def ball(p, r, key, n=7, tall=1): lathe(p, [(-r*tall,0),(-.5*r*tall,.87*r),(.35*r*tall,.94*r),(r*tall,0)], key, n)
def gem(p, h, r, key, n=6, axis=Y, waist=.18):
    lathe(p, [(-h/2,0),(-h*waist,r),(h*(waist+.06),r*.9),(h/2,0)], key, n, axis, smooth=False, fit=True)

def frames(path, up=None, closed=False):
    pts = [V(p) for p in path]; n = len(pts)
    res = []
    for i in range(n):
        a = pts[i-1] if i or closed else pts[0]
        b = pts[(i+1)%n] if i < n-1 or closed else pts[-1]
        t = (b-a).normalized()
        if i == 0:
            u = V(up) if up is not None else (Y if abs(t.y) < .9 else X)
        u = (u-t*u.dot(t)).normalized()
        res.append([pts[i], t, u.copy()])
    return res
@solid
def tube(path, r, key, n=5, closed=False, up=None, smooth=True, caps=True):
    fr = frames(path, up, closed)
    rs = r if isinstance(r, (list,tuple)) else [r]*len(fr)
    twist = 0
    if closed:
        p, t, u = fr[-1]; t0, u0 = fr[0][1:]
        u = (u-t0*u.dot(t0)).normalized()
        twist = atan2(t0.dot(u.cross(u0)), u.dot(u0))
    rings = []
    for i, ((p,t,u), rad) in enumerate(zip(fr, rs)):
        w = t.cross(u); q = twist*i/len(fr)
        rings.append([p+(u*cos(a)+w*sin(a))*rad for a in (q+k*tau/n for k in range(n))])
    if closed: rings.append(rings[0])
    skin(rings, key, smooth=smooth)
    if caps and not closed:
        lid(rings[0][::-1], key); lid(rings[-1], key)
@solid
def ribbon(path, side, w, t, key, closed=False):
    """Strap of rectangular section. Returns (point, side, normal) per station."""
    sides = side if isinstance(side, list) else [side]*len(path)
    fr = []
    for (p,tan,_), s in zip(frames(path, None, closed), sides):
        s = V(s); s = (s-tan*s.dot(tan)).normalized()
        fr.append((p, s, tan.cross(s)))
    ws = w if isinstance(w,(list,tuple)) else [w]*len(fr)
    rings = [[p-s*q/2-m*t/2, p+s*q/2-m*t/2, p+s*q/2+m*t/2, p-s*q/2+m*t/2] for (p,s,m),q in zip(fr,ws)]
    if closed: rings.append(rings[0])
    for k in range(4): skin([[r[k],r[(k+1)%4]] for r in rings], key, wrap=False)
    if not closed:
        lid(rings[0][::-1], key); lid(rings[-1], key)
    return fr
@solid
def box(c, half, key, bevel=0):
    c = V(c); x, y, z = half
    if not bevel:
        r = [[c+V((i*x,j*y,k*z)) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))] for k in (-1,1)]
        for i in range(4): face([r[0][i],r[0][(i+1)%4],r[1][(i+1)%4],r[1][i]], key)
        lid(r[0][::-1], key); lid(r[1], key)
        return
    def ring(z, i): return [c+V((a,b,z)) for a,b in chamfer(x-i,y-i,bevel)]
    rows = [ring(-z,bevel*.6), ring(-z+bevel*.6,0), ring(z-bevel*.6,0), ring(z,bevel*.6)]
    for a, b in zip(rows, rows[1:]):
        for i in range(8): face([a[i],a[(i+1)%8],b[(i+1)%8],b[i]], key)
    lid(rows[0][::-1], key); lid(rows[-1], key)
def chamfer(x, y, c): return [(-x+c,-y),(x-c,-y),(x,-y+c),(x,y-c),(x-c,y),(-x+c,y),(-x,y-c),(-x,-y+c)]
def area(poly, z, key, n):
    pts = [V((x,y,z)) for x,y in poly]
    for tri in tessellate_polygon([pts]): face([pts[i] for i in tri], key, n=n)
@solid
def loft(rows, key, front=None, back=True, smooth=False):
    """Matching 2D outlines stacked in z. Works for concave shapes."""
    rings = [[V((x,y,z)) for x,y in o] for o,z in rows]
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)): face([a[i],a[(i+1)%len(a)],b[(i+1)%len(a)],b[i]], key)
    if back: area(rows[0][0], rows[0][1], key, -Z)
    area(rows[-1][0], rows[-1][1], front or key, Z)
@solid
def hoop(outer, inner, z0, z1, key, round_=0):
    """Flat frame between two outlines, with an optional raised ridge."""
    mid = [((a+c)/2,(b+d)/2) for (a,b),(c,d) in zip(outer,inner)]
    path = [(outer,z0),(outer,z1)]+([(mid,z1+round_)] if round_ else [])+[(inner,z1),(inner,z0),(outer,z0)]
    rings = [[V((x,y,z)) for x,y in o] for o,z in path]
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)): face([a[i],a[(i+1)%len(a)],b[(i+1)%len(a)],b[i]], key)
@solid
def star(p, R, r, k, depth, key, off=0, back=True):
    rim = [V(p)+V((cos(a),sin(a),0))*(r if i%2 else R) for i,a in enumerate(pi/2+off+j*pi/k for j in range(2*k))]
    for s in (1,-1) if back else (1,):
        for i in range(2*k): face([V(p)+Z*depth*s, rim[i], rim[(i+1)%(2*k)]], key, n=Z*s)

def ell(y, w, zc, d, e=.5, n=20, dx=0):
    """Pillow-shaped horizontal section."""
    pw = lambda q: copysign(abs(q)**e, q)
    return [V((dx+w*pw(sin(a)), y, zc+d*pw(cos(a)))) for a in (i*tau/n for i in range(n))]
@solid
def bag(rows, key, e=.5, n=20, warp=None, caps=True):
    rings = [ell(*r, e=e, n=n) for r in rows]
    if warp: rings = [[warp(p) for p in r] for r in rings]
    skin(rings, key)
    if caps:
        lid(rings[0][::-1], key); lid(rings[-1], key)
@solid
def sheet(grid, t, key):
    """A thick draped cloth from a point grid."""
    R, C = len(grid), len(grid[0])
    def nor(i, j):
        a = grid[min(i+1,R-1)][j]-grid[max(i-1,0)][j]
        b = grid[i][min(j+1,C-1)]-grid[i][max(j-1,0)]
        return a.cross(b).normalized()
    back = [[grid[i][j]-nor(i,j)*t for j in range(C)] for i in range(R)]
    skin(grid, key, wrap=False)
    rim = [(0,j) for j in range(C)]+[(i,C-1) for i in range(1,R)]+[(R-1,j) for j in range(C-2,-1,-1)]+[(i,0) for i in range(R-2,0,-1)]
    for a, b in zip(rim, rim[1:]+rim[:1]):
        face([grid[b[0]][b[1]],grid[a[0]][a[1]],back[a[0]][a[1]],back[b[0]][b[1]]], key)
    for i in range(R-1):
        for j in range(C-1): face([back[i][j+1],back[i][j],back[i+1][j],back[i+1][j+1]][::-1], key)

tree = None
def freeze():
    """Snapshot of the active part for dropping details onto its surface."""
    global tree
    vs, ps = [], []
    for _, pts, _, _ in groups[active]:
        ps.append(tuple(range(len(vs), len(vs)+len(pts)))); vs += pts
    tree = BVHTree.FromPolygons(vs, ps)
def snap(x, y, lift=.004, d=(0,0,-1), z=2):
    d = V(d); o = V((x,y,z)) if d.z else V((d.x*-2, y, x))
    p, n, *_ = tree.ray_cast(o, d)
    assert p is not None, ('missed', x, y)
    return p-d*lift
def dash(a, b, n, w=.0032, key='Thread'):
    a, b = V(a), V(b)
    s = (b-a).cross(V(n)).normalized()*w/2
    face([a-s,b-s,b+s,a+s], key, n=n)
def stitches(path, normals, gap=.017, fill=.62, w=.0032, key='Thread'):
    """Saddle stitching along a polyline."""
    pts = [V(p) for p in path]
    ns = normals if isinstance(normals, list) else [normals]*len(pts)
    d = [0]
    for a, b in zip(pts, pts[1:]): d.append(d[-1]+(b-a).length)
    def on(s):
        i = max(k for k in range(len(d)-1) if d[k] <= s+1e-9)
        t = (s-d[i])/max(1e-9, d[i+1]-d[i])
        return pts[i].lerp(pts[i+1], t), V(ns[i]).lerp(V(ns[i+1]), t)
    k = max(1, int(d[-1]/gap)); gap = d[-1]/k
    for i in range(k):
        a, n = on(gap*(i+.5-fill/2)); b, _ = on(gap*(i+.5+fill/2))
        dash(a, b, n, w, key)
def rivet(p, r=.007, key='Brass', axis=Z): lathe(p, [(-.002,r),(r*.45,r*.72),(r*.7,0)], key, 5, axis, caps=False)
def buckle(p, w, h, rot=None, key='Brass', bar=.008, t=.012):
    with at(p, rot):
        hoop([(-w,-h),(w,-h),(w,h),(-w,h)], [(-w+bar,-h+bar),(w-bar,-h+bar),(w-bar,h-bar),(-w+bar,h-bar)], -t/2, t/2, key)
        box((0,-h*.42,t*.55), (.0035,h*.62,.003), key)
def leaf(base, d, L, w, key, droop=.25, face_=Z, segs=3):
    """Folded blade. d is its heading, face_ roughly where the upper side looks."""
    base, d = V(base), V(d).normalized()
    side = d.cross(V(face_)).normalized(); up = side.cross(d)
    g1, g2 = object(), object()
    rows = []
    for k in range(segs+1):
        t = k/segs
        c = base+d*L*t-up*L*droop*t*t
        q = w*(sin(pi*min(1,.12+t*.88))**.75 if k < segs else 0)*(1 if t < .5 else 1.05)
        rows.append((c-side*q+up*q*.30, c, c+side*q+up*q*.30, t))
    for a, b in zip(rows, rows[1:]):
        face([a[0],a[1],b[1],b[0]], key, [(.02,a[3]),(.5,a[3]),(.5,b[3]),(.02,b[3])], g1, up)
        face([a[1],a[2],b[2],b[1]], key, [(.5,a[3]),(.98,a[3]),(.98,b[3]),(.5,b[3])], g2, up)
def spiral(c, axis, r0, r1, turns, w, key, n=20):
    axis = V(axis).normalized(); u = axis.orthogonal().normalized(); q = axis.cross(u)
    p = [V(c)+(u*cos(t*turns*tau)+q*sin(t*turns*tau))*(r0+(r1-r0)*t) for t in (i/n for i in range(n+1))]
    for a, b in zip(p, p[1:]): dash(a, b, axis, w, key)
def braid(path, normal, R, r, key, turns, n=4, up=None, steps=None, closed=True):
    """Two strands plaited round a path. The path is resampled evenly by index."""
    pts = [V(p) for p in path]; m = len(pts)
    fr = frames(pts, up if up is not None else normal, closed)
    for ph in (0, pi):
        strand = []
        for i, (p,t,u) in enumerate(fr):
            a = ph+tau*turns*i/(m if closed else m-1)
            strand.append(p+(u*cos(a)+t.cross(u)*sin(a))*R)
        tube(strand, r, key, n, closed=closed)
def bez(pts, n):
    """Catmull-Rom through points."""
    p = [V(q) for q in pts]; p = [p[0]*2-p[1]]+p+[p[-1]*2-p[-2]]
    out = []
    for i in range(1, len(p)-2):
        a, b, c, d = p[i-1:i+3]
        for k in range(n):
            t = k/n
            out.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return out+[p[-2]]
def shoulder_straps(x, lo, hi, zb, key='DarkLeather', w=.045, rise=.05, metal='Brass'):
    """Carry straps that hug the wearer's side and crest just over the top edge."""
    for s in (-1,1):
        path = bez([(s*x,hi-.05,zb+.05),(s*x,hi+rise*.7,zb+.045),(s*x*1.02,hi+rise,zb+.012),(s*x*1.08,hi-.03,zb-.016),
                    (s*x*1.2,(lo+hi)/2,zb-.022),(s*x*1.1,lo+.08,zb-.014),(s*x,lo+.03,zb+.012)], 1)
        ribbon(path, X, w, .010, key)
        buckle((s*x*1.15,lo+(hi-lo)*.30,zb-.022), w*.66, .022, turn(180,'Y'), metal)

# ------------------------------------------------------------------ assets
def satchel():
    part('Pack')
    def slump(p):
        k = p.y
        return V((p.x+.010*sin(k*9+.6), p.y-.020*max(0,p.x)*k*2+.006*sin(p.x*26), p.z+.007*sin(p.x*31+k*17)*(p.z > .1)))
    bag([(.0,.160,.120,.080),(.014,.190,.120,.104),(.06,.207,.122,.117),(.13,.212,.124,.121),(.21,.209,.122,.116),
         (.29,.202,.12,.108),(.37,.190,.116,.096),(.435,.172,.112,.080),(.452,.14,.112,.055)], 'Linen', .52, 24, slump)
    bag([(-.004,.160,.120,.082),(.010,.196,.120,.109),(.045,.213,.122,.122),(.082,.217,.123,.126),(.086,.210,.123,.120)],
        'SaddleLeather', .52, 24, slump)
    freeze()
    stitches([snap(-.18+.36*i/12,.071,.002) for i in range(13)], Z, .021, w=.004)
    # Cloth pocket with an ochre mend and big uneven cross-stitches.
    with at(snap(-.105,.150,-.006), turn(4) @ turn(-4,'X')):
        loft([([(x*1.0,y*1.0) for x,y in chamfer(.074,.066,.018)],0),([(x,y) for x,y in chamfer(.076,.068,.018)],.016),
              (chamfer(.062,.056,.016),.030)], 'PatchTeal', back=False)
        box((0,.066,.018), (.079,.010,.016), 'SaddleLeather')
        stitches([(-.066,.04,.0245),(-.066,-.046,.0245),(-.046,-.0615,.0245),(.046,-.0615,.0245),(.066,-.046,.0245),(.066,.04,.0245)], Z, .016)
        with at((.018,-.012,.0315), turn(-13)):
            box((0,0,0), (.032,.028,.0025), 'PatchOchre')
            for i in range(4):
                for px,py in ((-.024+.016*i,.028),(-.024+.016*i,-.028)):
                    dash((px-.004,py-.007,.0035),(px+.004,py+.007,.0035), Z, .003)
            for i in range(3):
                for px in (-.032,.032): dash((px-.007,-.015+.015*i,.0035),(px+.007,-.012+.015*i,.0035), Z, .003)
    # The flap hangs askew. Its hem runs downhill to the right.
    prof = [(.385,.012),(.448,.022),(.482,.075),(.484,.150),(.456,.212),(.400,.243),(.330,.256),(.225,.262)]
    grid = []
    for i, (y,z) in enumerate(prof):
        t = i/(len(prof)-1); front = max(0,(t-.45)/.55)
        row = []
        for j in range(11):
            s = j/5-1
            curl = abs(s)**3
            row.append(V((s*(.196+.018*t)+.010*sin(y*9+.6), y-front*(.052*s+.012*sin(s*7+1))-curl*.016*(1-front)-.012*(1-front)*s,
                          z-curl*(.030*front+.004)+.005*sin(s*8)*front)))
        grid.append(row)
    sheet(grid, .010, 'SaddleLeather')
    inset = [grid[i][0].lerp(grid[i][5],.09)+Z*.0025 for i in range(3,7)]
    hem = [grid[7][j].lerp(grid[6][j],.16)+Z*.0025 for j in range(11)]
    hem = [hem[0].lerp(hem[1],.45)]+hem[1:-1]+[hem[-1].lerp(hem[-2],.45)]
    right = [grid[i][10].lerp(grid[i][5],.09)+Z*.0025 for i in range(6,2,-1)]
    outward = [(-.3,.8,.5),(-.3,.5,.8),(-.3,.1,1),(-.2,0,1)]
    stitches(inset+hem+right, [V(o) for o in outward]+[Z]*11+[V((-o[0],o[1],o[2])) for o in outward[::-1]], .0165, w=.0038)
    # Closing strap and a buckle nobody ever straightened.
    freeze()
    strap = [snap(.030+.010*sin(i), .425-.024*i, .0055) for i in range(9)]
    z = strap[-1].z
    strap += [V((.040,.205,z+.004)),V((.043,.165,z-.006)),V((.047,.120,z-.014))]
    ribbon(strap, X, [.040]*11+[.026], .008, 'DarkLeather')
    buckle((.040,.232,z+.007), .035, .031, turn(-17), bar=.0095, t=.014)
    for y in (.187,.150): lathe((.0435,y,z-.004), [(0,.0045),(.007,.0045)], 'Brass', 6, Z)
    rivet((.031,.392,snap(.031,.392,.004).z+.004), .009)
    # Long messenger strap, knotted where it once tore.
    arch = bez([(-.196,.33,.10),(-.206,.44,.085),(-.150,.568,.075),(-.035,.634,.07),(.085,.624,.07),(.178,.535,.075),(.205,.43,.085),(.200,.33,.10)], 3)
    ribbon(arch, Z, .046, .010, 'DarkLeather')
    with at((-.112,.601,.0715), turn(34)):
        for dx, r in ((-.024,.021),(0,.025),(.024,.021)):
            lathe((dx-.013,0,0), [(0,r*.8),(.006,r),(.020,r),(.026,r*.8)], 'PatchOchre', 8, X, squash=1.35)
        leaf((-.004,.016,.026),(-.35,1,.25),.075,.013,'DriedBloom',.5)
        leaf((.004,-.016,.028),(-.2,-1,.35),.085,.013,'DriedBloom',.3)
    for s in (-1,1):
        with at((s*.204,.405,.090), turn(90,'Y')): hoop(chamfer(.031,.019,.008), chamfer(.023,.011,.005), -.0085, .0085, 'Brass')
    # Map scroll through its side loop.
    axis = V((.13,1,.02)).normalized(); c = V((.247,.262,.128))
    lathe(c, [(-.165,.027),(-.160,.032),(.160,.032),(.165,.027)], 'Parchment', 10, axis)
    for s in (-1,1): spiral(c+axis*s*.1665, axis*s, .004, .025, 2.2, .003, 'SaddleLeather', 16)
    lathe(c+axis*.075, [(0,.0345),(.014,.0345)], 'WaxRed', 10, axis)
    lathe(c+axis*.082+Z*.034, [(-.004,.016),(.005,.013),(.007,0)], 'WaxRed', 7, Z)
    for h in (-.085,.0): lathe(c+axis*h, [(0,.036),(.003,.0385),(.025,.0385),(.028,.036)], 'DarkLeather', 10, axis)
    box((.212,.225,.125), (.018,.052,.024), 'DarkLeather')
    # Brass bell, a gift from someone who worried.
    hook = V((-.236,.330,.150))
    part('Bell', hook)
    tube(bez([(-.205,.352,.140),(-.228,.350,.150),hook], 2), .0045, 'Thread', 4)
    tube([hook, hook-Y*.045], .004, 'Thread', 4)
    b = hook-Y*.092
    lathe(b, [(-.030,.0385),(-.024,.039),(-.014,.031),(.010,.027),(.028,.020),(.037,.008),(.048,.006)], 'Brass', 10)
    lathe(b, [(-.022,.0400),(-.018,.0385)], 'HammeredGold', 10)
    ball(b-Y*.033, .011, 'Steel', 6)

def wicker():
    rng = random.Random(22)
    part('Pack')
    zc, sq = .200, .74
    R = lambda y: .176+.082*(y/.50)**.8
    rows = [(0,R(0)-.012),(.008,R(0))]
    for k in range(1,12):
        y = .008+k*.0436
        rows.append((y,R(y)+(.0045 if k%2 else -.0015)))
    bag([(y,r,zc,r*sq) for y,r in rows], 'Wicker', .74, 24)
    freeze()
    ring = lambda y, r, n: ell(y, r, zc, r*sq, .74, n)
    braid(ring(.492,R(.49)+.004,32), Y, .0125, .0115, 'Willow', 8)
    tube(ring(.014,R(0)+.006,20), .013, 'Willow', 5, closed=True, up=Y)
    # Moss packing, then what the wood gave up today.
    lathe((0,.470,zc), [(0,.236),(.036,.200),(.060,0)], 'Moss', 12, squash=sq, caps=False)
    def sprig(p, tip, L, pairs, key, w):
        p, tip = V(p), V(p)+V(tip)
        mid = p.lerp(tip,.5)+V((0,.02,.012))
        path = bez([p,mid,tip],3)
        tube(path, [.0065-.0008*i for i in range(len(path))], 'FernLeaf', 4)
        for k in range(pairs):
            t = .30+.62*k/max(1,pairs-1); i = min(int(t*6),5)
            q = path[i].lerp(path[i+1],t*6-i); head = (path[i+1]-path[i]).normalized()
            for s in (-1,1):
                out = head*.75+V((s*.9,.05,.28*(k%2)-.05))
                leaf(q, out, L*(1.12-.45*t), w*(1.1-.4*t), key, .28, Z+Y*.5)
        leaf(tip, tip-mid+Z*.02, L*.9, w*.8, key, .1, Z)
    for x,z,dx,dy,k in ((-.115,.17,-.075,.225,4),(-.015,.13,-.015,.275,5),(.095,.15,.075,.235,4)):
        sprig((x,.50,z), (dx,dy,.0), .088, k, 'Silverleaf', .027)
    for x,z,dx,dy,dz in ((-.17,.25,-.085,.055,.03),(.185,.24,.075,.075,.02),(.03,.30,.055,.05,.075)):
        sprig((x,.505,z), (dx,dy,dz), .066, 2, 'FernLeaf', .022)
    # Moonveil caps crowd the front edge.
    for x,y,z,r,lean in ((-.095,.515,.285,.062,-.018),(.022,.512,.315,.046,.004),(.105,.515,.275,.055,.020),(-.165,.505,.240,.036,-.018)):
        h = r*1.35
        tube([(x-lean,y,z),(x-lean*.3,y+h*.6,z),(x,y+h,z)], [r*.30,r*.22,r*.26], 'Parchment', 6)
        ax = V((lean*2.2,1,.16))
        lathe((x,y+h,z), [(-.012,r*.50),(-.004,r*.98)], 'Parchment', 10, ax, caps=False)
        part('MushroomGlow')
        lathe((x,y+h,z), [(-.004,r*.98),(.006,r*1.02),(r*.42,r*.80),(r*.72,r*.42),(r*.82,0)], 'MoonveilGlow', 10, ax, caps=False, fit=True)
        part('Pack')
    # Harness: two uprights, one belt.
    for s in (-1,1):
        path = [V((s*.150,.512,zc+.105)), V((s*.150,.515,zc+.150))]+[snap(s*(.150-.022*i/7), .47-.062*i, .0075) for i in range(8)]
        ribbon(path, X, .036, .009, 'OiledLeather')
        p = snap(s*.1435,.355,.014)
        buckle(p, .028, .025, turn(-6,'X'))
        for y in (.16,.10): rivet(snap(s*.133,y,.012), .0065)
    belt = [V((p.x,p.y,p.z)) for p in ring(.232,R(.232)+.0095,20)]
    ribbon(belt, Y, .034, .009, 'DarkLeather', closed=True)
    shoulder_straps(.115, .02, .47, .028, 'OiledLeather', rise=.075)
    # Pruning sickle lashed across the front.
    with at((.008,.215,zc+R(.22)*sq+.026), turn(20)):
        lathe((0,-.130,0), [(0,.010),(.006,.0155),(.045,.0125),(.085,.0155),(.112,.0125),(.118,.009)], 'Walnut', 8)
        lathe((0,-.018,0), [(0,.0145),(.020,.0130)], 'Brass', 8)
        outer, inner = [], []
        for i in range(12):
            t = i/11; a = -.42*pi+t*1.28*pi
            outer.append((.082-.094*cos(a+.42*pi)-.006, .010+.094*sin(a+.42*pi)+.02*t))
            w = .026*sin(pi*(.12+.80*t))**.8*(1-t**6)+.0012
            q = .094-w
            inner.append((.082-q*cos(a+.42*pi)-.006, .010+q*sin(a+.42*pi)+.02*t))
        loft([(outer+inner[::-1],-.0035),(outer+inner[::-1],.0035)], 'Steel')
        for i in range(3): dash((outer[2+3*i][0],outer[2+3*i][1],.0042),(outer[4+3*i][0],outer[4+3*i][1],.0042), Z, .003)
        for y in (-.060,.0): 
            for k in (0,1): lathe((0,y+k*.009,-.004), [(0,.0195),(.007,.0195)], 'Thread', 8)
    # Flowers drying upside down from the rim.
    knot = V((-.268,.455,.265))
    part('DriedFlowers', knot)
    tube([(-.235,.488,.255),(-.262,.484,.265),knot], .0045, 'Thread', 4)
    lathe(knot-Y*.045, [(0,.0165),(.022,.0175)], 'Thread', 7)
    for i in range(8):
        a = i*2.4; spread = .010+.0052*i; L = .135+.030*((i*5)%4)/3
        tip = knot+V((cos(a)*spread*.75,-L-.02,sin(a)*spread+.012))
        tube([knot+V((cos(a)*.007,.012,sin(a)*.007)),knot-Y*.04+V((cos(a)*.007,0,sin(a)*.007)),tip], .0032, 'Willow', 3, caps=False)
        for k in range(5):
            b = k*tau/5+i
            leaf(tip+Y*.004, (cos(b)*.75,-1,sin(b)*.75), .034, .011, 'DriedBloom' if i%3 else 'PatchOchre', -.25, (cos(b),.4,sin(b)), 2)

def phial(p, r, h, key, n=6, tag='PhialGlow'):
    """Glowing dose, clear glass over it, cork and collar."""
    p = V(p); keep = active
    part(tag)
    lathe(p, [(0,r*.55),(r*.35,r*.86),(h*.52,r*.86),(h*.55,r*.6)], key, n, fit=True)
    part('Glass')
    lathe(p, [(-.002,r*.62),(r*.30,r),(h*.60,r),(h*.74,r*.46),(h*.86,r*.46)], 'Glass', n, caps=False)
    part(keep)
    lathe(p, [(h*.84,r*.58),(h*.90,r*.58)], 'Brass', 6)
    lathe(p, [(h*.90,r*.40),(h*1.03,r*.48)], 'Willow', 5)

def vialpack():
    part('Pack')
    for s in (-1,1):
        box((s*.222,.395,.052), (.017,.395,.020), 'Walnut', .006)
        lathe((s*.222,.782,.052), [(0,.026),(.016,.026),(.022,.013),(.034,.020),(.050,.017),(.066,0)], 'Brass', 7)
        lathe((s*.222,0,.052), [(0,.030),(.034,.028)], 'Brass', 6)
    for y in (.052,.735): box((0,y,.050), (.214,.017,.014), 'Walnut', .005)
    for s in (-1,1):
        for y in (.052,.735): rivet((s*.222,y,.072), .008)
    bag([(.030,.184,.158,.094),(.046,.195,.158,.106),(.42,.196,.160,.107),(.555,.190,.156,.101),(.596,.165,.152,.078)],
        'OiledLeather', .30, 20)
    # A row of herb drawers in the base.
    box((0,.112,.258), (.186,.066,.028), 'Walnut', .008)
    for i,x in enumerate((-.119,0,.119)):
        box((x,.112,.290), (.051,.048,.007), 'Walnut', .005)
        box((x,.128,.2985), (.026,.0125,.0025), 'Parchment')
        dash((x-.017,.131,.3017),(x+.017,.131,.3017), Z, .0025, 'WaxRed')
        dash((x-.017,.124,.3017),(x+.008,.124,.3017), Z, .0025, 'DarkLeather')
        lathe((x,.092,.296), [(0,.005),(.008,.005),(.012,.011),(.020,.006)], 'Brass', 6, Z)
    for s in (-1,1):
        for y in (.056,.168): box((s*.176,y,.262), (.017,.017,.031), 'Brass')
    # Bandolier: curved leather band, brass rails, five sprung cradles.
    bow = lambda x, z=.292: z-.55*x*x
    xs = [-.215+.043*i for i in range(11)]
    ribbon([(x,.318,bow(x,.277)) for x in xs], Y, .150, .010, 'DarkLeather')
    for y in (.252,.384):
        ribbon([(x,y,bow(x,.285)) for x in xs], Y, .013, .009, 'Brass')
    for s in (-1,1):
        stitches([(s*.205,.262,bow(.205,.284)),(s*.205,.374,bow(.205,.284))], Z, .016)
        rivet((s*.208,.384,bow(.208,.290)), .008); rivet((s*.208,.252,bow(.208,.290)), .008)
    for i, key in enumerate(('AmberGlow','EmeraldGlow','VioletGlow','EmeraldGlow','AmberGlow')):
        x = (i-2)*.0805; z = bow(x,.324); h = .176+(.012 if i == 2 else 0)
        phial((x,.232,z), .0315, h, key)
        lathe((x,.222,z), [(0,.018),(.008,.032),(.028,.0350)], 'Brass', 6, caps=False)
        lathe((x,.318,z), [(0,.0350),(.012,.0350)], 'Brass', 6, caps=False)
    # Lid with a pair of short closures.
    prof = [(.545,.050),(.598,.062),(.620,.110),(.620,.190),(.596,.252),(.540,.276),(.470,.284)]
    sheet([[V((s*(.194+.010*i/6), y-(.030*(1-abs(s))**1.0 if i == 6 else 0)-.012*abs(s)**4, z-.026*abs(s)**4)) for s in (j/4-1 for j in range(9))]
           for i,(y,z) in enumerate(prof)], .010, 'SaddleLeather')
    freeze()
    stitches([snap(-.183+.0366*i, .478-.026*(1-abs(-.183+.0366*i)/.2), .002) for i in range(11)], Z, .017)
    for s in (-1,1):
        ribbon([V((s*.112,.632,.150)),V((s*.112,.630,.200)),snap(s*.112,.594,.010),snap(s*.112,.545,.007),snap(s*.112,.500,.007),snap(s*.112,.474,.007)], X, .030, .008, 'DarkLeather')
        buckle(snap(s*.112,.520,.014), .024, .021)
    with at(snap(0,.512,.004)):
        lathe((0,0,0), [(0,.026),(.005,.026),(.009,.020)], 'HammeredGold', 12, Z)
        star((0,0,.010), .020, .007, 4, .005, 'Brass', back=False)
    # Canvas bedroll, cinched.
    c = V((0,.693,.158))
    lathe(c, [(-.200,.050),(-.190,.062),(-.114,.057),(0,.069),(.114,.057),(.190,.062),(.200,.050)], 'Canvas', 14, X)
    for s in (-1,1):
        lathe(c+X*(s*.112-.014), [(0,.062),(.028,.062)], 'DarkLeather', 14, X, caps=False)
        buckle(c+V((s*.112,.012,.065)), .021, .018, turn(-10,'X'))
        spiral(c+X*s*.201, X*s, .008, .046, 3, .006, 'DarkLeather', 26)
    # Copper-ringed alembic on the wearer's side bracket.
    b = V((.285,.300,.150))
    part('PhialGlow')
    lathe(b, [(-.047,.016),(-.036,.034),(-.012,.044),(.004,.0445),(.008,.040)], 'VioletGlow', 10, fit=True)
    part('Glass')
    lathe(b, [(-.052,.018),(-.040,.037),(-.012,.0495),(.012,.0475),(.034,.031),(.052,.015),(.082,.013)], 'Glass', 10, caps=False)
    part('Pack')
    lathe(b, [(.078,.017),(.090,.017),(.100,.024),(.120,.022),(.134,.010),(.138,0)], 'Brass', 8)
    tube(bez([b+V((.012,.114,0)),b+V((.036,.112,.012)),b+V((.046,.070,.022)),b+V((.045,.018,.030))],3), [.0095,.009,.0085,.008,.0075,.007,.0065,.006,.0055,.005], 'Brass', 6)
    lathe(b, [(-.020,.0515),(-.008,.0535),(.004,.0515)], 'Brass', 10)
    lathe(b, [(-.068,.026),(-.060,.029),(-.046,.027)], 'Brass', 8)
    tube([(.19,.292,.150),(.240,.292,.150)], .010, 'Brass', 5)
    tube([(.19,.240,.150),(.285,.240,.150)], .008, 'Brass', 5)
    # Field-notes pocket on the other flank.
    with at((-.196,.250,.158), turn(-90,'Y')):
        loft([(chamfer(.066,.085,.016),0),(chamfer(.066,.085,.016),.066),(chamfer(.054,.073,.014),.084)], 'SaddleLeather', back=False)
        box((0,.082,.042), (.070,.012,.048), 'DarkLeather', .005)
        for x,h,a in ((-.022,.150,5),(.018,.135,-7)):
            with at((x,.050,.042+x*.3), turn(a)): lathe((0,0,0), [(0,.018),(h,.018)], 'Parchment', 8)
        for e in (-1,1): stitches([(e*.046,.056,.0848),(e*.046,-.062,.0848)], Z, .017)
        rivet((0,.082,.090), .008)
    shoulder_straps(.120, .05, .62, .030, 'DarkLeather', rise=.0)

def gothic(w, y0, spring, apex, n=7):
    """Pointed arch, clockwise from bottom left. n points per flank of the crown."""
    # Each flank is a circular arc centred on the springing line.
    h = apex-spring; r = (w*w+h*h)/(2*w)
    top = atan2(h, r-w) if r > w else pi/2
    side = [(w-r+r*cos(top*k/n), spring+r*sin(top*k/n)) for k in range(n)]
    return [(-w,y0),(w,y0)]+side+[(0,apex)]+[(-x,y) for x,y in side[::-1]]
def oracle():
    part('Pack')
    W, B, S, A = .218, .045, .420, .785
    def arch(i): return gothic(W-i, B+i, S, A-i*1.35)
    loft([(arch(.018),.024),(arch(0),.042),(arch(0),.196),(arch(.016),.214)], 'Velvet', 'StarVelvet')
    for z in (.048,.170): hoop(arch(-.010), arch(.006), z, z+.018, 'HammeredGold')
    hoop(arch(-.004), arch(.034), .200, .226, 'HammeredGold', .010)
    # Plush piping inside the frame, then a slim second arch.
    line = [V((x,y,.217)) for x,y in arch(.041)]
    tube(line, .0068, 'Piping', 5, closed=True, up=Z)
    hoop(arch(.060), arch(.067), .212, .220, 'Brass')
    # Plinth and feet.
    box((0,.030,.122), (.236,.016,.112), 'HammeredGold', .007)
    box((0,.052,.122), (.226,.008,.106), 'Piping')
    for s in (-1,1):
        for z in (.050,.196): lathe((s*.195,0,z), [(0,.018),(.006,.024),(.018,.018)], 'HammeredGold', 8)
    # Pinnacles stand guard on both flanks.
    for s in (-1,1):
        x = s*.246
        box((x,.255,.122), (.021,.205,.024), 'Velvet', .005)
        for y,h,r in ((.062,.016,.029),(.300,.010,.027),(.462,.012,.030)): box((x,y,.122), (r,h,r+.002), 'HammeredGold', .004)
        lathe((x,.472,.122), [(0,.036),(.020,.026),(.105,.004)], 'HammeredGold', 4, smooth=False, off=pi/4)
        ball((x,.582,.122), .010, 'HammeredGold', 6)
        with at((x,.390,.1465)): hoop([(q*.95,p-.05) for q,p in gothic(.013,.0,.05,.085,2)], [(q,p-.05) for q,p in gothic(.007,.008,.05,.074,2)], 0, .004, 'Brass')
    # Safe-pocket lock: star mount, moon cradle, amethyst.
    c = V((0,.440,.216))
    star(c+Z*.004, .128, .050, 8, .012, 'Brass', back=False)
    lathe(c, [(.0,.088),(.014,.088),(.020,.080),(.020,.064),(.014,.060)], 'HammeredGold', 16, Z)
    moon = []
    for k in range(13):
        a = -pi/2+(k/12-.5)*1.50*pi; moon.append((.076*cos(a),.076*sin(a)))
    for k in range(11,0,-1):
        a = -pi/2+(k/12-.5)*1.22*pi; moon.append((.0590*cos(a),.015+.0625*sin(a)))
    with at(c+V((0,-.004,.018))): loft([(moon,0),(moon,.012)], 'Brass', back=False)
    for k in range(8):
        a = (k+.5)*tau/8; rivet(c+V((cos(a)*.081,sin(a)*.081,.016)), .006, 'Brass')
    part('LockGlow')
    lathe(c+Y*.006, [(.012,.050),(.026,.050),(.044,.034),(.050,.018)], 'VioletGlow', 8, Z, smooth=False, off=pi/8, fit=True)
    part('Pack')
    for k in range(4):
        a = k*pi/2+pi/4; q = c+V((cos(a)*.049,.006+sin(a)*.049,.022))
        box(q, (.007,.007,.010), 'HammeredGold')
    # The pocket below it, with keyhole.
    pocket = lambda i: [(x,y) for x,y in gothic(.096-i, .083+i, .175, .285-i*1.3, 4)]
    loft([(pocket(0),.210),(pocket(0),.226),(pocket(.010),.236)], 'Velvet', back=False)
    hoop(pocket(-.004), pocket(.009), .218, .238, 'HammeredGold')
    with at((0,.178,.236)):
        plate = [(x*.026,y*.036) for x,y in ((0,-1.1),(.62,-.7),(.8,0),(.62,.7),(0,1.1),(-.62,.7),(-.8,0),(-.62,-.7))]
        loft([(plate,0),([(x*.82,y*.82) for x,y in plate],.006)], 'HammeredGold', back=False)
        lathe((0,.007,.006), [(0,.008),(.0012,.008)], 'Obsidian', 8, Z)
        face([(-.003,.006,.0072),(.003,.006,.0072),(.006,-.018,.0072),(-.006,-.018,.0072)], 'Obsidian', n=Z)
    # Twin leather straps over the crown.
    for s in (-1,1):
        x = s*.141
        path = [(x,.640,.060),(x,.668,.090),(x,.672,.160),(x,.660,.222),(x,.620,.244),(x,.45,.243),(x,.25,.243),(x,.085,.241),(x,.040,.240),(x,.022,.225)]
        fr = ribbon(path, X, .033, .009, 'OiledLeather')
        for e in (-1,1): stitches([(x+e*.012,.605,.2486),(x+e*.012,.33,.2486)], Z, .021, w=.0026)
        buckle((x,.262,.250), .027, .027, key='HammeredGold')
        rivet((x,.150,.248), .007, 'HammeredGold'); rivet((x,.118,.248), .007, 'HammeredGold')
    # Finial.
    lathe((0,.768,.120), [(0,.030),(.012,.034),(.024,.022),(.044,.010),(.066,.008)], 'HammeredGold', 8)
    star((0,.858,.120), .062, .020, 4, .016, 'HammeredGold')
    part('LockGlow'); gem((0,.858,.120), .040, .013, 'VioletGlow', 6, Z); part('Pack')
    shoulder_straps(.105, .05, .585, .022, 'OiledLeather', rise=.02, metal='HammeredGold')
    # Star charms swing from gold brackets.
    for s, name in ((-1,'CharmLeft'),(1,'CharmRight')):
        tube([(s*.262,.440,.150),(s*.290,.452,.150),(s*.306,.440,.150)], .0055, 'HammeredGold', 5)
        hang = V((s*.306,.440,.150))
        part(name, hang)
        for k in range(3):
            with at(hang-Y*(.012+.019*k), turn(90*(k%2),'Y')):
                tube([(.0058*cos(a),.0115*sin(a),0) for a in (i*tau/6 for i in range(6))], .0022, 'Brass', 3, closed=True, up=Z)
        d = hang-Y*.102
        star(d, .040, .017, 5, .011, 'HammeredGold')
        part('Pack')

def techpack():
    part('Pack')
    w, y0, y1 = .222, .022, .665
    def shell(i, c=.022):      # one snipped corner, like the relic it honours
        return [(-w+c+i*.4,y0+i),(w-c-i*.4,y0+i),(w-i,y0+c+i*.4),(w-i,y1-.075-i*.4),(w-.075-i*.4,y1-i),(-w+c+i*.4,y1-i),(-w+i,y1-c-i*.4),(-w+i,y0+c+i*.4)]
    loft([(shell(.022),.026),(shell(0),.050),(shell(0),.205),(shell(.028),.236)], 'Obsidian')
    for z in (.066,.176): hoop(shell(-.006), shell(.004), z, z+.012, 'Brass')
    F = .236
    # Sliding shutter, folded over the top edge.
    outer = [(-.118,.440),(.092,.440),(.092,.632),(-.118,.632)]
    loft([(outer,F-.004),(outer,F+.012),([(-.112,.446),(.086,.446),(.086,.628),(-.112,.628)],F+.016)], 'Brass', back=False)
    ribbon([(-.013,.626,F+.007),(-.013,.652,F-.004),(-.013,.673,F-.032),(-.013,.673,F-.120)], X, .210, .009, 'Brass')
    slot = [(.020,.468),(.066,.468),(.066,.606),(.020,.606)]
    hoop([(.012,.460),(.074,.460),(.074,.614),(.012,.614)], slot, F+.014, F+.021, 'HammeredGold')
    face([(x,y,F+.0168) for x,y in slot], 'Obsidian', n=Z)
    for i in range(3): box((-.100+.013*i,.536,F+.0175), (.0032,.060,.0025), 'HammeredGold')
    with at((-.026,.536,F+.016)):
        star((0,0,.001), .028, .009, 4, .005, 'HammeredGold', back=False)
    part('SectorGlow')
    box((.043,.537,F+.0175), (.008,.058,.0025), 'CyanGlow')
    part('Pack')
    box((-.013,.432,F+.004), (.120,.006,.010), 'HammeredGold'); 
    # Status strip. Sector zero is the wide cell at the left.
    bez_o = [(-.150,.352),(.150,.352),(.160,.362),(.160,.392),(.150,.402),(-.150,.402),(-.160,.392),(-.160,.362)]
    bez_i = [(-.147,.360),(.147,.360),(.152,.365),(.152,.389),(.147,.394),(-.147,.394),(-.152,.389),(-.152,.365)]
    hoop(bez_o, bez_i, F-.004, F+.010, 'Brass')
    part('SectorGlow')
    x = -.146
    for i in range(9):
        ww = .056 if i == 0 else .0245
        box((x+ww/2,.377,F+.003), (ww/2-.0028,.0125,.004), 'CyanGlow')
        x += ww+.0043
    part('Pack')
    # Spindle hub with eight engraved sectors.
    h = V((0,.190,F))
    lathe(h, [(-.004,.116),(.006,.116),(.010,.108),(.010,.098),(.004,.094)], 'Brass', 24, Z)
    lathe(h, [(0,.094),(.0045,.094)], 'Obsidian', 24, Z)
    lathe(h, [(.004,.034),(.013,.034),(.018,.028),(.018,.018)], 'HammeredGold', 12, Z)
    box(h+Z*.018, (.010,.010,.003), 'Obsidian')
    def arc(r0, r1, a0, a1, z, key, n):
        for i in range(n):
            a, b = (a0+(a1-a0)*k/n for k in (i,i+1))
            face([h+V((r*sin(t),r*cos(t),z)) for r,t in ((r0,a),(r0,b),(r1,b),(r1,a))], key, [(0,0),(1,0),(1,1),(0,1)], n=Z)
    for k in range(8):
        a = k*tau/8; d = V((sin(a),cos(a),0))
        dash(h+d*.038+Z*.0055, h+d*.092+Z*.0055, Z, .0035, 'Brass')
    part('SectorGlow')
    arc(.042,.088,.07,tau/8-.07,.0065,'CyanGlow',3)
    for r,a,b in ((.062,1.05,2.7),(.078,1.9,3.8),(.062,3.5,4.9),(.080,4.3,5.9)): arc(r,r+.0045,a,b,.0062,'CyanGlow',6)
    # Rune traces leave the hub and find the edges.
    def trace(*pts):
        q = [V((x,y,F+.0012)) for x,y in pts]
        for a, b in zip(q, q[1:]): dash(a, b, Z, .0045, 'CyanGlow')
        lathe(q[-1]-Z*.001, [(0,.0065),(.003,.0065)], 'CyanGlow', 6, Z)
    for s in (-1,1):
        trace((s*.090,.118),(s*.118,.090),(s*.150,.090))
        trace((s*.112,.232),(s*.132,.252),(s*.132,.300),(s*.110,.322))
    trace((.070,.300),(.052,.318),(.052,.336))
    part('Pack')
    # Harness and bumpers make it a rucksack again.
    for s in (-1,1):
        xx = s*.183
        path = [(xx,.055,.244),(xx,.340,.2475),(xx,.560,.2475),(xx,.590,.240)] if s > 0 else [(xx,.055,.244),(xx,.340,.2475),(xx,.620,.2475),(xx,.655,.225),(xx,.676,.190),(xx,.676,.080)]
        ribbon(path, X, .030, .010, 'DarkLeather')
        buckle((xx,.455,.255), .023, .024, key='HammeredGold')
        rivet((xx,.300,.253), .007); rivet((xx,.080,.249), .007)
        box((s*.196,.040,.196), (.036,.028,.046), 'Brass', .009)
        box((s*.196,.040,.060), (.036,.028,.030), 'Brass', .009)
    # Plaited brass conduits.
    for s in (-1,1):
        path = bez([(s*.215,.545,.125),(s*.262,.542,.128),(s*.297,.470,.132),(s*.300,.350,.135),(s*.297,.215,.132),(s*.262,.142,.128),(s*.215,.140,.125)],4)
        braid(path, Z, .0088, .0082, 'Brass', 6.5, 4, closed=False)
        for y in (.545,.140):
            lathe((s*.212,y,.125), [(0,.026),(.016,.026),(.022,.020),(.034,.020)], 'HammeredGold', 8, X*s)
    shoulder_straps(.115, .04, .60, .030, 'DarkLeather', rise=.0, metal='HammeredGold')
    # Capacitor cradle; the cell itself floats free.
    lathe((0,.664,.125), [(0,.052),(.012,.052),(.018,.042),(.022,.026)], 'HammeredGold', 10)
    for k in range(3):
        a = k*tau/3+pi/2; d = V((cos(a),0,sin(a)))
        tube([V((0,y,.125))+d*r for y,r in ((.676,.036),(.700,.064),(.735,.070),(.758,.052))], [.0085,.008,.0065,.002], 'Brass', 5)
    o = V((0,.780,.125))
    part('Capacitor', o)
    gem(o, .160, .037, 'CyanGlow', 6)
    with at(o, turn(16) @ turn(10,'X')):
        tube([(.056*cos(a),0,.056*sin(a)) for a in (i*tau/18 for i in range(18))], .0038, 'HammeredGold', 4, closed=True, up=Y)
        for k in range(3):
            a = k*tau/3; box((.056*cos(a),0,.056*sin(a)), (.007,.007,.007), 'HammeredGold')

def hipkit():
    part('Belt')
    a_, b_, yb = .272, .195, .405
    def rim(t, out=0): 
        n = V((sin(t)/a_,0,cos(t)/b_)).normalized()
        return V((a_*sin(t),yb-.012*(1-cos(2*t))/2,b_*cos(t)))+n*out, n
    def seat(t, out=0, dy=0):
        p, n = rim(t, out); return p+Y*dy, Matrix.Rotation(atan2(n.x,n.z),3,'Y')
    ts = [i*tau/40 for i in range(40)]
    ribbon([rim(t)[0] for t in ts], Y, .072, .012, 'DarkLeather', closed=True)
    for e in (-1,1):
        path = [rim(i*tau/40,.0072)[0]+Y*e*.028 for i in range(41)]
        stitches(path, [rim(i*tau/40)[1] for i in range(41)], .026, w=.0034)
    # Broad buckle, keeper and a loose tongue of belt.
    p, r = seat(0,.014)
    with at(p, r):
        O = chamfer(.060,.054,.016); I = chamfer(.043,.037,.010)
        hoop(O, I, -.006, .008, 'HammeredGold', .006)
        box((-.006,0,.013), (.040,.0055,.004), 'Brass')
        box((-.044,0,.010), (.006,.036,.006), 'Brass')
        for s in (-1,1):
            for t in (-1,1): rivet((s*.045,t*.039,.012), .0055, 'Brass')
    ribbon([rim(t,o)[0]+Y*d for t,o,d in ((.12,.012,0),(.24,.017,0),(.36,.017,-.004),(.46,.024,-.016),(.53,.034,-.040))], Y, [.056,.056,.056,.054,.026], .008, 'OiledLeather')
    for t in (.20,.30): lathe(rim(t,.020)[0], [(0,.0055),(.003,.0055)], 'Brass', 6, rim(t)[1])
    # Twin component pouches.
    for s, tint in ((-1,'SaddleLeather'),(1,'SaddleLeather')):
        p, r = seat(s*.93, .008)
        with at(p, r @ turn(s*3)):
            for e in (-1,1): box((e*.036,-.004,.006), (.011,.048,.006), 'OiledLeather')
            bag([(-.192,.044,.042,.026),(-.184,.059,.042,.037),(-.140,.068,.044,.042),(-.080,.064,.040,.036),(-.036,.054,.034,.025),(-.030,.045,.034,.018)], tint, .55, 16)
            prof = [(-.030,.006),(-.018,.022),(-.020,.050),(-.040,.074),(-.072,.087),(-.108,.0905)]
            grid = [[V((q*(.061+.007*i/5)*(1 if i < 5 else .86), y-(.022*(1-q*q) if i == 5 else 0)+(0 if i < 5 else .012)-.006*q**4, z-.016*q**4)) for q in (j/3-1 for j in range(7))] for i,(y,z) in enumerate(prof)]
            sheet(grid, .007, 'OiledLeather')
            stitches([grid[5][j].lerp(grid[4][j],.20)+Z*.002 for j in range(7)], Z, .0145, w=.003)
            lathe((0,-.112,.090), [(0,.013),(.005,.012),(.009,.006)], 'Brass', 8, Z)
            stitches([(-.050,-.152,.0855),(0,-.158,.0885),(.050,-.152,.0855)], Z, .015, w=.003)
    # Something still poking out of one of them.
    p, r = seat(.93,.008)
    with at(p, r):
        for x,d,k in ((-.040,(-.45,1,.35),'Silverleaf'),(-.052,(-.95,.75,.25),'Silverleaf'),(-.030,(.05,1,.5),'FernLeaf')):
            leaf((x,-.028,.045), d, .068, .017, k, .3, Z)
    # Spellbook in its holster, wearer's right.
    p, r = seat(-1.86, .010)
    with at(p, r):
        for e in (-1,1): box((e*.034,-.010,.004), (.011,.052,.006), 'DarkLeather')
        with at((0,-.118,.040), turn(-4)):
            box((0,0,0), (.054,.080,.020), 'Parchment')
            for e in (-1,1): box((0,.0,e*.022), (.060,.086,.0045), 'PatchTeal', .003)
            box((-.058,0,0), (.006,.086,.026), 'PatchTeal', .003)
            for y in (-.050,.050): box((-.059,y,0), (.0075,.006,.028), 'Brass')
            for sx,sy in ((1,1),(-1,1)): box((sx*.047,sy*.073,.0235), (.014,.014,.006), 'Brass', .003)
            star((0,.024,.0265), .030, .011, 4, .006, 'HammeredGold', back=False)
            part('KitGlow'); gem((0,.024,.031), .016, .008, 'CyanGlow', 6, Z); part('Belt')
        loft([([(x,y-.160) for x,y in chamfer(.068,.054,.012)],.008),([(x,y-.160) for x,y in chamfer(.069,.055,.012)],.066),([(x,y-.160) for x,y in chamfer(.060,.046,.010)],.076)], 'OiledLeather')
        stitches([(-.054,-.118,.0772),(-.054,-.195,.0772),(-.045,-.2015,.0772),(.045,-.2015,.0772),(.054,-.195,.0772),(.054,-.118,.0772)], Z, .015, w=.003)
        ribbon([(.038,-.024,.012),(.038,-.022,.050),(.038,-.045,.0735),(.038,-.120,.0795),(.038,-.150,.081)], X, .022, .006, 'DarkLeather')
        rivet((.038,-.138,.084), .008)
    # Hip lantern, wearer's left. Kept whole so it can swing from its hook.
    p, r = seat(1.86, .010)
    with at(p, r):
        box((0,-.004,.005), (.017,.050,.007), 'OiledLeather')
        tube([(0,-.022,.010),(0,-.026,.036),(0,-.044,.048),(0,-.060,.042)], .0058, 'Brass', 5)
        hook = M @ V((0,-.048,.048))
        part('HipLantern', hook)
        c = V((0,-.40,.056))
        tube([c+V((.0185*cos(q),.338+.0185*sin(q),0)) for q in (i*tau/10 for i in range(10))], .0045, 'Brass', 4, closed=True, up=Z)
        lathe(c, [(.0,.050),(.010,.061),(.030,.061),(.040,.050)], 'Brass', 8)
        lathe(c, [(.225,.058),(.232,.069),(.242,.069),(.275,.036),(.298,.024),(.306,.026),(.316,.010),(.322,.008)], 'Brass', 8)
        lathe(c, [(.226,.0705),(.234,.0705)], 'HammeredGold', 8)
        for k in range(8):
            q = k*tau/8; d = V((sin(q),0,cos(q)))
            if k%2 == 0: tube([c+d*.052+Y*.036, c+d*.064+Y*.130, c+d*.056+Y*.230], .0048, 'Brass', 4)
        lathe(c, [(.128,.0665),(.137,.0665)], 'Brass', 8, caps=False)
        part('LanternGlass')
        lathe(c, [(.040,.046),(.130,.058),(.228,.050)], 'Glass', 8, caps=False)
        part('LanternGlow')
        lathe(c, [(.040,.026),(.075,.036),(.125,.034),(.175,.018),(.212,0)], 'AmberGlow', 8, fit=True)
        part('Belt')

ASSETS = [
 (satchel, 'pack_apprentice_satchel_v4', .55, .65, 'Apprentice satchel', 'Tier 0'),
 (wicker,  'pack_herbalist_wicker_v4',   .62, .82, 'Herbalist wicker', 'Tier 1'),
 (vialpack,'pack_alchemist_vialpack_v4', .65, .85, 'Alchemist vialpack', 'Tier 2'),
 (oracle,  'pack_oracle_reliquary_v4',   .68, .92, 'Oracle reliquary', 'Tier 3'),
 (techpack,'pack_sector_zero_techpack_v4',.64,.86, 'Sector Zero techpack', 'Rare'),
 (hipkit,  'gear_hip_pouches_lantern_v4',.75, .48, 'Expedition hip kit', 'Belt'),
]

# ------------------------------------------------------------------ export
def build(draw, name, width, height):
    global M, active
    bpy.ops.wm.read_factory_settings(use_empty=True)
    groups.clear(); pivots.clear(); M = Matrix(); active = 'Pack'
    draw()
    pts = [p for fs in groups.values() for f in fs for p in f[1]]
    lo = V([min(p[i] for p in pts) for i in range(3)]); hi = V([max(p[i] for p in pts) for i in range(3)])
    size = hi-lo
    sx, sy = width/size.x, height/size.y
    sz = sqrt(sx*sy)
    belt = name.startswith('gear')
    mid = V(((lo.x+hi.x)/2, lo.y, (lo.z+hi.z)/2 if belt else lo.z))
    print(f'{name}: drawn {size.x:.3f} x {size.y:.3f} x {size.z:.3f}, fitted by {sx:.3f} {sy:.3f}')
    assert .88 < sx < 1.12 and .88 < sy < 1.12, 'too far from the brief to stretch'
    f = 1 if belt else -1
    def place(p):       # to Godot space, then to Blender's Z up
        q = p-mid; x, y, z = q.x*sx*f, q.y*sy, q.z*sz*f
        return V((x,-z,y))
    objs, tris = [], 0
    for title, fs in groups.items():
        verts, index, polys, uvs, ids, soft, slots = [], {}, [], [], [], [], []
        origin = place(pivots[title]) if title in pivots else V((0,0,0))
        for num, (key, ps, uv, g) in enumerate(fs):
            if key not in slots: slots.append(key)
            loop = []
            for i, p in enumerate(ps):
                k = (id(g), *(round(c*2e5) for c in p)) if g else (num, i)
                if k not in index: index[k] = len(verts); verts.append(place(p)-origin)
                loop.append(index[k])
            if len(set(loop)) < 3: continue
            polys.append(loop); uvs += uv; ids.append(slots.index(key)); soft.append(g is not None)
        me = bpy.data.meshes.new(title)
        me.from_pydata(verts, [], polys)
        for k in slots: me.materials.append(material(k))
        me.polygons.foreach_set('material_index', ids)
        me.polygons.foreach_set('use_smooth', soft)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for u in uvs for c in u])
        me.update()
        me.calc_loop_triangles(); tris += len(me.loop_triangles)
        ob = bpy.data.objects.new(title, me); ob.location = origin
        bpy.context.collection.objects.link(ob); objs.append(ob)
    print(f'  {tris} tris, {len(objs)} nodes, {len(bpy.data.materials)} materials')
    bpy.ops.object.select_all(action='SELECT')
    path = OUT/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_materials='EXPORT', export_image_format='AUTO')
    print(f'  {path.stat().st_size:,} bytes')
    assert BUDGET[0] <= tris <= BUDGET[1], (name, tris)

# ------------------------------------------------------------------ proof
def bc(p): return V((p[0],-p[2],p[1]))
def studio(w, h):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.sample_clamp_indirect = 4
    device = 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = device = 'GPU'
    except Exception as e: print('OPTIX unavailable:', e)
    print('Cycles on', device)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.world = bpy.data.worlds.new('Twilight'); sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes['Background']
    bg.inputs[0].default_value = (.22,.24,.52,1); bg.inputs[1].default_value = .55
    try:        # gentle bloom, Blender 5 compositor
        ng = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
        ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        a, b, c = (ng.nodes.new(k) for k in ('CompositorNodeRLayers','CompositorNodeGlare','NodeGroupOutput'))
        b.inputs['Type'].default_value = 'Bloom'
        b.inputs['Threshold'].default_value = 1.3; b.inputs['Strength'].default_value = .22; b.inputs['Size'].default_value = .35
        ng.links.new(a.outputs['Image'], b.inputs['Image']); ng.links.new(b.outputs['Image'], c.inputs[0])
        sc.compositing_node_group = ng
    except Exception as e: print('bloom skipped:', e)
    return sc
def lamp(pos, target, power, col, size):
    d = bpy.data.lights.new('Studio','AREA'); d.energy, d.color, d.shape, d.size = power, col, 'DISK', size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o)
    o.location = bc(pos); o.rotation_euler = (bc(target)-o.location).to_track_quat('-Z','Y').to_euler()
def camera(sc, eye, target, lens):
    d = bpy.data.cameras.new('Cam'); d.lens = lens; o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o); sc.camera = o
    o.location = bc(eye); o.rotation_euler = (bc(target)-o.location).to_track_quat('-Z','Y').to_euler()
def paint(name, col, rough=.8, metal=0, glow=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF']
    c = [(v/255)**2.2 for v in rgb(col)]+[1]
    for k, v in (('Base Color',c),('Roughness',rough),('Metallic',metal),('Emission Color',c),('Emission Strength',glow)): p.inputs[k].default_value = v
    return m
def bring(path, pos, yaw):
    old = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.context.scene.objects if o not in old]
    for o in new:
        if not o.parent: o.matrix_world = Matrix.Translation(bc(pos)) @ Matrix.Rotation(radians(yaw),4,'Z') @ o.matrix_world
    bpy.context.view_layer.update()
    n = 0
    for o in new:
        if o.type == 'MESH': o.data.calc_loop_triangles(); n += len(o.data.loop_triangles)
    return new, n
def slab(c, half, mat, bevel=.012):
    bpy.ops.mesh.primitive_cube_add(size=2, location=bc(c))
    o = bpy.context.object; o.scale = (half[0],half[2],half[1]); bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new('b','BEVEL'); b.width = bevel; b.segments = 3
    o.data.materials.append(mat)
def text(body, pos, size, mat, font, align='CENTER'):
    d = bpy.data.curves.new('Label','FONT'); d.body, d.size, d.align_x = body, size, align
    if font: d.font = font
    d.materials.append(mat)
    o = bpy.data.objects.new('Label', d); bpy.context.collection.objects.link(o)
    o.location = bc(pos); o.rotation_euler = (pi/2,0,0)
def lights(c=(0,.8,0), k=1):
    lamp((c[0]-3.2,c[1]+3.2,c[2]+4.2), c, 330*k, (1,.80,.60), 1.9)
    lamp((c[0]+3.8,c[1]+1.6,c[2]+3.0), c, 120*k, (.56,.60,1), 2.6)
    lamp((c[0]+2.0,c[1]+3.2,c[2]-3.0), c, 260*k, (.52,.72,1), 1.6)
    lamp((c[0]-3.0,c[1]+1.8,c[2]-2.4), c, 150*k, (.80,.42,1), 1.6)
def fonts():
    res = []
    for f in ('georgia.ttf','segoeui.ttf'):
        try: res.append(bpy.data.fonts.load('C:/Windows/Fonts/'+f))
        except Exception: res.append(None)
    return res
def lineup():
    sc = studio(1600, 900)
    stone, dark = paint('Stage','2b2c55',.72), paint('Backdrop','171a3c',.95)
    gold, cream, blue = paint('Inlay','c98d34',.35,.85), paint('Cream','f6e6c2',.6,0,.62), paint('Tier','86d8dc',.6,0,.62)
    slab((0,-.10,1.10), (2.30,.10,.52), stone)
    slab((0,.31,.02), (2.30,.51,.58), stone)
    for y, z in ((-.012,1.62),(.808,.60)): slab((0,y-.004,z+.001), (2.30,.005,.003), gold, .001)
    slab((0,-.3,2.4), (9,.1,2.0), dark); slab((0,3,-2.6), (12,5,.1), dark)
    serif, sans = fonts()
    order = [(1,-1.22),(3,0),(4,1.22)], [(0,-1.22),(5,0),(2,1.22)]
    order = [(2,-1.22),(3,0),(4,1.22)], [(0,-1.22),(1,0),(5,1.22)]
    for row, (y, z, front) in zip(order, ((.82,.10,.605),(0,1.17,1.625))):
        for i, x in row:
            _, name, w, h, title, tier = ASSETS[i]
            yaw = (0 if name.startswith('gear') else 180)+(16 if x <= 0 else -16)
            objs, n = bring(OUT/(name+'.glb'), (x,y,z), yaw)
            lo = min((o.matrix_world@v.co).y for o in objs if o.type == 'MESH' for v in o.data.vertices)
            hi = max((o.matrix_world@v.co).y for o in objs if o.type == 'MESH' for v in o.data.vertices)
            for o in objs:
                if not o.parent: o.location.y -= (lo+hi)/2+z     # centre depth on the stage line
            text(title, (x,y-.092,front+.004), .062, cream, serif)
            text(f'{tier}   /   {n:,} tris   /   {w:.2f} x {h:.2f} m', (x,y-.146,front+.004), .034, blue, sans)
    lights((0,.9,.6), 1.55)
    camera(sc, (0,2.35,9.2), (0,.79,.6), 85)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('sheet', SHEET, SHEET.stat().st_size)
def closeups(folder, only):
    folder = Path(folder); folder.mkdir(parents=True, exist_ok=True)
    for _, name, w, h, *_ in ASSETS:
        if only and not any(k in name for k in only): continue
        sc = studio(1500, 900)
        slab((0,-.1,0), (6,.1,6), paint('Floor','2b2c55'))
        base = 0 if name.startswith('gear') else 180
        bring(OUT/(name+'.glb'), (-.48,0,0), base+24); bring(OUT/(name+'.glb'), (.48,0,0), base+180-30)
        lights((0,.45,0), 1.0)
        camera(sc, (0,1.25,4.2), (0,.42,0), 85)
        sc.render.filepath = str(folder/(name+'.png')); bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    mode = os.getenv('W22_MODE','both')
    only = [k for k in os.getenv('W22_ONLY','').split(',') if k]
    OUT.mkdir(parents=True, exist_ok=True); SHEET.parent.mkdir(parents=True, exist_ok=True)
    try:
        if mode in ('build','both'):
            for draw, name, w, h, *_ in ASSETS:
                if not only or any(k in name for k in only): build(draw, name, w, h)
        if os.getenv('W22_QA'): closeups(os.environ['W22_QA'], only)
        if mode in ('proof','both'): lineup()
    except Exception:
        import traceback; traceback.print_exc(); sys.stdout.flush(); os._exit(1)
