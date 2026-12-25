extends Node
## The game: one room, one verb, one door.
##
## The world is drawn into a 320x180 SubViewport, dithered and recoloured on its
## way to the window by dither_lut.gdshader, and the HUD is drawn crisply on top.
## All rules run inside step(), once per 60 Hz physics tick, from a plain input
## value - so tests can play the game without a window or a keyboard.

const Palette := preload("res://scripts/palette.gd")
const Art := preload("res://scripts/art_generator.gd")
const RoomBuilder := preload("res://scripts/room_builder.gd")
const Player := preload("res://scripts/player.gd")
const Beast := preload("res://scripts/beast.gd")
const Bolt := preload("res://scripts/bolt.gd")

const VIEW := Vector2i(320, 180)
const MAX_BOLTS := 8
const MSG_TICKS := 200
const HURT_TICKS := 14
const GLIMPSE_TICKS := 72
const REVEAL_RATE := 0.07
## How far past the walls the camera may look, so the parallax planes show.
const CAMERA_MIN := Vector2(-64, -84)
const CAMERA_MAX := Vector2(256, 152)

const ACTIONS := {
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"move_up": [KEY_W, KEY_UP],
	"move_down": [KEY_S, KEY_DOWN],
	"bolt": [KEY_Z, KEY_SPACE],
	"reveal": [KEY_TAB],
	"restart": [KEY_R],
	"pause": [KEY_P],
	"quit": [KEY_ESCAPE],
}

@onready var container: SubViewportContainer = $WorldContainer
@onready var world: SubViewport = $WorldContainer/World
@onready var camera: Camera2D = $WorldContainer/World/Camera
@onready var hud: Control = $HUD/Draw

var room: Node2D
var player: Node2D
var beasts: Array[Node2D] = []
var bolts: Array[Node2D] = []
var art: Dictionary

var frame := 0
var won := false
var paused := false
var hurt := 0
var seen_tell := false
var msg := ""
var msg_alt := ""
var msg_timer := 0

var reveal_on := false          ## the Tab preview
var glimpse := 0                ## ticks left of the flash of truth on a yield
var reveal := 0.0               ## what the LUT is showing, 0..1

var _view := Vector2.ZERO       ## camera top left, before rounding
var _shake := 0
var _fire_queued := false
var _lut: ShaderMaterial
var _font: ImageTexture


func _ready() -> void:
	_bind_keys()
	_font = Art.font_atlas()
	_lut = container.material
	_lut.set_shader_parameter("lut_fantasy", ImageTexture.create_from_image(Palette.build_lut(false)))
	_lut.set_shader_parameter("lut_tech", ImageTexture.create_from_image(Palette.build_lut(true)))
	_lut.set_shader_parameter("virtual_size", Vector2(VIEW))

	art = RoomBuilder.build_art()
	room = RoomBuilder.new()
	room.name = "Room"
	world.add_child(room)
	room.build(art)

	player = Player.new()
	player.name = "Player"
	room.y_sort_root.add_child(player)
	player.setup(room, art)
	var b := Beast.new()
	b.name = "Beast"
	room.y_sort_root.add_child(b)
	b.setup(room, art)
	beasts.append(b)

	hud.draw.connect(_draw_hud)
	restart()


func _bind_keys() -> void:
	for action: String in ACTIONS:
		if InputMap.has_action(action):
			continue
		InputMap.add_action(action)
		for key: Key in ACTIONS[action]:
			var e := InputEventKey.new()
			e.physical_keycode = key
			InputMap.action_add_event(action, e)


func restart() -> void:
	for b in bolts:
		b.queue_free()
	bolts.clear()
	won = false
	paused = false
	hurt = 0
	glimpse = 0
	reveal_on = false
	reveal = 0.0
	_shake = 0
	_fire_queued = false
	frame = 0
	room.ward.reset()
	player.respawn(room.spawn)
	for b in beasts:
		b.respawn(room.beast_spawn)
	_apply_reveal()
	set_msg("THE WARD BARS THE WAY")
	_view = _camera_goal()
	_place_camera()
	hud.queue_redraw()


# --------------------------------------------------------------------- input

func _input(event: InputEvent) -> void:
	if event.is_action_pressed("reveal"):
		toggle_reveal()
	elif event.is_action_pressed("restart"):
		restart()
	elif event.is_action_pressed("pause"):
		paused = not paused and not won
	elif event.is_action_pressed("bolt"):
		_fire_queued = true
	elif event.is_action_pressed("quit"):
		get_tree().quit()


