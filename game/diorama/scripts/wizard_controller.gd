extends Node3D
## Drives the wizard: input to kinematics to pose. Keep this node at the origin; the
## wizard moves inside it in world coordinates.
##
## The pose clock runs slower than the game, holding each pose like a drawing. A
## held pose includes where the wizard stands: holding only the limbs while the
## body glides would make planted boots skate between poses.

const Kinematics := preload("res://diorama/scripts/wizard_kinematics.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")

const POSE_RATES: Array[int] = [12, 15, 60]
const CAST_COOLDOWN := 0.35
const CAST_TIME := 0.4167           ## the length of the Cast clip
const IDLE_RATE := 0.45             ## slows the Idle clip down to a breath
const HEAD_SHARE := 0.75            ## of the kinematic head bob: Standard is then the clip's own reach
const HAT_SHARE := 0.5              ## of the kinematic hat lag, on top of the clip's own

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")

var wizard: WizardMesh
var kin: Kinematics
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var pose_fps := 15
var pose_updates := 0
var cast_pose_timer := 0.0          ## counts down from CAST_TIME
var cast_cooldown := 0.0

var _clock := 1.0
var _time := 0.0


func _init() -> void:
	kin = Kinematics.new()
	wizard = WizardMesh.new()
	wizard.name = "Wizard"
	add_child(wizard)
	var clips := wizard.anim_player
	clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	clips.get_animation("Idle").loop_mode = Animation.LOOP_LINEAR
	clips.get_animation("Walk").loop_mode = Animation.LOOP_LINEAR
	clips.get_animation("Cast").loop_mode = Animation.LOOP_NONE
	contact_shadow = _make_contact_shadow()
	add_child(contact_shadow)
	crystal_light = OmniLight3D.new()
	crystal_light.name = "CrystalLight"
	crystal_light.light_color = CYAN
	crystal_light.light_energy = 1.1
	crystal_light.light_specular = 0.2
	crystal_light.omni_range = 2.6
	crystal_light.omni_attenuation = 1.3
	add_child(crystal_light)


## `height_fn(x, z) -> float` and `walkable_fn(x, z) -> bool`. The default yaw looks
## north-east along the bridge, showing the opening camera the moon on the cloak.
func setup(height_fn: Callable, walkable_fn: Callable, start_pos: Vector3, start_yaw := 2.356) -> void:
	if height_fn.is_valid():
		kin.height_at = height_fn
	if walkable_fn.is_valid():
		kin.can_walk = walkable_fn
	reset_to(start_pos, start_yaw)


func reset_to(pos: Vector3, yaw: float) -> void:
	kin.teleport(pos.x, pos.z, yaw)
	cast_pose_timer = 0.0
	cast_cooldown = 0.0
	_clock = 0.0
	_take_pose()


## One fixed tick. `wanted_world_dir` is world XZ, up to length 1. When `fired`,
## spawn a staff bolt at `origin` along `dir`.
func step_wizard(dt: float, wanted_world_dir: Vector2, cast_pressed: bool) -> Dictionary:
	_time += dt
	cast_cooldown = maxf(0.0, cast_cooldown - dt)
	cast_pose_timer = maxf(0.0, cast_pose_timer - dt)
	kin.step(dt, wanted_world_dir.limit_length(1.0) * Kinematics.WALK_SPEED)

	var fired := cast_pressed and cast_cooldown <= 0.0
	if fired:
		cast_cooldown = CAST_COOLDOWN
		cast_pose_timer = CAST_TIME
		_clock = 1.0        # Answer the button now, not at the next pose.
	_clock += dt * pose_fps
	# The slack keeps 60 fps at one pose per 60 Hz tick despite rounding.
	if fired or _clock >= 1.0 - 1e-4:
		_clock = 0.0 if fired or _clock >= 2.0 else maxf(0.0, _clock - 1.0)
		_take_pose()
	wizard.set_clock(_time)
	return {"fired": fired, "origin": wizard.crystal_world_position(), "dir": kin.facing}


