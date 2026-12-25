extends SceneTree
## Checks the province's ground, water, textures and shaders without a window.
## Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
##
##   godot --headless --path game --script res://province/tests/verify_terrain.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Data := preload("res://province/scripts/province_data.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Water := preload("res://province/scripts/province_water.gd")

const TEXTURES: Array[String] = ["p_amethyst_stone", "p_castle_brick", "p_trim_stone", "p_slate_roof", "p_bark_wood",
	"p_plank_wood", "p_violet_foliage", "p_bog_foliage", "p_obsidian_tech", "p_mossy_cobble", "p_jungle_floor", "p_bog_mud"]
const SHADERS: Array[String] = ["province_terrain", "province_surface", "province_water"]
const NAMES: Array[String] = ["PM_AmethystStone", "PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_DarkWood",
	"PM_PlankWood", "PM_JungleFoliage", "PM_BogFoliage", "PM_Iron", "PM_Gold", "PM_AmberGlow", "PM_Crystal",
	"PM_ObsidianTech", "PM_CircuitGlow"]
const MODEL_DIR := "res://province/assets/models/"
const ROUTES: Array[Array] = [["grand_citadel", "gnarled_jungle"], ["grand_citadel", "blightmire"],
	["grand_citadel", "arcane_collegium"]]
const MAX_GRADE := 28.0
## Side of a step in the walking flood fill.
const PACE := 2.0

var terrain: Terrain
var water: Water
var revealing: Array[ShaderMaterial] = []
var failed := 0
var watch := Watch.new()


## Counts what the engine complains about, so a script error can't pass unnoticed.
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


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


func _run() -> void:
	_textures()
	_shaders()
	var began := Time.get_ticks_msec()
	terrain = Terrain.new()
	root.add_child(terrain)
	var ground_ms := Time.get_ticks_msec() - began
	began = Time.get_ticks_msec()
	water = Water.new()
	root.add_child(water)
	title("chunks")
	note("built in %d ms, water in %d ms" % [ground_ms, Time.get_ticks_msec() - began])
	_chunks()
	await _collision()
	_pads()
	_bridges()
	_roads()
	_walking()
	_water()
	_models()
	_streaming()
	await _reveal()

	title("engine")
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 12):
		note(line)
	print("\n%s" % ("ALL OK" if failed == 0 else "%d FAILED" % failed))
	terrain.free()
	water.free()
	quit(1 if failed > 0 else 0)


func _textures() -> void:
	title("textures")
	var good := 0
	var bytes := 0
	for tex_name in TEXTURES:
		var path := ProjectSettings.globalize_path(Mats.TEXTURE_DIR + tex_name + ".png")
		if not FileAccess.file_exists(path):
			note("missing " + tex_name)
			continue
		bytes += FileAccess.get_file_as_bytes(path).size()
		var size := Vector2i(Mats.load_tex(tex_name).get_size())
		if size == Vector2i(512, 512):
			good += 1
		else:
			note("%s is %s" % [tex_name, size])
	check(good == TEXTURES.size(), "%d of %d textures load at 512x512" % [good, TEXTURES.size()])
	note("%d bytes of PNG" % bytes)


func _shaders() -> void:
	title("shaders")
	for shader_name in SHADERS:
		# A shader that fails to compile lists no uniforms.
		var uniforms := _uniforms(load("res://province/shaders/%s.gdshader" % shader_name))
		check(uniforms.has("reveal") and uniforms.has("clock"),
				"%s compiles with reveal and clock (%d uniforms)" % [shader_name, uniforms.size()])
	var known := 0
	for m_name in NAMES:
		var m := Mats.get_material(m_name)
		if m == null:
			note("no material for " + m_name)
			continue
		var uniforms := _uniforms(m.shader)
		if uniforms.has("reveal") and uniforms.has("clock"):
			known += 1
			revealing.append(m)
		for setting: String in Mats.SURFACES.get(m_name, {}):
			if setting != "tex" and not uniforms.has(setting):
				check(false, "%s sets %s, which its shader lacks" % [m_name, setting])
	check(known == NAMES.size(), "%d of %d PM_ materials take reveal and clock" % [known, NAMES.size()])


