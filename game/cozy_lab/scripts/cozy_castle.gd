extends Node3D
## Oracle's Bastion: a three floor castle the player walks through without a loading seam.
##
## Everything is built in code from the province paints. The node stays at the origin, so
## all positions here are world positions. Because floors sit above each other, every
## question about ground or walls also takes `ref_y`, the height of whoever is asking.
##
## The castle does not know the land around it. Under the north ramp and outside the walls
## height_at() answers NAN, which means "ask the terrain".
##
## It comes in two versions that share floors, stairs, rooms and everything the game asks
## about. Version A is built from the paints alone. Version B swaps the outer walls, the roof
## and the showpieces for Blender models: a bastion grown out of the mountain. Both are always
## built; set_art_version() only decides which one is seen and bumped into.

const Mats := preload("res://province/scripts/province_materials.gd")
const Models := preload("res://diorama/scripts/glb_loader.gd")
const MODEL_FILE := "res://cozy_lab/assets/models_v2/%s_v2.glb"
const MODELS: Array[String] = ["castle_mountain_envelope", "castle_rock_interior", "castle_cliff_turret",
	"castle_balcony_overhang", "castle_chandelier", "castle_bookshelf", "castle_scrying_orb", "castle_banner",
	"oracle_scholar"]

# Shape of the building

const FOOT := Rect2(8.0, -28.0, 20.0, 16.0)
const WALL := 0.6
const F1 := 2.0
const F2 := 6.2
const F3 := 10.4
const ROOF := 14.8
const SPIRE_TOP := 19.5
const FLOOR_Y: Array[float] = [0.0, F1, F2, F3]
const CEILING_Y: Array[float] = [0.0, F2, F3, ROOF]
const SLAB := 0.3
const STUB := 1.1                     ## the part of a wall that stays when it is cut away

const FLOOR_LABELS: Array[String] = ["",
	"Bastion · Ground Floor — Grand Hall & Barracks",
	"Bastion · 2nd Floor — Grand Arcane Library",
	"Bastion · 3rd Floor — Oracle Sanctum & Vault"]

## Both spiral stairs turn once. A 60 degree sector facing the door is flat and serves as
## the landing of both floors; the climb fills the rest of the circle.
const STAIR_IN := 0.45
const STAIR_OUT := 2.25
const DRUM_OUT := 2.45
const LANDING := PI / 6.0
const STEPS := 21
const STAIRS: Array[Dictionary] = [
	{"x": 11.0, "z": -15.0, "door": 0.0, "low": F1, "high": F2, "floor": 1},
	{"x": 25.0, "z": -25.0, "door": PI, "low": F2, "high": F3, "floor": 2},
]

const RAMP_X := 18.0
const RAMP_HALF := 1.5
const RAMP_CLEAR := 1.2               ## half the width between the parapets
const RAMP_TOP_Z := -28.0
const RAMP_FOOT_Z := -33.5
const RAMP_FOOT_Y := 3.0
const RAMP_DECK := 0.35
const RAMP_REACH := 0.75              ## how far below the deck still counts as on it

const BALCONY := Rect2(8.0, -15.0, 8.2, 3.0)
const VAULT := Rect2(9.0, -27.2, 6.0, 5.2)
const SECRET := Rect2(23.4, -16.8, 4.0, 4.2)
const DAIS := Vector3(18.0, F3, -20.0)

# Where version B stands

const MOUNTAIN := Vector3(18.0, 2.0, -20.0)
const CLIFF_TURRET := Vector3(6.88, 1.0, -28.46)
const OVERHANG := Vector3(20.86, 10.4, -11.39)
const PORTAL := Vector2(3.6, 3.4)     ## clear width and height of its five gates
## The feet of the crags that reach into the rooms: the floors they stand on, then the corners.
const CRAGS: Array[Array] = [
	[[1, 2, 3], 8.3, -27.7, 9.35, -25.92], [[1, 2, 3], 9.35, -27.7, 10.6, -26.75],
	[[1, 2, 3], 8.3, -23.35, 9.3, -21.15], [[1, 2, 3], 8.3, -19.2, 9.3, -17.85],
	[[1, 2, 3], 13.8, -27.7, 15.2, -26.75], [[1, 2, 3], 19.8, -13.3, 21.1, -12.3],
	[[1, 2, 3], 23.9, -13.3, 25.35, -12.3],
	[[1], 26.65, -15.7, 27.7, -13.35], [[1], 26.6, -13.35, 27.7, -12.3],
	[[2, 3], 26.7, -22.2, 27.7, -20.85], [[2, 3], 26.75, -19.15, 27.7, -17.9],
	[[2, 3], 26.77, -15.9, 27.7, -14.45], [[2, 3], 26.75, -13.5, 27.7, -12.3],
]
## The foot of the mountain outside the walls, clear of the gates and the south warden's round.
const CLIFFS: Array[Rect2] = [
	Rect2(5.6, -28.5, 2.4, 17.7),
	Rect2(7.9, -12.0, 4.5, 1.2), Rect2(12.4, -12.0, 0.8, 0.45), Rect2(16.8, -12.0, 0.8, 0.4),
	Rect2(17.6, -12.0, 1.0, 1.2), Rect2(18.9, -12.0, 9.1, 1.7),
	Rect2(28.0, -30.0, 2.6, 9.4), Rect2(28.0, -20.6, 0.45, 0.75), Rect2(28.0, -16.15, 0.45, 0.95),
	Rect2(28.0, -15.2, 2.6, 4.8),
	Rect2(7.5, -30.6, 7.9, 2.6), Rect2(15.4, -28.45, 0.75, 0.45), Rect2(19.85, -28.45, 2.15, 0.45),
	Rect2(22.0, -30.6, 8.0, 2.6),
]

# Bodies

const STEP_REACH := 0.6               ## a surface further off than this is another floor
const BODY_LOW := 0.35
const BODY_HIGH := 1.5
const CELL := 2.0
const CELL_MARGIN := 0.7
const SOLID_LAYER := 1

# Light

const MAX_LIGHTS := 4
const LIGHT_FAR := 34.0               ## beyond this the pool goes dark
const LIGHT_FADE := 3.5
const EMBER := Color(1.0, 0.62, 0.28)
const CYAN := Color(0.45, 0.92, 1.0)

const BOOK_COLORS: Array[Color] = [Color("7a2230"), Color("2c3f7d"), Color("2f6a4a"), Color("a9792e"),
	Color("5b2f7c"), Color("8c4a26"), Color("2b6a78"), Color("b9a37a"), Color("44264f"), Color("93313f")]
const INDIGO := Color("33308c")
const CRIMSON := Color("8f1f33")
const GOLD := Color("dca63c")
const CREAM := Color("e2d2a8")
const LEATHER := Color("7b4527")
const STEEL := Color("a9b2c4")

const LORE: Array[Dictionary] = [
	{"id": "lore_charter", "floor": 1, "pos": Vector3(14.6, F1 + 1.2, -19.2), "speaker": "Lore Lectern",
		"title": "Charter of the Astral Oracles",
		"body": "Seven scholars, blindfolded by starlight, saw the valley unravel into glowing glyphs and did not flee. Here we chart each fissure and keep the world coherent. Peaceful travelers are welcome in this hall."},
	{"id": "lore_oath", "floor": 1, "pos": Vector3(11.2, F1 + 1.5, -17.75), "speaker": "Barracks Plaque",
		"title": "Oath of the Vigilant Wardens",
		"body": "No king commands us, no bandit buys us. We serve the Oracles alone. Let the pilgrim pass. Warn the curious. Draw steel only against those who strike us or steal what is sealed."},
	{"id": "lore_codex", "floor": 2, "pos": Vector3(15.8, F2 + 1.1, -19.4), "speaker": "Library Tome",
		"title": "Codex of the 1.44 Megabyte Seal",
		"body": "The whole valley is written on one small square seal: 1,474,560 marks, and not one to spare. For every star the Hacker adds, a tree or a memory must be erased."},
	{"id": "lore_forbidden", "floor": 2, "pos": Vector3(25.4, F2 + 1.1, -20.6), "speaker": "Study Tome",
		"title": "On Forbidden Spells & Outsiders",
		"body": "Wizards come for relics, goblins for whatever shines, and the Hacker for the margins of our books. Overwrite, Interrupt, Escalate: these are not curses. They are instructions. One shelf here is not a shelf."},
	{"id": "lore_warning", "floor": 3, "pos": Vector3(20.4, F3 + 1.4, -18.9), "speaker": "High Oracle Ysolde",
		"title": "The High Oracle's Warning",
		"body": "The orb does not show the future, little wizard. It shows what lies underneath. Each crystal you drain thins the page, and something beneath has begun to read us back."},
	{"id": "lore_vault", "floor": 3, "pos": Vector3(15.4, F3 + 1.4, -20.6), "speaker": "Oracle Corvin",
		"title": "Why the Hacker Seeks the Vault",
		"body": "Behind that rope sleep the Astral Ward Grimoire and the Sector-Zero Astrolabe. He cannot cross our wards, so he whispers to looters instead. Open those chests and you do his work for him."},
]

const CHESTS: Array[Dictionary] = [
	{"id": "castle_f1_common", "pos": Vector3(25.8, F1, -13.6), "floor": 1, "tier": "common",
		"protected": false, "yaw": 0.0, "label": "Cloister Supply Chest"},
	{"id": "castle_f2_library", "pos": Vector3(9.8, F2, -25.7), "floor": 2, "tier": "rare",
		"protected": false, "yaw": PI / 2.0, "label": "Archivist's Chest"},
	{"id": "castle_f2_secret", "pos": Vector3(26.4, F2, -14.8), "floor": 2, "tier": "epic",
		"protected": false, "yaw": -PI / 2.0, "label": "Hidden Vault Coffer"},
	{"id": "castle_f3_reliquary", "pos": Vector3(10.4, F3, -26.0), "floor": 3, "tier": "epic",
		"protected": true, "yaw": 0.0, "label": "Astral Ward Reliquary"},
	{"id": "castle_f3_astrolabe", "pos": Vector3(13.4, F3, -26.0), "floor": 3, "tier": "legendary",
		"protected": true, "yaw": 0.0, "label": "Sector-Zero Reliquary"},
]

const CRYSTALS: Array[Dictionary] = [
	{"id": "castle_f2_aetherite", "pos": Vector3(26.4, F2, -18.3), "floor": 2, "tier": "aetherite"},
	{"id": "castle_f3_voidglass", "pos": Vector3(25.8, F3, -19.6), "floor": 3, "tier": "voidglass"},
	{"id": "castle_f3_astral_heart", "pos": Vector3(18.0, F3, -26.2), "floor": 3, "tier": "astral_heart"},
]

## Rounds of the five wardens. The first stop is the post.
const BEATS: Array[Dictionary] = [
	{"id": "south_gate", "name": "Warden Aldric", "floor": 0, "elite": false, "route": [
		Vector3(12.2, F1, -10.4), Vector3(18.2, F1, -10.4)]},
	{"id": "grand_hall", "name": "Warden Maren", "floor": 1, "elite": false, "route": [
		Vector3(15.2, F1, -17.6), Vector3(18.2, F1, -18.0), Vector3(18.0, F1, -21.6), Vector3(14.0, F1, -21.6),
		Vector3(14.0, F1, -24.8), Vector3(11.0, F1, -24.8), Vector3(11.0, F1, -18.8), Vector3(13.8, F1, -18.7)]},
	{"id": "library", "name": "Warden Osric", "floor": 2, "elite": false, "route": [
		Vector3(18.4, F2, -15.6), Vector3(18.2, F2, -20.5), Vector3(18.0, F2, -25.6), Vector3(14.15, F2, -25.6),
		Vector3(14.15, F2, -20.4), Vector3(14.2, F2, -16.8)]},
	{"id": "vault_west", "name": "Vault Warden Sigrun", "floor": 3, "elite": true, "route": [
		Vector3(12.0, F3, -20.6), Vector3(12.0, F3, -24.0), Vector3(10.6, F3, -24.0), Vector3(13.4, F3, -24.0),
		Vector3(12.0, F3, -24.0)]},
	{"id": "sanctum", "name": "Vault Warden Thane", "floor": 3, "elite": true, "route": [
		Vector3(18.0, F3, -17.2), Vector3(22.6, F3, -18.6), Vector3(22.1, F3, -23.0), Vector3(18.0, F3, -23.0),
		Vector3(22.1, F3, -23.0), Vector3(22.6, F3, -18.6)]},
]


## Triangles of one paint, gathered so that a whole wing is a single draw.
class Batch:
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()

	## Corners run anticlockwise as seen from outside.
	func face(a: Vector3, b: Vector3, c: Vector3, d: Vector3, na: Vector3, nb: Vector3, nc: Vector3, nd: Vector3,
			ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2, color: Color) -> void:
		var at := verts.size()
		verts.append_array([a, b, c, d])
		normals.append_array([na, nb, nc, nd])
		uvs.append_array([ua, ub, uc, ud])
		colors.append_array([color, color, color, color])
		indices.append_array([at, at + 2, at + 1, at, at + 3, at + 2])

	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, color := Color.WHITE) -> void:
		var n := (b - a).cross(c - a)
		if n.length_squared() < 1e-12:
			n = (c - a).cross(d - a)
			if n.length_squared() < 1e-12:
				return
		n = n.normalized()
		face(a, b, c, d, n, n, n, n, flat(a, n), flat(b, n), flat(c, n), flat(d, n), color)

	## The paints repeat every two metres.
	static func flat(p: Vector3, n: Vector3) -> Vector2:
		var f := n.abs()
		if f.y >= maxf(f.x, f.z):
			return Vector2(p.x, p.z) * 0.5
		return Vector2(p.z if f.x > f.z else p.x, -p.y) * 0.5

	func box(xf: Transform3D, size: Vector3, color := Color.WHITE) -> void:
		var x := xf.basis.x * size.x * 0.5
		var y := xf.basis.y * size.y * 0.5
		var z := xf.basis.z * size.z * 0.5
		for side: Array in [[x, y, z], [-x, z, y], [y, z, x], [-y, x, z], [z, x, y], [-z, y, x]]:
			var c: Vector3 = xf.origin + side[0]
			var u: Vector3 = side[1]
			var v: Vector3 = side[2]
			quad(c - u - v, c + u - v, c + u + v, c - u + v, color)

	## An upright box between two corners.
	func block(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, color := Color.WHITE) -> void:
		var low := Vector3(minf(x0, x1), minf(y0, y1), minf(z0, z1))
		var high := Vector3(maxf(x0, x1), maxf(y0, y1), maxf(z0, z1))
		box(Transform3D(Basis.IDENTITY, (low + high) * 0.5), high - low, color)

	## A straight bar from one point to another.
	func bar(from: Vector3, to: Vector3, thick: float, color := Color.WHITE) -> void:
		var along := to - from
		if along.length() < 0.001:
			return
		var up := Vector3.UP if absf(along.normalized().y) < 0.95 else Vector3.RIGHT
		box(Transform3D(Basis.looking_at(along, up), (from + to) * 0.5), Vector3(thick, thick, along.length()), color)

	## Turns a profile of (radius, height) pairs, listed bottom to top, around the upright axis.
	func lathe(xf: Transform3D, profile: Array, segments: int, color := Color.WHITE) -> void:
		for i in profile.size() - 1:
			var low: Vector2 = profile[i]
			var high: Vector2 = profile[i + 1]
			var out := Vector2(high.y - low.y, low.x - high.x)
			if out.length_squared() < 1e-10:
				continue
			out = out.normalized()
			for j in segments:
				var a := TAU * j / segments
				var b := TAU * (j + 1) / segments
				var da := Vector3(cos(a), 0.0, sin(a))
				var db := Vector3(cos(b), 0.0, sin(b))
				var na := (xf.basis * (da * out.x + Vector3.UP * out.y)).normalized()
				var nb := (xf.basis * (db * out.x + Vector3.UP * out.y)).normalized()
				var ring := maxf(low.x, high.x) * 0.5
				var run := low.distance_to(high) * 0.5
				face(xf * (db * low.x + Vector3.UP * low.y), xf * (da * low.x + Vector3.UP * low.y),
						xf * (da * high.x + Vector3.UP * high.y), xf * (db * high.x + Vector3.UP * high.y),
						nb, na, na, nb, Vector2(b * ring, run), Vector2(a * ring, run),
						Vector2(a * ring, 0.0), Vector2(b * ring, 0.0), color)

	func ball(at: Vector3, radius: float, color := Color.WHITE, segments := 12, stretch := 1.0) -> void:
		var profile: Array[Vector2] = []
		var rings := maxi(segments / 2, 4)
		for i in rings + 1:
			var a := -PI / 2.0 + PI * i / rings
			profile.append(Vector2(maxf(cos(a) * radius, 0.0), sin(a) * radius * stretch))
		lathe(Transform3D(Basis.IDENTITY, at), profile, segments, color)

	## A hoop around the local upright axis.
	func hoop(xf: Transform3D, radius: float, thick: float, segments: int, color := Color.WHITE) -> void:
		var profile: Array[Vector2] = []
		for i in 7:
			var a := -PI / 2.0 + TAU * i / 6.0
			profile.append(Vector2(radius + cos(a) * thick, sin(a) * thick))
		lathe(xf, profile, segments, color)

	func triangles() -> int:
		return indices.size() / 3

	func to_mesh() -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = verts
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = colors
		arrays[Mesh.ARRAY_INDEX] = indices
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		return mesh


