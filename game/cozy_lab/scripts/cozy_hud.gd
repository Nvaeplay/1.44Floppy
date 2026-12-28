extends CanvasLayer
## The lab's overlay: perspective, art style and controls top left, the pocket's name top
## centre and a reticle for the views that aim down the middle. For the expedition: vitals and
## magic bottom left, what F would do bottom centre, finds top right, and the closing card.
##
## The setters can be called every tick; step() moves what fades. Nothing here takes the
## mouse, so clicks reach the world.

const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")

enum Perspective { DIORAMA, OTS, FIRST_PERSON }
const PERSPECTIVE_NAMES: Array[String] = ["2.5D Diorama", "Third-Person OTS", "First-Person"]
const STYLE_NAMES: Array[String] = ["Refined Pixel", "Hybrid", "Stylized HD"]
const ASCII_NAMES: Array[String] = ["Subtle", "Vibrant", "Off"]

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")
const EMERALD := Color("0fbf6b")
const AMBER := Color("ffc828")
const IVORY := Color("efe6ff")
const MUTED := Color("a894cc")
const PLATE := Color(0.063, 0.035, 0.122, 0.88)
const PILL := Color("241540")
const INK := Color("0d0618")
const BEVEL_DARK := Color("140a24")
const BEVEL_LIGHT := Color("3d2563")
const CRIMSON := Color("e83b54")
const GOLD := Color("f4b83a")
const SPENT := Color("8c3a28")          ## stamina while exhausted pulses between these two
const SPENT_HOT := Color("d9582c")

const MARGIN := 16.0
const BANNER_SIZE := Vector2(380, 62)
const NAME_SIZE := 20               ## shrinks for a name too long for the banner
const BANNER_FADE := 5.0            ## per second
const HIGHLIGHT_TIME := 1.4
const UNUSED := 0.4                 ## how visible a key is where it does nothing
const METER_SIZE := Vector2(272, 18)
const PROMPT_WIDTH := 330.0
const PROMPT_FONT := 14
const PULSE_RATE := 1.6             ## per second
const LOW_MANA_NOTE := 1.4          ## the flash alone is too short to read
const LONG_WAIT := 0.7              ## a cooldown worth telling of
const TOAST_WIDTH := 244.0
const TOAST_LIFE := 3.2
const PAGE_WIDTH := 330.0           ## of a toast long enough to read
const PAGE_LIFE := 10.0
const TOAST_FADE := 0.6
const TOAST_GAP := 6.0
const MAX_TOASTS := 4
const SUMMARY_WIDTH := 420.0

const ANY := -1
## Key, what it does, and the only perspective it works in. Read across, two to a line.
const CONTROLS: Array[Array] = [
	["WASD", "Move", ANY], ["Shift", "Sprint", ANY],
	["C", "2.5D / OTS", ANY], ["P", "First-Person", ANY],
	["V", "Art Style", ANY], ["RMB", "Aim (OTS)", Perspective.OTS],
	["LMB/Space", "Cast", ANY], ["X", "Shoulder", Perspective.OTS],
	["Q/E", "Turn", ANY], ["M", "Click-Move (2.5D)", Perspective.DIORAMA],
	["1-3", "Zoom", Perspective.DIORAMA], ["Tab", "Inventory", ANY],
	["F1-F4", "Pockets", ANY], ["F11", "Fullscreen", ANY],
	["H", "Hide", ANY], ["R", "Reset", ANY],
]
## The same for the expedition, listed below them.
const EXPEDITION_CONTROLS: Array[Array] = [
	["B / ~", "Reveal", ANY], ["4", "Switch Spell", ANY],
	["5 / Ctrl", "Arcane Shield", ANY], ["F (Hold)", "Siphon / Loot / Extract", ANY],
	["N", "Music Style", ANY], ["F5-F8", "Outer Regions", ANY],
	["K / MMB", "Staff Thrust", ANY], ["U", "Art A/B", ANY],
]

var perspective := Perspective.DIORAMA
var style := 0
var ascii := 0
var aiming := false
var region := ""
var reveal := 0.0

var panel: PanelContainer
var banner: Panel
var banner_name: Label
var banner_info: Label
var reticle: Reticle

var vitals_panel: PanelContainer
var health_bar: Meter
var stamina_bar: Meter
var mana_bar: Meter
var spell_pill: Label
var aegis_pill: Label
var satchel_pill: Label
var standing_pill: Label            ## with the Oracles, and what the Safe Pocket holds
var prompt_panel: Panel
var prompt_text: Label
var prompt_bar: Meter
var prompt_note: Label
var toasts: Array[Toast] = []       ## oldest first
var summary_panel: PanelContainer

