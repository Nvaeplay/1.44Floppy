extends SceneTree
## Checks the lab's art styles, creatures and overlay on a flat stand-in world. Headless
## draws nothing, so this covers settings, behaviour and layout, not looks.
## Run: godot --headless --path game --script res://cozy_lab/tests/verify_cozy_art_hud.gd

const CozyStyle := preload("res://cozy_lab/scripts/cozy_style.gd")
const CozyCreatures := preload("res://cozy_lab/scripts/cozy_creatures.gd")
const CozyHud := preload("res://cozy_lab/scripts/cozy_hud.gd")

const Guard := CozyCreatures.Guard
const Goblin := CozyCreatures.Goblin

const DT := 1.0 / 60.0
const TIMEOUT := 90.0
const FAR := Vector3(200, 0, 200)
const ALL_REGIONS: Array[String] = ["bridge", "citadel", "root_hollow", "waystone_cove"]
const HUD_WINDOWS: Array[Vector2i] = [Vector2i(1920, 1080), Vector2i(1440, 810), Vector2i(1280, 720), Vector2i(960, 540)]

var watch := Watch.new()
var checks := 0
var failed := 0
var walls: Array[Rect2] = []


## Collects engine errors and warnings, which would otherwise only be printed.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()


	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s %s" % [file, line, code, rationale])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIMEOUT).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func _run() -> void:
	await _check_styles()
	await _check_creatures()
	await _check_hud()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings %s" % [watch.lines])
	OS.remove_logger(watch)
	print("%d checks" % checks)
	print("ALL OK" if failed == 0 else "%d FAILED" % failed)
	quit(mini(failed, 1))


func check(ok: bool, what: String) -> void:
	checks += 1
	failed += int(not ok)
	print(("ok    " if ok else "FAIL  ") + what)


# Art styles

