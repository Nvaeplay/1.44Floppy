extends SceneTree
## Checks what grows wild, the pack on the wizard's back and the wizard's sense for floors
## above one another, on a small made-up world, without a window:
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_foraging.gd

const Forage := preload("res://cozy_lab/scripts/cozy_foraging.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Rig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")

const DT := 1.0 / 60.0
const FAR := Vector3(0.0, 0.0, 60.0)
const DIORAMA := Rig.Mode.DIORAMA_25D

## Which regions each species must grow in, and may.
const HOMES := {
	"twilight_cap": ["sanctuary", "root_hollow", "emerald_fen", "briar_deep"],
	"moonveil_shroom": ["root_hollow", "emerald_fen", "briar_deep"],
	"silverleaf_herb": ["emerald_fen", "sanctuary", "citadel"],
	"duskberry_cluster": ["emerald_fen", "sanctuary", "root_hollow"],
	"starbloom_lily": ["oracle_highlands", "sunken_ruins"],
	"aether_fern": ["oracle_highlands", "waystone_cove", "sunken_ruins"],
	"gloomroot_tuber": ["briar_deep", "root_hollow"],
}
const DETAILS := {
	"twilight_cap": "+20 HP", "moonveil_shroom": "+38 HP", "silverleaf_herb": "+24 HP", "duskberry_cluster": "+10 HP, +35 Stamina",
	"starbloom_lily": "Potion Reagent", "aether_fern": "+35 Mana", "gloomroot_tuber": "+25 HP, +20 Mana",
}


## Counts everything the engine complains about.
class Watch extends Logger:
	var lines: Array[String] = []

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String, _editor_notify: bool,
			_error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		lines.append("%s:%d %s %s" % [file, line, code, rationale])


var watch := Watch.new()
var checks := 0
var failures := 0
var view: SubViewport
var forage: Forage
var player: Player
var heard: Array[float] = []            ## the heights the floor functions were asked about


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(120.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	checks += 1
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failures += 1


func title(what: String) -> void:
	print("\n" + what)


func _run() -> void:
	view = SubViewport.new()
	view.name = "WorldViewport"
	root.add_child(view)
	forage = Forage.new()
	view.add_child(forage)
	forage.setup(_height, _walkable, _blocked, 7)

	_check_growth()
	_check_ground()
	_check_prompt()
	_check_picking()
	_check_letting_go()
	_check_every_plant()
	_check_streaming()
	_check_reveal()
	_check_reset()
	_check_real_land()

	player = Player.new()
	view.add_child(player)
	player.setup(Vector3.ZERO, 0.0, _flat, _anywhere, _nothing)
	_check_pack()
	_check_tiers()
	_check_pack_follows()
	_check_rustle()
	_check_plain_ground()
	_check_floors()
	await process_frame

	title("Engine")
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 10):
		print("      ", line)
	print("\n%d checks" % checks)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	view.free()
	quit(0 if failures == 0 else 1)


# The made-up world

func _height(x: float, z: float) -> float:
	return 1.0 + 0.4 * sin(x * 0.21) * cos(z * 0.17)


## A brook crosses the whole land where the south river would be.
func _walkable(x: float, z: float) -> bool:
	return absf(x) < 44.0 and absf(z) < 72.0 and absf(x + 1.0) > 2.0


## Boulders on top of every fifth anchor.
func _blocked(x: float, z: float, r: float) -> bool:
	for i in range(0, Forage.SPOTS.size(), 5):
		if Vector2(x, z).distance_to(Forage.SPOTS[i].at) < 0.9 + r:
			return true
	return false


func _flat(_x: float, _z: float) -> float:
	return 0.0


func _anywhere(_x: float, _z: float) -> bool:
	return true


func _nothing(_x: float, _z: float, _r: float) -> bool:
	return false


# Foraging

func first(item_id: String) -> Forage.Plant:
	for plant in forage.plants:
		if plant.item_id == item_id and not plant.picked:
			return plant
	return null


## Holds F at a plant until it gives way. Returns the seconds it took and the last answer.
func pick(plant: Forage.Plant) -> Dictionary:
	forage.step(DT, plant.position, false)
	for i in 120:
		var got := forage.step(DT, plant.position, true)
		if not got.picked.is_empty():
			return {"time": (i + 1) * DT, "picked": got.picked, "prompt": got.prompt}
	return {"time": INF, "picked": {}, "prompt": {}}


