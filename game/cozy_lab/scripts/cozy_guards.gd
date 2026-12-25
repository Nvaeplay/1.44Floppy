class_name CozyGuards
extends Node3D
## The Vigilant Wardens: five halberdiers who walk the Citadel and mind their own business.
##
## They are neutral. Lingering in the restricted vault earns a warning and nothing more.
## Only a blow that lands on a warden, or a theft that one of them witnesses, turns them, and
## then they stay turned until reset(). A turned warden hunts on its own floor and does not
## take the stairs. What the wizard did before counts too: set_reputation_state() opens the
## vault to the trusted and turns the wardens on whoever is wanted.
##
## Nothing here touches the player: sounds, blows and messages go out through the three
## callbacks, and each may be left empty. Keep this node at the origin.

enum State { NEUTRAL_PATROL, SUSPICIOUS_WARN, HOSTILE_CHASE, TELEGRAPH, ATTACK, DEFEATED }

const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Loader := preload("res://diorama/scripts/glb_loader.gd")

const REFINED_MODEL := "res://cozy_lab/assets/models_v2/oracle_warden_v2.glb"

const DAMAGE := 22
const HP := 3
const ELITE_HP := 4
const BODY_R := 0.35
const HIT_R := 0.45
const HIT_TALL := 1.85

const PATROL_SPEED := 1.1
const CHASE_SPEED := 2.6
const ELITE_SPEED := 2.8
const TURN := 7.0
const REST := 2.4                     ## at each stop of the round
const STEP_LENGTH := 0.8

const REACH := 2.0                    ## where a chase ends and the swing begins
const STRIKE_REACH := 2.3
const TELEGRAPH_TIME := 0.45
const ATTACK_TIME := 0.5
const RECOVERY_TIME := 0.7
const STRIKE_AT := 0.16               ## into the swing, when the blade comes down

const SIGHT := 16.0                   ## a turned warden gives chase within this
const ALARM := 14.0                   ## how far a cry carries between floors, and a theft is noticed
const WANTED_SIGHT := 12.0            ## a wanted wizard is known within this
const SAME_LEVEL := 1.3
const LINGER := 0.8                   ## in the vault, before the first warning
const WARN_AGAIN := 6.0
const RELAX := 1.2                    ## out of the vault, before walking on
const GREET := 2.6
const GREET_AGAIN := 40.0
const SNARE_DRAG := 0.15              ## how much of its speed a snared warden keeps
const SHOVE_SPEED := 12.0
const SHOVE_STRIDE := 0.16

const CELL := 0.5                     ## of the grid turned wardens find their way on
const GRID_AREA := Rect2(-44.0, -54.0, 88.0, 49.0)      ## in the citadel's own frame, like the grid
const LEVELS: Array[float] = [2.0, 9.0, 16.0]
const HALLWAYS: Array[Rect2] = [Castle.EAST_TUNNEL, Castle.POSTERN, Castle.BALCONY]    ## what each storey has beyond its rooms
const REPATH := 0.4

const CALM := Color(1.0, 0.72, 0.30)
const ELITE_CALM := Color(0.42, 0.90, 1.0)
const FURY := Color(1.0, 0.10, 0.08)
const EMERALD := Color(0.1, 1.0, 0.45)
const INDIGO := Color("37349a")
const GOLD := Color("e0aa3e")

const GREETINGS: Array[String] = ["Well met, traveler. The hall is open to you.",
	"Walk gently. The Oracles are at their work.", "Mind the candles, and leave the seals be."]
const WARNINGS: Array[String] = ["Halt. This vault is sealed by the Oracles. Step back behind the rope.",
	"Touch nothing here, traveler. I will not raise my blade unless you make me."]
const WELCOMES: Array[String] = ["Welcome back, friend of the Oracles. The vault stands open to you.",
	"The Oracles speak well of you. Go where you please.", "Good to see you, trusted one. All is quiet."]

var on_sound_fn := Callable()         ## (event, kind, pos): step, telegraph, attack, hit, collapse, guard_halt
var on_player_hit_fn := Callable()    ## (damage, from_pos)
var on_alert_fn := Callable()         ## (kind, title, text, pos): greet, warn, hostile, defeated


## One of a warden's two looks: everything that moves in it.
class Rig extends RefCounted:
	var root: Node3D
	var legs: Array[Node3D] = []      ## right, left
	var head: Node3D
	var arm: Node3D
	var halberd: Node3D
	var skin: Array[MeshInstance3D] = []


class Warden extends Node3D:
	var title := ""
	var elite := false
	var route: Array[Vector3] = []
	var max_hp := HP
	var hp := HP
	var state := State.NEUTRAL_PATROL
	var state_time := 0.0
	var angry := false
	var swings := 0
	var struck := false
	var goal := 0
	var rest := 0.0
	var watch_yaw := 0.0              ## where it looks while resting
	var yaw := 0.0
	var speed := 0.0
	var strode := 0.0
	var greeted := 0.0                ## until it greets again
	var flash := 0.0
	var path := PackedVector2Array()
	var path_to := Vector2.INF
	var path_age := 0.0
	var clock := 0.0
	var snared := 0.0                 ## seconds left
	var shoved := Vector2.ZERO        ## metres it has yet to be pushed

	var model: Node3D                 ## holds both looks
	var plain: Rig                    ## Version A
	var refined: Rig                  ## Version B, null until it is first asked for
	var worn: Rig                     ## the one to be seen
	var visor: StandardMaterial3D
	var seal: Node3D


	func at() -> Vector2:
		return Vector2(position.x, position.z)


	func calm_color() -> Color:
		return ELITE_CALM if elite else CALM


	func is_winding_up() -> bool:
		return state == State.TELEGRAPH or (state == State.ATTACK and not struck)


	func enter(next: State) -> void:
		state = next
		state_time = 0.0


	func turn(dt: float, way: Vector2) -> void:
		if way.length_squared() > 1e-6:
			yaw = lerp_angle(yaw, atan2(way.x, way.y), 1.0 - exp(-TURN * dt))
			rotation.y = yaw


	func forget_path() -> void:
		path = PackedVector2Array()
		path_to = Vector2.INF


