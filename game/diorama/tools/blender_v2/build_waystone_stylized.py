"""Builds waystone_gateway.glb, the look-dev v2 (stylized painterly) extraction gateway.

One file, two halves. Under ordinary Python (`python build_waystone_stylized.py`) it
paints the 512x512 textures with NumPy and Pillow. Under Blender it runs that half
first, then models, exports and renders the four preview panels, which
stitch_waystone_v2.py joins into one sheet.

All geometry is written in Godot axes: x right, y up, z towards the viewer. Only
to_blender() knows about Blender's Z-up; the glTF exporter turns it back.
"""

import math
import os
import random
import sys
import traceback

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT_DIR = os.path.join(ROOT, "assets", "lookdev_v2")
TEX_DIR = os.path.join(OUT_DIR, "textures")
TOOL_DIR = os.path.join(ROOT, "tools", "blender_v2")
REPORT = os.path.join(TOOL_DIR, "waystone_v2_report.txt")
GLB = os.path.join(OUT_DIR, "waystone_gateway.glb")
N = 512


# --- The gateway's measurements (metres) --------------------------------------
GROUND = -0.25
A = 1.0                                   # half the opening
SPRING = 2.02                             # where the pillars end and the arch begins
R0, R1 = 1.90, 2.32                       # arch ring; each arc is struck from the far side
CX = R0 - A                               # how far past the middle that is
DEPTH = 0.33                              # half the arch's thickness
CH, CD = 0.20, 0.05                       # half width and depth of the trace channel
KEY = math.radians(52)                    # the keystone takes over here
HEART = (0.0, 1.72)                       # centre of the veil, x and y
DISC, SEAM1, TOP_R = 1.20, 1.38, 1.52
VEIL_W, VEIL_H = 2.10, 3.60               # what the veil's picture covers

# ==============================================================================
# Textures (ordinary Python)
# ==============================================================================

def rgb(code):
    return np.array([int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def noise(seed, lo, hi, beta=1.6, stretch=(1.0, 1.0)):
    """Tileable noise in 0..1 with detail between `lo` and `hi` cycles per image."""
    rng = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(N) * N * stretch[1], np.fft.fftfreq(N) * N * stretch[0]
    f = np.hypot(*np.meshgrid(fx, fy))
    f[0, 0] = 1
    band = f ** -beta * (f >= lo) * np.exp(-(f / hi) ** 2)
    field = np.fft.ifft2(np.fft.fft2(rng.standard_normal((N, N))) * band).real
    field = (field - field.mean()) / field.std()
    return np.clip(0.5 + field * 0.22, 0, 1)


def blur(img, sigma):
    """Gaussian blur that wraps at the edges, so tiles stay tiles."""
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(N), np.fft.fftfreq(N)))
    k = np.exp(-2 * (math.pi * sigma * f) ** 2)
    if img.ndim == 3:
        return np.stack([np.fft.ifft2(np.fft.fft2(img[..., c]) * k).real for c in range(img.shape[2])], -1)
    return np.fft.ifft2(np.fft.fft2(img) * k).real


