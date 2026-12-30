extends SceneTree
## Headless check of the economy and the satchel: the tables, the limits, sorting, chests,
## the stash and its file.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_economy.gd
##
## The player's own profile is never read or written: the file checks use a temp folder.
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")

const TIME_LIMIT := 60.0
const ROLLS := 4000
const CHEST_ORDER: Array[String] = ["sanctuary", "waystone_cove", "root_hollow", "citadel"]
## name, rarity, mana, seconds, fewest, most, value, weight, stack
const CRYSTALS := {
	"miststone": ["Miststone", "common", 45.0, 1.8, 2, 3, 12, 0.6, 12],
	"verdant_shard": ["Verdant Shard", "uncommon", 32.0, 2.5, 2, 3, 35, 0.8, 10],
	"aetherite": ["Aetherite", "rare", 28.0, 3.2, 1, 2, 85, 1.1, 8],
	"voidglass": ["Voidglass", "epic", 14.0, 4.2, 1, 2, 190, 1.4, 6],
	"astral_heart": ["Astral Heart", "legendary", 22.0, 5.2, 1, 1, 480, 1.8, 4],
}
const FINDS := {
	"pilgrim_bell": ["common", 18], "ash_scroll": ["common", 22], "moss_tonic": ["common", 25],
	"river_charm": ["uncommon", 48], "wax_grimoire": ["uncommon", 55], "mana_phial": ["uncommon", 45],
	"cobalt_mirror": ["rare", 110], "lapis_scroll": ["rare", 125], "aether_focus": ["rare", 140],
	"moonbone_idol": ["epic", 240], "orchid_codex": ["epic", 265], "void_prism": ["epic", 290],
	"fractured_crown": ["legendary", 620], "floppy_cipher": ["legendary", 750],
}
## name, rarity, value, weight, stack, effect, uses
const FORAGE := {
	"twilight_cap": ["Twilight Cap Mushroom", "common", 14, 0.25, 8, {"heal": 20.0}, ["Consume (+20 HP)", "Alchemy", "Camp Broth"]],
	"moonveil_shroom": ["Moonveil Mushroom", "uncommon", 38, 0.3, 6, {"heal": 38.0}, ["Consume (+38 HP)", "Restorative Brew"]],
	"silverleaf_herb": ["Silverleaf Herb", "common", 18, 0.15, 10, {"heal": 24.0}, ["Consume (+24 HP)", "Healing Salve", "Herbalism"]],
	"duskberry_cluster": ["Duskberries", "common", 12, 0.2, 10, {"heal": 10.0, "stamina": 35.0}, ["Consume (+10 HP, +35 Stamina)", "Trail Ration"]],
	"starbloom_lily": ["Starbloom Lily", "rare", 75, 0.2, 5, {}, ["Potion Reagent", "Arcane Brew", "Merchant Sale"]],
	"aether_fern": ["Glowing Aether Fern", "epic", 145, 0.25, 4, {"mana": 35.0}, ["Consume (+35 Mana)", "Mana Infusion", "Staff Focus"]],
	"gloomroot_tuber": ["Secluded Gloomroot", "rare", 90, 0.45, 5, {"heal": 25.0, "mana": 20.0}, ["Consume (+25 HP, +20 Mana)", "Deep Tonic"]],
}
## rarity, category, value
const TREASURES := {
	"oracle_codex_folio": ["rare", "scroll", 165],
	"astral_ward_grimoire": ["epic", "scroll", 310],
	"sector_zero_astrolabe": ["legendary", "artifact", 620],
}
## name, category, rarity, value, weight, stack, effect
const CRAFTED := {
	"greater_salve": ["Greater Herbal Salve", "consumable", "uncommon", 68, 0.3, 5, {"heal": 65.0}],
	"trail_elixir": ["Trail Runner Elixir", "consumable", "uncommon", 62, 0.25, 5, {"stamina": 100.0, "stamina_buff_sec": 20.0}],
	"aether_draught": ["Aether Mana Draught", "consumable", "rare", 115, 0.3, 4, {"mana": 65.0}],
	"deep_restorative": ["Deep Gloomroot Tonic", "consumable", "rare", 140, 0.35, 4, {"heal": 45.0, "mana": 45.0}],
	"ward_charm": ["Sanctuary Ward Charm", "consumable", "epic", 185, 0.25, 3, {"aegis_sec": 6.0}],
	"scroll_time_ward": ["Scroll of Time-Stop Ward", "scroll", "epic", 260, 0.15, 2, {"scroll": "time_ward"}],
	"scroll_astral_recall": ["Scroll of Astral Recall", "scroll", "rare", 210, 0.15, 2, {"scroll": "astral_recall"}],
	"scroll_chain_surge": ["Scroll of Chain Surge", "scroll", "epic", 280, 0.15, 2, {"scroll": "chain_surge"}],
}
const STARTERS := ["arcane_bolt", "aether_surge", "arcane_aegis"]


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


var watch := Watch.new()
var checks := 0
var failures := 0
## Signals heard from the satchel under test, in order.
var heard: Array = []


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var profile := Economy.default_profile_path()
	var before := _stamp(profile)

	_check_rarities()
	_check_crystals()
	_check_items()
	_check_forage()
	_check_treasures()
	_check_crafted()
	_check_stealing()
	_check_satchels()
	_check_adding()
	_check_limits()
	_check_moving()
	_check_using()
	_check_sorting()
	_check_resizing()
	_check_safe_pocket()
	_check_safe_pocket_random()
	_check_defeat()
	_check_theft()
	_check_upgrading()
	_check_chests()
	_check_ledger()
	_check_stash_helpers()
	_check_file()
	_check_profile_v2()

	title("engine")
	check(_stamp(profile) == before, "the player's own profile was left alone")
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\n%d checks" % checks)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


func _check_rarities() -> void:
	title("rarities")
	var colors := {"common": "a7a6ac", "uncommon": "52e088", "rare": "3a7bff", "epic": "e055ff", "legendary": "ffd850"}
	check(Economy.RARITIES.keys() == colors.keys(), "the five tiers, in order")
	var rank := 0
	for id: String in colors:
		var tier: Dictionary = Economy.RARITIES[id]
		check(tier.rank == rank and tier.color == Color(colors[id]) and tier.sell_mult > 0.0 and tier.label == id.capitalize(),
			"%s is rank %d, #%s" % [id, rank, colors[id]])
		rank += 1