## Something to bump into: a box that may be turned, an upright cylinder, or the wall of a
## stair drum with its door left open.
class Solid:
	enum Shape { BOX, ROUND, DRUM }
	var shape := Shape.BOX
	var at := Vector2.ZERO
	var half := Vector2.ZERO
	var yaw := 0.0
	var radius := 0.0
	var inner := 0.0
	var door := 0.0
	var low := 0.0
	var high := 0.0
	var opaque := true               ## stops a camera too
	var art := ""                    ## the only version it stands in, if not both

	func reach() -> float:
		return half.length() if shape == Shape.BOX else radius

	func touches(x: float, z: float, body: float) -> bool:
		var off := Vector2(x, z) - at
		if shape == Shape.BOX:
			if yaw != 0.0:
				off = off.rotated(yaw)
			return (off.abs() - half).max(Vector2.ZERO).length() < body
		if shape == Shape.ROUND:
			return off.length() < radius + body
		var thick := (radius - inner) * 0.5
		var mid := inner + thick
		if absf(angle_difference(door, off.angle())) >= LANDING:
			return absf(off.length() - mid) < thick + body
		for side: float in [-LANDING, LANDING]:
			if off.distance_to(Vector2.from_angle(door + side) * mid) < thick + body:
				return true
		return false


# State

var _parts := {}                      ## name -> Node3D
var _batches := {}                    ## name -> {paint name -> Batch}
var _paints := {}
var _reveal_paints: Array[ShaderMaterial] = []
var _books := {}                      ## part name -> [Array of Transform3D, Array of Color]
var _solids: Array[Solid] = []
var _grids := {"A": {}, "B": {}}      ## version -> {Vector2i -> Array of Solid}
var _grid: Dictionary = _grids.B      ## the one in use
var _lamps: Array[Dictionary] = []    ## pos, floor, color, energy, range, art
var _lights: Array[OmniLight3D] = []
var _light_lamp: Array[int] = []
var _light_timer := 0.0
var _rings: Array[Node3D] = []
var _orb: Node3D
var _oracles: Array[Node3D] = []
var _markers: Array[Node3D] = []
var _rng := RandomNumberGenerator.new()
var _clock := 0.0
var _reveal := 0.0
var _triangles := {"": 0, "A": 0, "B": 0}
var _book_count := {"": 0, "A": 0, "B": 0}
var _colliders := {"": 0, "A": 0, "B": 0}
var _built := false

# The two versions

var _art := ""                        ## what is being built belongs to "A", to "B" or to both
var _use_v2 := true
var _v2_loaded := false
var _owned := {"A": [], "B": []}      ## version -> nodes shown only there
var _bodies := {"A": [], "B": []}     ## version -> bodies that are solid only there
var _whole := {}                      ## name of a part made for one version -> that version
var _models := {}                     ## file name -> Node3D to copy
var _astrolabe: Array[Node3D] = []
var _scholars: Array[Node3D] = []


func _init() -> void:
	name = "CozyCastle"


func setup() -> void:
	if _built:
		return
	_built = true
	_rng.seed = 144
	_make_paints()
	for i in range(1, 4):
		var holder := Node3D.new()
		holder.name = "Floor%d" % i
		add_child(holder)
		_parts["Floor%d" % i] = holder
		for piece in ["Base", "Tall", "Ceiling", "WallN", "WallE", "WallS", "WallW"]:
			_new_part("%d/%s" % [i, piece], holder)
	_new_part("Roof", self)
	_new_part("Ramp", self)
	_build_shell()
	_build_stairs()
	_build_ground_floor()
	_build_library()
	_build_sanctum()
	_build_roof()
	_build_ramp()
	_v2_loaded = _load_models()
	if _v2_loaded:
		_build_v2()
	_build_traces()
	_build_markers()
	_commit()
	_build_bodies()
	_build_lights()
	set_art_version(_use_v2)
	set_reveal(0.0)
	update_cutaway(Vector3(INF, 0.0, INF), true)


# The two versions

## Shows version B, the bastion in the mountain, or version A, the castle built in code. May
## be called at any time. Without its models there is no version B, and A stays.
func set_art_version(use_v2: bool) -> void:
	_use_v2 = use_v2 and (_v2_loaded or not _built)
	var active := _version()
	for art: String in _owned:
		for node: Node3D in _owned[art]:
			node.visible = art == active
		for body: StaticBody3D in _bodies[art]:
			body.collision_layer = SOLID_LAYER if art == active else 0
	_grid = _grids[active]
	_light_timer = 0.0


func get_art_version() -> bool:
	return _use_v2


func _version() -> String:
	return "B" if _use_v2 else "A"


# The questions the rest of the game asks

func contains_xz(x: float, z: float) -> bool:
	return _in_foot(x, z) or _in_ramp(x, z)


func height_at(x: float, z: float, ref_y: float) -> float:
	if not _in_foot(x, z):
		if _in_ramp(x, z) and ref_y >= _ramp_y(z) - RAMP_REACH:
			return _ramp_y(z)
		return NAN
	# The highest floor that can be stepped onto, or the lowest there is.
	var best := NAN
	for y in _surfaces(x, z):
		if is_nan(best) or y <= ref_y + STEP_REACH:
			best = y
	return best


## True under the ramp too: there the terrain carries the walker, not the castle.
func is_walkable_at(x: float, z: float, ref_y: float) -> bool:
	if not contains_xz(x, z):
		return false
	var y := height_at(x, z, ref_y)
	if is_nan(y):
		return not _under_ramp_blocked(x, z, 0.0, ref_y)
	return absf(y - ref_y) <= STEP_REACH


func is_blocked_at(x: float, z: float, radius: float, ref_y: float) -> bool:
	for solid: Solid in _grid.get(_cell(x, z), []):
		if solid.high > ref_y + BODY_LOW and solid.low < ref_y + BODY_HIGH and solid.touches(x, z, radius):
			return true
	if z >= RAMP_TOP_Z or z < RAMP_FOOT_Z:
		return false
	var deck := _ramp_y(z)
	if ref_y >= deck - RAMP_REACH:
		var off := absf(x - RAMP_X)
		return ref_y <= deck + 1.0 and off + radius > RAMP_CLEAR and off - radius < RAMP_HALF
	return _under_ramp_blocked(x, z, radius, ref_y)


## Whether a point lies inside stone, for cameras and bolts.
func is_solid_at(pos: Vector3) -> bool:
	for solid: Solid in _grid.get(_cell(pos.x, pos.z), []):
		if solid.opaque and pos.y > solid.low and pos.y < solid.high and solid.touches(pos.x, pos.z, 0.001):
			return true
	if _in_foot(pos.x, pos.z):
		if pos.y > ROOF and pos.y < ROOF + SLAB:
			return not BALCONY.has_point(Vector2(pos.x, pos.z))
		for y in _surfaces(pos.x, pos.z):
			if pos.y > y - SLAB and pos.y < y:
				return true
	elif _in_ramp(pos.x, pos.z):
		var over := pos.y - _ramp_y(pos.z)
		return over > -RAMP_DECK and over < (0.9 if absf(pos.x - RAMP_X) > RAMP_CLEAR else 0.0)
	return false


## How far along the line the first stone is, 0 to 1. 1 is a clear line.
func solid_hit(from: Vector3, to: Vector3) -> float:
	var count := ceili(from.distance_to(to) / 0.09)
	for i in range(1, count + 1):
		var t := float(i) / count
		if not is_solid_at(from.lerp(to, t)):
			continue
		var clear := float(i - 1) / count
		for _pass in 5:
			var mid := (clear + t) * 0.5
			if is_solid_at(from.lerp(to, mid)):
				t = mid
			else:
				clear = mid
		return clear
	return 1.0


func current_floor_for(pos: Vector3) -> int:
	if not _in_foot(pos.x, pos.z):
		return 0
	if pos.y < F2 - STEP_REACH:
		return 1
	return 2 if pos.y < F3 - STEP_REACH else 3


func get_floor_label(floor_idx: int) -> String:
	return FLOOR_LABELS[floor_idx] if floor_idx >= 0 and floor_idx < FLOOR_LABELS.size() else ""


func get_nearest_lore(pos: Vector3, max_dist := 2.5) -> Dictionary:
	var best := {}
	var nearest := max_dist
	for entry in LORE:
		var spot: Vector3 = entry.pos
		var off := Vector2(pos.x - spot.x, pos.z - spot.z).length()
		if absf(pos.y - FLOOR_Y[entry.floor]) < 1.6 and off <= nearest:
			nearest = off
			best = entry
	return best.duplicate()


func get_lore_entries() -> Array[Dictionary]:
	return LORE.duplicate(true)


func get_chest_anchors() -> Array[Dictionary]:
	return CHESTS.duplicate(true)


func get_crystal_anchors() -> Array[Dictionary]:
	return CRYSTALS.duplicate(true)


func get_guard_beats() -> Array[Dictionary]:
	return BEATS.duplicate(true)


func get_protected_zones() -> Array[Dictionary]:
	var zones: Array[Dictionary] = [{"id": "restricted_vault", "floor": 3, "rect": VAULT, "y": F3,
		"label": "Restricted Vault"}]
	return zones


func is_in_protected_zone(pos: Vector3) -> bool:
	return current_floor_for(pos) == 3 and VAULT.has_point(Vector2(pos.x, pos.z))


func get_stats() -> Dictionary:
	var shown := 0
	for light in _lights:
		shown += int(light.visible)
	var here := ["", _version()]
	return {"triangles": _tally(_triangles), "books": _tally(_book_count), "lights": _lights.size(), "lights_lit": shown,
		"lamps": _lamps.filter(func(lamp: Dictionary) -> bool: return lamp.art in here).size(),
		"solids": _solids.filter(func(solid: Solid) -> bool: return solid.art in here).size(),
		"colliders": _tally(_colliders), "meshes": _count_meshes(self),
		"floors": 3, "lore": LORE.size(), "oracles": _oracles.size(), "chests": CHESTS.size(),
		"crystals": CRYSTALS.size(), "guards": BEATS.size(), "art_version": _use_v2, "v2_loaded": _v2_loaded}


## What both versions share and what the one in use adds.
func _tally(counts: Dictionary) -> int:
	return counts[""] + counts[_version()]


func is_part_shown(part: String) -> bool:
	var node: Node3D = _parts.get(part)
	if node == null:
		return false
	while node != self:
		if not node.visible:
			return false
		node = node.get_parent() as Node3D
	return true


# Every frame

func step(dt: float, player_pos: Vector3, is_first_person: bool) -> void:
	if not _built:
		return
	_clock += dt
	update_cutaway(player_pos, is_first_person)
	_step_lights(dt, player_pos)
	if player_pos.distance_to(DAIS) > 60.0:
		return
	var flicker := 0.9 + 0.06 * sin(_clock * 9.1) + 0.05 * sin(_clock * 14.7 + 1.3)
	(_paints.flame as StandardMaterial3D).albedo_color = Color(1.7, 1.55, 1.4) * flicker
	if _reveal > 0.0:
		for paint in _reveal_paints:
			paint.set_shader_parameter("clock", _clock)
	for i in _markers.size():
		_markers[i].position.y = _markers[i].get_meta("rest") + 0.05 * sin(_clock * 1.8 + i)
		_markers[i].rotation.y = _clock * 0.9 + i
	for i in _rings.size():
		_rings[i].rotation = Vector3(0.35 * i + _clock * (0.16 + 0.07 * i), _clock * (0.30 - 0.12 * i), 0.5 * i)
	_orb.rotation.y = _clock * 0.2
	for i in _oracles.size():
		_step_oracle(_oracles[i], i, dt, player_pos)
	# The tilt of these rings is modelled, so they only need turning.
	for i in _astrolabe.size():
		_astrolabe[i].rotation = Vector3(_clock * (0.16 + 0.07 * i), _clock * (0.30 - 0.12 * i), 0.0)
	for i in _scholars.size():
		_turn_oracle(_scholars[i], dt, player_pos)
		var glow := _scholars[i].get_node("OrbGlow") as Node3D
		var rest: Vector3 = glow.get_meta("rest")
		glow.position = rest + Vector3(0.04 * sin(_clock * 0.7 + i), 0.05 * sin(_clock * 1.3 + i * 2.0), 0.0)


func _step_oracle(oracle: Node3D, i: int, dt: float, player_pos: Vector3) -> void:
	_turn_oracle(oracle, dt, player_pos)
	var breath := sin(_clock * 1.3 + i * 2.0)
	oracle.position.y = F3 + 0.03 + 0.02 * breath
	var orb := oracle.get_node("Orb") as Node3D
	orb.position = Vector3(0.30 * sin(_clock * 0.7 + i), 1.12 + 0.07 * breath, 0.52 + 0.06 * cos(_clock * 0.7 + i))


## Turns toward whoever comes close, and otherwise watches the orb.
func _turn_oracle(oracle: Node3D, dt: float, player_pos: Vector3) -> void:
	var look := DAIS - oracle.position
	var near := player_pos - oracle.position
	if absf(near.y) < 1.5 and near.length() < 4.5:
		look = near
	if Vector2(look.x, look.z).length() > 0.05:
		oracle.rotation.y = lerp_angle(oracle.rotation.y, atan2(look.x, look.z), 1.0 - exp(-3.0 * dt))


## Seen from above, the floors over the player's head, that floor's ceiling and the walls
## in front of the camera go away. In first person and from outside the castle is whole.
func update_cutaway(player_pos: Vector3, is_first_person: bool) -> void:
	var inside := current_floor_for(player_pos)
	var cut := inside > 0 and not is_first_person
	var back := Vector3.BACK
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if camera:
		back = camera.global_basis.z
	for i in range(1, 4):
		_show("Floor%d" % i, not cut or i <= inside)
		var here := cut and i == inside
		_show("%d/Ceiling" % i, not here)
		_show("%d/Tall" % i, not here)
		_show("%d/WallS" % i, not (here and back.z > 0.2))
		_show("%d/WallN" % i, not (here and back.z < -0.2))
		_show("%d/WallE" % i, not (here and back.x > 0.2))
		_show("%d/WallW" % i, not (here and back.x < -0.2))
	_show("Roof", not cut)
	if not _v2_loaded:
		return
	# The mountain goes by whole storeys. Its top storey holds the roof too, so a kerb takes
	# the place of the sanctum's walls.
	_show("EnvFloor2Rock", not cut or inside >= 2)
	for title: String in ["EnvFloor3Spire", "CliffTurret", "BalconyOverhang"]:
		_show(title, not cut)
	for i in range(1, 4):
		_show("IntRockF%d" % i, not cut or i <= inside)
	_show("Kerb", cut and inside == 3)


func set_reveal(amount: float) -> void:
	_reveal = clampf(amount, 0.0, 1.0)
	for paint in _reveal_paints:
		paint.set_shader_parameter("reveal", _reveal * 0.35)
	if _paints.has("trace"):
		(_paints.trace as StandardMaterial3D).albedo_color = Color(0.25, 1.5, 0.65, _reveal * 0.85)
	for part in ["Traces2", "Traces3"]:
		if _parts.has(part):
			_show(part, _reveal > 0.01)


func _show(part: String, shown: bool) -> void:
	var node: Node3D = _parts[part]
	if node.visible != shown:
		node.visible = shown


# Heights

func _in_foot(x: float, z: float) -> bool:
	return x >= FOOT.position.x and x <= FOOT.end.x and z >= FOOT.position.y and z <= FOOT.end.y


func _in_ramp(x: float, z: float) -> bool:
	return absf(x - RAMP_X) <= RAMP_HALF and z < RAMP_TOP_Z and z >= RAMP_FOOT_Z


func _ramp_y(z: float) -> float:
	return remap(z, RAMP_TOP_Z, RAMP_FOOT_Z, F2, RAMP_FOOT_Y)


func _under_ramp_blocked(x: float, z: float, radius: float, ref_y: float) -> bool:
	return absf(x - RAMP_X) - radius < RAMP_HALF and _ramp_y(z) - RAMP_DECK - ref_y < BODY_HIGH


## Every surface over a spot, lowest first.
func _surfaces(x: float, z: float) -> Array[float]:
	for stair in STAIRS:
		var off := Vector2(x - stair.x, z - stair.z)
		if off.length() >= STAIR_OUT:
			continue
		var turn := fposmod(off.angle() - stair.door, TAU)
		if turn <= LANDING or turn >= TAU - LANDING:
			break
		var y := _climb(stair, turn)
		return [y, F3] if stair.floor == 1 else [F1, y]
	return [F1, F2, F3]


func _climb(stair: Dictionary, turn: float) -> float:
	return remap(turn, LANDING, TAU - LANDING, stair.low, stair.high)


# Solids

func _cell(x: float, z: float) -> Vector2i:
	return Vector2i(floori(x / CELL), floori(z / CELL))


func _add_solid(solid: Solid) -> void:
	solid.art = _art
	_solids.append(solid)
	var far := solid.reach() + CELL_MARGIN
	var first := _cell(solid.at.x - far, solid.at.y - far)
	var last := _cell(solid.at.x + far, solid.at.y + far)
	for j in range(first.y, last.y + 1):
		for i in range(first.x, last.x + 1):
			var key := Vector2i(i, j)
			for art: String in _grids:
				if not solid.art in ["", art]:
					continue
				var grid: Dictionary = _grids[art]
				if not grid.has(key):
					grid[key] = []
				grid[key].append(solid)


func _solid_box(x0: float, z0: float, x1: float, z1: float, low: float, high: float, opaque := true) -> void:
	var solid := Solid.new()
	solid.at = Vector2(x0 + x1, z0 + z1) * 0.5
	solid.half = Vector2(absf(x1 - x0), absf(z1 - z0)) * 0.5
	solid.low = low
	solid.high = high
	solid.opaque = opaque
	_add_solid(solid)


func _solid_turned(at: Vector3, size: Vector3, yaw: float, opaque := true) -> void:
	var solid := Solid.new()
	solid.at = Vector2(at.x, at.z)
	solid.half = Vector2(size.x, size.z) * 0.5
	solid.yaw = yaw
	solid.low = at.y
	solid.high = at.y + size.y
	solid.opaque = opaque
	_add_solid(solid)


