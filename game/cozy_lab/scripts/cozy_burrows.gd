extends Node3D
## The three goblin burrows, one near each thief's nest. What a thief gets away with is put
## here, and holding F digs it out again. Each stands there twice, once built here (Version A)
## and once as a Blender model (Version B), with one of them shown.
##
## An item is in exactly one place: deposit_stolen_item() takes it in, and the step() that
## hands it back in `recovered` has let go of it. If something then doesn't fit in the satchel,
## deposit it again. No lights: the glow and the motes only look bright.

const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Loader := preload("res://diorama/scripts/glb_loader.gd")

const MODEL := "res://cozy_lab/assets/models_v2/goblin_burrow_v2.glb"
const REACH := 2.5
const HOLD_TIME := 0.65
const LABEL := "[Hold F] Recover Stolen Loot from Goblin Burrow"
const MOTES := 9
const MOTE_RISE := 1.7                 ## metres, before one fades and starts over
const BRIGHTEN := 2.5                  ## of the glow, per second

## `face` is where the entrance looks: at the nest of the thief who digs there.
const BURROWS: Array[Dictionary] = [
	{"id": "burrow_root_hollow", "region": "root_hollow", "pos": Vector3(-12.5, 1.2, -13.5), "face": Vector2(-9.6, -14.8)},
	{"id": "burrow_emerald_fen", "region": "emerald_fen", "pos": Vector3(34.0, 0.5, 18.0), "face": Vector2(30.2, 22.0)},
	{"id": "burrow_briar_deep", "region": "briar_deep", "pos": Vector3(-34.5, 1.2, -18.5), "face": Vector2(-31.6, -17.2)},
]
## Where the loot shines, in a burrow's own space. The front is +Z.
const STASH := Vector3(0.61, 0.5, 0.75)

const EMERALD := Color("22b86b")
const GOLD := Color("ffd75a")
const PHOSPHOR := Color("68ffae")
const MOSS := Color("5d8a3c")
const MOSS_DARK := Color("3d6430")
const ROOT := Color("7a5236")
const ROOT_DARK := Color("553725")
const HOLLOW := Color("150f16")
const PLANK := Color("a5733f")
const BRASS := Color("d8a13c")


class Burrow extends Node3D:
	var id := ""
	var region := ""
	var stashed_items: Array[Dictionary] = []
	var hold := 0.0                    ## how far F has got, 0 to 1
	var shine := 0.0                   ## 0 empty, 1 with loot in it
	var plain: Node3D
	var refined: Node3D                ## null where the model could not be loaded
	var glows: Array[StandardMaterial3D] = [] ## of the crate, in either version
	var beacon: MeshInstance3D
	var motes: MultiMeshInstance3D
	var haze: StandardMaterial3D       ## of the beacon and the motes


	func shows_loot() -> bool:
		return shine > 0.0


	func pose(clock: float, tint: Color) -> void:
		var pulse := 1.0 + 0.18 * sin(3.0 * clock)
		for glow in glows:
			glow.emission_energy_multiplier = lerpf(0.05, 2.2 * pulse, shine)
		beacon.visible = shows_loot()
		motes.visible = shows_loot()
		if not shows_loot():
			return
		haze.albedo_color = Color(tint, 0.34 * shine * pulse)
		beacon.scale = Vector3(1.0, shine, 1.0)
		for i in MOTES:
			var way := fposmod(clock * 0.32 + float(i) / MOTES, 1.0)
			var turn := TAU * 0.618 * i + 1.4 * way
			var size := 0.055 * sin(PI * way) * shine
			var spot := STASH + Vector3(cos(turn), 0.0, sin(turn)) * lerpf(0.12, 0.34, way) + Vector3.UP * MOTE_RISE * way
			motes.multimesh.set_instance_transform(i, Transform3D(Basis(Vector3.UP, 3.0 * clock + i).scaled(Vector3.ONE * maxf(size, 1e-4)), spot))


