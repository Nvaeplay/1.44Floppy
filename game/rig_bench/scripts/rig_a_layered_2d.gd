extends Node3D
## Rig A: the layered 2D wizard on an upright billboard. Two SubViewports draw the
## same pose, one in ink and one as surface normals, and a lit, alpha-scissored
## quad puts them in the 3D scene.
##
## The rig node stays at the origin; its children are placed in world space.

const Design := preload("res://rig_bench/scripts/wizard_design.gd")
const Kinematics := preload("res://rig_bench/scripts/wizard_kinematics.gd")
const Layers := preload("res://rig_bench/scripts/wizard_layers_2d.gd")

## Facing must pass this far beyond a boundary before the drawing flips, so a
## heading that sits on the boundary does not flicker.
const HYSTERESIS := deg_to_rad(3.0)
const QUAD_CENTRE := Layers.SPAN * 0.5 - Layers.BELOW

var diffuse_viewport: SubViewport
var normal_viewport: SubViewport
var diffuse: Layers
var normals: Layers
var quad: MeshInstance3D
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var aura: MeshInstance3D

var view := 0
var snap_count := 0
var staff_flips := 0
var plane_right := Vector3.RIGHT
var plane_toward := Vector3.BACK
var pose := Layers.Pose.new()

var _started := false


func _init() -> void:
	name = "RigA"
	diffuse_viewport = _make_viewport("DiffuseViewport")
	diffuse = Layers.new()
	diffuse.setup(Layers.Mode.DIFFUSE)
	diffuse_viewport.add_child(diffuse)
	normal_viewport = _make_viewport("NormalViewport")
	normals = Layers.new()
	normals.setup(Layers.Mode.NORMAL)
	normal_viewport.add_child(normals)

	quad = MeshInstance3D.new()
	quad.name = "Billboard"
	var mesh := QuadMesh.new()
	mesh.size = Vector2(Layers.SPAN, Layers.SPAN)
	quad.mesh = mesh
	quad.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	# The shader turns the quad after culling has judged the unturned one.
	quad.extra_cull_margin = Layers.SPAN * 0.5
	add_child(quad)

	contact_shadow = Design.make_contact_shadow()
	add_child(contact_shadow)
	crystal_light = Design.make_crystal_light()
	add_child(crystal_light)
	aura = Design.make_crystal_aura()
	add_child(aura)


func _ready() -> void:
	var m := StandardMaterial3D.new()
	m.albedo_texture = diffuse_viewport.get_texture()
	m.normal_enabled = true
	m.normal_texture = normal_viewport.get_texture()
	m.normal_scale = 1.0
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	m.alpha_scissor_threshold = 0.5
	m.billboard_mode = BaseMaterial3D.BILLBOARD_FIXED_Y
	# Lights behind the plane must still find a surface to cast a shadow from.
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.roughness = 1.0
	m.metallic_specular = 0.0
	quad.material_override = m


func _make_viewport(title: String) -> SubViewport:
	var v := SubViewport.new()
	v.name = title
	v.size = Vector2i(Layers.TEXTURE_PX, Layers.TEXTURE_PX)
	v.transparent_bg = true
	v.disable_3d = true
	v.gui_disable_input = true
	v.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(v)
	return v


func apply(kin: Kinematics, camera: Basis, _dt: float) -> void:
	plane_toward = Vector3(camera.z.x, 0.0, camera.z.z).normalized()
	plane_right = Vector3.UP.cross(plane_toward)
	# A move toward the camera lands lower on screen. The plane has no depth, so
	# the drawing has to shift instead.
	var drop := camera.z.y / maxf(0.2, Vector2(camera.z.x, camera.z.z).length())
	_pick_view(wrapf(kin.yaw - atan2(plane_toward.x, plane_toward.z), -PI, PI))

	var top := kin.cloak_top_offset()
	var top2 := Vector2(top.dot(plane_right), top.y - top.dot(plane_toward) * drop)
	var hem2 := Vector2(kin.cloak_hem_offset().dot(plane_right), 0.0)
	var k := (top2 - hem2) / (Design.SHOULDER_Y - Design.HEM_Y)
	pose.view = view
	pose.cloak = Transform2D(Vector2(1.0, slope_across(kin)), Vector2(k.x, 1.0 + k.y), hem2 - k * Design.HEM_Y)

	var head := kin.world_head_pos - kin.ground_pos - Vector3.UP * Design.HEAD_Y
	pose.head = Vector2(head.dot(plane_right), head.y - head.dot(plane_toward) * drop)
	pose.tip_turn = -Vector3(kin.hat_tip_lean.x, 0.0, kin.hat_tip_lean.y).dot(plane_right)
	pose.staff_turn = -Vector3(kin.staff_lag.x, 0.0, kin.staff_lag.y).dot(plane_right)
	pose.grip = pose.cloak * Layers.project(Design.HAND, view) + Vector2(0.0, kin.staff_raise())
	pose.blink = kin.blink_amount
	for i in 2:
		pose.feet[i] = _foot_on_plane(kin, i)
	diffuse.apply(pose)
	normals.apply(pose)

	quad.position = kin.ground_pos + Vector3.UP * QUAD_CENTRE
	contact_shadow.transform = Design.ground_transform(kin.ground_pos, kin.ground_normal)
	crystal_light.position = crystal_position(kin)
	aura.position = crystal_light.position


## Where the drawn crystal is in the world, with its true depth restored.
func crystal_position(kin: Kinematics) -> Vector3:
	var p := pose.grip + Vector2(0.0, Design.CRYSTAL_Y - Design.GRIP_Y).rotated(pose.staff_turn)
	return kin.ground_pos + plane_right * p.x + Vector3.UP * p.y \
		+ plane_toward * Layers.model_depth(Design.HAND, view)


## World position of a drawn sole.
func sole_position(kin: Kinematics, foot: int) -> Vector3:
	return kin.ground_pos + plane_right * pose.feet[foot].x + Vector3.UP * pose.feet[foot].y


func slope_across(kin: Kinematics) -> float:
	return kin.slope.x * plane_right.x + kin.slope.y * plane_right.z


## Clearance above a slope, in metres, for a rigid upright plane and for the hem
## after shearing. `across` is the ground's rise per metre along the plane.
static func slope_clearance(across: float) -> Dictionary:
	var half := Layers.SPAN * 0.5
	return {
		quad_corner = -Layers.BELOW - half * absf(across),
		hem_rigid = Design.HEM_Y - Design.HEM_R * absf(across),
		hem_sheared = Design.HEM_Y,
	}


func _pick_view(rel: float) -> void:
	if _started and absf(angle_difference(view * Layers.VIEW_STEP, rel)) <= Layers.VIEW_STEP * 0.5 + HYSTERESIS:
		return
	var next := posmod(roundi(rel / Layers.VIEW_STEP), 8)
	if _started and next != view:
		snap_count += 1
		if Layers.staff_in_front(next) != Layers.staff_in_front(view):
			staff_flips += 1
	view = next
	_started = true


## Boots can only land on the line where the plane meets the ground. Travel toward
## or away from the camera has nowhere to go.
func _foot_on_plane(kin: Kinematics, i: int) -> Vector2:
	var x := (kin.foot_pos[i] - kin.ground_pos).dot(plane_right)
	var at := kin.ground_pos + plane_right * x
	return Vector2(x, kin.height_at.call(at.x, at.z) - kin.ground_pos.y + kin.foot_lift[i])
