class_name WorldV8Streamer
extends Node3D
## Draws the world of WorldV8Layout. The 5 by 5 chunks round the focus stand in full: ground
## to walk on, water, trees and lantern posts. Everything else is one distant mesh in a
## single draw call, which also carries the citadel's outline and the six horizon beacons and
## gives way, chunk by chunk, to whatever stands in full.
##
## Roadside lanterns burn in Hearthlight and Duskwood. In Farnight they stand cold until a
## wizard lights them, go out again with the next raid, and burn for good once the land they
## belong to is purified. All of that is kept here, whether or not their chunk stands.
##
## To dress chunks from outside, connect chunk_built. A chunk's node lies at its north-west
## corner, at height 0; what is added to it goes when the chunk goes.
##
## Add it at the origin and call update_focus() every tick. Chunks are built nearest first,
## for a few milliseconds a frame; flush() builds the rest of them at once. A camera needs a
## far plane of about 2,000 m to see the whole horizon.

## A chunk stands: hang props on `chunk_node`. Turn with_trees off if they bring their own.
signal chunk_built(cx: int, cz: int, chunk_node: Node3D)
## A chunk is about to go, its node still whole.
signal chunk_unloading(cx: int, cz: int)

const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")

const TERRAIN_SHADER := "res://province/shaders/province_terrain.gdshader"
const MODELS := {
	"lantern": "res://province/assets/models/camp_lantern.glb",
	"med": "res://province/assets/models/tree_jungle_med.glb",
	"bog": "res://province/assets/models/tree_bog_cypress.glb",
	"small": "res://diorama/assets/models/tree_small.glb",
}
## How big each tree grows, least and most.
const TREE_SIZES := {"med": Vector2(0.75, 1.25), "bog": Vector2(0.7, 1.1), "small": Vector2(1.1, 1.8)}

## Chunks to each side of the middle one.
const REACH := 2
const MAX_ACTIVE := (REACH * 2 + 1) * (REACH * 2 + 1)
## The window only moves on when the focus is this far into the next chunk, so pacing over a
## border rebuilds nothing.
const HOLD := 6.0
const TREE_GRID := 8.0
const SOLID_LAYER := 1

const AMBER := Color("ffb040")
const LAMP_AT := Vector3(0.7, 1.9, 0.0)
const LAMPS := 10
const LAMP_REACH := 9.0
const LAMP_ENERGY := 1.8

# Far land, sRGB, as the cozy horizon paints it.
const TURF := Color("4a5668")
const WOODS := Color("3a2c66")
const MUD := Color("2c3454")
const SLATE := Color("7566a3")
const PATH := Color("8b7a8c")
const COBALT := Color("2450c8")
const MASONRY := Color("5f5488")
const SPIRE := Color("2c2850")
const WINDOW := Color("ffc828")
const TIMBER := Color("5a4048")
const SAIL := Color("d8ccc0")
const PLASTER := Color("b8a8b4")
const TILE := Color("8c3a50")
const OBSIDIAN := Color("1c2238")
const STEEL := Color("8490b0")
const COLD_GLASS := Color("33405c")

## Metres the distant land runs on past the world's edge, so that no rim is seen.
const APRON := 1200.0
# How a part of the distant mesh behaves: UV.x says when it gives way, UV.y how it glows.
const STAYS := Vector2(1.0, 0.0)
const STAYS_LIT := Vector2(1.0, 1.0)
const CROWN := Vector2(1.0, 2.0)
const OUTLINE := Vector2(0.5, 0.0)
const OUTLINE_LIT := Vector2(0.5, 1.0)

const MACRO_CODE := "
shader_type spatial;
render_mode cull_back, fog_disabled;
// The land beyond the window, painted by vertex colour (sRGB). UV.x is 0 on what a chunk
// replaces, 0.5 on the citadel's outline, 1 on what always stays. UV.y is 1 on lit windows and
// 2 on the beacons' crowns, which no haze dims. The haze is its own, so the horizon outlasts the fog.
uniform sampler2D standing : filter_nearest, repeat_disable;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;
uniform bool outline = true;

#define CEL_LIGHT
#define RIM_STRENGTH 0.10
#include \"res://province/shaders/province_common.gdshaderinc\"

const vec3 HAZE = vec3(0.0467, 0.0284, 0.1878); // #3D2F78
varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	if (UV.y > 1.5) {
		// A crown grows with distance, so that it is never less than a few pixels wide.
		VERTEX += NORMAL * max(distance(world_pos, CAMERA_POSITION_WORLD) * 0.004 - 2.0, 0.0);
	}
}

void fragment() {
	if (!outline && UV.x > 0.25 && UV.x < 0.75) {
		discard;
	}
	if (UV.x < 0.25 && texture(standing, world_pos.xz / 1600.0 + 0.5).r > 0.5) {
		discard;
	}
	// At a triangle's edge the colour can run a hair below zero.
	vec3 paint = pow(max(COLOR.rgb, vec3(0.0)), vec3(2.2));
	paint *= 0.72 + 0.56 * blotches(world_pos.xz / 11.0 + world_pos.y * 0.05);
	float away = smoothstep(90.0, 1100.0, length(world_pos - CAMERA_POSITION_WORLD));
	vec3 glow = HAZE * away * 0.55;
	paint *= 1.0 - 0.75 * away;
	glow = mix(glow, paint * 2.4, min(UV.y, 1.0));
	if (reveal > 0.0) {
		float shown = smoothstep(0.0, 1.0, reveal * 1.6 - 0.6 * blotch(world_pos.xz / 23.0));
		float rise = world_pos.y / 8.0;
		float thin = max(fwidth(rise), 0.001);
		float line = (1.0 - smoothstep(thin * 0.7, thin * 1.6, abs(fract(rise - 0.5) - 0.5))) * (1.0 - smoothstep(0.18, 0.45, thin));
		float pulse = 0.55 + 0.45 * sin(rise * 1.3 - clock * 1.1);
		glow = mix(glow, MOSS * away * 0.8 + PHOSPHOR * line * pulse * 0.6, shown);
		paint = mix(paint, board(paint), shown);
	}
	if (UV.y > 1.5) {
		paint = vec3(0.0);
		glow = pow(max(COLOR.rgb, vec3(0.0)), vec3(2.2)) * (1.25 + 0.15 * sin(clock * 1.7 + world_pos.x));
	}
	ALBEDO = paint;
	EMISSION = glow;
	ROUGHNESS = 0.96;
	SPECULAR = 0.1;
	to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
}
"