var art_v2 := false
var reveal := 0.0
var burrows: Array[Burrow] = []        ## in the order of BURROWS

var _clock := 0.0
var _must_let_go := false              ## F is still down from the last recovery
var _skins: Array[StandardMaterial3D] = [] ## what the reveal reaches


func _init() -> void:
	name = "CozyBurrows"
	var model := Loader.load_scene(MODEL)
	var paint := _own(_make_paint())
	var worn := {}                     # the model's materials, each copied once
	for spec in BURROWS:
		var burrow := Burrow.new()
		burrow.name = (spec.id as String).to_pascal_case()
		burrow.id = spec.id
		burrow.region = spec.region
		burrow.position = spec.pos
		burrow.rotation.y = atan2(spec.face.x - spec.pos.x, spec.face.y - spec.pos.z)
		add_child(burrow)
		burrows.append(burrow)
		_build_plain(burrow, paint)
		if model != null:
			_add_refined(burrow, model.duplicate(), worn)
		_build_beacon(burrow)
	if model != null:
		model.free()
	setup(Layout.get_ground_height)
	set_art_version(art_v2)
	reset()


## `ground_fn(x, z)` is the height of the ground there. Without this call the burrows already
## stand on the ground of the cozy layout.
func setup(ground_fn: Callable) -> void:
	for burrow in burrows:
		var ground: float = ground_fn.call(burrow.position.x, burrow.position.z)
		if is_finite(ground):
			burrow.position.y = ground


## True shows the Blender model, false the one built here. Takes effect at once and leaves the
## loot alone.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for burrow in burrows:
		var is_refined := use_v2 and burrow.refined != null
		burrow.plain.visible = not is_refined
		if burrow.refined != null:
			burrow.refined.visible = is_refined


## Puts what a thief got away with into the burrow of its region, or the one nearest to `from`
## where a region has none. Answers {burrow_id, pos, region}, or {} if there was no item.
func deposit_stolen_item(region_id: String, item: Dictionary, from := Vector3.ZERO) -> Dictionary:
	if item.is_empty() or item.get("qty", 1) <= 0:
		return {}
	var burrow := burrows[0]
	for other in burrows:
		if other.region == region_id:
			burrow = other
			break
		if other.position.distance_to(from) < burrow.position.distance_to(from):
			burrow = other
	burrow.stashed_items.append(item.duplicate(true))
	return {"burrow_id": burrow.id, "pos": burrow.position, "region": burrow.region}


## `prompt` is {} unless a burrow with loot in it is in reach. `recovered` is filled only on the
## tick the hold is done, and `pos` is then the burrow it came from.
func step(dt: float, player_pos: Vector3, hold_f: bool) -> Dictionary:
	if not hold_f:
		_must_let_go = false
	var near := _in_reach(player_pos)
	var recovered: Array[Dictionary] = []
	for burrow in burrows:
		if burrow != near or not hold_f or _must_let_go:
			burrow.hold = 0.0
	if near != null and hold_f and not _must_let_go:
		near.hold = minf(1.0, near.hold + dt / HOLD_TIME)
		if near.hold >= 1.0 - 1e-5:
			recovered = near.stashed_items
			near.stashed_items = []
			near.hold = 0.0
			_must_let_go = true

	_clock += dt
	for burrow in burrows:
		burrow.shine = move_toward(burrow.shine, 0.0 if burrow.stashed_items.is_empty() else 1.0, BRIGHTEN * dt)
		burrow.pose(_clock, _tint())
	return {"prompt": _prompt(near), "recovered": recovered, "pos": near.position if near != null else Vector3.ZERO}


## The burrows with loot in them: [{burrow_id, region, pos, count, items}].
func get_active_burrow_markers() -> Array[Dictionary]:
	var markers: Array[Dictionary] = []
	for burrow in burrows:
		if not burrow.stashed_items.is_empty():
			markers.append({"burrow_id": burrow.id, "region": burrow.region, "pos": burrow.position,
				"count": burrow.stashed_items.size(), "items": burrow.stashed_items.duplicate(true)})
	return markers