var _castle: Castle
var _ground := Callable()
var _walkable := Callable()
var _blocked := Callable()
var _wardens: Array[Warden] = []
var _grids: Array[AStarGrid2D] = []
var _paints := {}
var _meshes := {}
var _hostile := false
var _linger := 0.0
var _away := 0.0
var _warn_wait := 0.0
var _warnings := 0
var _strikes := 0
var _thefts := 0
var _said := 0
var _wanted := false
var _welcome := false                 ## in the vault too
var _was_witnessed := false           ## the last theft
var _reveal := 0.0
var _revealed: Array[StandardMaterial3D] = [] ## what the reveal reaches
var _art_v2 := false


func _init() -> void:
	name = "CozyGuards"


## Stands the wardens at their posts. The castle answers for its own floors. The three
## callables answer for the land outside: `ground_fn(x, z) -> float`,
## `walkable_fn(x, z) -> bool` and `blocked_fn(x, z, r) -> bool`.
func setup(castle_node: Node3D, ground_fn: Callable, walkable_fn: Callable, blocked_fn: Callable) -> void:
	_castle = castle_node as Castle
	_ground = ground_fn
	_walkable = walkable_fn
	_blocked = blocked_fn
	for warden in _wardens:
		warden.free()
	_wardens.clear()
	_make_paints()
	_make_meshes()
	_make_grids()
	for beat in _castle.get_guard_beats():
		var warden := Warden.new()
		warden.name = (beat.id as String).to_pascal_case()
		warden.title = beat.name
		warden.elite = beat.elite
		warden.max_hp = ELITE_HP if beat.elite else HP
		warden.route.assign(beat.route)
		_dress(warden)
		add_child(warden)
		_wardens.append(warden)
	set_art_version(_art_v2)
	reset()


## Everyone whole, calm and back at their post. What set_reputation_state() said still holds.
func reset() -> void:
	_hostile = false
	_linger = 0.0
	_away = 0.0
	_warn_wait = 0.0
	_warnings = 0
	_strikes = 0
	_thefts = 0
	_was_witnessed = false
	for warden in _wardens:
		var post := warden.route[0]
		warden.hp = warden.max_hp
		warden.angry = false
		warden.swings = 0
		warden.struck = false
		warden.goal = 0
		warden.rest = REST
		warden.speed = 0.0
		warden.strode = 0.0
		warden.greeted = 0.0
		warden.flash = 0.0
		warden.clock = 0.0
		warden.snared = 0.0
		warden.shoved = Vector2.ZERO
		warden.forget_path()
		warden.position = Vector3(post.x, _ground_at(post.x, post.z, post.y), post.z)
		warden.watch_yaw = _look_out(post)
		warden.yaw = warden.watch_yaw
		warden.rotation.y = warden.yaw
		warden.seal.visible = false
		warden.enter(State.NEUTRAL_PATROL)
		_pose(warden, 1.0)


func step(dt: float, player_pos: Vector3, player_floor: int) -> void:
	if dt <= 0.0 or _wardens.is_empty():
		return
	_watch_vault(dt, player_pos, player_floor)
	for warden in _wardens:
		# The cutaway takes a floor's wardens with it.
		var level := _castle.current_floor_for(warden.position)
		warden.visible = level == 0 or _castle.is_part_shown("Floor%d" % level)
		warden.state_time += dt
		warden.clock += dt
		warden.greeted = maxf(0.0, warden.greeted - dt)
		warden.flash = maxf(0.0, warden.flash - dt * 5.0)
		warden.snared = maxf(0.0, warden.snared - dt)
		warden.speed = 0.0
		if warden.shoved != Vector2.ZERO:
			_slide(warden, dt)
			_pose(warden, 1.0 - exp(-14.0 * dt))
			continue
		var way := Vector2(player_pos.x, player_pos.z) - warden.at()
		var near := absf(player_pos.y - warden.position.y) < SAME_LEVEL
		if _wanted and level == player_floor and way.length() <= WANTED_SIGHT:
			_recognize(warden)
		match warden.state:
			State.NEUTRAL_PATROL:
				_patrol(warden, dt, way, near)
			State.SUSPICIOUS_WARN:
				warden.turn(dt, way)
				if _away > RELAX:
					warden.enter(State.NEUTRAL_PATROL)
			State.HOSTILE_CHASE:
				_chase(warden, dt, player_pos, way, near)
			State.TELEGRAPH:
				warden.turn(dt, way)
				if warden.state_time >= TELEGRAPH_TIME - 1e-4:
					warden.swings += 1
					warden.struck = false
					warden.enter(State.ATTACK)
					_say("attack", warden)
			State.ATTACK:
				_attack(warden, player_pos, way, near)
		_pose(warden, 1.0 - exp(-14.0 * dt))


## A bolt at `world_pos`. Hitting any warden turns it and every warden in earshot.
func check_bolt_hit(world_pos: Vector3, damage := 1) -> Dictionary:
	for warden in _wardens:
		var up := world_pos.y - warden.position.y
		if warden.state == State.DEFEATED or up < 0.0 or up > HIT_TALL \
				or warden.at().distance_to(Vector2(world_pos.x, world_pos.z)) > HIT_R:
			continue
		return _wound(warden, damage)
	return {"hit": false, "defeated": false, "provoked": false, "pos": world_pos}


## Slows every warden within `radius`, in the open and on the same level, to a crawl for
## `duration` seconds. Answers how many. It harms nobody, so nobody takes offence.
func apply_snare(center: Vector3, radius: float, duration: float) -> int:
	var caught := _find_within(center, radius)
	for warden in caught:
		warden.snared = maxf(warden.snared, duration)
	return caught.size()


## Hits the wardens a snare would reach and throws them outward, as far as `push_dist` or the
## next wall. As good as a bolt for turning them. Answers how many were hit.
func apply_nova(center: Vector3, radius: float, damage: int, push_dist: float) -> int:
	var struck := _find_within(center, radius)
	for warden in struck:
		var way := warden.at() - Vector2(center.x, center.z)
		if way.length() < 1e-3:
			way = -Vector2(sin(warden.yaw), cos(warden.yaw))
		_blow(warden, damage, way.normalized() * push_dist)
	return struck.size()


