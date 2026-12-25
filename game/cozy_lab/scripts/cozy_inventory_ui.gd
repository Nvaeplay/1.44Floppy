extends CanvasLayer
## The satchel, opened over the game: what is carried, a closer look at one item, the banked
## stash and the volumes. It asks the inventory, the ledger and the audio to do the work and
## only shows the result, so it never keeps a count of its own.
##
## It reads no keys. Whoever does calls toggle(). While closed it takes no mouse events, while
## open it takes them all.

const Hud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")

signal opened
signal closed
## One was used up. `effect` is what it restores, such as {mana: 35.0}: apply it to the vitals.
signal item_used(slot_idx: int, effect: Dictionary)
## Already out of the satchel. `value` is the price of one, as CozyCrystals.spawn_drop() wants.
signal item_dropped(item_id: String, qty: int, rarity: String, value: int)
## A name for CozyAudio.play_ui_event(). Nothing is played from here.
signal ui_sound(event_name: String)

const CARD_SIZE := Vector2(760, 528)
const BUSES: Array[String] = ["Master", "Ambience", "SFX", "Music", "UI"]
const COLUMNS := 5
const CELL_GAP := 6
const CELL_WIDTH := 80.0
const CELL_HEIGHT := 88.0
const LOW_CELL_HEIGHT := 66.0       ## for a satchel of four rows
const INSPECTOR_WIDTH := 286.0
const LEATHER := Color("1a1030")
const HINT := "Click an item to inspect it. Click it again to move it."
## The Dev Audio Lab, in the order of CozyAudio.MUSIC_STYLES and CozyAudio.AsciiAudioMode.
const MUSIC_LABELS: Array[String] = ["Sparse", "Melodic", "Dungeon Synth", "Tension/Silent"]
const ASCII_LABELS: Array[String] = ["Auto [G]", "Organic", "Fracture", "Cyber-Occult"]
const NO_LINE := "No line played yet"
## How many corners the plate behind an emblem has.
const EMBLEM_SIDES := {"crystal": 4, "relic": 6, "scroll": 5, "artifact": 8, "consumable": 24}

var card: PanelContainer
var grid: GridContainer
var cells: Array[Cell] = []
var selected := -1
## True once the selected item was clicked again: the next slot clicked is where it goes.
var moving := false
var reveal := 0.0

var title_label: Label
var slots_label: Label
var weight_label: Label
var haul_label: Label
var gold_label: Label
var hint_label: Label
var name_label: Label
var rarity_label: Label
var category_label: Label
var stack_label: Label
var value_label: Label
var description_label: Label
var uses_box: HFlowContainer
var stash_label: Label
var stash_names: Label
var close_button: Button
var use_button: Button
var drop_button: Button
var value_button: Button
var rarity_button: Button
var sell_button: Button
var sliders: Array[HSlider] = []    ## in the order of BUSES, 0 to 100
var percents: Array[Label] = []
var music_buttons: Array[Button] = []
var ascii_buttons: Array[Button] = []
var voice_button: Button
var voice_label: Label

var _inventory: RefCounted
var _ledger: RefCounted
var _audio: Node
var _shade: ColorRect
var _card_box: StyleBoxFlat
var _accented: Array[Label] = []


