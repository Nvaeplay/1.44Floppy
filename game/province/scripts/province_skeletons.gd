extends Node3D
## The Skeleton Warriors that guard the province. Each walks a short beat, goes for the
## wizard who comes near, winds up in plain sight and swings. Two bolts bring one down; it
## lies there a while and rises again at its post. They never hurt anyone.
##
## Call step() once per tick and update_streaming() after it. Keep this node at the origin;
## the guards stand in it in world coordinates. Flames and eyes glow by themselves: there
## are no lights here.

const Terrain := preload("res://province/scripts/province_terrain.gd")
const World := preload("res://province/scripts/province_world.gd")
const Player := preload("res://province/scripts/province_player.gd")

const MODEL := "res://diorama/assets/lookdev_v2/skeleton_stylized.glb"
const MODEL_FPS := 24.0

## The beats: from one end to the other and back, and the spot they watch while they rest.
const POSTS: Array[Dictionary] = [
	{"poi": "gnarled_jungle", "from": Vector2(-166.0, -164.0), "to": Vector2(-167.5, -160.5), "watch": Vector2(-158.0, -158.0)},
	{"poi": "gnarled_jungle", "from": Vector2(-171.0, -168.0), "to": Vector2(-173.0, -164.5), "watch": Vector2(-158.0, -158.0)},
	{"poi": "grand_citadel", "from": Vector2(-20.0, -1.0), "to": Vector2(-20.0, -11.0), "watch": Vector2(-20.0, 18.0)},
	{"poi": "grand_citadel", "from": Vector2(20.0, -11.0), "to": Vector2(20.0, -1.0), "watch": Vector2(20.0, 18.0)},
	{"poi": "fallen_monolith", "from": Vector2(-234.0, -216.0), "to": Vector2(-227.0, -219.0), "watch": Vector2(-222.0, -206.0)},
	{"poi": "arcane_collegium", "from": Vector2(38.0, 206.0), "to": Vector2(44.0, 202.0), "watch": Vector2(46.0, 188.0)},
	{"poi": "blightmire", "from": Vector2(-188.0, 149.0), "to": Vector2(-180.0, 151.0), "watch": Vector2(-196.0, 138.0)},
	{"poi": "waterfall_sanctum", "from": Vector2(88.0, -218.0), "to": Vector2(100.0, -218.0), "watch": Vector2(94.0, -230.0)},
]

enum { PATROL, CHASE, TELEGRAPH, ATTACK, COLLAPSED }
const STATE_NAMES: Array[String] = ["patrol", "chase", "telegraph", "attack", "collapsed"]

const MAX_HP := 2
const PATROL_SPEED := 1.6
const CHASE_SPEED := 2.3
const AGGRO := 14.0
const GIVE_UP := 24.0
const REACH := 2.1                  ## where a chase ends and the swing begins
const TELEGRAPH_TIME := 0.30
const ATTACK_TIME := 0.55
const RECOVERY_TIME := 0.6
const DOWN_TIME := 8.0
const RISE_TIME := 0.4

const BODY_R := 0.4                 ## clearance from walls and trees
const ELBOW_ROOM := 1.1             ## and from each other
const HIT_R := 0.65
const HIT_HEIGHT := 1.65
const FLASH_TIME := 0.14
const RECOIL := 0.16

const POSE_FPS := 15.0
const WINDUP_AT := 0.15             ## where in the Attack clip the blade is furthest back
const TURN := 9.0
const REST := 1.8
const BORED := 2.0                  ## without getting closer, before turning back
const DODGES: Array[float] = [0.0, 0.45, -0.45, 0.9, -0.9, 1.4, -1.4]

const ICE := Color("8cf0ff")
const EMERALD := Color("22b86b")
const BONE_REVEALED := Color(0.76, 1.0, 0.87)

var guards: Array[Guard] = []
var reveal := 0.0

var _world: World
var _ground := Callable()
var _walkable := Callable()
var _stone: Array[StandardMaterial3D] = []


