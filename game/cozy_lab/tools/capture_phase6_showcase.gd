extends SceneTree
## Captures phase 6 on the GPU, overlay and all: six 1920x1080 pictures of the workshops in the
## sanctuary, the Safe Pocket, the Citadel in both art versions, and magic in the briar.
##
## Usage:
##   godot --path K:\Data\Code\Projects\1.44Floppy\game --windowed --resolution 1280x720 \
##         --script res://cozy_lab/tools/capture_phase6_showcase.gd
##
## Nothing is saved to the expedition profile. verify_cozy_lab.gd plays the same shots
## without a window and checks what is in them.

const Main := preload("res://cozy_lab/scripts/cozy_main.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")

const SCENE := "res://cozy_lab/cozy_lab.tscn"
const OUT_DIR := "res://cozy_lab/tools/captures/phase6"
const DT := 1.0 / 60.0
const CAPTURE_SIZE := Vector2i(1920, 1080)
const TIMEOUT := 180.0
const SHADER_WARMUP := 12

## The seed the shots were framed for.
const SEED := 1
## In the satchel, so the backpack is well filled and the cauldron has something to brew.
const PACKED := {
	"frag_voidglass": 2, "frag_aetherite": 2, "frag_miststone": 3, "wax_grimoire": 1, "moss_tonic": 1, "silverleaf_herb": 4,
	"moonveil_shroom": 2, "scroll_time_ward": 1,
}
## The relic in the Safe Pocket.
const TUCKED := "void_prism"
const TIER := 2
const GOLD := 640
const STANDING := 140

## What stands where in the pictures of the hub and of the castle.
const WORKSHOPS := {"tailor": Vector3(19.0, 1.6, 14.6), "cauldron": Vector3(5.6, 1.3, 14.4), "lectern": Vector3(12.2, 1.5, 23.2)}
## The castle in its own frame.
const BASTION := {
	"gate": Vector3(0.0, 9.0, 0.0), "tower": Vector3(-27.7, 32.7, -6.5), "west flank": Vector3(-18.0, 12.0, 1.5),
	"east flank": Vector3(18.0, 12.0, 1.5),
}

## `ticks` run from posing a shot to its picture. `v2` picks the art version and `card` what is
## open over the world. `stolen` goes into the burrow there, and `snare` is where a ring goes
## down SNARE_AT ticks before the picture, with a thrust at THRUST_AT and a thief caught in it. `shows` are the spots
## that have to be in the picture, give or take `spare` meters of what they are part of, and
## `castle` more of them in its own frame.
const SHOTS: Array[Dictionary] = [
	{
		"id": "01_sanctuary_hub_v2", "at": Vector2(10.5, 28.5), "yaw": -8.0, "pitch": -8.0, "ticks": 90, "v2": true,
		"shows": WORKSHOPS, "spare": 2.0,
	},
	{
		"id": "02_tab_safe_pocket_painted_icons", "at": Vector2(10.5, 28.5), "yaw": -8.0, "pitch": -8.0, "ticks": 90, "v2": true,
		"card": "satchel", "shows": {}, "spare": 0.0,
	},
	{
		"id": "03_hub_modal_ui", "at": Vector2(10.5, 28.5), "yaw": -8.0, "pitch": -8.0, "ticks": 90, "v2": true,
		"card": "cauldron", "shows": {}, "spare": 0.0,
	},
	{
		"id": "04_mountainside_castle_v2", "at": Vector2(3.2, 4.0), "yaw": -35.0, "pitch": 16.0, "ticks": 90, "v2": true,
		"shows": {}, "castle": BASTION, "spare": 6.0,
	},
	{
		"id": "05_mountainside_castle_v1_compare", "at": Vector2(3.2, 4.0), "yaw": -35.0, "pitch": 16.0, "ticks": 90, "v2": false,
		"shows": {}, "castle": BASTION, "spare": 6.0,
	},
	{
		"id": "06_spells_burrow_melee", "at": Vector2(-34.1, -20.0), "yaw": 120.0, "pitch": -12.0, "ticks": 90, "v2": true,
		"stolen": {"id": "river_charm", "name": "River Charm", "rarity": "uncommon", "qty": 1}, "snare": Vector3(-36.0, 1.4, -20.1),
		"shows": {"burrow": Vector3(-34.5, 1.8, -18.5), "goblin": Vector3(-36.0, 2.0, -20.1), "snare": Vector3(-36.0, 1.5, -20.1)},
		"spare": 1.5,
	},
]
const SNARE_AT := 60
## The staff is all the way out by the time of the picture.
const THRUST_AT := 11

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

	print("Phase 6 showcase  size=%dx%d  renderer=%s" % [CAPTURE_SIZE.x, CAPTURE_SIZE.y, RenderingServer.get_video_adapter_name()])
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


