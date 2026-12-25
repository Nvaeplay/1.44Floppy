extends Node2D
## Room 0, "The Ward", raised out of its ASCII map into an oblique 2.5D scene.
##
## Geometry, for a wall in cell (tx, ty), all in world pixels:
##
##     ty*16 - 24  +----------+   roof: 16 px of poche, pitch black
##     ty*16 -  8  +----------+   facade: 24 px of masonry, only if the cell
##                 |          |   to the south is open
##     ty*16 + 16  +----------+   foot. This is the Y-sort pivot.
##
## So a wall hides the 24 px of floor north of it, and anything standing there
## is drawn first and covered - which is the whole illusion.
##
## Lights are treated as a slice through the room LIGHT_LIFT px off the floor.
## Occluders are the walls cut at that height, not at their footprint.

const Art := preload("res://scripts/art_generator.gd")
const Palette := preload("res://scripts/palette.gd")
const SpriteStack := preload("res://scripts/sprite_stack.gd")
const Ward := preload("res://scripts/ward.gd")
const MIST_SHADER := preload("res://shaders/mist_altitude.gdshader")

const TILE := 16
const FACADE := 24
const LIGHT_LIFT := 10
const SCREEN := Vector2i(320, 180)

## MAPS[0] from src/main.c, untouched.
const MAP: Array[String] = [
	"################################",
	"#..............#...............#",
	"#..............#...............#",
	"#...####.......#...............#",
	"#......#.......#......####.....#",
	"#......#.......W.........X#....#",
	"#......#.......W..........#....#",
	"#..........E...#......#####....#",
	"#..............#...............#",
	"#..............#...............#",
	"#..............#...............#",
	"#......####....#...............#",
	"#.........#....#...............#",
	"#.........#....#...............#",
	"#..............#...............#",
	"#..P...........#...............#",
	"#..............#...............#",
	"################################",
]

## Dressing. None of it is in the map, so none of it may block a needed lane.
const TORCHES: Array[Vector2i] = [
	Vector2i(3, 0), Vector2i(11, 0), Vector2i(19, 0), Vector2i(27, 0),
	Vector2i(5, 3), Vector2i(8, 11), Vector2i(24, 7),
]
const PILASTERS: Array[Vector2i] = [
	Vector2i(1, 0), Vector2i(7, 0), Vector2i(14, 0), Vector2i(16, 0),
	Vector2i(23, 0), Vector2i(30, 0), Vector2i(15, 4), Vector2i(22, 7), Vector2i(26, 7),
]
const BRAZIERS: Array[Vector2i] = [
	Vector2i(5, 12), Vector2i(12, 2), Vector2i(18, 12), Vector2i(28, 12),
]
const SENTRY := Vector2i(19, 9)
const GRATES: Array[Vector2i] = [
	Vector2i(2, 8), Vector2i(12, 13), Vector2i(23, 13), Vector2i(18, 4),
]

const Z_FAR := -100
const Z_MID := -90
const Z_ROCK := -60
const Z_FLOOR := -50
const Z_CANOPY := 100

const AMBIENT_FANTASY := Color(0.34, 0.37, 0.60)
const AMBIENT_TECH := Color(0.74, 0.78, 0.86)

var cols := 0
var rows := 0
var spawn := Vector2.ZERO
var beast_spawn := Vector2.ZERO
var exit_cell := Vector2i.ZERO
var ward_cells: Array[Vector2i] = []

var y_sort_root: Node2D
var ward: Node2D
var exit_well: Sprite2D
var sentry: Node2D
var braziers: Array[Node2D] = []
var torches: Array[Node2D] = []
var wall_runes: Array[Sprite2D] = []
var planes: Array[Parallax2D] = []
var ambient: CanvasModulate

var _art: Dictionary
var _footprints: Array[Rect2] = []
var _flames: Array = []         ## [sprite, halo, light, phase, base energy, frames]
var _mist: ShaderMaterial
var _canopy: Array[Sprite2D] = []
var _fireflies: Array[Sprite2D] = []
var _exit_light: PointLight2D
var _exit_shaft: Sprite2D


