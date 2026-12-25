extends RefCounted
## Every pixel in the game, generated. No imported files.
##
## Anything lit is returned as a CanvasTexture: flat-coloured diffuse plus a
## tangent-space normal map (red = right, green = up, blue = toward the viewer).
## Everything is seeded from tile coordinates, so a room looks the same each run.

const Palette := preload("res://scripts/palette.gd")

const UP := Vector3(0, 0, 1)

## Ramps, dark to light. Relief picks a step from the baked key light.
const RAMPS := {
	"robe": [Color("0e1e40"), Color("17346b"), Color("2068db"), Color("6cb8ff")],
	"hide": [Color("2c1040"), Color("4c2060"), Color("74407e"), Color("a87cac")],
	"brass": [Color("5a2a08"), Color("b85300"), Color("f28c00"), Color("ffd93b")],
	"steel": [Color("1c2638"), Color("3c4a60"), Color("6a7688"), Color("a8b4c4")],
	"crimson": [Color("4a0c12"), Color("7a141c"), Color("b22424"), Color("c42430")],
	"wood": [Color("2a140c"), Color("5a2e16"), Color("8a5026"), Color("b87838")],
	"skin": [Color("7a4630"), Color("b87850"), Color("e8b080"), Color("ffd8a8")],
	"bone": [Color("6a7688"), Color("a8b4c4"), Color("d8d8c8"), Color("fff6c4")],
	"ink": [Color("05060a"), Color("05060a"), Color("0b0e18"), Color("0b0e18")],
	"cyan": [Color("24c4d8"), Color("6cf4ff"), Color("c8fcff"), Color("ffffff")],
	"amber": [Color("f28c00"), Color("ffd93b"), Color("fff6c4"), Color("fff6c4")],
}
## Materials that emit: they also land in the unshaded glow layer.
const EMISSIVE := ["cyan", "amber"]

## Stone, dark to light: grout, low, face, high, worn edge.
const FLOOR_RAMP: Array[Color] = [
	Color("0b0e18"), Color("1e2a44"), Color("2e3c5a"), Color("44526e"), Color("6a7688"),
]
const FACE_RAMP: Array[Color] = [
	Color("0b0e18"), Color("22304e"), Color("3a4a6a"), Color("566684"), Color("8a96a8"),
]
const MOSS: Array[Color] = [Color("12343a"), Color("1c5650"), Color("3a8a6c")]

const GLYPHS := " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.!?-:"
## 5x5 bitmaps from src/main.c, one 25-bit integer per glyph, top left first.
const FONT: Array[int] = [
	0x0000000, 0x0e8fe31, 0x1e8fa3e, 0x0e8420e, 0x1e8c63e, 0x1f8721f, 0x1f87210,
	0x0e84e2e, 0x118fe31, 0x1f2109f, 0x010862e, 0x1197251, 0x108421f, 0x11dd631,
	0x11cd671, 0x0e8c62e, 0x1e8fa10, 0x0e8c64d, 0x1e8fa51, 0x0f8383e, 0x1f21084,
	0x118c62e, 0x118c544, 0x118d771, 0x1151151, 0x1151084, 0x1f1111f, 0x0e9d72e,
	0x046108e, 0x0e8991f, 0x1e0b83e, 0x1297c42, 0x1f8783e, 0x0e87a2e, 0x1f08884,
	0x0e8ba2e, 0x0e8bc2e, 0x0000004, 0x0421004, 0x0e89804, 0x0003800, 0x0020080,
]


# ------------------------------------------------------------------ helpers

## The integer hash from src/main.c, kept in 32 bits.
static func hash2(x: int, y: int) -> int:
	var h := (x * 374761393 + y * 668265263) & 0xFFFFFFFF
	h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
	return h ^ (h >> 16)


static func h01(x: int, y: int) -> float:
	return (hash2(x, y) & 0xFFFF) / 65535.0


static func noise_bytes(w: int, h: int, freq: float, noise_seed: int) -> PackedByteArray:
	var n := FastNoiseLite.new()
	n.seed = noise_seed
	n.frequency = freq
	n.fractal_octaves = 3
	var img := n.get_image(w, h, false, false, true)
	img.convert(Image.FORMAT_L8)
	return img.get_data()


static func _blank(w: int, h: int) -> Image:
	return Image.create_empty(w, h, false, Image.FORMAT_RGBA8)


static func _tex(img: Image) -> ImageTexture:
	return ImageTexture.create_from_image(img)


## A diffuse + normal pair written pixel by pixel.
class Buf:
	var w: int
	var h: int
	var rgba := PackedByteArray()
	var nrm: PackedByteArray

	func _init(width: int, height: int) -> void:
		w = width
		h = height
		rgba.resize(w * h * 4)
		var flat := Image.create_empty(w, h, false, Image.FORMAT_RGBA8)
		flat.fill(Color8(128, 128, 255))
		nrm = flat.get_data()

	func color(x: int, y: int, c: Color) -> void:
		var i := (y * w + x) * 4
		rgba[i] = c.r8
		rgba[i + 1] = c.g8
		rgba[i + 2] = c.b8
		rgba[i + 3] = c.a8

	## n is in screen space: x right, y DOWN, z toward the viewer.
	func normal(x: int, y: int, n: Vector3) -> void:
		n = n.normalized()
		var i := (y * w + x) * 4
		nrm[i] = int(n.x * 127.0 + 128.0)
		nrm[i + 1] = int(128.0 - n.y * 127.0)
		nrm[i + 2] = int(n.z * 127.0 + 128.0)

	func diffuse_image() -> Image:
		return Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, rgba)

	func texture() -> CanvasTexture:
		var t := CanvasTexture.new()
		t.diffuse_texture = ImageTexture.create_from_image(diffuse_image())
		t.normal_texture = ImageTexture.create_from_image(
			Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, nrm))
		return t


