extends SceneTree
## Checks what stands in the province: everything placed, nothing in the way, lights and
## the reveal working.
##   godot --headless --path game --script res://province/tests/verify_world.gd

const Data := preload("res://province/scripts/province_data.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Water := preload("res://province/scripts/province_water.gd")
const World := preload("res://province/scripts/province_world.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Skeletons := preload("res://province/scripts/province_skeletons.gd")
const CACHE_POSTS := [
	[Vector2(-164.5, -165.5), Vector2(-163.6, -165.0)], [Vector2(-184, -154), Vector2(-183.1, -153.5)],
	[Vector2(-224, -214), Vector2(-223.1, -213.6)], [Vector2(-122, -191), Vector2(-121.1, -191.4)],
	[Vector2(-153, 173), Vector2(-152.1, 173.4)], [Vector2(-104, 18), Vector2(-103.1, 18.3)],
]

const MODELS: Array[String] = ["citadel_wall", "citadel_tower", "citadel_gatehouse", "citadel_keep", "bridge_span",
	"collegium_hall", "aqueduct_bay", "aqueduct_cistern", "stilt_hut", "boardwalk_span", "monolith_wreck", "astral_spire",
	"tree_jungle_hero", "tree_jungle_med", "tree_bog_cypress", "cliff_boulder", "crystal_node", "camp_lantern", "camp_brazier",
	"fern_clump", "bog_reeds", "shroom_cluster", "gnarled_root", "outpost_shack", "ruin_wall", "timber_fence",
	"roadside_shrine", "loot_chest"]

## Batched instances asked for, lowest and highest.
const WANTED := {
	"trees": [180, 260],
	"tree_bog_cypress": [70, 100],
	"cliff_boulder": [140, 200],
	"crystal_node": [55, 80],
	"camp_lantern": [60, 90],
	"camp_brazier": [30, 45],
	"fern_clump": [220, 320],
	"bog_reeds": [130, 200],
	"shroom_cluster": [95, 150],
	"gnarled_root": [60, 95],
}

## Dressing each place was promised: place, kind, lowest and highest.
const DRESSING := [
	["crystal_quarry", "crystal_node", 8, 10],
	["amethyst_pools", "crystal_node", 6, 9],
	["sanctuary_overlook", "camp_lantern", 4, 6],
	["sanctuary_overlook", "camp_brazier", 2, 2],
	["astral_spire", "camp_brazier", 2, 2],
	["leyline_forge", "camp_brazier", 4, 4],
	["blightmire", "tree_bog_cypress", 20, 60],
	["gnarled_jungle", "tree_jungle_hero", 12, 40],
	["gnarled_jungle", "tree_jungle_med", 20, 60],
	["gnarled_jungle", "fern_clump", 25, 160],
	["gnarled_jungle", "shroom_cluster", 10, 80],
	["gnarled_jungle", "gnarled_root", 10, 60],
	["fallen_monolith", "shroom_cluster", 4, 50],
	["fallen_monolith", "gnarled_root", 2, 30],
	["blightmire", "bog_reeds", 35, 160],
	["stilt_coven", "bog_reeds", 25, 160],
]

## Half the opening of a gatehouse, less a hand's breadth.
const GATE_HALF := 2.4
## As steep as the player can climb.
const STEEPEST := 42.0

var watch := Watch.new()
var failed := 0
var terrain: Terrain
var water: Water
var world: World


## Collects every error and warning the engine reports.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(120.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	_models()
	terrain = Terrain.new()
	water = Water.new()
	world = World.new()
	root.add_child(terrain)
	root.add_child(water)
	root.add_child(world)
	terrain.build()
	water.build()
	world.build(terrain)
	await process_frame

	_places()
	_batches()
	_west_bank()
	_openings()
	_walls()
	_boardwalks()
	_walk()
	await _bodies()
	_bolts()
	_lights()
	_reveal()
	world.set_west_density_mode("clean")
	_streaming()
	world.set_west_density_mode("lush")
	_streaming()
	_same_again()

	title("stats")
	var stats := world.get_stats()
	for key: String in stats:
		note("%s: %s" % [key, stats[key]])

	title("engine")
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 12):
		note(line)

	print("\nALL OK" if failed == 0 else "\n%d FAILED" % failed)
	world.free()
	water.free()
	terrain.free()
	OS.remove_logger(watch)
	quit(1 if failed > 0 else 0)


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


## Prints up to four of the things that went wrong.
func check_none(bad: Array[String], what: String) -> void:
	check(bad.is_empty(), "%s (%d wrong)" % [what, bad.size()])
	for line in bad.slice(0, 4):
		note(line)


func _models() -> void:
	title("models")
	var loaded := 0
	for title_of in MODELS:
		var model := Mats.load_glb_with_materials("%s%s.glb" % [World.MODEL_DIR, title_of], [] as Array[ShaderMaterial])
		if model != null and not model.find_children("*", "MeshInstance3D", true, false).is_empty():
			loaded += 1
			model.free()
	check(loaded == 28, "%d of 28 province models load" % loaded)
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var opened := document.append_from_file(ProjectSettings.globalize_path(World.GATEWAY), state) == OK
	check(opened, "waystone_gateway.glb loads")
	check(watch.lines.is_empty(), "no errors while loading (%d seen)" % watch.lines.size())


func _places() -> void:
	title("places")
	var stats := world.get_stats()
	check(stats.pois == 20, "%d of 20 places populated" % stats.pois)
	for p in Data.POIS:
		note("%-20s %2d landmarks, %3d pieces" % [p.id, world.landmarks.get(p.id, []).size(), world._pieces.get(p.id, 0)])

	var bad: Array[String] = []
	for k in Data.BRIDGES.size():
		var data := Data.BRIDGES[k]
		if world.bridges.size() <= k or world.bridges[k].position != data.center \
				or absf(angle_difference(world.bridges[k].rotation.y, deg_to_rad(data.yaw_deg))) > 1e-4:
			bad.append(data.id)
	check_none(bad, "%d bridges at their exact places and yaws" % world.bridges.size())
	bad = []
	for k in Data.WAYSTONES.size():
		var data := Data.WAYSTONES[k]
		if world.waystones.size() <= k or world.waystones[k].position != data.pos \
				or absf(angle_difference(world.waystones[k].rotation.y, data.yaw)) > 1e-4:
			bad.append(data.id)
	check_none(bad, "%d gateways at their exact places and yaws" % world.waystones.size())

	bad = []
	for sheet in world.cistern_waters:
		var id: String = Data.get_poi_at(sheet.position.x, sheet.position.z).get("id", "")
		var pad: float = Data.get_poi(id).pad_y if id != "" else NAN
		if not absf(sheet.position.y - pad - 0.85) < 0.05 or not world.reveal_materials.has(sheet.material_override):
			bad.append("%s in %s" % [sheet.position, id])
	check(world.cistern_waters.size() == 4, "%d cistern water discs (2 Cisterns, 2 Vault)" % world.cistern_waters.size())
	check_none(bad, "cistern water 0.85 above the pad, with an animated material")

	bad = []
	for id: String in world.landmarks:
		for node: Node3D in world.landmarks[id]:
			var kind := String(node.name)
			var ground := Terrain.sample_height(node.position.x, node.position.z)
			var over := node.position.y - ground
			# Huts sink to their porch or stand on stilts, and boardwalks hang over the bog.
			if absf(over) > 0.6 and not kind.contains("stilt_hut") and not kind.contains("boardwalk") and not kind.contains("bridge"):
				bad.append("%s is %.2f off the ground" % [kind, over])
	check_none(bad, "landmarks sit on the ground")


func _batches() -> void:
	title("batches")
	var held := {}
	var empty := 0
	var loud := 0
	for node in world.get_children():
		if not node is MultiMeshInstance3D:
			continue
		var many: MultiMesh = node.multimesh
		if many.mesh == null or many.instance_count == 0:
			empty += 1
			continue
		var kind := ""
		for candidate in World.BATCHED:
			if String(node.name).begins_with(candidate + "_"):
				kind = candidate
		held[kind] = held.get(kind, 0) + many.instance_count
		var part := String(node.name)
		if (part.contains("Glow") or part.contains("Shards")) and node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
			loud += 1
	check(empty == 0, "no empty batch")
	check(loud == 0, "glow and crystal batches cast no shadow")
	var bad: Array[String] = []
	for kind in World.BATCHED:
		var stands: int = world.placements[kind].size()
		var parts := 1 if kind in ["piling", "cliff_boulder", "fern_clump", "bog_reeds", "gnarled_root"] else 2
		if held.get(kind, 0) != stands * parts:
			bad.append("%s holds %d for %d places" % [kind, held.get(kind, 0), stands])
	check_none(bad, "every placement is in its batches")

	var counts: Dictionary = world.get_stats().instances
	counts["trees"] = counts.tree_jungle_hero + counts.tree_jungle_med
	for kind: String in WANTED:
		check(counts[kind] >= WANTED[kind][0] and counts[kind] <= WANTED[kind][1],
				"%d %s (asked for %d to %d)" % [counts[kind], kind, WANTED[kind][0], WANTED[kind][1]])
	check(world.get_stats().instance_total >= 450, "%d instances in all" % world.get_stats().instance_total)

	var short: Array[String] = []
	for row: Array in DRESSING:
		var p := Data.get_poi(row[0])
		var near: Array = world.placements[row[1]].filter(func(xf: Transform3D) -> bool:
			return Vector2(xf.origin.x, xf.origin.z).distance_to(p.center) < p.flat_r + 4.0)
		if near.size() < row[2] or near.size() > row[3]:
			short.append("%s has %d %s" % [row[0], near.size(), row[1]])
	check_none(short, "places have the dressing they were promised")

	var wet: Array[String] = []
	var on_road: Array[String] = []
	var on_deck: Array[String] = []
	var at_warp: Array[String] = []
	var in_gate: Array[String] = []
	var floating: Array[String] = []
	for kind in World.BATCHED:
		if kind == "piling":
			continue
		for xf: Transform3D in world.placements[kind]:
			var at := Vector2(xf.origin.x, xf.origin.z)
			var what := "%s at (%.1f, %.1f)" % [kind, at.x, at.y]
			if Terrain.is_in_deep_water(at.x, at.y):
				wet.append(what)
			if Terrain.sample_biome_weights(at.x, at.y).r > 0.99 and maxf(absf(at.x), absf(at.y)) > 38.0 and _road_distance(at) < 3.0:
				on_road.append(what)
			for bridge in Data.BRIDGES:
				var local := Data.on_bridge(bridge, at.x, at.y).abs()
				if local.x < bridge.span * 0.5 and local.y < bridge.width * 0.5 + 0.5:
					on_deck.append(what)
			for warp in Data.WARPS:
				if at.distance_to(Vector2(warp.pos.x, warp.pos.z)) < 3.0:
					at_warp.append("%s near %s" % [what, warp.id])
			for gate in _gates():
				if absf((at - gate).x) < GATE_HALF + 0.6 and absf((at - gate).y) < GATE_HALF + 0.6:
					in_gate.append(what)
			if xf.origin.y > Terrain.sample_height(at.x, at.y) + 0.05 and xf.origin.y < Terrain.sample_height(at.x, at.y) + 5.0:
				floating.append(what)
	check_none(wet, "nothing in deep water")
	check_none(on_road, "nothing on the roads outside the Citadel")
	check_none(on_deck, "nothing on the bridge decks")
	check_none(at_warp, "nothing within 3 m of a warp")
	check_none(in_gate, "nothing in the gate arches")
	check_none(floating, "nothing floats")


func _west_bank() -> void:
	title("west bank")
	var bad: Array[String] = []
	var kit := {"outpost_shack": 7, "ruin_wall": 18, "timber_fence": 23, "roadside_shrine": 9, "loot_chest": 6}
	var chests: Array[Vector2] = []
	for id: String in world.landmarks:
		for node: Node3D in world.landmarks[id]:
			for kind: String in kit:
				if not String(node.name).contains(kind):
					continue
				kit[kind] -= 1
				var p := node.position
				if kind == "loot_chest":
					chests.append(Vector2(p.x, p.z))
				if p.x >= 0 or not world.is_blocked(p.x, p.z) or not world.is_solid_bolt_obstacle(p + Vector3.UP * 0.6):
					bad.append(node.name)
				if kind in ["outpost_shack", "roadside_shrine"]:
					var bulb: Vector3 = node.transform * World.LAMPS[kind][0][0]
					if not world.lamps.any(func(lamp: World.Lamp) -> bool: return lamp.is_flame and lamp.pos.is_equal_approx(bulb)):
						bad.append("unlit " + String(node.name))
	check(kit.values().count(0) == kit.size(), "all west bank landmark counts match (missing %s)" % kit)
	check_none(bad, "west bank kit stops walkers and bolts, and all 16 lamps are registered")
	bad = []
	for post: Array in CACHE_POSTS:
		var home: Vector2 = post[0]
		if not chests.has(post[1]) or world.is_blocked(home.x, home.y) or Terrain.is_in_deep_water(home.x, home.y):
			bad.append(str(home))
	for post in Skeletons.POSTS:
		if post.from.x >= 0:
			continue
		for step in 21:
			var p: Vector2 = post.from.lerp(post.to, step * 0.05)
			if world.is_blocked(p.x, p.y):
				bad.append(str(p))
	check_none(bad, "six cache locations match, goblin homes and western skeleton patrols are clear")
	bad = []
	for kind: String in ["tree_jungle_hero", "tree_jungle_med"]:
		for t: Transform3D in world.placements[kind]:
			var d: Vector3 = t.origin - Data.WARPS[2].pos
			if d.z >= 0 and (Vector2(d.x, d.z).length() < 11 or (absf(d.x) < 9 and d.z < 27)):
				bad.append(str(t.origin))
	check_none(bad, "the F3 camera corridor is free of jungle canopies")
	bad = []
	for road in Data.ROADS:
		var line := Relief.road_line(road)
		for i in line.size() - 1:
			for k in 10:
				var p := line[i].lerp(line[i + 1], k * 0.1)
				if p.x < -38 and p.distance_to(Vector2(-236, -226)) >= 16 and world.is_blocked(p.x, p.y):
					bad.append(str(p))
	check_none(bad, "west road centre lines clear at 20 cm intervals")
	check(terrain.material.get_shader_parameter("west_lanes") != null, "west lane mask bound")
	var lush := world.get_stats()
	check(world.west_density_mode == "lush" and lush.instance_total == 1342, "lush by default, 1342 instances")
	world.set_west_density_mode("clean")
	var clean := world.get_stats()
	bad = []
	for kind: String in World.UNDERGROWTH:
		var shown := 0
		for node in world.get_children():
			if node is MultiMeshInstance3D and String(node.name).begins_with(kind + "_"):
				shown += node.multimesh.visible_instance_count
		var parts := 2 if kind == "shroom_cluster" else 1
		if shown != clean.instances[kind] * parts or clean.instances[kind] * 2 != lush.instances[kind]:
			bad.append(kind)
		if World.SOLIDS.has(kind) or world.placements[kind].any(func(t: Transform3D) -> bool: return t.origin.x >= -8):
			bad.append(kind)
	check_none(bad, "clean halves each nonblocking west-only foliage batch type")
	note("clean: %s" % clean)
	world.set_west_density_mode("lush")
	check(world.get_stats() == lush, "lush restores original counts")


func _gates() -> Array[Vector2]:
	return [Vector2(0, -32), Vector2(0, 32), Vector2(-32, 0), Vector2(32, 0)]


func _road_distance(at: Vector2) -> float:
	var best := INF
	for road in Data.ROADS:
		var line := Relief.road_line(road)
		for k in line.size() - 1:
			best = minf(best, at.distance_to(Geometry2D.get_closest_point_to_segment(at, line[k], line[k + 1])))
	return best


## Everything that has to stay open.
func _openings() -> void:
	title("ways through")
	var bad: Array[String] = []
	for warp in Data.WARPS:
		for k in 9:
			var at := Vector2(warp.pos.x, warp.pos.z) + (Vector2.ZERO if k == 0 else Vector2.from_angle(k * TAU / 8.0) * 2.0)
			if world.is_blocked(at.x, at.y):
				bad.append("%s at %s" % [warp.id, at])
	check_none(bad, "all 6 warps are clear for 2 m around")
	bad = []
	for gate in _gates():
		var out_to := gate.normalized()
		for along in range(-8, 9):
			for across: float in [-GATE_HALF, 0.0, GATE_HALF]:
				var at := gate + out_to * along * 0.5 + out_to.orthogonal() * across
				if world.is_blocked(at.x, at.y):
					bad.append(str(at))
	check_none(bad, "all 4 gate arches are clear, %.1f m wide and 8 m through" % (GATE_HALF * 2.0))
	bad = []
	for bridge in Data.BRIDGES:
		var turn := Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg))
		for along in range(-16, 17):
			for across: float in [-2.0, 0.0, 2.0]:
				var at: Vector3 = bridge.center + turn * Vector3(along, 0.0, across)
				if world.is_blocked(at.x, at.z):
					bad.append("%s at %d along, %.0f across" % [bridge.id, along, across])
	check_none(bad, "all 4 bridge decks and their ends are clear")
	bad = []
	for w in Data.WAYSTONES:
		if world.is_blocked(w.pos.x, w.pos.z):
			bad.append(w.id)
	check_none(bad, "all 5 portals can be stepped into")

	# The citadel walls and the wreck stand across roads on purpose.
	bad = []
	for road in Data.ROADS:
		for p in Relief.road_line(road):
			var inside := maxf(absf(p.x), absf(p.y)) < 38.0 or p.distance_to(Vector2(-236, -226)) < 16.0
			if not inside and world.is_blocked(p.x, p.y):
				bad.append("%s to %s at %s" % [road.from, road.to, p])
	check_none(bad, "road middles are clear outside the Citadel and the wreck")


