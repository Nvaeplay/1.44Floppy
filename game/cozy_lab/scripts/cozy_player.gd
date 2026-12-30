extends Node3D
## The wizard on foot in the cozy lab, in all three camera modes: walking, aiming, casting and,
## in the diorama, click-to-move. Keep this node at the origin; the wizard moves inside it in
## world coordinates.
##
## Call step_player() once per physics tick, then CozyCameraRig.step(). The body glides every
## tick, while the limbs hold each pose for a moment, like drawings.
##
## It knows the world only through the functions given to setup(). Yaw 0 looks along -Z.
##
## There are two wizards on the one set of bones, and set_art_version() picks who is seen. The
## finer satchel comes only with the third and fourth tier.

const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const ProvincePlayer := preload("res://province/scripts/province_player.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")

const REFINED_WIZARD := "res://cozy_lab/assets/models_v2/wizard_v2.glb"
const REFINED_PACK := "res://cozy_lab/assets/models_v2/backpack_v2.glb"

enum { WASD_AIM, CLICK_TO_MOVE }
const MODE_NAMES: Array[String] = ["WASD + Mouse Aim", "Click-to-Move"]

const WALK_SPEED := 3.2
const SPRINT_SPEED := 5.8
const ACCEL := 45.0

const BODY_R := 0.3                 ## how far ahead collision looks
const MAX_STEP := 0.5               ## the tallest rise or drop within that reach
const SLIDE_STEP := deg_to_rad(7.5)
const SLIDE_TRIES := 10             ## up to 75 degrees off; head-on stops

const ARRIVE := 0.25
const STUCK_TIME := 0.4

const AIM_TURN := 30.0              ## how briskly the wizard turns to the aim, per second
const WALK_TURN := 14.0
const LEAN := 0.35                  ## share of the ground's tilt the body takes on

const POSE_RATES: Array[int] = [15, 12, 60]
const CAST_COOLDOWN := 0.35
const CAST_TIME := 0.4167           ## the length of the Cast clip
const IDLE_RATE := 0.45             ## slows the Idle clip down to a breath
const CADENCE := 5.2                ## steps per second at WALK_SPEED
const BLINK_EVERY := 3.1
const BLINK_TIME := 0.17

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")
const AMBER := Color("ffc828")

## The bone that carries the back, the likeliest name first: this wizard's cloak is one piece.
const BACK_BONES: Array[String] = ["Torso", "Spine", "Chest", "Pelvis_Cloak"]
## The middle of the pack in the wizard's own space, leaning in with the cloak.
const PACK_SEAT := Transform3D(Basis(Vector3.RIGHT, 0.245), Vector3(0.0, 0.54, -0.265))


## Flat-shaded leather, cloth and brass. Every facet takes one colour of the pack's palette.
class PackSculpt extends WizardMesh.Sculpt:
	func tri(a: Vector3, b: Vector3, c: Vector3, ink: int) -> void:
		var at := Vector2((ink + 0.5) / Backpack.INKS.size(), 0.5)
		facet(a, b, c, at, at, at)

	func box(at: Vector3, half: Vector3, ink: int, turn := Basis.IDENTITY) -> void:
		for axis in 3:
			for side: float in [-1.0, 1.0]:
				var out := turn[axis] * half[axis] * side
				var u := turn[(axis + 1) % 3] * half[(axis + 1) % 3]
				var v := turn[(axis + 2) % 3] * half[(axis + 2) % 3] * side
				tri(at + out - u - v, at + out - u + v, at + out + u + v, ink)
				tri(at + out - u - v, at + out + u + v, at + out + u - v, ink)

	## A soft-cornered bag through `rings` of [height, half width, half depth], from below up.
	func bag(rings: Array, ink: int) -> void:
		var last := PackedVector3Array()
		for ring: Array in rings:
			var x: float = ring[1]
			var z: float = ring[2]
			var cut := minf(x, z) * 0.45
			var now := PackedVector3Array()
			for p: Vector2 in [Vector2(x - cut, z), Vector2(x, z - cut), Vector2(x, cut - z), Vector2(x - cut, -z),
					Vector2(cut - x, -z), Vector2(-x, cut - z), Vector2(-x, z - cut), Vector2(cut - x, z)]:
				now.append(Vector3(p.x, ring[0], p.y))
			if last.is_empty():
				_lid(now, -1.0, ink)
			else:
				_wall(last, now, ink)
			last = now
		_lid(last, 1.0, ink)

	func tube(from: Vector3, to: Vector3, radius: float, sides: int, ink: int, cap_ink: int) -> void:
		var up := (to - from).normalized()
		var x := up.cross(Vector3.RIGHT if absf(up.z) > 0.9 else Vector3.BACK).normalized()
		var z := x.cross(up)
		var low := PackedVector3Array()
		var high := PackedVector3Array()
		for i in sides:
			var out := (x * sin(TAU * i / sides) + z * cos(TAU * i / sides)) * radius
			low.append(from + out)
			high.append(to + out)
		_wall(low, high, ink)
		_lid(low, -1.0, cap_ink)
		_lid(high, 1.0, cap_ink)

	## A flat strap laid through `path`.
	func strap(path: Array, half_width: float, ink: int) -> void:
		for i in path.size() - 1:
			var way: Vector3 = path[i + 1] - path[i]
			var ahead := way.normalized()
			var up := ahead.cross(Vector3.RIGHT).normalized()
			box((path[i] + path[i + 1]) * 0.5, Vector3(half_width, 0.005, way.length() * 0.5 + 0.003), ink, Basis(up.cross(ahead), up, ahead))

	func _wall(low: PackedVector3Array, high: PackedVector3Array, ink: int) -> void:
		for i in low.size():
			var j := (i + 1) % low.size()
			tri(low[i], high[i], low[j], ink)
			tri(low[j], high[i], high[j], ink)

	func _lid(ring: PackedVector3Array, up: float, ink: int) -> void:
		for i in range(1, ring.size() - 1):
			if up > 0.0:
				tri(ring[0], ring[i + 1], ring[i], ink)
			else:
				tri(ring[0], ring[i], ring[i + 1], ink)


