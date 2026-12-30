extends SceneTree
## Headless check of the full-size world: its span and heights, how much of it can really be
## walked to from the sanctuary, that all sixteen hubs, six waystones and fourteen crossings
## stand where the cartography and world_v8_poi_recipes.gd put them, on dry level ground,
## that every road can be followed, that pockets find good ground, that the hills keep views
## short, that chunks come and go cleanly while the distant land and its beacons stay, and
## that Farnight's lanterns are lit, put out and kept as they should be.
##
##   godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. Headless there is no picture, so
## nothing here speaks for how it looks.

const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Streamer := preload("res://cozy_lab/world_v8/world_v8_streamer.gd")
const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")

# The cartography's own numbers (01_COZY_BASIN_1600M_CARTOGRAPHY.md, sections 2, 4, 5 and 7),
# written out here a second time so that a slip in the layout is noticed.
## Hub, height, ring.
const HUBS := {
	"sanctuary": [Vector2(60, 80), 1.0, 1], "citadel": [Vector2(108, -106), 26.0, 2], "root_hollow": [Vector2(-130, -90), 12.0, 2],
	"waystone_cove": [Vector2(-150, 118), 1.0, 1], "emerald_fen": [Vector2(320, 120), 1.5, 1],
	"oracle_highlands": [Vector2(-110, -400), 52.0, 2], "briar_deep": [Vector2(-390, -150), 25.0, 2],
	"sunken_ruins": [Vector2(-140, 350), 1.0, 2], "windmill_terrace": [Vector2(640, 40), 46.0, 1],
	"crystal_mines": [Vector2(-560, -510), 62.0, 3], "lantern_harbor": [Vector2(80, 630), -8.0, 1],
	"observatory_ridge": [Vector2(110, -670), 128.0, 2], "sunken_crypts": [Vector2(-450, 560), 6.0, 3],
	"herbalist_valley": [Vector2(480, 470), 17.0, 1], "floppy_badlands": [Vector2(-670, 130), 36.0, 3],
	"sector_zero_rift": [Vector2(560, -520), 72.0, 3],
}
const STONES := {
	"W1": [Vector2(-200, 172), 2.0, 1], "W2": [Vector2(-160, -462), 56.0, 2], "W3": [Vector2(215, 662), -7.0, 1],
	"W4": [Vector2(715, -70), 50.0, 1], "W5": [Vector2(-625, 350), 18.0, 3], "W6": [Vector2(340, -640), 98.0, 3],
}
const BRIDGES := {
	"Moonlit Bridge": Vector2(92, 17), "West Causeway": Vector2(-1, 111), "Ruin Causeway": Vector2(-7, 314),
	"Cascade Crossing": Vector2(-8, -90), "Fen Footbridge": Vector2(292, 129), "Hidden Boards": Vector2(-169, 135),
	"Postern Span": Vector2(5, -306), "Starfall Bridge": Vector2(-8, -534), "Toll-Root Bridge": Vector2(-280, -117),
	"Thornwater Log": Vector2(-345, -205), "Sluice Boards": Vector2(314, 102), "Springhead Stones": Vector2(461, 481),
	"Ferryman's Bridge": Vector2(20, 588), "Eel-Weir Boards": Vector2(24, 616),
}
const TOPS := {
	"Crown Watch": [Vector2(272, -298), 229.0], "Lunar Arch": [Vector2(-400, 224), 77.0], "Harbor Light": [Vector2(160, 676), 35.0],
	"Observatory Dome": [Vector2(110, -694), 156.0], "Windmill Ridge": [Vector2(640, 8), 70.0],
	"Sector-Zero Monolith": [Vector2(622, -612), 143.0],
}
## Brooks bend round the hubs' level ground, so the crossings beside a hub move a little with them.
const BRIDGE_SLIP := 14.0

