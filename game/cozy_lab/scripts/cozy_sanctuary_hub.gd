extends Node3D
## The round court of the Moonlit Bridge & Overlook: the compass hearth in its middle and three
## workshops about it, the satchel tailor's stall, the herbalist's cauldron and the spell
## lectern. Each stands there twice, once built here out of boxes and lathes (Version A) and
## once as a Blender model (Version B), with one of them shown.
##
## It opens no window and reads no keys. step() says which station is in reach, and whoever
## asked opens CozyHubUi with it. No lights: what glows here only looks bright.

const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Loader := preload("res://diorama/scripts/glb_loader.gd")

const MODEL_DIR := "res://cozy_lab/assets/models_v2/"
const HEARTH_MODEL := "res://cozy_lab/assets/models_v3/sanctuary_compass_hearth_v3.glb"
## The middle of the court, where the hearth stands and which every workshop faces.
const FACING := Vector3(12.2, 0.0, 16.2)
const HEARTH_RADIUS := 1.85
## How high up its fire is heard from.
const HEARTH_FIRE := 1.8
const REACH := 2.6
## Further above or below than this is another level, as under the bridge.
const REACH_UP := 2.5
const SPIN := 0.7                      ## radians a second
const PHOSPHOR := Color("68ffae")

## `solids` are rounded boxes in the station's own space, whose front is +Z: a middle, half a
## size, and how far it reaches beyond that.
const STATIONS: Array[Dictionary] = [
	{"id": "tailor", "name": "Quartermaster & Satchel Tailor Stall", "pos": Vector3(19.0, 0.4, 14.6),
		"model": "sanctuary_tailor_stall", "detail": "Satchels, provisions and the stash merchant",
		"solids": [[Vector2(0.0, 0.0), Vector2(1.15, 0.65), 0.1]]},
	{"id": "cauldron", "name": "Herbalist's Alchemy Cauldron", "pos": Vector3(5.6, 0.4, 14.4),
		"model": "sanctuary_alchemy_cauldron", "detail": "Brew salves, draughts and charms",
		"solids": [[Vector2(-0.17, 0.22), Vector2.ZERO, 0.72], [Vector2(0.0, -0.55), Vector2(0.85, 0.05), 0.12],
			[Vector2(0.71, 0.4), Vector2.ZERO, 0.28]]},
	{"id": "lectern", "name": "Arcane Spell Lectern", "pos": Vector3(12.2, 0.4, 23.2),
		"model": "sanctuary_spell_lectern", "detail": "Spells, staff focuses and Oracle standing",
		"solids": [[Vector2.ZERO, Vector2.ZERO, 0.78]]},
]

const PLUM := Color("5c2a72")
const ROSE := Color("d977a8")
const LILAC := Color("a9a6dc")
const LEATHER := Color("8a4f2c")
const LEATHER_DARK := Color("5b3020")
const CREAM := Color("ecdcb4")
const WAX := Color("f3e6c8")
const LEAF := Color("3f8a4c")
const CORAL := Color("f0937a")
const KETTLE := Color("2b2440")
const MINT := Color("7df5c4")
const EMBER := Color("ff7a30")
const HONEY := Color("ffc45e")
const MOON := Color("a8f4ff")

var art_v2 := true
var reveal := 0.0
var stations: Array[Node3D] = []       ## in the order of STATIONS
var versions_a: Array[Node3D] = []
## null where the model could not be loaded. Version A then stands in for it.
var versions_b: Array[Node3D] = []
var hearth: Node3D
var hearth_a: Node3D
var hearth_b: Node3D                   ## null like those above

var _clock := 0.0
var _paints := {}
var _reveal_paints: Array[ShaderMaterial] = []
var _cool_glows: Array[Array] = []     ## [material, its colour before the reveal]
## What moves, each with the transform it rests at.
var _bubbles := {}
var _rings := {}
var _flames: Array[AnimationPlayer] = []


