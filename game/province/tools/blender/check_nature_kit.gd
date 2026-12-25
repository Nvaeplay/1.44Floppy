extends SceneTree
## Headless check of the nature and camp kit. Loads the .glb files straight from disk, so it
## needs no editor import:
##   godot --headless --path game --script res://province/tools/blender/check_nature_kit.gd

const MODELS := "res://province/assets/models/"

## Each mesh's materials, the triangle budget, how far the base is buried, and the least and
## greatest height and width, in metres.
const KIT := {
	tree_jungle_hero = {meshes = {TreeTrunk = ["PM_DarkWood"], TreeCanopy = ["PM_JungleFoliage"]}, tris = [2600, 4200],
		base = -1.2, tall = [12.0, 13.5], wide = [10.0, 12.0], canopy = 5.5},
	tree_jungle_med = {meshes = {TreeTrunk = ["PM_DarkWood"], TreeCanopy = ["PM_JungleFoliage"]}, tris = [1400, 2400],
		base = -0.9, tall = [6.5, 8.0], wide = [5.6, 7.0], canopy = 3.2},
	tree_bog_cypress = {meshes = {TreeTrunk = ["PM_DarkWood"], TreeCanopy = ["PM_BogFoliage"]}, tris = [1400, 2500],
		base = -1.4, tall = [8.7, 9.3], wide = [4.5, 7.0], canopy = 3.5},
	cliff_boulder = {meshes = {BoulderBody = ["PM_AmethystStone"]}, tris = [500, 1000],
		base = -0.9, tall = [2.8, 3.2], wide = [4.6, 5.5]},
	crystal_node = {meshes = {CrystalBase = ["PM_AmethystStone"], CrystalShards = ["PM_Crystal"]}, tris = [400, 800],
		base = -0.4, tall = [2.1, 2.3], wide = [1.3, 1.65]},
	camp_lantern = {meshes = {LanternBody = ["PM_DarkWood", "PM_Iron"], LanternGlow = ["PM_AmberGlow"]}, tris = [350, 700],
		base = -0.5, tall = [2.7, 2.9], wide = [0.9, 1.3]},
	camp_brazier = {meshes = {BrazierBody = ["PM_Iron"], BrazierGlow = ["PM_AmberGlow"]}, tris = [450, 900],
		base = -0.2, tall = [1.1, 1.3], wide = [0.9, 1.0]},
}
const COLOURS := {
	PM_DarkWood = "4D2442", PM_JungleFoliage = "9E29E8", PM_BogFoliage = "49347A", PM_AmethystStone = "543987",
	PM_Crystal = "24C8FF", PM_Iron = "221638", PM_AmberGlow = "FFC828",
}
const ROUGHNESS := {
	PM_DarkWood = 0.92, PM_JungleFoliage = 0.82, PM_BogFoliage = 0.86, PM_AmethystStone = 0.92,
	PM_Crystal = 0.20, PM_Iron = 0.55, PM_AmberGlow = 0.60,
}
const METALS := {PM_Iron = 0.55}
const GLOWS := {PM_Crystal = 1.6, PM_AmberGlow = 2.2}

var failures := 0


func expect(ok: bool, what: String) -> void:
	print("  %s  %s" % ["PASS" if ok else "FAIL", what])
	if not ok:
		failures += 1


func _init() -> void:
	for piece: String in KIT:
		check_piece(piece, KIT[piece])
	print("RESULT: %s" % ("ALL CHECKS PASSED" if failures == 0 else "%d FAILED" % failures))
	quit(0 if failures == 0 else 1)


