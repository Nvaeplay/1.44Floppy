extends SceneTree
## Plays the finished cozy lab from start to Esc, without a window: the cameras, the spells and
## a whole expedition, from the first siphon to the bank. Keys and mouse go in as real input
## events. Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_lab.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks. The expedition
## profile on disk is never read or written.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Loot := preload("res://cozy_lab/scripts/cozy_loot.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Capture := preload("res://cozy_lab/tools/capture_cozy_matrix.gd")
const Showcase := preload("res://cozy_lab/tools/capture_extraction_showcase.gd")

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
var heard := {}                     ## creature sounds, by "kind event"
var profile := ""                   ## the real one, which has to stay as it is
var profile_time := 0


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
	_music()
	_other_keys()
	_breath()
	_mana()
	_blows()
	_siphoning()
	_chests()
	await _satchel()
	_extraction()
	_next_run()
	_sound()
	_shots()
	await _showcase()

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

func tick(move := Vector2.ZERO, sprint := false, aim: Variant = null, cast := false, aims := false, interact := false) -> Dictionary:
	return main.step(DT, move, sprint, aim, cast, aims, interact)


func wait(ticks: int) -> void:
	for k in ticks:
		tick()


## One tick the way the engine runs it, reading the keys and mouse.
func live() -> void:
	main._physics_process(DT)


## The same with every creature kept at its post, for checks a guard would walk in on.
func live_calm() -> void:
	live()
	main.creatures.reset()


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
	profile = Economy.default_profile_path()
	profile_time = FileAccess.get_modified_time(profile) if FileAccess.file_exists(profile) else 0
	Main.persist_profile = false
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
	var inside: Array[Node] = [main.regions, main.horizon, rig, player, main.creatures, main.ascii, main.bolts_root, main.moon,
			main.vitals, main.crystals, main.loot, main.audio]
	check(inside.all(func(n: Node) -> bool: return n.get_parent() == main.world_viewport), "the world is all inside WorldViewport")
	check(main.hud.get_parent() == main and main.hud.get_index() > main.world_view.get_index() and main.get_node("Backdrop").get_index() == 0,
			"the overlay lies over it and the backdrop under it")
	check(main.world_view.mouse_filter == Control.MOUSE_FILTER_IGNORE, "and lets clicks through")
	check(main.inventory_ui.get_parent() == main and main.inventory_ui.layer > main.hud.layer and not main.inventory_ui.is_open(), "the satchel lies over both, shut")
	check(not main.ledger.persist and main.ledger.gold == 0 and main.ledger.stash.is_empty(), "the ledger starts empty and is not kept on disk")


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
		var heard: Array[String] = []
		var agree := true
		for k in 3:
			tap(KEY_G)
			tick()
			seen.append(main.ascii.mode)
			agree = agree and main.hud.ascii == main.ascii.mode
			heard.append(main.audio.get_ascii_audio_mode().effective_label)
		check(agree and seen == [AsciiFx.AsciiMode.VIBRANT, AsciiFx.AsciiMode.OFF, AsciiFx.AsciiMode.SUBTLE],
				"%s: G runs through Vibrant, Off and Subtle" % CameraRig.MODE_NAMES[mode])
		check(heard == ["Cyber-Occult", "Organic", "Fracture"], "and the sounds go with it: %s" % ", ".join(heard))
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
			# This is about the way, not about who guards it.
			main.creatures.reset()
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
			"ASCII": main.ascii, "style": main.style, "overlay": main.hud, "vitals": main.vitals, "crystals": main.crystals,
			"loot": main.loot, "satchel": main.inventory_ui}
	for goal: float in [1.0, 0.0]:
		var key: Key = KEY_B if goal == 1.0 else KEY_QUOTELEFT
		tap(key)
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
		check(main.reveal == goal and absi(ticks - 54) <= 1 and even, "%s sweeps to %d in %d ms" % ["B" if goal == 1.0 else "~", goal, roundi(ticks * DT * 1000.0)])
		check(together, "with %s and the sky all at the same point" % ", ".join(systems.keys()))
		_settle()
	tap(KEY_B)
	wait(20)
	var turned := main.reveal
	tap(KEY_B)
	tick()
	check(main.reveal < turned and turned < 1.0, "a second B turns it round at %.2f" % turned)


func _reset() -> void:
	title("R")
	main.reset_lab()
	tap(KEY_F3)
	tap(KEY_B)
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


