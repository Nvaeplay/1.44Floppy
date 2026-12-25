extends Node3D
## The wizard on foot in the province: walking, aiming, casting and click-to-move. Keep
## this node at the origin; the wizard moves inside it in world coordinates.
##
## Call step_player() once per physics tick. The body glides every tick, while the limbs
## hold each pose for a moment, like drawings.
##
## Yaw in setup() and teleport_to() follows ProvinceData.WARPS: 0 looks along -Z, north.

const Data := preload("res://province/scripts/province_data.gd")
const Relief := preload("res://province/scripts/province_relief.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")

enum { WASD_AIM, CLICK_TO_MOVE }
const MODE_NAMES: Array[String] = ["WASD + Mouse Aim", "Click-to-Move"]

const WALK_SPEED := 3.4
const SPRINT_SPEED := 6.8
const ACCEL := 45.0
const MAX_SLOPE := 42.0
## The deepest river the wizard wades into. Fords are shallower; the bog has no such limit.
const WADE := 0.5

## Half the length of a bridge deck, how far its solid sides reach, and where they start.
const DECK_HALF := 12.0
const DECK_SIDE := 2.5
const DECK_WALK := 2.05

const BODY_R := 0.3                 ## how far ahead collision looks
const SLIDE_STEP := deg_to_rad(7.5)
const SLIDE_TRIES := 10             ## up to 75 degrees off; head-on stops

const ARRIVE := 0.25
const STUCK_TIME := 0.4

const AIM_TURN := 30.0              ## how briskly the wizard turns to the aim, per second
const WALK_TURN := 14.0
const LEAN := 0.35                  ## share of the ground's tilt the body takes on

const POSE_RATES: Array[int] = [12, 15, 60]
const CAST_COOLDOWN := 0.35
const CAST_TIME := 0.4167           ## the length of the Cast clip
const IDLE_RATE := 0.45             ## slows the Idle clip down to a breath
const CADENCE := 5.2                ## steps per second at WALK_SPEED
const BLINK_EVERY := 3.1
const BLINK_TIME := 0.17

const CYAN := Color("24c8ff")
const PHOSPHOR := Color("68ffae")
const AMBER := Color("ffc828")

var wizard: WizardMesh
var contact_shadow: MeshInstance3D
var crystal_light: OmniLight3D
var aim_reticle: MeshInstance3D
var waypoint_ring: MeshInstance3D

var control_mode := WASD_AIM
## Set true to keep facing the aim between casts, for instance while a button is held.
var aim_active := false
var aim_world_pos := Vector3.ZERO
var ground_pos := Vector3.ZERO      ## where the wizard stands
var ground_normal := Vector3.UP
var velocity := Vector2.ZERO        ## world XZ, after collision
var facing := Vector3.FORWARD
var move_target := Vector3.ZERO
var has_move_target := false
var cast_timer := 0.0               ## counts down from CAST_TIME
var cast_cooldown := 0.0
var pose_fps := 15
var reveal := 0.0

## Optional, for a province with things standing in it; set them before setup().
## obstacle_fn(x, z, radius) -> bool: whether something solid is in the way.
var obstacle_fn := Callable()
## deck_fn(x, z) -> float: height of the boardwalk or pier there, NAN where there is none.
var deck_fn := Callable()

var _height_at: Callable = Terrain.sample_height
var _is_deep: Callable = Terrain.is_in_deep_water
var _bridges: Array[Dictionary] = []
var _yaw := 0.0                     ## of the model, which faces +Z at 0
var _drive := Vector2.ZERO          ## velocity before collision
var _slide_side := 1.0
var _nearest := INF                 ## closest yet to the move target
var _stuck := 0.0
var _time := 0.0
var _stride := 0.0                  ## 0..1 through the Walk clip
var _pose_clock := 0.0
var _foot_bones: Array[int] = []


