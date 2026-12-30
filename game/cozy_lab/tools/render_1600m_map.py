"""The 1,600 m Cozy Moonlit Basin: layout data, checks, measurements and the drawn map.

    python render_1600m_map.py             checks the layout and draws the 2048 x 2048 map
    python render_1600m_map.py --report    checks the layout and prints its tables, draws nothing

Needs Pillow and NumPy. +X is east, +Z is south, metres, Sanctuary's court near height 0, as in
cozy_layout.gd. On the finished map one pixel is one metre; world (x, z) is pixel
(MAP_X + 800 + x, MAP_Y + 800 + z).

The tables below are the layout. The heightfield is a design sketch grown from them, good enough to
draw contours and to measure roads and sightlines, not a game terrain.
"""
import heapq
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parents[3] / "docs" / "phase8_bright_sands_scale" / "map_1600m_topographic.png"
HALF = 800
N = 2 * HALF
SEED = 1440

# ------------------------------------------------------------------ the layout

# id, number, name, centre, radius, hub (where its roads meet), hub height, threat tier, tint
REGIONS = [
    ("sanctuary", 1, "Sanctuary Heart", (60, 80), 75, (60, 80), 1, 1, (255, 176, 64)),
    ("citadel", 2, "Oracle's Bastion", (150, -155), 130, (108, -106), 26, 2, (180, 140, 255)),
    ("root_hollow", 3, "Whispering Root-Hollow", (-130, -90), 85, (-130, -90), 12, 2, (238, 107, 255)),
    ("waystone_cove", 4, "Sunken Waystone Cove", (-150, 125), 75, (-150, 118), 1, 1, (63, 208, 255)),
    ("emerald_fen", 5, "Emerald Fen", (320, 120), 115, (320, 120), 1.5, 1, (82, 224, 136)),
    ("oracle_highlands", 6, "Starlit Moor", (-110, -400), 120, (-110, -400), 52, 2, (120, 184, 255)),
    ("briar_deep", 7, "Briarwood Deep", (-390, -150), 135, (-390, -150), 25, 2, (255, 107, 120)),
    ("sunken_ruins", 8, "Moonfall Ruins", (-140, 350), 110, (-140, 350), 1, 2, (208, 120, 255)),
    ("windmill_terrace", 9, "Windmill Terrace", (640, 40), 120, (640, 40), 46, 1, (255, 206, 110)),
    ("crystal_mines", 10, "Crystal Cavern Mines", (-560, -510), 125, (-560, -510), 62, 3, (110, 226, 255)),
    ("lantern_harbor", 11, "Lantern Harbor", (80, 640), 110, (80, 630), -8, 1, (255, 150, 70)),
    ("observatory_ridge", 12, "Alpine Observatory Ridge", (110, -670), 110, (110, -670), 128, 2, (206, 220, 255)),
    ("sunken_crypts", 13, "Sunken Crypts", (-450, 560), 115, (-450, 560), 6, 3, (120, 170, 170)),
    ("herbalist_valley", 14, "Herbalist Valley", (480, 480), 130, (480, 470), 17, 1, (150, 220, 90)),
    ("floppy_badlands", 15, "Ancient Floppy Badlands", (-670, 130), 125, (-670, 130), 36, 3, (226, 112, 70)),
    ("sector_zero_rift", 16, "Sector-Zero Rift", (600, -580), 140, (560, -520), 72, 3, (104, 255, 174)),
]
REGION = {r[0]: r for r in REGIONS}

# The heart of each canon region in cozy_layout.gd, for the bearing check.
CANON = {
    "citadel": (8, -9), "root_hollow": (-9.5, -8), "waystone_cove": (-9.5, 9), "emerald_fen": (30, 12),
    "oracle_highlands": (-10, -52), "briar_deep": (-31, -14), "sunken_ruins": (-14, 31),
}
CANON_SANCTUARY = (9, 12)

# id, label, name, place, height
WAYSTONES = [
    ("w1", "W1", "Cove Waystone", (-200, 172), 2),
    ("w2", "W2", "Moor Waystone", (-160, -462), 56),
    ("w3", "W3", "Breakwater Waystone", (215, 662), -7),
    ("w4", "W4", "Threshing-Floor Waystone", (715, -70), 50),
    ("w5", "W5", "Unwritten Ford Waystone", (-625, 350), 18),
    ("w6", "W6", "Snowline Waystone", (340, -640), 98),
]

# Other places roads meet. The two mouths keep their exact offsets from the canon gate.
JUNCTIONS = {
    "ridge_mouth": ((105, -165), 33), "east_mouth": ((161, -97), 26),
    "lunar_arch": ((-400, 240), 40), "firebreak": ((440, -330), 74),
}

# id, name, place, how far its top stands over the ground
LANDMARKS = [
    ("crown", "Crown Watch", (272, -298), 24), ("mill", "Windmill Ridge", (640, 8), 24),
    ("arch", "Lunar Arch", (-400, 224), 38), ("monolith", "Sector-Zero Monolith", (622, -612), 90),
    ("dome", "Observatory Dome", (110, -694), 28), ("light", "Harbor Light", (160, 676), 40),
]

# name, points of (x, z, half width, water level) downstream
RIVERS = [
    ("Moonwater", [(0, -600, 6, 108), (-20, -520, 5, 88), (8, -450, 5, 68), (0, -380, 5, 50), (-8, -300, 5, 34),
                   (-14, -240, 5, 24), (-12, -185, 6, 13), (-16, -130, 6, 9), (-14, -60, 6, 4), (-10, -10, 8, -1.6)]),
    ("South River", [(-10, -10, 8, -1.6), (-20, 60, 7, -2), (-8, 120, 7, -2.4), (-30, 180, 9, -3), (-24, 260, 7, -4),
                     (-10, 340, 7, -5), (-20, 430, 8, -7), (10, 520, 9, -9), (24, 600, 10, -11), (34, 700, 14, -12)]),
    ("East River", [(-10, -10, 8, -1.6), (40, 10, 7, -1.8), (100, 16, 7, -2), (165, 8, 6, -2.4), (222, -18, 5, -3)]),
    ("Fen Brook", [(505, 505, 3, 15), (430, 440, 3, 12), (400, 350, 3, 8), (350, 260, 3.5, 4), (300, 190, 4, .5),
                   (288, 110, 4, -.4), (250, 50, 4, -1.4), (196, -4, 4, -2.7)]),
    ("Briar Beck", [(-480, -400, 3, 44), (-430, -300, 3, 34), (-360, -220, 3.5, 23), (-310, -150, 4, 17),
                    (-270, -60, 4, 10), (-250, 20, 4, 5), (-215, 90, 4, 0), (-140, 165, 5, -2.6), (-90, 168, 6, -3)]),
    ("Miller's Race", [(400, -170, 2.5, 58), (470, -90, 2.5, 40), (480, 0, 3, 20), (430, 70, 3, 6), (350, 92, 3, .4),
                       (288, 110, 3, -.4)]),
]
DRY_RIVER = [(-770, -40), (-700, 30), (-615, 100), (-600, 240), (-545, 340), (-505, 440), (-420, 500), (-330, 600),
             (-245, 735)]
# name, centre, radii, level
LAKES = [
    ("Mirror Tarn", (0, -612), (34, 24), 108), ("Falls Tarn", (-12, -190), (22, 14), 13),
    ("Cove Pool", (-78, 170), (50, 26), -3), ("Mothwater Pond", (508, 512), (30, 20), 15),
    ("Lantern Water", (80, 800), (330, 112), -12),
]

