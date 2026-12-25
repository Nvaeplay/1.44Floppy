extends RefCounted
## Where everything in the province stands. Mirrors docs/PROVINCE_ARCHITECTURE.md; the
## terrain, the water, the kits and the tests all read their coordinates from here.
## +X is east, +Z is south, and one unit is a metre.

const SIZE := 640.0
const HALF := SIZE * 0.5
const CHUNKS := 10
const CHUNK_SIZE := 64.0
## Grid step of the terrain mesh.
const CELL := 4.0

## `flat_r` is dead level at `pad_y` and blends out by `blend_r`. The name banner shows
## within `zone_r`.
const POIS: Array[Dictionary] = [
	{"id": "grand_citadel", "name": "Grand Citadel", "quadrant": "Center", "risk": "Epic",
		"center": Vector2(0, 0), "pad_y": 10.0, "flat_r": 46.0, "blend_r": 56.0, "zone_r": 60.0},
	{"id": "crystal_quarry", "name": "Crystal Quarry", "quadrant": "Center-W", "risk": "Rare",
		"center": Vector2(-96, 22), "pad_y": 7.0, "flat_r": 26.0, "blend_r": 42.0, "zone_r": 42.0},
	{"id": "north_relay", "name": "North Relay Obelisk", "quadrant": "Center-N", "risk": "Rare",
		"center": Vector2(16, -118), "pad_y": 12.0, "flat_r": 20.0, "blend_r": 38.0, "zone_r": 36.0},
	{"id": "gnarled_jungle", "name": "Gnarled Violet Jungle", "quadrant": "NW", "risk": "Legendary",
		"center": Vector2(-178, -162), "pad_y": 11.0, "flat_r": 40.0, "blend_r": 58.0, "zone_r": 62.0},
	{"id": "thornhold_camp", "name": "Thornhold Camp", "quadrant": "NW", "risk": "Legendary",
		"center": Vector2(-118, -196), "pad_y": 11.5, "flat_r": 24.0, "blend_r": 38.0, "zone_r": 38.0},
	{"id": "fallen_monolith", "name": "Fallen Monolith Wreck", "quadrant": "Far NW", "risk": "Legendary",
		"center": Vector2(-236, -226), "pad_y": 12.5, "flat_r": 32.0, "blend_r": 48.0, "zone_r": 50.0},
	{"id": "waterfall_sanctum", "name": "Waterfall Sanctum", "quadrant": "N/NE", "risk": "Uncommon",
		"center": Vector2(96, -196), "pad_y": 10.5, "flat_r": 26.0, "blend_r": 42.0, "zone_r": 42.0},
	{"id": "plumwood_camp", "name": "Plumwood Camp", "quadrant": "NE", "risk": "Common",
		"center": Vector2(188, -158), "pad_y": 8.5, "flat_r": 24.0, "blend_r": 40.0, "zone_r": 40.0},
	{"id": "astral_spire", "name": "Astral Signal Spire", "quadrant": "Far NE", "risk": "Rare",
		"center": Vector2(228, -68), "pad_y": 15.0, "flat_r": 24.0, "blend_r": 44.0, "zone_r": 40.0},
	{"id": "amethyst_pools", "name": "Amethyst Rock Pools", "quadrant": "East", "risk": "Uncommon",
		"center": Vector2(214, 34), "pad_y": 5.0, "flat_r": 26.0, "blend_r": 44.0, "zone_r": 42.0},
	{"id": "sanctuary_overlook", "name": "Sanctuary Overlook", "quadrant": "NE-Central", "risk": "Common",
		"center": Vector2(148, -96), "pad_y": 9.5, "flat_r": 22.0, "blend_r": 38.0, "zone_r": 38.0},
	{"id": "blightmire", "name": "Blightmire Swamp", "quadrant": "SW", "risk": "Uncommon",
		"center": Vector2(-172, 138), "pad_y": 2.6, "flat_r": 42.0, "blend_r": 62.0, "zone_r": 60.0},
	{"id": "stilt_coven", "name": "Stilt-Coven Camp", "quadrant": "SW", "risk": "Rare",
		"center": Vector2(-148, 178), "pad_y": 3.1, "flat_r": 26.0, "blend_r": 40.0, "zone_r": 38.0},
	{"id": "sunken_mine", "name": "Sunken Crystal Mine", "quadrant": "West", "risk": "Rare",
		"center": Vector2(-234, 42), "pad_y": 8.0, "flat_r": 24.0, "blend_r": 40.0, "zone_r": 40.0},
	{"id": "west_tithe", "name": "West Tithe Depot", "quadrant": "Far SW", "risk": "Uncommon",
		"center": Vector2(-228, 224), "pad_y": 5.5, "flat_r": 22.0, "blend_r": 38.0, "zone_r": 38.0},
	{"id": "arcane_collegium", "name": "Arcane Collegium", "quadrant": "South", "risk": "Epic",
		"center": Vector2(22, 198), "pad_y": 6.5, "flat_r": 34.0, "blend_r": 52.0, "zone_r": 52.0},
	{"id": "aqueduct_cisterns", "name": "Aqueduct Cisterns", "quadrant": "SE-Central", "risk": "Uncommon",
		"center": Vector2(114, 86), "pad_y": 6.0, "flat_r": 28.0, "blend_r": 42.0, "zone_r": 42.0},
	{"id": "alchemist_vault", "name": "Alchemist Vault", "quadrant": "SE", "risk": "Rare",
		"center": Vector2(186, 146), "pad_y": 6.5, "flat_r": 24.0, "blend_r": 40.0, "zone_r": 40.0},
	{"id": "leyline_forge", "name": "Leyline Forge", "quadrant": "S-Central", "risk": "Rare",
		"center": Vector2(-56, 132), "pad_y": 7.0, "flat_r": 24.0, "blend_r": 40.0, "zone_r": 40.0},
	{"id": "cobalt_lagoon", "name": "Cobalt Lagoon & South Relay", "quadrant": "Far SE", "risk": "Rare",
		"center": Vector2(168, 232), "pad_y": 2.5, "flat_r": 28.0, "blend_r": 44.0, "zone_r": 48.0},
]

