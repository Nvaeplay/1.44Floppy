extends Node3D
## Small life on the West Bank: fireflies, moths at the lanterns, petals under the violet
## canopy, mist low over the water, and three quiet loops of sound. Everything is made in
## code, casts no shadow and brings no lights.
##
## Keep this node at the origin of the world's viewport. Call setup() once, then step()
## every tick. The layout comes out the same every run.
##
## Each kind is one MultiMesh for the whole province. Only what stands near the wizard is
## moved; the rest is scaled to nothing. All motion is worked out from the clock alone, so
## whatever wakes up is already where it should be.

const Data := preload("res://province/scripts/province_data.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")

const SEED := 1442
const KINDS: Array[String] = ["fireflies", "moths", "petals", "mist"]

## Nothing further than this from the wizard is shown.
const ACTIVE_RADIUS := 110.0
## The wizard walks this far before anyone looks again at who is near.
const WAKE_STEP := 2.0
## Includes the 5.5 m petal fall and the outer edge of a sliding mist ribbon.
const WANDER := 6.0
## Mist thins out over this many metres before the edge, so it never pops.
const MIST_FADE := 25.0

const GOLD := Color("ffd055")
const CYAN := Color("78e8ff")
const PHOSPHOR := Color("68ffae")
## How far the reveal carries a firefly from its own colour toward phosphor.
const REVEAL_SHIFT := 0.75
const MOTH_COLORS: Array[Color] = [Color("ffe6c0"), Color("d9c8f6")]
const PETAL_COLORS: Array[Color] = [Color("c868ff"), Color("ee8bff")]
const RIVER_MIST := Color("6f8fe6")
const BOG_MIST := Color("7fae94")

## Where fireflies gather: middle, inner and outer radius, how many, and how many of those
## are cyan. The last two keep the places where the wizard starts out alive.
const FIREFLY_HAUNTS := [
	[Vector2(-178, -162), 6.0, 42.0, 44, 19],
	[Vector2(-236, -226), 14.0, 32.0, 22, 4],
	[Vector2(-118, -196), 4.0, 24.0, 22, 2],
	[Vector2(-96, 22), 4.0, 24.0, 28, 17],
	[Vector2(-172, 138), 28.0, 58.0, 28, 4],
	[Vector2(-148, 178), 6.0, 32.0, 20, 2],
	[Vector2(-58, 4), 12.0, 24.0, 16, 2],
	[Vector2(0, 0), 17.0, 29.0, 22, 3],
	[Vector2(148, -96), 3.0, 17.0, 18, 2],
]
## They keep in loose groups, so there is dark between them.
const GROUP_SIZE := 5
const GROUP_RADIUS := 7.0

const MOTHS := 75
const MOTHS_PER_LAMP := 2.5
## Moths stay west of this line and out of the Citadel.
const WEST_X := -10.0
const CITADEL_REACH := 48.0

## Where petals fall: middle, inner and outer radius, how many.
const CANOPIES := [
	[Vector2(-178, -162), 8.0, 42.0, 44],
	[Vector2(-236, -226), 18.0, 36.0, 22],
	[Vector2(-118, -196), 10.0, 36.0, 24],
]
const PETAL_TOP := 5.5
const PETAL_LOW := 0.15

const BLIGHTMIRE_MIST := 26
const COVEN_MIST := 12
const RIVER_MIST_COUNT := 17

## Every brazier in ProvinceWorld, as (x, z), for the crackle.
const HEARTHS: Array[Vector2] = [
	Vector2(-152.8, -157.3), Vector2(-157.3, -152.8), Vector2(-122, -202), Vector2(-114, -202),
	Vector2(-222.9, -220.7), Vector2(-230.7, -212.9), Vector2(-178, 144.5), Vector2(-150, 186.5), Vector2(-142, 186.5),
	Vector2(-229, 232.5), Vector2(-59.3, 122.7), Vector2(-64.5, 127.1), Vector2(-57, 145.5), Vector2(-43, 134),
	Vector2(-4.5, 5.5), Vector2(4.5, 5.5), Vector2(-5.4, 35.5), Vector2(5.4, 35.5), Vector2(-5.4, -35.5), Vector2(5.4, -35.5),
	Vector2(-35.5, -5.4), Vector2(-35.5, 5.4), Vector2(35.5, -5.4), Vector2(35.5, 5.4), Vector2(21.5, -110),
	Vector2(149.5, -105.5), Vector2(151.5, -87), Vector2(90.4, -205), Vector2(97.6, -205), Vector2(184, -151),
	Vector2(195, -163.5), Vector2(234.4, -72.6), Vector2(234.4, -63.4), Vector2(14.2, 213.2), Vector2(21.8, 213.2),
	Vector2(3.8, 201.2), Vector2(3.8, 208.8), Vector2(193.6, 141.4), Vector2(193.6, 148.6), Vector2(165.5, 243),
]
## West Bank lantern posts, for when setup() is given no lamps.
const LANTERNS: Array[Vector2] = [
	Vector2(-83.6, 17.6), Vector2(-109, 19.5), Vector2(-98, 36.5), Vector2(-184, -152), Vector2(-171.5, -172.2),
	Vector2(-126.5, -202), Vector2(-108, -201), Vector2(-114, -187), Vector2(-164, 137), Vector2(-181, 128),
	Vector2(-161, 181), Vector2(-137, 181.5), Vector2(-157.5, 172), Vector2(-236, 48.5), Vector2(-234.5, 226),
	Vector2(-217, 228.5), Vector2(-227, 213), Vector2(-69, 133),
]
const HEARTH_LIGHT := 1.2
const LANTERN_LIGHT := 1.9