func _music() -> void:
	title("music and voices")
	main.reset_lab()
	var audio := main.audio
	wait(120)
	check(audio.music_index == 0 and audio.music_player.playing, "%s plays from the start" % audio.get_music_style().name)
	var names: Array[String] = []
	var told := true
	for k in 4:
		tap(KEY_N)
		live_calm()
		names.append(audio.get_music_style().name)
		told = told and audio.music_index == (k + 1) % 4 and _said("Music: %s" % names[k])
	check(told, "N goes on to %s, and says so" % ", ".join(names))
	audio.set_music_style(3)
	wait(180)
	check(not audio.in_tension and not audio.music_player.playing, "the tension track keeps quiet at the overlook")
	audio.set_music_style(0)

	audio.voice_player.stop()
	while main.vitals.get_stats().spell.id != "aether_surge":
		tap(KEY_4)
	var chants: Array[bool] = []
	for k in 3:
		if k == 2:
			main._chant_wait = 0.0
		main.vitals.reset()
		wait(60)
		main.vitals.mana = main.vitals.max_mana
		check(tick(Vector2.ZERO, false, ground(12, 12), true).fired, "a surge")
		chants.append(audio.voice_player.playing)
		audio.voice_player.stop()
	check(chants == [true, false, true], "the wizard chants over a surge, but not over the next one at once")
	while main.vitals.get_stats().spell.id != "arcane_bolt":
		tap(KEY_4)

	var whispers: Array[AudioStream] = []
	for k in 3:
		main._whisper_wait = 0.0 if k < 2 else main._whisper_wait
		tap(KEY_B)
		whispers.append(audio.voice_player.stream if audio.voice_player.playing else null)
		audio.voice_player.stop()
		tap(KEY_B)
		check(not audio.voice_player.playing, "no whisper on the way back")
	check(whispers[0] != null and whispers[1] != null and whispers[0] != whispers[1] and whispers[2] == null, "the hacker whispers on a reveal, never twice alike and not at once again")
	main.reset_lab()
	_settle()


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
	main.vitals.reset()
	hold(KEY_D, true)
	hold(KEY_SHIFT, true)
	for k in 20:
		live()
	var pace := player.velocity.length()
	hold(KEY_SHIFT, false)
	hold(KEY_D, false)
	live()
	check(is_equal_approx(pace, Player.SPRINT_SPEED), "Shift sprints at %.1f m/s" % pace)


# The expedition

## Runs from side to side on Shift until out of breath, then gets it back.
func _breath() -> void:
	title("stamina")
	main.reset_lab()
	wait(2)
	var sounds := main.audio.events_fired
	hold(KEY_SHIFT, true)
	var ticks := 0
	while not main.vitals.exhausted and ticks < 600:
		_pace(ticks)
		live_calm()
		ticks += 1
	var should := main.vitals.max_stamina / Vitals.SPRINT_DRAIN
	check(main.vitals.exhausted and absf(ticks * DT - should) < 0.3, "Shift runs the wizard out of breath in %.1f s" % (ticks * DT))
	check(main.audio.events_fired - sounds >= 8, "with a footfall for every stride, %d sounds" % (main.audio.events_fired - sounds))
	check(main.hud.vitals_panel.visible and main.vitals.get_stats().stamina_ratio < 0.02, "and the bar is empty")
	var fastest := 0.0
	for k in 60:
		_pace(k)
		live_calm()
		if k >= 20:
			fastest = maxf(fastest, player.velocity.length())
	check(fastest > 0.5 and fastest <= Player.WALK_SPEED + 0.01 and not player.sprinting, "Shift is then no faster than walking, %.1f m/s" % fastest)
	hold(KEY_SHIFT, false)
	_pace(-1)
	ticks = 60
	while main.vitals.exhausted and ticks < 600:
		live_calm()
		ticks += 1
	check(ticks * DT >= 1.6 and main.vitals.stamina >= 28.0, "the wizard has it back after %.1f s, at %.0f stamina" % [ticks * DT, main.vitals.stamina])
	hold(KEY_SHIFT, true)
	hold(KEY_D, true)
	for k in 10:
		live_calm()
	check(player.sprinting, "and can sprint again")
	hold(KEY_SHIFT, false)
	hold(KEY_D, false)
	live()


## Holds D and A in turn, or neither for -1.
func _pace(count: int) -> void:
	if count < 0 or count % 40 == 0:
		hold(KEY_D, count >= 0 and count % 80 == 0)
		hold(KEY_A, count >= 0 and count % 80 == 40)