## A tiny height-field sculptor for figures. Shapes push pixels toward the
## viewer; bake() derives normals, picks ramp steps from one upper-left key
## light, and keylines the silhouette in ink.
class Relief:
	var w: int
	var h: int
	var z := PackedFloat32Array()
	var mat: Array[String] = []
	var bias := PackedFloat32Array()

	func _init(width: int, height: int) -> void:
		w = width
		h = height
		z.resize(w * h)
		bias.resize(w * h)
		mat.resize(w * h)

	func put(x: int, y: int, height: float, material: String, tint := 0.0) -> void:
		if x < 1 or y < 1 or x >= w - 1 or y >= h - 1:
			return
		var i := y * w + x
		if mat[i] == "" or height >= z[i]:
			z[i] = height
			mat[i] = material
			bias[i] = tint

	func ellipse(cx: float, cy: float, rx: float, ry: float, base: float,
			depth: float, material: String, tint := 0.0) -> void:
		for y in range(floori(cy - ry), ceili(cy + ry) + 1):
			for x in range(floori(cx - rx), ceili(cx + rx) + 1):
				var dx := (x - cx) / rx
				var dy := (y - cy) / ry
				var d := dx * dx + dy * dy
				if d <= 1.0:
					put(x, y, base + depth * sqrt(1.0 - d), material, tint)

	## One turned row: a half-cylinder of half-width hw.
	func row(y: int, cx: float, hw: float, base: float, material: String, tint := 0.0) -> void:
		for x in range(ceili(cx - hw), floori(cx + hw) + 1):
			var d := (x - cx) / maxf(hw, 0.5)
			put(x, y, base + hw * 0.8 * sqrt(maxf(1.0 - d * d, 0.0)), material, tint)

	func dots(points: Array, height: float, material: String, tint := 0.0) -> void:
		for p: Vector2i in points:
			put(p.x, p.y, height, material, tint)

	func _at(x: int, y: int, fallback: float) -> float:
		if x < 0 or y < 0 or x >= w or y >= h or mat[y * w + x] == "":
			return fallback
		return z[y * w + x]

	func bake() -> Dictionary:
		var out := Buf.new(w, h)
		var glow := Image.create_empty(w, h, false, Image.FORMAT_RGBA8)
		var mask := Image.create_empty(w, h, false, Image.FORMAT_RGBA8)
		var line := Image.create_empty(w, h, false, Image.FORMAT_RGBA8)
		var key := Vector3(-0.5, -0.62, 0.6).normalized()
		for y in h:
			for x in w:
				var m := mat[y * w + x]
				if m == "":
					_keyline(x, y, out, mask, line)
					continue
				mask.set_pixel(x, y, Color.WHITE)
				var ramp: Array = RAMPS[m]
				if m in EMISSIVE:
					var hot: Color = ramp[clampi(int(bias[y * w + x]), 0, 3)]
					out.color(x, y, hot)
					glow.set_pixel(x, y, hot)
					continue
				var here := z[y * w + x]
				var n := Vector3(
					_at(x - 1, y, here - 1.6) - _at(x + 1, y, here - 1.6),
					_at(x, y - 1, here - 1.6) - _at(x, y + 1, here - 1.6),
					2.2).normalized()
				var step := clampf(0.5 + 0.5 * n.dot(key), 0.0, 0.999) * 4.6 - 1.5
				out.color(x, y, ramp[clampi(roundi(step + bias[y * w + x]), 0, 3)])
				out.normal(x, y, n)
		return {
			"tex": out.texture(),
			"glow": ImageTexture.create_from_image(glow),
			"mask": ImageTexture.create_from_image(mask),
			"line": ImageTexture.create_from_image(line),
			"size": Vector2i(w, h),
		}

	## Ink pixels touching the figure lean steeply outward. The rim shader feeds
	## on grazing normals, so the outline is where the coloured light catches.
	func _keyline(x: int, y: int, out: Buf, mask: Image, line: Image) -> void:
		var away := Vector2.ZERO
		var hit := false
		for d: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var nx := x + d.x
			var ny := y + d.y
			if nx >= 0 and ny >= 0 and nx < w and ny < h and mat[ny * w + nx] != "":
				hit = true
				away -= Vector2(d)
		if hit:
			out.color(x, y, Palette.INK_0)
			out.normal(x, y, Vector3(away.x, away.y, 0.45))
			mask.set_pixel(x, y, Color.WHITE)
			line.set_pixel(x, y, Color.WHITE)


# -------------------------------------------------------------- stone: floor

## Irregular bonded flagstones for a whole room, in one buffer. `open` answers
## whether a cell is floor; `grates` lists 2x2-cell iron grids over the abyss.
static func floor_chunks(cols: int, rows: int, tile: int, open: Callable,
		grates: Array, chunk: Vector2i) -> Array:
	var w := cols * tile
	var h := rows * tile
	var buf := Buf.new(w, h)
	var grain := noise_bytes(w, h, 0.09, 7)
	var damp := noise_bytes(w, h, 0.022, 21)

	var open_map := PackedByteArray()
	open_map.resize(cols * rows)
	for ty in rows:
		for tx in cols:
			open_map[ty * cols + tx] = 1 if open.call(tx, ty) else 0

	# Course heights and slab widths vary; joints never line up by accident.
	var y0 := 0
	var course := 0
	while y0 < h:
		var ch := mini(13 + hash2(course, 91) % 7, h - y0)
		var x0 := -(hash2(course, 17) % 15)
		var slab := 0
		while x0 < w:
			var sw := 15 + hash2(slab, course * 7 + 3) % 14
			_slab(buf, x0, y0, sw, ch, slab, course, open_map, cols, tile, grain, damp)
			x0 += sw
			slab += 1
		y0 += ch
		course += 1

	_litter(buf, open_map, cols, rows, tile)
	_contact_shade(buf, open_map, cols, rows, tile)
	for g: Vector2i in grates:
		_grate(buf, g.x * tile, g.y * tile, tile * 2)
	return _split(buf, chunk)


static func _slab(buf: Buf, x0: int, y0: int, sw: int, sh: int, slab: int, course: int,
		open_map: PackedByteArray, cols: int, tile: int,
		grain: PackedByteArray, damp: PackedByteArray) -> void:
	var tone := h01(slab * 3 + 1, course * 5 + 2)
	var lean := Vector2(h01(slab, course + 40) - 0.5, h01(slab + 40, course) - 0.5) * 0.36
	var w := buf.w
	for y in range(y0, y0 + sh):
		for x in range(maxi(x0, 0), mini(x0 + sw, w)):
			if open_map[(y / tile) * cols + x / tile] == 0:
				continue
			var l := x - x0
			var r := x0 + sw - 1 - x
			var t := y - y0
			var b := y0 + sh - 1 - y
			var i := y * w + x
			var g := grain[i]
			var wet := damp[i]
			var step := 2
			var n := Vector3(lean.x, lean.y, 1.0)
			# Grout on two sides only, plus a knocked-off corner on some slabs.
			var corner := mini(l, r) + mini(t, b)
			if l == 0 or t == 0 or (corner < 3 and tone > 0.45):
				step = 0
			elif t == 1:
				step = 4 if g > 120 else 3
				n.y -= 0.75
			elif l == 1:
				step = 3
				n.x -= 0.75
			elif b == 0:
				step = 1
				n.y += 0.75
			elif r == 0:
				step = 1
				n.x += 0.75
			else:
				if g > 176:
					step = 3
				elif g < 84 or (tone < 0.25 and g < 128):
					step = 1
				n.x += (g - 128) / 420.0
			var c := FLOOR_RAMP[step]
			# Moss creeps out of the joints wherever the room is damp.
			var edge := mini(mini(l, r), mini(t, b))
			if wet > 150 and edge < (wet - 146) / 16 and g > 96:
				c = MOSS[0 if step == 0 else (1 if g < 150 else 2)]
				n = Vector3((g - 128) / 160.0, -0.25, 1.0)
			buf.color(x, y, c)
			buf.normal(x, y, n)


