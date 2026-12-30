extends SceneTree
## Headless check of the playable 1,600 m basin: world_v8_main.tscn, started, travelled, fought
## in and taken down again.
##
##   godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8_main.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. Headless there is no picture and no
## sound, so nothing here speaks for how it looks, sounds or how fast it draws. Your own
## profile is safe: what is saved here goes to a folder of its own, deleted afterwards.

const Main := preload("res://cozy_lab/world_v8/world_v8_main.gd")
const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")

const SCENE := "res://cozy_lab/world_v8/world_v8_main.tscn"
const FRAME := 1.0 / 60.0
const WINDOW := 25
## By F key: the land, its ring and its music.
const STOPS := {
	0: ["sanctuary", 1, "music_sanctuary_hearth"], 1: ["citadel", 2, "music_citadel_library"],
	2: ["emerald_fen", 1, "music_emerald_fen"], 3: ["waystone_cove", 1, ""], 4: ["briar_deep", 2, "music_emerald_fen"],
	5: ["windmill_terrace", 1, ""], 6: ["observatory_ridge", 2, "music_citadel_library"],
	7: ["sector_zero_rift", 3, "music_hacker_sector_zero"],
}
const FAR_OFF := 0                  ## F1, from where F8's chunks are long gone
const RIFT := 7
const DUMMY := "enemy_goblin_brute_v4"
const HACKER := "boss_hacker_avatar_v4"


class Watch extends Logger:
	var errors: Array[String] = []

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _traces: Array[ScriptBacktrace]) -> void:
		errors.append("%s:%d %s %s" % [file, line, code, rationale])


var checks := 0
var failures := 0
var watch := Watch.new()
var main: Main


func _initialize() -> void:
	OS.add_logger(watch)
	_run.call_deferred()


func _run() -> void:
	Layout.ensure_baked()
	Main.grabs_mouse = false
	Main.persist_profile = false
	var before := _census()
	title("Start")
	_open()
	_check_start()
	_check_cameras()
	_check_doubles()
	await _check_travel()
	_check_satchel()
	_check_spells()
	_check_sanctuary()
	_check_waystone()
	await _check_lanterns()
	_check_new_expedition()
	await _close()
	title("Teardown")
	check(_census() == before, "nothing of it is left behind %s" % _leaks(before))
	await _check_profile()
	check(_census() == before, "nor of the two after it %s" % _leaks(before))

	title("Engine")
	check(watch.errors.is_empty(), "%d engine errors or warnings" % watch.errors.size())
	for line in watch.errors.slice(0, 20):
		print("        ", line)
	OS.remove_logger(watch)
	print("\n%s  (%d checks, %d passed, %d failed)" % ["ALL OK" if failures == 0 else "%d FAILED" % failures,
		checks, checks - failures, failures])
	quit(int(failures > 0))


func _open() -> void:
	main = (load(SCENE) as PackedScene).instantiate()
	root.add_child(main)
	# From here on only the checks move time.
	main.set_physics_process(false)


func _close() -> void:
	main.free()
	main = null
	await _settle_down()


func _steps(count: int, hold := false) -> void:
	for i in count:
		main.step(FRAME, Vector2.ZERO, false, null, false, false, hold)


func _press(key: Key) -> void:
	var event := InputEventKey.new()
	event.physical_keycode = key
	event.pressed = true
	main._unhandled_input(event)


# Start

func _check_start() -> void:
	var at := main.player.ground_pos
	check(watch.errors.is_empty(), "world_v8_main.tscn starts without an engine error or warning")
	check(Vector2(at.x, at.z).distance_to(Vector2(60, 80)) < 3.0 and main.biome.id == "sanctuary", "the wizard starts at the Sanctuary Heart, (%.1f, %.1f)" % [at.x, at.z])
	check(absf(at.y - Layout.height_at(at.x, at.z)) < 0.05 and Layout.water_height_at(at.x, at.z) <= Layout.NO_WATER and Layout.is_walkable(at.x, at.z),
		"on dry ground at %.2f m that can be walked" % at.y)
	var ahead := -main.camera_rig.active_camera().global_basis.z
	var to_gate := Vector2(108, -106) - Vector2(at.x, at.z)
	check(Vector2(ahead.x, ahead.z).normalized().dot(to_gate.normalized()) > 0.95, "the view opens north-east, on the Citadel")
	check(main.streamer.active_count() == WINDOW and main.dresser.dressed_chunks().size() == WINDOW, "%d chunks stand, %d are dressed" %
		[main.streamer.active_count(), main.dresser.dressed_chunks().size()])
	check(main.creatures.missing.is_empty() and main.creatures.get_active_creatures().size() > 0 and main.creatures.blocked_fn == main.dresser.is_blocked,
		"%d creatures are about, and props are solid to them" % main.creatures.get_active_creatures().size())
	_steps(30)
	check(main.subtitles.visible and main.subtitles.speaker.text == "SANCTUARY TAILOR" and main.wave2.current_voice != "", "the tailor's welcome is heard and read: \"%s\"" % main.subtitles.line.text)
	var environment := main.environment
	check(environment.fog_enabled and environment.fog_sky_affect == 0.0 and environment.tonemap_mode in [Environment.TONE_MAPPER_ACES, Environment.TONE_MAPPER_AGX]
		and main.moon.visible, "twilight: thin fog, filmic tones and a moon")


