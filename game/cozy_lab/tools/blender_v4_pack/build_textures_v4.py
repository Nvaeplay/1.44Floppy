"""W3-7: six seamless 512x512 painted PBR sets, plus their Cycles preview sheet.

  blender -b --factory-startup -P build_textures_v4.py                 # everything
  blender -b --factory-startup -P build_textures_v4.py -- maps [name]  # maps only (all or some)
  blender -b --factory-startup -P build_textures_v4.py -- sheet        # preview only
  python build_textures_v4.py maps [name]                              # maps need only numpy

Everything is painted on a torus: noise is made in the Fourier domain, distances use
the nearest wrapped image, stamps index modulo the tile, and every blur or gradient is
circular. No edge is ever cross-faded, so the tiles have no blend band.

Conventions: distances and heights are in final 512-space pixels. Work happens at 2x
and is box-filtered down. Normals are OpenGL (+Y up), as Godot and Blender expect.
Albedo and emissive are 256-colour indexed PNGs like the province p_*.png set,
roughness is 8-bit grey, normals are RGB8.
"""
import struct
import sys
import time
import zlib
from math import cos, pi, sin, tau
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
ROOT = HERE.parents[4]
OUT = ROOT / 'game/cozy_lab/assets/textures_v4'
SHEET = ROOT / 'docs/phase7_asset_pack/sheet_17_pbr_textures.png'

S, SS = 512, 2
N = S * SS
Y, X = (np.mgrid[0:N, 0:N].astype(np.float32) + .5) / SS
KX = np.fft.rfftfreq(N, 1 / N)[None, :]
KY = np.fft.fftfreq(N, 1 / N)[:, None]


# ---------------------------------------------------------------- torus toolkit
def wrap(d): return (d + S / 2) % S - S / 2
def sst(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)
def mix(a, b, t):
    t = np.asarray(t)
    if t.ndim == 2 and (np.ndim(a) == 3 or np.ndim(b) in (1, 3)): t = t[..., None]
    return a + (b - a) * t
def rgb(r, g, b): return np.array([r, g, b], np.float32) / 255
def ramp(t, *stops):
    """Colour ramp through evenly spaced stops."""
    t = np.clip(t, 0, 1) * (len(stops) - 1)
    i = np.minimum(t.astype(int), len(stops) - 2)
    st = np.array(stops, np.float32)
    return st[i] + (st[i + 1] - st[i]) * (t - i)[..., None]


def noise(seed, fx, fy=None, octaves=4, gain=.5):
    """Band-limited fractal noise, zero mean, unit deviation. fx, fy = cycles per tile."""
    fy = fy or fx
    F = np.fft.rfft2(np.random.default_rng(seed).standard_normal((N, N)))
    r = np.hypot(KX / fx, KY / fy)
    env = sum(gain ** o / 2 ** o * np.exp(-((r / 2 ** o - 1) / .45) ** 2) for o in range(octaves))
    env[0, 0] = 0
    a = np.fft.irfft2(F * env, (N, N))
    return (a / a.std()).astype(np.float32)


def blur(a, sx, sy=None):
    sy = sx if sy is None else sy
    g = np.exp(-2 * (pi / S) ** 2 * ((KX * sx) ** 2 + (KY * sy) ** 2))
    if a.ndim == 3: return np.stack([blur(a[..., c], sx, sy) for c in range(a.shape[2])], -1)
    return np.fft.irfft2(np.fft.rfft2(a) * g, (N, N)).astype(np.float32)


def sample(a, x, y):
    """Bilinear lookup that wraps."""
    x, y = x * SS - .5, y * SS - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0).astype(np.float32), (y - y0).astype(np.float32)
    if a.ndim == 3: fx, fy = fx[..., None], fy[..., None]
    x0, x1, y0, y1 = x0 % N, (x0 + 1) % N, y0 % N, (y0 + 1) % N
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def voronoi(gx, gy, seed, x=X, y=Y, jit=.85, my=1.):
    """Jittered-grid cells. Returns id, distance to border (px), offset from the site.
    my < 1 stretches the metric vertically."""
    rng = np.random.default_rng(seed)
    J = .5 + (rng.random((gy, gx, 2)).astype(np.float32) - .5) * jit
    cw, ch = S / gx, S / gy
    ix, iy = np.floor(x / cw).astype(int), np.floor(y / ch).astype(int)
    best = np.full(x.shape, 1e9, np.float32)
    bx, by, bid = np.zeros_like(best), np.zeros_like(best), np.zeros(x.shape, int)
    R = [(i, j) for j in range(-2, 3) for i in range(-2, 3)]
    sites = []
    for i, j in R:
        cx, cy = ix + i, iy + j
        o = J[cy % gy, cx % gx]
        dx, dy = ((cx + o[..., 0]) * cw - x).astype(np.float32), ((cy + o[..., 1]) * ch - y).astype(np.float32) * my
        sites.append((dx, dy))
        d = dx * dx + dy * dy
        m = d < best
        best = np.where(m, d, best)
        bx, by = np.where(m, dx, bx), np.where(m, dy, by)
        bid = np.where(m, cy % gy * gx + cx % gx, bid)
    edge = np.full(x.shape, 1e9, np.float32)
    for dx, dy in sites:
        ex, ey = dx - bx, dy - by
        l = np.hypot(ex, ey)
        e = ((dx + bx) * ex + (dy + by) * ey) / (2 * np.maximum(l, 1e-4))
        edge = np.where(l > 1e-2, np.minimum(edge, e), edge)
    return bid, edge, -bx, -by / my


def painterly(c, radius=3.):
    """Kuwahara filter: flattens noise into brush dabs and keeps the edges between them."""
    d = np.fft.fftfreq(N, 1 / N) / SS
    dx, dy = d[None, :], d[:, None]
    r, a = np.hypot(dx, dy), np.arctan2(dy, dx)
    lum = c.mean(-1)
    F = [np.fft.rfft2(c[..., k]) for k in range(3)] + [np.fft.rfft2(lum * lum), np.fft.rfft2(lum)]
    num, den = 0, 0
    for k in range(8):
        off = np.abs((a - k * pi / 4 + pi) % tau - pi)
        w = np.exp(-(r / radius) ** 2 * 1.5) * np.clip(1.25 - off / (pi / 4), 0, 1)
        W = np.fft.rfft2(w / w.sum())
        m = [np.fft.irfft2(f * W, (N, N)) for f in F]
        var = np.maximum(m[3] - m[4] ** 2, 0)
        q = 1 / (1e-6 + var) ** 2
        num = num + np.stack(m[:3], -1) * q[..., None]
        den = den + q
    return (num / den[..., None]).astype(np.float32)


def slope(h, step):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * step
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * step
    return gx, gy


def light(c, h, k=.6, hi=(.80, .80, 1.), lo=(.30, .22, .48), ha=.30, la=.60):
    """Painted light from the upper left: cool highlights, plum shadows."""
    gx, gy = slope(h, SS / 2)
    t = np.tanh((gx * .55 + gy * .85) * k)
    c = mix(c, 1 - (1 - c) * (1 - np.array(hi, np.float32) * .8), np.maximum(t, 0) * ha)
    return mix(c, c * np.array(lo, np.float32), np.maximum(-t, 0) * la)


def cavity(c, h, sigma, k, tint=(.26, .18, .42)):
    """Darken what sits below its surroundings."""
    return mix(c, c * np.array(tint, np.float32), np.clip((blur(h, sigma) - h) * k, 0, 1))


# ---------------------------------------------------------------- shapes (signed px, inside < 0)
def seg(x, y, ax, ay, bx, by):
    px, py, vx, vy = x - ax, y - ay, bx - ax, by - ay
    t = np.clip((px * vx + py * vy) / (vx * vx + vy * vy + 1e-9), 0, 1)
    return np.hypot(px - vx * t, py - vy * t)
def box(x, y, hx, hy, r=0.):
    qx, qy = np.abs(x) - hx + r, np.abs(y) - hy + r
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
def star(x, y, r, n, m):
    """n-pointed star, point up. m from 2 (needle) to n (polygon)."""
    an, en = pi / n, pi / m
    bn = np.arctan2(x, -y) % (2 * an) - an
    l = np.hypot(x, y)
    px, py = l * np.cos(bn) - r * cos(an), l * np.abs(np.sin(bn)) - r * sin(an)
    t = np.clip(-(px * cos(en) + py * sin(en)), 0, r * sin(an) / sin(en))
    px, py = px + cos(en) * t, py + sin(en) * t
    return np.hypot(px, py) * np.sign(px)
def crescent(x, y, r, r2, ox, oy): return np.maximum(np.hypot(x, y) - r, r2 - np.hypot(x - ox, y - oy))


# ---------------------------------------------------------------- layered canvas
class Canvas:
    def __init__(s, c, h, r):
        s.c = np.array(np.broadcast_to(c, (N, N, 3)), np.float32)
        s.h = np.array(np.broadcast_to(h, (N, N)), np.float32)
        s.r = np.array(np.broadcast_to(r, (N, N)), np.float32)
        s.e = np.zeros((N, N, 3), np.float32)

    def put(s, m, c=None, h=None, r=None, e=None, at=Ellipsis):
        """Composite through mask m over the whole tile, or over a stamp window."""
        for k, v in (('c', c), ('h', h), ('r', r), ('e', e)):
            if v is None: continue
            a = getattr(s, k)
            t = m[..., None] if a.ndim == 3 else m
            a[at] = a[at] + (v - a[at]) * t