var _expanded := true
var _full: VBoxContainer
var _brief: Label
var _view_pills: Array[Label] = []
var _style_pills: Array[Label] = []
var _ascii_pills: Array[Label] = []
var _keys: Array[Label] = []
var _bound: Array[Dictionary] = []  ## labels of keys that work in one perspective only
var _banner_line: ColorRect
var _highlight := 0.0
var _panel_box: StyleBoxFlat
var _banner_box: StyleBoxFlat
var _vitals_box: StyleBoxFlat
var _prompt_box: StyleBoxFlat
var _summary_box: StyleBoxFlat
var _summary_shade: ColorRect
var _summary_values: Array[Label] = []
var _view := Vector2.ZERO
var _clock := 0.0
var _low_mana := 0.0
var _threat := false
## The last of CozyVitals.get_stats(), or full until the first.
var _vitals := {
	"health": 100.0, "max_health": 100.0, "stamina": 100.0, "max_stamina": 100.0, "mana": 100.0, "max_mana": 100.0,
	"exhausted": false, "spell": Vitals.SPELLS[0], "can_afford_spell": true, "shield_active": false,
	"shield_timer": 0.0, "shield_cooldown": 0.0, "shield_cost": Vitals.SHIELD_COST, "spell_cooldown": 0.0,
	"low_mana_flash": 0.0, "hurt_flash": 0.0,
}


## A dot where the bolt goes, inside four corner brackets that close in on a careful aim.
class Reticle extends Control:
	const RELAXED := 17.0
	const FIRST_PERSON := 12.0
	const AIMED := 7.0
	const EASE := 14.0
	const ARM := 5.0

	var accent := CYAN
	var goal := RELAXED
	var spread := RELAXED               ## from the middle to a bracket's corner


	func step(dt: float) -> void:
		if is_equal_approx(spread, goal):
			return
		spread = lerpf(spread, goal, 1.0 - exp(-EASE * dt))
		if absf(spread - goal) < 0.05:
			spread = goal
		queue_redraw()


	func _draw() -> void:
		var middle := size * 0.5
		draw_circle(middle, 3.5, Color(INK, 0.75))
		draw_circle(middle, 1.75, Color(accent, 0.95))
		for look: Array in [[4.0, Color(INK, 0.7)], [2.0, Color(accent, 0.85)]]:
			var width: float = look[0]
			for side: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(-1, 1), Vector2(1, 1)]:
				var corner := middle + side * spread
				# Each arm starts half a width early, so the corner is square.
				var early := side * width * 0.5
				draw_line(corner + Vector2(early.x, 0), corner - Vector2(side.x * ARM, 0), look[1], width)
				draw_line(corner + Vector2(0, early.y), corner - Vector2(0, side.y * ARM), look[1], width)


## A bar in a bevelled frame. What was just lost lingers behind the fill for a moment.
class Meter extends Control:
	const DRAIN := 0.7                  ## of the whole bar, per second

	var ratio := 1.0
	var tag := ""                       ## takes the title's place while there is one
	var caption: Label
	var amount: Label
	var fill: Color

	var _title := ""
	var _ghost := 1.0
	var _flash := 0.0


	func _init(title: String, color: Color, left: Label, right: Label) -> void:
		_title = title
		fill = color
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		caption = left
		caption.text = title
		amount = right
		amount.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		for label: Label in [caption, amount]:
			label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			label.set_anchors_preset(Control.PRESET_FULL_RECT)
			label.offset_left = 7.0
			label.offset_right = -7.0
			# It has to read on gold as well as on the empty trough.
			label.add_theme_constant_override("outline_size", 4)
			label.add_theme_color_override("font_outline_color", INK)
			add_child(label)


	func show_amount(now: float, most: float) -> void:
		set_ratio(now / maxf(most, 0.001))
		# Rounded down, so that 11.9 mana does not look like enough for 12, but never a false 0.
		amount.text = "%d / %d" % [maxi(floori(now + 0.001), int(now > 0.0)), roundi(most)]


	func set_ratio(share: float) -> void:
		share = clampf(share, 0.0, 1.0)
		if share == ratio:
			return
		ratio = share
		_ghost = maxf(_ghost, ratio)
		queue_redraw()


	func set_tag(text: String) -> void:
		tag = text
		caption.text = _title if tag.is_empty() else tag


	## `flash` goes from 0, the plain colour, to 1, nearly white.
	func paint(color: Color, flash := 0.0) -> void:
		if color != fill or flash != _flash:
			fill = color
			_flash = flash
			queue_redraw()


	func step(dt: float) -> void:
		if _ghost > ratio:
			_ghost = maxf(ratio, _ghost - DRAIN * dt)
			queue_redraw()


	func _draw() -> void:
		draw_rect(Rect2(Vector2.ZERO, size), BEVEL_DARK)
		draw_rect(Rect2(Vector2.ZERO, size).grow(-1.0), BEVEL_LIGHT)
		var trough := Rect2(Vector2.ZERO, size).grow(-2.0)
		draw_rect(trough, INK)
		var color := fill.lerp(Color.WHITE, _flash * 0.7)
		var wide := roundf(trough.size.x * ratio)
		var lost := roundf(trough.size.x * _ghost) - wide
		draw_rect(Rect2(trough.position + Vector2(wide, 0), Vector2(lost, trough.size.y)), Color(color.lightened(0.35), 0.45))
		if wide > 0.0:
			draw_rect(Rect2(trough.position, Vector2(wide, trough.size.y)), color.darkened(0.22))
			draw_rect(Rect2(trough.position, Vector2(wide, ceilf(trough.size.y * 0.5))), color)
			draw_rect(Rect2(trough.position, Vector2(wide, 1.0)), color.lightened(0.4))


