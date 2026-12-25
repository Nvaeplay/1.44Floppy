extends Node3D
## Places where the cozy world wears thin and its code shows through: a halo round the
## waystone, a seam in the bark and one along the bridge's arch, old inscriptions in the
## cloister, a shimmer over the chests, and sparks where a spell lands.
##
## Add it to the world's viewport at the origin and call setup() once, then step() every
## tick. It makes no lights and casts no shadows. The glyphs are placed once and the shader
## moves them, so a tick only passes the time along.
##
## The transform of a glyph is not a plain one: its X axis holds the size and its Y axis the
## path it drifts along. See ascii_dissolve.gdshader.

const SHADER := preload("res://cozy_lab/shaders/ascii_dissolve.gdshader")

enum AsciiMode { SUBTLE, VIBRANT, OFF }
const MODE_NAMES: Array[String] = ["Subtle", "Vibrant", "Off"]
const INTENSITY: Array[float] = [1.0, 1.8, 0.0]

const CYAN := Color("24c8ff")
const ORCHID := Color("ee8bff")
const GOLD := Color("ffc828")
const PHOSPHOR := Color("68ffae")
const VIOLET := Color("a06bff")

## In atlas order. Each even one and the next are twins, and slip into one another.
const GLYPHS := "@#%&*+=~:;01{}/\\"
## Eight rows from the top, each a byte with its lowest bit on the left. Upright strokes are
## two dots wide, as on an old terminal, but for the signs that would clot.
## Not packed arrays: Godot 4.7 leaves the rows of a constant unpacked and then misreads them.
const FONT: Array[Array] = [
	[0x3E, 0x41, 0x5D, 0x55, 0x7D, 0x01, 0x3E, 0x00],
	[0x36, 0x36, 0x7F, 0x36, 0x7F, 0x36, 0x36, 0x00],
	[0x00, 0x63, 0x33, 0x18, 0x0C, 0x66, 0x63, 0x00],
	[0x0C, 0x12, 0x0C, 0x4E, 0x31, 0x21, 0x5E, 0x00],
	[0x00, 0x2A, 0x1C, 0x7F, 0x1C, 0x2A, 0x00, 0x00],
	[0x00, 0x18, 0x18, 0x7E, 0x18, 0x18, 0x00, 0x00],
	[0x00, 0x00, 0x7E, 0x00, 0x00, 0x7E, 0x00, 0x00],
	[0x00, 0x00, 0x46, 0x49, 0x31, 0x00, 0x00, 0x00],
	[0x00, 0x18, 0x18, 0x00, 0x00, 0x18, 0x18, 0x00],
	[0x00, 0x18, 0x18, 0x00, 0x00, 0x18, 0x18, 0x0C],
	[0x3E, 0x63, 0x73, 0x7B, 0x6F, 0x67, 0x3E, 0x00],
	[0x18, 0x1C, 0x18, 0x18, 0x18, 0x18, 0x7E, 0x00],
	[0x38, 0x0C, 0x0C, 0x07, 0x0C, 0x0C, 0x38, 0x00],
	[0x0E, 0x18, 0x18, 0x70, 0x18, 0x18, 0x0E, 0x00],
	[0x60, 0x30, 0x18, 0x0C, 0x06, 0x03, 0x01, 0x00],
	[0x03, 0x06, 0x0C, 0x18, 0x30, 0x60, 0x40, 0x00],
]
const ATLAS_SIZE := 128
const CELL := 32
const DOT := 4
## One texel round every stroke; the shader makes a dim halo of it.
const MARGIN_ALPHA := 0.45

## Where things stand in the cozy world. setup() takes others.
const WAYSTONE := Vector2(-13.6, 14.2)
const WAYSTONE_YAW := deg_to_rad(139.0)
const BARK := Vector2(-14.4, -12.4)
const BRIDGE := Vector2(4.383, 2.711)
const CITADEL := Vector2(8.0, -9.0)
const CHESTS := {"root_hollow": Vector2(-7.6, -6.1), "waystone_cove": Vector2(-7.1, 7.9)}

## The gate's opening is about two metres wide and four and a half high to the crown.
const HALO_HEIGHT := 1.9
## Radius, glyphs, metres before and behind the gate, turn in radians per second, size, colour.
const RINGS: Array[Array] = [
	[0.98, 20, 0.0, 0.16, 0.20, CYAN],
	[1.62, 32, 0.66, -0.11, 0.23, PHOSPHOR],
	[2.55, 44, 0.0, 0.07, 0.25, GOLD],
]

