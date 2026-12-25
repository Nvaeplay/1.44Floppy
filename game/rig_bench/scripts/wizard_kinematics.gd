extends RefCounted
## Everything that moves, computed once per fixed tick and read by either rig.
##
## Head bob: each step has a hold, where the head stays put in the world while the
## body walks on beneath it, then a thrust that snaps it forward. In step phase u:
##     head advance h(u) = 0                          u < HOLD
##                       = s - sin(TAU s) / TAU       s = (u - HOLD) / (1 - HOLD)
##     offset from body  = intensity * step_length * (h(u) - u + HOLD / 2)
## The offset averages zero over a step and its velocity is continuous.

const Spring := preload("res://rig_bench/scripts/spring_dynamics.gd")
const Design := preload("res://rig_bench/scripts/wizard_design.gd")

const WALK_SPEED := 2.4
const CADENCE := 2.4                ## steps per second at WALK_SPEED
const HOLD := 0.58
const ACCEL := 20.0
const BOB_NAMES: Array[String] = ["Subtle", "Standard", "Exaggerated"]
## Share of body motion the head cancels in the hold. Above 1 it drifts back.
const BOB_INTENSITY: Array[float] = [0.45, 0.92, 1.12]
const BOB_RISE: Array[float] = [0.018, 0.030, 0.050]

## Share of a two-step cycle each foot is planted. Under a half, so there is a
## tiny hop between footfalls and the boots stay near the hem.
const STANCE := 0.42
const FOOT_LIFT := 0.075
const FOOT_SIDE := 0.085
const SETTLE_TIME := 0.13

const HAT_GAIN := 0.045             ## radians of lean per m/s of head speed
const CLOAK_GAIN := 0.060
const STAFF_GAIN := 0.045
const MAX_LEAN := 0.75
const TORSO_FOLLOW := 0.45          ## how far the shoulders go with the head

const BREATH_HZ := 0.30
const BREATH_RISE := 0.014
const BLINK_EVERY := 3.1
const BLINK_TIME := 0.17

var height_at: Callable = func(_x: float, _z: float) -> float: return 0.0
var bob_preset := 1

var ground_pos := Vector3.ZERO
var velocity := Vector2.ZERO        ## world XZ
var yaw := 0.0
var facing := Vector3.BACK          ## BACK is +Z: yaw 0 faces the camera side
var slope := Vector2.ZERO           ## dh/dx, dh/dz
var ground_normal := Vector3.UP

# Telemetry.
var body_pos := Vector3.ZERO
var world_head_pos := Vector3.ZERO
var head_velocity := Vector2.ZERO
var head_local_offset := 0.0
var bob_y := 0.0
var hat_tip_lean := Vector2.ZERO    ## world XZ, radians the tip leans that way
var hat_tip_angle := 0.0            ## the same along facing; positive trails back
var cloak_sway := Vector2.ZERO
var staff_lag := Vector2.ZERO
var foot_phase := 0.0               ## 0..1 through the current step
var breath_offset := 0.0
var blink_amount := 0.0
var is_walking := false
var step_count := 0
var step_length := WALK_SPEED / CADENCE
var walk_weight := 0.0

var foot_pos: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]     ## world, sole
var foot_lift: Array[float] = [0.0, 0.0]
var foot_planted: Array[bool] = [true, true]

var _hat := Spring.new(3.2, 0.42, 0.5)
var _cloak := Spring.new(2.4, 0.58, 0.0)
var _staff := Spring.new(2.8, 0.52, 0.2)
var _time := 0.0
var _settle: Array[float] = [-1.0, -1.0]
var _settle_from: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
var _settle_lift: Array[float] = [0.0, 0.0]


func teleport(x: float, z: float, new_yaw := 0.0) -> void:
	velocity = Vector2.ZERO
	yaw = new_yaw
	is_walking = false
	walk_weight = 0.0
	foot_phase = 0.0
	step_count = 0
	head_local_offset = 0.0
	bob_y = 0.0
	head_velocity = Vector2.ZERO
	for s: Spring in [_hat, _cloak, _staff]:
		s.reset()
	_place(x, z)
	for i in 2:
		foot_pos[i] = _grounded(_neutral(i), 0.0)
		foot_lift[i] = 0.0
		foot_planted[i] = true
		_settle[i] = -1.0
	_publish()


## One fixed tick. Motion stops dead when `wanted` is zero; only the springs carry
## on. `face_yaw` overrides facing, for the turntable.
func step(dt: float, wanted: Vector2, face_yaw := NAN) -> void:
	_time += dt
	is_walking = wanted.length() > 0.05
	velocity = velocity.move_toward(wanted, ACCEL * dt) if is_walking else Vector2.ZERO
	_place(ground_pos.x + velocity.x * dt, ground_pos.z + velocity.y * dt)

	if not is_nan(face_yaw):
		yaw = face_yaw
	elif is_walking:
		yaw = lerp_angle(yaw, atan2(wanted.x, wanted.y), 1.0 - exp(-14.0 * dt))

	var speed := velocity.length()
	var cadence := 0.0
	if is_walking:
		cadence = CADENCE * sqrt(speed / WALK_SPEED)
		step_length = speed / cadence
		foot_phase += cadence * dt
		if foot_phase >= 1.0:
			foot_phase -= 1.0
			step_count += 1
	walk_weight = lerpf(walk_weight, 1.0 if is_walking else 0.0, 1.0 - exp(-12.0 * dt))

	_step_feet(dt, cadence)
	head_local_offset = walk_weight * BOB_INTENSITY[bob_preset] * step_length \
		* (head_advance(foot_phase) - foot_phase + HOLD * 0.5)
	bob_y = walk_weight * BOB_RISE[bob_preset] * (0.5 - 0.5 * cos(TAU * foot_phase))
	breath_offset = BREATH_RISE * (0.5 - 0.5 * cos(TAU * BREATH_HZ * _time)) * (1.0 - 0.7 * walk_weight)
	var blink := fmod(_time, BLINK_EVERY) / BLINK_TIME
	blink_amount = sin(PI * blink) if blink < 1.0 else 0.0

	var before := Vector2(world_head_pos.x, world_head_pos.z)
	_publish()
	head_velocity = (Vector2(world_head_pos.x, world_head_pos.z) - before) / dt

	# Loose parts trail behind whatever carries them.
	hat_tip_lean = _hat.step(dt, -head_velocity * HAT_GAIN).limit_length(MAX_LEAN)
	cloak_sway = _cloak.step(dt, -velocity * CLOAK_GAIN).limit_length(MAX_LEAN)
	staff_lag = _staff.step(dt, -velocity * STAFF_GAIN).limit_length(MAX_LEAN)
	hat_tip_angle = -hat_tip_lean.dot(Vector2(facing.x, facing.z))


