extends Node
## The province, playable: terrain, water, everything built on it, the wizard, the camera
## and the overlay, tied together by one loop. The world is drawn in its own viewport, so
## it can run at a lower resolution while the overlay stays sharp.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Data := preload("res://province/scripts/province_data.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Water := preload("res://province/scripts/province_water.gd")
const World := preload("res://province/scripts/province_world.gd")
const Player := preload("res://province/scripts/province_player.gd")
const ProvinceCamera := preload("res://province/scripts/province_camera.gd")
const Skeletons := preload("res://province/scripts/province_skeletons.gd")
const Goblins := preload("res://province/scripts/province_goblins.gd")
const Ambience := preload("res://province/scripts/province_ambience.gd")
const FirstPerson := preload("res://province/scripts/province_fp_rig.gd")
const Hud := preload("res://province/scripts/province_hud.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const RESOLUTION_NAMES: Array[String] = ["Native", "960x540", "640x360", "480x270"]
## Zero stands for the window's own size.
const RESOLUTIONS: Array[Vector2i] = [Vector2i.ZERO, Vector2i(960, 540), Vector2i(640, 360), Vector2i(480, 270)]

const REVEAL_TIME := 0.9
const AMBIENT := Color("2d2252")
const AMBIENT_REVEALED := Color("122b22")
const FOG := Color("181038")
const FOG_REVEALED := Color("071d16")
const MOONLIGHT := Color("c8d4ff")
const MOONLIGHT_REVEALED := Color("96f0d0")

var terrain: Terrain
var water: Water
var world: World
var player: Player
var iso_camera: ProvinceCamera
var skeletons: Skeletons
var goblins: Goblins
var ambience: Ambience
var fp_rig: FirstPerson
var hud: Hud
var bolts_root: Node3D
var bolts: Array[Bolt] = []         ## in flight or bursting
var reveal := 0.0                   ## 0 fantasy, 1 circuit
var reveal_target := 0.0
var resolution_index := 0
var sky_clock := 0.0
var visual_preset := "cozy_lush"

var _ambient_base := AMBIENT
var _fog_base := FOG
var _reveal_time := 0.0
var _cast_queued := false

@onready var world_view: SubViewportContainer = $WorldView
@onready var world_viewport: SubViewport = $WorldView/WorldViewport
@onready var moon: DirectionalLight3D = $WorldView/WorldViewport/Moon
@onready var environment: Environment = $WorldView/WorldViewport/WorldEnvironment.environment
@onready var sky_paint: ShaderMaterial = environment.sky.sky_material


func _ready() -> void:
	get_viewport().size_changed.connect(_fit_view)
	_fit_view()

	terrain = Terrain.new()
	world_viewport.add_child(terrain)
	terrain.build()
	water = Water.new()
	world_viewport.add_child(water)
	water.build()
	world = World.new()
	world_viewport.add_child(world)
	world.build(terrain)

	player = Player.new()
	world_viewport.add_child(player)
	player.obstacle_fn = world.is_blocked
	player.deck_fn = world.deck_height_at
	player.setup(terrain, Data.WARPS[0].pos, Data.WARPS[0].yaw, Data.BRIDGES)
	iso_camera = ProvinceCamera.new()
	world_viewport.add_child(iso_camera)
	iso_camera.jump_to(player.visual_position())
	bolts_root = Node3D.new()
	bolts_root.name = "Bolts"
	world_viewport.add_child(bolts_root)
	skeletons = Skeletons.new()
	world_viewport.add_child(skeletons)
	skeletons.setup(world, player.ground_height)
	goblins = Goblins.new()
	world_viewport.add_child(goblins)
	goblins.setup(world, player.ground_height)
	ambience = Ambience.new()
	world_viewport.add_child(ambience)
	ambience.setup(terrain)
	fp_rig = FirstPerson.new()
	world_viewport.add_child(fp_rig)
	fp_rig.setup(world, player, iso_camera.camera, world.is_solid_bolt_obstacle)

	hud = Hud.new()
	add_child(hud)
	hud.setup(terrain)
	hud.set_resolution_name(RESOLUTION_NAMES[resolution_index])
	apply_visual_preset(visual_preset)
	_apply_reveal()
	_arrive()


func _physics_process(dt: float) -> void:
	var move := Vector2(_held(KEY_D, KEY_RIGHT) - _held(KEY_A, KEY_LEFT), _held(KEY_S, KEY_DOWN) - _held(KEY_W, KEY_UP))
	var left := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	var right := Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	var aim := pointer_to_world()
	var cast := _held(KEY_Z, KEY_SPACE) > 0.0
	fp_rig.steer = _held(KEY_E, KEY_E) - _held(KEY_Q, KEY_Q)
	if fp_rig.is_active():
		cast = cast or left
		player.aim_active = false
	elif player.control_mode == Player.CLICK_TO_MOVE:
		cast = cast or right
		player.aim_active = right
		if left:
			player.set_move_target(aim)
	else:
		cast = cast or left
		player.aim_active = left or right
	step(dt, move, Input.is_physical_key_pressed(KEY_SHIFT), aim, cast)


static func _held(a: Key, b: Key) -> float:
	return float(Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b))


