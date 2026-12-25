extends SceneTree
## Loads bridge.glb and pedestal_lantern.glb as Godot sees them and holds them to the
## brief. The deck and piers are measured against the live island_layout.gd.

const Layout := preload("res://diorama/scripts/island_layout.gd")
const MODELS := "res://diorama/assets/models/"
const BODY_MATS := ["Mat_BridgeBrick", "Mat_BridgeTrim", "Mat_Slate"]
const GLOW_MATS := ["Mat_Iron", "Mat_LanternPane"]
const PIERS := [Vector2(-3.55, -1.185), Vector2(-1.25, -1.185), Vector2(1.25, -1.185),
	Vector2(-2.95, 1.185), Vector2(2.95, 1.185)]
const NEAREST := [BaseMaterial3D.TEXTURE_FILTER_NEAREST, BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS]

var failures := 0


func expect(ok: bool, what: String) -> void:
	print("  %s  %s" % ["PASS" if ok else "FAIL", what])
	if not ok:
		failures += 1


## Everything about one GLB: mesh name -> { material name -> triangle corners }.
func load_model(file: String, body: String, glow: String, body_mats: Array, budget: Vector2i) -> Dictionary:
	print("\n== %s ==" % file)
	var path := ProjectSettings.globalize_path(MODELS + file)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(path, state)
	expect(err == OK, "loads: %s, %d bytes" % [error_string(err), FileAccess.get_file_as_bytes(path).size()])
	if err != OK:
		return {}
	var scene := doc.generate_scene(state)
	var found := {}
	var total := 0
	var flipped := 0
	for mi: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		var at := Transform3D.IDENTITY
		var node: Node = mi
		while node is Node3D:
			at = (node as Node3D).transform * at
			node = node.get_parent()
		var surfaces := {}
		for s in mi.mesh.get_surface_count():
			var arrays := mi.mesh.surface_get_arrays(s)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var corners := PackedVector3Array()
			for i in arrays[Mesh.ARRAY_INDEX]:
				corners.append(at * points[i])
			var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			for i in range(0, index.size(), 3):
				# Godot's front faces run clockwise, so this points out of the front.
				var front := (corners[i + 2] - corners[i]).cross(corners[i + 1] - corners[i])
				if front.dot(at.basis * normals[index[i]]) <= 0.0:
					flipped += 1
			total += index.size() / 3
			var mat := mi.mesh.surface_get_material(s) as BaseMaterial3D
			surfaces[mat.resource_name] = corners
			check_material(mat)
		found[String(mi.name)] = surfaces
		print("  %s: %s" % [mi.name, surfaces.keys()])
	scene.free()
	expect(found.size() == 2 and found.has(body) and found.has(glow), "separate meshes %s" % [found.keys()])
	expect(same_names(found.get(body, {}).keys(), body_mats), "%s materials" % body)
	expect(same_names(found.get(glow, {}).keys(), GLOW_MATS), "%s materials" % glow)
	expect(total >= budget.x and total <= budget.y, "%d triangles, budget %d..%d" % [total, budget.x, budget.y])
	expect(flipped == 0, "%d triangles wound against their normals" % flipped)
	return found


func same_names(a: Array, b: Array) -> bool:
	a.sort()
	b = b.duplicate()
	b.sort()
	return a == b


func check_material(mat: BaseMaterial3D) -> void:
	if mat.resource_name == "Mat_Iron":
		expect(mat.albedo_texture == null and mat.albedo_color.to_html(false) == "1e103b",
				"Mat_Iron is plain #%s" % mat.albedo_color.to_html(false))
		return
	var tex := mat.albedo_texture
	var glows := mat.resource_name != "Mat_LanternPane" or (mat.emission_enabled and mat.emission_texture != null)
	expect(tex != null and mat.texture_filter in NEAREST and glows, "%s nearest filter, %s texture%s" % [mat.resource_name,
			tex.get_size() if tex else "no", ", emissive" if mat.emission_enabled else ""])


func all_points(model: Dictionary) -> PackedVector3Array:
	var out := PackedVector3Array()
	for surfaces: Dictionary in model.values():
		for corners: PackedVector3Array in surfaces.values():
			out.append_array(corners)
	return out


## Height of the first triangle met on the way down at (x, z), or -INF.
func drop(corners: PackedVector3Array, x: float, z: float) -> float:
	var best := -INF
	for i in range(0, corners.size(), 3):
		var hit = Geometry3D.ray_intersects_triangle(Vector3(x, 9, z), Vector3.DOWN, corners[i], corners[i + 1], corners[i + 2])
		if hit != null:
			best = maxf(best, hit.y)
	return best


