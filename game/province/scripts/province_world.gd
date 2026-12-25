extends Node3D
## Everything that stands on the province's ground: the Citadel, bridges, waystones and
## camps, the woods between them, what blocks a walker or a bolt, and the lights.
##
## Call build(terrain) once, then update_streaming() and step() every frame. The layout
## comes out the same every run.
##
## Big pieces are nodes of their own. Trees, boulders, crystals, lanterns and braziers are
## drawn in MultiMesh batches, one per kind and 128 m square.

const Data := preload("res://province/scripts/province_data.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")

const MODEL_DIR := "res://province/assets/models/"
const GATEWAY := "res://diorama/assets/lookdev_v2/waystone_gateway.glb"
const SEED := 1441
const SOLID_LAYER := 1

## Matches the ground's streaming radius, so nothing stands where the ground is hidden.
const STREAM_CHUNKS := 3
## Chunks along one side of a batch.
const BATCH_CHUNKS := 2
const NOWHERE := 1.0e6

const AMBER := Color("ffb040")
const CYAN := Color("3fd0ff")
const PHOSPHOR := Color("68ffae")

const POOL_SIZE := 10
const LIGHT_REACH := 60.0
const LIGHT_FADE := 0.35
const LIGHT_PICK_EVERY := 0.15
## A focus that moves this far in one go was a warp: the lights switch over at once.
const LIGHT_JUMP := 20.0

## What each model blocks, in its own axes: x, z, half width, half depth, bottom, top.
## A half depth of 0 makes a round post with the half width as its radius.
const SOLIDS := {
	"citadel_keep": [[0.0, 0.0, 8.3, 10.0, -0.8, 20.0], [0.0, -0.6, 12.0, 4.4, -0.8, 14.0]],
	"citadel_wall": [[0.0, 0.0, 8.0, 1.4, -0.8, 6.5]],
	"citadel_tower": [[0.0, 0.0, 3.4, 0.0, -0.8, 12.5]],
	"citadel_gatehouse": [[-5.45, 0.0, 2.55, 2.75, -0.8, 9.0], [5.45, 0.0, 2.55, 2.75, -0.8, 9.0],
		[0.0, 0.0, 2.9, 2.75, 4.8, 9.0]],
	"collegium_hall": [[0.0, 0.0, 9.0, 5.0, -0.8, 12.5]],
	"aqueduct_bay": [[-3.75, 0.0, 1.35, 1.6, -0.8, 8.0], [3.75, 0.0, 1.35, 1.6, -0.8, 8.0],
		[0.0, 0.0, 2.4, 1.6, 6.0, 8.0]],
	"aqueduct_cistern": [[0.0, 0.0, 3.5, 0.0, -0.5, 1.8]],
	"stilt_hut": [[0.0, 0.0, 3.0, 3.0, -2.2, 7.4]],
	# The gaps between the wreck's ribs stay open.
	"monolith_wreck": [[-6.0, 0.4, 6.7, 3.0, -0.8, 5.0], [-1.0, -3.5, 4.0, 1.0, -0.8, 4.0], [3.5, 2.0, 1.6, 3.0, -0.8, 7.0],
		[9.0, -3.4, 3.7, 1.2, -0.8, 8.0], [11.5, 1.0, 1.3, 4.0, -0.8, 10.0]],
	"astral_spire": [[0.0, 0.0, 3.5, 0.0, -0.8, 22.0]],
	"waystone_gateway": [[-1.6, 0.0, 0.55, 0.5, -0.2, 4.5], [1.6, 0.0, 0.55, 0.5, -0.2, 4.5]],
	"tree_jungle_hero": [[0.0, 0.0, 1.1, 0.0, -1.0, 7.0]],
	"tree_jungle_med": [[0.0, 0.0, 0.6, 0.0, -0.9, 4.5]],
	"tree_bog_cypress": [[0.0, 0.0, 0.8, 0.0, -1.2, 5.0]],
	"cliff_boulder": [[0.1, 0.1, 2.1, 1.6, -0.9, 2.8]],
	"crystal_node": [[0.0, 0.0, 0.65, 0.0, -0.2, 2.0]],
	"camp_brazier": [[0.0, 0.0, 0.4, 0.0, -0.1, 1.0]],
	"outpost_shack": [[0.0, 0.1, 1.9, 1.7, -0.5, 4.8]],
	"ruin_wall": [[0.0, 0.0, 2.0, 0.55, -0.35, 2.7]],
	"timber_fence": [[0.0, 0.0, 1.6, 0.25, -0.25, 1.18]],
	"roadside_shrine": [[0.0, 0.0, 0.65, 0.65, -0.35, 2.65]],
	"loot_chest": [[0.0, 0.0, 0.52, 0.36, -0.05, 0.76]],
}

## Where each model gives light, in its own axes: place, colour, energy, range.
const LAMPS := {
	"citadel_keep": [[Vector3(-1.7, 2.6, 10.0), AMBER, 1.8, 9.0], [Vector3(1.7, 2.6, 10.0), AMBER, 1.8, 9.0]],
	"citadel_gatehouse": [[Vector3(-3.4, 3.5, 2.9), AMBER, 1.6, 9.0], [Vector3(3.4, 3.5, 2.9), AMBER, 1.6, 9.0],
		[Vector3(-3.4, 3.5, -2.9), AMBER, 1.6, 9.0], [Vector3(3.4, 3.5, -2.9), AMBER, 1.6, 9.0]],
	"bridge_span": [[Vector3(-8.0, 3.3, 1.7), AMBER, 1.5, 8.0], [Vector3(0.0, 3.9, 1.7), AMBER, 1.5, 8.0],
		[Vector3(8.0, 3.3, 1.7), AMBER, 1.5, 8.0], [Vector3(-8.0, 3.3, -1.7), AMBER, 1.5, 8.0],
		[Vector3(0.0, 3.9, -1.7), AMBER, 1.5, 8.0], [Vector3(8.0, 3.3, -1.7), AMBER, 1.5, 8.0]],
	"collegium_hall": [[Vector3(-2.45, 1.7, 5.2), AMBER, 1.5, 8.0], [Vector3(2.45, 1.7, 5.2), AMBER, 1.5, 8.0]],
	"stilt_hut": [[Vector3(-2.3, 3.0, 2.9), AMBER, 1.4, 7.0]],
	"boardwalk_span": [[Vector3(2.7, 1.5, 1.3), AMBER, 1.1, 6.0]],
	"waystone_gateway": [[Vector3(0.0, 1.8, 0.8), CYAN, 2.2, 10.0], [Vector3(0.0, 1.2, 2.0), AMBER, 1.0, 6.0]],
	"crystal_node": [[Vector3(0.0, 1.3, 0.0), CYAN, 1.3, 6.5]],
	"camp_lantern": [[Vector3(0.7, 1.9, 0.0), AMBER, 1.6, 8.0]],
	"camp_brazier": [[Vector3(0.0, 1.2, 0.0), AMBER, 2.3, 10.0]],
	"outpost_shack": [[Vector3(0.0, 1.8, 2.15), AMBER, 2.1, 9.5]],
	"roadside_shrine": [[Vector3(0.0, 1.8, 0.35), AMBER, 2.0, 9.0]],
}

const BATCHED: Array[String] = ["tree_jungle_hero", "tree_jungle_med", "tree_bog_cypress", "cliff_boulder",
	"crystal_node", "camp_lantern", "camp_brazier", "piling",
	"fern_clump", "bog_reeds", "shroom_cluster", "gnarled_root"]
const UNDERGROWTH := {"fern_clump": 280, "bog_reeds": 160, "shroom_cluster": 120, "gnarled_root": 80}

const HUT_DECK := 1.6
const BOARD_LENGTH := 6.0
const LANDING := 2.8
const BOG_DECK := 3.1
const PIER_DECK := 2.7
const CISTERN_WATER := 0.85

## How far growth keeps from a place's middle, where the place itself is overgrown.
## Everywhere else it stops at the edge of the pad.
const GLADES := {"gnarled_jungle": 9.0, "fallen_monolith": 20.0, "plumwood_camp": 17.0, "blightmire": 9.0, "stilt_coven": 17.0}

const SOLID_CELL := 8.0
const WAYSTONE_SPIN := 0.45

## Every ShaderMaterial in use, for the reveal and the clock.
var reveal_materials: Array[ShaderMaterial] = []
## Where everything in the batches stands: kind -> Array[Transform3D], in world space.
var placements := {}
## Landmark nodes by the place they belong to: id -> Array[Node3D].
var landmarks := {}
var bridges: Array[Node3D] = []
var waystones: Array[Node3D] = []
var cistern_waters: Array[MeshInstance3D] = []
var lamps: Array[Lamp] = []
var light_pool: Array[OmniLight3D] = []
var reveal := 0.0

var _height_at: Callable = Terrain.sample_height
var _rng := RandomNumberGenerator.new()
var _built := false
var _build_ms := 0
var _here := ""
var _pieces := {}
var _landmark_triangles := 0
var _batch_triangles := 0
var _understory_triangles := 0
var _density_batches: Array[MultiMesh] = []
var _clean_counts: Array[int] = []
var west_density_mode := "lush":
	set(mode):
		west_density_mode = "clean" if mode == "clean" else "lush"
		for i in _density_batches.size():
			_density_batches[i].visible_instance_count = _clean_counts[i] if west_density_mode == "clean" else -1

var _solids: Array[Solid] = []
var _solid_grid := {}
var _decks: Array[Deck] = []
## Pools on the ground: x, z and radius.
var _pools: Array[Vector3] = []

## Nodes that come and go with the ground, and the first and last chunk each stands on.
var _homed: Array[Node3D] = []
var _homes: Array[Rect2i] = []
var _middle := Vector2i(-1000, 0)

