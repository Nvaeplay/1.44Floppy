extends Node3D
## Three ways to look at one world: a 2.5D diorama, over the wizard's shoulder, and through
## their eyes. Add it to the world's viewport, call setup(), then step() once per physics tick
## right after the wizard's. Keep this node at the origin.
##
## It knows the world only through the functions given to setup(). Headings are in radians;
## 0 looks along -Z and a positive pitch looks up.

const ProvinceEyes := preload("res://province/scripts/province_fp_rig.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

enum Mode { DIORAMA_25D, THIRD_PERSON_OTS, FIRST_PERSON }
const MODE_NAMES: Array[String] = ["2.5D Diorama", "Third-Person OTS", "First-Person"]

# Diorama
const PITCH := -30.0
const ZOOM_SIZES: Array[float] = [7.5, 11.5, 17.5]
const ZOOM_NAMES: Array[String] = ["Close", "Cozy", "Vista"]
const DEFAULT_ZOOM := 1
const DISTANCE := 36.0
const AIM_HEIGHT := 0.8             ## look at the wizard's chest, not their boots
const FOLLOW_RATE := 9.0
const TURN_TIME := 0.26
const ZOOM_TIME := 0.22

# Over the shoulder. These angles are the height of the view, as Camera3D counts by default.
const PIVOT_HEIGHT := 1.38
const HIP_SIDE := 0.56
const HIP_DISTANCE := 3.2
const HIP_FOV := 62.0
const SPRINT_FOV := 68.0
const AIM_SIDE := 0.50
const AIM_DISTANCE := 2.15
const AIM_FOV := 50.0
const AIM_TIME := 0.16
const SPRINT_TIME := 0.28
const SWAP_TIME := 0.24
const PIVOT_RATE := 18.0
const PITCH_START := deg_to_rad(-9.0)

# Keeping the camera out of things
const SOLID_LAYER := 1
const MIN_DISTANCE := 0.65          ## nearer than this the wizard would fill the frame, so hide them
const CLEARANCE := 0.16             ## room kept round the lens; the near plane's corners need 0.1
const GROUND_GAP := 0.25
const FEEL_STEP := 0.06             ## thinner slivers than this can slip past solid_3d_fn
const RELAX_HOLD := 0.18            ## keeps the camera from pumping between tree trunks
const RELAX_RATE := 6.0

# First person. This angle is the width of the view, as the hat and staff are laid out for.
const EYE_HEIGHT := 0.95
const EYE_FOV := 76.0
const EYE_PITCH_START := deg_to_rad(-4.0)
const EYE_RATE := 18.0
const EYE_FOCUS := 2.0
const HIDE_ON_THE_WAY := 1.1        ## flying to the eyes, the wizard goes before they loom

# Looking round
const PITCH_LOW := deg_to_rad(-38.0)
const PITCH_HIGH := deg_to_rad(48.0)
const MOUSE_TURN := 0.0022          ## radians per pixel
const KEY_RATE := deg_to_rad(115.0)
const LOOK_RATE := 30.0

const SWITCH_TIME := 0.42           ## shoulder to eyes
const BRIDGE_TIME := 0.45           ## diorama to either
const LEAP := 4.0                   ## a move longer than this in one tick is a warp

const AIM_STEP := 0.15
## In the diorama a cursor nearer the wizard than this gives no clear line from the staff.
const AIM_CLOSE := 0.8

# The hat and staff in motion, in shares of the frame
const HANDS_FROM := 0.7
const CADENCE := 5.2
const WALK_PACE := 3.2
const BREATH := 3.0

var iso_camera: Camera3D
var persp_camera: Camera3D
var viewmodel: Node3D
var brim: Node3D
var staff: Node3D
var crystal: MeshInstance3D
var trace: MultiMeshInstance3D

var mode: int = Mode.DIORAMA_25D
var yaw_index := 0                  ## quarter turns of the diorama
var zoom_index := DEFAULT_ZOOM
var orbit_yaw := 0.0
var orbit_pitch := PITCH_START
## A held turn key, over the shoulder or in first person: -1 left (Q), +1 right (E).
var steer_look := 0.0
var shoulder := 1.0                 ## the side wanted: +1 right, -1 left
var aim_hold := false
var reveal := 0.0
## Set through release_mouse(), for Alt or a menu.
var mouse_released := false
## Optional, `fn(pos: Vector3) -> bool`: things besides walls that the reticle should rest on.
var target_3d_fn := Callable()

var _height_fn := Callable()
var _solid_fn := Callable()
var _feeler := SphereShape3D.new()
var _primary: int = Mode.DIORAMA_25D

var _target := Vector3.ZERO
var _has_target := false
var _focus := Vector3.ZERO          ## the diorama's
var _pivot := Vector3.ZERO          ## the shoulder's, over the wizard's middle
var _eye := Vector3.ZERO

var _iso_yaw := 0.0                 ## degrees, unwrapped
var _iso_yaw_from := 0.0
var _iso_yaw_to := 0.0
var _turn := 1.0
var _size_from := ZOOM_SIZES[DEFAULT_ZOOM]
var _zoom := 1.0

var _yaw_goal := 0.0
var _pitch_goal := PITCH_START
var _bridge := 0.0                  ## 0 diorama, 1 perspective; both run evenly with time
var _inside := 0.0                  ## 0 shoulder, 1 eyes
var _aim := 0.0
var _sprint := 0.0
var _side := 1.0
var _side_share := 1.0              ## how much of the shoulder and the distance there is room for
var _back_share := 1.0
var _relax := 0.0
var _view := Transform3D.IDENTITY   ## where the perspective camera belongs once any bridge is over

var _time := 0.0
var _stride := 0.0
var _sway := 0.0
var _drag := 0.0
var _kick := INF
var _traced := INF
var _crystal_paint: StandardMaterial3D
var _trace_paint: StandardMaterial3D


func _init() -> void:
	name = "CozyCameraRig"
	_feeler.radius = CLEARANCE
	iso_camera = Camera3D.new()
	iso_camera.name = "IsoCamera"
	iso_camera.projection = Camera3D.PROJECTION_ORTHOGONAL
	iso_camera.keep_aspect = Camera3D.KEEP_HEIGHT
	iso_camera.size = ZOOM_SIZES[zoom_index]
	iso_camera.near = 0.5
	iso_camera.far = 160.0
	iso_camera.current = true
	add_child(iso_camera)
	persp_camera = Camera3D.new()
	persp_camera.name = "PerspectiveCamera"
	persp_camera.projection = Camera3D.PROJECTION_PERSPECTIVE
	persp_camera.fov = HIP_FOV
	persp_camera.near = 0.06
	persp_camera.far = 180.0
	persp_camera.current = false
	add_child(persp_camera)
	_borrow_viewmodel()


## `height_fn(x, z) -> float` is the ground, decks included. `solid_3d_fn(pos: Vector3) -> bool`
## tells what is inside a wall, a cliff or a trunk; colliders on layer 1 count as well.
func setup(height_fn: Callable, solid_3d_fn: Callable = Callable()) -> void:
	_height_fn = height_fn
	_solid_fn = solid_3d_fn


# Switching

func set_mode(new_mode: int, instant := false) -> void:
	new_mode = clampi(new_mode, 0, MODE_NAMES.size() - 1)
	if new_mode != mode:
		if new_mode == Mode.DIORAMA_25D:
			_square_up()
		elif mode == Mode.DIORAMA_25D and _bridge <= 0.0:
			# A held key goes on leading the same way.
			orbit_yaw = deg_to_rad(_iso_yaw_to)
			orbit_pitch = EYE_PITCH_START if new_mode == Mode.FIRST_PERSON else PITCH_START
			_yaw_goal = orbit_yaw
			_pitch_goal = orbit_pitch
			_inside = 1.0 if new_mode == Mode.FIRST_PERSON else 0.0
			_side_share = 1.0
			_back_share = 1.0
		mode = new_mode
		if mode != Mode.FIRST_PERSON:
			_primary = mode
		sync_mouse_capture()
	if instant:
		_finish_switch()
		_place(0.0)


## Swaps the diorama and the shoulder. From first person, goes to the one it was not entered
## from. Returns the new mode.
func cycle_primary_mode() -> int:
	set_mode(Mode.THIRD_PERSON_OTS if _primary == Mode.DIORAMA_25D else Mode.DIORAMA_25D)
	return mode


## Into first person, or back to where it was entered from. Returns the new mode.
func toggle_first_person() -> int:
	set_mode(_primary if mode == Mode.FIRST_PERSON else Mode.FIRST_PERSON)
	return mode


## Returns the side the camera is heading for: +1 right, -1 left.
func toggle_shoulder() -> float:
	shoulder = -shoulder
	return shoulder


func get_mode_name() -> String:
	return MODE_NAMES[mode]


func get_zoom_name() -> String:
	return ZOOM_NAMES[zoom_index]


## True once no switch, turn or zoom is under way.
func is_settled() -> bool:
	return _bridge == (0.0 if mode == Mode.DIORAMA_25D else 1.0) and _inside == _inside_goal() \
			and _turn >= 1.0 and _zoom >= 1.0


func active_camera() -> Camera3D:
	return persp_camera if _bridge > 0.0 else iso_camera


## True while the camera is where the wizard's own head or cloak would block it.
func should_hide_wizard() -> bool:
	if _bridge <= 0.0:
		return false
	var at := persp_camera.position
	var body := Geometry3D.get_closest_point_to_segment(at, _target + Vector3.UP * 0.3, _target + Vector3.UP * PIVOT_HEIGHT)
	return at.distance_to(body) < (HIDE_ON_THE_WAY if _inside > 0.0 else MIN_DISTANCE)


## Lets go of the mouse, or takes it back if this mode wants it.
func release_mouse(released: bool) -> void:
	mouse_released = released
	sync_mouse_capture()


func wants_mouse_capture() -> bool:
	return mode != Mode.DIORAMA_25D and not mouse_released


func sync_mouse_capture() -> void:
	if DisplayServer.get_name() == "headless":
		return
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if wants_mouse_capture() else Input.MOUSE_MODE_VISIBLE


# Steering

## Turns the diorama a quarter circle: +1 to the next heading, -1 to the previous one.
func rotate_iso_step(dir: int) -> void:
	if mode == Mode.DIORAMA_25D and dir != 0:
		_turn_iso(signi(dir))


func set_iso_zoom(idx: int) -> void:
	zoom_index = clampi(idx, 0, ZOOM_SIZES.size() - 1)
	_size_from = iso_camera.size
	_zoom = 0.0


## Mouse movement in pixels.
func add_look_delta(delta_px: Vector2) -> void:
	if mode == Mode.DIORAMA_25D:
		return
	# Aimed, a pixel covers the same stretch of the picture as from the hip.
	var fine := tan(deg_to_rad(AIM_FOV) * 0.5) / tan(deg_to_rad(HIP_FOV) * 0.5)
	var turn := MOUSE_TURN * lerpf(1.0, fine, _aim)
	_yaw_goal -= delta_px.x * turn
	_pitch_goal = clampf(_pitch_goal - delta_px.y * turn, PITCH_LOW, PITCH_HIGH)


func set_aim_hold(held: bool) -> void:
	aim_hold = held


## One tick. `cast_kicked` is true on the tick a bolt leaves.
func step(dt: float, target_pos: Vector3, sprinting: bool, move_speed: float, cast_kicked: bool) -> void:
	if not _has_target or target_pos.distance_to(_target) > LEAP:
		_land(target_pos)
	_target = target_pos

	_turn = minf(_turn + dt / TURN_TIME, 1.0)
	_iso_yaw = lerpf(_iso_yaw_from, _iso_yaw_to, _ease_out(_turn))
	_zoom = minf(_zoom + dt / ZOOM_TIME, 1.0)
	iso_camera.size = lerpf(_size_from, ZOOM_SIZES[zoom_index], _ease_out(_zoom))
	_focus = _focus.lerp(target_pos + Vector3.UP * AIM_HEIGHT, _share(FOLLOW_RATE, dt))

	_bridge = move_toward(_bridge, 0.0 if mode == Mode.DIORAMA_25D else 1.0, dt / BRIDGE_TIME)
	_inside = move_toward(_inside, _inside_goal(), dt / SWITCH_TIME)
	var shouldered := mode == Mode.THIRD_PERSON_OTS
	_aim = move_toward(_aim, float(shouldered and aim_hold), dt / AIM_TIME)
	_sprint = move_toward(_sprint, float(shouldered and sprinting and not aim_hold and move_speed > 0.5), dt / SPRINT_TIME)
	_side = move_toward(_side, shoulder, 2.0 * dt / SWAP_TIME)

	_look(dt)
	_pivot = _pivot.lerp(target_pos + Vector3.UP * PIVOT_HEIGHT, _share(PIVOT_RATE, dt))
	# Steps up to a deck are taken smoothly.
	_eye = Vector3(target_pos.x, lerpf(_eye.y, target_pos.y + EYE_HEIGHT, _share(EYE_RATE, dt)), target_pos.z)
	_place(dt)
	_move_viewmodel(dt, move_speed, cast_kicked)


## Cuts to the target, for warps. `yaw` is where the shoulder and first-person views look;
## the diorama keeps its heading.
func jump_to(target_pos: Vector3, yaw := 0.0) -> void:
	orbit_yaw = yaw
	orbit_pitch = EYE_PITCH_START if mode == Mode.FIRST_PERSON else PITCH_START
	_yaw_goal = orbit_yaw
	_pitch_goal = orbit_pitch
	_land(target_pos)
	_finish_switch()
	_place(0.0)


## Screen-relative input to a world (x, z) direction, in every mode. Input follows
## Input.get_vector(left, right, up, down): +x is screen right, +y is screen down.
func world_move_from_input(input_2d: Vector2) -> Vector2:
	# The diorama's heading is the one being turned to, so keys don't swing during a turn.
	var yaw := deg_to_rad(_iso_yaw_to) if mode == Mode.DIORAMA_25D else orbit_yaw
	var right := Vector2(cos(yaw), -sin(yaw))
	var down := Vector2(sin(yaw), cos(yaw))
	return (right * input_2d.x + down * input_2d.y).limit_length(1.0)


# Aiming

## The spot in the world being aimed at. In the diorama that is the ground under
## `viewport_pos`, with `reference_y` a guess at its height. In the other modes it is what the
## middle of the screen rests on, as far as a bolt can reach.
func compute_aim_world(viewport_pos: Vector2, reference_y: float) -> Vector3:
	if mode == Mode.DIORAMA_25D:
		return _ground_under(viewport_pos, reference_y)
	var ahead := -_view.basis.z
	# Nothing between the camera and the wizard can be shot at.
	var near := maxf(0.0, (_target + Vector3.UP * PIVOT_HEIGHT - _view.origin).dot(ahead)) if mode == Mode.THIRD_PERSON_OTS else 0.0
	var from := _view.origin + ahead * near
	var reach := Bolt.MAX_RANGE
	var hit := _ray(from, from + ahead * reach)
	if not hit.is_empty():
		reach = from.distance_to(hit.position)
	var far := AIM_STEP
	while far < reach:
		if _is_target(from + ahead * far):
			return from + ahead * _narrow(from, ahead, far - AIM_STEP, far, _is_target)
		far += AIM_STEP
	return from + ahead * reach


## Which way a bolt must leave `origin_world`, the staff's crystal, to land on the aim.
func get_aim_ray(origin_world: Vector3, viewport_pos: Vector2, reference_y: float) -> Vector3:
	return shot_direction(origin_world, compute_aim_world(viewport_pos, reference_y), _target, _ahead(), mode)


## The same for an aim already known. `body` is where the wizard stands, and `ahead` the way to
## shoot when the aim is too close to give one.
static func shot_direction(origin: Vector3, aim: Vector3, body: Vector3, ahead: Vector3, camera_mode: int) -> Vector3:
	if camera_mode == Mode.DIORAMA_25D:
		# Bolts fly level here, and over the cursor.
		var way := Vector3(aim.x - body.x, 0.0, aim.z - body.z)
		if way.length() < 0.15:
			return ahead
		return way.normalized() if way.length() < AIM_CLOSE else Vector3(aim.x - origin.x, 0.0, aim.z - origin.z).normalized()
	# The bolt sinks a little on its way.
	var sink := Bolt.CHEST_DROP * smoothstep(0.0, Bolt.DROP_OVER, origin.distance_to(aim))
	var dir := (aim + Vector3.UP * sink - origin).normalized()
	return dir if dir.dot(ahead) > 0.2 else ahead


## Where bolts start in first person when the wizard is at `body`: the crystal on the screen,
## or the eyes when that is inside a wall.
func fp_crystal_position(body: Vector3) -> Vector3:
	var moved := body - _target
	var at := _view * (viewmodel.transform * (staff.transform * crystal.position)) + moved
	return _eye + moved if _solid_fn.is_valid() and _solid_fn.call(at) else at


## The way the view looks. In the diorama, level and up the screen.
func _ahead() -> Vector3:
	if mode != Mode.DIORAMA_25D:
		return -_view.basis.z
	var up := world_move_from_input(Vector2(0, -1))
	return Vector3(up.x, 0.0, up.y)


func _is_target(at: Vector3) -> bool:
	return at.y < _height(at.x, at.z) or (_solid_fn.is_valid() and _solid_fn.call(at)) \
			or (target_3d_fn.is_valid() and target_3d_fn.call(at))


## Feels its way down the line of sight, in shorter steps the closer the ground is.
func _ground_under(viewport_pos: Vector2, reference_y: float) -> Vector3:
	const ABOVE := 14.0
	const STEPS := 120
	var from := iso_camera.project_ray_origin(viewport_pos)
	var ray := iso_camera.project_ray_normal(viewport_pos)
	var guess := from + ray * ((reference_y - from.y) / ray.y)
	var far := maxf(0.0, (reference_y + ABOVE - from.y) / ray.y)
	var before := far
	for i in STEPS:
		var at := from + ray * far
		var gap := at.y - _height(at.x, at.z)
		if gap <= 0.0:
			guess = from + ray * _narrow(from, ray, before, far, func(p: Vector3) -> bool: return p.y <= _height(p.x, p.z))
			break
		before = far
		far += clampf(gap * 0.8, 0.12, 1.5)
	return Vector3(guess.x, _height(guess.x, guess.z), guess.z)


# Placing the cameras

func _inside_goal() -> float:
	# On the way back to the diorama it stays as it was.
	return _inside if mode == Mode.DIORAMA_25D else float(mode == Mode.FIRST_PERSON)


func _finish_switch() -> void:
	_bridge = 0.0 if mode == Mode.DIORAMA_25D else 1.0
	_inside = _inside_goal()
	_side = shoulder


func _land(target_pos: Vector3) -> void:
	_target = target_pos
	_has_target = true
	_focus = target_pos + Vector3.UP * AIM_HEIGHT
	_pivot = target_pos + Vector3.UP * PIVOT_HEIGHT
	_eye = target_pos + Vector3.UP * EYE_HEIGHT
	_side_share = 1.0
	_back_share = 1.0
	_relax = 0.0


func _turn_iso(quarters: int) -> void:
	yaw_index = posmod(yaw_index + quarters, 4)
	# Unwrapped, so 270 to 0 carries on round instead of spinning back.
	_iso_yaw_from = _iso_yaw
	_iso_yaw_to += 90.0 * quarters
	_turn = 0.0


## Brings the diorama to the quarter nearest to where the other views look.
func _square_up() -> void:
	var off := wrapf(orbit_yaw - deg_to_rad(_iso_yaw_to), -PI, PI)
	var quarters := roundi(off / (PI * 0.5))
	if quarters != 0:
		_turn_iso(quarters)
	if _bridge >= 1.0:
		# Nobody sees it turn.
		_turn = 1.0
		_iso_yaw = _iso_yaw_to


func _look(dt: float) -> void:
	if mode != Mode.DIORAMA_25D:
		_yaw_goal -= steer_look * KEY_RATE * dt
	var near := _share(LOOK_RATE, dt)
	var turned := (_yaw_goal - orbit_yaw) * near
	orbit_yaw += turned
	orbit_pitch = lerpf(orbit_pitch, _pitch_goal, near)
	_drag = lerpf(_drag, clampf(turned / maxf(dt, 1e-4) * 0.002, -0.006, 0.006), _share(12.0, dt))


func _place(dt: float) -> void:
	var iso_basis := Basis.from_euler(Vector3(deg_to_rad(PITCH), deg_to_rad(_iso_yaw), 0.0))
	iso_camera.transform = Transform3D(iso_basis, _focus + iso_basis.z * DISTANCE)

	var aspect := _frame_aspect()
	var basis_now := Basis.from_euler(Vector3(orbit_pitch, orbit_yaw, 0.0))
	var aimed := smoothstep(0.0, 1.0, _aim)
	var inside := smoothstep(0.0, 1.0, _inside)
	var at := _eye
	if _inside < 1.0:
		at = _over_shoulder(dt, basis_now, aimed).lerp(_eye, inside)
	_view = Transform3D(basis_now, at)

	# Half the height of the view, one metre ahead. The two ways of counting the angle meet here.
	var hip := lerpf(HIP_FOV, SPRINT_FOV, smoothstep(0.0, 1.0, _sprint))
	var spread := tan(deg_to_rad(lerpf(hip, AIM_FOV, aimed)) * 0.5)
	spread = lerpf(spread, tan(deg_to_rad(EYE_FOV) * 0.5) / aspect, inside)
	persp_camera.transform = _view
	if _bridge > 0.0 and _bridge < 1.0:
		spread = _cross_bridge(spread, lerpf(lerpf(HIP_DISTANCE, AIM_DISTANCE, aimed), EYE_FOCUS, inside))
	var wide := mode == Mode.FIRST_PERSON
	persp_camera.keep_aspect = Camera3D.KEEP_WIDTH if wide else Camera3D.KEEP_HEIGHT
	persp_camera.fov = rad_to_deg(2.0 * atan(spread * (aspect if wide else 1.0)))

	var active := active_camera()
	if not active.current:
		active.current = true
	# Laid out for the first-person angle, so it stretches along with any other.
	var laid_out := tan(deg_to_rad(ProvinceEyes.FOV) * 0.5)
	viewmodel.scale = Vector3(spread * aspect / laid_out, spread * ProvinceEyes.FRAME_ASPECT / laid_out, 1.0)
	viewmodel.visible = minf(_inside, _bridge) > HANDS_FROM


## Part of the way from the diorama to `_view`. It sets out from the diorama camera itself, at
## the angle that shows the wizard just as large, so nothing jumps. Returns the new spread.
func _cross_bridge(spread: float, distance: float) -> float:
	var share := smoothstep(0.0, 1.0, _bridge)
	var focus := _focus.lerp(_view.origin - _view.basis.z * distance, share)
	var away := DISTANCE * pow(distance / DISTANCE, share)
	var half := iso_camera.size * 0.5 * pow(spread * distance / (iso_camera.size * 0.5), share)
	var turned := Basis.from_euler(Vector3(lerpf(deg_to_rad(PITCH), orbit_pitch, share),
			lerp_angle(deg_to_rad(_iso_yaw), orbit_yaw, share), 0.0))
	var at := focus + turned.z * away
	at.y = maxf(at.y, _height(at.x, at.z) + GROUND_GAP)
	persp_camera.transform = Transform3D(turned, at)
	return half / away


## Out from the wizard's middle to the shoulder, then back from there, as far as there is
## room. Pulls in at once, so nothing ever comes between, and eases out again.
func _over_shoulder(dt: float, view: Basis, aimed: float) -> Vector3:
	var side := lerpf(HIP_SIDE, AIM_SIDE, aimed) * lerpf(-1.0, 1.0, smoothstep(-1.0, 1.0, _side))
	var back := lerpf(HIP_DISTANCE, AIM_DISTANCE, aimed)
	var room := 1.0
	if absf(side) > 0.01:
		room = _reach(_pivot, view.x * signf(side), absf(side)) / absf(side)
	_side_share = minf(room, lerpf(_side_share, room, _share(RELAX_RATE, dt)))
	var from := _pivot + view.x * side * _side_share

	var free := _reach(from, view.z, back)
	# The wizard has to be in plain sight from there too.
	for i in 4:
		var way := from + view.z * free - _pivot
		var length := way.length()
		if length < 0.01:
			break
		var seen := _reach(_pivot, way / length, length)
		if seen >= length - 0.01:
			break
		free *= 0.95 * seen / length
	room = free / back
	if room < _back_share + 1e-4:
		_back_share = room
		if room < 1.0:
			_relax = RELAX_HOLD
	else:
		_relax -= dt
		if _relax <= 0.0:
			_back_share = lerpf(_back_share, room, _share(RELAX_RATE, dt))
			if room - _back_share < 1e-3:
				_back_share = room
	return from + view.z * back * _back_share


## How far the lens can go from `from` along `dir`, up to `length`, with room to spare.
func _reach(from: Vector3, dir: Vector3, length: float) -> float:
	var free := length
	var hit := _ray(from, from + dir * (length + CLEARANCE))
	if not hit.is_empty():
		free = minf(free, from.distance_to(hit.position) - CLEARANCE)
	if is_inside_tree() and free > 0.0:
		# A ray alone slips past edges the picture would still cut into.
		var sweep := PhysicsShapeQueryParameters3D.new()
		sweep.shape = _feeler
		sweep.transform = Transform3D(Basis.IDENTITY, from)
		sweep.motion = dir * free
		sweep.collision_mask = SOLID_LAYER
		free *= get_world_3d().direct_space_state.cast_motion(sweep)[0]
	var steps := ceili((free + CLEARANCE) / FEEL_STEP) if free > 0.0 else 0
	for i in range(1, steps + 1):
		var far := (free + CLEARANCE) * i / steps
		if _is_solid(from + dir * far):
			free = _narrow(from, dir, (free + CLEARANCE) * (i - 1) / steps, far, _is_solid) - CLEARANCE
			break
	if _solid_fn.is_valid():
		var across := dir.cross(Vector3.UP if absf(dir.y) < 0.9 else Vector3.RIGHT).normalized() * CLEARANCE
		var over := across.cross(dir)
		while free > 0.0:
			var at := from + dir * free
			if not (_solid_fn.call(at + across) or _solid_fn.call(at - across) or _solid_fn.call(at + over) or _solid_fn.call(at - over)):
				break
			free -= 0.08
	return maxf(free, 0.0)


func _is_solid(at: Vector3) -> bool:
	return at.y < _height(at.x, at.z) + GROUND_GAP or (_solid_fn.is_valid() and _solid_fn.call(at))


## The last distance along `dir` before `inside_fn` turns true, somewhere in `clear`..`shut`.
static func _narrow(from: Vector3, dir: Vector3, clear: float, shut: float, inside_fn: Callable) -> float:
	for halving in 6:
		var mid := (clear + shut) * 0.5
		if inside_fn.call(from + dir * mid):
			shut = mid
		else:
			clear = mid
	return clear


func _ray(from: Vector3, to: Vector3) -> Dictionary:
	if not is_inside_tree() or from.is_equal_approx(to):
		return {}
	return get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(from, to, SOLID_LAYER))