func _check_crystals() -> void:
	title("crystals")
	check(Economy.CRYSTAL_TYPES.keys() == CRYSTALS.keys(), "the five crystals")
	for id: String in CRYSTALS:
		var c: Dictionary = Economy.CRYSTAL_TYPES[id]
		var want: Array = CRYSTALS[id]
		check([c.name, c.rarity, c.mana_total, c.siphon_time, c["yield"][0], c["yield"][1], c.unit_value, c.weight] == want.slice(0, 8)
			and not c.role.is_empty() and c.color is Color and c.glow is Color, "%s is as agreed" % c.name)
		var frag := Economy.get_item(c.fragment_item)
		check(c.fragment_item == "frag_" + id and frag.category == "crystal" and frag.rarity == c.rarity and frag.value == c.unit_value
			and frag.weight == c.weight and frag.max_stack == want[8], "its fragment matches, stacks to %d" % want[8])
	var crystals := Economy.CRYSTAL_TYPES
	check(crystals.values().all(func(c: Dictionary) -> bool: return c.mana_total <= crystals.miststone.mana_total), "Miststone gives the most mana")
	check(crystals.miststone.mana_total > crystals.voidglass.mana_total * 3.0, "over three times what Voidglass does")
	check(crystals.voidglass.unit_value > crystals.miststone.unit_value * 10, "Voidglass pays over ten times Miststone")
	check(crystals.astral_heart.unit_value > crystals.miststone.unit_value * 30, "and an Astral Heart over thirty")


func _check_items() -> void:
	title("items")
	check(Economy.ITEMS.size() >= 18, "%d items" % Economy.ITEMS.size())
	var glyphs := {}
	var categories := {}
	for id: String in Economy.ITEMS:
		var item: Dictionary = Economy.ITEMS[id]
		glyphs[item.icon_glyph] = true
		categories[item.category] = true
		check(item.id == id and not item.name.is_empty() and Economy.RARITIES.has(item.rarity) and item.category in Economy.CATEGORIES
			and item.value is int and item.value > 0 and item.weight is float and item.weight > 0.0
			and item.max_stack is int and item.max_stack > 0 and item.description.length() > 20
			and item.uses.get_typed_builtin() == TYPE_STRING and not item.uses.is_empty() and "Merchant Sale" in item.uses
			and item.icon_glyph.length() == 1 and item.usable is bool and item.effect is Dictionary
			and item.usable == not item.effect.is_empty()
			and (item.usable == (item.category == "consumable" or item.effect.has("scroll")) or item.category == "forage"), "%s is complete" % id)
	for id: String in FINDS:
		var item := Economy.get_item(id)
		check(not item.is_empty() and item.rarity == FINDS[id][0] and item.value == FINDS[id][1], "%s is %s at %d g" % [id, FINDS[id][0], FINDS[id][1]])
	check(glyphs.size() == Economy.ITEMS.size(), "every item has its own glyph")
	check(categories.size() == Economy.CATEGORIES.size(), "every category is in use")
	check(Economy.get_item("nothing").is_empty() and Economy.sell_price("nothing", 3) == 0, "an unknown item is empty and worthless")
	check(Economy.sell_price("frag_voidglass", 3) == 570 and Economy.sell_price("frag_voidglass", -1) == 0, "prices multiply, never below 0")


func _check_forage() -> void:
	title("forage")
	check("forage" in Economy.CATEGORIES and Array(Economy.get_forage_items()) == FORAGE.keys(), "the seven wild finds, in order")
	check(Economy.get_forage_items().get_typed_builtin() == TYPE_STRING, "as a list of strings")
	for id: String in FORAGE:
		var item := Economy.get_item(id)
		var want: Array = FORAGE[id]
		check([item.name, item.rarity, item.value, item.weight, item.max_stack] == want.slice(0, 5) and item.category == "forage",
			"%s is %s at %d g, stacks to %d" % [want[0], want[1], want[2], want[4]])
		check(item.effect == want[5] and item.usable == not want[5].is_empty()
			and want[6].all(func(use: String) -> bool: return use in item.uses), "%s does as agreed" % want[0])
	var bag := _bag(1)
	var stacked := bag.add_item("duskberry_cluster", 12)
	check(stacked.added == 12 and bag.slots[0].qty == 10 and bag.slots[1].qty == 2 and is_equal_approx(bag.total_weight(), 2.4), "twelve Duskberries stack 10 and 2")
	var eaten := bag.use_at(0)
	check(eaten == {"heal": 10.0, "stamina": 35.0} and bag.slots[0].qty == 9, "eating one gives its effect and uses it up")
	eaten.heal = 999.0
	check(Economy.get_item("duskberry_cluster").effect.heal == 10.0, "without touching the table")
	bag.clear()
	bag.add_item("starbloom_lily", 1)
	check(bag.use_at(0).is_empty() and bag.slots[0].qty == 1, "a Starbloom Lily is not eaten")


func _check_treasures() -> void:
	title("castle treasures")
	for id: String in TREASURES:
		var item := Economy.get_item(id)
		check(not item.is_empty() and [item.rarity, item.category, item.value] == TREASURES[id] and not item.usable,
			"%s is a %s %s at %d g" % [id, TREASURES[id][0], TREASURES[id][1], TREASURES[id][2]])


func _check_crafted() -> void:
	title("brews and forbidden scrolls")
	for id: String in CRAFTED:
		var item := Economy.get_item(id)
		var want: Array = CRAFTED[id]
		check(not item.is_empty() and [item.name, item.category, item.rarity, item.value, item.weight, item.max_stack, item.effect] == want and item.usable,
			"%s is %s at %d g, stacks to %d" % [want[0], want[2], want[3], want[5]])
		var bag := _bag(1)
		bag.add_item(id, 2)
		check(bag.use_at(0) == want[6] and bag.slots[0].qty == 1 and bag.use_at(0) == want[6] and bag.used_slots() == 0, "each works once")
	var others := Economy.ITEMS.values().filter(func(item: Dictionary) -> bool: return item.category == "scroll" and not CRAFTED.has(item.id))
	check(others.size() == 6 and others.all(func(item: Dictionary) -> bool: return not item.usable), "the six older scrolls are still only for study")


func _check_stealing() -> void:
	title("stealing")
	var wanted := {"crystal": true, "relic": true, "scroll": true, "artifact": true, "forage": true, "consumable": false}
	for category: String in Economy.CATEGORIES:
		var ids := Economy.ITEMS.keys().filter(func(id: String) -> bool: return Economy.ITEMS[id].category == category)
		check(wanted.has(category) and not ids.is_empty() and ids.all(func(id: String) -> bool: return Economy.is_stealable(id) == wanted[category]),
			"%s: %s" % [category, "can be stolen" if wanted.get(category, false) else "is left alone"])
	check(not Economy.is_stealable("nothing") and not Economy.is_stealable(""), "what does not exist cannot be stolen")


