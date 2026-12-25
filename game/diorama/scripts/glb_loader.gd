extends RefCounted
## Loads the Blender models and dresses them in the diorama's shaders. The models carry
## only names for their materials; the tables here say what each name is painted with.

const Pal := preload("res://diorama/scripts/diorama_palette.gd")

const CRYSTAL_SHADER := "res://diorama/shaders/crystal_glow.gdshader"
const SWAY := 0.06
## Circuit traces per metre of texture. Finer on the wizard, who is small.
const WIZARD_CIRCUIT := 4.0
const SCENERY_CIRCUIT := 2.0

## Texture, tint, emission. "Crystal" and "Eye" are made apart.
const WIZARD := {
	"Cloak": ["wizard_cloak", Color.WHITE, 0.0],
	"Gold": ["", Pal.GOLD_1, 0.12],
	"Lining": ["", Color("#230c4a"), 0.0],
	"Face": ["", Color("#0c061c"), 0.0],
	"Skin": ["", Color("#d89a78"), 0.0],
	"Boots": ["", Color("#2a152e"), 0.0],
	"Wood": ["bark", Color(1.30, 1.18, 1.16), 0.0],
}

## Texture, tint, emission, sway. "Mat_Crystal" is made apart.
const SCENERY := {
	"Mat_CastleBrick": ["castle_brick", Color(1.22, 1.18, 1.18), 0.0],
	"Mat_CastleTrim": ["cliff_stone", Color(1.36, 1.30, 1.32), 0.0],
	"Mat_CastleSlate": ["castle_brick", Color(1.02, 0.74, 1.42), 0.0],
	"Mat_CastleSlateTrim": ["", Pal.STONE_0, 0.0],
	"Mat_CastleIron": ["", Pal.VOID_LIFT, 0.0],
	"Mat_CastleGold": ["", Pal.GOLD_0, 0.25],
	"Mat_CastleWindow": ["castle_window", Color.WHITE, 1.7],
	"Mat_CastleDoorDark": ["", Pal.AMBER_0, 0.55],
	"Mat_CastleDoorLit": ["", Pal.AMBER_1, 0.85],
	"Mat_CastleDoorHot": ["", Pal.AMBER_2, 1.0],
	"Mat_Cobble": ["cobble", Color(1.06, 1.02, 1.04), 0.0],
	"Mat_BridgeBrick": ["castle_brick", Color(1.36, 1.30, 1.28), 0.0],
	"Mat_BridgeTrim": ["cliff_stone", Color(1.36, 1.30, 1.32), 0.0],
	"Mat_Slate": ["castle_brick", Color(1.02, 0.74, 1.42), 0.0],
	"Mat_Iron": ["", Pal.VOID_LIFT, 0.0],
	"Mat_LanternPane": ["lantern_pane", Color.WHITE, 2.1],
	"Mat_Bark": ["bark", Color(1.30, 1.20, 1.24), 0.0],
	"Mat_CanopyLow": ["foliage", Color(0.62, 0.52, 0.86), 0.10, SWAY],
	"Mat_CanopyMid": ["foliage", Color(1.0, 0.92, 1.0), 0.14, SWAY],
	"Mat_CanopyHigh": ["foliage", Color(1.36, 1.26, 1.16), 0.18, SWAY],
	"Mat_CrystalRock": ["cliff_stone", Color(1.05, 1.02, 1.08), 0.0],
}


## A fresh copy of a model. Read straight off disk like the textures, so nothing has to
## be imported first; exported builds have only the imported copy.
static func load_scene(res_path: String) -> Node3D:
	var disk := ProjectSettings.globalize_path(res_path)
	if FileAccess.file_exists(disk):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		if document.append_from_file(disk, state) == OK:
			return document.generate_scene(state) as Node3D
	elif ResourceLoader.exists(res_path):
		return (load(res_path) as PackedScene).instantiate() as Node3D
	push_error("Cannot load model %s" % res_path)
	return null


## Repaints every surface under `root`. New shader materials join `reveal_out`. Returns
## the materials by name, plus the wizard's eyes as "eye_mat".
static func apply_diorama_materials(root: Node3D, reveal_out: Array[ShaderMaterial],
		crystal_phase := 0.0, is_wizard := false) -> Dictionary:
	var made := {}
	for node: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
		# Imported meshes are shared between copies, whose crystals pulse apart.
		if node.mesh.resource_path != "":
			node.mesh = node.mesh.duplicate()
		for i in node.mesh.get_surface_count():
			var source := node.mesh.surface_get_material(i)
			var title := source.resource_name if source != null else ""
			if not made.has(title):
				made[title] = _paint(title, source, crystal_phase, is_wizard)
				if made[title] is ShaderMaterial and not reveal_out.has(made[title]):
					reveal_out.append(made[title])
			node.mesh.surface_set_material(i, made[title])
		# What glows carries a light; a shadow of it would only smear.
		if node.name.contains("Glow") or node.name.contains("CrystalShards"):
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	if is_wizard:
		made["eye_mat"] = made.get("Eye")
	return made


static func crystal_material(phase := 0.0) -> Material:
	var shader := Pal.load_shader(CRYSTAL_SHADER)
	if shader == null:
		return Pal.make_surface_mat("crystal_facet", Color.WHITE, Vector3.ONE, 0.8)
	var m := ShaderMaterial.new()
	m.shader = shader
	m.set_shader_parameter("facet_tex", Pal.load_tex("crystal_facet"))
	m.set_shader_parameter("pulse_phase", phase)
	m.set_shader_parameter("reveal", 0.0)
	m.set_shader_parameter("clock", 0.0)
	return m


static func _paint(title: String, source: Material, crystal_phase: float, is_wizard: bool) -> Material:
	if title == ("Crystal" if is_wizard else "Mat_Crystal"):
		return crystal_material(crystal_phase)
	if is_wizard and title == "Eye":
		var eye := StandardMaterial3D.new()
		eye.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		eye.albedo_color = Pal.AMBER_2
		return eye

	var table := WIZARD if is_wizard else SCENERY
	var worn := source as BaseMaterial3D
	# A name nobody listed keeps the colours it came with.
	var spec: Array = table.get(title, ["", worn.albedo_color if worn != null else Color.WHITE, 0.0])
	var m := Pal.make_surface_mat(spec[0], spec[1], Vector3.ONE, spec[2], spec[3] if spec.size() > 3 else 0.0)
	if m is ShaderMaterial:
		m.set_shader_parameter("circuit_scale", WIZARD_CIRCUIT if is_wizard else SCENERY_CIRCUIT)
		# The cloak's picture travels with the model it was unwrapped for.
		if worn != null and worn.albedo_texture != null and (title == "Cloak" or not table.has(title)):
			m.set_shader_parameter("albedo_tex", worn.albedo_texture)
	return m