func _physics_process(_delta: float) -> void:
	var move := Vector2i(
		int(Input.is_action_pressed("move_right")) - int(Input.is_action_pressed("move_left")),
		int(Input.is_action_pressed("move_down")) - int(Input.is_action_pressed("move_up")))
	step(move, _fire_queued)
	_fire_queued = false


## One frame. Pause stops the rules but not the reveal fade.
func step(move: Vector2i, fire: bool) -> void:
	if not paused:
		tick(move, fire)
		room.animate(frame)
	var goal := 1.0 if is_revealed() else 0.0
	if reveal != goal:
		reveal = move_toward(reveal, goal, REVEAL_RATE)
		_apply_reveal()
	_place_camera()
	hud.queue_redraw()


# --------------------------------------------------------------------- rules

func tick(move: Vector2i, fire: bool) -> void:
	frame += 1
	msg_timer = maxi(msg_timer - 1, 0)
	hurt = maxi(hurt - 1, 0)
	_shake = maxi(_shake - 1, 0)
	player.cd_bolt = maxi(player.cd_bolt - 1, 0)
	if glimpse > 0:
		glimpse -= 1
		if glimpse == 0:
			_apply_reveal()
	room.ward.tick(frame)
	if won:
		return

	if player.step(move, fire, hurt) and bolts.size() < MAX_BOLTS:
		cast_bolt()
	_tick_bolts()
	for b in beasts:
		if b.step(player.ground_pos) and not seen_tell:
			seen_tell = true
			set_msg("IT FLARES BEFORE IT MOVES")
	for b in beasts:
		var gap: Vector2 = (b.ground_pos - player.ground_pos).abs()
		if b.stun == 0 and gap.x < b.REACH and gap.y < b.REACH:
			hurt_player("THE BEAST IS FASTER")
	if RoomBuilder.cell_at(player.ground_pos) == room.exit_cell:
		won = true
		msg_timer = 0

	_view = _view.lerp(_camera_goal(), 0.14)


func cast_bolt() -> void:
	var b := Bolt.new()
	room.y_sort_root.add_child(b)
	b.setup(room, art, player.ground_pos, player.facing)
	bolts.append(b)


func _tick_bolts() -> void:
	for b in bolts.duplicate():
		if not b.live():
			if b.dissolve():
				bolts.erase(b)
				b.queue_free()
			continue
		b.advance()
		var c: Vector2i = RoomBuilder.cell_at(b.ground_pos)
		if room.is_ward(c.x, c.y) and not room.ward.ward_open:
			b.burst()
			_probe_ward()
			continue
		for e in beasts:
			var gap: Vector2 = (b.ground_pos - e.ground_pos).abs()
			if gap.x < e.BOLT_REACH and gap.y < e.BOLT_REACH:
				e.interrupt()
				set_msg("INTERRUPTED")
				b.burst()
				break
		if b.live() and room.solid(b.ground_pos):
			b.burst()


func _probe_ward() -> void:
	var said: Array = room.ward.probe(frame, seen_tell)
	set_msg(said[0], said[1])
	if room.ward.ward_open:
		glimpse = GLIMPSE_TICKS
		_shake = 12
		_apply_reveal()


func hurt_player(why: String) -> void:
	if hurt > 0:
		return
	hurt = HURT_TICKS
	_shake = 8
	set_msg(why)
	player.respawn(room.spawn)
	for b in beasts:
		b.reset()


## `alt` is the honest word, leaking through for a few frames at a time.
func set_msg(text: String, alt := "") -> void:
	msg = text
	msg_alt = alt
	msg_timer = MSG_TICKS


# -------------------------------------------------------------------- reveal

func is_revealed() -> bool:
	return reveal_on or glimpse > 0


func toggle_reveal() -> void:
	reveal_on = not reveal_on
	_apply_reveal()


func _apply_reveal() -> void:
	room.set_runes(is_revealed())
	room.set_reveal(reveal)
	_lut.set_shader_parameter("reveal", reveal)


# -------------------------------------------------------------------- camera

func _camera_goal() -> Vector2:
	var goal: Vector2 = player.ground_pos - Vector2(0, 14) - Vector2(VIEW) * 0.5
	return goal.clamp(CAMERA_MIN, CAMERA_MAX)


## The camera only ever rests on whole pixels, and the dither is told where, so
## the stipple stays stuck to the stone.
func _place_camera() -> void:
	var at := _view.round()
	if _shake > 0:
		at += Vector2([2, -2, 1, -1][_shake & 3], [1, 0, -1, 0][_shake & 3])
	camera.position = at + Vector2(VIEW) * 0.5
	_lut.set_shader_parameter("camera_offset", at)


# ----------------------------------------------------------------------- hud

func text_width(s: String, size := 1) -> int:
	return s.length() * 6 * size - size


