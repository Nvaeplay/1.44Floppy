extends RefCounted
## The shape of the cozy world: one 44 m island basin holding four small pockets.
## Pure numbers, no nodes. The builder draws from the same functions the wizard walks on,
## so what you see, what you stand on and what a ray hits agree.
##
## +X is east, +Z is south. The pockets form a ring:
##   sanctuary (SE) - citadel (NE) - root_hollow (NW) - waystone_cove (SW) - sanctuary
## A boardwalk and stair in the far east close a second, smaller loop.

const Island := preload("res://diorama/scripts/island_layout.gd")

const HALF := 22.0
## Ground is stored on this grid and read back over the very triangles that are drawn.
const CELL := 0.25
const SIDE := 177

const UPPER_LEVEL := 0.2
const LOWER_LEVEL := -1.6
const FEEDER_LEVEL := 4.4
## get_water_height() where there is no water near.
const NO_WATER := -100.0
## Deeper than this the wizard will not wade.
const WADE := 0.35
## Rise over run of 42 degrees.
const MAX_SLOPE := 0.9

## The wizard stays this far inside the island's edge.
const RIM_KEEP := 2.6
const RIM_FOOT := 3.2
const RIM_CREST := 1.6
const ABYSS := -7.0

const REGIONS: Array[Dictionary] = [
	{
		"id": "sanctuary",
		"name": "Moonlit Bridge & Overlook",
		"subtitle": "Where the lantern keeps its long watch",
		"center": Vector2(6.0, 8.0),
		"radius": 10.0,
		"warp_pos": Vector3(10.0, 0.4, 12.0),
		"warp_yaw": PI * 0.25,
		"neighbors": ["citadel", "waystone_cove"] as Array[String],
		"accent": Color("ffb040"),
	},
	{
		"id": "citadel",
		"name": "Castle Cloister & Keep Terrace",
		"subtitle": "Every window lit, nobody home",
		"center": Vector2(8.0, -9.0),
		"radius": 10.0,
		"warp_pos": Vector3(8.0, 2.0, -5.4),
		"warp_yaw": 0.0,
		"neighbors": ["sanctuary", "root_hollow"] as Array[String],
		"accent": Color("b48cff"),
	},
	{
		"id": "root_hollow",
		"name": "Whispering Root-Hollow",
		"subtitle": "Something small is counting coins",
		"center": Vector2(-9.5, -8.0),
		"radius": 10.0,
		"warp_pos": Vector3(-6.0, 1.2, -9.0),
		"warp_yaw": PI * 0.5,
		"neighbors": ["citadel", "waystone_cove"] as Array[String],
		"accent": Color("ee6bff"),
	},
	{
		"id": "waystone_cove",
		"name": "Sunken Waystone Cove",
		"subtitle": "The way out hums under the cliff",
		"center": Vector2(-9.5, 9.0),
		"radius": 10.0,
		"warp_pos": Vector3(-6.0, 0.3, 10.6),
		"warp_yaw": PI * 0.5,
		"neighbors": ["root_hollow", "sanctuary"] as Array[String],
		"accent": Color("3fd0ff"),
	},
]

## Water courses: x, z, half width at each bend. Banks climb steeply from the edge.
const UPPER_RIVER: Array[Vector3] = [
	Vector3(-1.6, -16.6, 1.7), Vector3(-1.2, -13.5, 1.6), Vector3(-1.6, -9.5, 1.7), Vector3(-1.4, -6.2, 1.6),
]
const EAST_RIVER: Array[Vector3] = [
	Vector3(-1.2, -2.7, 1.7), Vector3(-1.0, -0.6, 2.4), Vector3(1.8, 1.4, 2.0), Vector3(4.25, 2.95, 1.9),
	Vector3(7.5, 4.1, 2.1), Vector3(11.0, 4.7, 2.0), Vector3(14.5, 4.6, 1.9), Vector3(18.5, 4.2, 1.7),
	Vector3(23.0, 4.0, 1.6),
]
const SOUTH_RIVER: Array[Vector3] = [
	Vector3(-1.0, -0.6, 2.4), Vector3(-0.9, 4.0, 1.9), Vector3(-0.2, 8.0, 1.8), Vector3(0.0, 10.5, 1.8),
	Vector3(-1.4, 13.5, 2.1), Vector3(-2.2, 15.4, 2.9), Vector3(-1.6, 18.5, 1.5), Vector3(-1.2, 23.0, 1.4),
]
const COVE_POOL: Array[Vector3] = [Vector3(-2.2, 15.4, 2.9), Vector3(-4.3, 15.2, 2.9)]
## Two brooks drop through notches in the north rim.
const WEST_BROOK: Array[Vector3] = [Vector3(-2.5, -19.2, 0.45), Vector3(-2.7, -23.0, 0.45)]
const EAST_BROOK: Array[Vector3] = [Vector3(-0.7, -19.2, 0.45), Vector3(-0.4, -23.0, 0.45)]
## The upper river slips over a stone lip here, down to the basin.
const CASCADE_LIP_Z := -4.75
const CASCADE_FOOT_Z := -4.1
## The lower water leaves the island here.
const OUTFALL := 20.4