def window(cx, cy, rad):
    """Wrapped index block around a point, with offsets from it."""
    ix = np.arange(int(np.floor((cx - rad) * SS)), int(np.ceil((cx + rad) * SS)))
    iy = np.arange(int(np.floor((cy - rad) * SS)), int(np.ceil((cy + rad) * SS)))
    dx, dy = np.meshgrid((ix + .5) / SS - cx, (iy + .5) / SS - cy)
    return np.ix_(iy % N, ix % N), dx.astype(np.float32), dy.astype(np.float32)


def aa(d): return np.clip(.5 - d * SS / 1.5, 0, 1)
def near(field, x, y): return field[int(y * SS) % N, int(x * SS) % N]


def scatter(rng, n, gap, keep=None):
    """Dart-thrown points at least gap px apart on the torus."""
    pts = np.zeros((0, 2))
    for _ in range(n * 30):
        p = rng.random(2) * S
        if keep is not None and rng.random() > near(keep, *p): continue
        if len(pts) and np.hypot(*wrap(pts - p).T).min() < gap: continue
        pts = np.vstack([pts, p])
        if len(pts) == n: break
    return pts


def moss(cv, mask, rng, n, dark, mid, lit, size=(2.2, 4.6), lift=2.4):
    """Leafy moss: a dark bed, then dabs that brighten as they stack."""
    bed = sst(.25, .6, mask)
    cv.put(bed * .92, c=dark, r=.96)
    cv.h += bed * lift * .5
    lump = noise(int(rng.integers(1 << 30)), 16, octaves=2)
    P = rng.random((n * 4, 2)) * S
    P = P[[near(mask, *p) > .3 + .4 * rng.random() for p in P]][:n]
    for i, (x, y) in enumerate(P):
        r = rng.uniform(*size)
        at, dx, dy = window(x, y, r + 1.5)
        a = rng.normal(-pi / 2, .9)
        u, v = dx * cos(a) + dy * sin(a), -dx * sin(a) + dy * cos(a)
        w = np.maximum(.52 * r * (1 - (u / r) ** 2), 0)
        d = np.where(np.abs(u) < r, np.abs(v) - w, 9)
        t = np.clip(.42 * i / len(P) + .24 + .13 * near(lump, x, y) + rng.normal(0, .1), 0, 1)
        col = ramp(np.clip(t + u / r * .20 - .12 * (np.abs(v) < .4), 0, 1), dark, mid, lit)
        cv.put(aa(d - .8) * .5, c=dark, at=at)
        cv.put(aa(d), c=col, r=.9, h=cv.h[at] * .7 + .3 * (near(cv.h, x, y) + lift + w * .8), at=at)


# ---------------------------------------------------------------- 1. runic flagstone
def ashlar(seed0, first, sizes, units=8):
    """Tile a units x units torus with rectangles. Keeps the layout with the fewest slivers."""
    best = None
    for seed in range(seed0, seed0 + 500):
        rng = np.random.default_rng(seed)
        G = -np.ones((units, units), int)
        R = []
        def fits(x, y, w, h): return (G[np.ix_(np.arange(y, y + h) % units, np.arange(x, x + w) % units)] < 0).all()
        def lay(x, y, w, h):
            G[np.ix_(np.arange(y, y + h) % units, np.arange(x, x + w) % units)] = len(R)
            R.append((x, y, w, h))
        for f in first: lay(*f)
        for y in range(units):
            for x in range(units):
                if G[y, x] >= 0: continue
                for k in rng.permutation(len(sizes)):
                    if fits(x, y, *sizes[k]): lay(x, y, *sizes[k]); break
                else: lay(x, y, 1, 1)
        cross = sum(len({G[y, x], G[y - 1, x], G[y, x - 1], G[y - 1, x - 1]}) == 4 for y in range(units) for x in range(units))
        score = 3 * sum(w * h == 1 for *_, w, h in R) + cross
        if best is None or score < best[0]: best = score, R
    return best[1]


def tex_runic_flagstone():
    rng = np.random.default_rng(71)
    x = X + 1.7 * noise(1, 5, octaves=2) + .5 * noise(2, 24, octaves=2)
    y = Y + 1.7 * noise(3, 5, octaves=2) + .5 * noise(4, 24, octaves=2)
    U, off = 64, (27, 41)
    rects = ashlar(100, [(2, 2, 3, 3)], [(2, 2), (3, 2), (2, 1), (1, 2), (2, 2), (3, 1), (2, 3)])
    e = np.full((N, N), -1e9, np.float32)
    ds, sid = np.full_like(e, -1e9), np.zeros((N, N), int)
    tint, top = np.zeros_like(e), np.zeros_like(e)
    gold, cyan = np.full_like(e, 1e3), np.full_like(e, 1e3)
    chip = noise(5, 14, octaves=3)
    signs = 0
    for i, (rx, ry, rw, rh) in enumerate(rects):
        cx, cy, hw, hh = (rx + rw / 2) * U + off[0], (ry + rh / 2) * U + off[1], rw * U / 2, rh * U / 2
        dx, dy = wrap(x - cx), wrap(y - cy)
        full = np.minimum(hw - np.abs(dx), hh - np.abs(dy))
        g = rng.uniform(4.6, 6.4)
        d = -box(dx, dy, hw - g, hh - g, rng.uniform(7, 13))
        m = full > e
        e, ds, sid = np.where(m, full, e), np.where(m, d, ds), np.where(m, i, sid)
        tint[m] = rng.normal(0, 1)
        top = np.where(m, rng.uniform(-1.3, 1.3) + (dx * rng.normal() + dy * rng.normal()) * .012, top)
        # A four-point star where stone corners meet.
        sx, sy = wrap(x - rx * U - off[0]), wrap(y - ry * U - off[1])
        cyan = np.minimum(cyan, star(sx, sy, 9, 4, 2.35) + .6)
        rr = np.hypot(dx, dy)
        if i == 0:   # astrolabe on the great stone
            a = np.arctan2(dy, dx)
            for r in (76, 64, 33): gold = np.minimum(gold, np.abs(rr - r))
            tick = np.abs((a / tau * 12 + .5) % 1 - .5) * tau / 12 * rr
            gold = np.minimum(gold, np.maximum(tick, np.abs(rr - 70) - 6))
            fine = np.abs((a / tau * 60 + .5) % 1 - .5) * tau / 60 * rr
            gold = np.minimum(gold, np.maximum(fine + .4, np.abs(rr - 66.5) - 2.5))
            gold = np.minimum(gold, np.abs(star(dx, dy, 63, 8, 3.1)))
            cyan = np.minimum(cyan, np.abs(crescent(dx + 3, dy, 21, 18, 10, -4)))
            cyan = np.minimum(cyan, star(dx - 11, dy + 1, 9, 4, 2.4))
            for k, q in enumerate((.35, 1.9, 3.3, 5.2)):
                px, py = dx - 33 * cos(q), dy - 33 * sin(q)
                cyan = np.minimum(cyan, np.abs(np.hypot(px, py) - 4.2) if k % 2 else np.hypot(px, py) - 2.6)
        elif min(rw, rh) == 2 or (rw * rh >= 2 and rng.random() < .45):
            kind, q = signs % 5, min(hw, hh) / 32
            signs += 1
            q = min(q, 1.55)
            px, py = dx / q, dy / q
            if kind == 0:
                f = np.minimum(np.abs(crescent(px + 2, py, 15, 12.5, 7.5, -2)), star(px - 9, py + 1, 5.5, 4, 2.4))
                cyan = np.minimum(cyan, f * q)
            elif kind == 1:   # a small dipper
                pts = np.array([(-19, 7), (-10, 1), (-2, 3), (7, -2), (9, -11), (19, -9), (17, 1), (7, -2)]) * (1, 1.1)
                for p0, p1 in zip(pts, pts[1:]): gold = np.minimum(gold, seg(px, py, *p0, *p1) * q + .35)
                for p0 in pts: cyan = np.minimum(cyan, (np.hypot(px - p0[0], py - p0[1]) - 2) * q)
            elif kind == 2:   # sun
                gold = np.minimum(gold, np.minimum(np.abs(np.hypot(px, py) - 7), np.abs(star(px, py, 18, 8, 2.8))) * q)
                cyan = np.minimum(cyan, (np.hypot(px, py) - 2) * q)
            elif kind == 3:   # ringed planet
                tx, ty = px * .94 + py * .34, -px * .34 + py * .94
                ring = np.abs(np.hypot(tx, ty * 3.1) - 18) / 1.7
                ring = np.where((np.hypot(px, py) < 9.5) & (ty < 0), 9, ring)
                gold = np.minimum(gold, np.minimum(np.abs(np.hypot(px, py) - 9), ring) * q)
                cyan = np.minimum(cyan, star(px - 13, py + 12, 5, 4, 2.4) * q)
            else:             # moon phases
                for k in (-1, 0, 1):
                    f = np.abs(np.hypot(px - k * 16, py) - 6) if k == 0 else np.abs(crescent(px - k * 16, py, 6, 5.6, -k * 4, 0))
                    cyan = np.minimum(cyan, f * q)
    wear = noise(6, 7, octaves=4)
    ds = ds - 3.2 * np.maximum(chip - 1.1, 0) * np.exp(-np.maximum(ds, 0) / 9)
    body = sst(-1.2, 1.0, ds)
    broad = noise(7, 6, octaves=5, gain=.65)
    cb, ce, *_ = voronoi(9, 9, 8, x + 5 * chip, y + 5 * wear)
    crack = aa(ce - .55 + .8 * (noise(9, 3, octaves=2) < .55)) * sst(2, 5, ds) * (noise(9, 3, octaves=2) > .4)
    hstone = 10 * (1 - np.exp(-np.maximum(ds, 0) / 8)) + 1.6 * top + .55 * broad + .5 * chip - 2.6 * np.maximum(wear - 1.3, 0)
    h = np.where(ds > 0, hstone, -.6 + .5 * chip) * 1.
    t = .52 + .17 * tint + .09 * broad + .05 * chip
    col = ramp(t, rgb(50, 46, 82), rgb(82, 80, 122), rgb(118, 120, 160), rgb(164, 170, 204))
    col = mix(col, col * rgb(262, 226, 238), sst(.3, 1.4, tint * np.sin(sid * 2.4)) * .8)
    col = painterly(col, 4.5)
    col = mix(rgb(30, 27, 52), col, body)
    col = mix(col, 1 - (1 - col) * .74, np.exp(-((ds - 3.2) / 1.7) ** 2) * .55 * (chip > -.7))
    cv = Canvas(col, h, mix(.95, .74 - .06 * broad, body))
    cv.put(crack * .8, c=rgb(28, 24, 52))
    cv.h -= crack * 1.6
    cv.c = cavity(light(cv.c, cv.h, .55, ha=.42), cv.h, 5, .12)
    # Joint inlay and carving: a gold channel with a cyan thread along the joints.
    alive = sst(-.9, .5, noise(10, 4, octaves=2))
    joint = np.maximum(-e, 0) + np.maximum(e, 0)
    gild = np.maximum(aa(joint - 1.9), aa(gold - 1.15) * body)
    lit = np.maximum(aa(joint - .6) * alive * .62, aa(cyan - 1.15) * (.4 + .6 * alive))
    groove = np.maximum(aa(joint - 3.4), np.maximum(aa(gold - 2.2), aa(cyan - 2.2)) * body)
    cv.put(groove * .78, c=rgb(26, 22, 48))
    metal = ramp(.5 + .22 * broad + .2 * chip, rgb(96, 70, 62), rgb(168, 130, 84), rgb(226, 196, 128))
    cv.put(gild * (.66 + .2 * np.tanh(wear)), c=metal, r=.38)
    cv.put(lit * .8, c=rgb(104, 192, 206), r=.3)
    cv.h -= np.maximum(groove * body, 0) * 1.5
    glow = lit * (.55 + .25 * alive)
    cv.e = glow[..., None] * rgb(66, 214, 232) * .86 + blur(glow, 3.2)[..., None] * rgb(30, 126, 176) * .5
    cv.e += (gild * .10 * alive)[..., None] * rgb(255, 180, 84)
    # Moss creeps out of the joints and swallows the inlay in places.
    patch = noise(11, 4, octaves=3)
    mk = np.clip(sst(-.1, 1.0, patch * .75 + .55 - np.maximum(ds + 1, 0) * .17 + .2 * chip), 0, 1)
    moss(cv, mk, rng, 5200, rgb(24, 40, 48), rgb(58, 92, 78), rgb(122, 156, 104), (2, 4.4), 2.2)
    cv.e *= (1 - .93 * sst(.3, .6, mk))[..., None]
    return cv, 1.0