func _check_satchels() -> void:
	title("satchels")
	var want := [[8, 12.0], [10, 16.0], [12, 21.0], [16, 28.0]]
	for tier in want.size():
		var bag := Inventory.new(tier)
		check(bag.max_slots == want[tier][0] and bag.max_weight == want[tier][1] and bag.slots.size() == bag.max_slots
			and bag.satchel_tier == tier, "%s: %d slots, %.0f weight" % [Economy.SATCHELS[tier].name, bag.max_slots, bag.max_weight])
	check(Inventory.new().max_slots == 10 and Inventory.new().max_weight == 16.0, "starts with Weathered Leather")
	check(Economy.SATCHELS[2].name == "Arcane Explorer's Pack" and Economy.SATCHELS[3].name == "Master Relic Satchel", "the finer two are named as in the design")
	check(Inventory.new(-4).satchel_tier == 0 and Inventory.new(99).satchel_tier == 3, "tiers are held to the four")
	var extra := [[1, 0, {}], [1, 0, {}], [2, 280, {"verdant_fragment": 2, "silverleaf_herb": 2}],
		[2, 680, {"aetherite_fragment": 2, "voidglass_fragment": 1, "starbloom_lily": 1}]]
	for tier in extra.size():
		var satchel := Economy.SATCHELS[tier]
		check([satchel.safe_slots, satchel.upgrade_cost, satchel.upgrade_materials] == extra[tier]
			and satchel.upgrade_materials.keys().all(func(id: String) -> bool: return not Economy.get_item(id).is_empty()),
			"tier %d: %d safe, %d g and materials that exist" % [tier, extra[tier][0], extra[tier][1]])
	check(Economy.DESIGN_NAMES.values().all(func(id: String) -> bool: return Economy.ITEMS.has(id))
		and not Economy.DESIGN_NAMES.keys().any(func(id: String) -> bool: return Economy.ITEMS.has(id)), "each design name stands for a real item")
	check(Economy.get_item("verdant_fragment").id == "frag_verdant_shard" and Economy.sell_price("voidglass_fragment", 2) == 380, "and is looked up and priced as it")


func _check_adding() -> void:
	title("adding")
	var bag := _bag(1)
	check(bag.used_slots() == 0 and bag.total_weight() == 0.0 and bag.total_value() == 0 and bag.total_item_count() == 0, "starts empty")
	check(bag.add_item("frag_miststone", 10) == {"added": 10, "leftover": 0, "stacked": false, "reason": ""}, "ten Miststone fit")
	check(heard == [["added", "frag_miststone", 10, false], ["changed"]], "and are announced")
	heard.clear()
	check(bag.add_item("frag_miststone", 5) == {"added": 5, "leftover": 0, "stacked": true, "reason": ""}, "five more stack")
	check(heard == [["added", "frag_miststone", 5, true], ["changed"]], "and are announced as stacked")
	check(bag.slots[0] == {"item_id": "frag_miststone", "qty": 12} and bag.slots[1] == {"item_id": "frag_miststone", "qty": 3}, "12 in the first slot, 3 in the next")
	check(bag.used_slots() == 2 and bag.total_weight() == 9.0 and bag.total_value() == 180 and bag.total_item_count() == 15, "2 slots, 9.0 weight, 180 g, 15 items")
	heard.clear()
	check(bag.add_item("nothing", 2) == {"added": 0, "leftover": 2, "stacked": false, "reason": Inventory.UNKNOWN_ITEM}, "an unknown item is refused")
	check(bag.add_item("ash_scroll", 0).reason == Inventory.BAD_QUANTITY and bag.add_item("ash_scroll", -3).added == 0, "so is none, or fewer")
	check(heard.is_empty() and bag.total_item_count() == 15, "without a sound")
	var copy := bag.snapshot()
	copy[0].qty = 99
	check(copy.size() == 10 and bag.slots[0].qty == 12, "a snapshot is a copy of every slot")
	bag.clear()
	check(bag.used_slots() == 0 and bag.slots.size() == 10 and heard == [["changed"]], "clear() empties it and says so once")


func _check_limits() -> void:
	title("limits")
	var bag := _bag(1)
	# 16.0 / 1.4 is 11.4 Voidglass.
	check(bag.add_item("frag_voidglass", 20) == {"added": 11, "leftover": 9, "stacked": false, "reason": Inventory.TOO_HEAVY}, "weight stops the 12th Voidglass")
	check(heard == [["added", "frag_voidglass", 11, false], ["blocked", "frag_voidglass", Inventory.TOO_HEAVY], ["changed"]], "announced as added, then blocked")
	check(bag.total_weight() == 15.4 and bag.used_slots() == 2, "15.4 of 16.0 in 2 slots")
	check(bag.is_full_for("frag_voidglass") and not bag.is_full_for("frag_miststone"), "one Miststone would still fit")
	check(bag.is_full_for("frag_miststone", 2) and bag.is_full_for("nothing"), "two would not, nor an unknown item")
	check(bag.add_item("frag_miststone").added == 1 and bag.total_weight() == 16.0, "filled to exactly 16.0")
	heard.clear()
	check(bag.add_item("ash_scroll") == {"added": 0, "leftover": 1, "stacked": false, "reason": Inventory.TOO_HEAVY}, "then nothing more")
	check(heard == [["blocked", "ash_scroll", Inventory.TOO_HEAVY]], "announced only as blocked")

	bag = _bag(0)
	var light: Array[String] = ["ash_scroll", "river_charm", "mana_phial", "frag_miststone", "lapis_scroll", "moss_tonic", "frag_verdant_shard", "frag_aetherite"]
	for id in light:
		bag.add_item(id)
	check(bag.used_slots() == 8 and bag.total_weight() < 12.0, "eight kinds fill eight slots with weight to spare")
	check(bag.add_item("pilgrim_bell") == {"added": 0, "leftover": 1, "stacked": false, "reason": Inventory.NO_SLOTS}, "a ninth kind has no slot")
	check(bag.add_item("ash_scroll", 7) == {"added": 5, "leftover": 2, "stacked": true, "reason": Inventory.NO_SLOTS}, "a stack tops up to 6, 2 left over")

	# Whatever is thrown at it, both limits hold and nothing vanishes.
	var rng := RandomNumberGenerator.new()
	rng.seed = 144
	var wrong := 0
	for k in 3000:
		if k % 60 == 0:
			bag = Inventory.new(rng.randi_range(0, 3))
		var id: String = Economy.ITEMS.keys()[rng.randi_range(0, Economy.ITEMS.size() - 1)]
		var qty := rng.randi_range(1, 9)
		var count := bag.total_item_count()
		var fits := not bag.is_full_for(id, qty)
		var got := bag.add_item(id, qty)
		wrong += int(got.added + got.leftover != qty or bag.total_item_count() != count + got.added or fits != (got.leftover == 0))
		wrong += int(bag.total_weight() > bag.max_weight + 0.001 or bag.slots.size() != bag.max_slots)
		if k % 3 == 0:
			bag.remove_at(rng.randi_range(0, bag.max_slots - 1), rng.randi_range(1, 4))
		if k % 7 == 0:
			bag.move_or_swap(rng.randi_range(0, bag.max_slots - 1), rng.randi_range(0, bag.max_slots - 1))
		for slot in bag.slots:
			wrong += int(not slot.is_empty() and (slot.qty < 1 or slot.qty > Economy.ITEMS[slot.item_id].max_stack))
	check(wrong == 0, "3000 random finds break no limit and lose nothing")


