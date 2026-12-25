extends SceneTree
## Headless check of the citadel and bridge kit. Loads the .glb files straight from disk,
## so it needs no editor import:
##   godot --headless --path game --script res://province/tools/blender/check_citadel_kit.gd

const MODELS := "res://province/assets/models/"

## Triangle budget and the box each piece has to fill, in metres.
const KIT := {
	citadel_wall = {body = "WallBody", glow = "", tris = [600, 1400],
		low = Vector3(-8, -0.8, -1.4), high = Vector3(8, 6.5, 1.4)},
	citadel_tower = {body = "TowerBody", glow = "TowerGlow", tris = [1200, 2200],
		low = Vector3(-3.4, -0.8, -3.4), high = Vector3(3.4, 12.5, 3.4)},
	citadel_gatehouse = {body = "GatehouseBody", glow = "GatehouseGlow", tris = [1800, 3200],
		low = Vector3(-8, -0.8, -2.75), high = Vector3(8, 11.5, 2.75)},
	citadel_keep = {body = "KeepBody", glow = "KeepGlow", tris = [4000, 6500],
		low = Vector3(-12, -0.8, -10), high = Vector3(12, 27, 10)},
	# The piers' cutwaters stand 0.55 m outside the parapets.
	bridge_span = {body = "BridgeBody", glow = "BridgeGlow", tris = [1800, 3200],
		low = Vector3(-12, -6, -3.25), high = Vector3(12, 5.45, 3.25)},
}
const COLOURS := {
	PM_CastleBrick = "543987", PM_TrimStone = "8B70BC", PM_SlateRoof = "362066",
	PM_AmethystStone = "432B70", PM_Iron = "221638", PM_Gold = "E8A828",
	PM_AmberGlow = "FFC828", PM_ObsidianTech = "1C1630", PM_CircuitGlow = "68FFAE",
}
## Metallic and roughness.
const METALS := {PM_Iron = Vector2(0.55, 0.55), PM_Gold = Vector2(0.65, 0.42)}
const GLOWS := {PM_AmberGlow = 2.2, PM_CircuitGlow = 2.5}
## Tiling stone, at 0.25 repeats per metre.
const TILED := ["PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_AmethystStone"]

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
	var names := [want.body] if want.glow == "" else [want.body, want.glow]
	var got_names := meshes.keys()
	got_names.sort()
	expect(got_names == names, "meshes are %s: %s" % [names, got_names])
	expect(state.images.is_empty(), "no embedded textures (%d)" % state.images.size())

	var total := 0
	var counts := []
	var box := AABB()
	for mesh_name: String in meshes:
		var info := measure(meshes[mesh_name][0], meshes[mesh_name][1])
		box = info.box if total == 0 else box.merge(info.box)
		total += info.tris
		counts.append("%s %d" % [mesh_name, info.tris])
		expect(info.flipped == 0 and info.bad_normals == 0, "%s: normals are unit length and on the front (%d flipped, %d bad)" % [mesh_name, info.flipped, info.bad_normals])
		check_materials(mesh_name, meshes[mesh_name][0], mesh_name == want.glow)

	expect(total >= want.tris[0] and total <= want.tris[1], "%d to %d triangles: %d (%s)" % [want.tris[0], want.tris[1], total, ", ".join(counts)])
	var off := (box.position - want.low as Vector3).abs().max((box.end - want.high as Vector3).abs())
	expect(maxf(off.x, maxf(off.y, off.z)) <= 0.03, "bounds %s to %s" % [box.position, box.end])

	if meshes.has(want.body):
		var body := faces_of([meshes[want.body]])
		outward("body alone", body, box)
		if want.glow != "":
			outward("body with its glass", faces_of(meshes.values()), box)
		if piece == "citadel_gatehouse":
			check_gate(faces_of(meshes.values()))
		if piece == "bridge_span":
			check_deck(body)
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