const MIX_RATE := 22050
## Synthesize at half rate, then interpolate adjacent PCM samples in pairs.
const BAKE_RATE := 11025
const LOOP_SECONDS := 3.0
const CROSSFADE_SECONDS := 0.25
const WIND_DB := -22.0
const WATER_DB := -18.0
const EMBER_DB := -24.0
## First person lowers the wind and the river by this much.
const FP_DUCK_DB := 5.0
const EMITTER_PICK_EVERY := 0.25
const EMITTER_GLIDE := 3.0
## An emitter that has to move further than this was left behind by a warp.
const EMITTER_JUMP := 40.0
const EAR_HEIGHT := 1.0

const FLOATS := 16                  ## per instance: twelve of transform, four of colour
const PLACE_TRIES := 400

var reveal := 0.0
var wind_player: AudioStreamPlayer
var water_player: AudioStreamPlayer3D
var ember_player: AudioStreamPlayer3D
var listener: AudioListener3D

var _swarms := {}
var _height_at: Callable = Terrain.sample_height
var _rng := RandomNumberGenerator.new()
var _built := false
var _build_ms := 0.0
var _audio_ms := 0.0
var _step_us := 0.0

var _clock := 0.0
var _petal_phase := 0
var _focus := Vector3.INF
var _lamps: Array[Vector3] = []
var _hearths: Array[Vector3] = []
var _wet_grid := PackedVector2Array()

var _muted := false
var _duck_db := 0.0
var _audible := false
var _pick_wait := 0.0
var _water_target := Vector3.INF
var _ember_target := Vector3.INF


## One kind of thing, its MultiMesh and who is awake.
class Swarm:
	var node: MultiMeshInstance3D
	var buffer := PackedFloat32Array()
	var homes := PackedVector3Array()
	var members: Array[Mote] = []
	var awake: Array[Mote] = []

	func wake(focus: Vector3) -> void:
		var reach := ACTIVE_RADIUS - WAKE_STEP - WANDER
		awake.clear()
		for k in homes.size():
			var away := homes[k].distance_squared_to(focus)
			var mote := members[k]
			if away <= reach * reach:
				awake.append(mote)
				mote.nearness = clampf((reach - sqrt(away)) / MIST_FADE, 0.0, 1.0)
				mote.is_awake = true
			elif mote.is_awake:
				mote.is_awake = false
				mote.hide(buffer)
		node.visible = not awake.is_empty()

	func push() -> void:
		node.multimesh.buffer = buffer


## One instance. `slot` is where its numbers start in the buffer.
class Mote:
	var slot := 0
	var home := Vector3.ZERO
	var color := Color.WHITE
	var size := 1.0
	var is_awake := false
	var nearness := 1.0                 ## 0 at the edge of sight, 1 well inside

	func draw(_clock: float, _out: PackedFloat32Array) -> void:
		pass

	func hide(out: PackedFloat32Array) -> void:
		for row: int in [0, 4, 8]:
			out[slot + row] = 0.0
			out[slot + row + 1] = 0.0
			out[slot + row + 2] = 0.0

	func paint(out: PackedFloat32Array, shade: Color) -> void:
		out[slot + 12] = shade.r
		out[slot + 13] = shade.g
		out[slot + 14] = shade.b
		out[slot + 15] = shade.a


## Follows a closed three-way sine path and lights up for part of each beat.
class Firefly extends Mote:
	var sway := Vector3.ONE
	var turn := 0.2                     ## radians a second along the path
	var start := 0.0
	var skew := 0.0
	var across := 1.0                   ## 1 rounds an ellipse, 2 a figure of eight
	var lift := 2.0
	var beat := 0.25
	var lag := 0.0
	var glow_share := 0.6

	func glow(clock: float) -> float:
		var t := fposmod(clock * beat + lag, 1.0) / glow_share
		if t >= 1.0:
			return 0.0
		# Rises a little faster than it dies away.
		var s := sin(PI * t * (1.6 - 0.6 * t))
		return s * s

	func spot(clock: float) -> Vector3:
		var t := clock * turn + start
		return Vector3(home.x + sway.x * sin(t), home.y + sway.y * sin(t * lift + lag),
				home.z + sway.z * sin(t * across + skew))

	func draw(clock: float, out: PackedFloat32Array) -> void:
		var wide := size * glow(clock)
		out[slot] = wide
		out[slot + 5] = wide
		out[slot + 10] = wide
		if wide == 0.0:
			return
		var at := spot(clock)
		out[slot + 3] = at.x
		out[slot + 7] = at.y
		out[slot + 11] = at.z


