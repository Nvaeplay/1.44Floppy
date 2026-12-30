"""W3-5 Monsters, Bosses & Magical Woodland Wildlife. Blender 5.3 background mode.

  blender -b --factory-startup --python build_monsters_2_pack.py              build all + proof sheet
  blender -b --factory-startup --python build_monsters_2_pack.py -- build golem,fox
  blender -b --factory-startup --python build_monsters_2_pack.py -- sheet
  blender -b --factory-startup --python build_monsters_2_pack.py -- look fox 35 C:/tmp/fox.png

All authoring coordinates are Godot metres: x right, y up, +z is the creature's front.
Only the last mesh conversion changes axes. Occlusion is baked into vertex colour, so
each GLB carries at most two small greyscale stroke textures.
"""
import bpy, bmesh, sys, json, struct, math, traceback
import numpy as np
from math import sin, cos, pi, tau, radians
from pathlib import Path
from contextlib import contextmanager
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB/'assets/models_v4_pack/monsters_2'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_15_monsters_2.png'
LIMITS = (900, 12000)
A = np.array
UP = A((0., 1., 0.))
FRONT = A((0., 0., 1.))

# ------------------------------------------------------------------ colour
def rgb(h):
    return A([int(h[i:i+2], 16)/255 for i in (0, 2, 4)]) if isinstance(h, str) else A(h, float)
def ramp(t, *cols):
    t = min(max(float(t), 0), 1)*(len(cols)-1)
    i = min(int(t), len(cols)-2)
    return rgb(cols[i])*(1-t+i)+rgb(cols[i+1])*(t-i)
def linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .04045, c/12.92, ((c+.055)/1.055)**2.4)
def smoothstep(a, b, x):
    t = min(max((x-a)/(b-a), 0), 1)
    return t*t*(3-2*t)
def unit(v):
    v = A(v, float)
    return v/max(np.linalg.norm(v), 1e-9)

# ------------------------------------------------------------------ materials
# texture, roughness, metallic, emission, strength, alpha, double sided
MATS = {
    'Stone': ('stone', .86, 0, None, 0, 1, 0), 'Moss': ('stone', .95, 0, None, 0, 1, 1),
    'Wood': ('fiber', .74, 0, None, 0, 1, 0), 'Cloth': ('fiber', .88, 0, None, 0, 1, 1),
    'Plume': ('fiber', .78, 0, None, 0, 1, 1), 'Fur': ('fiber', .80, 0, None, 0, 1, 0),
    'Obsidian': (None, .24, .15, None, 0, 1, 0), 'Bone': (None, .46, 0, None, 0, 1, 0),
    'Flesh': (None, .30, 0, None, 0, 1, 0), 'Void': (None, .95, 0, None, 0, 1, 1),
    'Iron': ('stone', .42, .65, None, 0, 1, 0), 'Gold': (None, .31, .72, 'ff9a1f', .16, 1, 0),
    'Amethyst': (None, .16, .05, '8b35ff', .55, 1, 0),
    'GlowCyan': (None, .3, 0, '16d9ff', 2.3, 1, 1), 'GlowAmber': (None, .25, 0, 'ff9d12', 1.25, 1, 1),
    'GlowViolet': (None, .3, 0, '8a2cff', 1.7, 1, 1), 'GlowPink': (None, .3, 0, 'ff2fb4', 1.6, 1, 1),
    'GlowStar': (None, .3, 0, 'b9e2ff', 2.1, 1, 1), 'GlowMint': (None, .2, 0, '9dffd2', .85, 1, 1),
    'Gel': (None, .07, 0, '0a7a4c', .22, .46, 0),
    'CoreRamp': (('0a8f5a', '35d86a', 'c5ff4d', '6dffd9'), .3, 0, 'ramp', .75, 1, 0),
    'TailRamp': (('000000', '000000', '2c1470', '8a63ff', '9fe6ff', 'e6fbff'), .7, 0, 'ramp', 1.35, 1, 0),
    'SpectreRamp': (('000000', '000000', '12063a', '4a1fc4', '18b8ff'), .85, 0, 'ramp', 1.5, 1, 1),
}
def noise(size, sx, sy, seed):
    """Tileable gaussian noise; the filter runs in the frequency domain."""
    f = np.fft.fft2(np.random.default_rng(seed).normal(size=(size, size)))
    ky, kx = np.meshgrid(np.fft.fftfreq(size)*size, np.fft.fftfreq(size)*size, indexing='ij')
    n = np.fft.ifft2(f*np.exp(-(kx/sx)**2-(ky/sy)**2)).real
    return (n-n.mean())/n.std()
def detail(kind):
    s = 256
    if kind == 'stone':
        q = .5*noise(s, 5, 5, 3)+.34*noise(s, 17, 14, 4)+.2*noise(s, 60, 60, 5)
        q = .55*q+.45*np.round(q*2.2)/2.2
        crack = np.abs(noise(s, 7, 7, 9))
        g = .86+.075*q-.17*np.clip(1-crack*17, 0, 1)
    else:   # long brush strokes along v
        q = .42*noise(s, 26, 2.2, 11)+.42*noise(s, 60, 4, 12)+.12*noise(s, 90, 30, 13)
        q = .6*q+.4*np.round(q*2)/2
        g = .85+.105*q
    return np.clip(g, .42, 1)
def image(name, arr, data=False):
    im = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=False)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    px = np.ones((*arr.shape[:2], 4), np.float32)
    px[..., :3] = np.clip(arr, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.update(); im.pack()
    return im
def material(key):
    if key in bpy.data.materials: return bpy.data.materials[key]
    tex, rough, metal, glow, power, alpha, double = MATS[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m.use_backface_culling = not double
    nt = m.node_tree
    p = nt.nodes['Principled BSDF'].inputs
    p['Roughness'].default_value, p['Metallic'].default_value = rough, metal
    p['Alpha'].default_value = alpha
    if alpha < 1: m.surface_render_method = 'BLENDED'
    vc = nt.nodes.new('ShaderNodeVertexColor'); vc.layer_name = 'Col'
    base = vc.outputs[0]
    if isinstance(tex, str):
        im = bpy.data.images.get(tex)
        if not im:
            g = detail(tex)
            im = image(tex, np.repeat(g[..., None], 3, 2))
            dx, dy = (np.roll(g, 1, 1)-np.roll(g, -1, 1))*3.2, (np.roll(g, 1, 0)-np.roll(g, -1, 0))*3.2
            v = np.stack((dx, dy, np.ones_like(g)), -1)
            image(tex+'_n', .5+.5*v/np.linalg.norm(v, axis=-1, keepdims=True), True)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = im
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs[0].default_value = 1
        nt.links.new(t.outputs[0], mix.inputs[6]); nt.links.new(base, mix.inputs[7])
        base = mix.outputs[2]
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images[tex+'_n']
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = .7
        nt.links.new(t.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], p['Normal'])
    nt.links.new(base, p['Base Color'])
    if glow == 'ramp':
        arr = np.repeat(A([ramp(i/127, *tex) for i in range(128)])[:, None], 16, 1)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = image(key, arr); t.extension = 'EXTEND'
        nt.links.new(t.outputs[0], p['Emission Color'])
    elif glow:
        p['Emission Color'].default_value = (*linear(rgb(glow)), 1)
    p['Emission Strength'].default_value = power
    return m

# ------------------------------------------------------------------ mesh store
GROUPS = {}
XF = [np.eye(4)]
rng = np.random.default_rng(1)
def reset(seed):
    global rng
    GROUPS.clear(); XF[:] = [np.eye(4)]
    rng = np.random.default_rng(seed)
def group(name, pivot=(0, 0, 0)):
    global cur
    cur = GROUPS.setdefault(name, dict(pivot=A(pivot, float), parts=[]))['parts']
def move(x=0, y=0, z=0): return A(Matrix.Translation((x, y, z)))
def turn(deg, axis, about=(0, 0, 0)):
    a = Vector(about)
    return A(Matrix.Translation(a) @ Matrix.Rotation(radians(deg), 4, Vector(axis)) @ Matrix.Translation(-a))
MIRROR = np.diag([-1., 1, 1, 1])
@contextmanager
def xf(*ms):
    m = XF[-1]
    for k in ms: m = m @ k
    XF.append(m)
    try: yield
    finally: XF.pop()
def add(V, F, mat, col, params=None, smooth=True, fix=True, grain=None, size=.62, sharp=48):
    """params: per face, per corner (u, t), both 0..1, handed to col(p, u, t)."""
    V = A(V, float)
    W = V @ XF[-1][:3, :3].T + XF[-1][:3, 3]
    F = [tuple(f) for f in F]
    if params is None: params = [[(.5, .5)]*len(f) for f in F]
    if fix:
        c = W.mean(0)
        vol = sum(np.dot(W[f[0]]-c, np.cross(W[f[i]]-c, W[f[i+1]]-c)) for f in F for i in range(1, len(f)-1))
        if vol < 0:
            F = [f[::-1] for f in F]; params = [list(q)[::-1] for q in params]
    fn = col if callable(col) else (lambda p, u, t, c=rgb(col): c)
    C = [[fn(V[i], *q) for i, q in zip(f, ps)] for f, ps in zip(F, params)]
    if MATS[mat][3] == 'ramp':
        uv = [[(.5, .02+.96*t) for u, t in ps] for ps in params]
    elif grain is not None:
        g = unit(grain); b = unit(np.cross(g, (.31, .22, .93))); c = np.cross(g, b)
        o = rng.random()
        uv = [[((V[i]@b+V[i]@c)/size+o, V[i]@g/size+o) for i in f] for f in F]
    else:
        uv = []
        for f in F:
            n = np.abs(np.cross(V[f[1]]-V[f[0]], V[f[2]]-V[f[0]]))
            k = int(np.argmax(n)); a, b = ((2, 1), (0, 2), (0, 1))[k]
            uv.append([(V[i][a]/size, V[i][b]/size) for i in f])
    cur.append(dict(V=W, F=F, mat=mat, C=C, uv=uv, smooth=smooth, sharp=sharp))
def surface(groups=None, skip=()):
    V, F = [], []
    for k, g in GROUPS.items():
        if groups and k not in groups: continue
        for p in g['parts']:
            if p['mat'] in skip: continue
            o = len(V); V.extend(map(tuple, p['V'])); F.extend(tuple(i+o for i in f) for f in p['F'])
    return BVHTree.FromPolygons(V, F)

# ------------------------------------------------------------------ primitives
def spl(pts, n):
    """Catmull-Rom through rows of any width, so radii travel with the path."""
    P = A(pts, float); P = np.vstack((2*P[0]-P[1], P, 2*P[-1]-P[-2]))
    out = []
    for k in np.linspace(0, len(pts)-1, n):
        i = min(int(k), len(pts)-2); t = k-i
        a, b, c, d = P[i:i+4]
        out.append(.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return A(out)
def loft(rows, mat, col, closed=True, cap=True, **kw):
    V, at = [], []
    for r in rows:
        at.append(range(len(V), len(V)+len(r))); V.extend(r)
    n = max(map(len, rows)); F, Q = [], []
    m = n if closed else n-1
    for k in range(len(rows)-1):
        a, b = at[k], at[k+1]; t0, t1 = k/(len(rows)-1), (k+1)/(len(rows)-1)
        for j in range(m):
            i = (j+1) % n; u0, u1 = j/m, (j+1)/m
            if len(a) == 1: F.append((a[0], b[i], b[j])); Q.append(((u0, t0), (u1, t1), (u0, t1)))
            elif len(b) == 1: F.append((a[j], a[i], b[0])); Q.append(((u0, t0), (u1, t0), (u0, t1)))
            else: F.append((a[j], a[i], b[i], b[j])); Q.append(((u0, t0), (u1, t0), (u1, t1), (u0, t1)))
    if cap and closed:
        for r, t, d in ((at[0], 0, -1), (at[-1], 1, 1)):
            if len(r) > 2: F.append(tuple(r)[::d]); Q.append([(j/m, t) for j in range(n)][::d])
    add(V, F, mat, col, Q, **kw)
def tube(path, mat, col, n=6, up=UP, phase=0, **kw):
    """path rows: x y z ra [rb]. ra lies across, rb along `up`."""
    P = A(path, float)
    if P.shape[1] == 4: P = np.hstack((P, P[:, 3:]))
    X = P[:, :3]; T = np.gradient(X, axis=0); u = A(up, float); rows = []
    for p, t, (ra, rb) in zip(X, T, P[:, 3:5]):
        t = unit(t); u = unit(u-t*(u@t)); s = np.cross(t, u)
        if max(ra, rb) < 2e-3: rows.append([p])
        else: rows.append([p+s*ra*cos(a)+u*rb*sin(a) for a in (phase+j*tau/n for j in range(n))])
    kw.setdefault('grain', X[-1]-X[0] if np.linalg.norm(X[-1]-X[0]) > 1e-3 else UP)
    loft(rows, mat, col, **kw)
def ball(c, r, mat, col, n=10, m=7, rot=None, **kw):
    r = A(r if np.ndim(r) else (r, r, r), float); R = np.eye(3) if rot is None else rot[:3, :3]
    rows = []
    for k in range(m+1):
        a = pi*k/m
        if k in (0, m): rows.append([A(c)+R@(r*A((0, cos(a), 0)))])
        else: rows.append([A(c)+R@(r*A((sin(a)*sin(j*tau/n), cos(a), sin(a)*cos(j*tau/n)))) for j in range(n)])
    loft(rows, mat, col, **kw)
def from_bm(bm, mat, col, light=None, tag=None, **kw):
    bm.verts.index_update()
    V = [tuple(v.co) for v in bm.verts]
    F = [tuple(v.index for v in f.verts) for f in bm.faces]
    Q = [[(1. if tag is not None and f in tag else 0., .5)]*len(f.verts) for f in bm.faces]
    add(V, F, mat, col, Q, **kw)
    bm.free()
def rock(c, r, col, edge, n=17, box=.62, bevel=.028, rot=None, mat='Stone', jit=.13):
    """Chiselled boulder: hull of a jittered superellipsoid, bright bevelled arrises."""
    r = A(r, float); bm = bmesh.new(); off = rng.random()*tau
    R = np.eye(3) if rot is None else rot[:3, :3]
    for k in range(n):
        y = 1-2*(k+.5)/n; a = k*2.39996+off; q = math.sqrt(1-y*y)
        d = A((q*cos(a), y, q*sin(a))); d = np.sign(d)*np.abs(d)**box
        bm.verts.new(A(c)+R@(d*r*(1-jit*rng.random())))
    h = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({v for v in h['geom_interior'] if isinstance(v, bmesh.types.BMVert)}), context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=radians(15), verts=bm.verts, edges=bm.edges)
    tag = set()
    if bevel:
        res = bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES', profile=.5, clamp_overlap=True)
        tag = set(res['faces'])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    base, hi = rgb(col), rgb(edge); tone = {}
    lo = c[1]-r[1]
    def shade(p, u, t):
        k = (p[1]-lo)/(2*r[1])
        return (base*(1-u)+hi*u)*(.80+.27*k)
    bm.faces.index_update()
    from_bm(bm, mat, shade, tag=tag, smooth=False)
    # facet to facet value shifts read like palette-knife planes
    part = cur[-1]
    for i, f in enumerate(part['F']):
        k = rng.uniform(.90, 1.08); part['C'][i] = [q*k for q in part['C'][i]]
def slab(c, s, mat, col, bevel=.012, rot=None, grain=None, edge=None, **kw):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = v.co*Vector(s)
    tag = set()
    if bevel: tag = set(bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=1, affect='EDGES', clamp_overlap=True)['faces'])
    R = np.eye(3) if rot is None else rot[:3, :3]
    for v in bm.verts: v.co = Vector(R@A(v.co)+A(c))
    g = np.eye(3)[int(np.argmax(s))] if grain is None else A(grain, float)
    f = col if callable(col) else lambda p, u, t, a=rgb(col), b=rgb(edge or col): a*(1-u)+b*u
    from_bm(bm, mat, f, tag=tag, smooth=False, grain=R@g, **kw)
