"""Paint the 24 v4 extra icons. Run with Python 3.10+, Pillow and numpy.

Shares the brush, palette and bloom of ../render_item_icons.py, and adds soft volume
shading, clipped scenes and glows for the badges and creatures.

    python render_icons_v4_extra.py            all icons and the contact sheet
    python render_icons_v4_extra.py comp_ ...  only names containing these words
"""
import sys
from math import acos, atan2, cos, hypot, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import render_item_icons as base
from render_item_icons import INK, LIGHT, N, S, bolt, gem, line, oval, poly, ring, shape, star

LAB = Path(__file__).resolve().parents[2]
OUT = LAB / 'assets/icons_v4_extra'
SHEET = LAB.parents[1] / 'docs/phase7_asset_pack/sheet_30_icons_extra.png'

NAMES = '''biome_sanctuary biome_citadel biome_emerald_fen biome_starlit_moor biome_briarwood
biome_waystone_cove biome_moonfall_ruins biome_sector_zero comp_wizard_cat comp_sporeling
comp_moon_owl comp_crystal_fox comp_lantern_stag comp_lunar_moth brew_starlight_tea
brew_moonhoney_jar brew_crescent_pastry brew_voidglass_elixir brew_fen_antidote spell_lunar_rift
spell_crystal_aegis mount_flying_broom mount_aether_skiff relic_arcane_hourglass'''.split()

# Extra paints: shadow, mid, light, sparkle. The base letters keep their meaning.
base.paints.update(
    n='0b0a2e 1b2466 3f5bc0 a9d4ff', m='45457c 9aa4d8 e6e8ff ffffff', o='5a2414 b35a1e f0a13f ffe6a3',
    k='100c22 2c2648 5a5088 b3a4e2', t='07283c 0e6a7c 3ccbc4 cffff0', f='04161c 0c3a35 2a7a52 a4dc7a',
    a='7a2c08 d0700c ffb934 fff3ac', w='5c3414 b07a2c ecc766 fff4bd', q='4a1236 a03468 f07aa0 ffd7e0',
    z='24223e 525472 9699b4 e8eaf2', i='125064 48a8a4 aef2d2 fbfff2')
for key in 'nmoktfawqzi':
    rgb = np.array([list(bytes.fromhex(c)) for c in base.paints[key].split()])
    base.pal[key] = np.stack([np.interp(np.arange(256), [0, 99, 192, 255], ch) for ch in rgb.T], 1)


# ---------------------------------------------------------------- brush helpers

def curve(points, corners=(), closed=True):
    """Catmull-Rom through the points. Indices in corners stay sharp."""
    p = [np.array(q, float) for q in points]
    n = len(p)
    out = []
    for i in range(n if closed else n - 1):
        b, c = p[i], p[(i + 1) % n]
        a = p[i - 1] if (closed or i) else b
        d = p[(i + 2) % n] if (closed or i + 2 < n) else c
        if i in corners:
            a = b
        if (i + 1) % n in corners:
            d = c
        for t in np.arange(0, 1, .08):
            out.append(b + .5*t*(c-a + t*(2*a-5*b+4*c-d + t*(3*(b-c)+d-a))))
    if not closed:
        out.append(p[-1])
    return [tuple(q) for q in out]


def path(spec, flip=False):
    """'x,y x,y! ...' as a closed outline. A trailing ! marks a sharp corner."""
    pts, corners = [], set()
    for i, word in enumerate(spec.split()):
        if word.endswith('!'):
            corners.add(i)
        x, y = map(float, word.rstrip('!').split(','))
        pts.append((128 - x if flip else x, y))
    return curve(pts, corners)


def sym(spec):
    """Right half of an outline, top to bottom, mirrored about x = 64."""
    words = spec.split()
    left = [f"{128 - float(w.split(',')[0])},{w.split(',')[1]}" for w in reversed(words)
            if float(w.split(',')[0]) != 64]
    return path(' '.join(words + left))


def blur(a, sigma):
    """Gaussian blur in float, so shallow slopes do not band."""
    pad = int(sigma*2.5)
    a = np.pad(a, pad)
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.rfftfreq(a.shape[1])[None]
    k = np.exp(-2*(pi*sigma)**2*(fx*fx + fy*fy))
    return np.fft.irfft2(np.fft.rfft2(a)*k, a.shape)[pad:-pad, pad:-pad]


def vol(points, col, edge=1.7, depth=6, exposure=0, rim=1.0):
    """Rounded form lit from the upper left, with a reflected rim at the lower right."""
    pts = [base.pt(*q) for q in points]
    if edge:
        ImageDraw.Draw(base.im).line(pts + pts[:2], INK, round(edge*S*2), joint='curve')
    mask = Image.new('L', (N, N))
    ImageDraw.Draw(mask).polygon(pts, 255)
    box = mask.getbbox()
    if not box:
        return
    l, t, r, b = box
    m = np.asarray(mask.crop(box), float)/255
    d = depth*S
    gy, gx = np.gradient(np.pad(blur(np.pad(m, 4), d), 0))
    gy, gx = gy[4:-4, 4:-4]*d*3.1, gx[4:-4, 4:-4]*d*3.1
    nz = 1/np.sqrt(1 + gx*gx + gy*gy)
    nx, ny = -gx*nz, -gy*nz
    lamb = nx*-.55 + ny*-.62 + nz*.56
    light = 48 + 150*np.clip(lamb, -.25, 1) + 70*np.clip(lamb - .8, 0, 1)*5
    light += rim*150*np.clip(nx*.66 + ny*.5 - .5, 0, 1)*2
    v = np.linspace(0, 1, b - t)[:, None]
    grain = base.grain[t:b, l:r]
    light += exposure - 26*v + grain*.9
    rgb = base.pal[col][np.clip(light, 0, 255).astype(int)] + grain[..., None]*.6
    base.im.paste(Image.fromarray(np.clip(rgb, 0, 255).astype('uint8')), box, mask.crop(box))


def blob(x, y, w, h, col, rot=0, **kw):
    a = rot*pi/180
    vol([(x + w*cos(t)*cos(a) - h*sin(t)*sin(a), y + w*cos(t)*sin(a) + h*sin(t)*cos(a))
         for t in np.arange(0, 6.28, .1)], col, **kw)


def ribbon(coords, widths):
    """Outline of a tapered stroke along x,y pairs. Widths are spread along its length."""
    c = np.array(curve(list(zip(coords[::2], coords[1::2])), closed=False))
    d = np.gradient(c, axis=0)
    d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
    w = np.interp(np.linspace(0, 1, len(c)), np.linspace(0, 1, len(widths)), widths)[:, None]/2
    n = np.stack([-d[:, 1], d[:, 0]], 1)*w
    return [tuple(q) for q in np.concatenate([c + n, (c - n)[::-1]])]


def tube(col, coords, widths, **kw):
    vol(ribbon(coords, widths), col, **{'depth': max(1.2, max(widths)*.3), 'edge': 1.4, **kw})


def stroke(col, coords, widths):
    """Flat tapered brush mark with no outline."""
    shape(ribbon(coords, widths), col, 0)


def moon(x, y, r, col, rot=0, bite=.42, inner=.82, fn=None, **kw):
    a = acos((bite**2 + 1 - inner**2)/(2*bite))
    b = atan2(sin(a), cos(a) - bite)
    pts = [(cos(t), sin(t)) for t in np.linspace(a, 2*pi - a, 40)]
    pts += [(bite + inner*cos(t), inner*sin(t)) for t in np.linspace(2*pi - b, b, 32)]
    c, s = cos(rot*pi/180), sin(rot*pi/180)
    (fn or vol)([(x + r*(u*c - v*s), y + r*(u*s + v*c)) for u, v in pts], col, **kw)


def glow(x, y, r, col, power=.8, spill=False):
    """Screen a soft light over the paint. With spill it also lights empty canvas."""
    a = np.asarray(base.im).astype(float)
    g = power*np.exp(-((base.X - x)**2 + (base.Y - y)**2)/(r*r)*1.6)
    g[g < .012] = 0
    tint = np.array(list(bytes.fromhex(col.lstrip('#'))), float)
    if spill:
        was = a[..., 3:]/255
        al = was + (1 - was)*g[..., None]
        lit = 255 - (255 - a[..., :3])*(1 - g[..., None]*tint/255)
        a[..., :3] = np.where(al > 0, (lit*was + tint*(al - was))/np.maximum(al, 1e-6), 0)
        a[..., 3:] = al*255
    else:
        a[..., :3] = 255 - (255 - a[..., :3])*(1 - g[..., None]*tint/255)
    base.im = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))


def layer(paint):
    """Run paint() on a blank canvas and return it, leaving the current picture alone."""
    keep = base.im
    base.im = Image.new('RGBA', (N, N))
    paint()
    out, base.im = base.im, keep
    return out


def inside(points, paint):
    """Paint clipped to an outline."""
    art = layer(paint)
    mask = Image.new('L', (N, N))
    ImageDraw.Draw(mask).polygon([base.pt(*q) for q in points], 255)
    art.putalpha(ImageChops.multiply(art.getchannel('A'), mask))
    base.im = Image.alpha_composite(base.im, art)


def ghost(paint, alpha):
    """Paint at reduced opacity."""
    art = layer(paint)
    art.putalpha(art.getchannel('A').point(lambda v: v*alpha))
    base.im = Image.alpha_composite(base.im, art)


def circle(x, y, r, h=None):
    return [(x + r*cos(t), y + (h or r)*sin(t)) for t in np.arange(0, 6.28, .06)]