## Everything raised that one walks on. `half` is built, `walk` is where feet may go,
## heights hold a little past `half` so a wizard at the kerb still reads the deck.
const DECKS: Array[Dictionary] = [
	{"id": "bridge", "kind": "bridge", "from": Vector3(2.641, 0.4, 5.988), "to": Vector3(5.960, 0.75, -0.254),
		"half": 1.24, "walk": 0.85},
	{"id": "south_stair", "kind": "stair", "from": Vector3(6.3, 0.75, -1.2), "to": Vector3(7.1, 2.0, -4.2),
		"half": 1.25, "walk": 0.95},
	{"id": "west_stair", "kind": "stair", "from": Vector3(1.5, 1.5, -9.5), "to": Vector3(3.5, 2.0, -9.5),
		"half": 1.25, "walk": 0.95},
	{"id": "crossing", "kind": "causeway", "from": Vector3(1.2, 1.5, -9.5), "to": Vector3(-4.4, 1.2, -9.5),
		"half": 1.25, "walk": 0.9, "arch": 0.22},
	{"id": "causeway", "kind": "causeway", "from": Vector3(3.3, 0.4, 10.3), "to": Vector3(-3.3, 0.3, 10.7),
		"half": 1.25, "walk": 0.9, "arch": 0.12},
	{"id": "east_boardwalk", "kind": "boardwalk", "from": Vector3(14.5, 0.55, 7.6), "to": Vector3(14.5, 0.55, 1.6),
		"half": 1.35, "walk": 0.95},
	{"id": "east_stair", "kind": "stair", "from": Vector3(13.8, 0.75, -1.2), "to": Vector3(13.0, 2.0, -4.2),
		"half": 1.15, "walk": 0.85},
	{"id": "pier", "kind": "boardwalk", "from": Vector3(-8.1, 0.3, 15.2), "to": Vector3(-2.1, 0.3, 15.2),
		"half": 1.35, "walk": 0.95, "open_end": true},
]

## Level spots: x, z, radius, height. They fade into the land over PAD_FADE.
const PADS: Array[Vector4] = [
	Vector4(2.5, 6.3, 1.0, 0.4), Vector4(6.1, -0.7, 1.0, 0.75), Vector4(7.1, -4.9, 1.3, 2.0),
	Vector4(3.9, -9.5, 1.3, 2.0), Vector4(1.3, -9.5, 0.9, 1.5), Vector4(-5.0, -9.5, 1.3, 1.2),
	Vector4(3.8, 10.2, 1.3, 0.4), Vector4(-3.9, 10.7, 1.3, 0.3), Vector4(14.5, 8.2, 1.3, 0.55),
	Vector4(14.5, 1.1, 1.3, 0.55), Vector4(13.9, -0.7, 0.9, 0.75), Vector4(12.9, -4.9, 1.2, 2.0),
	Vector4(-8.7, 15.2, 1.2, 0.3), Vector4(10.0, 12.0, 1.2, 0.4), Vector4(8.0, -9.0, 5.0, 2.0),
	Vector4(-6.0, -9.0, 1.2, 1.2), Vector4(-6.0, 10.6, 1.2, 0.3), Vector4(8.0, 8.8, 3.0, 0.4),
	Vector4(-9.5, -8.0, 2.6, 1.2), Vector4(-9.5, 9.0, 2.6, 0.3), Vector4(-7.6, -6.1, 1.3, 1.2),
	Vector4(-7.1, 7.9, 1.3, 0.3), Vector4(9.0, -13.2, 4.2, 2.0), Vector4(-14.6, 6.4, 2.6, 0.3),
	Vector4(-13.4, 14.0, 2.6, 0.3),
]
const PAD_FADE := 1.1

