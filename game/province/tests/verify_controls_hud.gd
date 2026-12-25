extends SceneTree
## Plays the province's wizard, camera and overlay tick by tick, without a window.
## Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
##
##   godot --headless --path game --script res://province/tests/verify_controls_hud.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Data := preload("res://province/scripts/province_data.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Water := preload("res://province/scripts/province_water.gd")
const Player := preload("res://province/scripts/province_player.gd")
const ProvinceCamera := preload("res://province/scripts/province_camera.gd")
const Hud := preload("res://province/scripts/province_hud.gd")

const DT := 1.0 / 60.0
const WINDOW := Vector2i(1440, 810)
const UP := Vector2(0, -1)
const COMPASS: Array[Vector2] = [Vector2.UP, Vector2.RIGHT, Vector2.DOWN, Vector2.LEFT]
## Side of a step in the walking flood fill.
const PACE := 2.0

var terrain: Terrain
var water: Water
var player: Player
var camera: ProvinceCamera
var hud: Hud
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
	root.size = WINDOW
	terrain = Terrain.new()
	water = Water.new()
	player = Player.new()
	camera = ProvinceCamera.new()
	hud = Hud.new()
	for node: Node in [terrain, water, player, camera, hud]:
		root.add_child(node)
	var start: Dictionary = Data.WARPS[0]
	player.setup(terrain, start.pos, start.yaw, Data.BRIDGES)
	var began := Time.get_ticks_msec()
	hud.setup(terrain)
	note("map baked in %d ms" % (Time.get_ticks_msec() - began))
	await process_frame

	_headings()
	_aiming()
	_clicking()
	_bridges()
	_edges()
	_warps()
	_pointer()
	_poses()
	_wandering()
	await _overlay()
	await _reveal()

	title("engine")
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 12):
		note(line)
	print("\n%s" % ("ALL OK" if failed == 0 else "%d FAILED" % failed))
	for node: Node in [terrain, water, player, camera, hud]:
		node.free()
	quit(1 if failed > 0 else 0)


## One tick of the whole scene, the way the main loop runs it.
func tick(move := Vector2.ZERO, sprint := false, aim := Vector3.INF, cast := false) -> Dictionary:
	var spot := aim if aim.is_finite() else player.ground_pos + player.facing * 4.0
	var result := player.step_player(DT, move, sprint, spot, cast)
	var at := player.visual_position()
	camera.follow_target(at, DT)
	terrain.update_streaming(at)
	water.update_streaming(at)
	hud.refresh(DT, player, camera, terrain)
	return result


func place(x: float, z: float) -> void:
	player.teleport_to(Vector3(x, 0, z), 0.0)
	camera.jump_to(player.visual_position())
	terrain.update_streaming(player.visual_position())


func flat(p: Vector3) -> Vector2:
	return Vector2(p.x, p.z)