var _basin_water: ShaderMaterial
var _halos: Array[MeshInstance3D] = []
var _circuit: BaseMaterial3D
var _veil: BaseMaterial3D
var _halo: BaseMaterial3D
var _veil_energy := 0.0
var _halo_energy := 0.0
var _circuit_energy := 0.0

var _clock := 0.0
var _glow_clock := 0.0
var _light_clock := 0.0
var _pick_wait := 0.0
var _light_focus := Vector3(NOWHERE, 0.0, 0.0)
var _wanted: Array[Lamp] = []
var _slots: Array[Lamp] = []
var _levels := PackedFloat32Array()


## A footprint that stops walkers and bolts. `hz` is 0 for a round one.
class Solid:
	var x := 0.0
	var z := 0.0
	var hx := 0.0
	var hz := 0.0
	var yaw := 0.0
	var turn := Vector2.RIGHT           ## cosine and sine of the yaw
	var low := 0.0
	var high := 0.0

	func touches(px: float, pz: float, radius: float) -> bool:
		var dx := px - x
		var dz := pz - z
		if hz == 0.0:
			return dx * dx + dz * dz < (hx + radius) * (hx + radius)
		var out_x := maxf(absf(dx * turn.x - dz * turn.y) - hx, 0.0)
		var out_z := maxf(absf(dx * turn.y + dz * turn.x) - hz, 0.0)
		return out_x * out_x + out_z * out_z < maxf(radius * radius, 1e-9)


## A plank deck between two points, flat across.
class Deck:
	var from := Vector3.ZERO
	var to := Vector3.ZERO
	var half := 0.0


## Something that could be lit by one of the pooled lights.
class Lamp:
	var pos := Vector3.ZERO
	var color := Color.WHITE
	var energy := 0.0
	var reach := 0.0
	var phase := 0.0
	var is_flame := false


## Puts everything on the ground. Does nothing the second time.
func build(terrain: Terrain) -> void:
	if _built:
		return
	_built = true
	var began := Time.get_ticks_msec()
	_height_at = Callable(terrain, "sample_height")
	_rng.seed = SEED
	for kind in BATCHED:
		placements[kind] = [] as Array[Transform3D]

	_place_bridges()
	_place_waystones()
	_place_citadel()
	_place_center()
	_place_north_west()
	_place_north_east()
	_place_swamp()
	_place_south()
	_here = ""
	_line_roads()
	_grow_wilds()
	# Preserve the original scatter sequence on both banks.
	terrain.build()
	if terrain.material.get_shader_parameter("west_lanes") == null:
		terrain.material.set_shader_parameter("west_lanes", _west_lanes())
	_place_west()
	_grow_west()

	_make_batches()
	set_west_density_mode(west_density_mode)
	_make_colliders()
	_make_light_pool()
	set_reveal(reveal)
	_build_ms = Time.get_ticks_msec() - began


# Every frame

## Shows what stands near a spot and moves the lights and waystones along.
func update_streaming(focus_pos: Vector3, dt: float) -> void:
	var middle := Terrain.chunk_of(focus_pos)
	if middle != _middle:
		_middle = middle
		var near := Rect2i(middle, Vector2i.ONE).grow(STREAM_CHUNKS)
		for k in _homed.size():
			_homed[k].visible = near.encloses(_homes[k])
	_glow_clock += dt
	for k in _halos.size():
		var spin := _glow_clock * WAYSTONE_SPIN + k * 1.3
		_halos[k].rotation = Vector3(0.0, spin, 0.0)
	_glow_waystones()
	update_lights(focus_pos, dt)


## 0 is magic, 1 is the machine underneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", reveal)
	_glow_waystones()
	for k in light_pool.size():
		if _slots[k] != null:
			light_pool[k].light_color = _lamp_color(_slots[k])


func step(dt: float) -> void:
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)


## Safe before or after build. Both modes use the same transforms and collision map.
func set_west_density_mode(mode: String) -> void:
	west_density_mode = mode


func get_stats() -> Dictionary:
	var counts := {}
	var scattered := 0
	for kind in BATCHED:
		counts[kind] = placements[kind].size()
		if west_density_mode == "clean" and UNDERGROWTH.has(kind):
			counts[kind] = counts[kind] >> 1
		if kind != "piling":
			scattered += counts[kind]
	var pieces := 0
	for id: String in landmarks:
		pieces += landmarks[id].size()
	var lit := 0
	for light in light_pool:
		lit += int(light.visible)
	var batched := _batch_triangles - ((_understory_triangles >> 1) if west_density_mode == "clean" else 0)
	return {
		"pois": Data.POIS.filter(func(p: Dictionary) -> bool: return _pieces.get(p.id, 0) > 0).size(),
		"landmarks": pieces,
		"bridges": bridges.size(),
		"waystones": waystones.size(),
		"cistern_waters": cistern_waters.size(),
		"instances": counts,
		"instance_total": scattered,
		"batches": _homed.filter(func(node: Node3D) -> bool: return node is MultiMeshInstance3D).size(),
		"solids": _solids.size(),
		"light_candidates": lamps.size(),
		"active_lights": lit,
		"triangles": _landmark_triangles + batched,
		"landmark_triangles": _landmark_triangles,
		"batch_triangles": batched,
		"build_ms": _build_ms,
	}


# What is in the way

## True where a building, tree or boulder stops someone `radius` wide. Water, slopes and
## bridge parapets are the player's own business.
func is_blocked(x: float, z: float, radius := 0.35) -> bool:
	var ground := NAN
	for solid in _solids_near(x, z, radius):
		if not solid.touches(x, z, radius):
			continue
		if is_nan(ground):
			ground = _height_at.call(x, z)
		# Low enough to step over, or high enough to walk under.
		if solid.high > ground + 0.3 and solid.low < ground + 1.8:
			return true
	return false


## True where a bolt bursts: inside a building, a tree trunk, a boulder, a deck or the ground.
func is_solid_bolt_obstacle(pos: Vector3) -> bool:
	if pos.y <= _height_at.call(pos.x, pos.z):
		return true
	for bridge in Data.BRIDGES:
		var at := Data.on_bridge(bridge, pos.x, pos.z)
		if absf(at.x) <= bridge.span * 0.5 and absf(at.y) <= bridge.width * 0.5:
			var under := Data.deck_height(bridge, at.x) - pos.y
			if under >= 0.0 and under < 0.8:
				return true
	for solid in _solids_near(pos.x, pos.z, 0.0):
		if pos.y >= solid.low and pos.y <= solid.high and solid.touches(pos.x, pos.z, 0.0):
			return true
	return false


## Height of a boardwalk, landing or pier here, or NAN where there is none. Bridges are not
## included.
func deck_height_at(x: float, z: float) -> float:
	var at := Vector2(x, z)
	for deck in _decks:
		var from := Vector2(deck.from.x, deck.from.z)
		var way := Vector2(deck.to.x, deck.to.z) - from
		var t := (at - from).dot(way) / way.length_squared()
		if t >= 0.0 and t <= 1.0 and at.distance_to(from + way * t) <= deck.half:
			return lerpf(deck.from.y, deck.to.y, t)
	return NAN


func _solids_near(x: float, z: float, radius: float) -> Array[Solid]:
	var a := Vector2i(floori((x - radius) / SOLID_CELL), floori((z - radius) / SOLID_CELL))
	var b := Vector2i(floori((x + radius) / SOLID_CELL), floori((z + radius) / SOLID_CELL))
	var found: Array[Solid] = []
	for i in range(a.x, b.x + 1):
		for j in range(a.y, b.y + 1):
			var held: Variant = _solid_grid.get(Vector2i(i, j))
			if held != null:
				found.append_array(held)
	return found


func _add_solids(kind: String, xf: Transform3D) -> void:
	var size := xf.basis.get_scale()
	var yaw := xf.basis.get_euler().y
	for spec: Array in SOLIDS.get(kind, []):
		var middle := xf * Vector3(spec[0], 0.0, spec[1])
		var solid := Solid.new()
		solid.x = middle.x
		solid.z = middle.z
		solid.hx = spec[2] * size.x
		solid.hz = spec[3] * size.z
		solid.yaw = yaw
		solid.turn = Vector2(cos(yaw), sin(yaw))
		solid.low = xf.origin.y + spec[4] * size.y
		solid.high = xf.origin.y + spec[5] * size.y
		_solids.append(solid)
		var reach := Vector2(solid.hx, solid.hz).length()
		for i in range(floori((solid.x - reach) / SOLID_CELL), floori((solid.x + reach) / SOLID_CELL) + 1):
			for j in range(floori((solid.z - reach) / SOLID_CELL), floori((solid.z + reach) / SOLID_CELL) + 1):
				var cell := Vector2i(i, j)
				if not _solid_grid.has(cell):
					_solid_grid[cell] = [] as Array[Solid]
				_solid_grid[cell].append(solid)


