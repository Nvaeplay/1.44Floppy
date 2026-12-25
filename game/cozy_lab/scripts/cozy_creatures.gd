extends Node3D
## Who lives in the cozy pockets: two Skeleton Warriors on patrol and two Hooded
## Root-Goblins at their chests. Skeletons chase, wind up and swing; two bolts bring one
## down for a while. Goblins grab their relic and run.
##
## Knows the world only through the callables given to setup(). What it does to the world
## goes out through on_sound_fn and on_player_hit_fn, and both may be left empty. Keep this node at the origin
## and call step() once per tick. Flames, eyes and relics glow by themselves: there are no
## lights here.

const SKELETON_MODEL := "res://diorama/assets/lookdev_v2/skeleton_stylized.glb"
const GOBLIN_MODEL := "res://province/assets/models/root_goblin.glb"
const MODEL_FPS := 24.0

## `watch` is the spot a skeleton looks at while it rests at either end of its beat.
const PATROLS: Array[Dictionary] = [
	{"region": "citadel", "from": Vector2(7.5, -7.0), "to": Vector2(11.0, -7.0), "watch": Vector2(9.0, 0.0)},
	{"region": "root_hollow", "from": Vector2(-11.0, -9.5), "to": Vector2(-7.5, -10.5), "watch": Vector2(-6.0, -3.0)},
]
const NESTS: Array[Dictionary] = [
	{"region": "root_hollow", "home": Vector2(-8.5, -6.5), "chest": Vector2(-7.6, -6.1), "flee_dir": Vector2(-0.8, -0.6)},
	{"region": "waystone_cove", "home": Vector2(-8.0, 7.5), "chest": Vector2(-7.1, 7.9), "flee_dir": Vector2(-0.8, 0.6)},
]

const POSE_FPS := 15.0
const FLASH_TIME := 0.15
const RECOIL := 0.16
const STEP_UP := 0.45               ## a taller step than this is a wall or a drop
const HIT_SLACK := 0.00002          ## for Vector3 rounding
const SWING_DAMAGE := 18.0

const EMERALD := Color("22b86b")
const FLASH_ICE := Color("8cf0ff")
const FLASH_GOLD := Color("fff2ba")
const GLINT_AMBER := Color("ffcf58")
const GLINT_LILAC := Color("d394ff")
const BODY_REVEALED := Color(0.76, 1.0, 0.87)

var guards: Array[Guard] = []
var goblins: Array[Goblin] = []
var creatures: Array[Creature] = [] ## all of the above
var reveal := 0.0
var on_sound_fn := Callable()       ## (event, kind, pos), as CozyAudio.play_creature_event() takes it
var on_player_hit_fn := Callable()  ## (damage, from_pos), when a swing lands

var _ground := Callable()
var _walkable := Callable()
var _blocked := Callable()
var _skins: Array[StandardMaterial3D] = []