def sky(*stops, top=14, bottom=98):
    """Painted vertical wash over the whole canvas."""
    rgb = np.array([list(bytes.fromhex(c)) for c in stops], float)
    y = np.clip((base.Y - top)/(bottom - top), 0, 1) + base.grain*.004
    a = np.stack([np.interp(y, np.linspace(0, 1, len(stops)), ch) for ch in rgb.T], 2)
    a += base.grain[..., None]*.9
    base.im = Image.fromarray(np.clip(a, 0, 255).astype('uint8')).convert('RGBA')


def spark(x, y, r, col='#9fdcff', c=LIGHT):
    glow(x, y, r*1.3, col, .55, True)
    star(x, y, r, c)


def eye(x, y, w, h, iris, slit=False, rot=0):
    oval(x, y, w, h, INK, rot, edge=0)
    blob(x, y, w - 1.2, h - 1.2, iris, rot, edge=0, depth=3, exposure=26)
    oval(x, y + .4, w*.24 if slit else w*.56, h*.74 if slit else h*.6, INK, rot, edge=0)
    oval(x - w*.32, y - h*.36, w*.27, h*.27, '#ffffff', edge=0)
    oval(x + w*.3, y + h*.38, w*.13, h*.13, '#ffffff', edge=0)


def lantern(x, y, k=1.0):
    """Small hanging lamp with its ring at x,y."""
    ring(x, y + 1*k, 3*k, 3*k, 'g', 1.5*k)
    poly('g', x - 6*k, y + 9*k, x, y + 3*k, x + 6*k, y + 9*k, edge=1.2)
    poly('a', x - 5*k, y + 9*k, x + 5*k, y + 9*k, x + 6*k, y + 21*k, x - 6*k, y + 21*k, edge=1.2, exposure=50)
    oval(x, y + 15.5*k, 2.4*k, 4*k, '#fffbe0', edge=0)
    line('#7a3a12', 1.1*k, x - 2.8*k, y + 9*k, x - 3.4*k, y + 21*k)
    line('#7a3a12', 1.1*k, x + 2.8*k, y + 9*k, x + 3.4*k, y + 21*k)
    poly('g', x - 7*k, y + 20*k, x + 7*k, y + 20*k, x + 5*k, y + 24*k, x - 5*k, y + 24*k, edge=1.2)
    glow(x, y + 15*k, 17*k, '#ffb040', .75, True)


# ---------------------------------------------------------------- biome waypoint badges

CX, CY, CR = 64, 54, 38      # scene window inside every badge


def badge(metal, jewel, scene, over=None):
    """Map-pin medallion: a ringed scene above a jewelled point."""
    r = CR + 9
    a = acos(r/(123 - CY))
    pin = [(CX + r*sin(t), CY + r*cos(t)) for t in np.linspace(a, 2*pi - a, 70)] + [(CX, 123)]
    shape(pin, metal, 2.2)
    inner = [(CX + (x - CX)*.945, CY + (y - CY)*.945) for x, y in pin]
    ImageDraw.Draw(base.im).line([base.pt(*q) for q in inner + inner[:2]],
                                 base.paints_color(metal), 3, joint='curve')
    for t in (pi/2, pi, 1.5*pi):
        gem(CX + (r - .5)*sin(t), CY + (r - .5)*cos(t), 4.6, 5.6, jewel)
    oval(CX, CY, CR + 2.2, CR + 2.2, INK, edge=0)

    def window():
        scene()
        dist = np.hypot(base.X - CX, base.Y - CY - 1.5)/CR
        dark = 1 - .62*np.clip((dist - .7)/.32, 0, 1)**1.6
        a = np.asarray(base.im).astype(float)
        a[..., :3] *= dark[..., None]
        base.im = Image.fromarray(a.astype('uint8'))
    inside(circle(CX, CY, CR), window)
    line(base.paints_color(metal), .8, *[v for t in np.linspace(.25, 1.35, 20)
                                         for v in (CX + (CR + 1.4)*cos(t), CY + (CR + 1.4)*sin(t))])
    gem(CX, 107, 6.5, 9, jewel)
    if over:
        over()


def stars(*coords, c='#e8f2ff'):
    for x, y, r in zip(coords[::3], coords[1::3], coords[2::3]):
        star(x, y, r, c)


def sanctuary():
    def scene():
        sky('10103c', '2a3c94', '6d7fd6', 'f0b890', bottom=70)
        blob(76, 34, 12, 12, 'm', edge=0, exposure=40)
        glow(76, 34, 30, '#c8d8ff', .7)
        stars(42, 30, 4, 54, 22, 3, 92, 50, 3, 36, 46, 2.5)
        vol(path('20,66! 34,52 48,60 62,54 80,62 94,52 110,64! 110,100! 20,100!'), 'f', edge=0, exposure=-20)
        vol(path('20,76! 64,74 110,76! 110,100! 20,100!'), 'n', edge=0, exposure=26)
        for y, a, b in [(80, 42, 60), (84, 66, 84), (88, 48, 78), (79, 74, 90)]:
            stroke('#ffd9a0' if a > 60 else '#9cc8ff', [a, y, (a + b)/2, y + .8, b, y], [.3, 1.6, .3])
        # arched stone bridge
        vol(path('18,72! 40,60 64,56 88,60 110,72! 110,88! 90,90! 84,76 64,69 44,76 38,90! 18,88!'),
            'z', depth=5, exposure=12)
        for t in np.linspace(-1.05, 1.05, 9):
            line('#3a3858', 1, 64 + 21*sin(t), 90 - 21*cos(t), 64 + 27*sin(t), 90 - 29*cos(t))
        tube('z', [18, 69, 40, 57, 64, 53, 88, 57, 110, 69], [5, 5, 5], exposure=40)
        for x, y in [(40, 57), (88, 57)]:
            poly('h', x - 1.6, y - 17, x + 1.6, y - 17, x + 1.6, y + 3, x - 1.6, y + 3, edge=1)
            poly('a', x - 4.5, y - 27, x + 4.5, y - 27, x + 3.4, y - 16, x - 3.4, y - 16, edge=1.1, exposure=60)
            poly('g', x - 6, y - 26, x, y - 32, x + 6, y - 26, edge=1.1)
            glow(x, y - 21, 17, '#ffae48', .85)
    badge('g', 'c', scene)


def citadel():
    def towers():
        def tower(x, w, top, foot, roof):
            poly('z', x - w, top, x + w, top, x + w, foot, x - w, foot, edge=1.4, exposure=18)
            poly('z', x - w - 2, top - 3, x + w + 2, top - 3, x + w + 1, top + 3, x - w - 1, top + 3,
                 edge=1.2, exposure=40)
            poly('b', x - w - 2.5, top - 3, x, top - roof, x + w + 2.5, top - 3, edge=1.4, exposure=10)
        tower(43, 6, 48, 82, 19)
        tower(86, 6.5, 44, 82, 20)
        tower(64, 9.5, 32, 82, 27)
        poly('z', 33, 63, 97, 63, 100, 84, 28, 84, edge=1.4, exposure=10)
        for x in range(34, 97, 9):
            poly('z', x, 58, x + 5, 58, x + 5, 65, x, 65, edge=1, exposure=30)
        for x, y, h in [(64, 38, 4), (64, 50, 4), (43, 54, 3), (86, 51, 3), (45, 72, 2.6), (83, 72, 2.6)]:
            shape(path(f'{x},{y-h} {x+2.3},{y} {x+2.3},{y+h}! {x-2.3},{y+h}! {x-2.3},{y}'), '#ffd368', .8)
            glow(x, y, 7, '#ffa83c', .7)
        shape(path('64,64 72,72 72,85! 56,85! 56,72'), 'h', 1.4)
        line('#2a1420', 1, 64, 66, 64, 84)
        glow(64, 78, 11, '#ffa040', .45)
        tube('r', [64, 5, 71, 3, 78, 6], [5, 5, 1], edge=1)
        line(INK, 1.4, 64, 2, 64, 9)

    def scene():
        sky('131038', '3a2f86', 'a05aa8', 'ffb27c', bottom=78)
        stars(38, 34, 3.4, 92, 28, 3.4, 48, 26, 2.4)
        vol(path('20,76! 34,46! 46,64! 60,44! 80,62! 94,38! 112,72! 112,100! 20,100!'), 'n', edge=0, depth=4)
        vol(path('20,86! 40,78 64,80 90,78 110,86! 110,100! 20,100!'), 'k', edge=0)
        stroke('#e2b080', [64, 84, 60, 89, 68, 94], [8, 9, 13])
    badge('s', 'b', scene, towers)


def emerald_fen():
    def scene():
        sky('0a3640', '1c7a66', '9be08a', 'f2f7a8', bottom=66)
        glow(66, 48, 24, '#fff6a8', .75)
        for x, w, e in [(32, 7, -20), (46, 5, 0), (86, 5, 0), (98, 8, -20)]:
            tube('f', [x, 78, x + 1, 50, x - 1, 10], [w + 3, w, w], edge=0, exposure=e)
        for x, y, w in [(30, 20, 18), (50, 14, 17), (82, 15, 18), (102, 24, 17)]:
            blob(x, y, w, 11, 'f', edge=0, depth=5, exposure=16)
        vol(path('20,66! 40,62 64,65 90,61 110,66! 110,100! 20,100!'), 't', edge=0, exposure=0)
        for y, a, b in [(70, 52, 78), (76, 40, 58), (82, 70, 90), (88, 50, 72)]:
            stroke('#e6ffc0', [a, y, (a + b)/2, y + 1, b, y], [.3, 1.5, .3])
        for x, y, w in [(46, 82, 13), (80, 74, 9)]:
            blob(x, y, w, w*.42, 'e', edge=1.3, depth=3, exposure=10)
            shape([(x, y), (x + w*1.1, y - w*.34), (x + w*1.1, y + w*.02)], '#0e6a7c', 0)
        for a in (-62, -32, 0, 32, 62):
            t = a*pi/180
            base.leaf(46, 80, 46 + 13*sin(t), 80 - 15*cos(t), 'q')
        base.leaf(46, 81, 46, 69, 'q')
        glow(46, 75, 9, '#ffd0e4', .5)
        for x, y in [(60, 38), (74, 54), (54, 56), (84, 44)]:
            glow(x, y, 5, '#f6ffa0', .9)
            oval(x, y, 1.2, 1.2, '#fffff0', edge=0)

    def reeds():
        for x, y, b, w in [(92, 38, 98, 1), (101, 50, 102, 1), (84, 56, 94, 1)]:
            tube('e', [b, 91, (x + b)/2 + 1, 74, x, y], [2.8, 1.8], edge=1)
            blob(x, y - 1, 3.2, 8, 'h', 6, edge=1.2, depth=2, exposure=20)
        base.leaf(98, 92, 111, 56, 'e')
        base.leaf(95, 92, 78, 66, 'e')
    badge('g', 'e', scene, reeds)


