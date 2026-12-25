extends SceneTree
## Checks the cozy lab's cameras and wizard on a small made-up world, without a window:
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_rig.gd

const Rig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const DT := 1.0 / 60.0
const FRAME := Vector2i(1440, 810)
const CENTER := Vector2(720, 405)
const UP := Vector2(0, -1)
const START := Vector3(0, 0, 10)

## Known only to the functions: a wall behind the start, a cliff and a tree trunk.
const SOLIDS: Array[AABB] = [
	AABB(Vector3(-6, -1, 11.6), Vector3(12, 5, 0.6)),
	AABB(Vector3(-12, -1, -20), Vector3(5, 6, 18)),
	AABB(Vector3(4.0, -1, 4.0), Vector3(0.5, 5, 0.5)),
]
## Known only to the physics space.
const BODY := AABB(Vector3(18, -1, 1.7), Vector3(8, 5, 0.4))
const BODY_START := Vector3(22, 0, 0)


## Counts everything the engine complains about.
class Watch extends Logger:
	var lines: Array[String] = []

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool,
			_error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		lines.append("%s:%d %s %s" % [file, line, code, rationale])


var watch := Watch.new()
var failures := 0
var view: SubViewport
var rig: Rig
var player: Player
var last_shot := {}


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(120.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failures += 1


func _run() -> void:
	view = SubViewport.new()
	view.size = FRAME
	root.add_child(view)
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	(shape.shape as BoxShape3D).size = BODY.size
	body.position = BODY.get_center()
	body.add_child(shape)
	view.add_child(body)
	rig = Rig.new()
	view.add_child(rig)
	player = Player.new()
	view.add_child(player)
	rig.setup(_height, _solid)
	player.camera_rig = rig
	player.setup(START, 0.0, _height, _walkable, _blocked)
	rig.jump_to(player.visual_position())
	await physics_frame
	await physics_frame

	_check_setup()
	_check_modes()
	_check_directions()
	_check_over_shoulder()
	_check_collision()
	_check_look()
	_check_viewmodel()
	_check_walking()
	_check_bolts()
	_check_click_to_move()
	_check_reveal()
	await process_frame

	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 10):
		print("      ", line)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	view.free()
	quit(0 if failures == 0 else 1)


# The made-up world

func _height(x: float, z: float) -> float:
	return 0.25 * sin(x * 0.35) * cos(z * 0.3)


func _walkable(x: float, z: float) -> bool:
	return absf(x) < 40.0 and absf(z) < 40.0


func _blocked(x: float, z: float, r: float) -> bool:
	for box: AABB in SOLIDS + [BODY]:
		if x > box.position.x - r and x < box.end.x + r and z > box.position.z - r and z < box.end.z + r:
			return true
	return false


func _solid(at: Vector3) -> bool:
	for box in SOLIDS:
		if box.has_point(at):
			return true
	return false


# Driving

func tick(input := Vector2.ZERO, sprint := false, cast := false, hold := false, cursor := CENTER) -> void:
	rig.set_aim_hold(hold)
	var way := rig.world_move_from_input(input)
	var aim := rig.compute_aim_world(cursor, player.ground_pos.y)
	last_shot = player.step_player(DT, way, sprint, aim, cast, rig.mode, hold)
	rig.step(DT, player.visual_position(), player.sprinting, player.velocity.length(), last_shot.fired)


func ticks(count: int, input := Vector2.ZERO, sprint := false, hold := false) -> void:
	for i in count:
		tick(input, sprint, false, hold)


func place(at: Vector3, yaw := 0.0, mode := -1) -> void:
	if mode >= 0:
		rig.set_mode(mode, true)
	player.teleport_to(at, yaw)
	rig.jump_to(player.visual_position(), yaw)
	tick()


func pivot() -> Vector3:
	return player.visual_position() + Vector3.UP * Rig.PIVOT_HEIGHT


# The checks

