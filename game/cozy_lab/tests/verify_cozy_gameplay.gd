extends SceneTree
## Headless check of the expedition's rules on the real ground of the four pockets: what the
## wizard spends and gets back, the crystals and their fragments, the chests, and the way out.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_gameplay.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Loot := preload("res://cozy_lab/scripts/cozy_loot.gd")

const TIME_LIMIT := 180.0
const TICK := 1.0 / 60.0
const SEEDS := 60
const PACE := 0.2
const STEP_UP := 0.4
const BODY := 0.32
const EVERYWHERE: Array[String] = ["sanctuary", "root_hollow", "citadel", "waystone_cove"]
const FAR_AWAY := Vector3(500, 0, 500)
const GUARANTEED := {"sanctuary": "common", "root_hollow": "uncommon", "citadel": "rare"}


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


## Writes down what the systems report, and takes or refuses what they hand over.
class Ear extends RefCounted:
	var events: Array[String] = []
	var tiers: Array[String] = []
	var finds: Array[Dictionary] = []
	var loot: Array[Dictionary] = []
	var loot_calls := 0
	var answer: Variant = true

	func hear(event: String, tier: String, pos: Vector3) -> void:
		assert(pos.is_finite())
		events.append(event)
		tiers.append(tier)

	func pick_up(item_id: String, qty: int, rarity: String, _pos: Vector3) -> Variant:
		finds.append({"item_id": item_id, "qty": qty, "rarity": rarity})
		return answer

	func take_loot(items: Array[Dictionary], _rarity: String, _pos: Vector3) -> void:
		loot_calls += 1
		loot.append_array(items)


var watch := Watch.new()
var passed := 0
var failures := 0
var world: Regions
var vitals: Vitals
var crystals: Crystals
var loot: Loot
var reached := {}                       ## Vector2i -> true


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	world = Regions.new()
	root.add_child(world)
	world.build()
	vitals = Vitals.new()
	root.add_child(vitals)
	crystals = Crystals.new()
	root.add_child(crystals)
	crystals.setup(Layout.get_ground_height, Layout.is_walkable, world.is_blocked)
	loot = Loot.new()
	root.add_child(loot)
	loot.setup(Layout.get_ground_height, Economy)
	await process_frame
	_flood(Vector2(Layout.REGIONS[0].warp_pos.x, Layout.REGIONS[0].warp_pos.z))

	_check_stamina()
	_check_mana()
	_check_health()
	_check_contract()
	_check_places()
	_check_seeds()
	_check_siphon()
	_check_interrupts()
	_check_fragments()
	_check_crystal_sleep()
	_check_chests()
	_check_loot_tables()
	_check_waystone()
	_check_both()
	_check_looks()
	# A frame with everything lit, so every shader is really used.
	await process_frame
	await process_frame

	title("engine")
	print("  vitals ", vitals.get_stats())
	print("  crystals ", crystals.get_stats())
	print("  loot ", loot.get_stats())
	for node: Node in [vitals, crystals, loot, world]:
		node.free()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\n%d checks passed" % passed)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


# Vitals

func _check_stamina() -> void:
	title("stamina")
	vitals.reset()
	var ticks := 0
	var now := {}
	while ticks < 600 and not vitals.exhausted:
		now = vitals.step(TICK, Vector3.ZERO, true, true, false)
		ticks += 1
	near(ticks * TICK, vitals.max_stamina / Vitals.SPRINT_DRAIN, 0.05, "a full sprint lasts as long as it should")
	check(vitals.stamina == 0.0 and now.exhaustion_started and now.exhausted, "it ends in exhaustion at exactly 0")
	now = vitals.step(TICK, Vector3.ZERO, true, true, false)
	check(not now.sprinting_allowed and not now.exhaustion_started, "no sprint while exhausted, announced once")
	var locked := 0.0
	while vitals.exhausted and locked < 20.0:
		now = vitals.step(TICK, Vector3.ZERO, true, true, false)
		locked += TICK
		check_quiet(not now.sprinting_allowed or not vitals.exhausted, "still no sprint")
	check(locked >= Vitals.EXHAUSTION_TIME and vitals.stamina >= Vitals.EXHAUSTION_FLOOR,
		"the lock holds %.1f s, until there is breath for a run" % locked)
	check(now.exhaustion_ended, "its end is announced")
	check(vitals.step(TICK, Vector3.ZERO, true, true, false).sprinting_allowed, "then the wizard can run again")

	var gain := func(moving: bool) -> float:
		vitals.reset()
		vitals.stamina = 20.0
		_tick_vitals(1.0, moving)
		return vitals.stamina - 20.0
	var walking: float = gain.call(true)
	var resting: float = gain.call(false)
	near(walking, Vitals.WALK_REGEN, 0.3, "walking brings some back")
	near(resting, Vitals.REST_REGEN, 0.4, "resting brings more")
	vitals.reset()
	vitals.step(TICK, Vector3.ZERO, false, true, false)
	check(vitals.stamina == vitals.max_stamina, "holding Shift while standing costs nothing")
	check(not vitals.step(TICK, Vector3.ZERO, true, true, true).sprinting_allowed, "no sprint while siphoning")


