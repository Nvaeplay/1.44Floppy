extends Node3D
## The crystals of the four pockets: five rarities at curated spots, drained by holding the
## staff to them. A drained one cracks, dims, bursts and leaves fragments to pick up.
##
## Knows the world only through the callables given to setup(). Keep this node at the origin,
## call spawn_expedition() for every run and step() once per tick. Crystals, beam and
## fragments glow by themselves: there are no lights here.

const Mats := preload("res://province/scripts/province_materials.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")

## Version B: one painted formation, its shards in every rarity's own colours.
const FORMATION_MODEL := "res://cozy_lab/assets/models_v2/crystal_formation_v2.glb"
const FORMATION_TALL := 1.8         ## of the model, scaled to what version A of a kind measures
const FORMATION_CORE := 0.16        ## shards this near the middle count as core

const REACH := 2.9
const COLLECT_REACH := 1.6
const CRACKS_AT: Array[float] = [0.35, 0.65, 0.88]
const FALL_TIME := 0.24
const SHAKE := 0.014
const SPARKS := 14
const MOTES := 8
const SPENT_GLOW := 0.03
const CLEARANCE := 0.45             ## open ground a formation asks for around it
const SEARCH := 4.5                 ## how far from its anchor it may settle for that
const STOREY := 1.8                 ## what stands this far above or below is on another floor
const VARIATION := 0.2
const PHOSPHOR := Color("#22B86B")
const PHOSPHOR_LIGHT := Color("#68FFAE")

const RARITIES: Array[String] = ["common", "uncommon", "rare", "epic", "legendary"]
const RARITY_COLORS := {
	"common": Color("#A7A6AC"), "uncommon": Color("#52E088"), "rare": Color("#3A7BFF"),
	"epic": Color("#E055FF"), "legendary": Color("#FFD850"),
}

## In order of rarity, the same numbers as in cozy_economy.gd. `yield` is a reserved word, so
## read it as spec["yield"]. `core` colours the shards marked as core in SHAPES, `rim` darkens edges.
const CRYSTALS := {
	"miststone": {"name": "Miststone", "rarity": "common", "color": Color("#8CD8FF"), "core": Color("#8CD8FF"), "rim": 0.0,
		"mana": 45.0, "siphon_time": 1.8, "yield": [2, 3], "item_id": "frag_miststone", "value": 12},
	"verdant_shard": {"name": "Verdant Shard", "rarity": "uncommon", "color": Color("#52E088"), "core": Color("#A8F06A"), "rim": 0.0,
		"mana": 32.0, "siphon_time": 2.5, "yield": [2, 3], "item_id": "frag_verdant_shard", "value": 35},
	"aetherite": {"name": "Aetherite", "rarity": "rare", "color": Color("#3A7BFF"), "core": Color("#3A7BFF"), "rim": 0.0,
		"mana": 28.0, "siphon_time": 3.2, "yield": [1, 2], "item_id": "frag_aetherite", "value": 85},
	"voidglass": {"name": "Voidglass", "rarity": "epic", "color": Color("#E055FF"), "core": Color("#E055FF"), "rim": 1.0,
		"mana": 14.0, "siphon_time": 4.2, "yield": [1, 2], "item_id": "frag_voidglass", "value": 190},
	"astral_heart": {"name": "Astral Heart", "rarity": "legendary", "color": Color("#FFD850"), "core": Color("#3CF0C8"), "rim": 0.0,
		"mana": 22.0, "siphon_time": 5.2, "yield": [1, 1], "item_id": "frag_astral_heart", "value": 480},
}

## Shards of each kind: foot x and z, lean x and z, length, radius, sides, 1 for a core shard.
const SHAPES := {
	"miststone": [[0.0, 0.0, 0.03, -0.04, 0.98, 0.17, 6, 0], [0.17, 0.08, 0.42, 0.16, 0.70, 0.13, 6, 0],
		[-0.16, 0.11, -0.40, 0.26, 0.62, 0.13, 6, 0], [-0.12, -0.15, -0.30, -0.42, 0.74, 0.12, 6, 0],
		[0.13, -0.16, 0.34, -0.44, 0.52, 0.11, 6, 0], [0.03, 0.21, 0.06, 0.62, 0.44, 0.10, 6, 0]],
	"verdant_shard": [[0.0, 0.0, -0.05, 0.03, 1.62, 0.115, 6, 0], [0.12, 0.06, 0.13, 0.08, 1.28, 0.09, 6, 0],
		[-0.12, 0.07, -0.17, 0.10, 1.08, 0.085, 6, 0], [0.02, -0.14, 0.05, -0.20, 1.40, 0.08, 6, 1],
		[-0.15, -0.10, -0.38, -0.22, 0.66, 0.07, 6, 0], [0.18, -0.07, 0.46, -0.16, 0.54, 0.065, 6, 0]],
	"aetherite": [[-0.13, 0.02, -0.12, 0.02, 1.46, 0.175, 6, 0], [0.16, -0.03, 0.17, -0.04, 1.18, 0.15, 6, 0],
		[0.05, 0.22, 0.18, 0.62, 0.40, 0.09, 6, 0], [-0.10, -0.21, -0.26, -0.58, 0.36, 0.08, 6, 0]],
	"voidglass": [[0.0, 0.02, 0.20, -0.10, 1.16, 0.16, 4, 0], [0.18, 0.09, 0.62, 0.20, 0.92, 0.12, 4, 0],
		[-0.17, 0.07, -0.74, 0.12, 0.98, 0.12, 4, 0], [-0.07, -0.18, -0.22, -0.70, 0.80, 0.11, 4, 0],
		[0.14, -0.17, 0.52, -0.66, 0.60, 0.10, 4, 0], [0.02, 0.21, -0.16, 0.86, 0.72, 0.10, 4, 0],
		[-0.20, -0.06, -1.05, -0.32, 0.50, 0.08, 4, 0]],
	"astral_heart": [[0.0, 0.0, 0.0, 0.0, 1.34, 0.17, 6, 1], [0.21, 0.0, 0.20, 0.02, 0.98, 0.10, 5, 0],
		[0.06, 0.20, 0.06, 0.20, 0.84, 0.10, 5, 0], [-0.17, 0.12, -0.16, 0.12, 1.02, 0.10, 5, 0],
		[-0.17, -0.12, -0.17, -0.12, 0.80, 0.10, 5, 0], [0.06, -0.20, 0.06, -0.20, 0.92, 0.10, 5, 0],
		[0.30, 0.18, 0.66, 0.40, 0.42, 0.07, 5, 0], [-0.31, 0.0, -0.78, 0.02, 0.40, 0.07, 5, 0]],
}