# ---------------------------------------------------------------- 2. starlit heather
def blade(cv, rng, x, y, ang, ln, w, cols, base_h, bright):
    """One curved, tapered grass blade, drawn root to tip."""
    bend = rng.normal(0, .5)
    n = 7
    pts, a = [(0., 0.)], ang - bend / 2
    for _ in range(n):
        pts.append((pts[-1][0] + ln / n * cos(a), pts[-1][1] + ln / n * sin(a)))
        a += bend / n
    P = np.array(pts)
    mid = (P.min(0) + P.max(0)) / 2
    at, dx, dy = window(x + mid[0], y + mid[1], np.ptp(P, 0).max() / 2 + w + 2)
    dx, dy = dx + mid[0], dy + mid[1]
    best, tt, side = np.full(dx.shape, 1e9, np.float32), np.zeros_like(dx), np.zeros_like(dx)
    for i in range(n):
        (ax, ay), (bx, by) = P[i], P[i + 1]
        vx, vy = bx - ax, by - ay
        t = np.clip(((dx - ax) * vx + (dy - ay) * vy) / (vx * vx + vy * vy), 0, 1)
        d = np.hypot(dx - ax - vx * t, dy - ay - vy * t)
        m = d < best
        best = np.where(m, d, best)
        tt = np.where(m, (i + t) / n, tt)
        side = np.where(m, np.sign(vx * (dy - ay) - vy * (dx - ax)) * d, side)
    half = w * np.minimum(1, (tt * 5 + .45)) * (1 - tt ** 2.2) + .15
    d = best - half
    col = ramp(np.clip(tt * .72 + bright + .16 * side / w, 0, 1), *cols)
    cv.put(aa(d - 1.1) * .5 * sst(0, .3, tt), c=cols[0] * .6, at=at)
    cv.put(aa(d), c=col, r=.84 - .14 * tt, h=base_h + 5.5 * tt * (1.35 - tt) * 2 + .9 * (1 - (best / (half + .3)) ** 2), at=at)


def blossom(cv, rng, x, y, r, petal, deep, heart):
    """Five-petalled starflower with a cupped centre."""
    at, dx, dy = window(x, y, r + 3)
    a0 = rng.random() * tau
    c, s = cos(a0), sin(a0)
    px, py = dx * c + dy * s, (-dx * s + dy * c)
    d = star(px, py, r, 5, 2.75) - .5
    rr = np.hypot(dx, dy)
    a = np.arctan2(px, -py)
    rib = np.abs((a / tau * 5 + .5) % 1 - .5) * tau / 5 * rr
    cv.put(sst(3.2, 0, star(px - .6, py - 1.8, r, 5, 2.75)) * .55, c=rgb(18, 12, 40), at=at)
    col = ramp(np.clip(rr / r * 1.05 + .10 - .45 * np.exp(-(rib / .7) ** 2) * (rr < r * .75) - .02 * (dx + dy), 0, 1), deep, petal, np.minimum(petal * 1.12, 1))
    cv.put(aa(d), c=col, r=.6, h=11 + 1.8 * rr / r, at=at)
    cv.put(aa(rr - r * .22), c=heart, r=.55, h=13.2, at=at)


def tex_starlit_heather():
    rng = np.random.default_rng(204)
    soil = noise(21, 9, octaves=5, gain=.7)
    lay = noise(22, 3, octaves=2)
    col = painterly(ramp(.42 + .16 * soil, rgb(20, 15, 36), rgb(44, 34, 56), rgb(74, 58, 72)), 3)
    cv = Canvas(col, soil * .8, .95)
    mk = sst(-.3, 1.1, -lay + .35 * soil)
    moss(cv, mk, rng, 5200, rgb(22, 34, 46), rgb(50, 78, 74), rgb(108, 134, 92), (2, 4.6), 2)
    cols = {'indigo': (rgb(24, 18, 58), rgb(52, 42, 112), rgb(92, 80, 168), rgb(142, 134, 214)),
            'violet': (rgb(32, 16, 60), rgb(78, 42, 126), rgb(126, 76, 178), rgb(182, 134, 222)),
            'moss': (rgb(20, 28, 46), rgb(46, 70, 80), rgb(86, 116, 96), rgb(140, 160, 116))}
    hue = noise(23, 3, octaves=2)
    tufts = scatter(rng, 330, 17, sst(-1.5, .1, lay) * .96 + .04)
    for x, y in tufts:
        size = rng.uniform(.75, 1.2) * (1 + .12 * np.clip(near(lay, x, y), -1, 1))
        q = near(hue, x, y) + rng.normal(0, .45)
        kind = 'moss' if rng.random() < .13 else 'violet' if q > 0 else 'indigo'
        at, dx, dy = window(x, y, 24 * size)
        cv.put(sst(24 * size, 3, np.hypot(dx, dy)) * .6, c=rgb(18, 12, 38), at=at)
        k = int(rng.integers(13, 19))
        # Blades that lean away from the viewer go down first, so the clump reads as a tuft.
        angs = sorted(rng.random(k) * tau, key=lambda a: sin(a) + rng.normal(0, .3))
        for a in angs:
            a = a + .35 * cos(a)
            bright = .15 + .13 * (-sin(a) - .35 * cos(a)) + rng.normal(0, .06) + .05 * near(lay, x, y)
            blade(cv, rng, x + 3 * cos(a), y + 3 * sin(a), a, rng.uniform(17, 31) * size, rng.uniform(1.5, 2.5), cols[kind], 1.5, bright)
    # Heather sprigs: stems hung with small bells.
    for x, y in scatter(rng, 40, 42, sst(-.8, .4, lay)):
        a, ln = rng.normal(-pi / 2, .6), rng.uniform(24, 36)
        blade(cv, rng, x, y, a, ln, 1.1, cols['moss'], 7, .1)
        for k in range(13):
            t = .28 + .76 * k / 12
            o = (1.12 - t) * 7.5 * (-1 if k % 2 else 1) + rng.normal(0, .8)
            bx, by, r = x + ln * t * cos(a) - o * sin(a), y + ln * t * sin(a) + o * cos(a), (3.1 - 2.1 * t) * rng.uniform(.85, 1.2)
            at, dx, dy = window(bx, by, r + 2)
            d = np.hypot(dx, dy * .85) - r
            cv.put(aa(d - .8) * .6, c=rgb(44, 18, 74), at=at)
            cv.put(aa(d), c=ramp(np.clip(.30 + .35 * t - (dx + 1.4 * dy) / r * .30, 0, 1), rgb(104, 48, 150), rgb(178, 112, 214), rgb(226, 184, 246)),
                   r=.7, h=10 + (r - np.hypot(dx, dy)) * .7, at=at)
    lav, gold = (rgb(208, 190, 250), rgb(134, 98, 206), rgb(252, 226, 150)), (rgb(252, 234, 174), rgb(214, 158, 92), rgb(186, 104, 84))
    for i, (x, y) in enumerate(scatter(rng, 30, 46)):
        p, dp, ht = gold if i % 3 == 0 else lav
        for k in range(int(rng.choice([1, 1, 2, 3]))):
            r = rng.uniform(6.5, 9.5) * (1 if k == 0 else .66)
            a = rng.random() * tau
            blossom(cv, rng, x + (k > 0) * 14 * cos(a), y + (k > 0) * 14 * sin(a), r, p, dp, ht)
    cv.h = blur(cv.h, .7)
    big = noise(24, 3, octaves=2)
    cv.c = cavity(cv.c, blur(cv.h, 1.4), 9, .09) * (1 + .06 * big[..., None])
    return cv, .55


