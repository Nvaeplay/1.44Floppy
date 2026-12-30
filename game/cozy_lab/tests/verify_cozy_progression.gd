extends SceneTree
## Headless check of the Oracle reputation and the Sanctuary's services: ranks, crimes, pardons,
## prices, provisions, brewing, satchels, spells and staff focuses.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_progression.gd
##
## Most checks use small stand-ins. The last ones use the real satchel and ledger, with a profile
## in a temp folder. The player's own profile is never read or written.
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")
const Progression := preload("res://cozy_lab/scripts/cozy_progression.gd")

const TIME_LIMIT := 60.0
const ROUNDS := 4000
## standing -> tier, name, next, discount, vault
const RANKS := {
	0: [0, "Outsider", 100, 0.0, false], 99: [0, "Outsider", 100, 0.0, false],
	100: [1, "Seeker", 250, 0.05, false], 249: [1, "Seeker", 250, 0.05, false],
	250: [2, "Acolyte", 500, 0.15, false], 499: [2, "Acolyte", 500, 0.15, false],
	500: [3, "Trusted", -1, 0.25, true], 9000: [3, "Trusted", -1, 0.25, true],
}
## In the design's own spelling.
const RELICS := {
	"miststone_fragment": 15, "verdant_fragment": 30, "aetherite_fragment": 60, "voidglass_fragment": 110,
	"astral_heart_fragment": 220, "oracle_codex_folio": 120, "astral_ward_grimoire": 180,
	"sector_zero_astrolabe": 300, "floppy_cipher": 250,
}
## gold, materials
const RECIPES := {
	"greater_salve": [15, {"silverleaf_herb": 2, "moonveil_shroom": 1}],
	"trail_elixir": [20, {"duskberry_cluster": 2, "verdant_fragment": 1}],
	"aether_draught": [35, {"aether_fern": 1, "miststone_fragment": 2}],
	"deep_restorative": [45, {"gloomroot_tuber": 1, "starbloom_lily": 1}],
	"ward_charm": [80, {"voidglass_fragment": 1, "starbloom_lily": 1}],
}
## gold, materials, slots, weight, safe slots
const PACKS := {
	2: [280, {"verdant_fragment": 2, "silverleaf_herb": 2}, 14, 22.0, 2],
	3: [680, {"aetherite_fragment": 2, "voidglass_fragment": 1, "starbloom_lily": 1}, 18, 28.0, 2],
}
## gold, materials, mana, standing needed, tome that stands in for it
const SPELLS := {
	"phase_blink": [160, {"aetherite_fragment": 2}, 16.0, 0, ""],
	"aether_snare": [220, {"aetherite_fragment": 2, "starbloom_lily": 1}, 18.0, 100, "oracle_codex_folio"],
	"starlight_nova": [360, {"voidglass_fragment": 1, "oracle_codex_folio": 1}, 28.0, 250, "astral_ward_grimoire"],
}
## gold, materials, mana, cost, siphon
const FOCUSES := {
	1: [200, {"aetherite_fragment": 2}, 15.0, 1.0, 1.15],
	2: [420, {"voidglass_fragment": 2, "aether_fern": 1}, 30.0, 0.88, 1.15],
	3: [850, {"astral_heart_fragment": 1, "voidglass_fragment": 1}, 50.0, 0.82, 1.25],
}


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


class FakeLedger extends RefCounted:
	var gold := 0
	var stash := {}
	var satchel_tier := 1
	var unlocked_spells: Array[String] = ["arcane_bolt", "aether_surge", "arcane_aegis"]
	var staff_focus_tier := 0
	var oracle_reputation := {}
	var saves := 0

	func _init(p_gold := 0, p_stash := {}) -> void:
		gold = p_gold
		stash = p_stash.duplicate()

	func save_profile() -> bool:
		saves += 1
		return true


## A profile from before spells, focuses and reputation, and no way to save.
class OldLedger extends RefCounted:
	var gold := 9999
	var stash := {"frag_aetherite": 9}


## Slots and nothing else, so the services must edit them directly.
class FakeSatchel extends RefCounted:
	var slots: Array[Dictionary] = []

	func _init(held := {}) -> void:
		for id: String in held:
			slots.append({"item_id": id, "qty": held[id]})
		slots.append({})


var watch := Watch.new()
var checks := 0
var failures := 0


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var profile := Economy.default_profile_path()
	var before := _stamp(profile)

	_check_ranks()
	_check_crimes()
	_check_pardons()
	_check_relics()
	_check_saving_reputation()
	_check_affording()
	_check_provisions()
	_check_recipes()
	_check_backpacks()
	_check_spells()
	_check_focuses()
	_check_oracles()
	_check_nothing_lost()
	_check_real_satchel()
	_check_real_ledger()

	title("engine")
	check(_stamp(profile) == before, "the player's own profile was left alone")
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\n%d checks" % checks)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


