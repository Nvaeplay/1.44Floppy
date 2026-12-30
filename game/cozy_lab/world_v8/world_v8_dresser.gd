class_name WorldV8Dresser
extends Node3D
## Dresses the chunks of the 1,600 m basin with what WorldV8PoiRecipes lists: the sixteen
## named places, roadside pockets, trees, undergrowth, rocks and flowers. It also stands a
## gateway at each of the six waystones and Oracle's Bastion on its mountainside.
##
## Add it at the origin. For every chunk the streamer raises, call
##     dress_chunk(chunk.x, chunk.y, chunk_node, height_fn, biome_fn, walkable_fn)
## with height_fn(x, z) -> float, biome_fn(x, z) -> biome id or a Dictionary with an `id`, and
## walkable_fn(x, z) -> bool. The dressing hangs below the chunk and is freed along with it.
## update_lights() once a tick lends eight lights to the nearest burning lamps.
##
## Each GLB is read once. Its parts are joined by material and given LODs, and every copy
## shares the result. Everything is drawn twice over: in full near the eye, and beyond that as
## one flat-coloured silhouette without a shadow. Both fade by themselves (visibility range).
##
## Godot measures a visibility range to the middle of what is drawn, so a batch keeps its
## detail about half a cell farther than the bare numbers of the recipes say.

const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")

const CITADEL_LAND := Vector2(150, -155)   ## the middle of Oracle's Bastion, inside the mountain
const CITADEL_YAW := -PI * 0.25            ## the gate looks south-west
const CITADEL_OUTSIDE: Array[String] = ["citadel_v3_exterior_facade", "citadel_v3_mountain_massif"]
const CITADEL_INSIDE: Array[String] = ["citadel_v3_cavern_vestibule", "citadel_v3_interior_shell"]

# How far things are drawn, in metres from the eye to the middle of the mesh or batch.
const FADE := 8.0                  ## half the width of each crossfade
const PROP_NEAR := 52.0            ## full props, with shadows
const PROP_FAR := 118.0            ## silhouettes of whatever is tall enough
const SMALL := 1.3                 ## props lower than this have no silhouette
const GLOW_FAR := 118.0            ## lamp glass outlasts the lamp
const CITADEL_NEAR := 280.0
const CITADEL_ROOMS := 120.0
const HORIZON := 2400.0
## Per scatter layer: end of the full mesh, casts a shadow, has a silhouette.
const LAYER_LOOKS := {
	"canopy": [71.0, true, true], "rocks": [64.0, true, true],
	"undergrowth": [58.0, false, false], "flowers": [44.0, false, false],
}
const CELL := 32.0                 ## side of one MultiMesh; it has one LOD for all its copies
const SILHOUETTE_FAR := 126.0      ## with its fade over before the edge of a 5 x 5 window
const SILHOUETTE_SHARE := 0.22

## Air kept between a road and what grows beside it. Crowns may lean over the road.
const ROAD_AIR := {"canopy": 1.4, "rocks": 1.0, "undergrowth": 0.5, "flowers": 0.4}
const ROAD_EDGE := 0.08            ## path weight that counts as road
const SLIDE := 24.0                ## how far a pocket may slide to good ground
const NUDGE := 6.0                 ## the same for a prop of a named place

const LIGHTS := 8
const LIGHT_HOLD := 3.0            ## head start of a lamp that already has a light
const LIGHT_FADE := 0.4

## These belong in the water: they float on it or stand over it.
const AFLOAT := {"cove_wizard_rowboat_v4": 0.0, "cove_floating_buoy_v4": 0.0, "fen_wooden_dock_v4": -0.35}
const WET_FEET: Array[String] = ["cove_sunken_ship_rib_v4", "flora_fen_reeds_lilies_v4", "cove_waterwheel_mill_v4"]
const FOLIAGE: Array[String] = ["Leaf", "Needle", "Heather", "Greenery"]

## The recipes leave the tavern and the wardrobe to an indoor scene. Until there is one, they
## stand under the open sky west of the hearth. Same rows as in the recipes.
const OPEN_AIR := {
	"sanctuary_plaza": [
		["tavern_stone_hearth_v4", 270, 20.5, 0], ["tavern_keg_bar_v4", 262, 17, 0], ["tavern_round_table_v4", 274, 15.4, 0],
		["tavern_rug_cushion_set_v4", 266, 12.4, 0], ["clutter_bard_instruments_v4", 280, 18, 0],
		["tavern_moon_clock_v4", 259, 20.4, 0], ["tower_outfit_wardrobe_v4", 312, 14, 0],
	],
}