func _check_growth() -> void:
	title("What grows")
	var stats := forage.get_stats()
	check(forage.name == "CozyForaging", "the node carries its name")
	check(stats.total >= 38 and stats.total <= 48 and stats.total == forage.plants.size(), "%d plants stand" % stats.total)
	check(stats.remaining == stats.total and stats.picked == 0, "none is picked yet")
	check(stats.by_species.size() == 7 and stats.by_species.has_all(Economy.get_forage_items()), "all seven species grow")
	check(stats.by_region.size() == 8, "in all eight regions")
	for item_id: String in HOMES:
		var homes := {}
		for plant in forage.plants:
			if plant.item_id == item_id:
				homes[plant.region] = true
		check(homes.size() == HOMES[item_id].size() and homes.has_all(HOMES[item_id]), "%s: %d in %s" % [item_id, stats.by_species[item_id], ", ".join(homes.keys())])
	var herbs := forage.plants.filter(func(p: Forage.Plant) -> bool: return p.item_id == "silverleaf_herb" and p.region == "emerald_fen").size()
	check(herbs >= 4, "silverleaf is plentiful in the fen (%d)" % herbs)
	check(forage.plants.any(func(p: Forage.Plant) -> bool:
		return p.item_id == "gloomroot_tuber" and Vector2(p.position.x, p.position.z).distance_to(Vector2(-35, -24)) < 3.0), "gloomroot grows in the root grotto")
	var ids := {}
	for plant in forage.plants:
		ids[plant.node_id] = true
	check(ids.size() == stats.total, "every plant has an id of its own")
	check(stats.lights == 0 and forage.find_children("*", "Light3D", true, false).is_empty(), "no lights at all")
	var glowing := 0
	for item_id: String in HOMES:
		var plant := first(item_id)
		glowing += int(plant.bloom.mesh.get_surface_count() > 0 and plant.motes.mesh.get_surface_count() > 0 and plant.crop.mesh.get_surface_count() > 0)
	check(glowing == 7, "each has a crop, a glow and motes")
	var tris := 0
	for item_id: String in HOMES:
		for mesh: ArrayMesh in Forage._shapes(item_id):
			tris = maxi(tris, mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX].size() / 3)
	check(tris < 1500, "low-poly (largest mesh %d triangles)" % tris)


func _check_ground() -> void:
	title("Where it grows")
	var good := {"feet": true, "open": true, "near": true, "apart": true}
	for i in forage.plants.size():
		var at := forage.plants[i].position
		good.feet = good.feet and at.y <= _height(at.x, at.z) + 0.001 and at.y > _height(at.x, at.z) - 0.2
		good.open = good.open and _walkable(at.x, at.z) and not _blocked(at.x, at.z, Forage.CLEARANCE)
		good.near = good.near and Vector2(at.x, at.z).distance_to(Forage.SPOTS[i].at) <= Forage.SEARCH + Forage.JITTER
		for k in i:
			good.apart = good.apart and at.distance_to(forage.plants[k].position) > Forage.APART - 0.01
	check(good.feet, "every plant sits on the ground")
	check(good.open, "on open ground, out of the brook and off the boulders")
	check(good.near, "close to its anchor")
	check(good.apart, "with room between any two")


func _check_prompt() -> void:
	title("The prompt")
	var cap := first("twilight_cap")
	var got := forage.step(DT, cap.position, false)
	check(got.has_all(["prompt", "picked", "started"]), "step answers with prompt, picked and started")
	check(got.prompt.action == "forage" and got.prompt.label == "[Hold F] Pick Twilight Cap Mushroom (Common)", got.prompt.label)
	check(got.prompt.progress == 0.0 and got.prompt.rarity == "common" and got.picked.is_empty() and not got.started, "nothing happens without F")
	for item_id: String in DETAILS:
		var prompt := forage.get_nearest_prompt(first(item_id).position)
		check(prompt.detail == DETAILS[item_id], "%s promises %s" % [prompt.label, prompt.detail])
	check(forage.step(DT, FAR, true).prompt.is_empty(), "no prompt with nothing near")
	var alone := first("aether_fern")
	var edge := func(gap: float) -> bool: return forage.get_nearest_prompt(alone.position + Vector3(gap, 0, 0)).get("node_id", "") == alone.node_id
	check(edge.call(2.05) and not edge.call(2.15), "reach is 2.1 m")
	check(forage.get_nearest_prompt(alone.position + Vector3.UP * 4.0).is_empty(), "not from the floor above")
	check(forage.step(DT, cap.position, true, false).prompt.is_empty() and cap.hold == 0.0, "nothing while F means something else")