## What both kinds share: a place in a pocket, a rig posed by hand and a flinch.
class Creature extends Node3D:
	var region := ""
	var awake := true
	var state := 0
	var state_time := 0.0
	var yaw := 0.0                      ## the models face +Z at 0
	var body_r := 0.4
	var hit_r := 0.6
	var hit_height := 1.0
	var clear_fn := Callable()          ## (creature, from, to) -> bool
	var ground_fn := Callable()         ## (x, z) -> float
	var open_fn := Callable()           ## (creature, spot) -> the nearest open spot
	var say_fn := Callable()            ## (event, creature)
	var strike_fn := Callable()         ## (creature)
	var model: Node3D
	var body: MeshInstance3D
	var clips: AnimationPlayer
	var skeleton: Skeleton3D
	var glare: StandardMaterial3D       ## laid over the body for a hit
	var flash := 0.0

	var _pose_clock := 0.0


	func at() -> Vector2:
		return Vector2(position.x, position.z)


	func is_hittable() -> bool:
		return awake


	func is_touching(spot: Vector3) -> bool:
		var up := spot.y - position.y
		return is_hittable() and up >= 0.0 and up <= hit_height + HIT_SLACK \
			and at().distance_to(Vector2(spot.x, spot.z)) <= hit_r + HIT_SLACK


	func step(_dt: float, _player: Vector2) -> void:
		pass


	func take_hit(_damage := 1) -> void:
		pass


	func go_home() -> void:
		pass


	func _pose() -> void:
		pass


	func _flinch() -> void:
		flash = FLASH_TIME
		body.material_overlay = glare


	## The end of every step(): the flinch wears off and the pose changes when it is due.
	func _settle(dt: float) -> void:
		flash = maxf(0.0, flash - dt)
		if flash <= 1e-5:
			body.material_overlay = null
		model.position.z = -RECOIL * sin(PI * flash / FLASH_TIME)
		_pose_clock += dt * POSE_FPS
		if _pose_clock >= 1.0 - 1e-4:
			_pose_clock = maxf(0.0, _pose_clock - 1.0) if _pose_clock < 2.0 else 0.0
			_pose()


	## A new state is answered now, not at the next pose.
	func _enter(next: int) -> void:
		state = next
		state_time = 0.0
		_pose_clock = 0.0
		_pose()


	func _stand(spot: Vector2) -> void:
		position = Vector3(spot.x, ground_fn.call(spot.x, spot.y), spot.y)
		rotation.y = yaw


	func _look(way: Vector2) -> void:
		if way.length_squared() > 1e-6:
			yaw = atan2(way.x, way.y)
			rotation.y = yaw


	func _seek(clip: StringName, seconds: float) -> void:
		clips.assigned_animation = clip
		clips.seek(clampf(seconds, 0.0, clips.get_animation(clip).length - 0.001), true, true)
		skeleton.force_update_all_bone_transforms()


	func _length(clip: StringName) -> float:
		return clips.get_animation(clip).length