def gem(p, d, L, r, mat='Amethyst', cols=('4a1d9c', '9a55f2', 'e9ccff'), n=6, waist=.68):
    d = unit(d); s = unit(np.cross(d, (.3, .1, .94))); q = np.cross(d, s); o = rng.random()*tau
    def ring(h, w): return [A(p)+d*h*L+(s*cos(o+a*tau/n)+q*sin(o+a*tau/n))*r*w for a in range(n)]
    tip = A(p)+d*L+s*r*.18
    loft([ring(-.08, .62), ring(waist, 1), [tip]], mat, lambda v, u, t: ramp(t*.8+.32*((u*n) % 2 < 1), *cols), smooth=False)
def leaf(p, d, n, L, W, mat, col, bend=.12, ridge=.16, widths=(.42, 1, .74), smooth=True):
    """Feather, frond or fur lock: three ribs, always outward facing."""
    p = A(p, float); d = unit(d); n = unit(A(n)-d*(A(n)@d)); b = np.cross(d, n)
    V, F, Q = [], [], []; k = len(widths)
    for i, w in enumerate(widths):
        t = i/k; c = p+d*L*t+n*bend*L*t*t
        V += [c+b*W*w/2, c+n*ridge*W*w, c-b*W*w/2]
        if i:
            o = 3*i-3
            for j in (0, 1):
                F.append((o+j, o+j+1, o+j+4, o+j+3)); t0 = (i-1)/k
                Q.append(((j/2, t0), (j/2+.5, t0), (j/2+.5, t), (j/2, t)))
    V.append(p+d*L+n*bend*L); o = 3*k-3
    for j in (0, 1): F.append((o+j, o+j+1, 3*k)); Q.append(((j/2, (k-1)/k), (j/2+.5, (k-1)/k), (.5, 1)))
    a = np.cross(V[1]-V[0], V[3]-V[0])
    if (a@n)*(np.linalg.det(XF[-1][:3, :3])) < 0: F = [f[::-1] for f in F]; Q = [q[::-1] for q in Q]
    add(V, F, mat, col, Q, fix=False, smooth=smooth, grain=d, size=.35, sharp=70)
def cast(bvh, p, d):
    h = bvh.ray_cast(Vector(p), Vector(d))
    return (A(h[0]), A(h[1])) if h[0] is not None else (None, None)
def stroke(pts, w, mat, col, bvh, d=(0, 0, -1), off=.007, step=.05, taper=False):
    """Paint a ribbon on whatever lies along d, following its facets."""
    P = A(pts, float); d = unit(d); Q = [P[0]]
    for a, b in zip(P, P[1:]):
        k = max(1, math.ceil(np.linalg.norm(b-a)/step)); Q += [a+(b-a)*(i+1)/k for i in range(k)]
    Q = A(Q); T = np.gradient(Q, axis=0); rows = []; last = None
    loop = np.linalg.norm(Q[0]-Q[-1]) < 1e-6
    if loop: T[0] = T[-1] = Q[1]-Q[-2]
    for i, (q, t) in enumerate(zip(Q, T)):
        s = unit(np.cross(t, d)); k = i/(len(Q)-1); ww = w*(sin(pi*(.08+.84*k)) if taper else 1)
        row = []
        for e in (-.5, .5):
            hit, n = cast(bvh, q+s*ww*e-d*3, d)
            depth = (hit-q)@d if hit is not None else last
            if depth is None: depth = 0
            last = depth; row.append(q+s*ww*e+d*(depth-off))
        rows.append(row)
    V = [v for r in rows for v in r]; F = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(rows)-1)]
    if np.cross(V[1]-V[0], V[2]-V[0])@d > 0: F = [f[::-1] for f in F]
    add(V, F, mat, col, fix=False, smooth=False)
def star(p, n, r, mat='GlowStar', col='dff4ff', depth=.22, points=4, pinch=.24, roll=0):
    n = unit(n); s = unit(np.cross(UP if abs(n[1]) < .9 else FRONT, n)); q = np.cross(n, s)
    rim = [A(p)+(s*sin(a)+q*cos(a))*r*(1 if i % 2 == 0 else pinch)
           for i, a in enumerate(roll+k*pi/points for k in range(2*points))]
    m = 2*points; V = rim+[A(p)+n*r*depth, A(p)-n*r*depth]
    F = [(i, (i+1) % m, m) for i in range(m)]+[((i+1) % m, i, m+1) for i in range(m)]
    add(V, F, mat, col, smooth=False)
def drape(c, r, bvh, thick, cols, rings=4, n=17, hang=.09, sq=1):
    """A cushion of moss laid over the stone below c, with dripping edges."""
    c = A(c, float); ph = rng.random(4)*tau; rows = []
    top, _ = cast(bvh, c, -UP)
    if top is None: return
    rows.append([top+UP*thick*1.15]); prev = [top[1]]*n
    for k in range(1, rings+1):
        f = k/rings; row = []; now = []
        for j in range(n):
            a = j*tau/n
            q = r*f*(1+.13*sin(3*a+ph[0])+.09*sin(5*a+ph[1])+(.07 if j % 2 else -.05)*(k == rings))
            p = c+A((sin(a)*q, 0, cos(a)*q*sq)); hit, _ = cast(bvh, p, -UP)
            y = hit[1] if hit is not None else -9
            y = max(y, prev[j]-r/rings*1.15); now.append(y)
            lump = thick*(1-f**3)*(1+.28*sin(7*a+k*2+ph[2]))
            if k == rings: lump = -hang*(.25+.75*rng.random()) if j % 2 else -.012
            row.append(A((p[0], y+lump, p[2])))
        rows.append(row); prev = now
    loft(rows, 'Moss', lambda p, u, t: ramp(1-t+.10*sin(p[0]*41)+.10*cos(p[2]*37), *cols), cap=False, fix=False, size=.3)
    part = cur[-1]; f = part['F'][n]; V = part['V']
    if np.cross(V[f[1]]-V[f[0]], V[f[2]]-V[f[0]])[1] < 0:
        part['F'] = [f[::-1] for f in part['F']]
        for k in ('C', 'uv'): part[k] = [q[::-1] for q in part[k]]
def skin(make, voxel, tris, mat, col, relax=7, **kw):
    """Fuse overlapping lofts to one hide: voxel union, relax, then collapse."""
    global cur
    keep, cur = cur, []
    make(); parts, cur = cur, keep
    V, F = [], []
    for p in parts:
        o = len(V); V.extend(map(tuple, p['V'])); F.extend(tuple(i+o for i in f) for f in p['F'])
    me = bpy.data.meshes.new('skin'); me.from_pydata(V, [], F)
    ob = bpy.data.objects.new('skin', me); bpy.context.collection.objects.link(ob)
    def bake():
        dg = bpy.context.evaluated_depsgraph_get(); new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear(); ob.data = new
    md = ob.modifiers.new('r', 'REMESH'); md.mode = 'VOXEL'; md.voxel_size = voxel
    md = ob.modifiers.new('s', 'SMOOTH'); md.factor = .5; md.iterations = relax
    bake()
    n = sum(len(p.vertices)-2 for p in ob.data.polygons)
    md = ob.modifiers.new('d', 'DECIMATE'); md.ratio = tris/n; md.use_collapse_triangulate = True
    bake()
    V = [tuple(v.co) for v in ob.data.vertices]; F = [tuple(p.vertices) for p in ob.data.polygons]
    bpy.data.objects.remove(ob)
    with_xf = XF[-1]; XF.append(np.eye(4))
    try: add(V, F, mat, col, fix=False, **kw)
    finally: XF.pop()

# ------------------------------------------------------------------ finishing
def finish(name, height, ao_reach=.34, shadow='1d1040', skip=('Gel',), depth=.80):
    allv = np.vstack([p['V'] for g in GROUPS.values() for p in g['parts']])
    lo, s = allv[:, 1].min(), height/np.ptp(allv[:, 1])
    glow = {k for k, v in MATS.items() if k.startswith('Glow')}
    bvh = surface(skip=set(skip) | {'GlowCyan', 'GlowStar', 'GlowPink', 'GlowMint'})
    dirs = []
    for k in range(22):
        z = 1-(k+.5)/22; a = k*2.39996; q = math.sqrt(1-z*z); dirs.append((q*cos(a), q*sin(a), z))
    dark = rgb(shadow)
    def occlusion(p, n):
        n = unit(n); s_ = unit(np.cross(n, (.36, .48, .80))); b = np.cross(n, s_); o = Vector(p+n*.006); hit = 0
        for x, y, z in dirs:
            r = bvh.ray_cast(o, Vector(s_*x+b*y+n*z), ao_reach)
            if r[0] is not None: hit += 1-(r[3]/ao_reach)**1.5
        if n[1] < 0: hit += max(0, 1-(p[1]-lo)/.35)*5*-n[1]
        return hit/len(dirs)
    objs = []; roots = []
    for key, g in GROUPS.items():
        if not g['parts']: continue
        V, F, C, UVs, M, S, sharp = [], [], [], [], [], [], []
        slots = []; pv = (g['pivot']-(0, lo, 0))*s
        for p in g['parts']:
            W = p['V']; o = len(V)
            fn = [sum((np.cross(W[f[i]]-W[f[0]], W[f[i+1]]-W[f[0]]) for i in range(1, len(f)-1)), np.zeros(3)) for f in p['F']]
            vn = np.zeros_like(W); cache = {}
            for f, n in zip(p['F'], fn):
                for i in f: vn[i] += n
            if p['mat'] not in slots: slots.append(p['mat'])
            lit = p['mat'] not in glow and p['mat'] not in skip
            for f, n, cs, uv in zip(p['F'], fn, p['C'], p['uv']):
                if np.linalg.norm(n) < 1e-10: continue
                F.append(tuple(i+o for i in f)); M.append(slots.index(p['mat'])); S.append(p['smooth'])
                mid = W[list(f)].mean(0)
                for i, c, q in zip(f, cs, uv):
                    c = A(c)
                    if lit:
                        if p['smooth']:
                            if i not in cache: cache[i] = occlusion(W[i], vn[i])
                            a = cache[i]
                        else: a = occlusion(W[i]*.86+mid*.14, n)
                        a = min(1, a*1.25)*depth; c = c*(1-a)+(c*.30+dark*.10)*a
                    C.append((*linear(c), 1)); UVs.append(q)
            V.extend(map(tuple, (W-(0, lo, 0))*s-pv))
        me = bpy.data.meshes.new(key)
        me.from_pydata([(x, -z, y) for x, y, z in V], [], F)
        for k in slots: me.materials.append(material(k))
        me.polygons.foreach_set('material_index', M)
        me.polygons.foreach_set('use_smooth', S)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', A(UVs).ravel())
        at = me.color_attributes.new('Col', 'FLOAT_COLOR', 'CORNER')
        at.data.foreach_set('color', A(C, np.float32).ravel())
        me.color_attributes.active_color = at
        me.set_sharp_from_angle(angle=radians(50))
        assert not me.validate(), key+' had invalid geometry'
        ob = bpy.data.objects.new(key, me); bpy.context.collection.objects.link(ob)
        ob.location = (pv[0], -pv[2], pv[1]); objs.append(ob)
    size = np.ptp(allv, 0)*s
    root = bpy.data.objects.new(name, None); bpy.context.collection.objects.link(root)
    for o in objs: o.parent = root
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs+[root]: o.select_set(True)
    OUT.mkdir(parents=True, exist_ok=True); path = OUT/(name+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True,
        export_lights=False, export_cameras=False, export_animations=False, export_image_format='JPEG',
        export_image_quality=86, export_vertex_color='MATERIAL')
    t = tris(path)
    print(f'W3-5 {name}: {t} tris, {size[0]:.2f}w x {size[1]:.2f}h x {size[2]:.2f}d m, {path.stat().st_size//1024} KB')
    assert LIMITS[0] <= t <= LIMITS[1], (name, t)
