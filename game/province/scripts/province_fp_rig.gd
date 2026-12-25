extends Node3D
## First person for the province: the camera behind the wizard's eyes, the flight there and
## back from the isometric view, the hat brim and staff that frame it, and the root arch on
## the edge of the Legendary Glade, where it takes over by itself.
##
## Call step() once per tick, right after the wizard's. Keep this node at the origin.
##
## Places on the screen are fractions of the frame: (0, 0) is the top left corner.

const World := preload("res://province/scripts/province_world.gd")
const Player := preload("res://province/scripts/province_player.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")
const Sculpt := WizardMesh.Sculpt

const GLADE_CENTER := Vector2(-164.0, -162.0)
const ENTER_RADIUS := 14.0
const EXIT_RADIUS := 19.0
## A warp into the glade lands in the isometric view. First person waits until the wizard
## has walked this much closer to its heart, which from F3 is just past the arch.
const WALK_IN := 5.0
## A move longer than this in one tick is a warp.
const LEAP := 2.5

const TRANSITION_TIME := 0.65
## When the flight leaves the isometric view, and when it lands behind the eyes.
const FLY_FROM := 0.185
const FLY_TO := 0.708
const HIDE_WIZARD := 0.45
const TAKE_OVER := 0.5              ## the controls change hands here

const EYE_HEIGHT := 0.95
const FOV := 76.0                   ## across the frame
const FOV_WIDE := 88.0
const FRAME_ASPECT := 16.0 / 9.0    ## what the brim and staff are laid out for
const LIFTS: Array[float] = [0.0, 2.0, 4.0, 7.0, 11.0]

const PITCH_START := deg_to_rad(-4.0)
const PITCH_LOW := deg_to_rad(-65.0)
const PITCH_HIGH := deg_to_rad(60.0)
const MOUSE_TURN := 0.0022          ## radians per pixel
const LOOK_RATE := 30.0
const KEY_STEP := deg_to_rad(12.0)
const KEY_RATE := deg_to_rad(120.0)
const KEY_DELAY := 0.22             ## a held key starts to sweep after this

## The bolt's own reach, and how far it sinks on the way (staff_bolt.gd).
const BOLT_REACH := 8.5
const BOLT_SINK := 0.42
const BOLT_SINK_BY := 1.4

# The view model
## Out of reach of the crystal's own light, which would burn it white from this close.
const VIEW_LAYER := 1 << 19
## Drawn as if this much nearer, so walls never cut into it.
const Z_CLIP := 0.35
const BRIM_DEPTH := 0.34
const STAFF_DEPTH := 0.60
const CRYSTAL_AT := Vector2(0.82, 0.68)
## The brim's lower edge, left to right.
const BRIM_EDGE: Array[Vector2] = [Vector2(0.08, 0.0), Vector2(0.22, 0.05), Vector2(0.35, 0.016), Vector2(0.5, 0.012),
	Vector2(0.65, 0.016), Vector2(0.78, 0.05), Vector2(0.92, 0.0)]

const BREATH := 3.0
const BRIM_BREATH := 0.005          ## each way, in frame heights, like all of these
const BRIM_BOB := 0.0045
const STAFF_BREATH := 0.0035
const STAFF_BOB := 0.006
const SWAY_TIME := 0.16
const KICK := Vector2(0.008, 0.03)
const KICK_OUT := 0.07
const KICK_BACK := 0.15
const TRACE_TIME := 0.32
const TRACE_HOLD := 1.2

const FELT := Color("5a2ea0")
const GOLD := Color("a98035")
const PLUM_WOOD := Color("7a4c66")
const LEATHER := Color("3b2430")
const THREAD := Color("b99a6a")
const GLOVE := Color("6a4a5c")
const ICE := Color("8cf0ff")
const PHOSPHOR := Color("68ffae")
const EMERALD := Color("22b86b")

var fp_camera: Camera3D
var viewmodel: Node3D
var brim: Node3D
var staff: Node3D
var crystal: MeshInstance3D
var trace: MultiMeshInstance3D
var landmark: Node3D

var blend := 0.0                    ## 0 isometric, 1 first person; runs evenly with time
var want := false                   ## where it is heading
var in_zone := false                ## inside the Legendary Glade
var fp_yaw := 0.0                   ## 0 looks along -Z, like the warps
var fp_pitch := PITCH_START
var steer := 0.0                    ## a held turn key: -1 left, +1 right
var reveal := 0.0

