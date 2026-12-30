class_name WorldV8Layout
extends RefCounted
## The shape of the full-size cozy world: 1,600 m by 1,600 m, laid out as in
## docs/phase8_bright_sands_scale/01_COZY_BASIN_1600M_CARTOGRAPHY.md. Its sixteen lands, six
## waystones, rivers, lakes, ridges and roads are the tables of tools/render_1600m_map.py;
## change them there and here together. Pure numbers, no nodes. The streamer draws from the
## same grid the wizard walks on, so what you see and what you stand on agree.
##
## +X is east, +Z is south, height 0 lies near the sanctuary's court.
## Everything is worked out once, on the first question asked, across all processor cores.
## Same seed, same world. Scripts run without the editor should preload this file, for the
## class name is only known once the editor has seen it.

const SEED := 1442
const HALF := 800.0
const SPAN := 1600.0
const CHUNK_SIZE := 64.0
const CHUNKS := 25
## Ground is stored on this grid and read back over the very triangles that are drawn.
const CELL := 2.0
const SIDE := 801
const CHUNK_CELLS := 32
## Slow things (elevation, ground colour) are kept on this one. The distant land uses it too.
const COARSE := 8.0
const COARSE_SIDE := 201

## water_height_at() where there is no water.
const NO_WATER := -1000.0
## Deeper than this the wizard will not wade.
const WADE := 0.35
## Rise over run of 42 degrees.
const MAX_SLOPE := 0.9
## The wizard stays this far inside the world's edge.
const EDGE_KEEP := 12.0

## Sixteen lands. `center` is the hub, where its roads meet and its set piece stands; `height`
## the hub's, `flat` how far round it the ground is level. `heart` and `radius` are the land
## itself. `ring` is its risk: 1 Hearthlight, 2 Duskwood, 3 Farnight. `roll` is the height of
## its hills, `ridge` that of the walls between its pockets, `ground` how much of it is
## woodland floor, mud and bare rock, `trees` how thick it grows.
const BIOMES: Array[Dictionary] = [
	{"id": "sanctuary", "name": "Sanctuary Heart", "center": Vector2(60, 80), "height": 1.0, "flat": 26.0,
		"heart": Vector2(60, 80), "radius": 75.0, "ring": 1, "roll": 5.5, "ridge": 4.5,
		"ground": Vector3(0.25, 0.0, 0.0), "tint": Color("8f84a0"), "accent": Color("ffb040"), "trees": 0.4, "tree": "small"},
	{"id": "citadel", "name": "Oracle's Bastion", "center": Vector2(108, -106), "height": 26.0, "flat": 26.0,
		"heart": Vector2(150, -155), "radius": 130.0, "ring": 2, "roll": 6.0, "ridge": 7.0,
		"ground": Vector3(0.05, 0.0, 0.35), "tint": Color("8b80ab"), "accent": Color("b48cff"), "trees": 0.25, "tree": "med"},
	{"id": "root_hollow", "name": "Whispering Root-Hollow", "center": Vector2(-130, -90), "height": 12.0, "flat": 20.0,
		"heart": Vector2(-130, -90), "radius": 85.0, "ring": 2, "roll": 6.5, "ridge": 7.0,
		"ground": Vector3(0.85, 0.05, 0.0), "tint": Color("94769e"), "accent": Color("ee6bff"), "trees": 0.8, "tree": "med"},
	{"id": "waystone_cove", "name": "Sunken Waystone Cove", "center": Vector2(-150, 118), "height": 1.0, "flat": 20.0,
		"heart": Vector2(-150, 125), "radius": 75.0, "ring": 1, "roll": 5.0, "ridge": 6.0,
		"ground": Vector3(0.3, 0.25, 0.0), "tint": Color("7391aa"), "accent": Color("3fd0ff"), "trees": 0.35, "tree": "bog"},
	{"id": "emerald_fen", "name": "Emerald Fen", "center": Vector2(320, 120), "height": 1.5, "flat": 20.0,
		"heart": Vector2(320, 120), "radius": 115.0, "ring": 1, "roll": 4.5, "ridge": 5.0,
		"ground": Vector3(0.55, 0.4, 0.0), "tint": Color("6c9a86"), "accent": Color("52e088"), "trees": 0.55, "tree": "bog"},
	{"id": "oracle_highlands", "name": "Starlit Moor", "center": Vector2(-110, -400), "height": 52.0, "flat": 20.0,
		"heart": Vector2(-110, -400), "radius": 120.0, "ring": 2, "roll": 8.0, "ridge": 6.0,
		"ground": Vector3(0.0, 0.0, 0.1), "tint": Color("7f8cb0"), "accent": Color("78b8ff"), "trees": 0.14, "tree": "small"},
	{"id": "briar_deep", "name": "Briarwood Deep", "center": Vector2(-390, -150), "height": 25.0, "flat": 24.0,
		"heart": Vector2(-390, -150), "radius": 135.0, "ring": 2, "roll": 7.0, "ridge": 8.0,
		"ground": Vector3(0.95, 0.0, 0.0), "tint": Color("8a7a96"), "accent": Color("ff6b78"), "trees": 0.95, "tree": "med"},
	{"id": "sunken_ruins", "name": "Moonfall Ruins", "center": Vector2(-140, 350), "height": 1.0, "flat": 22.0,
		"heart": Vector2(-140, 350), "radius": 110.0, "ring": 2, "roll": 5.0, "ridge": 6.0,
		"ground": Vector3(0.25, 0.3, 0.1), "tint": Color("7a74a0"), "accent": Color("d078ff"), "trees": 0.35, "tree": "bog"},
	{"id": "windmill_terrace", "name": "Windmill Terrace", "center": Vector2(640, 40), "height": 46.0, "flat": 22.0,
		"heart": Vector2(640, 40), "radius": 120.0, "ring": 1, "roll": 7.0, "ridge": 4.0,
		"ground": Vector3(0.1, 0.0, 0.0), "tint": Color("a39a86"), "accent": Color("ffce6e"), "trees": 0.18, "tree": "small"},
	{"id": "crystal_mines", "name": "Crystal Cavern Mines", "center": Vector2(-560, -510), "height": 62.0, "flat": 22.0,
		"heart": Vector2(-560, -510), "radius": 125.0, "ring": 3, "roll": 7.5, "ridge": 9.0,
		"ground": Vector3(0.05, 0.0, 0.55), "tint": Color("8f86c4"), "accent": Color("6ee2ff"), "trees": 0.2, "tree": "small"},
	{"id": "lantern_harbor", "name": "Lantern Harbor", "center": Vector2(80, 630), "height": -8.0, "flat": 24.0,
		"heart": Vector2(80, 640), "radius": 110.0, "ring": 1, "roll": 4.5, "ridge": 5.0,
		"ground": Vector3(0.15, 0.2, 0.0), "tint": Color("9a8a90"), "accent": Color("ff9646"), "trees": 0.25, "tree": "small"},
	{"id": "observatory_ridge", "name": "Alpine Observatory Ridge", "center": Vector2(110, -670), "height": 128.0, "flat": 20.0,
		"heart": Vector2(110, -670), "radius": 110.0, "ring": 2, "roll": 7.5, "ridge": 8.0,
		"ground": Vector3(0.0, 0.0, 0.45), "tint": Color("a3a6c6"), "accent": Color("cedcff"), "trees": 0.16, "tree": "med"},
	{"id": "sunken_crypts", "name": "Sunken Crypts", "center": Vector2(-450, 560), "height": 6.0, "flat": 22.0,
		"heart": Vector2(-450, 560), "radius": 115.0, "ring": 3, "roll": 5.5, "ridge": 7.0,
		"ground": Vector3(0.25, 0.25, 0.15), "tint": Color("6f8a90"), "accent": Color("78aaaa"), "trees": 0.3, "tree": "bog"},
	{"id": "herbalist_valley", "name": "Herbalist Valley", "center": Vector2(480, 470), "height": 17.0, "flat": 22.0,
		"heart": Vector2(480, 480), "radius": 130.0, "ring": 1, "roll": 6.0, "ridge": 4.5,
		"ground": Vector3(0.4, 0.0, 0.0), "tint": Color("8aa07c"), "accent": Color("96dc5a"), "trees": 0.5, "tree": "small"},
	{"id": "floppy_badlands", "name": "Ancient Floppy Badlands", "center": Vector2(-670, 130), "height": 36.0, "flat": 22.0,
		"heart": Vector2(-670, 130), "radius": 125.0, "ring": 3, "roll": 5.5, "ridge": 7.0,
		"ground": Vector3(0.05, 0.0, 0.3), "tint": Color("b07860"), "accent": Color("e27046"), "trees": 0.08, "tree": "small"},
	{"id": "sector_zero_rift", "name": "Sector-Zero Rift", "center": Vector2(560, -520), "height": 72.0, "flat": 22.0,
		"heart": Vector2(600, -580), "radius": 140.0, "ring": 3, "roll": 6.0, "ridge": 7.0,
		"ground": Vector3(0.0, 0.1, 0.5), "tint": Color("5c8a78"), "accent": Color("68ffae"), "trees": 0.06, "tree": "bog"},
]
const RING_NAMES: Array[String] = ["", "Hearthlight", "Duskwood", "Farnight"]