func _check_styles() -> void:
	var world_view := SubViewportContainer.new()
	world_view.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(world_view)
	var world := SubViewport.new()
	world.own_world_3d = true
	world_view.add_child(world)
	var env := Environment.new()
	var surroundings := WorldEnvironment.new()
	surroundings.environment = env
	world.add_child(surroundings)
	var moon := DirectionalLight3D.new()
	world.add_child(moon)
	var iso := Camera3D.new()
	iso.projection = Camera3D.PROJECTION_ORTHOGONAL
	iso.size = 14.0
	var persp := Camera3D.new()
	for camera: Camera3D in [iso, persp]:
		world.add_child(camera)
		camera.position = Vector3(0, 6, 9)
		camera.rotation.x = -0.6

	var style := CozyStyle.new()
	check(CozyStyle.STYLE_NAMES.size() == 3 and CozyStyle.STYLE_KEYS == ["pixel", "hybrid", "stylized"], "three named styles")
	var expected: Array[Dictionary] = [
		{"size": Vector2i(640, 360), "msaa": Viewport.MSAA_DISABLED, "filter": CanvasItem.TEXTURE_FILTER_NEAREST, "ink": true,
			"ambient": Color("231746"), "light": [0.62, 0.005, 1.15, 0.44]},
		{"size": Vector2i(960, 540), "msaa": Viewport.MSAA_2X, "filter": CanvasItem.TEXTURE_FILTER_NEAREST, "ink": true,
			"ambient": Color("201540"), "light": [0.58, 0.0055, 1.08, 0.50]},
		{"size": Vector2i.ZERO, "msaa": Viewport.MSAA_2X, "filter": CanvasItem.TEXTURE_FILTER_LINEAR, "ink": false,
			"ambient": Color("1e143b"), "light": [0.54, 0.006, 1.02, 0.54]},
	]
	# Large to small and back, since containers like to stay large.
	for window: Vector2i in [Vector2i(1920, 1080), Vector2i(1440, 810), Vector2i(1500, 700), Vector2i(1920, 1080)]:
		root.size = window
		for k: int in [2, 0, 1]:
			var want := expected[k]
			var tag := "%s at %dx%d" % [CozyStyle.STYLE_KEYS[k], window.x, window.y]
			style.apply(k, window, world, world_view, iso, env, moon, 0.0)
			await process_frame
			var size: Vector2i = window if want.size == Vector2i.ZERO else want.size
			check(world.size == size and world.msaa_3d == want.msaa and world_view.texture_filter == want.filter,
				"%s: resolution, smoothing and filter" % tag)
			var shown := Rect2(world_view.position, world_view.size * world_view.scale)
			var fits: bool = shown.size.x <= window.x + 0.01 and shown.size.y <= window.y + 0.01 \
				and (absf(shown.size.x - window.x) < 0.01 or absf(shown.size.y - window.y) < 0.01)
			var is_centred := (shown.get_center() - Vector2(window) * 0.5).length() <= 1.5
			check(world_view.size == Vector2(size) and fits and is_centred, "%s: fills the window, centred" % tag)
			var light := [env.ambient_light_energy, env.fog_density, moon.light_energy, env.glow_intensity]
			var is_lit := env.ambient_light_color.is_equal_approx(want.ambient) and env.tonemap_mode == Environment.TONE_MAPPER_ACES
			for i in 4:
				is_lit = is_lit and is_equal_approx(light[i], want.light[i])
			check(is_lit, "%s: light as briefed" % tag)
			check(_maps_exactly(style, world_view, world, [iso, persp]), "%s: the mouse lands on what it points at" % tag)
			var follows := true
			for camera: Camera3D in [persp, iso, persp]:
				style.attach_camera(camera)
				follows = follows and style.outline_quad.get_parent() == camera and style.outline_quad.visible == want.ink \
					and world.find_children("OutlineQuad*", "MeshInstance3D", true, false).size() == 1
			check(follows, "%s: one ink quad follows the camera, %s" % [tag, "shown" if want.ink else "hidden"])

	style.apply(0, root.size, world, world_view, iso, env, moon, 0.0)
	var fold: float = style.outline_material.get_shader_parameter("normal_threshold")
	style.apply(1, root.size, world, world_view, iso, env, moon, 0.0)
	check(style.outline_material.get_shader_parameter("normal_threshold") > fold, "hybrid ink draws fewer creases")
	check(style.window_to_world_viewport(Vector2(-50, 9999), world_view, world) == Vector2(0, 540), "the mouse stays inside the view")
	style.set_reveal(1.0)
	check(env.ambient_light_color.is_equal_approx(CozyStyle.AMBIENT_REVEALED) \
		and env.fog_light_color.is_equal_approx(CozyStyle.FOG_REVEALED) \
		and moon.light_color.is_equal_approx(CozyStyle.MOONLIGHT_REVEALED) \
		and style.outline_material.get_shader_parameter("reveal") == 1.0, "reveal turns light, fog and ink")
	style.apply(2, root.size, world, world_view, iso, env, moon, 1.0)
	check(env.ambient_light_color.is_equal_approx(CozyStyle.AMBIENT_REVEALED), "a new style keeps the reveal")
	style.set_reveal(0.0)
	check(env.ambient_light_color.is_equal_approx(Color("1e143b")), "and it turns back")
	iso.free()
	style.apply(0, root.size, world, world_view, persp, env, moon, 0.0)
	check(is_instance_valid(style.outline_quad) and style.outline_quad.get_parent() == persp, "the ink survives a freed camera")
	world_view.queue_free()
	await process_frame


## A world point, drawn by either camera and clicked in the window, comes back as itself.
func _maps_exactly(style: CozyStyle, world_view: SubViewportContainer, world: SubViewport, cameras: Array) -> bool:
	for camera: Camera3D in cameras:
		camera.make_current()
		for spot: Vector3 in [Vector3.ZERO, Vector3(2.5, 0.4, 1.0), Vector3(-3, 1, -2)]:
			var pixel := camera.unproject_position(spot)
			var in_window := world_view.get_global_transform() * pixel
			var back := style.window_to_world_viewport(in_window, world_view, world)
			if back.distance_to(pixel) > 0.01:
				return false
			var way := camera.project_ray_normal(back)
			var from := camera.project_ray_origin(back)
			if (spot - from).cross(way).length() > 0.01:
				return false
	return true


