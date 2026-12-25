extends SceneTree
## Headless check of the mountainside citadel: that both of its versions build, that it can be
## walked from the terrace through the cavern and all three floors to the overlook and out by
## every tunnel, that its walls stop what they should, that the cutaway opens the right floors,
## that its lore and treasure can be reached, and that the wardens stay calm until they are
## given a reason.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_castle.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. The land outside is the real one.

const Castle := preload("res://cozy_lab/scripts/cozy_castle.gd")
const Guards := preload("res://cozy_lab/scripts/cozy_guards.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")

const TIME_LIMIT := 180.0
const TICK := 1.0 / 60.0
const PACE := 0.08
const STEP_UP := 0.45
const BODY := 0.3
const WALK_SPEED := 3.2
const GRID := 0.4                      ## of the search for what can be reached
const WORLD_Y: Array[float] = [2.0, 2.0, 9.0, 16.0]

## The ways out: the sill, the way it leads, half its width, and the ground made ready for it.
const DOORS: Array[Dictionary] = [
	{"id": "gate", "sill": Vector3(0, 0, 0), "out": Vector3(0, 0, 1), "half": 6.4, "pad": Vector3(15.6, 2.0, -15.6)},
	{"id": "east", "sill": Vector3(44, 0, -31), "out": Vector3(1, 0, 0), "half": 2.7, "pad": Vector3(69.0, 2.0, -6.8)},
	{"id": "north", "sill": Vector3(-44, 7, -40), "out": Vector3(-1, 0, 0), "half": 2.7, "pad": Vector3(13.2, 9.0, -75.4)},
]

# Places and ways, all counted in the citadel's own frame.
const APPROACH := Vector3(0.0, 0.0, 6.0)
const HALL := Vector3(-6.0, 0.0, -32.0)
const SANCTUM_EDGE := Vector3(4.0, 14.0, -32.0)
const VAULT := Vector3(-17.0, 14.0, -47.0)
const TO_GATE: Array[Vector2] = [Vector2(0.0, -0.3)]
const THROUGH_CAVERN: Array[Vector2] = [Vector2(2.0, -9.0), Vector2(0.0, -17.95)]
const TO_HALL: Array[Vector2] = [Vector2(0.0, -26.0), Vector2(0.0, -32.6)]
const TO_EAST: Array[Vector2] = [Vector2(10.0, -31.4), Vector2(22.0, -31.0), Vector2(46.5, -31.0)]
const FROM_EAST: Array[Vector2] = [Vector2(22.0, -31.0), Vector2(10.0, -31.4), Vector2(0.0, -32.0)]
const TO_STAIR_1: Array[Vector2] = [Vector2(-11.0, -32.0), Vector2(-11.0, -25.0)]
const LIBRARY: Array[Vector2] = [Vector2(-10.7, -31.0), Vector2(0.0, -30.0)]
const TO_SECRET: Array[Vector2] = [Vector2(17.5, -32.0), Vector2(17.5, -22.0)]
const FROM_SECRET: Array[Vector2] = [Vector2(17.5, -31.6), Vector2(10.5, -31.0)]
const TO_POSTERN: Array[Vector2] = [Vector2(4.5, -40.0), Vector2(-20.0, -40.0), Vector2(-46.5, -40.0)]
const FROM_POSTERN: Array[Vector2] = [Vector2(-20.0, -40.0)]
const TO_STAIR_2: Array[Vector2] = [Vector2(9.0, -41.0), Vector2(19.0, -42.0)]
const SANCTUM: Array[Vector2] = [Vector2(19.0, -42.0), Vector2(10.0, -41.5), Vector2(5.6, -41.6), Vector2(5.6, -34.6), Vector2(0.0, -32.6)]
const TO_VAULT: Array[Vector2] = [Vector2(-6.0, -34.0), Vector2(-6.0, -41.0), Vector2(-17.0, -40.6), Vector2(-17.0, -48.0)]
const FROM_VAULT: Array[Vector2] = [Vector2(-17.0, -40.6), Vector2(-6.0, -41.0), Vector2(-6.0, -34.0)]
const TO_OVERLOOK: Array[Vector2] = [Vector2(0.0, -31.0), Vector2(0.0, -7.0)]
const FROM_OVERLOOK: Array[Vector2] = [Vector2(0.0, -32.6), Vector2(5.6, -34.6), Vector2(5.6, -41.6), Vector2(10.0, -41.5), Vector2(19.0, -42.0)]
const ACROSS_LIBRARY: Array[Vector2] = [Vector2(19.0, -42.0), Vector2(9.0, -41.0), Vector2(0.0, -40.0), Vector2(-10.7, -31.0)]
const TO_BARRACKS: Array[Vector2] = [Vector2(-11.0, -25.0), Vector2(-11.0, -32.0), Vector2(-10.5, -40.5), Vector2(-17.0, -40.5), Vector2(-17.0, -49.0)]
const ROUND_HALL: Array[Vector2] = [Vector2(-17.0, -40.5), Vector2(-10.5, -40.5), Vector2(0.0, -43.0), Vector2(16.0, -43.0), Vector2(16.0, -35.0), Vector2(6.0, -31.0), Vector2(0.0, -31.0)]
const TO_OUTSIDE: Array[Vector2] = [Vector2(0.0, -18.0), Vector2(0.0, 6.0)]
const VISIT_HALL: Array[Vector2] = [Vector2(-11.0, -32.0), Vector2(-10.5, -40.5), Vector2(-17.0, -40.5), Vector2(-17.0, -49.0), Vector2(-17.0, -33.0)]
const VISIT_LIBRARY: Array[Vector2] = [Vector2(4.5, -32.0), Vector2(4.5, -47.0), Vector2(-4.5, -47.0), Vector2(-4.5, -32.0)]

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
	guards.setup(castle, terrain, Layout.is_walkable,
			func(_x: float, _z: float, _r: float) -> bool: return false)
	note("wardens posted in %d ms" % (Time.get_ticks_msec() - began))
	await physics_frame
	await physics_frame

	check(castle.get_art_version(), "the monumental version is the one a new game shows")
	_check_build()
	_check_frame()
	_check_floors()
	_check_walk()
	_check_reach()
	_check_rounds()
	_check_clipping()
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
	var solids: Array[int] = []
	for use_v2: bool in [false, true]:
		title("Building, version %s" % ("B" if use_v2 else "A"))
		castle.set_art_version(use_v2)
		castle.update_cutaway(_out(APPROACH), true)
		var stats := castle.get_stats()
		solids.append(stats.solids)
		note("%d triangles, %d books, %d meshes, %d solids, %d colliders, %d lamps" % [stats.triangles, stats.books,
				stats.meshes, stats.solids, stats.colliders, stats.lamps])
		check(castle.get_art_version() == use_v2 and stats.art_version == use_v2 and stats.v2_loaded, "it is the one asked for")
		check(stats.triangles > 20000 and stats.triangles < 200000, "the citadel is detailed, and under 200k triangles")
		check(stats.books > (500 if use_v2 else 1000), "the library is packed with books")
		for part: String in ["Floor1", "Floor2", "Floor3", "Roof", "Cavern_Floor", "Cavern_Ceiling", "F1_East", "F2_Postern", "F3_Balcony"]:
			check(castle.is_part_shown(part), "%s stands" % part)
		var bounds := _bounds(castle)
		note("bounds %v to %v" % [bounds.position, bounds.end])
		check(bounds.end.y > (55.0 if use_v2 else 24.0) and bounds.end.y < 70.0, "it towers over the bridge (%.1f)" % bounds.end.y)
		var lights := castle.find_children("*", "Light3D", true, false).size() + guards.find_children("*", "Light3D", true, false).size()
		check(lights <= 4, "no more than 4 dynamic lights (%d)" % lights)
		var bad: Array[String] = []
		for node: MeshInstance3D in castle.find_children("*", "MeshInstance3D", true, false):
			if not node.mesh or node.mesh.get_surface_count() == 0 or not node.mesh.get_aabb().is_finite() \
					or not (node.material_override or node.mesh.surface_get_material(0)):
				bad.append(str(node.get_path()))
		check_none(bad, "every mesh has triangles, a paint and sane bounds")
	check(solids[0] == solids[1], "both versions stand on the same stones")
	note("wardens: %d triangles" % guards.get_stats().triangles)


