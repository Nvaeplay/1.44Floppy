extends Node3D
## Every sound in the cozy lab. The game says what happened, and this picks the cue, the voice
## and the bus.
##
## The cues are listed in audio_manifest.json. One with a file in assets/audio/generated/ plays
## that file; the rest are synthesized by Synth, below, when setup() runs.
##
## Keep this node at the origin, in the viewport that shows the world. Call setup() once it is
## in the tree, then step() once per tick. The update_*() calls keep a loop going: a loop fades
## out by itself when its calls stop. Nothing here ever fails a caller: an unknown event warns
## once and stays silent.
##
## The Dev Audio Lab picks one of four music styles, what the ASCII layer does to the sounds,
## and voice lines to try out. What it has no file for is synthesized as well.

## What the ASCII layer does to the sounds. AUTO goes by the ASCII in the picture.
enum AsciiAudioMode { AUTO, ORGANIC, FRACTURE, CYBER_OCCULT }

const AUDIO_DIR := "res://cozy_lab/assets/audio/"
const MANIFEST := AUDIO_DIR + "audio_manifest.json"
const FORMATS: Array[String] = ["mp3", "wav", "ogg"]
const RATE := 22050

const BUSES: Array[String] = ["Master", "Ambience", "SFX", "Music", "UI"]
const SPATIAL_VOICES := 16
const FLAT_VOICES := 6
const UNIT_SIZE := 5.0              ## full volume this near, then falls with distance
const GAIN_JITTER_DB := 1.5
const HOLD := 0.25                  ## how long a loop outlives the last call for it
const MOVED := 1.5                  ## a loop that jumps farther fades out and in again

const REGION_BEDS := {"sanctuary": "amb_sanctuary_wind", "citadel": "amb_citadel_stone",
	"root_hollow": "amb_root_hollow_woods", "waystone_cove": "amb_waystone_cove",
	"emerald_fen": "amb_emerald_fen", "oracle_highlands": "amb_oracle_highlands",
	"briar_deep": "amb_briar_deep", "sunken_ruins": "amb_sunken_ruins"}
const INDOOR_DB := -10.0            ## what the castle walls take off the region outside
const ORACLE_FLOOR := 3
## How much of the full volume each loop gains or loses in a second.
const BED_SPEEDS := {"amb_sanctuary_wind": 0.6, "amb_citadel_stone": 0.6, "amb_root_hollow_woods": 0.6,
	"amb_waystone_cove": 0.6, "amb_emerald_fen": 0.6, "amb_oracle_highlands": 0.6, "amb_briar_deep": 0.6,
	"amb_sunken_ruins": 0.6, "amb_castle_interior": 0.6, "oracle_hum": 0.8, "amb_waterfall_rush": 0.8,
	"amb_crystal_hum": 1.5, "amb_brazier_fire": 2.0, "amb_sanctuary_hearth": 1.5,
	"crystal_hum_near": 2.5, "crystal_siphon_pulse": 7.0, "breath_exert": 1.5, "breath_exhausted": 2.0,
	"extract_loop": 1.5, "extract_threat": 2.0}
const TIER_PITCH := {"common": 0.84, "uncommon": 0.94, "rare": 1.0, "epic": 1.12, "legendary": 1.26}
const SIPHON_PITCH := Vector2(0.85, 1.45) ## at progress 0 and 1

## event -> [cue, extra dB, pitch]
const UI_EVENTS := {"inv_open": ["inv_open"], "inv_close": ["inv_close"], "inv_stack": ["inv_stack"],
	"inv_drop": ["inv_drop"], "inv_full": ["inv_full"], "click": ["ui_click"], "sort": ["inv_stack", 0.0, 0.85],
	"extract_complete": ["extract_complete"]}
const SKELETON_EVENTS := {"step": ["enemy_skel_step"], "telegraph": ["enemy_skel_telegraph"],
	"attack": ["enemy_skel_attack"], "hit": ["enemy_skel_hit"], "collapse": ["enemy_skel_collapse"]}
const GOBLIN_EVENTS := {"goblin_rummage": ["enemy_goblin_rummage"], "goblin_scurry": ["enemy_goblin_scurry"],
	"step": ["step_grass", -3.0, 1.35], "hit": ["enemy_goblin_scurry", 0.0, 1.2],
	"thief_rustle": ["goblin_thief_rustle"], "pickpocket": ["goblin_pickpocket_snatch"],
	"loot_recover": ["goblin_loot_recover"], "war_cry": ["goblin_war_cry"], "rush_slash": ["goblin_rush_slash"]}
const GUARD_EVENTS := {"halt": ["guard_halt"], "aggro": ["guard_aggro"], "clash": ["guard_clash"],
	"step": ["step_stone", 3.0, 0.78], "hit": ["guard_clash", -3.0, 1.25], "collapse": ["guard_clash", 1.0, 0.6]}
const FORAGE_EVENTS := {"pick": ["forage_pick"], "consume": ["consume_eat"], "lore": ["lore_read"]}
const HUB_EVENTS := {"craft_brew": ["hub_craft_brew"], "upgrade_pack": ["hub_upgrade_pack"], "rep_rank_up": ["rep_rank_up"],
	"burrow_open": ["burrow_stash_open"], "safe_lock": ["safe_pocket_lock"],
	"buy": ["inv_stack", 1.0, 0.88], "sell": ["inv_stack", 2.0, 1.22]}
## What sounds for a spell that throws no bolt. Each is an event, and part of the spell's id.
const SPELL_CASTS := {"blink": "spell_blink", "snare": "spell_snare", "nova": "spell_nova", "scroll": "scroll_cast"}

const MUSIC_STYLES: Array[String] = ["music_sparse", "music_melodic", "music_dungeon_synth", "music_tension"]
const TENSION_STYLE := "music_tension" ## silent until there is some
## How much of the full volume the music gains or loses in a second.
const MUSIC_RISE := 0.7
const MUSIC_FALL := 1.6
const TENSION_FALL := 0.35          ## it lingers once the danger is past
const DUCK_DB := -3.0               ## in first person and under a voice line
const DUCK_SPEED := 9.0             ## dB a second
const ASCII_AUDIO_LABELS: Array[String] = ["Auto [G]", "Organic", "Fracture", "Cyber-Occult"]
## What AUTO makes of each CozyAsciiFx.AsciiMode: Subtle, Vibrant and Off.
const ASCII_AUTO: Array[int] = [AsciiAudioMode.FRACTURE, AsciiAudioMode.CYBER_OCCULT, AsciiAudioMode.ORGANIC]

var region := ""
var events_fired := 0
var bake_ms := 0.0
var beds := {}                      ## cue id -> Bed
var music_player: AudioStreamPlayer
var voice_player: AudioStreamPlayer
var music_index := 0
var in_tension := false

var _cues := {}                     ## cue id -> Cue
var _spatial: Array[Voice] = []
var _flat: Array[Voice] = []
var _listener: AudioListener3D
var _heard := false                 ## step() has said where the listener is
var _water := Vector3.ZERO
var _fp := 0.0
var _floor := 0                     ## of the castle, 0 outdoors
var _orb := Vector3.ZERO
var _clock := 0.0
var _volumes := {}
var _unknown := {}
var _loaded := 0
var _last_step := Vector3.INF
var _last_way := Vector3.ZERO
var _strides := 0
var _cracks := 0
var _was_siphoning := false
var _was_extracting := false
var _music: Array[Cue] = []         ## in the order of MUSIC_STYLES
var _music_gain := 0.0
var _music_db := 0.0                ## of the track in the player, which fades out after a switch
var _duck := 0.0
var _cyber := {}                    ## cue id -> the Cue that stands in for it
var _lines: Array[Cue] = []
var _next_line := 0
var _ascii_override: int = AsciiAudioMode.AUTO
var _ascii_auto: int = AsciiAudioMode.FRACTURE


class Cue:
	var id := ""
	var bus := "SFX"
	var category := ""
	var spatial := false
	var loop := false
	var variations := 1
	var base_db := 0.0
	var pitch_jitter := 0.0
	var max_distance := 0.0
	var seconds := 0.0                  ## as the manifest asks, not what was synthesized
	var file_rel := ""
	var label := ""
	var title := ""                     ## a track's full name, or who says a line
	var external := false               ## from a file, not from Synth
	var streams: Array[AudioStream] = []
	var last := -1


	func _init(row: Dictionary) -> void:
		id = row.id
		category = row.get("category", "")
		bus = row.bus if BUSES.has(row.bus) else "SFX"
		spatial = row.get("spatial", false)
		loop = row.get("loop", false)
		variations = maxi(1, int(row.get("variations", 1)))
		base_db = row.base_db
		pitch_jitter = row.get("pitch_jitter", 0.0)
		max_distance = row.get("max_distance", 0.0)
		seconds = row.get("duration_sec", 0.0)
		file_rel = row.file_rel
		label = row.get("label", "")
		title = row.get("name", row.get("speaker", ""))


	## Never the same one twice running.
	func pick() -> int:
		if streams.size() < 2:
			return 0
		last = (last + randi_range(1, streams.size() - 1)) % streams.size() if last >= 0 else randi() % streams.size()
		return last


## One pooled player, an AudioStreamPlayer or an AudioStreamPlayer3D.
class Voice:
	var player: Node
	var born := 0
	var rank := 0                       ## footsteps give way before anything else


## A loop with its own player. It drifts to the volume it was last asked for.
class Bed:
	var cue: Cue
	var player: Node
	var speed := 1.0
	var gain := 0.0
	var pitch := 1.0
	var _target := 0.0
	var _spot := Vector3.ZERO
	var _hold := 0.0


	func want(level: float, spot := Vector3.ZERO) -> void:
		_target = clampf(level, 0.0, 1.0)
		_hold = HOLD
		if level > 0.0:
			_spot = spot


	func step(dt: float) -> void:
		_hold -= dt
		var goal := _target if _hold > 0.0 else 0.0
		if cue.spatial and player.position != _spot:
			if gain == 0.0 or player.position.distance_to(_spot) < MOVED:
				player.position = _spot
			else:
				goal = 0.0
		if gain == 0.0 and goal == 0.0:
			return
		gain = move_toward(gain, goal, dt * speed)
		if gain == 0.0:
			player.stop()
			return
		player.volume_db = cue.base_db + linear_to_db(gain)
		if cue.spatial:
			player.max_db = player.volume_db
		player.pitch_scale = pitch
		if not player.playing:
			player.play(randf() * player.stream.get_length() if cue.bus == "Ambience" else 0.0)


# Setup

func _init() -> void:
	name = "CozyAudio"