func _solid_round(x: float, z: float, radius: float, low: float, high: float, opaque := true) -> void:
	var solid := Solid.new()
	solid.shape = Solid.Shape.ROUND
	solid.at = Vector2(x, z)
	solid.radius = radius
	solid.low = low
	solid.high = high
	solid.opaque = opaque
	_add_solid(solid)


# Paint and parts

func _make_paints() -> void:
	for pair: Array in [["stone", "PM_CastleBrick"], ["trim", "PM_TrimStone"], ["slate", "PM_SlateRoof"],
			["marble", "PM_AmethystStone"], ["wood", "PM_DarkWood"], ["plank", "PM_PlankWood"], ["iron", "PM_Iron"],
			["gold", "PM_Gold"], ["crystal", "PM_Crystal"]]:
		# Copies, so that the reveal here does not reach other scenes.
		var paint := Mats.get_material(pair[1]).duplicate() as ShaderMaterial
		_paints[pair[0]] = paint
		if pair[0] in ["stone", "trim", "marble", "crystal"]:
			_reveal_paints.append(paint)
	var cloth := StandardMaterial3D.new()
	cloth.vertex_color_use_as_albedo = true
	cloth.vertex_color_is_srgb = true
	cloth.roughness = 0.85
	cloth.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	cloth.specular_mode = BaseMaterial3D.SPECULAR_TOON
	_paints.cloth = cloth
	_paints.flame = _glow_paint(Color(1.7, 1.55, 1.4))
	_paints.glow = _glow_paint(Color(1.35, 1.35, 1.35))
	var shaft := _glow_paint(Color(0.45, 0.95, 1.1, 0.10))
	shaft.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	shaft.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	shaft.cull_mode = BaseMaterial3D.CULL_DISABLED
	_paints.shaft = shaft
	var trace := _glow_paint(Color(0.25, 1.5, 0.65, 0.0))
	trace.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	trace.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_paints.trace = trace


func _glow_paint(tint: Color) -> StandardMaterial3D:
	var paint := StandardMaterial3D.new()
	paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	paint.vertex_color_use_as_albedo = true
	paint.vertex_color_is_srgb = true
	paint.albedo_color = tint
	return paint


func _new_part(title: String, parent: Node3D, at := Vector3.ZERO) -> Node3D:
	var node := Node3D.new()
	node.name = title.get_slice("/", title.get_slice_count("/") - 1)
	node.position = at
	parent.add_child(node)
	_parts[title] = node
	if _built and not _art.is_empty():
		_whole[title] = _art
		_own(node)
	return node


## Lets the version being built decide whether a node is seen. What hangs below such a node
## goes along with it.
func _own(node: Node3D) -> void:
	if not node.get_parent() in _owned[_art]:
		_owned[_art].append(node)


## Geometry of a single version is gathered apart, as "part@version".
func _key(part: String) -> String:
	return part if _art.is_empty() or not _built or _whole.has(part) else "%s@%s" % [part, _art]


func _art_of(key: String) -> String:
	return key.get_slice("@", 1) if "@" in key else _whole.get(key, "")


## The node that carries a key: the part itself, or a holder for one version inside it.
func _home(key: String) -> Node3D:
	var part: Node3D = _parts[key.get_slice("@", 0)]
	if not "@" in key:
		return part
	var title := "Version%s" % _art_of(key)
	var holder := part.get_node_or_null(title) as Node3D
	if not holder:
		holder = Node3D.new()
		holder.name = title
		part.add_child(holder)
		_owned[_art_of(key)].append(holder)
	return holder


func _on(part: String, paint: String) -> Batch:
	part = _key(part)
	if not _batches.has(part):
		_batches[part] = {}
	var paints: Dictionary = _batches[part]
	if not paints.has(paint):
		paints[paint] = Batch.new()
	return paints[paint]


func _commit() -> void:
	for part: String in _batches:
		for paint: String in _batches[part]:
			var batch: Batch = _batches[part][paint]
			var node := MeshInstance3D.new()
			node.name = paint.capitalize()
			node.mesh = batch.to_mesh()
			node.material_override = _paints[paint]
			if paint in ["flame", "glow", "shaft", "trace"]:
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_home(part).add_child(node)
			_triangles[_art_of(part)] += batch.triangles()
	_batches.clear()
	for part: String in _books:
		_commit_books(part)
	_books.clear()


func _commit_books(part: String) -> void:
	var shape := Batch.new()
	shape.box(Transform3D.IDENTITY, Vector3.ONE)
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_colors = true
	many.mesh = shape.to_mesh()
	var places: Array = _books[part][0]
	many.instance_count = places.size()
	for i in places.size():
		many.set_instance_transform(i, places[i])
		many.set_instance_color(i, _books[part][1][i])
	var node := MultiMeshInstance3D.new()
	node.name = "Books"
	node.multimesh = many
	node.material_override = _paints.cloth
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_home(part).add_child(node)
	_book_count[_art_of(part)] += places.size()
	_triangles[_art_of(part)] += places.size() * shape.triangles()


func _count_meshes(node: Node) -> int:
	if node in _owned["A" if _use_v2 else "B"]:
		return 0
	var count := int(node is GeometryInstance3D)
	for child in node.get_children():
		count += _count_meshes(child)
	return count


# Walls

## A straight wall with arched openings, each [middle, width, height]. The lower part goes
## to `low_part`, so that it stays as a kerb when the upper part is cut away.
func _wall(floor_idx: int, high_part: String, along_x: bool, at: float, thick: float, from: float, to: float,
		top: float, holes: Array = [], paint := "stone") -> void:
	var base := FLOOR_Y[floor_idx]
	var low_part := "%d/Base" % floor_idx
	var start := from
	for hole: Array in holes:
		_wall_run(low_part, high_part, along_x, at, thick, start, hole[0] - hole[1] * 0.5, base, top, paint)
		_arch(low_part, high_part, along_x, at, thick, hole[0], hole[1], base, base + hole[2], top, paint)
		start = hole[0] + hole[1] * 0.5
	_wall_run(low_part, high_part, along_x, at, thick, start, to, base, top, paint)


func _wall_run(low_part: String, high_part: String, along_x: bool, at: float, thick: float, from: float, to: float,
		base: float, top: float, paint: String) -> void:
	if to - from < 0.01:
		return
	var side := thick * 0.5
	var a := _lay(along_x, from, at - side)
	var b := _lay(along_x, to, at + side)
	_on(low_part, paint).block(a.x, base - 0.05, a.y, b.x, base + STUB, b.y)
	_on(high_part, paint).block(a.x, base + STUB, a.y, b.x, top, b.y)
	a = _lay(along_x, from, at - side - 0.04)
	b = _lay(along_x, to, at + side + 0.04)
	_on(low_part, "trim").block(a.x, base, a.y, b.x, base + 0.22, b.y)
	_solid_box(minf(a.x, b.x), minf(a.y, b.y), maxf(a.x, b.x), maxf(a.y, b.y), base, top)


func _lay(along_x: bool, along: float, across: float) -> Vector2:
	return Vector2(along, across) if along_x else Vector2(across, along)


func _arch(low_part: String, high_part: String, along_x: bool, at: float, thick: float, middle: float, width: float,
		base: float, peak: float, top: float, paint: String) -> void:
	var half := width * 0.5
	var spring := peak - half * 1.1
	var fill := _on(high_part, paint)
	var trim := _on(high_part, "trim")
	var side := thick * 0.5
	var count := 10
	var line: Array[Vector2] = []
	for i in count + 1:
		var a := PI * i / count
		line.append(Vector2(middle - cos(a) * half, spring + sin(a) * half * 1.1))
	for i in count:
		var p := line[i]
		var q := line[i + 1]
		for face: float in [-1.0, 1.0]:
			var ring: Array[Vector3] = [_stand(along_x, p.x, p.y, at + side * face), _stand(along_x, q.x, q.y, at + side * face),
				_stand(along_x, q.x, top, at + side * face), _stand(along_x, p.x, top, at + side * face)]
			if (face > 0.0) == along_x:
				fill.quad(ring[0], ring[1], ring[2], ring[3])
			else:
				fill.quad(ring[1], ring[0], ring[3], ring[2])
		var under: Array[Vector3] = [_stand(along_x, p.x, p.y, at - side), _stand(along_x, q.x, q.y, at - side),
			_stand(along_x, q.x, q.y, at + side), _stand(along_x, p.x, p.y, at + side)]
		if along_x:
			fill.quad(under[0], under[1], under[2], under[3])
		else:
			fill.quad(under[3], under[2], under[1], under[0])
		# The dressed stones around the opening.
		var mid := (p + q) * 0.5
		var out := (mid - Vector2(middle, spring)).normalized()
		var centre := mid + out * 0.11
		var long := _stand(along_x, q.x - p.x, q.y - p.y, 0.0).normalized()
		var across := _stand(along_x, 0.0, 0.0, 1.0)
		var up := across.cross(long).normalized()
		trim.box(Transform3D(Basis(long, up, long.cross(up)), _stand(along_x, centre.x, centre.y, at)),
				Vector3(p.distance_to(q) * 1.16, 0.24, thick + 0.14))
	for face: float in [-1.0, 1.0]:
		var edge := middle + face * half
		var a := _lay(along_x, edge, at - side - 0.07)
		var b := _lay(along_x, edge + face * 0.24, at + side + 0.07)
		_on(low_part, "trim").block(a.x, base, a.y, b.x, base + STUB, b.y)
		trim.block(a.x, base + STUB, a.y, b.x, spring, b.y)
	var from := _lay(along_x, middle - half, at - side)
	var to := _lay(along_x, middle + half, at + side)
	_solid_box(from.x, from.y, to.x, to.y, peak, top)


func _stand(along_x: bool, along: float, y: float, across: float) -> Vector3:
	return Vector3(along, y, across) if along_x else Vector3(across, y, along)


## The round wall of a stair tower. A closed one is a plain round tower.
func _drum(stair: Dictionary, floor_idx: int, open: bool) -> void:
	var base := FLOOR_Y[floor_idx]
	var top := CEILING_Y[floor_idx]
	var low_part := "%d/Base" % floor_idx
	var high_part := "%d/Tall" % floor_idx
	var from: float = stair.door + (LANDING if open else 0.0)
	var to: float = stair.door + TAU - (LANDING if open else 0.0)
	_arc_wall(low_part, stair.x, stair.z, STAIR_OUT, DRUM_OUT, from, to, base, base + STUB, 24)
	_arc_wall(high_part, stair.x, stair.z, STAIR_OUT, DRUM_OUT, from, to, base + STUB, top, 24)
	var solid := Solid.new()
	solid.at = Vector2(stair.x, stair.z)
	solid.radius = DRUM_OUT
	solid.low = base
	solid.high = top
	if not open:
		solid.shape = Solid.Shape.ROUND
		_add_solid(solid)
		_on(low_part, "slate").lathe(Transform3D(Basis.IDENTITY, Vector3(stair.x, base + STUB, stair.z)),
				[Vector2(DRUM_OUT, -0.01), Vector2(0.0, -0.01)], 24)
		return
	solid.shape = Solid.Shape.DRUM
	solid.inner = STAIR_OUT
	solid.door = stair.door
	_add_solid(solid)
	# The wall over the door, and dressed jambs beside it.
	_arc_wall(high_part, stair.x, stair.z, STAIR_OUT, DRUM_OUT, stair.door - LANDING, stair.door + LANDING, base + 2.7, top, 5)
	for side: float in [-1.0, 1.0]:
		var way := Vector2.from_angle(stair.door + side * LANDING) * (STAIR_OUT + 0.1)
		var turn := Basis(Vector3.UP, -(stair.door + side * LANDING))
		var foot := Vector3(stair.x + way.x, base, stair.z + way.y)
		_on(low_part, "trim").box(Transform3D(turn, foot + Vector3.UP * STUB * 0.5), Vector3(0.3, STUB, 0.16))
		_on(high_part, "trim").box(Transform3D(turn, foot + Vector3.UP * (STUB + 2.7) * 0.5), Vector3(0.3, 2.7 - STUB, 0.16))


func _arc_wall(part: String, x: float, z: float, inner: float, outer: float, from: float, to: float, low: float,
		high: float, segments: int) -> void:
	var stone := _on(part, "stone")
	var trim := _on(part, "trim")
	var middle := Vector3(x, 0.0, z)
	for i in segments:
		var a := lerpf(from, to, float(i) / segments)
		var b := lerpf(from, to, float(i + 1) / segments)
		var da := Vector3(cos(a), 0.0, sin(a))
		var db := Vector3(cos(b), 0.0, sin(b))
		var lift_low := middle + Vector3.UP * low
		var lift_high := middle + Vector3.UP * high
		var ua := Vector2(a * outer, -low) * 0.5
		var ub := Vector2(b * outer, -low) * 0.5
		var rise := Vector2(0.0, -(high - low) * 0.5)
		stone.face(lift_low + db * outer, lift_low + da * outer, lift_high + da * outer, lift_high + db * outer,
				db, da, da, db, ub, ua, ua + rise, ub + rise, Color.WHITE)
		stone.face(lift_low + da * inner, lift_low + db * inner, lift_high + db * inner, lift_high + da * inner,
				-da, -db, -db, -da, ua, ub, ub + rise, ua + rise, Color.WHITE)
		trim.quad(lift_high + db * outer, lift_high + da * outer, lift_high + da * inner, lift_high + db * inner)
		trim.quad(lift_low + da * outer, lift_low + db * outer, lift_low + db * inner, lift_low + da * inner)


## A pointed window of coloured glass, painted on both faces of an outer wall.
func _window(floor_idx: int, side: String, along: float, sill: float, width: float, height: float) -> void:
	var part := "%d/Wall%s" % [floor_idx, side]
	var glass := _on(part, "glow")
	var trim := _on(part, "trim")
	var along_x := side in ["N", "S"]
	var middle: float = {"N": -27.7, "S": -12.3, "E": 27.7, "W": 8.3}[side]
	var y := FLOOR_Y[floor_idx] + sill
	var tones: Array[Color] = [Color("7d3fd0"), Color("4a3bc4"), Color("b04ad0"), Color("3f6fd6"), Color("d98f3a")]
	for face: float in [-1.0, 1.0]:
		var normal := _stand(along_x, 0.0, 0.0, face)
		var right := Vector3.UP.cross(normal)
		var origin := _stand(along_x, along, y, middle) + normal * (WALL * 0.5 + 0.03)
		var cell := Vector2(width / 2.0, height * 0.7 / 4.0)
		for j in 4:
			for i in 2:
				var a := origin + right * (cell.x * (i - 1) + 0.02) + Vector3.UP * (cell.y * j + 0.02)
				var u := right * (cell.x - 0.04)
				var v := Vector3.UP * (cell.y - 0.04)
				glass.quad(a, a + u, a + u + v, a + v, tones[(i * 3 + j * 2 + floor_idx) % 4] * 0.85)
		var shoulder := origin + Vector3.UP * height * 0.7
		var tip := origin + Vector3.UP * height
		var inset := right * (width * 0.5 - 0.02)
		glass.quad(shoulder - inset, shoulder + inset, tip, tip, tones[4])
		var frame := normal * 0.02
		for end: float in [-1.0, 1.0]:
			var edge := right * end * (width * 0.5 + 0.06)
			trim.bar(origin + edge + frame, shoulder + edge + frame, 0.13)
			trim.bar(shoulder + edge + frame, tip + Vector3.UP * 0.08 + frame, 0.13)
		trim.bar(origin - right * (width * 0.5 + 0.2) + frame, origin + right * (width * 0.5 + 0.2) + frame, 0.18)


func _build_shell() -> void:
	# Outer walls, floor by floor.
	_art = "A"
	_wall(1, "1/WallS", true, -12.3, WALL, 8.0, 28.0, F2, [[15.0, 3.6, 3.6]])
	_wall(1, "1/WallN", true, -27.7, WALL, 8.0, 28.0, F2, [[18.0, 2.4, 3.0]])
	_wall(1, "1/WallE", false, 27.7, WALL, -27.4, -12.6, F2, [[-18.0, 2.6, 3.1]])
	_wall(1, "1/WallW", false, 8.3, WALL, -27.4, -12.6, F2)
	_wall(2, "2/WallS", true, -12.3, WALL, 8.0, 28.0, F3)
	_wall(2, "2/WallN", true, -27.7, WALL, 8.0, 28.0, F3, [[18.0, 2.4, 3.0]])
	_wall(2, "2/WallE", false, 27.7, WALL, -27.4, -12.6, F3)
	_wall(2, "2/WallW", false, 8.3, WALL, -27.4, -12.6, F3)
	_wall(3, "3/WallS", true, -12.3, WALL, 16.4, 28.0, ROOF)
	_wall(3, "3/WallN", true, -27.7, WALL, 8.0, 28.0, ROOF)
	_wall(3, "3/WallE", false, 27.7, WALL, -27.4, -12.6, ROOF)
	_wall(3, "3/WallW", false, 8.3, WALL, -27.4, -14.8, ROOF)
	# Battlement balcony: two inner walls and an open parapet.
	_wall(3, "3/Tall", true, -15.0, 0.4, 8.6, 16.4, ROOF, [[12.2, 2.2, 2.9]])
	_wall(3, "3/Tall", false, 16.2, 0.4, -14.8, -12.0, ROOF)
	_parapet("3/Base", Vector3(8.0, F3, -12.15), Vector3(16.0, F3, -12.15))
	_parapet("3/Base", Vector3(8.15, F3, -14.8), Vector3(8.15, F3, -12.0))
	_art = ""
	_solid_box(8.0, -12.3, 16.2, -12.0, F3, F3 + 1.1)
	_solid_box(8.0, -14.8, 8.3, -12.0, F3, F3 + 1.1)

	_floor_sheet("1/Base", "trim", FOOT, F1 + 0.01, false)
	_floor_with_hole("2/Base", "plank", STAIRS[0], F2)
	_floor_with_hole("3/Base", "marble", STAIRS[1], F3)

	_art = "A"
	for i in range(1, 4):
		var y := CEILING_Y[i]
		for side in ["N", "E", "S", "W"]:
			_string_course(i, side, y - 0.32, y - 0.02)
	for x: float in [8.6, 12.4, 17.6, 23.4, 27.4]:
		_buttress("1/WallS", x, -12.0, Vector2(0.0, 1.0))
	for x: float in [8.6, 13.0, 15.9, 20.1, 23.4, 27.4]:
		_buttress("1/WallN", x, -28.0, Vector2(0.0, -1.0))
	for z: float in [-26.8, -22.6, -20.2, -15.6, -13.0]:
		_buttress("1/WallE", 28.0, z, Vector2(1.0, 0.0))
	for z: float in [-26.8, -23.2, -19.8, -16.4, -13.0]:
		_buttress("1/WallW", 8.0, z, Vector2(-1.0, 0.0))

	for x: float in [19.6, 21.6, 25.4]:
		_window(1, "S", x, 1.3, 0.8, 2.2)
	for x: float in [10.9, 14.5, 21.8, 25.4]:
		_window(1, "N", x, 1.5, 0.8, 2.0)
	for z: float in [-24.8, -21.4, -14.4]:
		_window(1, "E", z, 1.3, 0.8, 2.2)
	for z: float in [-25.0, -21.4, -18.2]:
		_window(1, "W", z, 1.9, 0.6, 1.6)
	for x: float in [15.0, 19.0, 25.4]:
		_window(2, "S", x, 1.2, 0.9, 2.4)
	for z: float in [-19.6, -14.8]:
		_window(2, "E", z, 1.2, 0.9, 2.4)
	for z: float in [-22.8, -20.4]:
		_window(2, "W", z, 1.2, 0.9, 2.4)
	for x: float in [18.4, 21.8, 25.2]:
		_window(3, "S", x, 0.9, 1.0, 2.7)
	for x: float in [11.9, 18.0, 21.2]:
		_window(3, "N", x, 0.9, 1.0, 2.7)
	for z: float in [-21.0, -17.4, -14.6]:
		_window(3, "E", z, 0.9, 1.0, 2.7)
	for z: float in [-24.6, -20.2, -17.0]:
		_window(3, "W", z, 0.9, 1.0, 2.7)
	_art = ""


