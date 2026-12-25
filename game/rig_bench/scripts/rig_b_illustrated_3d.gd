extends Node3D
## Rig B: the wizard as a toon-shaded, ink-outlined mesh. The pose clock can run
## slower than the game, holding each pose like a drawing shot on twos.
##
## A held pose includes where the wizard stands. Holding only the limbs while the
## body glides would make the planted feet skate between poses.

const Design := preload("res://rig_bench/scripts/wizard_design.gd")
const Kinematics := preload("res://rig_bench/scripts/wizard_kinematics.gd")
const WizardMesh := preload("res://rig_bench/scripts/wizard_mesh_3d.gd")

const POSE_RATES: Array[int] = [12, 15, 60]

var wizard: WizardMesh
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var aura: MeshInstance3D
var pose_fps := 60
var pose_updates := 0

var _clock := 1.0


func _init() -> void:
	name = "RigB"
	wizard = WizardMesh.new()
	wizard.name = "Wizard"
	add_child(wizard)
	contact_shadow = Design.make_contact_shadow()
	add_child(contact_shadow)
	crystal_light = Design.make_crystal_light()
	add_child(crystal_light)
	aura = Design.make_crystal_aura()
	add_child(aura)


func cycle_pose_rate() -> void:
	set_pose_rate(POSE_RATES[(POSE_RATES.find(pose_fps) + 1) % POSE_RATES.size()])


func set_pose_rate(fps: int) -> void:
	pose_fps = fps
	_clock = 1.0


func apply(kin: Kinematics, _camera: Basis, dt: float) -> void:
	_clock += dt * pose_fps
	# The slack keeps 60 fps at one pose per 60 Hz tick despite rounding.
	if _clock < 1.0 - 1e-4:
		return
	_clock = maxf(0.0, _clock - 1.0) if _clock < 2.0 else 0.0
	pose_updates += 1
	_take_pose(kin)


func _take_pose(kin: Kinematics) -> void:
	var turn := Basis(Vector3.UP, kin.yaw)
	wizard.position = kin.ground_pos
	var cloak := kin.cloak_transform() * Transform3D(turn, Vector3.ZERO)
	wizard.cloak.transform = cloak
	wizard.head.transform = Transform3D(turn, kin.world_head_pos - kin.ground_pos)
	wizard.hat_tip.basis = turn.inverse() * _lean(kin.hat_tip_lean) * turn
	wizard.eyes.scale = Vector3(1.0, 1.0 - 0.92 * kin.blink_amount, 1.0)
	wizard.staff.transform = Transform3D(_lean(kin.staff_lag) * turn,
		cloak * Design.HAND + Vector3.UP * kin.staff_raise())

	var tilt := Design.ground_transform(Vector3.ZERO, kin.ground_normal).basis
	for i in 2:
		wizard.boots[i].transform = Transform3D(tilt * turn, kin.foot_pos[i] - kin.ground_pos)
	contact_shadow.transform = Design.ground_transform(kin.ground_pos, kin.ground_normal)
	crystal_light.position = crystal_position()
	aura.position = crystal_light.position


func crystal_position() -> Vector3:
	return wizard.transform * wizard.staff.transform * wizard.crystal.position


## Tips a part over toward a world direction, by its length in radians.
static func _lean(toward: Vector2) -> Basis:
	var angle := toward.length()
	if angle < 1e-5:
		return Basis.IDENTITY
	return Basis(Vector3.UP.cross(Vector3(toward.x, 0.0, toward.y) / angle), angle)
