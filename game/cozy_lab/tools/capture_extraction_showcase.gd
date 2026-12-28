extends SceneTree
## Captures the extraction loop on the GPU, overlay and all: three 1920x1080 pictures of a
## siphon, the satchel and an extraction, and a strip of the three side by side.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_extraction_showcase.gd
##
## Nothing is saved to the expedition profile. verify_cozy_lab.gd plays the same shots
## without a window and checks what is in them.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/extraction"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TILE_SIZE := Vector2i(960, 540)
const TIMEOUT := 180.0
const SHADER_WARMUP := 12

const DIORAMA := CameraRig.Mode.DIORAMA_25D
const SHOULDER := CameraRig.Mode.THIRD_PERSON_OTS

## The seed whose finds the shots were framed for.
const SEED := 1
## A wizard some way into a run. Kept level, or the bars would fill up before the picture.
const WORN_HEALTH := 78.0
const WORN_STAMINA := 61.0
const WORN_MANA := 46.0

## Where the chest of the third shot is opened from, and how long that may take.
const CHEST_SPOT := Vector2(-8.3, 9.0)
const CHEST_TICKS := 120

## What was banked before the satchel shot, so the stash has something in it, and what the
## satchel holds in it.
const BANKED := {"frag_miststone": 4, "river_charm": 2, "wax_grimoire": 1, "cobalt_mirror": 1}
const PACKED := {
	"frag_astral_heart": 1, "frag_voidglass": 2, "frag_aetherite": 2, "frag_verdant_shard": 2, "frag_miststone": 3,
	"floppy_cipher": 1, "void_prism": 1, "aether_focus": 1, "mana_phial": 1, "moss_tonic": 1,
}

## `ticks` run from posing a shot to its picture, with F held for the last `hold` of them.
## `shows` are the spots that have to be in it, clear of the overlay.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_crystal_siphon_hud", "scene": "siphon", "mode": SHOULDER, "style": Style.Style.STYLIZED_HD, "zoom": 1, "turn": 0,
		"at": Vector2(-10.87, -12.18), "yaw": 118.5, "pitch": -12.0, "ticks": 240, "hold": 184,
		"shows": {"crystal": Vector3(-12.8, 2.2, -11.4)},
	},
	{
		"id": "02_tab_satchel_inventory", "scene": "satchel", "mode": DIORAMA, "style": Style.Style.HYBRID, "zoom": 1, "turn": 0,
		"at": Vector2(10.0, 9.4), "yaw": 0.0, "pitch": 0.0, "ticks": 60, "hold": 0,
		"shows": {},
	},
	{
		"id": "03_loot_chest_waystone_extract", "scene": "waystone", "mode": DIORAMA, "style": Style.Style.HYBRID, "zoom": 1, "turn": 1,
		"at": Vector2(-11.4, 12.1), "yaw": 135.0, "pitch": 0.0, "ticks": 126, "hold": 122,
		"shows": {"chest": Vector3(-7.1, 0.8, 7.9), "waystone": Vector3(-13.6, 1.9, 14.2)},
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

	print("Extraction showcase  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()])
	var strip := Image.create(TILE_SIZE.x * SHOTS.size(), TILE_SIZE.y, false, Image.FORMAT_RGBA8)
	for i in SHOTS.size():
		var shot := SHOTS[i]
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
		picture.resize(TILE_SIZE.x, TILE_SIZE.y, Image.INTERPOLATE_LANCZOS)
		strip.blit_rect(picture, Rect2i(Vector2i.ZERO, TILE_SIZE), Vector2i(i * TILE_SIZE.x, 0))
	_save(strip, out_dir.path_join("extraction_3x1.png"))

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
	main.vitals.mana = WORN_MANA

	if shot.scene == "waystone":
		_open_chest(main)
	_stand(main, shot.at, deg_to_rad(shot.yaw), deg_to_rad(shot.pitch))
	if shot.scene == "satchel":
		if main.ledger.expeditions_completed == 0:
			_pack(main, BANKED)
			main.ledger.bank_expedition(main.inventory)
		_pack(main, PACKED)
		main.inventory_ui.set_open(true)
		main.inventory_ui.select_slot(0)


## One tick of a shot, `left` ticks before its picture is done.
static func play(main: Main, shot: Dictionary, left: int) -> void:
	main.vitals.health = WORN_HEALTH
	main.vitals.stamina = WORN_STAMINA
	var yaw := deg_to_rad(shot.yaw)
	var ahead := main.player.ground_pos + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 4.0
	main.step(DT, Vector2.ZERO, false, ahead, false, false, left <= shot.hold)
	# Or a guard would come and end the siphon.
	main.creatures.reset()


static func _stand(main: Main, spot: Vector2, yaw: float, pitch: float) -> void:
	main.player.teleport_to(Vector3(spot.x, 0.0, spot.y), yaw)
	main.camera_rig.jump_to(main.player.visual_position(), yaw)
	# The mouse is how a player would tilt the view.
	var tilt := pitch - main.camera_rig.orbit_pitch
	main.camera_rig.add_look_delta(Vector2(0.0, -tilt / CameraRig.MOUSE_TURN))


## Opens the cove's chest by hand, so its finds are the latest news when the ring is lit.
static func _open_chest(main: Main) -> void:
	_stand(main, CHEST_SPOT, deg_to_rad(-47.0), 0.0)
	# F only counts once it has been let go.
	main.step(DT)
	var ticks := 0
	while main.inventory.used_slots() == 0 and ticks < CHEST_TICKS:
		main.step(DT, Vector2.ZERO, false, null, false, false, true)
		main.creatures.reset()
		ticks += 1


static func _pack(main: Main, items: Dictionary) -> void:
	for item_id: String in items:
		main.inventory.add_item(item_id, items[item_id])