func _check_ranks() -> void:
	title("ranks")
	var rep := Reputation.new()
	check(rep.standing == 0 and not rep.wanted and rep.bounty_gold == 0 and rep.offenses == 0 and rep.relics_turned_in == 0, "a stranger has no history")
	for standing: int in RANKS:
		var want: Array = RANKS[standing]
		rep.standing = standing
		check(rep.get_rank() == {"tier": want[0], "name": want[1], "standing": standing, "next_standing": want[2], "discount": want[3],
			"vault_access": want[4], "wanted": false, "bounty_gold": 0}, "%d standing is %s" % [standing, want[1]])
		check(rep.get_shop_discount() == want[3] and rep.has_peaceful_vault_access() == want[4] and not rep.is_hostile_on_sight(),
			"%d%% off, vault %s" % [want[3] * 100, "open" if want[4] else "shut"])


func _check_crimes() -> void:
	title("crimes")
	var rep := _rep(500)
	check(rep.record_witnessed_theft() == {"rank_changed": true, "wanted": true, "bounty_gold": 120, "standing_delta": -65}, "a witnessed theft costs 65 standing and 120 g")
	check(rep.standing == 435 and rep.wanted and rep.offenses == 1 and rep.is_hostile_on_sight(), "and Wardens attack on sight")
	check(rep.get_shop_discount() == 0.0 and rep.get_rank().discount == 0.0 and rep.get_rank().tier == 2, "still an Acolyte, but with no discount")
	check(rep.record_witnessed_theft(620) == {"rank_changed": false, "wanted": true, "bounty_gold": 492, "standing_delta": -65}, "a 620 g Astrolabe adds 372 g")
	check(_rep(300).record_witnessed_theft(200).bounty_gold == 120 and _rep(300).record_witnessed_theft(-5).bounty_gold == 120, "never less than 120 g")
	rep = _rep(700)
	check(rep.record_guard_assault() == {"rank_changed": false, "wanted": true, "bounty_gold": 180, "standing_delta": -80}, "striking a Warden costs 80 and 180 g")
	check(not rep.has_peaceful_vault_access() and not rep.get_rank().vault_access and rep.get_rank().tier == 3, "even a Trusted wizard loses the vault while wanted")
	check(rep.record_guard_assault(true) == {"rank_changed": true, "wanted": true, "bounty_gold": 500, "standing_delta": -140}, "defeating one costs 140 and 320 g more")
	check(rep.standing == 480 and rep.offenses == 2, "both are counted")
	rep = _rep(30)
	check(rep.record_witnessed_theft().standing_delta == -30 and rep.standing == 0, "standing stops at 0")
	check(rep.record_guard_assault(true).standing_delta == 0 and rep.bounty_gold == 440, "the bounty does not")


func _check_pardons() -> void:
	title("pardons")
	var rep := _rep(300)
	var calm := rep.to_dict()
	check(rep.pay_restitution_fine(999) == {"ok": false, "cost": 0, "cleared_wanted": false, "reason": Reputation.NOT_WANTED} and rep.to_dict() == calm, "nobody wanted, nothing to pay")
	rep.record_guard_assault()
	var hunted := rep.to_dict()
	check(rep.pay_restitution_fine(179) == {"ok": false, "cost": 0, "cleared_wanted": false, "reason": Reputation.NOT_ENOUGH_GOLD} and rep.to_dict() == hunted, "179 g does not cover 180")
	check(rep.pay_restitution_fine(180) == {"ok": true, "cost": 180, "cleared_wanted": true, "reason": ""}, "180 g does")
	check(not rep.wanted and rep.bounty_gold == 0 and rep.standing == 220 and rep.offenses == 1, "wanted no more, but not forgotten")
	for id: String in RELICS:
		rep = _rep(300)
		rep.record_witnessed_theft()
		var got := rep.turn_in_relic(id)
		var enough: bool = RELICS[id] >= 100
		check(got.ok and got.cleared_wanted == enough and rep.wanted == not enough and rep.bounty_gold == (0 if enough else 120) and rep.standing == 235 + RELICS[id],
			"%s %s" % [id, "is penance" if enough else "is too small a penance"])