## One blow at one warden, as get_melee_targets() names it in `ref`. `knockback_vec` is how far
## it is pushed. Answers like check_bolt_hit(), and whether it broke off a swing.
func apply_melee_hit(guard_ref: Variant, damage: int, knockback_vec: Vector3) -> Dictionary:
	if not is_instance_valid(guard_ref) or not guard_ref is Warden or guard_ref.state == State.DEFEATED:
		return {"hit": false, "defeated": false, "provoked": false, "interrupted": false, "pos": Vector3.ZERO}
	return _blow(guard_ref, damage, Vector2(knockback_vec.x, knockback_vec.z))


## Every warden, as CozyMelee.evaluate_targets() takes them. `pos` is at the feet.
func get_melee_targets() -> Array[Dictionary]:
	var targets: Array[Dictionary] = []
	for warden in _wardens:
		targets.append({"ref": warden, "pos": warden.position, "radius": HIT_R, "hittable": warden.state != State.DEFEATED})
	return targets


## A protected chest or relic was taken at `pos`. Only a warden still standing on that floor
## within ALARM notices. Answers how many it roused, 0 if nobody saw.
func report_theft(pos: Vector3, floor_idx: int, item_label := "") -> int:
	_thefts += 1
	var witness := _find_witness(pos, floor_idx)
	_was_witnessed = witness != null
	if not witness:
		return 0
	var roused := _raise_alarm(pos, floor_idx)
	var what := item_label if not item_label.is_empty() else "a sealed relic"
	_tell("hostile", witness.title, "Thief! Put back %s!" % what, witness.position)
	return roused


func was_last_theft_witnessed() -> bool:
	return _was_witnessed


## Where the wizard stands with the Oracles. `vault_access` makes them welcome in the vault too.
## A `wanted` wizard is attacked on sight, which suspends that. Once they are pardoned, every
## warden still standing calms down.
func set_reputation_state(wanted: bool, vault_access: bool) -> void:
	var is_pardoned := _wanted and not wanted
	_wanted = wanted
	_welcome = vault_access and not wanted
	if not is_pardoned:
		return
	_hostile = false
	for warden in _wardens:
		if warden.angry and warden.state != State.DEFEATED:
			warden.angry = false
			warden.forget_path()
			warden.enter(State.NEUTRAL_PATROL)


func is_faction_hostile() -> bool:
	return _hostile


func has_hostile_nearby(pos: Vector3, dist := 14.0) -> bool:
	for warden in _wardens:
		if warden.angry and warden.state != State.DEFEATED and warden.position.distance_to(pos) <= dist:
			return true
	return false


## Takes up a fallen warden's vault seal within `reach`. True when there was one.
func collect_seal(pos: Vector3, reach := 1.5) -> bool:
	for warden in _wardens:
		if warden.seal.visible and warden.position.distance_to(pos) <= reach:
			warden.seal.visible = false
			return true
	return false


func set_reveal(amount: float) -> void:
	_reveal = clampf(amount, 0.0, 1.0)
	for paint in _revealed:
		paint.emission_energy_multiplier = _reveal * 0.22


## True puts the wardens in their sculpted model, false back in the armour built here. Nothing
## else about them changes. The model is read when it is first asked for.
func set_art_version(use_v2: bool) -> void:
	_art_v2 = use_v2
	if use_v2 and _wardens.any(func(warden: Warden) -> bool: return warden.refined == null):
		_refine_wardens()
	for warden in _wardens:
		_wear(warden, warden.refined if use_v2 else warden.plain)


func get_stats() -> Dictionary:
	var states: Array[String] = []
	var hp: Array[int] = []
	var spots: Array[Vector3] = []
	var names: Array[String] = []
	var swings := 0
	var angry := 0
	var fallen := 0
	var seals := 0
	var snared := 0
	for warden in _wardens:
		states.append(State.keys()[warden.state])
		hp.append(warden.hp)
		spots.append(warden.position)
		names.append(warden.title)
		swings += warden.swings
		angry += int(warden.angry and warden.state != State.DEFEATED)
		fallen += int(warden.state == State.DEFEATED)
		seals += int(warden.seal.visible)
		snared += int(warden.snared > 0.0)
	return {"guards": _wardens.size(), "names": names, "states": states, "hp": hp, "positions": spots,
		"hostile": angry, "defeated": fallen, "seals": seals, "faction_hostile": _hostile, "warnings": _warnings,
		"swings": swings, "strikes": _strikes, "thefts": _thefts, "triangles": _count_triangles(),
		"snared": snared, "wanted": _wanted, "welcome": _welcome, "art_version": "B" if _art_v2 else "A"}


# Behaviour

## How long the player has been inside the vault, and the warnings that brings. Someone welcome
## gets a greeting instead.
func _watch_vault(dt: float, player_pos: Vector3, player_floor: int) -> void:
	_warn_wait = maxf(0.0, _warn_wait - dt)
	if player_floor != 3 or not _castle.is_in_protected_zone(player_pos):
		_linger = 0.0
		_away += dt
		return
	if _welcome and not _hostile:
		_linger = 0.0
		_away += dt
		_greet_in_vault(player_pos)
		return
	_away = 0.0
	_linger += dt
	if _hostile or _wanted or _linger < LINGER:
		return
	var speaker: Warden = null
	for warden in _wardens:
		if warden.state not in [State.NEUTRAL_PATROL, State.SUSPICIOUS_WARN] \
				or absf(warden.position.y - player_pos.y) > SAME_LEVEL:
			continue
		if warden.state == State.NEUTRAL_PATROL:
			warden.enter(State.SUSPICIOUS_WARN)
		if not speaker or warden.position.distance_to(player_pos) < speaker.position.distance_to(player_pos):
			speaker = warden
	if speaker and _warn_wait <= 0.0:
		_warn_wait = WARN_AGAIN
		_say("guard_halt", speaker)
		_tell("warn", speaker.title, WARNINGS[_warnings % WARNINGS.size()], speaker.position)
		_warnings += 1


func _greet_in_vault(player_pos: Vector3) -> void:
	var speaker: Warden = null
	for warden in _wardens:
		if warden.state == State.NEUTRAL_PATROL and absf(warden.position.y - player_pos.y) < SAME_LEVEL \
				and (not speaker or warden.position.distance_to(player_pos) < speaker.position.distance_to(player_pos)):
			speaker = warden
	if speaker and speaker.greeted <= 0.0:
		_greet(speaker)