## Build chunks without a hand on the tiller, this many milliseconds a frame (one at least).
@export var build_budget_ms := 4.0
## Give the ground a body for physics. The wizard himself walks on the layout's numbers.
@export var with_collision := true
## Grow the plain trees of the prototype. Off, a dresser is expected to bring the woods.
@export var with_trees := true

## Everything that takes part in the reveal: each has `reveal` and `clock`.
var reveal_materials: Array[ShaderMaterial] = []
var macro_lod: MeshInstance3D
var focus_chunk := Vector2i(-1, -1)
var macro_build_ms := 0.0
## Milliseconds of every chunk built so far, oldest first; only the last few hundred are kept.
var chunk_times := PackedFloat32Array()
var chunks_built := 0
var chunks_dropped := 0

var _chunks := {}
var _waiting: Array[Vector2i] = []
var _standing: Image
var _standing_tex: ImageTexture
var _macro_material: ShaderMaterial
var _ground_material: ShaderMaterial
var _water_material: ShaderMaterial
var _patches: FastNoiseLite
## Per model: an array of [mesh, transform, casts a shadow].
var _parts := {}
var _lamps: Array[OmniLight3D] = []
var _lamps_at := Vector3.INF
var _macro_heights := PackedFloat32Array()
var _order := PackedInt32Array()
## Farnight's lanterns: (chunk x, chunk z, number in the chunk) -> the land each belongs to.
var _cold := {}
## Those of them a wizard has lit in this raid, and the lands where they burn for good.
var _ignited := {}
var _purified := {}


func _ready() -> void:
	setup()


## Lays the distant land and readies the materials. Runs by itself once in the tree.
func setup() -> void:
	if macro_lod != null:
		return
	Layout.ensure_baked()
	_patches = FastNoiseLite.new()
	_patches.seed = Layout.SEED + 1
	_patches.frequency = 0.05
	_make_materials()
	for kind: String in MODELS:
		_parts[kind] = _read_parts(MODELS[kind])
	_parts["lantern_cold"] = _put_out(_parts["lantern"])
	for j in Layout.CHUNKS:
		for i in Layout.CHUNKS:
			var lands := Layout.lantern_lands_in(Vector2i(i, j))
			for k in lands.size():
				if lands[k] != "":
					_cold[Vector3i(i, j, k)] = lands[k]
	_make_order()
	var began := Time.get_ticks_usec()
	_build_macro()
	macro_build_ms = (Time.get_ticks_usec() - began) / 1000.0
	for k in LAMPS:
		var lamp := OmniLight3D.new()
		lamp.name = "Lamp%d" % k
		lamp.light_color = AMBER
		lamp.light_energy = LAMP_ENERGY
		lamp.omni_range = LAMP_REACH
		lamp.visible = false
		add_child(lamp)
		_lamps.append(lamp)


## Moves the window. What falls out of it goes at once, what comes in is queued.
func update_focus(world_pos: Vector3) -> void:
	setup()
	var chunk := Layout.chunk_of(world_pos.x, world_pos.z)
	if chunk != focus_chunk:
		var here := Rect2(Layout.chunk_origin(focus_chunk), Vector2.ONE * Layout.CHUNK_SIZE)
		if focus_chunk.x < 0 or not here.grow(HOLD).has_point(Vector2(world_pos.x, world_pos.z)):
			focus_chunk = chunk
			_move_window()
	if _lamps_at.distance_squared_to(world_pos) > 4.0:
		_lamps_at = world_pos
		_light_lamps()


## Builds everything still queued.
func flush() -> void:
	while not _waiting.is_empty():
		_raise(_waiting.pop_front())


func active_count() -> int:
	return _chunks.size()


func pending_count() -> int:
	return _waiting.size()


func active_chunks() -> Array[Vector2i]:
	var found: Array[Vector2i] = []
	found.assign(_chunks.keys())
	return found


func is_chunk_active(chunk: Vector2i) -> bool:
	return _chunks.has(chunk)


## The node of a standing chunk, or null.
func get_chunk(chunk: Vector2i) -> Node3D:
	return _chunks.get(chunk)


## The citadel's outline in the distant mesh. Hide it while the real one stands.
func set_citadel_outline(shown: bool) -> void:
	setup()
	_macro_material.set_shader_parameter("outline", shown)


# Farnight's lanterns

## Lights the cold lantern nearest to `world_pos`: {"position", "region", "distance"}, or an
## empty dictionary if none is within `max_dist`. Distances are over the ground.
func ignite_nearest_lantern(world_pos: Vector3, max_dist := 6.0) -> Dictionary:
	var best := {}
	var key := Vector3i.ZERO
	for near: Vector3i in _cold_within(world_pos, max_dist):
		var post := _post(near)
		var away := Vector2(post.x - world_pos.x, post.z - world_pos.z).length()
		if best.is_empty() or away < best.distance:
			key = near
			best = {"position": Vector3(post.x, post.y, post.z), "region": _cold[near], "distance": away}
	if not best.is_empty():
		_ignited[key] = true
		_relight([key])
	return best


## Lights every cold lantern this near and says how many that were.
func ignite_lanterns_in_radius(world_pos: Vector3, radius := 8.0) -> int:
	var keys := _cold_within(world_pos, radius)
	for key: Vector3i in keys:
		_ignited[key] = true
	_relight(keys)
	return keys.size()


## The land's landmark is cleansed: its lanterns burn from now on, raid after raid. Says how
## many of them were still cold. Only Farnight's four lands can be purified; others give 0.
func purify_farnight_region(region_id: String) -> int:
	setup()
	if Layout.get_biome(region_id).get("ring", 0) != 3:
		return 0
	var keys: Array[Vector3i] = []
	for key: Vector3i in _cold:
		if _cold[key] == region_id and not is_lantern_lit(key):
			keys.append(key)
	_purified[region_id] = true
	_relight(keys)
	return keys.size()