func _check_frame() -> void:
	title("The citadel's own frame")
	check(Castle.CITADEL_ORIGIN == Layout.CITADEL_ORIGIN and is_equal_approx(Castle.CITADEL_YAW, Layout.CITADEL_YAW), "the land and the citadel agree on where it stands")
	var off := 0.0
	for p: Vector3 in [Vector3.ZERO, Vector3(44, 0, -31), Vector3(-44, 7, -40), Vector3(-17, 14, -48)]:
		off = maxf(off, Castle.world_to_local(Castle.local_to_world(p)).distance_to(p))
	check(off < 0.001, "local_to_world and world_to_local undo each other")
	check(Castle.local_to_world(Vector3.ZERO).is_equal_approx(Castle.CITADEL_ORIGIN), "the gate is at the origin")
	var south := Castle.local_to_world(Vector3.BACK) - Castle.CITADEL_ORIGIN
	check(south.x < -0.7 and south.z > 0.7, "and looks south-west")
	var wrong: Array[String] = []
	for door in DOORS:
		var inside: Vector3 = door.sill
		var at := _out(inside)
		if at.distance_to(door.pad) > 0.6:
			wrong.append("%s opens at %v" % [door.id, at])
		for i in 13:
			var here := _out(inside + (door.out as Vector3) * (0.25 * i))
			if not Layout.is_walkable(here.x, here.z) or absf(Layout.get_ground_height(here.x, here.z) - at.y) > 0.25:
				wrong.append("%s: no even ground at %v" % [door.id, here])
	check_none(wrong, "all three ways out join the ground that was levelled for them")


func _check_floors() -> void:
	title("Heights")
	var court := _out(APPROACH)
	check(is_nan(castle.height_at(0.0, 0.0, 2.0)) and is_nan(castle.height_at(court.x, court.z, 2.0)), "outside, the citadel has no height")
	var wrong: Array[String] = []
	for entry: Array in [[Vector3(0, 0, -9), true], [Vector3(-20, 0, -50), true], [Vector3(35, 0, -31), true], [Vector3(-35, 7, -40), true],
			[Vector3(0, 14, -10), true], [Vector3(12, 0, -10), false], [Vector3(35, 0, -40), false], [Vector3(-35, 7, -31), false], [Vector3(0, 0, -56), false]]:
		var at := _out(entry[0])
		if castle.contains_xz(at.x, at.z) != entry[1]:
			wrong.append("%v" % entry[0])
	check_none(wrong, "contains_xz covers the halls, the cavern, both tunnels and the overlook, and no more")
	for i in range(1, 4):
		var at := _out(Vector3(3.0, Castle.FLOOR_Y[i], -43.0))
		check(is_equal_approx(at.y, WORLD_Y[i]) and absf(castle.height_at(at.x, at.z, at.y) - WORLD_Y[i]) < 0.001, "floor %d is at %.1f" % [i, WORLD_Y[i]])
		check(castle.current_floor_for(at) == i, "and is known as floor %d" % i)
	for entry: Array in [["the gate", Vector3(0, 0, -0.02), 2.0, 0], ["half way in", Vector3(0, 1, -9), 3.0, 0], ["the top of the cavern", Vector3(0, 2, -17.98), 4.0, 0],
			["the top of the ramp", Vector3(0, 2, -18.02), 4.0, 1], ["half way down", Vector3(0, 1, -22), 3.0, 1], ["the foot of the ramp", Vector3(0, 0, -25.98), 2.0, 1],
			["the east tunnel", Vector3(43.9, 0, -31), 2.0, 1], ["the north tunnel", Vector3(-43.9, 7, -40), 9.0, 2], ["the overlook", Vector3(0, 14, -6), 16.0, 3],
			["the hidden vault", Vector3(18, 7, -24), 9.0, 2], ["the restricted vault", Vector3(-17, 14, -48), 16.0, 3]]:
		var at := _out(entry[1])
		var y := castle.height_at(at.x, at.z, at.y)
		check(absf(y - entry[2]) < 0.02 and castle.current_floor_for(at) == entry[3], "%s is at %.1f, floor %d" % [entry[0], entry[2], entry[3]])
	var under := _out(Vector3(-35.0, 1.0, -40.0))
	check(is_nan(castle.height_at(under.x, under.z, under.y)) and castle.is_walkable_at(under.x, under.z, under.y), "under the north tunnel the terrain carries the walker")
	check(castle.get_floor_label(0) == "" and castle.get_floor_label(1) == "Bastion · Ground Floor — Grand Hall & Barracks"
			and castle.get_floor_label(2) == "Bastion · 2nd Floor — Grand Arcane Library"
			and castle.get_floor_label(3) == "Bastion · 3rd Floor — Oracle Sanctum & Vault" and castle.get_floor_label(9) == "",
			"every floor has its label")