func _greet(warden: Warden) -> void:
	var lines := WELCOMES if _welcome else GREETINGS
	_said += 1
	warden.greeted = GREET_AGAIN
	_tell("greet", warden.title, lines[_said % lines.size()], warden.position)


func _patrol(warden: Warden, dt: float, way: Vector2, near: bool) -> void:
	# A turned order has no neutral wardens: whoever sees the wizard joins in.
	if _hostile and near and way.length() < SIGHT * 0.6:
		_turn_hostile(warden)
		return
	if near and way.length() < GREET:
		warden.turn(dt, way)
		if warden.greeted <= 0.0 and not _hostile:
			_greet(warden)
		warden.greeted = GREET_AGAIN
		return
	_walk_round(warden, dt)


func _walk_round(warden: Warden, dt: float) -> void:
	if warden.rest > 0.0:
		warden.rest -= dt
		warden.turn(dt, Vector2(sin(warden.watch_yaw), cos(warden.watch_yaw)))
		return
	var stop := warden.route[warden.goal]
	if _travel(warden, dt, Vector2(stop.x, stop.z), PATROL_SPEED):
		warden.rest = REST
		warden.watch_yaw = _look_out(stop)
		warden.goal = (warden.goal + 1) % warden.route.size()


func _chase(warden: Warden, dt: float, player_pos: Vector3, way: Vector2, near: bool) -> void:
	var gap := way.length()
	if not near or gap > SIGHT:
		warden.rest = minf(warden.rest, 0.4)
		_walk_round(warden, dt)
		return
	if gap <= REACH and _sees(warden, player_pos):
		warden.enter(State.TELEGRAPH)
		_say("telegraph", warden)
		return
	_travel(warden, dt, Vector2(player_pos.x, player_pos.z), ELITE_SPEED if warden.elite else CHASE_SPEED)


func _attack(warden: Warden, player_pos: Vector3, way: Vector2, near: bool) -> void:
	if not warden.struck and warden.state_time >= STRIKE_AT - 1e-4:
		warden.struck = true
		if near and way.length() <= STRIKE_REACH and _sees(warden, player_pos):
			_strikes += 1
			if on_player_hit_fn.is_valid():
				on_player_hit_fn.call(DAMAGE, warden.position)
	if warden.state_time >= ATTACK_TIME + RECOVERY_TIME - 1e-4:
		warden.enter(State.HOSTILE_CHASE)


## Knows a wanted face. The first to see it calls it out.
func _recognize(warden: Warden) -> void:
	if warden.angry or warden.state == State.DEFEATED:
		return
	_turn_hostile(warden)
	if not _hostile:
		_hostile = true
		_tell("hostile", warden.title, "You are wanted by the Oracles! Stand and answer for it!", warden.position)


func _wound(warden: Warden, damage: int) -> Dictionary:
	var provoked := not warden.angry
	warden.hp -= damage
	warden.flash = 1.0
	_say("hit", warden)
	if warden.hp <= 0:
		_defeat(warden)
	_raise_alarm(warden.position, _castle.current_floor_for(warden.position))
	if provoked:
		_tell("hostile", warden.title, "You would strike a Warden? To arms!", warden.position)
	return {"hit": true, "defeated": warden.state == State.DEFEATED, "provoked": provoked,
		"pos": warden.position + Vector3.UP * 1.1}


## A wound that also pushes and breaks a swing.
func _blow(warden: Warden, damage: int, push: Vector2) -> Dictionary:
	var interrupted := warden.is_winding_up()
	var result := _wound(warden, damage)
	result.interrupted = interrupted
	if warden.state != State.DEFEATED:
		warden.shoved = push
		warden.forget_path()
		if interrupted:
			warden.enter(State.HOSTILE_CHASE)
	return result


## Pushed along until the push is spent or something solid ends it.
func _slide(warden: Warden, dt: float) -> void:
	var way := warden.shoved.normalized()
	var left := warden.shoved.length()
	var budget := minf(SHOVE_SPEED * dt, left)
	while budget > 1e-5:
		var stride := minf(SHOVE_STRIDE, budget)
		var next := warden.at() + way * stride
		if _is_crowded(warden, next) or not _is_clear(warden.at(), next, warden.position.y):
			warden.shoved = Vector2.ZERO
			return
		warden.position = Vector3(next.x, _ground_at(next.x, next.y, warden.position.y), next.y)
		budget -= stride
		left -= stride
	warden.shoved = way * left if left > 1e-3 else Vector2.ZERO


## The wardens a spell at `center` reaches. It doesn't go through walls or floors.
func _find_within(center: Vector3, radius: float) -> Array[Warden]:
	return _wardens.filter(func(warden: Warden) -> bool:
		return warden.state != State.DEFEATED and absf(warden.position.y - center.y) < SAME_LEVEL \
			and warden.at().distance_to(Vector2(center.x, center.z)) <= radius and _sees(warden, center))


## Turns every warden on that floor or in earshot, and the whole order with them.
func _raise_alarm(pos: Vector3, floor_idx: int) -> int:
	_hostile = true
	var roused := 0
	for warden in _wardens:
		if warden.state == State.DEFEATED:
			continue
		if _castle.current_floor_for(warden.position) == floor_idx or warden.position.distance_to(pos) <= ALARM:
			_turn_hostile(warden)
			roused += 1
	return roused


func _turn_hostile(warden: Warden) -> void:
	if warden.angry:
		return
	warden.angry = true
	warden.forget_path()
	warden.enter(State.HOSTILE_CHASE)


func _defeat(warden: Warden) -> void:
	warden.angry = true
	warden.snared = 0.0
	warden.shoved = Vector2.ZERO
	warden.enter(State.DEFEATED)
	warden.seal.visible = true
	_say("collapse", warden)
	_tell("defeated", warden.title, "The Warden falls and drops a vault seal.", warden.position)


func _sees(warden: Warden, player_pos: Vector3) -> bool:
	var up := Vector3.UP * 1.0
	return _castle.solid_hit(warden.position + up, player_pos + up) >= 1.0


## The nearest warden who can have noticed something there.
func _find_witness(pos: Vector3, floor_idx: int) -> Warden:
	var best: Warden = null
	for warden in _wardens:
		if warden.state != State.DEFEATED and _castle.current_floor_for(warden.position) == floor_idx \
				and warden.position.distance_to(pos) <= ALARM and (not best or warden.position.distance_to(pos) < best.position.distance_to(pos)):
			best = warden
	return best


