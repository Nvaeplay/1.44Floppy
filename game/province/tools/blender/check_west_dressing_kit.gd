extends SceneTree
## Run headlessly without editor imports. Inspect raw surfaces before checking the
## actual runtime material swap, mesh cache, reveal registration and shadow flags.

const ProvinceMaterials = preload("res://province/scripts/province_materials.gd")
const MODELS := "res://province/assets/models/"
const REPORT := "res://province/tools/blender/west_dressing_report.txt"
const KIT := {
	fern_clump = [250,600,1.4,1.29,-0.08,0.68, {FernClump=["PM_JungleFoliage"]}],
	bog_reeds = [280,650,1.25,1.16,-0.15,1.4, {BogReeds=["PM_BogFoliage","PM_DarkWood"]}],
	shroom_cluster = [300,700,0.85,0.704,-0.08,0.6, {
		ShroomBody=["PM_AmethystStone","PM_DarkWood"], ShroomGlow=["PM_Crystal"]}],
	gnarled_root = [400,900,2.8,1.3,-0.2,0.8, {GnarledRoot=["PM_BogFoliage","PM_DarkWood"]}],
	ruin_wall = [500,1150,4.0,1.1,-0.35,2.7, {RuinWall=["PM_AmethystStone","PM_BogFoliage","PM_TrimStone"]}],
	outpost_shack = [1400,2500,4.6,3.8,-0.5,4.8, {
		ShackBody=["PM_AmethystStone","PM_DarkWood","PM_Iron","PM_PlankWood","PM_SlateRoof"],
		ShackGlow=["PM_AmberGlow"]}],
	timber_fence = [260,600,3.2,0.55,-0.25,1.18, {TimberFence=["PM_DarkWood","PM_Iron","PM_PlankWood"]}],
	roadside_shrine = [600,1250,1.35,1.35,-0.35,2.65, {
		ShrineBody=["PM_AmethystStone","PM_Iron","PM_SlateRoof","PM_TrimStone"], ShrineGlow=["PM_AmberGlow"]}],
	loot_chest = [550,1150,1.05,0.72,-0.05,0.76, {
		ChestBody=["PM_BogFoliage","PM_DarkWood","PM_Gold","PM_Iron"], ChestGlow=["PM_AmberGlow","PM_Crystal"]}]
}

var failed := 0
var lines := PackedStringArray()


func log_line(line: String) -> void:
	lines.append(line)
	print(line)


func expect(condition: bool, label: String) -> void:
	if not condition:
		failed += 1
		log_line("  FAIL " + label)


func _init() -> void:
	log_line("Godot %s | direct GLTF + ProvinceMaterials.load_glb_with_materials" % Engine.get_version_info().string)
	log_line("Checks: texture-free, exact nodes and shared PM materials, reveal, shadows, triangle budgets,")
	log_line("centred bounds (0.5 mm tolerance), UV density, unit normals, closed shells and positive signed volumes.")
	for piece: String in KIT:
		check_piece(piece, KIT[piece])
	log_line("RESULT: " + ("ALL CHECKS PASSED" if failed == 0 else "%d FAILED" % failed))
	var previous := FileAccess.get_file_as_string(REPORT) if FileAccess.file_exists(REPORT) else ""
	var report := FileAccess.open(REPORT, FileAccess.WRITE)
	report.store_string(previous.split("Godot ")[0] + "\n".join(lines) + "\n")
	report.close()
	quit(0 if failed == 0 else 1)