# ---------------------------------------------------------------- 3. amethyst vein rock
def crystal(cv, x, y, ang, ln, w, cols, glow, z):
    """Hexagonal prism seen side on: three long faces and a cut point."""
    ux, uy = cos(ang), sin(ang)
    at, dx, dy = window(x + ux * ln / 2, y + uy * ln / 2, ln / 2 + w + 3)
    dx, dy = dx + ux * ln / 2, dy + uy * ln / 2
    a, b = dx * ux + dy * uy, -dx * uy + dy * ux
    tip = ln - w * 1.5
    half = np.where(a > tip, w * (ln - a) / (ln - tip), w * (.80 + .20 * np.clip(a / tip, 0, 1)))
    d = np.maximum(np.abs(b) - half, np.maximum(-a, a - ln))
    q = b / w
    # Which long face catches the upper-left light depends on the way the crystal leans.
    flip = 1 if (-uy * -.55 + ux * -.85) > 0 else -1
    face = np.where(q * flip > .30, 0, np.where(q * flip > -.42, 1, 2))
    # The point is cut by facets that meet on the tip.
    cut = tip - w * .55 + np.abs(q + .08) * w * .8
    lum = np.choose(face, (.70, .44, .16)) + np.where(a > cut, .20, 0) + .16 * np.clip(a / ln, 0, 1)
    rim = np.exp(-(np.minimum(np.abs(q * flip - .30), np.abs(q * flip + .42)) * w / .55) ** 2) * .22
    rim = np.maximum(rim, np.exp(-((a - cut) / .7) ** 2) * .28)
    col = ramp(np.clip(lum + rim, 0, 1), *cols)
    root = sst(-1, ln * .30, a)
    m = aa(d)
    cv.put(aa(d - 1.6) * .8, c=rgb(20, 10, 38), at=at)
    cv.put(m, c=col, r=.16 + .12 * (face == 1), h=z + 5 * root + np.choose(face, (2.4, 4.0, 1.4)) - 3.2 * np.abs(q + .06), at=at)
    cv.put(m, e=col * glow * (.18 + .55 * lum + 1.1 * rim)[..., None] * (.45 + .55 * root)[..., None], at=at)


def tex_amethyst_vein_rock():
    rng = np.random.default_rng(33)
    w1, w2, fine = noise(31, 4, octaves=3), noise(32, 4, octaves=3), noise(35, 18, octaves=4, gain=.6)
    x, y = X + 2.2 * w1, Y + 2.2 * w2
    def planes(gx, gy, seed, tilt, x, y):
        i, e, dx, dy = voronoi(gx, gy, seed, x, y, .95)
        g = np.random.default_rng(seed + 900).normal(0, tilt, (gx * gy, 3)).astype(np.float32)
        return i, e, g[i, 0] * dx + g[i, 1] * dy + g[i, 2] * 26, g[i]
    # Sheared cells give slabs that fall along one diagonal cleavage.
    i1, e1, p1, g1 = planes(4, 6, 36, .11, x, y + 22 * np.sin(tau * X / S))
    i2, e2, p2, g2 = planes(10, 13, 37, .17, x, y + 22 * np.sin(tau * X / S))
    i3, e3, p3, g3 = planes(24, 28, 38, .16, x, y)
    h = 1.0 * p1 + .85 * p2 + .30 * p3 + 9 * (1 - np.exp(-e1 / 7)) + 2.2 * (1 - np.exp(-e2 / 3)) + .28 * fine
    facet = -(g1[..., 0] * .55 + g1[..., 1] * .85) * 1.2 - (g2[..., 0] * .55 + g2[..., 1] * .85) - .5 * (g3[..., 0] * .55 + g3[..., 1] * .85)
    t = .44 - 1.35 * facet + .05 * w1 + .03 * fine
    col = ramp(t, rgb(24, 18, 44), rgb(48, 38, 76), rgb(78, 64, 112), rgb(122, 106, 160))
    col = mix(col, col * rgb(196, 226, 262), sst(.2, 1.6, w2) * .7)
    col = painterly(col, 2.2)
    cv = Canvas(col, h, .80 - .05 * fine)
    cv.put(sst(2.6, .3, e2) * .5, c=rgb(22, 15, 40))
    cv.put(sst(5.5, .8, e1 + .8 * fine) * .88, c=rgb(14, 9, 28))
    cv.c = light(cv.c, blur(cv.h, .5), .5, ha=.32, la=.42)
    rimlit = np.exp(-((e1 - 6) / 1.8) ** 2) * sst(.1, .9, fine + .5)
    cv.c = mix(cv.c, 1 - (1 - cv.c) * .80, rimlit * .6)
    # Veins run along noise contours; dividing by the slope gives distance in pixels.
    def contour(f):
        gx, gy = slope(f, SS / 2)
        return np.abs(f) / np.maximum(np.hypot(gx, gy), .004), gx, gy
    main = np.sin(tau * (X + Y) / S + .95 * noise(41, 2, octaves=3, gain=.5))   # two diagonal streaks per tile
    vd, gx, gy = contour(main)
    fork, *_ = contour(noise(42, 4, octaves=3, gain=.45))
    swell = sst(-1.1, 1.0, noise(43, 4, octaves=2))
    tone = sst(-.35, .35, noise(44, 2, octaves=1))       # 0 violet, 1 cyan
    wide = .8 + 4.6 * swell ** 1.5
    hair = sst(60, 6, vd) * sst(-.2, .8, noise(45, 5, octaves=2))
    jag = 1.4 * fine
    bank = np.maximum(sst(wide + 6, wide + 1, vd + jag), sst(3.6, 1.2, fork) * hair)
    core = np.maximum(aa(vd + jag * .6 - wide), aa(fork - .75) * hair)
    cv.put(bank * .82, c=rgb(20, 11, 38))
    cv.h -= bank * 2.6
    ci, ce, cdx, cdy = voronoi(64, 64, 46)
    spark = np.random.default_rng(47).random(64 * 64).astype(np.float32)[ci]
    hot = mix(rgb(150, 78, 236), rgb(52, 190, 226), tone)
    pale = mix(rgb(226, 188, 255), rgb(190, 248, 255), tone)
    vein = mix(hot * .55, pale, np.clip(spark * .95 - .12 + .25 * (ce < .9), 0, 1))
    cv.put(core, c=vein, r=.2 + .2 * spark, h=cv.h + 2.2 * spark, e=vein * (.42 + .5 * spark)[..., None])
    vio = [rgb(46, 20, 96), rgb(108, 56, 196), rgb(172, 112, 246), rgb(240, 216, 255)]
    cya = [rgb(14, 48, 96), rgb(32, 122, 178), rgb(88, 206, 230), rgb(222, 254, 255)]
    where = ((vd < 2.2) & (swell > .25)).astype(np.float32)
    for px, py in scatter(rng, 40, 24, where):
        nx, ny = near(gx, px, py), near(gy, px, py)
        k, big = int(rng.integers(2, 6)), rng.uniform(.5, .8) + .65 * near(swell, px, py)
        base = np.arctan2(ny, nx) + (pi if rng.random() < .5 else 0)
        fan = np.linspace(-.75, .75, k) + rng.normal(0, .12, k)
        cols = cya if near(tone, px, py) + rng.normal(0, .12) > .5 else vio
        z = near(cv.h, px, py)
        for f in sorted(fan, key=lambda f: -abs(f)):   # tall middle crystal last, in front
            l = rng.uniform(19, 27) * big * (1.45 - .8 * abs(f))
            crystal(cv, px - 3 * cos(base), py - 3 * sin(base), base + f, l, l * rng.uniform(.17, .23), cols, .9, z)
    halo = blur(cv.e, 7)
    cv.c = np.clip(cv.c + halo * .55, 0, 1)      # glow spilling on the rock
    cv.e = cv.e + halo * .30 + blur(cv.e, 2) * .15
    return cv, .8


