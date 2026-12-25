extends Node3D
## The land beyond the basin, from its rim out to 360 m: mountains behind the north and
## east, valleys in the south and west, the river on its way to a lake, a town on the
## hillside above it and a citadel far off on its cliff.
##
## It is scenery only. Nothing in it is solid, casts a shadow or carries a light; lit
## windows are small bright discs. Add it at the origin beside CozyRegions, call build()
## once, then step() every tick and set_reveal() while the reveal runs.
##
## +X is east, +Z is south. Azimuths are degrees from east toward south.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")

const SEED := 1442
const FAR_RIM := 360.0
const SPOKES := 150
const RINGS := 34

## Height of the valley floor along the rivers.
const FLOOR := -4.2

const AMBER := Color("ffc828")

# Land colours, sRGB. The shader turns them into light.
const VALLEY := Color("2c3454")
const WOODS := Color("3a2c66")
const SLATE := Color("5c5089")
const PEAK := Color("8d82bb")
const PATH := Color("6b5a78")
const WALLS: Array[Color] = [Color("6d5c7a"), Color("7a6672"), Color("5f5577")]
const ROOFS: Array[Color] = [Color("37335c"), Color("443a68"), Color("4f3a62")]
const MASONRY := Color("51487a")
const SPIRE := Color("2c2850")

## Water: x, height, z and half width at each bend. The eastern river comes out from under
## the citadel's mountain at the foot of the cliff.
const EAST_REACH: Array[Vector4] = [
	Vector4(55.5, -4.0, 21.0, 3.2), Vector4(62.0, -4.1, 27.0, 2.8), Vector4(66.0, -4.2, 38.0, 3.0), Vector4(77.0, -4.35, 54.0, 3.2),
	Vector4(88.0, -4.55, 72.0, 3.8), Vector4(99.0, -4.9, 88.0, 5.0),
]
const SOUTH_REACH: Array[Vector4] = [
	Vector4(-1.2, -3.9, 41.7, 2.0), Vector4(-2.4, -3.92, 46.0, 2.4), Vector4(-4.0, -4.0, 54.0, 2.4),
	Vector4(1.0, -4.1, 66.0, 2.6), Vector4(18.0, -4.2, 74.0, 2.8), Vector4(44.0, -4.35, 79.0, 3.2),
	Vector4(70.0, -4.55, 86.0, 3.8), Vector4(95.0, -4.9, 94.0, 5.0),
]
const OUTLET: Array[Vector4] = [
	Vector4(108.0, -4.9, 91.0, 5.0), Vector4(130.0, -5.1, 77.0, 4.0), Vector4(152.0, -5.4, 72.0, 4.2),
	Vector4(180.0, -5.8, 84.0, 4.8), Vector4(212.0, -6.2, 78.0, 5.5), Vector4(244.0, -6.6, 92.0, 6.5),
	Vector4(276.0, -6.9, 92.0, 7.0),
]
## The brook that feeds the tarn above the twin falls comes down from here, and goes in under
## the moor.
const FEEDER: Array[Vector4] = [
	Vector4(-14.0, 17.4, -112.0, 2.6), Vector4(-12.0, 14.0, -98.0, 2.4), Vector4(-6.0, 10.4, -84.0, 2.0),
]
## Middle and radius of the lake.
const LAKE := Vector3(102.0, -4.9, 95.0)
const LAKE_WIDE := 24.0

## The southern river bends round this wooded hill, which keeps the valley out of sight of
## the cove: middle, flat top and foot, height.
const KNOLL := {"at": Vector2(16.0, 59.0), "top": 5.0, "foot": 13.0, "y": 4.6}

const CITADEL_AT := Vector3(-102.0, 30.0, -102.0)
const CITADEL_PAD := 17.0

## The town is laid out by metres from the origin along TOWN_OUT and metres across it.
const TOWN_OUT := Vector2(0.69, 0.7238)
const TOWN_ROAD: Array[Vector2] = [Vector2(171, 0), Vector2(174, -20), Vector2(183, -31), Vector2(191, -14),
	Vector2(193, 12), Vector2(200, 31), Vector2(211, 27), Vector2(215, 17)]
const TOWN_ABBEY := Vector2(217.0, 2.0)
const TOWN_WIDE := 48.0
const COTTAGES := 80
const PINES := 112
const CROWNS := 68

const LAND_CODE := "
shader_type spatial;
render_mode cull_back;
// Far land, walls and woods, all painted by vertex colour (sRGB).
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;

#define CEL_LIGHT
#define RIM_STRENGTH 0.10
#include \"res://province/shaders/province_common.gdshaderinc\"

const vec3 HAZE = vec3(0.0467, 0.0284, 0.1878); // #3D2F78
// Metres between contour lines on the board underneath.
const float CONTOUR = 4.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 paint = pow(COLOR.rgb, vec3(2.2));
	paint *= 0.72 + 0.56 * blotches(world_pos.xz / 11.0 + world_pos.y * 0.05);
	// Dusk gathers with distance, so each ridge stands off from the one behind.
	float away = smoothstep(50.0, 340.0, length(world_pos.xz));
	vec3 glow = HAZE * away * 0.42;

	if (reveal > 0.0) {
		float shown = smoothstep(0.0, 1.0, reveal * 1.6 - 0.6 * blotch(world_pos.xz / 23.0));
		float rise = world_pos.y / CONTOUR;
		float thin = max(fwidth(rise), 0.001);
		float line = (1.0 - smoothstep(thin * 0.7, thin * 1.6, abs(fract(rise - 0.5) - 0.5)))
				* (1.0 - smoothstep(0.18, 0.45, thin));
		float pulse = 0.55 + 0.45 * sin(rise * 1.3 - clock * 1.1);
		glow = mix(glow, MOSS * away * 0.8 + PHOSPHOR * line * pulse * 0.6, shown);
		paint = mix(paint, board(paint), shown);
	}
	ALBEDO = paint;
	EMISSION = glow;
	ROUGHNESS = 0.96;
	SPECULAR = 0.1;
	to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
}
"

