extends SceneTree
## Run headless with --path game --script res://province/tools/blender/check_root_goblin.gd.
## Uses GLTFDocument directly, independent of the editor's import cache.
const GLB := "res://province/assets/models/root_goblin.glb"
const PARENTS := {"Root": "", "Pelvis": "Root", "Spine": "Pelvis", "Head": "Spine", "HoodTip": "Head",
	"Shoulder_L": "Spine", "Hand_L": "Shoulder_L", "Shoulder_R": "Spine", "Hand_R": "Shoulder_R",
	"MantleTail": "Spine", "Relic": "Spine", "Leg_L": "Pelvis", "Leg_R": "Pelvis"}
const CLIPS := {"Idle": 16, "StumpCrouch": 16, "Rummage": 16, "ScurryFlee": 12}
const FPS := 24.0

var failures := 0
var skeleton: Skeleton3D
var meshes := {}
var surfaces := []


func check(what: String, ok: bool, detail: Variant = "") -> void:
	if not ok:
		failures += 1
	print("  ", "ok   " if ok else "FAIL ", what, "  ", detail)


func _initialize() -> void:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(ProjectSettings.globalize_path(GLB), state)
	check("GLTFDocument.append_from_file", err == OK, error_string(err))
	if err != OK:
		quit(1)
		return
	var model := doc.generate_scene(state, FPS)
	root.add_child(model)
	await process_frame
	skeleton = model.find_child("*Skeleton*", true, false) as Skeleton3D
	var player := model.find_child("*AnimationPlayer*", true, false) as AnimationPlayer
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		meshes[str(node.name)] = node
	check("Skeleton3D and AnimationPlayer", skeleton != null and player != null)
	check("Three meshes", meshes.size() == 3 and meshes.has_all(["GoblinBody", "GoblinGlow", "GoblinRelic"]), meshes.keys())
	if not failures:
		check_skeleton()
		check_meshes()
		if not failures:
			check_clips(player)
	print("RESULT: ", "PASS" if failures == 0 else "%d FAILED" % failures)
	quit(mini(failures, 1))


func check_skeleton() -> void:
	var wrong := []
	for name: String in PARENTS:
		var id := skeleton.find_bone(name)
		if id < 0:
			wrong.append(name)
			continue
		var parent := skeleton.get_bone_parent(id)
		if (skeleton.get_bone_name(parent) if parent >= 0 else "") != PARENTS[name]:
			wrong.append(name)
	check("13 named bones and parents", skeleton.get_bone_count() == 13 and wrong.is_empty(), wrong)


func check_meshes() -> void:
	var total := 0
	for name: String in meshes:
		var node: MeshInstance3D = meshes[name]
		var skin := node.skin
		check(name + " skin", skin != null and node.get_node(node.skeleton) == skeleton)
		if not skin:
			continue
		var ids := PackedInt32Array()
		for i in skin.get_bind_count():
			var id := skin.get_bind_bone(i)
			ids.append(id if id >= 0 else skeleton.find_bone(skin.get_bind_name(i)))
		var tris := 0
		var bad := 0
		var stray := 0
		for s in node.mesh.get_surface_count():
			var mat: BaseMaterial3D = node.mesh.surface_get_material(s)
			var maps := [mat.albedo_texture, mat.normal_texture, mat.roughness_texture, mat.metallic_texture, mat.ao_texture]
			if name != "GoblinBody":
				maps.append(mat.emission_texture)
				check(name + " emission", mat.emission_enabled)
			check(name + " 512x512 maps, linear mipmaps", mat.texture_filter == BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
				and maps.all(func(tex: Texture2D) -> bool: return tex != null and tex.get_size() == Vector2(512,512)), mat.texture_filter)
			var a := node.mesh.surface_get_arrays(s)
			var points: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var indices: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			var bones: PackedInt32Array = a[Mesh.ARRAY_BONES]
			var weights: PackedFloat32Array = a[Mesh.ARRAY_WEIGHTS]
			tris += int(indices.size() / 3.0)
			var per := int(weights.size() / float(points.size()))
			for i in points.size():
				var sum := 0.0
				for j in per:
					var k := i * per + j
					sum += weights[k]
					if weights[k] > 0 and name != "GoblinBody" and ids[bones[k]] != skeleton.find_bone("Head" if name == "GoblinGlow" else "Relic"):
						stray += 1
				if absf(sum - 1.0) > 0.001:
					bad += 1
			surfaces.append([skin, ids, points, bones, weights, per])
		check(name, bad == 0 and stray == 0, "%d triangles, %d unweighted or invalid, %d stray influences" % [tris,bad,stray])
		total += tris
	check("Triangle budget", total >= 4500 and total <= 7800, total)


