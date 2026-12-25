extends Node3D
## A crystal bolt from the staff. Whoever spawns it adds it under a node at the
## origin, calls step(dt) every tick and frees it once is_finished().
##
## Everything is opaque: sparks fade by shrinking and darkening, so the outline
## pass sees them and nothing has to be sorted.

const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")

const SPEED := 8.5
const MAX_RANGE := 8.5
const CHEST_DROP := 0.42            ## the staff tip is above the chest; settle to it
const DROP_OVER := 1.4              ## metres of flight that takes
const PROBE := 0.07                 ## longest hop between obstacle checks
const ORB_R := 0.085
const ORB_HALF := 0.150
const TRAIL := 10
const TRAIL_EVERY := 0.024
const TRAIL_LIFE := 0.24
const BURST := 8
const BURST_TIME := 0.28
const BURST_REACH := 0.62
const LIGHT_ENERGY := 1.6
const LIGHT_RANGE := 4.5

const CYAN := Color("24c8ff")
const ICE := Color("8cf0ff")
const DEEP := Color("0e6ed6")
const PHOSPHOR := Color("22b86b")
const PHOSPHOR_LIGHT := Color("68ffae")
const PHOSPHOR_DEEP := Color("125937")

# Built once; every bolt in flight shares them, and the reveal is the same for all.
static var _orb_mesh: ArrayMesh
static var _orb_material: Material
static var _cube: BoxMesh

var dir := Vector3.FORWARD
var travelled := 0.0
var bursting := false
var reveal := 0.0
var orb: MeshInstance3D
var light: OmniLight3D

var _origin := Vector3.ZERO
var _obstacle := Callable()
var _finished := false
var _age := 0.0
var _burst_age := 0.0
var _drop_clock := 0.0
var _next_spark := 0
var _trail: Array[MeshInstance3D] = []
var _trail_at: Array[Vector3] = []          ## world
var _trail_age: Array[float] = []
var _sparks: Array[MeshInstance3D] = []
var _trail_ink: StandardMaterial3D
var _spark_ink: StandardMaterial3D


func _init() -> void:
	if _orb_mesh == null:
		_orb_material = WizardMesh.crystal_material()
		_orb_mesh = WizardMesh.sculpt_crystal(ORB_R, ORB_HALF).to_mesh(_orb_material)
		_cube = BoxMesh.new()
		_cube.size = Vector3.ONE
	orb = MeshInstance3D.new()
	orb.name = "Orb"
	orb.mesh = _orb_mesh
	orb.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(orb)
	light = OmniLight3D.new()
	light.name = "BoltLight"
	light.light_energy = LIGHT_ENERGY
	light.omni_range = LIGHT_RANGE
	light.omni_attenuation = 1.2
	light.light_specular = 0.3
	add_child(light)
	_trail_ink = _ink()
	_spark_ink = _ink()
	for i in TRAIL:
		_trail.append(_cube_node(_trail_ink))
		_trail_at.append(Vector3.ZERO)
		_trail_age.append(INF)
	for i in BURST:
		_sparks.append(_cube_node(_spark_ink))
	_colour()


## `obstacle_fn(world_pos: Vector3) -> bool` says what stops the bolt.
func setup(origin: Vector3, direction: Vector3, obstacle_fn: Callable, reveal_amount: float) -> void:
	_origin = origin
	dir = direction.normalized() if direction.length_squared() > 1e-6 else Vector3.FORWARD
	_obstacle = obstacle_fn
	travelled = 0.0
	bursting = false
	_finished = false
	_age = 0.0
	_burst_age = 0.0
	_drop_clock = 0.0
	position = origin
	orb.visible = true
	light.light_energy = LIGHT_ENERGY
	for i in TRAIL:
		_trail[i].visible = false
		_trail_age[i] = INF
	for s in _sparks:
		s.visible = false
	set_reveal(reveal_amount)
	_spin()


func step(dt: float) -> void:
	if _finished:
		return
	_age += dt
	if bursting:
		_step_burst(dt)
	else:
		_fly(dt)
	_step_trail(dt)