## Rocky knolls that pinch the pockets apart: x, z, radius, rise.
const KNOLLS: Array[Vector4] = [
	Vector4(-5.2, 0.4, 2.3, 2.3), Vector4(-16.8, 0.6, 3.4, 3.0), Vector4(18.2, -1.4, 2.4, 1.7),
	Vector4(-7.0, -16.6, 2.4, 1.8), Vector4(-16.2, 11.0, 1.9, 1.9),
]

## Worn paths: a line and its half width.
const ROADS: Array[Dictionary] = [
	{"half": 1.1, "line": [Vector2(2.6, 6.0), Vector2(4.6, 8.0), Vector2(8.0, 9.2), Vector2(10.0, 12.0)]},
	{"half": 1.0, "line": [Vector2(3.3, 10.3), Vector2(5.4, 9.9), Vector2(8.0, 9.2)]},
	{"half": 0.8, "line": [Vector2(8.0, 9.2), Vector2(12.0, 9.4), Vector2(14.5, 7.8)]},
	{"half": 1.0, "line": [Vector2(5.96, -0.25), Vector2(6.3, -1.2)]},
	{"half": 0.7, "line": [Vector2(6.1, -0.5), Vector2(10.0, -0.3), Vector2(13.8, -0.8), Vector2(14.5, 1.4)]},
	{"half": 1.3, "line": [Vector2(7.1, -4.2), Vector2(7.8, -7.0), Vector2(8.2, -10.8)]},
	{"half": 1.0, "line": [Vector2(3.5, -9.5), Vector2(6.0, -8.8), Vector2(7.8, -8.0)]},
	{"half": 0.8, "line": [Vector2(13.0, -4.2), Vector2(11.4, -7.0), Vector2(8.6, -8.0)]},
	{"half": 0.9, "line": [Vector2(-4.4, -9.5), Vector2(-7.0, -8.8), Vector2(-9.5, -7.6), Vector2(-10.9, -4.0),
		Vector2(-10.5, 1.5), Vector2(-9.7, 5.5), Vector2(-9.5, 9.0)]},
	{"half": 1.0, "line": [Vector2(-3.3, 10.7), Vector2(-6.5, 10.4), Vector2(-9.5, 9.4), Vector2(-12.0, 12.2),
		Vector2(-13.4, 14.0)]},
	{"half": 0.8, "line": [Vector2(-10.6, 10.6), Vector2(-9.6, 13.4), Vector2(-8.1, 15.2)]},
]

static var _heights := PackedFloat32Array()
static var _noise: FastNoiseLite


## Height of whatever one stands on: deck, stair, or ground.
static func get_ground_height(x: float, z: float) -> float:
	var deck := deck_height(x, z)
	return terrain_height(x, z) if is_nan(deck) else deck


## Can feet be here? Things standing on the ground are not its business.
static func is_walkable(x: float, z: float) -> bool:
	if edge_distance(x, z) < RIM_KEEP:
		return false
	var off_side := false
	for deck in DECKS:
		var at := on_deck(deck, x, z)
		if at.x < 0.0 or at.x > 1.0 or absf(at.y) > deck.half:
			continue
		if absf(at.y) <= deck.walk and not (deck.has("open_end") and at.x > 0.95):
			return true
		off_side = true
	if off_side:
		return false
	if get_water_height(x, z) - terrain_height(x, z) > WADE:
		return false
	return slope_at(x, z) <= MAX_SLOPE


## The pocket whose middle is nearest.
static func get_region_at(x: float, z: float) -> Dictionary:
	var best := REGIONS[0]
	for region in REGIONS:
		if region.center.distance_squared_to(Vector2(x, z)) < best.center.distance_squared_to(Vector2(x, z)):
			best = region
	return best


## Empty for an id nobody knows.
static func get_region(id: String) -> Dictionary:
	for region in REGIONS:
		if region.id == id:
			return region
	return {}


## Level of the river, basin or cove here, or NO_WATER away from them.
static func get_water_height(x: float, z: float) -> float:
	if edge_distance(x, z) < 0.0:
		return NO_WATER
	var upper := _course(UPPER_RIVER, x, z).x
	var lower := lower_shore(x, z)
	if z < CASCADE_LIP_Z and upper < 0.4:
		return UPPER_LEVEL
	if z >= CASCADE_LIP_Z and z < CASCADE_FOOT_Z and absf(x + 1.35) < 1.9:
		return lerpf(UPPER_LEVEL, LOWER_LEVEL, (z - CASCADE_LIP_Z) / (CASCADE_FOOT_Z - CASCADE_LIP_Z))
	return LOWER_LEVEL if lower < 0.4 else NO_WATER


