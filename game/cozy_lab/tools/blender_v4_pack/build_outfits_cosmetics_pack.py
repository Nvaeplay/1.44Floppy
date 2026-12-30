"""Wizard Outfits & Character Cosmetics pack (W2-3). Blender 5.3, headless:

    blender --background --factory-startup --python build_outfits_cosmetics_pack.py -- [build] [proof] [qa=<dir>] [only=<stem>,...]

With no stage named, runs build + proof. Coordinates are Godot metres (x right, y up,
+z toward the viewer); only `bc` changes axes, and the exporter turns them back.
Every GLB keeps its display furniture in its own node (Stand / Blocks / Display), so
the garment can be shown without it.
"""
import json
import struct
import sys
from math import sin, cos, pi, tau, radians, acos, sqrt
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector as V

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1]
OUT = LAB/'assets/models_v4_pack/outfits_cosmetics'
SHEET = LAB.parents[1]/'docs/phase7_asset_pack/sheet_08_outfits_cosmetics.png'
TRIS = (700, 4500)
STEMS = ['outfit_starlight_mantle_v4', 'outfit_fen_herbalist_poncho_v4', 'outfit_oracle_crimson_robe_v4',
         'outfit_hacker_circuit_cloak_v4', 'cosmetic_hats_hoods_trio_v4', 'cosmetic_pauldrons_boots_set_v4']


def bc(p):
    return (p[0], -p[2], p[1])


def rgb(h):
    return np.array([int(h[i:i+2], 16)/255 for i in (0, 2, 4)])


def lin(h):
    return [float(c) for c in rgb(h)**2.2] + [1.0]


# ---------------------------------------------------------------- textures

def noise(n, fu, fv, seed):
    """Seamless noise, unit deviation. fu/fv: features across the tile, each way."""
    k = np.fft.fftfreq(n)*n
    ku, kv = np.meshgrid(k, k)
    w = np.fft.fft2(np.random.default_rng(seed).normal(size=(n, n)))
    r = np.real(np.fft.ifft2(w*np.exp(-.5*((ku/fu)**2+(kv/fv)**2))))
    return (r-r.mean())/r.std()


def normals(h, strength):
    du = (np.roll(h, -1, 1)-np.roll(h, 1, 1))*strength
    dv = (np.roll(h, -1, 0)-np.roll(h, 1, 0))*strength
    n = np.stack((-du, -dv, np.ones_like(h)), -1)
    return .5+.5*n/np.linalg.norm(n, axis=-1, keepdims=True)


def image(name, px, data=False):
    n = px.shape[0]
    im = bpy.data.images.new(name, n, n, alpha=False)
    im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    full = np.ones((n, n, 4), np.float32)
    full[:, :, :3] = np.clip(px, 0, 1)
    im.pixels.foreach_set(full.ravel())
    im.update()
    im.pack()
    return im


def detail(kind):
    """Near-white surface grain, tinted by each material's base colour."""
    n = 256
    a = noise(n, 5, 5, 3)
    if kind == 'wood':
        h = .6*noise(n, 26, 1.6, 11)+.5*np.sin(noise(n, 5, 1, 12)*2.6+np.indices((n, n))[1]*tau*5/n)
        return .80+.13*h, h, 1.0
    if kind == 'leather':
        h = noise(n, 26, 26, 21)
        h = -np.abs(h)*.8
        return .93+.10*h+.05*a, h, 1.5
    if kind == 'metal':
        h = noise(n, 9, 9, 31)
        return .94+.05*h, h, .9
    if kind == 'linen':
        v, u = np.indices((n, n))*tau/n
        h = np.sin(u*42)*np.cos(v*21)+np.cos(u*21)*np.sin(v*42)
        return .90+.045*h+.04*a, h, .5
    h = noise(n, 34, 4, 41)*.7+noise(n, 70, 70, 42)*.3     # velvet nap
    return .88+.09*h+.04*a, h, .7


# name: colour, grain, roughness, metallic, emission
PAINT = {
    'Walnut': ('8a5230', 'wood', .58, 0, 0), 'WalnutDark': ('56301f', 'wood', .62, 0, 0),
    'Linen': ('d9bd93', 'linen', .92, 0, 0), 'Gold': ('ffbe45', 'metal', .30, .82, .05),
    'Brass': ('d99440', 'metal', .36, .80, .03), 'Iron': ('4a4358', 'metal', .45, .75, 0),
    'Leather': ('8c4e2b', 'leather', .62, 0, 0), 'LeatherDark': ('4b2a26', 'leather', .60, 0, 0),
    'Void': ('0b0714', 'velvet', .95, 0, 0),
    'RoyalVelvet': ('3551c4', 'velvet', .80, 0, 0), 'VioletSatin': ('6a3fb4', 'velvet', .55, 0, 0),
    'Moss': ('55883a', 'velvet', .92, 0, 0), 'Pine': ('25553a', 'velvet', .92, 0, 0),
    'Ochre': ('e39a31', 'velvet', .80, 0, 0), 'LeafEnamel': ('7fc447', 'metal', .35, .25, .06),
    'Amethyst': ('8a45c9', 'velvet', .72, 0, 0), 'AmethystDark': ('41206e', 'velvet', .80, 0, 0),
    'Wine': ('a81f3c', 'velvet', .78, 0, 0), 'Teal': ('2a8f8c', 'velvet', .85, 0, 0),
    'Obsidian': ('2b2744', 'velvet', .42, .12, 0), 'ObsidianDeep': ('151226', 'velvet', .55, .05, 0),
    'Plume': ('f0a83c', 'velvet', .75, 0, 0), 'PlumeTeal': ('2fb3a2', 'velvet', .75, 0, 0),
    'EnamelViolet': ('6f35b8', 'metal', .28, .45, 0),
    'GlowCyan': ('3fe4ff', None, .25, 0, 2.4), 'GlowViolet': ('b065ff', None, .18, 0, 1.0),
    'GlowAmber': ('ffb23e', None, .25, 0, 1.6), 'GlowLeaf': ('8dff6a', None, .2, 0, 1.3),
    'Lens': ('7fe9ff', None, .08, .1, .7),
}
MATS = {}
GRAIN = {}