func _uniforms(shader: Shader) -> Array[String]:
	var found: Array[String] = []
	for uniform in shader.get_shader_uniform_list():
		found.append(uniform.name)
	return found


func _chunks() -> void:
	var good := 0
	var triangles := 0
	var broken := 0
	var strays := 0
	for cz in Data.CHUNKS:
		for cx in Data.CHUNKS:
			var chunk := terrain.get_node_or_null("Chunk_%d_%d" % [cx, cz]) as Node3D
			if chunk == null:
				continue
			var ground := chunk.get_node("Ground") as MeshInstance3D
			var body := chunk.get_node("Body") as StaticBody3D
			var solid := (body.get_node("Shape") as CollisionShape3D).shape as ConcavePolygonShape3D
			var arrays := ground.mesh.surface_get_arrays(0)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			triangles += indices.size() / 3
			for k in points.size():
				if not (points[k].is_finite() and normals[k].is_finite() and normals[k].y > 0.0):
					broken += 1
			var faces := solid.get_faces()
			for k in indices.size():
				if faces[k] != points[indices[k]]:
					strays += 1
			if indices.size() == 1536 and faces.size() == 1536 and body.collision_layer == 1:
				good += 1
	check(good == 100, "%d of 100 chunks have 512 triangles and a collider on layer 1" % good)
	check(broken == 0, "every vertex and normal is finite and faces up (%d broken)" % broken)
	check(strays == 0, "colliders use the mesh's own triangles (%d strays)" % strays)
	note("%d terrain triangles" % triangles)

	var low := INF
	var high := -INF
	var odd := 0
	for x in range(-320, 321, 5):
		for z in range(-320, 321, 5):
			var h := Terrain.sample_height(x, z)
			var w := Terrain.sample_biome_weights(x, z)
			if not is_finite(h) or minf(minf(w.r, w.g), minf(w.b, w.a)) < -0.001 or maxf(maxf(w.r, w.g), maxf(w.b, w.a)) > 1.001:
				odd += 1
			if maxi(absi(x), absi(z)) <= 280 and Relief.sample(Relief.shore, x, z) > 6.0 and Relief.sample(Relief.bog, x, z) > 6.0:
				low = minf(low, h)
				high = maxf(high, h)
	check(odd == 0, "heights and cover weights are sound everywhere (%d odd)" % odd)
	note("dry land inside the cliffs runs from y %.1f to %.1f" % [low, high])


## Rays dropped on the colliders must land where sample_height says.
func _collision() -> void:
	title("collision")
	await physics_frame
	await physics_frame
	var space := terrain.get_world_3d().direct_space_state
	var worst := 0.0
	var missed := 0
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for k in 2000:
		var x := rng.randf_range(-319.0, 319.0)
		var z := rng.randf_range(-319.0, 319.0)
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x, 80, z), Vector3(x, -20, z), 1))
		if hit.is_empty():
			missed += 1
		else:
			worst = maxf(worst, absf(hit.position.y - Terrain.sample_height(x, z)))
	check(missed == 0 and worst < 0.01, "2000 rays land on sample_height (%d missed, worst off by %.4f m)" % [missed, worst])