class Guard extends Creature:
	enum { PATROL, CHASE, TELEGRAPH, ATTACK, COLLAPSED }

	const MAX_HP := 2
	const PATROL_SPEED := 1.5
	const CHASE_SPEED := 2.3
	const AGGRO := 10.0
	const GIVE_UP := 14.0
	const TERRITORY := 13.0             ## how far from its beat it cares about the wizard
	const REACH := 2.1                  ## where a chase ends and the swing begins
	const TELEGRAPH_TIME := 0.30
	const ATTACK_TIME := 0.5
	const RECOVERY_TIME := 0.6
	const STRIKE_AT := 0.2              ## into the swing, when the blade comes down
	const STRIKE_REACH := 2.15
	const STEP_LENGTH := 0.75
	const DOWN_TIME := 8.0
	const RISE_TIME := 0.4
	const WINDUP_AT := 0.15             ## where in the Attack clip the blade is furthest back
	const TURN := 9.0
	const REST := 1.8
	const BORED := 2.0                  ## without getting closer, before turning back
	## One side before the other, or it would dither in front of a wall. The widest back
	## off a little, so it never sticks flat against one.
	const DODGES: Array[float] = [0.0, 0.45, 0.9, 1.4, 1.8, 2.2, -0.45, -0.9, -1.4, -1.8, -2.2]

	var post := {}
	var beat: Array[Vector2] = [Vector2.ZERO, Vector2.ZERO]
	var hp := MAX_HP
	var swings := 0
	var skull: StandardMaterial3D
	var skull_glow := 0.0

	var _goal := 1                      ## the end of the beat it walks to
	var _rest := REST
	var _rise := 0.0
	var _nearest := INF
	var _bored := 0.0
	var _speed := 0.0                   ## walked this tick
	var _strode := 0.0                  ## since the last footfall
	var _struck := false                ## this swing has come down
	var _side := 1.0
	var _clock := 0.0


	func is_hittable() -> bool:
		return awake and state != COLLAPSED


	## Back at the post, whole and at rest.
	func go_home() -> void:
		beat = [open_fn.call(self, post.from), open_fn.call(self, post.to)]
		hp = MAX_HP
		flash = 0.0
		body.material_overlay = null
		model.position = Vector3.ZERO
		_rise = 0.0
		_speed = 0.0
		_goal = 1
		_set_out()
		_rest = REST
		_stand(beat[0])
		_look(post.watch - beat[0])
		_enter(PATROL)


	func step(dt: float, player: Vector2) -> void:
		state_time += dt
		_clock += dt
		_speed = 0.0
		var way := player - at()
		var gap := way.length()
		if _rise > 0.0:
			_rise = maxf(0.0, _rise - dt)
		else:
			match state:
				PATROL:
					if gap <= AGGRO and _is_near_beat(player):
						_enter(CHASE)
					else:
						_patrol(dt)
				CHASE:
					if gap > GIVE_UP or not _is_near_beat(player):
						_set_out()
						_enter(PATROL)
					elif gap <= REACH + 0.01:
						_enter(TELEGRAPH)
					else:
						_walk(dt, way / gap, minf(CHASE_SPEED * dt, gap - REACH))
				TELEGRAPH:
					_turn(dt, way)
					if state_time >= TELEGRAPH_TIME - 1e-4:
						swings += 1
						_struck = false
						_enter(ATTACK)
				ATTACK:
					if not _struck and state_time >= STRIKE_AT - 1e-4:
						_struck = true
						if gap <= STRIKE_REACH:
							strike_fn.call(self)
					if state_time >= ATTACK_TIME + RECOVERY_TIME - 1e-4:
						_enter(TELEGRAPH if gap <= REACH + 0.3 else CHASE)
				COLLAPSED:
					if state_time >= DOWN_TIME - 1e-4:
						go_home()
						_rise = RISE_TIME
						_pose()
		_settle(dt)


	func take_hit(damage := 1) -> void:
		hp -= damage
		_flinch()
		say_fn.call("hit", self)
		if hp <= 0:
			_enter(COLLAPSED)
		elif state == PATROL:
			_enter(CHASE)


	func _enter(next: int) -> void:
		super(next)
		if next == TELEGRAPH:
			say_fn.call("telegraph", self)
		elif next == ATTACK:
			say_fn.call("attack", self)
		elif next == COLLAPSED:
			say_fn.call("collapse", self)


	func _is_near_beat(spot: Vector2) -> bool:
		return spot.distance_to((beat[0] + beat[1]) * 0.5) <= TERRITORY


	func _set_out() -> void:
		_nearest = INF
		_bored = 0.0
		_rest = 0.0


	func _patrol(dt: float) -> void:
		if _rest > 0.0:
			_rest -= dt
			_turn(dt, post.watch - at())
			return
		var way := beat[_goal] - at()
		var left := way.length()
		if left < _nearest - 0.02:
			_nearest = left
			_bored = 0.0
		else:
			_bored += dt
		if left < 0.05 or _bored > BORED:
			_goal = 1 - _goal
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
			_strode += far
			if _strode >= STEP_LENGTH:
				_strode = 0.0
				say_fn.call("step", self)
			return
		_turn(dt, way)


	func _turn(dt: float, way: Vector2) -> void:
		if way.length_squared() > 1e-6:
			yaw = lerp_angle(yaw, atan2(way.x, way.y), 1.0 - exp(-TURN * dt))
			rotation.y = yaw


	func _pose() -> void:
		var wound := 0.0
		if _rise > 0.0:
			_seek(&"Collapse", _rise)
		elif state == COLLAPSED:
			_seek(&"Collapse", state_time)
		elif state == TELEGRAPH:
			wound = smoothstep(0.0, 0.6, state_time / TELEGRAPH_TIME)
			_seek(&"Attack", WINDUP_AT * wound)
		elif state == ATTACK and state_time < ATTACK_TIME:
			_seek(&"Attack", WINDUP_AT + state_time)
		elif _speed > 0.0:
			# The legs keep up with the ground.
			_seek(&"Walk", fposmod(_clock * _speed / PATROL_SPEED, _length(&"Walk")))
		else:
			_seek(&"Idle", fposmod(_clock, _length(&"Idle")))
		# The eyes flare before a swing.
		skull.emission_energy_multiplier = skull_glow * (1.0 + 1.5 * wound)


