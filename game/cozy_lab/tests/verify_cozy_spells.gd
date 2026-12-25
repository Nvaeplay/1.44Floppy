extends SceneTree
## Headless check of the wider magic: what a staff's focus does to mana and costs, which spells
## are known and how each cools down, the potion's and the charm's gifts, where a blink may and
## may not end, on bare ground and in the real land and castle, whom a snare and a nova are
## said to touch, the forbidden scrolls, and the glow of it all.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_spells.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Regions := preload("res://cozy_lab/scripts/cozy_regions.gd")
const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Spells := preload("res://cozy_lab/scripts/cozy_spells.gd")

const TIME_LIMIT := 180.0
const TICK := 1.0 / 60.0
const AROUND := 16                      ## directions tried from every spot

const NEW_SPELLS: Array[String] = ["phase_blink", "aether_snare", "starlight_nova"]
const COSTS := {"arcane_bolt": 12.0, "aether_surge": 24.0, "arcane_aegis": 20.0,
	"phase_blink": 16.0, "aether_snare": 18.0, "starlight_nova": 28.0}
const COOLDOWNS := {"phase_blink": 3.0, "aether_snare": 4.0, "starlight_nova": 5.0}
## By focus tier: mana, cost, siphon speed.
const FOCUSES: Array[Array] = [[100.0, 1.0, 1.0], [115.0, 1.0, 1.15], [130.0, 0.88, 1.15], [150.0, 0.82, 1.25]]


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


var watch := Watch.new()
var passed := 0
var failures := 0
var vitals: Vitals
var spells: Spells
var world: Regions
var castle: Castle
var snares: Array[Array] = []
var novas: Array[Array] = []
var reveals: Array[Array] = []
var wards: Array[float] = []


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	vitals = Vitals.new()
	root.add_child(vitals)
	spells = Spells.new()
	root.add_child(spells)
	await process_frame

	_check_focus()
	_check_known()
	_check_costs()
	_check_cooldowns()
	_check_stamina_buff()
	_check_aegis_buff()
	_check_vitals_stats()

	_check_blink_plain()
	_check_blink_walls()
	_check_blink_cliffs()
	_check_blink_floors()
	_check_snare()
	_check_nova()
	_check_scrolls()
	_check_glow()
	_check_looks()
	# A frame with everything lit, so every shader is really used.
	_cast_all()
	await process_frame
	await process_frame

	world = Regions.new()
	root.add_child(world)
	world.build()
	castle = Castle.new()
	root.add_child(castle)
	castle.setup()
	await process_frame
	_check_land()
	_check_castle()
	_check_castle_snare()

	title("engine")
	print("  spells ", spells.get_stats())
	for node: Node in [vitals, spells, world, castle]:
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

func _fresh(tier := 0, known: Array = NEW_SPELLS) -> void:
	vitals.set_staff_focus_tier(tier)
	vitals.set_unlocked_spells(known)
	vitals.active_spell = 0
	vitals.reset()


func _tick(seconds: float, moving := false, sprint := false) -> void:
	for i in roundi(seconds / TICK):
		vitals.step(TICK, Vector3.ZERO, moving, sprint, false)


func _check_focus() -> void:
	title("staff focus")
	check(vitals.staff_focus_tier == 0 and vitals.max_mana == 100.0 and vitals.siphon_speed_mult == 1.0, "a new staff holds no crystal")
	for tier in FOCUSES.size():
		_fresh(tier)
		var focus := FOCUSES[tier]
		check(vitals.staff_focus_tier == tier and vitals.max_mana == focus[0] and vitals.spell_cost_mult == focus[1]
			and vitals.siphon_speed_mult == focus[2], "tier %d: %d mana, costs x%.2f, siphon x%.2f" % [tier, focus[0], focus[1], focus[2]])
		check(vitals.mana == focus[0], "  and a run starts full")
		for id: String in COSTS:
			check_quiet(is_equal_approx(vitals.get_spell_cost(id), COSTS[id] * focus[1]), "cost of %s at tier %d" % [id, tier])
			vitals.reset()
			var cast := vitals.try_cast_named_spell(id)
			check_quiet(cast.ok and is_equal_approx(vitals.mana, focus[0] - COSTS[id] * focus[1]), "%s paid at tier %d" % [id, tier])
	check(Vitals.SPELLS[0].cost == 12.0 and Vitals.SPELLS[1].cost == 24.0, "the list of spells itself is left alone")

	_fresh()
	vitals.set_staff_focus_tier(3)
	check(vitals.mana == 150.0, "a full pool stays full as it grows")
	vitals.mana = 140.0
	vitals.set_staff_focus_tier(1)
	check(vitals.mana == 115.0, "and never holds more than it can")
	vitals.mana = 40.0
	vitals.set_staff_focus_tier(3)
	check(vitals.mana == 40.0, "a half empty one is not topped up")
	near(vitals.restore_mana(500.0), 110.0, 1e-4, "but there is room up to 150")
	vitals.set_staff_focus_tier(99)
	var high := vitals.staff_focus_tier
	vitals.set_staff_focus_tier(-4)
	check(high == 3 and vitals.staff_focus_tier == 0, "tiers beyond the four are held to them")
	vitals.set_staff_focus_tier(2)
	vitals.reset()
	check(vitals.staff_focus_tier == 2 and vitals.max_mana == 130.0, "a new run keeps the crystal")