func _check_picking() -> void:
	title("Picking")
	for want: Array in [["twilight_cap", 0.55], ["moonveil_shroom", 0.55], ["starbloom_lily", 0.85], ["aether_fern", 0.85]]:
		var plant := first(want[0])
		var before: int = forage.get_stats().remaining
		var got := pick(plant)
		check(absf(got.time - want[1]) < DT * 1.5, "%s takes %.2f s" % [plant.title, got.time])
		check(got.picked == {"node_id": plant.node_id, "item_id": want[0], "name": plant.title, "rarity": plant.rarity, "qty": 1, "pos": plant.position},
				"and hands over one %s" % want[0])
		check(plant.picked and not plant.crop.visible and not plant.bloom.visible and not plant.motes.visible and plant.get_node("Body").visible, "a stub stays")
		check(forage.get_stats().remaining == before - 1, "one fewer remains")
		check(forage.get_nearest_prompt(plant.position).get("node_id", "") != plant.node_id, "the stub offers nothing")
	var plant := first("duskberry_cluster")
	pick(plant)
	check(forage.bursts.size() > 0 and forage.bursts[-1].position.distance_to(plant.position) < 0.5, "a puff rises")
	check(forage.find_children("*", "Light3D", true, false).is_empty(), "without a light")
	for i in 240:
		forage.step(DT, FAR, false)
	check(forage.bursts.is_empty() and forage.get_stats().bursts == 0, "and is gone soon after")


func _check_letting_go() -> void:
	title("Holding F")
	var plant := first("silverleaf_herb")
	forage.step(DT, plant.position, false)
	var got := forage.step(DT, plant.position, true)
	check(got.started and got.prompt.progress > 0.0, "the first tick of a hold says so")
	got = forage.step(DT, plant.position, true)
	check(not got.started, "the next ones do not")
	for i in 14:
		got = forage.step(DT, plant.position, true)
	check(absf(got.prompt.progress - 16 * DT / 0.55) < 0.01, "progress runs with time (%.2f)" % got.prompt.progress)
	got = forage.step(DT, plant.position, false)
	check(got.prompt.progress == 0.0 and not plant.picked, "letting go starts over")
	for i in 16:
		forage.step(DT, plant.position, true)
	forage.step(DT, FAR, true)
	check(plant.hold == 0.0, "so does walking off")
	# Two side by side: F held on after the first does not take the second.
	var other := first("duskberry_cluster")
	var home := other.position
	other.position = plant.position + Vector3(1.3, 0, 0)
	pick(plant)
	for i in 60:
		got = forage.step(DT, plant.position, true)
	check(got.prompt.get("node_id", "") == other.node_id and got.prompt.progress == 0.0 and not other.picked, "F must be pressed anew for the next plant")
	check(pick(other).picked.get("node_id", "") == other.node_id, "then it comes too")
	other.position = home


func _check_every_plant() -> void:
	title("The whole harvest")
	forage.reset(7)
	var bag := {}
	for plant in forage.plants.duplicate():
		var got: Dictionary = pick(plant).picked
		if got.get("node_id", "") == plant.node_id:
			bag[got.item_id] = bag.get(got.item_id, 0) + 1
	var stats := forage.get_stats()
	check(stats.remaining == 0 and stats.picked == stats.total, "every plant can be picked")
	check(bag == stats.by_species, "and gives what it is")
	check(bag.keys().all(func(id: String) -> bool: return Economy.get_item(id).category == "forage"), "the economy knows every one as forage")


func _check_streaming() -> void:
	title("Regions asleep")
	forage.reset(7)
	check(forage.plants.all(func(p: Forage.Plant) -> bool: return p.visible), "all regions are awake until told otherwise")
	forage.update_streaming(["sanctuary", "emerald_fen"])
	check(forage.plants.all(func(p: Forage.Plant) -> bool: return p.visible == (p.region in ["sanctuary", "emerald_fen"])), "only plants of awake regions show")
	var lily := first("starbloom_lily")
	check(forage.step(DT, lily.position, true).prompt.is_empty() and lily.hold == 0.0, "a sleeping plant offers nothing")
	forage.update_streaming([&"oracle_highlands"])
	check(lily.visible and not forage.get_nearest_prompt(lily.position).is_empty(), "waking brings it back")
	pick(lily)
	forage.update_streaming([])
	forage.update_streaming(["oracle_highlands"])
	check(lily.picked and lily.visible and not lily.crop.visible, "a picked one stays picked")
	forage.reset(7)
	check(forage.plants.all(func(p: Forage.Plant) -> bool: return p.visible == (p.region == "oracle_highlands")), "a new run keeps the same regions awake")
	forage.update_streaming(Layout.REGIONS.map(func(r: Dictionary) -> String: return r.id))
	check(forage.plants.all(func(p: Forage.Plant) -> bool: return p.visible), "the layout's region ids match")


