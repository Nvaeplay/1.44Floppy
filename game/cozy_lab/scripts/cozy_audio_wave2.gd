class_name CozyAudioWave2
extends Node
## The second wave of ElevenLabs recordings: five biome themes, eighteen effects and beds, and
## fourteen voice lines. It works next to cozy_audio.gd and uses the same buses. Turn that
## one's music down while this one plays, or both will be heard.
##
## The MP3s are read straight off disk, so none of them has to be imported first; an exported
## build falls back on the imported copy. What to play, how loud and on which bus stands in
## the three manifests next to the files.
##
## Add it anywhere and call setup(), or let _ready() do it. Fades run by themselves. An unknown
## name warns once and stays silent.

const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")

const AUDIO_DIR := "res://cozy_lab/assets/audio/"
const MANIFESTS := {
	"music": ["generated_wave2/manifest_wave2_music.json", "music_tracks"],
	"sfx": ["generated_wave2/manifest_wave2_sfx.json", "cues"],
	"voice": ["generated_wave2/manifest_wave2_voices.json", "voice_lines"],
}
const EXPECTED := 37

const HEARTH := "music_sanctuary_hearth"
const LIBRARY := "music_citadel_library"
const FEN := "music_emerald_fen"
const CHASE := "music_goblin_chase"
const HACKER := "music_hacker_sector_zero"
const BIOME_MUSIC := {
	"sanctuary": HEARTH, "waystone_cove": HEARTH, "windmill_terrace": HEARTH, "lantern_harbor": HEARTH,
	"citadel": LIBRARY, "observatory_ridge": LIBRARY, "oracle_highlands": LIBRARY, "crystal_mines": LIBRARY,
	"emerald_fen": FEN, "briar_deep": FEN, "herbalist_valley": FEN, "root_hollow": FEN, "sunken_ruins": FEN,
	"sector_zero_rift": HACKER, "floppy_badlands": HACKER, "sunken_crypts": HACKER,
}

const CROSSFADE := 2.5             ## seconds from one theme to the next
const COMBAT_FADE := 0.9           ## a fight does not wait that long
const BED_FADE := 1.5
const SFX_VOICES := 8
const DUCK_DB := -7.0              ## music under a voice line
const DUCK_SPEED := 18.0           ## dB a second
const SILENT_DB := -60.0


class Cue:
	var id := ""
	var kind := ""                 ## music, sfx or voice
	var stream: AudioStream
	var bus := "SFX"
	var base_db := 0.0
	var loop := false
	var jitter := 0.0
	var subtitle := ""
	var speaker := ""


## A player whose loudness is moved toward a goal.
class Fader:
	var player: AudioStreamPlayer
	var cue: Cue
	var gain := 0.0
	var goal := 0.0
	var speed := 1.0
	var extra_db := 0.0


signal voice_started(voice_id: String, speaker: String, subtitle: String)
signal voice_finished(voice_id: String)

var current_music := ""
var current_voice := ""
var load_errors: Array[String] = []

var _cues := {}                    ## id -> Cue
var _music: Array[Fader] = []
var _beds := {}                    ## cue id -> Fader
var _effects: Array[AudioStreamPlayer] = []
var _voice: AudioStreamPlayer
var _duck := 0.0
var _next_effect := 0
var _unknown := {}
var _ready_done := false


func _ready() -> void:
	setup()


func _exit_tree() -> void:
	stop_all()


func setup() -> void:
	if _ready_done:
		return
	_ready_done = true
	_ensure_buses()
	for kind: String in MANIFESTS:
		_read_manifest(kind)
	for i in 2:
		var fader := Fader.new()
		fader.player = _make_player("Music%d" % (i + 1), "Music")
		_music.append(fader)
	for i in SFX_VOICES:
		_effects.append(_make_player("Effect%d" % (i + 1), "SFX"))
	_voice = _make_player("Voice", "SFX")
	_voice.finished.connect(_on_voice_finished)


# Music

## Fades over to the theme of a biome. Takes the ids of the recipes, of the terrain layout and
## of the named places. In a fight it is the chase, except where the Hacker's theme plays:
## there the threat already has its music. Call it as often as you like.
func set_biome_music(biome_id: String, in_combat := false) -> void:
	var track := get_biome_track(biome_id, in_combat)
	if track == "":
		_warn("biome", biome_id)
		if not in_combat:
			return
		track = CHASE
	play_music(track, COMBAT_FADE if in_combat and track == CHASE else CROSSFADE)


