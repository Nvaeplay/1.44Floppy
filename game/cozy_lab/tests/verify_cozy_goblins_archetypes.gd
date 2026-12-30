extends SceneTree
## Checks the three kinds of goblin: scavengers, thieves and raiders. Most of it runs on a flat
## stand-in world, the last part in the real one with the real satchel. Headless draws nothing,
## so looks are checked by settings only.
## Run: godot --headless --path game --script res://cozy_lab/tests/verify_cozy_goblins_archetypes.gd

const CozyCreatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Burrows := preload("res://cozy_lab/scripts/cozy_burrows.gd")

const Creature := CozyCreatures.Creature
const Guard := CozyCreatures.Guard
const Goblin := CozyCreatures.Goblin
const Scavenger := CozyCreatures.Scavenger
const Thief := CozyCreatures.Thief
const Raider := CozyCreatures.Raider

const DT := 1.0 / 60.0
const TIMEOUT := 240.0
const FAR := Vector3(400, 0, 400)
const SPRINT := 5.8
const PACK_UP := Vector3(0, 0.95, 0)
const RING := {"id": "relic_ring", "name": "Moon Ring", "rarity": "rare", "qty": 1}

var watch := Watch.new()
var checks := 0
var failed := 0
var walls: Array[Rect2] = []

var folk: CozyCreatures
var sounds: Array[Dictionary] = []
var hits: Array[Dictionary] = []
var alerts: Array[Dictionary] = []
var reaches: Array[Vector3] = []
var returned: Array[Dictionary] = []
var satchel: Array[Dictionary] = []
var steal_calls := 0


## Collects engine errors and warnings, which would otherwise only be printed.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()


	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s %s" % [file, line, code, rationale])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIMEOUT).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	_check_default_world()
	_check_roster()
	_check_looks()
	_check_scavengers()
	_check_stalking()
	_check_pickpocket()
	_check_no_loot()
	_check_foiled()
	_check_recovery()
	_check_escape()
	_check_streaming()
	_check_ambush()
	_check_rush()
	_check_raider_defeat()
	_check_hostile_nearby()
	_check_unwired()
	_check_telegraph()
	_check_burrows()
	_check_stash()
	_check_snare()
	_check_nova()
	_check_melee()
	_check_art_swap()
	_check_real_world()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings %s" % [watch.lines])
	OS.remove_logger(watch)
	print("%d checks" % checks)
	print("ALL OK" if failed == 0 else "%d FAILED" % failed)
	quit(mini(failed, 1))


func check(ok: bool, what: String) -> void:
	checks += 1
	failed += int(not ok)
	print(("ok    " if ok else "FAIL  ") + what)


# The stand-in world

func _flat(_x: float, _z: float) -> float:
	return 0.0


func _anywhere(_x: float, _z: float) -> bool:
	return true


func _is_walled(x: float, z: float, r: float) -> bool:
	return walls.any(func(wall: Rect2) -> bool: return wall.grow(r).has_point(Vector2(x, z)))


func _steal_from_satchel(_goblin: Goblin) -> Dictionary:
	steal_calls += 1
	return {} if satchel.is_empty() else satchel.pop_back()


func _start(expanded := true) -> void:
	_stop()
	folk = CozyCreatures.new()
	root.add_child(folk)
	_wire(folk)
	folk.setup(_flat, _anywhere, _is_walled, expanded)


func _wire(target: CozyCreatures) -> void:
	target.on_sound_fn = func(event: String, kind: String, pos: Vector3) -> void:
		sounds.append({"event": event, "kind": kind, "pos": pos})
	target.on_player_hit_fn = func(damage: float, from_pos: Vector3) -> void:
		hits.append({"damage": damage, "pos": from_pos})
	target.on_alert_fn = func(kind: String, msg: String, pos: Vector3) -> void:
		alerts.append({"kind": kind, "msg": msg, "pos": pos})
	target.on_pickpocket_start_fn = func(goblin_pos: Vector3) -> void:
		reaches.append(goblin_pos)
	target.on_pickpocket_steal_fn = _steal_from_satchel
	target.on_loot_recovered_fn = func(item: Dictionary, pos: Vector3) -> void:
		returned.append({"item": item, "pos": pos})


func _stop() -> void:
	if folk != null:
		folk.free()
		folk = null
	walls.clear()
	_forget()


func _forget() -> void:
	sounds.clear()
	hits.clear()
	alerts.clear()
	reaches.clear()
	returned.clear()
	satchel.clear()
	steal_calls = 0


## Leaves only these about, back at their posts.
func _only(few: Array) -> void:
	for creature in folk.creatures:
		creature.wanted = few.any(func(one: Creature) -> bool: return one == creature)
		creature.awake = creature.wanted
		creature.visible = creature.wanted
		creature.go_home()


func _of(kind: String, region := "") -> Array[Goblin]:
	return folk.goblins.filter(func(goblin: Goblin) -> bool:
		return goblin.archetype == kind and region in ["", goblin.region])


func _heard(event: String) -> int:
	return sounds.filter(func(sound: Dictionary) -> bool: return sound.event == event).size()


func _alerted(kind: String) -> int:
	return alerts.filter(func(alert: Dictionary) -> bool: return alert.kind == kind).size()


func _to3(spot: Vector2) -> Vector3:
	return Vector3(spot.x, 0.0, spot.y)


## Steps until `done` or for `limit` seconds. Answers with the seconds it took, or -1.
func _until(done: Callable, player: Vector3, facing := Vector3.FORWARD, limit := 30.0, vulnerable := false) -> float:
	var t := 0.0
	while t < limit:
		folk.step(DT, player, facing, player + PACK_UP, vulnerable)
		t += DT
		if done.call():
			return t
	return -1.0


func _pass(seconds: float, player: Vector3, facing := Vector3.FORWARD) -> void:
	for i in roundi(seconds / DT):
		folk.step(DT, player, facing, player + PACK_UP)


## A lone thief at the root hollow and a wizard 8 m in front of it, looking away.
func _start_theft(loot: Array[Dictionary]) -> Thief:
	_start()
	var thief: Thief = _of("thief", "root_hollow")[0]
	_only([thief])
	satchel.assign(loot)
	return thief


func _victim_of(thief: Thief) -> Vector3:
	return _to3(thief.home + Vector2(0, 8))


## Until the thief is off with its loot.
func _let_steal(thief: Thief) -> Vector3:
	var victim := _victim_of(thief)
	_until(func() -> bool: return thief.state == Thief.FLEE_WITH_LOOT, victim, Vector3.BACK)
	return victim


# Who is about

func _check_default_world() -> void:
	_start(false)
	var stats := folk.get_stats()
	check(folk.creatures.size() == 4 and folk.guards.size() == 2 and folk.goblins.size() == 2, "without the expanded world: two skeletons, two goblins")
	check(folk.get_archetype_counts() == {"scavenger": 2, "thief": 0, "aggressive": 0}, "and no thief or raider")
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return not goblin is Scavenger and goblin.pace == Goblin.FLEE_SPEED \
		and goblin.build == 1.0 and goblin.glints.size() == 3 and goblin.model.find_child("Bundle", true, false) == null),
		"which look and run as they always did")
	check(stats.count == 4 and stats.skeletons == 2 and stats.goblins == 2 and stats.carrying == 0, "the numbers agree")
	folk.step(DT, FAR)
	check(folk._quarry.pack.is_equal_approx(FAR + Vector3.UP * 0.9), "step(dt, pos) alone still does")
	_stop()
	folk = CozyCreatures.new()
	root.add_child(folk)
	folk.setup(_flat, _anywhere, _is_walled)
	check(folk.creatures.size() == 4, "and so does setup() with three arguments")


func _check_roster() -> void:
	_start()
	check(folk.get_archetype_counts() == {"scavenger": 3, "thief": 3, "aggressive": 4}, "expanded: 3 scavengers, 3 thieves, 4 raiders")
	var want := {
		"scavenger": ["emerald_fen", "root_hollow", "waystone_cove"],
		"thief": ["briar_deep", "emerald_fen", "root_hollow"],
		"aggressive": ["briar_deep", "briar_deep", "sunken_ruins", "sunken_ruins"],
	}
	for kind: String in want:
		var homes := _of(kind).map(func(goblin: Goblin) -> String: return goblin.region)
		homes.sort()
		check(homes == want[kind], "%s pockets: %s" % [kind, ", ".join(homes)])
	check(_of("scavenger").all(func(goblin: Goblin) -> bool: return goblin is Scavenger) \
		and _of("thief").all(func(goblin: Goblin) -> bool: return goblin is Thief) \
		and _of("aggressive").all(func(goblin: Goblin) -> bool: return goblin is Raider), "each kind has its own mind")
	for region: String in ["briar_deep", "sunken_ruins"]:
		var pair := _of("aggressive", region)
		check(pair[0].home.distance_to(pair[1].home) <= Raider.RALLY, "the %s raiders are within earshot of each other" % region)
	var posts := folk.guards.map(func(guard: Guard) -> String: return guard.region)
	check(posts == ["citadel", "root_hollow", "briar_deep", "sunken_ruins"], "two more skeletons in the outer pockets")
	var stats := folk.get_stats()
	check(stats.count == 14 and stats.goblins == 10 and stats.skeletons == 4 and stats.archetypes.thief == 3, "the numbers agree")