def slopes(h):
    return ((np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2)


def cells(seed, count, box=(0, 0, N, N)):
    """Wrapping Voronoi cells: owner, offset from the owner, and the two nearest distances."""
    rng = np.random.default_rng(seed)
    px, py = rng.uniform(box[0], box[2], count), rng.uniform(box[1], box[3], count)
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    d1, d2 = np.full((N, N), 1e9, np.float32), np.full((N, N), 1e9, np.float32)
    own, ox, oy = np.zeros((N, N), int), np.zeros((N, N), np.float32), np.zeros((N, N), np.float32)
    for i in range(count):
        dx = (xx - px[i] + N / 2) % N - N / 2
        dy = (yy - py[i] + N / 2) % N - N / 2
        d = np.hypot(dx, dy)
        near = d < d1
        d2 = np.where(near, d1, np.minimum(d2, d))
        d1 = np.where(near, d, d1)
        own[near], ox[near], oy[near] = i, dx[near], dy[near]
    return own, ox, oy, d1, d2


def ramp(t, stops):
    pos = [s[0] for s in stops]
    cols = np.array([rgb(s[1]) for s in stops])
    return np.stack([np.interp(t, pos, cols[:, c]) for c in range(3)], -1)


def mix(a, b, m):
    return a + (b - a) * (m[..., None] if m.ndim == 2 else m)


class Ink:
    """Line work drawn four times too large, for soft-edged masks."""

    def __init__(self, wrap=False):
        from PIL import Image, ImageDraw
        self.s, self.wrap = 4, wrap
        self.im = Image.new("L", (N * 4, N * 4), 0)
        self.d = ImageDraw.Draw(self.im)

    def _spots(self):
        return [(i * N, j * N) for i in (-1, 0, 1) for j in (-1, 0, 1)] if self.wrap else [(0, 0)]

    def line(self, pts, w, v=255):
        for ox, oy in self._spots():
            q = [((x + ox) * 4, (y + oy) * 4) for x, y in pts]
            self.d.line(q, fill=v, width=max(1, int(w * 4)), joint="curve")
            for x, y in q:
                r = w * 2
                self.d.ellipse([x - r, y - r, x + r, y + r], fill=v)

    def poly(self, pts, v=255):
        for ox, oy in self._spots():
            self.d.polygon([((x + ox) * 4, (y + oy) * 4) for x, y in pts], fill=v)

    def disc(self, x, y, r, v=255):
        for ox, oy in self._spots():
            a, b = (x + ox) * 4, (y + oy) * 4
            self.d.ellipse([a - r * 4, b - r * 4, a + r * 4, b + r * 4], fill=v)

    def ring(self, x, y, r, w, v=255):
        for ox, oy in self._spots():
            a, b, q = (x + ox) * 4, (y + oy) * 4, (r + w / 2) * 4
            self.d.ellipse([a - q, b - q, a + q, b + q], outline=v, width=max(1, int(w * 4)))

    def get(self):
        from PIL import Image
        return np.asarray(self.im.resize((N, N), Image.LANCZOS)).astype(float) / 255


def cracks(seed, count, length, width=1.6):
    """Jagged wandering cracks with a few branches."""
    rng = random.Random(seed)
    ink = Ink(wrap=True)

    def walk(x, y, a, n, w):
        pts = [(x, y)]
        for i in range(n):
            a += rng.gauss(0, 0.45)
            step = rng.uniform(7, 16)
            x, y = x + math.cos(a) * step, y + math.sin(a) * step
            pts.append((x, y))
            if w > 1 and rng.random() < 0.18:
                walk(x, y, a + rng.choice((-1, 1)) * rng.uniform(0.6, 1.2), n // 3, w * 0.6)
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            ink.line([p, q], max(0.5, w * (1 - 0.75 * i / n)))
    for _ in range(count):
        walk(rng.uniform(0, N), rng.uniform(0, N), rng.uniform(0, math.tau), length, width)
    return ink.get()


def paint(guide, seed, angle=None, sizes=(22, 12, 6), strength=0.8):
    """Repaints `guide` with bristly brush strokes, coarse to fine, wrapping at the edges.
    Strokes follow the forms unless an `angle` field is given."""
    rng = np.random.default_rng(seed)
    guide = np.clip(guide, 0, 1)
    if angle is None:
        gx, gy = slopes(blur(guide.mean(-1), 5))
        flow = (noise(seed + 1, 1, 4) - 0.5) * 5
        weight = np.clip(np.hypot(gx, gy) * 160, 0, 1)
        along = np.arctan2(gx, -gy)
        angle = np.arctan2(np.sin(2 * along) * weight + np.sin(2 * flow) * (1 - weight),
                           np.cos(2 * along) * weight + np.cos(2 * flow) * (1 - weight)) / 2
    canvas = blur(guide, 6)
    for size in sizes:
        half = int(size * 1.5)
        yy, xx = np.mgrid[-half:half + 1, -half:half + 1].astype(float)
        stamps = []
        for a in np.arange(24) * math.pi / 24:
            row = []
            for _ in range(3):
                u, v = xx * math.cos(a) + yy * math.sin(a), -xx * math.sin(a) + yy * math.cos(a)
                hair = np.interp(v, np.linspace(-size / 2, size / 2, 9), rng.uniform(0.45, 1, 9))
                ends = np.interp(v, np.linspace(-size / 2, size / 2, 7), rng.uniform(0.75, 1.35, 7)) * size
                row.append(hair * (1 - smooth(0.32, 0.5, np.abs(v) / size)) * (1 - smooth(0.75, 1.0, np.abs(u) / ends)))
            stamps.append(row)
        source = blur(guide, size * 0.16)
        for _ in range(int(N * N / (size * size) * 3.2)):
            x, y = rng.integers(0, N, 2)
            colour = source[y, x]
            # Fine brushes only go where the coarse ones missed something.
            if size < sizes[0] and np.abs(canvas[y, x] - colour).max() < 0.03 and rng.random() < 0.75:
                continue
            stamp = stamps[int(round(angle[y, x] / math.pi * 24)) % 24][rng.integers(3)] * strength
            ix = np.ix_(np.arange(y - half, y + half + 1) % N, np.arange(x - half, x + half + 1) % N)
            colour = colour * (1 + rng.normal(0, 0.045)) + rng.normal(0, 0.007, 3)
            canvas[ix] += (colour - canvas[ix]) * stamp[..., None]
    return np.clip(canvas * 0.8 + guide * 0.2, 0, 1)


STONE = [(0.0, "#1A1230"), (0.2, "#33254F"), (0.4, "#564676"), (0.58, "#7A6899"), (0.76, "#A08FBC"),
         (0.9, "#CBBBDD"), (1.0, "#EADFF0")]


def rock(seed, facets=34, tilt=0.010, crack=7):
    """Height of a chiselled, chipped, cracked stone face."""
    rng = np.random.default_rng(seed)
    own, ox, oy, d1, d2 = cells(seed, facets)
    warp = noise(seed + 5, 2, 30)
    h = rng.uniform(-0.12, 0.12, facets)[own] + rng.normal(0, tilt, facets)[own] * ox * 0.6 \
        + rng.normal(0, tilt, facets)[own] * oy * 0.6
    h = blur(h, 2.2) * 0.75 + (warp - 0.5) * 0.35 + (noise(seed + 6, 12, 90, 1.1) - 0.5) * 0.14
    pits = smooth(0.74, 0.86, noise(seed + 7, 14, 60, 0.7))
    split = cracks(seed + 8, crack, 16, 2.2)
    return h - blur(pits, 1.0) * 0.16 - blur(split, 0.9) * 0.55, split


def shade_stone(h, seed, tone=0.5, moss=0.35):
    """Colours a height field the way a painter would: top light, dark hollows, bright edges."""
    gx, gy = slopes(blur(h, 1.0))
    light = np.clip(gy * 3.2 + gx * 1.8, -0.35, 0.35)
    hollow = np.clip(blur(h, 9) - h, 0, 0.4) * 0.85
    edge = np.clip(blur(h, 0.8) - blur(h, 4), 0, 0.2) * 1.7
    t = tone + light * 0.9 - hollow + edge + (noise(seed + 20, 1, 5) - 0.5) * 0.22
    col = ramp(t, STONE)
    warm, cool = noise(seed + 21, 1, 4), noise(seed + 22, 2, 7)
    col = mix(col, col * np.array([1.07, 0.97, 0.98]), smooth(0.5, 0.8, warm))
    col = mix(col, col * np.array([0.82, 0.97, 1.14]), smooth(0.5, 0.8, cool))
    grown = smooth(0.60, 0.76, noise(seed + 23, 2, 26) + hollow * 0.7) * moss
    col = mix(col, ramp(t, [(0, "#241030"), (0.4, "#4D2442"), (0.7, "#7A2FA8"), (1, "#B968E8")]), grown)
    return col, grown


def orm(rough, metal=None):
    metal = np.zeros((N, N)) if metal is None else metal
    return np.stack([np.ones((N, N)), np.clip(rough, 0.05, 1), np.clip(metal, 0, 1)], -1)


def bumps(h, strength):
    gx, gy = slopes(h)
    n = np.stack([-gx * strength, gy * strength, np.ones((N, N))], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def save(name, img):
    from PIL import Image
    img = np.clip(img, 0, 1)
    mode = "RGBA" if img.shape[2] == 4 else "RGB"
    path = os.path.join(TEX_DIR, f"waystone_{name}.png")
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), mode).save(path, optimize=True)
    print("painted", os.path.basename(path), os.path.getsize(path), flush=True)


GLYPHS = [
    [(1, 0, 1, 4), (1, 0.2, 2, 1.1), (1, 1.5, 2, 2.4)],
    [(0, 0, 0, 4), (0, 0, 2, 1.2), (2, 1.2, 0, 2.3), (0, 2.3, 2, 4)],
    [(0, 4, 1, 0), (1, 0, 2, 4), (0.5, 2.3, 1.5, 2.3)],
    [(0, 0, 2, 0), (2, 0, 0, 4), (0, 4, 2, 4), (0.3, 2, 1.7, 2)],
    [(1, 0, 2, 1.1), (2, 1.1, 1, 2.2), (1, 2.2, 0, 1.1), (0, 1.1, 1, 0), (1, 2.2, 1, 4), (0.2, 3.2, 1.8, 3.2)],
    [(0, 0, 2, 4), (2, 0, 0, 4), (0, 0, 0, 1.2), (2, 2.8, 2, 4)],
    [(0, 0, 0, 4), (2, 0, 2, 4), (0, 1.2, 2, 2.8)],
    [(1, 0, 1, 4), (0, 1, 1, 0), (2, 1, 1, 0), (0, 3, 1, 4), (2, 3, 1, 4)],
]


def glyph(ink, k, cx, cy, size, w, turn=False, v=255):
    for x0, y0, x1, y1 in GLYPHS[k % len(GLYPHS)]:
        a, b = ((x0 - 1) * size / 4, (y0 - 2) * size / 4), ((x1 - 1) * size / 4, (y1 - 2) * size / 4)
        if turn:       # glyph's up runs along +u
            a, b = (-a[1], a[0]), (-b[1], b[0])
        ink.line([(cx + a[0], cy + a[1]), (cx + b[0], cy + b[1])], w, v)


def paint_stone():
    h, split = rock(11)
    col, grown = shade_stone(h, 11, 0.64, 0.45)
    col = mix(col, rgb("#150C28"), blur(split, 0.7) * 0.75)
    save("stone", paint(col, 12))
    save("stone_orm", orm(0.80 - np.clip(h, -0.2, 0.3) * 0.55 + grown * 0.15 + (noise(13, 3, 40) - 0.5) * 0.22))
    save("stone_normal", bumps(blur(h, 0.7), 5.5))


# The carved sheet: two pillar strips of three panels, then four voussoir tiles.
STRIP = 170
PANELS = [0.30, 0.86, 1.36, 1.80]        # the shaft stones' heights, bottom to top


def paint_carved():
    h, split = rock(31, 30, 0.007, 4)
    h *= 0.55
    cut, field = Ink(), Ink()
    span = PANELS[-1] - PANELS[0]
    for s in range(2):
        x0 = s * STRIP
        for p in range(3):
            y1 = N * (1 - (PANELS[p] - PANELS[0]) / span)
            y0 = N * (1 - (PANELS[p + 1] - PANELS[0]) / span)
            l, r, t, b = x0 + 30, x0 + STRIP - 30, y0 + 20, y1 - 20
            c, m = (l + r) / 2, 20
            shape = [(l, t + m), (c - 14, t), (c + 14, t), (r, t + m), (r, b - m), (c + 14, b), (c - 14, b), (l, b - m)]
            field.poly(shape)
            cut.line(shape + shape[:1], 4.5)
            glyph(cut, s * 3 + p, c, (t + b) / 2, (b - t) * 0.60, 8)
            for q in (l - 14, r + 14):    # small tally marks beside the panel
                for k in range(3):
                    cut.line([(q, (t + b) / 2 + (k - 1) * 17 - 4), (q, (t + b) / 2 + (k - 1) * 17 + 4)], 4)
    for k in range(4):
        x0, x1, y0, y1 = 2 * STRIP + 18, N - 14, k * 128 + 18, k * 128 + 110
        c = 12
        shape = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
        field.poly(shape)
        cut.line(shape + shape[:1], 4)
        glyph(cut, k + 4, (x0 + x1) / 2, (y0 + y1) / 2, 84, 8, turn=True)
    cut, field = cut.get(), field.get()
    h = h - blur(cut, 1.3) * 0.62 - blur(field, 2.0) * 0.16
    col, grown = shade_stone(h, 31, 0.66, 0.30)
    col = mix(col, rgb("#1C0F38"), np.clip(blur(cut, 1.0) * 0.80 + blur(split, 0.7) * 0.5, 0, 1))
    save("carved", paint(col, 32, sizes=(16, 9, 4)))
    save("carved_orm", orm(0.76 - np.clip(h, -0.2, 0.3) * 0.5 + cut * 0.15 + (noise(33, 3, 40) - 0.5) * 0.22))
    save("carved_normal", bumps(blur(h, 0.6), 5.5))


def paint_dais():
    """The ritual disc from above. The image spans the disc's full diameter."""
    h, split = rock(51, 60, 0.008, 9)
    h *= 0.6
    c, R = N / 2, N / 2
    yy, xx = np.mgrid[0:N, 0:N] - c + 0.5
    r, a = np.hypot(xx, yy) / R, np.arctan2(yy, xx)
    inlay, seam = Ink(), Ink()

    def at(rad, ang):
        return c + math.cos(ang) * rad * R, c + math.sin(ang) * rad * R

    for q, w in ((0.955, 7), (0.90, 3), (0.60, 3), (0.555, 6)):
        inlay.ring(c, c, q * R, w)
    for k in range(8):                    # moon phases and stars between the rings
        g = k * math.tau / 8 - math.pi / 2
        x, y = at(0.75, g)
        if k % 2 == 0:
            inlay.disc(x, y, 24)
            inlay.disc(*at(0.795, g + 0.045), 19, 0)
        else:
            star = [at_pt for j in range(8) for at_pt in
                    [(x + math.cos(g + j * math.tau / 8) * (22 if j % 2 == 0 else 7),
                      y + math.sin(g + j * math.tau / 8) * (22 if j % 2 == 0 else 7))]]
            inlay.poly(star)
        for d in (-0.2, 0.2):
            inlay.disc(*at(0.75, g + d), 3.5)
    inlay.poly([at(0.50 if j % 2 == 0 else 0.17, j * math.pi / 8 - math.pi / 2) if j % 4 == 0 else
                at(0.33 if j % 2 == 0 else 0.17, j * math.pi / 8 - math.pi / 2) for j in range(16)])
    inlay.disc(c, c, 34, 0)               # the great crescent at the heart
    inlay.disc(c, c, 27)
    inlay.disc(c + 11, c - 6, 21, 0)
    for k in range(8):                    # slab joints, broken at the rings
        g = k * math.tau / 8 + math.tau / 16
        seam.line([at(0.565, g), at(1.02, g)], 4.5)
        seam.line([at(0.17, g), at(0.545, g)], 3)
    rng = random.Random(9)
    for k in range(7):                    # cracks that run in from the rim
        g, q = rng.uniform(0, math.tau), 1.02
        pts = [at(q, g)]
        for _ in range(rng.randint(5, 10)):
            q -= rng.uniform(0.03, 0.08)
            g += rng.gauss(0, 0.05)
            pts.append(at(q, g))
        for i, (p, s) in enumerate(zip(pts, pts[1:])):
            seam.line([p, s], max(1.0, 3.6 - i * 0.35))
    inlay, seam = inlay.get(), seam.get()
    h = h - blur(seam, 1.2) * 0.6 - blur(np.clip(blur(inlay, 1.6) * 1.8, 0, 1) - inlay, 0.6) * 0.45
    col, grown = shade_stone(h, 51, 0.56, 0.35)
    col = mix(col, rgb("#120A24"), blur(seam, 0.8) * 0.85)
    wear = smooth(0.32, 0.55, noise(53, 3, 40))
    pale = ramp(0.45 + (noise(54, 2, 30) - 0.5) * 1.1, [(0, "#8A74C8"), (0.5, "#CDBEF2"), (1, "#FBF4FF")])
    col = mix(col, pale, blur(inlay, 0.5) * (0.72 + 0.28 * wear))
    col = mix(col, col * 0.62, smooth(0.80, 1.0, r) * 0.7)
    save("dais", paint(col, 52, sizes=(14, 8, 4)))
    save("dais_orm", orm(0.76 + (noise(55, 3, 40) - 0.5) * 0.25 - inlay * wear * 0.42, inlay * wear * 0.55))
    save("dais_normal", bumps(blur(h, 0.6), 5))


def paint_overgrowth():
    """Top half: violet moss. Bottom half: gnarled root bark, running along u."""
    own, ox, oy, d1, d2 = cells(71, 330)
    rng = np.random.default_rng(71)
    dome = np.clip(1 - d1 / 24, 0, 1) + rng.uniform(-0.25, 0.25, 330)[own]
    tuft = noise(72, 20, 120, 0.6)
    t = 0.22 + dome * 0.62 - oy * 0.016 + (tuft - 0.5) * 0.5 + (noise(73, 1, 5) - 0.5) * 0.35
    moss = ramp(t, [(0, "#1E0C2A"), (0.25, "#4D2442"), (0.5, "#6A1BB2"), (0.75, "#9E29E8"), (0.95, "#D98BFF")])
    moss = mix(moss, moss * np.array([1.25, 0.95, 0.80]), smooth(0.55, 0.8, noise(74, 1, 6)))
    grain = noise(75, 3, 60, 1.0, (5.0, 1.0))
    ridge = 1 - np.abs(grain - 0.5) * 3.4
    b = 0.34 + ridge * 0.42 + (noise(76, 2, 20) - 0.5) * 0.45
    bark = ramp(b, [(0, "#1B0F20"), (0.3, "#3F2640"), (0.55, "#6B4660"), (0.8, "#9C7488"), (1, "#CFA8B4")])
    bark = mix(bark, rgb("#6A1BB2") * 1.1, smooth(0.62, 0.8, noise(77, 2, 14)) * 0.55)
    low = np.arange(N)[:, None] >= N // 2
    save("overgrowth", np.where(low[..., None], paint(bark, 78, np.zeros((N, N)), (12, 7, 4)), paint(moss, 79, sizes=(11, 7, 4))))
    save("overgrowth_orm", orm(np.where(low, 0.86 - ridge * 0.2, 0.92 - dome * 0.18)))
    save("overgrowth_normal", bumps(np.where(low, blur(ridge, 1.0) * 0.45, blur(dome, 1.0) * 0.8), 5))


def paint_iron():
    own, ox, oy, d1, d2 = cells(91, 150)
    rng = np.random.default_rng(91)
    h = np.minimum(d1 / 26, 1) ** 2 * 0.5 + rng.uniform(-0.08, 0.08, 150)[own]
    h = blur(h, 1.5) + (noise(92, 6, 90, 1.0) - 0.5) * 0.2
    gx, gy = slopes(h)
    t = 0.52 + np.clip(gy * 3 + gx * 2, -0.3, 0.3) + (noise(93, 1, 8) - 0.5) * 0.5 + np.clip(h - blur(h, 5), 0, 1) * 1.1
    col = ramp(t, [(0, "#0E0C18"), (0.3, "#2A2740"), (0.55, "#4A4664"), (0.8, "#8580A4"), (1, "#C9C3E0")])
    rust = smooth(0.62, 0.80, noise(94, 2, 30))
    col = mix(col, ramp(t, [(0, "#2A1210"), (0.5, "#6E3A24"), (1, "#C67A44")]), rust * 0.7)
    save("iron", paint(col, 95, sizes=(12, 7, 4)))
    save("iron_orm", orm(0.46 + rust * 0.35 + (noise(96, 4, 50) - 0.5) * 0.35, 0.50 - rust * 0.4))


def paint_circuit():
    """Left half: the trace channel, tiling up v. Right half, top: the keystone sigil."""
    h, _ = rock(111, 40, 0.007, 0)
    h *= 0.35
    ink = Ink(wrap=False)
    hot = Ink(wrap=False)

    def run(pts, w):
        for k in (-N, 0, N):
            ink.line([(x, y + k) for x, y in pts], w)

    def pad(x, y, r):
        for k in (-N, 0, N):
            ink.ring(x, y + k, r, 4)
            hot.disc(x, y + k, r * 0.36)

    # Everything is mirrored about the spine, where the veil meets the stone.
    for side in (-1, 1):
        def X(q, side=side):
            return 128 + side * q
        run([(X(16), 0), (X(16), N)], 4.5)
        run([(X(96), -20), (X(96), 92), (X(70), 118), (X(70), 208), (X(96), 234), (X(96), 330)], 6)
        pad(X(96), 344, 11)
        run([(X(44), 30), (X(44), 170), (X(44), 170)], 5)
        pad(X(44), 18, 9)
        run([(X(44), 170), (X(16), 198)], 5)
        run([(X(16), 262), (X(48), 294), (X(48), 398), (X(76), 426), (X(76), 440)], 5)
        pad(X(76), 452, 9)
        run([(X(96), 492), (X(48), 470), (X(16), 440)], 5)
        run([(X(70), 160), (X(100), 160)], 4)
        pad(X(108), 160, 6)
        for k in range(4):                # a buried chip's pins
            run([(X(62), 306 + k * 20), (X(78), 306 + k * 20)], 5)
    sx, sy = 384, 128
    ink.ring(sx, sy, 112, 6)
    ink.ring(sx, sy, 98, 2.5)
    for k in range(24):
        g = k * math.tau / 24
        a, b = (100, 110) if k % 2 else (92, 110)
        ink.line([(sx + math.cos(g) * a, sy + math.sin(g) * a), (sx + math.cos(g) * b, sy + math.sin(g) * b)], 3)
    # A square amulet with one clipped corner, a shutter and a label.
    q = 56
    ink.line([(sx - q, sy - q), (sx + q - 16, sy - q), (sx + q, sy - q + 16), (sx + q, sy + q), (sx - q, sy + q), (sx - q, sy - q)], 7)
    ink.line([(sx - 28, sy - q), (sx - 28, sy - 16), (sx + 30, sy - 16), (sx + 30, sy - q)], 5.5)
    hot.poly([(sx + 6, sy - 48), (sx + 20, sy - 48), (sx + 20, sy - 25), (sx + 6, sy - 25)])
    ink.line([(sx - 38, sy + q), (sx - 38, sy + 6), (sx + 38, sy + 6), (sx + 38, sy + q)], 5.5)
    for k in range(3):
        ink.line([(sx - 25, sy + 19 + k * 12), (sx + (25 if k < 2 else 4), sy + 19 + k * 12)], 3.5)
    line, dot = ink.get(), hot.get()
    line = np.clip(line + dot, 0, 1)
    h = h - blur(np.clip(blur(line, 2.5) * 2.2, 0, 1), 1) * 0.5
    col, _ = shade_stone(h, 111, 0.30, 0.0)
    col = mix(col, rgb("#0C2A2A"), blur(line, 1.5) * 0.9)
    save("circuit", paint(col, 112, sizes=(12, 7, 4)))
    pulse = 0.72 + 0.28 * np.sin(np.arange(N) / N * math.tau * 2)[:, None]
    glow = mix(np.zeros((N, N, 3)), rgb("#22B86B"), np.clip(line * pulse + blur(line, 5) * 0.22, 0, 1))
    glow = mix(glow, rgb("#68FFAE"), np.clip(smooth(0.6, 1, blur(line, 1.2)) * pulse * 0.9 + dot, 0, 1))
    save("circuit_emission", glow)


def paint_halo():
    """Top half: the rune band, tiling along u. Bottom half: its plain edges."""
    h, _ = rock(131, 50, 0.007, 3)
    h *= 0.4
    cut = Ink()
    for y in (22, 234):
        cut.line([(0, y), (N, y)], 7)
    for k in range(6):
        x = (k + 0.5) * N / 6
        glyph(cut, k * 3 + 1, x, 128, 112, 10)
        q = (k + 1) * N / 6
        for ox in (0, -N):
            cut.line([(q + ox, 50), (q + ox, 92), (q + ox + 0.1, 92)], 5)
            cut.line([(q + ox, 164), (q + ox, 206)], 5)
            cut.disc(q + ox, 128, 6)
    for y in (330, 440):                  # traces along the edges
        cut.line([(0, y), (170, y), (190, y + 20), (330, y + 20), (350, y), (N, y)], 8)
    cut = cut.get()
    h = h - blur(cut, 1.4) * 0.5
    col, _ = shade_stone(h, 131, 0.42, 0.0)
    col = mix(col * np.array([0.42, 0.50, 0.85]), rgb("#0A2A66"), blur(cut, 1.2) * 0.8)
    save("halo", paint(col, 132, sizes=(12, 7, 4)))
    glow = mix(np.zeros((N, N, 3)), rgb("#24C8FF"), np.clip(cut + blur(cut, 5) * 0.12, 0, 1))
    save("halo_emission", mix(glow, rgb("#8CF0FF"), smooth(0.7, 1.0, blur(cut, 1.5))))


def paint_portal():
    """The veil, laid flat over the opening: x -1.05..1.05 m by y 0..3.6 m."""
    yy, xx = np.mgrid[0:N, 0:N]
    x, y = ((xx + 0.5) / N - 0.5) * VEIL_W, (1 - (yy + 0.5) / N) * VEIL_H
    dx, dy = x - HEART[0], HEART[1] - y
    r, a = np.hypot(dx, dy) / 1.25, np.arctan2(dy, dx)
    turn = 4.4 * np.log(r + 0.16)

    def swirl_noise(seed, lo, hi, k):     # noise dragged round by the spiral
        f = noise(seed, lo, hi)
        u = (np.cos(a + turn) * r * k * N / 2 + N / 2).astype(int) % N
        v = (np.sin(a + turn) * r * k * N / 2 + N / 2).astype(int) % N
        return f[v, u]

    w = (swirl_noise(151, 2, 14, 0.8) - 0.5) * 3.4
    broad = 0.5 + 0.5 * np.cos(3 * (a + turn) + w)
    fine = 0.5 + 0.5 * np.cos(8 * (a + turn * 1.05) + w * 2.4)
    far = smooth(0.9, 2.0, r)
    wisps = (broad ** 1.8 * 0.60 + fine ** 5 * 0.40 * (0.35 + broad)) * (1 - 0.45 * far)
    core = np.exp(-(r / 0.13) ** 2) * 1.0 + np.exp(-(r / 0.34) ** 2) * 0.28
    # How far each point is from the stone, so the veil can fray where it touches.
    side = np.where(y < SPRING, A + CD - np.abs(x), R0 + CD - np.hypot(np.abs(x) + CX, y - SPRING))
    gap = np.minimum(side, y * 0.8) + (noise(153, 4, 30) - 0.5) * 0.16
    rim = 1 - smooth(0.01, 0.17, gap)
    t = 0.06 + wisps * 0.66 + core + rim * 0.62
    col = ramp(t, [(0, "#0C2CB0"), (0.20, "#1448E8"), (0.50, "#1E8CF6"), (0.70, "#24C8FF"), (0.90, "#8CF0FF"), (1.15, "#F2FFFF")])
    along = np.arctan2(dy * VEIL_W, dx * VEIL_H) + math.pi / 2 + 0.6
    col = paint(col, 154, angle=along % math.pi, sizes=(14, 8, 4), strength=0.7)
    # Dark troughs stay thin, so the veil reads as light and not as a painted board.
    dim = 0.55 + 0.45 * np.clip(t * 1.25, 0, 1)
    save("portal_emission", col * dim[..., None])
    alpha = np.clip(0.50 + t * 0.55, 0, 0.96)
    save("portal", np.dstack([col * 0.22, alpha]))


def paint_ember():
    """Left half: flame, base at the bottom. Right half: coals split by heat."""
    v = 1 - np.arange(N)[:, None] / (N - 1) * np.ones((1, N))
    lick = (noise(171, 4, 26, 1.2, (1.0, 3.0)) - 0.5)
    t = v + lick * 0.55
    flame = ramp(t, [(0, "#FFF6C4"), (0.18, "#FFE070"), (0.42, "#FFC828"), (0.68, "#F27410"), (0.92, "#C42C08"), (1.1, "#7A1204")])
    own, ox, oy, d1, d2 = cells(172, 90)
    heat = (1 - smooth(0, 11, d2 - d1)) * 0.95 + (noise(173, 2, 14) - 0.45) * 0.7
    coal = ramp(heat, [(0, "#1C0604"), (0.3, "#5A1206"), (0.55, "#D8480A"), (0.8, "#FFA21E"), (1, "#FFE88A")])
    right = np.arange(N)[None, :] >= N // 2
    save("ember_emission", np.where(right[..., None], paint(coal, 174, sizes=(9, 5, 3)),
                                    paint(flame, 175, np.full((N, N), math.pi / 2), (16, 9, 5))))


def paint_all():
    os.makedirs(TEX_DIR, exist_ok=True)
    for job in (paint_stone, paint_carved, paint_dais, paint_overgrowth, paint_iron, paint_circuit, paint_halo,
                paint_portal, paint_ember):
        job()


# ==============================================================================
# Model (Blender)
# ==============================================================================

try:
    import bmesh
    import bpy
    from mathutils import Matrix, Vector
    from mathutils.bvhtree import BVHTree
except ImportError:
    bpy = None

PANEL_DIR = os.path.join(OUT_DIR, "_waystone_panels")
STONE_M, CARVED, DAIS, GROWTH, IRON = ("Mat_WaystoneStone", "Mat_WaystoneCarved", "Mat_WaystoneDais",
                                       "Mat_WaystoneOvergrowth", "Mat_WaystoneIron")
CIRCUIT, HALO, VEIL, EMBER = "Mat_WaystoneCircuit", "Mat_WaystoneHalo", "Mat_WaystoneVeil", "Mat_WaystoneEmber"
# name: (texture, has orm, has normal, emission texture strength)
MATERIALS = {STONE_M: ("stone", True, True, 0), CARVED: ("carved", True, True, 0), DAIS: ("dais", True, True, 0),
             GROWTH: ("overgrowth", True, True, 0), IRON: ("iron", True, False, 0),
             CIRCUIT: ("circuit", False, False, 3.0), HALO: ("halo", False, False, 1.8),
             VEIL: ("portal", False, False, 1.25), EMBER: (None, False, False, 2.4)}
DENSITY = 0.62                            # stone texture repeats per metre

lines = []


def log(text=""):
    lines.append(str(text))
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def lerp(a, b, t):
    return a + (b - a) * t


def to_blender(p):
    return (p[0], -p[2], p[1])


def srgb(code):
    c = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def spline(pts, n):
    """Catmull-Rom through tuples of any size, n + 1 samples."""
    pts = [tuple(p) for p in pts]
    q = [tuple(2 * a - b for a, b in zip(pts[0], pts[1]))] + pts + [tuple(2 * a - b for a, b in zip(pts[-1], pts[-2]))]
    out = []
    for k in range(n + 1):
        t = k / n * (len(pts) - 1)
        i = min(int(t), len(pts) - 2)
        t -= i
        p0, p1, p2, p3 = q[i:i + 4]
        out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                         for a, b, c, d in zip(p0, p1, p2, p3)))
    return out


