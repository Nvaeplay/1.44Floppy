extends SceneTree
## Headless check of the cozy world: that everything loads, that every place can be walked
## to, that regions sleep and wake as they should, that rays, bodies and bolts agree, that
## the castle's ground lies level and empty, and that the land beyond can be seen.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_world.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const Horizon := preload("res://cozy_lab/scripts/cozy_horizon.gd")

const TIME_LIMIT := 180.0
const TICK := 1.0 / 60.0

## The walk spreads over a grid this fine, and climbs no more than a wizard can.
const PACE := 0.2
const STEP_UP := 0.4
const BODY := 0.32

## Walkable square metres the world must offer without the castle's own floor.
const LEAST_AREA := 4000.0
## Where CozyCastle stands and how high, its three doors and the foot of its north ramp.
const CASTLE := Rect2(8.0, -28.0, 20.0, 16.0)
const DOORS := {"south door": Vector2(15.0, -11.2), "north door": Vector2(18.0, -29.2), "east door": Vector2(29.2, -18.0)}
const CASTLE_LEVEL := 2.0
const RAMP_FOOT := Vector2(18.0, -33.5)
const WAYSTONES: Array[Vector2] = [Vector2(-13.6, 14.2), Vector2(26.0, -35.0)]
const GROTTO := Vector2(-35.0, -24.0)
const MOTES := {"fireflies": 155, "moths": 40, "petals": 45, "mist": 40}

## A round trip through the four inner regions, by the bridge, the crossing and the causeway.
const ROUND: Array[Vector2] = [Vector2(10, 12), Vector2(6, 8), Vector2(3.6, 7.4), Vector2(2.64, 5.99),
	Vector2(5.96, -0.25), Vector2(6.3, -1.2), Vector2(7.1, -4.2), Vector2(8, -9), Vector2(3.5, -9.5),
	Vector2(-4.4, -9.5), Vector2(-9.5, -8), Vector2(-10.4, -2), Vector2(-9.5, 4.0), Vector2(-9.5, 9),
	Vector2(-6, 10.6), Vector2(-3.3, 10.7), Vector2(3.3, 10.3), Vector2(6, 8)]
## And one through the four outer ones: the fen, the moor, the briars and the ruins.
const OUTER_ROUND: Array[Vector2] = [Vector2(10, 12), Vector2(12, 9.4), Vector2(14.5, 8.4), Vector2(18, 10.2),
	Vector2(21.4, 10), Vector2(27.4, 10), Vector2(28, 11), Vector2(31, 9.4), Vector2(32, 6.8), Vector2(32, 0.8),
	Vector2(31.6, -5), Vector2(31, -12), Vector2(31.2, -17.6), Vector2(32.2, -20.6), Vector2(36.8, -23),
	Vector2(37.2, -27.4), Vector2(32, -31.6), Vector2(26, -35), Vector2(22, -34.2), Vector2(18, -32.4),
	Vector2(16, -34), Vector2(7, -35.4), Vector2(0, -32.6), Vector2(-9, -31.6), Vector2(-17, -30),
	Vector2(-22.6, -26.6), Vector2(-25, -24.5), Vector2(-26.6, -19), Vector2(-28, -14), Vector2(-31.6, -9.6),
	Vector2(-32, -4), Vector2(-29.6, 4), Vector2(-29, 12), Vector2(-26, 20), Vector2(-20, 25.6), Vector2(-14, 29),
	Vector2(-8.6, 30), Vector2(-3.9, 29), Vector2(2.7, 29.4), Vector2(9, 29.6), Vector2(16, 27.8),
	Vector2(25.4, 25.8), Vector2(29, 20.5), Vector2(28.6, 17), Vector2(30, 13), Vector2(28, 11), Vector2(27.4, 10),
	Vector2(21.4, 10), Vector2(18, 10.2), Vector2(14.5, 8.4), Vector2(12, 9.4), Vector2(10, 12)]


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