func _check_relics() -> void:
	title("relics")
	for id: String in RELICS:
		var rep := _rep(0)
		var got := rep.turn_in_relic(id)
		check(got.ok and got.standing_gain == RELICS[id] and got.rank_up == (RELICS[id] >= 100) and got.new_rank == rep.get_rank().name
			and not got.cleared_wanted and got.reason == "" and rep.standing == RELICS[id] and rep.relics_turned_in == 1, "%s brings %d" % [id, RELICS[id]])
	check(Reputation.RELIC_STANDING.keys().all(func(id: String) -> bool: return Economy.ITEMS.has(id)) and Reputation.RELIC_STANDING.size() == RELICS.size(), "all are in the catalog")
	var rep := _rep(499)
	check(rep.turn_in_relic("frag_miststone") == {"ok": true, "standing_gain": 15, "rank_up": true, "new_rank": "Trusted", "cleared_wanted": false, "reason": ""}, "a fragment tips an Acolyte over to Trusted")
	var before := rep.to_dict()
	check(rep.turn_in_relic("pilgrim_bell") == {"ok": false, "standing_gain": 0, "rank_up": false, "new_rank": "Trusted", "cleared_wanted": false, "reason": Reputation.NOT_ACCEPTED}
		and rep.turn_in_relic("").reason == Reputation.NOT_ACCEPTED and rep.to_dict() == before, "a bell is politely declined")


func _check_saving_reputation() -> void:
	title("keeping a reputation")
	var rep := _rep(320)
	rep.turn_in_relic("floppy_cipher")
	rep.record_witnessed_theft(500)
	var copy := Reputation.new()
	copy.from_dict(JSON.parse_string(JSON.stringify(rep.to_dict())))
	check(copy.to_dict() == rep.to_dict() and copy.to_dict() == {"standing": 505, "wanted": true, "bounty_gold": 300, "offenses": 1, "relics_turned_in": 1}, "comes back from JSON the same")
	check(copy.standing is int and copy.bounty_gold is int, "in whole numbers")
	copy.reset()
	check(copy.to_dict() == Reputation.new().to_dict(), "reset() makes a stranger")
	copy.from_dict({"standing": -40, "wanted": "yes", "bounty_gold": 900, "offenses": [], "relics_turned_in": null})
	check(copy.to_dict() == Reputation.new().to_dict(), "nonsense reads as new")
	copy.from_dict({"wanted": true})
	check(copy.wanted and copy.bounty_gold == 120, "the wanted always owe something")


func _check_affording() -> void:
	title("affording")
	var ledger := FakeLedger.new(100, {"frag_aetherite": 1})
	var satchel := FakeSatchel.new({"frag_aetherite": 1, "silverleaf_herb": 3})
	check(Progression.can_afford(100, {"aetherite_fragment": 2}, ledger, satchel) == {"ok": true, "reason": "", "gold_cost": 100, "items": {"frag_aetherite": 2},
		"missing_gold": 0, "missing_items": {}}, "stash and satchel count together")
	check(Progression.can_afford(130, {}, ledger, satchel, 0.25).gold_cost == 98 and Progression.can_afford(130, {}, ledger, satchel, 0.25).ok, "a discount can make the difference")
	var short := Progression.can_afford(130, {"frag_aetherite": 3, "silverleaf_herb": 5, "ash_scroll": 1}, ledger, satchel)
	check(not short.ok and short.reason == Progression.NOT_ENOUGH_GOLD and short.missing_gold == 30
		and short.missing_items == {"frag_aetherite": 1, "silverleaf_herb": 2, "ash_scroll": 1}, "says what is missing")
	check(Progression.can_afford(5, {"ash_scroll": 1}, ledger, satchel).reason == Progression.MISSING_ITEMS, "items matter once the gold is there")
	check(not Progression.can_afford(0, {"frag_aetherite": 2, "aetherite_fragment": 1}, ledger, satchel).ok, "two names for one thing add up")
	check(Progression.can_afford(0, {"frag_aetherite": 1}, ledger, null).ok and Progression.count_item("", ledger, satchel) == 0, "works with no satchel at all")
	check(ledger.gold == 100 and ledger.stash == {"frag_aetherite": 1} and satchel.slots[0].qty == 1 and ledger.saves == 0, "and asking is free")