func _pads() -> void:
	title("pads")
	var good := 0
	for p in Data.POIS:
		var worst := 0.0
		var tested := 0
		var skipped := 0
		for spot in _disc(p.center, p.flat_r):
			if _shared(p, spot):
				skipped += 1
				continue
			tested += 1
			worst = maxf(worst, absf(Terrain.sample_height(spot.x, spot.y) - p.pad_y))
		if worst <= 0.05:
			good += 1
		else:
			note("%s is off by %.3f m" % [p.id, worst])
		if skipped > 0:
			note("%s: %.1f%% of the pad is given up to a bridge ramp or the next pad" % [p.id, 100.0 * skipped / (tested + skipped)])
	check(good == Data.POIS.size() and good == 20, "%d of 20 POI pads are level within 0.05 m" % good)

	good = 0
	for w in Data.WAYSTONES:
		var worst := 0.0
		for spot in _disc(Vector2(w.pos.x, w.pos.z), Data.WAYSTONE_FLAT_R):
			worst = maxf(worst, absf(Terrain.sample_height(spot.x, spot.y) - w.pos.y))
		if worst <= 0.05:
			good += 1
		else:
			note("%s is off by %.3f m" % [w.id, worst])
	check(good == 5, "%d of 5 waystone pads are level within 0.05 m" % good)

	good = 0
	for warp in Data.WARPS:
		var off := absf(Terrain.sample_height(warp.pos.x, warp.pos.z) - warp.pos.y)
		if off <= 0.05:
			good += 1
		else:
			note("warp %s is off by %.3f m" % [warp.id, off])
	check(good == 6 and Data.WARPS[0].id == Data.DEFAULT_SPAWN, "%d of 6 warps stand on the ground" % good)
	check(Data.get_poi_at(5, 5).get("id") == "grand_citadel" and Data.get_poi_at(-60, -290).is_empty(),
			"get_poi_at names a place, or nothing in the wilds")


func _disc(center: Vector2, radius: float) -> PackedVector2Array:
	var spots := PackedVector2Array()
	for x in range(-ceili(radius), ceili(radius) + 1):
		for z in range(-ceili(radius), ceili(radius) + 1):
			if Vector2(x, z).length() <= radius:
				spots.append(center + Vector2(x, z))
	return spots


## True where a pad has to share its ground: the ramp off a bridge that ends inside it, or
## the seam and far side of an overlapping pad.
func _shared(p: Dictionary, spot: Vector2) -> bool:
	for bridge in Data.BRIDGES:
		var at := Data.on_bridge(bridge, spot.x, spot.y)
		if absf(at.x) >= 10.0 and absf(at.x) <= 18.0 and absf(at.y) <= 8.0:
			return true
	for other in Data.POIS:
		if other.id == p.id or p.center.distance_to(other.center) > p.flat_r + other.flat_r + 6.0:
			continue
		var mine: float = spot.distance_to(p.center) / p.flat_r
		var theirs: float = spot.distance_to(other.center) / other.flat_r
		if theirs < 1.25 and mine > theirs - 0.25:
			return true
	return false


func _bridges() -> void:
	title("bridges")
	var level_ends := 0
	var lowest := INF
	var poke := -INF
	var steepest := 0.0
	var spanning := 0
	for bridge in Data.BRIDGES:
		var turn := Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg))
		for side: float in [-1.0, 1.0]:
			var worst := 0.0
			for step in 21:
				var p: Vector3 = bridge.center + turn * Vector3(12.0 * side, 0.0, (step - 10) * 0.25)
				worst = maxf(worst, absf(Terrain.sample_height(p.x, p.z) - bridge.center.y))
			if worst <= 0.15:
				level_ends += 1
			else:
				note("%s, side %d: off by %.3f m" % [bridge.id, side, worst])
			var last: float = bridge.center.y
			for step in 24:
				var p: Vector3 = bridge.center + turn * Vector3((12.5 + step * 0.5) * side, 0.0, 0.0)
				var h := Terrain.sample_height(p.x, p.z)
				steepest = maxf(steepest, rad_to_deg(atan2(absf(h - last), 0.5)))
				last = h
		for along in range(-11, 12):
			for across: float in [-2.5, 0.0, 2.5]:
				var p: Vector3 = bridge.center + turn * Vector3(along, 0.0, across)
				poke = maxf(poke, Terrain.sample_height(p.x, p.z) - Data.deck_height(bridge, along))
		lowest = minf(lowest, bridge.center.y - Relief.river_level(bridge.center.z))
		if Terrain.is_in_deep_water(bridge.center.x, bridge.center.z):
			spanning += 1
	check(level_ends == 8, "%d of 8 abutments meet their deck within 0.15 m" % level_ends)
	check(spanning == 4 and lowest >= 2.5, "%d of 4 bridges cross deep water, at least %.2f m above it" % [spanning, lowest])
	check(poke <= 0.15, "no ground pokes through a deck (closest %.2f m)" % -poke)
	check(steepest <= MAX_GRADE, "walking off any bridge is at most %.1f degrees" % steepest)


