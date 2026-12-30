extends SceneTree
## Plays the finished cozy lab from start to Esc, without a window: the cameras, the spells, a
## whole expedition, from the first siphon to the bank, Oracle's Bastion from the gate to the
## vault, and the workshops, the Safe Pocket, the goblins' burrow and the wizard's standing
## with the Oracles. Keys and mouse go in as real input events. Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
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
const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Guards := preload("res://cozy_lab/scripts/cozy_guards.gd")
const Foraging := preload("res://cozy_lab/scripts/cozy_foraging.gd")
const Capture := preload("res://cozy_lab/tools/capture_cozy_matrix.gd")
const Showcase := preload("res://cozy_lab/tools/capture_extraction_showcase.gd")
const Phase5 := preload("res://cozy_lab/tools/capture_phase5_showcase.gd")
const Phase6 := preload("res://cozy_lab/tools/capture_phase6_showcase.gd")
const Phase7 := preload("res://cozy_lab/tools/capture_phase7_redesign.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const DT := 1.0 / 60.0
const WINDOW := Vector2i(1440, 810)
const MIDDLE := Vector2(720, 405)
const DIORAMA := CameraRig.Mode.DIORAMA_25D
const SHOULDER := CameraRig.Mode.THIRD_PERSON_OTS
const EYES := CameraRig.Mode.FIRST_PERSON
## Places in the Bastion, in its own frame.
const GATE := Vector3(0.0, 0.0, 0.0)  ## the mouth of the gatehouse
const CAVERN := Vector3(0.0, 2.0, -17.0)
const HALL := Vector3(0.0, 0.0, -30.6)
const SANCTUM := Vector3(5.6, 14.0, -34.6)
## What a new player knows.
const BASIC_SPELLS: Array[String] = ["arcane_bolt", "aether_surge", "arcane_aegis"]

## On foot through the Bastion, as x and z in its own frame: from the gate to the great hall and
## the foot of the first stair, from landing to landing after it, and up to its two back doors.
const TO_CAVERN: Array[Vector2] = [Vector2(0.0, 0.0), Vector2(0.0, -9.0), Vector2(0.0, -17.0)]
const TO_HALL: Array[Vector2] = [Vector2(0.0, -24.0), Vector2(0.0, -30.6)]
const TO_EAST_DOOR: Array[Vector2] = [Vector2(12.0, -31.0), Vector2(24.0, -31.0), Vector2(34.0, -31.0), Vector2(43.0, -31.0)]
const TO_STAIR_1: Array[Vector2] = [Vector2(-11.0, -31.0), Vector2(-11.5, -24.5), Vector2(-14.0, -25.0)]
const TO_STAIR_2: Array[Vector2] = [Vector2(-11.5, -24.0), Vector2(-11.0, -33.0), Vector2(0.0, -33.0), Vector2(0.0, -43.5),
	Vector2(12.0, -43.5), Vector2(19.8, -43.0), Vector2(18.0, -45.0)]
const TO_POSTERN: Array[Vector2] = [Vector2(-11.5, -24.0), Vector2(-11.5, -34.0), Vector2(-11.5, -40.0), Vector2(-22.0, -40.0),
	Vector2(-33.0, -40.0), Vector2(-43.0, -40.0)]
const TO_ORB: Array[Vector2] = [Vector2(20.3, -42.5), Vector2(12.0, -41.5), Vector2(5.6, -41.6), Vector2(5.6, -34.6)]
const TO_BALCONY: Array[Vector2] = [Vector2(0.0, -32.6), Vector2(0.0, -20.0), Vector2(0.0, -7.0)]
const FROM_BALCONY: Array[Vector2] = [Vector2(0.0, -20.0), Vector2(0.0, -32.6), Vector2(5.6, -34.6), Vector2(5.6, -41.6)]
const TO_VAULT: Array[Vector2] = [Vector2(0.0, -44.0), Vector2(-12.6, -39.8), Vector2(-17.0, -39.8), Vector2(-17.0, -46.0)]
## And in the world: along the island's edge from the east door, and down the ridge from the postern.
const EAST_TRAIL: Array[Vector2] = [Vector2(69.0, -6.8), Vector2(69.6, -2.0), Vector2(66.0, 4.0), Vector2(58.6, 9.4),
	Vector2(50.4, 12.6), Vector2(42.6, 15.6), Vector2(38.4, 16.2), Vector2(34.6, 14.4), Vector2(31.4, 11.8)]
const RIDGE_ROAD: Array[Vector2] = [Vector2(13.2, -75.4), Vector2(8.6, -77.6), Vector2(3.6, -76.6), Vector2(0.6, -72.4),
	Vector2(-3.4, -70.6), Vector2(-7.6, -69.0), Vector2(-8.6, -64.6), Vector2(-11.6, -61.4)]

var main: Main
var rig: CameraRig
var player: Player
var watch := Watch.new()
var failed := 0
var leaving := false
var shapes := {}                    ## the triangles of a mesh, by the mesh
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
	create_timer(600.0).timeout.connect(func() -> void:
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
	_finds()
	_bastion()
	_pages()
	_wardens()
	_theft()
	_foraging()
	_pickpocket()
	_tug_warning()
	_encumbrance()
	_raiders()
	_far_waystone()
	_fresh_start()
	_safe_pocket()
	_workshops()
	_focus()
	_spellwork()
	_scrolls()
	_staff_butt()
	_oracles()
	_burrow()
	_art_versions()
	_sound()
	_shots()
	await _showcase()
	await _phase5_showcase()
	await _phase6_showcase()
	await _phase7_showcase()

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


## A place in the Bastion, seen from above.
func indoors(at: Vector3) -> Vector2:
	var spot := Castle.local_to_world(at)
	return Vector2(spot.x, spot.z)


## A way through the Bastion as one through the world.
func through(way: Array[Vector2]) -> Array[Vector2]:
	var stops: Array[Vector2] = []
	for stop in way:
		stops.append(indoors(Vector3(stop.x, 0.0, stop.y)))
	return stops


## Whether there is masonry within 6 m over the wizard's head.
func is_roofed() -> bool:
	return range(20, 80).any(func(k: int) -> bool: return main.castle.is_solid_at(player.ground_pos + Vector3.UP * k * 0.1))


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
		if main._is_stone(from + way * gone):
			return false
		gone += 0.1
	return true


## The first thing drawn between two spots, short of the last `spare` meters, or "". The wizard
## counts too. Walls are built rougher than they look, so indoors this is the finer sieve.
func hidden_by(from: Vector3, to: Vector3, spare: float) -> String:
	for mesh: MeshInstance3D in main.world_viewport.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree() or mesh.mesh == null or not (mesh.global_transform * mesh.get_aabb()).grow(0.05).intersects_segment(from, to):
			continue
		if not shapes.has(mesh.mesh):
			shapes[mesh.mesh] = mesh.mesh.generate_triangle_mesh()
		if shapes[mesh.mesh] == null:
			continue
		var back := mesh.global_transform.affine_inverse()
		var hit: Dictionary = shapes[mesh.mesh].intersect_segment(back * from, back * to)
		if not hit.is_empty() and from.distance_to(mesh.global_transform * hit.position) < from.distance_to(to) - spare:
			return "%s/%s" % [mesh.get_parent().name, mesh.name]
	return ""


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
	var main_scene := str(ProjectSettings.get_setting("application/run/main_scene"))
	check(main_scene == SCENE or main_scene == "res://cozy_lab/world_v8/world_v8_main.tscn", "the game starts with Cozy Lab or World V8 (%s)" % main_scene)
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
	check(player.ground_pos.distance_to(Vector3(12.2, 0.4, 20.0)) < 0.05, "south of the hearth, with the whole court around")
	var ahead := Vector2(-sin(start.warp_yaw), -cos(start.warp_yaw))
	check(["hearth", "bridge", "citadel"].all(func(what: String) -> bool:
			var to: Vector2 = {"hearth": Vector2(12.2, 16.2), "bridge": Vector2(4.3, 3.0), "citadel": indoors(GATE)}[what]
			return absf(rad_to_deg(ahead.angle_to(here().direction_to(to)))) < 31.0), "facing the hearth, the bridge and the citadel")
	check(main.regions.region_roots.size() == 8 and status.total == 8 and status.active >= 3, "8 regions, %d awake" % status.active)
	check(main.regions.missing_models.is_empty(), "with every model there")
	var far := main.horizon.get_stats()
	check(main.horizon.name == "CozyHorizon" and far.triangles > 18000 and far.triangles < 20000 and far.lights == 0,
			"CozyHorizon has %d triangles and %d lights" % [far.triangles, far.lights])
	var beasts := main.creatures.get_stats()
	check(beasts.count == 14 and beasts.skeletons == 4 and beasts.archetypes == {"scavenger": 3, "thief": 3, "aggressive": 4},
			"4 skeletons and %d goblins: %s" % [beasts.goblins, beasts.archetypes])
	check(main.castle.get_stats().triangles > 0 and main.guards.get_stats().guards == 5 and not main.guards.is_faction_hostile(),
			"Oracle's Bastion stands, with 5 wardens who mean no harm")
	check(main.foraging.get_stats().total == 43, "43 plants to pick")
	var glyphs := main.ascii.get_stats()
	check(glyphs.glyphs == 306 and ["root_hollow", "waystone_cove", "briar_deep"].all(
			func(id: String) -> bool: return glyphs.features.get("ChestShimmer_" + id, 0) == 12),
			"%d ASCII glyphs, 12 of them over each of the scenery's three chests" % glyphs.glyphs)
	check(main.regions.light_pool.size() <= 10, "%d pooled lights, %d lit" % [main.regions.light_pool.size(), main.regions.get_stats().lights_on])
	check(main.hud.banner_name.text == start.name.to_upper(), "the banner says %s" % main.hud.banner_name.text)

	check(rig.persp_camera.far >= 420.0 and rig.iso_camera.far >= 300.0, "the cameras see %d and %d m" % [rig.persp_camera.far, rig.iso_camera.far])
	check(rig.mode == DIORAMA and main.style.style == Style.Style.HYBRID and main.ascii.mode == AsciiFx.AsciiMode.SUBTLE and outline_follows(),
			"it opens as a Hybrid diorama with subtle ASCII")
	var inside: Array[Node] = [main.regions, main.horizon, rig, player, main.creatures, main.ascii, main.bolts_root, main.moon,
			main.vitals, main.crystals, main.loot, main.audio, main.castle, main.guards, main.foraging,
			main.sanctuary_hub, main.burrows, main.spells, main.melee]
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
	var keys: Array[Key] = [KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5, KEY_F6, KEY_F7, KEY_F8]
	for mode: int in [DIORAMA, SHOULDER, EYES]:
		rig.set_mode(mode, true)
		var right := 0
		var counts: Array[int] = []
		for k in 8:
			var region := Layout.REGIONS[k]
			tap(keys[k])
			tick()
			var status := main.regions.get_region_status()
			counts.append(status.active)
			right += int(here().distance_to(Vector2(region.warp_pos.x, region.warp_pos.z)) < 0.5 and status.current_id == region.id
					and rig.mode == mode and outline_follows() and main.hud.banner_name.text == region.name.to_upper()
					and main.hud.banner_info.text == "%d / 8 Regions Loaded" % status.active)
		check(right == 8 and counts.min() >= 3, "%s: F1 to F8 lead to all eight, with %s of 8 awake" % [CameraRig.MODE_NAMES[mode], str(counts)])


func _walking() -> void:
	title("on foot")
	# From the court round the hearth, over the bridge and through the cavern, over the shoulder.
	main.reset_lab()
	rig.set_mode(SHOULDER, true)
	var names := {}
	var fewest := 8
	var jump := 0.0
	var door := indoors(GATE)
	var stops: Array[Vector2] = [Vector2(9.0, 17.6), Vector2(8.6, 12.4), Vector2(5.0, 8.4), Vector2(2.64, 5.99), Vector2(4.3, 2.9),
			Vector2(5.96, -0.25), Vector2(6.6, -3.5), Vector2(8.0, -5.5), Vector2(9.2, -8.6), Vector2(12.0, -12.0)]
	stops.append_array(through(TO_CAVERN + TO_HALL))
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
			gate = minf(gate, here().distance_to(door))
			under = under or main.cur_floor == 0 and is_roofed()
		if here().distance_to(stop) > 0.35:
			note("stuck at %s on the way to %s" % [here(), stop])
			break
		reached += 1
	check(reached == stops.size(), "%d of %d stops from the hearth to the great hall" % [reached, stops.size()])
	check(gate < 0.4 and under and main.cur_floor == 1, "through the gate, %.2f m from its middle, and the vaulted cavern" % gate)
	check(names.has(Layout.REGIONS[0].name.to_upper()) and names.has(Layout.REGIONS[1].name.to_upper()), "the banner changes on the way: %s" % ", ".join(names.keys()))
	check(fewest >= 3, "never fewer than %d of 8 regions awake" % fewest)
	check(jump <= Player.SPRINT_SPEED * DT + 0.001, "without a jump, %.3f m a tick at most" % jump)
	check(not main._is_stone(rig.persp_camera.global_position), "and the camera is not in a wall")


func _reveal() -> void:
	title("reveal")
	main.reset_lab()
	tick()
	var systems := {"regions": main.regions, "horizon": main.horizon, "player": player, "camera rig": rig, "creatures": main.creatures,
			"ASCII": main.ascii, "style": main.style, "overlay": main.hud, "vitals": main.vitals, "crystals": main.crystals,
			"loot": main.loot, "satchel": main.inventory_ui, "plants": main.foraging,
			"workshops": main.sanctuary_hub, "their card": main.hub_ui, "burrows": main.burrows, "spells": main.spells}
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
	hold(KEY_A, true)
	hold(KEY_SHIFT, true)
	for k in 20:
		live()
	var pace := player.velocity.length()
	hold(KEY_SHIFT, false)
	hold(KEY_A, false)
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
	var thrusts := main.melee.thrusts_total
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
	check(main.melee.thrusts_total > thrusts, "and thrust the staff instead")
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
## `floor_y` picks the floor inside the castle; outdoors it is the ground.
func _stand_by(node_id: String, spot: Vector2, near: float, far: float, floor_y := NAN) -> bool:
	hold(KEY_F, false)
	for share: float in [0.0, 0.5, 1.0, 0.25, 0.75]:
		var gap := lerpf(near, far, share)
		for k in 48:
			var at := spot + Vector2.from_angle(TAU * k / 48.0) * gap
			var foot := ground(at.x, at.y) if is_nan(floor_y) else Vector3(at.x, floor_y, at.y)
			player.ground_pos.y = foot.y
			if not player.is_open(at.x, at.y):
				continue
			player.teleport_to(foot, 0.0)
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
	check(main.loot.chests.size() == 14, "%d chests" % main.loot.chests.size())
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
	var last := _find_chest("chest_fen")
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


# Oracle's Bastion and the outer regions

## Walks through these spots as a player would. Returns "" or where it got stuck.
func _walk(way: Array[Vector2], seen := {}) -> String:
	for stop in way:
		var ticks := 0
		while here().distance_to(stop) > 0.2 and ticks < 600:
			var was := player.ground_pos
			# The stick is let up near a stop, or the wizard would circle it.
			tick(input_to(stop) * clampf(here().distance_to(stop) / 0.5, 0.35, 1.0))
			main.creatures.reset()
			ticks += 1
			seen["step"] = maxf(seen.get("step", 0.0), absf(player.ground_pos.y - was.y))
			seen["wall"] = seen.get("wall", 0) + int(main._is_stone(rig.active_camera().global_position))
			seen[main.cur_floor] = main.hud.banner_info.text
		if here().distance_to(stop) > 0.2:
			return "stuck at %s on the way to %s" % [player.ground_pos, stop]
	return ""


## Once around a spiral stair, from its landing on one floor to its landing on the next, in the
## Bastion's own frame. The way up turns against the clock.
func _spiral(which: int, up: bool) -> Array[Vector2]:
	var stair := Castle.STAIRS[which]
	var centre := Vector2(stair.x, stair.z)
	var way: Array[Vector2] = []
	for i in 37:
		way.append(centre + Vector2.from_angle(stair.door - TAU * i / 36.0) * 2.0)
	if not up:
		way.reverse()
	return way


## Puts the wizard down on a floor of the castle and lets the view catch up.
func _stand_in(at: Vector3, yaw := 0.0) -> void:
	player.teleport_to(at, yaw)
	rig.jump_to(player.visual_position(), yaw)
	tick()


func _finds() -> void:
	title("everything there is to find")
	main.reset_lab()
	check(main.crystals.crystals.size() == 20, "%d crystals" % main.crystals.crystals.size())
	for anchor in main.castle.get_chest_anchors():
		var chest := _find_chest(anchor.id)
		check(chest != null and chest.position.distance_to(anchor.pos) < 0.01 and chest.is_guarded == anchor.protected and chest.level == anchor.floor,
				"%s stands on floor %d at %s%s" % [anchor.id, anchor.floor, anchor.pos, ", watched" if anchor.protected else ""])
	for anchor in main.castle.get_crystal_anchors():
		check(main.crystals.crystals.any(func(c: Crystals.Crystal) -> bool: return c.position.distance_to(anchor.pos) < 0.01),
				"a crystal grows at %s" % anchor.pos)

	var lost: Array[String] = []
	for chest in main.loot.chests:
		var inside := main.castle.current_floor_for(chest.position) > 0
		if not _stand_by(chest.chest_id, Vector2(chest.position.x, chest.position.z), 1.6, 2.2, chest.position.y if inside else NAN):
			lost.append(chest.chest_id)
		elif chest.items.is_empty():
			lost.append(chest.chest_id + " (empty)")
	check(lost.is_empty(), "every chest can be reached and holds something %s" % ", ".join(lost))
	lost.clear()
	for crystal in main.crystals.crystals:
		var inside := main.castle.current_floor_for(crystal.position) > 0
		if not _stand_by(crystal.node_id, crystal.at(), 1.7, 2.4, crystal.position.y if inside else NAN):
			lost.append(crystal.node_id)
	check(lost.is_empty(), "every crystal can be reached %s" % ", ".join(lost))
	lost.clear()
	for plant in main.foraging.plants:
		if not _stand_by(plant.node_id, Vector2(plant.position.x, plant.position.z), 0.7, 2.1):
			lost.append(plant.node_id)
	check(lost.is_empty(), "every plant can be reached %s" % ", ".join(lost))
	var rares := []
	for id: String in ["castle_f2_secret", "castle_f2_library", "castle_f3_reliquary", "castle_f3_astrolabe"]:
		rares.append_array(_find_chest(id).items.map(func(i: Dictionary) -> String: return i.item_id))
	check(["oracle_codex_folio", "astral_ward_grimoire", "sector_zero_astrolabe"].all(func(id: String) -> bool: return id in rares),
			"the Bastion's own treasures are in it: %s" % ", ".join(rares))


func _bastion() -> void:
	title("up through the Bastion")
	main.reset_lab()
	rig.set_mode(SHOULDER, true)
	_stand_in(Castle.local_to_world(GATE + Vector3(0.0, 0.0, 3.0)))
	check(main.cur_floor == 0 and main.hud.banner_info.text.ends_with("/ 8 Regions Loaded"), "outside the gate the banner counts regions")
	var seen := {}
	var stuck := _walk(through(TO_CAVERN), seen)
	check(stuck.is_empty() and main.cur_floor == 0 and is_roofed() and absf(player.ground_pos.y - Castle.local_to_world(CAVERN).y) < 0.15,
			"the cavern behind it climbs to %.1f m under its vault %s" % [player.ground_pos.y, stuck])
	check(main.hud.banner_name.text == Layout.REGIONS[1].name.to_upper(), "    %s: %s" % [main.hud.banner_name.text, main.hud.banner_info.text])
	_climb({
		"down into the great hall": [TO_HALL, 1],
		"up the first stair": [TO_STAIR_1 + _spiral(0, true), 2],
		"across the library and up the second": [TO_STAIR_2 + _spiral(1, true), 3],
		"round the orb": [TO_ORB, 3],
		"out on the overlook": [TO_BALCONY, 3],
		"back in and into the vault": [FROM_BALCONY + TO_VAULT, 3],
	}, seen)
	wait(70)
	check(main.guards.get_stats().warnings > 0 and not main.guards.is_faction_hostile() and main.vitals.health == 100.0,
			"a warden asks the wizard to step back, no more")

	# The back doors, both ways.
	_stand_in(Castle.local_to_world(HALL), deg_to_rad(-135.0))
	_climb({"by the east tunnel": [TO_EAST_DOOR, 1]}, seen)
	stuck = _walk(EAST_TRAIL, seen)
	_check_outside("and out along the island's edge to the fen", "emerald_fen", stuck)
	var back := EAST_TRAIL.duplicate()
	back.reverse()
	stuck = _walk(back, seen)
	check(stuck.is_empty() and main.cur_floor == 0, "back up to the east door %s" % stuck)
	back = TO_EAST_DOOR.duplicate()
	back.reverse()
	back.append(Vector2(HALL.x, HALL.z))
	_climb({"and in by it": [back, 1]}, seen)

	_climb({
		"up to the library again": [TO_STAIR_1 + _spiral(0, true), 2],
		"by the north postern": [TO_POSTERN, 2],
	}, seen)
	stuck = _walk(RIDGE_ROAD, seen)
	_check_outside("and down the ridge road to the moor", "oracle_highlands", stuck)
	var stone := main.regions.get_waystone_positions()[1]
	stuck = _walk([Vector2(-11.2, -58.4)] as Array[Vector2], seen)
	check(stuck.is_empty() and Vector2(stone.x, stone.z).distance_to(Vector2(-14.0, -58.0)) < 0.1 and main._find_prompt().get("kind", "") == "waystone",
			"where the second waystone is %.1f m off, ready to use %s" % [here().distance_to(Vector2(stone.x, stone.z)), stuck])
	back = RIDGE_ROAD.duplicate()
	back.reverse()
	stuck = _walk(back, seen)
	check(stuck.is_empty() and main.cur_floor == 0, "back up to the postern %s" % stuck)
	back = TO_POSTERN.duplicate()
	back.reverse()
	_climb({"and in by it": [back, 2], "down the first stair": [_spiral(0, false), 1]}, seen)
	check(seen.step < 0.2 and seen.wall == 0, "with no step over %.2f m, and the camera in a wall for %d ticks" % [seen.step, seen.wall])

	rig.set_mode(DIORAMA, true)
	_stand_in(Castle.local_to_world(HALL))
	check(not main.castle.is_part_shown("Floor2") and not main.castle.is_part_shown("Roof") and main.castle.is_part_shown("Floor1"),
			"from above, the floors over the hall are cut away")
	rig.set_mode(SHOULDER, true)
	tick()
	check(main.castle.is_part_shown("Floor2") and main.castle.is_part_shown("Roof"), "over the shoulder they are not")
	var bolt_from := player.ground_pos + Vector3.UP
	check(main._is_stone(Castle.local_to_world(Vector3(-24.5, 2.0, -40.0))) and main.castle.solid_hit(bolt_from, Castle.local_to_world(Vector3(-30.0, 1.0, -36.0))) != null,
			"walls stop what flies at them")


## Walks one leg after another through the Bastion. Each is a way in its frame and the floor it
## leads to, which the banner and the sound have to know about.
func _climb(legs: Dictionary, seen: Dictionary) -> void:
	for leg: String in legs:
		var way: Array[Vector2] = []
		way.assign(legs[leg][0])
		var stuck := _walk(through(way), seen)
		var level: int = legs[leg][1]
		check(stuck.is_empty() and main.cur_floor == level and absf(player.ground_pos.y - Guards.LEVELS[level - 1]) < 0.05,
				"%s to floor %d, %.1f m up %s" % [leg, main.cur_floor, player.ground_pos.y, stuck])
		check(main.hud.banner_info.text == main.castle.get_floor_label(level) and main.hud.banner_name.text == Layout.REGIONS[1].name.to_upper()
				and main.audio._floor == level, "    %s: %s" % [main.hud.banner_name.text, main.hud.banner_info.text])


## After a way out of the Bastion: on the ground, in this region.
func _check_outside(what: String, region: String, stuck: String) -> void:
	var ends := here()
	check(stuck.is_empty() and main.cur_floor == 0 and absf(player.ground_pos.y - ground(ends.x, ends.y).y) < 0.05,
			"%s, %.2f m up %s" % [what, player.ground_pos.y, stuck])
	wait(20)
	check(main.regions.get_region_status().current_id == region and main.hud.banner_info.text.ends_with("/ 8 Regions Loaded") and main.audio._floor == 0,
			"    %s: %s" % [main.hud.banner_name.text, main.hud.banner_info.text])


func _pages() -> void:
	title("lore")
	main.reset_lab()
	var pages := main.castle.get_lore_entries()
	var read := 0
	for page: Dictionary in pages:
		if not _stand_by(page.id, Vector2(page.pos.x, page.pos.z), 1.0, 2.2, Guards.LEVELS[page.floor - 1]):
			note("no way to stand by %s" % page.id)
			continue
		var played := main.audio.events_fired
		hold(KEY_F, true)
		for k in 24:
			live_calm()
		read += int(_said(page.title) and main.hud.toasts[-1].detail.text == page.body and main.audio.events_fired > played)
		hold(KEY_F, false)
		live_calm()
	check(pages.size() == 6 and read == 6, "holding F for %.2f s reads %d of %d pages, title and body" % [Main.LORE_HOLD, read, pages.size()])

	main.reset_lab()
	main.hud.toasts.clear()
	var page: Dictionary = pages[0]
	_stand_by(page.id, Vector2(page.pos.x, page.pos.z), 1.0, 2.2, Guards.LEVELS[page.floor - 1])
	check(main.hud.prompt_panel.visible and main.hud.prompt_text.text.contains(page.title), "the prompt says %s" % main.hud.prompt_text.text)
	hold(KEY_F, true)
	for k in 4:
		live_calm()
	check(not _said(page.title), "a press has to end first")
	hold(KEY_F, false)
	live_calm()
	check(_said(page.title), "and then a tap reads it as well")
	hold(KEY_F, true)
	for k in 90:
		live_calm()
	hold(KEY_F, false)
	live_calm()
	var up := main.hud.toasts.filter(func(t: Main.Hud.Toast) -> bool: return t.title.text == page.title).size()
	check(up == 1 and main._find_prompt().get("node_id", "") != page.id, "F right after does not read it twice")
	for k in ceili(Main.LORE_GAP / DT):
		live_calm()
	check(main._find_prompt().get("node_id", "") == page.id, "until %.0f s have passed" % Main.LORE_GAP)


func _warden(name_part: String) -> Guards.Warden:
	for warden in main.guards.get_children():
		if warden is Guards.Warden and warden.title.contains(name_part):
			return warden
	return null


func _wardens() -> void:
	title("wardens")
	main.reset_lab()
	var warden := _warden("Maren")
	_stand_in(warden.position + Vector3(0.0, 0.0, 2.2))
	for k in 120:
		live_calm()
	check(not main.guards.is_faction_hostile() and main.vitals.health == 100.0 and _said(warden.title), "%s says hello and lets the wizard be" % warden.title)

	var cast := 0
	while not warden.angry and cast < 6:
		cast += 1
		main.vitals.mana = 100.0
		tick(Vector2.ZERO, false, warden.position, true)
		for k in 40:
			tick()
			main.creatures.reset()
	check(warden.angry and main.guards.is_faction_hostile() and warden.hp < Guards.HP, "a bolt turns the wardens against the wizard")
	var ticks := 0
	while main.vitals.health == 100.0 and ticks < 600:
		tick()
		main.creatures.reset()
		ticks += 1
	check(main.vitals.health < 100.0 and main.audio.in_tension, "who is struck for %.0f, to tense music" % (100.0 - main.vitals.health))
	cast = 0
	while warden.state != Guards.State.DEFEATED and cast < 12:
		cast += 1
		main.vitals.reset()
		tick(Vector2.ZERO, false, warden.position, true)
		for k in 40:
			tick()
			main.creatures.reset()
	check(warden.state == Guards.State.DEFEATED, "enough bolts bring one down")
	main.vitals.reset()
	_stand_in(warden.position + Vector3(0.6, 0.0, 0.0))
	check(_said("Vault Seal Taken") and main.guards.get_stats().seals == 0, "and its seal is there for the taking")
	main.reset_lab()
	check(not main.guards.is_faction_hostile() and warden.hp == Guards.HP and warden.state == Guards.State.NEUTRAL_PATROL, "R makes peace")
	check(main.reputation.wanted and main.reputation.bounty_gold > 0, "but the Oracles still want %d g for it" % main.reputation.bounty_gold)
	_make_peace()


func _theft() -> void:
	title("theft")
	main.reset_lab()
	for id: String in ["castle_f1_common", "castle_f2_library", "castle_f2_secret"]:
		var chest := _find_chest(id)
		_stand_by(id, Vector2(chest.position.x, chest.position.z), 1.6, 2.2, chest.position.y)
		_open(chest)
		if not chest.looted:
			check(false, "%s stays shut" % id)
		main.inventory.clear()
	check(main.guards.get_stats().thefts == 0 and not main.guards.is_faction_hostile(), "nobody minds the three open chests below")
	var relic := _find_chest("castle_f3_astrolabe")
	_stand_by(relic.chest_id, Vector2(relic.position.x, relic.position.z), 1.6, 2.2, relic.position.y)
	hold(KEY_F, true)
	var ticks := 0
	while not relic.looted and ticks < 120:
		live_calm()
		ticks += 1
	hold(KEY_F, false)
	# What was inside takes a moment to come over.
	for k in 60:
		live_calm()
	var stats := main.guards.get_stats()
	check(relic.looted and _count("sector_zero_astrolabe") == 1, "the vault gives up the %s" % Economy.get_item("sector_zero_astrolabe").name)
	check(stats.thefts == 1 and stats.faction_hostile and stats.hostile > 0 and main.audio.in_tension, "and %d wardens come running" % stats.hostile)
	ticks = 0
	while main.inventory.total_item_count() > 0 and ticks < 3000:
		tick()
		main.creatures.reset()
		ticks += 1
	check(_said("You Were Defeated") and main.cur_floor == 0 and not main.guards.is_faction_hostile(), "standing about there costs the satchel after %.0f s" % (ticks * DT))
	_make_peace()


func _foraging() -> void:
	title("foraging")
	main.reset_lab()
	var kinds := {}
	for plant in main.foraging.plants:
		if kinds.has(plant.item_id):
			continue
		if not _stand_by(plant.node_id, Vector2(plant.position.x, plant.position.z), 0.8, 1.6):
			continue
		var item := Economy.get_item(plant.item_id)
		var full := player.backpack.fill
		var offered: bool = main.hud.prompt_panel.visible and main.hud.prompt_text.text == "[Hold F] Pick %s (%s)" % [item.name, Economy.RARITIES[item.rarity].label]
		hold(KEY_F, true)
		var ticks := 0
		while not plant.picked and ticks < 90:
			live_calm()
			ticks += 1
		var should: float = Foraging.HOLD[item.rarity]
		var right := offered and absf(ticks * DT - should) < 0.05 and _count(plant.item_id) == 1 and _said("%s x1" % item.name) and player.backpack.fill > full
		for k in 60:
			live_calm()
		right = right and _count("") == kinds.size() + 1
		hold(KEY_F, false)
		live_calm()
		kinds[plant.item_id] = right
		if not right:
			note("%s: offered %s, %.2f s, %d in the satchel" % [plant.item_id, offered, ticks * DT, _count("")])
	check(kinds.size() == Foraging.SPECIES.size() and not kinds.values().has(false), "one of each: %s" % ", ".join(kinds.keys()))
	check(main.foraging.get_stats().picked == kinds.size(), "one press, one plant, and the backpack swells to %.2f" % player.backpack.fill)

	main.vitals.health = 40.0
	main.vitals.stamina = 20.0
	var berries := main.inventory.slots.find_custom(func(s: Dictionary) -> bool: return s.get("item_id", "") == "duskberry_cluster")
	tap(KEY_TAB)
	main.inventory_ui.select_slot(berries)
	main.inventory_ui.use_button.pressed.emit()
	check(main.vitals.health == 50.0 and main.vitals.stamina == 55.0 and _count("duskberry_cluster") == 0, "Duskberries give 10 health and 35 stamina")
	tap(KEY_TAB)
	main.inventory.clear()
	check(player.backpack.fill == 0.0, "an empty satchel hangs slack")

	main.reset_lab()
	var plant: Foraging.Plant = main.foraging.plants[0]
	for filler: String in ["void_prism", plant.item_id]:
		while main.inventory.add_item(filler).reason == "":
			pass
	var held := _count("")
	_stand_by(plant.node_id, Vector2(plant.position.x, plant.position.z), 0.8, 1.6)
	hold(KEY_F, true)
	for k in 90:
		live_calm()
	hold(KEY_F, false)
	live_calm()
	check(_said("Satchel Full") and _count("") == held and (not plant.picked
			or main.crystals.drops.any(func(d: Crystals.FragmentDrop) -> bool: return d.item_id == plant.item_id)),
			"with a full one the find is not lost")


## One tick with this creature alone about.
func _alone(one: Creatures.Creature, aim: Variant = null, cast := false) -> void:
	tick(Vector2.ZERO, false, aim, cast)
	for other in main.creatures.creatures:
		if other != one:
			other.go_home()


func _pickpocket() -> void:
	title("light fingers")
	main.reset_lab()
	var thief: Creatures.Thief
	for goblin in main.creatures.goblins:
		if goblin.archetype == "thief" and goblin.region == "root_hollow":
			thief = goblin
	main.warp_to(2)
	tick()
	main.creatures.reset()
	var at := stand_off(thief, 6.0)
	if at == Vector2.INF:
		check(false, "nowhere to wait for the thief")
		return
	# With its back to the nest.
	var away := thief.at().direction_to(at)
	player.teleport_to(ground(at.x, at.y), atan2(-away.x, -away.y))
	rig.jump_to(player.visual_position())
	main.inventory.add_item("void_prism", 1)
	main.inventory.add_item("ash_scroll", 2)
	var full := player.backpack.fill
	var rustled := false
	var ticks := 0
	while thief.stolen_item.is_empty() and ticks < 2400:
		_alone(thief)
		rustled = rustled or player.backpack.is_rustling()
		ticks += 1
	check(rustled and thief.stolen_item.get("id", "") == "void_prism", "after %.0f s a hand is in the backpack, which rustles" % (ticks * DT))
	check(_count("void_prism") == 0 and _count("ash_scroll") == 2 and player.backpack.fill < full, "the dearest thing in it is gone")
	check(_said("Goblin tugging your satchel!") and _said("Pickpocketed!") and main.creatures.get_active_thief_count() == 1, "and the wizard is told, both of the tug and of the loss")
	var cast := 0
	while not thief.stolen_item.is_empty() and cast < 12:
		cast += 1
		main.vitals.mana = 100.0
		_alone(thief, thief.position, true)
		for k in 24:
			_alone(thief, thief.position)
	check(thief.stolen_item.is_empty() and _count("void_prism") == 1 and _said("Loot Recovered"), "bolt %d shakes it loose again" % cast)
	check(main.creatures.get_active_thief_count() == 0 and is_equal_approx(player.backpack.fill, full), "and the backpack is as full as before")

	main.reset_lab()
	main.inventory.add_item("floppy_cipher", 1)
	var before := _count("")
	var taken := main._lose_to_thief(thief)
	check(taken.is_empty() == not Economy.is_stealable("floppy_cipher") and _count("") == before - int(not taken.is_empty()), "what cannot be stolen stays")
	main.inventory.clear()
	check(main._lose_to_thief(thief).is_empty(), "and there is nothing in an empty satchel")


func _fits(label: Label) -> bool:
	return label.get_theme_font("font").get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, label.get_theme_font_size("font_size")).x <= label.size.x


func _tug_warning() -> void:
	title("a tug at the satchel")
	for mode: int in [CameraRig.Mode.DIORAMA_25D, SHOULDER, CameraRig.Mode.FIRST_PERSON]:
		main.reset_lab()
		rig.set_mode(mode, true)
		tick()
		var ahead := player.facing if mode == CameraRig.Mode.DIORAMA_25D else -rig.active_camera().global_basis.z
		ahead = Vector3(ahead.x, 0.0, ahead.z).normalized()
		for side: Array in [["Ahead of you", 0.0], ["On your left", 0.5], ["Behind you", 1.0], ["On your right", -0.5]]:
			var fired := main.audio.events_fired
			main.creatures.on_alert_fn.call("thief_tug", "", player.ground_pos + ahead.rotated(Vector3.UP, PI * side[1]))
			var toast: Main.Hud.Toast = main.hud.toasts.back()
			check(toast.title.text == "Goblin tugging your satchel!" and toast.detail.text.begins_with(side[0]) and _fits(toast.title) and _fits(toast.detail)
					and main.audio.events_fired == fired + 1, "view %d: heard, and told where: %s" % [mode, toast.detail.text])
	main.reset_lab()
	main.hud.show_extraction_summary({})
	var before := main.hud.toasts.size()
	main.creatures.on_alert_fn.call("thief_tug", "", player.ground_pos)
	check(main.hud.toasts.size() == before, "but not once the wizard has made it out")
	main.reset_lab()


## Eight metres of open, straight ground: where it starts and the way it runs, or [].
func _open_stretch() -> Array[Vector3]:
	for region: Dictionary in Layout.REGIONS:
		var from: Vector3 = region.warp_pos
		for turn in 24:
			var way := Vector3.FORWARD.rotated(Vector3.UP, TAU * turn / 24)
			if range(33).all(func(k: int) -> bool:
				var at := from + way * k * 0.25
				at.y = Layout.get_ground_height(at.x, at.z)
				return main._can_walk(at.x, at.z, at.y) and not main._is_blocked(at.x, at.z, 0.6, at.y)):
				return [from, way]
	return []


## Metres walked in a second along `stretch`, by the keys or by a click.
func _covered(stretch: Array[Vector3], sprint: bool, clicked := false) -> float:
	main.creatures.reset()
	player.teleport_to(stretch[0], 0.0)
	rig.jump_to(player.visual_position())
	main.vitals.reset()
	var goal := stretch[0] + stretch[1] * 8.0
	if clicked:
		player.set_move_target(goal)
	for k in 20:
		tick(Vector2.ZERO if clicked else input_to(Vector2(goal.x, goal.z)), sprint)
	var was := here()
	for k in 30:
		tick(Vector2.ZERO if clicked else input_to(Vector2(goal.x, goal.z)), sprint)
	return here().distance_to(was) * 2.0


func _encumbrance() -> void:
	title("a heavy satchel")
	main.reset_lab()
	tick()
	check(main.get_encumbrance_speed_scale() == 1.0 and not main.hud.satchel_pill.text.contains("Heavy"), "an empty one weighs on nobody")
	var stretch := _open_stretch()
	if stretch.is_empty():
		check(false, "nowhere to walk straight on")
		return
	var light := [_covered(stretch, false), _covered(stretch, true), _covered(stretch, false, true)]
	# A made-up limit puts the load exactly at the edge, then a hair beyond it.
	main.inventory.add_item("fractured_crown", 1)
	var limit := main.inventory.max_weight
	var load := main.inventory.total_weight()
	main.inventory.max_weight = load / 0.8
	check(main.get_encumbrance_speed_scale() == 1.0, "nor does one at 80%")
	main.inventory.max_weight = load / 0.81
	check(main.get_encumbrance_speed_scale() == 0.85, "one at 81% does")
	tick()
	check(main.hud.satchel_pill.text.ends_with("Heavy") and main.hud.satchel_pill.get_theme_color("font_color") == Main.Hud.AMBER
			and _said("Satchel Heavy") and _fits(main.hud.toasts.back().detail), "and says so in amber: %s" % main.hud.satchel_pill.text)
	wait(30)
	check(main.hud.toasts.filter(func(t: Main.Hud.Toast) -> bool: return t.title.text == "Satchel Heavy").size() == 1, "once, not every tick")
	var heavy := [_covered(stretch, false), _covered(stretch, true), _covered(stretch, false, true)]
	for k in 3:
		check(light[k] > [3.1, 5.6, 3.1][k] and absf(heavy[k] / light[k] - 0.85) < 0.01, "%s: %.2f m/s instead of %.2f" % [["walking", "sprinting", "click-to-move"][k], heavy[k], light[k]])
	main.inventory.max_weight = limit
	main.inventory.clear()
	tick()
	check(player.load_scale == 1.0 and not main.hud.satchel_pill.text.contains("Heavy"), "emptied, it is forgotten")
	main.reset_lab()


func _raiders() -> void:
	title("raiders")
	main.reset_lab()
	main.warp_to(6)
	tick()
	main.creatures.reset()
	var raider: Creatures.Raider
	for goblin in main.creatures.goblins:
		if raider == null and goblin.archetype == "aggressive" and goblin.region == "briar_deep":
			raider = goblin
	var at := stand_off(raider, 6.0)
	if at == Vector2.INF:
		check(false, "nowhere to meet the raider")
		return
	player.teleport_to(ground(at.x, at.y), 0.0)
	rig.jump_to(player.visual_position())
	var ticks := 0
	while main.vitals.health == 100.0 and ticks < 1200:
		_alone(raider)
		ticks += 1
	check(main.vitals.health < 100.0 and main.audio.in_tension, "one in the briar strikes for %.0f after %.0f s, to tense music" % [100.0 - main.vitals.health, ticks * DT])
	var cast := 0
	while raider.hp > 0 and cast < 20:
		cast += 1
		main.vitals.reset()
		_alone(raider, raider.position, true)
		for k in 24:
			_alone(raider, raider.position)
	check(raider.hp <= 0, "and %d bolts put an end to it" % cast)


func _far_waystone() -> void:
	title("the waystone on the moor")
	main.reset_lab()
	var stones := main.regions.get_waystone_positions()
	check(stones.size() == 2, "%d waystones" % stones.size())
	main.warp_to(5)
	wait(2)
	main.inventory.add_item("cobalt_mirror", 1)
	var done: int = main.ledger.expeditions_completed
	check(_stand_by("waystone", Vector2(stones[1].x, stones[1].z), 1.8, 3.2), "the one in the highlands offers a way out too")
	hold(KEY_F, true)
	var ticks := 0
	while not main.loot.is_extracted and ticks < 400:
		live_calm()
		ticks += 1
	hold(KEY_F, false)
	live_calm()
	check(main.loot.waystone_pos.distance_to(stones[1]) < 0.5 and main.loot.is_extracted and main.ledger.expeditions_completed == done + 1
			and main.inventory.used_slots() == 0 and main.hud.summary_panel.visible, "and takes the wizard home after %.1f s" % (ticks * DT))
	check(player.backpack.fill == 0.0, "with an empty backpack")


func _fresh_start() -> void:
	title("R inside the castle")
	main.reset_lab()
	_stand_in(Castle.local_to_world(SANCTUM))
	main.guards.report_theft(player.ground_pos, 3, "a test")
	main.foraging.step(DT, main.foraging.plants[0].position, false)
	main.foraging.step(1.0, main.foraging.plants[0].position, true)
	main.inventory.add_item("ash_scroll", 5)
	check(main.cur_floor == 3 and main.guards.is_faction_hostile() and main.foraging.get_stats().picked == 1 and not main.castle.is_part_shown("Roof"),
			"up in the sanctum, hunted, with a plant picked and the roof off")
	var seed_was := main.expedition_seed
	tap(KEY_R)
	check(main.cur_floor == 0 and main.castle.is_part_shown("Roof") and main.castle.is_part_shown("Floor3"), "R leads outside, and the castle is whole")
	check(not main.guards.is_faction_hostile() and main.guards.get_stats().thefts == 0, "the wardens forget")
	check(main.foraging.get_stats().picked == 0 and main.foraging.get_stats().total == 43, "all 43 plants have grown back")
	check(main.creatures.get_stats().carrying == 0 and player.backpack.fill == 0.0, "nobody has stolen anything, and the backpack is empty")
	main.expedition_seed = seed_was
	main.reset_lab()


# The workshops, the magic and the Oracles

## Everything learnt, bought, owed and tucked away is gone, as for a new player.
func _start_over() -> void:
	main.ledger.gold = 0
	main.ledger.stash.clear()
	main.ledger.satchel_tier = 1
	main.ledger.unlocked_spells.assign(BASIC_SPELLS)
	main.ledger.staff_focus_tier = 0
	main.inventory.set_satchel_tier(1)
	# Opening it is what lays out its slots.
	main.inventory_ui.set_open(true)
	main.inventory_ui.set_open(false)
	main.inventory.load_safe_pocket([])
	main._sync_safe_pocket()
	main._sync_learning()
	main.vitals.active_spell = 0
	_make_peace()
	main._set_art_version(true)
	main.reset_lab()


## The Oracles have never heard of the wizard.
func _make_peace() -> void:
	main.reputation.reset()
	main.guards.reset()
	main._sync_standing()


func _tucked() -> Array:
	return main.inventory.safe_pocket.map(func(s: Dictionary) -> String: return s.item_id)


## Brings the wizard down with one blow, wherever they are.
func _strike_down() -> void:
	main.vitals.health = 1.0
	main._on_player_hit(50.0, player.ground_pos + Vector3.RIGHT)
	live_calm()


## Turns the active spell round to this one with 4.
func _wield(spell_id: String) -> bool:
	for k in 8:
		if main.vitals.get_active_spell().id == spell_id:
			return true
		tap(KEY_4)
	return false


## The overlook, with nobody about.
func _field() -> void:
	main.reset_lab()
	main.warp_to(0)
	tick()
	main.creatures.reset()


func _safe_pocket() -> void:
	title("Safe Pocket")
	_start_over()
	var ui := main.inventory_ui
	main.inventory.add_item("void_prism", 1)
	main.inventory.add_item("ash_scroll", 3)
	tap(KEY_TAB)
	ui.select_slot(0)
	var sounds := main.audio.events_fired
	ui.safe_button.pressed.emit()
	check(_tucked() == ["void_prism"] and _count("void_prism") == 0 and main.audio.events_fired > sounds, "Move to Safe tucks the Void Prism away, with a sound")
	ui.select_slot(1)
	ui.safe_button.pressed.emit()
	check(_tucked() == ["void_prism"] and _count("ash_scroll") == 3, "one pocket holds one thing")
	tap(KEY_TAB)
	live_calm()
	check(main.hud.standing_pill.text == "Oracles: Outsider 0 · Safe Pocket: 1/1", "the overlay says %s" % main.hud.standing_pill.text)
	check(main.ledger.safe_pocket.size() == 1 and main.ledger.safe_pocket[0].item_id == "void_prism", "and it is written down at once")

	var stolen: Dictionary = main._lose_to_thief(null)
	check(stolen.get("id", "") == "ash_scroll", "a thief gets an Ash Scroll, not the dearer thing in the pocket")
	main.inventory.clear()
	check(main._lose_to_thief(null).is_empty() and _tucked() == ["void_prism"], "and nothing at all once only the pocket is full")

	main.warp_to(4)
	main.inventory.add_item("ash_scroll", 3)
	_strike_down()
	var home: Vector3 = Layout.REGIONS[0].warp_pos
	check(_said("You Were Defeated") and main.inventory.used_slots() == 0 and here().distance_to(Vector2(home.x, home.z)) < 0.1, "defeat costs the satchel")
	check(_tucked() == ["void_prism"] and main.ledger.safe_pocket.size() == 1, "but not what is in the Safe Pocket")

	main.inventory.add_item("ash_scroll", 1)
	main._extract()
	check(_stashed() == 1 and _tucked() == ["void_prism"] and main.ledger.safe_pocket.size() == 1, "banking leaves it there too")
	var seed_was := main.expedition_seed
	tap(KEY_R)
	check(_tucked() == ["void_prism"], "and so does R")
	main.expedition_seed = seed_was


## Presses the one button on an offer of the workshops.
func _deal(offer: Node) -> void:
	(offer.find_children("*", "Button", true, false)[0] as Button).pressed.emit()


func _workshops() -> void:
	title("workshops")
	_start_over()
	var ui := main.hub_ui
	var ledger := main.ledger
	var names: Array[String] = []
	for id: String in Phase6.WORKSHOPS:
		var spot: Vector3 = Phase6.WORKSHOPS[id]
		if not _stand_by(id, Vector2(spot.x, spot.z), 1.4, 2.4):
			check(false, "%s: no way to stand by it" % id)
			continue
		var offered := main.hud.prompt_text.text
		hold(KEY_F, true)
		live_calm()
		live_calm()
		hold(KEY_F, false)
		live_calm()
		if offered.begins_with("[F] Open ") and ui.is_open() and ui.station == id and not main.hud.prompt_panel.visible:
			names.append(offered.trim_prefix("[F] Open "))
		tap(KEY_ESCAPE if id == "lectern" else KEY_TAB)
		if ui.is_open() or main.inventory_ui.is_open():
			check(false, "%s stays open" % id)
	check(names.size() == 3 and not leaving, "F opens %s; Tab and Esc shut them" % ", ".join(names))

	ui.open_station("tailor")
	var from := here()
	var seed_was := main.expedition_seed
	for key: Key in [KEY_Z, KEY_K, KEY_R]:
		tap(key)
	hold(KEY_W, true)
	for k in 20:
		live_calm()
	hold(KEY_W, false)
	check(ui.is_open() and here().distance_to(from) < 0.01 and main.bolts.is_empty() and not main.melee.is_thrusting() and main.expedition_seed == seed_was,
			"with one open the wizard neither walks nor fights, and R waits")

	_deal(ui.pack_offers[2])
	check(ledger.satchel_tier == 1 and main.inventory.max_slots == 10, "nothing is sold to an empty purse")
	ledger.gold = 2000
	ledger.stash.merge({
		"frag_verdant_shard": 2, "silverleaf_herb": 4, "moonveil_shroom": 1, "frag_aetherite": 6, "frag_voidglass": 1, "starbloom_lily": 1,
		"river_charm": 1,
	}, true)
	ui.open_station("tailor")
	var sounds := main.audio.events_fired
	_deal(ui.pack_offers[2])
	live_calm()
	check(ledger.satchel_tier == 2 and ledger.gold == 1720 and main.inventory.max_slots == 12 and main.inventory.safe_pocket_capacity() == 2
			and player.backpack.tier == 2 and main.audio.events_fired > sounds, "the tailor sews a bigger satchel for 280 g: 12 slots, 2 safe ones and a new pack to wear")
	_deal(ui.provision_offers.moss_tonic)
	check(ledger.gold == 1685 and _count("moss_tonic") + int(ledger.stash.get("moss_tonic", 0)) == 1, "and sells a Moss Tonic for 35 g")
	ui.open_station("cauldron")
	_deal(ui.recipe_offers.greater_salve)
	check(ledger.gold == 1670 and _count("greater_salve") + int(ledger.stash.get("greater_salve", 0)) == 1 and not ledger.stash.has("moonveil_shroom"),
			"the cauldron brews a Greater Herbal Salve out of the herbs in the stash")
	ui.open_station("lectern")
	_deal(ui.spell_offers.aether_snare)
	check(not main.vitals.is_spell_unlocked("aether_snare") and ledger.gold == 1670, "the lectern teaches no snare to an Outsider")
	_deal(ui.spell_offers.phase_blink)
	_deal(ui.focus_offers[1])
	check(main.vitals.is_spell_unlocked("phase_blink") and "phase_blink" in ledger.unlocked_spells and main.vitals.staff_focus_tier == 1
			and ledger.staff_focus_tier == 1 and ledger.gold == 1310, "but Phase Blink for 160 g, and a finer staff focus for 200 g")
	ledger.stash.oracle_codex_folio = 4
	ui.open_station("lectern")
	for k in 3:
		ui.relic_buttons.oracle_codex_folio.pressed.emit()
	check(main.reputation.standing == 360 and main.reputation.get_rank().name.contains("Acolyte"), "three folios handed in make the wizard an %s" % main.reputation.get_rank().name)
	_deal(ui.spell_offers.aether_snare)
	_deal(ui.spell_offers.starlight_nova)
	check(main.vitals.is_spell_unlocked("aether_snare") and main.vitals.is_spell_unlocked("starlight_nova") and ledger.gold < 1310, "who may learn the snare and the nova")
	ui.open_station("tailor")
	var gold := ledger.gold
	ui.sell_button.pressed.emit()
	check(ledger.gold > gold and _stashed() == 0, "Sell Stash brings in %d g" % (ledger.gold - gold))
	ui.close()
	live_calm()
	check(main.hud.standing_pill.text.contains("Acolyte 360") and main.hud.standing_pill.text.contains("Safe Pocket: 0/2"), "the overlay says %s" % main.hud.standing_pill.text)
	var known: int = main.vitals.unlocked_spells.size()
	tap(KEY_R)
	main.expedition_seed = seed_was
	main.reset_lab()
	check(known == 6 and main.vitals.unlocked_spells.size() == known and main.vitals.staff_focus_tier == 1 and main.inventory.max_slots == 12
			and main.reputation.standing == 360, "and all of it is still there on the next expedition")


func _focus() -> void:
	title("staff focus")
	var plain: float = _crystal_of("aetherite").spec.siphon_time
	var times: Array[float] = []
	for tier in [0, 1, 3]:
		main.vitals.set_staff_focus_tier(tier)
		main.reset_lab()
		var crystal := _crystal_of("aetherite")
		_stand_by(crystal.node_id, crystal.at(), 1.9, 2.6)
		main.vitals.mana = 10.0
		var ticks := 0
		hold(KEY_F, true)
		while not crystal.spent and ticks < 500:
			live_calm()
			ticks += 1
		hold(KEY_F, false)
		live_calm()
		times.append(ticks * DT)
	check(absf(times[0] - plain) < 0.05 and absf(times[1] - plain / 1.15) < 0.05 and absf(times[2] - plain / 1.25) < 0.05,
			"a crystal takes %.2f s, %.2f s with the first focus and %.2f s with the last" % times)
	main._sync_learning()


func _spellwork() -> void:
	title("blink, snare and nova")
	_field()
	main.vitals.reset()
	var from := player.ground_pos
	var way := Vector3.ZERO
	for k in 16:
		var turn := Vector3.RIGHT.rotated(Vector3.UP, TAU * k / 16.0)
		var landing: Dictionary = main.spells.find_blink(from, turn, from.y)
		if landing.ok and landing.dist > 4.4:
			way = turn
			break
	check(way != Vector3.ZERO and _wield("phase_blink"), "4 comes round to the blink")
	tick(Vector2.ZERO, false, from + way * 6.0)
	check(main.hud.spell_pill.text.contains("Blink") and main.hud.spell_pill.text.contains("16"), "the overlay says %s" % main.hud.spell_pill.text)
	var sounds := main.audio.events_fired
	var mana := main.vitals.mana
	tick(Vector2.ZERO, false, from + way * 6.0, true)
	var gone := player.ground_pos - from
	check(absf(Vector2(gone.x, gone.z).length() - 4.5) < 0.3 and gone.normalized().dot(way) > 0.95 and main.bolts.is_empty(),
			"it takes the wizard %.1f m that way, and no bolt with it" % gone.length())
	check(absf(mana - main.vitals.mana - 16.0) < 0.3 and main.audio.events_fired == sounds + 1, "for 16 mana and one sound")
	from = player.ground_pos
	wait(40)
	mana = main.vitals.mana
	tick(Vector2.ZERO, false, from + way * 6.0, true)
	tick()
	check(player.ground_pos.distance_to(from) < 0.1 and main.vitals.mana >= mana, "and not again so soon")

	# Close against the front of the gatehouse.
	main.vitals.reset()
	var by_wall := Vector3.INF
	var z := -8.0
	while z > -13.0 and by_wall == Vector3.INF:
		var foot := ground(22.0, z)
		if player.is_open(foot.x, foot.z) and not main.spells.find_blink(foot, Vector3.FORWARD, foot.y).ok:
			by_wall = foot
		z -= 0.05
	if by_wall == Vector3.INF:
		check(false, "no wall to blink at")
	else:
		_stand_in(by_wall)
		main.vitals.reset()
		from = player.ground_pos
		tick(Vector2.ZERO, false, by_wall + Vector3.FORWARD * 5.0, true)
		check(player.ground_pos.distance_to(from) < 0.05 and main.vitals.mana == main.vitals.max_mana, "a blink into a wall comes to nothing, and costs nothing")

	var guard := main.creatures.guards[0]
	_provoke(guard)
	main.vitals.reset()
	_wield("aether_snare")
	tick(Vector2.ZERO, false, guard.position, true)
	var held := guard.position
	check(guard.snared > 0.0 and absf(main.vitals.mana - (main.vitals.max_mana - 18.0)) < 0.3, "a snare catches %s for 18 mana" % guard.name)
	wait(150)
	check(guard.position.distance_to(held) < 1.0 and main.vitals.health == main.vitals.max_health, "    which crawls %.1f m in 2.5 s, and strikes nobody" % guard.position.distance_to(held))
	var ticks := 0
	while main.vitals.health == main.vitals.max_health and ticks < 600:
		tick()
		ticks += 1
	check(main.vitals.health < main.vitals.max_health, "    and comes on again once it is over")

	_provoke(guard)
	main.vitals.reset()
	_wield("starlight_nova")
	var hp := guard.hp
	var apart := guard.at().distance_to(here())
	tick(Vector2.ZERO, false, guard.position, true)
	var spent := main.vitals.max_mana - main.vitals.mana
	var bright := 0.0
	var thrown := 0.0
	for k in 40:
		tick()
		bright = maxf(bright, main.reveal)
		thrown = maxf(thrown, guard.at().distance_to(here()) - apart)
	check(guard.hp == hp - 1 and thrown > 1.0 and absf(spent - 28.0) < 0.3, "a nova strikes %s and throws it back %.1f m, for 28 mana" % [guard.name, thrown])
	for k in 180:
		live_calm()
	check(bright > 0.3 and main.reveal == 0.0 and main.reveal_target == 0.0, "    and lays the circuit bare for a moment, up to %.0f%%" % (bright * 100.0))
	main.vitals.active_spell = 0


## Reads a scroll out of the open satchel.
func _use_scroll(item_id: String) -> void:
	main.inventory.clear()
	main.inventory.add_item(item_id, 1)
	tap(KEY_TAB)
	main.inventory_ui.select_slot(0)
	main.inventory_ui.use_button.pressed.emit()


func _scrolls() -> void:
	title("forbidden scrolls")
	_field()
	main.vitals.reset()
	main.vitals.mana = 3.0
	_use_scroll("scroll_chain_surge")
	check(main.bolts.size() == 3 and main.vitals.mana == 3.0 and _count("scroll_chain_surge") == 0, "Chain Surge lets three bolts go, free of mana, and is spent")
	if main.inventory_ui.is_open():
		tap(KEY_TAB)
	_settle()
	main.creatures.reset()
	_use_scroll("scroll_time_ward")
	check(main.vitals.is_shielded() and main.vitals.shield_timer > 5.0 and _count("scroll_time_ward") == 0, "Time Ward wards the wizard for %.0f s" % main.vitals.shield_timer)
	if main.inventory_ui.is_open():
		tap(KEY_TAB)
	main.warp_to(6)
	tick()
	main.creatures.reset()
	_use_scroll("scroll_astral_recall")
	if main.inventory_ui.is_open():
		tap(KEY_TAB)
	live_calm()
	check(here().distance_to(Vector2(12.2, 20.0)) < 1.5, "Astral Recall leads home from the briar")
	main.reset_lab()


func _staff_butt() -> void:
	title("staff thrust")
	var guard := main.creatures.guards[0]
	for what: String in ["K", "MMB", "Z without mana"]:
		_provoke(guard)
		var near := guard.at() + guard.at().direction_to(here()) * 1.6
		player.teleport_to(ground(near.x, near.y), 0.0)
		main.vitals.reset()
		main.vitals.mana = 0.0 if what == "Z without mana" else 50.0
		var hp := guard.hp
		var breath := main.vitals.stamina
		var mana := main.vitals.mana
		var thrusts := main.melee.thrusts_total
		look_at(guard.position)
		match what:
			"K": tap(KEY_K)
			"MMB":
				button(MOUSE_BUTTON_MIDDLE, in_window(guard.position), true)
				button(MOUSE_BUTTON_MIDDLE, in_window(guard.position), false)
			_: tap(KEY_Z)
		tick(Vector2.ZERO, false, guard.position)
		var spent := breath - main.vitals.stamina
		for k in 20:
			tick()
		check(main.melee.thrusts_total == thrusts + 1 and guard.hp == hp - 1 and main.bolts.is_empty() and absf(spent - 10.0) < 0.5 and main.vitals.mana >= mana,
				"%s strikes %s with the butt of the staff, for breath and no mana" % [what, guard.name])

	_field()
	main.vitals.stamina = 0.0
	main.vitals.exhausted = true
	var thrusts := main.melee.thrusts_total
	tap(KEY_K)
	live_calm()
	check(main.melee.thrusts_total == thrusts + 1 and main.vitals.stamina >= 0.0, "even out of breath the wizard has the staff")
	wait(60)
	thrusts = main.melee.thrusts_total
	main.vitals.reset()
	rig.set_mode(EYES, true)
	for k in 60:
		live_calm()
	var grip := rig.staff.transform
	tap(KEY_K)
	var most := 0.0
	for k in 40:
		live_calm()
		most = maxf(most, rig.staff.position.distance_to(grip.origin))
	for k in 60:
		live_calm()
	check(main.melee.thrusts_total == thrusts + 1 and most > 0.05 and rig.staff.position.distance_to(grip.origin) < 0.03,
			"in first person the staff goes out %.2f m and comes back to hand" % most)
	main.reset_lab()


## Opens the vault's astrolabe chest, with the wardens at their posts or all sent below.
func _rob(is_seen: bool) -> Loot.Chest:
	var relic := _find_chest("castle_f3_astrolabe")
	_stand_by(relic.chest_id, Vector2(relic.position.x, relic.position.z), 1.6, 2.2, relic.position.y)
	var ticks := 0
	hold(KEY_F, true)
	while not relic.looted and ticks < 120:
		if not is_seen:
			for name_part: String in ["Sigrun", "Thane"]:
				_warden(name_part).position = Castle.local_to_world(HALL)
		live_calm()
		ticks += 1
	hold(KEY_F, false)
	return relic


func _oracles() -> void:
	title("standing with the Oracles")
	_start_over()
	var rep := main.reputation
	var relic := _rob(false)
	check(relic.looted and not main.guards.was_last_theft_witnessed() and rep.standing == 0 and not rep.wanted, "a relic taken while nobody looks is nobody's business")

	_start_over()
	rep.standing = 90
	relic = _rob(true)
	live_calm()
	check(relic.looted and main.guards.was_last_theft_witnessed() and rep.wanted and rep.standing < 90 and rep.bounty_gold >= 120 and main.guards.is_faction_hostile(),
			"in plain sight it costs %d standing and puts %d g on the wizard's head" % [90 - rep.standing, rep.bounty_gold])
	check(main.hud.standing_pill.text.begins_with("Oracles: WANTED %d g" % rep.bounty_gold), "the overlay says %s" % main.hud.standing_pill.text)
	var fine := rep.bounty_gold
	_strike_down()
	main.reset_lab()
	check(rep.wanted and rep.bounty_gold == fine, "neither defeat nor a new expedition settles it")
	var warden := _warden("Maren")
	_stand_in(warden.position + Vector3(0.0, 0.0, 2.2))
	var ticks := 0
	while not main.guards.is_faction_hostile() and ticks < 120:
		live_calm()
		ticks += 1
	check(main.guards.is_faction_hostile(), "and the wardens come at the wizard on sight")

	main.warp_to(0)
	main.ledger.gold = fine - 1
	main.hub_ui.open_station("lectern")
	main.hub_ui.fine_button.pressed.emit()
	check(rep.wanted and main.ledger.gold == fine - 1, "a fine paid short is not paid")
	main.ledger.gold = fine + 5
	main.hub_ui.open_station("lectern")
	main.hub_ui.fine_button.pressed.emit()
	check(not rep.wanted and rep.bounty_gold == 0 and main.ledger.gold == 5, "%d g at the lectern clear the name" % fine)
	main.hub_ui.close()
	main.vitals.reset()
	_stand_in(warden.position + Vector3(0.0, 0.0, 2.2))
	for k in 90:
		live_calm()
	check(not main.guards.is_faction_hostile() and main.vitals.health == main.vitals.max_health, "and the wardens let the wizard be again")
	_start_over()


func _burrow() -> void:
	title("the goblins' burrow")
	_start_over()
	var thief: Creatures.Thief
	for goblin in main.creatures.goblins:
		if goblin.archetype == "thief" and goblin.region == "root_hollow":
			thief = goblin
	main.warp_to(2)
	tick()
	main.creatures.reset()
	var at := stand_off(thief, 6.0)
	if at == Vector2.INF:
		check(false, "nowhere to wait for the thief")
		return
	# With its back to the nest.
	var away := thief.at().direction_to(at)
	player.teleport_to(ground(at.x, at.y), atan2(-away.x, -away.y))
	rig.jump_to(player.visual_position())
	main.inventory.add_item("void_prism", 1)
	main.inventory.move_to_safe_pocket(0)
	main.inventory.add_item("ash_scroll", 2)
	var ticks := 0
	while thief.stolen_item.is_empty() and ticks < 2400:
		_alone(thief)
		ticks += 1
	check(thief.stolen_item.get("id", "") == "ash_scroll" and _tucked() == ["void_prism"], "a real thief takes an Ash Scroll and leaves the Void Prism in the Safe Pocket")
	var taken: int = 2 - _count("ash_scroll")
	# It hides its loot once the wizard is far off.
	main.warp_to(0)
	ticks = 0
	while main.burrows.get_active_burrow_markers().is_empty() and ticks < 3600:
		_alone(thief)
		ticks += 1
	var markers: Array = main.burrows.get_active_burrow_markers()
	check(markers.size() == 1 and markers[0].region == "root_hollow" and markers[0].count == 1 and thief.stolen_item.is_empty(),
			"left alone it stashes that in its burrow after %.0f s" % (ticks * DT))
	if markers.is_empty():
		return
	var spot: Vector3 = markers[0].pos
	var had := _count("ash_scroll")
	check(_stand_by(markers[0].burrow_id, Vector2(spot.x, spot.z), 1.2, 2.3)
			and main.hud.prompt_text.text == "[Hold F] Recover Stolen Loot from Goblin Burrow", "the burrow offers %s" % main.hud.prompt_text.text)
	hold(KEY_F, true)
	ticks = 0
	while not main.burrows.get_active_burrow_markers().is_empty() and ticks < 120:
		live_calm()
		ticks += 1
	hold(KEY_F, false)
	live_calm()
	check(absf(ticks * DT - 0.65) < 0.1 and _count("ash_scroll") == had + taken and _said("Loot Recovered"), "%.2f s of F bring it back" % (ticks * DT))
	_start_over()


## Whether a part of the lab is in Version B.
func _is_refined(part: Object) -> bool:
	for flag: String in ["art_v2", "_art_v2", "_use_v2"]:
		if flag in part:
			return part.get(flag)
	return false


func _art_versions() -> void:
	title("art versions A and B")
	main.reset_lab()
	var parts: Array[Object] = [player, main.castle, main.guards, main.creatures, main.burrows, main.sanctuary_hub, main.foraging, main.crystals,
			main.loot, main.regions, main.inventory_ui, main.hub_ui]
	var all_in := func(is_b: bool) -> bool:
		return main.art_v2 == is_b and parts.all(func(part: Object) -> bool: return _is_refined(part) == is_b)
	check(parts.size() == 12 and all_in.call(true), "the lab opens in Version B, all 12 parts of it")
	for round_no in 2:
		tap(KEY_U)
		live_calm()
		var was_a: bool = all_in.call(false) and _said("Art: Version A")
		tap(KEY_U)
		live_calm()
		check(was_a and all_in.call(true) and _said("Art: Version B"), "U takes them all to Version A and back, time %d" % (round_no + 1))
	tap(KEY_TAB)
	main.inventory_ui.art_button.pressed.emit()
	check(all_in.call(false) and main.inventory_ui.art_button.text.begins_with("Art [U]: A"), "so does the satchel's %s" % main.inventory_ui.art_button.text)
	tap(KEY_TAB)

	# Every place wakes in Version A as well.
	for index in Layout.REGIONS.size():
		main.warp_to(index)
		live_calm()
	_stand_in(Castle.local_to_world(SANCTUM))
	tap(KEY_B)
	for k in 60:
		live_calm()
	var seed_was := main.expedition_seed
	tap(KEY_R)
	main.expedition_seed = seed_was
	check(all_in.call(false), "Version A lasts through warps, the reveal and R")
	_start_over()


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
	for k in 8:
		main.warp_to(k)
		wait(10)
		places[main.audio.region] = main.audio.get_stats().active_beds.size() > 0
	check(places.size() == 8 and places.values().all(func(on: bool) -> bool: return on), "and all eight regions have their own air: %s" % ", ".join(places.keys()))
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
		# The fen has risen between this overlook and the lake. The town still shows over it.
		if shot.id == "07_citadel_valley_vista_ots":
			spots.erase("lake")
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
	# The satchel is pictured beside something banked before.
	main.ledger.stash.merge({"ash_scroll": 2, "river_charm": 1})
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


## And for the pictures of the expanded world.
func _phase5_showcase() -> void:
	title("phase 5 shots")
	check(Phase5.SHOTS.size() == 5, "%d shots" % Phase5.SHOTS.size())
	root.size = Phase5.CAPTURE_SIZE
	for shot in Phase5.SHOTS:
		# The other four picture the Bastion that stood here before. Phase 7 has them anew.
		if shot.id != "05_foraging_backpack_goblins":
			note("%s is out of date" % shot.id)
			continue
		Phase5.pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			Phase5.play(main, shot, left)
		await process_frame
		await process_frame
		var hud := main.hud
		var spots: Dictionary = shot.shows.duplicate()
		for who: String in shot.meets:
			spots[who] = _nearest_called(who)
		if shot.mode == SHOULDER:
			spots["backpack"] = player.backpack_world_position()
		var missing: Array[String] = []
		var covers: Array[Control] = [hud.panel, hud.banner, hud.vitals_panel, hud.prompt_panel]
		covers.append_array(hud.toasts)
		for spot: String in spots:
			var at := in_window(spots[spot])
			if rig.active_camera().is_position_behind(spots[spot]) \
					or not Rect2(Vector2(60, 60), Vector2(Phase5.CAPTURE_SIZE) - Vector2(120, 120)).has_point(at):
				missing.append("%s is out of the picture" % spot)
			elif not is_clear(rig.active_camera().global_position, spots[spot], 1.5):
				missing.append("%s is behind something" % spot)
			for cover in covers:
				if cover.visible and cover.get_global_rect().has_point(at):
					missing.append("%s is under %s" % [spot, cover.name])
		var ready: bool = rig.mode == shot.mode and rig.is_settled() and here().distance_to(Vector2(shot.at.x, shot.at.z)) < 0.25 \
				and hud.vitals_panel.visible and player.backpack.fill > 0.5 and not main.guards.is_faction_hostile()
		var level := main.castle.current_floor_for(shot.at)
		if level > 0:
			ready = ready and main.cur_floor == level and hud.banner_info.text == main.castle.get_floor_label(level)
		if shot.hold > 0:
			ready = ready and hud.prompt_text.text.begins_with("[Hold F] Pick") and hud.prompt_bar.visible
		check(ready and missing.is_empty(), "%s shows %s" % [shot.id, ", ".join(spots.keys())])
		for line in missing:
			note(line)
		if not ready:
			note("wizard at %s on floor %d, banner '%s', prompt '%s'" % [player.ground_pos, main.cur_floor, hud.banner_info.text, hud.prompt_text.text])
	root.size = WINDOW
	main.reset_lab()
	main.set_style(Style.Style.HYBRID)
	tick()


func _phase6_showcase() -> void:
	title("phase 6 shots")
	check(Phase6.SHOTS.size() == 6 and Phase6.CAPTURE_SIZE == Vector2i(1920, 1080), "%d shots" % Phase6.SHOTS.size())
	root.size = Phase6.CAPTURE_SIZE
	var views := {}
	for shot in Phase6.SHOTS:
		Phase6.pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			Phase6.play(main, shot, left)
		await process_frame
		await process_frame
		var hud := main.hud
		var card: String = shot.get("card", "")
		var spots := Phase6.spots(shot)
		if card.is_empty():
			spots["backpack"] = player.backpack_world_position()
		var missing: Array[String] = []
		for spot: String in spots:
			var at := in_window(spots[spot])
			if rig.active_camera().is_position_behind(spots[spot]) \
					or not Rect2(Vector2(60, 60), Vector2(Phase6.CAPTURE_SIZE) - Vector2(120, 120)).has_point(at):
				missing.append("%s is out of the picture" % spot)
			elif not is_clear(rig.active_camera().global_position, spots[spot], 1.5 if spot == "backpack" else shot.spare):
				missing.append("%s is behind something" % spot)
			for cover: Control in [hud.panel, hud.banner, hud.vitals_panel, hud.prompt_panel]:
				if cover.visible and cover.get_global_rect().has_point(at):
					missing.append("%s is under %s" % [spot, cover.name])
		views[shot.id] = rig.active_camera().global_transform
		var is_ready: bool = rig.mode == SHOULDER and rig.is_settled() and here().distance_to(shot.at) < 0.25 and main.art_v2 == shot.v2 \
				and player.backpack.fill > 0.5 and player.backpack.tier == 2 and hud.toasts.is_empty() \
				and _tucked() == [Phase6.TUCKED] and not main.guards.is_faction_hostile()
		var seen: Array = spots.keys()
		match card:
			"satchel":
				seen = ["the open satchel"]
				is_ready = is_ready and main.inventory_ui.is_open() and main.inventory_ui.art_button.text.begins_with("Art [U]: B")
			"cauldron":
				seen = ["the open cauldron"]
				is_ready = is_ready and main.hub_ui.is_open() and main.hub_ui.station == card and main.hub_ui.standing_label.text.contains("Seeker")
			_:
				is_ready = is_ready and not main.inventory_ui.is_open() and not main.hub_ui.is_open()
		if shot.has("snare"):
			is_ready = is_ready and hud.prompt_text.text.contains("Recover Stolen Loot") and main.melee.is_thrusting() and not main.spells.effects.is_empty() 					and main.creatures.goblins.any(func(goblin: Creatures.Goblin) -> bool: return goblin.at().distance_to(Vector2(shot.snare.x, shot.snare.z)) < 0.1)
		check(is_ready and missing.is_empty(), "%s shows %s" % [shot.id, ", ".join(seen)])
		for line in missing:
			note(line)
		if not is_ready:
			note("wizard at %s, prompt '%s', %d toasts" % [player.ground_pos, hud.prompt_text.text, hud.toasts.size()])
	check(views["04_mountainside_castle_v2"].is_equal_approx(views["05_mountainside_castle_v1_compare"]), "both versions of the castle are framed alike")
	root.size = WINDOW
	_start_over()
	main.set_style(Style.Style.HYBRID)
	tick()


## Phase 7 goes indoors, where the rooms, the lamps and the wizard are all in each other's way.
func _phase7_showcase() -> void:
	title("phase 7 shots")
	check(Phase7.SHOTS.size() == 6 and Phase7.CAPTURE_SIZE == Vector2i(1920, 1080), "%d shots" % Phase7.SHOTS.size())
	root.size = Phase7.CAPTURE_SIZE
	for shot in Phase7.SHOTS:
		Phase6.pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			Phase6.play(main, shot, left)
		await process_frame
		await process_frame
		var hud := main.hud
		var spots := Phase6.spots(shot)
		var missing: Array[String] = []
		for spot: String in spots:
			var at := in_window(spots[spot])
			if rig.active_camera().is_position_behind(spots[spot]) \
					or not Rect2(Vector2(60, 60), Vector2(Phase7.CAPTURE_SIZE) - Vector2(120, 120)).has_point(at):
				missing.append("%s is out of the picture" % spot)
			var cover := hidden_by(rig.active_camera().global_position, spots[spot], shot.spare)
			if not cover.is_empty():
				missing.append("%s is behind %s" % [spot, cover])
			for panel: Control in [hud.panel, hud.banner, hud.vitals_panel, hud.prompt_panel]:
				if panel.visible and panel.get_global_rect().has_point(at):
					missing.append("%s is under %s" % [spot, panel.name])
		var stands := indoors(shot.at) if shot.at is Vector3 else shot.at as Vector2
		var is_ready: bool = rig.mode == SHOULDER and rig.is_settled() and here().distance_to(stands) < 0.25 and main.art_v2 == shot.v2 \
				and main.cur_floor == shot.floor and player.backpack.fill > 0.5 and player.backpack.tier == 2 and hud.toasts.is_empty() \
				and hud.vitals_panel.visible and not main.guards.is_faction_hostile() and not main._is_stone(rig.persp_camera.global_position)
		if shot.floor > 0:
			is_ready = is_ready and hud.banner_info.text == main.castle.get_floor_label(shot.floor)
		check(is_ready and missing.is_empty(), "%s shows %s" % [shot.id, ", ".join(spots.keys())])
		for line in missing:
			note(line)
		if not is_ready:
			note("wizard at %s on floor %d, banner '%s', %d toasts" % [player.ground_pos, main.cur_floor, hud.banner_info.text, hud.toasts.size()])
	root.size = WINDOW
	_start_over()
	main.set_style(Style.Style.HYBRID)
	tick()


## Chest high on the warden of that title, or on the nearest goblin of that archetype.
func _nearest_called(who: String) -> Vector3:
	var warden := _warden(who)
	if warden != null:
		return warden.position + Vector3.UP
	var best := Vector3.INF
	for goblin in main.creatures.goblins:
		if goblin.archetype == who and goblin.position.distance_to(player.ground_pos) < best.distance_to(player.ground_pos):
			best = goblin.position + Vector3.UP * 0.6
	return best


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