func _check_moving() -> void:
	title("moving and dropping")
	var bag := _bag(3)
	bag.add_item("ash_scroll", 6)
	bag.add_item("river_charm", 2)
	heard.clear()
	check(bag.move_or_swap(0, 1) and bag.slots[0].item_id == "river_charm" and bag.slots[1].item_id == "ash_scroll", "two kinds swap")
	check(bag.move_or_swap(1, 5) and bag.slots[1].is_empty() and bag.slots[5].qty == 6, "an empty slot takes the stack")
	check(heard == [["changed"], ["changed"]], "each move is announced once")
	check(not bag.move_or_swap(1, 0) and not bag.move_or_swap(0, 0) and not bag.move_or_swap(0, 16) and not bag.move_or_swap(-1, 0) and heard.size() == 2,
		"empty, same or missing slots do nothing")
	bag.add_item("ash_scroll", 4)
	check(bag.slots[1].qty == 4, "a new stack takes the first gap")
	bag.remove_at(5, 3)
	check(bag.move_or_swap(1, 5) and bag.slots[5].qty == 6 and bag.slots[1].qty == 1, "4 onto 3 makes 6 and leaves 1")
	check(bag.move_or_swap(1, 5) and bag.slots[1].qty == 6 and bag.slots[5].qty == 1, "onto a full stack, they swap")
	check(bag.move_or_swap(0, 2) and bag.remove_at(1, 2).qty == 2 and bag.move_or_swap(5, 1) and bag.slots[5].is_empty(), "a stack poured out whole leaves its slot empty")
	heard.clear()
	check(bag.remove_at(1, 2) == {"item_id": "ash_scroll", "qty": 2} and bag.slots[1].qty == 3, "drops 2 of 5")
	check(heard == [["removed", "ash_scroll", 2], ["changed"]], "and says so")
	check(bag.remove_at(1, 99) == {"item_id": "ash_scroll", "qty": 3} and bag.slots[1].is_empty(), "drops no more than there are")
	heard.clear()
	var none := {"item_id": "", "qty": 0}
	check(bag.remove_at(1) == none and bag.remove_at(-1) == none and bag.remove_at(16) == none and bag.remove_at(2, 0) == none and heard.is_empty(),
		"nothing there, nothing dropped")


func _check_using() -> void:
	title("using")
	var bag := _bag(1)
	bag.add_item("mana_phial", 2)
	bag.add_item("moss_tonic")
	bag.add_item("pilgrim_bell")
	heard.clear()
	var effect := bag.use_at(0)
	check(effect == {"mana": 35.0} and bag.slots[0].qty == 1, "a Mana Phial gives 35 mana and is spent")
	check(heard == [["removed", "mana_phial", 1], ["changed"]], "and says so")
	effect.mana = 999.0
	check(bag.use_at(0) == {"mana": 35.0} and bag.slots[0].is_empty(), "the last one empties the slot")
	effect = bag.use_at(1)
	check(effect.get("stamina", 0.0) > 0.0 and effect.get("health", 0.0) > 0.0, "a Moss Tonic gives stamina and health")
	heard.clear()
	check(bag.use_at(2).is_empty() and bag.slots[2].qty == 1, "a bell cannot be drunk")
	check(bag.use_at(0).is_empty() and bag.use_at(-1).is_empty() and bag.use_at(50).is_empty() and heard.is_empty(), "nor can an empty or missing slot")


func _check_sorting() -> void:
	title("sorting")
	var bag := _bag(3)
	for id: String in ["ash_scroll", "frag_astral_heart", "river_charm", "wax_grimoire", "void_prism", "frag_aetherite", "lapis_scroll", "frag_voidglass"]:
		bag.add_item(id)
	# Two part stacks, which a sort should merge.
	bag.slots[12] = {"item_id": "ash_scroll", "qty": 3}
	var weight := bag.total_weight()
	var value := bag.total_value()
	heard.clear()
	bag.sort_by_value()
	var by_value := ["frag_astral_heart", "void_prism", "frag_voidglass", "lapis_scroll", "frag_aetherite", "wax_grimoire", "river_charm", "ash_scroll"]
	check(_ids(bag) == by_value, "by value, dearest first")
	check(bag.slots[7].qty == 4 and bag.used_slots() == 8 and bag.slots[8].is_empty(), "part stacks merge, gaps close")
	check(bag.total_weight() == weight and bag.total_value() == value and heard == [["changed"]], "nothing gained or lost, announced once")
	var sorted := bag.snapshot()
	bag.move_or_swap(0, 9)
	bag.move_or_swap(3, 5)
	bag.sort_by_value()
	check(bag.snapshot() == sorted, "the same whatever the order before")

	bag = _bag(3)
	for id: String in ["frag_miststone", "frag_verdant_shard", "aether_focus", "frag_voidglass", "moss_tonic", "frag_aetherite", "floppy_cipher"]:
		bag.add_item(id)
	bag.sort_by_rarity()
	check(_ids(bag) == ["floppy_cipher", "frag_voidglass", "aether_focus", "frag_aetherite", "frag_verdant_shard", "moss_tonic", "frag_miststone"],
		"by rarity, then dearest first")


func _check_resizing() -> void:
	title("changing satchel")
	var bag := _bag(3)
	bag.add_item("frag_miststone", 12)
	bag.move_or_swap(0, 15)
	heard.clear()
	check(bag.set_satchel_tier(0) and bag.max_slots == 8 and bag.slots.size() == 8 and bag.slots[0].qty == 12, "a smaller satchel takes the far slot along")
	check(heard == [["changed"]], "and says so")
	check(bag.set_satchel_tier(2) and bag.slots.size() == 12 and bag.total_item_count() == 12, "a larger one keeps the load")
	bag.add_item("frag_voidglass", 9)
	heard.clear()
	check(not bag.set_satchel_tier(1) and bag.satchel_tier == 2 and bag.total_item_count() == 21 and heard.is_empty(), "too heavy for the smaller one, nothing changes")
	bag = _bag(1)
	for id: String in ["ash_scroll", "river_charm", "mana_phial", "frag_miststone", "lapis_scroll", "moss_tonic", "frag_verdant_shard", "frag_aetherite", "pilgrim_bell"]:
		bag.add_item(id)
	check(not bag.set_satchel_tier(0) and bag.used_slots() == 9, "nor do nine kinds go into eight slots")