## One tick of everything. `move_input` is screen relative: +x right, +y down.
## `aim_override` is a spot in the world; without one the wizard aims at the mouse. In first
## person both follow the view instead: input is relative to it, and bolts go to its centre.
## Returns what ProvincePlayer.step_player() does.
func step(dt: float, move_input := Vector2.ZERO, sprint := false, aim_override: Variant = null, cast_pressed := false) -> Dictionary:
	for i in range(bolts.size() - 1, -1, -1):
		bolts[i].step(dt)
		if bolts[i].is_finished():
			bolts[i].queue_free()
			bolts.remove_at(i)

	var aim: Vector3 = pointer_to_world() if aim_override == null else aim_override
	if fp_rig.is_active():
		aim = fp_rig.aim_ahead()
	var way := fp_rig.world_move(move_input, iso_camera.world_move_from_input(move_input))
	var shot := player.step_player(dt, way, sprint, aim, cast_pressed or _cast_queued)
	fp_rig.step(dt, player)
	if shot.fired:
		_cast_queued = false
		if fp_rig.is_active():
			shot.merge(fp_rig.fire(skeletons.is_guard_at), true)
		var bolt := Bolt.new()
		bolts_root.add_child(bolt)
		bolt.setup(shot.origin, shot.dir, _stops_bolt, reveal)
		bolts.append(bolt)
	skeletons.step(dt, player.ground_pos, player.is_walkable)
	goblins.step(dt, player.ground_pos, player.is_walkable)

	if _reveal_time != reveal_target:
		_reveal_time = move_toward(_reveal_time, reveal_target, dt / REVEAL_TIME)
		reveal = smoothstep(0.0, 1.0, _reveal_time)
		_apply_reveal()

	iso_camera.contextual_explore_size = _contextual_zoom_for(player.visual_position())
	iso_camera.follow_target(player.visual_position(), dt)
	_stream(dt)
	terrain.step(dt)
	water.step(dt)
	world.step(dt)
	ambience.step(dt, player.visual_position(), fp_rig.blend)
	hud.set_fp_state(fp_rig.blend, fp_rig.in_zone)
	hud.refresh(dt, player, iso_camera, terrain)
	sky_clock += dt
	RenderingServer.global_shader_parameter_set("sky_clock", sky_clock)
	return shot


