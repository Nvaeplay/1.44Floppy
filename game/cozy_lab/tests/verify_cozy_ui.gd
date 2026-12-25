extends SceneTree
## Checks the expedition's overlay, the satchel and the Sanctuary's workshops against the real
## inventory, ledger, reputation, vitals and sound. Headless draws nothing, so this covers
## contents, behaviour and layout, not looks.
## Nothing is read from or written to the player's own profile.
## Run: godot --headless --path game --script res://cozy_lab/tests/verify_cozy_ui.gd

const CozyHud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const InventoryUi := preload("res://cozy_lab/scripts/cozy_inventory_ui.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Audio := preload("res://cozy_lab/scripts/cozy_audio.gd")
const Hub := preload("res://cozy_lab/scripts/cozy_sanctuary_hub.gd")
const HubUi := preload("res://cozy_lab/scripts/cozy_hub_ui.gd")
const Progression := preload("res://cozy_lab/scripts/cozy_progression.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")

const DT := 1.0 / 60.0
const TIMEOUT := 90.0
const WINDOWS: Array[Vector2i] = [Vector2i(1920, 1080), Vector2i(1440, 810), Vector2i(1280, 720), Vector2i(960, 540)]
const CRYSTAL := {"kind": "crystal", "node_id": 3, "crystal": "miststone", "title": "Miststone", "rarity": "common",
	"action": "Hold F — Siphon", "progress": 0.0, "mana_left": 45.0, "color": Color("8cd8ff"), "active": false}
const CHEST := {"kind": "chest", "title": "Citadel Reliquary", "rarity": "epic", "action": "Hold F — Open Chest",
	"progress": 0.0, "color": Color("e055ff"), "active": false}
const WAYSTONE := {"kind": "waystone", "title": "Waystone Gateway", "rarity": "",
	"action": "Hold F — Channel Extraction (6.0s)", "progress": 0.0, "color": Color("24c8ff"), "active": false}

var watch := Watch.new()
var checks := 0
var failed := 0
var clicks: Array[Vector2] = []     ## what reached the world behind the overlays
var sounds: Array[String] = []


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
	var behind := Control.new()
	behind.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(behind)
	behind.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.pressed:
			clicks.append(event.position))
	var hud := CozyHud.new()
	root.add_child(hud)
	root.size = WINDOWS[-1]
	await process_frame
	_check_vitals(hud)
	_check_magic(hud)
	await _check_prompts(hud)
	_check_toasts(hud)
	await _check_summary(hud)
	await _check_hud_layout(hud)
	await _check_satchel(hud)
	_check_stations()
	await _check_hub_ui()
	hud.queue_free()
	behind.queue_free()
	await process_frame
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


# The overlay

func _check_vitals(hud: CozyHud) -> void:
	check(hud.health_bar.ratio == 1.0 and hud.health_bar.amount.text == "100 / 100", "health starts full, 100 / 100")
	hud.update_vitals({"health": 40.0, "max_health": 100.0, "stamina": 75.0, "mana": 11.9})
	check(is_equal_approx(hud.health_bar.ratio, 0.4) and hud.health_bar.amount.text == "40 / 100", "health follows, 40 / 100")
	check(is_equal_approx(hud.stamina_bar.ratio, 0.75) and hud.stamina_bar.amount.text == "75 / 100", "so does stamina")
	check(hud.mana_bar.amount.text == "11 / 100", "11.9 mana does not read as 12")
	hud.update_vitals({"health": 0.3})
	check(hud.health_bar.amount.text == "1 / 100", "nor a sliver of health as none")
	check(hud.health_bar.fill.is_equal_approx(Color("e83b54")) and hud.stamina_bar.fill.is_equal_approx(Color("f4b83a")) \
		and hud.mana_bar.fill.is_equal_approx(Color("24c8ff")), "the bars are crimson, gold and cyan")

	hud.update_vitals({"hurt_flash": Vitals.HIT_GRACE})
	check(hud.health_bar._flash == 1.0, "a hit flashes the health bar")
	hud.update_vitals({"hurt_flash": 0.0})
	check(hud.health_bar._flash == 0.0, "and it settles")

	hud.update_vitals({"stamina": 5.0, "exhausted": true})
	check(hud.stamina_bar.caption.text == "EXHAUSTED", "exhaustion is named")
	var shades := {}
	for i in 60:
		hud.step(DT)
		shades[hud.stamina_bar.fill.to_html()] = true
	check(shades.size() > 10 and not shades.has(CozyHud.GOLD.to_html()), "and pulses, in %d shades" % shades.size())
	hud.update_vitals({"stamina": 60.0, "exhausted": false})
	check(hud.stamina_bar.caption.text == "STAMINA" and hud.stamina_bar.fill == CozyHud.GOLD, "then the gold is back")

	hud.update_vitals({"low_mana_flash": 0.45})
	check(hud.mana_bar.caption.text == "LOW MANA — SIPHON [F]", "too little mana says what to do")
	hud.update_vitals({"low_mana_flash": 0.0})
	var flashes := {}
	for i in 60:
		hud.step(DT)
		flashes[hud.mana_bar._flash] = true
	check(hud.mana_bar.caption.text == "LOW MANA — SIPHON [F]" and flashes.size() > 10, "long enough to read, pulsing")
	for i in 60:
		hud.step(DT)
	check(hud.mana_bar.caption.text == "MANA" and hud.mana_bar._flash == 0.0, "and then it goes")


## Against the real vitals, so that the names of the fields are checked too.
func _check_magic(hud: CozyHud) -> void:
	var vitals := Vitals.new()
	root.add_child(vitals)
	hud.update_vitals(vitals.get_stats())
	check(hud.health_bar.ratio == 1.0 and hud.mana_bar.ratio == 1.0, "the real vitals are understood")
	check(hud.spell_pill.text == "[4] Arcane Bolt · 12 MP", hud.spell_pill.text)
	check(hud.spell_pill.modulate.a == 1.0, "is affordable")
	check(hud.aegis_pill.text == "[5] Aegis · Ready", hud.aegis_pill.text)
	vitals.cycle_spell()
	hud.update_vitals(vitals.get_stats())
	check(hud.spell_pill.text == "[4] Aether Surge · 24 MP", hud.spell_pill.text)
	vitals.try_cast_shield()
	hud.update_vitals(vitals.get_stats())
	check(hud.aegis_pill.text == "[5] Aegis · Active 3.0s", hud.aegis_pill.text)
	for i in 200:
		vitals.step(DT, Vector3.ZERO, false, false, false)
	hud.update_vitals(vitals.get_stats())
	check(hud.aegis_pill.text.begins_with("[5] Aegis · CD ") and hud.aegis_pill.modulate.a < 1.0, hud.aegis_pill.text + ", dimmed")
	for i in 200:
		vitals.step(DT, Vector3.ZERO, false, false, false)
	hud.update_vitals(vitals.get_stats())
	check(hud.aegis_pill.text == "[5] Aegis · Ready" and hud.aegis_pill.modulate.a == 1.0, "and ready again")
	vitals.mana = 5.0
	hud.update_vitals(vitals.get_stats())
	check(hud.spell_pill.modulate.a < 1.0 and hud.aegis_pill.modulate.a < 1.0, "both dimmed at 5 mana")
	vitals.queue_free()

	hud.update_satchel_badge(3, 10, 4.2, 16.0, 210)
	check(hud.satchel_pill.text == "[Tab] Satchel: 3/10 · 4.2/16 kg · 210 g", hud.satchel_pill.text)
	hud.update_satchel_badge(10, 10, 4.2, 16.0, 210)
	check(hud.satchel_pill.get_theme_color("font_color") == CozyHud.AMBER, "a full satchel turns amber")


