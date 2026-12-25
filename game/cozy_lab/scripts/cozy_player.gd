extends Node3D
## The wizard on foot in the cozy lab, in all three camera modes: walking, aiming, casting and,
## in the diorama, click-to-move. Keep this node at the origin; the wizard moves inside it in
## world coordinates.
##
## Call step_player() once per physics tick, then CozyCameraRig.step(). The body glides every
## tick, while the limbs hold each pose for a moment, like drawings.
##
## It knows the world only through the functions given to setup(). Yaw 0 looks along -Z.

const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const ProvincePlayer := preload("res://province/scripts/province_player.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")

enum { WASD_AIM, CLICK_TO_MOVE }
const MODE_NAMES: Array[String] = ["WASD + Mouse Aim", "Click-to-Move"]

const WALK_SPEED := 3.2
const SPRINT_SPEED := 5.8
const ACCEL := 45.0

const BODY_R := 0.3                 ## how far ahead collision looks
const MAX_STEP := 0.5               ## the tallest rise or drop within that reach
const SLIDE_STEP := deg_to_rad(7.5)
const SLIDE_TRIES := 10             ## up to 75 degrees off; head-on stops

const ARRIVE := 0.25
const STUCK_TIME := 0.4

const AIM_TURN := 30.0              ## how briskly the wizard turns to the aim, per second
const WALK_TURN := 14.0
const LEAN := 0.35                  ## share of the ground's tilt the body takes on

const POSE_RATES: Array[int] = [15, 12, 60]
const CAST_COOLDOWN := 0.35
const CAST_TIME := 0.4167           ## the length of the Cast clip
const IDLE_RATE := 0.45             ## slows the Idle clip down to a breath
const CADENCE := 5.2                ## steps per second at WALK_SPEED
const BLINK_EVERY := 3.1
const BLINK_TIME := 0.17

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")
const AMBER := Color("ffc828")

var wizard: WizardMesh
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var aim_reticle: MeshInstance3D
var waypoint_ring: MeshInstance3D

## Optional: tells where first-person bolts start and when to hide the wizard.
var camera_rig: CameraRig

var control_mode := WASD_AIM
var camera_mode: int = CameraRig.Mode.DIORAMA_25D
var aim_world_pos := Vector3.ZERO
var ground_pos := Vector3.ZERO      ## where the wizard stands
var ground_normal := Vector3.UP
var velocity := Vector2.ZERO        ## world XZ, after collision
var sprinting := false              ## and getting somewhere; aiming over the shoulder walks
var facing := Vector3.FORWARD
var move_target := Vector3.ZERO
var has_move_target := false
var cast_timer := 0.0               ## counts down from CAST_TIME
var cast_cooldown := 0.0
var pose_fps := POSE_RATES[0]
var reveal := 0.0

var _height_fn := Callable()
var _walkable_fn := Callable()
var _blocked_fn := Callable()
var _yaw := 0.0                     ## of the model, which faces +Z at 0
var _drive := Vector2.ZERO          ## velocity before collision
var _slide_side := 1.0
var _nearest := INF                 ## closest yet to the move target
var _stuck := 0.0
var _time := 0.0
var _stride := 0.0                  ## 0..1 through the Walk clip
var _pose_clock := 0.0


func _init() -> void:
	name = "CozyPlayer"
	wizard = WizardMesh.new()
	wizard.name = "Wizard"
	add_child(wizard)
	var clips := wizard.anim_player
	clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	clips.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
	clips.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR
	clips.get_animation("Cast").loop_mode = Animation.LOOP_NONE

	contact_shadow = ProvincePlayer._make_contact_shadow()
	add_child(contact_shadow)
	crystal_light = OmniLight3D.new()
	crystal_light.name = "CrystalLight"
	crystal_light.light_color = CYAN
	crystal_light.light_energy = 1.2
	crystal_light.light_specular = 0.2
	crystal_light.omni_range = 4.0
	crystal_light.omni_attenuation = 1.3
	crystal_light.shadow_enabled = false
	# It would burn the first-person staff white from this close.
	crystal_light.light_cull_mask &= ~CameraRig.ProvinceEyes.VIEW_LAYER
	add_child(crystal_light)

	aim_reticle = ProvincePlayer._make_ring("AimReticle", 0.34, 0.44, 4, CYAN)
	add_child(aim_reticle)
	waypoint_ring = ProvincePlayer._make_ring("WaypointRing", 0.38, 0.5, 1, AMBER)
	waypoint_ring.visible = false
	add_child(waypoint_ring)