## Cracks and pebbles.
static func _litter(buf: Buf, open_map: PackedByteArray, cols: int, rows: int, tile: int) -> void:
	for ty in range(1, rows - 1):
		for tx in range(1, cols - 1):
			if open_map[ty * cols + tx] == 0:
				continue
			var roll := hash2(tx + 13, ty + 57)
			if roll % 9 == 0:
				var x := tx * tile + roll / 9 % tile
				var y := ty * tile + 2
				for k in 9 + roll / 144 % 8:
					if open_map[(y / tile) * cols + x / tile] == 0:
						break
					buf.color(x, y, FLOOR_RAMP[0])
					buf.normal(x, y, Vector3(0.7, 0, 0.7))
					buf.color(x - 1, y, FLOOR_RAMP[3])
					y += 1 if hash2(x, y) % 3 else 0
					x += [-1, 0, 1, 1][hash2(y, x) % 4]
			elif roll % 9 == 1:
				for k in 3:
					var px := tx * tile + 2 + hash2(roll + k, 5) % (tile - 5)
					var py := ty * tile + 2 + hash2(roll + k, 6) % (tile - 5)
					buf.color(px, py, FLOOR_RAMP[4])
					buf.normal(px, py, Vector3(-0.6, -0.6, 0.6))
					buf.color(px + 1, py, FLOOR_RAMP[3])
					buf.normal(px + 1, py, Vector3(0.6, -0.4, 0.6))
					buf.color(px, py + 1, FLOOR_RAMP[0])
					buf.color(px + 1, py + 1, FLOOR_RAMP[0])


## Baked occlusion where the floor meets a wall, so walls sit rather than float.
static func _contact_shade(buf: Buf, open_map: PackedByteArray, cols: int, rows: int,
		tile: int) -> void:
	for ty in range(1, rows - 1):
		for tx in range(1, cols - 1):
			if open_map[ty * cols + tx] == 0:
				continue
			var n := open_map[(ty - 1) * cols + tx] == 0
			var w := open_map[ty * cols + tx - 1] == 0
			var e := open_map[ty * cols + tx + 1] == 0
			if not (n or w or e):
				continue
			for y in tile:
				for x in tile:
					var k := 1.0
					if n and y < 6:
						k = minf(k, 0.4 + 0.1 * y)
					if w and x < 4:
						k = minf(k, 0.5 + 0.12 * x)
					if e and x > tile - 5:
						k = minf(k, 0.5 + 0.12 * (tile - 1 - x))
					if k < 1.0:
						var i := ((ty * tile + y) * buf.w + tx * tile + x) * 4
						for j in 3:
							buf.rgba[i + j] = int(buf.rgba[i + j] * k)


## An iron grid. Its gaps are holes in the floor texture, so the far parallax
## planes slide past underneath it.
static func _grate(buf: Buf, x0: int, y0: int, size: int) -> void:
	for y in size:
		for x in size:
			var rim := mini(mini(x, y), mini(size - 1 - x, size - 1 - y))
			var bar := x % 6 < 2 or y % 6 < 2
			if rim < 3:
				buf.color(x0 + x, y0 + y, RAMPS.steel[2 if rim == 1 else 1])
				buf.normal(x0 + x, y0 + y, Vector3(0, -0.6 if y < size / 2 else 0.6, 1))
			elif bar:
				var lit := x % 6 == 0 or y % 6 == 0
				buf.color(x0 + x, y0 + y, RAMPS.steel[2 if lit else 0])
				buf.normal(x0 + x, y0 + y, Vector3(-0.5 if lit else 0.5, -0.3, 1))
			else:
				buf.color(x0 + x, y0 + y, Color(0, 0, 0, 0))


static func _split(buf: Buf, chunk: Vector2i) -> Array:
	var diffuse := buf.diffuse_image()
	var normal := Image.create_from_data(buf.w, buf.h, false, Image.FORMAT_RGBA8, buf.nrm)
	var out := []
	for y in range(0, buf.h, chunk.y):
		for x in range(0, buf.w, chunk.x):
			var part := Rect2i(x, y, mini(chunk.x, buf.w - x), mini(chunk.y, buf.h - y))
			var t := CanvasTexture.new()
			t.diffuse_texture = _tex(diffuse.get_region(part))
			t.normal_texture = _tex(normal.get_region(part))
			out.append({"tex": t, "pos": Vector2(x, y)})
	return out


# -------------------------------------------------------------- stone: walls

const WALL_TOP := 16
const WALL_FACE := 24

## One wall cell: a 16x16 roof of poche, plus a 24 px masonry facade when the
## cell to the south is open. Bits of `open`: 1 north, 2 east, 4 south, 8 west.
static func wall_cell(tx: int, ty: int, open: int, pilaster: bool) -> CanvasTexture:
	var south := (open & 4) != 0
	var buf := Buf.new(16, WALL_TOP + (WALL_FACE if south else 0))
	_wall_roof(buf, tx, ty, open)
	if south:
		_wall_face(buf, tx, ty, open)
		if pilaster:
			_pilaster(buf)
	return buf.texture()


static func _wall_roof(buf: Buf, tx: int, ty: int, open: int) -> void:
	for y in 16:
		for x in 16:
			var roll := h01(tx * 16 + x + 900, ty * 16 + y)
			buf.color(x, y, Palette.INK_1 if roll > 0.93 else Palette.INK_0)
			# Distance to the nearest exposed edge; only that edge catches light.
			var d := 99
			var n := UP
			if open & 1 and y < d:
				d = y
				n = Vector3(0, -0.8, 0.6)
			if open & 8 and x < d:
				d = x
				n = Vector3(-0.8, 0, 0.6)
			if open & 2 and 15 - x < d:
				d = 15 - x
				n = Vector3(0.8, 0, 0.6)
			if open & 4 and 15 - y < d:
				d = 15 - y
				n = Vector3(0, 0.5, 0.85)
			if d == 0:
				buf.color(x, y, FACE_RAMP[4 if roll > 0.35 else 3])
				buf.normal(x, y, n)
			elif d == 1:
				buf.color(x, y, FACE_RAMP[2 if roll > 0.3 else 1])
				buf.normal(x, y, n)
			elif d < 5 and roll > 0.35 + d * 0.13:
				buf.color(x, y, Palette.COBALT_0)


