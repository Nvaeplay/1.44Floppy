extends Node3D
## Builds the cozy world from CozyLayout: one shared basin of ground, water and stonework,
## and four pockets of dressing that sleep while the wizard is deep in the far corner.
##
## Add it to the world's viewport at the origin and call build() once. Then call
## update_streaming() and step() every tick. Models, textures and shaders are the
## diorama's and the province's own, read where they lie; the materials here are copies,
## so a change of style never reaches the other scenes.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Builder := preload("res://diorama/scripts/island_builder.gd")
const Island := preload("res://diorama/scripts/island_layout.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Ambience := preload("res://province/scripts/province_ambience.gd")

const DIORAMA_DIR := "res://diorama/assets/models/"
const PROVINCE_DIR := "res://province/assets/models/"
const GATEWAY := "res://diorama/assets/lookdev_v2/waystone_gateway.glb"
const DIORAMA_MODELS: Array[String] = ["bridge", "pedestal_lantern", "tree_hero", "tree_small",
	"crystal_cluster", "crystal_cluster_alt"]

const TOON_SHADER := "res://diorama/shaders/toon_pixel_surface.gdshader"
const CRYSTAL_SHADER := "res://diorama/shaders/crystal_glow.gdshader"
const FALL_SHADER := "res://diorama/shaders/waterfall.gdshader"
const SURFACE_SHADER := "res://province/shaders/province_surface.gdshader"
const TERRAIN_SHADER := "res://province/shaders/province_terrain.gdshader"
const WATER_SHADER := "res://province/shaders/province_water.gdshader"
const COMMON := "res://province/shaders/province_common.gdshaderinc"

const STYLES: Array[String] = ["pixel", "hybrid", "stylized"]
const SOLID_LAYER := 1
const SEED := 1442

const AMBER := Color("ffb040")
const CYAN := Color("3fd0ff")
const PHOSPHOR := Color("68ffae")

## A new pocket must be this much nearer before it takes over.
const HOLD := 1.0
## The far corner falls asleep once the wizard is this near the middle of a pocket, and
## wakes again when they come this far out of it.
const DEEP_IN := 8.0
const DEEP_OUT := 9.0

## The first ones cast shadows and only serve hero lamps.
const POOL_SIZE := 10
const SHADOW_LIGHTS := 2
const LIGHT_FADE := 0.35
const LIGHT_PICK_EVERY := 0.15
const LIGHT_JUMP := 6.0

const FIREFLIES := {"sanctuary": 16, "citadel": 10, "root_hollow": 22, "waystone_cove": 17}
const MOTHS := 25
const PETALS := 35
const MIST_WATER := 13
const MIST_COVE := 7
## Bits past the stones and water where nothing should grow.
const BUCKET := 4.0

## What bodies, bolts and the camera meet, per model at size 1:
## x, z, half width, half depth (0 makes it round), low, high.
const FOOTPRINTS := {
	"waystone_gateway": [[-1.6, 0.0, 0.55, 0.5, -0.2, 4.5], [1.6, 0.0, 0.55, 0.5, -0.2, 4.5]],
	"outpost_shack": [[0.0, 0.1, 1.9, 1.7, -0.5, 4.8]],
	"ruin_wall": [[0.0, 0.0, 2.0, 0.55, -0.35, 2.7]],
	"timber_fence": [[0.0, 0.0, 1.6, 0.25, -0.25, 1.18]],
	"roadside_shrine": [[0.0, 0.0, 0.65, 0.65, -0.35, 2.65]],
	"loot_chest": [[0.0, 0.0, 0.52, 0.36, -0.05, 0.76]],
	"gnarled_root": [[0.0, 0.0, 1.2, 0.42, -0.1, 0.7]],
	"cliff_boulder": [[0.1, 0.1, 2.1, 1.6, -0.9, 2.8]],
	"crystal_cluster": [[0.0, 0.0, 0.45, 0.0, 0.0, 1.2]],
	"crystal_cluster_alt": [[0.0, 0.0, 0.45, 0.0, 0.0, 1.2]],
	"camp_brazier": [[0.0, 0.0, 0.40, 0.0, -0.1, 1.0]],
	"camp_lantern": [[0.0, 0.0, 0.16, 0.0, -0.1, 2.8]],
	"pedestal_lantern": [[0.0, 0.0, 0.56, 0.0, -0.1, 2.6]],
	"tree_hero": [[0.0, 0.0, 0.85, 0.0, -0.6, 3.0]],
	"tree_small": [[0.0, 0.0, 0.38, 0.0, -0.4, 1.9]],
	"citadel_keep": [[0.0, 0.0, 8.3, 10.0, -0.8, 20.0], [0.0, -0.6, 12.0, 4.4, -0.8, 14.0]],
	"citadel_wall": [[0.0, 0.0, 8.0, 1.4, -0.8, 6.5]],
	"citadel_tower": [[0.0, 0.0, 3.4, 0.0, -0.8, 12.5]],
	# Two piers, and the vault one walks under.
	"citadel_gatehouse": [[-5.45, 0.0, 2.55, 2.75, -0.8, 9.0], [5.45, 0.0, 2.55, 2.75, -0.8, 9.0],
		[0.0, 0.0, 2.9, 2.75, 4.8, 9.0]],
}

## Where a model's lamps sit at size 1: place, colour, energy, reach, and whether it is a
## hero lamp worth a shadow.
const LAMPS := {
	"pedestal_lantern": [[Vector3(0.42, 1.30, 0.42), AMBER, 3.4, 7.0, true]],
	"citadel_keep": [[Vector3(-1.7, 2.6, 10.0), AMBER, 1.8, 9.0], [Vector3(1.7, 2.6, 10.0), AMBER, 1.8, 9.0]],
	"citadel_gatehouse": [[Vector3(-3.4, 3.5, 2.9), AMBER, 1.6, 9.0], [Vector3(3.4, 3.5, 2.9), AMBER, 1.6, 9.0],
		[Vector3(-3.4, 3.5, -2.9), AMBER, 1.6, 9.0], [Vector3(3.4, 3.5, -2.9), AMBER, 1.6, 9.0]],
	"outpost_shack": [[Vector3(0.0, 1.8, 2.15), AMBER, 2.1, 9.5, true]],
	"roadside_shrine": [[Vector3(0.0, 1.8, 0.35), AMBER, 2.0, 8.0]],
	"camp_brazier": [[Vector3(0.0, 1.2, 0.0), AMBER, 2.3, 9.0, true]],
	"camp_lantern": [[Vector3(0.7, 1.9, 0.0), AMBER, 1.6, 7.5]],
	"boardwalk_span": [[Vector3(2.7, 1.5, 1.3), AMBER, 1.1, 6.0]],
	"waystone_gateway": [[Vector3(0.0, 1.8, 0.8), CYAN, 2.2, 10.0]],
	"crystal_cluster": [[Vector3(0.0, 0.9, 0.0), CYAN, 1.5, 3.4]],
	"crystal_cluster_alt": [[Vector3(0.0, 0.9, 0.0), CYAN, 1.5, 3.4]],
}
## The bridge's five lantern posts: metres along it, and which side.
const BRIDGE_POSTS: Array[Vector2] = [Vector2(-3.55, -1.0), Vector2(-1.25, -1.0), Vector2(1.25, -1.0),
	Vector2(-2.95, 1.0), Vector2(2.95, 1.0)]

## Set pieces: model, x, z, degrees from south toward east, size.
## The chests in the hollow and the cove stand where the goblins' nests expect them.
const DRESSING := {
	"sanctuary": [
		["pedestal_lantern", 9.8, 8.0, 200.0, 1.0],
		["tree_hero", 4.6, 15.4, 40.0, 1.15],
		["tree_small", 16.6, 10.6, 10.0, 1.2],
		["tree_small", 16.2, 15.4, 130.0, 1.3],
		["tree_small", 9.0, 17.4, 250.0, 1.2],
		["tree_small", 12.6, 16.8, 75.0, 1.0],
		["crystal_cluster", 11.3, 8.0, 20.0, 1.0],
		["crystal_cluster_alt", 3.7, 12.6, 200.0, 1.1],
		["crystal_cluster", 15.6, 13.2, 110.0, 1.2],
		["ruin_wall", 13.2, 14.4, -38.0, 1.0],
		["ruin_wall", 16.9, 7.9, 88.0, 0.8],
		["timber_fence", 6.8, 17.0, 12.0, 1.0],
		["camp_lantern", 12.9, 10.7, 200.0, 0.9],
		["camp_lantern", 4.9, 11.9, 150.0, 0.9],
		["gnarled_root", 6.4, 14.9, 70.0, 0.9],
	],
	"citadel": [
		["camp_brazier", 6.2, -12.5, 0.0, 1.0],
		["camp_brazier", 12.7, -17.0, 60.0, 1.0],
		["roadside_shrine", 4.5, -12.2, 35.0, 1.0],
		["loot_chest", 16.2, -15.4, -45.0, 1.0],
		["ruin_wall", 4.6, -5.4, 80.0, 0.75],
		["tree_small", 2.4, -15.2, 200.0, 1.15],
		["tree_small", 1.1, -13.2, 80.0, 0.95],
		["crystal_cluster", 17.0, -13.3, 0.0, 1.1],
		["crystal_cluster_alt", 4.0, -13.8, 90.0, 1.0],
		["camp_lantern", 8.5, -4.05, 180.0, 0.9],
		["camp_lantern", 11.25, -5.1, 0.0, 0.9],
		["camp_lantern", 9.4, -2.1, 180.0, 0.9],
	],
	"root_hollow": [
		["tree_hero", -14.4, -12.4, 20.0, 1.35],
		["tree_hero", -15.2, -4.8, 150.0, 1.1],
		["tree_small", -5.0, -13.4, 60.0, 1.2],
		["tree_small", -10.4, -16.0, 10.0, 1.25],
		["tree_small", -4.9, -3.4, 210.0, 1.2],
		["tree_small", -13.4, -0.9, 100.0, 1.15],
		["tree_small", -7.7, -1.2, 300.0, 1.05],
		["loot_chest", -7.6, -6.1, -24.0, 1.0],
		["gnarled_root", -6.5, -7.1, -24.0, 1.25],
		["gnarled_root", -6.2, -5.1, 75.0, 1.15],
		["gnarled_root", -12.2, -12.9, 30.0, 1.3],
		["ruin_wall", -13.9, -8.3, 78.0, 1.0],
		["ruin_wall", -7.6, -13.4, -14.0, 0.9],
		["timber_fence", -12.9, -4.0, 95.0, 1.0],
		["timber_fence", -8.7, -3.7, 80.0, 0.9],
		["camp_brazier", -11.9, -6.9, 0.0, 0.95],
		["camp_lantern", -5.2, -11.6, 190.0, 0.9],
		["camp_lantern", -8.6, -0.1, 180.0, 0.9],
		["crystal_cluster", -16.6, -8.8, 40.0, 1.3],
		["crystal_cluster_alt", -4.4, -6.6, 160.0, 1.0],
	],
	"waystone_cove": [
		["waystone_gateway", -13.6, 14.2, 139.0, 0.95],
		["outpost_shack", -14.9, 6.5, 68.0, 1.0],
		["loot_chest", -7.1, 7.9, -24.0, 1.0],
		["camp_brazier", -11.9, 9.4, 0.0, 0.95],
		["tree_small", -6.0, 5.2, 40.0, 1.25],
		["tree_small", -16.9, 3.7, 190.0, 1.15],
		["tree_small", -17.2, 9.4, 320.0, 1.2],
		["tree_small", -10.4, 17.4, 90.0, 1.1],
		["timber_fence", -8.0, 4.3, 82.0, 0.9],
		["timber_fence", -12.3, 3.4, 78.0, 1.0],
		["timber_fence", -7.2, 12.5, -20.0, 0.9],
		["ruin_wall", -11.5, 16.9, 8.0, 0.8],
		["crystal_cluster", -16.4, 13.6, 0.0, 1.2],
		["crystal_cluster_alt", -5.0, 8.4, 70.0, 0.95],
		["camp_lantern", -4.4, 9.1, 0.0, 0.9],
		["camp_lantern", -9.3, 16.6, 20.0, 0.9],
	],
}
## The citadel at its true size, never a model of one: piece, place, degrees from south
## toward east. The gatehouse is the way from the terrace into the court behind it, walled
## in by the cliff, and the keep stands on the spur above. It never sleeps, being in view
## from everywhere.
const FORTRESS: Array[Array] = [
	["citadel_gatehouse", Vector3(11.3, 1.98, -12.3), -45.0],
	["citadel_tower", Vector3(6.4, 2.3, -19.6), -20.0],
	["citadel_tower", Vector3(19.6, 2.0, -6.4), -70.0],
	["citadel_wall", Vector3(14.0, 4.4, -20.6), 0.0],
	["citadel_wall", Vector3(20.6, 4.4, -14.0), -90.0],
	["citadel_keep", Vector3(24.4, 5.0, -24.4), -45.0],
]
## The gate's passage and the court are levelled: middle, turn, half width and depth, height.
const COURT := {"at": Vector2(12.3, -13.3), "yaw": -45.0, "half": Vector2(4.4, 5.4), "y": 2.0}
const COURT_FADE := 1.2
## The lookout over the valley: a step up from the terrace, behind the outer parapet. `foot`
## is where its steps begin.
const LOOKOUT := {"west": 9.0, "east": 11.5, "south": -3.5, "north": -5.25, "foot": -6.75, "low": 2.0, "high": 2.9}
## Where one stands to take in the view.
const LOOKOUT_SPOT := Vector3(10.25, 2.9, -4.2)

## Undergrowth: how many of each, tucked against what stands there.
const GROWTH := {
	"sanctuary": {"fern_clump": 16, "shroom_cluster": 6},
	"citadel": {"fern_clump": 10, "shroom_cluster": 3},
	"root_hollow": {"fern_clump": 34, "shroom_cluster": 15},
	"waystone_cove": {"fern_clump": 12, "shroom_cluster": 9, "bog_reeds": 18},
}

## What CozyCrystals and CozyLoot draw for themselves once an expedition is on.
const INTERACTIVE: Array[String] = ["crystal_cluster", "crystal_cluster_alt", "loot_chest"]

const STONE := {
	"cobble": ["cobble", Color(1.06, 1.02, 1.04), 0.0, true],
	"riser": ["cliff_stone", Color(1.18, 1.12, 1.18), 0.0, true],
	"trim": ["cliff_stone", Color(1.36, 1.30, 1.32), 0.0, true],
	"kerb": ["castle_brick", Color(1.36, 1.30, 1.28), 0.0, true],
	"mossy": ["castle_brick", Color(0.92, 1.18, 1.02), 0.0, true],
}

var reveal := 0.0
var style_mode := "pixel"
var load_all := false
var reveal_materials: Array[ShaderMaterial] = []
var region_roots := {}                  ## id -> Node3D
var light_pool: Array[OmniLight3D] = []
var chests := {}                        ## region id -> Vector3
var fortress: Array[Piece] = []
var missing_models: Array[String] = []

var _built := false
var _clock := 0.0
var _rng := RandomNumberGenerator.new()
var _terrain_base: Node3D
var _water: Node3D
var _shared_body: StaticBody3D
var _bodies := {}                       ## region id -> StaticBody3D
var _current := ""
var _deep := false
var _active: Array[String] = []

var _models := {}                       ## name -> Array of parts
var _named_paints := {}                 ## material name -> the one copy in use
var _own_paints := {}                   ## the province's material -> our copy
var _base_shaders := {}                 ## our material -> shader path
var _fall_paints: Array[ShaderMaterial] = []
var _plain_paints: Array[BaseMaterial3D] = []
var _variants := {}                     ## "style path" -> Shader

var _solids: Array[Solid] = []
var _buckets := {}                      ## Vector2i -> Array of Solid
var _interactive_statics: Array[GeometryInstance3D] = []
var _lamps: Array[Lamp] = []
var _slots: Array[Lamp] = []
var _levels := PackedFloat32Array()
var _wanted: Array[Lamp] = []
var _wanted_heroes: Array[Lamp] = []
var _pick_wait := 0.0
var _focus := Vector3(INF, 0.0, 0.0)
var _light_focus := Vector3(INF, 0.0, 0.0)

var _halo: MeshInstance3D
var _pulses := {}                       ## "halo", "circuit", "veil" -> [material, energy]
var _swarms := {}                       ## kind -> Swarm

var _placed := 0
var _triangles := 0
var _colliders := 0


## Something one cannot walk through. `hz` of 0 makes it round.
class Solid:
	var x: float
	var z: float
	var hx: float
	var hz: float
	var yaw: float
	var turn: Vector2
	var low: float
	var high: float

	func touches(px: float, pz: float, radius: float) -> bool:
		var dx := px - x
		var dz := pz - z
		if hz == 0.0:
			return dx * dx + dz * dz < (hx + radius) * (hx + radius)
		var out_x := maxf(absf(dx * turn.x - dz * turn.y) - hx, 0.0)
		var out_z := maxf(absf(dx * turn.y + dz * turn.x) - hz, 0.0)
		return out_x * out_x + out_z * out_z < maxf(radius * radius, 1e-9)


## A piece of the citadel, which steps aside when the diorama looks through it.
class Piece:
	const SLACK := 0.6
	var kind: String
	var place: Transform3D
	var solids: Array[Solid] = []
	var nodes: Array[GeometryInstance3D] = []
	var glows: Array[GeometryInstance3D] = []  ## these cast no shadow
	var is_aside := false

	## Does this line pass through it? One already aside is slower to come back.
	func blocks(from: Vector3, way: Vector3) -> bool:
		for solid in solids:
			var turn := Basis(Vector3.UP, solid.yaw)
			var half := Vector3(solid.hx, (solid.high - solid.low) * 0.5, solid.hz if solid.hz > 0.0 else solid.hx)
			var at := (from - Vector3(solid.x, (solid.low + solid.high) * 0.5, solid.z)) * turn
			var box := AABB(-half, half * 2.0).grow(SLACK if is_aside else SLACK * 0.4)
			if box.has_point(at) or box.intersects_ray(at, way * turn) != null:
				return true
		return false

	func step_aside(aside: bool) -> void:
		is_aside = aside
		for node in nodes:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY if aside \
				else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		for node in glows:
			node.visible = not aside


class Lamp:
	var at: Vector3
	var color: Color
	var energy: float
	var reach: float
	var is_hero := false
	var is_flame := true
	var home := ""                      ## region id; empty is always awake
	var phase := 0.0


## One kind of small life, drawn in a single call. `homes` names each one's region.
class Swarm:
	var node: MultiMeshInstance3D
	var buffer := PackedFloat32Array()
	var members: Array[Ambience.Mote] = []
	var homes: Array[String] = []


func _init() -> void:
	name = "CozyRegions"


## Makes the whole world. Does nothing the second time.
func build() -> void:
	if _built:
		return
	_built = true
	_rng.seed = SEED
	_sculpt()

	_terrain_base = _group("TerrainBase", self)
	_water = _group("CobaltWater", self)
	_shared_body = _body("SharedBody", _terrain_base)
	for region in Layout.REGIONS:
		var root := _group("Region_" + region.id, self)
		region_roots[region.id] = root
		_bodies[region.id] = _body("Body", root)

	_build_ground()
	_raise_fortress()
	_build_decks()
	_build_stonework()
	_build_water()
	for region in Layout.REGIONS:
		_dress(region.id)
	_make_light_pool()
	_build_ambience()
	set_style_mode(style_mode)

	var start: Vector3 = Layout.REGIONS[0].warp_pos
	update_streaming(start, 0.0)
	step(0.0)


# Streaming

## Call every tick with the wizard's place. Keeps their pocket and its neighbours awake.
func update_streaming(focus_pos: Vector3, _dt: float) -> void:
	_focus = focus_pos
	var at := Vector2(focus_pos.x, focus_pos.z)
	var nearest := Layout.get_region_at(at.x, at.y)
	if _current == "":
		_current = nearest.id
	var here := Layout.get_region(_current)
	if at.distance_to(nearest.center) < at.distance_to(here.center) - HOLD:
		_current = nearest.id
		here = nearest
	_deep = at.distance_to(here.center) < (DEEP_OUT if _deep else DEEP_IN)

	var wanted: Array[String] = []
	for region in Layout.REGIONS:
		if load_all or not _deep or region.id == _current or here.neighbors.has(region.id):
			wanted.append(region.id)
	if wanted != _active:
		_activate(wanted)


## True keeps all four pockets awake for the full vista.
func set_load_all(enabled: bool) -> void:
	load_all = enabled
	if _built:
		update_streaming(_focus, 0.0)


func _activate(ids: Array[String]) -> void:
	_active = ids
	for id: String in region_roots:
		var awake := ids.has(id)
		region_roots[id].visible = awake
		_bodies[id].collision_layer = SOLID_LAYER if awake else 0
	for swarm: Swarm in _swarms.values():
		for k in swarm.members.size():
			if not _is_awake(swarm.homes[k]):
				swarm.members[k].hide(swarm.buffer)
	_pick_wait = 0.0


func _is_awake(id: String) -> bool:
	return id == "" or _active.has(id)


func get_region_status() -> Dictionary:
	return {
		"current_id": _current,
		"current_name": Layout.get_region(_current).get("name", ""),
		"active_ids": _active.duplicate(),
		"active": _active.size(),
		"total": Layout.REGIONS.size(),
		"load_all": load_all,
	}


# Every tick

## Moves the water, lights and small life along.
func step(dt: float) -> void:
	if not _built:
		return
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)
	_update_lights(dt)
	_glow_waystone()
	_clear_the_view()
	for swarm: Swarm in _swarms.values():
		for k in swarm.members.size():
			if _is_awake(swarm.homes[k]):
				swarm.members[k].draw(_clock, swarm.buffer)
		swarm.node.multimesh.buffer = swarm.buffer


