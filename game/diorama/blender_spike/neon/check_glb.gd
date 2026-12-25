extends SceneTree

const GLB_RES_PATH := "res://diorama/blender_spike/neon/wizard.glb"
const EXPECTED_BONES := [
	"Root", "Pelvis_Cloak", "Foot_L", "Foot_R",
	"Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"
]

func _init() -> void:
	print("=== GODOT HEADLESS GLB VERIFICATION (Contender D - Neon) ===")
	var abs_path := ProjectSettings.globalize_path(GLB_RES_PATH)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(abs_path, state)
	if err != OK:
		printerr("FAIL: append_from_file returned error ", err)
		quit(1)
		return
	print("GLTFDocument.append_from_file: OK")

	var root := doc.generate_scene(state)
	if root == null:
		printerr("FAIL: generate_scene returned null")
		quit(1)
		return
	print("GLTFDocument.generate_scene: OK (root=", root.name, ", type=", root.get_class(), ")")

	# Check GLTF texture samplers for NEAREST filtering (9728 = NEAREST, 9984 = NEAREST_MIPMAP_NEAREST)
	var samplers := state.get_texture_samplers()
	print("GLTF Texture Samplers: ", samplers.size())
	var all_nearest := true
	for i in range(samplers.size()):
		var s := samplers[i]
		print("  Sampler[", i, "] mag_filter=", s.mag_filter, " min_filter=", s.min_filter)
		if s.mag_filter != 9728:
			all_nearest = false
	var images := state.get_images()
	print("Embedded GLTF Images: ", images.size())
	for i in range(images.size()):
		var tex := images[i]
		if tex is Texture2D:
			print("  Image[", i, "] size=", tex.get_width(), "x", tex.get_height())

	# Traverse scene for MeshInstance3D, Skeleton3D, AnimationPlayer
	var meshes: Array[MeshInstance3D] = []
	var skeletons: Array[Skeleton3D] = []
	var anim_players: Array[AnimationPlayer] = []
	_collect_nodes(root, meshes, skeletons, anim_players)

	print("MeshInstance3D count: ", meshes.size())
	var total_tris := 0
	var mat_names := {}
	var min_y := 1e9
	var max_y := -1e9
	for mi in meshes:
		var m := mi.mesh
		if m == null:
			continue
		var aabb := m.get_aabb()
		min_y = min(min_y, aabb.position.y)
		max_y = max(max_y, aabb.position.y + aabb.size.y)
		for s_idx in range(m.get_surface_count()):
			var arr := m.surface_get_arrays(s_idx)
			var indices = arr[Mesh.ARRAY_INDEX]
			var verts = arr[Mesh.ARRAY_VERTEX]
			if indices != null and indices.size() > 0:
				total_tris += indices.size() / 3
			elif verts != null:
				total_tris += verts.size() / 3
			var mat := m.surface_get_material(s_idx)
			if mat != null:
				mat_names[mat.resource_name] = mat
				if mat is BaseMaterial3D:
					var bm := mat as BaseMaterial3D
					if bm.albedo_texture != null:
						print("  Material '", mat.resource_name, "' texture_filter=", bm.texture_filter, " (NEAREST=0, NEAREST_WITH_MIPMAPS=2)")

	print("Total Triangles: ", total_tris)
	print("Unique Materials: ", mat_names.size(), " -> ", mat_names.keys())
	print("Mesh AABB Y range (Godot Y-up): ", snappedf(min_y, 0.0001), " .. ", snappedf(max_y, 0.0001), " m")

	# Verify Skeleton3D and all 9 bones
	if skeletons.is_empty():
		printerr("FAIL: No Skeleton3D found")
		quit(1)
		return
	var skel := skeletons[0]
	print("Skeleton3D '", skel.name, "' bone_count=", skel.get_bone_count())
	var missing_bones: Array[String] = []
	for bn in EXPECTED_BONES:
		if skel.find_bone(bn) == -1:
			missing_bones.append(bn)
	if not missing_bones.is_empty():
		printerr("FAIL: Missing bones: ", missing_bones)
		quit(1)
		return
	print("All 9 expected bones present: OK")

	# Verify AnimationPlayer and Walk / Idle clips
	if anim_players.is_empty():
		printerr("FAIL: No AnimationPlayer found")
		quit(1)
		return
	var ap := anim_players[0]
	var anim_list := ap.get_animation_list()
	print("AnimationPlayer animations: ", anim_list)

	var ok_all := true
	for anim_name in ["Walk", "Idle"]:
		if not ap.has_animation(anim_name):
			printerr("FAIL: Missing animation '", anim_name, "'")
			ok_all = false
			continue
		var anim := ap.get_animation(anim_name)
		var track_count := anim.get_track_count()
		var stepped_tracks := 0
		var non_stepped_tracks := 0
		var loop_match := true
		var head_pos_min := Vector3(1e9, 1e9, 1e9)
		var head_pos_max := Vector3(-1e9, -1e9, -1e9)
		var found_head_pos := false

		for t in range(track_count):
			var interp := anim.track_get_interpolation_type(t)
			if interp == Animation.INTERPOLATION_NEAREST:
				stepped_tracks += 1
			else:
				non_stepped_tracks += 1

			var kcount := anim.track_get_key_count(t)
			if kcount >= 2:
				var v0 = anim.track_get_key_value(t, 0)
				var v_last = anim.track_get_key_value(t, kcount - 1)
				if typeof(v0) == TYPE_VECTOR3 and v0.distance_to(v_last) > 0.001:
					loop_match = false
				elif typeof(v0) == TYPE_QUATERNION and abs(v0.dot(v_last)) < 0.999:
					loop_match = false

			var tpath := str(anim.track_get_path(t))
			if tpath.ends_with(":Head") and anim.track_get_type(t) == Animation.TYPE_POSITION_3D:
				found_head_pos = true
				for k in range(kcount):
					var kv: Vector3 = anim.track_get_key_value(t, k)
					head_pos_min = head_pos_min.min(kv)
					head_pos_max = head_pos_max.max(kv)

		var head_delta := (head_pos_max - head_pos_min) if found_head_pos else Vector3.ZERO
		print("  Animation '", anim_name, "': length=", snappedf(anim.length, 0.0001),
			"s, tracks=", track_count,
			", stepped(NEAREST)=", stepped_tracks,
			", non_stepped=", non_stepped_tracks,
			", loop_endpoints_match=", loop_match,
			", head_pos_range_cm=", snappedf(head_delta.length() * 100.0, 0.01))

		if non_stepped_tracks > 0 or not loop_match:
			ok_all = false
		if anim_name == "Walk" and head_delta.length() < 0.05:
			printerr("FAIL: Walk head movement too small: ", head_delta.length())
			ok_all = false

	if not all_nearest:
		printerr("WARN: Not all GLTF samplers have mag_filter=NEAREST (9728)")
		ok_all = false

	root.free()
	if ok_all:
		print("=== GODOT VERIFICATION PASSED ===")
		quit(0)
	else:
		printerr("=== GODOT VERIFICATION FAILED ===")
		quit(1)


func _collect_nodes(n: Node, meshes: Array[MeshInstance3D], skeletons: Array[Skeleton3D], anim_players: Array[AnimationPlayer]) -> void:
	if n is MeshInstance3D:
		meshes.append(n)
	elif n is Skeleton3D:
		skeletons.append(n)
	elif n is AnimationPlayer:
		anim_players.append(n)
	for c in n.get_children():
		_collect_nodes(c, meshes, skeletons, anim_players)
