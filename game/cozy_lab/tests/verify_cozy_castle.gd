extends SceneTree
## Headless check of Oracle's Bastion: that all three floors build and can be walked from the
## court to the battlement, that its walls stop what they should, that the cutaway opens the
## right floors, that its lore and treasure can be reached, and that the wardens stay calm
## until they are given a reason.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_castle.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. The land outside is a stand-in.

const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Guards := preload("res://cozy_lab/scripts/cozy_guards.gd")

const TIME_LIMIT := 180.0
const TICK := 1.0 / 60.0
const PACE := 0.08
const STEP_UP := 0.45
const BODY := 0.3
const WALK_SPEED := 3.2
const GRID := 0.25                     ## of the search for what can be reached

const COURT := Vector3(15.0, 2.0, -10.5)
const HALL: Array[Vector2] = [Vector2(15.0, -13.5), Vector2(15.0, -15.0)]
const TO_STAIR_1: Array[Vector2] = [Vector2(14.0, -15.0)]
const LIBRARY: Array[Vector2] = [Vector2(14.6, -15.0), Vector2(18.0, -15.4)]
const TO_SECRET: Array[Vector2] = [Vector2(20.6, -15.0), Vector2(22.4, -14.8), Vector2(24.4, -14.9), Vector2(25.6, -14.8)]
const FROM_SECRET: Array[Vector2] = [Vector2(24.4, -14.9), Vector2(22.4, -14.8), Vector2(20.6, -15.0), Vector2(18.0, -15.4)]
const TO_BRIDGE: Array[Vector2] = [Vector2(18.0, -20.0), Vector2(18.0, -27.0), Vector2(18.0, -33.5)]
const FROM_BRIDGE: Array[Vector2] = [Vector2(18.0, -27.0), Vector2(18.2, -24.8), Vector2(21.6, -25.0)]
const SANCTUM: Array[Vector2] = [Vector2(21.4, -25.0), Vector2(22.1, -23.0), Vector2(22.4, -19.4), Vector2(20.4, -17.6),
	Vector2(18.0, -17.6)]
const TO_BATTLEMENT: Array[Vector2] = [Vector2(16.2, -16.2), Vector2(12.2, -16.4), Vector2(12.2, -13.6), Vector2(14.0, -13.4)]
const TO_VAULT: Array[Vector2] = [Vector2(12.2, -13.6), Vector2(12.2, -16.4), Vector2(12.0, -20.6), Vector2(12.0, -23.2)]
const FROM_VAULT: Array[Vector2] = [Vector2(12.0, -20.6), Vector2(13.0, -16.0), Vector2(18.0, -17.4), Vector2(20.4, -17.6),
	Vector2(22.4, -19.4), Vector2(22.1, -23.0), Vector2(21.4, -25.0)]
const ACROSS_LIBRARY: Array[Vector2] = [Vector2(21.6, -25.0), Vector2(18.2, -24.8), Vector2(18.0, -15.4), Vector2(14.4, -15.0)]
const TO_BARRACKS: Array[Vector2] = [Vector2(14.2, -15.4), Vector2(14.0, -18.8), Vector2(11.0, -18.8), Vector2(11.0, -24.8)]
const EAST_ARCH: Array[Vector2] = [Vector2(14.0, -24.8), Vector2(18.0, -25.4), Vector2(18.0, -18.0), Vector2(29.5, -18.0)]
const POSTERN: Array[Vector2] = [Vector2(18.0, -18.0), Vector2(18.0, -29.15), Vector2(21.5, -29.15)]
const VISIT_HALL: Array[Vector2] = [Vector2(14.2, -15.4), Vector2(14.0, -18.8), Vector2(11.0, -18.8), Vector2(11.0, -24.8),
	Vector2(14.0, -24.8), Vector2(18.0, -25.4), Vector2(18.0, -19.0), Vector2(15.0, -16.0)]
const VISIT_LIBRARY: Array[Vector2] = [Vector2(18.0, -25.0), Vector2(14.15, -25.6), Vector2(14.15, -17.0)]

const LORE_TITLES: Array[String] = ["Charter of the Astral Oracles", "Oath of the Vigilant Wardens",
	"Codex of the 1.44 Megabyte Seal", "On Forbidden Spells & Outsiders", "The High Oracle's Warning",
	"Why the Hacker Seeks the Vault"]
const LORE_FLOORS: Array[int] = [1, 1, 2, 2, 3, 3]
const CHESTS := {
	"castle_f1_common": [1, "common", false],
	"castle_f2_library": [2, "rare", false],
	"castle_f2_secret": [2, "epic", false],
	"castle_f3_reliquary": [3, "epic", true],
	"castle_f3_astrolabe": [3, "legendary", true],
}


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


var watch := Watch.new()
var checks := 0
var failures := 0
var castle: Castle
var guards: Guards
var alerts: Array[Dictionary] = []
var hits: Array[int] = []
var sounds := {}
var guards_walk := false                ## the wardens live while the wizard walks


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	var began := Time.get_ticks_msec()
	castle = Castle.new()
	root.add_child(castle)
	castle.setup()
	note("castle built in %d ms" % (Time.get_ticks_msec() - began))
	began = Time.get_ticks_msec()
	guards = Guards.new()
	root.add_child(guards)
	guards.on_alert_fn = func(kind: String, heading: String, text: String, _pos: Vector3) -> void:
		alerts.append({"kind": kind, "title": heading, "text": text})
	guards.on_player_hit_fn = func(damage: int, _from: Vector3) -> void: hits.append(damage)
	guards.on_sound_fn = func(event: String, _kind: String, _pos: Vector3) -> void: sounds[event] = sounds.get(event, 0) + 1
	guards.setup(castle, terrain, func(_x: float, _z: float) -> bool: return true,
			func(_x: float, _z: float, _r: float) -> bool: return false)
	note("wardens posted in %d ms" % (Time.get_ticks_msec() - began))
	await physics_frame
	await physics_frame

	_check_build()
	_check_floors()
	_check_walk()
	_check_reach()
	_check_rounds()
	_check_walls()
	_check_cutaway()
	_check_lights()
	_check_lore()
	_check_treasure()
	_check_peace()
	_check_vault()
	_check_theft()
	_check_bolt()
	_check_pursuit()
	_check_stealth()
	_check_trusted()
	_check_wanted()
	_check_spells()
	_check_melee()
	_check_refined()

	guards.free()
	castle.free()
	await process_frame
	title("Engine")
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 10):
		note(line)
	print("\n%s   %d checks" % ["ALL OK" if failures == 0 else "%d FAILED" % failures, checks])
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


# The building