## One slot of the satchel.
class Cell extends Button:
	var emblem: Label
	var quantity: Label
	var caption: Label
	var color := Hud.BEVEL_LIGHT
	var sides := 0                      ## 0 while empty


	func _init() -> void:
		focus_mode = Control.FOCUS_NONE
		clip_contents = true
		emblem = _add_label(20)
		quantity = _add_label(11)
		quantity.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		caption = _add_label(10)
		caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		caption.max_lines_visible = 2
		caption.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		caption.add_theme_constant_override("line_spacing", -2)


	func _add_label(font_size: int) -> Label:
		var label := Hud._make_label("", font_size, Hud.IVORY)
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		add_child(label)
		return label


	func fit(cell_size: Vector2) -> void:
		custom_minimum_size = cell_size
		var name_top := cell_size.y - 29.0
		emblem.position = Vector2(0, 4)
		emblem.size = Vector2(cell_size.x, name_top - 4.0)
		quantity.position = Vector2(4, 3)
		quantity.size = Vector2(cell_size.x - 9.0, 15)
		caption.position = Vector2(4, name_top)
		caption.size = Vector2(cell_size.x - 8.0, 26)


	func show_stack(slot: Dictionary) -> void:
		sides = 0
		color = Hud.BEVEL_LIGHT
		emblem.text = ""
		quantity.text = ""
		caption.text = ""
		if not slot.is_empty():
			var item := Economy.get_item(slot.item_id)
			sides = EMBLEM_SIDES.get(item.category, 4)
			color = Economy.RARITIES[item.rarity].color
			emblem.text = emblem_of(item)
			quantity.text = "x%d" % slot.qty
			caption.text = short_name(item)
		emblem.add_theme_color_override("font_color", color.lerp(Color.WHITE, 0.45))
		queue_redraw()


	## Fit for a small cell.
	static func short_name(item: Dictionary) -> String:
		return (item.name as String).trim_suffix(" Fragment")


	## Two letters that stand for an item: "Mi" for a Miststone, "PB" for a Pilgrim Bell.
	## The glyphs in the item table are not in the font.
	static func emblem_of(item: Dictionary) -> String:
		var words := short_name(item).split(" ")
		return words[0].left(2) if words.size() == 1 else words[0].left(1) + words[-1].left(1)


	## `held` is the item being moved, which is drawn faint.
	func paint(chosen: bool, held: bool) -> void:
		for state: String in ["normal", "hover", "pressed"]:
			var box := Hud._make_box()
			box.bg_color = LEATHER.lightened(0.0 if state == "normal" else 0.08)
			if sides > 0:
				box.bg_color = box.bg_color.lerp(color, 0.1)
			box.border_color = Hud.IVORY if chosen else color if sides > 0 else Hud.BEVEL_LIGHT
			box.set_border_width_all(3 if chosen else 2 if sides > 0 else 1)
			add_theme_stylebox_override(state, box)
		for label: Label in [emblem, quantity, caption]:
			label.modulate.a = 0.45 if held else 1.0


	func _draw() -> void:
		if sides == 0:
			return
		var center := emblem.position + emblem.size * 0.5
		var radius := minf(emblem.size.y * 0.5, 23.0)
		var corners := PackedVector2Array()
		for k in sides:
			corners.append(center + Vector2.UP.rotated(TAU * k / sides) * radius)
		draw_colored_polygon(corners, Color(color.darkened(0.55), 0.9))
		corners.append(corners[0])
		draw_polyline(corners, color, 1.0)


func _init() -> void:
	name = "CozyInventoryUi"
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
	_fit_window()


## `audio` is a CozyAudio. Without one the volume sliders and the audio lab are greyed out.
func setup(inventory: RefCounted, ledger: RefCounted, audio: Node = null) -> void:
	if _inventory != null and _inventory.changed.is_connected(_on_changed):
		_inventory.changed.disconnect(_on_changed)
	_inventory = inventory
	_ledger = ledger
	_audio = audio
	_inventory.changed.connect(_on_changed)
	selected = -1
	moving = false
	refresh()


func is_open() -> bool:
	return visible


## Returns true when now open.
func toggle() -> bool:
	set_open(not visible)
	return visible


func set_open(open: bool) -> void:
	if open == visible:
		return
	visible = open
	moving = false
	if open:
		refresh()
		opened.emit()
	else:
		closed.emit()
	ui_sound.emit("inv_open" if open else "inv_close")


## Shows everything as it is now. Changes to the inventory do this by themselves, changes to
## the ledger or the volumes from elsewhere do not.
func refresh() -> void:
	if _inventory == null:
		return
	_fit_grid()
	for k in cells.size():
		cells[k].show_stack(_inventory.slots[k])
	if selected >= cells.size():
		selected = -1
	moving = moving and not _selected_slot().is_empty()
	_paint_cells()
	_show_header()
	_show_item()
	_show_stash()
	_show_volumes()
	sync_audio_lab()


## Lights up the music style and the ASCII audio mode now set. Under Auto the mode it comes
## down to has its name in cyan. Call it when either is changed from elsewhere.
func sync_audio_lab() -> void:
	var heard := is_instance_valid(_audio)
	for button: Button in music_buttons + ascii_buttons + [voice_button]:
		button.disabled = not heard
	var style: int = _audio.get_music_style().index if heard else -1
	for k in music_buttons.size():
		music_buttons[k].set_pressed_no_signal(k == style)
	var mode: Dictionary = _audio.get_ascii_audio_mode() if heard else {"override_mode": -1, "effective_mode": -1}
	for k in ascii_buttons.size():
		ascii_buttons[k].set_pressed_no_signal(k == mode.override_mode)
		ascii_buttons[k].add_theme_color_override("font_color", Hud.CYAN if k == mode.effective_mode else Hud.IVORY)


