"""Paint the v4 equipment, portrait and trophy icons (24 PNGs, 128x128 RGBA).

Uses the brushes, palette and paint grain of ../render_item_icons.py, so both sets look
like one hand made them. That file is only imported, and its icons are never written.

    python render_icons_v4.py             paint all, then check them and build the sheet
    python render_icons_v4.py NAME ...    repaint some icons, then check and build the sheet
    python render_icons_v4.py --check     only check and build the sheet
"""
from contextlib import contextmanager
from math import acos, atan2, cos, hypot, pi, sin
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_item_icons as K  # noqa: E402
from render_item_icons import (  # noqa: E402
    S, N, INK, LIGHT, G, SIL, C, B, V, E, R, H, P, D,
    shape, poly, oval, line, star, gem, ring, leaf, lily)

OUT = K.LAB / 'assets/icons_v4'
SHEET = K.LAB.parents[1] / 'docs/phase7_asset_pack/sheet_16_painted_icons.png'

# More paint pots, each a shadow > body > light > glint ramp like the originals.
FAIR, DEEP, MOSS, WICK, INDI, VOID, TERM, STONE, SNOW, GINGER, FLESH = 'famwiktnoxq'
for _key, _ramp in {
        FAIR: '6b2f3a c07a58 f4bf8e fff0cf', DEEP: '2e1426 74403a b5744f f7c990',
        MOSS: '0d2420 3d5a22 8fa83a eaf08c', WICK: '4a2636 94602f d9a653 ffedb0',
        INDI: '0f0d38 27307c 5068d0 c4d6ff', VOID: '070814 141d33 2c4558 7fb0b0',
        TERM: '03201f 067a5a 2dffa0 e6ffd9', STONE: '1c2033 474d61 8b93a0 e6e7d8',
        SNOW: '4a4470 9a9cc4 e2e6f5 ffffff', GINGER: '4d1822 a1441f ee8a3a ffdd90',
        FLESH: '4b1038 a83a63 f0839a ffd9d4'}.items():
    K.paints[_key] = _ramp
    _rgb = np.array([list(bytes.fromhex(i)) for i in _ramp.split()])
    K.pal[_key] = np.stack([np.interp(np.arange(256), [0, 99, 192, 255], a) for a in _rgb.T], 1)

GLOW = '#5dffb0'

# Icons are drawn in 0..128 coordinates, pulled in a little so ink on the outermost points is not cut.
INSET = .95


def pt(x, y):
    return round((64+(x-64)*INSET)*S), round((64+(y-64)*INSET)*S)


K.pt = pt


# ---------------------------------------------------------------- extra brushes

def pairs(coords):
    return list(zip(coords[::2], coords[1::2]))


def curve(points, closed=False, step=.1):
    """Catmull-Rom path through the points. Repeat a point for a sharp corner."""
    n = len(points)
    out = []
    for i in range(n if closed else n-1):
        a, b, c, d = (np.array(points[j % n if closed else min(max(j, 0), n-1)], float)
                      for j in range(i-1, i+3))
        for t in np.arange(0, 1, step):
            out.append(tuple(b+.5*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)))))
    return out if closed else out+[tuple(points[-1])]


def blob(col, *coords, **kw):
    shape(pairs(coords), col, smooth=True, **kw)


def ribbon(points, widths):
    """Outline of a stroke whose half width follows `widths` along the path."""
    path = curve(points)
    ks = np.interp(np.linspace(0, 1, len(path)), np.linspace(0, 1, len(widths)), widths)
    left, right = [], []
    for i, ((x, y), k) in enumerate(zip(path, ks)):
        (a, b), (c, d) = path[max(i-1, 0)], path[min(i+1, len(path)-1)]
        m = hypot(c-a, d-b) or 1
        u, v = -(d-b)/m*k, (c-a)/m*k
        left.append((x+u, y+v))
        right.append((x-u, y-v))
    return left+right[::-1]


def tube(col, widths, *coords, **kw):
    widths = widths if isinstance(widths, (list, tuple)) else [widths]*2
    shape(ribbon(pairs(coords), widths), col, **kw)


def polymask(points):
    mask = Image.new('L', (N, N))
    ImageDraw.Draw(mask).polygon([pt(*p) for p in points], 255)
    return mask


@contextmanager
def within(points, smooth=False):
    """Everything painted inside the block stays inside the contour."""
    base = K.im.copy()
    yield
    K.im = Image.composite(K.im, base, polymask(curve(points, True) if smooth else points))


def wash(col, alpha, blur, points, smooth=True):
    """Soft glaze over what is already painted: cloth folds, contact shadow, bounce light."""
    mask = polymask(curve(points, True) if smooth else points).filter(ImageFilter.GaussianBlur(blur*S))
    solid = K.im.getchannel('A')
    glaze = Image.new('RGBA', (N, N), col)
    glaze.putalpha(ImageChops.multiply(mask, solid).point(lambda v: round(v*alpha)))
    K.im = Image.alpha_composite(K.im, glaze)


def fold(widths, *coords, light=False, alpha=None, col=None):
    """A brushed cloth crease, or the lit ridge beside one."""
    wash(col or ('#ffe3b0' if light else '#0c0720'), alpha or (.38 if light else .6), .8,
         ribbon(pairs(coords), widths if isinstance(widths, list) else [.4, widths, .4]), False)


def glow(x, y, r, col, alpha=.8, under=False):
    d = np.clip(1-np.hypot(K.X-64-(x-64)*INSET, K.Y-64-(y-64)*INSET)/(r*INSET), 0, 1)**1.7*255*alpha
    halo = Image.new('RGBA', (N, N), col)
    halo.putalpha(Image.fromarray(d.astype('uint8')))
    K.im = Image.alpha_composite(halo, K.im) if under else Image.alpha_composite(K.im, halo)


def neon(col, width, *coords, core='#eaffdf'):
    """Lit circuit trace: soft spill, saturated body, near-white core."""
    p = pairs(coords)
    spill = Image.new('L', (N, N))
    ImageDraw.Draw(spill).line([pt(*q) for q in p], 255, round(width*S*2.6), joint='curve')
    spill = ImageChops.multiply(spill.filter(ImageFilter.GaussianBlur(1.6*S)), K.im.getchannel('A'))
    layer = Image.new('RGBA', (N, N), col)
    layer.putalpha(spill.point(lambda v: round(v*.7)))
    K.im = Image.alpha_composite(K.im, layer)
    line(col, width, *coords)
    line(core, width*.42, *coords)


def node(x, y, r=2.2, col=GLOW):
    oval(x, y, r+1, r+1, col, edge=.6)
    oval(x, y, r*.5, r*.5, '#f2ffe9', edge=0)


def stitches(col, width, *coords, dash=3.4, gap=2.6, smooth=True):
    path = curve(pairs(coords)) if smooth else pairs(coords)
    dist, start, on = 0, path[0], True
    for a, b in zip(path, path[1:]):
        seg = hypot(b[0]-a[0], b[1]-a[1])
        done = 0
        while seg and dist+seg-done >= (dash if on else gap):
            done += (dash if on else gap)-dist
            p = (a[0]+(b[0]-a[0])*done/seg, a[1]+(b[1]-a[1])*done/seg)
            if on:
                line(col, width, *start, *p)
            start, on, dist = p, not on, 0
        dist += seg-done


def crescent(x, y, r, col, rot=0, bite=.8, shift=.48, **kw):
    """Moon whose horns point along `rot` degrees."""
    q, d = r*bite, r*shift
    cx = (d*d+r*r-q*q)/(2*d)
    a = acos(cx/r)
    b = atan2(r*sin(a), cx-d)
    pts = [(r*cos(t), r*sin(t)) for t in np.linspace(a, 2*pi-a, 44)]
    pts += [(d+q*cos(t), q*sin(t)) for t in np.linspace(2*pi-b, b, 34)]
    k = rot*pi/180
    shape([(x+u*cos(k)-v*sin(k), y+u*sin(k)+v*cos(k)) for u, v in pts], col, **kw)


def buckle(x, y, w, h):
    ring(x, y, w, h, G, 3)
    line('#fff0ad', 1.6, x-w*.2, y, x+w*.75, y)


def mushroom(x, y, k, col):
    blob(P, x-3.5*k, y-1, x-4.5*k, y+12*k, x, y+14*k, x+4.5*k, y+12*k, x+3.5*k, y-1, edge=1.2)
    blob(col, x-13*k, y+2*k, x-9*k, y-8*k, x, y-13*k, x+9*k, y-8*k, x+13*k, y+2*k, x, y+4*k, edge=1.3)
    for a, b, r in [(-5, -5, 2.3), (3, -8, 1.8), (6, -2, 1.6)]:
        oval(x+a*k, y+b*k, r*k, r*k*.8, LIGHT, -20, 0)


def vial(x, y, w, h, col, cork=H):
    """Corked glass tube, y at the lip."""
    poly(cork, x-w*.6, y-6, x+w*.6, y-6, x+w*.5, y+2, x-w*.5, y+2, edge=1.1)
    body = [(x-w, y+4), (x-w, y+h-w), (x-w*.7, y+h-w*.3), (x, y+h),
            (x+w*.7, y+h-w*.3), (x+w, y+h-w), (x+w, y+4)]
    shape(body, SIL, 1.4, exposure=-40)
    with within(body):
        poly(col, x-w+1.4, y+h*.36, x+w-1.4, y+h*.3, x+w-1.4, y+h, x-w+1.4, y+h, edge=0, exposure=25)
        line(K.paints_color(col), 1.4, x-w+1.4, y+h*.36, x+w-1.4, y+h*.3)
    shape([(x-w-1, y), (x+w+1, y), (x+w+1, y+4), (x-w-1, y+4)], SIL, 1.1, exposure=50)
    line('#fffef0', 1.7, x-w*.5, y+h*.24, x-w*.5, y+h*.66)
    for a, b in [(.35, .55), (.1, .75), (.4, .84)]:
        oval(x+w*a, y+h*b, 1.1, 1.1, LIGHT, edge=0)


# ---------------------------------------------------------------- backpacks

