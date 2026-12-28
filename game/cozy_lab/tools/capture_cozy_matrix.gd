extends SceneTree
## Captures the cozy lab on the GPU: nine 1920x1080 views across its cameras, art styles and
## ASCII modes, a 3x3 contact sheet and frame times.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_cozy_matrix.gd
##
## verify_cozy_lab.gd plays the same shots without a window and checks what is in frame.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/matrix"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TILE_SIZE := Vector2i(640, 360)
const TIMEOUT := 180.0
const SHADER_WARMUP := 12

## Ticks from posing a shot to its picture. The last ones are timed.
const TICKS := 90
const MEASURED := 24
## A wizard on the move walks this many of the last ticks.
const WALK_TICKS := 24

const DIORAMA := CameraRig.Mode.DIORAMA_25D
const SHOULDER := CameraRig.Mode.THIRD_PERSON_OTS
const EYES := CameraRig.Mode.FIRST_PERSON
const SUBTLE := AsciiFx.AsciiMode.SUBTLE
const VIBRANT := AsciiFx.AsciiMode.VIBRANT

## `at` is where the wizard stands in the picture. `yaw` and `pitch` are where the view looks,
## in degrees; the diorama only turns the wizard, and itself by `turn` quarters. `casts` are
## ticks left when a bolt goes off. `shows` are spots that have to be in the picture.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_25d_diorama_bridge", "mode": DIORAMA, "style": Style.Style.HYBRID, "ascii": SUBTLE, "zoom": 2,
		"at": Vector2(4.4, 2.7), "yaw": -28.0, "pitch": 0.0, "walks": true, "reveal": false, "casts": [],
		"shows": {"bridge": Vector3(4.383, 1.6, 2.711), "terrace": Vector3(8.0, 2.0, -9.0)},
	},
	{
		"id": "02_ots_arc_raiders_citadel", "mode": SHOULDER, "style": Style.Style.HYBRID, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(3.3, 4.8), "yaw": -29.0, "pitch": 10.0, "walks": true, "reveal": false, "casts": [],
		"shows": {"gatehouse": Vector3(11.3, 6.5, -12.3), "keep": Vector3(18.6, 20.0, -16.0)},
	},
	{
		"id": "03_fp_root_hollow_goblins", "mode": EYES, "style": Style.Style.HYBRID, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(-6.8, -2.6), "yaw": 25.0, "pitch": -5.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"goblin": Vector3(-8.5, 1.6, -6.5), "chest": Vector3(-7.6, 1.5, -6.1), "bark seam": Vector3(-14.4, 3.0, -12.4)},
	},
	{
		"id": "04_style_refined_pixel", "mode": SHOULDER, "style": Style.Style.REFINED_PIXEL, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(-6.0, 10.6), "yaw": 90.0, "pitch": -2.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"halo": Vector3(-13.6, 2.2, 14.2), "shack": Vector3(-14.9, 2.0, 6.5)},
	},
	{
		"id": "05_style_hybrid", "mode": SHOULDER, "style": Style.Style.HYBRID, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(-6.0, 10.6), "yaw": 90.0, "pitch": -2.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"halo": Vector3(-13.6, 2.2, 14.2), "shack": Vector3(-14.9, 2.0, 6.5)},
	},
	{
		"id": "06_style_stylized_hd", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(-6.0, 10.6), "yaw": 90.0, "pitch": -2.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"halo": Vector3(-13.6, 2.2, 14.2), "shack": Vector3(-14.9, 2.0, 6.5)},
	},
	{
		"id": "07_citadel_valley_vista_ots", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(10.25, -4.2), "yaw": -136.4, "pitch": -9.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"lake": Vector3(74.0, -8.0, 78.0), "town": Vector3(100.0, 2.0, 106.0)},
	},
	{
		"id": "08_ascii_vibrant_waystone", "mode": DIORAMA, "style": Style.Style.HYBRID, "ascii": VIBRANT, "zoom": 1, "turn": 1,
		"at": Vector2(-10.3, 10.8), "yaw": 135.0, "pitch": 0.0, "walks": false, "reveal": false, "casts": [],
		"shows": {"halo": Vector3(-13.6, 1.9, 14.2), "chest": Vector3(-7.1, 0.8, 7.9), "shack": Vector3(-14.9, 2.0, 6.5)},
	},
	{
		"id": "09_tab_circuit_reveal", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "ascii": SUBTLE, "zoom": 1,
		"at": Vector2(3.3, 4.8), "yaw": -29.0, "pitch": 10.0, "walks": false, "reveal": true, "casts": [68, 16],
		"shows": {"gatehouse": Vector3(11.3, 6.5, -12.3), "keep": Vector3(18.6, 20.0, -16.0)},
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
	# Otherwise the frame times are the monitor's.
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)

	var main: Main = (load(SCENE) as PackedScene).instantiate()
	root.add_child(main)
	main.set_physics_process(false)
	main.hud.visible = false
	for i in SHADER_WARMUP:
		main.step(DT)
		await process_frame

	var report: Array[String] = [
		"Cozy Lab GPU capture  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()],
		"World drawn at 640x360 (Refined Pixel), 960x540 (Hybrid) or 1920x1080 (Stylized HD)",
		"",
	]
	var sheet := Image.create(TILE_SIZE.x * 3, TILE_SIZE.y * 3, false, Image.FORMAT_RGBA8)
	for i in SHOTS.size():
		var shot := SHOTS[i]
		pose(main, shot)
		var frame_ms: Array[float] = []
		var before := Time.get_ticks_usec()
		for left in range(TICKS, 0, -1):
			play(main, shot, left)
			await process_frame
			var now := Time.get_ticks_usec()
			if left <= MEASURED:
				frame_ms.append((now - before) / 1000.0)
			before = now
		await RenderingServer.frame_post_draw
		var picture := main.world_viewport.get_texture().get_image()
		if picture.get_format() != Image.FORMAT_RGBA8:
			picture.convert(Image.FORMAT_RGBA8)
		var drawn := picture.get_size()
		if drawn != CAPTURE_SIZE:
			# Whole multiples, so every pixel stays a crisp square as it does in the window.
			picture.resize(CAPTURE_SIZE.x, CAPTURE_SIZE.y, Image.INTERPOLATE_NEAREST)
		_save(picture, out_dir.path_join(shot.id + ".png"))
		picture.resize(TILE_SIZE.x, TILE_SIZE.y, Image.INTERPOLATE_LANCZOS)
		sheet.blit_rect(picture, Rect2i(Vector2i.ZERO, TILE_SIZE), Vector2i(i % 3, i / 3) * TILE_SIZE)

		frame_ms.sort()
		var line := "%-28s %4dx%-4d  p50=%5.2fms  p95=%5.2fms  max=%5.2fms  draws=%4d  prims=%7d  objs=%4d  regions=%d/4  lights=%2d" % [
			shot.id, drawn.x, drawn.y, frame_ms[frame_ms.size() / 2], frame_ms[ceili(frame_ms.size() * 0.95) - 1], frame_ms[-1],
			int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)),
			int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)),
			int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME)),
			main.regions.get_region_status().active, main.regions.get_stats().lights_on,
		]
		print(line)
		report.append(line)
	_save(sheet, out_dir.path_join("matrix_3x3.png"))

	OS.remove_logger(_watch)
	report.append("")
	report.append("Engine errors/warnings: %d" % _watch.lines.size())
	for line in _watch.lines:
		report.append("  " + line)
	var file := FileAccess.open(out_dir.path_join("metrics.txt"), FileAccess.WRITE)
	file.store_string("\n".join(report) + "\n")
	file.close()
	print("Saved captures to: " + out_dir)
	print("Engine errors/warnings: %d" % _watch.lines.size())
	quit(0 if _watch.lines.is_empty() else 1)