## 0 is the surface, 1 the circuitry beneath. Safe to call every tick.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	_card_box.border_color = Hud.CYAN.darkened(0.45).lerp(Hud.EMERALD, reveal)
	for label in _accented:
		label.add_theme_color_override("font_color", Hud.CYAN.lerp(Hud.PHOSPHOR, reveal))


## An empty slot can be selected too. Anything outside the satchel selects nothing.
func select_slot(idx: int) -> void:
	selected = idx if idx >= 0 and idx < cells.size() else -1
	moving = false
	_paint_cells()
	_show_item()


## Returns what it restores, {} if there is nothing usable in the selected slot.
func trigger_use_selected() -> Dictionary:
	if _inventory == null:
		return {}
	var idx := selected
	var effect: Dictionary = _inventory.use_at(idx)
	if not effect.is_empty():
		ui_sound.emit("click")
		item_used.emit(idx, effect)
	return effect


## Takes one out. Returns {item_id, qty, rarity, value}, {} if the selected slot is empty.
func trigger_drop_selected() -> Dictionary:
	if _selected_slot().is_empty():
		return {}
	var taken: Dictionary = _inventory.remove_at(selected, 1)
	taken["rarity"] = Economy.ITEMS[taken.item_id].rarity
	taken["value"] = Economy.sell_price(taken.item_id)
	ui_sound.emit("inv_drop")
	item_dropped.emit(taken.item_id, taken.qty, taken.rarity, taken.value)
	return taken


## Returns {sold, earned, total_gold}.
func trigger_sell_stash() -> Dictionary:
	if _ledger == null:
		return {"sold": 0, "earned": 0, "total_gold": 0}
	var sale: Dictionary = _ledger.sell_all_stash()
	if sale.sold > 0:
		ui_sound.emit("click")
	refresh()
	return sale


# Input

## Shift, or a second click on the selected item first, puts it into the slot clicked.
func _click_slot(idx: int, shift: bool) -> void:
	var held := not _selected_slot().is_empty()
	if held and idx != selected and (moving or shift):
		var from := selected
		var stacks: bool = _selected_slot().item_id == _inventory.slots[idx].get("item_id", "")
		moving = false
		selected = idx
		_inventory.move_or_swap(from, idx)
		ui_sound.emit("inv_stack" if stacks else "click")
		return
	var again := held and idx == selected and not moving
	select_slot(idx)
	moving = again
	_paint_cells()
	ui_sound.emit("click")


func _sort(by_value: bool) -> void:
	if _inventory == null:
		return
	var item_id: String = _selected_slot().get("item_id", "")
	moving = false
	if by_value:
		_inventory.sort_by_value()
	else:
		_inventory.sort_by_rarity()
	# The selection stays with the item, not with the slot.
	for k in cells.size():
		if not item_id.is_empty() and _inventory.slots[k].get("item_id", "") == item_id:
			select_slot(k)
			break
	ui_sound.emit("sort")


func _set_volume(percent: float, k: int) -> void:
	percents[k].text = "%d%%" % roundi(percent)
	if is_instance_valid(_audio):
		_audio.set_bus_volume(BUSES[k], percent / 100.0)


func _pick_music(index: int) -> void:
	_audio.set_music_style(index)
	ui_sound.emit("click")
	sync_audio_lab()


func _pick_ascii(index: int) -> void:
	_audio.set_ascii_audio_mode(index)
	ui_sound.emit("click")
	sync_audio_lab()


func _test_voice() -> void:
	voice_label.text = _audio.cycle_voice_test().get("label", NO_LINE)


func _on_changed() -> void:
	if visible:
		refresh()


# Contents

func _selected_slot() -> Dictionary:
	if _inventory == null or selected < 0 or selected >= _inventory.slots.size():
		return {}
	return _inventory.slots[selected]


## As many cells as the satchel has slots.
func _fit_grid() -> void:
	if cells.size() == _inventory.max_slots:
		return
	while cells.size() > _inventory.max_slots:
		var last: Cell = cells.pop_back()
		grid.remove_child(last)
		last.queue_free()
	while cells.size() < _inventory.max_slots:
		var cell := Cell.new()
		var idx := cells.size()
		cell.pressed.connect(func() -> void: _click_slot(idx, Input.is_key_pressed(KEY_SHIFT)))
		grid.add_child(cell)
		cells.append(cell)
	var rows := ceili(cells.size() / float(COLUMNS))
	for cell in cells:
		cell.fit(Vector2(CELL_WIDTH, CELL_HEIGHT if rows <= 3 else LOW_CELL_HEIGHT))


