extends Node3D
## A bare test stage: cobbles, one ramp, one swaying lantern, moonlight.
## The walk lane runs along +X, with the lantern on its left (-Z).

const Design := preload("res://rig_bench/scripts/wizard_design.gd")

const HALF := 8.0
const RAMP_START := 1.2
const RAMP_ANGLE := deg_to_rad(15.0)
const RAMP_TOP := 1.1
const RAMP_HALF_WIDTH := 2.5
const LANTERN_POST := Vector3(-2.5, 0.0, -1.75)
const LANTERN_HOOK := Vector3(-2.5, 2.35, -1.05)
const LANTERN_DROP := 0.42

var ramp: MeshInstance3D
var lantern_pivot: Node3D
var lantern_light: OmniLight3D
var moon: DirectionalLight3D
var environment: WorldEnvironment

var _time := 0.0


func _init() -> void:
	name = "Stage"
	var stone := _cobbles()
	var floor_mesh := PlaneMesh.new()
	floor_mesh.size = Vector2(HALF * 2.0, HALF * 2.0)
	_solid("Floor", floor_mesh, stone, Vector3.ZERO)
	ramp = _solid("Ramp", _ramp_mesh(), stone, Vector3.ZERO)
	_build_lantern()
	_build_sky()


static func ramp_end() -> float:
	return RAMP_START + RAMP_TOP / tan(RAMP_ANGLE)


static func get_ground_height(x: float, z: float) -> float:
	if absf(z) > RAMP_HALF_WIDTH:
		return 0.0
	return clampf((x - RAMP_START) * tan(RAMP_ANGLE), 0.0, RAMP_TOP)


## The lantern swings in a slow draught, with a flicker in its flame.
func step(dt: float) -> void:
	_time += dt
	lantern_pivot.rotation = Vector3(0.13 * sin(_time * 1.7), 0.0, 0.17 * sin(_time * 1.25 + 0.6))
	lantern_light.light_energy = 5.0 + 0.35 * sin(_time * 11.0) * sin(_time * 7.3)


func lantern_position() -> Vector3:
	return lantern_pivot.transform * lantern_light.position


func _solid(title: String, mesh: Mesh, material: Material, at: Vector3, parent: Node3D = self) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.name = title
	n.mesh = mesh
	n.material_override = material
	n.position = at
	parent.add_child(n)
	return n


## Ramp and landing as one flat-shaded wedge. Its top matches get_ground_height.
static func _ramp_mesh() -> ArrayMesh:
	var a := RAMP_START
	var b := ramp_end()
	var c := HALF
	var w := RAMP_HALF_WIDTH
	var h := RAMP_TOP
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Each face is a convex loop, clockwise from outside.
	for loop: Array in [
		[Vector3(a, 0, w), Vector3(a, 0, -w), Vector3(b, h, -w), Vector3(b, h, w)],
		[Vector3(b, h, w), Vector3(b, h, -w), Vector3(c, h, -w), Vector3(c, h, w)],
		[Vector3(a, 0, w), Vector3(b, h, w), Vector3(c, h, w), Vector3(c, 0, w)],
		[Vector3(c, 0, -w), Vector3(c, h, -w), Vector3(b, h, -w), Vector3(a, 0, -w)],
		[Vector3(c, 0, w), Vector3(c, h, w), Vector3(c, h, -w), Vector3(c, 0, -w)],
	]:
		var n: Vector3 = (loop[2] - loop[0]).cross(loop[1] - loop[0]).normalized()
		for i in range(1, loop.size() - 1):
			for p: Vector3 in [loop[0], loop[i], loop[i + 1]]:
				tool.set_normal(n)
				tool.add_vertex(p)
	return tool.commit()


## Indigo cobbles from cell noise: bright stone tops, dark mortar, and a normal
## map from the same picture. World triplanar, so floor and ramp share it.
static func _cobbles() -> StandardMaterial3D:
	var noise := FastNoiseLite.new()
	noise.seed = 144
	noise.noise_type = FastNoiseLite.TYPE_CELLULAR
	noise.frequency = 0.034
	noise.cellular_return_type = FastNoiseLite.RETURN_DISTANCE2_SUB
	noise.cellular_jitter = 0.8
	noise.fractal_type = FastNoiseLite.FRACTAL_NONE
	var height := noise.get_seamless_image(256, 256)
	height.convert(Image.FORMAT_RGB8)
	var paint := Image.create(256, 256, false, Image.FORMAT_RGB8)
	for y in 256:
		for x in 256:
			var k := smoothstep(0.03, 0.42, height.get_pixel(x, y).r)
			height.set_pixel(x, y, Color(k, k, k))
			paint.set_pixel(x, y, Color("0b0a1c").lerp(Color("34345e"), k))
	height.bump_map_to_normal_map(3.0)
	height.generate_mipmaps(true)
	paint.generate_mipmaps()

	var m := StandardMaterial3D.new()
	m.albedo_texture = ImageTexture.create_from_image(paint)
	m.normal_enabled = true
	m.normal_texture = ImageTexture.create_from_image(height)
	m.roughness = 0.72
	m.metallic_specular = 0.35
	m.uv1_triplanar = true
	m.uv1_world_triplanar = true
	m.uv1_scale = Vector3.ONE * 0.5
	return m