static func _wall_face(buf: Buf, tx: int, ty: int, open: int) -> void:
	for y in WALL_FACE:
		var gy := WALL_TOP + y
		for x in 16:
			var wx := tx * 16 + x
			var roll := h01(wx, ty * 40 + y)
			var step := 2
			var n := Vector3(0, 0.12, 1)
			if y < 2:                       # cornice
				step = 4 if y == 0 else 3
				n.y = -0.5 if y == 0 else 0.3
			elif y == 2 or y == 3 and roll > 0.5:
				step = 0
			elif y >= 21:                   # plinth
				step = 3 if y == 21 else 1
				n.y = -0.6 if y == 21 else 0.4
			else:
				var course := (y - 3) / 6
				var cy := (y - 3) % 6
				var off := wx + course * 7 + hash2(course, ty) % 5
				var brick := off / 13
				var bx := off % 13
				var tone := h01(brick * 5 + course, ty * 3 + course)
				step = 2 if tone > 0.3 else 1
				if cy == 0 or bx == 0:
					step = 0
				elif cy == 1:
					step += 1
					n.y = -0.7
				elif bx == 1:
					step += 1
					n.x = -0.7
				elif cy == 5:
					step = 1
					n.y = 0.7
				elif bx == 12:
					step = 1
					n.x = 0.7
				elif roll > 0.92:
					step -= 1
				elif roll < 0.06:
					step += 1
			var c := FACE_RAMP[step]
			# Damp climbs the lowest courses.
			var climb := 23 - y
			if climb < 7 and roll > 0.45 + climb * 0.08 and h01(wx / 5, ty + 300) > 0.4:
				c = MOSS[0 if roll < 0.8 else 1]
			# Square the corners off where the run ends.
			if open & 8 and x == 0:
				c = FACE_RAMP[3]
				n = Vector3(-0.8, 0, 0.6)
			elif open & 2 and x == 15:
				c = FACE_RAMP[1]
				n = Vector3(0.8, 0, 0.6)
			buf.color(x, gy, c)
			buf.normal(x, gy, n)


## Oxblood half-column with brass caps, standing proud of the masonry.
static func _pilaster(buf: Buf) -> void:
	for y in WALL_FACE:
		var cap := y < 4 or y > 20
		var hw := 5 if cap else 3
		for x in range(8 - hw, 8 + hw):
			var d := (x - 7.5) / hw
			var n := Vector3(d, -0.5 if y == 0 or y == 21 else 0.0, sqrt(maxf(1.0 - d * d, 0.05)))
			var step := clampi(int((0.55 - d * 0.75) * 3.4), 0, 3)
			var c: Color = RAMPS.brass[maxi(step - 1, 0)] if cap else RAMPS.crimson[step]
			if y == 3 or y == 20:
				c = Palette.INK_0
			buf.color(x, WALL_TOP + y, c)
			buf.normal(x, WALL_TOP + y, n)


## Ragged rock around the slab the room is cut from, with a cliff underneath.
## `hole` is left empty so the floor grates look down into the parallax.
static func rock_skirt(size: Vector2i, inner: Rect2i, hole: Rect2i) -> ImageTexture:
	var img := _blank(size.x, size.y)
	var n := noise_bytes(size.x + size.y, 4, 0.06, 5)
	var stride := size.x + size.y
	var rim := Color("5a1e78")
	for x in size.x:
		var inset := absi(x - size.x / 2) - inner.size.x / 2
		var pinch := maxi(inset, 0)
		var top := int(n[x] / 255.0 * 22.0) + pinch / 2
		var bottom := size.y - int(n[stride + x] / 255.0 * 34.0) - pinch * 2
		if inset > 26:
			continue
		img.fill_rect(Rect2i(x, top, 1, bottom - top), Palette.INK_0)
		img.set_pixel(x, top, rim)
		img.set_pixel(x, top + 1, Color("1c1434"))
		# The cliff: broken vertical strata, fading into the abyss.
		for y in range(inner.end.y, bottom):
			var deep := float(y - inner.end.y) / (size.y - inner.end.y)
			var column := (x + n[stride * 2 + x] / 24) / 9
			var seam := (x + n[stride * 2 + x] / 24) % 9
			var ledge := (y + hash2(column, 3) % 17) % 17
			var c := FACE_RAMP[2].lerp(Color("1c0a30"), minf(deep * 1.5, 1.0))
			if seam == 0 or ledge == 0:
				c = Palette.INK_0
			elif seam == 1 or ledge == 1:
				c = c.lightened(0.18)
			elif h01(column, y / 5) > 0.55:
				c = c.darkened(0.35)
			img.set_pixel(x, y, c.lerp(Palette.INK_0, deep * 0.7))
	img.fill_rect(hole, Color(0, 0, 0, 0))
	return _tex(img)


# ------------------------------------------------------------------- figures

## The Spark wizard. view: 0 toward the viewer, 1 side (facing right), 2 away.
static func wizard(view: int, stride: int) -> Dictionary:
	var r := Relief.new(24, 32)
	var cx := 11.0
	# Feet below the hem, or a robe floats.
	var lift := 1 if stride else 0
	r.ellipse(cx - 3, 29 - lift, 2.2, 1.6, 0, 1.5, "wood")
	r.ellipse(cx + 3, 28 + lift, 2.2, 1.6, 0, 1.5, "wood")
	for y in range(14, 28):
		var t := (y - 14) / 13.0
		r.row(y, cx, 4.2 + 2.6 * t * t + (0.6 if y > 25 else 0.0), 1, "robe")
	# Folds, a gold belt, and the clasp.
	for y in range(20, 28):
		r.put(int(cx) - 3 - (y - 20) / 6, y, 7.5, "robe", -1.0)
		r.put(int(cx) + 2 + (y - 20) / 5, y, 7.5, "robe", -1.0)
	r.row(19, cx, 4.8, 2.4, "brass")
	# Far arm, then the near arm reaching for the staff.
	r.ellipse(cx - 5, 17, 2.0, 3.4, 1, 2, "robe")
	r.ellipse(cx + 5, 17, 2.6, 2.4, 2, 2.5, "robe")
	r.ellipse(cx + 8, 17, 1.2, 1.2, 4, 1, "skin")
	# Pointed hood, its tip fallen to the back.
	var drift := [-1.5, -4.0, 1.5][view] as float
	for y in range(3, 15):
		var t := (y - 3) / 11.0
		var bend := drift * pow(1.0 - t, 1.6)
		r.row(y, cx + bend, 0.6 + 5.0 * pow(t, 0.8), 2.5, "robe", 0.35)
	if view != 2:
		var fx := cx + (2.0 if view == 1 else 0.0)
		r.ellipse(fx, 11, 3.0, 3.2, 8, 0.2, "ink")
		r.ellipse(fx, 13, 2.2, 1.3, 8.4, 0.4, "skin", -0.4)
		if view == 0:
			r.dots([Vector2i(int(fx) - 1, 11), Vector2i(int(fx) + 1, 11)], 9, "cyan", 1.0)
		else:
			r.dots([Vector2i(int(fx) + 1, 11)], 9, "cyan", 1.0)
	# The staff: the one bright point that finds you in a crowded room.
	for y in range(7, 30):
		r.put(20, y, 5, "wood", 0.6)
		r.put(21, y, 4.6, "wood", -0.6)
	r.dots([Vector2i(19, 6), Vector2i(22, 6), Vector2i(19, 7), Vector2i(22, 7)], 5, "brass")
	r.dots([Vector2i(20, 2), Vector2i(19, 3), Vector2i(22, 4), Vector2i(21, 5)], 6, "cyan", 0.0)
	r.dots([Vector2i(21, 2), Vector2i(19, 4), Vector2i(20, 5), Vector2i(22, 3)], 6, "cyan", 1.0)
	r.dots([Vector2i(20, 3), Vector2i(21, 3), Vector2i(20, 4), Vector2i(21, 4)], 6, "cyan", 3.0)
	return r.bake()