func _check_mana() -> void:
	title("mana")
	vitals.reset()
	var cast := vitals.try_cast_spell()
	check(cast.ok and cast.spell.id == "arcane_bolt" and vitals.mana == 88.0, "Arcane Bolt costs 12")
	check(vitals.try_cast_spell().reason == "cooldown" and vitals.mana == 88.0, "too soon costs nothing")
	_tick_vitals(0.36)
	check(vitals.try_cast_spell().ok, "ready again after 0.35 s")
	vitals.reset()
	check(vitals.cycle_spell().id == "aether_surge", "the next spell is Aether Surge")
	cast = vitals.try_cast_spell()
	check(cast.ok and vitals.mana == 76.0 and cast.spell.damage == 2, "it costs 24 and hits twice as hard")
	check(vitals.cycle_spell(-1).id == "arcane_bolt", "and back")
	vitals.reset()
	check(vitals.try_cast_shield().ok and vitals.mana == 80.0, "Arcane Aegis costs 20")
	vitals.reset()
	vitals.mana = 11.9
	cast = vitals.try_cast_spell()
	check(not cast.ok and cast.reason == "insufficient_mana" and vitals.mana == 11.9, "below 12 nothing is cast or paid")
	check(vitals.low_mana_flash > 0.0, "and the bar is told to shake")
	check(vitals.try_cast_shield().reason == "insufficient_mana", "nor is there an Aegis")
	vitals.mana = 12.0
	check(vitals.try_cast_spell().ok and vitals.mana == 0.0, "exactly 12 is enough")
	_tick_vitals(Vitals.CALM_TIME - 0.1)
	check(vitals.mana == 0.0, "no mana drifts back in a fight")
	_tick_vitals(10.0)
	check(vitals.mana > 2.0 and vitals.mana < 5.0, "in peace only a trickle does (%.1f in 10 s)" % vitals.mana)
	vitals.mana = 95.0
	near(vitals.restore_mana(30.0), 5.0, 1e-4, "restored mana stops at the brim")


func _check_health() -> void:
	title("health and Aegis")
	vitals.reset()
	var hit := vitals.take_damage(18.0)
	check(not hit.blocked and hit.damage == 18.0 and vitals.health == 82.0, "a blow lands")
	check(vitals.take_damage(18.0).damage == 0.0, "a second at once does not")
	_tick_vitals(Vitals.HIT_GRACE + TICK)
	check(vitals.take_damage(18.0).damage == 18.0, "but a later one does")
	vitals.reset()
	vitals.try_cast_shield()
	_tick_vitals(0.5)
	hit = vitals.take_damage(40.0)
	check(hit.blocked and hit.damage == 0.0 and vitals.health == 100.0, "the Aegis swallows a blow")
	check(vitals.aegis.visible, "and its runes are out")
	check(vitals.try_cast_shield().reason == "cooldown", "it cannot be raised twice")
	_tick_vitals(Vitals.SHIELD_DURATION - 0.5 + 2.0 * TICK)
	check(not vitals.is_shielded() and not vitals.aegis.visible, "it is gone after 3 s")
	check(not vitals.take_damage(40.0).blocked, "and then blows land again")
	near(vitals.heal(500.0), 40.0, 1e-4, "healing stops at the brim")
	_tick_vitals(1.0)
	check(vitals.take_damage(500.0).defeated and vitals.health == 0.0, "health ends at 0")
	check(vitals.try_cast_spell().reason == "defeated" and not vitals.can_sprint(), "the fallen neither cast nor run")
	vitals.reset()
	check(vitals.health == 100.0 and not vitals.is_defeated(), "reset stands the wizard up")


func _tick_vitals(seconds: float, moving := false) -> void:
	for i in roundi(seconds / TICK):
		vitals.step(TICK, Vector3.ZERO, moving, false, false)


# Crystals

func _check_contract() -> void:
	title("contract with the economy")
	for kind: String in Crystals.CRYSTALS:
		var mine: Dictionary = Crystals.CRYSTALS[kind]
		var theirs: Dictionary = Economy.CRYSTAL_TYPES[kind]
		check(mine.name == theirs.name and mine.rarity == theirs.rarity and mine.mana == theirs.mana_total
			and mine.siphon_time == theirs.siphon_time and mine["yield"] == theirs["yield"]
			and mine.item_id == theirs.fragment_item and mine.value == theirs.unit_value
			and mine.color.is_equal_approx(theirs.color), "%s agrees" % kind)
	for rarity in Crystals.RARITIES:
		check_quiet(Crystals.RARITY_COLORS[rarity].is_equal_approx(Economy.RARITIES[rarity].color), "%s colour agrees" % rarity)
	for path: String in ["cozy_vitals", "cozy_crystals", "cozy_loot"]:
		var code := FileAccess.get_file_as_string("res://cozy_lab/scripts/%s.gd" % path)
		check(not code.contains("preload(\"res://cozy_lab/scripts/cozy_economy") and not code.contains("scripts/cozy_inventory"),
			"%s stands without the economy" % path)


func _check_places() -> void:
	title("places")
	# Every candidate for the Astral Heart must hold up, so go on until each was drawn.
	var seen := {}
	for run in SEEDS:
		crystals.spawn_expedition(run)
		for crystal in crystals.crystals:
			if seen.has(crystal.node_id):
				continue
			seen[crystal.node_id] = true
			var at := crystal.at()
			var anchor := _anchor(crystal.node_id)
			var label := "%s at %s" % [crystal.node_id, at.snappedf(0.01)]
			if at.distance_to(anchor) > 0.01:
				label += " (%.2f m from its anchor)" % at.distance_to(anchor)
			var gap := Layout.get_ground_height(at.x, at.y) - crystal.position.y
			var ok: bool = Layout.get_region_at(at.x, at.y).id == crystal.region and Layout.is_walkable(at.x, at.y)
			check(ok and gap >= -0.001 and gap < 0.3, label + " stands on its pocket's ground")
			check(_is_near_reach(at, Crystals.REACH - 0.6), "  and can be reached")
			if not _is_seat(crystal.node_id):
				check(not world.is_blocked(at.x, at.y, 0.3), "  and is not inside anything")
	check(seen.size() == Crystals.SLOTS.size() + Crystals.ASTRAL_SPOTS.size(), "all %d spots were seen" % seen.size())