func _height(x: float, z: float) -> float:
	return _height_fn.call(x, z) if _height_fn.is_valid() else 0.0


func _frame_aspect() -> float:
	if not is_inside_tree():
		return ProvinceEyes.FRAME_ASPECT
	var frame := get_viewport().get_visible_rect().size
	return frame.x / maxf(frame.y, 1.0)


static func _share(rate: float, dt: float) -> float:
	return 1.0 - exp(-rate * dt)


static func _ease_out(t: float) -> float:
	return 1.0 - pow(1.0 - t, 3.0)


# The hat brim and the staff

## The province already has them, built to the same framing. Its rig makes them; they move here.
func _borrow_viewmodel() -> void:
	var maker := ProvinceEyes.new()
	viewmodel = maker.viewmodel
	brim = maker.brim
	staff = maker.staff
	crystal = maker.crystal
	trace = maker.trace
	_crystal_paint = maker._crystal_paint
	_trace_paint = maker._trace_paint
	viewmodel.get_parent().remove_child(viewmodel)
	maker.free()
	persp_camera.add_child(viewmodel)


func set_reveal(amount: float) -> void:
	var before := reveal
	reveal = clampf(amount, 0.0, 1.0)
	if reveal > 0.0 and before == 0.0:
		_traced = 0.0
	elif reveal == 0.0:
		_traced = INF
	var glow := ProvinceEyes.ICE.lerp(ProvinceEyes.PHOSPHOR, 0.6 * reveal)
	_crystal_paint.albedo_color = glow
	_crystal_paint.emission = glow
	_light_trace()