## A find or a warning that fades by itself.
class Toast extends Panel:
	var title: Label
	var detail: Label
	var age := 0.0
	var life := TOAST_LIFE


	## A page has room for all of its detail, and takes longer to go.
	func _init(first: Label, second: Label, box: StyleBoxFlat, is_page := false) -> void:
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		title = first
		detail = second
		size = Vector2(TOAST_WIDTH, 28.0 if detail.text.is_empty() else 44.0)
		add_theme_stylebox_override("panel", box)
		title.position = Vector2(13, 4)
		detail.position = Vector2(13, 23)
		for label: Label in [title, detail]:
			label.clip_text = true
			label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			label.size = Vector2((PAGE_WIDTH if is_page else TOAST_WIDTH) - 22.0, 20)
			add_child(label)
		if is_page:
			life = PAGE_LIFE
			detail.clip_text = false
			detail.text_overrun_behavior = TextServer.OVERRUN_NO_TRIMMING
			detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			detail.size.y = detail.get_theme_font("font").get_multiline_string_size(detail.text, HORIZONTAL_ALIGNMENT_LEFT,
				detail.size.x, detail.get_theme_font_size("font_size")).y + 6.0
			size = Vector2(PAGE_WIDTH, detail.position.y + detail.size.y + 4.0)


	func step(dt: float) -> void:
		age += dt
		modulate.a = clampf((life - age) / TOAST_FADE, 0.0, 1.0)


func _init() -> void:
	name = "CozyHud"
	reticle = Reticle.new()
	reticle.name = "Reticle"
	reticle.size = Vector2(48, 48)
	reticle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(reticle)
	_make_banner()
	_make_panel()
	_make_vitals()
	_make_prompt()
	_make_summary()
	_show_choices()
	set_reveal(0.0)
	update_vitals({})
	update_satchel_badge(0, 10, 0.0, 16.0, 0)
	update_standing({}, 0, 1)


func _ready() -> void:
	get_viewport().size_changed.connect(_fit_window)
	_fit_window()


## Moves along all that fades, pulses or drains. Call once per tick.
func step(dt: float) -> void:
	reticle.step(dt)
	banner.modulate.a = move_toward(banner.modulate.a, 0.0 if region.is_empty() else 1.0, BANNER_FADE * dt)
	_highlight = maxf(0.0, _highlight - dt / HIGHLIGHT_TIME)
	_draw_highlight()
	_clock += dt
	_low_mana = maxf(0.0, _low_mana - dt)
	for bar: Meter in [health_bar, stamina_bar, mana_bar]:
		bar.step(dt)
	_paint_vitals()
	_paint_prompt()
	_step_toasts(dt)


## Which camera is live, as a Perspective.
func set_perspective(index: int) -> void:
	if index == perspective:
		return
	perspective = index as Perspective
	_show_choices()
	# The brackets start where they belong instead of sliding in.
	reticle.spread = reticle.goal
	reticle.queue_redraw()


## Which art style is live, as an index into STYLE_NAMES. CozyStyle.Style has the same order.
func set_style(index: int) -> void:
	if index == style:
		return
	style = index
	_show_choices()