func setup(water_pos := Vector3(4.5, -0.5, 2.5)) -> void:
	_water = water_pos
	if not _cues.is_empty():
		return
	if not is_inside_tree():
		push_error("CozyAudio needs to be in the tree before setup()")
		return
	_ensure_buses()
	_read_manifest()
	_fill_cues()
	_make_players()
	# A SubViewport hears nothing in 3D until told to.
	get_viewport().audio_listener_enable_3d = true
	_listener = AudioListener3D.new()
	_listener.name = "Ear"
	add_child(_listener)
	_listener.make_current()


func _exit_tree() -> void:
	for voice: Voice in _spatial + _flat:
		voice.player.stop()
	for bed: Bed in beds.values():
		bed.player.stop()
		bed.gain = 0.0
	if music_player != null:
		music_player.stop()
		voice_player.stop()
		_music_gain = 0.0


func _ensure_buses() -> void:
	for bus in BUSES:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			var at := AudioServer.bus_count - 1
			AudioServer.set_bus_name(at, bus)
			AudioServer.set_bus_send(at, "Master")
			if bus == "SFX":
				# Sixteen voices at once can add up past full scale.
				AudioServer.add_bus_effect(at, AudioEffectHardLimiter.new())
		_volumes[bus] = clampf(db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index(bus))), 0.0, 1.0)


func _read_manifest() -> void:
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(MANIFEST)) != OK:
		push_error("%s line %d: %s" % [MANIFEST, json.get_error_line(), json.get_error_message()])
		return
	for row: Dictionary in json.data.cues:
		_cues[row.id] = Cue.new(row)
	for row: Dictionary in json.data.get("cyber_occult_variants", []):
		_cyber[row.replaces] = Cue.new(row)
	for row: Dictionary in json.data.get("voice_lines", []):
		_lines.append(Cue.new(row))
	var tracks := {}
	for row: Dictionary in json.data.get("music_tracks", []):
		tracks[row.id] = Cue.new(row)
		tracks[row.id].loop = true
	if tracks.has_all(MUSIC_STYLES):
		for id in MUSIC_STYLES:
			_music.append(tracks[id])


func _fill_cues() -> void:
	var began := Time.get_ticks_usec()
	var loops: Array[Job] = []
	var shots: Array[Job] = []
	var listings := {}
	for cue: Cue in _cues.values() + _music + _cyber.values() + _lines:
		cue.streams = _load_files(cue, listings)
		cue.external = not cue.streams.is_empty()
		if cue.external:
			continue
		for k in cue.variations:
			var job := Job.new()
			job.cue = cue
			job.take = k
			(loops if cue.loop else shots).append(job)
	# The loops take longest, so they go first, then the longest of the rest: a long one begun
	# last would keep all the others waiting.
	shots.sort_custom(func(a: Job, b: Job) -> bool:
		return a.cue.seconds > b.cue.seconds or (a.cue.seconds == b.cue.seconds and a.take < b.take))
	var jobs := loops + shots
	if not jobs.is_empty():
		var noise := Synth.make_noise()
		var group := WorkerThreadPool.add_group_task(_bake.bind(jobs, noise), jobs.size(), -1, true, "CozyAudio bake")
		WorkerThreadPool.wait_for_group_task_completion(group)
	for job in jobs:
		job.cue.streams.append(job.stream)
	_loaded = _count_external(_cues.values())
	bake_ms = (Time.get_ticks_usec() - began) / 1000.0


static func _count_external(cues: Array) -> int:
	return cues.reduce(func(sum: int, c: Cue) -> int: return sum + int(c.external), 0)


## The files on disk for one cue: file_rel, then the same name with _2, _3 and so on.
func _load_files(cue: Cue, listings: Dictionary) -> Array[AudioStream]:
	var found: Array[AudioStream] = []
	var stem := AUDIO_DIR + cue.file_rel.get_basename()
	var folder := stem.get_base_dir()
	if not listings.has(folder):
		listings[folder] = {}
		if DirAccess.dir_exists_absolute(folder):
			for file in DirAccess.get_files_at(folder):
				# An exported game keeps only the .import beside the original's name.
				listings[folder][file.trim_suffix(".import")] = true
	for k in cue.variations:
		var path := stem if k == 0 else "%s_%d" % [stem, k + 1]
		for format in FORMATS:
			if listings[folder].has("%s.%s" % [path.get_file(), format]):
				var stream := _open("%s.%s" % [path, format], cue.loop)
				if stream != null:
					found.append(stream)
					break
	return found


## Straight from the file where there is one, so a new sound needs no import first.
static func _open(path: String, loop: bool) -> AudioStream:
	var stream: AudioStream
	if not FileAccess.file_exists(path):
		stream = load(path) if ResourceLoader.exists(path) else null
	elif path.ends_with(".mp3"):
		stream = AudioStreamMP3.load_from_file(path)
	elif path.ends_with(".ogg"):
		stream = AudioStreamOggVorbis.load_from_file(path)
	else:
		stream = AudioStreamWAV.load_from_file(path)
	if stream == null or stream.get_length() <= 0.0:
		push_warning("%s holds no sound" % path)
		return null
	if stream is AudioStreamWAV:
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD if loop else AudioStreamWAV.LOOP_DISABLED
		stream.loop_end = roundi(stream.get_length() * stream.mix_rate)
	else:
		stream.loop = loop
	return stream


func _make_players() -> void:
	for k in SPATIAL_VOICES + FLAT_VOICES:
		var voice := Voice.new()
		var is_spatial := k < SPATIAL_VOICES
		voice.player = _make_player(is_spatial, "Voice%d" % k)
		(_spatial if is_spatial else _flat).append(voice)
	for id: String in BED_SPEEDS:
		if not _cues.has(id):
			continue
		var bed := Bed.new()
		bed.cue = _cues[id]
		bed.speed = BED_SPEEDS[id]
		bed.player = _make_player(bed.cue.spatial, id.to_pascal_case())
		bed.player.stream = bed.cue.streams[0]
		bed.player.bus = bed.cue.bus
		if bed.cue.spatial:
			bed.player.max_distance = bed.cue.max_distance
		beds[id] = bed
	# These two belong neither to the loops nor to the pool, so they stand apart from both.
	var solo := Node.new()
	solo.name = "Solo"
	add_child(solo)
	music_player = AudioStreamPlayer.new()
	music_player.name = "MusicPlayer"
	music_player.bus = "Music"
	solo.add_child(music_player)
	voice_player = AudioStreamPlayer.new()
	voice_player.name = "VoicePlayer"
	voice_player.bus = "SFX"
	solo.add_child(voice_player)


func _make_player(is_spatial: bool, title: String) -> Node:
	var player: Node = AudioStreamPlayer3D.new() if is_spatial else AudioStreamPlayer.new()
	player.name = title
	if is_spatial:
		player.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		player.unit_size = UNIT_SIZE
		player.area_mask = 0
	add_child(player)
	return player


# Every tick

## `listener_pos` is where the ears are: the wizard's head suits every view. Which way they
## face comes from the camera. `fire_pos` is the nearest flame, or zero for none.
func step(dt: float, listener_pos: Vector3, region_id: String, fp_blend := 0.0, fire_pos := Vector3.ZERO) -> void:
	if _listener == null or not is_inside_tree():
		return
	_clock += dt
	_fp = clampf(fp_blend, 0.0, 1.0)
	_heard = true
	var camera := get_viewport().get_camera_3d()
	_listener.global_transform = Transform3D(
		camera.global_basis.orthonormalized() if camera != null else Basis.IDENTITY, listener_pos)

	# Between regions the last one plays on.
	if REGION_BEDS.has(region_id):
		region = region_id
	if region != "":
		# A slow swell that never lines up with the loop hides the repeat.
		var swell := 0.86 + 0.09 * sin(_clock * 0.37) + 0.05 * sin(_clock * 0.83)
		_want(REGION_BEDS[region], swell * (db_to_linear(INDOOR_DB) if _floor > 0 else 1.0))
	if _floor > 0:
		_want("amb_castle_interior", 1.0)
	if _floor == ORACLE_FLOOR:
		_want("oracle_hum", 1.0, _orb)
	_want("amb_waterfall_rush", 1.0, _water)
	if fire_pos != Vector3.ZERO:
		_want("amb_brazier_fire", 1.0, fire_pos)
	for bed: Bed in beds.values():
		bed.step(dt)
	_step_music(dt)


func _want(id: String, level: float, spot := Vector3.ZERO, pitch := 1.0) -> void:
	var bed: Bed = beds.get(id)
	if bed != null:
		bed.want(level, spot)
		bed.pitch = pitch


# Movement

## `surface` is stone, grass, dirt, wood or water.
func play_footstep(surface: String, pos: Vector3, sprinting: bool) -> void:
	_play("step_" + surface, pos, 2.5 if sprinting else 0.0, 1.06 if sprinting else 1.0)
	# The cloak moves on every other sprinting stride and on a sharp turn.
	_strides += 1
	var way := Vector3.ZERO if _last_step == Vector3.INF else (pos - _last_step).normalized()
	var turned := way != Vector3.ZERO and _last_way != Vector3.ZERO and way.dot(_last_way) < 0.5
	_last_step = pos
	_last_way = way
	if turned or (sprinting and _strides % 2 == 0):
		_play("cloth_rustle", pos, 3.0 * _fp)


## Silent above roughly half stamina. Louder in first person.
func update_breathing(_dt: float, stamina_ratio: float, exhausted: bool) -> void:
	var strain := 1.0 - clampf(stamina_ratio, 0.0, 1.0)
	var near := lerpf(0.55, 1.0, _fp)
	_want("breath_exert", 0.0 if exhausted else near * smoothstep(0.45, 1.0, strain), Vector3.ZERO, lerpf(0.9, 1.15, strain))
	_want("breath_exhausted", near * lerpf(0.45, 1.0, strain) if exhausted else 0.0, Vector3.ZERO, lerpf(0.9, 1.06, strain))


# Magic and creatures

## `event` is charge, cast, impact, shield_up, shield_block, no_mana, blink, snare, nova or
## scroll. Any spell with "surge" in its id is the heavy one. To cast phase_blink, aether_snare,
## starlight_nova or a scroll_* comes to the same as its own event.
func play_spell_event(event: String, spell_id: String, pos: Vector3) -> void:
	var heavy := spell_id.contains("surge")
	match event:
		"charge":
			_play("spell_charge", pos, 2.0 if heavy else 0.0, 0.75 if heavy else 1.0)
		"cast":
			var cue := "spell_surge_cast" if heavy else "spell_bolt_cast"
			for kind: String in SPELL_CASTS:
				if spell_id.contains(kind):
					cue = SPELL_CASTS[kind]
			_play(cue, pos)
		"impact":
			_play("spell_bolt_impact", pos, 3.0 if heavy else 0.0, 0.7 if heavy else 1.0)
		"shield_up", "shield_block", "no_mana":
			_play("spell_" + event, pos)
		"blink", "snare", "nova", "scroll":
			_play(SPELL_CASTS[event], pos)
		_:
			_warn_unknown("spell event", event)