# Creatures

func _walkable(x: float, z: float) -> bool:
	return absf(x) < 16.0 and absf(z) < 16.0


func _blocked(x: float, z: float, r: float) -> bool:
	return walls.any(func(wall: Rect2) -> bool:
		return Vector2(x, z).distance_to(Vector2(x, z).clamp(wall.position, wall.end)) < r)


func _run_for(creatures: CozyCreatures, seconds: float, player: Vector3) -> void:
	for i in roundi(seconds / DT):
		creatures.step(DT, player)


func _check_creatures() -> void:
	var stage := Node3D.new()
	root.add_child(stage)
	var creatures := CozyCreatures.new()
	stage.add_child(creatures)
	# Chests, like the ones the goblins sit at.
	for nest in CozyCreatures.NESTS:
		walls.append(Rect2((nest.chest as Vector2) - Vector2(0.3, 0.2), Vector2(0.6, 0.4)))
	creatures.setup(func(x: float, z: float) -> float: return 0.02 * x + 0.01 * z, _walkable, _blocked)
	var stats := creatures.get_stats()
	check(creatures.name == &"CozyCreatures" and stats.count == 4 and stats.skeletons == 2 and stats.goblins == 2 and stats.awake == 4,
		"two skeletons and two goblins")
	check(creatures.find_children("*", "Light3D", true, false).is_empty(), "no lights of their own")
	check(creatures.guards.map(func(g: Guard) -> String: return g.region) == ["citadel", "root_hollow"] \
		and creatures.goblins.map(func(g: Goblin) -> String: return g.region) == ["root_hollow", "waystone_cove"], "each in its pocket")
	var is_posted := true
	for k in 2:
		is_posted = is_posted and creatures.guards[k].at().distance_to(CozyCreatures.PATROLS[k].from) < 1.0 \
			and creatures.goblins[k].at().distance_to(CozyCreatures.NESTS[k].home) < 1.0
	check(is_posted, "each at its post")
	var clips_ok := true
	for guard in creatures.guards:
		for clip: String in ["Idle", "Walk", "Attack", "Collapse"]:
			clips_ok = clips_ok and guard.clips.has_animation(clip)
	for goblin in creatures.goblins:
		for clip: String in ["Idle", "StumpCrouch", "Rummage", "ScurryFlee"]:
			clips_ok = clips_ok and goblin.clips.has_animation(clip)
	check(clips_ok, "both rigs have their clips")

	_check_guard(creatures)
	_check_goblin(creatures)
	_check_regions(creatures)
	_check_creature_reveal(creatures)

	# Everyone busy at once, then a clean start.
	_run_for(creatures, 2.0, Vector3(-9, 0, -8))
	creatures.reset()
	stats = creatures.get_stats()
	check(stats.awake == 4 and stats.hunting == 0 and stats.collapsed == 0 and stats.fleeing == 0 and stats.glints == 0,
		"reset sends everyone home")
	stage.queue_free()
	await process_frame