const WAYSTONE_FLAT_R := 10.0
const WAYSTONE_BLEND_R := 24.0
## `yaw` is in radians, for rotation.y. It turns local -Z toward the road that arrives.
const WAYSTONES: Array[Dictionary] = [
	{"id": "waystone_nw", "name": "North Gorge Waystone", "pos": Vector3(-44, 11.5, -228), "yaw": -2.863},
	{"id": "waystone_ne", "name": "Eastern Falls Waystone", "pos": Vector3(248, 10.0, -148), "yaw": 1.286},
	{"id": "waystone_sw", "name": "Blightmire Ridge Waystone", "pos": Vector3(-244, 6.0, 166), "yaw": -2.944},
	{"id": "waystone_se", "name": "Cobalt Shore Waystone", "pos": Vector3(228, 3.0, 214), "yaw": 1.914},
	{"id": "waystone_center", "name": "Riverbank Waystone", "pos": Vector3(-68, 6.5, -68), "yaw": 2.712},
]

const BRIDGE_SPAN := 24.0
const BRIDGE_WIDTH := 5.0
const BRIDGE_ARCH_RISE := 1.35
## `center.y` is the deck height at both ends. The span runs along local +X.
const BRIDGES: Array[Dictionary] = [
	{"id": "west_citadel_bridge", "name": "West Citadel Bridge", "center": Vector3(-58, 7.8, 4),
		"yaw_deg": 0.0, "span": BRIDGE_SPAN, "width": BRIDGE_WIDTH, "arch_rise": BRIDGE_ARCH_RISE},
	{"id": "north_citadel_bridge", "name": "North Citadel Bridge", "center": Vector3(-10, 9.2, -64),
		"yaw_deg": 90.0, "span": BRIDGE_SPAN, "width": BRIDGE_WIDTH, "arch_rise": BRIDGE_ARCH_RISE},
	{"id": "east_citadel_bridge", "name": "East Citadel Bridge", "center": Vector3(62, 8.2, -12),
		"yaw_deg": 0.0, "span": BRIDGE_SPAN, "width": BRIDGE_WIDTH, "arch_rise": BRIDGE_ARCH_RISE},
	{"id": "south_collegium_bridge", "name": "South Collegium Bridge", "center": Vector3(66, 5.8, 104),
		"yaw_deg": 35.0, "span": BRIDGE_SPAN, "width": BRIDGE_WIDTH, "arch_rise": BRIDGE_ARCH_RISE},
]

