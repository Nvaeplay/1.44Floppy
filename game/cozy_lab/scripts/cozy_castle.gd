extends Node3D
## Oracle's Bastion: a citadel in the mountainside that the player walks through without a
## loading seam. A cavern leads from the gate to three great floors; one tunnel leaves the
## first floor to the east, another the second floor to the north.
##
## The citadel stands turned by an eighth of a circle, so it has a frame of its own. In
## here everything is counted in that frame: +Z looks out of the gate, y 0 is the ground
## floor and every wall is straight. The node stays at the origin and `_citadel` below it
## carries the turn. Whoever asks from outside speaks in world positions, which are
## converted once at the door by world_to_local() and local_to_world().
##
## Because floors sit above each other, every question about ground or walls also takes
## `ref_y`, the height of whoever is asking. The castle does not know the land around it.
## Outside the walls and below the north tunnel height_at() answers NAN, which means "ask
## the terrain".
##
## It comes in two versions that share floors, stairs, walls and everything the game asks
## about. Version A is built from the paints alone. Version B hangs the Blender models over
## the same plan. Both are always built; set_art_version() only decides which one is seen.

const Mats := preload("res://province/scripts/province_materials.gd")
const Models := preload("res://diorama/scripts/glb_loader.gd")
const MODEL_FILE := "res://cozy_lab/assets/%s.glb"
const MODELS := {
	"facade": "models_v3/citadel_v3_exterior_facade", "massif": "models_v3/citadel_v3_mountain_massif",
	"cavern": "models_v3/citadel_v3_cavern_vestibule", "interior": "models_v3/citadel_v3_interior_shell",
	"orb": "models_v2/castle_scrying_orb_v2", "oracle": "models_v2/oracle_scholar_v2"}

# Where it stands

const CITADEL_ORIGIN := Vector3(16.0, 2.0, -16.0)
const CITADEL_YAW := -PI * 0.25       ## the gate looks south-west, over the bridge
static var _xf := Transform3D(Basis(Vector3.UP, CITADEL_YAW), CITADEL_ORIGIN)
static var _inv_xf := _xf.affine_inverse()

# Shape of the building, in its own frame

const FOOT := Rect2(-23.0, -54.0, 46.0, 36.0)
const WALL := 0.6
const F1 := 0.0
const F2 := 7.0
const F3 := 14.0
const ROOF := 22.5
const FLOOR_Y: Array[float] = [0.0, F1, F2, F3]
const CEILING_Y: Array[float] = [0.0, F2, F3, ROOF]
const SLAB := 0.3
const STUB := 1.1                     ## the part of a wall that stays when it is cut away

const FLOOR_LABELS: Array[String] = ["",
	"Bastion · Ground Floor — Grand Hall & Barracks",
	"Bastion · 2nd Floor — Grand Arcane Library",
	"Bastion · 3rd Floor — Oracle Sanctum & Vault"]

## Both spiral stairs climb three quarters of a circle: from +X past -Z and -X to +Z. The
## quarter between +X and +Z is flat, and it is the landing of both floors. `door` is the
## middle of that quarter.
const STAIR_IN := 0.8
const STAIR_OUT := 3.5
const STAIR_CORE := 0.94
const LANDING := PI / 4.0
const CLIMB := PI * 1.5
const STEPS := 36
const STAIRS: Array[Dictionary] = [
	{"x": -16.0, "z": -27.0, "door": PI / 4.0, "low": F1, "high": F2, "floor": 1},
	{"x": 16.0, "z": -47.0, "door": PI / 4.0, "low": F2, "high": F3, "floor": 2},
]

const CAVERN := Rect2(-6.2, -18.0, 12.4, 18.0)
const CAVERN_TOP := 2.0               ## how far the cavern floor climbs to the hall
const ENTRY := Rect2(-8.0, -26.0, 16.0, 8.0)     ## the ramp from there down into the hall
const EAST_TUNNEL := Rect2(23.0, -33.5, 21.0, 5.0)
const POSTERN := Rect2(-44.0, -42.5, 21.0, 5.0)
const TUNNEL_TOP := 4.5
const UNDER_TUNNEL := 0.75            ## further below the north tunnel the terrain counts
const BALCONY := Rect2(-4.6, -18.0, 9.2, 12.6)

const VAULT := Rect2(-23.0, -54.0, 12.0, 12.0)
const SECRET := Rect2(13.0, -30.0, 10.0, 12.0)
const DAIS := Vector3(0.0, F3, -38.0)
const DAIS_R := 1.6
const ORACLE_LORE: Array[String] = ["lore_warning", "lore_vault"]     ## what each Oracle has to say

const COLUMN_X := 8.6
const COLUMN_Z: Array[float] = [-28.0, -38.0, -48.0]
const HEARTH := Vector2(0.0, -51.0)
## Half the width of the opening each floor has to the front, and how high it reaches.
const FRONT: Array[Vector2] = [Vector2.ZERO, Vector2(8.0, 7.0), Vector2(9.0, 7.0), Vector2(5.0, 6.0)]

## The mountain on both sides of the gate and of the tunnels, and behind the citadel.
const CRAGS: Array[Dictionary] = [
	{"part": "Ext_Front", "area": Rect2(24.0, -12.0, 13.0, 13.5), "low": -6.0, "high": 15.0},
	{"part": "Ext_Front", "area": Rect2(-37.0, -12.0, 13.0, 13.5), "low": -6.0, "high": 17.0},
	{"part": "Massif_East", "area": Rect2(23.6, -28.5, 21.4, 19.5), "low": -6.0, "high": 40.0},
	{"part": "Massif_East", "area": Rect2(23.6, -66.0, 21.4, 32.5), "low": -6.0, "high": 43.0},
	{"part": "Massif_East", "area": Rect2(23.6, -33.5, 20.2, 5.0), "low": 5.0, "high": 32.0},
	{"part": "Massif_North", "area": Rect2(-45.0, -37.5, 21.4, 28.5), "low": -6.0, "high": 42.0},
	{"part": "Massif_North", "area": Rect2(-45.0, -66.0, 21.4, 23.5), "low": -6.0, "high": 39.0},
	{"part": "Massif_North", "area": Rect2(-43.8, -42.5, 20.2, 5.0), "low": F2 + 5.0, "high": 34.0},
	{"part": "Massif_North", "area": Rect2(-43.8, -42.5, 20.2, 5.0), "low": -6.0, "high": F2 - 0.3},
	{"part": "Massif_Crown", "area": Rect2(-42.0, -70.0, 40.0, 15.4), "low": -6.0, "high": 39.0},
	{"part": "Massif_Crown", "area": Rect2(-2.0, -70.0, 40.5, 15.4), "low": -6.0, "high": 36.0},
]
## Loose rocks before the walls, for both sides of the gate: x, z, radius, height.
const SCREE: Array[Vector4] = [Vector4(20.0, 1.8, 1.5, 3.0), Vector4(26.5, 2.6, 2.0, 3.6), Vector4(31.5, 2.8, 2.2, 4.0),
	Vector4(35.0, 2.6, 1.8, 3.2), Vector4(21.0, 5.3, 0.9, 1.9), Vector4(28.0, 5.4, 1.0, 2.0), Vector4(33.5, 5.4, 1.2, 2.2)]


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

const LORE: Array[Dictionary] = [
	{"id": "lore_charter", "floor": 1, "pos": Vector3(3.6, F1 + 1.2, -33.0), "speaker": "Lore Lectern",
		"title": "Charter of the Astral Oracles",
		"body": "Seven scholars, blindfolded by starlight, saw the valley unravel into glowing glyphs and did not flee. Here we chart each fissure and keep the world coherent. Peaceful travelers are welcome in this hall."},
	{"id": "lore_oath", "floor": 1, "pos": Vector3(-11.66, F1 + 1.5, -37.0), "speaker": "Barracks Plaque",
		"title": "Oath of the Vigilant Wardens",
		"body": "No king commands us, no bandit buys us. We serve the Oracles alone. Let the pilgrim pass. Warn the curious. Draw steel only against those who strike us or steal what is sealed."},
	{"id": "lore_codex", "floor": 2, "pos": Vector3(0.0, F2 + 1.1, -34.0), "speaker": "Library Tome",
		"title": "Codex of the 1.44 Megabyte Seal",
		"body": "The whole valley is written on one small square seal: 1,474,560 marks, and not one to spare. For every star the Hacker adds, a tree or a memory must be erased."},
	{"id": "lore_forbidden", "floor": 2, "pos": Vector3(12.0, F2 + 1.1, -32.6), "speaker": "Study Tome",
		"title": "On Forbidden Spells & Outsiders",
		"body": "Wizards come for relics, goblins for whatever shines, and the Hacker for the margins of our books. Overwrite, Interrupt, Escalate: these are not curses. They are instructions. One shelf here is not a shelf."},
	{"id": "lore_warning", "floor": 3, "pos": Vector3(2.4, F3 + 1.4, -36.4), "speaker": "High Oracle Ysolde",
		"title": "The High Oracle's Warning",
		"body": "The orb does not show the future, little wizard. It shows what lies underneath. Each crystal you drain thins the page, and something beneath has begun to read us back."},
	{"id": "lore_vault", "floor": 3, "pos": Vector3(-2.6, F3 + 1.4, -39.0), "speaker": "Oracle Corvin",
		"title": "Why the Hacker Seeks the Vault",
		"body": "Behind that rope sleep the Astral Ward Grimoire and the Sector-Zero Astrolabe. He cannot cross our wards, so he whispers to looters instead. Open those chests and you do his work for him."},
]

const CHESTS: Array[Dictionary] = [
	{"id": "castle_f1_common", "pos": Vector3(17.0, F1, -20.5), "floor": 1, "tier": "common",
		"protected": false, "yaw": PI, "label": "Cloister Supply Chest"},
	{"id": "castle_f2_library", "pos": Vector3(-20.4, F2, -48.5), "floor": 2, "tier": "rare",
		"protected": false, "yaw": PI / 2.0, "label": "Archivist's Chest"},
	{"id": "castle_f2_secret", "pos": Vector3(20.0, F2, -20.6), "floor": 2, "tier": "epic",
		"protected": false, "yaw": PI, "label": "Hidden Vault Coffer"},
	{"id": "castle_f3_reliquary", "pos": Vector3(-19.4, F3, -51.5), "floor": 3, "tier": "epic",
		"protected": true, "yaw": 0.0, "label": "Astral Ward Reliquary"},
	{"id": "castle_f3_astrolabe", "pos": Vector3(-14.6, F3, -51.5), "floor": 3, "tier": "legendary",
		"protected": true, "yaw": 0.0, "label": "Sector-Zero Reliquary"},
]

const CRYSTALS: Array[Dictionary] = [
	{"id": "castle_f2_aetherite", "pos": Vector3(19.6, F2, -40.0), "floor": 2, "tier": "aetherite"},
	{"id": "castle_f3_voidglass", "pos": Vector3(19.6, F3, -20.6), "floor": 3, "tier": "voidglass"},
	{"id": "castle_f3_astral_heart", "pos": Vector3(0.0, F3, -51.0), "floor": 3, "tier": "astral_heart"},
]

