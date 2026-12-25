extends SceneTree
## Headless check of the ASCII glyphs: that the shader compiles, that the atlas holds all
## sixteen, that every call works, and that a tick costs next to nothing.
##
##   godot --headless --path game --script res://cozy_lab/tests/verify_cozy_ascii.gd
##
## Nothing is drawn here, so how it looks is still for eyes to judge.
## Prints ALL OK and exits 0, or N FAILED and exits 1.

const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")

const TIME_LIMIT := 60.0
const TICK := 1.0 / 60.0
const TICK_LIMIT_MS := 0.35
const UNIFORMS: Array[String] = ["atlas", "clock", "intensity", "reveal", "wander", "one_shot", "reveal_tint"]
const FEATURES := {"WaystoneHalo": "waystone_cove", "BarkSeam": "root_hollow", "PierSeam": "sanctuary",
	"CloisterRunes": "citadel", "ChestShimmer_root_hollow": "root_hollow", "ChestShimmer_waystone_cove": "waystone_cove"}
const GROUND := 0.5


class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _script_backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s: %s %s" % [file, line, function, code, rationale])
		_lock.unlock()


var watch := Watch.new()
var failures := 0
var fx: AsciiFx


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(TIME_LIMIT).timeout.connect(func() -> void:
		print("FAIL  gave up after %d s" % TIME_LIMIT)
		quit(1))
	_run.call_deferred()


func _run() -> void:
	fx = AsciiFx.new()
	root.add_child(fx)
	# Before setup() nothing may break.
	fx.step(TICK, Vector3.ZERO)
	fx.spawn_spell_burst(Vector3.ZERO)
	var began := Time.get_ticks_usec()
	fx.setup(func(_x: float, _z: float) -> float: return GROUND)
	print("  set up in %.1f ms" % ((Time.get_ticks_usec() - began) / 1000.0))
	await process_frame

	_check_shader()
	_check_atlas()
	_check_build()
	_check_regions()
	_check_modes()
	_check_reveal()
	_check_burst()
	_check_time()
	_check_anchors()

	title("engine")
	print("  stats ", fx.get_stats())
	fx.free()
	await process_frame
	check(watch.lines.is_empty(), "no engine errors or warnings")
	for line in watch.lines.slice(0, 20):
		print("        ", line)
	print("\nALL OK" if failures == 0 else "\n%d FAILED" % failures)
	OS.remove_logger(watch)
	quit(0 if failures == 0 else 1)


func _check_shader() -> void:
	title("shader")
	# A shader that does not compile lists none.
	var found := AsciiFx.SHADER.get_shader_uniform_list().map(func(u: Dictionary) -> String: return u.name)
	for uniform in UNIFORMS:
		check(found.has(uniform), "has %s" % uniform)
	check(AsciiFx.SHADER.get_mode() == Shader.MODE_SPATIAL, "is spatial")


func _check_atlas() -> void:
	title("atlas")
	var image := fx.atlas.get_image()
	check(image.get_size() == Vector2i(128, 128), "is 128 x 128")
	check(image.get_format() == Image.FORMAT_RGBA8, "is RGBA8")
	var shapes := {}
	for glyph in AsciiFx.GLYPHS.length():
		var cell := image.get_region(Rect2i(Vector2i(glyph % 4, glyph >> 2) * 32, Vector2i(32, 32)))
		var full := 0
		var soft := 0
		var wrong := 0
		for y in 32:
			for x in 32:
				var alpha := cell.get_pixel(x, y).a
				full += int(alpha > 0.99)
				soft += int(alpha > 0.0 and alpha <= 0.99)
				var row: int = AsciiFx.FONT[glyph][y >> 2]
				wrong += int((alpha > 0.99) != ((row >> (x >> 2)) & 1 == 1))
		shapes[cell.get_data()] = true
		check(full >= 100 and soft > 0 and wrong == 0, "%s has a stroke of %d texels and a margin of %d" % [AsciiFx.GLYPHS[glyph], full, soft])
	check(shapes.size() == 16, "all sixteen differ")