## The satchel worn on the back, with a look for each tier. Its origin is the middle of the
## bag and -Z points away from the wizard. Vials glow by themselves: there is no light here.
class Backpack extends Node3D:
	enum { CLOTH, CLOTH_DARK, CORD, LEATHER, LEATHER_DARK, STRAP, BRASS, BEDROLL, BEDROLL_DARK, UMBER, UMBER_DARK, GOLD, PARCHMENT }
	const INKS: Array[Color] = [Color("#8A7A6C"), Color("#6A5A54"), Color("#C2A878"), Color("#94582F"), Color("#6E3D24"), Color("#43261F"),
		Color("#D9A441"), Color("#8478A2"), Color("#5E5480"), Color("#5A3040"), Color("#3A1F30"), Color("#FFD648"), Color("#EAD9B0")]
	const TIERS := 4
	const DIM := 0.7                    ## glow of the vials of an empty satchel
	const BRIGHT := 2.4
	const WOBBLE := 0.13                ## radians, at the start of a rustle

	const REFINED_FROM := 2             ## the first tier with a refined look
	## The refined pack starts at its back. This brings that to the back of the plain one.
	const REFINED_AT := Vector3(0.0, 0.0, 0.06)
	const REFINED_DIM := 0.5
	const REFINED_BRIGHT := 2.0
	const GILT := Color(1.24, 1.10, 0.84)
	const GILT_GLOW := 0.10

	var tier := -1
	var fill := 0.0
	var cloth: ShaderMaterial
	var glow: ShaderMaterial
	var bag: MeshInstance3D             ## swells as it fills
	var kit: MeshInstance3D             ## straps and what is tied on
	var vials: MeshInstance3D
	var is_refined := false
	var paints: Array[ShaderMaterial] = []  ## of every look, for the reveal and the clock

	var _look := -1                     ## the one worn; the refined ones come after the plain
	var _refined := {}                  ## tier -> bag, kit and vials, each with its own paint
	var _refined_glows: Array[ShaderMaterial] = []
	var _rest := Transform3D.IDENTITY
	var _shake := 0.0                   ## seconds left
	var _shake_time := 1.0

	static var _meshes := {}
	static var _palette: ImageTexture

	func _init(rest: Transform3D) -> void:
		name = "WizardBackpack"
		_rest = rest
		transform = rest
		if _palette == null:
			var strip := Image.create(INKS.size(), 1, false, Image.FORMAT_RGB8)
			for i in INKS.size():
				strip.set_pixel(i, 0, INKS[i])
			_palette = ImageTexture.create_from_image(strip)
		cloth = Pal.make_surface_mat("", Color.WHITE, Vector3.ONE, 0.0, 0.0, 0.0)
		cloth.set_shader_parameter("albedo_tex", _palette)
		cloth.set_shader_parameter("circuit_scale", 6.0)
		glow = Pal.make_surface_mat("", CYAN, Vector3.ONE, DIM)
		paints = [cloth, glow]
		bag = _part("Bag", cloth)
		kit = _part("Kit", cloth)
		vials = _part("Vials", glow)
		dress(1, 0.0)

	func _part(title: String, ink: Material) -> MeshInstance3D:
		var node := MeshInstance3D.new()
		node.name = title
		node.material_override = ink
		add_child(node)
		return node

	func dress(new_tier: int, fill_ratio: float) -> void:
		tier = clampi(new_tier, 0, TIERS - 1)
		fill = clampf(fill_ratio, 0.0, 1.0)
		_wear()
		bag.scale = Vector3(1.0 + 0.05 * fill, 1.0 + 0.03 * fill, 1.0 + 0.28 * fill)
		glow.set_shader_parameter("emission_boost", lerpf(DIM, BRIGHT, fill))
		for m in _refined_glows:
			m.set_shader_parameter("emission_boost", lerpf(REFINED_DIM, REFINED_BRIGHT, fill))

	## Takes on the refined looks, for the tiers that have one, or goes back to the plain ones.
	func refine(use_v2: bool) -> void:
		is_refined = use_v2
		if use_v2 and _refined.is_empty():
			_read_refined()
		dress(tier, fill)

	func _wear() -> void:
		var fine := is_refined and _refined.has(tier)
		var look := tier + (TIERS if fine else 0)
		if look == _look:
			return
		_look = look
		if not fine and not _meshes.has(tier):
			_meshes[tier] = _sew(tier)
		var meshes: Array = _refined[tier] if fine else _meshes[tier]
		var parts: Array[MeshInstance3D] = [bag, kit, vials]
		for i in parts.size():
			parts[i].mesh = meshes[i]
			parts[i].position = REFINED_AT if fine else Vector3.ZERO
			parts[i].material_override = null if fine else (glow if parts[i] == vials else cloth)
		vials.visible = vials.mesh != null

	func _read_refined() -> void:
		var root := Glb.load_scene(REFINED_PACK)
		if root == null:
			return
		var made: Array[ShaderMaterial] = []
		Glb.apply_diorama_materials(root, made)
		var meshes: Array[Mesh] = []
		for title: String in ["Bag", "Kit", "VialGlow"]:
			var part := root.find_child(title, true, false) as MeshInstance3D
			if part != null:
				meshes.append(part.mesh)
		root.free()
		if meshes.size() != 3:
			return
		for look in range(REFINED_FROM, TIERS):
			_refined[look] = _paint_refined(meshes, look == TIERS - 1)

	## The three meshes in paints of their own, the best with a touch of gold on it.
	func _paint_refined(meshes: Array[Mesh], gilded: bool) -> Array[Mesh]:
		var painted: Array[Mesh] = []
		for i in meshes.size():
			var mesh: Mesh = meshes[i].duplicate()
			var paint := mesh.surface_get_material(0).duplicate() as ShaderMaterial
			paint.set_shader_parameter("circuit_scale", 6.0)
			if i == 2:
				_refined_glows.append(paint)
			elif gilded:
				paint.set_shader_parameter("tint", GILT)
				paint.set_shader_parameter("emission_boost", GILT_GLOW)
			mesh.surface_set_material(0, paint)
			paints.append(paint)
			painted.append(mesh)
		return painted

	func rustle(duration: float) -> void:
		_shake_time = maxf(duration, 0.01)
		_shake = _shake_time

	func is_rustling() -> bool:
		return _shake > 0.0

	func step(dt: float) -> void:
		if _shake <= 0.0:
			return
		_shake = maxf(0.0, _shake - dt)
		var left := _shake / _shake_time
		var t := _shake_time - _shake
		transform = _rest * Transform3D(Basis.from_euler(Vector3(0.5 * sin(t * 37.0), 0.6 * sin(t * 23.0), sin(t * 29.0)) * WOBBLE * left),
			Vector3(0.0, 0.006 * absf(sin(t * 29.0)) * left, 0.0))

	## The bag, what is tied to it and the vials, null without any.
	static func _sew(look: int) -> Array:
		var b := PackSculpt.new()
		var k := PackSculpt.new()
		var v := PackSculpt.new()
		match look:
			0: _sew_pouch(b, k)
			1: _sew_satchel(b, k)
			2: _sew_explorer(b, k, v)
			3: _sew_relic(b, k, v)
		return [b.to_mesh(null), k.to_mesh(null), v.to_mesh(null) if not v.pts.is_empty() else null]

	## Over the shoulder and in under the front of the cloak. `side` is 1 or -1.
	static func _shoulder(k: PackSculpt, side: float, half_width: float, ink: int) -> void:
		var path := []
		for p: Vector3 in [Vector3(0.10, 0.625, -0.195), Vector3(0.115, 0.70, -0.150), Vector3(0.135, 0.748, -0.100), Vector3(0.145, 0.752, -0.040),
				Vector3(0.150, 0.744, 0.020), Vector3(0.152, 0.722, 0.060), Vector3(0.152, 0.690, 0.085)]:
			path.append(PACK_SEAT.affine_inverse() * Vector3(p.x * side, p.y, p.z))
		k.strap(path, half_width, ink)

	static func _sew_pouch(b: PackSculpt, k: PackSculpt) -> void:
		b.bag([[-0.105, 0.070, 0.036], [-0.080, 0.115, 0.054], [-0.020, 0.128, 0.060], [0.045, 0.100, 0.050], [0.072, 0.046, 0.026], [0.100, 0.074, 0.040]], CLOTH)
		b.bag([[0.062, 0.058, 0.034], [0.080, 0.056, 0.033]], CORD)
		# A patch, and the big stitches that hold it.
		var turn := Basis(Vector3.BACK, 0.2)
		b.box(Vector3(0.035, -0.030, -0.060), Vector3(0.040, 0.032, 0.005), CLOTH_DARK, turn)
		for i in 4:
			var out := Vector2.from_angle(i * PI * 0.5)
			b.box(Vector3(0.035, -0.030, -0.065) + turn * Vector3(out.x * 0.038, out.y * 0.030, 0.0), Vector3(0.010, 0.0025, 0.003), CORD, turn * Basis(Vector3.BACK, i * PI * 0.5))
		for i in 3:
			b.box(Vector3(-0.070, -0.045 + i * 0.028, -0.056), Vector3(0.011, 0.0025, 0.004), CORD, Basis(Vector3.BACK, 0.5))
		_shoulder(k, 1.0, 0.008, CORD)

	## Body, flap and the belts across it at each of `belts`.
	static func _sew_body(b: PackSculpt, half: float, body: int, flap: int, belts: Array, clasp: int) -> void:
		b.bag([[-0.120, half - 0.020, 0.048], [-0.100, half, 0.060], [0.070, half, 0.058], [0.108, half - 0.012, 0.050]], body)
		b.box(Vector3(0.0, 0.108, -0.006), Vector3(half + 0.004, 0.009, 0.060), flap)
		b.box(Vector3(0.0, 0.046, -0.064), Vector3(half + 0.004, 0.066, 0.007), flap)
		b.box(Vector3(0.0, -0.028, -0.063), Vector3(half * 0.72, 0.014, 0.006), flap)
		for x: float in belts:
			b.box(Vector3(x, 0.000, -0.071), Vector3(0.012, 0.108, 0.005), STRAP)
			b.box(Vector3(x, -0.042, -0.077), Vector3(0.019, 0.015, 0.004), clasp)
			b.box(Vector3(x, -0.042, -0.080), Vector3(0.010, 0.007, 0.003), STRAP)

	static func _tie_bedroll(k: PackSculpt) -> void:
		k.tube(Vector3(-0.150, 0.150, 0.0), Vector3(0.150, 0.150, 0.0), 0.034, 8, BEDROLL, BEDROLL_DARK)
		for x: float in [-0.080, 0.080]:
			k.tube(Vector3(x - 0.009, 0.150, 0.0), Vector3(x + 0.009, 0.150, 0.0), 0.0375, 8, STRAP, STRAP)

	## A glowing vial in two metal caps, standing at (x, z).
	static func _clip_vial(k: PackSculpt, v: PackSculpt, x: float, z: float, half: float, radius: float, metal: int) -> void:
		var foot := Vector3(x, -0.015, z)
		var up := Vector3.UP * half
		v.tube(foot - up, foot + up, radius, 6, 0, 0)
		k.tube(foot - up * 1.22, foot - up * 0.86, radius + 0.004, 6, metal, metal)
		k.tube(foot + up * 0.86, foot + up * 1.14, radius + 0.004, 6, metal, metal)
		k.tube(foot + up * 1.14, foot + up * 1.38, radius * 0.5, 6, metal, metal)

	static func _sew_satchel(b: PackSculpt, k: PackSculpt) -> void:
		_sew_body(b, 0.132, LEATHER, LEATHER_DARK, [-0.070, 0.070], BRASS)
		b.box(Vector3(0.0, -0.082, -0.062), Vector3(0.048, 0.026, 0.009), LEATHER_DARK)
		_tie_bedroll(k)
		for side: float in [-1.0, 1.0]:
			_shoulder(k, side, 0.014, STRAP)

	static func _sew_explorer(b: PackSculpt, k: PackSculpt, v: PackSculpt) -> void:
		_sew_body(b, 0.138, LEATHER_DARK, LEATHER, [-0.085, 0.0, 0.085], BRASS)
		for x: float in [-0.118, 0.118]:
			b.box(Vector3(x, -0.100, -0.052), Vector3(0.022, 0.018, 0.012), BRASS)
		_tie_bedroll(k)
		for side: float in [-1.0, 1.0]:
			_shoulder(k, side, 0.019, STRAP)
			_shoulder_studs(k, side, BRASS)
		# The scroll tube, a roll of parchment looking out.
		k.tube(Vector3(0.170, -0.115, -0.005), Vector3(0.170, 0.085, -0.005), 0.028, 8, UMBER, BRASS)
		k.tube(Vector3(0.170, 0.085, -0.005), Vector3(0.170, 0.118, -0.005), 0.018, 6, PARCHMENT, PARCHMENT)
		for y: float in [-0.085, 0.055]:
			k.tube(Vector3(0.170, y - 0.008, -0.005), Vector3(0.170, y + 0.008, -0.005), 0.031, 8, BRASS, BRASS)
		_clip_vial(k, v, -0.168, -0.010, 0.050, 0.024, BRASS)

	static func _shoulder_studs(k: PackSculpt, side: float, metal: int) -> void:
		k.box(PACK_SEAT.affine_inverse() * Vector3(0.147 * side, 0.753, -0.010), Vector3(0.022, 0.006, 0.010), metal, PACK_SEAT.basis.inverse())

	static func _sew_relic(b: PackSculpt, k: PackSculpt, v: PackSculpt) -> void:
		_sew_body(b, 0.140, UMBER, UMBER_DARK, [-0.095, 0.095], GOLD)
		# Gold along the edge of the flap and round the foot.
		b.box(Vector3(0.0, -0.022, -0.069), Vector3(0.145, 0.005, 0.005), GOLD)
		for x: float in [-0.141, 0.141]:
			b.box(Vector3(x, 0.046, -0.067), Vector3(0.005, 0.072, 0.007), GOLD)
			b.box(Vector3(x * 0.86, -0.102, -0.052), Vector3(0.022, 0.018, 0.012), GOLD)
		b.box(Vector3(0.0, 0.112, -0.064), Vector3(0.145, 0.006, 0.006), GOLD)
		# The sigil: a gold wheel with four rays round a live crystal.
		b.tube(Vector3(0.0, 0.030, -0.066), Vector3(0.0, 0.030, -0.078), 0.036, 8, GOLD, GOLD)
		b.tube(Vector3(0.0, 0.030, -0.076), Vector3(0.0, 0.030, -0.080), 0.025, 8, UMBER_DARK, UMBER_DARK)
		for i in 4:
			var out := Vector2.from_angle(PI * 0.25 + i * PI * 0.5) * 0.042
			b.box(Vector3(out.x, 0.030 + out.y, -0.074), Vector3(0.012, 0.004, 0.004), GOLD, Basis(Vector3.BACK, PI * 0.25 + i * PI * 0.5))
		v.tube(Vector3(0.0, 0.030, -0.060), Vector3(0.0, 0.030, -0.106), 0.013, 4, 0, 0)
		# The scroll case across the top.
		k.tube(Vector3(-0.140, 0.148, 0.0), Vector3(0.140, 0.148, 0.0), 0.029, 8, UMBER_DARK, GOLD)
		for x: float in [-0.138, -0.060, 0.060, 0.138]:
			k.tube(Vector3(x - 0.008, 0.148, 0.0), Vector3(x + 0.008, 0.148, 0.0), 0.033, 8, GOLD, GOLD)
		for side: float in [-1.0, 1.0]:
			_shoulder(k, side, 0.019, UMBER_DARK)
			_shoulder_studs(k, side, GOLD)
			_clip_vial(k, v, 0.172 * side, -0.010, 0.066, 0.026, GOLD)