func _floor_sheet(part: String, paint: String, area: Rect2, y: float, underside := true) -> void:
	var a := area.position
	var b := area.end
	_on(part, paint).quad(Vector3(a.x, y, b.y), Vector3(b.x, y, b.y), Vector3(b.x, y, a.y), Vector3(a.x, y, a.y))
	if underside:
		var low := y - SLAB
		_on(part, "stone").quad(Vector3(a.x, low, a.y), Vector3(b.x, low, a.y), Vector3(b.x, low, b.y), Vector3(a.x, low, b.y))


## An upper floor: the whole footprint but for the round well its stair comes up through.
func _floor_with_hole(part: String, paint: String, stair: Dictionary, y: float) -> void:
	var well := Rect2(stair.x - STAIR_OUT, stair.z - STAIR_OUT, STAIR_OUT * 2.0, STAIR_OUT * 2.0)
	var a := FOOT.position
	var b := FOOT.end
	for area: Rect2 in [Rect2(a.x, a.y, well.position.x - a.x, FOOT.size.y),
			Rect2(well.end.x, a.y, b.x - well.end.x, FOOT.size.y),
			Rect2(well.position.x, a.y, well.size.x, well.position.y - a.y),
			Rect2(well.position.x, well.end.y, well.size.x, b.y - well.end.y)]:
		_floor_sheet(part, paint, area, y + 0.01)
	var top := _on(part, paint)
	var stone := _on(part, "stone")
	var middle := Vector3(stair.x, y + 0.01, stair.z)
	var drop := Vector3.DOWN * SLAB
	var count := 32
	for i in count:
		var from := _ray(TAU * i / count)
		var to := _ray(TAU * (i + 1) / count)
		var edge_a := middle + from * STAIR_OUT
		var edge_b := middle + to * STAIR_OUT
		var rim_a := middle + from * STAIR_OUT / maxf(absf(from.x), absf(from.z))
		var rim_b := middle + to * STAIR_OUT / maxf(absf(to.x), absf(to.z))
		top.quad(rim_b, rim_a, edge_a, edge_b)
		stone.quad(rim_a + drop, rim_b + drop, edge_b + drop, edge_a + drop)
		stone.quad(edge_a + drop, edge_b + drop, edge_b, edge_a)
	# The upper landing.
	var parts := 6
	for i in parts:
		var from := _ray(stair.door - LANDING + LANDING * 2.0 * i / parts)
		var to := _ray(stair.door - LANDING + LANDING * 2.0 * (i + 1) / parts)
		_wedge(_on(part, "trim"), middle, from, to, STAIR_IN, STAIR_OUT, SLAB)


func _ray(angle: float) -> Vector3:
	return Vector3(cos(angle), 0.0, sin(angle))


## A slice of a ring, its top at `middle`.
func _wedge(batch: Batch, middle: Vector3, from: Vector3, to: Vector3, inner: float, outer: float, thick: float) -> void:
	var drop := Vector3.DOWN * thick
	var a := middle + from * inner
	var b := middle + from * outer
	var c := middle + to * outer
	var d := middle + to * inner
	batch.quad(d, c, b, a)
	batch.quad(a + drop, b + drop, c + drop, d + drop)
	batch.quad(c + drop, b + drop, b, c)
	batch.quad(b + drop, a + drop, a, b)
	batch.quad(d + drop, c + drop, c, d)


func _string_course(floor_idx: int, side: String, low: float, high: float) -> void:
	var trim := _on("%d/Wall%s" % [floor_idx, side], "trim")
	var west := 16.4 if floor_idx == 3 and side == "S" else 7.88
	var south := -14.8 if floor_idx == 3 and side == "W" else -11.88
	match side:
		"N": trim.block(7.88, low, -28.12, 28.12, high, -27.9)
		"S": trim.block(west, low, -12.1, 28.12, high, -11.88)
		"E": trim.block(27.9, low, -28.12, 28.12, high, -11.88)
		"W": trim.block(7.88, low, -28.12, 8.1, high, south)


func _buttress(part: String, x: float, z: float, out: Vector2) -> void:
	var side := out.orthogonal().abs() * 0.3
	var stone := _on(part, "stone")
	var trim := _on(part, "trim")
	var foot := out * 0.34
	stone.block(x - side.x, F1 - 0.4, z - side.y, x + side.x + foot.x, F1 + 2.4, z + side.y + foot.y)
	stone.block(x - side.x, F1 + 2.4, z - side.y, x + side.x + foot.x * 0.6, F1 + 3.6, z + side.y + foot.y * 0.6)
	trim.block(x - side.x * 1.15, F1 + 2.36, z - side.y * 1.15, x + side.x * 1.15 + foot.x * 1.1, F1 + 2.5,
			z + side.y * 1.15 + foot.y * 1.1)
	_solid_box(minf(x - side.x, x - side.x + foot.x), minf(z - side.y, z - side.y + foot.y),
			maxf(x + side.x, x + side.x + foot.x), maxf(z + side.y, z + side.y + foot.y), F1, F1 + 3.6)


func _parapet(part: String, from: Vector3, to: Vector3, thick := 0.3, kerb := 0.6) -> void:
	var stone := _on(part, "stone")
	var trim := _on(part, "trim")
	var along := (to - from).normalized()
	var length := from.distance_to(to)
	var turn := Basis(along, Vector3.UP, along.cross(Vector3.UP))
	stone.box(Transform3D(turn, (from + to) * 0.5 + Vector3.UP * kerb * 0.5), Vector3(length, kerb, thick))
	var count := maxi(roundi(length / 1.1), 1)
	for i in count:
		var at := from + along * length * (i + 0.5) / count + Vector3.UP * kerb
		stone.box(Transform3D(turn, at + Vector3.UP * 0.26), Vector3(0.6, 0.52, thick))
		trim.box(Transform3D(turn, at + Vector3.UP * 0.56), Vector3(0.68, 0.09, thick + 0.08))


# Stairs

func _build_stairs() -> void:
	_drum(STAIRS[0], 1, true)
	_drum(STAIRS[0], 2, true)
	_drum(STAIRS[1], 1, false)
	_drum(STAIRS[1], 2, true)
	_drum(STAIRS[1], 3, true)
	for stair in STAIRS:
		var part := "%d/Base" % stair.floor
		var above := "%d/Base" % (stair.floor + 1)
		var middle := Vector3(stair.x, 0.0, stair.z)
		var rise: float = stair.high - stair.low
		var sweep := TAU - LANDING * 2.0
		var rail := _on(part, "iron")
		var last := Vector3.INF
		for i in STEPS:
			var from: float = stair.door + LANDING + sweep * i / STEPS
			var to: float = stair.door + LANDING + sweep * (i + 1) / STEPS
			var y: float = stair.low + rise * (i + 0.5) / STEPS
			_wedge(_on(part, "trim"), middle + Vector3.UP * y, _ray(from), _ray(to), STAIR_IN, STAIR_OUT, 0.24)
			if i % 2 == 0:
				var foot := middle + _ray((from + to) * 0.5) * (STAIR_OUT - 0.13) + Vector3.UP * y
				var grip := foot + Vector3.UP * 0.92
				rail.bar(foot, grip, 0.05)
				if last != Vector3.INF:
					rail.bar(last, grip, 0.06)
				last = grip
		_on(part, "stone").lathe(Transform3D(Basis.IDENTITY, middle),
				[Vector2(STAIR_IN, stair.low), Vector2(STAIR_IN, stair.high)], 14)
		_on(above, "trim").lathe(Transform3D(Basis.IDENTITY, middle + Vector3.UP * stair.high),
				[Vector2(STAIR_IN, 0.0), Vector2(STAIR_IN, 1.0), Vector2(0.55, 1.05), Vector2(0.55, 1.2), Vector2(0.0, 1.2)], 14)
		_solid_round(stair.x, stair.z, STAIR_IN, stair.low, stair.high + 1.2)
		_flame(above, middle + Vector3.UP * (stair.high + 1.2), 1.8)
		_lamp(middle + Vector3.UP * (stair.high + 1.9), stair.floor + 1, EMBER, 1.1, 6.5)
		_lamp(middle + Vector3.UP * (stair.low + 2.6) + _ray(stair.door) * 1.6, stair.floor, EMBER, 1.2, 6.0)

		# A panel closes the space below the last steps; a rail guards the well above.
		var panel := _ray(stair.door - LANDING)
		var reach := (STAIR_IN + STAIR_OUT) * 0.5
		var turn := Basis(Vector3.UP, -(stair.door - LANDING))
		var tall := rise - 0.5
		var size := Vector3(STAIR_OUT - STAIR_IN, tall, 0.1)
		var foot: Vector3 = middle + panel * reach + Vector3.UP * stair.low
		_on(part, "stone").box(Transform3D(turn, foot + Vector3.UP * tall * 0.5), size)
		_solid_turned(foot, size, -(stair.door - LANDING))
		var guard := _ray(stair.door + LANDING)
		var level: Vector3 = middle + Vector3.UP * stair.high
		for i in 5:
			var spot: Vector3 = level + guard * lerpf(STAIR_IN + 0.08, STAIR_OUT - 0.06, i / 4.0)
			_on(above, "iron").bar(spot, spot + Vector3.UP * 0.95, 0.05)
		_on(above, "iron").bar(level + guard * STAIR_IN + Vector3.UP * 0.95, level + guard * STAIR_OUT + Vector3.UP * 0.95, 0.07)
		_solid_turned(level + guard * reach, Vector3(STAIR_OUT - STAIR_IN, 0.95, 0.08), -(stair.door + LANDING), false)


# Furniture and dressing

func _lamp(at: Vector3, floor_idx: int, color := EMBER, energy := 1.6, reach := 8.0) -> void:
	_lamps.append({"pos": at, "floor": floor_idx, "color": color, "energy": energy, "range": reach, "art": _art})


func _flame(part: String, at: Vector3, size := 1.0) -> void:
	var flame := _on(part, "flame")
	var xf := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * size), at)
	flame.lathe(xf, [Vector2(0.0, 0.0), Vector2(0.045, 0.05), Vector2(0.03, 0.12), Vector2(0.0, 0.22)], 6, Color("ff9c3a"))
	flame.lathe(xf, [Vector2(0.05, 0.03), Vector2(0.0, 0.1)], 5, Color("ffe9a8"))


func _candle(part: String, at: Vector3, tall := 0.2) -> void:
	_on(part, "cloth").lathe(Transform3D(Basis.IDENTITY, at),
			[Vector2(0.035, 0.0), Vector2(0.035, tall), Vector2(0.0, tall)], 6, CREAM)
	_flame(part, at + Vector3.UP * tall, 0.7)


func _brazier(floor_idx: int, x: float, z: float, color := EMBER) -> void:
	var part := "%d/Base" % floor_idx
	var foot := Vector3(x, FLOOR_Y[floor_idx], z)
	_on(part, "iron").lathe(Transform3D(Basis.IDENTITY, foot), [Vector2(0.26, 0.0), Vector2(0.22, 0.07), Vector2(0.05, 0.14),
			Vector2(0.05, 0.72), Vector2(0.28, 0.9), Vector2(0.32, 1.02), Vector2(0.26, 1.02), Vector2(0.0, 0.96)], 10)
	for i in 4:
		_flame(part, foot + _ray(TAU * i / 4.0) * 0.12 * float(i > 0) + Vector3.UP * 0.95, 2.6 - 0.4 * i)
	_solid_round(x, z, 0.3, foot.y, foot.y + 1.1, false)
	_lamp(foot + Vector3.UP * 1.6, floor_idx, color, 1.7, 8.0)


func _chandelier(floor_idx: int, x: float, z: float, y: float, radius: float, candles: int) -> void:
	var part := "%d/Ceiling" % floor_idx
	var middle := Vector3(x, y, z)
	var iron := _on(part, "iron")
	iron.hoop(Transform3D(Basis.IDENTITY, middle), radius, 0.045, 20)
	iron.hoop(Transform3D(Basis.IDENTITY, middle + Vector3.UP * 0.35), radius * 0.5, 0.035, 14)
	iron.bar(middle + Vector3.UP * 0.35, Vector3(x, CEILING_Y[floor_idx] - SLAB, z), 0.05)
	for i in 4:
		var out := _ray(TAU * i / 4.0)
		iron.bar(middle + out * radius, middle + Vector3.UP * 0.8, 0.035)
		iron.bar(middle + out * radius, middle, 0.035)
	for i in candles:
		_candle(part, middle + _ray(TAU * i / candles) * radius + Vector3.UP * 0.04, 0.16)
	_lamp(middle + Vector3.DOWN * 0.3, floor_idx, EMBER, 2.2, 10.0)


func _sconce(floor_idx: int, part: String, at: Vector3, out: Vector3) -> void:
	var iron := _on(part, "iron")
	iron.bar(at, at + out * 0.22 + Vector3.UP * 0.05, 0.05)
	iron.lathe(Transform3D(Basis.IDENTITY, at + out * 0.24), [Vector2(0.0, 0.0), Vector2(0.08, 0.08), Vector2(0.09, 0.16)], 7)
	_flame(part, at + out * 0.24 + Vector3.UP * 0.1, 1.6)
	_lamp(at + out * 0.6 + Vector3.UP * 0.3, floor_idx, EMBER, 1.4, 7.0)


func _pillar(floor_idx: int, x: float, z: float, radius := 0.36, paint := "stone") -> void:
	var base := FLOOR_Y[floor_idx]
	var top := CEILING_Y[floor_idx] - SLAB
	var low := Transform3D(Basis.IDENTITY, Vector3(x, base, z))
	_on("%d/Base" % floor_idx, "trim").lathe(low, [Vector2(radius + 0.16, 0.0), Vector2(radius + 0.16, 0.18),
			Vector2(radius + 0.04, 0.3), Vector2(radius, 0.3)], 14)
	_on("%d/Base" % floor_idx, paint).lathe(low, [Vector2(radius, 0.3), Vector2(radius, STUB), Vector2(0.0, STUB)], 14)
	var tall := top - base
	_on("%d/Tall" % floor_idx, paint).lathe(low, [Vector2(radius, STUB), Vector2(radius * 0.92, tall - 0.6)], 14)
	_on("%d/Tall" % floor_idx, "gold").lathe(low, [Vector2(radius * 0.92, tall - 0.62), Vector2(radius + 0.08, tall - 0.58),
			Vector2(radius + 0.08, tall - 0.5), Vector2(radius * 0.95, tall - 0.46)], 14)
	_on("%d/Tall" % floor_idx, "flame").lathe(low, [Vector2(radius * 0.95, tall - 0.46), Vector2(radius * 0.98, tall - 0.4)],
			14, Color("ffab45"))
	_on("%d/Tall" % floor_idx, "trim").lathe(low, [Vector2(radius, tall - 0.4), Vector2(radius + 0.24, tall - 0.12),
			Vector2(radius + 0.24, tall)], 14)
	_solid_round(x, z, radius, base, top)


## A stone rib springing from both ends to the ceiling.
func _rib(floor_idx: int, from: Vector2, to: Vector2, spring: float, thick := 0.26, paint := "trim") -> void:
	var top := CEILING_Y[floor_idx] - SLAB - thick * 0.4
	var rib := _on("%d/Ceiling" % floor_idx, paint)
	var last := Vector3.INF
	for i in 13:
		var a := PI * i / 12.0
		var spot := from.lerp(to, 0.5 - 0.5 * cos(a))
		var here := Vector3(spot.x, lerpf(FLOOR_Y[floor_idx] + spring, top, sin(a)), spot.y)
		if last != Vector3.INF:
			rib.bar(last, here, thick)
		last = here