func _check_looks() -> void:
	_start()
	var tints := {}
	var stares := {}
	for kind: String in ["scavenger", "thief", "aggressive"]:
		var few := _of(kind)
		tints[kind] = (few[0].body.get_active_material(0) as StandardMaterial3D).albedo_color
		stares[kind] = _eyes_of(few[0]).albedo_color
		check(few.all(func(goblin: Goblin) -> bool:
			return goblin.body.get_active_material(0) == few[0].body.get_active_material(0) and _eyes_of(goblin) == _eyes_of(few[0])),
			"every %s shares one hide and one stare" % kind)
	check(tints.scavenger.g > tints.scavenger.r and tints.scavenger.g > tints.scavenger.b, "scavengers are moss green %s" % tints.scavenger)
	check(tints.thief.b > tints.thief.r and tints.thief.r > tints.thief.g, "thieves are midnight violet %s" % tints.thief)
	check(tints.aggressive.r > 2.0 * tints.aggressive.g and tints.aggressive.r > 2.0 * tints.aggressive.b, "raiders are crimson %s" % tints.aggressive)
	check(stares.scavenger.r > 0.9 and stares.scavenger.g > 0.5 and stares.scavenger.b < 0.4, "amber eyes")
	check(stares.thief.b > 0.9 and stares.thief.g > 0.9 and stares.thief.r < 0.4, "cyan eyes")
	check(stares.aggressive.r > 0.9 and stares.aggressive.g < 0.4 and stares.aggressive.b < 0.2, "fiery eyes")
	for want: Array in [["scavenger", 1.0], ["thief", 0.94], ["aggressive", 1.12]]:
		check(_of(want[0]).all(func(goblin: Goblin) -> bool: return goblin.model.scale.is_equal_approx(Vector3.ONE * want[1])),
			"%s size %.2f" % want)
	for want: Array in [["scavenger", ["Bundle"]], ["thief", ["Pouch", "StolenSack"]], ["aggressive", ["Cleaver", "WarPaint"]]]:
		check(_of(want[0]).all(func(goblin: Goblin) -> bool: return _props_of(goblin) == want[1]), "%s carries %s" % want)
	check(_of("thief").all(func(thief: Thief) -> bool: return not thief.sack.is_visible_in_tree()), "no sack without loot in it")
	var cleaver := _of("aggressive")[0].model.find_child("Cleaver", true, false)
	check((cleaver.get_parent() as BoneAttachment3D).bone_name == "Hand_R", "the cleaver is in the right hand")
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.model.find_child("GoblinBody", true, false).mesh == folk.goblins[0].body.mesh),
		"all of them are the one model")
	check(folk.find_children("*", "Light3D", true, false).is_empty(), "no lights")
	check(CozyCreatures.MODEL_FPS == 24.0 and CozyCreatures.POSE_FPS == 15.0, "24 fps clips, posed at 15")
	folk.set_reveal(1.0)
	var skin := _of("thief")[0].body.get_active_material(0) as StandardMaterial3D
	check(skin.albedo_color.is_equal_approx(tints.thief * CozyCreatures.BODY_REVEALED), "reveal cools the violet")
	folk.set_reveal(0.0)
	check(skin.albedo_color.is_equal_approx(tints.thief), "and it comes back")


func _eyes_of(goblin: Goblin) -> StandardMaterial3D:
	return (goblin.model.find_child("GoblinGlow", true, false) as MeshInstance3D).material_override


func _props_of(goblin: Goblin) -> Array:
	return goblin.skeleton.find_children("*", "BoneAttachment3D", false, false).map(func(hook: Node) -> String: return String(hook.get_child(0).name))


# Scavengers

func _check_scavengers() -> void:
	_start()
	for goblin: Scavenger in _of("scavenger"):
		var tag := "scavenger of %s" % goblin.region
		_only([goblin])
		_forget()
		var seen := {}
		var roamed := 0.0
		var fastest := 0.0
		for i in roundi(60.0 / DT):
			var was := goblin.at()
			folk.step(DT, FAR)
			seen[goblin.state] = true
			roamed = maxf(roamed, goblin.at().distance_to(goblin.home))
			fastest = maxf(fastest, was.distance_to(goblin.at()) / DT)
		var states := seen.keys()
		states.sort()
		check(states == [Goblin.STUMP_CROUCH, Goblin.RUMMAGE, Scavenger.WANDER], "%s: crouches, rummages and strolls" % tag)
		check(roamed > 1.0 and roamed <= Scavenger.ROAM + 0.01 and fastest <= Scavenger.STROLL_SPEED + 0.01, "%s: strolls near its nest (%.1f m)" % [tag, roamed])
		check(_heard("goblin_rummage") > 0, "%s: is heard rummaging" % tag)

		_only([goblin])
		_forget()
		var player := _to3(goblin.home + Vector2(5, 0))
		folk.step(DT, player)
		check(goblin.state == Goblin.SCURRY_FLEE and _heard("goblin_scurry") == 1, "%s: runs from a wizard" % tag)
		var from := goblin.at()
		var glinted := false
		fastest = 0.0
		for i in roundi(1.0 / DT):
			var was := goblin.at()
			folk.step(DT, player)
			fastest = maxf(fastest, was.distance_to(goblin.at()) / DT)
			glinted = glinted or goblin.glints.any(func(glint: CozyCreatures.Glint) -> bool: return glint.visible)
		check(absf(fastest - 3.2) < 0.05 and goblin.at().distance_to(from) > 2.0, "%s: at 3.2 m/s (%.2f)" % [tag, fastest])
		check(goblin.at().distance_to(Vector2(player.x, player.z)) > 6.0 and glinted, "%s: away, leaving sparkles" % tag)

	# Hounded by a wizard on its heels for a minute and shot at, it still never strikes.
	var prey: Scavenger = _of("scavenger")[0]
	_only([prey])
	_forget()
	for i in roundi(60.0 / DT):
		folk.step(DT, prey.position + Vector3(0.5, 0, 0))
		if i % 300 == 0:
			folk.check_bolt_hit(prey.position + Vector3.UP * 0.5)
	check(hits.is_empty() and steal_calls == 0 and reaches.is_empty(), "a scavenger never attacks or steals")
	check(not prey.is_hunting() and not folk.has_hostile_nearby(prey.position), "and is no threat")
	_only([prey])
	_until(func() -> bool: return prey.state == Scavenger.WANDER, FAR, Vector3.FORWARD, 60.0)
	check(prey.state == Scavenger.WANDER and folk.check_bolt_hit(prey.position + Vector3.UP * 0.5) and prey.state == Goblin.SCURRY_FLEE,
		"a bolt on its stroll sends it running")
	_until(func() -> bool: return prey.state == Goblin.STUMP_CROUCH, FAR, Vector3.FORWARD, 60.0)
	check(prey.at().distance_to(prey.home) < 0.3, "and it comes home after")


# Thieves