## A model of the wizard, and what WizardMesh needs of it.
class Look:
	var model: Node3D
	var skeleton: Skeleton3D
	var clips: AnimationPlayer
	var eyes: StandardMaterial3D

	func _init(root: Node3D, eye_mat: StandardMaterial3D) -> void:
		model = root
		eyes = eye_mat
		skeleton = root.find_children("*", "Skeleton3D", true, false)[0]
		clips = root.find_children("*", "AnimationPlayer", true, false)[0]
		clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		clips.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
		clips.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR
		clips.get_animation("Cast").loop_mode = Animation.LOOP_NONE


var wizard: WizardMesh
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var aim_reticle: MeshInstance3D
var waypoint_ring: MeshInstance3D
var backpack: Backpack

## Optional: tells where first-person bolts start and when to hide the wizard.
var camera_rig: CameraRig

## Optional, for places with one floor above another: like the functions given to setup(), with
## the height of the wizard's feet as the last argument to say which floor is meant.
## `height_3d_fn` may answer NAN where only the plain ground counts. Unset, all is as in 2D.
var height_3d_fn := Callable()      ## (x, z, ref_y) -> float
var walkable_3d_fn := Callable()    ## (x, z, ref_y) -> bool
var blocked_3d_fn := Callable()     ## (x, z, radius, ref_y) -> bool

