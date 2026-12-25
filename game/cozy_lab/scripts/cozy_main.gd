extends Node
## The cozy lab, playable: four pockets of one island and the valley beyond, seen as a
## diorama, over the wizard's shoulder or through their eyes, in three art styles. The world
## is drawn in its own viewport, so it can run at a lower resolution while the overlay stays
## sharp.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Horizon := preload("res://cozy_lab/scripts/cozy_horizon.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const Hud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const REVEAL_TIME := 0.9
const BURST_GLYPHS := 10
## In first person glyphs leave the staff this far ahead, or they would fill the view.
const BURST_AHEAD := 1.2

# The valley runs further out than the rig and the styles reckon with on their own.
const PERSPECTIVE_FAR := 450.0
const DIORAMA_FAR := 360.0
## For each style: thin enough for the town and the far citadel to show.
const FOG_DENSITY: Array[float] = [0.0030, 0.0032, 0.0034]

var regions: Regions
var horizon: Horizon
var camera_rig: CameraRig
var player: Player
var creatures: Creatures
var ascii: AsciiFx
var style: Style
var hud: Hud
var bolts_root: Node3D
var bolts: Array[Bolt] = []         ## in flight or bursting
var reveal := 0.0                   ## 0 fantasy, 1 circuit
var reveal_target := 0.0
var sky_clock := 0.0

var _reveal_time := 0.0
var _cast_queued := false
var _click_spent := false           ## the held click only took the mouse back

@onready var world_view: SubViewportContainer = $WorldView
@onready var world_viewport: SubViewport = $WorldView/WorldViewport
@onready var moon: DirectionalLight3D = $WorldView/WorldViewport/Moon
@onready var environment: Environment = $WorldView/WorldViewport/WorldEnvironment.environment
@onready var sky_paint: ShaderMaterial = environment.sky.sky_material


func _ready() -> void:
	# The regions come first: they shape the ground that everything else stands on.
	regions = Regions.new()
	world_viewport.add_child(regions)
	regions.build()
	horizon = Horizon.new()
	world_viewport.add_child(horizon)
	horizon.build()

	var start := Layout.REGIONS[0]
	camera_rig = CameraRig.new()
	world_viewport.add_child(camera_rig)
	camera_rig.setup(Layout.get_ground_height, regions.is_solid_bolt_obstacle)
	camera_rig.persp_camera.far = PERSPECTIVE_FAR
	camera_rig.iso_camera.far = DIORAMA_FAR
	player = Player.new()
	world_viewport.add_child(player)
	player.camera_rig = camera_rig
	player.setup(start.warp_pos, start.warp_yaw, Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	camera_rig.jump_to(player.visual_position(), start.warp_yaw)

	bolts_root = Node3D.new()
	bolts_root.name = "Bolts"
	world_viewport.add_child(bolts_root)
	creatures = Creatures.new()
	world_viewport.add_child(creatures)
	creatures.setup(Layout.get_ground_height, Layout.is_walkable, regions.is_blocked)
	camera_rig.target_3d_fn = creatures.is_creature_at
	ascii = AsciiFx.new()
	world_viewport.add_child(ascii)
	ascii.setup(Layout.get_ground_height, {"chests": regions.chests})

	style = Style.new()
	hud = Hud.new()
	add_child(hud)
	get_viewport().size_changed.connect(_fit_window)
	set_style(Style.Style.HYBRID)
	_apply_reveal()
	_arrive()


func _physics_process(dt: float) -> void:
	var move := Vector2(_held(KEY_D, KEY_RIGHT) - _held(KEY_A, KEY_LEFT), _held(KEY_S, KEY_DOWN) - _held(KEY_W, KEY_UP))
	var left := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	var right := Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	_click_spent = _click_spent and left
	if _click_spent or _is_mouse_away():
		left = false
		right = false
	var aim := pointer_to_world()
	var cast := _held(KEY_Z, KEY_SPACE) > 0.0
	var aims := right
	if _is_click_to_move():
		cast = cast or right
		if left:
			player.set_move_target(aim)
	else:
		cast = cast or left
		# In the diorama a held cast keeps facing the cursor too.
		aims = right or (left and not _is_perspective())
	camera_rig.steer_look = _held(KEY_E, KEY_E) - _held(KEY_Q, KEY_Q)
	step(dt, move, Input.is_physical_key_pressed(KEY_SHIFT), aim, cast, aims)


static func _held(a: Key, b: Key) -> float:
	return float(Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b))