## A new raid: what wizards lit goes out again. Lands purified here before stay lit, and so
## do those in `purified_regions`, as a saved game remembers them.
func reset_raid_lanterns(purified_regions: Array[String] = []) -> void:
	setup()
	_ignited.clear()
	for region in purified_regions:
		if Layout.get_biome(region).get("ring", 0) == 3:
			_purified[region] = true
	_relight(_cold.keys())


func is_region_purified(region_id: String) -> bool:
	return _purified.has(region_id)


## What a saved game should remember.
func purified_regions() -> Array[String]:
	var found: Array[String] = []
	found.assign(_purified.keys())
	return found


## Does the k-th of Layout.lanterns_in(chunk) burn? `key` is (chunk x, chunk z, k).
func is_lantern_lit(key: Vector3i) -> bool:
	return not _cold.has(key) or _ignited.has(key) or _purified.has(_cold[key])


func _post(key: Vector3i) -> Vector4:
	return Layout.lanterns_in(Vector2i(key.x, key.y))[key.z]


func _cold_within(world_pos: Vector3, reach: float) -> Array[Vector3i]:
	setup()
	var found: Array[Vector3i] = []
	var low := Layout.chunk_of(world_pos.x - reach, world_pos.z - reach)
	var high := Layout.chunk_of(world_pos.x + reach, world_pos.z + reach)
	for j in range(low.y, high.y + 1):
		for i in range(low.x, high.x + 1):
			for k in Layout.lanterns_in(Vector2i(i, j)).size():
				var key := Vector3i(i, j, k)
				var post := _post(key)
				if not is_lantern_lit(key) and Vector2(post.x - world_pos.x, post.z - world_pos.z).length() <= reach:
					found.append(key)
	return found


## Sets up anew the lanterns of every standing chunk these belong to.
func _relight(keys: Array) -> void:
	var touched := {}
	for key: Vector3i in keys:
		touched[Vector2i(key.x, key.y)] = true
	for chunk: Vector2i in touched:
		if _chunks.has(chunk):
			for child: Node in _chunks[chunk].get_children():
				if child.has_meta("lantern"):
					child.free()
			_set_lanterns(_chunks[chunk], chunk)
	# The next update_focus() shares out the real lights anew.
	_lamps_at = Vector3.INF


func _set_lanterns(root: Node3D, chunk: Vector2i) -> void:
	var warm: Array[Transform3D] = []
	var cold: Array[Transform3D] = []
	var posts := Layout.lanterns_in(chunk)
	for k in posts.size():
		var home := _post_home(posts[k])
		home.origin -= root.position
		(warm if is_lantern_lit(Vector3i(chunk.x, chunk.y, k)) else cold).append(home)
	for node in _plant(root, "Lanterns", "lantern", warm) + _plant(root, "ColdLanterns", "lantern_cold", cold):
		node.set_meta("lantern", true)


## Height of the distant land here. It never stands above the real ground or water.
func macro_height_at(x: float, z: float) -> float:
	return Layout._coarse(_macro_heights, x, z) if _macro_heights.size() > 0 else 0.0


func set_reveal(amount: float) -> void:
	for m in reveal_materials:
		m.set_shader_parameter("reveal", amount)


func set_clock(seconds: float) -> void:
	for m in reveal_materials:
		m.set_shader_parameter("clock", seconds)


func _process(_delta: float) -> void:
	var began := Time.get_ticks_usec()
	while not _waiting.is_empty():
		_raise(_waiting.pop_front())
		if (Time.get_ticks_usec() - began) / 1000.0 >= build_budget_ms:
			break


# The window

func _move_window() -> void:
	var wanted := {}
	for j in range(-REACH, REACH + 1):
		for i in range(-REACH, REACH + 1):
			var chunk := focus_chunk + Vector2i(i, j)
			if mini(chunk.x, chunk.y) >= 0 and maxi(chunk.x, chunk.y) < Layout.CHUNKS:
				wanted[chunk] = true
	var changed := false
	for chunk: Vector2i in _chunks.keys():
		if not wanted.has(chunk):
			chunk_unloading.emit(chunk.x, chunk.y)
			_chunks[chunk].queue_free()
			_chunks.erase(chunk)
			_standing.set_pixelv(chunk, Color.BLACK)
			chunks_dropped += 1
			changed = true
	if changed:
		_standing_tex.update(_standing)
	_waiting.clear()
	for chunk: Vector2i in wanted:
		if not _chunks.has(chunk):
			_waiting.append(chunk)
	var middle := focus_chunk
	_waiting.sort_custom(func(a: Vector2i, b: Vector2i) -> bool:
		var near := (a - middle).length_squared()
		var far := (b - middle).length_squared()
		return near < far or near == far and a < b)


func _raise(chunk: Vector2i) -> void:
	var began := Time.get_ticks_usec()
	var node := _build_chunk(chunk)
	add_child(node)
	_chunks[chunk] = node
	_standing.set_pixelv(chunk, Color.WHITE)
	_standing_tex.update(_standing)
	_lamps_at = Vector3.INF
	chunks_built += 1
	if chunk_times.size() >= 512:
		chunk_times.remove_at(0)
	chunk_times.append((Time.get_ticks_usec() - began) / 1000.0)
	chunk_built.emit(chunk.x, chunk.y, node)


## The few real lights go to the burning posts nearest the focus.
func _light_lamps() -> void:
	var at := Vector2(_lamps_at.x, _lamps_at.z)
	var posts: Array = []
	for chunk: Vector2i in _chunks:
		if maxi(absi(chunk.x - focus_chunk.x), absi(chunk.y - focus_chunk.y)) <= 1:
			var here := Layout.lanterns_in(chunk)
			for k in here.size():
				if is_lantern_lit(Vector3i(chunk.x, chunk.y, k)):
					posts.append(here[k])
	posts.sort_custom(func(a: Vector4, b: Vector4) -> bool:
		return at.distance_squared_to(Vector2(a.x, a.z)) < at.distance_squared_to(Vector2(b.x, b.z)))
	for k in LAMPS:
		_lamps[k].visible = k < posts.size()
		if k < posts.size():
			_lamps[k].position = _post_home(posts[k]) * LAMP_AT


static func _post_home(post: Vector4) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, post.w), Vector3(post.x, post.y, post.z))


# Materials and models

