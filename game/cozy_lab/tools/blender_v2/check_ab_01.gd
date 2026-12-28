extends SceneTree
## Godot 4.7.2 headless. Load raw GLBs exactly as the lab does, with no import pass.
const SOURCE := ["res://diorama/assets/models/wizard.glb", "res://province/assets/models/root_goblin.glb"]
const MODELS := "res://cozy_lab/assets/models_v2/"
const BUDGET := {
	"wizard_v2": [4000, 7500],
	"goblin_scavenger_v2": [5000, 8000],
	"goblin_thief_v2": [5000, 8000],
	"goblin_aggressive_v2": [5500, 8500],
}
const CLIPS := [["Cast", "Idle", "Walk"], ["Idle", "Rummage", "ScurryFlee", "StumpCrouch"]]

class Watch extends Logger:
	var issues: Array[String] = []
	func _log_error(_function: String, file: String, line: int, code: String,
			reason: String, _notify: bool, _type: int, _frames: Array[ScriptBacktrace]) -> void:
		issues.append("%s:%d %s %s" % [file, line, code, reason])

var watch := Watch.new()
var failures: Array[String] = []

func _initialize() -> void:
	OS.add_logger(watch)
	run.call_deferred()

func check(ok: bool, context: String) -> void:
	if not ok:
		failures.append(context)

func read_model(path: String, refined: bool) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var error := doc.append_from_file(ProjectSettings.globalize_path(path), state)
	check(error == OK, path + " parse error " + str(error))
	if error != OK:
		return null
	if refined:
		var data := state.get_json()
		check(data.has("images") and data.images.size() >= 4, path + " textures missing")
		for image in data.get("images", []):
			check(image.has("bufferView") and not image.has("uri"), path + " external image")
		for texture in state.get_images():
			check(texture != null and texture.get_size() == Vector2(512,512), path + " texture resolution")
	var scene := doc.generate_scene(state, 24.0) as Node3D
	check(scene != null, path + " scene generation")
	if scene != null:
		root.add_child(scene)
	return scene

func signature(model: Node3D) -> Dictionary:
	var result := {}
	for skeleton: Skeleton3D in model.find_children("*", "Skeleton3D", true, false):
		for i in skeleton.get_bone_count():
			result[skeleton.get_bone_name(i)] = [skeleton.get_bone_parent(i), skeleton.get_bone_rest(i)]
	return result

# The dummy renderer has no GPU skinner. Apply each skin bind to the imported
# vertices on CPU so a passing check also covers animated weapons and boots.
func pose_floor(model: Node3D) -> float:
	var skeleton := model.find_children("*", "Skeleton3D", true, false)[0] as Skeleton3D
	var low := INF
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		var skin := node.skin
		var poses: Array[Transform3D] = []
		for i in skin.get_bind_count():
			var bone := skin.get_bind_bone(i)
			if bone < 0:
				bone = skeleton.find_bone(skin.get_bind_name(i))
			poses.append(skeleton.global_transform * skeleton.get_bone_global_pose(bone) * skin.get_bind_pose(i))
		for i in node.mesh.get_surface_count():
			var data := node.mesh.surface_get_arrays(i)
			var pos: PackedVector3Array = data[Mesh.ARRAY_VERTEX]
			var weights: PackedFloat32Array = data[Mesh.ARRAY_WEIGHTS]
			var joints: PackedInt32Array = data[Mesh.ARRAY_BONES]
			var stride := weights.size() / pos.size()
			for j in pos.size():
				var y := 0.0
				for k in stride:
					var index := stride*j + k
					if weights[index] > 0:
						y += weights[index] * (poses[joints[index]] * pos[j]).y
				low = minf(low, y)
	return low