func _headings() -> void:
	title("moving with the screen")
	camera.reset_view()
	var headings: Array[Vector2] = []
	var worst := 1.0
	for turn in 4:
		for input: Vector2 in COMPASS:
			place(0, 18)
			camera.follow_target(player.visual_position(), DT)
			var before := camera.camera.unproject_position(player.visual_position())
			var from := flat(player.ground_pos)
			for k in 30:
				player.step_player(DT, camera.world_move_from_input(input), false, Vector3.ZERO, false)
			var shift := camera.camera.unproject_position(player.visual_position()) - before
			worst = minf(worst, shift.normalized().dot(input))
			if input == UP:
				headings.append((flat(player.ground_pos) - from).normalized())
		camera.rotate_step(1)
		check(not camera.is_settled(), "E starts a turn")
		for k in 16:
			camera.follow_target(player.visual_position(), DT)
		if not camera.is_settled() or camera.yaw_index != (turn + 1) % 4:
			check(false, "the turn ends on the next heading within 0.27 s")
	check(worst > 0.999, "WASD follows the screen's axes at all 4 headings (worst dot %.5f)" % worst)
	var distinct := {}
	for heading in headings:
		distinct[Vector2i(heading.round())] = true
	check(distinct.size() == 4, "W leads 4 different ways: %s" % str(distinct.keys()))
	camera.rotate_step(-1)
	check(camera.yaw_index == 3, "Q turns back from the first heading to the last")
	camera.reset_view()

	var paces: Array[float] = []
	for sprint: bool in [false, true]:
		place(0, 18)
		for k in 20:
			tick(UP, sprint)
		var from := flat(player.ground_pos)
		for k in 60:
			tick(UP, sprint)
		paces.append(from.distance_to(flat(player.ground_pos)))
	check(absf(paces[0] - 3.4) < 0.02 and absf(paces[1] - 6.8) < 0.02, "walks %.2f m/s, sprints %.2f m/s" % paces)

	var names: Array[String] = []
	var good := true
	for idx in 3:
		camera.set_zoom_preset(idx)
		for k in 20:
			camera.follow_target(player.visual_position(), DT)
		good = good and is_equal_approx(camera.camera.size, ProvinceCamera.ZOOM_SIZES[idx])
		names.append(camera.get_preset_name())
	check(good and names == ["Close", "Explore", "Tactical"], "zooms reach 11, 18 and 32 m: %s" % ", ".join(names))
	camera.reset_view()


func _aiming() -> void:
	title("aiming apart from walking")
	place(0, 18)
	for k in 30:
		tick(UP)
	check(player.facing.dot(Vector3.FORWARD) > 0.99, "a plain walk faces the way it goes")
	var from := player.ground_pos
	var shot := tick(UP, false, player.ground_pos + Vector3(10, 0, 0), true)
	check(shot.fired and shot.dir.dot(Vector3.RIGHT) > 0.99, "walking north, a bolt flies east (dot %.4f)" % shot.dir.dot(Vector3.RIGHT))
	check(shot.origin.distance_to(player.ground_pos) < 2.0 and shot.origin.y > player.ground_pos.y + 0.4,
			"it leaves the staff's crystal, %.2f m up" % (shot.origin.y - player.ground_pos.y))
	var ticks := 1
	while player.facing.dot(Vector3.RIGHT) < 0.95 and ticks < 60:
		tick(UP, false, player.ground_pos + Vector3(10, 0, 0))
		ticks += 1
	check(ticks <= 8, "the wizard has turned to the aim %.0f ms later" % (ticks * DT * 1000.0))
	check(player.ground_pos.z < from.z and absf(player.ground_pos.x - from.x) < 0.01, "and still walks straight north")
	var refused := tick(UP, false, player.ground_pos + Vector3(10, 0, 0), true)
	check(not refused.fired, "a second cast waits for the cooldown")
	for k in 40:
		tick(UP, false, player.ground_pos + Vector3(10, 0, 0))
	check(player.cast_timer == 0.0 and player.facing.dot(Vector3.FORWARD) > 0.99, "after the cast the wizard faces the walk again")

	# Backing away south while firing north.
	var shots := 0
	var straight := 1.0
	place(0, 10)
	for k in 60:
		var bolt := tick(Vector2.DOWN, false, player.ground_pos + Vector3(0, 0, -8), true)
		if bolt.fired:
			shots += 1
			straight = minf(straight, bolt.dir.dot(Vector3.FORWARD))
	check(shots == 3 and straight > 0.99 and player.facing.dot(Vector3.FORWARD) > 0.98 and player.ground_pos.z > 13.0,
			"kiting south fires north %d times in a second and keeps facing north" % shots)

	place(0, 18)
	player.aim_active = true
	for k in 30:
		tick(UP, false, player.ground_pos + Vector3(-5, 0, 0))
	check(player.facing.dot(Vector3.LEFT) > 0.98, "aim_active holds the aim without casting")
	player.aim_active = false

	var aim := Vector3(5, 10, 14)
	tick(Vector2.ZERO, false, aim)
	check(player.aim_reticle.visible and flat(player.aim_reticle.position).distance_to(flat(aim)) < 0.05
			and absf(player.aim_reticle.position.y - 10.07) < 0.02, "the reticle lies on the ground at the aim")