const LEAST_AREA := 1400000.0
## Every land must offer at least this much ground that can be walked to.
const LEAST_BIOME_AREA := 20000.0
## Climbing from one 2 m square to the next, no steeper than the wizard can.
const STEP_UP := Layout.MAX_SLOPE * Layout.CELL
const STEEPEST_PATH := 0.5
const MEAN_PATH := 0.2
const PAD_FLAT := 0.12
const HUB_FLAT := 0.06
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
	_check_hubs()
	_check_waystones()
	_check_paths()
	_check_pockets()
	_check_views()
	await _check_streaming()
	await _check_lanterns()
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


## Steepest slope within `radius`, INF if any of it is wet, out of reach or cannot be walked.
func _steepest(at: Vector2, radius: float) -> float:
	var worst := 0.0
	for ring in 7:
		for step in 32:
			var p := at + Vector2.from_angle(TAU * step / 32.0) * radius * ring / 6.0
			if Layout.water_height_at(p.x, p.y) > Layout.NO_WATER or not Layout.is_walkable(p.x, p.y) or reached[_cell(p)] == 0:
				return INF
			worst = maxf(worst, Layout.slope_at(p.x, p.y))
	return worst


func _check_hubs() -> void:
	title("Hubs, against the cartography and the recipes")
	var hubs := Layout.get_hubs()
	var wrong: Array[String] = []
	for hub in hubs:
		var row: Array = HUBS.get(hub.id, [Vector2.INF, 0.0, 0])
		var place := Recipes.poi(hub.id)
		if hub.center != row[0] or hub.ring != row[2] or place.is_empty() or place.center != hub.center or place.tier != hub.ring or place.biome != hub.id:
			wrong.append("%s: %s ring %d, map %s, recipe %s" % [hub.id, hub.center, hub.ring, row, place.get("center")])
		if absf(hub.position.y - row[1]) > 0.1 or absf(hub.position.y - place.get("height", INF)) > 0.1:
			wrong.append("%s stands at %.2f m, not %.1f" % [hub.id, hub.position.y, row[1]])
		if Layout.risk_ring_at(hub.center.x, hub.center.y) != hub.ring:
			wrong.append("%s lies in ring %d" % [hub.id, Layout.risk_ring_at(hub.center.x, hub.center.y)])
		# The gate's rock stands a few steps from the citadel's hub, so look before it only.
		var middle: Vector2 = hub.center
		var radius: float = hub.flat - Layout.CELL * 1.5
		if hub.id == "citadel":
			middle += Vector2(0.0, 20.0).rotated(-Layout.CITADEL_YAW)
			radius = 14.0
		var slope := _steepest(middle, radius)
		if slope > (HUB_FLAT if hub.id == "sanctuary" else PAD_FLAT):
			wrong.append("%s: slope %.2f within %.0f m" % [hub.id, slope, radius])
		note("%-18s %s at %6.1f m, ring %d, dry and level for %2.0f m (steepest %.3f)" % [hub.id, hub.center, hub.position.y, hub.ring, radius, slope])
	check(hubs.size() == 16 and HUBS.size() == 16 and Recipes.POIS.size() == 16, "%d hubs" % hubs.size())
	check_none(wrong, "%d mismatches: every hub has the map's and the recipe's place, height and ring, on dry level ground" % wrong.size())

	var off: Array[String] = []
	for biome in Layout.BIOMES:
		var inside := 0
		var all := 0
		for ring in 10:
			for step in 24:
				var p: Vector2 = biome.heart + Vector2.from_angle(TAU * step / 24.0) * biome.radius * sqrt((ring + 0.5) / 10.0)
				all += 1
				inside += int(Layout.risk_ring_at(p.x, p.y) == biome.ring)
		if inside < all * 0.95:
			off.append("%s: %d of %d" % [biome.id, inside, all])
	check_none(off, "every land lies in its own ring, 95% of it at least")

	# Before the gate the ground is level with it; behind it the mountain goes up.
	var gate := Layout.height_at(108.0, -106.0)
	var back := Layout.height_at(108.0 + 62.0, -106.0 - 62.0)
	var open := true
	for out: float in [0.0, 4.0, 8.0, 16.0, 24.0, 32.0]:
		var p: Vector2 = Layout.CITADEL_AT + Vector2(0.0, out).rotated(-Layout.CITADEL_YAW)
		open = open and absf(Layout.height_at(p.x, p.y) - gate) < 0.3 and reached[_cell(p)] == 1
	check(open and Layout.in_citadel(150.0, -155.0) and Layout.citadel_local(107.0, -105.0).y > 0.0,
		"the citadel's gate looks south-west over 32 m of level ground at %.1f m, its halls behind it" % gate)
	check(back > gate + 10.0, "88 m behind the gate the mountain stands %.0f m above it, at the crown %.0f m" % [back - gate, Layout.height_at(272.0, -298.0) - gate])
	var floor_high := 0
	for j in range(-52, -18, 2):
		for i in range(-22, 23, 2):
			var p: Vector2 = Layout.CITADEL_AT + Vector2(i, j).rotated(-Layout.CITADEL_YAW)
			floor_high += int(Layout.height_at(p.x, p.y) > gate - 0.4)
	check(floor_high == 0, "no ground shows through the citadel's floors (%d spots)" % floor_high)