## Standing here would wet one's feet. False on bridges, stairs and piers.
static func is_in_water(x: float, z: float) -> bool:
	return get_water_height(x, z) > get_ground_height(x, z) + 0.02


## Bare ground under any deck.
static func terrain_height(x: float, z: float) -> float:
	if _heights.is_empty():
		_bake()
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


## The stored grid, SIDE by SIDE, west to east and then north to south.
static func heights() -> PackedFloat32Array:
	if _heights.is_empty():
		_bake()
	return _heights


## Rise over run of the bare ground.
static func slope_at(x: float, z: float) -> float:
	return Vector2(terrain_height(x + CELL, z) - terrain_height(x - CELL, z),
		terrain_height(x, z + CELL) - terrain_height(x, z - CELL)).length() / (2.0 * CELL)


## Metres inside the island's edge; negative beyond it.
static func edge_distance(x: float, z: float) -> float:
	var around := atan2(z, x)
	# The edge wanders, but lies still where the water leaves east and south.
	var calm := smoothstep(2.0, 5.0, absf(z - 4.0)) if x > 0.0 else 1.0
	calm *= smoothstep(2.0, 5.0, absf(x + 1.3)) if z > 0.0 else 1.0
	var wobble := (0.55 * sin(around * 5.0 + 1.0) + 0.35 * sin(around * 11.0 + 2.6)) * calm
	const ROUND := 6.5
	var q := Vector2(absf(x), absf(z)) - Vector2.ONE * (20.9 - ROUND)
	return ROUND + wobble - q.max(Vector2.ZERO).length() - minf(maxf(q.x, q.y), 0.0)


## Place on a deck: x is the share of its length, y metres to the side.
static func on_deck(deck: Dictionary, x: float, z: float) -> Vector2:
	var from := Vector2(deck.from.x, deck.from.z)
	var way := Vector2(deck.to.x, deck.to.z) - from
	var at := Vector2(x, z) - from
	return Vector2(at.dot(way) / way.length_squared(), at.dot(way.orthogonal().normalized()))


## Height along a deck, by share of its length.
static func deck_profile(deck: Dictionary, t: float) -> float:
	if deck.kind == "bridge":
		return deck.from.y + Island.bridge_height(lerpf(Island.BRIDGE_U0, Island.BRIDGE_U1, t))
	var arch: float = deck.get("arch", 0.0)
	return lerpf(deck.from.y, deck.to.y, t) + arch * sin(clampf(t, 0.0, 1.0) * PI)


## Height of the deck here, or NAN where there is none.
static func deck_height(x: float, z: float) -> float:
	var best := NAN
	for deck in DECKS:
		var at := on_deck(deck, x, z)
		if at.x < 0.0 or at.x > 1.0 or absf(at.y) > deck.half:
			continue
		var y := deck_profile(deck, at.x)
		if is_nan(best) or y > best:
			best = y
	return best


static func get_deck(id: String) -> Dictionary:
	for deck in DECKS:
		if deck.id == id:
			return deck
	return {}


## Metres past the bank of the lower water, negative inside.
static func lower_shore(x: float, z: float) -> float:
	return minf(minf(_course(EAST_RIVER, x, z).x, _course(SOUTH_RIVER, x, z).x), _course(COVE_POOL, x, z).x)


## How a water course lies here: x metres past the bank (negative inside), y metres
## downstream, z and w the way it runs.
static func _course(line: Array[Vector3], x: float, z: float) -> Vector4:
	var best := Vector4(INF, 0.0, 0.0, 0.0)
	var run := 0.0
	for k in line.size() - 1:
		var ax := line[k].x
		var az := line[k].y
		var wx := line[k + 1].x - ax
		var wz := line[k + 1].y - az
		var long := sqrt(wx * wx + wz * wz)
		var t := clampf(((x - ax) * wx + (z - az) * wz) / (long * long), 0.0, 1.0)
		var dx := x - ax - wx * t
		var dz := z - az - wz * t
		var past := sqrt(dx * dx + dz * dz) - lerpf(line[k].z, line[k + 1].z, t)
		if past < best.x:
			best = Vector4(past, run + long * t, wx / long, wz / long)
		run += long
	return best