func _check_known() -> void:
	title("spells known")
	_fresh(0, [])
	for id: String in Vitals.STARTER_SPELLS:
		check(vitals.is_spell_unlocked(id), "%s is never forgotten" % id)
	for id in NEW_SPELLS:
		var before := vitals.mana
		var cast := vitals.try_cast_named_spell(id)
		check(not vitals.is_spell_unlocked(id) and not cast.ok and cast.reason == "locked" and vitals.mana == before,
			"%s must be learnt first" % id)
	check(vitals.cycle_spell().id == "aether_surge" and vitals.cycle_spell().id == "arcane_bolt", "the wheel turns past the unknown")

	vitals.set_unlocked_spells(["aether_snare", "fireball", "aether_snare"])
	var learnt: Array[String] = ["arcane_bolt", "aether_surge", "aether_snare", "arcane_aegis"]
	check(vitals.unlocked_spells == learnt, "one is learnt, once, and nonsense is not")
	check(_wheel(1) == ["aether_surge", "aether_snare", "arcane_bolt"], "it joins the wheel")
	check(_wheel(-1) == ["aether_snare", "aether_surge", "arcane_bolt"], "which turns back as well")
	vitals.cycle_spell(-1)
	vitals.set_unlocked_spells([])
	check(vitals.get_active_spell().id == "arcane_bolt", "a readied spell that is lost gives way to the bolt")
	_fresh()
	check(_wheel(1) == ["aether_surge", "phase_blink", "aether_snare", "starlight_nova", "arcane_bolt"], "with all learnt the wheel has five")
	check(vitals.cycle_spell(2).id == "phase_blink", "two notches at once are two spells")
	vitals.reset()
	check(vitals.is_spell_unlocked("starlight_nova"), "a new run forgets none")
	var none := vitals.try_cast_named_spell("fireball")
	check(not none.ok and none.reason == "locked" and vitals.get_spell("fireball").is_empty() and vitals.get_spell_cost("fireball") == 0.0,
		"a spell that is none cannot be cast")


## The names that come up until the bolt does again.
func _wheel(dir: int) -> Array:
	vitals.active_spell = 0
	var names := []
	while names.size() < 9 and (names.is_empty() or names.back() != "arcane_bolt"):
		names.append(vitals.cycle_spell(dir).id)
	return names


func _check_costs() -> void:
	title("costs")
	_fresh()
	for id: String in COSTS:
		vitals.reset()
		var cost := vitals.get_spell_cost(id)
		check(cost == COSTS[id], "%s costs %d" % [id, COSTS[id]])
		vitals.mana = cost - 0.1
		var cast := vitals.try_cast_named_spell(id)
		check(not cast.ok and cast.reason == "insufficient_mana" and vitals.mana == cost - 0.1 and vitals.low_mana_flash > 0.0
			and vitals.get_spell_cooldown(id) == 0.0, "  a little less and nothing is cast, paid or cooling")
		vitals.mana = cost
		cast = vitals.try_cast_named_spell(id)
		check(cast.ok and cast.reason == "" and cast.spell.id == id and vitals.mana == 0.0, "  exactly that is enough")
	vitals.reset()
	vitals.take_damage(500.0)
	check(NEW_SPELLS.all(func(id: String) -> bool: return vitals.try_cast_named_spell(id).reason == "defeated"), "the fallen cast none of them")
	_fresh(3)
	vitals.mana = 9.9
	check(vitals.try_cast_spell().ok, "with an Astral Heart 9.9 mana is enough for a bolt")


func _check_cooldowns() -> void:
	title("cooldowns")
	for id: String in COOLDOWNS:
		_fresh(3)
		check(vitals.try_cast_named_spell(id).ok and vitals.get_spell_cooldown(id) == COOLDOWNS[id], "%s rests %.1f s" % [id, COOLDOWNS[id]])
		var mana := vitals.mana
		check(vitals.try_cast_named_spell(id).reason == "cooldown" and vitals.mana == mana, "  too soon costs nothing")
		_tick(COOLDOWNS[id] - 0.1)
		check(vitals.try_cast_named_spell(id).reason == "cooldown", "  a moment early is too soon")
		_tick(0.15)
		check(vitals.try_cast_named_spell(id).ok, "  then it is ready")
	_fresh(3)
	var all := true
	for id: String in ["phase_blink", "aether_snare", "starlight_nova", "arcane_aegis", "arcane_bolt"]:
		all = all and vitals.try_cast_named_spell(id).ok
	check(all, "each rests by itself: five in a row")
	check(vitals.try_cast_named_spell("aether_surge").reason == "cooldown", "but bolt and surge share one rest")
	vitals.reset()
	check(Vitals.ALL_OFFENSIVE_SPELLS.all(func(id: String) -> bool: return vitals.get_spell_cooldown(id) == 0.0), "a new run finds all ready")
	vitals.cycle_spell(2)
	check(vitals.try_cast_spell().spell.id == "phase_blink" and vitals.get_stats().spell_cooldown == 3.0, "a readied blink is cast like any spell")