## Textures that outlive a restart and are shared with the actors.
static func build_art() -> Dictionary:
	var wizard := []
	for view in 3:
		wizard.append([Art.wizard(view, 0), Art.wizard(view, 1)])
	var sealed := []
	var flare := []
	for f in 4:
		sealed.append(Art.ward_slab(false, f))
		flare.append(Art.ward_slab(true, f))
	return {
		"wizard": wizard,
		"beast": [Art.beast(0), Art.beast(1)],
		"orb": Art.bolt_orb(),
		"radial": Art.radial_light(128),
		"shadow_small": Art.shadow(16, 7),
		"shadow_large": Art.shadow(30, 11),
		"shadow_bolt": Art.shadow(11, 5),
		"ward_sealed": sealed,
		"ward_flare": flare,
		"pylon": Art.pylon_stack(),
		"brazier": Art.brazier_stack(),
		"sentry": Art.sentry_stack(),
		"flame_small": Art.flames(9, 13, 4),
		"flame_large": Art.flames(13, 18, 4),
	}


func build(art: Dictionary) -> void:
	_art = art
	_read_map()

	ambient = CanvasModulate.new()
	ambient.name = "Ambient"
	ambient.color = AMBIENT_FANTASY
	add_child(ambient)

	_build_parallax()
	_build_floor()

	y_sort_root = Node2D.new()
	y_sort_root.name = "YSortRoot"
	y_sort_root.y_sort_enabled = true
	add_child(y_sort_root)

	_build_walls()
	_build_occluders()
	for c in TORCHES:
		_add_torch(c)
	for c in BRAZIERS:
		_add_brazier(c)
	_add_sentry()
	_add_exit()
	_add_mist()

	ward = Ward.new()
	ward.name = "Ward"
	ward.setup(self, art, ward_cells, TILE)
	y_sort_root.add_child(ward)

	set_runes(false)
	animate(0)


func _read_map() -> void:
	rows = MAP.size()
	cols = MAP[0].length()
	for ty in rows:
		for tx in cols:
			match MAP[ty][tx]:
				"P": spawn = centre(Vector2i(tx, ty))
				"E": beast_spawn = centre(Vector2i(tx, ty))
				"X": exit_cell = Vector2i(tx, ty)
				"W": ward_cells.append(Vector2i(tx, ty))


# ---------------------------------------------------------------- collision

static func centre(c: Vector2i) -> Vector2:
	return (Vector2(c) + Vector2(0.5, 0.5)) * TILE


static func cell_at(p: Vector2) -> Vector2i:
	return Vector2i(floori(p.x / TILE), floori(p.y / TILE))


func is_wall(tx: int, ty: int) -> bool:
	return tx < 0 or ty < 0 or tx >= cols or ty >= rows or MAP[ty][tx] == "#"


func is_ward(tx: int, ty: int) -> bool:
	return tx >= 0 and ty >= 0 and tx < cols and ty < rows and MAP[ty][tx] == "W"


## Is this ground point inside something? A sealed Ward is a wall.
func solid(p: Vector2) -> bool:
	var c := cell_at(p)
	if is_wall(c.x, c.y) or (is_ward(c.x, c.y) and not ward.ward_open):
		return true
	for r in _footprints:
		if r.has_point(p):
			return true
	return false


## An actor's 16x16 footprint. Props are smaller than it is, so testing corners
## alone would let one slip between them; those are tested as rectangles.
func blocked(p: Vector2) -> bool:
	for dy in [-8.0, 7.0]:
		for dx in [-8.0, 7.0]:
			var c := cell_at(p + Vector2(dx, dy))
			if is_wall(c.x, c.y) or (is_ward(c.x, c.y) and not ward.ward_open):
				return true
	var box := Rect2(p - Vector2(8, 8), Vector2(15, 15))
	for r in _footprints:
		if r.intersects(box):
			return true
	return false