func _check_reveal() -> void:
	title("The reveal")
	var cap := first("twilight_cap")
	var ink: ShaderMaterial = cap.bloom.material_override
	var mote: StandardMaterial3D = cap.motes.material_override
	var plain := mote.albedo_color
	forage.set_reveal(1.0)
	check(forage.reveal == 1.0 and ink.get_shader_parameter("reveal") == 1.0, "reaches the plants")
	check(mote.albedo_color != plain, "and their motes")
	forage.set_reveal(-3.0)
	check(forage.reveal == 0.0 and mote.albedo_color.is_equal_approx(plain), "and goes back")


func _check_reset() -> void:
	title("A new run")
	var places := func() -> Array: return forage.plants.map(func(p: Forage.Plant) -> Vector3: return p.position)
	forage.reset(7)
	var seven: Array = places.call()
	pick(first("twilight_cap"))
	pick(first("aether_fern"))
	forage.reset(7)
	var stats := forage.get_stats()
	check(stats.remaining == stats.total and stats.bursts == 0 and forage.plants.all(func(p: Forage.Plant) -> bool: return p.crop.visible), "everything stands again")
	check(places.call() == seven, "the same seed grows it alike")
	forage.reset(8)
	check(places.call() != seven and forage.get_stats().seed == 8, "another seed a little differently")
	check(forage.get_stats().by_species == stats.by_species, "with as many of each")
	check(forage.get_child_count() == forage.plants.size(), "nothing is left over")


## The anchors against the land they were chosen for.
func _check_real_land() -> void:
	title("On the real land")
	forage.setup(Layout.get_ground_height, Layout.is_walkable, Callable(), 0)
	var bad := {"walk": [], "water": [], "road": [], "region": [], "rock": [], "plaza": []}
	for plant in forage.plants:
		var at := plant.position
		if not Layout.is_walkable(at.x, at.z):
			bad.walk.append(plant.node_id)
		if Layout.is_in_water(at.x, at.z):
			bad.water.append(plant.node_id)
		if Layout.road_weight(at.x, at.z) > 0.2:
			bad.road.append(plant.node_id)
		if Layout.get_region_at(at.x, at.z).id != plant.region:
			bad.region.append(plant.node_id)
		if Layout.citadel_distance(at.x, at.z) < 1.5:
			bad.rock.append(plant.node_id)
		if Vector2(at.x, at.z).distance_to(Vector2(12.2, 16.2)) < 10.8:
			bad.plaza.append(plant.node_id)
	check(bad.walk.is_empty(), "every plant can be walked to %s" % [bad.walk])
	check(bad.water.is_empty(), "none stands in water %s" % [bad.water])
	check(bad.road.is_empty(), "none on a road %s" % [bad.road])
	check(bad.region.is_empty(), "each in its own region %s" % [bad.region])
	check(bad.rock.is_empty(), "none in the shadow of the citadel %s" % [bad.rock])
	check(bad.plaza.is_empty(), "and the plaza of the Sanctuary stays clear %s" % [bad.plaza])


# The pack

func walk(way: Vector2, count: int, cast := false, mode: int = DIORAMA) -> void:
	for i in count:
		player.step_player(DT, way, false, player.ground_pos + player.facing * 4.0, cast and i == 0, mode, false)


## Where the pack lies as the wizard sees it: +Z is ahead.
func in_wizard(at: Vector3) -> Vector3:
	return player.wizard.global_transform.affine_inverse() * at


