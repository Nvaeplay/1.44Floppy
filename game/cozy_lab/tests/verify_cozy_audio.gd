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
		"amb_waterfall_rush", "amb_crystal_hum", "amb_brazier_fire"],
	"movement": ["step_stone", "step_grass", "step_dirt", "step_wood", "step_water", "cloth_rustle", "breath_exert",
		"breath_exhausted"],
	"magic": ["spell_bolt_cast", "spell_surge_cast", "spell_bolt_impact", "spell_shield_up", "spell_shield_block",
		"spell_no_mana", "enemy_skel_step", "enemy_skel_telegraph", "enemy_skel_attack", "enemy_skel_hit",
		"enemy_skel_collapse", "enemy_goblin_rummage", "enemy_goblin_scurry"],
	"crystal": ["crystal_hum_near", "crystal_siphon_start", "crystal_siphon_pulse", "crystal_crack", "crystal_shatter",
		"crystal_pickup"],
	"loot": ["chest_open", "loot_common", "loot_uncommon", "loot_rare", "loot_epic", "loot_legendary", "inv_open",
		"inv_close", "inv_stack", "inv_drop", "inv_full"],
	"extraction": ["extract_start", "extract_loop", "extract_threat", "extract_complete"],
}
const TAKES := {"step_stone": 3, "step_grass": 3, "step_dirt": 3, "step_wood": 3, "step_water": 2,
	"spell_bolt_cast": 2, "spell_bolt_impact": 2, "crystal_crack": 3}
const TIERS: Array[String] = ["common", "uncommon", "rare", "epic", "legendary"]
const REGIONS := {"sanctuary": "amb_sanctuary_wind", "citadel": "amb_citadel_stone",
	"root_hollow": "amb_root_hollow_woods", "waystone_cove": "amb_waystone_cove"}
const EAR := Vector3(0, 1.5, 0)
const NEAR := Vector3(1, 0, 1)
const FIRE := Vector3(-2, 1, 0)


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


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
	_check_sounds()
	_check_buses()
	_check_regions()
	_check_events()
	_check_breathing()
	_check_crystal()
	_check_extraction()
	_check_voices()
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


func _check_sounds() -> void:
	title("sounds")
	var seen := {}
	var rough: Array[String] = []
	var clicks: Array[String] = []
	var quiet: Array[String] = []
	var seconds := 0.0
	var count := 0
	for cue: Audio.Cue in audio._cues.values():
		check_quiet(cue.streams.size() >= 1, "%s has a sound" % cue.id)
		for k in cue.streams.size():
			count += 1
			seconds += cue.streams[k].get_length()
			var sound := cue.streams[k] as AudioStreamWAV
			if sound == null or audio._loaded > 0:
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
	if audio._loaded == 0:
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


func _check_time() -> void:
	title("time")
	_time("quiet tick", func(_k: int) -> void: audio.step(TICK, EAR, "sanctuary"))
	_time("tick with every loop going", func(k: int) -> void:
		audio.update_breathing(TICK, 0.1, k % 400 < 200)
		audio.update_crystal_audio(TICK, 1.0, "epic", true, fposmod(k * 0.005, 1.0), NEAR)
		audio.update_extraction_audio(TICK, true, fposmod(k * 0.002, 1.0), true, NEAR)
		audio.step(TICK, EAR, REGIONS.keys()[(k / 300) % 4], 1.0, FIRE))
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
	audio.update_extraction_audio(TICK, true, 0.5, true, NEAR)
	audio.update_extraction_audio(TICK, false, 0.0, false, NEAR)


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
