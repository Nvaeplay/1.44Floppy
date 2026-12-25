extends SceneTree
## Plays the finished province scene from start to Esc, without a window. Keys and mouse
## go in as real input events. Lines marked "ok" and "FAIL" are requirements; the rest are
## measurements.
##
##   godot --headless --path game --script res://province/tests/verify_province.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Data := preload("res://province/scripts/province_data.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Player := preload("res://province/scripts/province_player.gd")
const ProvinceCamera := preload("res://province/scripts/province_camera.gd")
const Skeletons := preload("res://province/scripts/province_skeletons.gd")
const FirstPerson := preload("res://province/scripts/province_fp_rig.gd")
const Main := preload("res://province/scripts/province_main.gd")

const SCENE := "res://province/province.tscn"
const DT := 1.0 / 60.0
const WINDOW := Vector2i(1440, 810)
const BIG_WINDOW := Vector2i(1920, 1080)
const NORTH := Vector2(0, -1)
const SOUTH := Vector2(0, 1)
const EAST := Vector2(1, 0)
const WEST := Vector2(-1, 0)
## Side of a step in the walking flood fill.
const PACE := 1.0

const EXPECTED := {
	"sanctuary_overlook": ["SANCTUARY OVERLOOK", "COMMON"],
	"grand_citadel": ["GRAND CITADEL", "EPIC"],
	"gnarled_jungle": ["GNARLED VIOLET JUNGLE", "LEGENDARY"],
	"waterfall_sanctum": ["WATERFALL SANCTUM", "UNCOMMON"],
	"stilt_coven": ["STILT-COVEN CAMP", "RARE"],
	"arcane_collegium": ["ARCANE COLLEGIUM", "EPIC"],
}

var main: Main
var player: Player
var watch := Watch.new()
var failed := 0
var leaving := false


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
	root.size = WINDOW
	await _startup()
	_project()
	_citadel()
	_boardwalks()
	await _casting()
	_clicking()
	_warps()
	_ways()
	await _resolution()
	_reveal()
	_keys()
	_cost()
	_skeletons()
	_goblins()
	_ambience()
	await _first_person()

	title("engine")
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 12):
		note(line)
	_leave()


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


# Playing

func tick(move := Vector2.ZERO, sprint := false, aim: Variant = null, cast := false) -> Dictionary:
	return main.step(DT, move, sprint, aim, cast)


func place(x: float, z: float) -> void:
	player.teleport_to(Vector3(x, 0, z), 0.0)
	main.iso_camera.reset_view()
	main.iso_camera.jump_to(player.visual_position())


func here() -> Vector2:
	return Vector2(player.ground_pos.x, player.ground_pos.z)


func send(event: InputEvent) -> void:
	Input.parse_input_event(event)
	Input.flush_buffered_events()


func hold(key: Key, down: bool) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = key
	event.keycode = key
	event.pressed = down
	send(event)


func tap(key: Key) -> void:
	hold(key, true)
	hold(key, false)


