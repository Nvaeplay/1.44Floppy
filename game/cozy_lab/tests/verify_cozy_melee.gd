extends SceneTree
## Headless check of the staff butt thrust: what it costs and how often it can be done, the
## weaker shove left without stamina, the pose through windup, lunge and recovery on the real
## wizard and the real first-person staff, whom it strikes, and its glow.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_melee.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const Melee := preload("res://cozy_lab/scripts/cozy_melee.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Creatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const WizardMesh := preload("res://diorama/scripts/wizard_mesh.gd")
const ProvinceEyes := preload("res://province/scripts/province_fp_rig.gd")

const TIME_LIMIT := 60.0
const TICK := 1.0 / 60.0
const FINE := 0.001
const HERE := Vector3(3.0, 5.0, -7.0)
const AHEAD := Vector3.FORWARD


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


## A target that tells everything itself.
class Dummy extends Node3D:
	var radius := 0.3
	var hittable := true


var watch := Watch.new()
var passed := 0
var failures := 0
var melee: Melee


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	melee = Melee.new()
	root.add_child(melee)
	melee.setup()
	await process_frame

	_check_numbers()
	_check_cost()
	_check_cooldown()
	_check_desperation()
	_check_aim()
	_check_phases()
	_check_pose()
	_check_staff_on_wizard()
	_check_first_person()
	_check_cone()
	_check_floors()
	_check_push()
	_check_targets()
	_check_streak()
	_check_impacts()
	_check_bare()
	_check_reset()

	# A frame with everything lit, so every material is really used.
	_thrust()
	melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0)])
	await process_frame
	await process_frame

	title("engine")
	print("  melee ", melee.get_stats())
	check(melee.get_stats().lights == 0, "no lights")
	melee.free()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\n%d checks passed" % passed)
	print("ALL OK" if failures == 0 else "%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


## A fresh thrust from HERE, straight ahead.
func _thrust(stamina := 100.0, exhausted := false) -> Dictionary:
	melee.reset()
	return melee.try_thrust(HERE, AHEAD, stamina, exhausted)


## Steps on to that many seconds into the thrust.
func _go_to(seconds: float) -> void:
	while melee._age < seconds - 1e-6:
		melee.step(minf(FINE, seconds - melee._age))


## A target `dist` metres from HERE, `degrees` to the left of straight ahead.
func _at(degrees: float, dist: float, radius := 0.0, up := 0.0, hittable := true) -> Dictionary:
	var pos := HERE + AHEAD.rotated(Vector3.UP, deg_to_rad(degrees)) * dist + Vector3.UP * up
	return {"ref": "%d deg %.2f m" % [degrees, dist], "pos": pos, "radius": radius, "hittable": hittable}


func _hits(target: Variant) -> bool:
	return melee.evaluate_targets(HERE, AHEAD, [target]).size() == 1


# Cost and pace

func _check_numbers() -> void:
	title("numbers")
	check(Melee.THRUST_DURATION == 0.28 and Melee.THRUST_COOLDOWN == 0.52, "0.28 s long, every 0.52 s")
	check(Melee.THRUST_STAMINA_COST == 10.0 and Melee.THRUST_DAMAGE == 1, "10 stamina for 1 damage")
	check(Melee.THRUST_RANGE == 2.25 and Melee.THRUST_HALF_ANGLE_DEG == 52.0 and Melee.THRUST_KNOCKBACK == 2.4,
		"2.25 m, 52 degrees to a side, pushes 2.4 m")
	near(Melee.WINDUP_PHASE * Melee.THRUST_DURATION, 0.08, 1e-6, "windup ends at 0.08 s")
	near(Melee.PEAK_PHASE * Melee.THRUST_DURATION, 0.18, 1e-6, "the staff is out at 0.18 s")
	check(Melee.LUNGE < Player.BODY_R, "the lunge stays within the wizard's own room")


func _check_cost() -> void:
	title("cost")
	var vitals := Vitals.new()
	vitals.mana = 0.0
	melee.reset()
	check(melee.can_thrust(vitals.stamina, vitals.exhausted), "with no mana it can be done")
	var hit := melee.try_thrust(HERE, AHEAD, vitals.stamina, vitals.exhausted)
	check(hit.started and hit.stamina_cost == 10.0, "  and is, for 10 stamina")
	check(vitals.mana == 0.0 and not hit.has("mana_cost"), "  and no mana")
	vitals.free()
	check(hit.damage == 1 and hit.range == 2.25 and is_equal_approx(hit.knockback, 2.4), "at full strength")
	check(hit.dir.is_equal_approx(AHEAD), "along the aim")
	check(hit.hit_center.is_equal_approx(HERE + AHEAD * 1.125 + Vector3.UP * 0.6), "centred on the reach, at the staff's height")
	check(_thrust(10.0).stamina_cost == 10.0, "exactly 10 stamina is enough")
	for key: String in ["started", "stamina_cost", "dir", "hit_center", "range", "damage", "knockback"]:
		check_quiet(hit.has(key), "missing " + key)


func _check_cooldown() -> void:
	title("cooldown")
	_thrust()
	near(melee.cooldown, 0.52, 1e-6, "starts at 0.52 s")
	check(not melee.can_thrust(100.0, false), "no second thrust at once")
	var again := melee.try_thrust(HERE, AHEAD, 100.0, false)
	check(not again.started and again.stamina_cost == 0.0 and again.damage == 0, "  and trying costs nothing")
	check(melee.get_stats().thrusts_total == 1, "  nor counts")
	check(not melee.can_thrust(0.0, true), "nor a desperate one")
	for i in 31:
		melee.step(TICK)
	check(not melee.can_thrust(100.0, false), "still not after 31 ticks")
	melee.step(TICK)
	check(melee.can_thrust(100.0, false), "but after 32")
	check(melee.try_thrust(HERE, AHEAD, 100.0, false).started and melee.get_stats().thrusts_total == 2, "  then it goes again")


func _check_desperation() -> void:
	title("desperation")
	for state: Array in [[0.0, false, "at 0 stamina"], [0.0, true, "at 0 and exhausted"], [9.9, false, "just short of 10"], [80.0, true, "exhausted with some back"]]:
		var shove := _thrust(state[0], state[1])
		check(shove.started and shove.stamina_cost == 0.0, "%s it shoves for free" % state[2])
		check(is_equal_approx(shove.knockback, 1.44) and shove.damage == 1, "  0.6 as hard, and still hurts")
	var struck := melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0)])
	near(struck[0].knockback_vec.length(), 1.44, 1e-4, "whoever it strikes is pushed that much less")
	_go_to(0.18)
	near(melee.get_body_lunge_offset(), 0.26 * 0.6, 1e-3, "and the lunge is shorter")
	near(_thrust().knockback, 2.4, 1e-4, "rested, it is at full strength again")
	melee.allow_desperation = false
	melee.reset()
	check(not melee.can_thrust(9.9, false) and not melee.can_thrust(80.0, true), "it can be forbidden")
	check(not melee.try_thrust(HERE, AHEAD, 0.0, true).started, "  and then does not start")
	check(melee.can_thrust(10.0, false), "  while a paid one does")
	melee.allow_desperation = true


