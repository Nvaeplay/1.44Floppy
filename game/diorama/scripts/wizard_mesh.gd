extends Node3D
## The royal-violet wizard: wizard.glb in the diorama's shaders, and the few bones that
## are posed by hand over its clips. Feet at y = 0, facing +Z, staff in the hand at -X.

const GlbLoader := preload("res://diorama/scripts/glb_loader.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")

const MODEL := "res://diorama/assets/models/wizard.glb"
const CRYSTAL_AT := Vector3(0.0, 0.622, 0.0)       ## from the Staff bone
## The ground right under each ankle at rest: left, then right.
const SOLES: Array[Vector3] = [Vector3(0.095, 0.0, 0.180), Vector3(-0.095, 0.0, 0.180)]
const TOE := 0.150                  ## how far the boot reaches ahead of that
const EYE_SHUT := Color("#0c061c")
const PHOSPHOR := Color("22b86b")


## Flat-shaded triangles, for the staff bolt.
class Sculpt:
	var pts := PackedVector3Array()
	var nrm := PackedVector3Array()
	var uv := PackedVector2Array()

	func facet(a: Vector3, b: Vector3, c: Vector3, ua: Vector2, ub: Vector2, uc: Vector2) -> void:
		var n := (c - a).cross(b - a).normalized()
		pts.append_array([a, b, c])
		nrm.append_array([n, n, n])
		uv.append_array([ua, ub, uc])

	func to_mesh(material: Material) -> ArrayMesh:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		arrays[Mesh.ARRAY_NORMAL] = nrm
		arrays[Mesh.ARRAY_TEX_UV] = uv
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		mesh.surface_set_material(0, material)
		return mesh


var skeleton: Skeleton3D
var anim_player: AnimationPlayer
var materials: Array[Material] = []
var eye_mat: StandardMaterial3D
var reveal := 0.0
var boots: Array[Node3D] = []       ## markers on the soles, moved by sync_markers()

var staff_bone := -1
var head_bone := -1
var hat_mid_bone := -1
var hat_tip_bone := -1
var foot_bones: Array[int] = []


func _init() -> void:
	var model := GlbLoader.load_scene(MODEL)
	model.name = "Model"
	add_child(model)
	skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	anim_player = model.find_children("*", "AnimationPlayer", true, false)[0]
	var painted: Array[ShaderMaterial] = []
	eye_mat = GlbLoader.apply_diorama_materials(model, painted, 0.0, true).eye_mat
	materials.assign(painted)

	staff_bone = skeleton.find_bone("Staff")
	head_bone = skeleton.find_bone("Head")
	hat_mid_bone = skeleton.find_bone("Hat_Mid")
	hat_tip_bone = skeleton.find_bone("Hat_Tip")
	foot_bones = [skeleton.find_bone("Foot_L"), skeleton.find_bone("Foot_R")]
	for i in 2:
		var sole := Node3D.new()
		sole.name = "Sole%d" % i
		sole.position = SOLES[i]
		add_child(sole)
		boots.append(sole)


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in materials:
		reveal_material(m, reveal)


## Feeds the shaders' animation clock, in seconds.
func set_clock(seconds: float) -> void:
	for m in materials:
		if m is ShaderMaterial:
			m.set_shader_parameter("clock", seconds)


## 0 is wide open, 1 shut.
func set_blink(amount: float) -> void:
	eye_mat.albedo_color = Pal.AMBER_2.lerp(EYE_SHUT, amount)


## Read from the pose itself, so it never trails the drawing by a frame.
func crystal_world_position() -> Vector3:
	return skeleton.global_transform * skeleton.get_bone_global_pose(staff_bone) * CRYSTAL_AT


# ------------------------------------------------------------- posing over a clip
# All in the wizard's own space, which is also the skeleton's.

## Puts the head `ahead` metres in front of its rest place. With `add`, the clip's own
## reach stays underneath instead of being replaced.
func reach_head(ahead: float, add: bool) -> void:
	var pose := skeleton.get_bone_global_pose(head_bone)
	var from := pose.origin.z if add else skeleton.get_bone_global_rest(head_bone).origin.z
	pose.origin.z = from + ahead
	_set_global(head_bone, pose)


## Tips the end of the hat about its own joint.
func lean_hat_tip(lean: Basis) -> void:
	var pose := skeleton.get_bone_global_pose(hat_tip_bone)
	_set_global(hat_tip_bone, Transform3D(lean * pose.basis, pose.origin))


## Stands a boot with its sole exactly at `sole`, on ground tilted by `tilt`. In the air
## it keeps the clip's pitch, as far as `lift` leaves room for the toe.
func place_foot(i: int, sole: Vector3, tilt: Basis, lift: float) -> void:
	var bone := foot_bones[i]
	var rest := skeleton.get_bone_global_rest(bone)
	var swing := (skeleton.get_bone_global_pose(bone).basis * rest.basis.inverse()).get_rotation_quaternion()
	var room := asin(clampf(lift / TOE, 0.0, 1.0))
	swing = Quaternion.IDENTITY.slerp(swing, minf(1.0, room / maxf(swing.get_angle(), 1e-4)))
	_set_global(bone, Transform3D(tilt * Basis(swing), sole) * Transform3D(rest.basis, rest.origin - SOLES[i]))


## Moves the sole markers to where the posed boots really are.
func sync_markers() -> void:
	for i in 2:
		var bone := foot_bones[i]
		boots[i].position = skeleton.get_bone_global_pose(bone) * (skeleton.get_bone_global_rest(bone).affine_inverse() * SOLES[i])


func _set_global(bone: int, pose: Transform3D) -> void:
	var local := skeleton.get_bone_global_pose(skeleton.get_bone_parent(bone)).affine_inverse() * pose
	skeleton.set_bone_pose_position(bone, local.origin)
	skeleton.set_bone_pose_rotation(bone, local.basis.get_rotation_quaternion())


# ----------------------------------------------------------- shared with the bolt

static func crystal_material() -> Material:
	return GlbLoader.crystal_material()


static func reveal_material(m: Material, amount: float) -> void:
	if m is ShaderMaterial:
		m.set_shader_parameter("reveal", amount)
	elif m is StandardMaterial3D:
		m.albedo_color = Color.WHITE.lerp(PHOSPHOR, amount)


## A six-sided diamond with flat faces, one painted facet to each side.
static func sculpt_crystal(radius: float, half: float) -> Sculpt:
	var g := Sculpt.new()
	var top := Vector3.UP * half
	for i in 6:
		var a := i * PI / 3.0
		var b := (i + 1) * PI / 3.0
		var p := Vector3(sin(a), 0.0, cos(a)) * radius
		var q := Vector3(sin(b), 0.0, cos(b)) * radius
		var u0 := (i + 0.02) / 6.0
		var u1 := (i + 0.98) / 6.0
		var mid := (u0 + u1) * 0.5
		g.facet(p, top, q, Vector2(u0, 0.5), Vector2(mid, 0.02), Vector2(u1, 0.5))
		g.facet(q, -top, p, Vector2(u1, 0.5), Vector2(mid, 0.98), Vector2(u0, 0.5))
	return g