func _check_stamina_buff() -> void:
	title("stamina buff")
	_fresh()
	_tick(1.0, true, true)
	near(vitals.stamina, 100.0 - Vitals.SPRINT_DRAIN, 0.01, "a second's sprint costs 24")
	vitals.reset()
	vitals.apply_stamina_buff(5.0)
	_tick(1.0, true, true)
	near(vitals.stamina, 100.0 - Vitals.SPRINT_DRAIN * 0.5, 0.01, "half that with the tonic")
	near(vitals.get_stats().stamina_buff, 4.0, 0.01, "which wears off")
	vitals.apply_stamina_buff(2.0, 0.25)
	near(vitals.stamina_buff, 4.0, 0.01, "a shorter one does not shorten it")
	check(vitals.stamina_drain_mult == 0.25, "and the better of the two counts")
	_tick(4.05)
	check(vitals.stamina_buff == 0.0 and vitals.stamina_drain_mult == 1.0, "then it is over")
	vitals.apply_stamina_buff(1.0, 0.8)
	check(vitals.stamina_drain_mult == 0.8, "and a weaker one starts anew")
	vitals.apply_stamina_buff(0.0, 0.1)
	vitals.apply_stamina_buff(-3.0, 0.1)
	check(vitals.stamina_drain_mult == 0.8 and vitals.stamina_buff == 1.0, "no time is no tonic")
	vitals.apply_stamina_buff(1.0, -2.0)
	check(vitals.stamina_drain_mult == 0.0, "a sprint never pays the wizard")
	vitals.reset()
	check(vitals.stamina_buff == 0.0 and vitals.stamina_drain_mult == 1.0, "a new run starts sober")


func _check_aegis_buff() -> void:
	title("Aegis buff")
	_fresh()
	vitals.apply_aegis_buff(6.0)
	check(vitals.is_shielded() and vitals.mana == 100.0 and vitals.shield_cooldown == 0.0, "a ward for nothing, the spell still ready")
	_tick(1.0)
	var hit := vitals.take_damage(40.0)
	check(hit.blocked and vitals.health == 100.0 and vitals.aegis.visible, "it blocks, and shows")
	check(vitals.try_cast_shield().ok, "the Aegis can be raised under it")
	near(vitals.shield_timer, 5.0, 0.01, "without cutting it short")
	vitals.apply_aegis_buff(2.0)
	near(vitals.shield_timer, 5.0, 0.01, "nor does a shorter ward")
	_tick(5.05)
	check(not vitals.is_shielded() and not vitals.aegis.visible and not vitals.take_damage(10.0).blocked, "after 6 s it is gone")
	vitals.apply_aegis_buff(0.0)
	check(not vitals.is_shielded(), "no time is no ward")
	vitals.reset()
	vitals.take_damage(500.0)
	vitals.apply_aegis_buff(5.0)
	check(not vitals.is_shielded(), "nor is there one for the fallen")
	vitals.reset()


func _check_vitals_stats() -> void:
	title("numbers for the HUD")
	_fresh(2, ["phase_blink"])
	vitals.try_cast_named_spell("phase_blink")
	vitals.apply_stamina_buff(8.0, 0.4)
	var stats := vitals.get_stats()
	check(stats.staff_focus_tier == 2 and stats.max_mana == 130.0 and stats.spell_cost_mult == 0.88 and stats.siphon_speed_mult == 1.15, "the focus is in them")
	check(stats.unlocked_spells == vitals.unlocked_spells and stats.spell_cooldowns.phase_blink == 3.0 and stats.spell_cooldowns.size() == 5, "the spells and their rests")
	check(stats.stamina_buff == 8.0 and stats.stamina_drain_mult == 0.4, "the tonic")
	near(stats.shield_cost, 17.6, 1e-4, "what the Aegis costs with this staff")
	near(stats.spell.cost, 10.56, 1e-4, "and the readied spell")
	stats.unlocked_spells.clear()
	stats.spell_cooldowns.clear()
	check(vitals.is_spell_unlocked("phase_blink") and vitals.get_spell_cooldown("phase_blink") == 3.0, "they are a copy")
	_fresh()


# Phase Blink on made up ground

func _open(_x: float, _z: float) -> bool:
	return true


func _clear(_x: float, _z: float, _r: float) -> bool:
	return false


func _flat(_x: float, _z: float) -> float:
	return 0.0


## A plain ground, and none of the hooks for floors.
func _ground(height := _flat, walkable := _open, blocked := _clear) -> void:
	spells.height_3d_fn = Callable()
	spells.walkable_3d_fn = Callable()
	spells.blocked_3d_fn = Callable()
	spells.setup(height, walkable, blocked)
	spells.reset()


