extends CanvasLayer
## The Sanctuary's workshops, opened over the game: the tailor, the cauldron and the lectern,
## each a tab. CozyProgression sets the prices and does the work, this only asks and shows.
##
## It reads no keys. Whoever does calls open_station() and close(). While closed it takes no
## mouse events, while open it takes them all.

const Hud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const InventoryUi := preload("res://cozy_lab/scripts/cozy_inventory_ui.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Progression := preload("res://cozy_lab/scripts/cozy_progression.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")
const Spells := preload("res://cozy_lab/scripts/cozy_spells.gd")

signal opened
signal closed
## A name for CozyAudio.play_ui_event(). Nothing is played from here.
signal ui_sound(event_name: String)

const CARD_SIZE := Vector2(920, 528)
## By the ids CozySanctuaryHub gives its stations.
const TABS := {
	"tailor": ["Satchel Tailor", "Quartermaster & Satchel Tailor"],
	"cauldron": ["Alchemy Cauldron", "Herbalist's Alchemy Cauldron"],
	"lectern": ["Spell Lectern", "Arcane Spell Lectern & Oracles"],
}
const ICON_SIZE := 20.0
const RELIC_ICON_SIZE := 18.0
const REFUSALS := {
	Progression.ALREADY_OWNED: "That is yours already.",
	Progression.NEEDS_PREVIOUS_TIER: "The one before it comes first.",
	Progression.RANK_TOO_LOW: "The Oracles do not know you well enough.",
	Progression.NOT_ENOUGH_GOLD: "Not enough banked gold.",
	Progression.MISSING_ITEMS: "Some of the materials are missing.",
	Progression.SATCHEL_TOO_FULL: "The satchel is too full to be resewn.",
	Reputation.NOT_WANTED: "There is no fine to pay.",
	Reputation.NOT_ACCEPTED: "The Oracles have no use for that.",
}

## Told of every deal that went through, as (kind: String, result: Dictionary). The kinds are
## buy, sell, upgrade_pack, craft_brew, unlock_spell, staff_focus, turn_in and pay_fine, the
## first four of them events of CozyAudio.play_hub_event(). `result` is what CozyProgression or
## the ledger returned, always with `ok`.
var on_transaction_fn := Callable()

var station := "tailor"
var reveal := 0.0
var art_v2 := true                     ## painted pictures beside the names, or version A without
var card: PanelContainer
var pages := {}                        ## station id -> its Control
var tab_buttons := {}                  ## station id -> Button
var pack_offers := {}                  ## satchel tier -> Offer
var provision_offers := {}             ## item id -> Offer
var recipe_offers := {}                ## recipe id -> Offer
var spell_offers := {}                 ## spell id -> Offer
var focus_offers := {}                 ## focus tier -> Offer
var relic_rows := {}                   ## item id -> its row, hidden while none is held
var relic_labels := {}
var relic_buttons := {}
var relic_icons := {}

var title_label: Label
var gold_label: Label
var standing_label: Label
var discount_label: Label
var satchel_label: Label
var status_label: Label
var stash_label: Label
var rank_label: Label
var rank_note: Label
var wanted_badge: Label
var no_relics_label: Label
var standing_bar: Hud.Meter
var close_button: Button
var sell_button: Button
var fine_button: Button

var _ledger: RefCounted
var _satchel: RefCounted
var _rep: RefCounted
var _shade: ColorRect
var _card_box: StyleBoxFlat
var _accented: Array[Label] = []


## One thing on offer: its name with the button beside it, a note, and what it costs.
class Offer extends PanelContainer:
	var icon: InventoryUi.Picture
	var title: Label
	var note: Label
	var costs: HFlowContainer
	var button: Button


	## `picture` is the title of a CozyInventoryUi.Picture, if it has one.
	func _init(text: String, action: Callable, picture := "") -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		size_flags_horizontal = Control.SIZE_EXPAND_FILL
		add_theme_stylebox_override("panel", make_frame())
		var stack := Hud._make_stack(VBoxContainer.new(), 3)
		add_child(stack)
		var top := Hud._make_stack(HBoxContainer.new(), 6)
		stack.add_child(top)
		icon = InventoryUi.Picture.new(picture, ICON_SIZE)
		top.add_child(icon)
		title = Hud._make_label(text, 13, Hud.IVORY)
		title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		title.clip_text = true
		title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		top.add_child(title)
		button = InventoryUi._make_button("", action)
		InventoryUi._make_small(button)
		top.add_child(button)
		note = Hud._make_label("", 11, Hud.MUTED)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		stack.add_child(note)
		costs = HFlowContainer.new()
		costs.mouse_filter = Control.MOUSE_FILTER_IGNORE
		costs.add_theme_constant_override("h_separation", 4)
		costs.add_theme_constant_override("v_separation", 3)
		stack.add_child(costs)


	static func make_frame() -> StyleBoxFlat:
		var box := Hud._make_box()
		box.bg_color = InventoryUi.LEATHER
		box.border_color = Hud.BEVEL_LIGHT
		box.set_border_width_all(1)
		box.content_margin_left = 8.0
		box.content_margin_right = 8.0
		box.content_margin_top = 5.0
		box.content_margin_bottom = 5.0
		return box


	## `held` is how many there are of each item asked for. `word` goes on the button.
	func show_quote(quote: Dictionary, held: Dictionary, word: String) -> void:
		var owned: bool = quote.reason == Progression.ALREADY_OWNED
		button.text = word
		button.disabled = not quote.ok
		button.add_theme_color_override("font_disabled_color", Hud.PHOSPHOR if owned else Color(Hud.MUTED, 0.6))
		(get_theme_stylebox("panel") as StyleBoxFlat).border_color = Hud.EMERALD if owned else Hud.GOLD if quote.ok else Hud.BEVEL_LIGHT
		for pill in costs.get_children():
			costs.remove_child(pill)
			pill.queue_free()
		costs.visible = not owned
		if owned:
			return
		_add_cost("%d g" % quote.gold_cost, quote.missing_gold == 0, Hud.GOLD)
		for id: String in quote.items:
			var named := InventoryUi.Cell.short_name(Economy.get_item(id))
			_add_cost("%s %d/%d" % [named, held[id], quote.items[id]], not quote.missing_items.has(id), Hud.PHOSPHOR)


	func _add_cost(text: String, enough: bool, color: Color) -> void:
		var pill := Hud._make_pill(text)
		(pill.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = Hud.PILL
		pill.add_theme_color_override("font_color", color if enough else Hud.CRIMSON.lightened(0.25))
		costs.add_child(pill)


func _init() -> void:
	name = "CozyHubUi"
	layer = 20
	visible = false
	_shade = ColorRect.new()
	_shade.name = "Shade"
	_shade.color = Color(Hud.INK, 0.6)
	_shade.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(_shade)
	_make_card()
	set_reveal(0.0)


func _ready() -> void:
	get_viewport().size_changed.connect(_fit_window)
	# Until its notes have wrapped the card asks for far too much, and would stay that tall.
	card.minimum_size_changed.connect(_fit_window)
	_fit_window()


## `satchel` is a CozyInventory and `rep` a CozyReputation. Without `rep` the wizard counts as
## an Outsider, and there is nobody to give relics to.
func setup(ledger: RefCounted, satchel: RefCounted, rep: RefCounted) -> void:
	if _satchel != null and _satchel.changed.is_connected(_on_changed):
		_satchel.changed.disconnect(_on_changed)
	_ledger = ledger
	_satchel = satchel
	_rep = rep
	if _satchel != null:
		_satchel.changed.connect(_on_changed)
	refresh()


## Opens at that station's tab, or turns to it if already open.
func open_station(station_id: String) -> void:
	if not TABS.has(station_id):
		return
	station = station_id
	_say("", Hud.MUTED)
	refresh()
	if visible:
		ui_sound.emit("click")
		return
	visible = true
	opened.emit()
	ui_sound.emit("inv_open")


func close() -> void:
	if not visible:
		return
	visible = false
	closed.emit()
	ui_sound.emit("inv_close")


func is_open() -> bool:
	return visible


## Shows everything as it is now. Changes to the satchel do this by themselves, changes to the
## ledger or the reputation from elsewhere do not.
func refresh() -> void:
	for id: String in TABS:
		pages[id].visible = id == station
		tab_buttons[id].set_pressed_no_signal(id == station)
	title_label.text = (TABS[station][1] as String).to_upper()
	if _ledger == null:
		return
	_show_figures()
	_show_tailor()
	for id: String in recipe_offers:
		_show_offer(recipe_offers[id], Progression.quote_recipe(id, _ledger, _satchel, _rep), "Brew", "")
	_show_lectern()


## 0 is the surface, 1 the circuitry beneath. Safe to call every tick.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	_card_box.border_color = Hud.CYAN.darkened(0.45).lerp(Hud.EMERALD, reveal)
	for label in _accented:
		label.add_theme_color_override("font_color", Hud.CYAN.lerp(Hud.PHOSPHOR, reveal))


## Version B has the painted pictures, version A only the names.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	var icons: Array = relic_icons.values()
	for offers: Dictionary in [provision_offers, recipe_offers, spell_offers]:
		for offer: Offer in offers.values():
			icons.append(offer.icon)
	for icon: InventoryUi.Picture in icons:
		icon.set_shown(use_v2)


# The deals. Each returns what CozyProgression did, `ok` false if it was refused.

func buy(item_id: String) -> Dictionary:
	var deal := Progression.buy_provision(item_id, _ledger, _satchel, _rep)
	return _finish("buy", deal, "Bought %s%s." % [_name_of(item_id), _where(deal)])


func upgrade_pack(tier: int) -> Dictionary:
	var deal := Progression.upgrade_backpack(tier, _ledger, _satchel, _rep)
	return _finish("upgrade_pack", deal, "You now wear the %s." % Economy.SATCHELS[clampi(tier, 0, Economy.SATCHELS.size() - 1)].name)


func brew(recipe_id: String) -> Dictionary:
	var deal := Progression.craft_recipe(recipe_id, _ledger, _satchel, _rep)
	return _finish("craft_brew", deal, "Brewed %s%s." % [_name_of(recipe_id), _where(deal)])


func learn_spell(spell_id: String) -> Dictionary:
	var deal := Progression.unlock_spell(spell_id, _ledger, _satchel, _rep)
	return _finish("unlock_spell", deal, "You have learned %s." % Progression.SPELL_UNLOCKS.get(spell_id, {}).get("name", ""))


func attune_focus(tier: int) -> Dictionary:
	var deal := Progression.upgrade_staff_focus(tier, _ledger, _satchel, _rep)
	return _finish("staff_focus", deal, "Your staff now holds the %s." % Progression.STAFF_FOCUSES.get(tier, {}).get("name", ""))


func turn_in(item_id: String) -> Dictionary:
	if _rep == null:
		return _finish("turn_in", {"ok": false, "reason": Reputation.NOT_ACCEPTED}, "")
	var deal := Progression.turn_in_oracle_relic(item_id, _ledger, _satchel, _rep)
	var said := "The Oracles take back the %s: +%d standing." % [_name_of(deal.item_id), deal.standing_gain]
	if deal.cleared_wanted:
		said += " You are pardoned."
	if deal.rank_up:
		said += " You are now %s." % deal.new_rank
	return _finish("turn_in", deal, said)


func pay_fine() -> Dictionary:
	if _rep == null:
		return _finish("pay_fine", {"ok": false, "reason": Reputation.NOT_WANTED}, "")
	var deal := Progression.pay_oracle_fine(_ledger, _rep)
	return _finish("pay_fine", deal, "%d g paid. The Wardens let you be." % deal.cost)


## Returns {ok, reason, sold, earned, total_gold}.
func sell_stash() -> Dictionary:
	var sale: Dictionary = _ledger.sell_all_stash()
	sale.ok = sale.sold > 0
	sale.reason = "" if sale.ok else Progression.MISSING_ITEMS
	return _finish("sell", sale, "Sold %d items for %d g." % [sale.sold, sale.earned])


func _finish(kind: String, result: Dictionary, said: String) -> Dictionary:
	refresh()
	if result.ok:
		_say(said, Hud.PHOSPHOR)
		if on_transaction_fn.is_valid():
			on_transaction_fn.call(kind, result)
	else:
		_say(REFUSALS.get(result.reason, "That cannot be done here."), Hud.AMBER)
		ui_sound.emit("inv_full")
	return result


func _say(text: String, color: Color) -> void:
	status_label.text = text if not text.is_empty() else "Materials come from the stash first, then from the satchel. The safe pocket is never touched."
	status_label.add_theme_color_override("font_color", color)


static func _name_of(item_id: String) -> String:
	return Economy.get_item(item_id).get("name", item_id)


static func _where(deal: Dictionary) -> String:
	return ", and put it in the stash" if deal.get("to_stash", 0) > 0 else ""


func _on_changed() -> void:
	if visible:
		refresh()


# Contents

func _rank() -> Dictionary:
	return _rep.get_rank() if _rep != null else Reputation.new().get_rank()


func _show_figures() -> void:
	var rank := _rank()
	var satchel: Dictionary = Economy.SATCHELS[_ledger.satchel_tier]
	gold_label.text = "%d g" % _ledger.gold
	standing_label.text = "%s · %d" % [rank.name, rank.standing]
	standing_label.add_theme_color_override("font_color", Hud.CRIMSON.lightened(0.25) if rank.wanted else Hud.IVORY)
	# The Lectern takes nothing off for a Seeker, the other two do.
	var is_full_price: bool = station == "lectern" and rank.tier < Progression.LECTERN_DISCOUNT_RANK
	discount_label.text = "%d%%" % (0 if is_full_price else roundi(rank.discount * 100.0))
	satchel_label.text = "%d slots" % satchel.slots
	if _satchel != null:
		satchel_label.text = "%d / %d · %.1f / %.1f kg" % [_satchel.used_slots(), _satchel.max_slots, _satchel.total_weight(), _satchel.max_weight]


func _show_tailor() -> void:
	for tier: int in pack_offers:
		_show_offer(pack_offers[tier], Progression.quote_backpack(tier, _ledger, _satchel, _rep), "Upgrade",
			"Equipped" if tier == _ledger.satchel_tier else "Outgrown")
	for id: String in provision_offers:
		_show_offer(provision_offers[id], Progression.quote_provision(id, _ledger, _satchel, _rep), "Buy", "", Progression.SHOP_STOCK[id].min_rank)
	var count := 0
	for id: String in _ledger.stash:
		count += _ledger.stash[id]
	stash_label.text = "%d items · %d g" % [count, _ledger.stash_value()]
	sell_button.disabled = count == 0


func _show_lectern() -> void:
	for id: String in spell_offers:
		_show_offer(spell_offers[id], Progression.quote_spell(id, _ledger, _satchel, _rep), "Learn", "Known", Progression.SPELL_UNLOCKS[id].min_rank)
	for tier: int in focus_offers:
		_show_offer(focus_offers[tier], Progression.quote_staff_focus(tier, _ledger, _satchel, _rep), "Attune",
			"Equipped" if tier == _ledger.staff_focus_tier else "Replaced")
	var rank := _rank()
	rank_label.text = rank.name
	var top: bool = rank.next_standing < 0
	standing_bar.show_amount(rank.standing, rank.standing if top else rank.next_standing)
	standing_bar.step(INF)
	if rank.wanted:
		rank_note.text = "The discount is suspended. Pay the fine, or bring a relic worth %d standing." % Reputation.PENANCE_STANDING
	elif top:
		rank_note.text = "The highest rank. The Wardens let you into the vault."
	else:
		rank_note.text = "%d more to %s, for %d%% off." % [rank.next_standing - rank.standing, Reputation.RANKS[rank.tier + 1].name,
			roundi(Reputation.RANKS[rank.tier + 1].discount * 100.0)]
		if rank.tier + 1 < Progression.LECTERN_DISCOUNT_RANK:
			rank_note.text = rank_note.text.trim_suffix(".") + " at the tailor and the cauldron."
	wanted_badge.visible = rank.wanted
	fine_button.visible = rank.wanted
	fine_button.text = "Pay Restitution Fine · %d g" % rank.bounty_gold
	fine_button.disabled = _ledger.gold < rank.bounty_gold
	var any := false
	for id: String in relic_rows:
		var held := Progression.count_item(id, _ledger, _satchel)
		relic_rows[id].visible = held > 0
		relic_labels[id].text = "%s x%d" % [InventoryUi.Cell.short_name(Economy.get_item(id)), held]
		relic_buttons[id].disabled = _rep == null
		any = any or held > 0
	no_relics_label.visible = not any


## `verb` is on the button while it can be had, `owned` once it has been.
func _show_offer(offer: Offer, quote: Dictionary, verb: String, owned: String, min_rank := 0) -> void:
	var held := {}
	for id: String in quote.items:
		held[id] = Progression.count_item(id, _ledger, _satchel)
	var word := verb
	match quote.reason:
		Progression.ALREADY_OWNED:
			word = owned
		Progression.NEEDS_PREVIOUS_TIER:
			word = "Locked"
		Progression.RANK_TOO_LOW:
			word = "Needs %s" % Reputation.RANKS[min_rank].name
		Progression.PROFILE_UNSUPPORTED:
			word = "Unavailable"
	offer.show_quote(quote, held, word)


# Building

func _fit_window() -> void:
	var view := get_viewport().get_visible_rect().size
	_shade.size = view
	card.size = CARD_SIZE
	card.position = ((view - CARD_SIZE) * 0.5).floor()


func _make_card() -> void:
	_card_box = Hud._make_box()
	_card_box.bg_color = Color(Hud.PLATE, 0.97)
	_card_box.set_content_margin_all(14.0)
	card = PanelContainer.new()
	card.name = "Card"
	card.custom_minimum_size = CARD_SIZE
	card.mouse_filter = Control.MOUSE_FILTER_STOP
	card.add_theme_stylebox_override("panel", _card_box)
	add_child(card)
	var stack := Hud._make_stack(VBoxContainer.new(), 7)
	card.add_child(stack)
	_make_header(stack)
	stack.add_child(InventoryUi._make_line())
	var makers := {"tailor": _make_tailor, "cauldron": _make_cauldron, "lectern": _make_lectern}
	for id: String in TABS:
		var page := Hud._make_stack(HBoxContainer.new(), 12)
		page.name = id.capitalize()
		page.size_flags_vertical = Control.SIZE_EXPAND_FILL
		stack.add_child(page)
		pages[id] = page
		makers[id].call(page)
	stack.add_child(InventoryUi._make_line())
	status_label = Hud._make_label("", 11, Hud.MUTED)
	status_label.clip_text = true
	status_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	stack.add_child(status_label)
	_say("", Hud.MUTED)


func _make_header(stack: Control) -> void:
	var top := Hud._make_stack(HBoxContainer.new(), 6)
	stack.add_child(top)
	title_label = Hud._make_label("", 17, Hud.AMBER)
	title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(title_label)
	for id: String in TABS:
		tab_buttons[id] = InventoryUi._make_toggle(TABS[id][0], open_station.bind(id))
		top.add_child(tab_buttons[id])
	close_button = InventoryUi._make_button("Close [Esc]", close)
	top.add_child(close_button)
	var row := Hud._make_stack(HBoxContainer.new(), 6)
	stack.add_child(row)
	gold_label = _add_figure(row, "Banked Gold", Hud.GOLD)
	standing_label = _add_figure(row, "Oracle Standing", Hud.IVORY)
	discount_label = _add_figure(row, "Shop Discount", Hud.PHOSPHOR)
	satchel_label = _add_figure(row, "Satchel", Hud.IVORY)


## A heading with its figure beside it, a quarter of the row wide.
func _add_figure(row: Control, heading: String, color: Color) -> Label:
	var pair := Hud._make_stack(HBoxContainer.new(), 6)
	pair.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(pair)
	pair.add_child(Hud._make_label(heading, 11, Hud.MUTED))
	var figure := Hud._make_label("", 13, color)
	pair.add_child(figure)
	return figure


## All the columns of a page are equally wide.
func _add_column(page: Control, heading: String) -> Control:
	var column := Hud._make_stack(VBoxContainer.new(), 6)
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.size_flags_stretch_ratio = 1.0
	column.custom_minimum_size.x = 1.0
	page.add_child(column)
	_add_heading(column, heading)
	return column


func _add_heading(to: Control, text: String) -> void:
	var heading := Hud._make_label(text, 11, Hud.CYAN)
	_accented.append(heading)
	to.add_child(heading)


func _make_tailor(page: Control) -> void:
	var left := _add_column(page, "BACKPACK UPGRADES")
	for tier: int in Progression.BACKPACK_UPGRADES:
		var satchel: Dictionary = Economy.SATCHELS[tier]
		var offer := Offer.new(satchel.name, upgrade_pack.bind(tier))
		offer.note.text = "Tier %d · %d slots · %.1f kg · %d safe slots" % [tier, satchel.slots, satchel.weight, satchel.safe_slots]
		pack_offers[tier] = offer
		left.add_child(offer)
	_add_heading(left, "BANKED STASH")
	var stash := PanelContainer.new()
	stash.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stash.add_theme_stylebox_override("panel", Offer.make_frame())
	left.add_child(stash)
	var row := Hud._make_stack(HBoxContainer.new(), 6)
	stash.add_child(row)
	stash_label = Hud._make_label("", 13, Hud.GOLD)
	stash_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(stash_label)
	sell_button = InventoryUi._make_button("Sell Stash", sell_stash)
	row.add_child(sell_button)
	var right := _add_column(page, "RAID PROVISIONS")
	for id: String in Progression.SHOP_STOCK:
		var item := Economy.get_item(id)
		var offer := Offer.new(item.name, buy.bind(id), id)
		offer.note.text = item.description
		provision_offers[id] = offer
		right.add_child(offer)


func _make_cauldron(page: Control) -> void:
	var columns: Array[Control] = [_add_column(page, "SALVES & TONICS"), _add_column(page, "DRAUGHTS & CHARMS")]
	var sides := {"greater_salve": 0, "trail_elixir": 0, "deep_restorative": 0}
	for id: String in Progression.CRAFT_RECIPES:
		var recipe: Dictionary = Progression.CRAFT_RECIPES[id]
		var offer := Offer.new(recipe.name, brew.bind(id), recipe.output)
		offer.note.text = "%s. %s" % [recipe.summary, Economy.get_item(recipe.output).description]
		recipe_offers[id] = offer
		columns[sides.get(id, 1)].add_child(offer)


func _make_lectern(page: Control) -> void:
	var notes := {
		"phase_blink": "Step %.1f m ahead in an instant." % Spells.BLINK_RANGE,
		"aether_snare": "Holds all within %.1f m fast for %.1f s." % [Spells.SNARE_RADIUS, Spells.SNARE_TIME],
		"starlight_nova": "Hurts, repels and reveals within %.1f m." % Spells.NOVA_RADIUS,
	}
	var spells := _add_column(page, "SPELLS")
	for id: String in Progression.SPELL_UNLOCKS:
		var spell: Dictionary = Progression.SPELL_UNLOCKS[id]
		var offer := Offer.new(spell.name, learn_spell.bind(id), "spell_" + id)
		offer.note.text = "%d mana. %s" % [spell.mana, notes[id]]
		if spell.min_rank > 0:
			offer.note.text += " For %ss, or for whoever holds the %s." % [Reputation.RANKS[spell.min_rank].name, _name_of(spell.tome)]
		spell_offers[id] = offer
		spells.add_child(offer)
	var focuses := _add_column(page, "STAFF FOCUS")
	for tier: int in Progression.STAFF_FOCUSES:
		var focus: Dictionary = Progression.STAFF_FOCUSES[tier]
		var offer := Offer.new(focus.name, attune_focus.bind(tier))
		offer.note.text = "+%d max mana, siphons %d%% faster" % [focus.max_mana_bonus, roundi((focus.siphon_speed_mult - 1.0) * 100.0)]
		if focus.spell_cost_mult < 1.0:
			offer.note.text += ", spells cost %d%% less" % roundi((1.0 - focus.spell_cost_mult) * 100.0)
		offer.note.text += "."
		focus_offers[tier] = offer
		focuses.add_child(offer)
	_make_oracles(_add_column(page, "ORACLE STANDING & RESTITUTION"))


func _make_oracles(column: Control) -> void:
	var top := Hud._make_stack(HBoxContainer.new(), 6)
	column.add_child(top)
	rank_label = Hud._make_label("", 16, Hud.AMBER)
	rank_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(rank_label)
	wanted_badge = Hud._make_pill("WANTED")
	wanted_badge.add_theme_color_override("font_color", Hud.IVORY)
	(wanted_badge.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = Hud.CRIMSON.darkened(0.2)
	wanted_badge.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	top.add_child(wanted_badge)
	standing_bar = Hud._make_meter("STANDING", Hud.GOLD)
	standing_bar.custom_minimum_size.y = 18.0
	column.add_child(standing_bar)
	rank_note = Hud._make_label("", 11, Hud.MUTED)
	rank_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	column.add_child(rank_note)
	fine_button = InventoryUi._make_button("", pay_fine)
	InventoryUi._make_small(fine_button)
	column.add_child(fine_button)
	_add_heading(column, "RELICS TO RETURN")
	no_relics_label = Hud._make_label("You hold nothing the Oracles are missing.", 11, Hud.MUTED)
	no_relics_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	column.add_child(no_relics_label)
	var rows := Hud._make_stack(VBoxContainer.new(), 3)
	column.add_child(rows)
	for id: String in Reputation.RELIC_STANDING:
		var row := Hud._make_stack(HBoxContainer.new(), 6)
		rows.add_child(row)
		relic_rows[id] = row
		relic_icons[id] = InventoryUi.Picture.new(id, RELIC_ICON_SIZE)
		row.add_child(relic_icons[id])
		var label := Hud._make_label("", 11, Hud.IVORY)
		label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		label.clip_text = true
		label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		row.add_child(label)
		relic_labels[id] = label
		row.add_child(Hud._make_label("+%d" % Reputation.RELIC_STANDING[id], 11, Hud.PHOSPHOR))
		relic_buttons[id] = InventoryUi._make_button("Turn In Relic", turn_in.bind(id))
		InventoryUi._make_small(relic_buttons[id])
		row.add_child(relic_buttons[id])