func _check_stalking() -> void:
	var thief := _start_theft([RING])
	check(thief.state == Thief.LURK, "a thief starts out lurking")
	_pass(5.0, _to3(thief.home + Vector2(0, 13.3)))
	check(thief.state == Thief.LURK and thief.at() == thief.home, "13.3 m off it stays hidden")
	folk.step(DT, _to3(thief.home + Vector2(0, 12.9)))
	check(thief.state == Thief.STALK_BEHIND, "12.9 m off it starts to creep")

	# From whichever way the wizard looks, it comes round to the back.
	for turn in 8:
		_only([thief])
		_forget()
		satchel.assign([RING])
		var victim := _to3(thief.home + Vector2(0, 9))
		var facing := Vector3.FORWARD.rotated(Vector3.UP, TAU * turn / 8)
		var fastest := 0.0
		var t := 0.0
		while thief.state in [Thief.LURK, Thief.STALK_BEHIND] and t < 30.0:
			var was := thief.at()
			folk.step(DT, victim, facing, victim + PACK_UP)
			fastest = maxf(fastest, was.distance_to(thief.at()) / DT)
			t += DT
		var side := (thief.position - victim).normalized()
		check(thief.state == Thief.PICKPOCKET and side.dot(-facing) > 0.7, "wizard turned %d degrees: it reaches in from behind after %.1f s (%.2f)" % [
			45 * turn, t, side.dot(-facing)])
		check(fastest <= Thief.STALK_SPEED + 0.05 and fastest > 2.4, "at 2.6 m/s (%.2f)" % fastest)
		var near := sounds.filter(func(sound: Dictionary) -> bool: return sound.event == "thief_rustle")
		check(near.size() >= 2 and near.all(func(sound: Dictionary) -> bool: return sound.kind == "goblin" and sound.pos.distance_to(victim) <= 5.1),
			"and rustles, but only within 5 m (%d times)" % near.size())

	_only([thief])
	var up := _to3(thief.home + Vector2(0, 6)) + Vector3.UP * 4.0
	_pass(5.0, up)
	check(thief.state == Thief.LURK, "it leaves a wizard on the ledge above alone")
	_until(func() -> bool: return thief.state == Thief.STALK_BEHIND, _victim_of(thief))
	_until(func() -> bool: return thief.state == Thief.LURK, FAR, Vector3.FORWARD, 30.0)
	check(thief.state == Thief.LURK and thief.at().distance_to(thief.home) < 0.5, "it goes back to lurk when the wizard is gone")


func _check_pickpocket() -> void:
	var loot := RING.duplicate()
	var thief := _start_theft([loot])
	var victim := _victim_of(thief)
	_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
	check(thief.position.distance_to(victim) <= 1.25 + 0.01, "it reaches in from 1.25 m")
	check(reaches.size() == 1 and reaches[0].is_equal_approx(thief.position), "on_pickpocket_start_fn hears where")
	check(thief.glints.any(func(glint: CozyCreatures.Glint) -> bool: return glint.visible), "a spark gives it away")
	check(steal_calls == 0 and satchel.size() == 1, "nothing is gone yet")
	var pack := victim + Vector3(0.4, 0.95, 0.0)
	var reach_time := 0.0
	while thief.state == Thief.PICKPOCKET and reach_time < 2.0:
		folk.step(DT, victim, Vector3.BACK, pack)
		reach_time += DT
		if is_equal_approx(reach_time, 30 * DT):
			var to_pack := Vector2(pack.x, pack.z) - thief.at()
			check(absf(angle_difference(thief.yaw, atan2(to_pack.x, to_pack.y))) < 0.1, "it faces the pack")
			check(thief.model.rotation.x > 0.1, "leaning in")
	check(absf(reach_time - 1.0) < 1.5 * DT, "for 1.0 s (%.3f)" % reach_time)
	check(steal_calls == 1 and satchel.is_empty(), "then the item is out of the satchel, asked for once")
	check(is_same(thief.stolen_item, loot) and loot == RING, "and it is that very item, untouched")
	check(thief.state == Thief.FLEE_WITH_LOOT and thief.sack.is_visible_in_tree(), "it runs with a sack on its back")
	check(_glows(thief.sack), "which glows")
	check(_heard("pickpocket") == 1 and _alerted("pickpocket") == 1 and alerts.back().msg.contains("Moon Ring"), "heard and told, by name")
	check(folk.get_active_thief_count() == 1 and folk.get_stats().carrying == 1, "one thief with loot")

	var fastest := 0.0
	var gap := thief.position.distance_to(victim)
	for i in roundi(4.0 / DT):
		var was := thief.at()
		folk.step(DT, victim, Vector3.BACK, pack)
		fastest = maxf(fastest, was.distance_to(thief.at()) / DT)
	check(absf(fastest - 4.0) < 0.05 and fastest < SPRINT, "at 4.0 m/s, slower than a sprint (%.2f)" % fastest)
	check(thief.position.distance_to(victim) > gap + 13.0, "straight off")
	check(thief.glints.filter(func(glint: CozyCreatures.Glint) -> bool: return glint.visible).size() >= 5, "along a trail of lights")
	check(thief.glints.size() == 14, "with lights enough to follow")
	check(hits.is_empty(), "a thief does no harm")
	check(folk.find_children("*", "Light3D", true, false).is_empty(), "and none of it is a real light")


func _glows(item: Node3D) -> bool:
	var paint := (item as MeshInstance3D).mesh.surface_get_material(0) as StandardMaterial3D
	return paint.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED


func _check_no_loot() -> void:
	# An empty satchel, a stack of nothing, and an answer that is no item at all.
	for answer: Variant in [{}, {"id": "relic_ring", "name": "Moon Ring", "rarity": "rare", "qty": 0}, null]:
		var thief := _start_theft([])
		folk.on_pickpocket_steal_fn = func(_goblin: Goblin) -> Variant:
			steal_calls += 1
			return answer
		var victim := _victim_of(thief)
		var ever_held := false
		_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
		var scurried := _heard("goblin_scurry")
		_until(func() -> bool: return thief.state != Thief.PICKPOCKET, victim, Vector3.BACK)
		check(steal_calls == 1 and thief.state == Thief.FLEE and _heard("goblin_scurry") == scurried + 1, "answer %s: it chitters and darts off" % [answer])
		var fastest := 0.0
		for i in roundi(2.0 / DT):
			var was := thief.at()
			folk.step(DT, victim, Vector3.BACK)
			fastest = maxf(fastest, was.distance_to(thief.at()) / DT)
			ever_held = ever_held or not thief.stolen_item.is_empty() or thief.sack.visible
		check(absf(fastest - 3.8) < 0.05, "at 3.8 m/s (%.2f)" % fastest)
		check(not ever_held and folk.get_active_thief_count() == 0 and _heard("pickpocket") == 0, "with nothing made up")
		folk.check_bolt_hit(thief.position + Vector3.UP * 0.5)
		_pass(3.0, victim)
		check(returned.is_empty(), "and nothing to give back")


func _check_foiled() -> void:
	var thief := _start_theft([RING])
	var victim := _victim_of(thief)
	_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
	_pass(0.5, victim, Vector3.BACK)
	var dodged := victim + (victim - thief.position).normalized() * 1.2
	_pass(0.5, dodged, Vector3.BACK)
	check(steal_calls == 0 and satchel == [RING] and thief.state == Thief.FLEE, "a dash out of reach keeps the satchel whole")
	# It stays within reach all along, so only the cooldown holds it back.
	var t := 1.0
	while reaches.size() < 2 and t < 40.0:
		folk.step(DT, thief.position + Vector3(0, 0, 1.2), Vector3.BACK)
		t += DT
	check(t >= 9.9 and t < 12.0, "the next try comes 10 s after the last (%.1f)" % t)

	thief = _start_theft([RING])
	_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
	_pass(0.4, victim, Vector3.BACK)
	check(folk.check_bolt_hit(thief.position + Vector3.UP * 0.5), "a bolt hits the reaching thief")
	_pass(2.0, victim, Vector3.BACK)
	check(steal_calls == 0 and satchel == [RING] and thief.stolen_item.is_empty(), "and stops the theft")

	thief = _start_theft([RING])
	_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
	_pass(0.5, victim + (victim - thief.position).normalized() * 0.6, Vector3.BACK)
	check(thief.state == Thief.PICKPOCKET, "a small step does not shake it off")


func _check_recovery() -> void:
	var loot := RING.duplicate()
	var thief := _start_theft([loot])
	var victim := _let_steal(thief)
	_pass(1.0, victim)
	check(folk.check_bolt_hit(thief.position + Vector3.UP * 0.5), "a bolt catches the thief")
	_check_given_back(thief, loot, "bolt")
	_pass(0.3, victim)
	var from := thief.at()
	check(thief.state == Thief.FLEE, "it staggers")
	_pass(1.0, victim)
	check(thief.at().distance_to(from) > 2.0, "and panics")
	var t := _until(func() -> bool: return thief.burrowed, victim)
	check(t > 0.0 and not thief.model.is_visible_in_tree(), "and burrows")
	check(not folk.check_bolt_hit(thief.position + Vector3.UP * 0.5), "where no bolt finds it")
	t += _until(func() -> bool: return thief.state == Thief.LURK, FAR, Vector3.FORWARD, 40.0)
	check(absf(t - 20.0) < 1.0 and thief.model.visible and thief.at() == thief.home, "to be back at its post after 20 s (%.1f)" % t)
	check(returned.size() == 1, "it gave the item back once")

	# On foot: sprint after it from where it robbed you.
	loot = RING.duplicate()
	thief = _start_theft([loot])
	var runner := _let_steal(thief)
	_pass(0.3, runner)
	check(returned.is_empty(), "standing by, you don't catch it in the act")
	t = 0.0
	while returned.is_empty() and t < 15.0:
		runner = runner.move_toward(thief.position, SPRINT * DT)
		folk.step(DT, runner, thief.position - runner, runner + PACK_UP)
		t += DT
	check(returned.size() == 1 and runner.distance_to(thief.position) <= 1.35 + 0.01, "a sprint runs it down in %.1f s" % t)
	_check_given_back(thief, loot, "sprint")

	# A wizard who stands on the robber's toes gets it back a moment later.
	thief = _start_theft([RING])
	_let_steal(thief)
	t = 0.0
	while returned.is_empty() and t < 2.0:
		folk.step(DT, thief.position + Vector3(0.6, 0, 0))
		t += DT
	check(absf(t - Thief.HEAD_START) < 0.05, "it has %.1f s of head start" % Thief.HEAD_START)