func _check_waystones() -> void:
	title("Waystones")
	var stones := Layout.get_waystones()
	check(stones.size() == 6 and STONES.size() == 6, "%d waystones" % stones.size())
	for stone in stones:
		var row: Array = STONES.get(stone.label, [Vector2.INF, 0.0, 0])
		var at: Vector2 = stone.at
		var slope := _steepest(at, Layout.WAYSTONE_RADIUS - Layout.CELL * 1.5)
		check(at == row[0] and absf(stone.position.y - row[1]) < 0.15 and stone.ring == row[2] and Layout.risk_ring_at(at.x, at.y) == row[2]
			and slope <= PAD_FLAT and Layout.biome_at(at.x, at.y).id == stone.biome,
			"%s %s at %s: ring %d, dry, level (slope %.3f), within reach, in %s" % [stone.label, stone.name, stone.position.snappedf(0.1), stone.ring, slope, stone.biome])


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
	note("%d roads, %.1f km in all, %d fords" % [Layout.paths().size(), length / 1000.0, fords])
	var missing: Array[String] = []
	for place in Layout.BIOMES + Layout.WAYSTONES:
		if not joined.has(place.id):
			missing.append(place.id)
	var astray: Array[String] = []
	for crossing in Layout.get_crossings():
		var off: float = crossing.at.distance_to(BRIDGES.get(crossing.name, Vector2.INF))
		if off > BRIDGE_SLIP:
			astray.append("%s %s to %s, %.0f m off" % [crossing.name, crossing.from, crossing.to, off])
	check(Layout.get_crossings().size() == 14, "%d crossings" % Layout.get_crossings().size())
	note("moved most: %s" % ", ".join(Layout.get_crossings().filter(func(crossing: Dictionary) -> bool: return crossing.at.distance_to(BRIDGES.get(crossing.name, Vector2.INF)) > 2.0).map(
		func(crossing: Dictionary) -> String: return "%s %.0f m" % [crossing.name, crossing.at.distance_to(BRIDGES.get(crossing.name, Vector2.INF))])))
	check_none(astray, "each is one of the map's, within %.0f m of its place" % BRIDGE_SLIP)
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
	var dark: Array[String] = []
	for path in Layout.paths():
		# Posts keep off pads and secret trails; between them no stretch goes long without one.
		if path.kind == "secret":
			continue
		var line: PackedVector2Array = path.line
		var since := 0.0
		for k in range(1, line.size()):
			since += line[k].distance_to(line[k - 1])
			if Layout.has_lantern_near(line[k].x, line[k].y, 14.0) or Layout.in_clearing(line[k].x, line[k].y, 10.0):
				since = 0.0
			elif since > 60.0:
				dark.append("%s to %s at %s" % [path.from, path.to, line[k].round()])
				since = 0.0
	check_none(dark, "no road goes 60 m without one")
	check_none(sunk, "every post stands on dry ground")