var control_mode := WASD_AIM
var camera_mode: int = CameraRig.Mode.DIORAMA_25D
var aim_world_pos := Vector3.ZERO
var ground_pos := Vector3.ZERO      ## where the wizard stands
var ground_normal := Vector3.UP
var velocity := Vector2.ZERO        ## world XZ, after collision
var sprinting := false              ## and getting somewhere; aiming over the shoulder walks
var load_scale := 1.0               ## share of either speed left under what is carried
var facing := Vector3.FORWARD
var move_target := Vector3.ZERO
var has_move_target := false
var cast_timer := 0.0               ## counts down from CAST_TIME
var cast_cooldown := 0.0
var pose_fps := POSE_RATES[0]
var reveal := 0.0
var art_v2 := true

var _height_fn := Callable()
var _walkable_fn := Callable()
var _blocked_fn := Callable()
var _yaw := 0.0                     ## of the model, which faces +Z at 0
var _drive := Vector2.ZERO          ## velocity before collision
var _slide_side := 1.0
var _nearest := INF                 ## closest yet to the move target
var _stuck := 0.0
var _time := 0.0
var _stride := 0.0                  ## 0..1 through the Walk clip
var _pose_clock := 0.0
var _pack_bone := -1                ## -1 hangs the pack on the wizard itself
var _pack_offset := PACK_SEAT       ## from that bone
var _pack_mount: Node3D
var _plain: Look
var _refined: Look                  ## null until asked for, or if there is none to be had
var _lunge := 0.0                   ## metres ahead of where the wizard stands
var _staff_pitch := 0.0
var _staff_held := Quaternion.IDENTITY  ## how the clip alone holds the staff


