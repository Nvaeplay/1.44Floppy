extends Node3D
## The same wizard as a low-poly mesh, built in code. Meshes, texture and
## materials are made once and shared by every instance; only nodes are per wizard.
##
## Vertex colour is the ink, stored as sRGB. Its alpha says how much of the
## embroidered cloak texture to use instead.

const Design := preload("res://rig_bench/scripts/wizard_design.gd")
const TOON := preload("res://rig_bench/shaders/toon_ink_3d.gdshader")
const OUTLINE := preload("res://rig_bench/shaders/ink_outline_hull.gdshader")

const CLOAK_SEGMENTS := 32
const TEXTURE_SIZE := Vector2i(1024, 512)


class Sculpt:
	var pts := PackedVector3Array()
	var nrm := PackedVector3Array()
	var col := PackedColorArray()
	var uv := PackedVector2Array()
	var idx := PackedInt32Array()

	func tri(a: int, b: int, c: int) -> void:
		var ab := pts[b] - pts[a]
		var ac := pts[c] - pts[a]
		if ab.cross(ac).length_squared() > 1e-12:
			idx.append_array([a, b, c])

	## Joins closed rings (last point repeats the first) into a surface that faces
	## out when the rings climb. Normals come from the neighbouring points.
	func loft(rings: Array[PackedVector3Array], colours: PackedColorArray, uvs := PackedVector2Array()) -> void:
		var cols := rings[0].size()
		var first := pts.size()
		for r in rings.size():
			var low := rings[maxi(r - 1, 0)]
			var high := rings[mini(r + 1, rings.size() - 1)]
			for c in cols:
				var before := cols - 2 if c == 0 else c - 1
				var after := 1 if c == cols - 1 else c + 1
				var across := rings[r][after] - rings[r][before]
				if across.length_squared() < 1e-10:
					across = low[after] - low[before] if r > 0 else high[after] - high[before]
				pts.append(rings[r][c])
				nrm.append(across.cross(high[c] - low[c]).normalized())
				col.append(colours[r])
				uv.append(uvs[r * cols + c] if not uvs.is_empty() else Vector2.ZERO)
		for r in rings.size() - 1:
			for c in cols - 1:
				var a := first + r * cols + c
				tri(a, a + cols, a + 1)
				tri(a + 1, a + cols, a + cols + 1)

	func tube(path: PackedVector3Array, radii: Array[float], segments: int, dark: Color, light: Color,
			floor_y := -INF) -> void:
		var rings: Array[PackedVector3Array] = []
		var colours := PackedColorArray()
		var u := Vector3.ZERO
		for i in path.size():
			var along := (path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]).normalized()
			# Carry the frame along the path, so a bend never twists the tube.
			if i == 0:
				u = Vector3.RIGHT if absf(along.x) < 0.8 else Vector3.UP
			u = (u - along * u.dot(along)).normalized()
			var v := u.cross(along)
			var ring := PackedVector3Array()
			for s in segments + 1:
				var a := (s % segments) * TAU / segments
				var p := path[i] + (u * sin(a) + v * cos(a)) * radii[i]
				p.y = maxf(p.y, floor_y)
				ring.append(p)
			rings.append(ring)
			colours.append(Color(dark.lerp(light, float(i) / (path.size() - 1)), 0.0))
		loft(rings, colours)

	func facet(a: Vector3, b: Vector3, c: Vector3, colour: Color) -> void:
		var first := pts.size()
		var n := (c - a).cross(b - a).normalized()
		for p: Vector3 in [a, b, c]:
			pts.append(p)
			nrm.append(n)
			col.append(Color(colour, 0.0))
			uv.append(Vector2.ZERO)
		tri(first, first + 1, first + 2)

	func to_mesh(material: Material) -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		arrays[Mesh.ARRAY_NORMAL] = nrm
		arrays[Mesh.ARRAY_COLOR] = col
		arrays[Mesh.ARRAY_TEX_UV] = uv
		arrays[Mesh.ARRAY_INDEX] = idx
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(0, material)
		return mesh