const FAR_CODE := "
shader_type spatial;
render_mode cull_disabled;
// A whole model in one surface. The vertex colour is what each part looks like on average,
// and its alpha how brightly that part glows.
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float lit = 1.0;
void fragment() {
	vec3 paint = COLOR.rgb;
	vec3 board = vec3(0.0060, 0.0999, 0.0382) * (0.35 + 1.6 * dot(paint, vec3(0.33)));
	ALBEDO = mix(paint, board, reveal * 0.85);
	EMISSION = paint * COLOR.a * 2.2 * lit;
	ROUGHNESS = 1.0;
	SPECULAR = 0.05;
}
"


class Model:
	var whole: ArrayMesh           ## everything, for scatter and props
	var solid: ArrayMesh           ## a lamp without its glass, or null
	var glow: ArrayMesh            ## the glass and flame of a lamp, or null
	var far: ArrayMesh             ## the silhouette
	var box: AABB
	var triangles := 0
	var far_triangles := 0


class Lamp:
	var at: Vector3
	var energy: float
	var reach: float
	var color: Color
	var lit: bool
	var glow: MeshInstance3D
	var far: MeshInstance3D


## What one chunk owns, besides its nodes.
class Dressed:
	var root: Node3D
	var lamps: Array[Lamp] = []
	## (x, z, radius) of what stands in the way.
	var solids := PackedVector3Array()
	var forage: Array[Dictionary] = []
	var counts := {}


## water_fn(x, z) -> level of the water, below the ground where it is dry.
## road_fn(x, z) -> 1 on a road, 0 beside it.
var water_fn: Callable = Layout.water_height_at
var road_fn: Callable = Layout.path_weight_at
## Turn off before the first chunk if another scene brings the citadel (see citadel_transform()).
var with_citadel := true
## Leaves each batch's transforms on its node as "homes". A headless engine cannot read them
## back from a MultiMesh, so the tests ask for this.
var keep_homes := false
## Everything that takes part in the reveal: each has `reveal`, most have `clock`.
var reveal_materials: Array[ShaderMaterial] = []
var missing: Array[String] = []    ## assets that could not be read
var citadel: Node3D
var last_dress_ms := 0.0

var _models := {}                  ## asset key -> Model, or null when it could not be read
var _chunks := {}                  ## Vector2i -> Dressed
var _pockets := {}                 ## anchor -> where it slid to, INF when there is no room
var _far_paint: ShaderMaterial
var _dark_paint: ShaderMaterial
var _lights: Array[OmniLight3D] = []
var _lent: Array[Lamp] = []
var _light_timer := 0.0
var _reveal := 0.0
var _swaying: Array[ShaderMaterial] = []
var _shared := {}                  ## plain colours that several models have in common

static var _open_shader: Shader


func _init() -> void:
	name = "WorldV8Dresser"
	var shader := Shader.new()
	shader.code = FAR_CODE
	_far_paint = ShaderMaterial.new()
	_far_paint.shader = shader
	_dark_paint = _far_paint.duplicate()
	_dark_paint.set_shader_parameter("lit", 0.0)
	reveal_materials.append_array([_far_paint, _dark_paint])


# Chunks

## Dresses one chunk and answers the node that carries it all. Dressing a chunk again
## replaces what stood there.
func dress_chunk(cx: int, cz: int, chunk_node: Node3D, height_fn: Callable, biome_fn: Callable, walkable_fn: Callable) -> Node3D:
	var began := Time.get_ticks_usec()
	var chunk := Vector2i(cx, cz)
	_sweep()
	undress_chunk(cx, cz)
	if with_citadel and citadel == null:
		raise_citadel(height_fn)

	var dressed := Dressed.new()
	var root := Node3D.new()
	root.name = "Dressing"
	# In here everything is counted in world metres, wherever the chunk has its origin.
	root.transform = (chunk_node.global_transform if chunk_node.is_inside_tree() else chunk_node.transform).affine_inverse()
	dressed.root = root
	_chunks[chunk] = dressed

	var area := Recipes.chunk_area(chunk)
	var ground := Ground.new(self, height_fn, walkable_fn)
	_place_named(dressed, area, ground)
	_place_waystones(dressed, area, ground)
	var pockets := _place_pockets(dressed, area, ground, biome_fn)
	_scatter(dressed, chunk, ground, _biome_id(biome_fn, area.get_center()), pockets)
	chunk_node.add_child(root)
	last_dress_ms = (Time.get_ticks_usec() - began) / 1000.0
	return root


## Takes the dressing off a chunk that stays. One that is freed needs no call.
func undress_chunk(cx: int, cz: int) -> void:
	var chunk := Vector2i(cx, cz)
	if _chunks.has(chunk):
		var root: Variant = _chunks[chunk].root
		if is_instance_valid(root):
			(root as Node).free()
		_chunks.erase(chunk)