## 0 is outdoors, 1 to 3 the floors of the castle. It holds until the next call, and step() does
## the crossfade. `orb_pos` is the orb that hums on the top floor.
func set_indoor_floor(floor_idx: int, orb_pos := Vector3(18.0, 11.4, -20.0)) -> void:
	_floor = floor_idx
	_orb = orb_pos


## A skeleton's `event` is step, telegraph, attack, hit or collapse. A goblin's is step, hit,
## goblin_scurry, goblin_rummage, thief_rustle, pickpocket, loot_recover, war_cry or rush_slash.
func play_creature_event(event: String, kind: String, pos: Vector3) -> void:
	var events := GOBLIN_EVENTS if kind.contains("goblin") or not SKELETON_EVENTS.has(event) else SKELETON_EVENTS
	_play_from(events, "%s event" % kind, event, pos)


## `event` is halt, aggro, clash, step, hit or collapse.
func play_guard_event(event: String, pos: Vector3) -> void:
	_play_from(GUARD_EVENTS, "guard event", event, pos)


## `event` is pick, consume or lore. Only the first has a place in the world.
func play_forage_event(event: String, pos := Vector3.ZERO) -> void:
	_play_from(FORAGE_EVENTS, "forage event", event, pos)


# The sanctuary

## `event` is craft_brew, upgrade_pack, rep_rank_up, burrow_open, safe_lock, buy or sell. Only
## craft_brew and burrow_open have a place in the world, and need `pos`.
func play_hub_event(event: String, pos := Vector3.ZERO) -> void:
	_play_from(HUB_EVENTS, "hub event", event, pos)


## The fire under the cauldron, `level` from 0 to 1.
func update_sanctuary_hearth(pos: Vector3, level := 1.0) -> void:
	_want("amb_sanctuary_hearth", level, pos)


# Crystals

## `nearest_dist` is to the nearest live crystal, and `pos` is that crystal.
func update_crystal_audio(_dt: float, nearest_dist: float, crystal_tier: String, siphoning: bool, progress: float, pos: Vector3) -> void:
	var far := nearest_dist if nearest_dist >= 0.0 else INF
	var pitch: float = TIER_PITCH.get(crystal_tier, 1.0)
	_want("amb_crystal_hum", 1.0 - smoothstep(3.0, 14.0, far), pos, pitch)
	_want("crystal_hum_near", 1.0 - smoothstep(1.0, 5.0, far), pos, pitch)
	if siphoning and not _was_siphoning:
		_cracks = 0
	_was_siphoning = siphoning
	if siphoning:
		var done := clampf(progress, 0.0, 1.0)
		_want("crystal_siphon_pulse", lerpf(0.65, 1.0, done), pos, lerpf(SIPHON_PITCH.x, SIPHON_PITCH.y, done))
	elif beds.has("crystal_siphon_pulse"):
		# Fades out at the pitch it had.
		beds.crystal_siphon_pulse.want(0.0)


## `event` is siphon_start, crack, shatter or pickup. Each crack in one siphon is worse than
## the last.
func play_crystal_event(event: String, crystal_tier: String, pos: Vector3) -> void:
	var pitch: float = TIER_PITCH.get(crystal_tier, 1.0)
	match event:
		"siphon_start":
			_cracks = 0
			_play("crystal_siphon_start", pos, 0.0, pitch)
		"crack":
			_play("crystal_crack", pos, 1.5 * mini(_cracks, 2), pitch, _cracks)
			_cracks += 1
		"shatter", "pickup":
			_play("crystal_" + event, pos, 0.0, pitch)
		_:
			_warn_unknown("crystal event", event)


# Loot, interface and extraction

## `event` is chest_open, discover, pickup, stack, drop or full.
func play_loot_event(event: String, rarity: String, pos: Vector3) -> void:
	match event:
		"chest_open":
			_play("chest_open", pos)
		"discover":
			_play("loot_" + rarity, pos)
		"pickup":
			_play("inv_stack", pos, 2.0, 1.1 * TIER_PITCH.get(rarity, 1.0))
		"stack", "drop", "full":
			_play("inv_" + event, pos)
		_:
			_warn_unknown("loot event", event)


## `event` is inv_open, inv_close, inv_stack, inv_drop, inv_full, click, sort or extract_complete.
func play_ui_event(event: String) -> void:
	_play_from(UI_EVENTS, "ui event", event, Vector3.ZERO)


## Sounds the start by itself. The end is for the caller: play_ui_event("extract_complete").
func update_extraction_audio(_dt: float, active: bool, progress: float, threat_near: bool, pos: Vector3) -> void:
	if active and not _was_extracting:
		_play("extract_start", pos)
	_was_extracting = active
	if active:
		var done := clampf(progress, 0.0, 1.0)
		_want("extract_loop", lerpf(0.55, 1.0, done), pos, lerpf(0.8, 1.35, done))
		_want("extract_threat", 1.0 if threat_near else 0.0, Vector3.ZERO, lerpf(1.0, 1.25, done))


# Music

## Fades the old track out, then the new one in. The index wraps round.
func set_music_style(index: int) -> Dictionary:
	music_index = posmod(index, MUSIC_STYLES.size())
	return get_music_style()


func cycle_music_style() -> Dictionary:
	return set_music_style(music_index + 1)


## Returns {index, id, label, name}.
func get_music_style() -> Dictionary:
	return get_music_styles()[music_index]


func get_music_styles() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for k in MUSIC_STYLES.size():
		var known := k < _music.size()
		out.append({"index": k, "id": MUSIC_STYLES[k], "label": _music[k].label if known else "", "name": _music[k].title if known else ""})
	return out


## Whether the wizard is on the way out or in danger. Only the tension track minds.
func set_tension_active(active: bool) -> void:
	in_tension = active


func _step_music(dt: float) -> void:
	if _music.is_empty():
		return
	_duck = move_toward(_duck, DUCK_DB * (1.0 if voice_player.playing else _fp), dt * DUCK_SPEED)
	var track := _music[music_index]
	if _music_gain == 0.0:
		music_player.stream = track.streams[0]
		_music_db = track.base_db
	var is_quiet := track.id == TENSION_STYLE and not in_tension
	if music_player.stream == track.streams[0] and not is_quiet:
		_music_gain = move_toward(_music_gain, 1.0, dt * MUSIC_RISE)
	else:
		_music_gain = move_toward(_music_gain, 0.0, dt * (TENSION_FALL if music_player.stream == track.streams[0] else MUSIC_FALL))
	if _music_gain == 0.0:
		music_player.stop()
		return
	music_player.volume_db = _music_db + linear_to_db(_music_gain) + _duck
	if not music_player.playing:
		music_player.play()


# The ASCII layer

## Takes a CozyAsciiFx.AsciiMode.
func set_visual_ascii_mode(mode_idx: int) -> void:
	_ascii_auto = ASCII_AUTO[clampi(mode_idx, 0, ASCII_AUTO.size() - 1)]


## Takes an AsciiAudioMode.
func set_ascii_audio_mode(mode_idx: int) -> Dictionary:
	_ascii_override = clampi(mode_idx, 0, ASCII_AUDIO_LABELS.size() - 1)
	return get_ascii_audio_mode()


## Returns {override_mode, effective_mode, label, effective_label}. The effective one is never AUTO.
func get_ascii_audio_mode() -> Dictionary:
	var effective := _effective_ascii()
	return {"override_mode": _ascii_override, "effective_mode": effective,
			"label": ASCII_AUDIO_LABELS[_ascii_override], "effective_label": ASCII_AUDIO_LABELS[effective]}


func _effective_ascii() -> int:
	return _ascii_auto if _ascii_override == AsciiAudioMode.AUTO else _ascii_override


# Voice lines

## Says one line, or the next in turn for "". A line still going breaks off. Returns
## {id, label, speaker, external}, or {} if there is no such line.
func play_voice(voice_id := "") -> Dictionary:
	if _lines.is_empty() or not is_inside_tree():
		return {}
	var at := _next_line
	if voice_id == "":
		_next_line = (_next_line + 1) % _lines.size()
	else:
		at = _lines.find_custom(func(c: Cue) -> bool: return c.id == voice_id)
		if at == -1:
			_warn_unknown("voice line", voice_id)
			return {}
	voice_player.stream = _lines[at].streams[0]
	voice_player.volume_db = _lines[at].base_db
	voice_player.play()
	return _describe_line(_lines[at])


func cycle_voice_test() -> Dictionary:
	return play_voice()


func get_voice_lines() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for line in _lines:
		out.append(_describe_line(line))
	return out


static func _describe_line(line: Cue) -> Dictionary:
	return {"id": line.id, "label": line.label, "speaker": line.title, "external": line.external}


# Volume

func set_bus_volume(bus_name: String, linear_0_1: float) -> void:
	var at := AudioServer.get_bus_index(bus_name)
	if at == -1 or not BUSES.has(bus_name):
		_warn_unknown("bus", bus_name)
		return
	_volumes[bus_name] = clampf(linear_0_1, 0.0, 1.0)
	AudioServer.set_bus_volume_db(at, linear_to_db(maxf(_volumes[bus_name], 0.0001)))


func get_bus_volumes() -> Dictionary:
	return _volumes.duplicate()


func mute_audio(muted: bool) -> void:
	AudioServer.set_bus_mute(0, muted)


func get_stats() -> Dictionary:
	return {
		"manifest_cues": _cues.size(),
		"loaded_external": _loaded,
		"procedural_fallbacks": _cues.size() - _loaded,
		"active_spatial_voices": _spatial.reduce(func(sum: int, v: Voice) -> int: return sum + int(v.player.playing), 0),
		"active_beds": beds.keys().filter(func(id: String) -> bool: return beds[id].gain > 0.0),
		"buses": BUSES.duplicate(),
		"bake_ms": bake_ms,
		"events_fired": events_fired,
		"unknown_events": _unknown.size(),
		"music_style": MUSIC_STYLES[music_index],
		"ascii_audio_mode": ASCII_AUDIO_LABELS[_effective_ascii()],
		"music_loaded": _count_external(_music),
		"voices_loaded": _count_external(_lines),
		"cyber_loaded": _count_external(_cyber.values()),
	}


# Voices

func _play_from(events: Dictionary, what: String, event: String, pos: Vector3) -> void:
	if not events.has(event):
		_warn_unknown(what, event)
		return
	var row: Array = events[event]
	_play(row[0], pos, row[1] if row.size() > 1 else 0.0, row[2] if row.size() > 2 else 1.0)