func _say(event: String, warden: Warden) -> void:
	if on_sound_fn.is_valid():
		on_sound_fn.call(event, "guard", warden.position)


func _tell(kind: String, title: String, text: String, pos: Vector3) -> void:
	if on_alert_fn.is_valid():
		on_alert_fn.call(kind, title, text, pos)


## Sentries face away from the middle of the castle, or down the hall they came by.
func _look_out(stop: Vector3) -> float:
	var dais := Castle.local_to_world(Castle.DAIS)
	var out := Vector2(stop.x - dais.x, stop.z - dais.z)
	return atan2(out.x, out.y) if out.length() > 0.5 else 0.0


# Finding the way

func _ground_at(x: float, z: float, ref_y: float) -> float:
	var y := _castle.height_at(x, z, ref_y)
	if is_nan(y):
		y = _ground.call(x, z)
	return y


func _is_open(x: float, z: float, ref_y: float) -> bool:
	if _castle.is_blocked_at(x, z, BODY_R, ref_y):
		return false
	if _castle.contains_xz(x, z):
		return _castle.is_walkable_at(x, z, ref_y)
	return _walkable.call(x, z) and not _blocked.call(x, z, BODY_R)


func _is_clear(from: Vector2, to: Vector2, ref_y: float) -> bool:
	var count := maxi(ceili(from.distance_to(to) / 0.15), 1)
	for i in range(1, count + 1):
		var spot := from.lerp(to, float(i) / count)
		if not _is_open(spot.x, spot.y, ref_y) or absf(_ground_at(spot.x, spot.y, ref_y) - ref_y) > 0.45:
			return false
	return true


## One flat grid per storey, square to the walls. The stairs, the ramp and the cavern are left out.
func _make_grids() -> void:
	_grids.clear()
	for storey in LEVELS.size():
		var level := LEVELS[storey]
		var grid := AStarGrid2D.new()
		grid.region = Rect2i(Vector2i.ZERO, Vector2i((GRID_AREA.size / CELL).ceil()))
		grid.cell_size = Vector2(CELL, CELL)
		grid.offset = GRID_AREA.position
		grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
		grid.update()
		grid.fill_solid_region(grid.region)
		for area: Rect2 in [Castle.FOOT, HALLWAYS[storey]]:
			var first := Vector2i(((area.position - GRID_AREA.position) / CELL).ceil())
			var last := Vector2i(((area.end - GRID_AREA.position) / CELL).floor())
			for j in range(first.y, mini(last.y + 1, grid.region.size.y)):
				for i in range(first.x, mini(last.x + 1, grid.region.size.x)):
					var spot := grid.get_point_position(Vector2i(i, j))
					var here := Castle.local_to_world(Vector3(spot.x, 0.0, spot.y))
					if _is_open(here.x, here.z, level) and absf(_ground_at(here.x, here.z, level) - level) <= 0.1:
						grid.set_point_solid(Vector2i(i, j), false)
		_grids.append(grid)


func _find_path(warden: Warden, to: Vector2) -> PackedVector2Array:
	var level := 0
	for i in LEVELS.size():
		if absf(warden.position.y - LEVELS[i]) < absf(warden.position.y - LEVELS[level]):
			level = i
	var grid := _grids[level]
	var start := Castle.world_to_local(warden.position)
	var end := Castle.world_to_local(Vector3(to.x, 0.0, to.y))
	var from := _open_cell(grid, Vector2(start.x, start.z))
	var goal := _open_cell(grid, Vector2(end.x, end.z))
	if from.x < 0 or goal.x < 0:
		return PackedVector2Array()
	var path := grid.get_point_path(from, goal, true)
	for i in path.size():
		var stop := Castle.local_to_world(Vector3(path[i].x, 0.0, path[i].y))
		path[i] = Vector2(stop.x, stop.z)
	return path


func _open_cell(grid: AStarGrid2D, spot: Vector2) -> Vector2i:
	var middle := Vector2i(((spot - GRID_AREA.position) / CELL).round())
	var best := Vector2i(-1, -1)
	var nearest := INF
	for j in range(-2, 3):
		for i in range(-2, 3):
			var cell := middle + Vector2i(i, j)
			if grid.is_in_boundsv(cell) and not grid.is_point_solid(cell):
				var off := grid.get_point_position(cell).distance_to(spot)
				if off < nearest:
					nearest = off
					best = cell
	return best


## Walks toward a spot, straight when it can. True once it is there.
func _travel(warden: Warden, dt: float, to: Vector2, pace: float) -> bool:
	var here := warden.at()
	if here.distance_to(to) < 0.08:
		return true
	warden.path_age += dt
	if warden.path_to == Vector2.INF or (warden.path_age > REPATH and warden.path_to.distance_to(to) > 0.3):
		warden.path_age = 0.0
		warden.path_to = to
		if _is_clear(here, to, warden.position.y):
			warden.path = PackedVector2Array([to])
		else:
			warden.path = _find_path(warden, to)
			# The first point is the cell it already stands in.
			if warden.path.size() > 1:
				warden.path.remove_at(0)
	while not warden.path.is_empty() and here.distance_to(warden.path[0]) < 0.08:
		warden.path.remove_at(0)
	if warden.path.is_empty():
		# As near as the grid goes. Look again from here.
		warden.forget_path()
		return here.distance_to(to) < CELL * 2.0
	if warden.snared > 0.0:
		pace *= SNARE_DRAG
	var way := warden.path[0] - here
	var far := minf(pace * dt, way.length())
	var next := here + way.normalized() * far
	if _is_crowded(warden, next) or not _is_open(next.x, next.y, warden.position.y):
		warden.turn(dt, way)
		if warden.path_age > REPATH:
			warden.forget_path()
		return false
	warden.position = Vector3(next.x, _ground_at(next.x, next.y, warden.position.y), next.y)
	warden.turn(dt, way)
	warden.speed = far / dt
	warden.strode += far
	if warden.strode >= STEP_LENGTH:
		warden.strode = 0.0
		_say("step", warden)
	return false