## 1 in the middle of a worn path, 0 off it.
static func road_weight(x: float, z: float) -> float:
	var at := Vector2(x, z)
	var weight := 0.0
	for road in ROADS:
		var line: Array = road.line
		for k in line.size() - 1:
			var near := Geometry2D.get_closest_point_to_segment(at, line[k], line[k + 1])
			weight = maxf(weight, 1.0 - smoothstep(road.half * 0.75, road.half * 1.35, at.distance_to(near)))
	return weight


static func _bake() -> void:
	_noise = FastNoiseLite.new()
	_noise.seed = 1442
	_noise.frequency = 0.16
	var grid := PackedFloat32Array()
	grid.resize(SIDE * SIDE)
	for j in SIDE:
		for i in SIDE:
			grid[j * SIDE + i] = _shape(i * CELL - HALF, j * CELL - HALF)
	_heights = grid


static func _shape(x: float, z: float) -> float:
	var edge := edge_distance(x, z)
	if edge < -0.4:
		return ABYSS

	var y := _land(x, z)
	var grain := _noise.get_noise_2d(x, z)
	var pad_share := 0.0
	var pad_sum := 0.0
	var pad_y := 0.0
	for pad in PADS:
		var share := 1.0 - smoothstep(pad.z, pad.z + PAD_FADE, Vector2(x - pad.x, z - pad.y).length())
		pad_share = maxf(pad_share, share)
		pad_sum += share
		pad_y += share * pad.w
	y += grain * 0.10
	for knoll in KNOLLS:
		var share := 1.0 - smoothstep(knoll.z * 0.45, knoll.z, Vector2(x - knoll.x, z - knoll.y).length() + grain * 0.6)
		y += share * knoll.w * (1.0 + grain * 0.5)
	if pad_sum > 0.0:
		y = lerpf(y, pad_y / pad_sum, pad_share)

	# The rim stands tall behind the north and west, and low where the camera looks in.
	var behind := smoothstep(-0.05, 0.75, maxf(-x, -z) / maxf(maxf(absf(x), absf(z)), 0.001))
	var wall := lerpf(1.1, 4.9, behind) * (1.0 + grain * 0.45)
	y += wall * (1.0 - smoothstep(RIM_CREST, RIM_FOOT, edge + grain * 0.35))

	for deck in DECKS:
		if deck.kind != "stair":
			continue
		var at := on_deck(deck, x, z)
		if at.x > -0.05 and at.x < 1.0 and absf(at.y) < deck.half + 0.15:
			y = minf(y, deck_profile(deck, at.x) - 0.15)

	# Banks are cut last, so nothing fills the water.
	var steep := lerpf(2.2, 7.0, smoothstep(-15.0, -16.8, z))
	y = minf(y, _bed(_course(UPPER_RIVER, x, z).x, UPPER_LEVEL, steep, 0.9))
	y = minf(y, _bed(lower_shore(x, z), LOWER_LEVEL, 2.2, 1.2))
	if z < -17.0:
		var brook := minf(_course(WEST_BROOK, x, z).x, _course(EAST_BROOK, x, z).x)
		y = minf(y, _bed(brook, FEEDER_LEVEL, 2.4, 0.3))
	return lerpf(y, ABYSS, 1.0 - smoothstep(-0.4, 0.8, edge))


static func _bed(past: float, level: float, steep: float, deep: float) -> float:
	return level + (past * steep if past > 0.0 else maxf(past * 1.3, -deep))


## The four floors before pads, rocks and water.
static func _land(x: float, z: float) -> float:
	var west := lerpf(1.2, 0.3, smoothstep(-2.5, 4.0, z))
	var shelf := lerpf(0.75, 1.5, smoothstep(-4.0, -8.0, z))
	# The terrace edge bulges and bites a little, so it reads as rock.
	var terrace := smoothstep(-2.6, -3.7, z + 0.3 * sin(x * 0.9 + 0.4)) * smoothstep(1.7, 2.9, x + 0.3 * sin(z * 1.1))
	var north := lerpf(shelf, 2.0, terrace)
	var river := 4.4
	for k in EAST_RIVER.size() - 1:
		if x >= EAST_RIVER[k].x and x <= EAST_RIVER[k + 1].x:
			river = remap(x, EAST_RIVER[k].x, EAST_RIVER[k + 1].x, EAST_RIVER[k].y, EAST_RIVER[k + 1].y)
	var east := lerpf(north, 0.4, smoothstep(-1.2, 1.2, z - river))
	return lerpf(west, east, smoothstep(-2.3, -0.3, x))