## Rounds of the five wardens. The first stop is the post.
const BEATS: Array[Dictionary] = [
	{"id": "south_gate", "name": "Warden Aldric", "floor": 1, "elite": false, "route": [
		Vector3(3.0, F1, -27.2), Vector3(3.0, F1, -30.6), Vector3(-3.0, F1, -30.6), Vector3(-3.0, F1, -27.2)]},
	{"id": "grand_hall", "name": "Warden Maren", "floor": 1, "elite": false, "route": [
		Vector3(-17.0, F1, -33.0), Vector3(-17.0, F1, -42.0), Vector3(-17.0, F1, -49.0), Vector3(-17.0, F1, -40.5),
		Vector3(-10.6, F1, -40.5), Vector3(-6.7, F1, -43.0), Vector3(-6.7, F1, -33.0)]},
	{"id": "library", "name": "Warden Osric", "floor": 2, "elite": false, "route": [
		Vector3(4.5, F2, -30.0), Vector3(4.5, F2, -48.0), Vector3(-4.5, F2, -48.0), Vector3(-4.5, F2, -30.0)]},
	{"id": "vault_west", "name": "Vault Warden Sigrun", "floor": 3, "elite": true, "route": [
		Vector3(-17.0, F3, -39.8), Vector3(-20.4, F3, -39.8), Vector3(-17.0, F3, -39.8), Vector3(-12.6, F3, -39.8)]},
	{"id": "sanctum", "name": "Vault Warden Thane", "floor": 3, "elite": true, "route": [
		Vector3(0.0, F3, -32.6), Vector3(5.6, F3, -34.6), Vector3(5.6, F3, -41.6), Vector3(0.0, F3, -44.0),
		Vector3(5.6, F3, -41.6), Vector3(5.6, F3, -34.6)]},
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


## Something to bump into: a box that may be turned, an upright cylinder, or a round wall
## that runs only part of the way.
class Solid:
	enum Shape { BOX, ROUND, ARC }
	var shape := Shape.BOX
	var at := Vector2.ZERO
	var half := Vector2.ZERO
	var yaw := 0.0
	var radius := 0.0
	var inner := 0.0
	var from := 0.0                  ## where an arc begins, and how far it runs
	var sweep := 0.0
	var low := 0.0
	var high := 0.0
	var opaque := true               ## stops a camera and a bolt too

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
		if fposmod(off.angle() - from, TAU) <= sweep:
			return absf(off.length() - mid) < thick + body
		for end: float in [from, from + sweep]:
			if off.distance_to(Vector2.from_angle(end) * mid) < thick + body:
				return true
		return false


# State

var _citadel: Node3D                  ## carries the turn; all that can be seen hangs below it
var _parts := {}                      ## name -> Node3D
var _batches := {}                    ## name -> {paint name -> Batch}
var _paints := {}
var _reveal_paints: Array[ShaderMaterial] = []
var _books := {}                      ## part name -> [Array of Transform3D, Array of Color]
var _solids: Array[Solid] = []
var _grid := {}                       ## Vector2i -> Array of Solid
var _lamps: Array[Dictionary] = []    ## pos, floor, color, energy, range
var _caps: Array[Array] = []          ## what closes the top of a cut wall: part, area, height, paint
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
var _colliders := 0
var _built := false

# The two versions

var _art := ""                        ## what is being built belongs to "A", to "B" or to both
var _use_v2 := true
var _v2_loaded := false
var _owned := {"A": [], "B": []}      ## version -> nodes shown only there
var _whole := {}                      ## name of a part made for one version -> that version
var _models := {}                     ## name -> Node3D to copy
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
	_make_parts()
	_build_shell()
	_build_stairs()
	_build_cavern()
	_build_tunnels()
	_build_ground_floor()
	_build_library()
	_build_sanctum()
	_build_balcony()
	_build_roof()
	_build_mountain()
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
	update_cutaway(Vector3.INF, true)


## Every part answers to the name of the model group it stands for, in both versions.
func _make_parts() -> void:
	_citadel = Node3D.new()
	_citadel.name = "Citadel"
	_citadel.transform = _xf
	add_child(_citadel)
	for i in range(1, 4):
		var holder := _new_part("Floor%d" % i, _citadel)
		var shell := _new_part("F%d_Shell" % i, holder)
		for piece: String in ["Base", "Tall", "Ceiling", "WallS"]:
			_new_part("%d/%s" % [i, piece], holder)
		for piece: String in ["WallN", "WallE", "WallW"]:
			_new_part("%d/%s" % [i, piece], shell)
		_parts["F%d_Front" % i] = _parts["%d/WallS" % i]
		_parts["F%d_Vaulting" % i] = _parts["%d/Ceiling" % i]
	var roof := _new_part("Roof", _citadel)
	_new_part("Ext_Roof", roof)
	_new_part("Roof_Dome", roof)
	for title: String in ["Roof_East", "Roof_Postern", "Ext_Front", "Ext_Rear", "Massif_East", "Massif_North",
			"Massif_Crown", "Cavern_Floor", "Cavern_Walls", "Cavern_Ceiling"]:
		_new_part(title, _citadel)
	for side: String in ["E", "W"]:
		_new_part("Cavern_Walls/%s" % side, _parts.Cavern_Walls)
	_new_part("F3_Balcony", _parts.Floor3)
	for pair: Array in [["F1_East", "Floor1"], ["F2_Postern", "Floor2"]]:
		_new_part(pair[0], _parts[pair[1]])
		for side: String in ["N", "S"]:
			_new_part("%s/%s" % [pair[0], side], _parts[pair[0]])


# The two versions

## Shows version B, the modelled citadel, or version A, the one built in code. May be called
## at any time. Without its models there is no version B, and A stays.
func set_art_version(use_v2: bool) -> void:
	_use_v2 = use_v2 and (_v2_loaded or not _built)
	var active := _version()
	for art: String in _owned:
		for node: Node3D in _owned[art]:
			node.visible = art == active
	_light_timer = 0.0


func get_art_version() -> bool:
	return _use_v2


func _version() -> String:
	return "B" if _use_v2 else "A"


# Between the world and the citadel

static func local_to_world(p: Vector3) -> Vector3:
	return _xf * p


static func world_to_local(p: Vector3) -> Vector3:
	return _inv_xf * p


## Copies of a table of places, moved out into the world.
func _in_world(table: Array[Dictionary]) -> Array[Dictionary]:
	var out: Array[Dictionary] = table.duplicate(true)
	for entry in out:
		if entry.has("pos"):
			entry.pos = local_to_world(entry.pos)
		if entry.has("yaw"):
			entry.yaw += CITADEL_YAW
		if entry.has("route"):
			entry.route = entry.route.map(local_to_world)
	return out


func _spots(table: Array[Dictionary]) -> Array[Vector3]:
	var out: Array[Vector3] = []
	for entry in table:
		out.append(local_to_world(entry.pos))
	return out


# The questions the rest of the game asks, all in world positions

func contains_xz(x: float, z: float) -> bool:
	var p := world_to_local(Vector3(x, 0.0, z))
	return not _surfaces(p.x, p.z).is_empty()


func height_at(x: float, z: float, ref_y: float) -> float:
	var p := world_to_local(Vector3(x, ref_y, z))
	return _height(p) + CITADEL_ORIGIN.y


## True below the north tunnel too: there the terrain carries the walker, not the castle.
func is_walkable_at(x: float, z: float, ref_y: float) -> bool:
	var p := world_to_local(Vector3(x, ref_y, z))
	if _surfaces(p.x, p.z).is_empty():
		return false
	var y := _height(p)
	return is_nan(y) or absf(y - p.y) <= STEP_REACH


func is_blocked_at(x: float, z: float, radius: float, ref_y: float) -> bool:
	var p := world_to_local(Vector3(x, ref_y, z))
	for solid: Solid in _grid.get(_cell(p.x, p.z), []):
		if solid.high > p.y + BODY_LOW and solid.low < p.y + BODY_HIGH and solid.touches(p.x, p.z, radius):
			return true
	return false


## Whether a point lies inside stone, for cameras and bolts.
func is_solid_at(pos: Vector3) -> bool:
	return _is_stone(world_to_local(pos))


## How far along the line the first stone is, 0 to 1. 1 is a clear line.
func solid_hit(from: Vector3, to: Vector3) -> float:
	from = world_to_local(from)
	to = world_to_local(to)
	var count := ceili(from.distance_to(to) / 0.09)
	for i in range(1, count + 1):
		var t := float(i) / count
		if not _is_stone(from.lerp(to, t)):
			continue
		var clear := float(i - 1) / count
		for _pass in 5:
			var mid := (clear + t) * 0.5
			if _is_stone(from.lerp(to, mid)):
				t = mid
			else:
				clear = mid
		return clear
	return 1.0


func ray_blocked(from: Vector3, to: Vector3) -> bool:
	return solid_hit(from, to) < 1.0


## The floor someone stands on. The tunnels and the overlook belong to the floor they leave
## from; the cavern, like everything outside, is 0.
func current_floor_for(pos: Vector3) -> int:
	return _floor_of(world_to_local(pos))


func get_floor_label(floor_idx: int) -> String:
	return FLOOR_LABELS[floor_idx] if floor_idx >= 0 and floor_idx < FLOOR_LABELS.size() else ""


func get_nearest_lore(pos: Vector3, max_dist := 2.5) -> Dictionary:
	var p := world_to_local(pos)
	var best: Array[Dictionary] = []
	var nearest := max_dist
	for entry in LORE:
		var spot: Vector3 = entry.pos
		var off := Vector2(p.x - spot.x, p.z - spot.z).length()
		if absf(p.y - FLOOR_Y[entry.floor]) < 1.6 and off <= nearest:
			nearest = off
			best = [entry]
	return {} if best.is_empty() else _in_world(best)[0]


func get_lore_entries() -> Array[Dictionary]:
	return _in_world(LORE)


func get_chest_anchors() -> Array[Dictionary]:
	return _in_world(CHESTS)


func get_crystal_anchors() -> Array[Dictionary]:
	return _in_world(CRYSTALS)


func get_guard_beats() -> Array[Dictionary]:
	return _in_world(BEATS)


func get_chest_spots() -> Array[Vector3]:
	return _spots(CHESTS)


func get_crystal_spots() -> Array[Vector3]:
	return _spots(CRYSTALS)


## Where the two Oracles stand on the compass.
func get_oracle_spots() -> Array[Vector3]:
	var out: Array[Vector3] = []
	for id in ORACLE_LORE:
		var at := lore_spot(id)
		out.append(local_to_world(Vector3(at.x, F3, at.y)))
	return out


func get_dais_pos() -> Vector3:
	return local_to_world(DAIS)


## `rect` is counted in the citadel's own frame; `corners` and `y` are world positions.
func get_protected_zones() -> Array[Dictionary]:
	var corners: Array[Vector3] = []
	for corner: Vector2 in [VAULT.position, Vector2(VAULT.end.x, VAULT.position.y), VAULT.end, Vector2(VAULT.position.x, VAULT.end.y)]:
		corners.append(local_to_world(Vector3(corner.x, F3, corner.y)))
	var zones: Array[Dictionary] = [{"id": "restricted_vault", "floor": 3, "rect": VAULT, "corners": corners,
		"y": local_to_world(DAIS).y, "label": "Restricted Vault"}]
	return zones


func is_in_protected_zone(pos: Vector3) -> bool:
	return is_in_restricted_vault(pos)


func is_in_restricted_vault(pos: Vector3) -> bool:
	var p := world_to_local(pos)
	return _floor_of(p) == 3 and _within(VAULT, p.x, p.z)


func get_stats() -> Dictionary:
	var shown := 0
	for light in _lights:
		shown += int(light.visible)
	return {"triangles": _tally(_triangles), "books": _tally(_book_count), "lights": _lights.size(), "lights_lit": shown,
		"lamps": _lamps.size(), "solids": _solids.size(), "colliders": _colliders, "meshes": _count_meshes(self),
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
	var near := world_to_local(player_pos)
	_step_lights(dt, near)
	if near.distance_to(DAIS) > 90.0:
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
		_step_oracle(_oracles[i], i, dt, near)
	# The tilt of these rings is modelled, so they only need turning.
	for i in _astrolabe.size():
		_astrolabe[i].rotation = Vector3(_clock * (0.16 + 0.07 * i), _clock * (0.30 - 0.12 * i), 0.0)
	for i in _scholars.size():
		_turn_oracle(_scholars[i], dt, near)
		var glow := _scholars[i].get_node("OrbGlow") as Node3D
		var rest: Vector3 = glow.get_meta("rest")
		glow.position = rest + Vector3(0.04 * sin(_clock * 0.7 + i), 0.05 * sin(_clock * 1.3 + i * 2.0), 0.0)


func _step_oracle(oracle: Node3D, i: int, dt: float, near: Vector3) -> void:
	_turn_oracle(oracle, dt, near)
	var breath := sin(_clock * 1.3 + i * 2.0)
	oracle.position.y = F3 + 0.03 + 0.02 * breath
	var orb := oracle.get_node("Orb") as Node3D
	orb.position = Vector3(0.30 * sin(_clock * 0.7 + i), 1.12 + 0.07 * breath, 0.52 + 0.06 * cos(_clock * 0.7 + i))


## Turns toward whoever comes close, and otherwise watches the orb.
func _turn_oracle(oracle: Node3D, dt: float, player: Vector3) -> void:
	var look := DAIS - oracle.position
	var near := player - oracle.position
	if absf(near.y) < 1.5 and near.length() < 4.5:
		look = near
	if Vector2(look.x, look.z).length() > 0.05:
		oracle.rotation.y = lerp_angle(oracle.rotation.y, atan2(look.x, look.z), 1.0 - exp(-3.0 * dt))


## Seen from above, whatever covers the player goes away: the floors and roofs over their
## head, that floor's vaulting, and the walls and the mountain in front of the camera. In
## first person and from outside the citadel is whole.
func update_cutaway(player_pos: Vector3, is_first_person: bool) -> void:
	var p := world_to_local(player_pos)
	var inside := _floor_of(p)
	var cut := inside > 0 and not is_first_person
	var cave := _in_cavern(p) and not is_first_person
	var bare := cut or cave
	var back := Vector3.BACK
	var camera := get_viewport().get_camera_3d() if is_inside_tree() else null
	if camera:
		back = _inv_xf.basis * camera.global_basis.z
	var facing := {"S": back.z > 0.2, "N": back.z < -0.2, "E": back.x > 0.2, "W": back.x < -0.2}
	# The overlook hangs over the cavern, so the upper floors go there too.
	var top := inside if cut else (1 if cave else 3)
	for i in range(1, 4):
		_show("Floor%d" % i, i <= top)
		var here := cut and i == inside
		_show("%d/Ceiling" % i, not here)
		_show("%d/Tall" % i, not here)
		for side: String in facing:
			_show("%d/Wall%s" % [i, side], not (here and facing[side]))
	_show("Roof", not bare)
	_show("Roof_East", not (cut and inside == 1))
	_show("Roof_Postern", not (cut and inside <= 2))
	_show("Cavern_Ceiling", not bare)
	for side: String in ["N", "S"]:
		_show("F1_East/%s" % side, not (cut and inside == 1 and facing[side]))
		_show("F2_Postern/%s" % side, not (cut and inside == 2 and facing[side]))
	for side: String in ["E", "W"]:
		_show("Cavern_Walls/%s" % side, not (bare and facing[side]))
	_show("Ext_Front", not (bare and back.z > -0.2))
	_show("Ext_Rear", not bare)
	# From inside a tunnel the rock around it is always in the way.
	_show("Massif_East", not (bare and (facing.E or p.x > FOOT.end.x)))
	_show("Massif_North", not (bare and (facing.W or p.x < FOOT.position.x)))
	_show("Massif_Crown", not (bare and facing.N))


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


# Heights. From here on every position is counted in the citadel's own frame.

static func _within(area: Rect2, x: float, z: float) -> bool:
	return x >= area.position.x and x <= area.end.x and z >= area.position.y and z <= area.end.y


func _in_cavern(p: Vector3) -> bool:
	return p.is_finite() and _within(CAVERN, p.x, p.z) and p.z > FOOT.end.y and p.y < F3 - STEP_REACH


func _floor_of(p: Vector3) -> int:
	if not p.is_finite():
		return 0
	if _within(FOOT, p.x, p.z):
		if p.y < F2 - STEP_REACH:
			return 1
		return 2 if p.y < F3 - STEP_REACH else 3
	if _within(EAST_TUNNEL, p.x, p.z):
		return 1 if p.y < F1 + TUNNEL_TOP else 0
	if _within(POSTERN, p.x, p.z):
		return 2 if p.y >= F2 - STEP_REACH and p.y < F2 + TUNNEL_TOP else 0
	return 3 if _within(BALCONY, p.x, p.z) and p.y >= F3 - STEP_REACH else 0


## The highest surface that can be stepped onto from `p`, or the lowest there is.
func _height(p: Vector3) -> float:
	var best := NAN
	for y in _surfaces(p.x, p.z):
		if is_nan(best) or y <= p.y + STEP_REACH:
			best = y
	if _within(POSTERN, p.x, p.z) and p.x < FOOT.position.x and p.y < F2 - UNDER_TUNNEL:
		return NAN
	return best


## Every surface over a spot, lowest first. None means the spot is outside.
func _surfaces(x: float, z: float) -> Array[float]:
	if _within(FOOT, x, z):
		for stair in STAIRS:
			var off := Vector2(x - stair.x, z - stair.z)
			if off.length() >= STAIR_OUT:
				continue
			var turn := _stair_turn(off)
			if turn >= CLIMB:
				break
			var y := _climb(stair, turn)
			if stair.floor == 1:
				return [F1, y, F3]
			return [F1, F2, y]
		var low := F1
		if _within(ENTRY, x, z):
			low = CAVERN_TOP * (z - ENTRY.position.y) / ENTRY.size.y
		return [low, F2, F3]
	if _within(CAVERN, x, z):
		var low := CAVERN_TOP * -z / CAVERN.size.y
		if _within(BALCONY, x, z):
			return [low, F3]
		return [low]
	if _within(EAST_TUNNEL, x, z):
		return [F1]
	if _within(POSTERN, x, z):
		return [F2]
	return []


## How far round the climb a spot is, from 0 at the lowest step. The landing is past CLIMB.
static func _stair_turn(off: Vector2) -> float:
	return fposmod(-off.angle(), TAU)


## Runs through the middle of every tread.
func _climb(stair: Dictionary, turn: float) -> float:
	var rise: float = stair.high - stair.low
	return minf(stair.low + rise * (turn / CLIMB + 0.5 / STEPS), stair.high)


func _cavern_ceiling(z: float) -> float:
	return 11.8 - clampf((-z - 4.0) / 10.0, 0.0, 1.0) * 5.15


func _is_stone(p: Vector3) -> bool:
	for solid: Solid in _grid.get(_cell(p.x, p.z), []):
		if solid.opaque and p.y > solid.low and p.y < solid.high and solid.touches(p.x, p.z, 0.001):
			return true
	if p.y > ROOF and p.y < ROOF + SLAB and _within(FOOT, p.x, p.z):
		return true
	var ground := not _within(POSTERN, p.x, p.z) or p.x >= FOOT.position.x
	for y in _surfaces(p.x, p.z):
		# The ground itself is thick, the floors above are not.
		if p.y > y - (1.0 if ground else SLAB) and p.y < y:
			return true
		ground = false
	if _in_cavern(p):
		var over := p.y - _cavern_ceiling(p.z)
		return over > 0.0 and over < 0.5
	return false


# Solids

func _cell(x: float, z: float) -> Vector2i:
	return Vector2i(floori(x / CELL), floori(z / CELL))


func _add_solid(solid: Solid) -> void:
	_solids.append(solid)
	var far := solid.reach() + CELL_MARGIN
	var first := _cell(solid.at.x - far, solid.at.y - far)
	var last := _cell(solid.at.x + far, solid.at.y + far)
	for j in range(first.y, last.y + 1):
		for i in range(first.x, last.x + 1):
			var key := Vector2i(i, j)
			if not _grid.has(key):
				_grid[key] = []
			_grid[key].append(solid)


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


## A round wall as `_ray` counts angles. It stops bodies only.
func _solid_arc(foot: Vector3, from: float, sweep: float, inner: float, outer: float, tall: float) -> void:
	var solid := Solid.new()
	solid.shape = Solid.Shape.ARC
	solid.at = Vector2(foot.x, foot.z)
	solid.inner = inner
	solid.radius = outer
	solid.from = from
	solid.sweep = sweep
	solid.low = foot.y
	solid.high = foot.y + tall
	solid.opaque = false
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
	_caps.append([low_part, Rect2(a, b - a).grow(-0.01), base + STUB, paint])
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


## A pointed window of coloured glass, painted on both faces of an outer wall.
func _window(floor_idx: int, side: String, along: float, sill: float, width: float, height: float) -> void:
	var part := "%d/Wall%s" % [floor_idx, side]
	var glass := _on(part, "glow")
	var trim := _on(part, "trim")
	var along_x := side in ["N", "S"]
	var middle: float = {"N": -54.3, "S": -17.7, "E": 23.3, "W": -23.3}[side]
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


# The shell

func _build_shell() -> void:
	_art = "A"
	for i in range(1, 4):
		var top := CEILING_Y[i]
		var east: Array = [[EAST_TUNNEL.get_center().y, EAST_TUNNEL.size.y, TUNNEL_TOP]] if i == 1 else []
		var west: Array = [[POSTERN.get_center().y, POSTERN.size.y, TUNNEL_TOP]] if i == 2 else []
		_wall(i, "%d/WallN" % i, true, -54.3, WALL, -23.6, 23.6, top)
		_wall(i, "%d/WallE" % i, false, 23.3, WALL, -54.0, -18.0, top, east)
		_wall(i, "%d/WallW" % i, false, -23.3, WALL, -54.0, -18.0, top, west)
		_wall(i, "%d/WallS" % i, true, -17.7, WALL, -23.0, -FRONT[i].x, top)
		_wall(i, "%d/WallS" % i, true, -17.7, WALL, FRONT[i].x, 23.0, top)
		for x: float in [-19.68, -14.76, -9.84, -4.92, 0.0, 4.92, 9.84, 14.76, 19.68]:
			if i != 2:
				_window(i, "N", x, 1.6, 2.0, 4.4)
		for x: float in [12.0, 17.5]:
			if i > 1:
				_window(i, "S", x, 1.4, 1.8, 4.2)
				_window(i, "S", -x, 1.4, 1.8, 4.2)
		for x: float in [-COLUMN_X, COLUMN_X]:
			for z in COLUMN_Z:
				_pillar(i, x, z)
		for z in COLUMN_Z:
			if i < 3 or z != DAIS.z:
				_rib(i, Vector2(-8.26, z), Vector2(8.26, z), 4.4, 0.4)
		_build_rocks(i)
	_on("3/WallS", "stone").block(-5.0, F3 + 6.0, -18.0, 5.0, ROOF, -17.4)
	_solid_box(-5.0, -18.0, 5.0, -17.4, F3 + 6.0, ROOF)
	_build_arcade()
	_floor_sheet("1/Base", "trim", FOOT, F1 + 0.01, false)
	_floor_with_hole("2/Base", "plank", STAIRS[0], F2)
	_floor_with_hole("3/Base", "marble", STAIRS[1], F3)
	_art = ""


## The mountain breaks through the long walls between the doors.
func _build_rocks(floor_idx: int) -> void:
	var base := FLOOR_Y[floor_idx]
	for side: float in [-1.0, 1.0]:
		var door := INF
		if floor_idx == 1 and side > 0.0:
			door = EAST_TUNNEL.get_center().y
		elif floor_idx == 2 and side < 0.0:
			door = POSTERN.get_center().y
		for i in 7:
			var z := -21.0 - 5.0 * i
			if absf(z - door) <= 3.0:
				continue
			var part := "%d/Wall%s" % [floor_idx, "E" if side > 0.0 else "W"]
			_boulder(part, Vector3(22.9 * side, base - 0.2, z), Vector2(1.0, 2.2), _rng.randf_range(2.8, 5.5))
			_solid_box(21.9 * side, z - 1.6, 23.0 * side, z + 1.6, base, base + 2.6)
			_solid_box(22.3 * side, z - 2.4, 23.0 * side, z + 2.4, base, base + 2.6)


## The library looks out through arches over a parapet.
func _build_arcade() -> void:
	var half := FRONT[2].x
	var trim := _on("2/WallS", "trim")
	_on("2/Base", "trim").block(-half, F2, -18.2, half, F2 + 1.0, -17.8)
	for i in range(-3, 4):
		var x := 3.0 * i
		trim.lathe(Transform3D(Basis.IDENTITY, Vector3(x, F2, -17.95)), [Vector2(0.34, 0.9), Vector2(0.25, 1.2),
				Vector2(0.25, 5.5), Vector2(0.41, 5.8), Vector2(0.41, 6.5)], 10)
		_solid_round(x, -17.95, 0.36, F2, F2 + 6.4)
	trim.block(-half, F2 + 6.4, -18.2, half, F3 - SLAB, -17.7)
	_solid_box(-half, -18.36, half, -17.64, F2, F2 + 1.0)
	_solid_box(-half, -18.36, half, -17.64, F2 + 1.0, F2 + 6.4, false)


func _floor_sheet(part: String, paint: String, area: Rect2, y: float, underside := true) -> void:
	_slope(part, paint, area, y, y)
	if underside:
		_slope(part, "stone", area, y - SLAB, y - SLAB, true)


## A sheet over an area, `south` high at its +Z edge and `north` high at the other.
func _slope(part: String, paint: String, area: Rect2, south: float, north: float, under := false) -> void:
	var a := area.position
	var b := area.end
	var ring: Array[Vector3] = [Vector3(a.x, south, b.y), Vector3(b.x, south, b.y), Vector3(b.x, north, a.y), Vector3(a.x, north, a.y)]
	if under:
		ring.reverse()
	_on(part, paint).quad(ring[0], ring[1], ring[2], ring[3])


## A rock standing on the ground, rough but round.
func _boulder(part: String, at: Vector3, radius: Vector2, height: float, paint := "trim") -> void:
	var turn := Basis.from_scale(Vector3(radius.x, height, radius.y)) * Basis(Vector3.UP, _rng.randf() * TAU)
	_on(part, paint).lathe(Transform3D(turn, at), [Vector2(1.0, 0.0), Vector2(0.94, 0.34), Vector2(0.66, 0.78), Vector2(0.0, 1.0)], 7)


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
	for stair in STAIRS:
		var part := "%d/Base" % stair.floor
		var above := "%d/Base" % (stair.floor + 1)
		var foot := Vector3(stair.x, stair.low, stair.z)
		var level := Vector3(stair.x, stair.high, stair.z)
		_art = "A"
		_build_steps(part, foot, stair.high - stair.low)
		_guard_well(above, level)
		_art = ""
		# The landing beside the last step, and the wall that closes the space below it.
		for i in 6:
			var from := _ray(stair.door - LANDING + LANDING * 2.0 * i / 6.0)
			var to := _ray(stair.door - LANDING + LANDING * 2.0 * (i + 1) / 6.0)
			_wedge(_on(above, "trim"), level + Vector3.UP * 0.01, from, to, STAIR_IN, STAIR_OUT, SLAB)
		_wall_run(part, "%d/Tall" % stair.floor, false, stair.x, 0.16, stair.z + STAIR_IN, stair.z + STAIR_OUT,
				stair.low, stair.high - 0.4, "stone")
		# A rail where the well opens beside the landing.
		var rail := _on(above, "iron")
		for i in 5:
			var spot := level + Vector3.RIGHT * lerpf(STAIR_CORE, STAIR_OUT, i / 4.0)
			rail.bar(spot, spot + Vector3.UP, 0.05)
		rail.bar(level + Vector3(STAIR_CORE, 1.0, 0.0), level + Vector3(STAIR_OUT + 0.1, 1.0, 0.0), 0.08)
		_solid_box(stair.x + STAIR_IN, stair.z - 0.05, stair.x + STAIR_OUT + 0.2, stair.z + 0.05, stair.high, stair.high + 3.0, false)
		_solid_round(stair.x, stair.z, STAIR_CORE, stair.low, stair.high + 0.7)
		_solid_arc(foot, PI * 0.5 + 0.05, CLIMB - 0.1, STAIR_OUT, 3.8, stair.high - stair.low - 0.3)
		_solid_arc(level, PI * 0.5, CLIMB, STAIR_OUT, 3.72, 3.0)
		_flame(above, level + Vector3.UP * 0.7, 2.6)
		_lamp(level + Vector3.UP * 1.9, stair.floor + 1, EMBER, 1.3, 7.0)
		_lamp(foot + Vector3(2.0, 2.8, 2.0), stair.floor, EMBER, 1.4, 7.0)


## The treads turn against the clock, seen from above, from +X round to +Z.
func _build_steps(part: String, foot: Vector3, rise: float) -> void:
	var rail := _on(part, "iron")
	var last := Vector3.INF
	for i in STEPS:
		var from := -CLIMB * (i + 1) / STEPS
		var to := -CLIMB * i / STEPS
		var y := Vector3.UP * rise * (i + 1) / STEPS
		_wedge(_on(part, "trim"), foot + y, _ray(from), _ray(to), STAIR_IN, STAIR_OUT, 0.26)
		if i % 2 == 0:
			var post := foot + y + _ray((from + to) * 0.5) * (STAIR_OUT - 0.1)
			rail.bar(post, post + Vector3.UP, 0.06)
			if last != Vector3.INF:
				rail.bar(last, post + Vector3.UP, 0.075)
			last = post + Vector3.UP
	_on(part, "stone").lathe(Transform3D(Basis.IDENTITY, foot), [Vector2(STAIR_CORE, 0.0), Vector2(0.8, 0.3),
			Vector2(0.8, rise + 0.3), Vector2(STAIR_CORE, rise + 0.5), Vector2(0.65, rise + 0.7), Vector2(0.0, rise + 0.7)], 14)


## A rail round the well, open only at the landing.
func _guard_well(part: String, level: Vector3) -> void:
	var rail := _on(part, "iron")
	var last := level + Vector3(0.0, 1.0, 3.62)
	for i in 19:
		var post := level + _ray(PI * 0.5 + CLIMB * i / 18.0) * 3.62
		rail.bar(post, post + Vector3.UP, 0.06)
		if i > 0:
			rail.bar(last, post + Vector3.UP, 0.08)
		last = post + Vector3.UP


# From the gate to the hall

func _build_cavern() -> void:
	_art = "A"
	_slope("Cavern_Floor", "trim", Rect2(-8.0, -18.0, 16.0, 18.0), 0.0, CAVERN_TOP)
	_slope("1/Base", "trim", ENTRY, CAVERN_TOP, 0.0)
	for side: float in [-1.0, 1.0]:
		var part := "Cavern_Walls/%s" % ("E" if side > 0.0 else "W")
		for i in 6:
			var z := -3.0 * i
			_on(part, "stone").block(6.4 * side, -1.0, z, 12.4 * side, _cavern_ceiling(z - 1.5) + 0.6, z - 3.0)
			_boulder(part, Vector3(7.2 * side, -0.6, z - 1.5), Vector2(1.0, 1.6), _rng.randf_range(5.0, 7.5))
			if i % 2 == 1:
				_on(part, "crystal").lathe(Transform3D(Basis(Vector3.BACK, 0.3 * side), Vector3(6.6 * side, 0.1 - z / 9.0, z - 0.4)),
						[Vector2(0.24, 0.0), Vector2(0.3, 0.9), Vector2(0.0, 1.6)], 6)
		# The side of the ramp down into the hall.
		var skirt := _on("1/Base", "stone")
		var a := Vector3(8.0 * side, 0.0, -18.0)
		var b := Vector3(8.0 * side, CAVERN_TOP, -18.0)
		var c := Vector3(8.0 * side, 0.0, -26.0)
		if side > 0.0:
			skirt.quad(a, c, b, b)
		else:
			skirt.quad(c, a, b, b)
	for z: Vector2 in [Vector2(0.0, -4.0), Vector2(-4.0, -14.0), Vector2(-14.0, -18.0)]:
		var area := Rect2(-12.4, z.y, 24.8, z.x - z.y)
		_slope("Cavern_Ceiling", "stone", area, _cavern_ceiling(z.x), _cavern_ceiling(z.y), true)
		_slope("Cavern_Ceiling", "trim", area, _cavern_ceiling(z.x) + 0.5, _cavern_ceiling(z.y) + 0.5)
	for i: int in [3, 8, 13, 17]:
		for side: float in [-1.0, 1.0]:
			var part := "Cavern_Walls/%s" % ("E" if side > 0.0 else "W")
			var at := Vector3((4.95 + i * 0.08) * side, i / 9.0 + 2.4, -i)
			_on(part, "iron").bar(at + Vector3.UP * 1.3, at + Vector3(1.8 * side, 1.3, 0.0), 0.12)
			_lantern(part, at)
	_art = ""
	for i: int in [3, 8, 13, 17]:
		for side: float in [-1.0, 1.0]:
			_lamp(Vector3(4.7 * side, i / 9.0 + 2.8, -i), 0, EMBER, 1.6, 8.0)
	for side: float in [-1.0, 1.0]:
		_solid_box(6.2 * side, -18.0, 12.4 * side, 1.0, -1.0, 13.0)
		_solid_box(7.9 * side, -24.5, 8.1 * side, -18.0, F1, F1 + 5.0, false)
		# A rail along the ramp, which stands clear of the hall floor on both sides.
		var rail := _on("1/Base", "iron")
		for i in 6:
			var foot := Vector3(8.0 * side, _surfaces(8.0, -18.0 - 1.3 * i)[0], -18.0 - 1.3 * i)
			rail.bar(foot, foot + Vector3.UP, 0.07)
		rail.bar(Vector3(8.0 * side, CAVERN_TOP + 1.0, -18.0), Vector3(8.0 * side, 1.375, -24.5), 0.09)


func _build_tunnels() -> void:
	for tunnel: Array in [["F1_East", "Roof_East", EAST_TUNNEL, F1, 1], ["F2_Postern", "Roof_Postern", POSTERN, F2, 2]]:
		var part: String = tunnel[0]
		var area: Rect2 = tunnel[2]
		var y: float = tunnel[3]
		var middle := area.get_center()
		var out := signf(middle.x)
		_art = "A"
		_floor_sheet(part, "trim", area.grow_individual(0.0, 0.5, 0.0, 0.5), y + 0.01)
		for side: float in [-1.0, 1.0]:
			var wall := "%s/%s" % [part, "S" if side > 0.0 else "N"]
			_on(wall, "stone").block(area.position.x, y, middle.y + 2.5 * side, area.end.x, y + 4.85, middle.y + 3.1 * side)
			for i in 7:
				_boulder(wall, Vector3(middle.x + 3.0 * (i - 3), y - 0.3, middle.y + 2.9 * side), Vector2(1.7, 0.6), 5.2)
		var roof := _on(tunnel[1], "stone")
		roof.block(area.position.x, y + TUNNEL_TOP, middle.y - 3.0, area.end.x, y + 5.0, middle.y + 3.0)
		for i in 6:
			var x := (23.5 + 4.0 * i) * out
			_on(tunnel[1], "trim").block(x - 0.22, y + 4.12, middle.y - 2.6, x + 0.22, y + TUNNEL_TOP, middle.y + 2.6)
		for x: float in [27.5, 33.5, 39.5]:
			for side: float in [-1.0, 1.0]:
				_lantern("%s/%s" % [part, "S" if side > 0.0 else "N"], Vector3(x * out, y + 1.95, middle.y + 2.22 * side), 0.72)
		_art = ""
		for x: float in [27.5, 33.5, 39.5]:
			_lamp(Vector3(x * out, y + 2.6, middle.y), tunnel[4], EMBER, 1.7, 8.0)
		_solid_box(23.6 * out, area.position.y, 44.0 * out, area.end.y, y + TUNNEL_TOP, y + 5.0)


func _build_balcony() -> void:
	var part := "F3_Balcony"
	_art = "A"
	_on(part, "trim").block(-5.0, F3 - 0.4, -18.0, 5.0, F3 + 0.005, -5.0)
	for side: float in [-1.0, 1.0]:
		_parapet(part, Vector3(4.8 * side, F3, -18.0), Vector3(4.8 * side, F3, -5.0), 0.36)
		for z: float in [-5.3, -10.0, -15.0]:
			_lantern(part, Vector3(4.8 * side, F3 + 1.1, z), 0.8)
	_parapet(part, Vector3(-4.6, F3, -5.2), Vector3(4.6, F3, -5.2), 0.36)
	_art = ""
	for z: float in [-5.3, -10.0, -15.0]:
		_lamp(Vector3(4.4, F3 + 1.9, z), 3, EMBER, 1.5, 7.0)
		_lamp(Vector3(-4.4, F3 + 1.9, z), 3, EMBER, 1.5, 7.0)
	# Stone to the hip. Above it nothing can be seen, but nobody climbs over.
	for wall: Rect2 in [Rect2(4.6, -18.0, 0.4, 13.0), Rect2(-5.0, -18.0, 0.4, 13.0), Rect2(-5.0, -5.4, 10.0, 0.4)]:
		_solid_box(wall.position.x, wall.position.y, wall.end.x, wall.end.y, F3, F3 + 1.0)
		_solid_box(wall.position.x, wall.position.y, wall.end.x, wall.end.y, F3 + 1.0, F3 + 3.0, false)


# Furniture and dressing

func _lamp(at: Vector3, floor_idx: int, color := EMBER, energy := 1.6, reach := 8.0) -> void:
	_lamps.append({"pos": at, "floor": floor_idx, "color": color, "energy": energy, "range": reach})


func _flame(part: String, at: Vector3, size := 1.0) -> void:
	var flame := _on(part, "flame")
	var xf := Transform3D(Basis.IDENTITY.scaled(Vector3.ONE * size), at)
	flame.lathe(xf, [Vector2(0.0, 0.0), Vector2(0.045, 0.05), Vector2(0.03, 0.12), Vector2(0.0, 0.22)], 6, Color("ff9c3a"))
	flame.lathe(xf, [Vector2(0.05, 0.03), Vector2(0.0, 0.1)], 5, Color("ffe9a8"))


func _candle(part: String, at: Vector3, tall := 0.2) -> void:
	_on(part, "cloth").lathe(Transform3D(Basis.IDENTITY, at),
			[Vector2(0.035, 0.0), Vector2(0.035, tall), Vector2(0.0, tall)], 6, CREAM)
	_flame(part, at + Vector3.UP * tall, 0.7)


## A caged flame that stands on `at`.
func _lantern(part: String, at: Vector3, size := 1.0) -> void:
	var iron := _on(part, "iron")
	var xf := Transform3D(Basis.from_scale(Vector3.ONE * size), at)
	iron.lathe(xf, [Vector2(0.2, 0.0), Vector2(0.2, 0.06), Vector2(0.0, 0.06)], 6)
	iron.lathe(xf, [Vector2(0.24, 0.56), Vector2(0.0, 0.8)], 6)
	for i in 6:
		var out := _ray(TAU * i / 6.0) * 0.17 * size
		iron.bar(at + out, at + out + Vector3.UP * 0.58 * size, 0.03 * size)
	_flame(part, at + Vector3.UP * 0.08 * size, 2.0 * size)


func _brazier(floor_idx: int, x: float, z: float, color := EMBER) -> void:
	var part := "%d/Base" % floor_idx
	var foot := Vector3(x, FLOOR_Y[floor_idx], z)
	_on(part, "iron").lathe(Transform3D(Basis.IDENTITY, foot), [Vector2(0.47, 0.0), Vector2(0.4, 0.13), Vector2(0.09, 0.25),
			Vector2(0.09, 1.3), Vector2(0.5, 1.62), Vector2(0.58, 1.84), Vector2(0.47, 1.84), Vector2(0.0, 1.72)], 10)
	for i in 4:
		_flame(part, foot + _ray(TAU * i / 4.0) * 0.22 * float(i > 0) + Vector3.UP * 1.7, 4.6 - 0.7 * i)
	_solid_round(x, z, 0.72, foot.y, foot.y + 1.9, false)
	_lamp(foot + Vector3.UP * 2.7, floor_idx, color, 1.9, 9.0)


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


func _pillar(floor_idx: int, x: float, z: float, radius := 0.77, paint := "stone") -> void:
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
	_solid_round(x, z, radius + 0.03, base, top)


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


## A tall ladder that leans against a case in the direction `toward`.
func _ladder(floor_idx: int, foot: Vector2, toward: Vector2) -> void:
	var wood := _on("%d/Tall" % floor_idx, "plank")
	var y := FLOOR_Y[floor_idx]
	var across := Vector3(-toward.y, 0.0, toward.x) * 0.46
	var low := Vector3(foot.x, y, foot.y)
	var high := low + Vector3(toward.x, 0.0, toward.y) * 1.39 + Vector3.UP * 5.8
	wood.bar(low + across, high + across, 0.09)
	wood.bar(low - across, high - across, 0.09)
	for i in 15:
		var rung := low.lerp(high, (i + 0.7) / 15.4)
		wood.bar(rung + across, rung - across, 0.06)
	_solid_round(foot.x + toward.x * 0.35, foot.y + toward.y * 0.35, 0.5, y, y + 2.4, false)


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


func _lectern(floor_idx: int, x: float, z: float, yaw: float) -> void:
	var part := "%d/Base" % floor_idx
	var foot := Vector3(x, FLOOR_Y[floor_idx], z)
	var turn := Basis(Vector3.UP, yaw)
	_on(part, "trim").lathe(Transform3D(Basis.IDENTITY, foot), [Vector2(0.3, 0.0), Vector2(0.3, 0.1), Vector2(0.12, 0.2),
			Vector2(0.09, 0.8), Vector2(0.2, 0.95), Vector2(0.0, 0.95)], 8)
	_on(part, "wood").box(Transform3D(turn * Basis(Vector3.RIGHT, 0.45), foot + Vector3.UP * 1.0), Vector3(0.62, 0.05, 0.46))
	_open_book(part, foot + Vector3.UP * 1.05, yaw, 0.45)
	_solid_round(x, z, 0.3, foot.y, foot.y + 1.1, false)


# Ground floor

func _build_ground_floor() -> void:
	_art = "A"
	_rug(1, Rect2(-2.8, -50.0, 5.6, 24.0), CRIMSON)
	for z in COLUMN_Z:
		for side: float in [-1.0, 1.0]:
			_brazier(1, 5.0 * side, z)
			_banner("1/Tall", Vector3(COLUMN_X * side, F1 + 5.7, z + 0.8), Vector3.BACK, 1.2, 3.2, INDIGO if z == -38.0 else CRIMSON)
	_build_hearth()
	# The barracks behind their partitions, and the armoury across the hall.
	for z: float in [-37.0, -44.0, -51.0]:
		_wall_run("1/Base", "1/Tall", false, -12.0, 0.44, z - 2.75, z + 2.75, F1, F1 + 6.7, "stone")
		_bed(-20.0, z)
		_bed(-14.0, z)
	for z: float in [-40.0, -46.0, -51.0]:
		_table(1, 20.0, z, Vector3(4.0, 0.86, 1.2))
		for i in 6:
			var foot := Vector3(18.5 + 0.59 * i, F1 + 0.86, z)
			_on("1/Base", "iron").bar(foot, foot + Vector3.UP * 2.6, 0.07)
			_on("1/Base", "gold").box(Transform3D(Basis.IDENTITY, foot + Vector3.UP * 1.85), Vector3(0.44, 0.1, 0.12))
		_solid_box(18.3, z - 0.3, 21.7, z + 0.3, F1 + 0.86, F1 + 3.2, false)
	_art = ""
	_lamp(Vector3(17.6, F1 + 3.0, -43.0), 1, EMBER, 1.6, 8.0)
	_lamp(Vector3(-17.0, F1 + 3.0, -40.5), 1, EMBER, 1.6, 8.0)
	_lamp(Vector3(-17.0, F1 + 3.0, -48.0), 1, EMBER, 1.6, 8.0)
	var charter := lore_spot("lore_charter")
	_lectern(1, charter.x, charter.y, -PI / 2.0)
	# The oath, cut into a plaque on the first partition.
	var oath := lore_spot("lore_oath")
	_on("1/Base", "trim").block(-11.8, F1 + 0.6, oath.y - 0.6, -11.7, F1 + 1.0, oath.y + 0.6)
	_on("1/Tall", "trim").block(-11.8, F1 + 1.1, oath.y - 0.7, -11.68, F1 + 2.0, oath.y + 0.7)
	for i in 5:
		_on("1/Tall", "gold").block(-11.7, F1 + 1.28 + 0.13 * i, oath.y - 0.5, -11.66, F1 + 1.32 + 0.13 * i, oath.y + 0.5 - 0.12 * (i % 2))


func _build_hearth() -> void:
	var foot := Transform3D(Basis.IDENTITY, Vector3(HEARTH.x, F1, HEARTH.y))
	_on("1/Base", "stone").lathe(foot, [Vector2(3.2, 0.0), Vector2(3.2, 0.21), Vector2(2.86, 0.23), Vector2(2.86, 0.46), Vector2(0.0, 0.46)], 12)
	_on("1/Base", "gold").lathe(foot, [Vector2(2.87, 0.45), Vector2(2.87, 0.52), Vector2(2.7, 0.52)], 12)
	_on("1/Base", "iron").lathe(foot, [Vector2(1.12, 0.46), Vector2(2.34, 1.36), Vector2(2.39, 1.59), Vector2(2.1, 1.5), Vector2(0.0, 1.4)], 12)
	for i in 9:
		_flame("1/Base", foot.origin + _ray(TAU * i / 8.0) * 1.2 * float(i > 0) + Vector3.UP * 1.4, 7.0 - 3.0 * float(i > 0))
	_solid_round(HEARTH.x, HEARTH.y, 3.2, F1, F1 + 0.5)
	_solid_round(HEARTH.x, HEARTH.y, 2.4, F1 + 0.5, F1 + 2.0)
	_lamp(foot.origin + Vector3.UP * 3.2, 1, EMBER, 2.6, 12.0)


func _bed(x: float, z: float) -> void:
	_on("1/Base", "plank").block(x - 1.0, F1, z - 1.7, x + 1.0, F1 + 0.57, z + 1.7)
	_on("1/Base", "cloth").block(x - 0.98, F1 + 0.57, z - 1.48, x + 0.98, F1 + 0.69, z + 1.48, CRIMSON)
	_on("1/Base", "cloth").block(x - 0.83, F1 + 0.69, z - 1.5, x + 0.83, F1 + 0.92, z - 0.88, CREAM)
	_solid_box(x - 1.0, z - 1.7, x + 1.0, z + 1.7, F1, F1 + 0.94)


## A heavy table as wide, tall and deep as `size`.
func _table(floor_idx: int, x: float, z: float, size: Vector3) -> void:
	var y := FLOOR_Y[floor_idx]
	var half := size * 0.5
	var wood := _on("%d/Base" % floor_idx, "wood")
	wood.block(x - half.x, y + size.y - 0.12, z - half.z, x + half.x, y + size.y, z + half.z)
	for side: float in [-1.0, 1.0]:
		wood.block(x + side * (half.x - 0.1), y, z - half.z + 0.08, x + side * (half.x - 0.5), y + size.y - 0.12, z + half.z - 0.08)
	_solid_box(x - half.x, z - half.z, x + half.x, z + half.z, y, y + size.y)


# Second floor

func _build_library() -> void:
	_art = "A"
	for x: float in [-18.0, -12.0, -6.0, 0.0, 6.0, 12.0, 18.0]:
		_stack(x, -53.5)
	_stack(-17.0, -36.0)
	_stack(16.0, -36.0)
	for z in COLUMN_Z:
		_chandelier(2, 0.0, z, F2 + 4.7, 1.48, 12)
	_rug(2, Rect2(-3.2, -49.0, 6.4, 18.0), INDIGO)
	# The hidden vault in the south-east corner.
	_wall_run("2/Base", "2/Tall", false, SECRET.position.x, 0.5, -30.0, -18.0, F2, F2 + 6.7, "stone")
	_wall(2, "2/Tall", true, SECRET.position.y, 0.5, 13.0, 23.0, F2 + 6.7, [[17.5, 3.0, 4.5]])
	_art = ""
	_bookshelf(2, Vector2(13.52, -23.5), 4.0, 0.5, 3.4, PI / 2.0)
	_lamp(Vector3(17.5, F2 + 3.0, -24.0), 2, CYAN, 1.5, 8.0)
	_lamp(Vector3(16.0, F2 + 3.4, -33.6), 2, EMBER, 1.4, 7.0)
	_lamp(Vector3(-17.0, F2 + 3.4, -46.0), 2, EMBER, 1.4, 8.0)
	for id: String in ["lore_codex", "lore_forbidden"]:
		var at := lore_spot(id)
		_lectern(2, at.x, at.y, 0.0)


## One of the great cases with its ladder.
func _stack(x: float, z: float) -> void:
	_bookshelf(2, Vector2(x, z + 0.22), 4.3, 0.9, 5.84, 0.0, false, false)
	_ladder(2, Vector2(x, z + 2.1), Vector2(0.0, -1.0))
	_solid_box(x - 2.2, z - 0.25, x + 2.2, z + 0.72, F2, F2 + 5.86)
	_caps.append(["2/Base", Rect2(x - 2.12, z - 0.23, 4.24, 0.46), F2 + STUB, "wood"])


# Third floor

func _build_sanctum() -> void:
	_art = "A"
	for side: float in [-1.0, 1.0]:
		_wall_run("3/Base", "3/Tall", false, 12.0 * side, 0.5, -33.0, -21.0, F3, F3 + 8.2, "stone")
		_wall_run("3/Base", "3/Tall", true, -33.0, 0.5, minf(12.0 * side, 18.0 * side), maxf(12.0 * side, 18.0 * side), F3, F3 + 8.2, "stone")
		_table(3, 18.0 * side, -26.0, Vector3(4.0, 1.0, 1.5))
		_lantern("3/Base", Vector3(19.0 * side, F3 + 1.0, -26.0), 0.66)
		_banner("3/Tall", Vector3(COLUMN_X * side, F3 + 6.0, -37.2), Vector3.BACK, 1.2, 3.2, INDIGO)
	_art = ""
	for side: float in [-1.0, 1.0]:
		_open_book("3/Base", Vector3(17.4 * side, F3 + 1.03, -25.7), 0.0)
		_bookshelf(3, Vector2(15.0 * side, -32.5), 4.4, 0.44, 3.4, 0.0)
		_lamp(Vector3(18.0 * side, F3 + 2.4, -25.0), 3, EMBER, 1.5, 7.0)
	_build_dais()
	_build_vault()
	for i in ORACLE_LORE.size():
		_art = "A"
		_build_oracle(lore_spot(ORACLE_LORE[i]), i)
	_art = ""
	for at in ORACLE_LORE.map(lore_spot):
		_solid_round(at.x, at.y, 0.34, F3, F3 + 1.8, false)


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
	_solid_round(DAIS.x, DAIS.z, DAIS_R, F3, F3 + 1.3, false)
	_solid_round(DAIS.x, DAIS.z, 0.5, F3 + 0.4, F3 + 2.9)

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
	_lamp(DAIS + Vector3.UP * 3.5, 3, Color(1.0, 0.8, 0.42), 2.4, 10.0)
	_art = ""
	_new_part("Shaft", _parts["3/Ceiling"], DAIS)
	_on("Shaft", "shaft").lathe(Transform3D.IDENTITY, [Vector2(1.45, 0.45), Vector2(0.85, ROOF - SLAB - F3)], 20)
	_on("Shaft", "shaft").lathe(Transform3D.IDENTITY, [Vector2(0.9, 0.45), Vector2(0.5, ROOF - SLAB - F3)], 16)
	_on("3/Ceiling", "glow").lathe(foot, [Vector2(0.0, ROOF - SLAB - F3 - 0.04), Vector2(0.86, ROOF - SLAB - F3 - 0.03)], 20, CYAN)
	_on("3/Ceiling", "gold").hoop(Transform3D(Basis.IDENTITY, DAIS + Vector3.UP * (ROOF - SLAB - F3 - 0.05)), 0.94, 0.08, 20)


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


func _build_vault() -> void:
	_art = "A"
	_wall_run("3/Base", "3/Tall", false, VAULT.end.x, 0.5, -54.0, -42.0, F3, F3 + 8.2, "stone")
	_wall_run("3/Base", "3/Tall", true, VAULT.end.y, 0.5, -23.0, -19.0, F3, F3 + 8.2, "stone")
	_wall_run("3/Base", "3/Tall", true, VAULT.end.y, 0.5, -15.0, -11.0, F3, F3 + 8.2, "stone")
	# The rope hangs across the gap. It warns; it does not stop anyone.
	var last := Vector3.INF
	for i in 9:
		var here := Vector3(-19.0 + 0.5 * i, F3 + 1.27 - 0.42 * sin(PI * i / 8.0), VAULT.end.y)
		if i > 0:
			_on("3/Base", "cloth").bar(last, here, 0.09, CRIMSON.lightened(0.1))
		last = here
	for x: float in [-19.0, -15.0]:
		_on("3/Base", "gold").lathe(Transform3D(Basis.IDENTITY, Vector3(x, F3, VAULT.end.y)), [Vector2(0.22, 0.0), Vector2(0.1, 0.2),
				Vector2(0.1, 1.26), Vector2(0.18, 1.46), Vector2(0.0, 1.5)], 8)
		_solid_round(x, VAULT.end.y, 0.22, F3, F3 + 1.5, false)
	_art = ""
	var glow := _on("3/Base", "glow")
	glow.block(-18.7, F3 + 0.024, -41.46, -15.3, F3 + 0.034, -41.4, Color("ff4a63"))
	for i in 11:
		var at := Vector3(-18.5 + i * 0.3, F3 + 0.03, -41.2)
		glow.box(Transform3D(Basis(Vector3.UP, 0.8 * (i % 3)), at), Vector3(0.18, 0.012, 0.045), Color("ff6d5c"))
		glow.box(Transform3D(Basis(Vector3.UP, 1.1 + 0.6 * (i % 2)), at), Vector3(0.13, 0.012, 0.04), Color("ff6d5c"))
	_lamp(Vector3(-17.0, F3 + 3.0, -47.0), 3, Color(1.0, 0.56, 0.4), 1.8, 9.0)
	_lamp(Vector3(-17.0, F3 + 3.0, -39.0), 3, EMBER, 1.4, 7.0)


# Roof and mountain

func _build_roof() -> void:
	_art = "A"
	var y := ROOF + SLAB
	_floor_sheet("Roof_Dome", "slate", FOOT.grow(0.6), y)
	var stone := _on("Ext_Roof", "stone")
	var trim := _on("Ext_Roof", "trim")
	var corners: Array[Vector3] = [Vector3(-23.4, y, -54.4), Vector3(23.4, y, -54.4), Vector3(23.4, y, -17.6), Vector3(-23.4, y, -17.6)]
	for i in 4:
		var a := corners[i]
		var b := corners[(i + 1) % 4]
		_parapet("Ext_Roof", a, b, 0.5, 1.0)
		trim.bar(a + Vector3.DOWN * 0.2, b + Vector3.DOWN * 0.2, 0.7)
	# The great hipped roof with its spire.
	var slate := _on("Ext_Roof", "slate")
	var low := y + 1.2
	stone.block(-20.0, y, -51.0, 20.0, low, -21.0)
	var sw := Vector3(-21.0, low, -20.0)
	var se := Vector3(21.0, low, -20.0)
	var ne := Vector3(21.0, low, -52.0)
	var nw := Vector3(-21.0, low, -52.0)
	var west := Vector3(-8.0, 38.0, -36.0)
	var east := Vector3(8.0, 38.0, -36.0)
	slate.quad(sw, se, east, west)
	slate.quad(ne, nw, west, east)
	slate.quad(se, ne, east, east)
	slate.quad(nw, sw, west, west)
	trim.bar(west, east, 0.5)
	for pair: Array in [[sw, west], [nw, west], [se, east], [ne, east]]:
		trim.bar(pair[0], pair[1], 0.4)
	_turret("Ext_Roof", Vector2(DAIS.x, -36.0), 3.4, 30.0, 46.0, 60.0)
	for side: float in [-1.0, 1.0]:
		_turret("Ext_Front", Vector2(27.7 * side, -6.5), 5.0, -4.0, 26.0, 33.0)
		_turret("Ext_Rear", Vector2(30.0 * side, -19.0), 3.6, -4.0, 34.0, 43.0)
	_art = ""


## A round tower from `low` to `top` under a cone that ends at `tip`.
func _turret(part: String, at: Vector2, radius: float, low: float, top: float, tip: float) -> void:
	var xf := Transform3D(Basis.IDENTITY, Vector3(at.x, 0.0, at.y))
	_on(part, "stone").lathe(xf, [Vector2(radius, low), Vector2(radius * 0.94, top)], 12)
	_on(part, "trim").lathe(xf, [Vector2(radius * 0.94, top - 0.8), Vector2(radius * 1.12, top - 0.2), Vector2(radius * 1.12, top + 0.2),
			Vector2(0.0, top + 0.2)], 12)
	_on(part, "slate").lathe(xf, [Vector2(radius * 1.16, top + 0.2), Vector2(radius * 0.5, lerpf(top, tip, 0.5)), Vector2(0.0, tip)], 12)
	_on(part, "gold").ball(Vector3(at.x, tip + 0.2, at.y), 0.5, GOLD, 8)
	for i in 8:
		var out := _ray(TAU * (i + 0.5) / 8.0)
		_on(part, "glow").box(Transform3D(Basis(Vector3.UP, atan2(out.x, out.z)), Vector3(at.x, top - 3.0, at.y) + out * radius * 0.94),
				Vector3(radius * 0.22, 2.2, 0.12), Color("ffb14f"))


## The rock the citadel is built into. The boxes stop bodies in both versions.
func _build_mountain() -> void:
	for crag in CRAGS:
		var area: Rect2 = crag.area
		_art = "A"
		_crag(crag.part, area.grow(-0.3), crag.low, crag.high)
		_art = ""
		_solid_box(area.position.x, area.position.y, area.end.x, area.end.y, crag.low, crag.high)
	for side: float in [-1.0, 1.0]:
		_solid_box(12.4 * side, -12.0, 24.0 * side, 1.5, -6.0, 22.5)
		_solid_box(12.4 * side, -18.0, 23.6 * side, -12.0, -6.0, 22.5)
		_solid_box(17.0 * side, 1.5, 36.0 * side, 3.2, -6.0, 3.0)
		_solid_box(24.0 * side, 3.2, 36.0 * side, 4.4, -6.0, 3.0)
		_art = "A"
		_on("Ext_Front", "stone").block(12.4 * side, -6.0, -18.0, 24.0 * side, 21.0, 0.6)
		for i in 5:
			_boulder("Ext_Front", Vector3((18.5 + 4.2 * i) * side, -1.0, 2.0), Vector2(2.6, 1.9), _rng.randf_range(3.5, 6.5))
		for rock in SCREE:
			_boulder("Ext_Front", Vector3(rock.x * side, -0.6, rock.y), Vector2(rock.z, rock.z), rock.w + 0.6)
			_solid_round(rock.x * side, rock.y, rock.z * 0.92, -2.0, rock.w * 0.8)
		for lamp: Vector3 in [Vector3(11.9, 5.0, 2.0), Vector3(14.6, 3.4, 3.1)]:
			var at := Vector3(lamp.x * side, lamp.y, lamp.z)
			_on("Ext_Front", "iron").bar(at + Vector3.UP * 2.0, at + Vector3(0.0, 2.0, -lamp.z), 0.24)
			_on("Ext_Front", "iron").bar(at + Vector3.UP * 1.4, at + Vector3.UP * 2.0, 0.06)
			_lantern("Ext_Front", at, 1.18)
			_lamp(at + Vector3(-0.4 * side, 0.6, 0.6), 0, EMBER, 2.2, 11.0)
		_banner("Ext_Front", Vector3(9.4 * side, 11.0, 1.1), Vector3.BACK, 2.4, 6.0, CRIMSON)
	# The gate itself, with a wall walk over it.
	_arch("Ext_Front", "Ext_Front", true, 0.5, 1.0, 0.0, CAVERN.size.x, F1, 10.0, 13.0, "stone")
	for side: float in [-1.0, 1.0]:
		_on("Ext_Front", "stone").block(6.2 * side, -2.0, 0.0, 12.4 * side, 13.0, 1.0)
	_parapet("Ext_Front", Vector3(-12.4, 13.0, 0.5), Vector3(12.4, 13.0, 0.5), 0.8)
	_art = ""


## A block of mountain that narrows toward its broken top.
func _crag(part: String, area: Rect2, low: float, high: float) -> void:
	var rock := _on(part, "trim")
	var middle := area.get_center()
	var count := 20
	var last: Array[Vector3] = []
	for level: Vector2 in [Vector2(0.0, 1.0), Vector2(0.3, 0.97), Vector2(0.62, 0.8), Vector2(0.86, 0.5), Vector2(1.0, 0.16)]:
		var ring: Array[Vector3] = []
		for i in count:
			var out := Vector2.from_angle(TAU * i / count)
			out /= maxf(absf(out.x), absf(out.y))
			# Only ever inward, so that no tunnel is narrowed.
			var reach := level.y * (1.0 if level.x == 0.0 else _rng.randf_range(0.86, 1.0))
			var spot := middle + out * area.size * 0.5 * reach
			# And only ever down, so that no rock comes up through the floor of the postern.
			ring.append(Vector3(spot.x, lerpf(low, high, level.x) - _rng.randf_range(0.0, 1.2) * float(level.x > 0.0), spot.y))
		for i in last.size():
			var j := (i + 1) % count
			rock.quad(last[j], last[i], ring[i], ring[j])
		last = ring
	var peak := Vector3(middle.x, high, middle.y)
	for i in count:
		var j := (i + 1) % count
		rock.quad(last[j], last[i], peak, peak)


# Version B, the models

func _load_models() -> bool:
	for title: String in MODELS:
		var model := Models.load_scene(MODEL_FILE % MODELS[title])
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
func _place(model: String, title: String, parent: Node3D, at: Vector3) -> Node3D:
	var node := (_models[model] as Node3D).duplicate() as Node3D
	node.name = title
	node.position = at
	parent.add_child(node)
	_own(node)
	for piece: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
		_triangles[_art] += _count_triangles(piece.mesh)
	return node


static func _count_triangles(mesh: ArrayMesh) -> int:
	var count := 0
	for i in mesh.get_surface_count():
		count += mesh.surface_get_array_index_len(i) / 3
	return count


func _build_v2() -> void:
	_art = "B"
	for title: String in ["facade", "massif", "cavern", "interior"]:
		for piece: MeshInstance3D in _models[title].find_children("*", "MeshInstance3D", true, false):
			_hang(piece)
	# A cut wall is hollow, so its stub gets a lid.
	for cap in _caps:
		var area: Rect2 = cap[1]
		_on(cap[0], cap[3]).block(area.position.x, cap[2] - 0.08, area.position.y, area.end.x, cap[2] + 0.004, area.end.y)
	for i in range(1, 4):
		for x: float in [-COLUMN_X, COLUMN_X]:
			for z in COLUMN_Z:
				_on("%d/Base" % i, "stone").lathe(Transform3D(Basis.IDENTITY, Vector3(x, FLOOR_Y[i] + STUB, z)),
						[Vector2(0.79, 0.0), Vector2(0.0, 0.0)], 14)
	var orb := _place("orb", "ScryingOrb", _parts.Floor3, DAIS)
	for i in 3:
		_astrolabe.append(orb.get_node("AstrolabeRing%d" % (i + 1)))
	for id in ORACLE_LORE:
		var at := lore_spot(id)
		var scholar := _place("oracle", "Scholar%d" % (_scholars.size() + 1), _parts.Floor3, Vector3(at.x, F3 + 0.01, at.y))
		var glow := scholar.get_node("OrbGlow") as Node3D
		glow.set_meta("rest", glow.position)
		_scholars.append(scholar)
	_art = ""
	_drop_models()


## Finds the part a group of the model belongs to. Whatever would hide the player on its own
## floor is cut at hip height, so that the cutaway leaves a stub as it does in version A.
func _hang(piece: MeshInstance3D) -> void:
	var title := String(piece.name)
	var kind := title.get_slice("_", 1)
	if not title.begins_with("F"):
		if title == "Cavern_Walls":
			_share_out(piece, func(at: Vector3) -> String: return "Cavern_Walls/%s" % ("E" if at.x > 0.0 else "W"))
		else:
			_hang_whole(piece, title)
		return
	var floor_idx := int(title.substr(1, 1))
	var low := "%d/Base" % floor_idx
	var level := FLOOR_Y[floor_idx] + STUB
	match kind:
		"Shell":
			_share_out(piece, func(at: Vector3) -> String:
				if at.y < level:
					return low
				return "%d/Wall%s" % [floor_idx, "N" if at.z < -53.4 else ("E" if at.x > 0.0 else "W")], level)
		"Front":
			_share_out(piece, func(at: Vector3) -> String: return low if at.y < level else "%d/WallS" % floor_idx, level)
		"Columns", "Barracks", "Stacks", "Secret", "Chambers", "Vault":
			_share_out(piece, func(at: Vector3) -> String: return low if at.y < level else "%d/Tall" % floor_idx, level)
			_parts[title] = _parts["%d/Tall" % floor_idx]
		"East", "Postern":
			var middle := (EAST_TUNNEL if kind == "East" else POSTERN).get_center().y
			_share_out(piece, func(at: Vector3) -> String:
				if absf(at.z - middle) < 1.9:
					return title
				return "%s/%s" % [title, "S" if at.z > middle else "N"])
		"Vaulting", "Balcony":
			_hang_whole(piece, title)
		_:
			_parts[title] = _hang_whole(piece, low)


func _hang_whole(piece: MeshInstance3D, part: String) -> MeshInstance3D:
	return _hang_mesh(piece.mesh, String(piece.name), part)


func _hang_mesh(mesh: ArrayMesh, title: String, part: String) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	_parts[part].add_child(node)
	_own(node)
	_triangles[_art] += _count_triangles(mesh)
	return node


## Shares the triangles of a model out among parts. `sorter` is given the middle of each and
## names its part. Triangles that cross the height `level` are cut there first.
func _share_out(piece: MeshInstance3D, sorter: Callable, level := INF) -> void:
	var source := piece.mesh as ArrayMesh
	var meshes := {}
	for s in source.get_surface_count():
		var arrays := source.surface_get_arrays(s)
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		if level != INF:
			index = _cut_level(arrays, index, level)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var picks := {}
		for i in range(0, index.size(), 3):
			var part: String = sorter.call((points[index[i]] + points[index[i + 1]] + points[index[i + 2]]) / 3.0)
			if not picks.has(part):
				picks[part] = []
			(picks[part] as Array).append_array([index[i], index[i + 1], index[i + 2]])
		for part: String in picks:
			if not meshes.has(part):
				meshes[part] = ArrayMesh.new()
			var mesh: ArrayMesh = meshes[part]
			mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _keep_used(arrays, picks[part]))
			mesh.surface_set_material(mesh.get_surface_count() - 1, source.surface_get_material(s))
	for part: String in meshes:
		_hang_mesh(meshes[part], String(piece.name), part)


## Cuts every triangle that crosses `level`. New corners go to the end of `arrays`.
static func _cut_level(arrays: Array, index: PackedInt32Array, level: float) -> PackedInt32Array:
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
	var out := PackedInt32Array()
	for i in range(0, index.size(), 3):
		var tri: Array[int] = [index[i], index[i + 1], index[i + 2]]
		var over: Array[bool] = [points[tri[0]].y > level, points[tri[1]].y > level, points[tri[2]].y > level]
		if over[0] == over[1] and over[1] == over[2]:
			out.append_array(tri)
			continue
		# The corner that stands alone on its side goes first.
		var first := 0 if over[1] == over[2] else (1 if over[0] == over[2] else 2)
		var lone := tri[first]
		var b := tri[(first + 1) % 3]
		var c := tri[(first + 2) % 3]
		var fresh := points.size()
		for other: int in [b, c]:
			var t := (level - points[lone].y) / (points[other].y - points[lone].y)
			points.append(points[lone].lerp(points[other], t))
			normals.append(normals[lone].lerp(normals[other], t).normalized())
			uvs.append(uvs[lone].lerp(uvs[other], t))
			for k in 4:
				tangents.append(tangents[lone * 4 + k])
		out.append_array([lone, fresh, fresh + 1, fresh, b, c, fresh, c, fresh + 1])
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_TANGENT] = tangents
	return out


