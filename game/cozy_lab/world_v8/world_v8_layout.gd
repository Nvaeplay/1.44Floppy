class_name WorldV8Layout
extends RefCounted
## The shape of the full-size cozy world: 1,600 m by 1,600 m, sixteen lands round the
## sanctuary, a mountain in the north-east that holds the citadel, five waters, and
## lantern-lit footpaths between everything. Pure numbers, no nodes. The streamer draws from
## the same grid the wizard walks on, so what you see and what you stand on agree.
##
## +X is east, +Z is south, the origin lies just north of the sanctuary's middle.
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

## Sixteen lands. `y` is the lie of the land, `roll` the height of its hills, `ridge` that of
## the walls between its pockets (below zero they are chasms), `ground` how much of it is
## woodland floor, mud and bare rock, `trees` how thick it grows.
const BIOMES: Array[Dictionary] = [
	{"id": "sanctuary_heart", "name": "Sanctuary Heart", "center": Vector2(0, 30), "y": 6.0, "roll": 6.5, "ridge": 5.0,
		"ground": Vector3(0.25, 0.0, 0.0), "tint": Color("8f84a0"), "accent": Color("ffb040"), "trees": 0.40, "tree": "small"},
	{"id": "citadel_massif", "name": "Citadel Mountainside", "center": Vector2(250, -270), "y": 40.0, "roll": 6.5, "ridge": 9.0,
		"ground": Vector3(0.05, 0.0, 0.35), "tint": Color("8b80ab"), "accent": Color("b48cff"), "trees": 0.25, "tree": "med"},
	{"id": "emerald_fen", "name": "Emerald Fen", "center": Vector2(320, 70), "y": 5.0, "roll": 5.0, "ridge": 5.0,
		"ground": Vector3(0.55, 0.40, 0.0), "tint": Color("6c9a86"), "accent": Color("52e088"), "trees": 0.55, "tree": "bog"},
	{"id": "starlit_moor", "name": "Starlit Moor", "center": Vector2(-60, -310), "y": 27.0, "roll": 8.5, "ridge": 6.0,
		"ground": Vector3(0.0, 0.0, 0.1), "tint": Color("7f8cb0"), "accent": Color("78b8ff"), "trees": 0.14, "tree": "small"},
	{"id": "briarwood_deep", "name": "Briarwood Deep", "center": Vector2(-330, -60), "y": 14.0, "roll": 7.5, "ridge": 8.0,
		"ground": Vector3(0.95, 0.0, 0.0), "tint": Color("8a7a96"), "accent": Color("ff6b78"), "trees": 0.95, "tree": "med"},
	{"id": "waystone_cove", "name": "Waystone Cove", "center": Vector2(-310, 260), "y": 5.0, "roll": 6.0, "ridge": 7.0,
		"ground": Vector3(0.30, 0.25, 0.0), "tint": Color("7391aa"), "accent": Color("3fd0ff"), "trees": 0.35, "tree": "bog"},
	{"id": "windmill_ridge", "name": "Windmill Ridge", "center": Vector2(70, 330), "y": 22.0, "roll": 9.0, "ridge": 5.0,
		"ground": Vector3(0.10, 0.0, 0.0), "tint": Color("a39a86"), "accent": Color("ffd648"), "trees": 0.20, "tree": "small"},
	{"id": "alpine_observatory", "name": "Alpine Observatory", "center": Vector2(90, -620), "y": 78.0, "roll": 7.5, "ridge": 9.0,
		"ground": Vector3(0.0, 0.0, 0.45), "tint": Color("a3a6c6"), "accent": Color("e0fcff"), "trees": 0.16, "tree": "med"},
	{"id": "moonfall_crypts", "name": "Moonfall Crypts", "center": Vector2(-80, 630), "y": 9.0, "roll": 6.0, "ridge": 8.0,
		"ground": Vector3(0.20, 0.15, 0.15), "tint": Color("7a74a0"), "accent": Color("7ceeff"), "trees": 0.30, "tree": "small"},
	{"id": "sector_zero_rift", "name": "Sector-Zero Rift", "center": Vector2(610, -600), "y": 36.0, "roll": 6.0, "ridge": -12.0,
		"ground": Vector3(0.0, 0.10, 0.50), "tint": Color("5c8a78"), "accent": Color("68ffae"), "trees": 0.06, "tree": "bog"},
	{"id": "goblin_warrens", "name": "Goblin Warrens", "center": Vector2(-620, -180), "y": 24.0, "roll": 8.0, "ridge": 9.0,
		"ground": Vector3(0.60, 0.10, 0.1), "tint": Color("948070"), "accent": Color("f27410"), "trees": 0.50, "tree": "med"},
	{"id": "frostpine_reach", "name": "Frostpine Reach", "center": Vector2(-470, -540), "y": 46.0, "roll": 9.0, "ridge": 8.0,
		"ground": Vector3(0.35, 0.0, 0.1), "tint": Color("93a8c4"), "accent": Color("8cf0ff"), "trees": 0.75, "tree": "med"},
	{"id": "amethyst_terraces", "name": "Amethyst Terraces", "center": Vector2(620, -170), "y": 34.0, "roll": 7.0, "ridge": 10.0,
		"ground": Vector3(0.05, 0.0, 0.55), "tint": Color("9a78c0"), "accent": Color("c07bff"), "trees": 0.20, "tree": "small"},
	{"id": "lantern_orchard", "name": "Lantern Orchard", "center": Vector2(380, 370), "y": 14.0, "roll": 7.0, "ridge": 4.0,
		"ground": Vector3(0.45, 0.0, 0.0), "tint": Color("a08a80"), "accent": Color("ffc828"), "trees": 0.60, "tree": "small"},
	{"id": "ember_downs", "name": "Ember Downs", "center": Vector2(610, 590), "y": 26.0, "roll": 9.0, "ridge": 7.0,
		"ground": Vector3(0.10, 0.0, 0.2), "tint": Color("a87c70"), "accent": Color("ff7a3c"), "trees": 0.18, "tree": "small"},
	{"id": "drowned_mere", "name": "Drowned Mere", "center": Vector2(-600, 500), "y": 4.0, "roll": 5.0, "ridge": 5.0,
		"ground": Vector3(0.35, 0.50, 0.0), "tint": Color("667a9c"), "accent": Color("5b77a0"), "trees": 0.45, "tree": "bog"},
]