## The six ways out. `biome` is the land each belongs to.
const WAYSTONES: Array[Dictionary] = [
	{"id": "w1", "label": "W1", "name": "Cove Waystone", "biome": "waystone_cove", "ring": 1, "at": Vector2(-200, 172), "height": 2.0},
	{"id": "w2", "label": "W2", "name": "Moor Waystone", "biome": "oracle_highlands", "ring": 2, "at": Vector2(-160, -462), "height": 56.0},
	{"id": "w3", "label": "W3", "name": "Breakwater Waystone", "biome": "lantern_harbor", "ring": 1, "at": Vector2(215, 662), "height": -7.0},
	{"id": "w4", "label": "W4", "name": "Threshing-Floor Waystone", "biome": "windmill_terrace", "ring": 1, "at": Vector2(715, -70), "height": 50.0},
	{"id": "w5", "label": "W5", "name": "Unwritten Ford Waystone", "biome": "floppy_badlands", "ring": 3, "at": Vector2(-625, 350), "height": 18.0},
	{"id": "w6", "label": "W6", "name": "Snowline Waystone", "biome": "sector_zero_rift", "ring": 3, "at": Vector2(340, -640), "height": 98.0},
]

## Other places where roads meet. The two mouths are where the citadel's tunnels come out;
## the ground there lies a finger below the tunnels' floor.
const JUNCTIONS: Array[Dictionary] = [
	{"id": "ridge_mouth", "at": Vector2(105, -165), "height": 32.95},
	{"id": "east_mouth", "at": Vector2(161, -97), "height": 25.95},
	{"id": "lunar_arch", "at": Vector2(-400, 240), "height": 40.0},
	{"id": "firebreak", "at": Vector2(440, -330), "height": 74.0},
]

## Six tall things to steer by. `top` is how high the crown stands above height 0, `ground` the
## level of the pad beneath, `feet` what stands on that pad: x and z from `at`, and radius.
const BEACONS: Array[Dictionary] = [
	{"id": "crown_watch", "name": "Crown Watch", "at": Vector2(272, -298), "ground": 205.0, "top": 229.0, "flat": 9.0, "feet": [Vector3(0, 0, 5)], "glow": Color("ffa030")},
	{"id": "observatory_dome", "name": "Observatory Dome", "at": Vector2(110, -694), "ground": 128.0, "top": 156.0, "flat": 9.0, "feet": [Vector3(0, 0, 7)], "glow": Color("7ceeff")},
	{"id": "sector_zero_monolith", "name": "Sector-Zero Monolith", "at": Vector2(622, -612), "ground": 53.0, "top": 143.0, "flat": 11.0, "feet": [Vector3(0, 0, 8)], "glow": Color("58f4e0")},
	{"id": "lunar_arch", "name": "Lunar Arch", "at": Vector2(-400, 224), "ground": 40.0, "top": 77.0, "flat": 19.0, "feet": [Vector3(-14, 0, 4), Vector3(14, 0, 4)], "glow": Color("9ff0ff")},
	{"id": "windmill_ridge", "name": "Windmill Ridge", "at": Vector2(640, 8), "ground": 46.0, "top": 70.0, "flat": 8.0, "feet": [Vector3(0, 0, 5)], "glow": Color("ffb040")},
	{"id": "harbor_light", "name": "Harbor Light", "at": Vector2(160, 676), "ground": -5.0, "top": 35.0, "flat": 8.0, "feet": [Vector3(0, 0, 4.5)], "glow": Color("ffc848")},
]

## Running water, from the spring down: x, z, half width and level at each bend. Between its
## ends each river sways from bank to bank.
const RIVERS: Array[Dictionary] = [
	{"id": "moonwater", "name": "Moonwater", "line": [Vector4(0, -600, 6, 108), Vector4(-20, -520, 5, 88), Vector4(8, -450, 5, 68), Vector4(0, -380, 5, 50),
		Vector4(-8, -300, 5, 34), Vector4(-14, -240, 5, 24), Vector4(-12, -185, 6, 13), Vector4(-16, -130, 6, 9),
		Vector4(-14, -60, 6, 4), Vector4(-10, -10, 8, -1.6)]},
	{"id": "south_river", "name": "South River", "line": [Vector4(-10, -10, 8, -1.6), Vector4(-20, 60, 7, -2), Vector4(-8, 120, 7, -2.4), Vector4(-30, 180, 9, -3),
		Vector4(-24, 260, 7, -4), Vector4(-10, 340, 7, -5), Vector4(-20, 430, 8, -7), Vector4(10, 520, 9, -9),
		Vector4(24, 600, 10, -11), Vector4(34, 700, 14, -12)]},
	{"id": "east_river", "name": "East River", "line": [Vector4(-10, -10, 8, -1.6), Vector4(40, 10, 7, -1.8), Vector4(100, 16, 7, -2), Vector4(165, 8, 6, -2.4),
		Vector4(222, -18, 5, -3)]},
	{"id": "fen_brook", "name": "Fen Brook", "line": [Vector4(505, 505, 3, 15), Vector4(430, 440, 3, 12), Vector4(400, 350, 3, 8), Vector4(350, 260, 3.5, 4),
		Vector4(300, 190, 4, 0.5), Vector4(288, 110, 4, -0.4), Vector4(250, 50, 4, -1.4), Vector4(196, -4, 4, -2.7)]},
	{"id": "briar_beck", "name": "Briar Beck", "line": [Vector4(-480, -400, 3, 44), Vector4(-430, -300, 3, 34), Vector4(-360, -220, 3.5, 23), Vector4(-310, -150, 4, 17),
		Vector4(-270, -60, 4, 10), Vector4(-250, 20, 4, 5), Vector4(-215, 90, 4, 0), Vector4(-140, 165, 5, -2.6),
		Vector4(-90, 168, 6, -3)]},
	{"id": "millers_race", "name": "Miller's Race", "line": [Vector4(400, -170, 2.5, 58), Vector4(470, -90, 2.5, 40), Vector4(480, 0, 3, 20), Vector4(430, 70, 3, 6),
		Vector4(350, 92, 3, 0.4), Vector4(288, 110, 3, -0.4)]},
]
## A bed whose river was deleted.
const DRY_RIVER: Array[Vector2] = [Vector2(-770, -40), Vector2(-700, 30), Vector2(-615, 100), Vector2(-600, 240), Vector2(-545, 340), Vector2(-505, 440),
	Vector2(-420, 500), Vector2(-330, 600), Vector2(-245, 735)]
## Still water: middle, half its length each way, level.
const LAKES: Array[Dictionary] = [
	{"id": "mirror_tarn", "name": "Mirror Tarn", "at": Vector2(0, -612), "size": Vector2(34, 24), "level": 108.0},
	{"id": "falls_tarn", "name": "Falls Tarn", "at": Vector2(-12, -190), "size": Vector2(22, 14), "level": 13.0},
	{"id": "cove_pool", "name": "Cove Pool", "at": Vector2(-78, 170), "size": Vector2(50, 26), "level": -3.0},
	{"id": "mothwater_pond", "name": "Mothwater Pond", "at": Vector2(508, 512), "size": Vector2(30, 20), "level": 15.0},
	{"id": "lantern_water", "name": "Lantern Water", "at": Vector2(80, 800), "size": Vector2(330, 112), "level": -12.0},
]