## Only the corners that `index` speaks of, counted anew.
static func _keep_used(arrays: Array, index: Array) -> Array:
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var tangents: PackedFloat32Array = arrays[Mesh.ARRAY_TANGENT]
	var place := {}
	var new_points := PackedVector3Array()
	var new_normals := PackedVector3Array()
	var new_uvs := PackedVector2Array()
	var new_tangents := PackedFloat32Array()
	var new_index := PackedInt32Array()
	for corner: int in index:
		if not place.has(corner):
			place[corner] = new_points.size()
			new_points.append(points[corner])
			new_normals.append(normals[corner])
			new_uvs.append(uvs[corner])
			new_tangents.append_array(tangents.slice(corner * 4, corner * 4 + 4))
		new_index.append(place[corner])
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = new_points
	out[Mesh.ARRAY_NORMAL] = new_normals
	out[Mesh.ARRAY_TEX_UV] = new_uvs
	out[Mesh.ARRAY_TANGENT] = new_tangents
	out[Mesh.ARRAY_INDEX] = new_index
	return out


# What the reveal shows

func _build_traces() -> void:
	_new_part("Traces2", _parts.Floor2)
	_new_part("Traces3", _parts.Floor3)
	# The seam of the hidden door, on the library side.
	var seam := _on("Traces2", "trace")
	for side: float in [-1.0, 1.0]:
		var x := 17.5 + 1.54 * side
		seam.bar(Vector3(x, F2, -30.32), Vector3(x, F2 + 4.4, -30.32), 0.04)
		for i in 6:
			var y := F2 + 0.4 + 0.7 * i
			seam.bar(Vector3(x + 0.1 * side, y, -30.32), Vector3(x + (0.7 + 0.2 * (i % 3)) * side, y, -30.32), 0.025)
	var trace := _on("Traces3", "trace")
	var lift := DAIS + Vector3.UP * 0.05
	for radius: float in [1.85, 2.8]:
		for i in 48:
			if i % 8 != 3:
				trace.bar(lift + _ray(TAU * i / 48.0) * radius, lift + _ray(TAU * (i + 1) / 48.0) * radius, 0.03)
	for i in 12:
		var a := TAU * i / 12.0
		trace.bar(lift + _ray(a) * 1.65, lift + _ray(a) * 2.8, 0.025)
		if i % 2 == 0:
			var bend := lift + _ray(a) * 3.4
			trace.bar(lift + _ray(a) * 2.8, bend, 0.025)
			trace.bar(bend, lift + _ray(a + 0.2) * 4.0, 0.025)
			trace.box(Transform3D(Basis.IDENTITY, lift + _ray(a + 0.2) * 4.0), Vector3(0.12, 0.02, 0.12))