## `sure` slots always hold their kind, so every run has all five. At a `seat` a formation
## of the old scenery stands: this one takes its place, so what is solid there is no obstacle.
const SLOTS: Array[Dictionary] = [
	{"id": "sanctuary_trail", "region": "sanctuary", "at": Vector2(15.2, 26.8), "kind": "miststone", "sure": true, "seat": true},
	{"id": "sanctuary_bridge", "region": "sanctuary", "at": Vector2(4.4, 27.2), "kind": "miststone", "sure": false, "seat": true},
	{"id": "sanctuary_garden", "region": "sanctuary", "at": Vector2(18.8, 7.2), "kind": "miststone", "sure": false, "seat": false},
	{"id": "hollow_rim", "region": "root_hollow", "at": Vector2(-16.6, -8.8), "kind": "verdant_shard", "sure": true, "seat": true},
	{"id": "hollow_grove", "region": "root_hollow", "at": Vector2(-4.4, -6.6), "kind": "verdant_shard", "sure": false, "seat": true},
	{"id": "hollow_bark", "region": "root_hollow", "at": Vector2(-13.2, -11.6), "kind": "voidglass", "sure": false, "seat": false},
	{"id": "citadel_ruin", "region": "citadel", "at": Vector2(4.0, -13.8), "kind": "aetherite", "sure": true, "seat": true},
	{"id": "citadel_alcove", "region": "citadel", "at": Vector2(17.0, -13.3), "kind": "aetherite", "sure": false, "seat": true},
	{"id": "citadel_gate", "region": "citadel", "at": Vector2(14.0, -10.5), "kind": "voidglass", "sure": true, "seat": false},
	{"id": "cove_shore", "region": "waystone_cove", "at": Vector2(-5.0, 8.4), "kind": "miststone", "sure": false, "seat": true},
	{"id": "cove_rocks", "region": "waystone_cove", "at": Vector2(-16.4, 13.6), "kind": "aetherite", "sure": false, "seat": true},
]
## Each run hides its one Astral Heart at one of these.
const ASTRAL_SPOTS: Array[Dictionary] = [
	{"id": "astral_overlook", "region": "citadel", "at": Vector2(6.5, -17.8)},
	{"id": "astral_cliff", "region": "root_hollow", "at": Vector2(-15.8, -14.2)},
	{"id": "astral_grotto", "region": "waystone_cove", "at": Vector2(-16.2, 16.5)},
]

## These join in when setup() is given the castle's anchors.
const OUTER_SLOTS: Array[Dictionary] = [
	{"id": "fen_garden", "region": "emerald_fen", "at": Vector2(29.0, 20.5), "kind": "verdant_shard", "sure": true},
	{"id": "fen_bank", "region": "emerald_fen", "at": Vector2(24.0, 7.0), "kind": "miststone", "sure": false},
	{"id": "highland_ledge", "region": "oracle_highlands", "at": Vector2(-22.4, -44.0), "kind": "aetherite", "sure": true},
	{"id": "briar_camp", "region": "briar_deep", "at": Vector2(-32.0, -5.2), "kind": "verdant_shard", "sure": false},
	{"id": "briar_grotto", "region": "briar_deep", "at": Vector2(-25.0, -24.5), "kind": "voidglass", "sure": true},
	{"id": "ruins_shore", "region": "sunken_ruins", "at": Vector2(-5.0, 33.4), "kind": "aetherite", "sure": false},
]
## This near the citadel's rock, or in it, what the old citadel had gives way to the anchors.
const OFF_CITADEL := 1.5
const CASTLE_REGION := "citadel"

const CRYSTAL_SHADER := "shader_type spatial;
render_mode cull_back;
// Flat facet tones in the crystal's own colour, dark fractures that spread as it drains.
// COLOR.r marks the core, COLOR.g darkens the rim, COLOR.b sets shards apart; UV is in metres.
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 core_tint : source_color = vec3(1.0);
uniform float glow : hint_range(0.0, 2.0) = 1.0;
uniform float crack : hint_range(0.0, 1.0) = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;
uniform float phase = 0.0;
// The painted detail of version B, read at UV2. It only lightens and darkens.
uniform sampler2D grain : source_color, filter_nearest, hint_default_white;
uniform float grained : hint_range(0.0, 1.0) = 0.0;

const vec3 PHOSPHOR = vec3(0.0160, 0.4793, 0.1470); // #22B86B
const vec3 VOID = vec3(0.0060, 0.0020, 0.0140);
// Upper left, toward the viewer.
const vec3 KEY = vec3(-0.40, 0.70, 0.59);

vec2 scatter(vec2 c) {
	return fract(sin(vec2(dot(c, vec2(127.1, 311.7)), dot(c, vec2(269.5, 183.3)))) * 43758.5453);
}

// Distance to the nearest seam between cells, and the cell's own number.
vec2 seams(vec2 p) {
	vec2 cell = floor(p);
	float first = 8.0;
	float second = 8.0;
	float number = 0.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 c = cell + vec2(float(i), float(j));
			vec2 seed = scatter(c);
			float d = distance(p, c + seed);
			if (d < first) {
				second = first;
				first = d;
				number = seed.x;
			} else if (d < second) {
				second = d;
			}
		}
	}
	return vec2(second - first, number);
}

void fragment() {
	float breath = 0.5 + 0.5 * sin(clock * 1.7 + phase + COLOR.b * 2.0);
	float tone = 0.5 + 0.5 * dot(NORMAL, KEY) + 0.05 * breath;
	// VIEW assumes a perspective eye; an orthographic one looks straight down -Z.
	vec3 to_eye = normalize(mix(-VERTEX, vec3(0.0, 0.0, 1.0), PROJECTION_MATRIX[3][3]));
	float facing = clamp(dot(NORMAL, to_eye), 0.0, 1.0);

	vec3 hue = mix(tint, core_tint, COLOR.r);
	hue = mix(hue, mix(hue, PHOSPHOR, 0.75), reveal);
	float mid = step(0.42, tone);
	float pale = max(step(0.72, tone), step(0.74, 1.0 - facing) * (1.0 - COLOR.g));
	vec3 paint = mix(mix(hue * hue * 0.45, hue, mid), mix(hue, vec3(1.0), 0.5), pale);
	paint = mix(paint, VOID, COLOR.g * smoothstep(0.35, 0.85, 1.0 - facing));

	paint *= mix(1.0, 0.62 + 1.05 * dot(texture(grain, UV2).rgb, vec3(0.2126, 0.7152, 0.0722)), grained);

	vec2 split = seams(UV * vec2(9.0, 6.5) + COLOR.b * 17.0);
	float broken = step(split.y, crack * 1.15) * (1.0 - step(0.03 + 0.13 * crack, split.x)) * step(0.001, crack);
	// A drained shard is dull stone.
	float dull = 1.0 - min(glow, 1.0);
	paint = mix(paint, vec3(dot(paint, vec3(0.3, 0.5, 0.2))) * 0.35 + hue * 0.05, dull * 0.75);
	paint = mix(paint, VOID, broken);

	ALBEDO = paint * 0.35;
	EMISSION = paint * glow * (0.85 + 0.25 * breath + 0.35 * pale);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}