## One tick of everything. `move_input` is screen relative: +x right, +y down.
## `cursor_override` is the spot in the world under the cursor; without one it is the mouse's.
## Only the diorama uses it: the other views aim down their middle. `aim_hold` keeps the
## wizard facing the aim, and tightens the view over the shoulder.
## Returns what CozyPlayer.step_player() does.
func step(dt: float, move_input := Vector2.ZERO, sprint := false, cursor_override: Variant = null,
		cast_pressed := false, aim_hold := false) -> Dictionary:
	_step_bolts(dt)

	var aim: Vector3 = pointer_to_world() if cursor_override == null or _is_perspective() else cursor_override
	var way := camera_rig.world_move_from_input(move_input)
	var shot := player.step_player(dt, way, sprint, aim, cast_pressed or _cast_queued, camera_rig.mode, aim_hold)
	if shot.fired:
		_cast_queued = false
		_cast(shot.origin, shot.dir)
	camera_rig.set_aim_hold(aim_hold)
	camera_rig.step(dt, player.visual_position(), player.sprinting, player.velocity.length(), shot.fired)
	# A switch to or from the diorama changes cameras partway through.
	style.attach_camera(camera_rig.active_camera())

	_stream(dt)
	creatures.step(dt, player.ground_pos)
	if _reveal_time != reveal_target:
		_reveal_time = move_toward(_reveal_time, reveal_target, dt / REVEAL_TIME)
		reveal = smoothstep(0.0, 1.0, _reveal_time)
		_apply_reveal()

	regions.step(dt)
	horizon.step(dt)
	ascii.step(dt, camera_rig.active_camera().global_position)
	_refresh_hud(dt)
	sky_clock += dt
	RenderingServer.global_shader_parameter_set("sky_clock", sky_clock)
	return shot


func _cast(origin: Vector3, dir: Vector3) -> void:
	var bolt := Bolt.new()
	bolts_root.add_child(bolt)
	bolt.setup(origin, dir, _stops_bolt, reveal)
	bolts.append(bolt)
	var ahead := BURST_AHEAD if camera_rig.mode == CameraRig.Mode.FIRST_PERSON else 0.0
	ascii.spawn_spell_burst(origin + dir * ahead, BURST_GLYPHS)


func _step_bolts(dt: float) -> void:
	for i in range(bolts.size() - 1, -1, -1):
		var bolt := bolts[i]
		var was_flying := not bolt.bursting
		bolt.step(dt)
		if was_flying and bolt.bursting:
			ascii.spawn_spell_burst(bolt.position, BURST_GLYPHS)
		if bolt.is_finished():
			bolt.queue_free()
			bolts.remove_at(i)


## Walls stop bolts, and so do the creatures they hit.
func _stops_bolt(pos: Vector3) -> bool:
	return regions.is_solid_bolt_obstacle(pos) or creatures.check_bolt_hit(pos)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if camera_rig.wants_mouse_capture():
			camera_rig.add_look_delta(event.screen_relative)
		return
	if not (event is InputEventKey or event is InputEventMouseButton) or not event.pressed or event.is_echo():
		return
	if event is InputEventMouseButton:
		_click(event)
		return
	match event.physical_keycode:
		KEY_Z, KEY_SPACE:
			# Kept until it fires, so a quick tap between ticks or mid-cooldown still counts.
			_cast_queued = true
		KEY_C:
			camera_rig.release_mouse(false)
			camera_rig.cycle_primary_mode()
		KEY_P:
			camera_rig.release_mouse(false)
			camera_rig.toggle_first_person()
		KEY_V:
			set_style((style.style + 1) % Style.STYLE_KEYS.size())
		KEY_G:
			ascii.cycle_mode()
		KEY_X:
			if camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS:
				camera_rig.toggle_shoulder()
		KEY_M:
			if not _is_perspective():
				_cast_queued = false
				player.toggle_control_mode()
		KEY_Q, KEY_E:
			# Turns the diorama. In the other views the held key looks round instead.
			camera_rig.rotate_iso_step(-1 if event.physical_keycode == KEY_Q else 1)
		KEY_1, KEY_2, KEY_3:
			if not _is_perspective():
				camera_rig.set_iso_zoom(event.physical_keycode - KEY_1)
		KEY_T:
			player.cycle_pose_rate()
		KEY_H:
			hud.toggle_panel()
		KEY_TAB:
			toggle_reveal()
		KEY_F1, KEY_F2, KEY_F3, KEY_F4:
			warp_to(event.physical_keycode - KEY_F1)
		KEY_F11:
			toggle_fullscreen()
		KEY_R:
			reset_lab()
		KEY_ESCAPE:
			_back_out()
		_:
			return
	get_viewport().set_input_as_handled()


## Quick clicks between ticks. _physics_process() sees to buttons that stay down.
func _click(event: InputEventMouseButton) -> void:
	var walks := _is_click_to_move()
	if _is_mouse_away():
		if event.button_index != MOUSE_BUTTON_LEFT:
			return
		camera_rig.release_mouse(false)
		_click_spent = true
	elif event.button_index == MOUSE_BUTTON_LEFT and walks:
		player.set_move_target(_aim_at(event.position))
	elif event.button_index == (MOUSE_BUTTON_RIGHT if walks else MOUSE_BUTTON_LEFT):
		_cast_queued = true
	else:
		return
	get_viewport().set_input_as_handled()