func _check_prompts(hud: CozyHud) -> void:
	check(not hud.prompt_panel.visible, "no prompt to begin with")
	hud.set_prompt(CRYSTAL)
	check(hud.prompt_panel.visible and hud.prompt_text.text == "[Hold F] Siphon Miststone (Common)", hud.prompt_text.text)
	check(hud.prompt_note.text == "45 mana left", "with the mana left in it")
	check(hud._prompt_box.border_color == Economy.RARITIES.common.color, "framed in its rarity")
	check(not hud.prompt_bar.visible, "no bar until F is held")
	var share := -1.0
	var rises := true
	for i in 11:
		var held := CRYSTAL.duplicate()
		held.progress = i / 10.0
		hud.set_prompt(held)
		rises = rises and hud.prompt_bar.ratio > share and hud.prompt_bar.visible == (i > 0)
		share = hud.prompt_bar.ratio
	check(rises and share == 1.0, "the bar fills from 0 to 1")
	hud.set_prompt(CHEST)
	check(hud.prompt_text.text == "[Hold F] Open Citadel Reliquary (Epic)", hud.prompt_text.text)
	check(hud._prompt_box.border_color == Economy.RARITIES.epic.color and not hud.prompt_note.visible, "framed in its rarity, no note")
	hud.set_prompt({"kind": "chest"})
	check(hud.prompt_text.text == "[Hold F] Open Loot Chest", hud.prompt_text.text)
	hud.set_prompt(CHEST, true)
	check(hud.prompt_note.text.is_empty(), "a chest does not warn of threats")

	hud.set_prompt(WAYSTONE)
	check(hud.prompt_text.text == "[Hold F] Channel Waystone Extraction" and hud.prompt_note.text.is_empty(), hud.prompt_text.text)
	var channel := WAYSTONE.duplicate()
	channel.progress = 0.5
	hud.set_prompt(channel, true)
	check(hud.prompt_note.visible and hud.prompt_note.text == "THREAT NEARBY" and hud.prompt_bar.ratio == 0.5, "a threat is called out while channelling")
	var shades := {}
	for i in 60:
		hud.step(DT)
		shades[hud.prompt_note.get_theme_color("font_color").to_html()] = true
	check(shades.size() > 10, "and pulses")
	hud.set_prompt(channel)
	check(not hud.prompt_note.visible, "until it is gone")
	channel["threat_nearby"] = true
	hud.set_prompt(channel)
	check(hud.prompt_note.visible, "the prompt itself may carry the threat")
	hud.set_prompt({})
	check(not hud.prompt_panel.visible, "walking away hides it")
	await process_frame


func _check_toasts(hud: CozyHud) -> void:
	hud.push_toast("Aetherite Fragment x2", "Rare · 170 g", Economy.RARITIES.rare.color)
	check(hud.toasts.size() == 1 and hud.toasts[0].title.text == "Aetherite Fragment x2" and hud.toasts[0].detail.text == "Rare · 170 g", "a find is announced")
	for i in 5:
		hud.push_toast("Find %d" % i, "" if i % 2 == 0 else "with a detail")
	check(hud.toasts.size() == 4 and hud.toasts[0].title.text == "Find 1" and hud.toasts[3].title.text == "Find 4", "four at most, the oldest goes first")
	check(_apart(hud.toasts), "stacked without overlapping")
	for i in 120:
		hud.step(DT)
	check(hud.toasts.size() == 4 and hud.toasts[0].modulate.a == 1.0, "still clear after 2.0 s")
	for i in 60:
		hud.step(DT)
	check(hud.toasts.size() == 4 and hud.toasts[0].modulate.a < 0.5, "fading at 3.0 s")
	for i in 14:
		hud.step(DT)
	check(hud.toasts.is_empty(), "gone after 3.2 s")


func _check_summary(hud: CozyHud) -> void:
	check(not hud.summary_panel.visible, "no summary to begin with")
	var inventory := Inventory.new()
	inventory.add_item("frag_miststone", 5)
	inventory.add_item("cobalt_mirror", 1)
	var ledger := Economy.ExpeditionLedger.new(false)
	ledger.gold = 300
	var haul := inventory.total_value()
	hud.set_prompt(WAYSTONE)
	hud.show_extraction_summary(ledger.bank_expedition(inventory))
	await process_frame
	var said := _text_of(hud.summary_panel)
	check(hud.summary_panel.visible and "EXPEDITION EXTRACTED" in said, "extraction brings up the summary")
	var values := hud._summary_values.map(func(label: Label) -> String: return label.text)
	check(values == ["6", "%d g" % haul, "%d g" % haul, "300 g"], "items, haul, stash and bank %s" % [values])
	check("Press [R] for Next Expedition · [Tab] Inspect Stash" in said, "and what comes next")
	check(not hud.prompt_panel.visible and not hud.vitals_panel.visible and not hud.panel.visible, "the rest makes way")
	hud.set_prompt(WAYSTONE)
	hud.set_perspective(CozyHud.Perspective.OTS)
	check(not hud.prompt_panel.visible and not hud.reticle.visible, "and stays away though set every tick")
	hud.set_prompt({})
	hud.hide_extraction_summary()
	check(not hud.summary_panel.visible and hud.vitals_panel.visible and hud.panel.visible and hud.reticle.visible, "closing it brings all back")