## 0 is the surface, 1 the circuitry beneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for skin in _skins:
		skin.emission_energy_multiplier = 0.13 * reveal


## Empties the burrows. For the start of another raid only: what was in them is gone.
func reset() -> void:
	_must_let_go = false
	for burrow in burrows:
		burrow.stashed_items = []
		burrow.hold = 0.0
		burrow.shine = 0.0
		burrow.pose(_clock, _tint())


func get_stats() -> Dictionary:
	var count := 0
	for burrow in burrows:
		count += burrow.stashed_items.size()
	return {"burrows": burrows.size(), "stashed_count": count, "active": get_active_burrow_markers().size(),
		"art_version": "B" if art_v2 else "A",
		"v2_loaded": burrows.filter(func(burrow: Burrow) -> bool: return burrow.refined != null).size(),
		"lights": find_children("*", "Light3D", true, false).size()}


func _tint() -> Color:
	return GOLD.lerp(PHOSPHOR, reveal * 0.6)


func _in_reach(player_pos: Vector3) -> Burrow:
	var best: Burrow = null
	var nearest := REACH
	for burrow in burrows:
		var off := player_pos - burrow.position
		var distance := Vector2(off.x, off.z).length()
		if not burrow.stashed_items.is_empty() and distance <= nearest and absf(off.y) <= REACH:
			nearest = distance
			best = burrow
	return best


static func _prompt(burrow: Burrow) -> Dictionary:
	if burrow == null or burrow.stashed_items.is_empty():
		return {}
	return {"action": "burrow", "label": LABEL, "progress": burrow.hold,
		"detail": "%d item(s) recovered" % burrow.stashed_items.size(), "burrow_id": burrow.id, "pos": burrow.position}


# Building

static func _make_paint() -> StandardMaterial3D:
	var paint := StandardMaterial3D.new()
	paint.vertex_color_use_as_albedo = true
	paint.vertex_color_is_srgb = true
	paint.roughness = 0.9
	paint.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	paint.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	return paint


## A copy that the reveal can reach.
func _own(source: StandardMaterial3D) -> StandardMaterial3D:
	var skin := source.duplicate() as StandardMaterial3D
	skin.emission_enabled = true
	skin.emission = EMERALD
	skin.emission_energy_multiplier = 0.0
	_skins.append(skin)
	return skin


static func _add_mesh(parent: Node3D, title: String, mesh: Mesh, paint: Material, has_shadow := false) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = paint
	if not has_shadow:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(node)
	return node


