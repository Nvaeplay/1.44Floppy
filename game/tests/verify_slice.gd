extends SceneTree
## Headless check of the whole slice. Plays the room through main.step(), the
## same entry point the physics tick uses.
##
##     godot --headless --path game --script res://tests/verify_slice.gd
##
## Exits 1 if any check fails. It cannot see pixels: --headless parses and type
## checks the shaders but never compiles them for a GPU.

const SCRIPTS: Array[String] = [
	"palette", "art_generator", "sprite_stack", "actor_25d", "player", "beast",
	"bolt", "ward", "room_builder", "main",
]
const SHADERS: Array[String] = ["entity_rim_normal", "dither_lut", "mist_altitude"]
const STILL := Vector2i.ZERO

var main: Node
var room: Node2D
var passed := 0
var failed := 0


func _initialize() -> void:
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	if ok:
		passed += 1
		print("  ok    ", what)
	else:
		failed += 1
		printerr("  FAIL  ", what)


func _run() -> void:
	# A script error aborts the coroutine; without this the run would hang.
	create_timer(60.0).timeout.connect(func() -> void:
		printerr("TIMED OUT: a check aborted")
		quit(1))

	_test_resources()
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await process_frame
	await physics_frame
	main.set_physics_process(false)     # from here on, only the test ticks
	room = main.room

	_test_viewport()
	_test_room()
	_test_scene_graph()
	_test_lut()
	_test_movement()
	_test_bolt()
	_test_beast()
	_test_ward()
	_test_floor_lights()
	await _test_parallax()
	await _test_keys()
	await _test_playthrough()

	print("%d passed, %d failed" % [passed, failed])
	main.queue_free()
	await process_frame
	quit(1 if failed else 0)


# ------------------------------------------------------------------ helpers

func ticks(n: int, move := STILL) -> void:
	for i in n:
		main.step(move, false)


func key(code: Key) -> void:
	var e := InputEventKey.new()
	e.physical_keycode = code
	e.keycode = code
	e.pressed = true
	root.push_input(e)
	e = e.duplicate()
	e.pressed = false
	root.push_input(e)


func _hud_draws() -> bool:
	var drawn := [false]
	main.hud.draw.connect(func() -> void: drawn[0] = true, CONNECT_ONE_SHOT)
	main.hud.queue_redraw()
	await process_frame
	await process_frame
	return drawn[0]


func of_type(type: String) -> Array[Node]:
	return room.find_children("*", type, true, false)


func cell(x: float, y: float) -> Vector2:
	return Vector2(x + 0.5, y + 0.5) * 16.0


func hold_beast() -> void:
	main.beasts[0].stun = 1 << 30


# ------------------------------------------------------------------- checks

func _test_resources() -> void:
	print("resources")
	for s in SCRIPTS:
		var script: GDScript = load("res://scripts/%s.gd" % s)
		check(script != null and script.can_instantiate(), "script %s.gd loads" % s)
	for s in SHADERS:
		var shader: Shader = load("res://shaders/%s.gdshader" % s)
		# A shader the front-end rejects reports no uniforms.
		check(shader != null and shader.get_shader_uniform_list().size() > 0,
			"shader %s parses" % s)


func _test_viewport() -> void:
	print("viewport")
	var world: SubViewport = main.world
	check(world.size == Vector2i(320, 180), "world is 320x180")
	check(world.snap_2d_transforms_to_pixel and world.snap_2d_vertices_to_pixel, "world snaps to pixels")
	check(ProjectSettings.get_setting("rendering/2d/snap/snap_2d_transforms_to_pixel")
		and ProjectSettings.get_setting("rendering/2d/snap/snap_2d_vertices_to_pixel"),
		"project snaps to pixels")
	check(ProjectSettings.get_setting("display/window/stretch/scale_mode") == "integer", "integer scaling")
	check(main.container.material.shader.resource_path.ends_with("dither_lut.gdshader"),
		"world is shown through dither_lut")
	check(main.hud.get_parent() is CanvasLayer, "HUD is outside the dithered world")
	var glyphs: String = load("res://scripts/art_generator.gd").GLYPHS
	var missing := ""
	for s: String in ["THE WARD BARS THE WAY", "THE WARD YIELDS", "ACCESS GRANTED", "ABSORBED.",
			"THE BEAST IS FASTER", "ROOM 0 CLEARED", "THE DOOR WAS LISTENING.", "Z X W P J Q"]:
		for c in s:
			if c != " " and not glyphs.contains(c):
				missing += c
	check(missing == "", "font covers the messages")