func _check_build() -> void:
	title("build")
	check(fx.name == "CozyAsciiFx" and fx.transform == Transform3D.IDENTITY, "CozyAsciiFx stands at the origin")
	var stats := fx.get_stats()
	for feature: String in FEATURES:
		check(stats.features.get(feature, 0) > 0, "%s has %d glyphs" % [feature, stats.features.get(feature, 0)])
	check(stats.lights == 0 and fx.find_children("*", "OmniLight3D", true, false).is_empty(), "no lights")
	var nodes := fx.find_children("*", "GeometryInstance3D", true, false)
	check(nodes.size() == stats.draw_nodes and nodes.size() <= 12, "%d draw nodes" % nodes.size())
	var shadows := 0
	var astray := 0
	for node: MultiMeshInstance3D in nodes:
		shadows += int(node.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF)
		for glyph in _glyphs(node):
			var path := AABB(glyph.at, Vector3.ZERO).expand(glyph.at + glyph.path)
			astray += int(glyph.size > 0.4 or not node.multimesh.custom_aabb.encloses(path) or glyph.index < 0.0 or glyph.index > 15.0)
	check(shadows == 0, "none casts a shadow")
	check(astray == 0, "every glyph is small, known and inside its bounds")
	var rune: MultiMeshInstance3D = fx.get_node("CloisterRunes").get_child(0)
	check(absf(_glyphs(rune)[0].at.y - GROUND) < 0.3, "ground_fn sets the height")


func _check_regions() -> void:
	title("regions")
	check(_showing().size() == FEATURES.size(), "all show until told otherwise")
	for home: String in ["sanctuary", "citadel", "root_hollow", "waystone_cove"]:
		var ids: Array[String] = [home]
		fx.set_active_regions(ids)
		var due := FEATURES.keys().filter(func(f: String) -> bool: return FEATURES[f] == home)
		check(_showing() == due, "%s wakes %s" % [home, due])
	var none: Array[String] = []
	fx.set_active_regions(none)
	check(_showing().is_empty(), "none awake, none shown")
	var all: Array[String] = ["sanctuary", "citadel", "root_hollow", "waystone_cove"]
	fx.set_active_regions(all)
	check(_showing().size() == FEATURES.size(), "all awake, all shown")


func _check_modes() -> void:
	title("modes")
	check(fx.get_mode_name() == "Subtle" and is_equal_approx(_knob("intensity"), 1.0), "starts Subtle at 1.0")
	check(fx.cycle_mode() == "Vibrant" and is_equal_approx(_knob("intensity"), 1.8), "then Vibrant at 1.8")
	fx.spawn_spell_burst(Vector3.UP)
	check(fx.cycle_mode() == "Off" and _knob("intensity") == 0.0, "then Off at 0")
	check(_showing().is_empty() and not fx.get_node("SpellBurst").visible, "Off hides everything")
	fx.spawn_spell_burst(Vector3.UP)
	fx.step(TICK, Vector3.ZERO)
	check(not fx.get_stats().burst_live, "and no burst starts")
	check(fx.cycle_mode() == "Subtle" and _showing().size() == FEATURES.size(), "and round to Subtle")
	fx.set_mode(AsciiFx.AsciiMode.VIBRANT)
	check(fx.get_mode_name() == "Vibrant", "set_mode picks one")
	fx.set_mode(99)
	check(fx.get_mode_name() == "Off", "and is held to the three")
	fx.set_mode(AsciiFx.AsciiMode.SUBTLE)


func _check_reveal() -> void:
	title("reveal")
	var wrong := 0
	for k in 41:
		var amount := 1.0 - absf(k / 20.0 - 1.0)
		fx.set_reveal(amount)
		fx.step(TICK, Vector3(0, 10, 10))
		wrong += int(not is_equal_approx(_knob("reveal"), amount))
	check(wrong == 0, "goes 0 to 1 and back")
	fx.set_reveal(7.0)
	check(_knob("reveal") == 1.0, "is held to 1")
	fx.set_reveal(0.0)


func _check_burst() -> void:
	title("burst")
	var node: MultiMeshInstance3D = fx.get_node("SpellBurst")
	var at := Vector3(3, 1, -2)
	check(not node.visible, "sleeps until called")
	fx.spawn_spell_burst(at)
	var near := 0
	for glyph in _glyphs(node):
		near += int(glyph.at.distance_to(at) < 0.3)
	check(node.visible and near == 10, "%d glyphs spring from the spot" % near)
	for k in 90:
		fx.step(TICK, Vector3.ZERO)
	check(not node.visible, "gone a second and a half later")
	for k in 40:
		fx.spawn_spell_burst(at, 24)
	fx.spawn_spell_burst(at, 0)
	fx.spawn_spell_burst(at, 5000)
	check(node.multimesh.instance_count == AsciiFx.BURST_POOL, "the pool never grows")
	check(fx.find_children("SpellBurst*", "", true, false).size() == 1, "and there is one node")


