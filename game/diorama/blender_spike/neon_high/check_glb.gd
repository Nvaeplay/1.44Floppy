extends SceneTree

const GLB_PATH := "res://diorama/blender_spike/neon_high/wizard.glb"
const EXPECTED_BONES := [
	"Root",
	"Pelvis_Cloak",
	"Foot_L",
	"Foot_R",
	"Head",
	"Hat_Mid",
	"Hat_Tip",
	"Arm_R",
	"Staff",
]

func _find_nodes_by_class(node: Node, cls_name: String, out: Array) -> void:
	if node.is_class(cls_name):
		out.append(node)
	for child in node.get_children():
		_find_nodes_by_class(child, cls_name, out)

func _interp_name(mode: int) -> String:
	match mode:
		Animation.INTERPOLATION_NEAREST:
			return "NEAREST(STEP)"
		Animation.INTERPOLATION_LINEAR:
			return "LINEAR"
		Animation.INTERPOLATION_CUBIC:
			return "CUBIC"
		Animation.INTERPOLATION_LINEAR_ANGLE:
			return "LINEAR_ANGLE"
		Animation.INTERPOLATION_CUBIC_ANGLE:
			return "CUBIC_ANGLE"
		_:
			return "UNKNOWN(%d)" % mode

func _filter_name(mode: int) -> String:
	match mode:
		BaseMaterial3D.TEXTURE_FILTER_NEAREST:
			return "NEAREST"
		BaseMaterial3D.TEXTURE_FILTER_LINEAR:
			return "LINEAR"
		BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS:
			return "NEAREST_WITH_MIPMAPS"
		BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS:
			return "LINEAR_WITH_MIPMAPS"
		BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC:
			return "NEAREST_MIP_ANISO"
		BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC:
			return "LINEAR_MIP_ANISO"
		_:
			return "UNKNOWN(%d)" % mode