## The trunk's reach toward the clearing, every 0.3 m up from its foot.
const TRUNK: PackedFloat32Array = [1.55, 1.45, 0.95, 0.78, 0.60, 0.40, 0.48, 0.42, 0.42, 0.52]
const BARK_FACING := deg_to_rad(42.0)
## The bridge's arch: half its span, its rise, and how far its springing lies under the deck.
const ARCH := Vector2(2.45, 2.05)
const ARCH_FOOT := 2.62
const ARCH_FACE := 1.42
## Out of the face that looks south-east, and along the bridge.
const ARCH_OUT := Vector3(0.883, 0.0, 0.469)
const ARCH_ALONG := Vector3(0.469, 0.0, -0.883)

const BURST_POOL := 96
const BURST_MOST := 24
## Floats per glyph in a MultiMesh: transform, colour, custom.
const STRIDE := 20
const SEED := 1442

var reveal := 0.0
var mode: int = AsciiMode.SUBTLE
var atlas: ImageTexture
var materials: Array[ShaderMaterial] = []

var _ground_fn := Callable()
var _rng := RandomNumberGenerator.new()
var _mesh: QuadMesh
var _clock := 0.0
var _active: Array[String] = []
var _all_awake := true                  ## until someone says which pockets are
var _features: Array[Feature] = []
var _rings: Array[Node3D] = []
var _still: ShaderMaterial              ## keeps its glyphs
var _loose: ShaderMaterial              ## finds new ones
var _glint: ShaderMaterial              ## the chests', which the reveal turns wholly green

var _burst: MultiMeshInstance3D
var _burst_buffer := PackedFloat32Array()
var _burst_next := 0
var _burst_left := 0.0


class Feature:
	var title: String
	var home: String                    ## region id
	var root: Node3D
	var glyphs := 0


## Glyphs on their way into one MultiMesh.
class Batch:
	var buffer := PackedFloat32Array()
	var box := AABB()
	var count := 0

	func add(at: Vector3, path: Vector3, size: float, color: Color, glyph: int, phase := 0.0, pace := 0.0) -> void:
		var slot := buffer.size()
		buffer.resize(slot + STRIDE)
		write(buffer, slot, at, path, size, color, glyph, phase, pace)
		var reach := AABB(at, Vector3.ZERO).expand(at + path)
		box = reach if count == 0 else box.merge(reach)
		count += 1

	static func write(buffer: PackedFloat32Array, slot: int, at: Vector3, path: Vector3, size: float, color: Color,
			glyph: int, phase: float, pace: float) -> void:
		var paint := color.srgb_to_linear()
		var floats: Array[float] = [
			size, path.x, 0.0, at.x,
			0.0, path.y, 0.0, at.y,
			0.0, path.z, size, at.z,
			paint.r, paint.g, paint.b, 1.0,
			glyph, phase, pace, 0.0,
		]
		for k in STRIDE:
			buffer[slot + k] = floats[k]


func _init() -> void:
	name = "CozyAsciiFx"


## `ground_fn(x, z) -> float` is the ground, decks included. `anchors` moves things: "waystone",
## "bark", "bridge" and "citadel" each take a Vector2 (x, z) or a Vector3, "waystone_yaw" takes
## radians, and "chests" a Dictionary of region id to place, such as CozyRegions.chests.
func setup(ground_fn: Callable, anchors := {}) -> void:
	_ground_fn = ground_fn
	_clear()
	_rng.seed = SEED
	if atlas == null:
		atlas = ImageTexture.create_from_image(bake_atlas())
	_mesh = QuadMesh.new()
	_mesh.size = Vector2.ONE
	_still = _paint({})
	_loose = _paint({"wander": 1.0})
	_glint = _paint({"reveal_tint": 1.0})

	_frame_waystone(_spot(anchors.get("waystone", WAYSTONE)), anchors.get("waystone_yaw", WAYSTONE_YAW))
	_part_bark(_spot(anchors.get("bark", BARK)))
	_part_bridge(_spot(anchors.get("bridge", BRIDGE)))
	_raise_runes(_spot(anchors.get("citadel", CITADEL)))
	var chests: Dictionary = anchors.get("chests", CHESTS)
	for id: String in chests:
		_shimmer(id, _spot(chests[id]))
	_make_burst()

	set_mode(mode)
	set_reveal(reveal)