func _check_given_back(thief: Thief, loot: Dictionary, how: String) -> void:
	check(returned.size() == 1 and is_same(returned[0].item, loot) and returned[0].item == RING, "%s: the very item comes back" % how)
	check(returned.size() == 1 and returned[0].pos.is_equal_approx(thief.position), "%s: where the thief was caught" % how)
	check(thief.stolen_item.is_empty() and not thief.sack.visible and folk.get_active_thief_count() == 0, "%s: the thief has nothing left" % how)
	check(_heard("loot_recover") == 1 and _alerted("loot_recover") == 1, "%s: heard and told" % how)


func _check_escape() -> void:
	var thief := _start_theft([RING])
	var victim := _let_steal(thief)
	var t := _until(func() -> bool: return thief.position.distance_to(victim) > 26.0, victim, Vector3.FORWARD, 30.0)
	check(t > 0.0, "left alone it gets 26 m away (%.1f s)" % t)
	_pass(11.8, victim)
	check(thief.state == Thief.FLEE_WITH_LOOT and folk.get_active_thief_count() == 1, "it can still be caught for 12 s")
	_pass(0.4, victim)
	check(thief.state == Goblin.STARTLED_DROP and folk.get_active_thief_count() == 0 and _alerted("loot_lost") == 1, "then it burrows for good")
	_until(func() -> bool: return thief.state == Thief.LURK, FAR, Vector3.FORWARD, 40.0)
	check(thief.state == Thief.LURK and thief.stolen_item.is_empty() and not thief.sack.visible and returned.is_empty(), "and starts over with nothing")

	thief = _start_theft([RING])
	victim = _let_steal(thief)
	_until(func() -> bool: return thief.position.distance_to(victim) > 26.0, victim)
	_pass(8.0, victim)
	_pass(2.0, thief.position + Vector3(20, 0, 0))
	_pass(8.0, thief.position + Vector3(29, 0, 0))
	check(folk.get_active_thief_count() == 1, "coming closer starts the 12 s over")

	# Boxed in, it still can't be lost or stuck for ever.
	thief = _start_theft([RING])
	victim = _let_steal(thief)
	var box := Rect2(thief.at() - Vector2.ONE * 2.5, Vector2.ONE * 5.0)
	walls.assign([Rect2(box.position - Vector2.ONE, Vector2(7, 1)), Rect2(box.position + Vector2(-1, 5), Vector2(7, 1)),
		Rect2(box.position - Vector2.ONE, Vector2(1, 7)), Rect2(box.position + Vector2(5, -1), Vector2(1, 7))])
	var kept_out := true
	for i in roundi(10.0 / DT):
		folk.step(DT, victim)
		kept_out = kept_out and not _is_walled(thief.at().x, thief.at().y, thief.body_r - 0.01)
	check(kept_out and thief.state == Thief.FLEE_WITH_LOOT, "walls hold it, loot and all")


func _check_streaming() -> void:
	var thief := _start_theft([RING])
	folk.set_active_regions(["root_hollow"])
	_only([thief])
	var victim := _let_steal(thief)
	folk.set_active_regions(["citadel"])
	_pass(0.5, victim)
	check(thief.awake and thief.visible and not thief.stolen_item.is_empty(), "a thief with loot outlives its pocket")
	check(folk.creatures.all(func(creature: Creature) -> bool: return creature == thief or creature.awake == (creature.region == "citadel")), "nobody else does")
	folk.check_bolt_hit(thief.position + Vector3.UP * 0.5)
	check(returned.size() == 1 and thief.awake, "and can be caught there")
	_pass(4.0, victim)
	check(not thief.awake and not thief.visible, "after that it sleeps like the rest")
	folk.set_active_regions(["root_hollow"])
	check(thief.awake and thief.state == Thief.LURK and thief.at() == thief.home, "and starts over at its post")

	satchel.assign([RING])
	_only([thief])
	_let_steal(thief)
	folk.reset()
	check(thief.state == Thief.LURK and thief.stolen_item.is_empty() and not thief.sack.visible and folk.get_active_thief_count() == 0, "reset() empties its hands")
	var raider: Raider = _of("aggressive")[0]
	folk.set_active_regions(["briar_deep"])
	check(raider.awake and raider.state == Raider.AMBUSH_WAIT and raider.hp == 2, "raiders wake in ambush")
	folk.set_active_regions([])
	check(folk.creatures.all(func(creature: Creature) -> bool: return not creature.awake), "all pockets away, all asleep")


# Raiders

func _check_ambush() -> void:
	_start()
	for region: String in ["briar_deep", "sunken_ruins"]:
		var pair := _of("aggressive", region)
		var first: Raider = pair[0]
		var second: Raider = pair[1]
		var way := (first.home - second.home).normalized()
		_only(pair)
		_forget()
		check(first.state == Raider.AMBUSH_WAIT and second.state == Raider.AMBUSH_WAIT, "%s: both lie in wait" % region)
		_pass(3.0, _to3(first.home + way * 11.7))
		check(first.state == Raider.AMBUSH_WAIT and _heard("war_cry") == 0, "%s: 11.7 m off is safe" % region)
		folk.step(DT, _to3(first.home + way * 11.4))
		check(first.state == Raider.WAR_CRY_RALLY and _heard("war_cry") == 1 and _alerted("war_cry") == 1, "%s: 11.4 m off is not" % region)
		check(second.state == Raider.RUSH, "%s: its partner charges at once" % region)
		check(first.flank * second.flank < 0.0, "%s: on the other flank" % region)
		var t := _until(func() -> bool: return first.state == Raider.RUSH, _to3(first.home + way * 11.4))
		check(absf(t - Raider.CRY_TIME) < 2.0 * DT and _heard("war_cry") == 1, "%s: then it charges too, after one cry" % region)

		_only(pair)
		_forget()
		var weak := _to3(first.home + way * 13.8)
		_pass(2.0, weak)
		check(first.state == Raider.AMBUSH_WAIT, "%s: 13.8 m off is safe for a hale wizard" % region)
		folk.step(DT, weak, Vector3.FORWARD, weak + PACK_UP, true)
		check(first.state == Raider.WAR_CRY_RALLY, "%s: but not for a tired one" % region)

	# Earshot ends at 14 m.
	var near := _of("aggressive", "briar_deep")
	var far := _of("aggressive", "sunken_ruins")
	_only(near + far)
	folk.step(DT, _to3(near[0].home))
	check(far.all(func(raider: Raider) -> bool: return raider.state == Raider.AMBUSH_WAIT), "the cry does not reach the other pair")
	_only(near)
	near[1].position = _to3(near[0].home + Vector2(-14.2, 0))
	near[0].take_hit()
	check(near[1].state == Raider.AMBUSH_WAIT, "nor a partner 14.2 m off")
	_only(near)
	near[1].position = _to3(near[0].home + Vector2(-13.8, 0))
	near[0].take_hit()
	check(near[1].state == Raider.RUSH, "13.8 m is near enough")
	_only(near)
	near[1].awake = false
	near[0].take_hit()
	check(near[1].state == Raider.AMBUSH_WAIT, "and one asleep hears nothing")