func _check_cameras() -> void:
	title("Cameras")
	var rig := main.camera_rig
	var seen := {}
	for key: Key in [KEY_NONE, KEY_C, KEY_P, KEY_P, KEY_C]:
		if key != KEY_NONE:
			_press(key)
		_steps(90)
		var camera := rig.active_camera()
		seen[rig.mode] = camera.far
		check(camera.current and camera.global_position.is_finite() and camera.far >= 1800.0, "%s: %s draws out to %.0f m" %
			["at the start" if key == KEY_NONE else "after " + OS.get_keycode_string(key), CameraRig.Mode.keys()[rig.mode], camera.far])
	check(seen.size() == 3, "C and P reach all three views")
	check(rig.mode == CameraRig.Mode.THIRD_PERSON_OTS, "and lead back over the shoulder")


## What two modules could both have put in one place.
func _check_doubles() -> void:
	title("Nothing twice")
	check(main.dresser.with_citadel and not main.streamer._macro_material.get_shader_parameter("outline"), "one Citadel: the dresser's, with the streamer's outline off")
	check(not main.streamer.with_trees, "one forest: the dresser's")
	main.warp_to(5)
	var mills := _props("landmark_").filter(func(at: Vector3) -> bool: return Layout.in_beacon(at.x, at.z))
	check(mills.is_empty() and Layout.in_beacon(640, 8) and _props("").size() > 20, "one windmill on the ridge: the horizon's own")
	var lamps := 0
	var crowded := 0
	for index in [2, 4, 7]:
		main.warp_to(index)
		for at in _props("camp_lantern_v2"):
			# Those of the named places are where their recipes want them.
			if Recipes.POIS.all(func(place: Dictionary) -> bool: return place.center.distance_to(Vector2(at.x, at.z)) > place.radius + 4.0):
				lamps += 1
				crowded += int(Layout.has_lantern_near(at.x, at.z, 11.9))
	check(lamps > 0 and crowded == 0, "none of %d pocket lamps stands beside a road lantern" % lamps)


## Where the dresser's props stand whose names begin so.
func _props(start: String) -> Array[Vector3]:
	var found: Array[Vector3] = []
	for node in main.dresser.find_children("*", "Node3D", true, false) + main.streamer.find_children("*", "Node3D", true, false):
		if node.has_meta("asset") and String(node.get_meta("asset")).begins_with(start):
			found.append(node.global_position)
	return found


# Travel