## 0 is magic, 1 the circuit underneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", reveal)
	if not _built:
		return
	_glow_waystone()
	var flies: Swarm = _swarms["fireflies"]
	for fly in flies.members:
		fly.paint(flies.buffer, fly.color.lerp(PHOSPHOR, Ambience.REVEAL_SHIFT * reveal))


## Takes the still crystals and chests out of sight, for whoever puts live ones in their
## place. What they block and the light they give stay.
func hide_interactive_statics() -> void:
	for node in _interactive_statics:
		node.visible = false


# Questions

## True where a body of this radius cannot stand: off the walkable ground, or into
## something solid. The answer is the same whether or not the pocket is awake.
func is_blocked(x: float, z: float, radius := 0.32) -> bool:
	if not Layout.is_walkable(x, z):
		return true
	var ground := Layout.get_ground_height(x, z)
	for solid: Solid in _solids_near(x, z):
		if solid.high > ground + 0.3 and solid.low < ground + 1.8 and solid.touches(x, z, radius):
			return true
	return false


## True where a bolt or the camera's arm would be inside something.
func is_solid_bolt_obstacle(pos: Vector3) -> bool:
	if pos.y <= Layout.terrain_height(pos.x, pos.z):
		return true
	for deck in Layout.DECKS:
		var at := Layout.on_deck(deck, pos.x, pos.z)
		if at.x < 0.0 or at.x > 1.0 or absf(at.y) > deck.half:
			continue
		var over := pos.y - Layout.deck_profile(deck, at.x)
		var kerb := _kerb_height(deck) if absf(at.y) > deck.half - 0.22 else 0.0
		if over <= kerb and over > -0.6:
			return true
	for solid: Solid in _solids_near(pos.x, pos.z):
		if pos.y >= solid.low and pos.y <= solid.high and solid.touches(pos.x, pos.z, 0.0):
			return true
	return false