# Walking

func _check_walk() -> void:
	title("The long walk")
	var spot := _out(APPROACH)
	spot.y = terrain(spot.x, spot.z)
	spot = _walk("over the terrace and through the gatehouse arch", spot, TO_GATE, 0)
	check(absf(spot.y - 2.0) < 0.15, "the arch stands at 2.0 (%.2f)" % spot.y)
	spot = _walk("up through the cavern", spot, THROUGH_CAVERN, 0)
	check(absf(spot.y - 4.0) < 0.05, "which climbs to 4.0 (%.2f)" % spot.y)
	spot = _walk("down the ramp into the grand hall", spot, TO_HALL, 1)
	check(absf(spot.y - 2.0) < 0.01, "and that is at 2.0 again")
	spot = _walk("along the east tunnel and out", spot, TO_EAST, 0)
	check(absf(spot.y - 2.0) < 0.25, "onto the ground at 2.0 (%.2f)" % spot.y)
	spot = _walk("back into the hall and to the west stair", spot, FROM_EAST + TO_STAIR_1, 1)
	spot = _walk("up the west spiral", spot, _spiral(0, true), 2)
	spot = _walk("into the library", spot, LIBRARY, 2)
	spot = _walk("into the hidden vault", spot, TO_SECRET, 2)
	check(_is_in(Castle.SECRET, spot), "that is inside the hidden vault")
	spot = _walk("out of it, along the north tunnel and outside", spot, FROM_SECRET + TO_POSTERN, 0)
	check(absf(spot.y - 9.0) < 0.25, "onto the ground at 9.0 (%.2f)" % spot.y)
	spot = _walk("back in and to the east stair", spot, FROM_POSTERN + TO_STAIR_2, 2)
	spot = _walk("up the east spiral", spot, _spiral(1, true), 3)
	spot = _walk("around the orb", spot, SANCTUM, 3)
	spot = _walk("into the restricted vault", spot, TO_VAULT, 3)
	check(castle.is_in_protected_zone(spot) and castle.is_in_restricted_vault(spot), "the vault knows it is entered")
	spot = _walk("out onto the overlook", spot, FROM_VAULT + TO_OVERLOOK, 3)
	check(_is_in(Castle.BALCONY, spot) and is_equal_approx(spot.y, 16.0), "that is the overlook, at 16.0")
	spot = _walk("back to the east stair", spot, FROM_OVERLOOK, 3)
	spot = _walk("down the east spiral", spot, _spiral(1, false), 2)
	spot = _walk("across the library", spot, ACROSS_LIBRARY, 2)
	spot = _walk("down the west spiral", spot, _spiral(0, false), 1)
	spot = _walk("into the barracks", spot, TO_BARRACKS, 1)
	spot = _walk("round the hall", spot, ROUND_HALL, 1)
	spot = _walk("and out by the gate", spot, TO_OUTSIDE, 0)
	check(absf(spot.y - terrain(spot.x, spot.z)) < 0.01, "and stands on the terrain")


## Walks from point to point in short steps, and holds every step to the rules. The way is
## counted in the citadel's own frame.
func _walk(what: String, from: Vector3, way: Array[Vector2], ends_on: int) -> Vector3:
	var spot := from
	var steps := 0
	var steepest := 0.0
	var wrong: Array[String] = []
	for goal in way:
		var start := _flat(spot)
		var count := maxi(ceili(start.distance_to(goal) / PACE), 1)
		for i in range(1, count + 1):
			var at := start.lerp(goal, float(i) / count)
			var next := _out(Vector3(at.x, 0.0, at.y))
			var y := ground(next.x, next.z, spot.y)
			steps += 1
			if castle.contains_xz(next.x, next.z):
				if not castle.is_walkable_at(next.x, next.z, spot.y):
					wrong.append("not walkable at (%.2f, %.2f, %.2f)" % [at.x, spot.y - 2.0, at.y])
			elif not Layout.is_walkable(next.x, next.z):
				wrong.append("no footing outside at (%.2f, %.2f)" % [at.x, at.y])
			if castle.is_blocked_at(next.x, next.z, BODY, spot.y):
				wrong.append("blocked at (%.2f, %.2f, %.2f)" % [at.x, spot.y - 2.0, at.y])
			if absf(y - spot.y) > STEP_UP:
				wrong.append("a step of %.2f at (%.2f, %.2f)" % [y - spot.y, at.x, at.y])
			steepest = maxf(steepest, absf(y - spot.y))
			spot = Vector3(next.x, y, next.z)
			if guards_walk:
				var dt := PACE / WALK_SPEED
				castle.step(dt, spot, false)
				guards.step(dt, spot, castle.current_floor_for(spot))
	if castle.current_floor_for(spot) != ends_on:
		wrong.append("ended on floor %d at %v" % [castle.current_floor_for(spot), Castle.world_to_local(spot)])
	check_none(wrong, "%s: %d steps, steepest %.2f m" % [what, steps, steepest])
	return spot


## Three quarters round a spiral stair, with the way on and off at either end.
func _spiral(which: int, up: bool) -> Array[Vector2]:
	var stair := Castle.STAIRS[which]
	var centre := Vector2(stair.x, stair.z)
	var way: Array[Vector2] = [centre + Vector2(3.6, 2.6), centre + Vector2(2.1, 0.9)]
	for i in 37:
		way.append(centre + Vector2.from_angle(-Castle.CLIMB * i / 36.0) * 2.1)
	way.append(centre + Vector2(1.6, 1.9))
	way.append(centre + Vector2(3.6, 2.6))
	if not up:
		way.reverse()
	return way