func _clicking() -> void:
	title("click-to-move")
	check(player.get_control_mode_name() == "WASD + Mouse Aim", "starts in WASD + Mouse Aim")
	check(player.toggle_control_mode() == "Click-to-Move", "M switches to Click-to-Move")
	place(0, 18)
	var goal := Vector3(9, 10, 6)
	player.set_move_target(goal)
	tick()
	check(player.waypoint_ring.visible and player.has_move_target and not player.aim_reticle.visible,
			"a click shows the waypoint and hides the reticle")
	check(hud.minimap.waypoint.is_finite(), "and marks the minimap")
	check(player.waypoint_ring.material_override.albedo_color == Color("ffc828"), "the waypoint is amber")
	var ticks := 0
	while player.has_move_target and ticks < 600:
		tick()
		ticks += 1
	check(flat(player.ground_pos).distance_to(flat(goal)) <= 0.25, "walks there in %.1f s and stops %.2f m off" % [
			ticks * DT, flat(player.ground_pos).distance_to(flat(goal))])
	check(not player.waypoint_ring.visible and player.velocity == Vector2.ZERO and not hud.minimap.waypoint.is_finite(),
			"the waypoint clears on arrival")

	player.set_move_target(Vector3(-12, 10, 20))
	var brisk := 0.0
	for k in 20:
		tick(Vector2.ZERO, true)
		brisk = maxf(brisk, player.velocity.length())
	check(is_equal_approx(brisk, 6.8), "Shift sprints there")
	var bolt := tick(Vector2.ZERO, false, player.ground_pos + Vector3(0, 0, -9), true)
	check(bolt.fired and bolt.dir.dot(Vector3.FORWARD) > 0.99 and player.has_move_target and player.aim_reticle.visible,
			"casting mid-walk fires at the cursor and walks on")
	tick(Vector2.RIGHT)
	check(not player.has_move_target and not player.waypoint_ring.visible, "WASD drops the waypoint the same tick")
	for k in 15:
		tick(Vector2.RIGHT)
	check(player.velocity.normalized().dot(Vector2.RIGHT) > 0.999, "and takes over, even from a sprint the other way, in 0.27 s")

	# A spot in the middle of the river can't be reached.
	place(38, -34)
	player.set_move_target(Vector3(56, 0, -34))
	ticks = 0
	while player.has_move_target and ticks < 900:
		tick()
		ticks += 1
	check(not player.has_move_target and player.is_walkable(player.ground_pos.x, player.ground_pos.z),
			"gives up at the bank of a river it can't cross, after %.1f s" % (ticks * DT))
	check(player.toggle_control_mode() == "WASD + Mouse Aim", "M switches back")


