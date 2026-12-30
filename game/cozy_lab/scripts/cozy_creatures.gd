extends Node3D
## Who lives in the cozy pockets: two Skeleton Warriors on patrol and two Hooded
## Root-Goblins at their chests. Skeletons chase, wind up and swing; two bolts bring one
## down for a while. Goblins grab their relic and run.
##
## The expanded world has two more skeletons and three kinds of goblin. Scavengers rummage
## and run, thieves pick the satchel and must be caught, and raiders hunt in pairs. The goblins
## have two sets of models, which set_art_version() swaps on the spot.
##
## Knows the world only through the callables given to setup(). What it does to the world
## goes out through the on_*_fn callables, and any of them may be left empty. Keep this node
## at the origin and call step() once per tick. Flames, eyes and relics glow by themselves:
## there are no lights here.

const SKELETON_MODEL := "res://diorama/assets/lookdev_v2/skeleton_stylized.glb"
const GOBLIN_MODEL := "res://province/assets/models/root_goblin.glb"
const MODEL_FPS := 24.0
## The goblins' second look, by archetype. Same bones and clips, with what each kind wears
## already on it.
const REFINED_MODELS := {
	"scavenger": "res://cozy_lab/assets/models_v2/goblin_scavenger_v2.glb",
	"thief": "res://cozy_lab/assets/models_v2/goblin_thief_v2.glb",
	"aggressive": "res://cozy_lab/assets/models_v2/goblin_aggressive_v2.glb",
}

## `watch` is the spot a skeleton looks at while it rests at either end of its beat.
const PATROLS: Array[Dictionary] = [
	{"region": "citadel", "from": Vector2(7.5, -7.0), "to": Vector2(11.0, -7.0), "watch": Vector2(9.0, 0.0)},
	{"region": "root_hollow", "from": Vector2(-11.0, -9.5), "to": Vector2(-7.5, -10.5), "watch": Vector2(-6.0, -3.0)},
]
const NESTS: Array[Dictionary] = [
	{"region": "root_hollow", "home": Vector2(-8.5, -6.5), "chest": Vector2(-7.6, -6.1), "flee_dir": Vector2(-0.8, -0.6)},
	{"region": "waystone_cove", "home": Vector2(-8.0, 7.5), "chest": Vector2(-7.1, 7.9), "flee_dir": Vector2(-0.8, 0.6)},
]

## The rest is for the expanded world only. `watch` is what a goblin looks at from its home.
const OUTER_PATROLS: Array[Dictionary] = [
	{"region": "briar_deep", "from": Vector2(-33.5, -22.0), "to": Vector2(-29.5, -22.2), "watch": Vector2(-31.6, -17.0)},
	{"region": "sunken_ruins", "from": Vector2(-22.0, 23.0), "to": Vector2(-17.0, 23.0), "watch": Vector2(-14.0, 28.0)},
]
const OUTER_NESTS: Array[Dictionary] = [
	{"region": "emerald_fen", "home": Vector2(33.8, 15.6), "watch": Vector2(36.8, 17.6), "flee_dir": Vector2(-0.8, -0.6)},
]
const THIEF_NESTS: Array[Dictionary] = [
	{"region": "root_hollow", "home": Vector2(-9.6, -14.8), "watch": Vector2(-9.5, -8.0)},
	{"region": "emerald_fen", "home": Vector2(30.2, 22.0), "watch": Vector2(31.0, 17.0)},
	{"region": "briar_deep", "home": Vector2(-31.6, -17.2), "watch": Vector2(-31.6, -10.0)},
]
## Neighbours, near enough to hear each other's cry.
const RAIDER_NESTS: Array[Dictionary] = [
	{"region": "briar_deep", "home": Vector2(-35.0, -8.2), "watch": Vector2(-31.6, -9.6)},
	{"region": "briar_deep", "home": Vector2(-31.0, -7.0), "watch": Vector2(-31.6, -9.6)},
	{"region": "sunken_ruins", "home": Vector2(-17.0, 29.8), "watch": Vector2(-14.0, 28.0)},
	{"region": "sunken_ruins", "home": Vector2(-12.2, 29.6), "watch": Vector2(-14.0, 28.0)},
]

const POSE_FPS := 15.0
const FLASH_TIME := 0.15
const RECOIL := 0.16
const STEP_UP := 0.45               ## a taller step than this is a wall or a drop
const HIT_SLACK := 0.00002          ## for Vector3 rounding
const SAME_LEVEL := 1.6
const SWING_DAMAGE := 18.0
const SNARE_DRAG := 0.15            ## how much of its speed a snared creature keeps
const SHOVE_SPEED := 12.0
const SHOVE_STRIDE := 0.16          ## short enough not to be pushed through a post

const EMERALD := Color("22b86b")
const FLASH_ICE := Color("8cf0ff")
const FLASH_GOLD := Color("fff2ba")
const SNARE_INK := Color(0.1, 0.45, 0.36) ## added to the colours underneath
const GLINT_AMBER := Color("ffcf58")
const GLINT_LILAC := Color("d394ff")
const BODY_REVEALED := Color(0.76, 1.0, 0.87)

## How the kinds differ to the eye. `wash` is how much of its own colour the bark keeps under
## the tint.
const LOOKS := {
	"scavenger": {"tint": Color(0.86, 1.14, 0.62), "wash": 0.45, "eyes": Color("ffb02e")},
	"thief": {"tint": Color(0.52, 0.42, 1.02), "wash": 0.2, "eyes": Color("2ff4ff")},
	"aggressive": {"tint": Color(0.98, 0.32, 0.24), "wash": 0.3, "eyes": Color("ff4a12")},
}
const CANVAS := Color("c9a874")
const LEATHER := Color("3a2418")
const BRASS := Color("d8a13c")
const IRON := Color("6d7480")
const EDGE := Color("c4ccd6")
const WAR_PAINT := Color("ff2a1c")
const LOOT_GOLD := Color("ffd75a")
const LOOT_CYAN := Color("5af6ff")

var guards: Array[Guard] = []
var goblins: Array[Goblin] = []
var creatures: Array[Creature] = [] ## all of the above
var reveal := 0.0
var art_v2 := false
var on_sound_fn := Callable()       ## (event, kind, pos), as CozyAudio.play_creature_event() takes it
var on_player_hit_fn := Callable()  ## (damage, from_pos), when a swing lands
var on_pickpocket_start_fn := Callable() ## (goblin_pos), as a thief reaches for the satchel
## (goblin) -> {id, name, rarity, qty}. Takes one item out of the satchel for good and
## answers with it, or with {} when there is nothing to take.
var on_pickpocket_steal_fn := Callable()
var on_loot_recovered_fn := Callable() ## (item, pos), with the very item that was taken
## (region, item, pos), as a thief gets away. The item is in its burrow from then on. Left empty,
## the item is lost.
var on_loot_stashed_fn := Callable()
## (kind, msg, pos). `kind` is thief_tug, pickpocket, pickpocket_empty, loot_recover, loot_lost or
## war_cry.
var on_alert_fn := Callable()

var _ground := Callable()
var _walkable := Callable()
var _blocked := Callable()
var _quarry := Quarry.new()
var _skins: Dictionary[StandardMaterial3D, Color] = {} ## and the colour each has unrevealed
var _snare_ink := _make_glare(SNARE_INK)


## What the creatures know of the wizard.
class Quarry extends RefCounted:
	var pos := Vector3.ZERO
	var facing := Vector2(0.0, -1.0)
	var pack := Vector3.ZERO
	var is_vulnerable := false


## One of a goblin's two looks, with everything that has to change along with it.
class Rig extends RefCounted:
	var model: Node3D
	var body: MeshInstance3D
	var clips: AnimationPlayer
	var skeleton: Skeleton3D
	var relic: MeshInstance3D
	var sack: Node3D                    ## only a thief has one