func _check_build() -> void:
	title("Building")
	var stats := castle.get_stats()
	note("%d triangles, %d books, %d meshes, %d solids, %d colliders, %d lamps" % [stats.triangles, stats.books,
			stats.meshes, stats.solids, stats.colliders, stats.lamps])
	note("wardens: %d triangles" % guards.get_stats().triangles)
	check(stats.triangles > 20000 and stats.triangles < 200000, "the castle is detailed, and under 200k triangles")
	check(stats.books > 1000, "the library is packed with books")
	for i in range(1, 4):
		check(castle.is_part_shown("Floor%d" % i), "floor %d stands" % i)
	var bounds := _bounds(castle)
	note("bounds %v to %v" % [bounds.position, bounds.end])
	if castle.get_art_version():
		check(bounds.end.y >= 19.5 and bounds.end.y <= 22.6, "the mountainside spire tops out near 22 m (%.2f)" % bounds.end.y)
		check(bounds.position.x > 4.0 and bounds.end.x < 31.5 and bounds.end.z < -8.5 and bounds.position.z > -34.0,
				"mountainside envelope stays on the spur")
	else:
		check(absf(bounds.end.y - 19.5) < 0.1, "the spire tops out at 19.5 m (%.2f)" % bounds.end.y)
		check(bounds.position.x > 6.9 and bounds.end.x < 29.1 and bounds.end.z < -10.8 and bounds.position.z > -33.8,
				"everything stays on the pad")
	var lights := castle.find_children("*", "Light3D", true, false).size() + guards.find_children("*", "Light3D", true, false).size()
	check(lights <= 4, "no more than 4 dynamic lights (%d)" % lights)
	var bad: Array[String] = []
	for node: MeshInstance3D in castle.find_children("*", "MeshInstance3D", true, false):
		if not node.mesh or node.mesh.get_surface_count() == 0 or not node.mesh.get_aabb().is_finite() \
				or not (node.material_override or node.mesh.surface_get_material(0)):
			bad.append(str(node.get_path()))
	check_none(bad, "every mesh has triangles, a paint and sane bounds")


func _check_floors() -> void:
	title("Heights")
	check(is_nan(castle.height_at(0.0, 0.0, 2.0)) and is_nan(castle.height_at(7.9, -20.0, 2.0)), "outside, the castle has no height")
	check(castle.contains_xz(18.0, -20.0) and castle.contains_xz(18.0, -31.0) and not castle.contains_xz(20.0, -31.0)
			and not castle.contains_xz(30.0, -20.0), "contains_xz covers the castle and the ramp, and no more")
	for i in range(1, 4):
		var y := Castle.FLOOR_Y[i]
		check(is_equal_approx(castle.height_at(18.0, -24.5, y), y), "floor %d is at %.1f" % [i, y])
		check(castle.current_floor_for(Vector3(18.0, y, -24.5)) == i, "and is known as floor %d" % i)
	check(castle.current_floor_for(COURT) == 0 and castle.current_floor_for(Vector3(18.0, 4.0, -31.0)) == 0, "the court and the ramp are outdoors")
	check(absf(castle.height_at(18.0, -28.01, 6.2) - 6.2) < 0.02 and absf(castle.height_at(18.0, -33.49, 3.0) - 3.0) < 0.02,
			"the ramp runs from 6.2 to 3.0")
	check(is_nan(castle.height_at(18.0, -29.2, 2.0)) and castle.is_walkable_at(18.0, -29.2, 2.0), "under the ramp the terrain carries the walker")
	check(castle.get_floor_label(0) == "" and castle.get_floor_label(1) == "Bastion · Ground Floor — Grand Hall & Barracks"
			and castle.get_floor_label(2) == "Bastion · 2nd Floor — Grand Arcane Library"
			and castle.get_floor_label(3) == "Bastion · 3rd Floor — Oracle Sanctum & Vault" and castle.get_floor_label(9) == "",
			"every floor has its label")


# Walking

func _check_walk() -> void:
	title("The long walk")
	var spot := COURT
	spot = _walk("court to the grand hall", spot, HALL, 1)
	spot = _walk("up the south-west spiral", spot, TO_STAIR_1 + _spiral(0, true), 2)
	spot = _walk("into the library", spot, LIBRARY, 2)
	spot = _walk("through the false shelf into the hidden vault", spot, TO_SECRET, 2)
	check(Castle.SECRET.has_point(Vector2(spot.x, spot.z)), "that is inside the hidden vault")
	spot = _walk("back out of the hidden vault", spot, FROM_SECRET, 2)
	spot = _walk("over the skybridge and down the ramp", spot, TO_BRIDGE, 0)
	check(absf(spot.y - 3.0) < 0.02, "the ramp lands at 3.0")
	spot = _walk("back up the ramp", spot, FROM_BRIDGE, 2)
	spot = _walk("up the north-east spiral", spot, _spiral(1, true), 3)
	spot = _walk("around the orb", spot, SANCTUM, 3)
	spot = _walk("out onto the battlement", spot, TO_BATTLEMENT, 3)
	check(Castle.BALCONY.has_point(Vector2(spot.x, spot.z)), "that is the south-west overlook")
	spot = _walk("into the restricted vault", spot, TO_VAULT, 3)
	check(castle.is_in_protected_zone(spot), "the vault knows it is entered")
	spot = _walk("back to the stair", spot, FROM_VAULT, 3)
	spot = _walk("down the north-east spiral", spot, _spiral(1, false), 2)
	spot = _walk("across the library", spot, ACROSS_LIBRARY, 2)
	spot = _walk("down the south-west spiral", spot, _spiral(0, false), 1)
	spot = _walk("into the barracks", spot, TO_BARRACKS, 1)
	spot = _walk("back through the hall and out by the east arch", spot, EAST_ARCH, 0)
	spot = _walk("back and out by the postern, clear of the ramp", spot, POSTERN, 0)
	check(absf(spot.y - terrain(spot.x, spot.z)) < 0.01, "and stands on the terrain")


## Walks from point to point in short steps, and holds every step to the rules.
func _walk(what: String, from: Vector3, way: Array[Vector2], ends_on: int) -> Vector3:
	var spot := from
	var steps := 0
	var steepest := 0.0
	var wrong: Array[String] = []
	for goal in way:
		var start := Vector2(spot.x, spot.z)
		var count := maxi(ceili(start.distance_to(goal) / PACE), 1)
		for i in range(1, count + 1):
			var next := start.lerp(goal, float(i) / count)
			var y := ground(next.x, next.y, spot.y)
			steps += 1
			if castle.contains_xz(next.x, next.y) and not castle.is_walkable_at(next.x, next.y, spot.y):
				wrong.append("not walkable at (%.2f, %.2f, %.2f)" % [next.x, spot.y, next.y])
			if castle.is_blocked_at(next.x, next.y, BODY, spot.y):
				wrong.append("blocked at (%.2f, %.2f, %.2f)" % [next.x, spot.y, next.y])
			if absf(y - spot.y) > STEP_UP:
				wrong.append("a step of %.2f at (%.2f, %.2f)" % [y - spot.y, next.x, next.y])
			steepest = maxf(steepest, absf(y - spot.y))
			spot = Vector3(next.x, y, next.y)
			if guards_walk:
				var dt := PACE / WALK_SPEED
				castle.step(dt, spot, false)
				guards.step(dt, spot, castle.current_floor_for(spot))
	if castle.current_floor_for(spot) != ends_on:
		wrong.append("ended on floor %d at %v" % [castle.current_floor_for(spot), spot])
	check_none(wrong, "%s: %d steps, steepest %.2f m" % [what, steps, steepest])
	return spot


