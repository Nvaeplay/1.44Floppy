extends SceneTree
## Loads wizard.glb and castle.glb at runtime and proves both are ready for the diorama:
## names, nearest filtering, stepped animation, the cast's lift, and the castle's fit.
## godot --headless --path game --script res://diorama/tools/blender/check_pack_a.gd

const MODELS := "res://diorama/assets/models/"
const BONES := ["Root", "Pelvis_Cloak", "Foot_L", "Foot_R", "Head", "Hat_Mid", "Hat_Tip", "Arm_R", "Staff"]
const WIZARD_MATERIALS := ["Cloak", "Gold", "Lining", "Face", "Skin", "Eye", "Wood", "Crystal", "Boots"]
const WIZARD_TEXTURED := ["Cloak", "Wood", "Crystal"]
const LENGTHS := {"Walk": 16.0 / 24.0, "Idle": 16.0 / 24.0, "Cast": 10.0 / 24.0}
const BODY := ["Mat_CastleBrick", "Mat_CastleTrim", "Mat_CastleSlate", "Mat_CastleSlateTrim"]
const GLOW := ["Mat_CastleWindow", "Mat_CastleDoorDark", "Mat_CastleDoorLit", "Mat_CastleDoorHot", "Mat_CastleIron", "Mat_CastleGold"]
const CASTLE_TEXTURED := ["Mat_CastleBrick", "Mat_CastleTrim", "Mat_CastleSlate", "Mat_CastleWindow"]
const EMISSIVE := ["Mat_CastleWindow", "Mat_CastleDoorDark", "Mat_CastleDoorLit", "Mat_CastleDoorHot"]
const DOOR := Vector3(-0.60, 0.0, 1.35)

var failures := 0


func _initialize() -> void:
	var wizard := load_glb("wizard.glb")
	if wizard:
		await process_frame     # The player only drives bones once the tree runs.
		check_wizard(wizard)
		wizard.free()
	var castle := load_glb("castle.glb")
	if castle:
		check_castle(castle)
		castle.free()
	print("RESULT: ", "PASS" if failures == 0 else "%d FAILED" % failures)
	quit(1 if failures else 0)


func check(what: String, ok: bool, detail := "") -> void:
	if not ok:
		failures += 1
	print("PASS  " if ok else "FAIL  ", what, "" if detail == "" else "  [%s]" % detail)


func load_glb(file: String) -> Node:
	print("--- ", file)
	var path := ProjectSettings.globalize_path(MODELS + file)
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(path, state)
	var scene: Node = document.generate_scene(state, 24.0) if error == OK else null
	check("loads", scene != null, "%s, %d bytes" % [error_string(error), FileAccess.get_file_as_bytes(path).size()])
	if scene:
		root.add_child(scene)
	return scene


## Checks a mesh's material names, filtering and glow; returns its triangle count.
func check_surfaces(node: MeshInstance3D, names: Array, textured: Array, emissive: Array) -> int:
	var triangles := 0
	var vertices := 0
	var found := []
	var blurred := []
	var dark := []
	for s in node.mesh.get_surface_count():
		var arrays := node.mesh.surface_get_arrays(s)
		triangles += arrays[Mesh.ARRAY_INDEX].size() / 3
		vertices += arrays[Mesh.ARRAY_VERTEX].size()
		var m := node.mesh.surface_get_material(s) as BaseMaterial3D
		found.append(m.resource_name)
		if m.resource_name in textured and (m.albedo_texture == null or not m.texture_filter in [
				BaseMaterial3D.TEXTURE_FILTER_NEAREST, BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS]):
			blurred.append(m.resource_name)
		if m.resource_name in emissive and not m.emission_enabled:
			dark.append(m.resource_name)
	found.sort()
	var wanted := names.duplicate()
	wanted.sort()
	check("%s material names exact" % node.name, found == wanted, ", ".join(found))
	check("%s textures present, nearest filtered" % node.name, blurred.is_empty(), "failing %s" % [blurred])
	if not emissive.is_empty():
		check("%s windows and door glow" % node.name, dark.is_empty(), "failing %s" % [dark])
	print("      ", node.name, ": ", triangles, " triangles, ", vertices, " vertices, ", node.mesh.get_surface_count(), " surfaces")
	return triangles


# ------------------------------------------------------------------ wizard