## Cloth on a wall. `out` points into the room.
func _banner(part: String, top: Vector3, out: Vector3, width: float, drop: float, color: Color) -> void:
	var cloth := _on(part, "cloth")
	var right := Vector3.UP.cross(out)
	var face := top + out * 0.07
	var half := right * width * 0.5
	var down := Vector3.DOWN * drop
	cloth.quad(face - half + down, face + down, face, face - half, color)
	cloth.quad(face + down, face + half + down, face + half, face, color)
	var tail := Vector3.DOWN * width * 0.45
	cloth.quad(face - half + down, face - half + down + tail, face + down, face + down, color)
	cloth.quad(face + half + down, face + down, face + down, face + half + down + tail, color)
	var lift := out * 0.012
	for end: float in [-1.0, 1.0]:
		var edge := face + half * end * 0.88 + lift
		var hem := right * width * 0.035
		cloth.quad(edge - hem + down, edge + hem + down, edge + hem, edge - hem, GOLD)
	var heart := face + down * 0.45 + lift
	var size := width * 0.26
	cloth.quad(heart - Vector3.UP * size * 1.4, heart + right * size, heart + Vector3.UP * size * 1.4, heart - right * size, GOLD)
	size *= 0.55
	cloth.quad(heart + lift - Vector3.UP * size * 1.4, heart + lift + right * size, heart + lift + Vector3.UP * size * 1.4,
			heart + lift - right * size, color.lightened(0.15))
	_on(part, "iron").bar(top - half * 1.15 + out * 0.07, top + half * 1.15 + out * 0.07, 0.06)


func _rug(floor_idx: int, area: Rect2, color: Color) -> void:
	var y := FLOOR_Y[floor_idx] + 0.012
	var cloth := _on("%d/Base" % floor_idx, "cloth")
	cloth.block(area.position.x, y, area.position.y, area.end.x, y + 0.012, area.end.y, GOLD.darkened(0.15))
	var inner := area.grow(-0.1)
	cloth.block(inner.position.x, y, inner.position.y, inner.end.x, y + 0.02, inner.end.y, color)


func _bench(floor_idx: int, x: float, z: float, along_x: bool, length := 1.8, paint := "trim") -> void:
	var part := "%d/Base" % floor_idx
	var y := FLOOR_Y[floor_idx]
	var half := Vector2(length * 0.5, 0.2) if along_x else Vector2(0.2, length * 0.5)
	_on(part, paint).block(x - half.x, y + 0.38, z - half.y, x + half.x, y + 0.48, z + half.y)
	for end: float in [-0.75, 0.75]:
		var leg := Vector2(half.x * end, 0.0) if along_x else Vector2(0.0, half.y * end)
		_on(part, paint).block(x + leg.x - 0.13, y, z + leg.y - 0.13, x + leg.x + 0.13, y + 0.38, z + leg.y + 0.13)
	_solid_box(x - half.x, z - half.y, x + half.x, z + half.y, y, y + 0.48, false)


## A tall case packed with books, open on one long side or on both.
func _bookshelf(floor_idx: int, middle: Vector2, length: float, depth: float, height: float, yaw: float, both := false,
		solid := true) -> void:
	var y := FLOOR_Y[floor_idx]
	var rows := maxi(roundi(height / 0.47), 2)
	var row := (height - 0.18) / rows
	var turn := Basis(Vector3.UP, yaw)
	var origin := Vector3(middle.x, y, middle.y)
	var split := mini(4, rows)
	for r in rows + 1:
		var part := "%d/%s" % [floor_idx, "Base" if r <= split else "Tall"]
		_on(part, "wood").box(Transform3D(turn, origin + Vector3.UP * (0.1 + row * r)), Vector3(length, 0.05, depth))
	for pair: Array in [["Base", 0.0, 0.1 + row * split], ["Tall", 0.1 + row * split, height]]:
		if pair[2] - pair[1] < 0.1:
			continue
		var wood := _on("%d/%s" % [floor_idx, pair[0]], "wood")
		var mid: float = (pair[1] + pair[2]) * 0.5
		var tall: float = pair[2] - pair[1]
		var bays := maxi(roundi(length / 1.5), 1)
		for i in bays + 1:
			var x := lerpf(-length * 0.5, length * 0.5, float(i) / bays)
			wood.box(Transform3D(turn, origin + turn * Vector3(x, mid, 0.0)), Vector3(0.08, tall, depth + 0.04))
		wood.box(Transform3D(turn, origin + turn * Vector3(0.0, mid, 0.0 if both else -depth * 0.5 + 0.03)),
				Vector3(length, tall, 0.05))
	if height > 3.0:
		_on("%d/Tall" % floor_idx, "wood").box(Transform3D(turn, origin + Vector3.UP * (height + 0.05)),
				Vector3(length + 0.14, 0.14, depth + 0.14))
	var sides: Array[float] = [1.0]
	if both:
		sides.append(-1.0)
	for side in sides:
		for r in rows:
			_book_row("%d/%s" % [floor_idx, "Base" if r < split else "Tall"], origin, turn, side, length,
					0.13 + row * r, row - 0.07, depth * (0.44 if both else 0.8))
	if solid:
		_solid_turned(origin, Vector3(length, height, depth), yaw)


func _book_row(part: String, origin: Vector3, turn: Basis, side: float, length: float, y: float, room: float,
		depth: float) -> void:
	part = _key(part)
	if not _books.has(part):
		_books[part] = [[], []]
	var x := -length * 0.5 + 0.08
	var end := length * 0.5 - 0.08
	var middle := depth * 0.5 + 0.03 if depth < 0.3 else 0.03
	while x < end - 0.07:
		var wide := minf(_rng.randf_range(0.07, 0.19), end - x)
		if _rng.randf() < 0.06:
			x += wide
			continue
		var tall := room * _rng.randf_range(0.68, 0.96)
		var deep := depth * _rng.randf_range(0.82, 0.98)
		var lean := Basis(Vector3.BACK, _rng.randf_range(0.08, 0.16) if _rng.randf() < 0.07 else 0.0)
		var at := Vector3(x + wide * 0.5, y + tall * 0.5, side * middle)
		_books[part][0].append(Transform3D(turn * lean * Basis.from_scale(Vector3(wide * 0.93, tall, deep)), origin + turn * at))
		_books[part][1].append(BOOK_COLORS[_rng.randi() % BOOK_COLORS.size()].lightened(_rng.randf() * 0.14))
		x += wide


func _ladder(floor_idx: int, foot: Vector2, toward: Vector2) -> void:
	var wood := _on("%d/Tall" % floor_idx, "plank")
	var y := FLOOR_Y[floor_idx]
	var across := Vector3(-toward.y, 0.0, toward.x) * 0.24
	var low := Vector3(foot.x, y, foot.y)
	var high := low + Vector3(toward.x, 0.0, toward.y) * 0.62 + Vector3.UP * 3.5
	wood.bar(low + across, high + across, 0.07)
	wood.bar(low - across, high - across, 0.07)
	for i in 10:
		var rung := low.lerp(high, (i + 0.7) / 10.4)
		wood.bar(rung + across, rung - across, 0.05)
	_solid_round(foot.x + toward.x * 0.15, foot.y + toward.y * 0.15, 0.22, y, y + 2.0, false)


func _open_book(part: String, at: Vector3, yaw: float, tilt := 0.0, size := 1.0) -> void:
	var turn := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, tilt)
	var cloth := _on(part, "cloth")
	cloth.box(Transform3D(turn, at), Vector3(0.52, 0.03, 0.36) * size, CRIMSON)
	for side: float in [-1.0, 1.0]:
		var page := turn * Basis(Vector3.BACK, 0.13 * side)
		cloth.box(Transform3D(page, at + turn * Vector3(0.12 * side, 0.035, 0.0) * size), Vector3(0.23, 0.035, 0.32) * size, CREAM)
		for i in 4:
			_on(part, "glow").box(Transform3D(page, at + turn * Vector3(0.12 * side, 0.058, -0.1 + 0.06 * i) * size),
					Vector3(0.16, 0.003, 0.012) * size, Color("6f62e8"))


func _desk(floor_idx: int, x: float, z: float, yaw: float) -> void:
	var part := "%d/Base" % floor_idx
	var origin := Vector3(x, FLOOR_Y[floor_idx], z)
	var turn := Basis(Vector3.UP, yaw)
	var wood := _on(part, "wood")
	wood.box(Transform3D(turn, origin + Vector3.UP * 0.76), Vector3(1.8, 0.08, 0.86))
	for corner: Vector2 in [Vector2(-0.8, -0.34), Vector2(0.8, -0.34), Vector2(-0.8, 0.34), Vector2(0.8, 0.34)]:
		wood.box(Transform3D(turn, origin + turn * Vector3(corner.x, 0.37, corner.y)), Vector3(0.1, 0.74, 0.1))
	_open_book(part, origin + turn * Vector3(0.0, 0.83, 0.08), yaw)
	_candle(part, origin + turn * Vector3(-0.68, 0.8, -0.2), 0.22)
	_candle(part, origin + turn * Vector3(0.72, 0.8, -0.24), 0.14)
	for i in 3:
		_on(part, "cloth").box(Transform3D(turn * Basis(Vector3.UP, 0.25 * i), origin + turn * Vector3(0.5, 0.83 + 0.07 * i, 0.14)),
				Vector3(0.32, 0.065, 0.24), BOOK_COLORS[(i * 3 + int(x)) % BOOK_COLORS.size()])
	_solid_turned(origin, Vector3(1.8, 0.8, 0.86), yaw, false)
	_lamp(origin + Vector3.UP * 1.5, floor_idx, EMBER, 1.3, 6.0)


## A leather chair whose sitter looks along `yaw`.
func _chair(floor_idx: int, x: float, z: float, yaw: float) -> void:
	var part := "%d/Base" % floor_idx
	var origin := Vector3(x, FLOOR_Y[floor_idx], z)
	var turn := Basis(Vector3.UP, yaw)
	var cloth := _on(part, "cloth")
	cloth.box(Transform3D(turn, origin + Vector3.UP * 0.34), Vector3(0.62, 0.24, 0.6), LEATHER)
	cloth.box(Transform3D(turn, origin + turn * Vector3(0.0, 0.72, -0.28)), Vector3(0.66, 0.8, 0.14), LEATHER.lightened(0.06))
	for side: float in [-0.32, 0.32]:
		cloth.box(Transform3D(turn, origin + turn * Vector3(side, 0.52, 0.0)), Vector3(0.12, 0.22, 0.58), LEATHER.darkened(0.1))
		for end: float in [-0.24, 0.24]:
			_on(part, "wood").box(Transform3D(turn, origin + turn * Vector3(side * 0.85, 0.11, end)), Vector3(0.07, 0.22, 0.07))
	_solid_round(x, z, 0.33, origin.y, origin.y + 1.1, false)


func _lectern(floor_idx: int, x: float, z: float, yaw: float) -> void:
	var part := "%d/Base" % floor_idx
	var foot := Vector3(x, FLOOR_Y[floor_idx], z)
	var turn := Basis(Vector3.UP, yaw)
	_on(part, "trim").lathe(Transform3D(Basis.IDENTITY, foot), [Vector2(0.3, 0.0), Vector2(0.3, 0.1), Vector2(0.12, 0.2),
			Vector2(0.09, 0.8), Vector2(0.2, 0.95), Vector2(0.0, 0.95)], 8)
	_on(part, "wood").box(Transform3D(turn * Basis(Vector3.RIGHT, 0.45), foot + Vector3.UP * 1.0), Vector3(0.62, 0.05, 0.46))
	_open_book(part, foot + Vector3.UP * 1.05, yaw, 0.45)
	_solid_round(x, z, 0.3, foot.y, foot.y + 1.1, false)


func _armor_stand(floor_idx: int, x: float, z: float, yaw: float) -> void:
	var part := "%d/Base" % floor_idx
	var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(x, FLOOR_Y[floor_idx], z))
	_on(part, "wood").box(xf * Transform3D(Basis.IDENTITY, Vector3(0.0, 0.45, 0.0)), Vector3(0.08, 0.9, 0.08))
	_on(part, "wood").box(xf * Transform3D(Basis.IDENTITY, Vector3(0.0, 0.04, 0.0)), Vector3(0.5, 0.08, 0.5))
	var iron := _on(part, "iron")
	iron.lathe(xf, [Vector2(0.17, 0.72), Vector2(0.24, 1.08), Vector2(0.2, 1.24), Vector2(0.06, 1.3)], 10)
	iron.lathe(xf, [Vector2(0.12, 1.32), Vector2(0.14, 1.46), Vector2(0.1, 1.6), Vector2(0.0, 1.66)], 10)
	_on(part, "cloth").box(xf * Transform3D(Basis.IDENTITY, Vector3(0.0, 0.88, 0.22)), Vector3(0.22, 0.5, 0.03), INDIGO)
	_on(part, "cloth").box(xf * Transform3D(Basis.IDENTITY, Vector3(0.0, 1.7, -0.02)), Vector3(0.04, 0.18, 0.26), CRIMSON)
	_solid_round(x, z, 0.28, xf.origin.y, xf.origin.y + 1.7, false)


# Ground floor

func _build_ground_floor() -> void:
	var top := F2 - SLAB
	# Hall, barracks and the corridor that joins them.
	_wall(1, "1/Tall", true, -20.2, 0.4, 13.0, 22.4, top, [[18.0, 2.8, 3.1]])
	_wall(1, "1/Tall", false, 22.2, 0.4, -20.0, -12.6, top, [[-18.0, 2.6, 3.0]])
	_wall(1, "1/Tall", false, 12.8, 0.4, -27.4, -17.4, top, [[-24.8, 1.8, 2.6], [-18.8, 1.7, 2.6]])
	_wall(1, "1/Tall", true, -17.5, 0.2, 8.6, 12.6, top)

	for spot: Vector2 in [Vector2(17.4, -14.2), Vector2(20.7, -14.2), Vector2(20.6, -19.3), Vector2(15.9, -19.4),
			Vector2(15.2, -23.8), Vector2(20.8, -23.8)]:
		_pillar(1, spot.x, spot.y)
	for z: float in [-14.2, -19.2]:
		_rib(1, Vector2(13.3, z), Vector2(22.0, z), 2.5)
	_rib(1, Vector2(13.3, -14.2), Vector2(22.0, -19.2), 2.5, 0.2)
	_rib(1, Vector2(13.3, -19.2), Vector2(22.0, -14.2), 2.5, 0.2)
	for x: float in [15.2, 18.0, 20.8]:
		_rib(1, Vector2(x, -27.4), Vector2(x, -20.4), 2.3)
	_rib(1, Vector2(15.2, -27.4), Vector2(20.8, -20.4), 2.3, 0.18)
	_rib(1, Vector2(20.8, -27.4), Vector2(15.2, -20.4), 2.3, 0.18)
	for z: float in [-15.4, -20.6]:
		_rib(1, Vector2(22.4, z), Vector2(27.4, z), 2.3)
	for z: float in [-19.6, -22.4, -25.4]:
		_rib(1, Vector2(8.6, z), Vector2(12.6, z), 2.6, 0.2, "wood")

	_rug(1, Rect2(13.8, -18.0, 2.4, 5.6), CRIMSON)
	_rug(1, Rect2(17.0, -26.8, 2.0, 6.0), INDIGO)
	_art = "A"
	_chandelier(1, 17.4, -16.6, F1 + 3.0, 1.15, 10)
	_chandelier(1, 18.0, -23.8, F1 + 3.1, 0.8, 6)
	_art = ""
	_chandelier(1, 10.7, -22.2, F1 + 3.1, 0.6, 5)
	_lectern(1, 14.6, -19.2, 0.0)
	_bench(1, 21.7, -15.4, false)
	_art = "A"
	_bench(1, 19.0, -13.0, true)
	_art = ""

	_art = "A"
	for x: float in [14.2, 20.3]:
		_banner("1/Tall", Vector3(x if x > 15.0 else 13.7, F1 + 3.4, -20.0), Vector3.BACK, 0.8, 1.7, INDIGO if x < 15.0 else CRIMSON)
	for z: float in [-13.8, -16.0]:
		_banner("1/Tall", Vector3(22.0, F1 + 3.4, z), Vector3.LEFT, 0.8, 1.7, INDIGO if z < -15.0 else CRIMSON)
	_banner("1/WallS", Vector3(12.4, F1 + 3.7, -11.66), Vector3.BACK, 0.9, 2.1, INDIGO)
	_banner("1/WallS", Vector3(17.6, F1 + 3.7, -11.66), Vector3.BACK, 0.9, 2.1, CRIMSON)
	_banner("1/WallE", Vector3(28.0, F1 + 3.6, -15.0), Vector3.RIGHT, 0.9, 1.9, INDIGO)
	_banner("1/WallE", Vector3(28.0, F1 + 3.6, -21.0), Vector3.RIGHT, 0.9, 1.9, INDIGO)
	_art = ""

	_sconce(1, "1/Tall", Vector3(16.3, F1 + 2.0, -20.4), Vector3.FORWARD)
	_sconce(1, "1/Tall", Vector3(19.8, F1 + 2.0, -20.4), Vector3.FORWARD)
	_sconce(1, "1/Tall", Vector3(22.4, F1 + 2.0, -15.4), Vector3.RIGHT)
	_art = "A"
	_sconce(1, "1/WallE", Vector3(27.4, F1 + 2.0, -20.6), Vector3.LEFT)
	_sconce(1, "1/WallN", Vector3(16.2, F1 + 2.1, -27.4), Vector3.BACK)
	_sconce(1, "1/WallN", Vector3(19.8, F1 + 2.1, -27.4), Vector3.BACK)
	# Torches at the three gates light the way in from outside.
	for pair: Array in [["1/WallS", Vector3(12.9, F1 + 2.0, -12.0), Vector3.BACK], ["1/WallS", Vector3(17.1, F1 + 2.0, -12.0), Vector3.BACK],
			["1/WallE", Vector3(28.0, F1 + 2.0, -16.3), Vector3.RIGHT], ["1/WallN", Vector3(16.3, F1 + 2.0, -28.0), Vector3.FORWARD]]:
		_sconce(0, pair[0], pair[1], pair[2])

	# A raised portcullis in the great arch.
	var iron := _on("1/WallS", "iron")
	for i in 7:
		var x := 15.0 + (i - 3) * 0.42
		iron.bar(Vector3(x, F1 + 2.85, -12.3), Vector3(x, F1 + 3.6, -12.3), 0.06)
	iron.bar(Vector3(13.6, F1 + 3.05, -12.3), Vector3(16.4, F1 + 3.05, -12.3), 0.06)
	_art = ""

	_build_barracks()
	_build_cloister()