func _bridges() -> void:
	title("bridges")
	var bridge: Dictionary = Data.BRIDGES.filter(func(b: Dictionary) -> bool: return b.id == "east_citadel_bridge")[0]
	check(Terrain.is_in_deep_water(bridge.center.x, bridge.center.z), "the river under %s is deep" % bridge.id)
	place(80, -12)
	var high := -INF
	var jolt := 0.0
	var off := 0.0
	var over_water := 0
	var stalls := 0
	var ticks := 0
	while player.ground_pos.x > 44.0 and ticks < 1200:
		var before := player.ground_pos
		tick(Vector2.LEFT)
		ticks += 1
		var at := player.ground_pos
		jolt = maxf(jolt, absf(at.y - before.y))
		stalls += int(at.x >= before.x)
		var deck := Player.sample_bridge_deck(at.x, at.z, Data.BRIDGES)
		if not deck.is_empty():
			high = maxf(high, at.y)
			off = maxf(off, absf(at.y - (8.2 + 1.35 * cos((at.x - 62.0) / 12.0 * PI * 0.5))))
			over_water += int(Terrain.is_in_deep_water(at.x, at.z))
	check(player.ground_pos.x <= 44.0 and stalls == 0, "crosses it in %.1f s without a stall" % (ticks * DT))
	check(absf(high - 9.55) < 0.01 and off < 0.001, "climbs to y %.2f, %.2f m over the ends, on the arch all the way" % [high, high - 8.2])
	check(jolt < 0.05 and over_water > 100, "rises or drops at most %.3f m a tick, %d ticks over deep water" % [jolt, over_water])

	var crossed := 0
	for b in Data.BRIDGES:
		var ends := Data.bridge_ends(b)
		for way: Array in [[ends[0], ends[1]], [ends[1], ends[0]]]:
			var dir := flat(way[1] - way[0]).normalized()
			place(way[0].x - dir.x * 2.0, way[0].z - dir.y * 2.0)
			for k in 300:
				tick(dir, true)
				if flat(player.ground_pos).distance_to(flat(way[0])) > 25.0:
					crossed += 1
					break
	check(crossed == 8, "%d of 8 crossings of the four bridges at a sprint" % crossed)

	var widest := 0.0
	for side: float in [-1.0, 1.0]:
		for slant: float in [0.0, 1.0]:
			place(62, -12)
			for k in 90:
				tick(Vector2(slant, side).normalized(), true)
				var deck := Player.sample_bridge_deck(player.ground_pos.x, player.ground_pos.z, Data.BRIDGES)
				if not deck.is_empty():
					widest = maxf(widest, absf(deck.across))
	check(widest > 1.5 and widest <= 2.05, "the parapets hold at %.2f m from the middle" % widest)


func _edges() -> void:
	title("banks and cliffs")
	var wet := 0
	var deepest := 0.0
	var stuck := 0
	var stopped := 0
	var tried := 0
	for spot: Vector2 in [Vector2(44, -26), Vector2(80, 4), Vector2(-76, 30), Vector2(-40, 26), Vector2(20, -80), Vector2(86, 40)]:
		var here := Vector2(spot)
		# Head for the nearest river, straight on.
		var toward := _downhill_to_river(here)
		place(here.x, here.y)
		tried += 1
		for k in 600:
			tick(toward)
			var at := player.ground_pos
			wet += int(Terrain.is_in_deep_water(at.x, at.z))
			if Relief.sample(Relief.shore, at.x, at.z) < Relief.SHORE_REACH:
				deepest = maxf(deepest, Relief.river_level(at.z) - at.y)
			toward = _downhill_to_river(flat(at)) if k < 400 else toward
		stopped += int(player.velocity.length() < 0.6)
		var from := flat(player.ground_pos)
		for k in 60:
			tick(-toward)
		stuck += int(from.distance_to(flat(player.ground_pos)) < 1.5)
	check(wet == 0 and deepest <= 0.5, "%d pushes into the river end on the bank, %.2f m deep at most" % [tried, deepest])
	check(stopped == tried, "%d of %d come to rest there" % [stopped, tried])
	check(stuck == 0, "and every one can turn round and leave")

	var safe := 0
	for spot: Vector2 in [Vector2(56, -34), Vector2(44, -34), Vector2(62, -9.7), Vector2(42, 68)]:
		place(spot.x, spot.y)
		safe += int(player.is_walkable(player.ground_pos.x, player.ground_pos.z))
	check(safe == 4, "warping into water, a cliff or a parapet lands on open ground beside it")

	var furthest := 0.0
	var steepest := 0.0
	for from: String in ["fallen_monolith", "plumwood_camp", "west_tithe", "sunken_mine", "astral_spire", "arcane_collegium"]:
		var c: Vector2 = Data.get_poi(from).center
		var out := c.normalized() if absf(c.x) > 40.0 else Vector2.DOWN
		place(c.x, c.y)
		for k in 1200:
			tick(out, true)
			var at := player.ground_pos
			furthest = maxf(furthest, maxf(absf(at.x), absf(at.z)))
			steepest = maxf(steepest, rad_to_deg(acos(clampf(player.ground_normal.y, -1.0, 1.0))))
	check(furthest < 314.0, "the cliffs stop every run outward, %.0f m short of the edge" % (Data.HALF - furthest))
	check(steepest <= 42.5, "never stands on more than %.1f degrees" % steepest)