func _check_aim() -> void:
	title("aim")
	melee.reset()
	var down := melee.try_thrust(HERE, Vector3(3.0, -4.0, 0.0), 100.0, false)
	check(down.started and down.dir.is_equal_approx(Vector3.RIGHT), "a slanting aim is levelled")
	for aim: Vector3 in [Vector3.ZERO, Vector3.DOWN, Vector3(NAN, 0.0, 1.0), Vector3(INF, 0.0, 0.0)]:
		melee.reset()
		var none := melee.try_thrust(HERE, aim, 100.0, false)
		check(not none.started and melee.cooldown == 0.0 and not melee.is_thrusting(), "aim %s starts nothing" % aim)
		check(melee.evaluate_targets(HERE, aim, [_at(0.0, 1.0)]).is_empty(), "  and strikes nobody")


# The pose

func _check_phases() -> void:
	title("phases")
	melee.reset()
	check(not melee.is_thrusting() and melee.get_thrust_phase() == 0.0, "at rest there is none")
	_thrust()
	check(melee.is_thrusting() and melee.get_thrust_phase() == 0.0, "it starts at 0")
	var last := 0.0
	var ticks := 0
	var rising := true
	while melee.is_thrusting() and ticks < 100:
		melee.step(TICK)
		ticks += 1
		if melee.is_thrusting():
			rising = rising and melee.get_thrust_phase() > last and melee.get_thrust_phase() <= 1.0
			last = melee.get_thrust_phase()
	check(rising and last > 0.9, "it only rises, up to %.2f" % last)
	check(ticks == 17, "and is over in 17 ticks (%d)" % ticks)
	check(melee.get_thrust_phase() == 0.0 and melee.cooldown > 0.0, "back at rest, still cooling down")
	_thrust()
	melee.step(10.0)
	check(not melee.is_thrusting() and melee.cooldown == 0.0, "one long hitch ends it cleanly")