func _roads() -> void:
	title("roads")
	var steepest := {}
	var wet := 0
	var bare := 0
	for road in Data.ROADS:
		var line := Relief.road_line(road)
		var worst := 0.0
		for k in line.size() - 1:
			var a := line[k]
			var b := line[k + 1]
			worst = maxf(worst, rad_to_deg(atan2(
					absf(Terrain.sample_height(b.x, b.y) - Terrain.sample_height(a.x, a.y)), a.distance_to(b))))
			if Terrain.is_in_deep_water(a.x, a.y):
				wet += 1
			if Terrain.sample_biome_weights(a.x, a.y).r < 0.95:
				bare += 1
		steepest[road] = worst
		if worst > MAX_GRADE:
			note("%s to %s reaches %.1f degrees" % [road.from, road.to, worst])
	check(steepest.values().max() <= MAX_GRADE, "all %d roads stay under %.0f degrees (steepest %.1f)" % [
			Data.ROADS.size(), MAX_GRADE, steepest.values().max()])
	check(wet == 0, "roads touch deep water only at the bridges (%d wet steps)" % wet)
	check(bare == 0, "roads are cobbled all along (%d bare steps)" % bare)
	for route: Array in [["sanctuary_overlook", "grand_citadel"]] + ROUTES:
		var path := _route(route[0], route[1])
		var worst := 0.0
		var stops: Array[String] = [route[0]]
		for leg in path:
			worst = maxf(worst, steepest[leg])
			stops.append(leg.to if leg.from == stops[-1] else leg.from)
		check(not path.is_empty() and worst <= MAX_GRADE, "%.1f degrees at most: %s" % [worst, ", ".join(stops)])


## The fewest roads joining two places.
func _route(from: String, to: String) -> Array:
	var paths := {from: []}
	var queue: Array[String] = [from]
	while not queue.is_empty():
		var here: String = queue.pop_front()
		if here == to:
			return paths[here]
		for road in Data.ROADS:
			if road.from != here and road.to != here:
				continue
			var next: String = road.to if road.from == here else road.from
			if not paths.has(next):
				paths[next] = paths[here] + [road]
				queue.append(next)
	return []


## Floods outward from the spawn on foot: slopes under 40 degrees, no deep water.
func _walking() -> void:
	title("walking")
	var reached := _flood(40.0)
	var lost: Array[String] = []
	for p in Data.POIS:
		if not reached.has(_pace_at(p.center)):
			lost.append(p.id)
	for w in Data.WAYSTONES:
		if not reached.has(_pace_at(Vector2(w.pos.x, w.pos.z))):
			lost.append(w.id)
	for warp in Data.WARPS:
		if not reached.has(_pace_at(Vector2(warp.pos.x, warp.pos.z))):
			lost.append("warp " + warp.id)
	check(lost.is_empty(), "every POI, waystone and warp can be walked to from the spawn %s" % ("" if lost.is_empty() else str(lost)))
	note("%.0f%% of the map is walkable" % (100.0 * reached.size() / pow(Data.SIZE / PACE, 2.0)))

	var nearest := INF
	for cell: Vector2i in _flood(50.0):
		nearest = minf(nearest, Data.HALF - maxi(absi(cell.x), absi(cell.y)) * PACE)
	check(nearest > 4.0, "cliffs hold even a 50 degree climber %.0f m from the edge" % nearest)


func _pace_at(p: Vector2) -> Vector2i:
	return Vector2i((p / PACE).round())


func _flood(limit: float) -> Dictionary:
	var grade := tan(deg_to_rad(limit))
	var start := _pace_at(Data.get_poi(Data.DEFAULT_SPAWN).center)
	var reached := {start: _footing(start, grade)}
	var queue: Array[Vector2i] = [start]
	var edge := int(Data.HALF / PACE)
	while not queue.is_empty():
		var here: Vector2i = queue.pop_back()
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := here + way
			if reached.has(next) or maxi(absi(next.x), absi(next.y)) > edge:
				continue
			var h := _footing(next, grade)
			if is_nan(h) or absf(h - reached[here]) > grade * PACE:
				continue
			reached[next] = h
			queue.append(next)
	return reached