## How loud the ASCII effects are, as an index into ASCII_NAMES. CozyAsciiFx's modes have the
## same order.
func set_ascii(index: int) -> void:
	if index == ascii:
		return
	ascii = index
	_show_choices()


## Whether the wizard takes careful aim. It only shows over the shoulder.
func set_aiming(on: bool) -> void:
	if on == aiming:
		return
	aiming = on
	_aim_reticle()


## The pocket the wizard is in and a line under it, such as "3 / 4 Regions Loaded". A new
## name lights up; an empty one lets the banner fade away. A `subtitle`, such as the floor of
## the castle, takes the place of that line.
func set_region(title: String, info: String, subtitle := "") -> void:
	if not title.is_empty():
		banner_info.text = info if subtitle.is_empty() else subtitle
		if title != region:
			banner_name.text = title.to_upper()
			_fit_name()
			_highlight = 1.0
	region = title
	_draw_highlight()


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	var accent := _accent()
	_panel_box.border_color = CYAN.darkened(0.45).lerp(EMERALD, reveal)
	for box: StyleBoxFlat in [_banner_box, _vitals_box, _summary_box]:
		box.border_color = _panel_box.border_color
	for key in _keys:
		key.add_theme_color_override("font_color", accent)
	_paint_pills(_view_pills, perspective, accent)
	reticle.accent = accent
	reticle.queue_redraw()
	_draw_highlight()


## Folds the panel to one line, or opens it again. Returns true when open.
func toggle_panel() -> bool:
	_expanded = not _expanded
	_fit_window()
	return _expanded


# The expedition

## Takes CozyVitals.get_stats(). What is left out stays as it was.
func update_vitals(vitals_stats: Dictionary) -> void:
	_vitals.merge(vitals_stats, true)
	health_bar.show_amount(_vitals.health, _vitals.max_health)
	stamina_bar.show_amount(_vitals.stamina, _vitals.max_stamina)
	mana_bar.show_amount(_vitals.mana, _vitals.max_mana)
	if _vitals.low_mana_flash > 0.0:
		_low_mana = LOW_MANA_NOTE

	# The wait for a bolt is too short to read.
	var is_waiting: bool = _vitals.spell_cooldown >= LONG_WAIT
	spell_pill.text = "[4] %s · %s" % [_vitals.spell.name,
		"CD %.1fs" % _vitals.spell_cooldown if is_waiting else "%d MP" % roundi(_vitals.spell.cost)]
	spell_pill.add_theme_color_override("font_color", (_vitals.spell.color as Color).lerp(IVORY, 0.25))
	spell_pill.modulate.a = 1.0 if _vitals.can_afford_spell and not is_waiting else UNUSED
	var state := "Ready"
	var is_ready := false
	if _vitals.shield_active:
		state = "Active %.1fs" % _vitals.shield_timer
	elif _vitals.shield_cooldown > 0.0:
		state = "CD %.1fs" % _vitals.shield_cooldown
	else:
		is_ready = _vitals.mana >= _vitals.shield_cost
	aegis_pill.text = "[5] Aegis · " + state
	aegis_pill.add_theme_color_override("font_color", Vitals.AEGIS_GOLD if _vitals.shield_active else IVORY)
	aegis_pill.modulate.a = 1.0 if is_ready or _vitals.shield_active else UNUSED
	_paint_vitals()


func update_satchel_badge(used_slots: int, max_slots: int, weight: float, max_weight: float, value: int) -> void:
	satchel_pill.text = "[Tab] Satchel: %d/%d · %.1f/%.0f kg · %d g" % [used_slots, max_slots, weight, max_weight, value]
	var is_full := used_slots >= max_slots or weight >= max_weight * 0.95
	satchel_pill.add_theme_color_override("font_color", AMBER if is_full else IVORY)


## Takes CozyReputation.get_rank(). While the wizard is wanted, the price on their head stands
## where the rank would.
func update_standing(rank: Dictionary, safe_used: int, safe_slots: int) -> void:
	var is_wanted: bool = rank.get("wanted", false)
	var standing := "WANTED %d g" % rank.get("bounty_gold", 0) if is_wanted \
		else "%s %d" % [rank.get("name", "Outsider"), rank.get("standing", 0)]
	standing_pill.text = "Oracles: %s · Safe Pocket: %d/%d" % [standing, safe_used, safe_slots]
	standing_pill.add_theme_color_override("font_color", CRIMSON.lerp(IVORY, 0.35) if is_wanted else IVORY)