def starlit_moor():
    def scene():
        sky('0a0830', '2b1f78', '6a48c0', 'd49ae8', bottom=80)
        ghost(lambda: [glow(x, y, 15, c, .5, True) for x, y, c in
                       [(36, 24, '#7a6cff'), (50, 32, '#b070ff'), (66, 40, '#ff8ce0'), (84, 50, '#8c8cff')]], .8)
        stars(36, 38, 4, 50, 22, 3, 92, 34, 5, 82, 20, 2.6, 58, 32, 2, 98, 52, 2.6, 34, 54, 2.4)
        vol(path('20,76! 42,68 64,74 88,66 110,74! 110,100! 20,100!'), 'v', edge=0, exposure=-40)
        vol(path('20,84! 44,77 70,82 110,78! 110,100! 20,100!'), 'f', edge=0, exposure=0)
        for x in range(28, 102, 5):
            y = 86 + 3*sin(x)
            stroke('#8f6ae0' if x % 2 else '#6fd0a0', [x, y + 5, x + 1.5, y - 3], [1.8, .4])

    def stones():
        vol(path('38,84! 36,60 39,46! 50,45! 53,62 52,85!'), 'z', depth=4, exposure=6)
        vol(path('77,85! 75,62 78,45! 89,46! 92,62 91,84!'), 'z', depth=4, exposure=-6)
        vol(path('32,47! 34,37! 62,33 95,36! 97,46! 64,48'), 'z', depth=4, exposure=22)
        for x, y in [(45, 58), (84, 58), (45, 70), (84, 70)]:
            line('#93e6ff', 1.4, x - 2.5, y + 3, x, y - 3, x + 2.5, y + 3)
            glow(x, y, 8, '#58b8ff', .6)
        for x in (35, 48, 53, 76, 90, 94):
            stroke('#6fd08c', [x, 89, x + 1, 80], [2.4, .4])
        glow(64, 63, 17, '#a8c4ff', .85)
        star(64, 62, 17, '#ffffff')
        spark(64, 17, 11)
    badge('s', 'v', scene, stones)


def briarwood():
    def scene():
        sky('0a0d1e', '1b2a3c', '3a5a4c', '86965a', bottom=84)
        glow(64, 60, 24, '#c8c060', .5)
        for x, w, e in [(34, 10, -40), (52, 6, -10), (79, 6, -10), (96, 11, -40)]:
            tube('k', [x - 2, 98, x + 1, 60, x - 2, 10], [w + 5, w, w + 1], edge=0, exposure=e)
        for x, y, u, v, w in [(35, 44, 54, 28, 4), (96, 40, 74, 24, 4), (52, 40, 64, 26, 3), (80, 50, 68, 38, 3)]:
            tube('k', [x, y, (x + u)/2, (y + v)/2 + 3, u, v], [w, 1], edge=0, exposure=-30)
        vol(path('38,96! 40,72 64,58 88,72 92,96!'), 'd', edge=0, exposure=-50)
        for x in (55, 73):
            glow(x, 77, 10, '#ff9820', .9)
        shape(path('47,72! 56,74 61,81! 52,81'), 'a', .8, exposure=70)
        shape(path('81,72! 72,74 67,81! 76,81'), 'a', .8, exposure=70)
        oval(55, 78, 1.1, 3, INK, edge=0)
        oval(73, 78, 1.1, 3, INK, edge=0)

    def thorn(x, y, a, r=7):
        t = a*pi/180
        shape([(x + 2.6*cos(t + pi/2), y + 2.6*sin(t + pi/2)), (x + r*cos(t), y + r*sin(t)),
               (x - 2.6*cos(t + pi/2), y - 2.6*sin(t + pi/2))], 'h', 1, exposure=30)

    def vines():
        for coords, ws, barbs in [
            ([22, 92, 42, 86, 48, 64, 28, 48, 24, 28, 44, 16], [8, 7, 7, 5, 2],
             [(38, 86, -110), (48, 72, 10), (38, 55, -60), (26, 40, 175), (28, 24, 200)]),
            ([106, 88, 86, 90, 78, 60, 98, 48, 104, 28, 86, 12], [8, 7, 7, 5, 2],
             [(90, 88, 80), (81, 72, 180), (88, 54, -120), (103, 38, 0), (100, 21, -30)])]:
            for x, y, a in barbs:
                thorn(x, y, a)
            tube('h', coords, ws, exposure=8)
        for x, y, u, v in [(47, 62, 60, 52), (27, 46, 14, 54), (80, 62, 68, 52), (103, 44, 116, 52), (84, 88, 74, 97)]:
            base.leaf(x, y, u, v, 'e')
        for x, y in [(43, 17), (87, 13)]:
            for a in range(5):
                blob(x + 4*sin(a*1.257), y - 4*cos(a*1.257), 3.6, 3.6, 'r', edge=1, depth=2, exposure=20)
            oval(x, y, 2.2, 2.2, 'g', edge=.6)
    badge('h', 'r', scene, vines)


def waystone_cove():
    def scene():
        sky('0b1446', '1f4a9c', '3fa8c8', 'b8f4e4', bottom=66)
        stars(40, 28, 3.4, 90, 26, 4, 52, 20, 2.4)
        vol(path('18,72! 24,44 36,36 44,52 48,72!'), 'k', edge=0, exposure=0)
        vol(path('112,72! 106,40 94,34 86,50 80,72!'), 'k', edge=0, exposure=0)
        vol(path('18,68! 64,67 112,68! 112,100! 18,100!'), 'c', edge=0, exposure=-46)
        glow(64, 74, 26, '#7affff', .6)

    def stone():
        vol(path('44,80! 50,73 78,73 85,80! 80,87 50,87'), 'z', depth=3, exposure=0)
        vol(path('52,79! 50,46 55,24! 64,10! 73,24! 78,46 76,79!'), 'z', depth=5, exposure=16)
        glow(64, 46, 22, '#38d8ff', .55)
        ring(64, 42, 8.5, 8.5, 'c', 3)
        for coords in [(64, 27, 64, 35), (64, 49, 64, 71), (58, 57, 64, 62, 70, 57), (58, 66, 64, 71, 70, 66)]:
            line('#a8ffff', 1.8, *coords)
        star(64, 42, 7, '#ffffff')
        glow(64, 42, 13, '#6cf0ff', .7)

    def waves():
        vol(path('18,84! 28,77 36,82 46,86 56,81 66,85 76,87 86,80 96,84 104,78 112,84! 112,100! 18,100!'),
            'c', edge=1.2, depth=3, exposure=-6)
        stroke('#f4ffff', [28, 78.6, 37, 83, 46, 87, 56, 82.4], [.4, 2.2, 2, .4])
        stroke('#f4ffff', [66, 86, 76, 88.4, 86, 81.4, 96, 85.4], [.4, 2.2, 2, .4])

    def over():
        stone()
        inside(circle(CX, CY, CR), waves)
    badge('g', 'c', scene, over)


def moonfall_ruins():
    def scene():
        sky('100a34', '2c2478', '5a58b8', 'b0a4e4', bottom=86)
        blob(67, 46, 24, 24, 'm', edge=0, depth=9, exposure=22)
        for x, y, r in [(60, 38, 5), (76, 50, 6), (62, 56, 3), (78, 36, 3)]:
            ghost(lambda: oval(x, y, r, r*.9, '#8e92cc', edge=0), .5)
        glow(67, 46, 40, '#b8c4ff', .5)
        # shards falling from the moon
        for x, y, r in [(94, 24, 4), (99, 34, 2.6), (90, 32, 2)]:
            poly('m', x, y - r*1.5, x + r, y, x, y + r*1.4, x - r, y, edge=.8)
        vol(path('18,86! 40,80 64,83 90,79 112,86! 112,100! 18,100!'), 'f', edge=0, exposure=-8)

    def arch():
        vol(path('32,87! 33,46! 34,30 48,16 64,8! 63,20! 50,29 45,40 46,87!'), 'z', depth=4, exposure=10)
        vol(path('82,87! 83,60! 87,55! 90,59! 95,53! 97,87!'), 'z', depth=4, exposure=-4)
        vol(path('64,8! 78,13 85,21! 79,26! 75,31! 63,20!'), 'z', depth=4, exposure=14)
        for c in [(34, 56, 45, 57), (33, 68, 46, 69), (33, 78, 46, 78), (36, 42, 45, 45), (42, 27, 50, 33),
                  (52, 18, 57, 25), (83, 68, 96, 67), (83, 78, 97, 78), (40, 57, 40, 68), (90, 68, 90, 78)]:
            line('#33314f', 1.2, *c)
        for x, y, w in [(34, 88, 7), (89, 88, 9)]:
            blob(x, y, w, 4.5, 'z', edge=1.3, depth=2, exposure=4)
        tube('e', [36, 34, 32, 48, 38, 62, 34, 76], [2.2, 2, 1], edge=.9)
        for x, y, u, v in [(35, 40, 25, 42), (35, 50, 44, 53), (37, 60, 27, 66), (36, 70, 44, 75), (35, 34, 27, 29),
                           (92, 57, 101, 63), (94, 62, 87, 69)]:
            base.leaf(x, y, u, v, 'e')
        base.lily(66, 87, 8, 'v')
        glow(66, 86, 12, '#d070ff', .55)
    badge('s', 'm', scene, arch)


