extends Node3D
## Side-by-side driver. Rig A (left) and Rig B (right) get the same input on the
## same tick; each has its own kinematics only because the ground differs.
##
## step() is the whole tick, so a test can play the bench without a window.

const Stage := preload("res://rig_bench/scripts/bench_stage.gd")
const Kinematics := preload("res://rig_bench/scripts/wizard_kinematics.gd")
const RigA := preload("res://rig_bench/scripts/rig_a_layered_2d.gd")
const RigB := preload("res://rig_bench/scripts/rig_b_illustrated_3d.gd")
const STIPPLE := preload("res://rig_bench/shaders/stipple_post.gdshader")

const PAIR_OFFSET := 0.85
const START := Vector2(-5.2, 0.0)
const EDGE := 0.5
const STEP_UP := 0.15               ## anything higher is a wall
const CROWD := 20

enum Stress { PAIR, CROWD_A, CROWD_B }
const STRESS_NAMES: Array[String] = ["1v1", "20x Rig A", "20x Rig B"]

## name, yaw, pitch, distance, look height
const CAMERAS: Array[Array] = [
	["3/4 gameplay", 0.0, -30.0, 7.4, 0.70],
	["close-up bob inspector", 0.0, -9.0, 4.9, 0.78],
	["ramp / side light", 38.0, -15.0, 6.6, 0.70],
]

## Demo: name, seconds, walking. The turntable turns once over its length.
const DEMO: Array[Array] = [
	["turntable", 6.0, false],
	["lantern walk-by", 2.6, true],
	["ramp climb", 2.25, true],
	["abrupt stop", 1.6, false],
	["idle", 3.4, false],
]

var stage: Stage
var kin_a := Kinematics.new()
var kin_b := Kinematics.new()
var rig_a: RigA
var rig_b: RigB
var camera: Camera3D
var post: ColorRect
var overlay: Label

var centre := START
var demo_on := true
var demo_stage := 0
var demo_time := 0.0
var camera_preset := 0
var zoom := 1.0
var stress := Stress.PAIR
var crowd: Array[Node3D] = []
var crowd_kin: Array[Kinematics] = []
var crowd_ms := 0.0

var _zoom_goal := 1.0
var _look := Vector3.ZERO
var _cam_yaw := 0.0
var _cam_pitch := 0.0
var _cam_distance := 7.4
var _ticks := 0


func _ready() -> void:
	stage = Stage.new()
	add_child(stage)
	rig_a = RigA.new()
	add_child(rig_a)
	rig_b = RigB.new()
	add_child(rig_b)
	kin_a.height_at = Stage.get_ground_height
	kin_b.height_at = Stage.get_ground_height

	camera = Camera3D.new()
	camera.fov = 34.0
	camera.near = 0.1
	camera.far = 60.0
	add_child(camera)

	var under := CanvasLayer.new()
	under.layer = 1
	add_child(under)
	post = ColorRect.new()
	post.set_anchors_preset(Control.PRESET_FULL_RECT)
	post.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var material := ShaderMaterial.new()
	material.shader = STIPPLE
	post.material = material
	post.visible = false
	under.add_child(post)
	var over := CanvasLayer.new()
	over.layer = 2
	add_child(over)
	overlay = Label.new()
	overlay.position = Vector2(14.0, 10.0)
	overlay.add_theme_font_size_override("font_size", 13)
	overlay.add_theme_color_override("font_color", Color("c9d2ff"))
	overlay.add_theme_color_override("font_outline_color", Color("05040f"))
	overlay.add_theme_constant_override("outline_size", 5)
	over.add_child(overlay)

	reset()


func reset() -> void:
	centre = START
	demo_stage = 0
	demo_time = 0.0
	kin_a.teleport(centre.x - PAIR_OFFSET, centre.y)
	kin_b.teleport(centre.x + PAIR_OFFSET, centre.y)
	rig_b.set_pose_rate(rig_b.pose_fps)
	_aim_camera(1.0)
	rig_a.apply(kin_a, camera.basis, 1.0)
	rig_b.apply(kin_b, camera.basis, 1.0)


func _physics_process(dt: float) -> void:
	var move := Vector2(
		float(_held(KEY_D, KEY_RIGHT)) - float(_held(KEY_A, KEY_LEFT)),
		float(_held(KEY_S, KEY_DOWN)) - float(_held(KEY_W, KEY_UP)))
	step(dt, move)