# ---------------------------------------------------------------- 4. oracle tapestry
def tex_oracle_tapestry():
    KU, KV = 3, 2
    wx, wy = X + .8 * noise(51, 3, octaves=2), Y + .8 * noise(52, 3, octaves=2)
    wx, wy = wx + 11, wy + 37                       # keeps motifs off the tile border
    a, b = (KU * wx + KV * wy) / S, (KU * wx - KV * wy) / S
    fa, fb = np.floor(a), np.floor(b)
    af, bf = a - fa - .5, b - fb - .5
    u, v = (af + bf) / (2 * KU) * S, (af - bf) / (2 * KV) * S    # px from lozenge centre
    red = (fa + fb) % 2 == 1
    turn = np.where((fa - fb) % 4 >= 2, -1, 1)
    edge = np.minimum(.5 - np.abs(af), .5 - np.abs(bf)) * S / np.hypot(KU, KV)
    # Embroidery: signed distance, gold and pale thread kept apart.
    m = u * turn
    au, av = np.abs(u), np.abs(v)
    moon = crescent(m + 3, v, 31, 25.5, 12.5, -5)
    moon = np.minimum(moon, np.abs(np.hypot(u, v) - 41) - .9)
    moon_p = np.minimum(star(m - 13, v + 3, 12, 5, 2.7), star(u, av - 60, 9.5, 4, 2.45))
    moon_p = np.minimum(moon_p, np.hypot(au - 53, v) - 3)
    moon = np.minimum(moon, star(u, av - 82, 5, 4, 2.6))
    ang = np.arctan2(v, u)
    ray = np.maximum(np.abs((ang / tau * 24 + .5) % 1 - .5) * tau / 24 * np.hypot(u, v) - .9, np.abs(np.hypot(u, v) - 44) - 5)
    sun = np.minimum(np.maximum(star(u, v, 35, 8, 2.9), 13 - np.hypot(u, v)), ray)
    sun = np.minimum(sun, crescent(u, av - 66, 12, 10, 0, -6))
    sun = np.minimum(sun, np.abs(np.hypot(au - 51, v) - 0) - 2.2)
    sun_p = np.minimum(star(u, v, 11, 4, 2.6), star(u, av - 62, 6, 5, 2.7))
    sun_p = np.minimum(sun_p, np.hypot(u, av - 86) - 2.2)
    gold = np.where(red, sun, moon)
    pale = np.where(red, sun_p, moon_p)
    gold = np.minimum(gold, np.abs(edge - 13.5) - .8)                       # inner cord
    lattice = np.abs(edge) - 4.6
    dash = np.where(np.abs(af) > np.abs(bf), bf, af) * 26
    cable = np.abs((dash + edge * .14) % 1 - .5)                            # twisted braid
    # Studs where the lattice crosses: half a lozenge away along either axis.
    ku, kv = S / (2 * KU), S / (2 * KV)
    sx = np.where(np.hypot(au - ku, v) < np.hypot(u, av - kv), au - ku, u)
    sy = np.where(np.hypot(au - ku, v) < np.hypot(u, av - kv), v, av - kv)
    stud, gem = star(sx, sy, 17, 8, 3.4), star(sx, sy, 8.5, 4, 2.7)
    # Tone-on-tone damask, two leaf lattices that interlock.
    P = 12
    s1 = np.cos(tau * P * wx / S) + np.cos(tau * (P - 4) * wy / S)
    s2 = np.sin(tau * P * wx / S * .5 + 0) * np.sin(tau * (P - 4) * wy / S * .5)
    dam = sst(-.12, .12, np.abs(s2) - .52) + sst(.1, -.1, np.abs(s1 + 1.35) - .22)
    dam = np.clip(dam, 0, 1) * sst(14, 17, edge)
    # Cloth: 128 threads each way, plain weave in the field and twill in the damask.
    T = 128
    i, j = np.floor(X * T / S), np.floor(Y * T / S)
    fx, fy = X * T / S - i - .5, Y * T / S - j - .5
    plain, twill = (i + j) % 2 == 0, (i + j) % 4 < 3
    over = np.where(dam > .5, twill, plain)
    tx, ty = np.cos(pi * fx), np.cos(pi * fy)
    hw = np.where(over, tx * (.55 + .45 * ty), ty * (.55 + .45 * tx))
    rng = np.random.default_rng(53)
    slub = np.where(over, rng.normal(0, 1, T)[i.astype(int) % T], rng.normal(0, 1, T)[j.astype(int) % T]).astype(np.float32)
    age, stain = noise(54, 4, octaves=4), noise(55, 2, octaves=2)
    tb = .40 + .20 * dam + .05 * slub + .06 * age + .08 * (over - .5)
    blue = ramp(tb, rgb(13, 14, 42), rgb(26, 30, 80), rgb(48, 56, 122), rgb(88, 98, 170))
    wine = ramp(tb, rgb(40, 8, 26), rgb(86, 20, 48), rgb(130, 38, 68), rgb(178, 76, 98))
    col = mix(blue, wine, red.astype(np.float32)) * (.60 + .46 * hw)[..., None]
    col = mix(col, col * rgb(210, 190, 250), sst(.3, 1.8, stain) * .5)
    c = Canvas(col, hw * 1.0 + dam * .7, .88 - .13 * dam)
    def stitch(d, stops, kx, ky, lift, soft=3.5):
        """Raised satin stitch: slanted floss over a padded shape, with a couched outline."""
        ph = (X * kx + Y * ky) / S
        floss = np.abs(ph % 1 - .5) * 2
        pad = 1 - np.exp(-np.maximum(-d, 0) / soft)
        t = .44 + .20 * (floss - .5) + .07 * age + .26 * (pad - .5)
        cc = ramp(t, *stops)
        c.put(aa(d - 2.2) * .62, c=rgb(12, 7, 24))
        c.put(aa(d), c=cc, r=.40 + .1 * floss, h=1.8 + lift * pad + .55 * floss)
    G = (rgb(84, 50, 44), rgb(156, 106, 58), rgb(214, 166, 84), rgb(250, 224, 152))
    W = (rgb(126, 104, 128), rgb(184, 164, 176), rgb(226, 212, 208), rgb(255, 248, 232))
    stitch(gold, G, 118, 92, 2.6)
    stitch(pale, W, 104, -110, 2.4)
    d = lattice
    pad = np.sqrt(np.clip(1 - (edge / 4.9) ** 2, 0, 1))
    c.put(aa(d - 2.4) * .7, c=rgb(12, 7, 24))
    c.put(aa(d), c=ramp(.12 + .52 * pad + .55 * (cable - .22) + .05 * age, *G), r=.42, h=1.5 + 3 * pad + 1.3 * cable)
    stitch(stud, G, 96, 96, 3.4)
    ruby = (rgb(52, 8, 34), rgb(128, 26, 60), rgb(190, 58, 88), rgb(240, 140, 150))
    stitch(gem, ruby, 90, -90, 5)
    c.c = cavity(light(c.c, blur(c.h, .55), .55, hi=(1, .9, .8), ha=.26, la=.42), blur(c.h, .8), 4, .22)
    c.c *= (1 + .05 * stain)[..., None]
    return c, .7