## A small turning star over everything that can be read.
func _build_markers() -> void:
	for entry in LORE:
		var title: String = "Star_%s" % entry.id
		var lift := 0.75 if entry.floor == 3 else 0.62
		var node := _new_part(title, _parts["Floor%d" % entry.floor], entry.pos + Vector3.UP * lift)
		if entry.id == "lore_oath":
			node.position.x += 0.25
		node.set_meta("rest", node.position.y)
		_on(title, "glow").lathe(Transform3D.IDENTITY, [Vector2(0.0, -0.11), Vector2(0.06, 0.0), Vector2(0.0, 0.11)], 4, Color("ffe08a"))
		_markers.append(node)


# Bodies for the camera's own collision

func _build_bodies() -> void:
	var bodies: Array[StaticBody3D] = [_new_body("SolidOutside")]
	for i in range(1, 4):
		bodies.append(_new_body("Solid%d" % i))
	for solid in _solids:
		if not solid.opaque:
			continue
		var level := 1 + int(solid.low >= F2 - 0.1) + int(solid.low >= F3 - 0.1)
		var body := bodies[level if FOOT.grow(WALL).has_point(solid.at) else 0]
		var middle := Vector3(solid.at.x, (solid.low + solid.high) * 0.5, solid.at.y)
		var tall := solid.high - solid.low
		if solid.shape == Solid.Shape.BOX:
			_collide_box(body, Transform3D(Basis(Vector3.UP, solid.yaw), middle), Vector3(solid.half.x * 2.0, tall, solid.half.y * 2.0))
		else:
			var round_shape := CylinderShape3D.new()
			round_shape.radius = solid.radius
			round_shape.height = tall
			_collide(body, round_shape, Transform3D(Basis.IDENTITY, middle))
	for i in 2:
		var stair := STAIRS[i]
		var y := FLOOR_Y[i + 2]
		var well := Rect2(stair.x - STAIR_OUT, stair.z - STAIR_OUT, STAIR_OUT * 2.0, STAIR_OUT * 2.0)
		for area in _around(well):
			_collide_slab(bodies[i + 2], area, y)
		_collide_slab(bodies[i + 2], Rect2(stair.x, stair.z, STAIR_OUT * 0.8, STAIR_OUT * 0.8), y)
	_collide_slab(bodies[1], FOOT, F1)
	_collide_slab(bodies[3], FOOT, ROOF + SLAB)
	_collide_slab(bodies[3], BALCONY.grow_individual(0.4, 0.0, 0.4, 0.4), F3)
	_collide_slab(bodies[0], EAST_TUNNEL, F1)
	_collide_slab(bodies[0], POSTERN, F2)
	_collide_slope(bodies[0], CAVERN, 0.0, CAVERN_TOP)
	_collide_slope(bodies[1], ENTRY, CAVERN_TOP, 0.0)
	for z: Vector2 in [Vector2(0.0, -4.0), Vector2(-4.0, -14.0), Vector2(-14.0, -18.0)]:
		_collide_slope(bodies[0], Rect2(CAVERN.position.x, z.y, CAVERN.size.x, z.x - z.y), _cavern_ceiling(z.x) + 0.5, _cavern_ceiling(z.y) + 0.5, 0.5)


