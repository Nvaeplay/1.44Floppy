extends "res://scripts/actor_25d.gd"
## The Beast. It teaches the room: it flares before it moves, and so does the
## Ward. Timings are the original's; distances are doubled for 16 px tiles.

const Palette := preload("res://scripts/palette.gd")

enum { PATROL, TELL, CHARGE, RECOVER }

const PATROL_SPEED := 1.1
const CHARGE_SPEED := 5.2
const SIGHT := 140.0
const TELL_TICKS := 30
const CHARGE_TICKS := 42
const RECOVER_TICKS := 40
const STUN_TICKS := 110
const REACH := 22.0             ## contact, per axis
const BOLT_REACH := 16.0

var state := PATROL
var timer := 0
var stun := 0
var vx := PATROL_SPEED
var aim := Vector2.ZERO
var spawn := Vector2.ZERO
var facing_right := false
var frames: Array = []
var light: PointLight2D
var _age := 0


func setup(room_ref: Node2D, art: Dictionary) -> void:
	room = room_ref
	frames = art.beast
	build_body(frames[0], Vector2(17, 27), art.shadow_large, Palette.MAGENTA)
	_hint_color = Color(Palette.AMBER_2, 0.5)
	light = add_light(Palette.AMBER_1, 0.35, 52, 28, 12, false)
	light.name = "EyeLight"


func respawn(at: Vector2) -> void:
	spawn = at
	reset()


func reset() -> void:
	ground_pos = spawn
	state = PATROL
	timer = 0
	stun = 0
	vx = PATROL_SPEED
	z_height = 0.0
	_pose()


func interrupt() -> void:
	stun = STUN_TICKS
	state = PATROL


## Returns true on the tick it first notices the player.
func step(target: Vector2) -> bool:
	_age += 1
	var noticed := false
	if stun > 0:
		stun -= 1
		z_height = 0.0
		_pose()
		return false
	match state:
		PATROL:
			if room.blocked(ground_pos + Vector2(vx, 0)):
				vx = -vx
			else:
				ground_pos += Vector2(vx, 0)
			facing_right = vx > 0.0
			var to := target - ground_pos
			if to.length() < SIGHT:
				state = TELL
				timer = TELL_TICKS
				aim = to.normalized()
				noticed = true
		TELL:
			facing_right = aim.x > 0.0
			timer -= 1
			if timer <= 0:
				state = CHARGE
				timer = CHARGE_TICKS
		CHARGE:
			slide_move(aim * CHARGE_SPEED)
			timer -= 1
			if timer <= 0:
				state = RECOVER
				timer = RECOVER_TICKS
		RECOVER:
			timer -= 1
			if timer <= 0:
				state = PATROL
	_lift()
	_pose()
	return noticed


## The lunge leaves the ground: a run of short arcs. Its shadow does not.
func _lift() -> void:
	match state:
		CHARGE:
			z_height = absf(sin((CHARGE_TICKS - timer) * PI / 14.0)) * 7.0
		PATROL:
			z_height = 1.0 if (_age / 10) & 1 else 0.0
		_:
			z_height = 0.0


func flaring() -> bool:
	return stun == 0 and state == TELL


func _pose() -> void:
	var stride := 0
	if stun == 0:
		stride = (_age / (3 if state == CHARGE else 10)) & 1
	show_art(frames[stride], facing_right)
	if stun > 0:
		# Locked up. The last second blinks: it is about to wake.
		var hold := stun > 30 or (stun / 4) & 1
		set_flash(Palette.CYAN_1, 0.45 if hold else 0.12)
		_glow(Palette.CYAN_1, 0.7, Palette.CYAN_2)
	elif state == TELL:
		var k := 1.0 - float(timer) / TELL_TICKS
		set_flash(Palette.AMBER_2, 0.75 if (timer / 3) & 1 else 0.15)
		_glow(Palette.AMBER_2, 0.6 + 1.4 * k, Palette.AMBER_2)
		body.position.x += [-1, 0, 1, 0][timer & 3]
	elif state == CHARGE:
		set_flash(Palette.AMBER_1, 0.18)
		_glow(Palette.AMBER_1, 1.1, Palette.AMBER_1)
	else:
		set_flash(Palette.AMBER_1, 0.0)
		_glow(Palette.AMBER_1, 0.35, Palette.MAGENTA)
	refresh_hint()


func _glow(light_color: Color, energy: float, rim_color: Color) -> void:
	light.color = light_color
	light.energy = energy
	rim.set_shader_parameter("rim_color", Vector3(rim_color.r, rim_color.g, rim_color.b))