## Two beds above each other, their long side along a wall at `west`.
func _bunk(west: float, z: float, half := 1.0) -> void:
	var wood := _on("1/Base", "wood")
	var plank := _on("1/Base", "plank")
	var cloth := _on("1/Base", "cloth")
	for y: float in [0.35, 1.25]:
		plank.block(west + 0.04, F1 + y, z - half, west + 0.95, F1 + y + 0.1, z + half)
		cloth.block(west + 0.1, F1 + y + 0.1, z - half + 0.08, west + 0.9, F1 + y + 0.22, z + half - 0.08, INDIGO if y < 1.0 else CRIMSON)
		cloth.block(west + 0.15, F1 + y + 0.22, z - half + 0.12, west + 0.85, F1 + y + 0.32, z - half + 0.5, CREAM)
	for corner: Vector2 in [Vector2(0.08, -half), Vector2(0.92, -half), Vector2(0.08, half), Vector2(0.92, half)]:
		var post := Vector2(west, z) + corner
		wood.block(post.x - 0.05, F1, post.y - 0.05, post.x + 0.05, F1 + 1.75, post.y + 0.05)
	_solid_box(west, z - half - 0.05, west + 0.98, z + half + 0.05, F1, F1 + 1.7, false)


func _build_barracks() -> void:
	_art = "A"
	for z: float in [-20.4, -23.0, -25.9]:
		_bunk(8.6, z)
	_art = ""
	var wood := _on("1/Base", "wood")
	# Weapon rack: halberds, swords and round shields.
	for z: float in [-22.4]:
		wood.block(12.3, F1 + 0.3, z - 1.1, 12.6, F1 + 0.4, z + 1.1)
		wood.block(12.42, F1 + 1.3, z - 1.1, 12.6, F1 + 1.4, z + 1.1)
		var iron := _on("1/Base", "iron")
		for i in 6:
			var at := z - 0.95 + i * 0.38
			if i % 2 == 0:
				wood.bar(Vector3(12.36, F1 + 0.35, at), Vector3(12.5, F1 + 2.3, at), 0.05)
				iron.box(Transform3D(Basis.IDENTITY, Vector3(12.49, F1 + 2.2, at + 0.1)), Vector3(0.04, 0.3, 0.24))
				iron.lathe(Transform3D(Basis.IDENTITY, Vector3(12.5, F1 + 2.3, at)), [Vector2(0.04, 0.0), Vector2(0.0, 0.3)], 5)
			else:
				iron.bar(Vector3(12.38, F1 + 0.4, at), Vector3(12.46, F1 + 1.25, at), 0.06)
				_on("1/Base", "gold").box(Transform3D(Basis.IDENTITY, Vector3(12.46, F1 + 1.27, at)), Vector3(0.06, 0.05, 0.24))
				wood.bar(Vector3(12.46, F1 + 1.28, at), Vector3(12.48, F1 + 1.5, at), 0.05)
		_solid_box(12.28, z - 1.1, 12.6, z + 1.1, F1, F1 + 2.2, false)
	_art = "A"
	_armor_stand(1, 9.0, -18.1, 0.6)
	_art = ""
	_armor_stand(1, 12.2, -27.0, -0.4)
	_art = "A"
	_bench(1, 10.8, -27.1, true, 1.6)
	_art = ""
	# The oath, cut into a plaque by the barracks door.
	_on("1/Base", "trim").block(10.7, F1 + 0.6, -17.72, 11.7, F1 + 1.0, -17.6)
	var plate := _on("1/Tall", "trim")
	plate.block(10.6, F1 + 1.1, -17.7, 11.8, F1 + 2.0, -17.6)
	for i in 5:
		_on("1/Tall", "gold").block(10.75, F1 + 1.28 + 0.13 * i, -17.72, 11.65 - 0.12 * (i % 2), F1 + 1.32 + 0.13 * i, -17.69)


func _build_cloister() -> void:
	# Scroll cases and sealed crates of the public archive.
	_bookshelf(1, Vector2(21.4, -27.15), 1.8, 0.44, 2.4, 0.0)
	_art = "A"
	_bookshelf(1, Vector2(14.1, -27.15), 1.9, 0.44, 2.4, 0.0)
	_bookshelf(1, Vector2(27.15, -15.9), 1.0, 0.44, 2.4, -PI / 2.0)
	_art = ""
	for crate: Array in [[22.9, -13.1, 0.7], [23.6, -13.0, 0.5], [22.9, -13.9, 0.5]]:
		var half: float = crate[2] * 0.5
		_on("1/Base", "plank").block(crate[0] - half, F1, crate[1] - half, crate[0] + half, F1 + crate[2], crate[1] + half)
		_on("1/Base", "iron").block(crate[0] - half - 0.02, F1 + half - 0.05, crate[1] - half - 0.02, crate[0] + half + 0.02,
				F1 + half + 0.05, crate[1] + half + 0.02)
		_solid_box(crate[0] - half, crate[1] - half, crate[0] + half, crate[1] + half, F1, F1 + crate[2], false)
	_rug(1, Rect2(24.8, -14.4, 2.0, 1.6), INDIGO)
	_bench(1, 23.0, -21.0, true, 1.0)


# Second floor

func _build_library() -> void:
	var top := F3 - SLAB
	# The hidden vault: a wall that reads as shelving, with a narrow gap behind an open leaf.
	_wall(2, "2/Tall", false, 23.2, 0.4, -16.8, -12.6, top, [[-14.8, 1.2, 2.5]], "wood")
	_wall(2, "2/Tall", true, -17.0, 0.4, 23.0, 27.4, top)
	_bookshelf(2, Vector2(22.82, -16.15), 1.4, 0.36, 3.8, -PI / 2.0)
	_bookshelf(2, Vector2(22.82, -13.4), 1.55, 0.36, 3.8, -PI / 2.0)
	_bookshelf(2, Vector2(24.05, -13.72), 1.2, 0.28, 2.6, -0.45)

	for z: float in [-19.2, -21.6, -24.0]:
		_bookshelf(2, Vector2(11.1, z), 4.4, 0.7, 3.8, 0.0, true)
	for z: float in [-19.4, -21.8]:
		_bookshelf(2, Vector2(21.1, z), 2.2, 0.7, 3.8, 0.0, true)
	_art = "A"
	_bookshelf(2, Vector2(12.6, -27.14), 6.6, 0.44, 3.8, 0.0)
	_bookshelf(2, Vector2(20.9, -27.14), 2.0, 0.44, 3.8, 0.0)
	_bookshelf(2, Vector2(17.0, -12.84), 2.6, 0.44, 3.8, PI)
	_bookshelf(2, Vector2(21.2, -12.84), 2.6, 0.44, 3.8, PI)
	_ladder(2, Vector2(12.4, -26.2), Vector2(0.0, -1.0))
	_art = ""
	_ladder(2, Vector2(10.6, -20.45), Vector2(0.0, 1.0))
	_ladder(2, Vector2(20.6, -20.65), Vector2(0.0, 1.0))
	_art = "A"
	_ladder(2, Vector2(21.4, -13.75), Vector2(0.0, 1.0))
	_art = ""

	_desk(2, 15.8, -19.4, 0.0)
	_desk(2, 15.8, -22.6, 0.0)
	_desk(2, 25.4, -20.6, 0.0)
	_chair(2, 15.8, -20.4, 0.0)
	_chair(2, 15.8, -23.6, 0.0)
	_chair(2, 25.4, -21.6, 0.0)
	_chair(2, 20.2, -16.8, 2.4)
	_chair(2, 21.7, -17.2, -2.6)
	_rug(2, Rect2(16.9, -26.6, 2.2, 12.6), INDIGO)
	_rug(2, Rect2(19.4, -17.9, 3.0, 2.4), CRIMSON)
	_rug(2, Rect2(24.2, -21.4, 2.6, 3.2), CRIMSON)
	_art = "A"
	_chandelier(2, 18.0, -17.4, F2 + 2.9, 1.0, 8)
	_chandelier(2, 18.0, -23.4, F2 + 2.9, 1.0, 8)
	_art = ""
	_chandelier(2, 25.4, -19.4, F2 + 3.0, 0.6, 5)
	for z: float in [-26.0, -23.4, -20.4, -17.4, -14.6]:
		_on("2/Ceiling", "wood").block(8.6, top - 0.3, z - 0.15, 27.4, top, z + 0.15)
	for x: float in [16.6, 19.4]:
		_on("2/Ceiling", "wood").block(x - 0.14, top - 0.46, -27.4, x + 0.14, top - 0.2, -12.6)

	# Arched gallery railing beside the stair tower.
	var rail := _on("2/Base", "wood")
	for side: float in [16.6]:
		rail.block(side - 0.05, F2 + 0.9, -14.6, side + 0.05, F2 + 1.0, -13.3)
		for i in 5:
			rail.block(side - 0.04, F2, -14.55 + 0.29 * i, side + 0.04, F2 + 0.9, -14.47 + 0.29 * i)
		_solid_box(side - 0.08, -14.62, side + 0.08, -13.1, F2, F2 + 1.0, false)
	_art = "A"
	_banner("2/WallN", Vector3(16.3, F2 + 3.3, -27.4), Vector3.BACK, 0.6, 1.5, CRIMSON)
	_banner("2/WallN", Vector3(19.7, F2 + 3.3, -27.4), Vector3.BACK, 0.6, 1.5, CRIMSON)
	_art = ""

	# Treasure alcove.
	_rug(2, Rect2(25.5, -15.9, 1.7, 2.2), CRIMSON)
	_pedestal(26.9, -16.3)
	_art = "A"
	_pedestal(26.9, -13.1)
	_art = ""
	_lamp(Vector3(26.0, F2 + 1.9, -14.8), 2, Color(0.72, 0.5, 1.0), 1.7, 6.0)


func _pedestal(x: float, z: float) -> void:
	_solid_round(x, z, 0.26, F2, F2 + 1.0, false)
	_on("2/Base", "trim").lathe(Transform3D(Basis.IDENTITY, Vector3(x, F2, z)),
			[Vector2(0.26, 0.0), Vector2(0.2, 0.12), Vector2(0.2, 0.8), Vector2(0.26, 0.9), Vector2(0.0, 0.9)], 8)
	_on("2/Base", "glow").ball(Vector3(x, F2 + 1.08, z), 0.15, Color("a86bff"), 10)


# Third floor

func _build_sanctum() -> void:
	for spot: Vector2 in [Vector2(14.4, -17.2), Vector2(21.6, -16.2), Vector2(23.6, -21.2), Vector2(16.6, -23.6),
			Vector2(25.2, -16.2)]:
		_pillar(3, spot.x, spot.y, 0.34, "marble")
	_rib(3, Vector2(14.4, -17.2), Vector2(23.6, -21.2), 2.8, 0.24)
	_rib(3, Vector2(21.6, -16.2), Vector2(16.6, -23.6), 2.8, 0.24)
	_rib(3, Vector2(14.4, -17.2), Vector2(21.6, -16.2), 2.8, 0.24)
	_rib(3, Vector2(16.6, -23.6), Vector2(23.6, -21.2), 2.8, 0.24)
	_rib(3, Vector2(8.6, -22.0), Vector2(15.0, -22.0), 2.8, 0.24)
	_rib(3, Vector2(21.6, -16.2), Vector2(21.6, -12.6), 2.8, 0.2)
	_rib(3, Vector2(25.2, -16.2), Vector2(25.2, -12.6), 2.8, 0.2)
	_build_dais()
	_build_vault()

	for pair: Array in [[lore_spot("lore_warning"), 0], [lore_spot("lore_vault"), 1]]:
		_art = "A"
		_build_oracle(pair[0], pair[1])
		_art = ""
		_solid_round(pair[0].x, pair[0].y, 0.34, F3, F3 + 1.8, false)

	# Crystal reliquaries on either side of the orb.
	for spot: Array in [[Vector2(20.7, -21.6), Color("a45cff")], [Vector2(15.5, -18.1), Color("3f7dff")]]:
		var at: Vector2 = spot[0]
		_on("3/Base", "trim").lathe(Transform3D(Basis.IDENTITY, Vector3(at.x, F3, at.y)), [Vector2(0.34, 0.0), Vector2(0.34, 0.12),
				Vector2(0.22, 0.24), Vector2(0.22, 0.7), Vector2(0.34, 0.82), Vector2(0.0, 0.82)], 8)
		for i in 5:
			var lean := Basis(_ray(i * 1.3), 0.32 * float(i > 0))
			_on("3/Base", "glow").lathe(Transform3D(lean, Vector3(at.x, F3 + 0.8, at.y) + _ray(i * 1.3 + 1.6) * 0.1 * float(i > 0)),
					[Vector2(0.07, 0.0), Vector2(0.09, 0.35 - 0.04 * i), Vector2(0.0, 0.62 - 0.07 * i)], 6,
					(spot[1] as Color).lightened(0.09 * (i % 3)))
		_solid_round(at.x, at.y, 0.32, F3, F3 + 1.4, false)

	_brazier(3, 23.0, -13.4)
	_brazier(3, 9.3, -16.0)
	_brazier(3, 15.6, -26.9)
	_brazier(3, 15.4, -13.0)
	_rug(3, Rect2(17.0, -18.2, 2.0, 4.8), INDIGO)
	_art = "A"
	_bench(3, 19.4, -13.1, true)
	_bench(3, 26.9, -14.6, false)
	for x: float in [16.4, 19.7]:
		_banner("3/WallN", Vector3(x, F3 + 3.6, -27.4), Vector3.BACK, 0.8, 2.1, INDIGO)
	_banner("3/Tall", Vector3(9.8, F3 + 3.4, -15.2), Vector3.FORWARD, 0.8, 1.9, CRIMSON)
	_banner("3/Tall", Vector3(14.6, F3 + 3.4, -15.2), Vector3.FORWARD, 0.8, 1.9, CRIMSON)
	_art = ""

	# A brass telescope on the overlook.
	var gold := _on("3/Base", "gold")
	var pivot := Vector3(10.0, F3 + 1.15, -13.0)
	for i in 3:
		_on("3/Base", "wood").bar(pivot, Vector3(pivot.x, F3, pivot.z) + _ray(TAU * i / 3.0) * 0.32, 0.05)
	gold.bar(pivot + Vector3(0.12, -0.2, -0.35), pivot + Vector3(-0.2, 0.32, 0.6), 0.13)
	gold.bar(pivot + Vector3(-0.2, 0.32, 0.6), pivot + Vector3(-0.26, 0.42, 0.78), 0.19)
	_solid_round(pivot.x, pivot.z, 0.3, F3, F3 + 1.3, false)


func lore_spot(id: String) -> Vector2:
	for entry in LORE:
		if entry.id == id:
			return Vector2(entry.pos.x, entry.pos.z)
	return Vector2.ZERO


func _build_dais() -> void:
	var foot := Transform3D(Basis.IDENTITY, DAIS)
	_art = "A"
	_on("3/Base", "trim").lathe(foot, [Vector2(2.1, 0.0), Vector2(2.1, 0.03), Vector2(1.5, 0.035)], 28)
	_on("3/Base", "gold").lathe(foot, [Vector2(1.62, 0.036), Vector2(1.56, 0.05), Vector2(1.5, 0.036)], 28)
	_on("3/Base", "marble").lathe(foot, [Vector2(1.5, 0.0), Vector2(1.46, 0.2), Vector2(1.15, 0.22), Vector2(1.12, 0.42), Vector2(0.0, 0.42)], 28)
	_on("3/Base", "trim").lathe(foot, [Vector2(0.62, 0.42), Vector2(0.55, 0.55), Vector2(0.26, 0.7), Vector2(0.24, 1.05),
			Vector2(0.5, 1.22), Vector2(0.5, 1.3), Vector2(0.0, 1.3)], 12)
	for i in 8:
		_candle("3/Base", DAIS + _ray(TAU * (i + 0.5) / 8.0) * 1.3 + Vector3.UP * 0.2, 0.18)
	_art = ""
	_solid_round(DAIS.x, DAIS.z, 1.5, F3, F3 + 1.3, false)
	_solid_round(DAIS.x, DAIS.z, 0.5, F3 + 0.4, F3 + 2.2)

	_art = "A"
	var floor_node: Node3D = _parts.Floor3
	_orb = _new_part("Orb", floor_node, DAIS + Vector3.UP * 1.85)
	_on("Orb", "flame").ball(Vector3.ZERO, 0.42, Color("ffc659"), 20)
	for i in 6:
		_on("Orb", "glow").bar(_ray(TAU * i / 6.0) * 0.425 + Vector3.DOWN * 0.1, _ray(TAU * i / 6.0 + 0.7) * 0.425 + Vector3.UP * 0.12, 0.018, Color("fff3c4"))
	for i in 3:
		var ring := "Ring%d" % i
		_rings.append(_new_part(ring, floor_node, _orb.position))
		var radius := 0.62 + 0.17 * i
		_on(ring, "gold").hoop(Transform3D.IDENTITY, radius, 0.028, 32)
		for j in 6:
			_on(ring, "gold").box(Transform3D(Basis(Vector3.UP, -TAU * j / 6.0), _ray(TAU * j / 6.0) * radius), Vector3(0.1, 0.1, 0.03))
		_on(ring, "glow").ball(_ray(1.1 * i) * radius, 0.07, CYAN, 8)
	_lamp(DAIS + Vector3.UP * 2.6, 3, Color(1.0, 0.8, 0.42), 2.4, 10.0)
	_art = ""
	_new_part("Shaft", _parts["3/Ceiling"], DAIS)
	_on("Shaft", "shaft").lathe(Transform3D.IDENTITY, [Vector2(1.45, 0.45), Vector2(0.85, ROOF - SLAB - F3)], 20)
	_on("Shaft", "shaft").lathe(Transform3D.IDENTITY, [Vector2(0.9, 0.45), Vector2(0.5, ROOF - SLAB - F3)], 16)
	_on("3/Ceiling", "glow").lathe(foot, [Vector2(0.0, ROOF - SLAB - F3 - 0.04), Vector2(0.86, ROOF - SLAB - F3 - 0.03)], 20, CYAN)
	_on("3/Ceiling", "gold").hoop(Transform3D(Basis.IDENTITY, DAIS + Vector3.UP * (ROOF - SLAB - F3 - 0.05)), 0.94, 0.08, 20)


