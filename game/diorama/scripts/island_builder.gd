extends Node3D
## The island itself: basalt cliffs, paving, bridge, steps, river, falls and castle.
## Bridge and castle are Blender models; the rest is generated once in _init and merged
## into one mesh per material.

const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Layout := preload("res://diorama/scripts/island_layout.gd")
const GlbLoader := preload("res://diorama/scripts/glb_loader.gd")

const WATER_SHADER := "res://diorama/shaders/cobalt_water.gdshader"
const FALL_SHADER := "res://diorama/shaders/waterfall.gdshader"
const BRIDGE_MODEL := "res://diorama/assets/models/bridge.glb"
const CASTLE_MODEL := "res://diorama/assets/models/castle.glb"

const TEX := 0.24                    ## texture repeats per metre on rock and paving
const COBBLE := 0.46
const PAVING_SPILL := 0.18           ## how far cobbles run past a zone's outline
const T := Layout.TERRACE_Y
const DROPS := 44
const NO_SPLASH := Vector2(999.0, 999.0)

## Surface materials: texture, tint, emission, casts shadow.
const SURFACES := {
	"rock_0": ["cliff_stone", Color(0.98, 0.96, 1.0), 0.0, true],
	"rock_1": ["cliff_stone", Color(0.84, 0.82, 0.94), 0.0, true],
	"rock_2": ["cliff_stone", Color(1.10, 1.06, 1.08), 0.0, true],
	"rock_top": ["cliff_stone", Color(1.32, 1.26, 1.30), 0.0, true],
	"rock_deep": ["cliff_stone", Color(0.66, 0.62, 0.82), 0.0, true],
	"cobble": ["cobble", Color(1.06, 1.02, 1.04), 0.0, true],
	"riser": ["cliff_stone", Color(1.18, 1.12, 1.18), 0.0, true],
	"trim": ["cliff_stone", Color(1.36, 1.30, 1.32), 0.0, true],
	"kerb": ["castle_brick", Color(1.36, 1.30, 1.28), 0.0, true],
	"foam": ["", Pal.FOAM, 0.55, false],
	"foam_blue": ["", Pal.WATER_3, 0.55, false],
}

var castle_door_light: OmniLight3D
var reveal_materials: Array[ShaderMaterial] = []
var lantern_lights: Array[OmniLight3D] = []
var lantern_posts := PackedVector2Array()   ## world XZ of each bridge lantern, for its reflection

var _kit := Kit.new(SURFACES)
var _rng := RandomNumberGenerator.new()
var _clock := 0.0
var _reveal := 0.0
var _flames: Array[Dictionary] = []
var _cool_lights: Array[OmniLight3D] = []
var _drops: MultiMesh
var _drop_paint: StandardMaterial3D
var _falls: Array[Dictionary] = []
var _visitor := Vector3.INF
var _door_swell := 0.0


func _init() -> void:
	name = "IslandBuilder"
	_rng.seed = 1440
	_build_columns()
	_build_paving()
	_build_steps()
	_build_bridge()
	_build_river()
	_build_castle()
	reveal_materials.append_array(_kit.commit(self))
	step(0.0)


func set_reveal(amount: float) -> void:
	_reveal = clampf(amount, 0.0, 1.0)
	for m in reveal_materials:
		m.set_shader_parameter("reveal", _reveal)
	for l in _cool_lights:
		l.light_color = Pal.WATER_3.lerp(Pal.PHOSPHOR_4, _reveal)
	if _drop_paint != null:
		_drop_paint.albedo_color = Pal.FOAM.lerp(Pal.PHOSPHOR_4, _reveal)


## Tell the castle where the wizard is, so its doorway light can swell to meet them.
## Until this is called, step() leaves castle_door_light's energy alone.
func set_visitor(pos: Vector3) -> void:
	_visitor = pos


func step(dt: float) -> void:
	_clock += dt
	for m in reveal_materials:
		m.set_shader_parameter("clock", _clock)
	for f in _flames:
		f.light.light_energy = f.energy * flicker(_clock, f.phase)
	if _visitor.is_finite():
		var near := 1.0 - smoothstep(1.2, 4.5, _visitor.distance_to(Layout.CASTLE_DOOR_POS))
		_door_swell = lerpf(_door_swell, near, 1.0 - exp(-3.0 * dt))
		castle_door_light.light_energy = lerpf(2.4, 5.0, _door_swell) * flicker(_clock, 9.0)
	_step_drops()