var watch := Watch.new()
var failures := 0
var world: Regions
var horizon: Horizon
var reached := {}                       ## Vector2i -> true
var _leaves: Array[AABB] = []


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var began := Time.get_ticks_msec()
	world = Regions.new()
	root.add_child(world)
	world.build()
	note("built in %d ms" % (Time.get_ticks_msec() - began))
	began = Time.get_ticks_msec()
	horizon = Horizon.new()
	root.add_child(horizon)
	horizon.build()
	note("horizon built in %d ms" % (Time.get_ticks_msec() - began))
	await physics_frame
	await physics_frame

	_check_build()
	_check_walk()
	_check_spacing()
	_check_streaming()
	await _check_rays()
	_check_bolts()
	_check_lights()
	_check_looks()
	_check_castle_ground()
	_check_horizon()
	_check_vista()
	_check_far_land()

	title("engine")
	print("  stats ", world.get_stats())
	print("  horizon ", horizon.get_stats())
	world.free()
	horizon.free()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\nALL OK" if failures == 0 else "\n%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


func _check_build() -> void:
	title("build")
	var stats := world.get_stats()
	check(world.missing_models.is_empty(), "no missing models %s" % [world.missing_models])
	for region in Layout.REGIONS:
		var home := world.get_node_or_null("Region_" + region.id)
		check(home != null and home.find_children("*", "GeometryInstance3D", true, false).size() > 5,
			"%s is dressed" % region.name)
	check(world.has_node("TerrainBase") and world.has_node("CobaltWater"), "shared ground and water stand")
	check(Layout.REGIONS.size() == 8 and stats.regions == 8, "eight regions")
	check(world.chests.size() == 3, "three chests")
	check(world.find_children("*", "Light3D", true, false).size() == world.light_pool.size(), "no lights outside the pool")
	note("%d models, %d placed, %d draw nodes, %d triangles" % [stats.models, stats.placed, stats.draw_nodes, stats.triangles])
	for kind: String in MOTES:
		check(stats.motes[kind] == MOTES[kind], "%d %s" % [stats.motes[kind], kind])


func _check_walk() -> void:
	title("walk")
	_flood(Vector2(Layout.REGIONS[0].warp_pos.x, Layout.REGIONS[0].warp_pos.z))
	var area := reached.size() * PACE * PACE
	var indoors := reached.keys().filter(func(cell: Vector2i) -> bool: return CASTLE.has_point(Vector2(cell) * PACE)).size() * PACE * PACE
	check(area - indoors >= LEAST_AREA, "%.1f m2 can be walked, and %.1f more where the castle stands" % [area - indoors, indoors])
	for region in Layout.REGIONS:
		var warp: Vector3 = region.warp_pos
		check(is_reached(region.center), "%s centre" % region.id)
		check(is_reached(Vector2(warp.x, warp.z)), "%s warp" % region.id)
		check(absf(Layout.get_ground_height(warp.x, warp.z) - warp.y) < 0.03, "%s warp stands on the ground" % region.id)
		check(not world.is_blocked(warp.x, warp.z, 0.6), "%s warp has elbow room" % region.id)
	for deck in Layout.DECKS:
		var middle: Vector3 = (deck.from + deck.to) * 0.5
		check(is_reached(Vector2(middle.x, middle.z)), "%s can be crossed" % deck.id)
	var gate := _placed("waystone_cove", "waystone_gateway")
	check(is_reached(gate), "inside the waystone arch")
	var ways := world.get_waystone_positions()
	check(ways.size() == 2, "two waystones")
	for k in ways.size():
		var at := Vector2(ways[k].x, ways[k].z)
		check(at.is_equal_approx(WAYSTONES[k]) and is_reached(at) 			and absf(ways[k].y - Layout.get_ground_height(at.x, at.y)) < 0.01, "one stands within reach at %s" % ways[k])
	for door: String in DOORS:
		check(is_reached(DOORS[door]), "the castle's %s" % door)
	check(is_reached(RAMP_FOOT), "the foot of its ramp")
	check(is_reached(GROTTO), "the grotto under the roots")
	for id: String in world.chests:
		var at: Vector3 = world.chests[id]
		check(_is_near_reach(Vector2(at.x, at.z), 1.1), "%s chest is in arm's reach" % id)
	for beat in Creatures.PATROLS:
		for k in 11:
			var at: Vector2 = beat.from.lerp(beat.to, k / 10.0)
			check_quiet(not world.is_blocked(at.x, at.y, 0.4), "guard's beat is open at %s" % at)
		check(is_reached(beat.from) and is_reached(beat.to), "the %s guard has room" % beat.region)
	for nest in Creatures.NESTS:
		var at: Vector2 = nest.home
		check(not world.is_blocked(at.x, at.y, 0.4) and is_reached(at), "the %s goblin has room" % nest.region)
		var chest: Vector3 = world.chests[nest.region]
		check(Vector2(chest.x, chest.z).is_equal_approx(nest.chest), "and its chest is where it looks")

	_check_trip(ROUND, "the inner round trip")
	_check_trip(OUTER_ROUND, "the outer round trip")

	# Once more with the castle's walls shut: no place may depend on a way through them.
	var open := reached
	reached = {}
	_flood(Vector2(Layout.REGIONS[0].warp_pos.x, Layout.REGIONS[0].warp_pos.z), CASTLE)
	var lost: Array[String] = []
	for region in Layout.REGIONS:
		if not is_reached(Vector2(region.warp_pos.x, region.warp_pos.z)):
			lost.append("%s warp" % region.id)
	for at: Vector2 in DOORS.values() + WAYSTONES + [GROTTO, RAMP_FOOT]:
		if not is_reached(at):
			lost.append(str(at))
	check_none(lost, "every warp, door, waystone and the grotto can be reached round the castle")
	reached = open