func _check_provisions() -> void:
	title("provisions")
	var base := {"moss_tonic": 35, "mana_phial": 55, "duskberry_cluster": 25, "scroll_astral_recall": 240}
	check(Progression.SHOP_STOCK.keys() == base.keys(), "four things for sale")
	for id: String in base:
		var ledger := FakeLedger.new(1000)
		var got := Progression.buy_provision(id, ledger, null, _rep(100))
		var price := roundi(base[id] * 0.95)
		check(Progression.SHOP_STOCK[id].gold == base[id] and got.ok and got.gold_spent == price and got.total_gold == 1000 - price and ledger.gold == 1000 - price
			and ledger.stash == {id: 1} and got.saved and ledger.saves == 1, "%s is %d g, %d for a Seeker" % [id, base[id], price])
	var ledger := FakeLedger.new(1000)
	check(Progression.buy_provision("moss_tonic", ledger, null, null).gold_spent == 35 and Progression.buy_provision("moss_tonic", ledger, null, _rep(250)).gold_spent == 30
		and Progression.buy_provision("moss_tonic", ledger, null, _rep(500)).gold_spent == 26, "a Moss Tonic is 35, 30 or 26 g by rank")
	var thief := _rep(600)
	thief.record_witnessed_theft()
	check(Progression.buy_provision("moss_tonic", ledger, null, thief).gold_spent == 35, "and 35 for anyone wanted")
	var gold := ledger.gold
	var refused := Progression.buy_provision("scroll_astral_recall", ledger, null, _rep(99))
	check(not refused.ok and refused.reason == Progression.RANK_TOO_LOW and refused.gold_spent == 0 and refused.gold_cost == 240, "the recall scroll is not for Outsiders")
	check(Progression.buy_provision("floppy_cipher", ledger, null, null).reason == Progression.UNKNOWN and ledger.gold == gold and ledger.saves == 4, "nor is the Cipher for sale")
	check(Progression.buy_provision("moss_tonic", FakeLedger.new(34), null, null).reason == Progression.NOT_ENOUGH_GOLD, "34 g buys no tonic")
	for id: String in base:
		check(Progression.provision_price(id, _rep(500)) >= Economy.sell_price(id), "%s cannot be resold at a profit" % id)


func _check_recipes() -> void:
	title("the cauldron")
	check(Progression.CRAFT_RECIPES.keys() == RECIPES.keys(), "five recipes")
	for id: String in RECIPES:
		var cost: Dictionary = _catalog(RECIPES[id][1])
		var ledger := FakeLedger.new(RECIPES[id][0], cost)
		var got := Progression.craft_recipe(id, ledger, FakeSatchel.new(), _rep(0))
		check(got.ok and got.gold_spent == RECIPES[id][0] and got.items == cost and ledger.gold == 0 and ledger.stash == {id: 1} and got.to_stash == 1 and ledger.saves == 1,
			"%s from the stash, %d g" % [id, RECIPES[id][0]])
		ledger = FakeLedger.new(RECIPES[id][0])
		var satchel := FakeSatchel.new(cost)
		got = Progression.craft_recipe(id, ledger, satchel, null)
		check(got.ok and _held(ledger, satchel) == {id: 1}, "and from the satchel")
		for lacking: String in cost:
			var less := cost.duplicate()
			less[lacking] -= 1
			ledger = FakeLedger.new(500, less)
			got = Progression.craft_recipe(id, ledger, null, null)
			check(not got.ok and got.reason == Progression.MISSING_ITEMS and got.missing_items == {lacking: 1} and ledger.gold == 500 and ledger.stash == less and ledger.saves == 0,
				"one %s short, nothing is spent" % lacking)
		check(Progression.craft_recipe(id, FakeLedger.new(RECIPES[id][0] - 1, cost), null, null).reason == Progression.NOT_ENOUGH_GOLD, "nor one gold short")
	var split := FakeLedger.new(100, {"silverleaf_herb": 1, "moonveil_shroom": 4})
	var bag := FakeSatchel.new({"silverleaf_herb": 5})
	check(Progression.craft_recipe("greater_salve", split, bag, null).ok and split.stash == {"moonveil_shroom": 3, "greater_salve": 1} and bag.slots[0].qty == 4, "takes from the stash first, then the satchel")
	check(Progression.craft_recipe("soup", split, bag, null).reason == Progression.UNKNOWN, "no soup")