func get_stats() -> Dictionary:
	var lit := 0
	var shadows := 0
	for light in light_pool:
		lit += int(light.visible)
		shadows += int(light.shadow_enabled)
	var motes := {}
	for kind: String in _swarms:
		motes[kind] = _swarms[kind].members.size()
	return {
		"regions": Layout.REGIONS.size(),
		"active_regions": _active.size(),
		"models": _models.size(),
		"missing_models": missing_models.size(),
		"placed": _placed,
		"fortress": fortress.size(),
		"draw_nodes": find_children("*", "GeometryInstance3D", true, false).size(),
		"triangles": _triangles,
		"materials": reveal_materials.size() + _plain_paints.size(),
		"solids": _solids.size(),
		"colliders": _colliders,
		"lamps": _lamps.size(),
		"light_pool": light_pool.size(),
		"lights_on": lit,
		"shadow_lights": shadows,
		"motes": motes,
		"style": style_mode,
		"reveal": reveal,
	}


## Every lamp's place, for anything that wants to gather round one.
func lamp_positions() -> Array[Vector3]:
	var found: Array[Vector3] = []
	for lamp in _lamps:
		found.append(lamp.at)
	return found


func _solids_near(x: float, z: float) -> Array:
	return _buckets.get(Vector2i(floori(x / BUCKET), floori(z / BUCKET)), [])


# Style

## "pixel" has hard texels and three flat tones, "hybrid" hard texels under soft light,
## "stylized" is smooth throughout.
func set_style_mode(mode: String) -> void:
	if not STYLES.has(mode):
		push_error("Unknown style %s" % mode)
		return
	style_mode = mode
	for m: ShaderMaterial in _base_shaders:
		m.shader = _variant(_base_shaders[m], mode)
	# The pixel falls are cut into columns, the others are painted strands.
	for m in _fall_paints:
		m.shader = load(FALL_SHADER if mode == "pixel" else WATER_SHADER)
	for m in _plain_paints:
		m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS if mode == "stylized" \
			else BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS


## A shader of the diorama's or the province's with its texture filter and light steps
## changed. Each is made once.
func _variant(path: String, mode: String) -> Shader:
	var key := "%s %s" % [mode, path]
	if _variants.has(key):
		return _variants[key]
	var code: String = (load(path) as Shader).code
	const SOFT := "smoothstep(-0.04, 0.10, facing)"
	const SOFT_FULL := "smoothstep(0.38, 0.62, facing)"
	match path:
		TOON_SHADER:
			if mode != "pixel":
				code = _swap(code, "0.45 * step(0.04, facing) + 0.55 * step(0.50, facing)",
					"0.45 * %s + 0.55 * %s" % [SOFT, SOFT_FULL])
				code = _swap(code, "rim = step(0.70, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));",
					"rim = smoothstep(0.60, 0.82, 1.0 - clamp(dot(NORMAL, to_eye), 0.0, 1.0));")
			if mode == "stylized":
				code = _swap(code, "filter_nearest", "filter_linear")
		CRYSTAL_SHADER:
			if mode == "stylized":
				code = _swap(code, "filter_nearest", "filter_linear")
		SURFACE_SHADER, TERRAIN_SHADER:
			var common := load(COMMON) as ShaderInclude
			code = _swap(code, "#include \"%s\"" % COMMON, common.code)
			if mode != "stylized":
				code = _swap(code, "filter_linear_mipmap", "filter_nearest_mipmap")
			if mode == "pixel":
				code = _swap(code, "0.42 * %s + 0.58 * %s" % [SOFT, SOFT_FULL],
					"0.42 * step(0.04, facing) + 0.58 * step(0.50, facing)")
			if path == TERRAIN_SHADER:
				# The province paints for hundreds of metres; a pocket wants smaller stones, and
				# has no gloomy west.
				code = _swap(code, "CLIFF_SPAN = 9.0", "CLIFF_SPAN = 5.0")
				code = _swap(code, "ROAD_SPAN = 5.0", "ROAD_SPAN = 3.2")
				code = _swap(code, "JUNGLE_SPAN = 7.0", "JUNGLE_SPAN = 4.5")
				code = _swap(code, "BOG_SPAN = 9.0", "BOG_SPAN = 5.0")
				code = _swap(code, "smoothstep(-2.0, 18.0, world_pos.y)", "smoothstep(-3.0, 7.0, world_pos.y)")
				code = _swap(code, "float west = (1.0 - smoothstep(-12.0, 0.0, ground.x)) * (1.0 - reveal);",
					"float west = 0.0;")
	var shader := Shader.new()
	shader.code = code
	_variants[key] = shader
	return shader


func _swap(code: String, from: String, to: String) -> String:
	if not code.contains(from):
		push_error("Shader no longer says: %s" % from)
	return code.replace(from, to)


## Takes a material into the reveal, the clock and the styles.
func _adopt(m: ShaderMaterial) -> void:
	if reveal_materials.has(m):
		return
	reveal_materials.append(m)
	var path := m.shader.resource_path
	if path in [TOON_SHADER, CRYSTAL_SHADER, SURFACE_SHADER, TERRAIN_SHADER]:
		_base_shaders[m] = path


# Models

class Part:
	var title: String
	var mesh: Mesh
	var xf: Transform3D
	var casts: bool
	var triangles: int


## A model's meshes in our own materials. Each file is read once.
func _model(kind: String) -> Array:
	if _models.has(kind):
		return _models[kind]
	var parts: Array[Part] = []
	_models[kind] = parts
	var root: Node3D
	var unused: Array[ShaderMaterial] = []
	if kind == "waystone_gateway":
		root = Glb.load_scene(GATEWAY)
	elif kind in DIORAMA_MODELS:
		root = Glb.load_scene(DIORAMA_DIR + kind + ".glb")
		if root != null:
			Glb.apply_diorama_materials(root, unused)
	else:
		root = Mats.load_glb_with_materials(PROVINCE_DIR + kind + ".glb", unused)
	if root == null:
		missing_models.append(kind)
		return parts

	var nodes := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		nodes.append(root)
	for node: MeshInstance3D in nodes:
		var part := Part.new()
		part.title = node.name
		part.casts = node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF and not part.title.contains("Glow")
		var at: Node = node
		while at != root:
			part.xf = (at as Node3D).transform * part.xf
			at = at.get_parent()
		# The province shares its meshes between scenes.
		var mesh: Mesh = node.mesh.duplicate()
		for i in mesh.get_surface_count():
			var source := node.mesh.surface_get_material(i)
			mesh.surface_set_material(i, _own(kind, source, i))
		part.mesh = mesh
		part.triangles = _triangles_in(mesh)
		parts.append(part)
	root.free()
	return parts