## Call once this node is in the tree. `height_fn(x, z) -> float` is the ground, decks
## included; `walkable_fn(x, z) -> bool` says where feet may go and `blocked_fn(x, z, radius)
## -> bool` whether something stands in the way.
func setup(start_pos: Vector3, start_yaw: float, height_fn: Callable, walkable_fn: Callable, blocked_fn: Callable) -> void:
	_height_fn = height_fn
	_walkable_fn = walkable_fn
	_blocked_fn = blocked_fn
	teleport_to(start_pos, start_yaw)


## Puts the wizard on the ground at (pos.x, pos.z), standing still, or on the nearest open
## ground. Follow with CozyCameraRig.jump_to().
func teleport_to(pos: Vector3, yaw: float) -> void:
	velocity = Vector2.ZERO
	_drive = Vector2.ZERO
	sprinting = false
	cast_timer = 0.0
	cast_cooldown = 0.0
	clear_move_target()
	_turn_to(yaw + PI)
	var spot := _nearest_open(Vector2(pos.x, pos.z))
	_stand_at(spot.x, spot.y)
	aim_world_pos = ground_pos + facing * 4.0
	_place_reticle()
	_take_pose()


## One tick. `move_world_xz` comes from CozyCameraRig.world_move_from_input() and `aim_world`
## from its compute_aim_world(). `aim_hold` keeps the wizard facing the aim between casts.
## When `fired`, spawn a bolt at `origin` along `dir`.
func step_player(dt: float, move_world_xz: Vector2, sprint: bool, aim_world: Vector3, cast_pressed: bool,
		mode: int, aim_hold: bool) -> Dictionary:
	_time += dt
	cast_cooldown = maxf(0.0, cast_cooldown - dt)
	cast_timer = maxf(0.0, cast_timer - dt)
	aim_world_pos = aim_world
	camera_mode = mode
	if mode != CameraRig.Mode.DIORAMA_25D:
		clear_move_target()

	var hurry := sprint and not (aim_hold and mode == CameraRig.Mode.THIRD_PERSON_OTS)
	var speed := SPRINT_SPEED if hurry else WALK_SPEED
	var wanted := move_world_xz.limit_length(1.0) * speed
	if wanted.length() > 0.05:
		clear_move_target()
	elif has_move_target:
		wanted = _toward_target(dt, speed)
	_move(dt, wanted)
	sprinting = hurry and velocity != Vector2.ZERO

	var fired := cast_pressed and cast_cooldown <= 0.0
	if fired:
		cast_cooldown = CAST_COOLDOWN
		cast_timer = CAST_TIME
	_face(dt, aim_hold, fired)
	_animate(dt, fired)
	_place_reticle()
	_show_body()
	var origin := crystal_world_position()
	return {"fired": fired, "origin": origin, "dir": CameraRig.shot_direction(origin, aim_world_pos, ground_pos, _ahead(), mode)}


## Swaps between the diorama's two control schemes, and returns the new one's name.
func toggle_control_mode() -> String:
	control_mode = CLICK_TO_MOVE if control_mode == WASD_AIM else WASD_AIM
	clear_move_target()
	_place_reticle()
	return get_control_mode_name()


func get_control_mode_name() -> String:
	return MODE_NAMES[control_mode]


## Walks toward a spot in a straight line, sliding round what it can. Gives up when it stops
## getting closer. Only for the diorama.
func set_move_target(world_pos: Vector3) -> void:
	if camera_mode != CameraRig.Mode.DIORAMA_25D:
		return
	move_target = Vector3(world_pos.x, _height_fn.call(world_pos.x, world_pos.z), world_pos.z)
	has_move_target = true
	_nearest = INF
	_stuck = 0.0
	waypoint_ring.transform = _flat_on_ground(move_target, 0.06)
	waypoint_ring.visible = true


func clear_move_target() -> void:
	has_move_target = false
	waypoint_ring.visible = false


func cycle_pose_rate() -> int:
	pose_fps = POSE_RATES[(POSE_RATES.find(pose_fps) + 1) % POSE_RATES.size()]
	return pose_fps


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	wizard.set_reveal(reveal)
	var glow := CYAN.lerp(PHOSPHOR, reveal)
	crystal_light.light_color = glow
	(aim_reticle.material_override as StandardMaterial3D).albedo_color = glow


## Where the wizard is drawn.
func visual_position() -> Vector3:
	return wizard.position


## The crystal the player sees: the one before the eyes in first person, else the wizard's.
func crystal_world_position() -> Vector3:
	if camera_mode == CameraRig.Mode.FIRST_PERSON and camera_rig != null:
		return camera_rig.fp_crystal_position(ground_pos)
	return wizard.crystal_world_position()