## The four pieces of floor that are left around a square well.
func _around(well: Rect2) -> Array[Rect2]:
	var a := FOOT.position
	var b := FOOT.end
	return [Rect2(a.x, a.y, well.position.x - a.x, FOOT.size.y), Rect2(well.end.x, a.y, b.x - well.end.x, FOOT.size.y),
		Rect2(well.position.x, a.y, well.size.x, well.position.y - a.y),
		Rect2(well.position.x, well.end.y, well.size.x, b.y - well.end.y)]


func _new_body(title: String) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = title
	body.collision_layer = SOLID_LAYER
	body.collision_mask = 0
	_citadel.add_child(body)
	return body


func _collide_slab(body: StaticBody3D, area: Rect2, top: float) -> void:
	_collide_slope(body, area, top, top)


## A slab whose top is `south` high at the +Z edge and `north` high at the other.
func _collide_slope(body: StaticBody3D, area: Rect2, south: float, north: float, thick := SLAB) -> void:
	var middle := area.get_center()
	var tilt := Basis(Vector3.RIGHT, atan2(north - south, area.size.y))
	var at := Vector3(middle.x, (south + north) * 0.5, middle.y) - tilt.y * thick * 0.5
	_collide_box(body, Transform3D(tilt, at), Vector3(area.size.x, thick, Vector2(area.size.y, north - south).length()))


func _collide_box(body: StaticBody3D, xf: Transform3D, size: Vector3) -> void:
	var shape := BoxShape3D.new()
	shape.size = size
	_collide(body, shape, xf)


func _collide(body: StaticBody3D, shape: Shape3D, xf: Transform3D) -> void:
	var node := CollisionShape3D.new()
	node.shape = shape
	node.transform = xf
	body.add_child(node)
	_colliders += 1


# A few real lights, lent to whichever lamps are nearest

func _build_lights() -> void:
	for i in MAX_LIGHTS:
		var light := OmniLight3D.new()
		light.name = "Lamp%d" % i
		light.light_energy = 0.0
		light.shadow_enabled = false
		light.omni_attenuation = 1.2
		light.visible = false
		_citadel.add_child(light)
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
	var floor_idx := _floor_of(player_pos)
	var near: Array[Vector2] = []
	for i in _lamps.size():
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