func _walls() -> void:
	title("solid things")
	var bad: Array[String] = []
	for at: Vector2 in [Vector2(0, -6), Vector2(18, 32), Vector2(-18, 32), Vector2(18, -32), Vector2(-18, -32), Vector2(32, 18),
			Vector2(32, -18), Vector2(-32, 18), Vector2(-32, -18), Vector2(32, 32), Vector2(-32, 32), Vector2(32, -32),
			Vector2(-32, -32), Vector2(5.45, 32), Vector2(-5.45, -32)]:
		if not world.is_blocked(at.x, at.y):
			bad.append(str(at))
	check_none(bad, "keep, walls, towers and gate piers block")
	bad = []
	var halls := 0
	for id: String in world.landmarks:
		for node: Node3D in world.landmarks[id]:
			if String(node.name).contains("collegium_hall"):
				halls += 1
				if not world.is_blocked(node.position.x, node.position.z):
					bad.append(String(node.name))
	check_none(bad, "all %d halls block" % halls)

	# No gap in the wall but the gates.
	bad = []
	for k in 1281:
		var at := -32.0 + k * 0.05
		if absf(at) < 3.0:
			continue
		for spot: Vector2 in [Vector2(at, 32), Vector2(at, -32), Vector2(32, at), Vector2(-32, at)]:
			if not world.is_blocked(spot.x, spot.y, 0.05):
				bad.append(str(spot))
	check_none(bad, "the Citadel wall has no holes")

	# Two landmarks in one spot would show through each other.
	bad = []
	var nodes: Array[Node3D] = []
	for id: String in world.landmarks:
		nodes.append_array(world.landmarks[id])
	for i in nodes.size():
		for j in range(i + 1, nodes.size()):
			if nodes[i].position.distance_to(nodes[j].position) < 3.0:
				bad.append("%s and %s" % [nodes[i].name, nodes[j].name])
	check_none(bad, "no two landmarks share a spot")