func _check_seeds() -> void:
	title("seeds")
	var hearts := {}
	var changed := 0
	var free_slots := 0
	var wrong_before := failures
	for run in SEEDS:
		crystals.spawn_expedition(run)
		var stats := crystals.get_stats()
		check_quiet(stats.crystals >= 10 and stats.crystals <= 12, "seed %d has %d crystals" % [run, stats.crystals])
		check_quiet(stats.by_rarity.size() == 5, "seed %d has all five rarities" % run)
		check_quiet(stats.by_rarity.get("legendary", 0) == 1, "seed %d has one Astral Heart" % run)
		check_quiet(stats.by_region.size() == 4, "seed %d fills every pocket" % run)
		for region: String in GUARANTEED:
			check_quiet(crystals.crystals.any(func(c: Crystals.Crystal) -> bool:
				return c.region == region and c.rarity == GUARANTEED[region]), "seed %d: %s in %s" % [run, GUARANTEED[region], region])
		for crystal in crystals.crystals:
			check_quiet(crystal.fragments >= crystal.spec["yield"][0] and crystal.fragments <= crystal.spec["yield"][1], "yield of %s" % crystal.node_id)
			if crystal.kind == "astral_heart":
				hearts[crystal.node_id] = hearts.get(crystal.node_id, 0) + 1
			for slot in Crystals.SLOTS:
				if slot.id == crystal.node_id:
					check_quiet(not slot.sure or slot.kind == crystal.kind, "%s keeps its kind" % slot.id)
					free_slots += int(not slot.sure)
					changed += int(slot.kind != crystal.kind)
	check(failures == wrong_before, "%d seeds: five rarities in four pockets each time" % SEEDS)
	check(hearts.size() == 3, "the Astral Heart moves about %s" % hearts)
	var share := float(changed) / free_slots
	check(share > 0.12 and share < 0.28, "%d%% of the open slots vary" % roundi(share * 100.0))
	crystals.spawn_expedition(7)
	var first := _census()
	crystals.spawn_expedition(8)
	check(_census() != first, "another seed is another run")
	crystals.spawn_expedition(7)
	check(_census() == first, "the same seed is the same run")


func _census() -> String:
	return str(crystals.crystals.map(func(c: Crystals.Crystal) -> Array: return [c.node_id, c.kind, c.fragments, c.position]))


func _check_siphon() -> void:
	title("siphon")
	for kind: String in Crystals.CRYSTALS:
		var spec: Dictionary = Crystals.CRYSTALS[kind]
		crystals.spawn_expedition(3)
		vitals.reset()
		vitals.mana = 0.0
		var crystal := _first(kind)
		var hands := _beside(crystal)
		var ear := Ear.new()
		var prompt := crystals.get_nearest_prompt(hands)
		check(prompt.kind == "crystal" and prompt.node_id == crystal.node_id and prompt.title == spec.name
			and prompt.rarity == spec.rarity and prompt.action == "Hold F — Siphon" and prompt.progress == 0.0
			and prompt.mana_left == spec.mana and prompt.color == spec.color, "%s offers itself" % kind)
		var ticks := 0
		var beamed := 0
		var glow_before := 0.0
		var now := {}
		var glows: Array[float] = []
		var shook := false
		var gained := 0.0
		while not crystal.spent and ticks < 600:
			now = _siphon(hands, ear)
			ticks += 1
			gained += now.mana_gained
			beamed += int(crystals.beam.visible)
			glows.append(crystal.glow)
			shook = shook or crystal.shards.position.length() > 0.001
			glow_before = crystal.glow if not crystal.spent else glow_before
		near(ticks * TICK, spec.siphon_time, 2.0 * TICK, "  drained in %.1f s" % spec.siphon_time)
		near(vitals.mana, spec.mana, 0.01, "  from empty it gave all its %d mana" % spec.mana)
		near(gained, vitals.mana, 0.01, "  and reported as much")
		check(beamed >= ticks - 1 and not crystals.beam.visible, "  the beam shone throughout and then went out")
		check(glows[0] > 0.9 and glow_before < 0.3 and shook, "  it dimmed from %.2f to %.2f and trembled" % [glows[0], glow_before])
		check(ear.events == ["siphon_start", "crack", "crack", "crack", "shatter"], "  %s" % [ear.events])
		check(ear.tiers.all(func(t: String) -> bool: return t == spec.rarity), "  each under its rarity")
		check(now.shattered and not now.is_siphoning, "  it says so once")
		check(crystals.bursts.size() == 1 and crystals.bursts[0].sparks.size() == 14, "  14 sparks")
		check(crystals.drops.size() == crystal.fragments, "  %d fragments" % crystal.fragments)
		_idle(0.5)
		check(not crystal.shards.visible and crystal.stump.visible and crystal.glow < 0.05, "  a dark stump stays")
		check(crystals.get_nearest_prompt(crystal.position).get("node_id", "") != crystal.node_id, "  with nothing more to offer")
		_idle(1.0)
		check(crystals.bursts.is_empty(), "  and the sparks are swept up")

	# At the brim it still works: the crystal gives itself up for the fragments alone.
	crystals.spawn_expedition(3)
	vitals.reset()
	var full := _first("voidglass")
	var ear := Ear.new()
	for i in roundi(full.spec.siphon_time / TICK) + 2:
		_siphon(_beside(full), ear)
	check(full.spent and vitals.mana == 100.0 and crystals.drops.size() == full.fragments, "a full wizard can siphon too")