# Shared with the test

## Sets the lab up for a shot. Follow with play() for each tick from `ticks` down to 1.
static func pose(main: Main, shot: Dictionary) -> void:
	main.expedition_seed = SEED
	main.reputation.reset()
	main.reputation.standing = STANDING
	main.ledger.gold = GOLD
	main.ledger.satchel_tier = TIER
	main.inventory.set_satchel_tier(TIER)
	main.inventory.load_safe_pocket([{"item_id": TUCKED, "qty": 1}])
	main.reset_lab()
	main._sync_standing()
	main._set_art_version(shot.v2)
	main.set_style(Style.Style.STYLIZED_HD)
	main.camera_rig.set_mode(CameraRig.Mode.THIRD_PERSON_OTS, true)
	for item_id: String in PACKED:
		main.inventory.add_item(item_id, PACKED[item_id])

	# With a height it is a place in the castle.
	var at: Vector3 = Castle.local_to_world(shot.at) if shot.at is Vector3 else Vector3(shot.at.x, Layout.get_ground_height(shot.at.x, shot.at.y), shot.at.y)
	var yaw := deg_to_rad(shot.yaw)
	main.player.teleport_to(at, yaw)
	main.camera_rig.jump_to(main.player.visual_position(), yaw)
	# The mouse is how a player would tilt the view.
	var tilt := deg_to_rad(shot.pitch) - main.camera_rig.orbit_pitch
	main.camera_rig.add_look_delta(Vector2(0.0, -tilt / CameraRig.MOUSE_TURN))

	if shot.has("stolen"):
		main.burrows.deposit_stolen_item("briar_deep", shot.stolen, at)
	match shot.get("card", ""):
		"satchel":
			main.inventory_ui.set_open(true)
			main.inventory_ui.cells[0].pressed.emit()
		"cauldron":
			main.hub_ui.open_station("cauldron")


## Everything that has to be in the picture, and where in the world it is.
static func spots(shot: Dictionary) -> Dictionary:
	var found: Dictionary = shot.shows.duplicate()
	for called: String in shot.get("castle", {}):
		found[called] = Castle.local_to_world(shot.castle[called])
	return found


## One tick of a shot, `left` ticks before its picture is done.
static func play(main: Main, shot: Dictionary, left: int) -> void:
	var yaw := deg_to_rad(shot.yaw)
	var ahead := main.player.ground_pos + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 4.0
	if shot.has("snare"):
		if left == SNARE_AT:
			main.spells.cast_aether_snare(main.player.ground_pos, shot.snare)
		elif left == THRUST_AT:
			main._thrust(shot.snare)
	main.step(DT, Vector2.ZERO, false, ahead)
	# The goblins stay by their nests, or they would come for the satchel.
	main.creatures.reset()
	if shot.has("snare") and left == 1:
		_catch_thief(main, shot.snare)
	# Raiders put back like that raise their war cry over and over.
	for toast in main.hud.toasts:
		toast.queue_free()
	main.hud.toasts.clear()


## Stands the thief of the briar in the snare, facing the wizard. Only for the picture: any
## earlier it would have its hand in the satchel.
static func _catch_thief(main: Main, at: Vector3) -> void:
	for goblin in main.creatures.goblins:
		if goblin.region == "briar_deep" and goblin.archetype == "thief":
			var way := at.direction_to(main.player.ground_pos)
			goblin.position = Vector3(at.x, Layout.get_ground_height(at.x, at.z), at.z)
			goblin.rotation.y = atan2(-way.x, -way.z)