# from, to, kind, the bends between
ROADS = [
    ("sanctuary", "citadel", "lantern", [(80, 48), (92, 16), (98, -30), (86, -70)]),
    ("sanctuary", "waystone_cove", "lantern", [(25, 97), (-12, 114), (-70, 108), (-110, 110)]),
    ("sanctuary", "emerald_fen", "lantern", [(120, 90), (180, 72), (240, 98), (282, 128)]),
    ("sanctuary", "lantern_harbor", "lantern", [(88, 150), (68, 230), (100, 310), (66, 400), (92, 480), (62, 565)]),
    ("sanctuary", "sunken_ruins", "foot", [(46, 140), (34, 200), (8, 270), (-14, 322), (-75, 334)]),
    ("waystone_cove", "root_hollow", "lantern", [(-168, 60), (-146, 0), (-160, -45)]),
    ("root_hollow", "citadel", "lantern", [(-80, -102), (-15, -92), (40, -80), (80, -98)]),
    ("root_hollow", "briar_deep", "lantern", [(-190, -76), (-250, -112), (-320, -122)]),
    ("waystone_cove", "w1", "foot", [(-172, 138)]),
    ("w1", "sunken_ruins", "foot", [(-212, 230), (-178, 292)]),
    ("root_hollow", "oracle_highlands", "foot", [(-112, -150), (-160, -210), (-126, -270), (-150, -335)]),
    ("ridge_mouth", "oracle_highlands", "foot", [(82, -205), (62, -255), (15, -300), (-40, -325), (-66, -370)]),
    ("oracle_highlands", "w2", "foot", [(-140, -425)]),
    ("oracle_highlands", "briar_deep", "foot", [(-190, -372), (-250, -312), (-288, -240), (-345, -205)]),
    ("east_mouth", "emerald_fen", "lantern", [(215, -78), (262, -32), (274, 28), (304, 78)]),
    ("oracle_highlands", "observatory_ridge", "foot",
     [(-60, -440), (-86, -500), (-14, -534), (62, -520), (40, -566), (104, -590), (64, -640)]),
    ("oracle_highlands", "crystal_mines", "foot", [(-200, -432), (-290, -398), (-370, -452), (-470, -462)]),
    ("briar_deep", "crystal_mines", "foot", [(-450, -220), (-530, -305), (-545, -400)]),
    ("briar_deep", "floppy_badlands", "foot", [(-470, -118), (-560, -62), (-606, 30)]),
    ("briar_deep", "lunar_arch", "foot", [(-432, -60), (-416, 60), (-376, 150)]),
    ("lunar_arch", "sunken_ruins", "foot", [(-335, 284), (-262, 308), (-200, 326)]),
    ("lunar_arch", "floppy_badlands", "foot", [(-470, 208), (-560, 192)]),
    ("floppy_badlands", "w5", "foot", [(-698, 220), (-660, 296)]),
    ("w5", "sunken_crypts", "foot", [(-592, 432), (-528, 512)]),
    ("sunken_ruins", "sunken_crypts", "foot", [(-186, 424), (-280, 468), (-360, 540)]),
    ("sunken_ruins", "lantern_harbor", "foot", [(-112, 430), (-62, 500), (0, 572), (44, 604)]),
    ("sunken_crypts", "lantern_harbor", "foot", [(-380, 622), (-290, 648), (-200, 664), (-100, 654), (-20, 622), (40, 616)]),
    ("lantern_harbor", "w3", "lantern", [(135, 648)]),
    ("lantern_harbor", "herbalist_valley", "lantern", [(150, 602), (230, 588), (310, 545), (395, 515)]),
    ("emerald_fen", "herbalist_valley", "foot", [(370, 184), (412, 260), (456, 340), (470, 410)]),
    ("herbalist_valley", "windmill_terrace", "lantern", [(560, 440), (602, 350), (568, 260), (622, 150)]),
    ("emerald_fen", "windmill_terrace", "lantern", [(390, 116), (450, 72), (520, 92), (582, 52)]),
    ("windmill_terrace", "w4", "foot", [(692, -8)]),
    ("east_mouth", "firebreak", "foot", [(250, -98), (340, -132), (402, -210), (392, -272)]),
    ("w4", "firebreak", "foot", [(704, -160), (620, -232), (530, -292)]),
    ("firebreak", "sector_zero_rift", "foot", [(496, -396), (512, -462)]),
    ("firebreak", "w6", "foot", [(424, -440), (366, -545)]),
    ("observatory_ridge", "w6", "foot", [(190, -686), (270, -656)]),
    ("w6", "sector_zero_rift", "foot", [(420, -652), (500, -596)]),
    ("crystal_mines", "observatory_ridge", "secret", [(-450, -598), (-330, -640), (-200, -622), (-90, -652), (20, -664)]),
    ("floppy_badlands", "crystal_mines", "secret", [(-722, 10), (-700, -150), (-662, -300), (-620, -420)]),
    # The citadel's own halls join its gate to its two mouths.
    ("citadel", "ridge_mouth", "hall", []),
    ("citadel", "east_mouth", "hall", []),
]
UNDERWAYS = [
    ("Catacomb Trail", [(-140, 350), (-220, 455), (-330, 500), (-450, 560)]),
    ("Goblin Underway", [(-560, -510), (-480, -340), (-420, -260), (-390, -150)]),
    ("The Undertow", [(222, -18), (330, -190), (480, -440), (610, -585)]),
]

# (river, road from, road to): name. The checks fail if a crossing is missing here.
BRIDGES = {
    ("East River", "sanctuary", "citadel"): "Moonlit Bridge",
    ("South River", "sanctuary", "waystone_cove"): "West Causeway",
    ("Fen Brook", "sanctuary", "emerald_fen"): "Fen Footbridge",
    ("South River", "sanctuary", "sunken_ruins"): "Ruin Causeway",
    ("Moonwater", "root_hollow", "citadel"): "Cascade Crossing",
    ("Briar Beck", "root_hollow", "briar_deep"): "Toll-Root Bridge",
    ("Briar Beck", "waystone_cove", "w1"): "Hidden Boards",
    ("Moonwater", "ridge_mouth", "oracle_highlands"): "Postern Span",
    ("Briar Beck", "oracle_highlands", "briar_deep"): "Thornwater Log",
    ("Moonwater", "oracle_highlands", "observatory_ridge"): "Starfall Bridge",
    ("Miller's Race", "east_mouth", "emerald_fen"): "Sluice Boards",
    ("South River", "sunken_ruins", "lantern_harbor"): "Ferryman's Bridge",
    ("South River", "sunken_crypts", "lantern_harbor"): "Eel-Weir Boards",
    ("Fen Brook", "lantern_harbor", "herbalist_valley"): "Springhead Stones",
}

# Ring edges as (compass bearing from Sanctuary, distance). Ring 3 is everything past the second.
RING_1 = [(0, 118), (21, 112), (42, 140), (56, 300), (70, 700), (86, 760), (110, 850), (134, 850), (160, 760),
          (178, 740), (190, 600), (198, 260), (216, 205), (235, 225), (248, 300), (270, 305), (286, 200), (312, 150), (340, 120)]
RING_2 = [(0, 890), (10, 890), (16, 800), (24, 640), (39, 610), (52, 640), (64, 830), (90, 960), (134, 1100), (178, 960),
          (192, 800), (206, 600), (226, 540), (245, 560), (266, 570), (282, 660), (297, 690), (313, 680), (330, 700),
          (346, 800), (353, 890)]

# Shape of the land between: control heights, then ridges as (points, rise, half width).
LAND = [((-300, -620), 96), ((-760, -760), 120), ((-300, -760), 130), ((330, -760), 135), ((760, -760), 120),
        ((-720, -300), 58), ((-250, -60), 16), ((-400, 60), 26), ((-540, 260), 26), ((-740, 480), 30),
        ((-660, 700), 26), ((-260, 640), -4), ((-260, 760), -8), ((300, 620), 6), ((420, 740), 8), ((700, 680), 34),
        ((720, 420), 40), ((620, 260), 32), ((760, 160), 48), ((760, -300), 66), ((560, -160), 58), ((400, -80), 34),
        ((200, 280), 14), ((160, 480), 8), ((40, 260), 0), ((40, 420), -1), ((250, -420), 84), ((60, -430), 74),
        ((420, 10), 14), ((300, 330), 14)]
RIDGES = [
    ([(185, -200), (240, -250), (272, -284)], 118, 92),
    ([(312, -420), (250, -530), (195, -610)], 40, 66),
    ([(-800, -770), (-300, -780), (0, -790), (350, -780), (800, -760)], 70, 90),
    ([(-790, -700), (-780, -200), (-795, 300)], 44, 70),
    ([(-790, 420), (-720, 650), (-560, 780)], 34, 80),
    ([(790, -640), (785, 0), (790, 400)], 26, 55),
    ([(780, 560), (640, 740), (460, 790)], 30, 80),
    ([(-335, -335), (-240, -255), (-212, -165)], 24, 45), ([(-330, -60), (-312, 60), (-286, 190)], 22, 45),
    ([(130, 215), (185, 330), (165, 445), (215, 530)], 30, 60), ([(400, -30), (520, 170), (500, 280)], 18, 45),
    ([(-300, 400), (-250, 540)], 20, 45), ([(-555, -20), (-520, 120), (-500, 280)], 22, 45),
    ([(-440, -560), (-400, -640)], 40, 60), ([(-660, -590), (-600, -640)], 46, 70),
    ([(480, -640), (560, -700), (690, -690)], 34, 60),
]
RIFT = [(520, -650), (566, -606), (606, -596), (640, -556), (650, -500), (700, -450)]

# Straight from cozy_player.gd and cozy_vitals.gd.
WALK, SPRINT, STAMINA, DRAIN, REGEN, REGEN_WAIT = 3.2, 5.8, 100.0, 24.0, 13.0, 0.45
EYE = 1.3

# Ground colour by height.
HEIGHTS = [-24, -12, 0, 18, 45, 80, 120, 160, 240]
SHADES = [(10, 16, 30), (30, 66, 84), (38, 78, 92), (50, 70, 106), (72, 70, 124), (92, 80, 144), (118, 102, 164),
          (144, 130, 186), (196, 186, 218)]

TIER_INK = {1: (255, 190, 84), 2: (196, 140, 255), 3: (255, 84, 96)}

# ------------------------------------------------------------------ lines and fields


def place(node):
    if node in REGION:
        return REGION[node][5]
    if node in JUNCTIONS:
        return JUNCTIONS[node][0]
    return next(w[3] for w in WAYSTONES if w[0] == node)


def node_height(node):
    if node in REGION:
        return REGION[node][6]
    if node in JUNCTIONS:
        return JUNCTIONS[node][1]
    return next(w[4] for w in WAYSTONES if w[0] == node)


def smooth(points, step=4.0):
    """A Catmull-Rom curve through every point, extra columns carried along."""
    p = np.asarray(points, float)
    if len(p) < 3:
        n = max(2, int(np.hypot(*(p[-1] - p[0])[:2]) / step))
        return p[0] + (p[-1] - p[0]) * np.linspace(0, 1, n)[:, None]
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        n = max(2, int(np.hypot(*(c - b)[:2]) / step))
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        q = .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
        q[:, 2:] = (b + (c - b) * t)[:, 2:]
        out.append(q)
    return np.vstack([*out, p[-2:-1]])


def river_line(points):
    """A river's course: the curve through its points, swaying from bank to bank between its ends."""
    line = smooth(points)
    run = along(line)
    ahead = np.gradient(line[:, :2], axis=0)
    ahead /= np.maximum(np.hypot(*ahead.T), 1e-9)[:, None]
    sway = 9 * np.sin(run / 17 + points[0][0]) + 5 * np.sin(run / 41 + points[0][1])
    sway *= ease(0, 70, run) * ease(0, 70, run[-1] - run)
    line[:, 0] -= ahead[:, 1] * sway
    line[:, 1] += ahead[:, 0] * sway
    return line


def along(line):
    return np.r_[0, np.cumsum(np.hypot(*np.diff(line[:, :2], axis=0).T))]