## What F would do here, from get_nearest_prompt() of the crystals or the loot, or of kind
## "forage", "lore", "hub" or "burrow" with a title and a `detail` to show under it. {} hides it.
## Danger only shows at the waystone, where it matters.
func set_prompt(prompt: Dictionary, threat_nearby := false) -> void:
	prompt_panel.visible = not prompt.is_empty() and not summary_panel.visible
	if prompt.is_empty():
		_threat = false
		return
	var kind: String = prompt.get("kind", "")
	var title: String = prompt.get("title", "")
	var what := "%s %s" % [prompt.get("action", ""), title]
	match kind:
		"crystal":
			what = "Siphon " + title
		"chest":
			what = "Open " + (title if not title.is_empty() else "Loot Chest")
		"waystone":
			what = "Channel Waystone Extraction"
		"forage":
			what = "Pick " + title
		"lore":
			what = "Read " + title
		"hub":
			what = "Open " + title
		"burrow":
			what = "Recover Stolen Loot from " + title
	var color: Color = prompt.get("color", CYAN)
	var edge := color
	var rarity: String = prompt.get("rarity", "")
	if Economy.RARITIES.has(rarity):
		edge = Economy.RARITIES[rarity].color
		what += " (%s)" % Economy.RARITIES[rarity].label
	# A workshop opens at a tap.
	prompt_text.text = ("[F] " if kind == "hub" else "[Hold F] ") + what
	prompt_text.add_theme_color_override("font_color", edge.lerp(IVORY, 0.35))
	_prompt_box.border_color = edge

	var progress := clampf(prompt.get("progress", 0.0), 0.0, 1.0)
	prompt_bar.visible = progress > 0.0
	prompt_bar.set_ratio(progress)
	prompt_bar.paint(color)
	_threat = kind == "waystone" and (threat_nearby or prompt.get("threat_nearby", false))
	prompt_note.text = ""
	if _threat:
		prompt_note.text = "THREAT NEARBY"
	elif prompt.has("mana_left"):
		prompt_note.text = "%d mana left" % ceili(prompt.mana_left)
	else:
		prompt_note.text = prompt.get("detail", "")
	_paint_prompt()
	_place_prompt()


## Four at most: a fifth pushes out the oldest.
func push_toast(title: String, detail := "", color := CYAN) -> void:
	_push(title, detail, color, false)


## Something to read: the whole text, for long enough to get through it.
func push_page(title: String, body: String, color := AMBER) -> void:
	_push(title, body, color, true)


func _push(title: String, detail: String, color: Color, is_page: bool) -> void:
	var box := _make_box()
	box.set_border_width_all(1)
	box.border_width_left = 4
	box.border_color = color
	var toast := Toast.new(_make_label(title, 13, color.lerp(IVORY, 0.35)), _make_label(detail, 11, IVORY if is_page else MUTED), box, is_page)
	add_child(toast)
	toasts.append(toast)
	if toasts.size() > MAX_TOASTS:
		toasts.pop_front().queue_free()
	_place_toasts()


## Takes what ExpeditionLedger.bank_expedition() returns. The rest of the overlay makes way,
## save the pocket's name and the toasts.
func show_extraction_summary(summary: Dictionary) -> void:
	_summary_values[0].text = str(summary.get("items_secured", 0))
	_summary_values[1].text = "%d g" % summary.get("estimated_value", 0)
	_summary_values[2].text = "%d g" % summary.get("total_stash_value", 0)
	_summary_values[3].text = "%d g" % summary.get("total_gold", 0)
	prompt_panel.visible = false
	_set_summary(true)


func hide_extraction_summary() -> void:
	_set_summary(false)


func _set_summary(on: bool) -> void:
	summary_panel.visible = on
	_summary_shade.visible = on
	panel.visible = not on
	vitals_panel.visible = not on
	_show_choices()


func _pulse() -> float:
	return 0.5 + 0.5 * sin(_clock * TAU * PULSE_RATE)


func _paint_vitals() -> void:
	health_bar.paint(CRIMSON, clampf(_vitals.hurt_flash / Vitals.HIT_GRACE, 0.0, 1.0))
	stamina_bar.paint(SPENT.lerp(SPENT_HOT, _pulse()) if _vitals.exhausted else GOLD)
	stamina_bar.set_tag("EXHAUSTED" if _vitals.exhausted else "")
	mana_bar.paint(CYAN, 0.25 + 0.75 * _pulse() if _low_mana > 0.0 else 0.0)
	mana_bar.set_tag("LOW MANA — SIPHON [F]" if _low_mana > 0.0 else "")


