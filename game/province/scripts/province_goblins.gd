extends Node3D
## West Bank scavengers. Keep this manager at the origin and step it before streaming.
## Each thief remembers its route through the roots so it can walk back to the chest.

const Terrain := preload("res://province/scripts/province_terrain.gd")
const World := preload("res://province/scripts/province_world.gd")
const Player := preload("res://province/scripts/province_player.gd")
const MODEL := "res://province/assets/models/root_goblin.glb"
const POSTS: Array[Dictionary] = [
	{"poi": "gnarled_jungle", "home": Vector2(-164.5, -165.5), "chest": Vector2(-163.6, -165.0), "flee_dir": Vector2(-0.85, -0.52)},
	{"poi": "gnarled_jungle", "home": Vector2(-184.0, -154.0), "chest": Vector2(-183.1, -153.5), "flee_dir": Vector2(-0.9, 0.43)},
	{"poi": "fallen_monolith", "home": Vector2(-224.0, -214.0), "chest": Vector2(-223.1, -213.6), "flee_dir": Vector2(-0.7, -0.71)},
	{"poi": "thornhold_camp", "home": Vector2(-122.0, -191.0), "chest": Vector2(-121.1, -191.4), "flee_dir": Vector2(-0.6, -0.8)},
	{"poi": "stilt_coven", "home": Vector2(-153.0, 173.0), "chest": Vector2(-152.1, 173.4), "flee_dir": Vector2(-0.85, 0.52)},
	{"poi": "crystal_quarry", "home": Vector2(-104.0, 18.0), "chest": Vector2(-103.1, 18.3), "flee_dir": Vector2(-0.8, 0.6)},
]

enum { STUMP_CROUCH, RUMMAGE, SCURRY_FLEE, HIDING, STARTLED_DROP }
const BODY_R := 0.35
const FLEE_SPEED := 3.8
const RETURN_SPEED := 1.45
const DODGES: Array[float] = [0.0, 0.45, -0.45, 0.9, -0.9, 1.2, -1.2, 1.55, -1.55, 1.8, -1.8, 2.2, -2.2]
const HIT_EPS := 0.00002  ## Vector3 rounding at the outer posts.
const POSE_FPS := 15.0
const FLASH_TIME := 0.16
const GLINT_LIFE := 6.0
const GLINT_COUNT := 3

var goblins: Array[Goblin] = []
var reveal := 0.0
var _world: World
var _walkable := Callable()
var _bark: Array[StandardMaterial3D] = []


## A fixed pool per goblin. A hit gathers the remaining trail into one last burst.
class Glint extends MeshInstance3D:
	var age := GLINT_LIFE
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
		if age >= GLINT_LIFE - 1e-5:
			visible = false
			return
		var arc := minf(age / 0.55, 1.0)
		var pulse := sin(9.0 * age)
		position = origin + kick * arc + Vector3.UP * (0.2 + 0.035 * pulse + kick.length() * sin(PI * arc))
		rotation = Vector3(PI / 4.0, age * 4.0, PI / 4.0)
		scale = Vector3.ONE * (1.0 + 0.18 * pulse)
		tint.albedo_color.a = 1.0 - smoothstep(0.0, GLINT_LIFE, age)


