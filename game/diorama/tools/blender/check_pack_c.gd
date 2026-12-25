extends SceneTree
## Loads the two trees and two crystal clusters and checks them against the pack's
## contract: materials, nearest textures, triangles, reach and clearances.
## godot --headless --path game --script res://diorama/tools/blender/check_pack_c.gd

const MODELS := "res://diorama/assets/models/"
const FOLIAGE := ["Mat_CanopyLow", "Mat_CanopyMid", "Mat_CanopyHigh"]
const TREE := ["Mat_Bark", "Mat_CanopyLow", "Mat_CanopyMid", "Mat_CanopyHigh"]
const CLUSTER := ["Mat_Crystal", "Mat_CrystalRock"]
const BUDGET := {
	"tree_hero": [4000, 6500],
	"tree_small": [2000, 3500],
	"crystal_cluster": [400, 800],
	"crystal_cluster_alt": [400, 800],
}

var failures := 0


func _initialize() -> void:
	for title: String in BUDGET:
		check_model(title)
	print("RESULT: ", "PASS" if failures == 0 else "%d FAILED" % failures)
	quit(1 if failures else 0)


func check(what: String, ok: bool, detail := "") -> void:
	if not ok:
		failures += 1
	print("PASS  " if ok else "FAIL  ", what, "" if detail == "" else "  [%s]" % detail)


func check_model(title: String) -> void:
	print("--- ", title, ".glb")
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(MODELS + title + ".glb"), state)
	check("append_from_file", error == OK, error_string(error))
	if error != OK:
		return
	var scene := document.generate_scene(state)
	check("generate_scene", scene != null)
	if scene == null:
		return

	var points := {}        # material name: its vertices, in scene space
	var by_node := {}       # node name: names of its materials
	var triangles := 0
	var against := 0
	for node: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		by_node[String(node.name)] = []
		var to_scene := node.transform
		var up: Node = node.get_parent()
		while up is Node3D:
			to_scene = (up as Node3D).transform * to_scene
			up = up.get_parent()
		for s in node.mesh.get_surface_count():
			var m := node.mesh.surface_get_material(s) as BaseMaterial3D
			var arrays := node.mesh.surface_get_arrays(s)
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			triangles += index.size() / 3
			by_node[String(node.name)].append(m.resource_name)
			points[m.resource_name] = to_scene * vertices
			# Godot winds front faces clockwise.
			for i in range(0, index.size(), 3):
				var a := vertices[index[i]]
				var out := (vertices[index[i + 2]] - a).cross(vertices[index[i + 1]] - a)
				if out.dot(normals[index[i]] + normals[index[i + 1]] + normals[index[i + 2]]) < 0.0:
					against += 1
			var texture := m.albedo_texture
			check("%s/%s is textured, nearest filtered" % [node.name, m.resource_name], texture != null and m.texture_filter in [
				BaseMaterial3D.TEXTURE_FILTER_NEAREST, BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS],
				"%s, %d triangles, albedo #%s, has UVs %s" % ["%dx%d" % [texture.get_width(), texture.get_height()] if texture else "none",
				index.size() / 3, m.albedo_color.to_html(false), arrays[Mesh.ARRAY_TEX_UV] != null])
			if m.resource_name == "Mat_Crystal":
				check("Mat_Crystal glows", m.emission_enabled, "energy %.2f" % m.emission_energy_multiplier)

	var wanted: Array = (TREE if title.begins_with("tree") else CLUSTER).duplicate()
	var found: Array = points.keys()
	wanted.sort()
	found.sort()
	check("exactly the contracted materials", found == wanted, ", ".join(found))
	var budget: Array = BUDGET[title]
	check("%d to %d triangles" % budget, triangles >= budget[0] and triangles <= budget[1], str(triangles))
	check("every face agrees with its normals", against == 0, "%d against" % against)
	if found == wanted:
		if title.begins_with("tree"):
			check_tree(title, points)
		else:
			check_cluster(points, by_node)
	scene.free()


func check_tree(title: String, points: Dictionary) -> void:
	var bark := bounds(points["Mat_Bark"])
	var canopy := AABB(points[FOLIAGE[0]][0], Vector3.ZERO)
	var spread := 0.0
	for m: String in FOLIAGE:
		canopy = canopy.merge(bounds(points[m]))
		spread = maxf(spread, radius(points[m]))
	print("      bark ", bark.position, " to ", bark.end)
	print("      canopy ", canopy.position, " to ", canopy.end, ", radius %.3f" % spread)
	# Roots are the bark below knee height; the boughs above reach further.
	var reach := Vector2.ZERO
	for p: Vector3 in points["Mat_Bark"]:
		if p.y < 0.6:
			reach = reach.max(Vector2(p.x, p.z))
	if title == "tree_hero":
		check("roots go down to -0.50 or lower", bark.position.y <= -0.50, "%.3f" % bark.position.y)
		check("roots reach 1.65 m at most toward +X and +Z", maxf(reach.x, reach.y) <= 1.65, "+X %.3f, +Z %.3f" % [reach.x, reach.y])
		check("canopy spans about 2.6 to 5.3", absf(canopy.position.y - 2.6) < 0.25 and absf(canopy.end.y - 5.3) < 0.15,
			"%.3f to %.3f" % [canopy.position.y, canopy.end.y])
	else:
		check("roots go down to -0.40 or lower", bark.position.y <= -0.40, "%.3f" % bark.position.y)
		check("canopy radius 1.85 m at most", spread <= 1.85, "%.3f" % spread)
		check("bark stays inside that radius too", radius(points["Mat_Bark"]) <= 1.85, "%.3f" % radius(points["Mat_Bark"]))
		check("canopy spans about 1.4 to 3.1", absf(canopy.position.y - 1.4) < 0.15 and absf(canopy.end.y - 3.1) < 0.15,
			"%.3f to %.3f" % [canopy.position.y, canopy.end.y])


func check_cluster(points: Dictionary, by_node: Dictionary) -> void:
	check("separate CrystalShards and CrystalBase", by_node.size() == 2 and by_node.get("CrystalShards") == ["Mat_Crystal"]
		and by_node.get("CrystalBase") == ["Mat_CrystalRock"], str(by_node))
	var shards := bounds(points["Mat_Crystal"])
	var base := bounds(points["Mat_CrystalRock"])
	var both := shards.merge(base)
	var wide := maxf(radius(points["Mat_Crystal"]), radius(points["Mat_CrystalRock"]))
	print("      shards ", shards.position, " to ", shards.end)
	print("      base ", base.position, " to ", base.end)
	check("base goes down to -0.15 or lower", base.position.y <= -0.15, "%.3f" % base.position.y)
	check("1.35 m tall at most", both.end.y <= 1.35, "%.3f" % both.end.y)
	check("radius 0.50 m at most", wide <= 0.50, "%.3f" % wide)


func bounds(points: PackedVector3Array) -> AABB:
	var box := AABB(points[0], Vector3.ZERO)
	for p in points:
		box = box.expand(p)
	return box


func radius(points: PackedVector3Array) -> float:
	var most := 0.0
	for p in points:
		most = maxf(most, Vector2(p.x, p.z).length())
	return most
