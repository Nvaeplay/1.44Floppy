extends Node3D
## Isometric camera for the province. It glides after a target, turns in quarter circles
## and has three zooms. Call follow_target() once per tick; it also advances the turn and
## zoom. Leave this node at the origin: the camera is placed in world space.

const PITCH := -34.0
const YAWS: Array[float] = [0.0, 90.0, 180.0, 270.0]
const ZOOM_SIZES: Array[float] = [11.0, 18.0, 32.0]
const ZOOM_NAMES: Array[String] = ["Close", "Explore", "Tactical"]
const DEFAULT_ZOOM := 1

const DISTANCE := 44.0
## Aim at the wizard's chest rather than their boots.
const AIM_HEIGHT := 0.8
const FOLLOW_RATE := 9.0
const TURN_TIME := 0.26
const ZOOM_TIME := 0.22
## How far screen_to_world() feels ahead for the slope, in metres along the view.
const PROBE := 0.25
const REFINEMENTS := 2
## A guess further than this from the ground, in metres, has missed.
const NEAR_ENOUGH := 0.05
## When the guesses miss, walk down the ray from this far above the first one.
const WALK_ABOVE := 30.0
const WALK_STEP := 0.5
const WALK_STEPS := 300
## How far back toward the camera to look for ground that hides the guess, in metres.
const LOOK_BACK := 32

var camera: Camera3D
var yaw_index := 0
var zoom_index := DEFAULT_ZOOM
## Optional contextual Explore size (e.g. 13.8 m in cozy pockets); 0 uses ZOOM_SIZES[1].
var contextual_explore_size := 0.0

var _focus := Vector3.ZERO
var _has_focus := false
var _yaw := YAWS[0]
var _yaw_from := YAWS[0]
var _yaw_to := YAWS[0]
var _turn := 1.0
var _size_from := ZOOM_SIZES[DEFAULT_ZOOM]
var _zoom := 1.0
var _ctx_size := ZOOM_SIZES[DEFAULT_ZOOM]


func _init() -> void:
	name = "ProvinceCamera"
	camera = Camera3D.new()
	camera.name = "Camera"
	camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	camera.keep_aspect = Camera3D.KEEP_HEIGHT
	camera.size = ZOOM_SIZES[zoom_index]
	camera.near = 0.5
	camera.far = 260.0
	camera.current = true
	add_child(camera)
	_place()


## Advances the glide, turn and zoom by dt. The first call lands on the target.
func follow_target(target_pos: Vector3, dt: float) -> void:
	_turn = minf(_turn + dt / TURN_TIME, 1.0)
	_yaw = lerpf(_yaw_from, _yaw_to, _ease_out(_turn))
	_zoom = minf(_zoom + dt / ZOOM_TIME, 1.0)
	var base_target := ZOOM_SIZES[zoom_index]
	if zoom_index == DEFAULT_ZOOM and contextual_explore_size > 0.0:
		_ctx_size = lerpf(_ctx_size, contextual_explore_size, 1.0 - exp(-4.5 * dt)) if _has_focus else contextual_explore_size
		base_target = _ctx_size
	else:
		_ctx_size = ZOOM_SIZES[DEFAULT_ZOOM]
	camera.size = lerpf(_size_from, base_target, _ease_out(_zoom))
	var aim := target_pos + Vector3.UP * AIM_HEIGHT
	_focus = _focus.lerp(aim, 1.0 - exp(-FOLLOW_RATE * dt)) if _has_focus else aim
	_has_focus = true
	_place()


## Cuts to the target without a glide, for warps.
func jump_to(target_pos: Vector3) -> void:
	_focus = target_pos + Vector3.UP * AIM_HEIGHT
	if zoom_index == DEFAULT_ZOOM and contextual_explore_size > 0.0:
		_ctx_size = contextual_explore_size
		camera.size = _ctx_size
	_has_focus = true
	_place()


## Back to the opening heading and zoom, without a turn. Follow with jump_to().
func reset_view() -> void:
	yaw_index = 0
	_yaw = YAWS[0]
	_yaw_from = _yaw
	_yaw_to = _yaw
	_turn = 1.0
	zoom_index = DEFAULT_ZOOM
	_size_from = ZOOM_SIZES[DEFAULT_ZOOM]
	_zoom = 1.0
	camera.size = _size_from
	_place()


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


## Screen-relative input to a world (x, z) direction. Input follows
## Input.get_vector(left, right, up, down): +x is screen right, +y is screen down.
## Uses the heading being turned to, so controls don't swing during a turn.
func world_move_from_input(input_2d: Vector2) -> Vector2:
	var yaw := deg_to_rad(YAWS[yaw_index])
	var right := Vector2(cos(yaw), -sin(yaw))
	var down := Vector2(sin(yaw), cos(yaw))
	return (right * input_2d.x + down * input_2d.y).limit_length(1.0)


## The ground under a spot on the screen. `reference_y` is a first guess at its height, such
## as the wizard's own. `height_fn(x, z) -> float` should know the bridge decks too:
## ProvincePlayer.ground_height does.
func screen_to_world(viewport_pos: Vector2, reference_y: float, height_fn: Callable) -> Vector3:
	var from := camera.project_ray_origin(viewport_pos)
	var ray := camera.project_ray_normal(viewport_pos)
	var hit := from + ray * ((reference_y - from.y) / ray.y)
	for turn in REFINEMENTS:
		# Follow the slope to where it meets the ray. Going to a level plane instead would
		# swing ever wider on hillsides steeper than the view.
		var height: float = height_fn.call(hit.x, hit.z)
		var ahead := hit + ray * PROBE
		var rise: float = (height_fn.call(ahead.x, ahead.z) - height) / PROBE
		var closing := minf(ray.y - rise, ray.y * 0.4)
		hit += ray * ((height - hit.y) / closing)
	if absf(hit.y - height_fn.call(hit.x, hit.z)) > NEAR_ENOUGH or _is_hidden(hit, ray, height_fn):
		hit = _walk_ray(from + ray * ((reference_y + WALK_ABOVE - from.y) / ray.y), ray, hit, height_fn)
	hit.y = height_fn.call(hit.x, hit.z)
	return hit


static func _is_hidden(hit: Vector3, ray: Vector3, height_fn: Callable) -> bool:
	for metres in range(1, LOOK_BACK + 1):
		var at := hit - ray * metres
		if height_fn.call(at.x, at.z) > at.y + NEAR_ENOUGH:
			return true
	return false


## The first ground along the ray, for gorges and cliffs the guesses jump across. Returns
## `otherwise` if there is none.
static func _walk_ray(start: Vector3, ray: Vector3, otherwise: Vector3, height_fn: Callable) -> Vector3:
	for i in WALK_STEPS:
		var below := start + ray * WALK_STEP * (i + 1)
		if below.y > height_fn.call(below.x, below.z):
			continue
		var above := below - ray * WALK_STEP
		for halving in 7:
			var mid := (above + below) * 0.5
			if mid.y > height_fn.call(mid.x, mid.z):
				above = mid
			else:
				below = mid
		return below
	return otherwise


func _place() -> void:
	var view := Basis.from_euler(Vector3(deg_to_rad(PITCH), deg_to_rad(_yaw), 0.0))
	camera.transform = Transform3D(view, _focus + view.z * DISTANCE)


static func _ease_out(t: float) -> float:
	return 1.0 - pow(1.0 - t, 3.0)