func _test_room() -> void:
	print("room 0")
	check(room.cols == 32 and room.rows == 18, "32x18 cells")
	check(room.spawn == cell(3, 15) and main.player.ground_pos == room.spawn, "player spawns at P")
	check(main.beasts.size() == 1 and room.beast_spawn == cell(11, 7), "Beast spawns at E")
	check(room.ward_cells == ([Vector2i(15, 5), Vector2i(15, 6)] as Array[Vector2i]), "Ward fills both W cells")
	check(room.exit_cell == Vector2i(25, 5) and room.exit_well != null, "Exit Well at X")
	check(room.solid(cell(15, 5)) and room.solid(cell(0, 0)) and not room.solid(cell(2, 2)),
		"walls and Ward are solid, floor is not")


func _test_scene_graph() -> void:
	print("2.5D scene graph")
	check(room.y_sort_root.name == "YSortRoot" and room.y_sort_root.y_sort_enabled, "YSortRoot sorts")
	check(main.player.get_parent() == room.y_sort_root and main.beasts[0].get_parent() == room.y_sort_root,
		"actors sort with the walls")

	var hulls := of_type("LightOccluder2D")
	check(hulls.size() > 0, "%d light occluders" % hulls.size())
	var buried := 0
	for t: Node2D in room.torches:
		var lamp: PointLight2D = t.find_children("*", "PointLight2D", true, false)[0]
		for h: LightOccluder2D in hulls:
			if Geometry2D.is_point_in_polygon(lamp.global_position, h.occluder.polygon):
				buried += 1
	check(room.torches.size() > 0 and buried == 0, "no torch is buried in its occluder")

	var lights := of_type("PointLight2D")
	check(lights.size() > 0 and lights.all(func(l: PointLight2D) -> bool: return l.height > 0.0),
		"%d point lights, all with height" % lights.size())
	check(lights.any(func(l: PointLight2D) -> bool: return l.shadow_enabled), "lights cast shadows")

	var mapped := 0
	var facades := 0
	for s: Sprite2D in of_type("Sprite2D"):
		var t := s.texture as CanvasTexture
		if t and t.normal_texture and t.diffuse_texture:
			mapped += 1
			if s.name.begins_with("Wall_") and t.get_height() == 40:
				facades += 1
	check(mapped > 0, "%d sprites carry normal maps" % mapped)
	check(facades > 0, "%d walls show a 24 px facade" % facades)
	check(main.player.body.texture is CanvasTexture and main.beasts[0].body.texture is CanvasTexture,
		"actors carry normal maps")

	var factors: Array = of_type("Parallax2D").map(func(p: Parallax2D) -> float: return p.scroll_scale.x)
	for want: float in [0.30, 0.55, 1.18]:
		check(factors.any(func(f: float) -> bool: return is_equal_approx(f, want)), "Parallax2D at %.2f" % want)

	var stack: GDScript = load("res://scripts/sprite_stack.gd")
	var is_stack := func(n: Node) -> bool: return n.get_script() == stack and n.slice_count > 8
	check(room.braziers.size() > 0 and room.braziers.all(is_stack), "braziers are sprite stacks")
	check(room.ward.pylons.size() == 2 and room.ward.pylons.all(is_stack), "Ward pylons are sprite stacks")
	check(is_stack.call(room.sentry), "sentry is a sprite stack")
	var before: float = room.sentry.angle
	ticks(5)
	check(room.sentry.angle != before, "sentry rotates")
	check(room.y_sort_root.find_children("Mist*", "Sprite2D", false, false).size() > 0, "mist curtains in the sort")


