extends SceneTree
## Plays the whole diorama without a window: walks it, turns it, casts and reveals.
## Lines marked "ok" and "FAIL" are requirements; the rest are measurements.
##
##   godot --headless --path game --script res://diorama/tests/verify_diorama.gd
##
## The headless renderer draws nothing, so nothing here judges how it looks.

const Main := preload("res://diorama/scripts/diorama_main.gd")
const Layout := preload("res://diorama/scripts/island_layout.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Kinematics := preload("res://diorama/scripts/wizard_kinematics.gd")
const Wizard := preload("res://diorama/scripts/wizard_controller.gd")
const IsoCamera := preload("res://diorama/scripts/iso_camera.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

const DT := 1.0 / 60.0
const SCRIPTS: Array[String] = ["diorama_main", "diorama_palette", "glb_loader", "island_builder", "island_layout",
	"island_props", "iso_camera", "spring_dynamics", "staff_bolt", "wizard_controller", "wizard_kinematics", "wizard_mesh"]
const SHADERS: Array[String] = ["cobalt_water", "crystal_glow", "pixel_outline_reveal", "starfield_backdrop",
	"toon_pixel_surface", "waterfall"]
const TEXTURES := {
	"bark": Vector2i(128, 128), "castle_brick": Vector2i(128, 128), "castle_window": Vector2i(64, 96),
	"cliff_stone": Vector2i(128, 128), "cobble": Vector2i(128, 128), "crystal_facet": Vector2i(64, 64),
	"foliage": Vector2i(128, 128), "lantern_pane": Vector2i(32, 32), "wizard_cloak": Vector2i(256, 128),
}

const MODELS: Array[String] = ["bridge", "castle", "crystal_cluster", "crystal_cluster_alt", "pedestal_lantern",
	"tree_hero", "tree_small", "wizard"]
const BONES: Array[String] = ["Root", "Pelvis_Cloak", "Foot_L", "Foot_R", "Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"]

var diorama: Main
var camera: Camera3D
var failed := 0
var watch := Watch.new()


## Counts what the engine complains about, so a script error can't pass unnoticed.
class Watch extends Logger:
	var lines: Array[String] = []
	var _lock := Mutex.new()

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _backtraces: Array[ScriptBacktrace]) -> void:
		_lock.lock()
		lines.append("%s:%d %s" % [file, line, rationale if rationale != "" else code])
		_lock.unlock()


func _initialize() -> void:
	OS.add_logger(watch)
	create_timer(240.0).timeout.connect(func() -> void:
		print("FAIL  timed out")
		quit(1))
	_run.call_deferred()


func check(ok: bool, what: String) -> void:
	print(("ok    " if ok else "FAIL  ") + what)
	if not ok:
		failed += 1


func note(what: String) -> void:
	print("      " + what)


func title(what: String) -> void:
	print("\n== " + what)


func key(code: Key) -> void:
	for down: bool in [true, false]:
		root.push_input(_key_event(code, down))


func _key_event(code: Key, down: bool) -> InputEventKey:
	var e := InputEventKey.new()
	e.keycode = code
	e.physical_keycode = code
	e.pressed = down
	return e


func tick(count := 1, move := Vector2.ZERO, cast := false) -> void:
	for i in count:
		diorama.step(DT, move, cast)


func settle() -> void:
	for i in 60:
		tick()
		if diorama.iso_camera.is_settled():
			return


func on_screen(p: Vector3) -> Vector2:
	return camera.unproject_position(p)


func _run() -> void:
	_files()
	diorama = (load("res://diorama/diorama.tscn") as PackedScene).instantiate()
	root.add_child(diorama)
	diorama.set_physics_process(false)
	await process_frame
	camera = diorama.iso_camera.camera
	_materials()
	await _scene()
	_view()
	_models()
	_falls()
	_walk()
	_edges()
	await _bolts()
	_reveal()
	_turning()
	_options()
	title("Engine log")
	OS.remove_logger(watch)
	for line in watch.lines:
		note(line)
	check(watch.lines.is_empty(), "no engine errors or warnings, %d logged" % watch.lines.size())
	if failed > 0:
		print("\n%d CHECKS FAILED" % failed)
		quit(1)
		return
	print("\nALL CHECKS PASSED, leaving with Esc")
	key(KEY_ESCAPE)
	# Quitting ends the program before this resumes.
	for i in 5:
		await process_frame
	print("FAIL  Esc did not quit")
	quit(1)


# ---------------------------------------------------------------------- files

func _listed(folder: String, ending: String) -> int:
	var count := 0
	for file in DirAccess.get_files_at("res://diorama/" + folder):
		count += int(file.ends_with(ending))
	return count


func _files() -> void:
	title("Scripts, shaders and textures")
	for file in SCRIPTS:
		var script := load("res://diorama/scripts/%s.gd" % file) as GDScript
		check(script != null and script.can_instantiate(), "%s.gd" % file)
	check(_listed("scripts", ".gd") == SCRIPTS.size(), "%d scripts, none unlisted" % SCRIPTS.size())
	for file in SHADERS:
		# A shader that fails to compile reports no uniforms, headless included.
		var shader := load("res://diorama/shaders/%s.gdshader" % file) as Shader
		check(shader != null and not shader.get_shader_uniform_list().is_empty(), "%s.gdshader compiles" % file)
	check(_listed("shaders", ".gdshader") == SHADERS.size(), "%d shaders, none unlisted" % SHADERS.size())
	for file: String in TEXTURES:
		var image := Image.load_from_file(ProjectSettings.globalize_path(Pal.TEXTURE_DIR + file + ".png"))
		var used := Vector2i(Pal.load_tex(file).get_size())
		check(image != null and image.get_size() == TEXTURES[file] and used == TEXTURES[file],
			"%s.png is %dx%d and loads" % [file, used.x, used.y])
	check(_listed("assets/textures", ".png") == TEXTURES.size(), "%d textures, none unlisted" % TEXTURES.size())


## Every material that paints something in the world, sky and outline included.
func painted() -> Array[Material]:
	var found: Array[Material] = [diorama.sky_paint]
	for n in diorama.world.find_children("*", "GeometryInstance3D", true, false):
		if n.owner == null and n.get_parent().is_queued_for_deletion():
			continue      # A finished bolt, gone at the end of the frame.
		var made: Array[Material] = []
		if n.material_override != null:
			made.append(n.material_override)
		else:
			var mesh: Mesh = n.multimesh.mesh if n is MultiMeshInstance3D else n.mesh
			for i in mesh.get_surface_count():
				var worn: Material = n.get_surface_override_material(i) if n is MeshInstance3D else null
				made.append(worn if worn != null else mesh.surface_get_material(i))
		for m in made:
			if m == null:
				check(false, "%s has a material" % n.name)
			elif not found.has(m):
				found.append(m)
	return found


func _materials() -> void:
	title("Materials in use")
	tick(1, Vector2.ZERO, true)     # A bolt, so its materials count too.
	var uses := {}
	var shaded := 0
	var plain := 0
	var untextured := 0
	for m in painted():
		if m is ShaderMaterial:
			var file: String = m.shader.resource_path.get_file().get_basename()
			uses[file] = uses.get(file, 0) + 1
			for slot: String in ["albedo_tex", "facet_tex"]:
				if (file == "toon_pixel_surface" and slot == "albedo_tex") or (file == "crystal_glow" and slot == "facet_tex"):
					untextured += int(m.get_shader_parameter(slot) == null)
		else:
			plain += 1
			shaded += int(not (m is BaseMaterial3D and m.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED))
	for file in SHADERS:
		check(uses.get(file, 0) > 0, "%s paints %d materials" % [file, uses.get(file, 0)])
	check(untextured == 0, "every surface and crystal has its texture")
	check(shaded == 0, "no StandardMaterial3D fallback stands in for a shader")
	note("%d unshaded StandardMaterial3D on purpose: contact shadow, eyes, spray, motes, bolt sparks" % plain)
	tick(120)


# ---------------------------------------------------------------------- scene

func _scene() -> void:
	title("Scene and project")
	check(ProjectSettings.get_setting("application/run/main_scene") == "res://diorama/diorama.tscn", "main scene is the diorama")
	check(ProjectSettings.get_setting("display/window/size/viewport_width") == 1440
		and ProjectSettings.get_setting("display/window/size/viewport_height") == 810
		and ProjectSettings.get_setting("display/window/stretch/mode") == "disabled", "1440x810 window, stretch disabled")
	var world := diorama.world
	check(world.size == Vector2i(480, 270), "SubViewport is %s" % world.size)
	check(world.msaa_3d == Viewport.MSAA_DISABLED and world.screen_space_aa == Viewport.SCREEN_SPACE_AA_DISABLED
		and not world.use_taa and not world.use_debanding, "no MSAA, screen-space AA, TAA or debanding")
	check(world.scaling_3d_mode == Viewport.SCALING_3D_MODE_BILINEAR and world.scaling_3d_scale == 1.0, "3D drawn at 1:1")
	check(diorama.view.texture_filter == CanvasItem.TEXTURE_FILTER_NEAREST and not diorama.view.stretch
		and world.canvas_item_default_texture_filter == Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST, "enlarged with nearest filtering")
	check(diorama.get_node("Backdrop").color.to_html(false) == "090518", "letterbox is #090518")

	for want: Array in [[Vector2i(1440, 810), 3, Vector2i.ZERO], [Vector2i(1920, 1080), 4, Vector2i.ZERO],
			[Vector2i(1366, 768), 2, Vector2i(203, 114)], [Vector2i(300, 200), 1, Vector2i(-90, -35)]]:
		var fit := Main.fit_view(want[0])
		check(fit.size == Main.VIEW * want[1] and fit.position == want[2], "%s window: %dx at %s" % [want[0], want[1], want[2]])
	var opening := root.size
	for want: Array in [[Vector2i(1920, 1080), 4.0], [Vector2i(1440, 810), 3.0]]:
		root.size = want[0]
		await process_frame
		check(diorama.view.scale == Vector2.ONE * want[1] and diorama.view.position == Vector2.ZERO,
			"resizing to %s redraws at %dx" % [want[0], want[1]])
	root.size = opening
	await process_frame

	var env := diorama.environment
	check(env.background_mode == Environment.BG_SKY and env.sky.sky_material == diorama.sky_paint, "starfield sky")
	check(env.ambient_light_source == Environment.AMBIENT_SOURCE_COLOR
		and env.reflected_light_source == Environment.REFLECTION_SOURCE_DISABLED, "ambient is a colour, no sky reflections")
	check(env.ambient_light_color.to_html(false) == "2a1b54", "ambient is #2a1b54")
	# Writing to the sky's own material each frame would rebuild its radiance map.
	var own: Array[String] = []
	for u in diorama.sky_paint.shader.get_shader_uniform_list():
		own.append(u.name)
	check(not own.has("clock") and not own.has("sky_clock") and ProjectSettings.has_setting("shader_globals/sky_clock"),
		"the sky's clock is a global, not one of its own uniforms %s" % [own])
	check(env.tonemap_mode == Environment.TONE_MAPPER_ACES and env.glow_enabled and env.glow_intensity <= 0.6, "gentle ACES and glow")
	var suns := diorama.world.find_children("*", "DirectionalLight3D", true, false)
	check(suns.size() == 1 and diorama.moon.shadow_enabled and diorama.moon.visible, "one moon, casting shadows")
	var lights := diorama.world.find_children("*", "OmniLight3D", true, false).size()
	var tris := 0
	for n in diorama.world.find_children("*", "MeshInstance3D", true, false):
		tris += n.mesh.get_faces().size() / 3
	note("%d triangles, %d point lights" % [tris, lights])
	check(diorama.wizard.transform == Transform3D.IDENTITY and diorama.wizard.get_parent() == world, "wizard's parent stands at the world origin")


func _view() -> void:
	title("Opening view")
	key(KEY_R)
	var kin := diorama.wizard.kin
	check(diorama.iso_camera.yaw_index == 0 and absf(camera.global_rotation.y) < 1e-5
		and absf(rad_to_deg(camera.global_rotation.x) + 30.0) < 1e-3, "camera at yaw 0, pitch -30")
	check(camera.projection == Camera3D.PROJECTION_ORTHOGONAL and camera.size == 11.5 and camera.current, "orthographic, 11.5 m tall")
	check(kin.ground_pos.distance_to(Layout.SPAWN_POS) < 1e-4 and absf(kin.yaw - PI * 0.75) < 1e-4,
		"wizard at the overlook, facing %s" % kin.facing)
	check(kin.facing.x > 0.7 and kin.facing.z < -0.7 and kin.facing.dot(camera.global_basis.z) < -0.5,
		"looking along the bridge, moon of the cloak to the camera")
	check(on_screen(diorama.wizard.visual_position() + Vector3.UP * 0.6).distance_to(Vector2(240, 135)) < 1.5, "wizard centred")

	key(KEY_3)
	tick(180)
	var frame := Rect2(0, 0, 480, 270)
	var spawn := on_screen(Layout.SPAWN_POS)
	var door := on_screen(Layout.CASTLE_DOOR_POS)
	var tree: Array = Layout.TREES[0]
	var hero := on_screen(Vector3(tree[0], tree[1] + tree[4] * 0.5, tree[2]))
	var west := on_screen(Layout.from_uv(Layout.BRIDGE_U0, 0.0))
	var east := on_screen(Layout.from_uv(Layout.BRIDGE_U1, 0.0))
	var middle := (west + east) * 0.5
	check(frame.has_point(spawn) and spawn.x < 200 and spawn.y > 160, "overlook bottom left at %s" % spawn.round())
	check(frame.has_point(door) and door.x > 280 and door.y < 110, "castle door top right at %s" % door.round())
	check(frame.has_point(hero) and hero.x < 160 and hero.y > 70 and hero.y < 200, "hero tree middle left at %s" % hero.round())
	check(west.x < east.x and west.y > east.y and middle.distance_to(Vector2(240, 135)) < 70, "bridge climbs across the middle, %s to %s" % [
		west.round(), east.round()])
	key(KEY_2)
	settle()


# --------------------------------------------------------------------- models

## A model under `parent`, with each named mesh casting a shadow or not as given.
func _model(parent: Node3D, label: String, meshes: Dictionary) -> void:
	var node := parent.get_node_or_null(label)
	var ok := node != null
	for part: String in meshes:
		var mesh := node.find_child(part, true, false) as MeshInstance3D if ok else null
		ok = ok and mesh != null and (mesh.cast_shadow != GeometryInstance3D.SHADOW_CASTING_SETTING_OFF) == meshes[part]
	check(ok, "%s: %s" % [label, ", ".join(meshes.keys().map(
		func(part: String) -> String: return part + (" casts a shadow" if meshes[part] else " casts none")))])


func _models() -> void:
	title("Models")
	for file in MODELS:
		check(FileAccess.file_exists("res://diorama/assets/models/%s.glb" % file), "%s.glb" % file)
	check(_listed("assets/models", ".glb") == MODELS.size(), "%d models, none unlisted" % MODELS.size())

	_model(diorama.builder, "Castle", {"CastleBody": true, "CastleGlow": false})
	_model(diorama.builder, "Bridge", {"BridgeBody": true, "BridgeLanternGlow": false})
	_model(diorama.props, "PedestalLantern", {"PedestalBody": true, "PedestalLanternGlow": false})
	for i in Layout.TREES.size():
		_model(diorama.props, "Tree%d" % i, {"TreeTrunk": true, "TreeCanopy": true})
	var pulses := {}
	for i in Layout.CRYSTALS.size():
		_model(diorama.props, "Crystals%d" % i, {"CrystalBase": true, "CrystalShards": false})
		var shards := diorama.props.get_node("Crystals%d" % i).find_child("CrystalShards", true, false) as MeshInstance3D
		pulses[(shards.mesh.surface_get_material(0) as ShaderMaterial).get_shader_parameter("pulse_phase")] = true
	check(pulses.size() == Layout.CRYSTALS.size(), "each crystal cluster pulses in its own time")

	var wizard := diorama.wizard
	var figure := wizard.wizard
	check(figure.skeleton != null and figure.skeleton.get_bone_count() == BONES.size()
		and BONES.all(func(bone: String) -> bool: return figure.skeleton.find_bone(bone) >= 0), "wizard has its %d bones" % BONES.size())
	for clip: String in ["Idle", "Walk", "Cast"]:
		var stepped := figure.anim_player.has_animation(clip)
		var tracks := 0
		if stepped:
			var anim := figure.anim_player.get_animation(clip)
			tracks = anim.get_track_count()
			for i in tracks:
				stepped = stepped and anim.track_get_interpolation_type(i) == Animation.INTERPOLATION_NEAREST
		check(stepped and tracks > 0, "%s: %d tracks, all stepped" % [clip, tracks])

	key(KEY_R)
	tick(30)
	var rest := figure.crystal_world_position().y
	var lift := 0.0
	var played := 0
	key(KEY_Z)
	for i in 60:
		tick()
		if figure.anim_player.assigned_animation == "Cast":
			played += 1
			lift = maxf(lift, figure.crystal_world_position().y - rest)
	check(lift > 0.08, "Z plays Cast, lifting the crystal %.3f m" % lift)
	check(absf(played * DT - Wizard.CAST_TIME) < 0.08 and figure.anim_player.assigned_animation == "Idle",
		"for %.2f s, then back to Idle" % (played * DT))
	tick(10, Vector2(1, -1).normalized())
	check(figure.anim_player.assigned_animation == "Walk", "walking plays Walk")
	tick(90)      # The bolt burns out.
	key(KEY_R)


# ----------------------------------------------------------------- waterfalls

func _falls() -> void:
	title("Waterfalls")
	key(KEY_R)
	var solids: Array[Dictionary] = []
	for group: Node3D in [diorama.builder, diorama.props]:
		for n in group.find_children("*", "MeshInstance3D", true, false):
			# The foam at its foot is part of the fall.
			if not String(n.name) in ["UpperFall", "LowerFall", "Foam", "FoamBlue"]:
				solids.append({"mesh": n.mesh.generate_triangle_mesh(), "inv": n.global_transform.affine_inverse()})
	for want: Array in [["UpperFall", "MainBasin", Layout.UPPER_WATER_Y, Layout.MAIN_WATER_Y, 0.70],
			["LowerFall", "PlungePool", Layout.MAIN_WATER_Y, Layout.POOL_WATER_Y, 0.90]]:
		var mesh: Mesh = diorama.builder.get_node(want[0]).mesh
		var arrays := mesh.surface_get_arrays(0)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
		var rows := {}      # height by UV.y
		var foot := Vector2.ZERO
		var feet := 0
		for i in points.size():
			rows[snappedf(uvs[i].y, 1e-4)] = points[i].y
			if uvs[i].y > 0.999:
				foot += Vector2(points[i].x, points[i].z)
				feet += 1
		var order := rows.keys()
		order.sort()
		var falling := true
		for i in range(1, order.size()):
			falling = falling and rows[order[i]] < rows[order[i - 1]]
		check(falling and order[0] == 0.0 and order[-1] == 1.0 and absf(rows[0.0] - want[2]) < 0.06 and rows[1.0] <= want[3] + 0.02,
			"%s: UV.y 0 at the crest (y %.2f) to 1 at the splash (y %.2f)" % [want[0], rows[0.0], rows[1.0]])
		var splash: Vector2 = diorama.builder.get_node(want[1]).material_override.get_shader_parameter("splash_pos_a")
		check(splash.distance_to(foot / feet) < 0.25, "%s splash rings start %.2f m from its foot" % [want[0], splash.distance_to(foot / feet)])

		# Look from each patch of the sheet towards the camera, weighted by its size on screen.
		var toward := camera.global_basis.z
		var seen := 0.0
		var whole := 0.0
		for t in range(0, points.size(), 3):
			var size := absf((points[t + 1] - points[t]).cross(points[t + 2] - points[t]).dot(toward))
			for w: Vector3 in [Vector3(0.6, 0.2, 0.2), Vector3(0.2, 0.6, 0.2), Vector3(0.2, 0.2, 0.6), Vector3.ONE / 3.0]:
				var from := points[t] * w.x + points[t + 1] * w.y + points[t + 2] * w.z + toward * 0.02
				var hidden := false
				for solid in solids:
					if not solid.mesh.intersect_segment(solid.inv * from, solid.inv * (from + toward * 45.0)).is_empty():
						hidden = true
						break
				whole += size
				seen += size * float(not hidden)
		check(seen / whole >= want[4], "%s: %.0f%% in plain view at yaw 0 (at least %.0f%%)" % [want[0], 100.0 * seen / whole, 100.0 * want[4]])
	var posts: PackedVector2Array = diorama.builder.get_node("MainBasin").material_override.get_shader_parameter("lantern_pos")
	var astray := 0.0
	for i in 5:
		var lamp: Vector3 = diorama.builder.get_node("BridgeLantern%d" % i).position
		# The light hangs 0.30 m in from its post, over the deck.
		astray = maxf(astray, absf(posts[i].distance_to(Vector2(lamp.x, lamp.z)) - 0.30))
	check(posts.size() == 5 and astray < 0.01, "five lantern reflections sit under the five bridge lantern posts")


# ----------------------------------------------------------------------- walk

## The middle of the route at `u`: along the bridge, round the steps, to the door.
func route(u: float) -> Vector3:
	var v := 0.0
	if u > Layout.STAIR_U0 and u < Layout.STAIR_U1:
		v = Layout.stair_centre(u)
	elif u >= Layout.STAIR_U1:
		v = lerpf(Layout.stair_centre(Layout.STAIR_U1), 0.0, clampf((u - Layout.STAIR_U1) / 1.2, 0.0, 1.0))
	return Layout.from_uv(u, v)


func _walk() -> void:
	title("Overlook to castle door")
	key(KEY_R)
	var wizard := diorama.wizard
	var kin := wizard.kin
	var view := diorama.iso_camera
	var end := Layout.to_uv(Layout.CASTLE_DOOR_POS.x, Layout.CASTLE_DOOR_POS.z).x
	tick(30)
	var dim := diorama.builder.castle_door_light.light_energy
	var slide := 0.0                # drawn boots, pose to pose
	var astray := 0.0               # drawn boots from where the kinematics put them
	var stamp: Array[Vector3] = [Vector3.INF, Vector3.INF]
	var head := Vector2(INF, -INF)
	var off_path := 0
	var sunk := 0.0
	var crawl := 0.0
	var strayed := 0.0
	var hop := 0.0
	var high := -INF
	var steps := kin.step_count
	var ticks := 0
	var poses := wizard.pose_updates
	var last_y := wizard.visual_position().y
	var lit_from := -1
	while kin.ground_pos.distance_to(Layout.CASTLE_DOOR_POS) > 0.15 and ticks < 1200:
		var goal := route(minf(Layout.to_uv(kin.ground_pos.x, kin.ground_pos.z).x + 0.35, end))
		var way := Vector2(goal.x - kin.ground_pos.x, goal.z - kin.ground_pos.z).normalized()
		tick(1, way)      # At yaw 0 the screen's axes are the world's.
		ticks += 1
		var at := kin.ground_pos
		off_path += int(not Layout.is_walkable(at.x, at.z))
		sunk = maxf(sunk, absf(at.y - Layout.get_ground_height(at.x, at.z)))
		high = maxf(high, at.y)
		if ticks > 40:
			head = Vector2(minf(head.x, kin.head_local_offset), maxf(head.y, kin.head_local_offset))
		for i in 2:
			if not kin.foot_planted[i]:
				stamp[i] = Vector3.INF
		if wizard.pose_updates != poses:
			poses = wizard.pose_updates
			for i in 2:
				astray = maxf(astray, wizard.wizard.boots[i].global_position.distance_to(kin.foot_pos[i]))
			for i in 2:
				if kin.foot_planted[i]:
					var boot := wizard.wizard.boots[i].global_position
					if stamp[i].is_finite():
						slide = maxf(slide, boot.distance_to(stamp[i]))
					stamp[i] = boot
			hop = maxf(hop, absf(wizard.visual_position().y - last_y))
			last_y = wizard.visual_position().y
		var texel := view.get_texel_size()
		for axis: Vector3 in [camera.global_basis.x, camera.global_basis.y]:
			var pixels := camera.global_position.dot(axis) / texel
			crawl = maxf(crawl, absf(pixels - roundf(pixels)))
		strayed = maxf(strayed, on_screen(wizard.visual_position() + Vector3.UP * 0.6).distance_to(Vector2(240, 135)))
		if lit_from < 0 and Layout.is_near_castle_door(at):
			lit_from = ticks
	check(kin.ground_pos.distance_to(Layout.CASTLE_DOOR_POS) <= 0.15, "reached the door in %.1f s and %d steps" % [ticks * DT, kin.step_count - steps])
	check(off_path == 0 and sunk < 1e-4, "on walkable ground every tick, exactly at its height")
	check(slide < 0.0005, "planted boots slide %.6f m" % slide)
	check(astray < 0.0005, "drawn boots within %.6f m of their footfalls, on paving, bridge and steps" % astray)
	check(head.y - head.x < 0.25 and kin.bob_preset == 1, "Standard head travel %.3f m (under 0.25)" % (head.y - head.x))
	check(high >= Layout.TERRACE_Y - 0.01 and hop < 0.2, "climbed to %.2f m, %.3f m at most per pose" % [high, hop])
	check(crawl < 0.01, "camera rests on whole pixels (worst %.4f)" % crawl)
	check(strayed < 60.0, "wizard stays within %.0f pixels of the middle" % strayed)
	tick(90)
	var bright := diorama.builder.castle_door_light.light_energy
	check(lit_from > 0 and Layout.is_near_castle_door(kin.ground_pos) and bright > dim * 1.6, "door light swells from %.2f to %.2f" % [dim, bright])
	check(not kin.is_walking and kin.velocity.length() < 0.01 and kin.foot_planted == [true, true], "settles on both feet")

	key(KEY_R)
	var before := Layout.to_uv(kin.ground_pos.x, kin.ground_pos.z)
	var held: Array[Key] = [KEY_W, KEY_D]
	for code in held:
		Input.parse_input_event(_key_event(code, true))
	Input.flush_buffered_events()
	for i in 240:
		diorama._physics_process(DT)
	for code in held:
		Input.parse_input_event(_key_event(code, false))
	Input.flush_buffered_events()
	var after := Layout.to_uv(kin.ground_pos.x, kin.ground_pos.z)
	check(after.x - before.x > 7.0 and absf(after.y - before.y) < 0.05, "holding W and D crosses the bridge, %.1f m" % (after.x - before.x))


## Pushes from a point for two seconds. Returns how the wizard fared.
func push(from: Vector3, way: Vector3) -> Dictionary:
	var kin := diorama.wizard.kin
	diorama.wizard.reset_to(from, atan2(way.x, way.z))
	var off := 0
	for i in 120:
		tick(1, Vector2(way.x, way.z).normalized())
		off += int(not Layout.is_walkable(kin.ground_pos.x, kin.ground_pos.z) or not kin.ground_pos.is_finite())
	var ahead := kin.ground_pos + way.normalized() * 0.25
	return {"off": off, "moved": Vector2(kin.ground_pos.x - from.x, kin.ground_pos.z - from.z).length(),
		"blocked": not Layout.is_walkable(ahead.x, ahead.z), "speed": kin.velocity.length()}


func _edges() -> void:
	title("River and cliffs")
	key(KEY_R)
	var across := Layout.from_uv(0.0, 1.0)
	for want: Array in [
			["over the bridge's downstream parapet", Layout.from_uv(-0.5, 0.0), across],
			["over the bridge's upstream parapet", Layout.from_uv(-0.5, 0.0), -across],
			["off the western cliff", Layout.from_uv(-9.0, 0.0), Layout.from_uv(-1.0, 0.0)]]:
		check(Layout.is_walkable(want[1].x, want[1].z), "starts on the path")
		var r := push(want[1], want[2])
		check(r.off == 0 and r.blocked and r.moved < 2.5 and r.speed < 0.3, "%s: stopped after %.2f m" % [want[0], r.moved])
	# From all over the path, in every direction.
	var off := 0
	var tried := 0
	for u: float in [-9.0, -6.9, -4.6, -2.5, 0.0, 2.5, 4.6, 6.0, 8.6]:
		var from := route(u)
		if not Layout.is_walkable(from.x, from.z):
			check(false, "route at u %.1f is walkable" % u)
			continue
		for i in 16:
			off += push(from, Vector3.BACK.rotated(Vector3.UP, i * TAU / 16.0)).off
			tried += 1
	check(off == 0, "%d pushes in every direction, never off the path" % tried)
	key(KEY_R)


# ---------------------------------------------------------------------- bolts

func _bolts() -> void:
	title("Casting")
	key(KEY_R)
	await process_frame
	var wizard := diorama.wizard
	var world := diorama.world
	var children := world.get_child_count()
	key(KEY_Z)
	tick()
	check(diorama.bolts.size() == 1, "a tap of Z casts one bolt")
	if diorama.bolts.is_empty():
		return
	var bolt := diorama.bolts[0]
	var origin := bolt.global_position
	check(bolt.get_parent() == world and origin.distance_to(wizard.wizard.crystal_world_position()) < 0.01, "from the staff's crystal")
	check(bolt.light.visible and bolt.light.light_energy > 1.0 and bolt.light.omni_range > 3.0, "carrying a light")
	tick(6)
	var flown := bolt.global_position - origin
	check(absf(bolt.travelled - Bolt.SPEED * DT * 6.0) < 0.01 and Vector2(flown.x, flown.z).normalized().dot(Vector2(wizard.kin.facing.x, wizard.kin.facing.z)) > 0.999,
		"flies %.2f m the way the wizard faces" % bolt.travelled)
	var burst_at := -1
	var ticks := 6
	while not diorama.bolts.is_empty() and ticks < 200:
		tick()
		ticks += 1
		if burst_at < 0 and is_instance_valid(bolt) and bolt.bursting:
			burst_at = ticks
	check(burst_at > 0 and diorama.bolts.is_empty(), "bursts after %.2f s, gone after %.2f s" % [burst_at * DT, ticks * DT])
	await process_frame
	check(not is_instance_valid(bolt) and world.get_child_count() == children, "and is freed")

	# From the terrace at the castle wall, which stops it short.
	wizard.reset_to(Layout.CASTLE_DOOR_POS + Vector3(0.0, 0.0, 1.2), PI)
	key(KEY_SPACE)
	tick()
	check(diorama.bolts.size() == 1, "Space casts too")
	var wall := diorama.bolts[0]
	while not wall.bursting and not wall.is_finished():
		tick()
	check(wall.travelled > 0.5 and wall.travelled < 2.0, "the castle stops a bolt after %.2f m" % wall.travelled)
	tick(60)

	wizard.reset_to(Layout.SPAWN_POS, PI * 0.75)
	var most := 0
	var cast := 0
	for i in 180:
		var had := diorama.bolts.size()
		tick(1, Vector2.ZERO, true)
		cast += int(diorama.bolts.size() > had)
		most = maxi(most, diorama.bolts.size())
	check(cast >= 7 and cast <= 9 and most <= 5, "holding cast for 3 s fires %d, %d at once at most" % [cast, most])
	key(KEY_R)
	await process_frame
	check(diorama.bolts.is_empty() and world.get_child_count() == children, "R clears bolts in flight")


# --------------------------------------------------------------------- reveal

## Materials and parts whose reveal is not at `amount`.
func unlike(amount: float) -> int:
	var wrong := 0
	for m in painted():
		if m is ShaderMaterial:
			var got: Variant = m.get_shader_parameter("reveal")
			wrong += int(got == null or absf(got - amount) > 1e-4)
	wrong += int(absf(diorama.wizard.wizard.reveal - amount) > 1e-4)
	for bolt in diorama.bolts:
		wrong += int(absf(bolt.reveal - amount) > 1e-4)
	var ambient := Color("2a1b54").lerp(Color("0a2618"), amount)
	return wrong + int(not diorama.environment.ambient_light_color.is_equal_approx(ambient))


func _reveal() -> void:
	title("Circuit reveal")
	key(KEY_R)
	check(diorama.reveal == 0.0 and unlike(0.0) == 0, "starts as fantasy everywhere")
	for goal: float in [1.0, 0.0]:
		tick(30)
		key(KEY_TAB)
		var jump := 0.0
		var wrong := 0
		var back := 0
		var ticks := 0
		var bolts := 0
		while diorama.reveal != goal and ticks < 200:
			var before := diorama.reveal
			tick(1, Vector2.ZERO, ticks == 10)
			ticks += 1
			bolts = maxi(bolts, diorama.bolts.size())
			jump = maxf(jump, absf(diorama.reveal - before))
			back += int((diorama.reveal - before) * (goal - 0.5) < 0.0)
			if ticks % 9 == 0:
				wrong += unlike(diorama.reveal)
		wrong += unlike(goal)
		check(diorama.reveal == goal and back == 0 and jump < 0.05, "Tab goes smoothly to %d in %.2f s" % [goal, ticks * DT])
		check(wrong == 0 and bolts >= 1, "island, props, wizard, bolt, outline, sky and ambient keep step")
	var plain := diorama.wizard.crystal_light.light_color
	key(KEY_TAB)
	tick(80)
	check(diorama.wizard.crystal_light.light_color != plain and diorama.legend.text.contains("Circuit revealed"), "lights and legend follow")
	key(KEY_R)
	check(diorama.reveal == 1.0 and unlike(1.0) == 0, "R keeps the reveal")
	key(KEY_TAB)
	tick(80)
	check(unlike(0.0) == 0, "and back to fantasy")


# --------------------------------------------------------------------- turning

func _turning() -> void:
	title("Turning the view")
	key(KEY_R)
	var kin := diorama.wizard.kin
	for turn: Array in [[KEY_E, "E", [90.0, 180.0, 270.0, 0.0]], [KEY_Q, "Q", [270.0, 180.0, 90.0, 0.0]]]:
		for want: float in turn[2]:
			key(turn[0])
			settle()
			var yaw := fposmod(rad_to_deg(camera.global_rotation.y), 360.0)
			var error := absf(wrapf(yaw - want, -180.0, 180.0))
			var up_ok := true
			for way: Vector2 in [Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
				# Walk it for real and see which way the wizard went on screen.
				diorama.wizard.reset_to(Layout.SPAWN_POS, 0.0)
				tick(30, way)
				var moved := on_screen(kin.ground_pos) - on_screen(Layout.SPAWN_POS)
				up_ok = up_ok and moved.length() > 5.0 and moved.normalized().dot(way) > 0.999
			check(error < 0.01 and up_ok, "%s to %d degrees: W A S D go up, left, down, right on screen" % [turn[1], want])
	diorama.reset()


# --------------------------------------------------------------------- options

func _options() -> void:
	title("Zoom, pose rate, bob, legend and reset")
	var wizard := diorama.wizard
	key(KEY_R)
	for want: Array in [[KEY_1, 6.5], [KEY_3, 18.5], [KEY_2, 11.5]]:
		key(want[0])
		settle()
		check(absf(camera.size - want[1]) < 1e-4, "%s: %.1f m tall" % [diorama.iso_camera.get_preset_name(), camera.size])
	check(wizard.pose_fps == 15, "opens at 15 poses a second")
	for want: int in [60, 12, 15]:
		key(KEY_T)
		tick(5)
		var before := wizard.pose_updates
		tick(60)
		var made := wizard.pose_updates - before
		check(wizard.pose_fps == want and absi(made - want) <= 1 and diorama.legend.text.contains("%d poses" % want), "T to %d: %d poses in a second" % [want, made])
	var travel: Array[float] = []
	var drawn: Array[float] = []
	var bones := wizard.wizard.skeleton
	for want: String in ["Exaggerated", "Subtle", "Standard"]:
		key(KEY_B)
		wizard.reset_to(Layout.SPAWN_POS, PI * 0.75)
		tick(40, Vector2(1, -1).normalized())
		var head := Vector2(INF, -INF)
		var bone := Vector2(INF, -INF)
		for i in 120:
			tick(1, Vector2(1, -1).normalized())
			head = Vector2(minf(head.x, wizard.kin.head_local_offset), maxf(head.y, wizard.kin.head_local_offset))
			var reach := bones.get_bone_global_pose(wizard.wizard.head_bone).origin.z
			bone = Vector2(minf(bone.x, reach), maxf(bone.y, reach))
		travel.append(head.y - head.x)
		drawn.append(bone.y - bone.x)
		check(Kinematics.BOB_NAMES[wizard.kin.bob_preset] == want and diorama.legend.text.contains(want), "B to %s: head travels %.3f m, drawn %.3f" % [want, travel[-1], drawn[-1]])
	check(travel[1] < travel[2] and travel[2] < travel[0] and travel[2] < 0.25
		and drawn[1] < drawn[2] - 0.03 and drawn[2] < drawn[0] - 0.03, "Subtle < Standard < Exaggerated, drawn too")
	check(diorama.hud.visible and diorama.hud.get_parent() == diorama, "legend shows, outside the pixel view")
	key(KEY_H)
	check(not diorama.hud.visible, "H hides it")
	key(KEY_H)
	check(diorama.hud.visible, "H brings it back")

	for code: Key in [KEY_1, KEY_E, KEY_Z]:
		key(code)
	tick(20, Vector2(1, -1).normalized())
	key(KEY_R)
	var texel := diorama.iso_camera.get_texel_size()
	check(wizard.kin.ground_pos.distance_to(Layout.SPAWN_POS) < 1e-4 and absf(wizard.kin.yaw - PI * 0.75) < 1e-4
		and wizard.kin.velocity == Vector2.ZERO and diorama.bolts.is_empty(), "R puts the wizard back, standing")
	check(camera.size == 11.5 and absf(camera.global_rotation.y) < 1e-5 and diorama.iso_camera.is_settled()
		and on_screen(wizard.visual_position() + Vector3.UP * 0.6).distance_to(Vector2(240, 135)) < 1.5, "and the opening view, at once")
	var rest := camera.global_position
	tick(30)
	check(camera.global_position.distance_to(rest) < texel * 0.01, "with no drift afterwards")