# ---------------------------------------------------------------- 5. Sector Zero obsidian
def tex_sector_zero_obsidian():
    rng = np.random.default_rng(144)
    U, off = 64, (38, 38)
    # Two great tiles on the diagonal, then a quartet and a pair of slabs.
    rects = [(0, 0, 4, 4), (4, 4, 4, 4), (4, 0, 2, 2), (6, 0, 2, 2), (4, 2, 2, 2), (6, 2, 2, 2), (0, 4, 4, 2), (0, 6, 4, 2)]
    x, y = X, Y
    e, sid = np.full((N, N), -1e9, np.float32), np.zeros((N, N), int)
    F = np.full((N, N), 1e3, np.float32)      # etched line art
    B = np.full((N, N), 1e3, np.float32)      # brass inlay
    T = np.full((N, N), 1e3, np.float32)      # circuit traces
    P = np.full((N, N), 1e3, np.float32)      # pads
    D = np.full((N, N), 0., np.float32)       # how live the nearest trace is
    def trace(p, live):
        for (ax, ay), (bx, by) in zip(p, p[1:]):
            mx, my = (ax + bx) / 2, (ay + by) / 2
            at, dx, dy = window(mx, my, max(abs(bx - ax), abs(by - ay)) / 2 + 9)
            d = seg(dx, dy, ax - mx, ay - my, bx - mx, by - my)
            D[at] = np.where(d < T[at], live, D[at])
            T[at] = np.minimum(T[at], d)
    def pad(px, py, live, r=4.2):
        at, dx, dy = window(px, py, 12)
        d = np.abs(np.hypot(dx, dy) - r)
        # Clear the trace out of the ring's eye.
        T[at] = np.where(np.hypot(dx, dy) < r, 1e3, T[at])
        D[at] = np.where(d < np.minimum(T[at], P[at]), live, D[at])
        P[at] = np.minimum(P[at], d)
    def rune(px, py, k, live):
        """Hex-like glyph on a 2x3 lattice: half letter, half logic symbol."""
        r = np.random.default_rng(900 + k)
        n = [(i, j) for j in range(3) for i in range(2)]
        links = [((0, 0), (0, 1)), ((0, 1), (0, 2)), ((1, 0), (1, 1)), ((1, 1), (1, 2)), ((0, 0), (1, 0)), ((0, 2), (1, 2)), ((0, 1), (1, 1)), ((0, 0), (1, 1)), ((0, 2), (1, 1))]
        for q in r.permutation(len(links))[:4]:
            (a, b), (c, d) = links[q]
            trace([(px + (a - .5) * 7, py + (b - 1) * 7), (px + (c - .5) * 7, py + (d - 1) * 7)], live)
    taken = set()
    G = 16
    dirs = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
    def route(x0, y0, x1, y1, start, d, steps, live, ok, tail=None):
        """Walk the 16 px grid in 45 degree turns; stop at a wall or another trace."""
        p, path = start, [start]
        for k in range(steps):
            for turn in ([0, 0, 1, -1] if rng.random() > .35 else [int(rng.choice([1, -1])), 0]):
                nd = (d + turn) % 8
                q = (p[0] + dirs[nd][0], p[1] + dirs[nd][1])
                mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
                if x0 <= q[0] <= x1 and y0 <= q[1] <= y1 and q not in taken and mid not in taken and ok(*q):
                    d, p = nd, q
                    path.append(q); taken.update((q, mid))
                    break
            else: break
        if len(path) < 3: return
        pts = [(a * G + off[0], b * G + off[1]) for a, b in path]
        if tail: pts.insert(0, (tail[0] * G + off[0], tail[1] * G + off[1]))   # plug into the motif
        trace(pts, live)
        pad(*pts[-1], live)
        if not tail: pad(*pts[0], live, 3)
    for i, (rx, ry, rw, rh) in enumerate(rects):
        cx, cy, hw, hh = (rx + rw / 2) * U + off[0], (ry + rh / 2) * U + off[1], rw * U / 2, rh * U / 2
        dx, dy = wrap(x - cx), wrap(y - cy)
        full = np.minimum(hw - np.abs(dx), hh - np.abs(dy))
        m = full > e
        e, sid = np.where(m, full, e), np.where(m, i, sid)
        F = np.where(m, np.minimum(F, np.abs(np.maximum(box(dx, dy, hw - 15, hh - 15), (np.abs(dx) + np.abs(dy) - (hw + hh - 30 - 9)) * .707))), F)
        gx0, gy0, gx1, gy1 = rx * 4 + 2, ry * 4 + 2, (rx + rw) * 4 - 2, (ry + rh) * 4 - 2
        gcx, gcy = (rx + rw / 2) * 4, (ry + rh / 2) * 4
        if i == 0:       # the disk: 1.44 MB of forgotten magic
            def cham(px, py, w, h, c): return np.maximum(box(px, py, w, h), (px - py - (w + h - c)) * .707)
            z = .87
            qx, qy = dx / z, dy / z
            B = np.minimum(B, np.abs(cham(qx, qy, 60, 60, 16)) * z - .9)
            B = np.minimum(B, np.abs(box(qx + 4, qy + 38, 33, 21, 2)) * z - .4)
            B = np.minimum(B, np.abs(box(qx - 13, qy + 38, 7, 14, 1)) * z - .2)
            F = np.minimum(F, np.abs(box(qx, qy - 25, 44, 30, 3)) * z)
            for k in range(3): trace([(cx - 28, cy + 10 + 11 * k), (cx + (28, 12, 21)[k], cy + 10 + 11 * k)], .9)
            for k in (-1, 1): F = np.minimum(F, np.abs(box(qx - k * 51, qy - 50, 4, 4)) * z)
            keep = lambda a, b: max(abs(a - gcx), abs(b - gcy)) >= 4
            for sx, sy, d in [(-4, -2, 4), (-4, 0, 4), (-4, 2, 4), (4, -1, 0), (4, 1, 0), (4, 3, 0), (-2, 4, 2), (0, 4, 2), (2, 4, 2), (1, -4, 6), (-1, -4, 6), (-3, -4, 6)]:
                s = (gcx + sx, gcy + sy)
                if s in taken: continue
                taken.add(s)
                route(gx0, gy0, gx1, gy1, s, d, 8, rng.choice([.25, .8, 1.]), keep, (s[0] - dirs[d][0] * .75, s[1] - dirs[d][1] * .75))
        elif i == 1:     # sector wheel
            rr, a = np.hypot(dx, dy), np.arctan2(dy, dx)
            for r, w in ((76, .9), (54, .2)): B = np.minimum(B, np.abs(rr - r) - w)
            F = np.minimum(F, np.abs(rr - 80.5))
            F = np.minimum(F, np.maximum(np.abs((a / tau * 9) % 1 - .5) * tau / 9 * rr, np.abs(rr - 65) - 10))
            B = np.minimum(B, np.abs(star(dx, dy, 48, 6, 3.)) - .3)
            B = np.minimum(B, np.abs(np.hypot(dx, dy) - 15) - .3)
            for k in range(9): rune(cx + 65 * cos(tau * k / 9), cy + 65 * sin(tau * k / 9), k, (.95, .3, .75)[k % 3])
            rune(cx, cy, 44, 1.)
            keep = lambda q, b: np.hypot(q - gcx, b - gcy) >= 5.6
            for k in range(12):
                q = tau * (k + .5) / 12
                s = (round(gcx + 5.7 * cos(q)), round(gcy + 5.7 * sin(q)))
                if s in taken: continue
                taken.add(s)
                route(gx0, gy0, gx1, gy1, s, round(q / (pi / 4)) % 8, 6, rng.choice([.25, .8, 1.]), keep,
                      (gcx + 5.05 * (s[0] - gcx) / np.hypot(s[0] - gcx, s[1] - gcy), gcy + 5.05 * (s[1] - gcy) / np.hypot(s[0] - gcx, s[1] - gcy)))
        elif rw == 2:    # key tiles
            B = np.minimum(B, np.abs(star(dx, dy, 25, 4, 4) if i % 2 else np.hypot(dx, dy) - 18) - .4)
            rune(cx, cy, i * 7, 1.)
            for sx, sy, d in ((-2, -2, 0), (2, -2, 2), (2, 2, 4), (-2, 2, 6)):
                s = (gcx + sx, gcy + sy)
                taken.add(s)
                route(gx0, gy0, gx1, gy1, s, d, 3, rng.choice([.25, .7, .9]), lambda a, b, c=(gcx, gcy): max(abs(a - c[0]), abs(b - c[1])) >= 2)
        else:            # bus slabs: parallel lanes around a chip
            B = np.minimum(B, np.abs(box(dx, dy, 25, 17, 2)) - .5)
            for k in range(-2, 3):
                for q in (-1, 1): F = np.minimum(F, np.abs(box(dx - k * 9, dy - q * 21, 1.6, 2.4)))
            rune(cx - 9, cy, 60 + i, 1.); rune(cx + 9, cy, 70 + i, 1.)
            for sx, d in ((-2, 4), (2, 0)):
                for sy in (-1, 0, 1):
                    s = (gcx + sx, gcy + sy)
                    taken.add(s)
                    route(gx0, gy0, gx1, gy1, s, d, 8, rng.choice([.25, .8, 1.]), lambda a, b, c=(gcx, gcy): max(abs(a - c[0]) - 1, abs(b - c[1])) >= 1,
                          (gcx + sx * .82, gcy + sy))
    broad, fine, flow = noise(61, 5, octaves=5, gain=.6), noise(62, 40, octaves=3), noise(63, 3, octaves=3)
    ds = e - 5
    tone = np.array([.0, .06, .10, -.04, -.02, .08, .05, -.05], np.float32)[sid]
    # Conchoidal ripples, the way volcanic glass breaks, worn back to a matte skin.
    rip = np.sin(flow * 9 + broad * .9) * sst(.0, 1.3, noise(64, 4, octaves=2))
    t = .40 + tone + .065 * broad + .075 * rip + .025 * fine
    col = painterly(ramp(t, rgb(14, 12, 28), rgb(27, 24, 50), rgb(44, 40, 78), rgb(72, 68, 116)), 4)
    h = 5 * (1 - np.exp(-np.maximum(ds, 0) / 3.2)) + .22 * broad + .3 * rip
    cv = Canvas(col, h, .66 + .05 * broad - .06 * rip)
    cv.c = mix(cv.c, 1 - (1 - cv.c) * .84, np.exp(-((ds - 2.6) / 1.5) ** 2) * (.45 + .3 * np.tanh(broad)))
    cv.c = light(cv.c, blur(cv.h, .6), .7, ha=.34, la=.6)
    # Etching and inlay.
    cv.put(aa(F - .9) * .65, c=rgb(74, 72, 122), r=.8)
    cv.h -= aa(F - 1.1) * 1.1
    brass = lambda t: ramp(t, rgb(62, 40, 40), rgb(130, 90, 54), rgb(190, 146, 76), rgb(246, 214, 136))
    cv.put(aa(B - 1.6) * .8, c=rgb(10, 8, 20))
    cv.put(aa(B - .4), c=brass(.62 + .10 * broad + .08 * fine), r=.34)
    cv.h += aa(B - .4) * .9
    # Raised brass trim along every tile edge.
    ae = np.abs(e)
    cv.put(sst(6.8, 4.8, ae), c=rgb(8, 6, 18), r=.85, h=-1.5)
    prof = np.clip((4.2 - ae) / 1.8, 0, 1)
    gx, gy = slope(blur(prof * 3, .5), 1)
    tm = .60 + .26 * (gx * .55 + gy * .85) + .035 * broad + .03 * fine - .26 * np.exp(-(ae / .8) ** 2)
    cv.put(aa(ae - 4.2), c=brass(tm), r=.33 + .07 * np.clip(broad, -1, 1), h=1.5 + 3 * prof - .9 * np.exp(-(ae / .8) ** 2))
    for rx, ry, *_ in rects:
        px, py = rx * U + off[0], ry * U + off[1]
        at, dx, dy = window(px, py, 20)
        d = (np.abs(dx) + np.abs(dy) - 13) * .707
        r = np.hypot(dx, dy)
        cv.put(aa(d - 1.8), c=rgb(8, 6, 18), at=at)
        cv.put(aa(d), c=brass(np.clip(.58 - (dx + 1.4 * dy) * .022, 0, 1)), r=.32, h=5 + np.clip(-d, 0, 2), at=at)
        cv.put(aa(r - 5), c=rgb(16, 12, 30), h=4.5, at=at)
        cv.put(aa(r - 3.3), c=rgb(96, 206, 220), r=.2, h=5 + (3.3 - np.minimum(r, 3.3)) * .6, e=rgb(52, 196, 222) * .75, at=at)
    # Traces: dark channel, dim cyan floor, brighter where current runs.
    inside = sst(6, 9, ds)
    L = np.minimum(T, P)
    pulse = np.clip(D * (.78 + .30 * np.tanh(noise(65, 6, octaves=2))), 0, 1)
    ch = aa(L - 2.1) * inside
    cv.put(ch * .85, c=rgb(9, 9, 22), r=.7)
    cv.h -= ch * 1.4
    core = aa(L - .95) * inside
    cv.put(core, c=mix(rgb(34, 74, 100), rgb(110, 220, 232), pulse), r=.35)
    glow = core * (.10 + .80 * pulse)
    cv.e = cv.e + glow[..., None] * rgb(58, 214, 236)
    halo = blur(cv.e, 3.5)
    cv.c = np.clip(cv.c + halo * .35, 0, 1)
    cv.e = cv.e + halo * .42
    return cv, .9