func _paint_prompt() -> void:
	prompt_note.add_theme_color_override("font_color", CRIMSON.lerp(IVORY, 0.6 * _pulse()) if _threat else MUTED)


func _step_toasts(dt: float) -> void:
	for toast: Toast in toasts.duplicate():
		toast.step(dt)
		if toast.age >= toast.life:
			toasts.erase(toast)
			toast.queue_free()
			_place_toasts()


# Layout

## Lays everything out for a window of this size.
func layout(view: Vector2) -> void:
	_view = view
	_full.visible = _expanded
	_brief.visible = not _expanded
	panel.position = Vector2(MARGIN, MARGIN)
	panel.reset_size()
	reticle.position = ((view - reticle.size) * 0.5).floor()
	# In a narrow window the banner moves over to clear the panel.
	var left := MARGIN * 2.0 + panel.size.x
	var middle := (view.x - banner.size.x) * 0.5
	banner.position = Vector2(maxf(middle, left), MARGIN).floor()
	vitals_panel.reset_size()
	vitals_panel.position = Vector2(MARGIN, view.y - MARGIN - vitals_panel.size.y)
	_place_prompt()
	_place_toasts()
	_summary_shade.size = view
	summary_panel.reset_size()
	summary_panel.position = ((view - summary_panel.size) * 0.5).floor()


## The prompt stands on the bottom edge and grows upward.
func _place_prompt() -> void:
	_fit_label(prompt_text, PROMPT_WIDTH - 20.0, PROMPT_FONT)
	prompt_text.size = Vector2(PROMPT_WIDTH, 20)
	var tall := 34.0
	if prompt_bar.visible:
		tall += 13.0
	prompt_note.visible = not prompt_note.text.is_empty()
	if prompt_note.visible:
		prompt_note.position.y = tall - 6.0
		tall += 15.0
	prompt_panel.size = Vector2(PROMPT_WIDTH, tall)
	prompt_panel.position = Vector2((_view.x - PROMPT_WIDTH) * 0.5, _view.y - MARGIN - tall).floor()


## Below the banner where the two would meet, level with it otherwise.
func _place_toasts() -> void:
	var widest := TOAST_WIDTH
	for toast in toasts:
		widest = maxf(widest, toast.size.x)
	var at := Vector2(_view.x - MARGIN - widest, MARGIN)
	if at.x < banner.position.x + banner.size.x + MARGIN:
		at.y += BANNER_SIZE.y + TOAST_GAP
	for toast in toasts:
		toast.position = Vector2(_view.x - MARGIN - toast.size.x, at.y)
		at.y += toast.size.y + TOAST_GAP


func _fit_name() -> void:
	_fit_label(banner_name, BANNER_SIZE.x - 24.0, NAME_SIZE)
	banner_name.size = Vector2(BANNER_SIZE.x, 28)


## The largest font up to `most` in which the text is no wider than `width`.
static func _fit_label(label: Label, width: float, most: int) -> void:
	var wide := label.get_theme_font("font").get_string_size(label.text, HORIZONTAL_ALIGNMENT_LEFT, -1, most).x
	label.add_theme_font_size_override("font_size", floori(most * minf(1.0, width / maxf(wide, 1.0))))


func _fit_window() -> void:
	layout(get_viewport().get_visible_rect().size)


func _accent() -> Color:
	return CYAN.lerp(PHOSPHOR, reveal)


# What is live

func _show_choices() -> void:
	_paint_pills(_view_pills, perspective, _accent())
	_paint_pills(_style_pills, style, AMBER)
	_paint_pills(_ascii_pills, ascii, AMBER)
	for entry in _bound:
		(entry.label as Label).modulate.a = 1.0 if entry.only == perspective else UNUSED
	_brief.text = "H  controls     %s  /  %s" % [PERSPECTIVE_NAMES[perspective], STYLE_NAMES[style]]
	reticle.visible = perspective != Perspective.DIORAMA and not summary_panel.visible
	_aim_reticle()
	if is_inside_tree():
		_fit_window()


func _aim_reticle() -> void:
	if perspective == Perspective.FIRST_PERSON:
		reticle.goal = Reticle.FIRST_PERSON
	else:
		reticle.goal = Reticle.AIMED if aiming else Reticle.RELAXED


