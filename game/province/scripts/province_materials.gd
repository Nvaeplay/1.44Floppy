extends RefCounted
## Textures, shaders and models for the province. Models carry only material names; the
## table here says what each name is painted with. Every instance shares one material per
## name, so a whole castle stays cheap to draw and the reveal touches few materials.
## PNGs and GLBs are read straight off disk, so no .import files are needed.

const TEXTURE_DIR := "res://province/assets/textures/"
const SURFACE_SHADER := "res://province/shaders/province_surface.gdshader"
const TERRAIN_SHADER := "res://province/shaders/province_terrain.gdshader"
const WATER_SHADER := "res://province/shaders/province_water.gdshader"
const CRYSTAL_SHADER := "res://diorama/shaders/crystal_glow.gdshader"
const FACET_TEXTURE := "res://diorama/assets/textures/crystal_facet.png"

const CRYSTAL := "PM_Crystal"

## Parameters for province_surface. "tex" names a PNG; without one the tint is the colour.
const SURFACES := {
	"PM_AmethystStone": {"tex": "p_amethyst_stone", "roughness_val": 0.92},
	"PM_CastleBrick": {"tex": "p_castle_brick", "roughness_val": 0.88},
	"PM_TrimStone": {"tex": "p_trim_stone", "roughness_val": 0.80},
	"PM_SlateRoof": {"tex": "p_slate_roof", "roughness_val": 0.68},
	"PM_DarkWood": {"tex": "p_bark_wood", "roughness_val": 0.92},
	"PM_PlankWood": {"tex": "p_plank_wood", "roughness_val": 0.86},
	"PM_JungleFoliage": {"tex": "p_violet_foliage", "roughness_val": 0.82, "sway_amp": 0.07},
	"PM_BogFoliage": {"tex": "p_bog_foliage", "roughness_val": 0.86, "sway_amp": 0.05},
	"PM_Iron": {"tint": Color("#221638"), "metallic_val": 0.55, "roughness_val": 0.55},
	"PM_Gold": {"tint": Color("#E8A828"), "metallic_val": 0.65, "roughness_val": 0.42, "preserve_amber": 1.0},
	"PM_AmberGlow": {"tint": Color("#FFC828"), "emission_boost": 2.0, "roughness_val": 0.6, "preserve_amber": 1.0},
	"PM_ObsidianTech": {"tex": "p_obsidian_tech", "metallic_val": 0.35, "roughness_val": 0.45,
		"tech_boost": 1.6, "circuit_scale": 1.6},
	"PM_CircuitGlow": {"tint": Color("#68FFAE"), "emission_boost": 0.35, "roughness_val": 0.5, "reveal_surge": 3.2},
}

static var _textures := {}
static var _materials := {}
static var _models := {}


## A painted texture by name, with mipmaps. A missing one comes back magenta.
static func load_tex(tex_name: String) -> Texture2D:
	return _load_png(TEXTURE_DIR + tex_name + ".png")


## The one shared material for a contract name, or null for a name nobody listed.
## Crystals with different phases pulse apart, so each phase gets its own.
static func get_material(title: String, crystal_phase := 0.0) -> ShaderMaterial:
	var key := "%s@%.2f" % [title, crystal_phase] if title == CRYSTAL else title
	if _materials.has(key):
		return _materials[key]
	var m: ShaderMaterial = null
	if title == CRYSTAL:
		m = _make(CRYSTAL_SHADER, {"facet_tex": _load_png(FACET_TEXTURE), "pulse_phase": crystal_phase})
	elif SURFACES.has(title):
		m = _surface(SURFACES[title])
	_materials[key] = m
	return m


static func make_terrain_material() -> ShaderMaterial:
	return _make(TERRAIN_SHADER, {
		"amethyst_tex": load_tex("p_amethyst_stone"),
		"road_tex": load_tex("p_mossy_cobble"),
		"jungle_tex": load_tex("p_jungle_floor"),
		"bog_tex": load_tex("p_bog_mud"),
	})


## `settings` picks the kind of water: murk, is_waterfall, is_splash, flow_speed.
static func make_water_material(settings := {}) -> ShaderMaterial:
	return _make(WATER_SHADER, settings)


