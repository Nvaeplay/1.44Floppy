extends SceneTree

const GLB_PATH := "res://diorama/blender_spike/helium/wizard.glb"
const EXPECTED_BONES := [
	"Root", "Pelvis_Cloak", "Foot_L", "Foot_R",
	"Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"
]


func _init() -> void:
	call_deferred("_run_async")


func _run_async() -> void:
	await process_frame
	var exit_code := await _run_checks()
	quit(exit_code)


func _run_checks() -> int:
	print("=== Contender C (Helium) GLB Headless Verification ===")
	var abs_path := ProjectSettings.globalize_path(GLB_PATH)
	print("GLB path: ", GLB_PATH, " (", abs_path, ")")

	var f := FileAccess.open(GLB_PATH, FileAccess.READ)
	if f == null:
		push_error("FAIL: Cannot open GLB file")
		return 1
	var glb_size := f.get_length()
	f.close()
	print("GLB size bytes: ", glb_size)

	# Inspect raw GLB JSON chunk for sampler filter & animation interpolation metadata
	var sampler_info := _inspect_glb_json(GLB_PATH)
	print("glTF JSON check: ", sampler_info)

	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(abs_path, state)
	if err != OK:
		push_error("FAIL: GLTFDocument.append_from_file failed with code %d" % err)
		return 1
	print("PASS: GLTFDocument.append_from_file == OK")

	var scene_root := doc.generate_scene(state)
	if scene_root == null:
		push_error("FAIL: generate_scene returned null")
		return 1
	root.add_child(scene_root)

	# Collect nodes
	var meshes: Array[MeshInstance3D] = []
	var skeletons: Array[Skeleton3D] = []
	var anim_players: Array[AnimationPlayer] = []
	_walk_tree(scene_root, meshes, skeletons, anim_players)

	var failures := 0

	# Mesh / Triangle / Material / Texture check
	var total_tris := 0
	var total_verts := 0
	var mat_names: Array[String] = []
	var nearest_tex_count := 0
	var tex_count := 0

	for mi in meshes:
		var m := mi.mesh
		if m == null:
			continue
		for s in range(m.get_surface_count()):
			var arr := m.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var idxs: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			total_verts += verts.size()
			if idxs.size() > 0:
				total_tris += idxs.size() / 3
			else:
				total_tris += verts.size() / 3
			var mat := m.surface_get_material(s)
			if mat != null:
				var mn := mat.resource_name if mat.resource_name != "" else mat.get_class()
				if not mat_names.has(mn):
					mat_names.append(mn)
				if mat is BaseMaterial3D:
					var bm := mat as BaseMaterial3D
					if bm.albedo_texture != null:
						tex_count += 1
						var tf := bm.texture_filter
						var is_nearest := (
							tf == BaseMaterial3D.TEXTURE_FILTER_NEAREST
							or tf == BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
							or tf == BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC
						)
						if is_nearest:
							nearest_tex_count += 1
						print("  Tex mat '%s': %dx%d filter=%d nearest=%s emission=%s" % [
							mn,
							bm.albedo_texture.get_width(),
							bm.albedo_texture.get_height(),
							tf,
							str(is_nearest),
							str(bm.emission_enabled)
						])

	print("Meshes: %d | Surfaces verts: %d | Triangles: %d | Materials (%d): %s" % [
		meshes.size(), total_verts, total_tris, mat_names.size(), str(mat_names)
	])
	if total_tris < 1400 or total_tris > 3500:
		print("WARN: Triangles %d outside 1400-3500 target" % total_tris)
	else:
		print("PASS: Triangle count within budget (%d)" % total_tris)
	if tex_count < 3:
		push_error("FAIL: Expected >= 3 textured materials, found %d" % tex_count)
		failures += 1
	else:
		print("PASS: Found %d textured materials (%d nearest-filtered in Godot material)" % [tex_count, nearest_tex_count])

	# Skeleton check
	if skeletons.is_empty():
		push_error("FAIL: No Skeleton3D found")
		return 1
	var skel := skeletons[0]
	var bone_names: Array[String] = []
	for bi in range(skel.get_bone_count()):
		bone_names.append(skel.get_bone_name(bi))
	print("Skeleton3D bones (%d): %s" % [skel.get_bone_count(), str(bone_names)])
	var missing_bones: Array[String] = []
	for eb in EXPECTED_BONES:
		if not bone_names.has(eb):
			missing_bones.append(eb)
	if not missing_bones.is_empty() or skel.get_bone_count() != 9:
		push_error("FAIL: Bone mismatch (count=%d, missing=%s)" % [skel.get_bone_count(), str(missing_bones)])
		failures += 1
	else:
		print("PASS: All 9 required bones present")

	# AnimationPlayer check
	if anim_players.is_empty():
		push_error("FAIL: No AnimationPlayer found")
		return 1
	var ap := anim_players[0]
	var anim_list := ap.get_animation_list()
	print("AnimationPlayer clips (%d): %s" % [anim_list.size(), str(anim_list)])

	for required in ["Walk", "Idle"]:
		if not ap.has_animation(required):
			push_error("FAIL: Missing animation '%s'" % required)
			failures += 1
			continue
		var anim := ap.get_animation(required)
		var tracks := anim.get_track_count()
		var nearest_tracks := 0
		var non_nearest_tracks := 0
		var loop_mismatches := 0
		for ti in range(tracks):
			var interp := anim.track_get_interpolation_type(ti)
			if interp == Animation.INTERPOLATION_NEAREST:
				nearest_tracks += 1
			else:
				non_nearest_tracks += 1
			var kc := anim.track_get_key_count(ti)
			if kc >= 2:
				var v0 = anim.track_get_key_value(ti, 0)
				var v1 = anim.track_get_key_value(ti, kc - 1)
				if not _values_match(v0, v1):
					loop_mismatches += 1
		print("  Clip '%s': len=%.4fs tracks=%d nearest=%d other=%d loop_mismatches=%d" % [
			required, anim.length, tracks, nearest_tracks, non_nearest_tracks, loop_mismatches
		])
		if non_nearest_tracks > 0:
			print("  WARN: Clip '%s' has %d non-NEAREST tracks" % [required, non_nearest_tracks])
		else:
			print("  PASS: Clip '%s' all tracks INTERPOLATION_NEAREST (stepped)" % required)
		if loop_mismatches > 0:
			print("  WARN: Clip '%s' has %d loop endpoint mismatches" % [required, loop_mismatches])
		else:
			print("  PASS: Clip '%s' loop endpoints match" % required)

	# Measure Walk head forward/back travel via Skeleton3D global pose sampling (after scene enters tree!)
	if ap.has_animation("Walk") and bone_names.has("Head"):
		var head_idx := skel.find_bone("Head")
		var walk_anim := ap.get_animation("Walk")
		var min_z := 999.0
		var max_z := -999.0
		var min_y := 999.0
		var max_y := -999.0
		var z_samples: Array[float] = []
		ap.active = true
		ap.play("Walk")
		ap.speed_scale = 0.0
		for step in range(9):
			# Sample at midpoint of each 2-frame hold (+0.02s) for poses 0..7, and exact end for loop check
			var t := minf(float(step) * (2.0 / 24.0) + (0.02 if step < 8 else 0.0), walk_anim.length)
			ap.seek(t, true)
			ap.advance(0.0)
			await process_frame
			var gp := skel.get_bone_global_pose(head_idx)
			# Head tip approx 0.21 m above bone origin along bone local Y
			var p := gp.origin + gp.basis * Vector3(0.0, 0.21, 0.0)
			z_samples.append(snappedf(p.z, 0.0001))
			min_z = minf(min_z, p.z)
			max_z = maxf(max_z, p.z)
			min_y = minf(min_y, p.y)
			max_y = maxf(max_y, p.y)
		var travel_cm := (max_z - min_z) * 100.0
		var bob_y_cm := (max_y - min_y) * 100.0
		print("Walk Head global Z samples (m): ", z_samples)
		print("Walk Head travel: forward/back=%.2f cm | vertical=%.2f cm" % [travel_cm, bob_y_cm])
		# Also report track key deltas directly for Head position/rotation
		for ti in range(walk_anim.get_track_count()):
			var tp := str(walk_anim.track_get_path(ti))
			if tp.ends_with(":Head"):
				var ttype := walk_anim.track_get_type(ti)
				var kc := walk_anim.track_get_key_count(ti)
				print("  Head track '%s' type=%d keys=%d interp=%d" % [tp, ttype, kc, walk_anim.track_get_interpolation_type(ti)])
		if travel_cm >= 10.0:
			print("PASS: Measurable pigeon head-bob confirmed (%.2f cm)" % travel_cm)
		else:
			push_error("FAIL: Head travel too small (%.2f cm)" % travel_cm)
			failures += 1

	# Measure character bounds in rest pose
	if not meshes.is_empty():
		var bb := meshes[0].get_aabb()
		print("Rest Mesh AABB: pos=%s size=%s (min_y=%.4f, max_y=%.4f)" % [
			str(bb.position), str(bb.size), bb.position.y, bb.position.y + bb.size.y
		])

	if failures > 0:
		print("OVERALL: FAIL (%d error(s))" % failures)
		return 1
	print("OVERALL: PASS")
	return 0