var _iso: Camera3D
var _solid := Callable()
var _yaw_goal := 0.0
var _pitch_goal := PITCH_START
var _steer_time := 0.0
var _eye := Vector3.ZERO
var _last := Vector2.INF
var _held_back := false
var _pass_at := 0.0
var _lift := 0.0
var _fp_keys := false
var _last_input := Vector2.ZERO
var _kept_input := Vector2.INF
var _kept_way := Vector2.ZERO
var _way := Vector2.ZERO
var _time := 0.0
var _stride := 0.0
var _sway := 0.0
var _drag := 0.0
var _kick := INF
var _traced := INF
var _crystal_paint: StandardMaterial3D
var _trace_paint: StandardMaterial3D


func _init() -> void:
	name = "ProvinceFirstPerson"
	fp_camera = Camera3D.new()
	fp_camera.name = "FirstPersonCamera"
	fp_camera.projection = Camera3D.PROJECTION_PERSPECTIVE
	fp_camera.keep_aspect = Camera3D.KEEP_WIDTH
	fp_camera.fov = FOV
	fp_camera.near = 0.06
	fp_camera.far = 220.0
	fp_camera.current = false
	add_child(fp_camera)
	viewmodel = Node3D.new()
	viewmodel.name = "ViewModel"
	viewmodel.visible = false
	fp_camera.add_child(viewmodel)
	_make_brim()
	_make_staff()


## `solid_fn(pos) -> bool` tells what a bolt would strike. Builds the arch on the ground.
func setup(world: World, player: Player, iso: Camera3D, solid_fn: Callable) -> void:
	_iso = iso
	_solid = solid_fn
	player.crystal_light.light_cull_mask &= ~VIEW_LAYER
	_make_landmark(world, player.ground_height)
	land(player)


## True once the keys, the mouse and the staff belong to first person.
func is_active() -> bool:
	return blend > TAKE_OVER


## The P key. Holds until pressed again or the edge of the glade is crossed.
func toggle() -> void:
	_go(not want)


## Back to the isometric view at once.
func snap_to_iso(player: Player) -> void:
	_go(false)
	blend = 0.0
	_show(player)


## The wizard has been put down somewhere else.
func land(player: Player) -> void:
	var at := Vector2(player.ground_pos.x, player.ground_pos.z)
	var gap := at.distance_to(GLADE_CENTER)
	if in_zone:
		_go(false)
	in_zone = false
	_held_back = gap <= ENTER_RADIUS
	_pass_at = maxf(gap - WALK_IN, 1.5)
	_last = at
	_eye = _eye_over(player)
	_kept_input = Vector2.INF
	_face(player)
	if want:
		_place_camera()
	else:
		snap_to_iso(player)
	_fp_keys = is_active()


## One tick, right after ProvincePlayer.step_player().
func step(dt: float, player: Player) -> void:
	_time += dt
	var at := Vector2(player.ground_pos.x, player.ground_pos.z)
	if at.distance_to(_last) > maxf(LEAP, Player.SPRINT_SPEED * 1.5 * dt):
		land(player)
	_last = at
	_watch_glade(at.distance_to(GLADE_CENTER))

	var goal := 1.0 if want else 0.0
	if blend != goal:
		if blend == 0.0:
			_face(player)
		if blend == 0.0 or blend == 1.0:
			_eye = _eye_over(player)
			_lift = _pick_lift()
		blend = move_toward(blend, goal, dt / TRANSITION_TIME)

	_look(dt)
	var eye := _eye_over(player)
	# Steps up to a deck are taken smoothly.
	_eye = Vector3(eye.x, lerpf(_eye.y, eye.y, 1.0 - exp(-18.0 * dt)), eye.z)
	_place_camera()
	_move_viewmodel(dt, player.velocity.length())
	_show(player)
	if is_active():
		player.clear_move_target()
		player._turn_to(fp_yaw + PI)
		player.crystal_light.position = crystal_world_position()


## Turns the view by mouse movement in pixels.
func look(pixels: Vector2) -> void:
	_yaw_goal -= pixels.x * MOUSE_TURN
	_pitch_goal = clampf(_pitch_goal - pixels.y * MOUSE_TURN, PITCH_LOW, PITCH_HIGH)
	_kept_input = Vector2.INF


## A tap on a turn key: -1 left, +1 right.
func turn(side: int) -> void:
	_yaw_goal -= side * KEY_STEP
	_kept_input = Vector2.INF


## The world direction for this input, in whichever view has the keys. A key held while
## they change hands goes on leading the same way.
func world_move(input: Vector2, iso_way: Vector2) -> Vector2:
	if is_active() != _fp_keys:
		_fp_keys = is_active()
		if input == _last_input:
			_kept_input = input
			_kept_way = _way
	_last_input = input
	if input != _kept_input or input == Vector2.ZERO:
		_kept_input = Vector2.INF
		_way = iso_way
		if _fp_keys:
			var right := Vector2(cos(fp_yaw), -sin(fp_yaw))
			var back := Vector2(sin(fp_yaw), cos(fp_yaw))
			_way = (right * input.x + back * input.y).limit_length(1.0)
	else:
		_way = _kept_way
	return _way