func _check_interrupts() -> void:
	title("interruptions")
	crystals.spawn_expedition(3)
	vitals.reset()
	vitals.mana = 0.0
	var crystal := _first("aetherite")
	var hands := _beside(crystal)
	var ear := Ear.new()
	for i in 60:
		_siphon(hands, ear)
	var kept := crystal.progress
	check(kept > 0.25 and crystals.beam.visible and crystals.beam.motes.size() == 8, "under way, eight motes in the stream")
	check(crystals.get_nearest_prompt(hands).active, "the prompt knows it is under way")
	var now := crystals.step(TICK, hands, hands + Vector3.UP, false, false, vitals, ear.hear, ear.pick_up)
	check(not now.is_siphoning and not crystals.beam.visible, "letting go of F ends it")
	_idle(1.0)
	check(crystal.progress == kept and crystal.shards.position == Vector3.ZERO, "what was drained stays drained")
	near(crystals.get_nearest_prompt(hands).mana_left, crystal.spec.mana * (1.0 - kept), 1e-4, "and the prompt says what is left")
	check(_siphon(hands, ear).is_siphoning and crystal.progress > kept, "it goes on from there")
	kept = crystal.progress
	check(not _siphon(FAR_AWAY, ear).is_siphoning and crystal.progress == kept, "walking off ends it")
	_siphon(hands, ear)
	kept = crystal.progress
	now = crystals.step(TICK, hands, hands + Vector3.UP, true, true, vitals, ear.hear, ear.pick_up)
	check(not now.is_siphoning and crystal.progress == kept, "a blow ends it")
	check(not _siphon(hands, ear).is_siphoning, "F must be let go of before it starts anew")
	_idle(TICK)
	check(_siphon(hands, ear).is_siphoning, "and then it does")
	while not crystal.spent:
		_siphon(hands, ear)
	near(vitals.mana, crystal.spec.mana, 0.01, "no mana was lost or won by it")
	check(ear.events.count("crack") == 3 and ear.events.count("shatter") == 1, "nor any crack heard twice")
	check(crystals.crystals.filter(func(c: Crystals.Crystal) -> bool: return c.progress > 0.0).size() == 1, "no other crystal was touched")
	check(crystals.step(TICK, hands, hands, true, false).is_siphoning == false, "it runs without vitals or callbacks")


func _check_fragments() -> void:
	title("fragments")
	crystals.spawn_expedition(5)
	vitals.reset()
	var crystal := _first("miststone")
	var ear := Ear.new()
	_drain_all(crystal, ear)
	_idle(1.0)
	var wrong: Array[String] = []
	for drop in crystals.drops:
		var at := Vector2(drop.position.x, drop.position.z)
		if absf(drop.position.y - Layout.get_ground_height(at.x, at.y)) > 0.02 or world.is_blocked(at.x, at.y, 0.15):
			wrong.append("at %s" % drop.position)
		if at.distance_to(crystal.at()) > 1.4 or not _is_near_reach(at, Crystals.COLLECT_REACH - 0.4):
			wrong.append("out of reach at %s" % drop.position)
	check_none(wrong, "%d lie on open ground around the stump" % crystals.drops.size())
	var heights := {}
	for i in 90:
		_idle(TICK)
		heights[snappedf(crystals.drops[0].gem.position.y, 0.01)] = true
	check(heights.size() > 8, "they bob")
	check(ear.finds.is_empty(), "nobody near, nobody takes them")
	var there := crystals.drops.size()
	var middle := crystals.drops[0].position
	ear.answer = false
	for i in 60:
		crystals.step(TICK, middle, middle, false, false, vitals, ear.hear, ear.pick_up)
	var refused := ear.finds.size()
	check(crystals.drops.size() == there and refused >= 1, "a full satchel leaves them lying")
	check(ear.events.count("full") == refused and refused <= there, "and says so once each, not every tick")
	_idle(TICK)
	ear.answer = null
	for spot: Vector3 in crystals.drops.map(func(d: Crystals.FragmentDrop) -> Vector3: return d.position):
		crystals.step(TICK, spot, middle, false, false, vitals, ear.hear, ear.pick_up)
	check(crystals.drops.is_empty() and ear.events.count("pickup") == there, "with room again all are taken")
	check(ear.finds.all(func(f: Dictionary) -> bool: return f.item_id == "frag_miststone" and f.rarity == "common" and f.qty == 1),
		"each by its name and rarity")

	# With the real satchel: it takes what it can carry and leaves the rest.
	var bag := Inventory.new()
	bag.add_item("frag_astral_heart", 8)
	var before := bag.total_item_count()
	var drop := crystals.spawn_drop("frag_voidglass", 3, "epic", middle)
	var stow := func(item_id: String, qty: int, _rarity: String, _pos: Vector3) -> int:
		return qty - int(bag.add_item(item_id, qty).leftover)
	for i in 60:
		crystals.step(TICK, drop.position, middle, false, false, vitals, ear.hear, stow)
	check(is_instance_valid(drop) and drop.qty == 3, "what was thrown away is not picked straight up again")
	_idle(TICK)
	crystals.step(TICK, drop.position, middle, false, false, vitals, ear.hear, stow)
	var taken := bag.total_item_count() - before
	check(taken > 0 and taken < 3 and drop.qty == 3 - taken, "the satchel took %d and %d stayed" % [taken, 3 - taken])
	var relic := crystals.spawn_drop("moonbone_idol", 1, "epic", middle, 240)
	check(relic.rarity == "epic" and relic.value == 240, "relics can lie about as well")