func check_piece(piece: String, want: Dictionary) -> void:
	print("\n%s.glb" % piece)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(ProjectSettings.globalize_path(MODELS + piece + ".glb"), state)
	var root: Node = doc.generate_scene(state) if err == OK else null
	expect(root != null, "loads: %s" % error_string(err))
	if root == null:
		return

	var meshes := {}
	collect(root, Transform3D.IDENTITY, meshes)
	var names: Array = want.meshes.keys().map(func(n): return String(n))
	var got_names := meshes.keys()
	names.sort()
	got_names.sort()
	expect(got_names == names, "meshes are %s: %s" % [names, got_names])
	expect(state.images.is_empty() and state.textures.is_empty(), "no embedded textures (%d)" % state.images.size())

	var total := 0
	var counts := []
	var box := AABB()
	for mesh_name: String in meshes:
		var info := measure(meshes[mesh_name][0], meshes[mesh_name][1])
		box = info.box if total == 0 else box.merge(info.box)
		total += info.tris
		counts.append("%s %d" % [mesh_name, info.tris])
		expect(info.flipped == 0 and info.bad_normals == 0, "%s: normals are unit length and on the front (%d flipped, %d bad)" % [mesh_name, info.flipped, info.bad_normals])
		check_materials(mesh_name, meshes[mesh_name][0], want.meshes.get(mesh_name, []))
		if mesh_name == "TreeCanopy":
			expect(info.box.position.y >= want.canopy, "canopy stays above y = %.1f: lowest leaf %.3f" % [want.canopy, info.box.position.y])

	expect(total >= want.tris[0] and total <= want.tris[1], "%d to %d triangles: %d (%s)" % [want.tris[0], want.tris[1], total, ", ".join(counts)])
	expect(absf(box.position.y - want.base) <= 0.01, "base is sunk to y = %.1f: %.3f" % [want.base, box.position.y])
	expect(box.end.y >= want.tall[0] and box.end.y <= want.tall[1], "stands %.1f to %.1f m tall: %.3f" % [want.tall[0], want.tall[1], box.end.y])
	var wide := maxf(box.size.x, box.size.z)
	expect(wide >= want.wide[0] and wide <= want.wide[1], "is %.2f to %.2f m across: %.3f" % [want.wide[0], want.wide[1], wide])
	print("        bounds %s to %s" % [box.position, box.end])
	for mesh_name: String in meshes:
		outward(mesh_name, faces_of([meshes[mesh_name]]), measure(meshes[mesh_name][0], meshes[mesh_name][1]).box)
	if meshes.size() > 1:
		outward("whole piece", faces_of(meshes.values()), box)
	root.free()


func collect(node: Node, above: Transform3D, found: Dictionary) -> void:
	var here := above
	if node is Node3D:
		here = above * (node as Node3D).transform
	if node is MeshInstance3D:
		found[String(node.name)] = [(node as MeshInstance3D).mesh, here]
	for child in node.get_children():
		collect(child, here, found)


func corners_of(mesh: Mesh, surface: int) -> Array:
	var arrays := mesh.surface_get_arrays(surface)
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var index = arrays[Mesh.ARRAY_INDEX]
	if index == null or index.is_empty():
		index = PackedInt32Array(range(points.size()))
	return [points, normals, index, arrays[Mesh.ARRAY_TEX_UV]]


func measure(mesh: Mesh, at: Transform3D) -> Dictionary:
	var out := {tris = 0, flipped = 0, bad_normals = 0, box = AABB()}
	var started := false
	for s in mesh.get_surface_count():
		var got := corners_of(mesh, s)
		var points: PackedVector3Array = got[0]
		var normals: PackedVector3Array = got[1]
		var index: PackedInt32Array = got[2]
		out.tris += index.size() / 3
		for p in points:
			var q := at * p
			out.box = out.box.expand(q) if started else AABB(q, Vector3.ZERO)
			started = true
		for n in normals:
			if absf(n.length() - 1.0) > 0.02:
				out.bad_normals += 1
		for i in range(0, index.size(), 3):
			var a := points[index[i]]
			# Godot's front faces run clockwise.
			var face := (points[index[i + 2]] - a).cross(points[index[i + 1]] - a)
			for k in 3:
				if face.dot(normals[index[i + k]]) <= 0.0:
					out.flipped += 1
					break
	return out