func _check_safe_pocket() -> void:
	title("safe pocket")
	for tier in 4:
		check(Inventory.new(tier).safe_pocket_capacity() == [1, 1, 2, 2][tier] and Inventory.new(tier).safe_pocket.is_empty(), "satchel %d has room for %d" % [tier, [1, 1, 2, 2][tier]])
	var bag := _bag(1)
	bag.add_item("frag_voidglass", 6)
	bag.add_item("ash_scroll", 2)
	heard.clear()
	check(bag.move_to_safe_pocket(0) == {"ok": true, "reason": "", "moved": 6} and bag.safe_pocket == [{"item_id": "frag_voidglass", "qty": 6}] and bag.slots[0].is_empty(), "a whole stack goes in")
	check(heard == [["changed"]], "announced once")
	check(is_equal_approx(bag.total_weight(), 0.8) and bag.used_slots() == 1 and bag.total_item_count() == 2, "and no longer weighs on the satchel")
	heard.clear()
	check(bag.move_to_safe_pocket(1) == {"ok": false, "reason": Inventory.NO_SLOTS, "moved": 0} and bag.slots[1].qty == 2 and bag.safe_pocket.size() == 1, "a second kind has no place")
	var none := {"ok": false, "reason": Inventory.EMPTY_SLOT, "moved": 0}
	check(bag.move_to_safe_pocket(0) == none and bag.move_to_safe_pocket(-1) == none and bag.move_to_safe_pocket(10) == none, "nor is there anything in an empty or missing slot")
	check(bag.move_from_safe_pocket(1) == none and bag.move_from_safe_pocket(-1) == none and heard.is_empty(), "or past the end of the pocket, all without a sound")
	check(bag.move_from_safe_pocket(0) == {"ok": true, "reason": "", "moved": 6} and bag.safe_pocket.is_empty() and bag.slots[0] == {"item_id": "frag_voidglass", "qty": 6} and heard == [["changed"]], "it comes back out whole")

	bag = _bag(1)
	bag.add_item("ash_scroll", 4)
	bag.move_to_safe_pocket(0)
	bag.add_item("ash_scroll", 5)
	check(bag.move_to_safe_pocket(0) == {"ok": true, "reason": Inventory.NO_SLOTS, "moved": 2} and bag.safe_pocket[0].qty == 6 and bag.slots[0].qty == 3, "a stack there tops up to 6, 3 stay behind")
	check(not bag.move_to_safe_pocket(0).ok and bag.slots[0].qty == 3, "and then it is full")

	# Voidglass at 1.4 each: 7.0 left in the satchel takes 5 of 6.
	bag = _bag(1)
	bag.add_item("frag_voidglass", 6)
	bag.move_to_safe_pocket(0)
	bag.add_item("frag_miststone", 15)
	check(bag.move_from_safe_pocket(0) == {"ok": true, "reason": Inventory.TOO_HEAVY, "moved": 5} and bag.safe_pocket[0].qty == 1 and bag.total_weight() == 16.0, "what is too heavy to take out stays in")
	check(bag.move_from_safe_pocket(0) == {"ok": false, "reason": Inventory.TOO_HEAVY, "moved": 0} and bag.safe_pocket[0].qty == 1, "none of it, when the satchel is full")
	bag = _bag(0)
	bag.add_item("scroll_chain_surge")
	bag.move_to_safe_pocket(0)
	for id: String in ["ash_scroll", "river_charm", "mana_phial", "frag_miststone", "lapis_scroll", "moss_tonic", "frag_verdant_shard", "frag_aetherite"]:
		bag.add_item(id)
	check(bag.move_from_safe_pocket(0) == {"ok": false, "reason": Inventory.NO_SLOTS, "moved": 0} and bag.safe_pocket.size() == 1, "nor into eight full slots")

	bag = _bag(2)
	for id: String in ["ash_scroll", "river_charm", "mana_phial"]:
		bag.add_item(id)
	check(bag.move_to_safe_pocket(0).ok and bag.move_to_safe_pocket(1).ok and not bag.move_to_safe_pocket(2).ok and bag.safe_pocket.size() == 2, "a better satchel keeps two")
	heard.clear()
	check(not bag.set_satchel_tier(1) and bag.satchel_tier == 2 and bag.safe_pocket.size() == 2 and heard.is_empty(), "and cannot be swapped for one that keeps fewer")
	var before := bag.safe_pocket.duplicate(true)
	bag.sort_by_value()
	bag.clear()
	check(bag.safe_pocket == before, "sorting and clearing leave the pocket alone")

	var other := _bag(2)
	check(other.load_safe_pocket(before) and other.safe_pocket == before and heard == [["changed"]], "another satchel can be given the same pocket")
	other.safe_pocket[0].qty = 5
	check(before[0].qty == 1, "as a copy")
	other = _bag(1)
	var bad: Array[Array] = [[{"item_id": "nothing", "qty": 1}], [{"item_id": "ash_scroll", "qty": 7}], [{"item_id": "ash_scroll", "qty": 0}], [{}], before]
	check(bad.all(func(stacks: Array) -> bool: return not other.load_safe_pocket(Array(stacks, TYPE_DICTIONARY, "", null))) and other.safe_pocket.is_empty() and heard.is_empty(), "but not one it could never hold")


## Whatever is moved about, the satchel and the pocket together hold exactly what went in.
func _check_safe_pocket_random() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var wrong := 0
	var moves := 0
	var bag: Inventory
	var held := {}
	for k in 4000:
		if k % 80 == 0:
			bag = Inventory.new(rng.randi_range(0, 3))
			held = {}
		match rng.randi_range(0, 5):
			0, 1:
				var id: String = Economy.ITEMS.keys()[rng.randi_range(0, Economy.ITEMS.size() - 1)]
				held[id] = held.get(id, 0) + bag.add_item(id, rng.randi_range(1, 9)).added
			2, 3:
				moves += bag.move_to_safe_pocket(rng.randi_range(-1, bag.max_slots)).moved
			4:
				moves += bag.move_from_safe_pocket(rng.randi_range(-1, 2)).moved
			5:
				var taken := bag.take_stealable_from_main_satchel(rng)
				if not taken.is_empty():
					held[taken.id] -= taken.qty
		var found := {}
		for stack: Dictionary in bag.slots + bag.safe_pocket:
			if not stack.is_empty():
				found[stack.item_id] = found.get(stack.item_id, 0) + stack.qty
				wrong += int(stack.qty < 1 or stack.qty > Economy.ITEMS[stack.item_id].max_stack)
		for id: String in held:
			wrong += int(held[id] != found.get(id, 0))
		for id: String in found:
			wrong += int(not held.has(id))
		wrong += int(bag.safe_pocket.size() > bag.safe_pocket_capacity() or bag.total_weight() > bag.max_weight + 0.001)
	check(wrong == 0 and moves > 500, "4000 random moves lose and copy nothing, %d items moved" % moves)