## Physics bodies: one for all the solids, one for each bridge.
func _make_colliders() -> void:
	var body := _new_body("Solids")
	for solid in _solids:
		var shape: Shape3D
		if solid.hz == 0.0:
			var post := CylinderShape3D.new()
			post.radius = solid.hx
			post.height = solid.high - solid.low
			shape = post
		else:
			var box := BoxShape3D.new()
			box.size = Vector3(solid.hx * 2.0, solid.high - solid.low, solid.hz * 2.0)
			shape = box
		_add_shape(body, shape, Transform3D(Basis(Vector3.UP, solid.yaw), Vector3(solid.x, (solid.low + solid.high) * 0.5, solid.z)))
	add_child(body)

	for k in Data.BRIDGES.size():
		var bridge := Data.BRIDGES[k]
		var deck := _new_body("Deck")
		const STEPS := 8
		var length: float = bridge.span / STEPS
		for s in STEPS:
			var a := Vector3((s - STEPS * 0.5) * length, 0.0, 0.0)
			var b := a + Vector3(length, 0.0, 0.0)
			a.y = _arch(bridge, a.x)
			b.y = _arch(bridge, b.x)
			var tilt := Basis(Vector3.BACK, atan2(b.y - a.y, length))
			var middle := (a + b) * 0.5
			# The deck, then a parapet on each side of it.
			_add_box(deck, Vector3(a.distance_to(b), 0.6, bridge.width), Transform3D(tilt, middle - tilt.y * 0.3))
			for side: float in [-1.0, 1.0]:
				# A little long, or the arch would open wedges between them.
				_add_box(deck, Vector3(a.distance_to(b) + 0.2, 1.2, 0.4),
						Transform3D(tilt, middle + tilt.y * 0.6 + Vector3(0.0, 0.0, side * (bridge.width * 0.5 - 0.2))))
		bridges[k].add_child(deck)


## Deck height above both ends, as the model and the player have it.
static func _arch(bridge: Dictionary, along: float) -> float:
	return bridge.arch_rise * cos(along / (bridge.span * 0.5) * PI * 0.5)


static func _new_body(title: String) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = SOLID_LAYER
	body.collision_mask = 0
	return body


static func _add_box(body: StaticBody3D, size: Vector3, xf: Transform3D) -> void:
	var box := BoxShape3D.new()
	box.size = size
	_add_shape(body, box, xf)


static func _add_shape(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void:
	var holder := CollisionShape3D.new()
	holder.shape = shape
	holder.transform = xf
	body.add_child(holder)


# Lights

func _add_lamps(kind: String, xf: Transform3D) -> void:
	for spec: Array in LAMPS.get(kind, []):
		var lamp := Lamp.new()
		lamp.pos = xf * (spec[0] as Vector3)
		lamp.color = spec[1]
		lamp.energy = spec[2]
		lamp.reach = spec[3]
		lamp.phase = fposmod(lamp.pos.x * 1.7 + lamp.pos.z * 2.3, TAU)
		lamp.is_flame = spec[1] == AMBER
		if kind in ["camp_lantern", "camp_brazier"] and xf.origin.x < -38.0:
			lamp.energy *= 1.16
			lamp.reach *= 1.12
		lamps.append(lamp)


func _make_light_pool() -> void:
	_slots.resize(POOL_SIZE)
	_levels.resize(POOL_SIZE)
	for k in POOL_SIZE:
		var light := OmniLight3D.new()
		light.name = "Light_%d" % k
		light.shadow_enabled = false
		light.light_specular = 0.3
		light.omni_attenuation = 1.2
		light.visible = false
		add_child(light)
		light_pool.append(light)


## Lends the pooled lights to the nearest lamps. A light fades out before it moves on.
func update_lights(focus_pos: Vector3, dt: float) -> void:
	_light_clock += dt
	_pick_wait -= dt
	var jumped := focus_pos.distance_to(_light_focus) > LIGHT_JUMP
	_light_focus = focus_pos
	if jumped or _pick_wait <= 0.0:
		_pick_wait = LIGHT_PICK_EVERY
		_wanted = _nearest_lamps(focus_pos)
	var waiting := _wanted.filter(func(lamp: Lamp) -> bool: return not _slots.has(lamp))
	for k in light_pool.size():
		var light := light_pool[k]
		var kept := _slots[k] != null and _wanted.has(_slots[k])
		_levels[k] = move_toward(_levels[k], 1.0 if kept else 0.0, dt / LIGHT_FADE)
		if not kept and (jumped or _levels[k] <= 0.0):
			_slots[k] = null if waiting.is_empty() else waiting.pop_front()
			_levels[k] = 1.0 if jumped else 0.0
		var lamp := _slots[k]
		light.visible = lamp != null
		if lamp == null:
			continue
		light.position = lamp.pos
		light.omni_range = lamp.reach
		light.light_color = _lamp_color(lamp)
		light.light_energy = lamp.energy * _levels[k] * _flicker(lamp)


func _nearest_lamps(at: Vector3) -> Array[Lamp]:
	var near: Array[Vector2] = []
	for k in lamps.size():
		var away := lamps[k].pos.distance_squared_to(at)
		if away < LIGHT_REACH * LIGHT_REACH:
			near.append(Vector2(away, k))
	near.sort()
	var found: Array[Lamp] = []
	for pick in near.slice(0, POOL_SIZE):
		found.append(lamps[int(pick.y)])
	return found


## Flames stay amber; crystals and waystones turn from cyan to phosphor green.
func _lamp_color(lamp: Lamp) -> Color:
	return lamp.color if lamp.is_flame else lamp.color.lerp(PHOSPHOR, reveal)


func _flicker(lamp: Lamp) -> float:
	if lamp.is_flame:
		return 0.92 + 0.05 * sin(_light_clock * 9.1 + lamp.phase) + 0.05 * sin(_light_clock * 5.3 + lamp.phase * 2.7)
	return 0.92 + 0.08 * sin(_light_clock * 1.6 + lamp.phase)


# Setting things down

func _begin(id: String) -> void:
	_here = id


## Stands a model on the ground at (x, z), its front turned `yaw_deg` from south toward east.
## `y` overrides the ground.
func _place(kind: String, x: float, z: float, yaw_deg := 0.0, size := Vector3.ONE, y := NAN) -> Node3D:
	var at := Vector3(x, _height_at.call(x, z) if is_nan(y) else y, z)
	return _place_at(kind, Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)).scaled_local(size), at))


## A local anchor lets a landmark be positioned by a specific face of its model.
func _place_at(kind: String, xf: Transform3D, anchor := Vector3.ZERO) -> Node3D:
	var node := Mats.load_glb_with_materials(MODEL_DIR + kind + ".glb", reveal_materials)
	if node == null:
		return null
	node.name = "%s_%s" % [_here, kind]
	node.transform = xf
	if anchor != Vector3.ZERO:
		for child: Node3D in node.get_children():
			child.position -= anchor
	add_child(node, true)
	_landmark_triangles += _triangles_in(node)
	if not landmarks.has(_here):
		landmarks[_here] = [] as Array[Node3D]
	landmarks[_here].append(node)
	_register(kind, xf.translated_local(-anchor))
	_home(node, Rect2i(Terrain.chunk_of(xf.origin), Vector2i.ONE))
	return node


func _register(kind: String, xf: Transform3D) -> void:
	_pieces[_here] = _pieces.get(_here, 0) + 1
	_add_solids(kind, xf)
	_add_lamps(kind, xf)


func _home(node: Node3D, chunks: Rect2i) -> void:
	_homed.append(node)
	_homes.append(chunks)


## Adds one small thing to the batches, sunk a little so slopes don't lift an edge.
func _prop(kind: String, x: float, z: float, yaw_deg := 0.0, size := 1.0) -> void:
	var foot := 1.5 * size if kind == "cliff_boulder" else 0.4 * size
	var y := INF
	for side: Vector2 in [Vector2.ZERO, Vector2(foot, 0.0), Vector2(-foot, 0.0), Vector2(0.0, foot), Vector2(0.0, -foot)]:
		y = minf(y, _height_at.call(x + side.x, z + side.y))
	_prop_at(kind, Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)).scaled(Vector3.ONE * size), Vector3(x, y, z)))


func _prop_at(kind: String, xf: Transform3D) -> void:
	placements[kind].append(xf)
	_register(kind, xf)


## A pair of props either side of a front that faces `yaw_deg`.
func _flank(kind: String, x: float, z: float, yaw_deg: float, ahead: float, aside: float, size := 1.0) -> void:
	var turn := Basis(Vector3.UP, deg_to_rad(yaw_deg))
	for side: float in [-1.0, 1.0]:
		var at := Vector3(x, 0.0, z) + turn * Vector3(aside * side, 0.0, ahead)
		_prop(kind, at.x, at.z, yaw_deg, size)


## Props spread along an arc around a spot. Degrees run from east through south. Each one
## slides along the arc until it is clear of roads, warps and its neighbours.
func _ring(kind: String, x: float, z: float, radius: float, count: int, low: float, high: float, from_deg := 0.0, to_deg := 360.0) -> void:
	var gap := (to_deg - from_deg) / (count if to_deg - from_deg >= 360.0 else maxi(count - 1, 1))
	for k in count:
		var size := _rng.randf_range(low, high)
		var out_to := radius * _rng.randf_range(0.93, 1.07)
		var yaw := _rng.randf_range(0.0, 360.0)
		for nudge in 13:
			var off := ceilf(nudge * 0.5) * (1.0 if nudge % 2 == 0 else -1.0) * gap * 0.12
			var way := Vector2.from_angle(deg_to_rad(from_deg + k * gap + off))
			var at := Vector2(x, z) + way * out_to
			if kind.begins_with("tree_jungle") and _covers_glade(at):
				continue
			if _is_free(at, _girth(kind) * size + 0.6, 0.3):
				_prop(kind, at.x, at.y, yaw, size)
				break


## Room a prop takes up around its middle.
static func _girth(kind: String) -> float:
	var spec: Array = SOLIDS.get(kind, [[0.0, 0.0, 0.3, 0.0]])[0]
	return Vector2(spec[2], spec[3]).length()


