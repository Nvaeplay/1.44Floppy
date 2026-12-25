extends Node2D
## The wizard as four articulated 2D layers: boots, cloak, head and hat, staff.
##
## Every vertex carries an ink colour and a surface normal. One instance draws the
## colours (DIFFUSE), a second draws the normals (NORMAL: R right, G up, B out)
## from the same Geo objects, so the two textures cannot disagree about shape.
##
## Drawing space is metres with y up, relative to the ground under the body.

const Design := preload("res://rig_bench/scripts/wizard_design.gd")

enum Mode { DIFFUSE, NORMAL }

const TEXTURE_PX := 256
const SPAN := 1.8                   ## metres covered by the texture
const BELOW := 0.15                 ## of which below the ground line, for slopes
const VIEW_STEP := PI / 4.0         ## 8 facings: 5 drawn, 3 mirrored
const OUTLINE := 0.013
const FLAT := Vector3(0.0, 0.0, 1.0)

const Z_STAFF_BEHIND := -1
const Z_FEET := 0
const Z_CLOAK := 1
const Z_HEAD := 2
const Z_STAFF_FRONT := 3


## What a rig has to supply each tick, already projected onto the billboard.
class Pose:
	var view := 0
	var feet: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO]
	var cloak := Transform2D.IDENTITY
	var head := Vector2.ZERO
	var tip_turn := 0.0             ## y-up radians, positive leans left
	var grip := Vector2.ZERO
	var staff_turn := 0.0
	var blink := 0.0


class Geo:
	var pts := PackedVector2Array()
	var ink := PackedColorArray()
	var nrm := PackedVector3Array()
	var idx := PackedInt32Array()
	var moon_tris := 0
	var _encoded := PackedColorArray()

	func vert(p: Vector2, colour: Color, n: Vector3) -> void:
		pts.append(p)
		ink.append(colour)
		nrm.append(n.normalized())

	## Joins the last rows * cols vertices into a sheet.
	func sheet(rows: int, cols: int) -> void:
		var first := pts.size() - rows * cols
		for r in rows - 1:
			for c in cols - 1:
				var a := first + r * cols + c
				idx.append_array([a, a + 1, a + cols, a + 1, a + cols + 1, a + cols])

	## Fills a star-shaped rim from its centre.
	func fan(centre: Vector2, rim: PackedVector2Array, colour: Color, edge: Color,
			n: Vector3, dome := 0.0) -> void:
		var first := pts.size()
		vert(centre, colour, n)
		for p in rim:
			var out := (p - centre).normalized() * dome
			vert(p, edge, Vector3(n.x + out.x, n.y + out.y, n.z))
		for i in rim.size():
			idx.append_array([first, first + 1 + i, first + 1 + (i + 1) % rim.size()])

	func stroke(path: PackedVector2Array, width: float, colour: Color, n := FLAT,
			closed := false, taper := false) -> void:
		var count := path.size()
		var rows := count + 1 if closed else count
		for i in rows:
			var at := i % count
			var before := path[(at - 1 + count) % count] if closed or at > 0 else path[at]
			var after := path[(at + 1) % count] if closed or at < count - 1 else path[at]
			var side := (after - before).normalized().orthogonal() * width * 0.5
			if taper:
				side *= sin(PI * (at + 0.35) / (count - 0.3))
			vert(path[at] - side, colour, n)
			vert(path[at] + side, colour, n)
		sheet(rows, 2)

	## A rounded limb seen from the side, with its ink contour. An open end has no
	## line across it, for a part that carries on into the next.
	func tube(path: PackedVector2Array, radii: Array[float], dark: Color, light: Color,
			cols := 5, open_end := false) -> void:
		var left := PackedVector2Array()
		var right := PackedVector2Array()
		for i in path.size():
			var along := (path[mini(i + 1, path.size() - 1)] - path[maxi(i - 1, 0)]).normalized()
			var across := Vector2(along.y, -along.x)
			for c in cols:
				var t := lerpf(-1.0, 1.0, c / (cols - 1.0))
				var out := sqrt(maxf(0.0, 1.0 - t * t))
				vert(path[i] + across * radii[i] * t, dark.lerp(light, out * 0.9),
					Vector3(across.x * t, across.y * t, out + 0.08))
			left.append(path[i] - across * radii[i])
			right.append(path[i] + across * radii[i])
		sheet(path.size(), cols)
		right.reverse()
		right.append_array(left)
		stroke(right, OUTLINE, Design.INK, FLAT, not open_end)

	## Normals as colours, turned with the part so they stay in texture space.
	func normal_colours(turn: float) -> PackedColorArray:
		if absf(turn) < 0.002:
			if _encoded.is_empty():
				_encoded = _encode(1.0, 0.0)
			return _encoded
		return _encode(cos(turn), sin(turn))

	func _encode(c: float, s: float) -> PackedColorArray:
		var out := PackedColorArray()
		out.resize(nrm.size())
		for i in nrm.size():
			var n := nrm[i]
			out[i] = Color((n.x * c - n.y * s) * 0.5 + 0.5, (n.x * s + n.y * c) * 0.5 + 0.5,
				n.z * 0.5 + 0.5)
		return out