func _init() -> void:
	name = "ProvincePlayer"
	wizard = WizardMesh.new()
	wizard.name = "Wizard"
	add_child(wizard)
	for bone: String in ["Foot_L", "Foot_R"]:
		_foot_bones.append(wizard.skeleton.find_bone(bone))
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
	crystal_light.light_energy = 1.2
	crystal_light.light_specular = 0.2
	crystal_light.omni_range = 4.0
	crystal_light.omni_attenuation = 1.3
	crystal_light.shadow_enabled = false
	add_child(crystal_light)

	aim_reticle = _make_ring("AimReticle", 0.34, 0.44, 4, CYAN)
	add_child(aim_reticle)
	waypoint_ring = _make_ring("WaypointRing", 0.38, 0.5, 1, AMBER)
	waypoint_ring.visible = false
	add_child(waypoint_ring)


## Call once this node is in the tree.
func setup(terrain: Terrain, start_pos: Vector3, start_yaw: float, bridge_defs: Array[Dictionary]) -> void:
	_height_at = Callable(terrain, "sample_height")
	_is_deep = Callable(terrain, "is_in_deep_water")
	_bridges = bridge_defs
	teleport_to(start_pos, start_yaw)


## Puts the wizard on the ground at (pos.x, pos.z), standing still. Moves to the nearest
## open ground if that spot is in water, on a cliff or in a parapet.
func teleport_to(pos: Vector3, yaw: float) -> void:
	velocity = Vector2.ZERO
	_drive = Vector2.ZERO
	cast_timer = 0.0
	cast_cooldown = 0.0
	clear_move_target()
	_turn_to(yaw + PI)
	var spot := _nearest_open(Vector2(pos.x, pos.z))
	_stand_at(spot.x, spot.y)
	aim_world_pos = ground_pos + facing * 4.0
	_place_reticle()
	_take_pose()


## One tick. `move_world_xz` is a world direction up to length 1, from
## ProvinceCamera.world_move_from_input(). When `fired`, spawn a bolt at `origin` along `dir`.
func step_player(dt: float, move_world_xz: Vector2, sprint: bool, aim_pos: Vector3, cast_pressed: bool) -> Dictionary:
	_time += dt
	cast_cooldown = maxf(0.0, cast_cooldown - dt)
	cast_timer = maxf(0.0, cast_timer - dt)
	aim_world_pos = aim_pos

	var speed := SPRINT_SPEED if sprint else WALK_SPEED
	var wanted := move_world_xz.limit_length(1.0) * speed
	if wanted.length() > 0.05:
		clear_move_target()
	elif has_move_target:
		wanted = _toward_target(dt, speed)
	_move(dt, wanted)

	var fired := cast_pressed and cast_cooldown <= 0.0
	if fired:
		cast_cooldown = CAST_COOLDOWN
		cast_timer = CAST_TIME
	_face(dt)
	_animate(dt, fired)
	_place_reticle()
	return {"fired": fired, "origin": crystal_world_position(), "dir": _aim_direction()}


## Swaps between the two control schemes, and returns the new one's name.
func toggle_control_mode() -> String:
	control_mode = CLICK_TO_MOVE if control_mode == WASD_AIM else WASD_AIM
	clear_move_target()
	_place_reticle()
	return get_control_mode_name()


func get_control_mode_name() -> String:
	return MODE_NAMES[control_mode]


## Walks toward a spot in a straight line, sliding round what it can. Gives up when it
## stops getting closer.
func set_move_target(world_pos: Vector3) -> void:
	move_target = Vector3(world_pos.x, ground_height(world_pos.x, world_pos.z), world_pos.z)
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


## Where the wizard is drawn.
func visual_position() -> Vector3:
	return wizard.position


func crystal_world_position() -> Vector3:
	return wizard.crystal_world_position()


# Ground

## Where a spot lies on a bridge, or an empty dictionary when it is on none.
## `y` is the deck height, `along` and `across` are in the bridge's own axes, and `walkable`
## is false in the parapets.
static func sample_bridge_deck(x: float, z: float, bridges: Array[Dictionary]) -> Dictionary:
	for bridge in bridges:
		var at := Data.on_bridge(bridge, x, z)
		if absf(at.x) > DECK_HALF or absf(at.y) > DECK_SIDE:
			continue
		var rise: float = bridge.arch_rise * cos(at.x / DECK_HALF * PI * 0.5)
		return {"id": bridge.id, "y": bridge.center.y + rise, "along": at.x, "across": at.y,
			"walkable": absf(at.y) <= DECK_WALK}
	return {}