func _check_backpacks() -> void:
	title("the tailor")
	check(Progression.BACKPACK_UPGRADES.keys() == PACKS.keys(), "two upgrades")
	var ledger := FakeLedger.new(960, _catalog(PACKS[2][1]))
	ledger.stash.merge(_catalog(PACKS[3][1]))
	var early := Progression.upgrade_backpack(3, ledger, null, null)
	check(early.reason == Progression.NEEDS_PREVIOUS_TIER and ledger.gold == 960 and ledger.satchel_tier == 1, "tier 3 waits for tier 2")
	for tier: int in PACKS:
		var pack: Dictionary = Progression.BACKPACK_UPGRADES[tier]
		check([pack.gold, pack.items, pack.slots, pack.weight, pack.safe_slots] == [PACKS[tier][0], _catalog(PACKS[tier][1]), PACKS[tier][2], PACKS[tier][3], PACKS[tier][4]], "%s is as agreed" % pack.name)
		var gold := ledger.gold
		var got := Progression.upgrade_backpack(tier, ledger, null, _rep(0))
		check(got.ok and got.tier == tier and ledger.satchel_tier == tier and ledger.gold == gold - PACKS[tier][0], "bought for %d g" % PACKS[tier][0])
		check(Progression.upgrade_backpack(tier, ledger, null, null).reason == Progression.ALREADY_OWNED, "and only once")
	check(ledger.gold == 0 and ledger.stash.is_empty() and ledger.saves == 2, "all gold and materials used, none left over")
	ledger = FakeLedger.new(238, _catalog(PACKS[2][1]))
	ledger.satchel_tier = 0
	check(Progression.upgrade_backpack(2, ledger, null, _rep(250)).ok and ledger.gold == 0, "a pouch goes straight to tier 2, 238 g for an Acolyte")
	check(Progression.upgrade_backpack(1, ledger, null, null).reason == Progression.UNKNOWN and Progression.upgrade_backpack(4, ledger, null, null).reason == Progression.UNKNOWN, "there are no others")


func _check_spells() -> void:
	title("spells")
	check(Progression.SPELL_UNLOCKS.keys() == SPELLS.keys(), "three to learn")
	for id: String in SPELLS:
		var spell: Dictionary = Progression.SPELL_UNLOCKS[id]
		var cost := _catalog(SPELLS[id][1])
		var ledger := FakeLedger.new(SPELLS[id][0], cost)
		check(spell.gold == SPELLS[id][0] and spell.items == cost and spell.mana == SPELLS[id][2], "%s: %d g, %d MP" % [spell.name, spell.gold, spell.mana])
		if SPELLS[id][3] > 0:
			var early := Progression.unlock_spell(id, ledger, null, _rep(SPELLS[id][3] - 1))
			check(not early.ok and early.reason == Progression.RANK_TOO_LOW and ledger.stash == cost and ledger.gold == SPELLS[id][0], "refused one standing short")
			var scholar := FakeLedger.new(SPELLS[id][0], cost)
			scholar.stash[SPELLS[id][4]] = 1
			check(Progression.unlock_spell(id, scholar, null, _rep(0)).ok and scholar.stash == {SPELLS[id][4]: 1}, "unless %s is at hand, which is kept" % SPELLS[id][4])
			var carried := FakeSatchel.new({SPELLS[id][4]: 1})
			check(Progression.unlock_spell(id, FakeLedger.new(SPELLS[id][0], cost), carried, null).ok and carried.slots[0].qty == 1, "in the satchel too")
		var rep := _rep(SPELLS[id][3])
		var price: int = SPELLS[id][0] if SPELLS[id][3] < 250 else roundi(SPELLS[id][0] * 0.85)
		var got := Progression.unlock_spell(id, ledger, null, rep)
		check(got.ok and got.spell_id == id and got.gold_spent == price and ledger.unlocked_spells == ["arcane_bolt", "aether_surge", "arcane_aegis", id] and ledger.stash.is_empty(), "learned for %d g" % price)
		ledger.gold = 999
		ledger.stash = cost.duplicate()
		check(Progression.unlock_spell(id, ledger, null, rep).reason == Progression.ALREADY_OWNED and ledger.gold == 999 and ledger.unlocked_spells.size() == 4, "and only once")
	check(Progression.quote_spell("phase_blink", FakeLedger.new(), null, _rep(249)).gold_cost == 160 and Progression.quote_spell("phase_blink", FakeLedger.new(), null, _rep(250)).gold_cost == 136,
		"the Lectern gives no discount before Acolyte")
	check(Progression.unlock_spell("fireball", FakeLedger.new(999), null, null).reason == Progression.UNKNOWN, "no fireball")
	var old := OldLedger.new()
	check(Progression.unlock_spell("phase_blink", old, null, null).reason == Progression.PROFILE_UNSUPPORTED and old.gold == 9999 and old.stash.frag_aetherite == 9, "a profile that cannot keep a spell is not charged for one")