func _check_blink_plain() -> void:
	title("blink")
	var unset := Spells.new()
	root.add_child(unset)
	check(not unset.cast_phase_blink(Vector3.ZERO, Vector3.FORWARD, 0.0).ok, "without a world there is nowhere to go")
	unset.free()
	_ground()
	for i in AROUND:
		var way := _way(i)
		var jump := spells.cast_phase_blink(Vector3(3, 0, -2), way * 7.0, 0.0)
		check_quiet(jump.ok and jump.reason == "" and is_equal_approx(jump.dist, 4.5) and jump.dest.is_equal_approx(Vector3(3, 0, -2) + way * 4.5), "blink %d" % i)
	check(spells.casts.phase_blink == AROUND, "4.5 m whichever way, however long the aim")
	var up := spells.cast_phase_blink(Vector3.ZERO, Vector3(0.1, 5.0, 0.0), 0.0)
	check(up.ok and up.dest.is_equal_approx(Vector3(4.5, 0, 0)), "looking at the sky still blinks level")
	for aim: Vector3 in [Vector3.ZERO, Vector3.UP, Vector3(NAN, 0, 1), Vector3(INF, 0, 0)]:
		var none := spells.cast_phase_blink(Vector3(1, 0, 1), aim, 0.0)
		check(not none.ok and none.reason == "aim" and none.dest == Vector3(1, 0, 1), "%s is no direction" % aim)
	var before: int = spells.casts.phase_blink
	spells.reset()
	check(spells.find_blink(Vector3.ZERO, Vector3.RIGHT, 0.0).ok and spells.casts.is_empty() and spells.get_stats().active_effects == 0 and before > 0,
		"asking first casts nothing")
	_ground(func(x: float, _z: float) -> float: return x * 0.5)
	var hill := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	check(hill.ok and hill.dest.is_equal_approx(Vector3(4.5, 2.25, 0)), "it follows a hillside")


func _check_blink_walls() -> void:
	title("blink and walls")
	# Walls without any thickness, at every distance, straight on and aslant.
	var through := 0
	var far_off := 0
	for i in 95:
		var at := 0.31 + i * 0.05
		for slant: float in [0.0, 0.5, 1.0]:
			_ground(_flat, _open, func(x: float, _z: float, r: float) -> bool: return absf(x - at) < r)
			var jump := spells.find_blink(Vector3.ZERO, Vector3(1.0, 0.0, slant), 0.0)
			through += int(jump.dest.x > at - Spells.BODY_R + 1e-4)
			var reach: float = 4.5 / sqrt(1.0 + slant * slant)
			far_off += int(at < reach and jump.dest.x < at - Spells.BODY_R - Spells.BLINK_STEP - 1e-4)
	check(through == 0, "not even the thinnest wall lets it through")
	check(far_off == 0, "and it stops right in front of it")
	_ground(_flat, _open, func(x: float, _z: float, r: float) -> bool: return absf(x - 0.4) < r)
	var stuck := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	check(not stuck.ok and stuck.reason == "wall" and stuck.dest == Vector3.ZERO and stuck.dist == 0.0, "nose to the wall there is no blink")
	check(spells.casts.is_empty() and spells.get_stats().active_effects == 0, "and no glow of one")
	check(spells.cast_phase_blink(Vector3.ZERO, Vector3.LEFT, 0.0).ok, "but away from it there is")
	_ground(_flat, func(x: float, _z: float) -> bool: return x < 2.0 or x > 3.0)
	var shore := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	check(shore.ok and shore.reason == "unwalkable" and shore.dest.x < 2.0, "it does not leap over water")


func _check_blink_cliffs() -> void:
	title("blink and cliffs")
	for drop: float in [-6.0, -0.6, 0.6, 6.0]:
		_ground(func(x: float, _z: float) -> float: return 0.0 if x < 2.1 else drop)
		var edge := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
		check(edge.ok and edge.reason == "cliff" and is_equal_approx(edge.dest.x, 2.0) and edge.dest.y == 0.0, "a ledge of %.1f m stops it" % drop)
	for step: float in [-0.45, 0.45]:
		_ground(func(x: float, _z: float) -> float: return 0.0 if x < 2.1 else step)
		var over := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
		check(is_equal_approx(over.dist, 4.5) and is_equal_approx(over.dest.y, step), "a step of %.2f m does not" % step)
	_ground(func(x: float, _z: float) -> float: return 0.0 if x < 2.1 or x > 2.6 else -8.0)
	check(spells.find_blink(Vector3.ZERO, Vector3.RIGHT, 0.0).dest.x < 2.1, "nor does it leap a chasm")
	_ground(func(x: float, _z: float) -> float: return 0.0 if x < 1.0 else NAN)
	check(spells.find_blink(Vector3.ZERO, Vector3.RIGHT, 0.0).reason == "cliff", "where there is no ground it ends")
	check(Spells.BLINK_LEDGE <= Player.MAX_STEP and Spells.BODY_R >= Player.BODY_R, "it asks no less of the way than walking does")