"
const BEAM_SHADER := "shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, shadows_disabled, depth_draw_never;
// VERTEX.x runs along the beam from 0 to 1, VERTEX.y is the side of the ribbon.
uniform vec3 source = vec3(0.0);
uniform vec3 sink = vec3(0.0, 1.0, 0.0);
uniform float arc = 0.28;
uniform vec3 tint : source_color = vec3(1.0);
uniform float strength : hint_range(0.0, 1.0) = 1.0;
uniform float clock = 0.0;
varying float along;

vec3 path(float t) {
	float loose = sin(t * PI);
	vec3 p = mix(source, sink, t);
	p.y += loose * (arc + 0.05 * sin(t * 11.0 - clock * 9.0));
	p.x += loose * 0.05 * sin(t * 9.0 - clock * 7.0);
	return p;
}

void vertex() {
	along = VERTEX.x;
	UV = VERTEX.xy;
	vec3 at = path(along);
	vec3 way = path(along + 0.01) - path(along - 0.01);
	vec3 to_eye = mix(CAMERA_POSITION_WORLD - at, INV_VIEW_MATRIX[2].xyz, PROJECTION_MATRIX[3][3]);
	vec3 side = normalize(cross(way, to_eye) + vec3(0.0, 0.00001, 0.0));
	float wide = mix(0.13, 0.05, along) * (0.85 + 0.15 * sin(clock * 13.0 + along * 20.0));
	VERTEX = at + side * UV.y * wide;
}

void fragment() {
	float across = abs(UV.y);
	float core = 1.0 - smoothstep(0.10, 0.45, across);
	float halo = pow(1.0 - clamp(across, 0.0, 1.0), 2.0);
	float flow = 0.6 + 0.4 * sin((along * 4.0 - clock * 3.2) * TAU);
	ALBEDO = mix(tint, vec3(1.0), core * 0.6);
	ALPHA = clamp((halo * 0.45 * flow + core * 0.8) * strength, 0.0, 1.0);
}
"

## The same as the callbacks given to step(), for whoever prefers to listen.
signal crystal_event(event: String, tier: String, pos: Vector3)
signal fragment_collected(item_id: String, qty: int, rarity: String, pos: Vector3)
signal satchel_full(item_id: String, rarity: String, pos: Vector3)

var crystals: Array[Crystal] = []
var drops: Array[FragmentDrop] = []
var bursts: Array[Burst] = []
var beam: Beam
var expedition_seed := 0
var reveal := 0.0
## For fragments that burst upstairs. The same as CozyPlayer's: each also gets the height it
## is asked about, and the height may answer NAN for the ground.
var height_3d_fn := Callable()
var walkable_3d_fn := Callable()
var blocked_3d_fn := Callable()
var art_v2 := true                  ## version B, the painted formation, or version A, built here

var _extra_anchors: Array = []
var _ground := Callable()
var _walkable := Callable()
var _blocked := Callable()
var _awake_ids: Array = []
var _knows_awake := false           ## until told otherwise every pocket is awake
var _siphoned: Crystal
var _must_let_go := false           ## after an interruption or a shatter F must be pressed anew
var _next_drop := 0
var _clock := 0.0
var _rng := RandomNumberGenerator.new()
var _stone_paint: ShaderMaterial    ## of the rock under version B

static var _shaders := {}
static var _meshes := {}
static var _model := {}             ## version B as read, see _read_model()
static var _has_read := false


## Points, facet normals, uvs and colours of a mesh under construction.
class Facets:
	var pts := PackedVector3Array()
	var nrm := PackedVector3Array()
	var uvs := PackedVector2Array()
	var uv2s := PackedVector2Array()    ## for painted facets only
	var ink := PackedColorArray()

	func facet(a: Vector3, b: Vector3, c: Vector3, ua: Vector2, ub: Vector2, uc: Vector2, color: Color) -> void:
		var n := (c - a).cross(b - a).normalized()
		pts.append_array([a, b, c])
		nrm.append_array([n, n, n])
		uvs.append_array([ua, ub, uc])
		ink.append_array([color, color, color])

	## A shard from `foot` along `way`: straight sides, then a skewed point. `cut` below 1
	## breaks it off at that share of its length.
	func shard(foot: Vector3, way: Vector3, length: float, radius: float, sides: int, color: Color, cut := 1.0) -> void:
		var up := way.normalized()
		var x := up.cross(Vector3.BACK).normalized()
		var z := x.cross(up)
		var tall := length * cut
		var shoulder := tall * (0.70 if cut == 1.0 else 0.82)
		var twist := color.b * TAU
		var point := foot + up * tall + (x * cos(twist) + z * sin(twist)) * radius * 0.35
		var around := TAU * radius / sides
		for i in sides:
			var a := TAU * i / sides + twist
			var b := TAU * (i + 1) / sides + twist
			# Blades of four sides are flat.
			var thin := 0.5 if sides == 4 else 1.0
			var p := x * sin(a) * radius + z * cos(a) * radius * thin
			var q := x * sin(b) * radius + z * cos(b) * radius * thin
			var low := foot - up * 0.12
			var p1 := foot + up * shoulder * (1.0 + 0.07 * sin(a * 2.0)) + p
			var q1 := foot + up * shoulder * (1.0 + 0.07 * sin(b * 2.0)) + q
			var u0 := i * around
			var u1 := (i + 1) * around
			facet(low + p * 0.82, p1, low + q * 0.82, Vector2(u0, 0), Vector2(u0, shoulder), Vector2(u1, 0), color)
			facet(low + q * 0.82, p1, q1, Vector2(u1, 0), Vector2(u0, shoulder), Vector2(u1, shoulder), color)
			facet(p1, point, q1, Vector2(u0, shoulder), Vector2((u0 + u1) * 0.5, tall), Vector2(u1, shoulder), color)

	func gem(radius: float, half: float, color: Color) -> void:
		for i in 6:
			var a := TAU * i / 6.0
			var b := TAU * (i + 1) / 6.0
			var p := Vector3(sin(a), 0.15, cos(a)) * radius
			var q := Vector3(sin(b), 0.15, cos(b)) * radius
			facet(p, Vector3.UP * half, q, Vector2(i, 0), Vector2(i, half), Vector2(i + radius, 0), color)
			facet(q, Vector3.DOWN * half, p, Vector2(i + radius, 0), Vector2(i, -half), Vector2(i, 0), color)

	## A low, lumpy footing that reaches well into the ground.
	func mound(radius: float, height: float) -> void:
		const N := 9
		var color := Color(0, 0, 0)
		for i in N:
			var ring: Array[Vector3] = []
			for k: int in [i, (i + 1) % N]:
				var a := TAU * k / N
				var lump := 1.0 + 0.16 * sin(k * 2.3)
				ring.append(Vector3(sin(a), 0.0, cos(a)) * radius * lump + Vector3.DOWN * 0.30)
				ring.append(Vector3(sin(a), 0.0, cos(a)) * radius * 0.68 * lump + Vector3.UP * height * (0.8 + 0.3 * sin(k * 3.7)))
			var top := Vector3.UP * height * 1.15
			facet(ring[0], ring[1], ring[2], _flat(ring[0]), _flat(ring[1]), _flat(ring[2]), color)
			facet(ring[2], ring[1], ring[3], _flat(ring[2]), _flat(ring[1]), _flat(ring[3]), color)
			facet(ring[1], top, ring[3], _flat(ring[1]), _flat(top), _flat(ring[3]), color)

	func to_mesh() -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		arrays[Mesh.ARRAY_NORMAL] = nrm
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = ink
		if not uv2s.is_empty():
			arrays[Mesh.ARRAY_TEX_UV2] = uv2s
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		return mesh

	func _flat(p: Vector3) -> Vector2:
		return Vector2(p.x + p.y * 0.5, p.z + p.y * 0.5)