func _check_crystal_sleep() -> void:
	title("sleeping pockets")
	crystals.spawn_expedition(3)
	crystals.set_active_regions([&"sanctuary"])
	var near_one := _first("miststone")
	var far_one := _first("verdant_shard")
	check(near_one.visible and near_one.awake, "the wizard's own pocket is awake")
	check(not far_one.visible and crystals.get_nearest_prompt(_beside(far_one)).is_empty(), "the others are neither seen nor offered")
	check(not _siphon(_beside(far_one), Ear.new()).is_siphoning, "nor siphoned")
	crystals.spawn_expedition(4)
	check(crystals.crystals.all(func(c: Crystals.Crystal) -> bool: return c.visible == (c.region == "sanctuary")), "a new run minds it")
	crystals.set_active_regions(EVERYWHERE)
	check(crystals.crystals.all(func(c: Crystals.Crystal) -> bool: return c.visible), "all wake again")


# Loot

func _check_chests() -> void:
	title("chests")
	loot.spawn_expedition(11)
	check(loot.chests.size() == 4, "four chests")
	for chest in loot.chests:
		var at := Vector2(chest.position.x, chest.position.z)
		var ear := Ear.new()
		var prompt := loot.get_nearest_prompt(chest.position)
		check(prompt.kind == "chest" and prompt.node_id == chest.chest_id and prompt.action == "Hold F — Open Chest", "%s offers itself" % chest.chest_id)
		var gap := Layout.get_ground_height(at.x, at.y) - chest.position.y
		check(gap >= -0.001 and gap < 0.25 and Layout.get_region_at(at.x, at.y).id == chest.region, "  on the ground of its pocket")
		check(_is_near_reach(at, Loot.CHEST_REACH - 0.6), "  within arm's reach")
		near(chest.lid_angle(), 18.0, 0.01, "  its lid ajar")
		var lid := chest.lid.get_child(0) as MeshInstance3D
		var shut := lid.mesh.get_aabb()
		var box := (chest.find_child("ChestBody", true, false) as MeshInstance3D).mesh.get_aabb()
		check(shut.position.y > -0.12 and shut.size.x > 0.8 and shut.size.z > 0.5 and box.end.y < 0.6 and box.size.x > 0.8,
			"  lid and box are two whole parts")

		# Let go too early, then in earnest.
		for i in 30:
			loot.step(TICK, chest.position, true, false, [], ear.hear, ear.take_loot)
		loot.step(TICK, chest.position, false, false, [], ear.hear, ear.take_loot)
		check(not chest.looted and chest.hold == 0.0 and ear.events.is_empty(), "  half a second is not enough")
		var ticks := 0
		var now := {}
		while not chest.looted and ticks < 120:
			now = loot.step(TICK, chest.position, true, false, [], ear.hear, ear.take_loot)
			ticks += 1
		near(ticks * TICK, 0.65, 2.0 * TICK, "  0.65 s is")
		check(now.opened == chest.chest_id and ear.events == ["chest_open"], "  it creaks open")
		var angles: Array[float] = [chest.lid_angle()]
		var swing := 0
		while not chest.is_open() and swing < 120:
			loot.step(TICK, chest.position, true, false, [], ear.hear, ear.take_loot)
			angles.append(chest.lid_angle())
			swing += 1
		var rises := true
		for i in angles.size() - 1:
			rises = rises and angles[i + 1] > angles[i]
		near(chest.lid_angle(), 85.0, 0.01, "  the lid swings to 85 degrees")
		near((swing + 1) * TICK, 0.55, 2.0 * TICK, "  in 0.55 s")
		check(rises, "  without a hitch")
		check(ear.events == ["chest_open", "discover"] and ear.loot_calls == 1 and ear.tiers[1] == chest.rarity, "  the find is announced once")
		check(ear.loot.size() >= 2 and ear.loot == chest.items, "  %s" % [ear.loot.map(func(i: Dictionary) -> String: return "%d %s" % [i.qty, i.item_id])])
		check(loot.bursts.size() == 1 and loot.bursts[0].rising and loot.bursts[0].color == Crystals.RARITY_COLORS[chest.rarity],
			"  sparks rise in the colour of %s" % chest.rarity)
		var low := _burst_height(loot.bursts[0])
		for i in 20:
			loot.step(TICK, chest.position, true, false, [], ear.hear, ear.take_loot)
		check(_burst_height(loot.bursts[0]) > low + 0.2, "  higher and higher")
		for i in 180:
			loot.step(TICK, chest.position, i % 60 > 5, false, [], ear.hear, ear.take_loot)
		check(ear.loot_calls == 1 and ear.events.size() == 2 and loot.get_nearest_prompt(chest.position).is_empty(), "  and it cannot be looted again")
		check(chest.ink.albedo_color == Loot.SPENT_GLOW and loot.bursts.is_empty(), "  its light is out")
	check(loot.get_stats().looted == 4, "all four looted")

	loot.spawn_expedition(11)
	var chest := loot.chests[0]
	loot.step(TICK, chest.position, true, false)
	loot.step(TICK, chest.position, true, true)
	check(chest.hold == 0.0 and not loot.step(TICK, chest.position, true, false).is_opening, "a blow breaks it off")
	loot.set_active_regions(["sanctuary"])
	check(not chest.visible and loot.get_nearest_prompt(chest.position).is_empty(), "chests of sleeping pockets sleep")
	loot.set_active_regions(EVERYWHERE)
	# Opened, then left by a warp before the lid is up.
	loot.step(TICK, chest.position, false, false)
	for i in 41:
		loot.step(TICK, chest.position, true, false)
	loot.set_active_regions(["sanctuary"])
	var ear := Ear.new()
	for i in 60:
		loot.step(TICK, FAR_AWAY, false, false, [], ear.hear, ear.take_loot)
	check(chest.looted and ear.loot_calls == 1, "warping off mid-swing loses nothing")
	loot.set_active_regions(EVERYWHERE)