## The track set_biome_music() would choose, or "" for a biome nobody knows.
static func get_biome_track(biome_id: String, in_combat := false) -> String:
	var biome := Recipes.biome_key(biome_id)
	if not BIOME_MUSIC.has(biome):
		biome = Recipes.poi(biome_id).get("biome", "")
	var track: String = BIOME_MUSIC.get(biome, "")
	return CHASE if in_combat and track not in ["", HACKER] else track


func play_music(track_id: String, seconds := CROSSFADE) -> void:
	setup()
	if track_id == current_music:
		return
	var cue := _find(track_id, "music")
	if cue == null:
		return
	current_music = track_id
	# Coming back to a theme that is still fading out picks it up again. Otherwise the quieter
	# of the two players takes the new one.
	var next: Fader = null
	for fader in _music:
		if fader.cue == cue and fader.player.playing:
			next = fader
	if next == null:
		next = _music[0] if _music[0].gain <= _music[1].gain else _music[1]
		next.cue = cue
		next.gain = 0.0
		next.player.stream = cue.stream
		next.player.volume_db = SILENT_DB
		if is_inside_tree():
			next.player.play()
	for fader in _music:
		fader.goal = 1.0 if fader == next else 0.0
		fader.speed = 1.0 / maxf(seconds, 0.05)


func stop_music(seconds := CROSSFADE) -> void:
	current_music = ""
	for fader in _music:
		fader.goal = 0.0
		fader.speed = 1.0 / maxf(seconds, 0.05)


# Effects and beds

## Plays an effect once. One that loops (the amb_ beds) fades in and stays until stop_sfx().
## The players have no place in the world, so take off some dB for what is far away.
func play_sfx(cue_id: String, db_offset := 0.0) -> bool:
	setup()
	var cue := _find(cue_id, "sfx")
	if cue == null:
		return false
	if cue.loop:
		var bed: Fader = _beds.get(cue_id)
		if bed == null:
			bed = Fader.new()
			bed.cue = cue
			bed.player = _make_player(cue_id, cue.bus)
			bed.player.stream = cue.stream
			_beds[cue_id] = bed
		bed.extra_db = db_offset
		bed.goal = 1.0
		bed.speed = 1.0 / BED_FADE
		if not bed.player.playing and is_inside_tree():
			bed.player.volume_db = SILENT_DB
			bed.player.play()
		return true
	var player := _claim_effect()
	player.stream = cue.stream
	player.bus = cue.bus
	player.volume_db = cue.base_db + db_offset
	player.pitch_scale = 1.0 + randf_range(-cue.jitter, cue.jitter)
	if is_inside_tree():
		player.play()
	return true


## Fades a looping bed out.
func stop_sfx(cue_id: String) -> void:
	if _beds.has(cue_id):
		_beds[cue_id].goal = 0.0


## The one ambience that should be heard now, out of those the recipes name as `bed`. All
## others fade out. "" or a name that is no bed leaves silence.
func set_ambience(cue_id: String, db_offset := 0.0) -> void:
	for id: String in _beds:
		if id != cue_id:
			_beds[id].goal = 0.0
	if _cues.has(cue_id) and _cues[cue_id].kind == "sfx" and _cues[cue_id].loop:
		play_sfx(cue_id, db_offset)


# Voices

## Speaks a line, cutting off the last one, and answers its subtitle. "" if there is no such line.
func play_voice(voice_id: String) -> String:
	setup()
	var cue := _find(voice_id, "voice")
	if cue == null:
		return ""
	if current_voice != "":
		_on_voice_finished()
	current_voice = voice_id
	_voice.stream = cue.stream
	_voice.bus = cue.bus
	_voice.volume_db = cue.base_db
	if is_inside_tree():
		_voice.play()
	voice_started.emit(voice_id, cue.speaker, cue.subtitle)
	return cue.subtitle


func stop_voice() -> void:
	if _voice != null and current_voice != "":
		_voice.stop()
		_on_voice_finished()


func get_voice_subtitle(voice_id: String) -> String:
	setup()
	var cue := _find(voice_id, "voice")
	return cue.subtitle if cue != null else ""


func get_voice_speaker(voice_id: String) -> String:
	setup()
	var cue := _find(voice_id, "voice")
	return cue.speaker if cue != null else ""


# About the recordings

## Ids of one kind: "music", "sfx" or "voice". Without a kind, all of them.
func get_ids(kind := "") -> Array[String]:
	setup()
	var found: Array[String] = []
	for id: String in _cues:
		if kind == "" or _cues[id].kind == kind:
			found.append(id)
	return found