## One formation: footing, living shards, and the stubs that stay behind.
class Crystal extends Node3D:
	var node_id := ""
	var kind := ""
	var region := ""
	var spec := {}
	var rarity := ""
	var fragments := 1                  ## it will leave
	var progress := 0.0
	var cracks := 0                     ## thresholds passed
	var spent := false
	var awake := true
	var glow := 1.0
	var shards: MeshInstance3D
	var stump: MeshInstance3D
	var rock: MeshInstance3D            ## of version B, on top of the footing
	var ink: ShaderMaterial
	var tall := 1.0

	var _fall := 0.0
	var _phase := 0.0

	func mana_left() -> float:
		return spec.mana * (1.0 - progress)

	func at() -> Vector2:
		return Vector2(position.x, position.z)

	## Where the beam leaves it.
	func peak() -> Vector3:
		return position + Vector3.UP * tall * scale.y

	func pose(dt: float, clock: float, siphoning: bool) -> void:
		if spent and _fall < FALL_TIME:
			_fall += dt
			var left := 1.0 - smoothstep(0.0, 1.0, _fall / FALL_TIME)
			shards.scale = Vector3(lerpf(1.25, 1.0, left), maxf(left, 0.02), lerpf(1.25, 1.0, left))
			shards.visible = left > 0.02
		var unrest := SHAKE * (0.35 + progress) if siphoning else 0.0
		shards.position = Vector3(sin(clock * 71.0), 0.0, cos(clock * 59.0)) * unrest
		var flicker := 0.10 * sin(clock * 31.0) * progress if siphoning else 0.0
		glow = SPENT_GLOW if spent else lerpf(1.0, 0.14, progress) + flicker
		ink.set_shader_parameter("glow", glow)
		ink.set_shader_parameter("crack", progress)
		ink.set_shader_parameter("clock", clock)


## A fragment on the ground. It hops out, then bobs until someone comes near.
class FragmentDrop extends Node3D:
	const HOP_TIME := 0.45
	const HOVER := 0.34

	var item_id := ""
	var qty := 1
	var rarity := ""
	var value := 0
	var region := ""
	var awake := true
	var refused := false                ## the satchel was full: asks again once left and met anew
	var age := 0.0
	var gem: MeshInstance3D
	var ink: ShaderMaterial

	var _from := Vector3.ZERO
	var _rest := Vector3.ZERO

	func toss(from: Vector3, rest: Vector3) -> void:
		_from = from
		_rest = rest
		position = from

	func has_landed() -> bool:
		return age >= HOP_TIME

	func pose(dt: float) -> void:
		age += dt
		var hop := minf(1.0, age / HOP_TIME)
		position = _from.lerp(_rest, hop) + Vector3.UP * sin(PI * hop) * 0.55
		var calm := maxf(0.0, age - HOP_TIME)
		gem.position.y = HOVER + 0.07 * sin(calm * 2.6)
		gem.rotation.y = age * 1.8
		ink.set_shader_parameter("clock", age * 2.0)


## Shards or motes flung from one spot. They shrink away; free it when is_done().
class Burst extends Node3D:
	const LIFE := 0.75

	var rising := false
	var age := 0.0
	var color := Color.WHITE
	var ink: StandardMaterial3D
	var sparks: Array[MeshInstance3D] = []

	func _init(count: int, shape: Mesh, tint: Color, goes_up: bool) -> void:
		color = tint
		rising = goes_up
		ink = StandardMaterial3D.new()
		ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		ink.albedo_color = tint
		for i in count:
			var spark := MeshInstance3D.new()
			spark.mesh = shape
			spark.material_override = ink
			spark.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(spark)
			sparks.append(spark)
		step(0.0)

	func life() -> float:
		return LIFE * (1.8 if rising else 1.0)

	func is_done() -> bool:
		return age >= life()

	func step(dt: float) -> void:
		age += dt
		var gone := clampf(age / life(), 0.0, 1.0)
		for i in sparks.size():
			var turn := 2.39996 * i
			var share := (i + 0.5) / sparks.size()
			var spark := sparks[i]
			if rising:
				# A fountain that winds upward, the later ones trailing.
				var way := maxf(0.0, age - 0.35 * share)
				var wide := 0.12 + 0.42 * share * minf(1.0, way * 2.0)
				turn += way * 3.0
				spark.position = Vector3(cos(turn) * wide, way * (1.0 + 1.1 * (1.0 - share)), sin(turn) * wide)
				spark.scale = Vector3.ONE * 0.8 * (1.0 - gone) * minf(1.0, way * 12.0)
			else:
				var out := Vector3(cos(turn), 0.35 + 1.3 * share, sin(turn)) * (1.2 + 1.1 * fposmod(i * 0.37, 1.0))
				spark.position = out * age + Vector3.DOWN * 3.2 * age * age
				spark.rotation = Vector3(age * 9.0, turn + age * 7.0, 0.0)
				spark.scale = Vector3.ONE * (1.0 - gone * gone)
			spark.visible = spark.scale.x > 0.01


