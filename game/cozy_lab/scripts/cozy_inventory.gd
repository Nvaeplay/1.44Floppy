extends RefCounted
## The satchel. Each slot holds one stack, {item_id, qty}, or {} when empty.
## Two limits hold at once: slots and weight. Nothing is ever lost to a full bag, what does
## not fit is handed back as `leftover`.

const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")

## Anything in the satchel or its size changed. Sent last, once per call.
signal changed
signal item_added(item_id: String, qty: int, stacked: bool)
## Dropped or used. clear() sends only `changed`.
signal item_removed(item_id: String, qty: int)
## Some or all of a find did not fit. `reason` is NO_SLOTS or TOO_HEAVY.
signal capacity_blocked(item_id: String, reason: String)

const NO_SLOTS := "no_slots"
const TOO_HEAVY := "too_heavy"
const UNKNOWN_ITEM := "unknown_item"
const BAD_QUANTITY := "bad_quantity"
## Forgives float error when a bag is filled to the brim.
const SLACK := 0.0001

## Read these freely, but change them only through the functions below.
var slots: Array[Dictionary] = []
var satchel_tier := 0
var max_slots := 0
var max_weight := 0.0


func _init(tier := Economy.STARTING_SATCHEL) -> void:
	set_satchel_tier(tier)


## Tops up stacks of the same item, then fills empty slots, as far as both limits allow.
## `stacked` is true if any went onto a stack already there. `reason` is "" if all fitted.
func add_item(item_id: String, qty := 1) -> Dictionary:
	if not Economy.ITEMS.has(item_id):
		return {"added": 0, "leftover": maxi(qty, 0), "stacked": false, "reason": UNKNOWN_ITEM}
	if qty <= 0:
		return {"added": 0, "leftover": 0, "stacked": false, "reason": BAD_QUANTITY}
	var by_slots := _room_by_slots(item_id)
	var by_weight := _room_by_weight(item_id)
	var added := mini(qty, mini(by_slots, by_weight))
	var stacked := _place(item_id, added)
	var reason := ""
	if added < qty:
		reason = NO_SLOTS if by_slots <= by_weight else TOO_HEAVY
	if added > 0:
		item_added.emit(item_id, added, stacked)
	if added < qty:
		capacity_blocked.emit(item_id, reason)
	if added > 0:
		changed.emit()
	return {"added": added, "leftover": qty - added, "stacked": stacked, "reason": reason}


## Takes up to `qty` out of a slot. Returns the stack taken, {item_id: "", qty: 0} if none.
func remove_at(slot_idx: int, qty := 1) -> Dictionary:
	if not _holds(slot_idx) or qty <= 0:
		return {"item_id": "", "qty": 0}
	var slot := slots[slot_idx]
	var taken := {"item_id": slot.item_id, "qty": mini(qty, slot.qty)}
	slot.qty -= taken.qty
	if slot.qty == 0:
		slots[slot_idx] = {}
	item_removed.emit(taken.item_id, taken.qty)
	changed.emit()
	return taken


## Pours one stack onto another of the same item if there is space, and otherwise swaps the
## two slots. False if there is nothing to move.
func move_or_swap(from_idx: int, to_idx: int) -> bool:
	if not _holds(from_idx) or from_idx == to_idx or to_idx < 0 or to_idx >= slots.size():
		return false
	var from := slots[from_idx]
	var to := slots[to_idx]
	var space := 0
	if not to.is_empty() and to.item_id == from.item_id:
		space = Economy.ITEMS[to.item_id].max_stack - to.qty
	if space > 0:
		var moved := mini(space, from.qty)
		to.qty += moved
		from.qty -= moved
		if from.qty == 0:
			slots[from_idx] = {}
	else:
		slots[from_idx] = to
		slots[to_idx] = from
	changed.emit()
	return true


## Uses one and returns what it restores, such as {mana: 35.0}. {} if it cannot be used.
func use_at(slot_idx: int) -> Dictionary:
	if not _holds(slot_idx):
		return {}
	var item := Economy.get_item(slots[slot_idx].item_id)
	if not item.usable:
		return {}
	remove_at(slot_idx)
	return item.effect.duplicate()