const WATER_CODE := "
shader_type spatial;
render_mode cull_disabled, unshaded, shadows_disabled;
// Cobalt water seen from far off. UV.x metres in from the bank, UV.y metres downstream.
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;

#include \"res://province/shaders/province_common.gdshaderinc\"

const vec3 COBALT = vec3(0.0070, 0.0648, 0.8070); // #1448E8
const vec3 AZURE = vec3(0.0194, 0.2789, 1.0000); // #2690FF
const vec3 CYAN = vec3(0.2016, 0.8550, 1.0000); // #7CEEFF

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float n = blotches(world_pos.xz * 0.22 + vec2(clock * 0.05, -clock * 0.07));
	float ripple = 0.5 + 0.5 * sin(UV.y * 0.55 - clock * 0.9 + n * 7.0);
	float bank = 1.0 - smoothstep(0.15, 0.9, UV.x);
	// Ripples too fine to draw settle into their average.
	float near = 1.0 - smoothstep(0.6, 2.4, fwidth(UV.y));
	float crest = mix(0.18, smoothstep(0.78, 0.97, ripple) * smoothstep(0.35, 0.6, n), near);
	vec3 water = mix(COBALT, AZURE, smoothstep(0.35, 0.75, n + ripple * 0.15));
	water = mix(water, CYAN, max(crest * 0.6, bank * 0.55));
	vec3 data = mix(MOSS, PHOSPHOR, 0.35 + 0.65 * smoothstep(0.4, 0.7, n));
	data = mix(data, PHOSPHOR_HOT, max(crest, bank * 0.6));
	ALBEDO = mix(water, data, reveal) * 1.15;
}
"

const SPECK_CODE := "
shader_type spatial;
render_mode cull_disabled, unshaded, fog_disabled, shadows_disabled;
// Lit windows and lanterns: discs that face the eye and never shrink below a pixel or so.
// INSTANCE_CUSTOM: x phase, y how much it gutters.
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;
uniform float least_pixels = 1.4;

varying float level;

void vertex() {
	vec4 at = VIEW_MATRIX * MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0);
	float is_flat = PROJECTION_MATRIX[3][3];
	// Stand clear of the wall it lights.
	at.xyz += mix(-normalize(at.xyz), vec3(0.0, 0.0, 1.0), is_flat) * 1.2;
	float size = length(MODEL_MATRIX[0].xyz);
	float depth = mix(max(-at.z, 0.1), 1.0, is_flat);
	float least = least_pixels * depth / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y) * 2.0;
	at.xy += VERTEX.xy * max(size, least);
	POSITION = PROJECTION_MATRIX * at;
	float phase = INSTANCE_CUSTOM.x * 6.2831853;
	level = 1.0 + INSTANCE_CUSTOM.y * (0.6 * sin(clock * 1.7 + phase) + 0.4 * sin(clock * 3.9 + phase * 2.3));
}

void fragment() {
	if (length(UV - 0.5) > 0.5) {
		discard;
	}
	ALBEDO = pow(COLOR.rgb, vec3(2.2)) * level * mix(1.35, 1.6, reveal);
}
"

var reveal := 0.0
var reveal_materials: Array[ShaderMaterial] = []

var _built := false
var _clock := 0.0
var _rng := RandomNumberGenerator.new()
var _broad := FastNoiseLite.new()
var _ridges := FastNoiseLite.new()
var _land_paint: ShaderMaterial
var _water_paint: ShaderMaterial
var _speck_paint: ShaderMaterial

# The land's grid, spoke by spoke.
var _points := PackedVector3Array()
var _shores := PackedFloat32Array()     ## where each spoke leaves the island
var _crests := PackedFloat32Array()     ## height of the rim it leaves

var _specks: Array[Array] = []          ## place, size, how much it gutters
var _town_lights := 0
var _trees: Array[Vector4] = []         ## place and height, for the sightlines
var _houses: Array[Vector2] = []
var _landmarks: Array[String] = []
var _triangles := 0