## Height of whatever there is to stand on: a bridge deck, a boardwalk, else the ground.
func ground_height(x: float, z: float) -> float:
	var deck := sample_bridge_deck(x, z, _bridges)
	if not deck.is_empty():
		return deck.y
	if deck_fn.is_valid():
		var d: float = deck_fn.call(x, z)
		if not is_nan(d):
			return maxf(d, _height_at.call(x, z))
	return _height_at.call(x, z)


## Bridges and boardwalks are asked before the water, since it may be deep under them.
func is_walkable(x: float, z: float) -> bool:
	if obstacle_fn.is_valid() and obstacle_fn.call(x, z, BODY_R):
		return false
	var deck := sample_bridge_deck(x, z, _bridges)
	if not deck.is_empty():
		return deck.walkable
	if deck_fn.is_valid() and not is_nan(deck_fn.call(x, z)):
		return true
	if _is_deep.call(x, z):
		return false
	if Relief.sample(Relief.shore, x, z) < Relief.SHORE_REACH and Relief.river_level(z) - _height_at.call(x, z) > WADE:
		return false
	return _slope(_height_at, x, z).length() <= tan(deg_to_rad(MAX_SLOPE))


## How fast the ground climbs toward +X and +Z.
static func _slope(height_fn: Callable, x: float, z: float) -> Vector2:
	const E := 0.1
	return Vector2(height_fn.call(x + E, z) - height_fn.call(x - E, z),
		height_fn.call(x, z + E) - height_fn.call(x, z - E)) / (2.0 * E)


func _normal_at(x: float, z: float) -> Vector3:
	var surface := ground_height
	if deck_fn.is_valid():
		# The drop at the edge of the planks is no slope: count whatever lies across it as level.
		var here := ground_height(x, z)
		var off_deck := is_nan(deck_fn.call(x, z))
		surface = func(px: float, pz: float) -> float:
			return ground_height(px, pz) if is_nan(deck_fn.call(px, pz)) == off_deck else here
	var slope := _slope(surface, x, z)
	return Vector3(-slope.x, 1.0, -slope.y).normalized()


func _stand_at(x: float, z: float) -> void:
	ground_pos = Vector3(x, ground_height(x, z), z)
	ground_normal = _normal_at(x, z)


## The closest walkable spot, feeling outward in rings.
func _nearest_open(at: Vector2) -> Vector2:
	const RING := 0.5
	const RINGS := 80
	const SPOKES := 24
	for ring in RINGS:
		for spoke in (SPOKES if ring > 0 else 1):
			var spot := at + Vector2.from_angle(spoke * TAU / SPOKES) * ring * RING
			if is_walkable(spot.x, spot.y):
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


## Turns a blocked velocity aside by the smallest angle that is clear, losing the
## part that ran into the wall. Works for walls at any angle, not just the axes.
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
	return is_walkable(next.x, next.y) and is_walkable(ahead.x, ahead.y)


# Aiming

## From the wizard to the aim, level. Straight ahead when the aim is underfoot.
func _aim_direction() -> Vector3:
	var way := Vector3(aim_world_pos.x - ground_pos.x, 0.0, aim_world_pos.z - ground_pos.z)
	return way.normalized() if way.length() > 0.15 else facing


func _face(dt: float) -> void:
	if cast_timer > 0.0 or (aim_active and control_mode == WASD_AIM):
		var aim := _aim_direction()
		_turn_to(lerp_angle(_yaw, atan2(aim.x, aim.z), 1.0 - exp(-AIM_TURN * dt)))
	elif velocity != Vector2.ZERO:
		_turn_to(lerp_angle(_yaw, atan2(velocity.x, velocity.y), 1.0 - exp(-WALK_TURN * dt)))


func _turn_to(yaw: float) -> void:
	_yaw = wrapf(yaw, -PI, PI)
	facing = Vector3(sin(_yaw), 0.0, cos(_yaw))