## What both kinds share: a place in a pocket, a rig posed by hand and a flinch.
class Creature extends Node3D:
	var region := ""
	var awake := true
	var wanted := true                  ## its pocket is loaded
	var quarry: Quarry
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
	var swing_damage := SWING_DAMAGE
	var model: Node3D
	var body: MeshInstance3D
	var clips: AnimationPlayer
	var skeleton: Skeleton3D
	var glare: StandardMaterial3D       ## laid over the body for a hit
	var flash := 0.0
	var snare_ink: StandardMaterial3D   ## and for a snare
	var snared := 0.0                   ## seconds left
	var shoved := Vector2.ZERO          ## metres it has yet to be pushed

	var _pose_clock := 0.0


	func at() -> Vector2:
		return Vector2(position.x, position.z)


	func is_hittable() -> bool:
		return awake


	func is_touching(spot: Vector3) -> bool:
		var up := spot.y - position.y
		return is_hittable() and up >= 0.0 and up <= hit_height + HIT_SLACK \
			and at().distance_to(Vector2(spot.x, spot.z)) <= hit_r + HIT_SLACK


	## On about the same height as the wizard, not under the floor they stand on.
	func is_level() -> bool:
		return absf(quarry.pos.y - position.y) < SAME_LEVEL


	func is_hunting() -> bool:
		return false


	## Can't be put to sleep just now, even if its pocket is unloaded.
	func is_busy() -> bool:
		return false


	func step(_dt: float, _player: Vector2) -> void:
		pass


	func take_hit(_damage := 1) -> void:
		pass


	## A hit that also pushes and breaks a windup. Answers whether there was one to break.
	func take_blow(damage: int, push: Vector2) -> bool:
		var was_winding_up := is_winding_up()
		take_hit(damage)
		shoved = push
		if is_winding_up():
			_break_off()
		return was_winding_up


	## About to strike or steal.
	func is_winding_up() -> bool:
		return false


	func _break_off() -> void:
		pass


	## The part of its speed that a snare leaves it.
	func drag() -> float:
		return SNARE_DRAG if snared > 0.0 else 1.0


	func go_home() -> void:
		pass


	func _pose() -> void:
		pass


	func _flinch() -> void:
		flash = FLASH_TIME
		body.material_overlay = glare


	## The end of every step(): flinch and snare wear off and the pose changes when it is due.
	func _settle(dt: float) -> void:
		if shoved != Vector2.ZERO:
			_slide(dt)
		flash = maxf(0.0, flash - dt)
		snared = snared - dt if snared - dt > 1e-5 else 0.0
		if flash <= 1e-5:
			body.material_overlay = snare_ink if snared > 0.0 else null
		model.position.z = -RECOIL * sin(PI * flash / FLASH_TIME)
		_pose_clock += dt * POSE_FPS
		if _pose_clock >= 1.0 - 1e-4:
			_pose_clock = maxf(0.0, _pose_clock - 1.0) if _pose_clock < 2.0 else 0.0
			_pose()


	## Pushed along until the push is spent or something solid ends it.
	func _slide(dt: float) -> void:
		var way := shoved.normalized()
		var left := shoved.length()
		var budget := minf(SHOVE_SPEED * dt, left)
		while budget > 1e-5:
			var stride := minf(SHOVE_STRIDE, budget)
			if not _nudge(at() + way * stride):
				shoved = Vector2.ZERO
				return
			budget -= stride
			left -= stride
		shoved = way * left if left > 1e-3 else Vector2.ZERO


	func _nudge(spot: Vector2) -> bool:
		if not clear_fn.call(self, at(), spot):
			return false
		_stand(spot)
		return true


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
	const TELEGRAPH_TIME := 0.42        ## with STRIKE_AT, 0.62 s from the first warning to the blow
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


	func is_hunting() -> bool:
		return state in [CHASE, TELEGRAPH, ATTACK]


	func is_winding_up() -> bool:
		return state == TELEGRAPH or (state == ATTACK and not _struck)


	func _break_off() -> void:
		_enter(CHASE)


	## Back at the post, whole and at rest.
	func go_home() -> void:
		beat = [open_fn.call(self, post.from), open_fn.call(self, post.to)]
		hp = MAX_HP
		flash = 0.0
		snared = 0.0
		shoved = Vector2.ZERO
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
		elif shoved == Vector2.ZERO:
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
			snared = 0.0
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
		far *= drag()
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

	var archetype := "scavenger"
	var alert_fn := Callable()          ## (kind, msg, goblin)
	var build := 1.0                    ## its size
	var pace := FLEE_SPEED
	var leash := LEASH
	var nest := {}
	var home := Vector2.ZERO
	var relic: MeshInstance3D
	var glints: Array[Glint] = []
	var plain: Rig                      ## Version A
	var refined: Rig                    ## Version B, null until it is first asked for
	var burrowed := false
	var rng := RandomNumberGenerator.new()

	var _duration := 0.0
	var _route: Array[Vector2] = []     ## the way back
	var _distance := 0.0
	var _drops := 0
	var _side := 1.0
	var _returning := false
	var _gaze := Vector2.ZERO


	func is_hittable() -> bool:
		return awake and state != STARTLED_DROP and not burrowed


	func go_home() -> void:
		home = open_fn.call(self, nest.home)
		_gaze = nest.chest if nest.has("chest") else nest.watch
		_route.clear()
		_returning = false
		burrowed = false
		flash = 0.0
		snared = 0.0
		shoved = Vector2.ZERO
		body.material_overlay = null
		model.visible = true
		model.scale = Vector3.ONE * build
		model.position = Vector3.ZERO
		for glint in glints:
			glint.visible = false
		_stand(home)
		_look(_gaze - home)
		_begin()


	func step(dt: float, player: Vector2) -> void:
		_fade_glints(dt)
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
				_sink()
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


	## Changes its look in the middle of whatever it is doing.
	func wear(rig: Rig) -> void:
		if rig == null or rig.model == model:
			return
		rig.model.transform = model.transform
		rig.model.visible = model.visible
		rig.body.material_overlay = body.material_overlay
		model.visible = false
		model = rig.model
		body = rig.body
		clips = rig.clips
		skeleton = rig.skeleton
		relic = rig.relic
		_show_loot()
		_pose()


	## Only what it has in its hands or on its back is to be seen.
	func _show_loot() -> void:
		relic.visible = state == SCURRY_FLEE


	## What it does first at its nest.
	func _begin() -> void:
		_enter(STUMP_CROUCH)


	## Stays within its leash, and remembers the way it was pushed.
	func _nudge(spot: Vector2) -> bool:
		var from := at()
		if spot.distance_to(home) > leash or not super(spot):
			return false
		_route.append(from)
		return true


	## Shrinks into the ground.
	func _sink() -> void:
		model.scale = Vector3.ONE * build * lerpf(1.0, 0.01, smoothstep(FLASH_TIME, DROP_TIME, state_time))
		if state_time >= DROP_TIME - 1e-4:
			burrowed = true
			model.visible = false
			_enter(HIDING)


	func _fade_glints(dt: float) -> void:
		for glint in glints:
			if glint.visible:
				glint.step(dt)


	func _enter(next: int) -> void:
		if next == STUMP_CROUCH:
			_duration = rng.randf_range(3.5, 5.5)
		elif next == RUMMAGE:
			_duration = rng.randf_range(2.2, 3.4)
			say_fn.call("goblin_rummage", self)
		elif next == STARTLED_DROP:
			snared = 0.0
		super(next)
		_show_loot()


	func _pose() -> void:
		if not burrowed:
			_seek(_clip(), fposmod(state_time * _tempo(), _length(_clip())))


	func _clip() -> StringName:
		if state == RUMMAGE:
			return &"Rummage"
		if state == SCURRY_FLEE or (_returning and state == HIDING):
			return &"ScurryFlee"
		return &"Idle" if state == STARTLED_DROP else &"StumpCrouch"


	func _tempo() -> float:
		return drag() * (RETURN_SPEED / FLEE_SPEED if _returning and state == HIDING else 1.0)


	func _grab_and_run() -> void:
		_distance = 0.0
		_drops = 0
		_side = 1.0
		say_fn.call("goblin_scurry", self)
		_enter(SCURRY_FLEE)


	func _flee(dt: float, away: Vector2) -> void:
		var heading := (away.normalized() + (nest.flee_dir as Vector2) * 0.2).normalized()
		var budget := minf(pace * drag() * dt, FLEE_RANGE - _distance)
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
			if spot.distance_to(home) > leash or not clear_fn.call(self, at(), spot):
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
		var budget := RETURN_SPEED * drag() * dt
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


