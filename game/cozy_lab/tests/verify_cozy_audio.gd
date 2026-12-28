extends SceneTree
## Headless check of the sound: that the manifest is whole, that every cue has something to
## play, that every call works, and that a tick costs next to nothing.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_audio.gd
##
## Nothing is heard here, so how it sounds is still for ears to judge.
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Audio := preload("res://cozy_lab/scripts/cozy_audio.gd")

const TIME_LIMIT := 60.0
const TICK := 1.0 / 60.0
const TICK_LIMIT_MS := 0.3
const BAKE_LIMIT_MS := 150.0
const FIELDS: Array[String] = ["id", "category", "bus", "spatial", "loop", "variations", "base_db", "pitch_jitter",
	"max_distance", "elevenlabs_prompt", "duration_sec", "file_rel"]
const CATEGORIES: Array[String] = ["environment", "movement", "magic", "crystal", "loot", "extraction"]
const CUES := {
	"environment": ["amb_sanctuary_wind", "amb_root_hollow_woods", "amb_citadel_stone", "amb_waystone_cove",
		"amb_waterfall_rush", "amb_crystal_hum", "amb_brazier_fire", "amb_emerald_fen", "amb_oracle_highlands",
		"amb_briar_deep", "amb_sunken_ruins", "amb_castle_interior", "oracle_hum", "amb_sanctuary_hearth"],
	"movement": ["step_stone", "step_grass", "step_dirt", "step_wood", "step_water", "cloth_rustle", "breath_exert",
		"breath_exhausted"],
	"magic": ["spell_bolt_cast", "spell_surge_cast", "spell_bolt_impact", "spell_shield_up", "spell_shield_block",
		"spell_no_mana", "enemy_skel_step", "enemy_skel_telegraph", "enemy_skel_attack", "enemy_skel_hit",
		"enemy_skel_collapse", "enemy_goblin_rummage", "enemy_goblin_scurry", "guard_halt", "guard_aggro", "guard_clash",
		"goblin_thief_rustle", "goblin_pickpocket_snatch", "goblin_loot_recover", "goblin_war_cry", "goblin_rush_slash",
		"spell_blink", "spell_snare", "spell_nova", "scroll_cast"],
	"crystal": ["crystal_hum_near", "crystal_siphon_start", "crystal_siphon_pulse", "crystal_crack", "crystal_shatter",
		"crystal_pickup"],
	"loot": ["chest_open", "loot_common", "loot_uncommon", "loot_rare", "loot_epic", "loot_legendary", "inv_open",
		"inv_close", "inv_stack", "inv_drop", "inv_full", "forage_pick", "consume_eat", "lore_read", "hub_craft_brew", "hub_upgrade_pack",
		"burrow_stash_open", "safe_pocket_lock"],
	"extraction": ["extract_start", "extract_loop", "extract_threat", "extract_complete", "rep_rank_up"],
}
## The Phase 5 cues: [bus, loop, max_distance, duration_sec]
const PHASE5 := {
	"amb_emerald_fen": ["Ambience", true, 0.0, 16.0], "amb_oracle_highlands": ["Ambience", true, 0.0, 16.0],
	"amb_briar_deep": ["Ambience", true, 0.0, 16.0], "amb_sunken_ruins": ["Ambience", true, 0.0, 16.0],
	"amb_castle_interior": ["Ambience", true, 0.0, 16.0], "oracle_hum": ["Ambience", true, 16.0, 8.0],
	"forage_pick": ["SFX", false, 14.0, 0.6], "consume_eat": ["SFX", false, 0.0, 0.7], "lore_read": ["UI", false, 0.0, 0.9],
	"guard_halt": ["SFX", false, 22.0, 0.8], "guard_aggro": ["SFX", false, 28.0, 1.0], "guard_clash": ["SFX", false, 26.0, 0.6],
	"goblin_thief_rustle": ["SFX", false, 16.0, 0.7], "goblin_pickpocket_snatch": ["SFX", false, 0.0, 0.9],
	"goblin_loot_recover": ["SFX", false, 20.0, 0.9], "goblin_war_cry": ["SFX", false, 28.0, 0.9],
	"goblin_rush_slash": ["SFX", false, 22.0, 0.5],
}
## The Phase 6 cues, the same way
const PHASE6 := {
	"spell_blink": ["SFX", false, 24.0, 0.6], "spell_snare": ["SFX", false, 26.0, 0.9], "spell_nova": ["SFX", false, 36.0, 1.4],
	"scroll_cast": ["SFX", false, 32.0, 1.5], "hub_craft_brew": ["SFX", false, 16.0, 1.1], "hub_upgrade_pack": ["UI", false, 0.0, 1.0],
	"rep_rank_up": ["UI", false, 0.0, 1.8], "burrow_stash_open": ["SFX", false, 18.0, 1.0], "safe_pocket_lock": ["UI", false, 0.0, 0.5],
	"amb_sanctuary_hearth": ["Ambience", true, 14.0, 8.0],
}
const TAKES := {"step_stone": 3, "step_grass": 3, "step_dirt": 3, "step_wood": 3, "step_water": 2,
	"spell_bolt_cast": 2, "spell_bolt_impact": 2, "crystal_crack": 3}