## Flat-shaded pieces painted by vertex.
class Shape:
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()

	## A convex polygon facing `out`.
	func face(p: Array[Vector3], out: Vector3, color: Color) -> void:
		var n := (p[1] - p[0]).cross(p[2] - p[0]).normalized()
		if n.dot(out) < 0.0:
			n = -n
		for i in range(1, p.size() - 1):
			# Godot's front faces wind clockwise.
			var flip := (p[i + 1] - p[0]).cross(p[i] - p[0]).dot(n) < 0.0
			for q: Vector3 in [p[0], p[i + 1] if flip else p[i], p[i] if flip else p[i + 1]]:
				points.append(q)
				normals.append(n)
				colors.append(color)

	## Upright walls from the middle of the foot, with a flat lid when asked.
	func box(at: Transform3D, size: Vector3, color: Color, lid := true) -> void:
		var h := size * 0.5
		var ring: Array[Vector3] = [Vector3(-h.x, 0, -h.z), Vector3(h.x, 0, -h.z), Vector3(h.x, 0, h.z), Vector3(-h.x, 0, h.z)]
		var up := Vector3.UP * size.y
		for i in 4:
			var a := ring[i]
			var b := ring[(i + 1) % 4]
			face([at * a, at * b, at * (b + up), at * (a + up)], at.basis * (a + b), color)
		if lid:
			face([at * (ring[0] + up), at * (ring[1] + up), at * (ring[2] + up), at * (ring[3] + up)], Vector3.UP, color)

	## A pitched roof along Z on walls `size` wide and long, `size.y` high.
	func roof(at: Transform3D, size: Vector3, roof_color: Color, gable: Color) -> void:
		const EAVE := 0.35
		var h := Vector3(size.x * 0.5 + EAVE, size.y, size.z * 0.5 + EAVE)
		var drop := Vector3.DOWN * EAVE * size.y / (size.x * 0.5)
		for side: float in [-1.0, 1.0]:
			face([at * (Vector3(side * h.x, 0, -h.z) + drop), at * (Vector3(side * h.x, 0, h.z) + drop),
				at * Vector3(0, h.y, h.z), at * Vector3(0, h.y, -h.z)], at.basis * Vector3(side, 1, 0), roof_color)
			face([at * Vector3(-size.x * 0.5, 0, side * size.z * 0.5), at * Vector3(size.x * 0.5, 0, side * size.z * 0.5),
				at * Vector3(0, h.y, side * size.z * 0.5)], at.basis * Vector3(0, 0, side), gable)

	## A tapering round of `sides`; a `top` of 0 makes it a spire.
	func cone(at: Vector3, sides: int, foot: float, top: float, tall: float, color: Color, turn := 0.0) -> void:
		for i in sides:
			var a := Vector3(cos(turn + i * TAU / sides), 0, sin(turn + i * TAU / sides))
			var b := Vector3(cos(turn + (i + 1) * TAU / sides), 0, sin(turn + (i + 1) * TAU / sides))
			var up := Vector3.UP * tall
			if top <= 0.0:
				face([at + a * foot, at + b * foot, at + up], a + b, color)
			else:
				face([at + a * foot, at + b * foot, at + b * top + up, at + a * top + up], a + b, color)

	func mesh() -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = points
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_COLOR] = colors
		var made := ArrayMesh.new()
		made.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		return made


func _init() -> void:
	name = "CozyHorizon"


## Makes all of it. Does nothing the second time.
func build() -> void:
	if _built:
		return
	_built = true
	_rng.seed = SEED
	_broad.seed = SEED + 5
	_broad.frequency = 0.017
	_ridges.seed = SEED + 6
	_ridges.frequency = 0.0105
	_ridges.fractal_type = FastNoiseLite.FRACTAL_RIDGED
	_ridges.fractal_octaves = 3
	_land_paint = _paint(LAND_CODE)
	_water_paint = _paint(WATER_CODE)
	_speck_paint = _paint(SPECK_CODE)

	_raise_land()
	_run_water()
	_build_citadel()
	_build_town()
	_plant_forest()
	_light_specks()
	set_reveal(reveal)
	step(0.0)


## Moves the river along and lets the lanterns gutter.
func step(dt: float) -> void:
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)


## 0 is magic, 1 the circuit underneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", reveal)


func get_stats() -> Dictionary:
	return {
		"triangles": _triangles,
		"landmarks": _landmarks.duplicate(),
		"town_lights": _town_lights,
		"forest_silhouettes": _trees.size(),
		"cottages": _houses.size(),
		"specks": _specks.size(),
		"draw_nodes": find_children("*", "GeometryInstance3D", true, false).size(),
		"materials": reveal_materials.size(),
		"lights": find_children("*", "Light3D", true, false).size(),
		"reveal": reveal,
	}


# Land