## The Beast, facing left. Low and lopsided: the hump sits back, the head juts
## forward, and nothing on it is symmetric.
static func beast(stride: int) -> Dictionary:
	var r := Relief.new(36, 30)
	var s := 1 if stride else 0
	# Far limbs.
	r.ellipse(14, 24 + s, 2.4, 3.2, 0, 1.5, "hide", -1.0)
	r.ellipse(29, 24 - s, 2.6, 3.4, 0, 1.5, "hide", -1.0)
	# Hindquarters, barrel, hump.
	r.ellipse(26, 18, 7, 7, 1, 5, "hide")
	r.ellipse(18, 18, 9, 6.6, 2, 5, "hide")
	r.ellipse(22, 11, 9, 7.4, 3, 6, "hide", 0.2)
	# Near limbs end in knuckles.
	r.ellipse(11, 21, 3.2, 5.4, 5, 3, "hide")
	r.ellipse(10, 26 - s, 3.4, 2.0, 6, 2, "hide", 0.6)
	r.ellipse(26, 24, 3.4, 4.0, 5, 2, "hide", -0.3)
	r.ellipse(25, 27 + s, 3.2, 1.6, 6, 1.5, "hide", 0.4)
	# Head, brow, and an underslung jaw.
	r.ellipse(8.5, 15, 6.4, 5.4, 8, 4, "hide", 0.2)
	r.ellipse(6.5, 18.5, 4.6, 2.4, 9, 2, "hide", -0.4)
	r.ellipse(6, 17, 4.4, 1.0, 11, 0.2, "ink")
	r.dots([Vector2i(3, 16), Vector2i(6, 17), Vector2i(9, 16)], 12, "bone", 1.0)
	r.dots([Vector2i(4, 18), Vector2i(8, 18)], 12, "bone", 0.0)
	r.dots([Vector2i(4, 13), Vector2i(5, 13), Vector2i(6, 13),
		Vector2i(9, 13), Vector2i(10, 13)], 12.5, "ink")
	r.dots([Vector2i(4, 14), Vector2i(9, 14)], 13, "amber", 0.0)
	r.dots([Vector2i(5, 14), Vector2i(10, 14)], 13, "amber", 2.0)
	# Broken spines down the hump.
	for p: Vector2i in [Vector2i(14, 5), Vector2i(19, 2), Vector2i(24, 2), Vector2i(29, 6)]:
		for k in 5:
			r.put(p.x + k / 3, p.y + k, 6 + k, "bone", -1.5 + k * 0.2)
			r.put(p.x + 1 + k / 3, p.y + k + 1, 6 + k, "bone", -2.0)
	return r.bake()


# ----------------------------------------------------------- fixtures, lights

## A brass collar around a teal shaft. Drawn as a raised kerb, 34x26.
static func exit_well() -> Dictionary:
	var buf := Buf.new(34, 28)
	var glow := _blank(34, 28)
	for y in 28:
		for x in 34:
			var dx := (x - 16.5) / 16.0
			var outer := Vector2(dx, (y - 11.0) / 10.0).length()
			var side := Vector2(dx, (y - 17.0) / 10.0).length()
			var hole := Vector2((x - 16.5) / 11.0, (y - 11.0) / 6.4).length()
			var a := atan2(y - 11.0, x - 16.5)
			if hole < 1.0:
				# The far wall of the shaft shows above, the light below.
				var deep := clampf((y - 4.6) / 13.0, 0.0, 1.0)
				var c := Palette.INK_0.lerp(Palette.CYAN_0, 0.35 + deep * 0.65)
				if (y + int(absf(x - 16.5) * 0.25)) % 4 == 0:
					c = c.darkened(0.45)
				if deep > 0.62:
					c = Palette.CYAN_1 if deep < 0.8 else Palette.CYAN_2
				buf.color(x, y, c)
				glow.set_pixel(x, y, Color(c, 0.9))
			elif outer < 1.0:
				var lit := clampi(int(1.7 - sin(a) * 1.4 - cos(a) * 0.8), 1, 3)
				if absf(sin(a * 6.0)) < 0.16:
					lit = 0                 # a dial: twelve cut marks
				if hole < 1.12:
					lit = 0
				buf.color(x, y, RAMPS.brass[lit])
				buf.normal(x, y, Vector3(cos(a) * 0.6, sin(a) * 0.6, 0.7))
			elif side < 1.0 and y > 11:
				var step := clampi(int(2.4 - absf(dx + 0.3) * 2.6), 0, 2)
				buf.color(x, y, RAMPS.brass[step] if (x + 1) % 6 else RAMPS.brass[0])
				buf.normal(x, y, Vector3(dx, 0.7, 0.5))
	return {"tex": buf.texture(), "glow": _tex(glow)}


## A column of light standing in the well. Additive.
static func light_shaft(w: int, h: int) -> ImageTexture:
	var img := _blank(w, h)
	for y in h:
		var up := 1.0 - float(y) / h
		for x in w:
			var d := absf(x - (w - 1) * 0.5) / (w * 0.5)
			var a := (1.0 - d * d) * (1.0 - up) * (1.0 - up) * 0.7
			var ray := 1.0 if (x * 7) % 5 < 3 else 0.6
			img.set_pixel(x, y, Color(Palette.CYAN_1, a * ray))
	return _tex(img)


