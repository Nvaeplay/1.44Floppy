extends SceneTree
## Headless check of the seven compound and landmark GLBs:
##   godot --headless --path game --script res://province/tools/blender/check_compounds_kit.gd

const MODELS := "res://province/assets/models/"
const RAYS := 20000
const GLOWS: Array[String] = ["PM_AmberGlow", "PM_Crystal", "PM_CircuitGlow"]
const SOLIDS: Array[String] = ["PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_AmethystStone", "PM_DarkWood",
	"PM_PlankWood", "PM_BogFoliage", "PM_Iron", "PM_Gold", "PM_ObsidianTech"]

## file: triangle budget, bounds, allowed drift, mesh names and materials that must appear.
var kit := {
	"collegium_hall": {"tris": [1800, 3200], "lo": Vector3(-9, -0.6, -5), "hi": Vector3(9, 12.5, 5), "slack": 0.02,
		"meshes": ["CollegiumBody", "CollegiumGlow"], "needs": ["PM_CastleBrick", "PM_TrimStone", "PM_SlateRoof", "PM_AmberGlow"]},
	"aqueduct_bay": {"tris": [800, 1600], "lo": Vector3(-5, -1, -1.6), "hi": Vector3(5, 8, 1.6), "slack": 0.02,
		"meshes": ["AqueductBayBody"], "needs": ["PM_CastleBrick", "PM_TrimStone"]},
	"aqueduct_cistern": {"tris": [900, 1800], "lo": Vector3(-3.5, -0.6, -3.5), "hi": Vector3(3.5, 1.8, 3.5), "slack": 0.02,
		"meshes": ["CisternBody"], "needs": ["PM_TrimStone", "PM_Iron"]},
	"stilt_hut": {"tris": [1500, 2800], "lo": Vector3(-3, -2.2, -3), "hi": Vector3(3, 7.42, 3), "slack": 0.2,
		"meshes": ["HutBody", "HutGlow"], "needs": ["PM_SlateRoof", "PM_DarkWood", "PM_PlankWood", "PM_BogFoliage", "PM_AmberGlow"]},
	"boardwalk_span": {"tris": [400, 900], "lo": Vector3(-3, -2.5, -1.4), "hi": Vector3(3, 1.67, 1.4), "slack": 0.1,
		"meshes": ["BoardwalkBody", "BoardwalkGlow"], "needs": ["PM_PlankWood", "PM_BogFoliage", "PM_AmberGlow"]},
	"monolith_wreck": {"tris": [2000, 3800], "lo": Vector3(-13, -1.5, -5), "hi": Vector3(13, 10.5, 5), "slack": 0.5,
		"meshes": ["MonolithBody", "MonolithGlow"], "needs": ["PM_ObsidianTech", "PM_CircuitGlow"]},
	"astral_spire": {"tris": [1400, 2600], "lo": Vector3(-3.5, -0.8, -3.5), "hi": Vector3(3.5, 22, 3.5), "slack": 0.02,
		"meshes": ["SpireBody", "SpireGlow"], "needs": ["PM_AmethystStone", "PM_Iron", "PM_Gold", "PM_AmberGlow", "PM_Crystal"]},
}
var failures := 0


func _init() -> void:
	for file: String in kit:
		check_asset(file, kit[file])
	print("\nRESULT: ", "ALL CHECKS PASSED" if failures == 0 else "%d CHECKS FAILED" % failures)
	quit(0 if failures == 0 else 1)


func expect(ok: bool, text: String) -> void:
	print("  ", "ok    " if ok else "FAIL  ", text)
	if not ok:
		failures += 1


func check_asset(file: String, want: Dictionary) -> void:
	print("\n== ", file, ".glb ==")
	var path := ProjectSettings.globalize_path(MODELS + file + ".glb")
	var state := GLTFState.new()
	var doc := GLTFDocument.new()
	var error := doc.append_from_file(path, state)
	expect(error == OK, "loads (%s, %d bytes)" % [error_string(error), FileAccess.get_file_as_bytes(path).size()])
	if error != OK:
		return
	expect(state.json.get("images", []).is_empty(), "no embedded textures")
	var scene := doc.generate_scene(state)
	var found := {}
	collect(scene, Transform3D.IDENTITY, found)
	var names := found.keys()
	names.sort()
	expect(names == want.meshes, "meshes %s" % [names])

	var faces := PackedVector3Array()
	var used := {}
	var flipped := 0
	var crooked := 0
	var bare := 0
	var tints := {}
	for mesh_name: String in found:
		var mesh: Mesh = found[mesh_name].mesh
		var place: Transform3D = found[mesh_name].place
		var glowing := mesh_name.ends_with("Glow")
		for s in mesh.get_surface_count():
			var material := mesh.surface_get_material(s)
			var label := material.resource_name if material else "(none)"
			used[label] = true
			expect(label in (GLOWS if glowing else SOLIDS), "%s uses %s" % [mesh_name, label])
			if glowing:
				expect(material is BaseMaterial3D and material.emission_enabled, "%s is emissive" % label)
			var arrays := mesh.surface_get_arrays(s)
			var p: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var n: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var ids: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			if arrays[Mesh.ARRAY_TEX_UV] == null or arrays[Mesh.ARRAY_TEX_UV].size() != p.size():
				bare += 1
			if arrays[Mesh.ARRAY_COLOR] != null:
				for colour: Color in arrays[Mesh.ARRAY_COLOR]:
					tints[colour.to_html(false)] = true
			for normal in n:
				crooked += int(absf(normal.length() - 1.0) > 0.01)
			for i in range(0, ids.size(), 3):
				var a := p[ids[i]]
				# Godot's front faces wind clockwise.
				var out := (p[ids[i + 2]] - a).cross(p[ids[i + 1]] - a)
				flipped += int(out.dot(n[ids[i]]) <= 0.0)
				for k in 3:
					faces.append(place * p[ids[i + k]])
	for label: String in want.needs:
		expect(used.has(label), "has " + label)

	@warning_ignore("integer_division")
	var tris := faces.size() / 3
	expect(tris >= want.tris[0] and tris <= want.tris[1], "%d triangles (budget %d-%d)" % [tris, want.tris[0], want.tris[1]])
	var box := AABB(faces[0], Vector3.ZERO)
	for p in faces:
		box = box.expand(p)
	var off := (box.position - want.lo as Vector3).abs().max((box.end - want.hi as Vector3).abs())
	expect(maxf(off.x, maxf(off.y, off.z)) <= want.slack, "bounds %.3v to %.3v (within %.2f m)" % [box.position, box.end, want.slack])
	expect(flipped == 0, "%d triangles wound against their normal" % flipped)
	expect(crooked == 0, "%d normals off unit length" % crooked)
	expect(bare == 0, "%d surfaces without UVs" % bare)
	outward(faces, box)
	# Only the cistern carries vertex colour: white, the damp wall and the cobalt floor.
	expect(tints.size() == (3 if file == "aqueduct_cistern" else 0), "vertex tints %s" % [tints.keys()])
	features(file, faces)
	scene.free()