class Goblin extends Creature:
	enum { STUMP_CROUCH, RUMMAGE, SCURRY_FLEE, HIDING, STARTLED_DROP }

	const WARY := 7.5
	const SAFE := 11.0                  ## far enough from the wizard to stop running
	const FLEE_SPEED := 3.8
	const RETURN_SPEED := 1.45
	const FLEE_TIME := 4.5
	const FLEE_RANGE := 12.0            ## metres run at most
	const LEASH := 8.0                  ## and no further than this from home, to stay in its pocket
	const PANIC_TIME := 1.2             ## runs at least this long, even from a distant bolt
	const HIDE_TIME := 5.0
	const DROP_TIME := 0.6
	const BURROW_TIME := 8.0
	const STRIDE := 0.16                ## short enough not to skip over a post
	const GLINT_GAP := 2.0
	const DODGES: Array[float] = [0.0, 0.45, -0.45, 0.9, -0.9, 1.2, -1.2, 1.55, -1.55, 1.8, -1.8, 2.2, -2.2]

	var nest := {}
	var home := Vector2.ZERO
	var relic: MeshInstance3D
	var glints: Array[Glint] = []
	var burrowed := false
	var rng := RandomNumberGenerator.new()

	var _duration := 0.0
	var _route: Array[Vector2] = []     ## the way back
	var _distance := 0.0
	var _drops := 0
	var _side := 1.0
	var _returning := false


	func is_hittable() -> bool:
		return awake and state != STARTLED_DROP and not burrowed


	func go_home() -> void:
		home = open_fn.call(self, nest.home)
		_route.clear()
		_returning = false
		burrowed = false
		flash = 0.0
		body.material_overlay = null
		model.visible = true
		model.scale = Vector3.ONE
		model.position = Vector3.ZERO
		for glint in glints:
			glint.visible = false
		_stand(home)
		_look(nest.chest - home)
		_enter(STUMP_CROUCH)


	func step(dt: float, player: Vector2) -> void:
		for glint in glints:
			if glint.visible:
				glint.step(dt)
		state_time += dt
		var away := at() - player
		match state:
			STUMP_CROUCH, RUMMAGE:
				if away.length() <= WARY:
					_grab_and_run()
				elif state_time >= _duration:
					_enter(RUMMAGE if state == STUMP_CROUCH else STUMP_CROUCH)
			SCURRY_FLEE:
				_flee(minf(dt, FLEE_TIME - (state_time - dt)), away)
				var is_safe := at().distance_to(player) > SAFE and state_time >= PANIC_TIME
				if is_safe or _distance >= FLEE_RANGE - 1e-4 or state_time >= FLEE_TIME - 1e-4:
					_enter(HIDING)
			STARTLED_DROP:
				model.scale = Vector3.ONE * lerpf(1.0, 0.01, smoothstep(FLASH_TIME, DROP_TIME, state_time))
				if state_time >= DROP_TIME - 1e-4:
					burrowed = true
					model.visible = false
					_enter(HIDING)
			HIDING:
				if burrowed:
					if state_time >= BURROW_TIME - 1e-4:
						go_home()
				elif state_time >= HIDE_TIME - 1e-4:
					# Only once the wizard has left both it and the chest alone.
					_returning = minf(away.length(), home.distance_to(player)) > WARY + 1.0
					if _returning:
						_walk_home(dt)
		_settle(dt)


	## A bolt out of the blue sends it running. One on the run knocks the loot out of it.
	func take_hit(_damage := 1) -> void:
		_flinch()
		if state == STUMP_CROUCH or state == RUMMAGE:
			_grab_and_run()
			return
		if state == SCURRY_FLEE:
			for i in glints.size():
				glints[i].drop(position, Vector3.RIGHT.rotated(Vector3.UP, TAU * i / glints.size()) * 0.58)
		_returning = false
		_enter(STARTLED_DROP)


	func _enter(next: int) -> void:
		relic.visible = next == SCURRY_FLEE
		if next == STUMP_CROUCH:
			_duration = rng.randf_range(3.5, 5.5)
		elif next == RUMMAGE:
			_duration = rng.randf_range(2.2, 3.4)
			say_fn.call("goblin_rummage", self)
		super(next)


	func _pose() -> void:
		if burrowed:
			return
		var clip := &"StumpCrouch"
		var tempo := 1.0
		if state == RUMMAGE:
			clip = &"Rummage"
		elif state == SCURRY_FLEE:
			clip = &"ScurryFlee"
		elif _returning:
			clip = &"ScurryFlee"
			tempo = RETURN_SPEED / FLEE_SPEED
		elif state == STARTLED_DROP:
			clip = &"Idle"
		_seek(clip, fposmod(state_time * tempo, _length(clip)))


	func _grab_and_run() -> void:
		_distance = 0.0
		_drops = 0
		_side = 1.0
		say_fn.call("goblin_scurry", self)
		_enter(SCURRY_FLEE)


	func _flee(dt: float, away: Vector2) -> void:
		var heading := (away.normalized() + (nest.flee_dir as Vector2) * 0.2).normalized()
		var budget := minf(FLEE_SPEED * dt, FLEE_RANGE - _distance)
		while budget > 1e-5:
			var stride := minf(STRIDE, budget)
			if not _dash(heading, stride):
				return
			budget -= stride
			_drop_trail()


	## One stride that way, or as near to it as is open. False when cornered.
	func _dash(heading: Vector2, stride: float) -> bool:
		for dodge in DODGES:
			var way := heading.rotated(dodge * _side)
			var spot := at() + way * stride
			if spot.distance_to(home) > LEASH or not clear_fn.call(self, at(), spot):
				continue
			if dodge < 0.0:
				_side = -_side
			_distance += stride
			_route.append(at())
			_stand(spot)
			_look(way)
			return true
		return false


	func _drop_trail() -> void:
		if _drops == glints.size() or _distance < GLINT_GAP:
			return
		for i in _drops:
			if at().distance_to(Vector2(glints[i].origin.x, glints[i].origin.z)) < GLINT_GAP:
				return
		glints[_drops].drop(position)
		_drops += 1


	func _walk_home(dt: float) -> void:
		var budget := RETURN_SPEED * dt
		while budget > 1e-5 and not _route.is_empty():
			var from := at()
			var spot := from.move_toward(_route.back(), budget)
			if not clear_fn.call(self, from, spot):
				_returning = false
				return
			budget -= from.distance_to(spot)
			_stand(spot)
			_look(spot - from)
			if spot == _route.back():
				_route.pop_back()
		if _route.is_empty():
			go_home()