func _make_materials() -> void:
	_ground_material = Mats.make_terrain_material()
	var shader := Shader.new()
	# The cozy pockets' own version of the province's ground: smaller stones and no gloomy
	# west. Each land's colour is laid over it.
	var code := (load(TERRAIN_SHADER) as Shader).code
	for change: Array in [
		["CLIFF_SPAN = 9.0", "CLIFF_SPAN = 5.0"], ["ROAD_SPAN = 5.0", "ROAD_SPAN = 3.2"],
		["JUNGLE_SPAN = 7.0", "JUNGLE_SPAN = 4.5"], ["BOG_SPAN = 9.0", "BOG_SPAN = 5.0"],
		["float west = (1.0 - smoothstep(-12.0, 0.0, ground.x)) * (1.0 - reveal);", "float west = 0.0;"],
		["varying vec3 world_normal;", "varying vec3 world_normal;\nvarying vec3 land_tint;"],
		["world_normal = mat3(MODEL_MATRIX) * NORMAL;", "world_normal = mat3(MODEL_MATRIX) * NORMAL;\n\tland_tint = CUSTOM0.rgb;"],
		["paint *= 0.82 + 0.36 * broad;", "paint *= (0.82 + 0.36 * broad) * land_tint * 1.9;"],
	]:
		if not code.contains(change[0]):
			push_error("The ground shader no longer says: %s" % change[0])
		code = code.replace(change[0], change[1])
	shader.code = code
	_ground_material.shader = shader
	_water_material = Mats.make_water_material({"murk": 0.0})

	_standing = Image.create_empty(Layout.CHUNKS, Layout.CHUNKS, false, Image.FORMAT_R8)
	_standing_tex = ImageTexture.create_from_image(_standing)
	_macro_material = ShaderMaterial.new()
	_macro_material.shader = Shader.new()
	_macro_material.shader.code = MACRO_CODE
	_macro_material.set_shader_parameter("standing", _standing_tex)
	reveal_materials.append_array([_ground_material, _water_material, _macro_material])


func _read_parts(path: String) -> Array:
	var root: Node3D
	if path.begins_with("res://diorama"):
		root = Glb.load_scene(path)
		if root != null:
			Glb.apply_diorama_materials(root, reveal_materials)
	else:
		root = Mats.load_glb_with_materials(path, reveal_materials)
	var parts := []
	if root == null:
		push_error("No model at %s" % path)
		return parts
	for node: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		var home := node.transform
		var above := node.get_parent()
		while above != root and above is Node3D:
			home = (above as Node3D).transform * home
			above = above.get_parent()
		# Paint laid over a node would be lost with it.
		var mesh := node.mesh
		for i in mesh.get_surface_count():
			var paint := node.get_active_material(i)
			if paint != mesh.surface_get_material(i):
				mesh = mesh.duplicate() if mesh == node.mesh else mesh
				mesh.surface_set_material(i, paint)
		parts.append([mesh, home, not node.name.contains("Glow")])
	root.free()
	return parts


## The same lantern without its flame: cold glass in the iron.
func _put_out(lit: Array) -> Array:
	var glass := Mats.get_material("PM_Iron").duplicate() as ShaderMaterial
	glass.set_shader_parameter("tint", COLD_GLASS)
	glass.set_shader_parameter("roughness_val", 0.2)
	reveal_materials.append(glass)
	var parts := []
	for part: Array in lit:
		var mesh: Mesh = part[0]
		if not part[2]:
			mesh = mesh.duplicate()
			for i in mesh.get_surface_count():
				mesh.surface_set_material(i, glass)
		parts.append([mesh, part[1], part[2]])
	return parts


# A chunk

## Triangles are the same for every chunk: the ground first, then the skirt round it.
func _make_order() -> void:
	const N := Layout.CHUNK_CELLS
	const W := N + 1
	for j in N:
		for i in N:
			var a := j * W + i
			_order.append_array(PackedInt32Array([a, a + 1, a + W + 1, a, a + W + 1, a + W]))
	for k in _rim_loop().size():
		var a: int = _rim_loop()[k]
		var b: int = _rim_loop()[(k + 1) % (N * 4)]
		var c := W * W + k
		var d := W * W + (k + 1) % (N * 4)
		_order.append_array(PackedInt32Array([a, d, b, a, c, d]))


## The points round a chunk's edge, clockwise seen from above.
func _rim_loop() -> PackedInt32Array:
	const N := Layout.CHUNK_CELLS
	const W := N + 1
	var loop := PackedInt32Array()
	for i in N:
		loop.append(i)
	for j in N:
		loop.append(j * W + N)
	for i in N:
		loop.append(N * W + N - i)
	for j in N:
		loop.append((N - j) * W)
	return loop