## The six ways out.
const WAYSTONES: Array[Dictionary] = [
	{"id": "cove_waystone", "name": "Sunken Waystone", "biome": "waystone_cove", "at": Vector2(-240, 205)},
	{"id": "moor_waystone", "name": "Starwatch Waystone", "biome": "starlit_moor", "at": Vector2(-150, -390)},
	{"id": "frost_waystone", "name": "Frostpine Waystone", "biome": "frostpine_reach", "at": Vector2(-590, -610)},
	{"id": "amethyst_waystone", "name": "Amethyst Waystone", "biome": "amethyst_terraces", "at": Vector2(680, -70)},
	{"id": "ember_waystone", "name": "Cinder Waystone", "biome": "ember_downs", "at": Vector2(665, 480)},
	{"id": "crypt_waystone", "name": "Moonfall Waystone", "biome": "moonfall_crypts", "at": Vector2(50, 690)},
]

## Which lands a footpath joins. Each waystone gets one from the middle of its own land.
const TRAILS: Array[Array] = [
	["sanctuary_heart", "citadel_massif"], ["sanctuary_heart", "emerald_fen"], ["sanctuary_heart", "starlit_moor"],
	["sanctuary_heart", "briarwood_deep"], ["sanctuary_heart", "waystone_cove"], ["sanctuary_heart", "windmill_ridge"],
	["citadel_massif", "starlit_moor"], ["citadel_massif", "amethyst_terraces"], ["emerald_fen", "amethyst_terraces"],
	["emerald_fen", "lantern_orchard"], ["starlit_moor", "alpine_observatory"], ["starlit_moor", "frostpine_reach"],
	["briarwood_deep", "goblin_warrens"], ["briarwood_deep", "waystone_cove"], ["briarwood_deep", "starlit_moor"],
	["goblin_warrens", "frostpine_reach"], ["goblin_warrens", "drowned_mere"], ["waystone_cove", "drowned_mere"],
	["waystone_cove", "moonfall_crypts"], ["windmill_ridge", "moonfall_crypts"], ["windmill_ridge", "lantern_orchard"],
	["lantern_orchard", "ember_downs"], ["alpine_observatory", "sector_zero_rift"], ["amethyst_terraces", "sector_zero_rift"],
	["moonfall_crypts", "drowned_mere"],
]