func check_wizard(scene: Node) -> void:
	var meshes := scene.find_children("*", "MeshInstance3D", true, false)
	var skeletons := scene.find_children("*", "Skeleton3D", true, false)
	var players := scene.find_children("*", "AnimationPlayer", true, false)
	var whole := meshes.size() == 1 and skeletons.size() == 1 and players.size() == 1
	check("one mesh, one skeleton, one player", whole, "%d, %d, %d" % [meshes.size(), skeletons.size(), players.size()])
	if not whole:
		return
	var body: MeshInstance3D = meshes[0]
	var skeleton: Skeleton3D = skeletons[0]
	var player: AnimationPlayer = players[0]
	check_surfaces(body, WIZARD_MATERIALS, WIZARD_TEXTURED, [])
	var missing := BONES.filter(func(b: String) -> bool: return skeleton.find_bone(b) < 0)
	check("nine named bones", missing.is_empty() and skeleton.get_bone_count() == 9, "missing %s" % [missing])
	var hand := skeleton.get_bone_global_rest(skeleton.find_bone("Staff")).origin
	check("faces +Z with the staff at -X", hand.x < 0.0 and hand.z > 0.0, "grip %s" % hand)

	for title: String in LENGTHS:
		check(title + " exists", player.has_animation(title))
		if player.has_animation(title):
			check_animation(player, skeleton, body, title)

	# The crystal, as an offset the game can hang a light or a bolt on.
	var staff := skeleton.find_bone("Staff")
	var centre := crystal_box(body, skeleton).get_center()
	var offset := skeleton.get_bone_global_rest(staff).affine_inverse() * centre
	print("      crystal centre at rest ", centre, ", offset in the Staff bone's space ", offset)
	player.play("Cast")
	var best := 0.0
	var lifts := []
	for frame in [0, 2, 4, 6, 8, 10]:
		seek(player, "Cast", frame)
		var lift := (skeleton.get_bone_global_pose(staff) * offset).y - centre.y
		lifts.append("f%d %+.3f" % [frame, lift])
		best = maxf(best, lift)
	check("Cast lifts the crystal over 0.10 m", best > 0.10, ", ".join(lifts))
	check("Cast ends in the rest pose", drift_from_rest(skeleton) < 0.0005, "largest difference %.6f" % drift_from_rest(skeleton))

	# Bones a clip has no track for keep the last clip's pose, so break off mid-stride.
	for pose in 8:
		player.play("Walk")
		seek(player, "Walk", pose * 2)
		player.play("Cast")
		seek(player, "Cast", 10)
		best = drift_from_rest(skeleton) if pose == 0 else maxf(best, drift_from_rest(skeleton))
	check("Cast begun at any step of Walk still ends at rest", best < 0.0005, "largest difference %.6f" % best)


func seek(player: AnimationPlayer, title: String, frame: float) -> void:
	player.seek(minf(frame / 24.0, player.get_animation(title).length), true)


func check_animation(player: AnimationPlayer, skeleton: Skeleton3D, body: MeshInstance3D, title: String) -> void:
	var animation := player.get_animation(title)
	var stepped := animation.get_track_count() > 0
	var open := 0.0
	for t in animation.get_track_count():
		stepped = stepped and animation.track_get_interpolation_type(t) == Animation.INTERPOLATION_NEAREST
		var first: Variant = animation.track_get_key_value(t, 0)
		var last: Variant = animation.track_get_key_value(t, animation.track_get_key_count(t) - 1)
		open = maxf(open, first.angle_to(last) if first is Quaternion else (first - last).length())
	check(title + " drives all nine bones", animation.get_track_count() == BONES.size() * 2, "%d tracks" % animation.get_track_count())
	check(title + " is stepped at the right length", stepped and absf(animation.length - LENGTHS[title]) < 0.001,
		"%d tracks, %.4f s" % [animation.get_track_count(), animation.length])
	if title != "Cast":
		check(title + " closes its loop", open < 0.001, "largest first-to-last difference %.6f" % open)

	player.play(title)
	var lowest := INF
	var held := true
	var last_pose := 0.0
	var changes := 0
	var frames := roundi(animation.length * 24.0)
	for frame in range(0, frames, 2):
		seek(player, title, frame + 0.25)
		var early := pose_sum(skeleton)
		lowest = minf(lowest, lowest_point(body, skeleton))
		seek(player, title, frame + 1.75)
		held = held and absf(pose_sum(skeleton) - early) < 1e-5
		changes += int(frame == 0 or absf(early - last_pose) > 1e-4)
		last_pose = early
	check(title + " holds every pose for two frames", held and changes == frames / 2, "%d distinct poses" % changes)
	check(title + " stays on or above the ground", lowest >= -0.001, "min_y %.5f" % lowest)


## One number that changes whenever any bone does.
func pose_sum(skeleton: Skeleton3D) -> float:
	var total := 0.0
	for b in skeleton.get_bone_count():
		var pose := skeleton.get_bone_global_pose(b)
		total += (pose * Vector3(0.31, 0.73, 0.57)).dot(Vector3(1.0, 1.7, 2.3)) * (b + 1)
	return total


func drift_from_rest(skeleton: Skeleton3D) -> float:
	var worst := 0.0
	for b in skeleton.get_bone_count():
		var pose := skeleton.get_bone_global_pose(b)
		var still := skeleton.get_bone_global_rest(b)
		for point: Vector3 in [Vector3.ZERO, Vector3.RIGHT, Vector3.UP, Vector3.BACK]:
			worst = maxf(worst, (pose * point).distance_to(still * point))
	return worst