## Spreads over everything a wizard can walk to from the gate, floors and all. It goes no
## further than the doorsteps.
func _check_reach() -> void:
	title("What can be reached")
	var gate := _out(Vector3(0.0, 0.0, 0.5))
	var seen := {_key(Vector3(0.0, 0.0, 0.5)): true}
	var spots: Array[Vector3] = [Vector3(0.0, 0.0, 0.5)]        # in the citadel's own frame
	var at := 0
	var drops: Array[String] = []
	var astray: Array[String] = []
	var doors := {}
	while at < spots.size():
		var spot := spots[at]
		at += 1
		for way: Vector2 in [Vector2(GRID, 0), Vector2(-GRID, 0), Vector2(0, GRID), Vector2(0, -GRID)]:
			var to := Vector3(spot.x + way.x, spot.y, spot.z + way.y)
			var next := _out(to)
			if castle.is_blocked_at(next.x, next.z, BODY, next.y):
				continue
			var y := ground(next.x, next.z, next.y)
			if absf(y - next.y) > STEP_UP:
				if next.y - y > 1.0:
					drops.append("(%.2f, %.2f, %.2f)" % [spot.x, spot.y, spot.z])
				continue
			if castle.contains_xz(next.x, next.z):
				if not castle.is_walkable_at(next.x, next.z, next.y):
					continue
			else:
				var door := _door_at(to)
				if door == "":
					astray.append("%v" % to)
				else:
					doors[door] = true
				if door == "" or _beyond(to) > 1.2:
					continue
			to.y = y - gate.y
			if not seen.has(_key(to)):
				seen[_key(to)] = true
				spots.append(to)
	var room: Array[float] = [0.0, 0.0, 0.0, 0.0]
	for i in spots.size():
		spots[i] = _out(spots[i])
		room[castle.current_floor_for(spots[i])] += GRID * GRID
	note("open floor: %.0f, %.0f and %.0f square metres, and %.0f in the cavern and outside" % [room[1], room[2], room[3], room[0]])
	check(room[1] > 900.0 and room[2] > 900.0 and room[3] > 900.0, "all three floors have room to roam")
	check(doors.size() == 3, "all three doors lead outside %s" % [doors.keys()])
	check_none(drops, "no floor, stair, tunnel or overlook has an unguarded drop")
	check_none(astray, "nobody walks out through a wall")
	var missed: Array[String] = []
	for chest in castle.get_chest_anchors():
		if not _is_near(spots, chest.pos, 1.2):
			missed.append(chest.id)
	for crystal in castle.get_crystal_anchors():
		if not _is_near(spots, crystal.pos, 1.2):
			missed.append(crystal.id)
	for entry in castle.get_lore_entries():
		if not _is_near(spots, Vector3(entry.pos.x, WORLD_Y[entry.floor], entry.pos.z), 1.5):
			missed.append(entry.id)
	check_none(missed, "every chest, crystal and page can be walked to")


## The door a spot lies just outside of, if any.
func _door_at(p: Vector3) -> String:
	for door in DOORS:
		var off: Vector3 = p - door.sill
		var out: Vector3 = door.out
		if absf(off.y) < 0.6 and off.dot(out) > -0.1 and absf(off.dot(out.cross(Vector3.UP))) < door.half:
			return door.id
	return ""


func _beyond(p: Vector3) -> float:
	var least := INF
	for door in DOORS:
		least = minf(least, maxf((p - door.sill).dot(door.out), 0.0) + absf(p.y - door.sill.y) + maxf(absf((p - door.sill).dot((door.out as Vector3).cross(Vector3.UP))) - door.half, 0.0))
	return least


func _check_rounds() -> void:
	title("Rounds")
	var stuck: Array[String] = []
	var posted: Array[int] = [0, 0, 0, 0]
	for beat in castle.get_guard_beats():
		posted[beat.floor] += 1
		for spot in _round_of(beat):
			if castle.is_blocked_at(spot.x, spot.z, Guards.BODY_R, spot.y) or absf(ground(spot.x, spot.z, spot.y) - spot.y) > 0.05 \
					or castle.current_floor_for(spot) != beat.floor or not is_equal_approx(spot.y, WORLD_Y[beat.floor]):
				stuck.append("%s near %v" % [beat.id, Castle.world_to_local(spot)])
	check_none(stuck, "every warden's round is clear and level")
	check(posted == [0, 2, 1, 2], "two wardens on the ground floor, one in the library, two above")


## Every tenth of a metre of a warden's round.
func _round_of(beat: Dictionary) -> Array[Vector3]:
	var spots: Array[Vector3] = []
	var route: Array = beat.route
	for i in route.size():
		var from: Vector3 = route[i]
		var to: Vector3 = route[(i + 1) % route.size()]
		var count := maxi(ceili(from.distance_to(to) / 0.1), 1)
		for j in count:
			spots.append(from.lerp(to, float(j) / count))
	return spots


## Solids are only a stand-in for the furniture. This holds the rounds and the treasure
## against the triangles themselves.
func _check_clipping() -> void:
	title("Nothing stands in the furniture")
	for use_v2: bool in [true, false]:
		castle.set_art_version(use_v2)
		castle.update_cutaway(_out(APPROACH), true)
		var cuts := _cut_furniture()
		var wrong: Array[String] = []
		for p: Vector3 in [Vector3(9.3, 0, -38), Vector3(3.2, 0, -51), Vector3(-17, 7, -36), Vector3(-11, 14, -48)]:
			_probe(cuts, "", _out(p), 0.5, wrong)
		check(wrong.size() == 4, "it finds a pillar, the hearth, a shelf and the vault bars")
		wrong.clear()
		for beat in castle.get_guard_beats():
			for spot in _round_of(beat):
				_probe(cuts, beat.id, spot, 0.35, wrong)
		check_none(wrong, "version %s: no warden's round touches a mesh" % ("B" if use_v2 else "A"))
		wrong.clear()
		for chest in castle.get_chest_anchors():
			_probe(cuts, chest.id, chest.pos, 0.4, wrong)
		for crystal in castle.get_crystal_anchors():
			_probe(cuts, crystal.id, crystal.pos, 0.3, wrong)
		check_none(wrong, "and every chest and crystal has room")
	castle.set_art_version(true)