## Walls stop bolts, and so do the guards and goblins they hit.
func _stops_bolt(pos: Vector3) -> bool:
	return world.is_solid_bolt_obstacle(pos) or skeletons.check_bolt_hit(pos) or goblins.check_bolt_hit(pos)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		var held: bool = event.button_mask & MOUSE_BUTTON_MASK_RIGHT != 0
		if fp_rig.want and (held or Input.mouse_mode == Input.MOUSE_MODE_CAPTURED):
			fp_rig.look(event.screen_relative)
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
		KEY_M:
			_cast_queued = false
			player.toggle_control_mode()
		KEY_TAB:
			toggle_reveal()
		KEY_P:
			fp_rig.toggle()
		KEY_Q, KEY_E:
			var side := -1 if event.physical_keycode == KEY_Q else 1
			if fp_rig.is_active():
				fp_rig.turn(side)
			else:
				iso_camera.rotate_step(side)
		KEY_1, KEY_2, KEY_3:
			iso_camera.set_zoom_preset(event.physical_keycode - KEY_1)
		KEY_T:
			player.cycle_pose_rate()
		KEY_H:
			hud.toggle_panel()
		KEY_V:
			cycle_resolution()
		KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5, KEY_F6:
			warp_to(event.physical_keycode - KEY_F1)
		KEY_F11:
			toggle_fullscreen()
		KEY_R:
			reset_province()
		KEY_ESCAPE:
			# In first person the first press only gives the mouse back.
			if fp_rig.want:
				fp_rig.toggle()
			else:
				get_tree().quit()
		_:
			return
	get_viewport().set_input_as_handled()


## Quick clicks between ticks. _physics_process() sees to buttons that stay down.
func _click(event: InputEventMouseButton) -> void:
	var walks := player.control_mode == Player.CLICK_TO_MOVE and not fp_rig.is_active()
	if event.button_index == MOUSE_BUTTON_LEFT and walks:
		player.set_move_target(_ground_at(event.position))
	elif event.button_index == (MOUSE_BUTTON_RIGHT if walks else MOUSE_BUTTON_LEFT):
		_cast_queued = true
	else:
		return
	get_viewport().set_input_as_handled()


# Getting about

## Takes the wizard to one of ProvinceData.WARPS.
func warp_to(index: int) -> void:
	var warp := Data.WARPS[index]
	_cast_queued = false
	player.teleport_to(warp.pos, warp.yaw)
	iso_camera.contextual_explore_size = _contextual_zoom_for(player.visual_position())
	iso_camera.jump_to(player.visual_position())
	fp_rig.land(player)
	_arrive()


## Back to the overlook, the opening view and the fantasy. The control scheme, pose rate
## and resolution stay as set.
func reset_province() -> void:
	for bolt in bolts:
		bolt.queue_free()
	bolts.clear()
	reveal_target = 0.0
	_reveal_time = 0.0
	reveal = 0.0
	_apply_reveal()
	skeletons.reset()
	goblins.reset()
	fp_rig.snap_to_iso(player)
	iso_camera.reset_view()
	warp_to(0)


## Cozy 13.8 m diorama framing inside enclosed West Bank pockets, smoothly opening back
## to 18.0 m on bridges, Citadel courtyards and East Bank vistas (Compression & Release).
static func _contextual_zoom_for(at: Vector3) -> float:
	if at.x <= -72.0:
		return 13.8
	if at.x >= -45.0:
		return 18.0
	var t := clampf((-45.0 - at.x) / 27.0, 0.0, 1.0)
	return lerpf(18.0, 13.8, smoothstep(0.0, 1.0, t))


## Wakes the land around the wizard at once, so nothing is missing on the first frame.
func _arrive() -> void:
	_stream(0.0)
	ambience.step(0.0, player.visual_position(), fp_rig.blend)
	hud.set_fp_state(fp_rig.blend, fp_rig.in_zone)
	hud.refresh(0.0, player, iso_camera, terrain)


func _stream(dt: float) -> void:
	var at := player.visual_position()
	terrain.update_streaming(at)
	water.update_streaming(at)
	world.update_streaming(at, dt)
	skeletons.update_streaming(at)
	goblins.update_streaming(at)


