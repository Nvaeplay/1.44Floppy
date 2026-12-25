extends RefCounted
## What the Sanctuary sells, sews, brews and teaches. Tables and static functions only: all
## state lives in what is passed in, so a server can serve every player with the same calls.
##
##   ledger   gold, stash {item_id: qty}, satchel_tier, unlocked_spells, staff_focus_tier
##   satchel  slots [{item_id, qty} or {}], and the CozyInventory methods if it has them. May be null
##   rep      a CozyReputation. Null counts as an Outsider
##
## Materials come from the stash first, then from the satchel. The safe pocket is never touched.
## Every service either happens whole or changes nothing, and saves the profile once.
## Costs use the catalog's item ids. The design's names, like aetherite_fragment, work as well.

const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")

## `min_rank` is a tier in CozyReputation.RANKS.
const SHOP_STOCK := {
	"moss_tonic": {"gold": 35, "min_rank": 0},
	"mana_phial": {"gold": 55, "min_rank": 0},
	"duskberry_cluster": {"gold": 25, "min_rank": 0},
	"scroll_astral_recall": {"gold": 240, "min_rank": 1},
}

## By satchel tier. Bought in order.
const BACKPACK_UPGRADES := {
	2: {"name": "Arcane Explorer's Pack", "slots": 14, "weight": 22.0, "safe_slots": 2, "gold": 280,
		"items": {"frag_verdant_shard": 2, "silverleaf_herb": 2}},
	3: {"name": "Master Relic Satchel", "slots": 18, "weight": 28.0, "safe_slots": 2, "gold": 680,
		"items": {"frag_aetherite": 2, "frag_voidglass": 1, "starbloom_lily": 1}},
}

const CRAFT_RECIPES := {
	"greater_salve": {"name": "Greater Herbal Salve", "gold": 15, "output": "greater_salve", "qty": 1,
		"items": {"silverleaf_herb": 2, "moonveil_shroom": 1}, "summary": "+65 HP"},
	"trail_elixir": {"name": "Trail Runner Elixir", "gold": 20, "output": "trail_elixir", "qty": 1,
		"items": {"duskberry_cluster": 2, "frag_verdant_shard": 1}, "summary": "+100 Stamina, 20 s buff"},
	"aether_draught": {"name": "Aether Mana Draught", "gold": 35, "output": "aether_draught", "qty": 1,
		"items": {"aether_fern": 1, "frag_miststone": 2}, "summary": "+65 Mana"},
	"deep_restorative": {"name": "Deep Gloomroot Tonic", "gold": 45, "output": "deep_restorative", "qty": 1,
		"items": {"gloomroot_tuber": 1, "starbloom_lily": 1}, "summary": "+45 HP, +45 Mana"},
	"ward_charm": {"name": "Sanctuary Ward Charm", "gold": 80, "output": "ward_charm", "qty": 1,
		"items": {"frag_voidglass": 1, "starbloom_lily": 1}, "summary": "6 s Aegis ward"},
}

## Holding the `tome` stands in for the rank. It is shown, not used up.
const SPELL_UNLOCKS := {
	"phase_blink": {"name": "Phase Blink", "mana": 16.0, "gold": 160, "min_rank": 0, "tome": "",
		"items": {"frag_aetherite": 2}},
	"aether_snare": {"name": "Aether Snare", "mana": 18.0, "gold": 220, "min_rank": 1, "tome": "oracle_codex_folio",
		"items": {"frag_aetherite": 2, "starbloom_lily": 1}},
	"starlight_nova": {"name": "Starlight Nova", "mana": 28.0, "gold": 360, "min_rank": 2, "tome": "astral_ward_grimoire",
		"items": {"frag_voidglass": 1, "oracle_codex_folio": 1}},
}