func _check_rush() -> void:
	_start()
	var raider: Raider = _of("aggressive")[0]
	_only([raider])
	_forget()
	var player := _to3(raider.home + Vector2(9, 0))
	_until(func() -> bool: return raider.state == Raider.RUSH, player)
	var fastest := 0.0
	var strayed := 0.0
	var t := 0.0
	while raider.state == Raider.RUSH and t < 10.0:
		var was := raider.at()
		folk.step(DT, player)
		fastest = maxf(fastest, was.distance_to(raider.at()) / DT)
		strayed = maxf(strayed, absf(raider.at().y - raider.home.y))
		t += DT
	check(absf(fastest - 3.9) < 0.05, "it charges at 3.9 m/s (%.2f)" % fastest)
	check(strayed < 0.05, "straight in when alone")
	check(raider.state == Raider.TELEGRAPH and raider.position.distance_to(player) <= 1.5 + 0.01, "up to 1.5 m")
	check(hits.is_empty() and _heard("rush_slash") == 0, "no blow yet")
	var hand := raider.skeleton.find_bone("Hand_R")
	var low := raider.skeleton.get_bone_global_pose(hand).origin.y
	_pass(0.25, player)
	check(raider.skeleton.get_bone_global_pose(hand).origin.y > low + 0.2, "the cleaver goes up")
	t = 0.25 + _until(func() -> bool: return raider.state == Raider.SLASH_ATTACK, player)
	check(absf(t - 0.5) < 1.5 * DT, "for 0.5 s (%.3f)" % t)
	check(_heard("rush_slash") == 1, "then it slashes")
	t += _until(func() -> bool: return not hits.is_empty(), player, Vector3.FORWARD, 1.0)
	check(t >= 0.6 and absf(t - 0.62) < 2.5 * DT, "and strikes 0.62 s after the first warning (%.3f)" % t)
	check(hits.size() == 1 and hits[0].damage == 14.0 and hits[0].pos.is_equal_approx(raider.position), "for 14, from where it stands")
	check(raider.position.distance_to(player) >= Raider.ARM_LENGTH - 0.01, "without running the wizard over")
	_pass(0.6, player)
	check(hits.size() == 1, "one slash, one hit")
	_pass(5.0, player)
	check(hits.size() >= 3 and hits.size() <= 6 and hits.size() == _heard("rush_slash"), "and again while you stand there (%d in 5.6 s)" % hits.size())

	_only([raider])
	_forget()
	_until(func() -> bool: return raider.state == Raider.TELEGRAPH, player)
	_pass(1.0, player + Vector3(3.5, 0, 0))
	check(_heard("rush_slash") == 1 and hits.is_empty(), "a wizard who steps back in time is missed")

	_only([raider])
	_forget()
	_until(func() -> bool: return raider.state == Raider.TELEGRAPH, player)
	_pass(1.0, player + Vector3(0, 3, 0))
	check(hits.is_empty(), "and so is one on the ledge above")

	var pair := _of("aggressive", "briar_deep")
	_only(pair)
	_forget()
	player = _to3((pair[0].home + pair[1].home) * 0.5 + Vector2(2, 10))
	var spread := 0.0
	for i in roundi(8.0 / DT):
		folk.step(DT, player)
		spread = maxf(spread, pair[0].at().distance_to(pair[1].at()))
	check(pair.all(func(one: Raider) -> bool: return one.swings > 0), "both of a pair get their swing")
	check(pair[0].at().distance_to(pair[1].at()) >= 0.7, "without standing in each other")

	_until(func() -> bool: return pair.all(func(one: Raider) -> bool: return one.state == Raider.AMBUSH_WAIT), FAR, Vector3.FORWARD, 40.0)
	check(pair.all(func(one: Raider) -> bool: return one.state == Raider.AMBUSH_WAIT and one.at().distance_to(one.home) < 0.5),
		"they go back to their ambush when the wizard is gone")


func _check_raider_defeat() -> void:
	_start()
	var raider: Raider = _of("aggressive")[0]
	_only([raider])
	_forget()
	var player := _to3(raider.home + Vector2(20, 0))
	check(folk.check_bolt_hit(raider.position + Vector3.UP * 0.5) and raider.hp == 1 and raider.is_hittable(), "one bolt does not stop a raider")
	check(raider.state == Raider.WAR_CRY_RALLY and _heard("war_cry") == 1, "it only makes it angry")
	check(folk.check_bolt_hit(raider.position + Vector3.UP * 0.5) and raider.state == Goblin.STARTLED_DROP, "the second does")
	check(not folk.check_bolt_hit(raider.position + Vector3.UP * 0.5), "a third passes")
	var t := _until(func() -> bool: return raider.burrowed, player)
	check(t > 0.0 and not raider.model.visible and hits.is_empty(), "it is gone")
	t += _until(func() -> bool: return raider.state == Raider.AMBUSH_WAIT, player, Vector3.FORWARD, 30.0)
	check(absf(t - 18.0) < 0.1 and raider.hp == 2 and raider.model.scale.is_equal_approx(Vector3.ONE * 1.12), "and back in full after 18 s (%.2f)" % t)
	folk.check_bolt_hit(raider.position + Vector3.UP * 0.5, 2)
	check(raider.state == Goblin.STARTLED_DROP, "a bolt of 2 does it in one")


func _check_hostile_nearby() -> void:
	_start()
	var thief: Thief = _of("thief", "root_hollow")[0]
	_only([thief])
	var player := _victim_of(thief)
	check(not folk.has_hostile_nearby(player), "a lurking thief is not announced")
	_until(func() -> bool: return thief.state == Thief.STALK_BEHIND, player)
	check(folk.has_hostile_nearby(player) and folk.get_stats().hunting == 1, "a stalking one is hostile")
	check(not folk.has_hostile_nearby(player, 3.0), "within the distance asked for")
	satchel.assign([RING])
	_let_steal(thief)
	check(not folk.has_hostile_nearby(player), "one on the run no longer is")

	var raider: Raider = _of("aggressive")[0]
	_only([raider])
	player = _to3(raider.home + Vector2(8, 0))
	check(not folk.has_hostile_nearby(player), "nor a raider in hiding")
	_until(func() -> bool: return raider.state == Raider.RUSH, player)
	check(folk.has_hostile_nearby(player), "a charging one is")

	var guard: Guard = folk.guards[0]
	_only([guard])
	player = guard.position + Vector3(0, 0, 3)
	check(not folk.has_hostile_nearby(player), "a skeleton on patrol is not")
	_until(func() -> bool: return guard.state == Guard.CHASE, player)
	check(guard.state == Guard.CHASE and folk.has_hostile_nearby(player), "a skeleton on the chase is")
	guard.awake = false
	check(not folk.has_hostile_nearby(player), "but not in a sleeping pocket")


## Nothing is wired up, and still nothing breaks.
func _check_unwired() -> void:
	_stop()
	folk = CozyCreatures.new()
	root.add_child(folk)
	folk.setup(_flat, _anywhere, _is_walled, true)
	var held := false
	for goblin: Goblin in folk.goblins:
		_only([goblin])
		for i in roundi(8.0 / DT):
			folk.step(DT, _to3(goblin.home + Vector2(0, 5)), Vector3.ZERO)
			held = held or folk.get_active_thief_count() > 0
			if i % 200 == 199:
				folk.check_bolt_hit(goblin.position + Vector3.UP * 0.5)
	check(not held, "without a satchel to ask there is no loot")
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.position.is_finite()), "and nobody is lost")


# The tell, the burrows, spells and blows, and the second look

func _check_telegraph() -> void:
	for how: String in ["dash", "thrust", "nova"]:
		var thief := _start_theft([RING])
		var victim := _victim_of(thief)
		_until(func() -> bool: return thief.state == Thief.PICKPOCKET, victim, Vector3.BACK)
		check(_alerted("thief_tug") == 1 and alerts.back().msg == "A Thief Goblin is tugging at your satchel!" \
			and alerts.back().pos.is_equal_approx(thief.position) and reaches.size() == 1, "%s: the tug is felt at once" % how)
		_pass(0.9, victim, Vector3.BACK)
		check(steal_calls == 0 and satchel == [RING] and thief.state == Thief.PICKPOCKET, "%s: after 0.9 s nothing is gone" % how)
		var out := (thief.position - victim).normalized()
		if how == "dash":
			victim -= out * 1.2
		elif how == "thrust":
			var blow := folk.apply_melee_hit(thief, 1, out * 2.4)
			check(blow.hit and blow.interrupted and not blow.defeated and not blow.loot_recovered, "thrust: it breaks the reach")
		else:
			check(folk.apply_nova(victim, 3.0, 1, 3.0) == 1, "nova: it finds the thief")
		_pass(1.0, victim, Vector3.BACK)
		check(steal_calls == 0 and satchel == [RING] and thief.state == Thief.FLEE, "%s: the satchel stays whole" % how)