## The parts of a picture hidden by walls that sort in front of `foot_y`.
func cover_rects(art_rect: Rect2, foot_y: float) -> Array[Rect2]:
	var out: Array[Rect2] = []
	var first := floori(foot_y / TILE)
	for tx in range(floori(art_rect.position.x / TILE), floori((art_rect.end.x - 1) / TILE) + 1):
		for ty in range(first, first + 3):
			if tx < 0 or tx >= cols or ty < 0 or ty >= rows or not is_wall(tx, ty):
				continue
			if (ty + 1) * TILE <= foot_y:
				continue
			# From this roof down it is wall all the way.
			var top := ty * TILE - FACADE
			var part := art_rect.intersection(Rect2(tx * TILE, top, TILE, 64))
			if part.has_area():
				out.append(part)
			break
	return out


# -------------------------------------------------------------------- stone

func _sprite(texture: Texture2D, at: Vector2, parent: Node, material_override: Material = null,
		centred := false) -> Sprite2D:
	var s := Sprite2D.new()
	s.texture = texture
	s.centered = centred
	s.position = at
	s.material = material_override
	parent.add_child(s)
	return s


static func _unlit(additive := false) -> CanvasItemMaterial:
	var m := CanvasItemMaterial.new()
	m.light_mode = CanvasItemMaterial.LIGHT_MODE_UNSHADED
	if additive:
		m.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	return m


func _build_floor() -> void:
	var size := Vector2i(cols, rows) * TILE
	var margin := Vector2i(40, 60)
	var skirt := Art.rock_skirt(size + margin * 2, Rect2i(margin - Vector2i(0, 24), size),
		Rect2i(margin + Vector2i(TILE, TILE), size - Vector2i(TILE, TILE) * 2))
	var rock := _sprite(skirt, -Vector2(margin), self)
	rock.name = "Rock"
	rock.z_index = Z_ROCK
	# One huge item, and an item takes at most 16 lights. It needs none.
	rock.light_mask = 0

	var ground := Node2D.new()
	ground.name = "Floor"
	ground.z_index = Z_FLOOR
	add_child(ground)
	# Chunked, because a canvas item can only be lit by 16 lights.
	var open := func(tx: int, ty: int) -> bool: return not is_wall(tx, ty)
	for chunk: Dictionary in Art.floor_chunks(cols, rows, TILE, open, GRATES, Vector2i(64, 64)):
		_sprite(chunk.tex, chunk.pos, ground)


## Which neighbours are open. Off the map counts as rock.
func _open_sides(tx: int, ty: int) -> int:
	var bits := 0
	if not is_wall(tx, ty - 1):
		bits |= 1
	if not is_wall(tx + 1, ty):
		bits |= 2
	if not is_wall(tx, ty + 1):
		bits |= 4
	if not is_wall(tx - 1, ty):
		bits |= 8
	return bits


func has_facade(tx: int, ty: int) -> bool:
	return is_wall(tx, ty) and ty + 1 < rows and not is_wall(tx, ty + 1)


func _build_walls() -> void:
	var unlit := _unlit()
	for ty in rows:
		for tx in cols:
			if not is_wall(tx, ty):
				continue
			var tex := Art.wall_cell(tx, ty, _open_sides(tx, ty), Vector2i(tx, ty) in PILASTERS)
			var s := _sprite(tex, Vector2(tx * TILE, (ty + 1) * TILE), y_sort_root)
			s.name = "Wall_%d_%d" % [tx, ty]
			s.offset = Vector2(0, -(TILE + FACADE))
			# The same sparse scatter of hex digits the original carved.
			if (tx * 5 + ty * 3) & 3 == 0:
				var at := Vector2(5, -17) if has_facade(tx, ty) else Vector2(5, -35)
				var rune := _sprite(Art.rune((tx * 7 + ty * 13) & 15), at, s, unlit)
				rune.name = "Rune"
				rune.modulate.a = 0.6
				wall_runes.append(rune)