func _init() -> void:
	name = "CozySanctuaryHub"
	_make_paints()
	var builders: Array[Callable] = [_build_stall, _build_cauldron, _build_lectern]
	for k in STATIONS.size():
		var spec := STATIONS[k]
		var station := Node3D.new()
		station.name = (spec.id as String).capitalize()
		station.position = spec.pos
		var ahead: Vector3 = FACING - spec.pos
		station.rotation.y = atan2(ahead.x, ahead.z)
		add_child(station)
		stations.append(station)
		var plain := Node3D.new()
		plain.name = "VersionA"
		station.add_child(plain)
		versions_a.append(plain)
		builders[k].call(plain)
		versions_b.append(_load_model(MODEL_DIR + spec.model + ".glb", station))
	hearth = Node3D.new()
	hearth.name = "CompassHearth"
	hearth.position = FACING + Vector3.UP * 0.4
	add_child(hearth)
	hearth_a = Node3D.new()
	hearth_a.name = "VersionA"
	hearth.add_child(hearth_a)
	_build_hearth(hearth_a)
	hearth_b = _load_model(HEARTH_MODEL, hearth)
	set_art_version(true)


## `height_fn(x, z)` is the height of the ground there.
func setup(height_fn: Callable) -> void:
	for thing: Node3D in stations + [hearth]:
		thing.position.y = height_fn.call(thing.position.x, thing.position.z)


## True shows the Blender models, false the ones built here. Takes effect at once.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for k in stations.size():
		_show_version(versions_a[k], versions_b[k])
	_show_version(hearth_a, hearth_b)


func _show_version(plain: Node3D, refined: Node3D) -> void:
	plain.visible = not art_v2 or refined == null
	if refined != null:
		refined.visible = art_v2


## `prompt` is {} out of reach, else {action, station, label, detail}. `hearth_pos` is where the
## court's fire can be heard from.
func step(dt: float, player_pos: Vector3) -> Dictionary:
	_clock += dt
	for ring: Node3D in _rings:
		ring.transform = (_rings[ring] as Transform3D).rotated_local(Vector3.UP, fposmod(_clock * SPIN, TAU))
	for bubbles: Node3D in _bubbles:
		bubbles.transform = (_bubbles[bubbles] as Transform3D).translated(Vector3.UP * 0.02 * sin(_clock * 2.3))
	for flames in _flames:
		flames.advance(dt)
	if reveal > 0.0:
		for paint in _reveal_paints:
			paint.set_shader_parameter("clock", _clock)
	var prompt := {}
	var near := get_nearest_station(player_pos)
	if not near.is_empty():
		prompt = {"action": "hub", "station": near.station, "label": "[F] Open %s" % near.name, "detail": near.detail}
	return {"prompt": prompt, "hearth_pos": hearth.position + Vector3.UP * HEARTH_FIRE}


## Returns {station, name, detail, pos, distance}, {} if none is within `max_dist`.
func get_nearest_station(player_pos: Vector3, max_dist := REACH) -> Dictionary:
	var best := {}
	for k in stations.size():
		var off := player_pos - stations[k].position
		var distance := Vector2(off.x, off.z).length()
		if distance <= max_dist and absf(off.y) <= REACH_UP and (best.is_empty() or distance < best.distance):
			best = {"station": STATIONS[k].id, "name": STATIONS[k].name, "detail": STATIONS[k].detail,
				"pos": stations[k].position, "distance": distance}
	return best


func is_blocked(x: float, z: float, radius: float) -> bool:
	if Vector2(x - hearth.position.x, z - hearth.position.z).length() < HEARTH_RADIUS + radius:
		return true
	for k in stations.size():
		var local := (Vector2(x, z) - Vector2(stations[k].position.x, stations[k].position.z)).rotated(stations[k].rotation.y)
		for solid: Array in STATIONS[k].solids:
			var past: Vector2 = ((local - solid[0]).abs() - solid[1]).max(Vector2.ZERO)
			if past.length() < solid[2] + radius:
				return true
	return false