## Walks a trip in small steps like a wizard's.
func _check_trip(trip: Array[Vector2], label: String) -> void:
	var jumps: Array[String] = []
	var bumps: Array[String] = []
	var before := NAN
	for k in trip.size() - 1:
		var steps := ceili(trip[k].distance_to(trip[k + 1]) / 0.1)
		for i in steps:
			var at := trip[k].lerp(trip[k + 1], float(i) / steps)
			var y := Layout.get_ground_height(at.x, at.y)
			if not is_nan(before) and absf(y - before) > 0.12:
				jumps.append("%s by %.2f" % [at, y - before])
			if world.is_blocked(at.x, at.y, 0.3):
				bumps.append(str(at))
			before = y
	check_none(jumps, label + " is smooth underfoot")
	check_none(bumps, "nothing stands in the way of " + label)


## Set pieces must not stand in each other, in water, or on a road.
func _check_spacing() -> void:
	title("dressing")
	var spots: Array[Array] = []
	for id: String in Regions.DRESSING:
		for piece: Array in Regions.DRESSING[id]:
			var at := Vector2(piece[1], piece[2])
			spots.append([piece[0], at, id])
	var wrong: Array[String] = []
	for spot in spots:
		var at: Vector2 = spot[1]
		var label := "%s %s" % [spot[0], at]
		if Layout.get_region_at(at.x, at.y).id != spot[2]:
			wrong.append(label + " belongs to another region")
		if world._shore(at.x, at.y) < 0.5:
			wrong.append(label + " is at the water (%.2f)" % world._shore(at.x, at.y))
		if Layout.edge_distance(at.x, at.y) < 1.8:
			wrong.append(label + " hangs off the rim (%.2f)" % Layout.edge_distance(at.x, at.y))
		if spot[0] != "waystone_gateway" and Layout.road_weight(at.x, at.y) > 0.6:
			wrong.append(label + " blocks a road (%.2f)" % Layout.road_weight(at.x, at.y))
		if Layout.slope_at(at.x, at.y) > 1.2:
			wrong.append(label + " is on a cliff (%.2f)" % Layout.slope_at(at.x, at.y))
	var solids := world._solids
	for a in solids.size():
		for b in range(a + 1, solids.size()):
			var one: Regions.Solid = solids[a]
			var two: Regions.Solid = solids[b]
			if minf(one.high, two.high) < maxf(one.low, two.low):
				continue
			var inner := minf(two.hx, two.hz if two.hz > 0.0 else two.hx)
			if one.touches(two.x, two.z, inner):
				wrong.append("solids meet at (%.1f, %.1f) and (%.1f, %.1f)" % [one.x, one.z, two.x, two.z])
	check_none(wrong, "set pieces have room")