def pack_apprentice_satchel():
    tube(H, 5, 22, 66, 20, 40, 40, 17, 64, 11, 88, 17, 108, 40, 106, 66, exposure=-25)
    stitches('#ffd08a', 1.1, 23, 60, 22, 40, 41, 19, 64, 13, 87, 19, 106, 40, 105, 60)
    # a rolled lesson scroll peeks out
    poly(P, 76, 22, 90, 26, 82, 60, 68, 56)
    oval(83, 24, 7.4, 3.4, P, 15)
    oval(83, 24, 3.4, 1.4, D, 15, edge=.6)
    line('#b32f45', 3, 73, 40, 87, 44)
    blob(H, 20, 54, 64, 50, 108, 54, 114, 98, 106, 113, 64, 117, 22, 113, 14, 98, edge=2.2)
    fold(4, 22, 88, 34, 104, 60, 112)
    fold(5, 108, 82, 100, 102, 84, 112)
    # mended corner
    poly(B, 19, 90, 38, 93, 36, 111, 19, 108, edge=1.2)
    stitches('#cfe0ff', 1.3, 21, 92, 36, 95, 34, 109, 21, 106, 21, 92, dash=2.6, gap=2, smooth=False)
    flap = [(17, 48), (17, 48), (64, 42), (111, 48), (111, 48), (109, 74), (92, 88), (64, 93), (36, 88), (19, 74)]
    wash('#0c0720', .7, 2, [(x, y+5) for x, y in flap])
    shape(flap, GINGER, 2, True, exposure=-28)
    fold(3, 30, 52, 27, 66, 34, 80)
    fold(3, 100, 54, 98, 68, 88, 82)
    stitches('#ffe2a2', 1.3, 22, 55, 24, 72, 38, 84, 64, 88, 90, 84, 104, 72, 106, 55)
    crescent(64, 64, 15, G, -35, edge=1.5)
    star(71, 59, 6)
    poly(H, 57, 84, 71, 84, 70, 111, 64, 115, 58, 111, edge=1.6, exposure=-25)
    buckle(64, 97, 10.5, 8)
    oval(64, 108, 1.4, 1.4, INK, edge=0)


def pack_herbalist_wicker():
    # shoulder straps hang loose behind the basket
    for s in (-1, 1):
        tube(H, [3.4, 3.4, 2.8], 64+s*34, 58, 64+s*43, 80, 64+s*40, 104, 64+s*46, 119, exposure=-20)
    for a, b, c in [(18, 22, E), (32, 5, MOSS), (108, 16, E), (94, 3, MOSS), (112, 34, MOSS), (14, 40, MOSS)]:
        leaf(62, 52, a, b, c)
    lily(88, 27, 19, V)
    mushroom(43, 30, 1.45, R)
    mushroom(65, 24, 1.05, C)
    for a, b in [(50, 34), (80, 36), (66, 30)]:
        leaf(a, 54, a+(a-64)*.4, b, E)
    body = [(27, 48), (101, 48), (95, 106), (88, 117), (40, 117), (33, 106)]
    shape(body, WICK, 2.4, exposure=-60)
    with within(body):
        for j in range(8):
            y = 53+j*8.6
            for i in range(-1, 9):
                x = 26+i*11+(j % 2)*5.5
                oval(x, y, 6.3, 3.7, WICK, -7 if j % 2 else 7, .9, exposure=34-abs(x-54)*1.5-j*3)
        wash('#1c0c28', .62, 4, [(84, 48), (106, 48), (100, 120), (78, 120)], False)
        wash('#1c0c28', .5, 2, [(24, 54), (104, 54), (104, 60), (24, 60)], False)
    oval(64, 50, 41, 7.5, WICK, edge=2)
    stitches('#6c3a2c', 1.8, 25, 51, 40, 55, 64, 57, 88, 55, 103, 51, dash=2, gap=3.4)
    # two buckled straps close it, a sprig tag marks the owner
    for s in (-1, 1):
        x = 64+s*21
        poly(H, x-4.5+s, 51, x+4.5+s, 51, x+4-s, 116, x-4-s, 116, edge=1.5, exposure=10)
        buckle(x, 102, 7, 6)
    poly(H, 30, 77, 98, 77, 96, 90, 32, 90, edge=1.6, exposure=-15)
    line('#ffc07a', 1, 32, 80, 96, 80)
    oval(64, 84, 12.5, 12.5, G)
    oval(64, 84, 9, 9, E, edge=1, exposure=-45)
    leaf(59, 91, 69, 76, MOSS)


def pack_alchemist_vialpack():
    # copper still-pipe climbing the side
    tube(G, 3.6, 100, 104, 116, 100, 117, 60, 113, 30, 98, 24)
    for y in (52, 84):
        oval(116.5, y, 6, 3.4, G, edge=1.1)
    # herb pouch on the other flank
    blob(MOSS, 26, 66, 12, 64, 6, 76, 5, 98, 12, 108, 26, 108, edge=2)
    blob(H, 26, 60, 11, 60, 4, 68, 6, 80, 15, 84, 26, 82, edge=1.7, exposure=-10)
    oval(12, 80, 2.8, 2.8, G, edge=1)
    # bedroll
    blob(V, 26, 14, 26, 14, 98, 14, 98, 14, 103, 24, 98, 35, 98, 35, 26, 35, 26, 35, 21, 24, edge=2)
    oval(26, 24.5, 7, 10.5, V, exposure=20)
    oval(26, 24.5, 3.6, 6, D, edge=.8)
    oval(26, 24.5, 1.3, 2.6, V, edge=0, exposure=60)
    for x in (45, 82):
        poly(H, x-4, 12, x+4, 12, x+4, 40, x-4, 40, edge=1.3)
        oval(x, 25, 3, 3, G, edge=.8)
    case = [(24, 36), (100, 36), (106, 44), (106, 108), (98, 117), (26, 117), (18, 108), (18, 44)]
    shape(case, H, 2.4)
    stitches('#ffce8c', 1.1, 22, 46, 28, 40, 96, 40, 102, 46, 102, 106, 96, 113, 28, 113, 22, 106, 22, 46, smooth=False)
    window = [(27, 46), (97, 46), (97, 100), (27, 100)]
    shape(window, D, 1.8, exposure=-60)
    for x, h, c in [(40, 44, E), (62, 48, C), (84, 42, R)]:
        glow(x, 78, 17, K.paints_color(c), .32)
        vial(x, 54, 8.2, h-4, c)
    poly(G, 24, 77, 100, 77, 100, 84, 24, 84, edge=1.5)
    for x in (29, 51, 73, 95):
        oval(x, 80.5, 1.6, 1.6, '#5c2430', edge=0)
    poly(H, 24, 98, 100, 98, 100, 112, 24, 112, edge=1.5, exposure=-30)
    for x, y in [(23, 41), (101, 41), (23, 112), (101, 112)]:
        oval(x, y, 4.4, 4.4, G, edge=1.1)
    oval(62, 105, 9, 7.5, G)
    poly(D, 62, 99.5, 66.5, 108.5, 57.5, 108.5, edge=.6)


def pack_oracle_reliquary():
    # triptych shrine: two open wings around a gothic niche
    for s in (-1, 1):
        def wing(*c):
            return [(64+s*a, b) for a, b in pairs(c)]
        shape(wing(28, 45, 40, 28, 57, 44, 57, 98, 28, 106), G, 2, exposure=-18)
        shape(wing(32, 49, 41, 36, 53, 48, 53, 93, 32, 100), R, 1.2, exposure=-12)
        crescent(64+s*42.5, 61, 6.5, G, 90 if s > 0 else 90, edge=.8)
        for y in (75, 85):
            line('#ffcf6a', 1.6, 64+s*35, y+1.5, 64+s*50, y-1.5)
        tube(R, [3, 4.5], 64+s*49, 98, 64+s*50, 113, edge=1.3)
        oval(64+s*49, 101, 4, 2.6, G, edge=1)
    shape([(64, 9), (64, 9), (80, 24), (94, 44), (94, 44), (94, 109), (94, 109), (34, 109), (34, 109), (34, 44),
           (34, 44), (48, 24)], G, 2.4, True)
    niche = [(64, 22), (64, 22), (76, 34), (84, 50), (84, 50), (84, 98), (84, 98), (44, 98), (44, 98), (44, 50),
             (44, 50), (52, 34)]
    shape(niche, R, 1.8, True, exposure=-45)
    with within(niche, True):
        for i in range(16):
            a = i*pi/8+.2
            line('#ff9a5e' if i % 2 else '#d3403f', 1.5, 64+18*sin(a), 63+18*cos(a), 64+48*sin(a), 63+48*cos(a))
        glow(64, 63, 34, '#ffcf7a', .85)
    ring(64, 63, 17.5, 17.5, G, 4)
    gem(64, 63, 10, 15.5, V)
    star(60, 57, 6)
    # the seeing eye on the plinth
    poly(G, 28, 98, 100, 98, 104, 116, 24, 116, edge=2)
    blob(P, 48, 107, 48, 107, 64, 100.5, 80, 107, 80, 107, 64, 113.5, edge=1.2)
    oval(64, 107, 5, 5.4, R, edge=.9)
    oval(64, 107, 1.8, 3.2, INK, edge=0)
    for x in (35, 93):
        gem(x, 107, 4, 5.5, R)
    oval(64, 8, 5.4, 5.4, G, edge=1.4)
    for x in (34, 94):
        poly(G, x-5, 47, x, 28, x+5, 47, edge=1.5)
        oval(x, 27, 3.2, 3.2, R, edge=1)