func dressed_chunks() -> Array[Vector2i]:
	_sweep()
	var found: Array[Vector2i] = []
	found.assign(_chunks.keys())
	return found


## How much stands in a chunk: canopy, rocks, undergrowth, flowers, pockets, props, waystones.
func get_counts(cx: int, cz: int) -> Dictionary:
	var chunk := Vector2i(cx, cz)
	return _chunks[chunk].counts if _chunks.has(chunk) else {}


## Plants one can pick, in the chunks that stand: {"asset", "pos", "yaw", "size"}. They are not
## drawn here, so that whoever makes them pickups draws each just once.
func get_forage_spots() -> Array[Dictionary]:
	_sweep()
	var found: Array[Dictionary] = []
	for dressed: Dressed in _chunks.values():
		found.append_array(dressed.forage)
	return found


## Does a trunk, a stone or a prop stand here? `radius` is that of whoever asks.
func is_blocked(x: float, z: float, radius := 0.3) -> bool:
	var middle := Layout.chunk_of(x, z)
	for j in range(-1, 2):
		for i in range(-1, 2):
			var dressed: Dressed = _chunks.get(middle + Vector2i(i, j))
			if dressed == null:
				continue
			for solid in dressed.solids:
				var reach := solid.z + radius
				if Vector2(solid.x - x, solid.y - z).length_squared() < reach * reach:
					return true
	return false


## Reads models ahead of time, for a loading screen. With no keys, all that the recipes stand
## outdoors. Answers how many are still to be read once `budget_ms` is used up.
func preload_models(budget_ms := INF, keys: Array[String] = []) -> int:
	var wanted := keys if not keys.is_empty() else outdoor_assets()
	var began := Time.get_ticks_usec()
	var left := 0
	for key in wanted:
		if _models.has(key):
			continue
		if (Time.get_ticks_usec() - began) / 1000.0 >= budget_ms:
			left += 1
		else:
			_model(key)
	return left


## Every asset dress_chunk() can ask for.
static func outdoor_assets() -> Array[String]:
	var found := {}
	for place in Recipes.POIS:
		for row: Array in _rows_of(place):
			found[row[0]] = true
	for kind: String in Recipes.POCKETS:
		for row: Array in Recipes.POCKETS[kind]:
			found[row[0]] = true
	for row in Recipes.WAYSTONE_PAD:
		found[row[0]] = true
	for biome: String in Recipes.SCATTER:
		for layer: String in LAYER_LOOKS:
			for key: String in Recipes.SCATTER[biome][layer][3]:
				found[key] = true
	for key in CITADEL_OUTSIDE + CITADEL_INSIDE:
		found[key] = true
	var out: Array[String] = []
	out.assign(found.keys())
	return out


func set_reveal(amount: float) -> void:
	_reveal = amount
	for paint in reveal_materials:
		paint.set_shader_parameter("reveal", amount)


func set_clock(seconds: float) -> void:
	# Unrevealed, only what sways in the wind can tell the time.
	for paint in reveal_materials if _reveal > 0.0 else _swaying:
		paint.set_shader_parameter("clock", seconds)


func get_stats() -> Dictionary:
	_sweep()
	var lamps := 0
	for dressed: Dressed in _chunks.values():
		lamps += dressed.lamps.size()
	return {"chunks": _chunks.size(), "models": _models.size(), "missing": missing.duplicate(), "lamps": lamps,
		"materials": reveal_materials.size(), "last_dress_ms": last_dress_ms}


## Forgets chunks the streamer has freed.
func _sweep() -> void:
	for chunk: Vector2i in _chunks.keys():
		var root: Variant = _chunks[chunk].root
		if not is_instance_valid(root) or (root as Node).is_queued_for_deletion():
			_chunks.erase(chunk)


static func _biome_id(biome_fn: Callable, at: Vector2) -> String:
	var land: Variant = biome_fn.call(at.x, at.y)
	var id := Recipes.biome_key(str(land.get("id", "")) if land is Dictionary else str(land))
	return id if Recipes.SCATTER.has(id) else Recipes.biome_near(at)


# The citadel

## Where the gate of the citadel stands. A walk-in version of it belongs in the same place:
## +Z looks out of the gate, y 0 is the ground floor.
static func citadel_transform(height_fn: Callable) -> Transform3D:
	var gate: Vector2 = Recipes.poi("citadel").center
	return Transform3D(Basis(Vector3.UP, CITADEL_YAW), Vector3(gate.x, height_fn.call(gate.x, gate.y), gate.y))