## The stream from a crystal's peak into the staff.
class Beam extends Node3D:
	const ARC := 0.28
	const RIBBON_STEPS := 24

	var ribbon: MeshInstance3D
	var motes: Array[MeshInstance3D] = []
	var ribbon_ink: ShaderMaterial
	var mote_ink: StandardMaterial3D

	var _clock := 0.0
	var _strength := 0.0

	func _init(shader: Shader, mote_shape: Mesh) -> void:
		name = "SiphonBeam"
		visible = false
		var strip := PackedVector3Array()
		for i in RIBBON_STEPS + 1:
			strip.append(Vector3(float(i) / RIBBON_STEPS, -1.0, 0.0))
			strip.append(Vector3(float(i) / RIBBON_STEPS, 1.0, 0.0))
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = strip
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLE_STRIP, arrays)
		ribbon_ink = ShaderMaterial.new()
		ribbon_ink.shader = shader
		ribbon_ink.set_shader_parameter("arc", ARC)
		ribbon = MeshInstance3D.new()
		ribbon.name = "Ribbon"
		ribbon.mesh = mesh
		ribbon.material_override = ribbon_ink
		ribbon.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(ribbon)
		mote_ink = StandardMaterial3D.new()
		mote_ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		for i in MOTES:
			var mote := MeshInstance3D.new()
			mote.name = "Mote%d" % i
			mote.mesh = mote_shape
			mote.material_override = mote_ink
			mote.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mote)
			motes.append(mote)

	func stream(dt: float, from: Vector3, to: Vector3, color: Color) -> void:
		visible = true
		_clock += dt
		_strength = minf(1.0, _strength + dt * 6.0)
		ribbon_ink.set_shader_parameter("source", from)
		ribbon_ink.set_shader_parameter("sink", to)
		ribbon_ink.set_shader_parameter("tint", color)
		ribbon_ink.set_shader_parameter("strength", _strength)
		ribbon_ink.set_shader_parameter("clock", _clock)
		# The shader bends the strip into place, so its own bounds mean nothing.
		ribbon.custom_aabb = AABB(from, Vector3.ZERO).expand(to).grow(0.6)
		mote_ink.albedo_color = color.lerp(Color.WHITE, 0.45)
		for i in motes.size():
			var t := fposmod(_clock * 0.85 + float(i) / motes.size(), 1.0)
			var turn := _clock * 6.0 + i * 2.4
			var loose := sin(PI * t)
			motes[i].position = from.lerp(to, t) + Vector3(cos(turn) * 0.09, ARC + sin(turn) * 0.09, sin(turn) * 0.09) * loose
			motes[i].rotation.y = turn
			motes[i].scale = Vector3.ONE * lerpf(1.0, 0.45, t) * minf(1.0, loose * 4.0) * _strength

	func rest() -> void:
		visible = false
		_strength = 0.0


func _init() -> void:
	name = "CozyCrystals"


## ground_fn(x, z) -> float, walkable_fn(x, z) -> bool, blocked_fn(x, z, radius) -> bool.
## `extra_anchors` are the castle's: {id, pos, floor, tier}, `tier` being a kind of crystal.
## They stand exactly at `pos`, and the outer regions' crystals come with them.
func setup(ground_fn: Callable, walkable_fn := Callable(), blocked_fn := Callable(), run_seed := 0, extra_anchors: Array = []) -> void:
	_ground = ground_fn
	_walkable = walkable_fn
	_blocked = blocked_fn
	expedition_seed = run_seed
	_extra_anchors = extra_anchors
	if beam == null:
		beam = Beam.new(_shader("beam", BEAM_SHADER), spark_mesh())
		add_child(beam)


## Whether the mountain, and the castle in it, has taken this spot.
static func is_in_citadel(at: Vector2) -> bool:
	return Layout.citadel_distance(at.x, at.y) < OFF_CITADEL


# The run

## Clears what the last run left and grows this run's crystals. The same seed always grows
## the same ones.
func spawn_expedition(run_seed: int) -> void:
	clear()
	expedition_seed = run_seed
	_rng.seed = hash([run_seed, "crystals"])
	var slots := SLOTS
	if not _extra_anchors.is_empty():
		slots = SLOTS.filter(func(slot: Dictionary) -> bool: return not is_in_citadel(slot.at)) + OUTER_SLOTS
	for slot in slots:
		var kind: String = slot.kind
		var roll := _rng.randf()
		var up := _rng.randf() < 0.4
		if not slot.sure and roll < VARIATION:
			kind = _neighbour(kind, up)
		_grow(slot, kind)
	_grow(ASTRAL_SPOTS[_rng.randi_range(0, ASTRAL_SPOTS.size() - 1)], "astral_heart")
	for anchor: Dictionary in _extra_anchors:
		_grow({"id": anchor.id, "region": CASTLE_REGION, "pos": anchor.pos}, anchor.tier)
	_apply_awake()
	set_reveal(reveal)


func clear() -> void:
	for thing: Node in crystals + drops + bursts:
		thing.free()
	crystals.clear()
	drops.clear()
	bursts.clear()
	_siphoned = null
	_must_let_go = false
	if beam != null:
		beam.rest()


## One rarity up or down, never into the legendary.
static func _neighbour(kind: String, up: bool) -> String:
	var kinds := CRYSTALS.keys()
	var i := kinds.find(kind)
	var last := kinds.size() - 2
	var next := i + (1 if up else -1)
	return kinds[i - (next - i)] if next < 0 or next > last else kinds[next]


func _grow(slot: Dictionary, kind: String) -> void:
	var spec: Dictionary = CRYSTALS[kind]
	var crystal := Crystal.new()
	crystal.name = "Crystal_" + slot.id
	crystal.node_id = slot.id
	crystal.kind = kind
	crystal.spec = spec
	crystal.rarity = spec.rarity
	crystal.region = slot.region
	crystal.fragments = _rng.randi_range(spec["yield"][0], spec["yield"][1])
	crystal._phase = _rng.randf() * TAU
	crystal.scale = Vector3.ONE * _rng.randf_range(0.94, 1.08)
	crystal.rotation.y = _rng.randf() * TAU
	if slot.has("pos"):
		crystal.position = slot.pos
	else:
		var at: Vector2 = slot.at if slot.get("seat", false) else _open_spot(slot.at, CLEARANCE)
		crystal.position = Vector3(at.x, _lowest(at, 0.3), at.y)

	crystal.ink = _crystal_ink(spec, crystal._phase)
	crystal.shards = _piece("Shards", _formation(kind, false), crystal.ink)
	crystal.stump = _piece("Stump", _formation(kind, true), crystal.ink)
	crystal.stump.visible = false
	var footing := _piece("Footing", _formation("footing", false), Mats.get_material("PM_AmethystStone"))
	footing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	crystal.rock = _piece("Rock", null, null)
	crystal.rock.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	for piece: Node in [footing, crystal.shards, crystal.stump, crystal.rock]:
		crystal.add_child(piece)
	crystal.tall = crystal.shards.mesh.get_aabb().end.y
	_dress(crystal)
	add_child(crystal)
	crystals.append(crystal)