def gltf(path):
    b = path.read_bytes(); return json.loads(b[20:20+struct.unpack_from('<I', b, 12)[0]])
def tris(path):
    d = gltf(path); return sum(d['accessors'][p['indices']]['count']//3 for m in d['meshes'] for p in m['primitives'])

# ================================================================== creatures
MOSS = ('123a2c', '1d6a3e', '46a84a', 'a6dc5c')
def golem():
    reset(41)
    am = [('5a4486', 'b79be6'), ('6a529b', 'c6adee'), ('4b3c78', 'a78cd8')]
    cob = [('4f6058', '9fb490'), ('5a6a66', 'a9b8a6'), ('465650', '8ea884')]
    pick = lambda k: am[k % 3] if k >= 0 else cob[k % 3]
    group('Golem_Body')
    # torso leans over its fists; the hump carries the garden
    rock((0, 1.47, .00), (.54, .36, .37), *am[1], n=22, bevel=.036, rot=turn(10, (1, 0, 0)))
    rock((0, 1.80, -.20), (.46, .25, .30), *cob[0], n=17, bevel=.032)
    rock((0, .90, -.05), (.34, .19, .27), *am[2], n=16, bevel=.028)
    for s, k in ((-1, 0), (1, 1)):
        rock((s*.27, 1.20, .10), (.17, .12, .2), *cob[k], n=12, bevel=.02, rot=turn(s*18, (0, 0, 1)))
        rock((s*.29, .55, -.03), (.185, .17, .20), *am[(k+2) % 3], n=14, bevel=.024)
        rock((s*.33, .15, .05), (.225, .155, .30), *cob[k+1], n=16, bevel=.026, rot=turn(s*10, UP))
        for j in range(3):
            rock((s*.33+(j-1)*.135+s*.03, .075, .33-.02*abs(j-1)), (.062, .075, .08), *am[j], n=9, bevel=.012)
    core = lambda p, r: ball(p, r, 'GlowCyan', '9af4ff', 9, 6, smooth=False)
    core((0, 1.13, -.02), (.25, .15, .2)); core((0, .70, -.05), (.30, .10, .15))
    for s in (-1, 1): core((s*.31, .355, -.01), (.13, .09, .13))
    # head: sunk, heavy brow, long patient jaw
    group('Golem_Head', (0, 1.68, .22))
    rock((0, 1.75, .36), (.20, .17, .18), *am[0], n=15, bevel=.022)
    rock((0, 1.875, .43), (.245, .066, .165), *cob[1], n=13, bevel=.018, rot=turn(12, (1, 0, 0)))
    rock((0, 1.585, .45), (.175, .077, .15), *cob[2], n=13, bevel=.018)
    rock((0, 1.735, .56), (.048, .072, .05), *am[1], n=9, bevel=.010)
    for s in (-1, 1):
        ball((s*.103, 1.768, .515), (.060, .033, .042), 'GlowCyan', 'c8fbff', 8, 5, rot=turn(s*-13, FRONT), smooth=False)
        rock((s*.105, 1.655, .555), (.026, .052, .026), 'cfc2a4', 'fff3d2', n=8, bevel=.007)
    # arms: one fist planted, the other lifted with fingers curling open
    arms = [(-1, 'L', (.68, 1.64, .0), (.80, 1.235, .09), (.80, .80, .20), (.77, .30, .30), 0),
            (1, 'R', (.68, 1.66, .0), (.83, 1.27, .11), (.80, .98, .33), (.71, .79, .64), 1)]
    for s, tag, sh, up, fo, fi, raised in arms:
        group('Golem_Arm_'+tag, (s*sh[0], sh[1], sh[2]))
        X = lambda p: (s*p[0], p[1], p[2])
        k = raised
        rock(X(sh), (.285, .27, .30), *(am[0] if k else cob[1]), n=20, bevel=.032, rot=turn(-s*14, FRONT))
        rock(X(up), (.155, .165, .17), *am[2], n=13, bevel=.022)
        tilt = turn(-58 if k else -12, (1, 0, 0))
        rock(X(fo), (.205, .225, .205), *(cob[0] if k else am[1]), n=17, bevel=.028, rot=tilt)
        rock(X(fi), (.215, .165, .20), *(am[1] if k else cob[2]), n=18, bevel=.028)
        mid = lambda a, b, t=.5: tuple(A(a)*(1-t)+A(b)*t)
        core(X(mid(sh, up, .56)), (.13, .11, .13)); core(X(mid(up, fo, .42)), (.125, .10, .125))
        core(X(mid(fo, fi, .52)), (.135, .115, .135))
        for j in range(3):
            x = s*fi[0]+(j-1)*.135
            if raised:
                rock((x, fi[1]+.13, fi[2]+.17), (.062, .085, .07), *cob[j], n=10, bevel=.013, rot=turn(24, (1, 0, 0)))
                rock((x*.99, fi[1]+.27, fi[2]+.13), (.053, .075, .058), *am[j], n=9, bevel=.011, rot=turn(-28, (1, 0, 0)))
            else:
                rock((x, .235, fi[2]+.20), (.064, .10, .085), *am[j], n=10, bevel=.014)
                rock((x, .085, fi[2]+.155), (.058, .078, .075), *cob[j], n=9, bevel=.012)
        rock((s*(fi[0]-.225), fi[1]-.02+.06*k, fi[2]+.10), (.062, .115, .075), *am[0], n=10, bevel=.013, rot=turn(s*(24 if k else -14), FRONT))
    body = surface(skip=('GlowCyan',))
    group('Golem_Runes')
    def rune(lines, c, sc, d=(0, 0, -1), w=.030):
        d = unit(d); r = unit(np.cross(-d, -UP)) if abs(d[1]) < .9 else A((1., 0, 0)); u = unit(np.cross(-d, r))
        for ln in lines:
            pts = [A(c)+(r*x+u*y)*sc for x, y in ln]
            stroke(pts, w*2.1, 'Void', '120a2c', body, d, .004)
            stroke(pts, w, 'GlowCyan', '8df2ff', body, d, .010)
    circle = [(cos(a*tau/16), sin(a*tau/16)) for a in range(17)]
    rune([circle, [(0, .62), (-.52, -.32), (.52, -.32), (0, .62)], [(0, 1.0), (0, 1.55)],
          [(-.95, -.3), (-1.75, -.3), (-2.0, .15)], [(.95, -.3), (1.75, -.3), (2.0, .15)]], (0, 1.47, 1), .135, w=.026)
    rune([[(-.6, .8), (0, 0), (-.6, -.8)], [(.1, .9), (.1, -.9)], [(.1, .2), (.7, .7)]], (-.72, 1.60, 1), .13)
    rune([[(0, 1), (0, -1)], [(-.6, .5), (.6, -.2)], [(-.6, -.2), (.6, .5)]], (.74, 1.60, 1), .125)
    rune([[(-.7, 0), (0, .8), (.7, 0), (0, -.8), (-.7, 0)]], (-.80, .82, 1), .10)
    group('Golem_Garden')
    drape((-.70, 2.4, -.02), .33, body, .055, MOSS, hang=.17); drape((.70, 2.4, -.04), .31, body, .05, MOSS, hang=.14)
    drape((0, 2.5, -.24), .45, body, .06, MOSS, n=21, hang=.10, sq=.72); drape((.02, 2.4, .42), .17, body, .035, MOSS, rings=3, n=13, hang=.05, sq=.8)
    drape((-.80, 1.01, .23), .15, body, .03, MOSS, rings=3, n=11, hang=.07); drape((.33, .36, .12), .17, body, .03, MOSS, rings=3, n=11, hang=.04)
    turf = surface(skip=('GlowCyan',))
    def at(x, z): return cast(turf, (x, 3, z), -UP)[0]
    for x, z, d, L, r in [(.60, -.10, (.12, 1, -.1), .40, .070), (.75, -.02, (.45, 1, .12), .28, .055), (.50, .02, (-.28, 1, .25), .20, .042),
                          (.82, -.16, (.75, 1, -.3), .20, .045), (.66, .12, (.12, 1, .6), .15, .035),
                          (-.16, -.34, (-.25, 1, -.35), .31, .06), (-.02, -.42, (.2, 1, -.6), .22, .05), (-.29, -.30, (-.6, 1, -.1), .19, .042)]:
        gem(at(x, z)-UP*.03, d, L, r)
    for cx, cz, m, L in [(-.70, -.05, 7, .22), (-.86, .10, 5, .15), (.26, -.20, 6, .19), (-.50, .13, 4, .13)]:
        p = at(cx, cz)-UP*.01
        for j in range(m):
            a = j*tau/m+cx*9; o = A((sin(a), 0, cos(a)))
            leaf(p, o*.75+UP, UP-o*.4, L*rng.uniform(.8, 1.15), .055, 'Moss', lambda q, u, t: ramp(t, '1b6b43', '5cc45a', 'd3f07a'), bend=-.42)
    for x, z, h in [(-.60, .14, .10), (-.67, .20, .065), (.10, -.06, .09)]:
        p = at(x, z)-UP*.01
        tube([(*p, .014), (*(p+UP*h), .011)], 'Bone', 'f0dfc0', 5)
        q = p+UP*h
        loft([[q+A((sin(a)*r, y, cos(a)*r))*h*8 if r else q+UP*y*h*8 for a in (np.arange(8)*tau/8 if r else [0])] for y, r in ((-.010, .040), (.014, .064), (.050, .038), (.062, 0))],
             'Bone', lambda v, u, t: ramp(t, 'ffcf8a', 'ff8b4a', 'ffb35c'))
    finish('monster_moss_golem_v4', 2.35)

def wraith():
    reset(7)
    N = 32
    night = ('0f0a2b', '2a1a63', '4d32a0', '7f5fd6')
    group('Wraith_Cloak')
    axis = lambda y: A((.05*sin((1.7-y)*2.6), y, -.03-.05*(1.7-y)))
    def shroud(rows, ph, folds, tatter, col, seed):
        r_ = np.random.default_rng(seed); cut = r_.random(N); out = []
        for k, (y, rx, rz) in enumerate(rows):
            f = k/(len(rows)-1); row = []
            for j in range(N):
                a = j*tau/N; w = 1+folds*f*(sin(a*8+ph+f*2.4)+.45*sin(a*5-ph))
                yy = y
                if k == len(rows)-1: yy += tatter*((j % 4 == 0)*1.0+(j % 2 == 0)*.45)*(.5+.7*cut[j]*1.0)*-1+.05
                a2 = a+f*f*.55
                row.append(axis(yy)+A((sin(a2)*rx*w, 0, cos(a2)*rz*w)))
            out.append(row)
        loft(out, 'Cloth', col, cap=False, fix=False, size=.5)
    shroud([(1.62, .17, .13), (1.48, .25, .19), (1.25, .235, .185), (1.02, .29, .245), (.80, .37, .33), (.66, .42, .385)], .4, .10, .24,
           lambda p, u, t: ramp(.62-.5*t+.20*sin(u*tau*8+.4+t*2.4), *night), 3)
    shroud([(1.30, .19, .15), (.95, .23, .20), (.62, .28, .26), (.44, .27, .255)], 1.9, .12, .20,
           lambda p, u, t: ramp(.35+.28*sin(u*tau*8+2+t*2), '0a0620', '241055', '5a35c0'), 5)
    # tail: ribbons wound down to one drifting point, brightening as they unravel
    for j in range(13):
        a0 = j*tau/13+.2; L = .55+.45*rng.random(); pts = []
        for k in range(8):
            t = k/7; a = a0+t*(2.1+.5*L); r = .27*(1-t)**.8+.055+.05*sin(t*5+j)
            c = A((.05+.20*t*t, .72-(.36+.20*L)*t, -.06-.02*t))
            pts.append((*(c+A((sin(a)*r, 0, cos(a)*r))), .058*(1-t)**.7*(1 if k < 7 else 0)+.0001, .009*(1-t)+.0001))
        tube(pts, 'SpectreRamp', lambda p, u, t: ramp(t, '1b1046', '4423a0', '3b9be8'), 4, phase=pi/4, up=(sin(a0), 0, cos(a0)), smooth=True)
    # mantle with thorned hem, raised at the shoulders
    rows = []
    for k, (y, rx, rz) in enumerate(((1.70, .135, .12), (1.63, .27, .20), (1.54, .38, .255), (1.40, .425, .295))):
        row = []
        for j in range(28):
            a = j*tau/28; side = abs(sin(a))**3
            yy = y+(.07*side if 0 < k < 3 else 0)
            q = 1
            if k == 3: yy -= (.17 if j % 2 else -.03)*(1-.35*side); q = 1.04 if j % 2 else .96
            row.append(A((sin(a)*rx*q, yy, cos(a)*rz*q-.015)))
        rows.append(row)
    loft(rows, 'Cloth', lambda p, u, t: ramp(.35+.55*t+.12*sin(u*tau*14), '170e3d', '3a2484', '7452cf', 'a78bf0'), cap=False, fix=False, size=.5)
    for a in range(28):     # hem stitched in cold light at the points only
        if a % 2 and a % 4 == 1:
            p = rows[3][a]; o = unit((p[0], 0, p[2])); star(p+UP*.055+o*.012, o, .026, 'GlowCyan', '9af4ff')
    # sleeves: a bell cuff that has rotted into fingers of cloth
    for s in (-1, 1):
        with xf(MIRROR if s < 0 else np.eye(4)):
            lift = .10 if s > 0 else 0
            P = spl([(.27, 1.56, 0, .10, .10), (.42, 1.40, .05, .10, .11), (.50, 1.27+lift*.5, .17, .105, .125), (.51, 1.27+lift, .33, .12, .17)], 6)
            T = np.gradient(P[:, :3], axis=0); rows = []
            for k, (q, t) in enumerate(zip(P, T)):
                t = unit(t); sd = unit(np.cross(t, UP)); up = np.cross(sd, t); row = []
                for j in range(14):
                    a = j*tau/14; v = q[:3]+sd*cos(a)*q[3]+up*sin(a)*q[4]
                    if k >= 3:
                        d = max(0, -sin(a)); v = v-UP*d*(k-2)*.085*(1+(.55 if k == 5 and j % 2 else 0))-t*d*.03*(k-2)
                    row.append(v)
                rows.append(row)
            loft(rows, 'Cloth', lambda p, u, t: ramp(.25+.5*t+.16*sin(u*tau*7), '150c3a', '35217c', '6a49c8', '9a7eea'), cap=False, fix=False, size=.5)
            wrist = P[-1][:3]+A((0, -.005, .015))
            tube([(*(P[-2][:3]), .045), (*wrist, .032), (*(wrist+A((0, -.01, .05))), .042, )], 'Obsidian', '231a45', 6)
            palm = wrist+A((0, -.012, .06))
            for j in range(4):
                a = (j-1.4)*.42; b = palm+A((sin(a)*.035, .0, .01)); k1 = A((sin(a)*.085, .045-.01*abs(j-1.5), .065)); k2 = k1+A((sin(a)*.05, -.05, .062)); 
                if j == 0: k1 = A((-.07, -.01, .03)); k2 = A((-.085, -.055, .085))
                tube(spl([(*b, .017), (*(b+k1), .017), (*(b+k2), .013), (*(b+k2+A((0, -.055, .008))), .0002)], 5), 'Obsidian', lambda p, u, t: ramp(t, '251b4c', '4a3a86', '9fd8ff'), 5, smooth=False)
    group('Wraith_Head', (0, 1.66, 0))
    def cowl(k, z, w, h, y):   # one lip-shaped section of the hood
        out = []
        for j in range(20):
            a = j*tau/20; x = sin(a); c = cos(a)
            out.append(A((x*w*(1-.13*c), y+c*h+(.055*max(0, c)**6), z+.035*c-.02*abs(x))))
        return out
    secs = [cowl(0, .05, .13, .19, 1.75), cowl(1, .155, .175, .235, 1.755), cowl(2, .185, .205, .265, 1.755), cowl(3, .14, .225, .28, 1.755),
            cowl(4, .02, .225, .275, 1.75), cowl(5, -.10, .185, .22, 1.755), cowl(6, -.19, .10, .12, 1.79), [A((0, 1.83, -.25))]]
    loft(secs, 'Cloth', lambda p, u, t: ramp(t*2.2, '05030f', '0c0722', '8c70e4', '4a30a0', '2c1b6b', '231559'), cap=False, fix=False, size=.5)
    ball((0, 1.75, .04), (.15, .20, .09), 'Void', '05030f', 10, 6)
    # mask, faceted to a blade down the middle
    half = [(0, 1.975, .235), (.085, 1.945, .215), (.150, 1.865, .180), (.158, 1.765, .165), (.112, 1.655, .185), (.050, 1.565, .225), (0, 1.505, .262)]
    inner = [(0, 1.915, .285), (.052, 1.90, .272), (.098, 1.845, .245), (.105, 1.768, .238), (.070, 1.680, .262), (.026, 1.61, .290), (0, 1.575, .310)]
    ridge = [(0, 1.80, .312), (0, 1.72, .330)]
    V = half+inner+ridge
    F = [(i, i+1, i+8, i+7) for i in range(6)]+[(7, 8, 14), (8, 9, 14), (9, 10, 14), (10, 15, 14), (10, 11, 15), (11, 12, 15), (12, 13, 15)]
    for m in (1, -1):
        W = [(x*m, y, z) for x, y, z in V]
        add(W, [f if m < 0 else f[::-1] for f in F], 'Obsidian', lambda p, u, t: ramp((p[2]-.16)/.17, '0d0a1c', '2a2150', '66559e'), fix=False, smooth=False)
        p = cur[-1]; f = p['F'][0]
        if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])[2] < 0:
            p['F'] = [f[::-1] for f in p['F']]
            for k in ('C', 'uv'): p[k] = [q[::-1] for q in p[k]]
        # horns sweep out then hook inward
        tube(spl([(m*.095, 1.90, .16, .040), (m*.165, 1.985, .13, .037), (m*.235, 2.05, .08, .030), (m*.262, 2.135, .05, .020), (m*.225, 2.215, .06, .0003)], 9),
             'Obsidian', lambda p, u, t: ramp(t+.18*(sin(t*40) > .3), '120d26', '32275f', '8577c4', 'b8f2ff'), 6, smooth=False)
    head = surface(['Wraith_Head'])
    for m in (1, -1):
        eye = [(.018, 1.742), (.060, 1.752), (.142, 1.815), (.146, 1.782), (.092, 1.728), (.030, 1.708)]
        c = A((.080, 1.758)); V = []
        for q, off in ((1.24, .003), (1, .012)):
            for x, y in eye:
                x, y = c+(A((x, y))-c)*q; h, _ = cast(head, (m*max(x, .004), y, 1), (0, 0, -1))
                V.append((m*max(x, .004), y, (h[2] if h is not None else .24)+off))
        o = 0
        add(V[:6]+[tuple(np.mean(V[:6], 0)+A((0, 0, .003)))], [(i, (i+1) % 6, 6) for i in range(6)], 'Void', '02020a', fix=False, smooth=False)
        add(V[6:]+[tuple(np.mean(V[6:], 0)+A((0, 0, .008)))], [(i, (i+1) % 6, 6) for i in range(6)], 'GlowCyan', 'c9fbff', fix=False, smooth=False)
        stroke([(m*.088, 1.722, 0), (m*.080, 1.675, 0), (m*.058, 1.645, 0), (m*.052, 1.60, 0)], .011, 'GlowCyan', '9af4ff', head, off=.006, step=.03)
    stroke([(0, 1.925, 0), (.022, 1.893, 0), (0, 1.862, 0), (-.022, 1.893, 0), (0, 1.925, 0)], .011, 'GlowCyan', '9af4ff', head, off=.007, step=.03)
    # corrupted sectors: axis-aligned cubes with a slice slipped sideways
    group('Wraith_Shards', (0, 1.1, 0))
    cubes = [(200, .085, .02), (232, .05, .28), (262, .105, -.12), (290, .06, .16), (318, .04, -.02), (338, .075, -.30), (20, .055, -.20),
             (48, .095, .05), (74, .05, .30), (100, .11, -.05), (128, .06, -.26), (158, .045, .22)]
    for i, (deg, e, dy) in enumerate(cubes):
        a = radians(deg); r = .555; p = A((sin(a)*r, 1.02+dy*1.15+.10*sin(a), cos(a)*r*.86))
        hue = ('GlowCyan', 'GlowViolet', 'GlowPink')[i % 3]
        slab(p, (e, e*.42, e), 'Obsidian', '2a1c5c', bevel=0); slip = e*(.28 if i % 2 else -.28)
        slab(p+A((slip, e*.35, 0)), (e, e*.26, e), hue, 'dff8ff' if i % 3 == 0 else 'd9b8ff', bevel=0)
        slab(p+A((-slip*.6, -e*.36, 0)), (e*.9, e*.26, e*.9), 'Obsidian', '3c2a80', bevel=0)
        if e > .07:
            slab(p+A((slip*3.0, e*.95, 0)), (e*.34,)*3, 'GlowCyan', 'bdf8ff', bevel=0); slab(p-A((slip*2.2, e*1.05, 0)), (e*.26,)*3, 'GlowPink', 'ffb8ea', bevel=0)
    group('Wraith_Wisp')
    for arm in range(3):
        pts = []
        for k in range(12):
            t = k/11; a = arm*tau/3+t*3.6; r = .43*(1-t)**.8+.05
            pts.append((sin(a)*r+.06, .020+.05*t*t, cos(a)*r*.92, .002+.052*sin(pi*min(1, t*1.15+.0))**.8, .0025+.017*sin(pi*t)))
        tube(pts, 'SpectreRamp', lambda p, u, t: ramp(t, '1a1048', '4a2bb0', '7fd8ff'), 4, up=UP)
    for j in range(5):
        a = j*tau/5+.5; b = A((sin(a)*.30+.06, .03, cos(a)*.27)); w = A((cos(a), 0, -sin(a)))
        tube(spl([(*b, .022), (*(b+w*.05+UP*.07), .017), (*(b+w*.015+UP*.14), .009), (*(b-w*.03+UP*.17), .0003)], 5), 'SpectreRamp', lambda p, u, t: ramp(t, '2a1768', '6a48e0', 'a5efff'), 4)
    finish('monster_glitch_wraith_v4', 2.15)