# Ground

func is_open(x: float, z: float) -> bool:
	return _walkable_fn.call(x, z) and not _blocked_fn.call(x, z, BODY_R)


func _normal_at(x: float, z: float) -> Vector3:
	const E := 0.1
	const LEDGE := 0.15
	var here: float = _height_fn.call(x, z)
	# The drop at the edge of a deck or a cliff is no slope: count what lies across it as level.
	var rise := func(dx: float, dz: float) -> float:
		var by: float = _height_fn.call(x + dx, z + dz) - here
		return by if absf(by) < LEDGE else 0.0
	return Vector3(rise.call(-E, 0.0) - rise.call(E, 0.0), 2.0 * E, rise.call(0.0, -E) - rise.call(0.0, E)).normalized()


func _stand_at(x: float, z: float) -> void:
	ground_pos = Vector3(x, _height_fn.call(x, z), z)
	ground_normal = _normal_at(x, z)


## The closest open spot, feeling outward in rings.
func _nearest_open(at: Vector2) -> Vector2:
	const RING := 0.5
	const RINGS := 80
	const SPOKES := 24
	for ring in RINGS:
		for spoke in (SPOKES if ring > 0 else 1):
			var spot := at + Vector2.from_angle(spoke * TAU / SPOKES) * ring * RING
			if is_open(spot.x, spot.y):
				return spot
	return at


# Walking

func _move(dt: float, wanted: Vector2) -> void:
	# Letting go stops the wizard at once.
	_drive = Vector2.ZERO if wanted.is_zero_approx() else _drive.move_toward(wanted, ACCEL * dt)
	velocity = _slide(Vector2(ground_pos.x, ground_pos.z), _drive, dt)
	if velocity.length() < 0.05:
		velocity = Vector2.ZERO
		return
	_stand_at(ground_pos.x + velocity.x * dt, ground_pos.z + velocity.y * dt)


## The velocity that leads to the move target, or zero once there or stuck.
func _toward_target(dt: float, speed: float) -> Vector2:
	var way := Vector2(move_target.x - ground_pos.x, move_target.z - ground_pos.z)
	var left := way.length()
	# Sliding along a wall keeps the legs busy, so only getting closer counts.
	if left < _nearest - 0.02:
		_nearest = left
		_stuck = 0.0
	else:
		_stuck += dt
	if left <= ARRIVE or _stuck > STUCK_TIME:
		clear_move_target()
		return Vector2.ZERO
	return way / left * speed


## Turns a blocked velocity aside by the smallest angle that is clear, losing the part that
## ran into the wall. Works for walls at any angle, not just the axes.
func _slide(from: Vector2, v: Vector2, dt: float) -> Vector2:
	if v.is_zero_approx() or _clear(from, v, dt):
		return v
	for i in range(1, SLIDE_TRIES + 1):
		for side: float in [_slide_side, -_slide_side]:
			var angle := i * SLIDE_STEP
			if not _clear(from, _deflect(v, angle * side), dt):
				continue
			_slide_side = side
			# Home in on the exact angle, or the heading chatters between tries.
			var shut := angle - SLIDE_STEP
			for refine in 6:
				var mid := (shut + angle) * 0.5
				if _clear(from, _deflect(v, mid * side), dt):
					angle = mid
				else:
					shut = mid
			return _deflect(v, angle * side)
	return Vector2.ZERO


static func _deflect(v: Vector2, angle: float) -> Vector2:
	return v.rotated(angle) * cos(angle)


func _clear(from: Vector2, v: Vector2, dt: float) -> bool:
	var next := from + v * dt
	var ahead := from + v.normalized() * BODY_R
	return is_open(next.x, next.y) and is_open(ahead.x, ahead.y) \
			and absf(_height_fn.call(ahead.x, ahead.y) - ground_pos.y) <= MAX_STEP


# Aiming

## Level, toward the aim. Straight ahead when the aim is underfoot.
func _toward_aim() -> Vector3:
	if camera_mode == CameraRig.Mode.FIRST_PERSON and camera_rig != null:
		return Vector3(-sin(camera_rig.orbit_yaw), 0.0, -cos(camera_rig.orbit_yaw))
	var way := Vector3(aim_world_pos.x - ground_pos.x, 0.0, aim_world_pos.z - ground_pos.z)
	return way.normalized() if way.length() > 0.15 else facing


## The way to shoot when the aim is too close to give one.
func _ahead() -> Vector3:
	if camera_mode == CameraRig.Mode.DIORAMA_25D or camera_rig == null:
		return facing
	return camera_rig._ahead()