# The tick

## `hold_interact` is whether F is held for a crystal, `interrupted` whether the wizard was
## just hurt. `vitals` needs only restore_mana(amount) -> float, and may be null.
## on_event_fn(event, tier, pos) hears siphon_start, crack, shatter, pickup and full.
## on_pickup_fn(item_id, qty, rarity, pos) says how it went: false or 0 for a full satchel,
## a smaller number for a part of it; anything else, or nothing, for taken.
## `siphon_speed_mult` is how much faster the staff's focus drains: 1.25 takes a fifth less
## time for the same mana.
func step(dt: float, player_pos: Vector3, staff_crystal_pos: Vector3, hold_interact: bool, interrupted: bool,
		vitals: Object = null, on_event_fn := Callable(), on_pickup_fn := Callable(), siphon_speed_mult := 1.0) -> Dictionary:
	if not hold_interact:
		_must_let_go = false
	elif interrupted:
		_must_let_go = true
	var target: Crystal = null
	if hold_interact and not _must_let_go:
		# Once begun it stays with the same one, even if another comes nearer.
		target = _siphoned if _is_in_reach(_siphoned, player_pos) else _nearest(player_pos, REACH)
	if target != null and target != _siphoned:
		_say(on_event_fn, "siphon_start", target.rarity, target.peak())
	_siphoned = target

	var gained := 0.0
	var shattered := false
	if target != null:
		gained = _drain(dt * maxf(siphon_speed_mult, 0.0), target, vitals, on_event_fn)
		shattered = target.spent
		if shattered:
			_siphoned = null
			_must_let_go = true
	if _siphoned != null:
		beam.stream(dt, target.peak(), staff_crystal_pos, _shown(target.spec.color))
	else:
		beam.rest()

	_clock += dt
	for crystal in crystals:
		if crystal.awake:
			crystal.pose(dt, _clock, crystal == _siphoned)
	for burst: Burst in bursts.duplicate():
		burst.step(dt)
		if burst.is_done():
			bursts.erase(burst)
			burst.free()
	var picked := _step_drops(dt, player_pos, on_event_fn, on_pickup_fn)

	var near := target if target != null else _nearest(player_pos, INF)
	return {
		"is_siphoning": _siphoned != null,
		"shattered": shattered,
		"node_id": target.node_id if target != null else "",
		"progress": target.progress if target != null else 0.0,
		"mana_left": target.mana_left() if target != null else 0.0,
		"mana_gained": gained,
		"nearest_dist": _gap(near, player_pos) if near != null else INF,
		"nearest_tier": near.rarity if near != null else "",
		"nearest_pos": near.peak() if near != null else Vector3.ZERO,
		"collected": picked.collected,
		"refused": picked.refused,
	}


func _drain(dt: float, crystal: Crystal, vitals: Object, on_event_fn: Callable) -> float:
	var before := crystal.progress
	crystal.progress = before + dt / crystal.spec.siphon_time
	if crystal.progress > 1.0 - 1e-5:
		crystal.progress = 1.0
	var gained := 0.0
	if vitals != null:
		gained = vitals.restore_mana(crystal.spec.mana * (crystal.progress - before))
	while crystal.cracks < CRACKS_AT.size() and crystal.progress >= CRACKS_AT[crystal.cracks]:
		crystal.cracks += 1
		_say(on_event_fn, "crack", crystal.rarity, crystal.peak())
	if crystal.progress >= 1.0:
		_shatter(crystal, on_event_fn)
	return gained


func _shatter(crystal: Crystal, on_event_fn: Callable) -> void:
	crystal.spent = true
	crystal.stump.visible = true
	var heart := crystal.position + Vector3.UP * crystal.tall * 0.5
	var burst := Burst.new(SPARKS, spark_mesh(), _shown(crystal.spec.color), false)
	burst.position = heart
	add_child(burst)
	bursts.append(burst)
	var first := _rng.randf() * TAU
	for i in crystal.fragments:
		var drop := _drop(crystal.spec.item_id, 1, crystal.rarity, crystal.spec.value, crystal.region, _ink_for(crystal.kind))
		drop.toss(heart, _landing(crystal.position, first + TAU * i / crystal.fragments))
	_say(on_event_fn, "shatter", crystal.rarity, heart)


## The prompt for the nearest live crystal in reach, or {} without one.
func get_nearest_prompt(player_pos: Vector3) -> Dictionary:
	var crystal := _siphoned if _is_in_reach(_siphoned, player_pos) else _nearest(player_pos, REACH)
	if crystal == null:
		return {}
	return {
		"kind": "crystal",
		"node_id": crystal.node_id,
		"crystal": crystal.kind,
		"title": crystal.spec.name,
		"rarity": crystal.rarity,
		"action": "Hold F — Siphon",
		"progress": crystal.progress,
		"mana_left": crystal.mana_left(),
		"color": crystal.spec.color,
		"distance": _gap(crystal, player_pos),
		"active": crystal == _siphoned,
		"pos": crystal.peak(),
	}


func _nearest(player_pos: Vector3, reach: float) -> Crystal:
	var best: Crystal = null
	var least := reach
	for crystal in crystals:
		if crystal.awake and not crystal.spent and _gap(crystal, player_pos) <= least and _is_level(crystal, player_pos):
			best = crystal
			least = _gap(crystal, player_pos)
	return best


func _is_in_reach(crystal: Crystal, player_pos: Vector3) -> bool:
	return crystal != null and crystal.awake and not crystal.spent and _gap(crystal, player_pos) <= REACH 		and _is_level(crystal, player_pos)


## Only the castle has floors above one another.
func _is_level(thing: Node3D, player_pos: Vector3) -> bool:
	return _extra_anchors.is_empty() or absf(thing.position.y - player_pos.y) <= STOREY


static func _gap(thing: Node3D, player_pos: Vector3) -> float:
	return Vector2(thing.position.x - player_pos.x, thing.position.z - player_pos.z).length()


func _say(on_event_fn: Callable, event: String, tier: String, pos: Vector3) -> void:
	if on_event_fn.is_valid():
		on_event_fn.call(event, tier, pos)
	crystal_event.emit(event, tier, pos)


# Fragments