const DEFAULT_SPAWN := "sanctuary_overlook"
## `yaw` in radians, facing along local -Z.
const WARPS: Array[Dictionary] = [
	{"key": KEY_F1, "id": "sanctuary_overlook", "name": "Sanctuary Overlook", "pos": Vector3(148, 9.5, -96), "yaw": 1.571},
	{"key": KEY_F2, "id": "grand_citadel", "name": "Grand Citadel Courtyard", "pos": Vector3(0, 10.0, 18), "yaw": 0.0},
	{"key": KEY_F3, "id": "gnarled_jungle", "name": "Gnarled Violet Jungle", "pos": Vector3(-158, 11.0, -158), "yaw": 0.785},
	{"key": KEY_F4, "id": "waterfall_sanctum", "name": "Waterfall Sanctum", "pos": Vector3(108, 10.5, -182), "yaw": 0.709},
	{"key": KEY_F5, "id": "stilt_coven", "name": "Stilt-Coven Camp", "pos": Vector3(-148, 3.1, 162), "yaw": 3.142},
	{"key": KEY_F6, "id": "arcane_collegium", "name": "Arcane Collegium", "pos": Vector3(46, 6.5, 188), "yaw": 1.966},
]

## Each road joins two places. A road that names a bridge stops at the near end of its deck.
const ROADS: Array[Dictionary] = [
	{"from": "sanctuary_overlook", "to": "east_citadel_bridge",
		"points": [Vector2(148, -96), Vector2(122, -66), Vector2(96, -30), Vector2(74, -12)]},
	{"from": "east_citadel_bridge", "to": "grand_citadel",
		"points": [Vector2(50, -12), Vector2(36, -12), Vector2(0, 0)]},
	{"from": "grand_citadel", "to": "west_citadel_bridge",
		"points": [Vector2(0, 0), Vector2(-32, 4), Vector2(-46, 4)]},
	{"from": "west_citadel_bridge", "to": "crystal_quarry",
		"points": [Vector2(-70, 4), Vector2(-80, 8), Vector2(-96, 22)]},
	{"from": "west_citadel_bridge", "to": "waystone_center",
		"points": [Vector2(-70, 4), Vector2(-80, -14), Vector2(-79, -44), Vector2(-68, -68)]},
	{"from": "crystal_quarry", "to": "sunken_mine",
		"points": [Vector2(-96, 22), Vector2(-130, 28), Vector2(-170, 34), Vector2(-205, 40), Vector2(-234, 42)]},
	{"from": "crystal_quarry", "to": "blightmire",
		"points": [Vector2(-96, 22), Vector2(-112, 60), Vector2(-130, 90), Vector2(-150, 110), Vector2(-172, 138)]},
	{"from": "blightmire", "to": "stilt_coven",
		"points": [Vector2(-172, 138), Vector2(-160, 158), Vector2(-148, 178)]},
	{"from": "stilt_coven", "to": "west_tithe",
		"points": [Vector2(-148, 178), Vector2(-180, 204), Vector2(-206, 216), Vector2(-228, 224)]},
	{"from": "west_tithe", "to": "waystone_sw",
		"points": [Vector2(-228, 224), Vector2(-238, 196), Vector2(-244, 166)]},
	{"from": "grand_citadel", "to": "north_citadel_bridge",
		"points": [Vector2(0, 0), Vector2(-10, -34), Vector2(-10, -52)]},
	{"from": "north_citadel_bridge", "to": "north_relay",
		"points": [Vector2(-10, -76), Vector2(-6, -92), Vector2(16, -118)]},
	{"from": "north_relay", "to": "thornhold_camp",
		"points": [Vector2(16, -118), Vector2(-6, -140), Vector2(-36, -170), Vector2(-70, -182), Vector2(-96, -192), Vector2(-118, -196)]},
	{"from": "north_relay", "to": "waystone_nw",
		"points": [Vector2(16, -118), Vector2(-6, -140), Vector2(-36, -170), Vector2(-36, -200), Vector2(-44, -228)]},
	{"from": "thornhold_camp", "to": "gnarled_jungle",
		"points": [Vector2(-118, -196), Vector2(-148, -182), Vector2(-178, -162)]},
	{"from": "gnarled_jungle", "to": "fallen_monolith",
		"points": [Vector2(-178, -162), Vector2(-206, -196), Vector2(-236, -226)]},
	{"from": "north_relay", "to": "waterfall_sanctum",
		"points": [Vector2(16, -118), Vector2(50, -160), Vector2(96, -196)]},
	{"from": "waterfall_sanctum", "to": "plumwood_camp",
		"points": [Vector2(96, -196), Vector2(142, -190), Vector2(188, -158)]},
	{"from": "plumwood_camp", "to": "waystone_ne",
		"points": [Vector2(188, -158), Vector2(220, -156), Vector2(248, -148)]},
	{"from": "plumwood_camp", "to": "astral_spire",
		"points": [Vector2(188, -158), Vector2(214, -116), Vector2(228, -68)]},
	{"from": "astral_spire", "to": "sanctuary_overlook",
		"points": [Vector2(228, -68), Vector2(190, -76), Vector2(148, -96)]},
	{"from": "astral_spire", "to": "amethyst_pools",
		"points": [Vector2(228, -68), Vector2(230, -20), Vector2(214, 34)]},
	{"from": "amethyst_pools", "to": "aqueduct_cisterns",
		"points": [Vector2(214, 34), Vector2(162, 62), Vector2(114, 86)]},
	{"from": "grand_citadel", "to": "leyline_forge",
		"points": [Vector2(0, 0), Vector2(0, 46), Vector2(0, 62), Vector2(-4, 88), Vector2(-16, 108), Vector2(-40, 122), Vector2(-56, 132)]},
	{"from": "leyline_forge", "to": "arcane_collegium",
		"points": [Vector2(-56, 132), Vector2(-30, 160), Vector2(22, 198)]},
	{"from": "leyline_forge", "to": "stilt_coven",
		"points": [Vector2(-56, 132), Vector2(-100, 160), Vector2(-148, 178)]},
	{"from": "arcane_collegium", "to": "south_collegium_bridge",
		"points": [Vector2(22, 198), Vector2(36, 160), Vector2(46, 128), Vector2(56.17, 110.88)]},
	{"from": "south_collegium_bridge", "to": "aqueduct_cisterns",
		"points": [Vector2(75.83, 97.12), Vector2(90, 90), Vector2(114, 86)]},
	{"from": "aqueduct_cisterns", "to": "alchemist_vault",
		"points": [Vector2(114, 86), Vector2(150, 112), Vector2(186, 146)]},
	{"from": "alchemist_vault", "to": "cobalt_lagoon",
		"points": [Vector2(186, 146), Vector2(180, 196), Vector2(168, 232)]},
	{"from": "cobalt_lagoon", "to": "waystone_se",
		"points": [Vector2(168, 232), Vector2(200, 224), Vector2(228, 214)]},
]