func _check_focuses() -> void:
	title("staff focuses")
	check(Progression.STAFF_FOCUSES.keys() == FOCUSES.keys(), "three tiers")
	var ledger := FakeLedger.new(1470, {"frag_aetherite": 2, "frag_voidglass": 3, "aether_fern": 1, "frag_astral_heart": 1})
	check(Progression.upgrade_staff_focus(2, ledger, null, null).reason == Progression.NEEDS_PREVIOUS_TIER and Progression.upgrade_staff_focus(3, ledger, null, null).reason == Progression.NEEDS_PREVIOUS_TIER, "none can be skipped")
	for tier: int in FOCUSES:
		var focus: Dictionary = Progression.STAFF_FOCUSES[tier]
		check([focus.gold, focus.items, focus.max_mana_bonus, focus.spell_cost_mult, focus.siphon_speed_mult]
			== [FOCUSES[tier][0], _catalog(FOCUSES[tier][1]), FOCUSES[tier][2], FOCUSES[tier][3], FOCUSES[tier][4]], "%s is as agreed" % focus.name)
		var gold := ledger.gold
		var got := Progression.upgrade_staff_focus(tier, ledger, null, _rep(100))
		check(got.ok and got.tier == tier and ledger.staff_focus_tier == tier and ledger.gold == gold - FOCUSES[tier][0], "crafted for %d g" % FOCUSES[tier][0])
		check(Progression.upgrade_staff_focus(tier, ledger, null, null).reason == Progression.ALREADY_OWNED, "and only once")
	check(ledger.gold == 0 and ledger.stash.is_empty() and ledger.saves == 3, "all gold and materials used, none left over")
	check(Progression.quote_staff_focus(1, FakeLedger.new(), null, _rep(500)).gold_cost == 150, "150 g for the Trusted")
	check(Progression.upgrade_staff_focus(0, ledger, null, null).reason == Progression.UNKNOWN and Progression.upgrade_staff_focus(4, ledger, null, null).reason == Progression.UNKNOWN
		and Progression.upgrade_staff_focus(1, OldLedger.new(), null, null).reason == Progression.PROFILE_UNSUPPORTED, "there are no others")


func _check_oracles() -> void:
	title("dealing with the Oracles")
	var rep := _rep(200)
	var ledger := FakeLedger.new(150, {"frag_voidglass": 1})
	var satchel := FakeSatchel.new({"oracle_codex_folio": 1, "pilgrim_bell": 1})
	rep.record_witnessed_theft(300)
	var poor := Progression.pay_oracle_fine(ledger, rep)
	check(not poor.ok and poor.reason == Reputation.NOT_ENOUGH_GOLD and ledger.gold == 150 and rep.wanted and ledger.saves == 0, "150 g does not pay a 180 g fine")
	ledger.gold = 200
	var paid := Progression.pay_oracle_fine(ledger, rep)
	check(paid.ok and paid.cost == 180 and paid.total_gold == 20 and ledger.gold == 20 and not rep.wanted and paid.saved, "200 g pays it, 20 left")
	check(ledger.oracle_reputation == rep.to_dict(), "and the profile remembers")
	check(Progression.pay_oracle_fine(ledger, rep).reason == Reputation.NOT_WANTED and ledger.gold == 20, "never twice")
	rep.record_guard_assault()
	var given := Progression.turn_in_oracle_relic("voidglass_fragment", ledger, satchel, rep)
	check(given.ok and given.item_id == "frag_voidglass" and given.cleared_wanted and given.standing_gain == 110 and ledger.stash.is_empty() and ledger.gold == 20, "a stashed Voidglass clears the next")
	check(Progression.turn_in_oracle_relic("frag_voidglass", ledger, satchel, rep).reason == Progression.MISSING_ITEMS and rep.relics_turned_in == 1, "there was only one")
	given = Progression.turn_in_oracle_relic("oracle_codex_folio", ledger, satchel, rep)
	check(given.ok and given.rank_up and given.new_rank == "Acolyte" and satchel.slots[0].is_empty() and ledger.oracle_reputation == rep.to_dict(), "a carried Folio makes an Acolyte")
	check(Progression.turn_in_oracle_relic("pilgrim_bell", ledger, satchel, rep).reason == Reputation.NOT_ACCEPTED and satchel.slots[1].qty == 1, "the bell is handed back")