## True where something `radius` wide can go: dry, off the roads (up to `road` cover) and
## clear of solids, decks, pools, bridges and warps.
func _is_free(at: Vector2, radius: float, road: float) -> bool:
	if Terrain.sample_biome_weights(at.x, at.y).r > road or Terrain.is_in_deep_water(at.x, at.y):
		return false
	for warp in Data.WARPS:
		if at.distance_to(Vector2(warp.pos.x, warp.pos.z)) < radius + 3.5:
			return false
	for bridge in Data.BRIDGES:
		var local := Data.on_bridge(bridge, at.x, at.y).abs()
		if local.x < 18.0 + radius and local.y < 4.0 + radius:
			return false
	for deck in _decks:
		var a := Vector2(deck.from.x, deck.from.z)
		var b := Vector2(deck.to.x, deck.to.z)
		if at.distance_to(Geometry2D.get_closest_point_to_segment(at, a, b)) < deck.half + radius:
			return false
	for pool in _pools:
		if at.distance_to(Vector2(pool.x, pool.y)) < pool.z + radius * 0.6:
			return false
	for solid in _solids_near(at.x, at.y, radius):
		if solid.touches(at.x, at.y, radius):
			return false
	return true


## The yaw that turns a front at (x, z) toward another spot.
static func _toward(x: float, z: float, to_x: float, to_z: float) -> float:
	return rad_to_deg(atan2(to_x - x, to_z - z))


## A cabin whose porch lies level with the ground, its stilts sunk out of sight.
func _place_cabin(x: float, z: float, yaw_deg: float) -> void:
	_place("stilt_hut", x, z, yaw_deg, Vector3.ONE, _height_at.call(x, z) - HUT_DECK + 0.08)


## A straight run of boardwalk. Returns where it ends.
func _walkway(from: Vector3, way: Vector3, count: int, last_drop := 0.0) -> Vector3:
	for k in count:
		var to := from + way * BOARD_LENGTH
		if k == count - 1:
			to.y -= last_drop
		var along := (to - from).normalized()
		var across := along.cross(Vector3.UP).normalized()
		_place_at("boardwalk_span", Transform3D(Basis(along, across.cross(along), across), (from + to) * 0.5))
		_add_deck(from, to, 1.25)
		_add_pilings(to, across)
		from = to
	return from


## A square platform where walkways meet, centred on `at`.
func _landing(at: Vector3) -> void:
	var box := BoxMesh.new()
	box.size = Vector3(LANDING, 0.18, LANDING)
	box.material = _own_material("PM_PlankWood")
	var node := MeshInstance3D.new()
	node.name = "Landing"
	node.mesh = box
	node.position = at - Vector3(0.0, 0.09, 0.0)
	add_child(node, true)
	_landmark_triangles += 12
	_home(node, Rect2i(Terrain.chunk_of(at), Vector2i.ONE))
	var half := Vector3(LANDING * 0.5, 0.0, 0.0)
	_add_deck(at - half, at + half, LANDING * 0.5)
	for side: float in [-1.0, 1.0]:
		_add_pilings(at + half * side * 0.85, Vector3.BACK)


func _add_deck(from: Vector3, to: Vector3, half: float) -> void:
	var deck := Deck.new()
	deck.from = from
	deck.to = to
	deck.half = half
	_decks.append(deck)


func _add_pilings(at: Vector3, across: Vector3) -> void:
	for side: float in [-1.15, 1.15]:
		var p := at + across * side
		var bed: float = _height_at.call(p.x, p.z) - 0.5
		if at.y - bed < 0.8:
			continue
		var tall := at.y - 0.1 - bed
		placements["piling"].append(Transform3D(Basis.from_scale(Vector3(0.24, tall, 0.24)), Vector3(p.x, bed + tall * 0.5, p.z)))


## A shared material, noted for the reveal.
func _own_material(title: String) -> ShaderMaterial:
	var m := Mats.get_material(title)
	if not reveal_materials.has(m):
		reveal_materials.append(m)
	return m


# Bridges and waystones

func _place_bridges() -> void:
	for bridge in Data.BRIDGES:
		_begin(bridge.id)
		bridges.append(_place("bridge_span", bridge.center.x, bridge.center.z, bridge.yaw_deg, Vector3.ONE, bridge.center.y))


## Five copies share their meshes and materials. The ring of runes comes off the glow mesh
## so that it can turn.
func _place_waystones() -> void:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var model: Node3D = null
	if document.append_from_file(ProjectSettings.globalize_path(GATEWAY), state) == OK:
		model = document.generate_scene(state) as Node3D
	if model == null:
		push_error("Cannot load model %s" % GATEWAY)
		return
	var body := model.find_child("WaystoneBody") as MeshInstance3D
	var glow := model.find_child("WaystoneGlow") as MeshInstance3D
	var still := ArrayMesh.new()
	var ring := ArrayMesh.new()
	var hub := Vector3.ZERO
	for i in glow.mesh.get_surface_count():
		var m := glow.mesh.surface_get_material(i) as BaseMaterial3D
		var arrays := glow.mesh.surface_get_arrays(i)
		var into := still
		if m.resource_name.contains("Halo"):
			_halo = m
			_halo_energy = m.emission_energy_multiplier
			into = ring
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var box := AABB(points[0], Vector3.ZERO)
			for p in points:
				box = box.expand(p)
			hub = box.get_center()
			for k in points.size():
				points[k] -= hub
			arrays[Mesh.ARRAY_VERTEX] = points
		elif m.resource_name.contains("Circuit"):
			_circuit = m
			_circuit_energy = m.emission_energy_multiplier
		elif m.resource_name.contains("Veil"):
			_veil = m
			_veil_energy = m.emission_energy_multiplier
		into.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		into.surface_set_material(into.get_surface_count() - 1, m)

	for w in Data.WAYSTONES:
		_begin(w.id)
		var root := Node3D.new()
		root.name = w.id
		root.position = w.pos
		root.rotation.y = w.yaw
		# The yaw turns -Z to the road, but the model's front is +Z.
		var front := Node3D.new()
		front.name = "Front"
		front.rotation.y = PI
		root.add_child(front)
		_add_mesh(front, "WaystoneBody", body.mesh, true)
		_add_mesh(front, "WaystoneGlow", still, false)
		var halo := _add_mesh(front, "WaystoneHalo", ring, false)
		halo.position = hub
		_halos.append(halo)
		add_child(root)
		waystones.append(root)
		_landmark_triangles += _triangles_in(root)
		_register("waystone_gateway", root.transform * front.transform)
		_home(root, Rect2i(Terrain.chunk_of(w.pos), Vector2i.ONE))
	model.free()


## The portals breathe, and their circuits take over as the truth comes out.
func _glow_waystones() -> void:
	if _circuit == null:
		return
	var breath := 0.5 + 0.5 * sin(_glow_clock * 1.4)
	_circuit.emission_energy_multiplier = _circuit_energy * lerpf(0.9 + 0.1 * breath, 1.7 + 0.3 * breath, reveal)
	_halo.emission_energy_multiplier = _halo_energy * lerpf(0.85 + 0.3 * breath, 1.4 + 0.3 * breath, reveal)
	_veil.emission_energy_multiplier = _veil_energy * (0.75 + 0.5 * breath) * lerpf(1.0, 1.35, reveal)


static func _add_mesh(parent: Node3D, title: String, mesh: Mesh, shadow: bool) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	if not shadow:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


static func _triangles_in(root: Node3D) -> int:
	var total := 0
	for node: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		total += _mesh_triangles(node.mesh)
	return total


static func _mesh_triangles(mesh: Mesh) -> int:
	var total := 0
	for i in mesh.get_surface_count():
		if mesh is ArrayMesh:
			var indexed := (mesh as ArrayMesh).surface_get_array_index_len(i)
			total += (indexed if indexed > 0 else (mesh as ArrayMesh).surface_get_array_len(i)) / 3
		else:
			total += mesh.surface_get_arrays(i)[Mesh.ARRAY_INDEX].size() / 3
	return total


# The Citadel

func _place_citadel() -> void:
	_begin("grand_citadel")
	const SIDE := 32.0
	# A segment is 16 m, but gatehouse and corner tower stand 21 m apart.
	const WALL_FROM := 8.0
	const WALL_TO := 29.0
	var reach := Vector3((WALL_TO - WALL_FROM) / 16.0, 1.0, 1.0)
	_place("citadel_keep", 0.0, -6.0)
	_flank("camp_brazier", 0.0, -6.0, 0.0, 11.5, 4.5, 1.2)
	for yaw: float in [0.0, 90.0, 180.0, 270.0]:
		# Yaw 0 is the south side; each side looks outward.
		var turn := Basis(Vector3.UP, deg_to_rad(yaw))
		var gate := turn * Vector3(0.0, 0.0, SIDE)
		_place("citadel_gatehouse", gate.x, gate.z, yaw, Vector3.ONE, 10.0)
		_flank("camp_brazier", gate.x, gate.z, yaw, 3.5, 5.4, 1.1)
		for side: float in [-1.0, 1.0]:
			var wall := turn * Vector3(side * (WALL_FROM + WALL_TO) * 0.5, 0.0, SIDE)
			_place("citadel_wall", wall.x, wall.z, yaw, reach, 10.0)
		var corner := turn * Vector3(SIDE, 0.0, SIDE)
		_place("citadel_tower", corner.x, corner.z, yaw, Vector3.ONE, 10.0)
		var post := turn * Vector3(17.0, 0.0, 20.0)
		_prop("camp_lantern", post.x, post.z, yaw + 135.0)


# Around the Citadel