## Skins the mesh by hand: headless Godot has no GPU to ask.
func lowest_point(body: MeshInstance3D, skeleton: Skeleton3D) -> float:
	var lowest := INF
	var binds: Array[Transform3D] = []
	for i in body.skin.get_bind_count():
		var bone := body.skin.get_bind_bone(i)
		if bone < 0:
			bone = skeleton.find_bone(body.skin.get_bind_name(i))
		binds.append(skeleton.get_bone_global_pose(bone) * body.skin.get_bind_pose(i))
	for s in body.mesh.get_surface_count():
		var arrays := body.mesh.surface_get_arrays(s)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
		var each := bones.size() / points.size()
		for v in points.size():
			var y := 0.0
			for k in each:
				var w := weights[v * each + k]
				if w > 0.0:
					y += (binds[bones[v * each + k]] * points[v]).y * w
			lowest = minf(lowest, y)
	return lowest


func crystal_box(body: MeshInstance3D, _skeleton: Skeleton3D) -> AABB:
	for s in body.mesh.get_surface_count():
		if body.mesh.surface_get_material(s).resource_name == "Crystal":
			return points_box(body.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX])
	return AABB()


func points_box(points: PackedVector3Array) -> AABB:
	var box := AABB(points[0], Vector3.ZERO)
	for p in points:
		box = box.expand(p)
	return box


# ------------------------------------------------------------------ castle

func check_castle(scene: Node) -> void:
	var body := scene.find_child("CastleBody", true, false) as MeshInstance3D
	var glow := scene.find_child("CastleGlow", true, false) as MeshInstance3D
	var count := scene.find_children("*", "MeshInstance3D", true, false).size()
	check("CastleBody and CastleGlow, nothing else", body != null and glow != null and count == 2, "%d meshes" % count)
	if body == null or glow == null:
		return
	check("both sit on the scene origin", body.transform.is_equal_approx(Transform3D.IDENTITY) and glow.transform.is_equal_approx(Transform3D.IDENTITY))
	var triangles := check_surfaces(body, BODY, CASTLE_TEXTURED, []) + check_surfaces(glow, GLOW, CASTLE_TEXTURED, EMISSIVE)
	check("4000 to 7500 triangles", triangles >= 4000 and triangles <= 7500, "%d" % triangles)
	var box := body.mesh.get_aabb().merge(glow.mesh.get_aabb())
	check("foundation at or below -0.25", box.position.y <= -0.25, "from %s to %s" % [box.position, box.end])

	var door := AABB()
	for s in glow.mesh.get_surface_count():
		if glow.mesh.surface_get_material(s).resource_name.begins_with("Mat_CastleDoor"):
			var part := points_box(glow.mesh.surface_get_arrays(s)[Mesh.ARRAY_VERTEX])
			door = part if door.size == Vector3.ZERO else door.merge(part)
	check("doorway centred on x -0.60", absf(door.get_center().x - DOOR.x) < 0.02, "x %.3f to %.3f" % [door.position.x, door.end.x])
	check("doorway from the step to about 1.6", absf(door.position.y) < 0.03 and absf(door.end.y - 1.6) < 0.05, "y %.3f to %.3f" % [door.position.y, door.end.y])
	check("doorway within 0.15 of z +1.35", absf(door.end.z - DOOR.z) <= 0.15 and absf(door.position.z - DOOR.z) <= 0.1501,
		"z %.3f to %.3f" % [door.position.z, door.end.z])
	check("doorway faces +Z", door_faces_front(glow))
	check("normals are unit length and agree with the winding", bad_normals(body) + bad_normals(glow) == 0,
		"%d bad triangles" % (bad_normals(body) + bad_normals(glow)))


func door_faces_front(glow: MeshInstance3D) -> bool:
	var front := 0.0
	var back := 0.0
	for s in glow.mesh.get_surface_count():
		if glow.mesh.surface_get_material(s).resource_name.begins_with("Mat_CastleDoor"):
			for n: Vector3 in glow.mesh.surface_get_arrays(s)[Mesh.ARRAY_NORMAL]:
				front += maxf(n.z, 0.0)
				back += maxf(-n.z, 0.0)
	return front > 0.0 and back < 0.001


## Godot winds front faces clockwise, so the normal opposes the counter-clockwise cross.
func bad_normals(node: MeshInstance3D) -> int:
	var bad := 0
	for s in node.mesh.get_surface_count():
		var arrays := node.mesh.surface_get_arrays(s)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for i in range(0, index.size(), 3):
			var a := points[index[i]]
			var n := (points[index[i + 2]] - a).cross(points[index[i + 1]] - a)
			if n.length() < 1e-7:
				continue
			for k in 3:
				var normal := normals[index[i + k]]
				if absf(normal.length() - 1.0) > 0.01 or normal.dot(n.normalized()) < 0.5:
					bad += 1
					break
	return bad