func _burst_height(burst: Crystals.Burst) -> float:
	var sum := 0.0
	for spark in burst.sparks:
		sum += spark.position.y / burst.sparks.size()
	return sum


func _check_loot_tables() -> void:
	title("what chests hold")
	var worth := {}
	var best := {}
	for run in SEEDS * 3:
		loot.spawn_expedition(run)
		for chest in loot.chests:
			check_quiet(not chest.items.is_empty() and Crystals.RARITIES.has(chest.rarity), "%s of seed %d" % [chest.chest_id, run])
			for item in chest.items:
				var known := Economy.get_item(item.item_id)
				check_quiet(item.size() == 4 and item.qty > 0 and known.get("rarity") == item.rarity and known.get("value") == item.value, "find %s" % item)
				worth[chest.region] = worth.get(chest.region, 0) + item.value * item.qty
			best.get_or_add(chest.region, {})[chest.rarity] = true
	for region: String in worth:
		note("%s: %d g on average" % [region, worth[region] / (SEEDS * 3)])
	check(worth.sanctuary < worth.waystone_cove and worth.waystone_cove < worth.root_hollow and worth.root_hollow < worth.citadel, "danger pays")
	check(best.citadel.has("epic") and best.citadel.has("legendary"), "the citadel holds the best")
	loot.spawn_expedition(2)
	var first := str(loot.chests.map(func(c: Loot.Chest) -> Array: return c.items))
	loot.spawn_expedition(3)
	check(str(loot.chests.map(func(c: Loot.Chest) -> Array: return c.items)) != first, "another seed, other finds")
	loot.spawn_expedition(2)
	check(str(loot.chests.map(func(c: Loot.Chest) -> Array: return c.items)) == first, "the same seed, the same finds")

	var alone := Loot.new()
	root.add_child(alone)
	alone.setup(Layout.get_ground_height)
	for run in SEEDS:
		alone.spawn_expedition(run)
		for chest in alone.chests:
			check_quiet(chest.items.size() == 2 and chest.items.all(func(i: Dictionary) -> bool:
				return Economy.get_item(i.item_id).get("value") == i.value and i.qty > 0), "plain loot of %s" % chest.chest_id)
	check(alone.chests.size() == 4, "without an economy there are fragments")
	alone.free()