func _face(dt: float, aim_hold: bool, fired: bool) -> void:
	var held := aim_hold and (camera_mode != CameraRig.Mode.DIORAMA_25D or control_mode == WASD_AIM)
	if fired or camera_mode == CameraRig.Mode.FIRST_PERSON:
		# At once, so the bolt leaves from the right side.
		var aim := _toward_aim()
		_turn_to(atan2(aim.x, aim.z))
	elif cast_timer > 0.0 or held:
		var aim := _toward_aim()
		_turn_to(lerp_angle(_yaw, atan2(aim.x, aim.z), 1.0 - exp(-AIM_TURN * dt)))
	elif velocity != Vector2.ZERO:
		_turn_to(lerp_angle(_yaw, atan2(velocity.x, velocity.y), 1.0 - exp(-WALK_TURN * dt)))


func _turn_to(yaw: float) -> void:
	_yaw = wrapf(yaw, -PI, PI)
	facing = Vector3(sin(_yaw), 0.0, cos(_yaw))


## Only the diorama has a reticle on the ground. Click-to-move shows it just while casting:
## there the cursor picks spots to walk to.
func _place_reticle() -> void:
	aim_reticle.visible = camera_mode == CameraRig.Mode.DIORAMA_25D and (control_mode == WASD_AIM or cast_timer > 0.0)
	if aim_reticle.visible:
		aim_reticle.transform = _flat_on_ground(aim_world_pos, 0.07)


func _show_body() -> void:
	var hidden := camera_rig.should_hide_wizard() if camera_rig != null else camera_mode == CameraRig.Mode.FIRST_PERSON
	wizard.visible = not hidden
	contact_shadow.visible = not hidden


# Posing

func _animate(dt: float, fired: bool) -> void:
	var speed := velocity.length()
	if speed > 0.0:
		# Backing away from the aim walks the steps in reverse.
		var way := -1.0 if velocity.dot(Vector2(facing.x, facing.z)) < -0.1 * speed else 1.0
		_stride = fposmod(_stride + way * CADENCE * sqrt(speed / WALK_SPEED) * 0.5 * dt, 1.0)
	_pose_clock += dt * pose_fps
	# The slack keeps 60 fps at one pose per 60 Hz tick despite rounding. A cast is answered
	# now, not at the next pose.
	if fired or _pose_clock >= 1.0 - 1e-4:
		_pose_clock = 0.0 if fired or _pose_clock >= 2.0 else maxf(0.0, _pose_clock - 1.0)
		_take_pose()
	else:
		_place_body()
	wizard.set_clock(_time)


func _take_pose() -> void:
	var moving := velocity != Vector2.ZERO
	if cast_timer > 0.0:
		var steps: Array[Transform3D] = []
		if moving:
			_seek("Walk", _stride)
			for bone in wizard.foot_bones:
				steps.append(wizard.skeleton.get_bone_pose(bone))
		_seek("Cast", 1.0 - cast_timer / CAST_TIME)
		# The feet walk on under the cast.
		for i in steps.size():
			wizard.skeleton.set_bone_pose(wizard.foot_bones[i], steps[i])
	elif moving:
		_seek("Walk", _stride)
	else:
		_seek("Idle", fposmod(_time * IDLE_RATE / wizard.anim_player.get_animation("Idle").length, 1.0))
	var blink := fmod(_time, BLINK_EVERY) / BLINK_TIME
	wizard.set_blink(sin(PI * blink) if blink < 1.0 else 0.0)
	wizard.skeleton.force_update_all_bone_transforms()
	_place_body()


## Lays down a clip, `share` of the way through it.
func _seek(clip: String, share: float) -> void:
	var clips := wizard.anim_player
	clips.assigned_animation = clip
	clips.seek(clampf(share, 0.0, 1.0) * clips.get_animation(clip).length, true, true)


func _place_body() -> void:
	var tilt := Basis(Quaternion(Vector3.UP, Vector3.UP.lerp(ground_normal, LEAN).normalized()))
	wizard.transform = Transform3D(tilt * Basis(Vector3.UP, _yaw), ground_pos)
	wizard.sync_markers()
	contact_shadow.transform = Transform3D(Basis(Quaternion(Vector3.UP, ground_normal)), ground_pos + ground_normal * 0.02)
	crystal_light.position = crystal_world_position()


func _flat_on_ground(at: Vector3, lift: float) -> Transform3D:
	var normal := _normal_at(at.x, at.z)
	return Transform3D(Basis(Quaternion(Vector3.UP, normal)), Vector3(at.x, _height_fn.call(at.x, at.z), at.z) + normal * lift)