func _boardwalks() -> void:
	title("boardwalks")
	var bad: Array[String] = []
	var steps := 0
	for deck in world._decks:
		for k in 13:
			var at: Vector3 = deck.from.lerp(deck.to, k / 12.0)
			steps += 1
			if at.y < Terrain.sample_height(at.x, at.z) - 0.03:
				bad.append("%s is under the ground at %.2f" % [at, Terrain.sample_height(at.x, at.z)])
			if world.is_blocked(at.x, at.z, 0.2) and k > 0 and k < 12:
				bad.append("%s is blocked" % at)
	check_none(bad, "%d steps along %d decks are above ground and clear" % [steps, world._decks.size()])
	check(absf(world.deck_height_at(-196.0, 138.0) - 3.1) < 0.01 and is_nan(world.deck_height_at(0.0, 0.0)),
			"deck_height_at finds the mire landing and nothing in the Citadel")
	var end := Terrain.sample_height(-184.0, 138.0)
	check(absf(world.deck_height_at(-182.7, 138.0) - end) < 0.35, "the mire walkway comes down to the ground (%.2f)" % end)


## Walks the whole province from the spawn in 1 m paces.
func _walk() -> void:
	title("walking")
	var began := Time.get_ticks_msec()
	var grade := tan(deg_to_rad(STEEPEST))
	var start := Vector2i(148, -96)
	var reached := {start: _footing(start, grade)}
	var queue: Array[Vector2i] = [start]
	while not queue.is_empty():
		var here: Vector2i = queue.pop_back()
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := here + way
			if reached.has(next) or maxi(absi(next.x), absi(next.y)) > 318:
				continue
			var h := _footing(next, grade)
			if is_nan(h) or absf(h - reached[here]) > grade * 1.2:
				continue
			reached[next] = h
			queue.append(next)
	var bad: Array[String] = []
	for p in Data.POIS:
		var best := false
		for dx in range(-14, 15):
			for dz in range(-14, 15):
				best = best or reached.has(Vector2i(p.center) + Vector2i(dx, dz))
		if not best:
			bad.append(p.id)
	for spot: Dictionary in Data.WARPS + Data.WAYSTONES:
		if not reached.has(Vector2i(roundi(spot.pos.x), roundi(spot.pos.z))):
			bad.append(spot.id)
	check_none(bad, "every place, warp and waystone can be walked to")
	bad = []
	for post: Array in CACHE_POSTS:
		var home: Vector2 = post[0]
		var near := false
		for x: int in [floori(home.x), ceili(home.x)]:
			for z: int in [floori(home.y), ceili(home.y)]:
				near = near or reached.has(Vector2i(x, z))
		if not near:
			bad.append(str(home))
	check_none(bad, "each goblin home connects to the walkable area")
	bad = []
	for id: String in ["gnarled_jungle", "thornhold_camp", "crystal_quarry", "sunken_mine", "west_tithe", "blightmire", "stilt_coven"]:
		if not _two_exits(Data.get_poi(id).center, reached):
			bad.append(id)
	# The wreck itself occupies the pad centre. Test the approach by the cache.
	for spot: Vector2 in [Vector2(-218, -214), Vector2(-158, -158), Vector2(-70, 4)]:
		if not _two_exits(spot, reached):
			bad.append(str(spot))
	check_none(bad, "each west pocket has two exits at least a quarter turn apart")
	bad = []
	for gate in _gates():
		if not reached.has(Vector2i(gate)) or not reached.has(Vector2i(gate * 1.25)):
			bad.append(str(gate))
	check_none(bad, "every gate can be walked through")
	note("%d m2 reached, %d ms" % [reached.size(), Time.get_ticks_msec() - began])