def shrink(ring, d):
    """Moves a polygon's sides in by d; the polygon may be concave."""
    n = len(ring)
    area = sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))
    s = 1 if area > 0 else -1
    edges = []
    for i in range(n):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % n]
        size = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / size * s, (bx - ax) / size * s
        edges.append((nx, ny, nx * ax + ny * ay + d))
    out = []
    for i in range(n):
        a, b = edges[i - 1], edges[i]
        det = a[0] * b[1] - a[1] * b[0]
        if abs(det) < 1e-6:
            out.append((ring[i][0] + a[0] * d, ring[i][1] + a[1] * d))
        else:
            out.append(((a[2] * b[1] - a[1] * b[2]) / det, (a[0] * b[2] - a[2] * b[0]) / det))
    return out


class Solid:
    """One stone (or bar, or root): a bmesh plus which faces already have their paint."""

    def __init__(self, mat):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.done = self.bm.faces.layers.int.new("done")
        self.chip_layer = self.bm.faces.layers.int.new("chip")
        self.mat_layer = self.bm.faces.layers.int.new("mat")
        self.mats = [mat]
        self.grid = {}

    def rings(self, rings, caps=(True, True), closed=True):
        """Skins a stack of matching rings. grid[(j, i)] is the face between rings j and
        j + 1 on side i, with its corners in the order a, a+1, b+1, b."""
        rows = [[self.bm.verts.new(p) for p in ring] for ring in rings]
        n = len(rows[0])
        for j in range(len(rows) - 1):
            for i in range(n if closed else n - 1):
                k = (i + 1) % n
                quad = [rows[j][i], rows[j][k], rows[j + 1][k], rows[j + 1][i]]
                self.grid[(j, i)] = (self.bm.faces.new(quad), quad)
        if caps[0]:
            self.bm.faces.new(rows[0][::-1])
        if caps[1]:
            self.bm.faces.new(rows[-1])
        return self

    def hull(self, pts):
        verts = [self.bm.verts.new(p) for p in pts]
        res = bmesh.ops.convex_hull(self.bm, input=verts)
        junk = [v for v in res["geom_interior"] if isinstance(v, bmesh.types.BMVert)]
        bmesh.ops.delete(self.bm, geom=junk, context="VERTS")
        bmesh.ops.dissolve_limit(self.bm, angle_limit=0.05, verts=self.bm.verts, edges=self.bm.edges)
        return self

    def bevel(self, width, segments=1):
        bmesh.ops.bevel(self.bm, geom=list(self.bm.edges), offset=width, segments=segments, affect="EDGES", profile=0.5,
                        clamp_overlap=True)
        return self

    def set_uv(self, key, uvs, mat=None):
        face, quad = self.grid[key]
        for loop in face.loops:
            loop[self.uv].uv = uvs[quad.index(loop.vert)]
        face[self.done] = 1
        if mat:
            if mat not in self.mats:
                self.mats.append(mat)
            face[self.mat_layer] = self.mats.index(mat)

    def chip(self, away, depth):
        """Knocks a flake off whatever sticks out furthest towards `away`."""
        away = Vector(away).normalized()
        reach = max(v.co.dot(away) for v in self.bm.verts)
        geom = list(self.bm.verts) + list(self.bm.edges) + list(self.bm.faces)
        bmesh.ops.bisect_plane(self.bm, geom=geom, plane_co=away * (reach - depth), plane_no=away, clear_outer=True)
        edges = [e for e in self.bm.edges if e.is_boundary]
        before = set(self.bm.faces)
        bmesh.ops.holes_fill(self.bm, edges=edges, sides=0)
        for f in self.bm.faces:
            if f not in before:
                f[self.chip_layer] = 1
        return self

    def move(self, matrix):
        self.bm.transform(matrix)
        return self