## Where the visible meshes cross a few heights between shin and shoulder, by floor and by
## square metre: lists of flat segments in the citadel's own frame.
func _cut_furniture() -> Dictionary:
	var cuts := {}
	for node: MeshInstance3D in castle.find_children("*", "MeshInstance3D", true, false):
		if not node.is_visible_in_tree() or not node.mesh or String(node.get_path()).contains("Star"):
			continue
		var xf := Castle.world_to_local(Vector3.ZERO)
		var place := Transform3D(Basis(Vector3.UP, -Castle.CITADEL_YAW), xf) * node.global_transform
		for i in node.mesh.get_surface_count():
			var arrays := node.mesh.surface_get_arrays(i)
			var points: PackedVector3Array = place * (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array)
			var index := PackedInt32Array()
			if arrays[Mesh.ARRAY_INDEX] != null:
				index = arrays[Mesh.ARRAY_INDEX]
			var count := index.size() if index else points.size()
			for j in range(0, count - 2, 3):
				if index:
					_cut(cuts, points[index[j]], points[index[j + 1]], points[index[j + 2]])
				else:
					_cut(cuts, points[j], points[j + 1], points[j + 2])
	return cuts


func _cut(cuts: Dictionary, a: Vector3, b: Vector3, c: Vector3) -> void:
	var low := minf(a.y, minf(b.y, c.y))
	var high := maxf(a.y, maxf(b.y, c.y))
	for level in range(1, 4):
		var base := Castle.FLOOR_Y[level]
		if low > base + 1.6 or high < base + 0.2:
			continue
		for y: float in [0.22, 0.41, 0.61, 0.83, 1.07, 1.31, 1.53]:
			y += base
			if y <= low or y >= high:
				continue
			var ends: Array[Vector2] = []
			for edge: Array in [[a, b], [b, c], [c, a]]:
				var p: Vector3 = edge[0]
				var q: Vector3 = edge[1]
				if (p.y - y) * (q.y - y) < 0.0:
					var cross := p.lerp(q, (y - p.y) / (q.y - p.y))
					ends.append(Vector2(cross.x, cross.z))
			if ends.size() < 2:
				continue
			var box := Rect2(ends[0], Vector2.ZERO).expand(ends[1]).grow(0.45)
			for j in range(floori(box.position.y), floori(box.end.y) + 1):
				for i in range(floori(box.position.x), floori(box.end.x) + 1):
					var key := Vector3i(i, level, j)
					if not cuts.has(key):
						cuts[key] = []
					cuts[key].append(ends)


func _probe(cuts: Dictionary, what: String, spot: Vector3, radius: float, wrong: Array[String]) -> void:
	var p := Castle.world_to_local(spot)
	var at := Vector2(p.x, p.z)
	for ends: Array in cuts.get(Vector3i(floori(p.x), castle.current_floor_for(spot), floori(p.z)), []):
		if Geometry2D.get_closest_point_to_segment(at, ends[0], ends[1]).distance_to(at) < radius:
			wrong.append("%s at (%.1f, %.1f)" % [what, p.x, p.z])
			return


func _is_near(spots: Array[Vector3], goal: Vector3, reach: float) -> bool:
	for spot in spots:
		if absf(spot.y - goal.y) < 0.3 and Vector2(spot.x - goal.x, spot.z - goal.z).length() <= reach:
			return true
	return false


func _is_in(area: Rect2, spot: Vector3) -> bool:
	return area.has_point(_flat(spot))


func _key(spot: Vector3) -> Vector3i:
	return Vector3i(roundi(spot.x / GRID), roundi(spot.y / 0.5), roundi(spot.z / GRID))


# Walls

func _check_walls() -> void:
	title("Walls")
	var ajar: Array[String] = []
	for entry: Array in [["west wall", -23.1, 0.0, -22.0], ["north wall", 6.0, 0.0, -54.1], ["hall pillar", 8.6, 0.0, -38.0], ["hearth", 1.5, 0.0, -50.0],
			["barracks partition", -12.0, 0.0, -45.0], ["bunk", -20.0, 0.0, -37.0], ["armory rack", 20.0, 0.0, -46.0], ["stair column", -16.0, 3.5, -27.0],
			["cavern wall", 6.6, 1.0, -9.0], ["other cavern wall", -6.6, 1.0, -9.0], ["mountain flank", 7.4, 1.0, -9.0],
			["east tunnel wall", 34.0, 0.0, -28.2], ["other east tunnel wall", 34.0, 0.0, -33.8],
			["shelf", 0.0, 7.0, -53.5], ["library stack", -17.0, 7.0, -36.0], ["hidden vault wall", 13.0, 7.0, -24.0], ["stair railing", -19.6, 7.0, -27.0],
			["north tunnel wall", -34.0, 7.0, -37.2], ["other north tunnel wall", -34.0, 7.0, -42.8],
			["dais", 0.0, 14.0, -38.0], ["study wall", 12.0, 14.0, -26.0], ["vault bars", -11.0, 14.0, -48.0], ["vault rope", -21.0, 14.0, -42.0],
			["overlook parapet", 0.0, 14.0, -5.3], ["overlook side", 4.7, 14.0, -12.0], ["other overlook side", -4.7, 14.0, -12.0], ["upper stair railing", 16.0, 14.0, -50.6]]:
		var at := _out(Vector3(entry[1], entry[2], entry[3]))
		if not castle.is_blocked_at(at.x, at.z, BODY, at.y):
			ajar.append(entry[0])
	check_none(ajar, "walls, pillars, shelves, bunks, bars and parapets block")
	var shut: Array[String] = []
	for entry: Array in [["gatehouse arch", 0.0, 0.0, -0.3], ["cavern mouth", 0.0, 2.0, -18.0], ["east arch", 23.0, 0.0, -31.0], ["barracks door", -12.0, 0.0, -40.5],
			["postern", -23.0, 7.0, -40.0], ["hidden doorway", 17.5, 7.0, -30.0], ["overlook door", 0.0, 14.0, -18.0], ["vault threshold", -17.0, 14.0, -42.0]]:
		var at := _out(Vector3(entry[1], entry[2], entry[3]))
		if castle.is_blocked_at(at.x, at.z, BODY, at.y):
			shut.append(entry[0])
	check_none(shut, "all doors stand open")
	var stack := _out(Vector3(-17.0, 7.0, -36.0))
	check(castle.is_blocked_at(stack.x, stack.z, BODY, 9.0) and not castle.is_blocked_at(stack.x, stack.z, BODY, 16.0), "a wall only blocks on its own floor")
	check(castle.solid_hit(_out(Vector3(0, 1.7, 8)), _out(Vector3(0, 3.0, -14))) == 1.0, "a sight line passes the gate")
	check(castle.ray_blocked(_out(Vector3(9, 1.7, 10)), _out(Vector3(9, 1.7, -14))), "and stops at the wall beside it")
	check(castle.ray_blocked(_out(Vector3(-17, 1.5, -45)), _out(Vector3(-7, 1.5, -45))) and not castle.ray_blocked(_out(Vector3(-17, 1.5, -40.5)), _out(Vector3(-7, 1.5, -40.5))),
			"a bolt stops at the barracks partition, and flies through its door")
	var hit := castle.solid_hit(_out(Vector3(3, 1, -43)), _out(Vector3(3, 9, -43)))
	check(absf(hit * 8.0 - 5.7) < 0.1, "the hall is closed above at 6.7 (%.2f)" % (hit * 8.0 + 1.0))
	var space := root.world_3d.direct_space_state
	var differ: Array[String] = []
	for line: Array in [[Vector3(9, 1.7, 10), Vector3(9, 1.7, -14)], [Vector3(0, 1.7, 8), Vector3(0, 3.0, -14)], [Vector3(0, 3.5, -9), Vector3(9, 3.5, -9)],
			[Vector3(0, 3, -9), Vector3(0, 14, -9)], [Vector3(-17, 1.5, -45), Vector3(-7, 1.5, -45)], [Vector3(34, 1.5, -31), Vector3(34, 1.5, -24)],
			[Vector3(-34, 8.5, -40), Vector3(-34, 8.5, -47)], [Vector3(3, 1, -43), Vector3(3, 9, -43)], [Vector3(3, 8, -34), Vector3(-17, 8.4, -36)],
			[Vector3(3, 15.5, -42), Vector3(3, 15.5, -58)], [Vector3(3, 15.5, -42), Vector3(3, 26, -42)], [Vector3(4, 8.5, -24), Vector3(18, 8.5, -24)]]:
		var from := _out(line[0])
		var to := _out(line[1])
		var ray := space.intersect_ray(PhysicsRayQueryParameters3D.create(from, to))
		var far := from.distance_to(to)
		var by_body: float = from.distance_to(ray.position) / far if ray else 1.0
		var by_castle := castle.solid_hit(from, to)
		if absf(by_body - by_castle) * far > 0.35:
			differ.append("%v to %v: %.2f and %.2f m" % [line[0], line[1], by_body * far, by_castle * far])
	check_none(differ, "physics rays and solid_hit agree")