func _raise_land() -> void:
	_points.resize(SPOKES * RINGS)
	_shores.resize(SPOKES)
	_crests.resize(SPOKES)
	for i in SPOKES:
		var way := Vector2.from_angle(i * TAU / SPOKES)
		var inside := way * _rim(way, 1.0)
		var shore := _rim(way, -0.7)
		_shores[i] = shore
		# Just under the rim's back, or down at the foot of the cliff where the valley is.
		var low := _lowland(rad_to_deg(way.angle()))
		_crests[i] = _carve(way * shore, lerpf(Layout.terrain_height(inside.x, inside.y) - 0.35, FLOOR, low))
		_points[i * RINGS] = Vector3(inside.x, _crests[i] - 0.25 * low, inside.y)
		for k in range(1, RINGS):
			var at := way * shore * pow(FAR_RIM / shore, (k - 1.0) / (RINGS - 2.0))
			_points[i * RINGS + k] = Vector3(at.x, _crests[i] if k == 1 else _shape(at, i), at.y)

	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var order := PackedInt32Array()
	for i in SPOKES:
		var before := posmod(i - 1, SPOKES) * RINGS
		var after := (i + 1) % SPOKES * RINGS
		for k in RINGS:
			var out := _points[i * RINGS + mini(k + 1, RINGS - 1)] - _points[i * RINGS + maxi(k - 1, 0)]
			var n := (_points[before + k] - _points[after + k]).cross(out).normalized()
			n = n if n.y >= 0.0 else -n
			normals.append(n)
			colors.append(_tint(_points[i * RINGS + k], n.y))
			if k < RINGS - 1:
				var a := i * RINGS + k
				order.append_array(PackedInt32Array([a, a + 1, after + k + 1, a, after + k + 1, after + k]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = _points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_show("Land", mesh, _land_paint)
	_landmarks.append("mountains")


## Metres from the origin to where the island's edge distance falls to `edge`.
func _rim(way: Vector2, edge: float) -> float:
	var near := 30.0
	var far := 125.0
	for turn in 21:
		var middle := (near + far) * 0.5
		if Layout.edge_distance(way.x * middle, way.y * middle) > edge:
			near = middle
		else:
			far = middle
	return near


## How much further out than the old pockets' the rim runs along a spoke. The near slopes
## start that much later, so they never stand over the citadel's mountain and its trails.
func _push(spoke: int) -> float:
	return maxf(_shores[spoke] - 56.0, 0.0)


## 1 where the valley comes right up to the basin, in the south-east; 0 where hills do.
func _lowland(azimuth: float) -> float:
	return smoothstep(-9.0, 1.0, azimuth) * (1.0 - smoothstep(100.0, 113.0, azimuth))


func _shape(at: Vector2, spoke: int) -> float:
	var r := at.length()
	var a := rad_to_deg(at.angle())
	var low := _lowland(a)
	var soft := _broad.get_noise_2d(at.x, at.y)
	# Metres out, as if the rim stood where the old pockets end.
	var near := r - _push(spoke)

	# A ridge past the north-western rim keeps the hollow and the cove to themselves. It stands
	# back a little, so the diorama's camera sees over it, and dips where the citadel's terrace
	# looks out to the far keep. Elsewhere the land falls away sooner.
	var range_share := smoothstep(-176.0, -152.0, a) * (1.0 - smoothstep(4.0, 18.0, a))
	var gap := 1.0 - smoothstep(14.0, 26.0, absf(a + 136.0))
	var screen := 1.0 - smoothstep(24.0, 38.0, absf(rad_to_deg(angle_difference(deg_to_rad(a), deg_to_rad(-152.0)))))
	var dip := 1.0 - smoothstep(4.0, 9.0, absf(a + 130.0))
	var shoulder := lerpf(lerpf(7.0, 9.0, range_share), lerpf(14.0, 16.0, smoothstep(8.0, 18.0, absf(a + 130.0))), screen)
	shoulder = lerpf(shoulder, 9.5, dip) + soft
	var beyond := lerpf(lerpf(-3.0, 9.0, range_share), 4.0, gap) + soft * 5.0
	var high := lerpf(lerpf(_crests[spoke], shoulder, smoothstep(_shores[spoke], 66.0 + r - near, r)), beyond, smoothstep(70.0, 115.0, near))
	var valley := FLOOR + 1.1 * smoothstep(46.0, 56.0, near) + soft * 2.2 * smoothstep(50.0, 85.0, near)
	var y := lerpf(high, valley, low)

	y = maxf(y, lerpf(KNOLL.y, valley, smoothstep(KNOLL.top, KNOLL.foot, at.distance_to(KNOLL.at))))

	# Mountains in the north and east, rounder hills everywhere else.
	var ridge := _ridges.get_noise_2d(at.x, at.y) * 0.5 + 0.5
	var fall := 1.0 - 0.35 * smoothstep(310.0, FAR_RIM, r)
	var first := smoothstep(lerpf(lerpf(78.0, 100.0, low), 135.0, gap), lerpf(175.0, 205.0, gap), near)
	y += range_share * fall * (first * (16.0 + 30.0 * ridge) + smoothstep(200.0, 285.0, r) * (5.0 + 10.0 * ridge))
	y += (1.0 - range_share) * fall * smoothstep(150.0, 275.0, r) * (13.0 + 12.0 * soft + 8.0 * ridge)
	# The cliffs behind the castle.
	y += (1.0 - smoothstep(18.0, 38.0, absf(a + 45.0))) * smoothstep(68.0, 90.0, near) * 13.0

	# No peak runs away from the rest.
	y = minf(y, 50.0 + (y - 50.0) * 0.45)

	# The town's hillside, and the ridge that closes the view above it.
	var town := _to_town(at)
	var hill := smoothstep(167.0, 223.0, town.x) * 27.0 + smoothstep(223.0, 270.0, town.x) * 13.0
	y = lerpf(y, maxf(y, FLOOR - 0.45 + hill + soft * 1.5), 1.0 - smoothstep(38.0, 75.0, absf(town.y)))

	y = _tie(y, CITADEL_AT.y, at.distance_to(Vector2(CITADEL_AT.x, CITADEL_AT.z)) - CITADEL_PAD, 1.0)

	# Water goes last, so nothing stands in it.
	return _carve(at, y)


## Cuts the river beds and the lake, wide enough for this grid to hold them. The gorges
## under the falls are steep, the banks further off gentle.
func _carve(at: Vector2, y: float) -> float:
	var r := at.length()
	var steep := lerpf(4.0, 0.45, smoothstep(48.0, 82.0, r))
	var spare := 0.6 + r * 0.055
	y = _tie(y, LAKE.y - 0.35, at.distance_to(Vector2(LAKE.x, LAKE.z)) - LAKE_WIDE - spare, 0.40)
	for course: Array[Vector4] in [EAST_REACH, SOUTH_REACH, OUTLET, FEEDER]:
		var near := _nearest_water(course, at)
		y = _tie(y, near.y - 0.35, near.x - spare, steep)
	return y


## Holds a height to `level`, give or take `slope` for every metre past it.
func _tie(y: float, level: float, past: float, slope: float) -> float:
	var play := maxf(past, 0.0) * slope
	return clampf(y, level - play, level + play)


## Metres past the bank (negative inside), and the water's height there.
func _nearest_water(course: Array[Vector4], at: Vector2) -> Vector2:
	var best := Vector2(INF, 0.0)
	for k in course.size() - 1:
		var a := Vector2(course[k].x, course[k].z)
		var b := Vector2(course[k + 1].x, course[k + 1].z)
		var t := clampf((at - a).dot(b - a) / (b - a).length_squared(), 0.0, 1.0)
		var past := at.distance_to(a.lerp(b, t)) - lerpf(course[k].w, course[k + 1].w, t)
		if past < best.x:
			best = Vector2(past, lerpf(course[k].y, course[k + 1].y, t))
	return best


func _shore(at: Vector2) -> float:
	var past := at.distance_to(Vector2(LAKE.x, LAKE.z)) - LAKE_WIDE
	for course: Array[Vector4] in [EAST_REACH, SOUTH_REACH, OUTLET, FEEDER]:
		past = minf(past, _nearest_water(course, at).x)
	return past


func _tint(at: Vector3, up: float) -> Color:
	var soft := _broad.get_noise_2d(at.x * 2.0 + 90.0, at.z * 2.0)
	var color := VALLEY.lerp(WOODS, clampf(smoothstep(-6.0, 9.0, at.y) + soft * 0.7, 0.0, 1.0))
	color = color.lerp(SLATE, maxf(1.0 - smoothstep(0.70, 0.88, up), smoothstep(16.0, 40.0, at.y + soft * 9.0) * 0.8))
	return color.lerp(PEAK, smoothstep(36.0, 58.0, at.y + soft * 8.0) * 0.7)


## Height of the land as drawn, or NAN over the island.
func surface(x: float, z: float) -> float:
	var at := Vector2(x, z)
	var turn := fposmod(at.angle(), TAU) / TAU * SPOKES
	var i := int(turn) % SPOKES
	var next := (i + 1) % SPOKES
	var shore := lerpf(_shores[i], _shores[next], turn - floorf(turn))
	var guess := 1 + int(log(maxf(at.length(), 1.0) / shore) / log(FAR_RIM / shore) * (RINGS - 2.0))
	for k in range(maxi(guess - 1, 0), mini(guess + 2, RINGS - 1)):
		var a := _points[i * RINGS + k]
		var d := _points[next * RINGS + k + 1]
		for b: Vector3 in [_points[i * RINGS + k + 1], _points[next * RINGS + k]]:
			var ab := Vector2(b.x - a.x, b.z - a.z)
			var ad := Vector2(d.x - a.x, d.z - a.z)
			var ap := at - Vector2(a.x, a.z)
			var u := ap.cross(ad) / ab.cross(ad)
			var v := ap.cross(ab) / ad.cross(ab)
			if u >= -0.001 and v >= -0.001 and u + v <= 1.001:
				return a.y + u * (b.y - a.y) + v * (d.y - a.y)
	return NAN


# Water

func _run_water() -> void:
	var points := PackedVector3Array()
	var uvs := PackedVector2Array()
	var order := PackedInt32Array()
	for course: Array[Vector4] in [EAST_REACH, SOUTH_REACH, OUTLET, FEEDER]:
		var line := _smooth(course)
		var run := 0.0
		for k in line.size():
			var here := Vector3(line[k].x, line[k].y, line[k].z)
			var ahead := line[mini(k + 1, line.size() - 1)] - line[maxi(k - 1, 0)]
			var across := Vector3(-ahead.z, 0.0, ahead.x).normalized() * line[k].w
			if k > 0:
				run += Vector2(line[k].x - line[k - 1].x, line[k].z - line[k - 1].z).length()
				var n := points.size()
				order.append_array(PackedInt32Array([n - 3, n, n + 1, n - 3, n + 1, n - 2,
					n - 2, n + 1, n + 2, n - 2, n + 2, n - 1]))
			for side: float in [-1.0, 0.0, 1.0]:
				points.append(here + across * side)
				uvs.append(Vector2(line[k].w * (1.0 - absf(side)), run))
	# The lake lies a hair over the rivers' ends.
	const SIDES := 36
	var hub := points.size()
	points.append(LAKE + Vector3.UP * 0.05)
	uvs.append(Vector2(LAKE_WIDE, 0.0))
	for k in SIDES:
		var turn := k * TAU / SIDES
		var wide := LAKE_WIDE * (1.0 + 0.05 * sin(turn * 3.0 + 1.0) + 0.03 * sin(turn * 5.0))
		points.append(LAKE + Vector3(cos(turn) * wide, 0.05, sin(turn) * wide))
		uvs.append(Vector2(0.0, 0.0))
		order.append_array(PackedInt32Array([hub, hub + 1 + k, hub + 1 + (k + 1) % SIDES]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	_show("River", mesh, _water_paint)
	_landmarks.append("river")
	_landmarks.append("lake")


## Rounds off the bends of a course.
func _smooth(course: Array[Vector4]) -> Array[Vector4]:
	const PIECES := 6
	var line: Array[Vector4] = []
	for k in course.size() - 1:
		var before := course[maxi(k - 1, 0)]
		var after := course[mini(k + 2, course.size() - 1)]
		for i in PIECES:
			var t := float(i) / PIECES
			var spot := course[k].cubic_interpolate(course[k + 1], before, after, t)
			# Water never runs uphill, however the curve swings.
			spot.y = lerpf(course[k].y, course[k + 1].y, t)
			line.append(spot)
	line.append(course[-1])
	return line


# The far citadel

func _build_citadel() -> void:
	var shape := Shape.new()
	# Its front looks south-east, over the valley and the basin.
	var home := Transform3D(Basis(Vector3.UP, PI * 0.25), CITADEL_AT + Vector3.DOWN * 3.0)
	# x, z, width, height, depth
	for block: Array in [[0.0, -3.0, 15.0, 25.0, 12.0], [0.0, -4.0, 9.0, 31.0, 8.0], [-11.0, -1.0, 9.0, 14.0, 9.0],
			[11.0, -2.0, 9.0, 17.0, 9.0], [0.0, 11.0, 26.0, 9.0, 2.5], [0.0, 11.5, 7.0, 13.0, 5.0]]:
		shape.box(home.translated_local(Vector3(block[0], 0.0, block[1])), Vector3(block[2], block[3], block[4]), MASONRY)
	# x, z, radius, height of the wall, of the spire
	for tower: Array in [[0.0, -4.0, 3.4, 33.0, 12.0], [-7.5, 3.0, 2.3, 27.0, 9.0], [7.5, 3.0, 2.3, 29.0, 9.0],
			[-7.5, -9.0, 2.1, 28.0, 8.0], [7.5, -9.0, 2.1, 25.0, 8.0], [-14.0, 11.0, 2.8, 13.0, 7.0],
			[14.0, 11.0, 2.8, 14.0, 7.0], [16.0, -4.0, 2.0, 20.0, 8.0], [-16.0, -3.0, 2.0, 17.0, 7.0]]:
		var foot := home * Vector3(tower[0], 0.0, tower[1])
		shape.cone(foot, 8, tower[2] * 1.12, tower[2], tower[3], MASONRY.lightened(0.05))
		shape.cone(foot + Vector3.UP * tower[3], 8, tower[2] * 1.25, 0.0, tower[4], SPIRE)
	_show("FarCitadel", shape.mesh(), _land_paint)
	_landmarks.append("far_citadel")
	# Lancets: x, height, z
	for lancet: Vector3 in [Vector3(-4.5, 12, 3.2), Vector3(-1.5, 12, 3.2), Vector3(1.5, 12, 3.2), Vector3(4.5, 12, 3.2),
			Vector3(-3.0, 19, 3.2), Vector3(0.0, 20, 3.2), Vector3(3.0, 19, 3.2), Vector3(0.0, 28, 0.2), Vector3(-7.5, 22, 5.6),
			Vector3(7.5, 24, 5.6), Vector3(-7.5, 15, 5.6), Vector3(7.5, 16, 5.6), Vector3(-11.0, 10, 3.8),
			Vector3(-12.5, 10, 3.8), Vector3(10.0, 12, 2.8), Vector3(12.5, 12, 2.8), Vector3(-14.0, 10, 13.9),
			Vector3(14.0, 11, 13.9), Vector3(-2.0, 10, 14.2), Vector3(2.0, 10, 14.2), Vector3(0.0, 5, 14.2),
			Vector3(16.0, 16, -1.8)]:
		_specks.append([home * lancet, _rng.randf_range(0.34, 0.5), 0.10])


# The town

## Metres out along the town's axis, and across it.
func _to_town(at: Vector2) -> Vector2:
	return Vector2(at.dot(TOWN_OUT), at.dot(Vector2(-TOWN_OUT.y, TOWN_OUT.x)))


func _from_town(spot: Vector2) -> Vector2:
	return TOWN_OUT * spot.x + Vector2(-TOWN_OUT.y, TOWN_OUT.x) * spot.y


func _on_land(at: Vector2, lift := 0.0) -> Vector3:
	return Vector3(at.x, surface(at.x, at.y) + lift, at.y)


func _build_town() -> void:
	var shape := Shape.new()
	var road := _lay_road(shape)
	# Houses look down the hill, at the lake.
	var facing := atan2(-TOWN_OUT.x, -TOWN_OUT.y)
	for turn in 6000:
		if _houses.size() >= COTTAGES:
			break
		var spot := Vector2(_rng.randf_range(168.0, 233.0), _rng.randf_range(-TOWN_WIDE, TOWN_WIDE))
		if absf(spot.y) > TOWN_WIDE - (spot.x - 168.0) * 0.2 or spot.distance_to(TOWN_ABBEY) < 14.0:
			continue
		var at := _from_town(spot)
		var to_road := INF
		for lamp in road:
			to_road = minf(to_road, at.distance_to(lamp))
		if to_road < 4.2 or to_road > 21.0 or _shore(at) < 5.0 \
				or _houses.any(func(other: Vector2) -> bool: return other.distance_to(at) < 5.6):
			continue
		_houses.append(at)
		_build_cottage(shape, at, facing + _rng.randf_range(-0.45, 0.45))
	_build_abbey(shape, _from_town(TOWN_ABBEY), facing)
	_show("Town", shape.mesh(), _land_paint)
	_landmarks.append("valley_town")
	_town_lights = _specks.size() - _town_lights


## A winding road up through the town, with a lantern every few metres. Returns points
## along its middle.
func _lay_road(shape: Shape) -> Array[Vector2]:
	const WIDE := 1.4
	const LAMP_EVERY := 3
	# Until the town is done, this holds how many specks there were before it.
	_town_lights = _specks.size()
	var line: Array[Vector2] = []
	for k in TOWN_ROAD.size() - 1:
		var a := TOWN_ROAD[k]
		var b := TOWN_ROAD[k + 1]
		var pieces := ceili(a.distance_to(b) / 2.6)
		for i in pieces:
			line.append(_from_town(a.cubic_interpolate(b, TOWN_ROAD[maxi(k - 1, 0)],
				TOWN_ROAD[mini(k + 2, TOWN_ROAD.size() - 1)], float(i) / pieces)))
	for k in line.size() - 1:
		var over: Array[Vector3] = []
		for end: Array in [[k, -1.0], [k + 1, -1.0], [k + 1, 1.0], [k, 1.0]]:
			var ahead := (line[mini(end[0] + 1, line.size() - 1)] - line[maxi(end[0] - 1, 0)]).normalized()
			over.append(_on_land(line[end[0]] + ahead.orthogonal() * end[1] * WIDE, 0.35))
		shape.face(over, Vector3.UP, PATH)
		if k % LAMP_EVERY == 0:
			var side := 1.0 if k % (LAMP_EVERY * 2) == 0 else -1.0
			var ahead := (line[k + 1] - line[k]).normalized()
			_specks.append([_on_land(line[k] + ahead.orthogonal() * side * (WIDE + 0.5), 2.6), 0.42, 0.16])
	return line


func _build_cottage(shape: Shape, at: Vector2, yaw: float) -> void:
	var size := Vector3(_rng.randf_range(4.4, 6.0), _rng.randf_range(3.0, 4.6), _rng.randf_range(4.6, 6.4))
	var y := surface(at.x, at.y)
	const FOOT := 3.0                   # deep enough for the steepest plot
	var home := Transform3D(Basis(Vector3.UP, yaw), Vector3(at.x, y - FOOT, at.y))
	var wall := WALLS[_rng.randi() % WALLS.size()]
	shape.box(home, size + Vector3.UP * FOOT, wall, false)
	shape.roof(home.translated_local(Vector3.UP * (size.y + FOOT)), Vector3(size.x, _rng.randf_range(2.2, 3.2), size.z),
		ROOFS[_rng.randi() % ROOFS.size()], wall)
	for side: float in ([-0.25, 0.25] if _rng.randf() < 0.75 else [0.0]):
		var pane := Vector3(size.x * side, FOOT + size.y * _rng.randf_range(0.45, 0.65), size.z * 0.5 + 0.1)
		_specks.append([home * pane, _rng.randf_range(0.36, 0.52), 0.08])


func _build_abbey(shape: Shape, at: Vector2, yaw: float) -> void:
	const FOOT := 7.0
	var home := Transform3D(Basis(Vector3.UP, yaw), _on_land(at, -FOOT))
	# The nave runs into the hill behind the tower.
	shape.box(home.translated_local(Vector3(0, 0, -8.0)), Vector3(9.0, FOOT + 8.0, 18.0), WALLS[2], false)
	shape.roof(home.translated_local(Vector3(0, FOOT + 8.0, -8.0)), Vector3(9.0, 6.0, 18.0), ROOFS[0], WALLS[2])
	shape.box(home.translated_local(Vector3(0, 0, 3.0)), Vector3(6.4, FOOT + 14.0, 6.4), WALLS[2])
	var top := home * Vector3(0, FOOT + 14.0, 3.0)
	shape.cone(top, 8, 3.4, 0.0, 12.0, SPIRE)
	for x: float in [-2.7, 2.7]:
		for z: float in [0.3, 5.7]:
			shape.cone(home * Vector3(x, FOOT + 14.0, z), 4, 0.8, 0.0, 3.6, SPIRE)
	for pane: Vector3 in [Vector3(0, 9.6, 6.3), Vector3(-1.2, 5.0, 6.3), Vector3(1.2, 5.0, 6.3), Vector3(0, 2.0, 6.3),
			Vector3(4.6, 4.0, -4.0), Vector3(4.6, 4.0, -9.0), Vector3(-4.6, 4.0, -4.0), Vector3(-4.6, 4.0, -9.0)]:
		_specks.append([home * (pane + Vector3.UP * FOOT), 0.75 if pane.y > 9.0 else 0.45, 0.06])
	_landmarks.append("abbey")


# Woods

func _plant_forest() -> void:
	var pine := Shape.new()
	for stem: Vector4 in [Vector4(0.0, 0.0, 1.0, 0.2), Vector4(1.7, 0.7, 0.78, 1.1), Vector4(-1.1, 1.5, 0.66, 2.3)]:
		var foot := Vector3(stem.x, -0.8, stem.y)
		pine.cone(foot, 5, 1.55 * stem.z, 0.0, 5.2 * stem.z, Color(0.86, 0.86, 0.92), stem.w)
		pine.cone(foot + Vector3.UP * 2.7 * stem.z, 5, 1.05 * stem.z, 0.0, 4.6 * stem.z, Color.WHITE, stem.w + 0.6)
	var crown := Shape.new()
	for ball: Vector4 in [Vector4(0.0, 0.0, 1.0, 0.0), Vector4(1.9, 0.9, 0.72, 0.7), Vector4(-1.5, 1.4, 0.62, 1.4)]:
		var middle := Vector3(ball.x, 2.2 * ball.z, ball.y)
		crown.cone(middle + Vector3.DOWN * 3.0 * ball.z, 6, 0.5 * ball.z, 2.0 * ball.z, 3.0 * ball.z, Color(0.8, 0.8, 0.86), ball.w)
		crown.cone(middle, 6, 2.0 * ball.z, 0.0, 2.1 * ball.z, Color.WHITE, ball.w)
	_plant("Pines", pine.mesh(), PINES, 7.0, [Color("2b2a55"), Color("33295c"), Color("26345a")])
	_plant("VioletCrowns", crown.mesh(), CROWNS, 4.4, [Color("5a3580"), Color("6a3c8c"), Color("4a3578")])
	_landmarks.append("forest")


func _plant(title: String, mesh: Mesh, count: int, tall: float, tints: Array[Color]) -> void:
	var places: Array[Transform3D] = []
	for turn in 20000:
		if places.size() >= count:
			break
		# Thicker nearby, where they stand out from one another.
		var r := lerpf(52.0, 180.0, pow(_rng.randf(), 1.25))
		var at := Vector2.from_angle(_rng.randf_range(0.0, TAU)) * r
		var y := surface(at.x, at.y)
		var size := _rng.randf_range(0.75, 1.25) * lerpf(0.8, 1.7, smoothstep(52.0, 140.0, r))
		if is_nan(y) or not _may_grow(at, y, y + tall * size, size * 3.0):
			continue
		_trees.append(Vector4(at.x, y, at.y, y + tall * size))
		places.append(Transform3D(Basis(Vector3.UP, _rng.randf_range(0.0, TAU)) * size, Vector3(at.x, y, at.y)))
	if places.size() < count:
		push_error("no room for %s" % title)
	var grove := MultiMesh.new()
	grove.transform_format = MultiMesh.TRANSFORM_3D
	grove.use_colors = true
	grove.mesh = mesh
	grove.instance_count = places.size()
	for k in places.size():
		grove.set_instance_transform(k, places[k])
		grove.set_instance_color(k, tints[k % tints.size()])
	_show_many(title, grove, _land_paint)


## Woods keep off the water, the town and the far citadel, and out of
## the way of the diorama's camera and the two great views from the terrace.
func _may_grow(at: Vector2, y: float, top: float, wide: float) -> bool:
	const SPOT := Vector2(10.25, -4.2)
	if _shore(at) < wide + 1.5 or at.distance_to(Vector2(CITADEL_AT.x, CITADEL_AT.z)) < CITADEL_PAD + 6.0:
		return false
	var town := _to_town(at)
	if town.x > 165.0 and absf(town.y) < TOWN_WIDE + 6.0:
		return false
	for way: Vector2 in [Vector2(4.0, 0.0), Vector2(0.0, 4.0)]:
		if absf(surface(at.x + way.x, at.y + way.y) - y) > 3.4:
			return false
	var r := at.length()
	r -= _push(posmod(roundi(at.angle() * SPOKES / TAU), SPOKES))
	if r < 78.0 and top > 2.0 + 0.577 * (r - 41.0):
		return false
	var away := at.distance_to(SPOT)
	var bearing := rad_to_deg((at - SPOT).angle())
	if bearing > 20.0 and bearing < 84.0 and top > 2.6 - 0.11 * away:
		return false
	return bearing > -124.0 or bearing < -154.0 or top < 3.8 + 0.12 * away


# Specks

## Every lit window and lantern, in one call.
func _light_specks() -> void:
	var disc := QuadMesh.new()
	disc.size = Vector2.ONE
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_colors = true
	many.use_custom_data = true
	many.mesh = disc
	many.instance_count = _specks.size()
	for k in _specks.size():
		many.set_instance_transform(k, Transform3D(Basis.IDENTITY * (_specks[k][1] * 2.0), _specks[k][0]))
		many.set_instance_color(k, AMBER)
		many.set_instance_custom_data(k, Color(_rng.randf(), _specks[k][2], 0.0, 0.0))
	_show_many("Specks", many, _speck_paint)


# Nodes

func _paint(code: String) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = code
	var paint := ShaderMaterial.new()
	paint.shader = shader
	reveal_materials.append(paint)
	return paint


func _show(title: String, mesh: Mesh, paint: Material) -> void:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	_triangles += mesh.get_faces().size() / 3
	_add(node, title, paint)


func _show_many(title: String, copies: MultiMesh, paint: Material) -> void:
	var node := MultiMeshInstance3D.new()
	node.multimesh = copies
	_triangles += copies.mesh.get_faces().size() / 3 * copies.instance_count
	_add(node, title, paint)


func _add(node: GeometryInstance3D, title: String, paint: Material) -> void:
	node.name = title
	node.material_override = paint
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)