## A spot ahead of the eyes for the wizard to turn to.
func aim_ahead() -> Vector3:
	return _eye + Vector3(-sin(fp_yaw), 0.0, -cos(fp_yaw)) * 4.0


func crystal_world_position() -> Vector3:
	return crystal.global_position


## Kicks the staff and says where its bolt starts and which way it goes: from the crystal
## to whatever the middle of the screen rests on. `target_fn(pos) -> bool` knows the
## things worth aiming at besides walls.
func fire(target_fn: Callable) -> Dictionary:
	_kick = 0.0
	var eye := fp_camera.global_position
	var ahead := fp_camera.global_transform.basis * Vector3.FORWARD
	var far := 1.0
	while far < BOLT_REACH and not _solid.call(eye + ahead * far) and not target_fn.call(eye + ahead * far):
		far += 0.2
	var origin := crystal_world_position()
	if _solid.call(origin):
		origin = eye
	var spot := eye + ahead * far + Vector3.UP * BOLT_SINK * smoothstep(0.0, BOLT_SINK_BY, far)
	return {"origin": origin, "dir": (spot - origin).normalized()}


func set_reveal(amount: float) -> void:
	var before := reveal
	reveal = clampf(amount, 0.0, 1.0)
	if reveal > 0.0 and before == 0.0:
		_traced = 0.0
	elif reveal == 0.0:
		_traced = INF
	var glow := ICE.lerp(PHOSPHOR, 0.6 * reveal)
	_crystal_paint.albedo_color = glow
	_crystal_paint.emission = glow
	_light_trace()


# The way in and out

func _watch_glade(gap: float) -> void:
	if in_zone:
		if gap > EXIT_RADIUS:
			in_zone = false
			_go(false)
		return
	if _held_back and (gap > ENTER_RADIUS or gap <= _pass_at):
		_held_back = false
	if not _held_back and gap <= ENTER_RADIUS:
		in_zone = true
		_go(true)


func _go(there: bool) -> void:
	if want == there:
		return
	want = there
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED if want else Input.MOUSE_MODE_VISIBLE


## Looks where the wizard aims, or where they face.
func _face(player: Player) -> void:
	var way := player.facing
	if player.aim_active:
		var aim := player.aim_world_pos - player.ground_pos
		if Vector2(aim.x, aim.z).length() > 0.15:
			way = aim
	fp_yaw = atan2(-way.x, -way.z)
	fp_pitch = PITCH_START
	_yaw_goal = fp_yaw
	_pitch_goal = fp_pitch


static func _eye_over(player: Player) -> Vector3:
	return player.visual_position() + Vector3.UP * EYE_HEIGHT


func _look(dt: float) -> void:
	_steer_time = _steer_time + dt if steer != 0.0 else 0.0
	if _steer_time > KEY_DELAY and is_active():
		_yaw_goal -= steer * KEY_RATE * dt
		_kept_input = Vector2.INF
	var near := 1.0 - exp(-LOOK_RATE * dt)
	var turned := (_yaw_goal - fp_yaw) * near
	fp_yaw += turned
	fp_pitch = lerpf(fp_pitch, _pitch_goal, near)
	_drag = lerpf(_drag, clampf(turned / maxf(dt, 1e-4) * 0.002, -0.006, 0.006), 1.0 - exp(-12.0 * dt))


## Where the flight starts: on the isometric camera's line of sight, at the distance where
## the wizard looks as large as they do there.
func _iso_viewpoint() -> Vector3:
	var view := _iso.global_transform
	var ahead := -view.basis.z
	var focus := view.origin + ahead * (_eye - view.origin).dot(ahead)
	var width := _iso.size * _frame_aspect()
	return focus - ahead * width * 0.5 / tan(deg_to_rad(FOV_WIDE) * 0.5)


func _flight(share: float, lift: float) -> Vector3:
	return _iso_viewpoint().lerp(_eye, share) + Vector3.UP * lift * sin(PI * share)


## How high to arc over walls and branches on the way: the least that is clear.
func _pick_lift() -> float:
	for lift in LIFTS:
		var clear := true
		for i in range(1, 23):
			if _solid.call(_flight(i / 24.0, lift)):
				clear = false
				break
		if clear:
			return lift
	return LIFTS[-1]