## A calm flame: mostly steady, with small overlapping dips.
static func flicker(clock: float, phase: float) -> float:
	return 1.0 + 0.07 * sin(clock * 9.1 + phase * 2.3) * sin(clock * 5.3 + phase) \
		+ 0.05 * sin(clock * 2.1 + phase * 4.0)


# --- Geometry kit ------------------------------------------------------------

## Collects flat-shaded polygons for one material.
class Brush:
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()

	## A convex polygon facing `out`, textured in world metres.
	func face(p: PackedVector3Array, out: Vector3, density := TEX) -> void:
		var n := (p[1] - p[0]).cross(p[2] - p[0]).normalized()
		if n.dot(out) < 0.0:
			n = -n
		var uv := PackedVector2Array()
		if absf(n.y) > 0.62:
			for q in p:
				uv.append(Vector2(q.x, q.z) * density)
		else:
			var side := Vector3.UP.cross(n).normalized()
			for q in p:
				uv.append(Vector2(q.dot(side), -q.y) * density)
		_fan(p, uv, n)

	## As face(), with its own texture coordinates.
	func face_uv(p: PackedVector3Array, uv: PackedVector2Array, out: Vector3) -> void:
		var n := (p[1] - p[0]).cross(p[2] - p[0]).normalized()
		_fan(p, uv, n if n.dot(out) >= 0.0 else -n)

	func _fan(p: PackedVector3Array, uv: PackedVector2Array, n: Vector3) -> void:
		for i in range(1, p.size() - 1):
			tri(p[0], p[i], p[i + 1], n, n, n, uv[0], uv[i], uv[i + 1])

	## One triangle with per-corner normals, wound to face them.
	func tri(a: Vector3, b: Vector3, c: Vector3, na: Vector3, nb: Vector3, nc: Vector3,
			ta: Vector2, tb: Vector2, tc: Vector2) -> void:
		points.append(a)
		normals.append(na)
		uvs.append(ta)
		# Godot's front faces wind clockwise.
		if (c - a).cross(b - a).dot(na + nb + nc) >= 0.0:
			points.append(b)
			points.append(c)
			normals.append(nb)
			normals.append(nc)
			uvs.append(tb)
			uvs.append(tc)
		else:
			points.append(c)
			points.append(b)
			normals.append(nc)
			normals.append(nb)
			uvs.append(tc)
			uvs.append(tb)

	## Walls joining a stack of matching rings, with an optional lid.
	func loft(rings: Array[PackedVector3Array], lid := true, density := TEX) -> void:
		for k in range(1, rings.size()):
			var lo := rings[k - 1]
			var hi := rings[k]
			var core := (_middle(lo) + _middle(hi)) * 0.5
			for i in lo.size():
				var j := (i + 1) % lo.size()
				var mid := (lo[i] + lo[j] + hi[i] + hi[j]) * 0.25
				if hi[i].is_equal_approx(hi[j]):
					face([lo[i], lo[j], hi[i]], mid - core, density)
				else:
					face([lo[i], lo[j], hi[j], hi[i]], mid - core, density)
		if lid:
			face(rings[-1], Vector3.UP, density)

	func _middle(ring: PackedVector3Array) -> Vector3:
		var sum := Vector3.ZERO
		for p in ring:
			sum += p
		return sum / ring.size()

	## Walls, lid and underside, with the top edge bevelled when asked.
	func box(at: Vector3, size: Vector3, basis := Basis.IDENTITY, bevel := 0.0, density := TEX) -> void:
		var h := size * 0.5
		var rings: Array[PackedVector3Array] = []
		var levels := [[-h.y, 0.0], [h.y, 0.0]] if bevel <= 0.0 \
			else [[-h.y, 0.0], [h.y - bevel, 0.0], [h.y, bevel]]
		for l: Array in levels:
			var ring := PackedVector3Array()
			for c: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
				ring.append(at + basis * Vector3(c.x * (h.x - l[1]), l[0], c.y * (h.z - l[1])))
			rings.append(ring)
		loft(rings, false, density)
		face(rings[-1], basis.y, density)
		face(rings[0], -basis.y, density)

	func mesh() -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = points
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		var m := ArrayMesh.new()
		m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		return m