## Shallow stone crossings where a road meets water that no bridge spans.
const FORDS: Array[Dictionary] = [
	{"id": "moat_ford", "center": Vector2(-4, 88), "level": 2.0},
	{"id": "gorge_ford", "center": Vector2(-70, -182), "level": 6.0},
]

const LEVEL_UPPER := 6.0
const LEVEL_CENTRAL := 2.0
const LEVEL_LAGOON := -1.5
const LEVEL_BOG := 2.2
## The river drops a level where it crosses these z lines.
const UPPER_FALL := Vector2(-32, -112)
const LOWER_FALL := Vector2(88, 120)

## River centre lines as (x, z, half width), upstream first.
const RIVER_UPPER: Array[Vector3] = [Vector3(-210, -316, 8), Vector3(-186, -276, 7), Vector3(-150, -250, 6.5),
	Vector3(-110, -232, 6.5), Vector3(-90, -226, 6.5), Vector3(-76, -204, 6.5), Vector3(-66, -170, 6.5),
	Vector3(-44, -136, 7), Vector3(-32, -120, 8.5), Vector3(-32, -108, 9)]
const RIVER_HEAD: Array[Vector3] = [Vector3(-32, -114, 9), Vector3(-32, -104, 9), Vector3(-34, -92, 8.5), Vector3(-34, -82, 8)]
const RIVER_WEST: Array[Vector3] = [Vector3(-34, -82, 8), Vector3(-44, -60, 7), Vector3(-56, -30, 7), Vector3(-58, -8, 7),
	Vector3(-58, 4, 7), Vector3(-58, 16, 7), Vector3(-55, 40, 7), Vector3(-42, 68, 7.5), Vector3(-22, 84, 7),
	Vector3(0, 88, 7), Vector3(18, 82, 10), Vector3(42, 68, 22)]