func _values_match(a, b) -> bool:
	if typeof(a) != typeof(b):
		return false
	if a is Vector3:
		return (a as Vector3).distance_to(b as Vector3) < 0.001
	if a is Quaternion:
		return absf((a as Quaternion).dot(b as Quaternion)) > 0.9995
	if a is float:
		return absf(a - b) < 0.001
	return a == b


func _walk_tree(node: Node, meshes: Array[MeshInstance3D], skeletons: Array[Skeleton3D], anim_players: Array[AnimationPlayer]) -> void:
	if node is MeshInstance3D:
		meshes.append(node)
	elif node is Skeleton3D:
		skeletons.append(node)
	elif node is AnimationPlayer:
		anim_players.append(node)
	for child in node.get_children():
		_walk_tree(child, meshes, skeletons, anim_players)


func _inspect_glb_json(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return "unreadable"
	var magic := f.get_32()
	var version := f.get_32()
	var _total_len := f.get_32()
	var chunk_len := f.get_32()
	var chunk_type := f.get_32()
	if magic != 0x46546C67 or version != 2 or chunk_type != 0x4E4F534A:
		f.close()
		return "invalid header"
	var json_bytes := f.get_buffer(chunk_len)
	f.close()
	var text := json_bytes.get_string_from_utf8()
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		return "invalid json"
	var d := parsed as Dictionary
	var samplers: Array = d.get("samplers", [])
	var filters: Array[String] = []
	for s in samplers:
		var sd := s as Dictionary
		filters.append("mag=%s/min=%s" % [str(sd.get("magFilter", "auto")), str(sd.get("minFilter", "auto"))])
	var anims: Array = d.get("animations", [])
	var anim_summary: Array[String] = []
	for a in anims:
		var ad := a as Dictionary
		var a_samplers: Array = ad.get("samplers", [])
		var interps := {}
		for sp in a_samplers:
			var mode: String = str((sp as Dictionary).get("interpolation", "LINEAR"))
			interps[mode] = interps.get(mode, 0) + 1
		anim_summary.append("%s:%s" % [str(ad.get("name", "?")), str(interps)])
	var imgs: Array = d.get("images", [])
	return "images=%d samplers=%s anims=%s" % [imgs.size(), str(filters), str(anim_summary)]