def sector_zero():
    def scene():
        sky('05060f', '0c1a22', '0c3a30', '1a7a50', bottom=94)
        for y in range(18, 96, 6):
            for x in range(26, 104, 6):
                if (x*7 + y*13) % 5 < 2:
                    line('#1f8f5c', 1.1, *((x, y, x, y + 3.4) if (x + y) % 4 else
                                           (x, y, x + 1.8, y, x + 1.8, y + 3.4, x, y + 3.4, x, y)))
        glow(64, 54, 34, '#20ff98', .22)
        for i in range(7):
            x = 34 + i*10
            line('#2cd88a', 1, 64 + (x - 64)*.4, 78, x + (x - 64)*.5, 96)
        for y in (80, 84, 90):
            line('#2cd88a', 1, 24, y, 104, y)

    def disk():
        glow(64, 52, 30, '#ff3860', .4)
        for dx, c in [(-4, '#ff3c64'), (4, '#38f0ff')]:
            ghost(lambda: poly(c, 41 + dx, 26, 81 + dx, 26, 88 + dx, 33, 88 + dx, 77, 41 + dx, 77, edge=0), .75)
        poly('k', 41, 26, 81, 26, 88, 33, 88, 77, 41, 77, edge=1.8, exposure=-12)
        poly('s', 50, 27, 77, 27, 77, 42, 50, 42, edge=1.2)
        poly('d', 66, 29, 73, 29, 73, 40, 66, 40, edge=.8)
        poly('d', 46, 47, 83, 47, 83, 76, 46, 76, edge=1.2)
        shape(circle(64.5, 61.5, 9, 11), '#4dffa8', 0)
        shape(circle(64.5, 61.5, 5, 7), '#0a1418', 0)
        line('#4dffa8', 2.4, 59.5, 68, 69.5, 55)
        glow(64.5, 61.5, 17, '#30ff90', .6)
        # displaced scan lines
        a = np.asarray(base.im).copy()
        for y, h, shift in [(35, 3, 6), (52, 4, -7), (70, 3, 5)]:
            sl = np.s_[y*S:(y + h)*S, 34*S:96*S]
            a[sl] = np.roll(a[sl], shift*S, 1)
        base.im = Image.fromarray(a)
        for x, y, w, h, c in [(93, 30, 6, 3, '#38f0ff'), (97, 36, 3, 3, '#ff3c64'), (29, 66, 6, 3, '#ff3c64'),
                              (28, 45, 3, 3, '#38f0ff'), (94, 70, 5, 3, '#4dffa8')]:
            poly(c, x, y, x + w, y, x + w, y + h, x, y + h, edge=.8)
    badge('d', 'r', scene, disk)


# ---------------------------------------------------------------- companions

def wizard_cat():
    tube('k', [84, 114, 104, 116, 116, 102, 108, 88, 114, 78], [11, 10, 9, 8, 5], exposure=10)
    vol(path('62,74 82,86 92,108 86,121! 38,121! 32,108 42,86'), 'k', depth=9, exposure=4)
    vol(path('62,90 73,97 70,113 62,118 54,113 51,97'), 'm', edge=0, depth=6, exposure=-34)
    for x in (50, 74):
        blob(x, 117, 10, 6.5, 'k', depth=3, exposure=22)
        for d in (-3, 2):
            line(INK, .9, x + d, 117, x + d, 122)
    for flip in (False, True):
        vol(path('30,64! 22,28! 34,34 52,48!', flip), 'k', depth=5, exposure=10)
        shape(path('32,56! 27,36! 42,48!', flip), 'q', 0, exposure=-20)
    vol(path('62,40 86,48 100,66 95,82 80,92 62,95 44,92 29,82 24,66 38,48'), 'k', depth=11, exposure=12)
    for x in (55, 69):
        blob(x, 83, 9, 7, 'm', edge=0, depth=5, exposure=-20)
    eye(45, 70, 10.5, 10.5, 'a', True)
    eye(79, 70, 10.5, 10.5, 'a', True)
    shape(path('57,77! 62,76 67,77! 62,82!'), 'q', .9, exposure=30)
    line(INK, 1.3, 62, 82, 62, 85, 58, 88, 54, 86)
    line(INK, 1.3, 62, 85, 66, 88, 70, 86)
    for s in (-1, 1):
        for dy, e in [(-3, -7), (1, 0), (5, 6)]:
            stroke('#e9e2ff', [62 + s*19, 83 + dy*.6, 62 + s*32, 82 + dy, 62 + s*44, 82 + e], [1.4, 1, .3])
    shape(ribbon([41, 95, 62, 101, 83, 95], [5, 6, 5]), 'r', 1.4)
    moon(62, 106, 7.5, 'g', 25, edge=1.3, depth=2, exposure=30)
    # hat
    blob(61, 47, 41, 9, 'v', -5, depth=5, exposure=-12)
    vol(path('35,46! 46,26 56,12 80,5 99,17! 86,18 82,26 88,42! 62,51'), 'v', depth=8, exposure=10)
    vol(path('37,41! 60,43 85,35! 88,43! 62,51 35,47!'), 'g', edge=1.3, depth=3)
    stroke('#ffc4fb', [48, 32, 56, 19, 70, 12], [.6, 2, .5])
    star(65, 27, 10)
    star(80, 15, 4.5)
    spark(99, 19, 9)


def sporeling():
    for x, r in [(50, -8), (78, 8)]:
        blob(x, 116, 11, 6.5, 'p', r, depth=3, exposure=-8)
    for s in (-1, 1):
        tube('p', [64 + s*22, 86, 64 + s*36, 88, 64 + s*42, 77], [9, 8, 8], exposure=8)
        blob(64 + s*42, 76, 5.4, 5.4, 'p', edge=0, depth=2, exposure=20)
    vol(sym('64,56 86,64 92,88 85,110 64,117'), 'p', depth=11, exposure=6)
    # gills and cap
    vol(path('12,58! 34,52 64,50 94,52 116,58! 96,69 64,72 32,69'), 'q', depth=4, exposure=-34)
    for a in range(-9, 10):
        line('#ffc2d6', .9, 64 + a*2.6, 57, 64 + a*5.1, 69 - abs(a)*.9)
    vol(path('9,56 14,34 36,14 64,8 92,14 114,34 119,56 108,62 88,58 64,57 40,58 20,62'), 'v', depth=12, exposure=16)
    for x, y, w, h, r in [(40, 28, 9, 7, -28), (70, 21, 7.5, 5.5, 4), (95, 34, 7.5, 7.5, 40), (62, 42, 10, 7, 0),
                          (25, 46, 5.5, 5.5, -30), (88, 50, 5, 4, 10)]:
        blob(x, y, w, h, 'i', r, edge=1, depth=3, exposure=34)
        glow(x, y, w*1.5, '#60ffd0', .35)
    for x in (51, 77):
        eye(x, 84, 7, 8.6, 'e')
        ghost(lambda: oval(x + (-8 if x < 64 else 8), 95, 5, 3, '#ff6a88', edge=0), .6)
    shape(path('59,95! 64,96.5 69,95! 64,102'), '#7c2038', 1.1)
    base.leaf(64, 9, 76, -3 + 5, 'e')
    base.leaf(64, 9, 51, 1, 'e')
    for x, y, r in [(16, 88, 3), (25, 105, 2.4), (109, 96, 3), (103, 111, 2.2), (10, 73, 2)]:
        glow(x, y, r*3.4, '#58ffc4', .7, True)
        oval(x, y, r, r, '#eafff0', edge=0)


def moon_owl():
    moon(64, 74, 50, 'g', -90, bite=.3, inner=.8, depth=6, exposure=14)
    star(64, 119, 5)
    for s in (-1, 1):
        for i in range(3):
            tube('m', [64 + s*3*i, 92, 64 + s*(3 + 5*i), 104, 64 + s*(3 + 6*i), 111 - i], [6, 7, 2], exposure=-24)
    vol(sym('64,14 84,22 94,46 96,72 86,94 64,103'), 'm', depth=12, exposure=-4)
    vol(path('35,24! 30,5! 47,13 62,18 50,30'), 'm', depth=4, exposure=2)
    vol(path('93,24! 98,5! 81,13 66,18 78,30'), 'm', depth=4, exposure=-14)
    # breast feathers
    for j, y in enumerate((63, 71, 79, 87)):
        n = (4, 5, 4, 3)[j]
        for i in range(n):
            x = 64 + (i - (n - 1)/2)*10
            shape(path(f'{x-5},{y-3}! {x+5},{y-3}! {x+4},{y+4} {x},{y+8} {x-4},{y+4}'), 'm', .7, exposure=-10 + 12*(j % 2))
            stroke('#7f86c8', [x, y + 1, x, y + 6], [1.6, .4])
    # wings
    for s in (-1, 1):
        f = s > 0
        for i, (x, y) in enumerate([(33, 101), (25, 96), (20, 86)]):
            vol(path(f'{37-i*3},62! {44-i*5},80 {x},{y}! {30-i*4},{74}', f), 'b', edge=1.2, depth=3, exposure=-4)
        vol(path('40,44! 26,50 18,66 21,82 30,86 40,74 44,58', f), 'b', depth=6, exposure=10 - 14*f)
        for x, y in [(27, 60), (34, 63), (25, 71), (33, 74)]:
            stroke('#bfe0ff', [128 - x if f else x, y - 3, (128 - x if f else x) - s*1, y + 3], [2.6, .5])
    for x in (49, 79):
        blob(x, 41, 17, 17, 'm', edge=1.3, depth=7, exposure=24)
        for a in np.arange(0, 6.28, .39):
            line('#a9b0e4', .9, x + 12*cos(a), 41 + 12*sin(a), x + 15.5*cos(a), 41 + 15.5*sin(a))
        eye(x, 41, 11, 11, 'a')
    vol(path('58,44! 64,41 70,44! 67,51 64,58! 61,51'), 'g', edge=1.3, depth=3, exposure=20)
    moon(65, 22, 8, 'g', -90, edge=1.2, depth=2, exposure=40)
    for x in (54, 74):
        for d in (-4, 0, 4):
            blob(x + d, 102, 2.4, 4.6, 'o', edge=1, depth=1.5, exposure=20)
    spark(18, 32, 9)
    spark(110, 42, 7)
    star(22, 47, 4)