func _mana() -> void:
	title("mana")
	main.reset_lab()
	main.vitals.active_spell = 0
	wait(2)
	var speeds: Array[float] = []
	var costs: Array[float] = []
	var names: Array[String] = []
	for k in 2:
		names.append(main.vitals.get_active_spell().id)
		var before := main.vitals.mana
		tap(KEY_Z)
		live_calm()
		costs.append(before - main.vitals.mana)
		if main.bolts.size() == 1:
			var from := main.bolts[0].position
			tick()
			speeds.append(main.bolts[0].position.distance_to(from) / DT)
		_settle()
		tap(KEY_4)
	check(names == ["arcane_bolt", "aether_surge"] and main.vitals.get_active_spell().id == "arcane_bolt", "4 goes from the bolt to the surge and back")
	check(costs.size() == 2 and absf(costs[0] - 12.0) < 0.1 and absf(costs[1] - 24.0) < 0.1, "a bolt costs %.0f mana and a surge %.0f" % [costs[0], costs[1]])
	check(speeds.size() == 2 and absf(speeds[0] - 8.5) < 0.1 and absf(speeds[1] - 12.5) < 0.1, "and they fly at %s m/s" % str(speeds.map(func(v: float) -> float: return snappedf(v, 0.1))))
	button(MOUSE_BUTTON_WHEEL_DOWN, MIDDLE, true)
	button(MOUSE_BUTTON_WHEEL_DOWN, MIDDLE, false)
	var down: String = main.vitals.get_active_spell().id
	button(MOUSE_BUTTON_WHEEL_UP, MIDDLE, true)
	button(MOUSE_BUTTON_WHEEL_UP, MIDDLE, false)
	check(down == "aether_surge" and main.vitals.get_active_spell().id == "arcane_bolt", "and so does the wheel")

	var refused := 0
	for what: String in ["Z", "Space", "LMB"]:
		_settle()
		main.vitals.mana = 5.0
		var sounds := main.audio.events_fired
		match what:
			"Z": tap(KEY_Z)
			"Space": tap(KEY_SPACE)
			"LMB":
				button(MOUSE_BUTTON_LEFT, MIDDLE, true)
				button(MOUSE_BUTTON_LEFT, MIDDLE, false)
		live_calm()
		refused += int(main.bolts.is_empty() and absf(main.vitals.mana - 5.0) < 0.1 and main.audio.events_fired > sounds)
	check(refused == 3, "without the mana Z, Space and LMB only make a sound")
	main.vitals.mana = 100.0
	wait(30)
	check(main.bolts.is_empty(), "and nothing goes off later, once there is some")

	# A surge does the work of two bolts.
	var guard := main.creatures.guards[0]
	main.reset_lab()
	tap(KEY_4)
	var at := stand_off(guard, 5.0)
	player.teleport_to(ground(at.x, at.y), 0.0)
	tick()
	tick(Vector2.ZERO, false, guard.position, true)
	var ticks := 0
	while not main.bolts.is_empty() and ticks < 120:
		tick()
		ticks += 1
	check(guard.state == Creatures.Guard.COLLAPSED, "one surge fells %s" % guard.name)
	tap(KEY_4)


## Puts the wizard in front of a guard that is wide awake.
func _provoke(guard: Creatures.Guard) -> void:
	main.reset_lab()
	var at := stand_off(guard, 3.0)
	player.teleport_to(ground(at.x, at.y), 0.0)
	tick()


func _blows() -> void:
	title("guards, shield and defeat")
	var pass_on := main.creatures.on_sound_fn
	main.creatures.on_sound_fn = func(event: String, kind: String, pos: Vector3) -> void:
		heard["%s %s" % [kind, event]] = true
		pass_on.call(event, kind, pos)
	var guard := main.creatures.guards[0]
	_provoke(guard)
	var ticks := 0
	while main.vitals.health == main.vitals.max_health and ticks < 600:
		tick()
		ticks += 1
	check(is_equal_approx(main.vitals.health, 100.0 - Creatures.SWING_DAMAGE), "%s lands a blow after %.1f s: %.0f health" % [guard.name, ticks * DT, main.vitals.health])
	check(["skeleton telegraph", "skeleton attack", "skeleton step"].all(func(s: String) -> bool: return heard.has(s)), "and is heard walking, winding up and swinging")

	for key: Key in [KEY_5, KEY_CTRL]:
		_provoke(guard)
		ticks = 0
		while guard.state != Creatures.Guard.TELEGRAPH and ticks < 600:
			tick()
			ticks += 1
		tap(key)
		hold(KEY_CTRL, false)
		var up := main.vitals.is_shielded() and absf(main.vitals.mana - 80.0) < 0.2
		heard.clear()
		for k in 60:
			tick()
		check(up and heard.has("skeleton attack") and main.vitals.health == 100.0,
				"%s raises a shield for 20 mana, which stops the blow" % OS.get_keycode_string(key))
		main.creatures.reset()
		for k in 150:
			tick()
			main.creatures.reset()
		check(not main.vitals.is_shielded(), "    and is gone after 3 s")

	_provoke(guard)
	main.inventory.add_item("moss_tonic", 2)
	main.vitals.health = 10.0
	ticks = 0
	var start := Layout.REGIONS[0].warp_pos as Vector3
	while main.inventory.total_item_count() > 0 and ticks < 600:
		tick()
		ticks += 1
	check(here().distance_to(Vector2(start.x, start.z)) < 0.1 and main.vitals.health == 100.0 and not main.vitals.is_defeated(),
			"at no health the wizard wakes at the overlook, whole")
	check(main.inventory.used_slots() == 0 and _said("You Were Defeated"), "but with an empty satchel, and is told so")