func _check_pack() -> void:
	title("The pack")
	var mount := player.wizard.find_child("BackpackMount", true, false)
	check(mount is BoneAttachment3D and mount.get_parent() == player.wizard.skeleton, "BackpackMount hangs on the skeleton")
	check(mount.bone_name in Player.BACK_BONES, "from a bone of the back (%s)" % mount.bone_name)
	check(mount.get_node_or_null("WizardBackpack") == player.backpack, "and holds WizardBackpack")
	check(player.backpack.tier == 1, "a leather satchel to begin with")
	check(mount.find_children("*", "Light3D", true, false).is_empty(), "no lights on it")
	walk(Vector2.ZERO, 30)
	var at := in_wizard(player.backpack_world_position())
	check(at.z < -0.15 and at.z > -0.4 and absf(at.x) < 0.06 and at.y > 0.4 and at.y < 0.7, "it sits on the upper back (%.2f up, %.2f behind)" % [at.y, -at.z])
	walk(Vector2.ZERO, 2, false, Rig.Mode.FIRST_PERSON)
	check(not player.backpack.is_visible_in_tree(), "unseen in first person")
	walk(Vector2.ZERO, 2)
	check(player.backpack.is_visible_in_tree(), "and back with the wizard")
	player.set_reveal(1.0)
	check(player.backpack.cloth.get_shader_parameter("reveal") == 1.0, "the reveal reaches it")
	player.set_reveal(0.0)


func _check_tiers() -> void:
	title("Its four looks")
	var pack := player.backpack
	var meshes := {}
	for tier in 4:
		player.set_satchel_visual(tier, 1.0)
		meshes[pack.bag.mesh] = true
		var box := AABB()
		for part: MeshInstance3D in [pack.bag, pack.vials]:
			if part.mesh != null:
				var there := Player.PACK_SEAT * (part.transform * part.mesh.get_aabb())
				box = box.merge(there) if box.has_volume() else there
		check(pack.tier == tier and pack.vials.visible == (tier >= 2), "tier %d %s" % [tier, "has vials" if tier >= 2 else "has none"])
		check(box.end.z < -0.1 and box.end.y < 0.76 and box.size.x < 0.5, "full, it stays behind the chest (%.2f) and under the hat (%.2f)" % [box.end.z, box.end.y])
	check(meshes.size() == 4, "no two alike")
	player.set_satchel_visual(3, 0.0)
	var dim: float = pack.glow.get_shader_parameter("emission_boost")
	var slim := pack.bag.scale.z
	player.set_satchel_visual(3, 0.5)
	var half: float = pack.glow.get_shader_parameter("emission_boost")
	player.set_satchel_visual(3, 1.0)
	check(dim < half and half < pack.glow.get_shader_parameter("emission_boost"), "the vials brighten as it fills")
	check(pack.bag.scale.z > slim, "and the bag bulges")
	player.set_satchel_visual(9, 4.0)
	check(pack.tier == 3 and pack.fill == 1.0, "too much is taken as the most")
	player.set_satchel_visual(-2, -1.0)
	check(pack.tier == 0 and pack.fill == 0.0, "too little as the least")
	player.set_satchel_visual(1, 0.0)


func _check_pack_follows() -> void:
	title("Carried along")
	player.teleport_to(Vector3.ZERO, 0.0)
	var start := player.backpack_world_position()
	var from := player.ground_pos
	var span := {}
	for clip: Array in [["Idle", Vector2.ZERO], ["Walk", Vector2(1, 0)]]:
		var low := Vector3.INF
		var high := -Vector3.INF
		walk(clip[1], 60)
		for i in 120:
			walk(clip[1], 1)
			var at := in_wizard(player.backpack_world_position())
			low = low.min(at)
			high = high.max(at)
		span[clip[0]] = high - low
		check(high.z < -0.1 and (high - low).length() < 0.25, "%s keeps it on the back" % clip[0])
	check(span.Idle.length() > 0.0005 and span.Walk.length() > 0.005, "it moves with the pose (Idle %.1f mm, Walk %.1f mm)" % [span.Idle.length() * 1000, span.Walk.length() * 1000])
	var moved := player.ground_pos - from
	check(moved.x > 5.0 and (player.backpack_world_position() - start - moved).length() < 0.8, "backpack_world_position() goes where the wizard goes")
	player.teleport_to(Vector3(-7, 0, 3), PI * 0.5)
	check(player.backpack_world_position().distance_to(player.ground_pos + Vector3.UP * 0.55) < 0.45, "also across a warp")
	var behind := player.backpack_world_position() - player.ground_pos
	check(Vector2(behind.x, behind.z).dot(Vector2(player.facing.x, player.facing.z)) < -0.1, "and behind when turned")
	walk(Vector2.ZERO, 6, true)
	check(in_wizard(player.backpack_world_position()).z < -0.1, "a cast does not throw it off")