class Goblin extends Node3D:
	var post: Dictionary
	var home: Vector2
	var awake := true
	var state := STUMP_CROUCH
	var state_time := 0.0
	var model: Node3D
	var body: MeshInstance3D
	var relic: MeshInstance3D
	var clips: AnimationPlayer
	var skeleton: Skeleton3D
	var glints: Array[Glint] = []
	var ground_fn: Callable
	var clear_fn: Callable
	var flash_material: StandardMaterial3D

	var _rng := RandomNumberGenerator.new()
	var _pose_clock := 0.0
	var _duration := 0.0
	var _route: Array[Vector2] = []
	var _distance := 0.0
	var _drops := 0
	var _side := 1.0
	var _returning := false
	var _burrowed := false

	func at() -> Vector2:
		return Vector2(position.x, position.z)

	func go_home() -> void:
		_route.clear()
		_returning = false
		_burrowed = false
		model.visible = true
		model.scale = Vector3.ONE
		model.position = Vector3.ZERO
		body.material_overlay = null
		for mote in glints:
			mote.visible = false
		_stand(home, post.chest - home)
		_enter(STUMP_CROUCH)

	func step(dt: float, player_pos: Vector3) -> void:
		for mote in glints:
			if mote.visible:
				mote.step(dt)
		state_time += dt
		_pose_clock += dt
		var away := at() - Vector2(player_pos.x, player_pos.z)
		match state:
			STUMP_CROUCH, RUMMAGE:
				if away.length() <= 9.0:
					_distance = 0.0
					_drops = 0
					_side = 1.0
					_enter(SCURRY_FLEE)
				elif state_time >= _duration:
					_enter(RUMMAGE if state == STUMP_CROUCH else STUMP_CROUCH)
			SCURRY_FLEE:
				if away.length() <= 14.0:
					_flee(minf(dt, 4.5 - (state_time - dt)), away)
				var gap := at().distance_to(Vector2(player_pos.x, player_pos.z))
				if gap > 14.0 or _distance >= 16.0 - 1e-4 or state_time >= 4.5 - 1e-4:
					_enter(HIDING)
			STARTLED_DROP:
				if state_time >= FLASH_TIME - 1e-5:
					body.material_overlay = null
				model.position.z = -0.15 * sin(PI * minf(1.0, state_time / 0.3))
				model.scale = Vector3.ONE * lerpf(1.0, 0.01, smoothstep(FLASH_TIME, 0.6, state_time))
				if state_time >= 0.6 - 1e-4:
					_burrowed = true
					model.visible = false
					_enter(HIDING)
			HIDING:
				if _burrowed:
					if state_time >= 8.0 - 1e-4:
						go_home()
				elif state_time >= 6.0 - 1e-4:
					_returning = away.length() > 15.0
					if _returning:
						_return_home(dt)
		if _pose_clock >= 1.0 / POSE_FPS - 1e-6 and not _burrowed:
			_pose_clock = maxf(0.0, _pose_clock - floorf((_pose_clock + 1e-6) * POSE_FPS) / POSE_FPS)
			_pose()

	func take_hit() -> void:
		if state == SCURRY_FLEE:
			for i in glints.size():
				glints[i].drop(position, Vector3.RIGHT.rotated(Vector3.UP, TAU * i / GLINT_COUNT) * 0.58)
		body.material_overlay = flash_material
		_returning = false
		_enter(STARTLED_DROP)

	func _enter(next: int) -> void:
		state = next
		state_time = 0.0
		_pose_clock = 0.0
		relic.visible = state == SCURRY_FLEE
		if state == STUMP_CROUCH:
			_duration = _rng.randf_range(3.5, 5.5)
		elif state == RUMMAGE:
			_duration = _rng.randf_range(2.2, 3.4)
		_pose()

	func _pose() -> void:
		var clip := &"StumpCrouch"
		var tempo := 1.0
		if state == RUMMAGE:
			clip = &"Rummage"
		elif state == SCURRY_FLEE or _returning:
			clip = &"ScurryFlee"
			if _returning:
				tempo = RETURN_SPEED / FLEE_SPEED
		elif state == STARTLED_DROP:
			clip = &"Idle"
		clips.assigned_animation = clip
		clips.seek(fposmod(state_time * tempo, clips.get_animation(clip).length), true, true)
		skeleton.force_update_all_bone_transforms()

	func _stand(spot: Vector2, direction: Vector2) -> void:
		position = Vector3(spot.x, ground_fn.call(spot.x, spot.y), spot.y)
		rotation.y = atan2(direction.x, direction.y)

	func _flee(dt: float, away: Vector2) -> void:
		var heading: Vector2 = away.normalized() + post.flee_dir * 0.2
		heading = heading.normalized()
		var budget := minf(FLEE_SPEED * dt, 16.0 - _distance)
		# Keep even a long frame from skipping a narrow obstacle.
		while budget > 1e-5:
			var stride := minf(0.16, budget)
			var moved := false
			for dodge in DODGES:
				var way := heading.rotated(dodge * _side)
				var spot := at() + way * stride
				if not clear_fn.call(spot):
					continue
				if dodge < 0.0:
					_side = -_side
				_distance += at().distance_to(spot)
				_route.append(at())
				_stand(spot, way)
				budget -= stride
				_drop_trail()
				moved = true
				break
			if not moved:
				return

	func _drop_trail() -> void:
		if _drops == GLINT_COUNT or _distance < 2.0:
			return
		for i in _drops:
			var other := glints[i].origin
			if at().distance_to(Vector2(other.x, other.z)) < 2.0:
				return
		glints[_drops].drop(position)
		_drops += 1

	func _return_home(dt: float) -> void:
		var budget := dt * RETURN_SPEED
		while budget > 1e-5 and not _route.is_empty():
			var goal := _route.back() as Vector2
			var spot := at().move_toward(goal, budget)
			if not clear_fn.call(spot):
				_returning = false
				return
			var way := spot - at()
			if way == Vector2.ZERO:
				return
			budget -= way.length()
			_stand(spot, way)
			if spot == goal:
				_route.pop_back()
		if _route.is_empty():
			go_home()


func _init() -> void:
	name = "ProvinceGoblins"