# ---------------------------------------------------------------- 6. glow-moss bark
def tex_glow_moss_bark():
    rng = np.random.default_rng(606)
    sway, wob = noise(71, 1.6, 1.2, octaves=2), noise(72, 7, 3, octaves=3)
    x, y = X + 13 * sway + 3.2 * wob, Y + 7 * noise(73, 4, octaves=2)
    knots = [(148, 170, 27), (392, 402, 34), (330, 92, 15)]
    ring, eye = np.full((N, N), 1e3, np.float32), np.zeros((N, N), np.float32)
    for kx, ky, kr in knots:       # grain parts and flows round each knot
        dx, dy = wrap(X - kx), wrap(Y - ky)
        r = np.hypot(dx, dy * .74)
        x = x - np.sign(dx) * kr * 1.05 * np.exp(-(np.abs(dx) / (kr * 1.7))) * np.exp(-(dy / (kr * 2.1)) ** 2)
        ring = np.minimum(ring, (r + 1.6 * wob) / kr)
    i1, e1, dx1, _ = voronoi(9, 3, 74, x, y, .9, .24)
    i2, e2, dx2, _ = voronoi(21, 8, 75, x + 3 * wob, y, .9, .28)
    fib = sample(noise(76, 62, 5, octaves=3, gain=.6), x, y)
    strand = sample(noise(77, 26, 3, octaves=2), x, y)
    chip = noise(78, 16, 9, octaves=3)
    e1, e2 = e1 + .9 * chip, e2 + .5 * chip
    ridge = 1 - np.exp(-np.maximum(e1, 0) / 8.5)
    plate = 1 - np.exp(-np.maximum(e2, 0) / 3.2)
    lift = np.random.default_rng(79).normal(0, 1, 27).astype(np.float32)[i1]
    lift2 = np.random.default_rng(80).normal(0, 1, 168).astype(np.float32)[i2]
    h = 13 * ridge + 3.8 * plate * ridge + .75 * strand + .55 * fib + .9 * lift2
    t = .10 + .34 * ridge + .13 * plate + .055 * strand + .05 * fib + .035 * lift + .045 * lift2
    # Knots: stacked growth rings around a dark hollow.
    kn = sst(1.32, 1.0, ring)
    rings = np.sin(ring * 21) * sst(.25, .45, ring)
    lip = np.exp(-((ring - .92) / .2) ** 2)
    hk = 10 + 7 * lip - 12 * sst(.48, .12, ring) + 1.1 * rings
    h = mix(h, hk, kn)
    t = mix(t, .32 + .22 * lip + .13 * rings - .40 * sst(.52, .2, ring) + .04 * fib, kn)
    col = ramp(t, rgb(24, 13, 30), rgb(62, 36, 54), rgb(108, 68, 80), rgb(156, 110, 110), rgb(204, 162, 146))
    col = mix(col, col * rgb(214, 220, 280), sst(.2, 1.6, noise(81, 3, octaves=2)) * .6)
    col = painterly(col, 2.6)
    col *= (1 + .06 * fib + .05 * strand)[..., None]
    cv = Canvas(col, h, .90 - .10 * ridge + .03 * fib)
    cv.c = light(cv.c, blur(cv.h, .5), .42, hi=(1, .86, .86), ha=.32, la=.52)
    cv.c = cavity(cv.c, cv.h, 7, .10, (.30, .18, .40))
    # Moss threads the furrows as a web and swells into cushions.
    patch = noise(82, 3, 2.4, octaves=3)
    web = np.exp(-np.maximum(e1, 0) / 6.5) * 1.05
    mk = sst(.38, 1.0, .46 * patch + web * sst(-1.7, .1, patch) + .13 * chip) * (1 - .9 * sst(1.0, .7, ring))
    cv.h = mix(cv.h, blur(cv.h, 5) + 2, mk * .75)
    moss(cv, mk, rng, 7600, rgb(12, 36, 40), rgb(32, 104, 72), rgb(134, 204, 108), (1.8, 5), 3.4)
    cv.c = cavity(cv.c, blur(cv.h, 1), 6, .07, (.24, .34, .46))
    # Spores: mostly on moss, a few adrift on bare wood.
    keep = np.clip(sst(.35, .8, mk) + .05, 0, 1)
    for k, (px, py) in enumerate(scatter(rng, 105, 13, keep)):
        r = rng.choice([1.3, 1.7, 2.4, 3.2], p=[.34, .34, .22, .10])
        at, dx, dy = window(px, py, r * 5 + 3)
        d = np.hypot(dx, dy)
        halo = np.exp(-(d / (r * 2.1)) ** 2)
        g = rgb(40, 226, 196) if k % 4 else rgb(96, 240, 230)
        cv.put(halo * .34, c=g * .8, at=at)
        cv.put(aa(d - r), c=mix(g, rgb(226, 255, 244), np.clip(1.15 - d / r, 0, 1)), r=.35, h=cv.h[at] + 1.2, at=at)
        cv.e[at] = np.maximum(cv.e[at], (np.maximum(aa(d - r), halo * .34))[..., None] * mix(g, rgb(200, 255, 240), np.clip(1 - d / r, 0, 1) * .8))
    return cv, .62


SETS = {f.__name__: f for f in (tex_runic_flagstone, tex_starlit_heather, tex_amethyst_vein_rock,
                                tex_oracle_tapestry, tex_sector_zero_obsidian, tex_glow_moss_bark)}
GLOWS = ('tex_runic_flagstone', 'tex_amethyst_vein_rock', 'tex_sector_zero_obsidian', 'tex_glow_moss_bark')


# ---------------------------------------------------------------- output
def down(a): return a.reshape(S, SS, S, SS, *a.shape[2:]).mean((1, 3))


def write_png(path, a, palette=None):
    kind = 3 if palette is not None else 0 if a.ndim == 2 else 2
    raw = a.reshape(S, -1)
    if kind == 3: rows = np.hstack([np.zeros((S, 1), np.uint8), raw])
    else:         # per-row Up or Paeth-free Sub filter, whichever is flatter
        bpp = 1 if kind == 0 else 3
        z = raw.astype(np.int16)
        up = (z - np.vstack([np.zeros_like(z[:1]), z[:-1]])).astype(np.uint8)
        sub = (z - np.hstack([np.zeros_like(z[:, :bpp]), z[:, :-bpp]])).astype(np.uint8)
        cost = [np.abs(f.astype(np.int8).astype(int)).sum(1) for f in (sub, up)]
        pick = cost[1] < cost[0]
        rows = np.hstack([np.where(pick, 2, 1).astype(np.uint8)[:, None], np.where(pick[:, None], up, sub)])
    def chunk(k, d): return struct.pack('>I', len(d)) + k + d + struct.pack('>I', zlib.crc32(k + d))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', S, S, 8, kind, 0, 0, 0))
                     + (chunk(b'PLTE', palette.tobytes()) if kind == 3 else b'')
                     + chunk(b'IDAT', zlib.compress(rows.tobytes(), 9)) + chunk(b'IEND', b''))