def pack_sector_zero_techpack():
    # antenna and shoulder coils
    line(INK, 6.4, 95, 40, 104, 12)
    line('#aebdcc', 3, 95, 40, 104, 12)
    glow(105, 10, 15, GLOW, .7, under=True)
    oval(105, 10, 5, 5, TERM)
    for s in (-1, 1):
        x = 64+s*48
        shape([(x-9, 58), (x-6, 52), (x+6, 52), (x+9, 58), (x+9, 102), (x+6, 108), (x-6, 108), (x-9, 102)], VOID, 2, exposure=40)
        poly(TERM, x+s*4-3, 64, x+s*4+3, 64, x+s*4+3, 94, x+s*4-3, 94, edge=1.1, exposure=25)
        for y in (71, 79, 87):
            line(INK, 1.6, x+s*4-3, y, x+s*4+3, y)
        for y in (58, 100):
            poly(SIL, x-10, y-2, x+10, y-2, x+10, y+3, x-10, y+3, edge=1.1)
    poly(SIL, 46, 12, 82, 12, 88, 32, 40, 32, exposure=-30)
    poly(D, 52, 17, 76, 17, 79, 32, 49, 32, edge=1, exposure=-40)
    shell = [(38, 24), (90, 24), (106, 42), (106, 100), (92, 117), (36, 117), (22, 100), (22, 42)]
    shape(shell, SIL, 2.4, exposure=-42)
    shape([(41, 30), (87, 30), (100, 45), (100, 97), (89, 111), (39, 111), (28, 97), (28, 45)], VOID, 1.5, exposure=22)
    # floppy bay with its metal shutter
    poly(D, 40, 34, 88, 34, 88, 55, 40, 55, edge=1.4, exposure=-70)
    poly(SIL, 46, 36, 82, 36, 82, 52, 46, 52, edge=1, exposure=15)
    poly(D, 68, 38, 76, 38, 76, 50, 68, 50, edge=.8, exposure=-60)
    line(GLOW, 1.8, 42, 57.5, 86, 57.5)
    # sector ring: twelve platters, one lit
    for i in range(12):
        a, b = i*pi/6+.06, (i+1)*pi/6-.06
        arc = [(64+22*sin(t), 83-22*cos(t)) for t in np.linspace(a, b, 5)]
        arc += [(64+14.5*sin(t), 83-14.5*cos(t)) for t in np.linspace(b, a, 5)]
        shape(arc, TERM if i in (0, 1, 4, 7, 8, 10) else VOID, .8, exposure=40 if i in (0, 4, 8) else 5)
    glow(64, 83, 30, GLOW, .38)
    oval(64, 83, 11.5, 11.5, D, edge=1.2, exposure=-50)
    ring(64, 83, 5.6, 7.8, TERM, 2.8)
    for s in (-1, 1):
        x = 64+s*31
        neon(GLOW, 1.7, 64+s*22, 83, x, 83, x, 66)
        neon(GLOW, 1.7, x, 92, x, 98, 64+s*22, 107)
        node(x, 65)
        node(64+s*21, 107)
    for x in (56, 64, 72):
        oval(x, 109, 1.3, 1.3, GLOW, edge=0)
    for x, y in [(37, 27), (91, 27), (26, 100), (102, 100)]:
        oval(x, y, 1.7, 1.7, INK, edge=0)


# ---------------------------------------------------------------- outfits

def outfit_starlight_mantle():
    # high collar behind the opening
    blob(INDI, 40, 34, 34, 10, 34, 10, 52, 17, 64, 20, 76, 17, 94, 10, 94, 10, 88, 34, 64, 46, edge=2, exposure=-45)
    line('#ffcf62', 2.2, 36, 12, 52, 19, 64, 22, 76, 19, 92, 12)
    # dark lining shows where the two front panels part
    blob(V, 48, 50, 80, 50, 84, 106, 64, 111, 44, 106, edge=2, exposure=-75)
    for x in (55, 64, 73):
        fold(3, 64, 60, x, 84, x+(x-64)*.4, 110, alpha=.6)
    for s in (-1, 1):
        def m(*c):
            return [(64+s*a, b) for a, b in pairs(c)]
        panel = m(0, 38, 20, 30, 40, 42, 50, 66, 58, 98, 58, 98, 45, 104, 36, 117, 36, 117, 25, 109, 17, 121, 17, 121, 12, 90, 0, 60)
        shape(panel, INDI, 2.4, True, exposure=6 if s < 0 else -14)
        with within(panel, True):
            for c, w in [((20, 50, 25, 80, 23, 112), 4), ((32, 46, 38, 78, 42, 110), 5)]:
                path = [v for q in m(*c) for v in q]
                fold(w, *path)
                fold(w*.6, *[v-5 if i % 2 == 0 else v for i, v in enumerate(path)], light=True, col='#8fb4ff')
            trim = curve(m(63, 90, 47, 97, 36, 109, 25, 101, 17, 112, 11, 88, 0, 58))
            for c, w, d in [(INK, 7, 0), ('#e79a35', 4.6, 0), ('#ffe9a0', 1.5, -1)]:
                line(c, w, *[v for x, y in trim for v in (x, y+d)])
    tier = [(42, 28), (22, 40), (12, 62), (12, 62), (28, 66), (40, 76), (40, 76), (52, 68), (62, 68), (62, 68), (64, 40),
            (66, 68), (66, 68), (76, 68), (88, 76), (88, 76), (100, 66), (116, 62), (116, 62), (106, 40), (86, 28), (64, 38)]
    wash('#07051c', .75, 2, [(x, y+4) for x, y in tier])
    shape(tier, B, 2, True, exposure=-8)
    for s in (-1, 1):
        edge = curve([(64+s*50, 59), (64+s*36, 62), (64+s*24, 71), (64+s*12, 64), (64+s*3, 63)])
        line('#ffd573', 2.2, *[v for p in edge for v in p])
        fold(3, 64+s*22, 34, 64+s*30, 48, 64+s*32, 60)
    for x, y, r in [(32, 51, 8), (96, 51, 8), (28, 82, 6.5), (99, 85, 7), (43, 92, 7.5), (85, 91, 5.5), (17, 92, 4),
                    (110, 92, 4.5), (36, 68+10, 3), (90, 79, 3), (47, 52, 3.4), (81, 50, 3.4)]:
        star(x, y, r)
    oval(64, 42, 13.5, 13.5, G, edge=2)
    oval(64, 42, 10, 10, INDI, edge=1, exposure=-30)
    crescent(63, 42, 8, G, -30, edge=.7, exposure=50)
    star(67, 39, 4.5, '#ffffff')


def outfit_fen_herbalist_poncho():
    # deep hood
    blob(MOSS, 40, 44, 36, 22, 50, 7, 68, 4, 84, 12, 92, 28, 88, 46, 64, 54, edge=2.2)
    blob(D, 47, 45, 45, 27, 56, 15, 72, 15, 82, 28, 80, 45, 64, 53, edge=1.6, exposure=-55)
    line('#e9f08e', 1.4, *[v for q in curve([(45, 41), (43.5, 27), (55, 13.5), (72, 13.5), (82, 25)]) for v in q])
    # leaf-cut hem, back row then front row
    for i in range(9):
        x = 12+i*13
        y = 82+(1-abs(i-4)/4)*16
        leaf(64+(x-64)*.75, y-22, x, y+20, E if i % 2 else MOSS)
    body = [(46, 40), (28, 54), (8, 86), (8, 86), (24, 94), (44, 104), (64, 110), (64, 110), (84, 104), (104, 94),
            (120, 86), (120, 86), (100, 54), (82, 40), (64, 50)]
    shape(body, E, 2.3, True, exposure=-26)
    with within(body, True):
        for d, c, w in [(0, '#f2d27c', 9), (0, '#7c3428', 6), (15, '#e8c873', 2.2)]:
            line(c, w, 0, 78-d, 30, 88-d, 64, 100-d, 98, 88-d, 128, 78-d)
        for i in range(-5, 6):
            x = 64+i*10
            y = 100-abs(i)*3.45
            poly('#ffe39a', x, y-3, x+3, y, x, y+3, x-3, y, edge=0)
        for a, b, w in [(38, 18, 5), (52, 44, 4), (78, 86, 4), (92, 112, 6)]:
            fold(w, a, 52, (a+b)/2, 76, b, 104)
            fold(w*.6, a-4, 54, (a+b)/2-6, 76, b-6, 102, light=True, col='#b9ff9a')
    # hood cowl, clasp and pockets of herbs
    blob(MOSS, 40, 40, 48, 44, 64, 51, 80, 44, 88, 40, 92, 48, 80, 58, 64, 64, 48, 58, 36, 48, edge=1.8, exposure=10)
    fold(3, 46, 50, 56, 56, 64, 58)
    tube('#5e2a2b', 1.4, 58, 62, 54, 78, edge=.8)
    tube('#5e2a2b', 1.4, 70, 62, 75, 76, edge=.8)
    oval(54, 80, 3.6, 4.6, R, edge=1)
    oval(75, 78, 3.6, 4.6, R, edge=1)
    oval(64, 59, 9.5, 8.5, G, edge=1.7)
    leaf(58, 64, 71, 53, E)
    leaf(92, 76, 104, 59, MOSS)
    leaf(92, 76, 85, 60, E)
    star(38, 66, 5)


def outfit_oracle_crimson_robe():
    # back collar
    blob(R, 46, 26, 48, 8, 48, 8, 64, 14, 80, 8, 80, 8, 82, 26, 64, 36, edge=2, exposure=-45)
    for s in (-1, 1):
        def m(*c):
            return [(64+s*a, b) for a, b in pairs(c)]
        # sleeve lining, sleeve and gold cuff
        shape(m(38, 86, 55, 57, 58, 68, 53, 83, 44, 92), R, 1.8, True, exposure=-105)
        sleeve = m(14, 22, 28, 24, 43, 42, 57, 56, 57, 56, 49, 74, 38, 88, 38, 88, 32, 68, 24, 52)
        shape(sleeve, R, 2.2, True, exposure=-5 if s < 0 else -28)
        with within(sleeve, True):
            line(INK, 9, *m(61, 54)[0], *m(36, 93)[0])
            line('#eda23c', 6.4, *m(61, 54)[0], *m(36, 93)[0])
            line('#fff0a8', 1.5, *m(59, 53)[0], *m(34, 92)[0])
            fold(4, *m(26, 34)[0], *m(38, 50)[0], *m(44, 66)[0])
    gown = [(44, 22), (38, 48), (40, 62), (28, 94), (20, 113), (20, 113), (42, 120), (64, 122), (86, 120), (108, 113),
            (108, 113), (100, 94), (88, 62), (90, 48), (84, 22), (64, 34)]
    shape(gown, R, 2.4, True)
    with within(gown, True):
        for a, b, w in [(46, 34, 5), (52, 46, 4), (78, 84, 4), (84, 98, 6)]:
            fold(w, a, 64, (a+b)/2, 90, b, 122)
            fold(w*.5, a-4, 66, (a+b)/2-5, 90, b-6, 118, light=True, col='#ff9468')
        for c, w, d in [(INK, 9, 0), ('#e2912f', 6, 0), ('#fff0a8', 1.4, -2)]:
            line(c, w, 14, 109+d, 42, 116+d, 64, 118+d, 86, 116+d, 114, 109+d)
    # parchment stole with the Oracle's marks
    poly(P, 53, 26, 64, 36, 75, 26, 77, 106, 64, 115, 51, 106, edge=1.8, exposure=-8)
    line('#c9802f', 1.5, 55, 31, 54, 104, 64, 111, 74, 104, 73, 31)
    blob('#fffbe4', 55, 49, 55, 49, 64, 43, 73, 49, 73, 49, 64, 55, edge=1.3)
    oval(64, 49, 3.8, 3.8, V, edge=.7)
    oval(64, 49, 1.3, 2.6, INK, edge=0)
    crescent(64, 84, 7, G, -90, edge=1)
    star(64, 97, 7, '#b32f45')
    # corded belt
    blob(G, 39, 60, 64, 66, 89, 60, 89, 68, 64, 74, 39, 68, edge=1.6)
    stitches('#8a3c26', 1.3, 42, 64, 64, 70, 86, 64, dash=1.6, gap=3)
    for a, b in [(74, 98), (81, 92)]:
        tube(G, 1.5, 74, 70, a+3, 82, a+1, b, edge=1)
        poly(G, a-1.5, b, a+4.5, b, a+6, b+11, a-3, b+11, edge=1.2)
    gem(64, 69, 5.5, 6.5, B)