## A mote of stolen treasure. Each goblin has a fixed few; a hit throws them all at once.
class Glint extends MeshInstance3D:
	const LIFE := 6.0

	var age := LIFE
	var origin := Vector3.ZERO
	var kick := Vector3.ZERO
	var tint: StandardMaterial3D


	func setup(shape: BoxMesh, color: Color) -> void:
		top_level = true
		visible = false
		mesh = shape
		cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		tint = StandardMaterial3D.new()
		tint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		tint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		tint.albedo_color = color
		material_override = tint


	func drop(spot: Vector3, velocity := Vector3.ZERO) -> void:
		origin = spot
		kick = velocity
		age = 0.0
		visible = true
		step(0.0)


	func step(dt: float) -> void:
		age += dt
		if age >= LIFE - 1e-5:
			visible = false
			return
		var arc := minf(age / 0.55, 1.0)
		var pulse := sin(9.0 * age)
		position = origin + kick * arc + Vector3.UP * (0.2 + 0.035 * pulse + kick.length() * sin(PI * arc))
		rotation = Vector3(PI / 4.0, age * 4.0, PI / 4.0)
		scale = Vector3.ONE * (1.0 + 0.18 * pulse)
		tint.albedo_color.a = 1.0 - smoothstep(0.0, LIFE, age)


func _init() -> void:
	name = "CozyCreatures"


## Reads the models once and puts everyone at their posts, awake. Call once this node is in
## the tree. `ground_fn(x, z) -> float` is the height to stand on, decks included,
## `walkable_fn(x, z) -> bool` where feet can go, and `blocked_fn(x, z, r) -> bool` whether
## something solid is within r.
func setup(ground_fn: Callable, walkable_fn: Callable, blocked_fn: Callable) -> void:
	_ground = ground_fn
	_walkable = walkable_fn
	_blocked = blocked_fn
	var bones := _read_model(SKELETON_MODEL)
	var thief := _read_model(GOBLIN_MODEL)
	if bones != null:
		_post_guards(bones)
	if thief != null:
		_post_goblins(thief)
	set_reveal(reveal)