## Once around a spiral stair, from its door on one floor to its door on the next.
func _spiral(which: int, up: bool) -> Array[Vector2]:
	var stair := Castle.STAIRS[which]
	var centre := Vector2(stair.x, stair.z)
	var way: Array[Vector2] = []
	for i in 37:
		way.append(centre + Vector2.from_angle(stair.door + TAU * i / 36.0) * 1.4)
	if not up:
		way.reverse()
	way.append(centre + Vector2.from_angle(stair.door) * 3.0)
	return way


## Spreads over everything a wizard can walk to from the court, floors and all.
func _check_reach() -> void:
	title("What can be reached")
	var seen := {_key(COURT): true}
	var spots: Array[Vector3] = [COURT]
	var at := 0
	var drops: Array[String] = []
	while at < spots.size():
		var spot := spots[at]
		at += 1
		for way: Vector2 in [Vector2(GRID, 0), Vector2(-GRID, 0), Vector2(0, GRID), Vector2(0, -GRID)]:
			var x := spot.x + way.x
			var z := spot.z + way.y
			if x < 4.0 or x > 32.0 or z < -36.0 or z > -8.0 or castle.is_blocked_at(x, z, BODY, spot.y):
				continue
			var y := ground(x, z, spot.y)
			if absf(y - spot.y) > STEP_UP:
				if spot.y - y > 1.0:
					drops.append("(%.2f, %.2f, %.2f)" % [spot.x, spot.y, spot.z])
				continue
			if castle.contains_xz(x, z) and not castle.is_walkable_at(x, z, spot.y):
				continue
			var next := Vector3(x, y, z)
			if not seen.has(_key(next)):
				seen[_key(next)] = true
				spots.append(next)
	var room: Array[float] = [0.0, 0.0, 0.0, 0.0]
	var astray: Array[String] = []
	for spot in spots:
		room[castle.current_floor_for(spot)] += GRID * GRID
		if not castle.contains_xz(spot.x, spot.z) and spot.y > 3.2:
			astray.append("%v" % spot)
	note("open floor: %.0f, %.0f and %.0f square metres" % [room[1], room[2], room[3]])
	check(room[1] > 100.0 and room[2] > 80.0 and room[3] > 100.0, "all three floors have room to roam")
	check_none(drops, "no floor, stair or ramp has an unguarded drop")
	check_none(astray, "nobody walks out through a wall upstairs")
	var missed: Array[String] = []
	for chest in castle.get_chest_anchors():
		if not _is_near(spots, chest.pos, 1.2):
			missed.append(chest.id)
	for crystal in castle.get_crystal_anchors():
		if not _is_near(spots, crystal.pos, 1.2):
			missed.append(crystal.id)
	for entry in castle.get_lore_entries():
		if not _is_near(spots, Vector3(entry.pos.x, Castle.FLOOR_Y[entry.floor], entry.pos.z), 1.5):
			missed.append(entry.id)
	check_none(missed, "every chest, crystal and page can be walked to")


func _check_rounds() -> void:
	title("Rounds")
	var stuck: Array[String] = []
	var posted: Array[int] = [0, 0, 0, 0]
	for beat in castle.get_guard_beats():
		posted[beat.floor] += 1
		var route: Array = beat.route
		for i in route.size():
			var from: Vector3 = route[i]
			var to: Vector3 = route[(i + 1) % route.size()]
			var count := maxi(ceili(from.distance_to(to) / 0.1), 1)
			for j in count + 1:
				var spot := from.lerp(to, float(j) / count)
				if castle.is_blocked_at(spot.x, spot.z, Guards.BODY_R, spot.y) or absf(ground(spot.x, spot.z, spot.y) - spot.y) > 0.05:
					stuck.append("%s near (%.1f, %.1f)" % [beat.id, spot.x, spot.z])
					break
	check_none(stuck, "every warden's round is clear")
	check(posted == [1, 1, 1, 2], "one warden outside, one in the hall, one in the library, two above")


func _is_near(spots: Array[Vector3], goal: Vector3, reach: float) -> bool:
	for spot in spots:
		if absf(spot.y - goal.y) < 0.3 and Vector2(spot.x - goal.x, spot.z - goal.z).length() <= reach:
			return true
	return false


func _key(spot: Vector3) -> Vector3i:
	return Vector3i(roundi(spot.x / GRID), roundi(spot.y / 0.5), roundi(spot.z / GRID))


# Walls

func _check_walls() -> void:
	title("Walls")
	var ajar: Array[String] = []
	for entry: Array in [["west wall", 8.3, -20.0, 2.0], ["hall pillar", 17.4, -14.2, 2.0], ["library stack", 11.1, -21.6, 6.2],
			["hidden vault wall", 23.2, -16.4, 6.2], ["dais", 18.0, -20.0, 10.4], ["battlement parapet", 12.0, -12.1, 10.4],
			["vault bars", 15.1, -25.0, 10.4], ["vault rope", 9.8, -22.0, 10.4], ["stair column", 11.0, -15.0, 4.0],
			["closed stair base", 25.0, -25.0, 2.0], ["ramp parapet", 19.4, -30.0, 5.0]]:
		if not castle.is_blocked_at(entry[1], entry[2], BODY, entry[3]):
			ajar.append(entry[0])
	check_none(ajar, "walls, pillars, shelves, bars and parapets block")
	var shut: Array[String] = []
	for entry: Array in [["south arch", 15.0, -12.3, 2.0], ["east arch", 27.7, -18.0, 2.0], ["postern", 18.0, -27.7, 2.0],
			["skybridge door", 18.0, -27.7, 6.2], ["hidden gap", 23.2, -14.8, 6.2], ["overlook door", 12.2, -15.0, 10.4],
			["vault threshold", 12.0, -22.0, 10.4], ["barracks door", 12.8, -18.8, 2.0]]:
		if castle.is_blocked_at(entry[1], entry[2], BODY, entry[3]):
			shut.append(entry[0])
	check_none(shut, "all doors stand open")
	check(castle.is_blocked_at(11.1, -21.6, BODY, 6.2) and not castle.is_blocked_at(11.1, -19.2, BODY, 10.4),
			"a wall only blocks on its own floor")
	check(castle.solid_hit(Vector3(15, 3.2, -9), Vector3(15, 3.2, -16)) == 1.0, "a sight line passes the south arch")
	var hit := castle.solid_hit(Vector3(22, 3.2, -9), Vector3(22, 3.2, -16))
	check(absf(hit - 3.0 / 7.0) < 0.08, "and stops at the wall beside it (%.2f)" % hit)
	hit = castle.solid_hit(Vector3(18, 3.0, -24.5), Vector3(18, 9.0, -24.5))
	check(hit > 0.4 and hit < 0.55, "and at the ceiling (%.2f)" % hit)
	var space := root.world_3d.direct_space_state
	var differ: Array[String] = []
	for line: Array in [[Vector3(22, 3.2, -9), Vector3(22, 3.2, -16)], [Vector3(15, 3.2, -9), Vector3(15, 3.2, -16)],
			[Vector3(18, 7.5, -15), Vector3(11, 7.5, -21.6)], [Vector3(18, 12, -17), Vector3(18, 12, -30)],
			[Vector3(18, 8, -31), Vector3(18, 2, -31)]]:
		var ray := space.intersect_ray(PhysicsRayQueryParameters3D.create(line[0], line[1]))
		var far: float = line[0].distance_to(line[1])
		var by_body: float = line[0].distance_to(ray.position) / far if ray else 1.0
		var by_castle := castle.solid_hit(line[0], line[1])
		if absf(by_body - by_castle) * far > 0.35:
			differ.append("%v to %v: %.2f and %.2f" % [line[0], line[1], by_body, by_castle])
	check_none(differ, "physics rays and solid_hit agree")