## Crafted in order. Each replaces the one before, so the bonuses do not add up.
const STAFF_FOCUSES := {
	1: {"name": "Aetherite Prism", "gold": 200, "items": {"frag_aetherite": 2},
		"max_mana_bonus": 15.0, "spell_cost_mult": 1.0, "siphon_speed_mult": 1.15},
	2: {"name": "Voidglass Conduit", "gold": 420, "items": {"frag_voidglass": 2, "aether_fern": 1},
		"max_mana_bonus": 30.0, "spell_cost_mult": 0.88, "siphon_speed_mult": 1.15},
	3: {"name": "Astral Heart Core", "gold": 850, "items": {"frag_astral_heart": 1, "frag_voidglass": 1},
		"max_mana_bonus": 50.0, "spell_cost_mult": 0.82, "siphon_speed_mult": 1.25},
}

## The Lectern gives the rank's discount only from Acolyte up. The other stations always do.
const LECTERN_DISCOUNT_RANK := 2

const UNKNOWN := "unknown"
const ALREADY_OWNED := "already_owned"
const NEEDS_PREVIOUS_TIER := "needs_previous_tier"
const RANK_TOO_LOW := "rank_too_low"
const NOT_ENOUGH_GOLD := "not_enough_gold"
const MISSING_ITEMS := "missing_items"
const SATCHEL_TOO_FULL := "satchel_too_full"
## The ledger has nowhere to keep what was asked for.
const PROFILE_UNSUPPORTED := "profile_unsupported"


# What it would cost. These change nothing, so a UI can call them to grey out its buttons.
# Each returns {ok, reason, gold_cost, items, missing_gold, missing_items}.

## `gold` is the price before `discount`, which leaves materials alone.
static func can_afford(gold: int, req_items: Dictionary, ledger, satchel, discount := 0.0) -> Dictionary:
	var cost := discounted(gold, discount)
	var items := {}
	for id: String in req_items:
		var known := Reputation.canonical_id(id)
		items[known] = items.get(known, 0) + int(req_items[id])
	var missing := {}
	for id: String in items:
		var short: int = items[id] - count_item(id, ledger, satchel)
		if short > 0:
			missing[id] = short
	var missing_gold := maxi(0, cost - int(ledger.gold))
	var reason := NOT_ENOUGH_GOLD if missing_gold > 0 else MISSING_ITEMS if not missing.is_empty() else ""
	return {"ok": reason.is_empty(), "reason": reason, "gold_cost": cost, "items": items,
		"missing_gold": missing_gold, "missing_items": missing}


static func quote_provision(item_id: String, ledger, satchel, rep) -> Dictionary:
	if not SHOP_STOCK.has(item_id):
		return _unknown()
	var blocked := RANK_TOO_LOW if _rank(rep) < SHOP_STOCK[item_id].min_rank else ""
	return _blocked(can_afford(provision_price(item_id, rep), {}, ledger, satchel), blocked)


static func quote_backpack(target_tier: int, ledger, satchel, rep) -> Dictionary:
	return _quote_tier(BACKPACK_UPGRADES, target_tier, "satchel_tier", ledger, satchel, _shop_discount(rep))


static func quote_recipe(recipe_id: String, ledger, satchel, rep) -> Dictionary:
	if not CRAFT_RECIPES.has(recipe_id):
		return _unknown()
	var recipe: Dictionary = CRAFT_RECIPES[recipe_id]
	return can_afford(recipe.gold, recipe.items, ledger, satchel, _shop_discount(rep))


static func quote_spell(spell_id: String, ledger, satchel, rep) -> Dictionary:
	if not SPELL_UNLOCKS.has(spell_id):
		return _unknown()
	var spell: Dictionary = SPELL_UNLOCKS[spell_id]
	var blocked := ""
	if not "unlocked_spells" in ledger:
		blocked = PROFILE_UNSUPPORTED
	elif spell_id in ledger.unlocked_spells:
		blocked = ALREADY_OWNED
	elif _rank(rep) < spell.min_rank and count_item(spell.tome, ledger, satchel) == 0:
		blocked = RANK_TOO_LOW
	return _blocked(can_afford(spell.gold, spell.items, ledger, satchel, _lectern_discount(rep)), blocked)


static func quote_staff_focus(target_tier: int, ledger, satchel, rep) -> Dictionary:
	return _quote_tier(STAFF_FOCUSES, target_tier, "staff_focus_tier", ledger, satchel, _lectern_discount(rep))