func _place_center() -> void:
	_begin("crystal_quarry")
	# The roads through the pit leave no room for some of these.
	_ring("crystal_node", -96.0, 22.0, 12.5, 12, 1.1, 1.9)
	# Two steps of rock around the pit.
	_ring("cliff_boulder", -96.0, 22.0, 20.0, 9, 0.9, 1.2)
	_ring("cliff_boulder", -96.0, 22.0, 26.0, 11, 1.4, 1.9, 12.0, 372.0)
	_prop("camp_lantern", -83.6, 17.6, 140.0)
	_prop("camp_lantern", -109.0, 19.5, -60.0)
	_prop("camp_lantern", -98.0, 36.5, 40.0)

	_begin("north_relay")
	_place("astral_spire", 28.0, -112.0, 0.0, Vector3.ONE * 0.78)
	_ring("crystal_node", 28.0, -112.0, 5.2, 4, 0.8, 1.2, 30.0)
	_ring("cliff_boulder", 16.0, -118.0, 17.5, 6, 0.9, 1.4)
	_prop("camp_lantern", 6.5, -115.0, -40.0)
	_prop("camp_brazier", 21.5, -110.0)

	_begin("leyline_forge")
	_place("collegium_hall", -66.0, 120.0, 40.0, Vector3.ONE * 0.85)
	_flank("camp_brazier", -66.0, 120.0, 40.0, 6.4, 3.4, 1.2)
	_place("astral_spire", -54.0, 111.0, 0.0, Vector3.ONE * 0.65)
	_prop("camp_brazier", -57.0, 145.5, 0.0, 1.2)
	_prop("camp_brazier", -43.0, 134.0, 0.0, 1.2)
	_prop("camp_lantern", -69.0, 133.0, 60.0)
	_ring("cliff_boulder", -56.0, 132.0, 21.0, 5, 0.8, 1.2)


# The violet jungle

func _place_north_west() -> void:
	_begin("gnarled_jungle")
	_place_threshold(Data.WARPS[2])
	_prop("camp_lantern", -184.0, -152.0, 45.0)
	_prop("camp_lantern", -171.5, -172.2, -150.0)
	_ring("cliff_boulder", -178.0, -162.0, 33.0, 6, 0.9, 1.5)
	_ring("tree_jungle_hero", -178.0, -162.0, 18.0, 6, 0.95, 1.25)
	_ring("tree_jungle_hero", -178.0, -162.0, 30.0, 9, 0.9, 1.3, 15.0, 375.0)
	_ring("tree_jungle_med", -178.0, -162.0, 24.0, 13, 0.9, 1.4)
	_ring("tree_jungle_med", -178.0, -162.0, 37.5, 16, 0.9, 1.4)

	_begin("thornhold_camp")
	_place_cabin(-118.0, -209.0, 0.0)
	_flank("camp_brazier", -118.0, -209.0, 0.0, 7.0, 4.0, 1.1)
	_prop("camp_lantern", -126.5, -202.0, 40.0)
	_prop("camp_lantern", -108.0, -201.0, 150.0)
	_prop("camp_lantern", -114.0, -187.0, 70.0)
	_ring("crystal_node", -118.0, -196.0, 16.0, 5, 0.9, 1.4)
	_ring("cliff_boulder", -118.0, -196.0, 21.5, 5, 0.8, 1.3)

	_begin("fallen_monolith")
	# Lies across the road that leads to it.
	_place("monolith_wreck", -236.0, -226.0, 45.0)
	_ring("crystal_node", -236.0, -226.0, 15.5, 8, 1.0, 1.7)
	_ring("cliff_boulder", -236.0, -226.0, 21.0, 8, 0.9, 1.5)
	_ring("tree_jungle_hero", -236.0, -226.0, 28.0, 8, 1.25, 1.5)
	_flank("camp_brazier", -236.0, -226.0, 45.0, 13.0, 5.5)


## The way into the Legendary zone: two leaning stones around the warp, great trees beside
## them and fires in front.
func _place_threshold(warp: Dictionary) -> void:
	var frame := Transform3D(Basis(Vector3.UP, warp.yaw), warp.pos)
	for side: float in [-1.0, 1.0]:
		var lean := Basis(Vector3.BACK, deg_to_rad(20.0) * side) * Basis.from_scale(Vector3(1.0, 2.6, 1.2))
		var stone := frame * Transform3D(lean, Vector3(5.9 * side, -0.4, 0.0))
		_prop_at("cliff_boulder", stone)
		var tree := frame * Vector3(11.5 * side, 0.0, -5.0 if side < 0 else 1.0)
		_prop("tree_jungle_hero", tree.x, tree.z, 70.0 * side, 1.2)
		var fire := frame * Vector3(3.2 * side, 0.0, 4.2)
		_prop("camp_brazier", fire.x, fire.z, 0.0, 1.3)


# The ridges

func _place_north_east() -> void:
	_begin("sanctuary_overlook")
	# Boulders shelter three sides. West stays open, toward the bridge and the Citadel.
	_ring("cliff_boulder", 148.0, -96.0, 18.5, 9, 0.8, 1.4, -115.0, 95.0)
	for post: Array in [[141.5, -103.5, 40.0], [156.5, -103.0, 140.0], [156.0, -86.5, -140.0], [146.0, -84.5, -80.0]]:
		_prop("camp_lantern", post[0], post[1], post[2])
	_prop("camp_brazier", 149.5, -105.5, 0.0, 1.2)
	_prop("camp_brazier", 151.5, -87.0, 0.0, 1.2)

	_begin("waterfall_sanctum")
	_place("collegium_hall", 94.0, -211.0, 0.0, Vector3.ONE * 0.78)
	_flank("camp_brazier", 94.0, -211.0, 0.0, 6.0, 3.6, 1.1)
	_place("citadel_tower", 113.0, -208.0)
	_ring("crystal_node", 96.0, -196.0, 17.0, 7, 0.9, 1.5)
	_prop("camp_lantern", 87.0, -199.0, 60.0)
	_prop("camp_lantern", 107.2, -199.4, 160.0)

	_begin("plumwood_camp")
	_place_cabin(177.0, -145.0, _toward(177.0, -145.0, 188.0, -158.0))
	_place_cabin(192.0, -174.0, _toward(192.0, -174.0, 188.0, -158.0))
	# Timber lies ready in the yard.
	for stack: Array in [[204.0, -170.0, 12.0], [205.0, -166.8, 8.0], [199.0, -143.0, 60.0]]:
		_place("boardwalk_span", stack[0], stack[1], stack[2], Vector3(0.9, 0.7, 0.9), _height_at.call(stack[0], stack[1]) + 0.12)
	_prop("camp_brazier", 184.0, -151.0, 0.0, 1.1)
	_prop("camp_brazier", 195.0, -163.5, 0.0, 1.1)
	_prop("camp_lantern", 180.0, -168.0, 30.0)
	_prop("camp_lantern", 202.0, -151.0, -120.0)
	_prop("camp_lantern", 190.0, -146.0, 100.0)
	_ring("tree_jungle_med", 188.0, -158.0, 21.5, 11, 0.9, 1.4)
	_ring("tree_jungle_hero", 188.0, -158.0, 29.0, 8, 0.85, 1.15)

	_begin("astral_spire")
	_place("astral_spire", 240.0, -68.0)
	_flank("camp_brazier", 240.0, -68.0, -90.0, 5.6, 4.6, 1.3)
	_ring("cliff_boulder", 228.0, -68.0, 20.5, 7, 0.9, 1.5)
	_ring("crystal_node", 240.0, -68.0, 6.5, 3, 0.9, 1.3, -60.0, 60.0)

	_begin("amethyst_pools")
	_add_pool(Vector3(224.0, 0.0, 41.0), 6.0)
	_add_pool(Vector3(212.0, 0.0, 50.0), 4.5)
	_ring("crystal_node", 224.0, 41.0, 7.6, 4, 1.0, 1.6)
	_ring("crystal_node", 212.0, 50.0, 6.0, 2, 1.0, 1.6, 60.0, 180.0)
	_ring("cliff_boulder", 214.0, 34.0, 22.5, 8, 1.0, 1.7, -25.0, 125.0)
	_prop("camp_lantern", 208.7, 42.4, 60.0)


# The swamp