func _test_lut() -> void:
	print("palette")
	var palette: GDScript = load("res://scripts/palette.gd")
	var a: Image = palette.build_lut(false)
	var b: Image = palette.build_lut(true)
	check(a.get_size() == Vector2i(256, 16) and b.get_size() == Vector2i(256, 16), "both LUTs are 256x16")
	for c: Color in [palette.CRIMSON_1, palette.CRIMSON_2, palette.HACKER_CRIMSON_0, palette.HACKER_CRIMSON_1]:
		var f: Color = palette.sample_lut(a, c)
		var t: Color = palette.sample_lut(b, c)
		var drift := absf(f.r - t.r) + absf(f.g - t.g) + absf(f.b - t.b)
		check(drift < 0.06 and t.r > t.g * 2.0 and t.r > t.b * 2.0, "crimson %s survives" % c.to_html(false))
	for c: Color in [palette.COBALT_1, palette.COBALT_2, palette.ASH_0, palette.CYAN_1]:
		var t: Color = palette.sample_lut(b, c)
		check(t.g > t.r and t.g > t.b, "%s turns phosphor green" % c.to_html(false))
	var fire: Color = palette.sample_lut(b, palette.AMBER_1)
	check(fire.r > fire.g and fire.g > fire.b, "fire stays terminal amber")


func _test_movement() -> void:
	print("movement")
	main.restart()
	hold_beast()
	var p: Node2D = main.player
	p.ground_pos = cell(5, 9)
	ticks(4, Vector2i(1, 0))
	check(p.ground_pos == cell(5, 9) + Vector2(10, 0), "2.5 px per tick")
	p.ground_pos = Vector2(24, 200)
	ticks(10, Vector2i(-1, 0))
	check(p.ground_pos == Vector2(24, 200), "a flat wall stops you, without drift")
	# The wall end at (4,3): clip its corner by 3 px and keep walking right.
	p.ground_pos = Vector2(48, 4 * 16 + 8 - 3)
	check(room.blocked(p.ground_pos + Vector2(12, 0)), "the corner is in the way")
	ticks(16, Vector2i(1, 0))
	check(p.ground_pos.x > 68.0 and p.ground_pos.y >= 72.0, "corner-slide carries you past")
	p.ground_pos = cell(10, 10)
	ticks(1)
	ticks(8, Vector2i(1, 0))
	check(p.z_height > 0.0 and p.position == p.ground_pos.round()
		and p.body.position.y < p.shadow.position.y, "a hop lifts the picture, not the pivot")


func _test_bolt() -> void:
	print("bolt")
	main.restart()
	hold_beast()
	main.player.ground_pos = cell(3, 9)
	main.step(STILL, true)
	check(main.bolts.size() == 1, "casting spawns a Bolt")
	var b: Node2D = main.bolts[0]
	check(b.z_height > 0.0 and b.orb.position.y < 0.0 and b.shadow.position.y == 0.0,
		"it flies above its shadow")
	main.step(STILL, true)
	check(main.bolts.size() == 1, "cooldown holds the second")
	var from: float = b.ground_pos.x
	ticks(1)
	check(b.ground_pos.x > from, "it flies the way you face")
	ticks(120)
	check(main.bolts.is_empty(), "it dies on stone")


func _test_beast() -> void:
	print("beast")
	main.restart()
	main.seen_tell = false
	var b: Node2D = main.beasts[0]
	check(b.state == b.PATROL, "patrols")
	main.player.ground_pos = b.ground_pos + Vector2(-90, 0)
	main.step(STILL, false)
	check(b.state == b.TELL and b.flaring(), "flares when it sees you")
	check(main.seen_tell and main.msg == "IT FLARES BEFORE IT MOVES", "the room says so")
	ticks(b.TELL_TICKS)
	check(b.state == b.CHARGE, "then charges")
	for i in 40:
		main.step(STILL, false)
		if main.hurt > 0:
			break
	check(main.hurt > 0 and main.player.ground_pos == room.spawn and b.ground_pos == room.beast_spawn,
		"contact sends you back")

	main.restart()
	main.player.ground_pos = b.ground_pos + Vector2(-90, 0)
	main.step(STILL, false)
	main.step(STILL, true)
	for i in 20:
		if b.stun > 0:
			break
		main.step(STILL, false)
	check(b.stun > 0 and b.state == b.PATROL and main.msg == "INTERRUPTED", "a Bolt interrupts the tell")
	var at: Vector2 = b.ground_pos
	ticks(30)
	check(b.ground_pos == at, "stunned, it holds still")