func _check_cutaway() -> void:
	title("Cutaway")
	var spots: Array[Vector3] = [COURT, Vector3(17.0, 2.0, -16.5), Vector3(18.0, 6.2, -20.0), Vector3(20.4, 10.4, -17.6)]
	for i in 4:
		castle.update_cutaway(spots[i], false)
		var right := castle.is_part_shown("Roof") == (i == 0)
		for j in range(1, 4):
			right = right and castle.is_part_shown("Floor%d" % j) == (i == 0 or j <= i)
		if i > 0:
			right = right and not castle.is_part_shown("%d/Ceiling" % i) and castle.is_part_shown("%d/Base" % i)
		check(right, "from above, %s" % ("the castle is whole from outside" if i == 0 else "floor %d is open and all over it is gone" % i))
		castle.update_cutaway(spots[i], true)
		right = castle.is_part_shown("Roof")
		for j in range(1, 4):
			for part: String in ["Base", "Tall", "Ceiling", "WallN", "WallE", "WallS", "WallW"]:
				right = right and castle.is_part_shown("%d/%s" % [j, part])
		check(right, "in first person, ceilings and roof stay (%s)" % ("outside" if i == 0 else "floor %d" % i))
	castle.step(TICK, spots[2], false)
	check(not castle.is_part_shown("Floor3") and castle.is_part_shown("Floor2"), "step() keeps the cutaway up to date")
	guards.step(TICK, spots[2], 2)
	check(_wardens_shown() == [true, true, true, false, false], "the wardens of a hidden floor are hidden with it")
	castle.step(TICK, spots[2], true)
	guards.step(TICK, spots[2], 2)
	check(not _wardens_shown().has(false), "and are back in first person")


func _check_lights() -> void:
	title("Light and life")
	var most := 0
	var dark: Array[String] = []
	for spot: Vector3 in [Vector3(17.0, 2.0, -16.5), Vector3(18.0, 6.2, -20.0), Vector3(20.4, 10.4, -17.6), COURT]:
		for i in 240:
			castle.step(TICK, spot, false)
			most = maxi(most, castle.get_stats().lights_lit)
		if castle.get_stats().lights_lit == 0:
			dark.append("%v" % spot)
	check(most <= 4, "never more than 4 lamps burn (%d)" % most)
	check_none(dark, "there is light on every floor")
	var ring := castle.find_child("Ring1", true, false) as Node3D
	var orb := castle.find_child("Oracle1", true, false).get_node("Orb") as Node3D
	var ring_was := ring.basis
	var orb_was := orb.position
	for i in 60:
		castle.step(TICK, Vector3(20.4, 10.4, -17.6), true)
	check(not ring.basis.is_equal_approx(ring_was), "the astrolabe turns")
	check(not orb.position.is_equal_approx(orb_was), "the Oracles' orbs drift")
	castle.set_reveal(1.0)
	guards.set_reveal(1.0)
	check(castle.is_part_shown("Traces2") and castle.is_part_shown("Traces3"), "the reveal draws circuits at the dais and the hidden shelf")
	castle.set_reveal(0.0)
	guards.set_reveal(0.0)
	check(not castle.is_part_shown("Traces2") and not castle.is_part_shown("Traces3"), "and they go away again")


# Lore and treasure

func _check_lore() -> void:
	title("Lore")
	var entries := castle.get_lore_entries()
	check(entries.size() == 6, "six pages of lore")
	var wrong: Array[String] = []
	for i in mini(entries.size(), 6):
		var entry := entries[i]
		var stand := Vector3(entry.pos.x + 0.4, Castle.FLOOR_Y[LORE_FLOORS[i]], entry.pos.z)
		var found := castle.get_nearest_lore(stand)
		if entry.title != LORE_TITLES[i] or entry.floor != LORE_FLOORS[i] or found.get("id", "") != entry.id \
				or not found.has_all(["id", "title", "speaker", "body", "pos", "floor"]) or (entry.body as String).length() < 60:
			wrong.append("%s: %s" % [entry.id, entry.title])
	check_none(wrong, "each is on its floor, and is found by standing at it")
	check(castle.get_nearest_lore(Vector3(18.0, 6.2, -25.5)).is_empty(), "nothing to read in the middle of the library")
	check(castle.get_nearest_lore(Vector3(14.6, 6.2, -19.2)).get("id", "") != "lore_charter", "no reading through the floor")
	check(castle.find_children("Oracle?", "Node3D", true, false).size() == 2 and castle.get_stats().oracles == 2,
			"two robed Oracles stand by the orb")


