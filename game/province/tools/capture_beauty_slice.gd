extends SceneTree
## Captures real Vulkan 1920x1080 GPU frames and frame-time telemetry across 8 canonical
## West Bank bookmarks of province.tscn, plus a 16:9 color contact sheet and grayscale
## luminance value sheet.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://province/tools/capture_beauty_slice.gd -- --tag baseline

const Main := preload("res://province/scripts/province_main.gd")
const Data := preload("res://province/scripts/province_data.gd")

const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TILE_SIZE := Vector2i(480, 270)
const WARMUP_FRAMES := 8
const MEASURE_FRAMES := 16

const BOOKMARKS: Array[Dictionary] = [
	{"id": "01_west_bridge_citadel", "pos": Vector3(-70.0, 0.0, 4.0), "yaw": -PI * 0.5, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "02_crystal_quarry",      "pos": Vector3(-96.0, 0.0, 22.0), "yaw": 0.65, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "03_jungle_treeline_iso", "pos": Vector3(-158.0, 0.0, -158.0), "yaw": 0.78, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "04_jungle_treeline_fp",  "pos": Vector3(-162.0, 0.0, -160.0), "yaw": 0.78, "zoom": 1, "cam_yaw": 0, "fp": true,  "reveal": false},
	{"id": "05_fallen_monolith",     "pos": Vector3(-218.0, 0.0, -214.0), "yaw": 0.78, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "06_blightmire_swamp",    "pos": Vector3(-172.0, 0.0, 138.0), "yaw": -2.35, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "07_stilt_coven_camp",    "pos": Vector3(-148.0, 0.0, 178.0), "yaw": PI, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": false},
	{"id": "08_monolith_reveal",     "pos": Vector3(-218.0, 0.0, -214.0), "yaw": 0.78, "zoom": 1, "cam_yaw": 0, "fp": false, "reveal": true},
]

var _tag := "baseline"
var _preset := ""
var _cozy_zoom := false
var _watch := Watch.new()


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(_watch)
	var args := OS.get_cmdline_user_args()
	for i in args.size():
		if args[i] == "--tag" and i + 1 < args.size():
			_tag = args[i + 1]
		elif args[i] == "--preset" and i + 1 < args.size():
			_preset = args[i + 1]
		elif args[i] == "--cozy-zoom":
			_cozy_zoom = true
	create_timer(180.0).timeout.connect(func() -> void:
		print("FAIL capture timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var out_dir := ProjectSettings.globalize_path("res://province/tools/captures/" + _tag)
	DirAccess.make_dir_recursive_absolute(out_dir)

	var main: Main = (load("res://province/province.tscn") as PackedScene).instantiate()
	root.add_child(main)
	main.set_physics_process(false)
	await process_frame
	await process_frame
	if _preset != "":
		main.apply_visual_preset(_preset)
	main.ambience.mute_audio(true)

	# Render the 3D world viewport at true 1920x1080 so measurements and PNGs reflect 1080p.
	main.world_viewport.size = CAPTURE_SIZE
	main.world_viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	main.hud.visible = false

	# Initial shader warmup.
	for i in 12:
		main.step(DT)
		await process_frame

	var tiles: Array[Image] = []
	var report: Array[String] = []
	report.append("West Bank GPU Capture Report — tag=%s  size=%dx%d  renderer=%s" % [
		_tag, CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()
	])
	report.append("================================================================================")

	for bm in BOOKMARKS:
		_goto_bookmark(main, bm)
		for i in WARMUP_FRAMES:
			main.step(DT)
			await process_frame

		var frame_ms: Array[float] = []
		var prev_us := Time.get_ticks_usec()
		for i in MEASURE_FRAMES:
			main.step(DT)
			await process_frame
			var now_us := Time.get_ticks_usec()
			frame_ms.append((now_us - prev_us) / 1000.0)
			prev_us = now_us

		# Capture from WorldViewport at full 1920x1080.
		await RenderingServer.frame_post_draw
		var img := main.world_viewport.get_texture().get_image()
		if img.get_format() != Image.FORMAT_RGBA8:
			img.convert(Image.FORMAT_RGBA8)
		var png_path := out_dir.path_join(bm.id + ".png")
		img.save_png(png_path)

		var tile := img.duplicate()
		tile.resize(TILE_SIZE.x, TILE_SIZE.y, Image.INTERPOLATE_LANCZOS)
		if tile.get_format() != Image.FORMAT_RGBA8:
			tile.convert(Image.FORMAT_RGBA8)
		tiles.append(tile)

		frame_ms.sort()
		var p50 := frame_ms[frame_ms.size() / 2]
		var p95 := frame_ms[mini(frame_ms.size() - 1, int(ceil(frame_ms.size() * 0.95)) - 1)]
		var mx := frame_ms[frame_ms.size() - 1]
		var draws := int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
		var prims := int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
		var objs := int(Performance.get_monitor(Performance.RENDER_TOTAL_OBJECTS_IN_FRAME))
		var chunks := main.terrain.active_chunk_count()
		var stats := main.world.get_stats()
		var line := "%-24s  p50=%5.2fms  p95=%5.2fms  max=%5.2fms  draws=%4d  prims=%7d  objs=%4d  chunks=%2d  lights=%2d" % [
			bm.id, p50, p95, mx, draws, prims, objs, chunks, int(stats.active_lights)
		]
		print(line)
		report.append(line)

	# Build 4x2 color and grayscale value contact sheets (1920x540, exact 16:9 tiles).
	var color_sheet := Image.create(TILE_SIZE.x * 4, TILE_SIZE.y * 2, false, Image.FORMAT_RGBA8)
	var gray_sheet := Image.create(TILE_SIZE.x * 4, TILE_SIZE.y * 2, false, Image.FORMAT_RGBA8)
	for i in tiles.size():
		var col := i % 4
		var row := i / 4
		var dst := Vector2i(col * TILE_SIZE.x, row * TILE_SIZE.y)
		color_sheet.blit_rect(tiles[i], Rect2i(Vector2i.ZERO, TILE_SIZE), dst)
		var g := _to_grayscale(tiles[i])
		gray_sheet.blit_rect(g, Rect2i(Vector2i.ZERO, TILE_SIZE), dst)

	color_sheet.save_png(out_dir.path_join("contact_color.png"))
	gray_sheet.save_png(out_dir.path_join("contact_grayscale.png"))

	OS.remove_logger(_watch)
	report.append("================================================================================")
	report.append("Engine errors/warnings: %d" % _watch.lines.size())
	for err in _watch.lines:
		report.append("  ERR: " + err)

	var f := FileAccess.open(out_dir.path_join("metrics.txt"), FileAccess.WRITE)
	f.store_string("\n".join(report) + "\n")
	f.close()

	print("Saved captures to: " + out_dir)
	print("Engine errors/warnings: %d" % _watch.lines.size())
	quit(0 if _watch.lines.is_empty() else 1)


func _goto_bookmark(main: Main, bm: Dictionary) -> void:
	# Reset FP and reveal cleanly.
	if main.fp_rig.want:
		main.fp_rig.toggle()
	for i in 45:
		main.step(DT)
	if (main.reveal_target > 0.5) != bool(bm.reveal):
		main.toggle_reveal()
	main.iso_camera.reset_view()
	main.iso_camera.set_zoom_preset(0 if _cozy_zoom else int(bm.zoom))
	main.player.teleport_to(bm.pos, float(bm.yaw))
	main.iso_camera.jump_to(main.player.visual_position())
	# Settle reveal & streaming.
	for i in 65:
		main.step(DT)
	if _cozy_zoom and not bool(bm.fp):
		main.iso_camera.camera.size = 13.5
	if bool(bm.fp):
		if not main.fp_rig.want:
			main.fp_rig.toggle()
		for i in 55:
			main.step(DT)
		# Aim FP camera slightly downward toward the staggered glade skeletons.
		main.fp_rig.fp_yaw = float(bm.yaw)
		main.fp_rig.fp_pitch = deg_to_rad(-6.0)
		for i in 6:
			main.step(DT)


static func _to_grayscale(src: Image) -> Image:
	var out := Image.create(src.get_width(), src.get_height(), false, Image.FORMAT_RGBA8)
	for y in src.get_height():
		for x in src.get_width():
			var c := src.get_pixel(x, y)
			var l := 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b
			out.set_pixel(x, y, Color(l, l, l, 1.0))
	return out