## Lays anything down as a floating fragment, such as what is thrown out of the satchel or
## does not fit in it. It is not picked up again before the wizard has stepped away.
func spawn_drop(item_id: String, qty: int, rarity: String, pos: Vector3, value := 0) -> FragmentDrop:
	var kind := ""
	for key: String in CRYSTALS:
		if CRYSTALS[key].item_id == item_id:
			kind = key
	var ink := _ink_for(kind) if kind != "" else _crystal_ink({"color": RARITY_COLORS[rarity], "core": RARITY_COLORS[rarity]}, 0.0)
	var drop := _drop(item_id, qty, rarity, value if kind == "" else int(CRYSTALS[kind].value), "", ink)
	drop.refused = true
	drop.toss(pos + Vector3.UP * 0.8, _landing(pos, _rng.randf() * TAU))
	return drop


func _drop(item_id: String, qty: int, rarity: String, value: int, region: String, ink: ShaderMaterial) -> FragmentDrop:
	var drop := FragmentDrop.new()
	drop.name = "Fragment%d" % _next_drop
	_next_drop += 1
	drop.item_id = item_id
	drop.qty = qty
	drop.rarity = rarity
	drop.value = value
	drop.region = region
	drop.ink = ink
	drop.gem = _piece("Gem", _formation("gem", false), ink)
	drop.add_child(drop.gem)
	drop.age = 0.0
	ink.set_shader_parameter("reveal", reveal)
	add_child(drop)
	drops.append(drop)
	return drop


func _step_drops(dt: float, player_pos: Vector3, on_event_fn: Callable, on_pickup_fn: Callable) -> Dictionary:
	var collected: Array[Dictionary] = []
	var refused: Array[Dictionary] = []
	for drop: FragmentDrop in drops.duplicate():
		if not drop.awake:
			continue
		drop.pose(dt)
		if not drop.has_landed():
			continue
		if _gap(drop, player_pos) > COLLECT_REACH or not _is_level(drop, player_pos):
			drop.refused = false
			continue
		if drop.refused:
			continue
		var answer: Variant = on_pickup_fn.call(drop.item_id, drop.qty, drop.rarity, drop.position) if on_pickup_fn.is_valid() else null
		var taken := drop.qty
		if answer is bool and not answer:
			taken = 0
		elif answer is int:
			taken = clampi(answer, 0, drop.qty)
		if taken > 0:
			collected.append({"item_id": drop.item_id, "qty": taken, "rarity": drop.rarity, "value": drop.value})
			_say(on_event_fn, "pickup", drop.rarity, drop.position)
			fragment_collected.emit(drop.item_id, taken, drop.rarity, drop.position)
			drop.qty -= taken
		if drop.qty > 0:
			drop.refused = true
			refused.append({"item_id": drop.item_id, "qty": drop.qty, "rarity": drop.rarity, "value": drop.value})
			_say(on_event_fn, "full", drop.rarity, drop.position)
			satchel_full.emit(drop.item_id, drop.rarity, drop.position)
		else:
			drops.erase(drop)
			drop.free()
	return {"collected": collected, "refused": refused}


# Where things stand

## The floor by way of height_3d_fn, or the ground where that has no answer.
func _height(at: Vector2, ref_y: float) -> float:
	var y: float = height_3d_fn.call(at.x, at.y, ref_y) if height_3d_fn.is_valid() else NAN
	return _ground.call(at.x, at.y) if is_nan(y) else y


func _is_open(at: Vector2, radius: float, ref_y := NAN) -> bool:
	if not is_nan(ref_y) and walkable_3d_fn.is_valid() and blocked_3d_fn.is_valid():
		return walkable_3d_fn.call(at.x, at.y, ref_y) and not blocked_3d_fn.call(at.x, at.y, radius, ref_y)
	return (not _walkable.is_valid() or _walkable.call(at.x, at.y)) \
		and (not _blocked.is_valid() or not _blocked.call(at.x, at.y, radius))


## The nearest open ground around an anchor, or the anchor itself if there is none.
func _open_spot(anchor: Vector2, radius: float) -> Vector2:
	const TURNS := 24
	const RING := 0.15
	for ring in int(SEARCH / RING):
		for k in TURNS:
			var at := anchor + Vector2.from_angle(TAU * k / TURNS) * ring * RING
			if _is_open(at, radius):
				return at
	return anchor


## Where a fragment comes to rest: beside `center`, turned aside from whatever stands there.
func _landing(from: Vector3, turn: float) -> Vector3:
	var center := Vector2(from.x, from.z)
	var here := _height(center, from.y)
	var spot := center + Vector2.from_angle(turn) * 0.95
	for k in 16:
		# Left and right by turns, further every time.
		var aside := turn + TAU / 16.0 * ((k + 1) / 2) * (1 if k % 2 == 1 else -1)
		var at := center + Vector2.from_angle(aside) * (0.95 + 0.02 * k)
		if _is_open(at, 0.2, here) and absf(_height(at, here) - here) < 0.4:
			spot = at
			break
	return Vector3(spot.x, _height(spot, here), spot.y)


func _lowest(at: Vector2, radius: float) -> float:
	var low: float = _ground.call(at.x, at.y)
	for k in 6:
		var p := at + Vector2.from_angle(TAU * k / 6.0) * radius
		low = minf(low, _ground.call(p.x, p.y))
	return low


# Looks

static func _shader(title: String, code: String) -> Shader:
	if not _shaders.has(title):
		var shader := Shader.new()
		shader.code = code
		_shaders[title] = shader
	return _shaders[title]


static func _crystal_ink(spec: Dictionary, phase: float) -> ShaderMaterial:
	var ink := ShaderMaterial.new()
	ink.shader = _shader("crystal", CRYSTAL_SHADER)
	ink.set_shader_parameter("tint", spec.color)
	ink.set_shader_parameter("core_tint", spec.core)
	ink.set_shader_parameter("phase", phase)
	ink.set_shader_parameter("glow", 1.0)
	ink.set_shader_parameter("crack", 0.0)
	return ink


## A fragment never cracks or dims, so it does not share its crystal's ink.
static func _ink_for(kind: String) -> ShaderMaterial:
	return _crystal_ink(CRYSTALS[kind], 0.0)