func _check_treasure() -> void:
	title("Treasure")
	var wrong: Array[String] = []
	var chests := castle.get_chest_anchors()
	for chest in chests:
		var here: Vector3 = chest.pos
		if CHESTS.get(chest.id, []) != [chest.floor, chest.tier, chest.protected] or (chest.label as String).is_empty() \
				or castle.current_floor_for(here) != chest.floor or not is_equal_approx(here.y, Castle.FLOOR_Y[chest.floor]) \
				or castle.is_blocked_at(here.x, here.z, 0.36, here.y):
			wrong.append(chest.id)
		if chest.protected != castle.is_in_protected_zone(here):
			wrong.append("%s and the vault disagree" % chest.id)
		if chest.id == "castle_f2_secret" and not Castle.SECRET.has_point(Vector2(here.x, here.z)):
			wrong.append("%s is not hidden" % chest.id)
	check(chests.size() == 5, "five chests")
	check_none(wrong, "each has its floor, tier, seal and room to stand")
	var tiers := {}
	var bad: Array[String] = []
	for crystal in castle.get_crystal_anchors():
		tiers[crystal.tier] = crystal.floor
		if castle.is_blocked_at(crystal.pos.x, crystal.pos.z, 0.3, crystal.pos.y) or castle.current_floor_for(crystal.pos) != crystal.floor:
			bad.append(crystal.id)
	check(tiers == {"aetherite": 2, "voidglass": 3, "astral_heart": 3}, "aetherite in the library, voidglass and an astral heart above")
	check_none(bad, "the crystals stand clear")


# Wardens

func _check_peace() -> void:
	title("Wardens at peace")
	_calm()
	var stats := guards.get_stats()
	check(stats.guards == 5 and _hp() == [3, 3, 3, 4, 4], "five wardens, and the two of the vault are tougher")
	var were: Array = stats.positions
	guards_walk = true
	var spot := _walk("a visitor strolls through hall and barracks", COURT, HALL + VISIT_HALL, 1)
	_walk("climbs, and strolls through library and hidden vault", spot,
			TO_STAIR_1 + _spiral(0, true) + LIBRARY + TO_SECRET + FROM_SECRET + VISIT_LIBRARY, 2)
	guards_walk = false
	stats = guards.get_stats()
	check(_count_in("NEUTRAL_PATROL") == 5, "all five are still neutral")
	check(stats.swings == 0 and hits.is_empty() and stats.warnings == 0 and not guards.is_faction_hostile(), "no blow, no warning, no grudge")
	check(_count_told("greet") > 0 and _count_told("greet") == alerts.size(), "only greetings were spoken (%d)" % alerts.size())
	var moved: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0]
	for i in 40:
		_live(1.0, Vector3(0, 2, 20), 0)
		for j in 5:
			moved[j] = maxf(moved[j], guards.get_stats().positions[j].distance_to(were[j]))
	check(moved.min() > 1.0, "they walk their rounds")


func _check_vault() -> void:
	title("A visitor in the vault")
	_calm()
	var vault := Vector3(12.0, 10.4, -23.0)
	_live(20.0, vault, 3)
	var warned := _count_told("warn")
	check(warned >= 2 and warned <= 5, "lingering draws warnings, spaced out (%d in 20 s)" % warned)
	check(_state(3) == "SUSPICIOUS_WARN" and _state(4) == "SUSPICIOUS_WARN", "both vault wardens watch the visitor")
	check(_count_in("NEUTRAL_PATROL") == 3, "the rest go on with their rounds")
	check(guards.get_stats().swings == 0 and hits.is_empty() and not guards.is_faction_hostile(), "and nobody attacks")
	var warden := guards.find_child("VaultWest", true, false) as Node3D
	var way := vault - warden.position
	check(Vector3(sin(warden.rotation.y), 0, cos(warden.rotation.y)).dot(way.normalized()) > 0.95, "the warden faces the visitor")
	_live(3.0, Vector3(18.0, 10.4, -17.6), 3)
	check(_count_in("NEUTRAL_PATROL") == 5, "stepping back settles it")


func _check_theft() -> void:
	title("Theft")
	_calm()
	var chest := castle.get_chest_anchors()[4]
	var thief: Vector3 = chest.pos + Vector3(-0.6, 0.0, 0.9)
	check(not castle.is_blocked_at(thief.x, thief.z, BODY, thief.y), "the thief can stand at the chest")
	var roused := guards.report_theft(chest.pos, 3, chest.label)
	check(roused >= 2 and roused == guards.get_stats().hostile, "a theft from the vault rouses its wardens (%d)" % roused)
	check(guards.is_faction_hostile() and _state(3) == "HOSTILE_CHASE" and _state(4) == "HOSTILE_CHASE", "both turn at once")
	check(guards.has_hostile_nearby(thief) and not guards.has_hostile_nearby(Vector3(0, 2, 40)), "the thief knows it")
	check(alerts.any(func(alert: Dictionary) -> bool: return alert.kind == "hostile" and (alert.text as String).contains(chest.label)),
			"and is told why")
	var wait := 0.0
	var telegraphed := -1.0
	while hits.is_empty() and wait < 12.0:
		_live(TICK, thief, 3)
		wait += TICK
		if telegraphed < 0.0 and sounds.has("telegraph"):
			telegraphed = wait
	check(not hits.is_empty() and hits[0] == 22, "a blow lands for 22, after %.1f s" % wait)
	check(telegraphed > 0.0 and wait - telegraphed >= 0.44, "it was telegraphed %.2f s ahead" % (wait - telegraphed))
	_live(12.0, thief, 3)
	check(_state(3) != "NEUTRAL_PATROL" and hits.size() >= 3, "they do not relent (%d blows)" % hits.size())
	_calm()
	check(not guards.is_faction_hostile() and guards.get_stats().hostile == 0 and _count_in("NEUTRAL_PATROL") == 5, "reset() makes peace")
	_live(4.0, Vector3(18.0, 10.4, -17.6), 3)
	check(hits.is_empty() and guards.get_stats().swings == 0 and _count_in("NEUTRAL_PATROL") == 5, "and it holds")


func _check_bolt() -> void:
	title("Bolts")
	_calm()
	var post: Vector3 = guards.get_stats().positions[1]
	check(not guards.check_bolt_hit(post + Vector3(2.0, 1.0, 0.0)).hit and not guards.is_faction_hostile(), "a near miss offends nobody")
	var result := guards.check_bolt_hit(post + Vector3(0.1, 1.0, 0.1))
	check(result.hit and result.provoked and not result.defeated and result.pos.distance_to(post) < 2.0, "a hit provokes")
	check(guards.is_faction_hostile() and _state(1) == "HOSTILE_CHASE", "and turns the warden at once")
	var wait := 0.0
	while hits.is_empty() and wait < 10.0:
		_live(TICK, Vector3(15.0, 2.0, -16.0), 1)
		wait += TICK
	check(not hits.is_empty(), "who strikes back within %.1f s" % wait)
	var spot: Vector3 = guards.get_stats().positions[1] + Vector3.UP
	result = guards.check_bolt_hit(spot)
	check(result.hit and not result.provoked and not result.defeated, "a second hit is no news")
	result = guards.check_bolt_hit(spot)
	check(result.defeated and _state(1) == "DEFEATED" and guards.get_stats().seals == 1, "the third fells them, and a seal drops")
	check(not guards.check_bolt_hit(spot).hit, "the fallen are left alone")
	check(guards.collect_seal(spot) and not guards.collect_seal(spot), "the seal can be taken once")
	var elite: Vector3 = guards.get_stats().positions[4] + Vector3.UP
	var took := 1
	while took < 9 and not guards.check_bolt_hit(elite).defeated:
		took += 1
	check(took == 4, "a vault warden takes four (%d)" % took)
	_live(2.0, Vector3(0, 2, 20), 0)
	_calm()
	check(_hp() == [3, 3, 3, 4, 4] and guards.get_stats().defeated == 0 and guards.get_stats().seals == 0, "reset() stands them up again")