## `take` picks a variation; past the last one it stays there.
func _play(id: String, pos: Vector3, extra_db := 0.0, pitch := 1.0, take := -1) -> void:
	if _cues.is_empty() or not is_inside_tree():
		return
	var cue: Cue = _cues.get(id)
	if cue == null:
		_warn_unknown("cue", id)
		return
	if _effective_ascii() == AsciiAudioMode.CYBER_OCCULT:
		cue = _cyber.get(id, cue)
	events_fired += 1
	if cue.spatial and _heard and pos.distance_to(_listener.position) > cue.max_distance:
		return
	var voice := _claim(_spatial if cue.spatial else _flat)
	voice.born = events_fired
	voice.rank = 0 if cue.category == "movement" else 1
	var player := voice.player
	player.stream = cue.streams[mini(take, cue.streams.size() - 1) if take >= 0 else cue.pick()]
	player.bus = cue.bus
	player.volume_db = cue.base_db + extra_db - randf() * GAIN_JITTER_DB
	player.pitch_scale = pitch * (1.0 + randf_range(-cue.pitch_jitter, cue.pitch_jitter))
	if cue.spatial:
		player.position = pos
		player.max_distance = cue.max_distance
		# Or else a sound right at the ear would be boosted.
		player.max_db = player.volume_db
	player.play()


## A free voice, or else the oldest one, footsteps first.
func _claim(pool: Array[Voice]) -> Voice:
	var best := pool[0]
	for voice in pool:
		if not voice.player.playing:
			return voice
		if voice.rank < best.rank or (voice.rank == best.rank and voice.born < best.born):
			best = voice
	best.player.stop()
	return best


func _warn_unknown(what: String, title: String) -> void:
	var key := "%s \"%s\"" % [what, title]
	if not _unknown.has(key):
		_unknown[key] = true
		push_warning("CozyAudio knows no %s" % key)


# Synthesis

class Job:
	var cue: Cue
	var take := 0
	var stream: AudioStreamWAV


## Runs on worker threads: each touches only its own job.
static func _bake(index: int, jobs: Array[Job], noise: PackedFloat32Array) -> void:
	var job := jobs[index]
	job.stream = Synth.new(noise, hash(job.cue.id) + job.take).make(job.cue.id, job.take, job.cue.loop)