func _check_defeat() -> void:
	title("defeat")
	var bag := _bag(2)
	bag.add_item("floppy_cipher")
	bag.add_item("ash_scroll", 3)
	bag.add_item("mana_phial", 2)
	bag.move_to_safe_pocket(0)
	heard.clear()
	var fall := bag.forfeit_main_satchel_on_defeat()
	check(fall == {"lost_items": [{"item_id": "ash_scroll", "qty": 3}, {"item_id": "mana_phial", "qty": 2}], "kept_safe_pocket": [{"item_id": "floppy_cipher", "qty": 1}]},
		"says what was lost and what was kept")
	check(bag.used_slots() == 0 and bag.slots.size() == 12 and bag.safe_pocket == [{"item_id": "floppy_cipher", "qty": 1}] and bag.satchel_tier == 2, "the satchel is empty, the pocket is not")
	check(heard == [["changed"]], "announced once")
	fall.kept_safe_pocket[0].qty = 99
	check(bag.safe_pocket[0].qty == 1, "the report is a copy")
	check(bag.forfeit_main_satchel_on_defeat().lost_items.is_empty() and bag.safe_pocket.size() == 1, "a second fall takes nothing more")


func _check_theft() -> void:
	title("theft")
	var bag := _bag(1)
	bag.add_item("floppy_cipher")
	bag.move_to_safe_pocket(0)
	bag.add_item("mana_phial", 2)
	heard.clear()
	check(bag.take_stealable_from_main_satchel().is_empty() and bag.take_stealable_from_main_satchel(RandomNumberGenerator.new()).is_empty() and heard.is_empty(), "bottles and the safe pocket are never touched")
	bag.add_item("ash_scroll", 3)
	bag.add_item("frag_voidglass", 2)
	heard.clear()
	check(bag.take_stealable_from_main_satchel() == {"id": "frag_voidglass", "name": "Voidglass Fragment", "rarity": "epic", "qty": 1} and bag.slots[2].qty == 1, "exactly one of the dearest goes")
	check(heard == [["removed", "frag_voidglass", 1], ["changed"]], "and is announced")
	var rng := RandomNumberGenerator.new()
	var seen := {}
	var wrong := 0
	for k in 200:
		rng.seed = k
		var load := bag.snapshot()
		var taken := bag.take_stealable_from_main_satchel(rng)
		seen[taken.id] = seen.get(taken.id, 0) + 1
		wrong += int(taken.qty != 1 or bag.total_item_count() != 5 or bag.safe_pocket.size() != 1)
		bag.slots = load
	check(wrong == 0 and seen.size() == 2 and seen.values().min() > 60, "with an rng either stack may be hit: %s" % [seen])
	while not bag.take_stealable_from_main_satchel(rng).is_empty():
		pass
	check(_ids(bag) == ["mana_phial"] and bag.safe_pocket == [{"item_id": "floppy_cipher", "qty": 1}], "robbed blind, the phials and the pocket are left")


func _check_upgrading() -> void:
	title("upgrading")
	var bag := _bag(1)
	bag.add_item("frag_miststone", 12)
	bag.add_item("moonbone_idol")
	bag.move_to_safe_pocket(1)
	heard.clear()
	check(not bag.upgrade_satchel_tier(1) and not bag.upgrade_satchel_tier(0) and not bag.upgrade_satchel_tier(4) and not bag.upgrade_satchel_tier(-1) and bag.satchel_tier == 1 and heard.is_empty(), "only a better satchel is an upgrade")
	check(bag.upgrade_satchel_tier(2) and bag.max_slots == 12 and bag.max_weight == 21.0 and bag.safe_pocket_capacity() == 2 and heard == [["changed"]], "the next one has more of everything")
	check(bag.total_item_count() == 12 and bag.safe_pocket == [{"item_id": "moonbone_idol", "qty": 1}], "and keeps the load and the pocket")
	check(bag.upgrade_satchel_tier(3) and bag.max_slots == 16, "up to the best")


func _check_chests() -> void:
	title("chests")
	check(Economy.CHESTS.keys() == CHEST_ORDER, "one table for each region")
	var rng := RandomNumberGenerator.new()
	var worth: Array[float] = []
	for tier in CHEST_ORDER:
		var table: Dictionary = Economy.CHESTS[tier].items
		var wrong := 0
		for id: String in table:
			wrong += int(not Economy.ITEMS.has(id) or table[id][0] < 1 or table[id][1] < 1 or table[id][1] > Economy.ITEMS[id].max_stack)
		check(wrong == 0, "%s lists only real items, in amounts that stack" % tier)
		var total := 0
		var seen := {}
		for k in ROLLS:
			rng.seed = k
			var loot := Economy.roll_chest_loot(tier, rng)
			rng.seed = k
			wrong += int(loot != Economy.roll_chest_loot(tier, rng) or loot.size() < 2 or loot.size() > 4)
			var here := {}
			for drop in loot:
				here[drop.item_id] = true
				wrong += int(drop.keys() != ["item_id", "qty"] or not table.has(drop.item_id) or drop.qty < 1 or drop.qty > table[drop.item_id][1])
				total += Economy.sell_price(drop.item_id, drop.qty)
			wrong += int(here.size() != loot.size())
			seen.merge(here)
		worth.append(total / float(ROLLS))
		check(wrong == 0, "%d chests hold 2 to 4 different finds and repeat from their seed" % ROLLS)
		check(seen.size() == table.size(), "all %d finds turn up, %.0f g on average" % [table.size(), worth.back()])
	check(worth[0] < worth[1] and worth[1] < worth[2] and worth[2] < worth[3], "the more dangerous the place, the richer the chest")
	check(Economy.roll_chest_loot("nowhere", rng).is_empty(), "an unknown chest is empty")