func _initialize() -> void:
	var all_ok := true
	print("=== GODOT 4 HEADLESS GLB VERIFICATION (neon_high) ===")
	print("Engine version: ", Engine.get_version_info().get("string", "unknown"))

	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var abs_path := ProjectSettings.globalize_path(GLB_PATH)
	var err := doc.append_from_file(abs_path, state)
	print("GLTFDocument.append_from_file: ", error_string(err), " (code=", err, ")")
	if err != OK:
		printerr("FAIL: Could not load GLB")
		quit(1)
		return

	var scene := doc.generate_scene(state)
	if scene == null:
		printerr("FAIL: generate_scene returned null")
		quit(1)
		return
	root.add_child(scene)

	# 1. Inspect MeshInstance3D, triangles, materials, textures, bounds
	var meshes: Array = []
	_find_nodes_by_class(scene, "MeshInstance3D", meshes)
	print("MeshInstance3D count: ", meshes.size())
	var total_tris := 0
	var total_verts := 0
	var mat_set := {}
	var tex_count := 0
	var nearest_tex_ok := true
	var aabb_min := Vector3(1e9, 1e9, 1e9)
	var aabb_max := Vector3(-1e9, -1e9, -1e9)

	for mi in meshes:
		var mesh: Mesh = mi.mesh
		if mesh == null:
			continue
		var aabb: AABB = mesh.get_aabb()
		aabb_min = aabb_min.min(aabb.position)
		aabb_max = aabb_max.max(aabb.position + aabb.size)
		for s in range(mesh.get_surface_count()):
			var arrays := mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var indices = arrays[Mesh.ARRAY_INDEX]
			total_verts += verts.size()
			if indices != null and indices.size() > 0:
				total_tris += int(indices.size() / 3)
			else:
				total_tris += int(verts.size() / 3)

			var mat: Material = mi.get_active_material(s)
			if mat == null:
				mat = mesh.surface_get_material(s)
			if mat != null and not mat_set.has(mat.resource_name):
				mat_set[mat.resource_name] = mat
				if mat is BaseMaterial3D:
					var bm := mat as BaseMaterial3D
					var has_tex := (bm.albedo_texture != null) or (bm.emission_texture != null)
					if has_tex:
						tex_count += 1
						var fname := _filter_name(bm.texture_filter)
						var is_nearest := (
							bm.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST
							or bm.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
							or bm.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS_ANISOTROPIC
						)
						print("  Textured Material '%s': filter=%s, albedo_tex=%s (%dx%d), emission_tex=%s" % [
							bm.resource_name,
							fname,
							bm.albedo_texture != null,
							bm.albedo_texture.get_width() if bm.albedo_texture else 0,
							bm.albedo_texture.get_height() if bm.albedo_texture else 0,
							bm.emission_texture != null,
						])
						if not is_nearest:
							nearest_tex_ok = false
							all_ok = false

	print("Total triangles: ", total_tris, " | vertices: ", total_verts, " | unique materials: ", mat_set.size(), " | textured materials: ", tex_count)
	print("Mesh AABB Y-up: min=%s max=%s size=%s" % [aabb_min, aabb_max, aabb_max - aabb_min])
	print("Nearest texture filter check: ", "PASS" if (nearest_tex_ok and tex_count >= 3) else "FAIL")
	if total_tris < 1400 or total_tris > 3500:
		printerr("WARN/FAIL: Triangle count outside 1400..3500 budget: ", total_tris)
		all_ok = false
	if tex_count < 3:
		printerr("FAIL: Expected >= 3 textured materials")
		all_ok = false

	# 2. Inspect Skeleton3D & 9 bones
	var skels: Array = []
	_find_nodes_by_class(scene, "Skeleton3D", skels)
	print("Skeleton3D count: ", skels.size())
	var skel: Skeleton3D = skels[0] if skels.size() > 0 else null
	if skel == null:
		printerr("FAIL: No Skeleton3D found")
		all_ok = false
	else:
		var bone_names: Array[String] = []
		for i in range(skel.get_bone_count()):
			bone_names.append(skel.get_bone_name(i))
		print("Skeleton bones (", bone_names.size(), "): ", ", ".join(bone_names))
		var missing: Array[String] = []
		for req in EXPECTED_BONES:
			if not bone_names.has(req):
				missing.append(req)
		if bone_names.size() != 9 or missing.size() > 0:
			printerr("FAIL: Bone mismatch! Missing: ", missing)
			all_ok = false
		else:
			print("9-Bone check: PASS")

	# 3. Inspect AnimationPlayer, Walk & Idle clips, STEP interpolation, loop endpoints, Head travel
	var anim_players: Array = []
	_find_nodes_by_class(scene, "AnimationPlayer", anim_players)
	print("AnimationPlayer count: ", anim_players.size())
	var ap: AnimationPlayer = anim_players[0] if anim_players.size() > 0 else null
	if ap == null:
		printerr("FAIL: No AnimationPlayer found")
		all_ok = false
	else:
		var anim_list := ap.get_animation_list()
		print("Animations: ", anim_list)
		for clip_name in ["Walk", "Idle"]:
			if not ap.has_animation(clip_name):
				printerr("FAIL: Missing animation: ", clip_name)
				all_ok = false
				continue
			var anim := ap.get_animation(clip_name)
			var interp_counts := {}
			var max_endpoint_err := 0.0
			var min_keys := 9999
			var max_keys := 0
			for t in range(anim.get_track_count()):
				var mode := anim.track_get_interpolation_type(t)
				var mname := _interp_name(mode)
				interp_counts[mname] = interp_counts.get(mname, 0) + 1
				var kc := anim.track_get_key_count(t)
				min_keys = min(min_keys, kc)
				max_keys = max(max_keys, kc)
				if kc >= 2:
					var v0 = anim.track_get_key_value(t, 0)
					var vn = anim.track_get_key_value(t, kc - 1)
					var diff := 0.0
					if v0 is Vector3 and vn is Vector3:
						diff = v0.distance_to(vn)
					elif v0 is Quaternion and vn is Quaternion:
						diff = v0.angle_to(vn)
					max_endpoint_err = max(max_endpoint_err, diff)

			var all_step := (interp_counts.size() == 1 and interp_counts.has("NEAREST(STEP)"))
			var loop_ok := max_endpoint_err < 0.001
			print("  Clip '%s': length=%.4fs, tracks=%d, keys=%d..%d, interp=%s, max_loop_err=%.6f (%s)" % [
				clip_name,
				anim.length,
				anim.get_track_count(),
				min_keys,
				max_keys,
				str(interp_counts),
				max_endpoint_err,
				"PASS" if (all_step and loop_ok) else "CHECK",
			])
			if not all_step or not loop_ok:
				all_ok = false

			# Measure Head world-space Z (forward/back) travel in Skeleton3D across all 16 frames
			if skel != null:
				var head_idx := skel.find_bone("Head")
				if head_idx >= 0:
					var min_z := 1e9
					var max_z := -1e9
					var min_y := 1e9
					var max_y := -1e9
					for f in range(17):
						var t_sec := (float(f) / 16.0) * anim.length
						skel.reset_bone_poses()
						for tr in range(anim.get_track_count()):
							var tpath := anim.track_get_path(tr)
							var bone_name := String(tpath.get_subname(0)) if tpath.get_subname_count() > 0 else ""
							var b_idx := skel.find_bone(bone_name)
							if b_idx < 0:
								continue
							var ttype := anim.track_get_type(tr)
							if ttype == Animation.TYPE_POSITION_3D:
								skel.set_bone_pose_position(b_idx, anim.position_track_interpolate(tr, t_sec))
							elif ttype == Animation.TYPE_ROTATION_3D:
								skel.set_bone_pose_rotation(b_idx, anim.rotation_track_interpolate(tr, t_sec))
							elif ttype == Animation.TYPE_SCALE_3D:
								skel.set_bone_pose_scale(b_idx, anim.scale_track_interpolate(tr, t_sec))
						# Compute exact global pose by walking parent bone chain
						var chain: Array[int] = []
						var cur := head_idx
						while cur >= 0:
							chain.push_front(cur)
							cur = skel.get_bone_parent(cur)
						var gpose := Transform3D.IDENTITY
						for b in chain:
							var pos := skel.get_bone_pose_position(b)
							var rot := skel.get_bone_pose_rotation(b)
							var scl := skel.get_bone_pose_scale(b)
							gpose = gpose * Transform3D(Basis(rot).scaled(scl), pos)
						min_z = min(min_z, gpose.origin.z)
						max_z = max(max_z, gpose.origin.z)
						min_y = min(min_y, gpose.origin.y)
						max_y = max(max_y, gpose.origin.y)
					skel.reset_bone_poses()
					var z_travel_cm := (max_z - min_z) * 100.0
					var y_travel_cm := (max_y - min_y) * 100.0
					print("    Head world travel in '%s': forward/back(Z)=%.2f cm, vertical(Y)=%.2f cm" % [
						clip_name, z_travel_cm, y_travel_cm
					])
					if clip_name == "Walk" and (z_travel_cm < 11.5 or z_travel_cm > 16.5):
						printerr("WARN/FAIL: Walk Head Z travel outside ~12-16cm: %.2f cm" % z_travel_cm)
						all_ok = false

	print("=== VERIFICATION RESULT: ", "ALL CHECKS PASSED" if all_ok else "SOME CHECKS FAILED", " ===")
	quit(0 if all_ok else 1)