## 0 is the surface, 1 the circuitry beneath.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for paint in _reveal_paints:
		paint.set_shader_parameter("reveal", reveal)
	for pair in _cool_glows:
		var glow: StandardMaterial3D = pair[0]
		glow.albedo_color = (pair[1] as Color).lerp(PHOSPHOR, reveal * 0.8)
		glow.emission = glow.albedo_color


## `v2_loaded` counts the workshops' models; the hearth's has a word of its own.
func get_stats() -> Dictionary:
	return {"stations": stations.size(), "art_version": "B" if art_v2 else "A",
		"v2_loaded": versions_b.filter(func(model: Node3D) -> bool: return model != null).size(),
		"hearth_loaded": hearth_b != null,
		"lights": find_children("*", "Light3D", true, false).size()}


# Version B

func _load_model(path: String, station: Node3D) -> Node3D:
	var model := Loader.load_scene(path)
	if model == null:
		return null
	model.name = "VersionB"
	station.add_child(model)
	_dress(model)
	for part: String in ["Elixir", "FocusRing"]:
		var node := model.find_child(part, true, false) as Node3D
		if node != null:
			(_bubbles if part == "Elixir" else _rings)[node] = node.transform
	for player: AnimationPlayer in model.find_children("*", "AnimationPlayer", true, false):
		# step() moves it on, so it stops when the game does.
		player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		var clip := player.get_animation_list()[0]
		player.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
		player.play(clip)
		_flames.append(player)
	return model


## The diorama's shader for all but glass and what glows, which would go dull in it.
func _dress(model: Node3D) -> void:
	var kept: Array[Array] = []
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for i in node.mesh.get_surface_count():
			var worn := node.mesh.surface_get_material(i) as StandardMaterial3D
			if worn != null and (worn.emission_enabled or worn.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED):
				kept.append([node, i, worn])
	Loader.apply_diorama_materials(model, _reveal_paints)
	for entry in kept:
		var worn: StandardMaterial3D = entry[2]
		(entry[0] as MeshInstance3D).mesh.surface_set_material(entry[1], worn)
		var cool := worn.emission_enabled and worn.albedo_color.r < worn.albedo_color.g
		if cool and not _cool_glows.any(func(pair: Array) -> bool: return pair[0] == worn):
			_cool_glows.append([worn, worn.albedo_color])


# Version A

func _make_paints() -> void:
	for pair: Array in [["stone", "PM_TrimStone"], ["wood", "PM_DarkWood"], ["plank", "PM_PlankWood"], ["gold", "PM_Gold"]]:
		# Copies, so that the reveal here does not reach other scenes.
		var paint := Mats.get_material(pair[1]).duplicate() as ShaderMaterial
		_paints[pair[0]] = paint
		_reveal_paints.append(paint)
	var cloth := StandardMaterial3D.new()
	cloth.vertex_color_use_as_albedo = true
	cloth.vertex_color_is_srgb = true
	cloth.roughness = 0.85
	cloth.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	cloth.specular_mode = BaseMaterial3D.SPECULAR_TOON
	_paints.cloth = cloth
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.vertex_color_use_as_albedo = true
	glow.vertex_color_is_srgb = true
	glow.albedo_color = Color(1.3, 1.3, 1.3)
	_paints.glow = glow


func _new_batches() -> Dictionary:
	var batches := {}
	for paint: String in _paints:
		batches[paint] = Castle.Batch.new()
	return batches


## One mesh for each paint that was used.
func _commit(batches: Dictionary, parent: Node3D) -> void:
	for paint: String in batches:
		var batch: Castle.Batch = batches[paint]
		if batch.triangles() == 0:
			continue
		var node := MeshInstance3D.new()
		node.name = paint.capitalize()
		node.mesh = batch.to_mesh()
		node.material_override = _paints[paint]
		if paint == "glow":
			node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		parent.add_child(node)


