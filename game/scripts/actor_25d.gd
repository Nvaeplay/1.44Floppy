extends Node2D
## Base for everything that moves. Two positions, never confused:
##
##   ground_pos  where it stands, at z = 0. Collision, the shadow, and Y-sorting
##               all use this. It is also the node's position.
##   z_height    how far the picture is lifted off that point. Nothing but the
##               picture ever reads it.

const RIM_SHADER := preload("res://shaders/entity_rim_normal.gdshader")

var room: Node2D                ## room_builder.gd, for collision and cover
var ground_pos := Vector2.ZERO : set = set_ground_pos
var z_height := 0.0 : set = set_z_height

var body: Sprite2D
var glow: Sprite2D              ## emissive pixels, drawn unshaded
var flash: Sprite2D             ## flat silhouette, for tells and hits
var shadow: Sprite2D
var rim: ShaderMaterial

var _hint: Node2D
var _hint_line: Texture2D
var _hint_color := Color(0.42, 0.96, 1.0, 0.55)
var _foot := Vector2.ZERO


func set_ground_pos(value: Vector2) -> void:
	ground_pos = value
	position = value.round()


func set_z_height(value: float) -> void:
	z_height = value
	_place_art()


static func unshaded(additive := false) -> CanvasItemMaterial:
	var m := CanvasItemMaterial.new()
	m.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	if additive:
		m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	return m


## `foot` is the pixel in the art that touches the ground.
func build_body(art: Dictionary, foot: Vector2, shadow_texture: Texture2D, rim_color: Color) -> void:
	_foot = foot
	shadow = Sprite2D.new()
	shadow.name = "Shadow"
	shadow.texture = shadow_texture
	shadow.material = unshaded()
	shadow.z_index = -5
	add_child(shadow)

	rim = ShaderMaterial.new()
	rim.shader = RIM_SHADER
	rim.set_shader_parameter("rim_color", Vector3(rim_color.r, rim_color.g, rim_color.b))

	body = _layer("Body", rim)
	glow = _layer("Glow", unshaded())
	flash = _layer("Flash", unshaded())
	flash.modulate.a = 0.0

	_hint = Node2D.new()
	_hint.name = "OccludedHint"
	_hint.material = unshaded()
	_hint.z_index = 50
	_hint.draw.connect(_draw_hint)
	add_child(_hint)
	show_art(art, false)


func _layer(layer_name: String, layer_material: Material) -> Sprite2D:
	var s := Sprite2D.new()
	s.name = layer_name
	s.centered = false
	s.material = layer_material
	add_child(s)
	return s


func show_art(art: Dictionary, flipped: bool) -> void:
	body.texture = art.tex
	glow.texture = art.glow
	flash.texture = art.mask
	_hint_line = art.line
	for s: Sprite2D in [body, glow, flash]:
		s.flip_h = flipped
	_place_art()


func _place_art() -> void:
	if body == null:
		return
	var foot_x := _foot.x
	if body.flip_h:
		foot_x = body.texture.get_width() - 1 - _foot.x
	var at := Vector2(-foot_x, -_foot.y - roundf(z_height))
	body.position = at
	glow.position = at
	flash.position = at


## Paint the whole figure one colour. alpha 0 turns it off.
func set_flash(color: Color, alpha: float) -> void:
	flash.modulate = Color(color, alpha)


func refresh_hint() -> void:
	if _hint:
		_hint.queue_redraw()


## Where a tall wall in front hides the figure, trace its outline on top.
func _draw_hint() -> void:
	if room == null or _hint_line == null:
		return
	var art_rect := Rect2(position + body.position, _hint_line.get_size())
	for part: Rect2 in room.cover_rects(art_rect, position.y):
		var src := Rect2(part.position - art_rect.position, part.size)
		if body.flip_h:
			# Mirror the source window, then draw it flipped back.
			src.position.x = art_rect.size.x - src.end.x
			_hint.draw_set_transform(Vector2(part.end.x - position.x, 0), 0.0, Vector2(-1, 1))
			_hint.draw_texture_rect_region(_hint_line,
				Rect2(0, part.position.y - position.y, part.size.x, part.size.y), src, _hint_color)
			_hint.draw_set_transform(Vector2.ZERO)
		else:
			_hint.draw_texture_rect_region(_hint_line,
				Rect2(part.position - position, part.size), src, _hint_color)


func add_light(color: Color, energy: float, radius: float, height: float, lift: float,
		shadows: bool) -> PointLight2D:
	var l: PointLight2D = room.make_light(color, energy, radius, height, shadows)
	l.position = Vector2(0, -lift)
	add_child(l)
	return l


# ---------------------------------------------------------------- movement

## Move on each axis in turn. When an axis is blocked by only a corner's width,
## nudge sideways instead of stopping dead: doorways should not need precision.
func slide_move(d: Vector2) -> void:
	if d.x != 0.0:
		_move_axis(Vector2(d.x, 0), Vector2(0, 1))
	if d.y != 0.0:
		_move_axis(Vector2(0, d.y), Vector2(1, 0))


func _move_axis(step: Vector2, side: Vector2) -> void:
	if not room.blocked(ground_pos + step):
		ground_pos += step
		return
	# Close the last fraction of a step, so walls feel flush.
	var unit := step.normalized() * 0.5
	var close := ground_pos + unit
	if not room.blocked(close):
		while not room.blocked(close + unit):
			close += unit
		ground_pos = close
		return
	for n in range(1, 9):
		for s: float in [-1.0, 1.0]:
			if not room.blocked(ground_pos + step + side * s * n):
				var nudge := side * s * minf(2.0, n)
				if not room.blocked(ground_pos + nudge):
					ground_pos += nudge
				return
