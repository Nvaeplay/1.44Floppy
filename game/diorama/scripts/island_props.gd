extends Node3D
## Everything that grows or glows on the island: trees, crystals and the pedestal
## lantern, which are Blender models, then flora tufts and drifting motes.

const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Layout := preload("res://diorama/scripts/island_layout.gd")
const Builder := preload("res://diorama/scripts/island_builder.gd")
const GlbLoader := preload("res://diorama/scripts/glb_loader.gd")

const MODEL_DIR := "res://diorama/assets/models/"
const SMALL_TREE := 1.5              ## the size tree_small.glb is modelled at
const TREE_TURNS: Array[float] = [0.0, 0.35, 2.2, -1.1]
const CRYSTAL_SIZES: Array[float] = [1.0, 1.15, 0.92, 0.90, 1.05]
const LIT_CRYSTALS: Array[int] = [0, 1, 3]
const MOTES := 72
const TUFTS := 170

## Surface materials: texture, tint, emission, casts shadow, sway.
const SURFACES := {
	"tuft_1": ["", Pal.LEAF_1, 0.15, false, 0.02],
	"tuft_2": ["", Pal.LEAF_2, 0.18, false, 0.02],
	"tuft_3": ["", Pal.LEAF_3, 0.20, false, 0.02],
	"tuft_4": ["", Pal.LEAF_4, 0.22, false, 0.02],
}

var reveal_materials: Array[ShaderMaterial] = []
var pedestal_light: OmniLight3D

var _kit := Builder.Kit.new(SURFACES)
var _rng := RandomNumberGenerator.new()
var _clock := 0.0
var _reveal := 0.0
var _crystal_lights: Array[OmniLight3D] = []
var _motes: MultiMesh
var _mote_paint: StandardMaterial3D
var _mote_homes := PackedVector3Array()


func _init() -> void:
	name = "IslandProps"
	_build_trees()
	_build_crystals()
	_build_pedestal()
	_build_flora()
	_build_motes()
	reveal_materials.append_array(_kit.commit(self))
	step(0.0)


func set_reveal(amount: float) -> void:
	_reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", _reveal)
	for l in _crystal_lights:
		l.light_color = Pal.CRYSTAL_1.lerp(Pal.PHOSPHOR_4, _reveal)
	_mote_paint.albedo_color = Color.WHITE.lerp(Pal.PHOSPHOR_4, _reveal)


func step(dt: float) -> void:
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)
	pedestal_light.light_energy = 3.4 * Builder.flicker(_clock, 4.4)
	for i in _crystal_lights.size():
		_crystal_lights[i].light_energy = 1.5 + 0.35 * sin(_clock * 1.7 + i * 1.9)
	_step_motes()


# --- Models ------------------------------------------------------------------

func _model(title: String, file: String, at: Vector3, turn := 0.0, size := 1.0, crystal_phase := 0.0) -> void:
	var node := GlbLoader.load_scene(MODEL_DIR + file)
	node.name = title
	node.position = at
	node.rotation.y = turn
	node.scale = Vector3.ONE * size
	add_child(node)
	GlbLoader.apply_diorama_materials(node, reveal_materials, crystal_phase)


func _build_trees() -> void:
	for i in Layout.TREES.size():
		var spec: Array = Layout.TREES[i]
		var hero := i == 0
		_model("Tree%d" % i, "tree_hero.glb" if hero else "tree_small.glb", Vector3(spec[0], spec[1], spec[2]),
			TREE_TURNS[i], 1.0 if hero else spec[4] / SMALL_TREE)


func _build_crystals() -> void:
	for i in Layout.CRYSTALS.size():
		var at: Vector3 = Layout.CRYSTALS[i]
		_model("Crystals%d" % i, "crystal_cluster.glb" if i % 2 == 0 else "crystal_cluster_alt.glb", at,
			i * 1.35, CRYSTAL_SIZES[i], i * 1.9)
		if i in LIT_CRYSTALS:
			var light := OmniLight3D.new()
			light.name = "CrystalLight%d" % i
			light.position = at + Vector3(0.25, 0.85, 0.25)
			light.light_color = Pal.CRYSTAL_1
			light.omni_range = 3.0
			light.omni_attenuation = 1.3
			add_child(light)
			_crystal_lights.append(light)


func _build_pedestal() -> void:
	_model("PedestalLantern", "pedestal_lantern.glb", Layout.PEDESTAL_POS)
	# Just outside the glass, so the lantern's own base does not shade the cobbles.
	pedestal_light = OmniLight3D.new()
	pedestal_light.name = "PedestalLight"
	pedestal_light.position = Layout.PEDESTAL_POS + Vector3(0.42, 1.30, 0.42)
	pedestal_light.light_color = Pal.AMBER_2.lerp(Pal.AMBER_1, 0.35)
	pedestal_light.omni_range = 5.6
	pedestal_light.omni_attenuation = 1.1
	pedestal_light.shadow_enabled = true
	pedestal_light.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
	pedestal_light.shadow_bias = 0.06
	add_child(pedestal_light)


# --- Flora -------------------------------------------------------------------