## The way toward deeper water, from the distance to the shore.
func _downhill_to_river(p: Vector2) -> Vector2:
	var pull := Vector2(Relief.sample(Relief.shore, p.x + 2.0, p.y) - Relief.sample(Relief.shore, p.x - 2.0, p.y),
			Relief.sample(Relief.shore, p.x, p.y + 2.0) - Relief.sample(Relief.shore, p.x, p.y - 2.0))
	return -pull.normalized()


func _warps() -> void:
	title("warps")
	var expected := {"sanctuary_overlook": "COMMON", "grand_citadel": "EPIC", "gnarled_jungle": "LEGENDARY",
		"waterfall_sanctum": "UNCOMMON", "stilt_coven": "RARE", "arcane_collegium": "EPIC"}
	var landed := 0
	var named := 0
	var turned := 0
	var shown: Array[String] = []
	for warp in Data.WARPS:
		player.teleport_to(warp.pos, warp.yaw)
		var look := Vector3(-sin(warp.yaw), 0.0, -cos(warp.yaw))
		turned += int(player.facing.dot(look) > 0.999)
		camera.reset_view()
		camera.jump_to(player.visual_position())
		tick()
		var at := player.ground_pos
		if absf(at.y - Terrain.sample_height(at.x, at.z)) < 0.01 and absf(at.y - warp.pos.y) < 0.05 and player.is_walkable(at.x, at.z):
			landed += 1
		var poi := Data.get_poi(warp.id)
		if hud.banner_name.text == String(poi.name).to_upper() and hud.banner_risk.text == expected[warp.id] \
				and hud.banner_risk.get_theme_color("font_color") == Hud.RISK_COLORS[poi.risk]:
			named += 1
		shown.append("%s (%s)" % [hud.banner_name.text, hud.banner_risk.text])
	check(landed == 6 and expected.size() == 6, "%d of 6 warps land on open ground" % landed)
	check(turned == 6, "%d of 6 face the way ProvinceData says" % turned)
	check(named == 6, "%d of 6 name the place and its risk" % named)
	for line in shown:
		note(line)
	for k in 30:
		tick()
	check(is_equal_approx(hud.banner.modulate.a, 1.0) and hud.banner_name.get_theme_color("font_color") != Hud.IVORY, "the name lights up on arrival")
	for k in 90:
		tick()
	check(hud.banner_name.get_theme_color("font_color").is_equal_approx(Hud.IVORY), "then settles")
	place(-60, -290)
	for k in 30:
		tick()
	check(hud.banner.modulate.a == 0.0, "and fades out in the wilds")