## Whether a toast with this title is up.
func _said(what: String) -> bool:
	return main.hud.toasts.any(func(t: Main.Hud.Toast) -> bool: return t.title.text == what)


## Stands the wizard where F would do this. Returns whether there is such a spot.
func _stand_by(node_id: String, spot: Vector2, near: float, far: float) -> bool:
	hold(KEY_F, false)
	for gap: float in [near, (near + far) * 0.5, far]:
		for k in 24:
			var at := spot + Vector2.from_angle(TAU * k / 24.0) * gap
			if not player.is_open(at.x, at.y):
				continue
			player.teleport_to(ground(at.x, at.y), 0.0)
			live_calm()
			var prompt := main._find_prompt()
			if prompt.get("node_id", prompt.get("chest_id", "")) == node_id:
				rig.jump_to(player.visual_position())
				return true
	return false


func _crystal_of(kind: String) -> Crystals.Crystal:
	for crystal in main.crystals.crystals:
		if crystal.kind == kind:
			return crystal
	return null


func _siphoning() -> void:
	title("crystals")
	main.reset_lab()
	for kind: String in ["miststone", "verdant_shard", "aetherite", "voidglass", "astral_heart"]:
		var crystal := _crystal_of(kind)
		if crystal == null or not _stand_by(crystal.node_id, crystal.at(), 1.9, 2.6):
			check(false, "%s: no way to stand by it" % kind)
			continue
		main.inventory.clear()
		main.vitals.mana = 10.0
		var bar := false
		var beam := false
		var cracks := [0]
		var ticks := 0
		hold(KEY_F, true)
		while not crystal.spent and ticks < 500:
			live_calm()
			ticks += 1
			bar = bar or main.hud.prompt_panel.visible and main.hud.prompt_bar.visible and main.hud.prompt_text.text.begins_with("[Hold F] Siphon")
			beam = beam or main.crystals.beam.visible
			if crystal.cracks != cracks[-1]:
				cracks.append(crystal.cracks)
		var time := ticks * DT
		var gained := main.vitals.mana - 10.0
		check(crystal.spent and absf(time - crystal.spec.siphon_time) < 0.05 and cracks == [0, 1, 2, 3] and bar and beam,
				"%s %s shatters after %.1f s of F, cracking three times" % [crystal.rarity, crystal.spec.name, time])
		check(absf(gained - minf(crystal.spec.mana, 90.0)) < 2.5, "    and gives %.0f mana" % gained)
		live_calm()
		check(not main._busy, "    F has to be let go before it does anything else")
		hold(KEY_F, false)
		for k in 60:
			live_calm()
		_gather()
		check(main.inventory.slots.any(func(s: Dictionary) -> bool: return s.get("item_id", "") == crystal.spec.item_id and s.qty == crystal.fragments),
				"    %d x %s picked up" % [crystal.fragments, crystal.spec.item_id])
		check(_said("%s x1" % Economy.get_item(crystal.spec.item_id).name), "    with a toast each")

	# Letting go, walking and being struck.
	main.reset_lab()
	var gate := _crystal_of("voidglass")
	_stand_by(gate.node_id, gate.at(), 1.9, 2.4)
	hold(KEY_F, true)
	for k in 30:
		live_calm()
	hold(KEY_W, true)
	var pace := 0.0
	for k in 20:
		live_calm()
		pace = maxf(pace, player.velocity.length())
	hold(KEY_W, false)
	check(main._busy and pace > 0.2 and pace <= Player.WALK_SPEED * Main.BUSY_PACE + 0.01, "a siphoning wizard creeps, at %.2f m/s" % pace)
	hold(KEY_F, false)
	live_calm()
	check(not main._busy and not gate.spent and gate.progress > 0.0 and gate.progress < 1.0, "letting go of F ends it early")
	check(_struck_while(gate.node_id, gate.at()), "and so does a blow, until F is pressed anew")