func step(dt: float, player_pos: Vector3) -> void:
	var player := Vector2(player_pos.x, player_pos.z)
	for creature in creatures:
		if creature.awake:
			creature.step(dt, player)


## Only the creatures of these pockets are about. The rest are hidden, and start over at
## their posts when their pocket comes back.
func set_active_regions(active_ids: Array) -> void:
	for creature in creatures:
		var on := active_ids.any(func(id: Variant) -> bool: return String(id) == creature.region)
		if on == creature.awake:
			continue
		creature.awake = on
		creature.visible = on
		creature.go_home()


## Whether a bolt here strikes a creature. The one it strikes takes the hit.
func check_bolt_hit(world_pos: Vector3, damage := 1) -> bool:
	for creature in creatures:
		if creature.is_touching(world_pos):
			creature.take_hit(damage)
			return true
	return false


## The same question without the hit, for aiming.
func is_creature_at(world_pos: Vector3) -> bool:
	return creatures.any(func(creature: Creature) -> bool: return creature.is_touching(world_pos))


## Bone and bark cool toward phosphor. Flames, eyes and relics stay.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for skin in _skins:
		skin.albedo_color = Color.WHITE.lerp(BODY_REVEALED, reveal)
		# Skulls keep their own glow for the eyes.
		if skin.emission_texture == null:
			skin.emission_energy_multiplier = 0.13 * reveal


func reset() -> void:
	for creature in creatures:
		creature.go_home()


func get_stats() -> Dictionary:
	var stats := {"count": creatures.size(), "skeletons": guards.size(), "goblins": goblins.size(), "awake": 0,
		"hunting": 0, "collapsed": 0, "fleeing": 0, "glints": 0, "reveal": reveal}
	for creature in creatures:
		stats.awake += int(creature.awake)
	for guard in guards:
		stats.hunting += int(guard.state in [Guard.CHASE, Guard.TELEGRAPH, Guard.ATTACK])
		stats.collapsed += int(guard.state == Guard.COLLAPSED)
	for goblin in goblins:
		stats.fleeing += int(goblin.state == Goblin.SCURRY_FLEE)
		for glint in goblin.glints:
			stats.glints += int(glint.visible)
	return stats


# Getting about

func _is_open(creature: Creature, spot: Vector2) -> bool:
	return is_finite(_ground.call(spot.x, spot.y)) and _walkable.call(spot.x, spot.y) \
		and not _blocked.call(spot.x, spot.y, creature.body_r)


func _is_clear(creature: Creature, from: Vector2, to: Vector2) -> bool:
	if not _is_open(creature, to):
		return false
	if absf(_ground.call(to.x, to.y) - _ground.call(from.x, from.y)) > STEP_UP:
		return false
	for other in creatures:
		if other == creature or not other.is_hittable():
			continue
		# Those already too close may still part.
		var gap := other.at().distance_to(to)
		if gap < creature.body_r + other.body_r + 0.2 and gap < other.at().distance_to(from):
			return false
	return true


## The closest open spot, feeling outward in rings. `wanted` itself when there is none, as
## while its pocket is still loading.
func _find_open(creature: Creature, wanted: Vector2) -> Vector2:
	if _is_open(creature, wanted):
		return wanted
	for ring in range(1, 13):
		for i in 8 * ring:
			var spot := wanted + Vector2.from_angle(TAU * i / (8 * ring)) * (0.25 * ring)
			if _is_open(creature, spot):
				return spot
	return wanted


# Building