## Circles a lamp, now closer and now further out, on beating wings.
class Moth extends Mote:
	var turn := 1.0                     ## radians a second; negative goes the other way
	var start := 0.0
	var near := 0.4
	var far := 1.4
	var stray := 1.7
	var flap := 85.0

	func draw(clock: float, out: PackedFloat32Array) -> void:
		var t := clock * turn + start
		var c := cos(t)
		var s := sin(t)
		var away := lerpf(near, far, 0.5 + 0.5 * sin(t * stray + start * 3.0))
		out[slot + 3] = home.x + c * away
		out[slot + 7] = home.y + 0.14 * sin(t * 2.3 + start) + 0.06 * sin(t * 5.1)
		out[slot + 11] = home.z + s * away
		# The wings are a V: narrowing it while it rises reads as a beat.
		var wing := 0.55 + 0.6 * sin(clock * flap + start)
		var wide := size * cos(wing)
		var ahead := size if turn > 0.0 else -size
		out[slot] = c * wide
		out[slot + 8] = s * wide
		out[slot + 5] = size * sin(wing)
		out[slot + 2] = -s * ahead
		out[slot + 10] = c * ahead


## Rocks from side to side on its way down, then starts again at the top.
class Petal extends Mote:
	var pace := 0.1                     ## falls a second
	var lag := 0.0
	var rock := 1.2
	var swing := 0.3
	var yaw := 0.0

	func draw(clock: float, out: PackedFloat32Array) -> void:
		var t := fposmod(clock * pace + lag, 1.0)
		var beat := clock * rock + yaw * 5.0
		var side := sin(beat)
		var tilt := 0.75 * cos(beat)
		var facing := yaw + 0.5 * sin(beat * 0.37)
		var c := cos(facing)
		var s := sin(facing)
		# Grows in at the top and shrinks away at the ground.
		var wide := size * minf(minf(t, 1.0 - t) * 16.0, 1.0)
		var level := wide * cos(tilt)
		var steep := wide * sin(tilt)
		out[slot] = c * level
		out[slot + 1] = -c * steep
		out[slot + 2] = s * wide
		out[slot + 3] = home.x + c * side * swing
		out[slot + 4] = steep
		out[slot + 5] = level
		out[slot + 8] = -s * level
		out[slot + 9] = s * steep
		out[slot + 10] = c * wide
		out[slot + 11] = home.z - s * side * swing
		out[slot + 7] = home.y + lerpf(PETAL_TOP, PETAL_LOW, t)


## A flat ribbon that slides back and forth along its own length.
class Wisp extends Mote:
	var along := Vector2.RIGHT
	var half := Vector2(3.0, 1.2)
	var drift := 1.0
	var turn := 0.15
	var start := 0.0

	func draw(clock: float, out: PackedFloat32Array) -> void:
		var t := clock * turn + start
		var slide := drift * sin(t)
		var swell := 1.0 + 0.08 * sin(t * 1.7)
		out[slot] = along.x * half.x * swell
		out[slot + 2] = -along.y * half.y * swell
		out[slot + 3] = home.x + along.x * slide
		out[slot + 5] = 1.0
		out[slot + 7] = home.y + 0.04 * sin(t * 2.3)
		out[slot + 8] = along.y * half.x * swell
		out[slot + 10] = along.x * half.y * swell
		out[slot + 11] = home.z + along.y * slide
		out[slot + 15] = (0.14 + 0.035 * sin(t * 1.3 + 1.0)) * nearness


func _init() -> void:
	name = "ProvinceAmbience"


func _enter_tree() -> void:
	# A SubViewport hears nothing in 3D unless told to.
	get_viewport().audio_listener_enable_3d = true


## Makes everything. `lamp_positions` are the lights moths circle; those outside the West
## Bank are ignored. Without any, moths take the lanterns listed above. Does nothing the
## second time.
func setup(terrain: Terrain, lamp_positions: Array[Vector3] = []) -> void:
	if _built:
		return
	_built = true
	var began := Time.get_ticks_usec()
	Relief.ensure()
	_height_at = Callable(terrain, "sample_height")
	_rng.seed = SEED

	_light_hearths(lamp_positions)
	_choose_lamps(lamp_positions)
	# Lamp inventory changes should only relocate the moths.
	_rng.seed = SEED
	_add_swarm("fireflies", _place_fireflies(), _firefly_mesh(), _bug_paint(Color(1.3, 1.3, 1.3), true))
	_add_swarm("moths", _place_moths(), _moth_mesh(), _bug_paint(Color(0.85, 0.85, 0.85)))
	_add_swarm("petals", _place_petals(), _petal_mesh(), _bug_paint(Color(0.8, 0.8, 0.8)))
	_add_swarm("mist", _place_mist(), _mist_mesh(), _mist_paint())
	_index_water()

	var baked := Time.get_ticks_usec()
	_make_audio()
	_audio_ms = (Time.get_ticks_usec() - baked) / 1000.0
	_build_ms = (Time.get_ticks_usec() - began) / 1000.0


# Every tick

## `fp_blend` is 0 in the isometric view and 1 in first person.
func step(dt: float, focus_pos: Vector3, fp_blend := 0.0) -> void:
	if not _built:
		return
	var began := Time.get_ticks_usec()
	_clock += dt
	var moved := _focus.distance_squared_to(focus_pos) > WAKE_STEP * WAKE_STEP or not _focus.is_finite()
	if moved:
		_focus = focus_pos
		for kind in KINDS:
			_swarms[kind].wake(focus_pos)
	_petal_phase = 1 - _petal_phase
	for kind in KINDS:
		var swarm: Swarm = _swarms[kind]
		if swarm.awake.is_empty():
			continue
		var out := swarm.buffer
		# At 60 Hz a petal falls at most 11 mm per tick. Stagger its updates
		# across frames, always refreshing the entire layer when streaming.
		if kind == "petals" and not moved and dt > 0.0 and dt <= 1.0 / 59.0:
			for k in range(_petal_phase, swarm.awake.size(), 2):
				swarm.awake[k].draw(_clock, out)
		else:
			for mote in swarm.awake:
				mote.draw(_clock, out)
		swarm.push()
	_step_audio(dt, focus_pos, clampf(fp_blend, 0.0, 1.0))
	_step_us = lerpf(_step_us, Time.get_ticks_usec() - began, 0.02 if _step_us > 0.0 else 1.0)