## Every road: from, to, kind, and the bends between. "lantern" roads are cobbled, "foot" paths
## worn earth, "secret" trails are faint and unlit.
const ROADS: Array[Array] = [
	["sanctuary", "citadel", "lantern", [Vector2(80, 48), Vector2(92, 16), Vector2(98, -30), Vector2(86, -70)]],
	["sanctuary", "waystone_cove", "lantern", [Vector2(25, 97), Vector2(-12, 114), Vector2(-70, 108), Vector2(-110, 110)]],
	["sanctuary", "emerald_fen", "lantern", [Vector2(120, 90), Vector2(180, 72), Vector2(240, 98), Vector2(282, 128)]],
	["sanctuary", "lantern_harbor", "lantern", [Vector2(88, 150), Vector2(68, 230), Vector2(100, 310), Vector2(66, 400), Vector2(92, 480), Vector2(62, 565)]],
	["sanctuary", "sunken_ruins", "foot", [Vector2(46, 140), Vector2(34, 200), Vector2(8, 270), Vector2(-14, 322), Vector2(-75, 334)]],
	["waystone_cove", "root_hollow", "lantern", [Vector2(-168, 60), Vector2(-146, 0), Vector2(-160, -45)]],
	["root_hollow", "citadel", "lantern", [Vector2(-80, -102), Vector2(-15, -92), Vector2(40, -80), Vector2(80, -98)]],
	["root_hollow", "briar_deep", "lantern", [Vector2(-190, -76), Vector2(-250, -112), Vector2(-320, -122)]],
	["waystone_cove", "w1", "foot", [Vector2(-172, 138)]],
	["w1", "sunken_ruins", "foot", [Vector2(-212, 230), Vector2(-178, 292)]],
	["root_hollow", "oracle_highlands", "foot", [Vector2(-112, -150), Vector2(-160, -210), Vector2(-126, -270), Vector2(-150, -335)]],
	["ridge_mouth", "oracle_highlands", "foot", [Vector2(82, -205), Vector2(62, -255), Vector2(15, -300), Vector2(-40, -325), Vector2(-66, -370)]],
	["oracle_highlands", "w2", "foot", [Vector2(-140, -425)]],
	["oracle_highlands", "briar_deep", "foot", [Vector2(-190, -372), Vector2(-250, -312), Vector2(-288, -240), Vector2(-345, -205)]],
	["east_mouth", "emerald_fen", "lantern", [Vector2(215, -78), Vector2(262, -32), Vector2(274, 28), Vector2(304, 78)]],
	["oracle_highlands", "observatory_ridge", "foot", [Vector2(-60, -440), Vector2(-86, -500), Vector2(-14, -534), Vector2(62, -520), Vector2(40, -566), Vector2(104, -590), Vector2(64, -640)]],
	["oracle_highlands", "crystal_mines", "foot", [Vector2(-200, -432), Vector2(-290, -398), Vector2(-370, -452), Vector2(-470, -462)]],
	["briar_deep", "crystal_mines", "foot", [Vector2(-450, -220), Vector2(-530, -305), Vector2(-545, -400)]],
	["briar_deep", "floppy_badlands", "foot", [Vector2(-470, -118), Vector2(-560, -62), Vector2(-606, 30)]],
	["briar_deep", "lunar_arch", "foot", [Vector2(-432, -60), Vector2(-416, 60), Vector2(-376, 150)]],
	["lunar_arch", "sunken_ruins", "foot", [Vector2(-335, 284), Vector2(-262, 308), Vector2(-200, 326)]],
	["lunar_arch", "floppy_badlands", "foot", [Vector2(-470, 208), Vector2(-560, 192)]],
	["floppy_badlands", "w5", "foot", [Vector2(-698, 220), Vector2(-660, 296)]],
	["w5", "sunken_crypts", "foot", [Vector2(-592, 432), Vector2(-528, 512)]],
	["sunken_ruins", "sunken_crypts", "foot", [Vector2(-186, 424), Vector2(-280, 468), Vector2(-360, 540)]],
	["sunken_ruins", "lantern_harbor", "foot", [Vector2(-112, 430), Vector2(-62, 500), Vector2(0, 572), Vector2(44, 604)]],
	["sunken_crypts", "lantern_harbor", "foot", [Vector2(-380, 622), Vector2(-290, 648), Vector2(-200, 664), Vector2(-100, 654), Vector2(-20, 622), Vector2(40, 616)]],
	["lantern_harbor", "w3", "lantern", [Vector2(135, 648)]],
	["lantern_harbor", "herbalist_valley", "lantern", [Vector2(150, 602), Vector2(230, 588), Vector2(310, 545), Vector2(395, 515)]],
	["emerald_fen", "herbalist_valley", "foot", [Vector2(370, 184), Vector2(412, 260), Vector2(456, 340), Vector2(470, 410)]],
	["herbalist_valley", "windmill_terrace", "lantern", [Vector2(560, 440), Vector2(602, 350), Vector2(568, 260), Vector2(622, 150)]],
	["emerald_fen", "windmill_terrace", "lantern", [Vector2(390, 116), Vector2(450, 72), Vector2(520, 92), Vector2(582, 52)]],
	["windmill_terrace", "w4", "foot", [Vector2(692, -8)]],
	["east_mouth", "firebreak", "foot", [Vector2(250, -98), Vector2(340, -132), Vector2(402, -210), Vector2(392, -272)]],
	["w4", "firebreak", "foot", [Vector2(704, -160), Vector2(620, -232), Vector2(530, -292)]],
	["firebreak", "sector_zero_rift", "foot", [Vector2(496, -396), Vector2(512, -462)]],
	["firebreak", "w6", "foot", [Vector2(424, -440), Vector2(366, -545)]],
	["observatory_ridge", "w6", "foot", [Vector2(190, -686), Vector2(270, -656)]],
	["w6", "sector_zero_rift", "foot", [Vector2(420, -652), Vector2(500, -596)]],
	["crystal_mines", "observatory_ridge", "secret", [Vector2(-450, -598), Vector2(-330, -640), Vector2(-200, -622), Vector2(-90, -652), Vector2(20, -664)]],
	["floppy_badlands", "crystal_mines", "secret", [Vector2(-722, 10), Vector2(-700, -150), Vector2(-662, -300), Vector2(-620, -420)]],
]
## Where a road crosses a river: "river from to" -> the crossing's name.
const CROSSINGS := {
	"east_river sanctuary citadel": "Moonlit Bridge",
	"south_river sanctuary waystone_cove": "West Causeway",
	"fen_brook sanctuary emerald_fen": "Fen Footbridge",
	"south_river sanctuary sunken_ruins": "Ruin Causeway",
	"moonwater root_hollow citadel": "Cascade Crossing",
	"briar_beck root_hollow briar_deep": "Toll-Root Bridge",
	"briar_beck waystone_cove w1": "Hidden Boards",
	"moonwater ridge_mouth oracle_highlands": "Postern Span",
	"briar_beck oracle_highlands briar_deep": "Thornwater Log",
	"moonwater oracle_highlands observatory_ridge": "Starfall Bridge",
	"millers_race east_mouth emerald_fen": "Sluice Boards",
	"south_river sunken_ruins lantern_harbor": "Ferryman's Bridge",
	"south_river sunken_crypts lantern_harbor": "Eel-Weir Boards",
	"fen_brook lantern_harbor herbalist_valley": "Springhead Stones",
}

## Edges of the first two rings: compass bearing from the sanctuary, metres. Past both lies the third.
const RING_1: Array[Vector2] = [Vector2(0, 118), Vector2(21, 112), Vector2(42, 140), Vector2(56, 300), Vector2(70, 700), Vector2(86, 760), Vector2(110, 850),
	Vector2(134, 850), Vector2(160, 760), Vector2(178, 740), Vector2(190, 600), Vector2(198, 260), Vector2(216, 205), Vector2(235, 225),
	Vector2(248, 300), Vector2(270, 305), Vector2(286, 200), Vector2(312, 150), Vector2(340, 120)]
const RING_2: Array[Vector2] = [Vector2(0, 890), Vector2(10, 890), Vector2(16, 800), Vector2(24, 640), Vector2(39, 610), Vector2(52, 640), Vector2(64, 830),
	Vector2(90, 960), Vector2(134, 1100), Vector2(178, 960), Vector2(192, 800), Vector2(206, 600), Vector2(226, 540), Vector2(245, 560),
	Vector2(266, 570), Vector2(282, 660), Vector2(297, 690), Vector2(313, 680), Vector2(330, 700), Vector2(346, 800), Vector2(353, 890)]

## Heights that hold the land up between the hubs: x, height, z.
const LAND: Array[Vector3] = [Vector3(-300, 96, -620), Vector3(-760, 120, -760), Vector3(-300, 130, -760), Vector3(330, 135, -760), Vector3(760, 120, -760), Vector3(-720, 58, -300),
	Vector3(-250, 16, -60), Vector3(-400, 26, 60), Vector3(-540, 26, 260), Vector3(-740, 30, 480), Vector3(-660, 26, 700), Vector3(-260, -4, 640),
	Vector3(-260, -8, 760), Vector3(300, 6, 620), Vector3(420, 8, 740), Vector3(700, 34, 680), Vector3(720, 40, 420), Vector3(620, 32, 260),
	Vector3(760, 48, 160), Vector3(760, 66, -300), Vector3(560, 58, -160), Vector3(400, 34, -80), Vector3(200, 14, 280), Vector3(160, 8, 480),
	Vector3(40, 0, 260), Vector3(40, -1, 420), Vector3(250, 84, -420), Vector3(60, 74, -430), Vector3(420, 14, 10), Vector3(300, 14, 330)]