const RIVER_EAST: Array[Vector3] = [Vector3(-34, -82, 8), Vector3(-24, -69, 7), Vector3(-10, -64, 7), Vector3(8, -63, 7),
	Vector3(34, -58, 7), Vector3(54, -38, 7), Vector3(62, -12, 7), Vector3(64, 14, 7), Vector3(58, 42, 10), Vector3(42, 68, 22)]
const RIVER_OUTFLOW: Array[Vector3] = [Vector3(42, 68, 22), Vector3(59, 94, 8), Vector3(66, 104, 7), Vector3(71, 110, 7),
	Vector3(79, 112, 7), Vector3(86, 115, 8), Vector3(88, 124, 8)]
const LAGOON: Array[Vector3] = [Vector3(88, 118, 9), Vector3(90, 132, 11), Vector3(100, 152, 16), Vector3(116, 178, 20),
	Vector3(124, 206, 20), Vector3(120, 236, 15), Vector3(132, 268, 15), Vector3(172, 294, 24), Vector3(224, 278, 26),
	Vector3(256, 290, 28), Vector3(290, 314, 28)]


## The POI whose zone holds this spot, or an empty dictionary. Where zones overlap, the
## one whose middle is relatively closer wins.
static func get_poi_at(x: float, z: float) -> Dictionary:
	var best := {}
	var nearest := 1.0
	for p in POIS:
		var reach: float = Vector2(x, z).distance_to(p.center) / p.zone_r
		if reach <= nearest:
			nearest = reach
			best = p
	return best


static func get_poi(id: String) -> Dictionary:
	for p in POIS:
		if p.id == id:
			return p
	return {}


## Both ends of a bridge deck, the end toward local -X first.
static func bridge_ends(bridge: Dictionary) -> Array[Vector3]:
	var along: Vector3 = Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg)).x * (bridge.span * 0.5)
	return [bridge.center - along, bridge.center + along]


## A spot in a bridge's own axes: x along the span, y across it.
static func on_bridge(bridge: Dictionary, x: float, z: float) -> Vector2:
	var turn := deg_to_rad(bridge.yaw_deg)
	var dx: float = x - bridge.center.x
	var dz: float = z - bridge.center.z
	return Vector2(dx * cos(turn) - dz * sin(turn), dx * sin(turn) + dz * cos(turn))


## Height of the deck `along` metres from the middle of the span.
static func deck_height(bridge: Dictionary, along: float) -> float:
	var t: float = along / (bridge.span * 0.5)
	return bridge.center.y + bridge.arch_rise * maxf(1.0 - t * t, 0.0)