func _check_cutaway() -> void:
	var spots: Array[Vector3] = [_out(APPROACH), _out(Vector3(0, 0, -31)), _out(Vector3(3, 7, -41)), _out(Vector3(4, 14, -33))]
	var cavern := _out(Vector3(0, 1, -9))
	for use_v2: bool in [false, true]:
		title("Cutaway, version %s" % ("B" if use_v2 else "A"))
		castle.set_art_version(use_v2)
		for i in 4:
			castle.update_cutaway(spots[i], false)
			var right := castle.is_part_shown("Roof") == (i == 0)
			for j in range(1, 4):
				right = right and castle.is_part_shown("Floor%d" % j) == (i == 0 or j <= i)
			if i > 0:
				right = right and not castle.is_part_shown("%d/Ceiling" % i) and castle.is_part_shown("%d/Base" % i)
			check(right, "from above, %s" % ("the citadel is whole from outside" if i == 0 else "floor %d is open and all over it is gone" % i))
			castle.update_cutaway(spots[i], true)
			check(_is_whole(), "in first person, ceilings and roof stay (%s)" % ("outside" if i == 0 else "floor %d" % i))
		castle.update_cutaway(cavern, false)
		check(castle.is_part_shown("Cavern_Floor") and castle.is_part_shown("Floor1") and not castle.is_part_shown("Cavern_Ceiling")
				and not castle.is_part_shown("Roof") and not castle.is_part_shown("Floor2") and not castle.is_part_shown("F3_Balcony"), "from above, the cavern is open too")
		castle.update_cutaway(cavern, true)
		check(_is_whole(), "and closed in first person")
	castle.step(TICK, spots[2], false)
	check(not castle.is_part_shown("Floor3") and castle.is_part_shown("Floor2"), "step() keeps the cutaway up to date")
	guards.step(TICK, spots[2], 2)
	check(_wardens_shown() == [true, true, true, false, false], "the wardens of a hidden floor are hidden with it")
	castle.step(TICK, spots[2], true)
	guards.step(TICK, spots[2], 2)
	check(not _wardens_shown().has(false), "and are back in first person")


func _is_whole() -> bool:
	var whole := true
	for part: String in ["Roof", "Cavern_Ceiling", "Cavern_Walls/E", "Cavern_Walls/W", "Ext_Front", "Ext_Rear", "Massif_East", "Massif_North", "Massif_Crown", "F3_Balcony"]:
		whole = whole and castle.is_part_shown(part)
	for j in range(1, 4):
		for part: String in ["Base", "Tall", "Ceiling", "WallN", "WallE", "WallS", "WallW"]:
			whole = whole and castle.is_part_shown("%d/%s" % [j, part])
	return whole