func _build_chunk(chunk: Vector2i) -> Node3D:
	const N := Layout.CHUNK_CELLS
	const W := N + 1
	const SIDE := Layout.SIDE
	const CELL := Layout.CELL
	var heights := Layout.heights()
	var worn := Layout.path_weights()
	var mix := Layout.ground_mix()
	var tint := Layout.ground_tint()
	var levels := Layout.water_levels()
	var corner := chunk * N
	var origin := Layout.chunk_origin(chunk)
	var root := Node3D.new()
	root.name = "Chunk_%02d_%02d" % [chunk.x, chunk.y]
	root.position = Vector3(origin.x, 0.0, origin.y)

	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var tints := PackedByteArray()
	var is_wet := false
	for j in W:
		var gj := corner.y + j
		var cj := mini(gj >> 2, Layout.COARSE_SIDE - 2)
		var v := gj * 0.25 - cj
		for i in W:
			var gi := corner.x + i
			var k := gj * SIDE + gi
			var y := heights[k]
			points.append(Vector3(i * CELL, y, j * CELL))
			var west := heights[k - 1] if gi > 0 else y
			var east := heights[k + 1] if gi < SIDE - 1 else y
			var north := heights[k - SIDE] if gj > 0 else y
			var south := heights[k + SIDE] if gj < SIDE - 1 else y
			normals.append(Vector3(west - east, 2.0 * CELL, north - south).normalized())
			var ci := mini(gi >> 2, Layout.COARSE_SIDE - 2)
			var u := gi * 0.25 - ci
			var c := cj * Layout.COARSE_SIDE + ci
			var d := c + Layout.COARSE_SIDE
			var land := mix[c].lerp(mix[c + 1], u).lerp(mix[d].lerp(mix[d + 1], u), v)
			var hue := tint[c].lerp(tint[c + 1], u).lerp(tint[d].lerp(tint[d + 1], u), v)
			var patch := _patches.get_noise_2d(origin.x + i * CELL, origin.y + j * CELL)
			var bare := 1.0 - worn[k]
			var mud := land.y - patch * 0.5
			if levels[k] > Layout.NO_WATER:
				is_wet = is_wet or levels[k] > y
				mud = maxf(mud, 1.0 - smoothstep(0.3, 1.4, y - levels[k]))
			colors.append(Color(worn[k], clampf(land.x + patch * 0.6, 0.0, 1.0) * bare,
				clampf(mud, 0.0, 1.0) * 0.85 * bare, clampf(land.z + patch * 0.5, 0.0, 0.8) * bare))
			tints.append(int(hue.r * 255.0))
			tints.append(int(hue.g * 255.0))
			tints.append(int(hue.b * 255.0))
			tints.append(255)
	# A skirt down to below the distant land shuts the gap where the two meet.
	for k in _rim_loop():
		var p := points[k]
		p.y = minf(p.y, macro_height_at(origin.x + p.x, origin.y + p.z)) - 1.0
		points.append(p)
		normals.append(normals[k])
		colors.append(colors[k])
		tints.append_array(tints.slice(k * 4, k * 4 + 4))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_CUSTOM0] = tints
	arrays[Mesh.ARRAY_INDEX] = _order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {},
		Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
	_show(root, "Ground", mesh, _ground_material, true)

	if with_collision:
		var faces := PackedVector3Array()
		faces.resize(N * N * 6)
		for k in faces.size():
			faces[k] = points[_order[k]]
		var shape := ConcavePolygonShape3D.new()
		shape.set_faces(faces)
		var body := StaticBody3D.new()
		body.name = "Body"
		body.collision_layer = 1 << (SOLID_LAYER - 1)
		body.collision_mask = 0
		var holder := CollisionShape3D.new()
		holder.shape = shape
		body.add_child(holder)
		root.add_child(body)

	if is_wet:
		_pour_water(root, chunk, points, levels)
	_set_lanterns(root, chunk)
	if with_trees:
		_grow_trees(root, chunk)
	return root


func _show(parent: Node3D, title: String, mesh: Mesh, paint: Material, casts: bool) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = paint
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if casts else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


func _pour_water(root: Node3D, chunk: Vector2i, ground: PackedVector3Array, levels: PackedFloat32Array) -> void:
	const N := Layout.CHUNK_CELLS
	const W := N + 1
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	var banks := PackedVector2Array()
	var depths := PackedVector2Array()
	var order := PackedInt32Array()
	var made := {}
	for j in N:
		for i in N:
			var a := j * W + i
			var corners := PackedInt32Array([a, a + 1, a + W + 1, a + W])
			var wet := false
			var whole := true
			for k in corners:
				var level := levels[(chunk.y * N + k / W) * Layout.SIDE + chunk.x * N + k % W]
				whole = whole and level > Layout.NO_WATER
				wet = wet or level > ground[k].y
			if not (wet and whole):
				continue
			for k in corners:
				if made.has(k):
					continue
				made[k] = points.size()
				var level := levels[(chunk.y * N + k / W) * Layout.SIDE + chunk.x * N + k % W]
				var course := Layout.river_course(ground[k].x + root.position.x, ground[k].z + root.position.z)
				points.append(Vector3(ground[k].x, level, ground[k].z))
				colors.append(Color(0.5 + course.z * 0.5, 0.5 + course.w * 0.5, 0.0))
				banks.append(Vector2(course.x, course.y))
				depths.append(Vector2(maxf(level - ground[k].y, 0.0), 0.0))
			for k: int in [0, 1, 2, 0, 2, 3]:
				order.append(made[corners[k]])
	if order.is_empty():
		return
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = banks
	arrays[Mesh.ARRAY_TEX_UV2] = depths
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_show(root, "Water", mesh, _water_material, false)


## Trees stand thickest on hilltops and ridges, where they close the view between pockets,
## and leave the hollows open. The same chunk always grows the same trees.
func _grow_trees(root: Node3D, chunk: Vector2i) -> void:
	var origin := Layout.chunk_origin(chunk)
	var dice := RandomNumberGenerator.new()
	dice.seed = hash(Vector3i(chunk.x, chunk.y, Layout.SEED))
	var groves := {}
	var rows := int(Layout.CHUNK_SIZE / TREE_GRID)
	for j in rows:
		for i in rows:
			var x := origin.x + (i + dice.randf()) * TREE_GRID
			var z := origin.y + (j + dice.randf()) * TREE_GRID
			var luck := dice.randf()
			var size := dice.randf()
			var yaw := dice.randf() * TAU
			if luck > 0.9 or not Layout.is_walkable(x, z) or Layout.path_weight_at(x, z) > 0.0:
				continue
			var y := Layout.height_at(x, z)
			var biome := Layout.biome_at(x, z)
			if luck > biome.trees * lerpf(0.25, 0.95, smoothstep(-2.0, 5.0, y - Layout.elevation_at(x, z))):
				continue
			if Layout.water_height_at(x, z) > y or Layout.in_clearing(x, z, 3.0):
				continue
			var kind: String = biome.tree
			var span: Vector2 = TREE_SIZES[kind]
			var turned := Basis(Vector3.UP, yaw).scaled(Vector3.ONE * lerpf(span.x, span.y, size))
			if not groves.has(kind):
				groves[kind] = [] as Array[Transform3D]
			# Set a little into the slope, so no root hangs in the air.
			groves[kind].append(Transform3D(turned, Vector3(x - origin.x, y - 0.35 * minf(Layout.slope_at(x, z), 0.9), z - origin.y)))
	for kind: String in groves:
		_plant(root, "Trees_" + kind, kind, groves[kind])