func _check_pursuit() -> void:
	title("Pursuit")
	_calm()
	guards.check_bolt_hit(guards.get_stats().positions[1] + Vector3.UP)
	var seconds := 0.0
	var crossed: Array[String] = []
	while hits.is_empty() and seconds < 20.0:
		_live(TICK, Vector3(11.0, 2.0, -26.0), 1)
		seconds += TICK
		for spot: Vector3 in guards.get_stats().positions:
			if castle.is_blocked_at(spot.x, spot.z, BODY, spot.y):
				crossed.append("(%.1f, %.1f)" % [spot.x, spot.z])
	check(not hits.is_empty(), "a warden finds the way round into the barracks (%.1f s)" % seconds)
	check_none(crossed, "without walking through anything")
	var before := hits.size()
	_live(25.0, Vector3(18.0, 10.4, -16.8), 3)
	check(guards.is_faction_hostile() and _state(1) != "NEUTRAL_PATROL", "the grudge outlasts the chase")
	check(hits.size() > before, "and the wardens above have joined in")
	var strayed: Array[String] = []
	var stats := guards.get_stats()
	for i in 5:
		if absf(stats.positions[i].y - castle.get_guard_beats()[i].route[0].y) > 0.05:
			strayed.append(stats.names[i])
	check_none(strayed, "nobody leaves their floor")
	_calm()


func _check_stealth() -> void:
	title("Theft unseen")
	_calm()
	var post: Vector3 = guards.get_stats().positions[1]
	check(guards.report_theft(post + Vector3(14.5, 0, 0), 1, "a gold cup") == 0 and not guards.was_last_theft_witnessed(), "with no warden within 14 m nobody notices")
	check(alerts.is_empty() and not guards.is_faction_hostile() and guards.get_stats().hostile == 0, "nobody is told, nobody turns")
	check(guards.get_stats().thefts == 1, "though it is on record")
	check((guards.report_theft(post, 0) > 0) == guards.was_last_theft_witnessed(), "the answer and the record agree")
	_calm()
	check(guards.report_theft(post + Vector3(13.5, 0, 0), 1) >= 1 and guards.was_last_theft_witnessed(), "13.5 m from one it is seen")
	check(guards.is_faction_hostile() and _count_told("hostile") == 1, "and answered")
	_calm()
	check(not guards.was_last_theft_witnessed(), "reset() forgets it")
	var warden: Guards.Warden = guards._wardens[1]
	guards.apply_melee_hit(warden, 9, Vector3.ZERO)
	check(guards.report_theft(warden.position, 1) == 0 and not guards.was_last_theft_witnessed(), "the fallen see nothing")
	_calm()


func _check_trusted() -> void:
	title("A trusted visitor in the vault")
	_calm()
	guards.set_reputation_state(false, true)
	var vault := Vector3(12.0, 10.4, -23.0)
	_live(20.0, vault, 3)
	check(_count_told("warn") == 0 and guards.get_stats().warnings == 0 and not sounds.has("guard_halt"), "20 s in the vault and no warning")
	check(_count_told("greet") >= 1 and _count_told("greet") == alerts.size() and alerts.all(func(alert: Dictionary) -> bool:
		return alert.text in Guards.WELCOMES), "only a welcome (%d)" % alerts.size())
	check(_count_in("NEUTRAL_PATROL") == 5 and guards.get_stats().swings == 0 and hits.is_empty() and not guards.is_faction_hostile(), "all five stay calm")
	_calm()
	_live(5.0, vault, 3)
	check(_count_told("warn") == 0, "trust outlasts reset()")
	check(guards.check_bolt_hit(guards.get_stats().positions[3] + Vector3.UP).provoked and guards.is_faction_hostile(), "but it has its limits")
	guards.set_reputation_state(false, false)
	_calm()
	_live(5.0, vault, 3)
	check(_count_told("warn") == 1, "without it the vault is sealed again")
	_calm()


func _check_wanted() -> void:
	title("A wanted wizard")
	_calm()
	guards.set_reputation_state(true, false)
	var post: Vector3 = guards.get_stats().positions[1]
	_live(TICK, post + Vector3(12.3, 0, 0), 1)
	check(_state(1) == "NEUTRAL_PATROL" and not guards.is_faction_hostile(), "12.3 m off they are not known")
	_live(TICK, post + Vector3(11.7, 4.2, 0), 2)
	check(_state(1) == "NEUTRAL_PATROL", "nor on another floor")
	_calm()
	_live(TICK, post + Vector3(11.7, 0, 0), 1)
	check(_state(1) == "HOSTILE_CHASE" and guards.is_faction_hostile() and _count_told("hostile") == 1, "11.7 m off they are, and told so once")
	var wait := 0.0
	while hits.is_empty() and wait < 15.0:
		_live(TICK, Vector3(15.0, 2.0, -16.0), 1)
		wait += TICK
	check(not hits.is_empty() and _count_told("greet") == 0, "and attacked, without a greeting (%.1f s)" % wait)
	_calm()
	_live(TICK, post + Vector3(4, 0, 0), 1)
	check(_state(1) == "HOSTILE_CHASE" and guards.get_stats().wanted, "reset() is no pardon")
	guards.set_reputation_state(false, false)
	check(not guards.is_faction_hostile() and guards.get_stats().hostile == 0 and _count_in("NEUTRAL_PATROL") == 5, "paying the fine is")
	hits.clear()
	_live(10.0, Vector3(15.0, 2.0, -16.0), 1)
	check(hits.is_empty() and _count_in("NEUTRAL_PATROL") == 5, "and it holds")

	_calm()
	guards.set_reputation_state(true, true)
	_live(3.0, Vector3(12.0, 10.4, -23.0), 3)
	check(_state(3) != "NEUTRAL_PATROL" and guards.is_faction_hostile() and _count_told("warn") == 0 and _count_told("greet") == 0,
		"wanted counts for more than trusted")
	guards.set_reputation_state(false, true)
	_live(3.0, Vector3(12.0, 10.4, -23.0), 3)
	check(_count_in("NEUTRAL_PATROL") == 5 and _count_told("warn") == 0, "and once cleared the trust is back")
	guards.set_reputation_state(false, false)
	_calm()


