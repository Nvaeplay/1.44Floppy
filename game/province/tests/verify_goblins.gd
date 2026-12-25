extends SceneTree
## godot --headless --path game --script res://province/tests/verify_goblins.gd

const Data := preload("res://province/scripts/province_data.gd")
const Terrain := preload("res://province/scripts/province_terrain.gd")
const World := preload("res://province/scripts/province_world.gd")
const Player := preload("res://province/scripts/province_player.gd")
const Goblins := preload("res://province/scripts/province_goblins.gd")
const DT := 1.0 / 60.0
const FAR := Vector3(300, 0, 300)

class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


var watch := Watch.new()
var failed := 0
var world: World
var player: Player
var manager: Goblins


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(60.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var terrain := Terrain.new()
	world = World.new()
	player = Player.new()
	manager = Goblins.new()
	for node in [terrain, world, player, manager]:
		root.add_child(node)
	world.build(terrain)
	player.obstacle_fn = world.is_blocked
	player.deck_fn = world.deck_height_at
	player.setup(terrain, Data.WARPS[0].pos, Data.WARPS[0].yaw, Data.BRIDGES)
	manager.setup(world, player.ground_height)
	await process_frame
	check(manager.get_stats().count == 6 and manager.get_stats().awake == 6, "six awake scavengers")
	if manager.goblins.size() == 6:
		_posts()
		_calm()
		for g in manager.goblins:
			_escape(g)
		_pursuit()
		_blocked()
		_bolt()
		_streaming()
		_reveal()
		_cost()
	for node in [manager, player, world, terrain]:
		node.queue_free()
	await process_frame
	check(watch.lines.is_empty(), "0 engine errors or warnings (%d seen)" % watch.lines.size())
	for line in watch.lines.slice(0, 10):
		print(line)
	OS.remove_logger(watch)
	print("ALL OK" if failed == 0 else "%d FAILED" % failed)
	quit(mini(failed, 1))


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func _ticks(count: int, pos := FAR) -> void:
	for i in count:
		manager.step(DT, pos, player.is_walkable)


func _safe(spot: Vector3) -> bool:
	return not world.is_blocked(spot.x, spot.z) and player.is_walkable(spot.x, spot.z) \
		and not Terrain.is_in_deep_water(spot.x, spot.z) \
		and absf(spot.y - player.ground_height(spot.x, spot.z)) < 0.001


func _posts() -> void:
	check(manager.position == Vector3.ZERO and manager.find_children("*", "OmniLight3D", true, false).is_empty(),
		"origin manager, no lights")
	for g in manager.goblins:
		var glow := g.model.find_child("GoblinGlow", true, false) as MeshInstance3D
		var facing := Vector2(g.basis.z.x, g.basis.z.z)
		var ok: bool = _safe(g.position) and g.home == g.at() and g.home.distance_to(g.post.home) <= 3.5001
		ok = ok and facing.dot(g.home.direction_to(g.post.chest)) > 0.999
		ok = ok and g.skeleton.get_bone_count() == 13 and g.body != null and glow != null and g.relic != null
		ok = ok and glow.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF \
			and g.relic.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		ok = ok and g.clips.callback_mode_process == AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		for clip in ["Idle", "StumpCrouch", "Rummage", "ScurryFlee"]:
			ok = ok and g.clips.has_animation(clip)
		check(ok, "%s %s at %s grounded, facing chest, rig and shadows" % [g.name, g.post.poi, g.home])
	# Find a real solid near the glade, even before its chest is dressed.
	var blocked: Vector2 = manager.goblins[0].post.chest
	for i in range(1, 41):
		if world.is_blocked(blocked.x, blocked.y):
			break
		blocked = manager.goblins[0].home + Vector2.RIGHT * i * 0.25
	var open := manager._find_home(blocked)
	check(world.is_blocked(blocked.x, blocked.y) and open.is_finite() and open.distance_to(blocked) <= 3.5001 \
		and player.is_walkable(open.x, open.y) and open == manager._find_home(blocked), "deterministic blocked-post search")


func _calm() -> void:
	var g := manager.goblins[0]
	var ok: bool = g.state == Goblins.STUMP_CROUCH and not g.relic.visible
	var last := g.clips.current_animation_position
	_ticks(3)
	ok = ok and g.clips.current_animation_position == last
	_ticks(1)
	check(ok and g.clips.current_animation_position != last, "manual pose advances on tick four at 60 Hz")
	for cycle in 2:
		for state in [Goblins.STUMP_CROUCH, Goblins.RUMMAGE]:
			var crouch: bool = state == Goblins.STUMP_CROUCH
			var elapsed := g.state_time
			ok = ok and g.state == state and g.clips.assigned_animation == ("StumpCrouch" if crouch else "Rummage")
			while g.state == state and elapsed < 6.0:
				ok = ok and not g.relic.visible and g.at() == g.home
				_ticks(1, g.position + Vector3.RIGHT * 9.1)
				elapsed += DT
			ok = ok and elapsed >= (3.5 if crouch else 2.2) and elapsed <= (5.5 if crouch else 3.4) + DT
	check(ok and g.state == Goblins.STUMP_CROUCH, "two timed crouch / rummage cycles without relic")


func _escape(g: Goblins.Goblin) -> void:
	manager.reset()
	var dir: Vector2 = g.post.flee_dir.normalized()
	var wizard := g.position - Vector3(dir.x, 0, dir.y) * 4.0
	_ticks(1, wizard)
	var ok: bool = g.state == Goblins.SCURRY_FLEE and g.relic.visible and manager.get_stats().fleeing == 1
	var travel := 0.0
	var frames := 0
	var drops: Array[Vector2] = []
	while g.state == Goblins.SCURRY_FLEE and frames < 271:
		var before := g.at()
		_ticks(1, wizard)
		var stride := before.distance_to(g.at())
		travel += stride
		frames += 1
		ok = ok and _safe(g.position) and stride <= 3.8 * DT + 0.00003 and manager.get_stats().glints <= 3
		for mote in g.glints:
			if not mote.visible:
				continue
			var point := Vector2(mote.position.x, mote.position.z)
			if point in drops:
				continue
			ok = ok and point == g.at() and mote.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			ok = ok and mote.tint.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED
			for other in drops:
				ok = ok and other.distance_to(point) >= 2.0
			drops.append(point)
	var gap := g.at().distance_to(Vector2(wizard.x, wizard.z))
	ok = ok and g.state == Goblins.HIDING and not g.relic.visible and frames <= 270 and travel <= 16.005
	ok = ok and gap > 4.0 and (gap > 14.0 or travel > 15.99 or frames == 270) and drops.size() == 3
	check(ok, "%s safe flight %.2f m in %d ticks, %d spaced glints" % [g.name, travel, frames, drops.size()])
	var hiding := g.position
	_ticks(359)
	ok = g.position == hiding and g.state == Goblins.HIDING and g.model.visible
	_ticks(3, hiding + Vector3.RIGHT * 15.0)
	ok = ok and g.position == hiding and manager.get_stats().glints == 0
	for i in 720:
		var before := g.at()
		_ticks(1)
		ok = ok and _safe(g.position) and before.distance_to(g.at()) <= 0.025 and not g.relic.visible
		if g.state == Goblins.STUMP_CROUCH:
			break
	check(ok and g.at() == g.home and g.state == Goblins.STUMP_CROUCH, "%s waits six seconds and walks home" % g.name)


func _pursuit() -> void:
	manager.reset()
	var g := manager.goblins[2]
	for i in 332:
		if g.state == Goblins.RUMMAGE:
			break
		_ticks(1)
	var ok := g.state == Goblins.RUMMAGE and not g.relic.visible
	var offset := Vector3(2, 0, 2)
	_ticks(1, g.position + offset)
	ok = ok and g.state == Goblins.SCURRY_FLEE and g.relic.visible
	var distance := 0.0
	var frames := 0
	while g.state == Goblins.SCURRY_FLEE and frames < 270:
		var before := g.at()
		_ticks(1, g.position + offset)
		distance += before.distance_to(g.at())
		frames += 1
		ok = ok and _safe(g.position)
	check(ok and absf(distance - 16.0) < 0.005 and frames == 253 and g.state == Goblins.HIDING,
		"grab during rummage, sustained pursuit capped at 16 m at 3.8 m/s (%.3f m, %d ticks)" % [distance, frames])


func _blocked() -> void:
	manager.reset()
	var g := manager.goblins[0]
	var wizard := g.position + Vector3.RIGHT * 9.0
	_ticks(1, wizard)
	var ok: bool = g.state == Goblins.SCURRY_FLEE and g.relic.visible
	var closed := func(_x: float, _z: float) -> bool: return false
	for i in 270:
		manager.step(DT, wizard, closed)
		ok = ok and g.at() == g.home
	check(ok and g.state == Goblins.HIDING and manager.get_stats().glints == 0, "9 m grab, no exit, 4.5 s timeout")


func _bolt() -> void:
	manager.reset()
	var g := manager.goblins[0]
	var wizard := g.position + Vector3(4, 0, 2)
	_ticks(45, wizard)
	var p := g.position
	var clear := not manager.check_bolt_hit(p + Vector3.RIGHT * 0.56) and not manager.check_bolt_hit(p + Vector3.UP * 1.06)
	check(clear and not manager.check_bolt_hit(p - Vector3.UP * 0.01), "misses outside capsule")
	var hit := manager.check_bolt_hit(p + Vector3(0.55, 1.05, 0))
	check(hit and g.state == Goblins.STARTLED_DROP and not g.relic.visible and g.body.material_overlay != null \
		and manager.get_stats().glints == 3 and not manager.check_bolt_hit(p), "hit, flash, three-mote burst, no double hit")
	_ticks(9)
	var flash := g.body.material_overlay != null
	_ticks(1)
	check(flash and g.body.material_overlay == null, "flash ends at 0.16 seconds")
	_ticks(25)
	var recoil := g.model.scale.x < 0.1 and g.state == Goblins.STARTLED_DROP
	_ticks(1)
	check(recoil and g.state == Goblins.HIDING and not g.model.visible and not manager.check_bolt_hit(p),
		"burrows after 0.6 seconds and cannot be hit underground")
	_ticks(144)
	var alpha := g.glints[0].tint.albedo_color.a
	_ticks(180)
	check(absf(alpha - 0.5) < 0.001 and manager.get_stats().glints == 0, "half fade at three seconds and gone at six")
	_ticks(155)
	var hidden := not g.model.visible
	_ticks(1)
	check(hidden and g.state == Goblins.STUMP_CROUCH and g.model.visible and g.model.scale == Vector3.ONE \
		and g.at() == g.home and not g.relic.visible, "reappears whole at home after eight seconds")


func _streaming() -> void:
	var g := manager.goblins[0]
	_ticks(50, g.position + Vector3.RIGHT * 3.0)
	manager.update_streaming(FAR)
	var ok: bool = manager.get_stats().awake == 0 and manager.get_stats().glints == 0
	for other in manager.goblins:
		ok = ok and not other.visible and not manager.check_bolt_hit(other.position)
	manager.update_streaming(g.position)
	check(ok and g.awake and g.visible and g.at() == g.home and not g.relic.visible,
		"stream out clears trails and disables hits, stream in restores post")


func _reveal() -> void:
	var g := manager.goblins[0]
	var bark := g.body.get_active_material(0) as StandardMaterial3D
	var glow := g.model.find_child("GoblinGlow", true, false) as MeshInstance3D
	var eyes := glow.get_active_material(0) as StandardMaterial3D
	var amber := eyes.emission
	var base := bark.albedo_color
	manager.set_reveal(1.0)
	var ok: bool = manager.get_stats().reveal == 1.0 and bark.albedo_color.g > bark.albedo_color.r
	ok = ok and eyes.emission == amber and bark.emission_energy_multiplier > 0.0
	manager.set_reveal(0.0)
	check(ok and manager.get_stats().reveal == 0.0 and bark.albedo_color == base \
		and bark.emission_energy_multiplier == 0.0, "reveal tints bark, preserves amber eyes, restores original")


func _cost() -> void:
	var focus := Vector3(-160, 0, -48)
	manager.update_streaming(focus)
	var elapsed := 0
	for trial in 12:
		manager.reset()
		var g := manager.goblins[trial % 4]
		var wizard := g.position + Vector3(3, 0, 2)
		var start := Time.get_ticks_usec()
		for i in 180:
			manager.step(DT, wizard, player.is_walkable)
			manager.update_streaming(focus)
		elapsed += Time.get_ticks_usec() - start
	var average := elapsed / (12.0 * 180.0 * 1000.0)
	check(average < 0.35 and manager.get_stats().awake == 6, "step + streaming %.4f ms average, six awake" % average)