func _check_travel() -> void:
	title("Fast travel")
	for index: int in STOPS:
		var stop: Array = STOPS[index]
		var aim: Vector2 = Main.FAST_TRAVEL[index].at
		_press(KEY_F1 + index as Key)
		_steps(20)
		# What the streamer lets go is gone at the end of the frame.
		await _settle_down()
		var at := main.player.ground_pos
		var props := 0
		for chunk in main.dresser.dressed_chunks():
			for amount: Variant in main.dresser.get_counts(chunk.x, chunk.y).values():
				props += int(amount)
		var is_there := Vector2(at.x, at.z).distance_to(aim) < 4.0 and absf(at.y - Layout.height_at(at.x, at.z)) < 0.1
		var is_built := main.streamer.active_count() <= WINDOW and main.streamer.is_chunk_active(Layout.chunk_of(at.x, at.z)) \
			and main.dresser.dressed_chunks().size() == main.streamer.active_count() and props > 100
		var land := Layout.get_biome(stop[0])
		var ring: String = Layout.RING_NAMES[stop[1]]
		var is_read: bool = main.biome.id == land.id and main.risk_ring == stop[1] and main.readout.land.text == land.name \
			and ring in main.readout.ring.text and main.hud.banner_name.text.to_lower() == String(land.name).to_lower()
		var is_heard: bool = main.wave2.current_music == (stop[2] if stop[2] != "" else main.AudioWave2.get_biome_track(land.id)) and main.wave2.current_music != ""
		check(is_there and is_built and is_read and is_heard, "F%d %s: %d chunks, %d dressings, \"%s · %s\", %s, in %.0f ms" % [index + 1,
			Main.FAST_TRAVEL[index].name, main.streamer.active_count(), props, main.readout.land.text, main.readout.ring.text, main.wave2.current_music, main.arrival_ms])
	# On foot across a chunk border, the window follows.
	main.warp_to(2)
	var was := main.streamer.active_chunks()
	for i in 420:
		main.player.ground_pos.x += 0.3
		main.player.ground_pos.y = Layout.height_at(main.player.ground_pos.x, main.player.ground_pos.z)
		main.streamer._process(FRAME)
		main.step(FRAME)
	_steps(WINDOW)
	await _settle_down()
	check(main.streamer.active_count() <= WINDOW and main.streamer.active_chunks() != was and main.dresser.dressed_chunks().size() == main.streamer.active_count(),
		"126 m on foot: %d chunks stand, all dressed" % main.streamer.active_count())
	var stone: Dictionary = main.nearest_waystone
	var nearest := INF
	for other in Layout.WAYSTONES:
		nearest = minf(nearest, other.at.distance_to(Vector2(main.player.ground_pos.x, main.player.ground_pos.z)))
	check(absf(stone.at.distance_to(Vector2(main.player.ground_pos.x, main.player.ground_pos.z)) - nearest) < 1.0 and stone.name in main.readout.stone.text,
		"the readout knows the nearest stone: %s" % main.readout.stone.text)


# The satchel

func _check_satchel() -> void:
	title("Satchel")
	main.warp_to(0)
	_steps(2)
	check(main.player.load_scale == 1.0 and not main.readout.load_note.visible, "empty, it slows nobody")
	var heaviest := ""
	for id: String in Economy.ITEMS:
		if heaviest == "" or Economy.get_item(id).weight > Economy.get_item(heaviest).weight:
			heaviest = id
	var limit := main.inventory.max_weight * 0.8
	while main.inventory.total_weight() <= limit and main.inventory.add_item(heaviest, 1).added > 0:
		pass
	_steps(2)
	check(main.inventory.total_weight() > limit and main.player.load_scale == 0.85, "%.1f of %.0f kg: load_scale %.2f" %
		[main.inventory.total_weight(), main.inventory.max_weight, main.player.load_scale])
	check(main.readout.load_note.is_visible_in_tree() and "Heavy" in main.hud.satchel_pill.text, "and the overlay says so in amber: \"%s\"" % main.readout.load_note.text)
	_press(KEY_TAB)
	check(main.inventory_ui.is_open(), "Tab opens the satchel")
	_press(KEY_TAB)
	main.inventory.clear()
	_steps(2)
	check(main.player.load_scale == 1.0 and not main.readout.load_note.visible, "emptied, the pace is back")


# Spells

## Stands `kind` in front of the wizard and keeps it from doing anything.
func _set_up(kind := DUMMY, away := 3.0) -> Main.Creatures.Creature:
	main.vitals.reset()
	main.player.cast_cooldown = 0.0
	var at := main.player.ground_pos + main.player.facing * away
	var dummy := main.creatures.spawn(kind, Main._on_ground(Vector2(at.x, at.z)), "hostile")
	dummy.sight = 0.0
	dummy.hp = 50
	return dummy


func _cast_at(dummy: Main.Creatures.Creature, spell: int, ticks: int) -> void:
	main.vitals.active_spell = spell
	main.vitals.set_unlocked_spells(main.Vitals.ALL_OFFENSIVE_SPELLS)
	main.camera_rig.set_mode(CameraRig.Mode.DIORAMA_25D, true)
	main.step(FRAME, Vector2.ZERO, false, dummy.position, true)
	for i in ticks:
		main.step(FRAME, Vector2.ZERO, false, dummy.position)