func _post_guards(model: Node3D) -> void:
	var source := model.find_child("SkeletonBody", true, false) as MeshInstance3D
	var skull_at := 0
	for k in source.mesh.get_surface_count():
		var painted := source.mesh.surface_get_material(k) as StandardMaterial3D
		if painted.resource_name == "Mat_SkelSkull":
			skull_at = k
		else:
			source.set_surface_override_material(k, _own(painted))
	_no_shadow(model, "SkeletonGlow")
	var glare := _make_glare(FLASH_ICE)
	for k in PATROLS.size():
		var guard := Guard.new()
		guard.name = "Skeleton%d" % (k + 1)
		guard.region = PATROLS[k].region
		guard.post = PATROLS[k]
		guard.hit_r = 0.65
		guard.hit_height = 1.65
		_take_model(guard, model if k == 0 else model.duplicate(), "SkeletonBody", glare)
		# Eyes flare one skeleton at a time, so each has its own skull.
		guard.skull = _own(source.mesh.surface_get_material(skull_at))
		guard.skull_glow = guard.skull.emission_energy_multiplier
		guard.body.set_surface_override_material(skull_at, guard.skull)
		guards.append(guard)
		guard.go_home()


func _post_goblins(model: Node3D) -> void:
	var source := model.find_child("GoblinBody", true, false) as MeshInstance3D
	for k in source.mesh.get_surface_count():
		source.set_surface_override_material(k, _own(source.mesh.surface_get_material(k)))
	_no_shadow(model, "GoblinGlow")
	_no_shadow(model, "GoblinRelic")
	var glare := _make_glare(FLASH_GOLD)
	var shape := BoxMesh.new()
	shape.size = Vector3.ONE * 0.095
	for k in NESTS.size():
		var goblin := Goblin.new()
		goblin.name = "Goblin%d" % (k + 1)
		goblin.region = NESTS[k].region
		goblin.nest = NESTS[k]
		goblin.body_r = 0.35
		goblin.hit_r = 0.55
		goblin.hit_height = 1.05
		goblin.rng.seed = 144 + k
		_take_model(goblin, model if k == 0 else model.duplicate(), "GoblinBody", glare)
		goblin.relic = goblin.model.find_child("GoblinRelic", true, false)
		for color: Color in [GLINT_AMBER, GLINT_LILAC, GLINT_AMBER]:
			var glint := Glint.new()
			glint.setup(shape, color)
			goblin.add_child(glint)
			goblin.glints.append(glint)
		goblins.append(goblin)
		goblin.go_home()


func _take_model(creature: Creature, model: Node3D, body_name: String, glare: StandardMaterial3D) -> void:
	creature.model = model
	model.name = "Model"
	creature.add_child(model)
	add_child(creature)
	creature.body = model.find_child(body_name, true, false)
	creature.skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	creature.clips = model.find_children("*", "AnimationPlayer", true, false)[0]
	creature.clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	creature.glare = glare
	creature.ground_fn = _ground
	creature.clear_fn = _is_clear
	creature.open_fn = _find_open
	creature.say_fn = _say
	creature.strike_fn = _strike
	creatures.append(creature)


func _say(event: String, creature: Creature) -> void:
	if on_sound_fn.is_valid():
		on_sound_fn.call(event, "skeleton" if creature is Guard else "goblin", creature.position)


func _strike(guard: Creature) -> void:
	if on_player_hit_fn.is_valid():
		on_player_hit_fn.call(SWING_DAMAGE, guard.position)


## A copy of a painted material that the reveal can reach.
func _own(source: StandardMaterial3D) -> StandardMaterial3D:
	var skin := source.duplicate() as StandardMaterial3D
	if not skin.emission_enabled:
		skin.emission_enabled = true
		skin.emission = EMERALD
		skin.emission_energy_multiplier = 0.0
	_skins.append(skin)
	return skin


static func _make_glare(color: Color) -> StandardMaterial3D:
	var glare := StandardMaterial3D.new()
	glare.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glare.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	glare.albedo_color = color
	return glare


static func _no_shadow(model: Node3D, part: String) -> void:
	(model.find_child(part, true, false) as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


static func _read_model(path: String) -> Node3D:
	var disk := ProjectSettings.globalize_path(path)
	if FileAccess.file_exists(disk):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		if document.append_from_file(disk, state) == OK:
			return document.generate_scene(state, MODEL_FPS) as Node3D
	elif ResourceLoader.exists(path):
		return (load(path) as PackedScene).instantiate() as Node3D
	push_error("Cannot load model %s" % path)
	return null