## One brush per surface material, committed as one mesh each.
class Kit:
	var surfaces: Dictionary
	var brushes := {}

	func _init(table: Dictionary) -> void:
		surfaces = table

	func on(surface: String) -> Brush:
		if not brushes.has(surface):
			brushes[surface] = Brush.new()
		return brushes[surface]

	func commit(parent: Node3D) -> Array[ShaderMaterial]:
		var made: Array[ShaderMaterial] = []
		for surface: String in brushes:
			var spec: Array = surfaces[surface]
			var node := MeshInstance3D.new()
			node.name = surface.to_pascal_case()
			node.mesh = brushes[surface].mesh()
			var paint := Pal.make_surface_mat(spec[0], spec[1], Vector3.ONE, spec[2],
				spec[4] if spec.size() > 4 else 0.0)
			node.material_override = paint
			if not spec[3]:
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			parent.add_child(node)
			if paint is ShaderMaterial:
				made.append(paint)
		brushes.clear()
		return made


func _lamp(at: Vector3, energy: float, reach: float, shadow := false) -> OmniLight3D:
	var l := OmniLight3D.new()
	l.position = at
	l.light_color = Pal.AMBER_2.lerp(Pal.AMBER_1, 0.45)
	l.light_energy = energy
	l.omni_range = reach
	l.omni_attenuation = 1.2
	l.shadow_enabled = shadow
	if shadow:
		l.omni_shadow_mode = OmniLight3D.SHADOW_DUAL_PARABOLOID
		l.shadow_bias = 0.06
	add_child(l)
	return l


func _cool_lamp(at: Vector3, energy: float, reach: float) -> void:
	var l := _lamp(at, energy, reach)
	l.light_color = Pal.WATER_3
	_cool_lights.append(l)


static func _uv(u: float, v: float, y: float) -> Vector3:
	return Layout.from_uv(u, v, y)


## Axes that line a box's X up with the bridge.
static func _bridge_basis() -> Basis:
	return Basis(Vector3(1, 0, -1) * Layout.SQ, Vector3.UP, Vector3(1, 0, 1) * Layout.SQ)


# --- Cliffs ------------------------------------------------------------------

func _build_columns() -> void:
	var cells := Layout.rock_cells()
	for c in cells:
		var poly: PackedVector2Array = c.poly
		var middle := Vector2.ZERO
		for p in poly:
			middle += p
		middle /= poly.size()

		# Down to the lowest neighbour's top, or all the way at the rim.
		var low := INF
		var keel_line := -INF
		var rim := false
		for n: int in c.near:
			if n < 0:
				rim = true
				continue
			low = minf(low, cells[n].top - 0.45)
			keel_line = maxf(keel_line, cells[n].keel)
		var keel: float = c.keel
		if rim:
			low = lerpf(c.top, keel, 0.62)
		low = minf(low, c.top - 0.2)

		var side := _kit.on("rock_%d" % c.tint)
		var rings: Array[PackedVector3Array] = [_ring(c, middle, 0.985, low, 0.0)]
		var fall: float = c.top - low
		var ledges := int(fall / 0.95)
		for k in range(ledges, 0, -1):
			rings.append(_ring(c, middle, _rng.randf_range(0.93, 1.03), c.top - fall * k / (ledges + 1), 0.10))
		rings.append(_ring(c, middle, 0.985, c.top - 0.08, 0.0, true))
		side.loft(rings, false)
		var bevel: Array[PackedVector3Array] = [rings[-1], _ring(c, middle, 0.86, c.top, 0.0, true)]
		_kit.on("rock_top").loft(bevel)

		# The underside hangs in broken points, deepest under the middle.
		if c.edge < 4.4 and (rim or keel < keel_line):
			var from := low if rim else keel_line + 0.5
			var hang: Array[PackedVector3Array] = [
				_ring(c, middle, 0.30, keel, 0.12),
				_ring(c, middle, 0.74, lerpf(from, keel, 0.55), 0.12),
				_ring(c, middle, 0.985, from, 0.0)]
			_kit.on("rock_deep").loft(hang, false)


