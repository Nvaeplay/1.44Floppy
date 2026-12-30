extends SceneTree
## Headless check of the full-size world: its span and heights, how much of it can really be
## walked to from the sanctuary, that all sixteen lands and six waystones are there, that
## every footpath can be followed, that the hills keep views short, and that chunks come and
## go cleanly while the distant land stays.
##
##   godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. Headless there is no picture, so
## nothing here speaks for how it looks.

const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Streamer := preload("res://cozy_lab/world_v8/world_v8_streamer.gd")

const LEAST_AREA := 1200000.0
## Every land must offer at least this much ground that can be walked to.
const LEAST_BIOME_AREA := 20000.0
## Climbing from one 2 m square to the next, no steeper than the wizard can.
const STEP_UP := Layout.MAX_SLOPE * Layout.CELL
const STEEPEST_PATH := 0.5
const MEAN_PATH := 0.2
const WAYSTONE_FLAT := 0.06
const EYE := 1.3
## The middling view must lie in here, and no chunk with dry ground in it may be flat.
const VIEW := Vector2(40.0, 80.0)
const FLAT_CHUNK := 2.5
const CHUNK_MS := 12.0
const STOPS: Array[Vector2] = [Vector2(0, 0), Vector2(500, -500), Vector2(-550, 400), Vector2(600, 500), Vector2(-450, -550)]


class Watch extends Logger:
	var errors: Array[String] = []

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _traces: Array[ScriptBacktrace]) -> void:
		errors.append("%s:%d %s %s" % [file, line, code, rationale])


var checks := 0
var failures := 0
var watch := Watch.new()
var reached := PackedByteArray()


func _initialize() -> void:
	OS.add_logger(watch)
	_run.call_deferred()


func _run() -> void:
	_check_shape()
	_check_reach()
	_check_waystones()
	_check_paths()
	_check_views()
	await _check_streaming()
	title("Engine")
	check(watch.errors.is_empty(), "%d engine errors or warnings" % watch.errors.size())
	for line in watch.errors.slice(0, 20):
		print("        ", line)
	OS.remove_logger(watch)
	print("\n%s  (%d checks, %d passed, %d failed)" % ["ALL OK" if failures == 0 else "%d FAILED" % failures,
		checks, checks - failures, failures])
	quit(int(failures > 0))


func _check_shape() -> void:
	title("Shape")
	var heights := Layout.heights()
	note("baked in %.0f ms on %d threads" % [Layout.bake_ms(), OS.get_processor_count()])
	var low := Layout.chunk_origin(Vector2i.ZERO)
	var high := Layout.chunk_origin(Vector2i.ONE * (Layout.CHUNKS - 1)) + Vector2.ONE * Layout.CHUNK_SIZE
	check(low == Vector2(-800, -800) and high == Vector2(800, 800), "the world spans %s to %s: %d m by %d m" % [low, high, high.x - low.x, high.y - low.y])
	check((Layout.SIDE - 1) * Layout.CELL == Layout.SPAN and Layout.CHUNK_CELLS * Layout.CELL == Layout.CHUNK_SIZE, "the grid fits the chunks")
	check(Layout.CHUNKS * Layout.CHUNKS == 625, "%d chunks of %d m" % [Layout.CHUNKS * Layout.CHUNKS, Layout.CHUNK_SIZE])
	var bad := 0
	var least := INF
	var most := -INF
	for y in heights:
		bad += int(not is_finite(y))
		least = minf(least, y)
		most = maxf(most, y)
	# And between the grid's points, where triangles are read.
	var between := 0
	for j in 1067:
		for i in 1067:
			between += 1
			bad += int(not is_finite(Layout.height_at(i * 1.5 - 799.5, j * 1.5 - 799.5)))
	check(heights.size() == 801 * 801 and bad == 0, "%d heights that are no number, of %d on the grid and %d between" % [bad, heights.size(), between])
	note("heights run from %.1f m to %.1f m" % [least, most])
	# The same questions again after baking anew must give the same world.
	var again: Array = Layout._fine_row(400)
	check(again[0] == heights.slice(400 * Layout.SIDE, 401 * Layout.SIDE), "a row baked twice is the same row")