static func torch_sconce() -> CanvasTexture:
	var r := Relief.new(10, 14)
	for y in range(2, 5):
		r.row(y, 4.5, 3.5 - (y - 2) * 0.5, 2, "brass")
	for y in range(5, 11):
		r.row(y, 4.5, 1.5, 1, "wood")
	r.row(7, 4.5, 2.5, 2, "brass")
	r.row(11, 4.5, 1.5, 1, "brass")
	return r.bake().tex


## Flame frames, drawn unshaded.
static func flames(w: int, h: int, count: int) -> Array[ImageTexture]:
	var out: Array[ImageTexture] = []
	for f in count:
		var img := _blank(w, h)
		for y in h:
			var t := 1.0 - float(y) / (h - 1)     # 0 at the wick, 1 at the tip
			var body := sin(minf(t * 1.5 + 0.35, PI)) * (1.0 - t * 0.55)
			var sway := sin(t * 4.0 + f * TAU / count) * t * w * 0.16
			for x in w:
				var d := absf(x - (w - 1) * 0.5 - sway) / (w * 0.5)
				var heat := body - d + (h01(x + f * 31, y) - 0.5) * 0.28 * t
				if heat > 0.62:
					img.set_pixel(x, y, Palette.AMBER_3)
				elif heat > 0.38:
					img.set_pixel(x, y, Palette.AMBER_2)
				elif heat > 0.18:
					img.set_pixel(x, y, Palette.AMBER_1)
				elif heat > 0.02:
					img.set_pixel(x, y, Palette.AMBER_0)
		out.append(_tex(img))
	return out


## Radial falloff for PointLight2D, also used additively for bloom.
static func radial_light(size: int) -> ImageTexture:
	var img := _blank(size, size)
	var c := (size - 1) * 0.5
	for y in size:
		for x in size:
			var d := minf(Vector2(x - c, y - c).length() / c, 1.0)
			var v := (1.0 - d) * (1.0 - d) * (1.0 + 0.8 * d)
			img.set_pixel(x, y, Color(v, v, v, 1.0))
	return _tex(img)


static func shadow(w: int, h: int) -> ImageTexture:
	var img := _blank(w, h)
	for y in h:
		for x in w:
			var d := Vector2((x - (w - 1) * 0.5) / (w * 0.5), (y - (h - 1) * 0.5) / (h * 0.5)).length()
			if d < 1.0:
				img.set_pixel(x, y, Color(0.01, 0.01, 0.03, 0.72 if d < 0.7 else 0.42))
	return _tex(img)


static func bolt_orb() -> ImageTexture:
	var img := _blank(9, 9)
	for y in 9:
		for x in 9:
			var d := Vector2(x - 4, y - 4).length()
			if d < 1.6:
				img.set_pixel(x, y, Color.WHITE)
			elif d < 2.9:
				img.set_pixel(x, y, Palette.CYAN_2)
			elif d < 4.0:
				img.set_pixel(x, y, Palette.CYAN_1)
			elif d < 4.6 and (x + y) % 2 == 0:
				img.set_pixel(x, y, Palette.CYAN_0)
	return _tex(img)


## The warded doorway, one cell deep: 12 px wide, 16 px of top and 24 of face.
static func ward_slab(flaring: bool, frame: int) -> ImageTexture:
	var img := _blank(12, 40)
	var dark := Palette.CYAN_1 if flaring else Palette.AMBER_0
	var mid := Palette.CYAN_2 if flaring else Palette.AMBER_1
	var hot := Color.WHITE if flaring else Palette.AMBER_2
	for y in 40:
		for x in 12:
			var u := posmod(x + y + frame * 2, 8)
			var v := posmod(x - y + frame * 2, 8)
			var edge := x == 0 or x == 11
			var a := 0.34 if y < 16 else 0.46
			var c := dark
			if u == 0 and v == 0:
				c = hot
				a = 1.0
			elif u == 0 or v == 0:
				c = mid
				a = 0.9
			if edge:
				c = hot if (y + frame) % 5 == 0 else mid
				a = 1.0
			elif flaring:
				a = maxf(a, 0.75)
			img.set_pixel(x, y, Color(c, a))
	return _tex(img)


# ------------------------------------------------------------- sprite stacks

## A stack strip under construction: `count` square slices side by side, slice 0
## on the floor. Perimeter pixels lean outward, which is the only face of a
## slice you ever see once the next one is laid on top.
class Strip:
	var size: int
	var count: int
	var buf: Buf
	var glow: Image

	func _init(slice_size: int, slice_count: int) -> void:
		size = slice_size
		count = slice_count
		buf = Buf.new(size * count, size)
		glow = Image.create_empty(size * count, size, false, Image.FORMAT_RGBA8)

	func px(i: int, x: int, y: int, c: Color, lit := false) -> void:
		if x < 0 or y < 0 or x >= size or y >= size:
			return
		buf.color(i * size + x, y, c)
		glow.set_pixel(i * size + x, y, c if lit else Color(0, 0, 0, 0))

	func rect(i: int, r: Rect2i, c: Color, lit := false) -> void:
		for y in range(r.position.y, r.end.y):
			for x in range(r.position.x, r.end.x):
				px(i, x, y, c, lit)

	## A ring from r0 to r1. `flutes` darkens that many vertical grooves.
	func disc(i: int, r0: float, r1: float, c: Color, flutes := 0, lit := false) -> void:
		var m := (size - 1) * 0.5
		for y in size:
			for x in size:
				var p := Vector2(x - m, y - m)
				var d := p.length()
				if d >= r0 and d <= r1:
					var groove := flutes > 0 and d > r1 - 1.5 and cos(p.angle() * flutes) < -0.35
					px(i, x, y, c.darkened(0.45) if groove else c, lit)

	func finish() -> Dictionary:
		var m := (size - 1) * 0.5
		for i in count:
			for y in size:
				for x in size:
					if _solid(i, x, y) and not (_solid(i, x - 1, y) and _solid(i, x + 1, y)
							and _solid(i, x, y - 1) and _solid(i, x, y + 1)):
						var out := Vector2(x - m, y - m).normalized()
						buf.normal(i * size + x, y, Vector3(out.x, out.y, 0.55))
		return {
			"tex": buf.texture(),
			"glow": ImageTexture.create_from_image(glow),
			"slices": count,
			"size": size,
		}

	func _solid(i: int, x: int, y: int) -> bool:
		return x >= 0 and y >= 0 and x < size and y < size \
			and buf.rgba[(y * buf.w + i * size + x) * 4 + 3] > 0