func _check_spells() -> void:
	title("Snare and nova")
	_calm()
	var warden: Guards.Warden = guards._wardens[1]
	var post := warden.position
	check(guards.apply_snare(post + Vector3(0, 4.2, 0), 3.0, 1.0) == 0 and guards.apply_nova(post + Vector3(0, 4.2, 0), 3.0, 1, 2.0) == 0, "a floor between keeps a warden safe")
	var behind := _stand_off(warden, 3.0, 8.0, false)
	check(behind != Vector3.INF and guards.apply_snare(behind, 9.0, 1.0) == 0 and guards.apply_nova(behind, 9.0, 1, 2.0) == 0, "and so does a wall")
	check(warden.hp == 3 and warden.snared == 0.0 and not guards.is_faction_hostile(), "with no harm and no grudge")

	check(guards.apply_snare(post + Vector3(0.5, 0, 0), 2.0, 0.5) == 1 and guards.get_stats().snared == 1, "a snare holds one")
	_live(0.4, Vector3(0, 2, 20), 0)
	check(not guards.is_faction_hostile() and alerts.is_empty() and warden.hp == 3, "and offends nobody")
	check(warden.worn.skin.all(func(part: MeshInstance3D) -> bool: return part.material_overlay == guards._paints.snare), "it shows")
	_live(0.2, Vector3(0, 2, 20), 0)
	check(warden.snared == 0.0 and warden.worn.skin.all(func(part: MeshInstance3D) -> bool: return part.material_overlay == null), "until it wears off")

	_calm()
	var player := _stand_off(warden, 5.0, 8.0, true)
	guards.check_bolt_hit(warden.position + Vector3.UP)
	var free := _fastest(warden, 0.3, player)
	guards.apply_snare(warden.position, 1.0, 1.0)
	var slow := _fastest(warden, 0.9, player)
	check(absf(free - 2.6) < 0.05 and absf(slow / free - 0.15) < 0.02, "on the chase it is down to 15 %% (%.2f of %.2f m/s)" % [slow, free])
	_live(0.15, player, 1)
	check(_fastest(warden, 0.2, player) > 0.9 * free, "and then up again")

	_calm()
	var from := player + (post - player).normalized() * (player.distance_to(post) - 1.0)
	check(guards.apply_nova(from, 1.5, 1, 1.0) == 1 and warden.hp == 2, "a nova hits for 1")
	check(guards.is_faction_hostile() and _state(1) == "HOSTILE_CHASE" and _count_told("hostile") == 1, "and turns the warden like a bolt")
	var wrong: Array[String] = []
	var moved := 0.0
	for i in 5:
		for k in 8:
			_calm()
			var one: Guards.Warden = guards._wardens[i]
			var stood := one.position
			var out := Vector3.RIGHT.rotated(Vector3.UP, TAU * k / 8)
			guards.apply_nova(stood - out * 0.3, 1.0, 1, 3.0)
			var t := 0.0
			while one.shoved != Vector2.ZERO and t < 1.0:
				_live(TICK, Vector3(0, 2, 60), 0)
				t += TICK
			moved = maxf(moved, (one.position - stood).dot(out))
			if one.hp != one.max_hp - 1 or one.shoved != Vector2.ZERO or (one.position - stood).dot(out) > 3.01 \
					or (i > 0 and (castle.is_blocked_at(one.position.x, one.position.z, BODY, one.position.y) or absf(one.position.y - stood.y) > 0.05)):
				wrong.append("%s pushed %s ends at %s" % [one.title, out, one.position])
	check(moved > 2.9, "it throws them outward (%.2f m)" % moved)
	check_none(wrong, "never into a wall or off their floor")
	_calm()
	check(guards.apply_nova(warden.position + Vector3(0.1, 0, 0), 1.0, 3, 1.0) == 1 and _state(1) == "DEFEATED" and guards.get_stats().seals == 1, "a nova of 3 fells one")
	check(guards.apply_nova(warden.position, 1.0, 1, 1.0) == 0 and guards.apply_snare(warden.position, 1.0, 1.0) == 0, "and the fallen are left alone")
	_calm()


func _check_melee() -> void:
	title("The butt of the staff")
	_calm()
	var warden: Guards.Warden = guards._wardens[1]
	var targets := guards.get_melee_targets()
	check(targets.size() == 5 and targets.all(func(target: Dictionary) -> bool:
		return target.ref in guards._wardens and target.pos == target.ref.position and target.radius == Guards.HIT_R and target.hittable), "five targets")
	var blow := guards.apply_melee_hit(warden, 1, Vector3.ZERO)
	check(blow.hit and blow.provoked and not blow.interrupted and not blow.defeated, "a blow provokes %s" % blow)
	check(guards.is_faction_hostile() and _state(1) == "HOSTILE_CHASE" and warden.hp == 2, "like a bolt")

	var player := _stand_off(warden, 1.5, 1.9, true)
	var wait := 0.0
	while _state(1) != "TELEGRAPH" and wait < 5.0:
		_live(TICK, player, 1)
		wait += TICK
	_live(0.3, player, 1)
	var from := warden.position
	var out := Vector3(from.x - player.x, 0, from.z - player.z).normalized()
	blow = guards.apply_melee_hit(warden, 1, out * 2.4)
	check(blow.hit and blow.interrupted and not blow.provoked and _state(1) == "HOSTILE_CHASE", "one in time breaks the swing %s" % blow)
	_live(0.25, player, 1)
	check(hits.is_empty() and guards.get_stats().swings == 0, "which never lands")
	check((warden.position - from).dot(out) > 0.5 and not castle.is_blocked_at(warden.position.x, warden.position.z, BODY, warden.position.y),
		"and pushes the warden back (%.2f m)" % (warden.position - from).dot(out))
	blow = guards.apply_melee_hit(warden, 1, out)
	check(blow.defeated and _state(1) == "DEFEATED" and guards.get_stats().seals == 1, "the third fells it")
	check(guards.get_melee_targets().filter(func(target: Dictionary) -> bool: return target.hittable).size() == 4, "four targets left")
	var gone: Variant = Guards.Warden.new()
	gone.free()
	for nobody: Variant in [null, gone, warden]:
		blow = guards.apply_melee_hit(nobody, 1, Vector3.RIGHT)
		check(not blow.hit and not blow.provoked and not blow.defeated and not blow.interrupted, "a blow at nobody is nothing")
	_calm()


