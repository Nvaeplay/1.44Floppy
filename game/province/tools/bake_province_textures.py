"""Paints the province's shared 512x512 textures. Needs Pillow and NumPy.

    python game/province/tools/bake_province_textures.py [name ...]

Each texture starts as a clean height and colour study. paint() then goes over it with
bristle strokes that follow the forms, coarse to fine, and the crisp carved lines go back
on top. Everything wraps, so every texture tiles, and fixed seeds make a rerun identical.
"""
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SIZE = 512
OUT = Path(__file__).resolve().parents[1] / "assets" / "textures"
YY, XX = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32)
CREVICE = "#120A2E"
MOSS = ["#26304A", "#3B4A52", "#5E6F5C", "#8A9A6E"]


# ---------------------------------------------------------------- building blocks

def rgb(code):
    return np.array([int(code[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255.0


def ramp(t, stops):
    """Colour from evenly spaced hex stops."""
    table = np.stack([rgb(s) for s in stops])
    at = np.linspace(0.0, 1.0, len(stops))
    return np.stack([np.interp(t, at, table[:, c]) for c in range(3)], -1).astype(np.float32)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(a, b, t):
    """Blend toward an image or a hex colour."""
    b = rgb(b) if isinstance(b, str) else b
    t = np.asarray(t, np.float32)
    if a.ndim == 3 and t.ndim == 2:
        t = t[..., None]
    return a + (b - a) * t


def blur(a, sx, sy=None):
    """Gaussian blur that wraps around the edges."""
    sy = sx if sy is None else sy
    if a.ndim == 3:
        return np.stack([blur(a[..., c], sx, sy) for c in range(a.shape[2])], -1)
    fx = np.fft.rfftfreq(SIZE)[None, :]
    fy = np.fft.fftfreq(SIZE)[:, None]
    kernel = np.exp(-2.0 * np.pi ** 2 * ((fx * sx) ** 2 + (fy * sy) ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * kernel, s=(SIZE, SIZE)).astype(np.float32)


def noise(rng, sx, sy=None):
    """Soft blotches about sx by sy pixels, spread over 0..1."""
    n = blur(rng.standard_normal((SIZE, SIZE)).astype(np.float32), sx, sy)
    return np.clip(0.5 + n / (n.std() * 4.0), 0.0, 1.0)


def pick(field, x, y):
    """Bilinear lookup that wraps."""
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    x0, y0, x1, y1 = x0 % SIZE, y0 % SIZE, (x0 + 1) % SIZE, (y0 + 1) % SIZE
    return ((field[y0, x0] * (1 - fx) + field[y0, x1] * fx) * (1 - fy)
            + (field[y1, x0] * (1 - fx) + field[y1, x1] * fx) * fy)


def slope(h):
    return ((np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5)


def lit(h, relief):
    """Painted light from the upper left: 0 in shade, about 0.5 on the flat, 1 facing it."""
    gx, gy = slope(h)
    n = np.stack([-gx * relief, -gy * relief, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    key = np.array([-0.50, -0.62, 0.60], np.float32)
    return np.clip(0.5 + 0.75 * (n @ (key / np.linalg.norm(key)) - 0.60), 0.0, 1.0)


def cells(points, stretch=(1.0, 1.0), warp=None):
    """Wrapped Voronoi: distance to the border, cell index, and offset from its centre."""
    x, y = (XX, YY) if warp is None else (XX + warp[0], YY + warp[1])
    near = np.full((SIZE, SIZE), 1e9, np.float32)
    owner = np.zeros((SIZE, SIZE), np.int32)
    ox, oy = np.zeros_like(near), np.zeros_like(near)
    offsets = []
    for i, (px, py) in enumerate(points):
        dx = ((x - px + SIZE / 2) % SIZE - SIZE / 2) * stretch[0]
        dy = ((y - py + SIZE / 2) % SIZE - SIZE / 2) * stretch[1]
        d = dx * dx + dy * dy
        offsets.append((dx, dy, d))
        won = d < near
        near = np.where(won, d, near)
        owner = np.where(won, i, owner)
        ox, oy = np.where(won, dx, ox), np.where(won, dy, oy)
    border = np.full((SIZE, SIZE), 1e9, np.float32)
    for i, (dx, dy, d) in enumerate(offsets):
        apart = np.hypot(dx - ox, dy - oy)
        gap = np.where(owner == i, 1e9, (d - near) / np.maximum(2.0 * apart, 1e-3))
        border = np.minimum(border, gap)
    return border.astype(np.float32), owner, ox, oy


def scatter(rng, nx, ny, jitter):
    """A jittered, staggered grid of points."""
    out = []
    for j in range(ny):
        for i in range(nx):
            out.append(((i + 0.5 * (j % 2) + 0.5 + rng.uniform(-jitter, jitter)) * SIZE / nx,
                        (j + 0.5 + rng.uniform(-jitter, jitter)) * SIZE / ny))
    return out


def paint(ref, rng, layers=((900, 34, 11, 0.85), (2600, 20, 6, 0.80), (5200, 11, 3.2, 0.75)),
          angle=None, keep=0.30, jitter=0.035):
    """Repaints `ref` in strokes of (count, half length, half width, opacity). Strokes run
    along the forms, or along `angle`. `keep` of the study shows through at the end."""
    canvas = blur(ref, 14)
    if angle is None:
        gx, gy = slope(blur(ref.mean(-1), 3.0))
        # Average the doubled angle: a stroke has a direction but no front.
        jxx, jyy, jxy = blur(gx * gx, 7), blur(gy * gy, 7), blur(gx * gy, 7)
        angle = 0.5 * np.arctan2(2 * jxy, jxx - jyy) + np.pi / 2
    for count, length, width, opacity in layers:
        source = blur(ref, max(width * 0.30, 0.6))
        reach = int(np.ceil(length + width))
        py, px = np.mgrid[-reach:reach + 1, -reach:reach + 1].astype(np.float32)
        # Strokes go where the canvas is still wrong.
        odds = np.maximum(blur(np.abs(canvas - source).mean(-1), width), 0.0).ravel().astype(np.float64) + 0.004
        for spot in rng.choice(SIZE * SIZE, count, p=odds / odds.sum()):
            cy, cx = divmod(int(spot), SIZE)
            a = angle[cy, cx] + rng.normal(0.0, 0.16)
            ca, sa = np.cos(a), np.sin(a)
            u, v = px * ca + py * sa, -px * sa + py * ca
            v = v + u * u * rng.normal(0.0, 0.10) / length
            long = length * rng.uniform(0.65, 1.1)
            body = smooth(1.0, 0.72, np.abs(v) / width) * smooth(1.0, 0.55, np.abs(u) / long)
            hair = 0.80 + 0.20 * np.sin(v * (6.0 / width) + rng.uniform(0, 6.28))
            mask = (body * hair * opacity)[..., None].astype(np.float32)
            tone = source[cy, cx] * np.float32(1.0 + rng.normal(0.0, jitter))
            area = np.ix_(np.arange(cy - reach, cy + reach + 1) % SIZE, np.arange(cx - reach, cx + reach + 1) % SIZE)
            canvas[area] += (tone - canvas[area]) * mask
    return mix(canvas, ref, keep)


def moss_over(color, rng, where, amount):
    """Dabs of moss, thickest where `where` is high."""
    patch = smooth(1.0 - amount, 1.12 - amount, 0.55 * noise(rng, 22) + 0.45 * where + 0.12 * (noise(rng, 3) - 0.5))
    tuft = np.clip(0.15 + 0.85 * lit(noise(rng, 3.2), 9.0) * (0.6 + 0.4 * noise(rng, 9)), 0, 1)
    return mix(color, ramp(tuft, MOSS), patch * 0.88)


def save(name, color):
    img = Image.fromarray((np.clip(color, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")
    # 256 shades of a few hues look the same as truecolour here, at a third of the bytes.
    img = img.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    path = OUT / (name + ".png")
    img.save(path, optimize=True)
    return path


# ---------------------------------------------------------------- stone

def amethyst_stone(rng):
    """Blocky split cliff rock: tall columns, each hewn into a few flat planes."""
    warp = ((noise(rng, 40) - 0.5) * 34, (noise(rng, 40) - 0.5) * 34)
    edge, owner, ox, oy = cells(scatter(rng, 4, 3, 0.34), (1.0, 0.72), warp)
    chip_edge, chip, cx, cy = cells(scatter(rng, 8, 8, 0.42), (1.0, 0.85), warp)
    tilt = rng.uniform(-1, 1, (64, 2))
    level = rng.uniform(0, 1, 64)
    big = level[owner] * 0.30 + (tilt[owner, 0] * ox + tilt[owner, 1] * oy) * 0.0016
    small = (level[chip] - 0.5) * 0.30 + (tilt[chip, 1] * cx + tilt[chip, 0] * cy) * 0.0040
    bevel = smooth(0, 15, edge)
    tone = 0.30 + big + small * 0.85 - 0.16 * (oy / 90.0) + 0.12 * (noise(rng, 30, 12) - 0.5)
    tone = tone * (0.45 + 0.55 * bevel)
    facets = ramp(np.clip(tone, 0, 1), ["#1D1040", "#2B184F", "#412A70", "#543987", "#6C50A0", "#8466BA", "#9C80CC"])
    # Light catches the upper-left lip of each block and each chip.
    lip = lit(bevel, 13.0) - 0.5
    chip_lip = lit(smooth(0, 5, chip_edge), 3.0) - 0.5
    facets = mix(facets, "#A48AD4", np.clip(lip * 1.5 + chip_lip * 0.55, 0, 0.75))
    facets = mix(facets, "#1D1040", np.clip(-lip * 1.3 - chip_lip * 0.5, 0, 0.7))
    out = paint(facets, rng)
    out = mix(out, CREVICE, smooth(5.0, 0.5, edge) * 0.88)
    out = mix(out, CREVICE, smooth(1.8, 0.3, chip_edge) * smooth(0.45, 0.7, noise(rng, 26)) * 0.55)
    return moss_over(out, rng, np.clip(lip + 0.5, 0, 1) * bevel, 0.24)


def masonry(rng, courses, widths, gap, radius):
    """Dressed blocks in running bond. Border distance, block index, offset from centre."""
    tall = SIZE / courses
    y = YY + (noise(rng, 26) - 0.5) * 5.0
    lean = (noise(rng, 30) - 0.5) * 4.0
    row = np.floor(y / tall).astype(int)
    edge = np.zeros((SIZE, SIZE), np.float32)
    owner = np.zeros((SIZE, SIZE), np.int32)
    ox, oy = np.zeros_like(edge), np.zeros_like(edge)
    index = 0
    for r in range(courses):
        share = rng.uniform(0.72, 1.28, widths)
        cuts = np.concatenate([[0], np.cumsum(share / share.sum())]) * SIZE
        shift = (0.5 * (r % 2) + rng.uniform(-0.12, 0.12)) * SIZE / widths
        here = row % courses == r
        x = (XX + lean - shift) % SIZE
        dy = y - row * tall - tall / 2
        for i in range(widths):
            inside = here & (x >= cuts[i]) & (x < cuts[i + 1])
            hx, hy = (cuts[i + 1] - cuts[i]) / 2, tall / 2
            dx = x - (cuts[i] + cuts[i + 1]) / 2
            # Rounded rectangle, measured inward from its rim.
            qx, qy = np.abs(dx) - (hx - gap - radius), np.abs(dy) - (hy - gap - radius)
            d = radius - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0))
            edge = np.where(inside, d, edge)
            owner = np.where(inside, index, owner)
            ox, oy = np.where(inside, dx / hx, ox), np.where(inside, dy / hy, oy)
            index += 1
    return edge, owner, ox, oy, index


def blocks(rng, layout, shades, mortar, bevel, relief, edge_light, wear):
    edge, owner, ox, oy, count = layout
    face = smooth(0, bevel, edge)
    level = rng.uniform(-1, 1, count)
    hue = rng.uniform(-1, 1, count)
    h = face + (noise(rng, 11) - 0.5) * 0.45
    tone = 0.46 + level[owner] * 0.15 - oy * 0.11 - ox * 0.04 + (lit(h, relief) - 0.5) * 0.95 + (noise(rng, 34) - 0.5) * 0.18
    color = ramp(np.clip(tone, 0, 1), shades)
    color *= 1.0 + hue[owner][..., None] * np.array([0.05, 0.0, -0.03], np.float32)
    color = mix(color, ramp(noise(rng, 6) * 0.6, mortar), smooth(1.5, -1.5, edge))
    out = paint(color, rng, ((900, 26, 10, 0.80), (3000, 17, 5.5, 0.78), (5200, 9, 2.8, 0.72)))
    gx, gy = slope(blur(face, 1.2))
    toward = (gx * 0.6 + gy * 0.8) * bevel
    out = mix(out, edge_light, np.clip(toward * wear, 0, 0.62) * smooth(0.25, 0.60, noise(rng, 7)))
    out = mix(out, CREVICE, np.clip(-toward * 0.95, 0, 0.55))
    out = mix(out, CREVICE, smooth(2.0, -1.0, edge) * 0.55)
    return out, edge


def castle_brick(rng):
    out, edge = blocks(rng, masonry(rng, 8, 4, 3.0, 6.0),
                       ["#1F1338", "#33234F", "#483566", "#5B477C", "#705B92", "#8A76AA"],
                       ["#150C2C", "#241739", "#33244A"], 9.0, 7.5, "#A898C8", 0.95)
    return moss_over(out, rng, 1.0 - smooth(0, 14, edge), 0.27)


def trim_stone(rng):
    out, edge = blocks(rng, masonry(rng, 4, 3, 2.5, 5.0),
                       ["#3E2A66", "#5A4190", "#6B50A0", "#8268B6", "#947AC8", "#A48AD4", "#BDA8E4"],
                       ["#1D1238", "#2C1C4E", "#3E2A66"], 10.0, 7.0, "#D6C8F2", 0.9)
    # A chiselled margin runs round the face of every block.
    groove = np.exp(-((edge - 19.0) / 1.9) ** 2)
    ridge = np.exp(-((edge - 23.0) / 1.8) ** 2)
    worn = 0.45 + 0.55 * smooth(0.25, 0.55, noise(rng, 14))
    return mix(mix(out, "#352358", groove * 0.72 * worn), "#C9B8EC", ridge * 0.42 * worn)


def slate_roof(rng):
    rows, columns = 8, 8
    tall, wide = SIZE / rows, SIZE / columns
    color = np.zeros((SIZE, SIZE, 3), np.float32)
    rim = np.zeros((SIZE, SIZE), np.float32)
    wobble = (noise(rng, 24) - 0.5) * 5.0
    level, drop = rng.uniform(-1, 1, (rows, columns)), rng.uniform(-3.5, 3.5, (rows, columns))
    # Lowest first, so each row hangs its scallops over the one below. The extra rows at
    # both ends carry the overlap across the wrap.
    for r in range(rows + 1, -4, -1):
        x = XX + wobble + 0.5 * wide * (r % 2)
        col = np.floor(x / wide).astype(int) % columns
        fx = (x % wide) / wide * 2.0 - 1.0
        v = YY - r * tall + wobble * 0.4 - drop[r % rows, col]
        # The tail of a slate is a rounded tongue, 1.35 rows long.
        tail = tall * 1.35 - 20.0 * (1.0 - np.sqrt(np.clip(1.0 - np.abs(fx) ** 2.4, 0, 1)))
        d = np.minimum(tail - v, (1.0 - np.abs(fx)) * wide * 0.5 - 1.0)
        inside = (d > 0) & (v > -4)
        shadow = (d > -9) & (d <= 0) & (v > 0)
        color = np.where(shadow[..., None], color * (0.42 + 0.05 * np.clip(-d, 0, 9)[..., None]), color)
        reach = np.clip(v / tail, 0, 1)
        tone = 0.26 + 0.40 * reach + level[r % rows, col] * 0.12 - fx * 0.07
        tone = tone * (0.55 + 0.45 * smooth(0, 7, d)) + 0.22 * np.exp(-((d - 4.0) / 2.6) ** 2) * smooth(0.5, 0.9, reach)
        slate = ramp(np.clip(tone, 0, 1), ["#170C30", "#2A184E", "#3A2269", "#4C2E85", "#6343A2", "#8264BE"])
        color = np.where(inside[..., None], slate, color)
        rim = np.where(inside, d, rim)
    color = color * (0.88 + 0.24 * noise(rng, 2.5, 26)[..., None])
    out = paint(color, rng, ((800, 24, 9, 0.75), (3000, 16, 5, 0.75), (5200, 9, 2.6, 0.72)),
                angle=np.full((SIZE, SIZE), np.pi / 2), keep=0.38)
    out = mix(out, "#0F0724", smooth(2.4, 0.4, rim) * 0.75)
    return moss_over(out, rng, smooth(12, 0, rim), 0.17)


def mossy_cobble(rng):
    warp = ((noise(rng, 26) - 0.5) * 12, (noise(rng, 26) - 0.5) * 12)
    edge, owner, _, _ = cells(scatter(rng, 7, 8, 0.27), (1.0, 1.12), warp)
    level, hue = rng.uniform(-1, 1, 56), rng.uniform(0, 1, 56)
    dome = smooth(2.0, 19.0, edge)
    tone = 0.40 + level[owner] * 0.13 + (lit(dome + (noise(rng, 9) - 0.5) * 0.25, 10.5) - 0.5) * 0.95 + (noise(rng, 20) - 0.5) * 0.12
    cool = ramp(np.clip(tone, 0, 1), ["#21143A", "#3A2A55", "#564470", "#725E88", "#8F7AA0", "#B09CBA"])
    warm = ramp(np.clip(tone, 0, 1), ["#281636", "#463049", "#664A62", "#846678", "#A28590", "#C2A8A8"])
    color = mix(cool, warm, hue[owner])
    grass = np.clip(0.25 + 0.8 * lit(noise(rng, 2.6), 6.0) * (0.5 + 0.7 * noise(rng, 16)), 0, 1)
    color = mix(color, ramp(grass, ["#1A1236", "#2C2A48", "#41454F", "#66714F"]), smooth(4.2, 1.6, edge))
    out = paint(color, rng, ((900, 20, 9, 0.80), (3200, 14, 5, 0.78), (5600, 8, 2.6, 0.72)))
    out = mix(out, CREVICE, np.exp(-((edge - 3.4) / 1.5) ** 2) * 0.62)
    gx, gy = slope(blur(dome, 1.5))
    out = mix(out, "#D2C0D2", np.clip((gx * 0.6 + gy * 0.8) * 7.0 - 0.12, 0, 0.42) * smooth(0.3, 0.6, noise(rng, 8)))
    return moss_over(out, rng, smooth(14, 2, edge), 0.33)


def obsidian_tech(rng):
    """Seven hexes by eight rows, which closes on 512 with cells only 1% off regular."""
    wide, tall = SIZE / 7, SIZE / 8
    edge, owner, ox, oy = cells([((i + 0.5 * (j % 2)) * wide, j * tall) for j in range(8) for i in range(7)])
    level = rng.uniform(-1, 1, 56)
    face = smooth(2.0, 7.5, edge)
    tone = 0.40 + level[owner] * 0.17 - (ox * 0.5 + oy * 0.8) / 36.0 * 0.15 + (noise(rng, 26) - 0.5) * 0.24
    color = ramp(np.clip(tone, 0, 1), ["#0C0818", "#141024", "#1D1833", "#2B2542", "#3C3558"])
    bevel = lit(face, 7.0) - 0.5
    color = mix(color, "#5B5380", np.clip(bevel * 1.35, 0, 0.8))
    color = mix(color, "#07040F", np.clip(-bevel * 1.5, 0, 0.8))
    out = paint(color, rng, ((900, 30, 9, 0.80), (2400, 18, 5, 0.75), (4200, 9, 2.6, 0.70)))
    out = mix(out, "#05030C", smooth(3.0, 1.4, edge) * 0.92)
    # Some plates carry an inner ring, and a spur that ends in a pad.
    etched = rng.random(56)[owner]
    a = (np.pi / 3.0 * rng.integers(0, 6, 56))[owner]
    along, off = ox * np.cos(a) + oy * np.sin(a), -ox * np.sin(a) + oy * np.cos(a)
    ring = np.exp(-((edge - 13.0) / 1.0) ** 2) * (etched > 0.45)
    spur = np.exp(-(off / 1.0) ** 2) * (along > 3) * (edge > 6) * (etched > 0.70)
    pad = np.exp(-((np.hypot(ox, oy) - 4.0) / 1.2) ** 2) * (etched > 0.70)
    trace = np.maximum(np.maximum(ring, spur), pad)
    out = mix(out, "#080512", np.roll(trace, (-1, -1), (0, 1)) * 0.65)
    return mix(out, "#4A5A78", trace * 0.50)


# ---------------------------------------------------------------- wood

def bark_wood(rng):
    """Deep vertical ridges that part round knots."""
    bend = (noise(rng, 34, 70) - 0.5) * 62.0
    ring = np.full((SIZE, SIZE), 9.0, np.float32)
    for kx, ky, kr in ((120, 150, 24), (380, 390, 29), (300, 70, 15)):
        dx, dy = (XX - kx + 256) % SIZE - 256, ((YY - ky + 256) % SIZE - 256) * 0.62
        d = np.hypot(dx, dy)
        bend = bend - np.sign(dx) * kr * np.exp(-(d / (kr * 1.5)) ** 2) * np.minimum(np.abs(dx) / 5, 1)
        ring = np.minimum(ring, d / kr)
    phase = (XX + bend) / SIZE * 2 * np.pi
    ridges = 0.5 + 0.5 * np.sin(phase * 11 + 14.0 * (noise(rng, 16, 60) - 0.5))
    fine = 0.5 + 0.5 * np.sin(phase * 29 + 16.0 * (noise(rng, 8, 34) - 0.5))
    split = smooth(0.62, 0.80, noise(rng, 24, 7)) * smooth(0.9, 0.3, ridges)
    h = ridges ** 0.62 * 0.75 + fine * 0.20 - split * 0.25
    h = mix(h, 0.45 + 0.35 * np.cos(ring * 11.0), smooth(1.25, 0.95, ring))
    tone = np.clip(0.06 + 0.60 * h + (lit(h, 9.0) - 0.5) * 0.75 + (noise(rng, 36) - 0.5) * 0.22, 0, 1)
    color = ramp(tone, ["#1A0A1E", "#2D142C", "#472334", "#623342", "#7D4456", "#9C6270", "#BC8688"])
    _, gy = slope(blur(bend, 4))
    out = paint(color, rng, ((900, 46, 8, 0.80), (3200, 30, 4.2, 0.78), (5600, 16, 2.3, 0.74)),
                angle=np.arctan2(np.ones_like(gy), -gy), keep=0.34)
    out = mix(out, "#12061A", smooth(0.30, 0.08, h) * 0.72)
    out = mix(out, "#12061A", smooth(0.42, 0.18, ring) * 0.85)
    return moss_over(out, rng, smooth(0.35, 0.8, ridges), 0.21)


def plank_wood(rng):
    """Six boards running up the texture, each butted once and nailed at the joint."""
    count = 6
    wide = SIZE / count
    x = XX + (noise(rng, 6, 60) - 0.5) * 4.0
    board = np.floor(x / wide).astype(int) % count
    fx = (x % wide) - wide / 2
    butt = np.array([70, 330, 190, 450, 260, 20], np.float32)
    edge = np.minimum(wide / 2 - np.abs(fx) - 2.0, np.abs((YY - butt[board] + SIZE / 2) % SIZE - SIZE / 2) - 1.6)
    level = rng.uniform(-1, 1, count)
    grain = np.zeros((SIZE, SIZE), np.float32)
    for b in range(count):
        swirl = 0.5 + 0.5 * np.sin(fx * 0.42 + (noise(rng, 20, 60) - 0.5) * 17)
        grain = np.where(board == b, 0.38 * noise(rng, 2.6, 90) + 0.32 * noise(rng, 6.5, 130) + 0.3 * swirl, grain)
    face = smooth(0, 5.0, edge)
    tone = 0.38 + level[board] * 0.13 + (grain - 0.5) * 0.60 + (lit(face, 5.0) - 0.5) * 0.9 + (noise(rng, 40) - 0.5) * 0.22
    color = ramp(np.clip(tone, 0, 1), ["#170E1E", "#2A1A2C", "#40293A", "#583B48", "#725258", "#937270"])
    out = paint(color, rng, ((800, 48, 9, 0.80), (3200, 32, 4.2, 0.78), (5200, 18, 2.1, 0.72)),
                angle=np.full((SIZE, SIZE), np.pi / 2), keep=0.36)
    out = mix(out, "#0C0616", smooth(1.6, -0.6, edge) * 0.92)
    out = mix(out, "#120A1C", smooth(0.24, 0.13, grain) * smooth(0.45, 0.75, noise(rng, 10, 50)) * 0.6)
    out = moss_over(out, rng, smooth(16, 0, edge), 0.29)
    for b in range(count):
        for side in (-1, 1):
            for away in (-15, 15):
                dx = (XX - (b + 0.5 + side * 0.27) * wide + 256) % SIZE - 256
                dy = (YY - butt[b] - away + 256) % SIZE - 256
                d = np.hypot(dx, dy)
                out = mix(out, "#2A1218", np.exp(-((dx / 4.0) ** 2)) * smooth(26, 2, dy) * (dy > 0) * 0.38)
                out = mix(out, "#0A0614", smooth(6.4, 4.6, d) * 0.85)
                out = mix(out, "#3A3048", smooth(4.6, 3.4, d))
                out = mix(out, "#9A8CA8", smooth(2.2, 0.8, np.hypot(dx + 1.4, dy + 1.4)) * 0.85)
    return out


# ---------------------------------------------------------------- foliage and ground

def leaf_shape(length, width, a, bend):
    """A pointed leaf with its stem at the origin: upper edge, lower edge, midrib."""
    t = np.linspace(0, 1, 9)
    spine = np.stack([t * length, bend * length * t * t], -1)
    half = np.stack([0 * t, width * np.clip(np.sin(np.pi * t ** 0.8), 0, 1) ** 0.85], -1)
    turn = np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    return (spine + half) @ turn, (spine - half) @ turn, spine @ turn


class LeafCanvas:
    """Draws polygons that wrap, at double size so their edges come out clean."""

    def __init__(self, color):
        self.full = SIZE * 2
        img = Image.fromarray((np.clip(color, 0, 1) * 255).astype(np.uint8), "RGB")
        self.img = img.resize((self.full, self.full), Image.Resampling.BICUBIC)
        self.draw = ImageDraw.Draw(self.img)

    def polygon(self, points, color):
        fill = tuple(int(np.clip(v, 0, 1) * 255) for v in color)
        lo, hi = points.min(0), points.max(0)
        for sx in (-self.full, 0, self.full):
            for sy in (-self.full, 0, self.full):
                if hi[0] + sx >= 0 and lo[0] + sx < self.full and hi[1] + sy >= 0 and lo[1] + sy < self.full:
                    self.draw.polygon([(float(p[0] + sx), float(p[1] + sy)) for p in points], fill=fill)

    def leaf(self, at, shape, upper_color, lower_color, shadow_color, drop):
        upper, lower, spine = shape
        self.polygon(np.concatenate([upper, lower[::-1]]) * 1.12 + at + np.array(drop), shadow_color)
        self.polygon(np.concatenate([upper, spine[::-1]]) + at, upper_color)
        self.polygon(np.concatenate([lower, spine[::-1]]) + at, lower_color)

    def result(self):
        return np.asarray(self.img.resize((SIZE, SIZE), Image.Resampling.LANCZOS), np.float32) / 255.0


def foliage(rng, base, shades, clumps, leaves, size, slim, droop):
    """Clusters of leaves, piled dark to light so each clump reads as a lit ball."""
    canvas = LeafCanvas(ramp(noise(rng, 14), base))
    pile = []
    for cx, cy in scatter(rng, clumps, clumps, 0.36):
        radius = SIZE / clumps * rng.uniform(0.62, 0.86)
        lift = rng.uniform(-0.09, 0.09)
        for _ in range(leaves):
            a, r = rng.uniform(0, 2 * np.pi), np.sqrt(rng.random())
            dx, dy = np.cos(a) * r, np.sin(a) * r
            # Up and to the left of the clump faces the light.
            light = 0.40 + lift - 0.18 * dx - 0.34 * dy + rng.normal(0, 0.06)
            pile.append((light + rng.normal(0, 0.06), cx + dx * radius, cy + dy * radius, a, light))
    pile.sort(key=lambda leaf: leaf[0])

    def shade(t):
        return ramp(np.array([np.clip(t, 0, 1)]), shades)[0]

    for _, x, y, a, light in pile:
        a = np.pi / 2 + (a - np.pi) * 0.22 if droop else a
        a += rng.normal(0, 0.10 if droop else 0.55)
        length = size * rng.uniform(1.5, 2.5)
        # One half of the blade catches more light than the other.
        flip = 0.055 if np.sin(a - 0.7) > 0 else -0.055
        canvas.leaf(np.array([x, y]) * 2, leaf_shape(length, length * slim, a, rng.uniform(-0.18, 0.18)),
                    shade(light - flip), shade(light + flip), shade(light * 0.38 - 0.06), (3.2, 5.2))
    return canvas.result()


def violet_foliage(rng):
    color = foliage(rng, ["#1C0838", "#2C0C52"], ["#22083F", "#3A0E68", "#4E138A", "#7620BC", "#9E29E8", "#C658F6", "#EE8BFF"],
                    5, 96, 25, 0.24, False)
    return paint(color, rng, ((2200, 11, 3.6, 0.55), (4200, 7, 2.2, 0.55)), keep=0.55)


def bog_foliage(rng):
    color = foliage(rng, ["#0E1428", "#171C38"], ["#121A33", "#1D2B4A", "#2F3060", "#49347A", "#634C98", "#7E64B5", "#7FA0B4"],
                    5, 90, 31, 0.13, True)
    return paint(color, rng, ((2200, 13, 3.2, 0.55), (4200, 8, 2.0, 0.55)), angle=np.full((SIZE, SIZE), np.pi / 2), keep=0.55)


def jungle_floor(rng):
    clods = noise(rng, 7) * 0.45 + noise(rng, 22) * 0.55
    tone = 0.10 + 0.55 * clods + (lit(clods, 16.0) - 0.5) * 0.60
    color = ramp(np.clip(tone, 0, 1), ["#130B28", "#1F1238", "#2F1C46", "#412A52", "#573C5E"])
    # Roots wander across, each a rounded ridge with a shadow under it.
    roots = np.zeros((SIZE, SIZE), np.float32)
    for _ in range(5):
        path = np.full(SIZE, rng.uniform(0, SIZE))
        turn = np.arange(SIZE) / SIZE * 2 * np.pi
        for _ in range(3):
            path += rng.uniform(12, 34) * np.sin(turn * rng.integers(1, 4) + rng.uniform(0, 6.28))
        thick = 6.5 + 3.0 * np.sin(turn + rng.uniform(0, 6.28))
        d = np.abs((YY - path + SIZE / 2) % SIZE - SIZE / 2)
        roots = np.maximum(roots, np.sqrt(np.clip(1.0 - (d / thick) ** 2, 0, 1)))
    roots = (roots * smooth(0.30, 0.52, noise(rng, 24))).astype(np.float32)
    color = mix(color, "#0D061C", np.roll(roots, (7, 4), (0, 1)) * (roots < 0.05) * 0.60)
    wood = ramp(np.clip(0.30 + 0.4 * roots + (lit(roots, 5.0) - 0.5) * 0.9, 0, 1), ["#1E1026", "#382034", "#543546", "#785662"])
    color = mix(color, wood, smooth(0.10, 0.35, roots))
    out = paint(color, rng, ((900, 24, 10, 0.80), (2600, 15, 5, 0.75), (3600, 8, 2.8, 0.70)))
    canvas = LeafCanvas(out)
    drift = noise(rng, 34)
    shades = ["#3A1660", "#54207E", "#7434A0", "#8C48AE", "#6A3050", "#43305E", "#3D4658"]
    for _ in range(1100):
        x, y = rng.uniform(0, SIZE, 2)
        if drift[int(y), int(x)] < rng.uniform(0.25, 0.75):
            continue
        length = rng.uniform(18, 36)
        tint = rgb(shades[rng.integers(len(shades))]) * rng.uniform(0.75, 1.10)
        canvas.leaf(np.array([x, y]) * 2, leaf_shape(length, length * 0.25, rng.uniform(0, 6.28), rng.uniform(-0.3, 0.3)),
                    tint * 0.86, tint * 1.18, rgb("#0D061C"), (2.4, 4.0))
    return canvas.result()


def bog_mud(rng):
    folds = pick(noise(rng, 20, 8), XX + (noise(rng, 44) - 0.5) * 120, YY + (noise(rng, 44) - 0.5) * 120)
    folds = (folds * 0.6 + noise(rng, 34) * 0.4).astype(np.float32)
    pools = smooth(0.42, 0.32, folds)
    h = blur(np.maximum(folds, 0.38), 1.5)
    tone = 0.10 + 0.62 * folds + (lit(h, 24.0) - 0.5) * 0.70
    color = ramp(np.clip(tone, 0, 1), ["#140E26", "#211A38", "#30264A", "#42335A", "#594868"])
    # Standing water shows a dim sky, brightest at its near rim.
    sky = ramp(np.clip(0.25 + 0.55 * noise(rng, 26, 9) + 1.2 * (0.42 - folds), 0, 1), ["#16183A", "#222C56", "#364A78", "#5A78A0"])
    color = mix(color, sky, pools * 0.85)
    out = paint(color, rng, ((800, 38, 10, 0.80), (2400, 24, 5.5, 0.76), (3600, 12, 3.0, 0.70)))
    rim = np.exp(-((folds - 0.425) / 0.012) ** 2) * noise(rng, 14) * 0.48
    sheen = smooth(0.70, 0.92, lit(h, 34.0)) * smooth(0.45, 0.7, noise(rng, 12)) * 0.45
    out = mix(out, "#8FA6C4", np.clip(rim + sheen, 0, 0.6))
    return moss_over(out, rng, 1.0 - pools, 0.20)


TEXTURES = {
    "p_amethyst_stone": amethyst_stone, "p_castle_brick": castle_brick, "p_trim_stone": trim_stone,
    "p_slate_roof": slate_roof, "p_bark_wood": bark_wood, "p_plank_wood": plank_wood,
    "p_violet_foliage": violet_foliage, "p_bog_foliage": bog_foliage, "p_obsidian_tech": obsidian_tech,
    "p_mossy_cobble": mossy_cobble, "p_jungle_floor": jungle_floor, "p_bog_mud": bog_mud,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for name in sys.argv[1:] or TEXTURES:
        rng = np.random.default_rng(zlib.crc32(name.encode()))
        path = save(name, TEXTURES[name](rng))
        with Image.open(path) as made:
            assert made.size == (SIZE, SIZE), name
        total += path.stat().st_size
        print("%-18s %dx%d %8d bytes" % (name, SIZE, SIZE, path.stat().st_size))
    print("%-18s %16d bytes" % ("total", total))


if __name__ == "__main__":
    main()