func _check_setup() -> void:
	var iso := rig.iso_camera
	var persp := rig.persp_camera
	check(rig.name == "CozyCameraRig" and player.name == "CozyPlayer", "nodes carry their names")
	check(iso.projection == Camera3D.PROJECTION_ORTHOGONAL and iso.near == 0.5 and iso.far == 160.0 and is_equal_approx(iso.size, 11.5),
			"diorama camera is orthographic, 11.5 m tall")
	check(persp.projection == Camera3D.PROJECTION_PERSPECTIVE and is_equal_approx(persp.near, 0.06) and persp.far == 180.0,
			"perspective camera reaches 0.06 to 180 m")
	check(rig.mode == Rig.Mode.DIORAMA_25D and rig.active_camera() == iso and iso.current, "starts in the diorama")
	check(is_equal_approx(rad_to_deg(iso.rotation.x), -30.0), "diorama looks down 30 degrees")
	for i in 3:
		rig.set_iso_zoom(i)
		ticks(20)
		check(is_equal_approx(iso.size, Rig.ZOOM_SIZES[i]), "zoom %s is %.1f m" % [rig.get_zoom_name(), iso.size])
	rig.set_iso_zoom(1)
	ticks(20)


## Ticks through a switch. Returns how long it took and the largest jump of the picture.
func _ride() -> Dictionary:
	var time := 0.0
	var jump := 0.0
	var body := player.visual_position() + Vector3.UP * 0.7
	var spot := rig.active_camera().unproject_position(body) / Vector2(FRAME)
	while not rig.is_settled() and time < 2.0:
		tick()
		time += DT
		var now := rig.active_camera().unproject_position(body) / Vector2(FRAME)
		# Behind the eyes the wizard's middle is nowhere on the screen.
		if not rig.should_hide_wizard():
			jump = maxf(jump, now.distance_to(spot))
		spot = now
	return {"time": time, "jump": jump}


func _check_modes() -> void:
	var clear := Vector3(0, 0, 0)
	place(clear, 0.0, Rig.Mode.DIORAMA_25D)
	check(rig.get_mode_name() == "2.5D Diorama", "diorama is named")
	check(rig.cycle_primary_mode() == Rig.Mode.THIRD_PERSON_OTS and rig.get_mode_name() == "Third-Person OTS", "cycling goes over the shoulder")
	var ride := _ride()
	check(absf(ride.time - 0.45) < 0.03, "bridge from the diorama takes %.2f s" % ride.time)
	check(ride.jump < 0.08, "and never jumps (largest step %.3f of the frame)" % ride.jump)
	check(rig.active_camera() == rig.persp_camera and rig.persp_camera.current and not rig.iso_camera.current, "one camera is current")
	check(player.wizard.visible and not rig.viewmodel.visible, "the wizard is in view, the viewmodel is not")
	check(rig.toggle_first_person() == Rig.Mode.FIRST_PERSON and rig.get_mode_name() == "First-Person", "P goes to first person")
	ride = _ride()
	check(absf(ride.time - 0.42) < 0.03, "shoulder to eyes takes %.2f s" % ride.time)
	tick()
	check(rig.should_hide_wizard() and not player.wizard.visible and rig.viewmodel.visible, "first person swaps the wizard for the viewmodel")
	check(rig.persp_camera.position.distance_to(player.visual_position() + Vector3.UP * 0.95) < 0.01, "eyes are 0.95 m up")
	check(is_equal_approx(rig.persp_camera.fov, 76.0) and rig.persp_camera.keep_aspect == Camera3D.KEEP_WIDTH, "first person is 76 degrees wide")
	check(rig.toggle_first_person() == Rig.Mode.THIRD_PERSON_OTS, "P returns over the shoulder")
	_ride()
	check(rig.cycle_primary_mode() == Rig.Mode.DIORAMA_25D, "cycling returns to the diorama")
	ride = _ride()
	check(ride.jump < 0.08 and rig.active_camera() == rig.iso_camera, "smoothly (largest step %.3f)" % ride.jump)
	rig.toggle_first_person()
	_ride()
	check(rig.toggle_first_person() == Rig.Mode.DIORAMA_25D, "P from the diorama returns to the diorama")
	# Changing one's mind halfway.
	ticks(5)
	rig.cycle_primary_mode()
	ticks(8)
	rig.toggle_first_person()
	ticks(8)
	rig.toggle_first_person()
	ticks(8)
	rig.cycle_primary_mode()
	ride = _ride()
	check(rig.mode == Rig.Mode.DIORAMA_25D and rig.is_settled(), "switches can be interrupted")
	for m in 3:
		rig.set_mode(m, true)
		check(rig.is_settled() and rig.active_camera().current, "%s can be cut to" % rig.get_mode_name())
	rig.set_mode(Rig.Mode.THIRD_PERSON_OTS, true)
	check(rig.wants_mouse_capture(), "the shoulder wants the mouse")
	rig.release_mouse(true)
	check(not rig.wants_mouse_capture(), "and lets go when told")
	rig.release_mouse(false)
	rig.set_mode(Rig.Mode.DIORAMA_25D, true)
	check(not rig.wants_mouse_capture(), "the diorama leaves the mouse alone")