func _place_camera() -> void:
	var share := smoothstep(FLY_FROM, FLY_TO, blend)
	var eyes := Quaternion.from_euler(Vector3(fp_pitch, fp_yaw, 0.0))
	var from := _iso.global_transform.basis.get_rotation_quaternion()
	fp_camera.transform = Transform3D(Basis(from.slerp(eyes, share)), _flight(share, _lift) if share < 1.0 else _eye)
	fp_camera.fov = lerpf(FOV_WIDE, FOV, share)


## Hands the picture to the right camera and hides what it should not see.
func _show(player: Player) -> void:
	var active := fp_camera if blend > FLY_FROM else _iso
	if not active.current:
		active.current = true
	var inside := blend >= HIDE_WIZARD
	player.wizard.visible = not inside
	if inside:
		player.aim_reticle.visible = false
	viewmodel.visible = blend > FLY_TO


func _frame_aspect() -> float:
	if not is_inside_tree():
		return FRAME_ASPECT
	var frame := get_viewport().get_visible_rect().size
	return frame.x / maxf(frame.y, 1.0)


# The brim and the staff in motion

func _move_viewmodel(dt: float, speed: float) -> void:
	_sway = move_toward(_sway, clampf(speed / Player.WALK_SPEED, 0.0, 1.0), dt / SWAY_TIME)
	_stride = fposmod(_stride + dt * Player.CADENCE * sqrt(maxf(speed, 0.5) / Player.WALK_SPEED) * 0.5, 1.0)
	_kick += dt
	_traced += dt
	# The layout is in fractions of the frame, so it stretches with its shape.
	viewmodel.scale.y = FRAME_ASPECT / _frame_aspect()

	var settled := smoothstep(FLY_TO, 1.0, blend)
	var breath := sin(TAU * _time / BREATH)
	# Two steps to a stride.
	var fall := sin(TAU * 2.0 * _stride) * _sway
	var side := sin(TAU * _stride) * _sway
	brim.position = _shift(Vector2(side * 0.002, BRIM_BREATH * breath + BRIM_BOB * fall - 0.08 * (1.0 - settled)), BRIM_DEPTH)

	var kicked := smoothstep(0.0, KICK_OUT, _kick) * (1.0 - smoothstep(KICK_OUT, KICK_OUT + KICK_BACK, _kick))
	var pushed := KICK * kicked + Vector2(side * 0.004 + _drag, STAFF_BREATH * sin(TAU * _time / BREATH + 0.9) + STAFF_BOB * fall)
	staff.position = _shift(pushed + Vector2(0.03, 0.46) * (1.0 - settled), STAFF_DEPTH)
	_light_trace()


## The circuit wakes in the grooves from the grip up to the crystal, then dims.
func _light_trace() -> void:
	var links := trace.multimesh
	if reveal <= 0.0:
		links.visible_instance_count = 0
		return
	links.visible_instance_count = ceili(links.instance_count * clampf(_traced / TRACE_TIME, 0.0, 1.0))
	var rest := smoothstep(TRACE_TIME + TRACE_HOLD, TRACE_TIME + TRACE_HOLD + 0.4, _traced)
	var hold := smoothstep(TRACE_TIME, TRACE_TIME + 0.2, _traced)
	_trace_paint.emission_energy_multiplier = lerpf(lerpf(2.6, 1.1, hold), 0.4, rest) * reveal


# Building the view model. The camera looks along -Z.

## The spot at `at` on the screen, `depth` metres ahead.
static func _spot(at: Vector2, depth: float) -> Vector3:
	var half := tan(deg_to_rad(FOV) * 0.5) * depth
	return Vector3((at.x - 0.5) * 2.0 * half, (0.5 - at.y) * 2.0 * half / FRAME_ASPECT, -depth)


static func _shift(by: Vector2, depth: float) -> Vector3:
	var to := _spot(Vector2(0.5, 0.5) + by, depth)
	return Vector3(to.x, to.y, 0.0)


static func _brim_edge(x: float) -> float:
	for i in range(1, BRIM_EDGE.size()):
		var a := BRIM_EDGE[i - 1]
		var b := BRIM_EDGE[i]
		if x <= b.x:
			return lerpf(a.y, b.y, smoothstep(a.x, b.x, x))
	return 0.0