## The recipes' roadside pockets, each slid to good ground.
func _check_pockets() -> void:
	title("Roadside pockets")
	var began := Time.get_ticks_usec()
	var stay := 0
	var slid := 0
	var lost := 0
	var farthest := 0.0
	var bad: Array[String] = []
	var wet: Array[String] = []
	var high := 0
	for anchor in Recipes.pocket_anchors(Rect2(-Recipes.HALF, -Recipes.HALF, Layout.SPAN, Layout.SPAN)):
		if not Recipes.pocket_is_free(anchor):
			continue
		var at := Layout.find_dry_pocket_pos(anchor)
		var good := Layout.is_pocket_ground(at)
		farthest = maxf(farthest, at.distance_to(anchor))
		stay += int(good and at == anchor)
		slid += int(good and at != anchor)
		if good:
			if Layout.water_height_at(at.x, at.y) > Layout.NO_WATER or Layout.slope_at(at.x, at.y) > Layout.POCKET_SLOPE or not Layout.is_walkable(at.x, at.y):
				bad.append(str(at))
			continue
		lost += 1
		if at != anchor:
			bad.append(str(at))
		# Lost for good reason: the open lake, the edge or a mountainside.
		if Layout.water_height_at(anchor.x, anchor.y) > Layout.NO_WATER:
			wet.append(str(anchor))
		else:
			high += 1
	check_none(bad, "%d pockets stay, %d slide to dry level ground, %.0f m at most" % [stay, slid, farthest])
	check(farthest <= 24.01 and lost * 10 <= stay + slid, "%d find none within 24 m: %d on open water, %d at the edge or on cliffs" % [lost, wet.size(), high])
	note("%.2f ms a pocket" % ((Time.get_ticks_usec() - began) / 1000.0 / (stay + slid + lost)))
	check(Layout.find_dry_pocket_pos(Vector2(61, 85)) == Vector2(61, 85), "good ground stays where it is")
	var river := Vector2(-10, 20)
	var shore := Layout.find_dry_pocket_pos(river)
	check(Layout.water_height_at(river.x, river.y) > Layout.NO_WATER and shore != river and Layout.is_pocket_ground(shore), "from the river at %s it comes ashore at %s" % [river, shore])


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
	check(macro != null and macro.mesh.get_surface_count() == 1 and macro.is_visible_in_tree() and macro.visibility_range_end == 0.0,
		"the distant land is one surface, one draw call, %d triangles" % (macro.mesh.surface_get_array_index_len(0) / 3))
	var box := macro.get_aabb()
	var wide := Layout.HALF + Streamer.APRON
	check(absf(box.position.x + wide) < 0.1 and absf(box.end.x - wide) < 0.1 and absf(box.position.z + wide) < 0.1 and absf(box.end.z - wide) < 0.1,
		"it covers the whole world and %.0f m beyond, %.0f m high" % [Streamer.APRON, box.size.y])
	_check_beacons(macro.mesh.surface_get_arrays(0))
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
	var told := {}
	var tally := [0, 0, 0]
	world.chunk_built.connect(func(cx: int, cz: int, node: Node3D) -> void:
		tally[0] += 1
		tally[2] += int(told.has(Vector2i(cx, cz)) or not node.is_inside_tree() or node != world.get_chunk(Vector2i(cx, cz)))
		told[Vector2i(cx, cz)] = true
		node.add_child(Node3D.new()))
	world.chunk_unloading.connect(func(cx: int, cz: int) -> void:
		tally[1] += 1
		tally[2] += int(not told.erase(Vector2i(cx, cz)) or not is_instance_valid(world.get_chunk(Vector2i(cx, cz)))))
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

	check(tally[0] == world.chunks_built and tally[1] == world.chunks_dropped and tally[2] == 0 and told.size() == world.active_count(),
		"a dresser hears of every chunk: %d built, %d unloading, %d out of turn" % tally)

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