## Version A: a mossy mound with a dark mouth under two arches of root, and a crate beside it.
static func _build_plain(burrow: Burrow, paint: Material) -> void:
	burrow.plain = Node3D.new()
	burrow.plain.name = "VersionA"
	burrow.add_child(burrow.plain)
	var b := Castle.Batch.new()
	b.ball(Vector3(0.0, 0.12, -0.45), 0.98, MOSS, 14, 1.05)
	b.ball(Vector3(-0.62, 0.05, -0.3), 0.46, MOSS_DARK, 10, 0.9)
	b.ball(Vector3(0.66, 0.05, -0.4), 0.42, MOSS_DARK, 10, 0.9)
	var forward := Transform3D(Basis(Vector3.RIGHT, PI / 2.0), Vector3(0.0, 0.32, 0.4))
	b.lathe(forward, [Vector2(0.66, 0.0), Vector2(0.62, 0.16), Vector2(0.0, 0.14)], 14, HOLLOW)
	for arch: Array in [[0.86, 1.12, 0.5, 0.2, ROOT], [0.72, 0.94, 0.62, 0.13, ROOT_DARK]]:
		var last := Vector3(arch[0], -0.05, arch[2])
		for i in range(1, 9):
			var turn := PI * i / 8.0
			var next := Vector3(cos(turn) * arch[0], sin(turn) * arch[1] - 0.05, arch[2] + 0.05 * sin(5.0 * turn))
			b.bar(last, next, arch[3] * (1.0 + 0.15 * sin(3.0 * i)), arch[4])
			last = next
	for tuft: Array in [[-0.55, 0.86, 0.12], [0.1, 1.1, 0.14], [0.6, 0.78, 0.11]]:
		b.ball(Vector3(tuft[0], tuft[1], 0.48), tuft[2], MOSS, 8, 0.6)
	# The crate. Its lid is ajar, and the loot shines out from under it.
	b.block(0.34, 0.0, 0.52, 0.88, 0.36, 0.94, PLANK)
	for x: float in [0.33, 0.83]:
		b.block(x, 0.0, 0.5, x + 0.06, 0.4, 0.96, ROOT_DARK)
	b.box(Transform3D(Basis(Vector3.RIGHT, -0.4), Vector3(0.61, 0.52, 0.66)), Vector3(0.6, 0.05, 0.44), PLANK.lightened(0.12))
	b.block(0.56, 0.2, 0.94, 0.66, 0.3, 0.96, BRASS)
	_add_mesh(burrow.plain, "Den", b.to_mesh(), paint, true)
	var loot := Castle.Batch.new()
	loot.ball(Vector3(0.61, 0.36, 0.76), 0.17, Color.WHITE, 8, 0.5)
	var glow := StandardMaterial3D.new()
	glow.albedo_color = GOLD.darkened(0.45)
	glow.emission_enabled = true
	glow.emission = GOLD
	_add_mesh(burrow.plain, "StashGlow", loot.to_mesh(), glow)
	burrow.glows.append(glow)


## Version B. Only the glow belongs to one burrow alone, the rest of the paint is shared.
func _add_refined(burrow: Burrow, model: Node3D, worn: Dictionary) -> void:
	burrow.refined = model
	model.name = "VersionB"
	burrow.add_child(model)
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in node.mesh.get_surface_count():
			var source := node.mesh.surface_get_material(i) as StandardMaterial3D
			if node.name == "StashGlow":
				var glow := source.duplicate() as StandardMaterial3D
				node.set_surface_override_material(i, glow)
				node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
				burrow.glows.append(glow)
			else:
				if not worn.has(source):
					worn[source] = _own(source)
				node.set_surface_override_material(i, worn[source])


## A shaft of light that isn't one, and the motes that rise in it.
static func _build_beacon(burrow: Burrow) -> void:
	burrow.haze = StandardMaterial3D.new()
	burrow.haze.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	burrow.haze.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	burrow.haze.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	burrow.haze.vertex_color_use_as_albedo = true
	var shaft := Castle.Batch.new()
	shaft.lathe(Transform3D.IDENTITY, [Vector2(0.17, 0.0), Vector2(0.11, 1.2)], 10, Color(0.6, 0.6, 0.6))
	shaft.lathe(Transform3D.IDENTITY, [Vector2(0.11, 1.2), Vector2(0.0, 2.6)], 10, Color(0.3, 0.3, 0.3))
	burrow.beacon = _add_mesh(burrow, "Beacon", shaft.to_mesh(), burrow.haze)
	burrow.beacon.position = STASH
	var mote := Castle.Batch.new()
	mote.lathe(Transform3D.IDENTITY, [Vector2(0.0, -1.0), Vector2(0.6, 0.0), Vector2(0.0, 1.0)], 4)
	burrow.motes = MultiMeshInstance3D.new()
	burrow.motes.name = "Motes"
	burrow.motes.multimesh = MultiMesh.new()
	burrow.motes.multimesh.transform_format = MultiMesh.TRANSFORM_3D
	burrow.motes.multimesh.mesh = mote.to_mesh()
	burrow.motes.multimesh.instance_count = MOTES
	burrow.motes.material_override = burrow.haze
	burrow.motes.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	burrow.add_child(burrow.motes)