## What a walker stands on here: a bridge deck, else the ground. NAN for deep water and
## faces steeper than `grade`.
func _footing(cell: Vector2i, grade: float) -> float:
	var p := Vector2(cell) * PACE
	for bridge in Data.BRIDGES:
		var at := Data.on_bridge(bridge, p.x, p.y)
		if absf(at.x) <= bridge.span * 0.5 and absf(at.y) <= bridge.width * 0.5:
			return Data.deck_height(bridge, at.x)
	if Terrain.is_in_deep_water(p.x, p.y):
		return NAN
	var h := Terrain.sample_height(p.x, p.y)
	var lean := Vector2(Terrain.sample_height(p.x + 0.1, p.y + 0.05) - Terrain.sample_height(p.x - 0.1, p.y + 0.05),
			Terrain.sample_height(p.x + 0.05, p.y + 0.1) - Terrain.sample_height(p.x + 0.05, p.y - 0.1)) / 0.2
	return NAN if lean.length() > grade else h


func _water() -> void:
	title("water")
	var levels := {}
	var broken := 0
	var sheets := 0
	for sheet: MeshInstance3D in water.get_children():
		sheets += 1
		var arrays := sheet.mesh.surface_get_arrays(0)
		var flat := sheet.name.begins_with("River") or sheet.name.begins_with("Bog")
		for p: Vector3 in arrays[Mesh.ARRAY_VERTEX]:
			if not p.is_finite():
				broken += 1
			elif flat:
				levels[snappedf(p.y, 0.01)] = true
	var found := levels.keys()
	found.sort()
	check(broken == 0 and found == [-1.5, 2.0, 2.2, 6.0], "flat water stands at %s" % str(found))
	for fall: Array in [["UpperFall", Data.UPPER_FALL, 6.0, 2.0], ["LowerFall", Data.LOWER_FALL, 2.0, -1.5]]:
		var sheet := water.get_node_or_null(NodePath(fall[0])) as MeshInstance3D
		if sheet == null:
			check(false, "%s exists" % fall[0])
			continue
		var box := sheet.transform * sheet.get_aabb()
		check(absf(box.end.y - fall[2]) < 0.1 and box.position.y <= fall[3] and box.position.y > fall[3] - 0.6
				and absf(sheet.position.x - fall[1].x) < 0.01 and absf(sheet.position.z - fall[1].y) < 0.01,
				"%s drops from %.2f to %.2f at (%.0f, %.0f)" % [fall[0], box.end.y, box.position.y, sheet.position.x, sheet.position.z])
		var lip: Vector2 = fall[1]
		check(Terrain.sample_height(lip.x - 11.0, lip.y) > fall[2] and Terrain.sample_height(lip.x + 11.0, lip.y) > fall[2],
				"%s runs into the bank on both sides" % fall[0])

	# Past the last cell of water the ground must already stand above it.
	var hanging := 0
	for v in Relief.N * Relief.N:
		var p := Relief.spot(v % Relief.N, v / Relief.N)
		if Relief.shore[v] >= 6.0 and Relief.shore[v] < 14.0 and Relief.height[v] < Relief.river_level(p.y):
			hanging += 1
		if Relief.bog[v] >= 6.0 and Relief.bog[v] < 14.0 and Relief.height[v] < Data.LEVEL_BOG:
			hanging += 1
	check(hanging == 0, "no water sheet ends in mid-air (%d open spots)" % hanging)
	check(Terrain.is_in_deep_water(42, 68) and Terrain.is_in_deep_water(124, 206) and Terrain.is_in_deep_water(-150, -250),
			"lake, lagoon and upper river are deep")
	check(not Terrain.is_in_deep_water(-172, 198) and not Terrain.is_in_deep_water(-4, 88) and not Terrain.is_in_deep_water(148, -96),
			"bog, ford and overlook are not")
	note("%d water triangles in %d sheets, %d materials" % [water.triangle_count(), sheets, water.materials.size()])


