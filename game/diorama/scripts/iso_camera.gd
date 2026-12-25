extends Node3D
## Pixel-locked isometric camera. It glides after a target, but only ever rests on
## whole texels of the 480x270 view, so panning never makes pixels crawl.
## Call follow_target() once per frame; it also advances the turn and zoom.
## Leave this node at the origin: the camera is placed in world space.

const OUTLINE := preload("res://diorama/shaders/pixel_outline_reveal.gdshader")

const VIEW_HEIGHT := 270.0
const PITCH := -30.0
## At 0 the overlook sits bottom left, the bridge climbs across and the castle is top right.
const YAWS: Array[float] = [0.0, 90.0, 180.0, 270.0]
const ZOOM_SIZES: Array[float] = [6.5, 11.5, 18.5]
const ZOOM_NAMES: Array[String] = ["Close Wizard", "Gameplay", "Full Island Overview"]

## Far enough back that the whole island sits between the clip planes.
const DISTANCE := 40.0
## Aim at the wizard's chest rather than their boots.
const AIM_HEIGHT := 0.6
const FOLLOW_RATE := 9.0
const TURN_TIME := 0.28
const ZOOM_TIME := 0.22
## The overview leans toward the island's middle, or its far rim leaves the frame.
## North-east of the middle, since the castle there stands tall and cut-off cliff feet are
## no loss.
const OVERVIEW_CENTER := Vector3(2.0, 0.4, -3.2)
const OVERVIEW_PULL := 0.9

var camera: Camera3D
var outline_quad: MeshInstance3D
var outline_material: ShaderMaterial
var yaw_index := 0
var zoom_index := 1

var _focus := Vector3.ZERO
var _has_focus := false
var _yaw := YAWS[0]
var _yaw_from := YAWS[0]
var _yaw_to := YAWS[0]
var _turn := 1.0
var _size_from := ZOOM_SIZES[1]
var _zoom := 1.0


func _init() -> void:
	name = "IsoCamera"
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.size = ZOOM_SIZES[zoom_index]
	camera.near = 0.5
	camera.far = 80.0
	camera.current = true
	add_child(camera)

	outline_material = ShaderMaterial.new()
	outline_material.shader = OUTLINE
	# Last of the see-through passes, so ink lands on top of sparkles.
	outline_material.render_priority = Material.RENDER_PRIORITY_MAX
	var quad := QuadMesh.new()
	quad.size = Vector2(2.0, 2.0)
	outline_quad = MeshInstance3D.new()
	outline_quad.name = "OutlineQuad"
	outline_quad.mesh = quad
	outline_quad.material_override = outline_material
	outline_quad.extra_cull_margin = 16384.0
	outline_quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	outline_quad.position = Vector3(0.0, 0.0, -1.0)
	camera.add_child(outline_quad)
	_place()


## Advances the glide, turn and zoom by dt. The first call lands on the target.
func follow_target(target_pos: Vector3, dt: float) -> void:
	_turn = minf(_turn + dt / TURN_TIME, 1.0)
	_yaw = lerpf(_yaw_from, _yaw_to, _ease_out(_turn))
	_zoom = minf(_zoom + dt / ZOOM_TIME, 1.0)
	camera.size = lerpf(_size_from, ZOOM_SIZES[zoom_index], _ease_out(_zoom))

	var aim := _aim_for(target_pos)
	if _has_focus:
		_focus = _focus.lerp(aim, 1.0 - exp(-FOLLOW_RATE * dt))
	else:
		_focus = aim
		_has_focus = true
	_place()


## Cuts to the target without a glide, for respawns.
func jump_to(target_pos: Vector3) -> void:
	_focus = _aim_for(target_pos)
	_has_focus = true
	_place()


## Back to the opening heading and zoom, without a turn. Follow with jump_to().
func reset_view() -> void:
	yaw_index = 0
	_yaw = YAWS[0]
	_yaw_from = _yaw
	_yaw_to = _yaw
	_turn = 1.0
	zoom_index = 1
	_size_from = ZOOM_SIZES[1]
	_zoom = 1.0
	camera.size = ZOOM_SIZES[1]


## True once the last turn and zoom have finished.
func is_settled() -> bool:
	return _turn >= 1.0 and _zoom >= 1.0


## Turns a quarter circle: +1 to the next heading, -1 to the previous one.
func rotate_step(dir: int) -> void:
	var turn := signi(dir)
	if turn == 0:
		return
	yaw_index = posmod(yaw_index + turn, YAWS.size())
	# Unwrapped, so 270 to 0 carries on round instead of spinning back.
	_yaw_from = _yaw
	_yaw_to += 90.0 * turn
	_turn = 0.0


func set_zoom_preset(idx: int) -> void:
	zoom_index = clampi(idx, 0, ZOOM_SIZES.size() - 1)
	_size_from = camera.size
	_zoom = 0.0


func get_preset_name() -> String:
	return ZOOM_NAMES[zoom_index]


## World metres covered by one pixel of the 480x270 view.
func get_texel_size() -> float:
	return camera.size / VIEW_HEIGHT


## Screen-relative input to a world (x, z) direction. Input follows
## Input.get_vector(left, right, up, down): +x is screen right, +y is screen down.
## Uses the heading being turned to, so controls don't swing during a turn.
func world_move_from_input(input_2d: Vector2) -> Vector2:
	var yaw := deg_to_rad(YAWS[yaw_index])
	var right := Vector2(cos(yaw), -sin(yaw))
	var down := Vector2(sin(yaw), cos(yaw))
	return (right * input_2d.x + down * input_2d.y).limit_length(1.0)


func set_reveal(amount: float) -> void:
	outline_material.set_shader_parameter("reveal", clampf(amount, 0.0, 1.0))


func _aim_for(target_pos: Vector3) -> Vector3:
	var aim := target_pos + Vector3.UP * AIM_HEIGHT
	if zoom_index == ZOOM_SIZES.size() - 1:
		aim = aim.lerp(OVERVIEW_CENTER, OVERVIEW_PULL)
	return aim


## Rounds the focus to whole texels along the camera's right and up axes. Depth is
## left alone: an orthographic view doesn't change when it slides along that axis.
func _place() -> void:
	var view := Basis.from_euler(Vector3(deg_to_rad(PITCH), deg_to_rad(_yaw), 0.0))
	var texel := get_texel_size()
	var local := _focus * view
	local.x = roundf(local.x / texel) * texel
	local.y = roundf(local.y / texel) * texel
	local.z += DISTANCE
	camera.transform = Transform3D(view, view * local)


static func _ease_out(t: float) -> float:
	return 1.0 - pow(1.0 - t, 3.0)