## Draws one sound into a buffer, layer by layer. Dull sounds are drawn at a fraction of the
## rate and stretched to RATE by Image, which is far quicker than a loop in script.
class Synth:
	const NOISE_SIZE := 32768           ## a power of two
	const SEAM := 0.3                   ## seconds of a loop's noise that overlap
	const GLASS: Array[float] = [1.0, 2.76, 5.4, 8.93]
	const BELL: Array[float] = [1.0, 2.0, 3.01, 4.17]
	const WOOD: Array[float] = [1.0, 1.9, 3.1]
	const BONE: Array[float] = [1.0, 2.32, 3.9]

	var _b := PackedFloat32Array()
	var _rate := RATE
	var _rng := RandomNumberGenerator.new()
	var _noise: PackedFloat32Array


	func _init(noise: PackedFloat32Array, dice: int) -> void:
		_noise = noise
		_rng.seed = dice


	static func make_noise() -> PackedFloat32Array:
		var dice := RandomNumberGenerator.new()
		dice.seed = 144
		var out := PackedFloat32Array()
		out.resize(NOISE_SIZE)
		for i in NOISE_SIZE:
			out[i] = dice.randf() * 2.0 - 1.0
		return out


	func make(id: String, take: int, loop: bool) -> AudioStreamWAV:
		match id:
			# Environment
			"amb_sanctuary_wind":
				_begin(6.0 + SEAM, 6)
				_wash(330.0, 1.0, 0.2, 0.8, 0.45, 3.1)
				_wash(110.0, 0.9, 1.0, 1.0, 0.3, 4.7)
				_seal()
				_stretch(true)
				for at: float in [0.6, 1.5, 2.9, 3.7, 5.2]:
					for k in 3:
						_glide(at + k * 0.052, 0.04, 4350.0, 4250.0, 0.03, 0.3)
			"amb_root_hollow_woods":
				_begin(7.0 + SEAM, 6)
				_wash(210.0, 1.0, 0.4, 0.9, 0.4, 3.7)
				_wash(80.0, 1.0, 1.0, 1.0, 0.3, 5.3)
				_seal()
				_glide(4.6, 0.3, 370.0, 345.0, 0.05, 0.35)
				_glide(5.05, 0.6, 365.0, 330.0, 0.06, 0.3)
				_stretch(true)
				_creak(1.2, 0.9, 190.0, 260.0, 0.05)
				_creak(3.1, 0.5, 240.0, 180.0, 0.03)
				for k in 5:
					_hiss(_rng.randf() * 6.0, 0.6, 2800.0, 2200.0, 0.02, 0.5, -0.3)
			"amb_citadel_stone":
				_begin(7.0 + SEAM, 6)
				_wash(95.0, 1.0, 1.0, 0.9, 0.25, 5.9)
				_wash(290.0, 0.35, 0.0, 0.16, 0.22, 3.3)
				_seal()
				_stretch(true)
				for at: float in [1.4, 4.3]:
					for echo in 4:
						_tone(at + echo * 0.21, 1500.0 + at * 60.0, 0.07 * pow(0.45, echo), 0.045)
			"amb_waystone_cove":
				_begin(6.0 + SEAM, 4)
				_wash(620.0, 0.8, 0.2, 0.9, 0.35, 1.3)
				_wash(180.0, 0.6, 1.0, 1.0, 0.4, 2.3)
				_seal()
				_hum(73.4, 0.06, 0.33, 0.4)
				_hum(110.0, 0.035, 0.5, 0.5)
				for k in 60:
					var hz := _rng.randf_range(280.0, 700.0)
					_glide(_rng.randf() * 5.8, _rng.randf_range(0.03, 0.08), hz, hz * 1.5, _rng.randf_range(0.02, 0.08), 0.2)
				_stretch(true)
			"amb_emerald_fen":
				_begin(2.0 + SEAM, 4)
				_wash(520.0, 0.6, 0.2, 0.9, 0.35, 1.1)
				_wash(150.0, 0.7, 1.0, 1.0, 0.3, 2.1)
				_seal()
				for k in 16:
					var hz := _rng.randf_range(320.0, 760.0)
					_glide(_rng.randf() * 1.9, _rng.randf_range(0.03, 0.07), hz, hz * 1.5, _rng.randf_range(0.02, 0.06), 0.2)
				_stretch(true)
				# A songbird, and a cricket
				for k in 3:
					_glide(0.45 + k * 0.11, 0.08, 2900.0 + 300.0 * k, 3500.0 - 200.0 * k, 0.045, 0.3)
					_glide(1.4 + k * 0.05, 0.04, 4300.0, 4200.0, 0.02, 0.3)
			"amb_oracle_highlands":
				_begin(2.0 + SEAM, 6)
				_wash(380.0, 1.0, 0.0, 0.45, 0.45, 1.9)
				_wash(120.0, 0.7, 1.0, 1.0, 0.3, 2.7)
				_seal()
				for k in 4:
					_hum([293.5, 440.0, 881.0, 1174.5][k], [0.05, 0.04, 0.025, 0.015][k], [0.5, 1.0, 1.5, 0.5][k], 0.9)
				_stretch(true)
			"amb_briar_deep":
				_begin(2.0 + SEAM, 6)
				_wash(150.0, 1.0, 0.6, 0.9, 0.4, 1.7)
				_wash(65.0, 1.1, 1.0, 1.0, 0.3, 2.9)
				_seal()
				_hum(55.0, 0.06, 0.5, 0.7)
				_hum(58.5, 0.04, 1.0, 0.7)
				_stretch(true)
				_creak(0.3, 0.7, 110.0, 165.0, 0.05)
				for at: float in [1.15, 1.32, 1.5]:
					_hiss(at, 0.16, 2600.0, 1700.0, 0.05, 0.4, -0.2)
			"amb_sunken_ruins":
				_begin(2.0 + SEAM, 6)
				_wash(240.0, 0.7, 0.1, 0.35, 0.35, 2.3)
				_wash(90.0, 0.9, 1.0, 0.9, 0.25, 3.1)
				_seal()
				_stretch(true)
				for at: float in [0.25, 1.2]:
					for echo in 3:
						_tone(at + echo * 0.17, 1180.0 + at * 190.0, 0.08 * pow(0.5, echo), 0.04)
			"amb_castle_interior":
				_begin(2.0 + SEAM, 6)
				_wash(85.0, 1.0, 1.0, 0.8, 0.2, 2.7)
				_wash(230.0, 0.3, 0.0, 0.2, 0.2, 1.9)
				_seal()
				_hum(98.0, 0.05, 0.5, 0.5)
				_hum(147.0, 0.03, 0.5, 0.6)
				_stretch(true)
				for k in 12:
					var hz := _rng.randf_range(1100.0, 2400.0)
					_hiss(_rng.randf() * 1.9, _rng.randf_range(0.008, 0.03), hz, hz * 0.7, _rng.randf_range(0.02, 0.07), 0.1, 0.0)
			"oracle_hum":
				_begin(2.0, 4)
				for k in 6:
					_hum([220.0, 330.0, 440.0, 441.0, 660.5, 1100.0][k], [0.4, 0.3, 0.3, 0.25, 0.16, 0.08][k], [0.5, 1.0, 0.5, 1.0, 1.5, 2.0][k], 0.6)
				_stretch(true)
			"amb_waterfall_rush":
				_begin(2.6 + SEAM)
				_wash(1500.0, 0.8, -0.25, 1.0, 0.12, 0.9)
				_wash(260.0, 1.4, 1.0, 1.0, 0.2, 1.3)
				_seal()
			"amb_crystal_hum":
				_begin(4.0, 4)
				for k in 4:
					_hum([528.0, 529.0, 792.0, 1056.5][k], [0.5, 0.4, 0.3, 0.16][k], [0.25, 0.5, 0.75, 1.25][k], 0.5)
				_stretch(true)
			"amb_brazier_fire":
				_begin(4.0 + SEAM, 6)
				_wash(150.0, 0.8, 1.0, 0.9, 0.5, 0.45)
				_seal()
				_stretch(true)
				for k in 55:
					var hz := _rng.randf_range(1200.0, 3400.0)
					_hiss(_rng.randf() * 3.9, _rng.randf_range(0.004, 0.022), hz, hz * 0.7, 0.45 * pow(_rng.randf(), 2.5) + 0.03, 0.06, 0.0)
			"amb_sanctuary_hearth":
				# Lower and calmer than the brazier, with a pot simmering over it
				_begin(3.0 + SEAM, 6)
				_wash(120.0, 0.9, 1.0, 0.9, 0.4, 0.75)
				_wash(340.0, 0.12, 0.0, 0.5, 0.35, 0.6)
				_seal()
				for k in 14:
					var hz := _rng.randf_range(170.0, 330.0)
					_glide(_rng.randf() * 2.8, _rng.randf_range(0.05, 0.1), hz, hz * 1.6, _rng.randf_range(0.04, 0.1), 0.2)
				_stretch(true)
				for k in 20:
					var hz := _rng.randf_range(900.0, 2300.0)
					_hiss(_rng.randf() * 2.9, _rng.randf_range(0.005, 0.02), hz, hz * 0.7, 0.3 * pow(_rng.randf(), 2.5) + 0.03, 0.08, 0.0)
			# Movement
			"step_stone":
				_begin(0.17)
				_hiss(0.0, 0.05, 2700.0 - 250.0 * take, 1500.0, 0.8, 0.04, 0.0)
				_tone(0.0, 175.0 + 17.0 * take, 0.55, 0.018)
				_hiss(0.055 + 0.01 * take, 0.07, 3000.0, 2300.0, 0.22, 0.25, 0.0)
			"step_grass":
				_begin(0.24)
				_hiss(0.0, 0.17, 3300.0 - 300.0 * take, 2100.0, 0.5, 0.25, -0.3)
				_tone(0.0, 92.0 + 6.0 * take, 0.22, 0.02)
				for k in 6:
					_hiss(_rng.randf() * 0.17, 0.02, 3500.0, 2600.0, 0.35, 0.15, -0.4)
			"step_dirt":
				_begin(0.18)
				_hiss(0.0, 0.11, 950.0 - 110.0 * take, 380.0, 0.9, 0.05, 0.5)
				_tone(0.0, 82.0 + 7.0 * take, 0.5, 0.024)
				for k in 5:
					_hiss(0.02 + _rng.randf() * 0.1, 0.012, 2600.0, 1800.0, 0.3, 0.1, 0.0)
			"step_wood":
				_begin(0.26)
				_strike(0.0, 196.0 + 21.0 * take, 0.8, 0.036, WOOD)
				_hiss(0.0, 0.03, 1700.0, 900.0, 0.4, 0.05, 0.0)
				_strike(0.07, 262.0 - 18.0 * take, 0.16, 0.025, WOOD)
			"step_water":
				_begin(0.42)
				_hiss(0.0, 0.3, 1500.0 - 200.0 * take, 560.0, 0.8, 0.12, 0.1)
				for k in 7:
					var hz := _rng.randf_range(500.0, 1100.0)
					_glide(0.05 + _rng.randf() * 0.26, 0.05, hz, hz * 1.7, 0.16, 0.15)
			"cloth_rustle":
				_begin(0.42)
				_hiss(0.0, 0.24, 1500.0, 2700.0, 0.6, 0.45, 0.0)
				_hiss(0.15, 0.25, 2500.0, 1300.0, 0.5, 0.35, 0.0)
				_tone(0.2, 240.0, 0.06, 0.02)
			"breath_exert":
				_begin(1.6, 2)
				_hiss(0.05, 0.6, 1100.0, 1750.0, 0.45, 0.6, 0.0, 0.7)
				_hiss(0.75, 0.8, 1250.0, 620.0, 0.8, 0.3, 0.1, 0.7)
				_stretch(true)
			"breath_exhausted":
				_begin(1.3, 2)
				_hiss(0.03, 0.5, 900.0, 1700.0, 0.6, 0.6, 0.0, 0.5)
				_hiss(0.56, 0.7, 1150.0, 480.0, 1.0, 0.22, 0.25, 0.6)
				_glide(0.57, 0.5, 165.0, 118.0, 0.05, 0.25)
				_stretch(true)
			# Magic and combat
			"spell_charge":
				_begin(0.7)
				_glide(0.0, 0.68, 220.0, 880.0, 0.5, 0.75)
				_glide(0.0, 0.66, 331.0, 1325.0, 0.25, 0.8)
				_hiss(0.0, 0.68, 700.0, 3200.0, 0.3, 0.8, 0.0, 0.4)
			"spell_bolt_cast":
				_begin(0.5)
				_strike(0.0, 1480.0 + 190.0 * take, 0.5, 0.05, GLASS)
				_hiss(0.0, 0.015, 3500.0, 3000.0, 0.8, 0.05, -0.5)
				_hiss(0.01, 0.36, 2600.0, 600.0, 0.7, 0.12, 0.0, 0.5)
				_glide(0.0, 0.2, 1100.0 + 120.0 * take, 280.0, 0.35, 0.04)
			"spell_surge_cast":
				_begin(1.2)
				_glide(0.0, 0.8, 130.0, 38.0, 1.0, 0.02)
				_glide(0.02, 0.9, 420.0, 105.0, 0.3, 0.08)
				_glide(0.02, 0.9, 427.0, 107.0, 0.3, 0.08)
				_hiss(0.0, 0.9, 2400.0, 180.0, 0.9, 0.05, 0.3, 0.5)
				_strike(0.03, 622.0, 0.22, 0.2, BELL)
			"spell_bolt_impact":
				_begin(0.55)
				_hiss(0.0, 0.08, 3400.0, 1300.0, 0.9, 0.03, -0.2)
				_glide(0.0, 0.12, 210.0, 70.0, 0.6, 0.03)
				for k in 7:
					_strike(_rng.randf() * 0.12, _rng.randf_range(1700.0, 3600.0), 0.2, 0.04, GLASS)
				for k in 3:
					_glide(0.2 + k * 0.045, 0.03, [1320.0, 1760.0, 1188.0][(k + take) % 3], 1320.0, 0.12, 0.1)
			"spell_shield_up":
				_begin(1.1, 2)
				for k in 4:
					_glide(0.0, 0.9, [146.8, 220.0, 293.7, 440.0][k] * 0.94, [146.8, 220.0, 293.7, 440.0][k], 0.32, 0.35)
				_strike(0.28, 880.0, 0.4, 0.16, BELL)
				_hiss(0.0, 0.7, 500.0, 1700.0, 0.2, 0.5, 0.0, 0.4)
				_stretch()
			"spell_shield_block":
				_begin(0.8)
				_glide(0.0, 0.1, 240.0, 90.0, 0.8, 0.03)
				_strike(0.0, 987.8, 0.5, 0.13, GLASS)
				_strike(0.004, 1318.5, 0.35, 0.11, BELL)
				_hiss(0.0, 0.04, 3200.0, 2000.0, 0.6, 0.04, 0.0)
			"spell_no_mana":
				_begin(0.36)
				_strike(0.0, 311.0, 0.5, 0.022, GLASS)
				_hiss(0.02, 0.3, 1100.0, 260.0, 0.5, 0.1, 0.0)
				_glide(0.02, 0.24, 230.0, 120.0, 0.25, 0.1)
			"spell_blink":
				# The air rushes in, and at 0.17 s the wizard is elsewhere
				_begin(0.6, 2)
				_hiss(0.0, 0.17, 450.0, 2300.0, 0.9, 0.85, 0.0, 0.4)
				_glide(0.0, 0.17, 330.0, 1320.0, 0.5, 0.85)
				_glide(0.17, 0.1, 210.0, 75.0, 0.7, 0.03)
				_glide(0.17, 0.36, 1480.0, 245.0, 0.4, 0.03)
				_hiss(0.17, 0.4, 2300.0, 420.0, 0.6, 0.04, 0.0, 0.5)
				_strike(0.175, 1174.7, 0.35, 0.05, GLASS)
				_stretch()
			"spell_snare":
				# A thump, three threads that coil tight, and the latch
				_begin(0.9, 2)
				_glide(0.0, 0.2, 150.0, 55.0, 0.9, 0.03)
				_hiss(0.0, 0.14, 900.0, 300.0, 0.5, 0.04, 0.4)
				for k in 3:
					_glide(0.06 + k * 0.09, 0.4 - k * 0.06, 196.0 * (1.0 + 0.5 * k), 392.0 * (1.0 + 0.5 * k), 0.35, 0.7)
				for k in 7:
					_tone(0.1 + 0.4 * sqrt(k / 7.0), 620.0 + 70.0 * k, 0.22, 0.009)
				_strike(0.5, 392.0, 0.5, 0.05, BELL)
				_tone(0.5, 98.0, 0.6, 0.04)
				_stretch()
			"spell_nova":
				_begin(1.4, 2)
				_glide(0.0, 0.9, 118.0, 34.0, 1.0, 0.015)
				_hiss(0.0, 1.0, 420.0, 2600.0, 0.7, 0.06, 0.0, 0.5)
				_glide(0.0, 0.8, 293.7, 587.3, 0.25, 0.12)
				_glide(0.0, 0.8, 440.0, 880.0, 0.18, 0.12)
				# The stars it scatters
				for k in 12:
					var late := k / 11.0
					_tone(0.08 + late * 0.85 + _rng.randf() * 0.05, [1174.7, 1760.0, 2349.3, 2960.0][_rng.randi() % 4], 0.26 - 0.18 * late, 0.045)
				_stretch()
			"scroll_cast":
				# Parchment unrolls, its ink catches fire, and bells answer
				_begin(1.5, 2)
				for k in 4:
					_hiss(k * 0.055, 0.09, 1500.0 + 260.0 * k, 2500.0, 0.55, 0.3, -0.2)
				_hiss(0.24, 0.7, 2400.0, 500.0, 0.7, 0.1, 0.0, 0.5)
				_glide(0.22, 1.1, 73.4, 55.0, 0.9, 0.06)
				_glide(0.24, 0.9, 220.0, 440.0, 0.22, 0.4)
				for k in 3:
					_strike(0.3 + k * 0.1, [293.7, 440.0, 698.5][k], 0.32, 0.11, BELL)
				_stretch()
			"enemy_skel_step":
				_begin(0.24)
				_strike(0.0, 640.0 + 90.0 * take, 0.7, 0.014, BONE)
				_strike(0.045 + 0.015 * take, 910.0 - 70.0 * take, 0.35, 0.011, BONE)
				_tone(0.0, 150.0, 0.45, 0.018)
				_hiss(0.0, 0.05, 2200.0, 1500.0, 0.25, 0.05, 0.0)
			"enemy_skel_telegraph":
				_begin(0.75)
				_hiss(0.0, 0.62, 1700.0, 3300.0, 0.6, 0.6, 0.0, 0.12)
				_hiss(0.0, 0.6, 2500.0, 3600.0, 0.3, 0.7, 0.0, 0.2)
				_strike(0.42, 1870.0, 0.12, 0.07, GLASS)
			"enemy_skel_attack":
				_begin(0.5)
				_hiss(0.0, 0.32, 420.0, 1900.0, 1.0, 0.45, 0.0, 0.5)
				for k in 4:
					_strike(0.1 + k * 0.05, _rng.randf_range(600.0, 1100.0), 0.22, 0.012, BONE)
			"enemy_skel_hit":
				_begin(0.34)
				_hiss(0.0, 0.05, 3000.0, 1200.0, 0.8, 0.03, 0.0)
				for k in 6:
					_strike(k * 0.028 * _rng.randf_range(0.7, 1.3), _rng.randf_range(560.0, 1300.0), 0.6 / (1.0 + 0.5 * k), 0.015, BONE)
			"enemy_skel_collapse":
				_begin(1.25)
				_glide(0.0, 0.2, 130.0, 60.0, 0.4, 0.05)
				for k in 20:
					var late := pow(k / 19.0, 1.3)
					_strike(late * 1.05 + _rng.randf() * 0.03, _rng.randf_range(480.0, 1250.0) * (1.0 - 0.25 * late), 0.6 - 0.45 * late, 0.016, BONE)
			"enemy_goblin_rummage":
				_begin(1.0)
				for k in 6:
					_hiss(k * 0.13 + _rng.randf() * 0.04, 0.13, 3300.0, 2000.0, _rng.randf_range(0.3, 0.6), 0.3, -0.3)
				for at: float in [0.36, 0.5, 0.82]:
					_strike(at, 330.0 + at * 60.0, 0.4, 0.022, WOOD)
			"enemy_goblin_scurry":
				_begin(0.9)
				for k in 9:
					_tone(k * 0.078, 170.0 + 24.0 * (k % 2), 0.4, 0.014)
					_hiss(k * 0.078, 0.05, 2900.0, 1900.0, 0.4, 0.1, 0.0)
				for k in 7:
					_strike(0.05 + _rng.randf() * 0.65, _rng.randf_range(2300.0, 3700.0), 0.12, 0.04, GLASS)
			"guard_halt":
				_begin(0.9)
				_glide(0.0, 0.17, 125.0, 55.0, 1.0, 0.02)
				_strike(0.0, 165.0, 0.6, 0.03, WOOD)
				_hiss(0.0, 0.05, 2300.0, 1100.0, 0.5, 0.04, 0.0)
				_strike(0.01, 1180.0, 0.16, 0.09, GLASS)
				for k in 5:
					_strike(0.3 + k * 0.045 * _rng.randf_range(0.7, 1.3), _rng.randf_range(1500.0, 2900.0), 0.2, 0.022, GLASS)
			"guard_aggro":
				_begin(1.3)
				_hiss(0.0, 0.38, 1500.0, 3600.0, 0.6, 0.7, 0.0, 0.12)
				_strike(0.33, 1568.0, 0.5, 0.12, GLASS)
				_strike(0.335, 2093.0, 0.3, 0.1, GLASS)
				_tone(0.68, 95.0, 1.0, 0.035)
				_hiss(0.68, 0.06, 2400.0, 1200.0, 0.5, 0.05, 0.0)
				for k in 4:
					_strike(0.7 + k * 0.035, _rng.randf_range(1700.0, 3000.0), 0.18, 0.02, GLASS)
			"guard_clash":
				_begin(0.95)
				_hiss(0.0, 0.18, 300.0, 1500.0, 0.9, 0.7, 0.0, 0.5)
				_hiss(0.14, 0.05, 3400.0, 1800.0, 0.4, 0.03, -0.2)
				_strike(0.14, 740.0, 0.5, 0.11, GLASS)
				_strike(0.15, 1109.0, 0.35, 0.09, GLASS)
				_tone(0.14, 110.0, 1.0, 0.06)
			"goblin_thief_rustle":
				_begin(0.7)
				for k in 6:
					_hiss(k * 0.06 + _rng.randf() * 0.02, 0.09, 3100.0 - 180.0 * k, 1900.0, _rng.randf_range(0.4, 0.7), 0.3, -0.2)
				for k in 4:
					_glide(0.42 + k * 0.062, 0.05, 560.0 - 25.0 * k, 430.0, 0.22, 0.25)
			"goblin_pickpocket_snatch":
				_begin(1.0)
				_hiss(0.0, 0.14, 700.0, 1900.0, 0.9, 0.3, 0.1)
				_tone(0.0, 130.0, 0.5, 0.03)
				for k in 9:
					_tone(0.06 + k * 0.012, 1500.0 + 140.0 * k, 0.25, 0.004)
				_strike(0.15, 2400.0, 0.2, 0.035, GLASS)
				# The sting is two notes that clash, and the rest is the cackle
				_strike(0.18, 1108.7, 0.45, 0.11, BELL)
				_strike(0.187, 1568.0, 0.4, 0.11, BELL)
				for k in 6:
					for overtone: float in [1.0, 2.0, 3.0]:
						var hz := (980.0 - 70.0 * k + 90.0 * (k % 2)) * overtone
						_glide(0.44 + k * 0.08, 0.065, hz, hz * 0.72, 0.6 / overtone, 0.15)
			"goblin_loot_recover":
				_begin(1.2)
				for k in 9:
					_strike(k * 0.03 + _rng.randf() * 0.02, _rng.randf_range(2100.0, 3900.0), 0.22, 0.035, GLASS)
				for k in 4:
					_strike(0.16 + k * 0.085, [587.3, 880.0, 1174.7, 1480.0][k], 0.4, 0.09, BELL)
			"goblin_war_cry":
				_begin(0.95)
				# Chopped into short bursts, it rasps
				for k in 17:
					var hz := 560.0 + 620.0 * sin(PI * k / 19.0)
					_glide(k * 0.043, 0.055, hz, hz * 1.07, 0.55, 0.12)
					_glide(k * 0.043, 0.05, hz * 2.13, hz * 2.2, 0.3, 0.12)
				_hiss(0.0, 0.78, 1200.0, 2300.0, 0.8, 0.12, 0.0, 0.3)
				for k in 8:
					_strike(0.3 + k * 0.055 * _rng.randf_range(0.8, 1.2), _rng.randf_range(700.0, 1700.0), 0.3, 0.02, BONE if k % 2 == 0 else GLASS)
			"goblin_rush_slash":
				_begin(0.45)
				_hiss(0.0, 0.24, 900.0, 3500.0, 1.0, 0.5, 0.0, 0.35)
				_strike(0.17, 2637.0, 0.22, 0.035, GLASS)
				for k in 9:
					var hz := 235.0 - 11.0 * k
					_glide(0.05 + k * 0.034, 0.045, hz, hz * 0.8, 0.5, 0.12)
					_glide(0.05 + k * 0.034, 0.04, hz * 3.1, hz * 2.6, 0.25, 0.12)
			# Crystals
			"crystal_hum_near":
				_begin(3.0, 2)
				for k in 4:
					_hum([1056.0, 1057.3, 1584.0, 2640.0][k], [0.4, 0.35, 0.25, 0.1][k], [1.0, 0.67, 1.67, 2.33][k], 0.6)
				_stretch(true)
			"crystal_siphon_start":
				_begin(0.85)
				_glide(0.0, 0.2, 560.0, 880.0, 0.5, 0.5)
				_strike(0.12, 880.0, 0.45, 0.13, BELL)
				_strike(0.15, 1318.5, 0.35, 0.12, BELL)
				_glide(0.0, 0.7, 220.0, 220.0, 0.35, 0.3)
			"crystal_siphon_pulse":
				_begin(1.0 + SEAM, 4)
				_wash(800.0, 0.12, 0.0, 0.3, 0.2, 0.5)
				_seal()
				_hum(220.0, 0.4, 4.0, 0.7)
				_hum(440.0, 0.35, 4.0, 0.8)
				_hum(661.0, 0.2, 8.0, 0.8)
				_hum(1100.0, 0.08, 4.0, 0.9)
				_stretch(true)
			"crystal_crack":
				_begin(0.3 + 0.08 * take)
				for k in 2 + 3 * take:
					var at := k * 0.022 * _rng.randf_range(0.6, 1.4)
					_hiss(at, 0.012 + 0.008 * take, 3600.0, 2300.0, 0.9 / (1.0 + 0.4 * k), 0.04, -0.5)
					_strike(at, _rng.randf_range(1500.0, 2900.0) * (1.0 - 0.14 * take), 0.35, 0.02 + 0.012 * take, GLASS)
				_tone(0.0, 420.0 - 110.0 * take, 0.15 + 0.17 * take, 0.02)
			"crystal_shatter":
				_begin(1.6)
				_hiss(0.0, 0.3, 3600.0, 900.0, 0.9, 0.02, -0.3)
				_glide(0.0, 0.35, 190.0, 52.0, 0.8, 0.03)
				_strike(0.0, 659.3, 0.4, 0.17, GLASS)
				_strike(0.0, 987.8, 0.3, 0.15, GLASS)
				for k in 26:
					var late := pow(_rng.randf(), 1.6)
					_strike(0.03 + late * 1.15, _rng.randf_range(1900.0, 4200.0), 0.22 * (1.0 - 0.7 * late), 0.05, GLASS)
			"crystal_pickup":
				_begin(0.75)
				_strike(0.0, 1174.7, 0.5, 0.09, BELL)
				_strike(0.07, 1760.0, 0.5, 0.11, BELL)
			# Loot and interface
			"chest_open":
				_begin(1.5)
				_strike(0.0, 240.0, 0.5, 0.025, WOOD)
				_creak(0.08, 0.6, 210.0, 420.0, 0.5)
				_strike(0.72, 130.0, 0.6, 0.04, WOOD)
				_strike(0.74, 880.0, 0.22, 0.12, BELL)
				_strike(0.83, 1318.5, 0.2, 0.12, BELL)
			"loot_common":
				_begin(0.45)
				_strike(0.0, 392.0, 0.3, 0.02, WOOD)
				_strike(0.02, 587.3, 0.5, 0.07, BELL)
			"loot_uncommon":
				_begin(0.75)
				_chime([587.3, 880.0], 0.1, 0.1)
			"loot_rare":
				_begin(1.05)
				_chime([587.3, 880.0, 1174.7], 0.095, 0.13)
				_hiss(0.15, 0.8, 2400.0, 3500.0, 0.1, 0.4, 0.0, 0.3)
			"loot_epic":
				_begin(1.5)
				_glide(0.0, 1.3, 73.4, 73.4, 0.5, 0.25)
				_chime([587.3, 698.5, 880.0, 1396.9], 0.1, 0.18)
				_hiss(0.1, 1.2, 1500.0, 3500.0, 0.12, 0.4, 0.0, 0.3)
			"loot_legendary":
				_begin(2.4)
				_glide(0.0, 2.2, 73.4, 73.4, 0.55, 0.2)
				_glide(0.1, 2.1, 146.8, 146.8, 0.3, 0.3)
				_chime([587.3, 740.0, 880.0, 1174.7, 1480.0, 1760.0], 0.09, 0.27)
				for k in 14:
					_strike(0.5 + _rng.randf() * 1.3, [2349.3, 2960.0, 3520.0][k % 3], 0.07, 0.06, BELL)
			"inv_open":
				_begin(0.32)
				_hiss(0.0, 0.2, 1100.0, 2500.0, 0.6, 0.4, 0.0)
				_strike(0.17, 1250.0, 0.25, 0.014, BONE)
			"inv_close":
				_begin(0.3)
				_hiss(0.0, 0.16, 2300.0, 850.0, 0.5, 0.2, 0.0)
				_tone(0.12, 135.0, 0.6, 0.022)
			"inv_stack":
				_begin(0.2)
				_strike(0.0, 1560.0, 0.5, 0.02, GLASS)
				_strike(0.035, 1980.0, 0.35, 0.018, GLASS)
			"inv_drop":
				_begin(0.28)
				_tone(0.0, 108.0, 0.8, 0.028)
				_hiss(0.0, 0.14, 800.0, 350.0, 0.6, 0.06, 0.4)
			"inv_full":
				_begin(0.38)
				_strike(0.0, 196.0, 0.6, 0.03, WOOD)
				_strike(0.13, 155.6, 0.6, 0.035, WOOD)
			"ui_click":
				_begin(0.08)
				_strike(0.0, 880.0, 0.5, 0.008, WOOD)
			"forage_pick":
				_begin(0.36)
				_hiss(0.0, 0.02, 3300.0, 2400.0, 0.8, 0.05, -0.3)
				_strike(0.0, 520.0, 0.5, 0.014, WOOD)
				_glide(0.015, 0.09, 250.0, 540.0, 0.45, 0.1)
				_hiss(0.05, 0.22, 1400.0, 650.0, 0.4, 0.2, 0.1)
				for k in 5:
					_hiss(0.09 + _rng.randf() * 0.2, 0.012, 2400.0, 1700.0, 0.25, 0.1, 0.0)
			"consume_eat":
				_begin(1.0)
				for k in 4:
					_hiss(k * 0.1, 0.06, 2300.0 - 300.0 * k, 1000.0, 0.7 - 0.1 * k, 0.1, 0.1)
					_tone(k * 0.1, 210.0 - 15.0 * k, 0.2, 0.014)
				for k in 3:
					_strike(0.36 + k * 0.07, [440.0, 554.4, 659.3][k], 0.22, 0.07, BELL)
			"lore_read":
				_begin(1.3)
				_hiss(0.0, 0.26, 1100.0, 3400.0, 0.6, 0.6, -0.1)
				_hiss(0.21, 0.16, 3200.0, 1500.0, 0.5, 0.1, -0.1)
				_strike(0.32, 440.0, 0.4, 0.13, BELL)
				_strike(0.34, 659.3, 0.22, 0.12, BELL)
			"hub_craft_brew":
				# Bubbles, a breath of steam, a vial and a chime
				_begin(1.1, 2)
				for k in 10:
					var hz := _rng.randf_range(190.0, 430.0)
					_glide(k * 0.055 + _rng.randf() * 0.03, _rng.randf_range(0.05, 0.09), hz, hz * 1.7, 0.45, 0.2)
				_hiss(0.2, 0.45, 1300.0, 2500.0, 0.3, 0.3, 0.0)
				_strike(0.6, 1900.0, 0.35, 0.03, GLASS)
				for k in 3:
					_tone(0.68 + k * 0.06, [587.3, 740.0, 1174.7][k], 0.3, 0.05)
				_stretch()
			"hub_upgrade_pack":
				# Three stitches, the buckle and two notes
				_begin(1.0, 2)
				for k in 3:
					_hiss(k * 0.15, 0.13, 900.0 + 150.0 * k, 2300.0, 0.6, 0.6, 0.0)
					_tone(k * 0.15 + 0.12, 260.0 + 30.0 * k, 0.4, 0.012)
				_strike(0.5, 1250.0, 0.5, 0.014, BONE)
				_tone(0.5, 140.0, 0.5, 0.022)
				_strike(0.58, 587.3, 0.35, 0.05, BELL)
				_strike(0.67, 880.0, 0.35, 0.045, BELL)
				_stretch()
			"burrow_stash_open":
				# Earth pulled aside, a small lid, and what was stolen shifting under it
				_begin(1.0, 2)
				for k in 5:
					_hiss(k * 0.06 + _rng.randf() * 0.02, 0.12, 850.0 - 70.0 * k, 350.0, 0.8, 0.2, 0.4)
				_tone(0.0, 88.0, 0.5, 0.03)
				_creak(0.3, 0.3, 170.0, 300.0, 0.35)
				_strike(0.62, 165.0, 0.5, 0.028, WOOD)
				for k in 6:
					_tone(0.64 + k * 0.035 + _rng.randf() * 0.015, _rng.randf_range(2100.0, 3900.0), 0.2, 0.02)
				_stretch()
			"safe_pocket_lock":
				# Two clicks, and the ward hums
				_begin(0.5, 2)
				_strike(0.005, 1400.0, 0.5, 0.007, BONE)
				_strike(0.085, 1050.0, 0.7, 0.01, BONE)
				_tone(0.085, 185.0, 0.5, 0.02)
				_glide(0.1, 0.38, 293.7, 293.7, 0.3, 0.2)
				_glide(0.1, 0.38, 440.0, 440.0, 0.22, 0.25)
				_stretch()
			# Extraction
			"extract_start":
				_begin(2.2, 2)
				_hiss(0.0, 1.3, 260.0, 150.0, 1.0, 0.3, 0.6, 0.6)
				_creak(0.05, 1.0, 70.0, 95.0, 0.4)
				_glide(0.0, 2.0, 41.2, 55.0, 0.8, 0.4)
				_glide(0.5, 1.6, 110.0, 220.0, 0.35, 0.65)
				_glide(0.6, 1.5, 165.0, 330.0, 0.25, 0.7)
				_strike(1.35, 440.0, 0.25, 0.18, BELL)
				_stretch()
			"extract_loop":
				_begin(2.0 + SEAM, 6)
				_wash(420.0, 0.35, 0.0, 0.4, 0.4, 1.0)
				_seal()
				_hum(55.0, 0.5, 2.0, 0.5)
				_hum(110.5, 0.35, 2.0, 0.7)
				_hum(220.0, 0.2, 4.0, 0.8)
				_hum(330.5, 0.1, 1.0, 0.9)
				_stretch(true)
			"extract_threat":
				_begin(1.6, 6)
				_glide(0.0, 0.34, 78.0, 52.0, 1.0, 0.08)
				_glide(0.28, 0.4, 72.0, 48.0, 0.7, 0.08)
				_glide(0.0, 1.5, 233.1, 233.1, 0.09, 0.4)
				_glide(0.0, 1.5, 247.0, 247.0, 0.09, 0.4)
				_stretch(true)
			"extract_complete":
				_begin(3.2, 2)
				_glide(0.0, 3.0, 73.4, 73.4, 0.6, 0.08)
				_glide(0.0, 3.0, 110.0, 110.0, 0.4, 0.12)
				_chime([293.7, 440.0, 587.3, 740.0, 880.0], 0.07, 0.45)
				_strike(0.42, 1174.7, 0.2, 0.4, BELL)
				_stretch()
			"rep_rank_up":
				_begin(1.8, 2)
				_glide(0.0, 1.7, 110.0, 110.0, 0.5, 0.2)
				_glide(0.3, 1.4, 220.0, 220.0, 0.25, 0.25)
				_glide(0.3, 1.4, 277.2, 277.2, 0.2, 0.25)
				for k in 5:
					_strike([0.01, 0.13, 0.26, 0.42, 0.42][k], [440.0, 554.4, 659.3, 880.0, 1108.7][k], 0.35, 0.09 + 0.02 * k, BELL)
				_stretch()
			# Music
			"music_sparse":
				_begin(8.0, 14)
				_hum(73.4, 0.3, 0.125, 0.8)
				_hum(110.0, 0.2, 0.25, 0.9)
				for k in 3:
					_tone(0.4 + k * 2.4, [293.7, 220.0, 349.2][k], 0.3, 0.32)
				_stretch(true)
			"music_melodic":
				_begin(8.0, 14)
				_hum(87.3, 0.25, 0.125, 0.7)
				_hum(130.8, 0.18, 0.25, 0.8)
				for k in 8:
					_tone(0.1 + k * 0.92, [174.6, 220.0, 261.6, 349.2, 293.7, 261.6, 220.0, 196.0][k], 0.35, 0.13)
				_stretch(true)
			"music_dungeon_synth":
				_begin(8.0, 14)
				_hum(73.4, 0.35, 0.25, 0.3)
				_hum(73.8, 0.3, 0.125, 0.3)
				_hum(174.6, 0.14, 0.25, 0.6)
				for k in 16:
					_tone(k * 0.48, [146.8, 220.0, 293.7, 349.2][k % 4], 0.22, 0.1)
				_stretch(true)
			"music_tension":
				_begin(4.0, 14)
				_hum(55.0, 0.5, 1.0, 0.9)
				_hum(58.3, 0.3, 0.5, 0.7)
				_hum(116.5, 0.15, 2.0, 0.9)
				_stretch(true)
			# The ASCII layer: drive heads, a modem and short beeps
			"cyber_spell_bolt_cast":
				_begin(0.32)
				_seek(0.0, 4, 0.024, 0.7)
				for k in 5:
					_glide(0.02 + k * 0.034, 0.03, [1760.0, 880.0, 2349.3, 1174.7, 587.3][k], 440.0, 0.4, 0.02)
				_hiss(0.0, 0.12, 3400.0, 1800.0, 0.5, 0.02, -0.4)
			"cyber_crystal_siphon_start":
				_begin(0.6)
				_seek(0.0, 3, 0.05, 0.5)
				for k in 8:
					var hz: float = [880.0, 1318.5][k % 2]
					_glide(0.1 + k * 0.05, 0.045, hz, hz, 0.35, 0.05)
			"cyber_extract_start":
				_begin(1.1)
				_seek(0.0, 9, 0.075, 0.8)
				_glide(0.0, 1.0, 55.0, 110.0, 0.7, 0.3)
				_hiss(0.5, 0.5, 1200.0, 2600.0, 0.3, 0.5, 0.0, 0.3)
			"cyber_inv_open":
				_begin(0.18)
				_seek(0.0, 2, 0.045, 0.6)
				_glide(0.08, 0.06, 1760.0, 1760.0, 0.3, 0.05)
			# Voice lines: a phrase of notes in place of the words
			"voice_hacker_intro_1":
				_begin(1.0, 2)
				_phrase([110.0, 98.0, 130.8, 87.3], 0.22)
				_stretch()
			"voice_hacker_intro_2":
				_begin(1.0, 2)
				_phrase([130.8, 110.0, 116.5, 82.4], 0.22)
				_stretch()
			"voice_hacker_whisper_1":
				_begin(0.7, 2)
				_phrase([196.0, 146.8], 0.28)
				_hiss(0.0, 0.6, 2200.0, 1500.0, 0.4, 0.3, 0.0, 0.5)
				_stretch()
			"voice_hacker_whisper_2":
				_begin(0.9, 2)
				_phrase([174.6, 185.0, 130.8], 0.26)
				_hiss(0.0, 0.8, 1500.0, 2200.0, 0.4, 0.5, 0.0, 0.5)
				_stretch()
			"voice_wizard_chant":
				_begin(1.0, 2)
				_phrase([293.7, 349.2, 440.0], 0.28)
				_stretch()
			"voice_goblin_chitter":
				_begin(0.6)
				for k in 7:
					var hz := _rng.randf_range(700.0, 1300.0)
					_glide(k * 0.07, 0.055, hz, hz * 1.5, 0.5, 0.2)
			_:
				_begin(0.3)
				_strike(0.0, 660.0, 0.5, 0.04, BELL)
		return _finish(loop)


	func _begin(seconds: float, slower := 1) -> void:
		_rate = RATE / slower
		_b.resize(int(seconds * _rate))


	## A ringing tone, gone to a thousandth after seven times `decay` seconds.
	func _tone(at: float, hz: float, gain: float, decay: float) -> void:
		var w := TAU * hz / _rate
		if w > 3.0:
			return
		var out := _b
		var first := int(at * _rate)
		var r := exp(-1.0 / (decay * _rate))
		var c := 2.0 * r * cos(w)
		var d := r * r
		var y1 := 0.0
		var y2 := -gain * sin(w) / r
		for i in range(first, mini(first + int(decay * 7.0 * _rate), out.size())):
			out[i] += y1
			var y := c * y1 - d * y2
			y2 = y1
			y1 = y


	## Something hit: a tone for each of `ratios`, the higher ones fainter and shorter.
	func _strike(at: float, hz: float, gain: float, decay: float, ratios: Array[float]) -> void:
		for k in ratios.size():
			_tone(at, hz * ratios[k], gain / (1.0 + 1.2 * k), decay / (1.0 + 0.7 * k))


	func _chime(notes: Array, gap: float, decay: float) -> void:
		for k in notes.size():
			_strike(k * gap, notes[k], 0.4, decay, BELL)


	## A sine that slides from one pitch to another. `attack` is a fraction of its length.
	func _glide(at: float, seconds: float, from_hz: float, to_hz: float, gain: float, attack: float) -> void:
		var out := _b
		var first := int(at * _rate)
		var count := int(seconds * _rate)
		var w := TAU * from_hz / _rate
		var bend := pow(to_hz / from_hz, 1.0 / count)
		var phase := 0.0
		var rise := 1.0 / (attack * count)
		var fall := 1.0 / count
		for i in mini(count, out.size() - first):
			var left := 1.0 - i * fall
			out[first + i] += sin(phase) * gain * minf(i * rise, 1.0) * left * left
			phase += w
			w *= bend


	## Filtered noise with the envelope of _glide(). `tilt` is 1 for all that lies below the
	## pitch, 0 for a band round it, -1 for all above. A small `damp` whistles.
	func _hiss(at: float, seconds: float, from_hz: float, to_hz: float, gain: float, attack: float, tilt: float, damp := 1.0) -> void:
		var out := _b
		var noise := _noise
		var start := _rng.randi() & (NOISE_SIZE - 1)
		var first := int(at * _rate)
		var count := int(seconds * _rate)
		var f := _cutoff(from_hz)
		var bend := pow(_cutoff(to_hz) / f, 1.0 / count)
		var g_low := maxf(tilt, 0.0) * gain
		var g_high := maxf(-tilt, 0.0) * gain
		var g_band := (1.0 - absf(tilt)) * gain
		var rise := 1.0 / (attack * count)
		var fall := 1.0 / count
		var low := 0.0
		var band := 0.0
		for i in mini(count, out.size() - first):
			low += f * band
			var high := noise[(start + i) & (NOISE_SIZE - 1)] - low - damp * band
			band += f * high
			f *= bend
			var left := 1.0 - i * fall
			out[first + i] += (low * g_low + band * g_band + high * g_high) * minf(i * rise, 1.0) * left * left


	## Filtered noise all the way through, its pitch and volume wandering by `sway` every
	## `period` seconds or so.
	func _wash(hz: float, gain: float, tilt: float, damp: float, sway: float, period: float) -> void:
		var out := _b
		var noise := _noise
		var start := _rng.randi() & (NOISE_SIZE - 1)
		var g_low := maxf(tilt, 0.0)
		var g_high := maxf(-tilt, 0.0)
		var g_band := 1.0 - absf(tilt)
		var low := 0.0
		var band := 0.0
		var turn := _rng.randf() * TAU
		var was := gain
		for from in range(0, out.size(), 64):
			var t := TAU * from / (_rate * period)
			var push := sway * (0.65 * sin(t + turn) + 0.35 * sin(t * 2.3 + turn))
			var f := _cutoff(hz * (1.0 + push))
			var g := was
			was = gain * (1.0 + push)
			var ramp := (was - g) / 64.0
			for i in range(from, mini(from + 64, out.size())):
				low += f * band
				var high := noise[(start + i) & (NOISE_SIZE - 1)] - low - damp * band
				band += f * high
				g += ramp
				out[i] += (low * g_low + band * g_band + high * g_high) * g


	## A steady tone that swells and sinks `beat` times a second, trimmed to whole turns so that
	## the loop closes.
	func _hum(hz: float, gain: float, beat: float, depth: float) -> void:
		var out := _b
		var n := out.size()
		var w := TAU * roundf(hz * n / _rate) / n
		var v := TAU * maxf(1.0, roundf(beat * n / _rate)) / n
		var c := 2.0 * cos(w)
		var e := 2.0 * cos(v)
		var turn := _rng.randf() * TAU
		var y1 := sin(turn)
		var y2 := sin(turn - w)
		var z1 := 0.0
		var z2 := -sin(v)
		var flat := gain * (1.0 - 0.5 * depth)
		var swell := gain * 0.5 * depth
		for i in n:
			out[i] += y1 * (flat + swell * z1)
			var y := c * y1 - y2
			y2 = y1
			y1 = y
			var z := e * z1 - z2
			z2 = z1
			z1 = z


	## A drive head stepping from track to track.
	func _seek(at: float, steps: int, gap: float, gain: float) -> void:
		for k in steps:
			_tone(at + k * gap, 1900.0 - 300.0 * (k % 2), gain, 0.003)
			_tone(at + k * gap, 210.0, gain * 0.7, 0.008)


	## Syllables without words, each sinking a little.
	func _phrase(notes: Array, gap: float) -> void:
		for k in notes.size():
			for overtone: float in [1.0, 2.0, 3.0]:
				var hz: float = notes[k] * overtone
				_glide(k * gap, gap * 1.1, hz, hz * 0.94, 0.5 / overtone, 0.2)


	## Wood or stone that sticks and slips: a run of ticks, unevenly spaced.
	func _creak(at: float, seconds: float, from_hz: float, to_hz: float, gain: float) -> void:
		var t := 0.0
		while t < seconds:
			var way := t / seconds
			var hz := lerpf(from_hz, to_hz, way)
			_strike(at + t, hz * 2.0, gain * sin(PI * (0.1 + 0.85 * way)) * _rng.randf_range(0.6, 1.0), 0.008, WOOD)
			t += _rng.randf_range(3.0, 5.0) / hz


	func _cutoff(hz: float) -> float:
		return clampf(2.0 * sin(PI * minf(hz / _rate, 0.25)), 0.001, 1.0)


	## Folds the last SEAM seconds of noise back over the start.
	func _seal() -> void:
		var over := int(SEAM * _rate)
		var n := _b.size() - over
		for i in over:
			var t := float(i) / over
			_b[i] = _b[i] * sqrt(t) + _b[n + i] * sqrt(1.0 - t)
		_b.resize(n)


	## Up to RATE. A loop is stretched with its neighbours on either side, so the ends still meet.
	func _stretch(loop := false) -> void:
		const EDGE := 4
		var times := RATE / _rate
		var n := _b.size()
		var row := _b
		if loop:
			row = _b.slice(n - EDGE)
			row.append_array(_b)
			row.append_array(_b.slice(0, EDGE))
		var image := Image.create_from_data(row.size(), 1, false, Image.FORMAT_RF, row.to_byte_array())
		image.resize(row.size() * times, 1, Image.INTERPOLATE_CUBIC)
		_b = image.get_data().to_float32_array()
		if loop:
			_b = _b.slice(EDGE * times, (EDGE + n) * times)
		_rate = RATE


	## Goes through a WAV file in memory: the engine's own reader brings the peak to full scale
	## and rounds to 16 bits.
	func _finish(loop: bool) -> AudioStreamWAV:
		var n := _b.size()
		if not loop:
			var fade := mini(180, n)
			for i in fade:
				_b[n - 1 - i] *= float(i) / fade
		var sound := _b.to_byte_array()
		var file := PackedByteArray()
		file.resize(44)
		file.encode_u32(0, 0x46464952)      # RIFF
		file.encode_u32(4, 36 + sound.size())
		file.encode_u32(8, 0x45564157)      # WAVE
		file.encode_u32(12, 0x20746d66)     # fmt
		file.encode_u32(16, 16)
		file.encode_u16(20, 3)              # floats
		file.encode_u16(22, 1)
		file.encode_u32(24, RATE)
		file.encode_u32(28, RATE * 4)
		file.encode_u16(32, 4)
		file.encode_u16(34, 32)
		file.encode_u32(36, 0x61746164)     # data
		file.encode_u32(40, sound.size())
		file.append_array(sound)
		var stream := AudioStreamWAV.load_from_buffer(file, {"edit/normalize": true, "compress/mode": 0})
		if loop:
			stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
			stream.loop_begin = 0
			stream.loop_end = n
		return stream