func _check_rustle() -> void:
	title("Rummaging")
	var pack := player.backpack
	walk(Vector2.ZERO, 60)
	var rest := pack.transform
	player.trigger_backpack_rustle()
	walk(Vector2.ZERO, 6)
	check(pack.is_rustling() and not pack.transform.is_equal_approx(rest), "a rustle shakes it")
	walk(Vector2.ZERO, 33)
	check(pack.is_rustling(), "for 0.7 s")
	walk(Vector2.ZERO, 6)
	check(not pack.is_rustling() and pack.transform.is_equal_approx(rest), "and leaves it as it was")


# Floors above one another

const HOUSE := Rect2(-10, -10, 30, 20)


## A ground floor, one 4 m above it from x = 5 on, and a ramp between them. NAN outside.
func _house_height(x: float, z: float, ref_y: float) -> float:
	heard.append(ref_y)
	if not HOUSE.has_point(Vector2(x, z)):
		return NAN
	var best := 0.0
	if x >= 5.0:
		best = 4.0 if absf(4.0 - ref_y) < absf(ref_y) else 0.0
	elif x > -3.0 and absf(z) < 1.2:
		var ramp := (x + 3.0) * 0.5
		best = ramp if absf(ramp - ref_y) < absf(ref_y) + 0.3 else 0.0
	return best


func _house_walkable(_x: float, z: float, ref_y: float) -> bool:
	heard.append(ref_y)
	return ref_y < 2.0 or absf(z) < 6.0


## A wall at x = 12, upstairs only.
func _house_blocked(x: float, _z: float, r: float, ref_y: float) -> bool:
	heard.append(ref_y)
	return ref_y > 2.0 and x + r > 12.0 and x - r < 12.4


func _slope(x: float, _z: float) -> float:
	return 0.1 * x


func _check_plain_ground() -> void:
	title("Without floor functions")
	check(not player.height_3d_fn.is_valid() and not player.walkable_3d_fn.is_valid() and not player.blocked_3d_fn.is_valid(), "they are unset to begin with")
	player.setup(Vector3(2, 50, 0), 0.0, _slope, _anywhere, _nothing)
	check(is_equal_approx(player.ground_pos.y, 0.2), "the plain height function rules")
	walk(Vector2(1, 0), 60)
	check(player.ground_pos.x > 4.0 and is_equal_approx(player.ground_pos.y, player.ground_pos.x * 0.1), "walking follows it")


func _check_floors() -> void:
	title("Floors above one another")
	player.height_3d_fn = _house_height
	player.walkable_3d_fn = _house_walkable
	player.blocked_3d_fn = _house_blocked
	player.setup(Vector3(-6, 0, 0), 0.0, _slope, _anywhere, _nothing)
	check(player.ground_pos.y == 0.0, "starts downstairs")
	walk(Vector2(1, 0), 120)
	var y := player.ground_pos.y
	check(y > 0.5 and y < 3.5, "the ramp climbs (%.2f m)" % y)
	heard.clear()
	walk(Vector2(1, 0), 1)
	check(not heard.is_empty() and heard.all(func(h: float) -> bool: return absf(h - y) < 0.1), "the functions are told how high the wizard stands")
	walk(Vector2(1, 0), 400)
	check(is_equal_approx(player.ground_pos.y, 4.0) and player.ground_pos.x > 11.0 and player.ground_pos.x < 11.75, "and leads upstairs, up to the wall there (x %.2f)" % player.ground_pos.x)
	walk(Vector2(0, 1), 300)
	check(player.ground_pos.z > 5.0 and player.ground_pos.z <= 6.0, "where the floor ends at its edge (z %.2f)" % player.ground_pos.z)
	player.teleport_to(Vector3(8, 0, 3), 0.0)
	check(player.ground_pos.y == 0.0, "a warp picks the lower floor by its height")
	walk(Vector2(1, 0), 120)
	check(player.ground_pos.x > 13.0 and player.ground_pos.y == 0.0, "which has no wall there")
	player.teleport_to(Vector3(8, 4, 3), 0.0)
	check(is_equal_approx(player.ground_pos.y, 4.0), "or the upper")
	player.teleport_to(Vector3(25, 2.4, 0), 0.0)
	check(is_equal_approx(player.ground_pos.y, 2.5), "outside, NAN hands over to the plain ground")
	player.height_3d_fn = Callable()
	player.walkable_3d_fn = Callable()
	player.blocked_3d_fn = Callable()
	player.teleport_to(Vector3(8, 4, 3), 0.0)
	check(is_equal_approx(player.ground_pos.y, 0.8), "unset again, the plain ground is back")