## One drawable piece. Only re-submitted when its picture changes; a plain move is
## just a new node transform.
class Part extends Node2D:
	var mode := Mode.DIFFUSE
	var geo: Geo
	var turn := 0.0
	var submits := 0

	func show_geo(g: Geo, new_turn := 0.0) -> void:
		var same := g == geo and (mode == Mode.DIFFUSE or absf(new_turn - turn) < 0.004)
		if same:
			return
		geo = g
		turn = new_turn
		RenderingServer.canvas_item_clear(get_canvas_item())
		_submit()

	func _draw() -> void:
		_submit()

	func _submit() -> void:
		if geo == null or geo.idx.is_empty():
			return
		submits += 1
		RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), geo.idx, geo.pts,
			geo.ink if mode == Mode.DIFFUSE else geo.normal_colours(turn))


## Drawings are built on first use and shared by every wizard on the stage.
static var _cache := {}

var mode := Mode.DIFFUSE
var view := -1

var _feet: Array[Part] = []
var _cloak: Part
var _sleeve_l: Part
var _head: Node2D
var _face: Part
var _eyes: Part
var _hat: Part
var _tip: Part
var _staff_layer: Node2D
var _sleeve_r: Part
var _staff: Part
var _hand: Part


func setup(draw_mode: Mode) -> void:
	mode = draw_mode
	name = "Diffuse" if mode == Mode.DIFFUSE else "Normal"
	var scale_px := TEXTURE_PX / SPAN
	transform = Transform2D(Vector2(scale_px, 0.0), Vector2(0.0, -scale_px),
		Vector2(TEXTURE_PX * 0.5, TEXTURE_PX - BELOW * scale_px))
	if mode == Mode.NORMAL:
		# Straight-out normals behind the figure, so edge texels filter sanely.
		_part(self, "FlatField", Z_STAFF_BEHIND - 1).show_geo(_shared("field", 0, _build_field))

	var feet := _layer("Feet", Z_FEET)
	for i in 2:
		_feet.append(_part(feet, "Boot%d" % i))
	var body := _layer("Cloak", Z_CLOAK)
	_cloak = _part(body, "Body")
	_sleeve_l = _part(body, "SleeveL")
	_head = _layer("Head", Z_HEAD)
	_face = _part(_head, "Face")
	_eyes = _part(_head, "Eyes")
	_eyes.position.y = Design.EYE_Y - Design.HEAD_Y
	_tip = _part(_head, "HatTip")
	_hat = _part(_head, "Hat")
	_staff_layer = _layer("Staff", Z_STAFF_FRONT)
	_sleeve_r = _part(_staff_layer, "SleeveR")
	_staff = _part(_staff_layer, "Shaft")
	_hand = _part(_staff_layer, "Hand")