## The underside of the hat's brim: felt gathered in folds, a band of gold along the edge
## and a row of stitches above it.
func _make_brim() -> void:
	brim = Node3D.new()
	brim.name = "HatBrim"
	viewmodel.add_child(brim)
	const COLUMNS := 84
	const BAND := 0.0035
	var felt: Array[Sculpt] = [Sculpt.new(), Sculpt.new()]
	var gold := Sculpt.new()
	for i in COLUMNS:
		var x0 := lerpf(0.08, 0.92, i / float(COLUMNS))
		var x1 := lerpf(0.08, 0.92, (i + 1) / float(COLUMNS))
		var y0 := _brim_edge(x0)
		var y1 := _brim_edge(x1)
		var fold := felt[i / 3 % 2]
		_quad(fold, _spot(Vector2(x0, -0.10), BRIM_DEPTH - 0.10), _spot(Vector2(x1, -0.10), BRIM_DEPTH - 0.10),
			_spot(Vector2(x0, y0 - BAND), BRIM_DEPTH), _spot(Vector2(x1, y1 - BAND), BRIM_DEPTH), Vector3.BACK)
		_quad(gold, _spot(Vector2(x0, y0 - BAND), BRIM_DEPTH), _spot(Vector2(x1, y1 - BAND), BRIM_DEPTH),
			_spot(Vector2(x0, y0), BRIM_DEPTH), _spot(Vector2(x1, y1), BRIM_DEPTH), Vector3.BACK)
		if i % 2 == 0:
			var a := x0 + (x1 - x0) * 0.2
			var b := x0 + (x1 - x0) * 0.9
			_quad(gold, _spot(Vector2(a, y0 - 0.0095), BRIM_DEPTH - 0.012), _spot(Vector2(b, y0 - 0.0105), BRIM_DEPTH - 0.012),
				_spot(Vector2(a, y0 - 0.0070), BRIM_DEPTH - 0.012), _spot(Vector2(b, y0 - 0.0080), BRIM_DEPTH - 0.012), Vector3.BACK)
	_add_part(brim, "Felt", felt[0], _paint(FELT, 0.16, 0.95))
	_add_part(brim, "Folds", felt[1], _paint(FELT.darkened(0.18), 0.16, 0.95))
	_add_part(brim, "GoldStitch", gold, _paint(GOLD, 0.22, 0.55))