## A column's outline at one height, shrunk about its middle and roughened.
func _ring(c: Dictionary, middle: Vector2, size: float, y: float, rough := 0.0, tilted := false) -> PackedVector3Array:
	var ring := PackedVector3Array()
	for p: Vector2 in c.poly:
		var q := middle + (p - middle) * size
		var lift: float = (q - c.site).dot(c.tilt) if tilted else 0.0
		ring.append(Vector3(q.x, y + lift + _rng.randf_range(-rough, rough), q.y))
	return ring


## A loose boulder or dam block: `half` is its reach along the bridge axes.
func _boulder(at: Vector3, half: Vector2, top: float, bottom: float, surface := "rock_0", lid := "rock_top") -> void:
	var outline := PackedVector2Array()
	for i in 7:
		var a := (i + _rng.randf_range(-0.22, 0.22)) * TAU / 7.0
		# Squarer than a circle, so neighbours in a row close up.
		var d := Vector2.from_angle(a)
		d /= pow(pow(absf(d.x), 4.0) + pow(absf(d.y), 4.0), 0.25)
		outline.append(d * half * _rng.randf_range(0.94, 1.06))
	var rings: Array[PackedVector3Array] = []
	for l: Vector2 in [Vector2(1.05, bottom), Vector2(1.0, top - 0.09), Vector2(0.80, top)]:
		var ring := PackedVector3Array()
		for p in outline:
			var q := _uv(p.x * l.x, p.y * l.x, l.y)
			ring.append(Vector3(at.x + q.x, q.y, at.z + q.z))
		rings.append(ring)
	_kit.on(surface).loft([rings[0], rings[1]], false)
	_kit.on(lid).loft([rings[1], rings[2]])


# --- Paving ------------------------------------------------------------------

## Flat zones are paved with ragged-edged stones. Slopes have their own meshes.
func _build_paving() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 77
	var side := 51
	var sites := PackedVector2Array()
	for j in side:
		for i in side:
			sites.append(Vector2(i - 25 + rng.randf_range(-0.32, 0.32), j - 25 + rng.randf_range(-0.32, 0.32)) * COBBLE)
	var zones := PackedInt32Array()
	zones.resize(sites.size())
	for k in sites.size():
		zones[k] = _paved_zone(Layout.to_uv(sites[k].x, sites[k].y))
	var stone := _kit.on("cobble")
	for k in sites.size():
		var i := k % side
		var j := k / side
		if zones[k] == Layout.Zone.NONE or mini(i, j) < 2 or maxi(i, j) > side - 3:
			continue
		var cell := Layout.voronoi_cell(sites, k, side, COBBLE)
		var y := Layout.zone_height(zones[k], 0.0)
		var top := PackedVector3Array()
		for p: Vector2 in cell.poly:
			top.append(Vector3(p.x, y, p.y))
		stone.face(top, Vector3.UP)
		for e in top.size():
			var n: int = cell.near[e]
			if n >= 0 and zones[n] == zones[k]:
				continue
			var a := top[e]
			var b := top[(e + 1) % top.size()]
			var out := (a + b) * 0.5 - Vector3(cell.site.x, y, cell.site.y)
			var drop := Vector3(out.x, 0.0, out.z).normalized() * 0.03 + Vector3.DOWN * 0.16
			_kit.on("trim").face([a, b, b + drop, a + drop], out)


## Zones as paved: each runs on under the higher structure it meets, and a little
## past its outline so whole cobbles reach everywhere a boot can.
static func _paved_zone(p: Vector2) -> Layout.Zone:
	var u := p.x
	if u > Layout.STAIR_U1 + 0.4 or (u > Layout.STAIR_U1 - 0.3 and absf(p.y) > 1.15):
		if Layout._in_ellipse(p, Layout.TERRACE_AT, Layout.TERRACE_R, PAVING_SPILL):
			return Layout.Zone.TERRACE
	if u > Layout.BRIDGE_U1 - 0.3 and u < Layout.STAIR_U1 and Layout._landing_distance(p) < Layout.LANDING_R + PAVING_SPILL:
		return Layout.Zone.LANDING
	if u < Layout.BRIDGE_U0 + 0.5 and Layout._in_ellipse(p, Layout.OVERLOOK_AT, Layout.OVERLOOK_R, PAVING_SPILL):
		return Layout.Zone.OVERLOOK
	return Layout.Zone.NONE