func _check_guard(creatures: CozyCreatures) -> void:
	var guard := creatures.guards[0]
	var least := INF
	var most := -INF
	var on_ground := true
	for i in roundi(14.0 / DT):
		creatures.step(DT, FAR)
		least = minf(least, guard.position.x)
		most = maxf(most, guard.position.x)
		on_ground = on_ground and absf(guard.position.y - (0.02 * guard.position.x + 0.01 * guard.position.z)) < 0.001
	check(guard.state == Guard.PATROL and least < 7.7 and most > 10.8, "the skeleton walks its beat (%.1f to %.1f)" % [least, most])
	check(on_ground, "with its feet on the ground")

	# 15 poses a second, not 60.
	guard.go_home()
	var changes := 0
	var last := guard.clips.current_animation_position
	for i in 60:
		creatures.step(DT, FAR)
		var now := guard.clips.current_animation_position
		changes += int(not is_equal_approx(now, last))
		last = now
	check(changes >= 13 and changes <= 16, "poses step at 15 fps (%d in a second)" % changes)

	guard.go_home()
	var near := guard.position
	_run_for(creatures, 0.2, near + Vector3(0, 0, 10.6))
	check(guard.state == Guard.PATROL, "it ignores a wizard beyond 10 m")
	creatures.step(DT, near + Vector3(0, 0, 9.8))
	check(guard.state == Guard.CHASE, "and chases one within 10 m")
	var wizard := near + Vector3(0, 0, 6)
	var waited := 0.0
	while guard.state == Guard.CHASE and waited < 6.0:
		creatures.step(DT, wizard)
		waited += DT
	check(guard.state == Guard.TELEGRAPH and guard.position.distance_to(wizard) > 1.5, "it stops at arm's length and winds up")
	var telegraph := 0.0
	var flare := 0.0
	while guard.state == Guard.TELEGRAPH and telegraph < 2.0:
		creatures.step(DT, wizard)
		telegraph += DT
		flare = maxf(flare, guard.skull.emission_energy_multiplier)
	check(absf(telegraph - 0.42) <= DT + 0.001 and guard.state == Guard.ATTACK and guard.swings == 1,
		"swings after a 420 ms windup (%d ms)" % roundi(telegraph * 1000))
	while not guard._struck and telegraph < 2.0:
		creatures.step(DT, wizard)
		telegraph += DT
	check(telegraph >= 0.6 and absf(telegraph - 0.62) <= 2.0 * DT, "so the blow comes 620 ms after the first warning (%d ms)" % roundi(telegraph * 1000))
	check(flare > guard.skull_glow * 1.5, "its eyes flare as warning")
	_run_for(creatures, 1.5, wizard)
	check(guard.swings >= 2, "and swings again")
	_run_for(creatures, 0.5, FAR)
	check(guard.state != Guard.TELEGRAPH, "a wizard far off is left alone")

	creatures.reset()
	var chest := guard.position + Vector3.UP
	check(not creatures.check_bolt_hit(chest + Vector3(1.2, 0, 0)) and not creatures.check_bolt_hit(chest + Vector3.UP * 2.0), "a wide or high bolt misses")
	check(creatures.is_creature_at(chest) and guard.hp == 2, "aiming does no harm")
	check(creatures.check_bolt_hit(chest) and guard.hp == 1 and guard.state == Guard.CHASE and guard.body.material_overlay != null,
		"the first bolt hurts and angers it")
	_run_for(creatures, 0.3, FAR)
	check(guard.body.material_overlay == null and is_zero_approx(guard.model.position.z), "the flinch wears off")
	check(creatures.check_bolt_hit(guard.position + Vector3.UP) and guard.state == Guard.COLLAPSED, "the second brings it down")
	check(not creatures.check_bolt_hit(guard.position + Vector3.UP * 0.2), "bolts pass over the bones")
	_run_for(creatures, 7.9, FAR)
	check(guard.state == Guard.COLLAPSED and guard.clips.assigned_animation == "Collapse", "it stays down")
	_run_for(creatures, 0.7, FAR)
	check(guard.state == Guard.PATROL and guard.hp == 2 and guard.at().distance_to(guard.beat[0]) < 0.1, "and is back at its post after 8 s")

	# A wall between it and the wizard.
	creatures.reset()
	walls.append(Rect2(6.5, -5.0, 2.0, 0.4))
	wizard = Vector3(7.5, 0, -1.0)
	var is_clear := true
	for i in roundi(8.0 / DT):
		creatures.step(DT, wizard)
		is_clear = is_clear and not _blocked(guard.position.x, guard.position.z, guard.body_r - 0.001)
	check(is_clear and guard.swings > 0 and guard.at().distance_to(Vector2(wizard.x, wizard.z)) < 2.6, "it goes round a wall, not through (at %s)" % guard.at())
	walls.pop_back()
	creatures.reset()