func _check_ledger() -> void:
	title("stash and gold")
	var ledger := Economy.ExpeditionLedger.new(false)
	check(ledger.gold == 0 and ledger.expeditions_completed == 0 and ledger.stash.is_empty() and ledger.satchel_tier == Economy.STARTING_SATCHEL, "a new ledger is blank")
	var bag := _bag(1)
	bag.add_item("frag_miststone", 14)
	bag.add_item("frag_voidglass", 2)
	bag.add_item("mana_phial")
	# 14 x 12 + 2 x 190 + 45
	check(ledger.bank_expedition(bag) == {"items_secured": 17, "estimated_value": 593, "total_gold": 0, "total_stash_value": 593, "saved": false},
		"banks 17 items worth 593 g")
	check(ledger.stash == {"frag_miststone": 14, "frag_voidglass": 2, "mana_phial": 1} and ledger.expeditions_completed == 1, "all in the stash")
	check(bag.used_slots() == 0 and bag.total_weight() == 0.0 and bag.slots.size() == 10, "the satchel is empty and still the same size")
	bag.add_item("frag_miststone", 2)
	var second := ledger.bank_expedition(bag)
	check(second.estimated_value == 24 and second.total_stash_value == 617 and ledger.stash.frag_miststone == 16, "a second trip adds to it")
	check(ledger.sell_item("frag_miststone", 6) == {"sold": 6, "earned": 72, "total_gold": 72} and ledger.stash.frag_miststone == 10, "sells 6 for 72 g")
	check(ledger.sell_item("frag_voidglass", 50) == {"sold": 2, "earned": 380, "total_gold": 452} and not ledger.stash.has("frag_voidglass"), "sells no more than there are")
	var nothing := {"sold": 0, "earned": 0, "total_gold": 452}
	check(ledger.sell_item("floppy_cipher") == nothing and ledger.sell_item("mana_phial", -2) == nothing and ledger.sell_item("nothing") == nothing, "cannot sell what is not there")
	check(ledger.sell_all_stash() == {"sold": 11, "earned": 165, "total_gold": 617} and ledger.stash.is_empty(), "sells the rest for 165 g")
	check(ledger.sell_all_stash() == {"sold": 0, "earned": 0, "total_gold": 617} and ledger.stash_value() == 0, "and then there is nothing to sell")
	ledger.set_satchel_tier(9)
	check(ledger.satchel_tier == 3 and Inventory.new(ledger.satchel_tier).max_slots == 16, "its tier picks the next satchel")


func _check_stash_helpers() -> void:
	title("paying from the stash")
	var ledger := Economy.ExpeditionLedger.new(false)
	check(ledger.unlocked_spells == STARTERS and ledger.staff_focus_tier == 0 and ledger.oracle_reputation.is_empty() and ledger.safe_pocket.is_empty(), "a new wizard knows three spells and no Oracle")
	ledger.unlocked_spells.append("phase_blink")
	check(Economy.ExpeditionLedger.new(false).unlocked_spells == STARTERS, "each ledger has its own")
	ledger.gold = 100
	check(ledger.spend_gold(60) and ledger.gold == 40 and not ledger.spend_gold(41) and ledger.gold == 40, "gold is spent only if there is enough")
	check(not ledger.spend_gold(-5) and ledger.spend_gold(0) and ledger.gold == 40 and ledger.spend_gold(40) and ledger.gold == 0, "never less than none, and down to the last coin")
	ledger.add_to_stash("silverleaf_herb", 3)
	ledger.add_to_stash("verdant_fragment", 2)
	ledger.add_to_stash("nothing", 2)
	ledger.add_to_stash("ash_scroll", 0)
	ledger.add_to_stash("ash_scroll", -4)
	check(ledger.stash == {"silverleaf_herb": 3, "frag_verdant_shard": 2}, "what goes in is real, and under its catalog id")
	check(ledger.count_in_stash("frag_verdant_shard") == 2 and ledger.count_in_stash("verdant_fragment") == 2 and ledger.count_in_stash("nothing") == 0, "counted under either name")
	check(ledger.has_stash_items(Economy.SATCHELS[2].upgrade_materials) and not ledger.has_stash_items(Economy.SATCHELS[3].upgrade_materials) and ledger.has_stash_items({}), "it knows which satchel it could pay for")
	check(not ledger.consume_stash_items({"silverleaf_herb": 1, "starbloom_lily": 1}) and ledger.stash == {"silverleaf_herb": 3, "frag_verdant_shard": 2}, "with one thing missing nothing is taken")
	check(not ledger.consume_stash_items({"verdant_fragment": 1, "frag_verdant_shard": 2}) and not ledger.consume_stash_items({"silverleaf_herb": -1}) and ledger.count_in_stash("silverleaf_herb") == 3, "nor by asking under two names, or for less than none")
	check(ledger.consume_stash_items(Economy.SATCHELS[2].upgrade_materials) and ledger.stash == {"silverleaf_herb": 1}, "otherwise all of it is")
	check(not ledger.remove_from_stash("silverleaf_herb", 2) and not ledger.remove_from_stash("silverleaf_herb", 0) and not ledger.remove_from_stash("nothing", 1) and ledger.count_in_stash("silverleaf_herb") == 1, "taking too many, or none, takes none")
	check(ledger.remove_from_stash("silverleaf_herb", 1) and ledger.stash.is_empty(), "the last one leaves nothing behind")

	var bag := _bag(1)
	bag.add_item("void_prism")
	bag.add_item("ash_scroll", 2)
	bag.move_to_safe_pocket(0)
	check(ledger.bank_expedition(bag).items_secured == 2 and ledger.stash == {"ash_scroll": 2} and bag.safe_pocket.size() == 1, "banking leaves the safe pocket with the wizard")
	check(ledger.safe_pocket == [{"item_id": "void_prism", "qty": 1}], "and the ledger remembers it")
	bag.safe_pocket[0].qty = 9
	check(ledger.safe_pocket[0].qty == 1, "as a copy")