## Holds F with a guard close by. Returns whether its blow stopped what F was doing.
func _struck_while(node_id: String, spot: Vector2) -> bool:
	main.vitals.reset()
	if not _stand_by(node_id, spot, 1.9, 2.4):
		return false
	var guard := main.creatures.guards[0]
	for other in main.creatures.guards:
		if other.awake and (not guard.awake or other.at().distance_to(here()) < guard.at().distance_to(here())):
			guard = other
	hold(KEY_F, true)
	live()
	var ticks := 0
	while main.vitals.health == 100.0 and ticks < 300:
		if ticks == 20:
			for k in 24:
				var at := here() + Vector2.from_angle(TAU * k / 24.0) * 1.7
				if player.is_open(at.x, at.y):
					guard.position = ground(at.x, at.y)
					break
		live()
		ticks += 1
	var was_hit := main.vitals.health < 100.0
	var stopped := not main._busy
	for k in 20:
		live_calm()
	stopped = stopped and not main._busy
	hold(KEY_F, false)
	live_calm()
	hold(KEY_F, true)
	live_calm()
	live_calm()
	var again := main._busy
	hold(KEY_F, false)
	live_calm()
	if not (was_hit and stopped and again):
		note("hit %s, stopped %s, again %s, %s awake %s" % [was_hit, stopped, again, guard.name, guard.awake])
	return was_hit and stopped and again


## Walks over everything that lies about.
func _gather() -> void:
	for drop in main.crystals.drops.duplicate():
		if is_instance_valid(drop) and drop.awake:
			player.teleport_to(drop.position, 0.0)
			for k in 3:
				live_calm()


func _find_chest(id: String) -> Loot.Chest:
	for chest in main.loot.chests:
		if chest.chest_id == id:
			return chest
	return null


## Holds F until the chest is open. Returns how many ticks its lid was on the move.
func _open(chest: Loot.Chest) -> int:
	var moved := 0
	var was := chest.lid_angle()
	hold(KEY_F, true)
	for k in 90:
		live_calm()
		moved += int(not is_equal_approx(chest.lid_angle(), was))
		was = chest.lid_angle()
	hold(KEY_F, false)
	live_calm()
	return moved


func _chests() -> void:
	title("chests")
	main.reset_lab()
	check(main.loot.chests.size() == 4, "4 chests")
	for id: String in ["chest_sanctuary", "chest_hollow", "chest_cove"]:
		var chest := _find_chest(id)
		if not _stand_by(id, Vector2(chest.position.x, chest.position.z), 1.6, 2.4):
			check(false, "%s: no way to stand by it" % id)
			continue
		main.inventory.clear()
		var offered := main.hud.prompt_panel.visible
		var shut := chest.lid_angle()
		var moved := _open(chest)
		var all_in := chest.items.all(func(i: Dictionary) -> bool: return _count(i.item_id) >= i.qty)
		check(offered and chest.looted and chest.is_open() and moved > 20 and absf(chest.lid_angle() - shut) > 45.0,
				"%s opens, its lid swinging for %d ticks to %.0f degrees" % [id, moved, chest.lid_angle()])
		check(all_in and _count("") == _sum(chest.items) and main.hud.toasts.size() > 0, "    %d finds go into the satchel, with toasts" % _count(""))

	# The last one finds no room.
	var last := _find_chest("chest_citadel")
	main.inventory.clear()
	main.inventory.add_item("pilgrim_bell", 999)
	var full := _count("")
	_stand_by(last.chest_id, Vector2(last.position.x, last.position.z), 1.6, 2.4)
	var lying := main.crystals.drops.size()
	_open(last)
	var spilled := 0
	for drop in main.crystals.drops.slice(lying):
		spilled += drop.qty
	var kept := _count("") - full
	check(last.is_open() and spilled > 0 and spilled + kept == _sum(last.items), "a full satchel leaves %d of %d finds lying by the chest" % [spilled, _sum(last.items)])
	check(_said("Satchel Full"), "and says that it is full")
	check(main.inventory.total_weight() <= main.inventory.max_weight + 0.001, "never holding more than %.0f" % main.inventory.max_weight)
	main.inventory.clear()
	player.teleport_to(player.ground_pos + Vector3(0.0, 0.0, 6.0), 0.0)
	for k in 3:
		live_calm()
	_gather()
	check(_count("") == spilled, "with room again they are picked up")


## How many of an item the satchel holds, or of everything for "".
func _count(item_id: String) -> int:
	var sum := 0
	for slot in main.inventory.slots:
		if not slot.is_empty() and (item_id == "" or slot.item_id == item_id):
			sum += slot.qty
	return sum


func _sum(items: Array) -> int:
	return items.reduce(func(sum: int, i: Dictionary) -> int: return sum + i.qty, 0)