## Each beacon in the distant mesh: as high as the map says, crowned, and seen from afar.
func _check_beacons(arrays: Array) -> void:
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var marks: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	check(Layout.BEACONS.size() == 6, "%d beacons" % Layout.BEACONS.size())
	for beacon in Layout.BEACONS:
		var row: Array = TOPS.get(beacon.name, [Vector2.INF, 0.0])
		var at: Vector2 = beacon.at
		var top := -INF
		var foot := INF
		var crown := 0
		for k in range(Layout.COARSE_SIDE * Layout.COARSE_SIDE, points.size()):
			if marks[k].x == 1.0 and Vector2(points[k].x, points[k].z).distance_to(at) < 32.0:
				top = maxf(top, points[k].y)
				foot = minf(foot, points[k].y)
				crown += int(marks[k].y == 2.0)
		var ground := Layout.height_at(at.x, at.y)
		var tall := top - ground
		check(at == row[0] and absf(top - row[1]) < 0.5 and foot < ground and crown > 0 and marks.size() == points.size()
			and not Layout.is_walkable(at.x + beacon.feet[0].x, at.y + beacon.feet[0].y),
			"%-21s at %s: %3.0f m tall, top at %.0f m, crowned, 24 pixels high from %.0f m off" % [beacon.name, at, tall, top, Recipes.read_distance(tall)])
	# Over bare ground, from spots along the roads.
	var spots := 0
	var one := 0
	for path in Layout.paths():
		for k in range(0, path.line.size(), 10):
			var p: Vector2 = path.line[k]
			var eye := Vector3(p.x, Layout.height_at(p.x, p.y) + EYE, p.y)
			spots += 1
			for beacon in Layout.BEACONS:
				if _sees(eye, Vector3(beacon.at.x, beacon.top - 2.0, beacon.at.y)):
					one += 1
					break
	check(one * 100 >= spots * 90, "at least one is in line of sight from %.0f%% of %d spots along the roads, trees aside" % [100.0 * one / spots, spots])


func _sees(eye: Vector3, target: Vector3) -> bool:
	var steps := int(eye.distance_to(target) / 6.0)
	for k in range(1, steps - 1):
		var p := eye.lerp(target, float(k) / steps)
		if Layout.height_at(p.x, p.z) > p.y:
			return false
	return true