## Dearest first, by the price of one. Part stacks are merged.
func sort_by_value() -> void:
	_sort(func(id: String) -> int: return Economy.sell_price(id))


## Rarest first, then dearest. Part stacks are merged.
func sort_by_rarity() -> void:
	_sort(func(id: String) -> int:
		return Economy.RARITIES[Economy.ITEMS[id].rarity].rank * 1000000 + Economy.sell_price(id))


func total_weight() -> float:
	var weight := 0.0
	for slot in slots:
		if not slot.is_empty():
			weight += Economy.ITEMS[slot.item_id].weight * slot.qty
	return snappedf(weight, 0.01)


func used_slots() -> int:
	var used := 0
	for slot in slots:
		used += int(not slot.is_empty())
	return used


func total_value() -> int:
	var value := 0
	for slot in slots:
		if not slot.is_empty():
			value += Economy.sell_price(slot.item_id, slot.qty)
	return value


func total_item_count() -> int:
	var count := 0
	for slot in slots:
		count += slot.get("qty", 0)
	return count


## True unless all of `qty` would fit.
func is_full_for(item_id: String, qty := 1) -> bool:
	if not Economy.ITEMS.has(item_id):
		return true
	return mini(_room_by_slots(item_id), _room_by_weight(item_id)) < qty


func clear() -> void:
	for k in slots.size():
		slots[k] = {}
	changed.emit()


## A copy of every slot in order, empty ones included.
func snapshot() -> Array[Dictionary]:
	return slots.duplicate(true)


## Changes to another satchel, 0 to 3. False, and nothing changes, if the load would not fit.
func set_satchel_tier(tier: int) -> bool:
	tier = clampi(tier, 0, Economy.SATCHELS.size() - 1)
	var satchel := Economy.SATCHELS[tier]
	if used_slots() > satchel.slots or total_weight() > satchel.weight + SLACK:
		return false
	satchel_tier = tier
	max_slots = satchel.slots
	max_weight = satchel.weight
	# Whatever sat past the new end moves into the gaps.
	var strays := slots.slice(max_slots).filter(func(slot: Dictionary) -> bool: return not slot.is_empty())
	slots.resize(max_slots)
	for stray: Dictionary in strays:
		slots[slots.find({})] = stray
	changed.emit()
	return true


func _holds(slot_idx: int) -> bool:
	return slot_idx >= 0 and slot_idx < slots.size() and not slots[slot_idx].is_empty()


func _room_by_slots(item_id: String) -> int:
	var most: int = Economy.ITEMS[item_id].max_stack
	var room := 0
	for slot in slots:
		if slot.is_empty():
			room += most
		elif slot.item_id == item_id:
			room += most - slot.qty
	return room


func _room_by_weight(item_id: String) -> int:
	return maxi(0, floori((max_weight - total_weight() + SLACK) / Economy.ITEMS[item_id].weight))


## Puts away what is known to fit. True if any went onto a stack already there.
func _place(item_id: String, qty: int) -> bool:
	var most: int = Economy.ITEMS[item_id].max_stack
	var stacked := false
	for slot in slots:
		if qty > 0 and not slot.is_empty() and slot.item_id == item_id and slot.qty < most:
			var some := mini(qty, most - slot.qty)
			slot.qty += some
			qty -= some
			stacked = true
	for k in slots.size():
		if qty > 0 and slots[k].is_empty():
			slots[k] = {"item_id": item_id, "qty": mini(qty, most)}
			qty -= slots[k].qty
	return stacked


## Highest score first. Equal scores go by id, so the order is always the same.
func _sort(score: Callable) -> void:
	var counts := {}
	for slot in slots:
		if not slot.is_empty():
			counts[slot.item_id] = counts.get(slot.item_id, 0) + slot.qty
	var ids := counts.keys()
	ids.sort_custom(func(a: String, b: String) -> bool:
		var first: int = score.call(a)
		var second: int = score.call(b)
		return first > second if first != second else a < b)
	for k in slots.size():
		slots[k] = {}
	for id: String in ids:
		_place(id, counts[id])
	changed.emit()