func _check_goblin(creatures: CozyCreatures) -> void:
	var goblin := creatures.goblins[1]
	var home := goblin.position
	var seen := {}
	for i in roundi(12.0 / DT):
		creatures.step(DT, FAR)
		seen[goblin.state] = true
	check(seen.has(Goblin.STUMP_CROUCH) and seen.has(Goblin.RUMMAGE) and seen.size() == 2, "the goblin crouches and rummages by turns")
	check(not goblin.relic.visible and goblin.position.is_equal_approx(home), "at its chest, empty-handed")
	creatures.step(DT, home + Vector3(7.7, 0, 0))
	check(goblin.state != Goblin.SCURRY_FLEE, "a wizard at 7.7 m goes unnoticed")
	var wizard := home + Vector3(7.4, 0, 0)
	creatures.step(DT, wizard)
	check(goblin.state == Goblin.SCURRY_FLEE and goblin.relic.visible, "at 7.4 m it grabs the relic and runs")
	var most := 0
	var is_clear := true
	var strayed := 0.0
	for i in roundi(5.0 / DT):
		# The wizard keeps after it.
		wizard += (goblin.position - wizard).limit_length(3.0 * DT)
		creatures.step(DT, wizard)
		most = maxi(most, creatures.get_stats().glints)
		is_clear = is_clear and _walkable(goblin.position.x, goblin.position.z) \
			and not _blocked(goblin.position.x, goblin.position.z, goblin.body_r - 0.001)
		strayed = maxf(strayed, goblin.position.distance_to(home))
	check(most >= 1 and most <= 3, "it drops up to 3 glints (%d)" % most)
	check(is_clear and strayed > 3.0 and strayed <= Goblin.LEASH + 0.1, "stays in its pocket and out of walls (%.1f m off)" % strayed)
	check(goblin.state == Goblin.HIDING and not goblin.relic.visible, "then hides")
	_run_for(creatures, 16.0, FAR)
	check(goblin.state in [Goblin.STUMP_CROUCH, Goblin.RUMMAGE] and goblin.position.is_equal_approx(home), "and walks home once left alone")
	check(creatures.get_stats().glints == 0, "the glints fade")

	check(creatures.check_bolt_hit(goblin.position + Vector3.UP * 0.5) and goblin.state == Goblin.SCURRY_FLEE \
		and goblin.relic.visible and goblin.body.material_overlay != null, "a bolt sends it running too")
	_run_for(creatures, 0.8, FAR)
	check(goblin.state == Goblin.SCURRY_FLEE and goblin.position.distance_to(home) > 1.5, "however far the wizard is")
	check(creatures.check_bolt_hit(goblin.position + Vector3.UP * 0.5) and goblin.state == Goblin.STARTLED_DROP \
		and creatures.get_stats().glints == 3, "a second knocks the loot out of it")
	check(not creatures.check_bolt_hit(goblin.position + Vector3.UP * 0.5), "while it vanishes, bolts pass")
	_run_for(creatures, 1.0, FAR)
	check(goblin.burrowed and not goblin.model.visible, "it burrows away")
	_run_for(creatures, 8.0, FAR)
	check(not goblin.burrowed and goblin.model.visible and goblin.model.scale == Vector3.ONE and goblin.position.is_equal_approx(home),
		"and turns up at its chest again")
	creatures.reset()