func _check_streaming() -> void:
	title("streaming")
	for region in Layout.REGIONS:
		world.update_streaming(region.warp_pos, TICK)
		world.update_streaming(Vector3(region.center.x, 0.0, region.center.y), TICK)
		var status := world.get_region_status()
		# Neighbours see each other, whichever of the two names the other.
		var wanted: Array = []
		for other in Layout.REGIONS:
			if other.id == region.id or region.neighbors.has(other.id) or other.neighbors.has(region.id):
				wanted.append(other.id)
		wanted.sort()
		var awake: Array = status.active_ids.duplicate()
		awake.sort()
		check(status.current_id == region.id and status.current_name == region.name and awake == wanted,
			"%s: %d / %d awake" % [region.id, awake.size(), status.total])
		_check_asleep(awake)

	check(_stream_along(ROUND, 20) == ["sanctuary", "citadel", "root_hollow", "waystone_cove", "sanctuary"],
		"the inner round trip passes all four in turn")
	var seen := _stream_along(OUTER_ROUND, 30)
	check(["emerald_fen", "oracle_highlands", "briar_deep", "sunken_ruins"].all(seen.has) and seen[-1] == "sanctuary",
		"the outer round trip passes %s" % [seen])
	world.set_load_all(true)
	check(world.get_region_status().active_ids.size() == 8, "the vista wakes all eight")
	world.set_load_all(false)
	check(world.get_region_status().active_ids.size() < 8, "and lets the far ones sleep again")


## Walks a trip with the streaming on. Returns the regions it passes, in turn.
func _stream_along(trip: Array[Vector2], most: int) -> Array[String]:
	var seen: Array[String] = []
	var flips := 0
	var last := []
	var alone: Array[String] = []
	for k in trip.size() - 1:
		for i in 60:
			var at := trip[k].lerp(trip[k + 1], i / 60.0)
			world.update_streaming(Vector3(at.x, Layout.get_ground_height(at.x, at.y), at.y), TICK)
			world.step(TICK)
			var status := world.get_region_status()
			if seen.is_empty() or seen[-1] != status.current_id:
				seen.append(status.current_id)
			if last != status.active_ids:
				flips += 1
			last = status.active_ids.duplicate()
			if not status.active_ids.has(Layout.get_region_at(at.x, at.y).id):
				alone.append(str(at))
			if world.get_stats().lights_on > 10:
				alone.append("more than 10 lights at %s" % at)
	check(flips < most, "regions do not flutter (%d changes)" % flips)
	check_none(alone, "the ground underfoot is always awake")
	return seen


func _check_asleep(awake: Array) -> void:
	for id: String in world.region_roots:
		var on: bool = awake.has(id)
		check_quiet(world.region_roots[id].visible == on, "%s shows when it should" % id)
		check_quiet((world._bodies[id].collision_layer != 0) == on, "%s collides when it should" % id)


func _check_rays() -> void:
	title("rays")
	world.set_load_all(true)
	await physics_frame
	await physics_frame
	var space := world.get_world_3d().direct_space_state
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var wrong: Array[String] = []
	var tried := 0
	while tried < 1200:
		var at := Vector2(rng.randf_range(-41, 41), rng.randf_range(-41, 41))
		if Layout.edge_distance(at.x, at.y) < 0.5 or world._near_solid(at, 0.05) or world._near_deck(at, 0.05):
			continue
		tried += 1
		var hit := _cast(space, Vector3(at.x, 20, at.y), Vector3(at.x, -12, at.y))
		if hit.is_empty() or absf(hit.position.y - Layout.terrain_height(at.x, at.y)) > 0.02:
			wrong.append("%s hits %s, ground %.2f" % [at, hit.get("position"), Layout.terrain_height(at.x, at.y)])
	check_none(wrong, "1200 rays land on the ground")

	wrong.clear()
	for deck in Layout.DECKS:
		for k in range(1, 20):
			for side: float in [-0.5, 0.0, 0.5]:
				var spot := world._deck_spot(deck, k / 20.0, side * deck.walk)
				var hit := _cast(space, spot + Vector3.UP * 1.2, spot + Vector3.DOWN * 3.0)
				if hit.is_empty() or absf(hit.position.y - Layout.get_ground_height(spot.x, spot.z)) > 0.06:
					wrong.append("%s at %.2f hits %s, deck %.2f" % [deck.id, k / 20.0, hit.get("position"),
						Layout.get_ground_height(spot.x, spot.z)])
	check_none(wrong, "rays land on every deck, bridge and all")

	wrong.clear()
	for solid in world._solids:
		var y := (maxf(solid.low, Layout.terrain_height(solid.x, solid.z)) + solid.high) * 0.5
		var middle := Vector3(solid.x, y, solid.z)
		var hit := _cast(space, middle + Vector3.UP * 14.0, middle)
		if hit.is_empty() or hit.position.y < solid.high - 0.02:
			wrong.append("solid at %s" % middle)
		if not world.is_solid_bolt_obstacle(middle):
			wrong.append("bolts pass %s" % middle)
	check_none(wrong, "rays and bolts stop at all %d solids" % world._solids.size())

	world.set_load_all(false)