static var _kit := {}

var cloak: MeshInstance3D
var boots: Array[MeshInstance3D] = []
var head: Node3D
var hat_tip: MeshInstance3D
var eyes: MeshInstance3D
var staff: Node3D
var crystal: MeshInstance3D


func _init() -> void:
	var kit := shared_kit()
	cloak = _piece(self, "Cloak", kit.cloak)
	for i in 2:
		boots.append(_piece(self, "Boot%d" % i, kit.boot))
	head = _piece(self, "Head", kit.head)
	eyes = _piece(head, "Eyes", kit.eyes)
	eyes.position.y = Design.EYE_Y - Design.HEAD_Y
	hat_tip = _piece(head, "HatTip", kit.tip)
	hat_tip.position = Design.joint() - Vector3.UP * Design.HEAD_Y
	staff = _piece(self, "Staff", kit.staff)
	crystal = _piece(staff, "Crystal", kit.crystal)
	crystal.position.y = Design.CRYSTAL_Y - Design.GRIP_Y


static func shared_kit() -> Dictionary:
	if _kit.is_empty():
		var outline := ShaderMaterial.new()
		outline.shader = OUTLINE
		outline.set_shader_parameter("ink", Design.INK)
		var cloth := ShaderMaterial.new()
		cloth.shader = TOON
		cloth.next_pass = outline
		var image := paint_cloak()
		image.generate_mipmaps()
		cloth.set_shader_parameter("ink_tex", ImageTexture.create_from_image(image))
		cloth.set_shader_parameter("warm_rim", Design.LANTERN)
		cloth.set_shader_parameter("cool_rim", Design.CYAN_LIGHT)
		var glow := ShaderMaterial.new()
		glow.shader = TOON
		glow.set_shader_parameter("glow", 1.8)
		_kit = {
			cloth = cloth, outline = outline, glow = glow, image = image,
			cloak = _sculpt_cloak().to_mesh(cloth),
			boot = _sculpt_boot().to_mesh(cloth),
			head = _sculpt_head().to_mesh(cloth),
			tip = _sculpt_tip().to_mesh(cloth),
			staff = _sculpt_staff().to_mesh(cloth),
			eyes = _sculpt_eyes().to_mesh(glow),
			crystal = _sculpt_crystal().to_mesh(glow),
		}
	return _kit


static func _piece(parent: Node, title: String, mesh: Mesh) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.name = title
	n.mesh = mesh
	parent.add_child(n)
	return n


func mesh_instances() -> Array[MeshInstance3D]:
	var out: Array[MeshInstance3D] = []
	for n in find_children("*", "MeshInstance3D", true, false):
		out.append(n)
	return out


func triangle_count() -> int:
	var n := 0
	for m in mesh_instances():
		n += (m.mesh as ArrayMesh).surface_get_array_index_len(0) / 3
	return n


# ------------------------------------------------------------------- sculpting

static func _ring(centre: Vector3, segments: int, radius: Callable, lift := Callable()) -> PackedVector3Array:
	var ring := PackedVector3Array()
	for s in segments + 1:
		var a := (s % segments) * TAU / segments
		var r: float = radius.call(a)
		ring.append(centre + Vector3(sin(a) * r, lift.call(a) if lift.is_valid() else 0.0, cos(a) * r))
	return ring