func _check_burrows() -> void:
	var dens := Burrows.new()
	root.add_child(dens)
	var places := {"root_hollow": Vector2(-12.5, -13.5), "emerald_fen": Vector2(34.0, 18.0), "briar_deep": Vector2(-34.5, -18.5)}
	check(dens.burrows.size() == 3 and dens.burrows.all(func(burrow: Burrows.Burrow) -> bool:
		var spot := Vector2(burrow.position.x, burrow.position.z)
		return burrow.id == "burrow_" + burrow.region and spot.is_equal_approx(places[burrow.region]) \
			and is_equal_approx(burrow.position.y, Layout.get_ground_height(spot.x, spot.y))), "three burrows, on the ground where they belong")
	var stats := dens.get_stats()
	check(stats.burrows == 3 and stats.stashed_count == 0 and stats.lights == 0 and stats.art_version == "A" and stats.v2_loaded == 3,
		"both versions of each, and no lights %s" % stats)

	var den := dens.burrows[1]
	var near := den.position + Vector3(0, 0, 2.4)
	check(dens.step(DT, near, true).prompt == {} and dens.get_active_burrow_markers().is_empty(), "an empty burrow has nothing to say")
	check(not den.beacon.visible and not den.motes.visible, "nor to show")
	for nothing: Dictionary in [{}, {"id": "relic_ring", "name": "Moon Ring", "rarity": "rare", "qty": 0}]:
		check(dens.deposit_stolen_item("emerald_fen", nothing) == {} and dens.get_stats().stashed_count == 0, "it takes no %s" % nothing)

	var item := RING.duplicate()
	var dim := den.glows[0].emission_energy_multiplier
	check(dens.deposit_stolen_item("emerald_fen", item) == {"burrow_id": "burrow_emerald_fen", "pos": den.position, "region": "emerald_fen"},
		"a deposit tells where it went")
	item.qty = 99
	check(den.stashed_items == [RING], "and is a copy")
	var markers := dens.get_active_burrow_markers()
	check(markers.size() == 1 and markers[0].burrow_id == den.id and markers[0].pos == den.position and markers[0].count == 1 \
		and markers[0].items == [RING], "one marker")
	markers[0].items.clear()
	check(den.stashed_items == [RING], "which can't touch the loot")
	for i in 60:
		dens.step(DT, FAR, false)
	check(den.beacon.visible and den.motes.visible and den.glows.all(func(glow: StandardMaterial3D) -> bool:
		return glow.emission_energy_multiplier > 10.0 * dim), "it lights up")
	check(not dens.burrows[0].beacon.visible and not dens.burrows[2].beacon.visible, "the others don't")

	check(dens.step(DT, den.position + Vector3(0, 0, 2.6), true).prompt == {}, "2.6 m is out of reach")
	dens.step(DT, near, false)
	var told: Dictionary = dens.step(DT, near, false).prompt
	check(told.action == "burrow" and told.label == "[Hold F] Recover Stolen Loot from Goblin Burrow" and told.progress == 0.0 \
		and told.detail == "1 item(s) recovered", "2.4 m is not %s" % told)
	for i in 30:
		told = dens.step(DT, near, true).prompt
	check(absf(told.progress - 0.5 / 0.65) < 0.03, "0.5 s of F is most of the way (%.2f)" % told.progress)
	check(dens.step(DT, near, false).prompt.progress == 0.0 and den.stashed_items == [RING], "letting go starts it over")
	dens.deposit_stolen_item("emerald_fen", {"id": "frag_miststone", "name": "Miststone", "rarity": "common", "qty": 2})
	check(dens.step(DT, near, false).prompt.detail == "2 item(s) recovered", "two things now")
	dens.set_art_version(true)
	check(den.refined.visible and not den.plain.visible and dens.get_stats().art_version == "B" and den.stashed_items.size() == 2,
		"the other look keeps the loot")

	var got: Array[Dictionary] = []
	var held := 0.0
	while got.is_empty() and held < 2.0:
		got.assign(dens.step(DT, near, true).recovered)
		held += DT
	check(absf(held - 0.65) < 1.5 * DT, "the hold takes 0.65 s (%.3f)" % held)
	check(got.size() == 2 and got[0] == RING and got[1].id == "frag_miststone" and got[1].qty == 2, "and gives back just what went in")
	check(dens.get_stats().stashed_count == 0 and dens.get_active_burrow_markers().is_empty(), "leaving nothing")
	var extra := 0
	for i in 120:
		extra += dens.step(DT, near, true).recovered.size()
	check(extra == 0, "nothing comes twice")
	check(not den.beacon.visible, "and the light goes out")
	dens.deposit_stolen_item("emerald_fen", RING)
	for i in 60:
		extra += dens.step(DT, near, true).recovered.size()
	check(extra == 0, "F still down from before doesn't count")
	dens.step(DT, near, false)
	for i in 60:
		extra += dens.step(DT, near, true).recovered.size()
	check(extra == 1, "pressed anew it does")

	check(dens.deposit_stolen_item("nowhere", RING, dens.burrows[2].position + Vector3(3, 0, 0)).burrow_id == "burrow_briar_deep",
		"a stray goes to the nearest burrow")
	dens.set_reveal(1.0)
	check(dens._skins.all(func(skin: StandardMaterial3D) -> bool: return skin.emission_energy_multiplier > 0.1), "the reveal reaches them")
	dens.set_reveal(0.0)
	dens.set_art_version(false)
	check(dens.burrows.all(func(burrow: Burrows.Burrow) -> bool: return burrow.plain.visible and not burrow.refined.visible), "and back to the first look")
	dens.reset()
	check(dens.get_stats().stashed_count == 0 and dens.get_stats().lights == 0, "a new raid starts with empty burrows")
	dens.free()


## From the satchel to the thief, to the burrow and back, one ring all the way.
func _check_stash() -> void:
	var dens := Burrows.new()
	root.add_child(dens)
	for region: String in ["root_hollow", "emerald_fen", "briar_deep"]:
		_start()
		var thief: Thief = _of("thief", region)[0]
		_only([thief])
		satchel.assign([RING])
		var stashes: Array[Dictionary] = []
		folk.on_loot_stashed_fn = func(from: String, item: Dictionary, pos: Vector3) -> void:
			stashes.append({"region": from, "item": item, "pos": pos, "thief": thief.position})
			dens.deposit_stolen_item(from, item, pos)
		var victim := _let_steal(thief)
		check(satchel.is_empty() and thief.stolen_item == RING and dens.get_stats().stashed_count == 0, "%s: the thief has the ring" % region)
		_until(func() -> bool: return not stashes.is_empty(), victim, Vector3.FORWARD, 60.0)
		check(stashes.size() == 1 and stashes[0].region == region and stashes[0].item == RING and stashes[0].pos == stashes[0].thief,
			"%s: once away it stashes it" % region)
		check(thief.stolen_item.is_empty() and folk.get_active_thief_count() == 0 and not thief.sack.visible, "%s: and no longer has it" % region)
		check(_alerted("loot_lost") == 1 and alerts.back().msg.contains("Moon Ring") and alerts.back().msg.contains("burrow"),
			"%s: the wizard is told where" % region)
		folk.check_bolt_hit(thief.position + Vector3.UP * 0.5)
		_pass(20.0, victim)
		check(stashes.size() == 1 and returned.is_empty(), "%s: it is not given back as well" % region)
		var markers := dens.get_active_burrow_markers()
		check(markers.size() == 1 and markers[0].region == region and markers[0].items == [RING], "%s: it lies in the burrow there" % region)
		var got: Array[Dictionary] = []
		dens.step(DT, FAR, false)
		for i in 90:
			got.append_array(dens.step(DT, markers[0].pos, true).recovered)
		check(got == [RING] and dens.get_stats().stashed_count == 0, "%s: and comes out once" % region)
	dens.free()


## Brings one of each kind to where it is on the move, alone. Answers with where the wizard stands.
func _set_going(kind: String) -> Array:
	_start()
	var one: Creature = folk.guards[0] if kind == "skeleton" else _of(kind)[0]
	_only([one])
	var going: int = {"skeleton": Guard.CHASE, "scavenger": Goblin.SCURRY_FLEE, "thief": Thief.STALK_BEHIND, "aggressive": Raider.RUSH}[kind]
	var player := one.position + Vector3(0, 0, 5.0 if kind == "scavenger" else 8.0)
	_until(func() -> bool: return one.state == going, player, Vector3.BACK)
	check(one.state == going, "a %s on the move" % kind)
	return [one, player]


