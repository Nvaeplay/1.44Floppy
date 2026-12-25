extends "res://scripts/actor_25d.gd"
## Spark. One verb for now: the Bolt.

const Palette := preload("res://scripts/palette.gd")

const SPEED := 2.5
const DIAGONAL := 0.7
const CD_BOLT := 20
const FOCUS_REACH := 18.0
const FOCUS_LIFT := 10.0

var facing := Vector2i(1, 0)
var cd_bolt := 0
var walk_frame := 0
var frames: Array = []          ## [view][stride] art dictionaries
var focus: Sprite2D
var light: PointLight2D


func setup(room_ref: Node2D, art: Dictionary) -> void:
	room = room_ref
	frames = art.wizard
	build_body(frames[0][0], Vector2(11, 29), art.shadow_small, Palette.MAGENTA)
	focus = Sprite2D.new()
	focus.name = "Focus"
	focus.texture = art.orb
	focus.material = unshaded()
	add_child(focus)
	light = add_light(Palette.CYAN_2, 0.75, 58, 30, 16, true)
	light.name = "StaffLight"


func respawn(at: Vector2) -> void:
	ground_pos = at
	facing = Vector2i(1, 0)
	cd_bolt = 0
	walk_frame = 0
	z_height = 0.0
	_pose()


## Returns true on the tick a Bolt should leave the focus.
func step(move: Vector2i, fire: bool, hurt: int) -> bool:
	var d := Vector2(move) * SPEED
	if move.x != 0 and move.y != 0:
		d *= DIAGONAL
	if move != Vector2i.ZERO:
		# Horizontal wins on a diagonal: the focus only ever points four ways.
		facing = Vector2i(move.x, 0) if move.x != 0 else Vector2i(0, move.y)
		slide_move(d)
		walk_frame += 1
	else:
		walk_frame = 0

	# Two-pixel hop on alternate strides.
	z_height = 2.0 if walk_frame > 0 and (walk_frame / 6) & 1 else 0.0

	var fired := fire and cd_bolt == 0
	if fired:
		cd_bolt = CD_BOLT
	_pose()
	set_flash(Palette.MAGENTA, 0.75 if hurt > 0 and (hurt / 2) & 1 else 0.0)
	return fired


func _pose() -> void:
	var view := 1 if facing.x != 0 else (0 if facing.y > 0 else 2)
	show_art(frames[view][(walk_frame / 6) & 1], facing.x < 0)
	focus.position = Vector2(facing) * FOCUS_REACH * Vector2(1.0, 0.85) - Vector2(0, FOCUS_LIFT)
	# Dim while recharging, so the cooldown reads without looking at the HUD.
	var charge := 1.0 - float(cd_bolt) / CD_BOLT
	focus.modulate = Color(1, 1, 1, 0.25 + 0.75 * charge * charge)
	focus.scale = Vector2.ONE * (0.56 if cd_bolt > 0 else 1.0)
	light.energy = 0.55 + 0.3 * charge
	refresh_hint()