func _check_blink_floors() -> void:
	title("blink and floors")
	# Two floors, 4 m apart. The upper one ends at x = 2, and has a wall the lower one lacks.
	_ground(_flat)
	spells.height_3d_fn = func(x: float, z: float, ref_y: float) -> float:
		return NAN if z > 5.0 else 4.0 if x < 2.0 and ref_y > 3.4 else 0.0
	spells.walkable_3d_fn = func(_x: float, _z: float, _ref_y: float) -> bool: return true
	spells.blocked_3d_fn = func(x: float, _z: float, r: float, ref_y: float) -> bool: return ref_y > 3.0 and absf(x + 2.0) < r
	var above := spells.cast_phase_blink(Vector3(0, 4, 0), Vector3.RIGHT, 4.0)
	check(above.dest.y == 4.0 and above.dest.x < 2.0 and above.reason == "cliff", "upstairs it stays upstairs")
	var below := spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	check(below.dest.is_equal_approx(Vector3(4.5, 0, 0)), "downstairs nothing is in the way")
	check(spells.find_blink(Vector3(0, 4, 0), Vector3.LEFT, 4.0).reason == "wall", "the upper wall stops it above")
	check(spells.find_blink(Vector3.ZERO, Vector3.LEFT, 0.0).reason == "", "and not below")
	check(spells.find_blink(Vector3(0, 0, 4), Vector3.BACK, 0.0).ok, "where the floors have no answer the plain ground counts")
	# Open as seen from the step before, but not once stood on.
	spells.height_3d_fn = func(x: float, _z: float, _ref_y: float) -> float: return 0.0 if x < 1.0 else 0.4
	spells.blocked_3d_fn = func(x: float, _z: float, _r: float, ref_y: float) -> bool: return x >= 1.0 and ref_y > 0.2
	var low := spells.find_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	check(low.dest.x < 1.0 and low.reason == "wall", "it never ends where the wizard would be stuck")
	_ground()


# Snare, nova and scrolls

func _listen(on := true) -> void:
	for heard: Array in [snares, novas, reveals, wards]:
		heard.clear()
	spells.on_snare_fn = func(at: Vector3, radius: float, seconds: float) -> void: snares.append([at, radius, seconds])
	spells.on_nova_fn = func(at: Vector3, radius: float, damage: int, push: float) -> void: novas.append([at, radius, damage, push])
	spells.on_reveal_fn = func(at: Vector3, radius: float, seconds: float) -> void: reveals.append([at, radius, seconds])
	spells.on_ward_fn = func(seconds: float) -> void: wards.append(seconds)
	if not on:
		for hook: StringName in [&"on_snare_fn", &"on_nova_fn", &"on_reveal_fn", &"on_ward_fn"]:
			spells.set(hook, Callable())


func _check_snare() -> void:
	title("snare")
	_ground(func(x: float, _z: float) -> float: return x * 0.1)
	_listen()
	var cast := spells.cast_aether_snare(Vector3(0, 1.2, 0), Vector3(5, 0.5, 3))
	check(cast.ok and cast.center.is_equal_approx(Vector3(5, 0.5, 3)) and cast.radius == 2.6 and cast.duration == 3.5, "2.6 m for 3.5 s where it is aimed")
	check(snares == [[cast.center, 2.6, 3.5]], "and whoever listens is told, once")
	cast = spells.cast_aether_snare(Vector3(0, 1.2, 0), Vector3(5, 3.0, 0))
	near(cast.center.y, 0.5, 1e-4, "aimed at a head it lies at the feet")
	cast = spells.cast_aether_snare(Vector3(0, 1.2, 0), Vector3(0, 0, 40))
	near(Vector2(cast.center.x, cast.center.z).length(), 12.0, 1e-3, "it reaches 12 m and no further")
	check(spells.cast_aether_snare(Vector3(1, 1, 1), Vector3(1, 0, 1)).ok, "one's own feet will do")
	var heard := snares.size()
	var none := spells.cast_aether_snare(Vector3(1, 1, 1), Vector3(NAN, 0, 0))
	check(not none.ok and none.reason == "aim" and snares.size() == heard and spells.casts.aether_snare == heard, "nowhere will not")
	_listen(false)
	check(spells.cast_aether_snare(Vector3.ZERO, Vector3(1, 0, 0)).ok, "it works with nobody listening")


func _check_nova() -> void:
	title("nova")
	_ground()
	_listen()
	var at := Vector3(2, 0, 7)
	var cast := spells.cast_starlight_nova(at)
	check(cast.ok and cast.center == at and cast.radius == 4.5 and cast.damage == 1 and cast.push_dist == 3.2, "4.5 m, 1 damage, 3.2 m back")
	check(novas == [[at, 4.5, 1, 3.2]], "told once")
	check(reveals.size() == 1 and reveals[0][0] == at and reveals[0][1] == 4.5 and reveals[0][2] > 0.0, "what hides there is shown")
	check(spells.reveal_pulse == 1.0, "a pulse for the seams")
	spells.step(0.5)
	check(spells.reveal_pulse > 0.0 and spells.reveal_pulse < 1.0, "that fades")
	spells.step(1.0)
	check(spells.reveal_pulse == 0.0, "to nothing")
	_listen(false)
	check(spells.cast_starlight_nova(at).ok, "it works with nobody listening")