func point(at: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	event.global_position = at
	send(event)


func button(which: MouseButton, at: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = which
	event.position = at
	event.global_position = at
	event.pressed = down
	send(event)


## One tick the way the engine runs it, reading the keys and mouse.
func live() -> void:
	main._physics_process(DT)


## Where a spot in the world shows up in the window.
func in_window(spot: Vector3) -> Vector2:
	return main.iso_camera.camera.unproject_position(spot) * main.world_view.scale + main.world_view.position


func ground(x: float, z: float) -> Vector3:
	return Vector3(x, player.ground_height(x, z), z)


# Checks

func _startup() -> void:
	title("startup")
	var began := Time.get_ticks_msec()
	main = (load(SCENE) as PackedScene).instantiate() as Main
	check(main != null and main.name == "ProvinceMain" and main.get_class() == "Node", "province.tscn opens as ProvinceMain, a Node")
	root.add_child(main)
	main.set_physics_process(false)
	player = main.player
	note("built in %d ms" % (Time.get_ticks_msec() - began))
	await process_frame
	check(watch.lines.is_empty(), "without a word from the engine (%d seen)" % watch.lines.size())

	var start: Dictionary = Data.WARPS[0]
	check(start.id == "sanctuary_overlook" and here().distance_to(Vector2(start.pos.x, start.pos.z)) < 0.01,
			"the wizard stands at the Sanctuary Overlook, %s" % player.ground_pos)
	var awake := main.terrain.active_chunk_count()
	check(awake > 0 and awake <= 49, "%d chunks are awake" % awake)
	var stats := main.world.get_stats()
	check(stats.pois == 20 and stats.bridges == 4 and stats.waystones == 5 and stats.instance_total == 1342,
			"%d places, %d bridges, %d waystones and %d instances" % [stats.pois, stats.bridges, stats.waystones, stats.instance_total])
	check(stats.active_lights <= 10, "%d pooled lights are lit" % stats.active_lights)
	check(main.hud.banner_name.text == "SANCTUARY OVERLOOK", "the banner already says so")
	check(main.hud._values.view.text == "Native" and main.resolution_index == 0, "in Native resolution")
	check(player.obstacle_fn.is_valid() and player.deck_fn.is_valid(), "the wizard knows the walls and the boardwalks")

	var inside: Array[Node] = [main.terrain, main.water, main.world, player, main.iso_camera, main.bolts_root, main.moon, main.goblins, main.ambience]
	check(inside.all(func(n: Node) -> bool: return n.get_parent() == main.world_viewport) and main.bolts_root.name == "Bolts",
			"the world is all inside WorldViewport")
	check(main.hud.get_parent() == main and main.hud.get_index() > main.world_view.get_index()
			and main.get_node("Backdrop").color.is_equal_approx(Color("090518")), "the overlay lies over it and the backdrop under it")
	check(main.world_viewport.get_camera_3d() == main.iso_camera.camera, "the iso camera is the one in use")
	check(not main.world_view.stretch and not main.world_viewport.handle_input_locally
			and main.world_viewport.render_target_update_mode == SubViewport.UPDATE_ALWAYS, "the viewport is set up as asked")

	var env := main.environment
	check(env.background_mode == Environment.BG_SKY and env.ambient_light_source == Environment.AMBIENT_SOURCE_COLOR
			and is_equal_approx(env.ambient_light_energy, 0.52) and env.reflected_light_source == Environment.REFLECTION_SOURCE_DISABLED,
			"starfield sky, flat ambient light, no reflections")
	check(env.fog_enabled and env.fog_mode == Environment.FOG_MODE_EXPONENTIAL and is_equal_approx(env.fog_density, 0.0048)
			and is_equal_approx(env.fog_sky_affect, 0.35), "fog")
	check(env.tonemap_mode == Environment.TONE_MAPPER_ACES and env.glow_enabled and is_equal_approx(env.glow_intensity, 0.54)
			and is_equal_approx(env.glow_bloom, 0.17) and is_equal_approx(env.glow_hdr_threshold, 0.94), "ACES and glow")
	var moon := main.moon
	check(is_equal_approx(moon.light_energy, 0.96) and moon.shadow_enabled
			and moon.directional_shadow_mode == DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			and is_equal_approx(moon.directional_shadow_max_distance, 140.0)
			and moon.rotation_degrees.distance_to(Vector3(-48, -32, 0)) < 0.01, "the moon, with shadows out to 140 m")
	_colours(0.0, "ambient, fog and moonlight start cozy twilight violet and blue")


func _colours(amount: float, what: String) -> void:
	var env := main.environment
	check(env.ambient_light_color.is_equal_approx(Color("1e143b").lerp(Color("122b22"), amount))
			and env.fog_light_color.is_equal_approx(Color("0f0826").lerp(Color("071d16"), amount))
			and main.moon.light_color.is_equal_approx(Color("c8d4ff").lerp(Color("96f0d0"), amount)), what)


func _project() -> void:
	title("project settings")
	check(ProjectSettings.get_setting("application/run/main_scene") == SCENE, "the game starts with province.tscn")
	check(ProjectSettings.get_setting("display/window/size/viewport_width") == 1440
			and ProjectSettings.get_setting("display/window/size/viewport_height") == 810, "in a 1440 x 810 window")
	check(ProjectSettings.get_setting("display/window/stretch/mode") == "disabled", "without stretching")
	check(ProjectSettings.has_setting("shader_globals/sky_clock"), "the sky's clock is still a shader global")


## Walks one way until it stops or has gone `far` metres. Counts ticks on ground that is
## not open.
func _push(way: Vector2, far: float, sprint := false) -> Dictionary:
	var from := here()
	var bad := 0
	for k in 900:
		tick(way, sprint)
		var at := here()
		bad += int(main.world.is_blocked(at.x, at.y, Player.BODY_R))
		if player.velocity == Vector2.ZERO or (at - from).dot(way) >= far:
			break
	return {"went": (here() - from).dot(way), "aside": absf((here() - from).dot(way.orthogonal())), "bad": bad}


func _citadel() -> void:
	title("walls and gates")
	tap(KEY_F2)
	check(here().distance_to(Vector2(0, 18)) < 0.01 and main.hud.banner_name.text == "GRAND CITADEL", "F2 leads to the courtyard")
	var run := _push(NORTH, 30.0)
	check(run.went > 5.0 and run.went < 15.0 and run.bad == 0 and main.world.is_blocked(here().x, here().y - 0.4),
			"walking north ends at the Keep's steps, z %.2f" % here().y)

	# Head on into the middle of a wall from both sides, at a walk and at a sprint.
	var held := 0
	var nearest := INF
	for side: Vector2 in [NORTH, SOUTH, EAST, WEST]:
		for along: float in [-18.0, 18.0]:
			for out: float in [25.0, 40.0]:
				for sprint: bool in [false, true]:
					var spot := side * out + side.orthogonal() * along
					place(spot.x, spot.y)
					var way := side if out < 32.0 else -side
					run = _push(way, 15.0, sprint)
					var gap := absf(here().dot(side) - 32.0)
					nearest = minf(nearest, gap)
					held += int(run.bad == 0 and run.went < 7.0 and (here().dot(side) < 32.0) == (out < 32.0))
	check(held == 32, "%d of 32 runs at the curtain walls are stopped, %.2f m from the middle at the closest" % [held, nearest])

	var through := 0
	for side: Vector2 in [NORTH, SOUTH, EAST, WEST]:
		for way: Vector2 in [side, -side]:
			for sprint: bool in [false, true]:
				var spot := side * (24.0 if way == side else 41.0)
				place(spot.x, spot.y)
				run = _push(way, 17.0, sprint)
				through += int(run.went >= 17.0 and run.aside < 0.01 and run.bad == 0)
				if run.went < 17.0:
					note("stopped at %s going %s" % [here(), way])
	check(through == 16, "%d of 16 walks go straight through the four gatehouses" % through)

	# Off the middle too: the piers must not catch a shoulder.
	through = 0
	for side: Vector2 in [NORTH, SOUTH, EAST, WEST]:
		for along: float in [-2.0, 2.0]:
			var spot := side * 24.0 + side.orthogonal() * along
			place(spot.x, spot.y)
			through += int(_push(side, 17.0).went >= 17.0)
	check(through == 8, "%d of 8 walks 2 m off the middle do too" % through)


## Walks along a line of points on a deck.
func _along(route: Array[Vector2], shallow_below: float) -> Dictionary:
	place(route[0].x, route[0].y)
	var off := absf(player.ground_pos.y - main.world.deck_height_at(here().x, here().y))
	var over_water := 0
	var lost := 0
	var jolt := 0.0
	var ticks := 0
	for k in range(1, route.size()):
		while here().distance_to(route[k]) > 0.1 and ticks < 2400:
			var before := player.ground_pos.y
			tick((route[k] - here()).normalized())
			ticks += 1
			jolt = maxf(jolt, absf(player.ground_pos.y - before))
			var deck := main.world.deck_height_at(here().x, here().y)
			var under := Terrain.sample_height(here().x, here().y)
			if is_nan(deck):
				lost += 1
				continue
			off = maxf(off, absf(player.ground_pos.y - maxf(deck, under)))
			over_water += int(under < shallow_below)
	return {"there": here().distance_to(route[-1]) <= 0.1, "off": off, "over_water": over_water, "lost": lost, "jolt": jolt, "ticks": ticks}


func _boardwalks() -> void:
	title("boardwalks and pier")
	place(-196, 138)
	check(absf(player.ground_pos.y - main.world.deck_height_at(-196, 138)) < 0.001 and player.ground_pos.y > Terrain.sample_height(-196, 138) + 0.2,
			"on the Blightmire landing the wizard stands on the planks, %.2f m over the mud" % (player.ground_pos.y - Terrain.sample_height(-196, 138)))
	var walk := _along([Vector2(-196, 138), Vector2(-184, 138), Vector2(-196, 138), Vector2(-196, 176.8), Vector2(-178, 176.8)], Data.LEVEL_BOG)
	check(walk.there and walk.lost == 0 and walk.off < 0.001, "walks east, back, south and east again along them (%.4f m off at most)" % walk.off)
	check(walk.jolt < 0.1, "with no step over %.3f m" % walk.jolt)
	note("the boardwalks stand over mud above the bog's water; the pier is the one over water")

	place(143, 234)
	check(absf(player.ground_pos.y - main.world.deck_height_at(143, 234)) < 0.001, "stands on the pier's planks, y %.2f" % player.ground_pos.y)
	walk = _along([Vector2(143, 234), Vector2(119.6, 234), Vector2(143, 234)], Data.LEVEL_LAGOON)
	check(walk.there and walk.lost == 0 and walk.off < 0.001, "walks out to its end and back (%.4f m off at most)" % walk.off)
	check(walk.over_water > 60 and walk.jolt < 0.1, "%d ticks of that over the lagoon" % walk.over_water)

	# Leaving over the side is fine where it is shallow, never where it is deep.
	var wet := 0
	for x in range(120, 144, 2):
		for way: Vector2 in [NORTH, SOUTH]:
			place(x, 234)
			for k in 120:
				tick(way, true)
				var at := here()
				wet += int(is_nan(main.world.deck_height_at(at.x, at.y)) and Terrain.is_in_deep_water(at.x, at.y))
	check(wet == 0, "nobody walks off the pier into deep water (%d ticks)" % wet)

	var steepest := 0.0
	for edge: Vector2 in [Vector2(-190, 138), Vector2(142, 234)]:
		for k in range(-40, 41):
			place(edge.x, edge.y + k * 0.05)
			steepest = maxf(steepest, rad_to_deg(player.wizard.basis.y.angle_to(Vector3.UP)))
	check(steepest < 5.0, "the wizard stands up straight at the edge of the planks (%.1f degrees)" % steepest)


func _casting() -> void:
	title("walking one way, casting another")
	place(12, 26)
	var from := here()
	var shot := {}
	for k in 30:
		var got := tick(EAST, false, Vector3(player.ground_pos.x, 10, 32), k == 10)
		if got.fired:
			shot = got
	check(not shot.is_empty() and shot.dir.dot(Vector3.BACK) > 0.99, "walking east, a bolt flies south")
	check(here().x > from.x + 1.4 and absf(here().y - from.y) < 0.01, "without bending the walk")
	check(main.bolts_root.get_child_count() == 1 and main.bolts.size() == 1, "the bolt is under Bolts")
	var bolt := main.bolts[0]
	check(bolt.travelled > 1.0 and not bolt.bursting, "and has flown %.1f m" % bolt.travelled)
	var ticks := 0
	while not bolt.bursting and ticks < 120:
		tick()
		ticks += 1
	var ahead := bolt.position + bolt.dir * 0.1
	check(bolt.bursting and bolt.travelled < 8.0 and main.world.is_solid_bolt_obstacle(ahead) and bolt.position.z < 32.0,
			"it bursts on the Citadel's south wall, z %.2f after %.1f m" % [bolt.position.z, bolt.travelled])
	for k in 20:
		tick()
	check(main.bolts.is_empty() and bolt.is_queued_for_deletion(), "is let go when the burst is over")
	await process_frame
	await process_frame
	check(main.bolts_root.get_child_count() == 0 and not is_instance_valid(bolt), "and freed")

	# The same with the real keys and mouse.
	title("keys and mouse")
	place(0, 18)
	point(in_window(ground(5, 18)))
	hold(KEY_W, true)
	button(MOUSE_BUTTON_LEFT, in_window(ground(5, 18)), true)
	var fired := 0
	var straight := 1.0
	for k in 40:
		point(in_window(ground(player.ground_pos.x + 5.0, player.ground_pos.z)))
		var before := main.bolts.size()
		live()
		if main.bolts.size() > before:
			fired += 1
			straight = minf(straight, main.bolts[-1].dir.dot(Vector3.RIGHT))
	check(player.ground_pos.z < 16.0 and absf(player.ground_pos.x) < 0.01, "W walks north while the button is down")
	check(fired == 2 and straight > 0.99 and player.aim_active, "holding LMB fires east %d times in 0.67 s and keeps aiming" % fired)
	button(MOUSE_BUTTON_LEFT, Vector2.ZERO, false)
	hold(KEY_W, false)
	live()
	check(not player.aim_active and player.velocity == Vector2.ZERO, "letting go stops both")
	_settle()

	point(in_window(ground(-5, player.ground_pos.z)))
	button(MOUSE_BUTTON_RIGHT, in_window(ground(-5, player.ground_pos.z)), true)
	hold(KEY_S, true)
	hold(KEY_SHIFT, true)
	for k in 30:
		point(in_window(ground(player.ground_pos.x - 5.0, player.ground_pos.z)))
		live()
	check(player.aim_active and main.bolts.is_empty() and player.facing.dot(Vector3.LEFT) > 0.98, "holding RMB keeps the aim without firing")
	check(is_equal_approx(player.velocity.length(), Player.SPRINT_SPEED), "Shift sprints")
	button(MOUSE_BUTTON_RIGHT, Vector2.ZERO, false)
	hold(KEY_S, false)
	hold(KEY_SHIFT, false)
	_settle()
	for key: Key in [KEY_Z, KEY_SPACE]:
		tap(key)
		live()
		check(main.bolts.size() == 1, "a quick tap of %s casts" % OS.get_keycode_string(key))
		_settle()
	button(MOUSE_BUTTON_LEFT, in_window(ground(0, 12)), true)
	button(MOUSE_BUTTON_LEFT, in_window(ground(0, 12)), false)
	live()
	check(main.bolts.size() == 1, "and so does a quick click")
	_settle()
	var ways := {KEY_UP: NORTH, KEY_DOWN: SOUTH, KEY_LEFT: WEST, KEY_RIGHT: EAST, KEY_W: NORTH, KEY_S: SOUTH, KEY_A: WEST, KEY_D: EAST}
	var right := 0
	for key: Key in ways:
		place(0, 18)
		hold(key, true)
		live()
		live()
		right += int(player.velocity.normalized().dot(ways[key]) > 0.999)
		hold(key, false)
	check(right == 8, "%d of 8 arrows and WASD keys lead the right way" % right)
	live()


## Lets every bolt and cooldown run out.
func _settle() -> void:
	for k in 100:
		tick()


func _clicking() -> void:
	title("click-to-move")
	place(0, 18)
	live()
	tap(KEY_M)
	check(player.control_mode == Player.CLICK_TO_MOVE, "M switches to click-to-move")
	var goal := ground(8, 22)
	button(MOUSE_BUTTON_LEFT, in_window(goal), true)
	button(MOUSE_BUTTON_LEFT, in_window(goal), false)
	check(player.has_move_target and player.move_target.distance_to(goal) < 0.05, "a click sets out for the spot under it (%.3f m off)" % player.move_target.distance_to(goal))
	var ticks := 0
	while player.has_move_target and ticks < 400:
		live()
		ticks += 1
	check(here().distance_to(Vector2(goal.x, goal.z)) <= Player.ARRIVE and main.bolts.is_empty(), "arrives after %.1f s without casting" % (ticks * DT))

	player.set_move_target(ground(-10, 22))
	for k in 20:
		live()
	check(player.velocity.x < -3.0, "sets out again")
	hold(KEY_W, true)
	live()
	check(not player.has_move_target, "W takes over the same tick")
	for k in 10:
		live()
	check(player.velocity.normalized().dot(NORTH) > 0.99, "and leads north")
	hold(KEY_W, false)
	live()

	# Dragging: the target follows the held button.
	place(0, 24)
	button(MOUSE_BUTTON_LEFT, in_window(ground(6, 24)), true)
	live()
	var first := player.move_target
	point(in_window(ground(-6, 24)))
	live()
	check(first.x > 5.0 and player.move_target.x < -5.0, "a held button drags the target along")
	button(MOUSE_BUTTON_LEFT, Vector2.ZERO, false)

	for how: Array in [["Space", KEY_SPACE], ["Z", KEY_Z], ["RMB", MOUSE_BUTTON_RIGHT]]:
		_settle()
		place(0, 22)
		player.set_move_target(ground(8, 22))
		point(in_window(ground(0, 28)))
		live()
		if how[0] == "RMB":
			button(MOUSE_BUTTON_RIGHT, in_window(ground(0, 28)), true)
		else:
			hold(how[1], true)
		live()
		var aimed := player.aim_active
		check(main.bolts.size() == 1 and main.bolts[0].dir.dot(Vector3.BACK) > 0.9 and player.has_move_target, "%s casts at the cursor and walks on" % how[0])
		if how[0] == "RMB":
			check(aimed, "and holds the aim")
			button(MOUSE_BUTTON_RIGHT, Vector2.ZERO, false)
		else:
			hold(how[1], false)
	_settle()

	# Straight into a wall: gives up instead of marching on the spot.
	place(18, 26)
	player.set_move_target(ground(18, 40))
	ticks = 0
	while player.has_move_target and ticks < 600:
		tick()
		ticks += 1
	check(not player.has_move_target and here().y < 31.0, "gives up at a wall after %.1f s" % (ticks * DT))
	tap(KEY_M)
	check(player.control_mode == Player.WASD_AIM and not player.has_move_target, "M switches back")


func _warps() -> void:
	title("warps")
	var keys: Array[Key] = [KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5, KEY_F6]
	for k in keys.size():
		var warp: Dictionary = Data.WARPS[k]
		tap(keys[k])
		var at := player.ground_pos
		var good := here().distance_to(Vector2(warp.pos.x, warp.pos.z)) < 0.01
		good = good and not main.world.is_blocked(at.x, at.z) and player.is_walkable(at.x, at.z)
		var shown: Array = [main.hud.banner_name.text, main.hud.banner_risk.text]
		var chunk := Terrain.chunk_of(at)
		var awake := main.terrain.active_chunk_count()
		# A pass that changes nothing means the keypress already woke the right chunks.
		main.terrain.update_streaming(at)
		var ready := main.terrain.active_chunk_count() == awake and awake > 0 and awake <= 49
		var centred := main.iso_camera.camera.unproject_position(player.visual_position() + Vector3.UP * ProvinceCamera.AIM_HEIGHT)
		ready = ready and centred.distance_to(Vector2(main.world_viewport.size) * 0.5) < 0.5
		var most := 0
		for i in 60:
			tick()
			most = maxi(most, main.world.get_stats().active_lights)
		check(good and ready and shown == EXPECTED[warp.id] and most <= 10,
				"F%d: %s (%s), chunk %s, %d chunks and at most %d lights" % [k + 1, shown[0], shown[1], chunk, awake, most])


## A flood fill with the walls, decks and water all together, in 1 m paces.
func _ways() -> void:
	title("walking everywhere")
	var began := Time.get_ticks_msec()
	var start := Vector2i(148, -96)
	var reached := {start: true}
	var queue: Array[Vector2i] = [start]
	while not queue.is_empty():
		var cell: Vector2i = queue.pop_back()
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := cell + way
			if reached.has(next) or maxi(absi(next.x), absi(next.y)) * PACE > Data.HALF:
				continue
			var between := (Vector2(cell) + Vector2(next)) * 0.5 * PACE
			if player.is_walkable(between.x, between.y) and player.is_walkable(next.x * PACE, next.y * PACE):
				reached[next] = true
				queue.append(next)
	var lost: Array[String] = []
	for p in Data.POIS:
		var near := false
		for dx in range(-14, 15):
			for dz in range(-14, 15):
				near = near or reached.has(Vector2i(p.center) + Vector2i(dx, dz))
		if not near:
			lost.append(p.id)
	for spot: Dictionary in Data.WARPS + Data.WAYSTONES:
		if not reached.has(Vector2i(roundi(spot.pos.x), roundi(spot.pos.z))):
			lost.append(spot.id)
	check(lost.is_empty(), "every place, warp and waystone can be walked to %s" % ("" if lost.is_empty() else str(lost)))
	note("%d m2 reached, %d ms" % [reached.size(), Time.get_ticks_msec() - began])

	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var illegal := 0
	var trapped: Array[String] = []
	for p in Data.POIS:
		place(p.center.x, p.center.y)
		for leg in 12:
			var way := Vector2.from_angle(rng.randf() * TAU)
			for k in 80:
				player.step_player(DT, way, true, Vector3.ZERO, false)
				illegal += int(not player.is_walkable(here().x, here().y))
		var free := false
		for turn in 8:
			var from := here()
			for k in 20:
				player.step_player(DT, Vector2.from_angle(turn * TAU / 8.0), false, Vector3.ZERO, false)
			free = free or from.distance_to(here()) > 0.8
		if not free:
			trapped.append(p.id)
	check(illegal == 0 and trapped.is_empty(), "random sprints at all 20 places never enter a wall or get stuck %s" % ("" if trapped.is_empty() else str(trapped)))


func _resolution() -> void:
	title("resolution")
	place(0, 18)
	root.size = BIG_WINDOW
	await process_frame
	check(main.world_viewport.size == BIG_WINDOW, "Native follows the window to %s" % main.world_viewport.size)
	for window: Vector2i in [BIG_WINDOW, WINDOW, Vector2i(1280, 1024)]:
		root.size = window
		await process_frame
		var names: Array[String] = []
		for turn in 4:
			names.append(main.hud._values.view.text)
			_mapping(window)
			tap(KEY_V)
			# The container settles its size at the end of a frame.
			await process_frame
		check(names == Main.RESOLUTION_NAMES and main.resolution_index == 0, "V goes through %s and back" % ", ".join(names))
	root.size = WINDOW
	await process_frame
	check(main.world_viewport.size == WINDOW, "and Native returns to %s" % main.world_viewport.size)
	tap(KEY_F11)
	check(main.world_viewport.size == WINDOW, "F11 is harmless without a screen")


func _mapping(window: Vector2i) -> void:
	var index := main.resolution_index
	var native := index == 0
	var size := Vector2(main.world_viewport.size)
	var box := Rect2(main.world_view.position, main.world_view.size * main.world_view.scale)
	var good := Vector2i(size) == (window if native else Main.RESOLUTIONS[index]) and main.world_view.size == size
	good = good and main.world_viewport.msaa_3d == (Viewport.MSAA_2X if native else Viewport.MSAA_DISABLED)
	good = good and main.world_view.texture_filter == (CanvasItem.TEXTURE_FILTER_LINEAR if native else CanvasItem.TEXTURE_FILTER_NEAREST)
	good = good and is_equal_approx(main.world_view.scale.x, main.world_view.scale.y)
	# As large as fits, and centred to the pixel.
	good = good and Rect2(Vector2.ZERO, window).grow(0.01).encloses(box) and (absf(box.size.x - window.x) < 0.01 or absf(box.size.y - window.y) < 0.01)
	good = good and (box.get_center() - Vector2(window) * 0.5).abs().max(Vector2(0.5, 0.5)) == Vector2(0.5, 0.5)
	var worst := 0.0
	for corner: Vector2 in [Vector2(0, 0), Vector2(1, 0), Vector2(0, 1), Vector2(1, 1), Vector2(0.5, 0.5), Vector2(0.25, 0.7)]:
		worst = maxf(worst, main.window_to_world_viewport(box.position + box.size * corner).distance_to(size * corner))
	good = good and main.window_to_world_viewport(Vector2(-500, -500)) == Vector2.ZERO and main.window_to_world_viewport(Vector2(9999, 9999)) == size
	# All the way: a spot on the ground, to the window, and back under the mouse.
	var spot := ground(3, 21)
	point(in_window(spot))
	var miss := main.pointer_to_world().distance_to(spot)
	check(good and worst < 0.01 and miss < 0.05, "%s in %d x %d: %s at x%.3f, mapping %.4f px off, the mouse %.3f m" % [
			Main.RESOLUTION_NAMES[index], window.x, window.y, box, main.world_view.scale.x, worst, miss])


func _reveal() -> void:
	title("reveal")
	place(0, 24)
	tap(KEY_TAB)
	check(main.reveal_target == 1.0 and main.reveal == 0.0, "Tab starts it")
	var steps := 0.0
	var last := 0.0
	var backward := false
	for k in 60:
		# A bolt cast late enough to be in flight at the end.
		tick(Vector2.ZERO, false, Vector3(0, 10, 32), k == 40)
		steps = maxf(steps, main.reveal - last)
		backward = backward or main.reveal < last
		last = main.reveal
		if k == 26:
			check(main.reveal > 0.3 and main.reveal < 0.7, "halfway at 0.45 s (%.2f)" % main.reveal)
	check(steps < 0.05 and not backward, "it glides, %.3f a tick at most" % steps)
	_revealed(1.0, "after 1.0 s all of it is revealed")
	tap(KEY_TAB)
	for k in 60:
		tick(Vector2.ZERO, false, Vector3(0, 10, 32), k == 40)
	_revealed(0.0, "Tab again takes all of it back")


func _revealed(amount: float, what: String) -> void:
	var painted: Array[ShaderMaterial] = [main.terrain.material, main.sky_paint]
	painted.append_array(main.water.materials)
	painted.append_array(main.world.reveal_materials)
	painted.append_array(player.wizard.materials)
	var missed := painted.filter(func(m: ShaderMaterial) -> bool: return m.get_shader_parameter("reveal") != amount)
	check(main.reveal == amount and missed.is_empty() and main.world.reveal == amount and player.reveal == amount and main.hud.reveal == amount,
			"%s: %d materials, the wizard and the overlay" % [what, painted.size()])
	check(not main.bolts.is_empty() and main.bolts.all(func(b: Main.Bolt) -> bool: return b.reveal == amount), "and the bolt in flight")
	_colours(amount, "and the ambient light, fog and moon")


func _keys() -> void:
	title("other keys")
	_settle()
	tap(KEY_E)
	check(main.iso_camera.yaw_index == 1, "E turns the view")
	for k in 20:
		tick()
	place_keeping_view()
	hold(KEY_W, true)
	live()
	hold(KEY_W, false)
	check(player.velocity.normalized().dot(WEST) > 0.99, "and W now leads west, up the screen")
	tap(KEY_Q)
	tap(KEY_Q)
	check(main.iso_camera.yaw_index == 3, "Q turns it back, and on")
	var zooms: Array[int] = []
	for key: Key in [KEY_1, KEY_2, KEY_3]:
		tap(key)
		zooms.append(main.iso_camera.zoom_index)
	check(zooms == [0, 1, 2], "1, 2 and 3 pick the zooms")
	var rates: Array[int] = []
	for k in 3:
		tap(KEY_T)
		rates.append(player.pose_fps)
	check(rates == [60, 12, 15], "T goes through the pose rates")
	tap(KEY_H)
	var folded := not main.hud._expanded
	tap(KEY_H)
	check(folded and main.hud._expanded, "H folds the panel and opens it")
	var echo := InputEventKey.new()
	echo.physical_keycode = KEY_E
	echo.pressed = true
	echo.echo = true
	send(echo)
	check(main.iso_camera.yaw_index == 3, "a held key does not repeat")

	place(0, 24)
	tap(KEY_TAB)
	for k in 30:
		tick(Vector2.ZERO, false, Vector3(0, 10, 32), true)
	check(main.reveal > 0.0 and not main.bolts.is_empty(), "with the reveal under way and a bolt in flight")
	tap(KEY_R)
	var home: Vector3 = Data.WARPS[0].pos
	check(here().distance_to(Vector2(home.x, home.z)) < 0.01 and main.iso_camera.yaw_index == 0
			and main.iso_camera.zoom_index == ProvinceCamera.DEFAULT_ZOOM, "R goes back to the overlook and the opening view")
	check(main.reveal == 0.0 and main.reveal_target == 0.0 and main.world.reveal == 0.0 and main.sky_paint.get_shader_parameter("reveal") == 0.0,
			"with the reveal undone")
	check(main.bolts.is_empty() and main.hud.banner_name.text == "SANCTUARY OVERLOOK", "no bolts, and the banner right")
	tick()
	check(main.reveal == 0.0, "and it stays that way")


func place_keeping_view() -> void:
	player.teleport_to(Vector3(0, 0, 18), 0.0)
	main.iso_camera.jump_to(player.visual_position())


## What a tick costs this machine's processor, drawing aside.
func _cost() -> void:
	title("cost")
	for warp: Dictionary in Data.WARPS:
		player.teleport_to(warp.pos, warp.yaw)
		main.iso_camera.jump_to(player.visual_position())
		var worst := 0
		var began := Time.get_ticks_usec()
		for k in 120:
			var from := Time.get_ticks_usec()
			main.step(DT, Vector2.from_angle(k * 0.05), true, null, true)
			worst = maxi(worst, Time.get_ticks_usec() - from)
		note("%-20s %.2f ms a tick, %.2f at worst" % [warp.id, (Time.get_ticks_usec() - began) / 120000.0, worst / 1000.0])


# Milestone 3

## Ticks until `done.call()` holds. Returns how many it took, or -1 past `limit`.
func _until(done: Callable, limit: int, each := Callable()) -> int:
	for k in limit:
		if done.call():
			return k
		tick()
		if each.is_valid():
			each.call()
	return limit if done.call() else -1


func _skeletons() -> void:
	title("skeletons")
	tap(KEY_R)
	var manager := main.skeletons
	var guards := manager.guards
	var posts := {}
	var standing := 0
	var beats := 0
	var clips := 0
	for guard in guards:
		posts[guard.post.poi] = posts.get(guard.post.poi, 0) + 1
		var at := guard.at()
		standing += int(not main.world.is_blocked(at.x, at.y, 0.4) and player.is_walkable(at.x, at.y)
				and not Terrain.is_in_deep_water(at.x, at.y) and absf(guard.position.y - player.ground_height(at.x, at.y)) < 0.001)
		var clear := true
		for k in 41:
			var spot: Vector2 = guard.post.from.lerp(guard.post.to, k / 40.0)
			clear = clear and not main.world.is_blocked(spot.x, spot.y, 0.4) and player.is_walkable(spot.x, spot.y)
		beats += int(clear)
		clips += int(["Idle", "Walk", "Attack", "Collapse"].all(guard.clips.has_animation))
	check(guards.size() == 8 and posts == {"gnarled_jungle": 2, "grand_citadel": 2, "fallen_monolith": 1, "arcane_collegium": 1, "blightmire": 1, "waterfall_sanctum": 1},
			"8 warriors: %s" % posts)
	check(standing == 8 and beats == 8, "%d of 8 stand on clear, walkable ground and %d of 8 beats are clear all along" % [standing, beats])
	check(clips == 8, "%d of 8 have the Idle, Walk, Attack and Collapse clips" % clips)
	check(manager.find_children("*", "Light3D", true, false).is_empty() and main.fp_rig.find_children("*", "Light3D", true, false).is_empty(),
			"0 lights came with them or with first person")

	# A beat, from out of sight of both guards at the Keep.
	place(0, 18)
	manager.reset()
	tick()
	var guard: Skeletons.Guard = guards[2]
	var seen := {"last": guard.at(), "far": 0.0, "fastest": 0.0, "bad": 0, "off": 0.0, "turned": 0, "back": INF}
	for k in 1080:
		tick()
		var at := guard.at()
		var pace: float = at.distance_to(seen.last)
		seen.fastest = maxf(seen.fastest, pace / DT)
		seen.far = maxf(seen.far, at.distance_to(guard.post.from))
		if seen.far > 9.0:
			seen.back = minf(seen.back, at.distance_to(guard.post.from))
		if pace > 0.02:
			var way: Vector2 = (at - seen.last) / pace
			seen.turned += int(Vector2(sin(guard.yaw), cos(guard.yaw)).dot(way) > 0.95)
		seen.bad += int(main.world.is_blocked(at.x, at.y, 0.4))
		seen.off = maxf(seen.off, absf(guard.position.y - player.ground_height(at.x, at.y)))
		seen.last = at
	check(seen.far > 9.9 and seen.back < 0.1 and guard.state == Skeletons.PATROL, "one walks its beat: %.1f m out and all the way back" % seen.far)
	check(absf(seen.fastest - 1.6) < 0.02 and seen.bad == 0 and seen.off < 0.001 and seen.turned > 500,
			"at %.2f m/s, on the ground, clear of walls and facing where it goes" % seen.fastest)

	# The chase, the wind-up and the swing.
	manager.reset()
	place(-20, 13.5)
	tick()
	check(guard.state == Skeletons.PATROL, "at %.1f m it has not noticed the wizard" % guard.at().distance_to(here()))
	place(-20, 12.5)
	var stood := player.ground_pos
	tick()
	check(guard.state == Skeletons.CHASE, "at %.1f m it gives chase" % guard.at().distance_to(here()))
	var before := guard.at()
	for k in 60:
		tick()
	check(absf(before.distance_to(guard.at()) - 2.3) < 0.05, "at %.2f m/s" % before.distance_to(guard.at()))
	_until(func() -> bool: return guard.state == Skeletons.TELEGRAPH, 400)
	var gap := guard.at().distance_to(here())
	check(guard.state == Skeletons.TELEGRAPH and gap <= 2.12 and gap > 2.0, "stops %.2f m away and winds up" % gap)
	var swings := guard.swings
	var windup := _until(func() -> bool: return guard.state == Skeletons.ATTACK, 60)
	check(windup == 18 and guard.clips.assigned_animation == "Attack" and guard.swings == swings + 1, "for %d ms before it swings" % roundi(windup * DT * 1000.0))
	var swing := _until(func() -> bool: return guard.state != Skeletons.ATTACK, 120)
	check(swing == 69 and guard.state == Skeletons.TELEGRAPH, "swings and recovers in %.2f s, then winds up again" % (swing * DT))
	check(player.ground_pos == stood and main.hud.banner_name.text == "GRAND CITADEL", "the wizard is none the worse for it")
	place(20, 28)
	_until(func() -> bool: return guard.state == Skeletons.PATROL, 120)
	check(guard.state == Skeletons.PATROL, "past 24 m it finishes its swing and goes back to its beat")

	# Two bolts.
	manager.reset()
	place(-20, 6)
	tick()
	tick(Vector2.ZERO, false, guard.position, true)
	_until(func() -> bool: return guard.hp < 2, 90)
	check(guard.hp == 1 and guard.state != Skeletons.COLLAPSED and guard.body.material_overlay != null, "a bolt from the staff takes one of its two hit points, with a flash")
	check(main.bolts.any(func(b: Main.Bolt) -> bool: return b.bursting), "and bursts on it")
	var flash := _until(func() -> bool: return guard.body.material_overlay == null, 30)
	check(absf(flash * DT - 0.14) < 0.02, "the flash lasts %.2f s" % (flash * DT))
	_until(func() -> bool: return player.cast_cooldown <= 0.0, 60)
	tick(Vector2.ZERO, false, guard.position, true)
	_until(func() -> bool: return guard.hp < 1, 90)
	check(guard.state == Skeletons.COLLAPSED and guard.clips.assigned_animation == "Collapse", "the second brings it down")
	check(not manager.check_bolt_hit(guard.position + Vector3.UP) and guard.hp == 0, "bolts pass over it there")
	place(0, 24)
	var down := _until(func() -> bool: return guard.state != Skeletons.COLLAPSED, 600)
	check(absf(down * DT - 8.0) < 0.05 and guard.hp == 2 and guard.at() == guard.post.from, "after %.2f s it rises at its post with 2 hit points" % (down * DT))

	# How far a hit reaches.
	manager.reset()
	var foot := guard.position
	check(not manager.is_guard_at(foot + Vector3(0.67, 1.0, 0.0)) and not manager.is_guard_at(foot + Vector3(0, 1.67, 0)) and not manager.is_guard_at(foot - Vector3(0, 0.02, 0))
			and manager.is_guard_at(foot + Vector3(0.64, 0.01, 0)) and manager.is_guard_at(foot + Vector3(0, 1.64, 0)), "a hit counts within 0.65 m and 1.65 m up")

	# Asleep with the land.
	var agree := 0
	var asleep: Array[int] = []
	for warp: Dictionary in Data.WARPS:
		tap(KEY_F1 + Data.WARPS.find(warp) as Key)
		var near := Terrain.chunk_of(player.visual_position())
		var count := 0
		for each in guards:
			var chunk := Terrain.chunk_of(each.position)
			var on := maxi(absi(chunk.x - near.x), absi(chunk.y - near.y)) <= 3
			agree += int(each.awake == on and each.visible == on)
			count += int(not on)
		asleep.append(count)
	check(agree == 48 and asleep.min() < 8 and asleep.max() > 0, "they sleep and wake with their chunks; asleep at F1 to F6: %s" % str(asleep))
	tap(KEY_F1)
	var sleepers := guards.filter(func(g: Skeletons.Guard) -> bool: return not g.awake)
	for k in 240:
		tick()
	check(sleepers.size() == asleep[0] and sleepers.all(func(g: Skeletons.Guard) -> bool: return g.at() == g.post.from and not g.awake), "and do not move meanwhile")

	# The reveal.
	tap(KEY_F2)
	var bones := func() -> Array:
		var paints := []
		for k in guard.body.mesh.get_surface_count():
			var m: StandardMaterial3D = guard.body.get_surface_override_material(k)
			paints.append([m.albedo_color, m.emission_energy_multiplier])
		return paints
	var glow: MeshInstance3D = guard.model.find_child("SkeletonGlow", true, false)
	var flame: StandardMaterial3D = glow.get_active_material(0)
	var fantasy: Array = bones.call()
	var amber := [flame.emission, flame.emission_energy_multiplier, flame.albedo_color]
	tap(KEY_TAB)
	for k in 60:
		tick()
	var circuit: Array = bones.call()
	check(manager.reveal == 1.0 and range(fantasy.size()).all(func(k: int) -> bool: return fantasy[k][0] != circuit[k][0]) and guard.is_visible_in_tree(),
			"Tab tints bone and stone, and they stay in sight")
	var fire := flame.emission_texture.get_image()
	fire.resize(1, 1, Image.INTERPOLATE_TRILINEAR)
	var hue := fire.get_pixel(0, 0)
	check(amber == [flame.emission, flame.emission_energy_multiplier, flame.albedo_color] and flame.emission_enabled and hue.r > hue.g and hue.g > hue.b * 2.0, "the torch still burns amber, #%s" % hue.to_html(false))
	tap(KEY_TAB)
	for k in 60:
		tick()
	check(manager.reveal == 0.0 and bones.call() == fantasy, "and Tab again takes it back")
	check(main.world.get_stats().active_lights <= 10, "%d pooled lights are lit" % main.world.get_stats().active_lights)


## The input that leads to a spot in the world, in whichever view has the keys.
func _input_to(goal: Vector2) -> Vector2:
	var way := (goal - here()).normalized()
	if not main.fp_rig.is_active():
		return way
	var yaw := main.fp_rig.fp_yaw
	return Vector2(way.dot(Vector2(cos(yaw), -sin(yaw))), way.dot(Vector2(sin(yaw), cos(yaw))))


## Everything a part of the view model covers, in shares of the frame.
func _frame(part: Node3D) -> PackedVector2Array:
	var spots := PackedVector2Array()
	var frame := Vector2(main.world_viewport.size)
	for node: MeshInstance3D in part.find_children("*", "MeshInstance3D", true, false):
		var drawn := {}
		for v: Vector3 in node.mesh.get_faces():
			drawn[v] = true
		for v: Vector3 in drawn:
			spots.append(main.fp_rig.fp_camera.unproject_position(node.global_transform * v) / frame)
	return spots


## The span of the spots that are on the screen.
func _span(spots: PackedVector2Array) -> Rect2:
	var low := Vector2.INF
	var high := -Vector2.INF
	for s in spots:
		if s.x >= 0.0 and s.x <= 1.0 and s.y >= 0.0 and s.y <= 1.0:
			low = low.min(s)
			high = high.max(s)
	return Rect2(low, high - low)


func _percent(span: Rect2) -> String:
	return "x %.1f to %.1f%%, y %.1f to %.1f%%" % [span.position.x * 100.0, span.end.x * 100.0, span.position.y * 100.0, span.end.y * 100.0]


## The view model's reach while something goes on, against the limits.
func _watch_frame(ticks: int, each: Callable) -> Dictionary:
	var seen := {"brim": 0.0, "scallop": 0.0, "left": 1.0, "top": 1.0, "lane": 0}
	for k in ticks:
		each.call(k)
		var brim := _frame(main.fp_rig.brim)
		var staff := _frame(main.fp_rig.staff)
		var span := _span(staff)
		seen.brim = maxf(seen.brim, _span(brim).end.y)
		seen.left = minf(seen.left, span.position.x)
		seen.top = minf(seen.top, span.position.y)
		for s in brim:
			if absf(s.x - 0.5) < 0.05:
				seen.scallop = maxf(seen.scallop, s.y)
		for s: Vector2 in brim + staff:
			seen.lane += int(s.x > 0.35 and s.x < 0.65 and s.y > 0.12 and s.y < 0.80)
	return seen


func _goblins() -> void:
	title("goblins")
	var gs := main.goblins.get_stats()
	check(int(gs.count) == 6, "6 Hooded Root-Goblins in the West Bank (%d)" % int(gs.count))
	check(main.goblins.find_children("*", "OmniLight3D", true, false).is_empty(), "goblins add 0 OmniLight3Ds")
	main.warp_to(2)
	for k in 10:
		tick()
	var near := main.goblins.get_stats()
	check(int(near.awake) >= 2, "at least 2 jungle goblins awake near F3 (%d)" % int(near.awake))
	check(is_equal_approx(main.iso_camera.camera.size, 13.8), "West Bank pocket eases Explore zoom to cozy 13.8 m (%.2f)" % main.iso_camera.camera.size)
	# Approach the Crystal Quarry goblin and confirm flee + glint drop + clean reset.
	place(-104.0, 24.0)
	for k in 45:
		tick()
	var after := main.goblins.get_stats()
	check(int(after.fleeing) >= 1 or int(after.glints) >= 1, "approaching a Root-Goblin triggers flee/glint drop")
	main.reset_province()
	check(is_equal_approx(main.iso_camera.camera.size, 18.0), "Sanctuary Overlook vista restores 18.0 m Explore zoom (%.2f)" % main.iso_camera.camera.size)


func _ambience() -> void:
	title("ambience")
	var ast := main.ambience.get_stats()
	check(int(ast.fireflies) == 220 and int(ast.moths) == 75 and int(ast.petals) == 90 and int(ast.mist) == 55,
			"ambience layers: %d fireflies, %d moths, %d petals, %d mist" % [int(ast.fireflies), int(ast.moths), int(ast.petals), int(ast.mist)])
	check(int(ast.audio_loops) == 3, "3 procedural nature audio loops baked")
	check(main.ambience.find_children("*", "OmniLight3D", true, false).is_empty(), "ambience adds 0 OmniLight3Ds")
	main.warp_to(4)
	for k in 10:
		tick()
	var bog := main.ambience.get_stats()
	check(int(bog.awake.fireflies) > 0 and int(bog.awake.mist) > 0, "Blightmire wakes fireflies (%d) and low bog mist (%d)" % [int(bog.awake.fireflies), int(bog.awake.mist)])
	main.reset_province()


func _first_person() -> void:
	title("first-person treeline")
	var rig := main.fp_rig
	var iso := main.iso_camera.camera
	var eyes := rig.fp_camera
	tap(KEY_R)
	tap(KEY_F3)
	var from := here().distance_to(FirstPerson.GLADE_CENTER)
	for k in 30:
		tick()
	check(rig.blend == 0.0 and iso.current and player.wizard.visible and not rig.in_zone, "F3 lands in the isometric view, %.1f m from the heart of the glade" % from)
	check(rig.landmark.find_children("*", "CollisionObject3D", true, false).is_empty() and not main.world.is_blocked(rig.landmark.position.x, rig.landmark.position.z, 0.3),
			"the root arch stands on the way in and blocks nobody")
	check(eyes.projection == Camera3D.PROJECTION_PERSPECTIVE and eyes.get_parent() == rig and eyes.get_viewport() == main.world_viewport
			and is_equal_approx(eyes.near, 0.06) and is_equal_approx(eyes.far, 220.0), "first person has its own camera in WorldViewport")

	# In on foot from beyond the edge.
	var outside := Vector2(-146, -154)
	place(outside.x, outside.y)
	tick()
	check(rig.blend == 0.0 and here().distance_to(FirstPerson.GLADE_CENTER) > 19.0, "%.1f m out it is isometric" % here().distance_to(FirstPerson.GLADE_CENTER))
	var ticks := 0
	while not rig.want and ticks < 600:
		tick(_input_to(FirstPerson.GLADE_CENTER))
		ticks += 1
	var edge := here().distance_to(FirstPerson.GLADE_CENTER)
	check(rig.want and rig.in_zone and edge <= 14.0 and edge > 13.8, "walking in sets it off %.2f m from the middle" % edge)
	var took := 1
	var handed := -1.0
	var hidden := -1.0
	var jump := 0.0
	var was := eyes.global_position
	while rig.blend < 1.0 and took < 120:
		tick()
		took += 1
		if eyes.current and handed < 0.0:
			handed = rig.blend
		elif eyes.current:
			jump = maxf(jump, was.distance_to(eyes.global_position))
		was = eyes.global_position
		if not player.wizard.visible and hidden < 0.0:
			hidden = rig.blend
	check(took == 39, "the way in takes %d ms" % roundi(took * DT * 1000.0))
	check(handed > 0.18 and handed < 0.24 and hidden >= 0.45 and hidden < 0.48, "the camera takes over at %.2f and the wizard is hidden at %.2f" % [handed, hidden])
	note("the camera moves %.2f m a tick at most on the way" % jump)
	check(rig.blend == 1.0 and eyes.current and main.world_viewport.get_camera_3d() == eyes and not player.wizard.visible and not player.aim_reticle.visible,
			"then the first-person camera is in use, without the wizard or the reticle")
	check(eyes.global_position.distance_to(player.visual_position() + Vector3.UP * 0.95) < 0.02 and is_equal_approx(eyes.fov, 76.0), "0.95 m up, 76 degrees wide")
	check(main.hud.crosshair.visible and main.hud._values.zoom.text == "First-Person (P)", "the overlay shows the dot and names the view")
	check(DisplayServer.get_name() != "headless" or Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "the mouse is left alone without a screen")

	# The frame, at rest for a whole breath, then walking, then casting.
	var frame := Vector2(main.world_viewport.size)
	note("at rest: brim %s; staff %s" % [_percent(_span(_frame(rig.brim))), _percent(_span(_frame(rig.staff)))])
	var heart := eyes.unproject_position(rig.crystal_world_position()) / frame
	var grip := eyes.unproject_position((rig.staff.get_node("Grip") as MeshInstance3D).global_transform * (rig.staff.get_node("Grip") as MeshInstance3D).get_aabb().get_center()) / frame
	check(heart.distance_to(Vector2(0.82, 0.68)) < 0.015 and grip.distance_to(Vector2(0.89, 0.91)) < 0.02,
			"the crystal is at (%.1f%%, %.1f%%) and the grip at (%.1f%%, %.1f%%)" % [heart.x * 100.0, heart.y * 100.0, grip.x * 100.0, grip.y * 100.0])
	var rest := _watch_frame(180, func(_k: int) -> void: tick())
	check(rest.brim <= 0.06 and rest.scallop <= 0.025 and rest.left >= 0.69 and rest.top >= 0.58 and rest.lane == 0, _limits("at rest", rest))
	place(outside.x, outside.y)
	tick()
	tap(KEY_P)
	for k in 45:
		tick()
	var walk := _watch_frame(120, func(_k: int) -> void: tick(EAST if _k % 60 < 30 else WEST, true))
	check(walk.brim <= 0.07 and walk.scallop <= 0.025 and walk.left >= 0.66 and walk.top >= 0.55 and walk.lane == 0, _limits("at a sprint", walk))
	var cast := _watch_frame(60, func(k: int) -> void:
		if k == 5:
			rig.look(Vector2(900, 0))
		tick(NORTH, true, null, true))
	check(cast.brim <= 0.07 and cast.scallop <= 0.025 and cast.left >= 0.66 and cast.top >= 0.55 and cast.lane == 0, _limits("sprinting, casting and turning at once", cast))
	for size: Vector2i in [Vector2i(1280, 1024), Vector2i(2560, 1080)]:
		root.size = size
		await process_frame
		var other := _watch_frame(20, func(_k: int) -> void: tick())
		check(other.brim <= 0.07 and other.scallop <= 0.025 and other.left >= 0.66 and other.top >= 0.55 and other.lane == 0, _limits("in a window of %d x %d" % [size.x, size.y], other))
	root.size = WINDOW
	await process_frame

	# Looking and walking.
	var yaw := rig.fp_yaw
	tap(KEY_E)
	for k in 30:
		tick()
	check(rig.fp_yaw < yaw - 0.15 and main.iso_camera.yaw_index == 0, "E turns the eyes to the right and leaves the isometric view alone")
	for k in 60:
		tick()
	yaw = rig.fp_yaw
	var slide := InputEventMouseMotion.new()
	slide.relative = Vector2(-200, 50)
	slide.screen_relative = slide.relative
	send(slide)
	tick()
	check(absf(rig.fp_yaw - yaw) < 0.0001, "the mouse alone does not turn them")
	slide = slide.duplicate()
	slide.button_mask = MOUSE_BUTTON_MASK_RIGHT
	var pitch := rig.fp_pitch
	send(slide)
	for k in 30:
		tick()
	check(absf(rig.fp_yaw - yaw - 0.44) < 0.01 and rig.fp_pitch < pitch - 0.1, "with RMB held it does")
	yaw = rig.fp_yaw
	hold(KEY_W, true)
	for k in 10:
		live()
	hold(KEY_W, false)
	check(player.velocity.normalized().dot(Vector2(-sin(yaw), -cos(yaw))) > 0.99, "W leads where they look")
	live()
	button(MOUSE_BUTTON_LEFT, Vector2(700, 400), true)
	button(MOUSE_BUTTON_LEFT, Vector2(700, 400), false)
	_until(func() -> bool: return player.cast_cooldown <= 0.0, 60)
	main.bolts.clear()
	button(MOUSE_BUTTON_LEFT, Vector2(700, 400), true)
	live()
	button(MOUSE_BUTTON_LEFT, Vector2(700, 400), false)
	check(main.bolts.size() == 1, "LMB casts")

	# A bolt for a guard in the glade.
	tap(KEY_R)
	place(outside.x, outside.y)
	tick()
	ticks = 0
	while rig.blend < 1.0 and ticks < 600:
		tick(_input_to(FirstPerson.GLADE_CENTER))
		ticks += 1
	var guard: Skeletons.Guard = main.skeletons.guards[0]
	ticks = 0
	while guard.at().distance_to(here()) > 9.0 and ticks < 600:
		tick(_input_to(FirstPerson.GLADE_CENTER))
		ticks += 1
	_until(func() -> bool: return guard.at().distance_to(here()) < 5.0, 600)
	_look_at(guard.position + Vector3.UP * 1.0)
	var shot := tick(Vector2.ZERO, false, null, true)
	var crystal := rig.crystal_world_position()
	check(shot.fired and shot.origin.distance_to(crystal) < 0.05, "a bolt leaves from the crystal on the screen")
	_until(func() -> bool: return guard.hp < 2, 90)
	check(guard.hp == 1, "and hits the warrior in the middle of it, %.1f m off" % guard.at().distance_to(here()))

	# Tab, with the light running up the staff.
	tap(KEY_TAB)
	tick()
	tick()
	var links: MultiMesh = rig.trace.multimesh
	var early := links.visible_instance_count
	for k in 20:
		tick()
	check(early > 0 and early < links.instance_count / 2 and links.visible_instance_count == links.instance_count, "Tab runs a light up the staff, %d links and then all %d" % [early, links.instance_count])
	var bright: float = rig._trace_paint.emission_energy_multiplier
	for k in 100:
		tick()
	var paint: Color = rig._crystal_paint.emission
	check(rig._trace_paint.emission_energy_multiplier < bright and paint.g > 0.8 and paint.b > 0.5, "which dims, and the crystal stays cyan")
	tap(KEY_TAB)
	for k in 60:
		tick()
	check(links.visible_instance_count == 0, "Tab again puts it out")

	# Out again past the far edge.
	ticks = 0
	while rig.want and ticks < 1200:
		tick(_input_to(outside), true)
		ticks += 1
	edge = here().distance_to(FirstPerson.GLADE_CENTER)
	check(not rig.want and edge > 19.0 and edge < 19.3, "it holds until %.2f m from the middle" % edge)
	took = 1
	var shown := -1.0
	while rig.blend > 0.0 and took < 120:
		tick()
		took += 1
		if player.wizard.visible and shown < 0.0:
			shown = rig.blend
	check(took == 39 and shown < 0.45 and shown > 0.42, "goes back in %d ms, with the wizard in sight from %.2f" % [roundi(took * DT * 1000.0), shown])
	check(rig.blend == 0.0 and iso.current and player.wizard.visible and not rig.viewmodel.visible and not main.hud.crosshair.visible,
			"and the isometric view is back as it was")

	# By hand.
	tap(KEY_F1)
	tap(KEY_P)
	for k in 40:
		tick()
	check(rig.blend == 1.0 and eyes.current and not rig.in_zone, "P goes in anywhere")
	tap(KEY_P)
	for k in 40:
		tick()
	check(rig.blend == 0.0 and iso.current and player.wizard.visible, "and out")
	tap(KEY_P)
	for k in 40:
		tick()
	tap(KEY_ESCAPE)
	for k in 40:
		tick()
	check(rig.blend == 0.0 and iso.current, "Esc leaves first person, not the game")
	place(outside.x, outside.y)
	ticks = 0
	while rig.blend < 1.0 and ticks < 600:
		tick(_input_to(FirstPerson.GLADE_CENTER))
		ticks += 1
	tap(KEY_P)
	for k in 90:
		tick()
	check(rig.in_zone and rig.blend == 0.0, "P overrides the glade and stays that way inside")
	tap(KEY_P)
	for k in 40:
		tick()
	check(rig.blend == 1.0, "P again goes back in")
	hold(KEY_W, true)
	live()
	tap(KEY_R)
	var home: Vector3 = Data.WARPS[0].pos
	check(rig.blend == 0.0 and iso.current and player.wizard.visible and here().distance_to(Vector2(home.x, home.z)) < 0.01, "R goes back to the overlook in the isometric view at once")
	live()
	check(player.velocity.normalized().dot(NORTH) > 0.99, "where a held W leads up the screen again")
	hold(KEY_W, false)
	live()
	tap(KEY_F3)
	ticks = 0
	while not rig.want and ticks < 300:
		tick(_input_to(FirstPerson.GLADE_CENTER))
		ticks += 1
	check(rig.want, "from F3 it takes %.1f m of walking in" % (from - here().distance_to(FirstPerson.GLADE_CENTER)))
	tap(KEY_R)
	tick()
	check(rig.blend == 0.0 and not rig.want, "R in the middle of the way in works too")


func _limits(when: String, seen: Dictionary) -> String:
	return "%s: brim down to %.1f%% and %.1f%% in the middle, staff from x %.1f%% and y %.1f%%, %d points in the clear lane" % [when, seen.brim * 100.0, seen.scallop * 100.0, seen.left * 100.0, seen.top * 100.0, seen.lane]


## Turns the eyes to a spot, as a steady hand on the mouse would.
func _look_at(spot: Vector3) -> void:
	var rig := main.fp_rig
	for k in 40:
		var way := spot - rig.fp_camera.global_position
		var turn := wrapf(atan2(-way.x, -way.z) - rig._yaw_goal, -PI, PI)
		var tilt := atan2(way.y, Vector2(way.x, way.z).length()) - rig._pitch_goal
		rig.look(Vector2(-turn, -tilt) / FirstPerson.MOUSE_TURN)
		tick()


## Esc ends the run itself. If it doesn't, the timer calls it a failure.
func _leave() -> void:
	title("Esc")
	create_timer(2.0).timeout.connect(func() -> void:
		print("FAIL  Esc does not quit")
		quit(1))
	leaving = true
	tap(KEY_ESCAPE)
	if failed > 0:
		quit(1)


func _finalize() -> void:
	if leaving:
		print("ok    Esc quits")
	print("\n%s" % ("ALL OK" if failed == 0 and leaving else "%d FAILED" % failed))