func _check_pose() -> void:
	title("pose")
	_thrust()
	near(melee.get_body_lunge_offset(), 0.0, 1e-6, "the body starts in place")
	_go_to(0.08)
	near(melee.get_body_lunge_offset(), -0.08, 1e-3, "draws back 0.08 m")
	_go_to(0.13)
	check(melee.get_body_lunge_offset() > 0.15, "is mostly out halfway through the lunge, so it is sharp")
	_go_to(0.18)
	near(melee.get_body_lunge_offset(), 0.26, 1e-3, "reaches 0.26 m")
	near(melee.get_staff_butt_pitch_rad(), Melee.BUTT_PITCH, 1e-3, "with the staff turned all the way")
	_go_to(0.23)
	near(melee.get_body_lunge_offset(), 0.13, 5e-3, "is halfway back at 0.23 s")
	_go_to(0.279)
	check(absf(melee.get_body_lunge_offset()) < 1e-3 and absf(melee.get_staff_butt_pitch_rad()) < 1e-2, "and home by the end")
	_check_rest("after the last tick")
	_thrust()
	var jump := 0.0
	var turn := 0.0
	var slide := 0.0
	var body := 0.0
	var pitch := 0.0
	var pos := Vector3.ZERO
	for i in 300:
		melee.step(FINE)
		jump = maxf(jump, absf(melee.get_body_lunge_offset() - body))
		turn = maxf(turn, absf(melee.get_staff_butt_pitch_rad() - pitch))
		slide = maxf(slide, melee.get_fp_viewmodel_offset().pos.distance_to(pos))
		body = melee.get_body_lunge_offset()
		pitch = melee.get_staff_butt_pitch_rad()
		pos = melee.get_fp_viewmodel_offset().pos
	check(jump < 0.012 and turn < 0.03 and slide < 0.02, "nothing jumps on the way (%.4f m, %.3f rad, %.4f m a ms)" % [jump, turn, slide])


func _check_rest(when: String) -> void:
	melee.step(1.0)
	var eyes := melee.get_fp_viewmodel_offset()
	check(melee.get_body_lunge_offset() == 0.0 and melee.get_staff_butt_pitch_rad() == 0.0 and eyes.pos.is_zero_approx() and eyes.rot.is_zero_approx(),
		"body, staff and first person are all at zero " + when)


func _check_staff_on_wizard() -> void:
	title("on the wizard")
	var wizard := WizardMesh.new()
	var rest := wizard.skeleton.get_bone_global_rest(wizard.staff_bone)
	near(rest.origin.y, Melee.BUTT_HEIGHT, 0.02, "the grip is at the streak's height")
	# The model's right hand is at -X, which is +X to someone looking along -Z.
	near(-rest.origin.x, Melee.HAND_ASIDE, 0.05, "  and as far aside")
	_thrust()
	_go_to(0.18)
	var butt := rest.basis * Basis(Vector3.RIGHT, melee.get_staff_butt_pitch_rad()) * Vector3.DOWN
	check(butt.dot(Vector3.BACK) > 0.98, "the butt points where the model faces (%.3f)" % butt.dot(Vector3.BACK))
	check(butt.y < 0.0, "  and does not rise above level")
	wizard.free()