static func brazier_stack() -> Dictionary:
	var s := Strip.new(18, 14)
	var iron: Array = RAMPS.steel
	var brass: Array = RAMPS.brass
	s.disc(0, 0, 6.5, iron[0])
	s.disc(1, 4, 6.5, iron[1])
	for i in range(1, 7):
		for leg in 3:
			var at := Vector2.from_angle(leg * TAU / 3) * (5.5 - i * 0.55) + Vector2(8, 8)
			s.rect(i, Rect2i(roundi(at.x), roundi(at.y), 2, 2), iron[2] if i % 2 else iron[1])
		s.disc(i, 0, 1.6, iron[1])
	for i in range(7, 13):
		s.disc(i, 0, 4.6 + (i - 7) * 0.65, iron[1] if i < 9 else brass[1], 9)
	s.disc(12, 6.4, 8.6, brass[3], 6)
	s.disc(13, 6.8, 8.4, brass[2], 6)
	for y in range(4, 14):
		for x in range(4, 14):
			if Vector2(x - 8.5, y - 8.5).length() < 5.6:
				var heat := h01(x + 5, y + 77)
				var c := Palette.AMBER_2 if heat > 0.62 else (
					Palette.AMBER_1 if heat > 0.3 else Palette.CRIMSON_2)
				s.px(12, x, y, c, true)
	return s.finish()


static func pylon_stack() -> Dictionary:
	var s := Strip.new(14, 28)
	var brass: Array = RAMPS.brass
	var blood: Array = RAMPS.crimson
	for i in 3:
		s.rect(i, Rect2i(1, 1, 12, 12), blood[0] if i == 0 else blood[1])
	s.rect(3, Rect2i(2, 2, 10, 10), blood[2])
	for i in range(4, 21):
		s.disc(i, 0, 3.7, brass[1] if i % 5 else brass[2], 4)
	for i in [8, 9, 15, 16]:
		s.disc(i, 0, 5.2, brass[2] if i % 2 else brass[1], 6)
	s.disc(20, 0, 5.4, brass[2], 6)
	s.disc(21, 0, 6.0, brass[3], 6)
	s.disc(22, 0, 5.2, brass[1])
	# The eye: four prongs holding an amber cabochon.
	for i in range(23, 27):
		s.disc(i, 0, 2.9 if i < 26 else 1.8, Palette.AMBER_2 if i < 25 else Palette.AMBER_3, 0, true)
	for i in range(23, 26):
		for q in 4:
			var at := Vector2.from_angle(q * TAU / 4 + 0.785) * 4.4 + Vector2(6.5, 6.5)
			s.px(i, roundi(at.x), roundi(at.y), brass[3])
	s.disc(27, 0, 0.8, Color.WHITE, 0, true)
	return s.finish()


## Plate armour bolted to a turntable. It faces +x at rotation 0; the barrel is
## what makes the rotation read. Dormant until M2: only the visor is awake.
static func sentry_stack() -> Dictionary:
	var s := Strip.new(26, 26)
	var steel: Array = RAMPS.steel
	var brass: Array = RAMPS.brass
	for i in 3:
		s.disc(i, 0, 10.0 - i * 0.6, steel[0] if i == 0 else steel[1], 8)
	s.disc(3, 0, 7.0, brass[1], 10)
	for i in range(4, 14):
		s.disc(i, 0, 5.4 + (i - 4) * 0.16, steel[1] if i % 4 else steel[2])
		s.rect(i, Rect2i(17, 11, 2, 4), brass[1] if i < 12 else brass[2])
	# Pauldrons ride on either side of the turning axis, wider than the base.
	for i in range(11, 17):
		var grow := 1 if i in [12, 13, 14, 15] else 0
		s.rect(i, Rect2i(8, 2 - grow + 1, 10, 6), steel[2] if i > 13 else steel[1])
		s.rect(i, Rect2i(8, 18 + grow - 1, 10, 6), steel[2] if i > 13 else steel[1])
		s.disc(i, 0, 7.0, steel[1])
	s.rect(16, Rect2i(9, 3, 8, 4), steel[3])
	s.rect(16, Rect2i(9, 19, 8, 4), steel[3])
	# The barrel.
	for i in range(11, 14):
		s.rect(i, Rect2i(18, 12 if i == 12 else 12, 8, 2), steel[3] if i == 13 else steel[1])
	s.rect(12, Rect2i(24, 11, 2, 4), brass[2])
	# Helm, visor slit, crest.
	for i in range(17, 23):
		s.disc(i, 0, 5.6 - maxi(i - 20, 0) * 1.1, steel[2] if i % 2 else steel[1])
	for i in [19, 20]:
		for y in range(9, 17):
			s.px(i, 18 if absi(y * 2 - 25) < 5 else 17, y, Palette.CYAN_1, true)
	for i in range(22, 26):
		s.rect(i, Rect2i(8 + (i - 22), 12, 9 - (i - 22) * 2, 2), brass[2] if i < 25 else brass[3])
	return s.finish()


# ------------------------------------------------------------------ parallax

## Plane 0.30: night over the abyss - a cobalt moon and gothic spires.
static func far_plane(w: int, h: int, moon: Vector2) -> ImageTexture:
	var img := _blank(w, h)
	for y in h:
		var t := float(y) / h
		var c := Palette.INK_0.lerp(Color("0c1836"), smoothstep(0.0, 0.45, t))
		img.fill_rect(Rect2i(0, y, w, 1), c.lerp(Color("240838"), smoothstep(0.45, 1.0, t)))
	for k in 120:
		var tint := Palette.ASH_0 if k % 3 else Palette.ASH_1
		img.set_pixel(hash2(k, 1) % w, hash2(k, 2) % (h * 2 / 3), tint)
	# Moon, halo first.
	for y in range(maxi(0, int(moon.y) - 64), mini(h, int(moon.y) + 64)):
		for x in range(maxi(0, int(moon.x) - 64), mini(w, int(moon.x) + 64)):
			var p := Vector2(x, y) - moon
			var d := p.length()
			if d < 16.0:
				var lit := (-p.x * 0.5 - p.y * 0.7) / 16.0 + 0.4
				var c := Palette.COBALT_2.lerp(Palette.ASH_1, clampf(lit, 0.0, 1.0))
				var crater := h01(int(p.x + 40) / 4, int(p.y + 40) / 3)
				if crater > 0.74:
					c = c.darkened(0.25)
				img.set_pixel(x, y, c)
			elif d < 64.0:
				var k := pow(1.0 - (d - 16.0) / 48.0, 2.0) * 0.55
				img.set_pixel(x, y, img.get_pixel(x, y).lerp(Palette.COBALT_1, k))
	# Spires in two ranks; the nearer rank is darker.
	for rank in 2:
		var x := -8
		var k := rank * 50
		while x < w:
			var tw := 9 + hash2(k, 11) % 12 + rank * 4
			var top := 34 + hash2(k, 12) % 84 + rank * 36
			_spire(img, x + tw / 2, tw / 2, top, rank, k)
			x += tw + hash2(k, 13) % (22 if rank else 14)
			k += 1
	return _tex(img)