## Of two wardens in each other's way, the later one in the list waits.
func _is_crowded(warden: Warden, spot: Vector2) -> bool:
	for other in _wardens:
		if other == warden:
			return false
		if other.state != State.DEFEATED and absf(other.position.y - warden.position.y) < SAME_LEVEL \
				and other.at().distance_to(spot) < 0.75 and other.at().distance_to(spot) < other.at().distance_to(warden.at()):
			return true
	return false


# Looks

func _pose(warden: Warden, blend: float) -> void:
	var swing := sin(warden.clock * (3.2 + warden.speed * 2.4)) * clampf(warden.speed / 2.0, 0.0, 1.0) * 0.55
	var breath := sin(warden.clock * 1.6) * 0.012
	var lean := 0.0
	var arm := 0.0
	var pole := 0.0
	var fall := 0.0
	match warden.state:
		State.NEUTRAL_PATROL:
			arm = swing * 0.12
		State.SUSPICIOUS_WARN:
			# The halberd comes down across the way, blade out but not raised.
			arm = -0.35
			pole = 1.15
		State.HOSTILE_CHASE:
			arm = -0.25
			pole = 0.75
			lean = 0.12
		State.TELEGRAPH:
			var t := clampf(warden.state_time / TELEGRAPH_TIME, 0.0, 1.0)
			arm = lerpf(-0.4, -2.1, t)
			pole = lerpf(0.7, -0.35, t)
			lean = -0.16 * t
		State.ATTACK:
			var t := clampf(warden.state_time / STRIKE_AT, 0.0, 1.0)
			arm = lerpf(-2.1, -0.55, t)
			pole = lerpf(-0.35, 1.5, t)
			lean = lerpf(-0.16, 0.3, t)
		State.DEFEATED:
			arm = -0.9
			pole = 0.4
			fall = smoothstep(0.0, 0.55, warden.state_time)
	var rig := warden.worn
	rig.arm.rotation.x = lerpf(rig.arm.rotation.x, arm, blend)
	rig.halberd.rotation.x = lerpf(rig.halberd.rotation.x, pole, blend)
	warden.model.rotation.x = lerpf(lerpf(warden.model.rotation.x, lean, blend), -PI / 2.0, fall)
	warden.model.position.y = breath + absf(swing) * 0.05 + fall * 0.22
	rig.legs[0].rotation.x = swing
	rig.legs[1].rotation.x = -swing
	rig.head.rotation.y = 0.12 * sin(warden.clock * 0.6) if warden.speed <= 0.0 and not warden.angry else 0.0
	var glare := FURY if warden.angry else warden.calm_color()
	if warden.state == State.DEFEATED:
		glare *= 1.0 - fall
	warden.visor.albedo_color = warden.visor.albedo_color.lerp(Color(glare.r * 1.6, glare.g * 1.6, glare.b * 1.6), blend)
	var glaze: Material = _paints.hurt if warden.flash > 0.0 else _paints.snare if warden.snared > 0.0 else null
	for mesh in rig.skin:
		mesh.material_overlay = glaze
	if warden.seal.visible:
		warden.seal.rotation.y = warden.clock * 1.5


func _make_paints() -> void:
	if not _paints.is_empty():
		return
	var steel := StandardMaterial3D.new()
	steel.vertex_color_use_as_albedo = true
	steel.vertex_color_is_srgb = true
	steel.metallic = 0.35
	steel.roughness = 0.34
	steel.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	steel.specular_mode = BaseMaterial3D.SPECULAR_TOON
	steel.rim_enabled = true
	steel.rim = 0.5
	steel.emission_enabled = true
	steel.emission = EMERALD
	steel.emission_energy_multiplier = 0.0
	_paints.steel = steel
	_revealed.append(steel)
	var cloth := StandardMaterial3D.new()
	cloth.vertex_color_use_as_albedo = true
	cloth.vertex_color_is_srgb = true
	cloth.roughness = 0.9
	cloth.diffuse_mode = BaseMaterial3D.DIFFUSE_TOON
	cloth.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
	_paints.cloth = cloth
	var glow := StandardMaterial3D.new()
	glow.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.vertex_color_use_as_albedo = true
	glow.vertex_color_is_srgb = true
	_paints.glow = glow
	var hurt := StandardMaterial3D.new()
	hurt.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	hurt.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	hurt.albedo_color = Color(0.7, 0.6, 0.5)
	_paints.hurt = hurt
	var snare := hurt.duplicate() as StandardMaterial3D
	snare.albedo_color = Color(0.1, 0.45, 0.36)
	_paints.snare = snare