const TIERS: Array[String] = ["common", "uncommon", "rare", "epic", "legendary"]
const REGIONS := {"sanctuary": "amb_sanctuary_wind", "citadel": "amb_citadel_stone",
	"root_hollow": "amb_root_hollow_woods", "emerald_fen": "amb_emerald_fen", "oracle_highlands": "amb_oracle_highlands",
	"briar_deep": "amb_briar_deep", "sunken_ruins": "amb_sunken_ruins", "waystone_cove": "amb_waystone_cove"}
const EAR := Vector3(0, 1.5, 0)
const NEAR := Vector3(1, 0, 1)
const FIRE := Vector3(-2, 1, 0)
const ORB := Vector3(3, 2, -1)
const HEARTH := Vector3(5.4, 0.4, 3)


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


## The same with no file at all to play.
class Bare extends Audio:
	func _load_files(_cue: Cue, _listings: Dictionary) -> Array[AudioStream]:
		return []


var watch := Watch.new()
var failures := 0
var audio: Audio


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	# As in the game: the world lives in a SubViewport, which starts out deaf.
	var view := SubViewport.new()
	view.own_world_3d = true
	root.add_child(view)
	audio = Audio.new()
	view.add_child(audio)
	_fire_everything() # Before setup() nothing may break.
	check(audio.events_fired == 0, "calls before setup() do nothing")
	var began := Time.get_ticks_usec()
	audio.setup()
	print("  set up in %.1f ms, of which the bake is %.1f" % [(Time.get_ticks_usec() - began) / 1000.0, audio.bake_ms])
	await process_frame

	_check_manifest()
	_check_build(view)
	_check_sounds(audio)
	_check_buses()
	_check_regions()
	_check_indoors()
	_check_hearth()
	_check_events()
	_check_breathing()
	_check_crystal()
	_check_extraction()
	_check_voices()
	_check_music()
	_check_ascii()
	_check_lines()
	_check_bare(view)
	_check_time()

	title("engine")
	print("  stats ", audio.get_stats())
	check(audio.get_stats().unknown_events == 0, "every event was known")
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	watch.lines.clear()
	for k in 3:
		audio.play_ui_event("no such event")
	check(watch.lines.size() == 1 and audio.get_stats().unknown_events == 1, "an unknown event warns once")
	check(audio.play_voice("nobody").is_empty() and audio.get_stats().unknown_events == 2, "and so does an unknown voice line")

	view.free()
	# The mixer lets go of the last sounds a little later.
	await create_timer(0.2).timeout
	print("\nALL OK" if failures == 0 else "\n%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


func _check_manifest() -> void:
	title("manifest")
	var json := JSON.new()
	check(json.parse(FileAccess.get_file_as_string(Audio.MANIFEST)) == OK, "parses")
	var rows: Array = json.data.cues
	check(rows.size() >= 35 and rows.size() == audio.get_stats().manifest_cues, "has %d cues, and all were read" % rows.size())
	var by_id := {}
	var wrong: Array[String] = []
	for row: Dictionary in rows:
		by_id[row.id] = row
		if not row.has_all(FIELDS) or not CATEGORIES.has(row.category) or not Audio.BUSES.has(row.bus) \
				or row.elevenlabs_prompt.length() < 20 or row.duration_sec < 0.5 or row.duration_sec > 30.0 \
				or row.spatial != (row.max_distance > 0.0) or row.file_rel.get_file().get_basename() != row.id:
			wrong.append(row.id)
	check(wrong.is_empty(), "every cue is complete and in range %s" % [wrong])
	check(by_id.size() == rows.size(), "no id comes twice")
	for category: String in CUES:
		var missing: Array = CUES[category].filter(func(id: String) -> bool: return by_id.get(id, {}).get("category") != category)
		check(missing.is_empty(), "%s has all %d asked for %s" % [category, CUES[category].size(), missing])
	check(TAKES.keys().all(func(id: String) -> bool: return by_id[id].variations == TAKES[id]), "variations are as asked")
	wrong.clear()
	for id: String in PHASE5:
		var row: Dictionary = by_id.get(id, {})
		if [row.get("bus"), row.get("loop"), row.get("max_distance"), row.get("duration_sec")] != PHASE5[id]:
			wrong.append(id)
	check(wrong.is_empty() and rows.size() == 68 + PHASE6.size(), "all %d Phase 5 cues are as asked %s" % [PHASE5.size(), wrong])
	wrong.clear()
	for id: String in PHASE6:
		var row: Dictionary = by_id.get(id, {})
		if [row.get("bus"), row.get("loop"), row.get("max_distance"), row.get("duration_sec")] != PHASE6[id]:
			wrong.append(id)
	check(wrong.is_empty() and PHASE6.size() == 10, "all %d Phase 6 cues are as asked %s" % [PHASE6.size(), wrong])
	check(REGIONS.size() == 8 and Audio.REGION_BEDS == REGIONS, "all %d regions have a bed" % REGIONS.size())


func _check_build(view: SubViewport) -> void:
	title("build")
	check(audio.name == "CozyAudio" and audio.transform == Transform3D.IDENTITY, "CozyAudio stands at the origin")
	check(view.audio_listener_enable_3d and audio.get_node("Ear").is_current(), "the viewport can hear")
	check(audio.find_children("Voice*", "AudioStreamPlayer3D", false, false).size() == 16, "16 voices in space")
	check(audio.find_children("Voice*", "AudioStreamPlayer", false, false).size() == 6, "6 flat voices")
	var stats := audio.get_stats()
	check(stats.loaded_external + stats.procedural_fallbacks == stats.manifest_cues,
		"%d cues from files, %d synthesized" % [stats.loaded_external, stats.procedural_fallbacks])
	check(stats.bake_ms < BAKE_LIMIT_MS, "baked in %.1f ms" % stats.bake_ms)
	var loops: Array = audio._cues.values().filter(func(c: Audio.Cue) -> bool: return c.loop).map(func(c: Audio.Cue) -> String: return c.id)
	loops.sort()
	var beds := audio.beds.keys()
	beds.sort()
	check(loops == beds, "all %d loops have a player" % beds.size())
	var nodes := audio.get_child_count()
	audio.setup(Vector3(1, 2, 3))
	check(audio.get_child_count() == nodes, "a second setup adds nothing")
	audio.setup()


func _check_sounds(source: Audio) -> void:
	title("sounds")
	var seen := {}
	var rough: Array[String] = []
	var clicks: Array[String] = []
	var quiet: Array[String] = []
	var seconds := 0.0
	var count := 0
	for cue: Audio.Cue in source._cues.values() + source._music + source._cyber.values() + source._lines:
		check_quiet(cue.streams.size() >= 1, "%s has a sound" % cue.id)
		for k in cue.streams.size():
			count += 1
			seconds += cue.streams[k].get_length()
			var sound := cue.streams[k] as AudioStreamWAV
			if sound == null or cue.external:
				continue # A file from outside is not ours to judge.
			var title_of := "%s %d" % [cue.id, k + 1]
			if sound.format != AudioStreamWAV.FORMAT_16_BITS or sound.mix_rate != 22050 or sound.stereo \
					or (sound.loop_mode == AudioStreamWAV.LOOP_FORWARD) != cue.loop:
				rough.append(title_of)
			var d := sound.data
			seen[d] = true
			var n := d.size() / 2
			if cue.loop and sound.loop_end != n:
				rough.append(title_of)
			var peak := 0
			var energy := 0.0
			var jump := 0
			for i in range(1, n):
				var now := d.decode_s16(i * 2)
				peak = maxi(peak, absi(now))
				energy += now * now
				jump = maxi(jump, absi(now - d.decode_s16(i * 2 - 2)))
			if peak < 32000 or sqrt(energy / n) < 300.0:
				quiet.append("%s peak %d rms %d" % [title_of, peak, sqrt(energy / n)])
			# A loop may step no more where it closes than it does elsewhere.
			var first := absi(d.decode_s16(0))
			var last := absi(d.decode_s16(n * 2 - 2))
			if absi(d.decode_s16(0) - d.decode_s16(n * 2 - 2)) > jump if cue.loop else maxi(first, last) > 400:
				clicks.append("%s %d %d" % [title_of, first, last])
	check(rough.is_empty(), "all are 16-bit mono at 22050 Hz, looped where they should be %s" % [rough])
	check(quiet.is_empty(), "none is silent, all peak at full scale %s" % [quiet])
	check(clicks.is_empty(), "none starts, ends or loops with a click %s" % [clicks])
	if source._loaded == 0:
		check(seen.size() == count, "all %d differ" % count)
	print("  %.1f s of sound in all" % seconds)


func _check_buses() -> void:
	title("buses")
	for bus in Audio.BUSES:
		var at := AudioServer.get_bus_index(bus)
		check(at >= 0 and (at == 0 or AudioServer.get_bus_send(at) == "Master"), "%s exists and feeds Master" % bus)
		var wrong := 0
		for level: float in [0.0, 0.25, 0.5, 1.0]:
			audio.set_bus_volume(bus, level)
			wrong += int(absf(db_to_linear(AudioServer.get_bus_volume_db(at)) - level) > 0.001 or audio.get_bus_volumes()[bus] != level)
		check(wrong == 0, "%s goes 0 to 1" % bus)
	audio.set_bus_volume("SFX", 7.0)
	check(audio.get_bus_volumes().SFX == 1.0, "is held to 1")
	audio.set_bus_volume("SFX", -1.0)
	check(audio.get_bus_volumes().SFX == 0.0, "and to 0")
	audio.set_bus_volume("SFX", 1.0)
	check(audio.get_bus_volumes().size() == 5 and audio.get_stats().buses.size() == 5, "there are five")
	audio.mute_audio(true)
	check(AudioServer.is_bus_mute(0), "mutes")
	audio.mute_audio(false)
	check(not AudioServer.is_bus_mute(0), "and unmutes")


func _check_regions() -> void:
	title("regions")
	for region: String in REGIONS:
		_steps(20, region)
		var playing := _beds().filter(func(id: String) -> bool: return REGIONS.values().has(id))
		check(playing.has(REGIONS[region]) and (playing.size() == 2 or region == "sanctuary"), "%s fades in over the last" % region)
		_steps(150, region)
		playing = _beds().filter(func(id: String) -> bool: return REGIONS.values().has(id))
		check(playing == [REGIONS[region]], "then plays alone")
	_steps(60, "nowhere")
	check(audio.region == "waystone_cove" and _beds().has("amb_waystone_cove"), "an unknown region changes nothing")
	check(audio.beds.amb_waterfall_rush.player.position == Vector3(4.5, -0.5, 2.5) and _beds().has("amb_waterfall_rush"), "the waterfall is in its place")
	check(not _beds().has("amb_brazier_fire"), "no fire, no crackle")
	_steps(60, "citadel", FIRE)
	var fire: Audio.Bed = audio.beds.amb_brazier_fire
	check(fire.gain == 1.0 and fire.player.position == FIRE, "a fire crackles where it burns")
	_steps(5, "citadel", -FIRE)
	check(fire.gain < 1.0 and fire.player.position == FIRE, "and fades before it moves to the next")
	_steps(90, "citadel", -FIRE)
	check(fire.gain == 1.0 and fire.player.position == -FIRE, "which it does")
	check(audio.get_node("Ear").position == EAR, "the ear follows the listener")


## The castle turns the region down and brings up its own beds.
func _check_indoors() -> void:
	title("indoors")
	var outside: Audio.Bed = audio.beds.amb_citadel_stone
	var hall: Audio.Bed = audio.beds.amb_castle_interior
	var orb: Audio.Bed = audio.beds.oracle_hum
	audio._clock = 0.0 # The swell is the same both times, so the two levels compare.
	_steps(200, "citadel")
	check(hall.gain == 0.0 and orb.gain == 0.0, "nothing of the castle outdoors")
	var full := outside.gain
	audio.set_indoor_floor(1, ORB)
	audio._clock = 0.0
	var jump := 0.0
	for k in 200:
		var was := outside.gain
		_steps(1, "citadel")
		jump = maxf(jump, absf(outside.gain - was))
		if k == 20:
			check(hall.gain > 0.0 and hall.gain < 1.0 and outside.gain < full, "the hall fades in as the region fades down")
	check(jump < 0.02, "without a jump")
	var drop := linear_to_db(outside.gain / full)
	check(outside.player.playing and absf(drop + 10.0) < 0.1, "the region is at %.1f dB" % drop)
	for floor_idx: int in [1, 2, 3]:
		audio.set_indoor_floor(floor_idx, ORB)
		_steps(150, "citadel")
		check(hall.gain == 1.0 and hall.player.playing and orb.gain == (1.0 if floor_idx == 3 else 0.0),
			"floor %d has the hall %s" % [floor_idx, "and the orb" if floor_idx == 3 else "alone"])
	check(orb.player.position == ORB and orb.player.playing, "the orb hums where it hangs")
	_steps(150, "emerald_fen")
	check(audio.beds.amb_emerald_fen.gain > 0.0 and audio.beds.amb_emerald_fen.gain < 0.4 and outside.gain == 0.0, "another region is as quiet")
	audio.set_indoor_floor(2)
	_steps(150, "citadel")
	check(orb.gain == 0.0 and hall.gain == 1.0, "the orb stays behind on the way down")
	audio.set_indoor_floor(3)
	_steps(90, "citadel")
	check(orb.player.position.is_equal_approx(Vector3(18.0, 11.4, -20.0)), "and is in the sanctum unless told otherwise")
	audio.set_indoor_floor(0)
	_steps(200, "citadel")
	check(hall.gain == 0.0 and not hall.player.playing and orb.gain == 0.0 and outside.gain > 0.7, "outdoors the region is back, alone")


func _check_hearth() -> void:
	title("hearth")
	var hearth: Audio.Bed = audio.beds.amb_sanctuary_hearth
	var burn := func(times: int, pos: Vector3, level: float) -> void:
		for k in times:
			audio.update_sanctuary_hearth(pos, level)
			_steps(1, "sanctuary")
	_steps(30, "sanctuary")
	check(hearth.gain == 0.0 and not hearth.player.playing, "cold until asked for")
	burn.call(10, HEARTH, 1.0)
	check(hearth.gain > 0.0 and hearth.gain < 1.0, "it fades in")
	burn.call(60, HEARTH, 1.0)
	check(hearth.gain == 1.0 and hearth.player.playing and hearth.player.position == HEARTH and hearth.player.max_distance == 14.0,
		"and burns where it stands")
	burn.call(60, HEARTH, 0.4)
	check(is_equal_approx(hearth.gain, 0.4), "as low as it is told")
	burn.call(60, HEARTH, 7.0)
	check(hearth.gain == 1.0, "and never above full")
	_steps(90, "sanctuary")
	check(hearth.gain == 0.0 and not hearth.player.playing, "it goes out when the calls stop")


## Every event of the contract, each of which must play a sound.
func _check_events() -> void:
	title("events")
	for surface: String in ["stone", "grass", "dirt", "wood", "water"]:
		_plays("footstep on %s" % surface, func() -> void: audio.play_footstep(surface, NEAR, false), "step_" + surface)
	for pair: Array in [["charge", "spell_charge"], ["cast", "spell_bolt_cast"], ["impact", "spell_bolt_impact"],
			["shield_up", "spell_shield_up"], ["shield_block", "spell_shield_block"], ["no_mana", "spell_no_mana"]]:
		_plays("spell %s" % pair[0], func() -> void: audio.play_spell_event(pair[0], "arcane_bolt", NEAR), pair[1])
	_plays("surge cast", func() -> void: audio.play_spell_event("cast", "aether_surge", NEAR), "spell_surge_cast")
	for event: String in ["siphon_start", "crack", "shatter", "pickup"]:
		for tier in TIERS:
			_plays("%s crystal %s" % [tier, event], func() -> void: audio.play_crystal_event(event, tier, NEAR), "crystal_" + event)
	for tier in TIERS:
		_plays("%s discovery" % tier, func() -> void: audio.play_loot_event("discover", tier, NEAR), "loot_" + tier)
	for pair: Array in [["chest_open", "chest_open"], ["pickup", "inv_stack"], ["stack", "inv_stack"], ["drop", "inv_drop"], ["full", "inv_full"]]:
		_plays("loot %s" % pair[0], func() -> void: audio.play_loot_event(pair[0], "rare", NEAR), pair[1])
	for pair: Array in [["inv_open", "inv_open"], ["inv_close", "inv_close"], ["inv_stack", "inv_stack"], ["inv_drop", "inv_drop"],
			["inv_full", "inv_full"], ["click", "ui_click"], ["sort", "inv_stack"], ["extract_complete", "extract_complete"]]:
		_plays("ui %s" % pair[0], func() -> void: audio.play_ui_event(pair[0]), pair[1])
	for pair: Array in [["step", "enemy_skel_step"], ["telegraph", "enemy_skel_telegraph"], ["attack", "enemy_skel_attack"],
			["hit", "enemy_skel_hit"], ["collapse", "enemy_skel_collapse"]]:
		_plays("skeleton %s" % pair[0], func() -> void: audio.play_creature_event(pair[0], "skeleton", NEAR), pair[1])
	for pair: Array in [["goblin_scurry", "enemy_goblin_scurry"], ["goblin_rummage", "enemy_goblin_rummage"],
			["step", "step_grass"], ["hit", "enemy_goblin_scurry"]]:
		_plays("goblin %s" % pair[0], func() -> void: audio.play_creature_event(pair[0], "goblin", NEAR), pair[1])
	for pair: Array in [["thief_rustle", "goblin_thief_rustle"], ["pickpocket", "goblin_pickpocket_snatch"],
			["loot_recover", "goblin_loot_recover"], ["war_cry", "goblin_war_cry"], ["rush_slash", "goblin_rush_slash"]]:
		_plays("goblin %s" % pair[0], func() -> void: audio.play_creature_event(pair[0], "goblin", NEAR), pair[1])
	_plays("a theft far from the ear", func() -> void: audio.play_creature_event("pickpocket", "goblin", EAR + Vector3(500, 0, 0)), "goblin_pickpocket_snatch")
	for pair: Array in [["halt", "guard_halt"], ["aggro", "guard_aggro"], ["clash", "guard_clash"], ["step", "step_stone"],
			["hit", "guard_clash"], ["collapse", "guard_clash"]]:
		_plays("guard %s" % pair[0], func() -> void: audio.play_guard_event(pair[0], NEAR), pair[1])
	for pair: Array in [["pick", "forage_pick"], ["consume", "consume_eat"], ["lore", "lore_read"]]:
		_plays("forage %s" % pair[0], func() -> void: audio.play_forage_event(pair[0], NEAR), pair[1])
	for pair: Array in [["blink", "spell_blink", "phase_blink"], ["snare", "spell_snare", "aether_snare"],
			["nova", "spell_nova", "starlight_nova"], ["scroll", "scroll_cast", "scroll_chain_surge"]]:
		_plays("spell %s" % pair[0], func() -> void: audio.play_spell_event(pair[0], pair[2], NEAR), pair[1])
		_plays("casting %s" % pair[2], func() -> void: audio.play_spell_event("cast", pair[2], NEAR), pair[1])
	for pair: Array in [["craft_brew", "hub_craft_brew"], ["upgrade_pack", "hub_upgrade_pack"], ["rep_rank_up", "rep_rank_up"],
			["burrow_open", "burrow_stash_open"], ["safe_lock", "safe_pocket_lock"], ["buy", "inv_stack"], ["sell", "inv_stack"]]:
		_plays("hub %s" % pair[0], func() -> void: audio.play_hub_event(pair[0], NEAR), pair[1])
	for pair: Array in [["upgrade_pack", "hub_upgrade_pack"], ["rep_rank_up", "rep_rank_up"], ["safe_lock", "safe_pocket_lock"]]:
		_plays("hub %s with no place" % pair[0], func() -> void: audio.play_hub_event(pair[0]), pair[1])
	var before := audio.events_fired
	for k in 4:
		audio.play_footstep("stone", Vector3(k, 0, 0), true)
	check(audio.events_fired - before >= 6, "sprinting stirs the cloak")
	before = audio.events_fired
	audio.play_footstep("stone", Vector3(3, 0, 1), false)
	check(audio.events_fired - before == 2, "and so does a sharp turn")


func _check_breathing() -> void:
	title("breathing")
	var level := func(stamina: float, exhausted: bool) -> Array:
		for k in 90:
			audio.update_breathing(TICK, stamina, exhausted)
			audio.step(TICK, EAR, "sanctuary", 1.0)
		return [audio.beds.breath_exert.gain, audio.beds.breath_exhausted.gain]
	var rested: Array = level.call(1.0, false)
	var working: Array = level.call(0.35, false)
	var spent: Array = level.call(0.05, false)
	var beaten: Array = level.call(0.0, true)
	check(rested == [0.0, 0.0], "none at full stamina")
	check(working[0] > 0.0 and spent[0] > working[0] and spent[1] == 0.0, "grows as stamina falls: %.2f, %.2f" % [working[0], spent[0]])
	check(beaten[0] == 0.0 and beaten[1] > 0.9, "exhaustion takes over")
	check(level.call(0.9, false) == [0.0, 0.0], "and passes")


func _check_crystal() -> void:
	title("crystal")
	var siphon: Audio.Bed = audio.beds.crystal_siphon_pulse
	audio.update_crystal_audio(TICK, 40.0, "rare", false, 0.0, NEAR)
	_steps(1, "citadel")
	check(not _beds().has("amb_crystal_hum") and not _beds().has("crystal_hum_near"), "too far to hear")
	for k in 60:
		audio.update_crystal_audio(TICK, 1.0, "rare", false, 0.0, NEAR)
		_steps(1, "citadel")
	check(_beds().has("amb_crystal_hum") and _beds().has("crystal_hum_near") and not _beds().has("crystal_siphon_pulse"), "hums when near")
	audio.play_crystal_event("siphon_start", "rare", NEAR)
	var falls := 0
	var was := 0.0
	var first := 0.0
	for k in 121:
		audio.update_crystal_audio(TICK, 1.0, "rare", true, k / 120.0, NEAR)
		_steps(1, "citadel")
		falls += int(siphon.player.pitch_scale <= was)
		was = siphon.player.pitch_scale
		first = was if k == 0 else first
	check(falls == 0 and is_equal_approx(first, 0.85) and is_equal_approx(was, 1.45), "the siphon climbs from %.2f to %.2f" % [first, was])
	var cue: Audio.Cue = audio._cues.crystal_crack
	var takes: Array[int] = []
	for k in 4:
		audio.play_crystal_event("crack", "rare", NEAR)
		takes.append(cue.streams.find(_newest().stream))
	check(takes == [0, 1, 2, 2] or audio._loaded > 0, "each crack is worse than the last")
	audio.play_crystal_event("shatter", "rare", NEAR)
	_steps(60, "citadel")
	check(_beds().filter(func(id: String) -> bool: return id.contains("crystal")).is_empty(), "all fade when the calls stop")


func _check_extraction() -> void:
	title("extraction")
	var before := audio.events_fired
	var pitches: Array[float] = []
	for k in 121:
		audio.update_extraction_audio(TICK, true, k / 120.0, k > 60, NEAR)
		_steps(1, "waystone_cove")
		pitches.append(audio.beds.extract_loop.player.pitch_scale)
		if k == 60:
			check(_beds().has("extract_loop") and not _beds().has("extract_threat"), "no warning while alone")
	check(audio.events_fired - before == 1, "the start sounds once")
	check(pitches[0] < pitches[60] and pitches[60] < pitches[120], "the portal climbs from %.2f to %.2f" % [pitches[0], pitches[120]])
	check(_beds().has("extract_threat"), "warns of a threat")
	for k in 60:
		audio.update_extraction_audio(TICK, false, 0.0, false, NEAR)
		_steps(1, "waystone_cove")
	check(not _beds().has("extract_loop") and not _beds().has("extract_threat"), "and stops when broken off")


func _check_voices() -> void:
	title("voices")
	for k in 40:
		audio.play_creature_event("collapse", "skeleton", NEAR)
	for k in 40:
		audio.play_ui_event("extract_complete")
	check(audio.get_stats().active_spatial_voices == 16, "80 sounds at once keep to the pool")
	audio.play_footstep("stone", NEAR, false)
	audio.play_spell_event("cast", "aether_surge", NEAR)
	check(_voices("step_stone") == 0 and _voices("spell_surge_cast") == 1, "a footstep gives way first")
	var before := _newest()
	audio.play_creature_event("step", "skeleton", EAR + Vector3(500, 0, 0))
	check(_newest() == before, "what is out of earshot takes no voice")
	var cue: Audio.Cue = audio._cues.step_grass
	var twice := 0
	var was := -1
	for k in 60:
		var now := cue.pick()
		twice += int(now == was and cue.streams.size() > 1)
		was = now
	check(twice == 0, "no variation comes twice running")


func _check_music() -> void:
	title("music")
	var styles := audio.get_music_styles()
	check(styles.map(func(s: Dictionary) -> String: return s.id) == Audio.MUSIC_STYLES and styles.size() == 4, "four styles")
	check(styles.all(func(s: Dictionary) -> bool: return s.index == styles.find(s) and s.label != "" and s.name != ""), "each with a label and a name")
	var player := audio.music_player
	check(player.name == "MusicPlayer" and player.bus == "Music" and not audio.beds.has("music_sparse"), "one player on the Music bus, not among the loops")
	var tracks: Array[AudioStream] = []
	for track in audio._music:
		tracks.append(track.streams[0])
	audio.set_tension_active(false)
	_steps(120, "sanctuary")
	check(audio.get_music_style() == styles[0] and player.playing and player.stream == tracks[0], "the first plays without being asked")
	check(is_equal_approx(player.volume_db, audio._music[0].base_db), "at %.0f dB" % player.volume_db)
	for k: int in [1, 2]:
		var picked := audio.cycle_music_style()
		_steps(10, "sanctuary")
		var fades := player.stream == tracks[k - 1] and player.volume_db < audio._music[k - 1].base_db
		_steps(150, "sanctuary")
		check(picked == styles[k] and audio.get_stats().music_style == picked.id and fades and player.playing and player.stream == tracks[k],
			"%s fades in after the last fades out" % picked.name)

	check(audio.cycle_music_style() == styles[3], "the fourth is for tension")
	_steps(300, "sanctuary")
	check(not player.playing, "and silent without any")
	audio.set_tension_active(true)
	var loudness: Array[float] = []
	for k in 120:
		_steps(1, "sanctuary")
		loudness.append(player.volume_db)
	var steady := range(1, 120).all(func(k: int) -> bool: return loudness[k] >= loudness[k - 1])
	check(player.playing and player.stream == tracks[3] and steady and loudness[10] < loudness[100] - 6.0, "danger brings it up, %.0f to %.0f dB" % [loudness[0], loudness[-1]])
	audio.set_tension_active(false)
	_steps(60, "sanctuary")
	check(player.playing and player.volume_db < loudness[-1], "it lingers when the danger is past")
	_steps(180, "sanctuary")
	check(not player.playing, "and then is gone")
	check(audio.cycle_music_style() == styles[0], "after the last comes the first")
	check(audio.set_music_style(-1) == styles[3] and audio.set_music_style(6) == styles[2] and audio.set_music_style(0) == styles[0], "any index wraps round")

	_steps(300, "sanctuary")
	var full := player.volume_db
	for k in 90:
		audio.step(TICK, EAR, "sanctuary", 1.0)
	check(is_equal_approx(player.volume_db, full - 3.0), "3 dB down in first person")
	_steps(90, "sanctuary")
	audio.play_voice()
	_steps(60, "sanctuary")
	check(is_equal_approx(player.volume_db, full - 3.0), "and under a voice line")
	audio.voice_player.stop()
	_steps(60, "sanctuary")
	check(is_equal_approx(player.volume_db, full), "and back up")


func _check_ascii() -> void:
	title("ASCII layer")
	var modes := Audio.AsciiAudioMode
	check(audio.get_ascii_audio_mode() == {"override_mode": modes.AUTO, "effective_mode": modes.FRACTURE, "label": "Auto [G]", "effective_label": "Fracture"},
		"starts on Auto, which is Fracture under subtle ASCII")
	var made: Array[int] = []
	for visual in 3:
		audio.set_visual_ascii_mode(visual)
		made.append(audio.get_ascii_audio_mode().effective_mode)
	check(made == [modes.FRACTURE, modes.CYBER_OCCULT, modes.ORGANIC], "Auto follows Subtle, Vibrant and Off")
	var held := true
	for mode: int in [modes.ORGANIC, modes.FRACTURE, modes.CYBER_OCCULT]:
		var told := audio.set_ascii_audio_mode(mode)
		for visual in 3:
			audio.set_visual_ascii_mode(visual)
			held = held and audio.get_ascii_audio_mode() == told and told.effective_mode == mode and told.label == told.effective_label
	check(held, "a mode picked by hand stays, whatever the picture does")
	check(audio.set_ascii_audio_mode(9).override_mode == modes.CYBER_OCCULT and audio.set_ascii_audio_mode(-1).override_mode == modes.AUTO, "and is held to the four there are")

	check(audio._cyber.size() == 4, "four sounds have another for it")
	var calls := {
		"spell_bolt_cast": func() -> void: audio.play_spell_event("cast", "arcane_bolt", NEAR),
		"crystal_siphon_start": func() -> void: audio.play_crystal_event("siphon_start", "rare", NEAR),
		"extract_start": func() -> void:
			audio.update_extraction_audio(TICK, false, 0.0, false, NEAR)
			audio.update_extraction_audio(TICK, true, 0.0, false, NEAR),
		"inv_open": func() -> void: audio.play_ui_event("inv_open"),
	}
	for id: String in calls:
		var right := true
		for mode: int in [modes.ORGANIC, modes.FRACTURE, modes.CYBER_OCCULT]:
			audio.set_ascii_audio_mode(mode)
			calls[id].call()
			var cue: Audio.Cue = audio._cyber[id] if mode == modes.CYBER_OCCULT else audio._cues[id]
			right = right and cue.streams.has(_newest().stream) and _newest().bus == cue.bus
		check(right, "%s gives way to %s under Cyber-Occult alone" % [id, audio._cyber[id].id])
	check(audio.get_stats().ascii_audio_mode == "Cyber-Occult", "as the stats say")
	_plays("a footstep still", func() -> void: audio.play_footstep("stone", NEAR, false), "step_stone")
	audio.update_extraction_audio(TICK, false, 0.0, false, NEAR)
	audio.set_ascii_audio_mode(modes.AUTO)
	audio.set_visual_ascii_mode(0)


func _check_lines() -> void:
	title("voice lines")
	var lines := audio.get_voice_lines()
	check(lines.size() == 6 and lines.all(func(l: Dictionary) -> bool: return l.label != "" and l.speaker != ""), "six, each with a label and a speaker")
	check(audio.voice_player.name == "VoicePlayer" and audio.voice_player.bus == "SFX", "one player on the SFX bus")
	audio._next_line = 0
	var said: Array[Dictionary] = []
	var streams := {}
	for k in 7:
		said.append(audio.cycle_voice_test())
		streams[audio.voice_player.stream] = audio.voice_player.playing
	check(said.slice(0, 6) == lines and said[6] == lines[0], "the test goes through them and round again")
	check(streams.size() == 6 and streams.values().all(func(on: bool) -> bool: return on), "each with its own sound")
	check(audio.play_voice("voice_wizard_chant") == lines[4] and audio.voice_player.stream == audio._lines[4].streams[0], "one can be asked for")
	check(audio.play_voice() == lines[1], "which does not disturb the turn")
	audio.voice_player.stop()
	var stats := audio.get_stats()
	print("  from files: %d tracks, %d lines, %d Cyber-Occult sounds" % [stats.music_loaded, stats.voices_loaded, stats.cyber_loaded])
	check(stats.voices_loaded == lines.filter(func(l: Dictionary) -> bool: return l.external).size(), "the stats count the files")


## What is left when not one file is there.
func _check_bare(view: SubViewport) -> void:
	title("without files")
	var usual := audio
	audio = Bare.new()
	view.add_child(audio)
	audio.setup()
	var stats := audio.get_stats()
	check(stats.loaded_external + stats.music_loaded + stats.voices_loaded + stats.cyber_loaded == 0 and stats.procedural_fallbacks == stats.manifest_cues, "everything is synthesized")
	check(stats.bake_ms < BAKE_LIMIT_MS, "baked in %.1f ms" % stats.bake_ms)
	var long := PHASE5.keys().filter(func(id: String) -> bool: return PHASE5[id][1] and audio._cues[id].streams[0].get_length() > 2.01)
	check(long.is_empty(), "the Phase 5 loops are short %s" % [long])
	var short := PHASE6.keys().filter(func(id: String) -> bool: return audio._cues[id].streams[0].get_length() < (2.0 if PHASE6[id][1] else PHASE6[id][3] - 0.01))
	check(short.is_empty(), "the Phase 6 cues are drawn in full %s" % [short])
	_check_sounds(audio)
	_check_music()
	_check_ascii()
	_check_lines()
	audio.free()
	audio = usual
	audio.get_node("Ear").make_current()


func _check_time() -> void:
	title("time")
	_time("quiet tick", func(_k: int) -> void: audio.step(TICK, EAR, "sanctuary"))
	audio.set_indoor_floor(3, ORB)
	_time("tick with every loop going", func(k: int) -> void:
		audio.update_breathing(TICK, 0.1, k % 400 < 200)
		audio.update_crystal_audio(TICK, 1.0, "epic", true, fposmod(k * 0.005, 1.0), NEAR)
		audio.update_extraction_audio(TICK, true, fposmod(k * 0.002, 1.0), true, NEAR)
		audio.update_sanctuary_hearth(HEARTH)
		audio.step(TICK, EAR, REGIONS.keys()[(k / 300) % REGIONS.size()], 1.0, FIRE))
	audio.set_indoor_floor(0)
	_time("a footstep and a bolt", func(_k: int) -> void:
		audio.play_footstep("stone", NEAR, true)
		audio.play_spell_event("cast", "arcane_bolt", NEAR))


# Helpers

func _fire_everything() -> void:
	audio.step(TICK, EAR, "sanctuary", 0.5, FIRE)
	audio.play_footstep("stone", NEAR, true)
	audio.update_breathing(TICK, 0.2, true)
	audio.play_spell_event("cast", "arcane_bolt", NEAR)
	audio.update_crystal_audio(TICK, 1.0, "rare", true, 0.5, NEAR)
	audio.update_crystal_audio(TICK, 1.0, "rare", false, 0.5, NEAR)
	audio.play_crystal_event("crack", "rare", NEAR)
	audio.play_loot_event("discover", "rare", NEAR)
	audio.play_ui_event("click")
	audio.play_creature_event("step", "skeleton", NEAR)
	audio.play_creature_event("pickpocket", "goblin", NEAR)
	audio.play_guard_event("halt", NEAR)
	audio.play_forage_event("consume")
	audio.play_spell_event("nova", "starlight_nova", NEAR)
	audio.play_hub_event("craft_brew", NEAR)
	audio.update_sanctuary_hearth(HEARTH)
	audio.set_indoor_floor(3, ORB)
	audio.set_indoor_floor(0)
	audio.update_extraction_audio(TICK, true, 0.5, true, NEAR)
	audio.update_extraction_audio(TICK, false, 0.0, false, NEAR)
	audio.set_tension_active(true)
	audio.set_tension_active(false)
	audio.cycle_music_style()
	audio.set_music_style(0)
	audio.get_music_styles()
	audio.set_visual_ascii_mode(0)
	audio.set_ascii_audio_mode(0)
	audio.play_voice()
	audio.play_voice("voice_wizard_chant")
	audio.get_voice_lines()


func _steps(times: int, region: String, fire := Vector3.ZERO) -> void:
	for k in times:
		audio.step(TICK, EAR, region, 0.0, fire)


func _beds() -> Array:
	return audio.get_stats().active_beds


func _newest() -> Node:
	var best: Audio.Voice = audio._spatial[0]
	for voice: Audio.Voice in audio._spatial + audio._flat:
		if voice.born > best.born:
			best = voice
	return best.player


func _voices(id: String) -> int:
	var count := 0
	for voice: Audio.Voice in audio._spatial + audio._flat:
		count += int(voice.player.playing and audio._cues[id].streams.has(voice.player.stream))
	return count


## One call must start one more event, on the right cue, on that cue's bus.
func _plays(what: String, job: Callable, id: String) -> void:
	var before := audio.events_fired
	job.call()
	var cue: Audio.Cue = audio._cues[id]
	check(audio.events_fired > before and _voices(id) > 0
		and (_newest().bus == cue.bus and _newest().playing), "%s plays %s" % [what, id])


func _time(what: String, job: Callable) -> void:
	const TIMES := 2000
	var worst := 0
	var total := 0
	for k in TIMES:
		var began := Time.get_ticks_usec()
		job.call(k)
		var took := Time.get_ticks_usec() - began
		total += took
		worst = maxi(worst, took)
	var mean := total / 1000.0 / TIMES
	check(mean < TICK_LIMIT_MS, "%s: %.4f ms on average, %.3f at worst" % [what, mean, worst / 1000.0])


func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, what: String) -> void:
	print("  ok    " if ok else "  FAIL  ", what)
	failures += int(not ok)


## Speaks up only when it fails.
func check_quiet(ok: bool, what: String) -> void:
	if not ok:
		check(ok, what)
