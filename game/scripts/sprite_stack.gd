class_name SpriteStack2D
extends Node2D
## A 3D prop faked with a pile of flat slices, each drawn one pixel higher than
## the last. Rotation is live: every slice turns about its own centre, then the
## whole disc is squashed to match the oblique floor. The origin is the prop's
## contact point with the ground, so it Y-sorts like anything else.
##
## The canvas shader rotates normal maps with the item transform, so a turning
## stack keeps being lit from the correct side.

## How much a circle on the floor flattens under the 3/4 camera.
const SQUASH := 0.75

var strip: Texture2D
var glow_strip: Texture2D
var slice_count := 0
var slice_size := 0
var angle := 0.0 : set = set_angle
var spin := 0.0                 ## radians per tick
var glow := 1.0 : set = set_glow
## Set when the emissive part is on one side only (a visor): the glow layer is
## drawn last, so it has to be hidden by hand when it faces away.
var glow_is_frontal := false

var _glow_layer: Node2D


## `stack` is what art_generator's *_stack() functions return.
func setup(stack: Dictionary, spin_speed := 0.0) -> void:
	strip = stack.tex
	glow_strip = stack.glow
	slice_count = stack.slices
	slice_size = stack.size
	spin = spin_speed
	_glow_layer = Node2D.new()
	_glow_layer.name = "Glow"
	var unlit := CanvasItemMaterial.new()
	unlit.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	_glow_layer.material = unlit
	_glow_layer.draw.connect(_draw_glow)
	add_child(_glow_layer)


func tick() -> void:
	if spin != 0.0:
		angle = wrapf(angle + spin, 0.0, TAU)


func set_angle(value: float) -> void:
	angle = value
	queue_redraw()
	if _glow_layer:
		_glow_layer.queue_redraw()


func set_glow(value: float) -> void:
	glow = value
	if _glow_layer:
		_glow_layer.queue_redraw()


func slice_transform(i: int) -> Transform2D:
	return Transform2D(0.0, Vector2(1.0, SQUASH), 0.0, Vector2(0.0, -i)) \
		* Transform2D(angle, Vector2.ZERO)


func glow_alpha() -> float:
	var seen := clampf(sin(angle) * 1.6 + 0.5, 0.0, 1.0) if glow_is_frontal else 1.0
	return clampf(glow, 0.0, 1.0) * seen


func _draw() -> void:
	_draw_slices(self, strip, 1.0, true)


func _draw_glow() -> void:
	var a := glow_alpha()
	if a > 0.0:
		_draw_slices(_glow_layer, glow_strip, a, false)


func _draw_slices(target: CanvasItem, texture: Texture2D, alpha: float, shaded: bool) -> void:
	var half := slice_size * 0.5
	var dest := Rect2(-half, -half, slice_size, slice_size)
	for i in slice_count:
		target.draw_set_transform_matrix(slice_transform(i))
		# Darker toward the floor: contact shading for free.
		var k := lerpf(0.6, 1.0, minf(i / (slice_count * 0.5), 1.0)) if shaded else 1.0
		target.draw_texture_rect_region(texture, dest,
			Rect2(i * slice_size, 0, slice_size, slice_size), Color(k, k, k, alpha))
	target.draw_set_transform_matrix(Transform2D.IDENTITY)