## Applies one of the measured visual presets ("baseline", "crisp_clean", "cozy_lush").
func apply_visual_preset(preset_name: String) -> void:
	visual_preset = preset_name
	match preset_name:
		"crisp_clean":
			world.set_west_density_mode("clean")
			_ambient_base = Color("261c4a")
			_fog_base = Color("150d33")
			environment.ambient_light_energy = 0.62
			environment.fog_density = 0.0034
			environment.glow_intensity = 0.45
			environment.glow_bloom = 0.14
			environment.glow_hdr_threshold = 1.00
			moon.light_energy = 1.15
		"cozy_lush":
			world.set_west_density_mode("lush")
			_ambient_base = Color("1e143b")
			_fog_base = Color("0f0826")
			environment.ambient_light_energy = 0.52
			environment.fog_density = 0.0048
			environment.glow_intensity = 0.54
			environment.glow_bloom = 0.17
			environment.glow_hdr_threshold = 0.94
			moon.light_energy = 0.96
		_:
			world.set_west_density_mode("lush")
			_ambient_base = AMBIENT
			_fog_base = FOG
			environment.ambient_light_energy = 0.72
			environment.fog_density = 0.0026
			environment.glow_intensity = 0.42
			environment.glow_bloom = 0.12
			environment.glow_hdr_threshold = 1.05
			moon.light_energy = 1.35
	_apply_reveal()


# The reveal

func toggle_reveal() -> void:
	reveal_target = 1.0 - reveal_target


func _apply_reveal() -> void:
	terrain.set_reveal(reveal)
	water.set_reveal(reveal)
	world.set_reveal(reveal)
	player.set_reveal(reveal)
	skeletons.set_reveal(reveal)
	goblins.set_reveal(reveal)
	ambience.set_reveal(reveal)
	fp_rig.set_reveal(reveal)
	for bolt in bolts:
		bolt.set_reveal(reveal)
	hud.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)
	environment.ambient_light_color = _ambient_base.lerp(AMBIENT_REVEALED, reveal)
	environment.fog_light_color = _fog_base.lerp(FOG_REVEALED, reveal)
	moon.light_color = MOONLIGHT.lerp(MOONLIGHT_REVEALED, reveal)


# The view

func cycle_resolution() -> void:
	resolution_index = (resolution_index + 1) % RESOLUTIONS.size()
	_fit_view()
	hud.set_resolution_name(RESOLUTION_NAMES[resolution_index])


func toggle_fullscreen() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)


## Native fills the window pixel for pixel. The other presets are scaled up to fit it, with
## hard pixels, and centred.
func _fit_view() -> void:
	var window := Vector2i(get_viewport().get_visible_rect().size)
	var preset := RESOLUTIONS[resolution_index]
	var native := preset == Vector2i.ZERO
	var size := window if native else preset
	world_viewport.size = size
	world_viewport.msaa_3d = Viewport.MSAA_2X if native else Viewport.MSAA_DISABLED
	world_view.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR if native else CanvasItem.TEXTURE_FILTER_NEAREST
	# The container grows with its viewport but does not shrink with it.
	world_view.size = size
	var fit := 1.0 if native else minf(float(window.x) / size.x, float(window.y) / size.y)
	world_view.scale = Vector2(fit, fit)
	world_view.position = ((Vector2(window) - Vector2(size) * fit) * 0.5).floor()


## From window pixels to the world viewport's own, kept inside it.
func window_to_world_viewport(window_pos: Vector2) -> Vector2:
	return ((window_pos - world_view.position) / world_view.scale).clamp(Vector2.ZERO, Vector2(world_viewport.size))


## The ground under the mouse.
func pointer_to_world() -> Vector3:
	return _ground_at(get_viewport().get_mouse_position())


func _ground_at(window_pos: Vector2) -> Vector3:
	return iso_camera.screen_to_world(window_to_world_viewport(window_pos), player.ground_pos.y, player.ground_height)