static func _at(x: float, y: float, z: float, basis := Basis.IDENTITY) -> Transform3D:
	return Transform3D(basis, Vector3(x, y, z))


## An eight-sided step with a compass laid in gold, and a tall lantern on a stem in its middle.
func _build_hearth(parent: Node3D) -> void:
	var b := _new_batches()
	# Flat sides, not corners, to the four winds.
	var turned := Basis(Vector3.UP, PI / 8.0)
	b.stone.lathe(_at(0.0, 0.0, 0.0, turned), [Vector2(1.8, 0.0), Vector2(1.8, 0.09), Vector2(1.72, 0.15), Vector2(0.0, 0.15)], 8)
	for ring: Array in [[1.58, 0.022], [1.16, 0.014]]:
		b.gold.hoop(_at(0.0, 0.15, 0.0, turned), ring[0], ring[1], 8)
	# Eight points, the four winds the longest, and a rune between each two.
	for k in 8:
		var turn := TAU * k / 8.0
		var out := Vector3(sin(turn), 0.0, -cos(turn))
		var far := 1.44 if k % 2 == 0 else 1.04
		b.gold.bar(out * 0.5 + Vector3.UP * 0.155, out * far + Vector3.UP * 0.155, 0.05 if k % 2 == 0 else 0.03)
		b.gold.box(_at(out.x * far, 0.158, out.z * far, Basis(Vector3.UP, PI / 4.0 - turn)), Vector3(0.12, 0.03, 0.12))
		var between := Vector3(sin(turn + PI / 8.0), 0.0, -cos(turn + PI / 8.0)) * 1.34
		b.glow.box(_at(between.x, 0.158, between.z, Basis(Vector3.UP, PI / 8.0 - turn)), Vector3(0.09, 0.016, 0.09), MOON)
	# The stem and the fire's bowl.
	b.stone.lathe(_at(0.0, 0.15, 0.0, turned), [Vector2(0.58, 0.0), Vector2(0.58, 0.14), Vector2(0.4, 0.22), Vector2(0.3, 0.5),
		Vector2(0.46, 0.7), Vector2(0.52, 0.74), Vector2(0.0, 0.74)], 8)
	b.gold.hoop(_at(0.0, 0.89, 0.0, turned), 0.5, 0.03, 8)
	b.glow.lathe(_at(0.0, 0.9, 0.0), [Vector2(0.4, 0.0), Vector2(0.0, 0.12)], 8, EMBER)
	b.glow.lathe(_at(0.0, 0.98, 0.0), [Vector2(0.0, 0.0), Vector2(0.24, 0.28), Vector2(0.16, 0.66), Vector2(0.0, 1.02)], 8, HONEY)
	# Four posts and a pointed roof about the flame.
	for k in 4:
		var turn := PI / 4.0 + TAU * k / 4.0
		var out := Vector3(cos(turn), 0.0, sin(turn))
		b.wood.bar(out * 0.48 + Vector3.UP * 0.86, out * 0.42 + Vector3.UP * 2.1, 0.07)
		b.gold.ball(out * 0.56 + Vector3.UP * 2.1, 0.05, Color.WHITE, 6)
	b.gold.hoop(_at(0.0, 2.08, 0.0, turned), 0.5, 0.035, 8)
	b.wood.lathe(_at(0.0, 2.08, 0.0, turned), [Vector2(0.0, 0.0), Vector2(0.56, 0.0), Vector2(0.34, 0.2), Vector2(0.1, 0.46), Vector2(0.0, 0.5)], 8)
	b.gold.lathe(_at(0.0, 2.52, 0.0), [Vector2(0.0, 0.0), Vector2(0.07, 0.08), Vector2(0.0, 0.26)], 6)
	_commit(b, parent)