func _check_regions(creatures: CozyCreatures) -> void:
	creatures.set_active_regions(["bridge", "citadel"] as Array[String])
	check(creatures.get_stats().awake == 1 and creatures.guards[0].visible and not creatures.guards[1].visible \
		and not creatures.goblins[0].visible and not creatures.goblins[1].visible, "only loaded pockets have creatures")
	var sleeper := creatures.goblins[1]
	var spot := sleeper.position
	_run_for(creatures, 1.0, spot + Vector3(2, 0, 0))
	check(sleeper.position == spot and not creatures.check_bolt_hit(spot + Vector3.UP * 0.5), "the rest sleep and can't be hit")
	creatures.set_active_regions(ALL_REGIONS)
	check(creatures.get_stats().awake == 4 and sleeper.visible, "they come back with their pocket")
	_run_for(creatures, 1.0, spot + Vector3(5, 0, 0))
	check(sleeper.state == Goblin.SCURRY_FLEE, "wide awake")
	creatures.set_active_regions(["citadel"] as Array[String])
	check(creatures.get_stats().fleeing == 0 and creatures.get_stats().glints == 0, "unloading a pocket clears its chase")
	var guard := creatures.guards[0]
	creatures.check_bolt_hit(guard.position + Vector3.UP)
	creatures.set_active_regions(["citadel", "bridge"] as Array[String])
	check(guard.hp == 1, "a pocket that stays loaded carries on")
	creatures.set_active_regions([] as Array[String])
	check(creatures.get_stats().awake == 0, "no pockets, no creatures")
	creatures.set_active_regions(ALL_REGIONS)
	creatures.reset()


func _check_creature_reveal(creatures: CozyCreatures) -> void:
	var skins: Array[StandardMaterial3D] = []
	for creature in creatures.creatures:
		for k in creature.body.mesh.get_surface_count():
			skins.append(creature.body.get_active_material(k))
	creatures.set_reveal(1.0)
	check(creatures.get_stats().reveal == 1.0 and skins.all(func(skin: StandardMaterial3D) -> bool:
		return skin.albedo_color.is_equal_approx(CozyCreatures.BODY_REVEALED)), "reveal cools bone and bark")
	creatures.set_reveal(0.0)
	check(skins.all(func(skin: StandardMaterial3D) -> bool: return skin.albedo_color == Color.WHITE), "and warms them again")


# Overlay

func _check_hud() -> void:
	# Stands in for the world: whatever the overlay lets through lands here.
	var behind := Control.new()
	behind.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(behind)
	var clicks: Array[Vector2] = []
	behind.gui_input.connect(func(event: InputEvent) -> void:
		if event is InputEventMouseButton and event.pressed:
			clicks.append(event.position))
	var hud := CozyHud.new()
	root.add_child(hud)
	await process_frame
	check(hud.name == &"CozyHud", "the overlay is called CozyHud")
	var catchers := hud.find_children("*", "Control", true, false).filter(func(part: Control) -> bool:
		return part.mouse_filter != Control.MOUSE_FILTER_IGNORE)
	check(catchers.is_empty(), "no part of it takes the mouse")

	hud.set_region("Whispering Root-Hollow & Glade", "3 / 4 Regions Loaded")
	for i in 30:
		hud.step(DT)
	for window in HUD_WINDOWS:
		root.size = window
		for index in 3:
			hud.set_perspective(index)
			await process_frame
			_check_layout(hud, window, "%dx%d %s" % [window.x, window.y, CozyHud.PERSPECTIVE_NAMES[index]])
		var spots: Array[Vector2] = [hud.panel.get_global_rect().get_center(), hud.panel.position + Vector2(20, 14),
			hud.banner.get_global_rect().get_center(), Vector2(window) * 0.5]
		clicks.clear()
		for spot in spots:
			for pressed: bool in [true, false]:
				var click := InputEventMouseButton.new()
				click.button_index = MOUSE_BUTTON_LEFT
				click.pressed = pressed
				click.position = spot
				click.global_position = spot
				root.push_input(click, true)
		check(clicks.size() == spots.size(), "%dx%d: all %d clicks on the overlay reach the world" % [window.x, window.y, spots.size()])

		var tall := hud.panel.size.y
		check(not hud.toggle_panel(), "H folds the panel")
		await process_frame
		check(hud.panel.size.y < tall * 0.3, "to one line (%d of %d px)" % [hud.panel.size.y, tall])
		_check_layout(hud, window, "%dx%d folded" % [window.x, window.y])
		check(hud.toggle_panel(), "and opens it again")
		await process_frame
		check(hud.panel.size.y == tall, "as it was")

	_check_choices(hud)
	_check_banner(hud)
	hud.queue_free()
	behind.queue_free()
	await process_frame