func setup(world: World, ground_fn: Callable) -> void:
	_world = world
	var player := ground_fn.get_object() as Player
	if player:
		_walkable = player.is_walkable
	var model := _read_model()
	if model == null:
		return
	var body := model.find_child("GoblinBody", true, false) as MeshInstance3D
	for i in body.mesh.get_surface_count():
		var bark := body.mesh.surface_get_material(i).duplicate() as StandardMaterial3D
		bark.emission_enabled = true
		bark.emission = Color("22b86b")
		body.set_surface_override_material(i, bark)
		_bark.append(bark)
	set_reveal(reveal)
	for part in ["GoblinGlow", "GoblinRelic"]:
		(model.find_child(part, true, false) as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var flash := StandardMaterial3D.new()
	flash.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	flash.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	flash.albedo_color = Color("fff2ba")
	var shape := BoxMesh.new()
	shape.size = Vector3.ONE * 0.095
	for k in POSTS.size():
		var home := _find_home(POSTS[k].home)
		if not home.is_finite():
			push_error("No clear ground near goblin post %d" % k)
			continue
		var g := Goblin.new()
		g.name = "Goblin%d" % (k + 1)
		g.post = POSTS[k]
		g.home = home
		g._rng.seed = 1440 + k
		g.ground_fn = ground_fn
		g.clear_fn = _is_clear
		g.flash_material = flash
		g.model = model.duplicate() if k < POSTS.size() - 1 else model
		g.model.name = "Model"
		g.add_child(g.model)
		add_child(g)
		g.body = g.model.find_child("GoblinBody", true, false)
		g.relic = g.model.find_child("GoblinRelic", true, false)
		g.skeleton = g.model.find_children("*", "Skeleton3D", true, false)[0]
		g.clips = g.model.find_children("*", "AnimationPlayer", true, false)[0]
		g.clips.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		for i in GLINT_COUNT:
			var mote := Glint.new()
			mote.setup(shape, Color("d394ff") if i == 1 else Color("ffcf58"))
			g.add_child(mote)
			g.glints.append(mote)
		g.go_home()
		goblins.append(g)
	if not model.get_parent():
		model.free()


func _find_home(home: Vector2) -> Vector2:
	if _is_clear(home):
		return home
	for ring in range(1, 15):
		var samples := 8 * ring
		for i in samples:
			var spot := home + Vector2.from_angle(TAU * i / samples) * (0.25 * ring)
			if _is_clear(spot):
				return spot
	return Vector2.INF


func _is_clear(spot: Vector2) -> bool:
	if _world.is_blocked(spot.x, spot.y, BODY_R):
		return false
	if _walkable.is_valid():
		return _walkable.call(spot.x, spot.y)
	return not Terrain.is_in_deep_water(spot.x, spot.y)


func step(dt: float, player_pos: Vector3, walkable_fn: Callable) -> void:
	_walkable = walkable_fn
	for g in goblins:
		if g.awake:
			g.step(dt, player_pos)


func update_streaming(focus_pos: Vector3) -> void:
	var near := Rect2i(Terrain.chunk_of(focus_pos), Vector2i.ONE).grow(World.STREAM_CHUNKS)
	for g in goblins:
		var on := near.has_point(Terrain.chunk_of(g.position))
		if on == g.awake:
			continue
		g.awake = on
		g.visible = on
		if not on:
			g.go_home()


func check_bolt_hit(world_pos: Vector3) -> bool:
	for g in goblins:
		if not g.awake or g.state == STARTLED_DROP or g._burrowed:
			continue
		if world_pos.y < g.position.y or world_pos.y > g.position.y + 1.05 + HIT_EPS:
			continue
		if g.at().distance_to(Vector2(world_pos.x, world_pos.z)) <= 0.55 + HIT_EPS:
			g.take_hit()
			return true
	return false


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for bark in _bark:
		bark.albedo_color = Color.WHITE.lerp(Color(0.77, 1.0, 0.87), reveal)
		bark.emission_energy_multiplier = 0.12 * reveal


func reset() -> void:
	for g in goblins:
		g.go_home()


func get_stats() -> Dictionary:
	var stats := {"count": goblins.size(), "awake": 0, "fleeing": 0, "glints": 0, "reveal": reveal}
	for g in goblins:
		if g.awake:
			stats.awake += 1
			if g.state == SCURRY_FLEE:
				stats.fleeing += 1
			for mote in g.glints:
				if mote.visible:
					stats.glints += 1
	return stats


static func _read_model() -> Node3D:
	var disk := ProjectSettings.globalize_path(MODEL)
	if FileAccess.file_exists(disk):
		var document := GLTFDocument.new()
		var state := GLTFState.new()
		if document.append_from_file(disk, state) == OK:
			return document.generate_scene(state, 24.0) as Node3D
	elif ResourceLoader.exists(MODEL):
		return (load(MODEL) as PackedScene).instantiate() as Node3D
	push_error("Cannot load model %s" % MODEL)
	return null