func _check_hud_layout(hud: CozyHud) -> void:
	hud.set_region("Whispering Root-Hollow & Glade", "3 / 4 Regions Loaded")
	hud.update_satchel_badge(16, 16, 28.0, 28.0, 12345)
	hud.update_vitals({"spell": Vitals.SPELLS[1], "shield_active": true, "shield_timer": 2.4})
	var channel := WAYSTONE.duplicate()
	channel.progress = 0.5
	hud.set_prompt(channel, true)
	for i in 4:
		hud.push_toast("The Floppy Cipher", "Legendary · 1200 g")
	var takes := hud.find_children("*", "Control", true, false).filter(func(part: Control) -> bool:
		return part.mouse_filter != Control.MOUSE_FILTER_IGNORE)
	check(takes.is_empty(), "no part of the overlay takes the mouse")
	check(_unreadable(hud).is_empty(), "every character is in the font %s" % [_unreadable(hud)])
	for pill: Label in [hud.spell_pill, hud.aegis_pill, hud.satchel_pill]:
		var wide := pill.get_theme_font("font").get_string_size(pill.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x + 14.0
		check(wide <= pill.size.x, "%s fits (%d of %d px)" % [pill.text, wide, pill.size.x])
	for window in WINDOWS:
		root.size = window
		for index in 3:
			hud.set_perspective(index)
			await process_frame
			var parts: Array[Control] = [hud.panel, hud.banner, hud.vitals_panel, hud.prompt_panel]
			parts.append_array(hud.toasts)
			if hud.reticle.visible:
				parts.append(hud.reticle)
			var tag := "%dx%d %s" % [window.x, window.y, CozyHud.PERSPECTIVE_NAMES[index]]
			check(_inside(parts, window), "%s: all in view" % tag)
			check(_apart(parts), "%s: nothing overlaps" % tag)
		clicks.clear()
		var spots: Array[Vector2] = [hud.vitals_panel.get_global_rect().get_center(), hud.prompt_panel.get_global_rect().get_center(),
			hud.toasts[0].get_global_rect().get_center()]
		for spot in spots:
			_click(spot)
		check(clicks.size() == spots.size(), "%dx%d: clicks pass through" % [window.x, window.y])
		hud.show_extraction_summary({"items_secured": 48, "estimated_value": 123456, "total_stash_value": 1234567, "total_gold": 1234567})
		await process_frame
		var shown: Array[Control] = [hud.summary_panel, hud.banner]
		shown.append_array(hud.toasts)
		check(_inside(shown, window) and _apart(shown), "%dx%d: the summary fits, clear of banner and toasts" % [window.x, window.y])
		check((hud.summary_panel.get_global_rect().get_center() - Vector2(window) * 0.5).length() <= 1.0, "and is centred")
		hud.hide_extraction_summary()
		hud.set_prompt(channel, true)


# The satchel

func _check_satchel(hud: CozyHud) -> void:
	var audio := Audio.new()
	root.add_child(audio)
	audio.setup()
	var inventory := Inventory.new()
	var ledger := Economy.ExpeditionLedger.new(false)
	ledger.gold = 75
	ledger.stash = {"frag_miststone": 4, "pilgrim_bell": 2}
	var ui := InventoryUi.new()
	root.add_child(ui)
	ui.ui_sound.connect(func(event_name: String) -> void: sounds.append(event_name))
	ui.setup(inventory, ledger, audio)
	await process_frame
	await _check_opening(ui, hud)
	await _check_contents(ui, inventory, ledger)
	await _check_moving(ui, inventory)
	await _check_actions(ui, inventory)
	_check_sorting(ui, inventory)
	_check_stash(ui, ledger)
	_check_volumes(ui, audio)
	await _check_lab(ui, audio)
	_check_reveal(ui)
	await _check_art_toggle(ui)
	await _check_safe_pocket(ui, inventory)
	await _check_ui_layout(ui, inventory)
	check(sounds.all(func(event_name: String) -> bool: return Audio.UI_EVENTS.has(event_name)), "every sound asked for exists")
	var bare := InventoryUi.new()
	root.add_child(bare)
	bare.setup(Inventory.new(), ledger)
	bare.set_open(true)
	check(bare.sliders.all(func(slider: HSlider) -> bool: return not slider.editable), "without sound the sliders are locked")
	bare.sync_audio_lab()
	check(_lab_buttons(bare).all(func(b: Button) -> bool: return b.disabled and not b.button_pressed), "and the audio lab with them")
	check(not bare.art_button.disabled, "but not the art button")
	bare.select_slot(0)
	check(bare.trigger_safe_selected().is_empty(), "and nothing goes from an empty slot into the safe pocket")
	bare.queue_free()
	ui.queue_free()
	audio.queue_free()
	await process_frame


func _check_opening(ui: InventoryUi, hud: CozyHud) -> void:
	var heard: Array[String] = []
	ui.opened.connect(func() -> void: heard.append("opened"))
	ui.closed.connect(func() -> void: heard.append("closed"))
	check(ui.name == &"CozyInventoryUi" and ui.layer == 20 and ui.layer > hud.layer, "CozyInventoryUi, on layer 20 above the overlay")
	check(not ui.is_open() and not ui.visible, "closed to begin with")
	var middle := Vector2(root.size) * 0.5
	clicks.clear()
	_click(middle)
	_click(ui.close_button.get_global_rect().get_center())
	check(clicks.size() == 2 and not ui.is_open(), "closed, it takes no clicks")
	check(ui.toggle() and ui.is_open(), "toggle opens it")
	await process_frame
	clicks.clear()
	_click(middle)
	_click(Vector2(3, 3))
	check(clicks.is_empty(), "open, no click reaches the world")
	ui.set_open(true)
	check(heard == ["opened"], "opening twice counts once")
	_click(ui.close_button.get_global_rect().get_center())
	check(not ui.is_open() and heard == ["opened", "closed"], "the close button closes it")
	check(sounds.has("inv_open") and sounds.has("inv_close"), "both are heard")
	check(ui.toggle() and not ui.toggle(), "toggle goes both ways")


func _check_contents(ui: InventoryUi, inventory: Inventory, ledger: RefCounted) -> void:
	ui.set_open(true)
	check(ui.cells.size() == 10 and ui.grid.columns == 5, "ten cells in five columns")
	check(ui.title_label.text == "WEATHERED LEATHER MESSENGER SATCHEL", ui.title_label.text)
	inventory.add_item("frag_miststone", 14)
	inventory.add_item("pilgrim_bell", 1)
	inventory.add_item("mana_phial", 2)
	var weight := 14 * 0.6 + Economy.ITEMS.pilgrim_bell.weight + 2 * Economy.ITEMS.mana_phial.weight
	var value: int = 14 * 12 + Economy.ITEMS.pilgrim_bell.value + 2 * Economy.ITEMS.mana_phial.value
	check([0, 1, 2, 3, 4].map(func(k: int) -> String: return ui.cells[k].quantity.text) == ["x12", "x2", "x1", "x2", ""], "stacks of 12, 2, 1 and 2, shown at once")
	check(ui.cells[0].caption.text == "Miststone" and ui.cells[0].emblem.text == "Mi" and ui.cells[2].emblem.text == "PB", "named, with two letters each")
	check(ui.cells[0].color == Economy.RARITIES.common.color and ui.cells[3].color == Economy.RARITIES.uncommon.color, "in the colour of their rarity")
	check((ui.cells[3].get_theme_stylebox("normal") as StyleBoxFlat).border_color == Economy.RARITIES.uncommon.color, "borders too")
	check(ui.slots_label.text == "4 / 10", "slots " + ui.slots_label.text)
	check(ui.weight_label.text == "%.1f / 16.0 kg" % weight, "weight " + ui.weight_label.text)
	check(ui.haul_label.text == "%d g" % value, "haul " + ui.haul_label.text)
	check(ui.gold_label.text == "%d g" % ledger.gold, "bank " + ui.gold_label.text)

	ui.select_slot(-1)
	check(ui.name_label.text == "Nothing selected" and ui.use_button.disabled and ui.drop_button.disabled, "nothing selected, nothing to do")
	ui.select_slot(1)
	check(ui.selected == 1 and ui.name_label.text == "Miststone Fragment" and ui.rarity_label.text == "Common" and ui.category_label.text == "Crystal", "the inspector names the item")
	check(ui.stack_label.text == "2 of 12 in the stack · 1.2 kg" and ui.value_label.text == "12 g each · 24 g in all", "counts and prices it")
	check(ui.description_label.text == Economy.ITEMS.frag_miststone.description, "and describes it")
	var uses := ui.uses_box.get_children().map(func(pill: Label) -> String: return pill.text)
	check(uses == ["Merchant Sale", "Focusing Powder"], "what it is good for %s" % [uses])
	check(ui.use_button.disabled and not ui.drop_button.disabled, "a crystal can be dropped, not used")
	ui.select_slot(3)
	check(not ui.use_button.disabled, "a phial can be used")
	ui.select_slot(8)
	check(ui.name_label.text == "Empty slot" and ui.drop_button.disabled, "an empty slot says so")
	ui.select_slot(99)
	check(ui.selected == -1, "a slot that is not there selects nothing")

	var emblems := {}
	for id: String in Economy.ITEMS:
		emblems[InventoryUi.Cell.emblem_of(Economy.get_item(id))] = true
	check(emblems.size() == Economy.ITEMS.size(), "no two items share an emblem")
	await process_frame


## With real clicks.
func _check_moving(ui: InventoryUi, inventory: Inventory) -> void:
	await process_frame
	_click_cell(ui, 2)
	check(ui.selected == 2 and not ui.moving, "a click selects")
	_click_cell(ui, 2)
	check(ui.moving and "Moving Pilgrim Bell" in ui.hint_label.text, "a second click picks it up")
	_click_cell(ui, 7)
	check(inventory.slots[2].is_empty() and inventory.slots[7].get("item_id") == "pilgrim_bell" and ui.selected == 7 and not ui.moving, "a third puts it down elsewhere")
	_click_cell(ui, 7)
	_click_cell(ui, 7)
	check(not ui.moving, "or clicking it again leaves it")
	inventory.remove_at(0, 5)
	_click_cell(ui, 1)
	sounds.clear()
	_shift(true)
	_click_cell(ui, 0)
	_shift(false)
	check(inventory.slots[0].qty == 9 and inventory.slots[1].is_empty(), "shift pours one stack onto the other")
	check(sounds == ["inv_stack"], "which is heard")
	_click_cell(ui, 5)
	check(ui.selected == 5 and inventory.slots[0].qty == 9, "a plain click elsewhere moves nothing")


func _check_actions(ui: InventoryUi, inventory: Inventory) -> void:
	var used: Array[Array] = []
	var dropped: Array[Array] = []
	ui.item_used.connect(func(idx: int, effect: Dictionary) -> void: used.append([idx, effect]))
	ui.item_dropped.connect(func(id: String, qty: int, rarity: String, value: int) -> void: dropped.append([id, qty, rarity, value]))
	ui.select_slot(3)
	var effect := ui.trigger_use_selected()
	check(effect == {"mana": 35.0} and inventory.slots[3].qty == 1, "a Mana Phial is drunk for 35 mana")
	check(used == [[3, {"mana": 35.0}]], "and the game is told once")
	check(ui.cells[3].quantity.text == "x1", "the cell keeps up")
	await process_frame
	_click(ui.use_button.get_global_rect().get_center())
	check(inventory.slots[3].is_empty() and used.size() == 2 and ui.use_button.disabled, "the button drinks the last one")
	check(ui.trigger_use_selected().is_empty() and used.size() == 2, "then there is none to use")
	ui.select_slot(0)
	check(ui.trigger_use_selected().is_empty() and inventory.slots[0].qty == 9, "a crystal is not used up")

	sounds.clear()
	var taken := ui.trigger_drop_selected()
	check(taken == {"item_id": "frag_miststone", "qty": 1, "rarity": "common", "value": 12}, "one fragment is dropped %s" % [taken])
	check(inventory.slots[0].qty == 8 and dropped == [["frag_miststone", 1, "common", 12]], "one leaves the satchel, one is announced")
	check(sounds == ["inv_drop"], "and heard")
	await process_frame
	_click(ui.drop_button.get_global_rect().get_center())
	check(inventory.slots[0].qty == 7 and dropped.size() == 2, "the button does the same")
	ui.select_slot(9)
	check(ui.trigger_drop_selected().is_empty() and dropped.size() == 2, "nothing comes out of an empty slot")


func _check_sorting(ui: InventoryUi, inventory: Inventory) -> void:
	inventory.clear()
	for id: String in ["pilgrim_bell", "frag_astral_heart", "frag_miststone", "aether_focus", "frag_verdant_shard", "moonbone_idol"]:
		inventory.add_item(id, 1)
	ui.select_slot(0)
	_click(ui.value_button.get_global_rect().get_center())
	var prices := _carried(inventory).map(func(id: String) -> int: return Economy.sell_price(id))
	var falling := prices.duplicate()
	falling.sort()
	falling.reverse()
	check(prices == falling and prices.size() == 6, "sorted by value %s" % [prices])
	check(inventory.slots[ui.selected].item_id == "pilgrim_bell", "the selection stays with its item")
	inventory.move_or_swap(0, 5)
	_click(ui.rarity_button.get_global_rect().get_center())
	var ranks := _carried(inventory).map(func(id: String) -> int: return Economy.RARITIES[Economy.ITEMS[id].rarity].rank)
	check(ranks == [4, 3, 2, 1, 0, 0], "sorted by rarity %s" % [ranks])
	check(ui.cells[0].emblem.text == "AH" and ui.cells[0].color == Economy.RARITIES.legendary.color, "the cells follow")


func _check_stash(ui: InventoryUi, ledger: RefCounted) -> void:
	var worth: int = ledger.stash_value()
	check(ui.stash_label.text == "6 items · %d g" % worth and "Miststone x4" in ui.stash_names.text, "the stash is listed: " + ui.stash_label.text)
	var sale := ui.trigger_sell_stash()
	check(sale == {"sold": 6, "earned": worth, "total_gold": 75 + worth}, "and sold %s" % [sale])
	check(ui.gold_label.text == "%d g" % (75 + worth) and ui.stash_label.text == "0 items · 0 g" and ui.sell_button.disabled, "the gold is banked")
	check(ui.trigger_sell_stash().sold == 0, "there is nothing to sell twice")


func _check_volumes(ui: InventoryUi, audio: Audio) -> void:
	check(ui.BUSES == Audio.BUSES and ui.sliders.size() == 5, "a slider for each of the five buses")
	for k in ui.BUSES.size():
		var bus: String = ui.BUSES[k]
		ui.sliders[k].value = 20.0 + 10.0 * k
		var share := 0.2 + 0.1 * k
		check(is_equal_approx(audio.get_bus_volumes()[bus], share) and ui.percents[k].text == "%d%%" % roundi(share * 100.0) \
			and absf(db_to_linear(AudioServer.get_bus_volume_db(AudioServer.get_bus_index(bus))) - share) < 0.001, "%s goes to %s" % [bus, ui.percents[k].text])
	audio.set_bus_volume("Music", 0.0)
	ui.refresh()
	check(ui.sliders[3].value == 0.0 and ui.percents[3].text == "0%", "a volume set elsewhere shows")
	var slider := ui.sliders[0]
	_click(slider.global_position + Vector2(slider.size.x - 1.0, slider.size.y * 0.5))
	check(slider.value > 90.0, "and the mouse moves a slider")


## With real clicks.
func _check_lab(ui: InventoryUi, audio: Audio) -> void:
	await process_frame
	var labels := audio.get_music_styles().map(func(s: Dictionary) -> String: return s.label)
	check(ui.music_buttons.map(func(b: Button) -> String: return b.text) == labels, "a button for each music style %s" % [labels])
	check(ui.ascii_buttons.map(func(b: Button) -> String: return b.text) == Audio.ASCII_AUDIO_LABELS, "and for each ASCII audio mode")
	check(_lit(ui.music_buttons) == [0] and _lit(ui.ascii_buttons) == [0], "the first of each is lit")
	check(_lab_buttons(ui).all(func(b: Button) -> bool: return not b.disabled and b.focus_mode == Control.FOCUS_NONE), "none takes the focus")
	sounds.clear()
	for k: int in [1, 2, 3, 3, 0]:
		_click(ui.music_buttons[k].get_global_rect().get_center())
		check(audio.music_index == k and _lit(ui.music_buttons) == [k], "a click plays %s" % ui.music_buttons[k].text)
	for k: int in [1, 2, 3, 3, 0]:
		_click(ui.ascii_buttons[k].get_global_rect().get_center())
		check(audio.get_ascii_audio_mode().override_mode == k and _lit(ui.ascii_buttons) == [k], "a click sets %s" % ui.ascii_buttons[k].text)
	check(sounds.size() == 10 and sounds.all(func(event_name: String) -> bool: return event_name == "click"), "each is heard")

	var font := ui.voice_label.get_theme_font("font")
	for line in audio.get_voice_lines():
		_click(ui.voice_button.get_global_rect().get_center())
		check(ui.voice_label.text == line.label and audio.voice_player.playing, "Voice Test says " + line.label)
		check(font.get_string_size(line.label, HORIZONTAL_ALIGNMENT_LEFT, -1, 11).x <= ui.voice_label.size.x, "and its name fits")
	audio.voice_player.stop()

	audio.cycle_music_style()
	audio.set_visual_ascii_mode(1)
	ui.sync_audio_lab()
	check(_lit(ui.music_buttons) == [1] and _lit(ui.ascii_buttons) == [0], "a style set elsewhere shows")
	var named := func(k: int) -> bool: return ui.ascii_buttons[k].get_theme_color("font_color") == CozyHud.CYAN
	check(range(4).filter(named) == [3], "as does what Auto comes down to")
	audio.set_music_style(0)
	audio.set_visual_ascii_mode(0)
	ui.refresh()
	check(_lit(ui.music_buttons) == [0] and range(4).filter(named) == [2], "refresh() sees to it too")


func _lab_buttons(ui: InventoryUi) -> Array[Button]:
	return ui.music_buttons + ui.ascii_buttons + [ui.voice_button] as Array[Button]


func _lit(buttons: Array[Button]) -> Array:
	return range(buttons.size()).filter(func(k: int) -> bool: return buttons[k].button_pressed)


func _check_reveal(ui: InventoryUi) -> void:
	var before := ui._card_box.border_color
	ui.set_reveal(1.0)
	check(ui._card_box.border_color.is_equal_approx(CozyHud.EMERALD), "reveal turns the frame to emerald")
	ui.set_reveal(0.0)
	check(ui._card_box.border_color == before, "and back")


## With real clicks.
func _check_art_toggle(ui: InventoryUi) -> void:
	var told: Array[bool] = []
	ui.on_art_version_fn = func(use_v2: bool) -> void: told.append(use_v2)
	await process_frame
	check(ui.art_button.text == "Art [U]: B (Refined)" and ui.art_button.button_pressed, "the refined art is on to begin with")
	sounds.clear()
	_click(ui.art_button.get_global_rect().get_center())
	check(ui.art_button.text == "Art [U]: A (Orig)" and not ui.art_button.button_pressed and told == [false], "a click brings back the original")
	await process_frame
	_click(ui.art_button.get_global_rect().get_center())
	check(ui.art_v2 and ui.art_button.button_pressed and told == [false, true], "another the refined")
	check(sounds == ["click", "click"], "both are heard")
	ui.set_art_version(false)
	check(ui.art_button.text == "Art [U]: A (Orig)" and told.size() == 2, "a version set elsewhere shows, and is not reported back")
	ui.set_art_version(true)


## With real clicks.
func _check_safe_pocket(ui: InventoryUi, inventory: Inventory) -> void:
	var told: Array[int] = []
	ui.on_safe_pocket_changed_fn = func() -> void: told.append(inventory.safe_pocket.size())
	inventory.clear()
	inventory.add_item("frag_voidglass", 2)
	inventory.add_item("mana_phial", 1)
	ui.select_slot(-1)
	await process_frame
	check(ui.safe_label.text == "SAFE POCKET (0 / 1) · Survives defeat · Thief-proof" and ui.safe_cells.size() == 1, ui.safe_label.text)
	check(ui.safe_strip.get_global_rect().position.y >= ui.grid.get_global_rect().end.y, "right below the slots")
	check(ui.safe_button.disabled, "nothing selected, nothing to move")
	_click_cell(ui, 0)
	check(not ui.safe_button.disabled and ui.safe_button.text == "Move to Safe", "a stack can be moved to safety")
	_click(ui.safe_button.get_global_rect().get_center())
	check(inventory.slots[0].is_empty() and inventory.safe_pocket == [{"item_id": "frag_voidglass", "qty": 2}] and told == [1], "the button moves it, and the game is told")
	check(ui.safe_cells[0].quantity.text == "x2" and ui.safe_label.text.begins_with("SAFE POCKET (1 / 1)"), "the strip shows it")
	check(ui.safe_selected == 0 and ui.selected == -1 and ui.name_label.text == Economy.ITEMS.frag_voidglass.name, "the selection goes with it")
	check(ui.safe_button.text == "Remove from Safe" and ui.use_button.disabled and ui.drop_button.disabled, "in there it is neither used nor dropped")
	check(ui.trigger_drop_selected().is_empty() and ui.trigger_use_selected().is_empty() and inventory.safe_pocket[0].qty == 2, "not by the game either")

	_click_cell(ui, 1)
	check(ui.selected == 1 and ui.safe_selected == -1 and not ui.use_button.disabled, "a click in the satchel leaves the pocket")
	sounds.clear()
	_click(ui.safe_button.get_global_rect().get_center())
	check(told.size() == 1 and not inventory.slots[1].is_empty() and ui.hint_label.text == "The safe pocket is full.", ui.hint_label.text)
	check(sounds == ["inv_full"], "which is heard")
	_click(ui.safe_cells[0].get_global_rect().get_center())
	check(ui.safe_selected == 0 and ui.selected == -1 and told.size() == 1, "a click selects what is safe")
	_click(ui.safe_button.get_global_rect().get_center())
	check(inventory.safe_pocket.is_empty() and ui.selected == 0 and inventory.slots[0].get("qty") == 2 and told == [1, 0], "the button takes it out again")
	_click_cell(ui, 0)
	_click(ui.safe_cells[0].get_global_rect().get_center())
	check(ui.moving == false and inventory.safe_pocket.size() == 1, "an item picked up can be put down in the pocket")
	ui.trigger_safe_selected()
	ui.select_slot(1)
	_shift(true)
	_click(ui.safe_cells[0].get_global_rect().get_center())
	_shift(false)
	check(inventory.safe_pocket[0].item_id == "mana_phial", "shift does it at once")

	inventory.clear()
	while inventory.add_item("pilgrim_bell", 1).added > 0:
		pass
	ui.select_safe_slot(0)
	var deal := ui.trigger_safe_selected()
	check(not deal.ok and deal.moved == 0 and inventory.safe_pocket.size() == 1 and ui.safe_selected == 0, "a full satchel takes nothing back: " + ui.hint_label.text)
	inventory.clear()
	inventory.set_satchel_tier(2)
	check(ui.safe_cells.size() == 2 and ui.safe_label.text.begins_with("SAFE POCKET (1 / 2)"), "a better satchel has two safe slots")
	inventory.add_item("frag_miststone", 3)
	ui.select_slot(0)
	ui.trigger_safe_selected()
	check(inventory.safe_pocket.size() == 2 and ui.safe_selected == 1, "and fills both")
	inventory.forfeit_main_satchel_on_defeat()
	check(ui.safe_cells.map(func(cell: InventoryUi.Cell) -> String: return cell.quantity.text) == ["x1", "x3"], "a defeat leaves them be")
	inventory.load_safe_pocket([] as Array[Dictionary])
	inventory.set_satchel_tier(1)
	ui.on_safe_pocket_changed_fn = Callable()


## The card must not grow, whatever is in it: every item, every satchel, every window.
func _check_ui_layout(ui: InventoryUi, inventory: Inventory) -> void:
	inventory.clear()
	for tier in Economy.SATCHELS.size():
		inventory.set_satchel_tier(tier)
		ui.refresh()
		check(ui.cells.size() == Economy.SATCHELS[tier].slots, "satchel %d has %d cells" % [tier, ui.cells.size()])
		var fits := true
		var readable := {}
		for id: String in Economy.ITEMS:
			inventory.clear()
			inventory.add_item(id, 1)
			ui.select_slot(0)
			await process_frame
			await process_frame
			fits = fits and _card_holds(ui)
			for odd in _unreadable(ui):
				readable[odd] = true
		check(fits, "every item fits the card")
		check(readable.is_empty(), "every character is in the font %s" % [readable.keys()])
	inventory.load_safe_pocket([{"item_id": "frag_miststone", "qty": 12}, {"item_id": "floppy_cipher", "qty": 1}] as Array[Dictionary])
	ui.select_safe_slot(0)
	await process_frame
	var parts: Array[Control] = [ui.title_label, ui.close_button, ui.slots_label, ui.weight_label, ui.haul_label, ui.gold_label,
		ui.hint_label, ui.name_label, ui.rarity_label, ui.stack_label, ui.value_label, ui.description_label, ui.uses_box,
		ui.use_button, ui.drop_button, ui.value_button, ui.rarity_button, ui.stash_label, ui.stash_names, ui.sell_button]
	parts.append_array(ui.cells)
	parts.append_array(ui.sliders)
	parts.append_array(_lab_buttons(ui))
	parts.append(ui.voice_label)
	parts.append_array(ui.safe_cells)
	parts.append_array([ui.safe_label, ui.safe_button, ui.art_button] as Array[Control])
	for window in WINDOWS:
		root.size = window
		await process_frame
		var tag := "%dx%d" % [window.x, window.y]
		check(_inside([ui.card], window) and ui.card.size == InventoryUi.CARD_SIZE, "%s: the card is in view" % tag)
		check((ui.card.get_global_rect().get_center() - Vector2(window) * 0.5).length() <= 1.0, "%s: and centred" % tag)
		check(_card_holds(ui) and _apart(parts), "%s: nothing in it overlaps or sticks out" % tag)
		clicks.clear()
		_click(Vector2(window) - Vector2(2, 2))
		check(clicks.is_empty(), "%s: the shade reaches the corner" % tag)
	inventory.load_safe_pocket([] as Array[Dictionary])
	inventory.set_satchel_tier(0)
	check(ui.cells.size() == 8 and ui.grid.get_child_count() == 8, "a smaller satchel drops the spare cells")
	ui.set_open(false)


# The workshops

func _check_stations() -> void:
	var hub := Hub.new()
	root.add_child(hub)
	hub.setup(func(x: float, z: float) -> float: return 0.4 + 0.01 * x + 0.02 * z)
	var stats := hub.get_stats()
	check(stats == {"stations": 3, "art_version": "B", "v2_loaded": 3, "hearth_loaded": true, "lights": 0}, "three stations and a hearth, refined, unlit %s" % [stats])
	var spots := {"tailor": Vector2(19.0, 14.6), "cauldron": Vector2(5.6, 14.4), "lectern": Vector2(12.2, 23.2)}
	var middle := Vector2(12.2, 16.2)
	for k in 3:
		var id: String = Hub.STATIONS[k].id
		var station := hub.stations[k]
		var at := Vector2(station.position.x, station.position.z)
		check(at.is_equal_approx(spots[id]) and is_equal_approx(station.position.y, 0.4 + 0.01 * at.x + 0.02 * at.y), "the %s stands on the ground at %s" % [id, at])
		var front := Vector2(station.basis.z.x, station.basis.z.z)
		check(front.dot((middle - at).normalized()) > 0.999, "and faces the middle")
		var close := (middle - at).normalized() * 1.6 + at
		var said: Dictionary = hub.step(DT, Vector3(close.x, station.position.y, close.y)).prompt
		check(said == {"action": "hub", "station": id, "label": "[F] Open %s" % Hub.STATIONS[k].name, "detail": Hub.STATIONS[k].detail}, said.get("label", "no prompt"))
		check(hub.is_blocked(at.x, at.y, 0.3) and not hub.is_blocked(close.x, close.y, 0.3), "it is solid, with room in front")
		check(absf(at.distance_to(middle) - 7.0) < 0.2, "%.1f m from the hearth" % at.distance_to(middle))
		check(spots.values().all(func(other: Vector2) -> bool: return other == spots[id] or other.distance_to(at) >= 9.5), "and 9.5 m or more from the other two")
	var warp := Vector2(12.2, 20.0)
	check(hub.step(DT, Vector3(warp.x, 0.4, warp.y)).prompt.is_empty(), "no station answers at the warp")
	for spot: Vector2 in spots.values() + [middle]:
		check(spot.distance_to(warp) >= 2.6, "the warp is %.1f m from %s" % [spot.distance_to(warp), spot])
	check(not hub.is_blocked(warp.x, warp.y, 1.9), "and has open ground about it")
	check(hub.get_nearest_station(Vector3(12.2, 0.6, 25.7)).station == "lectern", "2.5 m is in reach")
	check(hub.get_nearest_station(Vector3(12.2, 0.6, 25.9)).is_empty(), "2.7 m is not")
	check(hub.get_nearest_station(Vector3(12.2, 0.6, 25.9), 3.0).get("station") == "lectern", "unless asked for")
	check(hub.get_nearest_station(Vector3(12.2, -3.0, 23.2)).is_empty(), "nor is another level")

	# The compass hearth: on the ground, round, solid, and where the fire is heard.
	var ground := 0.4 + 0.01 * middle.x + 0.02 * middle.y
	check(hub.hearth.position.is_equal_approx(Vector3(middle.x, ground, middle.y)), "the hearth stands on the ground at %s" % middle)
	check(hub.step(DT, Vector3.ZERO).hearth_pos.is_equal_approx(Vector3(middle.x, ground + 1.8, middle.y)), "and is heard from its fire")
	for model: Node3D in [hub.hearth_a, hub.hearth_b]:
		var box := _bounds(model)
		check(absf(box.position.y) < 0.01 and box.end.y > 2.5 and box.end.y < 3.0, "%s stands %.2f m tall" % [model.name, box.end.y])
		check(maxf(maxf(-box.position.x, box.end.x), maxf(-box.position.z, box.end.z)) <= Hub.HEARTH_RADIUS, "and within its circle")
	var is_round := func() -> bool: return hub.is_blocked(middle.x, middle.y, 0.0) and range(24).all(func(k: int) -> bool:
		var out := Vector2.from_angle(TAU * k / 24.0)
		var touching := middle + out * (1.83 + 0.32)
		var clear := middle + out * (1.87 + 0.32)
		return hub.is_blocked(touching.x, touching.y, 0.32) and not hub.is_blocked(clear.x, clear.y, 0.32))
	check(is_round.call(), "it is solid 1.85 m out all round, and no further")
	check(hub.hearth_b.is_visible_in_tree() and not hub.hearth_a.is_visible_in_tree(), "the refined hearth shows")
	hub.set_art_version(false)
	check(hub.hearth_a.is_visible_in_tree() and not hub.hearth_b.is_visible_in_tree(), "set_art_version(false) shows the plain one")
	check(is_round.call(), "just as solid")
	hub.set_art_version(true)
	check(hub.hearth_b.is_visible_in_tree() and not hub.hearth_a.is_visible_in_tree(), "and back again")

	var shown := func(versions: Array[Node3D]) -> bool: return versions.all(func(v: Node3D) -> bool: return v.is_visible_in_tree())
	var hidden := func(versions: Array[Node3D]) -> bool: return versions.all(func(v: Node3D) -> bool: return not v.is_visible_in_tree())
	check((hub.versions_a + hub.versions_b).all(func(v: Node3D) -> bool: return not v.find_children("*", "MeshInstance3D", true, false).is_empty()), "both versions are built")
	check(shown.call(hub.versions_b) and hidden.call(hub.versions_a), "the refined ones show")
	hub.set_art_version(false)
	check(shown.call(hub.versions_a) and hidden.call(hub.versions_b) and hub.get_stats().art_version == "A", "set_art_version(false) swaps all three")
	check(hub.is_blocked(19.0, 14.6, 0.3) and hub.get_stats().lights == 0, "still solid, still unlit")
	hub.set_art_version(true)
	check(shown.call(hub.versions_b) and hidden.call(hub.versions_a), "and back")
	for moving: Dictionary in [hub._rings, hub._bubbles]:
		var before := moving.keys().map(func(part: Node3D) -> Transform3D: return part.transform)
		for i in 30:
			hub.step(DT, Vector3.ZERO)
		var after := moving.keys().map(func(part: Node3D) -> Transform3D: return part.transform)
		check(moving.size() == 2 and range(2).all(func(k: int) -> bool: return not before[k].is_equal_approx(after[k]) \
			and before[k].origin.distance_to(after[k].origin) < 0.05), "the %s in both versions, in place" % ("rings turn" if moving == hub._rings else "brews bob"))
	hub.set_reveal(1.0)
	check(hub._reveal_paints.all(func(paint: ShaderMaterial) -> bool: return paint.get_shader_parameter("reveal") == 1.0), "the reveal reaches them")
	hub.set_reveal(0.0)
	hub.queue_free()


## The box around all of a model's meshes, in the model's own space.
func _bounds(model: Node3D) -> AABB:
	var box := AABB()
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		var own: AABB = model.global_transform.affine_inverse() * node.global_transform * node.get_aabb()
		box = own if box.size == Vector3.ZERO else box.merge(own)
	return box


func _check_hub_ui() -> void:
	var deals: Array[Array] = []
	var inventory := Inventory.new()
	var ledger := Economy.ExpeditionLedger.new(false)
	var rep := Reputation.new()
	var ui := HubUi.new()
	root.add_child(ui)
	sounds.clear()
	ui.ui_sound.connect(func(event_name: String) -> void: sounds.append(event_name))
	ui.on_transaction_fn = func(kind: String, result: Dictionary) -> void: deals.append([kind, result])
	ui.setup(ledger, inventory, rep)
	check(ui.name == &"CozyHubUi" and not ui.is_open(), "CozyHubUi, closed to begin with")
	clicks.clear()
	_click(Vector2(root.size) * 0.5)
	check(clicks.size() == 1, "closed, it takes no clicks")
	ui.open_station("nowhere")
	check(not ui.is_open(), "there is no such station")
	for id: String in HubUi.TABS:
		ui.open_station(id)
		check(ui.is_open() and ui.pages.keys().filter(func(page: String) -> bool: return ui.pages[page].visible) == [id], "it opens at the %s" % id)
		ui.close()
	check(not ui.is_open() and sounds.has("inv_open") and sounds.has("inv_close"), "and closes, both heard")
	ui.open_station("tailor")
	await process_frame
	for id: String in ["lectern", "cauldron", "tailor"]:
		_click(ui.tab_buttons[id].get_global_rect().get_center())
		check(ui.station == id and ui.pages[id].visible and ui.tab_buttons[id].button_pressed, "a click turns to the %s" % id)
		await process_frame
	clicks.clear()
	_click(Vector2(3, 3))
	check(clicks.is_empty(), "open, no click reaches the world")

	await _check_tailor(ui, ledger, inventory, rep, deals)
	await _check_cauldron(ui, ledger, inventory, deals)
	await _check_lectern(ui, ledger, inventory, rep, deals)
	check(sounds.all(func(event_name: String) -> bool: return Audio.UI_EVENTS.has(event_name)), "every sound asked for exists")
	ui.set_reveal(1.0)
	check(ui._card_box.border_color.is_equal_approx(CozyHud.EMERALD), "reveal turns the frame to emerald")
	ui.set_reveal(0.0)
	await _check_hub_layout(ui)
	ui.setup(ledger, inventory, null)
	check(ui.rank_label.text == "Outsider" and not ui.turn_in("frag_miststone").ok and not ui.pay_fine().ok, "without a reputation it still opens")
	_click(ui.close_button.get_global_rect().get_center())
	check(not ui.is_open(), "the close button closes it")
	ui.queue_free()
	await process_frame


func _check_tailor(ui: HubUi, ledger: RefCounted, inventory: Inventory, rep: Reputation, deals: Array[Array]) -> void:
	check(ui.gold_label.text == "0 g" and ui.standing_label.text == "Outsider · 0" and ui.discount_label.text == "0%", "no gold, no standing, no discount")
	for tier: int in [2, 3]:
		var satchel: Dictionary = Economy.SATCHELS[tier]
		var offer: HubUi.Offer = ui.pack_offers[tier]
		check(offer.title.text == satchel.name and offer.note.text == "Tier %d · %d slots · %.1f kg · %d safe slots" % [tier, satchel.slots, satchel.weight, satchel.safe_slots], offer.note.text)
	check(_pills(ui.pack_offers[2]) == ["280 g", "Verdant 0/2", "Silverleaf Herb 0/2"], "tier 2 costs %s" % [_pills(ui.pack_offers[2])])
	check(ui.pack_offers[2].button.disabled and ui.pack_offers[3].button.text == "Locked", "too dear, and tier 3 comes after tier 2")
	check(ui.provision_offers.keys() == Progression.SHOP_STOCK.keys() and ui.provision_offers.values().all(func(offer: HubUi.Offer) -> bool: return offer.button.disabled), "all four provisions, none affordable")
	check(ui.provision_offers.scroll_astral_recall.button.text == "Needs Seeker", "the scroll needs a rank")
	check(not ui.buy("moss_tonic").ok and deals.is_empty() and ui.status_label.text == "Not enough banked gold.", "a refusal says why, and tells nobody")

	ledger.stash = {"pilgrim_bell": 3}
	var worth: int = ledger.stash_value()
	ui.refresh()
	check(ui.stash_label.text == "3 items · %d g" % worth, "the stash: " + ui.stash_label.text)
	_click(ui.sell_button.get_global_rect().get_center())
	check(ledger.gold == worth and ledger.stash.is_empty() and ui.sell_button.disabled and ui.gold_label.text == "%d g" % worth, "is sold")
	check(deals.size() == 1 and deals[0][0] == "sell" and deals[0][1].ok and deals[0][1].earned == worth, "and the game is told")

	ledger.gold = 1000
	rep.standing = 250
	ui.refresh()
	check(ui.standing_label.text == "Acolyte · 250" and ui.discount_label.text == "15%", "an Acolyte gets 15% off")
	var price: int = Progression.quote_provision("mana_phial", ledger, inventory, rep).gold_cost
	check(price < 55 and _pills(ui.provision_offers.mana_phial) == ["%d g" % price], "a phial is %d g instead of 55" % price)
	await process_frame
	_click(ui.provision_offers.mana_phial.button.get_global_rect().get_center())
	check(ledger.gold == 1000 - price and _carried(inventory).has("mana_phial") and deals[-1][0] == "buy" and deals[-1][1].item_id == "mana_phial", ui.status_label.text)
	inventory.add_item("silverleaf_herb", 2)
	ledger.stash = {"frag_verdant_shard": 2}
	ui.refresh()
	check(_pills(ui.pack_offers[2]).slice(1) == ["Verdant 2/2", "Silverleaf Herb 2/2"], "stash and satchel both count")
	await process_frame
	_click(ui.pack_offers[2].button.get_global_rect().get_center())
	check(ledger.satchel_tier == 2 and inventory.max_slots == 12 and deals[-1][0] == "upgrade_pack" and deals[-1][1].tier == 2, ui.status_label.text)
	check(ui.pack_offers[2].button.text == "Equipped" and ui.pack_offers[2].button.disabled and not ui.pack_offers[2].costs.visible, "it is equipped")
	check(ui.pack_offers[3].button.text == "Upgrade" and ui.pack_offers[3].button.disabled, "the next is unlocked, but wants materials")


func _check_cauldron(ui: HubUi, ledger: RefCounted, inventory: Inventory, deals: Array[Array]) -> void:
	ui.open_station("cauldron")
	check(ui.recipe_offers.keys() == Progression.CRAFT_RECIPES.keys(), "all five recipes")
	check(range(5).all(func(k: int) -> bool: return ui.recipe_offers.values()[k].note.text.begins_with(Progression.CRAFT_RECIPES.values()[k].summary)), "each says what it does")
	inventory.clear()
	ledger.stash = {"silverleaf_herb": 1}
	inventory.add_item("silverleaf_herb", 1)
	ui.refresh()
	var salve: HubUi.Offer = ui.recipe_offers.greater_salve
	check(_pills(salve).slice(1) == ["Silverleaf Herb 2/2", "Moonveil Mushroom 0/1"] and salve.button.disabled, "a salve needs %s" % [_pills(salve)])
	inventory.add_item("moonveil_shroom", 1)
	check(not salve.button.disabled and _pills(salve)[2] == "Moonveil Mushroom 1/1", "the satchel's changes show at once")
	await process_frame
	_click(salve.button.get_global_rect().get_center())
	check(_carried(inventory).has("greater_salve") and not _carried(inventory).has("moonveil_shroom") and ledger.stash.get("silverleaf_herb", 0) == 0, ui.status_label.text)
	check(deals[-1][0] == "craft_brew" and deals[-1][1].item_id == "greater_salve" and salve.button.disabled, "one is brewed, and the game is told")


func _check_lectern(ui: HubUi, ledger: RefCounted, inventory: Inventory, rep: Reputation, deals: Array[Array]) -> void:
	inventory.clear()
	ledger.stash = {}
	ledger.gold = 5000
	rep.standing = 0
	ui.open_station("lectern")
	check(ui.spell_offers.keys() == ["phase_blink", "aether_snare", "starlight_nova"] and ui.focus_offers.keys() == [1, 2, 3], "three spells, three focuses")
	check(ui.spell_offers.aether_snare.button.text == "Needs Seeker" and ui.spell_offers.starlight_nova.button.text == "Needs Acolyte", "two spells need a rank")
	check(ui.focus_offers[2].button.text == "Locked" and ui.focus_offers[1].button.disabled, "the focuses come in order")
	ledger.stash = {"frag_aetherite": 4}
	ui.refresh()
	await process_frame
	_click(ui.spell_offers.phase_blink.button.get_global_rect().get_center())
	check(ledger.unlocked_spells.has("phase_blink") and deals[-1][0] == "unlock_spell" and deals[-1][1].spell_id == "phase_blink", ui.status_label.text)
	check(ui.spell_offers.phase_blink.button.text == "Known" and ui.spell_offers.phase_blink.button.disabled, "and is known")
	await process_frame
	_click(ui.focus_offers[1].button.get_global_rect().get_center())
	check(ledger.staff_focus_tier == 1 and deals[-1][0] == "staff_focus" and deals[-1][1].tier == 1, ui.status_label.text)
	check(ui.focus_offers[1].button.text == "Equipped" and ui.focus_offers[2].button.text == "Attune", "it is equipped, the next unlocked")

	check(ui.rank_label.text == "Outsider" and ui.standing_bar.amount.text == "0 / 100" and ui.standing_bar.ratio == 0.0, "standing " + ui.standing_bar.amount.text)
	check(ui.no_relics_label.visible and ui.relic_rows.keys() == Reputation.RELIC_STANDING.keys() and _held_relics(ui).is_empty(), "no relics to return")
	check(not ui.wanted_badge.visible and not ui.fine_button.visible, "nothing to atone for")
	ledger.stash = {"frag_aetherite": 1}
	inventory.add_item("frag_miststone", 2)
	inventory.add_item("oracle_codex_folio", 1)
	check(_held_relics(ui) == ["frag_miststone", "frag_aetherite", "oracle_codex_folio"] and not ui.no_relics_label.visible, "relics in stash and satchel are listed")
	await process_frame
	await process_frame
	_click(ui.relic_buttons.frag_aetherite.get_global_rect().get_center())
	check(rep.standing == 60 and ledger.stash.is_empty() and deals[-1][0] == "turn_in" and deals[-1][1].standing_gain == 60, ui.status_label.text)
	check(ui.standing_bar.amount.text == "60 / 100" and is_equal_approx(ui.standing_bar.ratio, 0.6) and not ui.relic_rows.frag_aetherite.visible, "the bar follows")

	rep.record_witnessed_theft(300)
	ui.refresh()
	var fine: int = rep.get_rank().bounty_gold
	check(ui.wanted_badge.visible and ui.fine_button.visible and ui.fine_button.text == "Pay Restitution Fine · %d g" % fine, ui.fine_button.text)
	ledger.gold = fine - 1
	ui.refresh()
	check(ui.fine_button.disabled and not ui.pay_fine().ok and rep.get_rank().wanted, "one gold short is not enough")
	ledger.gold = fine + 10
	ui.refresh()
	await process_frame
	await process_frame
	_click(ui.fine_button.get_global_rect().get_center())
	check(ledger.gold == 10 and not rep.get_rank().wanted and not ui.fine_button.visible and deals[-1][0] == "pay_fine" and deals[-1][1].cost == fine, ui.status_label.text)
	rep.record_witnessed_theft(300)
	ui.refresh()
	var pardon := ui.turn_in("oracle_codex_folio")
	check(pardon.cleared_wanted and not ui.wanted_badge.visible and "pardoned" in ui.status_label.text, "or a great relic buys a pardon")
	check(deals.all(func(deal: Array) -> bool: return deal[1].ok), "only what went through was reported")


## Nothing sticks out, overlaps or is cut off, on any tab, in any window, rich or poor.
func _check_hub_layout(ui: HubUi) -> void:
	var poor := [Economy.ExpeditionLedger.new(false), Inventory.new(), Reputation.new()]
	var wanted := [Economy.ExpeditionLedger.new(false), Inventory.new(3), Reputation.new()]
	wanted[0].gold = 1234567
	wanted[0].satchel_tier = 3
	for id: String in Economy.ITEMS:
		wanted[0].stash[id] = 48
	wanted[2].standing = 480
	wanted[2].record_guard_assault(true)
	var master := [Economy.ExpeditionLedger.new(false), Inventory.new(3), Reputation.new()]
	master[0].satchel_tier = 3
	master[0].staff_focus_tier = 3
	master[0].unlocked_spells.assign(Progression.SPELL_UNLOCKS.keys())
	master[2].standing = 900
	var states := {"poor": poor, "wanted": wanted, "a master": master}
	for state: String in states:
		ui.setup.callv(states[state])
		for id: String in HubUi.TABS:
			ui.open_station(id)
			for window in WINDOWS:
				root.size = window
				await process_frame
				await process_frame
				var fits := _inside([ui.card] as Array[Control], window) and _card_holds(ui) and _apart(_leaves(ui.card))
				check(fits and _cut_off(ui.card).is_empty(), "%s at the %s, %dx%d: all fits %s" % [state, id, window.x, window.y, _cut_off(ui.card)])
		check(_unreadable(ui).is_empty(), "every character is in the font %s" % [_unreadable(ui)])
	check(_held_relics(ui).is_empty() and ui.rank_label.text == "Trusted" and ui.pack_offers[2].button.text == "Outgrown", "a master has it all")
	clicks.clear()
	_click(Vector2(root.size) - Vector2(2, 2))
	check(clicks.is_empty(), "the shade reaches the corner")


func _pills(offer: HubUi.Offer) -> Array:
	return offer.costs.get_children().map(func(pill: Label) -> String: return pill.text)


func _held_relics(ui: HubUi) -> Array:
	return ui.relic_rows.keys().filter(func(id: String) -> bool: return ui.relic_rows[id].visible)


# Helpers

## Every label and button that shows, those within a meter apart: they lie on its bar.
func _leaves(from: Node) -> Array:
	return _labels(from).filter(func(part: Control) -> bool:
		return part.is_visible_in_tree() and not part.get_parent() is CozyHud.Meter)


## Single lines with too little room for their text.
func _cut_off(from: Node) -> Array:
	return _leaves(from).filter(func(part: Control) -> bool:
		if not part is Label or part.autowrap_mode != TextServer.AUTOWRAP_OFF:
			return false
		var wide := part.get_theme_font("font").get_string_size(part.text, HORIZONTAL_ALIGNMENT_LEFT, -1, part.get_theme_font_size("font_size")).x
		return wide > part.size.x + 0.5).map(func(part: Label) -> String: return part.text)


func _click(spot: Vector2) -> void:
	for pressed: bool in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = spot
		click.global_position = spot
		root.push_input(click, true)


func _click_cell(ui: InventoryUi, idx: int) -> void:
	_click(ui.cells[idx].get_global_rect().get_center())


func _shift(down: bool) -> void:
	var key := InputEventKey.new()
	key.keycode = KEY_SHIFT
	key.pressed = down
	Input.parse_input_event(key)
	Input.flush_buffered_events()


func _carried(inventory: Inventory) -> Array:
	return inventory.slots.filter(func(slot: Dictionary) -> bool: return not slot.is_empty()) \
		.map(func(slot: Dictionary) -> String: return slot.item_id)


func _inside(parts: Array[Control], window: Vector2i) -> bool:
	return parts.all(func(part: Control) -> bool: return Rect2(Vector2.ZERO, window).encloses(part.get_global_rect()))


func _apart(parts: Array) -> bool:
	for a in parts.size():
		for b in a:
			if parts[a].get_global_rect().intersects(parts[b].get_global_rect()):
				print("      %s %s meets %s %s" % [parts[a], parts[a].get_global_rect(), parts[b], parts[b].get_global_rect()])
				return false
	return true


## True if the card has kept its size and all that shows lies within it.
func _card_holds(ui: CanvasLayer) -> bool:
	var inner: Rect2 = ui.card.get_global_rect().grow(-8.0)
	for part: Control in ui.card.find_children("*", "Control", true, false):
		if part.is_visible_in_tree() and not inner.encloses(part.get_global_rect()):
			print("      %s %s sticks out of %s" % [part, part.get_global_rect(), inner])
			return false
	return ui.card.size == ui.CARD_SIZE


func _labels(from: Node) -> Array:
	return from.find_children("*", "Label", true, false) + from.find_children("*", "Button", true, false)


func _text_of(from: Node) -> String:
	return "\n".join(_labels(from).map(func(part: Control) -> String: return part.text))


## Characters that would show as a box.
func _unreadable(from: Node) -> Array[String]:
	var odd: Array[String] = []
	for letter in _text_of(from):
		if letter != "\n" and not ThemeDB.fallback_font.has_char(letter.unicode_at(0)):
			odd.append(letter)
	return odd