func _check_scrolls() -> void:
	title("forbidden scrolls")
	_ground()
	_listen()
	var at := Vector3(3, 0, -4)
	var ward := spells.cast_forbidden_scroll("time_ward", at, Vector3.ZERO)
	check(ward.ok and ward.action == "ward" and wards == [ward.duration] and ward.duration > Vitals.SHIELD_DURATION, "Time-Stop Ward outlasts the Aegis")
	check(snares == [[at, ward.radius, ward.duration]] and ward.radius > Spells.SNARE_RADIUS, "and holds all around")
	var recall := spells.cast_forbidden_scroll("astral_recall", at, Vector3.ZERO)
	check(recall.ok and recall.action == "recall" and recall.recall_pos.is_equal_approx(Layout.get_region("sanctuary").warp_pos), "Astral Recall leads to the sanctuary's warp")
	var surge := spells.cast_forbidden_scroll("chain_surge", at, Vector3(0, 0, -3))
	check(surge.ok and surge.action == "bolts" and surge.bolts.size() == 3, "Chain Surge is three bolts")
	for i in 3:
		var bolt: Dictionary = surge.bolts[i]
		check_quiet(bolt.dir.is_normalized() and bolt.id == "aether_surge" and bolt.cost == 0.0 and bolt.damage == 2 and bolt.speed == Vitals.SPELLS[1].speed
			and bolt.has("color") and bolt.origin.y > at.y, "bolt %d is an Aether Surge for nothing" % i)
		near(rad_to_deg(Vector3.FORWARD.signed_angle_to(bolt.dir, Vector3.UP)), [-14.0, 0.0, 14.0][i], 0.01, "  one at %d degrees" % [-14, 0, 14][i])
	check(Vitals.SPELLS[1].cost == 24.0, "the spell itself keeps its price")
	var climb: Dictionary = spells.cast_forbidden_scroll("chain_surge", at, Vector3(1, 1, 0)).bolts[0]
	near(climb.dir.y, sqrt(0.5), 1e-4, "aimed upward they fly upward")
	var casts := spells.casts.duplicate()
	check(not spells.cast_forbidden_scroll("chain_surge", at, Vector3.ZERO).ok and not spells.cast_forbidden_scroll("ash_scroll", at, Vector3.FORWARD).ok
		and spells.casts == casts, "without an aim, or with any other scroll, none is used up")
	_listen(false)
	check(spells.cast_forbidden_scroll("time_ward", at, Vector3.ZERO).ok, "a ward works with nobody listening")
	_fresh()
	spells.on_ward_fn = vitals.apply_aegis_buff
	spells.cast_forbidden_scroll("time_ward", at, Vector3.ZERO)
	check(vitals.is_shielded() and vitals.mana == vitals.max_mana and vitals.take_damage(30.0).blocked, "handed to the vitals it wards the wizard for 0 mana")
	_listen(false)


# Looks

func _cast_all() -> void:
	_ground()
	spells.cast_phase_blink(Vector3.ZERO, Vector3.RIGHT, 0.0)
	spells.cast_aether_snare(Vector3.ZERO, Vector3(4, 0, 4))
	spells.cast_starlight_nova(Vector3.ZERO)
	for scroll: String in ["time_ward", "astral_recall", "chain_surge"]:
		spells.cast_forbidden_scroll(scroll, Vector3.ZERO, Vector3.RIGHT)


func _check_glow() -> void:
	title("glow")
	_cast_all()
	var stats := spells.get_stats()
	check(stats.active == {"depart": 1, "arrive": 1, "snare": 1, "nova": 1, "ward": 1, "recall": 2, "surge": 1}, "every cast has its glow %s" % stats.active)
	check(stats.active_effects == 8 and stats.casts_total == 6 and stats.casts.size() == 6, "and is counted")
	var last := {}
	var ticks := 0
	while spells.get_stats().active_effects > 0 and ticks < 1200:
		for kind: String in spells.get_stats().active:
			last[kind] = (ticks + 1) * TICK
		for effect in spells.effects:
			if effect.visible:
				check_quiet(effect.transform.is_finite() and effect.parts.all(func(p: MeshInstance3D) -> bool:
					var shown: float = p.material_override.get_shader_parameter("alpha")
					return p.transform.is_finite() and absf(p.transform.basis.determinant()) > 1e-9 and shown >= 0.0 and shown <= 1.0),
					"%s is sound at %.2f s" % [effect.kind, effect.age])
		spells.step(TICK)
		ticks += 1
	check(Spells.LIVES.keys().all(func(kind: String) -> bool: return absf(last.get(kind, 0.0) - Spells.LIVES[kind]) < 2.0 * TICK), "each lasts as long as it should")
	near(last.snare, Spells.SNARE_TIME, 2.0 * TICK, "a snare is seen just as long as it holds")
	var built: int = spells.get_stats().built
	for i in 30:
		_cast_all()
		spells.step(10.0)
	check(spells.get_stats().built == built and spells.get_child_count() == built, "%d glows serve again and again" % built)
	_cast_all()
	spells.reset()
	stats = spells.get_stats()
	check(stats.active_effects == 0 and stats.casts_total == 0 and stats.reveal_pulse == 0.0, "reset puts all out")


func _check_looks() -> void:
	title("looks")
	_cast_all()
	check(spells.get_stats().lights == 0 and spells.find_children("*", "Light3D", true, false).is_empty(), "not one light")
	check(spells.position == Vector3.ZERO, "it stays at the origin")
	var parts := spells.find_children("*", "GeometryInstance3D", true, false)
	check(parts.size() > 15 and parts.all(func(n: GeometryInstance3D) -> bool: return n.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF), "no glow casts a shadow")
	var showing := func(amount: float) -> bool:
		return parts.all(func(n: GeometryInstance3D) -> bool: return n.material_override.get_shader_parameter("reveal") == amount)
	spells.set_reveal(1.7)
	check(spells.reveal == 1.0 and showing.call(1.0), "the circuit shows through every glow")
	# All snares are lit by now, so these have to be built.
	for i in 3:
		spells.cast_aether_snare(Vector3.ZERO, Vector3(i, 0, 0))
	check(spells.effects.back().parts[0].material_override.get_shader_parameter("reveal") == 1.0, "through new ones too")
	parts = spells.find_children("*", "GeometryInstance3D", true, false)
	spells.set_reveal(0.0)
	check(showing.call(0.0), "and goes again")