## Ridges and mountains: their line, rise and half width.
const RIDGES: Array[Array] = [
	[[Vector2(185, -200), Vector2(240, -250), Vector2(272, -284)], 118.0, 92.0],
	[[Vector2(312, -420), Vector2(250, -530), Vector2(195, -610)], 40.0, 66.0],
	[[Vector2(-800, -770), Vector2(-300, -780), Vector2(0, -790), Vector2(350, -780), Vector2(800, -760)], 70.0, 90.0],
	[[Vector2(-790, -700), Vector2(-780, -200), Vector2(-795, 300)], 44.0, 70.0],
	[[Vector2(-790, 420), Vector2(-720, 650), Vector2(-560, 780)], 34.0, 80.0],
	[[Vector2(790, -640), Vector2(785, 0), Vector2(790, 400)], 26.0, 55.0],
	[[Vector2(780, 560), Vector2(640, 740), Vector2(460, 790)], 30.0, 80.0],
	[[Vector2(-335, -335), Vector2(-240, -255), Vector2(-212, -165)], 24.0, 45.0],
	[[Vector2(-330, -60), Vector2(-312, 60), Vector2(-286, 190)], 22.0, 45.0],
	[[Vector2(130, 215), Vector2(185, 330), Vector2(165, 445), Vector2(215, 530)], 30.0, 60.0],
	[[Vector2(400, -30), Vector2(520, 170), Vector2(500, 280)], 18.0, 45.0],
	[[Vector2(-300, 400), Vector2(-250, 540)], 20.0, 45.0],
	[[Vector2(-555, -20), Vector2(-520, 120), Vector2(-500, 280)], 22.0, 45.0],
	[[Vector2(-440, -560), Vector2(-400, -640)], 40.0, 60.0],
	[[Vector2(-660, -590), Vector2(-600, -640)], 46.0, 70.0],
	[[Vector2(480, -640), Vector2(560, -700), Vector2(690, -690)], 34.0, 60.0],
]
const RIFT: Array[Vector2] = [Vector2(520, -650), Vector2(566, -606), Vector2(606, -596), Vector2(640, -556), Vector2(650, -500), Vector2(700, -450)]
const RIFT_FLOOR := -24.0
## Land cut in steps: which, how high a step, how much of it is level.
const TERRACES: Array[Array] = [["floppy_badlands", 9.0, 0.71], ["windmill_terrace", 6.0, 0.55]]

const RIVER_REACH := 80.0
const RIVER_STEP := 8.0
## Dry bank above the water's level.
const BANK := 0.35
## A footpath crosses water over laid stones this far under the surface.
const FORD := 0.1
## Water keeps this far from level ground.
const PAD_DRY := 4.0
## Rivers bend this far round a hub's level ground, so that a road has room to come down to them.
const BROOK_ROOM := 10.0

## The citadel's gate stands at its hub, on the mountain's flank, and looks south-west. Behind
## it everything is counted as in cozy_castle.gd: +z out of the gate, metres from there.
const CITADEL_AT := Vector2(108, -106)
const CITADEL_YAW := -PI * 0.25
const CITADEL_WALLS := Rect2(-42.0, -70.0, 84.0, 61.0)
## The rock to each side of the gate reaches further out: x from and to, and z.
const CITADEL_CRAGS := Vector3(24.0, 37.0, 1.5)
## The ground under the floors, so that it never shows through them.
const CITADEL_SINK := 1.0
## Level ground before the gate, this far out and this wide.
const FORECOURT := Vector2(18.0, 18.0)

const WAYSTONE_RADIUS := 12.0
const JUNCTION_RADIUS := 8.0
const PAD_REACH := 44.0

const PATH_HALF := 1.9
## Level ground beside a road, for its lantern posts.
const SHOULDER := 1.4
const PATH_REACH := 30.0
const PATH_STEP := 4.0
## The grade roads are cut and filled to, where their ends allow it.
const PATH_GRADE := 0.3
## The steepest way down to a ford.
const BANK_GRADE := 0.45
const LANTERN_EVERY := 26.0

## What a roadside pocket needs: level enough, and dry this far round.
const POCKET_SLOPE := 0.45
const POCKET_ROOM := 4.0

const BUCKET := 32.0
const BUCKETS := 50

static var _ready := false
static var _guard := Mutex.new()
static var _heights := PackedFloat32Array()
static var _water := PackedFloat32Array()
static var _worn := PackedFloat32Array()
## What owns each point of the grid: a stretch of river, a lake as -2, -3 and on, or -1.
static var _nearest_water := PackedInt32Array()
## Coarse grids: elevation, roll, ridge, rockiness, the land's index, then woodland, mud, stone and tint.
static var _elev := PackedFloat32Array()
static var _roll := PackedFloat32Array()
static var _ridge := PackedFloat32Array()
static var _rock := PackedFloat32Array()
static var _land := PackedByteArray()
static var _ground := PackedVector3Array()
static var _tint := PackedColorArray()
static var _noise: Array[FastNoiseLite] = []
## x, z, half width and level at both ends of each stretch of river, how far downstream it
## begins, and whose it is.
static var _river_a := PackedVector4Array()
static var _river_b := PackedVector4Array()
static var _river_run := PackedFloat32Array()
static var _river_of := PackedInt32Array()
## x, height, z.
static var _path_a := PackedVector3Array()
static var _path_b := PackedVector3Array()
## How much each stretch of path shows.
static var _path_worn := PackedFloat32Array()
static var _dry := PackedVector2Array()
static var _river_bucket: Array[PackedInt32Array] = []
static var _path_bucket: Array[PackedInt32Array] = []
## x, z, radius, height. Hubs come first, then waystones, junctions and beacons.
static var _pads := PackedVector4Array()
static var _ridge_lines: Array[PackedVector2Array] = []
static var _marks := PackedVector3Array()
static var _paths: Array[Dictionary] = []
static var _crossings: Array[Dictionary] = []
static var _lanterns: Array[Array] = []
static var _lantern_lands: Array[PackedStringArray] = []
## Per chunk, what beacons stand on: x, z, radius.
static var _feet: Array[PackedVector3Array] = []
static var _bake_ms := 0.0

# A worker's own

## An instance of this script shapes ground before any road is laid. Each worker makes one and
## keeps its own hold on the arrays: cores that keep reaching for the same ones wait on each other.
# What the last shape() found: metres to the nearest water (negative in it), its level,
# its half width, and who owns it. `still` is 1 on a pad and fades out just past its edge.
var still := 0.0
var past := INF
var level := 0.0
var half := 1.0
var owner := -1

var elev := _elev
var rolls := _roll
var ridges := _ridge
var rocks := _rock
var hills := _noise[0]
var hummocks := _noise[1]
var ridge_line := _noise[2]
var ridge_gate := _noise[3]
var crags := _noise[4]
var river_a := _river_a
var river_b := _river_b
var pads := _pads
var dry := _dry
var rift := PackedVector2Array(RIFT)
var stepped: Array[Array] = []
var held := -1
var near_rivers := PackedInt32Array()
var near_pads := PackedVector4Array()


# Questions

## Height of the ground.
static func height_at(x: float, z: float) -> float:
	if not _ready:
		ensure_baked()
	var gx := clampf((x + HALF) / CELL, 0.0, SIDE - 1.001)
	var gz := clampf((z + HALF) / CELL, 0.0, SIDE - 1.001)
	var i := int(gx)
	var j := int(gz)
	var u := gx - i
	var v := gz - j
	var k := j * SIDE + i
	var a := _heights[k]
	var d := _heights[k + SIDE + 1]
	# Every square is cut from its north-west to its south-east corner.
	if u >= v:
		var b := _heights[k + 1]
		return a + (b - a) * u + (d - b) * v
	var c := _heights[k + SIDE]
	return a + (d - c) * u + (c - a) * v


## Rise over run of the ground.
static func slope_at(x: float, z: float) -> float:
	return Vector2(height_at(x + CELL, z) - height_at(x - CELL, z),
		height_at(x, z + CELL) - height_at(x, z - CELL)).length() / (2.0 * CELL)


## Level of the water over this spot, or NO_WATER where the ground is dry.
static func water_height_at(x: float, z: float) -> float:
	if not _ready:
		ensure_baked()
	var i := clampi(roundi((x + HALF) / CELL), 0, SIDE - 1)
	var j := clampi(roundi((z + HALF) / CELL), 0, SIDE - 1)
	var level := _water[j * SIDE + i]
	return level if level > height_at(x, z) else NO_WATER


## Can feet be here? Trees and posts are not its business; the citadel's walls and the
## beacons are. Inside those walls cozy_castle.gd has the say.
static func is_walkable(x: float, z: float) -> bool:
	if maxf(absf(x), absf(z)) > HALF - EDGE_KEEP:
		return false
	if in_citadel(x, z) or in_beacon(x, z):
		return false
	if water_height_at(x, z) - height_at(x, z) > WADE:
		return false
	return slope_at(x, z) <= MAX_SLOPE


## The land this spot belongs to, one of BIOMES.
static func biome_at(x: float, z: float) -> Dictionary:
	return BIOMES[biome_index_at(x, z)]


static func biome_index_at(x: float, z: float) -> int:
	if not _ready:
		ensure_baked()
	# Away from borders the coarse grid already knows.
	var i := clampi(int((x + HALF) / COARSE), 0, COARSE_SIDE - 2)
	var j := clampi(int((z + HALF) / COARSE), 0, COARSE_SIDE - 2)
	var k := j * COARSE_SIDE + i
	var here := _land[k]
	if _land[k + 1] == here and _land[k + COARSE_SIDE] == here and _land[k + COARSE_SIDE + 1] == here:
		return here
	return _nearest_land(_warped(x, z), 1)


## Empty for an id nobody knows.
static func get_biome(id: String) -> Dictionary:
	for biome in BIOMES:
		if biome.id == id:
			return biome
	return {}