class Part:
    """One exported mesh object: triangles with their own normals, colours and paint."""

    def __init__(self, name):
        self.name, self.tris = name, []   # (points, normals, uvs, material, tint, edge)

    def add(self, solid, rng=None, tint=(1, 1, 1), frame=None, facing=None, soft=66, scale=1.0, drop=None):
        """`frame` gives the axes stone texture is laid along; `facing(centre)` the way open
        shells look. Closed shapes sort out their own insides. `drop(face)` picks out faces
        that other stones cover."""
        bm = solid.bm
        bm.normal_update()
        if facing:
            for f in list(bm.faces):
                if f.normal.dot(Vector(facing(f.calc_center_median()))) < 0:
                    f.normal_flip()
        else:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            holes = [e for e in bm.edges if len(e.link_faces) != 2]
            if holes:
                at = holes[0].verts[0].co
                log(f"  open edges: {len(holes)} on {solid.mats[0]} near ({at.x:.2f}, {at.y:.2f}, {at.z:.2f})")
            mid = sum((v.co for v in bm.verts), Vector()) / len(bm.verts)
            if sum((f.calc_center_median() - mid).dot(f.normal) * f.calc_area() for f in bm.faces) < 0:
                bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()
        frame = frame or Matrix.Identity(3)
        hidden = {f for f in bm.faces if drop and drop(f)}
        shift = (rng.random(), rng.random()) if rng else (0, 0)
        for f in bm.faces:
            if f[solid.done]:
                continue
            n = frame @ f.normal
            k = max(range(3), key=lambda i: abs(n[i]))
            for loop in f.loops:
                p = frame @ loop.vert.co
                u, v = ((-p.z * math.copysign(1, n.x), p.y), (p.x, -p.z * math.copysign(1, n.y)), (p.x * math.copysign(1, n.z), p.y))[k]
                loop[solid.uv].uv = (u * DENSITY * scale + shift[0], v * DENSITY * scale + shift[1])
        # A small face beside a big one is a worn edge, and gets the light.
        edge = {f: bool(f[solid.chip_layer]) or
                f.calc_area() < 0.34 * max([g.calc_area() for e in f.edges for g in e.link_faces if g is not f] or [0])
                for f in bm.faces}
        area = {f: f.calc_area() for f in bm.faces}
        limit = math.cos(math.radians(soft))
        bm.verts.index_update()
        for f in bm.faces:
            if f in hidden:
                continue
            normals = []
            for loop in f.loops:
                total = Vector()
                for g in loop.vert.link_faces:
                    if g is f or (not f[solid.chip_layer] and not g[solid.chip_layer] and g.normal.dot(f.normal) > limit):
                        total += g.normal * area[g]
                normals.append(total.normalized() if total.length > 1e-12 else f.normal.copy())
            corners = [(l.vert.co.copy(), n, tuple(l[solid.uv].uv)) for l, n in zip(f.loops, normals)]
            mat = solid.mats[f[solid.mat_layer]]
            for tri in self.split(corners, f.normal):
                if min((tri[i][0] - tri[i - 1][0]).length for i in range(3)) < 2e-4 or \
                        (tri[1][0] - tri[0][0]).cross(tri[2][0] - tri[0][0]).length < 1e-8:
                    continue
                self.tris.append(([c[0] for c in tri], [c[1] for c in tri], [c[2] for c in tri], mat, tint, edge[f]))
        bm.free()

    @staticmethod
    def split(corners, normal):
        if len(corners) == 3:
            return [corners]
        from mathutils.geometry import tessellate_polygon
        out = []
        for t in tessellate_polygon([[c[0] for c in corners]]):
            tri = [corners[i] for i in t]
            if (tri[1][0] - tri[0][0]).cross(tri[2][0] - tri[0][0]).dot(normal) < 0:
                tri.reverse()
            out.append(tri)
        return out

    def build(self, mats, shade=None):
        names = sorted({t[3] for t in self.tris})
        # Godot 4.7.2 switches a material's vertex colours on one surface late, so a mesh's
        # first surface never gets them. Splitting that material over two surfaces lets the
        # second one switch it on for both.
        early = sum(t[3] == names[0] for t in self.tris) // 2 if shade else 0
        if shade:
            names.insert(0, names[0])
        # Weld corners that agree on everything, so the file holds no needless copies.
        index, verts, faces, loops_n, loops_uv, loops_c, slots = {}, [], [], [], [], [], []
        for pts, normals, uvs, mat, tint, edge in self.tris:
            face = []
            for p, n, uv in zip(pts, normals, uvs):
                key = tuple(round(c, 5) for c in p)
                if key not in index:
                    index[key] = len(verts)
                    verts.append(to_blender(p))
                face.append(index[key])
            if len(set(face)) < 3:
                continue
            faces.append(face)
            slot = names.index(mat)
            if shade and slot == 0:
                slot, early = (0, early - 1) if early > 0 else (1, 0)
            slots.append(slot)
            for p, n, uv in zip(pts, normals, uvs):
                loops_n.append(to_blender(n))
                loops_uv.append(uv)
                loops_c.append((*shade(p, n, tint, edge), 1.0) if shade else (1, 1, 1, 1))
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(verts, [], faces)
        for n in names:
            mesh.materials.append(mats[n])
        mesh.polygons.foreach_set("material_index", slots)
        mesh.uv_layers.new(name="UVMap").data.foreach_set("uv", [c for uv in loops_uv for c in uv])
        if shade:
            layer = mesh.color_attributes.new("Shade", "FLOAT_COLOR", "CORNER")
            layer.data.foreach_set("color", [c for col in loops_c for c in col])
            mesh.color_attributes.active_color = layer
        mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
        mesh.normals_split_custom_set(loops_n)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        self.count = len(faces)
        return obj


# --- Building blocks ----------------------------------------------------------

def lathe(mat, profile, sides, at=(0, 0, 0), wobble=None, phase=0.0):
    """Turns (radius, height) pairs about a vertical axis. The ends stay open."""
    s = Solid(mat)
    rings = []
    for r, y in profile:
        rings.append([Vector((at[0] + math.cos(phase + i * math.tau / sides) * r * (wobble(i) if wobble else 1), at[1] + y,
                              at[2] + math.sin(phase + i * math.tau / sides) * r * (wobble(i) if wobble else 1)))
                      for i in range(sides)])
    return s.rings(rings, (False, False))