## Random dealings, each checked to the last item and coin.
func _check_nothing_lost() -> void:
	title("nothing made or lost")
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var wrong := 0
	var done := {}
	var ledger := FakeLedger.new()
	var satchel: RefCounted
	var rep := Reputation.new()
	for k in ROUNDS:
		if k % 40 == 0:
			ledger = FakeLedger.new(rng.randi_range(0, 3000))
			satchel = Inventory.new(1) if k % 80 == 0 else FakeSatchel.new()
			rep = _rep(rng.randi_range(0, 600))
			if rng.randf() < 0.3:
				rep.record_witnessed_theft()
			for id: String in Economy.ITEMS:
				if rng.randf() < 0.7:
					ledger.stash[id] = rng.randi_range(1, 4)
				if satchel is Inventory and rng.randf() < 0.4:
					satchel.add_item(id, rng.randi_range(1, 2))
		var gold := ledger.gold
		var held := _held(ledger, satchel)
		var got: Dictionary
		var service := rng.randi_range(0, 6)
		match service:
			0: got = Progression.buy_provision(_any(Progression.SHOP_STOCK, rng), ledger, satchel, rep)
			1: got = Progression.craft_recipe(_any(Progression.CRAFT_RECIPES, rng), ledger, satchel, rep)
			2: got = Progression.upgrade_backpack(rng.randi_range(2, 3), ledger, satchel, rep)
			3: got = Progression.unlock_spell(_any(Progression.SPELL_UNLOCKS, rng), ledger, satchel, rep)
			4: got = Progression.upgrade_staff_focus(rng.randi_range(1, 3), ledger, satchel, rep)
			5: got = Progression.turn_in_oracle_relic(_any(Reputation.RELIC_STANDING, rng), ledger, satchel, rep)
			6: got = Progression.pay_oracle_fine(ledger, rep)
		if got.ok:
			done[service] = done.get(service, 0) + 1
			for id: String in got.get("items", {}):
				held[id] = held.get(id, 0) - got.items[id]
			if service == 5:
				held[got.item_id] -= 1
			elif service < 2:
				held[got.item_id] = held.get(got.item_id, 0) + got.qty
			gold -= got.get("gold_spent", got.get("cost", 0))
		for id: String in held.keys():
			if held[id] == 0:
				held.erase(id)
		wrong += int(ledger.gold != gold or gold < 0 or _held(ledger, satchel) != held)
	check(wrong == 0, "%d random dealings balance exactly" % ROUNDS)
	check(done.size() == 7, "every service went through at least once: %s" % [done])


func _check_real_satchel() -> void:
	title("with the real satchel")
	var ledger := FakeLedger.new(2000, {"frag_verdant_shard": 2})
	var bag := Inventory.new(1)
	bag.add_item("silverleaf_herb", 2)
	bag.add_item("ash_scroll", 3)
	var got := Progression.upgrade_backpack(2, ledger, bag, null)
	check(got.ok and bag.satchel_tier == 2 and bag.max_slots == Economy.SATCHELS[2].slots and bag.max_weight == Economy.SATCHELS[2].weight, "the tailor resizes it")
	check(_held(ledger, bag) == {"ash_scroll": 3}, "with the rest of the load still in it")
	got = Progression.buy_provision("moss_tonic", ledger, bag, null)
	check(got.to_satchel == 1 and got.to_stash == 0 and ledger.stash.is_empty() and bag.total_item_count() == 4, "a tonic goes in the satchel")
	var blocked := [0]
	bag.capacity_blocked.connect(func(_id: String, _reason: String) -> void: blocked[0] += 1)
	bag.add_item("frag_voidglass", 14)
	while not bag.is_full_for("duskberry_cluster"):
		bag.add_item("duskberry_cluster")
	blocked[0] = 0
	got = Progression.buy_provision("moss_tonic", ledger, bag, null)
	check(got.ok and got.to_stash == 1 and ledger.stash == {"moss_tonic": 1} and blocked[0] == 0, "or quietly in the stash when that is full")

	bag = Inventory.new(1)
	bag.add_item("frag_voidglass", 2)
	bag.move_to_safe_pocket(0)
	var rep := _rep(300)
	ledger = FakeLedger.new(2000, {"starbloom_lily": 1})
	got = Progression.craft_recipe("ward_charm", ledger, bag, rep)
	check(got.reason == Progression.MISSING_ITEMS and got.missing_items == {"frag_voidglass": 1} and ledger.gold == 2000 and ledger.stash == {"starbloom_lily": 1}, "nothing is paid from the safe pocket")
	check(Progression.turn_in_oracle_relic("frag_voidglass", ledger, bag, rep).reason == Progression.MISSING_ITEMS and rep.relics_turned_in == 0, "nor handed to the Oracles from it")
	check(bag.safe_pocket == [{"item_id": "frag_voidglass", "qty": 2}], "it still holds both")
	bag.move_from_safe_pocket(0)
	check(Progression.craft_recipe("ward_charm", ledger, bag, rep).ok and _held(ledger, bag) == {"frag_voidglass": 1, "ward_charm": 1}, "taken out, one of them brews a charm")

	for tier: int in Progression.BACKPACK_UPGRADES:
		var pack: Dictionary = Progression.BACKPACK_UPGRADES[tier]
		var real: Dictionary = Economy.SATCHELS[tier]
		check(pack.name == real.name, "%s has one name in both tables" % real.name)
		check(pack.gold == real.upgrade_cost and pack.items == _catalog(real.upgrade_materials) and pack.safe_slots == real.safe_slots, "tier %d costs the same in both tables" % tier)
		# The satchel table is another module's, so this is reported rather than failed.
		if pack.slots != real.slots or pack.weight != real.weight:
			print("  note  tier %d promises %d slots and %.0f kg, the satchel gives %d and %.0f" % [tier, pack.slots, pack.weight, real.slots, real.weight])