# The real land and the real castle, joined as CozyMain joins them

func _is_on_castle(x: float, z: float, ref_y: float) -> bool:
	return not is_nan(castle.height_at(x, z, ref_y))


func _can_walk(x: float, z: float, ref_y: float) -> bool:
	if _is_on_castle(x, z, ref_y):
		return castle.is_walkable_at(x, z, ref_y)
	return Layout.is_walkable(x, z) and (not castle.contains_xz(x, z) or castle.is_walkable_at(x, z, ref_y))


func _is_blocked(x: float, z: float, radius: float, ref_y: float) -> bool:
	return castle.is_blocked_at(x, z, radius, ref_y) or (not _is_on_castle(x, z, ref_y) and world.is_blocked(x, z, radius))


func _height(x: float, z: float, ref_y: float) -> float:
	var y := castle.height_at(x, z, ref_y)
	return Layout.get_ground_height(x, z) if is_nan(y) else y


func _join() -> void:
	_ground(Layout.get_ground_height, Layout.is_walkable, world.is_blocked)
	spells.height_3d_fn = castle.height_at
	spells.walkable_3d_fn = _can_walk
	spells.blocked_3d_fn = _is_blocked


func _is_open(at: Vector3) -> bool:
	return _can_walk(at.x, at.z, at.y) and not _is_blocked(at.x, at.z, Spells.BODY_R, at.y)


func _is_stone(at: Vector3) -> bool:
	if _is_on_castle(at.x, at.z, at.y):
		return castle.is_blocked_at(at.x, at.z, 0.05, at.y)
	return world.is_solid_bolt_obstacle(at + Vector3.UP) or (Layout.is_walkable(at.x, at.z) and _is_blocked(at.x, at.z, 0.05, at.y))


func _way(i: int) -> Vector3:
	return Vector3.RIGHT.rotated(Vector3.UP, TAU * i / AROUND)


## Blinks every way from a spot and says what is wrong with where that leads. The way there is
## felt out anew in steps of 5 cm, by a thinner body. Ground too steep to stand on, or the edge
## of a deck, may lie in between if it is narrower than one step of the blink; stone may not.
func _try_around(from: Vector3, wrong: Array[String], lengths: Array[float]) -> void:
	for i in AROUND:
		var way := _way(i)
		var jump := spells.find_blink(from, way, from.y)
		var label := "%s towards %d" % [from.snappedf(0.01), i]
		lengths.append(jump.dist)
		if jump.dist > 4.5 + 1e-4 or absf(Vector2(jump.dest.x - from.x, jump.dest.z - from.z).length() - jump.dist) > 1e-3:
			wrong.append(label + " goes %.2f m" % jump.dist)
		if not jump.ok:
			if jump.dest != from:
				wrong.append(label + " moves without a blink")
			continue
		if not _is_open(jump.dest):
			wrong.append(label + " ends stuck at %s" % jump.dest)
		if absf(_height(jump.dest.x, jump.dest.z, jump.dest.y) - jump.dest.y) > 1e-3:
			wrong.append(label + " ends off the ground")
		var y := from.y
		var strip := 0
		for j in range(1, roundi(jump.dist / 0.05) + 1):
			var at := from + way * 0.05 * j
			var here := _height(at.x, at.z, y)
			strip = 0 if _can_walk(at.x, at.z, here) else strip + 1
			if absf(here - y) > Player.MAX_STEP or strip * 0.05 > Spells.BLINK_STEP or _is_stone(Vector3(at.x, here, at.z)):
				wrong.append(label + " passes through something at %s" % at.snappedf(0.01))
				break
			y = here
		if absf(y - jump.dest.y) > 0.01:
			wrong.append(label + " changes floors")


func _check_land() -> void:
	title("the real land")
	_join()
	var wrong: Array[String] = []
	var lengths: Array[float] = []
	var spots := 0
	for x in range(-42, 43, 3):
		for z in range(-42, 43, 3):
			var from := Vector3(x, 0, z)
			if castle.contains_xz(x, z):
				continue
			from.y = Layout.get_ground_height(x, z)
			if _is_open(from):
				spots += 1
				_try_around(from, wrong, lengths)
	check(spots > 200, "%d spots, %d blinks" % [spots, lengths.size()])
	check_none(wrong, "none through a rock, off a cliff or into deep water")
	var whole := lengths.filter(func(d: float) -> bool: return d > 4.49).size()
	check(whole > lengths.size() / 3 and whole < lengths.size(), "%d%% go the whole way" % (100 * whole / lengths.size()))
	for region in Layout.REGIONS:
		var some := false
		for i in AROUND:
			some = some or spells.find_blink(region.warp_pos, _way(i), region.warp_pos.y).dist > 3.0
		check(some, "%s has room to blink from its warp" % region.id)


