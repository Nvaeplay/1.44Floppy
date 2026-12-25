extends Node2D
## The Ward: a door made of attention. Sealed, it drinks anything you throw at
## it. While it flares it is listening, and an interrupt gets through.
##
## y_sort_enabled is on, so its slabs and pylons sort individually against the
## actors walking between them.

const Palette := preload("res://scripts/palette.gd")
const SpriteStack := preload("res://scripts/sprite_stack.gd")

const PERIOD := 150
const FLARE := 26
const WIDTH := 12
const FADE_TICKS := 40

var ward_open := false
var ward_hits := 0
var cells: Array[Vector2i] = []
var slabs: Array[Sprite2D] = []
var pylons: Array[Node2D] = []
var light: PointLight2D

var _art: Dictionary
var _drink := 0                 ## ticks left of the absorbed-bolt pulse
var _fade := 0                  ## ticks left of the opening dissolve
var _frame := 0


func setup(room: Node2D, art: Dictionary, ward_cells: Array[Vector2i], tile: int) -> void:
	_art = art
	cells = ward_cells
	y_sort_enabled = true
	var unlit := CanvasItemMaterial.new()
	unlit.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	var centre := Vector2.ZERO
	for c in cells:
		var s := Sprite2D.new()
		s.name = "Slab%d" % slabs.size()
		s.material = unlit
		s.centered = false
		s.offset = Vector2(-WIDTH / 2, -40)
		s.position = Vector2(c.x * tile + tile / 2, (c.y + 1) * tile)
		add_child(s)
		slabs.append(s)
		centre += (Vector2(c) + Vector2(0.5, 0.5)) * tile
	centre /= cells.size()

	# Pylons stand on the near side, where you can read them before the door.
	var top := cells[0].y * tile
	var bottom := (cells[-1].y + 1) * tile
	for y in [top - 6, bottom + 9]:
		var p := SpriteStack.new()
		p.name = "Pylon%d" % pylons.size()
		p.position = Vector2(cells[0].x * tile - 7, y)
		p.setup(art.pylon, 0.03 if pylons.is_empty() else -0.03)
		add_child(p)
		pylons.append(p)

	light = room.make_light(Palette.AMBER_1, 0.8, 96, 30, false)
	light.name = "FlareLight"
	light.position = centre + Vector2(-8, -10)
	add_child(light)
	reset()


func reset() -> void:
	ward_open = false
	ward_hits = 0
	_drink = 0
	_fade = 0
	tick(0)


func flaring(frame: int) -> bool:
	return not ward_open and frame % PERIOD >= PERIOD - FLARE


## A Bolt reached the door. Returns [message, honest word].
func probe(frame: int, seen_tell: bool) -> Array:
	if flaring(frame):
		ward_open = true
		_fade = FADE_TICKS
		return ["THE WARD YIELDS", "ACCESS GRANTED"]
	ward_hits += 1
	_drink = 12
	if ward_hits == 1:
		return ["THE WARD DRINKS YOUR BOLT", ""]
	if ward_hits == 3:
		return ["FORCE IS NOT THE ANSWER", ""]
	if ward_hits >= 5 and seen_tell:
		return ["IT FLARES LIKE THE BEAST DOES", ""]
	return ["ABSORBED.", ""]


func tick(frame: int) -> void:
	_frame = frame
	_drink = maxi(_drink - 1, 0)
	_fade = maxi(_fade - 1, 0)
	var hot := flaring(frame)
	var weave := (frame / (3 if hot else 8)) % 4
	for s in slabs:
		s.visible = not ward_open or _fade > 0
		s.texture = _art.ward_flare[weave] if hot or _fade > 0 else _art.ward_sealed[weave]
		s.modulate.a = float(_fade) / FADE_TICKS if ward_open else 1.0

	if ward_open:
		light.color = Palette.CYAN_1
		light.energy = 0.5 + 2.4 * _fade / FADE_TICKS
	elif hot:
		# Swell and fall, rather than switch: a tell has to be readable.
		var k := sin((frame % PERIOD - (PERIOD - FLARE)) * PI / FLARE)
		light.color = Palette.CYAN_2
		light.energy = 1.2 + 1.4 * k
	else:
		light.color = Palette.AMBER_1
		light.energy = 0.7 + 0.1 * sin(frame * 0.11) + 0.1 * _drink

	for p in pylons:
		p.spin = signf(p.spin) * (0.16 if hot else (0.012 if ward_open else 0.03))
		p.glow = 1.0 if hot or not ward_open else 0.35
		p.tick()