static func _paint_pills(pills: Array[Label], live: int, color: Color) -> void:
	for i in pills.size():
		var box := pills[i].get_theme_stylebox("normal") as StyleBoxFlat
		box.bg_color = color if i == live else PILL
		pills[i].add_theme_color_override("font_color", INK if i == live else MUTED)


## A new pocket's name glows amber, and the line under it sweeps out from the middle.
func _draw_highlight() -> void:
	var glow := smoothstep(0.0, 1.0, _highlight)
	banner_name.add_theme_color_override("font_color", IVORY.lerp(AMBER, glow))
	var width := roundf(lerpf(BANNER_SIZE.x - 64.0, 0.0, pow(_highlight, 3.0)) * 0.5) * 2.0
	_banner_line.color = _accent().lerp(AMBER, glow)
	_banner_line.position.x = (BANNER_SIZE.x - width) * 0.5
	_banner_line.size.x = width


# Building

func _make_banner() -> void:
	_banner_box = _make_box()
	banner = Panel.new()
	banner.name = "Banner"
	banner.size = BANNER_SIZE
	banner.modulate.a = 0.0
	banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner.add_theme_stylebox_override("panel", _banner_box)
	add_child(banner)
	banner_name = _make_label("", NAME_SIZE, IVORY)
	banner_name.position = Vector2(0, 5)
	banner_name.size = Vector2(BANNER_SIZE.x, 28)
	banner_info = _make_label("", 12, MUTED)
	banner_info.position = Vector2(0, 38)
	banner_info.size = Vector2(BANNER_SIZE.x, 18)
	for label: Label in [banner_name, banner_info]:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		banner.add_child(label)
	_banner_line = ColorRect.new()
	_banner_line.position.y = 35.0
	_banner_line.size.y = 2.0
	_banner_line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner.add_child(_banner_line)


func _make_panel() -> void:
	_panel_box = _make_box()
	_panel_box.set_content_margin_all(9.0)
	panel = PanelContainer.new()
	panel.name = "Controls"
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel", _panel_box)
	add_child(panel)
	var stack := _make_stack(VBoxContainer.new(), 0)
	panel.add_child(stack)
	_brief = _make_label("", 12, MUTED)
	stack.add_child(_brief)
	_full = _make_stack(VBoxContainer.new(), 4)
	stack.add_child(_full)
	_view_pills = _add_choice("C", "Perspective", PERSPECTIVE_NAMES)
	_style_pills = _add_choice("V", "Art Style", STYLE_NAMES)
	_ascii_pills = _add_choice("G", "ASCII", ASCII_NAMES, true)

	var rows := GridContainer.new()
	rows.columns = 4
	rows.mouse_filter = Control.MOUSE_FILTER_IGNORE
	rows.add_theme_constant_override("h_separation", 9)
	rows.add_theme_constant_override("v_separation", 0)
	_full.add_child(rows)
	for control: Array in CONTROLS + EXPEDITION_CONTROLS:
		var key := _make_label(control[0], 11, CYAN)
		_keys.append(key)
		var action := _make_label(control[1], 11, IVORY)
		for label: Label in [key, action]:
			rows.add_child(label)
			if control[2] != ANY:
				_bound.append({"label": label, "only": control[2]})


## A heading with its key, and a pill for each choice under it, or beside it when `inline`.
func _add_choice(key: String, title: String, names: Array[String], inline := false) -> Array[Label]:
	var heading := _make_stack(HBoxContainer.new(), 6)
	_full.add_child(heading)
	var key_label := _make_label("[%s]" % key, 12, CYAN)
	_keys.append(key_label)
	heading.add_child(key_label)
	heading.add_child(_make_label(title, 12, MUTED))
	var row := _make_stack(HBoxContainer.new(), 4)
	(heading if inline else _full).add_child(row)
	var pills: Array[Label] = []
	for text in names:
		var pill := _make_pill(text)
		row.add_child(pill)
		pills.append(pill)
	return pills