## 0 is magic, 1 is the machine underneath.
func set_reveal(amount: float) -> void:
	amount = clampf(amount, 0.0, 1.0)
	if amount == reveal:
		return
	reveal = amount
	if not _built:
		return
	var swarm: Swarm = _swarms["fireflies"]
	for fly in swarm.members:
		fly.paint(swarm.buffer, fly.color.lerp(PHOSPHOR, REVEAL_SHIFT * reveal))
	swarm.push()


## Keep loop phase while muted, even when the camera changes.
func mute_audio(muted: bool) -> void:
	_muted = muted
	if _built:
		_apply_levels()


func _apply_levels() -> void:
	wind_player.volume_db = -100.0 if _muted else WIND_DB - _duck_db
	water_player.volume_db = -100.0 if _muted else WATER_DB - _duck_db
	water_player.max_db = water_player.volume_db
	ember_player.volume_db = -100.0 if _muted else EMBER_DB
	ember_player.max_db = ember_player.volume_db


func get_stats() -> Dictionary:
	var stats := {}
	var awake := {}
	var triangles := 0
	for kind: String in _swarms:
		var swarm: Swarm = _swarms[kind]
		stats[kind] = swarm.members.size()
		awake[kind] = swarm.awake.size()
		var mesh := swarm.node.multimesh.mesh as ArrayMesh
		triangles += swarm.members.size() * mesh.surface_get_array_len(0) / 3
	stats["awake"] = awake
	stats["glowing"] = shown("fireflies").size()
	stats["lamps"] = _lamps.size()
	stats["layers"] = _swarms.size()
	stats["triangles"] = triangles
	stats["audio_loops"] = 3 if _built else 0
	stats["audible"] = _audible and not _muted
	stats["muted"] = _muted
	stats["reveal"] = reveal
	stats["audio_ms"] = _audio_ms
	stats["build_ms"] = _build_ms
	stats["step_us"] = _step_us
	return stats


## Where every visible member of a kind is right now.
func shown(kind: String) -> PackedVector3Array:
	var spots := PackedVector3Array()
	if not _swarms.has(kind):
		return spots
	var swarm: Swarm = _swarms[kind]
	for mote in swarm.awake:
		var k := mote.slot
		if swarm.buffer[k] != 0.0 or swarm.buffer[k + 8] != 0.0:
			spots.append(Vector3(swarm.buffer[k + 3], swarm.buffer[k + 7], swarm.buffer[k + 11]))
	return spots


# Who lives where

func _place_fireflies() -> Array[Mote]:
	var flies: Array[Mote] = []
	for haunt: Array in FIREFLY_HAUNTS:
		var count: int = haunt[3]
		var groups: Array[Vector2] = []
		for k in ceili(float(count) / GROUP_SIZE):
			groups.append(_in_ring(haunt[0], haunt[1], haunt[2]))
		for k in count:
			var fly := Firefly.new()
			fly.color = CYAN if k < haunt[4] else GOLD
			_settle_firefly(fly, haunt, groups)
			fly.size = _rng.randf_range(0.026, 0.034)
			fly.start = _rng.randf_range(0.0, TAU)
			fly.skew = _rng.randf_range(0.0, TAU)
			fly.across = 1.0 if _rng.randf() < 0.5 else 2.0
			fly.lift = 2.0 if _rng.randf() < 0.5 else 3.0
			# Average speed along the path comes out at the wanted pace.
			var reach := Vector3(fly.sway.x, fly.sway.y * fly.lift, fly.sway.z * fly.across).length() / sqrt(2.0)
			fly.turn = _rng.randf_range(0.38, 0.68) / reach
			fly.beat = 1.0 / _rng.randf_range(2.6, 5.2)
			fly.lag = _rng.randf()
			fly.glow_share = _rng.randf_range(0.55, 0.65)
			flies.append(fly)
	return flies


## Finds a firefly a spot near one of the groups where its whole path clears the ground and
## stays low over it.
func _settle_firefly(fly: Firefly, haunt: Array, groups: Array[Vector2]) -> void:
	for turn in PLACE_TRIES:
		var middle: Vector2 = groups[_rng.randi() % groups.size()]
		if turn > PLACE_TRIES / 4:
			middle = _in_ring(haunt[0], haunt[1], haunt[2])
		var at := middle + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * GROUP_RADIUS * _rng.randf()
		var wide := Vector2(_rng.randf_range(0.9, 2.0), _rng.randf_range(0.9, 2.0))
		var high := -INF
		var bed := INF
		for k in 9:
			var way := Vector2.from_angle(k * TAU / 8.0) * sqrt(2.0) if k < 8 else Vector2.ZERO
			var p := at + (way * wide).clamp(-wide, wide)
			var ground := Terrain.sample_height(p.x, p.y)
			bed = minf(bed, ground)
			high = maxf(high, maxf(ground, _water_level(p.x, p.y)))
			if high - bed > Relief.DEEP:
				break
		var bottom := high + 0.45
		var top := bed + 1.75
		if top - bottom < 0.4:
			continue
		var y := lerpf(bottom, top, _rng.randf_range(0.3, 0.7))
		fly.home = Vector3(at.x, y, at.y)
		fly.sway = Vector3(wide.x, minf(y - bottom, top - y) * _rng.randf_range(0.6, 1.0), wide.y)
		return
	push_error("no room for a firefly at %s" % haunt[0])