func _check_time() -> void:
	title("time")
	for mode: int in [AsciiFx.AsciiMode.SUBTLE, AsciiFx.AsciiMode.VIBRANT, AsciiFx.AsciiMode.OFF]:
		fx.set_mode(mode)
		_time("%s tick" % fx.get_mode_name(), func(_k: int) -> void: fx.step(TICK, Vector3(0, 10, 10)))
	fx.set_mode(AsciiFx.AsciiMode.VIBRANT)
	_time("tick with a reveal and a burst every tenth", func(k: int) -> void:
		fx.set_reveal(fposmod(k * 0.01, 1.0))
		if k % 10 == 0:
			fx.spawn_spell_burst(Vector3.UP, 24)
		fx.step(TICK, Vector3(0, 10, 10)))
	_time("burst of 24 on its own", func(_k: int) -> void: fx.spawn_spell_burst(Vector3.UP, 24))
	fx.set_mode(AsciiFx.AsciiMode.SUBTLE)
	fx.set_reveal(0.0)


func _check_anchors() -> void:
	title("anchors")
	fx.set_mode(AsciiFx.AsciiMode.VIBRANT)
	fx.setup(func(_x: float, _z: float) -> float: return GROUND, {
		"waystone": Vector3(1, 2, 3), "waystone_yaw": 0.0, "citadel": Vector2(5, 5),
		"chests": {"citadel": Vector3(14.2, 2.0, -11.2)}})
	var halo: Node3D = fx.get_node("WaystoneHalo")
	check(halo.position.is_equal_approx(Vector3(1, 2 + AsciiFx.HALO_HEIGHT, 3)), "the halo moves with its anchor")
	check(fx.has_node("ChestShimmer_citadel") and not fx.has_node("ChestShimmer_root_hollow"), "chests are as given")
	check(fx.get_mode_name() == "Vibrant" and is_equal_approx(_knob("intensity"), 1.8), "a second setup keeps the mode")
	check(fx.get_stats().materials == 4 and fx.find_children("SpellBurst*", "", true, false).size() == 1, "and leaves nothing behind")
	fx.setup(func(_x: float, _z: float) -> float: return GROUND)
	fx.set_mode(AsciiFx.AsciiMode.SUBTLE)
	fx.step(TICK, Vector3.ZERO)


# Helpers

func _showing() -> Array:
	return FEATURES.keys().filter(func(f: String) -> bool: return fx.get_node(f).visible)


## What was sent to the graphics card. Headless keeps the buffer but not the single instances.
func _glyphs(node: MultiMeshInstance3D) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var b := node.multimesh.buffer
	for k in range(0, b.size(), AsciiFx.STRIDE):
		if b[k] > 0.0:
			out.append({"size": b[k], "at": Vector3(b[k + 3], b[k + 7], b[k + 11]),
				"path": Vector3(b[k + 1], b[k + 5], b[k + 9]), "index": b[k + 16]})
	return out


## The value all the materials share, or NAN if they differ.
func _knob(title_of: String) -> float:
	var value: float = fx.materials[0].get_shader_parameter(title_of)
	for m in fx.materials:
		if m.get_shader_parameter(title_of) != value:
			return NAN
	return value


func _time(what: String, job: Callable) -> void:
	const TIMES := 2000
	var worst := 0
	var total := 0
	for k in TIMES:
		var began := Time.get_ticks_usec()
		job.call(k)
		var took := Time.get_ticks_usec() - began
		total += took
		worst = maxi(worst, took)
	var mean := total / 1000.0 / TIMES
	check(mean < TICK_LIMIT_MS, "%s: %.4f ms on average, %.3f at worst" % [what, mean, worst / 1000.0])


func title(text: String) -> void:
	print("\n", text)


func check(ok: bool, what: String) -> void:
	print("  ok    " if ok else "  FAIL  ", what)
	failures += int(not ok)