def crystal_fox():
    # crystal ruff behind the head
    for x, y, u, v, c in [(26, 94, 4, 92, 'v'), (34, 100, 14, 112, 'b'), (46, 104, 34, 125, 'v'),
                          (102, 94, 124, 92, 'v'), (94, 100, 114, 112, 'b'), (82, 104, 94, 125, 'v'), (64, 104, 64, 127, 'b')]:
        dx, dy = u - x, v - y
        k = hypot(dx, dy)
        nx, ny = -dy/k*7.5, dx/k*7.5
        mx, my = x + dx*.45, y + dy*.45
        shape([(x + nx, y + ny), (mx + nx*.9, my + ny*.9), (u, v), (mx, my), (x, y)], c, 1.1, exposure=24)
        shape([(x - nx, y - ny), (mx - nx*.9, my - ny*.9), (u, v), (mx, my), (x, y)], c, 1.1, exposure=-40)
    facets = [
        ('b', 34, [(24, 6), (34, 42), (17, 54)]),
        ('v', -10, [(24, 6), (50, 38), (34, 42)]),
        ('c', 40, [(50, 38), (64, 44), (64, 66)]),
        ('c', 4, [(50, 38), (64, 66), (45, 62), (34, 42)]),
        ('c', -26, [(17, 54), (34, 42), (45, 62), (30, 68)]),
        ('b', 10, [(17, 54), (30, 68), (6, 80)]),
        ('m', 6, [(6, 80), (30, 68), (38, 84), (24, 98)]),
        ('m', 34, [(38, 84), (24, 98), (54, 108), (53, 94)]),
        ('c', 22, [(45, 62), (64, 66), (64, 98), (53, 94), (38, 84), (30, 68)]),
        ('m', 10, [(53, 94), (64, 98), (64, 117), (54, 108)])]
    for f in (False, True):
        for c, e, pts in facets:
            pts = [(128 - x if f else x, y) for x, y in pts]
            shape(pts, c, 1.5, exposure=e)
    for f in (False, True):
        for c, e, pts in facets:
            pts = [(128 - x if f else x, y) for x, y in pts]
            shape(pts, c, 0, exposure=e - 26*f)
            line('#dffcff', .7, *[v for q in pts for v in q])
        shape(path('32,68! 42,67 53,80! 41,79', f), INK, 1.2)
        shape(path('34,69! 42,69 51,78.6! 42,77', f), 'a', 0, exposure=60)
        x = 128 - 43.5 if f else 43.5
        oval(x, 73.4, 1.8, 3.6, INK, edge=0)
        oval(x - 2.4, 71.4, 1.2, 1.2, '#ffffff', edge=0)
    poly('d', 56, 97, 64, 94, 72, 97, 67, 105, 61, 105, edge=1.3, exposure=10)
    poly('#d8ccff', 59, 98, 64, 96, 65, 98, 61, 100, edge=0)
    gem(64, 53, 5.5, 8.5, 'v')
    glow(64, 53, 13, '#e080ff', .5)
    spark(28, 24, 9)
    spark(105, 66, 8)
    star(48, 98, 5)


def lantern_stag():
    for s in (-1, 1):
        def q(*c):
            return [64 + s*(v - 64) if i % 2 == 0 else v for i, v in enumerate(c)]
        for c, w in [((85, 30, 84, 20, 78, 9), [5, 4, 1.4]), ((96, 34, 101, 22, 98, 8), [5, 4, 1.4]),
                     ((106, 32, 114, 24, 117, 14), [4.5, 3.6, 1.4]), ((79, 40, 87, 43, 92, 49), [4, 3, 1.2])]:
            tube('p', q(*c), w, exposure=4)
        tube('p', q(72, 48, 78, 38, 92, 34, 108, 36, 119, 28), [8, 7, 6, 5, 1.6], exposure=16)
    vol(sym('64,82 80,84 92,106 94,122 64,125'), 'h', depth=10, exposure=-24)
    vol(sym('64,92 73,95 77,110 72,122 64,125'), 'p', edge=0, depth=6, exposure=-34)
    for f in (False, True):
        vol(path('50,56! 36,48 20,53! 28,65 48,67!', f), 'h', depth=5, exposure=12)
        shape(path('45,60! 34,54 26,55! 33,62', f), 'q', 0, exposure=-24)
    vol(sym('64,42 77,46 85,60 82,76 77,92 73,104 64,108'), 'h', depth=9, exposure=22)
    vol(path('64,46 69,58 68,78 74,92 72,103 64,107 56,103 54,92 60,78 59,58'), 'p', edge=0, depth=6, exposure=6)
    for x in (50.5, 77.5):
        eye(x, 69, 5.6, 6.4, 'a')
    shape(path('56,93! 64,91 72,93! 69,99 64,101 59,99'), 'd', 1.1, exposure=10)
    oval(61, 94.5, 2, 1, '#c8bcdc', edge=0)
    line('#4a2024', 1.1, 64, 101, 64, 104)
    for x, y in [(45, 62), (83, 62), (44, 78), (84, 78)]:
        oval(x if x < 64 else x, y + 14, 1.5, 1.5, '#ffe8b8', edge=0)
    gem(64, 55, 4.6, 7.5, 'c')
    for x, y in [(18, 34), (110, 34)]:
        line(INK, 2.6, x, y, x, y + 14)
        line('#ffd070', 1.1, x, y, x, y + 14)
        lantern(x, y + 13, 1.22)
    glow(64, 55, 11, '#7cf0ff', .55)


def lunar_moth():
    for f in (False, True):
        s = -1 if f else 1

        def q(x):
            return 128 - x if f else x
        # trailing lower wings
        vol(path('66,68! 86,70 101,82 98,98 90,106 94,118 104,125! 88,124 79,112 74,96', f), 'i', depth=6,
            exposure=-14)
        stroke('#e8a0d8', [q(97), 90, q(91), 104, q(92), 117], [1, 2.4, .6])
        moon(q(86), 90, 7.5, 'v', 180 if f else 0, edge=1, depth=2)
        # broad upper wings
        vol(path('66,62! 72,42 92,18 122,9! 121,30 114,54 102,72 84,77 70,74', f), 'i', depth=9, exposure=10)
        stroke('#a44cc0', [q(70), 45, q(91), 20, q(120), 10], [1.4, 3.8, 2])
        for a, b in [((70, 60), (112, 24)), ((70, 64), (113, 44)), ((71, 68), (102, 64))]:
            stroke('#4fa8a4', [q(a[0]), a[1], q((a[0] + b[0])/2), (a[1] + b[1])/2 - 2, q(b[0]), b[1]], [1.8, 1.2, .3])
        stroke('#e8a0d8', [q(117), 26, q(110), 50, q(99), 67], [.8, 2.4, .8])
        oval(q(96), 41, 9.5, 9.5, 'v', edge=1.2)
        oval(q(96), 41, 7, 7, 'n', edge=0)
        moon(q(96), 41, 6.6, 'g', 180 if f else 0, edge=0, depth=2, exposure=50)
        glow(q(96), 41, 13, '#ffd880', .45)
        # feathered antennae
        ant = [66, 38, 74, 25, 86, 17] if not f else [62, 38, 54, 25, 42, 17]
        for t in np.linspace(.2, 1, 8):
            x = 64 + s*(3 + 19*t)
            y = 38 - 26*t + 5*t*t
            line(INK, 2.2, x - s*3, y - 4, x, y, x + s*4, y + 2)
            line('#ffd884', 1, x - s*3, y - 4, x, y, x + s*4, y + 2)
        tube('g', ant, [3, 2.4, 1.4], edge=1)
    vol(sym('64,66 71,74 70,92 64,106'), 'm', depth=4, exposure=2)
    for y in (78, 85, 92):
        stroke('#8a86c8', [58.5, y, 64, y + 2, 69.5, y], [.4, 1.8, .4])
    blob(64, 60, 11, 13, 'm', depth=5, exposure=26)
    for a in np.arange(.2, 6.3, .42):
        stroke('#c4c4f4', [64 + 5*cos(a), 60 + 7*sin(a), 64 + 10*cos(a), 60 + 12*sin(a)], [1.6, .4])
    blob(64, 44, 8.5, 7.5, 'm', depth=4, exposure=26)
    for x in (59.6, 68.4):
        oval(x, 44, 3, 3.6, INK, edge=0)
        oval(x - .9, 42.8, 1.1, 1.1, '#ffffff', edge=0)
    gem(64, 60, 3.6, 5.4, 'c')
    for x, y, r in [(22, 98, 7), (108, 100, 5), (64, 12, 7)]:
        spark(x, y, r)


# ---------------------------------------------------------------- brews and food