func _place_moths() -> Array[Mote]:
	var moths: Array[Mote] = []
	if _lamps.is_empty():
		return moths
	for k in MOTHS:
		var lamp := _lamps[k % _lamps.size()]
		var moth := Moth.new()
		var y := maxf(lamp.y + _rng.randf_range(-0.1, 0.35), _surface(lamp.x, lamp.z) + 0.7)
		moth.home = Vector3(lamp.x, y, lamp.z)
		moth.near = _rng.randf_range(0.4, 0.6)
		moth.far = _rng.randf_range(0.8, 1.4)
		moth.turn = _rng.randf_range(0.7, 1.25) / ((moth.near + moth.far) * 0.5) * (1.0 if _rng.randf() < 0.5 else -1.0)
		moth.stray = _rng.randf_range(1.3, 2.7)
		moth.start = _rng.randf_range(0.0, TAU)
		moth.flap = TAU * _rng.randf_range(12.0, 16.0)
		moth.size = _rng.randf_range(0.038, 0.048)
		moth.color = MOTH_COLORS[k % 2]
		moths.append(moth)
	return moths


func _place_petals() -> Array[Mote]:
	var petals: Array[Mote] = []
	for canopy: Array in CANOPIES:
		var center: Vector2 = canopy[0]
		# Keep the whole swing on a level pad so the fall needs no terrain queries.
		var flat_radius: float = Data.get_poi_at(center.x, center.y).flat_r
		var outer := minf(canopy[2], flat_radius - 0.45)
		for k: int in canopy[3]:
			var petal := Petal.new()
			var at := Vector2.ZERO
			for turn in PLACE_TRIES:
				at = _in_ring(center, canopy[1], outer)
				if Terrain.sample_biome_weights(at.x, at.y).g > 0.5 and not Terrain.is_in_deep_water(at.x, at.y):
					break
			petal.swing = _rng.randf_range(0.2, 0.45)
			petal.home = Vector3(at.x, Terrain.sample_height(at.x, at.y), at.y)
			petal.pace = _rng.randf_range(0.35, 0.65) / (PETAL_TOP - PETAL_LOW)
			petal.lag = _rng.randf()
			petal.rock = _rng.randf_range(1.0, 1.9)
			petal.yaw = _rng.randf_range(0.0, TAU)
			petal.size = _rng.randf_range(0.055, 0.085)
			petal.color = PETAL_COLORS[k % 2]
			petals.append(petal)
	return petals


func _place_mist() -> Array[Mote]:
	var wisps: Array[Mote] = []
	var mire: Vector2 = Data.get_poi("blightmire").center
	var coven: Vector2 = Data.get_poi("stilt_coven").center
	for k in BLIGHTMIRE_MIST:
		wisps.append(_settle_wisp(func() -> Vector2: return _in_ring(mire, 42.0, 64.0), BOG_MIST))
	for k in COVEN_MIST:
		wisps.append(_settle_wisp(func() -> Vector2: return _in_ring(coven, 26.0, 42.0), BOG_MIST))
	for k in RIVER_MIST_COUNT:
		wisps.append(_settle_wisp(_by_the_river, RIVER_MIST))
	return wisps


## Lays a ribbon where the water is open under its whole path, clear of the roads.
func _settle_wisp(pick: Callable, tint: Color) -> Wisp:
	var wisp := Wisp.new()
	for turn in PLACE_TRIES:
		var at: Vector2 = pick.call()
		var in_river := Relief.sample(Relief.shore, at.x, at.y) < 0.0
		var along := Vector2.from_angle(_rng.randf_range(0.0, TAU))
		if in_river:
			var c := Relief.corners(at.x, at.y)
			along = Relief.flow[c[0]].normalized()
		var half := Vector2(_rng.randf_range(2.0, 3.6), _rng.randf_range(0.8, 1.4))
		var drift := _rng.randf_range(0.6, 1.5)
		var level := _surface(at.x, at.y)
		var clear := true
		for i: float in [-1.0, -0.5, 0.0, 0.5, 1.0]:
			for j: float in [-1.0, 0.0, 1.0]:
				var p := at + along * i * (half.x + drift) + along.orthogonal() * j * half.y
				clear = clear and _is_wet(p.x, p.y) and is_equal_approx(_surface(p.x, p.y), level)
				clear = clear and Terrain.sample_biome_weights(p.x, p.y).r < 0.05
		if not clear:
			continue
		wisp.home = Vector3(at.x, level + _rng.randf_range(0.18, 0.4), at.y)
		wisp.along = along
		wisp.half = half
		wisp.drift = drift
		wisp.turn = _rng.randf_range(0.1, 0.2)
		wisp.start = _rng.randf_range(0.0, TAU)
		wisp.color = tint.lerp(RIVER_MIST, _rng.randf_range(0.0, 0.35))
		return wisp
	push_error("no open water for mist")
	return wisp