func _check_waystone() -> void:
	title("waystone")
	loot.spawn_expedition(1)
	var here := loot.waystone_pos + Vector3(1.2, 0, -1.2)
	check(_is_near_reach(Vector2(here.x, here.z), 1.0), "the gateway can be reached")
	var prompt := loot.get_nearest_prompt(here)
	check(prompt.kind == "waystone" and prompt.action == "Hold F — Channel Extraction (5.0s)" and prompt.progress == 0.0, "it offers a way out")
	check(loot.get_nearest_prompt(loot.waystone_pos + Vector3(3.5, 0, 0)).is_empty(), "but not beyond 3.4 m")
	var heard := {"started": 0, "broken": 0, "done": 0}
	loot.extraction_started.connect(func() -> void: heard.started += 1)
	loot.extraction_interrupted.connect(func(_p: float) -> void: heard.broken += 1)
	loot.extraction_completed.connect(func() -> void: heard.done += 1)

	var now := {}
	for i in 120:
		now = loot.step(TICK, here, true, false)
	near(now.extraction_progress, 0.4, 0.01, "2 s is two fifths of the way")
	check(now.is_channeling and not now.threat_nearby and not now.extracted, "nothing near, not yet gone")
	check(loot._ritual.all(func(r: MeshInstance3D) -> bool: return r.visible), "rings turn around wizard and gateway")
	near(loot._ritual[0].position.x, here.x, 0.001, "one pair follows the wizard")
	near(loot._ritual[2].position.x, loot.waystone_pos.x, 0.001, "the other stays with the stone")
	now = loot.step(TICK, here, false, false)
	check(not now.is_channeling and now.extraction_progress == 0.0 and heard.broken == 1, "letting go of F breaks it off")
	for i in 60:
		now = loot.step(TICK, here, true, false)
	now = loot.step(TICK, here, true, true)
	check(not now.is_channeling and heard.broken == 2, "so does a blow")
	check(not loot.step(TICK, here, true, false).is_channeling, "and F must be let go of")
	loot.step(TICK, here, false, false)
	loot.step(TICK, here, true, false)
	check(not loot.step(TICK, here + Vector3(6, 0, 0), true, false).is_channeling and heard.broken == 3, "walking off does as well")
	for i in 60:
		loot.step(TICK, FAR_AWAY, false, false)
	check(loot._ritual.all(func(r: MeshInstance3D) -> bool: return not r.visible), "and the rings fade")

	check(loot.step(TICK, here, false, false, [here + Vector3(11.9, 0, 0)]).threat_nearby, "something 11.9 m off is a threat")
	check(not loot.step(TICK, here, false, false, [here + Vector3(12.1, 0, 0)]).threat_nearby, "at 12.1 m it is not")
	var creatures := Creatures.new()
	root.add_child(creatures)
	creatures.setup(Layout.get_ground_height, Layout.is_walkable, world.is_blocked)
	creatures.set_active_regions(EVERYWHERE)
	var foe := creatures.creatures[0]
	check(loot.step(TICK, foe.position, false, false, creatures.creatures).threat_nearby, "real creatures count")
	creatures.set_active_regions([])
	check(not loot.step(TICK, foe.position, false, false, creatures.creatures).threat_nearby, "sleeping ones do not")
	creatures.free()

	var ticks := 0
	now = {"extracted": false}
	while not now.extracted and ticks < 600:
		now = loot.step(TICK, here, true, false)
		ticks += 1
	near(ticks * TICK, 5.0, 2.0 * TICK, "the whole ritual takes 5 s")
	check(now.extraction_completed and now.extraction_progress == 1.0 and heard.done == 1, "and the wizard is gone")
	var again := false
	for i in 400:
		again = again or loot.step(TICK, here, i % 330 > 3, false).extracted
	check(not again and heard.done == 1 and loot.get_nearest_prompt(here).is_empty(), "once only")
	loot.spawn_expedition(2)
	check(not loot.is_extracted and loot.get_nearest_prompt(here).kind == "waystone", "the next run has its way out again")
	loot.set_active_regions(["citadel"])
	check(loot.get_nearest_prompt(here).is_empty() and not loot.step(TICK, here, true, false).is_channeling, "with the cove asleep it is quiet")
	loot.set_active_regions(EVERYWHERE)


## Both systems on one key, the way the game will do it: the nearer prompt gets the hand.
func _check_both() -> void:
	title("a whole run")
	var bag := Inventory.new(3)
	crystals.spawn_expedition(21)
	loot.spawn_expedition(21)
	vitals.reset()
	vitals.mana = 0.0
	var ear := Ear.new()
	var stow := func(item_id: String, qty: int, _rarity: String, _pos: Vector3) -> int:
		return qty - int(bag.add_item(item_id, qty).leftover)
	var stow_loot := func(items: Array[Dictionary], _rarity: String, pos: Vector3) -> void:
		for item in items:
			var left: int = bag.add_item(item.item_id, item.qty).leftover
			if left > 0:
				crystals.spawn_drop(item.item_id, left, item.rarity, pos, item.value)
	var stops: Array[Vector3] = []
	for crystal in crystals.crystals:
		stops.append(crystal.position)
	for chest in loot.chests:
		stops.append(chest.position)
	stops.append(loot.waystone_pos)
	var out := false
	var clashes := 0
	for stop in stops:
		for i in 420:
			# F is let go of now and then, as after anything that ends.
			var hold := i % 400 > 2
			var gem := crystals.get_nearest_prompt(stop)
			var box := loot.get_nearest_prompt(stop)
			var for_loot: bool = not box.is_empty() and (gem.is_empty() or box.active or not gem.active and box.distance < gem.distance)
			var a := crystals.step(TICK, stop, stop + Vector3.UP * 1.2, hold and not for_loot, false, vitals, ear.hear, stow)
			var b := loot.step(TICK, stop, hold and for_loot, false, [], ear.hear, stow_loot)
			clashes += int(a.is_siphoning and (b.is_opening or b.is_channeling))
			out = out or b.extracted
	check(clashes == 0, "one hand, one thing at a time")
	check(crystals.get_stats().live == 0 and loot.get_stats().looted == 4, "every crystal and chest was emptied")
	check(vitals.mana == 100.0, "with mana to spare")
	check(out, "and the wizard got out")
	note("satchel worth %d g, %d left lying" % [bag.total_value(), crystals.drops.size()])


# Looks