func _init() -> void:
	name = "CozyPlayer"
	wizard = WizardMesh.new()
	wizard.name = "Wizard"
	add_child(wizard)
	_plain = Look.new(wizard.get_node("Model"), wizard.eye_mat)
	_staff_held = wizard.skeleton.get_bone_pose_rotation(wizard.staff_bone)

	_wear_backpack()
	set_art_version(art_v2)

	contact_shadow = ProvincePlayer._make_contact_shadow()
	add_child(contact_shadow)
	crystal_light = OmniLight3D.new()
	crystal_light.name = "CrystalLight"
	crystal_light.light_color = CYAN
	crystal_light.light_energy = 1.2
	crystal_light.light_specular = 0.2
	crystal_light.omni_range = 4.0
	crystal_light.omni_attenuation = 1.3
	crystal_light.shadow_enabled = false
	# It would burn the first-person staff white from this close.
	crystal_light.light_cull_mask &= ~CameraRig.ProvinceEyes.VIEW_LAYER
	add_child(crystal_light)

	aim_reticle = ProvincePlayer._make_ring("AimReticle", 0.34, 0.44, 4, CYAN)
	add_child(aim_reticle)
	waypoint_ring = ProvincePlayer._make_ring("WaypointRing", 0.38, 0.5, 1, AMBER)
	waypoint_ring.visible = false
	add_child(waypoint_ring)


## Call once this node is in the tree. `height_fn(x, z) -> float` is the ground, decks
## included; `walkable_fn(x, z) -> bool` says where feet may go and `blocked_fn(x, z, radius)
## -> bool` whether something stands in the way.
func setup(start_pos: Vector3, start_yaw: float, height_fn: Callable, walkable_fn: Callable, blocked_fn: Callable) -> void:
	_height_fn = height_fn
	_walkable_fn = walkable_fn
	_blocked_fn = blocked_fn
	teleport_to(start_pos, start_yaw)


## Puts the wizard on the ground at (pos.x, pos.z), standing still, or on the nearest open
## ground. With floors above one another pos.y picks the floor. Follow with
## CozyCameraRig.jump_to().
func teleport_to(pos: Vector3, yaw: float) -> void:
	velocity = Vector2.ZERO
	_drive = Vector2.ZERO
	sprinting = false
	cast_timer = 0.0
	cast_cooldown = 0.0
	clear_move_target()
	_turn_to(yaw + PI)
	ground_pos.y = pos.y
	var spot := _nearest_open(Vector2(pos.x, pos.z))
	_stand_at(spot.x, spot.y)
	aim_world_pos = ground_pos + facing * 4.0
	_place_reticle()
	_take_pose()


## One tick. `move_world_xz` comes from CozyCameraRig.world_move_from_input() and `aim_world`
## from its compute_aim_world(). `aim_hold` keeps the wizard facing the aim between casts.
## When `fired`, spawn a bolt at `origin` along `dir`.
func step_player(dt: float, move_world_xz: Vector2, sprint: bool, aim_world: Vector3, cast_pressed: bool,
		mode: int, aim_hold: bool) -> Dictionary:
	_time += dt
	cast_cooldown = maxf(0.0, cast_cooldown - dt)
	cast_timer = maxf(0.0, cast_timer - dt)
	aim_world_pos = aim_world
	camera_mode = mode
	if mode != CameraRig.Mode.DIORAMA_25D:
		clear_move_target()

	var hurry := sprint and not (aim_hold and mode == CameraRig.Mode.THIRD_PERSON_OTS)
	var speed := (SPRINT_SPEED if hurry else WALK_SPEED) * load_scale
	var wanted := move_world_xz.limit_length(1.0) * speed
	if wanted.length() > 0.05:
		clear_move_target()
	elif has_move_target:
		wanted = _toward_target(dt, speed)
	_move(dt, wanted)
	sprinting = hurry and velocity != Vector2.ZERO

	var fired := cast_pressed and cast_cooldown <= 0.0
	if fired:
		cast_cooldown = CAST_COOLDOWN
		cast_timer = CAST_TIME
	_face(dt, aim_hold, fired)
	_animate(dt, fired)
	_place_reticle()
	_show_body()
	var origin := crystal_world_position()
	return {"fired": fired, "origin": origin, "dir": CameraRig.shot_direction(origin, aim_world_pos, ground_pos, _ahead(), mode)}