def tube(mat, path, radii, sides, v=(0.0, 1.0), repeat=1.0, flat=1.0, hint=(0, 1, 0), tip=True):
    """Sweeps a round or flattened bar along a path, u along its length."""
    path = [Vector(p) for p in path]
    s = Solid(mat)
    side = None
    rings, along = [], [0.0]
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        if side is None:
            side = t.cross(Vector(hint))
        side = (side - t * side.dot(t)).normalized()
        up = side.cross(t)
        if i:
            along.append(along[-1] + (p - path[i - 1]).length)
        rings.append([p + side * math.cos(k * math.tau / sides + math.pi / sides) * radii[i] * flat
                      + up * math.sin(k * math.tau / sides + math.pi / sides) * radii[i] for k in range(sides)])
    s.rings(rings, (tip, tip))
    for j in range(len(path) - 1):
        for i in range(sides):
            a, b = lerp(*v, i / sides), lerp(*v, (i + 1) / sides)
            u0, u1 = along[j] * repeat, along[j + 1] * repeat
            s.set_uv((j, i), [(u0, a), (u0, b), (u1, b), (u1, a)])
    if tip:
        for f in s.bm.faces:
            if not f[s.done]:
                f[s.done] = 1
                for k, loop in enumerate(f.loops):
                    loop[s.uv].uv = (k * 0.01, lerp(*v, 0.5))
    return s


def prism(mat, outline, z0, z1, bevel):
    """An outline in x and y, carried through z, with its front and back edges bevelled."""
    inner = shrink(outline, bevel)
    return Solid(mat).rings([[Vector((x, y, z)) for x, y in ring] for ring, z in
                             ((inner, z0), (outline, z0 + bevel), (outline, z1 - bevel), (inner, z1))])


def block(mat, size, rng, bevel, chips=2, taper=0.0, rough=0.15):
    """A rough-cut stone about the origin."""
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    pts = []
    for x in (-1, 1):
        for y in (-1, 1):
            for z in (-1, 1):
                k = 1 - taper * (y + 1) / 2
                pts.append(Vector((x * hx * k, y * hy, z * hz * k)) * rng.uniform(1.05 - rough, 1.05))
    s = Solid(mat).hull(pts).bevel(bevel)
    for _ in range(chips):
        s.chip([rng.choice((-1, 1)) * rng.uniform(0.4, 1) for _ in range(3)], rng.uniform(0.6, 1.5) * bevel + min(size) * 0.05)
    return s


def moss(part, edge, outs, rng, width, drop, up=(0, 1, 0)):
    """A cushion of moss that lies on a ledge and hangs raggedly over its edge."""
    s = Solid(GROWTH)
    up = Vector(up).normalized()
    rows, n = [], len(edge)
    for i, (p, out) in enumerate(zip(edge, outs)):
        p, out = Vector(p), Vector(out).normalized()
        end = 0.25 + 0.75 * math.sin(math.pi * (i + 0.35) / (n - 0.3)) ** 0.6
        w, d = 1.35 * width * end * rng.uniform(0.8, 1.2), 1.35 * drop * end * rng.uniform(0.35, 1.25)
        puff = 0.05 * end * rng.uniform(0.8, 1.4)
        rows.append([p - out * w - up * 0.012, p - out * w * 0.55 + up * puff, p + out * 0.012 + up * puff * 0.7,
                     p + out * (0.014 + puff) - up * d * 0.45, p + out * 0.004 - up * d])
    rows = [[Vector((q.x, max(q.y, GROUND + 0.004), q.z)) for q in row] for row in rows]
    s.rings(rows, (False, False), closed=False)
    along = 0.0
    for j in range(n - 1):
        step = (Vector(edge[j + 1]) - Vector(edge[j])).length * 1.3
        for i in range(4):
            a, b = 0.97 - i * 0.11, 0.97 - (i + 1) * 0.11
            s.set_uv((j, i), [(along, a), (along, b), (along + step, b), (along + step, a)])
        along += step
    middle = sum((Vector(p) for p in edge), Vector()) / n - sum((Vector(o) for o in outs), Vector()).normalized() * 0.15 - up * 0.2
    part.add(s, facing=lambda c: c - middle, soft=80)


# --- The gateway --------------------------------------------------------------

def arch_xy(angle, r, side=1):
    """A point on the arch: `angle` up from the spring line, on the side given."""
    return side * (-CX + r * math.cos(angle)), SPRING + r * math.sin(angle)


def tiers(body, glow, rng):
    """Three steps: a turned disc with a sunken seam, and two rings of separate slabs."""
    n = 36
    top = lathe(STONE_M, [(DISC, 0.0), (DISC + 0.012, -0.045), (SEAM1 - 0.012, -0.045), (SEAM1, 0.0),
                          (TOP_R - 0.03, 0.0), (TOP_R, -0.03), (TOP_R - 0.01, -0.13)], n)
    for i in range(n):                    # the seam's floor belongs to the glow mesh
        top.bm.faces.remove(top.grid.pop((1, i))[0])
    body.add(top, rng, facing=lambda c: Vector((c.x, 0, c.z)).normalized() * (0.4 if c.y < -0.03 and c.length > SEAM1 else 0) + Vector((0, 0.5, 0))
             + (Vector((c.x, 0, c.z)) * (1 if c.length < 1.29 else -1) if DISC - 0.02 < c.length < SEAM1 else Vector()))
    disc = Solid(DAIS)
    rim = [Vector((math.cos(i * math.tau / n) * DISC, 0, math.sin(i * math.tau / n) * DISC)) for i in range(n)]
    face = disc.bm.faces.new([disc.bm.verts.new(p) for p in rim])
    face[disc.done] = 1
    for loop in face.loops:
        loop[disc.uv].uv = (0.5 + loop.vert.co.x / DISC / 2, 0.5 - loop.vert.co.z / DISC / 2)
    body.add(disc, facing=lambda c: (0, 1, 0))
    seam = lathe(CIRCUIT, [(DISC + 0.004, -0.043), (SEAM1 - 0.004, -0.043)], n)
    laps = 7
    for i in range(n):
        a, b = i / n * laps, (i + 1) / n * laps
        seam.set_uv((0, i), [(0.02, a), (0.02, b), (0.48, b), (0.48, a)])
    glow.add(seam, facing=lambda c: (0, 1, 0))

    for r0, r1, y1, y0, count, phase in ((1.46, 1.87, -0.085, -0.20, 9, 0.15), (1.80, 2.20, -0.165, GROUND, 11, 0.31)):
        for k in range(count):
            a0, a1 = phase + k * math.tau / count, phase + (k + 1) * math.tau / count
            sink, push, b = rng.uniform(-0.010, 0.006), rng.uniform(-0.03, 0.0), 0.022
            outer = r1 + push
            ring = [(r0, y0), (outer, y0), (outer, y1 - b + sink), (outer - b, y1 + sink), (r0 + 0.01, y1 + sink)]
            gap = 0.006
            tight = [(r0, y0), (outer - b, y0), (outer - b, y1 - 2 * b + sink), (outer - 2 * b, y1 - b + sink), (r0 + 0.01, y1 - b + sink)]
            stations = [(a0 + gap / r1, tight), (a0 + (gap + b) / r1, ring), ((a0 + a1) / 2, ring),
                        (a1 - (gap + b) / r1, ring), (a1 - gap / r1, tight)]
            slab = Solid(STONE_M).rings([[Vector((math.cos(a) * r, y, math.sin(a) * r)) for r, y in ring] for a, ring in stations])
            if rng.random() < 0.6:
                a = lerp(a0, a1, rng.choice((0.04, 0.96)))
                slab.chip((math.cos(a) + rng.uniform(-0.6, 0.6), rng.uniform(0.6, 1.1), math.sin(a) + rng.uniform(-0.6, 0.6)), rng.uniform(0.03, 0.06))
            tone = rng.uniform(0.80, 1.0)
            body.add(slab, rng, (tone, tone * rng.uniform(0.94, 1), tone), drop=lambda f: f.normal.y < -0.9
                     or f.normal.dot(f.calc_center_median() * Vector((1, 0, 1))) < -0.6 * f.calc_center_median().length)


def pillar_ring(y, x_in, x_out, half, b, side):
    """A pillar's plan at one height, with the trace channel cut in its inner face."""
    floor = A + CD
    pts = [(x_in + b, -half), (x_out - b, -half), (x_out, -half + b), (x_out, half - b), (x_out - b, half),
           (x_in + b, half), (x_in, half - b), (x_in, CH), (floor, CH - 0.015), (floor, -CH + 0.015), (x_in, -CH), (x_in, -half + b)]
    return [Vector((side * x, y, z)) for x, z in pts]


def pillar(body, rng, side):
    frame = None

    def stone(levels, b, tint=1.0, strip=None, chips=()):
        """`levels` are (y, x_in, x_out, half) from the bottom up; the ends get bevels."""
        first, last = levels[0], levels[-1]
        rows = [(first[0], first[1] + b, first[2] - b, first[3] - b)] + \
               [(first[0] + b, *first[1:])] + list(levels[1:-1]) + [(last[0] - b, *last[1:])] + \
               [(last[0], last[1] + b, last[2] - b, last[3] - b)]
        s = Solid(STONE_M).rings([pillar_ring(y, i, o, h, b, side) for y, i, o, h in rows])
        if strip is not None:
            u0, span = strip * STRIP / N, PANELS[-1] - PANELS[0]
            for i, flip in ((4, False), (0, True)):
                f, quad = s.grid[(1, i)]
                xs = [abs(v.co.x) for v in quad]
                lo, hi = min(xs), max(xs)
                uvs = []
                for v in quad:
                    t = (abs(v.co.x) - lo) / (hi - lo)
                    t = t if (side > 0) != flip else 1 - t
                    uvs.append((u0 + (0.03 + 0.94 * t) * STRIP / N, (v.co.y - PANELS[0]) / span))
                s.set_uv((1, i), uvs, CARVED)
        for away, depth in chips:
            s.chip((side * away[0], away[1], away[2]), depth)
        body.add(s, rng, (tint, tint * 0.98, tint), drop=lambda f: f.normal.y < -0.95)

    j = rng.uniform
    stone([(-0.22, 0.89, 1.86, 0.47), (0.17, 0.90, 1.84, 0.46)], 0.03, 0.92,
          chips=[((1, 0.8, 0.9), 0.07), ((0.8, 1, -1), 0.05)])
    stone([(0.17, 0.93, 1.78, 0.43), (0.23, 0.95, 1.74, 0.41), (0.30, 0.98, 1.67, 0.37)], 0.014, 0.88)
    outs = [(1.65, 1.62, 0.355, 0.345), (1.625, 1.59, 0.345, 0.33), (1.60, 1.56, 0.335, 0.315)]
    for k in range(3):
        o0, o1, h0, h1 = outs[k]
        d = j(-0.012, 0.012)
        stone([(PANELS[k], A, o0 + d, h0 + d / 2), (PANELS[k + 1], A, o1 + d, h1 + d / 2)], 0.024, j(0.90, 1.0), strip=(0 if side < 0 else 1),
              chips=[((1, rng.choice((-1, 1)) * j(0.5, 1), rng.choice((-1, 1)) * j(0.6, 1)), j(0.05, 0.085)) for _ in range(2)])
    stone([(1.80, 0.985, 1.57, 0.325), (1.86, 0.97, 1.61, 0.36), (1.90, 0.93, 1.68, 0.42), (2.02, 0.93, 1.68, 0.42)], 0.018, 1.0,
          chips=[((1, 0.7, 1), 0.05), ((1, -0.4, -1), 0.05)])