## A spot in the water close under one of the west arm's banks.
func _by_the_river() -> Vector2:
	var line := Data.RIVER_WEST
	var k := _rng.randi() % (line.size() - 3)
	var from := Vector2(line[k].x, line[k].y)
	var to := Vector2(line[k + 1].x, line[k + 1].y)
	var side := 1.0 if _rng.randf() < 0.5 else -1.0
	return from.lerp(to, _rng.randf()) + (to - from).normalized().orthogonal() * side * _rng.randf_range(2.0, 5.0)


func _in_ring(middle: Vector2, inner: float, outer: float) -> Vector2:
	var away := sqrt(_rng.randf_range(inner * inner, outer * outer))
	return middle + Vector2.from_angle(_rng.randf_range(0.0, TAU)) * away


## Height of the ground, or of the water standing on it.
func _surface(x: float, z: float) -> float:
	return maxf(_height_at.call(x, z), _water_level(x, z))


func _water_level(x: float, z: float) -> float:
	if Relief.sample(Relief.shore, x, z) < Relief.SHORE_REACH:
		return Relief.river_level(z)
	if Relief.sample(Relief.bog, x, z) < Relief.SHORE_REACH:
		return Data.LEVEL_BOG
	return -INF


func _is_wet(x: float, z: float) -> bool:
	return _water_level(x, z) > _height_at.call(x, z)


## Puts each brazier's fire where its lamp is, if setup() was told of one there.
func _light_hearths(lamp_positions: Array[Vector3]) -> void:
	for hearth in HEARTHS:
		var fire := Vector3(hearth.x, _surface(hearth.x, hearth.y) + HEARTH_LIGHT, hearth.y)
		for lamp in lamp_positions:
			if Vector2(lamp.x, lamp.z).distance_to(hearth) < 0.5:
				fire = lamp
				break
		_hearths.append(fire)


## Picks which lamps draw moths, spread over the whole West Bank.
func _choose_lamps(lamp_positions: Array[Vector3]) -> void:
	var found: Array[Vector3] = []
	for lamp in lamp_positions:
		if _draws_moths(lamp):
			found.append(lamp)
	if found.is_empty():
		for post in LANTERNS:
			found.append(Vector3(post.x, _surface(post.x, post.y) + LANTERN_LIGHT, post.y))
		found.append_array(_hearths.filter(_draws_moths))
	for k in range(found.size() - 1, 0, -1):
		var other := _rng.randi() % (k + 1)
		var held := found[k]
		found[k] = found[other]
		found[other] = held
	_lamps = found.slice(0, ceili(MOTHS / MOTHS_PER_LAMP))


static func _draws_moths(lamp: Vector3) -> bool:
	return lamp.x < WEST_X and Vector2(lamp.x, lamp.z).length() > CITADEL_REACH


# Shapes and paint

func _add_swarm(kind: String, members: Array[Mote], mesh: Mesh, paint: Material) -> void:
	var swarm := Swarm.new()
	swarm.members = members
	swarm.buffer.resize(members.size() * FLOATS)
	for k in members.size():
		members[k].slot = k * FLOATS
		members[k].paint(swarm.buffer, members[k].color.lerp(PHOSPHOR, REVEAL_SHIFT * reveal) if kind == "fireflies" else members[k].color)
		swarm.homes.append(members[k].home)

	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_colors = true
	multimesh.mesh = mesh
	# Spares the engine from measuring every instance again each tick.
	multimesh.custom_aabb = AABB(Vector3(-Data.HALF, -10.0, -Data.HALF), Vector3(Data.SIZE, 60.0, Data.SIZE))
	multimesh.instance_count = members.size()

	swarm.node = MultiMeshInstance3D.new()
	swarm.node.name = kind.capitalize()
	swarm.node.multimesh = multimesh
	swarm.node.material_override = paint
	swarm.node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	swarm.node.visible = false
	add_child(swarm.node)
	swarm.push()
	_swarms[kind] = swarm


## Glows by itself. `gain` over 1 lets a touch of the glow effect catch it.
static func _bug_paint(gain: Color, through_fog := false) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.vertex_color_use_as_albedo = true
	m.vertex_color_is_srgb = true
	m.albedo_color = gain
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.disable_fog = through_fog
	m.render_priority = 1 if through_fog else 0
	return m


static func _mist_paint() -> StandardMaterial3D:
	var m := _bug_paint(Color.WHITE)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	# Always over the water, whose falls and foam use 1 and 2.
	m.render_priority = 3
	return m


static func _mesh_of(points: PackedVector3Array, colors := PackedColorArray()) -> ArrayMesh:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	if not colors.is_empty():
		arrays[Mesh.ARRAY_COLOR] = colors
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


## An octahedron of radius 1.
static func _firefly_mesh() -> ArrayMesh:
	var points := PackedVector3Array()
	var belt: Array[Vector3] = [Vector3.RIGHT, Vector3.BACK, Vector3.LEFT, Vector3.FORWARD]
	for tip: Vector3 in [Vector3.UP, Vector3.DOWN]:
		for k in 4:
			points.append_array([tip, belt[k], belt[(k + 1) % 4]])
	return _mesh_of(points)


## Two wings in a V, nose along +Z. Moth.draw() folds and spreads them.
static func _moth_mesh() -> ArrayMesh:
	return _mesh_of(PackedVector3Array([
		Vector3(0.0, 0.0, 0.7), Vector3(1.0, 1.0, 0.25), Vector3(0.0, 0.0, -0.5),
		Vector3(0.0, 0.0, 0.7), Vector3(0.0, 0.0, -0.5), Vector3(-1.0, 1.0, 0.25)]))