func check_materials(mesh_name: String, mesh: Mesh, contract: Array) -> void:
	var labels := []
	var notes := []
	var wrong := []
	for s in mesh.get_surface_count():
		var mat := mesh.surface_get_material(s) as BaseMaterial3D
		var label := mat.resource_name if mat else "no material"
		labels.append(label)
		if not COLOURS.has(label):
			wrong.append("%s is not in the contract" % label)
			continue
		var want := Color(COLOURS[label])
		var is_colour := mat.albedo_color
		if maxf(absf(is_colour.r - want.r), maxf(absf(is_colour.g - want.g), absf(is_colour.b - want.b))) > 0.01:
			wrong.append("%s is #%s" % [label, is_colour.to_html(false)])
		if absf(mat.metallic - METALS.get(label, 0.0)) > 0.01 or absf(mat.roughness - ROUGHNESS[label]) > 0.01:
			wrong.append("%s metallic %.2f roughness %.2f" % [label, mat.metallic, mat.roughness])
		if mat.emission_enabled != GLOWS.has(label):
			wrong.append("%s has the wrong emission" % label)
		elif mat.emission_enabled and absf(mat.emission_energy_multiplier - GLOWS[label]) > 0.01:
			wrong.append("%s glows at %.2f" % [label, mat.emission_energy_multiplier])
		var uv := corners_of(mesh, s)
		if uv[3] == null or uv[3].size() != uv[0].size():
			wrong.append("%s has no UVs" % label)
			continue
		var scale := uv_scale(uv)
		notes.append("%s %.2f/m" % [label, scale])
		if scale < 0.25 or scale > 0.40:
			wrong.append("%s UVs run at %.3f per metre" % [label, scale])
	labels.sort()
	if labels != contract:
		wrong.append("expected %s" % [contract])
	expect(wrong.is_empty(), "%s: %s%s" % [mesh_name, ", ".join(notes), "" if wrong.is_empty() else "  <- " + "; ".join(wrong)])


## Repeats per metre over the whole surface, from the UV area against the real area.
func uv_scale(got: Array) -> float:
	var real := 0.0
	var flat := 0.0
	for i in range(0, got[2].size(), 3):
		var a: int = got[2][i]
		var b: int = got[2][i + 1]
		var c: int = got[2][i + 2]
		real += (got[0][b] - got[0][a]).cross(got[0][c] - got[0][a]).length()
		flat += absf((got[3][b] - got[3][a]).cross(got[3][c] - got[3][a]))
	return sqrt(flat / real)


func faces_of(parts: Array) -> PackedVector3Array:
	var faces := PackedVector3Array()
	for part: Array in parts:
		for s in part[0].get_surface_count():
			var got := corners_of(part[0], s)
			for i: int in got[2]:
				faces.append(part[1] * got[0][i])
	return faces


func tree_of(faces: PackedVector3Array) -> TriangleMesh:
	var tree := TriangleMesh.new()
	tree.create_from_faces(faces)
	return tree


## Fires rays in from all round at the solid mesh; a ray should always meet a front.
func outward(what: String, faces: PackedVector3Array, box: AABB) -> void:
	var tree := tree_of(faces)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var hits := 0
	var backs := 0
	for i in 20000:
		var turn := rng.randf_range(0.0, TAU)
		var lift := rng.randf_range(-0.98, 0.98)
		var away := Vector3(cos(turn) * sqrt(1.0 - lift * lift), lift, sin(turn) * sqrt(1.0 - lift * lift))
		var aim := box.position + box.size * Vector3(rng.randf(), rng.randf(), rng.randf())
		var hit := tree.intersect_ray(aim + away * 60.0, -away)
		if hit.is_empty():
			continue
		hits += 1
		var k: int = hit.face_index * 3
		if (faces[k + 2] - faces[k]).cross(faces[k + 1] - faces[k]).dot(away) < 0.0:
			backs += 1
	expect(hits > 1000 and backs < hits * 0.005, "%s faces outward: %d of %d rays met a back face" % [what, backs, hits])