func _cast(space: PhysicsDirectSpaceState3D, from: Vector3, to: Vector3) -> Dictionary:
	return space.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, Regions.SOLID_LAYER))


func _check_bolts() -> void:
	title("bolts")
	check(not world.is_solid_bolt_obstacle(Vector3(6, 1.6, 8)), "open air is open")
	check(world.is_solid_bolt_obstacle(Vector3(6, 0.2, 8)), "the ground is not")
	var deck := Layout.get_deck("bridge")
	var top := world._deck_spot(deck, 0.5, 0.0)
	check(world.is_solid_bolt_obstacle(top + Vector3.DOWN * 0.2), "the bridge is solid")
	check(not world.is_solid_bolt_obstacle(top + Vector3.UP * 0.5), "one can shoot along it")
	check(not world.is_solid_bolt_obstacle(top + Vector3.DOWN * 1.2), "and under it")
	var began := Time.get_ticks_usec()
	for k in 10000:
		world.is_solid_bolt_obstacle(Vector3(k % 80 - 40, 1.5, k % 77 - 38))
	note("%.1f us for a bolt check" % ((Time.get_ticks_usec() - began) / 10000.0))


func _check_lights() -> void:
	title("lights")
	var shadows := 0
	for region in Layout.REGIONS:
		world.update_streaming(region.warp_pos, TICK)
		for k in 60:
			world.step(TICK)
		var stats := world.get_stats()
		shadows = maxi(shadows, stats.shadow_lights)
		check(stats.lights_on >= 4 and stats.lights_on <= 10, "%d lights at the %s warp" % [stats.lights_on, region.id])
		for light in world.light_pool:
			for lamp in world._lamps:
				if light.visible and light.position == lamp.at:
					check_quiet(world._is_awake(lamp.home), "no light in a sleeping region")
	check(shadows <= 2, "at most two cast shadows")
	var began := Time.get_ticks_usec()
	for k in 300:
		world.update_streaming(Vector3(6, 0.4, 8), TICK)
		world.step(TICK)
	note("%.2f ms a tick" % ((Time.get_ticks_usec() - began) / 300000.0))


func _check_looks() -> void:
	title("looks")
	for mode in ["hybrid", "stylized", "pixel"]:
		world.set_style_mode(mode)
		world.step(TICK)
		var broken := 0
		for m in world.reveal_materials:
			var knobs := m.shader.get_shader_uniform_list().map(func(knob: Dictionary) -> String: return knob.name)
			broken += int(not (knobs.has("reveal") and knobs.has("clock")))
		check(broken == 0 and world.style_mode == mode, "%s paints all %d materials" % [mode, world.reveal_materials.size()])
	for turn in 21:
		var amount := 1.0 - absf(turn - 10.0) / 10.0
		world.set_reveal(amount)
		world.step(TICK)
		for m in world.reveal_materials:
			check_quiet(is_equal_approx(m.get_shader_parameter("reveal"), amount), "reveal reaches every material")
	check(world.reveal == 0.0, "the magic comes back")
	# The other scenes share these; ours must be copies.
	var shared := Regions.Mats.get_material("PM_CastleBrick")
	check(not world.reveal_materials.has(shared) and shared.shader.resource_path != "", "the province's paint is untouched")


# The castle's ground

