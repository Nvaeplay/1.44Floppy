extends RefCounted
## The three art directions the lab compares, applied live to one world: resolution,
## filtering, ink outline and light.
##
## Call apply() when the style, the window or the active camera changes, set_reveal() while
## the reveal runs, and attach_camera() when only the camera changes.

const OUTLINE := preload("res://diorama/shaders/pixel_outline_reveal.gdshader")

enum Style { REFINED_PIXEL, HYBRID, STYLIZED_HD }
const STYLE_NAMES := ["Refined Pixel (640x360 + Ink)", "Hybrid (960x540 + Soft Ink)", "Stylized HD (Native 1080p)"]
const STYLE_KEYS := ["pixel", "hybrid", "stylized"]

## A size of zero stands for the window's own. `ink_depth` and `ink_fold` are the outline
## shader's thresholds: higher ones draw fewer lines.
const LOOKS: Array[Dictionary] = [
	{
		"size": Vector2i(640, 360), "msaa": Viewport.MSAA_DISABLED, "filter": CanvasItem.TEXTURE_FILTER_NEAREST,
		"ink": true, "ink_color": Color("120826"), "ink_depth": 0.015, "ink_fold": 0.32,
		"ambient": Color("231746"), "ambient_energy": 0.62, "fog": Color("140c30"), "fog_density": 0.005,
		"moon_energy": 1.15, "glow": 0.44, "glow_bloom": 0.13, "glow_threshold": 1.0,
	},
	{
		"size": Vector2i(960, 540), "msaa": Viewport.MSAA_2X, "filter": CanvasItem.TEXTURE_FILTER_NEAREST,
		"ink": true, "ink_color": Color("2a1650"), "ink_depth": 0.022, "ink_fold": 0.5,
		"ambient": Color("201540"), "ambient_energy": 0.58, "fog": Color("120a2b"), "fog_density": 0.0055,
		"moon_energy": 1.08, "glow": 0.50, "glow_bloom": 0.15, "glow_threshold": 0.97,
	},
	{
		"size": Vector2i.ZERO, "msaa": Viewport.MSAA_2X, "filter": CanvasItem.TEXTURE_FILTER_LINEAR,
		"ink": false,
		"ambient": Color("1e143b"), "ambient_energy": 0.54, "fog": Color("0f0826"), "fog_density": 0.006,
		"moon_energy": 1.02, "glow": 0.54, "glow_bloom": 0.17, "glow_threshold": 0.94,
	},
]

const AMBIENT_REVEALED := Color("122b22")
const FOG_REVEALED := Color("071d16")
const MOONLIGHT := Color("c8d4ff")
const MOONLIGHT_REVEALED := Color("96f0d0")

var style := Style.REFINED_PIXEL
var reveal := 0.0
var outline_quad: MeshInstance3D
var outline_material: ShaderMaterial

var _env: Environment
var _moon: DirectionalLight3D


func _init() -> void:
	outline_material = ShaderMaterial.new()
	outline_material.shader = OUTLINE
	# Last of the see-through passes, so ink lands on top of sparkles.
	outline_material.render_priority = Material.RENDER_PRIORITY_MAX


## Switches everything to one style. `world_view` should be free to move: it is sized,
## scaled and centred in the window here.
func apply(style_idx: int, window_size: Vector2i, world_viewport: SubViewport, world_view: SubViewportContainer,
		active_camera: Camera3D, env: Environment, moon: DirectionalLight3D, reveal_amount: float) -> void:
	style = clampi(style_idx, 0, LOOKS.size() - 1) as Style
	_env = env
	_moon = moon
	var look := LOOKS[style]
	_fit(look, window_size.max(Vector2i(2, 2)), world_viewport, world_view)

	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_energy = look.ambient_energy
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_density = look.fog_density
	env.glow_enabled = true
	env.glow_intensity = look.glow
	env.glow_bloom = look.glow_bloom
	env.glow_hdr_threshold = look.glow_threshold
	moon.light_energy = look.moon_energy

	if look.ink:
		outline_material.set_shader_parameter("outline_color", look.ink_color)
		outline_material.set_shader_parameter("depth_threshold", look.ink_depth)
		outline_material.set_shader_parameter("normal_threshold", look.ink_fold)
	attach_camera(active_camera)
	set_reveal(reveal_amount)


## Moves the ink onto the camera that draws the view.
func attach_camera(camera: Camera3D) -> void:
	if not is_instance_valid(outline_quad):
		# First use, or the camera that carried it was freed and took it along.
		outline_quad = _make_quad()
	var carrier := outline_quad.get_parent()
	if carrier != camera:
		if carrier != null:
			carrier.remove_child(outline_quad)
		camera.add_child(outline_quad)
	outline_quad.visible = LOOKS[style].ink


## Colours of the light and the ink, from fantasy at 0 to circuit at 1. Call after apply().
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	outline_material.set_shader_parameter("reveal", reveal)
	if _env == null:
		return
	var look := LOOKS[style]
	_env.ambient_light_color = (look.ambient as Color).lerp(AMBIENT_REVEALED, reveal)
	_env.fog_light_color = (look.fog as Color).lerp(FOG_REVEALED, reveal)
	if is_instance_valid(_moon):
		_moon.light_color = MOONLIGHT.lerp(MOONLIGHT_REVEALED, reveal)


## From window pixels to the world viewport's own, kept inside it.
func window_to_world_viewport(window_pos: Vector2, world_view: Control, world_viewport: SubViewport) -> Vector2:
	return ((window_pos - world_view.position) / world_view.scale).clamp(Vector2.ZERO, Vector2(world_viewport.size))


## Native covers the window pixel for pixel. The others are scaled up to fit and centred.
static func _fit(look: Dictionary, window: Vector2i, world_viewport: SubViewport, world_view: SubViewportContainer) -> void:
	var native: bool = look.size == Vector2i.ZERO
	var size: Vector2i = window if native else look.size
	# A stretching container would set the viewport's size itself.
	world_view.stretch = false
	world_viewport.size = size
	world_viewport.msaa_3d = look.msaa
	world_view.texture_filter = look.filter
	# The container grows with its viewport but does not shrink with it.
	world_view.size = size
	var fit := 1.0 if native else minf(float(window.x) / size.x, float(window.y) / size.y)
	world_view.scale = Vector2(fit, fit)
	world_view.position = ((Vector2(window) - Vector2(size) * fit) * 0.5).floor()


func _make_quad() -> MeshInstance3D:
	var mesh := QuadMesh.new()
	mesh.size = Vector2(2.0, 2.0)
	var quad := MeshInstance3D.new()
	quad.name = "OutlineQuad"
	quad.mesh = mesh
	quad.material_override = outline_material
	# The shader puts it over the whole screen, wherever the camera looks.
	quad.extra_cull_margin = 16384.0
	quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	quad.position = Vector3(0.0, 0.0, -1.0)
	return quad