static func _piece(title: String, mesh: Mesh, ink: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = ink
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


## The small splinter that bursts and beams are made of.
static func spark_mesh() -> Mesh:
	return _formation("spark", false)


static func _formation(kind: String, broken: bool) -> ArrayMesh:
	var key := kind + ("/stump" if broken else "")
	if _meshes.has(key):
		return _meshes[key]
	var g := Facets.new()
	match kind:
		"footing":
			g.mound(0.40, 0.10)
		"gem":
			g.gem(0.105, 0.19, Color(0, 0, 0.3))
		"spark":
			g.gem(0.032, 0.060, Color(0, 0, 0))
		_:
			var shape: Array = SHAPES[kind]
			for i in shape.size():
				var s: Array = shape[i]
				var color := Color(s[7], CRYSTALS[kind].rim, fposmod(i * 0.381966, 1.0))
				g.shard(Vector3(s[0], 0.04, s[1]), Vector3(s[2], 1.0, s[3]), s[4], s[5], s[6], color,
					clampf(0.20 / s[4], 0.12, 0.45) if broken else 1.0)
	_meshes[key] = g.to_mesh()
	return _meshes[key]


## Version B gives every crystal the painted formation, version A the shards built here. Its
## state, colours and size stay, whichever it wears.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for crystal in crystals:
		_dress(crystal)


## Without the model everything keeps version A.
func _dress(crystal: Crystal) -> void:
	var painted := art_v2 and not _read_model().is_empty()
	crystal.shards.mesh = _painted_formation(crystal.kind, false) if painted else _formation(crystal.kind, false)
	crystal.stump.mesh = _painted_formation(crystal.kind, true) if painted else _formation(crystal.kind, true)
	crystal.rock.visible = painted
	crystal.ink.set_shader_parameter("grained", 1.0 if painted else 0.0)
	if painted:
		if _stone_paint == null:
			_stone_paint = Pal.make_surface_mat("", Color.WHITE, Vector3.ONE, 0.0, 0.0, 0.0)
			_stone_paint.set_shader_parameter("albedo_tex", _model.rock_picture)
			_stone_paint.set_shader_parameter("reveal", reveal)
		crystal.ink.set_shader_parameter("grain", _model.picture)
		crystal.rock.mesh = _model.rock
		crystal.rock.material_override = _stone_paint
		crystal.rock.scale = _painted_size(crystal.kind)


## The model's meshes and pictures, or {} if it could not be read.
static func _read_model() -> Dictionary:
	if _has_read:
		return _model
	_has_read = true
	var scene := Glb.load_scene(FORMATION_MODEL)
	if scene == null:
		return _model
	var shards := scene.find_child("CrystalShards", true, false) as MeshInstance3D
	var rock := scene.find_child("StoneBase", true, false) as MeshInstance3D
	if shards != null and rock != null:
		_model = {"shards": shards.mesh, "picture": _picture(shards.mesh), "rock": rock.mesh, "rock_picture": _picture(rock.mesh)}
	else:
		push_error("%s has no CrystalShards or no StoneBase" % FORMATION_MODEL)
	scene.free()
	return _model


static func _picture(mesh: Mesh) -> Texture2D:
	return (mesh.surface_get_material(0) as BaseMaterial3D).albedo_texture


## As tall as version A of this kind, and for the low ones a little stouter than that asks.
static func _painted_size(kind: String) -> Vector3:
	var high := _formation(kind, false).get_aabb().end.y / FORMATION_TALL
	var wide := lerpf(high, 1.0, 0.4)
	return Vector3(wide, high, wide)


## The model's shards with what the crystal shader asks for. What is left of them after a
## shatter is the same shards, short enough to end just above their rock.
static func _painted_formation(kind: String, broken: bool) -> ArrayMesh:
	var key := kind + ("/painted_stump" if broken else "/painted")
	if _meshes.has(key):
		return _meshes[key]
	var size := _painted_size(kind) * (Vector3(0.7, 0.35, 0.7) if broken else Vector3.ONE)
	var from: Array = _model.shards.surface_get_arrays(0)
	var spots: PackedVector3Array = from[Mesh.ARRAY_VERTEX]
	var picks: PackedInt32Array = from[Mesh.ARRAY_INDEX]
	var g := Facets.new()
	for t in range(0, picks.size(), 3):
		var raw: Array[Vector3] = [spots[picks[t]], spots[picks[t + 1]], spots[picks[t + 2]]]
		var a := raw[0] * size
		var b := raw[1] * size
		var c := raw[2] * size
		var n := (c - a).cross(b - a).normalized()
		if n == Vector3.ZERO:
			continue
		var side := Vector3.UP.cross(n)
		side = side.normalized() if side.length() > 0.01 else Vector3.RIGHT
		var up := n.cross(side)
		var middle := (raw[0] + raw[1] + raw[2]) / 3.0
		var is_core := Vector2(middle.x, middle.z).length() < FORMATION_CORE
		# Set apart by the way they face, so that the two halves of a facet stay alike.
		var color := Color(1.0 if is_core else 0.0, CRYSTALS[kind].rim, fposmod(snappedf(n.x, 0.1) * 1.7 + snappedf(n.z, 0.1) * 2.9, 1.0))
		g.facet(a, b, c, Vector2(a.dot(side), a.dot(up)), Vector2(b.dot(side), b.dot(up)), Vector2(c.dot(side), c.dot(up)), color)
		for k in 3:
			g.uv2s.append(from[Mesh.ARRAY_TEX_UV][picks[t + k]])
	_meshes[key] = g.to_mesh()
	return _meshes[key]


func _shown(color: Color) -> Color:
	return color.lerp(PHOSPHOR_LIGHT, reveal * 0.8)


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	Mats.get_material("PM_AmethystStone").set_shader_parameter("reveal", reveal)
	if _stone_paint != null:
		_stone_paint.set_shader_parameter("reveal", reveal)
	for crystal in crystals:
		crystal.ink.set_shader_parameter("reveal", reveal)
	for drop in drops:
		drop.ink.set_shader_parameter("reveal", reveal)
	for burst in bursts:
		burst.ink.albedo_color = _shown(burst.color)


## Crystals and fragments of the other pockets sleep: unseen, unmoving, out of reach.
func set_active_regions(active_ids: Array) -> void:
	_awake_ids = active_ids.map(func(id: Variant) -> String: return String(id))
	_knows_awake = true
	_apply_awake()


func _apply_awake() -> void:
	for thing: Node3D in crystals + drops:
		var on: bool = not _knows_awake or thing.region == "" or _awake_ids.has(thing.region)
		thing.awake = on
		thing.visible = on


func get_stats() -> Dictionary:
	var by_rarity := {}
	var by_region := {}
	var live := 0
	for crystal in crystals:
		by_rarity[crystal.rarity] = by_rarity.get(crystal.rarity, 0) + 1
		by_region[crystal.region] = by_region.get(crystal.region, 0) + 1
		live += int(not crystal.spent)
	return {
		"seed": expedition_seed, "crystals": crystals.size(), "live": live, "spent": crystals.size() - live,
		"by_rarity": by_rarity, "by_region": by_region, "drops": drops.size(), "bursts": bursts.size(),
		"siphoning": _siphoned.node_id if _siphoned != null else "",
		"art_version": "B" if art_v2 else "A",
	}