## How far a step along `input` moves on the screen, or into it, as the active camera sees it.
func _drift(input: Vector2) -> Vector3:
	var way := rig.world_move_from_input(input)
	return rig.active_camera().global_basis.inverse() * Vector3(way.x, 0.0, way.y)


func _check_directions() -> void:
	for mode in 3:
		place(Vector3.ZERO, 0.0, mode)
		var good := true
		for quarter in 4:
			var up := _drift(UP)
			var right := _drift(Vector2(1, 0))
			if mode == Rig.Mode.DIORAMA_25D:
				good = good and up.y > 0.4 and absf(up.x) < 0.01
			else:
				good = good and up.z < -0.7 and absf(up.x) < 0.01
			good = good and right.x > 0.99
			if mode == Rig.Mode.DIORAMA_25D:
				rig.rotate_iso_step(1)
			else:
				rig.add_look_delta(Vector2(-PI * 0.5 / Rig.MOUSE_TURN, 0))
			ticks(40)
		check(good, "%s: W leads up or ahead and D right, at four headings" % rig.get_mode_name())
	place(Vector3.ZERO, 0.0, Rig.Mode.DIORAMA_25D)
	check(rig.yaw_index == 0 and is_equal_approx(rig.world_move_from_input(Vector2(1, 1)).length(), 1.0), "four quarters come full circle; diagonals are no faster")


func _check_over_shoulder() -> void:
	place(Vector3.ZERO, 0.0, Rig.Mode.THIRD_PERSON_OTS)
	ticks(30)
	var cam := rig.persp_camera
	var seat := cam.global_basis.inverse() * (cam.global_position - pivot())
	check(absf(cam.fov - 62.0) < 0.01 and absf(seat.x - 0.56) < 0.01 and absf(seat.z - 3.2) < 0.02, "from the hip: 62 degrees, %.2f m aside, %.2f m back" % [seat.x, seat.z])
	var body := cam.unproject_position(player.visual_position() + Vector3.UP * 0.7) / Vector2(FRAME)
	check(body.x < 0.48 and body.x > 0.2, "the wizard stands left of the reticle (x %.2f)" % body.x)
	ticks(9, Vector2.ZERO, false, true)
	check(cam.fov < 50.5, "aiming tightens within 0.16 s (%.1f)" % cam.fov)
	ticks(20, Vector2.ZERO, false, true)
	seat = cam.global_basis.inverse() * (cam.global_position - pivot())
	check(absf(cam.fov - 50.0) < 0.01 and absf(seat.x - 0.50) < 0.01 and absf(seat.z - 2.15) < 0.02, "aimed: 50 degrees, %.2f m aside, %.2f m back" % [seat.x, seat.z])
	ticks(30)
	check(absf(cam.fov - 62.0) < 0.01, "letting go returns to 62")
	ticks(40, UP, true)
	check(absf(cam.fov - 68.0) < 0.01, "sprinting widens to 68")
	ticks(40, UP, true, true)
	check(absf(cam.fov - 50.0) < 0.01 and absf(player.velocity.length() - Player.WALK_SPEED) < 0.01, "aiming wins over sprinting")
	ticks(40)
	place(Vector3.ZERO, 0.0)
	check(rig.toggle_shoulder() == -1.0, "X asks for the left shoulder")
	var before := cam.global_position
	var step := 0.0
	for i in 30:
		tick()
		step = maxf(step, cam.global_position.distance_to(before))
		before = cam.global_position
	seat = cam.global_basis.inverse() * (cam.global_position - pivot())
	check(absf(seat.x + 0.56) < 0.01 and step < 0.2, "and glides there (%.2f m, steps under %.2f m)" % [seat.x, step])
	check(rig.toggle_shoulder() == 1.0, "X again goes back to the right")
	ticks(30)