## 1 Hearthlight, 2 Duskwood, 3 Farnight.
static func risk_ring_at(x: float, z: float) -> int:
	var from: Vector2 = BIOMES[0].heart
	var bearing := fposmod(rad_to_deg(atan2(x - from.x, from.y - z)), 360.0)
	var away := from.distance_to(Vector2(x, z))
	if away <= _ring_edge(RING_1, bearing):
		return 1
	return 2 if away <= _ring_edge(RING_2, bearing) else 3


## The Farnight land that keeps the lamps of this spot, or "" where lamps always burn.
static func farnight_land_at(x: float, z: float) -> String:
	return BIOMES[_nearest_land(Vector2(x, z), 3)].id if risk_ring_at(x, z) == 3 else ""


## The sixteen hubs: {"id", "name", "center", "position", "flat", "ring"}.
static func get_hubs() -> Array[Dictionary]:
	var hubs: Array[Dictionary] = []
	for biome in BIOMES:
		var at: Vector2 = biome.center
		hubs.append({"id": biome.id, "name": biome.name, "center": at, "position": Vector3(at.x, height_at(at.x, at.y), at.y),
			"flat": biome.flat, "ring": biome.ring})
	return hubs


## The six ways out: {"id", "label", "name", "biome", "at", "position", "ring"}.
static func get_waystones() -> Array[Dictionary]:
	var stones: Array[Dictionary] = []
	for k in WAYSTONES.size():
		var stone := WAYSTONES[k]
		stones.append({"id": stone.id, "label": stone.label, "name": stone.name, "biome": stone.biome, "at": stone.at,
			"position": waystone_position(k), "ring": stone.ring})
	return stones


## Where roads cross rivers: {"name", "river", "from", "to", "at", "yaw", "level", "width"}. A
## bridge turned by `yaw` runs along its own z. Under it the road is a shallow ford.
static func get_crossings() -> Array[Dictionary]:
	ensure_baked()
	return _crossings


## The lie of the land without its hills.
static func elevation_at(x: float, z: float) -> float:
	if not _ready:
		ensure_baked()
	return _coarse(_elev, x, z)


## 1 on a footpath, falling to 0 beside it.
static func path_weight_at(x: float, z: float) -> float:
	if not _ready:
		ensure_baked()
	var i := clampi(roundi((x + HALF) / CELL), 0, SIDE - 1)
	var j := clampi(roundi((z + HALF) / CELL), 0, SIDE - 1)
	return _worn[j * SIDE + i]


## The citadel's own ground: its rock and rooms, all but the way to the gate.
static func in_citadel(x: float, z: float, margin := 0.0) -> bool:
	var at := citadel_local(x, z)
	if CITADEL_WALLS.grow(margin).has_point(at):
		return true
	return absf(absf(at.x) - (CITADEL_CRAGS.x + CITADEL_CRAGS.y) * 0.5) < (CITADEL_CRAGS.y - CITADEL_CRAGS.x) * 0.5 + margin \
		and at.y > CITADEL_WALLS.position.y and at.y < CITADEL_CRAGS.z + margin


## A spot in the citadel's own frame: x to the right of the gate as it looks out, y before it.
static func citadel_local(x: float, z: float) -> Vector2:
	return (Vector2(x, z) - CITADEL_AT).rotated(CITADEL_YAW)


## Does a horizon beacon stand here?
static func in_beacon(x: float, z: float, margin := 0.0) -> bool:
	if not _ready:
		ensure_baked()
	var chunk := chunk_of(x, z)
	for foot in _feet[chunk.y * CHUNKS + chunk.x]:
		if Vector2(x - foot.x, z - foot.y).length() < foot.z + margin:
			return true
	return false


## On the level ground kept round a hub, a waystone, a junction or a beacon?
static func in_clearing(x: float, z: float, margin := 0.0) -> bool:
	ensure_baked()
	for pad in _pads:
		if Vector2(x - pad.x, z - pad.y).length() < pad.z + margin:
			return true
	return in_citadel(x, z, margin)


## Dry, level and free enough for a lantern, a bench and a fern?
static func is_pocket_ground(at: Vector2) -> bool:
	if not is_walkable(at.x, at.y) or slope_at(at.x, at.y) > POCKET_SLOPE or path_weight_at(at.x, at.y) > 0.0:
		return false
	if water_height_at(at.x, at.y) > NO_WATER:
		return false
	for k in 8:
		var p := at + Vector2.from_angle(TAU * k / 8.0) * POCKET_ROOM
		if water_height_at(p.x, p.y) > NO_WATER or not is_walkable(p.x, p.y):
			return false
	return true


## The good ground nearest to `origin`, at most `max_slide` metres off and never on a hub's own
## pad. Good ground stays where it is. Out on open water or a great cliff there may be none:
## then `origin` comes back as it was, and is_pocket_ground() still says no.
static func find_dry_pocket_pos(origin: Vector2, max_slide := 24.0) -> Vector2:
	if is_pocket_ground(origin):
		return origin
	var away := 2.0
	while away <= max_slide:
		var turns := maxi(roundi(TAU * away / 3.0), 8)
		for k in turns:
			var at := origin + Vector2.from_angle(TAU * k / turns) * away
			if is_pocket_ground(at) and not in_clearing(at.x, at.y, POCKET_ROOM):
				return at
		away += 2.0
	return origin


## Every footpath: {"from", "to", "kind", "line": PackedVector2Array}.
static func paths() -> Array[Dictionary]:
	ensure_baked()
	return _paths


static func waystone_position(index: int) -> Vector3:
	var at: Vector2 = WAYSTONES[index].at
	return Vector3(at.x, height_at(at.x, at.y), at.y)


static func chunk_of(x: float, z: float) -> Vector2i:
	return Vector2i(clampi(floori((x + HALF) / CHUNK_SIZE), 0, CHUNKS - 1), clampi(floori((z + HALF) / CHUNK_SIZE), 0, CHUNKS - 1))


## North-west corner of a chunk.
static func chunk_origin(chunk: Vector2i) -> Vector2:
	return Vector2(chunk) * CHUNK_SIZE - Vector2(HALF, HALF)


## Lantern posts of one chunk: Vector4(x, height, z, yaw).
static func lanterns_in(chunk: Vector2i) -> Array:
	ensure_baked()
	return _lanterns[chunk.y * CHUNKS + chunk.x]


## For each of those posts, the Farnight land it belongs to, or "" if it always burns.
static func lantern_lands_in(chunk: Vector2i) -> PackedStringArray:
	ensure_baked()
	return _lantern_lands[chunk.y * CHUNKS + chunk.x]


## Is there a roadside lantern within `radius`? A pocket beside one needs no lamp of its own.
static func has_lantern_near(x: float, z: float, radius := 12.0) -> bool:
	ensure_baked()
	var low := chunk_of(x - radius, z - radius)
	var high := chunk_of(x + radius, z + radius)
	for j in range(low.y, high.y + 1):
		for i in range(low.x, high.x + 1):
			for post: Vector4 in _lanterns[j * CHUNKS + i]:
				if Vector2(post.x - x, post.z - z).length() < radius:
					return true
	return false


## The stored grid, SIDE by SIDE, west to east and then north to south.
static func heights() -> PackedFloat32Array:
	ensure_baked()
	return _heights


## Water level at every point of the grid, reaching a little under the banks.
static func water_levels() -> PackedFloat32Array:
	ensure_baked()
	return _water


static func path_weights() -> PackedFloat32Array:
	ensure_baked()
	return _worn


## Woodland floor, mud and bare rock on the coarse grid.
static func ground_mix() -> PackedVector3Array:
	ensure_baked()
	return _ground


static func ground_tint() -> PackedColorArray:
	ensure_baked()
	return _tint


## Metres past the bank (negative in the water), metres downstream, and the flow's x and z.
## Lakes barely move. Far from any water the first is INF.
static func river_course(x: float, z: float) -> Vector4:
	ensure_baked()
	var i := clampi(roundi((x + HALF) / CELL), 0, SIDE - 1)
	var j := clampi(roundi((z + HALF) / CELL), 0, SIDE - 1)
	var s := _nearest_water[j * SIDE + i]
	if s == -1:
		return Vector4(INF, 0.0, 0.0, 1.0)
	if s < -1:
		var size: Vector2 = LAKES[-2 - s].size
		var off: Vector2 = (Vector2(x, z) - LAKES[-2 - s].at) / size
		return Vector4((off.length() - 1.0) * minf(size.x, size.y), z, 0.0, 0.15)
	var a := _river_a[s]
	var b := _river_b[s]
	var from := Vector2(a.x, a.y)
	var run := Vector2(b.x - a.x, b.y - a.y)
	var t := clampf((Vector2(x, z) - from).dot(run) / run.length_squared(), 0.0, 1.0)
	var flow := run.normalized()
	return Vector4(Vector2(x, z).distance_to(from + run * t) - lerpf(a.z, b.z, t), _river_run[s] + run.length() * t, flow.x, flow.y)


static func bake_ms() -> float:
	ensure_baked()
	return _bake_ms


# Baking

func _init() -> void:
	for row in TERRACES:
		var biome := get_biome(row[0])
		stepped.append([biome.heart, biome.radius, row[1], row[2]])