## A pointed leaf with a crease down the middle.
static func _petal_mesh() -> ArrayMesh:
	return _mesh_of(PackedVector3Array([
		Vector3(0.0, 0.0, -1.0), Vector3(0.5, 0.18, 0.1), Vector3(0.0, 0.0, 1.0),
		Vector3(0.0, 0.0, -1.0), Vector3(0.0, 0.0, 1.0), Vector3(-0.5, 0.18, 0.1)]))


## A flat disc of radius 1 that thins out to nothing at the rim.
static func _mist_mesh() -> ArrayMesh:
	const RINGS := 4
	const SEGMENTS := 14
	var points := PackedVector3Array()
	var colors := PackedColorArray()
	for ring in RINGS:
		for segment in SEGMENTS:
			for corner: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
				if ring == 0 and corner == Vector2i(0, 1):
					points.resize(points.size() - 2)
					colors.resize(colors.size() - 2)
					break
				var out_to := float(ring + corner.x) / RINGS
				var spoke := Vector2.from_angle((segment + corner.y) * TAU / SEGMENTS) * out_to
				points.append(Vector3(spoke.x, 0.0, spoke.y))
				colors.append(Color(1.0, 1.0, 1.0, 1.0 - smoothstep(0.0, 1.0, out_to)))
	return _mesh_of(points, colors)


# Sound

func _make_audio() -> void:
	# Each bake owns its RNG, samples and WAV. Keep all scene work on this
	# thread and join before setup returns, including on single-thread builds.
	var wind_job := Thread.new()
	var water_job := Thread.new()
	var threaded := OS.get_processor_count() > 1 and not OS.has_feature("web")
	var baking_wind := threaded and wind_job.start(_bake_wind) == OK
	var baking_water := threaded and water_job.start(_bake_water) == OK
	var embers := _bake_embers()
	var wind: AudioStreamWAV = wind_job.wait_to_finish() if baking_wind else _bake_wind()
	var water: AudioStreamWAV = water_job.wait_to_finish() if baking_water else _bake_water()

	wind_player = AudioStreamPlayer.new()
	wind_player.name = "WindCrickets"
	wind_player.stream = wind
	wind_player.volume_db = WIND_DB
	add_child(wind_player)
	water_player = _emitter("WaterMurmur", water, WATER_DB, 9.0, 70.0)
	ember_player = _emitter("EmberCrackle", embers, EMBER_DB, 3.5, 28.0)
	# The isometric camera hangs 44 m away, so the ears go to the wizard instead.
	listener = AudioListener3D.new()
	listener.name = "Ears"
	add_child(listener)
	listener.make_current()
	_audible = AudioServer.get_driver_name() != "Dummy" and DisplayServer.get_name() != "headless"
	mute_audio(_muted)


func _emitter(title: String, stream: AudioStreamWAV, loudness: float, near: float, far: float) -> AudioStreamPlayer3D:
	var player := AudioStreamPlayer3D.new()
	player.name = title
	player.stream = stream
	player.volume_db = loudness
	# Never louder than this, however close.
	player.max_db = loudness
	player.unit_size = near
	player.max_distance = far
	add_child(player)
	return player


func _step_audio(dt: float, focus_pos: Vector3, fp_blend: float) -> void:
	if _duck_db != FP_DUCK_DB * fp_blend:
		_duck_db = FP_DUCK_DB * fp_blend
		_apply_levels()

	_pick_wait -= dt
	var warp := not _water_target.is_finite() or listener.position.distance_squared_to(focus_pos) > EMITTER_JUMP * EMITTER_JUMP
	if _pick_wait <= 0.0 or warp:
		_pick_wait = EMITTER_PICK_EVERY
		_water_target = nearest_water(focus_pos)
		_ember_target = _nearest_hearth(focus_pos)
	if warp:
		water_player.position = _water_target
		ember_player.position = _ember_target
	else:
		_glide(water_player, _water_target, dt)
		_glide(ember_player, _ember_target, dt)

	listener.position = focus_pos + Vector3.UP * EAR_HEIGHT
	if not is_inside_tree():
		return
	var camera := get_viewport().get_camera_3d()
	if camera != null:
		listener.basis = camera.global_basis
	if _audible and not _muted and not wind_player.playing:
		wind_player.play()
		water_player.play()
		ember_player.play()


static func _glide(player: AudioStreamPlayer3D, target: Vector3, dt: float) -> void:
	player.position = player.position.lerp(target, 1.0 - exp(-EMITTER_GLIDE * dt))


## The bog has raised islands and roads. Use the finished terrain, since the
## nominal water outlines include the dry pads beneath both camps.
func _index_water() -> void:
	for j in Relief.N:
		for i in Relief.N:
			var v := j * Relief.N + i
			if minf(Relief.shore[v], Relief.bog[v]) >= Relief.SHORE_REACH:
				continue
			var p := Relief.spot(i, j)
			var level := Relief.river_level(p.y) if Relief.shore[v] < Relief.SHORE_REACH else Data.LEVEL_BOG
			if Relief.height[v] < level:
				_wet_grid.append(p)