func _test_ward() -> void:
	print("ward")
	main.restart()
	hold_beast()
	var w: Node2D = room.ward
	main.player.ground_pos = cell(12, 5)
	main.frame = 0
	main.step(STILL, true)
	ticks(15)
	check(w.ward_hits == 1 and not w.ward_open and main.msg == "THE WARD DRINKS YOUR BOLT",
		"sealed, it absorbs and counts")
	ticks(main.player.CD_BOLT)
	main.frame = w.PERIOD - w.FLARE
	check(w.flaring(main.frame), "it flares on a cycle")
	main.step(STILL, true)
	ticks(15)
	check(w.ward_open and w.ward_hits == 1, "flaring, it yields")
	check(main.msg == "THE WARD YIELDS" and main.msg_alt == "ACCESS GRANTED", "and the honest word leaks out")
	check(not room.solid(cell(15, 5)), "the way is open")
	check(main.is_revealed() and main.reveal > 0.0, "the truth glimpses through")
	ticks(120)
	check(not main.is_revealed() and main.reveal == 0.0, "and closes over again")


## Godot lights a canvas item with 16 lights at most and drops the rest. Crowd the
## Ward with everything that carries a lamp and count what reaches each chunk.
func _test_floor_lights() -> void:
	print("floor lights")
	main.restart()
	hold_beast()
	main.player.ground_pos = cell(13, 5)
	main.beasts[0].ground_pos = cell(13, 6)
	for at: Vector2 in [cell(14, 5), cell(14, 6), cell(15, 5), cell(15, 6)]:
		main.cast_bolt()
		main.bolts[-1].ground_pos = at
	check(main.bolts.size() == 4, "four Bolts at the Ward")

	# Bolts cleared by earlier restarts stay in the tree until the frame ends.
	var lights := of_type("PointLight2D").filter(func(l: PointLight2D) -> bool:
		return not l.get_parent().is_queued_for_deletion())
	var chunks: Array[Node] = room.get_node("Floor").get_children()
	var worst := 0
	var where := Vector2.ZERO
	for chunk: Sprite2D in chunks:
		var area := Rect2(chunk.global_position, chunk.texture.get_size())
		var count := 0
		for l: PointLight2D in lights:
			var radius := l.texture.get_width() * l.texture_scale * 0.5
			var nearest := l.global_position.clamp(area.position, area.end)
			if l.global_position.distance_to(nearest) <= radius:
				count += 1
		if count > worst:
			worst = count
			where = area.position
	check(chunks.size() > 0 and worst > 0 and worst <= 14,
		"at most %d of %d lights reach a floor chunk (at %s), limit 14" % [worst, lights.size(), where])
	main.restart()


func _test_parallax() -> void:
	print("parallax")
	main.restart()
	hold_beast()
	var before: Array = room.planes.map(func(p: Parallax2D) -> float: return p.position.x)
	main.player.ground_pos = cell(28, 9)
	ticks(120)
	await process_frame
	var moved: Array = []
	for i in room.planes.size():
		moved.append(room.planes[i].position.x - before[i])
	# Far planes chase the camera, the near one runs against it.
	check(moved[0] > moved[1] and moved[1] > 0.0 and moved[2] < 0.0, "planes separate as the camera moves")
	var cam: Vector2 = main.camera.position
	check(cam == cam.round(), "camera rests on whole pixels")