## On the real view model: the fist stays the pivot, the butt comes into view ahead of it and
## the end of the sleeve never does.
func _check_first_person() -> void:
	title("in first person")
	var eyes := ProvinceEyes.new()
	var hand: MeshInstance3D = eyes.staff.get_node("Hand")
	check(hand.mesh.get_aabb().grow(0.01).has_point(Melee.FP_GRIP), "it turns about the fist")
	var shaft := ProvinceEyes._spot(Vector2(0.938, 1.09), 0.536)
	var elbow := ProvinceEyes._spot(Vector2(1.06, 1.16), 0.48)
	_thrust()
	_go_to(0.08)
	var cocked := _fp_pose() * Melee.FP_GRIP
	check(cocked.z > Melee.FP_GRIP.z + 0.05, "the windup draws the fist to the eye")
	_go_to(0.18)
	var fist := _fp_pose() * Melee.FP_GRIP
	var butt := _fp_pose() * shaft
	check(fist.z < Melee.FP_GRIP.z - 0.14, "the lunge drives it %.2f m ahead" % (Melee.FP_GRIP.z - fist.z))
	check(butt.z < fist.z - 0.04, "with the butt before the fist")
	check(_on_screen(butt).x > 0.5 and _on_screen(butt).x < 1.0 and _on_screen(butt).y < 0.97, "in view, at %s" % _on_screen(butt))
	var lowest := INF
	var closest := -INF
	_thrust()
	while melee.is_thrusting():
		var pose := _fp_pose()
		lowest = minf(lowest, _on_screen(pose * elbow).y)
		closest = maxf(closest, (pose * eyes.crystal.position).z)
		melee.step(FINE)
	check(lowest > 1.0, "the elbow stays below the frame (%.3f)" % lowest)
	check(closest < -0.15, "the crystal stays before the eye (%.2f m)" % -closest)
	eyes.free()


func _fp_pose() -> Transform3D:
	var offset := melee.get_fp_viewmodel_offset()
	return Transform3D(Basis.from_euler(offset.rot), offset.pos)


## The place on the screen, as ProvinceEyes counts them.
func _on_screen(at: Vector3) -> Vector2:
	var half := tan(deg_to_rad(ProvinceEyes.FOV) * 0.5) * -at.z
	return Vector2(0.5 + at.x / (2.0 * half), 0.5 - at.y * ProvinceEyes.FRAME_ASPECT / (2.0 * half))


# Whom it strikes

func _check_cone() -> void:
	title("cone")
	melee.reset()
	check(_hits(_at(0.0, 1.0)) and _hits(_at(0.0, 2.2)), "strikes straight ahead, near and far")
	for side: float in [-1.0, 1.0]:
		check(_hits(_at(51.5 * side, 1.5)), "and %.1f degrees aside" % (51.5 * side))
		check(not _hits(_at(52.5 * side, 1.5)), "  but not a degree more")
		check(not _hits(_at(90.0 * side, 1.0)), "  nor right beside")
	check(not _hits(_at(180.0, 0.6)) and not _hits(_at(140.0, 1.5)), "never behind")
	check(not _hits(_at(0.0, 2.3)), "not out of reach")
	check(_hits(_at(0.0, 2.6, 0.4)) and not _hits(_at(0.0, 2.7, 0.4)), "a broad one is reached at its edge")
	check(_hits(_at(0.0, 0.0)), "one in the very same spot is struck")
	var wrong: Array[String] = []
	for turn in 24:
		var aim := AHEAD.rotated(Vector3.UP, TAU * turn / 24)
		for spoke in 72:
			for dist: float in [0.5, 1.4, 2.2, 2.4, 3.5]:
				var off := deg_to_rad(5.0 * spoke + 0.5)
				var target := {"ref": spoke, "pos": HERE + aim.rotated(Vector3.UP, off) * dist, "radius": 0.0, "hittable": true}
				var wanted := absf(wrapf(off, -PI, PI)) <= deg_to_rad(52.0) and dist <= 2.25
				if (melee.evaluate_targets(HERE, aim, [target]).size() == 1) != wanted:
					wrong.append("aim %d, spoke %d, %.1f m" % [turn, spoke, dist])
		melee.reset()
	check_none(wrong, "the same whichever way it is aimed, 8640 spots")
	check(melee.evaluate_targets(HERE, AHEAD, []).is_empty(), "nobody there, nobody struck")