## Points on screen must land on the ground right under them.
func _pointer() -> void:
	title("pointing at the ground")
	var worst_flat := 0.0
	var good := 0
	var total := 0
	var misses: Array[float] = []
	var slowest := 0
	var spent := 0
	var hidden := 0
	var flanks := 0
	for spot: Array in [["courtyard", 0, 18], ["bridge", 62, -12], ["bridge foot", 78, -12], ["quarry road", -130, 28],
			["falls", 108, -182], ["pools", 190, 48], ["jungle edge", -206, -196]]:
		place(spot[1], spot[2])
		for turn in 4:
			camera.follow_target(player.visual_position(), 1.0)
			camera.jump_to(player.visual_position())
			for px in range(1, 8):
				for py in range(1, 8):
					var at := Vector2(root.size) * Vector2(px, py) / 8.0
					var began := Time.get_ticks_usec()
					var hit := camera.screen_to_world(at, player.ground_pos.y, player.ground_height)
					var took := Time.get_ticks_usec() - began
					spent += took
					slowest = maxi(slowest, took)
					hidden += int(_is_hidden(hit))
					var miss := camera.camera.unproject_position(hit).distance_to(at) * camera.camera.size / root.size.y
					total += 1
					# A ray into the side of a bridge ends at the deck's edge above it.
					if miss >= 0.25 and _on_deck_edge(hit):
						flanks += 1
						continue
					good += int(miss < 0.25)
					misses.append(miss)
					if spot[0] == "courtyard" and flat(hit).length() < 40.0:
						worst_flat = maxf(worst_flat, miss)
			camera.rotate_step(1)
	misses.sort()
	check(worst_flat < 0.01, "on level ground the aim is off by %.4f m at most" % worst_flat)
	check(good == total - flanks, "over hills, banks and bridges %d of %d points land within 0.25 m" % [good, total - flanks])
	check(hidden == 0, "and none behind a ridge or bridge that hides it (%d)" % hidden)
	note("%d more point at the side of a bridge and land on the edge of its deck" % flanks)
	note("half are within %.4f m, 95%% within %.3f m, the worst is %.2f m off" % [
			misses[misses.size() / 2], misses[int(misses.size() * 0.95)], misses[-1]])
	note("%.3f ms a call, %.2f ms at worst" % [spent / 1000.0 / total, slowest / 1000.0])
	camera.reset_view()

	place(62, -12)
	camera.jump_to(player.visual_position())
	var deck := Vector3(66, 0, -11)
	deck.y = player.ground_height(deck.x, deck.z)
	var found := camera.screen_to_world(camera.camera.unproject_position(deck), player.ground_pos.y, player.ground_height)
	check(found.distance_to(deck) < 0.05, "a point on the bridge deck is found on the deck, not in the river (%.3f m off)" % found.distance_to(deck))


func _on_deck_edge(spot: Vector3) -> bool:
	var deck := Player.sample_bridge_deck(spot.x, spot.z, Data.BRIDGES)
	return not deck.is_empty() and (absf(deck.across) > Player.DECK_SIDE - 0.1 or absf(deck.along) > Player.DECK_HALF - 0.1)


## Whether higher ground stands between the camera and a spot.
func _is_hidden(spot: Vector3) -> bool:
	var back := camera.camera.global_basis.z
	for i in range(2, 120):
		var at := spot + back * i * 0.5
		if player.ground_height(at.x, at.z) > at.y + 0.1:
			return true
	return false


func _poses() -> void:
	title("poses")
	place(0, 18)
	var clips := player.wizard.anim_player
	tick()
	for k in 5:
		tick()
	var seen: Array[String] = [clips.assigned_animation]
	for k in 10:
		tick(UP)
	seen.append(clips.assigned_animation)
	tick(UP, false, Vector3(0, 10, 0), true)
	seen.append(clips.assigned_animation)
	check(seen == ["Idle", "Walk", "Cast"], "stands, walks and casts with %s" % ", ".join(seen))
	check(clips.callback_mode_process == AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL and player.pose_fps == 15, "poses are stepped by hand at 15 a second")
	var foot := player.wizard.skeleton.find_bone("Foot_L")
	var steps := {}
	for k in 20:
		tick(UP)
		steps[player.wizard.skeleton.get_bone_pose_position(foot).snappedf(0.001)] = true
	check(steps.size() > 3 and player.cast_timer > 0.0, "the feet keep walking under a cast (%d poses)" % steps.size())
	check([player.cycle_pose_rate(), player.cycle_pose_rate(), player.cycle_pose_rate()] == [60, 12, 15], "T cycles 60, 12, 15")
	var light := player.crystal_light
	check(is_equal_approx(light.light_energy, 1.2) and is_equal_approx(light.omni_range, 4.0) and not light.shadow_enabled
			and light.position.distance_to(player.crystal_world_position()) < 0.001, "the crystal light rides the staff and casts no shadow")
	var shaded := 0
	for node: MeshInstance3D in player.find_children("*", "MeshInstance3D", true, false):
		for i in node.mesh.get_surface_count():
			var m := node.get_active_material(i)
			if m == null or (m is StandardMaterial3D and m.shading_mode != BaseMaterial3D.SHADING_MODE_UNSHADED):
				shaded += 1
	check(shaded == 0, "no shaded StandardMaterial3D or bare surface on the wizard (%d)" % shaded)
	check(player.aim_reticle.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			and player.waypoint_ring.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, "the rings cast no shadows")