## Look for distinct clear runs back to the connected walkable area 10 m out.
func _two_exits(center: Vector2, reached: Dictionary) -> bool:
	var exits: Array[Vector2] = []
	for k in 24:
		var direction := Vector2.from_angle(k * TAU / 24)
		var clear := true
		for step in 41:
			var at := center + direction * (step * 0.25)
			if not reached.has(Vector2i(at.round())) or world.is_blocked(at.x, at.y):
				clear = false
				break
		if clear:
			for other in exits:
				if direction.dot(other) <= 0.0001:
					return true
			exits.append(direction)
	return false


## What a walker stands on: a bridge deck or the ground. NAN where nobody can.
func _footing(cell: Vector2i, grade: float) -> float:
	var x := float(cell.x)
	var z := float(cell.y)
	if world.is_blocked(x, z):
		return NAN
	for bridge in Data.BRIDGES:
		var at := Data.on_bridge(bridge, x, z)
		if absf(at.x) <= bridge.span * 0.5 and absf(at.y) <= bridge.width * 0.5:
			return Data.deck_height(bridge, at.x)
	if Terrain.is_in_deep_water(x, z):
		return NAN
	var h := Terrain.sample_height(x, z)
	var lean := Vector2(Terrain.sample_height(x + 0.2, z) - h, Terrain.sample_height(x, z + 0.2) - h) / 0.2
	return NAN if lean.length() > grade else h