func _check_lanterns() -> void:
	title("Farnight's lanterns")
	var world: Node3D = Streamer.new()
	root.add_child(world)
	var cold := {}
	var wrong: Array[String] = []
	var warm := 0
	for j in Layout.CHUNKS:
		for i in Layout.CHUNKS:
			var posts := Layout.lanterns_in(Vector2i(i, j))
			for k in posts.size():
				var key := Vector3i(i, j, k)
				var far := Layout.risk_ring_at(posts[k].x, posts[k].z) == 3
				if world.is_lantern_lit(key) == far:
					wrong.append(str(posts[k]))
				if far:
					var land: String = Layout.farnight_land_at(posts[k].x, posts[k].z)
					cold[land] = cold.get(land, []) + [key]
				else:
					warm += 1
	var total := 0
	for land: String in cold:
		total += cold[land].size()
		if Layout.get_biome(land).ring != 3:
			wrong.append(land)
	check_none(wrong, "%d lanterns burn in Hearthlight and Duskwood, %d stand cold in Farnight" % [warm, total])
	check(cold.size() == 4, "its four lands share them: %s" % ", ".join(cold.keys().map(func(land: String) -> String: return "%s %d" % [land, cold[land].size()])))

	# Stand beside a cold one.
	var key: Vector3i = cold["floppy_badlands"][0]
	var post: Vector4 = Layout.lanterns_in(Vector2i(key.x, key.y))[key.z]
	var here := Vector3(post.x + 2.0, post.y, post.z)
	world.update_focus(here)
	world.flush()
	var chunk: Node3D = world.get_chunk(Vector2i(key.x, key.y))
	var before := [_count(chunk, "Lanterns"), _count(chunk, "ColdLanterns"), _lamps_on(world, post)]
	check(before[1] == Layout.lanterns_in(Vector2i(key.x, key.y)).size() - before[0] and before[1] > 0 and before[2] == 0,
		"in its chunk %d are drawn lit and %d cold, and no light shines at the post" % [before[0], before[1]])
	check(world.ignite_nearest_lantern(here + Vector3(0, 0, 300), 0.5).is_empty(), "out of reach nothing is lit")
	var lit: Dictionary = world.ignite_nearest_lantern(here)
	check(lit.get("region", "") == "floppy_badlands" and lit.position == Vector3(post.x, post.y, post.z) and absf(lit.distance - 2.0) < 0.01 and world.is_lantern_lit(key),
		"the nearest is lit: %s" % lit)
	world.update_focus(here)
	check(_count(chunk, "Lanterns") == before[0] + 1 and _count(chunk, "ColdLanterns") == before[1] - 1 and _lamps_on(world, post) == 1, "it is drawn lit and a light shines there")
	check(world.ignite_nearest_lantern(here).is_empty(), "a lit one is not lit twice")
	var many: int = world.ignite_lanterns_in_radius(here, 60.0)
	check(many > 0 and world.ignite_lanterns_in_radius(here, 60.0) == 0, "%d more within 60 m, and none the second time" % many)
	check(world.ignite_lanterns_in_radius(Vector3(60, 1, 80), 100.0) == 0, "round the sanctuary there is nothing to light")

	var none: Array[String] = []
	world.reset_raid_lanterns(none)
	world.update_focus(here)
	check(not world.is_lantern_lit(key) and _count(chunk, "ColdLanterns") == before[1] and _lamps_on(world, post) == 0 and _lit_of(world, cold) == 0, "a new raid puts them all out")
	check(world.purify_farnight_region("sanctuary") == 0 and world.purify_farnight_region("nowhere") == 0 and world.purified_regions().is_empty(), "only Farnight's lands can be purified")
	world.ignite_nearest_lantern(here)
	var woken: int = world.purify_farnight_region("floppy_badlands")
	check(woken == cold["floppy_badlands"].size() - 1 and world.is_region_purified("floppy_badlands") and _lit_of(world, cold) == cold["floppy_badlands"].size(),
		"purifying the badlands lights the other %d of its %d and no others" % [woken, cold["floppy_badlands"].size()])
	check(world.purify_farnight_region("floppy_badlands") == 0, "a second time there is nothing left to light")
	world.ignite_lanterns_in_radius(Vector3(-450, 6, 560), 80.0)
	var both: int = _lit_of(world, cold)
	world.reset_raid_lanterns(none)
	check(both > cold["floppy_badlands"].size() and _lit_of(world, cold) == cold["floppy_badlands"].size() and _count(chunk, "ColdLanterns") == 0,
		"the next raid keeps the badlands lit and puts out the crypts'")
	world.reset_raid_lanterns(["crystal_mines"] as Array[String])
	check(_lit_of(world, cold) == cold["floppy_badlands"].size() + cold["crystal_mines"].size() and world.purified_regions().size() == 2, "a saved game's lands are lit too: %s" % ", ".join(world.purified_regions()))
	# A chunk that comes back must remember.
	world.update_focus(Vector3.ZERO)
	world.flush()
	world.update_focus(here)
	world.flush()
	check(_count(world.get_chunk(Vector2i(key.x, key.y)), "ColdLanterns") == 0, "a chunk that comes back is still lit")
	world.queue_free()
	await process_frame
	await process_frame
	var orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	check(orphans == 0, "%d orphan nodes left" % orphans)


func _lit_of(world: Node3D, cold: Dictionary) -> int:
	var lit := 0
	for land: String in cold:
		for key: Vector3i in cold[land]:
			lit += int(world.is_lantern_lit(key))
	return lit


## Posts drawn in a chunk under this name.
func _count(chunk: Node3D, title_: String) -> int:
	var node := chunk.get_node_or_null(title_) as MultiMeshInstance3D
	return node.multimesh.instance_count if node != null else 0


func _lamps_on(world: Node3D, post: Vector4) -> int:
	var on := 0
	for lamp: Node in world.get_children():
		if lamp is OmniLight3D and lamp.visible:
			on += int(Vector2(lamp.position.x - post.x, lamp.position.z - post.z).length() < 1.0)
	return on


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