## Tinkers about its nest and runs from everyone. It never raises a hand.
class Scavenger extends Goblin:
	enum { WANDER = 10 }

	const RUN_SPEED := 3.2
	const STROLL_SPEED := 1.1
	const ROAM := 2.8                   ## how far it strolls from its nest

	var _goal := Vector2.ZERO


	func _init() -> void:
		archetype = "scavenger"
		pace = RUN_SPEED


	func step(dt: float, player: Vector2) -> void:
		if state != WANDER:
			super(dt, player)
			return
		_fade_glints(dt)
		state_time += dt
		var from := at()
		var spot := from.move_toward(_goal, STROLL_SPEED * drag() * dt)
		if from.distance_to(player) <= WARY:
			_grab_and_run()
		elif from.distance_to(_goal) < 0.01 or not clear_fn.call(self, from, spot):
			_enter(RUMMAGE)
		else:
			_stand(spot)
			_look(spot - from)
		_settle(dt)


	func take_hit(damage := 1) -> void:
		if state == WANDER:
			_flinch()
			_grab_and_run()
		else:
			super(damage)


	## Between two rummages it strolls: out to somewhere open, then home again.
	func _enter(next: int) -> void:
		if state == RUMMAGE and next == STUMP_CROUCH and _pick_stroll():
			next = WANDER
		super(next)


	func _clip() -> StringName:
		return &"ScurryFlee" if state == WANDER else super()


	func _tempo() -> float:
		return 0.45 * drag() if state == WANDER else super()


	func _pick_stroll() -> bool:
		_goal = home
		if at().distance_to(home) > 0.1:
			return _is_way_clear(at(), home)
		for i in 8:
			_goal = home + Vector2.from_angle(rng.randf() * TAU) * rng.randf_range(1.2, ROAM)
			if _is_way_clear(home, _goal):
				return true
		return false


	func _is_way_clear(from: Vector2, to: Vector2) -> bool:
		var count := ceili(from.distance_to(to) / STRIDE)
		for i in count:
			if not clear_fn.call(self, from.lerp(to, float(i) / count), from.lerp(to, float(i + 1) / count)):
				return false
		return true


	## The way back ends at the nest, wherever the run began.
	func _grab_and_run() -> void:
		_route.assign([home])
		super()


## A goblin with business away from its nest: it hunts, runs far and finds its own way back.
class Prowler extends Goblin:
	const STUCK_TIME := 3.0
	const LANES := 12
	const LOOK_AHEAD := 5               ## in steps of 0.7 m

	var respawn_time := 20.0

	var _going := 0.0                   ## speed this tick
	var _anchor := Vector2.ZERO         ## where it last got anywhere
	var _stuck := 0.0


	func _init() -> void:
		leash = INF


	func step(dt: float, player: Vector2) -> void:
		_fade_glints(dt)
		state_time += dt
		_going = 0.0
		if at().distance_to(_anchor) > 1.0:
			_anchor = at()
			_stuck = 0.0
		elif snared <= 0.0:
			_stuck += dt
		if state == STARTLED_DROP:
			_sink()
		elif state == HIDING:
			if state_time >= respawn_time - DROP_TIME - 1e-4:
				go_home()
		elif shoved == Vector2.ZERO:
			_prowl(dt, player - at())
		_settle(dt)


	func _prowl(_dt: float, _way: Vector2) -> void:
		pass


	func _enter(next: int) -> void:
		_anchor = at()
		_stuck = 0.0
		super(next)


	func _show_loot() -> void:
		relic.visible = false


	## Runs that way, round whatever stands in it.
	func _run(dt: float, way: Vector2, speed: float) -> void:
		var from := at()
		var budget := speed * drag() * dt
		while budget > 1e-5:
			var stride := minf(STRIDE, budget)
			if not _dash(way, stride):
				break
			budget -= stride
		_route.clear()
		if dt > 0.0:
			_going = from.distance_to(at()) / dt


	## Walks back to its nest. One that can't get there burrows.
	func _go_back(dt: float) -> void:
		var way := home - at()
		if way.length() < 0.3:
			_look(_gaze - at())
			_begin()
		elif _stuck > STUCK_TIME:
			_enter(STARTLED_DROP)
		else:
			_run(dt, way.normalized(), RETURN_SPEED * 1.3)


	## Away from the wizard, but rather down an open lane than into a corner.
	func _way_out(way: Vector2) -> Vector2:
		var ahead := Vector2(sin(yaw), cos(yaw))
		var away := -way.normalized() if way.length() > 1e-3 else ahead
		var best := away
		var most := -INF
		for i in LANES:
			# Straight away first, then ever further to either side.
			var lane := away.rotated(TAU / LANES * ceili(i * 0.5) * (1 if i % 2 == 0 else -1))
			var score := lane.dot(away) + 0.3 * lane.dot(ahead)
			if score + 1.2 <= most:
				continue # Not even a free run would make it the best.
			var free := 0
			while free < LOOK_AHEAD and clear_fn.call(self, at() + lane * free * 0.7, at() + lane * (free + 1) * 0.7):
				free += 1
			score += 1.2 * free / LOOK_AHEAD
			if score > most:
				most = score
				best = lane
		return best


	func _clip() -> StringName:
		if state == STARTLED_DROP:
			return super()
		return &"ScurryFlee" if _going > 0.2 else &"StumpCrouch"


	func _tempo() -> float:
		return maxf(_going / FLEE_SPEED, 0.45) if _going > 0.2 else 1.0


	## Turns a bone further than the clip does.
	func _bend(bone: String, by: Quaternion) -> void:
		var k := skeleton.find_bone(bone)
		skeleton.set_bone_pose_rotation(k, skeleton.get_bone_pose_rotation(k) * by)