## Leaves first person, or lets go of the mouse, or else ends the game.
func _back_out() -> void:
	if camera_rig.mode == CameraRig.Mode.FIRST_PERSON:
		camera_rig.release_mouse(false)
		camera_rig.toggle_first_person()
	elif camera_rig.wants_mouse_capture():
		camera_rig.release_mouse(true)
	else:
		get_tree().quit()


func _is_perspective() -> bool:
	return camera_rig.mode != CameraRig.Mode.DIORAMA_25D


## Whether a view that steers by the mouse has let go of it.
func _is_mouse_away() -> bool:
	return _is_perspective() and camera_rig.mouse_released


func _is_click_to_move() -> bool:
	return player.control_mode == Player.CLICK_TO_MOVE and not _is_perspective()


# Getting about

## Takes the wizard to one of CozyLayout.REGIONS.
func warp_to(index: int) -> void:
	var region := Layout.REGIONS[index]
	_cast_queued = false
	player.teleport_to(region.warp_pos, region.warp_yaw)
	camera_rig.jump_to(player.visual_position(), region.warp_yaw)
	_arrive()


## Back to the overlook, the opening view and the fantasy. The art style, the ASCII, the
## control scheme and the pose rate stay as set.
func reset_lab() -> void:
	for bolt in bolts:
		bolt.queue_free()
	bolts.clear()
	reveal_target = 0.0
	_reveal_time = 0.0
	reveal = 0.0
	_apply_reveal()
	creatures.reset()
	camera_rig.release_mouse(false)
	camera_rig.set_aim_hold(false)
	camera_rig.set_mode(CameraRig.Mode.DIORAMA_25D, true)
	if camera_rig.shoulder < 0.0:
		camera_rig.toggle_shoulder()
	camera_rig.set_iso_zoom(CameraRig.DEFAULT_ZOOM)
	# Back to north the short way round.
	var quarters := camera_rig.yaw_index
	for i in (1 if quarters == 3 else quarters):
		camera_rig.rotate_iso_step(1 if quarters == 3 else -1)
	warp_to(0)


## Wakes the land around the wizard at once, so nothing is missing on the first frame.
func _arrive() -> void:
	_stream(0.0)
	regions.step(0.0)
	style.attach_camera(camera_rig.active_camera())
	_refresh_hud(0.0)


## Keeps the pocket the wizard is in and its neighbours awake, with all that lives there.
func _stream(dt: float) -> void:
	regions.update_streaming(player.visual_position(), dt)
	var awake: Array[String] = regions.get_region_status().active_ids
	creatures.set_active_regions(awake)
	ascii.set_active_regions(awake)


func _refresh_hud(dt: float) -> void:
	var status := regions.get_region_status()
	hud.set_perspective(camera_rig.mode)
	hud.set_style(style.style)
	hud.set_ascii(ascii.mode)
	hud.set_aiming(camera_rig.aim_hold and camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS)
	hud.set_region(status.current_name, "%d / %d Regions Loaded" % [status.active, status.total])
	hud.step(dt)


# The reveal

func toggle_reveal() -> void:
	reveal_target = 1.0 - reveal_target


func _apply_reveal() -> void:
	regions.set_reveal(reveal)
	horizon.set_reveal(reveal)
	player.set_reveal(reveal)
	camera_rig.set_reveal(reveal)
	creatures.set_reveal(reveal)
	ascii.set_reveal(reveal)
	for bolt in bolts:
		bolt.set_reveal(reveal)
	style.set_reveal(reveal)
	hud.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)


# The view

## Switches to one of CozyStyle.Style.
func set_style(index: int) -> void:
	style.style = index as Style.Style
	regions.set_style_mode(Style.STYLE_KEYS[index])
	_fit_window()


func _fit_window() -> void:
	fit_view(Vector2i(get_viewport().get_visible_rect().size))


## Applies the art style to a window of this size.
func fit_view(window: Vector2i) -> void:
	style.apply(style.style, window, world_viewport, world_view, camera_rig.active_camera(), environment, moon, reveal)
	environment.fog_density = FOG_DENSITY[style.style]


func toggle_fullscreen() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)


## What the mouse is on: the ground under it, or what the middle of the view rests on.
func pointer_to_world() -> Vector3:
	return _aim_at(get_viewport().get_mouse_position())


func _aim_at(window_pos: Vector2) -> Vector3:
	return camera_rig.compute_aim_world(style.window_to_world_viewport(window_pos, world_view, world_viewport), player.ground_pos.y)