## Long random runs, and a flood fill with the player's own rules.
func _wandering() -> void:
	title("wandering")
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var trapped := 0
	var illegal := 0
	var jolt := 0.0
	var ticks := 0
	var spent := 0
	for poi in Data.POIS:
		place(poi.center.x, poi.center.y)
		for leg in 12:
			var way := Vector2.from_angle(rng.randf() * TAU)
			for k in 100:
				var before := player.ground_pos
				var began := Time.get_ticks_usec()
				player.step_player(DT, way, true, Vector3.ZERO, false)
				spent += Time.get_ticks_usec() - began
				ticks += 1
				var at := player.ground_pos
				illegal += int(not player.is_walkable(at.x, at.z))
				# How far the ground jumps beyond a 42 degree climb.
				jolt = maxf(jolt, absf(at.y - before.y) - 0.901 * flat(at).distance_to(flat(before)))
		var free := false
		for turn in 8:
			var from := flat(player.ground_pos)
			for k in 20:
				player.step_player(DT, Vector2.from_angle(turn * TAU / 8.0), false, Vector3.ZERO, false)
			free = free or from.distance_to(flat(player.ground_pos)) > 0.8
		trapped += int(not free)
	check(illegal == 0, "%d ticks of random sprinting never leave walkable ground" % ticks)
	check(trapped == 0, "and never end in a trap")
	check(jolt < 0.16, "the ground never jumps under the wizard (worst %.3f m)" % maxf(jolt, 0.0))
	note("%.2f ms a tick for the player" % (spent / 1000.0 / ticks))

	var reached := _flood()
	var lost: Array[String] = []
	for poi in Data.POIS:
		if not reached.has(Vector2i((poi.center / PACE).round())):
			lost.append(poi.id)
	for stone in Data.WAYSTONES:
		if not reached.has(Vector2i((flat(stone.pos) / PACE).round())):
			lost.append(stone.id)
	check(lost.is_empty(), "all 20 POIs and 5 waystones can be walked to under the player's rules %s" % ("" if lost.is_empty() else str(lost)))


func _flood() -> Dictionary:
	var start := Vector2i((Data.get_poi(Data.DEFAULT_SPAWN).center / PACE).round())
	var reached := {start: true}
	var queue: Array[Vector2i] = [start]
	while not queue.is_empty():
		var here: Vector2i = queue.pop_back()
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := here + way
			if reached.has(next) or maxi(absi(next.x), absi(next.y)) * PACE > Data.HALF:
				continue
			var between := (Vector2(here) + Vector2(next)) * 0.5 * PACE
			if player.is_walkable(between.x, between.y) and player.is_walkable(next.x * PACE, next.y * PACE):
				reached[next] = true
				queue.append(next)
	return reached