func check_bridge() -> void:
	var model := load_model("bridge.glb", "BridgeBody", "BridgeLanternGlow", BODY_MATS + ["Mat_Cobble"], Vector2i(3000, 5500))
	if failures > 0:
		return
	var widest := 0.0
	for p in all_points(model):
		widest = maxf(widest, absf(p.z))
	expect(widest <= 1.38, "max |z| %.4f <= 1.38" % widest)

	var body: Dictionary = model["BridgeBody"]
	var worst := 0.0
	var missed := 0
	for i in 81:
		for j in 9:
			# Nudged off the grid, so no ray runs exactly down an edge.
			var u := lerpf(Layout.BRIDGE_U0 + 1e-4, Layout.BRIDGE_U1 - 1e-4, i / 80.0)
			var y := drop(body["Mat_Cobble"], u, lerpf(-1.0499, 1.0497, j / 8.0))
			if y == -INF:
				missed += 1
			else:
				worst = maxf(worst, absf(y - Layout.bridge_height(u)))
	expect(missed == 0 and worst <= 0.01, "max deck height error %.6f m over 729 rays, %d missed" % [worst, missed])

	var bump := 0.0
	var everything := all_points(model)
	for i in 41:
		for j in 5:
			var u := lerpf(Layout.BRIDGE_U0 + 1e-4, Layout.BRIDGE_U1 - 1e-4, i / 40.0)
			bump = maxf(bump, drop(everything, u, lerpf(-0.8499, 0.8497, j / 4.0)) - Layout.bridge_height(u))
	expect(bump <= 0.01, "walkway |z| <= 0.85 is clear, highest bump %.6f m" % bump)

	# Glass gathered by nearest pier: any stray pane would drag a centre off its mark.
	var boxes := {}
	for p: Vector3 in model["BridgeLanternGlow"]["Mat_LanternPane"]:
		var near := 0
		for k in PIERS.size():
			if Vector2(p.x, p.z).distance_to(PIERS[k]) < Vector2(p.x, p.z).distance_to(PIERS[near]):
				near = k
		boxes[near] = boxes[near].expand(p) if boxes.has(near) else AABB(p, Vector3.ZERO)
	var up := 0
	var down := 0
	var off := 0.0
	for k in boxes:
		var c: Vector3 = boxes[k].get_center()
		off = maxf(off, maxf(Vector2(c.x, c.z).distance_to(PIERS[k]), boxes[k].size.x - 0.3))
		up += int(c.z < -1.0)
		down += int(c.z > 1.0)
		var placed := Basis(Vector3.UP, PI * 0.25) * c
		off = maxf(off, placed.distance_to(Layout.from_uv(c.x, c.z, c.y)))
		print("  lantern %d: x %+.4f  y %.4f  z %+.4f   on the island %s" % [k + 1, c.x, c.y, c.z, placed])
	expect(up == 3 and down == 2, "%d lanterns upstream (z < -1), %d downstream (z > 1)" % [up, down])
	expect(off < 0.001, "lanterns on their marks, and a 45 degree turn agrees with from_uv (%.6f m)" % off)


func check_pedestal() -> void:
	var before := failures
	var model := load_model("pedestal_lantern.glb", "PedestalBody", "PedestalLanternGlow", BODY_MATS, Vector2i(1000, 2000))
	if failures > before:
		return
	var radius := 0.0
	var low := INF
	var high := -INF
	for p in all_points(model):
		radius = maxf(radius, Vector2(p.x, p.z).length())
		low = minf(low, p.y)
		high = maxf(high, p.y)
	expect(low <= -0.10, "min y %.4f <= -0.10 (top at %.4f)" % [low, high])
	expect(radius <= 0.78, "horizontal radius %.4f <= 0.78" % radius)
	var glass: PackedVector3Array = model["PedestalLanternGlow"]["Mat_LanternPane"]
	var box := AABB(glass[0], Vector3.ZERO)
	for p in glass:
		box = box.expand(p)
	var flame := box.get_center()
	expect(flame.y >= 1.20 and flame.y <= 1.40, "glass centre y %.4f in 1.20..1.40" % flame.y)


func _initialize() -> void:
	print("Godot ", Engine.get_version_info().string)
	check_bridge()
	check_pedestal()
	print("\nRESULT: ", "ALL CHECKS PASSED" if failures == 0 else "%d CHECKS FAILED" % failures)
	quit(0 if failures == 0 else 1)