func _check_lights() -> void:
	title("Light and life")
	var most := 0
	var dark: Array[String] = []
	for use_v2: bool in [false, true]:
		castle.set_art_version(use_v2)
		for p: Vector3 in [Vector3(0, 1, -9), Vector3(0, 0, -31), Vector3(3, 7, -41), Vector3(18, 7, -24), Vector3(4, 14, -33), Vector3(-17, 14, -48), Vector3(0, 0, 0.5)]:
			for i in 240:
				castle.step(TICK, _out(p), false)
				most = maxi(most, castle.get_stats().lights_lit)
			if castle.get_stats().lights_lit == 0:
				dark.append("%v in version %s" % [p, "B" if use_v2 else "A"])
	check(most <= 4, "never more than 4 lamps burn (%d)" % most)
	check_none(dark, "there is light in the cavern and on every floor")
	var ring := castle.find_child("Ring1", true, false) as Node3D
	var orb := castle.find_child("Oracle1", true, false).get_node("Orb") as Node3D
	var ring_was := ring.basis
	var orb_was := orb.position
	for i in 60:
		castle.step(TICK, _out(Vector3(4, 14, -33)), true)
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
		note("%s at %v, floor %d" % [entry.id, entry.pos, entry.floor])
		var stand := Vector3(entry.pos.x + 0.4, WORLD_Y[LORE_FLOORS[i]], entry.pos.z)
		var found := castle.get_nearest_lore(stand)
		if entry.title != LORE_TITLES[i] or entry.floor != LORE_FLOORS[i] or found.get("id", "") != entry.id or found.get("pos") != entry.pos \
				or not found.has_all(["id", "title", "speaker", "body", "pos", "floor"]) or (entry.body as String).length() < 60:
			wrong.append("%s: %s" % [entry.id, entry.title])
	check_none(wrong, "each is on its floor, and is found by standing at it")
	check(castle.get_nearest_lore(_out(Vector3(3, 7, -43))).is_empty(), "nothing to read in the middle of the library")
	check(castle.get_nearest_lore(entries[0].pos + Vector3.UP * 5.8).get("id", "") != "lore_charter", "no reading through the floor")
	check(castle.find_children("Oracle?", "Node3D", true, false).size() == 2 and castle.get_stats().oracles == 2,
			"two robed Oracles stand by the orb")
	var dais := castle.get_dais_pos()
	var oracles := castle.get_oracle_spots()
	note("dais at %v, Oracles at %v and %v" % [dais, oracles[0], oracles[1]])
	check(dais.is_equal_approx(_out(Vector3(0, 14, -38))) and is_equal_approx(dais.y, 16.0), "the orb floats over the middle of the compass")
	check(oracles.size() == 2 and oracles.all(func(at: Vector3) -> bool:
		return at.distance_to(dais) < 4.0 and at.distance_to(dais) > Castle.DAIS_R and castle.current_floor_for(at) == 3), "and each Oracle beside it")


func _check_treasure() -> void:
	title("Treasure")
	var wrong: Array[String] = []
	var chests := castle.get_chest_anchors()
	for i in chests.size():
		var chest := chests[i]
		var here: Vector3 = chest.pos
		note("%s at %v" % [chest.id, here])
		if CHESTS.get(chest.id, []) != [chest.floor, chest.tier, chest.protected] or (chest.label as String).is_empty() \
				or castle.current_floor_for(here) != chest.floor or not is_equal_approx(here.y, WORLD_Y[chest.floor]) \
				or castle.is_blocked_at(here.x, here.z, 0.36, here.y) or castle.get_chest_spots()[i] != here:
			wrong.append(chest.id)
		var front := here + Vector3(sin(chest.yaw), 0, cos(chest.yaw)) * 1.0
		if castle.is_blocked_at(front.x, front.z, BODY, front.y):
			wrong.append("%s opens onto a wall" % chest.id)
		if chest.protected != castle.is_in_protected_zone(here) or chest.protected != castle.is_in_restricted_vault(here):
			wrong.append("%s and the vault disagree" % chest.id)
		if chest.id == "castle_f2_secret" and not _is_in(Castle.SECRET, here):
			wrong.append("%s is not hidden" % chest.id)
	check(chests.size() == 5 and castle.get_chest_spots().size() == 5, "five chests")
	check_none(wrong, "each has its floor, tier, seal and room to stand")
	var tiers := {}
	var bad: Array[String] = []
	for crystal in castle.get_crystal_anchors():
		note("%s at %v" % [crystal.id, crystal.pos])
		tiers[crystal.tier] = crystal.floor
		if castle.is_blocked_at(crystal.pos.x, crystal.pos.z, 0.3, crystal.pos.y) or castle.current_floor_for(crystal.pos) != crystal.floor \
				or not castle.get_crystal_spots().has(crystal.pos):
			bad.append(crystal.id)
	check(tiers == {"aetherite": 2, "voidglass": 3, "astral_heart": 3}, "aetherite in the library, voidglass and an astral heart above")
	check_none(bad, "the crystals stand clear")
	var zones := castle.get_protected_zones()
	check(zones.size() == 1 and zones[0].floor == 3 and is_equal_approx(zones[0].y, 16.0) and zones[0].corners[2].is_equal_approx(_out(Vector3(-11, 14, -42))), "one vault is sealed")
	note("its corners %s" % str(zones[0].corners))
	check(not castle.is_in_restricted_vault(_out(Vector3(-17, 14, -41.5))) and castle.is_in_restricted_vault(_out(Vector3(-17, 14, -42.5)))
			and not castle.is_in_restricted_vault(_out(Vector3(-17, 7, -48))), "from the rope inward, and on its own floor only")


# Wardens

func _check_peace() -> void:
	title("Wardens at peace")
	_calm()
	var stats := guards.get_stats()
	check(stats.guards == 5 and _hp() == [3, 3, 3, 4, 4], "five wardens, and the two of the vault are tougher")
	var were: Array = stats.positions
	guards_walk = true
	var spot := _out(APPROACH)
	spot.y = terrain(spot.x, spot.z)
	spot = _walk("a visitor strolls through cavern, hall and barracks", spot, TO_GATE + THROUGH_CAVERN + TO_HALL + VISIT_HALL, 1)
	_walk("climbs, and strolls through library and hidden vault", spot,
			TO_STAIR_1 + _spiral(0, true) + LIBRARY + TO_SECRET + FROM_SECRET + VISIT_LIBRARY, 2)
	guards_walk = false
	stats = guards.get_stats()
	check(_count_in("NEUTRAL_PATROL") == 5, "all five are still neutral")
	check(stats.swings == 0 and hits.is_empty() and stats.warnings == 0 and not guards.is_faction_hostile(), "no blow, no warning, no grudge")
	check(_count_told("greet") > 0 and _count_told("greet") == alerts.size(), "only greetings were spoken (%d)" % alerts.size())
	var moved: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0]
	var strayed: Array[String] = []
	for i in 80:
		_live(1.0, Vector3(0, 2, 20), 0)
		var beats := castle.get_guard_beats()
		for j in 5:
			var at: Vector3 = guards.get_stats().positions[j]
			moved[j] = maxf(moved[j], at.distance_to(were[j]))
			if castle.is_blocked_at(at.x, at.z, BODY, at.y) or castle.current_floor_for(at) != beats[j].floor or absf(at.y - WORLD_Y[beats[j].floor]) > 0.05:
				strayed.append("%s at %v" % [beats[j].id, Castle.world_to_local(at)])
	check(moved.min() > 1.0, "they walk their rounds")
	check_none(strayed, "on their own floors, and through nothing")