## One warrior. The node stands on the ground; the model may flinch inside it.
class Guard extends Node3D:
	var post := {}
	var state := PATROL
	var hp := MAX_HP
	var awake := true
	var yaw := 0.0                      ## the model faces +Z at 0
	var state_time := 0.0
	var flash := 0.0
	var swings := 0
	var clear_fn := Callable()          ## (guard, from, to) -> bool
	var ground_fn := Callable()         ## (x, z) -> float
	var model: Node3D
	var body: MeshInstance3D
	var clips: AnimationPlayer
	var skeleton: Skeleton3D
	var skull: StandardMaterial3D
	var glint: StandardMaterial3D       ## laid over the bones for a hit

	var _outbound := true
	var _rest := REST
	var _rise := 0.0
	var _nearest := INF
	var _bored := 0.0
	var _speed := 0.0                   ## walked this tick
	var _side := 1.0
	var _clock := 0.0
	var _pose_clock := 0.0
	var _skull_glow := 0.0


	func setup(where: Dictionary, delay: float) -> void:
		post = where
		_skull_glow = skull.emission_energy_multiplier
		go_home()
		_rest = REST + delay
		_clock = delay


	func at() -> Vector2:
		return Vector2(position.x, position.z)


	## Back at the post, whole and at rest.
	func go_home() -> void:
		state = PATROL
		state_time = 0.0
		hp = MAX_HP
		flash = 0.0
		body.material_overlay = null
		_rise = 0.0
		_outbound = true
		_set_out()
		_rest = REST
		_speed = 0.0
		var way: Vector2 = post.watch - post.from
		yaw = atan2(way.x, way.y)
		_stand(post.from)
		_pose()


	func step(dt: float, player_pos: Vector3) -> void:
		state_time += dt
		_clock += dt
		_speed = 0.0
		var away := Vector2(player_pos.x - position.x, player_pos.z - position.z)
		var gap := away.length()
		if _rise > 0.0:
			_rise = maxf(0.0, _rise - dt)
		else:
			match state:
				PATROL:
					if gap <= AGGRO:
						_enter(CHASE)
					else:
						_patrol(dt)
				CHASE:
					if gap > GIVE_UP:
						_set_out()
						_enter(PATROL)
					elif gap <= REACH + 0.01:
						_enter(TELEGRAPH)
					else:
						_walk(dt, away / gap, minf(CHASE_SPEED * dt, gap - REACH))
				TELEGRAPH:
					_turn(dt, away)
					if state_time >= TELEGRAPH_TIME - 1e-4:
						swings += 1
						_enter(ATTACK)
				ATTACK:
					if state_time >= ATTACK_TIME + RECOVERY_TIME - 1e-4:
						_enter(TELEGRAPH if gap <= REACH + 0.3 else CHASE)
				COLLAPSED:
					if state_time >= DOWN_TIME - 1e-4:
						go_home()
						_rise = RISE_TIME

		flash = maxf(0.0, flash - dt)
		if flash <= 0.0 and body.material_overlay != null:
			body.material_overlay = null
		model.position.z = -RECOIL * sin(PI * clampf(flash / FLASH_TIME, 0.0, 1.0))
		_pose_clock += dt * POSE_FPS
		if _pose_clock >= 1.0 - 1e-4:
			_pose_clock = maxf(0.0, fmod(_pose_clock, 1.0) if _pose_clock < 2.0 else 0.0)
			_pose()


	func take_hit() -> void:
		if state == COLLAPSED:
			return
		hp -= 1
		flash = FLASH_TIME
		body.material_overlay = glint
		if hp <= 0:
			_enter(COLLAPSED)
		elif state == PATROL:
			_enter(CHASE)


	func _enter(next: int) -> void:
		state = next
		state_time = 0.0
		# The wind-up and the fall are answered now, not at the next pose.
		_pose_clock = 0.0
		_pose()


	func _set_out() -> void:
		_nearest = INF
		_bored = 0.0
		_rest = 0.0


	func _patrol(dt: float) -> void:
		if _rest > 0.0:
			_rest -= dt
			_turn(dt, post.watch - at())
			return
		var goal: Vector2 = post.to if _outbound else post.from
		var way := goal - at()
		var left := way.length()
		if left < _nearest - 0.02:
			_nearest = left
			_bored = 0.0
		else:
			_bored += dt
		if left < 0.05 or _bored > BORED:
			_outbound = not _outbound
			_set_out()
			_rest = REST
			return
		_walk(dt, way / left, minf(PATROL_SPEED * dt, left))


	## A step that way, or aside if something stands there.
	func _walk(dt: float, way: Vector2, far: float) -> void:
		for dodge in DODGES:
			var turned := way.rotated(dodge * _side)
			var next := at() + turned * far
			if not clear_fn.call(self, at(), next):
				continue
			if dodge < 0.0:
				_side = -_side
			_speed = far / dt if dt > 0.0 else 0.0
			_stand(next)
			_turn(dt, turned)
			return
		_turn(dt, way)


	func _turn(dt: float, way: Vector2) -> void:
		if way.length_squared() > 1e-6:
			yaw = lerp_angle(yaw, atan2(way.x, way.y), 1.0 - exp(-TURN * dt))
			rotation.y = yaw


	func _stand(spot: Vector2) -> void:
		position = Vector3(spot.x, ground_fn.call(spot.x, spot.y), spot.y)
		rotation.y = yaw


	func _pose() -> void:
		var wound := 0.0
		if _rise > 0.0:
			_seek("Collapse", _rise)
		elif state == COLLAPSED:
			_seek("Collapse", state_time)
		elif state == TELEGRAPH:
			wound = smoothstep(0.0, 0.6, state_time / TELEGRAPH_TIME)
			_seek("Attack", WINDUP_AT * wound)
		elif state == ATTACK and state_time < ATTACK_TIME:
			_seek("Attack", WINDUP_AT + state_time)
		elif _speed > 0.0:
			# The legs keep up with the ground.
			_seek("Walk", fposmod(_clock * _speed / PATROL_SPEED, clips.get_animation("Walk").length))
		else:
			_seek("Idle", fposmod(_clock, clips.get_animation("Idle").length))
		skull.emission_energy_multiplier = _skull_glow * (1.0 + 1.5 * wound)


	func _seek(clip: String, seconds: float) -> void:
		clips.assigned_animation = clip
		clips.seek(clampf(seconds, 0.0, clips.get_animation(clip).length - 0.001), true, true)
		skeleton.force_update_all_bone_transforms()