func apply(p: Pose) -> void:
	if p.view != view:
		view = p.view
		_cloak.show_geo(cloak_geo(view))
		_sleeve_l.show_geo(_shared("sleeve_l", view, _build_sleeve_l))
		_sleeve_l.z_index = 0 if model_depth(Design.SLEEVE_L_PATH[2], view) > 0.0 else -1
		_face.show_geo(_shared("face", view, _build_face))
		_eyes.show_geo(eyes_geo(view))
		_hat.show_geo(_shared("hat", view, _build_hat))
		_sleeve_r.show_geo(_shared("sleeve_r", view, _build_sleeve_r))
		_hand.show_geo(_shared("hand", 0, _build_hand))
		for foot in _feet:
			foot.show_geo(_shared("boot", view, _build_boot))
		_staff_layer.z_index = Z_STAFF_FRONT if staff_in_front(view) else Z_STAFF_BEHIND

	for i in 2:
		_feet[i].position = p.feet[i]
	_cloak.transform = p.cloak
	_sleeve_l.transform = p.cloak
	_sleeve_r.transform = p.cloak
	_head.position = Vector2(0.0, Design.HEAD_Y) + p.head
	_eyes.scale.y = 1.0 - 0.92 * p.blink
	_tip.position = project(Design.joint(), view) - Vector2(0.0, Design.HEAD_Y)
	_tip.rotation = p.tip_turn
	_tip.show_geo(_shared("tip", view, _build_tip), p.tip_turn)
	_staff.position = p.grip
	_staff.rotation = p.staff_turn
	_staff.show_geo(_shared("staff", view, _build_staff), p.staff_turn)
	_hand.position = p.grip


# --------------------------------------------------------------- view geometry

static func project(p: Vector3, v: int) -> Vector2:
	var a := v * VIEW_STEP
	return Vector2(p.x * cos(a) + p.z * sin(a), p.y)


## How far a model point sits toward the viewer.
static func model_depth(p: Vector3, v: int) -> float:
	var a := v * VIEW_STEP
	return p.z * cos(a) - p.x * sin(a)


static func staff_in_front(v: int) -> bool:
	return model_depth(Design.HAND, v) > 0.0


static func cloak_geo(v: int) -> Geo:
	return _shared("cloak", v, _build_cloak)


static func eyes_geo(v: int) -> Geo:
	return _shared("eyes", v, _build_eyes)


static func _project_path(path: PackedVector3Array, v: int) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in path:
		out.append(project(p, v))
	return out


static func _shared(what: String, v: int, build: Callable) -> Geo:
	var key := "%s%d" % [what, v]
	if not _cache.has(key):
		_cache[key] = build.call(v)
	return _cache[key]


func _layer(title: String, z: int) -> Node2D:
	var n := Node2D.new()
	n.name = title
	n.z_index = z
	add_child(n)
	return n


func _part(parent: Node, title: String, z := 0) -> Part:
	var p := Part.new()
	p.name = title
	p.mode = mode
	p.z_index = z
	parent.add_child(p)
	return p


# -------------------------------------------------------------------- drawings
# Views 5 to 7 are views 3 to 1 with x flipped, as a hand-drawn sheet would be.

static func _drawn_view(v: int) -> int:
	return v if v <= 4 else 8 - v


static func _mirrored(geo: Geo, v: int) -> Geo:
	if v > 4:
		for i in geo.pts.size():
			geo.pts[i].x = -geo.pts[i].x
			geo.nrm[i].x = -geo.nrm[i].x
	return geo


static func _build_field(_v: int) -> Geo:
	var g := Geo.new()
	for y: float in [-1.0, 3.0]:
		for x: float in [-2.0, 2.0]:
			g.vert(Vector2(x, y), Color.WHITE, FLAT)
	g.sheet(2, 2)
	return g