func _check_file() -> void:
	title("profile")
	var local := OS.get_environment("LOCALAPPDATA").replace("\\", "/")
	if not local.is_empty():
		check(Economy.default_profile_path() == local + "/1.44Floppy/expedition_profile.json", "lives in local app data")
	check(not Economy.default_profile_path().begins_with(ProjectSettings.globalize_path("res://").get_base_dir()), "outside the project")
	var folder := OS.get_temp_dir().path_join("floppy_economy_test_%d" % OS.get_process_id())
	var path := folder.path_join("deeper/profile.json")

	Economy.ExpeditionLedger.new(false, path).set_satchel_tier(2)
	check(not DirAccess.dir_exists_absolute(folder), "with persist off nothing is written")
	var ledger := Economy.ExpeditionLedger.new(true, path)
	var bag := _bag(1)
	bag.add_item("frag_aetherite", 3)
	bag.add_item("orchid_codex")
	check(ledger.bank_expedition(bag).saved and FileAccess.file_exists(path) and not FileAccess.file_exists(path + ".tmp"), "banking saves, and makes the folder")
	ledger.sell_item("frag_aetherite")
	ledger.set_satchel_tier(2)
	var again := Economy.ExpeditionLedger.new(true, path)
	check(again.gold == 85 and again.stash == {"frag_aetherite": 2, "orchid_codex": 1} and again.expeditions_completed == 1 and again.satchel_tier == 2, "reads back the same")
	check(again.gold is int and again.stash.frag_aetherite is int, "in whole numbers")

	DirAccess.rename_absolute(path, path + ".tmp")
	check(Economy.ExpeditionLedger.new(true, path).gold == 85, "survives a crash halfway through saving")
	_write(path, "{ not json")
	DirAccess.remove_absolute(path + ".tmp")
	check(Economy.ExpeditionLedger.new(true, path).gold == 0 and FileAccess.file_exists(path + ".bad"), "a broken file is set aside, not lost")
	_write(path, '{"gold": -50, "satchel_tier": 77, "expeditions_completed": "many", "stash": {"nothing": 4, "ash_scroll": 2, "river_charm": -1, "mana_phial": []}}')
	again = Economy.ExpeditionLedger.new(true, path)
	check(again.gold == 0 and again.satchel_tier == 3 and again.expeditions_completed == 0 and again.stash == {"ash_scroll": 2}, "nonsense in the file is ignored")

	for file in DirAccess.get_files_at(path.get_base_dir()):
		DirAccess.remove_absolute(path.get_base_dir().path_join(file))
	DirAccess.remove_absolute(path.get_base_dir())
	DirAccess.remove_absolute(folder)
	check(not DirAccess.dir_exists_absolute(folder), "the temp folder is gone")


func _check_profile_v2() -> void:
	title("profile, version 2")
	var folder := OS.get_temp_dir().path_join("floppy_economy_test_v2_%d" % OS.get_process_id())
	var path := folder.path_join("profile.json")
	DirAccess.make_dir_recursive_absolute(folder)
	_write(path, '{"version": 1, "gold": 140, "expeditions_completed": 3, "satchel_tier": 1, "stash": {"ash_scroll": 2}}')
	var ledger := Economy.ExpeditionLedger.new(true, path)
	check(ledger.gold == 140 and ledger.expeditions_completed == 3 and ledger.satchel_tier == 1 and ledger.stash == {"ash_scroll": 2}, "a version 1 file still reads")
	check(ledger.unlocked_spells == STARTERS and ledger.staff_focus_tier == 0 and ledger.safe_pocket.is_empty() and ledger.oracle_reputation.is_empty(), "with the new parts as for a new wizard")

	ledger.set_satchel_tier(2)
	ledger.unlocked_spells.append("aether_snare")
	ledger.staff_focus_tier = 2
	ledger.oracle_reputation = {"standing": 120, "wanted": true}
	var bag := _bag(2)
	bag.add_item("frag_voidglass", 3)
	bag.add_item("scroll_time_ward", 2)
	bag.move_to_safe_pocket(0)
	bag.move_to_safe_pocket(1)
	ledger.set_safe_pocket(bag.safe_pocket)
	var again := Economy.ExpeditionLedger.new(true, path)
	check(again.safe_pocket == bag.safe_pocket and again.safe_pocket[0].qty is int and _bag(2).load_safe_pocket(again.safe_pocket), "the safe pocket reads back and goes in a satchel")
	check(again.unlocked_spells == STARTERS + ["aether_snare"] and again.unlocked_spells.get_typed_builtin() == TYPE_STRING and again.staff_focus_tier == 2, "so do the spells and the staff focus")
	check(int(again.oracle_reputation.standing) == 120 and again.oracle_reputation.wanted == true, "and the standing")
	check(again.gold == 140 and again.stash == {"ash_scroll": 2} and again.satchel_tier == 2, "and all that was there before")
	check(JSON.parse_string(FileAccess.get_file_as_string(path)).version == 2, "as version 2")

	again.add_to_stash("frag_aetherite", 2)
	again.spend_gold(40)
	again.consume_stash_items({"ash_scroll": 2})
	again.remove_from_stash("aetherite_fragment", 1)
	ledger = Economy.ExpeditionLedger.new(true, path)
	check(ledger.gold == 100 and ledger.stash == {"frag_aetherite": 1}, "every payment is saved at once")
	DirAccess.remove_absolute(path)
	ledger.set_safe_pocket(bag.safe_pocket)
	check(not FileAccess.file_exists(path), "a pocket that did not change is not saved again")

	_write(path, '{"satchel_tier": 1, "safe_pocket": [{"item_id": "nothing", "qty": 1}, 7, {"qty": 2}, {"item_id": "ash_scroll", "qty": 8}, {"item_id": "void_prism", "qty": 1}, {"item_id": "river_charm", "qty": -2}], '
		+ '"unlocked_spells": ["phase_blink", 4, "", "phase_blink", "arcane_bolt"], "staff_focus_tier": 40, "oracle_reputation": [1]}')
	ledger = Economy.ExpeditionLedger.new(true, path)
	check(ledger.safe_pocket == [{"item_id": "ash_scroll", "qty": 6}] and ledger.stash == {"ash_scroll": 2, "void_prism": 1}, "what the pocket cannot hold goes to the stash")
	check(ledger.unlocked_spells == STARTERS + ["phase_blink"] and ledger.staff_focus_tier == 3 and ledger.oracle_reputation.is_empty(), "other nonsense is ignored")

	for file in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(file))
	DirAccess.remove_absolute(folder)
	check(not DirAccess.dir_exists_absolute(folder), "the temp folder is gone")


# Helpers

## A satchel whose signals are written to `heard`.
func _bag(tier: int) -> Inventory:
	var bag := Inventory.new(tier)
	heard.clear()
	bag.changed.connect(func() -> void: heard.append(["changed"]))
	bag.item_added.connect(func(id: String, qty: int, stacked: bool) -> void: heard.append(["added", id, qty, stacked]))
	bag.item_removed.connect(func(id: String, qty: int) -> void: heard.append(["removed", id, qty]))
	bag.capacity_blocked.connect(func(id: String, reason: String) -> void: heard.append(["blocked", id, reason]))
	return bag


func _ids(bag: Inventory) -> Array:
	return bag.slots.filter(func(slot: Dictionary) -> bool: return not slot.is_empty()).map(func(slot: Dictionary) -> String: return slot.item_id)


func _write(path: String, text: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text)
	file.close()


func _stamp(path: String) -> int:
	return FileAccess.get_modified_time(path) if FileAccess.file_exists(path) else -1


func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, what: String) -> void:
	print("  ok    " if ok else "  FAIL  ", what)
	checks += 1
	failures += int(not ok)