## The camera's place is not needed: the shader turns every glyph square to whichever camera
## draws it.
func step(dt: float, _camera_pos: Vector3) -> void:
	if _burst == null:
		return
	_clock += dt
	if mode == AsciiMode.OFF:
		return
	for m in materials:
		m.set_shader_parameter("clock", _clock)
	for k in _rings.size():
		_rings[k].rotation.z = fposmod(_clock * RINGS[k][3], TAU)
	if _burst_left > 0.0:
		_burst_left -= dt
		_burst.visible = _burst_left > 0.0


## Only the features in these pockets show. All of them do until this is first called.
func set_active_regions(active_ids: Array[String]) -> void:
	if not _all_awake and active_ids == _active:
		return
	_all_awake = false
	_active = active_ids.duplicate()
	_show_awake()


## 0 is magic, 1 the circuit underneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in materials:
		m.set_shader_parameter("reveal", reveal)


func set_mode(mode_idx: int) -> void:
	mode = clampi(mode_idx, 0, MODE_NAMES.size() - 1)
	for m in materials:
		m.set_shader_parameter("intensity", INTENSITY[mode])
	if mode == AsciiMode.OFF:
		_burst_left = 0.0
		if _burst != null:
			_burst.visible = false
	_show_awake()


## Subtle, Vibrant, Off and round again. Returns the new one's name.
func cycle_mode() -> String:
	set_mode((mode + 1) % MODE_NAMES.size())
	return get_mode_name()


func get_mode_name() -> String:
	return MODE_NAMES[mode]


## Sprays glyphs from a spot. The oldest make way when the pool runs out.
func spawn_spell_burst(world_pos: Vector3, count := 10) -> void:
	if _burst == null or mode == AsciiMode.OFF or count <= 0:
		return
	const COLORS: Array[Color] = [CYAN, ORCHID, GOLD]
	count = mini(count, BURST_MOST)
	var turn := _rng.randf_range(0.0, TAU)
	for k in count:
		# Evenly round a ball, each a bit out of line, and more up than down.
		var y := 1.0 - 2.0 * (k + 0.5) / count
		var way := Vector3(0.0, y, 0.0) + Vector3.RIGHT.rotated(Vector3.UP, turn + k * 2.39996) * sqrt(1.0 - y * y)
		way += Vector3(_rng.randf_range(-0.2, 0.2), _rng.randf_range(0.1, 0.5), _rng.randf_range(-0.2, 0.2))
		var lasts := _rng.randf_range(0.55, 0.85)
		Batch.write(_burst_buffer, _burst_next * STRIDE, world_pos + way * 0.08, way * _rng.randf_range(0.6, 1.3),
			_rng.randf_range(0.17, 0.26), COLORS[k % COLORS.size()], _rng.randi() % GLYPHS.length(), -_clock / lasts, 1.0 / lasts)
		_burst_next = (_burst_next + 1) % BURST_POOL
		_burst_left = maxf(_burst_left, lasts)
	_burst.multimesh.buffer = _burst_buffer
	_burst.visible = true


func get_stats() -> Dictionary:
	var features := {}
	var glyphs := 0
	var showing := 0
	for feature in _features:
		features[feature.title] = feature.glyphs
		glyphs += feature.glyphs
		showing += feature.glyphs * int(feature.root.visible)
	return {
		"mode": get_mode_name(),
		"intensity": INTENSITY[mode],
		"reveal": reveal,
		"features": features,
		"glyphs": glyphs,
		"glyphs_awake": showing,
		"draw_nodes": find_children("*", "GeometryInstance3D", true, false).size(),
		"materials": materials.size(),
		"burst_pool": BURST_POOL if _burst != null else 0,
		"burst_live": _burst_left > 0.0,
		"lights": find_children("*", "Light3D", true, false).size(),
	}


# Glyphs

