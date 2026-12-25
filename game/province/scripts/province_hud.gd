extends CanvasLayer
## The exploration overlay: controls top left, the place name top centre and a minimap top
## right. All of it is built here, from flat boxes, the engine's own font and one baked map.
## Call refresh() once per tick. Nothing here takes the mouse, so clicks reach the world.

const Data := preload("res://province/scripts/province_data.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const Player := preload("res://province/scripts/province_player.gd")
const ProvinceCamera := preload("res://province/scripts/province_camera.gd")

const RISK_COLORS := {"Common": Color("a7a6ac"), "Uncommon": Color("8ea957"), "Rare": Color("4b8bff"),
	"Epic": Color("ee8bff"), "Legendary": Color("ffc828")}

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")
const EMERALD := Color("0fbf6b")
const IVORY := Color("efe6ff")
const MUTED := Color("a894cc")
const PLATE := Color(0.063, 0.035, 0.122, 0.88)
const FRAME_DARK := Color("140a24")
const FRAME := Color("3d2563")
const FRAME_LIGHT := Color("6b479c")

const MARGIN := 16.0
const MAP_SIZE := 160
const MAP_FRAME := 16
const BANNER_SIZE := Vector2(400, 72)
const BANNER_FADE := 5.0            ## per second
const HIGHLIGHT_TIME := 1.4

# The baked map
const LOW_GROUND := Color("2c1d4a")
const HIGH_GROUND := Color("a58ad6")
const CLIFF := Color("1b1230")
const JUNGLE := Color("4d2a86")
const BOG_GROUND := Color("3f4632")
const BOG_WATER := Color("2b3a2c")
const RIVER := Color("2468ff")
const COBBLE := Color("c9b7a4")
const BRIDGE := Color("fff0c4")
const WAYSTONE := Color("3fe6ff")
const INK := Color("0d0618")

var minimap_image: Image
var minimap_texture: ImageTexture
var current_poi := {}
var reveal := 0.0

var banner: Panel
var banner_name: Label
var banner_risk: Label
var minimap: MapView
var panel: PanelContainer
var crosshair: Crosshair
var fp_blend := 0.0                 ## above one half the view is in first person
var in_legendary_glade := false

var _banner_line: ColorRect
var _highlight := 0.0
var _rows: GridContainer
var _hint: Label
var _values := {}
var _keys: Array[Label] = []
var _expanded := true
var _resolution := "Native"
var _banner_box: StyleBoxFlat
var _panel_box: StyleBoxFlat


## The minimap and what moves on it: the wizard's arrow and the spot they walk to.
class MapView extends Control:
	var texture: Texture2D
	var spot := Vector2.ZERO            ## in map pixels
	var heading := 0.0                  ## 0 points right, a quarter turn points down
	var waypoint := Vector2.INF
	var tint := Color.TRANSPARENT
	var accent := Color.WHITE

	func _draw() -> void:
		# A frame carved in steps, lit from the top left.
		var box := Rect2(Vector2.ZERO, size)
		draw_rect(box, FRAME_DARK)
		draw_rect(box.grow(-2), FRAME_LIGHT)
		draw_rect(Rect2(4, 4, size.x - 6, size.y - 6), FRAME_DARK)
		draw_rect(box.grow(-4), FRAME)
		draw_rect(box.grow(-11), FRAME_DARK)
		draw_rect(Rect2(13, 13, size.x - 24, size.y - 24), FRAME_LIGHT)
		draw_rect(box.grow(-13), INK)
		for corner: Vector2 in [Vector2(5, 5), Vector2(size.x - 11, 5), Vector2(5, size.y - 11), size - Vector2(11, 11)]:
			draw_rect(Rect2(corner, Vector2(6, 6)), FRAME_DARK)
			draw_rect(Rect2(corner + Vector2(1, 1), Vector2(4, 4)), accent)
		var inner := Vector2(MAP_FRAME, MAP_FRAME)
		var map := Rect2(inner, Vector2(MAP_SIZE, MAP_SIZE))
		if texture != null:
			draw_texture_rect(texture, map, false)
		draw_rect(map, tint)
		if waypoint.is_finite():
			draw_circle(inner + waypoint, 4.0, INK)
			draw_circle(inner + waypoint, 2.5, Player.AMBER)
		for look: Array in [[8.0, INK], [5.5, IVORY]]:
			var reach: float = look[0]
			var points := PackedVector2Array()
			for corner: Vector2 in [Vector2(1.0, 0.0), Vector2(-0.8, 0.75), Vector2(-0.4, 0.0), Vector2(-0.8, -0.75)]:
				points.append(inner + spot + (corner * reach).rotated(heading))
			draw_colored_polygon(points, look[1])


## Where a bolt goes in first person: a small dot with an ink ring round it.
class Crosshair extends Control:
	var accent := CYAN

	func _draw() -> void:
		var middle := size * 0.5
		draw_circle(middle, 4.0, Color(INK, 0.75))
		draw_circle(middle, 2.0, Color(accent, 0.9))


func _init() -> void:
	name = "ProvinceHud"
	crosshair = Crosshair.new()
	crosshair.name = "Crosshair"
	crosshair.size = Vector2(10, 10)
	crosshair.visible = false
	crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(crosshair)
	_make_banner()
	minimap = MapView.new()
	minimap.name = "Minimap"
	minimap.size = Vector2.ONE * (MAP_SIZE + MAP_FRAME * 2)
	minimap.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	minimap.accent = CYAN
	minimap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(minimap)
	_make_panel()


func _ready() -> void:
	get_viewport().size_changed.connect(_fit_window)
	_fit_window()


## Bakes the map. Call once.
func setup(_terrain: Terrain) -> void:
	minimap_image = bake_minimap()
	minimap_texture = ImageTexture.create_from_image(minimap_image)
	minimap.texture = minimap_texture
	minimap.queue_redraw()


## Reads everything live from the scene. `terrain` is asked for its awake chunks.
func refresh(dt: float, player: Player, camera: ProvinceCamera, terrain: Terrain) -> void:
	var at := player.visual_position()
	_show_place(dt, Data.get_poi_at(at.x, at.z))

	minimap.spot = map_point(at.x, at.z)
	minimap.heading = atan2(player.facing.z, player.facing.x)
	minimap.waypoint = map_point(player.move_target.x, player.move_target.z) if player.has_move_target else Vector2.INF
	minimap.queue_redraw()

	var clicking := player.control_mode == Player.CLICK_TO_MOVE
	_values.mode.text = player.get_control_mode_name()
	_values.move.text = "LMB, or WASD to interrupt" if clicking else "WASD or arrows"
	_values.cast.text = "RMB / Z / Space" if clicking else "LMB / Z / Space"
	_values.zoom.text = "%s (Q/E turns)" % camera.get_preset_name()
	if fp_blend > 0.5:
		_values.move.text = "WASD or arrows"
		_values.cast.text = "LMB / Z / Space"
		_values.zoom.text = "First-Person (P)"
	_values.at.text = "%d, %d" % [roundi(at.x), roundi(at.z)]
	_values.chunks.text = "%d awake" % terrain.active_chunk_count()


## How far into first person the view is, and whether the wizard is in the Legendary Glade.
## Call before refresh(). Without it the overlay stays isometric.
func set_fp_state(blend: float, in_zone: bool) -> void:
	fp_blend = blend
	in_legendary_glade = in_zone
	crosshair.visible = blend > 0.5
	crosshair.modulate.a = smoothstep(0.5, 1.0, blend)


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	var accent := CYAN.lerp(PHOSPHOR, reveal)
	minimap.accent = accent
	crosshair.accent = accent
	crosshair.queue_redraw()
	minimap.tint = Color(EMERALD, 0.2 * reveal)
	minimap.queue_redraw()
	_panel_box.border_color = FRAME.lerp(EMERALD.darkened(0.45), reveal)
	_banner_box.border_color = _panel_box.border_color
	for label in _keys:
		label.add_theme_color_override("font_color", accent)
	_values.reveal.text = "Circuit" if reveal > 0.5 else "Magic"


## Folds the controls away to one line, or opens them again. Returns true when open.
func toggle_panel() -> bool:
	_expanded = not _expanded
	_fit_window()
	return _expanded


## What the V row says, such as "480x270".
func set_resolution_name(text: String) -> void:
	_resolution = text
	_values.view.text = _resolution


## Lays everything out for a window of this size.
func layout(view: Vector2) -> void:
	minimap.position = Vector2(view.x - minimap.size.x - MARGIN, MARGIN).floor()
	panel.position = Vector2(MARGIN, MARGIN)
	crosshair.position = (view - crosshair.size) * 0.5
	_rows.visible = _expanded
	_hint.text = "H  hide controls" if _expanded else "H  controls"
	panel.reset_size()
	var middle := (view.x - banner.size.x) * 0.5
	# In a narrow window the name moves over, then below the map, to stay readable.
	var left := panel.position.x + panel.size.x + MARGIN
	var right := minimap.position.x - MARGIN - banner.size.x
	if left <= right:
		banner.position = Vector2(clampf(middle, left, right), MARGIN).floor()
	else:
		banner.position = Vector2(view.x - banner.size.x - MARGIN, minimap.position.y + minimap.size.y + MARGIN).floor()


## A world spot in map pixels. North is up.
static func map_point(x: float, z: float) -> Vector2:
	return (Vector2(x, z) + Vector2(Data.HALF, Data.HALF)) * (MAP_SIZE / Data.SIZE)


func _fit_window() -> void:
	layout(get_viewport().get_visible_rect().size)


# Banner

## Names a new place at once and lights it up; out in the wilds the banner fades away.
func _show_place(dt: float, poi: Dictionary) -> void:
	_highlight = maxf(0.0, _highlight - dt / HIGHLIGHT_TIME)
	if not poi.is_empty() and poi.id != current_poi.get("id"):
		banner_name.text = String(poi.name).to_upper()
		banner_risk.text = String(poi.risk).to_upper()
		banner_risk.add_theme_color_override("font_color", RISK_COLORS[poi.risk])
		_highlight = 1.0
	current_poi = poi
	banner.modulate.a = move_toward(banner.modulate.a, 0.0 if poi.is_empty() else 1.0, BANNER_FADE * dt)
	if poi.is_empty():
		return
	var tier: Color = RISK_COLORS[poi.risk]
	var glow := smoothstep(0.0, 1.0, _highlight)
	banner_name.add_theme_color_override("font_color", IVORY.lerp(tier, glow))
	# The line under the name sweeps out from the middle.
	var width := roundf(lerpf(BANNER_SIZE.x - 64.0, 0.0, pow(_highlight, 3.0)) * 0.5) * 2.0
	_banner_line.color = tier
	_banner_line.position.x = (BANNER_SIZE.x - width) * 0.5
	_banner_line.size.x = width


func _make_banner() -> void:
	_banner_box = _make_box()
	banner = Panel.new()
	banner.name = "Banner"
	banner.size = BANNER_SIZE
	banner.modulate.a = 0.0
	banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner.add_theme_stylebox_override("panel", _banner_box)
	add_child(banner)
	banner_name = _make_label("", 22, IVORY)
	banner_name.position = Vector2(0, 6)
	banner_name.size = Vector2(BANNER_SIZE.x, 32)
	banner_risk = _make_label("", 13, MUTED)
	banner_risk.position = Vector2(0, 45)
	banner_risk.size = Vector2(BANNER_SIZE.x, 20)
	for label: Label in [banner_name, banner_risk]:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		banner.add_child(label)
	_banner_line = ColorRect.new()
	_banner_line.position = Vector2(0, 41)
	_banner_line.size = Vector2(0, 2)
	_banner_line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	banner.add_child(_banner_line)


# Controls panel

func _make_panel() -> void:
	_panel_box = _make_box()
	_panel_box.set_content_margin_all(10.0)
	panel = PanelContainer.new()
	panel.name = "Controls"
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	panel.add_theme_stylebox_override("panel", _panel_box)
	add_child(panel)
	var stack := VBoxContainer.new()
	stack.mouse_filter = Control.MOUSE_FILTER_IGNORE
	stack.add_theme_constant_override("separation", 4)
	panel.add_child(stack)
	_rows = GridContainer.new()
	_rows.columns = 3
	_rows.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rows.add_theme_constant_override("h_separation", 10)
	_rows.add_theme_constant_override("v_separation", 0)
	stack.add_child(_rows)
	_add_row("mode", "M", "Mode", Player.MODE_NAMES[0])
	_add_row("move", "", "Move", "WASD or arrows")
	_add_row("sprint", "Shift", "Sprint", "Hold")
	_add_row("cast", "", "Cast", "LMB / Z / Space")
	_add_row("zoom", "1/2/3", "Camera", "Explore (Q/E turns)")
	_add_row("first", "P", "Eyes", "First-person view")
	_add_row("view", "V", "View", _resolution)
	_add_row("window", "F11", "Window", "Fullscreen")
	_add_row("reveal", "Tab", "Sight", "Magic")
	_add_row("warps", "F1-F6", "Warp", "Six places")
	_add_row("reset", "R", "Reset", "Back to the start")
	_add_row("at", "", "X, Z", "0, 0")
	_add_row("chunks", "", "Chunks", "0 awake")
	_hint = _make_label("", 12, MUTED)
	stack.add_child(_hint)


func _add_row(id: String, key: String, title: String, value: String) -> void:
	var key_label := _make_label(key, 13, CYAN)
	_keys.append(key_label)
	_rows.add_child(key_label)
	_rows.add_child(_make_label(title, 13, MUTED))
	var value_label := _make_label(value, 13, IVORY)
	# Wide enough for the longest text, so the panel never twitches.
	value_label.custom_minimum_size.x = 172.0
	_rows.add_child(value_label)
	_values[id] = value_label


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
	box.border_color = FRAME
	box.set_border_width_all(2)
	box.anti_aliasing = false
	return box


# The map

## The whole province at 4 m to the pixel.
static func bake_minimap() -> Image:
	Relief.ensure()
	var image := Image.create_empty(MAP_SIZE, MAP_SIZE, false, Image.FORMAT_RGB8)
	for row in MAP_SIZE:
		for column in MAP_SIZE:
			image.set_pixel(column, row, _ground_color(column, row))
	for bridge in Data.BRIDGES:
		var ends := Data.bridge_ends(bridge)
		var from := map_point(ends[0].x, ends[0].z)
		var to := map_point(ends[1].x, ends[1].z)
		for step in 25:
			var p := Vector2i(from.lerp(to, step / 24.0))
			image.fill_rect(Rect2i(p - Vector2i.ONE, Vector2i(2, 2)), BRIDGE)
	for poi in Data.POIS:
		var p := Vector2i(map_point(poi.center.x, poi.center.y))
		image.fill_rect(Rect2i(p - Vector2i(3, 3), Vector2i(7, 7)), INK)
		image.fill_rect(Rect2i(p - Vector2i(2, 2), Vector2i(5, 5)), RISK_COLORS[poi.risk])
	for stone in Data.WAYSTONES:
		_stamp_diamond(image, Vector2i(map_point(stone.pos.x, stone.pos.z)))
	return image


static func _ground_color(column: int, row: int) -> Color:
	var x := (column + 0.5) * Data.CELL - Data.HALF
	var z := (row + 0.5) * Data.CELL - Data.HALF
	var h := Terrain.sample_height(x, z)
	var cover := Terrain.sample_biome_weights(x, z)
	if Relief.sample(Relief.shore, x, z) < Relief.SHORE_REACH and cover.r < 0.5:
		var depth := Relief.river_level(z) - h
		if depth > 0.0:
			return RIVER.lightened(0.25 * (1.0 - smoothstep(0.0, 1.6, depth)))
	if Relief.sample(Relief.bog, x, z) < Relief.SHORE_REACH and cover.r < 0.5 and h < Data.LEVEL_BOG:
		return BOG_WATER
	var color := LOW_GROUND.lerp(HIGH_GROUND, smoothstep(1.0, 20.0, h))
	color = color.lerp(JUNGLE, cover.g * 0.55).lerp(BOG_GROUND, cover.b * 0.8).lerp(CLIFF, cover.a * 0.7)
	# Light from the north-west picks out the slopes.
	var rise := h - Terrain.sample_height(x - Data.CELL, z - Data.CELL)
	color = color.lightened(clampf(rise * 0.07, 0.0, 0.3)) if rise > 0.0 else color.darkened(clampf(-rise * 0.07, 0.0, 0.3))
	return color.lerp(COBBLE, smoothstep(0.4, 0.9, cover.r) * 0.85)


static func _stamp_diamond(image: Image, at: Vector2i) -> void:
	for y in range(-4, 5):
		for x in range(-4, 5):
			var reach := absi(x) + absi(y)
			if reach <= 4:
				image.set_pixelv(at + Vector2i(x, y), WAYSTONE if reach <= 3 else INK)