## True if the lens is in the open and sees the wizard's shoulders.
func _lens_ok() -> bool:
	var at := rig.persp_camera.global_position
	if _solid(at) or BODY.has_point(at) or at.y < _height(at.x, at.z) + 0.2:
		return false
	for i in 60:
		var p := pivot().lerp(at, i / 60.0)
		if _solid(p) or BODY.has_point(p):
			return false
	# The corners of the near plane.
	for corner: Vector2 in [Vector2.ZERO, Vector2(FRAME.x, 0), Vector2(0, FRAME.y), Vector2(FRAME)]:
		var p := rig.persp_camera.project_position(corner, 0.06)
		if _solid(p) or BODY.has_point(p):
			return false
	return true


func _check_collision() -> void:
	for wall: Array in [["a wall the functions know", START, SOLIDS[0].position.z], ["a physics wall", BODY_START, BODY.position.z]]:
		place(wall[1], 0.0, Rig.Mode.THIRD_PERSON_OTS)
		ticks(30)
		var at := rig.persp_camera.global_position
		var back := at.distance_to(pivot())
		check(_lens_ok() and at.z < wall[2] and at.z > wall[2] - 0.5 and back < 2.6, "%s behind pulls the camera in (%.2f m)" % [wall[0], back])
		# Orbiting right round, high and low, never lets the wall in between.
		var bad := 0
		var step := 0.0
		for i in 360:
			rig.add_look_delta(Vector2(10, 9.0 * sin(i * 0.11)))
			tick(Vector2.ZERO, false, false, i % 90 > 60)
			bad += int(not _lens_ok())
		check(bad == 0, "nor does it clip while orbiting (%d bad ticks)" % bad)
		place(wall[1], 0.0)
		ticks(10)
		var last := (rig.persp_camera.global_position - pivot()).length()
		for i in 150:
			tick(UP)
			var now := (rig.persp_camera.global_position - pivot()).length()
			step = maxf(step, now - last)
			last = now
		check(last > 3.1 and step < 0.12, "walking away eases it back out (%.2f m, steps under %.2f m)" % [last, step])
	# Pinned against the wall, backing into it.
	place(START, 0.0)
	var bad := 0
	for i in 120:
		tick(Vector2(0, 1), true, false, i > 60)
		bad += int(not _lens_ok())
	check(bad == 0, "backed against a wall it stays clear (%d bad ticks)" % bad)
	check(rig.should_hide_wizard() == not player.wizard.visible, "and the wizard hides if the lens is that close")
	# Strafing past the cliff with the camera on its side, looking about.
	place(Vector3(-6.2, 0, 1), -PI * 0.5)
	bad = 0
	var nearest := INF
	for i in 200:
		rig.add_look_delta(Vector2(14.0 * sin(i * 0.05), 5.0 * cos(i * 0.07)))
		tick(Vector2(-1, 0), true)
		bad += int(not _lens_ok())
		nearest = minf(nearest, rig.persp_camera.global_position.distance_to(pivot()))
	check(bad == 0 and nearest < 1.5 and player.ground_pos.z < -8.0, "along a cliff it stays clear (%d bad ticks, as near as %.2f m)" % [bad, nearest])
	place(Vector3(4.25, 0, 2.5), 0.0)
	bad = 0
	nearest = INF
	for i in 360:
		rig.add_look_delta(Vector2(10, 0))
		tick()
		bad += int(not _lens_ok())
		nearest = minf(nearest, rig.persp_camera.global_position.distance_to(pivot()))
	check(bad == 0 and nearest < 2.0, "and round a tree trunk (%d bad ticks, as near as %.2f m)" % [bad, nearest])
	place(Vector3.ZERO, 0.0)
	rig.add_look_delta(Vector2(0, -4000))
	ticks(60)
	check(_lens_ok(), "looking up keeps it above the ground")