## CozyCastle builds the walls. The world owes it level ground with nothing on it, and a
## clear way down from its north door.
func _check_castle_ground() -> void:
	title("castle ground")
	var uneven: Array[String] = []
	var taken: Array[String] = []
	for j in 81:
		for i in 101:
			var at := CASTLE.position + Vector2(i, j) * 0.2
			var y := Layout.get_ground_height(at.x, at.y)
			if absf(y - CASTLE_LEVEL) > 0.005 or not is_nan(Layout.deck_height(at.x, at.y)):
				uneven.append("%s is %.2f up" % [at, y])
			if world.is_blocked(at.x, at.y, 0.0):
				taken.append(str(at))
	check_none(uneven, "its ground lies level at %.1f m" % CASTLE_LEVEL)
	check_none(taken, "nothing solid stands on it")

	var ours: Array[String] = []
	for id: String in Regions.DRESSING:
		for piece: Array in Regions.DRESSING[id]:
			if String(piece[0]).begins_with("citadel_") or piece[0] == "castle" or CASTLE.has_point(Vector2(piece[1], piece[2])):
				ours.append("%s in %s" % [piece[0], id])
	for model: String in world._models:
		if model.begins_with("citadel_") or model == "castle":
			ours.append(model)
	for tree in world.trees:
		if CASTLE.grow(0.5).has_point(tree[1]):
			ours.append("%s at %s" % [tree[0], tree[1]])
	check_none(ours, "the old citadel is gone and nothing took its place")

	var shut: Array[String] = []
	for k in 28:
		for side: float in [-1.4, 0.0, 1.4]:
			var at := Vector2(RAMP_FOOT.x + side, CASTLE.position.y - k * 0.2)
			if world.is_blocked(at.x, at.y, 0.3) or Layout.get_ground_height(at.x, at.y) > 3.05:
				shut.append(str(at))
	check_none(shut, "the ramp's way north is clear and nothing rises through it")


# The horizon

func _check_horizon() -> void:
	title("horizon")
	var stats := horizon.get_stats()
	check(horizon.name == "CozyHorizon", "it goes by its name")
	check(stats.triangles > 5000 and stats.triangles < 25000, "%d triangles" % stats.triangles)
	check(horizon.find_children("*", "Light3D", true, false).is_empty(), "no lights")
	check(horizon.find_children("*", "CollisionObject3D", true, false).is_empty(), "nothing solid")
	for node: GeometryInstance3D in horizon.find_children("*", "GeometryInstance3D", true, false):
		check(node.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "%s casts no shadow" % node.name)
	for mark: String in ["mountains", "river", "lake", "far_citadel", "valley_town", "abbey", "forest"]:
		check(stats.landmarks.has(mark), "%s in place" % mark.replace("_", " "))
	check(stats.town_lights > 60, "%d lights in the town" % stats.town_lights)
	check(stats.forest_silhouettes == 180, "%d stands of trees" % stats.forest_silhouettes)
	var children := horizon.get_child_count()
	horizon.build()
	check(horizon.get_child_count() == children, "building twice changes nothing")

	for m in horizon.reveal_materials:
		var knobs := m.shader.get_shader_uniform_list().map(func(knob: Dictionary) -> String: return knob.name)
		check(knobs.has("reveal") and knobs.has("clock"), "a paint compiles, with knobs %s" % [knobs])
	for amount: float in [0.4, 1.0, 1.7, -1.0, 0.0]:
		horizon.set_reveal(amount)
		for m in horizon.reveal_materials:
			check_quiet(is_equal_approx(m.get_shader_parameter("reveal"), clampf(amount, 0.0, 1.0)), "reveal reaches the horizon")
	check(horizon.reveal == 0.0, "reveal comes and goes")
	horizon.step(TICK)
	horizon.step(TICK)
	check(is_equal_approx(horizon.reveal_materials[0].get_shader_parameter("clock"), TICK * 2.0), "time passes there")

	for side: Array in [["north", -90.0, 40.0], ["east", -20.0, 25.0], ["north-west", -140.0, 20.0]]:
		var peak := -INF
		for point in horizon._points:
			if absf(angle_difference(atan2(point.z, point.x), deg_to_rad(side[1]))) < deg_to_rad(side[2]):
				peak = maxf(peak, point.y)
		check(peak >= 28.0 and peak <= 65.0, "mountains reach %.0f m in the %s" % [peak, side[0]])

	var over: Array[String] = []
	for cell: Vector2i in reached:
		var y := horizon.surface(cell.x * PACE, cell.y * PACE)
		if not is_nan(y) and y > _ground(cell) - 0.02:
			over.append("%s by %.2f" % [Vector2(cell) * PACE, y - _ground(cell)])
	check_none(over, "the far land stays under every walkable spot")

	var dry: Array[String] = []
	var faces := (horizon.get_node("River") as MeshInstance3D).mesh.get_faces()
	for k in range(0, faces.size(), 3):
		for share: Vector3 in [Vector3.RIGHT, Vector3.UP, Vector3.BACK, Vector3.ONE / 3.0]:
			var at := faces[k] * share.x + faces[k + 1] * share.y + faces[k + 2] * share.z
			var bed := horizon.surface(at.x, at.z)
			if not is_nan(bed) and bed > at.y - 0.02:
				dry.append("%s by %.2f" % [at, bed - at.y])
	check_none(dry, "the river lies over its bed all the way")