## Head travel through one step, 0 to 1: nothing in the hold, everything after.
static func head_advance(u: float) -> float:
	if u < HOLD:
		return 0.0
	var s := (u - HOLD) / (1.0 - HOLD)
	return s - sin(TAU * s) / TAU


func is_holding() -> bool:
	return foot_phase < HOLD


## Shoulder displacement: the torso leans after the head.
func cloak_top_offset() -> Vector3:
	return facing * (head_local_offset * TORSO_FOLLOW) + Vector3.UP * (bob_y + breath_offset)


func cloak_hem_offset() -> Vector3:
	return Vector3(cloak_sway.x, 0.0, cloak_sway.y) * (Design.SHOULDER_Y - Design.HEM_Y)


## Cloak pose in world axes, relative to ground_pos. A shear, not a rotation: the
## hem swings and follows the slope without dipping into the floor.
func cloak_transform() -> Transform3D:
	var hem := cloak_hem_offset()
	var k := (cloak_top_offset() - hem) / (Design.SHOULDER_Y - Design.HEM_Y)
	return Transform3D(Basis(Vector3(1.0, slope.x, 0.0), Vector3(k.x, 1.0 + k.y, k.z),
		Vector3(0.0, slope.y, 1.0)), hem - k * Design.HEM_Y)


## Carried staffs clear the floor while walking and rest on it when idle.
func staff_raise() -> float:
	return 0.03 * walk_weight


func _place(x: float, z: float) -> void:
	const E := 0.08
	ground_pos = Vector3(x, height_at.call(x, z), z)
	slope = Vector2(height_at.call(x + E, z) - height_at.call(x - E, z),
		height_at.call(x, z + E) - height_at.call(x, z - E)) / (2.0 * E)
	# A ledge is not a slope.
	if absf(slope.x) > 0.6: slope.x = 0.0
	if absf(slope.y) > 0.6: slope.y = 0.0
	ground_normal = Vector3(-slope.x, 1.0, -slope.y).normalized()


func _publish() -> void:
	facing = Vector3(sin(yaw), 0.0, cos(yaw))
	body_pos = ground_pos + Vector3.UP * (bob_y + breath_offset)
	world_head_pos = body_pos + Vector3.UP * Design.HEAD_Y + facing * head_local_offset


func _neutral(i: int) -> Vector2:
	var side := FOOT_SIDE if i == 0 else -FOOT_SIDE
	return Vector2(ground_pos.x + cos(yaw) * side, ground_pos.z - sin(yaw) * side)


func _grounded(p: Vector2, lift: float) -> Vector3:
	return Vector3(p.x, height_at.call(p.x, p.y) + lift, p.y)


## Planted feet are locked to the world. A foot only travels while it is lifted.
func _step_feet(dt: float, cadence: float) -> void:
	for i in 2:
		var here := Vector2(foot_pos[i].x, foot_pos[i].z)
		if is_walking:
			_settle[i] = -1.0
			var c := fposmod((step_count + foot_phase + i) * 0.5, 1.0)
			var landing := _neutral(i) + velocity.normalized() * step_length * STANCE
			if c < STANCE:
				if not foot_planted[i]:
					here = landing
				foot_planted[i] = true
				foot_lift[i] = 0.0
			else:
				var advance := cadence * dt * 0.5
				here = here.lerp(landing, clampf(advance / (1.0 - c + advance), 0.0, 1.0))
				foot_planted[i] = false
				foot_lift[i] = FOOT_LIFT * walk_weight * sin(PI * (c - STANCE) / (1.0 - STANCE))
		else:
			var home := _neutral(i)
			if _settle[i] < 0.0:
				var airborne := not foot_planted[i]
				if airborne or (here.distance_to(home) > 0.03 and _settle[1 - i] < 0.0 and foot_planted[1 - i]):
					_settle[i] = 0.0
					_settle_from[i] = foot_pos[i]
					_settle_lift[i] = foot_lift[i]
			if _settle[i] >= 0.0:
				_settle[i] += dt / SETTLE_TIME
				var k := minf(_settle[i], 1.0)
				here = Vector2(_settle_from[i].x, _settle_from[i].z).lerp(home, smoothstep(0.0, 1.0, k))
				foot_lift[i] = maxf(_settle_lift[i] * (1.0 - k), FOOT_LIFT * 0.4 * sin(PI * k))
				foot_planted[i] = false
				if k >= 1.0:
					_settle[i] = -1.0
					foot_lift[i] = 0.0
					foot_planted[i] = true
		foot_pos[i] = _grounded(here, foot_lift[i])