func _satchel() -> void:
	title("satchel")
	main.reset_lab()
	wait(3)
	var ui := main.inventory_ui
	for item: String in ["ash_scroll", "mana_phial", "void_prism", "frag_miststone", "moss_tonic"]:
		main.inventory.add_item(item, 1 if item == "void_prism" else 2)
	var from := here()
	var seed_was := main.expedition_seed
	tap(KEY_TAB)
	check(ui.is_open() and ui.visible, "Tab opens it")
	hold(KEY_W, true)
	tap(KEY_Z)
	tap(KEY_5)
	tap(KEY_R)
	hold(KEY_F, true)
	button(MOUSE_BUTTON_LEFT, Vector2(20, 400), true)
	button(MOUSE_BUTTON_LEFT, Vector2(20, 400), false)
	for k in 30:
		live_calm()
	hold(KEY_W, false)
	hold(KEY_F, false)
	check(here().distance_to(from) < 0.01 and main.bolts.is_empty() and not main.vitals.is_shielded() and main.expedition_seed == seed_was,
			"the wizard neither walks nor casts, and R waits")

	# The cells find their places on the next frame.
	await process_frame
	await process_frame
	var at := ui.cells[1].get_global_rect().get_center()
	point(at)
	button(MOUSE_BUTTON_LEFT, at, true)
	button(MOUSE_BUTTON_LEFT, at, false)
	check(ui.selected == 1 and ui.name_label.text == "Mana Phial" and main.bolts.is_empty(), "a click picks out the %s" % ui.name_label.text)
	main.vitals.mana = 20.0
	ui.use_button.pressed.emit()
	check(absf(main.vitals.mana - 55.0) < 0.5 and _count("mana_phial") == 1, "Use drinks one, for %.0f mana" % main.vitals.mana)
	main.vitals.health = 50.0
	main.vitals.stamina = 10.0
	ui.select_slot(4)
	ui.use_button.pressed.emit()
	check(main.vitals.health == 75.0 and main.vitals.stamina == 60.0 and _count("moss_tonic") == 1, "and a Moss Tonic, for health and stamina")

	ui.value_button.pressed.emit()
	var worth: Array = _packed().map(func(s: Dictionary) -> int: return Economy.sell_price(s.item_id))
	check(worth.size() == 5 and _falls(worth), "sorted by value: %s" % str(worth))
	ui.rarity_button.pressed.emit()
	check(_falls(_packed().map(func(s: Dictionary) -> int: return Economy.RARITIES[Economy.get_item(s.item_id).rarity].rank)), "sorted by rarity: %s" % ", ".join(_packed().map(func(s: Dictionary) -> String: return s.item_id)))

	var slot := main.inventory.slots.find_custom(func(s: Dictionary) -> bool: return s.get("item_id", "") == "void_prism")
	ui.select_slot(slot)
	var lying := main.crystals.drops.size()
	ui.drop_button.pressed.emit()
	for k in 40:
		live_calm()
	check(_count("void_prism") == 0 and main.crystals.drops.size() == lying + 1 and main.crystals.drops[-1].item_id == "void_prism", "Drop lays the Void Prism on the ground, where it stays")

	var volumes := main.audio.get_bus_volumes()
	var bus := AudioServer.get_bus_index("SFX")
	var loud := ui.sliders[2].value
	ui.sliders[2].value = 25.0
	check(ui.sliders.size() == 5 and volumes.size() == 5 and AudioServer.get_bus_volume_db(bus) < -6.0, "5 sliders, and the one for effects turns them down to %.1f dB" % AudioServer.get_bus_volume_db(bus))
	ui.sliders[2].value = loud

	var lit := func(buttons: Array[Button]) -> int: return buttons.find_custom(func(b: Button) -> bool: return b.button_pressed)
	var visual := main.ascii.mode
	tap(KEY_N)
	check(ui.is_open() and main.audio.music_index == 1 and lit.call(ui.music_buttons) == 1, "N changes the music here too, and the audio lab shows it")
	at = ui.music_buttons[0].get_global_rect().get_center()
	point(at)
	button(MOUSE_BUTTON_LEFT, at, true)
	button(MOUSE_BUTTON_LEFT, at, false)
	check(main.audio.music_index == 0 and lit.call(ui.music_buttons) == 0, "a click there changes it back")
	tap(KEY_G)
	check(lit.call(ui.ascii_buttons) == 0 and ui.ascii_buttons[3].get_theme_color("font_color") == Main.Hud.CYAN, "G moves what Auto comes down to")
	ui.ascii_buttons[1].pressed.emit()
	tap(KEY_G)
	tap(KEY_G)
	check(main.ascii.mode == visual and main.audio.get_ascii_audio_mode().effective_label == "Organic" and lit.call(ui.ascii_buttons) == 1, "but not a mode picked by hand")
	ui.ascii_buttons[0].pressed.emit()
	ui.voice_button.pressed.emit()
	check(main.audio.voice_player.playing and ui.voice_label.text == "Hacker: Sector 01", "Voice Test lets the hacker speak")
	main.audio.voice_player.stop()

	tap(KEY_TAB)
	check(not ui.is_open(), "Tab shuts it")
	tap(KEY_TAB)
	tap(KEY_ESCAPE)
	check(not ui.is_open() and not leaving, "and so does Esc, without leaving")
	live_calm()
	player.teleport_to(player.ground_pos + Vector3(-2.5, 0.0, 0.0), 0.0)
	live_calm()
	_gather()
	check(_count("void_prism") == 1, "coming back for the Void Prism picks it up")