func _own(kind: String, source: Material, surface: int) -> Material:
	if source is BaseMaterial3D:
		if not _own_paints.has(source):
			var plain := source.duplicate() as BaseMaterial3D
			_own_paints[source] = plain
			_plain_paints.append(plain)
			for part: String in ["Halo", "Circuit", "Veil"]:
				if source.resource_name.contains(part):
					_pulses[part.to_lower()] = [plain, plain.emission_energy_multiplier]
		return _own_paints[source]
	if source == null:
		push_error("%s surface %d has no material" % [kind, surface])
		return null
	if _own_paints.has(source):
		return _own_paints[source]
	var worn := source as ShaderMaterial
	# The diorama paints every model anew; equal paints are folded into one.
	var recipe := worn.shader.resource_path
	for param: Dictionary in worn.shader.get_shader_uniform_list():
		recipe += " %s=%s" % [param.name, worn.get_shader_parameter(param.name)]
	if not _named_paints.has(recipe):
		var copy := worn.duplicate() as ShaderMaterial
		_named_paints[recipe] = copy
		_adopt(copy)
	_own_paints[source] = _named_paints[recipe]
	return _named_paints[recipe]


static func _triangles_in(mesh: Mesh) -> int:
	var count := 0
	var shape := mesh as ArrayMesh
	for i in mesh.get_surface_count():
		var long := shape.surface_get_array_index_len(i)
		count += (long if long > 0 else shape.surface_get_array_len(i)) / 3
	return count


# Dressing

func _dress(id: String) -> void:
	var batch := {}                     # model -> Array of Transform3D
	for piece: Array in DRESSING[id]:
		_set_down(batch, id, piece[0], Vector2(piece[1], piece[2]), deg_to_rad(piece[3]), piece[4])
	_ring_with_boulders(batch, id)
	for kind: String in GROWTH[id]:
		for k in GROWTH[id][kind]:
			_grow(batch, id, kind)
	for kind: String in batch:
		_draw_batch(region_roots[id], kind, batch[kind])


func _set_down(batch: Dictionary, id: String, kind: String, at: Vector2, yaw: float, size: float) -> void:
	# Settle into the lowest ground under it, so no side floats.
	var reach := 0.25
	if FOOTPRINTS.has(kind):
		reach = minf(maxf(FOOTPRINTS[kind][0][2], FOOTPRINTS[kind][0][3]) * size * 0.7, 1.2)
	var y := Layout.terrain_height(at.x, at.y)
	for k in 8:
		var p := at + Vector2.from_angle(k * TAU / 8.0) * reach
		y = minf(y, Layout.terrain_height(p.x, p.y))
	_stand(batch, id, kind, Transform3D(Basis(Vector3.UP, yaw) * size, Vector3(at.x, y, at.y)))


## Notes a model's place and gives it its footprint, colliders and lamps.
func _stand(batch: Dictionary, id: String, kind: String, xf: Transform3D) -> void:
	if not batch.has(kind):
		batch[kind] = []
	batch[kind].append(xf)
	_placed += 1
	if kind == "loot_chest":
		chests[id] = xf.origin
	for spec: Array in FOOTPRINTS.get(kind, []):
		_add_solid(id, xf, spec)
	for spec: Array in LAMPS.get(kind, []):
		_add_lamp(id, xf * (spec[0] as Vector3), spec[1], spec[2], spec[3], spec.size() > 4)


func _add_solid(id: String, xf: Transform3D, spec: Array) -> void:
	var size := xf.basis.get_scale().x
	var middle := xf * Vector3(spec[0], 0.0, spec[1])
	var solid := Solid.new()
	solid.x = middle.x
	solid.z = middle.z
	solid.hx = spec[2] * size
	solid.hz = spec[3] * size
	solid.yaw = xf.basis.get_euler().y
	solid.turn = Vector2(cos(solid.yaw), sin(solid.yaw))
	solid.low = xf.origin.y + spec[4] * size
	solid.high = xf.origin.y + spec[5] * size
	_solids.append(solid)

	# A metre of slack covers any body that asks.
	var reach := Vector2(solid.hx, solid.hz).length() + 1.0
	for j in range(floori((solid.z - reach) / BUCKET), floori((solid.z + reach) / BUCKET) + 1):
		for i in range(floori((solid.x - reach) / BUCKET), floori((solid.x + reach) / BUCKET) + 1):
			var cell := Vector2i(i, j)
			if not _buckets.has(cell):
				_buckets[cell] = []
			_buckets[cell].append(solid)

	var shape: Shape3D
	if solid.hz == 0.0:
		var round_shape := CylinderShape3D.new()
		round_shape.radius = solid.hx
		round_shape.height = solid.high - solid.low
		shape = round_shape
	else:
		var box := BoxShape3D.new()
		box.size = Vector3(solid.hx * 2.0, solid.high - solid.low, solid.hz * 2.0)
		shape = box
	_collide(_shared_body if id == "" else _bodies[id], shape, Transform3D(Basis(Vector3.UP, solid.yaw),
		Vector3(solid.x, (solid.low + solid.high) * 0.5, solid.z)))


func _add_lamp(id: String, at: Vector3, color: Color, energy: float, reach: float, is_hero := false) -> void:
	var lamp := Lamp.new()
	lamp.home = id
	lamp.at = at
	lamp.color = color
	lamp.energy = energy
	lamp.reach = reach
	lamp.is_hero = is_hero
	lamp.is_flame = color == AMBER
	lamp.phase = fposmod(at.x * 1.7 + at.z * 2.3, TAU)
	_lamps.append(lamp)


## One node per mesh, however many copies stand in the pocket.
func _draw_batch(parent: Node3D, kind: String, places: Array) -> void:
	for part: Part in _model(kind):
		_triangles += part.triangles * places.size()
		var node: GeometryInstance3D
		if kind == "waystone_gateway" and part.title.contains("Glow"):
			_hang_glow(parent, part, places[0])
			continue
		if places.size() == 1:
			var one := MeshInstance3D.new()
			one.mesh = part.mesh
			one.transform = places[0] * part.xf
			node = one
		else:
			var many := MultiMeshInstance3D.new()
			var copies := MultiMesh.new()
			copies.transform_format = MultiMesh.TRANSFORM_3D
			copies.mesh = part.mesh
			copies.instance_count = places.size()
			for k in places.size():
				copies.set_instance_transform(k, places[k] * part.xf)
			many.multimesh = copies
			node = many
		node.name = part.title
		if not part.casts:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(node, true)
		if kind in INTERACTIVE:
			_interactive_statics.append(node)


## The gateway's glow, with its ring cut loose so it can turn about its own middle.
func _hang_glow(parent: Node3D, part: Part, place: Transform3D) -> void:
	var still := ArrayMesh.new()
	var ring := ArrayMesh.new()
	var hub := Vector3.ZERO
	for i in part.mesh.get_surface_count():
		var paint := part.mesh.surface_get_material(i)
		var arrays := part.mesh.surface_get_arrays(i)
		var into := still
		if _pulses.has("halo") and paint == _pulses.halo[0]:
			into = ring
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var box := AABB(points[0], Vector3.ZERO)
			for p in points:
				box = box.expand(p)
			hub = box.get_center()
			for k in points.size():
				points[k] -= hub
			arrays[Mesh.ARRAY_VERTEX] = points
		into.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		into.surface_set_material(into.get_surface_count() - 1, paint)
	var front := _group("WaystoneFront", parent)
	front.transform = place * part.xf
	_show(front, "WaystoneGlow", still, null, false)
	_halo = _show(front, "WaystoneHalo", ring, null, false)
	_halo.position = hub


func _glow_waystone() -> void:
	if _halo == null:
		return
	_halo.rotation.z = fposmod(_clock * 0.45, TAU)
	var beat := 0.5 + 0.5 * sin(_clock * 1.4)
	var shares := {
		"circuit": lerpf(0.9 + 0.1 * beat, 1.7 + 0.3 * beat, reveal),
		"halo": lerpf(0.85 + 0.3 * beat, 1.4 + 0.3 * beat, reveal),
		"veil": (0.75 + 0.5 * beat) * lerpf(1.0, 1.35, reveal),
	}
	for part: String in _pulses:
		_pulses[part][0].emission_energy_multiplier = _pulses[part][1] * shares[part]


## Broken rock along the foot of the rim, heavy in the north and west and low where the
## camera looks in.
func _ring_with_boulders(batch: Dictionary, id: String) -> void:
	const COUNT := 34
	for k in COUNT:
		var rng := RandomNumberGenerator.new()
		rng.seed = SEED + k * 97
		var way := Vector2.from_angle((k + rng.randf_range(-0.25, 0.25)) * TAU / COUNT)
		var at := way * 12.0
		while Layout.edge_distance(at.x, at.y) > 2.1:
			at += way * 0.1
		if Layout.get_region_at(at.x, at.y).id != id:
			continue
		var is_low := at.x > 14.0 and at.y > -6.0 or at.y > 14.0
		var size := rng.randf_range(0.30, 0.42) if is_low else rng.randf_range(0.55, 0.85)
		if _shore(at.x, at.y) < 2.4 * size + 0.5 or _near_solid(at, 2.0 * size):
			continue
		_set_down(batch, id, "cliff_boulder", at, rng.randf_range(0.0, TAU), size)


## Tucks one plant in beside something that stands in the pocket, or reeds along the bank.
func _grow(batch: Dictionary, id: String, kind: String) -> void:
	var region := Layout.get_region(id)
	var is_reed := kind == "bog_reeds"
	for turn in 1500:
		var at: Vector2 = region.center + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * 10.5 * sqrt(_rng.randf())
		if not is_reed and _rng.randf() < 0.75:
			var beside := _solids[_rng.randi() % _solids.size()]
			at = Vector2(beside.x, beside.z) + Vector2.from_angle(_rng.randf_range(0.0, TAU)) \
				* (maxf(beside.hx, beside.hz) + _rng.randf_range(0.4, 1.3))
		if Layout.get_region_at(at.x, at.y).id != id or Layout.edge_distance(at.x, at.y) < 2.2:
			continue
		if Layout.road_weight(at.x, at.y) > 0.05 or Layout.slope_at(at.x, at.y) > (1.7 if is_reed else 0.8):
			continue
		# Reeds stand with their feet in the shallows, the rest keeps back from the bank.
		var shore := _shore(at.x, at.y)
		if (shore < -0.25 or shore > 0.45) if is_reed else shore < 0.95:
			continue
		if _near_deck(at, 0.5) or _near_solid(at, 0.4) or _on_plaza(at, 0.3):
			continue
		_set_down(batch, id, kind, at, _rng.randf_range(0.0, TAU), _rng.randf_range(0.75, 1.15))
		return
	push_error("no room for %s in %s" % [kind, id])