func _check_look() -> void:
	place(Vector3.ZERO, 0.0, Rig.Mode.THIRD_PERSON_OTS)
	rig.add_look_delta(Vector2(0, -9000))
	ticks(60)
	check(absf(rad_to_deg(rig.orbit_pitch) - 48.0) < 0.1, "pitch stops at +48")
	rig.add_look_delta(Vector2(0, 9000))
	ticks(60)
	check(absf(rad_to_deg(rig.orbit_pitch) + 38.0) < 0.1, "pitch stops at -38")
	for mode: int in [Rig.Mode.THIRD_PERSON_OTS, Rig.Mode.FIRST_PERSON]:
		place(Vector3.ZERO, 0.0, mode)
		rig.steer_look = 1.0
		ticks(60)
		rig.steer_look = 0.0
		ticks(30)
		check(absf(rad_to_deg(rig.orbit_yaw) + 115.0) < 0.5, "%s: E turns right 115 degrees a second" % rig.get_mode_name())
	place(Vector3.ZERO, 0.0, Rig.Mode.DIORAMA_25D)
	rig.steer_look = 1.0
	rig.add_look_delta(Vector2(500, 0))
	ticks(10)
	rig.steer_look = 0.0
	check(is_zero_approx(rig.orbit_yaw), "the diorama ignores both")
	# Coming back from a turned view, the diorama takes the nearest quarter.
	place(Vector3.ZERO, 0.0, Rig.Mode.THIRD_PERSON_OTS)
	rig.add_look_delta(Vector2(-deg_to_rad(80.0) / Rig.MOUSE_TURN, 0))
	ticks(40)
	rig.set_mode(Rig.Mode.DIORAMA_25D)
	_ride()
	check(rig.yaw_index == 1 and absf(angle_difference(rig.iso_camera.rotation.y, PI * 0.5)) < 0.001, "back in the diorama it squares up to the nearest quarter")
	rig.rotate_iso_step(-1)
	ticks(30)


## Every corner of `part` as shares of the frame, with the middles of the edges between.
func _spots(part: Node3D) -> PackedVector2Array:
	var spots := PackedVector2Array()
	var cam := rig.persp_camera
	for node: MeshInstance3D in part.find_children("*", "MeshInstance3D", true, false):
		var corners := node.mesh.get_faces()
		for i in corners.size():
			var a := corners[i]
			var b := corners[i + 1 if i % 3 < 2 else i - 2]
			for p: Vector3 in [a, (a + b) * 0.5]:
				var at := node.global_transform * p
				if not cam.is_position_behind(at):
					spots.append(cam.unproject_position(at) / Vector2(view.size))
	return spots