func _fastest(one: Creature, seconds: float, player: Vector3) -> float:
	var fastest := 0.0
	for i in roundi(seconds / DT):
		var was := one.at()
		folk.step(DT, player, Vector3.BACK, player + PACK_UP)
		fastest = maxf(fastest, was.distance_to(one.at()) / DT)
	return fastest


func _check_snare() -> void:
	for kind: String in ["skeleton", "scavenger", "thief", "aggressive"]:
		var pair := _set_going(kind)
		var one: Creature = pair[0]
		var player: Vector3 = pair[1]
		var free := _fastest(one, 0.3, player)
		check(folk.apply_snare(one.position + Vector3(3, 0, 0), 2.9, 1.0) == 0 and folk.apply_snare(one.position + Vector3.UP * 2.0, 3.0, 1.0) == 0 \
			and one.snared == 0.0, "%s: beside or below the snare is safe" % kind)
		check(folk.apply_snare(one.position + Vector3(1, 0, 0), 2.0, 1.0) == 1 and folk.get_stats().snared == 1, "%s: in it is not" % kind)
		check(one.body.material_overlay == folk._snare_ink, "%s: it shows" % kind)
		var slow := _fastest(one, 0.5, player)
		check(free > 1.0 and absf(slow / free - 0.15) < 0.02, "%s: down to 15 %% (%.2f of %.2f m/s)" % [kind, slow, free])
		folk.apply_snare(one.position, 1.0, 0.1)
		check(one.snared > 0.4, "%s: a shorter snare doesn't cut a longer one" % kind)
		_pass(0.6, player, Vector3.BACK)
		check(one.snared == 0.0 and one.body.material_overlay == null, "%s: it wears off after 1 s" % kind)
		check(_fastest(one, 0.2, player) > 0.9 * free, "%s: and it is as fast as before" % kind)
		check(hits.is_empty() and returned.is_empty(), "%s: no harm done" % kind)

	var pair := _of("aggressive", "briar_deep")
	_only(pair)
	check(folk.apply_snare((pair[0].position + pair[1].position) / 2.0, Raider.RALLY, 1.0) == 2, "two at once")
	folk.reset()
	check(folk.get_stats().snared == 0, "a new start frees them")


func _check_nova() -> void:
	for kind: String in ["skeleton", "scavenger", "thief", "aggressive"]:
		_start()
		var one: Creature = folk.guards[0] if kind == "skeleton" else _of(kind)[0]
		_only([one])
		var from := one.position
		check(folk.apply_nova(from - Vector3(4, 0, 0), 3.9, 1, 3.0) == 0 and folk.apply_nova(from + Vector3.UP * 2.0, 3.0, 1, 3.0) == 0, "%s: out of range" % kind)
		check(folk.apply_nova(from - Vector3(1, 0, 0), 4.0, 1, 3.0) == 1, "%s: hit" % kind)
		if kind in ["skeleton", "aggressive"]:
			check(one.hp == 1, "%s: for 1" % kind)
		var t := _until(func() -> bool: return one.shoved == Vector2.ZERO, FAR)
		var way := one.position - from
		check(t > 0.0 and t < 0.5 and way.x > 2.0 and way.x < 3.1 and absf(way.z) < 1.0, "%s: thrown outward %s" % [kind, way])

		_only([one])
		from = one.position
		walls.assign([Rect2(from.x + 1.5, from.z - 6.0, 1.0, 12.0)])
		folk.apply_nova(from - Vector3(1, 0, 0), 4.0, 1, 5.0)
		var is_out := true
		for i in 60:
			folk.step(DT, FAR)
			is_out = is_out and not _is_walled(one.position.x, one.position.z, one.body_r - 0.01) and one.position.x < from.x + 1.5
		check(is_out and one.shoved == Vector2.ZERO, "%s: a wall stops it" % kind)

	var loot := RING.duplicate()
	var thief := _start_theft([loot])
	_let_steal(thief)
	check(folk.apply_nova(thief.position + Vector3(0, 0, 1), 4.0, 1, 3.0) == 1, "a nova catches the thief")
	_check_given_back(thief, loot, "nova")
	folk.apply_nova(thief.position + Vector3(0, 0, 1), 4.0, 1, 3.0)
	_pass(3.0, FAR)
	check(returned.size() == 1, "nova: once only")

	_start()
	var pair := _of("aggressive", "briar_deep")
	_only(pair)
	check(folk.apply_nova((pair[0].position + pair[1].position) / 2.0, Raider.RALLY, 2, 1.0) == 2, "a nova of 2 hits both raiders")
	check(pair.all(func(raider: Raider) -> bool: return raider.state == Goblin.STARTLED_DROP), "and is the end of them")
	check(folk.apply_nova(pair[0].position, Raider.RALLY, 1, 1.0) == 0, "whoever is down is left alone")


func _check_melee() -> void:
	_start()
	var guard: Guard = folk.guards[0]
	_only([guard])
	var player := guard.position + Vector3(0, 0, 3)
	_until(func() -> bool: return guard.state == Guard.TELEGRAPH, player)
	_strike_down(guard, player, "skeleton", Guard.CHASE)
	_start()
	var raider: Raider = _of("aggressive")[0]
	_only([raider])
	player = raider.position + Vector3(6, 0, 0)
	_until(func() -> bool: return raider.state == Raider.TELEGRAPH, player)
	_strike_down(raider, player, "raider", Raider.RUSH)

	var loot := RING.duplicate()
	var thief := _start_theft([loot])
	_let_steal(thief)
	var blow := folk.apply_melee_hit(thief, 1, Vector3(0, 0, -2.4))
	check(blow.hit and blow.loot_recovered and not blow.defeated, "a blow at a thief with loot %s" % blow)
	_check_given_back(thief, loot, "thrust")
	check(not folk.apply_melee_hit(thief, 1, Vector3.ZERO).loot_recovered and returned.size() == 1, "thrust: once only")

	_start()
	var few: Array = [folk.guards[0], _of("thief")[0], _of("scavenger")[0]]
	_only(few)
	var targets := folk.get_melee_targets()
	check(targets.size() == 3 and targets.all(func(target: Dictionary) -> bool:
		return target.ref in few and target.pos == target.ref.position and target.radius == target.ref.hit_r and target.hittable), "three awake, three targets")
	few[2].take_hit()
	few[2].take_hit()
	check(folk.get_melee_targets().filter(func(target: Dictionary) -> bool: return target.hittable).size() == 2, "one that is down is no target")
	var gone: Variant = Guard.new()
	gone.free()
	for nobody: Variant in [null, gone, few[2], _of("aggressive")[0]]:
		var miss := folk.apply_melee_hit(nobody, 1, Vector3.RIGHT)
		check(not miss.hit and not miss.defeated and not miss.interrupted and not miss.loot_recovered, "a blow at nobody is nothing")


## Two blows at one with its weapon raised.
func _strike_down(one: Creature, player: Vector3, who: String, then: int) -> void:
	var from := one.position
	var out := (from - player).normalized()
	var blow := folk.apply_melee_hit(one, 1, out * 2.4)
	check(blow.hit and blow.interrupted and not blow.defeated and one.state == then, "%s: a blow breaks the swing %s" % [who, blow])
	_pass(0.25, player)
	var pushed := (one.position - from).dot(out)
	check(hits.is_empty() and pushed > 1.7 and pushed < 2.5, "%s: which never lands, and pushes it back (%.2f m)" % [who, pushed])
	blow = folk.apply_melee_hit(one, 1, out)
	check(blow.hit and blow.defeated and not one.is_hittable(), "%s: a second one fells it" % who)