func _near_solid(at: Vector2, margin: float) -> bool:
	return _solids_near(at.x, at.y).any(func(solid: Solid) -> bool: return solid.touches(at.x, at.y, margin))


func _near_deck(at: Vector2, margin: float) -> bool:
	for deck in Layout.DECKS:
		var on := Layout.on_deck(deck, at.x, at.y)
		var long := _deck_length(deck)
		if on.x * long > -margin * 2.0 and (on.x - 1.0) * long < margin * 2.0 and absf(on.y) < deck.half + margin:
			return true
	return false


## Metres to the nearest water's edge, upper or lower.
func _shore(x: float, z: float) -> float:
	return minf(Layout.lower_shore(x, z), Layout._course(Layout.UPPER_RIVER, x, z).x)


# The citadel

## Shapes the shared ground for the court and the lookout, before anything stands on it.
## Heights are set, not added, so a second world on the same ground changes nothing.
func _sculpt() -> void:
	var grid := Layout.heights()
	for j in Layout.SIDE:
		for i in Layout.SIDE:
			var x := i * Layout.CELL - Layout.HALF
			var z := j * Layout.CELL - Layout.HALF
			var k := j * Layout.SIDE + i
			var share := _court_share(x, z)
			if share > 0.0 and Layout.lower_shore(x, z) > 1.0:
				grid[k] = lerpf(grid[k], COURT.y, share)
			if x >= LOOKOUT.west and x <= LOOKOUT.east and z >= LOOKOUT.foot and z <= LOOKOUT.south:
				grid[k] = lerpf(LOOKOUT.low, LOOKOUT.high, clampf(inverse_lerp(LOOKOUT.foot, LOOKOUT.north, z), 0.0, 1.0))
	Layout._heights = grid


## 1 in the gate and the court, fading out round them and where the cliff begins.
func _court_share(x: float, z: float) -> float:
	var at := (Vector2(x, z) - COURT.at).rotated(deg_to_rad(COURT.yaw))
	var past := (at.abs() - COURT.half).max(Vector2.ZERO).length()
	return (1.0 - smoothstep(0.0, COURT_FADE, past)) * smoothstep(3.0, 3.7, Layout.edge_distance(x, z))


func _raise_fortress() -> void:
	var root := _group("Fortress", _terrain_base)
	for spec in FORTRESS:
		var piece := Piece.new()
		piece.kind = spec[0]
		piece.place = Transform3D(Basis(Vector3.UP, deg_to_rad(spec[2])), spec[1])
		var before := _solids.size()
		_stand({}, "", piece.kind, piece.place)
		piece.solids.assign(_solids.slice(before))
		var home := Node3D.new()
		home.name = piece.kind.to_pascal_case()
		root.add_child(home, true)
		_draw_batch(home, piece.kind, [piece.place])
		for node: GeometryInstance3D in home.get_children():
			var casts := node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			(piece.nodes if casts else piece.glows).append(node)
		fortress.append(piece)


## The diorama's camera looks down from outside the walls. Whatever stands between it and
## the wizard goes out of sight, but keeps its shadow.
func _clear_the_view() -> void:
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	var is_diorama := camera != null and camera.projection == Camera3D.PROJECTION_ORTHOGONAL and _focus.is_finite()
	for piece in fortress:
		var aside := false
		if is_diorama:
			var axes := camera.global_basis
			for side: float in [-2.5, 0.0, 2.5]:
				aside = aside or piece.blocks(_focus + Vector3.UP * 0.8 + axes.x * side, axes.z)
		if aside != piece.is_aside:
			piece.step_aside(aside)


# Ground

func _build_ground() -> void:
	var grid := Layout.heights()
	const SIDE := Layout.SIDE
	const CELL := Layout.CELL
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var noise := FastNoiseLite.new()
	noise.seed = SEED + 1
	noise.frequency = 0.11
	for j in SIDE:
		for i in SIDE:
			var x := i * CELL - Layout.HALF
			var z := j * CELL - Layout.HALF
			points.append(Vector3(x, grid[j * SIDE + i], z))
			var dx := grid[j * SIDE + mini(i + 1, SIDE - 1)] - grid[j * SIDE + maxi(i - 1, 0)]
			var dz := grid[mini(j + 1, SIDE - 1) * SIDE + i] - grid[maxi(j - 1, 0) * SIDE + i]
			normals.append(Vector3(-dx, 2.0 * CELL, -dz).normalized())
			# Woodland floor in the hollow, mud by the cove, open turf in the east.
			var patch := noise.get_noise_2d(x, z)
			var wood := (1.0 - smoothstep(-3.0, 0.0, x)) * lerpf(0.95, 0.45, smoothstep(-1.0, 5.0, z))
			var mud := (1.0 - smoothstep(0.9, 2.4, Layout.lower_shore(x, z))) * (1.0 - smoothstep(-2.0, 0.5, x)) \
				* smoothstep(7.0, 10.0, z)
			var worn := maxf(Layout.road_weight(x, z), _court_share(x, z) * 0.8)
			colors.append(Color(worn, clampf(wood + patch * 0.6, 0.0, 1.0) * (1.0 - worn),
				mud * 0.85 * (1.0 - worn), 0.0))
	var faces := PackedVector3Array()
	var order := PackedInt32Array()
	for j in SIDE - 1:
		for i in SIDE - 1:
			var a := j * SIDE + i
			var b := a + 1
			var c := a + SIDE
			var d := c + 1
			if maxf(maxf(points[a].y, points[b].y), maxf(points[c].y, points[d].y)) <= Layout.ABYSS + 0.01:
				continue
			for k: int in [a, b, d, a, d, c]:
				order.append(k)
				faces.append(points[k])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var paint := Mats.make_terrain_material()
	_adopt(paint)
	_show(_terrain_base, "Ground", mesh, paint, true)

	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	_collide(_shared_body, shape, Transform3D.IDENTITY)


# Bridges, stairs and paving

## The modelled decks, and something solid under every deck.
func _build_decks() -> void:
	var batch := {}
	for deck in Layout.DECKS:
		var middle: Vector3 = (deck.from + deck.to) * 0.5
		if deck.kind == "bridge":
			# The model's own middle is where its two arms meet.
			var share := -Island.BRIDGE_U0 / (Island.BRIDGE_U1 - Island.BRIDGE_U0)
			middle = (deck.from as Vector3).lerp(deck.to, share)
			middle.y = deck.from.y
			var xf := Transform3D(Basis(Vector3.UP, _deck_yaw(deck)), middle)
			_stand(batch, "", "bridge", xf)
			for post in BRIDGE_POSTS:
				var y := Island.bridge_height(post.x) + 0.77
				_add_lamp("", xf * Vector3(post.x, y, post.y * 1.185), AMBER, 2.0, 5.0)
		elif deck.kind == "boardwalk":
			_stand(batch, "", "boardwalk_span", Transform3D(Basis(Vector3.UP, _deck_yaw(deck)), middle))
		_collide_deck(deck)
	for kind: String in batch:
		_draw_batch(_terrain_base, kind, batch[kind])


func _collide_deck(deck: Dictionary) -> void:
	var pieces := 14 if deck.kind == "bridge" else 6
	var kerb := _kerb_height(deck)
	const THICK := 0.5
	for k in pieces:
		var a := _deck_spot(deck, float(k) / pieces, 0.0)
		var b := _deck_spot(deck, (k + 1.0) / pieces, 0.0)
		var tilt := _along(a, b)
		var box := BoxShape3D.new()
		box.size = Vector3(deck.half * 2.0, THICK, a.distance_to(b) + 0.01)
		_collide(_shared_body, box, Transform3D(tilt, (a + b) * 0.5 - tilt.y * THICK * 0.5))
		if kerb <= 0.0:
			continue
		for side: float in [-1.0, 1.0]:
			var rail := BoxShape3D.new()
			rail.size = Vector3(0.2, kerb + 0.1, a.distance_to(b) + 0.02)
			_collide(_shared_body, rail, Transform3D(tilt,
				(a + b) * 0.5 + tilt.x * side * (deck.half - 0.1) + tilt.y * (kerb - 0.1) * 0.5))


func _kerb_height(deck: Dictionary) -> float:
	return {"bridge": 0.42, "causeway": 0.40, "stair": 0.26}.get(deck.kind, 0.0)


func _build_stonework() -> void:
	var kit := Builder.Kit.new(STONE)
	for deck in Layout.DECKS:
		if deck.kind == "stair":
			_lay_stair(kit, deck)
		elif deck.kind == "causeway":
			_lay_causeway(kit, deck, "mossy" if deck.id == "crossing" else "kerb")
	for plaza in PLAZAS:
		_pave(kit, plaza)
	_lay_cascade_lip(kit)
	_lay_lookout(kit)
	var group := _group("Stonework", _terrain_base)
	for m in kit.commit(group):
		_adopt(m)
	for node: MeshInstance3D in group.get_children():
		_triangles += _triangles_in(node.mesh)