def outfit_hacker_circuit_cloak():
    # corrupted hem breaks away in square sectors
    glow(94, 104, 32, GLOW, .3, under=True)
    for x, y, r, c in [(105, 97, 4, VOID), (114, 104, 3, TERM), (98, 109, 4, VOID), (108, 114, 3.6, VOID), (90, 118, 3, TERM),
                       (118, 91, 2.4, TERM), (119, 115, 2.2, VOID), (99, 121, 2.2, TERM)]:
        poly(c, x-r, y-r, x+r, y-r, x+r, y+r, x-r, y+r, edge=1.2, exposure=30)
    cloak = [(46, 34), (30, 50), (22, 78), (10, 112), (10, 112), (20, 110), (24, 120), (24, 120), (36, 112), (44, 122), (44, 122),
             (56, 113), (66, 121), (66, 121), (76, 112), (84, 112), (84, 104), (84, 104), (93, 104), (93, 96), (93, 96), (102, 94),
             (102, 94), (99, 72), (92, 50), (80, 34)]
    shape(cloak, VOID, 2.5, True, exposure=20)
    with within(cloak, True):
        for a, b, w in [(42, 24, 6), (50, 42, 5), (72, 70, 5), (82, 92, 6)]:
            fold(w, a, 48, (a+b)/2, 80, b, 118, alpha=.75)
        poly(D, 62, 46, 74, 118, 50, 118, edge=1.4, exposure=-60)
        neon(GLOW, 1.8, 36, 52, 36, 72, 28, 82, 28, 102)
        neon(GLOW, 1.8, 44, 56, 44, 86, 38, 94, 38, 106)
        neon(GLOW, 1.8, 82, 54, 82, 74, 90, 84, 90, 92)
        neon(GLOW, 1.8, 74, 60, 74, 90, 80, 98)
        neon(GLOW, 1.4, 36, 64, 44, 72)
        neon(GLOW, 1.4, 82, 66, 74, 74)
        for p in [(28, 102), (38, 106), (90, 92), (80, 99), (36, 52), (82, 54)]:
            node(*p)
    # mantle collar and empty hood
    hood = [(38, 46), (34, 28), (44, 12), (60, 3), (60, 3), (78, 11), (90, 28), (87, 46), (76, 56), (62, 60), (48, 56)]
    shape(hood, VOID, 2.4, True, exposure=34)
    face = [(46, 44), (44, 30), (52, 19), (62, 14), (72, 19), (80, 30), (78, 44), (62, 53)]
    shape(face, D, 1.8, True, exposure=-75)
    line('#8fe8c8', 1.3, *[v for p in curve(face[1:6]) for v in (p[0], p[1]-1.5)])
    with within(face, True):
        for y in range(18, 54, 4):
            line('#123a38', 1, 40, y, 84, y)
    fold(3, 40, 40, 44, 52, 56, 57)
    # access-chip clasp
    for s in (-1, 1):
        for d in (-3, 1, 5):
            line('#cfd9e2', 1.5, 62+s*6, 58+d, 62+s*11, 58+d)
    poly(SIL, 55, 51, 69, 51, 69, 66, 55, 66, edge=1.6, exposure=-10)
    poly(TERM, 58.5, 54.5, 65.5, 54.5, 65.5, 62.5, 58.5, 62.5, edge=1, exposure=40)


def cosmetic_crescent_wizard_hat():
    # brim behind, crooked cone, brim in front
    oval(63, 98, 57, 19, V, -3, 2.4, exposure=-40)
    oval(63, 95, 40, 11, D, -3, 1.2, exposure=-40)
    cone = [(27, 94), (34, 72), (43, 46), (56, 24), (74, 10), (98, 9), (113, 25), (113, 25), (97, 23), (86, 30), (87, 50), (95, 74),
            (100, 91), (64, 104)]
    shape(cone, V, 2.4, True, exposure=6)
    with within(cone, True):
        fold(6, 86, 28, 74, 38, 58, 40, alpha=.6)
        fold(4, 82, 24, 70, 32, 58, 34, light=True)
        fold(5, 92, 56, 78, 62, 64, 58)
        fold(4, 48, 48, 42, 66, 38, 84, light=True)
        fold(7, 90, 60, 96, 78, 96, 96)
        band = [(26, 84), (62, 95), (102, 80), (104, 92), (64, 108), (22, 97)]
        shape(band, G, 1.8, True)
        line('#fff3b5', 1.4, *[v for p in curve([(28, 87), (62, 97.5), (100, 83)]) for v in p])
    front = [(27, 92), (44, 101), (64, 104), (84, 100), (100, 88), (112, 88), (121, 95), (112, 109), (88, 119), (60, 121),
             (32, 117), (11, 107), (6, 98), (14, 92)]
    shape(front, V, 2.3, True, exposure=14)
    stitches('#ffd573', 1.7, 13, 102, 34, 112, 62, 116, 90, 113, 114, 100, dash=4, gap=3)
    fold(4, 34, 102, 50, 108, 70, 109)
    # moon on the cone, star charm on the tip
    glow(64, 66, 24, '#ffd36a', .35)
    crescent(63, 66, 17, G, -28, edge=1.8, exposure=18)
    star(71, 60, 8)
    for x, y, r in [(82, 72, 4.5), (52, 41, 4.5), (72, 26, 5), (46, 84, 3), (84, 46, 3)]:
        star(x, y, r)
    line('#c9802f', 1.6, 112, 25, 113, 35)
    shape([(113+sin(i*pi/5)*(9 if i % 2 == 0 else 4), 44-cos(i*pi/5)*(9 if i % 2 == 0 else 4)) for i in range(10)], G, 1.6,
          exposure=30)


# ---------------------------------------------------------------- weapons and foci (staves are painted upright, then tilted)

def staff_herbalist_root():
    glow(64, 26, 26, '#c8ff7a', .7, under=True)
    # trailing roots at the foot
    tube(H, [2.6, .6], 64, 106, 72, 114, 80, 116, edge=1.4)
    tube(H, [2.6, .6], 63, 104, 55, 112, 50, 121, edge=1.4)
    tube(H, [5, 4.6, 5.4, 4.2, 4.8, 1], 64, 48, 61, 62, 66, 76, 62, 92, 65, 108, 63, 126, edge=2)
    # gnarled cradle
    tube(H, [5, 4.4, 3.4, 1], 63, 54, 47, 44, 40, 26, 50, 8, 60, 5, edge=2)
    tube(H, [5, 4.2, 3.2, 1], 65, 54, 82, 44, 88, 26, 79, 10, 70, 7, edge=2, exposure=-20)
    tube(H, [3, 1], 45, 40, 34, 36, 29, 26, edge=1.5)
    tube(H, [3, 1], 84, 40, 95, 37, 99, 30, edge=1.5)
    for c in [(60, 58, 63, 70, 60, 82), (65, 84, 62, 96, 64, 108), (43, 28, 47, 14, 54, 9), (50, 44, 45, 36, 43, 28)]:
        fold(1.8, *c, light=True, alpha=.65)
    fold(2, 67, 60, 69, 74, 65, 90)
    # living seed
    blob(E, 64, 9, 64, 9, 76, 22, 76, 34, 64, 44, 52, 34, 52, 22, edge=1.8, exposure=26)
    blob('#eaffb0', 63, 16, 63, 16, 68, 26, 66, 35, 60, 35, 57, 26, edge=0)
    star(64, 27, 11, '#ffffff')
    # vine, leaves and a little cap
    vine = [v for q in curve([(58, 57), (70, 66), (58, 78), (70, 90), (59, 99)]) for v in q]
    line(INK, 4, *vine)
    line('#9fd44a', 2.2, *vine)
    for a in [(70, 66, 87, 58, E), (58, 78, 42, 70, MOSS), (70, 90, 86, 85, E), (60, 98, 46, 94, E), (31, 28, 20, 20, E),
              (97, 32, 109, 23, MOSS), (62, 52, 47, 60, E)]:
        leaf(*a)
    mushroom(77, 52, .72, R)


def staff_oracle_crescent():
    glow(64, 32, 34, '#ff9a6a', .5, under=True)
    # ribbons
    tube(R, [2, 4.5, 1], 62, 66, 46, 76, 50, 90, 38, 101, edge=1.5)
    tube(R, [2, 4.2, 1], 66, 66, 82, 78, 77, 92, 89, 104, edge=1.5, exposure=-25)
    tube(G, [4, 3.6, 3.4], 64, 60, 64, 90, 64, 119, edge=2)
    line('#fff3b5', 1.4, 62.5, 66, 62.5, 116)
    for y in (82, 86, 104):
        oval(64, y, 5.6, 2.4, G, edge=1.2)
    poly(D, 60, 88, 68, 88, 68, 101, 60, 101, edge=1.2)
    for y in (91, 95, 99):
        line('#d4502f', 1.5, 60.5, y+1, 67.5, y-1)
    gem(64, 121, 5, 7, R)
    # great moon holding the scrying orb
    crescent(64, 32, 31, G, -90, .77, .4, edge=2.3)
    crescent(64, 33.5, 28, '#fff0aa', -90, .93, .16, edge=0)
    for a in (-52, -26, 0, 26, 52):
        t = a*pi/180
        oval(64+26.3*sin(t), 32+26.3*cos(t), 2, 2, R, edge=.9, exposure=30)
    oval(64, 27, 14.5, 14.5, V, edge=2, exposure=12)
    blob('#ffd9f6', 55, 27, 55, 27, 64, 20.5, 73, 27, 73, 27, 64, 33.5, edge=.8)
    oval(64, 27, 4.6, 5.2, R, edge=.7, exposure=20)
    oval(64, 27, 1.5, 3.8, INK, edge=0)
    oval(58, 18, 3, 1.8, '#ffffff', -30, 0)
    poly(G, 52, 60, 76, 60, 70, 71, 58, 71, edge=1.7)
    gem(64, 64, 4.5, 6, B)
    star(40, 14, 6)
    star(88, 14, 6)
    star(64, 4, 6)