# The services. Each returns its quote plus {gold_spent, total_gold, saved} and what it gave.

## Bought one at a time. Goes in the satchel, or in the stash if it does not fit.
static func buy_provision(item_id: String, ledger, satchel, rep) -> Dictionary:
	var deal := quote_provision(item_id, ledger, satchel, rep)
	if deal.ok:
		_pay(deal, ledger, satchel)
		deal.merge(_give(item_id, 1, ledger, satchel))
	return _settle(deal, ledger)


## Resizes the satchel and remembers its tier.
static func upgrade_backpack(target_tier: int, ledger, satchel, rep) -> Dictionary:
	var deal := quote_backpack(target_tier, ledger, satchel, rep)
	if deal.ok and satchel != null and satchel.has_method("set_satchel_tier") and satchel.set_satchel_tier(target_tier) == false:
		_blocked(deal, SATCHEL_TOO_FULL)
	if deal.ok:
		_pay(deal, ledger, satchel)
		ledger.satchel_tier = target_tier
		deal.tier = target_tier
	return _settle(deal, ledger)


## Goes in the satchel, or in the stash if it does not fit.
static func craft_recipe(recipe_id: String, ledger, satchel, rep) -> Dictionary:
	var deal := quote_recipe(recipe_id, ledger, satchel, rep)
	if deal.ok:
		_pay(deal, ledger, satchel)
		deal.merge(_give(CRAFT_RECIPES[recipe_id].output, CRAFT_RECIPES[recipe_id].qty, ledger, satchel))
	return _settle(deal, ledger)


static func unlock_spell(spell_id: String, ledger, satchel, rep) -> Dictionary:
	var deal := quote_spell(spell_id, ledger, satchel, rep)
	if deal.ok:
		_pay(deal, ledger, satchel)
		ledger.unlocked_spells.append(spell_id)
		deal.spell_id = spell_id
	return _settle(deal, ledger)


static func upgrade_staff_focus(target_tier: int, ledger, satchel, rep) -> Dictionary:
	var deal := quote_staff_focus(target_tier, ledger, satchel, rep)
	if deal.ok:
		_pay(deal, ledger, satchel)
		ledger.staff_focus_tier = target_tier
		deal.tier = target_tier
	return _settle(deal, ledger)


## Hands over one relic. Returns what turn_in_relic() does, plus {item_id, saved}.
static func turn_in_oracle_relic(item_id: String, ledger, satchel, rep) -> Dictionary:
	var id := Reputation.canonical_id(item_id)
	var result := {"ok": false, "standing_gain": 0, "rank_up": false, "new_rank": rep.get_rank().name,
		"cleared_wanted": false, "reason": MISSING_ITEMS}
	if not Reputation.RELIC_STANDING.has(id) or count_item(id, ledger, satchel) > 0:
		result = rep.turn_in_relic(id)
	if result.ok:
		_take(id, 1, ledger, satchel)
		_remember(rep, ledger)
	result.item_id = id
	result.saved = result.ok and _save(ledger)
	return result


## Returns what pay_restitution_fine() does, plus {total_gold, saved}.
static func pay_oracle_fine(ledger, rep) -> Dictionary:
	var result: Dictionary = rep.pay_restitution_fine(ledger.gold)
	if result.ok:
		ledger.gold -= result.cost
		_remember(rep, ledger)
	result.total_gold = ledger.gold
	result.saved = result.ok and _save(ledger)
	return result


# Prices and counts

static func discounted(gold: int, discount: float) -> int:
	return roundi(maxi(gold, 0) * (1.0 - clampf(discount, 0.0, 1.0)))


## Never less than the merchant pays for one, or a trusted wizard could buy and sell for ever.
static func provision_price(item_id: String, rep) -> int:
	return maxi(discounted(SHOP_STOCK[item_id].gold, _shop_discount(rep)), Economy.sell_price(item_id))