func _check_looks() -> void:
	title("looks")
	crystals.spawn_expedition(3)
	loot.spawn_expedition(3)
	vitals.reset()
	var ear := Ear.new()
	var crystal := _first("astral_heart")
	vitals.try_cast_shield()
	_tick_vitals(0.5)
	for i in 60:
		_siphon(_beside(crystal), ear)
		loot.step(TICK, loot.waystone_pos, true, false)
	for system: Node in [vitals, crystals, loot]:
		check(system.find_children("*", "Light3D", true, false).is_empty(), "%s has no lights" % system.name)
		check(system.position == Vector3.ZERO, "  and stays at the origin")
	var shades := crystals.beam.find_children("*", "GeometryInstance3D", true, false) + vitals.find_children("*", "GeometryInstance3D", true, false)
	shades.append_array(loot._ritual)
	check(shades.all(func(n: GeometryInstance3D) -> bool: return n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF), "beam, runes and rings cast no shadow")
	var staff := _beside(crystal) + Vector3.UP
	var box := crystals.beam.ribbon.custom_aabb
	check(box.has_point(crystal.peak()) and box.has_point(staff), "the beam's bounds hold both its ends")
	check(crystals.beam.motes.all(func(m: MeshInstance3D) -> bool: return box.has_point(m.position)), "and all its motes")

	for kind: String in Crystals.SHAPES:
		for broken: bool in [false, true]:
			var mesh := Crystals._formation(kind, broken)
			var size := mesh.get_aabb().size
			check_quiet(_faces_out(mesh), "%s has its faces outward" % kind)
			check_quiet(size.y < (0.75 if broken else 2.2) and size.y > 0.15, "%s stands %.2f high" % [kind, size.y])
	check(_faces_out(Crystals._formation("gem", false)), "every shard's faces look outward")
	for system: Node in [vitals, crystals, loot]:
		system.set_reveal(1.0)
	var changed := crystals.crystals.all(func(c: Crystals.Crystal) -> bool: return c.ink.get_shader_parameter("reveal") == 1.0)
	check(changed and loot._ritual[0].material_override.get_shader_parameter("reveal") == 1.0, "the circuit shows through everything")
	crystals.spawn_expedition(3)
	check(crystals.crystals[0].ink.get_shader_parameter("reveal") == 1.0, "in a new run as well")
	for system: Node in [vitals, crystals, loot]:
		system.set_reveal(0.0)
	check(loot.chests[0].ink.albedo_color == Crystals.RARITY_COLORS[loot.chests[0].rarity], "and goes again")


## The volume inside clockwise faces comes out positive, and normals agree with them.
func _faces_out(mesh: ArrayMesh) -> bool:
	var arrays := mesh.surface_get_arrays(0)
	var pts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var middle := mesh.get_aabb().get_center()
	var volume := 0.0
	for i in range(0, pts.size(), 3):
		var n := (pts[i + 2] - pts[i]).cross(pts[i + 1] - pts[i])
		volume += n.dot(pts[i] - middle) / 6.0
		if n.length() > 1e-7 and n.dot(normals[i]) <= 0.0:
			return false
	return volume > 0.0


# Helpers

func _first(kind: String) -> Crystals.Crystal:
	for crystal in crystals.crystals:
		if crystal.kind == kind:
			return crystal
	return null


## A spot to siphon from where no other crystal is nearer.
func _beside(crystal: Crystals.Crystal) -> Vector3:
	return crystal.position + Vector3(0.0, 0.0, 1.9)


func _siphon(from: Vector3, ear: Ear) -> Dictionary:
	return crystals.step(TICK, from, from + Vector3.UP, true, false, vitals, ear.hear, ear.pick_up)


func _drain_all(crystal: Crystals.Crystal, ear: Ear) -> void:
	while not crystal.spent:
		_siphon(_beside(crystal), ear)


## Time passes with the wizard elsewhere.
func _idle(seconds: float) -> void:
	for i in maxi(1, roundi(seconds / TICK)):
		crystals.step(TICK, FAR_AWAY, FAR_AWAY, false, false)


func _anchor(id: String) -> Vector2:
	for slot: Dictionary in Crystals.SLOTS + Crystals.ASTRAL_SPOTS:
		if slot.id == id:
			return slot.at
	return Vector2(INF, INF)


func _is_seat(id: String) -> bool:
	return Crystals.SLOTS.any(func(s: Dictionary) -> bool: return s.id == id and s.seat)


## All the ground a wizard can walk to from `start`.
func _flood(start: Vector2) -> void:
	var first := Vector2i((start / PACE).round())
	reached[first] = true
	var queue: Array[Vector2i] = [first]
	while not queue.is_empty():
		var cell: Vector2i = queue.pop_back()
		var y := Layout.get_ground_height(cell.x * PACE, cell.y * PACE)
		for way: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var next := cell + way
			var at := Vector2(next) * PACE
			if reached.has(next) or not Layout.is_walkable(at.x, at.y) or world.is_blocked(at.x, at.y, BODY):
				continue
			if absf(Layout.get_ground_height(at.x, at.y) - y) > STEP_UP:
				continue
			reached[next] = true
			queue.append(next)


func _is_near_reach(at: Vector2, within: float) -> bool:
	var span := ceili(within / PACE)
	var middle := Vector2i((at / PACE).round())
	for j in range(-span, span + 1):
		for i in range(-span, span + 1):
			var cell := middle + Vector2i(i, j)
			if reached.has(cell) and (Vector2(cell) * PACE).distance_to(at) <= within:
				return true
	return false


# Notes

func title(text: String) -> void:
	print("\n", text)


func note(text: String) -> void:
	print("  ..  ", text)


func check(ok: bool, text: String) -> void:
	print("  ok  " if ok else "FAIL  ", text)
	passed += int(ok)
	failures += int(not ok)


func near(value: float, wanted: float, slack: float, text: String) -> void:
	check(absf(value - wanted) <= slack, text if absf(value - wanted) <= slack else "%s: %.4f, not %.4f" % [text, value, wanted])


## For checks made many times over: only a failure is worth a line.
func check_quiet(ok: bool, text: String) -> void:
	if not ok:
		check(false, text)


func check_none(wrong: Array[String], text: String) -> void:
	check(wrong.is_empty(), text)
	for line in wrong.slice(0, 25):
		print("        ", line)