func _bodies() -> void:
	title("collision")
	await physics_frame
	await physics_frame
	var space := world.get_world_3d().direct_space_state
	var bad: Array[String] = []
	for bridge in Data.BRIDGES:
		var turn := Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg))
		for along: float in [-10.0, -4.0, 0.0, 6.0, 11.0]:
			var top: Vector3 = bridge.center + turn * Vector3(along, 0.0, 0.0)
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(top + Vector3.UP * 2.5, top - Vector3.UP * 1.5, World.SOLID_LAYER))
			var deck: float = bridge.center.y + World._arch(bridge, along)
			if hit.is_empty() or absf(hit.position.y - deck) > 0.08:
				bad.append("%s deck at %.0f: %s" % [bridge.id, along, hit.get("position", "nothing")])
			for side: float in [-1.0, 1.0]:
				var hip := Vector3(top.x, deck + 0.7, top.z)
				var rail := space.intersect_ray(PhysicsRayQueryParameters3D.create(hip, hip + turn * Vector3(0.0, 0.0, 4.0 * side), World.SOLID_LAYER))
				if rail.is_empty():
					bad.append("%s has no parapet at %.0f" % [bridge.id, along])
	check_none(bad, "bridge decks and parapets are solid")
	bad = []
	for solid in world._solids:
		var probe := PhysicsPointQueryParameters3D.new()
		probe.position = Vector3(solid.x, (solid.low + solid.high) * 0.5, solid.z)
		probe.collision_mask = World.SOLID_LAYER
		if space.intersect_point(probe, 1).is_empty():
			bad.append(str(probe.position))
	check_none(bad, "all %d solids have a body" % world._solids.size())
	bad = []
	for gate in _gates():
		var way := Vector3(gate.x, 0.0, gate.y).normalized() * 6.0
		var middle := Vector3(gate.x, 11.5, gate.y)
		if not space.intersect_ray(PhysicsRayQueryParameters3D.create(middle - way, middle + way, World.SOLID_LAYER)).is_empty():
			bad.append(str(gate))
	check_none(bad, "nothing solid hangs in a gate arch")