func _build_vault() -> void:
	# Bars to the east, a rope and a line of runes to the south.
	var iron := _on("3/Base", "iron")
	for i in 18:
		var z := -27.3 + i * 0.31
		iron.bar(Vector3(15.1, F3, z), Vector3(15.1, F3 + 2.3, z), 0.045)
	for y: float in [0.15, 1.2, 2.3]:
		iron.bar(Vector3(15.1, F3 + y, -27.4), Vector3(15.1, F3 + y, -22.0), 0.08)
	_solid_box(15.04, -27.4, 15.16, -22.0, F3, F3 + 2.3, false)
	var gold := _on("3/Base", "gold")
	var cloth := _on("3/Base", "cloth")
	for run: Array in [[8.8, 10.9], [13.1, 15.1]]:
		for x: float in run:
			gold.lathe(Transform3D(Basis.IDENTITY, Vector3(x, F3, -22.0)), [Vector2(0.16, 0.0), Vector2(0.14, 0.05), Vector2(0.035, 0.09),
					Vector2(0.035, 0.92), Vector2(0.07, 0.97), Vector2(0.0, 1.06)], 8)
		var last := Vector3(run[0], F3 + 0.88, -22.0)
		for i in range(1, 9):
			var t := i / 8.0
			var here := Vector3(lerpf(run[0], run[1], t), F3 + 0.88 - 0.26 * sin(PI * t), -22.0)
			cloth.bar(last, here, 0.07, CRIMSON.lightened(0.1))
			last = here
		_solid_box(run[0] - 0.1, -22.08, run[1] + 0.1, -21.92, F3, F3 + 1.0, false)
	var glow := _on("3/Base", "glow")
	glow.block(10.95, F3 + 0.012, -22.06, 13.05, F3 + 0.022, -22.0, Color("ff4a63"))
	for i in 7:
		var x := 11.2 + i * 0.27
		glow.box(Transform3D(Basis(Vector3.UP, 0.8 * (i % 3)), Vector3(x, F3 + 0.02, -22.25)), Vector3(0.14, 0.012, 0.035), Color("ff6d5c"))
		glow.box(Transform3D(Basis(Vector3.UP, 1.1 + 0.6 * (i % 2)), Vector3(x, F3 + 0.02, -22.25)), Vector3(0.1, 0.012, 0.03), Color("ff6d5c"))
	_rug(3, Rect2(9.4, -26.8, 5.0, 1.6), CRIMSON)
	_art = "A"
	_bookshelf(3, Vector2(8.86, -23.6), 2.2, 0.44, 3.2, PI / 2.0)
	_art = ""
	_lamp(Vector3(12.0, F3 + 2.4, -25.4), 3, Color(1.0, 0.56, 0.4), 1.6, 7.0)


## A hooded scholar in star-embroidered robes. The band over the eyes is starlight.
func _build_oracle(at: Vector2, which: int) -> void:
	var title := "Oracle%d" % (which + 1)
	var node := _new_part(title, _parts.Floor3, Vector3(at.x, F3, at.y))
	_oracles.append(node)
	var robe: Color = [Color("3a2f8f"), Color("5a2a78")][which]
	var cloth := _on(title, "cloth")
	var gold := _on(title, "gold")
	var here := Transform3D.IDENTITY
	cloth.lathe(here, [Vector2(0.40, 0.0), Vector2(0.36, 0.12), Vector2(0.27, 0.62), Vector2(0.23, 0.95), Vector2(0.27, 1.2),
			Vector2(0.24, 1.33), Vector2(0.10, 1.42)], 16, robe)
	cloth.lathe(here, [Vector2(0.415, 0.0), Vector2(0.385, 0.09)], 16, GOLD)
	cloth.lathe(here, [Vector2(0.33, 1.08), Vector2(0.31, 1.24), Vector2(0.17, 1.42)], 16, robe.lightened(0.12))
	gold.lathe(here, [Vector2(0.235, 0.92), Vector2(0.25, 0.95), Vector2(0.24, 1.0)], 16)
	# Hood with a dark opening.
	cloth.lathe(Transform3D(Basis(Vector3.RIGHT, -0.12), Vector3(0.0, 1.36, -0.02)), [Vector2(0.15, 0.0), Vector2(0.2, 0.12),
			Vector2(0.19, 0.26), Vector2(0.12, 0.38), Vector2(0.0, 0.47)], 14, robe.lightened(0.05))
	cloth.ball(Vector3(0.0, 1.53, 0.075), 0.135, Color("140f26"), 12, 1.15)
	_on(title, "glow").box(Transform3D(Basis.IDENTITY, Vector3(0.0, 1.56, 0.195)), Vector3(0.17, 0.035, 0.03), CYAN)
	cloth.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.74, 0.27)), Vector3(0.13, 0.86, 0.03), CREAM)
	for i in 4:
		gold.box(Transform3D(Basis(Vector3.BACK, PI / 4.0), Vector3(0.0, 0.42 + 0.2 * i, 0.295)), Vector3(0.06, 0.06, 0.02))
	for side: float in [-1.0, 1.0]:
		var shoulder := Vector3(0.25 * side, 1.2, 0.0)
		var hand := Vector3(0.17 * side, 0.95, 0.36)
		var along := (hand - shoulder).normalized()
		var turn := Basis(Quaternion(Vector3.UP, along))
		var length := shoulder.distance_to(hand)
		cloth.lathe(Transform3D(turn, shoulder), [Vector2(0.075, 0.0), Vector2(0.095, length * 0.6), Vector2(0.14, length)], 10, robe)
		cloth.lathe(Transform3D(turn, shoulder), [Vector2(0.142, length - 0.04), Vector2(0.142, length), Vector2(0.0, length)], 10, GOLD)
		cloth.ball(hand + along * 0.03, 0.05, Color("caa184"), 8)
	gold.hoop(Transform3D(Basis(Vector3.RIGHT, PI / 2.0), Vector3(0.0, 1.62, -0.2)), 0.29, 0.018, 24)
	for i in 8:
		var out := Vector3(cos(TAU * i / 8.0), sin(TAU * i / 8.0), 0.0)
		gold.bar(Vector3(0.0, 1.62, -0.2) + out * 0.3, Vector3(0.0, 1.62, -0.2) + out * 0.37, 0.022)
	var orb := "%sOrb" % title
	_new_part(orb, node, Vector3(0.0, 1.12, 0.52)).name = "Orb"
	_on(orb, "glow").ball(Vector3.ZERO, 0.085, [CYAN, Color("c79bff")][which], 12)
	_on(orb, "gold").hoop(Transform3D(Basis(Vector3.RIGHT, 0.5), Vector3.ZERO), 0.13, 0.008, 16)


# Roof and ramp

func _build_roof() -> void:
	_art = "A"
	for area: Rect2 in [Rect2(16.2, -28.0, 11.8, 16.0), Rect2(8.0, -28.0, 8.2, 13.2)]:
		_floor_sheet("Roof", "slate", area, ROOF + SLAB)
	var y := ROOF + SLAB
	var stone := _on("Roof", "stone")
	var trim := _on("Roof", "trim")
	var edge := 0.15
	var corners: Array[Vector2] = [Vector2(8.0 + edge, -28.0 + edge), Vector2(28.0 - edge, -28.0 + edge), Vector2(28.0 - edge, -12.0 - edge),
		Vector2(16.2, -12.0 - edge), Vector2(16.2, -14.95), Vector2(8.0 + edge, -14.95)]
	for i in corners.size():
		var a := corners[i]
		var b := corners[(i + 1) % corners.size()]
		_parapet("Roof", Vector3(a.x, y, a.y), Vector3(b.x, y, b.y))
		trim.bar(Vector3(a.x, y - 0.12, a.y), Vector3(b.x, y - 0.12, b.y), 0.4)

	# The great hipped roof with its spire.
	var slate := _on("Roof", "slate")
	var low := y + 0.35
	var ridge := 17.7
	stone.block(9.7, y, -26.6, 26.3, low, -15.9)
	var nw := Vector3(9.4, low, -26.9)
	var ne := Vector3(26.6, low, -26.9)
	var se := Vector3(26.6, low, -15.6)
	var sw := Vector3(9.4, low, -15.6)
	var west := Vector3(14.6, ridge, -21.25)
	var east := Vector3(21.4, ridge, -21.25)
	slate.quad(sw, se, east, west)
	slate.quad(ne, nw, west, east)
	slate.quad(se, ne, east, east)
	slate.quad(nw, sw, west, west)
	trim.bar(west, east, 0.22)
	for pair: Array in [[sw, west], [nw, west], [se, east], [ne, east]]:
		trim.bar(pair[0], pair[1], 0.18)
	var spire := Transform3D(Basis.IDENTITY, Vector3(DAIS.x, 0.0, DAIS.z))
	stone.lathe(spire, [Vector2(1.35, y), Vector2(1.35, 17.35)], 8)
	trim.lathe(spire, [Vector2(1.35, 17.2), Vector2(1.58, 17.35), Vector2(1.58, 17.5), Vector2(1.3, 17.5)], 8)
	slate.lathe(spire, [Vector2(1.55, 17.45), Vector2(0.85, 18.2), Vector2(0.3, 18.95), Vector2(0.05, 19.25)], 8)
	_on("Roof", "gold").lathe(spire, [Vector2(0.05, 19.2), Vector2(0.12, 19.28), Vector2(0.03, 19.36), Vector2(0.0, SPIRE_TOP)], 8)
	for i in 8:
		var out := _ray(TAU * (i + 0.5) / 8.0)
		var at := Vector3(DAIS.x, 16.35, DAIS.z) + out * 1.27
		var turn := Basis(Vector3.UP, atan2(out.x, out.z))
		_on("Roof", "glow").box(Transform3D(turn, at), Vector3(0.34, 0.95, 0.04), CYAN * 0.8)

	# Hanging turrets on the corners. The south-west one stops at the overlook.
	for spot: Vector2 in [Vector2(8.0, -28.0), Vector2(28.0, -28.0), Vector2(28.0, -12.0)]:
		_turret("Roof", spot, 16.0, true)
	_turret("3/Base", Vector2(8.0, -12.0), F3 + 1.2, false)
	_solid_round(8.0, -12.0, 0.85, F3, F3 + 1.6)
	_art = ""


func _turret(part: String, at: Vector2, top: float, roofed: bool) -> void:
	var xf := Transform3D(Basis.IDENTITY, Vector3(at.x, 0.0, at.y))
	_on(part, "trim").lathe(xf, [Vector2(0.0, 7.0), Vector2(0.35, 7.3), Vector2(0.4, 7.6), Vector2(0.7, 7.9), Vector2(0.84, 8.3)], 12)
	_on(part, "stone").lathe(xf, [Vector2(0.84, 8.3), Vector2(0.84, top)], 12)
	_on(part, "trim").lathe(xf, [Vector2(0.84, top - 0.25), Vector2(1.0, top - 0.1), Vector2(1.0, top + 0.05), Vector2(0.0, top + 0.05)], 12)
	for i in 4:
		var out := _ray(TAU * i / 4.0 + PI / 4.0)
		_on(part, "glow").box(Transform3D(Basis(Vector3.UP, atan2(out.x, out.z)), Vector3(at.x, top - 1.3, at.y) + out * 0.83),
				Vector3(0.16, 0.8, 0.05), Color("ffb14f"))
	if roofed:
		_on(part, "slate").lathe(xf, [Vector2(1.08, top), Vector2(0.55, top + 1.1), Vector2(0.15, top + 2.3), Vector2(0.0, top + 2.6)], 12)
		_on(part, "gold").lathe(xf, [Vector2(0.03, top + 2.5), Vector2(0.09, top + 2.65), Vector2(0.0, top + 3.0)], 6)
	else:
		for i in 3:
			_flame(part, Vector3(at.x, top + 0.05, at.y) + _ray(TAU * i / 3.0) * 0.1, 3.0)


func _build_ramp() -> void:
	var stone := _on("Ramp", "stone")
	var trim := _on("Ramp", "trim")
	_slope(trim, RAMP_X - RAMP_HALF, RAMP_X + RAMP_HALF, 0.005, RAMP_DECK)
	for side: float in [-1.0, 1.0]:
		var inner := RAMP_X + side * RAMP_CLEAR
		var outer := RAMP_X + side * RAMP_HALF
		_slope(stone, minf(inner, outer), maxf(inner, outer), 0.55, 0.95)
		for i in 5:
			var z := RAMP_TOP_Z - 0.7 - i * 1.05
			var y := _ramp_y(z)
			stone.block(minf(inner, outer), y + 0.3, z - 0.28, maxf(inner, outer), y + 1.05, z + 0.28)
			trim.block(minf(inner, outer) - 0.04, y + 1.05, z - 0.32, maxf(inner, outer) + 0.04, y + 1.13, z + 0.32)
		# Piers keep the way out of the lower gate open to both sides.
		stone.block(minf(inner, outer), 0.5, -30.75, maxf(inner, outer), _ramp_y(-30.75) - RAMP_DECK + 0.1, -30.2)
		_solid_box(minf(inner, outer), -30.75, maxf(inner, outer), -30.2, 0.5, _ramp_y(-30.2) - RAMP_DECK)
	stone.block(RAMP_X - RAMP_HALF + 0.05, 0.5, RAMP_FOOT_Z + 0.02, RAMP_X + RAMP_HALF - 0.05, RAMP_FOOT_Y - 0.05, -32.5)
	# Worn treads.
	for i in 14:
		var z := RAMP_TOP_Z - 0.3 - i * 0.38
		stone.box(Transform3D(Basis(Vector3.RIGHT, -atan2(F2 - RAMP_FOOT_Y, RAMP_TOP_Z - RAMP_FOOT_Z)), Vector3(RAMP_X, _ramp_y(z) + 0.005, z)),
				Vector3(RAMP_CLEAR * 2.0, 0.03, 0.12))
	for side: float in [-1.0, 1.0]:
		_flame("Ramp", Vector3(RAMP_X + side * 1.35, _ramp_y(-28.7) + 1.13, -28.7), 2.0)
	_lamp(Vector3(RAMP_X, F2 + 1.9, -28.9), 0, EMBER, 1.5, 7.0)


## A slab along the ramp whose top is `lift` above the walking line.
func _slope(batch: Batch, x0: float, x1: float, lift: float, thick: float) -> void:
	var a := Vector3(0.0, F2 + lift, RAMP_TOP_Z)
	var b := Vector3(0.0, RAMP_FOOT_Y + lift, RAMP_FOOT_Z)
	var left := Vector3(x0, 0.0, 0.0)
	var right := Vector3(x1, 0.0, 0.0)
	var drop := Vector3.DOWN * thick
	batch.quad(a + left, a + right, b + right, b + left)
	batch.quad(b + left + drop, b + right + drop, a + right + drop, a + left + drop)
	batch.quad(a + right + drop, b + right + drop, b + right, a + right)
	batch.quad(b + left + drop, a + left + drop, a + left, b + left)
	batch.quad(b + right + drop, b + left + drop, b + left, b + right)


# Version B: the bastion in the mountain

## Reads every model once. All of them or none: half a castle would be worse than version A.
func _load_models() -> bool:
	for title in MODELS:
		var model := Models.load_scene(MODEL_FILE % title)
		if not model:
			_drop_models()
			return false
		_models[title] = model
	return true


func _drop_models() -> void:
	for title: String in _models:
		(_models[title] as Node3D).free()
	_models.clear()


## Stands a copy of a model in the castle. Copies share their meshes.
func _place(model: String, title: String, parent: Node3D, at: Vector3, yaw := 0.0, size := 1.0) -> Node3D:
	var node := (_models[model] as Node3D).duplicate() as Node3D
	node.name = title
	node.transform = Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3.ONE * size), at)
	parent.add_child(node)
	_own(node)
	for piece: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
		for i in piece.mesh.get_surface_count():
			_triangles[_art] += (piece.mesh as ArrayMesh).surface_get_array_index_len(i) / 3
	return node


func _build_v2() -> void:
	_art = "B"
	_build_mountain()
	_build_hall_v2()
	_build_library_v2()
	_build_sanctum_v2()
	_art = ""
	_drop_models()