func _check_spells() -> void:
	title("Spells")
	main.warp_to(4)
	main.creatures.reset()
	main.creatures.on_player_hit_fn = Callable()
	main.choose_spell(4)
	check(main.vitals.active_spell == 0, "a spell not learnt yet cannot be readied")
	main.vitals.set_unlocked_spells(main.Vitals.ALL_OFFENSIVE_SPELLS)
	for i in 5:
		_press(KEY_1 + i as Key)
		check(main.vitals.active_spell == i, "%d readies %s" % [i + 1, main.Vitals.SPELLS[i].name])
	for spell: Array in [[0, "Arcane Bolt"], [1, "Aether Surge"], [4, "Starlight Nova"]]:
		var dummy := _set_up()
		_cast_at(dummy, spell[0], 60)
		check(dummy.hp < 50, "%s hurts a creature: 50 to %d" % [spell[1], dummy.hp])
		main.creatures.reset()
	var caught := _set_up()
	_cast_at(caught, 3, 40)
	check(caught.snared > 0.0, "Aether Snare holds one for another %.1f s" % caught.snared)
	main.creatures.reset()
	var from := main.player.ground_pos
	main.vitals.reset()
	main.vitals.active_spell = 2
	main.step(FRAME, Vector2.ZERO, false, from + main.player.facing * 6.0, true)
	check(main.player.ground_pos.distance_to(from) > 2.0, "Phase Blink carries the wizard %.1f m" % main.player.ground_pos.distance_to(from))
	main.vitals.reset()
	_press(KEY_6)
	check(main.vitals.is_shielded(), "6 raises the Aegis at once")
	var thrust := _set_up(DUMMY, 1.4)
	main.vitals.mana = 0.0
	_cast_at(thrust, 0, 40)
	check(thrust.hp < 50 and main.bolts.is_empty(), "without mana the staff strikes instead: 50 to %d" % thrust.hp)
	main.creatures.reset()
	main.camera_rig.set_mode(CameraRig.Mode.THIRD_PERSON_OTS, true)


# Workshops, plants and the way out

func _check_sanctuary() -> void:
	title("Sanctuary")
	main.warp_to(0)
	for shop in main._workshops:
		main.player.teleport_to(shop.pos + Vector3(1.5, 0, 1.5), 0.0)
		_steps(1)
		_steps(1, true)
		check(main.hub_ui.is_open(), "held F opens the %s" % shop.name)
		main.hub_ui.close()
	check(main._workshops.size() == 3, "three workshops stand in the plaza")
	main.warp_to(2)
	var picked := false
	for grown: Array in main._plants.values():
		if not grown.is_empty() and not picked:
			main.player.teleport_to(grown[0].pos, 0.0)
			_steps(1)
			if main._find_prompt().get("kind", "") != "forage":
				continue
			var had := main.inventory.total_item_count()
			_steps(45, true)
			picked = main.inventory.total_item_count() == had + 1
	check(picked, "a plant of the fen is picked and goes in the satchel")


func _check_waystone() -> void:
	title("Waystones")
	check(main.loot.stones.size() == 6, "six stand in the basin")
	for stone in main.loot.stones:
		main.put_down(stone.at, 0.0)
		main.creatures.reset()
		_steps(1)
		var prompt := main._find_prompt()
		check(prompt.get("kind", "") == "waystone" and prompt.title == stone.name, "%s, %s: %s" % [stone.label, stone.name, prompt.get("detail", "no prompt")])
	var ticks := 0
	while not main.hud.summary_panel.visible and ticks < 600:
		_steps(1, true)
		ticks += 1
	check(absf(ticks * FRAME - 5.0) < 0.1, "F held for %.2f s extracts" % (ticks * FRAME))
	check(main.inventory.used_slots() == 0, "what was carried is banked")
	main.hud.hide_extraction_summary()


# Farnight

func _cold_post_near(at: Vector3) -> Vector3i:
	var keys := main.streamer._cold_within(at, 120.0)
	keys.sort_custom(func(a: Vector3i, b: Vector3i) -> bool: return _away(a, at) < _away(b, at))
	return keys[0]


func _away(key: Vector3i, at: Vector3) -> float:
	return _spot(key).distance_to(Vector2(at.x, at.z))


func _spot(key: Vector3i) -> Vector2:
	var post := main.streamer._post(key)
	return Vector2(post.x, post.z)


## The lamps of the dresser within `reach` that burn, or that do not.
func _lamps(at: Vector3, reach: float, lit: bool) -> Array[Vector3]:
	var found: Array[Vector3] = []
	for lamp in main.dresser.get_lamps():
		if lamp.lit == lit and lamp.pos.distance_to(at) <= reach:
			found.append(lamp.pos)
	return found