func _bolts() -> void:
	title("bolts")
	check(world.is_solid_bolt_obstacle(Vector3(18, 12, 32)), "burst on a Citadel wall")
	check(not world.is_solid_bolt_obstacle(Vector3(18, 18, 32)), "fly over it")
	check(not world.is_solid_bolt_obstacle(Vector3(0, 11.2, 32)), "fly through a gate")
	check(world.is_solid_bolt_obstacle(Vector3(0, 15.5, 32)), "burst above its arch")
	check(world.is_solid_bolt_obstacle(Vector3(0, 9.5, 18)), "burst on the ground")
	check(not world.is_solid_bolt_obstacle(Vector3(0, 11.2, 18)), "fly over it")
	var tree: Transform3D = world.placements["tree_jungle_hero"][0]
	check(world.is_solid_bolt_obstacle(tree.origin + Vector3.UP * 2.0), "burst on a trunk")
	var bridge := Data.BRIDGES[0]
	check(world.is_solid_bolt_obstacle(bridge.center + Vector3.UP * 1.2) and not world.is_solid_bolt_obstacle(bridge.center + Vector3.UP * 2.6),
			"burst on a bridge deck and fly above it")


func _lights() -> void:
	title("lights")
	check(world.light_pool.size() == World.POOL_SIZE and world.light_pool.all(func(l: OmniLight3D) -> bool: return not l.shadow_enabled),
			"%d pooled lights, none with shadows, for %d lamps" % [world.light_pool.size(), world.lamps.size()])
	for warp in Data.WARPS:
		for k in 60:
			world.update_streaming(warp.pos, 1.0 / 60.0)
		var lit: Array[OmniLight3D] = world.light_pool.filter(func(l: OmniLight3D) -> bool: return l.visible and l.light_energy > 0.1)
		var places := {}
		var farthest := 0.0
		for light in lit:
			places[light.position] = true
			farthest = maxf(farthest, light.position.distance_to(warp.pos))
		var away: Array[float] = []
		for lamp in world.lamps:
			away.append(lamp.pos.distance_to(warp.pos))
		away.sort()
		check(not lit.is_empty() and places.size() == lit.size() and absf(farthest - away[lit.size() - 1]) < 0.01,
				"%s lights its %d nearest lamps, out to %.0f m" % [warp.id, lit.size(), farthest])

	# Walking must never make a light jump: it goes dark before it moves.
	var worst := 0.0
	var last := {}
	for k in 600:
		var at := Vector3(148.0 - k * 0.14, 10.0, -96.0 + k * 0.14)
		world.update_streaming(at, 1.0 / 60.0)
		for light in world.light_pool:
			var before: Array = last.get(light, [light.position, light.light_energy])
			if before[0] != light.position:
				worst = maxf(worst, maxf(before[1], light.light_energy))
			last[light] = [light.position, light.light_energy if light.visible else 0.0]
	check(worst < 0.15, "lights are dark when they move (%.2f at most)" % worst)