func _move_viewmodel(dt: float, speed: float, kicked: bool) -> void:
	_time += dt
	_sway = move_toward(_sway, clampf(speed / WALK_PACE, 0.0, 1.0), dt / ProvinceEyes.SWAY_TIME)
	_stride = fposmod(_stride + dt * CADENCE * sqrt(maxf(speed, 0.5) / WALK_PACE) * 0.5, 1.0)
	_kick = 0.0 if kicked else _kick + dt
	_traced += dt

	var settled := smoothstep(HANDS_FROM, 1.0, minf(_inside, _bridge))
	# Two steps to a stride.
	var fall := sin(TAU * 2.0 * _stride) * _sway
	var side := sin(TAU * _stride) * _sway
	brim.position = ProvinceEyes._shift(Vector2(side * 0.002,
			ProvinceEyes.BRIM_BREATH * sin(TAU * _time / BREATH) + ProvinceEyes.BRIM_BOB * fall - 0.08 * (1.0 - settled)), ProvinceEyes.BRIM_DEPTH)

	const OUT := ProvinceEyes.KICK_OUT
	var push := smoothstep(0.0, OUT, _kick) * (1.0 - smoothstep(OUT, OUT + ProvinceEyes.KICK_BACK, _kick))
	var pushed := ProvinceEyes.KICK * push + Vector2(side * 0.004 + _drag,
			ProvinceEyes.STAFF_BREATH * sin(TAU * _time / BREATH + 0.9) + ProvinceEyes.STAFF_BOB * fall)
	staff.position = ProvinceEyes._shift(pushed + Vector2(0.03, 0.46) * (1.0 - settled), ProvinceEyes.STAFF_DEPTH)
	_light_trace()


## The circuit wakes in the grooves from the grip up to the crystal, then dims.
func _light_trace() -> void:
	const RUN := ProvinceEyes.TRACE_TIME
	const REST := RUN + ProvinceEyes.TRACE_HOLD
	var links := trace.multimesh
	if reveal <= 0.0:
		links.visible_instance_count = 0
		return
	links.visible_instance_count = ceili(links.instance_count * clampf(_traced / RUN, 0.0, 1.0))
	var held := lerpf(2.6, 1.1, smoothstep(RUN, RUN + 0.2, _traced))
	_trace_paint.emission_energy_multiplier = lerpf(held, 0.4, smoothstep(REST, REST + 0.4, _traced)) * reveal