## Start from the nearest wet grid vertex, then refine to the actual bank.
func nearest_water(focus_pos: Vector3) -> Vector3:
	var here := Vector2(focus_pos.x, focus_pos.z)
	var edge := here
	if not _is_wet(here.x, here.y):
		var best := INF
		for vertex in _wet_grid:
			var distance := here.distance_squared_to(vertex)
			if distance < best:
				best = distance
				edge = vertex
		# No need for sub-cell precision beyond the sound's audible range.
		if best < water_player.max_distance * water_player.max_distance:
			var dry := here
			for k in 8:
				var mid := (dry + edge) * 0.5
				if _is_wet(mid.x, mid.y):
					edge = mid
				else:
					dry = mid
	return Vector3(edge.x, _water_level(edge.x, edge.y), edge.y)


func _nearest_hearth(focus_pos: Vector3) -> Vector3:
	var best := _hearths[0]
	for fire in _hearths:
		if fire.distance_squared_to(focus_pos) < best.distance_squared_to(focus_pos):
			best = fire
	return best


## A breeze that swells once a loop, and two far-off crickets.
static func _bake_wind() -> AudioStreamWAV:
	var rng := _noise_source(1)
	var samples := _blank()
	var swell := TAU / (LOOP_SECONDS * BAKE_RATE)
	var a := 0.0
	var b := 0.0
	for i in samples.size():
		a += (rng.randf() - 0.5 - a) * 0.17
		b += (a - b) * 0.095
		samples[i] = b * (3.2 + 1.0 * sin(i * swell))
	# When it starts, how long it lasts, its pitch and loudness.
	for trill: Array in [[0.62, 0.42, 4150.0, 0.035], [1.94, 0.3, 4480.0, 0.02]]:
		var first := int(trill[0] * BAKE_RATE)
		var count := int(trill[1] * BAKE_RATE)
		var pitch: float = TAU * trill[2] / BAKE_RATE
		var chirp := TAU * 14.0 / BAKE_RATE
		var loud: float = trill[3]
		for i in count:
			var beat := sin(i * chirp)
			samples[first + i] += sin(i * pitch) * beat * beat * sin(PI * i / count) * loud
	return _to_wav(samples)


## Noise between two low-pass filters, with slow lapping.
static func _bake_water() -> AudioStreamWAV:
	var rng := _noise_source(2)
	var samples := _blank()
	var loop := TAU / (LOOP_SECONDS * BAKE_RATE)
	var a := 0.0
	var b := 0.0
	var low := 0.0
	for i in samples.size():
		a += (rng.randf() - 0.5 - a) * 0.36
		b += (a - b) * 0.36
		low += (b - low) * 0.08
		samples[i] = (b - low) * (1.55 + 0.36 * sin(i * loop * 2.0) + 0.25 * sin(i * loop * 7.0))
	return _to_wav(samples)


## A low hearth breath under scattered pops.
static func _bake_embers() -> AudioStreamWAV:
	const POPS := 26
	var rng := _noise_source(3)
	var samples := _blank()
	var a := 0.0
	var b := 0.0
	for i in samples.size():
		a += (rng.randf() - 0.5 - a) * 0.095
		b += (a - b) * 0.095
		samples[i] = b * 1.7
	for pop in POPS:
		# Clear of the crossfade at both ends of the loop.
		var first := int(rng.randf_range(CROSSFADE_SECONDS, LOOP_SECONDS - 0.05) * BAKE_RATE)
		var count := rng.randi_range(30, 150)
		var loud := 0.06 + 0.4 * pow(rng.randf(), 3.0)
		var last := 0.0
		for i in count:
			var fall := 1.0 - float(i) / count
			last += (rng.randf_range(-1.0, 1.0) - last) * 0.55
			samples[first + i] += last * fall * fall * fall * loud
	return _to_wav(samples)


static func _noise_source(offset: int) -> RandomNumberGenerator:
	var rng := RandomNumberGenerator.new()
	rng.seed = SEED + offset
	return rng


## Room for one loop and the tail that is folded back into its start.
static func _blank() -> PackedFloat32Array:
	var samples := PackedFloat32Array()
	samples.resize(int((LOOP_SECONDS + CROSSFADE_SECONDS) * BAKE_RATE))
	return samples


static func _to_wav(samples: PackedFloat32Array) -> AudioStreamWAV:
	var count := int(LOOP_SECONDS * BAKE_RATE)
	var tail := samples.size() - count
	for i in tail:
		var t := float(i) / tail
		samples[i] = samples[i] * sqrt(t) + samples[count + i] * sqrt(1.0 - t)
	# Each word holds a sample and the midpoint to the next one. Interpolate
	# across the seam as well so the final half-step has the same slope.
	var pairs := PackedInt32Array()
	pairs.resize(count)
	var next := int(clampf(samples[0], -1.0, 1.0) * 32767.0)
	for i in range(count - 1, -1, -1):
		var current := int(clampf(samples[i], -1.0, 1.0) * 32767.0)
		pairs[i] = (current & 0xffff) | (((current + next) >> 1) << 16)
		next = current
	var wav := AudioStreamWAV.new()
	wav.format = AudioStreamWAV.FORMAT_16_BITS
	wav.mix_rate = MIX_RATE
	wav.loop_mode = AudioStreamWAV.LOOP_FORWARD
	wav.loop_begin = 0
	wav.loop_end = count * 2
	wav.data = pairs.to_byte_array()
	return wav