static func _sculpt_cloak() -> Sculpt:
	const ROWS: Array[float] = [0.0, 0.14, 0.36, 0.66, 1.0]
	var g := Sculpt.new()
	var rings: Array[PackedVector3Array] = []
	var colours := PackedColorArray()
	var uvs := PackedVector2Array()
	for r in ROWS.size() + 1:
		var collar := r == ROWS.size()
		var y := Design.COLLAR_Y if collar else lerpf(Design.HEM_Y, Design.SHOULDER_Y, ROWS[r])
		# The neckline scoops down in front, or the shoulders would bury the face.
		var scoop := 0.130 if collar else (0.075 if r == ROWS.size() - 1 else 0.0)
		rings.append(_ring(Vector3.UP * y, CLOAK_SEGMENTS, func(a: float) -> float:
			return Design.COLLAR_R if collar else Design.cloak_radius(ROWS[r], a),
			func(a: float) -> float: return -scoop * smoothstep(0.50, 0.88, cos(a))))
		colours.append(Color.WHITE)
		for s in CLOAK_SEGMENTS + 1:
			uvs.append(Vector2(float(s) / CLOAK_SEGMENTS, _texture_v(rings[r][s].y)))
	g.loft(rings, colours, uvs)

	for path: Array[Vector3] in [Design.SLEEVE_R_PATH, Design.SLEEVE_L_PATH]:
		g.tube(PackedVector3Array(path), Design.SLEEVE_RADII, 10, Design.CLOAK_DARK, Design.CLOAK_LIGHT)
		# A gold cuff, then a dark cap that reads as the hollow of the bell.
		var along := (path[2] - path[1]).normalized()
		var wide := Design.SLEEVE_RADII[2]
		g.tube(PackedVector3Array([path[2], path[2] + along * 0.018]), [wide, wide * 0.97], 10, Design.GOLD, Design.GOLD)
		g.tube(PackedVector3Array([path[2] + along * 0.018, path[2] + along * 0.019]), [wide * 0.97, 0.0], 10,
			Design.CLOAK_SHADOW, Design.CLOAK_SHADOW)
	g.tube(PackedVector3Array([Design.HAND - Vector3.UP * 0.04, Design.HAND, Design.HAND + Vector3.UP * 0.04]),
		[0.0, Design.HAND_R, 0.0], 6, Design.BOOT_DARK, Design.BOOT_LIGHT)
	return g


static func _sculpt_boot() -> Sculpt:
	var g := Sculpt.new()
	g.tube(PackedVector3Array([Vector3(0.0, 0.050, -0.065), Vector3(0.0, 0.052, -0.045), Vector3(0.0, 0.045, 0.030),
		Vector3(0.0, 0.034, 0.080), Vector3(0.0, 0.026, 0.105)]),
		[0.0, 0.052, 0.050, 0.036, 0.0], 8, Design.BOOT_LIGHT, Design.BOOT_DARK, 0.0)
	return g


## Face, and the hat up to its joint, about the head pivot.
static func _sculpt_head() -> Sculpt:
	var g := Sculpt.new()
	var face := Vector3.UP * (Design.FACE_Y - Design.HEAD_Y)
	var path := PackedVector3Array()
	var radii: Array[float] = []
	for i in 6:
		var a := i * PI / 5.0
		path.append(face - Vector3.UP * cos(a) * Design.FACE_R)
		radii.append(sin(a) * Design.FACE_R if i % 5 else 0.0)
	g.tube(path, radii, 10, Design.CLOAK_SHADOW, Design.CLOAK_SHADOW)

	# One sheet: under the brim, round its edge, over the top and up the crown.
	const SEG := 24
	var up := Vector3.UP * (Design.BRIM_Y - Design.HEAD_Y)
	var full := func(a: float) -> float: return Design.brim_lift(a, 1.0)
	var rings: Array[PackedVector3Array] = [
		_ring(up - Vector3.UP * 0.010, SEG, func(_a: float) -> float: return Design.FACE_R * 0.8),
		_ring(up - Vector3.UP * 0.008, SEG, func(_a: float) -> float: return Design.BRIM_R * 0.97, full),
		_ring(up + Vector3.UP * 0.006, SEG, func(_a: float) -> float: return Design.BRIM_R, full),
		_ring(up + Vector3.UP * 0.012, SEG, func(_a: float) -> float: return Design.CROWN_R * 1.03),
		_ring(up + Vector3.UP * 0.014, SEG, func(_a: float) -> float: return Design.CROWN_R)]
	var inks: Array[Color] = [Design.CLOAK_SHADOW, Design.CLOAK_SHADOW, Design.CLOAK_LIGHT, Design.CLOAK_MID, Design.GOLD]
	const BAND := 0.040
	var rise := Design.JOINT_Y - Design.BRIM_Y
	for step: Array in [[BAND / rise, Design.GOLD], [BAND / rise + 0.02, Design.CLOAK_MID],
			[0.62, Design.CLOAK_MID], [1.0, Design.CLOAK_LIGHT]]:
		var k: float = step[0]
		var r := lerpf(Design.CROWN_R, Design.JOINT_R, pow(k, 0.8))
		rings.append(_ring(up + Vector3.UP * rise * k + Design.TIP_DIR * Design.JOINT_OFFSET * k * k, SEG,
			func(_a: float) -> float: return r))
		inks.append(step[1])
	var colours := PackedColorArray()
	for ink in inks:
		colours.append(Color(ink, 0.0))
	g.loft(rings, colours)
	return g