## The sixteen glyphs, four by four, white with their shape in the alpha.
static func bake_atlas() -> Image:
	var image := Image.create_empty(ATLAS_SIZE, ATLAS_SIZE, false, Image.FORMAT_RGBA8)
	image.fill(Color(1.0, 1.0, 1.0, 0.0))
	for glyph in FONT.size():
		var corner := Vector2i(glyph % 4, glyph / 4) * CELL
		var cell := Rect2i(corner, Vector2i(CELL, CELL))
		# All the margins first, so none lies over a stroke.
		for grow: int in [1, 0]:
			for y in 8:
				for x in 8:
					if int(FONT[glyph][y]) >> x & 1:
						var dot := Rect2i(corner + Vector2i(x, y) * DOT, Vector2i(DOT, DOT)).grow(grow)
						image.fill_rect(dot.intersection(cell), Color(1.0, 1.0, 1.0, MARGIN_ALPHA if grow else 1.0))
	return image


func _paint(knobs: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = SHADER
	m.set_shader_parameter("atlas", atlas)
	m.set_shader_parameter("clock", _clock)
	for knob: String in knobs:
		m.set_shader_parameter(knob, knobs[knob])
	# After the water and the mist, before the ink.
	m.render_priority = 4
	materials.append(m)
	return m


# Features

## Three rings turning against each other round the gate, and script rising about its foot.
func _frame_waystone(at: Vector3, yaw: float) -> void:
	var feature := _feature("WaystoneHalo", "waystone_cove")
	feature.root.transform = Transform3D(Basis(Vector3.UP, yaw), at + Vector3.UP * HALO_HEIGHT)
	for ring: Array in RINGS:
		var batch := Batch.new()
		for k: int in ring[1]:
			var way: Vector2 = Vector2.from_angle(k * TAU / ring[1]) * ring[0]
			# By turns before and behind the gate, so it shows from both sides.
			var deep: float = ring[2] * (1.0 if k % 2 == 0 else -1.0)
			var color: Color = ring[5] if k % 5 != 0 else CYAN
			batch.add(Vector3(way.x, way.y, deep), Vector3.ZERO, ring[4], color, _rng.randi() % GLYPHS.length())
		_rings.append(_draw(feature, batch, _still))
	var script_batch := Batch.new()
	const LETTERS := 24
	for k in LETTERS:
		var way := Vector2.from_angle(k * TAU / LETTERS) * _rng.randf_range(1.3, 1.9)
		var color: Color = [CYAN, PHOSPHOR, GOLD][k % 3]
		script_batch.add(Vector3(way.x, 0.15 - HALO_HEIGHT, way.y), Vector3.UP * _rng.randf_range(1.6, 2.8),
			_rng.randf_range(0.18, 0.24), color, _rng.randi() % GLYPHS.length(), _rng.randf(), _rng.randf_range(0.10, 0.17))
	_draw(feature, script_batch, _still)


## A seam that winds up the great trunk, coming away toward the clearing.
func _part_bark(at: Vector3) -> void:
	var feature := _feature("BarkSeam", "root_hollow")
	var batch := Batch.new()
	const COUNT := 54
	for k in COUNT:
		var high := lerpf(0.5, 2.65, (k + _rng.randf()) / COUNT)
		var ragged := _rng.randf_range(-1.0, 1.0)
		var way := Vector2.from_angle(BARK_FACING + 0.45 * sin(high * 1.9) + ragged * absf(ragged) * 0.5)
		var rung := high / 0.3
		var out := lerpf(TRUNK[int(rung)], TRUNK[int(rung) + 1], fposmod(rung, 1.0)) + 0.06
		var off := Vector3(way.x, 0.0, way.y)
		batch.add(at + off * out + Vector3.UP * high, off * _rng.randf_range(0.2, 0.5) + Vector3.UP * _rng.randf_range(0.05, 0.3),
			_rng.randf_range(0.17, 0.25), _seam_color(k), _rng.randi() % GLYPHS.length(), _rng.randf(), _rng.randf_range(0.12, 0.24))
	_draw(feature, batch, _loose)


## The edge of the bridge's arch, crumbling into characters. Thickest at the foot of the far
## pier, since the near bank hides the other.
func _part_bridge(at: Vector3) -> void:
	var feature := _feature("PierSeam", "sanctuary")
	var batch := Batch.new()
	const COUNT := 48
	for k in COUNT:
		var round_arch := PI * lerpf(0.06, 0.78, pow((k + _rng.randf()) / COUNT, 1.4))
		var wide := _rng.randf()
		var out := 0.08 + 0.42 * wide * wide
		var spot := Vector2(cos(round_arch) * (ARCH.x + out), sin(round_arch) * (ARCH.y + out))
		batch.add(at + ARCH_ALONG * spot.x + Vector3.UP * (spot.y - ARCH_FOOT) + ARCH_OUT * ARCH_FACE,
			ARCH_OUT * _rng.randf_range(0.2, 0.45) + Vector3.UP * _rng.randf_range(0.0, 0.25),
			_rng.randf_range(0.17, 0.25), _seam_color(k), _rng.randi() % GLYPHS.length(), _rng.randf(), _rng.randf_range(0.12, 0.24))
	_draw(feature, batch, _loose)


func _seam_color(k: int) -> Color:
	return [ORCHID, VIOLET, CYAN, ORCHID, VIOLET][k % 5]


## Six thin columns of script climbing from the paving, one letter under the other.
func _raise_runes(at: Vector3) -> void:
	var feature := _feature("CloisterRunes", "citadel")
	var batch := Batch.new()
	const COLUMNS := 6
	const LETTERS := 8
	for c in COLUMNS:
		# Turned so that none climbs out of a brazier.
		var way := Vector2.from_angle(c * TAU / COLUMNS) * 1.9
		var foot := _spot(Vector2(at.x + way.x, at.z + way.y))
		var pace := _rng.randf_range(0.07, 0.10)
		var lead := _rng.randf()
		for k in LETTERS:
			batch.add(foot + Vector3.UP * 0.12, Vector3.UP * 2.7, 0.21, CYAN if (c + k) % 4 == 0 else GOLD,
				_rng.randi() % GLYPHS.length(), lead + float(k) / LETTERS, pace)
	_draw(feature, batch, _loose)


## A few small sparkles off a chest's lid.
func _shimmer(id: String, at: Vector3) -> void:
	const SPARKS := [4, 5, 10, 11]      # * + 0 1
	var feature := _feature("ChestShimmer_" + id, id)
	var batch := Batch.new()
	for k in 12:
		var off := Vector3(_rng.randf_range(-0.42, 0.42), _rng.randf_range(0.78, 0.95), _rng.randf_range(-0.32, 0.32))
		batch.add(at + off, Vector3.UP * _rng.randf_range(0.5, 1.0), _rng.randf_range(0.13, 0.17),
			[GOLD, PHOSPHOR, GOLD, CYAN][k % 4], SPARKS[k % 4], _rng.randf(), _rng.randf_range(0.18, 0.32))
	_draw(feature, batch, _glint)


func _make_burst() -> void:
	_burst_buffer = PackedFloat32Array()
	_burst_buffer.resize(BURST_POOL * STRIDE)
	_burst_next = 0
	_burst_left = 0.0
	# They may go off anywhere on the island.
	_burst = _hang(self, "SpellBurst", _burst_buffer, AABB(Vector3(-28, -12, -28), Vector3(56, 36, 56)), _paint({"one_shot": 1.0}))
	_burst.visible = false


# Nodes

func _feature(title: String, home: String) -> Feature:
	var feature := Feature.new()
	feature.title = title
	feature.home = home
	feature.root = Node3D.new()
	feature.root.name = title
	add_child(feature.root)
	_features.append(feature)
	return feature


func _draw(feature: Feature, batch: Batch, paint: ShaderMaterial) -> MultiMeshInstance3D:
	feature.glyphs += batch.count
	return _hang(feature.root, "Glyphs", batch.buffer, batch.box.grow(0.6), paint)


func _hang(parent: Node3D, title: String, buffer: PackedFloat32Array, box: AABB, paint: ShaderMaterial) -> MultiMeshInstance3D:
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_colors = true
	many.use_custom_data = true
	many.mesh = _mesh
	many.custom_aabb = box
	many.instance_count = buffer.size() / STRIDE
	many.buffer = buffer
	var node := MultiMeshInstance3D.new()
	node.name = title
	node.multimesh = many
	node.material_override = paint
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node, true)
	return node


func _show_awake() -> void:
	for feature in _features:
		feature.root.visible = mode != AsciiMode.OFF and (_all_awake or _active.has(feature.home))


## A place given as (x, z) is put on the ground.
func _spot(place: Variant) -> Vector3:
	if place is Vector3:
		return place
	var y: float = _ground_fn.call(place.x, place.y) if _ground_fn.is_valid() else 0.0
	return Vector3(place.x, y, place.y)


func _clear() -> void:
	for feature in _features:
		feature.root.free()
	if _burst != null:
		_burst.free()
		_burst = null
	_features.clear()
	_rings.clear()
	materials.clear()