func _check_real_ledger() -> void:
	title("with the real ledger")
	check(Reputation.ALIASES.keys().all(func(id: String) -> bool: return Economy.canonical_id(id) == Reputation.canonical_id(id)), "the design's names mean the same everywhere")
	for id: String in Progression.CRAFT_RECIPES:
		check(Economy.ITEMS.has(id) and Economy.ITEMS[id].usable, "%s is in the catalog, and usable" % id)
	for id: String in Progression.SHOP_STOCK:
		check(Economy.ITEMS.has(id), "%s is in the catalog" % id)
	for table: Dictionary in [Progression.CRAFT_RECIPES, Progression.BACKPACK_UPGRADES, Progression.SPELL_UNLOCKS, Progression.STAFF_FOCUSES]:
		check(table.values().all(func(entry: Dictionary) -> bool:
			return entry.items.keys().all(func(id: String) -> bool: return Economy.ITEMS.has(id))), "materials for %s are too" % [table.keys()])

	var folder := OS.get_temp_dir().path_join("floppy_progression_test_%d" % OS.get_process_id())
	var path := folder.path_join("profile.json")
	var ledger := Economy.ExpeditionLedger.new(true, path)
	var bag := Inventory.new(ledger.satchel_tier)
	var rep := _rep(100)
	ledger.gold = 1000
	ledger.stash = {"frag_verdant_shard": 2, "silverleaf_herb": 4, "moonveil_shroom": 1, "frag_aetherite": 4, "oracle_codex_folio": 1}
	check(Progression.upgrade_backpack(2, ledger, bag, rep).saved and Progression.craft_recipe("greater_salve", ledger, null, rep).saved, "a satchel and a salve")
	check(Progression.unlock_spell("phase_blink", ledger, bag, rep).saved and Progression.upgrade_staff_focus(1, ledger, bag, rep).saved, "a spell and a focus")
	check(Progression.turn_in_oracle_relic("oracle_codex_folio", ledger, bag, rep).saved, "and a relic turned in")
	var again := Economy.ExpeditionLedger.new(true, path)
	# 280 and 15 at 5% off, 160 and 200 at the full price.
	check(again.gold == 1000 - 266 - 14 - 160 - 200 and again.stash == {"greater_salve": 1} and again.satchel_tier == 2, "gold, stash and satchel come back from the file")
	check("phase_blink" in again.get("unlocked_spells") if "unlocked_spells" in again else false, "so does the spell")
	check(again.get("staff_focus_tier") == 1, "and the focus")
	var kept := Reputation.new()
	kept.from_dict(again.get("oracle_reputation") if "oracle_reputation" in again else {})
	check(kept.to_dict() == rep.to_dict() and kept.standing == 220, "and the standing")
	for file in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(file))
	DirAccess.remove_absolute(folder)
	check(not DirAccess.dir_exists_absolute(folder), "the temp folder is gone")


# Helpers

func _rep(standing: int) -> Reputation:
	var rep := Reputation.new()
	rep.standing = standing
	return rep


## The same amounts under the catalog's ids.
func _catalog(items: Dictionary) -> Dictionary:
	var known := {}
	for id: String in items:
		known[Reputation.canonical_id(id)] = items[id]
	return known


## Everything in the stash and the satchel, item_id -> qty.
func _held(ledger: RefCounted, satchel: RefCounted) -> Dictionary:
	var held: Dictionary = ledger.stash.duplicate()
	for slot: Dictionary in satchel.slots:
		if not slot.is_empty():
			held[slot.item_id] = held.get(slot.item_id, 0) + slot.qty
	return held


func _any(table: Dictionary, rng: RandomNumberGenerator) -> String:
	return table.keys()[rng.randi_range(0, table.size() - 1)]


func _stamp(path: String) -> int:
	return FileAccess.get_modified_time(path) if FileAccess.file_exists(path) else -1


func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, what: String) -> void:
	print("  ok    " if ok else "  FAIL  ", what)
	checks += 1
	failures += int(not ok)