## Click-to-move only shows the reticle while casting: there the cursor picks spots to
## walk to.
func _place_reticle() -> void:
	aim_reticle.visible = control_mode == WASD_AIM or cast_timer > 0.0
	aim_reticle.transform = _flat_on_ground(aim_world_pos, 0.07)


# Posing

func _animate(dt: float, fired: bool) -> void:
	var speed := velocity.length()
	if speed > 0.0:
		# Backing away from the aim walks the steps in reverse.
		var way := -1.0 if velocity.dot(Vector2(facing.x, facing.z)) < -0.1 * speed else 1.0
		_stride = fposmod(_stride + way * CADENCE * sqrt(speed / WALK_SPEED) * 0.5 * dt, 1.0)
	_pose_clock += dt * pose_fps
	# The slack keeps 60 fps at one pose per 60 Hz tick despite rounding. A cast is
	# answered now, not at the next pose.
	if fired or _pose_clock >= 1.0 - 1e-4:
		_pose_clock = 0.0 if fired or _pose_clock >= 2.0 else maxf(0.0, _pose_clock - 1.0)
		_take_pose()
	else:
		_place_body()
	wizard.set_clock(_time)


func _take_pose() -> void:
	var moving := velocity != Vector2.ZERO
	if cast_timer > 0.0:
		var steps: Array[Transform3D] = []
		if moving:
			_seek("Walk", _stride)
			for bone in _foot_bones:
				steps.append(wizard.skeleton.get_bone_pose(bone))
		_seek("Cast", 1.0 - cast_timer / CAST_TIME)
		# The feet walk on under the cast.
		for i in steps.size():
			wizard.skeleton.set_bone_pose(_foot_bones[i], steps[i])
	elif moving:
		_seek("Walk", _stride)
	else:
		_seek("Idle", fposmod(_time * IDLE_RATE / wizard.anim_player.get_animation("Idle").length, 1.0))
	var blink := fmod(_time, BLINK_EVERY) / BLINK_TIME
	wizard.set_blink(sin(PI * blink) if blink < 1.0 else 0.0)
	wizard.skeleton.force_update_all_bone_transforms()
	_place_body()


## Lays down a clip, `share` of the way through it.
func _seek(clip: String, share: float) -> void:
	var clips := wizard.anim_player
	clips.assigned_animation = clip
	clips.seek(clampf(share, 0.0, 1.0) * clips.get_animation(clip).length, true, true)


func _place_body() -> void:
	var tilt := Basis(Quaternion(Vector3.UP, Vector3.UP.lerp(ground_normal, LEAN).normalized()))
	wizard.transform = Transform3D(tilt * Basis(Vector3.UP, _yaw), ground_pos)
	wizard.sync_markers()
	contact_shadow.transform = Transform3D(Basis(Quaternion(Vector3.UP, ground_normal)), ground_pos + ground_normal * 0.02)
	crystal_light.position = crystal_world_position()


func _flat_on_ground(at: Vector3, lift: float) -> Transform3D:
	var normal := _normal_at(at.x, at.z)
	return Transform3D(Basis(Quaternion(Vector3.UP, normal)), Vector3(at.x, ground_height(at.x, at.z), at.z) + normal * lift)


## A flat ring, cut into equal arcs when `arcs` is more than one.
static func _make_ring(title: String, inner: float, outer: float, arcs: int, color: Color) -> MeshInstance3D:
	const SEGMENTS := 48
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_normal(Vector3.UP)
	for k in SEGMENTS:
		if arcs > 1 and k % (SEGMENTS / arcs) < 3:
			continue
		var a := Vector3(cos(TAU * k / SEGMENTS), 0.0, sin(TAU * k / SEGMENTS))
		var b := Vector3(cos(TAU * (k + 1) / SEGMENTS), 0.0, sin(TAU * (k + 1) / SEGMENTS))
		for p: Vector3 in [a * inner, a * outer, b * outer, a * inner, b * outer, b * inner]:
			tool.add_vertex(p)
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.albedo_color = color
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = tool.commit()
	node.material_override = m
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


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