## Spreads out from the sanctuary's hub over the 2 m grid, one square to the next.
func _check_reach() -> void:
	title("Walkable ground")
	const SIDE := Layout.SIDE
	var open := PackedByteArray()
	open.resize(SIDE * SIDE)
	var raw := 0
	for j in SIDE:
		for i in SIDE:
			if Layout.is_walkable(i * Layout.CELL - Layout.HALF, j * Layout.CELL - Layout.HALF):
				open[j * SIDE + i] = 1
				raw += 1
	var heights := Layout.heights()
	reached.resize(SIDE * SIDE)
	var start: Vector2 = Layout.BIOMES[0].center
	var queue := PackedInt32Array([_cell(start)])
	reached[queue[0]] = 1
	var head := 0
	while head < queue.size():
		var k := queue[head]
		head += 1
		# No walkable square touches the grid's border, so no neighbour wraps round.
		for next: int in [k - 1, k + 1, k - SIDE, k + SIDE]:
			if open[next] == 1 and reached[next] == 0 and absf(heights[next] - heights[k]) <= STEP_UP:
				reached[next] = 1
				queue.append(next)
	var square := Layout.CELL * Layout.CELL
	var area := queue.size() * square
	note("%d m² would bear feet, wherever it lies" % (raw * square))
	check(area >= LEAST_AREA, "%d m² can be walked to from the sanctuary (%.1f%% of the world, at least %d wanted)" % [area, area / 25600.0, LEAST_AREA])

	var shares := PackedInt32Array()
	shares.resize(Layout.BIOMES.size())
	for k in queue:
		shares[Layout.biome_index_at((k % SIDE) * Layout.CELL - Layout.HALF, (k / SIDE) * Layout.CELL - Layout.HALF)] += 1
	var ids := {}
	var poor: Array[String] = []
	for b in shares.size():
		var biome := Layout.BIOMES[b]
		ids[biome.id] = true
		note("%-20s %7d m²" % [biome.id, shares[b] * square])
		if shares[b] * square < LEAST_BIOME_AREA:
			poor.append(biome.id)
		if Layout.biome_at(biome.center.x, biome.center.y).id != biome.id or reached[_cell(biome.center)] == 0:
			poor.append(biome.id + " (hub)")
	check(ids.size() == 16, "%d different lands" % ids.size())
	check_none(poor, "every land has its hub and at least %d m² within reach" % LEAST_BIOME_AREA)


func _check_waystones() -> void:
	title("Waystones")
	check(Layout.WAYSTONES.size() == 6, "%d waystones" % Layout.WAYSTONES.size())
	for stone in Layout.WAYSTONES:
		var at: Vector2 = stone.at
		var steepest := 0.0
		var wet := false
		var firm := true
		var radius := Layout.WAYSTONE_RADIUS - Layout.CELL * 2.0
		for ring in 4:
			for step in 24:
				var p := at + Vector2.from_angle(TAU * step / 24.0) * radius * ring / 3.0
				steepest = maxf(steepest, Layout.slope_at(p.x, p.y))
				wet = wet or Layout.water_height_at(p.x, p.y) > Layout.NO_WATER
				firm = firm and Layout.is_walkable(p.x, p.y)
		check(not wet and firm and steepest <= WAYSTONE_FLAT and reached[_cell(at)] == 1 and Layout.biome_at(at.x, at.y).id == stone.biome,
			"%s at %s: dry, flat (slope %.3f), within reach, in %s" % [stone.id, Layout.waystone_position(Layout.WAYSTONES.find(stone)).snappedf(0.1), steepest, stone.biome])


func _check_paths() -> void:
	title("Footpaths")
	var blocked: Array[String] = []
	var steep: Array[String] = []
	var joined := {}
	var length := 0.0
	var worst := 0.0
	var climbed := 0.0
	var fords := 0
	for path in Layout.paths():
		var name_ := "%s to %s" % [path.from, path.to]
		joined[path.from] = true
		joined[path.to] = true
		var line: PackedVector2Array = path.line
		var was := Layout.height_at(line[0].x, line[0].y)
		var gone := 0.0
		var mark := was
		var in_ford := false
		for k in line.size() - 1:
			var steps := maxi(ceili(line[k].distance_to(line[k + 1])), 1)
			for s in steps:
				var p := line[k].lerp(line[k + 1], (s + 1.0) / steps)
				var stride := line[k].distance_to(line[k + 1]) / steps
				var y := Layout.height_at(p.x, p.y)
				climbed += absf(y - was)
				length += stride
				gone += stride
				was = y
				# Grade over four metres, about a wizard's three paces.
				if gone >= 4.0:
					var grade := absf(y - mark) / gone
					worst = maxf(worst, grade)
					if grade > STEEPEST_PATH:
						steep.append("%s: %.2f at %s" % [name_, grade, p.round()])
					gone = 0.0
					mark = y
				if not Layout.is_walkable(p.x, p.y) or reached[_cell(p)] == 0:
					blocked.append("%s at %s" % [name_, p.round()])
				var wet := Layout.water_height_at(p.x, p.y) > Layout.NO_WATER
				fords += int(wet and not in_ford)
				in_ford = wet
	note("%d paths, %.1f km in all, %d fords" % [Layout.paths().size(), length / 1000.0, fords])
	var missing: Array[String] = []
	for place in Layout.BIOMES + Layout.WAYSTONES:
		if not joined.has(place.id):
			missing.append(place.id)
	check_none(missing, "a path leads to every land and every waystone")
	check_none(blocked, "every metre of every path can be walked")
	check_none(steep, "no path is steeper than %.2f (steepest %.2f)" % [STEEPEST_PATH, worst])
	check(climbed / length <= MEAN_PATH, "paths climb %.3f to the metre on average, at most %.2f" % [climbed / length, MEAN_PATH])
	var posts := 0
	var sunk: Array[String] = []
	for j in Layout.CHUNKS:
		for i in Layout.CHUNKS:
			for post: Vector4 in Layout.lanterns_in(Vector2i(i, j)):
				posts += 1
				if Layout.water_height_at(post.x, post.z) > Layout.NO_WATER or absf(post.y - Layout.height_at(post.x, post.z)) > 0.01:
					sunk.append(str(post))
	check(posts > 200, "%d lantern posts line them" % posts)
	check_none(sunk, "every post stands on dry ground")


