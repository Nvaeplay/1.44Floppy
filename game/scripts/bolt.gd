extends "res://scripts/actor_25d.gd"
## The Bolt: an interrupt. It flies at chest height while its shadow runs along
## the floor beneath it, which is what tells you which lane it is in.

const Palette := preload("res://scripts/palette.gd")

const SPEED := 6.8
const FLIGHT_HEIGHT := 10.0
const FADE_TICKS := 7

var velocity := Vector2.ZERO
var fade := 0                   ## counts down after impact
var light: PointLight2D
var orb: Sprite2D
var halo: Sprite2D
var trail: Array[Sprite2D] = []


func setup(room_ref: Node2D, art: Dictionary, from: Vector2, dir: Vector2i) -> void:
	room = room_ref
	ground_pos = from
	velocity = Vector2(dir) * SPEED

	shadow = Sprite2D.new()
	shadow.name = "Shadow"
	shadow.texture = art.shadow_bolt
	shadow.material = unshaded()
	shadow.z_index = -5
	add_child(shadow)

	halo = _sprite(art.radial, true)
	halo.scale = Vector2.ONE * (44.0 / art.radial.get_width())
	halo.modulate = Color(Palette.CYAN_1, 0.55)
	for i in 3:
		var ghost := _sprite(art.orb, false)
		ghost.scale = Vector2.ONE * (0.85 - i * 0.2)
		ghost.modulate = Color(Palette.CYAN_1, 0.6 - i * 0.17)
		trail.append(ghost)
	orb = _sprite(art.orb, false)
	light = add_light(Palette.CYAN_1, 1.7, 84, 26, FLIGHT_HEIGHT, true)
	light.name = "BoltLight"
	z_height = FLIGHT_HEIGHT


func _sprite(texture: Texture2D, additive: bool) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = texture
	s.material = unshaded(additive)
	add_child(s)
	return s


func _place_art() -> void:
	if orb == null:
		return
	var up := Vector2(0, -z_height)
	orb.position = up
	halo.position = up
	light.position = up
	for i in trail.size():
		trail[i].position = up - velocity.normalized() * (i + 1) * 5.0


func live() -> bool:
	return fade == 0


func burst() -> void:
	fade = FADE_TICKS
	shadow.visible = false
	for t in trail:
		t.visible = false


func advance() -> void:
	ground_pos += velocity


## The impact flare. Returns true when nothing is left.
func dissolve() -> bool:
	fade -= 1
	var k := float(fade) / FADE_TICKS
	orb.scale = Vector2.ONE * (2.2 - k)
	orb.modulate.a = k
	halo.modulate.a = 0.8 * k
	light.energy = 2.2 * k
	return fade <= 0