func check_piece(piece: String, spec: Array) -> void:
	var before := failed
	var path := MODELS + piece + ".glb"
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var err := document.append_from_file(ProjectSettings.globalize_path(path), state)
	expect(err == OK, piece + " " + error_string(err))
	if err != OK:
		return
	var raw := document.generate_scene(state) as Node3D
	var reveal: Array[ShaderMaterial] = []
	var painted := ProvinceMaterials.load_glb_with_materials(path, reveal)
	expect(raw != null and painted != null, piece + " loads both ways")
	if raw == null or painted == null:
		if raw:
			raw.free()
		if painted:
			painted.free()
		return
	expect(state.images.is_empty() and state.textures.is_empty() and
		state.json.get("images", []).is_empty() and state.json.get("textures", []).is_empty(), piece + " texture-free")
	var expected: Dictionary = spec[6]
	var nodes := ProvinceMaterials._meshes_in(raw)
	var dressed := {}
	for instance in ProvinceMaterials._meshes_in(painted):
		dressed[String(instance.name)] = instance
	expect(nodes.size() == expected.size() and dressed.size() == expected.size(), piece + " mesh count")
	var minimum := Vector3.INF
	var maximum := -Vector3.INF
	var triangles := 0
	var details := PackedStringArray()
	for node: MeshInstance3D in nodes:
		var title := String(node.name)
		expect(expected.has(title) and dressed.has(title), piece + " node " + title)
		if not expected.has(title) or not dressed.has(title):
			continue
		var live: MeshInstance3D = dressed[title]
		expect((live.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF) == title.ends_with("Glow"), title + " shadow")
		var names := []
		var at := node.transform
		var parent := node.get_parent()
		while parent is Node3D:
			at = parent.transform * at
			parent = parent.get_parent()
		expect(at.is_equal_approx(Transform3D.IDENTITY), title + " baked transforms")
		for s in node.mesh.get_surface_count():
			var label := node.mesh.surface_get_material(s).resource_name
			names.append(label)
			var mat := ProvinceMaterials.get_material(label)
			expect(mat != null and live.get_active_material(s) == mat and reveal.has(mat), title + " shared " + label)
			var arrays := node.mesh.surface_get_arrays(s)
			var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			for p in points:
				minimum = minimum.min(at*p)
				maximum = maximum.max(at*p)
			triangles += verify_surface(title + "/" + label, arrays)
		names.sort()
		expect(names == expected[title], "%s contract %s" % [title, names])
		details.append("%s [%s]" % [title, ", ".join(names)])
	expect(triangles >= spec[0] and triangles <= spec[1], piece + " triangle budget")
	var lo := Vector3(-spec[2]/2.0,spec[4],-spec[3]/2.0)
	var hi := Vector3(spec[2]/2.0,spec[5],spec[3]/2.0)
	expect(minimum.distance_to(lo) < 0.0005 and maximum.distance_to(hi) < 0.0005, piece + " bounds")
	log_line("%s %s.glb | %d tris | %s to %s m | %s" % [
		"PASS" if failed == before else "FAIL",piece,triangles,minimum,maximum,", ".join(details)])
	raw.free()
	painted.free()


func verify_surface(label: String, arrays: Array) -> int:
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array(range(points.size()))
	expect(points.size() == normals.size() and uv.size() == points.size(), label + " UVs and normals")
	if points.size() != normals.size() or uv.size() != points.size():
		return 0
	var adjacency := {}
	var volumes := {}
	var edges := {}
	var bad := 0
	var uv_errors := 0
	for i in range(0,ids.size(),3):
		var a := points[ids[i]]
		var b := points[ids[i+1]]
		var c := points[ids[i+2]]
		# Godot winds clockwise. Weld UV and hard-normal splits by exact position.
		var face := (c-a).cross(b-a)
		var tex_area := absf((uv[ids[i+1]]-uv[ids[i]]).cross(uv[ids[i+2]]-uv[ids[i]]))
		var density := sqrt(tex_area/maxf(face.length(),1e-15))
		if not is_finite(density) or density < 0.4 or density > 1.0:
			uv_errors += 1
		for k in 3:
			var p := points[ids[i+k]]
			var q := points[ids[i+(k+1)%3]]
			var n := normals[ids[i+k]]
			if not p.is_finite() or not n.is_finite() or absf(n.length()-1) > 0.002 or face.dot(n) <= 0:
				bad += 1
			if not adjacency.has(p):
				adjacency[p] = []
				volumes[p] = 0.0
			adjacency[p].append(q)
			var edge := [p,q] if p < q else [q,p]
			edges[edge] = edges.get(edge,0) + (1 if p < q else -1)
		volumes[a] += a.dot(face)
	expect(bad == 0, "%s invalid normals or winding: %d" % [label,bad])
	expect(uv_errors == 0, "%s invalid UV density: %d triangles" % [label,uv_errors])
	expect(edges.values().all(func(balance): return balance == 0), label + " closed oriented edges")
	var seen := {}
	for start: Vector3 in adjacency:
		if seen.has(start):
			continue
		var stack := [start]
		var volume := 0.0
		while not stack.is_empty():
			var vertex: Vector3 = stack.pop_back()
			if seen.has(vertex):
				continue
			seen[vertex] = true
			volume += volumes[vertex]
			stack.append_array(adjacency[vertex])
		expect(volume > 0, "%s inward shell at %s" % [label,start])
	return ids.size() / 3