def mimic():
    reset(19)
    oak = ('3b2130', '5a3340', '7a4a48'); lit = 'b67c5e'; iron, ihi = '3a3358', '8d84b8'
    W, H, D, y0 = 1.10, .46, .70, .075     # box shell
    top = y0+H
    group('Mimic_Base')
    board = lambda c, s, k, rot=None: slab(c, s, 'Wood', oak[k % 3], edge=lit, bevel=.013, rot=rot)
    for k in range(3):
        y = y0+H*(k+.5)/3; h = H/3-.006; j = .010*(k % 2)
        board((0, y, D/2-.03+j), (W-.02, h, .06), k); board((0, y, -D/2+.03-j), (W-.02, h, .06), k+1)
        for s in (-1, 1): board((s*(W/2-.03+j), y, 0), (.06, h, D-.05), k+2)
    slab((0, y0+.02, 0), (W-.08, .04, D-.08), 'Wood', oak[0], bevel=0)
    def rivets(ps, n, r=.017):
        n = unit(n); s = unit(np.cross(n, (.2, .9, .3))); q = np.cross(n, s)
        for p in ps:
            loft([[A(p)+(s*cos(a)+q*sin(a))*r for a in np.arange(6)*tau/6], [A(p)+n*r*.9]], 'Gold', lambda v, u, t: ramp(t, 'c8791f', 'ffd36a'), cap=False, fix=False)
            pt = cur[-1]; f = pt['F'][0]
            if (np.cross(pt['V'][f[1]]-pt['V'][f[0]], pt['V'][f[2]]-pt['V'][f[0]])@(XF[-1][:3, :3]@n)) < 0:
                pt['F'] = [f[::-1] for f in pt['F']]
                for k in ('C', 'uv'): pt[k] = [z[::-1] for z in pt[k]]
    strap = lambda c, s, **kw: slab(c, s, 'Iron', iron, edge=ihi, bevel=.009, **kw)
    for s in (-1, 1):
        for x in (s*.31,):
            strap((x, y0+H/2, D/2+.012), (.085, H+.02, .035)); strap((x, y0+H/2, -D/2-.012), (.085, H+.02, .035))
            rivets([(x, y0+t*H, D/2+.030) for t in (.14, .5, .86)], FRONT)
        for z in (-1, 1):   # corner irons and stubby gilt claws
            strap((s*(W/2-.035), y0+H/2, z*(D/2+.010)), (.115, H+.03, .038)); strap((s*(W/2+.010), y0+H/2, z*(D/2-.04)), (.038, H+.03, .115))
            rivets([(s*(W/2-.04), y0+t*H, D/2+.029) for t in (.16, .84)] if z > 0 else [], FRONT)
            for j in range(3):
                a = radians((j-1)*34)+(0 if z > 0 else pi); c = A((s*(W/2-.07), .06, z*(D/2-.045))); d = A((sin(a), 0, cos(a)))
                tube([(*(c+UP*.02), .050), (*(c+d*.065+UP*.005), .038), (*(c+d*.125-UP*.053), .0004)], 'Gold', lambda p, u, t: ramp(t, 'b8691c', 'ffc04a', 'fff0b0'), 6)
    for z in (-1, 1): strap((0, top-.012, z*(D/2+.005)), (W+.03, .055, .05))
    for s in (-1, 1): strap((s*(W/2+.005), top-.012, 0), (.05, .055, D))
    # gullet
    gum = lambda p, u, t: ramp(.5+.5*sin(u*tau*2), '6d1038', 'a51e4d')
    ball((0, top-.05, -.02), (W/2-.05, .10, D/2-.05), 'Void', '14051f', 14, 6)
    tube([(-W/2+.06, top+.012, D/2-.065, .034), (0, top+.018, D/2-.055, .038), (W/2-.06, top+.012, D/2-.065, .034)], 'Flesh', gum, 7)
    for s in (-1, 1): tube([(s*(W/2-.065), top+.012, D/2-.07, .034), (s*(W/2-.065), top+.012, -D/2+.06, .03)], 'Flesh', gum, 7)
    def tooth(p, d, L, r, lean=(0, 0, 0)):
        p = A(p, float); d = unit(d); e = A(lean, float)
        tube([(*(p-d*.015), r, r*.8), (*(p+d*L*.45+e*.3), r*.80, r*.66), (*(p+d*L+e), .0003, .0003)], 'Bone', lambda v, u, t: ramp(t, 'b98a5a', 'f3e2bd', 'fffbea'), 5, up=FRONT, smooth=False)
    for i, x in enumerate(np.linspace(-.475, .475, 12)):
        if abs(x-.13) < .06: continue            # gap where the tongue lolls out
        L = (.10, .155, .085, .13)[i % 4]*(1.25 if i in (1, 10) else 1)
        tooth((x+rng.uniform(-.012, .012), top+.03, D/2-.055), (rng.uniform(-.12, .12), 1, .10), L, .037, (0, 0, -.02))
    for s in (-1, 1):
        for j, z in enumerate((.17, .04, -.09)): tooth((s*(W/2-.065), top+.03, z), (0, 1, 0), (.09, .12, .07)[j], .032)
    # keyhole plate hangs below: a crescent, of course
    lock = [(0, top-.02+.035), (.085, top-.02), (.075, top-.13), (0, top-.20), (-.075, top-.13), (-.085, top-.02)]
    loft([[(x, y, D/2+.028) for x, y in lock], [(x, y, D/2+.05) for x, y in lock], [(x*.72, (y-.44)*.72+.44, D/2+.062) for x, y in lock]], 'Gold', lambda p, u, t: ramp(t, '9c5517', 'ffb63a', 'ffd870'), smooth=False)
    ball((0, top-.075, D/2+.062), (.021, .021, .008), 'Void', '14051f', 7, 4); slab((0, top-.115, D/2+.062), (.018, .06, .012), 'Void', '14051f', bevel=0)
    # tongue
    P = spl([(.05, top-.03, -.05, .115, .035), (.10, top+.055, .20, .118, .036), (.13, top+.052, .37, .115, .034), (.155, top-.09, .475, .112, .033), (.17, .24, .525, .108, .032),
             (.20, .085, .62, .100, .030), (.27, .062, .74, .088, .028), (.365, .125, .80, .070, .026), (.40, .215, .775, .050, .023), (.365, .262, .72, .032, .018), (.32, .235, .70, .001, .001)], 22)
    tube(P, 'Flesh', lambda p, u, t: ramp(t, '6a0f3a', 'c2204f', 'd62a68', '9b35c4', '7a3ae0')*(.72 if abs(u-.25) < .07 else 1.06), 10, up=UP)
    for i, (x, z, ry) in enumerate([(-.33, .50, 0), (-.24, .585, 1), (-.42, .60, 0), (.46, .55, 0), (-.30, .545, 2)]):
        y = .013+.022*(i == 4)
        ring_ = lambda r, h: [(x+cos(a)*r, y+h, z+sin(a)*r) for a in np.arange(9)*tau/9]
        loft([ring_(.052, -.012), ring_(.056, 0), ring_(.052, .012), ring_(.034, .009)], 'Gold', lambda p, u, t: ramp(t, 'b8691c', 'ffc33f', 'fff0a8', 'e79a2a'), smooth=False)
    # ---- lid, authored closed then swung on its hinge
    hinge = (0, top+.01, -D/2); group('Mimic_Lid', hinge)
    with xf(turn(-34, (1, 0, 0), hinge)):
        y1 = top+.02; R, Q = D/2, .27
        arc = lambda a, k=1: A((0, y1+.045+sin(a)*Q*k, cos(a)*R*k))
        m = 7
        for i in range(m):
            a = pi*(i+.5)/m; p = arc(a); q = arc(a+.05)-arc(a-.05); L = np.linalg.norm(arc(pi*(i+1)/m)-arc(pi*i/m))
            board(p*.97+(0, (y1+.045)*.03, 0), (W-.03, L*1.0, .055), i+i//3, rot=A(Matrix.Rotation(math.atan2(-q[1], q[2])+pi/2, 4, 'X')))
        for s in (-1, 1):
            half_ = [arc(pi*i/10, .93) for i in range(11)]
            for x0, x1 in ((s*(W/2-.075), s*(W/2-.03)),):
                loft([[v+A((x0, 0, 0)) for v in half_], [v+A((x1, 0, 0)) for v in half_]], 'Wood', lambda p, u, t: ramp(.5+.5*sin(p[2]*34), '4a2a38', '70434a'), smooth=False, grain=UP)
            for x, w in ((s*.31, .085), (s*(W/2-.035), .115)):
                rows = []
                for i in range(11):
                    a = pi*i/10; o, n_ = arc(a, 1.07), arc(a, .97)
                    rows.append([o+A((x-w/2, 0, 0)), o+A((x+w/2, 0, 0)), n_+A((x+w/2+.0, 0, 0)), n_+A((x-w/2, 0, 0))])
                loft(rows, 'Iron', lambda p, u, t: ramp(.35+.6*abs(sin(t*pi*5)), iron, ihi), smooth=False)
                for a in (.32, .95, 1.57, 2.2): 
                    n_ = unit(A((0, sin(a)*R, cos(a)*Q))); rivets([arc(a, 1.07)+A((x, 0, 0))], n_)
        for z in (-1, 1): strap((0, y1+.022, z*(D/2+.005)), (W+.03, .062, .05))
        for s in (-1, 1): strap((s*(W/2+.005), y1+.022, 0), (.05, .062, D))
        # brow: a heavier gilt rim that dips toward the lock like a scowl
        for s in (-1, 1): tube([(s*.50, y1+.075, D/2+.030, .020), (s*.27, y1+.066, D/2+.047, .029), (s*.03, y1+.020, D/2+.052, .024)], 'Gold', lambda p, u, t: ramp(.5+.5*sin(t*30), 'd98a28', 'ffd263'), 6)
        ball((0, y1+.05, -.03), (W/2-.06, .19, D/2-.06), 'Void', '14051f', 14, 6)
        for a, b in (((-W/2+.06, y1-.012, D/2-.065), (W/2-.06, y1-.012, D/2-.065)),): tube([(*a, .030), (0, a[1]-.004, a[2]+.008, .032), (*b, .030)], 'Flesh', gum, 7)
        for s in (-1, 1): tube([(s*(W/2-.065), y1-.010, D/2-.07, .030), (s*(W/2-.065), y1-.010, -D/2+.10, .026)], 'Flesh', gum, 7)
        for i, x in enumerate(np.linspace(-.46, .46, 11)):
            L = .165 if i in (0, 10) else .115 if i in (1, 9, 5) else .055+.02*(i % 2)
            tooth((x, y1-.02, D/2-.055), (0, -1, .05), L, .040 if L > .1 else .030, (0, 0, -.01))
        for s in (-1, 1):
            for j, z in enumerate((.15, .02)): tooth((s*(W/2-.065), y1-.015, z), (0, -1, 0), (.10, .07)[j], .03)
    # eyes float in the dark, just under that brow, one wider than the other
    for s, c, sc in ((-1, (-.235, top+.205, .165), 1.12), (1, (.225, top+.20, .165), .94)):
        cut = [(-1.05, .20), (-.80, -.36), (-.34, -.74), (.25, -.76), (.76, -.42), (1.05, .20), (1.02, .80), (.42, .58), (-.12, .36), (-.60, .22)]
        def plate(k, z, mat, col, dome=.02):
            pts = [(c[0]-s*-x*.125*sc*k, c[1]+(y*.115*sc)*k, c[2]+z-.05*(x*k*.5)**2) for x, y in cut]
            mid = (c[0]+s*.02*sc, c[1]-.01, c[2]+z+dome)
            add(pts+[mid], [((i+1) % 10, i, 10)[::s] for i in range(10)], mat, col, fix=False, smooth=False)
            p = cur[-1]; f = p['F'][0]
            if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])[2] < 0: p['F'] = [f[::-1] for f in p['F']]
        plate(1.20, 0, 'GlowViolet', 'b783ff'); plate(.98, .014, 'GlowAmber', 'ffd75a')
        px, py = c[0]-s*.012, c[1]-.028*sc; r = .024*sc
        add([(px, py+.062*sc, c[2]+.042), (px+r, py, c[2]+.047), (px, py-.062*sc, c[2]+.034), (px-r, py, c[2]+.047)], [(0, 3, 2, 1)], 'Void', '12041c', fix=False, smooth=False)
        star((px+.036*sc, py+.030*sc, c[2]+.050), FRONT, .017, 'GlowStar', 'ffffff')
    finish('monster_mimic_chest_v4', 1.15, ao_reach=.26)