## Every part once, facing +Z, for all wardens to share.
func _make_meshes() -> void:
	if not _meshes.is_empty():
		return
	var silver := Color("c3ccdb")
	var dark := Color("6f7a92")
	var here := Transform3D.IDENTITY
	for elite: bool in [false, true]:
		var kind := "elite" if elite else "plain"
		var trim := GOLD if elite else silver.lightened(0.2)
		var steel := Castle.Batch.new()
		# Breastplate with a waist, a gorget and round pauldrons.
		steel.lathe(Transform3D(Basis.from_scale(Vector3(1.0, 1.0, 0.8)), Vector3.ZERO), [Vector2(0.20, 0.74), Vector2(0.185, 0.84),
				Vector2(0.25, 1.04), Vector2(0.255, 1.14), Vector2(0.19, 1.25), Vector2(0.10, 1.30)], 14, silver)
		steel.hoop(Transform3D(Basis.from_scale(Vector3(1.0, 1.0, 0.8)), Vector3(0.0, 1.25, 0.0)), 0.17, 0.028, 14, trim)
		for side: float in [-1.0, 1.0]:
			var shoulder := Vector3(0.28 * side, 1.18, 0.0)
			steel.ball(shoulder, 0.125 if elite else 0.11, silver, 10, 0.85)
			steel.hoop(Transform3D(Basis(Vector3.BACK, 0.35 * side), shoulder + Vector3.DOWN * 0.03), 0.115, 0.016, 12, GOLD)
			if elite:
				steel.lathe(Transform3D(Basis(Vector3.BACK, -0.6 * side), shoulder), [Vector2(0.05, 0.06), Vector2(0.0, 0.24)], 6, GOLD)
		# The left arm rests at the belt.
		steel.bar(Vector3(0.30, 1.14, 0.0), Vector3(0.33, 0.92, 0.04), 0.095, silver)
		steel.bar(Vector3(0.33, 0.92, 0.04), Vector3(0.24, 0.80, 0.20), 0.09, dark)
		steel.ball(Vector3(0.23, 0.80, 0.21), 0.055, dark, 8)
		steel.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.79, 0.165)), Vector3(0.10, 0.08, 0.03), GOLD)
		_meshes[kind + "_steel"] = steel.to_mesh()

		# Tabard front and back, gold hems and the astrolabe sigil.
		var cloth := Castle.Batch.new()
		var indigo := INDIGO if not elite else INDIGO.darkened(0.2)
		for face: float in [-1.0, 1.0]:
			cloth.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.98, 0.212 * face)), Vector3(0.27, 0.44, 0.02), indigo)
			var skirt := Transform3D(Basis(Vector3.RIGHT, -0.09 * face), Vector3(0.0, 0.57, 0.20 * face))
			cloth.box(skirt, Vector3(0.31, 0.42, 0.02), indigo)
			cloth.box(skirt * Transform3D(Basis.IDENTITY, Vector3(0.0, -0.2, 0.0)), Vector3(0.32, 0.035, 0.028), GOLD)
			for side: float in [-1.0, 1.0]:
				cloth.box(skirt * Transform3D(Basis.IDENTITY, Vector3(0.15 * side, 0.0, 0.0)), Vector3(0.025, 0.42, 0.028), GOLD)
				cloth.box(Transform3D(Basis.IDENTITY, Vector3(0.13 * side, 0.98, 0.214 * face)), Vector3(0.022, 0.44, 0.024), GOLD)
			var sigil := Transform3D(Basis(Vector3.RIGHT, PI / 2.0), Vector3(0.0, 1.02, 0.228 * face))
			cloth.hoop(sigil, 0.072, 0.010, 14, GOLD)
			cloth.box(Transform3D(Basis(Vector3.BACK, PI / 4.0), Vector3(0.0, 1.02, 0.226 * face)), Vector3(0.055, 0.055, 0.014), GOLD)
		cloth.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.78, 0.0)), Vector3(0.40, 0.055, 0.35), Color("5a3a22"))
		if elite:
			# Vault wardens wear a half cloak.
			cloth.quad(Vector3(0.24, 0.32, -0.34), Vector3(-0.24, 0.32, -0.34), Vector3(-0.2, 1.24, -0.2), Vector3(0.2, 1.24, -0.2), INDIGO.darkened(0.35))
			cloth.quad(Vector3(-0.24, 0.32, -0.34), Vector3(0.24, 0.32, -0.34), Vector3(0.2, 1.24, -0.2), Vector3(-0.2, 1.24, -0.2), INDIGO.darkened(0.45))
		_meshes[kind + "_cloth"] = cloth.to_mesh()

		# Crested helm, its visor slit on its own so that it can change colour.
		var helm := Castle.Batch.new()
		helm.lathe(here, [Vector2(0.10, -0.03), Vector2(0.145, 0.02), Vector2(0.15, 0.17), Vector2(0.115, 0.28), Vector2(0.0, 0.34)], 14, silver)
		helm.hoop(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.185, 0.0)), 0.148, 0.014, 14, trim)
		helm.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.10, 0.145)), Vector3(0.035, 0.18, 0.04), trim)
		_meshes[kind + "_helm"] = helm.to_mesh()
		var crest := Castle.Batch.new()
		var plume := Color("b3263e") if not elite else GOLD
		for i in 7:
			var a := lerpf(-0.75, 1.5, i / 6.0)
			crest.box(Transform3D(Basis(Vector3.RIGHT, -a), Vector3(0.0, 0.17 + 0.2 * cos(a), -0.2 * sin(a))),
					Vector3(0.045, 0.12 + (0.04 if elite else 0.0), 0.085), plume)
		_meshes[kind + "_crest"] = crest.to_mesh()

		var blade := Castle.Batch.new()
		var tall := 1.35
		blade.bar(Vector3(0.0, -0.85, 0.0), Vector3(0.0, tall, 0.0), 0.042, Color("5b3b25"))
		blade.lathe(Transform3D(Basis.IDENTITY, Vector3(0.0, -0.9, 0.0)), [Vector2(0.0, -0.05), Vector2(0.035, 0.05), Vector2(0.03, 0.12)], 7, GOLD)
		blade.lathe(Transform3D(Basis.IDENTITY, Vector3(0.0, tall - 0.3, 0.0)), [Vector2(0.034, 0.0), Vector2(0.034, 0.32)], 7, GOLD)
		blade.lathe(Transform3D(Basis.IDENTITY, Vector3(0.0, tall, 0.0)), [Vector2(0.04, 0.0), Vector2(0.05, 0.06), Vector2(0.0, 0.42)], 4, silver.lightened(0.35))
		# Axe blade in front, hook behind.
		for side: float in [-1.0, 1.0]:
			var a := Vector3(0.012 * side, tall - 0.24, 0.03)
			var b := Vector3(0.004 * side, tall - 0.34, 0.30)
			var c := Vector3(0.004 * side, tall + 0.14, 0.32)
			var d := Vector3(0.012 * side, tall - 0.02, 0.03)
			var e := Vector3(0.012 * side, tall - 0.04, -0.03)
			var f := Vector3(0.0, tall - 0.18, -0.24)
			var g := Vector3(0.012 * side, tall - 0.16, -0.03)
			if side > 0.0:
				blade.quad(b, a, d, c, silver.lightened(0.45))
				blade.quad(e, g, f, f, silver)
			else:
				blade.quad(a, b, c, d, silver.lightened(0.45))
				blade.quad(g, e, f, f, silver)
		_meshes[kind + "_halberd"] = blade.to_mesh()

	var sleeve := Castle.Batch.new()
	sleeve.bar(Vector3.ZERO, Vector3(-0.02, -0.22, 0.06), 0.095, silver)
	sleeve.bar(Vector3(-0.02, -0.22, 0.06), Vector3(0.0, -0.30, 0.26), 0.09, dark)
	sleeve.ball(Vector3(0.0, -0.30, 0.28), 0.058, dark, 8)
	_meshes.arm = sleeve.to_mesh()
	var leg := Castle.Batch.new()
	leg.lathe(here, [Vector2(0.075, -0.40), Vector2(0.095, -0.05), Vector2(0.085, 0.04)], 9, dark)
	leg.ball(Vector3(0.0, -0.38, 0.02), 0.085, silver, 8)
	leg.lathe(here, [Vector2(0.065, -0.70), Vector2(0.085, -0.50), Vector2(0.07, -0.38)], 9, silver)
	leg.box(Transform3D(Basis.IDENTITY, Vector3(0.0, -0.71, 0.05)), Vector3(0.12, 0.09, 0.25), dark)
	_meshes.leg = leg.to_mesh()
	var slit := Castle.Batch.new()
	slit.box(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.125, 0.128)), Vector3(0.20, 0.034, 0.05))
	_meshes.visor = slit.to_mesh()
	var seal := Castle.Batch.new()
	seal.lathe(Transform3D(Basis(Vector3.RIGHT, PI / 2.0), Vector3.ZERO), [Vector2(0.0, -0.025), Vector2(0.13, -0.02), Vector2(0.13, 0.02), Vector2(0.0, 0.025)], 12, GOLD)
	seal.box(Transform3D(Basis(Vector3.BACK, PI / 4.0), Vector3.ZERO), Vector3(0.09, 0.09, 0.07), Color("8a7bff"))
	_meshes.seal = seal.to_mesh()