## Stands the citadel. It is 61 m tall and seen from most of the basin, so it belongs to no
## chunk and stays. dress_chunk() calls this by itself the first time.
func raise_citadel(height_fn: Callable) -> void:
	if citadel != null:
		return
	citadel = Node3D.new()
	citadel.name = "Citadel"
	citadel.transform = citadel_transform(height_fn)
	add_child(citadel)
	for key in CITADEL_OUTSIDE + CITADEL_INSIDE:
		var model := _model(key)
		if model == null:
			continue
		var outside := key in CITADEL_OUTSIDE
		_show(citadel, key, model.whole, 0.0, CITADEL_NEAR if outside else CITADEL_ROOMS, outside)
		if outside:
			_show(citadel, key + "_Far", model.far, CITADEL_NEAR, HORIZON, false)


# Named places, waystones and pockets

static func _rows_of(place: Dictionary) -> Array:
	return place.props + OPEN_AIR.get(place.id, [])


func _place_named(dressed: Dressed, area: Rect2, ground: Ground) -> void:
	for place in Recipes.POIS:
		if not area.grow(place.radius + NUDGE + 2.0).has_point(place.center):
			continue
		var rows := _rows_of(place)
		for prop in Recipes.lay_out(rows, place.center):
			# The chunk is chosen by where the recipe wants it, so that none is lost or doubled.
			# The streamer's horizon beacon already stands where the terrace wants its great windmill.
			if Recipes._holds(area, prop.at) and not (prop.asset.begins_with("landmark_") and Layout.in_beacon(prop.at.x, prop.at.y)):
				_stand(dressed, prop, ground.near(prop.at, prop.asset), ground, true)
				_count(dressed, "props")


## Gateways are the ways out, so they stand exactly where the layout has them.
func _place_waystones(dressed: Dressed, area: Rect2, ground: Ground) -> void:
	for stone in Layout.WAYSTONES:
		var middle: Vector2 = stone.at
		for prop in Recipes.lay_out(Recipes.WAYSTONE_PAD, middle):
			if Recipes._holds(area, prop.at):
				var node := _stand(dressed, prop, prop.at, ground, true)
				if node != null and String(prop.asset).begins_with("waystone_gateway"):
					node.set_meta("waystone", stone.id)
					_count(dressed, "waystones")


## Stands the pockets of this chunk and answers where all of those nearby went.
func _place_pockets(dressed: Dressed, area: Rect2, ground: Ground, biome_fn: Callable) -> PackedVector2Array:
	var nearby := PackedVector2Array()
	for anchor in Recipes.pocket_anchors(area.grow(SLIDE + Recipes.POCKET_CLEAR)):
		if not _pockets.has(anchor):
			_pockets[anchor] = ground.pocket_near(anchor) if Recipes.pocket_is_free(anchor) else Vector2.INF
		var at: Vector2 = _pockets[anchor]
		if not at.is_finite():
			continue
		nearby.append(at)
		if not Recipes._holds(area, at):
			continue
		var biome := _biome_id(biome_fn, at)
		var starts_lit := Recipes.starts_lit(biome)
		_count(dressed, "pockets")
		# Asked for by its anchor, a pocket looks the same wherever it slid to.
		for prop in Recipes.pocket_props(anchor, biome):
			prop.at += at - anchor
			# A road lantern this close is light enough.
			if prop.asset == "camp_lantern_v2" and Layout.has_lantern_near(prop.at.x, prop.at.y):
				continue
			if prop.at == at or ground.is_good(prop.at, prop.foot * 0.5):
				_stand(dressed, prop, prop.at, ground, starts_lit)
	return nearby


## One prop on the ground, near and far.
func _stand(dressed: Dressed, prop: Dictionary, at: Vector2, ground: Ground, starts_lit: bool) -> Node3D:
	var model := _model(prop.asset)
	if model == null:
		return null
	var holder := Node3D.new()
	holder.name = prop.asset
	# Of two with one name, Godot renames the second.
	holder.set_meta("asset", prop.asset)
	holder.transform = Transform3D(Basis(Vector3.UP, prop.yaw), Vector3(at.x, ground.rest(at, prop.asset, prop.foot), at.y))
	dressed.root.add_child(holder)
	if not prop.asset.begins_with("vfx_") and not AFLOAT.has(prop.asset):
		# A tree is only in the way with its trunk.
		var is_tree: bool = prop.asset.begins_with("tree_") or prop.asset.begins_with("mtn_twisted")
		if is_tree or prop.asset not in ["tavern_rug_cushion_set_v4", "waystone_gateway_v2", "ruin_arch_v2",
				"kit_sanctuary_arch_gate_v4", "kit_ivy_lantern_trellis_v4", "crypt_bell_archway_v4", "cavern_crystal_arch_v4"]:
			dressed.solids.append(Vector3(at.x, at.y, 0.6 if is_tree else prop.foot * 0.8))

	var far: MeshInstance3D = null
	if model.box.size.y >= SMALL:
		far = _show(holder, "Far", model.far, PROP_NEAR, PROP_FAR, false)
	if model.glow == null:
		_show(holder, "Near", model.whole, 0.0, PROP_NEAR, true)
		return holder
	if model.solid != null:
		_show(holder, "Near", model.solid, 0.0, PROP_NEAR, true)
	var glow := _show(holder, "Glow", model.glow, 0.0, GLOW_FAR, false)

	var rule: Array = Recipes.LAMPS[prop.asset]
	var lamp := Lamp.new()
	lamp.at = holder.position + Vector3.UP * float(rule[0])
	lamp.energy = rule[1]
	lamp.reach = rule[2]
	lamp.color = rule[3]
	lamp.glow = glow
	lamp.far = far
	_light(lamp, starts_lit)
	dressed.lamps.append(lamp)
	return holder


