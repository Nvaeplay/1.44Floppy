extends SceneTree
## Captures phase 7 on the GPU, overlay and all: six 1920x1080 pictures of the wide sanctuary
## and of the Monumental Citadel, from the bridge under it up to its overlook.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_phase7_redesign.gd
##
## Nothing is saved to the expedition profile. verify_cozy_lab.gd plays the same shots
## without a window and checks what is in them.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
## The wizard is set up the way phase 6 did it.
const Phase6 := preload("res://cozy_lab/tools/capture_phase6_showcase.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/phase7"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TIMEOUT := 180.0
const SHADER_WARMUP := 12

## The way into the mountain.
const IN := -45.0

## As in phase 6. An `at` with a height is a place in the castle, in its own frame, and `floor`
## is the one the lab has to know the wizard is on.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_sanctuary_hub_spacious", "at": Vector2(9.5, 28.5), "yaw": -8.0, "pitch": 2.0, "ticks": 90, "v2": true, "floor": 0,
		"shows": {
			"hearth": Vector3(12.2, 1.7, 16.2), "tailor": Vector3(19.0, 1.6, 14.6), "cauldron": Vector3(5.6, 1.6, 14.4),
			"lectern": Vector3(12.2, 1.5, 23.2), "bridge": Vector3(4.3, 1.2, 3.0),
		},
		"castle": {"gate": Vector3(0.0, 9.0, 1.0), "moon": Vector3(-17.92, 30.7, -2.3), "east flank": Vector3(18.0, 12.0, 1.5)},
		"spare": 2.0,
	},
	{
		"id": "02_bridge_to_citadel_hero", "at": Vector2(3.0, 11.0), "yaw": -29.0, "pitch": 13.0, "ticks": 90, "v2": true, "floor": 0,
		"shows": {"bridge": Vector3(3.97, 1.4, 3.49)},
		"castle": {
			"gate": Vector3(0.0, 9.0, 1.0), "gate moon": Vector3(-17.92, 30.7, -2.3), "tower moon": Vector3(-27.7, 32.7, -6.5),
			"high moon": Vector3(-30.0, 43.7, -19.0), "gate lamp": Vector3(-11.9, 5.5, 2.0), "west flank": Vector3(-18.0, 12.0, 1.5),
			"east flank": Vector3(18.0, 12.0, 1.5),
		},
		"spare": 1.5,
	},
	{
		"id": "03_cavern_entrance_to_hall", "at": Vector3(0.6, 0.5, -4.5), "yaw": IN, "pitch": 0.0, "ticks": 90, "v2": true, "floor": 0,
		"shows": {},
		"castle": {
			"west lantern": Vector3(-5.99, 4.2, -13.0), "east lantern": Vector3(5.99, 4.2, -13.0), "hall arch": Vector3(0.0, 5.0, -18.0),
			"west banner": Vector3(-8.6, 4.0, -27.1), "east banner": Vector3(8.6, 4.0, -27.1), "hearth": Vector3(0.0, 2.5, -51.0),
		},
		"spare": 1.0,
	},
	{
		"id": "04_castle_f2_cathedral_library", "at": Vector3(1.5, 7.0, -30.0), "yaw": IN, "pitch": 8.0, "ticks": 90, "v2": true, "floor": 2,
		"shows": {},
		"castle": {
			"chandelier": Vector3(0.0, 11.7, -38.0), "far chandelier": Vector3(0.0, 11.7, -48.0), "books": Vector3(3.0, 10.0, -53.0),
			"ladder": Vector3(6.0, 9.5, -52.2), "west window": Vector3(-9.3, 11.0, -53.8), "east window": Vector3(9.3, 11.0, -53.8),
		},
		"spare": 0.6,
	},
	{
		"id": "05_castle_f3_oracle_sanctum", "at": Vector3(3.0, 14.0, -31.0), "yaw": -5.0, "pitch": 4.0, "ticks": 90, "v2": true, "floor": 3,
		"shows": {},
		"castle": {
			"orb": Vector3(0.0, 15.85, -38.0), "Ysolde": Vector3(2.4, 15.4, -36.4), "Corvin": Vector3(-2.6, 15.4, -39.0),
			"rope": Vector3(-19.0, 14.9, -42.0), "banner": Vector3(-8.6, 18.0, -37.2), "stained glass": Vector3(0.0, 18.0, -53.9),
			"astral heart": Vector3(0.0, 15.0, -51.0),
		},
		"spare": 1.4,
	},
	# The gatehouse stands between the overlook and the near side of the valley: the bridge, the
	# hearth and the tailor are under its wall from anywhere up here.
	{
		"id": "06_castle_f3_balcony_vista", "at": Vector3(0.6, 14.0, -5.74), "yaw": 194.0, "pitch": -16.0, "ticks": 90, "v2": true, "floor": 3,
		"shows": {
			"cauldron": Vector3(5.6, 1.3, 14.4), "lectern": Vector3(12.2, 1.5, 23.2), "ruins": Vector3(-14.0, 2.0, 31.0),
			"horizon": Vector3(15.0, 10.0, 95.0),
		},
		"spare": 1.0,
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

	# The lab fills whatever viewport it is in. One of its own puts the overlay in the picture
	# at full size, whatever the window's.
	var stage := SubViewport.new()
	stage.size = CAPTURE_SIZE
	stage.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	stage.canvas_item_default_texture_filter = root.canvas_item_default_texture_filter
	root.add_child(stage)
	Main.persist_profile = false
	var main: Main = (load(SCENE) as PackedScene).instantiate()
	stage.add_child(main)
	main.set_physics_process(false)
	for i in SHADER_WARMUP:
		main.step(DT)
		await process_frame

	print("Phase 7 redesign  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()])
	for shot in SHOTS:
		Phase6.pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			Phase6.play(main, shot, left)
			await process_frame
		await RenderingServer.frame_post_draw
		var picture := stage.get_texture().get_image()
		if picture.get_format() != Image.FORMAT_RGBA8:
			picture.convert(Image.FORMAT_RGBA8)
		_save(picture, out_dir.path_join(shot.id + ".png"))
		print("%-36s %dx%d" % [shot.id, picture.get_width(), picture.get_height()])

	# Freed now, the sounds still playing have let go by the time the engine shuts down.
	stage.free()
	await create_timer(0.2).timeout
	OS.remove_logger(_watch)
	print("Saved captures to: " + out_dir)
	print("Engine errors/warnings: %d" % _watch.lines.size())
	for line in _watch.lines:
		print("  " + line)
	quit(0 if _watch.lines.is_empty() else 1)


func _save(picture: Image, path: String) -> void:
	var error := picture.save_png(path)
	if error != OK:
		push_error("Could not save %s: %s" % [path, error_string(error)])