func _check_floors() -> void:
	title("floors")
	melee.reset()
	for up: float in [-1.0, 1.0]:
		check(_hits(_at(0.0, 1.0, 0.4, 1.55 * up)), "strikes %.2f m up" % (1.55 * up))
		check(not _hits(_at(0.0, 1.0, 0.4, 1.65 * up)), "  but not %.2f" % (1.65 * up))
	near(melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0, 0.0, 1.5)])[0].dist, 1.0, 1e-4, "height does not count as distance")
	for story in range(2, Castle.FLOOR_Y.size()):
		var gap: float = Castle.FLOOR_Y[story] - Castle.FLOOR_Y[story - 1]
		check(not _hits(_at(0.0, 0.5, 0.6, gap)) and not _hits(_at(0.0, 0.5, 0.6, -gap)), "castle floors %d and %d, %.1f m apart, are safe from each other" % [story - 1, story, gap])


func _check_push() -> void:
	title("push")
	_thrust()
	var struck := melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 2.0), _at(40.0, 0.7, 0.3, 0.8), _at(-30.0, 1.4), _at(0.0, 9.0)])
	check(struck.size() == 3, "three of four are struck")
	check(struck.map(func(hit: Dictionary) -> int: return roundi(hit.dist * 10.0)) == [7, 14, 20], "nearest first")
	for hit in struck:
		var out := Vector3(hit.pos.x - HERE.x, 0.0, hit.pos.z - HERE.z).normalized()
		check(hit.knockback_vec.is_equal_approx(out * 2.4) and hit.damage == 1, "%s is pushed 2.4 m outward" % hit.ref)
	var on_top := melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 0.0)])
	check(on_top[0].knockback_vec.is_equal_approx(AHEAD * 2.4), "from the very same spot, straight ahead")
	check(melee.get_stats().hits_total == 4, "all are counted")


func _check_targets() -> void:
	title("targets")
	melee.reset()
	check(not _hits(_at(0.0, 1.0, 0.4, 0.0, false)), "what can't be hit isn't")
	check(_hits({"pos": HERE + AHEAD}), "only a place is needed")
	check(not _hits({"ref": 1}) and not _hits(null) and not _hits(7) and not _hits({"pos": Vector3(NAN, 0.0, 0.0)}), "without one there is no target")
	var dummy := Dummy.new()
	dummy.position = HERE + AHEAD * 2.5
	var struck := melee.evaluate_targets(HERE, AHEAD, [dummy])
	check(struck.size() == 1 and struck[0].ref == dummy, "a node is struck by its own radius, and is the ref")
	dummy.radius = 0.2
	check(not _hits(dummy), "  or missed by it")
	dummy.radius = 0.3
	dummy.hittable = false
	check(not _hits(dummy), "  or can't be hit")
	var creature := Creatures.Creature.new()
	creature.position = HERE + AHEAD * 2.8
	check(_hits(creature), "a creature of CozyCreatures is struck as it is, 0.6 m broad")
	creature.awake = false
	check(not _hits(creature), "  but not asleep")
	creature.free()
	var gone: Array = [dummy, _at(0.0, 1.0)]
	dummy.free()
	check(melee.evaluate_targets(HERE, AHEAD, gone).size() == 1, "a freed node is passed over")


# Looks

func _check_streak() -> void:
	title("streak")
	melee.reset()
	check(not melee.streak.visible, "unseen at rest")
	_thrust()
	check(melee.streak.visible, "seen as soon as it starts")
	_go_to(0.10)
	var early := _tip()
	_go_to(0.18)
	near(_tip(), 2.25, 0.01, "it shoots out to the full reach")
	check(early < 2.0, "  from %.2f m a moment before" % early)
	var forward := -melee.streak.basis.z.normalized()
	check(forward.is_equal_approx(AHEAD), "along the aim")
	near(melee.streak.position.y - HERE.y, 0.6, 1e-4, "at the staff's height")
	var full: float = melee.streak.material_override.albedo_color.a
	_go_to(0.25)
	check(full > 0.99 and melee.streak.material_override.albedo_color.a < 0.3, "it fades in the recovery")
	melee.follow(HERE + Vector3.RIGHT)
	near(melee.streak.position.x, HERE.x + 1.0, 1e-4, "it can follow the wizard")
	melee.step(1.0)
	check(not melee.streak.visible, "and is gone with the thrust")
	var wrong: Array[String] = []
	for turn in 16:
		var aim := AHEAD.rotated(Vector3.UP, TAU * turn / 16)
		melee.reset()
		melee.try_thrust(HERE, aim, 100.0, false)
		if not (-melee.streak.basis.z.normalized()).is_equal_approx(aim):
			wrong.append(str(aim))
	check_none(wrong, "whichever way that is")