## A direction in the citadel's own frame, out in the world.
func _castle_way(way: Vector3) -> Vector3:
	return (Castle.local_to_world(way) - Castle.local_to_world(Vector3.ZERO)).normalized()


## The hollow under a spiral stair is walled in: flat floor, but nobody ever stands there.
func _is_under_stair(at: Vector3, story: int) -> bool:
	for stair in Castle.STAIRS:
		var off := Vector2(at.x - stair.x, at.z - stair.z)
		if stair.floor == story and off.length() < Castle.STAIR_OUT + 0.3 and fposmod(-off.angle(), TAU) < Castle.CLIMB:
			return true
	return false


func _check_castle() -> void:
	title("the real castle")
	_join()
	var step := (Castle.FOOT.size - Vector2.ONE) / Vector2(26, 20)
	for story in range(1, 4):
		var wrong: Array[String] = []
		var lengths: Array[float] = []
		var floor_y := Castle.local_to_world(Vector3.UP * Castle.FLOOR_Y[story]).y
		var spots := 0
		for i in 27:
			for j in 21:
				var spot := Castle.FOOT.position + Vector2.ONE * 0.5 + step * Vector2(i, j)
				var place := Vector3(spot.x, Castle.FLOOR_Y[story], spot.y)
				var from := Castle.local_to_world(place)
				if _is_under_stair(place, story) or absf(castle.height_at(from.x, from.z, floor_y) - floor_y) > 0.01 or not _is_open(from):
					continue
				spots += 1
				_try_around(from, wrong, lengths)
				for k in AROUND if story > 1 else 0:
					var dest: Vector3 = spells.find_blink(from, _way(k), floor_y).dest
					if not castle.contains_xz(dest.x, dest.z):
						wrong.append("%s leaves the castle at %s" % [from, dest])
		check(spots > 100 and lengths.max() > 4.49, "floor %d: %d spots, %d blinks" % [story, spots, lengths.size()])
		check_none(wrong, "  none through a wall, a floor or over the parapet")
	var edge := Castle.local_to_world(Vector3(0.0, Castle.F3, -8.5))
	var ledge := spells.cast_phase_blink(edge, _castle_way(Vector3.BACK), edge.y)
	var end := Castle.world_to_local(ledge.dest)
	check(ledge.ok and ledge.dist < 4.0 and absf(end.y - Castle.F3) < 1e-3 and Castle.BALCONY.has_point(Vector2(end.x, end.z)), "nobody blinks off the overlook")
	var brow := Castle.local_to_world(Vector3(0.0, Castle.CAVERN_TOP, Castle.ENTRY.end.y))
	var ramp := spells.cast_phase_blink(brow, _castle_way(Vector3.FORWARD), brow.y)
	near(ramp.dest.y, castle.height_at(ramp.dest.x, ramp.dest.z, ramp.dest.y), 1e-3, "from the cavern it runs down the ramp")
	check(is_equal_approx(ramp.dist, 4.5) and ramp.dest.y < brow.y - 1.0, "  all the way into the Grand Hall")
	var under := Castle.local_to_world(Vector3(0.0, 0.0, -12.0))
	under.y = castle.height_at(under.x, under.z, brow.y)
	var beneath := spells.cast_phase_blink(under, _castle_way(Vector3.BACK), under.y)
	check(beneath.ok and beneath.dest.y < under.y, "beneath the overlook it stays on the cavern floor")
	for tunnel: Array in [["east", Vector3(40.0, Castle.F1, Castle.EAST_TUNNEL.get_center().y), Vector3.RIGHT],
			["north", Vector3(-40.0, Castle.F2, Castle.POSTERN.get_center().y), Vector3.LEFT]]:
		var from := Castle.local_to_world(tunnel[1])
		var out := spells.cast_phase_blink(from, _castle_way(tunnel[2]), from.y)
		check(is_equal_approx(out.dist, 4.5) and not castle.contains_xz(out.dest.x, out.dest.z), "out of the %s tunnel it lands on open land" % tunnel[0])


func _check_castle_snare() -> void:
	title("snares in the castle")
	_join()
	for story in range(1, 4):
		var spot := Castle.local_to_world(Vector3(4.5, Castle.FLOOR_Y[story], -31.5))
		var staff := Castle.local_to_world(Vector3(4.5, Castle.FLOOR_Y[story] + 1.2, -30.0))
		var y := spot.y
		near(spells.cast_aether_snare(staff, spot).center.y, y, 1e-3, "floor %d: at the floor it lies on it" % story)
		near(spells.cast_aether_snare(staff, spot + Vector3.UP * 1.3).center.y, y, 1e-3, "  at a chest too")
		if story < 3:
			var ceiling := Castle.local_to_world(Vector3(4.5, Castle.FLOOR_Y[story + 1] - Castle.SLAB, -31.5))
			near(spells.cast_aether_snare(staff, ceiling).center.y, y, 1e-3, "  and at the ceiling, not on the floor above")
	check(Spells.SNARE_DROP > Castle.SLAB and Spells.SNARE_DROP < Castle.STEP_REACH, "whatever the slabs and steps are")


# Notes

func title(text: String) -> void:
	print("\n", text)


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
	if not wrong.is_empty():
		print("        %d in all" % wrong.size())
	for line in wrong.slice(0, 15):
		print("        ", line)