## Creeps up from behind, reaches into the satchel and runs with what it got. What it carries
## is what steal_fn handed over and nothing else.
class Thief extends Prowler:
	enum { LURK = 20, STALK_BEHIND, PICKPOCKET, FLEE_WITH_LOOT, FLEE, SLINK_BACK }

	const NOTICE := 13.0
	const LOSE := 18.0
	const STALK_SPEED := 2.6
	const EARSHOT := 5.0
	const RUSTLE_GAP := 0.9             ## metres crept between two rustles
	const KEEP := 3.2                   ## the ring it creeps round on
	const BOLD_TIME := 14.0             ## then it no longer cares who is looking
	const PATIENCE := 26.0
	const GRAB_REACH := 1.25
	const GRAB_TIME := 1.0              ## long enough to feel the tug and turn round
	const DODGED := 2.2                 ## a wizard this far off has slipped away
	const COOLDOWN := 10.0
	const LOOT_SPEED := 4.0
	const DART_SPEED := 3.8
	const DART_TIME := 3.0
	const CATCH := 1.35
	const HEAD_START := 0.4             ## it begins within CATCH, so a tackle counts only after this
	const AWAY := 26.0
	const AWAY_TIME := 12.0
	const RESTFUL := 30.0               ## no point in running any further
	const STAGGER_TIME := 0.35
	const PANIC := 1.8
	const TRAIL_GAP := 1.3
	const SCALE := 0.94

	var stolen_item := {}
	var sack: Node3D
	var reach_fn := Callable()          ## (thief), as the hand goes in
	var steal_fn := Callable()          ## (thief) -> the item taken, or {}
	var recover_fn := Callable()        ## (thief, item)
	var stash_fn := Callable()          ## (thief, item) -> whether its burrow took it in

	var _cooldown := 0.0
	var _crept := 0.0
	var _heading := Vector2.ZERO
	var _think := 0.0
	var _trail := 0.0
	var _gone_for := 0.0
	var _caught := false


	func _init() -> void:
		super()
		archetype = "thief"
		build = SCALE
		hit_height *= SCALE


	## With loot on it, or just relieved of it, it is seen through to the end.
	func is_busy() -> bool:
		return not stolen_item.is_empty() or (_caught and not burrowed)


	func is_hunting() -> bool:
		return state == STALK_BEHIND or state == PICKPOCKET


	func is_winding_up() -> bool:
		return state == PICKPOCKET


	func go_home() -> void:
		stolen_item = {}
		_caught = false
		_cooldown = 0.0
		super()


	func take_hit(_damage := 1) -> void:
		_flinch()
		if state == FLEE_WITH_LOOT:
			_give_back()
		elif state == FLEE:
			_enter(STARTLED_DROP)
		else:
			_cooldown = COOLDOWN
			_dart()


	func wear(rig: Rig) -> void:
		if rig != null:
			sack.visible = false
			sack = rig.sack
		super(rig)


	func _show_loot() -> void:
		super()
		sack.visible = not stolen_item.is_empty()


	func _begin() -> void:
		_enter(LURK)


	func _prowl(dt: float, way: Vector2) -> void:
		_cooldown = maxf(0.0, _cooldown - dt)
		var gap := way.length()
		match state:
			LURK:
				if _is_tempted(gap):
					_enter(STALK_BEHIND)
			STALK_BEHIND:
				_stalk(dt, way, gap)
			PICKPOCKET:
				_look(Vector2(quarry.pack.x, quarry.pack.z) - at())
				if gap > DODGED or not is_level():
					_dart()
				elif state_time >= GRAB_TIME - 1e-4:
					_steal()
			FLEE_WITH_LOOT:
				_make_off(dt, way, gap)
			FLEE:
				if not _caught or state_time >= STAGGER_TIME:
					_escape(dt, way, DART_SPEED)
				if _caught and state_time >= PANIC - 1e-4:
					_enter(STARTLED_DROP)
				elif not _caught and state_time >= DART_TIME - 1e-4:
					_enter(SLINK_BACK)
			SLINK_BACK:
				if _is_tempted(gap):
					_enter(STALK_BEHIND)
				else:
					_go_back(dt)


	func _is_tempted(gap: float) -> bool:
		return gap <= NOTICE and _cooldown <= 0.0 and is_level()


	## Round to the wizard's back in a spiral, then straight in.
	func _stalk(dt: float, way: Vector2, gap: float) -> void:
		if gap <= GRAB_REACH and is_level():
			_enter(PICKPOCKET)
			return
		if gap > LOSE or state_time > PATIENCE or _stuck > STUCK_TIME or not is_level():
			_cooldown = 3.0
			_enter(SLINK_BACK)
			return
		var player := at() + way
		var behind := -quarry.facing
		var goal := player + behind * 0.85
		var off := behind.angle_to(-way)
		if absf(off) > 0.6 and state_time < BOLD_TIME:
			var turn := signf(off) * minf(absf(off), 2.0 / maxf(gap, 1.0))
			goal = player + behind.rotated(off - turn) * maxf(KEEP, gap - 2.0)
		_run(dt, (goal - at()).normalized(), STALK_SPEED)
		if gap <= EARSHOT:
			_crept += _going * dt
			if _crept >= RUSTLE_GAP:
				_crept = 0.0
				say_fn.call("thief_rustle", self)


	func _steal() -> void:
		var item: Dictionary = steal_fn.call(self)
		if item.is_empty() or item.get("qty", 1) <= 0:
			_dart()
			alert_fn.call("pickpocket_empty", "A thief finds nothing worth taking and scurries off.", self)
			return
		stolen_item = item
		_enter(FLEE_WITH_LOOT)
		say_fn.call("pickpocket", self)
		alert_fn.call("pickpocket", "A thief has your %s! Catch it!" % _loot_name(item), self)


	func _make_off(dt: float, way: Vector2, gap: float) -> void:
		if gap <= CATCH and state_time >= HEAD_START and is_level():
			_give_back()
			return
		_gone_for = _gone_for + dt if gap > AWAY else 0.0
		if _gone_for > AWAY_TIME:
			# Let go of it first, so that it is never in two places.
			var item := stolen_item
			stolen_item = {}
			_caught = true
			_enter(STARTLED_DROP)
			var msg := "The thief stashed your %s in its nearby burrow!" if stash_fn.call(self, item) \
				else "The thief got away with your %s."
			alert_fn.call("loot_lost", msg % _loot_name(item), self)
			return
		if gap < RESTFUL:
			_escape(dt, way, LOOT_SPEED)
		_trail += _going * dt
		if _trail >= TRAIL_GAP:
			_trail = 0.0
			glints[_drops % glints.size()].drop(position)
			_drops += 1


	func _escape(dt: float, way: Vector2, speed: float) -> void:
		_think -= dt
		if _think <= 0.0:
			_think = 0.25
			_heading = _way_out(way)
		_run(dt, _heading, speed)


	## Off with empty hands, chittering.
	func _dart() -> void:
		_enter(FLEE)
		say_fn.call("goblin_scurry", self)


	func _give_back() -> void:
		var item := stolen_item
		stolen_item = {}
		_caught = true
		for i in 5:
			glints[i].drop(position, Vector3.RIGHT.rotated(Vector3.UP, TAU * i / 5) * 0.7)
		_enter(FLEE)
		say_fn.call("loot_recover", self)
		recover_fn.call(self, item)
		alert_fn.call("loot_recover", "You take back your %s." % _loot_name(item), self)


	func _loot_name(item: Dictionary) -> String:
		return item.get("name", "treasure")


	func _enter(next: int) -> void:
		_think = 0.0
		super(next)
		if next == STALK_BEHIND:
			_crept = RUSTLE_GAP
		elif next == PICKPOCKET:
			_cooldown = COOLDOWN
			# The tell: one small spark at the pack.
			glints[0].drop(quarry.pack - Vector3.UP * 0.2, Vector3.UP * 0.05)
			reach_fn.call(self)
			alert_fn.call("thief_tug", "A Thief Goblin is tugging at your satchel!", self)
		elif next == FLEE_WITH_LOOT:
			_drops = 0
			_trail = TRAIL_GAP
			_gone_for = 0.0


	func _clip() -> StringName:
		return &"Rummage" if state == PICKPOCKET else super()


	func _tempo() -> float:
		return 1.8 if state == PICKPOCKET else super()


	func _pose() -> void:
		super()
		var lean := 0.0
		if state == STALK_BEHIND:
			lean = 0.2
		elif state == PICKPOCKET:
			var into := smoothstep(0.0, 0.3, state_time)
			lean = 0.15 * into
			_bend("Spine", Quaternion(Vector3.RIGHT, -0.7 * into))
			_bend("Shoulder_R", Quaternion(Vector3.RIGHT, -1.1 * into))
		elif state == FLEE and _caught and state_time < STAGGER_TIME:
			lean = -0.35 * sin(PI * state_time / STAGGER_TIME)
		model.rotation.x = lean
		# The other look has its sack on the bones, where it can't swell by itself.
		if sack != relic:
			sack.scale = Vector3.ONE * (1.0 + 0.06 * sin(9.0 * state_time))