func _build_stall(parent: Node3D) -> void:
	var b := _new_batches()
	# Counter, back wall and posts.
	b.plank.block(-1.2, 0.06, 0.2, 1.2, 0.86, 0.72)
	b.wood.block(-1.24, 0.0, 0.16, 1.24, 0.1, 0.76)
	b.wood.block(-1.3, 0.86, 0.12, 1.3, 0.94, 0.82)
	b.plank.block(-1.2, 0.0, -0.72, 1.2, 1.95, -0.64)
	for x: float in [-1.18, 1.18]:
		b.wood.block(x - 0.06, 0.0, -0.78, x + 0.06, 2.5, -0.66)
		b.wood.block(x - 0.06, 0.0, 0.62, x + 0.06, 2.12, 0.74)
	b.wood.block(-1.2, 1.78, -0.66, 1.2, 1.86, -0.58)
	# A striped awning, each stripe ending in a pointed flap with a gold bead.
	var slope := Basis(Vector3.RIGHT, atan2(0.5, 1.66))
	for k in 8:
		var x := -1.225 + 0.35 * k
		var color := ROSE if k % 2 == 0 else LILAC
		b.cloth.box(_at(x, 2.36, 0.02, slope), Vector3(0.35, 0.05, 1.74), color)
		b.cloth.box(_at(x, 2.05, 0.86), Vector3(0.35, 0.16, 0.04), color.darkened(0.25))
		b.cloth.box(_at(x, 1.97, 0.86, Basis(Vector3.BACK, PI / 4.0)), Vector3(0.247, 0.247, 0.035), color.darkened(0.25))
		b.gold.ball(Vector3(x, 1.88, 0.89), 0.025, Color.WHITE, 6)
	# A plum banner with crossed needles.
	b.cloth.block(-0.26, 0.12, 0.72, 0.26, 0.9, 0.745, PLUM)
	b.gold.hoop(_at(0.0, 0.5, 0.76, Basis(Vector3.RIGHT, PI / 2.0)), 0.16, 0.014, 14)
	b.gold.bar(Vector3(-0.1, 0.4, 0.765), Vector3(0.1, 0.6, 0.765), 0.022)
	b.gold.bar(Vector3(0.1, 0.4, 0.765), Vector3(-0.1, 0.6, 0.765), 0.022)
	# Three satchels on the rail.
	for k in 3:
		var x := -0.72 + 0.62 * k
		var hide := LEATHER if k != 1 else LEATHER.lightened(0.15)
		b.cloth.block(x - 0.22, 1.22, -0.6, x + 0.22, 1.62, -0.36, hide)
		b.cloth.block(x - 0.235, 1.44, -0.61, x + 0.235, 1.66, -0.33, hide.lightened(0.12))
		for side: float in [-0.13, 0.13]:
			b.cloth.block(x + side - 0.025, 1.24, -0.355, x + side + 0.025, 1.46, -0.325, LEATHER_DARK)
			b.gold.block(x + side - 0.035, 1.36, -0.33, x + side + 0.035, 1.42, -0.315)
		b.cloth.bar(Vector3(x - 0.12, 1.64, -0.5), Vector3(x, 1.84, -0.58), 0.03, LEATHER_DARK)
		b.cloth.bar(Vector3(x + 0.12, 1.64, -0.5), Vector3(x, 1.84, -0.58), 0.03, LEATHER_DARK)
	# Rolls of cloth, a pair of scales and a lantern.
	var lying := Basis(Vector3.RIGHT, PI / 2.0)
	for roll: Array in [[-0.95, 1.03, PLUM], [-0.76, 1.03, ROSE], [-0.855, 1.19, CREAM], [-0.52, 1.03, Color("2f7f86")]]:
		b.cloth.lathe(_at(roll[0], roll[1], 0.24, lying), [Vector2(0.0, 0.0), Vector2(0.09, 0.0), Vector2(0.09, 0.44), Vector2(0.0, 0.44)], 8, roll[2])
	b.gold.lathe(_at(0.42, 0.94, 0.45), [Vector2(0.0, 0.0), Vector2(0.13, 0.0), Vector2(0.03, 0.06), Vector2(0.018, 0.5), Vector2(0.0, 0.54)], 8)
	b.gold.bar(Vector3(0.16, 1.4, 0.45), Vector3(0.68, 1.44, 0.45), 0.022)
	for pan: Array in [[0.16, 1.4], [0.68, 1.44]]:
		b.gold.bar(Vector3(pan[0], pan[1], 0.45), Vector3(pan[0], pan[1] - 0.2, 0.45), 0.01)
		b.gold.lathe(_at(pan[0], pan[1] - 0.24, 0.45), [Vector2(0.0, 0.0), Vector2(0.11, 0.05), Vector2(0.0, 0.03)], 10)
	b.wood.bar(Vector3(0.98, 1.9, 0.68), Vector3(0.98, 1.72, 0.68), 0.02)
	b.glow.block(0.91, 1.44, 0.61, 1.05, 1.64, 0.75, HONEY)
	b.gold.block(0.88, 1.4, 0.58, 1.08, 1.44, 0.78)
	b.gold.lathe(_at(0.98, 1.64, 0.68), [Vector2(0.14, 0.0), Vector2(0.0, 0.12)], 6)
	_commit(b, parent)