def ease(a, b, v):
    t = np.clip((v - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


AXIS = np.arange(N) + .5 - HALF
XX, ZZ = np.meshgrid(AXIS.astype(np.float32), AXIS.astype(np.float32))


def near_line(line, reach):
    """Distance to a line everywhere within reach of it, and its extra columns at the nearest point."""
    dist = np.full((N, N), 1e6, np.float32)
    extra = [np.zeros((N, N), np.float32) for _ in range(line.shape[1] - 2)]
    for a, b in zip(line, line[1:]):
        lo, hi = np.minimum(a, b)[:2] - reach, np.maximum(a, b)[:2] + reach
        i0, j0 = np.clip(np.floor(lo + HALF), 0, N).astype(int)
        i1, j1 = np.clip(np.ceil(hi + HALF), 0, N).astype(int)
        if i0 >= i1 or j0 >= j1:
            continue
        box = np.s_[j0:j1, i0:i1]
        d = (b - a)[:2]
        t = np.clip(((XX[box] - a[0]) * d[0] + (ZZ[box] - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
        r = np.hypot(XX[box] - a[0] - d[0] * t, ZZ[box] - a[1] - d[1] * t)
        closer = r < dist[box]
        dist[box] = np.where(closer, r, dist[box])
        for k, field in enumerate(extra):
            field[box] = np.where(closer, a[2 + k] + (b[2 + k] - a[2 + k]) * t, field[box])
    return dist, extra


def noise(rng, wave):
    """Smooth noise, about -1 to 1, with bumps this many metres apart."""
    n = max(4, int(N / wave) + 3)
    small = Image.fromarray(rng.uniform(-1, 1, (n, n)).astype(np.float32))
    return np.asarray(small.resize((N, N), Image.BICUBIC))


def read(field, x, z):
    i = np.clip(np.asarray(x) + HALF, 0, N - 1).astype(int)
    j = np.clip(np.asarray(z) + HALF, 0, N - 1).astype(int)
    return field[j, i]


def lake_field(lake, wobble):
    _, (x, z), (rx, rz), _ = lake
    return np.hypot((XX - x) / rx, (ZZ - z) / rz) + wobble * .17


def build_land():
    """The heightfield, the water's level (nan where dry), and every road with its own height."""
    rng = np.random.default_rng(SEED)
    marks = [(r[5], r[6]) for r in REGIONS] + [(w[3], w[4]) for w in WAYSTONES] + list(JUNCTIONS.values()) + LAND
    marks += [((x, z), level + 4) for _, line in RIVERS for x, z, _, level in line]
    top, weight = np.zeros((N, N), np.float32), np.full((N, N), 1e-12, np.float32)
    for (x, z), h in marks:
        w = np.exp(-((XX - x) ** 2 + (ZZ - z) ** 2) / (2 * 62 ** 2)) + 1e-3 / (1 + ((XX - x) ** 2 + (ZZ - z) ** 2) / 9e3)
        top += w * h
        weight += w
    land = top / weight

    wide, crag = noise(rng, 90), 1 - np.abs(noise(rng, 70)) - .5 * np.abs(noise(rng, 30))
    for line, rise, half in RIDGES:
        d, _ = near_line(smooth(line, 10), half * 2.2)
        land += rise * np.exp(-(d / half) ** 2 * 1.4) * (.72 + .4 * crag)
    # Folds: the low swells that keep one pocket from seeing into the next.
    land += 5.5 * noise(rng, 58) + 2.0 * noise(rng, 26) + 3 * wide

    # The badlands lie in stacked slabs, and the mill hill is cut in terraces.
    for rid, step, edge in (("floppy_badlands", 9, .86), ("windmill_terrace", 6, .7)):
        _, _, _, (x, z), r, *_ = REGION[rid]
        inside = 1 - ease(r * .8, r * 1.35, np.hypot(XX - x, ZZ - z) + 14 * wide)
        k = land / step
        land += inside * ((np.floor(k) + ease(edge - .15, 1, k - np.floor(k))) * step - land)

    d, _ = near_line(smooth(DRY_RIVER), 40)
    land -= 5 * np.exp(-(d / 11) ** 2)
    d, _ = near_line(np.asarray(RIFT, float), 90)
    rift = d + 7 * noise(rng, 22)

    # Level ground at every hub, waystone and junction.
    pads = [(r[5], r[6], 24) for r in REGIONS] + [(w[3], w[4], 13) for w in WAYSTONES]
    pads += [(at, h, 10) for at, h in JUNCTIONS.values()]
    for (x, z), h, r in pads:
        land += (h - land) * (1 - ease(r, r * 2.6, np.hypot(XX - x, ZZ - z)))
    land += (-24 - land) * (1 - ease(10, 26, rift))

    water = np.full((N, N), np.nan, np.float32)
    for _, line in RIVERS:
        d, (half, level) = near_line(river_line(line), 70)
        off = d - half
        land = np.where(off < 60, np.minimum(land, level + 1.2 + .1 * np.maximum(off, 0) + .012 * np.maximum(off, 0) ** 2), land)
        land = np.where(off < 16, np.maximum(land, level + 1), land)
        wet = off < 0
        land = np.where(wet, level - 1.4, land)
        water = np.where(wet, level, water)
    wobble = noise(rng, 40) + .5 * noise(rng, 18)
    for lake in LAKES:
        q, level = lake_field(lake, wobble), lake[3]
        shore = (q - 1) * min(lake[2])
        land = np.where(shore < 80, np.minimum(land, level + 1.2 + .12 * np.maximum(shore, 0) + .02 * np.maximum(shore, 0) ** 2), land)
        land = np.where(shore < 8, np.maximum(land, level + .8), land)
        land = np.where(shore < 0, level - 1 - 5 * ease(0, .5, 1 - q), land)
        water = np.where(shore < 0, level, water)

    # Roads are graded to climb no more than 30 in 100, and the ground is cut and filled to meet them.
    roads = []
    for a, b, kind, bends in ROADS:
        line = smooth([place(a), *bends, place(b)])
        run = along(line)
        h = read(land, line[:, 0], line[:, 1]).astype(float)
        level = read(water, line[:, 0], line[:, 1])
        if kind == "hall":
            h = np.linspace(node_height(a), node_height(b), len(h))
        else:
            h = np.where(np.isnan(level), h, np.nan_to_num(level) + 2.2)
            pad = np.pad(h, 7, mode="edge")
            h = np.convolve(pad, np.ones(15) / 15, "valid")
            h[0], h[-1] = node_height(a), node_height(b)
            gap = np.diff(run)
            for _ in range(400):
                rise = np.diff(h)
                over = np.sign(rise) * np.maximum(np.abs(rise) - .30 * gap, 0) / 2
                if np.abs(over).max() < .005:
                    break
                h[:-1] += over
                h[1:] -= over
                h[0], h[-1] = node_height(a), node_height(b)
            d, (bed,) = near_line(np.c_[line, h], 24)
            blend = (1 - ease(3.5, 22, d)) * np.isnan(water)
            land += blend * (bed - land)
        roads.append({"a": a, "b": b, "kind": kind, "line": line, "h": h, "len": float(run[-1])})
    return land.astype(np.float32), water, roads


# ------------------------------------------------------------------ checks and measurements


def bearing(a, b):
    return math.degrees(math.atan2(b[0] - a[0], a[1] - b[1])) % 360


def ring_edge(ring, degrees):
    deg = np.array([p[0] for p in ring] + [ring[0][0] + 360], float)
    r = np.array([p[1] for p in ring] + [ring[0][1]], float)
    k = np.clip(np.searchsorted(deg, np.asarray(degrees) % 360, "right") - 1, 0, len(ring) - 1)
    return r[k] + (r[k + 1] - r[k]) * ease(0, 1, (np.asarray(degrees) % 360 - deg[k]) / (deg[k + 1] - deg[k]))


def ring_field(x, z):
    sx, sz = REGION["sanctuary"][3]
    turn = np.degrees(np.arctan2(x - sx, sz - z)) % 360
    r = np.hypot(x - sx, z - sz)
    return 1 + (r > ring_edge(RING_1, turn)).astype(int) + (r > ring_edge(RING_2, turn)).astype(int)


def crossings(line, river):
    """Where two lines meet."""
    a, b = line[:-1, :2], line[1:, :2]
    c, d = river[:-1, :2], river[1:, :2]
    r, s = (b - a)[:, None], (d - c)[None]
    gap = c[None] - a[:, None]
    cross = r[..., 0] * s[..., 1] - r[..., 1] * s[..., 0]
    cross = np.where(np.abs(cross) < 1e-9, 1e-9, cross)
    t = (gap[..., 0] * s[..., 1] - gap[..., 1] * s[..., 0]) / cross
    u = (gap[..., 0] * r[..., 1] - gap[..., 1] * r[..., 0]) / cross
    hits = np.argwhere((t >= 0) & (t < 1) & (u >= 0) & (u < 1))
    return [a[i] + (b[i] - a[i]) * t[i, j] for i, j in hits]


def find_bridges(roads):
    found = []
    for name, points in RIVERS:
        river = river_line(points)
        for road in roads:
            if road["kind"] == "hall":
                continue
            for at in crossings(road["line"], river):
                k = np.argmin(np.hypot(*(road["line"][:, :2] - at).T))
                ahead = road["line"][min(k + 1, len(road["line"]) - 1)] - road["line"][max(k - 1, 0)]
                found.append(((name, road["a"], road["b"]), at, math.atan2(ahead[1], ahead[0])))
    return found


def check(roads, bridges, water):
    """Every promise the layout makes that a machine can hold it to."""
    bad = []
    for rid, _, name, (x, z), r, *_ in REGIONS:
        if max(abs(x), abs(z)) + r > HALF:
            bad.append(f"{name} runs off the map")
        for other in REGIONS:
            if other[0] > rid and math.dist((x, z), other[3]) < r + other[4]:
                bad.append(f"{name} overlaps {other[2]}")
        inside = np.hypot(XX - x, ZZ - z) < r
        share = float((ring_field(XX[inside], ZZ[inside]) == REGION[rid][7]).mean())
        if share < .9:
            bad.append(f"{name} is only {share:.0%} inside ring {REGION[rid][7]}")
    for rid, at in CANON.items():
        turn = abs((bearing(CANON_SANCTUARY, at) - bearing(REGION["sanctuary"][3], REGION[rid][5]) + 180) % 360 - 180)
        if turn > 25:
            bad.append(f"{REGION[rid][2]} is {turn:.0f} degrees off its canon bearing")
    keys = [b[0] for b in bridges]
    bad += [f"unnamed crossing {k}" for k in keys if k not in BRIDGES]
    bad += [f"no crossing for bridge {k}" for k in BRIDGES if k not in keys]
    bad += [f"{k} crosses more than once" for k in set(keys) if keys.count(k) > 1]
    for name, line in RIVERS:
        if any(b[3] > a[3] for a, b in zip(line, line[1:])):
            bad.append(f"{name} runs uphill")
        # Every river but the one that goes underground ends in other water.
        end = np.array(line[-1][:2], float)
        meets = [near for other, course in RIVERS if other != name
                 for near in np.hypot(*(river_line(course)[:, :2] - end).T) - river_line(course)[:, 2]]
        meets += [(np.hypot((end[0] - x) / rx, (end[1] - z) / rz) - 1) * min(rx, rz) for _, (x, z), (rx, rz), _ in LAKES]
        if name != "East River" and min(meets) > line[-1][2]:
            bad.append(f"{name} stops {min(meets):.0f} m short of other water")
    for road in roads:
        wet = ~np.isnan(read(water, road["line"][:, 0], road["line"][:, 1]))
        for x, z in road["line"][wet][:, :2]:
            if min((math.dist((x, z), b[1]) for b in bridges), default=1e9) > 25:
                bad.append(f"road {road['a']} - {road['b']} is in the water at ({x:.0f}, {z:.0f})")
                break
        grade = np.abs(np.diff(road["h"])) / np.maximum(np.diff(along(road["line"])), .5)
        if grade.max() > .42:
            bad.append(f"road {road['a']} - {road['b']} climbs {grade.max():.2f}")
    return bad


def shortest(roads, start, kinds=("lantern", "foot", "hall")):
    links = {}
    for road in roads:
        if road["kind"] in kinds:
            links.setdefault(road["a"], []).append((road["b"], road["len"]))
            links.setdefault(road["b"], []).append((road["a"], road["len"]))
    best, came, heap = {start: 0.0}, {}, [(0.0, start)]
    while heap:
        d, at = heapq.heappop(heap)
        if d > best[at]:
            continue
        for to, far in links.get(at, []):
            if d + far < best.get(to, 1e9):
                best[to], came[to] = d + far, at
                heapq.heappush(heap, (d + far, to))
    return best, came


def paced_speed():
    """Sprint until the breath is gone, walk until it is back, over and over."""
    burst = STAMINA / DRAIN
    rest = REGEN_WAIT + STAMINA / REGEN
    return (SPRINT * burst + WALK * rest) / (burst + rest)


def clock(seconds):
    return f"{int(round(seconds)) // 60}:{int(round(seconds)) % 60:02d}"


def times(metres):
    return f"{metres:,.0f} m | {clock(metres / WALK)} | {clock(metres / paced_speed())} | {clock(metres / SPRINT)}"


def sightlines(land, roads):
    """How far a wizard can see another wizard over bare ground, all round, every 20 m of road."""
    spots = np.vstack([r["line"][::5, :2] for r in roads if r["kind"] != "hall"])
    reach = np.arange(4, 401, 4.0)
    turn = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    x = spots[:, 0, None, None] + np.cos(turn)[None, :, None] * reach
    z = spots[:, 1, None, None] + np.sin(turn)[None, :, None] * reach
    eye = read(land, spots[:, 0], spots[:, 1])[:, None, None] + EYE
    ground = read(land, x, z)
    slope = (ground - eye) / reach
    horizon = np.maximum.accumulate(np.concatenate([np.full_like(slope[..., :1], -9), slope[..., :-1]], -1), -1)
    hidden = (ground + EYE - eye) / reach < horizon
    outside = (np.abs(x) > HALF) | (np.abs(z) > HALF)
    stop = hidden | outside
    return np.where(stop.any(-1), reach[stop.argmax(-1)], 400.0)


def sees(land, spot, mark):
    """Can this spot see a landmark's top over bare ground?"""
    _, _, at, tall = mark
    far = math.dist(spot, at)
    t = np.arange(4, max(far - 12, 5), 3.0) / far
    eye = float(read(land, *spot)) + EYE
    top = float(read(land, *at)) + tall
    ground = read(land, spot[0] + (at[0] - spot[0]) * t, spot[1] + (at[1] - spot[1]) * t)
    return bool((ground < eye + (top - eye) * t).all())


def report(land, water, roads, bridges):
    pace = paced_speed()
    print(f"\nPaced speed {pace:.2f} m/s. Terrain {land.min():.0f} to {land.max():.0f} m. "
          f"Water {100 * np.isfinite(water).mean():.1f}% of the square.")
    steep = np.hypot(*np.gradient(land))
    walk = (steep <= .9) & np.isnan(water)
    print(f"Walkable (dry, slope <= 0.9): {walk.mean():.0%} of 2.56 km2 = {walk.sum() / 1e6:.2f} km2")
    rings = ring_field(XX, ZZ)
    print("Rings:", ", ".join(f"{k}: {(rings == k).sum() / 1e6:.2f} km2" for k in (1, 2, 3)))

    print("\n## regions: ground inside, share in ring, nearest waystone by road, landmarks seen from hub")
    for rid, num, name, (x, z), r, hub, _, tier, _ in REGIONS:
        inside = np.hypot(XX - x, ZZ - z) < r
        lo, hi = np.percentile(land[inside], (5, 95))
        share = (rings[inside] == tier).mean()
        best, _ = shortest(roads, rid)
        w = min(WAYSTONES, key=lambda w: best[w[0]])
        seen = [m[1] for m in LANDMARKS if sees(land, hub, m)]
        print(f"{num:2d} {name:26s} {lo:6.0f} to {hi:4.0f} m  {share:.0%}  {w[1]} {best[w[0]]:.0f} m  "
              f"{clock(best[w[0]] / WALK)}  {', '.join(seen) or '-'}")

    massif = np.where((XX > 100) & (XX < 400) & (ZZ > -460) & (ZZ < -120), land, -99)
    j, i = np.unravel_index(massif.argmax(), massif.shape)
    print(f"Highest ground of the citadel's mountain: {massif.max():.0f} m at ({AXIS[i]:.0f}, {AXIS[j]:.0f})")
    for lake in LAKES:
        print(f"{lake[0]}: level {lake[3]} m")

    print("\n## from Sanctuary by road: metres | walk | paced | pure sprint")
    best, _ = shortest(roads, "sanctuary")
    for r in REGIONS[1:]:
        print(f"{r[2]:26s} | {times(best[r[0]])}")
    print("\n## crossings: metres | walk | paced | pure sprint")
    print("Edge to edge, straight     |", times(1600))
    print("Corner to corner, straight |", times(1600 * math.sqrt(2)))
    pairs = [("floppy_badlands", "windmill_terrace"), ("observatory_ridge", "lantern_harbor"),
             ("crystal_mines", "herbalist_valley"), ("sunken_crypts", "sector_zero_rift")]
    for a, b in pairs:
        best, came = shortest(roads, a)
        way = [b]
        while way[-1] != a:
            way.append(came[way[-1]])
        print(f"{REGION[a][2]} to {REGION[b][2]} | {times(best[b])} | via {' > '.join(reversed(way))}")
    far = max(((shortest(roads, a[0])[0][b[0]], a[2], b[2]) for a in REGIONS for b in REGIONS))
    print(f"Farthest two regions: {far[1]} to {far[2]}, {far[0]:.0f} m")

    print("\n## road lengths")
    for kind in ("lantern", "foot", "secret", "hall"):
        some = [r for r in roads if r["kind"] == kind]
        print(f"{kind}: {len(some)} roads, {sum(r['len'] for r in some):,.0f} m, longest {max(r['len'] for r in some):.0f} m")
    for name, line in RIVERS:
        print(f"{name}: {along(river_line(line))[-1]:.0f} m, {line[0][3]} to {line[-1][3]} m")
    for name, line in UNDERWAYS:
        print(f"{name}: {along(smooth(line))[-1]:.0f} m")
    for key, at, _ in bridges:
        print(f"{BRIDGES[key]}: ({at[0]:.0f}, {at[1]:.0f}) over {key[0]}")
    grades = np.concatenate([np.abs(np.diff(r["h"])) / np.maximum(np.diff(along(r["line"])), .5) for r in roads])
    print(f"Road grade: median {np.median(grades):.2f}, 95th {np.percentile(grades, 95):.2f}, steepest {grades.max():.2f}")

    print("\n## sightlines over bare ground")
    sight = sightlines(land, roads)
    print(f"{sight.size} rays: median {np.median(sight):.0f} m, within 80 m {(sight <= 80).mean():.0%}, "
          f"within 45 m {(sight <= 45).mean():.0%}, past 200 m {(sight > 200).mean():.0%}")
    spots = np.vstack([r["line"][::10, :2] for r in roads if r["kind"] not in ("hall", "secret")])
    count = np.array([sum(sees(land, tuple(s), m) for m in LANDMARKS) for s in spots])
    print(f"{len(spots)} road spots: one landmark or more from {(count > 0).mean():.0%}, two or more {(count > 1).mean():.0%}")
    for m in LANDMARKS:
        ground = float(read(land, *m[2]))
        print(f"{m[1]}: ground {ground:.0f} m, top {ground + m[3]:.0f} m, seen from "
              f"{np.mean([sees(land, tuple(s), m) for s in spots]):.0%} of road spots")


# ------------------------------------------------------------------ the drawing

S = 2                       # drawn at twice the size, then reduced
SIZE = 2048
MAP_X, MAP_Y = 64, 176
INK, SEPIA, CREAM = (44, 28, 40), (104, 66, 48), (255, 240, 210)
NIGHT = (18, 12, 40)
AMBER, CYAN, EMERALD = (255, 200, 92), (110, 226, 255), (104, 255, 174)


def font(size, style=""):
    names = {"": ("pala.ttf", "DejaVuSerif.ttf"), "b": ("palab.ttf", "DejaVuSerif-Bold.ttf"),
             "i": ("palai.ttf", "DejaVuSerif-Italic.ttf"), "bi": ("palabi.ttf", "DejaVuSerif-BoldItalic.ttf")}[style]
    for name in names:
        try:
            return ImageFont.truetype(name, int(size * S))
        except OSError:
            pass
    return ImageFont.load_default(int(size * S))


def to_map(x, z):
    return (MAP_X + HALF + x) * S, (MAP_Y + HALF + z) * S


def paint_ground(land, water):
    """The lit, tinted land as a picture, one pixel to the metre."""
    rng = np.random.default_rng(SEED + 1)
    ground = np.stack([np.interp(land, HEIGHTS, [s[c] for s in SHADES]) for c in range(3)], -1)
    # Each region leans toward its own colour.
    for _, _, _, (x, z), r, _, _, _, tint in REGIONS:
        near = .30 * (1 - ease(r * .55, r * 1.45, np.hypot(XX - x, ZZ - z)))[..., None]
        ground += near * (np.array(tint) * .62 - ground)
    dz, dx = np.gradient(land)
    lift = 1.7
    light = (dx * lift * .6 + dz * lift * .6 + .62) / np.sqrt(1 + (lift * dx) ** 2 + (lift * dz) ** 2)
    ground *= (.42 + .95 * np.clip(light, 0, 1.05))[..., None]
    ground *= (1 + .05 * noise(rng, 5) + .06 * noise(rng, 120))[..., None]
    wet = np.isfinite(water)
    deep = np.clip((np.nan_to_num(water) - land) / 6, 0, 1)[..., None]
    sea = np.array((58, 150, 190)) * (1 - deep) + np.array((22, 70, 124)) * deep
    sea = sea * (1 + .05 * noise(rng, 9))[..., None]
    ground = np.where(wet[..., None], sea, ground)
    abyss = (land < -14) & ~wet
    glow = (rng.random((N, N)) > .93) & abyss
    ground = np.where(glow[..., None], np.array(EMERALD) * .8, ground)
    return np.clip(ground, 0, 255)


def enlarge(field):
    return np.asarray(Image.fromarray(field.astype(np.float32)).resize((N * S, N * S), Image.BICUBIC))


def contour_mask(tall, step, thick):
    k = np.floor(tall / step)
    line = np.zeros(k.shape, bool)
    line[:, 1:] |= k[:, 1:] != k[:, :-1]
    line[1:] |= k[1:] != k[:-1]
    mask = Image.fromarray((line * 255).astype(np.uint8))
    return mask.filter(ImageFilter.MaxFilter(3)) if thick else mask


def parchment():
    rng = np.random.default_rng(SEED + 2)
    n = SIZE
    def rough(wave):
        k = int(n / wave) + 3
        return np.asarray(Image.fromarray(rng.uniform(-1, 1, (k, k)).astype(np.float32)).resize((n, n), Image.BICUBIC))
    tone = 1 + .05 * rough(300) + .035 * rough(60) + .025 * rough(9) + .02 * rough(2)
    y, x = np.mgrid[0:n, 0:n] / n
    edge = np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) + .008 * rough(40)
    tone *= .55 + .45 * ease(0, .045, edge)
    page = np.array((214, 188, 148))[None, None] * tone[..., None]
    return Image.fromarray(np.clip(page, 0, 255).astype(np.uint8)).resize((n * S, n * S), Image.BICUBIC)


def dashed(draw, points, on, off, fill, width):
    points = np.asarray(points, float)
    run = along(points)
    at = 0.0
    while at < run[-1]:
        t = np.linspace(at, min(at + on, run[-1]), 5)
        xs, zs = np.interp(t, run, points[:, 0]), np.interp(t, run, points[:, 1])
        draw.line([to_map(x, z) for x, z in zip(xs, zs)], fill=fill, width=width, joint="curve")
        at += on + off


class Pen:
    """Draws little pictures in map pixels around a point."""

    def __init__(self, draw, cx, cy, k=1.0):
        self.d, self.cx, self.cy, self.k = draw, cx, cy, k * S

    def p(self, *pts):
        return [(self.cx + x * self.k, self.cy + y * self.k) for x, y in pts]

    def poly(self, pts, fill, edge=NIGHT):
        self.d.polygon(self.p(*pts), fill=fill, outline=edge, width=S)

    def line(self, pts, fill, width=1.5):
        self.d.line(self.p(*pts), fill=fill, width=max(1, int(width * S)), joint="curve")

    def disc(self, x, y, r, fill, edge=NIGHT, ry=None):
        ry = r if ry is None else ry
        self.d.ellipse(self.p((x - r, y - ry), (x + r, y + ry)), fill=fill, outline=edge, width=S)

    def arc(self, x, y, r, a, b, fill, width):
        self.d.arc(self.p((x - r, y - r), (x + r, y + r)), a, b, fill=fill, width=int(width * S))

    def box(self, x0, y0, x1, y1, fill, edge=NIGHT):
        self.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fill, edge)


STONE, STONE_LIT, SLATE, WOOD = (124, 98, 168), (170, 144, 208), (62, 44, 104), (110, 70, 66)


def house(p, x, y, w, h, roof=SLATE, wall=(150, 112, 104)):
    p.box(x - w / 2, y - h, x + w / 2, y, wall)
    p.poly([(x - w * .66, y - h), (x, y - h - w * .62), (x + w * .66, y - h)], roof)
    p.box(x - w * .13, y - h * .62, x + w * .13, y - h * .2, AMBER, AMBER)


def draw_icon(d, rid, cx, cy):
    p = Pen(d, cx, cy)
    if rid == "sanctuary":
        p.disc(0, 4, 26, STONE_LIT, ry=15)
        p.disc(0, 4, 18, STONE, AMBER, ry=10)
        house(p, -21, 4, 15, 9)
        house(p, 21, 5, 15, 9)
        p.box(-3, -12, 3, 5, WOOD)
        p.poly([(-6, -12), (-5, -22), (5, -22), (6, -12)], AMBER)
        p.poly([(-7, -22), (0, -29), (7, -22)], SLATE)
    elif rid == "citadel":
        for x, w, top in ((-32, 12, -34), (32, 12, -34), (-17, 12, -52), (17, 12, -52)):
            p.box(x - w / 2, top, x + w / 2, 14, STONE)
            p.poly([(x - w * .7, top), (x, top - 18), (x + w * .7, top)], SLATE)
            p.box(x - 1.6, top + 7, x + 1.6, top + 13, AMBER, AMBER)
        p.box(-12, -44, 12, 14, STONE_LIT)
        p.poly([(-15, -44), (0, -74), (15, -44)], SLATE)
        p.disc(0, -32, 6, AMBER)
        p.poly([(-7, 14), (-7, -4), (0, -13), (7, -4), (7, 14)], (36, 20, 52))
        p.box(-38, -8, -12, 14, STONE)
        p.box(12, -8, 38, 14, STONE)
        p.arc(0, -80, 5, 20, 290, AMBER, 2)
    elif rid == "root_hollow":
        p.poly([(-28, 14), (-14, -2), (-12, -20), (12, -20), (14, -2), (28, 14), (10, 10), (0, 14), (-10, 10)], WOOD)
        p.disc(-13, -26, 15, (150, 66, 176), ry=12)
        p.disc(13, -27, 15, (128, 56, 166), ry=12)
        p.disc(0, -35, 15, (190, 92, 214), ry=12)
        p.disc(0, 2, 6.5, (30, 16, 40), ry=8)
        p.disc(-2.4, 1, 1.2, AMBER, AMBER)
        p.disc(2.4, 1, 1.2, AMBER, AMBER)
    elif rid == "waystone_cove":
        p.disc(0, 9, 26, (44, 126, 170), ry=9)
        p.poly([(-26, 6), (-24, -14), (-12, -24), (-8, -8), (-12, 6)], STONE)
        p.poly([(26, 6), (22, -18), (12, -22), (8, -6), (12, 6)], STONE)
        p.line([(-8, 14), (-8, 4), (12, 4), (12, 14)], WOOD, 2)
        p.line([(-14, 5), (18, 5)], (170, 120, 90), 3)
    elif rid == "emerald_fen":
        house(p, 10, 8, 24, 12, (54, 112, 84))
        for x, h in ((-26, 20), (-20, 27), (-14, 18), (28, 16)):
            p.line([(x, 10), (x + 1, 10 - h)], (70, 170, 110), 2)
            p.disc(x + 1, 10 - h, 2.2, (150, 96, 80), ry=5)
        p.disc(-18, 12, 11, (60, 170, 130), ry=4)
    elif rid == "oracle_highlands":
        for x, y, h in ((-26, 6, 18), (-15, -1, 24), (0, -4, 27), (15, -1, 23), (26, 6, 19), (-9, 13, 12), (11, 13, 12)):
            p.poly([(x - 4, y), (x - 3, y - h), (x + 2, y - h - 3), (x + 4, y)], STONE_LIT)
        p.disc(0, 4, 3, CYAN)
    elif rid == "briar_deep":
        for x, y, k in ((-22, 8, 1), (20, 9, 1.05), (-1, 2, 1.35)):
            p.line([(x, y), (x - 3 * k, y - 12 * k), (x + 2 * k, y - 22 * k)], WOOD, 4 * k)
            p.line([(x - 3 * k, y - 12 * k), (x - 13 * k, y - 20 * k), (x - 15 * k, y - 29 * k)], WOOD, 2)
            p.line([(x, y - 17 * k), (x + 11 * k, y - 22 * k), (x + 12 * k, y - 31 * k)], WOOD, 2)
            p.disc(x - 9 * k, y - 27 * k, 9 * k, (150, 44, 84), ry=6 * k)
            p.disc(x + 7 * k, y - 28 * k, 9 * k, (178, 58, 98), ry=6 * k)
    elif rid == "sunken_ruins":
        p.box(-26, -26, -18, 12, STONE)
        p.box(16, -18, 24, 12, STONE)
        p.arc(-1, -10, 21, 180, 318, STONE_LIT, 6)
        p.disc(-1, -14, 7, (190, 120, 235))
        p.poly([(-34, 14), (-20, 9), (0, 13), (18, 9), (33, 14)], SLATE)
    elif rid == "windmill_terrace":
        for x, y, k in ((-28, 6, .6), (28, 8, .62), (0, 6, 1.1)):
            p.poly([(x - 9 * k, y), (x - 6 * k, y - 26 * k), (x + 6 * k, y - 26 * k), (x + 9 * k, y)], (186, 148, 126))
            p.poly([(x - 8 * k, y - 26 * k), (x, y - 36 * k), (x + 8 * k, y - 26 * k)], SLATE)
            for q in range(4):
                a = math.radians(28 + 90 * q)
                c, s = math.cos(a), math.sin(a)
                hx, hy = x, y - 27 * k
                p.poly([(hx, hy), (hx + 23 * k * c, hy + 23 * k * s), (hx + 23 * k * c - 6 * k * s, hy + 23 * k * s + 6 * k * c),
                        (hx + 6 * k * c - 6 * k * s, hy + 6 * k * s + 6 * k * c)], CREAM)
            p.box(x - 1.8 * k, y - 14 * k, x + 1.8 * k, y - 8 * k, AMBER, AMBER)
    elif rid == "crystal_mines":
        p.poly([(-32, 12), (-22, -16), (-4, -28), (16, -20), (32, 12)], (74, 58, 116))
        p.poly([(-10, 12), (-10, -5), (0, -12), (10, -5), (10, 12)], (20, 12, 36))
        p.line([(-11, 12), (-11, -5), (11, -5), (11, 12)], WOOD, 3)
        for x, y, h, lean in ((-22, 13, 20, -5), (-16, 14, 13, 3), (20, 13, 24, 5), (27, 14, 14, 9)):
            p.poly([(x - 4, y), (x - 3 + lean, y - h), (x + 1 + lean, y - h - 5), (x + 4, y)], CYAN)
    elif rid == "lantern_harbor":
        house(p, -26, 3, 16, 10, (134, 62, 60))
        house(p, -8, 0, 18, 13)
        house(p, 11, 3, 15, 10, (134, 62, 60))
        p.poly([(18, 12), (40, 12), (36, 18), (22, 18)], WOOD)
        p.line([(28, 12), (28, -12)], WOOD, 2)
        p.poly([(29, -11), (40, 7), (29, 7)], CREAM)
    elif rid == "observatory_ridge":
        p.box(-20, -8, 20, 12, STONE_LIT)
        p.d.pieslice(p.p((-18, -28), (18, 10)), 180, 360, fill=SLATE, outline=NIGHT, width=S)
        p.poly([(-3, -11), (15, -36), (21, -32), (5, -9)], (222, 184, 104))
        p.box(-3, 1, 3, 12, AMBER)
    elif rid == "sunken_crypts":
        p.box(-20, -10, 20, 12, (92, 98, 128))
        p.poly([(-25, -10), (0, -25), (25, -10)], SLATE)
        p.box(-6, -4, 6, 12, (18, 12, 32))
        for x in (-14, 14):
            p.box(x - 2.5, -8, x + 2.5, 12, STONE_LIT)
        for x in (-34, 34):
            p.d.pieslice(p.p((x - 6, -4), (x + 6, 12)), 180, 360, fill=STONE, outline=NIGHT, width=S)
            p.box(x - 6, 4, x + 6, 13, STONE)
    elif rid == "herbalist_valley":
        house(p, 0, 2, 22, 12, (84, 120, 62))
        for row in range(3):
            y = 7 + row * 5
            p.line([(-32 + row * 2, y), (32 - row * 2, y)], (70, 116, 60), 2)
            for q in range(9):
                x = -28 + row * 2 + q * 7
                p.disc(x, y - 1, 2, ((222, 130, 220), (250, 226, 130), (140, 220, 255))[(q + row) % 3])
    elif rid == "floppy_badlands":
        for x, y, w, k in ((-19, 11, 30, 0), (15, 13, 26, 1), (-3, -4, 34, 2)):
            shade = ((96, 58, 74), (120, 66, 70), (150, 82, 76))[k]
            p.poly([(x - w / 2, y), (x - w / 2, y - w * .84), (x + w * .34, y - w * .84), (x + w / 2, y - w * .68), (x + w / 2, y)], shade)
            p.box(x - w * .22, y - w * .84, x + w * .2, y - w * .56, (184, 172, 190))
            p.box(x + w * .02, y - w * .8, x + w * .12, y - w * .6, shade)
            p.box(x - w * .32, y - w * .4, x + w * .32, y, (222, 196, 160))
    elif rid == "sector_zero_rift":
        p.poly([(-34, 16), (-20, 6), (-8, 11), (4, 3), (18, 10), (34, 5), (22, 18), (4, 14), (-12, 20)], (12, 40, 40), EMERALD)
        p.poly([(-13, 6), (-13, -58), (9, -58), (13, -53), (13, 6)], (30, 22, 50), EMERALD)
        p.box(-7, -58, 6, -44, (92, 88, 118))
        p.box(1, -56, 4, -46, (30, 22, 50))
        p.box(-9, -30, 9, 2, (24, 60, 58), EMERALD)
        for y in (-25, -19, -13, -7):
            p.line([(-6, y), (6 - (y % 4) * 2, y)], EMERALD, 1.5)


def gateway(d, cx, cy, k=1.0):
    p = Pen(d, cx, cy, k)
    p.disc(0, 9, 14, (36, 92, 128), CYAN, ry=5)
    p.arc(0, -4, 11, 150, 390, NIGHT, 7)
    p.arc(0, -4, 10, 150, 390, CYAN, 4)
    p.disc(0, -4, 4, CREAM, CYAN)


def moon_arch(d, cx, cy):
    p = Pen(d, cx, cy)
    p.arc(0, -8, 21, 150, 390, NIGHT, 11)
    p.arc(0, -8, 20, 150, 390, STONE_LIT, 8)
    p.disc(0, -10, 7, CREAM)


def lighthouse(d, cx, cy):
    p = Pen(d, cx, cy)
    p.poly([(-5, 6), (-3, -22), (3, -22), (5, 6)], CREAM)
    p.box(-4, -30, 4, -22, AMBER)
    p.poly([(-6, -30), (0, -37), (6, -30)], (134, 62, 60))


def lodge(d, cx, cy):
    house(Pen(d, cx, cy), 0, 6, 20, 11)


def bridge(d, cx, cy, turn, k=1.0):
    c, s = math.cos(turn), math.sin(turn)
    def at(u, v):
        return cx + (u * c - v * s) * S * k, cy + (u * s + v * c) * S * k
    d.polygon([at(-14, -5), at(14, -5), at(14, 5), at(-14, 5)], fill=(200, 158, 116), outline=NIGHT, width=S)
    for u in (-9, -3, 3, 9):
        d.line([at(u, -5), at(u, 5)], fill=(96, 62, 66), width=S)


def scatter_trees(d, land, water, roads, keep_clear):
    """Woods of small drawn trees, thick where the region is a wood."""
    rng = np.random.default_rng(SEED + 3)
    close = np.full((N, N), 1e6, np.float32)
    for road in roads:
        if road["kind"] != "hall":
            close = np.minimum(close, near_line(road["line"][::3], 14)[0])
    thick = .5 + .55 * noise(rng, 110)
    how = {"briar_deep": 1.5, "root_hollow": 1.3, "emerald_fen": .7, "herbalist_valley": .5, "windmill_terrace": .12,
           "floppy_badlands": .05, "sector_zero_rift": .12, "oracle_highlands": .18, "observatory_ridge": .3,
           "sanctuary": .5, "sunken_crypts": .7, "crystal_mines": .5}
    for rid, amount in how.items():
        x, z, r = *REGION[rid][3], REGION[rid][4]
        near = 1 - ease(r * .8, r * 1.4, np.hypot(XX - x, ZZ - z))
        thick += near * (amount - thick)
    steep = np.hypot(*np.gradient(land))
    spots = rng.uniform(-HALF + 14, HALF - 14, (9000, 2))
    spots = spots[np.argsort(spots[:, 1])]
    taken = set()
    for x, z in spots:
        cell = int(x // 11), int(z // 9)
        if cell in taken or rng.random() > read(thick, x, z) * .8:
            continue
        h = read(land, x, z)
        if np.isfinite(water[max(0, int(z + HALF) - 5):int(z + HALF) + 6, max(0, int(x + HALF) - 5):int(x + HALF) + 6]).any():
            continue
        if h > 135 or h < -13 or read(steep, x, z) > .8 or read(close, x, z) < 11:
            continue
        if any(x0 < x < x1 and z0 < z < z1 for x0, z0, x1, z1 in keep_clear):
            continue
        taken.add(cell)
        p = Pen(d, *to_map(x, z), k=rng.uniform(.75, 1.15))
        near = min(REGIONS, key=lambda r: math.dist(r[3], (x, z)) - r[4])
        if h > 48 or near[0] in ("observatory_ridge", "crystal_mines"):
            p.poly([(-4.5, 2), (0, -11), (4.5, 2)], (44, 50, 96))
            p.line([(0, -9), (2.6, 0)], (108, 116, 176), 1)
        else:
            tone = {"briar_deep": (132, 42, 84), "root_hollow": (144, 62, 172), "emerald_fen": (42, 122, 96),
                    "herbalist_valley": (80, 128, 74), "sunken_crypts": (64, 84, 104)}.get(near[0], (82, 58, 134))
            tone = tuple(int(v * rng.uniform(.85, 1.15)) for v in tone)
            p.line([(0, 3), (0, -3)], WOOD, 1.4)
            p.disc(0, -5, 5, tone, ry=4.4)
            p.disc(-1.4, -6.4, 1.9, tuple(min(255, int(v * 1.4)) for v in tone), None)


def words(d, at, text, size, style="b", fill=CREAM, anchor="mm", halo=3, align="center"):
    d.multiline_text(at, text, font=font(size, style), fill=fill, anchor=anchor, align=align, spacing=1 * S,
                     stroke_width=int(halo * S), stroke_fill=NIGHT)


def turned_words(img, x, z, text, size, degrees, fill):
    face = font(size, "i")
    w, h = int(face.getlength(text)) + 16 * S, int(size * 2 * S)
    tag = Image.new("RGBA", (w, h))
    ImageDraw.Draw(tag).text((w / 2, h / 2), text, font=face, fill=fill, anchor="mm", stroke_width=2 * S, stroke_fill=NIGHT)
    tag = tag.rotate(degrees, expand=True, resample=Image.BICUBIC)
    cx, cy = to_map(x, z)
    img.paste(tag, (int(cx - tag.width / 2), int(cy - tag.height / 2)), tag)


def medal(d, cx, cy, number, tier, r=11):
    d.ellipse((cx - r * S, cy - r * S, cx + r * S, cy + r * S), fill=NIGHT, outline=TIER_INK[tier], width=2 * S)
    d.text((cx, cy - S // 2), str(number), font=font(r * 1.2, "b"), fill=TIER_INK[tier], anchor="mm")


# Where each region's picture and name go, from its centre.
LABELS = {
    "sanctuary": ("Sanctuary\nHeart", (0, 40)), "citadel": ("Oracle's Bastion", (0, 34)),
    "root_hollow": ("Whispering\nRoot-Hollow", (0, 40)), "waystone_cove": ("Sunken\nWaystone Cove", (-8, -48)),
    "emerald_fen": ("Emerald Fen", (18, 32)), "oracle_highlands": ("Starlit Moor", (0, 32)),
    "briar_deep": ("Briarwood Deep\n& Goblin Hollow", (0, 40)), "sunken_ruins": ("Moonfall Ruins", (0, 32)),
    "windmill_terrace": ("Windmill\nTerrace", (0, 38)), "crystal_mines": ("Crystal Cavern\nMines", (0, 42)),
    "lantern_harbor": ("Lantern Harbor", (-14, 34)), "observatory_ridge": ("Alpine Observatory\nRidge", (0, 42)),
    "sunken_crypts": ("Sunken Crypts", (0, 34)), "herbalist_valley": ("Herbalist Valley", (0, 40)),
    "floppy_badlands": ("Ancient Floppy\nBadlands", (0, 42)), "sector_zero_rift": ("Sector-Zero Rift", (4, 40)),
}
ICON_AT = {"citadel": (128, -128), "sector_zero_rift": (622, -606), "lantern_harbor": (80, 636), "waystone_cove": (-150, 118)}


def draw_map(img, land, water, roads, bridges):
    size = (N * S, N * S)
    ground = paint_ground(land, water)
    # Warm light along every lantern road and at every hub.
    glow = Image.new("L", (N, N))
    g = ImageDraw.Draw(glow)
    lamps = []
    for road in roads:
        if road["kind"] == "lantern":
            run = along(road["line"])
            for t in np.arange(20, run[-1] - 10, 50):
                lamps.append((np.interp(t, run, road["line"][:, 0]), np.interp(t, run, road["line"][:, 1])))
    for x, z in lamps:
        g.ellipse((x + HALF - 13, z + HALF - 13, x + HALF + 13, z + HALF + 13), fill=130)
    for r in REGIONS:
        x, z = r[5]
        g.ellipse((x + HALF - 34, z + HALF - 34, x + HALF + 34, z + HALF + 34), fill=170 if r[7] == 1 else 90)
    warm = np.asarray(glow.filter(ImageFilter.GaussianBlur(12)), float)[..., None] / 255
    ground = np.clip(ground + warm * np.array((150, 92, 30)), 0, 255).astype(np.uint8)
    face = Image.fromarray(ground).resize(size, Image.BICUBIC)

    tall = enlarge(land)
    dry = Image.fromarray(np.where(np.isfinite(water), 0, 255).astype(np.uint8)).resize(size, Image.BILINEAR)
    for step, thick, strength in ((10, False, .55), (50, True, .8)):
        mask = np.asarray(contour_mask(tall, step, thick), float) * np.asarray(dry, float) / 255 * strength
        face.paste(Image.new("RGB", size, (206, 178, 214) if thick else (150, 128, 184)), (0, 0), Image.fromarray(mask.astype(np.uint8)))

    # The page shows through the map's burnt edge.
    rng = np.random.default_rng(SEED + 4)
    inset = np.minimum(np.minimum(XX + HALF, HALF - XX), np.minimum(ZZ + HALF, HALF - ZZ)) + 2.5 * noise(rng, 14)
    fade = Image.fromarray((255 * ease(0, 6, inset)).astype(np.uint8)).resize(size, Image.BICUBIC)
    burn = (.35 + .65 * ease(2, 34, inset + 5 * noise(rng, 50)))
    burn = np.asarray(Image.fromarray(burn.astype(np.float32)).resize(size, Image.BICUBIC))[..., None]
    face = Image.fromarray((np.asarray(face) * np.clip(burn, 0, 1)).astype(np.uint8))
    img.paste(face, (MAP_X * S, MAP_Y * S), fade)
    d = ImageDraw.Draw(img, "RGBA")

    # Rings, then the dry river, then roads.
    sx, sz = REGION["sanctuary"][3]
    turn = np.arange(0, 360.1, 1)
    for ring, tier in ((RING_1, 1), (RING_2, 2)):
        r = ring_edge(ring, turn)
        pts = np.c_[sx + r * np.sin(np.radians(turn)), sz - r * np.cos(np.radians(turn))]
        run = along(pts)
        for t in np.arange(0, run[-1], 15):
            x0, x1 = np.interp((t, t + 7), run, pts[:, 0])
            z0, z1 = np.interp((t, t + 7), run, pts[:, 1])
            if max(abs(x0), abs(z0), abs(x1), abs(z1)) < HALF - 9:
                d.line([to_map(x0, z0), to_map(x1, z1)], fill=(*TIER_INK[tier + 1], 215), width=3 * S)
    dashed(d, smooth(DRY_RIVER), 5, 6, (226, 140, 96, 230), 3 * S)

    for road in roads:
        pts = [to_map(x, z) for x, z in road["line"][:, :2]]
        if road["kind"] == "lantern":
            d.line(pts, fill=(*NIGHT, 230), width=8 * S, joint="curve")
            d.line(pts, fill=(226, 170, 96), width=4 * S, joint="curve")
        elif road["kind"] == "foot":
            d.line(pts, fill=(*NIGHT, 170), width=6 * S, joint="curve")
            dashed(d, road["line"], 9, 5, (232, 204, 164), 3 * S)
        elif road["kind"] == "secret":
            dashed(d, road["line"], 3, 7, (255, 150, 236), 3 * S)
    for _, line in UNDERWAYS:
        dashed(d, smooth(line), 7, 9, (120, 244, 224, 220), int(1.6 * S))
    for x, z in lamps:
        cx, cy = to_map(x, z)
        d.ellipse((cx - 2.6 * S, cy - 2.6 * S, cx + 2.6 * S, cy + 2.6 * S), fill=(255, 236, 170), outline=(150, 80, 30), width=S)

    boxes = []
    for rid, (text, (lx, lz)) in LABELS.items():
        x, z = REGION[rid][3]
        ix, iz = ICON_AT.get(rid, (x, z))
        wide = 5.2 * max(len(t) for t in text.split("\n")) + 16
        boxes += [(ix - 46, iz - 44, ix + 46, iz + 24), (x + lx - wide, z + lz - 18, x + lx + wide, z + lz + 24)]
    boxes += [(w[3][0] - 26, w[3][1] - 24, w[3][0] + 26, w[3][1] + 34) for w in WAYSTONES]
    boxes += [(-452, 188, -348, 282), (384, -366, 496, -296), (240, -346, 370, -276), (128, 630, 192, 690)]
    boxes += [(b[1][0] - 18, b[1][1] - 12, b[1][0] + 18, b[1][1] + 16) for b in bridges]
    scatter_trees(d, land, water, roads, boxes)

    for _, at, turn_ in bridges:
        bridge(d, *to_map(*at), turn_)
    for rid in sorted(LABELS, key=lambda r: ICON_AT.get(r, REGION[r][3])[1]):
        draw_icon(d, rid, *to_map(*ICON_AT.get(rid, REGION[rid][3])))
    moon_arch(d, *to_map(-400, 226))
    lodge(d, *to_map(440, -338))
    lighthouse(d, *to_map(160, 676))
    p = Pen(d, *to_map(272, -298))
    p.box(-4, -24, 4, 2, STONE_LIT)
    p.poly([(-6, -24), (0, -36), (6, -24)], SLATE)
    p.disc(0, -17, 2, AMBER, AMBER)
    for x, z in (JUNCTIONS["ridge_mouth"][0], JUNCTIONS["east_mouth"][0]):
        q = Pen(d, *to_map(x, z))
        q.poly([(-6, 5), (-6, -3), (0, -9), (6, -3), (6, 5)], (24, 14, 40), CREAM)

    for x, z, text, tilt in ((26, -455, "Moonwater", -80), (-46, 268, "South River", -88), (130, 34, "East River", 4),
                             (372, 330, "Fen Brook", -64), (-292, -44, "Briar Beck", -70), (512, -44, "Miller's Race", -78),
                             (-578, 300, "The Unwritten River (dry)", -64)):
        turned_words(img, x, z, text, 12.5, tilt, (176, 226, 250) if "dry" not in text else (246, 178, 136))
    for x, z, text, tilt in ((-302, 520, "Catacomb Trail", -24), (-498, -322, "Goblin Underway", -62), (345, -205, "The Undertow", -56)):
        turned_words(img, x, z, text, 11.5, tilt, (150, 246, 228))
    d = ImageDraw.Draw(img, "RGBA")
    words(d, to_map(80, 752), "L A N T E R N   W A T E R", 16, "i", (176, 226, 250), halo=2)
    words(d, to_map(-34, -628), "Mirror\nTarn", 11.5, "i", (176, 226, 250), "rm", 2)
    words(d, to_map(-400, 262), "Lunar Arch", 13.5, "bi")
    words(d, to_map(440, -316), "Firebreak Lodge", 13, "bi")
    words(d, to_map(284, -318), "Crown Watch", 13, "bi", anchor="lm")
    words(d, to_map(160, 699), "Harbor Light", 12, "bi")
    words(d, to_map(630, -684), "Sector-Zero Monolith", 13, "bi", EMERALD)

    # Heights of a few summits.
    for x, z, lower in ((272, -298, 12), (110, -640, 0), (640, 100, 0), (-640, -610, 0)):
        cx, cy = to_map(x, z + lower)
        d.polygon([(cx - 4 * S, cy + 3 * S), (cx, cy - 5 * S), (cx + 4 * S, cy + 3 * S)], fill=CREAM, outline=NIGHT)
        words(d, (cx + 7 * S, cy), f"{float(read(land, x, z)):.0f}", 11, "", anchor="lm", halo=2)

    for _, tag, _, at, _ in WAYSTONES:
        cx, cy = to_map(*at)
        gateway(d, cx, cy)
        words(d, (cx, cy + 23 * S), tag, 15, "b", CYAN)
    for rid, num, *_, tier, _ in REGIONS:
        text, (lx, lz) = LABELS[rid]
        x, z = REGION[rid][3]
        cx, cy = to_map(x + lx, z + lz)
        face_ = font(17, "b")
        wide = max(face_.getlength(t) for t in text.split("\n"))
        words(d, (cx + 7 * S, cy), text, 17, "b")
        medal(d, cx - wide / 2 - 9 * S, cy, num, tier)
    return lamps


def draw_frame(img, land, roads):
    d = ImageDraw.Draw(img, "RGBA")
    a, b, c = MAP_X * S, MAP_Y * S, N * S
    for grow, w in ((5, 2), (11, 1)):
        d.rectangle((a - grow * S, b - grow * S, a + c + grow * S, b + c + grow * S), outline=INK, width=w * S)
    small = font(13)
    for v in range(-800, 801, 200):
        tag = f"{v:+d}" if v else "0"
        at = (v + HALF) * S
        d.line((a + at, b - 11 * S, a + at, b - 5 * S), fill=INK, width=S)
        d.text((a + at, b - 13 * S), tag, font=small, fill=INK, anchor="mb")
        d.line((a - 11 * S, b + at, a - 5 * S, b + at), fill=INK, width=S)
        side = Image.new("L", (60 * S, 20 * S))
        ImageDraw.Draw(side).text((30 * S, 10 * S), tag, font=small, fill=255, anchor="mm")
        side = side.rotate(90, expand=True)
        img.paste(INK, (a - 32 * S, int(b + at - 30 * S)), side)

    # Title.
    d.text((a, 72 * S), "The Cozy Moonlit Basin", font=font(66, "b"), fill=INK, anchor="lm")
    d.text((a + 4 * S, 122 * S), "Being a true chart of sixteen lands and six ways out, for wizards who mean to be home by lantern-light",
           font=font(23, "i"), fill=SEPIA, anchor="lm")

    # Compass.
    cx, cy = 1850 * S, 88 * S
    for k in range(8):
        r = (54 if k % 2 == 0 else 32) * S
        t = math.radians(45 * k)
        tip = cx + r * math.sin(t), cy - r * math.cos(t)
        for side_, ink in ((-1, INK), (1, (196, 140, 72))):
            u = t + side_ * math.radians(22.5)
            d.polygon([(cx, cy), tip, (cx + 13 * S * math.sin(u), cy - 13 * S * math.cos(u))], fill=ink, outline=INK)
    d.ellipse((cx - 5 * S, cy - 5 * S, cx + 5 * S, cy + 5 * S), fill=CREAM, outline=INK, width=S)
    for text, dx, dy in (("N", 0, -66), ("S", 0, 66), ("W", -66, 0), ("E", 66, 0)):
        d.text((cx + dx * S, cy + dy * S), text, font=font(18, "b"), fill=INK, anchor="mm")

    # Legend.
    x, y = 1698, 180
    def head(text):
        nonlocal y
        d.text((x * S, y * S), text, font=font(23, "b"), fill=INK, anchor="lm")
        d.line((x * S, (y + 16) * S, 2006 * S, (y + 16) * S), fill=SEPIA, width=S)
        y += 38
    def row(text, gap=31, size=18):
        nonlocal y
        d.text(((x + 40) * S, y * S), text, font=font(size), fill=INK, anchor="lm")
        y += gap
    head("The sixteen lands")
    for r in REGIONS:
        medal(d, (x + 13) * S, y * S, r[1], r[7], 12)
        row(r[2])
    y += 14
    head("Threat tier & risk ring")
    for tier, text in ((1, "1  Hearthlight: kindly"), (2, "2  Duskwood: wary"), (3, "3  Farnight: deadly")):
        d.ellipse(((x + 3) * S, (y - 10) * S, (x + 23) * S, (y + 10) * S), fill=NIGHT, outline=TIER_INK[tier], width=4 * S)
        row(text)
    for tier, text in ((2, "Edge of ring 1 and 2"), (3, "Edge of ring 2 and 3")):
        d.rectangle(((x - 2) * S, (y - 6) * S, (x + 30) * S, (y + 6) * S), fill=NIGHT)
        for k in range(3):
            d.line(((x + 2 + k * 10) * S, y * S, (x + 8 + k * 10) * S, y * S), fill=TIER_INK[tier], width=3 * S)
        row(text)
    y += 14
    head("Ways out")
    for w in WAYSTONES:
        gateway(d, (x + 13) * S, y * S, .72)
        row(f"{w[1]}  {w[2].replace(' Waystone', '')}")
    y += 14
    head("Roads & waters")
    def swatch(ink, on=0, off=0, width=4):
        d.rectangle(((x - 2) * S, (y - 7) * S, (x + 30) * S, (y + 7) * S), fill=(46, 36, 78))
        at = 0
        while at < 28:
            to = min(28, at + on) if on else 28
            d.line(((x + at) * S, y * S, (x + to) * S, y * S), fill=ink, width=int(width * S))
            at = to + off
    swatch((226, 170, 96), width=5); row("Lantern road")
    swatch((232, 204, 164), 9, 5, 3); row("Footpath")
    swatch((255, 150, 236), 3, 6, 3); row("Hidden trail")
    swatch((120, 244, 224), 7, 7, 2); row("Underway (below ground)")
    swatch((58, 150, 190), width=9); row("River & lake")
    swatch((226, 140, 96), 5, 5, 3); row("Dry riverbed")
    bridge(d, (x + 13) * S, y * S, 0); row("Bridge or causeway")
    swatch((206, 178, 214), width=1.5); row("Contours: 10 m, bold 50 m")
    y += 14
    head("Height above the court")
    for k in range(300):
        v = -24 + 264 * k / 299
        ink = tuple(int(np.interp(v, HEIGHTS, [s[c] for s in SHADES])) for c in range(3))
        d.line(((x + k) * S, (y - 10) * S, (x + k) * S, (y + 10) * S), fill=ink, width=2 * S)
    d.rectangle((x * S, (y - 10) * S, (x + 300) * S, (y + 10) * S), outline=INK, width=S)
    for v in (-24, 0, 45, 80, 120, 160, 240):
        d.text(((x + 300 * (v + 24) / 264) * S, (y + 22) * S), str(v), font=font(14), fill=INK, anchor="mm")

    y += 62
    head("Beacons, by height of top")
    for _, name, at, tall in LANDMARKS:
        d.text((x * S, y * S), name, font=font(18), fill=INK, anchor="lm")
        d.text((2006 * S, y * S), f"{float(read(land, *at)) + tall:.0f} m", font=font(18), fill=INK, anchor="rm")
        y += 29

    # The scale bar is exactly as long as the map.
    top = (MAP_Y + N + 30) * S
    for k in range(8):
        d.rectangle((a + k * 200 * S, top, a + (k + 1) * 200 * S, top + 12 * S), fill=INK if k % 2 == 0 else CREAM, outline=INK, width=S)
    for v in range(0, 1601, 200):
        d.text((a + v * S, top + 26 * S), f"{v:,} m" if v in (0, 1600) else f"{v:,}", font=font(17, "b"), fill=INK, anchor="mm")
    best, _ = shortest(roads, "sanctuary")
    pace = paced_speed()
    y0 = top + 66 * S
    d.text((a, y0), "Scale 1,600 m  \u00b7  one pixel to the metre", font=font(23, "b"), fill=INK, anchor="lm")
    lines = [f"Edge to edge, as the owl flies: {clock(1600 / WALK)} at a walk, {clock(1600 / pace)} sprinting and catching breath",
             f"Sanctuary by road to:  Fen {clock(best['emerald_fen'] / WALK)}  \u00b7  Harbor {clock(best['lantern_harbor'] / WALK)}  \u00b7  "
             f"Windmills {clock(best['windmill_terrace'] / WALK)}  \u00b7  Observatory {clock(best['observatory_ridge'] / WALK)}  \u00b7  "
             f"Badlands {clock(best['floppy_badlands'] / WALK)}  \u00b7  Rift {clock(best['sector_zero_rift'] / WALK)}  (minutes, walking)"]
    for k, text in enumerate(lines):
        d.text((a, y0 + (32 + 29 * k) * S), text, font=font(20), fill=INK, anchor="lm")
    d.text((a + c, y0), "x east, z south, metres from the middle", font=font(18, "i"), fill=SEPIA, anchor="rm")


def main():
    land, water, roads = build_land()
    bridges = find_bridges(roads)
    bad = check(roads, bridges, water)
    for line in bad:
        print("FAIL", line)
    if "--report" in sys.argv:
        report(land, water, roads, bridges)
    else:
        img = parchment()
        draw_map(img, land, water, roads, bridges)
        draw_frame(img, land, roads)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        img.resize((SIZE, SIZE), Image.LANCZOS).save(OUT, optimize=True)
        print(f"wrote {OUT}")
    print(f"{len(bad)} layout checks failed" if bad else "all layout checks passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