static func _build_cloak(v: int) -> Geo:
	const COLS := 21
	const ROWS: Array[float] = [0.0, 0.10, 0.25, 0.45, 0.70, 1.0]
	var g := Geo.new()
	var rel := _drawn_view(v) * VIEW_STEP
	var left := PackedVector2Array()
	var right := PackedVector2Array()
	var hem := PackedVector2Array()

	for r in ROWS.size() + 1:
		var collar := r == ROWS.size()
		var t := 1.0 if collar else ROWS[r]
		for c in COLS:
			var th := lerpf(-PI * 0.5, PI * 0.5, c / (COLS - 1.0))
			var a := th - rel
			var radius := Design.COLLAR_R if collar else Design.cloak_radius(t, a)
			var y := Design.COLLAR_Y if collar else lerpf(Design.HEM_Y, Design.SHOULDER_Y, t)
			y += 0.030 * (1.0 - cos(th)) * (1.0 - t)
			var p := Vector2(sin(th) * radius, y)
			# Fold slope turns the normal away from the ridge.
			var fold := (Design.cloak_radius(t, a + 0.05) - Design.cloak_radius(t, a - 0.05)) / (0.1 * radius)
			var n := Vector3(sin(th - atan(fold)), 0.85 if collar else 0.28, cos(th - atan(fold)))
			var ridge := 0.5 + 0.5 * cos(Design.FOLDS * a)
			var tone := Design.CLOAK_DARK.lerp(Design.CLOAK_MID, clampf(t * 0.7 + ridge * 0.45, 0.0, 1.0))
			tone = tone.lerp(Design.CLOAK_LIGHT, ridge * 0.45 * cos(th))
			tone = tone.lerp(Design.CLOAK_SHADOW, pow(absf(sin(th)), 4.0) * 0.6)
			g.vert(p, tone, n)
			if c == 0: left.append(p)
			if c == COLS - 1: right.append(p)
			if r == 0: hem.append(p)
	g.sheet(ROWS.size() + 1, COLS)

	# Ink in the valleys, and short brush hatching beside each one.
	for k in Design.FOLDS:
		var a := (k + 0.5) * TAU / Design.FOLDS
		if cos(a + rel) > 0.12:
			g.stroke(_on_cloak(a, rel, 0.02, 0.62), 0.011, Design.INK, _cloak_normal(a, rel), false, true)
			for h in 3:
				g.stroke(_on_cloak(a + 0.09 + h * 0.055, rel, 0.10 + h * 0.05, 0.36 - h * 0.05),
					0.005, Design.CLOAK_SHADOW, _cloak_normal(a, rel), false, true)
	if cos(rel) > 0.12:
		g.stroke(_on_cloak(0.0, rel, 0.0, 1.0), 0.010, Design.INK, _cloak_normal(0.0, rel))

	# Gold hem.
	for band: Vector3 in [Vector3(0.035, 0.012, 0), Vector3(0.075, 0.005, 0)]:
		var line := PackedVector2Array()
		for c in COLS:
			var th := lerpf(-1.5, 1.5, c / (COLS - 1.0))
			line.append(_cloak_point(th - rel, rel, band.x))
		g.stroke(line, band.y, Design.GOLD, Vector3(0.0, 0.28, 1.0))

	for s in Design.STARS:
		_embroider_star(g, s, rel)
	_embroider_moon(g, rel)

	# Up the right side, down the left, back along the hem.
	left.reverse()
	var contour := right.duplicate()
	contour.append_array(left)
	contour.append_array(hem.slice(1, COLS - 1))
	g.stroke(contour, OUTLINE * 1.2, Design.INK, FLAT, true)
	return _mirrored(g, v)