func _place_swamp() -> void:
	var spots: Array[Vector3] = []
	_begin("blightmire")
	# Walkways cross on a landing in the mire: east to the road, west and north to a cabin
	# each, and south to the coven.
	var cross := Vector3(-196.0, BOG_DECK, 138.0)
	var edge := LANDING * 0.5
	_landing(cross)
	_walkway(cross + Vector3.RIGHT * edge, Vector3.RIGHT, 2, 0.42)
	spots.append(_walkway(cross + Vector3.LEFT * edge, Vector3.LEFT, 3) + Vector3.LEFT * 3.0)
	spots.append(_walkway(cross + Vector3.FORWARD * edge, Vector3.FORWARD, 4) + Vector3.FORWARD * 3.0)
	_place("stilt_hut", spots[0].x, spots[0].z, 90.0, Vector3.ONE, BOG_DECK - HUT_DECK)
	_place("stilt_hut", spots[1].x, spots[1].z, 0.0, Vector3.ONE, BOG_DECK - HUT_DECK)
	var bend := _walkway(cross + Vector3.BACK * edge, Vector3.BACK, 6) + Vector3.BACK * edge
	_landing(bend)
	_prop("camp_brazier", -178.0, 144.5, 0.0, 1.1)
	_prop("camp_lantern", -164.0, 137.0, 160.0)
	_prop("camp_lantern", -181.0, 128.0, 40.0)
	_ring("tree_bog_cypress", -172.0, 138.0, 22.0, 9, 0.9, 1.3)
	_ring("tree_bog_cypress", -172.0, 138.0, 35.0, 14, 0.9, 1.4)

	_begin("stilt_coven")
	_walkway(bend + Vector3.RIGHT * edge, Vector3.RIGHT, 3)
	_place_cabin(-146.0, 193.0, 180.0)
	_flank("camp_brazier", -146.0, 193.0, 180.0, 6.5, 4.0, 1.1)
	_prop("camp_lantern", -161.0, 181.0, 20.0)
	_prop("camp_lantern", -137.0, 181.5, 170.0)
	_prop("camp_lantern", -157.5, 172.0, 30.0)
	_ring("crystal_node", -148.0, 178.0, 19.0, 4, 0.8, 1.2)
	_ring("tree_bog_cypress", -148.0, 178.0, 24.5, 9, 0.9, 1.3)

	_begin("sunken_mine")
	# The mouth faces east, down the road, with rock heaped behind and above it.
	_place("aqueduct_bay", -248.0, 42.0, 90.0)
	_prop("cliff_boulder", -253.5, 42.0, 95.0, 2.7)
	_prop("cliff_boulder", -251.0, 34.5, 20.0, 2.0)
	_prop("cliff_boulder", -251.0, 49.5, -30.0, 2.0)
	var brow: float = _height_at.call(-248.0, 42.0)
	_prop_at("cliff_boulder", Transform3D(Basis(Vector3.UP, 1.4).scaled(Vector3(2.0, 1.4, 1.8)), Vector3(-249.0, brow + 8.2, 42.0)))
	_flank("camp_lantern", -248.0, 42.0, 90.0, 5.0, 5.0)
	_prop("camp_lantern", -236.0, 48.5, 90.0)
	_ring("crystal_node", -234.0, 42.0, 14.5, 6, 0.9, 1.6)
	_ring("cliff_boulder", -234.0, 42.0, 22.0, 6, 0.9, 1.4)

	_begin("west_tithe")
	_place("citadel_tower", -240.0, 232.0, 0.0, Vector3.ONE * 0.8)
	_place_cabin(-223.0, 238.0, 180.0)
	_prop("camp_brazier", -229.0, 232.5, 0.0, 1.1)
	_prop("camp_lantern", -234.5, 226.0, 0.0)
	_prop("camp_lantern", -217.0, 228.5, -140.0)
	_prop("camp_lantern", -227.0, 213.0, 60.0)
	_ring("cliff_boulder", -228.0, 224.0, 19.5, 5, 0.8, 1.2)


# The south

func _place_south() -> void:
	_begin("arcane_collegium")
	# Two wings around a yard that opens to the roads.
	_place("collegium_hall", 18.0, 220.0, 180.0)
	_place("collegium_hall", -3.0, 205.0, 90.0)
	_flank("camp_brazier", 18.0, 220.0, 180.0, 6.8, 3.8, 1.1)
	_flank("camp_brazier", -3.0, 205.0, 90.0, 6.8, 3.8, 1.1)
	for shard: Array in [[18.5, 205.5, 0.0, 2.3], [20.6, 206.5, 80.0, 1.3], [17.0, 207.2, 200.0, 1.1]]:
		_prop("crystal_node", shard[0], shard[1], shard[2], shard[3])
	for post: Array in [[8.0, 193.0, 40.0], [31.5, 207.0, 160.0], [35.0, 192.0, 150.0], [47.0, 198.0, -150.0]]:
		_prop("camp_lantern", post[0], post[1], post[2])

	_begin("aqueduct_cisterns")
	for k in 4:
		_place("aqueduct_bay", 99.0 + k * 10.0, 67.5)
	_add_cistern(104.0, 73.6)
	_add_cistern(116.5, 73.6)
	_prop("camp_lantern", 110.3, 76.0, 90.0)
	_prop("camp_lantern", 103.0, 95.0, -60.0)
	_ring("cliff_boulder", 114.0, 86.0, 24.0, 6, 0.8, 1.3, 40.0, 200.0)

	_begin("alchemist_vault")
	_place("collegium_hall", 200.0, 145.0, -90.0, Vector3.ONE * 0.82)
	_flank("camp_brazier", 200.0, 145.0, -90.0, 6.4, 3.6, 1.1)
	_add_cistern(198.0, 132.0)
	_add_cistern(198.0, 158.0)
	_ring("crystal_node", 186.0, 146.0, 15.5, 6, 0.9, 1.5, 75.0, 285.0)
	_prop("camp_lantern", 190.0, 156.0, -120.0)
	_prop("camp_lantern", 191.0, 135.5, 150.0)

	_begin("cobalt_lagoon")
	var out_there := _walkway(Vector3(145.0, PIER_DECK, 234.0), Vector3.LEFT, 4)
	_landing(out_there + Vector3.LEFT * LANDING * 0.5)
	_place("astral_spire", 172.0, 248.5, 0.0, Vector3.ONE * 0.72)
	_ring("crystal_node", 172.0, 248.5, 5.0, 3, 0.8, 1.2, 180.0, 360.0)
	_prop("camp_brazier", 165.5, 243.0, 0.0, 1.1)
	_prop("camp_lantern", 147.5, 237.0, -45.0)
	_prop("camp_lantern", 159.5, 226.5, 30.0)
	_prop("camp_lantern", 178.0, 238.0, 140.0)
	_ring("cliff_boulder", 168.0, 232.0, 24.0, 5, 0.8, 1.3, 20.0, 150.0)


func _add_cistern(x: float, z: float) -> void:
	_place("aqueduct_cistern", x, z)
	var water := _add_water(Vector3(x, _height_at.call(x, z) + CISTERN_WATER, z), 3.05)
	water.name = "CisternWater_%d" % cistern_waters.size()
	cistern_waters.append(water)


## A shallow pool lying on the ground.
func _add_pool(at: Vector3, radius: float) -> void:
	_add_water(Vector3(at.x, _height_at.call(at.x, at.z) + 0.06, at.z), radius).name = "Pool"
	_pieces[_here] = _pieces.get(_here, 0) + 1
	_pools.append(Vector3(at.x, at.z, radius))


## A round sheet of slowly turning water. What each vertex carries is listed at the top of
## province_water.gdshader.
func _add_water(at: Vector3, radius: float) -> MeshInstance3D:
	const SEGMENTS := 32
	const RINGS := 3
	if _basin_water == null:
		_basin_water = Mats.make_water_material({"flow_speed": 0.45})
		reveal_materials.append(_basin_water)
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for ring in RINGS + 1:
		var out_to := radius * maxf(float(ring) / RINGS, 0.02)
		for k in SEGMENTS + 1:
			var way := Vector2.from_angle(TAU * k / SEGMENTS)
			var push := way.orthogonal() * -0.6 * out_to / radius
			tool.set_normal(Vector3.UP)
			tool.set_color(Color(push.x * 0.5 + 0.5, push.y * 0.5 + 0.5, 0.0))
			tool.set_uv(Vector2(out_to - radius, way.x * out_to))
			tool.set_uv2(Vector2(0.75, 0.1))
			tool.add_vertex(Vector3(way.x * out_to, 0.0, way.y * out_to))
	for ring in RINGS:
		for k in SEGMENTS:
			var a := ring * (SEGMENTS + 1) + k
			var c := a + SEGMENTS + 1
			for index: int in [a, c, a + 1, a + 1, c, c + 1]:
				tool.add_index(index)
	var node := MeshInstance3D.new()
	node.mesh = tool.commit()
	node.material_override = _basin_water
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.position = at
	add_child(node, true)
	_landmark_triangles += SEGMENTS * RINGS * 2
	_home(node, Rect2i(Terrain.chunk_of(at), Vector2i.ONE))
	return node



# The west bank

## The terrain's vertex mask is already saturated 4.5 m from the centreline.
## Rasterize the same polylines at 1 m resolution without changing the ground mesh.
static func _west_lanes() -> ImageTexture:
	const REACH := 6.0
	var width := int(Data.HALF)
	var height := int(Data.SIZE)
	var mask := PackedByteArray()
	mask.resize(width * height)
	var offset := Vector2.ONE * (Data.HALF - 0.5)
	for road in Data.ROADS:
		var line: Array = road.points
		for k in line.size() - 1:
			var a: Vector2 = line[k] + offset
			var b: Vector2 = line[k + 1] + offset
			var bounds := Rect2(a, b - a).abs().grow(REACH)
			for y in range(maxi(0, floori(bounds.position.y)), mini(height, ceili(bounds.end.y))):
				for x in range(maxi(0, floori(bounds.position.x)), mini(width, ceili(bounds.end.x))):
					var p := Vector2(x, y)
					var d := p.distance_to(Geometry2D.get_closest_point_to_segment(p, a, b))
					var i := y * width + x
					mask[i] = maxi(mask[i], roundi(255.0 * (1.0 - d / REACH)))
	return ImageTexture.create_from_image(Image.create_from_data(width, height, false, Image.FORMAT_R8, mask))


