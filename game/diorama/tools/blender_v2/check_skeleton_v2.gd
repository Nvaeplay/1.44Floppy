extends SceneTree
## Headless check of skeleton_stylized.glb, the look-dev v2 skeleton:
## godot --headless --path game --script res://diorama/tools/blender_v2/check_skeleton_v2.gd
## Loads the GLB straight from disk, so no editor import is needed. Rendering is not covered.

const GLB := "res://diorama/assets/lookdev_v2/skeleton_stylized.glb"
const BONES := ["Root", "Pelvis", "Spine", "Skull", "Arm_L", "Torch", "Arm_R", "Sword", "Leg_L", "Leg_R"]
const PARENTS := {"Pelvis": "Root", "Leg_L": "Root", "Leg_R": "Root", "Spine": "Pelvis", "Skull": "Spine",
	"Arm_L": "Spine", "Arm_R": "Spine", "Torch": "Arm_L", "Sword": "Arm_R"}
const CLIPS := {"Idle": 16, "Walk": 16, "Attack": 12, "Collapse": 10}
const FPS := 24.0

var failures := 0


func _initialize() -> void:
	run()


func check(what: String, ok: bool, detail: Variant = "") -> void:
	if not ok:
		failures += 1
	print("  ", "ok   " if ok else "FAIL ", what, "  ", detail)


func run() -> void:
	print("skeleton_stylized.glb")
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(GLB), state)
	check("load", error == OK, error_string(error))
	if error != OK:
		quit(1)
		return
	var model := document.generate_scene(state, FPS)
	root.add_child(model)
	await process_frame

	var skeleton: Skeleton3D = model.find_children("*", "Skeleton3D", true, false)[0]
	var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
	var meshes := {}
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		meshes[str(node.name)] = node
	check("SkeletonBody and SkeletonGlow are separate skinned meshes", meshes.size() == 2
		and meshes.has("SkeletonBody") and meshes.has("SkeletonGlow")
		and meshes.values().all(func(m: MeshInstance3D) -> bool: return m.skin != null and m.get_node(m.skeleton) == skeleton), meshes.keys())
	if failures:
		quit(1)
		return
	check_bones(skeleton)
	check_meshes(meshes, skeleton)
	check_materials(meshes)
	check_clips(player, meshes, skeleton)
	print("RESULT: ", "PASS" if failures == 0 else "%d FAILED" % failures)
	quit(mini(failures, 1))


func check_bones(skeleton: Skeleton3D) -> void:
	var names := []
	var wrong := []
	for i in skeleton.get_bone_count():
		var title := skeleton.get_bone_name(i)
		names.append(title)
		var parent := skeleton.get_bone_parent(i)
		if (skeleton.get_bone_name(parent) if parent >= 0 else "") != PARENTS.get(title, ""):
			wrong.append(title)
	check("10 bones", names.size() == 10 and BONES.all(func(b: String) -> bool: return names.has(b)), names)
	check("bone parents", wrong.is_empty(), wrong)


func check_meshes(meshes: Dictionary, skeleton: Skeleton3D) -> void:
	var total := 0
	for title: String in meshes:
		var node: MeshInstance3D = meshes[title]
		var triangles := 0
		var unweighted := 0
		var bad_length := 0
		var flipped := 0
		var against := 0
		var strays := 0
		var torch := skeleton.find_bone("Torch")
		for s in node.mesh.get_surface_count():
			var arrays := node.mesh.surface_get_arrays(s)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
			var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
			var per := weights.size() / points.size()
			for v in points.size():
				var sum := 0.0
				for k in per:
					sum += weights[v * per + k]
					if weights[v * per + k] > 0.001 and bind_bone(node.skin, bones[v * per + k], skeleton) != torch:
						strays += 1
				if absf(sum - 1.0) > 0.01:
					unweighted += 1
				if absf(normals[v].length() - 1.0) > 0.01:
					bad_length += 1
			triangles += indices.size() / 3
			for i in range(0, indices.size(), 3):
				var a := points[indices[i]]
				# Godot winds front faces clockwise.
				var face := (points[indices[i + 2]] - a).cross(points[indices[i + 1]] - a).normalized()
				var mean := normals[indices[i]] + normals[indices[i + 1]] + normals[indices[i + 2]]
				if mean.dot(face) < 0.0:
					flipped += 1
				for k in 3:
					if normals[indices[i + k]].dot(face) < 0.0:
						against += 1
		total += triangles
		check(title + " weights", unweighted == 0, "%d triangles, %d unweighted vertices" % [triangles, unweighted])
		check(title + " normals", bad_length == 0 and flipped == 0,
			"%d not unit length, %d faces against their normals, %d of %d corners past 90 degrees" % [bad_length, flipped, against, triangles * 3])
		if title == "SkeletonGlow":
			check("SkeletonGlow follows only the Torch bone", strays == 0, strays)
	check("4,500 to 8,000 triangles", total >= 4500 and total <= 8000, total)
	var flame: MeshInstance3D = meshes["SkeletonGlow"]
	var centre := flame.mesh.get_aabb().get_center()
	var rest := skeleton.get_bone_global_rest(skeleton.find_bone("Torch"))
	print("  info flame centre at rest %.4v, Torch bone head %.4v, centre in Torch bone space %.4v" % [centre, rest.origin, rest.affine_inverse() * centre])