## Lies in wait, cries out so that its partner comes too, and charges with a cleaver.
class Raider extends Prowler:
	enum { AMBUSH_WAIT = 40, WAR_CRY_RALLY, RUSH, TELEGRAPH, SLASH_ATTACK, PROWL_BACK }

	const MAX_HP := 2
	const SIGHT := 11.5
	const SIGHT_WEAK := 14.0            ## it smells a tired or wounded wizard
	const RALLY := 14.0
	const CRY_TIME := 0.6
	const RUSH_SPEED := 3.9
	const LOSE := 20.0
	const ROAM := 26.0                  ## from its nest
	const TELEGRAPH_TIME := 0.50        ## with STRIKE_AT, 0.62 s from the first warning to the blow
	const STRIKE_AT := 0.12             ## into the slash, when the cleaver comes down
	const SLASH_TIME := 0.3
	const RECOVERY_TIME := 0.7
	const REACH := 1.5
	const LUNGE_SPEED := 5.0
	const ARM_LENGTH := 0.75            ## no lunge ends closer than this
	const CALM_TIME := 4.0              ## after giving up, before it looks for trouble again
	const DAMAGE := 14.0
	const SCALE := 1.12

	var hp := MAX_HP
	var flank := 0.0                    ## the side it weaves to when it doesn't come alone
	var swings := 0
	var rally_fn := Callable()          ## (raider)

	var _struck := false


	func _init() -> void:
		super()
		archetype = "aggressive"
		build = SCALE
		hit_height *= SCALE
		respawn_time = 18.0
		swing_damage = DAMAGE


	func is_hunting() -> bool:
		return state >= WAR_CRY_RALLY and state <= SLASH_ATTACK


	func is_winding_up() -> bool:
		return state == TELEGRAPH or (state == SLASH_ATTACK and not _struck)


	func _break_off() -> void:
		_enter(RUSH)


	func go_home() -> void:
		hp = MAX_HP
		flank = 0.0
		super()


	func take_hit(damage := 1) -> void:
		hp -= damage
		_flinch()
		say_fn.call("hit", self)
		if hp <= 0:
			_enter(STARTLED_DROP)
		elif not is_hunting():
			_enter(WAR_CRY_RALLY)


	## Someone else cried out. No time for a cry of its own.
	func join_rush(side: float) -> void:
		if state == AMBUSH_WAIT or state == PROWL_BACK:
			flank = side
			_enter(RUSH)


	func _begin() -> void:
		_enter(AMBUSH_WAIT)


	func _prowl(dt: float, way: Vector2) -> void:
		var gap := way.length()
		match state:
			AMBUSH_WAIT:
				if _is_roused(gap):
					_enter(WAR_CRY_RALLY)
			WAR_CRY_RALLY:
				_look(way)
				if state_time >= CRY_TIME - 1e-4:
					_enter(RUSH)
			RUSH:
				if gap <= REACH and is_level():
					_enter(TELEGRAPH)
				elif gap > LOSE or at().distance_to(home) > ROAM or _stuck > STUCK_TIME:
					flank = 0.0
					_enter(PROWL_BACK)
				else:
					# Two of them weave apart and close in from both sides.
					var weave := flank * 0.45 * cos(3.0 * state_time) * smoothstep(2.0, 5.0, gap)
					_run(dt, way.normalized().rotated(weave), RUSH_SPEED)
			TELEGRAPH:
				_look(way)
				if state_time >= TELEGRAPH_TIME - 1e-4:
					swings += 1
					_struck = false
					_enter(SLASH_ATTACK)
			SLASH_ATTACK:
				_slash(dt, way)
			PROWL_BACK:
				if state_time > CALM_TIME and _is_roused(gap):
					_enter(WAR_CRY_RALLY)
				else:
					_go_back(dt)


	func _is_roused(gap: float) -> bool:
		return gap <= (SIGHT_WEAK if quarry.is_vulnerable else SIGHT) and is_level()


	func _slash(dt: float, way: Vector2) -> void:
		var player := at() + way
		var gap := way.length()
		if not _struck:
			if gap > ARM_LENGTH and dt > 0.0:
				_run(dt, way / gap, minf(LUNGE_SPEED, (gap - ARM_LENGTH) / dt))
			if state_time >= STRIKE_AT - 1e-4:
				_struck = true
				if at().distance_to(player) <= REACH and is_level():
					strike_fn.call(self)
		elif state_time >= SLASH_TIME + RECOVERY_TIME - 1e-4:
			_enter(TELEGRAPH if gap <= REACH else RUSH)


	func _enter(next: int) -> void:
		super(next)
		if next == WAR_CRY_RALLY:
			say_fn.call("war_cry", self)
			alert_fn.call("war_cry", "A war cry! Raiders are upon you.", self)
			rally_fn.call(self)
		elif next == SLASH_ATTACK:
			say_fn.call("rush_slash", self)


	func _clip() -> StringName:
		return &"Idle" if state in [WAR_CRY_RALLY, TELEGRAPH, SLASH_ATTACK] else super()


	func _pose() -> void:
		super()
		var lean := 0.0
		var raise := 0.0                ## how far up and back the cleaver arm goes
		match state:
			WAR_CRY_RALLY:
				var up := smoothstep(0.0, 0.2, state_time)
				lean = -0.2 * up
				raise = 2.5 * up
				_bend("Shoulder_L", Quaternion(Vector3.RIGHT, -2.2 * up))
			RUSH:
				lean = 0.2
				raise = 0.7
			TELEGRAPH:
				var up := smoothstep(0.0, 0.7, state_time / TELEGRAPH_TIME)
				lean = -0.22 * up
				raise = lerpf(0.7, 2.6, up)
			SLASH_ATTACK:
				var down := smoothstep(0.0, STRIKE_AT, state_time)
				lean = lerpf(-0.22, 0.38, down) * (1.0 - smoothstep(SLASH_TIME, SLASH_TIME + 0.3, state_time))
				raise = lerpf(2.6, 0.15, down)
		model.rotation.x = lean
		_bend("Shoulder_R", Quaternion(Vector3.RIGHT, -raise))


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
## something solid is within r. `expanded_world` peoples all eight pockets and tells the goblins
## apart. Without it there are the first four creatures only.
func setup(ground_fn: Callable, walkable_fn: Callable, blocked_fn: Callable, expanded_world := false) -> void:
	_ground = ground_fn
	_walkable = walkable_fn
	_blocked = blocked_fn
	var bones := _read_model(SKELETON_MODEL)
	var bark := _read_model(GOBLIN_MODEL)
	if bones != null:
		_post_guards(bones, PATROLS + OUTER_PATROLS if expanded_world else PATROLS)
	if bark != null:
		_post_goblins(bark, expanded_world)
	set_reveal(reveal)
	set_art_version(art_v2)


## `player_facing` points where the wizard looks. Without `backpack_pos` a thief reaches for the
## wizard's middle. `player_vulnerable` is for one who is tired or hurt: raiders notice sooner.
func step(dt: float, player_pos: Vector3, player_facing := Vector3.FORWARD, backpack_pos := Vector3.ZERO,
		player_vulnerable := false) -> void:
	var player := Vector2(player_pos.x, player_pos.z)
	var facing := Vector2(player_facing.x, player_facing.z)
	_quarry.pos = player_pos
	if facing.length() > 1e-3:
		_quarry.facing = facing.normalized()
	_quarry.pack = backpack_pos if backpack_pos != Vector3.ZERO else player_pos + Vector3.UP * 0.9
	_quarry.is_vulnerable = player_vulnerable
	for creature in creatures:
		if creature.awake:
			creature.step(dt, player)
			_wake_or_sleep(creature)