func _plant(root: Node3D, title: String, kind: String, homes: Array[Transform3D]) -> Array[Node]:
	var planted: Array[Node] = []
	if homes.is_empty():
		return planted
	for part: Array in _parts[kind]:
		var many := MultiMesh.new()
		many.transform_format = MultiMesh.TRANSFORM_3D
		many.mesh = part[0]
		many.instance_count = homes.size()
		for k in homes.size():
			many.set_instance_transform(k, homes[k] * (part[1] as Transform3D))
		var node := MultiMeshInstance3D.new()
		node.name = title
		node.multimesh = many
		if not part[2]:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		root.add_child(node, true)
		planted.append(node)
	return planted


# The distant land

func _build_macro() -> void:
	const N := Layout.COARSE_SIDE
	const FINE := Layout.SIDE
	const STEP := 4
	var heights := Layout.heights()
	var levels := Layout.water_levels()
	var worn := Layout.path_weights()
	# Open water shows its surface, not its bed. Each point takes the lowest height within reach of its triangles, so the distant land
	# always lies under the real one and skirts can close the seam.
	var lows := PackedFloat32Array()
	lows.resize(FINE * N)
	for j in FINE:
		for i in N:
			var low := INF
			for k in range(maxi(i * STEP - STEP, 0), mini(i * STEP + STEP, FINE - 1) + 1):
				low = minf(low, maxf(heights[j * FINE + k], levels[j * FINE + k] - 0.05))
			lows[j * N + i] = low
	_macro_heights.resize(N * N)
	for j in N:
		for i in N:
			var low := INF
			for k in range(maxi(j * STEP - STEP, 0), mini(j * STEP + STEP, FINE - 1) + 1):
				low = minf(low, lows[k * N + i])
			_macro_heights[j * N + i] = low

	var mix := Layout.ground_mix()
	var tint := Layout.ground_tint()
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var marks := PackedVector2Array()
	for j in N:
		for i in N:
			var k := j * N + i
			points.append(Vector3(i * Layout.COARSE - Layout.HALF, _macro_heights[k], j * Layout.COARSE - Layout.HALF))
			var run := _macro_heights[j * N + maxi(i - 1, 0)] - _macro_heights[j * N + mini(i + 1, N - 1)]
			var fall := _macro_heights[maxi(j - 1, 0) * N + i] - _macro_heights[mini(j + 1, N - 1) * N + i]
			var normal := Vector3(run, 2.0 * Layout.COARSE, fall).normalized()
			normals.append(normal)
			var paint := TURF.lerp(WOODS, mix[k].x * 0.8).lerp(MUD, mix[k].y * 0.8)
			paint = paint.lerp(SLATE, maxf(mix[k].z * 0.7, 1.0 - smoothstep(0.66, 0.86, normal.y)))
			# Brooks and paths are narrower than this grid, so look about for them.
			var trodden := 0.0
			var wet := false
			for v in range(maxi(j * STEP - 2, 0), mini(j * STEP + 2, FINE - 1) + 1):
				for u in range(maxi(i * STEP - 2, 0), mini(i * STEP + 2, FINE - 1) + 1):
					var near := v * FINE + u
					trodden = maxf(trodden, worn[near])
					wet = wet or levels[near] > heights[near]
			paint = COBALT if wet else (paint * tint[k] * 1.9).lerp(PATH, trodden * 0.7)
			colors.append(Color(clampf(paint.r, 0.0, 1.0), clampf(paint.g, 0.0, 1.0), clampf(paint.b, 0.0, 1.0)))
			marks.append(Vector2.ZERO)
	var order := PackedInt32Array()
	for j in N - 1:
		for i in N - 1:
			var a := j * N + i
			order.append_array(PackedInt32Array([a, a + 1, a + N + 1, a, a + N + 1, a + N]))
	# Past the world's edge the land runs on as it was, into the haze.
	var rim := PackedInt32Array()
	for k in N - 1:
		rim.append(k)
	for k in N - 1:
		rim.append(k * N + N - 1)
	for k in N - 1:
		rim.append(N * N - 1 - k)
	for k in N - 1:
		rim.append((N - 1 - k) * N)
	var first := points.size()
	for k in rim:
		for far in 2:
			var out := (Layout.HALF + APRON) / Layout.HALF if far == 1 else 1.0
			points.append(points[k] * Vector3(out, 1.0, out))
			normals.append(Vector3.UP)
			colors.append(colors[k])
			marks.append(STAYS)
	for k in rim.size():
		var a := first + k * 2
		var b := first + (k + 1) % rim.size() * 2
		order.append_array(PackedInt32Array([a + 1, b + 1, b, a + 1, b, a]))

	var clay := Clay.new()
	_raise_citadel(clay)
	for beacon in Layout.BEACONS:
		_raise_beacon(clay, beacon)
	var base := points.size()
	points.append_array(clay.points)
	normals.append_array(clay.normals)
	colors.append_array(clay.colors)
	marks.append_array(clay.marks)
	for k in clay.order:
		order.append(base + k)

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = marks
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	macro_lod = _show(self, "MacroLod", mesh, _macro_material, false)


