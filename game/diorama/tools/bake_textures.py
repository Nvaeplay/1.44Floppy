"""Bake palette-locked pixel-art PNG textures for game/diorama/assets/textures/.

Quantizes the 5 Nano Banana organic source textures (with seamless cross-blend
and ordered Bayer dithering) onto the locked purple/cobalt/amber diorama
palette, and paints pixel-exact hero textures (wizard cloak with golden
crescent moon & 4-point stars, warm glowing Gothic mullioned windows,
lantern glass panes, and faceted ice-cyan crystals).
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from PIL import Image

OUT_DIR = Path(r"K:\Data\Code\Claude\1.44Floppy\game\diorama\assets\textures")
RAW_DIR = Path(
    r"C:\Users\edbeltran\.t3\userdata\providers\antigravity"
    r"\ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32"
    r"\antigravity-acp\brain\737fe048-41fc-4149-891d-d44808c50d13"
)

BAYER4 = (
    (0, 8, 2, 10),
    (12, 4, 14, 6),
    (3, 11, 1, 9),
    (15, 7, 13, 5),
)

def hx(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))

PALETTES: dict[str, list[tuple[int, int, int]]] = {
    "foliage": [
        hx("#120826"), hx("#1E103B"), hx("#351068"), hx("#4E138A"),
        hx("#6A1BB2"), hx("#8522CF"), hx("#9E29E8"), hx("#BA3DF5"),
        hx("#CC4CFF"), hx("#EE8BFF"),
    ],
    "cliff_stone": [
        hx("#120826"), hx("#1E103B"), hx("#2B184F"), hx("#3D236B"),
        hx("#543987"), hx("#684B9E"), hx("#7A5EB0"), hx("#A48AD4"),
        hx("#6A1BB2"), hx("#9E29E8"),
    ],
    "cobble": [
        hx("#120826"), hx("#1E103B"), hx("#2B184F"), hx("#3D236B"),
        hx("#543987"), hx("#6B4EA0"), hx("#7A5EB0"), hx("#A48AD4"),
        hx("#6A1BB2"),
    ],
    "bark": [
        hx("#120826"), hx("#1E103B"), hx("#2D142C"), hx("#4D2442"),
        hx("#66344D"), hx("#7D4456"), hx("#9A5962"), hx("#B56E6E"),
    ],
    "castle_brick": [
        hx("#120826"), hx("#1E103B"), hx("#2B184F"), hx("#3D236B"),
        hx("#543987"), hx("#6B4FA0"), hx("#7A5EB0"), hx("#A48AD4"),
    ],
}


def make_seamless(img: Image.Image, blend_frac: float = 0.16) -> Image.Image:
    """Wrap edges cleanly using offset + diamond feather blend."""
    w, h = img.size
    a = img.convert("RGB")
    # Shift by half to expose original seam at center, then blend with original
    b = Image.new("RGB", (w, h))
    hw, hh = w // 2, h // 2
    b.paste(a.crop((0, 0, hw, hh)), (hw, hh))
    b.paste(a.crop((hw, 0, w, hh)), (0, hh))
    b.paste(a.crop((0, hh, hw, h)), (hw, 0))
    b.paste(a.crop((hw, hh, w, h)), (0, 0))

    pa, pb = a.load(), b.load()
    out = Image.new("RGB", (w, h))
    po = out.load()
    for y in range(h):
        dy = abs((y + 0.5) / h - 0.5) * 2.0
        for x in range(w):
            dx = abs((x + 0.5) / w - 0.5) * 2.0
            edge = max(dx, dy)
            t = max(0.0, min(1.0, (edge - (1.0 - blend_frac * 2.0)) / (blend_frac * 2.0)))
            t = t * t * (3.0 - 2.0 * t)
            ra, ga, ba = pa[x, y]
            rb, gb, bb = pb[x, y]
            po[x, y] = (
                int(ra * (1.0 - t) + rb * t),
                int(ga * (1.0 - t) + gb * t),
                int(ba * (1.0 - t) + bb * t),
            )
    return out


def quantize_palette(
    img: Image.Image,
    palette: list[tuple[int, int, int]],
    size: int = 128,
    dither_amp: float = 16.0,
) -> Image.Image:
    small = img.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    seamless = make_seamless(small)
    src = seamless.load()
    out = Image.new("RGB", (size, size))
    dst = out.load()
    for y in range(size):
        row = BAYER4[y & 3]
        for x in range(size):
            r, g, b = src[x, y]
            bias = (row[x & 3] / 16.0 - 0.5) * dither_amp
            rr = max(0.0, min(255.0, r + bias))
            gg = max(0.0, min(255.0, g + bias))
            bb = max(0.0, min(255.0, b + bias))
            best = palette[0]
            best_d = 1e18
            for pr, pg, pb in palette:
                dr = (rr - pr) * 1.15
                dg = (gg - pg) * 1.35
                db = (bb - pb) * 1.0
                d = dr * dr + dg * dg + db * db
                if d < best_d:
                    best_d = d
                    best = (pr, pg, pb)
            dst[x, y] = best
    return out


def bake_wizard_cloak() -> Image.Image:
    """256x128 royal-violet cloak wrap: U=0.5 is center-back (golden crescent moon),
    V=0 top (collar) -> V=1 bottom (hem with golden 4-point stars + trim)."""
    w, h = 256, 128
    img = Image.new("RGB", (w, h), hx("#5E22C4"))
    px = img.load()

    v0, v1, v2, v3, v4 = hx("#1E103B"), hx("#3B1285"), hx("#5E22C4"), hx("#8B3CF2"), hx("#C07BFF")
    g0, g1, g2, g3 = hx("#7A3E0A"), hx("#E09818"), hx("#FFD648"), hx("#FFF5A0")
    ink = hx("#120826")

    # 1. Shaded vertical cloth pleats + woven subtle pixel dither
    for y in range(h):
        vf = y / (h - 1)
        for x in range(w):
            uf = x / w
            pleat = math.sin(uf * math.tau * 7.0) * 0.5 + 0.5
            shade = pleat * 0.65 + (1.0 - vf) * 0.25 + ((BAYER4[y & 3][x & 3] / 16.0) - 0.5) * 0.14
            if shade < 0.20:
                c = v1
            elif shade < 0.58:
                c = v2
            elif shade < 0.85:
                c = v3
            else:
                c = v4
            # Darker shadow under collar & subtle dark hem outline
            if y < 9:
                c = v0 if y < 4 else v1
            if y >= h - 4:
                c = ink if y >= h - 2 else v1
            # Gold stitched border band just above hem
            if h - 10 <= y <= h - 7:
                c = g1 if (x + y) % 3 else g2
                if y == h - 10 or y == h - 7:
                    c = ink
            px[x, y] = c

    def draw_star4(cx: int, cy: int, rad: int) -> None:
        for dy in range(-rad - 1, rad + 2):
            for dx in range(-rad - 1, rad + 2):
                xx = (cx + dx) % w
                yy = cy + dy
                if yy < 0 or yy >= h:
                    continue
                ax, ay = abs(dx), abs(dy)
                # 4-point diamond star profile
                score = (ax / max(rad, 1)) ** 0.58 + (ay / max(rad, 1)) ** 0.58
                if score <= 0.92:
                    px[xx, yy] = g3 if (ax + ay <= max(2, rad // 3)) else (g2 if score <= 0.65 else g1)
                elif score <= 1.18:
                    px[xx, yy] = ink

    # 2. Bold golden crescent moon centered on lower-middle back (u=0.5 => x=128, y=72)
    mcx, mcy = 128, 72
    r_out = 21.0
    r_in = 16.5
    off_x, off_y = -7.5, -5.5  # open crescent facing upper-left like the reference
    for y in range(mcy - 26, mcy + 26):
        if y < 0 or y >= h:
            continue
        for x in range(mcx - 26, mcx + 26):
            xx = x % w
            d_out = math.hypot(x - mcx, y - mcy)
            d_in = math.hypot(x - (mcx + off_x), y - (mcy + off_y))
            inside = d_out <= r_out and d_in >= r_in
            border = (d_out <= r_out + 2.1 and d_in >= r_in - 2.1) and not inside
            if inside:
                # Warm shaded gold bevel inside crescent
                if d_out > r_out - 2.4 or d_in < r_in + 2.2:
                    px[xx, y] = g1
                elif (y - mcy) + (x - mcx) * 0.4 < 2.0:
                    px[xx, y] = g3
                else:
                    px[xx, y] = g2
            elif border:
                # Only outline near actual crescent silhouette
                near = False
                for oy in (-2, -1, 0, 1, 2):
                    for ox in (-2, -1, 0, 1, 2):
                        if ox * ox + oy * oy <= 5:
                            do2 = math.hypot(x + ox - mcx, y + oy - mcy)
                            di2 = math.hypot(x + ox - (mcx + off_x), y + oy - (mcy + off_y))
                            if do2 <= r_out and di2 >= r_in:
                                near = True
                                break
                    if near:
                        break
                if near:
                    px[xx, y] = ink

    # 3. Crisp 4-point golden stars around lower back, flanks & hem (matching reference)
    stars = [
        (100, 96, 8), (128, 104, 6), (156, 94, 8),
        (82, 80, 5), (174, 82, 5),
        (110, 42, 5), (150, 48, 4),
        (44, 92, 6), (212, 92, 6),
        (16, 76, 5), (240, 78, 5),
    ]
    for sx, sy, sr in stars:
        draw_star4(sx, sy, sr)

    return img


def bake_castle_window() -> Image.Image:
    """64x96 glowing warm amber Gothic arched mullioned window."""
    w, h = 64, 96
    img = Image.new("RGB", (w, h), hx("#1E103B"))
    px = img.load()
    ink = hx("#120826")
    stone_d, stone_m, stone_l = hx("#2B184F"), hx("#543987"), hx("#7A5EB0")
    a0, a1, a2, a3 = hx("#B83B08"), hx("#F27410"), hx("#FFC828"), hx("#FFF5A0")

    cx, arch_y, rad = w * 0.5, 34.0, 24.0
    for y in range(h):
        for x in range(w):
            # Pointed Gothic arch inside stone frame
            dx = abs(x + 0.5 - cx)
            if y < arch_y:
                # Two intersecting circles for a Gothic pointed arch
                d_left = math.hypot((x + 0.5) - (cx - 10.0), y - arch_y)
                d_right = math.hypot((x + 0.5) - (cx + 10.0), y - arch_y)
                d = max(d_left, d_right)
                in_glass = d <= rad + 4.0
                in_frame = d <= rad + 10.0
            else:
                in_glass = dx <= 20.0 and y <= h - 8
                in_frame = dx <= 26.0 and y <= h - 3

            if in_glass:
                # Warm gradient brightest in center/lower core
                gx = dx / 20.0
                gy = abs(y - 54.0) / 42.0
                glow = 1.0 - math.hypot(gx * 0.75, gy * 0.85)
                if glow > 0.65:
                    c = a3
                elif glow > 0.35:
                    c = a2
                elif glow > 0.10:
                    c = a1
                else:
                    c = a0
                # Dark leaded mullion bars
                if abs(x - 32) <= 1 or abs(x - 21) <= 0 or abs(x - 43) <= 0:
                    c = ink
                if y in (34, 35, 56, 57, 74, 75):
                    c = ink
                px[x, y] = c
            elif in_frame:
                c = stone_l if (x < cx and y < 70) else stone_m
                if (x + y) % 9 == 0:
                    c = stone_d
                px[x, y] = c
            else:
                px[x, y] = ink if (dx <= 28.0) else stone_d
    return img


def bake_lantern_pane() -> Image.Image:
    """32x32 warm glowing amber gridded lantern glass."""
    w, h = 32, 32
    img = Image.new("RGB", (w, h), hx("#120826"))
    px = img.load()
    ink = hx("#120826")
    a0, a1, a2, a3 = hx("#B83B08"), hx("#F27410"), hx("#FFC828"), hx("#FFF5A0")
    for y in range(h):
        for x in range(w):
            if x < 2 or x >= w - 2 or y < 2 or y >= h - 2:
                px[x, y] = ink
                continue
            if x in (15, 16) or y in (15, 16):
                px[x, y] = ink
                continue
            d = math.hypot((x - 15.5) / 14.0, (y - 15.5) / 14.0)
            if d < 0.35:
                px[x, y] = a3
            elif d < 0.65:
                px[x, y] = a2
            elif d < 0.90:
                px[x, y] = a1
            else:
                px[x, y] = a0
    return img


def bake_crystal_facet() -> Image.Image:
    """64x64 faceted luminous ice-cyan crystal shading."""
    w, h = 64, 64
    img = Image.new("RGB", (w, h), hx("#0E6ED6"))
    px = img.load()
    c0, c1, c2, c3, c4 = hx("#0A3EA8"), hx("#0E6ED6"), hx("#24C8FF"), hx("#8CF0FF"), hx("#FFFFFF")
    for y in range(h):
        vf = y / (h - 1)
        for x in range(w):
            uf = x / (w - 1)
            # Crisp longitudinal crystal facets + bright bevel specular ribs
            facet = int(uf * 6.0)
            local = (uf * 6.0) - facet
            if local < 0.12:
                c = c4 if vf < 0.45 else c3
            elif facet in (0, 3):
                c = c1 if vf > 0.35 else c2
            elif facet in (1, 4):
                c = c2 if vf > 0.55 else c3
            else:
                c = c0 if vf > 0.65 else c1
            if vf < 0.14:
                c = c4 if local < 0.5 else c3
            elif vf > 0.88:
                c = c0
            px[x, y] = c
    return img


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    baked = []
    for name, pal in PALETTES.items():
        matches = sorted(
            list(RAW_DIR.glob(f"{name}_raw*.jpg")) + list(RAW_DIR.glob(f"{name}_raw*.png"))
        )
        if not matches:
            print(f"MISSING raw texture for {name} in {RAW_DIR}", file=sys.stderr)
            return 1
        raw_path = matches[-1]
        img = Image.open(raw_path)
        out = quantize_palette(img, pal, size=128, dither_amp=14.0)
        dst = OUT_DIR / f"{name}.png"
        out.save(dst, "PNG")
        baked.append(f"{dst.name} ({out.size[0]}x{out.size[1]}, {len(pal)} colors)")

    heroes = {
        "wizard_cloak.png": bake_wizard_cloak(),
        "castle_window.png": bake_castle_window(),
        "lantern_pane.png": bake_lantern_pane(),
        "crystal_facet.png": bake_crystal_facet(),
    }
    for fname, himg in heroes.items():
        dst = OUT_DIR / fname
        himg.save(dst, "PNG")
        baked.append(f"{dst.name} ({himg.size[0]}x{himg.size[1]})")

    print("Baked textures:")
    for line in baked:
        print("  ok  " + line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