static func _sculpt_tip() -> Sculpt:
	var g := Sculpt.new()
	g.tube(Design.tip_path(), Design.TIP_RADII, 12, Design.CLOAK_LIGHT, Design.CLOAK_MID)
	return g


static func _sculpt_staff() -> Sculpt:
	var g := Sculpt.new()
	g.tube(Design.shaft_path(), Design.shaft_radii(), 6, Design.WOOD_DARK, Design.WOOD_LIGHT)
	for i in 3:
		g.tube(Design.prong_path(i), Design.PRONG_RADII, 4, Design.WOOD_LIGHT, Design.WOOD_DARK)
	return g


## Warm discs on the face, drawn about y = 0 so a blink is a squash.
static func _sculpt_eyes() -> Sculpt:
	var g := Sculpt.new()
	var drop := Design.EYE_Y - Design.FACE_Y
	var ring := sqrt(Design.FACE_R * Design.FACE_R - drop * drop) + 0.006
	for side: float in [-1.0, 1.0]:
		var a := side * Design.EYE_ANGLE
		var out := Vector3(sin(a), 0.0, cos(a))
		var across := Vector3(cos(a), 0.0, -sin(a))
		var c := out * ring
		for part: Array in [[0.017, 0.024, Design.EYE_WARM, 0.0], [0.007, 0.013, Design.INK, 0.002]]:
			for i in 6:
				var p := PI / 3.0 * i
				var q := PI / 3.0 * (i + 1)
				var at: Vector3 = c + out * part[3]
				g.facet(at, at + across * sin(p) * part[0] + Vector3.UP * cos(p) * part[1],
					at + across * sin(q) * part[0] + Vector3.UP * cos(q) * part[1], part[2])
	return g


static func _sculpt_crystal() -> Sculpt:
	var g := Sculpt.new()
	var top := Vector3.UP * Design.CRYSTAL_HALF
	for i in 6:
		var a := i * PI / 3.0
		var b := (i + 1) * PI / 3.0
		var p := Vector3(sin(a), 0.0, cos(a)) * Design.CRYSTAL_R
		var q := Vector3(sin(b), 0.0, cos(b)) * Design.CRYSTAL_R
		g.facet(p, top, q, [Design.CYAN_LIGHT, Design.CYAN_CORE, Design.CYAN][i % 3])
		g.facet(q, -top, p, [Design.CYAN, Design.CYAN_LIGHT, Design.CYAN][i % 3])
	return g


# -------------------------------------------------------------- cloak painting
# The picture wraps once round: u = angle / TAU, so the back emblem is centred.

static func _texture_v(y: float) -> float:
	return 1.0 - (y - Design.HEM_Y) / (Design.COLLAR_Y - Design.HEM_Y)