static func _count(dressed: Dressed, what: String, more := 1) -> void:
	dressed.counts[what] = dressed.counts.get(what, 0) + more


# Scatter

func _scatter(dressed: Dressed, chunk: Vector2i, ground: Ground, biome: String, pockets: PackedVector2Array) -> void:
	var layers := Recipes.scatter_chunk(biome, chunk)
	var corner := Recipes.chunk_area(chunk).position
	var stones := PackedVector2Array()
	for stone in Layout.WAYSTONES:
		stones.append(stone.at)
	for layer: String in layers:
		for key: String in layers[layer]:
			var cells := {}
			for spot: Vector4 in layers[layer][key]:
				var at := Vector2(spot.x, spot.y)
				var half: float = Recipes.foot(key) * spot.w
				if not ground.is_good(at, minf(half, ROAD_AIR.get(layer, 0.5)), key in WET_FEET):
					continue
				if _crowds(at, pockets, Recipes.POCKET_CLEAR) or _crowds(at, stones, Layout.WAYSTONE_RADIUS):
					continue
				var home := Vector3(at.x, ground.rest(at, key, minf(half, 0.8)), at.y)
				if layer == "forage":
					dressed.forage.append({"asset": key, "pos": home, "yaw": spot.z, "size": spot.w})
					continue
				if layer == "canopy" or layer == "rocks":
					dressed.solids.append(Vector3(at.x, at.y, 0.5 if layer == "canopy" else half * 0.8))
				var cell := Vector2i(((at - corner) / CELL).floor())
				if not cells.has(cell):
					cells[cell] = []
				cells[cell].append(Transform3D(Basis(Vector3.UP, spot.z).scaled(Vector3.ONE * spot.w), home))
			for cell: Vector2i in cells:
				_plant(dressed, layer, key, corner + (Vector2(cell) + Vector2(0.5, 0.5)) * CELL, cells[cell])


static func _crowds(at: Vector2, places: PackedVector2Array, air: float) -> bool:
	for place in places:
		if at.distance_squared_to(place) < air * air:
			return true
	return false


func _plant(dressed: Dressed, layer: String, key: String, middle: Vector2, homes: Array) -> void:
	var model := _model(key)
	if model == null:
		return
	_count(dressed, layer, homes.size())
	var look: Array = LAYER_LOOKS[layer]
	var origin := Vector3(middle.x, homes[0].origin.y, middle.y)
	var near := _show_many(dressed.root, "%s_%s" % [layer, key], _batch(model.whole, homes, origin), origin, 0.0, look[0], look[1])
	if keep_homes:
		near.set_meta("homes", homes)
	if look[2]:
		_show_many(dressed.root, "%s_%s_Far" % [layer, key], _batch(model.far, homes, origin), origin, look[0], SILHOUETTE_FAR, false)


static func _batch(mesh: Mesh, homes: Array, origin: Vector3) -> MultiMesh:
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.mesh = mesh
	many.instance_count = homes.size()
	for i in homes.size():
		many.set_instance_transform(i, homes[i].translated(-origin))
	return many


func _show(parent: Node3D, title: String, mesh: Mesh, from: float, to: float, casts: bool) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	_limit(node, from, to, casts)
	parent.add_child(node)
	return node


func _show_many(parent: Node3D, title: String, many: MultiMesh, at: Vector3, from: float, to: float, casts: bool) -> MultiMeshInstance3D:
	var node := MultiMeshInstance3D.new()
	node.name = title
	node.multimesh = many
	node.position = at
	_limit(node, from, to, casts)
	parent.add_child(node, true)
	return node


## Draws `node` only between two distances, fading at both.
static func _limit(node: GeometryInstance3D, from: float, to: float, casts: bool) -> void:
	node.visibility_range_begin = from
	node.visibility_range_begin_margin = FADE if from > 0.0 else 0.0
	node.visibility_range_end = to
	node.visibility_range_end_margin = FADE
	node.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if casts else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