func _lay_stair(kit: Builder.Kit, deck: Dictionary) -> void:
	var long := _deck_length(deck)
	var steps := maxi(2, roundi(absf(deck.to.y - deck.from.y) / 0.155))
	var tread := long / steps
	var basis := _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z))
	var wide: float = deck.half * 2.0 - 0.36
	for k in steps:
		var top := _deck_spot(deck, (k + 0.5) / steps, 0.0)
		kit.on("riser").box(top + Vector3.DOWN * 0.41, Vector3(wide, 0.72, tread), basis)
		kit.on("cobble").box(top + Vector3.DOWN * 0.025 - basis.z * 0.02, Vector3(wide, 0.05, tread + 0.04), basis)
	var tilt := _along(deck.from, deck.to)
	var middle: Vector3 = (deck.from + deck.to) * 0.5
	var slant: float = deck.from.distance_to(deck.to)
	for side: float in [-1.0, 1.0]:
		var foot: Vector3 = middle + tilt.x * side * (deck.half - 0.1)
		kit.on("kerb").box(foot + tilt.y * -0.22, Vector3(0.2, 0.84, slant + 0.1), tilt, 0.0, 0.30)
		kit.on("trim").box(foot + tilt.y * 0.23, Vector3(0.27, 0.08, slant + 0.16), tilt, 0.02)
		for end: Vector3 in [deck.from, deck.to]:
			var post: Vector3 = end + basis.x * side * (deck.half - 0.1)
			kit.on("kerb").box(post + Vector3.UP * 0.02, Vector3(0.32, 0.92, 0.32), basis, 0.0, 0.30)
			kit.on("trim").box(post + Vector3.UP * 0.53, Vector3(0.40, 0.10, 0.40), basis, 0.03)


## A stone span with one low arch over the water and uneven kerbs.
func _lay_causeway(kit: Builder.Kit, deck: Dictionary, stone: String) -> void:
	const PIECES := 26
	var long := _deck_length(deck)
	var level := Layout.UPPER_LEVEL if deck.id == "crossing" else Layout.LOWER_LEVEL
	var reach := long * 0.5 - 1.0
	var out: float = deck.half - 0.02
	var tops: Array[Vector3] = []
	var under := PackedFloat32Array()
	for k in PIECES + 1:
		var t := float(k) / PIECES
		var top := _deck_spot(deck, t, 0.0)
		var off := absf(t - 0.5) * long / reach
		var crown := Layout.deck_profile(deck, 0.5) - 0.42
		var spring := level - 0.5
		tops.append(top)
		under.append(level - 1.6 if off >= 1.0 else lerpf(spring, crown, sqrt(1.0 - off * off)))
	var basis := _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z))
	for k in PIECES:
		var a := tops[k]
		var b := tops[k + 1]
		var c := Vector3(b.x, under[k + 1], b.z)
		var d := Vector3(a.x, under[k], a.z)
		for side: float in [-1.0, 1.0]:
			var over := basis.x * side * out
			kit.on(stone).face([a + over, b + over, c + over, d + over], over)
		var wing := basis.x * out
		kit.on("riser").face([d - wing, d + wing, c + wing, c - wing], Vector3.DOWN)
		# A bed under the flags, or the water would show in the joints.
		var bed := Vector3.DOWN * 0.08
		kit.on("riser").face([a - wing + bed, a + wing + bed, b + wing + bed, b - wing + bed], Vector3.UP)
	# Broad flags, each a touch out of line.
	var flags := roundi(long / 0.62)
	for k in flags:
		var top := _deck_spot(deck, (k + 0.5) / flags, 0.0)
		var tilt := _along(_deck_spot(deck, float(k) / flags, 0.0), _deck_spot(deck, (k + 1.0) / flags, 0.0))
		var split := _rng.randf_range(-0.35, 0.35)
		var wide := out - 0.2
		for part: Vector2 in [Vector2(-wide, split), Vector2(split, wide)]:
			kit.on("cobble").box(top + tilt.x * (part.x + part.y) * 0.5 + tilt.y * -0.05,
				Vector3(part.y - part.x - 0.035, 0.12, long / flags - 0.035), tilt, 0.02)
	var blocks := roundi(long / 0.95)
	for side: float in [-1.0, 1.0]:
		for k in blocks:
			var at := _deck_spot(deck, (k + 0.5) / blocks, side * (deck.half - 0.1))
			var is_post := k == 0 or k == blocks - 1
			var high := 0.62 if is_post else 0.32 + _rng.randf_range(-0.04, 0.04)
			var thick := 0.30 if is_post else 0.22
			kit.on(stone).box(at + Vector3.UP * (high * 0.5 - 0.06), Vector3(thick, high + 0.12, long / blocks - 0.03),
				basis, 0.0, 0.30)
			kit.on("trim").box(at + Vector3.UP * (high + 0.03), Vector3(thick + 0.08, 0.08, long / blocks), basis, 0.02)


## Round floors of fitted cobbles: middle, radius.
const PLAZAS: Array[Vector3] = [Vector3(8.0, 9.2, 3.1), Vector3(8.0, -8.4, 3.6)]


func _on_plaza(at: Vector2, margin: float) -> bool:
	return PLAZAS.any(func(plaza: Vector3) -> bool:
		return at.distance_to(Vector2(plaza.x, plaza.y)) < plaza.z + margin)


func _pave(kit: Builder.Kit, plaza: Vector3) -> void:
	const COBBLE := 0.5
	var middle := Vector2(plaza.x, plaza.y)
	var side := ceili(plaza.z * 2.0 / COBBLE) + 6
	var sites := PackedVector2Array()
	for j in side:
		for i in side:
			sites.append(middle + Vector2(i - side * 0.5 + _rng.randf_range(-0.32, 0.32),
				j - side * 0.5 + _rng.randf_range(-0.32, 0.32)) * COBBLE)
	var top := Layout.terrain_height(middle.x, middle.y) + 0.025
	for k in sites.size():
		if sites[k].distance_to(middle) > plaza.z or _near_solid(sites[k], 0.0) or _near_deck(sites[k], 0.0):
			continue
		# None hang over a bank.
		if absf(Layout.terrain_height(sites[k].x, sites[k].y) + 0.025 - top) > 0.05 or _shore(sites[k].x, sites[k].y) < 1.0:
			continue
		var cell := Island.voronoi_cell(sites, k, side, COBBLE)
		var ring := PackedVector3Array()
		var lift := _rng.randf_range(0.0, 0.012)
		for p: Vector2 in cell.poly:
			# Drawn in a little, so dark joints show between the stones.
			var q: Vector2 = cell.site.lerp(p, 0.93)
			ring.append(Vector3(q.x, top + lift, q.y))
		kit.on("cobble").face(ring, Vector3.UP)
		for e in ring.size():
			if sites[cell.near[e]].distance_to(middle) <= plaza.z:
				continue
			var a := ring[e]
			var b := ring[(e + 1) % ring.size()]
			var out := (a + b) * 0.5 - Vector3(cell.site.x, a.y, cell.site.y)
			var drop := out.normalized() * 0.03 + Vector3.DOWN * 0.16
			kit.on("trim").face([a, b, b + drop, a + drop], out)


## Worn blocks the upper river spills between.
func _lay_cascade_lip(kit: Builder.Kit) -> void:
	for k in 7:
		var x := -3.35 + k * 0.66
		var shy := absf(k - 3.0) / 3.0
		var size := Vector3(0.62, 0.9, 0.7 + _rng.randf_range(-0.1, 0.1))
		var turn := Basis(Vector3.UP, _rng.randf_range(-0.12, 0.12))
		kit.on("riser").box(Vector3(x, Layout.UPPER_LEVEL - 0.52 + shy * shy * 0.55, Layout.CASCADE_LIP_Z - 0.25),
			size, turn, 0.05)


## The lookout's steps, flags, retaining walls and parapet.
func _lay_lookout(kit: Builder.Kit) -> void:
	const STEPS := 8
	const THICK := 0.3
	const PARAPET := 0.5
	# The walls stand just outside the raised ground and hide its steep sides.
	var west: float = LOOKOUT.west - THICK * 0.4
	var east: float = LOOKOUT.east + THICK * 0.4
	var south: float = LOOKOUT.south + THICK * 0.4
	var high: float = LOOKOUT.high
	var wide := east - west - THICK
	var middle := (west + east) * 0.5
	var tread: float = (LOOKOUT.north - LOOKOUT.foot) / STEPS
	for k in STEPS:
		var top := Vector3(middle, lerpf(LOOKOUT.low, high, (k + 0.5) / STEPS) + 0.05, LOOKOUT.foot + (k + 0.5) * tread)
		kit.on("riser").box(top + Vector3.DOWN * 0.31, Vector3(wide, 0.52, tread))
		kit.on("cobble").box(top + Vector3(0.0, -0.025, -0.02), Vector3(wide, 0.05, tread + 0.04))
	var flag := Vector2(wide / 4.0, (south - THICK * 0.5 - LOOKOUT.north) / 3.0)
	for j in 3:
		for i in 4:
			kit.on("cobble").box(Vector3(west + THICK * 0.5 + (i + 0.5) * flag.x, high - 0.03, LOOKOUT.north + (j + 0.5) * flag.y),
				Vector3(flag.x - 0.03, 0.10, flag.y - 0.03), Basis.IDENTITY, 0.02)

	var back: float = LOOKOUT.foot + 0.85
	var long := (south - back) * 0.5
	# x, z, half width, half depth, foot
	var walls: Array[Array] = [
		[middle, south, (east - west + THICK) * 0.5, THICK * 0.5, 0.3],
		[west, south - long, THICK * 0.5, long, 0.9],
		[east, south - long, THICK * 0.5, long, 0.9],
	]
	for wall in walls:
		var tall: float = high + PARAPET - wall[4]
		kit.on("kerb").box(Vector3(wall[0], wall[4] + tall * 0.5, wall[1]), Vector3(wall[2] * 2.0, tall, wall[3] * 2.0),
			Basis.IDENTITY, 0.0, 0.30)
		kit.on("trim").box(Vector3(wall[0], high + PARAPET + 0.03, wall[1]),
			Vector3(wall[2] * 2.0 + 0.1, 0.1, wall[3] * 2.0 + 0.1), Basis.IDENTITY, 0.03)
		_add_solid("", Transform3D(Basis.IDENTITY, Vector3(wall[0], 0.0, wall[1])),
			[0.0, 0.0, wall[2], wall[3], wall[4], high + PARAPET + 0.08])
	for k in 4:
		kit.on("riser").box(Vector3(lerpf(west, east, k / 3.0), 1.2, south + 0.26), Vector3(0.42, 2.0, 0.5), Basis.IDENTITY, 0.18)
	for x: float in [west, east]:
		for z: float in [south, back]:
			kit.on("kerb").box(Vector3(x, high + 0.3, z), Vector3(0.42, 0.9, 0.42), Basis.IDENTITY, 0.0, 0.30)
			kit.on("trim").box(Vector3(x, high + 0.8, z), Vector3(0.52, 0.12, 0.52), Basis.IDENTITY, 0.04)