func _test_keys() -> void:
	print("keys")
	main.restart()
	hold_beast()
	var lut: ShaderMaterial = main.container.material
	check(room.wall_runes.size() > 0 and not room.wall_runes[0].visible, "runes hidden at first")
	key(KEY_TAB)
	ticks(40)
	check(main.reveal_on and lut.get_shader_parameter("reveal") == 1.0, "Tab flips the LUT")
	check(room.wall_runes.all(func(r: Sprite2D) -> bool: return r.visible), "and shows the wall runes")
	key(KEY_TAB)
	ticks(40)
	check(not main.reveal_on and lut.get_shader_parameter("reveal") == 0.0
		and not room.wall_runes[0].visible, "Tab again hides both")

	key(KEY_P)
	var f: int = main.frame
	var at: Vector2 = main.player.ground_pos
	ticks(10, Vector2i(1, 0))
	check(main.paused and main.frame == f and main.player.ground_pos == at, "P freezes the room")
	check(await _hud_draws(), "pause panel draws")
	key(KEY_P)
	ticks(10, Vector2i(1, 0))
	check(not main.paused and main.player.ground_pos != at, "P resumes it")

	var press := InputEventKey.new()
	press.physical_keycode = KEY_D
	press.pressed = true
	Input.parse_input_event(press)
	Input.flush_buffered_events()
	at = main.player.ground_pos
	main._physics_process(0.0)
	check(main.player.ground_pos == at + Vector2(2.5, 0), "D walks right")
	press = press.duplicate()
	press.pressed = false
	Input.parse_input_event(press)
	Input.flush_buffered_events()

	key(KEY_Z)
	main._physics_process(0.0)
	check(main.bolts.size() == 1, "Z casts")

	key(KEY_TAB)
	key(KEY_R)
	check(main.player.ground_pos == room.spawn and main.bolts.is_empty() and not main.reveal_on
		and not room.ward.ward_open and room.ward.ward_hits == 0 and main.frame == 0, "R restarts cleanly")


## Walk from P to X using only step(). The Beast is held; everything else,
## collision and dressing included, is live.
func _test_playthrough() -> void:
	print("playthrough")
	main.restart()
	hold_beast()
	check(_path(room.spawn, room.exit_cell).is_empty(), "no way round the Ward")
	check(_walk(Vector2i(13, 5)), "walked to the Ward")
	main.player.facing = Vector2i(1, 0)
	for i in 400:
		if room.ward.ward_open:
			break
		main.step(STILL, room.ward.flaring(main.frame + 1) and main.bolts.is_empty())
	check(room.ward.ward_open, "opened it on the flare")
	check(_walk(room.exit_cell) and main.won, "reaching the Exit Well clears Room 0")
	check(await _hud_draws(), "cleared panel draws")
	var at: Vector2 = main.player.ground_pos
	ticks(10, Vector2i(-1, 0))
	check(main.player.ground_pos == at, "a cleared room holds still")
	key(KEY_R)
	check(not main.won and not room.ward.ward_open and main.player.ground_pos == room.spawn, "R plays again")


func _path(from: Vector2, to: Vector2i) -> Array[Vector2i]:
	var start := Vector2i((from / 16.0).floor())
	var came := {start: start}
	var queue: Array[Vector2i] = [start]
	while not queue.is_empty():
		var c: Vector2i = queue.pop_front()
		if c == to:
			var out: Array[Vector2i] = []
			while c != start:
				out.push_front(c)
				c = came[c]
			return out
		for d: Vector2i in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
			var n := c + d
			if not came.has(n) and not room.blocked(cell(n.x, n.y)) \
					and not room.blocked((cell(c.x, c.y) + cell(n.x, n.y)) * 0.5):
				came[n] = c
				queue.append(n)
	return []


func _walk(to: Vector2i) -> bool:
	var p: Node2D = main.player
	for c in _path(p.ground_pos, to):
		var goal := cell(c.x, c.y)
		for i in 40:
			var gap: Vector2 = goal - p.ground_pos
			if main.won or (absf(gap.x) < 2.0 and absf(gap.y) < 2.0):
				break
			main.step(Vector2i(int(signf(gap.x)) if absf(gap.x) >= 2.0 else 0,
				int(signf(gap.y)) if absf(gap.y) >= 2.0 else 0), false)
	return Vector2i((p.ground_pos / 16.0).floor()) == to