func check_materials(meshes: Dictionary) -> void:
	for title: String in meshes:
		var mesh: Mesh = meshes[title].mesh
		for s in mesh.get_surface_count():
			var material: BaseMaterial3D = mesh.surface_get_material(s)
			var sizes := {}
			for slot: Array in [["albedo", material.albedo_texture], ["roughness", material.roughness_texture], ["metallic", material.metallic_texture],
					["normal", material.normal_texture], ["emission", material.emission_texture]]:
				if slot[1]:
					sizes[slot[0]] = slot[1].get_size()
			var linear := material.texture_filter in [BaseMaterial3D.TEXTURE_FILTER_LINEAR, BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS]
			check("%s: embedded 512x512 textures, Linear" % material.resource_name, linear and sizes.has("albedo")
				and sizes.values().all(func(v: Vector2) -> bool: return v == Vector2(512, 512)), "filter %d, %s" % [material.texture_filter, sizes.keys()])
			if title == "SkeletonBody":
				check("%s: roughness map" % material.resource_name, sizes.has("roughness"))
			else:
				check("%s: flame glows" % material.resource_name, material.emission_enabled and sizes.has("emission"))


func check_clips(player: AnimationPlayer, meshes: Dictionary, skeleton: Skeleton3D) -> void:
	check("4 clips", player.get_animation_list().size() == 4, player.get_animation_list())
	var home := []
	for title: String in CLIPS:
		if not player.has_animation(title):
			check(title, false, "missing")
			continue
		var clip := player.get_animation(title)
		var stepped := 0
		for t in clip.get_track_count():
			if clip.track_get_interpolation_type(t) == Animation.INTERPOLATION_NEAREST:
				stepped += 1
		var frames: int = CLIPS[title]
		check(title, clip.get_track_count() == 20 and stepped == 20 and absf(clip.length - frames / FPS) < 0.001,
			"%d tracks, %d stepped, %.4f s" % [clip.get_track_count(), stepped, clip.length])
		player.play(title)
		var low := INF
		var high := -INF
		var last := Vector2.ZERO
		for frame in frames + 1:
			player.seek(minf(frame / FPS, clip.length), true)
			last = height(meshes, skeleton)
			low = minf(low, last.x)
			high = maxf(high, last.y)
			if title == "Idle" and frame == 0:
				home = pose(skeleton)
		check(title + " stays above ground", low >= -0.01, "min_y %.4f, max_y %.4f" % [low, high])
		if title == "Collapse":
			check("Collapse ends in a heap", last.y <= 0.5, "final max_y %.4f" % last.y)
		else:
			var gap := 0.0
			var now := pose(skeleton)
			var start := home
			if title == "Walk":
				player.seek(0.0, true)
				start = pose(skeleton)
			for i in now.size():
				gap = maxf(gap, now[i].origin.distance_to(start[i].origin) + (now[i].basis.x - start[i].basis.x).length())
			check(title + (" ends on Idle frame 0" if title == "Attack" else " loops"), gap < 0.001, "largest bone difference %.5f" % gap)
		player.stop()


func pose(skeleton: Skeleton3D) -> Array:
	return range(skeleton.get_bone_count()).map(func(i: int) -> Transform3D: return skeleton.get_bone_global_pose(i))


func bind_bone(skin: Skin, i: int, skeleton: Skeleton3D) -> int:
	var bone := skin.get_bind_bone(i)
	return bone if bone >= 0 else skeleton.find_bone(skin.get_bind_name(i))


## Lowest and highest skinned vertex of the current pose, worked out on the CPU.
func height(meshes: Dictionary, skeleton: Skeleton3D) -> Vector2:
	var out := Vector2(INF, -INF)
	for node: MeshInstance3D in meshes.values():
		var binds: Array[Transform3D] = []
		for i in node.skin.get_bind_count():
			binds.append(skeleton.global_transform * skeleton.get_bone_global_pose(bind_bone(node.skin, i, skeleton)) * node.skin.get_bind_pose(i))
		for s in node.mesh.get_surface_count():
			var arrays := node.mesh.surface_get_arrays(s)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
			var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
			var per := bones.size() / points.size()
			for v in points.size():
				var y := 0.0
				for k in per:
					var w := weights[v * per + k]
					if w > 0.0:
						y += (binds[bones[v * per + k]] * points[v]).y * w
				out = Vector2(minf(out.x, y), maxf(out.y, y))
	return out