## Closed polygons; both windings block, because nothing here should be one-way.
func _occluder(parent: Node, r: Rect2) -> void:
	var shape := OccluderPolygon2D.new()
	shape.closed = true
	shape.cull_mode = OccluderPolygon2D.CULL_DISABLED
	shape.polygon = PackedVector2Array([
		r.position, Vector2(r.end.x, r.position.y), r.end, Vector2(r.position.x, r.end.y)])
	var o := LightOccluder2D.new()
	o.occluder = shape
	parent.add_child(o)


## A plain wall blocks across its whole slice. A faced wall blocks only along
## the back of its roof, plus thin legs at the free ends: the hull is recessed
## behind the masonry, so a sconce hung on the facade can light the facade.
func _build_occluders() -> void:
	var hulls := Node2D.new()
	hulls.name = "Occluders"
	add_child(hulls)
	for ty in rows:
		var tx := 0
		while tx < cols:
			if not is_wall(tx, ty):
				tx += 1
				continue
			var face := has_facade(tx, ty)
			var start := tx
			while tx < cols and is_wall(tx, ty) and has_facade(tx, ty) == face:
				tx += 1
			var x0 := start * TILE
			var x1 := tx * TILE
			var y0 := ty * TILE - LIGHT_LIFT
			if not face:
				_occluder(hulls, Rect2(x0, y0, x1 - x0, TILE))
				continue
			_occluder(hulls, Rect2(x0, y0, x1 - x0, 2))
			if not is_wall(start - 1, ty):
				_occluder(hulls, Rect2(x0, y0, 2, TILE))
			if not is_wall(tx, ty):
				_occluder(hulls, Rect2(x1 - 2, y0, 2, TILE))


# ------------------------------------------------------------------ fixtures

func make_light(color: Color, energy: float, radius: float, height: float,
		shadows: bool) -> PointLight2D:
	var l := PointLight2D.new()
	l.texture = _art.radial
	l.texture_scale = radius * 2.0 / _art.radial.get_width()
	l.color = color
	l.energy = energy
	l.height = height
	l.shadow_enabled = shadows
	l.shadow_color = Color(0, 0, 0, 1)
	# Lights live in the world, not in the parallax.
	l.range_z_min = Z_ROCK
	l.range_z_max = 50
	return l


func _add_flame(parent: Node2D, frames: Array, lift: float, halo_size: float,
		light: PointLight2D, phase: int) -> void:
	var tex: Texture2D = frames[0]
	var halo := _sprite(_art.radial, Vector2(0, -lift - 5), parent, _unlit(true), true)
	halo.scale = Vector2.ONE * (halo_size / _art.radial.get_width())
	halo.modulate = Color(Palette.AMBER_0, 0.5)
	var flame := _sprite(tex, Vector2(0, -lift), parent, _unlit())
	flame.offset = Vector2(-(tex.get_width() / 2), -tex.get_height())
	parent.add_child(light)
	_flames.append([flame, halo, light, phase, light.energy, frames])


func _add_torch(c: Vector2i) -> void:
	var t := Node2D.new()
	t.name = "Torch%d" % torches.size()
	# Half a pixel past the wall's pivot: hung on it, drawn after it.
	t.position = Vector2(c.x * TILE + 8, (c.y + 1) * TILE + 0.5)
	y_sort_root.add_child(t)
	var sconce := _sprite(_art_cached("sconce", Art.torch_sconce), Vector2(-5, -16), t)
	sconce.name = "Sconce"
	var l := make_light(Palette.AMBER_1, 1.5, 112, 34, true)
	l.position = Vector2(0, -7)
	_add_flame(t, _art.flame_small, 12, 40, l, c.x * 3 + c.y)
	torches.append(t)


func _art_cached(key: String, maker: Callable) -> Variant:
	if not _art.has(key):
		_art[key] = maker.call()
	return _art[key]