## Only the creatures of these pockets are about. The rest are hidden, and start over at
## their posts when their pocket comes back. A thief on the run with loot is about anywhere.
func set_active_regions(active_ids: Array) -> void:
	for creature in creatures:
		creature.wanted = active_ids.any(func(id: Variant) -> bool: return String(id) == creature.region)
		_wake_or_sleep(creature)


## Whether a bolt here strikes a creature. The one it strikes takes the hit.
func check_bolt_hit(world_pos: Vector3, damage := 1) -> bool:
	for creature in creatures:
		if creature.is_touching(world_pos):
			creature.take_hit(damage)
			return true
	return false


## Slows whoever is awake within `radius` to a crawl for `duration` seconds. Answers how many.
func apply_snare(center: Vector3, radius: float, duration: float) -> int:
	var caught := _find_within(center, radius)
	for creature in caught:
		creature.snared = maxf(creature.snared, duration)
		if creature.flash <= 0.0:
			creature.body.material_overlay = _snare_ink
	return caught.size()


## Hits everyone within `radius` and throws them outward, as far as `push_dist` or the next wall.
## A thief lets go of the loot. Answers how many were hit.
func apply_nova(center: Vector3, radius: float, damage: int, push_dist: float) -> int:
	var struck := _find_within(center, radius)
	for creature in struck:
		var way := creature.at() - Vector2(center.x, center.z)
		if way.length() < 1e-3:
			way = -Vector2(sin(creature.yaw), cos(creature.yaw))
		creature.take_blow(damage, way.normalized() * push_dist)
	return struck.size()


## One blow at one creature, as get_melee_targets() names it in `ref`. `knockback_vec` is how far
## it is pushed. What a thief carried comes back through on_loot_recovered_fn, not from here.
func apply_melee_hit(creature_ref: Variant, damage: int, knockback_vec: Vector3) -> Dictionary:
	if not is_instance_valid(creature_ref) or not creature_ref is Creature or not creature_ref.is_hittable():
		return {"hit": false, "defeated": false, "interrupted": false, "loot_recovered": false, "pos": Vector3.ZERO}
	var creature: Creature = creature_ref
	var had_loot := creature is Thief and not (creature as Thief).stolen_item.is_empty()
	var interrupted := creature.take_blow(damage, Vector2(knockback_vec.x, knockback_vec.z))
	return {"hit": true, "defeated": not creature.is_hittable(), "interrupted": interrupted,
		"loot_recovered": had_loot, "pos": creature.position}


## Everyone awake, as CozyMelee.evaluate_targets() takes them. `pos` is at the feet.
func get_melee_targets() -> Array[Dictionary]:
	var targets: Array[Dictionary] = []
	for creature in creatures:
		if creature.awake:
			targets.append({"ref": creature, "pos": creature.position, "radius": creature.hit_r,
				"hittable": creature.is_hittable()})
	return targets


## True puts the goblins in their sculpted models, false back in the first ones. Nothing else
## about them changes. The models are read when they are first asked for.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	if use_v2 and goblins.any(func(goblin: Goblin) -> bool: return goblin.refined == null):
		_refine_goblins()
	for goblin in goblins:
		goblin.wear(goblin.refined if use_v2 else goblin.plain)


## The same question as check_bolt_hit() without the hit, for aiming.
func is_creature_at(world_pos: Vector3) -> bool:
	return creatures.any(func(creature: Creature) -> bool: return creature.is_touching(world_pos))


## Bone and bark cool toward phosphor. Flames, eyes and relics stay.
func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for skin in _skins:
		skin.albedo_color = _skins[skin] * Color.WHITE.lerp(BODY_REVEALED, reveal)
		# Skulls keep their own glow for the eyes.
		if skin.emission_texture == null:
			skin.emission_energy_multiplier = 0.13 * reveal


## Whatever a thief still carries is gone.
func reset() -> void:
	for creature in creatures:
		creature.go_home()
		_wake_or_sleep(creature)


## Thieves on the run with something from the satchel.
func get_active_thief_count() -> int:
	return goblins.filter(func(goblin: Goblin) -> bool: return goblin is Thief and not goblin.stolen_item.is_empty()).size()


func get_archetype_counts() -> Dictionary:
	var counts := {"scavenger": 0, "thief": 0, "aggressive": 0}
	for goblin in goblins:
		counts[goblin.archetype] += 1
	return counts


## Whether something within `dist` is after the wizard: a skeleton on the chase, a raider or a
## stalking thief.
func has_hostile_nearby(pos: Vector3, dist := 12.0) -> bool:
	return creatures.any(func(creature: Creature) -> bool:
		return creature.awake and creature.is_hunting() and creature.position.distance_to(pos) <= dist)


func get_stats() -> Dictionary:
	var stats := {"count": creatures.size(), "skeletons": guards.size(), "goblins": goblins.size(), "awake": 0,
		"hunting": 0, "collapsed": 0, "fleeing": 0, "glints": 0, "reveal": reveal,
		"archetypes": get_archetype_counts(), "carrying": get_active_thief_count(),
		"snared": 0, "art_version": "B" if art_v2 else "A"}
	for creature in creatures:
		stats.awake += int(creature.awake)
		stats.hunting += int(creature.is_hunting())
		stats.snared += int(creature.snared > 0.0)
	for guard in guards:
		stats.collapsed += int(guard.state == Guard.COLLAPSED)
	for goblin in goblins:
		stats.fleeing += int(goblin.state in [Goblin.SCURRY_FLEE, Thief.FLEE, Thief.FLEE_WITH_LOOT])
		for glint in goblin.glints:
			stats.glints += int(glint.visible)
	return stats


func _wake_or_sleep(creature: Creature) -> void:
	if creature.wanted == creature.awake or (creature.awake and creature.is_busy()):
		return
	creature.awake = creature.wanted
	creature.visible = creature.wanted
	creature.go_home()


func _find_within(center: Vector3, radius: float) -> Array[Creature]:
	return creatures.filter(func(creature: Creature) -> bool:
		return creature.is_hittable() and absf(creature.position.y - center.y) < SAME_LEVEL \
			and creature.at().distance_to(Vector2(center.x, center.z)) <= radius)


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

func _post_guards(model: Node3D, posts: Array[Dictionary]) -> void:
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
	for k in posts.size():
		var guard := Guard.new()
		guard.name = "Skeleton%d" % (k + 1)
		guard.region = posts[k].region
		guard.post = posts[k]
		guard.hit_r = 0.65
		guard.hit_height = 1.65
		_take_model(guard, model if k == 0 else model.duplicate(), "SkeletonBody", glare)
		# Eyes flare one skeleton at a time, so each has its own skull.
		guard.skull = _own(source.mesh.surface_get_material(skull_at))
		guard.skull_glow = guard.skull.emission_energy_multiplier
		guard.body.set_surface_override_material(skull_at, guard.skull)
		guards.append(guard)
		guard.go_home()