func _paint_cells() -> void:
	for k in cells.size():
		cells[k].paint(k == selected, k == selected and moving)
	hint_label.text = HINT
	if moving:
		hint_label.text = "Moving %s. Click the slot it should go to." % Economy.get_item(_selected_slot().item_id).name


func _show_header() -> void:
	var satchel: Dictionary = Economy.SATCHELS[_inventory.satchel_tier]
	title_label.text = (satchel.name as String).to_upper()
	slots_label.text = "%d / %d" % [_inventory.used_slots(), _inventory.max_slots]
	weight_label.text = "%.1f / %.1f kg" % [_inventory.total_weight(), _inventory.max_weight]
	haul_label.text = "%d g" % _inventory.total_value()
	gold_label.text = "%d g" % (_ledger.gold if _ledger != null else 0)


func _show_item() -> void:
	for pill in uses_box.get_children():
		uses_box.remove_child(pill)
		pill.queue_free()
	var slot := _selected_slot()
	use_button.disabled = true
	drop_button.disabled = slot.is_empty()
	rarity_label.visible = not slot.is_empty()
	if slot.is_empty():
		name_label.text = "Nothing selected" if selected < 0 else "Empty slot"
		name_label.add_theme_color_override("font_color", Hud.MUTED)
		for label: Label in [category_label, stack_label, value_label, description_label]:
			label.text = ""
		return
	var item := Economy.get_item(slot.item_id)
	var rarity: Dictionary = Economy.RARITIES[item.rarity]
	use_button.disabled = not item.usable
	name_label.text = item.name
	name_label.add_theme_color_override("font_color", (rarity.color as Color).lerp(Hud.IVORY, 0.35))
	rarity_label.text = rarity.label
	rarity_label.add_theme_color_override("font_color", Hud.INK)
	(rarity_label.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = rarity.color
	category_label.text = (item.category as String).capitalize()
	stack_label.text = "%d of %d in the stack · %.1f kg" % [slot.qty, item.max_stack, item.weight * slot.qty]
	value_label.text = "%d g each · %d g in all" % [Economy.sell_price(slot.item_id), Economy.sell_price(slot.item_id, slot.qty)]
	description_label.text = item.description
	for use: String in item.uses:
		var pill := Hud._make_pill(use)
		(pill.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = Hud.PILL
		pill.add_theme_color_override("font_color", Hud.IVORY)
		uses_box.add_child(pill)


func _show_stash() -> void:
	var stash: Dictionary = _ledger.stash if _ledger != null else {}
	var count := 0
	var names: Array[String] = []
	for id: String in stash:
		count += stash[id]
		names.append("%s x%d" % [Cell.short_name(Economy.get_item(id)), stash[id]])
	stash_label.text = "%d items · %d g" % [count, _ledger.stash_value() if _ledger != null else 0]
	stash_names.text = ", ".join(names) if count > 0 else "Extract at a waystone to bank what you carry."
	sell_button.disabled = count == 0


func _show_volumes() -> void:
	var volumes: Dictionary = _audio.get_bus_volumes() if is_instance_valid(_audio) else {}
	for k in BUSES.size():
		sliders[k].editable = not volumes.is_empty()
		sliders[k].modulate.a = 1.0 if sliders[k].editable else 0.4
		sliders[k].set_value_no_signal(volumes.get(BUSES[k], 1.0) * 100.0)
		percents[k].text = "%d%%" % roundi(sliders[k].value)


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
	var stack := Hud._make_stack(VBoxContainer.new(), 8)
	card.add_child(stack)
	_make_header(stack)
	stack.add_child(_make_line())
	var body := Hud._make_stack(HBoxContainer.new(), 14)
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	stack.add_child(body)
	_make_slots(body)
	_make_inspector(body)
	stack.add_child(_make_line())
	_make_stash(stack)
	_make_mixer(stack)
	_make_lab(stack)


func _make_header(stack: Control) -> void:
	var top := Hud._make_stack(HBoxContainer.new(), 8)
	stack.add_child(top)
	title_label = Hud._make_label("", 17, Hud.AMBER)
	title_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(title_label)
	close_button = _make_button("Close [Tab / Esc]", set_open.bind(false))
	top.add_child(close_button)
	var row := Hud._make_stack(HBoxContainer.new(), 6)
	stack.add_child(row)
	slots_label = _add_figure(row, "Slots", Hud.IVORY)
	weight_label = _add_figure(row, "Weight", Hud.IVORY)
	haul_label = _add_figure(row, "Carried Haul Value", Hud.GOLD)
	gold_label = _add_figure(row, "Banked Gold", Hud.GOLD)


## A heading with its figure beside it, a quarter of the row wide.
func _add_figure(row: Control, heading: String, color: Color) -> Label:
	var pair := Hud._make_stack(HBoxContainer.new(), 6)
	pair.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(pair)
	pair.add_child(Hud._make_label(heading, 11, Hud.MUTED))
	var figure := Hud._make_label("", 13, color)
	pair.add_child(figure)
	return figure


func _make_slots(body: Control) -> void:
	var left := Hud._make_stack(VBoxContainer.new(), 5)
	body.add_child(left)
	grid = GridContainer.new()
	grid.columns = COLUMNS
	grid.mouse_filter = Control.MOUSE_FILTER_IGNORE
	grid.add_theme_constant_override("h_separation", CELL_GAP)
	grid.add_theme_constant_override("v_separation", CELL_GAP)
	left.add_child(grid)
	hint_label = Hud._make_label(HINT, 11, Hud.MUTED)
	left.add_child(hint_label)


func _make_inspector(body: Control) -> void:
	var right := Hud._make_stack(VBoxContainer.new(), 5)
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.custom_minimum_size.x = INSPECTOR_WIDTH
	body.add_child(right)
	name_label = Hud._make_label("", 16, Hud.IVORY)
	right.add_child(name_label)
	var kind := Hud._make_stack(HBoxContainer.new(), 8)
	right.add_child(kind)
	rarity_label = Hud._make_pill("")
	kind.add_child(rarity_label)
	category_label = Hud._make_label("", 12, Hud.MUTED)
	kind.add_child(category_label)
	stack_label = Hud._make_label("", 12, Hud.IVORY)
	right.add_child(stack_label)
	value_label = Hud._make_label("", 12, Hud.GOLD)
	right.add_child(value_label)
	description_label = Hud._make_label("", 12, Hud.MUTED)
	description_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	description_label.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_child(description_label)
	var heading := Hud._make_label("FUTURE PROGRESSION / CRAFTING USES", 10, Hud.CYAN)
	_accented.append(heading)
	right.add_child(heading)
	uses_box = HFlowContainer.new()
	uses_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	uses_box.add_theme_constant_override("h_separation", 4)
	uses_box.add_theme_constant_override("v_separation", 4)
	right.add_child(uses_box)
	var buttons := GridContainer.new()
	buttons.columns = 2
	buttons.mouse_filter = Control.MOUSE_FILTER_IGNORE
	buttons.add_theme_constant_override("h_separation", CELL_GAP)
	buttons.add_theme_constant_override("v_separation", CELL_GAP)
	right.add_child(buttons)
	use_button = _make_button("Use", trigger_use_selected)
	drop_button = _make_button("Drop 1", trigger_drop_selected)
	value_button = _make_button("Sort Value", _sort.bind(true))
	rarity_button = _make_button("Sort Rarity", _sort.bind(false))
	for button: Button in [use_button, drop_button, value_button, rarity_button]:
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		buttons.add_child(button)


func _make_stash(stack: Control) -> void:
	var row := Hud._make_stack(HBoxContainer.new(), 10)
	stack.add_child(row)
	var heading := Hud._make_label("BANKED STASH", 11, Hud.CYAN)
	_accented.append(heading)
	row.add_child(heading)
	stash_label = Hud._make_label("", 13, Hud.GOLD)
	row.add_child(stash_label)
	stash_names = Hud._make_label("", 11, Hud.MUTED)
	stash_names.clip_text = true
	stash_names.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	stash_names.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(stash_names)
	sell_button = _make_button("Sell Stash", trigger_sell_stash)
	row.add_child(sell_button)


func _make_mixer(stack: Control) -> void:
	var row := Hud._make_stack(HBoxContainer.new(), 14)
	stack.add_child(row)
	for k in BUSES.size():
		var strip := Hud._make_stack(VBoxContainer.new(), 0)
		strip.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(strip)
		var top := Hud._make_stack(HBoxContainer.new(), 4)
		strip.add_child(top)
		var heading := Hud._make_label(BUSES[k], 11, Hud.MUTED)
		heading.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		top.add_child(heading)
		var percent := Hud._make_label("", 11, Hud.IVORY)
		top.add_child(percent)
		percents.append(percent)
		var slider := HSlider.new()
		slider.max_value = 100.0
		slider.step = 1.0
		slider.focus_mode = Control.FOCUS_NONE
		# Lets go of the slider with a click, so that the new volume can be heard.
		slider.value_changed.connect(_set_volume.bind(k))
		slider.drag_ended.connect(func(_moved: bool) -> void: ui_sound.emit("click"))
		strip.add_child(slider)
		sliders.append(slider)


## Two rows, for one would be too wide.
func _make_lab(stack: Control) -> void:
	var lab := Hud._make_stack(VBoxContainer.new(), 4)
	stack.add_child(lab)
	var top := Hud._make_stack(HBoxContainer.new(), 6)
	lab.add_child(top)
	var heading := Hud._make_label("DEV AUDIO LAB", 11, Hud.CYAN)
	heading.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_accented.append(heading)
	top.add_child(heading)
	top.add_child(Hud._make_label("Music [N]", 11, Hud.MUTED))
	for k in MUSIC_LABELS.size():
		music_buttons.append(_make_toggle(MUSIC_LABELS[k], _pick_music.bind(k)))
		top.add_child(music_buttons[k])
	var low := Hud._make_stack(HBoxContainer.new(), 6)
	lab.add_child(low)
	low.add_child(Hud._make_label("ASCII Audio", 11, Hud.MUTED))
	for k in ASCII_LABELS.size():
		ascii_buttons.append(_make_toggle(ASCII_LABELS[k], _pick_ascii.bind(k)))
		low.add_child(ascii_buttons[k])
	voice_label = Hud._make_label(NO_LINE, 11, Hud.IVORY)
	voice_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	voice_label.clip_text = true
	voice_label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	voice_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	low.add_child(voice_label)
	voice_button = _make_button("Voice Test", _test_voice)
	_make_small(voice_button)
	low.add_child(voice_button)


static func _make_line() -> ColorRect:
	var line := ColorRect.new()
	line.color = Hud.BEVEL_LIGHT
	line.custom_minimum_size.y = 1.0
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return line


## Never takes the focus, or Tab and Space would go to it and not to the game.
static func _make_button(text: String, action: Callable) -> Button:
	var button := Button.new()
	button.text = text
	button.focus_mode = Control.FOCUS_NONE
	button.add_theme_font_size_override("font_size", 12)
	button.add_theme_color_override("font_color", Hud.IVORY)
	button.add_theme_color_override("font_disabled_color", Color(Hud.MUTED, 0.45))
	var looks := {"normal": Hud.PILL, "hover": Hud.BEVEL_LIGHT, "pressed": Hud.INK, "disabled": Color(Hud.PILL, 0.4)}
	for state: String in looks:
		var box := Hud._make_box()
		box.bg_color = looks[state]
		box.border_color = Hud.BEVEL_LIGHT if state != "hover" else Hud.CYAN
		box.set_border_width_all(1)
		box.content_margin_left = 12.0
		box.content_margin_right = 12.0
		box.content_margin_top = 3.0
		box.content_margin_bottom = 3.0
		button.add_theme_stylebox_override(state, box)
	button.pressed.connect(action)
	return button


## A small button that stays lit while it is the one chosen.
static func _make_toggle(text: String, action: Callable) -> Button:
	var button := _make_button(text, action)
	button.toggle_mode = true
	var lit: StyleBoxFlat = button.get_theme_stylebox("pressed").duplicate()
	lit.bg_color = Hud.CYAN.darkened(0.65)
	lit.border_color = Hud.CYAN
	for state: String in ["pressed", "hover_pressed"]:
		button.add_theme_stylebox_override(state, lit)
	_make_small(button)
	return button


static func _make_small(button: Button) -> void:
	button.add_theme_font_size_override("font_size", 11)
	for state: String in ["normal", "hover", "pressed", "disabled"]:
		var box: StyleBoxFlat = button.get_theme_stylebox(state)
		box.content_margin_left = 8.0
		box.content_margin_right = 8.0
		box.content_margin_top = 1.0
		box.content_margin_bottom = 1.0