def starlight_tea():
    blob(60, 109, 50, 11, 'b', depth=4, exposure=4)
    shape(ribbon([13, 110, 32, 118, 60, 120.5, 88, 118, 107, 110], [.6, 2.6, 3, 2.6, .6]), 'g', 0)
    blob(60, 106, 29, 5.5, 'n', edge=0, depth=3, exposure=-50)
    ring(102, 76, 17, 16, 'g', 7, -12)
    vol(path('14,58! 60,64 106,58! 102,82 88,101 76,107! 44,107! 32,101 18,82'), 'b', depth=10, exposure=16)
    shape(ribbon([45, 107, 60, 109, 75, 107], [4, 4, 4]), 'g', 1.1)
    oval(60, 58, 47, 13, 'g', edge=1.8)
    oval(60, 58.6, 42.5, 10, INK, edge=0)

    def tea():
        sky('ffd27a', 'c8508c', '5a2ca0', top=48, bottom=70)
        glow(54, 60, 20, '#fff0b0', .8)
        stars(40, 58, 5, 76, 62, 4.5, 62, 65, 3, 86, 57, 3, 28, 60, 2.6)
        star(56, 58, 9)
    inside(circle(60, 60, 41, 8.6), tea)
    # painted constellation on the porcelain
    pts = [(30, 77), (42, 88), (56, 80), (70, 91), (86, 79)]
    line('#c8e8ff', 1, *[v for q in pts for v in q])
    for (x, y), r in zip(pts, (5, 4, 8, 4, 5)):
        star(x, y, r)
    for c, w in [([44, 50, 34, 40, 48, 28, 38, 12], [2, 7, 6, 1]), ([66, 50, 78, 38, 64, 26, 74, 6], [2, 8, 7, 1])]:
        ghost(lambda: vol(ribbon(c, w), 'm', edge=0, depth=2, exposure=20), .82)
    spark(41, 14, 9)
    spark(74, 9, 10)
    spark(91, 30, 8)
    star(56, 32, 5)


def moonhoney_jar():
    vol(sym('64,40! 92,42 104,56 106,84 100,110 88,119 64,120'), 'a', depth=10, exposure=0, edge=2.2)
    glow(56, 80, 30, '#ffe070', .4)
    stroke('#fffbe0', [31, 58, 28, 76, 31, 98], [1, 4.4, 1])
    stroke('#ffd98a', [100, 62, 101, 80, 97, 102], [.6, 2.6, .6])
    for x, y, r in [(92, 58, 2.4), (87, 66, 1.6), (41, 109, 2), (90, 108, 2.4), (47, 54, 1.8)]:
        oval(x, y, r, r, '#fff3b0', edge=0)
    # label
    vol(path('38,64! 64,61 90,64! 88,82 90,101! 64,104 38,101! 40,82'), 'p', edge=1.4, depth=4, exposure=14)
    line('#a8633a', .9, 42, 67, 64, 64.6, 86, 67, 84.6, 82, 86, 98, 64, 100.6, 42, 98, 43.4, 82, 42, 67)
    shape(circle(64, 82.5, 14), 'n', 1.2, exposure=-10)
    moon(63, 82.5, 11, 'g', -28, edge=0, depth=3, exposure=50)
    star(70, 78, 6)
    # neck, cloth and ribbon
    poly('s', 40, 34, 88, 34, 90, 44, 38, 44, edge=1.6)
    vol(path('30,46! 36,32 34,24 48,17 64,15 80,17 94,24 92,32 98,46! 90,42 82,48 73,43 64,49 55,43 46,48 38,42'),
        'b', depth=6, exposure=14)
    for x, u in [(44, 41), (54, 52), (74, 76), (84, 87)]:
        stroke('#16217a', [x, 24, (x + u)/2, 32, u, 42], [.4, 1.8, .6])
    for x, y in [(50, 24), (66, 21), (80, 26), (60, 29)]:
        star(x, y, 4)
    shape(ribbon([35, 34, 64, 37.5, 93, 34], [5, 5, 5]), 'g', 1.3)
    # honey running over the shoulder, and the dipper
    vol(path('84,40! 98,42 101,54 100,68 97,75 93,68 92,58 88,54 86,62 82,60 82,50'), 'a', edge=1.4, depth=3, exposure=30)
    tube('h', [77, 28, 92, 14, 106, 2], [5, 5, 6], exposure=20)
    base.leaf(63, 38, 46, 48, 'g')
    base.leaf(63, 38, 78, 51, 'g')
    blob(63, 37.5, 4, 3.6, 'g', edge=1.2, depth=2, exposure=20)
    spark(22, 40, 8)
    star(112, 92, 5)


def crescent_pastry():
    # rolled croissant: overlapping segments along a crescent, big middle on top
    cx, cy, r = 64, 82, 40
    segs = [(-88, 9), (88, 9), (-68, 14.5), (68, 14.5), (-45, 20), (45, 20), (-22, 24), (22, 24), (0, 27)]
    for a, h in segs:
        t = a*pi/180
        x, y = cx + r*1.08*sin(t), cy - r*cos(t)*.92
        w = 13 if abs(a) < 50 else 12
        c, s = cos(t), sin(t)
        pts = [(-w*.8, -h*.86), (0, -h), (w*.8, -h*.86), (w*1.08, 0), (w*.62, h*.78), (0, h*.9), (-w*.62, h*.78), (-w*1.08, 0)]
        vol(curve([(x + u*c - v*s, y + u*s + v*c) for u, v in pts]), 'o', depth=7, exposure=14 - abs(a)*.12)
        for d in (-.45, .1, .55):
            stroke('#a5511c', [x + (w*d)*c + h*.5*s, y + w*d*s - h*.5*c, x + w*d*1.25*c, y + w*d*1.25*s,
                               x + w*d*c - h*.55*s, y + w*d*s + h*.55*c], [.3, 1.5, .3])
        stroke('#fff0b8', [x - w*.55*c + h*.62*s, y - w*.55*s - h*.62*c, x + h*.76*s, y - h*.76*c,
                           x + w*.5*c + h*.62*s, y + w*.5*s - h*.62*c], [.4, 2.8, .4])
    # moon glaze with drips
    vol(path('27,58 34,38 50,24 64,20 78,24 94,38 101,58 97,66 92,60 88,50 84,58 79,60 76,48 70,46 66,55 60,56 '
             '57,46 50,48 47,60 41,60 39,51 34,62 30,66'), 'm', edge=1.3, depth=4, exposure=14)
    for x, y, a, c in [(46, 36, 20, '#ffcf4a'), (62, 29, -30, '#7ad8ff'), (78, 34, 50, '#ff8ac0'), (90, 47, 10, '#ffcf4a'),
                       (37, 49, 70, '#ff8ac0'), (54, 41, -10, '#b98cff'), (71, 39, 80, '#ffcf4a'), (84, 42, -40, '#7ad8ff')]:
        t = a*pi/180
        line('#4a3a78', 3.4, x - 2.6*cos(t), y - 2.6*sin(t), x + 2.6*cos(t), y + 2.6*sin(t))
        line(c, 2, x - 2.4*cos(t), y - 2.4*sin(t), x + 2.4*cos(t), y + 2.4*sin(t))
    # small star biscuit cradled below
    pts = [(64 + (18 if i % 2 == 0 else 9)*sin(i*pi/5), 91 - (18 if i % 2 == 0 else 9)*cos(i*pi/5)) for i in range(10)]
    vol(curve(pts), 'w', depth=5, exposure=12)
    moon(64, 91.5, 6.5, 'm', -25, edge=.9, depth=2, exposure=20)
    spark(17, 40, 9)
    spark(108, 34, 8)
    star(28, 26, 5)


def voidglass_elixir():
    body = [(50, 42), (78, 42), (102, 72), (92, 106), (72, 122), (56, 122), (36, 106), (26, 72)]
    shape(body, 'd', 2.4, exposure=-10)
    fluid = [(37, 66), (91, 66), (97, 74), (88, 103), (70, 117), (58, 117), (40, 103), (31, 74)]

    def swirl():
        sky('6a1ea8', '3a1080', '0c0626', top=62, bottom=118)
        for k, c, w in [(0, '#ff7cf0', 3.6), (2.1, '#8a6cff', 3), (4.2, '#54e0ff', 2.6)]:
            sp = [v for t in np.linspace(.4, 5.2, 16) for v in
                  (64 + t*7.4*cos(t + k), 91 + t*5*sin(t + k))]
            stroke(c, sp, [.5, w, w*.8, .4])
        glow(64, 91, 28, '#d050ff', .55)
        glow(64, 91, 11, '#ffffff', .8)
        stars(46, 82, 5, 82, 98, 5, 76, 78, 3.4, 52, 106, 3.4)
    inside(fluid, swirl)
    oval(64, 66, 27, 4.2, 'v', edge=.8, exposure=50)
    # cut facets of the glass
    for c in [(50, 42, 44, 68, 48, 100, 56, 122), (78, 42, 84, 68, 80, 100, 72, 122), (26, 72, 44, 68, 84, 68, 102, 72),
              (36, 106, 48, 100, 80, 100, 92, 106)]:
        ghost(lambda: line('#f0c4ff', 1.1, *c), .6)
    line('#fbe8ff', 2.4, 33, 74, 40, 100)
    line('#fbe8ff', 2.2, 49, 47, 38, 61)
    # gold neck and shard stopper
    poly('g', 49, 36, 79, 36, 82, 44, 46, 44, edge=1.5)
    poly('d', 54, 28, 74, 28, 76, 36, 52, 36, edge=1.4, exposure=20)
    oval(64, 28, 14, 3.6, 'g', edge=1.3)
    for pts, e in [([(64, 0), (52, 14), (62, 17)], 46), ([(64, 0), (62, 17), (76, 13)], -6),
                   ([(52, 14), (62, 17), (60, 28), (55, 27)], -10), ([(62, 17), (76, 13), (72, 27), (60, 28)], -52)]:
        shape(pts, 'v', 1.2, exposure=e)
    line('#ffe5ff', 1.1, 64, 0, 62, 17, 60, 28)
    for s in (-1, 1):
        shape(ribbon([64 + s*17, 41, 64 + s*30, 46, 64 + s*33, 57, 64 + s*25, 58], [3.4, 3.4, 3, 1.6]), 'g', 1.1)
    gem(64, 44, 5, 7, 'c')
    for x, y, r in [(20, 48, 4), (109, 52, 5), (15, 98, 3), (113, 96, 4)]:
        poly('v', x, y - r*1.6, x + r, y, x, y + r*1.6, x - r, y, edge=1, exposure=10)
    glow(64, 10, 13, '#e080ff', .4)