func _reveal() -> void:
	title("reveal")
	world.update_streaming(Data.WARPS[2].pos, 0.1)
	var crystal: World.Lamp = null
	var flame: World.Lamp = null
	for lamp in world.lamps:
		if lamp.is_flame:
			flame = lamp
		else:
			crystal = lamp
	var circuit := world._circuit.emission_energy_multiplier
	world.set_reveal(1.0)
	check(world.reveal_materials.all(func(m: ShaderMaterial) -> bool: return m.get_shader_parameter("reveal") == 1.0),
			"reaches all %d materials" % world.reveal_materials.size())
	check(world._lamp_color(crystal).is_equal_approx(World.PHOSPHOR), "crystals turn green")
	check(world._lamp_color(flame).is_equal_approx(World.AMBER), "flames stay amber")
	check(world._circuit.emission_energy_multiplier > circuit * 1.4, "waystone circuits brighten")
	var missed := 0
	for node: GeometryInstance3D in world.find_children("*", "GeometryInstance3D", true, false):
		var mesh: Mesh = node.multimesh.mesh if node is MultiMeshInstance3D else node.mesh
		for i in mesh.get_surface_count():
			var m: Material = node.material_override if node.material_override != null else mesh.surface_get_material(i)
			missed += int(m == null or (m is ShaderMaterial and not world.reveal_materials.has(m)))
	check(missed == 0, "no surface is left out (%d missed)" % missed)
	world.set_reveal(0.0)
	check(world.reveal_materials.all(func(m: ShaderMaterial) -> bool: return m.get_shader_parameter("reveal") == 0.0), "and goes back")
	for k in 10:
		world.step(0.1)
	check(world.reveal_materials.all(func(m: ShaderMaterial) -> bool: return absf(m.get_shader_parameter("clock") - 1.0) < 1e-4),
			"step() moves the clock on every material")
	var spin := world._halos[0].rotation.y
	world.update_streaming(Data.WARPS[2].pos, 0.5)
	check(world._halos[0].rotation.y != spin, "the waystone rings turn")