def staff_hacker_sector():
    glow(64, 34, 40, GLOW, .55, under=True)
    poly(VOID, 60, 62, 68, 62, 68, 118, 64, 126, 60, 118, edge=2, exposure=45)
    neon(GLOW, 1.6, 64, 70, 64, 80, 62, 83, 62, 95, 66, 99, 66, 112)
    for y in (76, 104):
        poly(SIL, 57, y, 71, y, 71, y+6, 57, y+6, edge=1.4)
    # platter split into sectors: one is torn out and floats free
    for i in range(8):
        a, b = i*pi/4+.06, (i+1)*pi/4-.06
        out = 7 if i == 1 else 0
        m = (a+b)/2
        ox, oy = 64+out*sin(m), 34-out*cos(m)
        arc = [(ox+30*sin(t), oy-30*cos(t)) for t in np.linspace(a, b, 8)]
        arc += [(ox+15*sin(t), oy-15*cos(t)) for t in np.linspace(b, a, 6)]
        shape(arc, TERM if i == 1 else SIL if i % 2 else VOID, 1.8, exposure=35 if i == 1 else -20 if i % 2 else 34)
        if i != 1:
            for r in (19.5, 25):
                line('#58d9a6' if i % 2 == 0 else '#33405f', 1.2,
                     *[v for t in np.linspace(a+.08, b-.08, 6) for v in (64+r*sin(t), 34-r*cos(t))])
    oval(64, 34, 13, 13, D, edge=1.6, exposure=-40)
    ring(64, 34, 9.5, 9.5, SIL, 2.6)
    poly(TERM, 60, 30, 68, 30, 68, 38, 60, 38, edge=1, exposure=45)
    # read head arm clamps the platter
    poly(SIL, 50, 58, 78, 58, 74, 72, 54, 72, edge=1.8, exposure=-15)
    poly(D, 58, 61, 70, 61, 69, 68, 59, 68, edge=.9, exposure=-60)
    for x in (61, 64, 67):
        oval(x, 64.5, 1.1, 1.1, GLOW, edge=0)
    for x, y, r in [(99, 14, 2.4), (105, 21, 1.7), (95, 5, 1.7)]:
        poly(TERM, x-r, y-r, x+r, y-r, x+r, y+r, x-r, y+r, edge=.8, exposure=40)


def shield_aegis_buckler():
    for i in range(4):
        a = i*pi/2
        gem(64+54*sin(a), 64-54*cos(a), 9, 8.5, G)
    oval(64, 64, 54, 54, SIL, edge=2.4)
    oval(64, 64, 45.5, 45.5, G, edge=1.6)
    # quartered, slightly domed field
    disc = [(64+41*sin(t), 64-41*cos(t)) for t in np.arange(0, 2*pi, .08)]
    shape(disc, B, 1.6, exposure=-10)
    with within(disc):
        for i in range(8):
            a, b = i*pi/4, (i+1)*pi/4
            shape([(64, 64), (64+60*sin(a), 64-60*cos(a)), (64+60*sin(b), 64-60*cos(b))], B if i % 2 else C, 1,
                  exposure=[10, 30, -30, -5, -60, -15, -30, 45][i])
        wash('#0a0730', .5, 5, [(64+44*sin(t), 68+44*cos(t)) for t in np.linspace(-1.4, 1.4, 12)]
             + [(64+30*sin(t), 60+30*cos(t)) for t in np.linspace(1.4, -1.4, 12)], False)
    for i in range(12):
        a = i*pi/6
        oval(64+50.4*sin(a), 64-50.4*cos(a), 2.9, 2.9, G, edge=1)
    # engraved ward ring and starred boss
    for i in range(8):
        a = i*pi/4+pi/8
        star(64+32*sin(a), 64-32*cos(a), 5)
    shape([(64+sin(i*pi/8)*k, 64-cos(i*pi/8)*k) for i, k in enumerate([37, 14, 25, 14]*4)], G, 1.8)
    oval(64, 64, 15.5, 15.5, SIL, edge=1.7, exposure=15)
    oval(64, 64, 11, 11, B, edge=1.2)
    star(64, 64, 10, '#ffffff')
    # an honest battle nick
    line(INK, 2, 92, 26, 85, 34, 87, 38, 81, 45)
    line('#e8fbff', .9, 93, 27, 86, 35, 88, 38.5, 82, 46)


# ---------------------------------------------------------------- portraits

def medallion(frame, back, halo, accent):
    """Badge frame. Returns the contour busts are cut to: hats may break the ring, shoulders may not."""
    for s in (-1, 1):
        gem(64+s*52, 72, 8, 11, accent)
    oval(64, 72, 50, 50, frame, edge=2.4)
    oval(64, 72, 43.5, 43.5, back, edge=1.8, exposure=-38)
    with within([(64+43*sin(t), 72+43*cos(t)) for t in np.arange(0, 2*pi, .1)]):
        glow(64, 62, 46, halo, .55)
    arc = [(64+43*cos(t), 72+43*sin(t)) for t in np.linspace(0, pi, 40)]
    return [(0, 0), (128, 0), (128, 72)]+arc+[(0, 72)]


def seal(accent):
    gem(64, 119, 9, 8, accent)


def visage(y, skin, iris, blush='#ff7a6a', w=22, h=21):
    oval(64-w, y+3, 5.5, 6.5, skin, edge=1.5, exposure=-20)
    oval(64+w, y+3, 5.5, 6.5, skin, edge=1.5, exposure=-45)
    face = [(64-w, y-6), (64-w+1, y+8), (64-w*.55, y+h*.86), (64, y+h), (64+w*.55, y+h*.86), (64+w-1, y+8), (64+w, y-6), (64, y-h)]
    shape(face, skin, 1.8, True, exposure=26)
    with within(face, True):
        for s in (-1, 1):
            wash(blush, .5, 2, [(64+s*14+5*cos(t), y+9+3.4*sin(t)) for t in np.arange(0, 6.2, .6)], False)
    for s in (-1, 1):
        x = 64+s*9.5
        oval(x, y+1, 5.2, 6.4, '#fffdf0', edge=1.3)
        oval(x+.4, y+1.8, 3.6, 4.9, iris, edge=0)
        oval(x+.4, y+2.2, 2.1, 3.3, INK, edge=0)
        oval(x-1.2, y-.8, 1.5, 1.7, '#ffffff', edge=0)
        line(INK, 1.9, x-5.8, y-3, x-2, y-5.8, x+3, y-5.4, x+5.8, y-2.6)


def nose(y, skin, w=4.6):
    oval(64, y, w, w*.82, skin, edge=1, exposure=42)
    oval(62.6, y-1.2, 1.3, .9, '#fff6df', edge=0)


def pointy_hat(col, band, tip, brim_y=52):
    cone = [(33, brim_y), (40, 34), (50, 18), (62, 7)]+tip+[(85, 30), (95, brim_y)]
    shape(cone, col, 2.3, True, exposure=5)
    with within(cone, True):
        fold(5, 84, 20, 74, 25, 62, 23)
        fold(5, 88, 30, 92, 42, 90, 54)
        fold(3.5, 52, 22, 46, 34, 42, 46, light=True)
        blob(band, 28, brim_y-13, 64, brim_y-7, 100, brim_y-14, 102, brim_y+1, 64, brim_y+6, 26, brim_y+1, edge=1.6)
    brim = [(6, brim_y+4), (22, brim_y-4), (44, brim_y-1), (64, brim_y), (84, brim_y-1), (106, brim_y-4), (122, brim_y+4),
            (106, brim_y+10), (84, brim_y+9), (64, brim_y+8), (44, brim_y+9), (22, brim_y+10)]
    wash('#12071f', .7, 2.2, [(x, y+5) for x, y in brim])
    shape(brim, col, 2.2, True, exposure=20)


def portrait_wizard_herbalist():
    cut = medallion(G, E, '#d8f08a', R)
    with within(cut):
        blob(MOSS, 14, 124, 24, 102, 44, 92, 64, 94, 84, 92, 104, 102, 114, 124, edge=2)
        fold(4, 34, 100, 30, 112, 30, 122)
        fold(4, 94, 100, 98, 112, 98, 122)
        # ginger braids and beard
        for s in (-1, 1):
            for i in range(4):
                oval(64+s*(25+i*1.4), 70+i*9.5, 7.2-i*.7, 6.4, GINGER, s*20, 1.3, exposure=-s*12)
            oval(64+s*30, 106, 4.4, 3, E, edge=1)
        visage(69, FAIR, '#3f9d4a')
        blob(GINGER, 42, 75, 42, 75, 50, 82, 64, 80, 78, 82, 86, 75, 86, 75, 85, 92, 76, 104, 64, 113, 64, 113, 52, 104, 43, 92,
             edge=1.7)
        for c in [(52, 88, 55, 98, 61, 106), (64, 90, 64, 100, 64, 110), (76, 88, 73, 98, 67, 106)]:
            fold(1.8, *c)
        blob(GINGER, 64, 80, 54, 77, 45, 83, 45, 83, 54, 87, 64, 84, 74, 87, 83, 83, 83, 83, 74, 77, edge=1.3, exposure=45)
        nose(77, FAIR, 5.4)
        for s in (-1, 1):
            line('#a1441f', 3, 64+s*4.5, 61.5, 64+s*10, 59.8, 64+s*15, 61.5)
    pointy_hat(E, H, [(78, 5), (94, 14), (94, 14), (82, 19)])
    # foraged trimmings
    leaf(40, 43, 20, 31, MOSS)
    leaf(42, 44, 28, 20, E)
    mushroom(45, 36, .86, R)
    lily(83, 42, 9.5, V)
    seal(E)