def wire(name, albedo, normal, bump, tint=None, rough=.8, metal=0., orm=None, emit=0., glow=None, both=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = not both
    t = m.node_tree
    p = t.nodes['Principled BSDF'].inputs

    def tex(im):
        n = t.nodes.new('ShaderNodeTexImage')
        n.image = im
        return n.outputs[0]
    if albedo and tint:
        mix = t.nodes.new('ShaderNodeMix')
        mix.data_type, mix.blend_type = 'RGBA', 'MULTIPLY'
        mix.inputs[0].default_value = 1
        a, b = [s for s in mix.inputs if s.type == 'RGBA']
        t.links.new(tex(albedo), a)
        b.default_value = tint
        t.links.new([s for s in mix.outputs if s.type == 'RGBA'][0], p['Base Color'])
    elif albedo:
        t.links.new(tex(albedo), p['Base Color'])
    else:
        p['Base Color'].default_value = tint
    p['Roughness'].default_value, p['Metallic'].default_value = rough, metal
    if orm:
        sep = t.nodes.new('ShaderNodeSeparateColor')
        t.links.new(tex(orm), sep.inputs[0])
        t.links.new(sep.outputs[1], p['Roughness'])
        t.links.new(sep.outputs[2], p['Metallic'])
    if normal:
        n = t.nodes.new('ShaderNodeNormalMap')
        n.inputs['Strength'].default_value = bump
        t.links.new(tex(normal), n.inputs['Color'])
        t.links.new(n.outputs[0], p['Normal'])
    if emit:
        if glow:
            t.links.new(tex(glow), p['Emission Color'])
        else:
            p['Emission Color'].default_value = tint
        p['Emission Strength'].default_value = emit
    MATS[name] = m
    return m


def mat(name):
    if name in MATS:
        return MATS[name]
    colour, grain, rough, metal, emit = PAINT[name]
    al = no = None
    if grain:
        if grain not in GRAIN:
            a, h, k = detail(grain)
            GRAIN[grain] = (image('grain_'+grain, np.repeat(a[..., None], 3, 2)),
                            image('relief_'+grain, normals(h, k), True))
        al, no = GRAIN[grain]
    # Sheet-like parts are seen from both faces.
    return wire(name, al, no, .6, lin(colour), rough, metal, emit=emit,
                both=name in ('LeafEnamel', 'Plume', 'PlumeTeal'))


# ---------------------------------------------------------------- mesh

NODES = {}
CUR = None


def node(name):
    global CUR
    CUR = NODES.setdefault(name, dict(v=[], f=[], xf=Matrix()))


def patch(rows, m, closed=False, uv=None, soft='auto', solid=0, caps=False, us=None, size=(1, 1)):
    """Skin rows of points. solid=1 turns the faces outward, -1 inward; 0 keeps
    (down the rows) x (along a row). soft: True / False / 'auto' (split at 48 degrees)."""
    rows = [[V(p) for p in r] for r in rows]
    n = max(map(len, rows))
    cols = n if closed else n-1
    if us is None:
        us = [c/cols for c in range(cols+1)]
    if uv is None:
        last = len(rows)-1
        uv = lambda r, c: (us[c]*size[0], (1-r/last)*size[1])
    base, idx = len(CUR['v']), []
    for r in rows:
        idx.append([base+i for i in range(len(r))])
        base += len(r)
    pts = [p for r in rows for p in r]
    faces = []
    for r in range(len(rows)-1):
        a, b = idx[r], idx[r+1]
        for c in range(cols):
            d = (c+1) % n
            loop = [(a[c if len(a) > 1 else 0], uv(r, c)), (b[c if len(b) > 1 else 0], uv(r+1, c)),
                    (b[d if len(b) > 1 else 0], uv(r+1, c+1)), (a[d if len(a) > 1 else 0], uv(r, c+1))]
            seen, keep = set(), []
            for i, t in loop:
                if i not in seen:
                    seen.add(i)
                    keep.append((i, t))
            if len(keep) > 2:
                faces.append(keep)
    if caps:
        for r, turn in ((0, 1), (-1, 0)):
            if len(idx[r]) > 2:
                f = [(i, (.5+.4*cos(tau*k/n), .5+.4*sin(tau*k/n))) for k, i in enumerate(idx[r])]
                faces.append(f if turn else f[::-1])
    if solid:
        mid, start = sum(pts, V())/len(pts), idx[0][0]
        vol = 0
        for f in faces:
            q = [pts[i-start]-mid for i, _ in f]
            vol += sum(q[0].dot(q[k].cross(q[k+1])) for k in range(1, len(q)-1))
        if vol*solid < 0:
            faces = [f[::-1] for f in faces]
    CUR['v'] += [CUR['xf'] @ p for p in pts]
    CUR['f'] += [(f, m, soft) for f in faces]


def frames(path, closed, start=None):
    path = [V(p) for p in path]
    n = len(path)
    tan = []
    for i in range(n):
        a = path[i-1] if closed or i else path[0]
        b = path[(i+1) % n] if closed or i < n-1 else path[-1]
        tan.append((b-a).normalized())
    u = V(start) if start is not None else tan[0].orthogonal()
    us = []
    for t in tan:
        u = (u-t*u.dot(t)).normalized()
        us.append(u.copy())
    return path, tan, us


def tube(path, r, m, n=5, closed=False, squash=1., start=None, soft=True):
    path, tan, us = frames(path, closed, start)
    count = len(path)
    twist = 0
    if closed:
        end = (us[-1]-tan[0]*us[-1].dot(tan[0])).normalized()
        twist = -end.angle(us[0])*(1 if end.cross(us[0]).dot(tan[0]) < 0 else -1)
    rows, acc, vs = [], 0, []
    for i in range(count+(1 if closed else 0)):
        j = i % count
        if i:
            acc += (path[j]-path[i-1]).length
        vs.append(acc)
        if i == count:
            break
        rad = r[j] if isinstance(r, (list, tuple)) else r
        w = tan[j].cross(us[j])
        rows.append([path[j]+(us[j]*cos(tau*k/n+twist*i/count)+w*sin(tau*k/n+twist*i/count)*squash)*rad
                     for k in range(n)])
    if closed:
        # Join the ring by repeating row 0's positions; seam verts are coincident.
        rows.append([p.copy() for p in rows[0]])
    patch(rows, m, True, lambda a, c: (c/n, vs[a]*6), soft, 1, not closed)


def strap(centres, norms, w, th, m, closed=False, size=5):
    path, tan, _ = frames(centres, closed)
    rows = []
    for p, t, nn in zip(path, tan, norms):
        nn = V(nn)
        s = t.cross(nn).normalized()*w/2
        k = nn.normalized()*th
        rows.append([p-s, p+s, p+s+k, p-s+k])
    if closed:
        rows.append([q.copy() for q in rows[0]])
    patch(rows, m, True, lambda r, c: ((0, 1, 1.05, 0, 0)[c], r/len(rows)*size), 'auto', 1, not closed)


def lathe(prof, m, n=12, at=(0, 0, 0), sx=1., sz=1., soft='auto', size=(2, 1), turn=0.):
    rows = []
    for y, r in prof:
        rows.append([(at[0], at[1]+y, at[2])] if r < 1e-5 else
                    [(at[0]+r*sx*sin(a*tau/n+turn), at[1]+y, at[2]+r*sz*cos(a*tau/n+turn)) for a in range(n)])
    patch(rows, m, True, None, soft, 1, True, size=size)


def box(c, s, m, bevel=.008, size=(4, 1)):
    x, y, z = s[0]/2, s[1], s[2]/2
    def ring(h, k):
        return [(c[0]+a*(x-k), c[1]+h, c[2]+b*(z-k)) for a, b in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
    rows = [ring(0, 0), ring(y-bevel, 0), ring(y, bevel)]
    patch(rows, m, True, lambda r, col: ((0, 1, 1.4, 2.4, 2.8)[col]*size[0]*.3, r*.3*size[1]), 'auto', 1, True)


def basis(n, up=(0, 1, 0)):
    n = V(n).normalized()
    r = V(up).cross(n)
    r = r.normalized() if r.length > 1e-4 else n.orthogonal().normalized()
    return r, n.cross(r), n


def star(c, n, R, m, points=4, inner=.34, depth=.35, up=(0, 1, 0)):
    c = V(c)
    r, u, n = basis(n, up)
    ring = []
    for i in range(points*2):
        a = pi*i/points
        k = R*(inner if i % 2 else (1 if points < 5 or i % 4 == 0 else .68))
        ring.append(r*sin(a)*k+u*cos(a)*k)
    patch([[c+n*R*depth], [c+q for q in ring], [c-n*R*.12+q*.9 for q in ring]], m, True, None, False, 1, True)


def gem(c, n, R, m, h=.6, seg=6, up=(0, 1, 0), tall=1.):
    c = V(c)
    r, u, n = basis(n, up)
    def ring(k, d, t):
        return [c+n*R*d+(r*sin(tau*(i+t)/seg)+u*cos(tau*(i+t)/seg)*tall)*R*k for i in range(seg)]
    patch([ring(.5, h, .5), ring(.95, h*.5, 0), ring(1, 0, 0)], m, True, None, False, 1, True)


def crescent(c, n, R, m, depth=.22, up=(0, 1, 0), seg=14):
    c = V(c)
    r, u, n = basis(n, up)
    d, k = .38, .8
    y = (1-k*k+d*d)/(2*d)
    a0, b0 = acos(y), acos((y-d)/k)
    rows = []
    for i in range(seg+1):
        f = i/seg
        a, b = a0+(tau-2*a0)*f, b0+(tau-2*b0)*f
        o = (r*sin(a)+u*cos(a))*R
        q = (r*sin(b)*k+u*(cos(b)*k+d))*R
        t = depth*R*sin(pi*min(1, max(0, .06+.88*f)))
        rows.append([c+o-n*.03*R, c+o+n*t*.45, c+(o+q)/2+n*t, c+q+n*t*.45, c+q-n*.03*R])
    patch(rows, m, True, None, 'auto', 1, True)


def leaf(base, along, n, L, W, m, seg=4, curl=.15):
    base, d, n = V(base), V(along).normalized(), V(n).normalized()
    s = d.cross(n).normalized()
    rows = []
    for i in range(seg+1):
        f = i/seg
        w = W*sin(pi*min(1, f*.93+.07))**.8*(1-.25*f) if i < seg else 0
        p = base+d*L*f+n*L*curl*sin(pi*f)
        rows.append([p-s*w, p+n*W*.28*(1-f), p+s*w] if w else [p])
    patch(rows, m, False, lambda r, c: (c/2, r/seg), False)


# ---------------------------------------------------------------- cloth

class Cloth:
    """A garment shell: profile keys (t, y, rx, z_front, z_back, fold) from neck to hem.
    `cut(a)` trims the hem per angle, `gap(t)` opens the front (half angle)."""

    def __init__(self, keys, fold=None, cut=None, gap=None, smooth=True, drape=None):
        k = np.array(keys, float)
        t = np.linspace(0, 1, 401)
        x, y = k[:, 0], k[:, 1:]
        if smooth:
            m = np.gradient(y, x, axis=0)
            i = np.clip(np.searchsorted(x, t, side='right')-1, 0, len(x)-2)
            h = (x[i+1]-x[i])[:, None]
            s = ((t-x[i])[:, None])/h
            self.tab = ((2*s**3-3*s**2+1)*y[i]+(s**3-2*s**2+s)*h*m[i]
                        + (3*s**2-2*s**3)*y[i+1]+(s**3-s**2)*h*m[i+1])
            self.tab[:, 4] = np.maximum(0, self.tab[:, 4])
        else:
            self.tab = np.stack([np.interp(t, x, y[:, c]) for c in range(5)], 1)
        self.t = t
        self.fold = fold or (lambda a, t: 0*a)
        self.cut = cut or (lambda a: 1+0*a)
        self.gap = gap or (lambda t: 0*t)
        self.drape = drape
        step = np.hypot(np.diff(self.tab[:, 0]), np.diff(self.tab[:, 1]))
        self.arc = np.concatenate(([0], np.cumsum(step)))

    def ang(self, u, t):
        g = self.gap(t)
        return g+(tau-2*g)*u

    def raw(self, u, t):
        y, rx, zf, zb, amp = [np.interp(t, self.t, self.tab[:, c]) for c in range(5)]
        a = self.ang(u, t)
        f = amp*self.fold(a, t)
        ca = cos(a)
        zr = zf if ca > 0 else zb
        q = V((sin(a)*(rx+f), y, ca*(zr+f)))
        return self.drape(q, a, t) if self.drape else q

    def eff(self, u, t):
        return t*float(self.cut(self.ang(u, t)))

    def nrm(self, u, te):
        e = .004
        du = self.raw(u+e, te)-self.raw(u-e, te)
        dt = self.raw(u, min(1, te+e))-self.raw(u, max(0, te-e))
        return dt.cross(du).normalized()

    def pt(self, u, t, off=0., trim=True):
        te = self.eff(u, t) if trim else t
        p = self.raw(u, te)
        return p+self.nrm(u, te)*off if off else p

    def at(self, u, y):
        lo, hi = 0., 1.
        for _ in range(24):
            mid = (lo+hi)/2
            lo, hi = (mid, hi) if self.raw(u, mid).y > y else (lo, mid)
        return (lo+hi)/2

    def skin(self, m, us, ts, off=0., closed=False, inside=False, soft=True):
        cols = us[:-1] if closed else us
        rows = [[self.pt(u, t, off) for u in cols] for t in ts]
        uv = lambda r, c: (us[c], 1-self.eff(us[c] % 1. if closed else us[c], ts[r]))
        if inside:
            rows = [r[::-1] for r in rows]
            uv = lambda r, c: (us[len(us)-1-c], 1-self.eff(us[len(us)-1-c], ts[r]))
        patch(rows, m, closed, uv, soft)

    def border(self, us, ts, off=.0):
        """Down the left front edge, round the hem, and up the right."""
        return ([self.pt(us[0], t, off) for t in ts[:-1]]+[self.pt(u, 1, off) for u in us]
                + [self.pt(us[-1], t, off) for t in ts[-2::-1]])


def span(n, a=0., b=1.):
    return [a+(b-a)*i/n for i in range(n+1)]


def pleats(n, drift=.5, seed=0., sharp=.24):
    def f(a, t):
        x = n*(a+.13*np.sin(2*a+.6+seed)+.06*np.sin(5*a+2+seed))+drift*np.sin(a+seed)*t
        return (np.cos(x)+sharp*np.cos(2*x)+.25*np.cos(3*a+seed))/1.35
    return f


class Ink:
    """Marks on a cloth's picture, measured in metres along the cloth."""

    def __init__(self, cl, n=512):
        self.n, self.cl = n, cl
        r = (np.arange(n)+.5)/n
        self.U, v = np.meshgrid(r, r)
        self.T = 1-v
        self.A = cl.ang(self.U, self.T)
        self.width = self.w(self.T)
        self.X, self.Y = (self.U-.5)*self.width, np.interp(self.T, cl.t, cl.arc)
        self.D = np.interp(cl.cut(self.A), cl.t, cl.arc)-self.Y       # up from the hem
        self.m = np.zeros((n, n))
        self.px = cl.arc[-1]/n*1.1

    def w(self, t):
        cl = self.cl
        rx, zf, zb = [np.interp(t, cl.t, cl.tab[:, c]) for c in (1, 2, 3)]
        return (pi*(rx+(zf+zb)/2))*(1-cl.gap(t)/pi)

    def add(self, d, k=1.):
        """d: signed distance in metres, negative inside."""
        np.maximum(self.m, k*np.clip(.5-d/self.px, 0, 1), out=self.m)

    def xy(self, u, t):
        return (u-.5)*float(self.w(t)), float(np.interp(t, self.cl.t, self.cl.arc))

    def star(self, u, t, s, k=1.):
        x, y = self.xy(u, t)
        self.add((((np.abs(self.X-x)/s)**.62+(np.abs(self.Y-y)/s)**.62)-1)*s*.7, k)

    def dot(self, u, t, r, k=1.):
        x, y = self.xy(u, t)
        self.add(np.hypot(self.X-x, self.Y-y)-r, k)

    def ring(self, u, t, r, w, k=1.):
        x, y = self.xy(u, t)
        self.add(np.abs(np.hypot(self.X-x, self.Y-y)-r)-w, k)

    def line(self, p, q, w, k=1.):
        (x0, y0), (x1, y1) = self.xy(*p), self.xy(*q)
        dx, dy = x1-x0, y1-y0
        s = np.clip(((self.X-x0)*dx+(self.Y-y0)*dy)/(dx*dx+dy*dy+1e-9), 0, 1)
        self.add(np.hypot(self.X-x0-s*dx, self.Y-y0-s*dy)-w, k)

    def moon(self, u, t, r, k=1., side=1):
        x, y = self.xy(u, t)
        dx, dy = (self.X-x)*side, self.Y-y
        self.add(np.maximum(np.hypot(dx, dy)-r, .82*r-np.hypot(dx-.42*r, dy+.20*r)), k)

    def band(self, d, w, k=1.):
        self.add(np.abs(self.D-d)-w, k)

    def stitch(self, d, w, pitch=.03, k=1.):
        self.add(np.where((self.X/pitch) % 1 < .58, np.abs(self.D-d)-w, 1), k)


def ramp(q, stops):
    q = np.clip(q, 0, 1)[..., None]*(len(stops)-1)
    i = np.minimum(q.astype(int), len(stops)-2)
    c = np.stack([rgb(s) for s in stops])
    return c[i[..., 0]]+(c[i[..., 0]+1]-c[i[..., 0]])*(q-i)


GILT = ('9c5a1c', 'ffc04a', 'fff0a8')


def dye(name, ink, stops, inks=GILT, seed=1, rough=.84, base_metal=0., gilt=.45, emit=0., lift=0., bump=.55, both=True):
    """Cloth picture: dye pooled in the valleys of the real folds, thread laid over it."""
    cl, n = ink.cl, ink.n
    amp = np.interp(ink.T, cl.t, cl.tab[:, 4])
    f = cl.fold(ink.A, ink.T)*np.clip(amp/.018, 0, 1)
    grain = noise(n, 60, 3, seed)*.6+noise(n, 5, 4, seed+1)*.5
    q = .47+.24*f+.065*grain+lift*(ink.T-.5)
    k = ink.m[..., None]
    col = ramp(q, stops)
    thread = ramp(.55+.13*grain+.16*f, inks)
    maps = [image(name+'_albedo', col*(1-k)+thread*k),
            image(name+'_relief', normals(.35*noise(n, 60, 6, seed+2)+1.5*ink.m, .5), True),
            image(name+'_orm', np.stack((np.ones_like(q), rough-(rough-.42)*ink.m, base_metal+gilt*ink.m), -1), True)]
    glow = image(name+'_glow', thread*k) if emit else None
    return wire(name, maps[0], maps[1], bump, orm=maps[2], emit=emit, glow=glow, both=both)


# ---------------------------------------------------------------- display furniture

def stand(neck, bust='Linen', wood='Walnut', top=None, chest=.74, base=.205):
    """Turned tailor's stand: dished foot, baluster, padded bust and finial."""
    node('Stand')
    lathe([(0, base*.96), (.016, base), (.034, base*.95), (.05, base*.62), (.075, .052), (.13, .03)], mat(wood), 16)
    lathe([(.030, base*.80), (.045, base*.80), (.047, base*.70)], mat('Brass'), 16)
    lathe([(.12, .031), (.30, .023), (.325, .042), (.36, .042), (.385, .023), (chest+.02, .027)], mat(wood), 8)
    h = neck-chest
    lathe([(0, .10), (.02*h, .165), (.22*h, .172), (.42*h, .180), (.62*h, .212), (.80*h, .215), (.91*h, .150), (.96*h, .078),
           (1.06*h, .066)], mat(bust), 14, (0, chest, 0), 1, .68, True, (3, 2))
    if top:
        y = neck+.06*h
        lathe([(0, .078), (.014, .080), (.026, .058), (.036, .022), (top-y-.075, .020), (top-y-.066, .040), (top-y-.035, .046),
               (top-y-.010, .026), (top-y, 0)], mat(wood), 10, (0, y, 0))


def dummy_head(c, m, s=1.):
    lathe([(-.26*s, .058*s), (-.13*s, .054*s), (-.10*s, .078*s), (-.02*s, .108*s), (.06*s, .112*s), (.12*s, .085*s), (.155*s, .035*s), (.16*s, 0)],
          mat(m), 12, c, .95, 1.05, True, (2, 1))


def hood(c, w, h, rows, shell, lip, lining='Void', n=20, point=.05, lean=.28, soft=True, gather=.03, r=.010, sides=4, inner=-.17):
    """Cowl hood. rows: (z, width, height, lift) from the lip to the trailing tip."""
    c = V(c)

    def ring(z, sw, sh, dy, wob=1):
        out = []
        for i in range(n):
            a = tau*i/n
            ca = cos(a)
            k = 1+gather*wob*sin(4*a+z*22)*abs(sin(a))
            y = h*sh*ca+point*sh*max(0, ca)**5
            out.append(c+V((w*sw*k*sin(a)*(1-.13*ca), y+dy, z+lean*y*max(0, min(1, .4+z*4)))))
        return out
    first = ring(*rows[0], 0)
    patch([ring(inner, .72, .72, 0, 0), ring(-.02, .84, .86, 0, 0), first], mat(lining), True, None, True, -1, False)
    void = [p for p in ring(inner, .72, .72, 0, 0)]
    patch([void, [c+V((0, 0, inner))]], mat(lining), True, None, True)
    patch([first]+[ring(*k) for k in rows[1:-1]]+[[c+V((0, rows[-1][3], rows[-1][0]))]], mat(shell), True, None, soft, 1,
          False, size=(3, 2))
    tube(first, r, mat(lip), sides, True, start=(0, 0, 1), soft=soft)


# ---------------------------------------------------------------- 1  starlight mantle

def starlight():
    stand(1.33, top=1.55)
    gap = lambda t: .16+.46*np.asarray(t, float)**1.5
    keys = [(0, 1.30, .110, .100, .105, 0), (.07, 1.255, .20, .135, .145, 0), (.17, 1.17, .285, .165, .185, .004),
            (.30, 1.02, .325, .195, .235, .013), (.50, .77, .355, .230, .30, .024), (.75, .41, .410, .275, .40, .036),
            (.92, .16, .455, .315, .49, .043), (1, .045, .478, .335, .535, .047)]

    def sweep(p, a, t):
        back = max(0, -cos(a))
        return V((p.x, p.y-.022*back*t**3, p.z-.05*back*t**4))
    cl = Cloth(keys, pleats(12, .8), gap=gap, drape=sweep)
    ink = Ink(cl, 1024)
    rnd = np.random.default_rng(144)
    figures = [[(.10, .60), (.13, .52), (.17, .55), (.205, .47), (.24, .50)],
               [(.76, .47), (.80, .53), (.835, .48), (.87, .57), (.83, .64), (.80, .53)],
               [(.30, .62), (.335, .54), (.37, .60), (.36, .70), (.31, .72), (.30, .62)],
               [(.62, .72), (.645, .62), (.685, .57), (.70, .66), (.735, .70)],
               [(.13, .76), (.18, .71), (.215, .78), (.26, .74)]]
    for fig in figures:
        for p, q in zip(fig, fig[1:]):
            ink.line(p, q, .0022, .75)
        for i, p in enumerate(fig):
            ink.star(*p, .034 if i % 2 else .048)
    ink.moon(.5, .60, .135)
    for i in range(9):                                      # halo of stars round the moon
        a = tau*i/9+.35
        ink.star(.5+.115*sin(a), .60+.150*cos(a), .042 if i % 3 == 0 else .024)
    for i in range(130):
        ink.dot(rnd.random(), rnd.uniform(.24, .90), rnd.uniform(.0025, .0055), .85)
    ink.band(.030, .009)
    ink.band(.062, .0028)
    ink.band(.128, .0028)
    x = ink.X/.082
    ink.add((np.abs(x % 1-.5)*2*.082+np.abs(ink.D-.095)*2.7)-.055)
    m = dye('StarlightWool', ink, ('0a0f3c', '2038a0', '4d72e6'), seed=71, lift=-.06)
    node('Mantle')
    us, ts = span(72), [0, .07, .17, .30, .50, .75, 1]
    cl.skin(m, us, ts)
    sat = mat('VioletSatin')
    cl.skin(sat, span(12, 0, 1/6), ts, -.011, inside=True)
    cl.skin(sat, span(12, 5/6, 1), ts, -.011, inside=True)
    tube(cl.border(us, ts, .002), .0095, mat('Gold'), 3)
    # Two tiers of capelet, scalloped on the column grid.
    lobes = 11
    for name, keys, g0, per, tts, stops, seed in (
            ('CapeletDeep', [(0, 1.300, .125, .112, .118, 0), (.22, 1.245, .245, .168, .178, 0), (.46, 1.15, .345, .218, .235, .004),
                             (.75, 1.01, .395, .255, .285, .010), (1, .86, .425, .285, .325, .015)], .20, 5, [0, .22, .46, .72, 1],
             ('111a5c', '2c48b8', '5f86f0'), 81),
            ('CapeletHigh', [(0, 1.312, .128, .116, .121, 0), (.3, 1.262, .250, .176, .186, 0), (.62, 1.175, .355, .234, .250, .002),
                             (1, 1.03, .405, .275, .305, .006)], .24, 5, [0, .3, .62, 1],
             ('2a1a6e', '5136b4', '8a6cf0'), 85)):
        gg = lambda t, g0=g0: g0+.10*np.asarray(t, float)
        scal = lambda a, g=g0+.10: .84+.16*np.abs(np.sin(np.clip((a-g)/(tau-2*g), 0, 1)*pi*lobes))**.55
        cp = Cloth(keys, pleats(11, 0, 1.), scal, gg)
        k = Ink(cp)
        k.band(.020, .007)
        k.band(.036, .002)
        for i in range(lobes):
            k.star((i+.5)/lobes, .80, .036)
            k.dot((i+.5)/lobes, .66, .006)
            k.dot(i/lobes, .62, .006)
        fab = dye(name, k, stops, seed=seed)
        us = span(lobes*per)
        cp.skin(fab, us, tts)
        tube(cp.border(us, tts[-2:], .002), .0085, mat('Gold'), 3)
        for i in range(lobes):                              # a bead under every scallop
            if name == 'CapeletDeep':
                u = (i+.5)/lobes
                gem(cp.pt(u, 1, .004)-V((0, .012, 0)), cp.nrm(u, .97), .012, mat('Gold'), 1., 4)
    # Upstanding collar.
    col = Cloth([(0, 1.285, .128, .112, .120, 0), (.5, 1.335, .122, .108, .118, .002), (1, 1.392, .150, .135, .150, .005)],
                pleats(9), gap=lambda t: .42+.10*np.asarray(t, float))
    us = span(20)
    col.skin(mat('RoyalVelvet'), us, [0, .5, 1], .004, soft=True, inside=False)
    col.skin(sat, us, [0, .5, 1], -.004, inside=True)
    tube([col.pt(u, 1) for u in us], .008, mat('Gold'), 4)
    # Star brooches on the shoulders, strung to the crescent clasp.
    node('Clasp')
    gold = mat('Gold')
    c = V((0, 1.205, .222))
    crescent(c, (0, .25, 1), .066, gold, .30, up=(.35, 1, 0))
    gem(c+V((.008, .016, .012)), (0, .25, 1), .021, mat('GlowCyan'), .8)
    for s in (-1, 1):
        u = .5+s*.36
        a = cp.pt(u, .60, .010)
        nn = cp.nrm(u, .60)
        star(a, nn, .062, gold, 4, .36, .30)
        star(a+nn*.004, nn, .034, gold, 4, .5, .7, up=(1, 1, 0))
        gem(a+nn*.019, nn, .012, mat('GlowCyan'), .8)
        for sag, r in ((.035, .0045), (.075, .0035)):
            path = []
            for i in range(9):
                f = i/8
                p = a.lerp(c+V((s*.055, .01, 0)), f)
                p.y -= sag*4*f*(1-f)
                p.z = max(p.z, p.z+.030*sin(pi*f))
                path.append(p)
            tube(path, r, gold, 3)
            star(path[4]+V((0, 0, .004)), (s*.3, .2, 1), .017, gold, 4, .42, .4)


# ---------------------------------------------------------------- 2  fen herbalist poncho

def herbalist():
    stand(1.14, wood='Walnut', chest=.62)
    node('Stand')
    dummy_head((0, 1.245, -.015), 'Walnut', .86)
    node('Tunic')
    tn = Cloth([(0, .92, .24, .17, .18, 0), (.35, .68, .265, .20, .21, .008), (.75, .40, .315, .245, .26, .017), (1, .19, .345, .275, .29, .022)],
               pleats(10, .4, 2.))
    k = Ink(tn)
    k.band(.030, .010)
    k.band(.055, .003)
    k.stitch(.075, .0035, .034)
    for i in range(18):                                     # sprigs above the hem
        u = (i+.5)/18
        k.line((u, .84), (u, .74), .0028)
        for d in (.77, .81):
            for s in (-1, 1):
                k.line((u, d+.02), (u+s*.012, d-.012), .004)
    m = dye('HerbalistTunic', k, ('3e2417', '8a5a30', 'c98f4e'), ('8a4a14', 'f0aa3c', 'ffdf92'), 91, gilt=.05)
    us, ts = span(50), [0, .35, .75, 1]
    tn.skin(m, us, ts, closed=True)
    tube([tn.pt(u, 1) for u in us[:-1]], .009, mat('Ochre'), 3, True)

    node('Poncho')
    cut = lambda a: .755+.245*np.abs(np.cos(a))**1.7
    po = Cloth([(0, 1.170, .125, .115, .125, 0), (.16, 1.115, .235, .175, .185, 0), (.36, 1.00, .355, .230, .240, .005),
                (.68, .76, .470, .285, .300, .017), (1, .44, .560, .335, .355, .030)], pleats(11, .5, .7), cut)
    k = Ink(po, 1024)
    k.band(.026, .011)
    k.band(.095, .0035)
    k.stitch(.047, .0035, .032)
    k.stitch(.112, .003, .032)
    x = (k.X/.075) % 1-.5                                   # leaf braid between the rows
    k.add(np.maximum(np.abs(x)*.075*1.2+np.abs(k.D-.071)*1.9-.026, .002-np.abs(x)*.075))
    for u in (0., .5, 1.):                                  # a stitched fern, front and back
        for i in range(9):
            t = .50+.036*i
            r = .030*(1-abs(i-5)/7)
            k.line((u, t), (u, t+.036), .003)
            for s in (-1, 1):
                k.line((u, t+.02), (u+s*r, t-.018), .0042)
    m = dye('FenWool', k, ('17381f', '3f7a35', '86b750'), ('9c5514', 'eda136', 'ffe08c'), 95, .93, gilt=.05)
    us, ts = span(66), [0, .16, .36, .62, 1]
    po.skin(m, us, ts, closed=True)
    po.skin(mat('Pine'), us, [.72, 1], -.012, closed=False, inside=True)
    tube([po.pt(u, 1) for u in us[:-1]], .0095, mat('Ochre'), 3, True)
    # Cross-strap: a tilted hoop pressed onto the drape, over the left shoulder.
    pts, nn = [], []
    for i in range(36):
        a = tau*i/36
        u = a/tau
        t = po.at(u, .985+.135*sin(a))
        pts.append(po.pt(u, t, .013, False))
        q = po.nrm(u, t)
        nn.append(q)
    for _ in range(2):                                      # leather bridges the pleats
        pts = [(pts[i-1]+pts[i]*2+pts[(i+1) % 36])/4 for i in range(36)]
        nn = [(nn[i-1]+nn[i]*2+nn[(i+1) % 36]).normalized() for i in range(36)]
    pts = [p+q*.012 for p, q in zip(pts, nn)]
    node('Strap')
    strap(pts, nn, .046, .010, mat('Leather'), True, 8)
    i = 34
    p, q, d = pts[i]+nn[i]*.012, nn[i], (pts[(i+1) % 36]-pts[i-1]).normalized()
    s = d.cross(q)
    tube([p+d*a*.030+s*b*.036 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .0065, mat('Brass'), 4, True, soft=False)
    tube([p-s*.03, p+q*.006, p+s*.03], .004, mat('Brass'), 4)
    # Herb pouch on the right hip, sprigs and a corked vial.
    i = 28
    p, q = pts[i]+V((0, -.085, .035))+nn[i]*.040, (nn[i]+V((.25, -nn[i].y, .55))).normalized()
    r, up, q = basis(q)
    def pouch(prof, m):
        rows = [[p+r*sx*cos(a)*w+up*y+q*sin(a)*dp for a in (tau*j/10 for j in range(10))] for y, w, dp, sx in prof]
        patch(rows, mat(m), True, None, 'auto', 1, True, size=(2, 1))
    pouch([(-.085, .040, .022, 1), (-.072, .066, .036, 1), (-.02, .072, .040, 1), (.040, .060, .032, 1)], 'Leather')
    pouch([(-.022, .040, .043, 1), (.012, .068, .045, 1), (.040, .066, .038, 1), (.050, .050, .024, 1)], 'LeatherDark')
    gem(p-up*.006+q*.044, q, .012, mat('Brass'), .8)
    for j, (x, L, lean) in enumerate(((-.040, .10, -.5), (-.012, .13, -.1), (.018, .11, .25))):
        b = p+r*x+up*.045
        leaf(b, up+r*lean, q, L, .021, mat('LeafEnamel' if j % 2 else 'Moss'), 3)
    lathe([(0, .012), (.004, .017), (.045, .017), (.054, .009)], mat('GlowLeaf'), 6, p+r*.052+up*.028)
    lathe([(0, .011), (.018, .011)], mat('Ochre'), 6, p+r*.052+up*.080)

    node('Hood')
    # Dagged shoulder cowl, each point a leaf.
    pts_n = 11
    tri = lambda a: np.abs(((a/tau*pts_n) % 1)-.5)*2
    sh = Cloth([(0, 1.195, .120, .125, .120, 0), (.28, 1.165, .200, .180, .180, 0), (.62, 1.085, .315, .245, .250, .004), (1, .93, .400, .290, .305, .010)],
               pleats(11, 0, 3.), lambda a: 1-.27*tri(a)**.8)
    k = Ink(sh)
    k.band(.017, .006)
    k.stitch(.036, .003, .026)
    for i in range(pts_n):
        k.line(((i+.5)/pts_n, .48), ((i+.5)/pts_n, .90), .0028)
        for t in (.62, .74):
            for s in (-1, 1):
                k.line(((i+.5)/pts_n, t+.06), ((i+.5+s*.22)/pts_n, t-.03), .0026)
    m = dye('MossCowl', k, ('28481c', '5d9038', 'a9cc5c'), ('9c5514', 'eda136', 'ffe08c'), 99, .93, gilt=.05)
    us = span(pts_n*4)
    sh.skin(m, us, [0, .28, .62, 1], closed=True)
    tube([sh.pt(u, 1) for u in us[:-1]], .0075, mat('Ochre'), 3, True)
    hood((0, 1.255, 0), .150, .165,
         [(.150, 1.0, 1.0, 0), (.120, 1.13, 1.08, 0), (.03, 1.24, 1.14, .005), (-.06, 1.17, 1.08, .022), (-.13, .92, .88, .058),
          (-.19, .62, .60, .098), (-.245, .34, .34, .120), (-.31, 0, 0, .098)], 'Moss', 'Ochre', n=20, point=.050, r=.012)
    # Pinned leaf brooch.
    node('Brooch')
    c = V((0, 1.085, .262))
    f = V((0, .35, 1)).normalized()
    for ang, L in ((-2.2, .085), (2.2, .085), (pi, .105)):
        leaf(c, (sin(ang), cos(ang), -.35*cos(ang)), f, L, .030, mat('LeafEnamel'), 4, .10)
        d = V((sin(ang), cos(ang), -.35*cos(ang))).normalized()
        tube([c+f*.006, c+d*L*.5+f*.021, c+d*L*.97+f*.006], .0035, mat('Gold'), 3)
    gem(c+f*.010, f, .021, mat('GlowAmber'), .8, 7)


# ---------------------------------------------------------------- 3  oracle crimson robe

def oracle():
    stand(1.30, top=1.65, wood='WalnutDark')
    node('Robe')
    ts = [0, .10, .24, .42, .70, 1]
    prof = [(0, 1.285, .118, .100, .110, 0), (.10, 1.225, .205, .138, .148, 0), (.24, 1.09, .262, .172, .180, .003),
            (.42, .85, .235, .168, .178, .006), (.70, .46, .325, .235, .265, .024), (1, .035, .420, .315, .380, .036)]
    inner = [(t, y, rx-.022, zf-.018, zb-.02, a*.7) for t, y, rx, zf, zb, a in prof]
    un = Cloth(inner, pleats(12, .3, 1.5))
    k = Ink(un)
    k.band(.035, .010)
    k.band(.062, .003)
    for i in range(30):
        k.star(i/30, .885, .026)
    m = dye('OracleUnderrobe', k, ('2a1150', '6a36ac', 'a878ec'), seed=101)
    un.skin(m, [i/40 for i in range(-9, 10)], ts[1:])
    ro = Cloth(prof, pleats(12, .6), gap=lambda t: .20+.30*np.asarray(t, float)**1.6)
    k = Ink(ro, 1024)
    k.band(.034, .012)
    k.band(.064, .003)
    k.band(.150, .003)
    x = (k.X/.090) % 1-.5
    k.add(np.abs(np.hypot(x*.090, k.D-.107)-.026)-.0032)
    k.add(np.hypot(x*.090, k.D-.107)-.009)
    k.add(np.hypot((np.abs(x)-.5)*.090, k.D-.107)-.006)
    for t in np.arange(.50, .84, .068):                     # damask of small moons
        for i in range(17):
            u = (i+.5*(round(t*100) % 2))/17
            if abs(u-.5) > .13:
                k.moon(u, t, .017, .55)
    c = (.5, .60)                                           # oracle's eye over the back
    k.ring(*c, .118, .0045)
    k.ring(*c, .098, .002)
    k.moon(*c, .070)
    for i in range(12):
        a = tau*i/12
        w, L = float(k.w(.60)), float(ro.arc[-1])
        p = [(c[0]+r*sin(a)/w, c[1]+r*cos(a)/L) for r in (.130, .185 if i % 3 == 0 else .155)]
        k.line(*p, .0034)
    m = dye('OracleCrimson', k, ('4a0a22', 'a31c3c', 'e0506a'), seed=105)
    us = span(60)
    ro.skin(m, us, ts)
    tube(ro.border(us, ts, .002), .009, mat('Gold'), 3)
    # Bell sleeves, open mouths turned forward and down.
    node('Sleeves')
    for s in (-1, 1):
        path = [(.205, 1.165, .0), (.275, 1.085, .008), (.335, .975, .022), (.380, .865, .040), (.408, .760, .060)]
        size = [(.085, .085), (.092, .088), (.098, .084), (.128, .088), (.178, .098)]
        rows = []
        p, tan, _ = frames([V((s*x, y, z)) for x, y, z in path], False)
        for j, (q, t, (a, b)) in enumerate(zip(p, tan, size)):
            fz = (V((0, 0, 1))-t*t.z).normalized()
            fx = t.cross(fz)
            row = []
            for i in range(20):
                g = tau*i/20
                rip = 1+.055*(j/4)**1.5*cos(5*g+1)
                d = q+(fz*cos(g)*a+fx*sin(g)*b)*rip
                if j == 4:                                  # the cuff trails to a point at the back
                    d += t*(.075*max(0, -cos(g))**1.5)
                row.append(d)
            rows.append(row)
        patch(rows, mat('Wine'), True, None, True, 1, size=(3, 2))
        cuff = rows[-1]
        mid = sum(cuff, V())/20
        ins = [q+(mid-q)*.05 for q in cuff]
        up = [q+(p[3]-q)*.62+(q-p[4])*.18 for q in cuff]
        patch([ins, up, [p[2]]], mat('Amethyst'), True, None, True, -1)
        tube(cuff, .0095, mat('Gold'), 3, True)
        tube([a.lerp(b, .80)*1.0+(b-mid)*.02 for a, b in zip(rows[3], cuff)], .0045, mat('Gold'), 3, True)
    # Shoulder yoke.
    node('Yoke')
    yo = Cloth([(0, 1.300, .124, .110, .118, 0), (.28, 1.245, .220, .156, .166, 0), (.62, 1.150, .305, .205, .215, .002), (1, 1.000, .345, .235, .250, .008)],
               pleats(10, 0, 2.), lambda a: .86+.14*np.abs(np.cos(a))**1.5, lambda t: .05+.10*np.asarray(t, float))
    k = Ink(yo)
    k.band(.022, .008)
    k.band(.040, .002)
    for i in range(22):
        k.moon((i+.5)/22, .70, .015)
        k.dot(i/22, .70, .005)
    m = dye('OracleYoke', k, ('301258', '7a3fbe', 'b98cf4'), seed=109)
    us = span(44)
    yo.skin(m, us, [0, .28, .62, 1])
    tube(yo.border(us, [0, .5, 1], .002), .0085, mat('Gold'), 3)
    # High collar: low at the throat, tall behind.
    co = Cloth([(0, 1.275, .130, .118, .122, 0), (.4, 1.350, .122, .112, .122, 0), (1, 1.520, .180, .165, .172, .004)], pleats(8),
               lambda a: .52+.48*(.5-.5*np.cos(a))**.8, lambda t: .34+.16*np.asarray(t, float))
    us = span(22)
    co.skin(mat('Wine'), us, [0, .4, 1], .005)
    co.skin(mat('Amethyst'), us, [0, .4, 1], -.005, inside=True)
    tube(co.border(us, [0, .5, 1]), .0085, mat('Gold'), 4)
    # Waist sash.
    node('Stole')
    ring = []
    for i in range(24):
        t = ro.at(i/24, .865)
        a = tau*i/24
        y, rx, zf, zb, _ = ro.tab[int(t*400)]
        ring.append((sin(a)*(rx+.012), cos(a)*((zf if cos(a) > 0 else zb)+.012)))
    patch([[V((x*k_, y, z*k_)) for x, z in ring] for y, k_ in ((.905, 1.0), (.885, 1.05), (.845, 1.05), (.822, 1.0))],
          mat('Amethyst'), True, None, True, 1, size=(5, 1))
    for y in (.905, .822):
        tube([V((x*1.02, y, z*1.02)) for x, z in ring], .006, mat('Gold'), 3, True)
    # Gold-embroidered stole; both bands hang clear of the opening.
    flat = Cloth([(0, 1, .05, .05, .05, 0), (1, .1, .05, .05, .05, 0)])
    k = Ink(flat)
    k.X, k.Y = (k.U-.5)*.105, k.T*.86
    k.px = .0022
    k.add(.0445-np.abs(k.X))
    k.add(np.abs(np.abs(k.X)-.038)-.0012)
    for j in range(8):
        y = .075+j*.103
        dx, dy = k.X, k.Y-y
        if j % 2:
            k.add((((np.abs(dx)/.030)**.62+(np.abs(dy)/.042)**.62)-1)*.02)
        else:
            k.add(np.maximum(np.hypot(dx, dy)-.027, .022-np.hypot(dx-.010, dy+.004)))
            k.add(np.hypot(dx-.010, dy+.004)-.006)
        k.add(np.abs(np.abs(dy-.0515)-.004)-.0014)
    m = dye('StoleBrocade', k, ('e8d2a2', 'f4e3bd', 'fff6de'), ('8f4c12', 'e79a26', 'ffd873'), 113, .7)
    ys = [1.235, 1.13, 1.01, .885, .70, .50, .36]
    for s in (-1, 1):
        rows = []
        for j, y in enumerate(ys):
            cx = s*(.088+.030*max(0, (1.0-y)))
            row = []
            for e in (-1, 0, 1):
                x = cx+e*.050
                z = 0
                for body, lay in ((yo, .012), (ro, .020), (un, .012)):
                    if body is yo and y < 1.0:
                        continue
                    t = body.at(0 if body is un else .05, y)
                    _, rx, zf, _, amp = body.tab[int(min(t, 1)*400)]
                    z = max(z, zf*sqrt(max(0, 1-(x/rx)**2))+amp+lay)
                row.append(V((x, y, z+(.012 if .84 < y < .90 else 0))))
            rows.append(row)
        L = ys[0]-ys[-1]
        patch(rows, m, False, lambda r, c, L=L: (c/2, 1-(ys[0]-ys[r])/L), True)
        for e in (0, 2):
            tube([r[e] for r in rows], .0055, mat('Gold'), 3)
        a, b = rows[-1][0], rows[-1][2]
        tube([a, b], .009, mat('Gold'), 5)
        for i in range(5):
            q = a.lerp(b, (i+.5)/5)
            lathe([(-.075, .010), (-.055, .009), (-.012, .006), (0, .008)], mat('Gold'), 4, q, soft=True)
    # Jewelled crescent seal.
    node('Seal')
    f = V((0, .16, 1)).normalized()
    c = V((0, 1.085, .252))
    r, up, f = basis(f)
    def disc(R, d, n=20):
        return [c+f*d+(r*sin(tau*i/n)+up*cos(tau*i/n))*R for i in range(n)]
    patch([disc(.074, -.012), disc(.080, 0), disc(.074, .011), disc(.064, .012), disc(.060, .005)], mat('Gold'), True, None, 'auto', 1, False)
    patch([disc(.061, .005), [c+f*.007]], mat('AmethystDark'), True, None, True)
    crescent(c+f*.009, f, .046, mat('Gold'), .30, up=(.3, 1, 0))
    gem(c+f*.012+up*.012+r*.004, f, .020, mat('GlowViolet'), .9)
    for i in range(8):
        a = tau*(i+.5)/8
        d = r*sin(a)+up*cos(a)
        gem(c+d*.088, f, .012, mat('GlowViolet' if i % 2 else 'Gold'), .8, 4, up=d, tall=1.7)


# ---------------------------------------------------------------- 4  sector-zero circuit cloak

def circuits(k, seed, count, tmin=.12, floppy=None):
    """Orthogonal traces with chamfered corners and pads, laid on a 26 mm grid."""
    rnd = np.random.default_rng(seed)
    g = .026
    H = float(k.cl.arc[-1])
    segs, pads = [], []
    used = set()
    for _ in range(count):
        W = float(k.w(.6))
        x, y = round(rnd.uniform(-W/2, W/2)/g), round(rnd.uniform(tmin*H, H)/g)
        d = rnd.integers(4)
        path = [(x, y)]
        for _ in range(rnd.integers(3, 7)):
            step = ((0, 1), (1, 0), (0, -1), (-1, 0))[d]
            for _ in range(rnd.integers(1, 5)):
                q = (path[-1][0]+step[0], path[-1][1]+step[1])
                if q in used:
                    break
                used.add(q)
                path.append(q)
            d = (d+rnd.choice((-1, 1))) % 4
        if len(path) < 4:
            continue
        segs += [(p, q) for p, q in zip(path, path[1:])]
        pads += [path[0], path[-1]]
    clear = lambda x, y, m: floppy is not None and abs(x-floppy[0]) < floppy[2]+m and abs(y-floppy[1]) < floppy[2]+m
    for (x0, y0), (x1, y1) in segs:
        x0, y0, x1, y1 = [v*g for v in (x0, y0, x1, y1)]
        if clear(x0, y0, .02) or clear(x1, y1, .02):
            continue
        s = np.clip(((k.X-x0)*(x1-x0)+(k.Y-y0)*(y1-y0))/(g*g), 0, 1)
        k.add(np.hypot(k.X-x0-s*(x1-x0), k.Y-y0-s*(y1-y0))-.0026, .8)
    for i, (x, y) in enumerate(pads):
        x, y = x*g, y*g
        if not clear(x, y, .03):
            r = np.hypot(k.X-x, k.Y-y)
            k.add(np.abs(r-.009)-.0025 if i % 3 else r-.0085)


def hacker():
    stand(1.24, 'ObsidianDeep', 'WalnutDark', chest=.70)
    node('Stand')
    dummy_head((0, 1.325, -.02), 'ObsidianDeep', .9)
    saw = lambda n, p=0.: (lambda a, t: 4*np.abs(((n*a/tau+p) % 1)-.5)-1)
    # Hem: long on the wearer's left, short on the right, bitten by square notches.
    notch = [(.075, .125, .10), (.205, .240, .06), (.335, .395, .13), (.465, .490, .07), (.575, .650, .11), (.735, .765, .16), (.845, .905, .08)]
    e = .0012

    def cut(a):
        u = np.asarray(a, float)/tau
        c = .905+.095*np.sin(a)
        for p, q, d in notch:
            c = c-d*((u > p) & (u < q))
        return c
    cl = Cloth([(0, 1.235, .115, .105, .110, 0), (.10, 1.185, .235, .155, .165, 0), (.24, 1.06, .335, .205, .220, .008), (.55, .62, .405, .265, .320, .022),
                (1, .03, .470, .345, .430, .034)], saw(12), cut, lambda t: .14+.34*np.asarray(t, float), smooth=False)
    k = Ink(cl, 1024)
    w5, H = float(k.w(.55)), float(cl.arc[-1])
    fx, fy, R = 0., .56*H, .105                              # the floppy sigil, square in the back
    circuits(k, 1440, 150, .22, (fx, fy, R))
    dx, dy = k.X-fx, k.Y-fy
    sq = lambda x, y, a, b: np.maximum(np.abs(dx-x)-a, np.abs(dy-y)-b)
    body = np.maximum(sq(0, 0, R, R), (dx-dy)/sqrt(2)-R*1.18)
    k.add(np.abs(body+.004)-.0045)
    k.add(np.abs(sq(-.008, -.068, .052, .032))-.003)
    k.add(sq(.018, -.068, .010, .020))
    k.add(np.abs(sq(0, .045, .072, .048))-.003)
    for i, w in enumerate((.050, .034, .044)):
        k.add(sq(-.050+w, .020+i*.024, w, .0035))
    k.band(.022, .003, .9)
    # Rune ticks marching above the hem: the bits of "1.44".
    bits = ''.join(f'{ord(c):08b}' for c in '1.44')
    cell = ((k.X/.030).astype(int)) % len(bits)
    on = np.array([b == '1' for b in bits])[cell]
    x = np.abs((k.X/.030) % 1-.5)*.030
    k.add(np.where(on, np.maximum(x-.0035, np.abs(k.D-.055)-.016), np.maximum(x-.0035, np.abs(k.D-.055)-.004)))
    cy = ('0d86b0', '2ddcff', 'c8fbff')
    m = dye('SectorZeroWeave', k, ('0c0a18', '1f1b36', '3d3763'), cy, 121, .50, .10, 0, 2.0, bump=.4)
    edges = {0., 1.}
    for p, q, _ in notch:
        for v in (p, q):
            a = v*tau                                        # u here is the hem's own angle
            g = float(cl.gap(1.))
            for s in (-1, 1):
                edges.add(((v+s*e)*tau-g)/(tau-2*g))
    base = [i/48 for i in range(49) if all(abs(i/48-x) > .008 for x in edges)]
    us = sorted(edges | set(base))
    # The notch depth is read at the hem, so the whole column shares one cut.
    g1 = float(cl.gap(1.))
    cl.eff = lambda u, t: t*float(cut(g1+(tau-2*g1)*u))
    ts = [0, .10, .24, .55, 1]
    node('Cloak')
    cl.skin(m, us, ts, soft=False)
    lin_us = lambda a, b: [u for u in us if a <= u <= b]
    lk = Ink(cl)
    circuits(lk, 77, 90, .1)
    lm = dye('SectorZeroLining', lk, ('0a1c2c', '10344a', '1b5a74'), cy, 125, .6, 0, 0, 1.6, bump=.4)
    cl.skin(lm, lin_us(0, .2), ts, -.012, inside=True, soft=False)
    cl.skin(lm, lin_us(.8, 1), ts, -.012, inside=True, soft=False)
    glow = mat('GlowCyan')
    tube(cl.border(us, ts, .003), .0065, glow, 3, soft=False)
    # Faceted shoulder mantle with pointed skirts.
    node('Shoulders')
    tri = lambda a: np.abs(((a/tau*8) % 1)-.5)*2             # 0 at mid-panel, 1 on the seams
    sm = Cloth([(0, 1.265, .125, .118, .120, 0), (.30, 1.215, .265, .185, .195, 0), (.62, 1.110, .395, .250, .265, 0), (1, .90, .455, .300, .325, 0)],
               None, lambda a: 1-.30*tri(a), lambda t: .02+.12*np.asarray(t, float), smooth=False)
    us2 = span(32)
    k = Ink(sm)
    circuits(k, 9, 34, .2)
    k.band(.026, .003)
    m2 = dye('SectorZeroMantle', k, ('121021', '2a2548', '514a80'), cy, 129, .40, .18, 0, 2.0, bump=.4)
    tt = [0, .30, .62, 1]
    sm.skin(m2, us2, tt, soft=False)
    sm.skin(mat('ObsidianDeep'), us2, [.62, 1], -.008, inside=True, soft=False)
    tube(sm.border(us2, tt[-3:], .003), .0070, glow, 3, soft=False)
    # Hood with an angular brow, piped round the opening.
    node('Hood')
    rows = [(.165, 1.0, 1.0, 0), (.120, 1.17, 1.10, 0), (.0, 1.27, 1.17, .008), (-.11, 1.10, 1.02, .035), (-.19, .66, .66, .085), (-.255, 0, 0, .10)]
    hood((0, 1.335, 0), .150, .170, rows, 'Obsidian', 'GlowCyan', n=12, point=.060, lean=.34, soft=False, gather=0, r=.008)
    c = V((0, 1.335, 0))
    def crest(z, sh, dy, a):
        ca = cos(a)
        i = [r_[0] for r_ in rows].index(z)
        sw = rows[i][1]
        y = .170*sh*ca+.060*sh*max(0, ca)**5
        return c+V((.150*sw*sin(a)*(1-.13*ca), y+dy, z+.34*y*max(0, min(1, .4+z*4))))
    for a in (tau/12, -tau/12):                              # two traces run back over the crown
        path = [crest(z, sh, dy, a) for z, _, sh, dy in rows[1:5]]
        path = [p+(p-c).normalized()*.004 for p in path]
        tube(path, .0045, glow, 3, soft=False)
        gem(path[-1], path[-1]-c, .013, glow, .8, 4)
    # Brass shoulder clasps: hexagonal chips with pins.
    node('Clasps')
    br = mat('Brass')
    for s in (-1, 1):
        u = .5+s*.30
        p, nn = sm.pt(u, .60, .004, False), sm.nrm(u, .56)
        r, up, nn = basis(nn)
        def hexa(R, d):
            return [p+nn*d+(r*sin(tau*i/6)+up*cos(tau*i/6))*R for i in range(6)]
        patch([hexa(.066, -.01), hexa(.066, .010), hexa(.056, .019), hexa(.040, .019), hexa(.036, .012)], br, True, None, False, 1, True)
        gem(p+nn*.012, nn, .028, glow, .6)
        for i in range(6):
            a = tau*(i+.5)/6
            d = r*sin(a)+up*cos(a)
            tube([p+d*.052+nn*.004, p+d*.082+nn*.004, p+d*.090-nn*.012], .0055, br, 4, soft=False)
    q = V((0, 1.150, .262))                                  # throat bar
    for s in (-1, 1):
        box(q+V((s*.050, -.022, 0)), (.056, .044, .020), br, .006)
        gem(q+V((s*.050, 0, .010)), (0, 0, 1), .011, glow, .7, 4)
    for y in (-.010, .010):
        tube([q+V((-.03, y, .004)), q+V((.03, y, .004))], .0045, br, 4, soft=False)


# ---------------------------------------------------------------- 5  hats, beret and cowl

def headblock(x, y0, y1, R=.13, wood='Walnut'):
    lathe([(0, R*1.15), (.014, R*1.2), (.034, R*1.12), (.044, R*.72), (.055, R*.45), (y0-.02, R*.40), (y0, R*.62)], mat(wood), 14, (x, 0, 0))
    lathe([(.030, R*1.0), (.042, R*1.0), (.045, R*.88)], mat('Brass'), 14, (x, 0, 0))


def feather(base, tip, bend, W, m, n):
    base, tip, bend, n = V(base), V(tip), V(bend), V(n).normalized()
    pts = [base.lerp(tip, i/7)+bend*4*(i/7)*(1-i/7) for i in range(8)]
    rows = []
    for i, p in enumerate(pts):
        d = (pts[min(7, i+1)]-pts[max(0, i-1)]).normalized()
        s = d.cross(n).normalized()
        w = W*(0, .25, .75, 1, .97, .85, .55, 0)[i]
        k = .012 if i in (3, 5) else 0                       # split vanes
        rows.append([p-s*w-d*(.35*w-k), p+n*.003, p+s*w-d*(.35*w)] if w else [p-s*.001, p, p+s*.001])
    patch(rows, mat(m), False, lambda r, c: (c/2, r/7), True)
    tube(pts[:7], [.0045, .004, .0036, .003, .0026, .002, .0012], mat('Linen'), 3)


def hats():
    xs = (-.545, .035, .575)
    # (a) crooked star hat
    x = xs[0]
    node('Blocks')
    headblock(x, .12, .3)
    lathe([(.10, .085), (.13, .128), (.22, .138), (.31, .118), (.345, .06), (.35, 0)], mat('Linen'), 12, (x, 0, 0), soft=True)
    node('Hat_CrookedStar')
    n = 28
    brim_y = .225
    spine = [(0, .0, 0, .150), (0, .055, 0, .146), (.004, .15, -.004, .124), (.022, .25, -.012, .103), (.005, .345, -.020, .082),
             (-.045, .435, -.018, .066), (-.020, .525, -.012, .049), (.052, .598, -.004, .036), (.128, .622, .004, .024), (.176, .580, .010, .013), (.188, .535, .012, .0)]
    p, tan, us_ = frames([V((x+a, brim_y+b, c)) for a, b, c, _ in spine], False, (0, 0, 1))
    k = Ink(Cloth([(0, .9, .15, .15, .15, 0), (1, 0, .30, .30, .30, 0)], pleats(9)))
    U, T = k.U, k.T                                         # T: 0 tip .. .72 band .. 1 brim edge
    k.X, k.Y, k.px = (U-.5)*.95, T*.95, .0024
    rnd = np.random.default_rng(5)
    def put(u, t, s):
        dx = (U-u+.5) % 1-.5
        k.add((((np.abs(dx)*.95/s)**.62+(np.abs(T-t)*.95/s)**.62)-1)*s*.7)
        k.add(np.where((np.arctan2(T-t, dx)*4/pi) % 1 < .6, np.abs(np.hypot(dx, T-t)*.95-s*.72)-.0014, 1), .8)
    for u, t, s in ((.02, .52, .075), (.27, .60, .050), (.50, .50, .070), (.74, .58, .055), (.13, .36, .045), (.40, .33, .040), (.64, .36, .050),
                    (.88, .30, .036), (.10, .86, .040), (.30, .88, .034), (.52, .86, .042), (.71, .88, .034), (.90, .86, .040)):
        put(u, t, s)
    k.add(np.abs(T-.965)-.006)
    k.add(np.where((U*64) % 1 < .55, np.abs(T-.935)-.003, 1))
    m = dye('StarHatFelt', k, ('1f1450', '5a3bb8', '9a7cf4'), seed=131)
    rows = [[p[-1]]]
    for i in range(len(p)-2, -1, -1):
        w = tan[i].cross(us_[i])
        cr = 1+.05*(i in (3, 5))
        rows.append([p[i]+(us_[i]*cos(tau*j/n)+w*sin(tau*j/n))*spine[i][3]*cr*(1+.035*sin(3*tau*j/n+i*1.7)) for j in range(n)])
    def brim(r, drop):
        out = []
        for j in range(n):
            a = tau*j/n
            wav = .030*sin(2*a+.5)+.018*sin(3*a+2)
            f = (r-.15)/.165
            out.append(V((x+sin(a)*r*(1+.04*sin(2*a)*f), brim_y-drop+wav*f*f*1.6, cos(a)*r*.97)))
        return out
    top = [brim(.215, .008), brim(.312, .040)]
    vs = [0, .10, .17, .25, .33, .42, .51, .60, .67, .72, .80, 1.]
    patch(rows+top, m, True, lambda r, c: (c/n, 1-vs[min(r, len(vs)-1)]), True, 1)
    patch([top[1], brim(.215, .020), brim(.140, .012)], mat('VioletSatin'), True, None, True)
    tube(top[1], .0085, mat('Gold'), 4, True)
    band = [[V((x+sin(tau*j/n)*r, brim_y+y, cos(tau*j/n)*r)) for j in range(n)] for y, r in ((.006, .158), (.014, .163), (.046, .159), (.054, .150))]
    patch(band, mat('Leather'), True, None, True, 1, size=(5, 1))
    for r_ in (band[1], band[2]):
        tube(r_, .0045, mat('Gold'), 3, True)
    c = V((x, brim_y+.030, .166))
    tube([c+V((a*.030, b*.030, 0)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .006, mat('Gold'), 4, True, soft=False)
    star(c+V((0, 0, .003)), (0, 0, 1), .022, mat('GlowAmber'), 4, .4, .5)
    tube([p[-1], p[-1]-V((-.004, .05, 0))], .003, mat('Gold'), 3)
    star(p[-1]-V((-.004, .082, 0)), (0, 0, 1), .040, mat('Gold'), 5, .45, .3)

    # (b) scholar's beret and monocle-visor
    x = xs[1]
    node('Blocks')
    headblock(x, .13, .3, .125)
    hc = V((x, .345, 0))
    dummy_head(hc, 'Linen', 1.)
    node('Beret_Scholar')
    tilt = Matrix.Translation(hc+V((0, .055, -.004))) @ Matrix.Rotation(radians(13), 4, 'Z') @ Matrix.Rotation(radians(-9), 4, 'X')
    CUR['xf'] = tilt
    n = 30
    k = Ink(Cloth([(0, .3, .2, .2, .2, .02), (1, 0, .2, .2, .2, .02)], pleats(15, 0)))
    k.X, k.Y, k.px = (k.U-.5)*1.2, k.T*.4, .002
    k.add(np.abs(k.T-.42)-.010)
    k.add(np.abs(k.T-.455)-.003)
    for i in range(15):
        dx = (k.U-(i+.5)/15+.5) % 1-.5
        k.add((((np.abs(dx)*1.2/.026)**.62+(np.abs(k.T-.32)*.4/.030)**.62)-1)*.02)
    m = dye('BeretVelvet', k, ('3c0a26', '962048', 'e2577e'), seed=135, rough=.72)
    rows = [[V((-.012, .125, 0))]]
    for y, r, rip, ox in ((.123, .055, .0, -.012), (.112, .130, .01, -.016), (.086, .196, .02, -.018), (.052, .218, .03, -.018), (.020, .192, .045, -.012), (.004, .140, .03, 0), (-.004, .121, 0, 0)):
        rows.append([V((ox+sin(tau*j/n)*r*(1+rip*cos(15*tau*j/n)), y+.012*sin(tau*j/n+2.4)*(r/.2), cos(tau*j/n)*r*(1+rip*cos(15*tau*j/n)))) for j in range(n)])
    vs = [0, .10, .25, .42, .56, .72, .90, 1]
    patch(rows, m, True, lambda r, c: (c/n, 1-vs[r]), True, 1)
    ring = lambda r, y, q=24: [V((sin(tau*j/q)*r, y, cos(tau*j/q)*r)) for j in range(q)]
    patch([ring(.122, .008), ring(.129, .002), ring(.129, -.022), ring(.120, -.028)], mat('Gold'), True, None, True, 1, size=(6, 1))
    tube([(-.012, .122, 0), (-.010, .140, .002), (.004, .152, .004)], [.012, .009, .006], mat('Gold'), 5)
    b = V((-.092, .038, .186))                               # book-moon pin and quill
    bn = V((-.42, .25, .87))
    crescent(b, bn, .036, mat('Gold'), .35, up=(.5, 1, 0), seg=10)
    gem(b+bn*.008, bn, .013, mat('GlowViolet'), .9)
    feather(b-V((.004, .010, .004)), b+V((-.115, .175, -.10)), V((-.045, .010, .02)), .026, 'PlumeTeal', (-.5, 0, .85))
    CUR['xf'] = Matrix()
    node('Visor_Monocle')
    br = mat('Brass')
    eye = hc+V((.045, -.002, .134))
    a_ = lambda a, r=.119: hc+V((sin(a)*r*.95, .012, cos(a)*r*1.05))
    strap([a_(tau*i/20) for i in range(20)], [V((sin(tau*i/20), 0, cos(tau*i/20))) for i in range(20)], .020, .005, mat('Leather'), True, 6)
    def lens(c, R, n_, tone):
        r, up, n_ = basis(n_)
        cir = lambda k_, d, q=16: [c+n_*d+(r*sin(tau*i/q)+up*cos(tau*i/q))*k_ for i in range(q)]
        patch([cir(R, -.010), cir(R*1.10, -.004), cir(R*1.10, .010), cir(R*.92, .015), cir(R*.86, .004)], br, True, None, 'auto', 1)
        patch([[c+n_*.012], cir(R*.90, .003)], mat(tone), True, None, True, 1)
        for i in range(4):
            a = tau*(i+.5)/4
            gem(c+(r*sin(a)+up*cos(a))*R*1.10+n_*.006, n_, .0065, mat('Gold'), .8, 4)
    lens(eye, .046, (.12, 0, 1), 'Lens')
    lens(eye+V((-.093, .010, -.006)), .027, (-.25, 0, 1), 'GlowAmber')
    tube([eye+V((-.047, .006, .004)), eye+V((-.056, .016, .010)), eye+V((-.066, .010, .002))], .0045, br, 4)
    tube([eye+V((.045, .012, 0)), eye+V((.070, .020, -.040)), a_(1.35, .126)], .0055, br, 4)
    lathe([(-.013, .012), (.013, .012)], mat('Gold'), 6, a_(1.35, .126))
    tube([a_(1.35, .130), a_(1.40, .165)-V((0, .075, 0)), a_(1.3, .165)-V((0, .150, 0)), a_(1.05, .150)-V((0, .172, 0))], .003, mat('Gold'), 3)
    gem(a_(1.05, .150)-V((0, .182, 0)), (0, 0, 1), .012, mat('GlowViolet'), 1., 4)

    # (c) feathered ranger-mage cowl
    x = xs[2]
    node('Blocks')
    headblock(x, .10, .3, .125)
    dummy_head((x, .435, -.010), 'Walnut', .92)
    lathe([(.09, .07), (.12, .125), (.17, .118), (.21, .058)], mat('Walnut'), 12, (x, 0, 0))
    node('Hood_Ranger')
    CUR['xf'] = Matrix.Translation((x, 0, 0))
    pts_n = 9
    tri = lambda a: np.abs(((a/tau*pts_n) % 1)-.5)*2
    sh = Cloth([(0, .385, .112, .120, .115, 0), (.3, .345, .170, .165, .165, .002), (.65, .250, .245, .210, .220, .008), (1, .075, .290, .250, .265, .014)],
               pleats(9, 0, 1.), lambda a: 1-.30*tri(a)**.8)
    k = Ink(sh)
    k.band(.016, .006)
    k.stitch(.034, .003, .026)
    for i in range(pts_n):
        k.star((i+.5)/pts_n, .72, .032)
        k.line(((i+.5)/pts_n, .56), ((i+.5)/pts_n, .40), .0024)
        k.dot((i+.5)/pts_n, .37, .006)
    m = dye('RangerCowl', k, ('0c3138', '1d6f70', '55b8a6'), seed=139, rough=.9)
    us = span(36)
    sh.skin(m, us, [0, .3, .65, 1], closed=True)
    tube([sh.pt(u, 1) for u in us[:-1]], .007, mat('Leather'), 3, True)
    hood((0, .455, 0), .142, .158, [(.135, 1.0, 1.0, 0), (.105, 1.12, 1.08, 0), (.02, 1.22, 1.13, .005), (-.07, 1.12, 1.04, .025), (-.14, .84, .80, .062),
         (-.20, .48, .46, .095), (-.265, 0, 0, .085)], 'Teal', 'Leather', n=18, point=.055, r=.011)
    b = V((.176, .505, .045))
    bn = V((.86, .12, .50)).normalized()
    for (dx, dy, dz), bend, w, tone in (((.085, .300, -.20), (.040, .0, -.02), .034, 'Plume'), ((.10, .235, -.27), (.045, .0, .0), .032, 'PlumeTeal'),
                                        ((.090, .150, -.31), (.045, -.005, .01), .029, 'Plume')):
        feather(b, b+V((dx, dy, dz)), bend, w, tone, (.90, -.05, .45))
    star(b+bn*.012, bn, .040, mat('Gold'), 4, .5, .3)
    gem(b+bn*.020, bn, .016, mat('GlowLeaf'), .9)
    leaf(b, (.1, -1, .25), bn, .075, .020, mat('LeafEnamel'), 3)
    leaf(b, (-.55, -.8, .75), bn, .060, .017, mat('LeafEnamel'), 3)
    CUR['xf'] = Matrix()


# ---------------------------------------------------------------- 6  boots, pauldrons, scarf

def rune_sole():
    n = 256
    v, u = (np.indices((n, n))+.5)/n
    m = np.zeros((n, n))
    def seg(x0, y0, x1, y1, w=.018):
        s = np.clip(((u-x0)*(x1-x0)+(v-y0)*(y1-y0))/((x1-x0)**2+(y1-y0)**2+1e-9), 0, 1)
        np.maximum(m, np.clip(.5+(w-np.hypot(u-x0-s*(x1-x0), v-y0-s*(y1-y0)))*n*.6, 0, 1), out=m)
    glyphs = [((0, 0, 0, 1), (0, 1, .6, .6), (.6, .6, 0, .35)), ((0, 0, .3, 1), (.3, 1, .6, 0), (.15, .5, .45, .5)), ((.3, 0, .3, 1), (0, .7, .3, 1), (.6, .7, .3, 1)),
              ((0, 0, .6, 1), (0, 1, .6, 0)), ((0, 0, 0, 1), (0, .5, .6, 1), (0, .5, .6, 0))]
    for i, g in enumerate(glyphs):                           # a column of runes down the tread
        for a, b, c, d in g:
            seg(.40+a*.33, .08+i*.18+b*.12, .40+c*.33, .08+i*.18+d*.12)
    np.maximum(m, np.clip(.5+(.012-np.abs(np.hypot((u-.5)*1.0, (v-.5)*.9)-.40))*n*.6, 0, 1)*0, out=m)
    base = np.repeat((.17+.03*noise(n, 26, 26, 61))[..., None], 3, 2)*np.array([1.25, .85, .95])
    k = m[..., None]
    cy = rgb('5cecff')
    return wire('RuneSole', image('RuneSole_albedo', base*(1-k)+cy*k), None, 0, rough=.6, emit=2.6, glow=image('RuneSole_glow', cy*k))


def boot(xf, side):
    CUR['xf'] = xf
    lea, dark, gold = mat('Leather'), mat('LeatherDark'), mat('Gold')
    # Each ring: front/top point, back/bottom point, half width (z, y).
    prof = [((.082, .500), (-.100, .520), .087), ((.066, .410), (-.084, .415), .074), ((.056, .310), (-.074, .305), .065), ((.060, .225), (-.074, .200), .061),
            ((.080, .175), (-.086, .105), .061), ((.105, .152), (-.080, .046), .063), ((.135, .138), (-.010, .034), .065), ((.175, .126), (.085, .034), .069),
            ((.222, .116), (.170, .034), .069), ((.268, .112), (.240, .036), .059), ((.306, .128), (.310, .050), .044), ((.322, .160), (.352, .092), .032),
            ((.316, .194), (.366, .160), .023), ((.292, .210), (.342, .216), .016), ((.272, .204), (.290, .238), .011), ((.262, .190), (.256, .206), .005)]
    rows, n = [], 14
    for (z0, y0), (z1, y1), w in prof:
        F, B = V((0, y0, z0)), V((0, y1, z1))
        c, h = (F+B)/2, (F-B)/2
        rows.append([c+h*cos(tau*i/n)+V((w*sin(tau*i/n), 0, 0)) for i in range(n)])
    patch(rows, lea, True, None, True, 1, True, size=(3, 4))
    # Turned-down velvet cuff.
    def ringat(f, k):
        i = int(f)
        return [(a.lerp(b, f-i)-m_)*k+m_ for a, b, m_ in ((a, b, sum(rows[i], V())/n) for a, b in zip(rows[i], rows[min(i+1, len(rows)-1)]))]
    cuff = [ringat(0, .90), ringat(0, 1.05), ringat(.15, 1.20), [p-V((0, .018*(j % 2), 0)) for j, p in enumerate(ringat(1.0, 1.33))]]
    patch(cuff, mat('EnamelVelvet'), True, None, True, 1, size=(3, 1))
    patch([ringat(0, .90), ringat(.6, .80)], mat('Void'), True, None, True, -1)
    patch([ringat(.6, .80), [sum(rows[1], V())/n]], mat('Void'), True, None, True)
    tube(cuff[-1], .006, gold, 3, True)
    # Straps and buckles.
    for f, k in ((2.25, 1.10), (3.75, 1.09)):
        r = ringat(f, k)
        c = sum(r, V())/n
        strap(r, [(p-c).normalized() for p in r], .030, .007, dark, True, 5)
        i = 2 if side > 0 else n-2
        q = r[i]+(r[i]-c).normalized()*.010
        nn = (r[i]-c).normalized()
        t = (r[i+1 if i+1 < n else 0]-r[i-1]).normalized()
        s = t.cross(nn).normalized()
        tube([q+t*a*.017+s*b*.023 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .0045, gold, 4, True, soft=False)
        tube([q-t*.017, q+nn*.005, q+t*.018], .003, gold, 3)
    # Sole: welt, rune band, tread; separate heel.
    out = [(0, -.096), (.036, -.086), (.056, -.055), (.060, -.010), (.058, .040), (.066, .100), (.074, .160), (.070, .215), (.052, .262), (.024, .296), (0, .306)]
    loop = [V((x, 0, z)) for x, z in out]+[V((-x, 0, z)) for x, z in out[-2:0:-1]]
    def sole(y, k):
        return [V((p.x*k, y+max(0, p.z-.24)*.35, .105+(p.z-.105)*(1+(k-1)*.45))) for p in loop]
    patch([sole(.026, 1.09), sole(.038, 1.10), sole(.046, 1.0)], dark, True, None, 'auto', 1, size=(8, 1))
    patch([sole(.026, 1.02), sole(.014, 1.02)], mat('GlowCyan'), True, None, 'auto', 1)
    patch([sole(.014, 1.05), sole(.004, 1.05)], dark, True, None, 'auto', 1, size=(8, 1))
    low = sole(.004, 1.05)
    m = len(low)
    half = m//2
    patch([[low[i], low[(m-i) % m]] for i in range(half+1)], rune_mat, False,
          lambda r, c: (.5+(low[r].x if c == 0 else -low[r].x)/.16, (low[r].z+.10)/.42), 'auto')
    CUR['xf'] = Matrix()


def gear():
    global rune_mat
    if 'EnamelVelvet' not in PAINT:
        PAINT['EnamelVelvet'] = ('7a3cc0', 'velvet', .75, 0, 0)
    rune_mat = rune_sole()
    node('Display')
    wal, dark = mat('Walnut'), mat('WalnutDark')
    box((0, 0, .02), (1.06, .085, .50), dark, .012)
    box((0, .085, -.055), (.50, .055, .30), wal, .010)
    tube([(-.53, .043, .272), (.53, .043, .272)], .007, mat('Brass'), 4)
    # Wedge that tips the right boot back to show its sole.
    a = [(.045, .140, .100), (.045, .140, -.06), (.045, .222, .100)]
    a = [(.055, .140, .060), (.055, .140, -.085), (.055, .195, .055)]
    patch([[V(q) for q in a], [V((.175, q[1], q[2])) for q in a]], dark, True, None, False, 1, True)
    for s in (-1, 1):
        lathe([(0, .090), (.015, .095), (.030, .060), (.050, .030), (.20, .022), (.215, .036), (.24, .036), (.255, .022), (.42, .026), (.46, .080)], wal, 12, (s*.425, .085, -.03))
    node('Boots')
    boot(Matrix.Translation((-.112, .140, -.075)) @ Matrix.Rotation(radians(-9), 4, 'Y'), -1)
    boot(Matrix.Translation((.115, .150, -.115)) @ Matrix.Rotation(radians(8), 4, 'Y') @ Matrix.Rotation(radians(-24), 4, 'X'), 1)

    node('Pauldrons')
    br, en, gold = mat('Brass'), mat('EnamelViolet'), mat('Gold')
    for s in (-1, 1):
        xf = Matrix.Translation((s*.425, .575, -.03)) @ Matrix.Rotation(radians(-20*s), 4, 'Z')
        R = V((.170, .165, .165))

        def P(th, ph, k=1.):                                 # ph 0 faces outward, +90 to the front
            th, ph = radians(th), radians(ph)
            return V((s*R.x*sin(th)*cos(ph), R.y*cos(th), R.z*sin(th)*sin(ph)))*k
        CUR['xf'] = xf
        n = 26
        ring = lambda th, k: [P(th, 360*i/n, k) for i in range(n)]
        patch([[P(0, 0, 1.0)]]+[ring(th, 1.0) for th in (18, 38, 58, 74)], en, True, None, True, 1, size=(4, 2))
        tube(ring(74, 1.005), .010, gold, 4, True)
        patch([ring(74, .97), ring(40, .93), [P(0, 0, .92)]], mat('Leather'), True, None, True, -1)
        # Three overlapping lames down the arm, each flared at its lip.
        for j, (a0, a1, k0, k1, sp) in enumerate(((66, 90, 1.035, 1.13, 92), (84, 107, 1.06, 1.17, 80), (101, 124, 1.09, 1.21, 66))):
            phs = [-sp+2*sp*i/12 for i in range(13)]
            grid = [[P(a0+(a1-a0)*f+(10*f*cos(radians(p)) if f else 0)-4, p, k0+(k1-k0)*f**1.6) for p in phs] for f in (0, .5, 1)]
            back = [[q*.965 for q in r] for r in (grid[2], grid[0])]
            patch(grid, br, False, None, True, 0) if s > 0 else patch([r[::-1] for r in grid], br, False, None, True, 0)
            back = back if s > 0 else [r[::-1] for r in back]
            patch(back, br, False, None, True, 0)
            tube(grid[2], .0075, gold, 4)
            for p in (-sp*.72, sp*.72):
                q = P((a0+a1)/2, p, (k0+k1)/2*1.01)
                gem(q, q, .010, gold, .8, 5)
        # Filigree: scrolls mirrored fore and aft of a central cabochon.
        for side in (-1, 1):
            for base, th0, size, turn in ((38, 46, 1., 1), (118, 46, .9, -1)):
                pts = []
                for i in range(15):
                    f = i/14
                    a = turn*(f*tau*1.25)
                    r_ = 15*size*(1-.80*f)
                    pts.append(P(th0-r_*cos(a)*1.0, side*(base+r_*1.55*sin(a)), 1.022))
                tube(pts, [.0055*(1-.4*i/14) for i in range(15)], gold, 3)
            tube([P(66, side*80, 1.02), P(50, side*78, 1.03), P(30, side*74, 1.03), P(17, side*60, 1.03)], [.003, .006, .006, .003], gold, 3)
        q = P(43, 0, 1.0)
        nn = q.normalized()
        rr, uu, nn = basis(nn)
        cir = lambda k, d: [q+nn*d+(rr*sin(tau*i/12)+uu*cos(tau*i/12)*1.25)*k for i in range(12)]
        patch([cir(.046, -.004), cir(.045, .012), cir(.034, .014)], gold, True, None, 'auto', 1)
        gem(q+nn*.008, nn, .034, mat('GlowViolet'), .75, 8, tall=1.25)
        # Upstanding neck guard and a trio of crystals on the crown.
        gd = []
        for i in range(11):
            p = 180-58+116*i/10
            h = sin(pi*(i+.6)/11.2)
            b_ = P(56, p, 1.0)
            gd.append([b_, b_+V((-s*.012, .045*h, 0)), b_+V((-s*.034, .105*h, 0))])
        for sgn in (1, -1):
            cols = [[g[j]+V((s*.004*sgn, 0, 0)) for g in gd] for j in range(3)]
            patch(cols if (sgn*s) < 0 else [c[::-1] for c in cols], br, False, None, True, 0)
        tube([g[2] for g in gd], .0065, gold, 4)
        for (th, ph), h, r_ in (((3, 0), .105, .022), ((20, 78), .070, .017), ((20, -78), .070, .017)):
            b_, d = P(th, ph, .97), P(th, ph).normalized()
            rr, uu, d = basis(d, (0, 0, 1))
            hx = lambda k, y: [b_+d*y+(rr*sin(tau*i/6)+uu*cos(tau*i/6))*k for i in range(6)]
            patch([hx(r_*.85, 0), hx(r_, h*.55), [b_+d*h+rr*.004]], mat('GlowViolet'), True, None, False, 1, False)
            tube(hx(r_*1.08, .010), .0045, gold, 3, True)
        CUR['xf'] = Matrix()

    # Folded scarf: one long strip laid back on itself, its end falling over the plinth.
    node('Scarf')
    n = 256
    v, u = (np.indices((n, n))+.5)/n
    band = np.zeros((n, n, 3))
    stripes = [('1f6f78', 0), ('d98b2b', .30), ('f2d9a0', .40), ('a3243f', .46), ('f2d9a0', .62), ('d98b2b', .68), ('1f6f78', .78)]
    for c, a in stripes:
        band[v >= a] = rgb(c)
    zig = np.abs(((u*8) % 1)-.5)*2
    band[np.abs(v-.15-.05*(zig-.5)) < .018] = rgb('f2d9a0')
    band[np.abs(v-.54-.05*(zig-.5)) < .016] = rgb('ffcf6a')
    band[np.abs(v-.89-.05*(zig-.5)) < .018] = rgb('f2d9a0')
    h = np.sin(u*tau*40)*np.cos(v*tau*20)
    m = wire('WovenScarf', image('Scarf_albedo', band*(.90+.07*h+.04*noise(n, 8, 8, 63))[..., None]), image('Scarf_relief', normals(h, .7), True), .6, rough=.93)
    path = []
    y, z0, z1 = .096, .115, .238
    for layer in range(4):
        yy = y+layer*.026
        zs = [z1, (z0+z1)/2, z0] if layer % 2 == 0 else [z0, (z0+z1)/2, z1]
        path += [(yy+(.003 if i == 1 else 0), z) for i, z in enumerate(zs)]
        if layer < 3:
            zz, out_ = (z0, -1) if layer % 2 == 0 else (z1, 1)
            path.append((yy+.013, zz+out_*.014))
    path += [(.170, .268), (.140, .288), (.095, .291), (.052, .293)]
    W, th = .30, .011
    acc, vs = 0, []
    rows = []
    for i, (yy, z) in enumerate(path):
        a, b = path[max(0, i-1)], path[min(len(path)-1, i+1)]
        d = V((0, b[0]-a[0], b[1]-a[1])).normalized()
        nn = V((1, 0, 0)).cross(d)
        if i:
            acc += sqrt((yy-path[i-1][0])**2+(z-path[i-1][1])**2)
        vs.append(acc)
        xs = [-W/2+W*k/6 for k in range(7)]
        skew = .012*sin(i*.9)
        c = lambda x, q: V((x+skew-.006, yy+.0025*sin(x*40+i), z))+nn*q
        rows.append([c(x, th) for x in xs]+[c(x, -th) for x in xs[::-1]])
    patch(rows, m, True, lambda r, c: ((c if c < 7 else 14-c)/6.0, vs[r]*2.4), True, 1, True)
    end = rows[-1]
    for i in range(9):
        q = (end[0]+end[13])/2
        q = q.lerp((end[6]+end[7])/2, (i+.5)/9)
        tube([q+V((0, .004, 0)), q+V((.002*(-1)**i, -.022, .002)), q+V((.004*(-1)**i, -.042, .003))], [.006, .008, .004],
             mat('Ochre' if i % 2 else 'Teal'), 4)


# ---------------------------------------------------------------- output

BUILD = dict(zip(STEMS, (starlight, herbalist, oracle, hacker, hats, gear)))


def finish():
    objs = []
    for name, part in NODES.items():
        slots, loops, polys, ids = [], [], [], []
        for f, m, soft in part['f']:
            if m not in slots:
                slots.append(m)
            ids.append(slots.index(m))
            polys.append([i for i, _ in f])
            loops += [t for _, t in f]
        me = bpy.data.meshes.new(name)
        me.from_pydata([bc(p) for p in part['v']], [], polys)
        assert len(me.polygons) == len(polys)
        for m in slots:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', ids)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [float(c) for t in loops for c in t])
        me.polygons.foreach_set('use_smooth', [s is not False for _, _, s in part['f']])
        me.update()
        me.set_sharp_from_angle(angle=radians(48))
        sharp = me.attributes.get('sharp_edge')
        if sharp:                                            # pleats stay soft however tight
            full = {tuple(sorted(k)) for p, (_, _, s) in zip(me.polygons, part['f']) if s is True for k in p.edge_keys}
            for e in me.edges:
                if tuple(sorted(e.vertices)) in full:
                    sharp.data[e.index].value = False
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        objs.append(ob)
    NODES.clear()
    return objs


def build(stem):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    GRAIN.clear()
    NODES.clear()
    BUILD[stem]()
    objs = finish()
    low = min(v.co.z for o in objs for v in o.data.vertices)
    assert abs(low) < 2e-3, (stem, 'not grounded', low)
    split = {}
    for o in objs:
        o.data.calc_loop_triangles()
        split[o.name] = len(o.data.loop_triangles)
        o.select_set(True)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT/(stem+'.glb')
    bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, export_yup=True, export_tangents=True,
                              export_animations=False, export_lights=False, export_cameras=False,
                              export_image_format='JPEG', export_image_quality=88)
    buf = path.read_bytes()
    d = json.loads(buf[20:20+struct.unpack_from('<I', buf, 12)[0]])
    tris = sum(d['accessors'][p['indices']]['count']//3 for m in d['meshes'] for p in m['primitives'])
    pos = [d['accessors'][p['attributes']['POSITION']] for m in d['meshes'] for p in m['primitives']]
    lo = [min(a['min'][i] for a in pos) for i in range(3)]
    hi = [max(a['max'][i] for a in pos) for i in range(3)]
    print(f'PACK {stem} tris={tris} size=' + ' x '.join(f'{b-a:.3f}' for a, b in zip(lo, hi)), 'min', [round(v, 3) for v in lo],
          'images', len(d.get('images', [])), 'bytes', len(buf), split, flush=True)
    return TRIS[0] <= tris <= TRIS[1]


# ---------------------------------------------------------------- photographs

def studio(samples=16):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 5
    sc.cycles.sample_clamp_indirect = 4
    sc.cycles.device = 'CPU'
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'
        prefs.refresh_devices()
        for d in prefs.devices:
            d.use = d.type == 'OPTIX'
        if any(d.use for d in prefs.devices):
            sc.cycles.device = 'GPU'
    except Exception as err:
        print('PACK OPTIX unavailable, using CPU:', err)
    print('PACK render device', sc.cycles.device)
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 100
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes['Background'].inputs
    bg[0].default_value, bg[1].default_value = (.20, .22, .52, 1), .55
    g = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    layers, glare, out = [g.nodes.new(t) for t in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput')]
    try:
        glare.inputs['Type'].default_value = 'Fog Glow'
        glare.inputs['Threshold'].default_value = 1.4
        glare.inputs['Strength'].default_value = .22
        glare.inputs['Size'].default_value = .35
    except (KeyError, TypeError) as err:
        print('PACK glare defaults kept:', err)
    g.links.new(layers.outputs[0], glare.inputs[0])
    g.links.new(glare.outputs[0], out.inputs[0])
    sc.compositing_node_group = g
    return sc


def lamp(pos, target, watts, colour, size):
    d = bpy.data.lights.new('Studio', 'AREA')
    d.energy, d.color, d.shape, d.size = watts, colour, 'DISK', size
    o = bpy.data.objects.new('Studio', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(pos)
    o.rotation_euler = (V(bc(target))-o.location).to_track_quat('-Z', 'Y').to_euler()


def camera(eye, target, w, h, lens=None, ortho=None):
    sc = bpy.context.scene
    d = bpy.data.cameras.new('Cam')
    o = bpy.data.objects.new('Cam', d)
    bpy.context.collection.objects.link(o)
    o.location = bc(eye)
    o.rotation_euler = (V(bc(target))-o.location).to_track_quat('-Z', 'Y').to_euler()
    if ortho:
        d.type, d.ortho_scale = 'ORTHO', ortho
    else:
        d.lens = lens
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y = w, h


def place(stem, at=(0, 0, 0), yaw=0.):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(OUT/(stem+'.glb')))
    new = [o for o in bpy.data.objects if o not in before]
    m = Matrix.Translation(bc(at)) @ Matrix.Rotation(radians(yaw), 4, 'Z')
    for o in new:
        if not o.parent:
            o.matrix_world = m @ o.matrix_world
    return new


def studio_mat(name, colour, rough=.7):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF'].inputs
    p['Base Color'].default_value, p['Roughness'].default_value = lin(colour), rough
    return m


def slab(lo, hi, m, bevel=.02):
    v = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new('Slab')
    me.from_pydata([bc(p) for p in v], [], f)
    me.materials.append(m)
    o = bpy.data.objects.new('Slab', me)
    bpy.context.collection.objects.link(o)
    b = o.modifiers.new('b', 'BEVEL')
    b.width, b.segments = bevel, 3


def sweep_floor(z_back, m, width=30):
    pts = [(0, 12)]+[(0, z_back+1.6)]+[(1.6-1.6*cos(a), z_back+1.6-1.6*sin(a)) for a in (pi/2*i/12 for i in range(1, 13))]+[(14, z_back)]
    me = bpy.data.meshes.new('Backdrop')
    me.from_pydata([bc((x, y, z)) for y, z in pts for x in (-width, width)], [], [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(pts)-1)])
    me.polygons.foreach_set('use_smooth', [True]*len(me.polygons))
    me.materials.append(m)
    bpy.context.collection.objects.link(bpy.data.objects.new('Backdrop', me))


def proof():
    sc = studio(16)
    sweep_floor(-2.6, studio_mat('Dusk', '39406f'))
    tier = studio_mat('Tier', '2b2a4c', .55)
    H = .98
    slab((-2.62, 0, -.72), (2.62, H, .60), tier)
    for i, (stem, yaw) in enumerate(zip(STEMS[:4], (10, 5, -5, -10))):
        place(stem, (-1.86+i*1.24, H, -.05), yaw)
    place(STEMS[4], (-.98, 0, 1.18), 4)
    place(STEMS[5], (1.10, 0, 1.18), -8)
    lamp((-4.2, 5.2, 5.2), (0, 1.2, 0), 620, (1, .80, .58), 2.4)
    lamp((5.0, 3.6, 4.4), (0, 1.1, 0), 300, (.55, .66, 1), 3.2)
    lamp((-3.2, 4.4, -2.0), (0, 1.8, 0), 330, (.62, .50, 1), 1.6)
    lamp((3.4, 4.4, -2.0), (0, 1.8, 0), 330, (.40, .72, 1), 1.6)
    camera((0, 2.25, 11.5), (0, 1.29, 0), 1600, 900, lens=75)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(SHEET)
    bpy.ops.render.render(write_still=True)
    print('PACK proof', SHEET, flush=True)


def qa(folder, stems):
    """Front / back / three-quarter of each GLB, then backfaces in red (outer winding)."""
    folder.mkdir(parents=True, exist_ok=True)
    for stem in stems:
        sc = studio(12)
        sweep_floor(-6, studio_mat('Dusk', '39406f'))
        wide = 'cosmetic' in stem
        for i, yaw in enumerate((0, 180, 40) if not wide else (0, 180)):
            place(stem, ((i-1)*1.5 if not wide else (i-.5)*2.0, 0, 0), yaw)
        lamp((-4, 5, 5), (0, .8, 0), 520, (1, .82, .62), 2.2)
        lamp((5, 3, 4), (0, .8, 0), 260, (.55, .66, 1), 3)
        lamp((0, 4, -4), (0, 1, 0), 300, (.6, .55, 1), 2)
        w = 4.5 if not wide else 4.0
        camera((0, 1.9 if wide else 1.7, 9), (0, .45 if wide else .82, 0), 1700, 720 if not wide else 480, ortho=w)
        sc.render.filepath = str(folder/(stem+'.png'))
        bpy.ops.render.render(write_still=True)
        for m in bpy.data.materials:
            t = m.node_tree
            if m.name in ('Dusk',) or not m.use_backface_culling:
                continue
            e = t.nodes.new('ShaderNodeEmission')
            geo = t.nodes.new('ShaderNodeNewGeometry')
            mix = t.nodes.new('ShaderNodeMix')
            mix.data_type = 'RGBA'
            a, b = [s for s in mix.inputs if s.type == 'RGBA']
            a.default_value, b.default_value = (.05, .12, .05, 1), (1, 0, 0, 1)
            t.links.new(geo.outputs['Backfacing'], mix.inputs[0])
            t.links.new([s for s in mix.outputs if s.type == 'RGBA'][0], e.inputs[0])
            t.links.new(e.outputs[0], next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL').inputs[0])
        sc.cycles.samples = 1
        sc.cycles.use_denoising = False
        sc.compositing_node_group = None
        sc.render.filepath = str(folder/(stem+'_winding.png'))
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    opts = dict(a.split('=', 1) for a in args if '=' in a)
    stages = [a for a in args if '=' not in a] or ([] if 'qa' in opts else ['build', 'proof'])
    stems = opts['only'].split(',') if 'only' in opts else STEMS
    if 'build' in stages:
        ok = [build(s) for s in stems]
        if not all(ok): print('WARN over-budget outfit tris:', ok)
    if 'qa' in opts:
        qa(Path(opts['qa']), stems)
    if 'proof' in stages:
        proof()


try:
    main()
    print('PACK done', flush=True)
except Exception:
    import traceback
    traceback.print_exc()
    sys.stdout.flush()
    sys.exit(1)