func check_materials(mesh_name: String, mesh: Mesh, glowing: bool) -> void:
	var labels := []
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
		if METALS.has(label) and not Vector2(mat.metallic, mat.roughness).is_equal_approx(METALS[label]):
			wrong.append("%s metallic %.2f roughness %.2f" % [label, mat.metallic, mat.roughness])
		if GLOWS.has(label) != glowing:
			wrong.append("%s is on the wrong mesh" % label)
		if glowing and not (mat.emission_enabled and absf(mat.emission_energy_multiplier - GLOWS.get(label, 0.0)) < 0.01):
			wrong.append("%s glows at %.2f" % [label, mat.emission_energy_multiplier])
		if not glowing and mat.emission_enabled:
			wrong.append("%s glows" % label)
		var uv := corners_of(mesh, s)
		if uv[3] == null or uv[3].size() != uv[0].size():
			wrong.append("%s has no UVs" % label)
		elif label in TILED:
			var scale := uv_scale(uv)
			if scale < 0.22 or scale > 0.28:
				wrong.append("%s UVs run at %.3f per metre" % [label, scale])
		elif glowing:
			for t: Vector2 in uv[3]:
				if t.x < -0.001 or t.y < -0.001 or t.x > 1.001 or t.y > 1.001:
					wrong.append("%s has UVs outside 0..1" % label)
					break
	expect(wrong.is_empty(), "%s: %s%s" % [mesh_name, ", ".join(labels), "" if wrong.is_empty() else "  <- " + "; ".join(wrong)])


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
		var lift := rng.randf_range(0.02, 0.98)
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


## The archway has to let a 5.6 m x 4.8 m box straight through, standing on the paving
## (y = 0.04).
func check_gate(faces: PackedVector3Array) -> void:
	var tree := tree_of(faces)
	var blocked := 0
	var rays := 0
	for i in 57:
		for j in 49:
			var from := Vector3(lerpf(-2.8, 2.8, i / 56.0), lerpf(0.05, 4.85, j / 48.0), 10.0)
			rays += 1
			if not tree.intersect_ray(from, Vector3.FORWARD).is_empty():
				blocked += 1
	expect(blocked == 0, "archway is open 5.6 m wide x 4.8 m tall: %d of %d rays blocked" % [blocked, rays])
	var left := tree.intersect_ray(Vector3(0, 1.5, 0), Vector3.LEFT)
	var right := tree.intersect_ray(Vector3(0, 1.5, 0), Vector3.RIGHT)
	var up := tree.intersect_ray(Vector3(0, 1.5, 0), Vector3.UP)
	var down := tree.intersect_ray(Vector3(0, 1.5, 0), Vector3.DOWN)
	expect(not (left.is_empty() or right.is_empty() or up.is_empty() or down.is_empty()), "archway has jambs, a crown and a floor")
	if not (left.is_empty() or right.is_empty() or up.is_empty() or down.is_empty()):
		print("        jambs at x = %.3f and %.3f, floor y = %.3f, crown y = %.3f" % [left.position.x, right.position.x, down.position.y, up.position.y])


## The road has to follow the curve the game walks on.
func check_deck(faces: PackedVector3Array) -> void:
	var tree := tree_of(faces)
	var worst := 0.0
	var missed := 0
	for z: float in [-2.0, -1.0, 0.0, 1.0, 2.0]:
		for i in 481:
			var x := lerpf(-11.99, 11.99, i / 480.0)
			var want := 1.35 * cos(x / 12.0 * PI * 0.5)
			var hit := tree.intersect_ray(Vector3(x, want + 0.9, z), Vector3.DOWN)
			if hit.is_empty():
				missed += 1
			else:
				worst = maxf(worst, absf(hit.position.y - want))
	expect(missed == 0 and worst <= 0.02, "deck follows 1.35 cos(x / 12 * pi / 2): largest error %.4f m, %d rays missed" % [worst, missed])
	var under := tree.intersect_ray(Vector3(0, -5, 0), Vector3.UP)
	expect(not under.is_empty() and under.position.y > -2.2, "arch clears y = -2.2 at the centre: %.3f" % (under.position.y if under else -99.0))