# Lamps

## Lends the lights to the nearest burning lamps. A light fades before it moves.
func update_lights(delta: float, player_pos: Vector3) -> void:
	if _lights.is_empty():
		for i in LIGHTS:
			var light := OmniLight3D.new()
			light.name = "Lamp%d" % i
			light.light_energy = 0.0
			light.visible = false
			add_child(light)
			_lights.append(light)
			_lent.append(null)
	_light_timer -= delta
	if _light_timer <= 0.0:
		_light_timer = 0.5
		_choose_lamps(player_pos)
	for i in LIGHTS:
		var light := _lights[i]
		var lamp := _lent[i]
		var here: bool = lamp != null and light.has_meta("lamp") and light.get_meta("lamp") == lamp
		if not here and light.light_energy <= 0.0:
			light.visible = lamp != null
			if lamp == null:
				continue
			light.set_meta("lamp", lamp)
			light.position = lamp.at
			light.light_color = lamp.color
			light.omni_range = lamp.reach
			here = true
		var goal: float = lamp.energy if here else 0.0
		light.light_energy = move_toward(light.light_energy, goal, delta * 3.0 / LIGHT_FADE)


func _choose_lamps(player_pos: Vector3) -> void:
	_sweep()
	var ranked: Array[Array] = []
	for dressed: Dressed in _chunks.values():
		for lamp in dressed.lamps:
			if lamp.lit:
				var away := lamp.at.distance_to(player_pos) - (LIGHT_HOLD if lamp in _lent else 0.0)
				if away < 80.0:
					ranked.append([away, lamp])
	ranked.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var chosen: Array[Lamp] = []
	for pair in ranked.slice(0, LIGHTS):
		chosen.append(pair[1])
	for i in LIGHTS:
		if _lent[i] != null and _lent[i] not in chosen:
			_lent[i] = null
	for lamp in chosen:
		if lamp not in _lent:
			_lent[_lent.find(null)] = lamp


## Lights every cold lamp within `radius` of `center`. In Farnight roadside lamps start cold.
## They are cold again when their chunk comes back; keep the places to light them anew.
func ignite_lamps(center: Vector3, radius: float) -> Array[Vector3]:
	var woken: Array[Vector3] = []
	_sweep()
	for dressed: Dressed in _chunks.values():
		for lamp in dressed.lamps:
			if not lamp.lit and lamp.at.distance_to(center) <= radius:
				_light(lamp, true)
				woken.append(lamp.at)
	_light_timer = 0.0
	return woken


## Lamps of the chunks that stand: {"pos", "lit", "color"}.
func get_lamps() -> Array[Dictionary]:
	_sweep()
	var found: Array[Dictionary] = []
	for dressed: Dressed in _chunks.values():
		for lamp in dressed.lamps:
			found.append({"pos": lamp.at, "lit": lamp.lit, "color": lamp.color})
	return found


func _light(lamp: Lamp, on: bool) -> void:
	lamp.lit = on
	lamp.glow.visible = on
	if lamp.far != null:
		lamp.far.material_override = null if on else _dark_paint


# Ground

## The questions of one chunk about the land below it.
class Ground:
	var _dresser: WorldV8Dresser
	var _height: Callable
	var _walkable: Callable

	func _init(dresser: WorldV8Dresser, height_fn: Callable, walkable_fn: Callable) -> void:
		_dresser = dresser
		_height = height_fn
		_walkable = walkable_fn

	func is_wet(at: Vector2) -> bool:
		return _dresser.water_fn.call(at.x, at.y) > _height.call(at.x, at.y)

	## Dry, gentle and no road within `air`. With `wades`, water up to the knee will do.
	func is_good(at: Vector2, air: float, wades := false) -> bool:
		if not _walkable.call(at.x, at.y) or (not wades and is_wet(at)):
			return false
		if _dresser.road_fn.call(at.x, at.y) > ROAD_EDGE:
			return false
		if air < 0.3:
			return true
		for way: Vector2 in [Vector2(air, 0), Vector2(-air, 0), Vector2(0, air), Vector2(0, -air)]:
			var there := at + way
			if _dresser.road_fn.call(there.x, there.y) > ROAD_EDGE or not wades and is_wet(there):
				return false
		return true

	## Where a prop of a named place can stand: where the recipe has it, or close by. The
	## places have streets and squares of their own, so roads do not matter here.
	func near(at: Vector2, asset: String) -> Vector2:
		if AFLOAT.has(asset) or asset in WET_FEET or not is_wet(at):
			return at
		var found := _spiral(at, NUDGE, 1.5, func(spot: Vector2) -> bool:
			return _walkable.call(spot.x, spot.y) and not is_wet(spot))
		return found if found.is_finite() else at

	func pocket_near(anchor: Vector2) -> Vector2:
		return _spiral(anchor, SLIDE, 3.0, func(spot: Vector2) -> bool:
			return is_good(spot, 1.6) and Recipes.pocket_is_free(spot))

	func _spiral(from: Vector2, reach: float, step: float, suits: Callable) -> Vector2:
		if suits.call(from):
			return from
		var out := step
		while out <= reach:
			var turns := maxi(8, roundi(TAU * out / 4.0))
			for k in turns:
				var spot := from + Vector2.from_angle(TAU * k / turns) * out
				if suits.call(spot):
					return spot
			out += step
		return Vector2.INF

	## The height something stands at. On a slope it sinks in a little, so no edge hangs free.
	func rest(at: Vector2, asset: String, foot: float) -> float:
		var y: float = _height.call(at.x, at.y)
		if AFLOAT.has(asset):
			return maxf(y, _dresser.water_fn.call(at.x, at.y) + float(AFLOAT[asset]))
		var reach := foot * 0.7
		var low := y
		for way: Vector2 in [Vector2(reach, 0), Vector2(-reach, 0), Vector2(0, reach), Vector2(0, -reach)]:
			low = minf(low, _height.call(at.x + way.x, at.y + way.y))
		return maxf(low, y - 0.5)