## How far off a second wizard first drops out of sight, over bare ground without its trees.
func _check_views() -> void:
	title("Hills and hollows")
	var dice := RandomNumberGenerator.new()
	dice.seed = 7
	var views := PackedFloat32Array()
	while views.size() < 4000:
		var x := dice.randf_range(-720.0, 720.0)
		var z := dice.randf_range(-720.0, 720.0)
		var way := Vector2.from_angle(dice.randf() * TAU)
		if reached[_cell(Vector2(x, z))] == 0:
			continue
		var eye := Layout.height_at(x, z) + EYE
		var top := -INF
		var away := 2.0
		while away < 400.0:
			var y := Layout.height_at(x + way.x * away, z + way.y * away)
			if (y + EYE - eye) / away < top:
				break
			top = maxf(top, (y - eye) / away)
			away += 2.0
		views.append(away)
	views.sort()
	var middling := views[views.size() / 2]
	check(middling >= VIEW.x and middling <= VIEW.y, "the median view is %d m (a quarter under %d m, a quarter over %d m)" % [middling, views[views.size() / 4], views[views.size() * 3 / 4]])

	var heights := Layout.heights()
	var reliefs := PackedFloat32Array()
	var levels := Layout.water_levels()
	var flat := 0
	var drowned := 0
	for cj in Layout.CHUNKS:
		for ci in Layout.CHUNKS:
			var low := INF
			var high := -INF
			var dry := false
			for j in range(cj * 32, cj * 32 + 33):
				for i in range(ci * 32, ci * 32 + 33):
					low = minf(low, heights[j * Layout.SIDE + i])
					high = maxf(high, heights[j * Layout.SIDE + i])
					dry = dry or levels[j * Layout.SIDE + i] <= heights[j * Layout.SIDE + i]
			if not dry:
				drowned += 1
				continue
			reliefs.append(high - low)
			flat += int(high - low < FLAT_CHUNK)
	reliefs.sort()
	check(flat == 0, "%d of %d chunks have less than %.1f m between their lowest and highest point (least %.1f, median %.1f; %d more are all open water)" % [
		flat, reliefs.size(), FLAT_CHUNK, reliefs[0], reliefs[reliefs.size() / 2], drowned])