func is_finished() -> bool:
	return _finished


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	WizardMesh.reveal_material(_orb_material, reveal)
	_colour()


## Where the bolt is after flying `s` metres.
func _path(s: float) -> Vector3:
	return _origin + dir * s + Vector3.DOWN * CHEST_DROP * smoothstep(0.0, DROP_OVER, s)


func _fly(dt: float) -> void:
	var goal := minf(travelled + SPEED * dt, MAX_RANGE)
	var hops := maxi(1, ceili((goal - travelled) / PROBE))
	var from := travelled
	for i in hops:
		var s := lerpf(from, goal, (i + 1.0) / hops)
		if _obstacle.is_valid() and _obstacle.call(_path(s)):
			# Burst on the near side, where the light can reach the wall.
			_burst()
			return
		travelled = s
		position = _path(s)
	_spin()
	_drop_clock += dt
	while _drop_clock >= TRAIL_EVERY:
		_drop_clock -= TRAIL_EVERY
		_drop_spark()
	if travelled >= MAX_RANGE - 1e-4:
		_burst()


func _spin() -> void:
	# The diamond's long axis lies along the flight and it rolls as it goes.
	var side := dir.cross(Vector3.UP)
	side = side.normalized() if side.length_squared() > 1e-6 else Vector3.RIGHT
	orb.basis = Basis(dir, _age * 14.0) * Basis(side, dir, side.cross(dir))
	light.light_energy = LIGHT_ENERGY * (1.0 + 0.10 * sin(_age * 50.0))


func _drop_spark() -> void:
	var i := _next_spark
	_next_spark = (_next_spark + 1) % TRAIL
	# Golden-angle steps scatter the sparks evenly without a random source.
	var a := _age * 97.0 + i * 2.39996
	var side := orb.basis.x * cos(a) + orb.basis.z * sin(a)
	_trail_at[i] = position - dir * 0.12 + side * 0.055
	_trail_age[i] = 0.0


func _step_trail(dt: float) -> void:
	for i in TRAIL:
		_trail_age[i] += dt
		var k := _trail_age[i] / TRAIL_LIFE
		_trail[i].visible = k < 1.0
		if k < 1.0:
			_trail_at[i] += Vector3.DOWN * 0.35 * dt
			_trail[i].position = _trail_at[i] - position
			_trail[i].scale = Vector3.ONE * lerpf(0.065, 0.018, k)


func _burst() -> void:
	bursting = true
	_burst_age = 0.0
	orb.visible = false
	_step_burst(0.0)


func _step_burst(dt: float) -> void:
	_burst_age += dt
	var k := clampf(_burst_age / BURST_TIME, 0.0, 1.0)
	var reach := BURST_REACH * (1.0 - (1.0 - k) * (1.0 - k)) + 0.05
	for i in BURST:
		# The corners of a cube, turned off the axes, sparks to every side.
		var way := Vector3(1.0 if i & 1 else -1.0, 1.0 if i & 2 else -1.0, 1.0 if i & 4 else -1.0).normalized()
		way = way.rotated(Vector3.UP, 0.4)
		_sparks[i].visible = k < 1.0
		_sparks[i].position = way * reach + Vector3.DOWN * 0.18 * k * k
		_sparks[i].scale = Vector3.ONE * lerpf(0.105, 0.020, k)
	_spark_ink.albedo_color = _mix(ICE, PHOSPHOR_LIGHT).lerp(_mix(DEEP, PHOSPHOR_DEEP), k)
	light.light_energy = LIGHT_ENERGY * 1.5 * (1.0 - k)
	_finished = k >= 1.0


func _mix(plain: Color, revealed: Color) -> Color:
	return plain.lerp(revealed, reveal)


func _colour() -> void:
	light.light_color = _mix(CYAN, PHOSPHOR)
	_trail_ink.albedo_color = _mix(ICE, PHOSPHOR_LIGHT)
	if not bursting:
		_spark_ink.albedo_color = _mix(ICE, PHOSPHOR_LIGHT)


static func _ink() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m


func _cube_node(ink: Material) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.mesh = _cube
	n.material_override = ink
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.visible = false
	add_child(n)
	return n