func _save(picture: Image, path: String) -> void:
	var error := picture.save_png(path)
	if error != OK:
		push_error("Could not save %s: %s" % [path, error_string(error)])


# Shared with the test

## Sets the lab up for a shot. Follow with play() for each tick from TICKS down to 1.
static func pose(main: Main, shot: Dictionary) -> void:
	main.reset_lab()
	main.set_style(shot.style)
	main.fit_view(CAPTURE_SIZE)
	main.ascii.set_mode(shot.ascii)
	main.camera_rig.set_mode(shot.mode, true)
	main.camera_rig.set_iso_zoom(shot.zoom)
	for k in shot.get("turn", 0):
		main.camera_rig.rotate_iso_step(1)
	if shot.reveal:
		main.toggle_reveal()

	var yaw := deg_to_rad(shot.yaw)
	var spot: Vector2 = shot.at
	if shot.walks:
		spot -= Vector2(-sin(yaw), -cos(yaw)) * main.Player.WALK_SPEED * WALK_TICKS * DT
	main.player.teleport_to(Vector3(spot.x, 0.0, spot.y), yaw)
	main.camera_rig.jump_to(main.player.visual_position(), yaw)
	# The mouse is how a player would tilt the view.
	var tilt: float = deg_to_rad(shot.pitch) - main.camera_rig.orbit_pitch
	main.camera_rig.add_look_delta(Vector2(0.0, -tilt / CameraRig.MOUSE_TURN))


## One tick of a shot, `left` ticks before its picture is done.
static func play(main: Main, shot: Dictionary, left: int) -> void:
	var move := Vector2.ZERO
	var yaw := deg_to_rad(shot.yaw)
	if shot.walks and left <= WALK_TICKS:
		# The diorama looks north when it follows a walk, so there the way has to be spelled out.
		move = Vector2(-sin(yaw), -cos(yaw)) if shot.mode == DIORAMA else Vector2.UP
	var ahead := main.player.ground_pos + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 4.0
	main.step(DT, move, false, ahead, shot.casts.has(left))
	# Or the goblins would be gone before the picture, and the guards somewhere else each time.
	main.creatures.reset()