## A gnarled plum staff with a forked crown about its crystal, and the gloved hand and
## cuff that hold it.
func _make_staff() -> void:
	staff = Node3D.new()
	staff.name = "Staff"
	viewmodel.add_child(staff)

	var wood := Sculpt.new()
	var shaft := _trail([Vector3(0.832, 0.768, 0.600), Vector3(0.843, 0.800, 0.596), Vector3(0.862, 0.832, 0.590), Vector3(0.871, 0.868, 0.582),
		Vector3(0.890, 0.910, 0.574), Vector3(0.903, 0.955, 0.564), Vector3(0.921, 1.010, 0.552), Vector3(0.938, 1.090, 0.536)])
	_tube(wood, shaft, [0.017, 0.013, 0.0155, 0.0125, 0.013, 0.013, 0.0145, 0.014], 7, 0.16)
	_tube(wood, _trail([Vector3(0.835, 0.785, 0.598), Vector3(0.806, 0.752, 0.596), Vector3(0.784, 0.712, 0.598), Vector3(0.783, 0.668, 0.602),
		Vector3(0.796, 0.633, 0.604), Vector3(0.806, 0.622, 0.604)]), [0.012, 0.0105, 0.0085, 0.007, 0.005, 0.002], 6, 0.2)
	_tube(wood, _trail([Vector3(0.835, 0.785, 0.598), Vector3(0.856, 0.746, 0.600), Vector3(0.866, 0.702, 0.602), Vector3(0.861, 0.655, 0.604),
		Vector3(0.848, 0.630, 0.604), Vector3(0.852, 0.614, 0.604)]), [0.012, 0.0100, 0.0080, 0.0065, 0.0045, 0.002], 6, 0.2)
	_tube(wood, _trail([Vector3(0.835, 0.785, 0.604), Vector3(0.828, 0.735, 0.632), Vector3(0.826, 0.680, 0.640), Vector3(0.824, 0.640, 0.632)]),
		[0.011, 0.0085, 0.0065, 0.002], 6, 0.2)
	# The stub of a twig.
	_tube(wood, _trail([Vector3(0.860, 0.832, 0.588), Vector3(0.880, 0.818, 0.582), Vector3(0.888, 0.800, 0.580)]), [0.008, 0.006, 0.002], 5, 0.2)
	var bark := _paint(PLUM_WOOD, 0.14, 0.9)
	bark.albedo_texture = Mats.load_tex("p_bark_wood")
	bark.albedo_color = Color.WHITE.lerp(PLUM_WOOD, 0.35)
	_add_part(staff, "Shaft", wood, bark)

	# Leather round the grip, whipped with thread.
	var top := _spot(Vector2(0.876, 0.872), 0.581)
	var end := _spot(Vector2(0.905, 0.962), 0.562)
	var along := (end - top).normalized()
	var leather := Sculpt.new()
	_tube(leather, PackedVector3Array([top, top.lerp(end, 0.5), end]), [0.0165, 0.0175, 0.0165], 8, 0.04)
	_add_part(staff, "Grip", leather, _paint(LEATHER, 0.16, 0.85))
	var thread := Sculpt.new()
	for share: float in [0.02, 0.10, 0.95]:
		var at := top.lerp(end, share)
		_tube(thread, PackedVector3Array([at - along * 0.0012, at + along * 0.0012]), [0.0186, 0.0186], 8, 0.0)
	_add_part(staff, "Stitches", thread, _paint(THREAD, 0.18, 0.8))

	# Four fingers over the grip, the thumb along it and the back of the hand behind.
	var toward := (Vector3.BACK - along * along.dot(Vector3.BACK)).normalized()
	var aside := toward.cross(along)
	if aside.x < 0.0:
		aside = -aside
	var hand := Sculpt.new()
	for finger in 4:
		var at := top.lerp(end, 0.27 + finger * 0.175)
		var bend := PackedVector3Array()
		for k in 6:
			var angle := lerpf(-0.5, 3.0, k / 5.0)
			bend.append(at + (aside * cos(angle) + toward * sin(angle)) * 0.023)
		_tube(hand, bend, [0.0062, 0.0066, 0.0068, 0.0066, 0.006, 0.0042], 6, 0.0)
	var knuckles := top.lerp(end, 0.5) + aside * 0.026
	_tube(hand, PackedVector3Array([top.lerp(end, 0.22) + aside * 0.022, knuckles, top.lerp(end, 0.85) + aside * 0.034]), [0.010, 0.017, 0.018], 7, 0.05)
	_tube(hand, PackedVector3Array([knuckles + toward * 0.008, top.lerp(end, 0.2) + aside * 0.016 + toward * 0.016, top.lerp(end, 0.06) + aside * 0.004 + toward * 0.023]),
		[0.009, 0.0078, 0.005], 6, 0.0)
	_add_part(staff, "Hand", hand, _paint(GLOVE, 0.16, 0.85))

	var wrist := top.lerp(end, 0.72) + aside * 0.040
	var elbow := _spot(Vector2(1.06, 1.16), 0.48)
	var arm := (elbow - wrist).normalized()
	var sleeve := Sculpt.new()
	_tube(sleeve, PackedVector3Array([wrist, wrist + arm * 0.03, wrist + arm * 0.09, elbow]), [0.031, 0.034, 0.040, 0.050], 9, 0.06)
	_add_part(staff, "Cuff", sleeve, _paint(FELT, 0.16, 0.95))
	var trim := Sculpt.new()
	_tube(trim, PackedVector3Array([wrist - arm * 0.003, wrist + arm * 0.007]), [0.0345, 0.0355], 9, 0.0)
	_add_part(staff, "CuffTrim", trim, _paint(GOLD, 0.22, 0.55))

	_crystal_paint = _paint(ICE, 0.9, 0.2)
	var facets := Mats._load_png(Mats.FACET_TEXTURE)
	_crystal_paint.albedo_texture = facets
	_crystal_paint.emission_texture = facets
	_crystal_paint.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	crystal = _add_part(staff, "Crystal", WizardMesh.sculpt_crystal(0.021, 0.033), _crystal_paint)
	crystal.position = _spot(CRYSTAL_AT, STAFF_DEPTH)
	crystal.rotation = Vector3(0.0, 0.35, -0.10)
	_make_trace(shaft)


## Links of light down the side of the shaft that faces the eye, the grip's end first.
func _make_trace(shaft: PackedVector3Array) -> void:
	const LINKS := 26
	var link := BoxMesh.new()
	link.size = Vector3(0.0022, 0.0060, 0.0012)
	_trace_paint = _paint(EMERALD, 1.0, 0.5)
	link.material = _trace_paint
	var links := MultiMesh.new()
	links.transform_format = MultiMesh.TRANSFORM_3D
	links.mesh = link
	links.instance_count = LINKS
	links.visible_instance_count = 0
	# From just above the leather, where the fourth point lies, to the crown.
	for i in LINKS:
		var way := 3.0 * (1.0 - i / float(LINKS - 1))
		var k := mini(int(way), 2)
		var along := (shaft[k] - shaft[k + 1]).normalized()
		var out := (Vector3.BACK - along * along.dot(Vector3.BACK)).normalized()
		var side := along.cross(out)
		var jog := 0.0030 * (1.0 if i / 4 % 2 == 0 else -1.0)
		links.set_instance_transform(i, Transform3D(Basis(side, along, out), shaft[k].lerp(shaft[k + 1], way - k) + out * 0.0165 + side * jog))
	trace = MultiMeshInstance3D.new()
	trace.name = "RevealTrace"
	trace.multimesh = links
	trace.layers = VIEW_LAYER
	trace.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	staff.add_child(trace)