func _build_steps() -> void:
	var tread := _kit.on("cobble")
	var riser := _kit.on("riser")
	var run := (Layout.STAIR_U1 - Layout.STAIR_U0) / Layout.STAIR_COUNT
	for i in Layout.STAIR_COUNT:
		var u0 := Layout.STAIR_U0 + i * run
		var u1 := u0 + run * Layout.TREAD
		var u2 := u0 + run
		_strip(tread, u0, u1)
		_strip(riser, u1, u2)
		_strip(_kit.on("trim"), u0, u0 + 0.05, 0.006)
		# A stepped kerb of dressed blocks on both sides.
		for s: float in [-1.0, 1.0]:
			var u := (u0 + u2) * 0.5
			var v := Layout.stair_centre(u) + s * (Layout.STAIR_HALF + 0.08)
			var top := Layout.stair_height(u2 - 0.001) + 0.08
			var bottom := 0.05
			var turn := atan2(Layout.stair_centre(u2) - Layout.stair_centre(u0), run)
			var axes := _bridge_basis().rotated(Vector3.UP, -turn)
			var long := run / cos(turn) * 1.06
			_kit.on("kerb").box(_uv(u, v, (top + bottom) * 0.5), Vector3(long, top - bottom, 0.18), axes, 0.0, 0.30)
			_kit.on("trim").box(_uv(u, v, top + 0.03), Vector3(long, 0.08, 0.24), axes, 0.02)
	# Threshold slab joining the last step to the terrace paving.
	var slab := T + 0.008
	tread.face([_uv(Layout.STAIR_U1, -1.32, slab), _uv(Layout.STAIR_U1, 1.32, slab),
		_uv(8.45, 1.32, slab), _uv(8.45, -1.32, slab)], Vector3.UP)


## One flat cross-slice of the steps, on the same line the wizard walks.
func _strip(brush: Brush, u0: float, u1: float, lift := 0.0) -> void:
	var a := Layout.stair_centre(u0)
	var b := Layout.stair_centre(u1)
	var h := Layout.STAIR_HALF
	var y0 := Layout.stair_height(u0) + lift
	var y1 := Layout.stair_height(u1) + lift
	brush.face([_uv(u0, a - h, y0), _uv(u1, b - h, y1), _uv(u1, b + h, y1), _uv(u0, a + h, y0)], Vector3.UP)


# --- Bridge ------------------------------------------------------------------

func _build_bridge() -> void:
	_model("Bridge", BRIDGE_MODEL, Transform3D(Basis(Vector3.UP, PI * 0.25), Vector3.ZERO))
	var axes := _bridge_basis()
	var mid_v := (Layout.DECK_HALF + Layout.PARAPET_OUT) * 0.5
	# The model's lanterns: three upstream, two downstream, as (u, side).
	var posts := [Vector2(-3.55, -1), Vector2(-1.25, -1), Vector2(1.25, -1), Vector2(-2.95, 1), Vector2(2.95, 1)]
	for k in posts.size():
		var u: float = posts[k].x
		var v: float = (mid_v + 0.04) * posts[k].y
		var top := Layout.bridge_height(u) + 0.46
		# Hung just off the glass, over the deck and clear of the lantern's own base.
		var flame: Vector3 = _uv(u, v, top + 0.31) - axes.z * posts[k].y * 0.30
		var post := _uv(u, v, 0.0)
		lantern_posts.append(Vector2(post.x, post.z))
		var light := _lamp(flame, 2.3, 4.4, k == 1)
		light.name = "BridgeLantern%d" % k
		lantern_lights.append(light)
		_flames.append({"light": light, "energy": 2.3, "phase": k * 1.7})


func _model(title: String, path: String, at: Transform3D) -> void:
	var node := GlbLoader.load_scene(path)
	node.name = title
	node.transform = at
	add_child(node)
	GlbLoader.apply_diorama_materials(node, reveal_materials)


# --- River -------------------------------------------------------------------