## Simple solids for the distant mesh, each put where `home` says.
class Clay:
	var home := Transform3D.IDENTITY
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var marks := PackedVector2Array()
	var order := PackedInt32Array()

	## A flat face, its corners clockwise as seen from outside.
	func face(corners: Array, paint: Color, mark := STAYS) -> void:
		var base := points.size()
		for corner: Vector3 in corners:
			points.append(home * corner)
			colors.append(paint)
			marks.append(mark)
		var normal := (points[base + 2] - points[base]).cross(points[base + 1] - points[base]).normalized()
		for corner: Vector3 in corners:
			normals.append(normal)
		for k in range(1, corners.size() - 1):
			order.append_array(PackedInt32Array([base, base + k, base + k + 1]))

	## A shaft from one point to another. `low` and `high` are half its width at each end, from
	## flat side to flat side; a `high` of 0 makes a spire.
	func shaft(from: Vector3, to: Vector3, low: float, high: float, sides: int, paint: Color, mark := STAYS) -> void:
		var up := (to - from).normalized()
		var right := Vector3.RIGHT if absf(up.y) > 0.99 else up.cross(Vector3.UP).normalized()
		var ahead := right.cross(up)
		var turn := PI / sides
		for s in sides:
			var a := (right * cos(turn + TAU * (s + 1) / sides) + ahead * sin(turn + TAU * (s + 1) / sides)) / cos(turn)
			var b := (right * cos(turn + TAU * s / sides) + ahead * sin(turn + TAU * s / sides)) / cos(turn)
			if high > 0.0:
				face([from + a * low, to + a * high, to + b * high, from + b * low], paint, mark)
				face([to + a * high, to, to + b * high], paint, mark)
			else:
				face([from + a * low, to, from + b * low], paint, mark)

	func column(x: float, z: float, foot: float, top: float, low: float, high: float, sides: int, paint: Color, mark := STAYS) -> void:
		shaft(Vector3(x, foot, z), Vector3(x, top, z), low, high, sides, paint, mark)

	## An upright panel seen from both sides: its middle, and the ways to its right and top edge.
	func panel(middle: Vector3, right: Vector3, up: Vector3, paint: Color, mark := STAYS) -> void:
		var corners := [middle - right - up, middle - right + up, middle + right + up, middle + right - up]
		face(corners, paint, mark)
		corners.reverse()
		face(corners, paint, mark)

	## A box, standing square in the frame.
	func block(low: Vector3, high: Vector3, paint: Color, mark := STAYS) -> void:
		# Front, left, back, right.
		var ring := [Vector3(high.x, 0.0, high.z), Vector3(low.x, 0.0, high.z), Vector3(low.x, 0.0, low.z), Vector3(high.x, 0.0, low.z)]
		var tall := Vector3.UP
		for side in 4:
			var a: Vector3 = ring[(side + 1) % 4]
			var b: Vector3 = ring[side]
			face([a + tall * low.y, a + tall * high.y, b + tall * high.y, b + tall * low.y], paint, mark)
		face([Vector3(low.x, high.y, low.z), Vector3(high.x, high.y, low.z), high, Vector3(low.x, high.y, high.z)], paint, mark)
		face([Vector3(low.x, low.y, high.z), Vector3(high.x, low.y, high.z), Vector3(high.x, low.y, low.z), low], paint, mark)

	## A burning ball. Its normals point straight out, so the shader can swell it unbroken.
	func crown(middle: Vector3, radius: float, paint: Color) -> void:
		var base := points.size()
		for ring in 5:
			for s in 8:
				var out := Vector3(cos(TAU * s / 8.0) * sin(PI * ring / 4.0), cos(PI * ring / 4.0), sin(TAU * s / 8.0) * sin(PI * ring / 4.0))
				points.append(home * (middle + out * radius))
				normals.append(home.basis * out)
				colors.append(paint)
				marks.append(CROWN)
		for ring in 4:
			for s in 8:
				var a := base + ring * 8 + s
				var b := base + ring * 8 + (s + 1) % 8
				order.append_array(PackedInt32Array([a, b + 8, b, a, a + 8, b + 8]))


## The citadel's bulk against the mountain, in the frame of cozy_castle.gd: the gate at the
## middle, +z out of it, the halls and towers behind. It is an outline for the far view and
## stays up to the gate unless set_citadel_outline() takes it away.
func _raise_citadel(clay: Clay) -> void:
	clay.home = Transform3D(Basis(Vector3.UP, Layout.CITADEL_YAW),
		Vector3(Layout.CITADEL_AT.x, Layout.BIOMES[1].height, Layout.CITADEL_AT.y))
	clay.block(Vector3(-38.0, -6.0, -66.0), Vector3(38.0, 20.0, -12.0), MASONRY, OUTLINE)
	# x, z, half width, foot, top, spire, sides.
	for part: Array in [
		[0.0, -38.0, 17.0, 20.0, 34.0, 0.0, 4], [0.0, -42.0, 10.0, 34.0, 46.0, 15.5, 4],
		[-31.0, -16.0, 5.0, -6.0, 27.0, 11.0, 8], [31.0, -16.0, 5.0, -6.0, 25.0, 11.0, 8],
		[-31.0, -58.0, 5.0, -6.0, 36.0, 13.0, 8], [31.0, -58.0, 5.0, -6.0, 40.0, 14.0, 8],
		[-11.5, -11.0, 3.6, -6.0, 24.0, 9.0, 8], [11.5, -11.0, 3.6, -6.0, 24.0, 9.0, 8],
		[-15.0, -26.0, 3.4, 20.0, 42.0, 11.0, 8], [15.0, -26.0, 3.4, 20.0, 38.0, 11.0, 8],
	]:
		var x: float = part[0]
		var z: float = part[1]
		var wide: float = part[2]
		var top: float = part[4]
		clay.column(x, z, part[3], top, wide, wide, part[6], MASONRY, OUTLINE)
		if part[5] > 0.0:
			clay.column(x, z, top, top + part[5], wide * 1.18, 0.0, part[6], SPIRE, OUTLINE)
		_window(clay, x, z, wide, top - 5.0, OUTLINE_LIT)
	for x: float in [-26.0, -20.0, 20.0, 26.0]:
		_window(clay, x, -39.0, 27.0, 13.0, OUTLINE_LIT, false)


## Lit windows a hand before each side of a square or eight-sided tower, or its front alone.
func _window(clay: Clay, x: float, z: float, wide: float, y: float, mark := STAYS_LIT, all_round := true) -> void:
	for side in 4 if all_round else 1:
		var turn := Basis(Vector3.UP, PI * 0.5 * side)
		var middle := Vector3(x, y, z) + turn * Vector3(0.0, 0.0, wide + 0.12)
		var right := turn * Vector3(0.6, 0.0, 0.0)
		var up := Vector3(0.0, 1.2, 0.0)
		clay.face([middle - right - up, middle - right + up, middle + right + up, middle + right - up], WINDOW, mark)