func _deck_length(deck: Dictionary) -> float:
	return Vector2(deck.to.x - deck.from.x, deck.to.z - deck.from.z).length()


## Turns a model's +X to run from one end of the deck to the other.
func _deck_yaw(deck: Dictionary) -> float:
	return atan2(-(deck.to.z - deck.from.z), deck.to.x - deck.from.x)


func _deck_spot(deck: Dictionary, t: float, side: float) -> Vector3:
	var at: Vector3 = (deck.from as Vector3).lerp(deck.to, t)
	at.y = Layout.deck_profile(deck, t)
	return at + _along(deck.from, Vector3(deck.to.x, deck.from.y, deck.to.z)).x * side


## Axes with Z running from `a` to `b` and X level across it.
static func _along(a: Vector3, b: Vector3) -> Basis:
	var ahead := (b - a).normalized()
	var across := Vector3.UP.cross(ahead).normalized()
	return Basis(across, ahead.cross(across), ahead)


# Water

func _build_water() -> void:
	var river := Mats.make_water_material({"flow_speed": 1.3})
	_adopt(river)
	_lay_sheet("UpperRiver", river, Layout.UPPER_LEVEL, Rect2(-4.4, -18.8, 6.0, 14.0), true)
	_lay_sheet("CobaltRiver", river, Layout.LOWER_LEVEL, Rect2(-9.2, -4.4, 29.6, 24.8), false)

	var falls := ShaderMaterial.new()
	falls.shader = load(FALL_SHADER)
	falls.set_shader_parameter("is_waterfall", 1.0)
	falls.set_shader_parameter("reveal", 0.0)
	falls.set_shader_parameter("clock", 0.0)
	falls.render_priority = 1
	reveal_materials.append(falls)
	_fall_paints.append(falls)
	var splash := Mats.make_water_material({"is_splash": 1.0})
	splash.render_priority = 2
	_adopt(splash)

	# The twins drop out of the north rim, the cascade joins the two rivers, and the rest
	# runs off the island into the dark.
	_hang_fall("WestFall", falls, Vector3(-2.55, Layout.FEEDER_LEVEL, -18.72), 0.0, 1.05, Layout.UPPER_LEVEL, 0.8)
	_hang_fall("EastFall", falls, Vector3(-0.67, Layout.FEEDER_LEVEL, -18.72), 0.0, 1.05, Layout.UPPER_LEVEL, 0.8)
	_hang_fall("Cascade", falls, Vector3(-1.37, Layout.UPPER_LEVEL, Layout.CASCADE_LIP_Z), 0.0, 3.0,
		Layout.LOWER_LEVEL, 0.65)
	_hang_fall("EastOutfall", falls, Vector3(Layout.OUTFALL, Layout.LOWER_LEVEL, 4.1), PI * 0.5, 3.3, -8.5, 0.9)
	_hang_fall("SouthOutfall", falls, Vector3(-1.45, Layout.LOWER_LEVEL, Layout.OUTFALL), 0.0, 2.9, -8.5, 0.9)
	_spread_splash("TwinSplash", splash, Vector3(-1.6, Layout.UPPER_LEVEL + 0.04, -17.75), Vector2(1.7, 0.9))
	_spread_splash("CascadeSplash", splash, Vector3(-1.37, Layout.LOWER_LEVEL + 0.04, -3.9), Vector2(1.9, 1.1))


## A flat sheet that runs a little way in under the banks, which hide its ragged edge.
func _lay_sheet(title: String, paint: Material, level: float, area: Rect2, is_upper: bool) -> void:
	const STEP := 0.4
	var cols := roundi(area.size.x / STEP) + 1
	var rows := roundi(area.size.y / STEP) + 1
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	var banks := PackedVector2Array()
	var depths := PackedVector2Array()
	for j in rows:
		for i in cols:
			var x := area.position.x + i * STEP
			var z := area.position.y + j * STEP
			var course := Layout._course(Layout.UPPER_RIVER, x, z) if is_upper else _lower_course(x, z)
			points.append(Vector3(x, level, z))
			colors.append(Color(0.5 + course.z * 0.5, 0.5 + course.w * 0.5, 0.0))
			banks.append(Vector2(course.x, course.y))
			var foot := -17.8 if is_upper else -3.8
			var churn := exp(-pow((z - foot) / 1.1, 2.0)) if absf(x + 1.4) < 2.4 else 0.0
			depths.append(Vector2(maxf(level - Layout.terrain_height(x, z), 0.0), churn))
	var order := PackedInt32Array()
	for j in rows - 1:
		for i in cols - 1:
			var a := j * cols + i
			var corners := [a, a + 1, a + cols + 1, a, a + cols + 1, a + cols]
			if corners.any(func(k: int) -> bool: return banks[k].x < 0.1):
				order.append_array(PackedInt32Array(corners))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = banks
	arrays[Mesh.ARRAY_TEX_UV2] = depths
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_show(_water, title, mesh, paint, false)


## The arm of the lower water that owns a spot. Distances run on from the basin, so the
## ripples meet where the arms part.
func _lower_course(x: float, z: float) -> Vector4:
	var east := Layout._course(Layout.EAST_RIVER, x, z)
	var south := Layout._course(Layout.SOUTH_RIVER, x, z)
	south.y += 2.1
	var pool := Layout._course(Layout.COVE_POOL, x, z)
	if pool.x < minf(east.x, south.x):
		return Vector4(pool.x, 18.2 - pool.y, 0.0, 0.0)
	return east if east.x < south.x else south


## A sheet falling from `lip`, thrown forward (yaw 0 is south) by up to `throw`.
func _hang_fall(title: String, paint: Material, lip: Vector3, yaw: float, wide: float, foot: float, throw: float) -> void:
	const RIBS := 10
	var turn := Basis(Vector3.UP, yaw)
	# Metres before the lip or shares of the throw past it, then share of the drop.
	var curve: Array[Vector2] = [Vector2(-1.3, 0.0), Vector2(-0.12, 0.0), Vector2(0.22, 0.07), Vector2(0.46, 0.25),
		Vector2(0.74, 0.55), Vector2(1.0, 1.02)]
	var drop := lip.y - foot
	var run := PackedFloat32Array([0.0])
	for k in range(1, curve.size()):
		run.append(run[-1] + Vector2(curve[k].x - curve[k - 1].x, (curve[k].y - curve[k - 1].y) * drop).length())
	var brush := Builder.Brush.new()
	for r in RIBS:
		for k in range(1, curve.size()):
			var points := PackedVector3Array()
			var uvs := PackedVector2Array()
			for c: Vector2i in [Vector2i(r, k - 1), Vector2i(r + 1, k - 1), Vector2i(r + 1, k), Vector2i(r, k)]:
				var s := float(c.x) / RIBS
				var bend := curve[c.y]
				var ahead := bend.x if bend.x < 0.0 else bend.x * throw
				ahead += 0.10 * sin(s * PI) * float(c.y > 2) + 0.05 * sin(c.x * 2.4) * float(c.y > 1)
				points.append(lip + turn * Vector3((s - 0.5) * wide, 0.015 - bend.y * drop, ahead))
				uvs.append(Vector2(s, run[c.y] / run[-1]))
			brush.face_uv(points, uvs, turn.z + Vector3.UP * 0.6)
	_show(_water, title, brush.mesh(), paint, false)


func _spread_splash(title: String, paint: Material, at: Vector3, reach: Vector2) -> void:
	const PARTS := 20
	var brush := Builder.Brush.new()
	for k in PARTS:
		var a := k * TAU / PARTS
		var b := (k + 1) * TAU / PARTS
		brush.face_uv([at, at + Vector3(cos(a) * reach.x, 0.0, sin(a) * reach.y),
			at + Vector3(cos(b) * reach.x, 0.0, sin(b) * reach.y)],
			[Vector2((k + 0.5) / PARTS, 0.0), Vector2(float(k) / PARTS, 1.0), Vector2((k + 1.0) / PARTS, 1.0)], Vector3.UP)
	_show(_water, title, brush.mesh(), paint, false)


# Lights

func _make_light_pool() -> void:
	_slots.resize(POOL_SIZE)
	_levels.resize(POOL_SIZE)
	for k in POOL_SIZE:
		var light := OmniLight3D.new()
		light.name = "Light_%d" % k
		light.light_specular = 0.3
		light.omni_attenuation = 1.2
		light.shadow_enabled = k < SHADOW_LIGHTS
		if light.shadow_enabled:
			light.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
			light.shadow_bias = 0.06
		light.visible = false
		add_child(light)
		light_pool.append(light)


## Lends the pooled lights to the nearest lamps. A light fades out before it moves on.
func _update_lights(dt: float) -> void:
	_pick_wait -= dt
	var jumped := _focus.distance_to(_light_focus) > LIGHT_JUMP or not _light_focus.is_finite()
	_light_focus = _focus
	if jumped or _pick_wait <= 0.0:
		_pick_wait = LIGHT_PICK_EVERY
		_pick_lamps()
	for k in light_pool.size():
		var wanted := _wanted_heroes if k < SHADOW_LIGHTS else _wanted
		var kept := _slots[k] != null and wanted.has(_slots[k])
		_levels[k] = move_toward(_levels[k], 1.0 if kept else 0.0, dt / LIGHT_FADE)
		if not kept and (jumped or _levels[k] <= 0.0):
			_slots[k] = null
			_levels[k] = 0.0
			for lamp in wanted:
				if not _slots.has(lamp):
					_slots[k] = lamp
					_levels[k] = 1.0 if jumped else 0.0
					break
		var lamp := _slots[k]
		var light := light_pool[k]
		light.visible = lamp != null
		if lamp == null:
			continue
		light.position = lamp.at
		light.omni_range = lamp.reach
		light.light_color = lamp.color if lamp.is_flame else lamp.color.lerp(PHOSPHOR, reveal)
		light.light_energy = lamp.energy * _levels[k] * _flicker(lamp)