func apply_input(dt: float, move_world_xz: Vector2, cast_pressed: bool) -> Dictionary:
	return step_wizard(dt, move_world_xz, cast_pressed)


func cycle_pose_rate() -> int:
	pose_fps = POSE_RATES[(POSE_RATES.find(pose_fps) + 1) % POSE_RATES.size()]
	_clock = 1.0
	return pose_fps


func cycle_bob() -> String:
	kin.bob_preset = (kin.bob_preset + 1) % Kinematics.BOB_NAMES.size()
	return Kinematics.BOB_NAMES[kin.bob_preset]


func set_reveal(amount: float) -> void:
	wizard.set_reveal(amount)
	crystal_light.light_color = CYAN.lerp(PHOSPHOR, wizard.reveal)


## Where the wizard is drawn, which holds still between poses.
func visual_position() -> Vector3:
	return wizard.position


func _take_pose() -> void:
	pose_updates += 1
	var turn := Basis(Vector3.UP, kin.yaw)
	wizard.transform = Transform3D(turn, kin.stand_pos())
	_seek_clip()

	if cast_pose_timer <= 0.0:
		# The walk's own head bob gives way to the kinematic one, which has presets.
		wizard.reach_head(kin.head_local_offset * HEAD_SHARE, not kin.is_walking)
		wizard.lean_hat_tip(turn.inverse() * _lean(kin.hat_tip_lean * HAT_SHARE) * turn)

	# The boots go where the kinematics planted them, whatever the clip says.
	var normal := kin.ground_normal
	var side := normal.cross(Vector3.BACK).normalized()
	var ground := Basis(side, normal, side.cross(normal))
	var to_wizard := wizard.transform.affine_inverse()
	for i in 2:
		wizard.place_foot(i, to_wizard * kin.foot_pos[i], turn.inverse() * ground * turn, kin.foot_lift[i])

	wizard.set_blink(kin.blink_amount)
	wizard.skeleton.force_update_all_bone_transforms()
	wizard.sync_markers()
	contact_shadow.transform = Transform3D(ground, kin.ground_pos + normal * 0.012)
	crystal_light.position = wizard.crystal_world_position()


## Lays down the clip for this moment. The kinematics are the clock for Walk, so its
## footfalls are theirs.
func _seek_clip() -> void:
	var clips := wizard.anim_player
	var clip := "Idle"
	if cast_pose_timer > 0.0:
		clip = "Cast"
	elif kin.is_walking:
		clip = "Walk"
	var length := clips.get_animation(clip).length
	var at := fposmod(_time * IDLE_RATE, length)
	if clip == "Cast":
		at = clampf(CAST_TIME - cast_pose_timer, 0.0, length)
	elif clip == "Walk":
		at = fposmod((kin.step_count % 2 + kin.foot_phase) * 0.5, 1.0) * length
	clips.assigned_animation = clip
	clips.seek(at, true, true)


## Tips a part over toward a world direction, by its length in radians.
static func _lean(toward: Vector2) -> Basis:
	var angle := toward.length()
	if angle < 1e-5:
		return Basis.IDENTITY
	return Basis(Vector3.UP.cross(Vector3(toward.x, 0.0, toward.y) / angle), angle)


static func _make_contact_shadow() -> MeshInstance3D:
	var fade := Gradient.new()
	fade.set_color(0, Color(0.035, 0.02, 0.095, 0.78))
	fade.set_color(1, Color(0.035, 0.02, 0.095, 0.0))
	fade.add_point(0.62, Color(0.035, 0.02, 0.095, 0.55))
	var disc := GradientTexture2D.new()
	disc.gradient = fade
	disc.width = 32
	disc.height = 32
	disc.fill = GradientTexture2D.FILL_RADIAL
	disc.fill_from = Vector2(0.5, 0.5)
	disc.fill_to = Vector2(1.0, 0.5)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_texture = disc
	var mesh := PlaneMesh.new()
	mesh.size = Vector2(1.16, 1.16)
	mesh.material = m
	var node := MeshInstance3D.new()
	node.name = "ContactShadow"
	node.mesh = mesh
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node