## From the lookout one sees the town and the far citadel, both over the shoulder and through
## the wizard's own eyes; the fen's hillock has the lake as well. The two hollows keep to
## themselves.
func _check_vista() -> void:
	title("vista")
	var spot := Regions.LOOKOUT_SPOT
	var home := Vector3(spot.x, Layout.get_ground_height(spot.x, spot.z), spot.z)
	check(home.y >= 2.8 and home.y <= 3.2, "the lookout is %.2f m up" % home.y)
	check(is_reached(Vector2(spot.x, spot.z)), "and can be walked onto")
	_check_view("the lookout", home, ["town", "far citadel"])
	var hill := Regions.LAKE_SPOT
	check(absf(Layout.get_ground_height(hill.x, hill.z) - hill.y) < 0.1 and is_reached(Vector2(hill.x, hill.z)),
		"the fen's hillock can be climbed")
	_check_view("the hillock", hill, ["town", "lake", "far citadel"])
	for id in ["root_hollow", "waystone_cove"]:
		var region := Layout.get_region(id)
		var places := {"centre": region.center, "warp": Vector2(region.warp_pos.x, region.warp_pos.z)}
		for place: String in places:
			var at: Vector2 = places[place]
			for mark: String in ["town", "lake", "far citadel"]:
				var seen := _share_seen(Vector3(at.x, Layout.get_ground_height(at.x, at.y) + 0.95, at.y), _landmark(mark))
				check(seen <= 0.1, "%s %s is enclosed: %d%% of the %s in sight" % [id, place, roundi(seen * 100.0), mark])


## At least seven tenths of each landmark must show, as the camera rig puts the eye.
func _check_view(label: String, home: Vector3, marks: Array[String]) -> void:
	for mark in marks:
		var targets := _landmark(mark)
		var way := ((targets[0] + targets[-1]) * 0.5 - home) * Vector3(1, 0, 1)
		way = way.normalized()
		var eyes := {"first person": home + Vector3.UP * 0.95,
			"over the shoulder": home + Vector3.UP * 1.88 + way.cross(Vector3.UP) * 0.56 - way * 3.16}
		for eye: String in eyes:
			var seen := _share_seen(eyes[eye], targets)
			check(seen >= 0.7, "%s from %s: %d%% of the %s in sight" % [eye, label, roundi(seen * 100.0), mark])


func _landmark(mark: String) -> Array[Vector3]:
	var targets: Array[Vector3] = []
	match mark:
		"town":
			for house in horizon._houses:
				targets.append(Vector3(house.x, horizon.surface(house.x, house.y) + 4.0, house.y))
		"lake":
			for k in 24:
				var wide := Horizon.LAKE_WIDE * (0.8 if k % 2 == 0 else 0.4)
				targets.append(Horizon.LAKE + Vector3(cos(k * TAU / 24.0), 0.0, sin(k * TAU / 24.0)) * wide)
		"far citadel":
			for k in 12:
				targets.append(Horizon.CITADEL_AT + Vector3(k % 3 * 7.0 - 7.0, 4.0 + k * 2.0, 7.0 - k % 3 * 7.0))
	return targets


func _share_seen(eye: Vector3, targets: Array[Vector3]) -> float:
	var seen := 0
	for target in targets:
		seen += int(_is_in_sight(eye, target))
	return float(seen) / targets.size()


## Follows the line in small steps, past the island and what stands on it, the far land and
## its trees.
func _is_in_sight(eye: Vector3, target: Vector3) -> bool:
	var far := eye.distance_to(target)
	var way := (target - eye) / far
	var along := 0.1
	# The far citadel's own walls are up to 9 m in front of the points looked for.
	while along < far - 9.0:
		var at := eye + way * along
		if maxf(absf(at.x), absf(at.z)) < Layout.HALF and Layout.edge_distance(at.x, at.z) > -0.4 \
				and world.is_solid_bolt_obstacle(at):
			return false
		var land := horizon.surface(at.x, at.z)
		if not is_nan(land) and land > at.y:
			return false
		along += 0.1 if along < 75.0 else 0.8
	for crown in _crowns():
		if crown.grow(-0.15 * crown.size.x).intersects_segment(eye, target) != null:
			return false
	var flat := Vector2(way.x, way.z)
	for tree in horizon._trees:
		var past := Vector2(tree.x - eye.x, tree.z - eye.z).dot(flat) / flat.length_squared()
		var at := eye + way * past
		if past > 0.0 and past < far and at.y < tree.w and Vector2(at.x - tree.x, at.z - tree.z).length() < 2.5:
			return false
	return true