def owl():
    reset(88)
    group('Owl_Perch')
    bark = lambda p, u, t: ramp(.45+.35*sin(u*tau*6+p[1]*9)+.2*p[1]*3, '33202f', '5b3a45', '8f6457', 'c08d6a')
    N = 16; rows = []
    for y, r in ((0, .235), (.05, .185), (.14, .158), (.235, .162), (.275, .172)):
        rows.append([A((sin(a)*r*(1+(.20 if y < .03 else .05)*sin(5*a+.6)+.03*sin(9*a)), y+(.015*sin(3*a) if y > .2 else 0), cos(a)*r*(1+(.20 if y < .03 else .05)*sin(5*a+.6)))) for a in np.arange(N)*tau/N])
    loft(rows, 'Wood', bark, grain=UP, cap=False)
    rim = rows[-1]; c0 = A((0, .272, 0))
    loft([rim]+[[c0+(v-c0)*k+A((0, d, 0)) for v in rim] for k, d in ((.80, .006), (.50, -.002))]+[[c0]], 'Wood', lambda p, u, t: ramp(.5+.5*cos(t*pi*4), 'a87550', 'e8bd86'), fix=False, size=.3)
    if cur[-1]['F'] and True:
        p = cur[-1]; f = p['F'][0]
        if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])[1] < 0:
            p['F'] = [f[::-1] for f in p['F']]
            for k in ('C', 'uv'): p[k] = [q[::-1] for q in p[k]]
    tube(spl([(.08, .15, .02, .070), (.20, .195, .05, .058), (.30, .20, .075, .046), (.385, .245, .07, .036), (.43, .30, .06, .022)], 8), 'Wood', bark, 8)
    tube(spl([(.31, .205, .08, .028), (.37, .185, .13, .020), (.41, .20, .16, .009)], 4), 'Wood', bark, 6)
    tube(spl([(-.10, .16, -.02, .045), (-.21, .20, .02, .034), (-.27, .27, .02, .017)], 5), 'Wood', bark, 7)
    base = surface()
    drape((.235, .5, .06), .105, base, .024, MOSS, rings=3, n=13, hang=.05, sq=.62); drape((-.02, .5, .13), .10, base, .016, MOSS, rings=3, n=12, hang=.09, sq=.6)
    drape((-.11, .5, -.03), .085, base, .016, MOSS, rings=3, n=11, hang=.06); drape((.13, .10, .16), .07, base, .02, MOSS, rings=2, n=9, hang=.01)
    for x, y, z, a in ((.43, .30, .06, .3), (.41, .20, .16, 1.2), (-.27, .27, .02, -1.0)):
        for j in range(3):
            d = A((sin(a+j*1.3-1.3), .55, cos(a+j*1.3-1.3))); leaf((x, y, z), d, UP, .085, .045, 'Plume', lambda p, u, t: ramp(t, '25704a', '6cc25a', 'cdea78'), bend=-.2)
    group('Owl_Body', (0, .29, 0))
    prof = A([(.285, .075), (.32, .150), (.38, .205), (.46, .238), (.55, .243), (.63, .225), (.70, .205), (.76, .20)])
    def R(y): return np.interp(y, prof[:, 0], prof[:, 1])
    def lean(y): return -.035+.075*sin(pi*min(max((y-.30)/.45, 0), 1))      # proud chest
    def pt(y, a, k=1): return A((sin(a)*R(y)*k, y, cos(a)*R(y)*k*.90+lean(y)*(cos(a) > 0)*cos(a)))
    plum = ('1f1748', '3d2a78', '6646a6', '9a78cf'); cream = ('b97f4c', 'f0c98a', 'fff0cc')
    loft([[pt(y, a) for a in np.arange(16)*tau/16] for y in prof[:, 0]], 'Plume', lambda p, u, t: ramp(.4, *plum) if abs((u+.5) % 1-.5) > .17 else rgb('d9a86c'), size=.35)
    for k, y in enumerate((.385, .445, .505, .565, .625, .685, .735)):     # overlapping rows, low to high
        m = 19
        for j in range(m):
            a = (j+.5*(k % 2))*tau/m; aa = (a+pi) % tau-pi
            if .95 < abs(aa) < 2.1 and k < 6: continue                    # under the wings
            p = pt(y, a, 1.005); o = unit((sin(a), .12, cos(a))); down = unit(A((sin(a)*.10, -1, cos(a)*.10)))
            if abs(aa) < .95:
                bar = lambda q, u, t, k=k: ramp(t, *cream) if t < .5 or t > .9 else rgb('8a5a86') if k % 2 else rgb('e8b368')
                leaf(p, down, o, .098, .083, 'Plume', bar, bend=.10, ridge=.12, widths=(.7, 1, .82))
            else: leaf(p, down, o, .11, .092, 'Plume', lambda q, u, t, k=k: ramp(.25+.45*t+.05*k, *plum), bend=.08, ridge=.10, widths=(.7, 1, .8))
    for j in range(5):  # tail
        a = (j-2)*.17; leaf((sin(a)*.08, .40, -.17), (sin(a)*.9, -1, -.50), (0, .4, -1), .30-.02*abs(j-2), .085, 'Plume', lambda q, u, t: ramp(t, '2a1e5c', '5a3f9e', 'e7bf82') if t < .95 else rgb('fff0cc'), bend=.05, widths=(.7, .95, 1, .8))
    for s in (-1, 1):
        group('Owl_Wing_'+'RL'[s < 0], (s*.20, .70, 0))
        with xf(MIRROR if s < 0 else np.eye(4)):
            sh = A((.205, .715, .015))
            tube(spl([(.175, .745, .02, .035, .07), (.232, .69, .015, .050, .115), (.262, .58, -.01, .045, .135), (.268, .46, -.05, .034, .10), (.27, .35, -.10, .002, .002)], 8), 'Plume',
                 lambda p, u, t: ramp(.2+.4*t, *plum), 8, up=FRONT)
            for row, (y, L, W, m, c) in enumerate(((.565, .27, .062, 6, ('241a55', '4a3388', '7c5cbc', 'f2d093')), (.625, .185, .060, 6, ('33246c', '6547a6', 'a07fd6', 'c9aee8')), (.690, .125, .058, 6, ('4a3388', '7e5dc0', 'c6a6ea', 'f5dcae')))):
                for j in range(m):
                    f = j/(m-1); z = .125-.235*f; x = .272-.03*(2*f-1)**2+.013*row-.004*(y < .6)
                    p = A((x-.028*(row == 2), y-.055*f*(2-row)+.022*(1-abs(2*f-1)), z)); d = unit((.10-.06*row*.2, -1, -.10-.42*f))
                    leaf(p, d, (1, .10, .45-.9*f), L*(.78+.30*f), W, 'Plume', lambda q, u, t, c=c: ramp(t, *c), bend=.03, ridge=.13, widths=(.65, 1, .92))
            for q in ((.300, .62, .07), (.315, .55, .01), (.308, .47, .02), (.292, .66, -.02)): star(A(q)+(.016, 0, 0), (1, .1, .35), .017, 'GlowStar', 'fff3cf')
            # feathered boots and gold toes over the rim
            tube([(.085, .36, .075, .070), (.085, .305, .095, .052), (.085, .285, .105, .030)], 'Plume', lambda p, u, t: ramp(t, *cream[::-1]), 8)
            for j in range(3):
                a = (j-1)*.52; d = A((sin(a), 0, cos(a))); b = A((.085, .288, .105))
                tube(spl([(*b, .020), (*(b+d*.045+UP*.012), .021), (*(b+d*.078-UP*.006), .015), (*(b+d*.098-UP*.045), .0003)], 5), 'Bone', lambda p, u, t: ramp(t, 'e39a3a', 'ffc765', '3a2444'), 6)
    group('Owl_Head', (0, .74, 0))
    hc = A((0, .835, .015))
    with xf(turn(7, FRONT, (0, .75, 0)), turn(9, UP)):
        ball(hc, (.232, .172, .200), 'Plume', lambda p, u, t: ramp(.85-t*.75, *plum), 18, 10, size=.35)
        for k, (el, m) in enumerate(((.15, 17), (.55, 13), (.95, 9))):       # crown and nape
            for j in range(m):
                a = 1.25+(j+.5*(k % 2))*(tau-2.5)/(m-1); 
                if a > tau-1.2: continue
                d = A((sin(a)*cos(el), sin(el), cos(a)*cos(el))); p = hc+d*A((.232, .172, .200))
                back = unit(A((sin(a)*.25, -1, cos(a)*.25-.2))+d*.05)
                leaf(p, back, d, .115, .088, 'Plume', lambda q, u, t, k=k: ramp(.32+.35*t+.08*k, *plum), bend=.02, ridge=.10, widths=(.7, 1, .8))
        # facial discs: two shallow dishes meeting at the beak
        for s in (-1, 1):
            c = hc+A((s*.094, -.004, .170)); n = unit((s*.30, .02, 1)); r = unit(np.cross(UP, n)); u_ = np.cross(n, r); rows = []
            for q, h in ((1.12, -.045), (1.06, .010), (.92, .030), (.56, .010), (.50, .006)):
                rows.append([c+(r*cos(a)*1.0+u_*sin(a)*1.06)*.112*q+n*h for a in np.arange(18)*tau/18])
            loft(rows, 'Plume', lambda p, u, t: ramp(t, '4a3080', 'c98a4e', 'ffe9bf', 'f7d69b', '7a4a3a')*(1+.07*((u*18) % 2 < 1)), cap=False, fix=False, size=.3)
            pq = cur[-1]; f = pq['F'][40]
            if np.cross(pq['V'][f[1]]-pq['V'][f[0]], pq['V'][f[2]]-pq['V'][f[0]])[2] < 0:
                pq['F'] = [f[::-1] for f in pq['F']]
                for k in ('C', 'uv'): pq[k] = [z[::-1] for z in pq[k]]
            def disc(rad, h, dome, mat, col, at=(0, 0), m=14):
                e = c+r*at[0]+u_*at[1]+n*h; rows = [[e+(r*cos(a)+u_*sin(a))*rad*k+n*dome*(1-k*k) for a in np.arange(m)*tau/m] for k in (1, .62)]+[[e+n*dome]]
                loft(rows, mat, col, cap=False, fix=False); p = cur[-1]; f = p['F'][0]
                if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])[2] < 0:
                    p['F'] = [f[::-1] for f in p['F']]
                    for k in ('C', 'uv'): p[k] = [z[::-1] for z in p[k]]
            disc(.071, .006, .006, 'Void', '1b0d24'); disc(.063, .012, .024, 'GlowAmber', lambda p, u, t: ramp(t, 'ff8a10', 'ffc83a', 'ffe27a'))
            disc(.034, .029, .014, 'Flesh', '160a1e', (-s*.006, 0), 10); disc(.0125, .043, .003, 'GlowStar', 'ffffff', (-s*.006+.014, .016), 7); disc(.006, .043, .002, 'GlowStar', 'ffffff', (-s*.006-.012, -.014), 6)
            # crescent brows sweep off the beak and rise into horns
            def horn(off, w, cols, tip):
                P = spl([(s*.012, .845, .232), (s*.070, .930, .215), (s*.150, .965, .165), (s*.222, .985, .090), (s*(.262+tip*.4), 1.035+tip, .030)], 9)+A(off)
                rad = [.012, .026, .036, .043, .045, .041, .032, .018, .0004]
                tube([(*p, w*q*.55, w*q) for p, q in zip(P, rad)], 'Plume', lambda p, u, t: ramp(t, *cols), 6, up=(s*.25, 1, -.05))
            horn((0, 0, 0), 1.0, ('f0b860', 'fff0c8', 'ffe3a4', 'ffcf78'), .015); horn((s*.010, .010, -.045), 1.12, ('3a2878', '6243a8', '8a66cc', 'b793e6'), .035)
        tube(spl([(0, .858, .205, .024, .022), (0, .825, .243, .026, .026), (0, .785, .252, .017, .017), (0, .752, .232, .0004, .0004)], 6), 'Bone', lambda p, u, t: ramp(t, 'ffdc82', 'f0a03a', '6a3850'), 7, up=FRONT)
        for j in range(5):
            a = (j-2)*.42; leaf((sin(a)*.05, .765, .205), (sin(a)*.7, -1, .10), FRONT, .085-.012*abs(j-2), .042, 'Plume', lambda p, u, t: ramp(t, 'f3c988', 'fff4d8'), bend=.05)
    finish('fauna_moon_owl_v4', 1.05, ao_reach=.16)