func _packed() -> Array:
	return main.inventory.slots.filter(func(s: Dictionary) -> bool: return not s.is_empty())


func _falls(row: Array) -> bool:
	for k in range(1, row.size()):
		if row[k] > row[k - 1]:
			return false
	return not row.is_empty()


func _extraction() -> void:
	title("extraction")
	main.reset_lab()
	main.inventory.add_item("frag_aetherite", 2)
	main.inventory.add_item("cobalt_mirror", 1)
	main.inventory.add_item("ash_scroll", 3)
	var worth: int = main.inventory.total_value()
	var stone := Vector2(main.loot.waystone_pos.x, main.loot.waystone_pos.z)
	check(_stand_by("waystone", stone, 1.8, 3.2), "the waystone offers a way out")
	hold(KEY_F, true)
	for k in 120:
		live_calm()
	var part := main.loot.extraction_progress
	check(main._busy and absf(part - 0.4) < 0.02 and main.hud.prompt_bar.visible and main.hud.prompt_text.text.contains("Waystone"), "after 2 s of F it is %.0f%% open" % (part * 100.0))
	check(main.audio.in_tension, "which is a tense time for the music")
	hold(KEY_F, false)
	live_calm()
	check(main.loot.extraction_progress == 0.0 and not main._busy and _count("") == 6, "letting go closes it and keeps the satchel")
	var ticks := 0
	hold(KEY_F, true)
	while not main.loot.is_extracted and ticks < 400:
		live_calm()
		ticks += 1
	check(main.loot.is_extracted and absf(ticks * DT - Loot.CHANNEL_TIME) < 0.05, "held for %.1f s it takes the wizard out" % (ticks * DT))
	var ledger := main.ledger
	check(ledger.expeditions_completed == 1 and _stashed() == 6 and ledger.stash_value() == worth and ledger.gold == 0, "6 finds worth %d g are in the bank" % ledger.stash_value())
	check(main.inventory.used_slots() == 0 and main.hud.summary_panel.visible, "the satchel is empty and the summary is up")
	live_calm()
	check(not main.audio.in_tension, "and the tension gone")
	var from := here()
	hold(KEY_W, true)
	tap(KEY_Z)
	for k in 30:
		live_calm()
	hold(KEY_W, false)
	hold(KEY_F, false)
	check(here().distance_to(from) < 0.01 and main.bolts.is_empty() and ledger.expeditions_completed == 1, "nothing else happens behind it")
	tap(KEY_ESCAPE)
	live_calm()
	check(not main.hud.summary_panel.visible and not leaving, "Esc puts it away without leaving")
	hold(KEY_F, true)
	for k in 30:
		live_calm()
	hold(KEY_F, false)
	live_calm()
	check(not main._busy, "and this run is over: the waystone stays quiet")

	tap(KEY_TAB)
	main.inventory_ui.sell_button.pressed.emit()
	check(ledger.gold == worth and ledger.stash.is_empty(), "Sell turns the stash into %d gold" % ledger.gold)
	tap(KEY_TAB)
	var time := FileAccess.get_modified_time(profile) if FileAccess.file_exists(profile) else 0
	check(time == profile_time and not ledger.persist, "and the real profile is untouched")


func _stashed() -> int:
	return main.ledger.stash.values().reduce(func(sum: int, qty: int) -> int: return sum + qty, 0)


func _next_run() -> void:
	title("the next expedition")
	main.inventory.add_item("river_charm", 1)
	main.ledger.bank_expedition(main.inventory)
	main.inventory.add_item("ash_scroll", 1)
	var gold := main.ledger.gold
	var seed_was := main.expedition_seed
	tap(KEY_R)
	check(main.expedition_seed == seed_was + 1 and main.crystals.expedition_seed == main.expedition_seed and main.loot.expedition_seed == main.expedition_seed, "R sets out on expedition %d" % main.expedition_seed)
	check(main.crystals.crystals.all(func(c: Crystals.Crystal) -> bool: return not c.spent) and main.crystals.drops.is_empty()
			and main.loot.chests.all(func(c: Loot.Chest) -> bool: return not c.looted) and not main.loot.is_extracted, "every crystal whole, every chest shut, the waystone lit")
	check(main.inventory.used_slots() == 0 and main.ledger.gold == gold and _stashed() == 1, "the satchel empty, the stash and %d gold kept" % gold)
	main.expedition_seed = seed_was
	main.reset_lab()