def voussoirs(body, rng, side):
    count = 6
    for k in range(count):
        a0, a1 = KEY * k / count, KEY * (k + 1) / count
        b, big = 0.022, k % 2 == 1
        out = R1 + (0.075 if big else 0.0) + rng.uniform(-0.012, 0.02)
        half = DEPTH + (0.028 if big else 0.0)
        ring = [(-half + b, R0), (-CH, R0), (-CH + 0.015, R0 + CD), (CH - 0.015, R0 + CD), (CH, R0), (half - b, R0), (half, R0 + b),
                (half, out - b), (half - b, out), (-half + b, out), (-half, out - b), (-half, R0 + b)]
        tight = shrink(ring, b * 0.9)
        # The bevel must not lift the channel floor, or the traces would sink into it.
        tight[2], tight[3] = ring[2], ring[3]
        gap = 0.004
        stations = [(a0 + gap / R0, tight), (a0 + (gap + b) / R0, ring), (a1 - (gap + b) / R0, ring), (a1 - gap / R0, tight)]
        rows = []
        for a, prof in stations:
            rows.append([Vector((*arch_xy(a, r, side), z)) for z, r in prof])
        s = Solid(STONE_M).rings(rows)
        tile = (k + (0 if side > 0 else 2)) % 4
        for i in (6, 10):
            f, quad = s.grid[(1, i)]
            uvs = []
            for v in quad:
                x, y = abs(v.co.x) + CX, v.co.y - SPRING
                t = (math.hypot(x, y) - R0) / (out - R0)
                q = (math.atan2(y, x) - a0) / (a1 - a0)
                q = q if (side > 0) == (i == 6) else 1 - q
                uvs.append(((2 * STRIP + 4 + t * (N - 2 * STRIP - 6)) / N, 1 - (tile + 1 - q) / 4))
            s.set_uv((1, i), uvs, CARVED)
        mid = (a0 + a1) / 2
        radial = Vector((side * math.cos(mid), math.sin(mid), 0))
        along = Vector((-side * math.sin(mid), math.cos(mid), 0))
        for _ in range(rng.choice((1, 2, 2))):
            s.chip(radial + along * rng.choice((-1, 1)) * rng.uniform(0.4, 1) + Vector((0, 0, rng.choice((-1, 1)) * rng.uniform(0.5, 1))), rng.uniform(0.045, 0.08))
        tone = rng.uniform(0.88, 1.0)
        body.add(s, rng, (tone, tone * rng.uniform(0.95, 1), tone), Matrix((along, radial, (0, 0, 1))))
        if k in (1, 3, 5):                # crockets climbing the arch's back
            thorn = [(-0.10, -0.03), (0.10, -0.03), (0.115, 0.07), (0.17, 0.175), (0.05, 0.13), (-0.055, 0.06)]
            crocket = prism(STONE_M, thorn, -0.10, 0.10, 0.022)
            x, y = arch_xy(mid, out - 0.01, side)
            crocket.move(Matrix((along, radial, (0, 0, 1))).transposed().to_4x4())
            crocket.move(Matrix.Translation((x, y, 0)))
            body.add(crocket, rng, (0.95, 0.92, 0.95))


def keystone(body, glow, rng):
    x0, y0 = arch_xy(KEY, R0 - 0.02)
    x1, y1 = arch_xy(KEY, R1 + 0.05)
    x0, x1 = x0 - 0.006, x1 - 0.006
    right = [(0.10, y0 - 0.10), (x0, y0), (x1, y1), (x1 - 0.06, y1 + 0.10), (0.30, 4.13), (0.21, 4.33), (0.115, 4.36)]
    crest = [(0, y0 - 0.16)] + right + [(0, 4.50)] + [(-x, y) for x, y in right[::-1]]
    back = prism(STONE_M, crest, -0.36, 0.36, 0.028)
    for side in (-1, 1):
        back.chip((side, 0.75, 0.9 * side), 0.05)
    body.add(back, rng, (0.92, 0.90, 0.95))
    r = [(0.075, y0 - 0.055), (x0 - 0.05, y0 + 0.02), (x1 - 0.11, y1), (x1 - 0.17, y1 + 0.05), (0.21, 4.08), (0.12, 4.25)]
    front = prism(STONE_M, [(0, y0 - 0.10)] + r + [(0, 4.37)] + [(-x, y) for x, y in r[::-1]], -0.43, 0.43, 0.034)
    front.chip((0.9, 0.6, 1), 0.03)
    body.add(front, rng, (1, 0.98, 1))
    # A turned boss on either face holds the sigil.
    n = 12
    for z in (-1, 1):
        at = Vector((0, 3.83, z * 0.42))
        rows = [[at + Vector((math.cos(i * math.tau / n) * q, math.sin(i * math.tau / n) * q, z * d)) for i in range(n)]
                for q, d in ((0.265, 0.0), (0.25, 0.055), (0.205, 0.062), (0.185, 0.024))]
        boss = Solid(STONE_M).rings(rows, (False, False))
        body.add(boss, rng, (1, 0.96, 1), facing=lambda c, at=at, z=z: Vector((0, 0, z * 0.6)) + (c - at) * (6 if (c - at).to_2d().length > 0.24 else -6 if (c - at).to_2d().length < 0.2 else 0))
        plate = Solid(CIRCUIT)
        face = plate.bm.faces.new([plate.bm.verts.new(p + Vector((0, 0, z * 0.002))) for p in rows[-1]])
        face[plate.done] = 1
        for loop in face.loops:
            d = (loop.vert.co - at) / 0.185
            loop[plate.uv].uv = (0.75 + z * d.x * 0.235, 0.75 + d.y * 0.235)
        glow.add(plate, facing=lambda c, z=z: (0, 0, z))


def shards(body, glow, rng):
    """Capstones that broke loose long ago and never came down."""
    #        x      y     z     size                 turn (degrees)      split
    spots = [(1.74, 3.42, 0.02, (0.36, 0.44, 0.40), (12, 24, -28), True),
             (1.36, 4.02, -0.10, (0.24, 0.30, 0.26), (-18, 40, -36), False),
             (1.98, 2.88, 0.12, (0.17, 0.24, 0.17), (20, -15, 18), False),
             (-1.70, 3.58, -0.04, (0.34, 0.46, 0.36), (-10, -30, 32), True),
             (-1.99, 3.04, 0.14, (0.20, 0.27, 0.20), (16, 30, 12), False),
             (-1.30, 4.13, 0.10, (0.19, 0.25, 0.20), (25, -20, 40), False)]
    for x, y, z, size, turn, split in spots:
        spin = Matrix.Identity(4)
        for deg, axis in zip(turn, "XYZ"):
            spin = Matrix.Rotation(math.radians(deg), 4, axis) @ spin
        place = Matrix.Translation((x, y, z)) @ spin
        seed = rng.random()
        for half in ((-1, 1) if split else (0,)):
            r = random.Random(seed)
            s = block(STONE_M, size, r, 0.02, 0, 0.30, 0.42)
            if half:                      # the same stone twice, cut along one crack
                away = Vector((0.35, 1.0, 0.25)).normalized() * half
                reach = max(v.co.dot(away) for v in s.bm.verts)
                s.chip(away, reach - 0.0)
                s.move(Matrix.Translation(-away * 0.022))
            s.chip([r.choice((-1, 1)) * r.uniform(0.4, 1), -half or 1, r.uniform(-1, 1)], 0.05)
            s.chip([r.uniform(-1, 1), -half or -1.6, r.choice((-1, 1)) * r.uniform(0.4, 1)], 0.05)
            s.move(place)
            body.add(s, rng, (0.98, 0.95, 1.0), spin.to_3x3().transposed())
        if split:                         # the crack still carries current
            w = Vector((0.35, 1.0, 0.25)).normalized()
            q = Matrix.Translation(place.translation) @ (spin.to_3x3() @ Matrix.Identity(3)).to_4x4()
            e1 = w.cross(Vector((0, 0, 1))).normalized()
            e2 = w.cross(e1)
            core = Solid(CIRCUIT)
            k = 0.36
            core.rings([[q @ (e1 * math.cos(i * math.tau / 6) * size[0] * k + e2 * math.sin(i * math.tau / 6) * size[2] * k + w * h)
                         for i in range(6)] for h in (-0.021, 0.021)])
            for f in core.bm.faces:
                f[core.done] = 1
                for loop in f.loops:      # one bright pixel of the sigil's slot
                    loop[core.uv].uv = (397 / N, 1 - 92 / N)
            glow.add(core)


def growth(body, rng):
    def bulk(y):
        """Pillar centre and half sizes at a height, plinth and all."""
        t = min(max((y - 0.13) / 0.17, 0), 1)
        return lerp(1.37, 1.31, t), lerp(0.48, 0.325, t), lerp(0.47, 0.345, t)

    #  angle round the pillar (0 outward, 90 front), height, distance off the stone
    roots = [([(62, -0.13, 0.36), (44, -0.07, 0.13), (18, 0.10, 0.03), (-18, 0.32, 0.025), (-62, 0.60, 0.015), (-100, 0.88, 0.01), (-128, 1.18, 0.0)], 0.085),
             ([(-52, -0.135, 0.32), (-30, -0.02, 0.09), (8, 0.19, 0.03), (46, 0.40, 0.02), (84, 0.64, 0.01), (112, 0.92, 0.01), (128, 1.22, 0.0)], 0.074),
             ([(118, 0.0, 0.34), (100, 0.03, 0.10), (80, 0.17, 0.03), (62, 0.42, 0.02), (34, 0.76, 0.015), (4, 1.06, 0.01), (-30, 1.40, 0.0)], 0.058)]
    for side in (-1, 1):
        for k, (path, thick) in enumerate(roots):
            turn = rng.uniform(-10, 10)
            steps = spline(path, 8)
            pts, radii = [], []
            for i, (deg, y, off) in enumerate(steps):
                g = math.radians(deg + turn)
                cx, hx, hz = bulk(y)
                r = ((abs(math.cos(g)) / hx) ** 5 + (abs(math.sin(g)) / hz) ** 5) ** -0.2 + off
                t = i / (len(steps) - 1)
                pts.append((side * (cx + math.cos(g) * r), y * (1 if side > 0 or y < 0.3 else 0.9), math.sin(g) * r))
                radii.append(thick * (1 - 0.80 * t) * rng.uniform(0.86, 1.2))
            body.add(tube(GROWTH, pts, radii, 5, (0.02, 0.48), 1.1), tint=(1.25, 1.2, 1.25), soft=80)

    for side in (-1, 1):
        # Plinth top, front and outer side.
        z = 0.455
        xs = [lerp(0.98, 1.60, i / 6) if side > 0 else lerp(1.80, 1.12, i / 6) for i in range(7)]
        moss(body, [(side * x, 0.17, z) for x in xs], [(0, 0, 1)] * 7, rng, 0.11, 0.24)
        moss(body, [(side * 1.835, 0.17, lerp(-0.40, 0.25, i / 5)) for i in range(6)], [(side, 0, 0)] * 6, rng, 0.11, 0.22)
        moss(body, [(side * lerp(1.0, 1.75, i / 5), 0.17, -z) for i in range(6)], [(0, 0, -1)] * 6, rng, 0.11, 0.24)
        # Capital, and a cushion over the arch's shoulder.
        moss(body, [(side * lerp(1.42, 1.66, i / 3), 2.02, 0.415) for i in range(4)], [(0, 0, 1)] * 4, rng, 0.08, 0.17)
        a = [lerp(0.42, 0.60, i / 4) if side > 0 else lerp(0.60, 0.80, i / 4) for i in range(5)]
        mid = a[2]
        moss(body, [(*arch_xy(q, R1 + 0.075, side), 0.345) for q in a], [(0, 0, 1)] * 5, rng, 0.20, 0.20,
             (side * math.cos(mid), math.sin(mid), 0))
    for g0, g1, r, y in ((2.15, 2.75, 1.86, -0.085), (0.15, 0.62, 2.185, -0.165), (3.5, 4.1, 1.86, -0.085), (5.0, 5.5, 2.185, -0.165)):
        gs = [lerp(g0, g1, i / 6) for i in range(7)]
        moss(body, [(math.cos(g) * r, y, math.sin(g) * r) for g in gs], [(math.cos(g), 0, math.sin(g)) for g in gs], rng, 0.13, 0.08)