## The leafy upper part of every tree in the regions, a little drawn in at the corners.
func _crowns() -> Array[AABB]:
	if _leaves.is_empty():
		var sizes := {}
		for tree in world.trees:
			var kind: String = tree[0]
			if not sizes.has(kind):
				var box := AABB()
				for part in world._model(kind):
					var own: AABB = part.xf * part.mesh.get_aabb()
					box = own if box.size == Vector3.ZERO else box.merge(own)
				sizes[kind] = box.size
			var full: Vector3 = sizes[kind] * tree[2]
			var wide := minf(full.x, full.z)
			var at: Vector2 = tree[1]
			_leaves.append(AABB(Vector3(at.x - wide * 0.5, Layout.terrain_height(at.x, at.y) + full.y * 0.35, at.y - wide * 0.5),
				Vector3(wide, full.y * 0.65, wide)))
	return _leaves


## The land beyond must not come between the diorama's camera and the wizard, whichever way
## it is turned.
func _check_far_land() -> void:
	title("diorama")
	var hidden: Array[String] = []
	for region in Layout.REGIONS:
		for spot: Vector2 in [region.center, Vector2(region.warp_pos.x, region.warp_pos.z)]:
			var at := Vector3(spot.x, Layout.get_ground_height(spot.x, spot.y) + 0.8, spot.y)
			for quarter in 4:
				var way := Basis(Vector3.UP, PI * 0.25 + quarter * PI * 0.5) * Basis(Vector3.RIGHT, deg_to_rad(-30.0))
				for k in range(1, 72):
					var ray := at + way.z * k * 0.5
					var land := horizon.surface(ray.x, ray.z)
					# Close to the northern cliff the basin's own rim is in the way, as it always was.
					if not is_nan(land) and land > ray.y and Layout.edge_distance(ray.x, ray.z) < -0.7:
						hidden.append("the far land hides %s from quarter %d" % [spot, quarter])
						break
	check_none(hidden, "the far land never hides the wizard from the diorama")


# Walking

func _flood(from: Vector2, shut := Rect2()) -> void:
	var start := Vector2i((from / PACE).round())
	var queue: Array[Vector2i] = [start]
	var heights := {start: _ground(start)}
	reached[start] = true
	while not queue.is_empty():
		var cell: Vector2i = queue.pop_back()
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := cell + way
			if reached.has(next) or shut.has_point(Vector2(next) * PACE) or world.is_blocked(next.x * PACE, next.y * PACE, BODY):
				continue
			var y := _ground(next)
			if absf(y - heights[cell]) > STEP_UP:
				continue
			reached[next] = true
			heights[next] = y
			queue.append(next)


func _ground(cell: Vector2i) -> float:
	return Layout.get_ground_height(cell.x * PACE, cell.y * PACE)


func is_reached(at: Vector2) -> bool:
	return _is_near_reach(at, PACE)


func _is_near_reach(at: Vector2, within: float) -> bool:
	var span := ceili(within / PACE)
	var middle := Vector2i((at / PACE).round())
	for j in range(-span, span + 1):
		for i in range(-span, span + 1):
			var cell := middle + Vector2i(i, j)
			if reached.has(cell) and (Vector2(cell) * PACE).distance_to(at) <= within:
				return true
	return false


func _placed(id: String, kind: String) -> Vector2:
	for piece: Array in Regions.DRESSING[id]:
		if piece[0] == kind:
			return Vector2(piece[1], piece[2])
	return Vector2(INF, INF)


# Notes

func title(text: String) -> void:
	print("\n", text)


func note(text: String) -> void:
	print("  ..  ", text)


func check(passed: bool, text: String) -> void:
	print("  ok  " if passed else "FAIL  ", text)
	failures += int(not passed)


## For checks made many times over: only a failure is worth a line.
func check_quiet(passed: bool, text: String) -> void:
	if not passed:
		check(false, text)


func check_none(wrong: Array[String], text: String) -> void:
	check(wrong.is_empty(), text)
	for line in wrong.slice(0, 25):
		print("        ", line)