func _streaming() -> void:
	title("streaming " + world.west_density_mode)
	var bad: Array[String] = []
	for warp in Data.WARPS:
		terrain.update_streaming(warp.pos)
		world.update_streaming(warp.pos, 0.0)
		var shown := 0
		var drawn := 0
		for k in world._homed.size():
			if not world._homed[k].visible:
				continue
			shown += 1
			for node: GeometryInstance3D in [world._homed[k]] if world._homed[k] is GeometryInstance3D else world._homed[k].find_children("*", "GeometryInstance3D", true, false):
				if node is MultiMeshInstance3D:
					var many: MultiMesh = node.multimesh
					var count := many.visible_instance_count if many.visible_instance_count >= 0 else many.instance_count
					drawn += World._mesh_triangles(many.mesh) * count
				else:
					drawn += World._mesh_triangles(node.mesh)
			var away := (world._homes[k].position - Terrain.chunk_of(warp.pos)).abs()
			if maxi(away.x, away.y) > World.STREAM_CHUNKS:
				bad.append(world._homed[k].name)
		note("%s shows %d of %d nodes, %d triangles" % [warp.id, shown, world._homed.size(), drawn])
	check_none(bad, "nothing shows over hidden ground")


func _same_again() -> void:
	title("same layout every time")
	var twin := World.new()
	root.add_child(twin)
	twin.build(terrain)
	var same := twin.lamps.size() == world.lamps.size() and twin._solids.size() == world._solids.size()
	for kind in World.BATCHED:
		same = same and twin.placements[kind] == world.placements[kind]
	check(same, "a second build matches the first")
	twin.free()