func _models() -> void:
	title("models")
	var count := 0
	var odd: Array[String] = []
	var casting := 0
	const CHARACTER_GLBS: Array[String] = ["root_goblin.glb"]
	for file in DirAccess.get_files_at(MODEL_DIR):
		if file.get_extension() != "glb" or CHARACTER_GLBS.has(file):
			continue
		count += 1
		var copy := Mats.load_glb_with_materials(MODEL_DIR + file, revealing, 1.5)
		var twin := Mats.load_glb_with_materials(MODEL_DIR + file, revealing)
		if copy == null or twin == null:
			odd.append(file)
			continue
		for node: MeshInstance3D in copy.find_children("*", "MeshInstance3D", true, false):
			for i in node.mesh.get_surface_count():
				var m := node.get_active_material(i) as ShaderMaterial
				if m == null or not revealing.has(m):
					odd.append("%s %s" % [file, node.name])
				elif m.shader.resource_path != Mats.CRYSTAL_SHADER and not _is_shared(m):
					odd.append("%s %s has an unlisted material" % [file, node.name])
			if (node.name.contains("Glow") or node.name.contains("Shards")) and node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF:
				casting += 1
		copy.free()
		twin.free()
	check(odd.is_empty(), "%d models load with contract materials %s" % [count, "" if odd.is_empty() else str(odd)])
	check(casting == 0, "nothing that glows casts a shadow (%d do)" % casting)


func _is_shared(m: ShaderMaterial) -> bool:
	return NAMES.any(func(m_name: String) -> bool: return Mats.get_material(m_name) == m)


func _streaming() -> void:
	title("streaming")
	var most := 0
	var mismatched := 0
	var asleep_underfoot := 0
	for warp in Data.WARPS + [{"pos": Vector3(-319, 0, -319)}, {"pos": Vector3(319, 0, 319)}, {"pos": Vector3(900, 0, 0)}]:
		terrain.update_streaming(warp.pos, 3)
		water.update_streaming(warp.pos, 3)
		most = maxi(most, terrain.active_chunk_count())
		var home := Terrain.chunk_of(warp.pos)
		var shown := 0
		for chunk in terrain.get_children():
			var on: bool = chunk.get_node("Ground").visible
			shown += int(on)
			if on == chunk.get_node("Body/Shape").disabled:
				mismatched += 1
		if shown != terrain.active_chunk_count():
			mismatched += 1
		if not terrain.get_node("Chunk_%d_%d/Ground" % [home.x, home.y]).visible:
			asleep_underfoot += 1
	check(most == 49, "at most %d chunks are awake at radius 3" % most)
	check(mismatched == 0 and asleep_underfoot == 0, "ground shows and is solid together, always underfoot (%d mismatched)" % mismatched)
	terrain.update_streaming(Vector3.ZERO, 1)
	check(terrain.active_chunk_count() == 9, "radius 1 wakes %d chunks" % terrain.active_chunk_count())
	terrain.update_streaming(Vector3.ZERO, 10)
	check(terrain.active_chunk_count() == 100, "radius 10 wakes them all")


func _reveal() -> void:
	title("reveal")
	var everything: Array[ShaderMaterial] = [terrain.material]
	everything.append_array(water.materials)
	everything.append_array(revealing)
	var wrong := 0
	for amount: float in [0.0, 0.5, 1.0, 0.0]:
		terrain.set_reveal(amount)
		water.set_reveal(amount)
		for m in revealing:
			m.set_shader_parameter("reveal", amount)
		terrain.step(0.25)
		water.step(0.25)
		await process_frame
		for m in everything:
			if not is_equal_approx(m.get_shader_parameter("reveal"), amount):
				wrong += 1
	check(wrong == 0, "reveal 0, 0.5, 1, 0 reaches all %d materials" % everything.size())
	check(is_equal_approx(terrain.material.get_shader_parameter("clock"), 1.0)
			and is_equal_approx(water.materials[2].get_shader_parameter("clock"), 1.0), "step moves both clocks")