## Height of the bare ground, water carved in.
func shape(x: float, z: float) -> float:
	var at := Vector2(x, z)
	var gx := clampf((x + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var gz := clampf((z + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var k := int(gz) * COARSE_SIDE + int(gx)
	var m := k + COARSE_SIDE
	var u := gx - int(gx)
	var v := gz - int(gz)
	var rock := lerpf(lerpf(rocks[k], rocks[k + 1], u), lerpf(rocks[m], rocks[m + 1], u), v)
	var h := lerpf(lerpf(elev[k], elev[k + 1], u), lerpf(elev[m], elev[m + 1], u), v)
	h += hills.get_noise_2d(x, z) * lerpf(lerpf(rolls[k], rolls[k + 1], u), lerpf(rolls[m], rolls[m + 1], u), v)
	h += hummocks.get_noise_2d(x, z) * 1.5
	# Walls along the noise's zero line, with gaps where the second noise says so.
	var crest := smoothstep(0.80, 0.93, 1.0 - absf(ridge_line.get_noise_2d(x, z))) \
		* smoothstep(-0.12, 0.16, ridge_gate.get_noise_2d(x + 900.0, z))
	h += crest * lerpf(lerpf(ridges[k], ridges[k + 1], u), lerpf(ridges[m], ridges[m + 1], u), v) * (1.0 - rock)
	if rock > 0.0:
		# Bare mountain: crags, then ledges with cliffs between them.
		h += rock * crags.get_noise_2d(x, z) * 9.0
		var step := h / 13.0
		var ledge := (floorf(step) + smoothstep(0.45, 0.95, step - floorf(step))) * 13.0
		h = lerpf(h, ledge, rock * 0.75)
	for row in stepped:
		var out: float = (at.distance_to(row[0]) + 14.0 * hills.get_noise_2d(x + 300.0, z)) / row[1]
		if out < 1.35:
			var tall: float = row[2]
			var step := h / tall
			var slab := (floorf(step) + smoothstep(row[3], 1.0, step - floorf(step))) * tall
			h = lerpf(slab, h, smoothstep(0.8, 1.35, out))
	if x < -230.0 and z > -60.0:
		var bed := _to_line(at, dry)
		h -= 5.0 * exp(-bed * bed / 121.0)
	if x > 480.0 and z < -410.0:
		var chasm := _to_line(at, rift) + 7.0 * crags.get_noise_2d(x * 2.0, z * 2.0)
		h = lerpf(RIFT_FLOOR, h, smoothstep(10.0, 26.0, chasm))

	var bucket := _bucket_of(x, z)
	if bucket != held:
		held = bucket
		near_rivers = _river_bucket[bucket]
		near_pads.clear()
		var middle := (Vector2(bucket % BUCKETS, bucket / BUCKETS) + Vector2(0.5, 0.5)) * BUCKET - Vector2(HALF, HALF)
		for pad in pads:
			if middle.distance_to(Vector2(pad.x, pad.y)) < pad.z + PAD_REACH + BUCKET:
				near_pads.append(pad)

	# The citadel's own ground, a step below its floors, cut into the mountain's flank.
	var room := citadel_local(x, z)
	var walls := Vector2(maxf(absf(room.x) - 38.0, 0.0), maxf(absf(room.y + 40.5) - 29.5, 0.0)).length()
	var firm := 0.0
	if walls < PAD_REACH:
		var base: float = BIOMES[1].height - CITADEL_SINK
		firm = 1.0 - smoothstep(0.0, clampf(absf(h - base) * 1.6, 6.0, PAD_REACH), walls)
		h = lerpf(h, base, firm)
	var ashore := -INF
	still = 0.0
	for pad in near_pads:
		var out := at.distance_to(Vector2(pad.x, pad.y)) - pad.z
		ashore = maxf(ashore, PAD_DRY - out)
		if out < PAD_REACH and walls > 0.0:
			var hold := 1.0 - smoothstep(0.0, clampf(absf(h - pad.w) * 3.4, 6.0, PAD_REACH), out)
			h = lerpf(h, pad.w, hold)
			still = maxf(still, 1.0 - smoothstep(0.0, PATH_STEP, out))
			firm = maxf(firm, hold)

	past = INF
	owner = -1
	for s in near_rivers:
		var a := river_a[s]
		var b := river_b[s]
		var from := Vector2(a.x, a.y)
		var run := Vector2(b.x - a.x, b.y - a.y)
		var t := clampf((at - from).dot(run) / run.length_squared(), 0.0, 1.0)
		var wide := lerpf(a.z, b.z, t)
		var d := at.distance_to(from + run * t) - wide
		if d < past:
			past = d
			owner = s
			level = lerpf(a.w, b.w, t)
			half = wide
	for l in LAKES.size():
		var lake := LAKES[l]
		var size: Vector2 = lake.size
		var short := minf(size.x, size.y)
		var off: float = ((at - lake.at) / size).length() - 1.0
		if off * short > RIVER_REACH + 20.0:
			continue
		var d := (off + crags.get_noise_2d(x, z) * 0.14) * short
		if d < past:
			past = d
			owner = -2 - l
			level = lake.level
			half = 20.0
	past = maxf(past, ashore)
	if past < RIVER_REACH:
		var bank := level + BANK
		if past >= 0.0:
			var shore := lerpf(bank, h, smoothstep(0.0, clampf(absf(h - bank) * 3.2, 14.0, RIVER_REACH), past))
			h = lerpf(shore, h, firm * smoothstep(0.0, 5.0, past))
			# No dry hollow lies below the water beside it.
			h = maxf(h, level + BANK - 20.0 * smoothstep(30.0, RIVER_REACH, past))
		else:
			h = bank - (BANK + minf(half * 0.3, 2.6)) * minf(-past / minf(half * 0.9, 9.0), 1.0)
	return h


static func ensure_baked() -> void:
	if _ready:
		return
	_guard.lock()
	if not _ready:
		_bake()
	_guard.unlock()


static func _bake() -> void:
	var began := Time.get_ticks_usec()
	_make_noise()
	_lay_pads()
	_run_rivers()
	_set_marks()
	for band: Array in _in_parallel(_coarse_row, COARSE_SIDE):
		_elev.append_array(band[0])
		_roll.append_array(band[1])
		_ridge.append_array(band[2])
		_rock.append_array(band[3])
		_land.append_array(band[4])
		_ground.append_array(band[5])
		_tint.append_array(band[6])
	_path_bucket.resize(BUCKETS * BUCKETS)
	_tread_paths()
	for band: Array in _in_parallel(_fine_row, SIDE):
		_heights.append_array(band[0])
		_water.append_array(band[1])
		_worn.append_array(band[2])
		_nearest_water.append_array(band[3])
	_ready = true
	_hang_lanterns()
	_bake_ms = (Time.get_ticks_usec() - began) / 1000.0


## Runs `row` for every number under `count` and hands back the answers in order.
static func _in_parallel(row: Callable, count: int) -> Array:
	var answers := []
	answers.resize(count)
	var lock := Mutex.new()
	var work := func(k: int) -> void:
		var answer: Array = row.call(k)
		lock.lock()
		answers[k] = answer
		lock.unlock()
	WorkerThreadPool.wait_for_group_task_completion(WorkerThreadPool.add_group_task(work, count, -1, true, "WorldV8 bake"))
	return answers


static func _make_noise() -> void:
	# Hills, hummocks, ridge lines, where ridges stand, crags, and two that bend the borders.
	for wide: float in [105.0, 41.0, 190.0, 260.0, 46.0, 210.0, 210.0]:
		var noise := FastNoiseLite.new()
		noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		noise.fractal_type = FastNoiseLite.FRACTAL_NONE
		noise.seed = SEED + _noise.size() * 37
		noise.frequency = 1.0 / wide
		_noise.append(noise)


static func _warped(x: float, z: float) -> Vector2:
	return Vector2(x + _noise[5].get_noise_2d(x, z) * 34.0, z + _noise[6].get_noise_2d(x, z) * 34.0)


## The land whose edge is nearest, among those of this ring or beyond.
static func _nearest_land(at: Vector2, least_ring: int) -> int:
	var best := 0
	var least := INF
	for k in BIOMES.size():
		var biome := BIOMES[k]
		if biome.ring < least_ring:
			continue
		var away: float = at.distance_to(biome.heart) - biome.radius
		if away < least:
			least = away
			best = k
	return best


static func _ring_edge(ring: Array[Vector2], bearing: float) -> float:
	for k in range(1, ring.size()):
		if bearing < ring[k].x:
			return lerpf(ring[k - 1].y, ring[k].y, smoothstep(ring[k - 1].x, ring[k].x, bearing))
	return lerpf(ring[-1].y, ring[0].y, smoothstep(ring[-1].x, ring[0].x + 360.0, bearing))


## A Catmull-Rom curve through every point. The third and fourth numbers go straight from
## point to point.
static func _curve(bends: Array[Vector4], step: float) -> PackedVector4Array:
	var line := PackedVector4Array()
	var last := bends.size() - 1
	for k in last:
		var b := bends[k]
		var c := bends[k + 1]
		var a := bends[k - 1] if k > 0 else b * 2.0 - c
		var d := bends[k + 2] if k + 2 <= last else c * 2.0 - b
		var steps := maxi(int(Vector2(c.x - b.x, c.y - b.y).length() / step), 2)
		for s in steps:
			var t := float(s) / steps
			var p := (b * 2.0 + (c - a) * t + (a * 2.0 - b * 5.0 + c * 4.0 - d) * t * t + (b * 3.0 - a - c * 3.0 + d) * t * t * t) * 0.5
			var straight := b.lerp(c, t)
			line.append(Vector4(p.x, p.y, straight.z, straight.w))
	line.append(bends[-1])
	return line


static func _curve_2d(bends: Array, step: float) -> PackedVector2Array:
	var wide: Array[Vector4] = []
	for p: Vector2 in bends:
		wide.append(Vector4(p.x, p.y, 0.0, 0.0))
	var line := PackedVector2Array()
	for p in _curve(wide, step):
		line.append(Vector2(p.x, p.y))
	return line


static func _lay_pads() -> void:
	_feet.resize(CHUNKS * CHUNKS)
	for biome in BIOMES:
		_pads.append(Vector4(biome.center.x, biome.center.y, biome.flat, biome.height))
	for stone in WAYSTONES:
		_pads.append(Vector4(stone.at.x, stone.at.y, WAYSTONE_RADIUS, stone.height))
	for place in JUNCTIONS:
		_pads.append(Vector4(place.at.x, place.at.y, JUNCTION_RADIUS, place.height))
	for beacon in BEACONS:
		_pads.append(Vector4(beacon.at.x, beacon.at.y, beacon.flat, beacon.ground))
		for foot: Vector3 in beacon.feet:
			var at := Vector3(beacon.at.x + foot.x, beacon.at.y + foot.y, foot.z)
			# Noted a little beyond its chunk, for those who ask with a margin.
			var low := chunk_of(at.x - at.z - 8.0, at.y - at.z - 8.0)
			var high := chunk_of(at.x + at.z + 8.0, at.y + at.z + 8.0)
			for j in range(low.y, high.y + 1):
				for i in range(low.x, high.x + 1):
					_feet[j * CHUNKS + i].append(at)
	var court := CITADEL_AT + Vector2(0.0, FORECOURT.x).rotated(-CITADEL_YAW)
	_pads.append(Vector4(court.x, court.y, FORECOURT.y, BIOMES[1].height))


static func _bucket_of(x: float, z: float) -> int:
	return clampi(int((z + HALF) / BUCKET), 0, BUCKETS - 1) * BUCKETS + clampi(int((x + HALF) / BUCKET), 0, BUCKETS - 1)


## Notes a segment in every square it can be felt from.
static func _file(bucket: Array[PackedInt32Array], index: int, a: Vector2, b: Vector2, reach: float) -> void:
	var low := ((a.min(b) - Vector2.ONE * (reach - HALF)) / BUCKET).floor().clamp(Vector2.ZERO, Vector2.ONE * (BUCKETS - 1))
	var high := ((a.max(b) + Vector2.ONE * (reach + HALF)) / BUCKET).floor().clamp(Vector2.ZERO, Vector2.ONE * (BUCKETS - 1))
	for j in range(int(low.y), int(high.y) + 1):
		for i in range(int(low.x), int(high.x) + 1):
			bucket[j * BUCKETS + i].append(index)


static func _run_rivers() -> void:
	_river_bucket.resize(BUCKETS * BUCKETS)
	_dry = _curve_2d(DRY_RIVER, 24.0)
	for ridge in RIDGES:
		_ridge_lines.append(_curve_2d(ridge[0], 24.0))
	for r in RIVERS.size():
		var bends: Array[Vector4] = []
		bends.assign(RIVERS[r].line)
		var line := _curve(bends, RIVER_STEP)
		var runs := PackedFloat32Array([0.0])
		for k in range(1, line.size()):
			runs.append(runs[-1] + Vector2(line[k].x - line[k - 1].x, line[k].y - line[k - 1].y).length())
		var course := PackedVector4Array()
		for k in line.size():
			var p := line[k]
			var after := line[mini(k + 1, line.size() - 1)]
			var before := line[maxi(k - 1, 0)]
			var ahead := Vector2(after.x - before.x, after.y - before.y).normalized()
			var sway := 9.0 * sin(runs[k] / 17.0 + bends[0].x) + 5.0 * sin(runs[k] / 41.0 + bends[0].y)
			sway *= smoothstep(0.0, 70.0, runs[k]) * smoothstep(0.0, 70.0, runs[-1] - runs[k])
			var at := Vector2(p.x - ahead.y * sway, p.y + ahead.x * sway)
			# Brooks bend round the hubs' level ground.
			for biome in BIOMES:
				var off: Vector2 = at - biome.center
				var away := off.length()
				var keep: float = biome.flat + BROOK_ROOM + p.z
				if away < keep * 3.0:
					at = biome.center + off * (pow(pow(away, 6.0) + pow(keep, 6.0), 1.0 / 6.0) / away)
			course.append(Vector4(at.x, at.y, p.z, p.w))
		var run := 0.0
		for k in course.size() - 1:
			var a := course[k]
			var b := course[k + 1]
			_file(_river_bucket, _river_a.size(), Vector2(a.x, a.y), Vector2(b.x, b.y), RIVER_REACH + maxf(a.z, b.z))
			_river_a.append(a)
			_river_b.append(b)
			_river_run.append(run)
			_river_of.append(r)
			run += Vector2(b.x - a.x, b.y - a.y).length()


## Everything with a known height, for the land to be spread between.
static func _set_marks() -> void:
	for k in BIOMES.size() + WAYSTONES.size() + JUNCTIONS.size():
		_marks.append(Vector3(_pads[k].x, _pads[k].w, _pads[k].y))
	for p in LAND:
		_marks.append(p)
	for river in RIVERS:
		for p: Vector4 in river.line:
			_marks.append(Vector3(p.x, p.w + 4.0, p.y))


static func _to_line(at: Vector2, line: PackedVector2Array) -> float:
	var least := INF
	for k in line.size() - 1:
		var run := line[k + 1] - line[k]
		var t := clampf((at - line[k]).dot(run) / run.length_squared(), 0.0, 1.0)
		least = minf(least, at.distance_squared_to(line[k] + run * t))
	return sqrt(least)


static func _coarse_row(j: int) -> Array:
	var elev := PackedFloat32Array()
	var roll := PackedFloat32Array()
	var ridge := PackedFloat32Array()
	var rock := PackedFloat32Array()
	var land := PackedByteArray()
	var ground := PackedVector3Array()
	var tint := PackedColorArray()
	var marks := _marks.duplicate()
	var crags := _noise[4]
	var z := j * COARSE - HALF
	for i in COARSE_SIDE:
		var x := i * COARSE - HALF
		var at := Vector2(x, z)
		var total := 0.0
		var y := 0.0
		for mark in marks:
			var off := (x - mark.x) * (x - mark.x) + (z - mark.z) * (z - mark.z)
			var w := exp(-off / 7688.0) + 0.001 / (1.0 + off / 9000.0)
			total += w
			y += w * mark.y
		y /= total
		var stony := 0.0
		var crag := 1.0 - absf(crags.get_noise_2d(x * 0.65, z * 0.65)) - 0.5 * absf(crags.get_noise_2d(x * 1.5 + 700.0, z * 1.5))
		for k in RIDGES.size():
			var rise: float = RIDGES[k][1]
			var half: float = RIDGES[k][2]
			var away := _to_line(at, _ridge_lines[k]) / half
			if away < 2.2:
				var lift := exp(-away * away * 1.4)
				y += rise * lift * (0.72 + 0.4 * crag)
				stony = maxf(stony, smoothstep(0.25, 0.65, lift) * clampf((rise - 24.0) / 40.0, 0.0, 1.0))

		var warped := _warped(x, z)
		var mine := _nearest_land(warped, 1)
		var edge: float = warped.distance_to(BIOMES[mine].heart) - BIOMES[mine].radius
		var hills := 0.0
		var walls := 0.0
		var broad := 0.0
		var sharp := 0.0
		var mix := Vector3.ZERO
		var hue := Vector3.ZERO
		for biome in BIOMES:
			var past: float = warped.distance_to(biome.heart) - biome.radius - edge
			if past > 200.0:
				continue
			var w := exp(-past / 36.0)
			broad += w
			hills += w * biome.roll
			walls += w * biome.ridge
			w = exp(-past / 14.0)
			sharp += w
			mix += biome.ground * w
			var c: Color = biome.tint
			hue += Vector3(c.r, c.g, c.b) * w
		mix /= sharp
		hue /= sharp
		elev.append(y)
		roll.append(hills / broad)
		ridge.append(walls / broad)
		rock.append(stony)
		land.append(mine)
		ground.append(Vector3(mix.x * (1.0 - stony), mix.y * (1.0 - stony), maxf(mix.z, stony * 0.8)))
		tint.append(Color(hue.x, hue.y, hue.z))
	return [elev, roll, ridge, rock, land, ground, tint]


static func _coarse(grid: PackedFloat32Array, x: float, z: float) -> float:
	var gx := clampf((x + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var gz := clampf((z + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var i := int(gx)
	var j := int(gz)
	var k := j * COARSE_SIDE + i
	return lerpf(lerpf(grid[k], grid[k + 1], gx - i), lerpf(grid[k + COARSE_SIDE], grid[k + COARSE_SIDE + 1], gx - i), gz - j)


## Lays every road over the ground, cut and filled so that it never climbs too steeply, and
## finds where it meets a river.
static func _tread_paths() -> void:
	for road: Dictionary in _in_parallel(func(k: int) -> Array: return [_grade(k)], ROADS.size()).map(func(answer: Array) -> Dictionary: return answer[0]):
		var line: PackedVector2Array = road.line
		var beds: PackedFloat32Array = road.beds
		var met := {}
		for k in line.size() - 1:
			_file(_path_bucket, _path_a.size(), line[k], line[k + 1], PATH_REACH)
			_path_a.append(Vector3(line[k].x, beds[k], line[k].y))
			_path_b.append(Vector3(line[k + 1].x, beds[k + 1], line[k + 1].y))
			_path_worn.append(0.45 if road.kind == "secret" else 1.0)
			for s in _river_bucket[_bucket_of(line[k].x, line[k].y)]:
				var a := _river_a[s]
				var b := _river_b[s]
				var hit: Variant = Geometry2D.segment_intersects_segment(line[k], line[k + 1], Vector2(a.x, a.y), Vector2(b.x, b.y))
				var river: String = RIVERS[_river_of[s]].id
				if hit == null or met.has(river):
					continue
				met[river] = true
				var ahead := line[k + 1] - line[k]
				_crossings.append({"name": CROSSINGS.get("%s %s %s" % [river, road.from, road.to], ""), "river": river, "from": road.from,
					"to": road.to, "at": hit, "yaw": atan2(ahead.x, ahead.y), "level": (a.w + b.w) * 0.5, "width": a.z + b.z})
		road.erase("beds")
		_paths.append(road)


## The pad roads meet on: x, z, radius, height.
static func _node(id: String) -> Vector4:
	var place := 0
	for list: Array[Dictionary] in [BIOMES, WAYSTONES, JUNCTIONS]:
		for entry in list:
			if entry.id == id:
				return _pads[place]
			place += 1
	push_error("No road leads to %s" % id)
	return Vector4.ZERO


static func _grade(index: int) -> Dictionary:
	var road := ROADS[index]
	var start := _node(road[0])
	var finish := _node(road[1])
	var bends: Array = [Vector2(start.x, start.y)]
	bends.append_array(road[3])
	bends.append(Vector2(finish.x, finish.y))
	var line := _curve_2d(bends, PATH_STEP)
	var count := line.size()
	var smith := new()
	var raw := PackedFloat32Array()
	var caps := PackedFloat32Array()      # near water a road may stand no higher
	var runs := PackedFloat32Array()
	# A pad stays level where the road runs over it, and at a ford the water has the say.
	var pins := PackedInt32Array()
	for k in count:
		var y := smith.shape(line[k].x, line[k].y)
		runs.append(runs[-1] + line[k].distance_to(line[k - 1]) if k > 0 else 0.0)
		var cap := INF
		if smith.still > 0.0 or k == 0 or k == count - 1:
			pins.append(k)
		elif smith.past < 0.0:
			cap = smith.level - FORD
			y = cap
			pins.append(k)
		elif smith.past < 40.0:
			cap = smith.level + BANK + BANK_GRADE * smith.past
		raw.append(minf(y, cap))
		caps.append(cap)
	var beds := PackedFloat32Array()
	for k in count:
		var sum := 0.0
		for s in range(k - 7, k + 8):
			sum += raw[clampi(s, 0, count - 1)]
		beds.append(minf(sum / 15.0, caps[k]))
	for k in pins:
		beds[k] = raw[k]
	var grade := PATH_GRADE
	for p in pins.size() - 1:
		grade = maxf(grade, 1.02 * absf(beds[pins[p + 1]] - beds[pins[p]]) / maxf(runs[pins[p + 1]] - runs[pins[p]], 0.01))
	# Keep to what the fixed points allow, then halve the way between the least that is
	# never below and the most that is never above. Both keep the grade.
	for k in count:
		for p in pins:
			var give := grade * absf(runs[k] - runs[p])
			beds[k] = clampf(beds[k], beds[p] - give, beds[p] + give)
	var under := beds.duplicate()
	var over := beds.duplicate()
	for k in range(1, count):
		var give := grade * (runs[k] - runs[k - 1])
		under[k] = minf(under[k], under[k - 1] + give)
		over[k] = maxf(over[k], over[k - 1] - give)
	for k in range(count - 2, -1, -1):
		var give := grade * (runs[k + 1] - runs[k])
		under[k] = minf(under[k], under[k + 1] + give)
		over[k] = maxf(over[k], over[k + 1] - give)
	for k in count:
		beds[k] = minf((under[k] + over[k]) * 0.5, caps[k])
	return {"from": road[0], "to": road[1], "kind": road[2], "line": line, "beds": beds}


static func _fine_row(j: int) -> Array:
	var tops := PackedFloat32Array()
	var wets := PackedFloat32Array()
	var worns := PackedFloat32Array()
	var owners := PackedInt32Array()
	var smith := new()
	var path_a := _path_a
	var path_b := _path_b
	var path_worn := _path_worn
	var near_paths := PackedInt32Array()
	var held := -1
	var z := j * CELL - HALF
	for i in SIDE:
		var x := i * CELL - HALF
		var h := smith.shape(x, z)
		var bucket := _bucket_of(x, z)
		if bucket != held:
			held = bucket
			near_paths = _path_bucket[bucket]
		var away := INF
		var total := 0.0
		var bed := 0.0
		var shows := 0.0
		for s in near_paths:
			var a := path_a[s]
			var b := path_b[s]
			var run := Vector2(b.x - a.x, b.z - a.z)
			var t := clampf(((x - a.x) * run.x + (z - a.z) * run.y) / run.length_squared(), 0.0, 1.0)
			var off := Vector2(a.x + run.x * t - x, a.z + run.y * t - z).length_squared()
			if off < away:
				away = off
				shows = path_worn[s]
			# Where roads run together the nearest counts most, with no step between them.
			var w := 1.0 / ((off + 1.0) * (off + 1.0))
			total += w
			bed += w * lerpf(a.y, b.y, t)
		away = sqrt(away)
		var worn := 1.0 - smoothstep(PATH_HALF - 0.4, PATH_HALF + 2.0, away)
		if away < PATH_REACH:
			bed /= total
			if smith.past < 0.0:
				h = maxf(h, lerpf(h, smith.level - FORD, 1.0 - smoothstep(PATH_HALF + 0.5, PATH_HALF + 3.5, away)))
			else:
				if smith.past < 3.0:
					bed = maxf(bed, smith.level + 0.1)
				var side := smoothstep(PATH_HALF + SHOULDER, PATH_HALF + SHOULDER + clampf(absf(h - bed) * 2.0, 5.0, PATH_REACH - PATH_HALF - SHOULDER), away)
				h = lerpf(bed, h, maxf(side, smith.still))
		tops.append(h)
		wets.append(smith.level if smith.past < 3.0 else NO_WATER)
		worns.append(worn * shows)
		owners.append(smith.owner)
	return [tops, wets, worns, owners]


## Posts along every road but the secret ones, now on one side and now on the other: none in
## the water, none on a hub's or waystone's pad, which have lamps of their own, none crowding
## another where roads run together. Where one cannot stand, the next few steps are tried.
static func _hang_lanterns() -> void:
	_lantern_lands.resize(CHUNKS * CHUNKS)
	for k in CHUNKS * CHUNKS:
		_lanterns.append([])
	for path in _paths:
		if path.kind == "secret":
			continue
		var line: PackedVector2Array = path.line
		var walked := LANTERN_EVERY * 0.5
		var side := 1.0
		for k in line.size() - 1:
			var run := line[k + 1] - line[k]
			var length := run.length()
			while walked < length:
				var along := run / length
				var at := line[k] + along * walked + along.orthogonal() * side * (PATH_HALF + 0.9)
				walked += PATH_STEP
				if water_height_at(at.x, at.y) > NO_WATER or slope_at(at.x, at.y) > 0.6 or in_beacon(at.x, at.y, 1.0) \
						or path_weight_at(at.x, at.y) > 0.6 or in_clearing(at.x, at.y):
					continue
				if has_lantern_near(at.x, at.y, 15.0):
					continue
				# The lamp hangs from the post's +X arm, out over the path.
				var inward := -along.orthogonal() * side
				var chunk := chunk_of(at.x, at.y)
				_lanterns[chunk.y * CHUNKS + chunk.x].append(Vector4(at.x, height_at(at.x, at.y), at.y, -inward.angle()))
				_lantern_lands[chunk.y * CHUNKS + chunk.x].append(farnight_land_at(at.x, at.y))
				side = -side
				walked += LANTERN_EVERY - PATH_STEP
			walked -= length
