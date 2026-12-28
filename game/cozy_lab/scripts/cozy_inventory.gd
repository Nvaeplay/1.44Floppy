extends RefCounted
## The satchel. Each slot holds one stack, {item_id, qty}, or {} when empty.
## Two limits hold at once: slots and weight. Nothing is ever lost to a full bag, what does
## not fit is handed back as `leftover`.
##
## The soul-bound safe pocket is apart from the slots. It weighs nothing, thieves cannot reach
## it, and it outlasts a defeat. Totals, sorting, clear() and snapshot() leave it out.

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
const EMPTY_SLOT := "empty_slot"
## Forgives float error when a bag is filled to the brim.
const SLACK := 0.0001

## Read these freely, but change them only through the functions below.
var slots: Array[Dictionary] = []
## Only the stacks there are, no gaps: taking one out moves the next one up.
var safe_pocket: Array[Dictionary] = []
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


# The safe pocket. Moving between it and the satchel sends only `changed`.
# Both moves return {ok, reason, moved}. `moved` is how many went over. What does not fit stays
# where it was, and then `reason` says why. `ok` is true if any moved.

func safe_pocket_capacity() -> int:
	return Economy.SATCHELS[satchel_tier].safe_slots


## Tops up a stack of the same item there, then takes a free place.
func move_to_safe_pocket(slot_idx: int) -> Dictionary:
	if not _holds(slot_idx):
		return {"ok": false, "reason": EMPTY_SLOT, "moved": 0}
	var slot := slots[slot_idx]
	var qty: int = slot.qty
	var left := qty
	for kept in safe_pocket:
		if kept.item_id == slot.item_id:
			var some := mini(left, Economy.ITEMS[slot.item_id].max_stack - kept.qty)
			kept.qty += some
			left -= some
	if left > 0 and safe_pocket.size() < safe_pocket_capacity():
		safe_pocket.append({"item_id": slot.item_id, "qty": left})
		left = 0
	if left == 0:
		slots[slot_idx] = {}
	else:
		slot.qty = left
	return _moved(qty - left, "" if left == 0 else NO_SLOTS)


## Back into the satchel, as far as its slots and weight allow.
func move_from_safe_pocket(safe_idx: int) -> Dictionary:
	if safe_idx < 0 or safe_idx >= safe_pocket.size():
		return {"ok": false, "reason": EMPTY_SLOT, "moved": 0}
	var kept := safe_pocket[safe_idx]
	var by_slots := _room_by_slots(kept.item_id)
	var by_weight := _room_by_weight(kept.item_id)
	var qty := mini(kept.qty, mini(by_slots, by_weight))
	_place(kept.item_id, qty)
	kept.qty -= qty
	if kept.qty == 0:
		safe_pocket.remove_at(safe_idx)
		return _moved(qty, "")
	return _moved(qty, NO_SLOTS if by_slots <= by_weight else TOO_HEAVY)


## Puts back what the profile kept. False, and nothing changes, if it is not a load this
## pocket could hold.
func load_safe_pocket(stacks: Array[Dictionary]) -> bool:
	if stacks.size() > safe_pocket_capacity():
		return false
	for stack in stacks:
		var item := Economy.get_item(stack.get("item_id", ""))
		if item.is_empty() or item.id != stack.item_id or stack.get("qty", 0) < 1 or stack.qty > item.max_stack:
			return false
	safe_pocket = stacks.duplicate(true)
	changed.emit()
	return true


## The satchel is lost, the safe pocket is not. Returns copies of both, as lists of stacks.
func forfeit_main_satchel_on_defeat() -> Dictionary:
	var lost := snapshot().filter(func(slot: Dictionary) -> bool: return not slot.is_empty())
	clear()
	return {"lost_items": lost, "kept_safe_pocket": safe_pocket.duplicate(true)}


## A thief's pick: one of something it can carry off, never from the safe pocket. With an `rng`
## any such slot may be hit, without one it is the dearest. Returns {id, name, rarity, qty}, or
## {} if there is nothing to take.
func take_stealable_from_main_satchel(rng: RandomNumberGenerator = null) -> Dictionary:
	var pick := -1
	var seen := 0
	for k in slots.size():
		if slots[k].is_empty() or not Economy.is_stealable(slots[k].item_id):
			continue
		seen += 1
		if pick < 0:
			pick = k
		elif rng != null:
			# Every slot so far is equally likely to be the one kept.
			if rng.randi_range(1, seen) == 1:
				pick = k
		elif Economy.sell_price(slots[k].item_id) > Economy.sell_price(slots[pick].item_id):
			pick = k
	if pick < 0:
		return {}
	var item := Economy.get_item(remove_at(pick).item_id)
	return {"id": item.id, "name": item.name, "rarity": item.rarity, "qty": 1}


## Only ever to a better satchel. False if `new_tier` is not one.
func upgrade_satchel_tier(new_tier: int) -> bool:
	return new_tier > satchel_tier and new_tier < Economy.SATCHELS.size() and set_satchel_tier(new_tier)


## Changes to another satchel, 0 to 3. False, and nothing changes, if the load would not fit,
## or the safe pocket's would not.
func set_satchel_tier(tier: int) -> bool:
	tier = clampi(tier, 0, Economy.SATCHELS.size() - 1)
	var satchel := Economy.SATCHELS[tier]
	if used_slots() > satchel.slots or total_weight() > satchel.weight + SLACK or safe_pocket.size() > satchel.safe_slots:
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


func _moved(qty: int, reason: String) -> Dictionary:
	if qty > 0:
		changed.emit()
	return {"ok": qty > 0, "reason": reason, "moved": qty}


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