def fox():
    reset(23)
    group('Fox_Body')
    headm = [turn(16, UP, (0, .60, .28)), turn(-5, FRONT, (0, .60, .28))]
    def anatomy():
        T = lambda pts, n=10, k=9, **kw: tube(spl(pts, k), 'Fur', '000000', n, **kw)
        T([(0, .485, -.34, .035, .04), (0, .485, -.27, .092, .105), (0, .475, -.15, .102, .118), (0, .475, .0, .092, .108), (0, .475, .13, .106, .140), (0, .52, .23, .090, .125), (0, .60, .285, .072, .088), (0, .675, .30, .068, .068)], 12, 14)
        T([(.066, .46, .17, .055, .075), (.072, .33, .185, .040, .048), (.070, .20, .195, .027, .030), (.068, .07, .195, .025, .026), (.068, .03, .200, .029, .028)])
        ball((.068, .030, .225), (.036, .030, .056), 'Fur', '000000')
        T([(-.066, .46, .17, .055, .075), (-.074, .36, .215, .040, .048), (-.074, .315, .305, .028, .031), (-.072, .235, .325, .023, .024), (-.070, .185, .320, .025, .024)])
        ball((-.070, .165, .335), (.033, .040, .034), 'Fur', '000000')
        for s in (-1, 1):
            z = -.02*s
            T([(s*.062, .48, -.215+z, .055, .10), (s*.080, .37, -.200+z, .054, .088), (s*.086, .275, -.205+z, .036, .052), (s*.082, .185, -.290+z, .024, .030), (s*.080, .09, -.285+z, .023, .025), (s*.080, .03, -.270+z, .027, .026)], up=FRONT)
            ball((s*.080, .029, -.243+z), (.035, .029, .054), 'Fur', '000000')
        with xf(*headm):
            ball((0, .705, .335), (.102, .086, .098), 'Fur', '000000', 14, 10)
            T([(0, .69, .37, .088, .068), (0, .675, .44, .050, .045), (0, .664, .505, .031, .029), (0, .661, .545, .016, .016)])
            for s in (-1, 1): ball((s*.062, .675, .345), (.050, .045, .060), 'Fur', '000000')
    inv = np.linalg.inv(headm[0]@headm[1])
    deep, indigo, violet, silver, white = '1c1748', '3a3590', '7264c8', 'c3b8f2', 'f1ecff'
    def pelt(p, u, t):
        x, y, z = p
        h = (inv@A((x, y, z, 1)))[:3]
        if y > .60 and h[2] > .23:                     # head: pale muzzle, cheeks and brow
            m = smoothstep(.700, .668, h[1]-.10*abs(h[0])) if h[2] > .33 else 0
            c = ramp(smoothstep(.62, .80, h[1]), violet, indigo, '322c80')
            c = c*(1-m)+rgb(white)*m
            blaze = smoothstep(.020, .008, abs(h[0]))*smoothstep(.38, .42, h[2])*(h[1] > .66)
            return c*(1-.55*blaze)+rgb(silver)*.55*blaze
        if y < .20: return ramp(y/.20, '15113a', deep, '2a2468')
        c = ramp((y-.20)/.40, '453e9c', violet, indigo, '2b266e')
        front = smoothstep(.14, .25, z)*smoothstep(.075, .035, abs(x))*(y > .30); under = smoothstep(.41, .36, y)*(abs(x) < .06)
        k = max(front, under*.8); return c*(1-k)+rgb(silver)*k
    skin(anatomy, .0115, 2050, 'Fur', pelt, relax=5, size=.3)
    # ruff: silver locks spill down the chest, indigo ones wrap the shoulders
    lock = lambda p, d, n, L, W, cols, bend=.18: leaf(p, d, n, L, W, 'Plume', lambda q, u, t: ramp(t, *cols), bend=bend, ridge=.26, widths=(.55, 1, .70))
    pale, mane = ('9a8ee0', 'd9d0fa', 'ffffff'), ('332d82', '6358bd', 'b2a5ee')
    for k, (y, z, m, L) in enumerate(((.455, .268, 4, .115), (.505, .300, 5, .13), (.560, .325, 6, .13), (.61, .345, 5, .11))):
        for j in range(m):
            f = (j/(m-1)-.5)*2; a = f*1.15; lock((sin(a)*.072, y+.018*abs(f), z-.07*(1-cos(a))-.012), (sin(a)*.45, -1, .10), (sin(a), .1, cos(a)), L*(1-.2*abs(f)), .062, pale)
    for s in (-1, 1):
        for j, (x, y, z) in enumerate(((.066, .615, .255), (.080, .565, .235), (.092, .515, .205), (.060, .64, .215), (.078, .59, .175), (.095, .53, .150))):
            lock((s*x, y, z), (s*.35, -.75, -.62), (s, .35, 0), .13, .066, mane)
        for j in range(3): lock((s*.088, .46-.045*j, -.20-.030*j), (s*.12, -.55, -.80), (s, .1, 0), .10, .055, mane, .1)
        lock((s*.03, .60, .20), (s*.15, -.05, -1), (s*.3, 1, 0), .13, .06, mane, -.12)
    group('Fox_Head', (0, .60, .28))
    with xf(*headm):
        for s in (-1, 1):
            # ears: broad cupped shells with silver down inside
            b = A((s*.066, .765, .315)); tip = A((s*.108, .905, .295)); out = unit((s*.35, 0, 1))
            rim = [A((s*.022, .772, .330)), A((s*.050, .850, .325)), tip, A((s*.112, .815, .305)), A((s*.106, .728, .300))]; back = A((s*.075, .790, .262)); inside = A((s*.072, .795, .300))
            add(rim+[back, A((s*.086, .850, .278))], [(0, 1, 6, 5), (1, 2, 6), (2, 3, 6), (3, 4, 5, 6), (4, 0, 5)], 'Fur', lambda p, u, t: ramp((p[1]-.75)/.15, '3a3590', '2b2670', '191444'), size=.3)
            add(rim+[inside], [(0, 1, 5), (1, 2, 5), (2, 3, 5), (3, 4, 5), (4, 0, 5)], 'Plume', lambda p, u, t: ramp((p[1]-.75)/.14, 'cdb8f6', 'a07fe0', '5b48b0'), fix=False, smooth=False)
            for j in range(3): lock(A((s*(.050+.018*j), .752, .322)), (s*(.15+.15*j), 1, .10), (0, 0, 1), .085-.012*j, .026, pale, .06)
            for d, L, r in (((s*.25, 1, -.02), .085, .0135), ((s*.75, 1, .10), .055, .010), ((-s*.25, 1, .06), .050, .009)): gem(tip-UP*.022, d, L, r, cols=('6a2fd0', 'b67cff', 'f6e2ff'))
            for j in range(4):      # cheek ruff
                lock((s*(.082-.004*j), .700-.022*j, .345-.004*j), (s*1.0, -.38-.22*j, -.42), (s*.3, .35, 1), .098-.010*j, .046, pale if j else mane, .02)
            hide = surface(['Fox_Body'])
            def rest(x, y): 
                q = (XF[-1]@A((x, y, 1.2, 1)))[:3]; d = XF[-1][:3, :3]@A((0, 0, -1.)); h, _ = cast(hide, q, d); return np.linalg.inv(XF[-1])@A((*h, 1)) if h is not None else A((x, y, .42, 1))
            alm = [(.022, .690), (.036, .708), (.058, .721), (.081, .727), (.070, .705), (.048, .690)]; c = np.mean(alm, 0)
            for grow, off, mat, col in ((1.42, .003, 'Void', '100b2b'), (1.0, .0075, 'GlowStar', 'c9f3ff')):
                V = [A((s*x, y, rest(s*x, y)[2]+off)) for x, y in (c+(A(q)-c)*grow for q in alm)]; V.append(A((s*c[0], c[1], rest(s*c[0], c[1])[2]+off+.004)))
                add(V, [((i+1) % 6, i, 6)[::-s] for i in range(6)], mat, col, fix=False, smooth=False)
            x, y = c[0]-.002, c[1]+.001; z = rest(s*x, y)[2]+.0145
            add([(s*x, y+.015, z-.002), (s*x+.0075, y, z), (s*x, y-.014, z), (s*x-.0075, y, z)], [(0, 3, 2, 1)], 'Void', '0a0724', fix=False, smooth=False)
        ball((0, .670, .557), (.018, .014, .015), 'Obsidian', '17112e', 8, 5)
        star(A((0, .762, .422)), (0, .75, 1), .024, 'GlowStar', 'e4f6ff')
    # tail: the great plume, S-curved, dissolving into starlight
    group('Fox_Tail', (0, .49, -.31))
    S = spl([(0, .490, -.300, .040), (.0, .455, -.385, .062), (.015, .435, -.490, .108), (.040, .475, -.610, .142), (.060, .585, -.690, .148), (.050, .705, -.690, .118), (.015, .800, -.625, .070), (-.020, .850, -.560, .003)], 15)
    fur = lambda p, u, t: ramp(t, '332d80', '4f46a8', '7a6ad0', 'b0a2f0', 'cfe6ff', 'f2fcff')
    X = S[:, :3]; Tn = np.gradient(X, axis=0); rows = []; u = A((1., 0, 0))
    for i, (q, t) in enumerate(zip(S, Tn)):
        t = unit(t); u = unit(u-t*(u@t)); w = np.cross(t, u)
        rows.append([X[i]] if q[3] < .006 else [X[i]+(u*cos(a)+w*sin(a))*q[3]*(1+(.09 if j % 2 else -.06)) for j, a in enumerate(np.arange(14)*tau/14+i*.09)])
    loft(rows, 'TailRamp', fur)
    for k in range(3, 14):
        m = 8 if 5 < k < 12 else 6; q = S[k]; t = unit(Tn[k]); w0 = unit(A((1., 0, 0))-t*t[0]); w1 = np.cross(t, w0); f = k/14
        for j in range(m):
            a = (j+.5*(k % 2))*tau/m; o = w0*cos(a)+w1*sin(a); L = (.17+.05*rng.random())*(1.12-.35*abs(f-.6)); p = X[k]+o*q[3]*.90
            d = unit(t+o*(.34 if f < .75 else .10)); W = .062*(1.15-.4*f); path = [(*p, W*.32, W*.18), (*(p+d*L*.45+o*.012), W*.46, W*.20), (*(p+d*L*.8+o*.004), W*.24, W*.12), (*(p+d*L-o*.012), .0003, .0003)]
            tube(path, 'TailRamp', lambda v, u, tt, f=f: fur(v, u, min(1, f*.92+.24*tt)), 4, up=o)
            part = cur[-1]; part['uv'] = [[(.5, .02+.96*min(1, f*.92+.24*(b-.02)/.96)) for _, b in c] for c in part['uv']]
    tip = X[-1]
    star(tip+A((-.030, .045, .035)), (.55, .1, 1), .070, 'GlowStar', 'f2fbff', roll=.15)
    for p, r in (((.045, .905, -.640), .030), ((-.085, .800, -.600), .024), ((.150, .770, -.720), .024), ((-.060, .640, -.800), .020), ((.195, .600, -.660), .022)): star(p, (.7, .1, .8), r, 'GlowStar', 'dff4ff', roll=r*9)
    hide = surface(['Fox_Body'])
    group('Fox_Stars')          # a small constellation across each flank
    for s in (-1, 1):
        for y, z, r in ((.52, .06, .017), (.485, -.02, .012), (.53, -.09, .021), (.50, -.17, .014), (.455, -.235, .018), (.41, -.19, .011)):
            h, n = cast(hide, (s*2, y, z), (-s, 0, 0)); star(h+n*.004, n, r, 'GlowStar', 'dff4ff', depth=.12)
    finish('fauna_crystal_fox_v4', .90, ao_reach=.13)