## Swaps between the diorama's two control schemes, and returns the new one's name.
func toggle_control_mode() -> String:
	control_mode = CLICK_TO_MOVE if control_mode == WASD_AIM else WASD_AIM
	clear_move_target()
	_place_reticle()
	return get_control_mode_name()


func get_control_mode_name() -> String:
	return MODE_NAMES[control_mode]


## Walks toward a spot in a straight line, sliding round what it can. Gives up when it stops
## getting closer. Only for the diorama.
func set_move_target(world_pos: Vector3) -> void:
	if camera_mode != CameraRig.Mode.DIORAMA_25D:
		return
	move_target = Vector3(world_pos.x, _ground_at(world_pos.x, world_pos.z), world_pos.z)
	has_move_target = true
	_nearest = INF
	_stuck = 0.0
	waypoint_ring.transform = _flat_on_ground(move_target, 0.06)
	waypoint_ring.visible = true


func clear_move_target() -> void:
	has_move_target = false
	waypoint_ring.visible = false


func cycle_pose_rate() -> int:
	pose_fps = POSE_RATES[(POSE_RATES.find(pose_fps) + 1) % POSE_RATES.size()]
	return pose_fps


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	wizard.set_reveal(reveal)
	var glow := CYAN.lerp(PHOSPHOR, reveal)
	crystal_light.light_color = glow
	(aim_reticle.material_override as StandardMaterial3D).albedo_color = glow


## Where the wizard is drawn, for the camera to follow. A lunge does not tug at it.
func visual_position() -> Vector3:
	return ground_pos


## The crystal the player sees: the one before the eyes in first person, else the wizard's.
func crystal_world_position() -> Vector3:
	if camera_mode == CameraRig.Mode.FIRST_PERSON and camera_rig != null:
		return camera_rig.fp_crystal_position(ground_pos)
	return wizard.crystal_world_position()


# Two looks

## True shows the refined wizard, and the refined satchel from the third tier up; false the
## first ones. Pose, mount and crystal stay where they are. A model that cannot be read leaves
## the first one on.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	if use_v2 and _refined == null:
		_refined = _read_refined()
	backpack.refine(use_v2)
	# The wizard feeds these the reveal and the clock along with its own.
	for m in backpack.paints:
		if not wizard.materials.has(m):
			wizard.materials.append(m)
	wizard.set_reveal(reveal)

	var look := _refined if use_v2 and _refined != null else _plain
	_plain.model.visible = look == _plain
	if _refined != null:
		_refined.model.visible = look == _refined
	if wizard.skeleton == look.skeleton:
		return
	wizard.skeleton.set_bone_pose_rotation(wizard.staff_bone, _staff_held)
	wizard.skeleton = look.skeleton
	wizard.anim_player = look.clips
	wizard.eye_mat = look.eyes
	_staff_held = look.skeleton.get_bone_pose_rotation(wizard.staff_bone)
	if _pack_bone >= 0:
		_pack_mount.get_parent().remove_child(_pack_mount)
		look.skeleton.add_child(_pack_mount)
	if is_inside_tree() and _height_fn.is_valid():
		_take_pose()


## The other wizard, or null unless the bones are the same ones in the same order.
func _read_refined() -> Look:
	var model := Glb.load_scene(REFINED_WIZARD)
	if model == null:
		return null
	var found := model.find_children("*", "Skeleton3D", true, false)
	if found.is_empty() or _bone_names(found[0]) != _bone_names(_plain.skeleton):
		push_error("%s has other bones" % REFINED_WIZARD)
		model.free()
		return null
	model.name = "ModelRefined"
	wizard.add_child(model)
	var painted: Array[ShaderMaterial] = []
	var eyes: StandardMaterial3D = Glb.apply_diorama_materials(model, painted, 0.0, true).eye_mat
	wizard.materials.append_array(painted)
	return Look.new(model, eyes)


static func _bone_names(bones: Skeleton3D) -> PackedStringArray:
	var names := PackedStringArray()
	for i in bones.get_bone_count():
		names.append(bones.get_bone_name(i))
	return names


# The satchel

## Hangs the pack on the back, where the pose carries it and hiding the wizard hides it.
func _wear_backpack() -> void:
	var bones := wizard.skeleton
	for title in BACK_BONES:
		if _pack_bone < 0:
			_pack_bone = bones.find_bone(title)
	var mount: Node3D
	if _pack_bone >= 0:
		var hook := BoneAttachment3D.new()
		hook.bone_name = bones.get_bone_name(_pack_bone)
		hook.bone_idx = _pack_bone
		bones.add_child(hook)
		_pack_offset = bones.get_bone_global_rest(_pack_bone).affine_inverse() * PACK_SEAT
		mount = hook
	else:
		mount = Node3D.new()
		wizard.add_child(mount)
	mount.name = "BackpackMount"
	_pack_mount = mount
	backpack = Backpack.new(_pack_offset)
	mount.add_child(backpack)