## Leafy tufts on dry rock, crowding towards the paving and the cliff edge.
func _build_flora() -> void:
	_rng.seed = 515
	var spots: Array[Vector4] = []
	for c in Layout.rock_cells():
		if c.wet or c.paved or c.edge < 0.2:
			continue
		var site: Vector2 = c.site
		var taken := false
		for pad: Array in Layout.PADS:
			taken = taken or site.distance_to(Vector2(pad[0], pad[1])) < pad[2] * 0.95
		if taken:
			continue
		var beside: bool = Layout.zone_at(Layout.to_uv(site.x, site.y), 0.9) != Layout.Zone.NONE
		var odds := 0.62 if c.edge < 1.4 else 0.55 if beside else 0.26
		if _rng.randf() > odds:
			continue
		# Over the lip on the rim, otherwise anywhere on the cap.
		var away := site.normalized() * 0.30 if c.edge < 1.0 else Vector2.from_angle(_rng.randf() * TAU) * 0.18
		var spot := site + away
		spots.append(Vector4(spot.x, c.top + away.dot(c.tilt), spot.y, 1.25 if c.edge < 1.4 else 0.95))
	for i in mini(spots.size(), TUFTS):
		# Swap-pick, so a cap on the count thins them evenly.
		var j := _rng.randi_range(i, spots.size() - 1)
		var p := spots[j]
		spots[j] = spots[i]
		_tuft(Vector3(p.x, p.y, p.z), p.w * _rng.randf_range(0.75, 1.2))


func _tuft(at: Vector3, s: float) -> void:
	var shade := _rng.randi_range(1, 3)
	for i in _rng.randi_range(2, 4):
		var off := Vector3(_rng.randf_range(-0.16, 0.16), 0.0, _rng.randf_range(-0.16, 0.16)) * s * float(i > 0)
		var out := (Vector3.UP + off * 2.2).normalized()
		_rosette(_kit.on("tuft_%d" % shade), at + off, out, 0.24 * s, 6, 0.55)
		_rosette(_kit.on("tuft_%d" % (shade + 1)), at + off + Vector3.UP * 0.05 * s, out, 0.15 * s, 5, 1.1)


## A flower-like whorl of pointed leaves, seen from both sides.
func _rosette(brush: Builder.Brush, at: Vector3, out: Vector3, size: float, count: int, cup: float) -> void:
	var side := out.cross(Vector3.UP if absf(out.y) < 0.9 else Vector3.RIGHT).normalized()
	var turn := _rng.randf() * TAU
	for i in count:
		var dir := side.rotated(out, turn + i * TAU / count)
		var wide := out.cross(dir) * size * 0.30
		var belly := at + (dir * 0.52 + out * cup * 0.75) * size
		var tip := at + (dir + out * cup) * size
		var n := (out - dir * cup * 0.6).normalized()
		for s: float in [1.0, -1.0]:
			brush.tri(at, belly - wide, belly + wide, n * s, n * s, n * s, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO)
			brush.tri(belly - wide, tip, belly + wide, n * s, n * s, n * s, Vector2.ZERO, Vector2.ZERO, Vector2.ZERO)


# --- Motes -------------------------------------------------------------------

## Pale stardust with a few warm fireflies among it.
func _build_motes() -> void:
	_mote_paint = StandardMaterial3D.new()
	_mote_paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mote_paint.vertex_color_use_as_albedo = true
	_mote_paint.vertex_color_is_srgb = true
	_mote_paint.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	_mote_paint.billboard_keep_scale = true
	var quad := QuadMesh.new()
	quad.size = Vector2.ONE * 0.055
	quad.material = _mote_paint
	_motes = MultiMesh.new()
	_motes.transform_format = MultiMesh.TRANSFORM_3D
	_motes.use_colors = true
	_motes.mesh = quad
	_motes.instance_count = MOTES
	_rng.seed = 33
	for i in MOTES:
		var p := Vector2.from_angle(_rng.randf() * TAU) * sqrt(_rng.randf()) * 10.5
		_mote_homes.append(Vector3(p.x, _rng.randf_range(0.4, 5.0), p.y))
		var tone := Pal.FOAM if i % 3 == 0 else Pal.LEAF_4 if i % 3 == 1 else Pal.CRYSTAL_2
		_motes.set_instance_color(i, Pal.AMBER_3 if i % 5 == 0 else tone)
	var node := MultiMeshInstance3D.new()
	node.name = "Motes"
	node.multimesh = _motes
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.custom_aabb = AABB(Vector3(-13, -1, -13), Vector3(26, 9, 26))
	add_child(node)


func _step_motes() -> void:
	for i in MOTES:
		var phase := i * 2.399
		var rise := fposmod(_mote_homes[i].y + _clock * (0.05 + 0.02 * float(i % 4)), 5.2)
		var at := Vector3(_mote_homes[i].x + 0.45 * sin(_clock * 0.31 + phase), rise + 0.12 * sin(_clock * 0.9 + phase),
			_mote_homes[i].z + 0.45 * cos(_clock * 0.27 + phase * 1.3))
		# Twinkle, and shrink away at both ends of the climb.
		var glint := 0.62 + 0.38 * sin(_clock * (1.3 + 0.2 * float(i % 5)) + phase)
		glint *= smoothstep(0.0, 0.5, rise) * smoothstep(5.2, 4.6, rise)
		_motes.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * maxf(glint, 0.01)), at))