def portrait_wizard_astromancer():
    cut = medallion(G, INDI, '#8f8cff', B)
    for x, y, r in [(30, 78, 4), (98, 82, 5), (27, 94, 3), (102, 66, 3)]:
        star(x, y, r)
    with within(cut):
        # long silver hair falls behind the robe
        blob(SNOW, 40, 56, 30, 74, 32, 96, 24, 112, 44, 116, 64, 108, 84, 116, 104, 112, 96, 96, 98, 74, 88, 56, edge=2,
             exposure=-20)
        blob(INDI, 20, 126, 32, 106, 48, 97, 64, 101, 80, 97, 96, 106, 108, 126, edge=2, exposure=10)
        blob(G, 46, 96, 64, 103, 82, 96, 84, 102, 64, 110, 44, 102, edge=1.4)
        visage(72, DEEP, '#4bb8ff', '#ff6a7e')
        for s in (-1, 1):
            blob(SNOW, 64+s*22, 58, 64+s*28, 74, 64+s*25, 92, 64+s*31, 108, 64+s*22, 104, 64+s*18, 88, 64+s*20, 74, 64+s*12, 60,
                 edge=1.5, exposure=10)
            fold(1.6, 64+s*23, 68, 64+s*22, 84, 64+s*25, 100)
            line('#f4f4ff', 2.6, 64+s*5, 64.5, 64+s*10, 62.6, 64+s*15, 64.5)
        nose(80, DEEP, 3.4)
        line('#5e1f2e', 1.9, 59, 86.5, 64, 88.5, 69.5, 86)
        # constellation freckles and a brass monocle
        for x, y in [(48, 82), (52, 85), (47, 87)]:
            oval(x, y, 1, 1, '#ffe9a0', edge=0)
        ring(73.5, 73, 9, 9.6, G, 2.4)
        line('#ffd573', 1.3, 82, 77, 86, 88, 84, 98)
    pointy_hat(INDI, G, [(80, 3), (98, 11), (104, 24), (104, 24), (92, 19), (83, 21)])
    oval(104, 28, 4.6, 4.6, C, edge=1.4)
    crescent(64, 28, 9.5, G, -25, edge=1.3, exposure=25)
    star(69, 25, 5)
    gem(64, 45, 5.5, 6.5, C)
    for x, y, r in [(80, 32, 4), (50, 33, 3), (25, 56, 3.4), (102, 56, 3.4), (76, 13, 3.4)]:
        star(x, y, r)
    seal(B)


def portrait_tailor_quartermaster():
    cut = medallion(G, V, '#ffb0a0', G)
    with within(cut):
        # waistcoat over a linen shirt
        blob(P, 14, 126, 24, 102, 46, 92, 64, 96, 82, 92, 104, 102, 114, 126, edge=2)
        for s in (-1, 1):
            shape([(64+s*a, b) for a, b in [(1, 126), (4, 110), (15, 94), (27, 97), (30, 126)]], R, 1.7, exposure=-10)
        oval(64, 116, 2, 2, G, edge=.8)
        blob(SNOW, 38, 66, 34, 44, 48, 30, 64, 27, 80, 30, 94, 44, 90, 66, 64, 60, edge=2, exposure=-10)
        visage(70, FAIR, '#7a4bc0', '#ff6f5f')
        # side whiskers and curled moustache
        for s in (-1, 1):
            blob(SNOW, 64+s*20, 60, 64+s*27, 66, 64+s*28, 80, 64+s*22, 90, 64+s*17, 86, 64+s*20, 76, edge=1.5)
            blob(SNOW, 64, 80, 64+s*9, 78, 64+s*17, 82, 64+s*23, 76, 64+s*21, 86, 64+s*10, 89, 64+s*2, 86, edge=1.5, exposure=30)
            line('#c9cbe6', 3, 64+s*4, 61, 64+s*10, 58.5, 64+s*16, 61)
            ring(64+s*10, 71.5, 9, 9, G, 2.3)
        line(INK, 3.4, 61.4, 70, 66.6, 70)
        line('#ffd573', 1.8, 61, 70, 67, 70)
        nose(77.5, FAIR, 5)
        line('#7c2b3a', 1.8, 60, 91, 64, 92, 68, 91)
        # measuring tape
        tube('#ffd75e', 4.4, 41, 92, 46, 102, 40, 116, 42, 128, edge=1.5)
        tube('#ffd75e', 4.4, 87, 92, 83, 102, 89, 114, 86, 128, edge=1.5)
        for i in range(8):
            y = 96+i*4
            for (a, b) in [(40.5 if i > 2 else 43, y), (87 if i > 2 else 85, y)]:
                line('#8b2f2a', 1.2, a-3.6, b, a+(1 if i % 2 else 3), b)
    # floppy beret with a needle and thread through it
    line(INK, 4.4, 80, 45, 108, 9)
    line('#eaf2ff', 2.4, 80, 45, 108, 9)
    beret = [(28, 47), (18, 34), (26, 17), (48, 8), (76, 9), (98, 20), (102, 38), (94, 48), (64, 42)]
    shape(beret, V, 2.3, True, exposure=6)
    fold(5, 30, 36, 50, 30, 78, 32)
    fold(3.5, 34, 28, 52, 20, 74, 20, light=True)
    fold(4, 92, 24, 94, 36, 86, 42)
    blob(G, 28, 43, 64, 36, 98, 43, 97, 52, 64, 46, 30, 52, edge=1.7)
    line(INK, 3.6, 97, 23, 108, 9)
    line('#ffffff', 2, 97, 23, 108, 9)
    oval(107.5, 9.5, 1, 1.9, INK, 38, 0)
    thread = curve([(108, 9), (117, 18), (110, 30), (116, 42), (108, 50)])
    line(INK, 3.2, *[v for p in thread for v in p])
    line('#ff6752', 1.7, *[v for p in thread for v in p])
    # button badge
    oval(46, 26, 8, 8, C, edge=1.5)
    oval(46, 26, 5.4, 5.4, C, edge=.7, exposure=-35)
    for a, b in [(-1.8, -1.8), (1.8, -1.8), (-1.8, 1.8), (1.8, 1.8)]:
        oval(46+a, 26+b, 1, 1, INK, edge=0)
    oval(62, 7, 4, 3.4, V, edge=1.4)
    seal(R)


def portrait_hacker_phantom():
    cut = medallion(SIL, VOID, '#1f9f78', TERM)
    with within(cut):
        # terminal rain
        for i in range(9):
            x = 26+i*9.5
            for j in range(9):
                if (i*7+j*5+i*j) % 4:
                    y = 36+j*9+(i % 3)*3
                    line('#2f9f78' if (i+j) % 3 else '#7dffc0', 1.5, x, y, x, y+(4 if (i*j) % 2 else 1.6))
        cloak = [(12, 126), (20, 104), (38, 92), (64, 88), (90, 92), (108, 104), (116, 126)]
        shape(cloak, VOID, 2, True, exposure=28)
        for s in (-1, 1):
            fold(5, 64+s*20, 94, 64+s*26, 108, 64+s*24, 122, alpha=.7)
            neon(GLOW, 1.6, 64+s*36, 118, 64+s*36, 108, 64+s*28, 100)
            node(64+s*27, 99, 1.8)
    hood = [(33, 84), (28, 58), (36, 32), (50, 15), (68, 4), (68, 4), (80, 17), (93, 34), (100, 58), (95, 84), (82, 98), (64, 104),
            (46, 98)]
    shape(hood, VOID, 2.5, True, exposure=42)
    with within(hood, True):
        fold(6, 66, 10, 48, 26, 38, 52, light=True, alpha=.2)
        fold(6, 72, 12, 88, 34, 94, 62, alpha=.7)
        fold(4, 36, 74, 44, 92, 60, 100, alpha=.7)
    face = [(42, 80), (38, 58), (46, 38), (64, 27), (82, 38), (90, 58), (86, 80), (64, 96)]
    shape(face, D, 2, True, exposure=-80)
    line('#9ff0d2', 1.6, *[v for p in curve(face[:5]) for v in (p[0]-1, p[1]-1)])
    with within(face, True):
        glow(64, 62, 30, '#13805f', .5)
        for y in range(30, 98, 4):
            line('#0a2a2c', 1.1, 36, y, 92, y)
        # a mask of pixels: slanted eyes and a broken grin
        for s in (-1, 1):
            shape([(64+s*a, b) for a, b in [(5, 64), (20, 55), (22, 60), (17, 68), (7, 69)]], TERM, 1, exposure=48)
            line('#f4ffee', 2, 64+s*9, 65.5, 64+s*18, 60.5)
        for i, d in enumerate([0, 3, 4.5, 4.5, 5.5, 3, 0]):
            x = 49+i*5
            if i != 4:
                poly('#59ffb4', x-1.9, 78+d, x+1.9, 78+d, x+1.9, 81.5+d, x-1.9, 81.5+d, edge=0)
        glow(64, 64, 34, GLOW, .22)
    # the hood itself drops a few sectors
    for x, y, r, c in [(103, 40, 3.6, VOID), (109, 32, 2.6, TERM), (100, 28, 2.2, TERM), (112, 45, 2, VOID), (25, 46, 2.8, TERM),
                       (20, 38, 2, VOID)]:
        poly(c, x-r, y-r, x+r, y-r, x+r, y+r, x-r, y+r, edge=1.2, exposure=45)
    seal(TERM)


# ---------------------------------------------------------------- relics and trophies

def relic_floppy_monolith_key():
    # bit-toothed blade
    poly(G, 59, 66, 69, 66, 69, 119, 64, 125, 59, 119, edge=2)
    poly(G, 68, 92, 84, 92, 84, 99, 77, 99, 77, 104, 86, 104, 86, 113, 68, 113, edge=2)
    line('#fff3b5', 1.4, 62, 78, 62, 118)
    line('#a5531f', 1.5, 66.5, 78, 66.5, 118)
    for y in (76, 82):
        oval(64, y, 9, 3.4, G, edge=1.4)
    glow(64, 38, 44, GLOW, .3, under=True)
    # standing-stone floppy
    slab = [(32, 5), (88, 3), (97, 13), (99, 70), (92, 75), (34, 74), (29, 68)]
    shape(slab, STONE, 2.5, exposure=-8)
    poly(STONE, 32, 5, 88, 3, 91, 7, 36, 9, edge=0, exposure=70)
    # shutter
    poly(SIL, 43, 5, 81, 4, 81, 28, 43, 29, edge=1.7, exposure=20)
    poly(D, 64, 8, 74, 8, 74, 25, 64, 25, edge=1.1, exposure=-55)
    # rune label
    poly(D, 39, 36, 90, 35, 91, 69, 39, 69, edge=1.6, exposure=-40)
    with within([(39, 36), (90, 35), (91, 69), (39, 69)]):
        glow(65, 52, 32, GLOW, .3)
        neon(GLOW, 2, 65, 39, 77, 52, 65, 65, 53, 52, 65, 39)
        neon(GLOW, 1.5, 53, 52, 45, 52, 45, 42)
        neon(GLOW, 1.5, 77, 52, 85, 52, 85, 62)
        node(45, 42, 1.6)
        node(85, 62, 1.6)
        oval(65, 52, 4, 4, TERM, edge=.9, exposure=45)
    # age: cracks, chips and moss
    line(INK, 1.5, 98, 30, 91, 27, 93, 20, 87, 14)
    line(INK, 1.4, 31, 30, 36, 25, 34, 18)
    for x, y, r in [(33, 71, 6), (41, 75, 5), (94, 71, 5), (31, 62, 3.6)]:
        oval(x, y, r, r*.72, MOSS, edge=1.1)
    leaf(36, 72, 22, 78, E)