func _check_vault() -> void:
	title("A visitor in the vault")
	_calm()
	var vault := _out(VAULT)
	_live(20.0, vault, 3)
	var warned := _count_told("warn")
	check(warned >= 2 and warned <= 5, "lingering draws warnings, spaced out (%d in 20 s)" % warned)
	check(_state(3) == "SUSPICIOUS_WARN" and _state(4) == "SUSPICIOUS_WARN", "both vault wardens watch the visitor")
	check(_count_in("NEUTRAL_PATROL") == 3, "the rest go on with their rounds")
	check(guards.get_stats().swings == 0 and hits.is_empty() and not guards.is_faction_hostile(), "and nobody attacks")
	var warden := guards.find_child("VaultWest", true, false) as Node3D
	var way := vault - warden.position
	check(Vector3(sin(warden.rotation.y), 0, cos(warden.rotation.y)).dot(way.normalized()) > 0.95, "the warden faces the visitor")
	_live(3.0, _out(SANCTUM_EDGE), 3)
	check(_count_in("NEUTRAL_PATROL") == 5, "stepping back settles it")


func _check_theft() -> void:
	title("Theft")
	_calm()
	var chest := castle.get_chest_anchors()[4]
	var thief: Vector3 = chest.pos + _way(Vector3(-0.6, 0.0, 0.9))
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
	_live(4.0, _out(SANCTUM_EDGE), 3)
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
		_live(TICK, _out(HALL), 1)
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
		_live(TICK, _out(Vector3(-9.5, 0.0, -46.0)), 1)
		seconds += TICK
		for spot: Vector3 in guards.get_stats().positions:
			if castle.is_blocked_at(spot.x, spot.z, BODY, spot.y):
				crossed.append("(%.1f, %.1f)" % [spot.x, spot.z])
	check(not hits.is_empty(), "a warden finds the way round out of the barracks (%.1f s)" % seconds)
	check_none(crossed, "without walking through anything")
	var before := hits.size()
	_live(25.0, _out(SANCTUM_EDGE), 3)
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
	check(guards.report_theft(post + _way(Vector3(0, 0, -14.5)), 1, "a gold cup") == 0 and not guards.was_last_theft_witnessed(), "with no warden within 14 m nobody notices")
	check(alerts.is_empty() and not guards.is_faction_hostile() and guards.get_stats().hostile == 0, "nobody is told, nobody turns")
	check(guards.get_stats().thefts == 1, "though it is on record")
	check((guards.report_theft(post, 0) > 0) == guards.was_last_theft_witnessed(), "the answer and the record agree")
	_calm()
	check(guards.report_theft(post + _way(Vector3(0, 0, -13.5)), 1) >= 1 and guards.was_last_theft_witnessed(), "13.5 m from one it is seen")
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
	var vault := _out(VAULT)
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
	_live(TICK, post + _way(Vector3(0, 0, -12.3)), 1)
	check(_state(1) == "NEUTRAL_PATROL" and not guards.is_faction_hostile(), "12.3 m off they are not known")
	_live(TICK, post + _way(Vector3(0, 7, -9)), 2)
	check(_state(1) == "NEUTRAL_PATROL", "nor on another floor")
	_calm()
	_live(TICK, post + _way(Vector3(0, 0, -11.7)), 1)
	check(_state(1) == "HOSTILE_CHASE" and guards.is_faction_hostile() and _count_told("hostile") == 1, "11.7 m off they are, and told so once")
	var wait := 0.0
	while hits.is_empty() and wait < 15.0:
		_live(TICK, _out(HALL), 1)
		wait += TICK
	check(not hits.is_empty() and _count_told("greet") == 0, "and attacked, without a greeting (%.1f s)" % wait)
	_calm()
	_live(TICK, post + _way(Vector3(0, 0, -4)), 1)
	check(_state(1) == "HOSTILE_CHASE" and guards.get_stats().wanted, "reset() is no pardon")
	guards.set_reputation_state(false, false)
	check(not guards.is_faction_hostile() and guards.get_stats().hostile == 0 and _count_in("NEUTRAL_PATROL") == 5, "paying the fine is")
	hits.clear()
	_live(10.0, _out(HALL), 1)
	check(hits.is_empty() and _count_in("NEUTRAL_PATROL") == 5, "and it holds")

	_calm()
	guards.set_reputation_state(true, true)
	_live(3.0, _out(VAULT), 3)
	check(_state(3) != "NEUTRAL_PATROL" and guards.is_faction_hostile() and _count_told("warn") == 0 and _count_told("greet") == 0,
		"wanted counts for more than trusted")
	guards.set_reputation_state(false, true)
	_live(3.0, _out(VAULT), 3)
	check(_count_in("NEUTRAL_PATROL") == 5 and _count_told("warn") == 0, "and once cleared the trust is back")
	guards.set_reputation_state(false, false)
	_calm()


func _check_spells() -> void:
	title("Snare and nova")
	_calm()
	var warden: Guards.Warden = guards._wardens[1]
	var post := warden.position
	check(guards.apply_snare(post + Vector3(0, 7, 0), 3.0, 1.0) == 0 and guards.apply_nova(post + Vector3(0, 7, 0), 3.0, 1, 2.0) == 0, "a floor between keeps a warden safe")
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
					or castle.is_blocked_at(one.position.x, one.position.z, BODY, one.position.y) or absf(one.position.y - stood.y) > (0.5 if i == 0 else 0.05):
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


# Between the citadel's own frame and the world

func _out(p: Vector3) -> Vector3:
	return Castle.local_to_world(p)


## A direction, turned like the citadel.
func _way(p: Vector3) -> Vector3:
	return Castle.local_to_world(p) - Castle.CITADEL_ORIGIN


func _flat(spot: Vector3) -> Vector2:
	var p := Castle.world_to_local(spot)
	return Vector2(p.x, p.z)


# The land outside

func terrain(x: float, z: float) -> float:
	return Layout.get_ground_height(x, z)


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