func get_stream(cue_id: String) -> AudioStream:
	setup()
	return _cues[cue_id].stream if _cues.has(cue_id) else null


func get_stats() -> Dictionary:
	return {"loaded": _cues.size(), "expected": EXPECTED, "errors": load_errors.duplicate(), "music": current_music,
		"voice": current_voice, "beds": _beds.keys().filter(func(id: String) -> bool: return _beds[id].goal > 0.0)}


func stop_all() -> void:
	for fader: Fader in _music + _beds.values():
		fader.player.stop()
		fader.gain = 0.0
		fader.goal = 0.0
	for player in _effects:
		player.stop()
	if _voice != null:
		_voice.stop()
	current_music = ""
	current_voice = ""


func _process(delta: float) -> void:
	_duck = move_toward(_duck, DUCK_DB if current_voice != "" else 0.0, DUCK_SPEED * delta)
	for fader in _music:
		_fade(fader, delta, _duck)
	for bed: Fader in _beds.values():
		_fade(bed, delta, 0.0)


## Equal power: the two halves of a crossfade add up to one loudness.
func _fade(fader: Fader, delta: float, duck: float) -> void:
	if fader.cue == null:
		return
	fader.gain = move_toward(fader.gain, fader.goal, fader.speed * delta)
	if fader.gain <= 0.0 and fader.goal <= 0.0:
		fader.player.stop()
		return
	fader.player.volume_db = fader.cue.base_db + fader.extra_db + duck + maxf(SILENT_DB, linear_to_db(sin(fader.gain * PI * 0.5)))


func _on_voice_finished() -> void:
	var id := current_voice
	current_voice = ""
	if id != "":
		voice_finished.emit(id)


func _claim_effect() -> AudioStreamPlayer:
	for player in _effects:
		if not player.playing:
			return player
	_next_effect = (_next_effect + 1) % _effects.size()
	return _effects[_next_effect]


func _find(id: String, kind: String) -> Cue:
	var cue: Cue = _cues.get(id)
	if cue == null or cue.kind != kind:
		_warn(kind, id)
		return null
	return cue


func _warn(what: String, title: String) -> void:
	if not _unknown.has(what + title):
		_unknown[what + title] = true
		push_warning("CozyAudioWave2 knows no %s called \"%s\"" % [what, title])


func _make_player(title: String, bus: String) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.name = title
	player.bus = bus
	add_child(player)
	return player


## The same buses as cozy_audio.gd makes, whichever of the two comes first.
func _ensure_buses() -> void:
	for bus: String in ["Ambience", "SFX", "Music", "UI"]:
		if AudioServer.get_bus_index(bus) == -1:
			AudioServer.add_bus()
			var at := AudioServer.bus_count - 1
			AudioServer.set_bus_name(at, bus)
			AudioServer.set_bus_send(at, "Master")
			if bus == "SFX":
				AudioServer.add_bus_effect(at, AudioEffectHardLimiter.new())


func _read_manifest(kind: String) -> void:
	var path: String = AUDIO_DIR + MANIFESTS[kind][0]
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(path)) != OK:
		load_errors.append(path)
		push_error("%s line %d: %s" % [path, json.get_error_line(), json.get_error_message()])
		return
	for row: Dictionary in json.data[MANIFESTS[kind][1]]:
		var cue := Cue.new()
		cue.id = row.id
		cue.kind = kind
		cue.bus = row.get("bus", "SFX")
		cue.base_db = row.get("base_db", 0.0)
		cue.loop = row.get("loop", false)
		cue.jitter = row.get("pitch_jitter", 0.0)
		cue.subtitle = row.get("subtitle", "")
		cue.speaker = row.get("speaker", "")
		cue.stream = _open(AUDIO_DIR + String(row.file_rel), cue.loop)
		if cue.stream == null:
			load_errors.append(cue.id)
			push_error("Cannot read %s" % row.file_rel)
		else:
			_cues[cue.id] = cue


static func _open(path: String, loop: bool) -> AudioStream:
	var stream: AudioStreamMP3 = null
	if FileAccess.file_exists(path):
		stream = AudioStreamMP3.load_from_file(path)
	elif ResourceLoader.exists(path):
		stream = (load(path) as AudioStreamMP3).duplicate()
	if stream == null or stream.get_length() <= 0.0:
		return null
	stream.loop = loop
	return stream
