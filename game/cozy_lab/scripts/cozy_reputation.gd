extends RefCounted
## Where one wizard stands with the Oracles: standing, rank, and whether the Wardens want them.
## Pure state and rules, no nodes, so a server can keep one of these for each player.
##
## Only what a Warden saw is recorded here. A theft nobody witnessed is simply never reported.
## Gold is not held here. pay_restitution_fine() says what to take, the caller takes it.

## Lowest first. `min` is the standing that earns the rank.
const RANKS: Array[Dictionary] = [
	{"name": "Outsider", "min": 0, "discount": 0.0, "vault_access": false},
	{"name": "Seeker", "min": 100, "discount": 0.05, "vault_access": false},
	{"name": "Acolyte", "min": 250, "discount": 0.15, "vault_access": false},
	{"name": "Trusted", "min": 500, "discount": 0.25, "vault_access": true},
]

## What the Oracles take back, and the standing each brings.
const RELIC_STANDING := {
	"frag_miststone": 15, "frag_verdant_shard": 30, "frag_aetherite": 60, "frag_voidglass": 110,
	"frag_astral_heart": 220, "oracle_codex_folio": 120, "astral_ward_grimoire": 180,
	"sector_zero_astrolabe": 300, "floppy_cipher": 250,
}
## The design documents name fragments the other way round. Both spellings are understood.
const ALIASES := {
	"miststone_fragment": "frag_miststone", "verdant_fragment": "frag_verdant_shard",
	"aetherite_fragment": "frag_aetherite", "voidglass_fragment": "frag_voidglass",
	"astral_heart_fragment": "frag_astral_heart",
}
## A relic bringing this much standing also buys a pardon.
const PENANCE_STANDING := 100

const THEFT_STANDING := 65
const THEFT_BOUNTY_MIN := 120
const THEFT_BOUNTY_SHARE := 0.6
const ASSAULT_STANDING := 80
const ASSAULT_BOUNTY := 180
const DEFEAT_STANDING := 140
const DEFEAT_BOUNTY := 320

const NOT_WANTED := "not_wanted"
const NOT_ENOUGH_GOLD := "not_enough_gold"
const NOT_ACCEPTED := "not_accepted"

## Never below 0.
var standing: int = 0
var wanted: bool = false
## What it costs to be forgiven. 0 unless wanted.
var bounty_gold: int = 0
## Lifetime counts, which a pardon does not clear.
var offenses: int = 0
var relics_turned_in: int = 0


## The catalog's id for an item, whichever way it was spelled.
static func canonical_id(item_id: String) -> String:
	return ALIASES.get(item_id, item_id)


## `discount` and `vault_access` are what applies right now, so being wanted suspends both.
## `next_standing` is -1 at the highest rank.
func get_rank() -> Dictionary:
	var tier := _tier()
	return {"tier": tier, "name": RANKS[tier].name, "standing": standing,
		"next_standing": RANKS[tier + 1].min if tier + 1 < RANKS.size() else -1,
		"discount": get_shop_discount(), "vault_access": has_peaceful_vault_access(),
		"wanted": wanted, "bounty_gold": bounty_gold}


func has_peaceful_vault_access() -> bool:
	return not wanted and RANKS[_tier()].vault_access


func is_hostile_on_sight() -> bool:
	return wanted


func get_shop_discount() -> float:
	return 0.0 if wanted else RANKS[_tier()].discount


## A Warden saw something taken from a protected chest.
func record_witnessed_theft(item_value: int = 100) -> Dictionary:
	return _offend(THEFT_STANDING, maxi(THEFT_BOUNTY_MIN, int(item_value * THEFT_BOUNTY_SHARE)))


func record_guard_assault(defeated: bool = false) -> Dictionary:
	return _offend(DEFEAT_STANDING, DEFEAT_BOUNTY) if defeated else _offend(ASSAULT_STANDING, ASSAULT_BOUNTY)


## `cost` is what the caller must take, 0 if it was refused.
func pay_restitution_fine(gold_available: int) -> Dictionary:
	if not wanted:
		return {"ok": false, "cost": 0, "cleared_wanted": false, "reason": NOT_WANTED}
	if gold_available < bounty_gold:
		return {"ok": false, "cost": 0, "cleared_wanted": false, "reason": NOT_ENOUGH_GOLD}
	var cost := bounty_gold
	_pardon()
	return {"ok": true, "cost": cost, "cleared_wanted": true, "reason": ""}


## The caller takes the item away if this is `ok`. `new_rank` is the name of the rank now held.
func turn_in_relic(item_id: String) -> Dictionary:
	var gain: int = RELIC_STANDING.get(canonical_id(item_id), 0)
	var before := _tier()
	if gain == 0:
		return {"ok": false, "standing_gain": 0, "rank_up": false, "new_rank": RANKS[before].name,
			"cleared_wanted": false, "reason": NOT_ACCEPTED}
	standing += gain
	relics_turned_in += 1
	var cleared := wanted and gain >= PENANCE_STANDING
	if cleared:
		_pardon()
	return {"ok": true, "standing_gain": gain, "rank_up": _tier() > before, "new_rank": RANKS[_tier()].name,
		"cleared_wanted": cleared, "reason": ""}


func to_dict() -> Dictionary:
	return {"standing": standing, "wanted": wanted, "bounty_gold": bounty_gold, "offenses": offenses,
		"relics_turned_in": relics_turned_in}


## Takes what to_dict() gave, also after a trip through JSON. Missing or senseless values read as new.
func from_dict(d: Dictionary) -> void:
	standing = _whole(d.get("standing"))
	wanted = d.get("wanted") is bool and d.wanted
	bounty_gold = maxi(THEFT_BOUNTY_MIN, _whole(d.get("bounty_gold"))) if wanted else 0
	offenses = _whole(d.get("offenses"))
	relics_turned_in = _whole(d.get("relics_turned_in"))


func reset() -> void:
	from_dict({})


func _tier() -> int:
	var tier := 0
	while tier + 1 < RANKS.size() and standing >= RANKS[tier + 1].min:
		tier += 1
	return tier


## `standing_delta` is what was really lost, less than the full penalty near 0.
func _offend(penalty: int, bounty: int) -> Dictionary:
	var rank := _tier()
	var before := standing
	standing = maxi(0, standing - penalty)
	wanted = true
	bounty_gold += bounty
	offenses += 1
	return {"rank_changed": _tier() != rank, "wanted": wanted, "bounty_gold": bounty_gold,
		"standing_delta": standing - before}


func _pardon() -> void:
	wanted = false
	bounty_gold = 0


## JSON has only floats, and a file edited by hand may hold anything.
static func _whole(value: Variant) -> int:
	return int(clampf(value, 0.0, 1e12)) if value is float or value is int else 0
