extends CanvasLayer
## The lab's overlay: perspective, art style and controls top left, the pocket's name top
## centre and a reticle for the views that aim down the middle.
##
## The setters can be called every tick; step() moves what fades. Nothing here takes the
## mouse, so clicks reach the world.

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

const MARGIN := 16.0
const BANNER_SIZE := Vector2(380, 62)
const NAME_SIZE := 20               ## shrinks for a name too long for the banner
const BANNER_FADE := 5.0            ## per second
const HIGHLIGHT_TIME := 1.4
const UNUSED := 0.4                 ## how visible a key is where it does nothing

const ANY := -1
## Key, what it does, and the only perspective it works in. Read across, two to a line.
const CONTROLS: Array[Array] = [
	["WASD", "Move", ANY], ["Shift", "Sprint", ANY],
	["C", "2.5D / OTS", ANY], ["P", "First-Person", ANY],
	["V", "Art Style", ANY], ["RMB", "Aim (OTS)", Perspective.OTS],
	["LMB/Space", "Cast", ANY], ["X", "Shoulder", Perspective.OTS],
	["Q/E", "Turn", ANY], ["M", "Click-Move (2.5D)", Perspective.DIORAMA],
	["1-3", "Zoom", Perspective.DIORAMA], ["Tab", "Reveal", ANY],
	["F1-F4", "Pockets", ANY], ["F11", "Fullscreen", ANY],
	["H", "Hide", ANY], ["R", "Reset", ANY],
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


func _init() -> void:
	name = "CozyHud"
	reticle = Reticle.new()
	reticle.name = "Reticle"
	reticle.size = Vector2(48, 48)
	reticle.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(reticle)
	_make_banner()
	_make_panel()
	_show_choices()
	set_reveal(0.0)


func _ready() -> void:
	get_viewport().size_changed.connect(_fit_window)
	_fit_window()


## Moves the banner and the reticle along. Call once per tick.
func step(dt: float) -> void:
	reticle.step(dt)
	banner.modulate.a = move_toward(banner.modulate.a, 0.0 if region.is_empty() else 1.0, BANNER_FADE * dt)
	_highlight = maxf(0.0, _highlight - dt / HIGHLIGHT_TIME)
	_draw_highlight()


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
## name lights up; an empty one lets the banner fade away.
func set_region(title: String, info: String) -> void:
	if not title.is_empty():
		banner_info.text = info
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
	_banner_box.border_color = _panel_box.border_color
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


## Lays everything out for a window of this size.
func layout(view: Vector2) -> void:
	_full.visible = _expanded
	_brief.visible = not _expanded
	panel.position = Vector2(MARGIN, MARGIN)
	panel.reset_size()
	reticle.position = ((view - reticle.size) * 0.5).floor()
	# In a narrow window the banner moves over to clear the panel.
	var left := MARGIN * 2.0 + panel.size.x
	var middle := (view.x - banner.size.x) * 0.5
	banner.position = Vector2(maxf(middle, left), MARGIN).floor()


func _fit_name() -> void:
	var wide := banner_name.get_theme_font("font").get_string_size(banner_name.text, HORIZONTAL_ALIGNMENT_LEFT, -1, NAME_SIZE).x
	var fit := minf(1.0, (BANNER_SIZE.x - 24.0) / maxf(wide, 1.0))
	banner_name.add_theme_font_size_override("font_size", floori(NAME_SIZE * fit))
	banner_name.size = Vector2(BANNER_SIZE.x, 28)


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
	reticle.visible = perspective != Perspective.DIORAMA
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
	for control in CONTROLS:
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
		var pill := _make_label(text, 11, MUTED)
		pill.remove_theme_color_override("font_shadow_color")
		var box := StyleBoxFlat.new()
		box.set_corner_radius_all(7)
		box.content_margin_left = 7.0
		box.content_margin_right = 7.0
		pill.add_theme_stylebox_override("normal", box)
		row.add_child(pill)
		pills.append(pill)
	return pills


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