def fen_antidote():
    vol(sym('64,44! 76,46 80,56 98,68 107,90 99,111 82,121 64,122'), 's', depth=8, exposure=-46, edge=2.2)

    def fluid():
        sky('c8f070', '4ec070', '0c5a50', top=70, bottom=120)
        glow(50, 92, 22, '#f2ffa0', .5)
        for x, y, r in [(38, 98, 3), (88, 94, 3.6), (80, 110, 2.4), (47, 111, 2), (92, 106, 1.8), (32, 88, 1.8)]:
            oval(x, y, r, r, '#a4ec8c', edge=.5)
            oval(x - r*.3, y - r*.3, r*.35, r*.35, '#ffffff', edge=0)
    inside(sym('64,75! 97,76! 102,90 95,108 80,117 64,118'), fluid)
    oval(64, 75.5, 33, 4.6, 'e', edge=.9, exposure=60)
    stroke('#fbffe8', [33, 74, 27, 90, 32, 105], [1, 4, 1])
    # cork, cord and leaf crest
    poly('h', 51, 36, 77, 36, 75, 50, 53, 50, edge=1.6)
    shape(ribbon([49, 52, 64, 55, 79, 52], [6, 6, 6]), 'g', 1.4)
    for u, v in [(43, 90), (85, 90), (50, 78), (78, 78)]:
        base.leaf(64, 105, u, v, 'e')
    vol(path('64,76! 73,89 74,98 64,106 54,98 55,89'), 'm', edge=1.4, depth=4, exposure=20)
    for c in [(64, 88, 64, 102), (57, 95, 71, 95)]:
        line('#d8344e', 4, *c)
    # frog stopper
    for s in (-1, 1):
        blob(64 + s*17, 33, 9, 7, 'e', s*24, depth=3, exposure=-14)
        for d in (-4, 1, 6):
            blob(64 + s*(18 + d), 39.5, 2.6, 2.8, 'e', edge=1, depth=1.4, exposure=26)
    vol(sym('64,10 82,14 89,26 80,37 64,39'), 'e', depth=7, exposure=14)
    vol(sym('64,27 78,27 76,35 64,37.4'), 'p', edge=0, depth=3, exposure=20)
    for x in (49, 79):
        blob(x, 12, 8.6, 8.6, 'e', depth=4, exposure=20)
        eye(x, 11.6, 5.8, 5.8, 'a')
    line('#0a3a34', 1.6, 46, 23, 54, 27.5, 64, 28.6, 74, 27.5, 82, 23)
    for x in (61, 67):
        oval(x, 20, .9, .9, INK, edge=0)
    for x, y in [(57, 14), (71, 15), (64, 11)]:
        oval(x, y, 2, 1.3, '#0f8a62', edge=0)
    spark(104, 52, 8)
    star(22, 58, 5)


# ---------------------------------------------------------------- spells, mounts, relic

def lunar_rift():
    glow(64, 64, 50, '#7038ff', .5, True)
    moon(64, 64, 54, 'm', -28, bite=.3, inner=.83, depth=6, exposure=8)
    for a, r, s in [(160, 45, 4.4), (195, 46, 3), (128, 46, 3)]:
        t = (a - 28)*pi/180
        ghost(lambda: oval(64 + r*cos(t), 64 + r*sin(t), s, s*.8, '#8a92d0', a, edge=0), .7)
    rift = [(76, 2), (71, 24), (84, 34), (76, 50), (91, 62), (79, 78), (84, 92), (68, 104), (56, 126),
            (59, 106), (45, 94), (54, 80), (40, 66), (54, 52), (47, 38), (62, 28)]
    shape([(66 + (x - 66)*1.16, 64 + (y - 64)*1.02) for x, y in rift], 'v', 1.8, exposure=30)
    shape([(66 + (x - 66)*.96, 64 + (y - 64)*.95) for x, y in rift], '#8ff4ff', 0)

    def void():
        sky('0a0630', '2a1484', '7a2cc8', '180a4c', top=8, bottom=120)
        glow(66, 62, 20, '#ff80f0', .6)
        glow(62, 92, 14, '#40c8ff', .5)
        glow(68, 32, 12, '#40a0ff', .5)
        stars(68, 36, 5, 60, 46, 3, 77, 62, 4, 56, 70, 4, 68, 88, 5, 60, 104, 3, 72, 18, 3)
        star(66, 60, 13)
    inside([(66 + (x - 66)*.8, 64 + (y - 64)*.91) for x, y in rift], void)
    for x, y, r, c in [(103, 48, 6, 'v'), (110, 68, 4.4, 'b'), (102, 84, 6, 'c'), (96, 24, 4.6, 'c'), (94, 104, 4, 'v')]:
        poly(c, x - r*.7, y - r*1.3, x + r*.8, y - r*.5, x + r*.4, y + r*1.4, x - r*.8, y + r*.4, edge=1.2, exposure=26)
    glow(66, 62, 30, '#c080ff', .3)
    spark(113, 30, 8)


def crystal_aegis():
    def hexa(r, k=1.0, x=64, y=62):
        return [(x + r*k*sin(i*pi/3), y - r*cos(i*pi/3)) for i in range(6)]
    glow(64, 62, 52, '#30b0ff', .45, True)
    # orbiting shard crown
    for i in range(6):
        t = i*pi/3 + pi/6
        x, y = 64 + 50*sin(t), 62 - 50*cos(t)
        dx, dy = sin(t), -cos(t)
        tip, tail = (x + 13*dx, y + 13*dy), (x - 9*dx, y - 9*dy)
        a, b = (x - 7*dy, y + 7*dx), (x + 7*dy, y - 7*dx)
        c = 'vb'[i % 2]
        shape([tip, a, tail], c, 1.3, exposure=-34)
        shape([tip, b, tail], c, 1.3, exposure=34)
    outer, mid = hexa(49, .96), hexa(29, .96)
    shape(outer, 'c', 2.6)
    for i in range(6):
        j = (i + 1) % 6
        e = [30, -22, -52, -34, 14, 58][i]
        shape([outer[i], outer[j], mid[j], mid[i]], 'c' if i % 2 else 'b', .7, exposure=e + 14)
    shape(mid, 'c', .9, exposure=40)
    for i in range(6):
        shape([mid[i], mid[(i + 1) % 6], (64, 62)], 'c', .4, exposure=[50, 6, -34, -16, 34, 74][i])
        line('#e8ffff', 1.2, *outer[i], *mid[i])
    for h, w in [(outer, 1.5), (mid, 1.3)]:
        line('#e8ffff', w, *[v for q in h + h[:1] for v in q])
    glow(64, 62, 24, '#c0ffff', .55)
    star(64, 62, 25, '#ffffff')
    stroke('#ffffff', [29, 46, 29, 60, 30, 76], [.6, 3, .6])
    spark(98, 30, 9)


def flying_broom():
    for c, w, col in [([4, 118, 30, 112, 52, 118, 74, 108], [.4, 5, 4, .4], '#7ad8ff'),
                      ([36, 126, 62, 124, 88, 112, 104, 92], [.4, 4, 4, .4], '#b98cff'),
                      ([6, 52, 16, 38, 34, 28, 54, 26], [.4, 4, 4, .4], '#7ad8ff')]:
        stroke(col, c, w)
    # bristles
    vol(path('58,64! 40,62 20,76 4,102! 16,98 14,110! 28,104 28,118! 42,108 56,96 66,74!'), 'w', depth=9, exposure=2)
    for a, b, c, d in [(54, 69, 12, 98), (56, 71, 20, 104), (58, 73, 29, 110), (51, 67, 14, 88), (60, 76, 41, 104),
                       (55, 70, 24, 94), (58, 74, 35, 98)]:
        stroke('#8a5420', [a, b, (a + c)/2 - 2, (b + d)/2 - 2, c, d], [.6, 2, .4])
    for a, b, c, d in [(52, 68, 18, 86), (56, 72, 27, 101), (59, 76, 36, 107)]:
        stroke('#fff0a8', [a, b, (a + c)/2 - 2, (b + d)/2 - 2, c, d], [.4, 1.7, .3])
    # shaft
    tube('h', [56, 71, 78, 53, 92, 34, 110, 26, 121, 9], [9, 8.5, 8, 7.5, 7], exposure=22, edge=1.9)
    stroke('#ffcf8a', [64, 62, 79, 49, 92, 32, 108, 24], [.5, 2, 1.6, .4])
    tube('h', [90, 37, 90, 26, 83, 19], [4, 3.4, 1.4], exposure=22)
    base.leaf(84, 20, 73, 11, 'e')
    base.leaf(86, 21, 90, 7, 'e')
    # bindings
    for x, y, w in [(60, 67.5, 13), (54, 72, 18)]:
        u, v = .66*w/1.7, .75*w/1.7
        shape(ribbon([x - u, y - v, x + 1, y - .5, x + u, y + v], [5.4, 6, 5.4]), 'g', 1.4)
    for c in [[63, 74, 72, 84, 70, 96, 80, 104], [64, 72, 80, 78, 88, 90, 100, 90]]:
        shape(ribbon(c, [4, 8, 7, 5]), 'r', 1.4, exposure=10)
    gem(60, 69, 6, 8, 'c')
    line(INK, 2.6, 103, 28, 103, 40)
    line('#ffd070', 1.1, 103, 28, 103, 40)
    lantern(103, 38, 1.25)
    spark(26, 56, 9)
    spark(118, 80, 7)
    star(46, 44, 5)
    star(92, 108, 5)