static func _spire(img: Image, cx: int, hw: int, top: int, rank: int, k: int) -> void:
	var body := Color("101a3a") if rank == 0 else Color("080c1c")
	var edge := Color("2a3f78") if rank == 0 else Color("1c2450")
	var roof := hw * 4
	for y in range(top - 6, img.get_height()):
		var half := 0
		if y >= top:
			half = mini((y - top) * hw / roof, hw) if y - top < roof else hw
			if y - top >= roof:
				half += (y - top - roof) / 34     # buttresses
			if absi(y - top - roof) < 2:
				half += 2                          # corbel
		img.fill_rect(Rect2i(cx - half, y, half * 2 + 1, 1), body)
		if cx - half >= 0 and cx - half < img.get_width():
			img.set_pixel(cx - half, y, edge)
	for n in 4:
		var wy := top + roof + 8 + n * 15
		if hash2(k, 60 + n) % 3 == 0 and wy < img.get_height() - 4 \
				and cx >= 0 and cx < img.get_width():
			img.fill_rect(Rect2i(cx, wy, 1, 3), Palette.AMBER_0 if n % 2 else Palette.AMBER_1)


## Plane 0.55: arcane cloud banks and magenta-rimmed crags adrift in the abyss.
static func mid_plane(w: int, h: int, crags: Array) -> ImageTexture:
	var buf := PackedByteArray()
	buf.resize(w * h * 4)
	var n := noise_bytes(w, h * 2, 0.018, 33)
	var low := Palette.UV_0
	var high := Palette.UV_1
	for y in h:
		for x in w:
			var v := n[y * 2 * w + x]           # sampled twice as fast in y: flat banks
			if v > 148:
				var i := (y * w + x) * 4
				var c := high if v > 196 else low
				buf[i] = c.r8
				buf[i + 1] = c.g8
				buf[i + 2] = c.b8
				buf[i + 3] = 34 + mini((v - 148) / 12, 5) * 18
	var img := Image.create_from_data(w, h, false, Image.FORMAT_RGBA8, buf)
	for k in crags.size():
		_crag(img, crags[k], k)
	return _tex(img)


static func _crag(img: Image, r: Rect2i, k: int) -> void:
	for x in range(maxi(r.position.x, 0), mini(r.end.x, img.get_width())):
		var u := (x - r.position.x) * 2.0 / r.size.x - 1.0
		var hull := 1.0 - u * u
		var jag := 0.55 + 0.45 * h01(x / 5, k) + 0.12 * h01(x, k + 9)
		var mid := r.position.y + r.size.y * 2 / 5
		var top := mid - int(hull * jag * r.size.y * 0.4)
		var bottom := mid + int(hull * (0.45 + 0.6 * h01(x / 7, k + 30)) * r.size.y * 0.6)
		for y in range(maxi(top, 0), mini(bottom, img.get_height())):
			var d := y - top
			var c := Color("0e0818")
			if d == 0:
				c = Palette.MAGENTA
			elif d == 1:
				c = Palette.UV_1
			elif d < 5 + hash2(x / 3, k) % 6:
				c = Palette.UV_0 if (x + y) % 2 else Color("2a0a40")
			elif h01(x / 4, y / 6) > 0.8:
				c = Color("1a0c2a")
			img.set_pixel(x, y, c)


## Plane 1.18: a clump of canopy, silhouetted, its upper leaves catching violet.
static func canopy(w: int, h: int, plant_seed: int) -> ImageTexture:
	var img := _blank(w, h)
	var n := w * h / 46
	for k in n:
		var a := h01(k, plant_seed) * TAU
		var d := sqrt(h01(k + 500, plant_seed))
		var at := Vector2(w * 0.5 + cos(a) * d * (w * 0.5 - 7), h * 0.5 + sin(a) * d * (h * 0.5 - 6))
		var dir := Vector2.from_angle(a + (h01(k, plant_seed + 1) - 0.5) * 1.6)
		var size := 4 + hash2(k, plant_seed + 2) % 4
		for s in range(-size, size + 1):
			var wide := int((1.0 - absf(float(s) / size)) * 2.6)
			for c in range(-wide, wide + 1):
				var p := at + dir * s + dir.orthogonal() * c
				var x := roundi(p.x)
				var y := roundi(p.y)
				if x >= 0 and y >= 0 and x < w and y < h:
					var lit := c == -wide and dir.x * dir.x > 0.3 and d > 0.75
					img.set_pixel(x, y, Color("2a1248") if lit else Color("05060a"))
	return _tex(img)


static func firefly() -> ImageTexture:
	var img := _blank(5, 5)
	for y in 5:
		for x in 5:
			var d := absi(x - 2) + absi(y - 2)
			if d < 3:
				img.set_pixel(x, y, [Palette.AMBER_3, Color(Palette.AMBER_2, 0.7),
					Color(Palette.AMBER_1, 0.25)][d])
	return _tex(img)


## Seamless value noise for the mist.
static func mist_noise() -> ImageTexture:
	var n := FastNoiseLite.new()
	n.seed = 11
	n.frequency = 0.035
	n.fractal_octaves = 3
	var img := n.get_seamless_image(128, 128, false, false, 0.2, true)
	img.convert(Image.FORMAT_L8)
	return _tex(img)


# ---------------------------------------------------------------------- text

## White 6x5 cells, one per character of GLYPHS.
static func font_atlas() -> ImageTexture:
	var img := _blank(FONT.size() * 6, 5)
	for g in FONT.size():
		for i in 25:
			if FONT[g] >> (24 - i) & 1:
				img.set_pixel(g * 6 + i % 5, i / 5, Color.WHITE)
	return _tex(img)


## A carved hex digit: lit strokes over a one-pixel dark offset.
static func rune(digit: int) -> ImageTexture:
	var img := _blank(6, 6)
	var bits := FONT[GLYPHS.find("0123456789ABCDEF"[digit])]
	for pass_ in 2:
		for i in 25:
			if bits >> (24 - i) & 1:
				var at := Vector2i(i % 5, i / 5) + (Vector2i.ONE if pass_ == 0 else Vector2i.ZERO)
				img.set_pixel(at.x, at.y, Palette.INK_0 if pass_ == 0 else Palette.HACKER_GREEN_0)
	return _tex(img)