func _check_lanterns() -> void:
	title("Farnight lanterns")
	main.warp_to(RIFT)
	_steps(5)
	check(main.lit_lanterns == 0 and main.readout.lamps.text.ends_with(" 0"), "Farnight starts dark: %s" % main.readout.lamps.text)
	check(main._cold_near, "a cold lantern waits by F8")
	_press(KEY_E)
	_steps(2)
	check(main.lit_lanterns == 1 and main.readout.lamps.text.ends_with(" 1"), "E lights it: %s" % main.readout.lamps.text)

	# A road lantern by casting beside it.
	var post := _cold_post_near(main.player.ground_pos)
	main.put_down(_spot(post) + Vector2(2, 0), 0.0)
	main.creatures.reset()
	_steps(2)
	var had := main.lit_lanterns
	main.vitals.reset()
	main.player.cast_cooldown = 0.0
	main.vitals.active_spell = 0
	main.step(FRAME, Vector2.ZERO, false, null, true)
	check(main.streamer.is_lantern_lit(post) and main.lit_lanterns > had, "a spell cast beside a road lantern lights it, %d burn" % main.lit_lanterns)

	# And everything about, so the pocket lamps have something to remember.
	main.warp_to(RIFT)
	main.ignite_around(main.player.ground_pos, 150.0)
	var relit := main.relit_lamps.duplicate()
	var burning := main.lit_lanterns
	check(relit.size() > 0 and burning > relit.size(), "%d lanterns burn, %d of them the dresser's lamps" % [burning, relit.size()])
	main.warp_to(FAR_OFF)
	await _settle_down()
	check(not main.streamer.is_chunk_active(Vector2i(post.x, post.y)) and main.dresser.get_lamps().all(func(lamp: Dictionary) -> bool: return lamp.pos not in relit),
		"back at the hearth their chunks are gone")
	main.warp_to(RIFT)
	_steps(2)
	var lit := _lamps(main.player.ground_pos, 1000.0, true)
	check(relit.all(func(at: Vector3) -> bool: return lit.any(func(other: Vector3) -> bool: return other.distance_to(at) < 0.1)),
		"after a chunk reload all %d lamps burn again" % relit.size())
	check(main.streamer.is_lantern_lit(post) and main.lit_lanterns == burning, "and so do the road lanterns, %d in all" % main.lit_lanterns)


func _check_new_expedition() -> void:
	title("The next expedition")
	main.new_expedition()
	main.warp_to(RIFT)
	_steps(2)
	check(main.lit_lanterns == 0 and main.relit_lamps.is_empty() and main._cold_near, "Farnight is dark again")
	var boss := main.creatures.spawn(HACKER, main.player.ground_pos + Vector3(4, 0, 0), "boss")
	main.creatures.damage_creatures_in_sphere(boss.position, 1.0, 10000)
	_steps(2)
	check(main.purified == ["sector_zero_rift"], "the Hacker Man falls, and the rift is purified")
	var burning := main.lit_lanterns
	check(burning > 0 and not main._cold_near, "%d of its lanterns burn at once" % burning)
	main.new_expedition()
	main.warp_to(RIFT)
	_steps(2)
	check(main.purified.size() == 1 and not main._cold_near and main.lit_lanterns > 0, "and still do an expedition later, %d of them" % main.lit_lanterns)


# The profile

## Two more starts that do save, in a folder of their own.
func _check_profile() -> void:
	title("Profile")
	var home := OS.get_environment("LOCALAPPDATA")
	var stand_in := OS.get_temp_dir().replace("\\", "/").path_join("floppy_verify_%d" % OS.get_process_id())
	OS.set_environment("LOCALAPPDATA", stand_in)
	check(Main.basin_path().begins_with(stand_in) and Economy.default_profile_path().begins_with(stand_in), "saves go to a folder of their own for now")
	Main.persist_profile = true
	_open()
	check(main.purified.is_empty(), "a new profile has nothing purified")
	main.purify("sector_zero_rift")
	main.ledger.gold = 77
	main.ledger.save_profile()
	await _close()
	_open()
	main.warp_to(RIFT)
	_steps(2)
	check(main.purified == ["sector_zero_rift"] and not main._cold_near and main.streamer.is_region_purified("sector_zero_rift"), "started anew, the rift is still purified and lit")
	check(main.ledger.gold == 77, "and the gold is still there")
	await _close()
	Main.persist_profile = false
	OS.set_environment("LOCALAPPDATA", home)
	var folder := stand_in.path_join(Economy.PROFILE_FOLDER)
	for file in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(file))
	DirAccess.remove_absolute(folder)
	DirAccess.remove_absolute(stand_in)
	check(not DirAccess.dir_exists_absolute(stand_in), "and that folder is gone again")


# Counting

func _census() -> Vector2i:
	return Vector2i(int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)))


func _leaks(before: Vector2i) -> String:
	var now := _census() - before
	return "(%d nodes and %d orphans left)" % [now.x, now.y]


func _settle_down() -> void:
	for i in 3:
		await process_frame


func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, text: String) -> void:
	checks += 1
	failures += int(not ok)
	print("  %s  %s" % ["ok  " if ok else "FAIL", text])
