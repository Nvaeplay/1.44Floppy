extends SceneTree
## Captures the expanded world on the GPU, overlay and all: five 1920x1080 pictures of the fen,
## the three floors of Oracle's Bastion and the goblins of the briar.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_phase5_showcase.gd
##
## Nothing is saved to the expedition profile. verify_cozy_lab.gd plays the same shots
## without a window and checks what is in them.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/phase5"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TIMEOUT := 180.0
const SHADER_WARMUP := 12

const DIORAMA := CameraRig.Mode.DIORAMA_25D
const SHOULDER := CameraRig.Mode.THIRD_PERSON_OTS

## The seed the shots were framed for.
const SEED := 1
## In the satchel, so the backpack is well filled.
const PACKED := {
	"frag_voidglass": 2, "frag_aetherite": 2, "frag_miststone": 3, "wax_grimoire": 1, "void_prism": 1, "moss_tonic": 1,
	"silverleaf_herb": 2,
}

## `ticks` run from posing a shot to its picture, with F held for the last `hold` of them. The
## height of `at` picks the floor. `shows` are the spots that have to be in the picture, clear
## of the overlay, and `meets` whoever has to be: a warden by title, a goblin by archetype.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_expanded_world_fen_vista", "mode": DIORAMA, "style": Style.Style.HYBRID, "zoom": 2, "turn": 1,
		"at": Vector3(27.0, 0.5, -7.0), "yaw": 60.0, "pitch": 0.0, "ticks": 90, "hold": 0,
		"shows": {"south wall": Vector3(20.0, 4.0, -11.6), "east wall": Vector3(28.0, 6.0, -20.0), "fen lantern": Vector3(30.0, 1.2, -1.8)},
		"meets": [],
	},
	{
		"id": "02_castle_f1_hall_guards", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "zoom": 1, "turn": 0,
		"at": Vector3(15.5, 2.0, -15.0), "yaw": 5.0, "pitch": 0.0, "ticks": 90, "hold": 0,
		"shows": {"chandelier": Vector3(17.4, 5.0, -16.6), "far chandelier": Vector3(18.0, 5.1, -23.8), "banner": Vector3(13.7, 4.8, -19.9)},
		"meets": ["Warden Maren"],
	},
	{
		"id": "03_castle_f2_grand_library", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "zoom": 1, "turn": 0,
		"at": Vector3(15.85, 6.2, -18.65), "yaw": 20.0, "pitch": 0.0, "ticks": 90, "hold": 0,
		"shows": {"chandelier": Vector3(18.0, 9.1, -23.4), "banner": Vector3(16.3, 8.9, -27.2), "ladder": Vector3(12.4, 8.0, -26.2),
			"shelves": Vector3(12.6, 8.0, -26.8)},
		"meets": [],
	},
	{
		"id": "04_castle_f3_oracle_sanctum", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "zoom": 1, "turn": 0,
		"at": Vector3(18.0, 10.4, -16.5), "yaw": 15.0, "pitch": 5.0, "ticks": 90, "hold": 0,
		"shows": {"orb": Vector3(18.0, 12.25, -20.0), "High Oracle": Vector3(20.4, 11.6, -18.9), "Oracle Corvin": Vector3(15.4, 11.6, -20.6),
			"reliquary": Vector3(20.7, 11.5, -21.6), "astrolabe": Vector3(13.4, 11.0, -26.0)},
		"meets": ["Vault Warden Sigrun"],
	},
	{
		"id": "05_foraging_backpack_goblins", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "zoom": 1, "turn": 0,
		"at": Vector3(-27.1, 1.4, -19.4), "yaw": 140.0, "pitch": -8.0, "ticks": 90, "hold": 20,
		"shows": {"mushroom": Vector3(-28.6, 1.7, -19.4)},
		"meets": ["thief", "aggressive"],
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

	print("Phase 5 showcase  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()])
	for shot in SHOTS:
		pose(main, shot)
		for left in range(shot.ticks, 0, -1):
			play(main, shot, left)
			await process_frame
		await RenderingServer.frame_post_draw
		var picture := stage.get_texture().get_image()
		if picture.get_format() != Image.FORMAT_RGBA8:
			picture.convert(Image.FORMAT_RGBA8)
		_save(picture, out_dir.path_join(shot.id + ".png"))
		print("%-32s %dx%d" % [shot.id, picture.get_width(), picture.get_height()])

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


# Shared with the test

## Sets the lab up for a shot. Follow with play() for each tick from `ticks` down to 1.
static func pose(main: Main, shot: Dictionary) -> void:
	main.expedition_seed = SEED
	main.reset_lab()
	main.set_style(shot.style)
	main.camera_rig.set_mode(shot.mode, true)
	main.camera_rig.set_iso_zoom(shot.zoom)
	for k in shot.turn:
		main.camera_rig.rotate_iso_step(1)
	for item_id: String in PACKED:
		main.inventory.add_item(item_id, PACKED[item_id])

	var yaw := deg_to_rad(shot.yaw)
	main.player.teleport_to(shot.at, yaw)
	main.camera_rig.jump_to(main.player.visual_position(), yaw)
	# The mouse is how a player would tilt the view.
	var tilt := deg_to_rad(shot.pitch) - main.camera_rig.orbit_pitch
	main.camera_rig.add_look_delta(Vector2(0.0, -tilt / CameraRig.MOUSE_TURN))


## One tick of a shot, `left` ticks before its picture is done.
static func play(main: Main, shot: Dictionary, left: int) -> void:
	var yaw := deg_to_rad(shot.yaw)
	var ahead := main.player.ground_pos + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 4.0
	main.step(DT, Vector2.ZERO, false, ahead, false, false, left <= shot.hold)
	# The goblins stay by their nests, or they would come for the satchel.
	main.creatures.reset()