def aether_skiff():
    glow(62, 112, 30, '#30c8ff', .6, True)
    for c, w in [([14, 120, 40, 113, 66, 120, 92, 112], [.4, 6, 6, .4]), ([44, 127, 70, 123, 94, 124, 116, 115], [.4, 4, 5, .4])]:
        ghost(lambda: stroke('#8fe8ff', c, w), .8)
    # keel crystals
    for x, y, w, h, c in [(42, 96, 7, 17, 'c'), (84, 95, 7, 17, 'c'), (63, 98, 10, 26, 'b')]:
        shape([(x - w, y), (x, y + h), (x, y - 4)], c, 1.2, exposure=36)
        shape([(x + w, y), (x, y + h), (x, y - 4)], c, 1.2, exposure=-30)
        glow(x, y + h*.5, 12, '#50e0ff', .45, True)
    # mast and sails
    tube('h', [60, 86, 60, 46, 60, 4], [5, 4.6, 3], exposure=20)
    vol(path('64,9! 86,20 104,42 109,68! 88,63 64,69! 70,40'), 'c', depth=9, exposure=0)
    for c in [(65, 26, 86, 22), (68, 42, 101, 40), (67, 56, 107, 56)]:
        stroke('#1f7aa8', [c[0], c[1], (c[0] + c[2])/2, c[1] - 3, c[2], c[3]], [.6, 1.8, .6])
    moon(87, 44, 10.5, 'm', -28, edge=1, depth=3, exposure=26)
    star(93, 39, 6)
    vol(path('56,18! 42,36 22,58 18,69! 38,65 56,70! 52,44'), 'v', depth=8, exposure=6)
    stroke('#ffd0ff', [50, 32, 38, 48, 27, 62], [.4, 2, .4])
    tube('r', [60, 5, 48, 1, 40, 7, 30, 4], [5, 6, 5, 1], edge=1.1, exposure=14)
    # hull with curled prow
    vol(path('8,74! 28,82 62,85 94,82 108,70 114,58 122,58 125,66 119,73! 114,67 113,82 100,98 80,105 46,105 24,98'),
        'h', depth=7, exposure=14)
    for c in [[20, 86, 46, 94, 80, 94, 106, 84], [28, 95, 48, 100, 78, 100, 98, 93]]:
        stroke('#4a2024', c, [.6, 1.6, 1.6, .6])
    shape(ribbon([9, 76, 32, 84, 62, 87, 94, 84, 110, 72, 115, 62], [3, 5, 5, 5, 4, 2.4]), 'g', 1.3)
    for x, y in [(38, 90.5), (62, 92), (86, 90)]:
        oval(x, y, 4.2, 4.2, 'g', edge=1)
        oval(x, y, 2.6, 2.6, '#9ff6ff', edge=0)
        glow(x, y, 8, '#50e8ff', .6)
    line(INK, 2.4, 12, 73, 12, 66)
    lantern(12, 51, .82)
    spark(110, 24, 8)
    star(22, 34, 5)


def arcane_hourglass():
    # tilted orbit, back half first
    orbit = [(64 + 55*cos(t)*cos(-.32) - 17*sin(t)*sin(-.32), 64 + 55*cos(t)*sin(-.32) + 17*sin(t)*cos(-.32))
             for t in np.linspace(0, 2*pi, 81)]

    def arc(pts):
        line(INK, 6.4, *[v for q in pts for v in q])
        line('#e89a2c', 3.6, *[v for q in pts for v in q])
        line('#fff0a8', 1.2, *[v for q in pts for v in (q[0] - .4, q[1] - .7)])
    arc(orbit[40:])
    glass = sym('64,20! 88,21! 90,38 80,52 68,62 68,66 80,76 90,90 88,107! 64,108!')
    shape(glass, 'n', 2, exposure=-30)

    def sand():
        glow(64, 38, 24, '#7a50ff', .6)
        glow(64, 94, 26, '#7a50ff', .6)
        vol(path('36,40! 50,37 64,42 78,37 92,40! 80,54 67,62 61,62 48,54'), 'v', edge=0, depth=4, exposure=30)
        stroke('#ffc8ff', [64, 60, 64, 76, 64, 92], [2.6, 1.8, 2.4])
        vol(path('30,110! 42,97 56,90 64,83 72,90 86,97 98,110!'), 'v', edge=0, depth=5, exposure=34)
        stars(50, 30, 5, 76, 28, 4, 64, 35, 3, 48, 82, 4, 80, 84, 5, 56, 100, 5, 74, 102, 4, 72, 48, 3)
        glow(64, 86, 12, '#ffb0ff', .7)
    inside(glass, sand)
    stroke('#eaf2ff', [43, 26, 42, 38, 50, 49], [1, 3.6, .8])
    stroke('#eaf2ff', [43, 101, 42, 90, 50, 79], [.8, 3, .8])
    for x in (33, 95):
        tube('g', [x, 18, x + (3 if x < 64 else -3), 40, x, 64, x + (3 if x < 64 else -3), 88, x, 110], [6, 4.4, 7, 4.4, 6],
             exposure=14)
        oval(x, 64, 5, 5, 'g', edge=1.2)
    for y, d in [(14, 1), (114, -1)]:
        poly('g', 27, y - 6, 101, y - 6, 101, y + 6, 27, y + 6, edge=1.8)
        poly('g', 34, y + 6*d, 94, y + 6*d, 90, y + 10*d, 38, y + 10*d, edge=1.3, exposure=-20)
        for x in (40, 88):
            gem(x, y, 4, 4.6, 'c')
        gem(64, y, 7, 6.4, 'v')
    arc(orbit[:41])
    x, y = orbit[12]
    blob(x, y, 6.5, 6.5, 'c', edge=1.5, depth=3, exposure=30)
    x, y = orbit[34]
    moon(x, y, 7, 'm', -28, edge=1.3, depth=2, exposure=30)
    spark(113, 30, 8)
    star(16, 32, 5)


# ---------------------------------------------------------------- output

def render(name):
    """Same finish as the base set: 98 px subject, bloom, then downsample."""
    base.im = Image.new('RGBA', (N, N))
    globals()[name.split('_', 1)[1]]()
    art = base.im
    box = art.getchannel('A').point(lambda v: 255*(v > 90)).getbbox()
    w, h = box[2] - box[0], box[3] - box[1]
    # Clamp the scale so tall and wide subjects fill the same 98 px frame.
    k = max(w, h)/(100*S)
    x0, y0 = (box[0] + box[2])/2 - N*k/2, (box[1] + box[3])/2 - N*k/2
    pre = np.asarray(art).astype(float)
    pre[..., :3] *= pre[..., 3:]/255
    chans = [Image.fromarray(pre[..., c].astype('float32')).transform(
        (N, N), Image.Transform.AFFINE, (k, 0, x0, 0, k, y0), Image.Resampling.BICUBIC) for c in range(4)]
    a = np.stack([np.asarray(c) for c in chans], 2)
    a[..., :3] = a[..., :3]*255/np.maximum(a[..., 3:], 1)
    result = Image.fromarray(np.clip(a, 0, 255).astype('uint8'))
    light = ImageChops.multiply(result.convert('L').point(lambda v: max(0, (v - 180)*3)), result.getchannel('A'))
    halo = result.filter(ImageFilter.GaussianBlur(3*S))
    halo.putalpha(light.filter(ImageFilter.GaussianBlur(3*S)).point(lambda v: v*.64))
    return Image.alpha_composite(halo, result).resize((128, 128), Image.Resampling.LANCZOS)


def sheet():
    tw, th, cols = 184, 164, 6
    art = Image.new('RGB', (tw*cols + 24, th*4 + 24), '#101022')
    draw = ImageDraw.Draw(art)
    try:
        font = ImageFont.truetype('consola.ttf', 13)
    except OSError:
        font = ImageFont.load_default(size=12)
    for j, name in enumerate(NAMES):
        x, y = 12 + j % cols*tw, 12 + j//cols*th
        draw.rounded_rectangle((x + 3, y + 3, x + tw - 3, y + th - 3), 10, '#22233f', '#444460', 1)
        icon = Image.open(OUT/(name + '.png'))
        art.paste(icon, (x + 4, y + 6), icon)
        small = icon.resize((48, 48), Image.Resampling.LANCZOS)
        art.paste(small, (x + 131, y + 84), small)
        draw.text((x + tw/2, y + th - 17), name, '#e8d9c5', font, anchor='mm')
    SHEET.parent.mkdir(exist_ok=True, parents=True)
    art.save(SHEET)


def verify():
    for name in NAMES:
        icon = Image.open(OUT/(name + '.png'))
        a = np.asarray(icon)
        assert icon.size == (128, 128) and icon.mode == 'RGBA', name
        cover = (a[..., 3] > 127).mean()
        colors = len(np.unique(a[a[..., 3] > 127][:, :3], axis=0))
        assert .15 < cover < .8 and colors > 1000, (name, cover, colors)
        assert not a[[0, -1], :, 3].any() and not a[:, [0, -1], 3].any(), name + ' touches the edge'


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True, parents=True)
    picks = [n for n in NAMES if not sys.argv[1:] or any(w in n for w in sys.argv[1:])]
    for name in picks:
        render(name).save(OUT/(name + '.png'))
        print('painted', name)
    if all((OUT/(n + '.png')).exists() for n in NAMES):
        sheet()
        verify()
        print(len(NAMES), 'icons verified, sheet saved')