def relic_wisp_lantern_familiar():
    # gauzy wings
    for s in (-1, 1):
        for a, b, c, d in [(56, 34, 22, 9), (52, 66, 17, 8)]:
            shape([(64+s*22, 62), (64+s*36, b-6), (64+s*a, b-c*.3), (64+s*(a+2), b+d), (64+s*38, b+c)], C, 1.8, True, exposure=20)
            line('#e8ffff', 1.4, 64+s*26, 60, 64+s*(a-6), b+1)
    ring(64, 14, 10, 10, G, 4)
    poly(G, 57, 21, 71, 21, 76, 30, 52, 30, edge=1.7)
    blob(G, 36, 44, 36, 44, 48, 30, 64, 26, 80, 30, 92, 44, 92, 44, 64, 49, edge=2.2)
    glow(64, 72, 46, '#5fe8ff', .45, under=True)
    glass = [(39, 46), (89, 46), (93, 72), (86, 98), (42, 98), (35, 72)]
    shape(glass, INDI, 2.2, True, exposure=-45)
    with within(glass, True):
        glow(64, 74, 32, '#6ff0ff', .8)
        # the wisp
        wisp = [(66, 47), (66, 47), (72, 58), (82, 66), (83, 80), (76, 91), (64, 95), (51, 91), (45, 79), (48, 67), (57, 60)]
        shape(wisp, C, 1.7, True, exposure=30)
        blob('#e6ffff', 64, 64, 73, 72, 75, 82, 64, 91, 53, 82, 55, 71, edge=0)
        for s in (-1, 1):
            oval(64+s*7, 77, 2.8, 4.2, INK, edge=0)
            oval(64+s*7-1, 75.2, 1.1, 1.4, '#ffffff', edge=0)
            oval(64+s*12, 83, 2.6, 1.6, '#ff9fb8', edge=0)
        line(INK, 1.5, 61.5, 83, 64, 85, 66.5, 83)
    line('#ffffff', 2.4, 42, 58, 40, 72, 43, 84)
    for s in (-1, 1):
        tube(G, 2.4, 64+s*26, 44, 64+s*30.5, 72, 64+s*23, 100, edge=1.5)
    poly(G, 38, 96, 90, 96, 96, 110, 88, 117, 40, 117, 32, 110, edge=2.2)
    line('#8b3f22', 1.5, 36, 109, 92, 109)
    gem(64, 107, 7, 7.5, V)
    for x in (44, 84):
        oval(x, 103, 2, 2, C, edge=.8)
    star(98, 88, 6)
    star(28, 86, 4.5)


def relic_cove_compass_charm():
    # rope loop with a knot
    tube(WICK, 3.8, 57, 27, 43, 19, 49, 9, 64, 7, 79, 9, 85, 19, 71, 27, edge=1.8)
    stitches('#84502e', 1.5, 56, 26, 44, 19, 50, 10, 64, 8, 78, 10, 84, 19, 72, 26, dash=1.8, gap=2.8)
    oval(64, 26, 11, 6.5, WICK, edge=1.7)
    # scallop charms
    for s in (-1, 1):
        shape([(64+s*a, b) for a, b in [(28, 106), (28, 106), (46, 100), (53, 110), (47, 121), (36, 123), (28, 116)]], FLESH, 1.8,
              True, exposure=25)
        for a, b in [(48, 106), (49, 113), (42, 119)]:
            line('#a83a63', 1.3, 64+s*29, 109, 64+s*a, b)
    oval(64, 74, 45, 45, G, edge=2.4)
    for i in range(16):
        a = i*pi/8
        line('#8b3f22', 1.6, 64+39.5*sin(a), 74-39.5*cos(a), 64+43*sin(a), 74-43*cos(a))
    dial = [(64+36*sin(t), 74-36*cos(t)) for t in np.arange(0, 2*pi, .1)]
    shape(dial, C, 1.8, exposure=-35)
    with within(dial):
        # moonlit cove under the glass
        poly(INDI, 20, 34, 108, 34, 108, 72, 20, 72, edge=0, exposure=-25)
        crescent(82, 54, 7.5, '#fff3c0', -30, edge=0)
        for x, y, r in [(46, 50, 3.6), (62, 44, 2.6), (38, 63, 2.6)]:
            star(x, y, r)
        for i, (y, c, e) in enumerate([(73, C, 0), (84, B, 30), (96, C, -45)]):
            wave = [(20+t*4, y+3*sin(t*.72+i*2)) for t in range(23)]
            shape(wave+[(110, 114), (18, 114)], c, 1.1, exposure=e)
            line('#eaffff', 1.4, *[v for a, b in wave for v in (a, b+1.6)])
    # rose and needle
    shape([(64+sin(i*pi/4)*k, 74-cos(i*pi/4)*k) for i, k in enumerate([15, 5]*4)], P, 1.2)
    t = 32*pi/180
    u, v = sin(t), -cos(t)
    for sgn, c in [(1, R), (-1, SIL)]:
        shape([(64+sgn*u*32, 74+sgn*v*32), (64-v*6.5, 74+u*6.5), (64+v*6.5, 74-u*6.5)], c, 1.5, exposure=25)
    oval(64, 74, 5, 5, G, edge=1.2)
    line('#ffffff', 2.4, 33, 68, 38, 55, 47, 46)
    for a in range(4):
        x, y = 64+45*sin(a*pi/2), 74-45*cos(a*pi/2)
        gem(x, y, 5, 6.5, C)
    oval(64, 119, 5.4, 5.4, SNOW, edge=1.4)


def trophy_moss_golem_core():
    glow(64, 68, 62, '#9dff7a', .4, under=True)
    # shattered boulder shell
    rocks = [([(26, 34), (50, 14), (64, 34), (46, 52), (28, 54)], 30), ([(54, 12), (86, 10), (100, 28), (80, 44), (66, 32)], 10),
             ([(103, 32), (119, 56), (112, 78), (88, 70), (84, 46)], -25), ([(110, 83), (102, 106), (78, 118), (74, 94), (88, 76)], -50),
             ([(70, 97), (72, 119), (44, 117), (26, 102), (46, 86)], -40), ([(22, 98), (9, 74), (22, 56), (42, 58), (44, 82)], 5)]
    shape([(36, 32), (88, 30), (104, 64), (88, 102), (42, 102), (24, 66)], D, 0, exposure=-70)
    glow(64, 66, 44, '#b7ff6a', .75)
    # heart crystal
    core = [(64, 38), (84, 54), (82, 80), (64, 96), (45, 80), (43, 54)]
    shape(core, E, 2, exposure=20)
    for a, b, e in [(0, 1, 5), (1, 2, -35), (2, 3, -60), (3, 4, -15), (4, 5, 40), (5, 0, 70)]:
        shape([core[a], core[b], (62, 64)], E, .8, exposure=e)
    glow(63, 64, 22, '#f4ffc0', .8)
    star(63, 64, 19, '#ffffff')
    for pts, e in rocks:
        shape(pts, STONE, 2.3, exposure=e)
        cx, cy = np.mean(pts, axis=0)
        a, b, c = pts[0], pts[1], pts[2]
        shape([a, b, (cx, cy)], STONE, .7, exposure=e+45)
        shape([b, c, (cx, cy)], STONE, .7, exposure=e+8)
    # inner faces catch the light
    for c in [(48, 51, 64, 35, 79, 43), (86, 48, 89, 69), (87, 78, 76, 93), (69, 98, 48, 87), (45, 81, 43, 60)]:
        neon('#a6f25e', 1.6, *c, core='#f6ffd0')
    # rune chiselled in the brow
    neon('#a6f25e', 1.5, 78, 20, 84, 27, 90, 20, core='#f6ffd0')
    neon('#a6f25e', 1.5, 18, 72, 26, 76, 26, 86, core='#f6ffd0')
    # moss and sprouts
    for x, y, r in [(34, 27, 9), (46, 18, 9), (57, 17, 7), (26, 36, 7), (66, 12, 8), (78, 9, 8), (90, 13, 6), (108, 40, 5.5),
                    (114, 49, 5), (30, 106, 7), (40, 113, 7), (52, 117, 5), (12, 70, 5)]:
        oval(x, y, r, r*.68, MOSS, edge=1.3, exposure=8)
        for i in range(3):
            oval(x-r*.5+i*r*.45, y-r*.2+(i % 2)*2, 1, 1, '#eaf59a', edge=0)
    line(INK, 3.6, 34, 24, 27, 13)
    line('#9fd44a', 2, 34, 24, 27, 13)
    leaf(27, 14, 10, 12, E)
    leaf(27, 14, 34, 3, E)
    mushroom(98, 104, .7, C)