## A beacon at its full height, each with a shape of its own and a burning crown.
func _raise_beacon(clay: Clay, beacon: Dictionary) -> void:
	var tall: float = beacon.top - beacon.ground
	var glow: Color = beacon.glow
	const FOOT := -4.0
	clay.home = Transform3D(Basis.IDENTITY, Vector3(beacon.at.x, beacon.ground, beacon.at.y))
	match beacon.id:
		"crown_watch":
			# A watchtower with four horns round its fire.
			clay.column(0.0, 0.0, FOOT, tall - 7.0, 4.8, 3.2, 8, MASONRY)
			clay.column(0.0, 0.0, tall - 7.0, tall - 5.0, 3.2, 4.4, 8, SPIRE)
			for k in 4:
				var way := Vector2.from_angle(PI * 0.25 + k * PI * 0.5) * 3.9
				clay.column(way.x, way.y, tall - 5.0, tall - 0.5, 0.7, 0.0, 4, SPIRE)
			clay.crown(Vector3(0.0, tall - 2.4, 0.0), 2.4, glow)
			_window(clay, 0.0, 0.0, 3.9, tall - 12.0)
		"observatory_dome":
			# A drum, a round dome and the telescope looking out of it.
			clay.column(0.0, 0.0, FOOT, tall - 14.0, 6.8, 6.4, 8, PLASTER)
			clay.column(0.0, 0.0, tall - 14.0, tall - 13.0, 7.4, 7.4, 8, SPIRE)
			var was := Vector2(6.6, tall - 13.0)
			for k in range(1, 6):
				var angle := PI * 0.5 * k / 5.0
				var now := Vector2(6.6 * cos(angle), tall - 13.0 + 9.0 * sin(angle))
				clay.column(0.0, 0.0, was.y, now.y, was.x, now.x if k < 5 else 0.0, 8, SPIRE)
				was = now
			clay.shaft(Vector3(0.0, tall - 10.0, 1.0), Vector3(0.0, tall - 1.5, 11.0), 1.1, 1.5, 8, WINDOW.darkened(0.35))
			clay.crown(Vector3(0.0, tall - 2.0, 0.0), 2.0, glow)
			_window(clay, 0.0, 0.0, 6.6, tall - 19.0)
		"sector_zero_monolith":
			# A disk of black glass as tall as a cathedral, hung over its plinth and turned to
			# the basin: the shutter above, the label below, written in light.
			clay.home.basis = Basis(Vector3.UP, -PI * 0.25)
			clay.column(0.0, 0.0, FOOT, 5.0, 7.8, 5.0, 8, OBSIDIAN)
			clay.block(Vector3(-20.0, 12.0, -2.4), Vector3(20.0, tall - 6.0, 2.4), OBSIDIAN)
			for side: float in [1.0, -1.0]:
				clay.panel(Vector3(2.0, tall - 19.0, 2.55 * side), Vector3(11.0, 0.0, 0.0), Vector3(0.0, 12.0, 0.0), STEEL)
				clay.panel(Vector3(7.0, tall - 19.0, 2.7 * side), Vector3(2.4, 0.0, 0.0), Vector3(0.0, 8.0, 0.0), OBSIDIAN)
				clay.panel(Vector3(0.0, 31.0, 2.55 * side), Vector3(15.0, 0.0, 0.0), Vector3(0.0, 15.0, 0.0), SPIRE)
				for k in 5:
					var long: float = [12.0, 9.0, 12.0, 6.0, 10.0][k]
					clay.panel(Vector3((long - 12.0) * side, 42.0 - k * 5.5, 2.7 * side), Vector3(long, 0.0, 0.0), Vector3(0.0, 0.7, 0.0), glow, STAYS_LIT)
			clay.crown(Vector3(0.0, tall - 4.0, 0.0), 4.0, glow)
		"lunar_arch":
			# Two legs and a half ring, wide enough for the road, with the moon for a keystone.
			var spring := tall - 20.5
			for x: float in [-14.0, 14.0]:
				clay.column(x, 0.0, FOOT, 2.0, 4.0, 3.4, 4, SLATE)
				clay.column(x, 0.0, 2.0, spring, 2.8, 2.6, 4, PLASTER)
			for k in 10:
				var a := Vector2.from_angle(PI * k / 10.0) * 14.0
				var b := Vector2.from_angle(PI * (k + 1) / 10.0) * 14.0
				# A little long at both ends, so that no gap opens on the outer side of the bend.
				var lap := (b - a).normalized() * 0.42
				clay.shaft(Vector3(a.x - lap.x, spring + a.y - lap.y, 0.0), Vector3(b.x + lap.x, spring + b.y + lap.y, 0.0), 2.6, 2.6, 4, PLASTER)
			clay.crown(Vector3(0.0, tall - 3.0, 0.0), 3.0, glow)
		"windmill_ridge":
			clay.column(0.0, 0.0, FOOT, 1.5, 5.0, 4.8, 8, SLATE)
			clay.column(0.0, 0.0, 1.5, tall - 8.0, 4.6, 3.0, 8, PLASTER)
			clay.column(0.0, 0.0, tall - 8.0, tall - 1.5, 3.8, 0.0, 8, TILE)
			var hub := Vector3(0.0, tall - 8.5, 4.6)
			clay.shaft(Vector3(0.0, hub.y, 2.0), hub, 0.6, 0.6, 4, TIMBER)
			for k in 4:
				var way := Vector3(cos(PI * (0.25 + 0.5 * k)), sin(PI * (0.25 + 0.5 * k)), 0.0)
				clay.shaft(hub, hub + way * 9.8, 0.3, 0.2, 4, TIMBER)
				clay.panel(hub + way * 6.2 + way.cross(Vector3.BACK) * 1.1, way.cross(Vector3.BACK) * 1.1, way * 3.6, SAIL)
			clay.crown(Vector3(0.0, tall - 1.6, 0.0), 1.6, glow)
			_window(clay, 0.0, 0.0, 4.0, 6.0)
		"harbor_light":
			var lamp := tall - 9.0
			for k in 4:
				clay.column(0.0, 0.0, FOOT if k == 0 else lamp * k / 4.0, lamp * (k + 1) / 4.0, 4.4 - 0.45 * k, 4.4 - 0.45 * (k + 1), 8,
					PLASTER if k % 2 == 0 else TILE)
			clay.column(0.0, 0.0, lamp, lamp + 1.0, 3.8, 3.8, 8, SPIRE)
			for k in 4:
				var way := Vector2.from_angle(PI * 0.25 + k * PI * 0.5) * 2.9
				clay.column(way.x, way.y, lamp + 1.0, lamp + 5.6, 0.25, 0.25, 4, SPIRE)
			clay.crown(Vector3(0.0, lamp + 3.3, 0.0), 2.3, glow)
			clay.column(0.0, 0.0, lamp + 5.6, tall, 3.7, 0.0, 8, TILE)
			_window(clay, 0.0, 0.0, 3.9, lamp * 0.4)