func _check_streaming() -> void:
	title("Streaming")
	var world: Node3D = Streamer.new()
	root.add_child(world)
	await process_frame
	note("distant land built in %.0f ms" % world.macro_build_ms)
	var macro: MeshInstance3D = world.macro_lod
	check(macro != null and macro.mesh.get_surface_count() == 1 and macro.is_visible_in_tree(),
		"the distant land is one surface, one draw call, %d triangles" % (macro.mesh.surface_get_array_index_len(0) / 3))
	var box := macro.get_aabb()
	check(absf(box.position.x + 800.0) < 0.1 and absf(box.size.x - 1600.0) < 0.1 and absf(box.position.z + 800.0) < 0.1 and absf(box.size.z - 1600.0) < 0.1,
		"it spans the whole world, %.0f m high" % box.size.y)
	var above := 0
	for k in 60000:
		var x := -799.0 + fmod(k * 7.31, 1598.0)
		var z := -799.0 + fmod(k * 0.02663, 1598.0)
		var top := maxf(Layout.height_at(x, z), Layout.water_height_at(x, z))
		above += int(world.macro_height_at(x, z) > top + 0.05)
	check(above == 0, "it never stands above the real ground (%d of 60000 spots)" % above)

	# Let the queue drain by itself, a few milliseconds a frame, as it does in play.
	var most := 0
	var nodes_at_rest := 0
	for lap in 3:
		for stop in STOPS:
			var focus := Vector3(stop.x, Layout.height_at(stop.x, stop.y), stop.y)
			world.update_focus(focus)
			var frames := 0
			while world.pending_count() > 0 and frames < 200:
				most = maxi(most, world.active_count())
				await process_frame
				frames += 1
			most = maxi(most, world.active_count())
			await process_frame
			if lap > 0:
				continue
			var middle := Layout.chunk_of(stop.x, stop.y)
			var right: bool = world.pending_count() == 0
			for chunk: Vector2i in world.active_chunks():
				right = right and maxi(absi(chunk.x - middle.x), absi(chunk.y - middle.y)) <= 2
			var standing := 0
			var whole := 0
			for child in world.get_children():
				if child.name.begins_with("Chunk_"):
					standing += 1
					whole += int(child.has_node("Ground") and child.has_node("Body"))
			check(right and world.active_count() == 25 and standing == 25 and whole == 25 and world.macro_lod == macro and macro.is_visible_in_tree(),
				"at %s: %d chunks round %s after %d frames, all with ground and body, distant land in place" % [stop, world.active_count(), middle, frames])
		# Back at the same spot, the same nodes must be left, no more.
		var nodes := int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT))
		if lap == 0:
			nodes_at_rest = nodes
		else:
			check(nodes == nodes_at_rest, "round %d leaves %d nodes, as the first did (%d)" % [lap + 1, nodes, nodes_at_rest])
	check(most <= Streamer.MAX_ACTIVE, "never more than %d chunks at once" % most)
	check(world.chunks_built - world.chunks_dropped == world.active_count(), "%d built, %d dropped, %d standing" % [world.chunks_built, world.chunks_dropped, world.active_count()])

	# Neighbours must meet: the same points along the edge they share.
	var a: PackedVector3Array = _ground_of(world, Vector2i(5, 3))
	var b: PackedVector3Array = _ground_of(world, Vector2i(6, 3))
	var torn := 0
	for j in 33:
		torn += int(absf(a[j * 33 + 32].y - b[j * 33].y) > 0.0001 or a[j * 33 + 32].x - 64.0 != b[j * 33].x)
	check(torn == 0, "neighbouring chunks meet without a tear")

	# A walk across the world, five metres a frame, and a dance over one border.
	most = 0
	var lost := 0
	for step in 260:
		var x := -650.0 + step * 5.0
		world.update_focus(Vector3(x, 0.0, x * 0.6))
		await process_frame
		most = maxi(most, world.active_count())
		lost += int(not world.is_chunk_active(world.focus_chunk))
	check(most <= Streamer.MAX_ACTIVE and lost == 0, "walking 1,500 m: at most %d chunks, ground underfoot every frame" % most)
	world.update_focus(Vector3(30.0, 0.0, 0.0))
	world.flush()
	world.update_focus(Vector3(34.0, 0.0, 0.0))
	var before: int = world.chunks_built
	for step in 20:
		world.update_focus(Vector3(30.0 if step % 2 == 0 else 34.0, 0.0, 0.0))
		world.flush()
	check(world.chunks_built == before, "pacing over a border rebuilds nothing")
	world.update_focus(Vector3(799.0, 0.0, 799.0))
	world.flush()
	check(world.active_count() == 9, "in the last corner %d chunks stand" % world.active_count())

	var times: PackedFloat32Array = world.chunk_times.duplicate()
	times.sort()
	var sum := 0.0
	for ms in times:
		sum += ms
	check(times[times.size() * 95 / 100] <= CHUNK_MS, "a chunk takes %.2f ms on average, %.2f at the median, %.2f at the 95th percentile, %.2f at worst (%d timed)" % [
		sum / times.size(), times[times.size() / 2], times[times.size() * 95 / 100], times[-1], times.size()])
	world.queue_free()
	await process_frame
	await process_frame
	var orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	check(orphans == 0, "%d orphan nodes left when the world is gone" % orphans)


func _ground_of(world: Node3D, chunk: Vector2i) -> PackedVector3Array:
	var node: MeshInstance3D = world.get_node("Chunk_%02d_%02d/Ground" % [chunk.x, chunk.y])
	return node.mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]


func _cell(at: Vector2) -> int:
	return roundi((at.y + Layout.HALF) / Layout.CELL) * Layout.SIDE + roundi((at.x + Layout.HALF) / Layout.CELL)


# Notes

func title(text: String) -> void:
	print("\n", text)


func note(text: String) -> void:
	print("  ..  ", text)


func check(passed: bool, text: String) -> void:
	print("  ok  " if passed else "FAIL  ", text)
	checks += 1
	failures += int(not passed)


func check_none(wrong: Array[String], text: String) -> void:
	check(wrong.is_empty(), text)
	for line in wrong.slice(0, 12):
		print("        ", line)