## The shell and the crags inside it, with the solids that belong to them. The models bring
## no collision of their own.
func _build_mountain() -> void:
	var mountain := _new_part("Mountain", self)
	var shell := _place("castle_mountain_envelope", "Envelope", mountain, MOUNTAIN)
	var crags := _place("castle_rock_interior", "RockInterior", mountain, MOUNTAIN)
	for scene: Node3D in [shell, crags]:
		for piece in scene.get_children():
			_parts[String(piece.name)] = piece
	_parts.CliffTurret = _place("castle_cliff_turret", "CliffTurret", mountain, CLIFF_TURRET)
	_parts.BalconyOverhang = _place("castle_balcony_overhang", "BalconyOverhang", mountain, OVERHANG)
	_new_part("Kerb", mountain)

	_mountain_wall(1, true, -12.3, WALL, 8.0, 28.0, [15.0])
	_mountain_wall(1, true, -27.7, WALL, 8.0, 28.0, [18.0])
	_mountain_wall(1, false, 27.7, WALL, -27.4, -12.6, [-18.0])
	_mountain_wall(1, false, 8.3, WALL, -27.4, -12.6)
	_mountain_wall(2, true, -12.3, WALL, 8.0, 28.0)
	_mountain_wall(2, true, -27.7, WALL, 8.0, 28.0, [18.0])
	_mountain_wall(2, false, 27.7, WALL, -27.4, -12.6)
	_mountain_wall(2, false, 8.3, WALL, -27.4, -12.6)
	_mountain_wall(3, true, -12.3, WALL, 16.4, 28.0)
	_mountain_wall(3, true, -27.7, WALL, 8.0, 28.0)
	_mountain_wall(3, false, 27.7, WALL, -27.4, -12.6)
	_mountain_wall(3, false, 8.3, WALL, -27.4, -14.8)
	_mountain_wall(3, true, -14.95, 0.6, 8.6, 16.4, [12.2])
	_mountain_wall(3, false, 16.2, 0.4, -14.8, -12.0)
	_parapet("Kerb", Vector3(8.0, F3, -12.15), Vector3(16.0, F3, -12.15))
	_parapet("Kerb", Vector3(8.15, F3, -14.8), Vector3(8.15, F3, -12.0))

	for crag: Array in CRAGS:
		for floor_idx: int in crag[0]:
			var base := FLOOR_Y[floor_idx]
			_solid_box(crag[1], crag[2], crag[3], crag[4], base, base + 2.4)
	for cliff in CLIFFS:
		_solid_box(cliff.position.x, cliff.position.y, cliff.end.x, cliff.end.y, 0.0, F2, false)
	_solid_round(CLIFF_TURRET.x, CLIFF_TURRET.z, 2.3, 0.0, F2, false)


## The solids of an outer wall whose stone is part of the mountain, with a gate at each of
## `gates`. The sanctum's walls leave a kerb for when their storey is cut away.
func _mountain_wall(floor_idx: int, along_x: bool, at: float, thick: float, from: float, to: float, gates: Array = []) -> void:
	var base := FLOOR_Y[floor_idx]
	var top := CEILING_Y[floor_idx]
	var side := thick * 0.5
	var start := from
	for gate: float in gates + [INF]:
		var end := minf(gate - PORTAL.x * 0.5, to)
		var a := _lay(along_x, start, at - side)
		var b := _lay(along_x, end, at + side)
		_solid_box(a.x, a.y, b.x, b.y, base, top)
		if floor_idx == 3:
			_on("Kerb", "stone").block(a.x, base, a.y, b.x, base + STUB - 0.1, b.y)
			_on("Kerb", "trim").block(a.x, base + STUB - 0.1, a.y, b.x, base + STUB, b.y)
		if gate == INF:
			break
		start = gate + PORTAL.x * 0.5
		a = _lay(along_x, end, at - side)
		b = _lay(along_x, start, at + side)
		_solid_box(a.x, a.y, b.x, b.y, base + PORTAL.y, top)


## Carries an inner wall on to the mountain's face, which stands a little further out.
func _fill(floor_idx: int, x0: float, z0: float, x1: float, z1: float, paint := "stone") -> void:
	var base := FLOOR_Y[floor_idx]
	_on("%d/Base" % floor_idx, paint).block(x0, base, z0, x1, base + STUB, z1)
	_on("%d/Tall" % floor_idx, paint).block(x0, base + STUB, z0, x1, CEILING_Y[floor_idx] - SLAB, z1)


## A crown hangs from the ceiling and lights the room from below its candles.
func _crown(floor_idx: int, title: String, x: float, z: float, y: float, size: float, glow: float) -> void:
	_place("castle_chandelier", title, _parts["%d/Ceiling" % floor_idx], Vector3(x, y, z), 0.0, size)
	_lamp(Vector3(x, glow, z), floor_idx, EMBER, 2.2, 10.0)


## `out` points into the room, as for the plain banners.
func _tapestry(part: String, title: String, rod: Vector3, out: Vector3) -> void:
	_place("castle_banner", title, _parts[part], rod, atan2(out.x, out.z))


func _tall_case(part: String, title: String, x: float, z: float, yaw: float) -> void:
	var foot := Vector3(x, F2, z)
	_place("castle_bookshelf", title, _parts[part], foot, yaw)
	_solid_turned(foot, Vector3(2.4, 3.75, 0.62), yaw)


func _build_hall_v2() -> void:
	_fill(1, 22.0, -12.6, 22.4, -12.3)
	_fill(1, 12.6, -27.7, 13.0, -27.4)
	_fill(1, 8.3, -17.6, 8.6, -17.4)
	_crown(1, "HallCrown", 17.4, -16.6, F2 - SLAB, 0.9, F1 + 2.7)
	_crown(1, "GalleryCrown", 18.0, -23.8, F2 - SLAB, 0.75, F1 + 2.8)
	_tapestry("1/Tall", "HallBanner1", Vector3(13.7, F1 + 3.7, -19.94), Vector3.BACK)
	_tapestry("1/Tall", "HallBanner2", Vector3(21.4, F1 + 3.7, -19.94), Vector3.BACK)
	_tapestry("1/Tall", "HallBanner3", Vector3(21.94, F1 + 3.7, -15.5), Vector3.LEFT)
	_tapestry("1/Tall", "HallBanner4", Vector3(21.94, F1 + 3.7, -13.45), Vector3.LEFT)
	_sconce(1, "1/WallE", Vector3(27.7, F1 + 2.0, -21.2), Vector3.LEFT)
	_sconce(1, "1/WallN", Vector3(15.75, F1 + 2.1, -27.7), Vector3.BACK)
	_sconce(1, "1/WallN", Vector3(20.25, F1 + 2.1, -27.7), Vector3.BACK)
	# The gates carry their own lanterns.
	for at: Vector3 in [Vector3(15.0, F1 + 2.9, -11.4), Vector3(28.6, F1 + 2.7, -18.0), Vector3(18.0, F1 + 2.7, -28.6)]:
		_lamp(at, 0, EMBER, 1.4, 7.0)
	# The barracks fit between the crags.
	_bunk(8.91, -24.65)
	_bunk(8.91, -20.2, 0.85)
	_armor_stand(1, 9.75, -18.0, 0.3)
	_bench(1, 11.3, -26.9, true, 1.0)
	_bench(1, 18.6, -13.0, true)


func _build_library_v2() -> void:
	_fill(2, 23.0, -12.6, 23.4, -12.3, "wood")
	_fill(2, 27.4, -17.2, 27.7, -16.8)
	_crown(2, "LibraryCrown1", 18.0, -17.4, F3 - SLAB - 0.3, 0.8, F2 + 2.6)
	_crown(2, "LibraryCrown2", 18.0, -23.4, F3 - SLAB - 0.3, 0.8, F2 + 2.6)
	_tall_case("2/WallN", "TallCase1", 12.2, -26.8, 0.0)
	_tall_case("2/WallN", "TallCase2", 21.3, -27.35, 0.0)
	_tall_case("2/WallS", "TallCase3", 17.95, -12.6, PI)
	_pedestal(26.3, -13.3)


func _build_sanctum_v2() -> void:
	var floor_node: Node3D = _parts.Floor3
	var orb := _place("castle_scrying_orb", "ScryingOrb", floor_node, DAIS)
	for i in 3:
		_astrolabe.append(orb.get_node("AstrolabeRing%d" % (i + 1)))
	_solid_round(DAIS.x, DAIS.z, 0.5, F3 + 2.2, F3 + 2.9)
	_lamp(DAIS + Vector3.UP * 3.5, 3, Color(1.0, 0.8, 0.42), 2.4, 10.0)
	for id: String in ["lore_warning", "lore_vault"]:
		var at := lore_spot(id)
		var scholar := _place("oracle_scholar", "Scholar%d" % (_scholars.size() + 1), floor_node, Vector3(at.x, F3 + 0.01, at.y))
		var glow := scholar.get_node("OrbGlow") as Node3D
		glow.set_meta("rest", glow.position)
		_scholars.append(scholar)
	_tapestry("3/Tall", "SanctumBanner1", Vector3(9.6, F3 + 4.0, -15.37), Vector3.FORWARD)
	_tapestry("3/Tall", "SanctumBanner2", Vector3(14.9, F3 + 4.0, -15.37), Vector3.FORWARD)
	_tapestry("3/WallN", "SanctumBanner3", Vector3(16.4, F3 + 4.0, -27.64), Vector3.BACK)
	_tapestry("3/WallN", "SanctumBanner4", Vector3(19.7, F3 + 4.0, -27.64), Vector3.BACK)
	_bookshelf(3, Vector2(9.12, -24.65), 2.0, 0.44, 3.2, PI / 2.0)
	_bench(3, 18.5, -13.1, true)
	_bench(3, 27.0, -17.0, false, 1.4)


# What the reveal shows

func _build_traces() -> void:
	_new_part("Traces2", _parts.Floor2)
	_new_part("Traces3", _parts.Floor3)
	var seam := _on("Traces2", "trace")
	for z: float in [-15.42, -14.18]:
		seam.bar(Vector3(22.98, F2, z), Vector3(22.98, F2 + 2.0, z), 0.03)
	for i in 5:
		var y := F2 + 0.4 + 0.42 * i
		seam.bar(Vector3(22.6, y, -15.5), Vector3(22.6, y, -16.0 - 0.1 * (i % 3)), 0.02)
		seam.bar(Vector3(22.6, y, -14.1), Vector3(22.6, y, -13.6 + 0.1 * (i % 2)), 0.02)
	var trace := _on("Traces3", "trace")
	var lift := DAIS + Vector3.UP * 0.05
	for radius: float in [1.75, 2.4]:
		for i in 48:
			if i % 8 != 3:
				trace.bar(lift + _ray(TAU * i / 48.0) * radius, lift + _ray(TAU * (i + 1) / 48.0) * radius, 0.03)
	for i in 12:
		var a := TAU * i / 12.0
		trace.bar(lift + _ray(a) * 1.55, lift + _ray(a) * 2.4, 0.025)
		if i % 2 == 0:
			var bend := lift + _ray(a) * 3.0
			trace.bar(lift + _ray(a) * 2.4, bend, 0.025)
			trace.bar(bend, lift + _ray(a + 0.2) * 3.4, 0.025)
			trace.box(Transform3D(Basis.IDENTITY, lift + _ray(a + 0.2) * 3.4), Vector3(0.12, 0.02, 0.12))


## A small turning star over everything that can be read.
func _build_markers() -> void:
	for entry in LORE:
		var title: String = "Star_%s" % entry.id
		var lift := 0.75 if entry.floor == 3 else 0.62
		var node := _new_part(title, _parts["Floor%d" % entry.floor], entry.pos + Vector3.UP * lift)
		if entry.id == "lore_oath":
			node.position.z -= 0.25
		node.set_meta("rest", node.position.y)
		_on(title, "glow").lathe(Transform3D.IDENTITY, [Vector2(0.0, -0.11), Vector2(0.06, 0.0), Vector2(0.0, 0.11)], 4, Color("ffe08a"))
		_markers.append(node)


# Bodies for the camera's own collision

func _build_bodies() -> void:
	var bodies: Array[StaticBody3D] = [_new_body("SolidOutside")]
	for i in range(1, 4):
		bodies.append(_new_body("Solid%d" % i))
	for art: String in _bodies:
		for i in range(1, 4):
			_bodies[art].append(_new_body("Solid%d%s" % [i, art]))
	for solid in _solids:
		if not solid.opaque:
			continue
		var level := clampi(1 + int(solid.low >= F2 - 0.1) + int(solid.low >= F3 - 0.1), 1, 3)
		var body: StaticBody3D = bodies[level] if solid.art.is_empty() else _bodies[solid.art][level - 1]
		_art = solid.art
		var middle := Vector3(solid.at.x, (solid.low + solid.high) * 0.5, solid.at.y)
		var tall := solid.high - solid.low
		match solid.shape:
			Solid.Shape.BOX:
				_collide_box(body, Transform3D(Basis(Vector3.UP, solid.yaw), middle), Vector3(solid.half.x * 2.0, tall, solid.half.y * 2.0))
			Solid.Shape.ROUND:
				var round_shape := CylinderShape3D.new()
				round_shape.radius = solid.radius
				round_shape.height = tall
				_collide(body, round_shape, Transform3D(Basis.IDENTITY, middle))
			Solid.Shape.DRUM:
				var pieces := 14
				var sweep := TAU - LANDING * 2.0
				for i in pieces:
					var a := solid.door + LANDING + sweep * (i + 0.5) / pieces
					_collide_box(body, Transform3D(Basis(Vector3.UP, -a), middle + _ray(a) * (solid.inner + 0.1)),
							Vector3(solid.radius - solid.inner, tall, sweep / pieces * solid.radius + 0.04))
	_art = ""
	for i in 2:
		var stair := STAIRS[i]
		var y := FLOOR_Y[i + 2]
		var well := Rect2(stair.x - STAIR_OUT, stair.z - STAIR_OUT, STAIR_OUT * 2.0, STAIR_OUT * 2.0)
		for area: Rect2 in [Rect2(8.0, -28.0, well.position.x - 8.0, 16.0), Rect2(well.end.x, -28.0, 28.0 - well.end.x, 16.0),
				Rect2(well.position.x, -28.0, well.size.x, well.position.y + 28.0),
				Rect2(well.position.x, well.end.y, well.size.x, -12.0 - well.end.y)]:
			_collide_slab(bodies[i + 2], area, y)
	_collide_slab(bodies[1], FOOT, F1)
	for area: Rect2 in [Rect2(16.2, -28.0, 11.8, 16.0), Rect2(8.0, -28.0, 8.2, 13.2)]:
		_collide_slab(bodies[3], area, ROOF + SLAB)
	var fall := F2 - RAMP_FOOT_Y
	var run := RAMP_TOP_Z - RAMP_FOOT_Z
	var tilt := Basis(Vector3.RIGHT, -atan2(fall, run))
	_collide_box(bodies[0], Transform3D(tilt, Vector3(RAMP_X, (F2 + RAMP_FOOT_Y - RAMP_DECK) * 0.5, (RAMP_TOP_Z + RAMP_FOOT_Z) * 0.5)),
			Vector3(RAMP_HALF * 2.0, RAMP_DECK, Vector2(fall, run).length()))


func _new_body(title: String) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = SOLID_LAYER
	body.collision_mask = 0
	add_child(body)
	return body


func _collide_slab(body: StaticBody3D, area: Rect2, top: float) -> void:
	var middle := area.get_center()
	_collide_box(body, Transform3D(Basis.IDENTITY, Vector3(middle.x, top - SLAB * 0.5, middle.y)), Vector3(area.size.x, SLAB, area.size.y))


func _collide_box(body: StaticBody3D, xf: Transform3D, size: Vector3) -> void:
	var shape := BoxShape3D.new()
	shape.size = size
	_collide(body, shape, xf)


func _collide(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void:
	var node := CollisionShape3D.new()
	node.shape = shape
	node.transform = xf
	body.add_child(node)
	_colliders[_art] += 1


# A few real lights, lent to whichever lamps are nearest

func _build_lights() -> void:
	for i in MAX_LIGHTS:
		var light := OmniLight3D.new()
		light.name = "Lamp%d" % i
		light.light_energy = 0.0
		light.shadow_enabled = false
		light.omni_attenuation = 1.2
		light.visible = false
		add_child(light)
		_lights.append(light)
		_light_lamp.append(-1)


func _step_lights(dt: float, player_pos: Vector3) -> void:
	_light_timer -= dt
	if _light_timer <= 0.0:
		_light_timer = 0.25
		_share_lights(player_pos)
	for i in _lights.size():
		var light := _lights[i]
		var wanted := _light_lamp[i]
		# A light fades out where it is before it wakes somewhere else.
		var here: int = light.get_meta("lamp", -1)
		if here != wanted:
			light.light_energy = move_toward(light.light_energy, 0.0, LIGHT_FADE * 2.0 * dt)
			if light.light_energy <= 0.0:
				light.set_meta("lamp", wanted)
				if wanted >= 0:
					light.position = _lamps[wanted].pos
					light.light_color = _lamps[wanted].color
					light.omni_range = _lamps[wanted].range
		elif wanted >= 0:
			var flicker := 1.0 + 0.05 * sin(_clock * 8.3 + wanted * 1.7) + 0.03 * sin(_clock * 13.9 + wanted)
			light.light_energy = move_toward(light.light_energy, _lamps[wanted].energy * flicker, LIGHT_FADE * dt)
		light.visible = light.light_energy > 0.001


func _share_lights(player_pos: Vector3) -> void:
	var floor_idx := current_floor_for(player_pos)
	var near: Array[Vector2] = []
	for i in _lamps.size():
		if not _lamps[i].art in ["", _version()]:
			continue
		var off := player_pos.distance_to(_lamps[i].pos)
		if _lamps[i].floor == floor_idx and off < LIGHT_FAR:
			near.append(Vector2(off, i))
	near.sort()
	var wanted: Array[int] = []
	for pick in near.slice(0, MAX_LIGHTS):
		wanted.append(int(pick.y))
	# Lamps already lit keep their light.
	for i in _light_lamp.size():
		if _light_lamp[i] in wanted:
			wanted.erase(_light_lamp[i])
		else:
			_light_lamp[i] = -1
	for i in _light_lamp.size():
		if _light_lamp[i] < 0 and not wanted.is_empty():
			_light_lamp[i] = wanted.pop_front()