func _build_cauldron(parent: Node3D) -> void:
	var b := _new_batches()
	var mid := Vector3(-0.17, 0.0, 0.22)
	# A ring of stones around the coals.
	for k in 11:
		var turn := TAU * k / 11.0
		var spot := mid + Vector3(cos(turn), 0.0, sin(turn)) * 0.6
		b.stone.box(Transform3D(Basis(Vector3.UP, -turn), spot + Vector3.UP * (0.12 + 0.02 * (k % 3))), Vector3(0.24, 0.26 + 0.04 * (k % 3), 0.29))
	b.glow.lathe(Transform3D(Basis.IDENTITY, mid), [Vector2(0.5, 0.03), Vector2(0.0, 0.12)], 9, EMBER)
	for k in 5:
		var turn := TAU * k / 5.0 + 0.3
		b.wood.bar(mid + Vector3(cos(turn) * 0.44, 0.08, sin(turn) * 0.44), mid + Vector3(0.0, 0.2, 0.0), 0.08)
	# The kettle, its brew and its handles.
	b.cloth.lathe(Transform3D(Basis.IDENTITY, mid), [Vector2(0.0, 0.2), Vector2(0.26, 0.23), Vector2(0.47, 0.42), Vector2(0.52, 0.6),
		Vector2(0.44, 0.82), Vector2(0.5, 0.92), Vector2(0.42, 0.92), Vector2(0.4, 0.8)], 14, KETTLE)
	b.gold.hoop(Transform3D(Basis.IDENTITY, mid + Vector3.UP * 0.92), 0.46, 0.03, 14)
	b.gold.hoop(Transform3D(Basis.IDENTITY, mid + Vector3.UP * 0.6), 0.515, 0.015, 14)
	for side: float in [-1.0, 1.0]:
		b.gold.hoop(Transform3D(Basis(Vector3.RIGHT, PI / 2.0), mid + Vector3(side * 0.56, 0.7, 0.0)), 0.09, 0.02, 10)
	b.glow.lathe(Transform3D(Basis.IDENTITY, mid), [Vector2(0.43, 0.85), Vector2(0.0, 0.87)], 14, MINT)
	# The drying rack.
	for x: float in [-0.85, 0.85]:
		b.wood.bar(Vector3(x, 0.0, -0.78), Vector3(x * 0.94, 2.0, -0.55), 0.1)
		b.wood.bar(Vector3(x, 0.0, -0.3), Vector3(x * 0.94, 2.0, -0.55), 0.09)
		b.gold.block(x * 0.94 - 0.08, 1.82, -0.64, x * 0.94 + 0.08, 1.9, -0.46)
	b.wood.bar(Vector3(-0.98, 2.0, -0.55), Vector3(0.98, 2.0, -0.55), 0.11)
	for k in 5:
		var x := -0.6 + 0.3 * k
		var drop := 1.7 - 0.08 * (k % 2)
		b.cloth.bar(Vector3(x, 1.96, -0.55), Vector3(x, drop, -0.55), 0.015, CREAM)
		if k % 2 == 0:
			b.cloth.lathe(_at(x, drop - 0.36, -0.55), [Vector2(0.0, 0.0), Vector2(0.11, 0.14), Vector2(0.03, 0.36), Vector2(0.0, 0.37)], 5, LEAF)
		else:
			b.cloth.lathe(_at(x, drop - 0.16, -0.55), [Vector2(0.0, 0.02), Vector2(0.13, 0.0), Vector2(0.1, 0.07), Vector2(0.0, 0.12)], 8, CORAL)
			b.cloth.lathe(_at(x, drop - 0.06, -0.55), [Vector2(0.03, 0.0), Vector2(0.02, 0.07)], 5, CREAM)
	# A stool with three vials.
	b.plank.lathe(_at(0.71, 0.42, 0.4), [Vector2(0.0, 0.0), Vector2(0.27, 0.0), Vector2(0.27, 0.06), Vector2(0.0, 0.06)], 10)
	for k in 3:
		var turn := TAU * k / 3.0 + 0.5
		b.wood.bar(Vector3(0.71 + cos(turn) * 0.24, 0.0, 0.4 + sin(turn) * 0.24), Vector3(0.71 + cos(turn) * 0.14, 0.43, 0.4 + sin(turn) * 0.14), 0.05)
		var vial := _at(0.71 + cos(turn) * 0.12, 0.48, 0.4 + sin(turn) * 0.12)
		b.glow.lathe(vial, [Vector2(0.0, 0.0), Vector2(0.065, 0.0), Vector2(0.065, 0.13), Vector2(0.025, 0.18), Vector2(0.025, 0.23)], 7, [MINT, MOON, CORAL][k].darkened(0.2))
		b.wood.lathe(vial, [Vector2(0.03, 0.22), Vector2(0.03, 0.27), Vector2(0.0, 0.27)], 6)
	_commit(b, parent)

	var bubbles := Node3D.new()
	bubbles.name = "Bubbles"
	parent.add_child(bubbles)
	_bubbles[bubbles] = bubbles.transform
	var foam := _new_batches()
	for spot: Array in [[-0.2, 0.0, 0.05], [0.12, 0.14, 0.04], [0.02, -0.16, 0.06], [0.2, -0.08, 0.035], [-0.05, 0.2, 0.045]]:
		foam.glow.ball(mid + Vector3(spot[0], 0.9, spot[1]), spot[2], MINT.lightened(0.35), 7)
	foam.glow.ball(mid + Vector3(-0.1, 1.12, 0.02), 0.035, MOON, 6)
	foam.glow.ball(mid + Vector3(0.1, 1.28, -0.04), 0.025, MOON, 6)
	_commit(foam, bubbles)