# Models

func _model(key: String) -> Model:
	if _models.has(key):
		return _models[key]
	var model: Model = null
	var root := Glb.load_scene(Recipes.asset_path(key)) if Recipes.on_disk(key) else null
	if root == null:
		missing.append(key)
		push_warning("WorldV8Dresser has no model for %s" % key)
	else:
		model = _join(root, key)
		root.free()
	_models[key] = model
	return model


## Joins the parts of a model by material and works out its silhouette.
func _join(root: Node3D, key: String) -> Model:
	var averages := {}
	var pieces: Array[Array] = []
	for node in meshes_in(root):
		var home := Transform3D.IDENTITY
		var above: Node = node
		while above != root and above is Node3D:
			home = (above as Node3D).transform * home
			above = above.get_parent()
		for i in node.mesh.get_surface_count():
			var worn := node.mesh.surface_get_material(i) as BaseMaterial3D
			if not averages.has(worn):
				averages[worn] = _average(worn)
			pieces.append([node, i, home, averages[worn], node.name.contains("Glow") or averages[worn].a > 0.0])
	var known := reveal_materials.size()
	dress(root, reveal_materials, _shared)
	for paint: ShaderMaterial in reveal_materials.slice(known):
		paint.set_shader_parameter("reveal", _reveal)
		if float(paint.get_shader_parameter("sway_amp")) > 0.0:
			_swaying.append(paint)

	var model := Model.new()
	model.whole = _merge(pieces)
	model.box = model.whole.get_aabb()
	model.triangles = count_triangles(model.whole)
	model.far = _flatten(pieces)
	model.far.surface_set_material(0, _far_paint)
	model.far_triangles = count_triangles(model.far)
	if Recipes.LAMPS.has(key):
		var glows := pieces.filter(func(piece: Array) -> bool: return piece[4])
		var rest := pieces.filter(func(piece: Array) -> bool: return not piece[4])
		# Without glass of its own the whole lamp counts as the glass.
		model.glow = _merge(glows if not glows.is_empty() else pieces)
		model.solid = _merge(rest) if not glows.is_empty() and not rest.is_empty() else null
	return model


static func meshes_in(root: Node3D) -> Array[MeshInstance3D]:
	var found: Array[MeshInstance3D] = []
	if root is MeshInstance3D:
		found.append(root)
	found.append_array(root.find_children("*", "MeshInstance3D", true, false))
	return found


static func count_triangles(mesh: ArrayMesh) -> int:
	var count := 0
	for i in mesh.get_surface_count():
		var corners := mesh.surface_get_array_index_len(i)
		count += (corners if corners > 0 else mesh.surface_get_array_len(i)) / 3
	return count