## A copy of a model dressed in the province's materials, or null if it cannot be read.
## Meshes are shared between copies. Materials not yet in `reveal_out` are added to it.
static func load_glb_with_materials(res_path: String, reveal_out: Array[ShaderMaterial], crystal_phase := 0.0) -> Node3D:
	if not _models.has(res_path):
		_models[res_path] = _read_model(res_path)
	var packed: PackedScene = _models[res_path]
	if packed == null:
		return null
	var root := packed.instantiate() as Node3D
	for node: MeshInstance3D in _meshes_in(root):
		for i in node.mesh.get_surface_count():
			var m := node.mesh.surface_get_material(i) as ShaderMaterial
			if m == null:
				continue
			if m == get_material(CRYSTAL) and crystal_phase != 0.0:
				m = get_material(CRYSTAL, crystal_phase)
				node.set_surface_override_material(i, m)
			if not reveal_out.has(m):
				reveal_out.append(m)
	return root


## Reads a model once, paints its meshes and packs it for quick copies.
static func _read_model(res_path: String) -> PackedScene:
	var root: Node3D = null
	var disk := ProjectSettings.globalize_path(res_path)
	if FileAccess.file_exists(disk):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		if document.append_from_file(disk, state) == OK:
			root = document.generate_scene(state) as Node3D
	elif ResourceLoader.exists(res_path):
		root = (load(res_path) as PackedScene).instantiate() as Node3D
	if root == null:
		push_error("Cannot load model %s" % res_path)
		return null

	for node: MeshInstance3D in _meshes_in(root):
		# An imported mesh belongs to the resource cache; paint a copy.
		if node.mesh.resource_path != "":
			node.mesh = node.mesh.duplicate()
		for i in node.mesh.get_surface_count():
			node.mesh.surface_set_material(i, _paint(node.mesh.surface_get_material(i)))
		# What glows carries a light; a shadow of it would only smear.
		var title := String(node.name)
		if title.contains("Glow") or title.contains("Shards"):
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for node in root.find_children("*", "", true, false):
		node.owner = root
	var packed := PackedScene.new()
	packed.pack(root)
	root.free()
	return packed


static func _paint(source: Material) -> ShaderMaterial:
	# Blender numbers its copies: PM_CastleBrick.001.
	var title := source.resource_name.get_slice(".", 0) if source != null else ""
	var known := get_material(title)
	if known != null:
		return known
	# A name nobody listed keeps the colours it came with.
	var worn := source as BaseMaterial3D
	var spec := {}
	if worn != null:
		spec = {"tint": worn.albedo_color, "roughness_val": worn.roughness, "metallic_val": worn.metallic}
	var m := _surface(spec)
	if worn != null and worn.albedo_texture != null:
		m.set_shader_parameter("albedo_tex", worn.albedo_texture)
	return m


static func _meshes_in(root: Node3D) -> Array[Node]:
	var found := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		found.append(root)
	return found


static func _surface(spec: Dictionary) -> ShaderMaterial:
	var settings := spec.duplicate()
	settings.erase("tex")
	settings["albedo_tex"] = load_tex(spec.tex) if spec.has("tex") else _solid(Color.WHITE)
	return _make(SURFACE_SHADER, settings)


static func _make(shader_path: String, settings: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(shader_path)
	for key: String in settings:
		m.set_shader_parameter(key, settings[key])
	m.set_shader_parameter("reveal", 0.0)
	m.set_shader_parameter("clock", 0.0)
	return m


static func _load_png(path: String) -> Texture2D:
	if _textures.has(path):
		return _textures[path]
	var tex: Texture2D = null
	var disk := ProjectSettings.globalize_path(path)
	if FileAccess.file_exists(disk):
		var img := Image.load_from_file(disk)
		if img != null and not img.is_empty():
			img.generate_mipmaps()
			tex = ImageTexture.create_from_image(img)
	elif ResourceLoader.exists(path):
		tex = load(path) as Texture2D
	if tex == null:
		push_error("Cannot load texture %s" % path)
		tex = _solid(Color.MAGENTA)
	_textures[path] = tex
	return tex


static func _solid(color: Color) -> Texture2D:
	var key := "solid " + color.to_html()
	if not _textures.has(key):
		var img := Image.create(2, 2, false, Image.FORMAT_RGB8)
		img.fill(color)
		_textures[key] = ImageTexture.create_from_image(img)
	return _textures[key]