func _post_goblins(model: Node3D, expanded_world: bool) -> void:
	var source := model.find_child("GoblinBody", true, false) as MeshInstance3D
	for k in source.mesh.get_surface_count():
		source.set_surface_override_material(k, _own(source.mesh.surface_get_material(k)))
	_no_shadow(model, "GoblinGlow")
	_no_shadow(model, "GoblinRelic")
	var glare := _make_glare(FLASH_GOLD)
	var shape := BoxMesh.new()
	shape.size = Vector3.ONE * 0.095
	var nests := NESTS
	if expanded_world:
		nests = NESTS + OUTER_NESTS + THIEF_NESTS + RAIDER_NESTS
	for k in nests.size():
		var goblin := Goblin.new() if not expanded_world else _make_kind(nests[k])
		goblin.name = "Goblin%d" % (k + 1)
		goblin.region = nests[k].region
		goblin.nest = nests[k]
		goblin.body_r = 0.35
		goblin.hit_r = 0.55
		goblin.hit_height = 1.05 * goblin.build
		goblin.rng.seed = 144 + k
		goblin.alert_fn = _alert
		_take_model(goblin, model if k == 0 else model.duplicate(), "GoblinBody", glare)
		goblin.relic = goblin.model.find_child("GoblinRelic", true, false)
		for color in _glint_colors(goblin):
			var glint := Glint.new()
			glint.setup(shape, color)
			goblin.add_child(glint)
			goblin.glints.append(glint)
		goblins.append(goblin)
	# Only now that every model is copied may they start to differ.
	if expanded_world:
		_dress_kinds()
	for goblin in goblins:
		goblin.plain = _make_rig(goblin.model)
		if goblin is Thief:
			goblin.plain.sack = (goblin as Thief).sack
		goblin.go_home()


func _make_kind(nest: Dictionary) -> Goblin:
	if nest in THIEF_NESTS:
		var thief := Thief.new()
		thief.reach_fn = _reach
		thief.steal_fn = _steal
		thief.recover_fn = _recover
		thief.stash_fn = _stash
		return thief
	if nest in RAIDER_NESTS:
		var raider := Raider.new()
		raider.rally_fn = _rally
		return raider
	return Scavenger.new()


## A thief leaves the longest trail, so that it can be followed. Raiders leave none.
func _glint_colors(goblin: Goblin) -> Array[Color]:
	var colors: Array[Color] = [GLINT_AMBER, GLINT_LILAC, GLINT_AMBER]
	if goblin is Scavenger:
		colors.append_array(colors.duplicate())
	elif goblin is Thief:
		colors.clear()
		for i in 14:
			colors.append(LOOT_GOLD if i % 2 == 0 else LOOT_CYAN)
	elif goblin is Raider:
		colors.clear()
	return colors


## Gives every goblin its second model, hidden for now. Whoever has none keeps the first look.
func _refine_goblins() -> void:
	var models := {}
	for goblin in goblins:
		var kind := goblin.archetype
		if not models.has(kind):
			models[kind] = _read_model(REFINED_MODELS[kind])
			if models[kind] == null:
				continue
			var source := models[kind].find_child("GoblinBody", true, false) as MeshInstance3D
			for k in source.mesh.get_surface_count():
				var painted := source.mesh.surface_get_material(k) as StandardMaterial3D
				source.set_surface_override_material(k, _own(painted, painted.albedo_color))
			_no_shadow(models[kind], "GoblinGlow")
			_no_shadow(models[kind], "GoblinRelic")
		if models[kind] == null or goblin.refined != null:
			continue
		var model: Node3D = models[kind].duplicate()
		model.name = "ModelV2"
		model.visible = false
		goblin.add_child(model)
		goblin.refined = _make_rig(model)
		goblin.refined.sack = goblin.refined.relic
	for kind: String in models:
		if models[kind] != null:
			models[kind].free()
	set_reveal(reveal)


static func _make_rig(model: Node3D) -> Rig:
	var rig := Rig.new()
	rig.model = model
	rig.body = model.find_child("GoblinBody", true, false)
	rig.relic = model.find_child("GoblinRelic", true, false)
	rig.skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	rig.clips = model.find_children("*", "AnimationPlayer", true, false)[0]
	rig.clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	return rig


# Looks of the three kinds

func _dress_kinds() -> void:
	var matte := StandardMaterial3D.new()
	matte.vertex_color_use_as_albedo = true
	matte.vertex_color_is_srgb = true
	matte.roughness = 0.85
	matte.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	matte = _own(matte)
	var glow := StandardMaterial3D.new()
	glow.vertex_color_use_as_albedo = true
	glow.vertex_color_is_srgb = true
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var bark := {}
	var eyes := {}
	var props := _make_props(matte, glow)
	for goblin in goblins:
		var kind := goblin.archetype
		var look: Dictionary = LOOKS[kind]
		var stare := goblin.model.find_child("GoblinGlow", true, false) as MeshInstance3D
		if not bark.has(kind):
			var skins: Array[StandardMaterial3D] = []
			for k in goblin.body.mesh.get_surface_count():
				skins.append(_own(_wash(goblin.body.mesh.surface_get_material(k), look.wash), look.tint))
			bark[kind] = skins
			eyes[kind] = _make_eyes(look.eyes)
		for k in goblin.body.mesh.get_surface_count():
			goblin.body.set_surface_override_material(k, bark[kind][k])
		stare.material_override = eyes[kind]
		if goblin is Thief:
			_attach(goblin, "Pelvis", props.pouch, "Pouch")
			goblin.sack = _attach(goblin, "Spine", props.sack, "StolenSack")
		elif goblin is Raider:
			_attach(goblin, "Hand_R", props.cleaver, "Cleaver")
			_attach(goblin, "Head", props.scars, "WarPaint")
		else:
			_attach(goblin, "Spine", props.bundle, "Bundle")


## The same paint with less colour of its own, for a tint to show on.
static func _wash(source: StandardMaterial3D, keep: float) -> StandardMaterial3D:
	var skin := source.duplicate() as StandardMaterial3D
	var picture := source.albedo_texture.get_image()
	picture.clear_mipmaps()
	if picture.is_compressed():
		picture.decompress()
	picture.adjust_bcs(1.12, 1.05, keep)
	picture.generate_mipmaps()
	skin.albedo_texture = ImageTexture.create_from_image(picture)
	return skin


static func _make_eyes(color: Color) -> StandardMaterial3D:
	var eyes := StandardMaterial3D.new()
	eyes.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	eyes.albedo_color = color
	eyes.emission_enabled = true
	eyes.emission = color
	eyes.emission_energy_multiplier = 1.4
	return eyes


## Hangs a prop on a bone, where every pose carries it. Props are drawn where they sit on the
## model at rest.
func _attach(goblin: Goblin, bone: String, prop: Mesh, title: String) -> MeshInstance3D:
	var hook := BoneAttachment3D.new()
	hook.name = title + "Hook"
	hook.bone_name = bone
	goblin.skeleton.add_child(hook)
	var item := MeshInstance3D.new()
	item.name = title
	item.mesh = prop
	hook.add_child(item)
	return item