## Running water: x, z and half width at each bend, from the spring down. A water that
## feeds another ends on it (`into`), at its level. The levels are found, not written:
## water keeps under the land and never climbs.
const RIVERS: Array[Dictionary] = [
	{"id": "cobalt_run", "line": [Vector3(165, -430, 2.0), Vector3(150, -330, 2.6), Vector3(140, -220, 3.2), Vector3(112, -110, 3.8),
		Vector3(96, 0, 4.4), Vector3(66, 96, 5.0), Vector3(-30, 160, 5.5), Vector3(-140, 235, 6.0), Vector3(-240, 330, 6.5),
		Vector3(-330, 385, 9.0), Vector3(-400, 415, 52.0), Vector3(-430, 440, 42.0), Vector3(-500, 540, 8.0),
		Vector3(-590, 610, 9.0), Vector3(-650, 655, 62.0), Vector3(-672, 640, 58.0)]},
	{"id": "fen_brook", "into": "cobalt_run", "line": [Vector3(560, -60, 2.0), Vector3(450, 20, 3.0), Vector3(385, 110, 9.0), Vector3(340, 150, 13.0),
		Vector3(250, 160, 4.0), Vector3(160, 120, 4.0), Vector3(66, 96, 4.0)]},
	{"id": "moor_beck", "into": "cobalt_run", "line": [Vector3(20, -440, 1.8), Vector3(-10, -330, 2.4), Vector3(-90, -210, 2.8), Vector3(-130, -90, 3.0),
		Vector3(-170, 40, 3.4), Vector3(-160, 140, 3.6), Vector3(-140, 235, 4.0)]},
	{"id": "frost_brook", "into": "cobalt_run", "line": [Vector3(-390, -500, 1.8), Vector3(-370, -370, 2.4), Vector3(-440, -240, 3.0), Vector3(-430, -100, 3.2),
		Vector3(-450, 40, 3.6), Vector3(-430, 170, 4.0), Vector3(-450, 300, 4.5), Vector3(-400, 415, 5.0)]},
	{"id": "ember_brook", "into": "cobalt_run", "line": [Vector3(660, 330, 1.8), Vector3(540, 420, 2.6), Vector3(420, 500, 3.0), Vector3(270, 530, 3.4),
		Vector3(110, 540, 3.6), Vector3(-60, 515, 4.0), Vector3(-230, 530, 4.4), Vector3(-370, 560, 4.8), Vector3(-500, 540, 5.0)]},
]
const RIVER_REACH := 80.0
const RIVER_STEP := 14.0
## Dry bank above the water's level.
const BANK := 0.35
## A footpath crosses water over laid stones this far under the surface.
const FORD := 0.2

## Mountains: x, z, radius, height.
const MOUNTAINS: Array[Vector4] = [
	Vector4(385, -405, 215, 120), Vector4(305, -470, 110, 55), Vector4(495, -350, 120, 48),
	Vector4(-20, -735, 150, 60), Vector4(230, -735, 130, 65), Vector4(-300, -735, 150, 45), Vector4(-760, -380, 140, 45),
]
const RIM_HEIGHT := 62.0

## The citadel stands on the mountainside and looks south-west over its forecourt.
const CITADEL_AT := Vector2(318, -338)
const CITADEL_YAW := -PI * 0.25
## Half the square its walls take up.
const CITADEL_HALF := 27.0
const HUB_RADIUS := 13.0
const WAYSTONE_RADIUS := 10.0
const PAD_REACH := 44.0