func verify(name: String, original: Node3D, kind: int) -> void:
	var model := read_model(MODELS + name + ".glb", true)
	if model == null:
		return
	var rig := signature(model)
	check(rig == signature(original) and rig.size() == (9 if kind == 0 else 13), name + " rig parity")
	check(model.transform.is_equal_approx(original.transform) and model.scale.is_equal_approx(Vector3.ONE), name + " root")
	check(model.find_children("*", "Light3D", true, false).is_empty(), name + " embedded light")
	var players := model.find_children("*", "AnimationPlayer", true, false)
	check(players.size() == 1, name + " AnimationPlayer")
	var clips := PackedStringArray()
	if players.size() == 1:
		var motion := players[0] as AnimationPlayer
		var baseline := original.find_children("*", "AnimationPlayer", true, false)[0] as AnimationPlayer
		clips = motion.get_animation_list()
		clips.sort()
		check(clips == PackedStringArray(CLIPS[kind]), name + " clips " + str(clips))
		for clip in clips:
			var action := motion.get_animation(clip)
			check(is_equal_approx(action.length, baseline.get_animation(clip).length), name + " duration " + clip)
			motion.play(clip)
			var floor_min := INF
			var floor_max := -INF
			var intervals := roundi(action.length * 12)
			for i in intervals + 1:
				motion.seek(action.length * i / intervals, true)
				var floor_y := pose_floor(model)
				floor_min = minf(floor_min, floor_y)
				floor_max = maxf(floor_max, floor_y)
			print("  %s animated min Y range %.5f to %.5f" % [clip, floor_min, floor_max])
			# ScurryFlee has an airborne stride in the original. Compare the
			# high point to A while still requiring a landing and no sinking.
			check(absf(floor_min) < .001, name + " contact " + clip)
			if clip == "ScurryFlee":
				var peak := -INF
				baseline.play(clip)
				for i in intervals + 1:
					baseline.seek(action.length * i / intervals, true)
					peak = maxf(peak, pose_floor(original))
				baseline.stop()
				check(absf(floor_max - peak) < .001, name + " stride height")
			else:
				check(floor_max < .001, name + " hovering " + clip)
			motion.stop()
	var triangles := 0
	var vertices := 0
	var missing := 0
	var invalid := 0
	var low := INF
	var titles := []
	for node: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		check(node.skin != null and node.skin.get_bind_count() == rig.size(), name + " skin " + node.name)
		for i in node.mesh.get_surface_count():
			var arrays := node.mesh.surface_get_arrays(i)
			var pos: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
			var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var joints: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
			var stride := weights.size() / pos.size()
			var material := node.mesh.surface_get_material(i)
			titles.append(material.resource_name)
			triangles += (indices.size() if not indices.is_empty() else pos.size()) / 3
			vertices += pos.size()
			for j in pos.size():
				low = minf(low, (node.global_transform * pos[j]).y)
				if not normals[j].is_finite() or absf(normals[j].length() - 1.0) > 0.01:
					invalid += 1
				var total := 0.0
				for k in stride:
					var index := stride*j + k
					total += weights[index]
					if weights[index] > 0 and (joints[index] < 0 or joints[index] >= rig.size()):
						invalid += 1
				if not is_finite(total) or absf(total - 1.0) > 0.001:
					missing += 1
	if kind == 0:
		for title in ["Cloak","Eye","Crystal"]:
			check(title in titles, name + " missing material " + title)
		check(rig.has("Pelvis_Cloak"), name + " backpack mount")
	else:
		for title in ["GoblinBody","GoblinGlow","GoblinRelic"]:
			check(model.find_child(title,true,false) is MeshInstance3D, name + " missing " + title)
		var relic := model.find_child("GoblinRelic",true,false) as MeshInstance3D
		if relic:
			relic.hide()
			check(not relic.is_visible_in_tree() and model.find_child("GoblinBody",true,false).is_visible_in_tree(), name + " relic")
			relic.show()
	check(absf(low) < .001, name + " ground " + str(low))
	check(missing == 0 and invalid == 0 and vertices > 0, name + " weights or normals")
	check(triangles >= BUDGET[name][0] and triangles <= BUDGET[name][1], name + " triangle budget")
	print("%s   %d tris   %d vertices   %d bad weights   %d bad normals/joints   Y %.7f   %d bones   %s" %
		[name, triangles, vertices, missing, invalid, low, rig.size(), clips])
	model.free()

func run() -> void:
	print("A1 Godot ", Engine.get_version_info().string)
	var refs := [read_model(SOURCE[0],false), read_model(SOURCE[1],false)]
	for name: String in BUDGET:
		var kind := int(name.begins_with("goblin"))
		if refs[kind] != null:
			verify(name,refs[kind],kind)
	for ref in refs:
		if ref != null:
			ref.free()
	await process_frame
	OS.remove_logger(watch)
	for issue in watch.issues + failures:
		print("FAIL ", issue)
	print("A1  %d engine issues, %d failed checks" % [watch.issues.size(), failures.size()])
	quit(0 if failures.is_empty() and watch.issues.is_empty() else 1)