func _check_art_swap() -> void:
	_start()
	check(folk.get_stats().art_version == "A" and folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.refined == null), "the first look, and no other loaded yet")
	folk.set_art_version(true)
	check(folk.get_stats().art_version == "B" and folk.goblins.all(func(goblin: Goblin) -> bool:
		return goblin.refined != null and goblin.model == goblin.refined.model and goblin.model.visible and not goblin.plain.model.visible),
		"all ten have a sculpted model, and wear it")
	check(folk.goblins.all(func(goblin: Goblin) -> bool:
		return goblin.plain.model.find_children("*", "MeshInstance3D", true, false).all(func(part: Node3D) -> bool: return not part.is_visible_in_tree()) \
			and goblin.model.find_children("*", "BoneAttachment3D", true, false).is_empty()), "without the props of the first")
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.model.scale.is_equal_approx(Vector3.ONE * goblin.build)), "at the same size")
	check(folk.goblins.all(func(goblin: Goblin) -> bool:
		return ["Idle", "StumpCrouch", "Rummage", "ScurryFlee"].all(func(clip: String) -> bool: return goblin.clips.has_animation(clip))), "with the four clips")
	var skin := _of("thief")[0].body.get_active_material(0) as StandardMaterial3D
	var bare := skin.albedo_color
	folk.set_reveal(1.0)
	check(skin.albedo_color.is_equal_approx(bare * CozyCreatures.BODY_REVEALED), "the reveal cools it too")
	folk.set_reveal(0.0)
	check(skin.albedo_color.is_equal_approx(bare), "and lets go")
	check(folk.find_children("*", "Light3D", true, false).is_empty(), "no lights")
	folk.reset()
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.model == goblin.refined.model and goblin.model.visible), "a new start keeps the look")
	folk.set_art_version(false)
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.model == goblin.plain.model and goblin.model.visible and not goblin.refined.model.visible), "and back")

	# The same robbery with and without changing looks all the time.
	var tracks: Array[Array] = []
	for swaps: bool in [false, true]:
		var thief := _start_theft([RING])
		var victim := _victim_of(thief)
		var track := []
		var is_one := true
		var shows_loot := true
		for i in roundi(20.0 / DT):
			if swaps and i % 7 == 0:
				folk.set_art_version(i % 14 == 0)
			if i == 60:
				folk.apply_snare(thief.position, 1.0, 0.5)
			folk.step(DT, victim, Vector3.BACK, victim + PACK_UP)
			track.append([thief.position, thief.state, thief.yaw, snappedf(thief.state_time, 0.001)])
			if swaps:
				is_one = is_one and thief.plain.model.visible != thief.refined.model.visible
				shows_loot = shows_loot and thief.sack.is_visible_in_tree() == not thief.stolen_item.is_empty()
				if thief.snared > 0.0 and thief.flash <= 0.0:
					is_one = is_one and thief.body.material_overlay == folk._snare_ink
		tracks.append(track)
		check(thief.state == Thief.FLEE_WITH_LOOT, "%s: it robs the wizard" % ("changing looks" if swaps else "in one look"))
		check(is_one and shows_loot, "one model at a time, the loot on whichever it is")
	check(tracks[0] == tracks[1], "and the look makes no difference to what it does")

	_start()
	folk.set_art_version(true)
	folk.reset()
	for goblin in folk.goblins:
		_only([goblin])
		for i in roundi(12.0 / DT):
			folk.step(DT, _to3(goblin.home + Vector2(0, 5)), Vector3.BACK)
			if i == 400:
				folk.check_bolt_hit(goblin.position + Vector3.UP * 0.5)
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.position.is_finite()), "every kind goes about its business in the second look")

	_start(false)
	folk.set_art_version(true)
	check(folk.goblins.all(func(goblin: Goblin) -> bool: return goblin.model.name == &"ModelV2"), "the first two goblins have one as well")


# The real pockets and the real satchel

func _check_real_world() -> void:
	_stop()
	var regions := Regions.new()
	root.add_child(regions)
	regions.build()
	regions.set_load_all(true)
	folk = CozyCreatures.new()
	root.add_child(folk)
	_wire(folk)
	folk.setup(Layout.get_ground_height, Layout.is_walkable, regions.is_blocked, true)
	for creature in folk.creatures:
		var spot := creature.at()
		var post: Vector2 = creature.nest.home if creature is Goblin else (creature as Guard).post.from
		check(Layout.is_walkable(spot.x, spot.y) and not regions.is_blocked(spot.x, spot.y, creature.body_r) \
			and not Layout.is_in_water(spot.x, spot.y) and spot.distance_to(post) <= 1.01 \
			and Layout.get_region_at(spot.x, spot.y).get("id", "") == creature.region,
			"%s of %s stands on open ground in its pocket" % [creature.name, creature.region])
	check(folk.guards.all(func(guard: Guard) -> bool:
		_only([guard])
		var from := guard.at()
		var furthest := 0.0
		for i in roundi(20.0 / DT):
			folk.step(DT, FAR)
			furthest = maxf(furthest, guard.at().distance_to(from))
		return furthest > 0.8 * guard.post.from.distance_to(guard.post.to)), "every skeleton walks its whole beat")

	for goblin: Scavenger in _of("scavenger"):
		_only([goblin])
		var roamed := 0.0
		for i in roundi(60.0 / DT):
			folk.step(DT, FAR)
			roamed = maxf(roamed, goblin.at().distance_to(goblin.home))
		check(roamed > 0.8, "the %s scavenger has room to stroll (%.1f m)" % [goblin.region, roamed])

	for thief: Thief in _of("thief"):
		_only([thief])
		_forget()
		var bag := Inventory.new()
		bag.add_item("frag_miststone", 3)
		folk.on_pickpocket_steal_fn = _rob.bind(bag)
		folk.on_loot_recovered_fn = func(item: Dictionary, _pos: Vector3) -> void:
			returned.append(item)
			bag.add_item(item.id, item.qty)
		var before := bag.snapshot()
		var victim := _stand_near(thief, regions, 7.0)
		_until(func() -> bool: return not thief.stolen_item.is_empty(), victim, victim - thief.position, 40.0)
		check(thief.stolen_item.get("id", "") == "frag_miststone" and bag.total_item_count() == 2, "the %s thief robs a real satchel" % thief.region)
		_pass(2.0, victim)
		check(thief.position.distance_to(victim) > 5.0, "and gets away through the trees (%.1f m)" % thief.position.distance_to(victim))
		folk.check_bolt_hit(thief.position + Vector3.UP * 0.5)
		check(returned.size() == 1 and bag.snapshot() == before, "and a bolt brings it all back")

	for raider: Raider in _of("aggressive"):
		_only([raider])
		_forget()
		var player := _stand_near(raider, regions, 7.0)
		var t := _until(func() -> bool: return not hits.is_empty(), player, Vector3.FORWARD, 12.0)
		check(t > 0.0 and hits[0].damage == 14.0, "%s of %s reaches a wizard on the path (%.1f s)" % [raider.name, raider.region, t])
		_until(func() -> bool: return raider.state == Raider.AMBUSH_WAIT, FAR, Vector3.FORWARD, 60.0)
		check(raider.state == Raider.AMBUSH_WAIT and raider.at().distance_to(raider.home) < 0.5, "and finds its way back")

	# Everyone at once, with a wizard running about in each outer pocket.
	folk.set_active_regions(folk.creatures.map(func(creature: Creature) -> String: return creature.region))
	folk.reset()
	var is_sound := true
	var slowest := 0
	for goblin in folk.goblins:
		for i in roundi(10.0 / DT):
			var spot := goblin.home + Vector2.from_angle(i * 0.01) * 4.0
			var player := Vector3(spot.x, Layout.get_ground_height(spot.x, spot.y), spot.y)
			var began := Time.get_ticks_usec()
			folk.step(DT, player, Vector3.FORWARD, player + PACK_UP, i % 2 == 0)
			slowest = maxi(slowest, Time.get_ticks_usec() - began)
			for creature in folk.creatures:
				is_sound = is_sound and creature.position.is_finite() and Layout.is_walkable(creature.position.x, creature.position.z) \
					and absf(creature.position.y - Layout.get_ground_height(creature.position.x, creature.position.z)) < 0.01
	check(is_sound, "in 100 s of trouble everyone stays on the ground")
	print("      slowest step %.2f ms" % (slowest / 1000.0))
	check(folk.find_children("*", "Light3D", true, false).is_empty(), "still no lights")
	_stop()
	regions.free()


## What the game does: takes one stealable thing out of the satchel.
func _rob(_goblin: Goblin, bag: Inventory) -> Dictionary:
	for k in bag.slots.size():
		if not bag.slots[k].is_empty() and Economy.is_stealable(bag.slots[k].item_id):
			var taken := bag.remove_at(k, 1)
			var item: Dictionary = Economy.ITEMS[taken.item_id]
			return {"id": taken.item_id, "name": item.name, "rarity": item.rarity, "qty": taken.qty}
	return {}


## Somewhere open about `gap` off, in the direction the goblin watches.
func _stand_near(goblin: Goblin, regions: Regions, gap: float) -> Vector3:
	var toward: Vector2 = (goblin.nest.watch - goblin.home).normalized()
	for i in 32:
		var turn := (i + 1) / 2 * (1 if i % 2 == 0 else -1) * TAU / 32
		var spot := goblin.home + toward.rotated(turn) * gap
		var y := Layout.get_ground_height(spot.x, spot.y)
		if Layout.is_walkable(spot.x, spot.y) and not regions.is_blocked(spot.x, spot.y, 0.5) and absf(y - goblin.position.y) < 1.0:
			return Vector3(spot.x, y, spot.y)
	return goblin.position