const PATH_HALF := 1.9
const PATH_REACH := 30.0
const ROUTE_CELL := 16.0
const ROUTE_SIDE := 100
const LANTERN_EVERY := 26.0

const BUCKET := 32.0
const BUCKETS := 50

static var _ready := false
static var _guard := Mutex.new()
static var _heights := PackedFloat32Array()
static var _water := PackedFloat32Array()
static var _worn := PackedFloat32Array()
## The stretch of river that owns each point of the grid, or -1.
static var _nearest_river := PackedInt32Array()
## Coarse grids: elevation, roll, ridge, rockiness, then woodland, mud, stone and tint.
static var _elev := PackedFloat32Array()
static var _roll := PackedFloat32Array()
static var _ridge := PackedFloat32Array()
static var _rock := PackedFloat32Array()
static var _ground := PackedVector3Array()
static var _tint := PackedColorArray()
static var _noise: Array[FastNoiseLite] = []
static var _river_a := PackedVector4Array()
static var _river_b := PackedVector4Array()
static var _path_a := PackedVector2Array()
static var _path_b := PackedVector2Array()
static var _river_bucket: Array[PackedInt32Array] = []
static var _path_bucket: Array[PackedInt32Array] = []
## x, z, radius, height.
static var _pads := PackedVector4Array()
static var _paths: Array[Dictionary] = []
static var _lanterns: Array[Array] = []
static var _bake_ms := 0.0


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


## Can feet be here? Trees and posts are not its business; the citadel's walls are.
static func is_walkable(x: float, z: float) -> bool:
	if maxf(absf(x), absf(z)) > HALF - EDGE_KEEP:
		return false
	if in_citadel(x, z):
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
	var at := _warped(x, z)
	var best := 0
	var least := INF
	for k in BIOMES.size():
		var away := at.distance_squared_to(BIOMES[k].center)
		if away < least:
			least = away
			best = k
	return best


## Empty for an id nobody knows.
static func get_biome(id: String) -> Dictionary:
	for biome in BIOMES:
		if biome.id == id:
			return biome
	return {}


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


static func in_citadel(x: float, z: float, margin := 0.0) -> bool:
	var at := (Vector2(x, z) - CITADEL_AT).rotated(CITADEL_YAW)
	return maxf(absf(at.x), absf(at.y)) < CITADEL_HALF + margin


## On the bare ground kept round a hub, a waystone or the citadel?
static func in_clearing(x: float, z: float, margin := 0.0) -> bool:
	ensure_baked()
	for pad in _pads:
		if Vector2(x - pad.x, z - pad.y).length() < pad.z + margin:
			return true
	return false


## Every footpath: {"from", "to", "line": PackedVector2Array}.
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
## Far from any water the first is INF.
static func river_course(x: float, z: float) -> Vector4:
	ensure_baked()
	var i := clampi(roundi((x + HALF) / CELL), 0, SIDE - 1)
	var j := clampi(roundi((z + HALF) / CELL), 0, SIDE - 1)
	var s := _nearest_river[j * SIDE + i]
	if s < 0:
		return Vector4(INF, 0.0, 0.0, 1.0)
	var a := _river_a[s]
	var b := _river_b[s]
	var from := Vector2(a.x, a.y)
	var run := Vector2(b.x - a.x, b.y - a.y)
	var t := clampf((Vector2(x, z) - from).dot(run) / run.length_squared(), 0.0, 1.0)
	var flow := run.normalized()
	return Vector4(Vector2(x, z).distance_to(from + run * t) - lerpf(a.z, b.z, t), (s + t) * RIVER_STEP, flow.x, flow.y)


static func bake_ms() -> float:
	ensure_baked()
	return _bake_ms