func _build_river() -> void:
	var upper_splash := _water_paint(_foot(Layout.FALL_UPPER_U, Layout.FALL_UPPER_V))
	# Splash rings belong to one basin each, so none spread behind a dam.
	_basin("UpperBasin", _water_paint(NO_SPLASH), Layout.UPPER_WATER_Y, Layout.RIVER_V0 - 0.6, Layout.FALL_UPPER_V - 0.3,
		Layout.WEST_BANK, Layout.EAST_BANK, 0.45, 0.45)
	_basin("MainBasin", upper_splash, Layout.MAIN_WATER_Y, Layout.FALL_UPPER_V - 0.1, Layout.FALL_LOWER_V - 0.3,
		Layout.WEST_BANK, Layout.EAST_BANK, 0.45, 0.45)
	_basin("MainLobe", upper_splash, Layout.MAIN_WATER_Y, Layout.FALL_LOWER_V - 0.3, Layout.MAIN_V1 + 0.3,
		Layout.WEST_BANK, Layout.DIVIDE_WEST, 0.45, 0.35)
	_basin("PlungePool", _water_paint(_foot(Layout.FALL_LOWER_U, Layout.FALL_LOWER_V)), Layout.POOL_WATER_Y, Layout.FALL_LOWER_V - 0.1, Layout.POOL_V1 + 0.3,
		Layout.DIVIDE_EAST, Layout.POOL_EAST, 0.35, 0.45)

	# Dams the falls pour over, and the ridge between the main basin and the pool.
	_dam(-2.45, 3.2, Layout.FALL_UPPER_V - 0.31, 0.30, Layout.FALL_UPPER_U, Layout.UPPER_WATER_Y - 0.12, 0.06, -2.7)
	_dam(-0.15, 3.5, 2.34, 0.32, Layout.FALL_LOWER_U, Layout.MAIN_WATER_Y - 0.12, -1.22, -3.6)
	var v := 2.75
	while v < 7.9:
		var u := (Layout.bank(Layout.DIVIDE_WEST, v) + Layout.bank(Layout.DIVIDE_EAST, v)) * 0.5
		var wide := (Layout.bank(Layout.DIVIDE_EAST, v) - Layout.bank(Layout.DIVIDE_WEST, v)) * 0.5
		# Barely awash beside the fall, which would otherwise hide behind them.
		var top := (-1.48 if v < 4.9 else -1.24) + _rng.randf_range(-0.10, 0.16) * (0.5 if v < 4.9 else 1.0)
		_boulder(_uv(u, v, 0.0), Vector2(wide + 0.06, 0.36), top, -3.6, "rock_%d" % _rng.randi_range(0, 2))
		v += 0.62
	# Boulders standing in the stream.
	for b: Array in [[-1.0, -6.4, 0.36, -0.02], [1.9, -5.9, 0.42, 0.08], [0.3, -7.6, 0.34, -0.08],
			[-1.1, 1.9, 0.38, -1.30], [-0.9, 5.4, 0.36, -1.36], [-2.55, 3.4, 0.30, -1.38], [-1.35, 3.62, 0.24, -1.44],
			[1.1, 6.4, 0.32, -2.16], [2.45, 3.9, 0.30, -2.12]]:
		_boulder(_uv(b[0], b[1], 0.0), Vector2(b[2], b[2] * 0.85), b[3], b[3] - 1.6, "rock_%d" % _rng.randi_range(0, 2))

	_waterfall("UpperFall", Layout.FALL_UPPER_U, Layout.FALL_UPPER_V, Layout.UPPER_WATER_Y, Layout.MAIN_WATER_Y)
	_waterfall("LowerFall", Layout.FALL_LOWER_U, Layout.FALL_LOWER_V, Layout.MAIN_WATER_Y, Layout.POOL_WATER_Y)
	_build_drops()


func _water_paint(splash: Vector2) -> Material:
	var paint := _flow_paint(WATER_SHADER, Pal.WATER_1, 0.35)
	if paint is ShaderMaterial:
		paint.set_shader_parameter("splash_pos_a", splash)
		paint.set_shader_parameter("splash_pos_b", NO_SPLASH)
		paint.set_shader_parameter("lantern_pos", lantern_posts)
	return paint


## Where a fall lands, in world XZ.
static func _foot(across: Vector2, lip: float) -> Vector2:
	var p := _uv((across.x + across.y) * 0.5, lip + 0.34, 0.0)
	return Vector2(p.x, p.z)