func draw_text(at: Vector2, s: String, color: Color, size := 1) -> void:
	for pass_ in 2:
		var ink := Palette.INK_0 if pass_ == 0 else color
		var from := at + (Vector2(size, size) if pass_ == 0 else Vector2.ZERO)
		for i in s.length():
			var g := Art.GLYPHS.find(s[i])
			if g > 0:
				hud.draw_texture_rect_region(_font,
					Rect2(from + Vector2(i * 6 * size, 0), Vector2(5, 5) * size),
					Rect2(g * 6, 0, 5, 5), ink)


## Three blue bands, a bright hairline, and corners knocked out.
func draw_box(r: Rect2) -> void:
	var band := r.size.y / 3.0
	for i in 3:
		var c: Color = [Palette.COBALT_1, Color("122a55"), Palette.COBALT_0][i]
		if reveal > 0.5:
			c = [Color("0a5c2a"), Color("08401f"), Color("063418")][i]
		hud.draw_rect(Rect2(r.position + Vector2(0, band * i), Vector2(r.size.x, band)), Color(c, 0.92))
	var line := Palette.ASH_1 if reveal <= 0.5 else Color("62ffa0")
	var a := r.position
	var b := r.end
	hud.draw_rect(Rect2(a.x + 1, a.y, r.size.x - 2, 1), line)
	hud.draw_rect(Rect2(a.x + 1, b.y - 1, r.size.x - 2, 1), line)
	hud.draw_rect(Rect2(a.x, a.y + 1, 1, r.size.y - 2), line)
	hud.draw_rect(Rect2(b.x - 1, a.y + 1, 1, r.size.y - 2), line)


func _draw_hud() -> void:
	_draw_verb()
	_draw_reveal_key()
	if msg_timer > 0 and not won:
		var honest := msg_alt != "" and (msg_timer / 4) % 3 == 0
		var said := msg_alt if honest else msg
		var w := maxi(text_width(msg), text_width(msg_alt)) + 16
		var r := Rect2(roundf((VIEW.x - w) * 0.5), VIEW.y - 24, w, 15)
		draw_box(r)
		draw_text(Vector2(roundf((VIEW.x - text_width(said)) * 0.5), r.position.y + 5), said,
			Palette.HACKER_GREEN_1 if honest else Palette.AMBER_3)
	if won:
		_draw_panel("ROOM 0 CLEARED", ["THE DOOR WAS LISTENING.", "R  PLAY AGAIN"])
	elif paused:
		_draw_panel("PAUSED", ["WASD MOVE   Z BOLT", "TAB REVEAL   R RESTART", "P RESUME   ESC QUIT"])


func _draw_verb() -> void:
	var r := Rect2(6, 6, 46, 15)
	draw_box(r)
	var left: float = float(player.cd_bolt) / player.CD_BOLT
	var ready_color := Palette.CYAN_2 if left == 0.0 else Palette.ASH_0
	draw_text(r.position + Vector2(5, 4), "Z", Palette.AMBER_2)
	draw_text(r.position + Vector2(17, 4), "BOLT", ready_color)
	# The bar refills as the interrupt becomes available again.
	hud.draw_rect(Rect2(r.position + Vector2(17, 11), Vector2(23, 1)), Palette.INK_0)
	hud.draw_rect(Rect2(r.position + Vector2(17, 11), Vector2(roundf(23 * (1.0 - left)), 1)), ready_color)


## Top right, so the Reveal can be found without opening Pause.
func _draw_reveal_key() -> void:
	var r := Rect2(VIEW.x - 76, 6, 70, 15)
	draw_box(r)
	draw_text(r.position + Vector2(5, 5), "TAB", Palette.AMBER_2)
	draw_text(r.position + Vector2(29, 5), "REVEAL",
		Palette.HACKER_GREEN_1 if is_revealed() else Palette.ASH_0)


func _draw_panel(title: String, lines: Array) -> void:
	hud.draw_rect(Rect2(Vector2.ZERO, VIEW), Color(Palette.INK_0, 0.55))
	var w := text_width(title, 2)
	for l: String in lines:
		w = maxi(w, text_width(l))
	var size := Vector2(w + 24, 30 + lines.size() * 10)
	var r := Rect2(((Vector2(VIEW) - size) * 0.5).round(), size)
	draw_box(r)
	draw_text(Vector2(roundf((VIEW.x - text_width(title, 2)) * 0.5), r.position.y + 8), title,
		Palette.AMBER_2, 2)
	for i in lines.size():
		draw_text(Vector2(roundf((VIEW.x - text_width(lines[i])) * 0.5), r.position.y + 25 + i * 10),
			lines[i], Palette.ASH_1)