func _check_viewmodel() -> void:
	for size: Vector2i in [FRAME, Vector2i(1280, 1024), Vector2i(2560, 1080)]:
		view.size = size
		place(Vector3.ZERO, 0.0, Rig.Mode.FIRST_PERSON)
		var low := 0.0
		var left := 1.0
		var top := 1.0
		var lane := 0
		var brim_seen := 0
		for i in 72:
			# Standing, then sprinting, turning and casting all at once.
			if i >= 24:
				rig.add_look_delta(Vector2(30.0 if i < 48 else -30.0, 0))
			tick(Vector2.ZERO if i < 24 else UP, true, i >= 24)
			if i % 3 != 0:
				continue
			for at in _spots(rig.brim):
				if at.x >= 0.0 and at.x <= 1.0 and at.y >= 0.0:
					brim_seen += 1
					low = maxf(low, at.y)
				lane += int(at.x > 0.35 and at.x < 0.65 and at.y > 0.12 and at.y < 0.80)
			for at in _spots(rig.staff):
				if at.x <= 1.0 and at.y <= 1.0:
					left = minf(left, at.x)
					top = minf(top, at.y)
				lane += int(at.x > 0.35 and at.x < 0.65 and at.y > 0.12 and at.y < 0.80)
		var title := "%dx%d: " % [size.x, size.y]
		check(brim_seen > 0 and low <= 0.07 and low > 0.03, title + "brim reaches down %.1f%%" % (low * 100.0))
		check(left >= 0.66 and top >= 0.55, title + "staff stays right of %.1f%% and below %.1f%%" % [left * 100.0, top * 100.0])
		check(lane == 0, title + "nothing in the combat lane (%d)" % lane)
	view.size = FRAME
	place(Vector3.ZERO, 0.0, Rig.Mode.FIRST_PERSON)
	ticks(30)
	var rest := rig.staff.position
	tick(Vector2.ZERO, false, true)
	var kick := 0.0
	for i in 8:
		tick()
		kick = maxf(kick, rig.staff.position.distance_to(rest))
	ticks(20)
	check(kick > 0.005 and rig.staff.position.distance_to(rest) < kick * 0.5, "a cast kicks the staff, and it settles")


func _check_walking() -> void:
	for mode in 3:
		place(Vector3.ZERO, 0.0, mode)
		ticks(20, UP)
		var from := player.ground_pos
		ticks(60, UP)
		var walked := Vector2(player.ground_pos.x - from.x, player.ground_pos.z - from.z)
		check(absf(walked.length() - 3.2) < 0.02 and walked.y < -3.1, "%s: walks 3.2 m/s" % rig.get_mode_name())
		place(Vector3.ZERO, 0.0)
		ticks(20, UP, true)
		from = player.ground_pos
		ticks(60, UP, true)
		check(absf(Vector2(player.ground_pos.x - from.x, player.ground_pos.z - from.z).length() - 5.8) < 0.03 and player.sprinting,
				"%s: sprints 5.8 m/s" % rig.get_mode_name())
		tick()
		check(player.velocity == Vector2.ZERO and not player.sprinting, "%s: stops at once" % rig.get_mode_name())
		check(player.aim_reticle.visible == (mode == Rig.Mode.DIORAMA_25D), "%s: ground reticle %s" % [rig.get_mode_name(), "shown" if mode == 0 else "hidden"])
	# Walls
	place(START, PI, Rig.Mode.THIRD_PERSON_OTS)
	var inside := 0
	for i in 200:
		tick(Vector2(0.5, -1), true)
		inside += int(_blocked(player.ground_pos.x, player.ground_pos.z, 0.0))
	check(inside == 0 and absf(player.ground_pos.x - START.x) > 2.0, "slides along a wall and never enters it")
	check(absf(player.visual_position().y - _height(player.ground_pos.x, player.ground_pos.z)) < 0.001, "feet stay on the ground")
	# Facing over the shoulder
	place(Vector3.ZERO, 0.0, Rig.Mode.THIRD_PERSON_OTS)
	ticks(30, Vector2(1, 0))
	check(player.facing.dot(Vector3.RIGHT) > 0.99, "over the shoulder the wizard faces where they run")
	ticks(20, Vector2(1, 0), false, true)
	check(player.facing.dot(Vector3.FORWARD) > 0.95 and player.velocity.x > 3.0, "aiming, they strafe facing the reticle")
	ticks(30, Vector2(0, 1))
	check(player.facing.dot(Vector3.BACK) > 0.99, "running back, they face the camera")
	tick(Vector2(0, 1), false, true)
	check(last_shot.fired and player.facing.dot(Vector3.FORWARD) > 0.9, "and a cast snaps them round at once")
	# Bad starts and pose rates
	player.teleport_to(SOLIDS[1].get_center(), 0.0)
	check(not _blocked(player.ground_pos.x, player.ground_pos.z, 0.3), "a start inside a cliff moves to open ground")
	check(player.pose_fps == 15 and player.cycle_pose_rate() == 12 and player.cycle_pose_rate() == 60 and player.cycle_pose_rate() == 15, "T cycles 15, 12 and 60 poses a second")
	check(not player.crystal_light.shadow_enabled, "the crystal light casts no shadows")