def slime():
    reset(5)
    N = 36
    prof = A([(0, .640), (.022, .700), (.065, .690), (.125, .600), (.20, .555), (.32, .555), (.45, .540), (.58, .500), (.70, .430), (.81, .330), (.89, .215), (.935, .105)])
    drips = [(0.35, .07, .30), (1.25, .10, .20), (2.2, .08, .34), (3.3, .09, .22), (4.2, .07, .30), (5.15, .11, .26)]
    def skin_(y, a, k=1):
        r = np.interp(y, prof[:, 0], prof[:, 1]); low = smoothstep(.17, .02, y)
        r *= 1+low*(.085*sin(6*a+.7)+.045*sin(11*a))+(1-low)*(.018*sin(3*a+1)+.012*sin(5*a+y*7))
        for c, w, h in drips:           # thick runs that slide down and pool
            d = abs((a-c+pi) % tau-pi); g = math.exp(-(d/.17)**2); r += g*(.050*smoothstep(h+.30, h, y)*smoothstep(-.05, .12, y))
        return A((sin(a)*r*k+.035*sin(y*2.4), y, cos(a)*r*k*.94))
    jade = lambda p, u, t: ramp(t, '0a5c44', '0f8f5c', '2fc878', '8df0a4')
    group('Slime_Gel')
    ys = list(prof[:, 0]); loft([[skin_(y, a) for a in np.arange(N)*tau/N] for y in ys]+[[A((.035*sin(.95*2.4), .955, 0))]], 'Gel', jade, cap=False, fix=True, sharp=180)
    shell = surface()
    group('Slime_Heart', (0, .2, 0))
    rows = [[A((sin(a)*r*(1+.06*sin(3*a+y*9)), y, cos(a)*r*.86*(1+.05*sin(4*a))-.13)) for a in np.arange(18)*tau/18] for y, r in ((.03, .43), (.075, .47), (.15, .42), (.27, .345), (.42, .32), (.56, .285), (.68, .215), (.77, .115))]
    loft(rows+[[A((0, .80, -.13))]], 'CoreRamp', lambda p, u, t: ramp(t, '0c7a55', '2ec96a', 'b8f552', '8affd0'))
    # floor of the pool keeps the lower rim saturated
    loft([[skin_(.012, a, .93)+A((0, .004, 0)) for a in np.arange(24)*tau/24], [A((sin(a)*.3, .035, cos(a)*.28)) for a in np.arange(24)*tau/24]], 'CoreRamp', '0c7a55', cap=False, fix=False)
    p = cur[-1]; f = p['F'][0]
    if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])[1] < 0: p['F'] = [f[::-1] for f in p['F']]; p['uv'] = [q[::-1] for q in p['uv']]
    for i, (x, y, z, r) in enumerate([(-.36, .22, .27, .046), (-.42, .37, .12, .030), (-.29, .13, .39, .028), (.03, .17, .44, .034), (-.10, .27, .405, .021), (.42, .52, .08, .034), (.36, .66, .05, .022), (-.40, .55, .05, .040),
                                      (-.30, .72, .03, .025), (.14, .79, .08, .030), (-.12, .81, .06, .021), (.46, .24, .06, .028), (.10, .10, .47, .017), (-.17, .09, .46, .022), (0, .45, -.45, .045), (.2, .3, -.46, .03), (-.22, .28, -.44, .035)]):
        ball((x, y, z), r, 'GlowMint', 'c9ffe6', 8 if r > .03 else 6, 5 if r > .03 else 4)
    # the swallowed key
    group('Slime_Key', (.27, .28, .33))
    with xf(move(.275, .285, .355), turn(20, UP), turn(-38, FRONT)):
        g = lambda p, u, t: ramp(.5+.5*sin(p[1]*60), 'ffb52e', 'fff0a0')
        ring_ = [(sin(a)*.052, .105+cos(a)*.052, 0, .017) for a in np.arange(11)*tau/10]; tube(ring_, 'Gold', g, 6, up=FRONT, cap=False)
        tube([(0, .055, 0, .017), (0, -.125, 0, .015)], 'Gold', g, 6, up=FRONT); ball((0, .045, 0), (.028, .014, .028), 'Gold', 'ffd769', 7, 4)
        slab((.034, -.105, 0), (.052, .026, .022), 'Gold', 'ffd05a', edge='fff0b0', bevel=.004); slab((.028, -.060, 0), (.040, .022, .022), 'Gold', 'ffd05a', edge='fff0b0', bevel=.004)
    group('Slime_Face', (0, .56, .4))
    def on(x, y, off): h, n = cast(shell, (x, y, 3), (0, 0, -1)); return h+n*off, n
    for s in (-1, 1):
        q, n = on(s*.205+.035, .555, 0); n = unit(n+A((0, 0, 1.3))); r = unit(np.cross(UP, n)); u_ = np.cross(n, r)
        def dome(rad, h, bulge, mat, col, at=(0, 0), m=16, sy=1.12):
            e = q+r*at[0]+u_*at[1]+n*h; rows = [[e+(r*cos(a)+u_*sin(a)*sy)*rad*cos(b)+n*bulge*sin(b) for a in np.arange(m)*tau/m] for b in (-.5, 0, .55, 1.05)]+[[e+n*bulge]]
            loft(rows, mat, col, cap=False, fix=True)
        dome(.128, -.010, .050, 'Flesh', '07382f'); dome(.112, .006, .052, 'GlowAmber', lambda p, u, t: ramp(t, 'ff9a14', 'ffc42e', 'ffe26a', 'ffe88a'))
        dome(.058, .044, .024, 'Flesh', '1a1024', (-s*.012, -.004), 12); dome(.022, .062, .010, 'GlowStar', 'ffffff', (-s*.012+.024, .032), 8, 1); dome(.010, .064, .006, 'GlowStar', 'ffffff', (-s*.012-.020, -.028), 6, 1)
        stroke([(s*.33+.035, .725, 0), (s*.25+.035, .765, 0), (s*.15+.035, .745, 0)], .030, 'Flesh', '07382f', shell, off=.010, step=.04, taper=True)
        for j in range(2): stroke([(s*(.345+.035*j)+.03, .420, 0), (s*(.330+.035*j)+.03, .392, 0)], .015, 'GlowPink', 'ff9ac0', shell, off=.008)
    mouth = [(.035+x, .435-.055*cos(x*11.5)+.02*(x > 0)*x*6, 0) for x in np.linspace(-.125, .125, 9)]
    stroke(mouth, .030, 'Flesh', '07382f', shell, off=.008, step=.04, taper=True)
    for x, L in ((-.045, .040), (.085, .032)):
        h, n = on(.035+x, .385, .014); add([h+A((-.017, .004, 0)), h+A((.017, .004, 0)), h+A((0, L, .004)), h+n*.010+A((0, .012, 0))], [(0, 1, 3), (1, 2, 3), (2, 0, 3)], 'Bone', 'fffbe6', fix=False, smooth=False)
    # wet highlights painted on, the way an inked slime would have them
    for pts, w in (([(-.36, .60, 0), (-.335, .70, 0), (-.275, .785, 0), (-.20, .84, 0)], .042), ([(-.395, .49, 0), (-.392, .53, 0)], .036), ([(.47, .30, 0), (.485, .40, 0), (.475, .47, 0)], .022)):
        stroke(pts, w, 'GlowMint', 'e9fff4', shell, off=.006, step=.035, taper=True)
    for a, r, k in ((.62, .705, .050), (.80, .675, .026), (5.55, .70, .038), (3.6, .70, .04)):
        c = A((sin(a)*r, 0, cos(a)*r)); loft([[c+A((sin(b)*k*q, y*k, cos(b)*k*q)) for b in np.arange(9)*tau/9] for y, q in ((0, .95), (.25, 1), (.62, .72))]+[[c+UP*k*.85]], 'Flesh', lambda p, u, t: ramp(t, '0f8f5c', '3fd884', 'c6ffd0'))
    group('Slime_Crown', (.08, .92, 0))
    with xf(move(.098, .915, .015), turn(-15, FRONT), turn(9, (1, 0, 0))):
        m = 20; jig = rng.uniform(.955, 1.045, (4, m))
        def ring_(y, r, k): return [A((sin(a)*r*jig[k][j], y, cos(a)*r*jig[k][j])) for j, a in enumerate(np.arange(m)*tau/m)]
        ham = lambda p, u, t: ramp(.5+.5*sin(p[0]*61+p[2]*47+p[1]*70), 'd98a24', 'ffc548', 'ffe58e')
        pk = [.215 if j % 4 == 0 else .105 if j % 4 in (1, 3) else .075 for j in range(m)]; pk[8] = .165; pk[9] = .09      # one point is bent
        out = [ring_(-.045, .205, 0), ring_(.0, .216, 1), ring_(.055, .214, 2)]
        top_ = [A((sin(a)*(.216+.16*(h-.05)), h, cos(a)*(.216+.16*(h-.05)))) for h, a in zip(pk, np.arange(m)*tau/m)]
        inn = [[v*A((.90, 1, .90)) for v in r_] for r_ in (top_, out[2], out[0])]
        loft(out+[top_]+inn+[out[0]], 'Gold', ham, cap=False, smooth=False, fix=False)
        p = cur[-1]; f = p['F'][0]; mid = np.mean([p['V'][i] for i in f], 0)-(XF[-1][:3, 3])
        if np.cross(p['V'][f[1]]-p['V'][f[0]], p['V'][f[2]]-p['V'][f[0]])@mid < 0: p['F'] = [f[::-1] for f in p['F']]; p['C'] = [q[::-1] for q in p['C']]
        for y, r in ((-.038, .213), (.042, .222)): tube([(sin(a)*r, y, cos(a)*r, .0135) for a in np.arange(21)*tau/20], 'Gold', ham, 5, cap=False, smooth=False)
        for j in range(0, m, 4):
            v = top_[j]; ball(v+UP*.012, .025, 'Gold', 'ffe08a', 7, 5); a = j*tau/m
            o = A((sin(a), 0, cos(a))); s_ = A((cos(a), 0, -sin(a))); c = o*.216+UP*.002
            loft([[c+s_*x*.024+UP*y*.026+o*.006 for x, y in ((0, 1), (1, 0), (0, -1), (-1, 0))], [c+o*.030]], 'Amethyst', lambda p, u, t: ramp(t, '6a22cc', 'e0b0ff'), cap=False, smooth=False)
    finish('monster_fen_slime_king_v4', 1.30, ao_reach=.22, shadow='06302a')