func _place_west() -> void:
	_begin("thornhold_camp")
	_place("outpost_shack", -127, -199, 65)
	_place("outpost_shack", -109, -189, -120)
	_place("timber_fence", -129, -194, 78)
	_place("timber_fence", -122, -186, -18)
	_place("timber_fence", -118.8, -185.4, -4)
	_place("timber_fence", -104, -189, -65)
	_place("roadside_shrine", -112, -198, -45)
	_place("ruin_wall", -125, -211, 24)
	_place("loot_chest", -121.1, -191.4, 72)

	_begin("crystal_quarry")
	_place("outpost_shack", -99, 15, 20)
	_place("ruin_wall", -110, 14, 52)
	_place("ruin_wall", -89, 23, -66)
	_place("ruin_wall", -104, 30, 29, Vector3(1, 0.67, 1))
	_place("timber_fence", -94, 15, -14)
	_place("timber_fence", -108, 28, 10)
	_place("timber_fence", -91, 27, 50)
	_place("roadside_shrine", -94, 26, -118)
	_place("loot_chest", -103.1, 18.3, 65)

	_begin("sunken_mine")
	_place("outpost_shack", -236, 34, 20)
	_place("outpost_shack", -229, 49, -146)
	_place("ruin_wall", -240, 51, 145)
	_place("timber_fence", -240, 38, -12)
	_place("timber_fence", -240, 46, 10)
	_place("timber_fence", -226, 45, 16)
	_place("roadside_shrine", -230, 37, -34)

	_begin("west_tithe")
	_place("outpost_shack", -236, 221, 56)
	_place("outpost_shack", -221, 229, -128)
	_place("timber_fence", -239, 225, 90)
	_place("timber_fence", -231, 229, -18)
	_place("timber_fence", -224, 216, -28)
	_place("timber_fence", -221, 217.4, -22)
	_place("roadside_shrine", -225, 227, -145)

	_begin("blightmire")
	_place("timber_fence", -182.7, 135.6, 4)
	_place("timber_fence", -182.7, 140.4, -6)
	_place("timber_fence", -176, 132, 55)
	_place("roadside_shrine", -179, 135, 60)
	_place("ruin_wall", -166, 140, -62, Vector3(1, 0.74, 1), _height_at.call(-166, 140) - 0.5)
	_place("ruin_wall", -174, 147, 24, Vector3(1, 0.6, 1), _height_at.call(-174, 147) - 0.4)

	_begin("stilt_coven")
	_place("timber_fence", -178, 174, 0)
	_place("timber_fence", -178, 179.5, 0)
	_place("timber_fence", -155, 177, 22)
	_place("timber_fence", -139, 179, -35)
	_place("roadside_shrine", -143, 171, -30)
	_place("ruin_wall", -159, 168, 60, Vector3(1, 0.7, 1), _height_at.call(-159, 168) - 0.55)
	_place("ruin_wall", -141, 184, -42, Vector3(1, 0.8, 1), _height_at.call(-141, 184) - 0.5)
	_place("loot_chest", -152.1, 173.4, 52)

	_begin("gnarled_jungle")
	_place("ruin_wall", -169, -156, 31)
	_place("ruin_wall", -177, -169, 42, Vector3(1, 1.25, 1))
	_place("ruin_wall", -187, -158, 78)
	_place("ruin_wall", -151, -154, -68)
	_place("roadside_shrine", -162, -159, 72)
	_place("loot_chest", -163.6, -165.0, 48)
	_place("loot_chest", -183.1, -153.5, 35)

	_begin("fallen_monolith")
	_place("ruin_wall", -229, -209, 35)
	_place("ruin_wall", -215, -211, -65, Vector3(0.9, 0.72, 1))
	_place("ruin_wall", -223, -230, -52)
	_place("roadside_shrine", -221, -217, 12)
	# Anchor the latch at the goblin's target, 35.36 cm from the centreline.
	# The chest extends away from the lane, with its front parallel to the road.
	var latch := Vector3(-223.1, _height_at.call(-223.1, -213.6), -213.6)
	_place_at("loot_chest", Transform3D(Basis(Vector3.UP, -PI / 4), latch), Vector3.BACK * 0.36)

	_begin("west_citadel_bridge")
	_place("roadside_shrine", -70, -1, 16)
	_place("timber_fence", -75, 1, 18)
	_place("timber_fence", -76, 11, 22)
	_place("ruin_wall", -79, -1, 44)
	_place("ruin_wall", -80, 14.5, 25, Vector3(1, 0.74, 1))
	_here = ""


## Grow in pockets, first at landmarks and tree feet, then around the new roots.
## Keeping the sites interleaved also spreads the half-density sample across each cell.
func _grow_west() -> void:
	_rng.seed = SEED + 1
	var sites: Array[Vector2] = [
		Vector2(-102, 16), Vector2(-87, 23), Vector2(-96, 28), Vector2(-91, 14),
		Vector2(-220, -218), Vector2(-222, -210), Vector2(-213, -215), Vector2(-215, -210),
		Vector2(-70, 0), Vector2(-74, 12), Vector2(-156, 178), Vector2(-143, 173),
		Vector2(-135, -193), Vector2(-148, -177), Vector2(-188, -168), Vector2(-202, -198),
		Vector2(-211, -194), Vector2(-188, -180), Vector2(-121, -187), Vector2(-232, 229),
		Vector2(-163, -155), Vector2(-154, -162), Vector2(-165, -166), Vector2(-169, -156),
		Vector2(-180, -156), Vector2(-186, -154), Vector2(-173, -170), Vector2(-154, -153),
		Vector2(-216, -217), Vector2(-223, -220), Vector2(-229, -211), Vector2(-236, -218),
		Vector2(-78, 0), Vector2(-75, 11), Vector2(-70, -1), Vector2(-80, 14),
		Vector2(-178, 132), Vector2(-166, 140), Vector2(-175, 145), Vector2(-159, 170),
		Vector2(-151, 182), Vector2(-142, 171), Vector2(-141, 183), Vector2(-181, 140),
	]
	var marsh: Array[Vector2] = [
		Vector2(-181, 134), Vector2(-178, 144), Vector2(-168, 145), Vector2(-166, 137),
		Vector2(-175, 131), Vector2(-165, 129), Vector2(-146, 171), Vector2(-154, 180),
		Vector2(-158, 169), Vector2(-141, 182), Vector2(-160, 177), Vector2(-151, 186),
	]
	for deck in _decks:
		var mid := (deck.from + deck.to) * 0.5
		if mid.x < -8:
			marsh.append(Vector2(mid.x, mid.z))
	for river: Array in [Data.RIVER_UPPER, Data.RIVER_HEAD, Data.RIVER_WEST]:
		for p: Vector3 in river:
			marsh.append(Vector2(p.x - p.z - 1.0, p.y))
	# A chest has a goblin rummaging up to a metre from its anchor.
	var planted: Array[Vector3] = []
	for id: String in landmarks:
		for node: Node3D in landmarks[id]:
			if "loot_chest" in node.name:
				planted.append(Vector3(node.position.x, node.position.z, 1.4))
			if node.position.x < -38 and ("ruin_wall" in node.name or "outpost_shack" in node.name):
				sites.append(Vector2(node.position.x, node.position.z))
	var wild: Array[Vector2] = []
	for kind: String in ["tree_jungle_hero", "tree_jungle_med", "tree_bog_cypress", "cliff_boulder"]:
		for t: Transform3D in placements[kind]:
			if t.origin.x < -45:
				wild.append(Vector2(t.origin.x, t.origin.z))
	_thickets("gnarled_root", sites, wild, planted)
	for root: Transform3D in placements.gnarled_root:
		sites.append(Vector2(root.origin.x, root.origin.z))
	_thickets("shroom_cluster", sites, wild, planted)
	_thickets("fern_clump", sites, wild, planted)
	_thickets("bog_reeds", marsh, marsh, planted)


func _thickets(kind: String, sites: Array[Vector2], wild: Array[Vector2], planted: Array[Vector3]) -> void:
	var target: int = UNDERGROWTH[kind]
	var root := kind == "gnarled_root"
	var spacing := 0.85 if root else (0.32 if kind == "shroom_cluster" else 0.48)
	var count := 0
	for attempt in target * 32:
		var anchors := wild if count % 4 == 3 else sites
		var center := anchors[_rng.randi_range(0, anchors.size() - 1)]
		var way := Vector2.from_angle(_rng.randf_range(0, TAU))
		var at := center + way * _rng.randf_range(1.6 if root else 0.7, 4.5 if root else 3.4)
		var size := _rng.randf_range(0.78, 1.28)
		var radius := spacing * size
		if at.x >= -8 or _edge(at) < 2 or _slope(at) > 0.52 or not _is_free(at, radius, 1.0):
			continue
		if _road_distance(Vector3(at.x, 0, at.y)) < (4.7 if root else 3.1):
			continue
		if Terrain.sample_height(at.x, at.y) < Data.LEVEL_BOG - (0.72 if kind == "bog_reeds" else 0.12):
			continue
		var clear := true
		for other in planted:
			if at.distance_squared_to(Vector2(other.x, other.y)) < (other.z + radius) ** 2:
				clear = false
				break
		if not clear:
			continue
		planted.append(Vector3(at.x, at.y, radius))
		var yaw := -rad_to_deg(way.angle()) if root else _rng.randf_range(0, 360)
		_prop(kind, at.x, at.y, yaw, size)
		count += 1
		if count == target:
			return
	push_warning("Only %d of %d %s found room" % [count, target, kind])


# The wilds between

## Lantern posts beside the roads, on alternating sides, their arms over the cobbles.
func _line_roads() -> void:
	const EVERY := 56.0
	const BESIDE := 5.2
	for road in Data.ROADS:
		var line := Relief.road_line(road)
		var walked := EVERY * 0.5
		var side := 1.0
		for k in line.size() - 1:
			walked += line[k].distance_to(line[k + 1])
			if walked < EVERY:
				continue
			var way := (line[k + 1] - line[k]).normalized().orthogonal() * side
			var at := line[k] + way * BESIDE
			# In a camp, near another post or at a junction: try a little further on.
			if _in_a_place(at, 0.0) or _is_lit(at, 16.0) or Terrain.sample_biome_weights(at.x, at.y).r > 0.98 or not _is_free(at, 0.8, 1.0):
				continue
			_prop("camp_lantern", at.x, at.y, rad_to_deg(atan2(way.y, -way.x)))
			walked = 0.0
			side = -side
	# And one at each end of every bridge, on the side the road leaves free.
	for bridge in Data.BRIDGES:
		var turn := Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg))
		for end: float in [-14.5, 14.5]:
			var best := Vector3.ZERO
			var best_side := 0.0
			for beside: float in [-4.4, 4.4]:
				var at: Vector3 = bridge.center + turn * Vector3(end, 0.0, beside)
				if best_side == 0.0 or _road_distance(at) > _road_distance(best):
					best = at
					best_side = signf(beside)
			_prop("camp_lantern", best.x, best.z, bridge.yaw_deg + 90.0 * best_side)