## A flowing-water material, or flat colour while its shader is missing.
func _flow_paint(path: String, fallback: Color, glow: float) -> Material:
	var shader := Pal.load_shader(path)
	if shader != null:
		var m := ShaderMaterial.new()
		m.shader = shader
		m.set_shader_parameter("reveal", 0.0)
		m.set_shader_parameter("clock", 0.0)
		reveal_materials.append(m)
		return m
	var s := StandardMaterial3D.new()
	s.albedo_color = fallback
	s.roughness = 0.25
	s.cull_mode = BaseMaterial3D.CULL_DISABLED
	s.emission_enabled = true
	s.emission = fallback
	s.emission_energy_multiplier = glow
	return s


func _water_node(title: String, brush: Brush, paint: Material) -> void:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = brush.mesh()
	node.material_override = paint
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(node)


## Level water between two banks, run in under the rocks on either side.
func _basin(title: String, paint: Material, y: float, v0: float, v1: float,
		west: Array, east: Array, over_west: float, over_east: float) -> void:
	var brush := Brush.new()
	var rows := maxi(2, roundi((v1 - v0) / 0.6))
	const COLS := 8
	for r in rows:
		var a := lerpf(v0, v1, float(r) / rows)
		var b := lerpf(v0, v1, float(r + 1) / rows)
		var a0 := Layout.bank(west, a) - over_west
		var a1 := Layout.bank(east, a) + over_east
		var b0 := Layout.bank(west, b) - over_west
		var b1 := Layout.bank(east, b) + over_east
		for c in COLS:
			var s := float(c) / COLS
			var t := float(c + 1) / COLS
			var corners := [Vector2(lerpf(a0, a1, s), a), Vector2(lerpf(a0, a1, t), a),
				Vector2(lerpf(b0, b1, t), b), Vector2(lerpf(b0, b1, s), b)]
			var points := PackedVector3Array()
			var uvs := PackedVector2Array()
			for p: Vector2 in corners:
				points.append(_uv(p.x, p.y, y))
				uvs.append(p * TEX)
			brush.face_uv(points, uvs, Vector3.UP)
	_water_node(title, brush, paint)


## A row of blocks across the river, low where the water pours through.
func _dam(u0: float, u1: float, v: float, half_v: float, chute: Vector2, low: float, high: float, bottom: float) -> void:
	var count := roundi((u1 - u0) / 0.5)
	var half := (u1 - u0) / count * 0.5
	for i in count:
		var u := u0 + half * (2 * i + 1)
		var open := u > chute.x - 0.05 and u < chute.y + 0.05
		var top := low - _rng.randf_range(0.0, 0.05) if open else high + _rng.randf_range(0.0, 0.26)
		_boulder(_uv(u, v, 0.0), Vector2(half * 1.12, half_v), top, bottom, "rock_%d" % _rng.randi_range(0, 2))