func _init() -> void:
	name = "ProvinceSkeletons"


## Reads the model once and posts the guards. `ground_fn(x, z) -> float` should know the
## decks too: ProvincePlayer.ground_height does.
func setup(world: World, ground_fn: Callable) -> void:
	_world = world
	_ground = ground_fn
	var model := _read_model()
	if model == null:
		return
	var bones: MeshInstance3D = model.find_child("SkeletonBody", true, false)
	var skull_at := _dress(bones)
	(model.find_child("SkeletonGlow", true, false) as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var shadow := Player._make_contact_shadow()
	var glint := StandardMaterial3D.new()
	glint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glint.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	glint.albedo_color = ICE

	for k in POSTS.size():
		var guard := Guard.new()
		guard.name = "Skeleton%d" % (k + 1)
		guard.model = model if k == 0 else model.duplicate()
		guard.model.name = "Model"
		guard.add_child(guard.model)
		var blob: MeshInstance3D = shadow if k == 0 else shadow.duplicate()
		blob.position.y = 0.03
		guard.add_child(blob)
		add_child(guard)
		guard.body = guard.model.find_child("SkeletonBody", true, false)
		guard.skeleton = guard.model.find_children("*", "Skeleton3D", true, false)[0]
		guard.clips = guard.model.find_children("*", "AnimationPlayer", true, false)[0]
		guard.clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		# Eyes flare one guard at a time, so each has its own skull.
		guard.skull = _own(guard.body.get_surface_override_material(skull_at))
		guard.body.set_surface_override_material(skull_at, guard.skull)
		guard.glint = glint
		guard.clear_fn = _is_clear
		guard.ground_fn = _ground
		guard.setup(POSTS[k], 0.37 * k)
		guards.append(guard)


## One tick. `player_walkable_fn(x, z) -> bool` says where feet can go: slopes, water, decks.
func step(dt: float, player_pos: Vector3, player_walkable_fn: Callable) -> void:
	_walkable = player_walkable_fn
	for guard in guards:
		if guard.awake:
			guard.step(dt, player_pos)


## Hides guards on land that is asleep, and sends them back to their posts.
func update_streaming(focus_pos: Vector3) -> void:
	var near := Rect2i(Terrain.chunk_of(focus_pos), Vector2i.ONE).grow(World.STREAM_CHUNKS)
	for guard in guards:
		var on := near.has_point(Terrain.chunk_of(guard.position))
		if on == guard.awake:
			continue
		guard.awake = on
		guard.visible = on
		if not on:
			guard.go_home()


## Whether a bolt here strikes a guard. The one it strikes takes the hit.
func check_bolt_hit(world_pos: Vector3) -> bool:
	for guard in guards:
		if _is_touching(guard, world_pos):
			guard.take_hit()
			return true
	return false


## The same question without the hit, for aiming.
func is_guard_at(world_pos: Vector3) -> bool:
	return guards.any(_is_touching.bind(world_pos))


## Bone cools toward phosphor and the gear's edges pick up the circuit. Flames and eyes stay.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for m in _stone:
		m.albedo_color = Color.WHITE.lerp(BONE_REVEALED, reveal)
		if m.emission_texture == null:
			m.emission_energy_multiplier = 0.14 * reveal


func reset() -> void:
	for guard in guards:
		guard.go_home()


static func _is_touching(guard: Guard, spot: Vector3) -> bool:
	if not guard.awake or guard.state == COLLAPSED:
		return false
	var up := spot.y - guard.position.y
	return up >= 0.0 and up <= HIT_HEIGHT and guard.at().distance_to(Vector2(spot.x, spot.z)) <= HIT_R


func _is_clear(guard: Guard, from: Vector2, to: Vector2) -> bool:
	if _world.is_blocked(to.x, to.y, BODY_R) or not _walkable.call(to.x, to.y):
		return false
	for other in guards:
		if other == guard or not other.awake or other.state == COLLAPSED:
			continue
		var gap := other.at().distance_to(to)
		if gap < ELBOW_ROOM and gap < other.at().distance_to(from):
			return false
	return true


## Gives the bones materials of their own, so the reveal can reach them. Returns the
## skull's surface.
func _dress(bones: MeshInstance3D) -> int:
	var skull_at := 0
	for k in bones.mesh.get_surface_count():
		var source := bones.mesh.surface_get_material(k) as StandardMaterial3D
		if source.resource_name == "Mat_SkelSkull":
			skull_at = k
			bones.set_surface_override_material(k, source)
			continue
		var m := _own(source)
		m.emission_enabled = true
		m.emission = EMERALD
		m.emission_energy_multiplier = 0.0
		bones.set_surface_override_material(k, m)
	return skull_at


func _own(source: StandardMaterial3D) -> StandardMaterial3D:
	var m := source.duplicate() as StandardMaterial3D
	_stone.append(m)
	return m


static func _read_model() -> Node3D:
	var disk := ProjectSettings.globalize_path(MODEL)
	if FileAccess.file_exists(disk):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		if document.append_from_file(disk, state) == OK:
			return document.generate_scene(state, MODEL_FPS) as Node3D
	elif ResourceLoader.exists(MODEL):
		return (load(MODEL) as PackedScene).instantiate() as Node3D
	push_error("Cannot load model %s" % MODEL)
	return null