MAKERS = dict(golem=golem, wraith=wraith, mimic=mimic, owl=owl, fox=fox, slime=slime)
FILES = dict(golem='monster_moss_golem_v4', wraith='monster_glitch_wraith_v4', mimic='monster_mimic_chest_v4', owl='fauna_moon_owl_v4', fox='fauna_crystal_fox_v4', slime='monster_fen_slime_king_v4')

# ================================================================== proof
def studio(w, h, samples=16):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 12; sc.cycles.sample_clamp_indirect = 4
    prefs = bpy.context.preferences.addons['cycles'].preferences; sc.cycles.device = 'CPU'
    try:
        prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
        for d in prefs.devices: d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices): sc.cycles.device = 'GPU'
    except Exception as e: print('OPTIX unavailable, CPU:', e)
    print('W3-5 Cycles device', sc.cycles.device)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'; sc.view_settings.exposure = .35
    sc.world = bpy.data.worlds.new('Dusk'); sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes['Background'].inputs; bg[0].default_value = (.20, .19, .42, 1); bg[1].default_value = .62
    ng = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree'); ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl, gl, out = ng.nodes.new('CompositorNodeRLayers'), ng.nodes.new('CompositorNodeGlare'), ng.nodes.new('NodeGroupOutput')
    for k, v in (('Type', 'Bloom'), ('Threshold', 1.3), ('Strength', .30), ('Size', .45)):
        try: gl.inputs[k].default_value = v
        except Exception as e: print('glare', k, e)
    ng.links.new(rl.outputs[0], gl.inputs[0]); ng.links.new(gl.outputs[0], out.inputs[0]); sc.compositing_node_group = ng
    return sc
def flat(name, c, rough=.9, glow=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; p = m.node_tree.nodes['Principled BSDF'].inputs
    p['Base Color'].default_value = (*linear(rgb(c)), 1); p['Roughness'].default_value = rough
    if glow: p['Emission Color'].default_value = (*linear(rgb(c)), 1); p['Emission Strength'].default_value = glow
    return m
def bring(key, pos=(0, 0, 0), yaw=0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT/(FILES[key]+'.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    M = Matrix.Translation((pos[0], -pos[2], pos[1])) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if o.parent is None: o.matrix_world = M @ o.matrix_world
    return new
def lamp(pos, at, watts, col, size):
    d = bpy.data.lights.new('Studio', 'AREA'); d.energy, d.color, d.size = watts, col, size
    o = bpy.data.objects.new('Studio', d); bpy.context.collection.objects.link(o)
    o.location = Vector((pos[0], -pos[2], pos[1])); t = Vector((at[0], -at[2], at[1])); o.rotation_euler = (t-o.location).to_track_quat('-Z', 'Y').to_euler()
def camera(pos, at, ortho):
    c = bpy.data.cameras.new('Cam'); o = bpy.data.objects.new('Cam', c); bpy.context.collection.objects.link(o)
    c.type = 'ORTHO'; c.ortho_scale = ortho; c.clip_end = 200
    o.location = Vector((pos[0], -pos[2], pos[1])); t = Vector((at[0], -at[2], at[1])); o.rotation_euler = (t-o.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = o
def block(c, s, mat, bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(c[0], -c[2], c[1])); o = bpy.context.object; o.scale = (s[0], s[2], s[1]); o.data.materials.append(mat)
    if bevel: bpy.ops.object.transform_apply(location=False, rotation=False); md = o.modifiers.new('b', 'BEVEL'); md.width = bevel; md.segments = 3
    return o
def look(key, yaw, path, zoom=1.0, lift=None, px=900):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = studio(px, px)
    bring(key, yaw=yaw)
    block((0, -.5, 0), (60, 1, 60), flat('Floor', '39345f'))
    h = dict(golem=2.35, wraith=2.15, mimic=1.15, owl=1.05, fox=.9, slime=1.3)[key]; w = max(h, dict(mimic=1.45, slime=1.5, fox=1.3).get(key, h))
    mid = h/2 if lift is None else lift
    e = w*w
    lamp((-1.5*w, 1.9*w, 1.7*w), (0, mid, 0), 95*e, (1, .80, .56), w); lamp((1.9*w, 1.3*w, -1.3*w), (0, mid, 0), 120*e, (.36, .58, 1), w*.9); lamp((1.6*w, .8*w, 2*w), (0, mid, 0), 32*e, (.72, .60, 1), w*1.4)
    camera((0, mid+w*.9, 5*w), (0, mid, 0), w*1.22/zoom)
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
def sheet():
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = studio(1600, 900)
    stone, ledge = flat('Floor', '37325c'), flat('Ledge', '2c2850'); gilt = flat('Gilt', 'f0b45a', .4, .25)
    Y = 1.66
    block((0, -.5, 5), (40, 1, 14.0), stone); block((0, Y/2-.5, -5.0), (40, Y+1, 6.6), ledge, .04); block((0, 6, -8), (60, 30, .2), flat('Dusk', '1f1c42'))
    block((0, Y-.035, -1.69), (40, .02, .02), gilt)
    spots = [('wraith', -2.35, Y, -2.75, 14), ('golem', .02, Y, -2.95, -8), ('owl', 2.35, Y, -2.55, -16), ('mimic', -2.42, 0, .1, 18), ('fox', -.02, 0, .1, 52), ('slime', 2.35, 0, .1, -10)]
    names = dict(golem='Moss Golem', wraith='Glitch Wraith', mimic='Mimic Chest', owl='Moon-Owl', fox='Crystal Fox', slime='Fen Slime King')
    font_i = flat('Ink', 'f5e2bd', .8, .55); dim = flat('Dim', '9a92cc', .8, .4)
    for k, x, y, z, yaw in spots:
        bring(k, (x, y, z), yaw)
        zz = -1.695 if y else 1.18
        for txt, size, dy, m in ((names[k], .135, 0, font_i), (f'{tris(OUT/(FILES[k]+".glb")):,} tris', .085, -.125, dim)):
            c = bpy.data.curves.new('t', 'FONT'); c.body = txt; c.size = size; c.align_x = 'CENTER'; c.extrude = .002; c.materials.append(m)
            o = bpy.data.objects.new('t', c); bpy.context.collection.objects.link(o)
            if y: o.location = (x, 1.688, Y-.21+dy); o.rotation_euler = (pi/2, 0, 0)
            else: o.location = (x, -zz-.0+dy*2.6*-1*-1, .004); o.rotation_euler = (radians(38), 0, 0)
    lamp((-5, 7, 6.5), (0, 1.4, -1), 1250, (1, .80, .57), 3.2); lamp((6, 5.5, -1.0), (0, 1.8, -1.6), 620, (.36, .57, 1), 2.6); lamp((-6.2, 4.6, -1.4), (0, 1.8, -1.8), 380, (.62, .38, 1), 2.4); lamp((4, 2.2, 8), (0, 1.4, -1), 340, (.72, .62, 1), 4)
    camera((0, 5.2, 14), (0, 1.80, -1.2), 7.35)
    SHEET.parent.mkdir(parents=True, exist_ok=True); sc.render.filepath = str(SHEET); bpy.ops.render.render(write_still=True)
    print('W3-5 sheet', SHEET)

def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['all']
    if args[0] in ('all', 'build'):
        for k in (args[1].split(',') if len(args) > 1 else MAKERS):
            bpy.ops.wm.read_factory_settings(use_empty=True); MAKERS[k]()
    if args[0] in ('all', 'sheet'): sheet()
    if args[0] == 'look': look(args[1], float(args[2]), args[3], *(float(a) for a in args[4:6]))
try: main()
except Exception:
    traceback.print_exc(); sys.stdout.flush(); sys.exit(1)
