extends SceneTree
## Loads wizard.glb at runtime and proves it is whole: mesh, skeleton, skin,
## materials with nearest-filtered textures, and both stepped animations playing.
## godot --headless --path game --script res://diorama/blender_spike/opus/check_glb.gd

const GLB := "res://diorama/blender_spike/opus/wizard.glb"
const BONES := ["Root", "Pelvis_Cloak", "Foot_L", "Foot_R", "Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"]
const TEXTURED := ["Cloak", "Wood", "Crystal"]
const LENGTH := 16.0 / 24.0

var failures := 0


func _initialize() -> void:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(GLB), state)
	check("append_from_file returns OK", error == OK, error_string(error))
	if error != OK:
		quit(1)
		return
	var scene := document.generate_scene(state, 24.0)
	check("generate_scene returns a scene", scene != null)
	if scene == null:
		quit(1)
		return
	root.add_child(scene)
	await process_frame     # The player only drives bones once the tree runs.

	var meshes := scene.find_children("*", "MeshInstance3D", true, false)
	var skeletons := scene.find_children("*", "Skeleton3D", true, false)
	var players := scene.find_children("*", "AnimationPlayer", true, false)
	check("one mesh, one skeleton, one player", meshes.size() == 1 and skeletons.size() == 1 and players.size() == 1,
		"%d, %d, %d" % [meshes.size(), skeletons.size(), players.size()])
	if failures == 0:
		check_mesh(meshes[0])
		check_skeleton(skeletons[0])
		for title: String in ["Walk", "Idle"]:
			check_animation(players[0], skeletons[0], title)
	print("RESULT: ", "PASS" if failures == 0 else "%d FAILED" % failures)
	scene.free()
	quit(1 if failures else 0)


func check(what: String, ok: bool, detail := "") -> void:
	if not ok:
		failures += 1
	print("PASS  " if ok else "FAIL  ", what, "" if detail == "" else "  [%s]" % detail)


func check_mesh(node: MeshInstance3D) -> void:
	var triangles := 0
	for s in node.mesh.get_surface_count():
		var count: int = node.mesh.surface_get_arrays(s)[Mesh.ARRAY_INDEX].size() / 3
		triangles += count
		var m := node.mesh.surface_get_material(s) as BaseMaterial3D
		var texture := m.albedo_texture
		print("      ", m.resource_name, ": ", count, " triangles, albedo #", m.albedo_color.to_html(false),
			", texture ", "%dx%d" % [texture.get_width(), texture.get_height()] if texture else "none",
			", emission ", m.emission_energy_multiplier if m.emission_enabled else 0.0)
		if m.resource_name in TEXTURED:
			check(m.resource_name + " keeps its texture, nearest filtered", texture != null and m.texture_filter in [
				BaseMaterial3D.TEXTURE_FILTER_NEAREST, BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS])
	check("nine surfaces, 1400 to 3500 triangles", node.mesh.get_surface_count() == 9 and triangles >= 1400 and triangles <= 3500,
		"%d surfaces, %d triangles" % [node.mesh.get_surface_count(), triangles])
	check("mesh is skinned", node.skin != null and node.skin.get_bind_count() == BONES.size())
	var box := node.mesh.get_aabb()
	check("feet at y = 0", absf(box.position.y) < 0.005, "AABB %s" % box)


func check_skeleton(skeleton: Skeleton3D) -> void:
	var missing := BONES.filter(func(b: String) -> bool: return skeleton.find_bone(b) < 0)
	check("all nine bones", missing.is_empty() and skeleton.get_bone_count() == BONES.size(), "missing %s" % [missing])
	var hand := skeleton.get_bone_global_rest(skeleton.find_bone("Staff")).origin
	check("faces +Z with the staff at -X", hand.x < 0.0 and hand.z > 0.0, "grip %s" % hand)


func check_animation(player: AnimationPlayer, skeleton: Skeleton3D, title: String) -> void:
	check(title + " exists", player.has_animation(title))
	if not player.has_animation(title):
		return
	var animation := player.get_animation(title)
	var stepped := true
	for t in animation.get_track_count():
		stepped = stepped and animation.track_get_interpolation_type(t) == Animation.INTERPOLATION_NEAREST
	check(title + " is stepped, 16 frames at 24 fps", stepped and absf(animation.length - LENGTH) < 0.001,
		"%d tracks, %.4f s, loop_mode %d" % [animation.get_track_count(), animation.length, animation.loop_mode])

	# Play it, and see the skeleton hold between poses and move across them.
	var head := skeleton.find_bone("Head")
	var low := INF
	var high := -INF
	var held := true
	player.play(title)
	for pose in 8:
		player.seek((pose * 2 + 0.25) / 24.0, true)
		var early := skeleton.get_bone_global_pose(head)
		player.seek((pose * 2 + 1.75) / 24.0, true)
		held = held and skeleton.get_bone_global_pose(head).is_equal_approx(early)
		low = minf(low, early.origin.z)
		high = maxf(high, early.origin.z)
	check(title + " holds each pose for two frames", held)
	check(title + " moves the head", high - low > 0.001, "travel %.3f m" % (high - low))