func collect(node: Node, place: Transform3D, found: Dictionary) -> void:
	if node is Node3D:
		place *= node.transform
	if node is ImporterMeshInstance3D:
		found[String(node.name)] = {"mesh": node.mesh.get_mesh(), "place": place}
	elif node is MeshInstance3D:
		found[String(node.name)] = {"mesh": node.mesh, "place": place}
	for child in node.get_children():
		collect(child, place, found)


## Rays from all round, above the horizon, should only ever meet front faces.
func outward(faces: PackedVector3Array, box: AABB) -> void:
	var solid := TriangleMesh.new()
	solid.create_from_faces(faces)
	var rng := RandomNumberGenerator.new()
	rng.seed = 1440
	var hits := 0
	var backs := 0
	for i in RAYS:
		var y := rng.randf_range(0.03, 0.98)
		var turn := rng.randf_range(0.0, TAU)
		var away := Vector3(cos(turn) * sqrt(1 - y * y), y, sin(turn) * sqrt(1 - y * y))
		var aim := box.position + box.size * Vector3(rng.randf(), rng.randf(), rng.randf())
		var hit := solid.intersect_ray(aim + away * 80.0, -away)
		if hit.is_empty():
			continue
		hits += 1
		var f: int = hit.face_index * 3
		var out := (faces[f + 2] - faces[f]).cross(faces[f + 1] - faces[f])
		backs += int(out.dot(away) < 0.0)
	var share := 100.0 * backs / maxi(hits, 1)
	expect(hits > 1000 and share < 0.5, "%d of %d rays met a back face (%.2f%%, limit 0.5%%)" % [backs, hits, share])


## Area in m2 of upward faces whose corners all lie within `slack` of a height.
func level_area(faces: PackedVector3Array, height: float, slack: float) -> float:
	var total := 0.0
	for i in range(0, faces.size(), 3):
		var cross := (faces[i + 2] - faces[i]).cross(faces[i + 1] - faces[i])
		if cross.y <= 0.0 or cross.normalized().y < 0.95:
			continue
		if absf(faces[i].y - height) <= slack and absf(faces[i + 1].y - height) <= slack and absf(faces[i + 2].y - height) <= slack:
			total += cross.length() / 2.0
	return total


## How many of the four quarters around the origin reach down to a height.
func feet(faces: PackedVector3Array, height: float) -> int:
	var quarters := {}
	for p in faces:
		if absf(p.y - height) < 0.02:
			quarters[Vector2(signf(p.x), signf(p.z))] = true
	return quarters.size()


## True when nothing lies between two points.
func open_path(faces: PackedVector3Array, from: Vector3, to: Vector3) -> bool:
	var solid := TriangleMesh.new()
	solid.create_from_faces(faces)
	return solid.intersect_segment(from, to).is_empty()


func features(file: String, faces: PackedVector3Array) -> void:
	match file:
		"aqueduct_bay":
			var ends := {-5.0: {}, 5.0: {}}
			for p in faces:
				for x: float in ends:
					if absf(p.x - x) < 0.001:
						ends[x][Vector2i(roundi(p.y * 1000), roundi(p.z * 1000))] = true
			var same: bool = ends[-5.0].size() == ends[5.0].size() and ends[-5.0].has_all(ends[5.0].keys())
			expect(same and ends[5.0].size() > 8, "both ends share one profile (%d and %d points)" % [ends[-5.0].size(), ends[5.0].size()])
			var clear := true
			for x: float in [-2.6, -1.3, 0.0, 1.3, 2.6]:
				clear = clear and open_path(faces, Vector3(x, 1.8, 6), Vector3(x, 1.8, -6))
			expect(clear, "arch is open 5.2 m wide at head height")
		"aqueduct_cistern":
			var floor_area := level_area(faces, 0.12, 0.005)
			expect(floor_area > 15.0, "basin floor at y=0.12: %.1f m2" % floor_area)
		"stilt_hut":
			var deck := level_area(faces, 1.6, 0.05)
			expect(deck > 28.0, "deck at y=1.6: %.1f m2 of 36" % deck)
			expect(feet(faces, -2.2) == 4, "pilings reach y=-2.2 in all four quarters")
		"boardwalk_span":
			var deck := level_area(faces, 0.0, 0.05)
			expect(deck > 14.0, "deck at y=0: %.1f m2 of 16.8" % deck)
			expect(feet(faces, -2.5) == 4, "pilings reach y=-2.5 in all four quarters")