# Baking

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
	var bands := _in_parallel(_coarse_row, COARSE_SIDE)
	for band: Array in bands:
		_elev.append_array(band[0])
		_roll.append_array(band[1])
		_ridge.append_array(band[2])
		_rock.append_array(band[3])
		_ground.append_array(band[4])
		_tint.append_array(band[5])
	_lay_pads()
	_run_rivers()
	_walk_paths()
	bands = _in_parallel(_fine_row, SIDE)
	for band: Array in bands:
		_heights.append_array(band[0])
		_water.append_array(band[1])
		_worn.append_array(band[2])
		_nearest_river.append_array(band[3])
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
	return Vector2(x + _noise[5].get_noise_2d(x, z) * 60.0, z + _noise[6].get_noise_2d(x, z) * 60.0)


static func _coarse_row(j: int) -> Array:
	var elev := PackedFloat32Array()
	var roll := PackedFloat32Array()
	var ridge := PackedFloat32Array()
	var rock := PackedFloat32Array()
	var ground := PackedVector3Array()
	var tint := PackedColorArray()
	var z := j * COARSE - HALF
	for i in COARSE_SIDE:
		var x := i * COARSE - HALF
		var at := _warped(x, z)
		var total := 0.0
		var y := 0.0
		var hills := 0.0
		var walls := 0.0
		var sharp := 0.0
		var mix := Vector3.ZERO
		var hue := Vector3.ZERO
		for biome in BIOMES:
			var w := 1.0 / (at.distance_squared_to(biome.center) + 2500.0)
			w *= w
			total += w
			y += w * biome.y
			hills += w * biome.roll
			walls += w * biome.ridge
			var near := w * w
			sharp += near
			mix += biome.ground * near
			var c: Color = biome.tint
			hue += Vector3(c.r, c.g, c.b) * near
		y /= total
		mix /= sharp
		hue /= sharp
		var stony := 0.0
		var crag := _noise[4].get_noise_2d(x * 0.45, z * 0.45)
		for peak in MOUNTAINS:
			var near := 1.0 - Vector2(x - peak.x, z - peak.y).length() / peak.z
			if near > 0.0:
				var lift := near * near * (3.0 - 2.0 * near)
				y += peak.w * lift * (1.0 + 0.25 * crag)
				stony = maxf(stony, smoothstep(0.12, 0.42, near))
		var inside := HALF - maxf(absf(x), absf(z))
		var rim := 1.0 - smoothstep(0.0, 105.0, inside + _noise[3].get_noise_2d(x, z) * 30.0)
		y += RIM_HEIGHT * rim * (1.0 + 0.4 * crag)
		stony = maxf(stony, smoothstep(0.10, 0.45, rim))
		elev.append(y)
		roll.append(hills / total)
		ridge.append(walls / total)
		rock.append(stony)
		ground.append(Vector3(mix.x * (1.0 - stony), mix.y * (1.0 - stony), maxf(mix.z, stony * 0.8)))
		tint.append(Color(hue.x, hue.y, hue.z))
	return [elev, roll, ridge, rock, ground, tint]