## How far ahead the streak reaches.
func _tip() -> float:
	var box := melee.streak.transform * melee.streak.get_aabb()
	return HERE.z - box.position.z


func _check_impacts() -> void:
	title("impacts")
	# A new one, with no more rings than setup() builds.
	melee.free()
	melee = Melee.new()
	root.add_child(melee)
	melee.setup()
	var built: int = melee.get_stats().built
	check(built == Melee.IMPACTS, "%d are built ahead" % built)
	_hits(_at(0.0, 2.0, 0.4))
	check(melee.get_stats().active_impacts == 1, "one for whoever is struck")
	check(melee.impacts[0].position.is_equal_approx(HERE + AHEAD * 1.6 + Vector3.UP * 0.6), "  on the near side, at the staff's height")
	_hits(_at(180.0, 1.0))
	check(melee.get_stats().active_impacts == 1, "none for a miss")
	var small := melee.impacts[0].scale.x
	melee.step(0.15)
	check(melee.impacts[0].scale.x > small and melee.impacts[0].material_override.albedo_color.a < 1.0, "it widens and fades")
	melee.step(0.16)
	check(melee.get_stats().active_impacts == 0, "and is gone in 0.3 s")
	melee.spawn_impact_vfx(HERE)
	check(melee.impacts[0].visible and melee.impacts[0].position == HERE, "one can be set off anywhere")
	for i in 20:
		_thrust()
		melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0), _at(10.0, 1.2), _at(20.0, 1.4)])
		melee.step(0.6)
	check(melee.get_stats().built == built, "they are used again: still %d after 20 thrusts" % built)
	var crowd := range(built + 3).map(func(i: int) -> Dictionary: return _at(i, 1.0))
	check(melee.evaluate_targets(HERE, AHEAD, crowd).size() == built + 3 and melee.get_stats().active_impacts == built + 3, "a crowd gets one each")
	melee.setup()
	check(melee.find_children("ThrustStreak*", "", true, false).size() == 1, "a second setup() builds nothing twice")
	for node: MeshInstance3D in melee.find_children("*", "MeshInstance3D", true, false):
		check_quiet(node.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF, node.name + " casts a shadow")


func _check_bare() -> void:
	title("before setup()")
	var bare := Melee.new()
	check(bare.try_thrust(HERE, AHEAD, 100.0, false).started and bare.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0)]).size() == 1, "it works unseen")
	bare.spawn_impact_vfx(HERE)
	bare.step(TICK)
	bare.reset()
	check(bare.get_child_count() == 0, "  and builds nothing")
	bare.free()


func _check_reset() -> void:
	title("reset")
	_thrust(0.0, true)
	melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0)])
	melee.step(0.1)
	melee.reset()
	var stats := melee.get_stats()
	check(stats.thrusts_total == 0 and stats.hits_total == 0 and not stats.active and stats.cooldown == 0.0, "counts, thrust and cooldown are cleared")
	check(stats.active_impacts == 0 and not melee.streak.visible, "nothing glows")
	near(melee.evaluate_targets(HERE, AHEAD, [_at(0.0, 1.0)])[0].knockback_vec.length(), 2.4, 1e-4, "a desperate shove is forgotten")
	melee.reset()
	_check_rest("mid-thrust")


# Notes

func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, text: String) -> void:
	print("  ok  " if ok else "FAIL  ", text)
	passed += int(ok)
	failures += int(not ok)


func near(value: float, wanted: float, slack: float, text: String) -> void:
	check(absf(value - wanted) <= slack, text if absf(value - wanted) <= slack else "%s: %.4f, not %.4f" % [text, value, wanted])


## For checks made many times over: only a failure is worth a line.
func check_quiet(ok: bool, text: String) -> void:
	if not ok:
		check(false, text)


func check_none(wrong: Array[String], text: String) -> void:
	check(wrong.is_empty(), text)
	if not wrong.is_empty():
		print("        %d in all" % wrong.size())
	for line in wrong.slice(0, 15):
		print("        ", line)