func _check_refined() -> void:
	title("The sculpted wardens")
	_calm()
	check(guards.get_stats().art_version == "A" and guards._wardens.all(func(warden: Guards.Warden) -> bool: return warden.refined == null), "the first look, and no other loaded yet")
	guards.set_art_version(true)
	check(guards.get_stats().art_version == "B" and guards._wardens.all(_wears_one.bind(true)), "all five wear the other")
	var tall := _bounds(guards._wardens[1].refined.root).size.y
	check(tall > 1.7 and tall < 2.6, "at the right size (%.2f m)" % tall)
	check(guards._wardens.all(func(warden: Guards.Warden) -> bool:
		var slit := warden.refined.root.find_child("VisorGlow", true, false) as MeshInstance3D
		var up := (slit.global_transform * slit.get_aabb()).get_center().y - warden.position.y
		return slit.material_override == warden.visor and up > 1.4 and up < 1.9), "with a visor of their own, where the eyes are")
	_live(1.0, Vector3(0, 2, 20), 0)
	for i: int in [1, 3]:
		var want: Color = Guards.ELITE_CALM if guards._wardens[i].elite else Guards.CALM
		check(_hue_gap(guards._wardens[i].visor.albedo_color, want) < 0.03, "%s: a calm glow" % guards._wardens[i].title)
	guards.set_reveal(1.0)
	var armour := (guards._wardens[1].refined.head as MeshInstance3D).get_active_material(0) as StandardMaterial3D
	check(armour in guards._revealed and guards._revealed.all(func(paint: StandardMaterial3D) -> bool: return is_equal_approx(paint.emission_energy_multiplier, 0.22)), "the reveal reaches their armour")
	guards.set_reveal(0.0)
	check(guards._revealed.all(func(paint: StandardMaterial3D) -> bool: return paint.emission_energy_multiplier == 0.0), "and lets go")
	check(guards.find_children("*", "Light3D", true, false).is_empty(), "no lights")

	# The same fight with and without changing looks all the time.
	var tracks: Array[Array] = []
	for swaps: bool in [false, true]:
		_calm()
		var warden: Guards.Warden = guards._wardens[1]
		var player := _stand_off(warden, 4.0, 7.0, true)
		guards.check_bolt_hit(warden.position + Vector3.UP)
		var track := []
		var is_one := true
		for i in 360:
			if swaps and i % 7 == 0:
				guards.set_art_version(i % 14 == 0)
				is_one = is_one and guards._wardens.all(_wears_one.bind(i % 14 == 0))
			if i == 30:
				guards.apply_snare(warden.position, 1.0, 0.5)
			_live(TICK, player, 1)
			track.append([warden.position, warden.state, warden.yaw, warden.hp, hits.size()])
		tracks.append(track)
		check(not hits.is_empty() and is_one, "%s: the warden strikes" % ("changing looks" if swaps else "in one look"))
		check(_hue_gap(warden.visor.albedo_color, Guards.FURY) < 0.03, "with a crimson glow")
	check(tracks[0] == tracks[1], "and the look makes no difference to the fight")

	guards.set_art_version(true)
	guards.apply_melee_hit(guards._wardens[1], 9, Vector3.ZERO)
	_live(2.0, Vector3(0, 2, 20), 0)
	check(_state(1) == "DEFEATED" and guards.get_stats().seals == 1, "one falls in the second look")
	_calm()
	check(guards._wardens.all(_wears_one.bind(true)) and _count_in("NEUTRAL_PATROL") == 5, "reset() keeps the look")
	guards.set_art_version(false)
	check(guards.get_stats().art_version == "A" and guards._wardens.all(_wears_one.bind(false)), "and back to the first")


## Shows the look asked for, and only that.
func _wears_one(warden: Guards.Warden, use_v2: bool) -> bool:
	return warden.refined != null and warden.plain.root.visible != use_v2 and warden.refined.root.visible == use_v2


## How far apart two glows are, whatever their strength.
func _hue_gap(one: Color, other: Color) -> float:
	var a := Vector3(one.r, one.g, one.b).normalized()
	return a.distance_to(Vector3(other.r, other.g, other.b).normalized())


## Room to stand on the warden's floor, between `from` and `to` metres off, with or without a clear
## view of it. INF when there is none.
func _stand_off(warden: Guards.Warden, from: float, to: float, in_view: bool) -> Vector3:
	var gap := from
	while gap <= to:
		for k in 24:
			var spot := warden.position + Vector3.RIGHT.rotated(Vector3.UP, TAU * k / 24) * gap
			if absf(ground(spot.x, spot.z, spot.y) - spot.y) < 0.05 and not castle.is_blocked_at(spot.x, spot.z, BODY, spot.y) \
					and guards._sees(warden, spot) == in_view:
				return spot
		gap += 0.2
	return Vector3.INF


func _fastest(warden: Guards.Warden, seconds: float, player: Vector3) -> float:
	var fastest := 0.0
	for i in roundi(seconds / TICK):
		var was := warden.at()
		_live(TICK, player, 1)
		fastest = maxf(fastest, was.distance_to(warden.at()) / TICK)
	return fastest


## Wipes the slate, wardens and records both.
func _calm() -> void:
	guards.reset()
	alerts.clear()
	hits.clear()
	sounds.clear()


func _live(seconds: float, player: Vector3, player_floor: int) -> void:
	for i in maxi(roundi(seconds / TICK), 1):
		guards.step(TICK, player, player_floor)


func _wardens_shown() -> Array[bool]:
	var shown: Array[bool] = []
	for beat in castle.get_guard_beats():
		shown.append((guards.find_child((beat.id as String).to_pascal_case(), true, false) as Node3D).visible)
	return shown


func _state(which: int) -> String:
	return guards.get_stats().states[which]


func _count_in(state: String) -> int:
	return (guards.get_stats().states as Array).count(state)


func _count_told(kind: String) -> int:
	return alerts.filter(func(alert: Dictionary) -> bool: return alert.kind == kind).size()


func _hp() -> Array:
	return Array(guards.get_stats().hp)


# The land outside

func terrain(_x: float, z: float) -> float:
	return lerpf(2.0, 3.0, clampf((-30.0 - z) / 3.0, 0.0, 1.0))


func ground(x: float, z: float, ref_y: float) -> float:
	var y := castle.height_at(x, z, ref_y)
	return terrain(x, z) if is_nan(y) else y


func _bounds(node: Node3D) -> AABB:
	var box := AABB()
	for mesh: GeometryInstance3D in node.find_children("*", "GeometryInstance3D", true, false):
		if not mesh.is_visible_in_tree() or not mesh.get_aabb().has_surface():
			continue        # headless, the rows of books have no bounds
		var here := mesh.global_transform * mesh.get_aabb()
		box = here if box.size == Vector3.ZERO else box.merge(here)
	return box


# Reporting

func title(text: String) -> void:
	print("\n%s" % text)


func note(text: String) -> void:
	print("  ..  %s" % text)


func check(passed: bool, text: String) -> void:
	print("%s%s" % ["  ok  " if passed else "FAIL  ", text])
	checks += 1
	failures += int(not passed)


func check_none(wrong: Array[String], text: String) -> void:
	check(wrong.is_empty(), text)
	for line in wrong.slice(0, 6):
		note(line)
	if wrong.size() > 6:
		note("and %d more" % (wrong.size() - 6))