static func _cloak_point(a: float, rel: float, t: float) -> Vector2:
	var th := clampf(wrapf(a + rel, -PI, PI), -1.52, 1.52)
	return Vector2(sin(th) * Design.cloak_radius(t, a),
		lerpf(Design.HEM_Y, Design.SHOULDER_Y, t) + 0.030 * (1.0 - cos(th)) * (1.0 - t))


static func _cloak_normal(a: float, rel: float) -> Vector3:
	return Vector3(sin(a + rel), 0.28, cos(a + rel))


static func _on_cloak(a: float, rel: float, t0: float, t1: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in 7:
		out.append(_cloak_point(a, rel, lerpf(t0, t1, i / 6.0)))
	return out


## Wraps flat embroidery (metres from its centre) round the cloak.
static func _wrap(points: PackedVector2Array, a: float, y: float, rel: float) -> PackedVector2Array:
	var radius := Design.cloak_radius(Design.cloak_t(y), a)
	var out := PackedVector2Array()
	for p in points:
		out.append(_cloak_point(a + p.x / radius, rel, Design.cloak_t(y + p.y)))
	return out


static func _embroider_star(g: Geo, s: Vector4, rel: float) -> void:
	if cos(s.x + rel) < 0.16:
		return
	var rim := _wrap(Design.star_rim(s.z, int(s.w)), s.x, s.y, rel)
	g.fan(_wrap(PackedVector2Array([Vector2.ZERO]), s.x, s.y, rel)[0], rim,
		Design.GOLD_LIGHT, Design.GOLD, _cloak_normal(s.x, rel))


static func _embroider_moon(g: Geo, rel: float) -> void:
	if cos(Design.MOON_ANGLE + rel) < 0.16:
		return
	var arcs := Design.moon_arcs(Design.MOON_TALL)
	var outer := _wrap(arcs[0], Design.MOON_ANGLE, Design.MOON_Y, rel)
	var inner := _wrap(arcs[1], Design.MOON_ANGLE, Design.MOON_Y, rel)
	var n := _cloak_normal(Design.MOON_ANGLE, rel)
	var before := g.idx.size()
	for i in outer.size():
		g.vert(outer[i], Design.GOLD, n)
		g.vert(inner[i], Design.GOLD_LIGHT, n)
	g.sheet(outer.size(), 2)
	g.moon_tris = (g.idx.size() - before) / 3
	var rim := outer.duplicate()
	inner.reverse()
	rim.append_array(inner)
	g.stroke(rim, 0.006, Design.INK, n, true)


static func _build_sleeve_r(v: int) -> Geo:
	return _build_sleeve(Design.SLEEVE_R_PATH, v)


static func _build_sleeve_l(v: int) -> Geo:
	return _build_sleeve(Design.SLEEVE_L_PATH, v)


static func _build_sleeve(path: Array[Vector3], v: int) -> Geo:
	var g := Geo.new()
	var line := _project_path(PackedVector3Array(path), v)
	g.tube(line, Design.SLEEVE_RADII, Design.CLOAK_DARK, Design.CLOAK_LIGHT)
	# Gold cuff across the bell's mouth.
	var along := (line[2] - line[1]).normalized()
	var across := Vector2(along.y, -along.x) * Design.SLEEVE_RADII[2]
	g.stroke(PackedVector2Array([line[2] - across, line[2] + along * 0.02, line[2] + across]),
		0.014, Design.GOLD, Vector3(along.x * 0.5, along.y * 0.5, 1.0))
	return g


static func _build_hand(_v: int) -> Geo:
	var g := Geo.new()
	g.fan(Vector2.ZERO, _ellipse(Vector2.ZERO, Design.HAND_R, Design.HAND_R, 10),
		Design.BOOT_LIGHT, Design.BOOT_DARK, FLAT, 0.9)
	return g


static func _ellipse(centre: Vector2, rx: float, ry: float, n: int) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in n:
		out.append(centre + Vector2(sin(i * TAU / n) * rx, cos(i * TAU / n) * ry))
	return out


static func _build_face(_v: int) -> Geo:
	var g := Geo.new()
	var c := Vector2(0.0, Design.FACE_Y - Design.HEAD_Y)
	var rim := _ellipse(c, Design.FACE_R, Design.FACE_R, 18)
	g.fan(c, rim, Design.CLOAK_SHADOW.lerp(Design.BOOT_LIGHT, 0.35), Design.CLOAK_SHADOW, FLAT, 1.0)
	g.stroke(rim, OUTLINE, Design.INK, FLAT, true)
	return g


## Drawn about y = 0 so a blink is a squash.
static func _build_eyes(v: int) -> Geo:
	var g := Geo.new()
	var rel := _drawn_view(v) * VIEW_STEP
	for side: float in [-1.0, 1.0]:
		var a := rel + side * Design.EYE_ANGLE
		if cos(a) < 0.30:
			continue
		var c := Vector2(sin(a) * Design.FACE_R * 0.92, 0.0)
		var wide := 0.017 * lerpf(0.45, 1.0, cos(a))
		g.fan(c, _ellipse(c, wide, 0.024, 12), Design.EYE_WARM, Design.LANTERN,
			Vector3(sin(a), 0.0, cos(a)))
		g.fan(c, _ellipse(c, wide * 0.38, 0.013, 8), Design.INK, Design.INK, FLAT)
	return _mirrored(g, v)


static func _build_hat(v: int) -> Geo:
	var g := Geo.new()
	var rel := _drawn_view(v) * VIEW_STEP
	var up := Design.BRIM_Y - Design.HEAD_Y

	# Brim: a tilted disc seen slightly from above, rippling as the 3D one does.
	const N := 28
	var rim := PackedVector2Array()
	var inner := PackedVector2Array()
	for i in N:
		var th := i * TAU / N
		var lift := Design.brim_lift(th - rel, 1.0)
		rim.append(Vector2(sin(th) * Design.BRIM_R, up - cos(th) * 0.075 + lift))
		inner.append(Vector2(sin(th) * Design.CROWN_R, up - cos(th) * 0.040))
	for i in N + 1:
		var th := (i % N) * TAU / N
		var lit := 0.5 + 0.5 * cos(th)
		g.vert(rim[i % N], Design.CLOAK_DARK.lerp(Design.CLOAK_LIGHT, lit * 0.8),
			Vector3(sin(th) * 0.7, 0.75, 0.55 + 0.35 * cos(th)))
		g.vert(inner[i % N], Design.CLOAK_SHADOW.lerp(Design.CLOAK_MID, lit),
			Vector3(sin(th) * 0.3, 0.9, 0.5))
	g.sheet(N + 1, 2)
	g.stroke(rim, OUTLINE * 1.2, Design.INK, FLAT, true)

	# Crown up to the joint, closed below the band.
	# The crook is not symmetric, so undo the mirroring for it.
	var lean := project(Design.TIP_DIR, v).x * Design.JOINT_OFFSET * (-1.0 if v > 4 else 1.0)
	var path := PackedVector2Array()
	var radii: Array[float] = []
	for i in 5:
		var k := i / 4.0
		path.append(Vector2(lean * k * k, lerpf(up - 0.015, Design.JOINT_Y - Design.HEAD_Y, k)))
		radii.append(lerpf(Design.CROWN_R, Design.JOINT_R, pow(k, 0.8)))
	g.tube(path, radii, Design.CLOAK_DARK, Design.CLOAK_LIGHT, 7, true)
	var band := PackedVector2Array()
	for i in 9:
		var th := lerpf(-1.45, 1.45, i / 8.0)
		band.append(Vector2(sin(th) * Design.CROWN_R * 0.95, up + 0.035 - cos(th) * 0.022))
	g.stroke(band, 0.024, Design.GOLD, Vector3(0.0, 0.2, 1.0))
	for crease: float in [-0.45, 0.35]:
		g.stroke(PackedVector2Array([Vector2(crease * 0.17, up + 0.09), Vector2(crease * 0.13 + lean * 0.3, up + 0.14),
			Vector2(crease * 0.12 + lean * 0.7, up + 0.20)]), 0.008, Design.INK, FLAT, false, true)
	return _mirrored(g, v)


static func _build_tip(v: int) -> Geo:
	var g := Geo.new()
	g.tube(_project_path(Design.tip_path(), v), Design.TIP_RADII, Design.CLOAK_DARK, Design.CLOAK_LIGHT)
	return g


static func _build_boot(v: int) -> Geo:
	var g := Geo.new()
	var toe := sin(v * VIEW_STEP) * 0.065
	var half := 0.052 + absf(toe) * 0.55
	var rim := PackedVector2Array()
	for p: Vector2 in [Vector2(-1.0, 0.0), Vector2(-1.0, 0.45), Vector2(-0.55, 0.95), Vector2(0.0, 1.0),
			Vector2(0.55, 0.95), Vector2(1.0, 0.45), Vector2(1.0, 0.0)]:
		# Higher at the heel, lower at the toe.
		var tall := 0.095 - 0.35 * p.x * toe
		rim.append(Vector2(toe * 0.5 + p.x * half, p.y * tall))
	g.fan(Vector2(toe * 0.5, 0.045), rim, Design.BOOT_LIGHT, Design.BOOT_DARK, FLAT, 0.9)
	# The contour stays above the sole, which must rest exactly on y = 0.
	g.stroke(rim.slice(1, 6), OUTLINE * 0.8, Design.INK)
	return g


static func _build_staff(v: int) -> Geo:
	var g := Geo.new()
	for i in 3:
		g.tube(_project_path(Design.prong_path(i), v), Design.PRONG_RADII,
			Design.WOOD_DARK, Design.WOOD_LIGHT, 3)
	var shaft := _project_path(Design.shaft_path(), v)
	g.tube(shaft, Design.shaft_radii(), Design.WOOD_DARK, Design.WOOD_LIGHT)
	for i in range(1, 8):
		g.stroke(PackedVector2Array([shaft[i] + Vector2(-0.018, -0.030), shaft[i], shaft[i] + Vector2(0.018, 0.026)]),
			0.006, Design.INK, FLAT, false, true)

	# Crystal: six facets top and bottom, the near three visible.
	var mid := Vector2(0.0, Design.CRYSTAL_Y - Design.GRIP_Y)
	var shades: Array[Color] = [Design.CYAN, Design.CYAN_LIGHT, Design.CYAN_CORE]
	for half: float in [1.0, -1.0]:
		var apex := mid + Vector2(0.0, half * Design.CRYSTAL_HALF)
		for f in 3:
			var th0 := -PI * 0.5 + f * PI / 3.0
			var th1 := th0 + PI / 3.0
			var shade := shades[[1, 2, 0][f]].lerp(Design.CYAN, 0.0 if half > 0.0 else 0.35)
			var n := Vector3(sin((th0 + th1) * 0.5), half * 0.5, cos((th0 + th1) * 0.5))
			var first := g.pts.size()
			g.vert(apex, shade.lerp(Design.CYAN_CORE, 0.4), n)
			g.vert(mid + Vector2(sin(th0) * Design.CRYSTAL_R, 0.0), shade, n)
			g.vert(mid + Vector2(sin(th1) * Design.CRYSTAL_R, 0.0), shade, n)
			g.idx.append_array([first, first + 1, first + 2])
	g.stroke(PackedVector2Array([mid + Vector2(0.0, Design.CRYSTAL_HALF), mid + Vector2(Design.CRYSTAL_R, 0.0),
		mid - Vector2(0.0, Design.CRYSTAL_HALF), mid - Vector2(Design.CRYSTAL_R, 0.0)]),
		0.006, Design.CYAN, FLAT, true)
	return g