## Paints a model in the diorama's shader, as the sanctuary hub does. Glass and what glows keep
## their own materials, which would go dull in it. Leaves and cloth stay visible from behind.
## New shader materials join `reveal_out`. Models dressed with the same `shared` share paints
## that are nothing but a colour.
static func dress(root: Node3D, reveal_out: Array[ShaderMaterial], shared := {}) -> void:
	var worn_by: Array[Array] = []
	for node in meshes_in(root):
		for i in node.mesh.get_surface_count():
			worn_by.append([node.mesh, i, node.mesh.surface_get_material(i) as BaseMaterial3D])
	var painted: Array[ShaderMaterial] = []
	Glb.apply_diorama_materials(root, painted)
	if _open_shader == null:
		_open_shader = Shader.new()
		_open_shader.code = Pal.load_shader(Pal.SURFACE_SHADER).code.replace("render_mode cull_back;", "render_mode cull_disabled;")
	for entry in worn_by:
		var mesh: Mesh = entry[0]
		var worn: BaseMaterial3D = entry[2]
		if worn == null:
			continue
		if worn.emission_enabled or worn.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			mesh.surface_set_material(entry[1], worn)
			continue
		var paint := mesh.surface_get_material(entry[1]) as ShaderMaterial
		if paint == null:
			continue
		if paint.shader.resource_path != Pal.SURFACE_SHADER and paint.shader != _open_shader:
			if not reveal_out.has(paint):
				reveal_out.append(paint)
			continue
		var sways := FOLIAGE.any(func(word: String) -> bool: return worn.resource_name.contains(word))
		if worn.cull_mode == BaseMaterial3D.CULL_DISABLED:
			paint.shader = _open_shader
		if sways:
			paint.set_shader_parameter("sway_amp", 0.05)
		if worn.albedo_texture == null:
			var look := "%s %s %s" % [worn.albedo_color.to_html(), worn.cull_mode, sways]
			if worn.resource_name.begins_with("Mat_"):
				look += worn.resource_name
			paint = shared.get_or_add(look, paint)
			mesh.surface_set_material(entry[1], paint)
		if not reveal_out.has(paint):
			reveal_out.append(paint)


## One mesh with a surface per material, and LODs that the engine picks by itself.
static func _merge(pieces: Array) -> ArrayMesh:
	var tools := {}
	for piece: Array in pieces:
		var mesh: Mesh = piece[0].mesh
		var paint := mesh.surface_get_material(piece[1])
		if not tools.has(paint):
			tools[paint] = SurfaceTool.new()
		tools[paint].append_from(mesh, piece[1], piece[2])
	var joined := ArrayMesh.new()
	for paint: Material in tools:
		tools[paint].set_material(paint)
		tools[paint].commit(joined)
	return with_lods(joined)


static func with_lods(mesh: Mesh) -> ArrayMesh:
	var importer := ImporterMesh.from_mesh(mesh)
	importer.generate_lods(60.0, 25.0, [])
	return importer.get_mesh()


## The whole model as one thinned-out surface in average colours.
static func _flatten(pieces: Array) -> ArrayMesh:
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var order := PackedInt32Array()
	for piece: Array in pieces:
		var arrays: Array = (piece[0].mesh as Mesh).surface_get_arrays(piece[1])
		var home: Transform3D = piece[2]
		var first := points.size()
		var more: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		points.append_array(home * more)
		normals.append_array(Transform3D(home.basis.orthonormalized(), Vector3.ZERO) * (arrays[Mesh.ARRAY_NORMAL] as PackedVector3Array))
		var paint := PackedColorArray()
		paint.resize(more.size())
		paint.fill(piece[3])
		colors.append_array(paint)
		if arrays[Mesh.ARRAY_INDEX] == null:
			for k in more.size():
				order.append(first + k)
		else:
			for k: int in arrays[Mesh.ARRAY_INDEX]:
				order.append(first + k)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = order
	var importer := ImporterMesh.new()
	importer.add_surface(Mesh.PRIMITIVE_TRIANGLES, arrays)
	importer.generate_lods(60.0, 25.0, [])
	# The step closest to the wanted share becomes the mesh itself.
	var goal := order.size() * SILHOUETTE_SHARE
	for k in importer.get_surface_lod_count(0):
		var fewer := importer.get_surface_lod_indices(0, k)
		if fewer.size() >= 12 and absf(fewer.size() - goal) < absf(arrays[Mesh.ARRAY_INDEX].size() - goal):
			arrays[Mesh.ARRAY_INDEX] = fewer
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


## What a material looks like from afar, in linear light. Alpha says how much it glows.
static func _average(paint: BaseMaterial3D) -> Color:
	if paint == null:
		return Color(0.2, 0.2, 0.25, 0.0)
	var color := paint.albedo_color
	var image: Image = paint.albedo_texture.get_image() if paint.albedo_texture != null else null
	if image != null and not image.is_empty():
		if image.is_compressed():
			image = image.duplicate()
			image.decompress()
		var sum := Vector3.ZERO
		for j in 12:
			for i in 12:
				var dot := image.get_pixel(int((i + 0.5) * image.get_width() / 12.0), int((j + 0.5) * image.get_height() / 12.0))
				sum += Vector3(dot.r, dot.g, dot.b)
		sum /= 144.0
		color *= Color(sum.x, sum.y, sum.z)
	color = color.srgb_to_linear()
	color.a = 1.0 if paint.emission_enabled else 0.0
	return color