static func _coarse(grid: PackedFloat32Array, x: float, z: float) -> float:
	var gx := clampf((x + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var gz := clampf((z + HALF) / COARSE, 0.0, COARSE_SIDE - 1.001)
	var i := int(gx)
	var j := int(gz)
	var k := j * COARSE_SIDE + i
	return lerpf(lerpf(grid[k], grid[k + 1], gx - i), lerpf(grid[k + COARSE_SIDE], grid[k + COARSE_SIDE + 1], gx - i), gz - j)


static func _lay_pads() -> void:
	for biome in BIOMES:
		var at: Vector2 = biome.center
		_pads.append(Vector4(at.x, at.y, HUB_RADIUS, _coarse(_elev, at.x, at.y)))
	for stone in WAYSTONES:
		var at: Vector2 = stone.at
		_pads.append(Vector4(at.x, at.y, WAYSTONE_RADIUS, _coarse(_elev, at.x, at.y)))
	# The forecourt and the citadel's own ground lie level with the hub before them.
	var hub: Vector2 = BIOMES[1].center
	var level := _pads[1].w
	var between := hub.lerp(CITADEL_AT, 0.42)
	_pads.append(Vector4(between.x, between.y, 24.0, level))
	_pads.append(Vector4(CITADEL_AT.x, CITADEL_AT.y, CITADEL_HALF * 1.5, level))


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
	var levels := {}
	for river in RIVERS:
		var bends: Array = river.line
		var points: Array[Vector3] = []
		for k in bends.size() - 1:
			var before: Vector3 = bends[maxi(k - 1, 0)]
			var after: Vector3 = bends[mini(k + 2, bends.size() - 1)]
			var a: Vector3 = bends[k]
			var b: Vector3 = bends[k + 1]
			var steps := maxi(roundi(Vector2(a.x - b.x, a.y - b.y).length() / RIVER_STEP), 1)
			for s in steps:
				var p := a.cubic_interpolate(b, before, after, float(s) / steps)
				points.append(Vector3(p.x, p.y, clampf(p.z, minf(a.z, b.z), maxf(a.z, b.z))))
		points.append(bends[-1])
		var least := NO_WATER
		if river.has("into"):
			var mouth := points[-1]
			least = _level_near(Vector2(mouth.x, mouth.y))
		var level := INF
		var course := PackedVector4Array()
		for p in points:
			level = maxf(minf(level - 0.02, _coarse(_elev, p.x, p.y) - 1.6), least)
			course.append(Vector4(p.x, p.y, p.z, level))
		for k in course.size() - 1:
			var a := course[k]
			var b := course[k + 1]
			_file(_river_bucket, _river_a.size(), Vector2(a.x, a.y), Vector2(b.x, b.y), RIVER_REACH + maxf(a.z, b.z))
			_river_a.append(a)
			_river_b.append(b)
		levels[river.id] = course


static func _level_near(at: Vector2) -> float:
	var least := INF
	var level := 0.0
	for a in _river_a:
		var away := at.distance_squared_to(Vector2(a.x, a.y))
		if away < least:
			least = away
			level = a.w
	return level


## Footpaths find their own way round steep ground and water, and wander a little.
static func _walk_paths() -> void:
	_path_bucket.resize(BUCKETS * BUCKETS)
	var routes := AStarGrid2D.new()
	routes.region = Rect2i(0, 0, ROUTE_SIDE, ROUTE_SIDE)
	routes.cell_size = Vector2.ONE * ROUTE_CELL
	routes.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ALWAYS
	routes.default_compute_heuristic = AStarGrid2D.HEURISTIC_EUCLIDEAN
	routes.default_estimate_heuristic = AStarGrid2D.HEURISTIC_EUCLIDEAN
	routes.update()
	for j in ROUTE_SIDE:
		for i in ROUTE_SIDE:
			var at := _route_point(Vector2i(i, j))
			var rise := Vector2(_coarse(_elev, at.x + 12.0, at.y) - _coarse(_elev, at.x - 12.0, at.y),
				_coarse(_elev, at.x, at.y + 12.0) - _coarse(_elev, at.x, at.y - 12.0)).length() / 24.0
			var cost := 1.0 + pow(rise / 0.16, 3.0) + 5.0 * absf(_noise[1].get_noise_2d(at.x, at.y))
			var past := INF
			for s in _river_bucket[_bucket_of(at.x, at.y)]:
				var a := _river_a[s]
				var b := _river_b[s]
				var near := Geometry2D.get_closest_point_to_segment(at, Vector2(a.x, a.y), Vector2(b.x, b.y))
				past = minf(past, at.distance_to(near) - maxf(a.z, b.z))
			# Wade a brook where it is narrow, never a lake.
			cost += 5.0 * (1.0 - smoothstep(0.0, 14.0, past)) + (400.0 if past < -7.0 else 0.0)
			if in_citadel(at.x, at.y, 14.0) or HALF - maxf(absf(at.x), absf(at.y)) < 40.0:
				cost += 400.0
			routes.set_point_weight_scale(Vector2i(i, j), minf(cost, 900.0))
	for trail in TRAILS:
		_walk(routes, trail[0], trail[1], get_biome(trail[0]).center, get_biome(trail[1]).center)
	for stone in WAYSTONES:
		_walk(routes, stone.biome, stone.id, get_biome(stone.biome).center, stone.at)
	# From the hub over the forecourt to the citadel's gate.
	var hub: Vector2 = BIOMES[1].center
	_tread("citadel_massif", "citadel_gate", PackedVector2Array([hub, CITADEL_AT + (hub - CITADEL_AT).normalized() * (CITADEL_HALF + 4.0)]))


static func _route_point(cell: Vector2i) -> Vector2:
	return (Vector2(cell) + Vector2(0.5, 0.5)) * ROUTE_CELL - Vector2(HALF, HALF)


static func _walk(routes: AStarGrid2D, from: String, to: String, start: Vector2, finish: Vector2) -> void:
	var a := Vector2i(((start + Vector2(HALF, HALF)) / ROUTE_CELL).floor())
	var b := Vector2i(((finish + Vector2(HALF, HALF)) / ROUTE_CELL).floor())
	var line := PackedVector2Array([start])
	var cells := routes.get_id_path(a, b)
	for k in range(1, cells.size() - 1):
		var at := _route_point(cells[k])
		# The same nudge for everyone who comes by, so shared stretches stay shared.
		line.append(at + Vector2(_noise[4].get_noise_2d(at.x, at.y), _noise[4].get_noise_2d(at.y, at.x + 500.0)) * 13.0)
		# Later paths like to share a trodden one.
		routes.set_point_weight_scale(cells[k], maxf(routes.get_point_weight_scale(cells[k]) * 0.6, 1.0))
	line.append(finish)
	# Two rounds of cutting corners make the grid's zigzag a winding line.
	for round_ in 2:
		var soft := PackedVector2Array([line[0]])
		for k in line.size() - 1:
			soft.append(line[k].lerp(line[k + 1], 0.25))
			soft.append(line[k].lerp(line[k + 1], 0.75))
		soft.append(line[-1])
		line = soft
	_tread(from, to, line)


static func _tread(from: String, to: String, line: PackedVector2Array) -> void:
	for k in line.size() - 1:
		if line[k].distance_squared_to(line[k + 1]) < 0.0001:
			continue
		_file(_path_bucket, _path_a.size(), line[k], line[k + 1], PATH_REACH)
		_path_a.append(line[k])
		_path_b.append(line[k + 1])
	_paths.append({"from": from, "to": to, "line": line})


static func _fine_row(j: int) -> Array:
	var tops := PackedFloat32Array()
	var wets := PackedFloat32Array()
	var worns := PackedFloat32Array()
	var owners := PackedInt32Array()
	var z := j * CELL - HALF
	# Shared arrays and noises are fetched once a row: cores that keep reaching for the same
	# ones wait on each other.
	var elev := _elev
	var rolls := _roll
	var ridges := _ridge
	var rocks := _rock
	var hills := _noise[0]
	var hummocks := _noise[1]
	var ridge_line := _noise[2]
	var ridge_gate := _noise[3]
	var crags := _noise[4]
	var path_a := _path_a
	var path_b := _path_b
	var river_a := _river_a
	var river_b := _river_b
	var nearest_paths := PackedInt32Array()
	var nearest_rivers := PackedInt32Array()
	var held := -1
	var gz := minf(z + HALF, SPAN - 0.01) / COARSE
	var row := int(gz) * COARSE_SIDE
	var v := gz - int(gz)
	var pads: Array[Vector4] = []
	for pad in _pads:
		if absf(z - pad.y) < pad.z + PAD_REACH:
			pads.append(pad)
	for i in SIDE:
		var x := i * CELL - HALF
		var at := Vector2(x, z)
		var gx := minf(x + HALF, SPAN - 0.01) / COARSE
		var k := row + int(gx)
		var u := gx - int(gx)
		var m := k + COARSE_SIDE
		var lie := lerpf(lerpf(elev[k], elev[k + 1], u), lerpf(elev[m], elev[m + 1], u), v)
		var rock := lerpf(lerpf(rocks[k], rocks[k + 1], u), lerpf(rocks[m], rocks[m + 1], u), v)
		var swell := hills.get_noise_2d(x, z) * lerpf(lerpf(rolls[k], rolls[k + 1], u), lerpf(rolls[m], rolls[m + 1], u), v)
		var h := lie + swell + hummocks.get_noise_2d(x, z) * 1.5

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

		var bucket := _bucket_of(x, z)
		if bucket != held:
			held = bucket
			nearest_paths = _path_bucket[bucket]
			nearest_rivers = _river_bucket[bucket]
		# Paths take the easy line: they follow the lie of the land and cut through what stands on it.
		var away := INF
		for s in nearest_paths:
			var from := path_a[s]
			var run := path_b[s] - from
			away = minf(away, at.distance_squared_to(from + run * clampf((at - from).dot(run) / run.length_squared(), 0.0, 1.0)))
		away = sqrt(away)
		var worn := 1.0 - smoothstep(PATH_HALF - 0.4, PATH_HALF + 2.0, away)
		if away < PATH_REACH:
			var tread := lie + swell * 0.3
			h = lerpf(tread, h, smoothstep(PATH_HALF, PATH_HALF + clampf(absf(h - tread) * 2.0, 5.0, PATH_REACH - PATH_HALF), away))

		var past := INF
		var level := 0.0
		var half := 1.0
		var owner := -1
		for s in nearest_rivers:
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
		if past < RIVER_REACH:
			var bank := level + BANK
			if past >= 0.0:
				h = lerpf(bank, h, smoothstep(0.0, clampf(absf(h - bank) * 3.2, 14.0, RIVER_REACH), past))
			else:
				h = bank - (BANK + minf(half * 0.3, 2.6)) * minf(-past / minf(half * 0.9, 9.0), 1.0)
				h = maxf(h, lerpf(h, level - FORD, worn))

		for pad in pads:
			var out := at.distance_to(Vector2(pad.x, pad.y)) - pad.z
			if out < PAD_REACH:
				h = lerpf(pad.w, h, smoothstep(0.0, clampf(absf(h - pad.w) * 3.4, 6.0, PAD_REACH), out))
		tops.append(h)
		wets.append(level if past < 3.0 else NO_WATER)
		worns.append(worn)
		owners.append(owner)
	return [tops, wets, worns, owners]


## Posts along every path, now on one side and now on the other, none in the water, none
## crowding another where paths run together.
static func _hang_lanterns() -> void:
	for k in CHUNKS * CHUNKS:
		_lanterns.append([])
	for path in _paths:
		var line: PackedVector2Array = path.line
		var walked := LANTERN_EVERY * 0.5
		var side := 1.0
		for k in line.size() - 1:
			var run := line[k + 1] - line[k]
			var length := run.length()
			while walked < length:
				var along := run / length
				var at := line[k] + along * walked + along.orthogonal() * side * (PATH_HALF + 0.9)
				walked += LANTERN_EVERY
				if water_height_at(at.x, at.y) > NO_WATER or in_citadel(at.x, at.y, 1.0) or slope_at(at.x, at.y) > 0.6:
					continue
				var chunk := chunk_of(at.x, at.y)
				if _is_crowded(chunk, at):
					continue
				# The lamp hangs from the post's +X arm, out over the path.
				var inward := -along.orthogonal() * side
				_lanterns[chunk.y * CHUNKS + chunk.x].append(Vector4(at.x, height_at(at.x, at.y), at.y, -inward.angle()))
				side = -side
			walked -= length


static func _is_crowded(chunk: Vector2i, at: Vector2) -> bool:
	for j in range(maxi(chunk.y - 1, 0), mini(chunk.y + 1, CHUNKS - 1) + 1):
		for i in range(maxi(chunk.x - 1, 0), mini(chunk.x + 1, CHUNKS - 1) + 1):
			for post: Vector4 in _lanterns[j * CHUNKS + i]:
				if Vector2(post.x, post.z).distance_to(at) < 15.0:
					return true
	return false