## Every prop once, for its kind to share. Each is drawn around the bone it hangs on.
static func _make_props(matte: Material, glow: Material) -> Dictionary:
	var props := {}

	# A canvas roll with a relic poking out of the top.
	var cloth := _begin_prop()
	_add(cloth, _ball(0.125, 0.21), _spot(Vector3(0.07, 0.17, -0.27)), CANVAS)
	_add(cloth, _ring(0.05, 0.075), _spot(Vector3(0.07, 0.27, -0.27)), LEATHER)
	_add(cloth, _ring(0.118, 0.138), _spot(Vector3(0.07, 0.17, -0.27), Vector3(0.0, 0.0, 1.2)), LEATHER)
	var shine := _begin_prop()
	_add(shine, _box(Vector3(0.05, 0.12, 0.05)), _spot(Vector3(0.07, 0.32, -0.27), Vector3(0.0, 0.7, 0.3)), GLINT_AMBER)
	props.bundle = _finish_prop(cloth, matte, shine, glow)

	# A belt with a brass buckle and a pouch on the hip.
	var belt := _begin_prop()
	_add(belt, _ring(0.14, 0.168), _spot(Vector3(0.0, 0.05, 0.0)), LEATHER)
	_add(belt, _box(Vector3(0.12, 0.13, 0.08)), _spot(Vector3(0.175, 0.0, 0.07), Vector3(0.0, 1.0, 0.0)), LEATHER.lightened(0.12))
	_add(belt, _box(Vector3(0.13, 0.05, 0.095)), _spot(Vector3(0.175, 0.05, 0.07), Vector3(0.0, 1.0, 0.0)), LEATHER)
	_add(belt, _ball(0.016, 0.032), _spot(Vector3(0.212, 0.025, 0.10)), BRASS)
	props.pouch = _finish_prop(belt, matte)

	# The loot, slung over the back and bright enough to follow through the trees.
	var loot := _begin_prop()
	_add(loot, _ball(0.18, 0.33), _spot(Vector3(0.0, 0.22, -0.32)), LOOT_GOLD)
	_add(loot, _ball(0.09, 0.12), _spot(Vector3(0.0, 0.42, -0.30)), LOOT_GOLD.lightened(0.35))
	_add(loot, _ring(0.05, 0.085), _spot(Vector3(0.0, 0.375, -0.31)), LOOT_CYAN)
	_add(loot, _ring(0.165, 0.19), _spot(Vector3(0.0, 0.22, -0.32), Vector3(0.0, 0.0, 0.5)), LOOT_CYAN)
	props.sack = _finish_prop(loot, glow)

	# A cleaver, jagged along the edge. The blade runs up and away from the hand.
	var tilt := Vector3(0.75, 0.0, 0.0)
	var iron := _begin_prop()
	_add(iron, _box(Vector3(0.034, 0.24, 0.034)), Transform3D(Basis.from_euler(tilt), Vector3.ZERO), LEATHER)
	_add(iron, _box(Vector3(0.05, 0.035, 0.11)), Transform3D(Basis.from_euler(tilt), Vector3.ZERO) * _spot(Vector3(0.0, 0.12, 0.01)), BRASS)
	var blade := Transform3D(Basis.from_euler(tilt), Vector3.ZERO)
	_add_blade(iron, blade, PackedVector2Array([Vector2(-0.03, 0.13), Vector2(0.06, 0.13), Vector2(0.11, 0.20), Vector2(0.085, 0.245),
			Vector2(0.14, 0.30), Vector2(0.105, 0.345), Vector2(0.155, 0.41), Vector2(0.10, 0.47), Vector2(0.04, 0.56), Vector2(-0.035, 0.45)]))
	props.cleaver = _finish_prop(iron, matte)

	# Three slashes of paint across the hood.
	var paint := _begin_prop()
	for i in 3:
		_add(paint, _box(Vector3(0.022, 0.13 - 0.02 * absi(i - 1), 0.02)),
				_spot(Vector3(-0.055 + 0.055 * i, 0.165, 0.185), Vector3(-0.75, 0.0, -0.35)), WAR_PAINT)
	props.scars = _finish_prop(paint, glow)
	return props


static func _spot(at: Vector3, turn := Vector3.ZERO) -> Transform3D:
	return Transform3D(Basis.from_euler(turn), at)


static func _ball(radius: float, tall: float) -> SphereMesh:
	var ball := SphereMesh.new()
	ball.radius = radius
	ball.height = tall
	ball.radial_segments = 12
	ball.rings = 6
	return ball


static func _ring(inner: float, outer: float) -> TorusMesh:
	var ring := TorusMesh.new()
	ring.inner_radius = inner
	ring.outer_radius = outer
	ring.rings = 16
	ring.ring_segments = 6
	return ring


static func _box(size: Vector3) -> BoxMesh:
	var box := BoxMesh.new()
	box.size = size
	return box


static func _begin_prop() -> SurfaceTool:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	return tool


static func _finish_prop(first: SurfaceTool, paint: Material, second: SurfaceTool = null, other: Material = null) -> ArrayMesh:
	first.set_material(paint)
	var mesh := first.commit()
	if second != null:
		second.set_material(other)
		second.commit(mesh)
	return mesh


static func _add(tool: SurfaceTool, shape: PrimitiveMesh, place: Transform3D, color: Color) -> void:
	var parts := shape.get_mesh_arrays()
	var spots: PackedVector3Array = parts[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = parts[Mesh.ARRAY_NORMAL]
	for i: int in parts[Mesh.ARRAY_INDEX]:
		tool.set_color(color)
		tool.set_normal(place.basis * normals[i])
		tool.add_vertex(place * spots[i])


## A flat blade. `outline` is (forward, up), with the edge in front, and thins toward the edge.
static func _add_blade(tool: SurfaceTool, place: Transform3D, outline: PackedVector2Array) -> void:
	var corners := Geometry2D.triangulate_polygon(outline)
	for side: float in [-1.0, 1.0]:
		var order := range(corners.size()) if side > 0.0 else range(corners.size() - 1, -1, -1)
		for i: int in order:
			var spot := outline[corners[i]]
			tool.set_color(IRON.lerp(EDGE, smoothstep(0.03, 0.12, spot.x)))
			tool.set_normal(place.basis * Vector3(side, 0.0, 0.25).normalized())
			tool.add_vertex(place * Vector3(side * lerpf(0.016, 0.003, smoothstep(-0.03, 0.12, spot.x)), spot.y, spot.x))


func _take_model(creature: Creature, model: Node3D, body_name: String, glare: StandardMaterial3D) -> void:
	creature.quarry = _quarry
	creature.model = model
	model.name = "Model"
	creature.add_child(model)
	add_child(creature)
	creature.body = model.find_child(body_name, true, false)
	creature.skeleton = model.find_children("*", "Skeleton3D", true, false)[0]
	creature.clips = model.find_children("*", "AnimationPlayer", true, false)[0]
	creature.clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	creature.glare = glare
	creature.snare_ink = _snare_ink
	creature.ground_fn = _ground
	creature.clear_fn = _is_clear
	creature.open_fn = _find_open
	creature.say_fn = _say
	creature.strike_fn = _strike
	creatures.append(creature)


func _say(event: String, creature: Creature) -> void:
	if on_sound_fn.is_valid():
		on_sound_fn.call(event, "skeleton" if creature is Guard else "goblin", creature.position)


func _strike(creature: Creature) -> void:
	if on_player_hit_fn.is_valid():
		on_player_hit_fn.call(creature.swing_damage, creature.position)


func _alert(kind: String, msg: String, goblin: Goblin) -> void:
	if on_alert_fn.is_valid():
		on_alert_fn.call(kind, msg, goblin.position)


func _reach(thief: Thief) -> void:
	if on_pickpocket_start_fn.is_valid():
		on_pickpocket_start_fn.call(thief.position)


## Nobody to ask means nothing to steal.
func _steal(thief: Thief) -> Dictionary:
	var item: Variant = on_pickpocket_steal_fn.call(thief) if on_pickpocket_steal_fn.is_valid() else null
	return item if item is Dictionary else {}


func _recover(thief: Thief, item: Dictionary) -> void:
	if on_loot_recovered_fn.is_valid():
		on_loot_recovered_fn.call(item, thief.position)


## Whether anyone took it in.
func _stash(thief: Thief, item: Dictionary) -> bool:
	if not on_loot_stashed_fn.is_valid():
		return false
	on_loot_stashed_fn.call(thief.region, item.duplicate(), thief.position)
	return true


## Every raider in earshot leaves its hiding place at once, on the other flank.
func _rally(caller: Raider) -> void:
	var side := 1.0
	for goblin in goblins:
		if goblin is Raider and goblin != caller and goblin.awake and goblin.at().distance_to(caller.at()) <= Raider.RALLY:
			(goblin as Raider).join_rush(-side)
			caller.flank = side
			side = -side


## A copy of a painted material that the reveal can reach.
func _own(source: StandardMaterial3D, tint := Color.WHITE) -> StandardMaterial3D:
	var skin := source.duplicate() as StandardMaterial3D
	if not skin.emission_enabled:
		skin.emission_enabled = true
		skin.emission = EMERALD
		skin.emission_energy_multiplier = 0.0
	_skins[skin] = tint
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