## Flies the last shot. Returns how close it passed to `aim`, level only if asked.
func _miss(aim: Vector3, level: bool) -> float:
	var bolt := Bolt.new()
	view.add_child(bolt)
	bolt.setup(last_shot.origin, last_shot.dir, Callable(), 0.0)
	var miss := INF
	for i in 400:
		var off := bolt._path(Bolt.MAX_RANGE * i / 400.0) - aim
		if level:
			off.y = 0.0
		miss = minf(miss, off.length())
	bolt.free()
	return miss


func _check_bolts() -> void:
	place(Vector3.ZERO, 0.0, Rig.Mode.DIORAMA_25D)
	var worst := 0.0
	for quarter in 4:
		for spot: Vector2 in [Vector2(400, 300), Vector2(1000, 250), Vector2(560, 560), Vector2(900, 500)]:
			ticks(30)
			tick(Vector2.ZERO, false, true, false, spot)
			var aim := player.aim_world_pos
			check_quiet(rig.iso_camera.unproject_position(aim).distance_to(spot) < 40.0, "the ground aim lies under the cursor")
			worst = maxf(worst, _miss(aim, true))
			check_quiet(last_shot.fired and is_zero_approx(last_shot.dir.y), "diorama bolts fly level")
		rig.rotate_iso_step(1)
		ticks(30)
	check(worst < 0.1, "2.5D Diorama: bolts pass over the cursor (worst %.3f m)" % worst)
	for mode: int in [Rig.Mode.THIRD_PERSON_OTS, Rig.Mode.FIRST_PERSON]:
		worst = 0.0
		for hold: bool in [false, true]:
			for look: Vector2 in [Vector2(0, 0), Vector2(200, 120), Vector2(-300, -100), Vector2(900, 60), Vector2(1430, -40)]:
				place(Vector3.ZERO, 0.0, mode)
				rig.add_look_delta(look)
				ticks(40, Vector2.ZERO, false, hold)
				tick(Vector2.ZERO, false, true, hold)
				var aim := player.aim_world_pos
				check_quiet(rig.persp_camera.unproject_position(aim).distance_to(CENTER) < 2.0, "the aim lies under the reticle")
				check_quiet(last_shot.fired and last_shot.dir.is_normalized(), "a bolt leaves")
				worst = maxf(worst, _miss(aim, false))
		check(worst < 0.15, "%s: bolts land on the reticle (worst %.3f m)" % [rig.get_mode_name(), worst])
	# A wall ahead, near and at an angle, then a physics one.
	for mode: int in [Rig.Mode.THIRD_PERSON_OTS, Rig.Mode.FIRST_PERSON]:
		place(Vector3(0, 0, 7), PI, mode)
		ticks(30)
		tick(Vector2.ZERO, false, true)
		check(absf(player.aim_world_pos.z - SOLIDS[0].position.z) < 0.05 and _miss(player.aim_world_pos, false) < 0.1, "%s: the aim rests on a wall" % rig.get_mode_name())
		place(Vector3(22, 0, -3), PI, mode)
		ticks(30)
		tick(Vector2.ZERO, false, true)
		check(absf(player.aim_world_pos.z - BODY.position.z) < 0.05 and _miss(player.aim_world_pos, false) < 0.1, "%s: and on a physics wall" % rig.get_mode_name())
	place(Vector3.ZERO, 0.0, Rig.Mode.FIRST_PERSON)
	ticks(10)
	tick(Vector2.ZERO, false, true)
	check(last_shot.origin.distance_to(rig.crystal.global_position) < 0.05, "first-person bolts leave the staff on the screen")
	check(last_shot.dir.angle_to(rig.get_aim_ray(last_shot.origin, CENTER, 0.0)) < 0.02, "get_aim_ray agrees")
	var casts := 0
	for i in 60:
		tick(Vector2.ZERO, false, true)
		casts += int(last_shot.fired)
	check(casts == 2 or casts == 3, "holding the button casts every 0.35 s")