func _build_lantern() -> void:
	var iron := StandardMaterial3D.new()
	iron.albedo_color = Color("15131f")
	iron.metallic = 0.6
	iron.roughness = 0.55

	var post := CylinderMesh.new()
	post.top_radius = 0.035
	post.bottom_radius = 0.055
	post.height = 2.5
	post.radial_segments = 8
	_solid("Post", post, iron, LANTERN_POST + Vector3.UP * 1.25)
	var arm := BoxMesh.new()
	arm.size = Vector3(0.045, 0.045, LANTERN_HOOK.z - LANTERN_POST.z + 0.08)
	_solid("Arm", arm, iron, Vector3(LANTERN_HOOK.x, LANTERN_HOOK.y + 0.02, (LANTERN_HOOK.z + LANTERN_POST.z) * 0.5))

	lantern_pivot = Node3D.new()
	lantern_pivot.name = "LanternPivot"
	lantern_pivot.position = LANTERN_HOOK
	add_child(lantern_pivot)
	var chain := BoxMesh.new()
	chain.size = Vector3(0.012, 0.26, 0.012)
	_solid("Chain", chain, iron, Vector3.DOWN * 0.13, lantern_pivot)
	var roof := CylinderMesh.new()
	roof.top_radius = 0.02
	roof.bottom_radius = 0.13
	roof.height = 0.09
	roof.radial_segments = 6
	_solid("Roof", roof, iron, Vector3.DOWN * 0.28, lantern_pivot)
	var base := CylinderMesh.new()
	base.top_radius = 0.10
	base.bottom_radius = 0.08
	base.height = 0.03
	base.radial_segments = 6
	_solid("Base", base, iron, Vector3.DOWN * 0.54, lantern_pivot)
	for i in 6:
		var bar := BoxMesh.new()
		bar.size = Vector3(0.012, 0.22, 0.012)
		var a := i * TAU / 6.0
		_solid("Bar%d" % i, bar, iron, Vector3(sin(a) * 0.095, -0.43, cos(a) * 0.095), lantern_pivot)

	var flame := StandardMaterial3D.new()
	flame.albedo_color = Design.LANTERN
	flame.emission_enabled = true
	flame.emission = Design.LANTERN_CORE
	flame.emission_energy_multiplier = 3.0
	var ball := SphereMesh.new()
	ball.radius = 0.055
	ball.height = 0.15
	ball.radial_segments = 10
	ball.rings = 6
	_solid("Flame", ball, flame, Vector3.DOWN * LANTERN_DROP, lantern_pivot) \
		.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF

	lantern_light = OmniLight3D.new()
	lantern_light.name = "LanternLight"
	lantern_light.position = Vector3.DOWN * LANTERN_DROP
	lantern_light.light_color = Design.LANTERN
	lantern_light.light_energy = 5.0
	lantern_light.omni_range = 7.0
	lantern_light.omni_attenuation = 1.1
	lantern_light.light_size = 0.04
	lantern_light.shadow_enabled = true
	lantern_light.shadow_bias = 0.04
	lantern_pivot.add_child(lantern_light)


func _build_sky() -> void:
	moon = DirectionalLight3D.new()
	moon.name = "Moonlight"
	moon.rotation = Vector3(deg_to_rad(-42.0), deg_to_rad(38.0), 0.0)
	moon.light_color = Design.MOONLIGHT.lerp(Color("9db4ff"), 0.45)
	moon.light_energy = 0.9
	moon.shadow_enabled = true
	moon.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	moon.directional_shadow_max_distance = 30.0
	add_child(moon)

	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color("0a0a20")
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Design.AMBIENT.lerp(Design.AMBIENT_VIOLET, 0.5)
	e.ambient_light_energy = 1.4
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_exposure = 1.15
	e.glow_enabled = true
	e.glow_intensity = 0.45
	e.glow_bloom = 0.04
	e.glow_hdr_threshold = 1.0
	e.fog_enabled = true
	e.fog_light_color = Design.AMBIENT
	e.fog_density = 0.018
	environment = WorldEnvironment.new()
	environment.name = "Twilight"
	environment.environment = e
	add_child(environment)