def brazier(body, glow, rng, side):
    at = Vector((side * 1.76, 0, 1.62))
    foot = lathe(STONE_M, [(0.0001, -0.10), (0.20, -0.10), (0.225, -0.125), (0.235, GROUND)], 7, at, lambda i: 1 + 0.05 * math.sin(i * 2.3 + side))
    body.add(foot, rng, (0.9, 0.88, 0.92), facing=lambda c: Vector((c.x - at.x, 0.12, c.z - at.z)))

    def iron(path, radii, sides=4, flat=1.0, hint=(0, 1, 0)):
        body.add(tube(IRON, path, radii, sides, (0, 0.4), 1.4, flat, hint), soft=50)

    stem = lathe(IRON, [(0.055, -0.10), (0.032, 0.02), (0.028, 0.20), (0.058, 0.25), (0.058, 0.29), (0.028, 0.34), (0.075, 0.55)], 5, at)
    body.add(stem, rng, facing=lambda c: Vector((c.x - at.x, 0, c.z - at.z)), soft=50, scale=2)
    for k in range(3):                    # scrolled feet
        g = k * math.tau / 3 + (math.pi / 2 if side > 0 else math.pi / 2)
        d = Vector((math.cos(g), 0, math.sin(g)))
        path = spline([(0.025, 0.27), (0.11, 0.17), (0.12, 0.02), (0.20, -0.075), (0.265, -0.02), (0.225, 0.03)], 7)
        iron([at + d * r + Vector((0, y, 0)) for r, y in path], [0.022] * 7 + [0.013], 4, 1.0, d.cross(Vector((0, 1, 0))))
    for profile, way in (([(0.03, 0.53), (0.15, 0.58), (0.25, 0.70)], 1), ([(0.25, 0.70), (0.225, 0.70), (0.14, 0.62)], -1)):
        bowl = lathe(IRON, profile, 10, at)
        body.add(bowl, rng, facing=lambda c, way=way: Vector(((c.x - at.x) * way, 0.3 * (way < 0), (c.z - at.z) * way)), soft=50, scale=2)
    for k in range(5):                    # ribs that swell, close in, and curl away at the tip
        g = (k + 0.5) * math.tau / 5
        d = Vector((math.cos(g), 0, math.sin(g)))
        path = spline([(0.225, 0.66), (0.285, 0.80), (0.255, 0.97), (0.215, 1.07), (0.265, 1.16), (0.315, 1.12)], 5)
        iron([at + d * r + Vector((0, y, 0)) for r, y in path], [0.021, 0.021, 0.020, 0.018, 0.016, 0.009], 4, 1.0, d.cross(Vector((0, 1, 0))))
    r, y = 0.275, 0.88
    hoop = lathe(IRON, [(r - 0.012, y - 0.022), (r + 0.012, y - 0.022), (r + 0.012, y + 0.022), (r - 0.012, y + 0.022), (r - 0.012, y - 0.022)], 10, at)
    body.add(hoop, rng, soft=40, scale=2, facing=lambda c: (c - at - Vector((0, y, 0))) - Vector((c.x - at.x, 0, c.z - at.z)).normalized() * r * math.cos(math.pi / 10))

    for k in range(6):                    # coals
        g, q = k * math.tau / 5, 0.0 if k == 5 else 0.125
        c = Solid(EMBER).hull([Vector((x * 0.06, y * 0.05, z * 0.06)) * rng.uniform(0.7, 1.15) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)])
        bm = c.bm
        c.move(Matrix.Translation(at + Vector((math.cos(g) * q, 0.695 + (0.035 if k == 5 else 0), math.sin(g) * q))) @ Matrix.Rotation(rng.uniform(0, 3), 4, "Y"))
        for f in bm.faces:
            f[c.done] = 1
            for loop in f.loops:
                p = loop.vert.co - at
                loop[c.uv].uv = (0.75 + p.x * 0.8 + p.y * 0.2, 0.5 + p.z * 0.8 + p.y * 0.5 + k * 0.07 - 0.2)
        glow.add(c, soft=30)
    for k, (dx, dz, h, w, lean) in enumerate(((0, 0, 0.60, 0.125, 0.05), (0.075, 0.045, 0.40, 0.080, 0.05), (-0.07, 0.05, 0.36, 0.080, -0.06))):
        rows, sides = [], 6
        prof = [(0.55, 0.0), (1.0, 0.16), (0.92, 0.36), (0.58, 0.60), (0.24, 0.84), (0.015, 1.0)]
        for q, t in prof:
            wave = math.sin(t * 4.6 + k * 2.1 + side) * 0.05 * t
            rows.append([at + Vector((dx + side * lean * t * 1.6 + wave + math.cos(i * math.tau / sides + t * 1.5) * w * q * (1.16 if i % 2 else 0.88),
                                      0.70 + h * t, dz + wave * 0.6 + math.sin(i * math.tau / sides + t * 1.5) * w * q * (1.16 if i % 2 else 0.88)))
                         for i in range(sides)])
        fire = Solid(EMBER).rings(rows, (False, True))
        for j in range(len(prof) - 1):
            for i in range(sides):
                u0, u1 = 0.03 + 0.44 * i / sides, 0.03 + 0.44 * (i + 1) / sides
                v0, v1 = 0.03 + 0.92 * prof[j][1], 0.03 + 0.92 * prof[j + 1][1]
                fire.set_uv((j, i), [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
        for f in fire.bm.faces:
            if not f[fire.done]:
                f[fire.done] = 1
                for loop in f.loops:
                    loop[fire.uv].uv = (0.25, 0.95)
        glow.add(fire, soft=85)


def traces(glow):
    """One ribbon of buried circuitry: up a pillar and round to the keystone, twice."""
    for side in (-1, 1):
        path = [(side * (A + CD - 0.003), y) for y in (0.0, 0.5, 1.0, 1.5, SPRING)]
        path += [arch_xy(KEY * k / 12, R0 + CD - 0.003, side) for k in range(1, 13)]
        s = Solid(CIRCUIT)
        half = CH - 0.018
        s.rings([[Vector((x, y, half)), Vector((x, y, -half))] for x, y in path], (False, False), closed=False)
        along = 0.0
        for j, (p, q) in enumerate(zip(path, path[1:])):
            step = math.hypot(q[0] - p[0], q[1] - p[1]) / 0.80
            s.set_uv((j, 0), [(0.02, along), (0.48, along), (0.48, along + step), (0.02, along + step)])
            along += step
        glow.add(s, facing=lambda c: (-c.x, 1.6 - c.y if c.y > SPRING else 0, 0))


def veil(glow):
    """Two shallow shells, front and back, that fill the opening like a lens."""
    def inside(x, y):
        x = abs(x)
        if y < 0.002:
            return False
        if y < SPRING:
            return x < A + CD - 0.006
        return math.hypot(x + CX, y - SPRING) < R0 + CD - 0.006

    corners = [math.atan2(0.002 - HEART[1], s * (A + CD - 0.006)) for s in (-1, 1)]
    angles = sorted([math.pi / 2] + corners + [-math.pi + (i + 0.5) * math.tau / 22 for i in range(22)])
    rim = []
    for g in angles:
        lo, hi = 0.0, 4.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if inside(HEART[0] + math.cos(g) * mid, HEART[1] + math.sin(g) * mid) else (lo, mid)
        rim.append(lo)
    steps = [0.30, 0.68, 1.0]
    for z in (-1, 1):
        s = Solid(VEIL)
        rows = [[Vector((HEART[0] + math.cos(g) * r * t, HEART[1] + math.sin(g) * r * t, z * (0.012 + 0.085 * (1 - t * t))))
                 for g, r in zip(angles, rim)] for t in steps]
        s.rings(rows, (True, False))
        for f in s.bm.faces:
            f[s.done] = 1
            for loop in f.loops:
                p = loop.vert.co
                loop[s.uv].uv = (0.5 + p.x / VEIL_W, p.y / VEIL_H)
        glow.add(s, facing=lambda c, z=z: (0, 0, z), soft=85)


def halos(glow):
    """Two broken rune rings: one tilts just clear of the veil, the other cuts through it."""
    for radius, wide, arcs, n, ahead, tilt in ((0.80, 0.15, 3, 8, 0.34, ((13, "Y"), (-12, "X"))), (0.50, 0.12, 2, 10, 0.0, ((-58, "Y"), (22, "Z")))):
        spin = Matrix.Identity(4)
        for deg, axis in tilt:
            spin = Matrix.Rotation(math.radians(deg), 4, axis) @ spin
        place = Matrix.Translation((HEART[0], HEART[1], ahead)) @ spin
        for k in range(arcs):
            g0, g1 = (k + 0.06) * math.tau / arcs, (k + 0.94) * math.tau / arcs
            s = Solid(HALO)
            thick = 0.016
            rows = []
            for i in range(n + 1):
                g = lerp(g0, g1, i / n)
                rows.append([place @ Vector((math.cos(g) * r, math.sin(g) * r, z)) for r, z in
                             ((radius - wide / 2, thick), (radius + wide / 2, thick), (radius + wide / 2, -thick), (radius - wide / 2, -thick))])
            s.rings(rows)
            turns = 1.0
            for j in range(n):
                u0, u1 = j / n * turns, (j + 1) / n * turns
                for i in range(4):
                    v0, v1 = ((0.505, 0.995), (0.30, 0.42), (0.995, 0.505), (0.30, 0.42))[i]
                    s.set_uv((j, i), [(-u0, v0), (-u0, v1), (-u1, v1), (-u1, v0)])
            for f in s.bm.faces:
                if not f[s.done]:
                    f[s.done] = 1
                    for loop in f.loops:
                        loop[s.uv].uv = (0.2, 0.36)
            glow.add(s, soft=40)


# --- Shading, checks, export --------------------------------------------------

def make_shader(parts, seed=3, rays=40, reach=0.55):
    """Returns the vertex paint: hollows darkened by casting rays, worn edges lightened,
    damp violet creeping up from the ground."""
    pts, faces = [], []
    for part in parts:
        for t in part.tris:
            faces.append((len(pts), len(pts) + 1, len(pts) + 2))
            pts += t[0]
    tree = BVHTree.FromPolygons(pts, faces)
    rng = random.Random(seed)
    dirs = []
    for i in range(rays):                 # cosine-weighted
        u, a = (i + 0.5) / rays, i * 2.39996 + rng.random() * 0.1
        dirs.append((math.sqrt(u) * math.cos(a), math.sqrt(u) * math.sin(a), math.sqrt(1 - u)))
    known = {}

    def open_sky(p, n):
        key = (round(p.x, 3), round(p.y, 3), round(p.z, 3), round(n.x, 1), round(n.y, 1), round(n.z, 1))
        if key not in known:
            t = n.orthogonal().normalized()
            b = n.cross(t)
            shut, start = 0.0, p + n * 0.012
            for x, y, z in dirs:
                hit = tree.ray_cast(start, t * x + b * y + n * z, reach)
                if hit[0] is not None:
                    shut += 1 - (hit[3] / reach) * 0.8
            known[key] = 1 - shut / rays
        return known[key]

    def shade(p, n, tint, edge):
        light = min(max(open_sky(p, n) * 1.22, 0.0), 1.0) ** 0.8
        base = 1.0 if edge else 0.80
        damp = min(max((0.9 - p.y) / 1.15, 0), 1) * 0.30
        dark = (0.20, 0.13, 0.30)
        wet = (0.80, 0.55, 0.92)
        return tuple(min(1.0, lerp(d, 1.0, light) * base * t * lerp(1.0, w, damp)) for d, t, w in zip(dark, tint, wet))
    return shade


def check_faces(parts):
    """Looks in from all round, and counts how often a triangle's back is what is seen."""
    pts, faces, owner = [], [], []
    for part in parts:
        for t in part.tris:
            faces.append((len(pts), len(pts) + 1, len(pts) + 2))
            pts += t[0]
            owner.append(t[3])
    tree = BVHTree.FromPolygons(pts, faces)
    rng = random.Random(5)
    hits, bad = 0, []
    for _ in range(30000):
        a, h = rng.uniform(0, math.tau), rng.uniform(0.02, 0.98)
        flat = math.sqrt(1 - h * h)
        away = Vector((flat * math.cos(a), h, flat * math.sin(a)))
        aim = Vector((rng.uniform(-2.1, 2.1), rng.uniform(-0.2, 4.4), rng.uniform(-0.6, 1.8)))
        at, n, k, _ = tree.ray_cast(aim + away * 20, -away)
        if at is None:
            continue
        hits += 1
        if n.dot(away) < -1e-4:
            bad.append((owner[k], tuple(round(c, 2) for c in at)))
    log(f"rays that met a back face: {len(bad)} of {hits}  {bad[:14]}")
    turned = sum(1 for part in parts for t in part.tris
                 if any((t[0][1] - t[0][0]).cross(t[0][2] - t[0][0]).dot(n) <= 0 for n in t[1]))
    log(f"triangles with a normal that opposes their winding: {turned}")


def make_materials():
    mats = {}

    def picture(nodes, name, colour=True):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEX_DIR, f"waystone_{name}.png"), check_existing=True)
        tex.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        tex.interpolation = "Linear"
        return tex

    for name, (paint_name, has_orm, has_normal, strength) in MATERIALS.items():
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        mat.use_backface_culling = name != GROWTH     # moss is an open sheet
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = nodes["Principled BSDF"]
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.6
        if paint_name is None:
            bsdf.inputs["Base Color"].default_value = (*srgb("#1C0A06"), 1)
        else:
            tex = picture(nodes, paint_name)
            if strength:
                links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            else:
                shade = nodes.new("ShaderNodeVertexColor")
                shade.layer_name = "Shade"
                mul = nodes.new("ShaderNodeMix")
                mul.data_type, mul.blend_type = "RGBA", "MULTIPLY"
                mul.inputs[0].default_value = 1.0
                links.new(tex.outputs["Color"], mul.inputs[6])
                links.new(shade.outputs["Color"], mul.inputs[7])
                links.new(mul.outputs[2], bsdf.inputs["Base Color"])
        if name == VEIL:
            links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        if has_orm:
            tex = picture(nodes, paint_name + "_orm", False)
            part = nodes.new("ShaderNodeSeparateColor")
            links.new(tex.outputs["Color"], part.inputs[0])
            links.new(part.outputs["Green"], bsdf.inputs["Roughness"])
            links.new(part.outputs["Blue"], bsdf.inputs["Metallic"])
        if has_normal:
            tex = picture(nodes, paint_name + "_normal", False)
            bump = nodes.new("ShaderNodeNormalMap")
            links.new(tex.outputs["Color"], bump.inputs["Color"])
            links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if strength:
            tex = picture(nodes, (paint_name or "ember") + "_emission")
            links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[name] = mat
    return mats