## Shows the satchel of a tier, 0 to 3, bulging and glowing the more is in it.
func set_satchel_visual(tier: int, fill_ratio: float) -> void:
	backpack.dress(tier, fill_ratio)


## The middle of the pack, read from the pose itself, so it never trails a frame.
func backpack_world_position() -> Vector3:
	if _pack_bone < 0:
		return wizard.global_transform * _pack_offset.origin
	return wizard.skeleton.global_transform * wizard.skeleton.get_bone_global_pose(_pack_bone) * _pack_offset.origin


## Jostles the pack, as when something is taken out of it.
func trigger_backpack_rustle(duration := 0.7) -> void:
	backpack.rustle(duration)


# Ground

func is_open(x: float, z: float) -> bool:
	return _can_stand(x, z) and not _is_blocked(x, z, BODY_R)


func _ground_at(x: float, z: float) -> float:
	if height_3d_fn.is_valid():
		var floor_y: float = height_3d_fn.call(x, z, ground_pos.y)
		if not is_nan(floor_y):
			return floor_y
	return _height_fn.call(x, z)


func _can_stand(x: float, z: float) -> bool:
	return walkable_3d_fn.call(x, z, ground_pos.y) if walkable_3d_fn.is_valid() else _walkable_fn.call(x, z)


func _is_blocked(x: float, z: float, r: float) -> bool:
	return blocked_3d_fn.call(x, z, r, ground_pos.y) if blocked_3d_fn.is_valid() else _blocked_fn.call(x, z, r)


func _normal_at(x: float, z: float) -> Vector3:
	const E := 0.1
	const LEDGE := 0.15
	var here := _ground_at(x, z)
	# The drop at the edge of a deck or a cliff is no slope: count what lies across it as level.
	var rise := func(dx: float, dz: float) -> float:
		var by := _ground_at(x + dx, z + dz) - here
		return by if absf(by) < LEDGE else 0.0
	return Vector3(rise.call(-E, 0.0) - rise.call(E, 0.0), 2.0 * E, rise.call(0.0, -E) - rise.call(0.0, E)).normalized()


func _stand_at(x: float, z: float) -> void:
	ground_pos = Vector3(x, _ground_at(x, z), z)
	ground_normal = _normal_at(x, z)


## The closest open spot, feeling outward in rings.
func _nearest_open(at: Vector2) -> Vector2:
	const RING := 0.5
	const RINGS := 80
	const SPOKES := 24
	for ring in RINGS:
		for spoke in (SPOKES if ring > 0 else 1):
			var spot := at + Vector2.from_angle(spoke * TAU / SPOKES) * ring * RING
			if is_open(spot.x, spot.y):
				return spot
	return at


# Walking

func _move(dt: float, wanted: Vector2) -> void:
	# Letting go stops the wizard at once.
	_drive = Vector2.ZERO if wanted.is_zero_approx() else _drive.move_toward(wanted, ACCEL * dt)
	velocity = _slide(Vector2(ground_pos.x, ground_pos.z), _drive, dt)
	if velocity.length() < 0.05:
		velocity = Vector2.ZERO
		return
	_stand_at(ground_pos.x + velocity.x * dt, ground_pos.z + velocity.y * dt)


## The velocity that leads to the move target, or zero once there or stuck.
func _toward_target(dt: float, speed: float) -> Vector2:
	var way := Vector2(move_target.x - ground_pos.x, move_target.z - ground_pos.z)
	var left := way.length()
	# Sliding along a wall keeps the legs busy, so only getting closer counts.
	if left < _nearest - 0.02:
		_nearest = left
		_stuck = 0.0
	else:
		_stuck += dt
	if left <= ARRIVE or _stuck > STUCK_TIME:
		clear_move_target()
		return Vector2.ZERO
	return way / left * speed


## Turns a blocked velocity aside by the smallest angle that is clear, losing the part that
## ran into the wall. Works for walls at any angle, not just the axes.
func _slide(from: Vector2, v: Vector2, dt: float) -> Vector2:
	if v.is_zero_approx() or _clear(from, v, dt):
		return v
	for i in range(1, SLIDE_TRIES + 1):
		for side: float in [_slide_side, -_slide_side]:
			var angle := i * SLIDE_STEP
			if not _clear(from, _deflect(v, angle * side), dt):
				continue
			_slide_side = side
			# Home in on the exact angle, or the heading chatters between tries.
			var shut := angle - SLIDE_STEP
			for refine in 6:
				var mid := (shut + angle) * 0.5
				if _clear(from, _deflect(v, mid * side), dt):
					angle = mid
				else:
					shut = mid
			return _deflect(v, angle * side)
	return Vector2.ZERO


static func _deflect(v: Vector2, angle: float) -> Vector2:
	return v.rotated(angle) * cos(angle)


func _clear(from: Vector2, v: Vector2, dt: float) -> bool:
	var next := from + v * dt
	var ahead := from + v.normalized() * BODY_R
	return is_open(next.x, next.y) and is_open(ahead.x, ahead.y) \
			and absf(_ground_at(ahead.x, ahead.y) - ground_pos.y) <= MAX_STEP


# Aiming

## Level, toward the aim. Straight ahead when the aim is underfoot.
func _toward_aim() -> Vector3:
	if camera_mode == CameraRig.Mode.FIRST_PERSON and camera_rig != null:
		return Vector3(-sin(camera_rig.orbit_yaw), 0.0, -cos(camera_rig.orbit_yaw))
	var way := Vector3(aim_world_pos.x - ground_pos.x, 0.0, aim_world_pos.z - ground_pos.z)
	return way.normalized() if way.length() > 0.15 else facing


## The way to shoot when the aim is too close to give one.
func _ahead() -> Vector3:
	if camera_mode == CameraRig.Mode.DIORAMA_25D or camera_rig == null:
		return facing
	return camera_rig._ahead()