def trophy_mimic_fang():
    # gum root
    blob(FLESH, 24, 30, 22, 14, 40, 7, 62, 10, 82, 6, 97, 16, 96, 34, 84, 46, 58, 50, 36, 46, edge=2.3, exposure=-10)
    fold(4, 28, 34, 44, 44, 70, 44)
    for x, y, r in [(38, 17, 3.4), (56, 18, 2.4), (76, 15, 3)]:
        oval(x, y, r*1.3, r*.8, '#ffe3dd', -15, 0)
    # small neighbour teeth
    for s in [(27, 38, 40, 42, 30, 62), (82, 42, 95, 34, 97, 58)]:
        poly(P, *s, edge=1.7)
    fang = [(36, 38), (36, 38), (58, 31), (84, 37), (84, 37), (88, 62), (84, 88), (70, 109), (48, 123), (48, 123), (58, 98), (54, 76),
            (43, 58)]
    shape(fang, P, 2.5, True, exposure=14)
    with within(fang, True):
        wash('#6c2f4a', .6, 4, [(84, 40), (92, 64), (84, 96), (60, 120), (74, 92), (78, 64)])
        wash('#8a3350', .55, 3, [(34, 32), (86, 32), (86, 44), (60, 40), (38, 46)])
        fold(3, 50, 48, 62, 70, 64, 96, light=True, alpha=.7)
        line('#8d5a44', 1.5, 68, 40, 72, 52, 69, 60, 74, 70)
        line('#8d5a44', 1.2, 72, 52, 77, 57)
        # venom sheen at the point
        wash('#b64bff', .75, 3, [(46, 126), (60, 100), (74, 104), (60, 120)])
    line('#fffdf0', 2.6, 47, 53, 56, 68, 60, 84)
    glow(47, 117, 14, '#dd54ff', .45, under=True)
    blob(V, 45, 116, 45, 116, 49, 122, 45, 125, 41, 122, edge=1, exposure=30)
    # the chest it pretended to be: gold band and lock plate
    band = [(27, 36), (56, 28), (90, 35), (92, 50), (58, 43), (28, 52)]
    wash('#2a0b2a', .6, 2, [(x, y+4) for x, y in band])
    shape(band, G, 2.1, True)
    stitches('#8b3f22', 1.2, 30, 48, 58, 39.5, 90, 46, dash=1.4, gap=4)
    poly(G, 48, 26, 71, 26, 73, 47, 60, 55, 47, 47, edge=1.9, exposure=12)
    oval(60, 36, 4.2, 4.6, INK, edge=0)
    line(INK, 3.4, 60, 36, 60, 46)
    # an eye still watching from the keyhole
    oval(60, 36, 2, 2.6, '#ff6752', edge=0)
    oval(60, 36, .7, 2, INK, edge=0)
    # splinters of lacquered wood
    poly(H, 90, 32, 108, 26, 112, 34, 104, 37, 110, 43, 92, 47, edge=1.8)
    poly(H, 28, 34, 12, 28, 15, 36, 8, 42, 20, 45, 28, 49, edge=1.8)
    line('#ffbe72', 1.2, 94, 37, 106, 31)
    line('#ffbe72', 1.2, 14, 33, 25, 39)


def trophy_fen_toad_pearl():
    # lily pad seat
    oval(64, 108, 57, 14, E, edge=2.2, exposure=-35)
    line('#bff08a', 1.3, 14, 108, 36, 114)
    line('#bff08a', 1.3, 114, 108, 92, 114)
    # throat and body
    blob(MOSS, 18, 84, 14, 66, 24, 48, 44, 38, 64, 40, 84, 38, 104, 48, 114, 66, 110, 84, 98, 106, 64, 114, 30, 106, edge=2.5,
         exposure=8)
    # eyes on their domes
    for s in (-1, 1):
        x = 64+s*31
        oval(x, 35, 18, 18, MOSS, edge=2.3, exposure=14 if s < 0 else -8)
        oval(x, 34, 12.5, 12.5, G, edge=1.7, exposure=25)
        oval(x, 34, 9.8, 3.6, INK, edge=0)
        oval(x-4, 29, 3, 2, '#ffffff', -20, 0)
        blob(MOSS, x-18, 32, x-18, 32, x, 16, x+18, 32, x+18, 32, x, 24, edge=1.6, exposure=20)
    # mouth, tongue and the pearl it guards
    mouth = [(20, 66), (20, 66), (42, 61), (64, 60), (86, 61), (108, 66), (108, 66), (98, 88), (82, 100), (64, 104), (46, 100), (30, 88)]
    shape(mouth, FLESH, 2.2, True, exposure=-70)
    with within(mouth, True):
        wash('#1c0418', .75, 4, [(20, 60), (108, 60), (104, 78), (64, 74), (24, 78)])
        blob(FLESH, 34, 96, 44, 84, 64, 82, 84, 84, 94, 96, 84, 110, 44, 110, edge=1.4, exposure=30)
        glow(64, 78, 38, '#d8c8ff', .6)
    glow(64, 80, 32, '#eadcff', .5)
    oval(64, 79, 19.5, 19.5, SNOW, edge=2.1, exposure=34)
    ball = [(64+19*sin(t), 79-19*cos(t)) for t in np.arange(0, 2*pi, .1)]
    with within(ball):
        wash('#ff9fd0', .5, 4, [(64, 86), (84, 74), (84, 92), (68, 100), (56, 96)])
        wash('#6fe6ff', .5, 4, [(44, 84), (56, 92), (62, 100), (48, 98)])
        wash('#fff2a8', .5, 4, [(62, 60), (82, 66), (78, 76), (66, 72)])
    oval(57, 71, 6, 4.2, '#ffffff', -35, 0)
    star(74, 70, 9, '#ffffff')
    # lip light, nostrils, warts and front toes
    lip = curve([(22, 65), (42, 58.5), (64, 57.5), (86, 58.5), (106, 65)])
    line('#eef59a', 1.6, *[v for p in lip for v in p])
    for s in (-1, 1):
        oval(64+s*5, 50, 1.5, 2, INK, s*20, 0)
        for a, b, r in [(17, 52, 2.6), (42, 57, 3), (47, 73, 2.6), (45, 82, 1.9)]:
            oval(64+s*a, b, r, r*.85, MOSS, edge=.9, exposure=60)
        for d in (-9, 0, 9):
            tube(MOSS, [4.4, 3.4], 64+s*34, 100, 64+s*36+d, 113, edge=1.6, exposure=20)
            oval(64+s*36+d, 114, 3.9, 3.4, MOSS, edge=1.3, exposure=45)
    lily(108, 101, 12, V)


# ---------------------------------------------------------------- finish, check, sheet

ICONS = [f.__name__ for f in (
    pack_apprentice_satchel, pack_herbalist_wicker, pack_alchemist_vialpack, pack_oracle_reliquary, pack_sector_zero_techpack,
    outfit_starlight_mantle, outfit_fen_herbalist_poncho, outfit_oracle_crimson_robe, outfit_hacker_circuit_cloak,
    cosmetic_crescent_wizard_hat,
    staff_herbalist_root, staff_oracle_crescent, staff_hacker_sector, shield_aegis_buckler,
    portrait_wizard_herbalist, portrait_wizard_astromancer, portrait_tailor_quartermaster, portrait_hacker_phantom,
    relic_floppy_monolith_key, relic_wisp_lantern_familiar, relic_cove_compass_charm, trophy_moss_golem_core, trophy_mimic_fang,
    trophy_fen_toad_pearl)]
TILT = {'staff_herbalist_root': -40, 'staff_oracle_crescent': -40, 'staff_hacker_sector': -40, 'relic_floppy_monolith_key': 24,
        'pack_apprentice_satchel': 4, 'cosmetic_crescent_wizard_hat': 4, 'shield_aegis_buckler': -8, 'trophy_mimic_fang': 6}


def render(key):
    K.im = Image.new('RGBA', (N, N))
    globals()[key]()
    art = K.im
    ink = np.asarray(art)[..., 3] > 170
    assert not (ink[0].any() or ink[-1].any() or ink[:, 0].any() or ink[:, -1].any()), key+' runs off the canvas'
    if key in TILT:
        art = art.rotate(TILT[key], Image.Resampling.BICUBIC, expand=True)
    # Fit the solid paint to the 98 px frame of the first set; glow may spill past it.
    l, t, r, b = art.getchannel('A').point(lambda a: 255 if a > 170 else 0).getbbox()
    k = 98*S/max(r-l, b-t)
    art = art.resize((round(art.width*k), round(art.height*k)), Image.Resampling.LANCZOS)
    result = Image.new('RGBA', (N, N))
    result.paste(art, (round(N/2-(l+r)/2*k), round(N/2-(t+b)/2*k)))
    lit = ImageChops.multiply(result.convert('L').point(lambda x: max(0, (x-180)*3)), result.getchannel('A'))
    halo = result.filter(ImageFilter.GaussianBlur(3*S))
    halo.putalpha(lit.filter(ImageFilter.GaussianBlur(3*S)).point(lambda x: x*.64))
    return Image.alpha_composite(halo, result).resize((128, 128), Image.Resampling.LANCZOS)


def check():
    found = {p.stem for p in OUT.glob('*.png')}
    assert found == set(ICONS), found ^ set(ICONS)
    for key in ICONS:
        icon = Image.open(OUT/(key+'.png'))
        px = np.asarray(icon).astype(float)
        a = px[..., 3]
        solid = px[a > 200][:, :3]
        colors = len(np.unique((solid//16).astype(int), axis=0))
        border = max(a[0].max(), a[-1].max(), a[:, 0].max(), a[:, -1].max())
        assert icon.size == (128, 128) and icon.mode == 'RGBA', key
        assert .12 < (a > 128).mean() < .9 and border < 24, (key, (a > 128).mean(), border)
        assert solid.std(0).min() > 25 and colors > 100, (key, solid.std(0), colors)
        print(f'{key:32} cover {(a > 128).mean():4.0%}  std {solid.std():3.0f}  colors {colors:4}  edge alpha {border:2.0f}')


def sheet():
    tw, th, pad, top = 236, 214, 24, 76
    art = Image.new('RGB', (tw*6+pad*2, th*4+pad*2+top), '#131426')
    draw = ImageDraw.Draw(art)

    def font(name, size):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            return ImageFont.load_default(size=size)
    draw.text((pad+6, 24), '16  Painted icons', '#ffe2a0', font('georgiab.ttf', 30))
    draw.text((art.width-pad-6, 46), '24 icons, 128 px and 48 px', '#a9abc8', font('segoeui.ttf', 17), anchor='rm')
    for j, key in enumerate(ICONS):
        x, y = pad+j % 6*tw, top+pad+j//6*th
        draw.rounded_rectangle((x+5, y+5, x+tw-5, y+th-5), 10, '#232640', '#434766', 1)
        icon = Image.open(OUT/(key+'.png'))
        art.paste(icon, (x+22, y+26), icon)
        small = icon.resize((48, 48), Image.Resampling.LANCZOS)
        art.paste(small, (x+166, y+92), small)
        draw.text((x+tw/2, y+th-26), key, '#ece0cc', font('consola.ttf', 13), anchor='mm')
    SHEET.parent.mkdir(parents=True, exist_ok=True)
    art.save(SHEET)


if __name__ == '__main__':
    args = sys.argv[1:]
    OUT.mkdir(parents=True, exist_ok=True)
    for name in [] if args == ['--check'] else args or ICONS:
        assert name in ICONS, name
        render(name).save(OUT/(name+'.png'))
    check()
    sheet()
    print(len(ICONS), 'icons,', SHEET)