func _overlay() -> void:
	title("overlay")
	var map := hud.minimap_image
	check(map.get_size() == Vector2i(160, 160) and Vector2i(hud.minimap_texture.get_size()) == Vector2i(160, 160), "the minimap bakes at %s" % map.get_size())
	check(hud.minimap.size == Vector2(192, 192), "inside a frame of %s" % hud.minimap.size)
	var pois := 0
	for poi in Data.POIS:
		pois += int(_pixel(poi.center).is_equal_approx(_bytes(Hud.RISK_COLORS[poi.risk])))
	check(pois == 20, "%d of 20 places are marked in their risk's colour" % pois)
	var stones := 0
	for stone in Data.WAYSTONES:
		stones += int(_pixel(flat(stone.pos)).is_equal_approx(_bytes(Hud.WAYSTONE)))
	check(stones == 5, "%d of 5 waystones are cyan" % stones)
	var bars := 0
	for bridge in Data.BRIDGES:
		bars += int(_pixel(flat(bridge.center)).is_equal_approx(_bytes(Hud.BRIDGE)))
	check(bars == 4, "%d of 4 bridges are drawn" % bars)
	var lake := _pixel(Vector2(42, 68))
	check(lake.b > 0.9 and lake.r < 0.5 and _pixel(Vector2(124, 206)).b > 0.9, "lake and lagoon are bright cobalt")
	var road := _pixel(Vector2(122, -66))
	check(road.get_luminance() > _pixel(Vector2(122, -40)).get_luminance() + 0.1, "roads stand out from the land")

	player.teleport_to(Vector3(0, 0, 18), 0.0)
	tick()
	check(hud.minimap.spot.is_equal_approx(Vector2(80, 84.5)) and is_equal_approx(hud.minimap.heading, -PI / 2), "the arrow sits at %s and points north" % hud.minimap.spot)
	check(hud._values.at.text == "0, 18" and hud._values.chunks.text == "49 awake", "live readout: %s and %s" % [hud._values.at.text, hud._values.chunks.text])
	var casts: Array[String] = [hud._values.cast.text]
	player.toggle_control_mode()
	tick()
	casts.append(hud._values.cast.text)
	check(casts == ["LMB / Z / Space", "RMB / Z / Space"] and hud._values.mode.text == "Click-to-Move", "the cast buttons follow the mode")
	player.toggle_control_mode()
	hud.set_resolution_name("480x270")
	check(hud._values.view.text == "480x270", "the view row takes a name")

	var tall := hud.panel.size
	check(not hud.toggle_panel() and hud.panel.size.y < tall.y * 0.4, "H folds the panel from %s to %s" % [tall, hud.panel.size])
	check(hud.toggle_panel() and hud.panel.size == tall, "and opens it again")
	for view: Vector2 in [Vector2(1920, 1080), Vector2(1440, 810), Vector2(1280, 720), Vector2(960, 540)]:
		hud.layout(view)
		var boxes: Array[Rect2] = [hud.panel.get_rect(), hud.banner.get_rect(), hud.minimap.get_rect()]
		var clear := true
		for i in 3:
			clear = clear and Rect2(Vector2.ZERO, view).encloses(boxes[i]) and not boxes[i].intersects(boxes[(i + 1) % 3])
			clear = clear and boxes[i].position == boxes[i].position.floor()
		check(clear, "nothing overlaps or leaves a %d x %d window" % [view.x, view.y])
	var widest := 0.0
	for poi in Data.POIS:
		hud.banner_name.text = String(poi.name).to_upper()
		widest = maxf(widest, hud.banner_name.get_minimum_size().x)
	check(widest <= Hud.BANNER_SIZE.x - 16.0, "the longest place name is %d px of %d" % [widest, Hud.BANNER_SIZE.x])
	var grabby := 0
	for node: Control in hud.find_children("*", "Control", true, false):
		grabby += int(node.mouse_filter != Control.MOUSE_FILTER_IGNORE)
	check(grabby == 0, "clicks pass through all of it (%d catch the mouse)" % grabby)
	await process_frame


func _pixel(at: Vector2) -> Color:
	return hud.minimap_image.get_pixelv(Vector2i(Hud.map_point(at.x, at.y)))


## The colour as 8 bits a channel keep it.
func _bytes(color: Color) -> Color:
	return Color8(color.r8, color.g8, color.b8)


func _reveal() -> void:
	title("reveal")
	var good := true
	for amount: float in [0.0, 0.5, 1.0, 0.0]:
		player.set_reveal(amount)
		hud.set_reveal(amount)
		tick()
		await process_frame
		var glow := Color("24c8ff").lerp(Color("68ffae"), amount)
		good = good and player.aim_reticle.material_override.albedo_color.is_equal_approx(glow)
		good = good and player.crystal_light.light_color.is_equal_approx(glow) and hud.minimap.accent.is_equal_approx(glow)
		good = good and is_equal_approx(hud.minimap.tint.a, 0.2 * amount) and is_equal_approx(player.wizard.reveal, amount)
		for m: ShaderMaterial in player.wizard.materials:
			good = good and is_equal_approx(m.get_shader_parameter("reveal"), amount)
	check(good, "0, 0.5, 1, 0 reaches the wizard, light, reticle and overlay")