def export(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=True, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT",
                              export_vertex_color="MATERIAL", export_image_format="AUTO", export_animations=False)
    log(f"exported {os.path.basename(GLB)}: {os.path.getsize(GLB)} bytes")


# --- Previews -----------------------------------------------------------------

def neutral(code):
    """The scene colour that Khronos PBR Neutral turns into this sRGB colour."""
    c = srgb(code)
    low = min(c)
    lift = math.sqrt(low / 6.25) - low
    return tuple(x + lift for x in c)


class Studio:
    def __init__(self):
        self.scene = scene = bpy.context.scene
        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = 48
        scene.cycles.use_denoising = True
        scene.cycles.transparent_max_bounces = 16
        scene.render.resolution_x = scene.render.resolution_y = 512
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.view_settings.view_transform = "Khronos PBR Neutral"
        self.world = bpy.data.worlds.new("Studio")
        scene.world = self.world
        self.world.use_nodes = True
        nodes, links = self.world.node_tree.nodes, self.world.node_tree.links
        self.seen = nodes["Background"]
        self.fill = nodes.new("ShaderNodeBackground")
        ray, blend = nodes.new("ShaderNodeLightPath"), nodes.new("ShaderNodeMixShader")
        links.new(ray.outputs["Is Camera Ray"], blend.inputs[0])
        links.new(self.fill.outputs[0], blend.inputs[1])
        links.new(self.seen.outputs[0], blend.inputs[2])
        links.new(blend.outputs[0], nodes["World Output"].inputs["Surface"])
        self.camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        scene.collection.objects.link(self.camera)
        scene.camera = self.camera
        self.lights = []
        # Emission alone does not bloom in Cycles; the game's glow pass is stood in for here.
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        layers, glare, out = (tree.nodes.new(k) for k in ("CompositorNodeRLayers", "CompositorNodeGlare", "CompositorNodeComposite"))
        glare.glare_type = "BLOOM"
        glare.inputs["Threshold"].default_value = 1.0
        glare.inputs["Strength"].default_value = 0.35
        glare.inputs["Size"].default_value = 0.45
        tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], out.inputs["Image"])

    def clear(self, seen, fill, power):
        for o in self.lights:
            bpy.data.objects.remove(o)
        self.lights = []
        self.seen.inputs["Color"].default_value = (*neutral(seen), 1)
        self.fill.inputs["Color"].default_value = (*srgb(fill), 1)
        self.fill.inputs["Strength"].default_value = power

    def lamp(self, kind, colour, power, at, target=None, size=0.1):
        data = bpy.data.lights.new("Lamp", kind)
        data.color, data.energy = srgb(colour), power
        if kind == "SUN":
            data.angle = size
        elif kind == "AREA":
            data.size = size
        else:
            data.shadow_soft_size = size
        o = bpy.data.objects.new("Lamp", data)
        o.location = to_blender(at)
        if target is not None:
            o.rotation_euler = (Vector(to_blender(target)) - o.location).to_track_quat("-Z", "Y").to_euler()
        self.scene.collection.objects.link(o)
        self.lights.append(o)

    def fires(self, power):
        for side in (-1, 1):
            self.lamp("POINT", "#FF9A30", power, (side * 1.76, 1.42, 1.62), size=0.12)

    def shoot(self, name, eye, target, lens):
        self.camera.location = to_blender(eye)
        self.camera.rotation_euler = (Vector(to_blender(target)) - self.camera.location).to_track_quat("-Z", "Y").to_euler()
        self.camera.data.lens = lens
        self.scene.render.filepath = os.path.join(PANEL_DIR, name + ".png")
        bpy.ops.render.render(write_still=True)
        log(f"rendered {name}")


def previews(mats):
    os.makedirs(PANEL_DIR, exist_ok=True)
    s = Studio()
    middle = (0, 1.93, 0.25)

    def daylight(front):
        s.clear("#120A2E", "#A79CFF", 0.75)
        s.lamp("SUN", "#FFD09A", 5.2, (-5, 6, 6 * front), (0, 1.5, 0), 0.08)
        s.lamp("SUN", "#6FA8FF", 2.4, (6, 3.5, -5 * front), (0, 1.5, 0), 0.15)
        s.lamp("AREA", "#5CD8FF", 60, (0, 1.6, 0.9 * front), (0, 0.2, 2.4 * front), 1.2)
        s.fires(28)

    daylight(1)
    s.shoot("1", (-5.6, 4.4, 10.2), middle, 70)
    daylight(-1)
    s.shoot("2", (6.6, 3.9, -8.9), middle, 70)
    daylight(1)
    s.shoot("3", (-3.6, 2.5, 4.9), (-1.06, 0.88, 0.75), 62)

    s.clear("#070318", "#4A3AA8", 0.35)
    glow = mats[CIRCUIT].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    veil_glow = mats[VEIL].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    glow.default_value, veil_glow.default_value = 10.0, 0.8
    s.lamp("SUN", "#FF1838", 15.0, (6, 6.5, -5), (0, 1.5, 0), 0.03)
    s.lamp("SUN", "#FF1838", 2.6, (7, 5, 2.5), (0, 1.5, 0), 0.03)
    s.lamp("SUN", "#6A62F0", 1.0, (-5, 5, 6), (0, 1.5, 0), 0.2)
    s.fires(14)
    s.shoot("4", (-4.6, 3.3, 10.6), middle, 70)


def paint_in_python():
    """Blender ships no Pillow, so the texture half runs in the system's Python."""
    import shutil
    import subprocess
    exe = shutil.which("python") or shutil.which("py")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    done = subprocess.run([exe, os.path.abspath(__file__)], capture_output=True, text=True, env=env)
    log(done.stdout.strip())
    if done.returncode:
        raise RuntimeError(done.stderr)


def main():
    log(f"Blender {bpy.app.version_string}")
    log("\n== textures (512x512) ==")
    if os.environ.get("WAYSTONE_KEEP_TEXTURES"):
        log("kept as they are")
    else:
        paint_in_python()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = make_materials()

    log("\n== waystone_gateway.glb ==")
    rng = random.Random(1440)
    body, glow = Part("WaystoneBody"), Part("WaystoneGlow")

    def stage(name, job, *args):
        before = len(body.tris), len(glow.tris)
        job(*args)
        log(f"  {name}: {len(body.tris) - before[0]} body + {len(glow.tris) - before[1]} glow triangles")

    stage("dais", tiers, body, glow, rng)
    for side in (-1, 1):
        stage("pillar", pillar, body, rng, side)
        stage("voussoirs", voussoirs, body, rng, side)
        stage("brazier", brazier, body, glow, rng, side)
    stage("keystone", keystone, body, glow, rng)
    stage("shards", shards, body, glow, rng)
    stage("moss and roots", growth, body, rng)
    stage("traces", traces, glow)
    stage("veil", veil, glow)
    stage("halos", halos, glow)

    check_faces([body, glow])
    objs = [body.build(mats, make_shader([body])), glow.build(mats)]
    log(f"triangles: {body.count} body + {glow.count} glow = {body.count + glow.count}")
    pts = [p for part in (body, glow) for t in part.tris for p in t[0]]
    for k, axis in enumerate("xyz"):
        lo, hi = min(p[k] for p in pts), max(p[k] for p in pts)
        log(f"{axis}: {lo:+.4f} .. {hi:+.4f}  ({hi - lo:.4f} m)")
    export(objs)

    log("\n== previews ==")
    previews(mats)
    log("\nDONE")


if bpy is None:
    if __name__ == "__main__":
        paint_all()
else:
    try:
        main()
    except Exception:
        log("\nFAILED\n" + traceback.format_exc())
        raise