static func _road_distance(at: Vector3) -> float:
	var spot := Vector2(at.x, at.z)
	var best := INF
	for road in Data.ROADS:
		var line: Array = road.points
		for k in line.size() - 1:
			best = minf(best, spot.distance_to(Geometry2D.get_closest_point_to_segment(spot, line[k], line[k + 1])))
	return best


func _is_lit(at: Vector2, radius: float) -> bool:
	for post: Transform3D in placements["camp_lantern"]:
		if at.distance_to(Vector2(post.origin.x, post.origin.z)) < radius:
			return true
	return false


## True within `margin` of a pad or a waystone. Overgrown places only keep their glade.
func _in_a_place(at: Vector2, margin: float, overgrown := false) -> bool:
	for p in Data.POIS:
		var keep: float = GLADES[p.id] if overgrown and GLADES.has(p.id) else p.flat_r + margin
		if at.distance_to(p.center) < keep:
			return true
	for w in Data.WAYSTONES:
		if at.distance_to(Vector2(w.pos.x, w.pos.z)) < Data.WAYSTONE_FLAT_R + margin:
			return true
	return false


func _grow_wilds() -> void:
	_scatter("tree_jungle_hero", 78, 4.8, 0.85, 1.3, _jungle_wish)
	_scatter("tree_jungle_med", 165, 3.6, 0.8, 1.4, _jungle_wish)
	_scatter("tree_bog_cypress", 84, 3.8, 0.8, 1.35, _bog_wish)
	_scatter("cliff_boulder", 175, 3.0, 0.7, 1.9, _rock_wish)
	_scatter("crystal_node", 72, 1.6, 0.7, 1.5, _crystal_wish)


## Tops a kind up to `total`. `wish` says how welcome it is at a spot, from 0 to 1.
func _scatter(kind: String, total: int, room: float, low: float, high: float, wish: Callable) -> void:
	var tries := 20000
	while placements[kind].size() < total and tries > 0:
		tries -= 1
		var at := Vector2(_rng.randf_range(-300.0, 300.0), _rng.randf_range(-300.0, 300.0))
		var size := _rng.randf_range(low, high)
		var yaw := _rng.randf_range(0.0, 360.0)
		if _rng.randf() >= wish.call(at) or _in_a_place(at, 1.5, kind.begins_with("tree")):
			continue
		if _blocks_vista(at) or _covers_glade(at) or not _is_free(at, room * size, 0.02):
			continue
		_prop(kind, at.x, at.y, yaw, size)
	if placements[kind].size() < total:
		push_warning("Only %d of %d %s found room" % [placements[kind].size(), total, kind])


## The view from the spawn to the East Citadel Bridge.
static func _blocks_vista(at: Vector2) -> bool:
	return at.distance_to(Geometry2D.get_closest_point_to_segment(at, Vector2(140, -90), Vector2(62, -12))) < 13.0


## At -34 degrees the tallest canopy can cross the camera ray well beyond the warp.
static func _covers_glade(at: Vector2) -> bool:
	var warp: Vector3 = Data.WARPS[2].pos
	var offset := at - Vector2(warp.x, warp.z)
	return offset.y >= 0.0 and (offset.length() < 11.0 or (absf(offset.x) < 9.0 and offset.y < 27.0))


static func _edge(at: Vector2) -> float:
	return Data.HALF - maxf(absf(at.x), absf(at.y))


static func _slope(at: Vector2) -> float:
	return Vector2(Terrain.sample_height(at.x + 1.0, at.y) - Terrain.sample_height(at.x - 1.0, at.y),
			Terrain.sample_height(at.x, at.y + 1.0) - Terrain.sample_height(at.x, at.y - 1.0)).length() * 0.5


## Thick in the north-west, thinner on the north-east ridges and along the outer rim.
static func _jungle_wish(at: Vector2) -> float:
	if Relief.sample(Relief.shore, at.x, at.y) < 3.0 or _slope(at) > 0.6 or _edge(at) < 28.0:
		return 0.0
	var cover := Terrain.sample_biome_weights(at.x, at.y)
	if cover.b > 0.1:
		return 0.0
	var wish := cover.g
	if at.x > 60.0 and at.y < -30.0:
		wish = maxf(wish, 0.22)
	if _edge(at) < 70.0:
		wish = maxf(wish, 0.16)
	return maxf(wish, 0.02)


static func _bog_wish(at: Vector2) -> float:
	var past := Relief.sample(Relief.shore, at.x, at.y)
	if past < 2.5 or _slope(at) > 0.6 or _edge(at) < 28.0:
		return 0.0
	var wish := Terrain.sample_biome_weights(at.x, at.y).b
	# The lagoon's banks, and the low ground between swamp and Collegium.
	if at.y > 130.0 and past < 26.0:
		wish = maxf(wish, 0.3)
	if at.y > 190.0 and at.x < 0.0:
		wish = maxf(wish, 0.1)
	return wish


static func _rock_wish(at: Vector2) -> float:
	var edge := _edge(at)
	var past := Relief.sample(Relief.shore, at.x, at.y)
	if edge < 16.0 or past < 0.5:
		return 0.0
	var wish := Terrain.sample_biome_weights(at.x, at.y).a
	if past < 9.0:
		wish = maxf(wish, 0.35)
	if edge < 46.0:
		wish = maxf(wish, 0.35)
	if at.distance_to(Vector2(-96, 22)) < 46.0:
		wish = maxf(wish, 0.8)
	return maxf(wish, 0.02)


## Near the places crystals come from, and at the foot of cliffs.
static func _crystal_wish(at: Vector2) -> float:
	if Relief.sample(Relief.shore, at.x, at.y) < 1.0 or _edge(at) < 26.0:
		return 0.0
	for id: String in ["crystal_quarry", "amethyst_pools", "fallen_monolith", "sunken_mine", "waterfall_sanctum"]:
		var p := Data.get_poi(id)
		if at.distance_to(p.center) < p.flat_r + 20.0:
			return 0.7
	for lip: Vector2 in [Data.UPPER_FALL, Data.LOWER_FALL]:
		if at.distance_to(lip) < 28.0:
			return 1.0
	return 0.12 * Terrain.sample_biome_weights(at.x, at.y).a


# Batches

func _make_batches() -> void:
	for kind in BATCHED:
		var parts := _parts_of(kind)
		var groups := {}
		for xf: Transform3D in placements[kind]:
			var cell := Terrain.chunk_of(xf.origin) / BATCH_CHUNKS
			if not groups.has(cell):
				groups[cell] = [] as Array[Transform3D]
			groups[cell].append(xf)
		var odd := 0
		for cell: Vector2i in groups:
			# Carry odd counts to the next cell so clean shows exactly half per kind.
			var half: int = (groups[cell].size() + odd) >> 1
			odd = (groups[cell].size() + odd) % 2
			for part: MeshInstance3D in parts:
				_add_batch(kind, cell, part, groups[cell], half)
		for part: MeshInstance3D in parts:
			var triangles: int = _mesh_triangles(part.mesh) * placements[kind].size()
			_batch_triangles += triangles
			if UNDERGROWTH.has(kind):
				_understory_triangles += triangles
			part.free()


## Loose copies of a model's meshes, one for each part. The caller frees them.
func _parts_of(kind: String) -> Array[MeshInstance3D]:
	var parts: Array[MeshInstance3D] = []
	if kind == "piling":
		var post := MeshInstance3D.new()
		post.name = "PilingPost"
		var box := BoxMesh.new()
		box.size = Vector3.ONE
		box.material = _own_material("PM_DarkWood")
		post.mesh = box
		parts.append(post)
		return parts
	var model := Mats.load_glb_with_materials(MODEL_DIR + kind + ".glb", reveal_materials)
	if model == null:
		return parts
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		node.owner = null
		node.get_parent().remove_child(node)
		parts.append(node)
	model.free()
	return parts


func _add_batch(kind: String, cell: Vector2i, part: MeshInstance3D, stands: Array[Transform3D], half: int) -> void:
	var middle := (Vector2(cell) + Vector2(0.5, 0.5)) * Data.CHUNK_SIZE * BATCH_CHUNKS - Vector2(Data.HALF, Data.HALF)
	var home := Vector3(middle.x, 0.0, middle.y)
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.mesh = part.mesh
	many.instance_count = stands.size()
	if UNDERGROWTH.has(kind):
		_density_batches.append(many)
		_clean_counts.append(half)
	for k in stands.size():
		many.set_instance_transform(k, stands[k].translated(-home))
	var batch := MultiMeshInstance3D.new()
	batch.name = "%s_%s_%d_%d" % [kind, part.name, cell.x, cell.y]
	batch.multimesh = many
	batch.position = home
	var title := String(part.name)
	if title.contains("Glow") or title.contains("Shards"):
		batch.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Each square's crystals pulse in their own time.
	if part.mesh.surface_get_material(0) == Mats.get_material(Mats.CRYSTAL) and part.mesh.get_surface_count() == 1:
		var m := Mats.get_material(Mats.CRYSTAL, 0.7 * ((cell.x + cell.y * 2) % 5 + 1))
		if not reveal_materials.has(m):
			reveal_materials.append(m)
		batch.material_override = m
	add_child(batch)
	_home(batch, Rect2i(cell * BATCH_CHUNKS, Vector2i.ONE * BATCH_CHUNKS))
