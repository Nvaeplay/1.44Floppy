extends SceneTree
## Plays the finished cozy lab from start to Esc, without a window. Keys and mouse go in as
## real input events. Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_lab.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")
const Capture := preload("res://cozy_lab/tools/capture_cozy_matrix.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const DT := 1.0 / 60.0
const WINDOW := Vector2i(1440, 810)
const MIDDLE := Vector2(720, 405)
const DIORAMA := CameraRig.Mode.DIORAMA_25D
const SHOULDER := CameraRig.Mode.THIRD_PERSON_OTS
const EYES := CameraRig.Mode.FIRST_PERSON
const GATE := Vector2(11.3, -12.3)

var main: Main
var rig: CameraRig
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
	_cameras()
	_styles()
	_glyphs()
	await _casting()
	_buttons()
	_clicking()
	_warps()
	_walking()
	_reveal()
	_reset()
	_other_keys()
	_shots()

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

func tick(move := Vector2.ZERO, sprint := false, aim: Variant = null, cast := false, aims := false) -> Dictionary:
	return main.step(DT, move, sprint, aim, cast, aims)


func wait(ticks: int) -> void:
	for k in ticks:
		tick()


## One tick the way the engine runs it, reading the keys and mouse.
func live() -> void:
	main._physics_process(DT)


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


func point(at: Vector2, moved := Vector2.ZERO) -> void:
	var event := InputEventMouseMotion.new()
	event.position = at
	event.global_position = at
	event.relative = moved
	event.screen_relative = moved
	send(event)


func button(which: MouseButton, at: Vector2, down: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = which
	event.position = at
	event.global_position = at
	event.pressed = down
	send(event)


## Where a spot in the world shows up in the window.
func in_window(spot: Vector3) -> Vector2:
	return rig.active_camera().unproject_position(spot) * main.world_view.scale + main.world_view.position


func ground(x: float, z: float) -> Vector3:
	return Vector3(x, Layout.get_ground_height(x, z), z)


## The input that leads to a spot, whichever way the camera looks.
func input_to(spot: Vector2) -> Vector2:
	var way := here().direction_to(spot)
	return Vector2(way.dot(rig.world_move_from_input(Vector2.RIGHT)), way.dot(rig.world_move_from_input(Vector2.DOWN)))


## Turns a perspective view to a spot, as a steady hand on the mouse would.
func look_at(spot: Vector3) -> void:
	for k in 30:
		var way := spot - rig.persp_camera.global_position
		var turn := wrapf(atan2(-way.x, -way.z) - rig._yaw_goal, -PI, PI)
		var tilt := atan2(way.y, Vector2(way.x, way.z).length()) - rig._pitch_goal
		rig.add_look_delta(Vector2(-turn, -tilt) / CameraRig.MOUSE_TURN)
		tick()


## Whether nothing solid stands between two spots, short of the last `spare` meters.
func is_clear(from: Vector3, to: Vector3, spare: float) -> bool:
	var far := from.distance_to(to) - spare
	var way := from.direction_to(to)
	var gone := 0.2
	while gone < far:
		if main.regions.is_solid_bolt_obstacle(from + way * gone):
			return false
		gone += 0.1
	return true


## An open spot this far from a creature with nothing in between.
func stand_off(creature: Creatures.Creature, far: float) -> Vector2:
	var chest := creature.position + Vector3.UP * 0.6
	for k in 72:
		var at := creature.at() + Vector2.from_angle(TAU * k / 72.0) * far
		if not player.is_open(at.x, at.y):
			continue
		var staff := ground(at.x, at.y) + Vector3.UP * 0.9
		if absf(staff.y - chest.y) < 0.8 and is_clear(staff, chest, 0.5):
			return at
	return Vector2.INF


func outline_follows() -> bool:
	var camera := rig.active_camera()
	return camera.current and main.world_viewport.get_camera_3d() == camera and main.style.outline_quad.get_parent() == camera


# Checks

func _startup() -> void:
	title("startup")
	var began := Time.get_ticks_msec()
	main = (load(SCENE) as PackedScene).instantiate() as Main
	check(main != null and main.name == "CozyMain" and main.get_class() == "Node", "cozy_lab.tscn opens as CozyMain, a Node")
	check(ProjectSettings.get_setting("application/run/main_scene") == SCENE, "the game starts with it")
	root.add_child(main)
	main.set_physics_process(false)
	rig = main.camera_rig
	player = main.player
	note("built in %d ms" % (Time.get_ticks_msec() - began))
	await process_frame
	check(watch.lines.is_empty(), "without a word from the engine (%d seen)" % watch.lines.size())

	var start := Layout.REGIONS[0]
	var status := main.regions.get_region_status()
	check(start.id == "sanctuary" and status.current_id == "sanctuary" and here().distance_to(Vector2(start.warp_pos.x, start.warp_pos.z)) < 0.01,
			"the wizard stands in the sanctuary, %s" % player.ground_pos)
	check(main.regions.region_roots.size() == 4 and status.total == 4 and status.active >= 3, "4 regions, %d awake" % status.active)
	check(main.regions.missing_models.is_empty(), "with every model there")
	var far := main.horizon.get_stats()
	check(main.horizon.name == "CozyHorizon" and far.triangles > 18000 and far.triangles < 20000 and far.lights == 0,
			"CozyHorizon has %d triangles and %d lights" % [far.triangles, far.lights])
	var beasts := main.creatures.get_stats()
	check(beasts.count == 4 and beasts.skeletons == 2 and beasts.goblins == 2, "2 skeletons and 2 goblins")
	# The 294 count the hollow's and the cove's chests only; the Citadel has one as well.
	var glyphs := main.ascii.get_stats()
	check(glyphs.glyphs - glyphs.features.ChestShimmer_citadel == 294, "294 ASCII glyphs, and %d more over the Citadel's chest" % glyphs.features.ChestShimmer_citadel)
	check(main.regions.light_pool.size() <= 10, "%d pooled lights, %d lit" % [main.regions.light_pool.size(), main.regions.get_stats().lights_on])
	check(main.hud.banner_name.text == start.name.to_upper(), "the banner says %s" % main.hud.banner_name.text)

	check(rig.persp_camera.far >= 420.0 and rig.iso_camera.far >= 300.0, "the cameras see %d and %d m" % [rig.persp_camera.far, rig.iso_camera.far])
	check(rig.mode == DIORAMA and main.style.style == Style.Style.HYBRID and main.ascii.mode == AsciiFx.AsciiMode.SUBTLE and outline_follows(),
			"it opens as a Hybrid diorama with subtle ASCII")
	var inside: Array[Node] = [main.regions, main.horizon, rig, player, main.creatures, main.ascii, main.bolts_root, main.moon]
	check(inside.all(func(n: Node) -> bool: return n.get_parent() == main.world_viewport), "the world is all inside WorldViewport")
	check(main.hud.get_parent() == main and main.hud.get_index() > main.world_view.get_index() and main.get_node("Backdrop").get_index() == 0,
			"the overlay lies over it and the backdrop under it")
	check(main.world_view.mouse_filter == Control.MOUSE_FILTER_IGNORE, "and lets clicks through")


## Taps a key and rides out the switch. Returns whether the outline kept up on every tick.
func _switch(key: Key) -> bool:
	tap(key)
	var kept := true
	for k in 60:
		tick()
		kept = kept and outline_follows()
	return kept and rig.is_settled()


func _cameras() -> void:
	title("cameras")
	var from := here()
	var kept := _switch(KEY_C)
	check(kept and rig.mode == SHOULDER and rig.active_camera() == rig.persp_camera, "C goes over the shoulder and the outline follows")
	check(main.hud.perspective == SHOULDER and main.hud.reticle.visible, "the overlay says so and shows the reticle")
	check(player.camera_mode == SHOULDER and here() == from, "the wizard knows, and has not moved")

	var side := rig.persp_camera.global_basis.x.dot(rig.persp_camera.global_position - player.visual_position())
	kept = _switch(KEY_X)
	var other := rig.persp_camera.global_basis.x.dot(rig.persp_camera.global_position - player.visual_position())
	check(kept and rig.shoulder == -1.0 and side > 0.2 and other < -0.2, "X swaps shoulders, from %+.2f to %+.2f m" % [side, other])
	_switch(KEY_X)
	check(rig.shoulder == 1.0, "and back")

	var hip := rig.persp_camera.fov
	button(MOUSE_BUTTON_RIGHT, MIDDLE, true)
	for k in 20:
		live()
	check(rig.aim_hold and is_equal_approx(rig.persp_camera.fov, CameraRig.AIM_FOV) and main.hud.aiming and main.bolts.is_empty(),
			"holding RMB tightens the view from %.0f to %.0f degrees without firing" % [hip, rig.persp_camera.fov])
	button(MOUSE_BUTTON_RIGHT, MIDDLE, false)
	for k in 20:
		live()
	check(not rig.aim_hold and is_equal_approx(rig.persp_camera.fov, CameraRig.HIP_FOV) and not main.hud.aiming, "letting go widens it again")

	var yaw := rig.orbit_yaw
	point(MIDDLE, Vector2(200, 0))
	wait(40)
	check(absf(yaw - rig.orbit_yaw - 200.0 * CameraRig.MOUSE_TURN) < 0.01, "the mouse looks round")
	yaw = rig.orbit_yaw
	hold(KEY_Q, true)
	for k in 30:
		live()
	hold(KEY_Q, false)
	live()
	check(rig.orbit_yaw > yaw + 0.5, "and so does holding Q")
	wait(30)

	kept = _switch(KEY_P)
	check(kept and rig.mode == EYES and not player.wizard.visible and rig.viewmodel.visible, "P goes into first person, hat and staff in view")
	check(main.hud.perspective == EYES and main.hud.reticle.visible, "the overlay says so")
	kept = _switch(KEY_P)
	check(kept and rig.mode == SHOULDER and player.wizard.visible, "P goes back over the shoulder")
	kept = _switch(KEY_C)
	check(kept and rig.mode == DIORAMA and rig.active_camera() == rig.iso_camera and not main.hud.reticle.visible, "C goes back to the diorama")
	kept = _switch(KEY_P)
	check(kept and rig.mode == EYES, "P goes into first person from there too")
	kept = _switch(KEY_ESCAPE)
	check(kept and rig.mode == DIORAMA, "and Esc comes out where it went in")

	var sizes: Array[float] = []
	for key: Key in [KEY_1, KEY_2, KEY_3]:
		_switch(key)
		sizes.append(rig.iso_camera.size)
	check(sizes == CameraRig.ZOOM_SIZES, "1, 2 and 3 zoom the diorama: %s m" % str(sizes))
	_switch(KEY_2)
	_switch(KEY_E)
	check(rig.yaw_index == 1, "E turns it a quarter")
	_switch(KEY_Q)
	check(rig.yaw_index == 0, "Q turns it back")


func _styles() -> void:
	title("art styles")
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		rig.set_mode(mode, true)
		tick()
		var seen: Array[String] = []
		var right := true
		for k in 3:
			tap(KEY_V)
			tick()
			var index: int = main.style.style
			seen.append("%s at %s" % [Style.STYLE_KEYS[index], main.world_viewport.size])
			right = right and outline_follows() and main.regions.style_mode == Style.STYLE_KEYS[index] and main.hud.style == index \
					and is_equal_approx(main.environment.fog_density, Main.FOG_DENSITY[index])
		check(right and main.style.style == Style.Style.HYBRID, "%s: V runs through %s" % [CameraRig.MODE_NAMES[mode], ", ".join(seen)])
	rig.set_mode(DIORAMA, true)
	tick()
	check(rig.persp_camera.far >= 420.0 and rig.iso_camera.far >= 300.0, "none of it brings the horizon nearer")


func _glyphs() -> void:
	title("ASCII")
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		rig.set_mode(mode, true)
		var seen: Array[int] = []
		var agree := true
		for k in 3:
			tap(KEY_G)
			tick()
			seen.append(main.ascii.mode)
			agree = agree and main.hud.ascii == main.ascii.mode
		check(agree and seen == [AsciiFx.AsciiMode.VIBRANT, AsciiFx.AsciiMode.OFF, AsciiFx.AsciiMode.SUBTLE],
				"%s: G runs through Vibrant, Off and Subtle" % CameraRig.MODE_NAMES[mode])
	rig.set_mode(DIORAMA, true)
	tick()


func _casting() -> void:
	title("casting")
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		await _hit(mode, main.creatures.guards[0], 5.0)
		# Any nearer and it would run without being hit.
		await _hit(mode, main.creatures.goblins[1], 7.8)

	main.reset_lab()
	tap(KEY_G)
	tap(KEY_G)
	wait(60)
	var shot := tick(Vector2.ZERO, false, ground(12, 12), true)
	check(shot.fired and not main.ascii.get_stats().burst_live, "with ASCII off a bolt leaves without glyphs")
	tap(KEY_G)
	_settle()


## Stands off from a creature, takes aim and lets one bolt go.
func _hit(mode: int, prey: Creatures.Creature, far: float) -> void:
	var who := "%s, %s" % [CameraRig.MODE_NAMES[mode], prey.name]
	main.reset_lab()
	var at := stand_off(prey, far)
	if at == Vector2.INF:
		check(false, "%s: nowhere to shoot from" % who)
		return
	var way := at.direction_to(prey.at())
	var yaw := atan2(-way.x, -way.y)
	player.teleport_to(ground(at.x, at.y), yaw)
	rig.set_mode(mode, true)
	rig.jump_to(player.visual_position(), yaw)
	tick()
	if mode != DIORAMA:
		look_at(prey.position + Vector3.UP * 0.6)
	_settle_glyphs()

	# The guard walks its beat, so the aim is taken anew.
	if mode != DIORAMA:
		look_at(prey.position + Vector3.UP * 0.6)
	var hp: int = prey.hp if prey is Creatures.Guard else 0
	var calm: bool = prey is Creatures.Guard or prey.state in [Creatures.Goblin.STUMP_CROUCH, Creatures.Goblin.RUMMAGE]
	var apart := here().distance_to(prey.at())
	var shot := tick(Vector2.ZERO, false, prey.position, true)
	var glyphs: bool = main.ascii.get_stats().burst_live
	if not shot.fired or main.bolts.size() != 1:
		check(false, "%s: no bolt" % who)
		return
	var bolt := main.bolts[0]
	var hit := false
	var ticks := 0
	while not bolt.is_finished() and ticks < 180:
		tick()
		ticks += 1
		hit = hit or (prey.hp < hp if prey is Creatures.Guard else prey.state == Creatures.Goblin.SCURRY_FLEE)
	check(calm and glyphs and hit, "%s: a bolt with a burst of glyphs hits it %.1f m off" % [who, apart])
	tick()
	await process_frame
	await process_frame
	check(main.bolts.is_empty() and main.bolts_root.get_child_count() == 0 and not is_instance_valid(bolt), "    and is gone afterwards")


## Lets the glyphs of the last burst die down.
func _settle_glyphs() -> void:
	var ticks := 0
	while main.ascii.get_stats().burst_live and ticks < 120:
		tick()
		ticks += 1


## Lets every bolt and cooldown run out.
func _settle() -> void:
	wait(100)


func _buttons() -> void:
	title("casting by hand")
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		main.reset_lab()
		rig.set_mode(mode, true)
		wait(30)
		var counts: Array[int] = []
		for key: Key in [KEY_Z, KEY_SPACE]:
			tap(key)
			live()
			counts.append(main.bolts.size())
			_settle()
		button(MOUSE_BUTTON_LEFT, MIDDLE, true)
		button(MOUSE_BUTTON_LEFT, MIDDLE, false)
		live()
		counts.append(main.bolts.size())
		_settle()
		check(counts == [1, 1, 1], "%s: Z, Space and LMB cast one bolt each" % CameraRig.MODE_NAMES[mode])

	# Over the shoulder Esc gives the mouse back first, and a click takes it again.
	main.reset_lab()
	rig.set_mode(SHOULDER, true)
	tick()
	tap(KEY_ESCAPE)
	check(rig.mouse_released and rig.mode == SHOULDER, "Esc over the shoulder lets go of the mouse")
	var yaw := rig.orbit_yaw
	point(MIDDLE, Vector2(300, 0))
	wait(20)
	check(is_equal_approx(rig.orbit_yaw, yaw), "which then no longer turns the view")
	button(MOUSE_BUTTON_LEFT, MIDDLE, true)
	live()
	button(MOUSE_BUTTON_LEFT, MIDDLE, false)
	live()
	check(not rig.mouse_released and main.bolts.is_empty(), "a click takes it back without casting")


func _clicking() -> void:
	title("click to move")
	main.reset_lab()
	wait(30)
	tap(KEY_M)
	check(player.control_mode == Player.CLICK_TO_MOVE, "M turns it on in the diorama")
	var goal := here() + Vector2(-2.0, 0.6)
	var at := in_window(ground(goal.x, goal.y))
	point(at)
	button(MOUSE_BUTTON_LEFT, at, true)
	button(MOUSE_BUTTON_LEFT, at, false)
	check(player.has_move_target and main.bolts.is_empty(), "LMB sets a goal without casting")
	var ticks := 0
	while player.has_move_target and ticks < 240:
		live()
		ticks += 1
	check(here().distance_to(goal) < 0.4, "and the wizard walks there, %.2f m off" % here().distance_to(goal))
	button(MOUSE_BUTTON_RIGHT, at, true)
	button(MOUSE_BUTTON_RIGHT, at, false)
	live()
	check(main.bolts.size() == 1 and not player.has_move_target, "RMB casts")
	_settle()
	rig.set_mode(SHOULDER, true)
	tick()
	tap(KEY_M)
	check(player.control_mode == Player.CLICK_TO_MOVE, "M does nothing over the shoulder")
	var from := here()
	hold(KEY_W, true)
	for k in 20:
		live()
	hold(KEY_W, false)
	live()
	check(here().distance_to(from) > 0.5, "where W walks all the same")
	rig.set_mode(DIORAMA, true)
	tick()
	tap(KEY_M)
	check(player.control_mode == Player.WASD_AIM, "M turns it off again")


func _warps() -> void:
	title("warps")
	main.reset_lab()
	var keys: Array[Key] = [KEY_F1, KEY_F2, KEY_F3, KEY_F4]
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		rig.set_mode(mode, true)
		var right := 0
		var counts: Array[int] = []
		for k in 4:
			var region := Layout.REGIONS[k]
			tap(keys[k])
			tick()
			var status := main.regions.get_region_status()
			counts.append(status.active)
			right += int(here().distance_to(Vector2(region.warp_pos.x, region.warp_pos.z)) < 0.5 and status.current_id == region.id
					and rig.mode == mode and outline_follows() and main.hud.banner_name.text == region.name.to_upper()
					and main.hud.banner_info.text == "%d / 4 Regions Loaded" % status.active)
		check(right == 4 and counts.min() >= 3, "%s: F1 to F4 lead to all four, with %s of 4 awake" % [CameraRig.MODE_NAMES[mode], str(counts)])


func _walking() -> void:
	title("on foot")
	# From the overlook over the bridge to the terrace, over the shoulder.
	main.reset_lab()
	rig.set_mode(SHOULDER, true)
	var names := {}
	var fewest := 4
	var jump := 0.0
	var stops: Array[Vector2] = [Vector2(8.75, 12.0), Vector2(3.25, 6.5), Vector2(3.25, 4.25), Vector2(4.5, 2.5),
			Vector2(5.5, -1.0), Vector2(6.25, -3.5), Vector2(8.0, -5.5), Vector2(8.0, -9.0), GATE, Vector2(14.0, -15.0)]
	var reached := 0
	var gate := INF
	var under := false
	for stop in stops:
		var ticks := 0
		while here().distance_to(stop) > 0.35 and ticks < 600:
			var was := here()
			tick(input_to(stop), true)
			ticks += 1
			jump = maxf(jump, here().distance_to(was))
			fewest = mini(fewest, main.regions.get_region_status().active)
			names[main.hud.banner_name.text] = true
			if here().distance_to(GATE) < gate:
				gate = here().distance_to(GATE)
				under = main.regions.is_solid_bolt_obstacle(player.ground_pos + Vector3.UP * 6.0)
		if here().distance_to(stop) > 0.35:
			note("stuck at %s on the way to %s" % [here(), stop])
			break
		reached += 1
	check(reached == stops.size(), "%d of %d stops from the overlook to the keep yard" % [reached, stops.size()])
	check(gate < 0.4 and under, "through the Citadel Gatehouse, %.2f m from its middle, with masonry overhead" % gate)
	check(names.has(Layout.REGIONS[0].name.to_upper()) and names.has(Layout.REGIONS[1].name.to_upper()), "the banner changes on the way: %s" % ", ".join(names.keys()))
	check(fewest >= 3, "never fewer than %d of 4 regions awake" % fewest)
	check(jump <= Player.SPRINT_SPEED * DT + 0.001, "without a jump, %.3f m a tick at most" % jump)
	check(not main.regions.is_solid_bolt_obstacle(rig.persp_camera.global_position), "and the camera is not in a wall")


func _reveal() -> void:
	title("reveal")
	main.reset_lab()
	tick()
	var systems := {"regions": main.regions, "horizon": main.horizon, "player": player, "camera rig": rig, "creatures": main.creatures,
			"ASCII": main.ascii, "style": main.style, "overlay": main.hud}
	for goal: float in [1.0, 0.0]:
		tap(KEY_TAB)
		var ticks := 0
		var even := true
		var together := true
		var was := main.reveal
		while main.reveal != goal and ticks < 120:
			tick(Vector2.ZERO, false, ground(12, 12), ticks == 10)
			ticks += 1
			even = even and (main.reveal >= was if goal == 1.0 else main.reveal <= was) and absf(main.reveal - was) < 0.04
			was = main.reveal
			for system: String in systems:
				if not is_equal_approx(systems[system].reveal, main.reveal):
					together = false
					note("%s is at %.3f, not %.3f" % [system, systems[system].reveal, main.reveal])
			together = together and is_equal_approx(main.sky_paint.get_shader_parameter("reveal"), main.reveal) \
					and is_equal_approx(main.style.outline_material.get_shader_parameter("reveal"), main.reveal)
		check(main.reveal == goal and absi(ticks - 54) <= 1 and even, "Tab sweeps to %d in %d ms" % [goal, roundi(ticks * DT * 1000.0)])
		check(together, "with %s and the sky all at the same point" % ", ".join(systems.keys()))
		_settle()
	tap(KEY_TAB)
	wait(20)
	var turned := main.reveal
	tap(KEY_TAB)
	tick()
	check(main.reveal < turned and turned < 1.0, "a second Tab turns it round at %.2f" % turned)


func _reset() -> void:
	title("R")
	main.reset_lab()
	tap(KEY_F3)
	tap(KEY_TAB)
	for key: Key in [KEY_E, KEY_E, KEY_E, KEY_1, KEY_V, KEY_G]:
		tap(key)
		tick()
	rig.set_mode(SHOULDER, true)
	tap(KEY_X)
	for k in 40:
		tick(Vector2.UP, true, null, true, true)
	var worn := main.reveal > 0.0 and rig.shoulder < 0.0 and rig.yaw_index == 3 and not main.bolts.is_empty()
	check(worn, "after a warp, a reveal, a turned view and a bolt in flight")
	tap(KEY_R)
	var start := Layout.REGIONS[0]
	check(here().distance_to(Vector2(start.warp_pos.x, start.warp_pos.z)) < 0.01 and player.velocity == Vector2.ZERO, "R leads back to the overlook")
	check(rig.mode == DIORAMA and rig.shoulder == 1.0 and rig.yaw_index == 0 and rig.zoom_index == CameraRig.DEFAULT_ZOOM and outline_follows(),
			"in the opening view")
	check(main.reveal == 0.0 and main.reveal_target == 0.0 and main.bolts.is_empty(), "with no reveal and no bolts")
	var beasts := main.creatures.creatures.all(func(c: Creatures.Creature) -> bool: return c.is_hittable() or not c.awake)
	check(beasts and main.creatures.get_stats().hunting == 0, "and the creatures back at their posts")
	check(main.hud.banner_name.text == start.name.to_upper(), "the banner says so at once")
	check(main.style.style == Style.Style.STYLIZED_HD and main.ascii.mode == AsciiFx.AsciiMode.VIBRANT, "the art style and the ASCII stay as chosen")
	main.set_style(Style.Style.HYBRID)
	main.ascii.set_mode(AsciiFx.AsciiMode.SUBTLE)
	wait(60)
	check(rig.is_settled(), "and the view comes to rest")


func _other_keys() -> void:
	title("other keys")
	var rates: Array[int] = []
	for k in 3:
		tap(KEY_T)
		rates.append(player.pose_fps)
	check(rates == [12, 60, 15], "T changes the pose rate: %s fps" % str(rates))
	tap(KEY_H)
	var folded := not main.hud._full.visible
	tap(KEY_H)
	check(folded and main.hud._full.visible, "H folds the panel away and back")
	tap(KEY_F11)
	check(watch.lines.is_empty(), "F11 does no harm without a window")
	hold(KEY_D, true)
	hold(KEY_SHIFT, true)
	for k in 20:
		live()
	var pace := player.velocity.length()
	hold(KEY_SHIFT, false)
	hold(KEY_D, false)
	live()
	check(is_equal_approx(pace, Player.SPRINT_SPEED), "Shift sprints at %.1f m/s" % pace)


## The capture tool needs a GPU, but where its cameras end up does not.
func _shots() -> void:
	title("capture shots")
	check(Capture.SHOTS.size() == 9, "%d shots" % Capture.SHOTS.size())
	for shot in Capture.SHOTS:
		Capture.pose(main, shot)
		for left in range(Capture.TICKS, 0, -1):
			Capture.play(main, shot, left)
		var camera := rig.active_camera()
		var frame := Vector2(main.world_viewport.size)
		var missing: Array[String] = []
		var spots: Dictionary = shot.shows.duplicate()
		if shot.mode != EYES:
			spots["wizard"] = player.visual_position() + Vector3.UP * 0.9
		for spot: String in spots:
			var at := camera.unproject_position(spots[spot]) / frame
			if camera.is_position_behind(spots[spot]) or not Rect2(0.03, 0.03, 0.94, 0.94).has_point(at):
				missing.append("%s is out of the picture" % spot)
			elif not is_clear(camera.global_position, spots[spot], maxf(3.0, camera.global_position.distance_to(spots[spot]) * 0.1)):
				missing.append("%s is behind something" % spot)
		var set_up: bool = rig.mode == shot.mode and rig.is_settled() and main.style.style == shot.style and main.ascii.mode == shot.ascii \
				and main.reveal == float(shot.reveal) and here().distance_to(shot.at) < 0.25 and outline_follows()
		check(set_up and missing.is_empty(), "%s shows %s" % [shot.id, ", ".join(spots.keys())])
		for line in missing:
			note(line)
		if not set_up:
			note("wizard %.2f m off, reveal %.2f, settled %s" % [here().distance_to(shot.at), main.reveal, rig.is_settled()])
	main.reset_lab()
	main.set_style(Style.Style.HYBRID)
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