func _dress(warden: Warden) -> void:
	var kind := "elite" if warden.elite else "plain"
	warden.visor = StandardMaterial3D.new()
	warden.visor.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	warden.visor.albedo_color = warden.calm_color()
	warden.model = _joint(warden, "Model", Vector3.ZERO)
	if warden.elite:
		warden.model.scale = Vector3.ONE * 1.08
	var rig := Rig.new()
	rig.root = _joint(warden.model, "VersionA", Vector3.ZERO)
	_skin(rig, rig.root, _meshes[kind + "_steel"], _paints.steel)
	_skin(rig, rig.root, _meshes[kind + "_cloth"], _paints.cloth)
	for side: float in [-1.0, 1.0]:
		var leg := _joint(rig.root, "Leg", Vector3(0.105 * side, 0.755, 0.0))
		_skin(rig, leg, _meshes.leg, _paints.steel)
		rig.legs.append(leg)
	rig.head = _joint(rig.root, "Head", Vector3(0.0, 1.31, 0.0))
	_skin(rig, rig.head, _meshes[kind + "_helm"], _paints.steel)
	_skin(rig, rig.head, _meshes[kind + "_crest"], _paints.cloth)
	var slit := _skin(rig, rig.head, _meshes.visor, warden.visor)
	slit.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	rig.arm = _joint(rig.root, "Arm", Vector3(-0.30, 1.16, 0.0))
	_skin(rig, rig.arm, _meshes.arm, _paints.steel)
	rig.halberd = _joint(rig.arm, "Halberd", Vector3(0.0, -0.30, 0.28))
	_skin(rig, rig.halberd, _meshes[kind + "_halberd"], _paints.steel)
	warden.plain = rig
	warden.worn = rig
	warden.seal = _joint(warden, "Seal", Vector3(0.0, 0.55, 0.5))
	var seal := MeshInstance3D.new()
	seal.mesh = _meshes.seal
	seal.material_override = _paints.glow
	seal.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	warden.seal.add_child(seal)


## Gives every warden the sculpted model, hidden for now. If it can't be read they keep the
## armour they have.
func _refine_wardens() -> void:
	var model := Loader.load_scene(REFINED_MODEL)
	if model == null:
		return
	# The parts lie side by side in the file. What moves together has to hang together.
	_hang(model, "VisorGlow", "Head")
	_hang(model, "Halberd", "ArmR")
	var copies := {}
	for mesh: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		for k in mesh.mesh.get_surface_count():
			var painted := mesh.mesh.surface_get_material(k) as StandardMaterial3D
			if painted.emission_enabled:
				continue
			if not copies.has(painted):
				var paint := painted.duplicate() as StandardMaterial3D
				paint.emission_enabled = true
				paint.emission = EMERALD
				copies[painted] = paint
				_revealed.append(paint)
			mesh.set_surface_override_material(k, copies[painted])
	for warden in _wardens:
		if warden.refined != null:
			continue
		var rig := Rig.new()
		rig.root = model.duplicate()
		rig.root.name = "VersionB"
		rig.root.visible = false
		warden.model.add_child(rig.root)
		rig.legs = [rig.root.find_child("LegR", true, false), rig.root.find_child("LegL", true, false)]
		rig.head = rig.root.find_child("Head", true, false)
		rig.arm = rig.root.find_child("ArmR", true, false)
		rig.halberd = rig.root.find_child("Halberd", true, false)
		rig.skin.assign(rig.root.find_children("*", "MeshInstance3D", true, false))
		var slit := rig.root.find_child("VisorGlow", true, false) as MeshInstance3D
		slit.material_override = warden.visor
		slit.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		warden.refined = rig
	model.free()
	set_reveal(_reveal)


## Moves a part under another without moving it in space. Both have the same parent.
static func _hang(model: Node3D, title: String, under: String) -> void:
	var part := model.find_child(title, true, false) as Node3D
	var holder := model.find_child(under, true, false) as Node3D
	var place := holder.transform.affine_inverse() * part.transform
	part.owner = null
	part.get_parent().remove_child(part)
	holder.add_child(part)
	part.transform = place


## Changes its look in the middle of whatever it is doing.
func _wear(warden: Warden, rig: Rig) -> void:
	var old := warden.worn
	if rig == null or rig == old:
		return
	rig.arm.rotation = old.arm.rotation
	rig.halberd.rotation = old.halberd.rotation
	for mesh in old.skin:
		mesh.material_overlay = null
	old.root.visible = false
	rig.root.visible = true
	warden.worn = rig
	_pose(warden, 0.0)


func _joint(parent: Node3D, title: String, at: Vector3) -> Node3D:
	var node := Node3D.new()
	node.name = title
	node.position = at
	parent.add_child(node, true)
	return node


func _skin(rig: Rig, parent: Node3D, mesh: Mesh, paint: Material) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = paint
	parent.add_child(node)
	rig.skin.append(node)
	return node


func _count_triangles() -> int:
	var count := 0
	for warden in _wardens:
		for node in warden.plain.skin:
			count += (node.mesh as ArrayMesh).surface_get_array_index_len(0) / 3
	return count
