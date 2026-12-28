extends SceneTree
## Stream the untouched procedural meshes to the comparison renderer.
## No editor import, scene save, or gameplay loop.
const Guards = preload("res://cozy_lab/scripts/cozy_guards.gd")
const Castle = preload("res://cozy_lab/scripts/cozy_castle.gd")

func emit_mesh(label: String, mesh: Mesh, xf: Transform3D, paint: String) -> void:
	for s in mesh.get_surface_count():
		var a := mesh.surface_get_arrays(s)
		var points := []
		for p: Vector3 in a[Mesh.ARRAY_VERTEX]:
			var v := xf * p
			points.append([v.x, v.z, v.y])
		var colors := []
		for c: Color in a[Mesh.ARRAY_COLOR]:
			colors.append(c.to_html(false))
		print("AB02 ", JSON.stringify([label, paint, points, colors, a[Mesh.ARRAY_INDEX]]))

func visit(node: Node3D, xf: Transform3D) -> void:
	if node is MeshInstance3D:
		var paint := "steel"
		if node.material_override.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED:
			paint = "visor"
		elif node.material_override.metallic == 0:
			paint = "cloth"
		emit_mesh("guard", node.mesh, xf, paint)
	for child in node.get_children():
		visit(child, xf * child.transform)

func _init() -> void:
	var guards := Guards.new()
	guards._make_paints()
	guards._make_meshes()
	var guard := Guards.Warden.new()
	guards._dress(guard)
	visit(guard.model, Transform3D.IDENTITY)
	guard.free()
	guards.free()
	var castle := Castle.new()
	castle._parts.Floor3 = castle
	castle._build_oracle(Vector2.ZERO, 0)
	castle._parts.Oracle1.position = Vector3.ZERO
	for part: String in castle._batches:
		for paint: String in castle._batches[part]:
			var local: Transform3D = castle._parts[part].transform
			emit_mesh("oracle", castle._batches[part][paint].to_mesh(), local, paint)
	castle.free()
	quit()