func heights() -> Vector2:
	var result := Vector2(INF, -INF)
	for surface: Array in surfaces:
		var skin: Skin = surface[0]
		var ids: PackedInt32Array = surface[1]
		var points: PackedVector3Array = surface[2]
		var bones: PackedInt32Array = surface[3]
		var weights: PackedFloat32Array = surface[4]
		var per: int = surface[5]
		var transforms: Array[Transform3D] = []
		for i in ids.size():
			transforms.append(skeleton.global_transform * skeleton.get_bone_global_pose(ids[i]) * skin.get_bind_pose(i))
		for i in points.size():
			var y := 0.0
			for j in per:
				var k := i * per + j
				if weights[k] > 0:
					y += weights[k] * (transforms[bones[k]] * points[i]).y
			result.x = minf(result.x, y)
			result.y = maxf(result.y, y)
	return result


func check_clips(player: AnimationPlayer) -> void:
	check("Four clips", player.get_animation_list().size() == 4, player.get_animation_list())
	var starts := {}
	for name: String in CLIPS:
		var frames: int = CLIPS[name]
		if not player.has_animation(name):
			check(name, false, "missing")
			continue
		var clip := player.get_animation(name)
		var stepped := 0
		for i in clip.get_track_count():
			if clip.track_get_interpolation_type(i) == Animation.INTERPOLATION_NEAREST:
				stepped += 1
		check(name, stepped == clip.get_track_count() and stepped > 0 and absf(clip.length - frames / FPS) < 0.0001,
			"%d/%d stepped tracks, %.4f s" % [stepped,clip.get_track_count(),clip.length])
		player.play(name)
		var low := INF
		var top := -INF
		var shortest := INF
		var first: Array[Transform3D] = []
		var loops := true
		for frame in frames + 1:
			player.seek(minf(frame / FPS, clip.length), true)
			var bounds := heights()
			low = minf(low,bounds.x)
			top = maxf(top,bounds.y)
			shortest = minf(shortest,bounds.y)
			for i in skeleton.get_bone_count():
				if frame == 0:
					first.append(skeleton.get_bone_global_pose(i))
				elif frame == frames:
					loops = loops and first[i].is_equal_approx(skeleton.get_bone_global_pose(i))
		check(name + " loop", loops)
		check(name + " bounds", low >= -0.0001 and (name != "Idle" or (shortest >= 0.96 and top <= 1.08))
			and (name != "StumpCrouch" or top <= 0.68), "min Y %.5f, top %.5f..%.5f m" % [low,shortest,top])
		starts[name] = first
		player.stop()
	# Verify clip changes without a reset. Rest channels pruned during import
	# could otherwise leave the head, grip or legs in the preceding pose.
	var stale := []
	for old: String in starts:
		for new_clip: String in starts:
			if old == new_clip:
				continue
			player.play(old)
			player.seek(0.25, true)
			player.play(new_clip)
			player.seek(0, true)
			for i in skeleton.get_bone_count():
				if not skeleton.get_bone_global_pose(i).is_equal_approx(starts[new_clip][i]):
					stale.append("%s->%s %s" % [old, new_clip, skeleton.get_bone_name(i)])
	check("All 12 direct transitions restore the destination pose", stale.is_empty(), stale)