func _check_layout(hud: CozyHud, window: Vector2i, tag: String) -> void:
	var view := Rect2(Vector2.ZERO, window)
	var panel := hud.panel.get_global_rect()
	var banner := hud.banner.get_global_rect()
	var reticle := hud.reticle.get_global_rect()
	check(view.encloses(panel) and view.encloses(banner) and not panel.intersects(banner) \
		and not panel.intersects(reticle) and not banner.intersects(reticle), "%s: all in view, nothing overlaps" % tag)
	check((reticle.get_center() - view.get_center()).length() <= 1.0, "%s: the reticle is centred" % tag)
	check(hud.banner_name.get_minimum_size().x <= CozyHud.BANNER_SIZE.x - 16.0, "%s: the pocket's name fits" % tag)


func _check_choices(hud: CozyHud) -> void:
	for index in 3:
		hud.set_perspective(index)
		check(hud.reticle.visible == (index != CozyHud.Perspective.DIORAMA), "%s: reticle %s" % [
			CozyHud.PERSPECTIVE_NAMES[index], "shown" if hud.reticle.visible else "hidden"])
		check(_lit(hud._view_pills) == [index], "%s: its pill is lit" % CozyHud.PERSPECTIVE_NAMES[index])
	for index in 3:
		hud.set_style(index)
		check(_lit(hud._style_pills) == [index], "%s: its pill is lit" % CozyHud.STYLE_NAMES[index])
	hud.set_perspective(CozyHud.Perspective.OTS)
	var relaxed := hud.reticle.spread
	hud.set_aiming(true)
	for i in 60:
		hud.step(DT)
	check(hud.reticle.spread < relaxed * 0.6, "aiming tightens the brackets (%.0f to %.0f px)" % [relaxed, hud.reticle.spread])
	hud.set_aiming(false)
	for i in 60:
		hud.step(DT)
	check(is_equal_approx(hud.reticle.spread, relaxed), "and letting go relaxes them")
	var listed := CozyHud.CONTROLS.map(func(control: Array) -> String: return control[0])
	var wanted := ["WASD", "Shift", "C", "P", "V", "RMB", "X", "LMB/Space", "M", "Q/E", "1-3", "Tab", "F1-F4", "F11", "H", "R"]
	check(wanted.all(func(key: String) -> bool: return key in listed) and listed.size() == wanted.size(), "every control is listed")


## Pills not in the idle colour.
func _lit(pills: Array[Label]) -> Array:
	return range(pills.size()).filter(func(i: int) -> bool:
		return (pills[i].get_theme_stylebox("normal") as StyleBoxFlat).bg_color != CozyHud.PILL)


func _check_banner(hud: CozyHud) -> void:
	hud.set_region("Moonlit Bridge & Overlook", "3 / 4 Regions Loaded")
	check(hud.banner_name.text == "MOONLIT BRIDGE & OVERLOOK" and hud.banner_info.text == "3 / 4 Regions Loaded", "the banner names the pocket")
	check(hud.banner_name.get_theme_color("font_color").is_equal_approx(CozyHud.AMBER), "a new pocket lights up")
	for i in 100:
		hud.set_region("Moonlit Bridge & Overlook", "4 / 4 Regions Loaded")
		hud.step(DT)
	check(hud.banner_name.get_theme_color("font_color").is_equal_approx(CozyHud.IVORY), "and settles, though set every tick")
	check(hud.banner_info.text == "4 / 4 Regions Loaded", "the count keeps up")
	hud.set_region("", "")
	for i in 30:
		hud.step(DT)
	check(is_zero_approx(hud.banner.modulate.a), "between pockets it fades away")

	var before := hud._panel_box.border_color
	hud.set_reveal(1.0)
	check(hud._panel_box.border_color.is_equal_approx(CozyHud.EMERALD) and hud.reticle.accent.is_equal_approx(CozyHud.PHOSPHOR), "reveal turns the accents to phosphor")
	hud.set_reveal(0.0)
	check(hud._panel_box.border_color == before and hud.reticle.accent == CozyHud.CYAN, "and back to cyan")