## Screen spots with a depth, as places before the camera.
static func _trail(spots: Array[Vector3]) -> PackedVector3Array:
	var trail := PackedVector3Array()
	for s in spots:
		trail.append(_spot(Vector2(s.x, s.y), s.z))
	return trail


static func _paint(color: Color, glow: float, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = rough
	m.metallic_specular = 0.25
	# A little light of its own keeps the frame readable in the dark of the glade.
	m.emission_enabled = true
	m.emission = color
	m.emission_energy_multiplier = glow
	m.use_z_clip_scale = true
	m.z_clip_scale = Z_CLIP
	return m


static func _add_part(parent: Node3D, title: String, shape: Sculpt, material: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = shape.to_mesh(material)
	if material is StandardMaterial3D:
		node.layers = VIEW_LAYER
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


# Shaping, for the view model and the arch

## A flat quad from two edges, a-b and c-d, turned to face `out`.
static func _quad(g: Sculpt, a: Vector3, b: Vector3, c: Vector3, d: Vector3, out: Vector3, uv := Rect2(0, 0, 1, 1)) -> void:
	var ua := uv.position
	var ub := Vector2(uv.end.x, uv.position.y)
	var uc := Vector2(uv.position.x, uv.end.y)
	var ud := uv.end
	if (c - a).cross(b - a).dot(out) + (b - d).cross(c - d).dot(out) >= 0.0:
		g.facet(a, b, c, ua, ub, uc)
		g.facet(d, c, b, ud, uc, ub)
	else:
		g.facet(a, c, b, ua, uc, ub)
		g.facet(d, b, c, ud, ub, uc)


## A closed tube along `path`, as thick at each point as `radii` says. `gnarl` roughens it
## by that share of the radius. The paint repeats every `tile` metres.
static func _tube(g: Sculpt, path: PackedVector3Array, radii: Array[float], sides: int, gnarl: float, tile := 0.25) -> void:
	var rings: Array[PackedVector3Array] = []
	var across := Vector3.ZERO
	for i in path.size():
		var along := (path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]).normalized()
		if i == 0:
			across = along.cross(Vector3.RIGHT if absf(along.x) < 0.8 else Vector3.UP)
		# Carried on from ring to ring, so the tube never twists.
		across = (across - along * along.dot(across)).normalized()
		var other := along.cross(across)
		var ring := PackedVector3Array()
		for k in sides:
			var rough := 1.0 + gnarl * sin(i * 12.9 + k * 78.2 + path.size() * 3.1)
			var angle := TAU * k / sides
			ring.append(path[i] + (across * cos(angle) + other * sin(angle)) * radii[i] * rough)
		rings.append(ring)
	var length := 0.0
	for i in path.size() - 1:
		var next := length + path[i].distance_to(path[i + 1])
		var girth := TAU * maxf(radii[i], radii[i + 1]) / tile
		for k in sides:
			var n := (k + 1) % sides
			var middle := (rings[i][k] + rings[i][n] + rings[i + 1][k] + rings[i + 1][n]) * 0.25
			_quad(g, rings[i][k], rings[i][n], rings[i + 1][k], rings[i + 1][n], middle - (path[i] + path[i + 1]) * 0.5,
				Rect2(girth * k / sides, length / tile, girth / sides, (next - length) / tile))
		length = next
	for tip: int in [0, path.size() - 1]:
		var out := path[tip] - path[1 if tip == 0 else tip - 1]
		for k in sides:
			var a := rings[tip][k]
			var b := rings[tip][(k + 1) % sides]
			if (b - path[tip]).cross(a - path[tip]).dot(out) < 0.0:
				var c := a
				a = b
				b = c
			g.facet(path[tip], a, b, Vector2.ZERO, Vector2(radii[tip] / tile, 0.0), Vector2(0.0, radii[tip] / tile))


# The arch

## Two stone footings gripped by roots, whose horns rise and lean in but never meet, and a
## crystal hanging in the gap. It stands across the way in from F3. Nothing here blocks.
func _make_landmark(world: World, ground: Callable) -> void:
	const AT := Vector2(-161.6, -160.9)
	const FACING := PI / 4.0
	const HALF := 2.4
	landmark = Node3D.new()
	landmark.name = "GladeThreshold"
	landmark.position = Vector3(AT.x, ground.call(AT.x, AT.y), AT.y)
	landmark.rotation.y = FACING
	add_child(landmark)
	var stone := Sculpt.new()
	var caps := Sculpt.new()
	var roots := Sculpt.new()
	var seams := Sculpt.new()
	for side: float in [-1.0, 1.0]:
		var foot := Vector3(side * HALF, 0.0, 0.0)
		foot.y = _ground_under(foot, ground)
		_tube(stone, _climb(foot, side, [Vector3(0.0, -0.5, 0.0), Vector3(0.0, 0.18, 0.0), Vector3(0.0, 0.30, 0.0), Vector3(0.02, 1.25, 0.0), Vector3(0.02, 1.36, 0.0)]),
			[0.74, 0.70, 0.56, 0.47, 0.38], 6, 0.05, 1.6)
		_tube(caps, _climb(foot, side, [Vector3(0.02, 1.34, 0.0), Vector3(0.02, 1.42, 0.0), Vector3(0.02, 1.56, 0.0), Vector3(0.02, 1.64, 0.0)]),
			[0.46, 0.54, 0.54, 0.44], 6, 0.02, 1.6)
		# The horn that leans in over the way, and the one that lets go outward.
		_tube(roots, _climb(foot, side, [Vector3(0.05, 1.50, 0.0), Vector3(0.16, 2.10, 0.04), Vector3(0.02, 2.75, -0.05), Vector3(-0.55, 3.35, 0.02),
			Vector3(-1.25, 3.72, 0.05), Vector3(-1.72, 4.10, 0.0), Vector3(-1.86, 4.72, -0.04)]), [0.34, 0.30, 0.27, 0.22, 0.17, 0.11, 0.02], 7, 0.14, 1.2)
		_tube(roots, _climb(foot, side, [Vector3(0.05, 2.55, -0.02), Vector3(0.42, 3.10, -0.08), Vector3(0.56, 3.72, 0.0), Vector3(0.36, 4.35, 0.06)]),
			[0.20, 0.16, 0.10, 0.02], 6, 0.16, 1.2)
		for grip: Array in [[0.55, 0.62], [2.20, 0.95], [3.75, 0.80], [5.20, 0.70]]:
			var out := Vector3(cos(grip[0]), 0.0, sin(grip[0]))
			var reach: float = grip[1]
			var toe := foot + Vector3(out.x * side, 0.0, out.z) * (0.62 + reach)
			var sink := _ground_under(toe, ground) - foot.y
			_tube(roots, _climb(foot, side, [Vector3(0.03, 1.62, 0.0) + out * 0.22, Vector3(0.0, 1.10, 0.0) + out * 0.56, Vector3(0.0, 0.42, 0.0) + out * 0.70,
				Vector3(0.0, 0.10 + sink * 0.5, 0.0) + out * (0.70 + reach * 0.45), Vector3(0.0, sink - 0.08, 0.0) + out * (0.62 + reach)]),
				[0.10, 0.12, 0.13, 0.10, 0.03], 5, 0.14, 1.2)
		# A seam up the face of each footing that the reveal wakes.
		for face: float in [-1.0, 1.0]:
			_tube(seams, _climb(foot, side, [Vector3(0.0, 0.36, 0.52 * face), Vector3(0.10, 0.62, 0.50 * face), Vector3(-0.06, 0.88, 0.48 * face), Vector3(0.02, 1.22, 0.45 * face)]),
				[0.022, 0.022, 0.022, 0.022], 4, 0.0, 1.0)
	for part: Array in [["Footings", stone, "PM_AmethystStone"], ["Caps", caps, "PM_TrimStone"], ["Roots", roots, "PM_DarkWood"],
			["Seams", seams, "PM_CircuitGlow"], ["Heart", WizardMesh.sculpt_crystal(0.17, 0.36), Mats.CRYSTAL]]:
		var paint := Mats.get_material(part[2])
		# The world feeds its materials the reveal and the clock.
		if not world.reveal_materials.has(paint):
			world.reveal_materials.append(paint)
		var node := _add_part(landmark, part[0], part[1], paint)
		if part[0] == "Heart":
			node.position = Vector3(0.0, 3.62, 0.0)
		if part[0] in ["Heart", "Seams"]:
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Points above a footing. +X leads away from the passage on either side.
static func _climb(foot: Vector3, side: float, points: Array[Vector3]) -> PackedVector3Array:
	var path := PackedVector3Array()
	for p in points:
		path.append(foot + Vector3(p.x * side, p.y, p.z))
	return path


## The ground below a spot by the arch, from the arch's own height.
func _ground_under(spot: Vector3, ground: Callable) -> float:
	var at := landmark.transform * spot
	return ground.call(at.x, at.z) - landmark.position.y