func _face(dt: float, aim_hold: bool, fired: bool) -> void:
	var held := aim_hold and (camera_mode != CameraRig.Mode.DIORAMA_25D or control_mode == WASD_AIM)
	if fired or camera_mode == CameraRig.Mode.FIRST_PERSON:
		# At once, so the bolt leaves from the right side.
		var aim := _toward_aim()
		_turn_to(atan2(aim.x, aim.z))
	elif cast_timer > 0.0 or held:
		var aim := _toward_aim()
		_turn_to(lerp_angle(_yaw, atan2(aim.x, aim.z), 1.0 - exp(-AIM_TURN * dt)))
	elif velocity != Vector2.ZERO:
		_turn_to(lerp_angle(_yaw, atan2(velocity.x, velocity.y), 1.0 - exp(-WALK_TURN * dt)))


func _turn_to(yaw: float) -> void:
	_yaw = wrapf(yaw, -PI, PI)
	facing = Vector3(sin(_yaw), 0.0, cos(_yaw))


## Only the diorama has a reticle on the ground. Click-to-move shows it just while casting:
## there the cursor picks spots to walk to.
func _place_reticle() -> void:
	aim_reticle.visible = camera_mode == CameraRig.Mode.DIORAMA_25D and (control_mode == WASD_AIM or cast_timer > 0.0)
	if aim_reticle.visible:
		aim_reticle.transform = _flat_on_ground(aim_world_pos, 0.07)


func _show_body() -> void:
	var hidden := camera_rig.should_hide_wizard() if camera_rig != null else camera_mode == CameraRig.Mode.FIRST_PERSON
	wizard.visible = not hidden
	contact_shadow.visible = not hidden


# Posing

func _animate(dt: float, fired: bool) -> void:
	var speed := velocity.length()
	if speed > 0.0:
		# Backing away from the aim walks the steps in reverse.
		var way := -1.0 if velocity.dot(Vector2(facing.x, facing.z)) < -0.1 * speed else 1.0
		_stride = fposmod(_stride + way * CADENCE * sqrt(speed / WALK_SPEED) * 0.5 * dt, 1.0)
	_pose_clock += dt * pose_fps
	# The slack keeps 60 fps at one pose per 60 Hz tick despite rounding. A cast is answered
	# now, not at the next pose.
	if fired or _pose_clock >= 1.0 - 1e-4:
		_pose_clock = 0.0 if fired or _pose_clock >= 2.0 else maxf(0.0, _pose_clock - 1.0)
		_take_pose()
	else:
		_place_body()
	wizard.set_clock(_time)
	backpack.step(dt)


## Throws the drawn wizard `lunge_m` ahead and turns the staff in the fist by `staff_pitch_rad`,
## as CozyMelee.get_body_lunge_offset() and get_staff_butt_pitch_rad() have it. Where the wizard
## stands, and what is bumped into, stay the same. Zeros put everything back.
func apply_melee_pose(lunge_m: float, staff_pitch_rad: float) -> void:
	if lunge_m == _lunge and staff_pitch_rad == _staff_pitch:
		return
	_lunge = lunge_m
	_staff_pitch = staff_pitch_rad
	_turn_staff()
	_place_body()


func _turn_staff() -> void:
	wizard.skeleton.set_bone_pose_rotation(wizard.staff_bone, _staff_held * Quaternion(Vector3.RIGHT, _staff_pitch))
	wizard.skeleton.force_update_all_bone_transforms()


func _take_pose() -> void:
	wizard.skeleton.set_bone_pose_rotation(wizard.staff_bone, _staff_held)
	var moving := velocity != Vector2.ZERO
	if cast_timer > 0.0:
		var steps: Array[Transform3D] = []
		if moving:
			_seek("Walk", _stride)
			for bone in wizard.foot_bones:
				steps.append(wizard.skeleton.get_bone_pose(bone))
		_seek("Cast", 1.0 - cast_timer / CAST_TIME)
		# The feet walk on under the cast.
		for i in steps.size():
			wizard.skeleton.set_bone_pose(wizard.foot_bones[i], steps[i])
	elif moving:
		_seek("Walk", _stride)
	else:
		_seek("Idle", fposmod(_time * IDLE_RATE / wizard.anim_player.get_animation("Idle").length, 1.0))
	var blink := fmod(_time, BLINK_EVERY) / BLINK_TIME
	wizard.set_blink(sin(PI * blink) if blink < 1.0 else 0.0)
	_staff_held = wizard.skeleton.get_bone_pose_rotation(wizard.staff_bone)
	_turn_staff()
	_place_body()


## Lays down a clip, `share` of the way through it.
func _seek(clip: String, share: float) -> void:
	var clips := wizard.anim_player
	clips.assigned_animation = clip
	clips.seek(clampf(share, 0.0, 1.0) * clips.get_animation(clip).length, true, true)


func _place_body() -> void:
	var tilt := Basis(Quaternion(Vector3.UP, Vector3.UP.lerp(ground_normal, LEAN).normalized()))
	var at := ground_pos + facing.slide(ground_normal) * _lunge
	wizard.transform = Transform3D(tilt * Basis(Vector3.UP, _yaw), at)
	wizard.sync_markers()
	contact_shadow.transform = Transform3D(Basis(Quaternion(Vector3.UP, ground_normal)), at + ground_normal * 0.02)
	crystal_light.position = crystal_world_position()


func _flat_on_ground(at: Vector3, lift: float) -> Transform3D:
	var normal := _normal_at(at.x, at.z)
	return Transform3D(Basis(Quaternion(Vector3.UP, normal)), Vector3(at.x, _ground_at(at.x, at.z), at.z) + normal * lift)
