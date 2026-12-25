extends RefCounted
## The locked diorama palette, plus texture and material loaders.
## PNGs are read straight off disk, so no .import files are needed.

const TEXTURE_DIR := "res://diorama/assets/textures/"
const SURFACE_SHADER := "res://diorama/shaders/toon_pixel_surface.gdshader"

# Void and ink outline.
const VOID := Color("#090518")
const INK := Color("#120826")
const VOID_LIFT := Color("#1E103B")
const BACKDROP_LOW := Color("#120A2E")

# Amethyst stone and cobble, darkest to brightest.
const STONE_0 := Color("#2B184F")
const STONE_1 := Color("#3D236B")
const STONE_2 := Color("#543987")
const STONE_3 := Color("#7A5EB0")
const STONE_4 := Color("#A48AD4")

# Purple canopy and flora.
const LEAF_0 := Color("#4E138A")
const LEAF_1 := Color("#6A1BB2")
const LEAF_2 := Color("#9E29E8")
const LEAF_3 := Color("#CC4CFF")
const LEAF_4 := Color("#EE8BFF")

# Twisted plum bark.
const BARK_0 := Color("#2D142C")
const BARK_1 := Color("#4D2442")
const BARK_2 := Color("#7D4456")
const BARK_3 := Color("#B56E6E")

# Cobalt water and foam.
const WATER_0 := Color("#0A1F9E")
const WATER_1 := Color("#1448E8")
const WATER_2 := Color("#2690FF")
const WATER_3 := Color("#7CEEFF")
const FOAM := Color("#E0FCFF")

# Ice-cyan crystals.
const CRYSTAL_0 := Color("#0E6ED6")
const CRYSTAL_1 := Color("#24C8FF")
const CRYSTAL_2 := Color("#8CF0FF")
const CRYSTAL_3 := Color("#FFFFFF")

# Amber lanterns and windows.
const AMBER_0 := Color("#B83B08")
const AMBER_1 := Color("#F27410")
const AMBER_2 := Color("#FFC828")
const AMBER_3 := Color("#FFF5A0")

# Wizard royal violet and gold.
const VIOLET_0 := Color("#3B1285")
const VIOLET_1 := Color("#5E22C4")
const VIOLET_2 := Color("#8B3CF2")
const VIOLET_3 := Color("#C07BFF")
const GOLD_0 := Color("#E09818")
const GOLD_1 := Color("#FFD648")

# Reveal phosphor and circuit.
const PHOSPHOR_0 := Color("#040B08")
const PHOSPHOR_1 := Color("#0A2619")
const PHOSPHOR_2 := Color("#125937")
const PHOSPHOR_3 := Color("#22B86B")
const PHOSPHOR_4 := Color("#68FFAE")
const REVEAL_AMBER_0 := Color("#FFA624")
const REVEAL_AMBER_1 := Color("#FFE166")

# Stands in for a texture that has not been baked. Its hue is the group's middle.
const FALLBACKS := {
	"foliage": LEAF_2,
	"cliff_stone": STONE_2,
	"cobble": STONE_3,
	"bark": BARK_2,
	"castle_brick": STONE_1,
	"wizard_cloak": VIOLET_1,
	"castle_window": AMBER_2,
	"lantern_pane": AMBER_2,
	"crystal_facet": CRYSTAL_1,
}

static var _textures := {}


## An empty name gives plain white, for surfaces coloured by tint alone.
static func load_tex(tex_name: String) -> Texture2D:
	if _textures.has(tex_name):
		return _textures[tex_name]
	var tex: Texture2D = null
	if tex_name != "":
		var path := TEXTURE_DIR + tex_name + ".png"
		var disk := ProjectSettings.globalize_path(path)
		if FileAccess.file_exists(disk):
			var img := Image.load_from_file(disk)
			if img != null and not img.is_empty():
				tex = ImageTexture.create_from_image(img)
		elif ResourceLoader.exists(path):
			tex = load(path) as Texture2D
	if tex == null:
		var solid := Image.create(2, 2, false, Image.FORMAT_RGB8)
		solid.fill(FALLBACKS.get(tex_name, Color.WHITE))
		tex = ImageTexture.create_from_image(solid)
	_textures[tex_name] = tex
	return tex


## A shader by path, or null while it does not exist yet.
static func load_shader(path: String) -> Shader:
	return load(path) as Shader if ResourceLoader.exists(path) else null


## The surface shader reads mesh UVs as they are, so meshes bake their own texture
## density; `uv_scale` only reaches the plain fallback material.
static func make_surface_mat(tex_name: String, tint: Color, uv_scale := Vector3.ONE,
		emission_boost := 0.0, sway_amp := 0.0, preserve_amber := 1.0) -> Material:
	var tex := load_tex(tex_name)
	var shader := load_shader(SURFACE_SHADER)
	if shader != null:
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("albedo_tex", tex)
		m.set_shader_parameter("tint", tint)
		m.set_shader_parameter("reveal", 0.0)
		m.set_shader_parameter("emission_boost", emission_boost)
		m.set_shader_parameter("circuit_scale", 2.0)
		m.set_shader_parameter("preserve_amber", preserve_amber)
		m.set_shader_parameter("sway_amp", sway_amp)
		m.set_shader_parameter("clock", 0.0)
		return m

	var s := StandardMaterial3D.new()
	s.albedo_texture = tex
	s.albedo_color = tint
	s.uv1_scale = uv_scale
	s.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	s.roughness = 1.0
	s.metallic_specular = 0.0
	if emission_boost > 0.0:
		s.emission_enabled = true
		s.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
		s.emission = tint
		s.emission_texture = tex
		s.emission_energy_multiplier = emission_boost
	return s