static func paint_cloak() -> Image:
	var image := Image.create(TEXTURE_SIZE.x, TEXTURE_SIZE.y, false, Image.FORMAT_RGB8)
	for y in TEXTURE_SIZE.y:
		var t := 1.0 - float(y) / TEXTURE_SIZE.y
		image.fill_rect(Rect2i(0, y, TEXTURE_SIZE.x, 1), Design.CLOAK_DARK.lerp(Design.CLOAK_MID, t * 0.8 + 0.1))

	# Dry brush strokes, falling the way the cloth hangs.
	var rng := RandomNumberGenerator.new()
	rng.seed = 144
	for i in 1500:
		var x := rng.randi_range(0, TEXTURE_SIZE.x - 1)
		var y := rng.randi_range(0, TEXTURE_SIZE.y - 1)
		var ridge := 0.5 + 0.5 * cos(Design.FOLDS * TAU * x / TEXTURE_SIZE.x)
		var ink := Design.CLOAK_LIGHT if rng.randf() < ridge else Design.CLOAK_SHADOW
		for k in rng.randi_range(10, 46):
			_dab(image, x, y + k, ink, 0.32)

	# Ink down each valley, thinning out toward the shoulders.
	for f in Design.FOLDS:
		var x := int((f + 0.5) * TEXTURE_SIZE.x / Design.FOLDS)
		for y in range(int(TEXTURE_SIZE.y * 0.38), TEXTURE_SIZE.y):
			var wide := int(remap(y, TEXTURE_SIZE.y * 0.38, TEXTURE_SIZE.y, 0.0, 3.0))
			for k in range(-wide, wide + 1):
				_dab(image, x + k, y, Design.INK, 0.9)
	# The front opening.
	for y in TEXTURE_SIZE.y:
		for k in range(-2, 3):
			_dab(image, k, y, Design.INK if absi(k) < 2 else Design.CLOAK_LIGHT, 1.0)

	# Gold hem.
	image.fill_rect(Rect2i(0, int(TEXTURE_SIZE.y * 0.958), TEXTURE_SIZE.x, 9), Design.GOLD)
	image.fill_rect(Rect2i(0, int(TEXTURE_SIZE.y * 0.924), TEXTURE_SIZE.x, 4), Design.GOLD)

	for s in Design.STARS:
		var rim := Design.star_rim(s.z, int(s.w))
		_embroider(image, rim, s.x, s.y)
	var arcs := Design.moon_arcs(Design.MOON_TALL, 28)
	var moon := arcs[0].duplicate()
	arcs[1].reverse()
	moon.append_array(arcs[1])
	_embroider(image, moon, Design.MOON_ANGLE, Design.MOON_Y)
	return image


static func _dab(image: Image, x: int, y: int, ink: Color, amount: float) -> void:
	if y >= 0 and y < TEXTURE_SIZE.y:
		var at := posmod(x, TEXTURE_SIZE.x)
		image.set_pixel(at, y, image.get_pixel(at, y).lerp(ink, amount))


## Fills an outline given in metres, with a thin ink edge round it.
static func _embroider(image: Image, rim: PackedVector2Array, a: float, height: float) -> void:
	var around := TEXTURE_SIZE.x / (TAU * Design.cloak_radius(Design.cloak_t(height), a))
	var up := TEXTURE_SIZE.y / (Design.COLLAR_Y - Design.HEM_Y)
	var centre := Vector2(a / TAU * TEXTURE_SIZE.x, _texture_v(height) * TEXTURE_SIZE.y)
	var box := Rect2(rim[0], Vector2.ZERO)
	for p in rim:
		box = box.expand(p)
	box = box.grow(0.008)
	var grown := Geometry2D.offset_polygon(rim, 0.005)
	for y in range(floori(centre.y - box.end.y * up), ceili(centre.y - box.position.y * up) + 1):
		for x in range(floori(centre.x + box.position.x * around), ceili(centre.x + box.end.x * around) + 1):
			var p := Vector2((x - centre.x) / around, (centre.y - y) / up)
			if Geometry2D.is_point_in_polygon(p, rim):
				_dab(image, x, y, Design.GOLD.lerp(Design.GOLD_LIGHT, clampf(0.5 + p.y * 8.0, 0.0, 1.0)), 1.0)
			elif not grown.is_empty() and Geometry2D.is_point_in_polygon(p, grown[0]):
				_dab(image, x, y, Design.INK, 0.85)