def index256(a):
    """256-colour palette by weighted k-means over binned colours."""
    px = a.reshape(-1, 3).astype(np.float32)
    key = (a.reshape(-1, 3) >> 2).astype(int) @ np.array([4096, 64, 1])
    _, inv, n = np.unique(key, return_inverse=True, return_counts=True)
    pts = np.stack([np.bincount(inv, px[:, c]) / n for c in range(3)], 1).astype(np.float32)
    w = n.astype(np.float32) ** .7
    rng = np.random.default_rng(9)
    C = pts[rng.choice(len(pts), min(256, len(pts)), replace=False, p=w / w.sum())]
    def nearest(p):
        return np.concatenate([((q[:, None] - C[None]) ** 2).sum(-1).argmin(1) for q in np.array_split(p, max(1, len(p) // 4096))])
    for _ in range(14):
        k = nearest(pts)
        tot = np.bincount(k, w, len(C))
        new = np.stack([np.bincount(k, w * pts[:, c], len(C)) for c in range(3)], 1) / np.maximum(tot, 1e-6)[:, None]
        far = ((pts - C[k]) ** 2).sum(1) * w
        C = np.where(tot[:, None] > 0, new, pts[np.argsort(-far)[:len(C)]] if len(pts) >= len(C) else C).astype(np.float32)
    C = np.clip(np.round(C), 0, 255)
    return nearest(px).astype(np.uint8).reshape(S, S), C.astype(np.uint8)


def seam(a):
    """Steps across the wrap against every interior step, for value and for slope.
    1.0 is the busiest interior line. On an even texture a wrap line can be the busiest of
    the 512 by chance, so the gate sits a little above 1; check_textures_v4.gd measures
    what a real cut scores for comparison."""
    a = a.astype(np.float32).reshape(S, S, -1)
    worst = 0
    for ax in (0, 1):
        d1 = np.roll(a, -1, ax) - a
        d2 = np.roll(a, -1, ax) - 2 * a + np.roll(a, 1, ax)
        for d, wrapped in ((d1, [S - 1]), (d2, [0, S - 1])):
            line = np.sqrt((d ** 2).mean(axis=(1 - ax, 2)))
            worst = max(worst, line[wrapped].max() / np.delete(line, wrapped).max())
    return worst


def build(name):
    t0 = time.time()
    cv, k = SETS[name]()
    h = down(cv.h)
    gx, gy = slope(h, .5 * k)
    gx, gy = [2.2 * np.tanh(g / 2.2) for g in (gx, gy)]     # stop stamp edges turning into spikes
    l = np.sqrt(gx * gx + gy * gy + 1)
    to8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
    maps = {'albedo': to8(down(np.clip(cv.c, 0, 1))), 'normal': to8(np.stack([-gx / l, gy / l, 1 / l], -1) * .5 + .5),
            'roughness': to8(down(np.clip(cv.r, .04, 1)))}
    if name in GLOWS: maps['emissive'] = to8(down(np.clip(cv.e, 0, 1)))
    OUT.mkdir(parents=True, exist_ok=True)
    for kind, a in maps.items():
        path = OUT / f'{name}_{kind}.png'
        if kind in ('albedo', 'emissive'):
            idx, pal = index256(a)
            write_png(path, idx, pal)
            a = pal[idx]
        else: write_png(path, a)
        q = seam(a)
        assert q <= 1.1, f'SEAM {path.name}: {q:.2f}'
        print(f'MAP {path.name:42} seam {q:.2f}  mean {np.round(a.reshape(S * S, -1).mean(0)).astype(int).tolist()}  {path.stat().st_size // 1024} KB')
    print(f'BUILT {name} in {time.time() - t0:.1f}s', flush=True)


# ---------------------------------------------------------------- Cycles sheet
LABELS = {'tex_runic_flagstone': 'Runic Flagstone', 'tex_starlit_heather': 'Starlit Heather', 'tex_amethyst_vein_rock': 'Amethyst Vein Rock',
          'tex_oracle_tapestry': 'Oracle Tapestry', 'tex_sector_zero_obsidian': 'Sector Zero Obsidian', 'tex_glow_moss_bark': 'Glow-Moss Bark'}


def sheet():
    import bpy
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.refresh_devices()
    for d in prefs.devices: d.use = d.type == 'OPTIX'
    assert any(d.use for d in prefs.devices), 'no OPTIX device'
    sc.cycles.device, sc.cycles.samples = 'GPU', 192
    sc.cycles.use_denoising, sc.cycles.denoiser = True, 'OPTIX'
    sc.cycles.sample_clamp_indirect = 4
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = .35
    sc.world = bpy.data.worlds.new('Twilight')
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get('Background')
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.30, .28, .62, 1), .5

    def add(name, data, loc=(0, 0, 0), mat=None):
        o = bpy.data.objects.new(name, data)
        sc.collection.objects.link(o)
        o.location = loc
        if mat: data.materials.append(mat)
        return o

    def plain(name, col, rough, emit=0):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes['Principled BSDF']
        p.inputs['Base Color'].default_value = (*col, 1)
        p.inputs['Roughness'].default_value = rough
        if emit: p.inputs['Emission Color'].default_value, p.inputs['Emission Strength'].default_value = (*col, 1), emit
        return m

    def textured(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        p = nt.nodes['Principled BSDF']
        def img(kind, data):
            n = nt.nodes.new('ShaderNodeTexImage')
            n.image = bpy.data.images.load(str(OUT / f'{name}_{kind}.png'))
            if data: n.image.colorspace_settings.name = 'Non-Color'
            return n.outputs['Color']
        nt.links.new(img('albedo', False), p.inputs['Base Color'])
        nt.links.new(img('roughness', True), p.inputs['Roughness'])
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nt.links.new(img('normal', True), nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
        if name in GLOWS:
            nt.links.new(img('emissive', False), p.inputs['Emission Color'])
            p.inputs['Emission Strength'].default_value = 1.6
        return m

    def ball(name, r, seg=48):
        """Cube sphere, one tile per face: no poles, and the four side faces join seamlessly."""
        V, F, UV = [], [], []
        for n, a, b in (((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),
                        ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (1, 0, 0), (0, -1, 0))):
            base = len(V)
            n, a, b = Vector(n), Vector(a), Vector(b)
            for j in range(seg + 1):
                for i in range(seg + 1):
                    s, t = np.tan((i / seg - .5) * pi / 2), np.tan((j / seg - .5) * pi / 2)
                    V.append((n + a * s + b * t).normalized() * r)
            for j in range(seg):
                for i in range(seg):
                    k = base + j * (seg + 1) + i
                    F.append((k, k + 1, k + seg + 2, k + seg + 1))
                    UV += [(i / seg, j / seg), ((i + 1) / seg, j / seg), ((i + 1) / seg, (j + 1) / seg), (i / seg, (j + 1) / seg)]
        me = bpy.data.meshes.new(name)
        me.from_pydata(V, [], F)
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for p in UV for c in p])
        me.shade_smooth()
        me.normals_split_custom_set_from_vertices([Vector(v).normalized() for v in V])
        return me

    def slab(name, w, h, tiles):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)])
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', [0, 0, tiles * w / h, 0, tiles * w / h, tiles, 0, tiles])
        return me

    def block(name, sx, sy, sz, loc, mat, bevel=.03):
        me = bpy.data.meshes.new(name)
        c = [(x * sx / 2, y * sy / 2, z * sz) for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
        me.from_pydata(c, [], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])
        o = add(name, me, loc, mat)
        mod = o.modifiers.new('Bevel', 'BEVEL')
        mod.width, mod.segments = bevel, 3
        return o

    stage, frame = plain('Stage', (.050, .040, .105), .55), plain('Frame', (.020, .016, .045), .4)
    ink = plain('Label', (.86, .80, 1.), .6, .55)
    # Two steps: front row on the floor, back row one tier up.
    TIER = 2.72
    block('Floor', 40, 20, .2, (0, -6, -.2), stage)
    block('Riser', 40, 6, TIER, (0, 4.2, 0), stage, .05)
    block('Wall', 40, .2, 14, (0, 4.6, 0), stage)
    for k, name in enumerate(SETS):
        mat = textured(name)
        x, y, z = (k % 3 - 1) * 4.55, (1.9, -.35)[k // 3], (TIER, 0)[k // 3]
        block('Back', 2.32, .08, 2.32, (x + .92, y + .58, z), frame, .02)
        add('Swatch', slab('Swatch', 2.2, 2.2, 2), (x + .92, y + .535, z + .06), mat)
        b = add('Ball', ball('Ball', .97), (x - 1.12, y - .05, z + .97), mat)
        b.rotation_euler = (.20, 0, .42)
        cu = bpy.data.curves.new('Label', 'FONT')
        cu.body, cu.size, cu.align_x, cu.extrude = LABELS[name], .235, 'CENTER', .004
        t = add('Label', cu, (x, y - (.62 if k < 3 else 1.42), z + .02), ink)
        t.rotation_euler = (pi / 2 if k < 3 else .62, 0, 0)
        if k < 3: t.location = (x, 1.185, TIER - .36)

    def lamp(pos, target, power, col, size):
        d = bpy.data.lights.new('Lamp', 'AREA')
        d.energy, d.color, d.shape, d.size = power, col, 'DISK', size
        o = add('Lamp', d, pos)
        o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()
    lamp((-7, -9, 9), (0, 0, 2), 1500, (1, .84, .70), 3.2)
    lamp((9, -8, 5), (0, 0, 2), 520, (.46, .58, 1), 5)
    lamp((0, 1, 11), (0, 1, 2), 420, (.62, .50, 1), 5)
    cam = bpy.data.cameras.new('Cam')
    cam.lens = 70
    o = add('Cam', cam, (0, -26.5, 5.6))
    o.rotation_euler = (Vector((0, 0, 2.30)) - o.location).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = o
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1600, 900, 100
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = str(SHEET)
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print('RENDERED', SHEET, sc.cycles.device)


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [] if 'bpy' in sys.modules else sys.argv[1:]
    if not args or args[0] == 'maps':
        for n in args[1:] or SETS: build(n)
    if not args or args[0] == 'sheet': sheet()