func _add_brazier(c: Vector2i) -> void:
	var b := SpriteStack.new()
	b.name = "Brazier%d" % braziers.size()
	b.position = centre(c)
	b.setup(_art.brazier, 0.012 if braziers.size() % 2 else -0.012)
	y_sort_root.add_child(b)
	_ground_shadow(b, _art.shadow_small)
	var l := make_light(Palette.AMBER_1, 1.7, 120, 34, true)
	l.position = Vector2(0, -LIGHT_LIFT)
	_add_flame(b, _art.flame_large, 10, 58, l, c.x * 5 + c.y)
	_footprints.append(Rect2(b.position - Vector2(6, 5), Vector2(12, 10)))
	braziers.append(b)


func _add_sentry() -> void:
	sentry = SpriteStack.new()
	sentry.name = "Sentry"
	sentry.position = centre(SENTRY)
	sentry.setup(_art.sentry, 0.009)
	sentry.glow_is_frontal = true
	# Dark steel on dark stone: lift it, or the slices sink into the floor.
	sentry.self_modulate = Color(1.4, 1.4, 1.5)
	y_sort_root.add_child(sentry)
	_ground_shadow(sentry, _art.shadow_large)
	var l := make_light(Palette.CYAN_1, 0.7, 54, 26, false)
	l.name = "VisorLight"
	sentry.add_child(l)
	_footprints.append(Rect2(sentry.position - Vector2(8, 6), Vector2(16, 12)))


func _ground_shadow(parent: Node2D, tex: Texture2D) -> void:
	var s := _sprite(tex, Vector2.ZERO, parent, _unlit(), true)
	s.name = "Shadow"
	s.z_index = -5


func _add_exit() -> void:
	var art := Art.exit_well()
	var at := centre(exit_cell)
	# Pivot on the far lip, so whoever steps onto it stands in front of it.
	exit_well = _sprite(art.tex, at + Vector2(0, -8), y_sort_root)
	exit_well.name = "ExitWell"
	exit_well.offset = Vector2(-17, -9)
	var inner := _sprite(art.glow, Vector2.ZERO, exit_well, _unlit())
	inner.name = "Recess"
	inner.offset = exit_well.offset
	_exit_shaft = _sprite(Art.light_shaft(20, 44), Vector2(0, 4), exit_well, _unlit(true))
	_exit_shaft.name = "Shaft"
	_exit_shaft.offset = Vector2(-10, -44)
	_exit_light = make_light(Palette.CYAN_1, 1.3, 92, 30, true)
	_exit_light.position = Vector2(0, -4)
	exit_well.add_child(_exit_light)


func _add_mist() -> void:
	var dot := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
	dot.fill(Color.WHITE)
	var tex := ImageTexture.create_from_image(dot)
	_mist = ShaderMaterial.new()
	_mist.shader = MIST_SHADER
	_mist.set_shader_parameter("noise_tex", Art.mist_noise())
	_mist.set_shader_parameter("quad_height", 14.0)
	_mist.set_shader_parameter("density", 0.52)
	_mist.set_shader_parameter("mist_color", Vector3(0.40, 0.12, 0.55))
	# One curtain every half tile, so a figure is always standing between two.
	for y in range(TILE + 7, (rows - 1) * TILE, 8):
		var s := _sprite(tex, Vector2(TILE, y), y_sort_root, _mist)
		s.name = "Mist%d" % y
		s.offset = Vector2(0, -1)
		s.scale = Vector2((cols - 2) * TILE, 14)


# ------------------------------------------------------------------ parallax

func _plane(plane_name: String, factor: float, z: int) -> Parallax2D:
	var p := Parallax2D.new()
	p.name = plane_name
	p.scroll_scale = Vector2(factor, factor)
	p.z_index = z
	add_child(p)
	planes.append(p)
	return p


