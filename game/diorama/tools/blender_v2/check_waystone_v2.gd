extends SceneTree
## Headless check of the look-dev v2 waystone. Loads the .glb straight from disk, so
## it needs no editor import:
##   godot --headless --path game --script res://diorama/tools/blender_v2/check_waystone_v2.gd

const GLB := "res://diorama/assets/lookdev_v2/waystone_gateway.glb"
const LINEAR := [BaseMaterial3D.TEXTURE_FILTER_LINEAR, BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS]

var failures := 0


func expect(ok: bool, what: String) -> void:
	print("  %s  %s" % ["PASS" if ok else "FAIL", what])
	if not ok:
		failures += 1


func _init() -> void:
	print("waystone_gateway.glb")
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(ProjectSettings.globalize_path(GLB), state)
	expect(err == OK, "loads: %s" % error_string(err))
	if err != OK:
		finish()
		return
	var root := doc.generate_scene(state)
	expect(root != null, "makes a scene")

	var meshes := {}
	collect(root, Transform3D.IDENTITY, meshes)
	expect(meshes.size() == 2 and meshes.has("WaystoneBody") and meshes.has("WaystoneGlow"),
			"meshes are WaystoneBody and WaystoneGlow: %s" % [meshes.keys()])

	var total := 0
	var box := AABB()
	var first := true
	for mesh_name: String in meshes:
		var info := measure(meshes[mesh_name][0], meshes[mesh_name][1])
		total += info.tris
		box = info.box if first else box.merge(info.box)
		first = false
		print("  %s: %d triangles, %d surfaces, %s" % [mesh_name, info.tris, info.surfaces, info.box])
		expect(info.flipped == 0, "%s: every normal is on its triangle's front (%d are not)" % [mesh_name, info.flipped])
		expect(info.bad_normals == 0, "%s: every normal has length 1" % mesh_name)
		check_materials(mesh_name, meshes[mesh_name][0])

	print("  bounds: %s to %s" % [box.position, box.end])
	expect(total >= 5000 and total <= 8500, "5000 to 8500 triangles: %d" % total)
	expect(box.position.y <= -0.20 and box.position.y >= -0.27, "foundation reaches y = %.4f" % box.position.y)
	expect(box.size.y >= 4.3 and box.size.y <= 5.1, "height 4.3 to 5.1 m: %.4f" % box.size.y)
	expect(box.size.x >= 4.0 and box.size.x <= 4.8, "width 4.0 to 4.8 m: %.4f" % box.size.x)
	if meshes.has("WaystoneBody"):
		outward(meshes["WaystoneBody"][0], meshes["WaystoneBody"][1])
	root.free()
	finish()


func finish() -> void:
	print("RESULT: %s" % ("ALL CHECKS PASSED" if failures == 0 else "%d FAILED" % failures))
	quit(0 if failures == 0 else 1)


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
	return [points, normals, index]


func measure(mesh: Mesh, at: Transform3D) -> Dictionary:
	var out := {tris = 0, surfaces = mesh.get_surface_count(), flipped = 0, bad_normals = 0, box = AABB()}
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


## Fires rays in from all round at the solid mesh; a ray should always meet a front.
func outward(mesh: Mesh, at: Transform3D) -> void:
	var faces := PackedVector3Array()
	for s in mesh.get_surface_count():
		var got := corners_of(mesh, s)
		for i: int in got[2]:
			faces.append(at * got[0][i])
	var tree := TriangleMesh.new()
	tree.create_from_faces(faces)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var hits := 0
	var backs := 0
	for i in 20000:
		var turn := rng.randf_range(0.0, TAU)
		var lift := rng.randf_range(0.02, 0.98)
		var away := Vector3(cos(turn) * sqrt(1.0 - lift * lift), lift, sin(turn) * sqrt(1.0 - lift * lift))
		var aim := Vector3(rng.randf_range(-2.1, 2.1), rng.randf_range(-0.2, 4.4), rng.randf_range(-0.6, 1.8))
		var hit := tree.intersect_ray(aim + away * 20.0, -away)
		if hit.is_empty():
			continue
		hits += 1
		var k: int = hit.face_index * 3
		if (faces[k + 2] - faces[k]).cross(faces[k + 1] - faces[k]).dot(away) < 0.0:
			backs += 1
	expect(hits > 1000 and backs < hits * 0.005, "body faces outward: %d of %d rays met a back face" % [backs, hits])


func check_materials(mesh_name: String, mesh: Mesh) -> void:
	for s in mesh.get_surface_count():
		var mat := mesh.surface_get_material(s) as BaseMaterial3D
		if mat == null:
			expect(false, "%s surface %d has a material" % [mesh_name, s])
			continue
		var label := mat.resource_name
		var used := []
		for slot in [BaseMaterial3D.TEXTURE_ALBEDO, BaseMaterial3D.TEXTURE_ROUGHNESS, BaseMaterial3D.TEXTURE_NORMAL, BaseMaterial3D.TEXTURE_EMISSION]:
			var tex := mat.get_texture(slot)
			if tex:
				used.append(tex.get_size())
		expect(not used.is_empty() and used.all(func(size: Vector2) -> bool: return size == Vector2(512, 512)),
				"%s: %d embedded textures, all 512x512" % [label, used.size()])
		expect(mat.texture_filter in LINEAR, "%s: Linear filtering (mode %d)" % [label, mat.texture_filter])
		if mesh_name == "WaystoneBody":
			expect(mat.get_texture(BaseMaterial3D.TEXTURE_ROUGHNESS) != null and roughness_varies(mat), "%s: roughness varies" % label)
			expect(mat.vertex_color_use_as_albedo, "%s: uses the baked vertex shading" % label)
			expect(not mat.emission_enabled, "%s: does not glow" % label)
		else:
			expect(mat.emission_enabled and mat.get_texture(BaseMaterial3D.TEXTURE_EMISSION) != null and mat.emission_energy_multiplier > 0.5,
					"%s: glows at %.2f" % [label, mat.emission_energy_multiplier])
	if mesh_name == "WaystoneGlow":
		var names := []
		for s in mesh.get_surface_count():
			names.append(mesh.surface_get_material(s).resource_name)
			if names[-1] == "Mat_WaystoneVeil":
				var veil := mesh.surface_get_material(s) as BaseMaterial3D
				expect(veil.transparency in [BaseMaterial3D.TRANSPARENCY_ALPHA, BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS],
						"portal veil is translucent (mode %d)" % veil.transparency)
		for wanted in ["Mat_WaystoneVeil", "Mat_WaystoneCircuit", "Mat_WaystoneHalo", "Mat_WaystoneEmber"]:
			expect(wanted in names, "has %s" % wanted)


func roughness_varies(mat: BaseMaterial3D) -> bool:
	var image := mat.get_texture(BaseMaterial3D.TEXTURE_ROUGHNESS).get_image()
	if image.is_compressed():
		image.decompress()
	var low := 1.0
	var high := 0.0
	for y in range(0, image.get_height(), 8):
		for x in range(0, image.get_width(), 8):
			var g := image.get_pixel(x, y).g
			low = minf(low, g)
			high = maxf(high, g)
	return high - low > 0.1