## A curved sheet over a dam, in slightly uneven ribs, with foam where it lands.
## UV.x runs across it and UV.y from lip to foot.
func _waterfall(title: String, across: Vector2, lip: float, top: float, foot: float) -> void:
	var paint := _flow_paint(FALL_SHADER, Pal.WATER_3, 0.8)
	var brush := Brush.new()
	const RIBS := 10
	# (distance past the lip, share of the drop)
	var curve := [Vector2(-0.42, -0.015), Vector2(-0.10, 0.0), Vector2(0.06, 0.07), Vector2(0.16, 0.25),
		Vector2(0.23, 0.55), Vector2(0.28, 1.03)]
	var length := 0.0
	var lengths := [0.0]
	for i in range(1, curve.size()):
		length += Vector2(curve[i].x - curve[i - 1].x, (curve[i].y - curve[i - 1].y) * (top - foot)).length()
		lengths.append(length)
	for r in RIBS:
		for i in range(1, curve.size()):
			var points := PackedVector3Array()
			var uvs := PackedVector2Array()
			for c: Vector2i in [Vector2i(r, i - 1), Vector2i(r + 1, i - 1), Vector2i(r + 1, i), Vector2i(r, i)]:
				var s := float(c.x) / RIBS
				var bulge := 0.05 * sin(c.x * 2.4) * float(c.y > 1) + 0.10 * sin(s * PI) * float(c.y > 2)
				points.append(_uv(lerpf(across.x, across.y, s), lip + curve[c.y].x + bulge,
					lerpf(top, foot, curve[c.y].y) + 0.015))
				uvs.append(Vector2(s, lengths[c.y] / length))
			brush.face_uv(points, uvs, _uv(0.0, 1.0, 0.6))
	_water_node(title, brush, paint)

	var middle := (across.x + across.y) * 0.5
	var reach := (across.y - across.x) * 0.5
	var land := lip + 0.34
	# Foam boils along the foot, thickest in the middle.
	for i in 17:
		var t := (i + 0.5) / 17.0 * 2.0 - 1.0
		var size := _rng.randf_range(0.07, 0.15) * (1.15 - 0.4 * absf(t))
		_boulder(_uv(middle + t * reach * 1.08, land + _rng.randf_range(-0.06, 0.14), 0.0), Vector2(size, size * 0.8),
			foot + size * _rng.randf_range(0.7, 1.5), foot - 0.1, "foam_blue", "foam")
	# Broken rings spreading downstream.
	for k in 3:
		var r := Vector2(reach * (0.95 + 0.27 * k), 0.34 + 0.30 * k)
		var width := 0.075 - 0.015 * k
		for i in 22:
			if _rng.randf() < 0.14 + 0.16 * k:
				continue
			var a := lerpf(-0.12, PI + 0.12, i / 22.0)
			var b := lerpf(-0.12, PI + 0.12, (i + 0.86) / 22.0)
			var arc := PackedVector3Array()
			for q: Vector2 in [Vector2(a, 0), Vector2(b, 0), Vector2(b, width), Vector2(a, width)]:
				arc.append(_uv(middle + cos(q.x) * (r.x + q.y), land + sin(q.x) * (r.y + q.y), foot + 0.03))
			_kit.on("foam" if k == 0 else "foam_blue").face(arc, Vector3.UP)
	_cool_lamp(_uv(middle, land + 0.5, foot + 0.7), 1.5, 3.4)
	_falls.append({"middle": middle, "reach": reach, "land": land, "foot": foot})


## Spray thrown up where each fall lands.
func _build_drops() -> void:
	_drop_paint = StandardMaterial3D.new()
	_drop_paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_drop_paint.albedo_color = Pal.FOAM
	var cube := BoxMesh.new()
	cube.size = Vector3.ONE * 0.055
	cube.material = _drop_paint
	_drops = MultiMesh.new()
	_drops.transform_format = MultiMesh.TRANSFORM_3D
	_drops.mesh = cube
	_drops.instance_count = DROPS
	var node := MultiMeshInstance3D.new()
	node.name = "Spray"
	node.multimesh = _drops
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.custom_aabb = AABB(Vector3(-6, -3, -6), Vector3(12, 5, 12))
	add_child(node)


func _step_drops() -> void:
	for i in DROPS:
		var f := _falls[i % _falls.size()]
		var life := _clock * (1.15 + 0.5 * _noise(i, 1)) + _noise(i, 2)
		var t := fmod(life, 1.0)
		var turn := int(life) * 7 + i
		var u: float = f.middle + (_noise(turn, 3) * 2.0 - 1.0) * f.reach
		var hop := 0.20 + 0.42 * _noise(turn, 4)
		var at := _uv(u + (_noise(turn, 5) - 0.5) * 0.5 * t, f.land + 0.55 * _noise(turn, 6) * t,
			f.foot + 0.05 + 4.0 * hop * t * (1.0 - t))
		_drops.set_instance_transform(i, Transform3D(Basis.from_scale(Vector3.ONE * (1.25 - 0.7 * t)), at))


static func _noise(i: int, salt: int) -> float:
	return fposmod(sin(i * 12.9898 + salt * 78.233) * 43758.5453, 1.0)


# --- Castle ------------------------------------------------------------------

func _build_castle() -> void:
	_model("Castle", CASTLE_MODEL, Transform3D(Basis.IDENTITY, Vector3(7.0, T, -8.1)))
	castle_door_light = _lamp(Vector3(6.4, T + 0.95, -6.15), 2.4, 5.2, true)
	castle_door_light.name = "CastleDoorLight"
	# Window glow spilling onto the roofs and terrace.
	for at: Vector3 in [Vector3(6.4, T + 2.4, -6.1), Vector3(8.3, T + 1.2, -6.5)]:
		_flames.append({"light": _lamp(at, 1.0, 3.6), "energy": 1.0, "phase": at.x})