func _build_parallax() -> void:
	var unlit := _unlit()
	var far := _plane("Spires", 0.30, Z_FAR)
	_sprite(Art.far_plane(420, 256, Vector2(172, 32)), Vector2(-20, -26), far, unlit)

	var mid := _plane("Crags", 0.55, Z_MID)
	var crags := [
		Rect2i(20, 28, 120, 60), Rect2i(180, 18, 130, 54), Rect2i(340, 30, 130, 64),
		Rect2i(-20, 120, 90, 70), Rect2i(-30, 200, 110, 60), Rect2i(400, 130, 110, 66),
		Rect2i(200, 150, 120, 60), Rect2i(100, 268, 140, 56), Rect2i(280, 276, 130, 50),
	]
	_sprite(Art.mid_plane(500, 316, crags), Vector2(-36, -48), mid, unlit)

	# The near plane only ever frames the room: it is placed where the camera
	# reaches the edge of the map, and is off screen everywhere else.
	var near := _plane("Canopy", 1.18, Z_CANOPY)
	var clumps := [Art.canopy(104, 46, 3), Art.canopy(88, 40, 8), Art.canopy(48, 92, 14)]
	var k := 0
	for x in range(-60, 660, 74):
		_clump(near, clumps[k % 2], Vector2(x, -92 + Art.hash2(k, 4) % 9), k)
		_clump(near, clumps[(k + 1) % 2], Vector2(x + 30, 354 + Art.hash2(k, 5) % 9), k + 40)
		k += 1
	for y in range(-40, 340, 84):
		_clump(near, clumps[2], Vector2(-64, y), k)
		_clump(near, clumps[2], Vector2(612, y + 30), k + 7)
		k += 1

	var spark := Art.firefly()
	var additive := _unlit(true)
	for i in 22:
		var at := Vector2(Art.h01(i, 71) * 640 - 40, Art.h01(i, 72) * 400 - 50)
		var f := _sprite(spark, at, near, additive, true)
		f.set_meta("home", at)
		_fireflies.append(f)


func _clump(parent: Node, tex: Texture2D, at: Vector2, phase: int) -> void:
	var s := _sprite(tex, at, parent, _unlit(), true)
	s.set_meta("home", at)
	s.set_meta("phase", phase)
	_canopy.append(s)


# ----------------------------------------------------------------- per tick

func set_runes(on: bool) -> void:
	for r in wall_runes:
		r.visible = on


func set_reveal(amount: float) -> void:
	ambient.color = AMBIENT_FANTASY.lerp(AMBIENT_TECH, amount)


## Everything that breathes. Driven by the game's own frame counter, so a paused
## room is a still picture.
func animate(frame: int) -> void:
	for f: Array in _flames:
		var phase: int = f[3]
		var frames: Array = f[5]
		var beat := (frame + phase * 7) / 6
		f[0].texture = frames[beat % frames.size()]
		var gutter := 0.88 + 0.12 * sin(frame * 0.13 + phase) \
			+ 0.10 * (Art.h01(beat, phase) - 0.5)
		f[2].energy = f[4] * gutter
		f[1].modulate.a = 0.5 * gutter
	for b in braziers:
		b.tick()
	sentry.tick()
	var visor: PointLight2D = sentry.get_node("VisorLight")
	visor.position = Vector2(cos(sentry.angle) * 18.0, sin(sentry.angle) * 13.0 - 16.0)
	_exit_light.energy = 1.2 + 0.25 * sin(frame * 0.05)
	_exit_shaft.modulate.a = 0.8 + 0.2 * sin(frame * 0.05)
	_mist.set_shader_parameter("clock", frame / 60.0)
	for s in _canopy:
		var p: int = s.get_meta("phase")
		var home: Vector2 = s.get_meta("home")
		s.position = home + Vector2(sin(frame * 0.017 + p) * 3.0, sin(frame * 0.023 + p * 2) * 1.5)
	for i in _fireflies.size():
		var home: Vector2 = _fireflies[i].get_meta("home")
		var t := frame * 0.011 + i * 1.7
		_fireflies[i].position = (home + Vector2(sin(t) * 22 + sin(t * 2.3) * 7, cos(t * 1.3) * 15)).round()
		_fireflies[i].modulate.a = clampf(0.55 + 0.6 * sin(frame * 0.04 + i * 2.1), 0.0, 1.0)