## How many are in the stash and the satchel together.
static func count_item(item_id: String, ledger, satchel) -> int:
	var id := Reputation.canonical_id(item_id)
	var count := 0
	for key: String in ledger.stash:
		if Reputation.canonical_id(key) == id:
			count += int(ledger.stash[key])
	for slot: Dictionary in _slots(satchel):
		if not slot.is_empty() and _slot_id(slot) == id:
			count += int(slot.qty)
	return count


# Inner workings

static func _quote_tier(table: Dictionary, target: int, field: String, ledger, satchel, discount: float) -> Dictionary:
	if not table.has(target):
		return _unknown()
	var blocked := ""
	if not field in ledger:
		blocked = PROFILE_UNSUPPORTED
	elif target <= ledger.get(field):
		blocked = ALREADY_OWNED
	elif table.keys().any(func(tier: int) -> bool: return tier > ledger.get(field) and tier < target):
		blocked = NEEDS_PREVIOUS_TIER
	return _blocked(can_afford(table[target].gold, table[target].items, ledger, satchel, discount), blocked)


static func _unknown() -> Dictionary:
	return {"ok": false, "reason": UNKNOWN, "gold_cost": 0, "items": {}, "missing_gold": 0, "missing_items": {}}


## Refuses a quote for a reason that matters more than its price. Leaves it be if there is none.
static func _blocked(quote: Dictionary, reason: String) -> Dictionary:
	if not reason.is_empty():
		quote.ok = false
		quote.reason = reason
	return quote


static func _pay(deal: Dictionary, ledger, satchel) -> void:
	ledger.gold -= deal.gold_cost
	for id: String in deal.items:
		_take(id, deal.items[id], ledger, satchel)


## Call it only for what count_item() has found.
static func _take(id: String, qty: int, ledger, satchel) -> void:
	for key: String in ledger.stash.keys():
		if qty > 0 and Reputation.canonical_id(key) == id:
			var some := mini(qty, int(ledger.stash[key]))
			ledger.stash[key] -= some
			if ledger.stash[key] <= 0:
				ledger.stash.erase(key)
			qty -= some
	var slots := _slots(satchel)
	for k in range(slots.size() - 1, -1, -1):
		if qty > 0 and _slot_id(slots[k]) == id:
			var some := mini(qty, int(slots[k].qty))
			qty -= some
			if satchel.has_method("remove_at"):
				satchel.remove_at(k, some)
			elif some == int(slots[k].qty):
				slots[k] = {}
			else:
				slots[k].qty -= some


static func _give(item_id: String, qty: int, ledger, satchel) -> Dictionary:
	var packed := 0
	# Asked first, so that a full satchel does not announce a find it had to leave behind.
	if satchel != null and satchel.has_method("add_item") and not (satchel.has_method("is_full_for") and satchel.is_full_for(item_id, qty)):
		packed = qty - int(satchel.add_item(item_id, qty).leftover)
	if packed < qty:
		ledger.stash[item_id] = ledger.stash.get(item_id, 0) + qty - packed
	return {"item_id": item_id, "qty": qty, "to_satchel": packed, "to_stash": qty - packed}


static func _settle(deal: Dictionary, ledger) -> Dictionary:
	deal.gold_spent = deal.gold_cost if deal.ok else 0
	deal.total_gold = ledger.gold
	deal.saved = deal.ok and _save(ledger)
	return deal


## The profile keeps a copy of the standing, if it has a place for one.
static func _remember(rep, ledger) -> void:
	if "oracle_reputation" in ledger:
		ledger.oracle_reputation = rep.to_dict()


static func _save(ledger) -> bool:
	return ledger.has_method("save_profile") and ledger.save_profile() == true


static func _slots(satchel) -> Array:
	return satchel.slots if satchel != null else []


static func _slot_id(slot: Dictionary) -> String:
	return Reputation.canonical_id(slot.get("item_id", ""))


static func _rank(rep) -> int:
	return rep.get_rank().tier if rep != null else 0


static func _shop_discount(rep) -> float:
	return rep.get_shop_discount() if rep != null else 0.0


static func _lectern_discount(rep) -> float:
	return _shop_discount(rep) if _rank(rep) >= LECTERN_DISCOUNT_RANK else 0.0