func _make_vitals() -> void:
	_vitals_box = _make_box()
	_vitals_box.set_content_margin_all(9.0)
	vitals_panel = PanelContainer.new()
	vitals_panel.name = "Vitals"
	vitals_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	vitals_panel.add_theme_stylebox_override("panel", _vitals_box)
	add_child(vitals_panel)
	var stack := _make_stack(VBoxContainer.new(), 4)
	vitals_panel.add_child(stack)
	health_bar = _make_meter("HEALTH", CRIMSON)
	stamina_bar = _make_meter("STAMINA", GOLD)
	mana_bar = _make_meter("MANA", CYAN)
	for bar: Meter in [health_bar, stamina_bar, mana_bar]:
		bar.custom_minimum_size = METER_SIZE
		stack.add_child(bar)
	var magic := _make_stack(HBoxContainer.new(), 4)
	stack.add_child(magic)
	spell_pill = _make_pill("")
	aegis_pill = _make_pill("")
	satchel_pill = _make_pill("")
	magic.add_child(spell_pill)
	magic.add_child(aegis_pill)
	standing_pill = _make_pill("")
	stack.add_child(satchel_pill)
	stack.add_child(standing_pill)
	for pill: Label in [spell_pill, aegis_pill, satchel_pill, standing_pill]:
		(pill.get_theme_stylebox("normal") as StyleBoxFlat).bg_color = PILL
		# A timer that ticks down must not nudge the panel about.
		pill.clip_text = true
		pill.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	spell_pill.size_flags_stretch_ratio = 1.13


func _make_prompt() -> void:
	_prompt_box = _make_box()
	prompt_panel = Panel.new()
	prompt_panel.name = "Prompt"
	prompt_panel.visible = false
	prompt_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	prompt_panel.add_theme_stylebox_override("panel", _prompt_box)
	add_child(prompt_panel)
	prompt_text = _make_label("", PROMPT_FONT, IVORY)
	prompt_text.position.y = 7.0
	prompt_note = _make_label("", 11, MUTED)
	prompt_note.size = Vector2(PROMPT_WIDTH, 16)
	for label: Label in [prompt_text, prompt_note]:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		prompt_panel.add_child(label)
	prompt_bar = _make_meter("", CYAN)
	prompt_bar.position = Vector2(12, 31)
	prompt_bar.size = Vector2(PROMPT_WIDTH - 24.0, 10)
	prompt_panel.add_child(prompt_bar)


func _make_summary() -> void:
	_summary_shade = ColorRect.new()
	_summary_shade.color = Color(INK, 0.55)
	_summary_shade.visible = false
	_summary_shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_summary_shade)
	_summary_box = _make_box()
	_summary_box.set_content_margin_all(20.0)
	summary_panel = PanelContainer.new()
	summary_panel.name = "ExtractionSummary"
	summary_panel.visible = false
	summary_panel.custom_minimum_size.x = SUMMARY_WIDTH
	summary_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	summary_panel.add_theme_stylebox_override("panel", _summary_box)
	add_child(summary_panel)
	var stack := _make_stack(VBoxContainer.new(), 10)
	summary_panel.add_child(stack)
	stack.add_child(_make_label("EXPEDITION EXTRACTED", 24, AMBER))
	stack.add_child(_make_label("The waystone lets you go. What you carried is safe.", 12, MUTED))
	var line := ColorRect.new()
	line.color = GOLD.darkened(0.35)
	line.custom_minimum_size.y = 2.0
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stack.add_child(line)
	for row: Array in [["Items Secured", IVORY], ["Haul Value", GOLD], ["Total Stash Value", IVORY], ["Bank Gold", GOLD]]:
		var pair := _make_stack(HBoxContainer.new(), 8)
		stack.add_child(pair)
		var heading := _make_label(row[0], 14, MUTED)
		heading.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		pair.add_child(heading)
		var value := _make_label("", 16, row[1])
		pair.add_child(value)
		_summary_values.append(value)
	stack.add_child(_make_label("Press [R] for Next Expedition · [Tab] Inspect Stash", 13, CYAN))
	for k: int in [0, 1, stack.get_child_count() - 1]:
		(stack.get_child(k) as Label).horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER


static func _make_meter(title: String, color: Color) -> Meter:
	return Meter.new(title, color, _make_label("", 11, IVORY), _make_label("", 11, IVORY))


static func _make_pill(text: String) -> Label:
	var pill := _make_label(text, 11, MUTED)
	pill.remove_theme_color_override("font_shadow_color")
	var box := StyleBoxFlat.new()
	box.set_corner_radius_all(7)
	box.content_margin_left = 7.0
	box.content_margin_right = 7.0
	pill.add_theme_stylebox_override("normal", box)
	return pill


static func _make_stack(box: BoxContainer, gap: int) -> BoxContainer:
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_theme_constant_override("separation", gap)
	return box


static func _make_label(text: String, size: int, color: Color) -> Label:
	var label := Label.new()
	label.text = text
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	label.add_theme_font_size_override("font_size", size)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_shadow_color", INK)
	return label


static func _make_box() -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = PLATE
	box.set_border_width_all(2)
	box.anti_aliasing = false
	return box