## Only speaks up when something is wrong.
func check_quiet(ok: bool, what: String) -> void:
	if not ok:
		check(false, what)


func _check_click_to_move() -> void:
	place(Vector3.ZERO, 0.0, Rig.Mode.DIORAMA_25D)
	check(player.toggle_control_mode() == "Click-to-Move", "M turns on click-to-move")
	var goal := Vector3(3, 0, -4)
	player.set_move_target(goal)
	check(player.waypoint_ring.visible, "the waypoint shows")
	var time := 0
	while player.has_move_target and time < 300:
		tick()
		time += 1
	check(Vector2(player.ground_pos.x - goal.x, player.ground_pos.z - goal.z).length() < 0.3 and not player.waypoint_ring.visible, "the wizard arrives and it goes")
	player.set_move_target(Vector3(-6, 0, 4))
	ticks(10)
	check(player.has_move_target and player.velocity != Vector2.ZERO, "a second click sets off again")
	tick(UP)
	check(not player.has_move_target and not player.waypoint_ring.visible, "WASD interrupts")
	place(START, 0.0)
	player.set_move_target(Vector3(0, 0, 14))
	time = 0
	while player.has_move_target and time < 600:
		tick()
		time += 1
	check(time < 600, "a spot behind a wall is given up on")
	player.set_move_target(Vector3(2, 0, 2))
	rig.set_mode(Rig.Mode.THIRD_PERSON_OTS)
	tick()
	check(not player.has_move_target, "leaving the diorama cancels it")
	player.set_move_target(Vector3(2, 0, 2))
	check(not player.has_move_target, "and it cannot start elsewhere")
	player.toggle_control_mode()


func _check_reveal() -> void:
	place(Vector3.ZERO, 0.0, Rig.Mode.FIRST_PERSON)
	check(rig.trace.multimesh.visible_instance_count == 0, "no trace before the reveal")
	var seen := 0
	for i in 40:
		rig.set_reveal(i / 39.0)
		player.set_reveal(i / 39.0)
		tick()
		var now := rig.trace.multimesh.visible_instance_count
		check_quiet(now >= seen, "the trace only grows")
		seen = now
	check(seen == rig.trace.multimesh.instance_count, "Tab lights the emerald trace up the staff")
	check(player.crystal_light.light_color.is_equal_approx(Player.PHOSPHOR), "and turns the crystal's light")
	rig.set_reveal(0.0)
	player.set_reveal(0.0)
	tick()
	check(rig.trace.multimesh.visible_instance_count == 0 and player.crystal_light.light_color.is_equal_approx(Player.CYAN), "and back")