func _held(a: Key, b: Key) -> bool:
	return Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom_by(0.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom_by(1.1)
	if not (event is InputEventKey and event.pressed and not event.echo):
		return
	match event.physical_keycode:
		KEY_SPACE:
			demo_on = not demo_on
			if demo_on:
				reset()
		KEY_1: camera_preset = 0
		KEY_2: camera_preset = 1
		KEY_3: camera_preset = 2
		KEY_Q: _zoom_by(1.15)
		KEY_E: _zoom_by(0.87)
		KEY_T:
			rig_b.cycle_pose_rate()
			for rig in crowd:
				if rig is RigB:
					rig.set_pose_rate(rig_b.pose_fps)
		KEY_B:
			var preset := (kin_a.bob_preset + 1) % Kinematics.BOB_NAMES.size()
			for k: Kinematics in [kin_a, kin_b] + crowd_kin:
				k.bob_preset = preset
		KEY_G: post.visible = not post.visible
		KEY_M: set_stress((stress + 1) % 3)
		KEY_H: overlay.visible = not overlay.visible
		KEY_R: reset()
		KEY_ESCAPE: get_tree().quit()


func _zoom_by(factor: float) -> void:
	_zoom_goal = clampf(_zoom_goal * factor, 0.45, 2.2)


## One tick. `move` is camera-relative: x right, y toward the viewer.
func step(dt: float, move: Vector2) -> void:
	_ticks += 1
	stage.step(dt)
	if move != Vector2.ZERO:
		demo_on = false
	if stress != Stress.PAIR:
		_step_crowd(dt)
	elif demo_on:
		_step_demo(dt)
	else:
		var turn := deg_to_rad(CAMERAS[camera_preset][1])
		step_pair(dt, move.limit_length(1.0).rotated(-turn) * Kinematics.WALK_SPEED)
	_aim_camera(1.0 - exp(-7.0 * dt))
	if overlay.visible and _ticks % 6 == 0:
		overlay.text = _telemetry()


## Moves both rigs by the same world velocity, or neither.
func step_pair(dt: float, velocity: Vector2, face_yaw := NAN) -> void:
	if not _can_move(Vector2(velocity.x, 0.0) * dt):
		velocity.x = 0.0
	if not _can_move(Vector2(0.0, velocity.y) * dt):
		velocity.y = 0.0
	kin_a.step(dt, velocity, face_yaw)
	kin_b.step(dt, velocity, face_yaw)
	centre = Vector2(kin_a.ground_pos.x + PAIR_OFFSET, kin_a.ground_pos.z)
	rig_a.apply(kin_a, camera.basis, dt)
	rig_b.apply(kin_b, camera.basis, dt)


func _can_move(by: Vector2) -> bool:
	if by == Vector2.ZERO:
		return true
	for k: Kinematics in [kin_a, kin_b]:
		var x := k.ground_pos.x + by.x
		var z := k.ground_pos.z + by.y
		if maxf(absf(x), absf(z)) > Stage.HALF - EDGE:
			return false
		if absf(Stage.get_ground_height(x, z) - k.ground_pos.y) > STEP_UP:
			return false
	return true


func _step_demo(dt: float) -> void:
	var part: Array = DEMO[demo_stage]
	demo_time += dt
	if part[0] == "turntable":
		step_pair(dt, Vector2.ZERO, wrapf(TAU * minf(demo_time / part[1], 1.0), -PI, PI))
	else:
		step_pair(dt, Vector2(Kinematics.WALK_SPEED, 0.0) if part[2] else Vector2.ZERO)
	if demo_time >= part[1]:
		demo_time = 0.0
		demo_stage += 1
		if demo_stage == DEMO.size():
			reset()


# ---------------------------------------------------------------------- crowds

func set_stress(which: int) -> void:
	stress = which as Stress
	for rig in crowd:
		rig.queue_free()
	crowd.clear()
	crowd_kin.clear()
	crowd_ms = 0.0
	rig_a.visible = stress == Stress.PAIR
	rig_b.visible = stress == Stress.PAIR
	# Hidden viewports would otherwise keep rendering and cloud the comparison.
	for v: SubViewport in [rig_a.diffuse_viewport, rig_a.normal_viewport]:
		v.render_target_update_mode = SubViewport.UPDATE_ALWAYS if stress == Stress.PAIR else SubViewport.UPDATE_DISABLED
	if stress == Stress.PAIR:
		return
	for i in CROWD:
		var k := Kinematics.new()
		k.height_at = Stage.get_ground_height
		k.bob_preset = kin_a.bob_preset
		k.teleport(-6.0 + 1.5 * (i % 5), 0.4 + 1.5 * (i / 5), i * 0.7)
		crowd_kin.append(k)
		var rig: Node3D = RigA.new() if stress == Stress.CROWD_A else RigB.new()
		add_child(rig)
		if rig is RigB:
			rig.set_pose_rate(rig_b.pose_fps)
		crowd.append(rig)


## Everyone patters round a small circle, each at their own point of it.
func step_crowd_kinematics(dt: float) -> void:
	for i in crowd.size():
		var a := crowd_kin[i].yaw + 1.9 * dt
		crowd_kin[i].step(dt, Vector2(sin(a), cos(a)) * 1.2, a)


func step_crowd_rigs(dt: float) -> void:
	for i in crowd.size():
		crowd[i].apply(crowd_kin[i], camera.basis, dt)


func _step_crowd(dt: float) -> void:
	var t0 := Time.get_ticks_usec()
	step_crowd_kinematics(dt)
	step_crowd_rigs(dt)
	crowd_ms = lerpf(crowd_ms, (Time.get_ticks_usec() - t0) / 1000.0, 0.05 if crowd_ms > 0.0 else 1.0)


# ------------------------------------------------------------ camera, overlay

func _aim_camera(blend: float) -> void:
	var preset: Array = CAMERAS[camera_preset]
	zoom = lerpf(zoom, _zoom_goal, blend)
	_cam_yaw = lerpf(_cam_yaw, deg_to_rad(preset[1]), blend)
	_cam_pitch = lerpf(_cam_pitch, deg_to_rad(preset[2]), blend)
	_cam_distance = lerpf(_cam_distance, preset[3], blend)
	var target := Vector3(centre.x, (kin_a.ground_pos.y + kin_b.ground_pos.y) * 0.5 + preset[4], centre.y)
	var distance := _cam_distance * zoom
	if stress != Stress.PAIR:
		target = Vector3(-3.0, 0.5, 2.4)
		distance *= 1.5
	_look = _look.lerp(target, blend)
	camera.basis = Basis.from_euler(Vector3(_cam_pitch, _cam_yaw, 0.0))
	camera.position = _look + camera.basis.z * distance


func _telemetry() -> String:
	var k := kin_a
	var lines: Array[String] = [
		"RIG A: layered 2D + normal map (left)     RIG B: illustrated 3D + ink hull (right)",
		"camera: %s    demo: %s    stress: %s    %d fps" % [CAMERAS[camera_preset][0],
			DEMO[demo_stage][0] if demo_on else "off", STRESS_NAMES[stress], Engine.get_frames_per_second()],
	]
	if stress == Stress.PAIR:
		lines.append("bob %s: %s   phase %.2f   head %.2f m/s (body %.2f)   offset %+.3f m   rise %.3f m" % [
			Kinematics.BOB_NAMES[k.bob_preset], "HOLD  " if k.is_holding() else "THRUST", k.foot_phase,
			k.head_velocity.length(), k.velocity.length(), k.head_local_offset, k.bob_y])
		lines.append("hat tip %+.1f deg   cloak sway %.1f deg   staff lag %.1f deg   steps %d" % [
			rad_to_deg(k.hat_tip_angle), rad_to_deg(k.cloak_sway.length()), rad_to_deg(k.staff_lag.length()), k.step_count])
		lines.append("A view %d of 8, %d snaps     B pose clock %d fps, %d poses" % [
			rig_a.view, rig_a.snap_count, rig_b.pose_fps, rig_b.pose_updates])
	else:
		lines.append("crowd script time %.2f ms/tick" % crowd_ms)
	lines.append("")
	lines.append("WASD move   Space demo   1/2/3 camera   Q/E/wheel zoom   T pose rate   B bob")
	lines.append("G stipple   M stress   H hide this   R reset   Esc quit")
	return "\n".join(lines)