func _pick_lamps() -> void:
	var near: Array[Vector2] = []
	for k in _lamps.size():
		if _is_awake(_lamps[k].home):
			near.append(Vector2(_lamps[k].at.distance_squared_to(_focus), k))
	near.sort()
	_wanted.clear()
	_wanted_heroes.clear()
	for pick in near:
		var lamp := _lamps[int(pick.y)]
		if lamp.is_hero and _wanted_heroes.size() < SHADOW_LIGHTS:
			_wanted_heroes.append(lamp)
		elif _wanted.size() < POOL_SIZE - SHADOW_LIGHTS:
			_wanted.append(lamp)


func _flicker(lamp: Lamp) -> float:
	if lamp.is_flame:
		return 0.92 + 0.05 * sin(_clock * 9.1 + lamp.phase) + 0.05 * sin(_clock * 5.3 + lamp.phase * 2.7)
	return 0.92 + 0.08 * sin(_clock * 1.6 + lamp.phase)


# Small life

func _build_ambience() -> void:
	var group := _group("Ambience", self)
	for kind: String in ["fireflies", "moths", "petals", "mist"]:
		_swarms[kind] = Swarm.new()
	_place_fireflies(_swarms.fireflies)
	_place_moths(_swarms.moths)
	_place_petals(_swarms.petals)
	_place_mist(_swarms.mist)
	_release(group, "Fireflies", _swarms.fireflies, Ambience._firefly_mesh(),
		Ambience._bug_paint(Color(1.3, 1.3, 1.3), true))
	_release(group, "Moths", _swarms.moths, Ambience._moth_mesh(), Ambience._bug_paint(Color(0.85, 0.85, 0.85)))
	_release(group, "Petals", _swarms.petals, Ambience._petal_mesh(), Ambience._bug_paint(Color(0.8, 0.8, 0.8)))
	_release(group, "Mist", _swarms.mist, Ambience._mist_mesh(), Ambience._mist_paint())


func _release(group: Node3D, title: String, swarm: Swarm, mesh: Mesh, paint: Material) -> void:
	mesh.surface_set_material(0, paint)
	swarm.buffer.resize(swarm.members.size() * 16)
	for k in swarm.members.size():
		swarm.members[k].slot = k * 16
		swarm.members[k].paint(swarm.buffer, swarm.members[k].color)
	var flock := MultiMesh.new()
	flock.transform_format = MultiMesh.TRANSFORM_3D
	flock.use_colors = true
	flock.mesh = mesh
	flock.custom_aabb = AABB(Vector3(-24.0, -9.0, -24.0), Vector3(48.0, 24.0, 48.0))
	flock.instance_count = swarm.members.size()
	swarm.node = MultiMeshInstance3D.new()
	swarm.node.name = title
	swarm.node.multimesh = flock
	swarm.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	group.add_child(swarm.node)


func _place_fireflies(swarm: Swarm) -> void:
	for id: String in FIREFLIES:
		var middle: Vector2 = Layout.get_region(id).center
		for k in FIREFLIES[id]:
			var fly := Ambience.Firefly.new()
			var at := middle
			var wide := Vector2(_rng.randf_range(0.7, 1.6), _rng.randf_range(0.7, 1.6))
			var floor_y := 0.0
			for turn in 40:
				at = middle + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * 9.0 * sqrt(_rng.randf())
				floor_y = -INF
				var bed := INF
				for i in 9:
					var way := Vector2.from_angle(i * TAU / 8.0) * float(i < 8)
					var p := at + way * wide
					var y := maxf(Layout.get_ground_height(p.x, p.y), Layout.get_water_height(p.x, p.y))
					floor_y = maxf(floor_y, y)
					bed = minf(bed, y)
				if floor_y - bed < 0.7 and Layout.edge_distance(at.x, at.y) > 3.5:
					break
			var lift := _rng.randf_range(0.2, 0.45)
			fly.home = Vector3(at.x, floor_y + 0.4 + lift + _rng.randf_range(0.0, 0.7), at.y)
			fly.sway = Vector3(wide.x, lift, wide.y)
			fly.color = Ambience.CYAN if _rng.randf() < 0.3 else Ambience.GOLD
			fly.size = _rng.randf_range(0.026, 0.034)
			fly.start = _rng.randf_range(0.0, TAU)
			fly.skew = _rng.randf_range(0.0, TAU)
			fly.across = 1.0 if _rng.randf() < 0.5 else 2.0
			fly.lift = 2.0 if _rng.randf() < 0.5 else 3.0
			var reach := Vector3(fly.sway.x, fly.sway.y * fly.lift, fly.sway.z * fly.across).length() / sqrt(2.0)
			fly.turn = _rng.randf_range(0.38, 0.68) / reach
			fly.beat = 1.0 / _rng.randf_range(2.6, 5.2)
			fly.lag = _rng.randf()
			fly.glow_share = _rng.randf_range(0.55, 0.65)
			swarm.members.append(fly)
			swarm.homes.append(id)


func _place_moths(swarm: Swarm) -> void:
	var flames := _lamps.filter(func(lamp: Lamp) -> bool: return lamp.is_flame)
	for k in MOTHS:
		# Spread them over the lamps of all pockets.
		var lamp: Lamp = flames[(k * 7) % flames.size()]
		var moth := Ambience.Moth.new()
		moth.home = lamp.at + Vector3.UP * _rng.randf_range(-0.1, 0.35)
		moth.near = _rng.randf_range(0.35, 0.5)
		moth.far = _rng.randf_range(0.7, 1.1)
		moth.turn = _rng.randf_range(0.7, 1.25) / ((moth.near + moth.far) * 0.5) * (1.0 if _rng.randf() < 0.5 else -1.0)
		moth.stray = _rng.randf_range(1.3, 2.7)
		moth.start = _rng.randf_range(0.0, TAU)
		moth.flap = TAU * _rng.randf_range(12.0, 16.0)
		moth.size = _rng.randf_range(0.038, 0.048)
		moth.color = Ambience.MOTH_COLORS[k % 2]
		swarm.members.append(moth)
		swarm.homes.append(lamp.home)


## Petals come down from the three great violet crowns.
func _place_petals(swarm: Swarm) -> void:
	var crowns: Array[Array] = []
	for id: String in DRESSING:
		for piece: Array in DRESSING[id]:
			if piece[0] == "tree_hero":
				crowns.append([id, Vector2(piece[1], piece[2]), piece[4]])
	for k in PETALS:
		var crown := crowns[k % crowns.size()]
		var away := sqrt(_rng.randf_range(1.0, 7.5)) * float(crown[2])
		var at: Vector2 = crown[1] + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * away
		var petal := Ambience.Petal.new()
		petal.swing = _rng.randf_range(0.2, 0.45)
		petal.home = Vector3(at.x, maxf(Layout.get_ground_height(at.x, at.y), Layout.get_water_height(at.x, at.y)), at.y)
		petal.pace = _rng.randf_range(0.07, 0.12)
		petal.lag = _rng.randf()
		petal.rock = _rng.randf_range(1.0, 1.9)
		petal.yaw = _rng.randf_range(0.0, TAU)
		petal.size = _rng.randf_range(0.055, 0.085)
		petal.color = Ambience.PETAL_COLORS[k % 2]
		swarm.members.append(petal)
		swarm.homes.append(crown[0])


## Low ribbons over the water, and a few about the ankles in the cove.
func _place_mist(swarm: Swarm) -> void:
	for k in MIST_WATER + MIST_COVE:
		var on_land := k >= MIST_WATER
		var wisp := Ambience.Wisp.new()
		wisp.half = Vector2(_rng.randf_range(1.2, 2.0), _rng.randf_range(0.45, 0.75))
		wisp.drift = _rng.randf_range(0.3, 0.8)
		wisp.turn = _rng.randf_range(0.1, 0.2)
		wisp.start = _rng.randf_range(0.0, TAU)
		wisp.color = Ambience.RIVER_MIST
		var found := false
		for turn in 400:
			var at := Vector2(-9.5, 11.0) + Vector2(_rng.randf_range(-6.0, 5.0), _rng.randf_range(-4.0, 6.0))
			var along := Vector2.from_angle(_rng.randf_range(0.0, TAU))
			if not on_land:
				var line := Layout.EAST_RIVER if k % 3 == 0 else Layout.SOUTH_RIVER
				if k % 6 == 1:
					line = Layout.UPPER_RIVER
				var bend := _rng.randi() % (line.size() - 2)
				var a := Vector2(line[bend].x, line[bend].y)
				var b := Vector2(line[bend + 1].x, line[bend + 1].y)
				along = (b - a).normalized()
				at = a.lerp(b, _rng.randf()) + along.orthogonal() * _rng.randf_range(-0.7, 0.7)
			var level := _surface(at)
			var clear := true
			for i: float in [-1.0, -0.5, 0.0, 0.5, 1.0]:
				for j: float in [-1.0, 0.0, 1.0]:
					var p := at + along * i * (wisp.half.x + wisp.drift) + along.orthogonal() * j * wisp.half.y
					clear = clear and absf(_surface(p) - level) < 0.12
			if not clear:
				continue
			wisp.home = Vector3(at.x, level + _rng.randf_range(0.18, 0.3), at.y)
			wisp.along = along
			found = true
			break
		if not found:
			push_error("no room for mist")
			continue
		swarm.members.append(wisp)
		swarm.homes.append(Layout.get_region_at(wisp.home.x, wisp.home.z).id if on_land else "")


func _surface(at: Vector2) -> float:
	return maxf(Layout.get_ground_height(at.x, at.y), Layout.get_water_height(at.x, at.y))


# Nodes

func _group(title: String, parent: Node3D) -> Node3D:
	var node := Node3D.new()
	node.name = title
	parent.add_child(node)
	return node


func _show(parent: Node3D, title: String, mesh: Mesh, paint: Material, casts: bool) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = paint
	if not casts:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	if parent == _terrain_base or parent == _water:
		_triangles += _triangles_in(mesh)
	return node


func _body(title: String, parent: Node3D) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = SOLID_LAYER
	body.collision_mask = 0
	parent.add_child(body)
	return body


func _collide(body: StaticBody3D, shape: Shape3D, at: Transform3D) -> void:
	var node := CollisionShape3D.new()
	node.shape = shape
	node.transform = at
	body.add_child(node)
	_colliders += 1