func _sound() -> void:
	title("sound")
	var stats := main.audio.get_stats()
	check(stats.unknown_events == 0, "%d sounds played, none of them unknown" % stats.events_fired)
	check(["Master", "Ambience", "SFX", "Music", "UI"].all(func(b: String) -> bool: return AudioServer.get_bus_index(b) >= 0), "on 5 buses")
	# One place in the lab makes sound. Everything else asks it to.
	var strays: Array[String] = []
	for kind: String in ["AudioStreamPlayer", "AudioStreamPlayer2D", "AudioStreamPlayer3D"]:
		for voice in root.find_children("*", kind, true, false):
			if not main.audio.is_ancestor_of(voice):
				strays.append(str(voice.get_path()))
	check(strays.is_empty(), "every voice belongs to CozyAudio %s" % ", ".join(strays))
	var places := {}
	for k in 4:
		main.warp_to(k)
		wait(10)
		places[main.audio.region] = main.audio.get_stats().active_beds.size() > 0
	check(places.size() == 4 and places.values().all(func(on: bool) -> bool: return on), "and all four regions have their own air: %s" % ", ".join(places.keys()))
	main.reset_lab()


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


## The same for the showcase, which has the overlay in the picture as well.
func _showcase() -> void:
	title("showcase shots")
	root.size = Showcase.CAPTURE_SIZE
	for shot in Showcase.SHOTS:
		Showcase.pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			Showcase.play(main, shot, left)
		# The overlay is laid out on the next frame.
		await process_frame
		await process_frame
		var hud := main.hud
		var ready := rig.is_settled() and here().distance_to(shot.at) < 0.25 and hud.vitals_panel.visible
		var missing: Array[String] = []
		var covers: Array[Control] = [hud.panel, hud.banner, hud.vitals_panel, hud.prompt_panel]
		covers.append_array(hud.toasts)
		for spot: String in shot.shows:
			var at := in_window(shot.shows[spot])
			if not Rect2(Vector2(60, 60), Vector2(Showcase.CAPTURE_SIZE) - Vector2(120, 120)).has_point(at):
				missing.append("%s is out of the picture" % spot)
			elif not is_clear(rig.active_camera().global_position, shot.shows[spot], 1.5):
				missing.append("%s is behind something" % spot)
			for cover in covers:
				if cover.visible and cover.get_global_rect().has_point(at):
					missing.append("%s is under %s" % [spot, cover.name])
		var what := ""
		match shot.scene:
			"siphon":
				var part: float = main._find_prompt().get("progress", 0.0)
				ready = ready and main._busy and part > 0.66 and part < 0.85 and main.crystals.beam.visible and hud.prompt_bar.visible \
						and main.vitals.health < 100.0 and main.vitals.stamina < 100.0 and main.vitals.mana < 100.0
				what = "a siphon at %.0f%%, with the beam, the bars and F's own" % (part * 100.0)
			"satchel":
				ready = ready and main.inventory_ui.is_open() and main.inventory.used_slots() == main.inventory.max_slots \
						and _count("") == _sum_of(Showcase.PACKED) and main.ledger.stash.size() > 0 \
						and main.inventory_ui.card.size.x > 400.0 and Rect2(Vector2.ZERO, Showcase.CAPTURE_SIZE).encloses(main.inventory_ui.card.get_global_rect())
				what = "%d of %d slots, the stash and the mixer" % [main.inventory.used_slots(), main.inventory.max_slots]
			"waystone":
				var part := main.loot.extraction_progress
				ready = ready and main._busy and part > 0.3 and part < 0.9 and _find_chest("chest_cove").is_open() and hud.toasts.size() >= 2 \
						and hud.toasts.all(func(t: Main.Hud.Toast) -> bool: return t.age < 2.6)
				what = "the open chest, the waystone at %.0f%% and %d toasts" % [part * 100.0, hud.toasts.size()]
		check(ready and missing.is_empty(), "%s shows %s" % [shot.id, what])
		for line in missing:
			note(line)
	root.size = WINDOW
	main.reset_lab()
	main.set_style(Style.Style.HYBRID)
	tick()


func _sum_of(items: Dictionary) -> int:
	return items.values().reduce(func(sum: int, qty: int) -> int: return sum + qty, 0)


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
