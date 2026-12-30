extends SceneTree
## Captures the playable 1,600 m basin on the GPU, overlay and all: six 1920x1080 pictures from
## the hearth to Sector-Zero, and one from high above it all.
##
## Usage:
##   godot --path K:\Data\Code\T3code\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_phase8_world.gd
##
## Add `-- 03 05` to take only the shots whose names begin so. Nothing is saved to the
## expedition profile and the mouse is left alone. The land, the light and the overlay are as
## in play. Who has to be in a picture is called to a spot in it and told to stay there.

const Main := preload("res://cozy_lab/world_v8/world_v8_main.gd")
const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")

const SCENE := "res://cozy_lab/world_v8/world_v8_main.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/phase8"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TIMEOUT := 240.0
const SHADER_WARMUP := 12
const TICKS := 100

## `at` is where the wizard stands and `look` what they look at; `pitch` in degrees, up is
## positive. `cast` names who stands where, `light` which cold lantern is lit. `eye` and `target` put a camera in the sky instead.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_sanctuary_heart_plaza", "at": Vector2(60, 91), "look": Vector2(66, 60), "pitch": 1.0,
		"cast": {
			"wizard_herbalist_v4": Vector2(64.5, 85.0), "wizard_astromancer_v4": Vector2(56.0, 84.5),
			"npc_tailor_quartermaster_v4": Vector2(51.0, 76.0), "comp_wizard_cat_v4": Vector2(61.8, 86.8),
			"npc_alchemist_elder_v4": Vector2(53.5, 86.5),
		},
	},
	{"id": "02_citadel_approach_vista", "at": Vector2(80, -78), "look": Vector2(108, -106), "pitch": 14.0, "cast": {}},
	{
		"id": "03_emerald_fen_twilight", "at": Vector2(322, 129), "look": Vector2(640, 8), "pitch": 3.0,
		"cast": {"fauna_fen_glow_toad_v4": Vector2(329.5, 128.6)},
	},
	{
		"id": "04_goblin_hollow_camp", "at": Vector2(-391, -143), "look": Vector2(-392, -165), "pitch": 1.0,
		"cast": {"enemy_goblin_king_v4": Vector2(-388.6, -149.5)},
	},
	{
		"id": "05_sector_zero_rift", "at": Vector2(548, -482), "look": Vector2(594, -596), "pitch": 6.0,
		"cast": {"boss_hacker_avatar_v4": Vector2(557.5, -495)}, "light": Vector2(546, -501),
	},
	{
		"id": "06_basin_aerial_horizon", "at": Vector2(60, 91), "look": Vector2(66, 60), "pitch": 0.0, "cast": {},
		"eye": Vector3(38, 50, 168), "target": Vector3(112, 26, -60),
	},
]

var _watch := Watch.new()


## Collects every error and warning the engine reports.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


func _initialize() -> void:
	if DisplayServer.get_name() == "headless":
		print("FAIL  needs a GPU: run it without --headless")
		quit(1)
		return
	OS.add_logger(_watch)
	create_timer(TIMEOUT).timeout.connect(func() -> void:
		print("FAIL  capture timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var out_dir := ProjectSettings.globalize_path(OUT_DIR)
	DirAccess.make_dir_recursive_absolute(out_dir)

	# The game fills whatever viewport it is in. One of its own puts the overlay in the picture
	# at full size, whatever the window's.
	var stage := SubViewport.new()
	stage.size = CAPTURE_SIZE
	stage.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	stage.canvas_item_default_texture_filter = root.canvas_item_default_texture_filter
	root.add_child(stage)
	Main.persist_profile = false
	Main.grabs_mouse = false
	var main: Main = (load(SCENE) as PackedScene).instantiate()
	stage.add_child(main)
	main.set_physics_process(false)
	# Nobody gets hurt having their picture taken.
	main.creatures.on_player_hit_fn = Callable()
	main.set_style(Style.Style.STYLIZED_HD)
	for i in SHADER_WARMUP:
		main.step(DT)
		await process_frame

	print("Phase 8 world  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()])
	var only := OS.get_cmdline_user_args()
	for shot in SHOTS:
		if not only.is_empty() and not Array(only).any(func(start: String) -> bool: return shot.id.begins_with(start)):
			continue
		var sky := _pose(main, shot)
		var began := 0
		for i in TICKS:
			if i == TICKS - 60:
				began = Time.get_ticks_usec()
			main.step(DT)
			# The game takes its own camera back on every step.
			if sky != null:
				sky.current = true
			await process_frame
		var pace := (Time.get_ticks_usec() - began) / 60000.0
		await RenderingServer.frame_post_draw
		var picture := stage.get_texture().get_image()
		if picture.get_format() != Image.FORMAT_RGBA8:
			picture.convert(Image.FORMAT_RGBA8)
		_save(picture, out_dir.path_join(shot.id + ".png"))
		print("%-30s %dx%d  %.1f ms a frame, %d draw calls" % [shot.id, picture.get_width(), picture.get_height(), pace,
			int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))])
		if sky != null:
			sky.free()

	# Freed now, the sounds still playing have let go by the time the engine shuts down.
	stage.free()
	await create_timer(0.2).timeout
	OS.remove_logger(_watch)
	print("Saved captures to: " + out_dir)
	print("Engine errors/warnings: %d" % _watch.lines.size())
	for line in _watch.lines:
		print("  " + line)
	quit(0 if _watch.lines.is_empty() else 1)


## Sets the game up for a shot. Answers the camera in the sky, if the shot has one.
func _pose(main: Main, shot: Dictionary) -> Camera3D:
	main.camera_rig.set_mode(CameraRig.Mode.THIRD_PERSON_OTS, true)
	main.put_down(shot.at, Main._yaw_to(shot.at, shot.look))
	# The mouse is how a player would tilt the view.
	var tilt := deg_to_rad(shot.pitch) - main.camera_rig.orbit_pitch
	main.camera_rig.add_look_delta(Vector2(0.0, -tilt / CameraRig.MOUSE_TURN))
	for kind: String in shot.cast:
		_call_over(main, kind, shot.cast[kind])
	if shot.has("light"):
		main.ignite_around(Main._on_ground(shot.light), 3.0)
	for toast in main.hud.toasts:
		toast.queue_free()
	main.hud.toasts.clear()
	main.hud.visible = not shot.has("eye")
	if not shot.has("eye"):
		return null
	var sky := Camera3D.new()
	sky.far = Main.FAR
	sky.fov = 58.0
	main.world_viewport.add_child(sky)
	sky.look_at_from_position(shot.eye, shot.target)
	return sky


## Whoever lives here comes to `at`, turns to the wizard and stays. A stranger is brought in.
func _call_over(main: Main, kind: String, at: Vector2) -> void:
	var called: Main.Creatures.Creature = null
	for creature in main.creatures._awake:
		if creature.kind == kind:
			called = creature
			break
	if called == null:
		called = main.creatures.spawn(kind, Main._on_ground(at))
		print("  %s is a guest here" % kind)
	var way := main.player.ground_pos - Main._on_ground(at)
	called.position = Main._on_ground(at)
	called.home = at
	called.yaw = atan2(way.x, way.z)
	called.rotation.y = called.yaw
	called.sight = 0.0
	called.state = Main.Creatures.State.REST
	called.state_t = 1000.0


func _save(picture: Image, path: String) -> void:
	var error := picture.save_png(path)
	if error != OK:
		push_error("Could not save %s: %s" % [path, error_string(error)])