func _build_lectern(parent: Node3D) -> void:
	var b := _new_batches()
	# A round dais of two steps, ringed in gold and set with runes.
	b.stone.lathe(Transform3D.IDENTITY, [Vector2(0.78, 0.0), Vector2(0.78, 0.12), Vector2(0.7, 0.12), Vector2(0.7, 0.2), Vector2(0.0, 0.2)], 18)
	b.gold.hoop(_at(0.0, 0.2, 0.0), 0.68, 0.014, 18)
	b.gold.hoop(_at(0.0, 0.2, 0.0), 0.44, 0.01, 18)
	for k in 10:
		var turn := TAU * k / 10.0
		b.glow.box(_at(cos(turn) * 0.56, 0.205, sin(turn) * 0.56, Basis(Vector3.UP, PI / 4.0 - turn)), Vector3(0.05, 0.012, 0.05), MOON)
	b.stone.lathe(_at(0.0, 0.2, 0.0), [Vector2(0.36, 0.0), Vector2(0.3, 0.1), Vector2(0.15, 0.16), Vector2(0.13, 0.56), Vector2(0.22, 0.66), Vector2(0.0, 0.66)], 8)
	b.gold.hoop(_at(0.0, 0.84, 0.0), 0.2, 0.022, 10)
	# The desk leans towards the reader, with the star atlas open on it.
	var lean := Basis(Vector3.RIGHT, 0.42)
	var desk := _at(0.0, 1.04, 0.03, lean)
	b.plank.box(desk, Vector3(1.02, 0.06, 0.72))
	b.gold.box(desk * _at(0.0, 0.05, 0.35), Vector3(1.04, 0.07, 0.03))
	b.cloth.box(desk * _at(0.0, 0.045, 0.0), Vector3(0.9, 0.03, 0.6), PLUM)
	for side: float in [-1.0, 1.0]:
		var page := desk * _at(side * 0.215, 0.085, 0.0, Basis(Vector3.BACK, side * 0.08))
		b.cloth.box(page, Vector3(0.42, 0.05, 0.55), CREAM)
		for line in 4:
			b.cloth.box(page * _at(0.0, 0.026, 0.08 + 0.045 * line), Vector3(0.3 - 0.05 * (line % 2), 0.004, 0.012), LEATHER_DARK)
		b.cloth.hoop(page * _at(0.0, 0.027, -0.12), 0.09, 0.006, 12, PLUM)
		b.cloth.box(page * _at(0.0, 0.028, -0.12, Basis(Vector3.UP, PI / 4.0)), Vector3(0.06, 0.004, 0.06), Color("3f58b8"))
	b.cloth.box(desk * _at(0.06, 0.09, 0.34), Vector3(0.05, 0.012, 0.2), Color("b8364e"))
	for stand: Array in [[-0.62, -0.26, 1.0], [0.62, -0.26, 0.86], [-0.64, 0.12, 0.62], [0.64, 0.12, 0.5]]:
		var high: float = stand[2]
		b.gold.lathe(_at(stand[0], 0.12, stand[1]), [Vector2(0.09, 0.0), Vector2(0.09, 0.05), Vector2(0.0, 0.05)], 8)
		b.cloth.lathe(_at(stand[0], 0.16, stand[1]), [Vector2(0.05, 0.0), Vector2(0.045, high), Vector2(0.0, high + 0.01)], 8, WAX)
		b.glow.lathe(_at(stand[0], 0.18 + high, stand[1]), [Vector2(0.0, 0.0), Vector2(0.035, 0.05), Vector2(0.0, 0.15)], 6, HONEY)
	_commit(b, parent)

	var ring := Node3D.new()
	ring.name = "FocusRing"
	ring.position = Vector3(0.0, 1.88, -0.24)
	parent.add_child(ring)
	_rings[ring] = ring.transform
	var focus := _new_batches()
	var upright := Basis(Vector3.RIGHT, PI / 2.0)
	focus.gold.hoop(_at(0.0, 0.0, 0.0, upright), 0.35, 0.025, 20)
	focus.glow.hoop(_at(0.0, 0.0, 0.0, upright), 0.3, 0.008, 20, MOON)
	for k in 8:
		var out := Vector3.UP.rotated(Vector3.BACK, TAU * k / 8.0)
		focus.gold.bar(out * 0.36, out * 0.42, 0.03)
	focus.glow.lathe(Transform3D.IDENTITY, [Vector2(0.0, -0.21), Vector2(0.095, 0.0), Vector2(0.0, 0.21)], 6, MOON)
	_commit(focus, ring)
