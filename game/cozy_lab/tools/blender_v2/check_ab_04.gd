extends SceneTree
## Raw GLB check. No editor import, scene changes, or rendering.
const BASE := "res://cozy_lab/assets/models_v2/"
const CASES := [
	["forage_mushroom", 800, 1400, Vector3(.75,.65,.642455), ["CapGlow","Mycelium","VelvetCaps"]],
	["forage_herb_flower", 700, 1300, Vector3(.70,.60,.669855), ["PetalGlow","Rosette","Stalks"]],
	["forage_berry_bush", 900, 1500, Vector3(1,.85,1.062128), ["BerryGlow","Bramble"]],
	["crystal_formation", 900, 1600, Vector3(1.30,1.80,1.255043), ["CrystalShards","StoneBase"]],
	["goblin_burrow", 1600, 2800, Vector3(2.2,1.35,1.8), ["StashGlow","Hollow","Lintel","LootCrate"]],
	["backpack", 1200, 2200, Vector3(.44,.52,.28), ["VialGlow","Bag","Kit"]]
]
var errors := 0

func expect(ok: bool, what: String) -> void:
	if not ok:
		errors += 1
		push_error(what)

func _init() -> void:
	if "--reference" in OS.get_cmdline_user_args():
		reference()
	else:
		for spec in CASES:
			verify(spec)
		print("A4 verification: ", errors, " errors")
	quit(int(errors != 0))

func verify(spec: Array) -> void:
	var id: String = spec[0]
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var path := BASE + id + "_v2.glb"
	var code := doc.append_from_file(path, state)
	expect(code == OK, path + " read")
	if code != OK: return
	var source := state.json
	expect(source.get("images", []).size() == 2, id + " image count")
	for image in source.get("images", []):
		expect(image.has("bufferView") and not image.has("uri"), id + " embedded texture")
	for buffer in source.get("buffers", []):
		expect(not buffer.has("uri"), id + " embedded buffer")
	var scene := doc.generate_scene(state)
	expect(scene != null, id + " scene")
	if scene == null: return
	var names := []
	var count := 0
	var lights := 0
	var low := Vector3.INF
	var high := -Vector3.INF
	var nodes := [scene]
	while nodes.size():
		var node: Node = nodes.pop_back()
		nodes.append_array(node.get_children())
		if node is Light3D: lights += 1
		if node is Node3D:
			expect(node.transform.is_equal_approx(Transform3D.IDENTITY), id + " baked transforms")
		if not node is MeshInstance3D: continue
		var mesh: Mesh = node.mesh
		names.append(String(node.name))
		for s in mesh.get_surface_count():
			var arrays := mesh.surface_get_arrays(s)
			var pos: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			for p in pos:
				low = low.min(p)
				high = high.max(p)
			var indices = arrays[Mesh.ARRAY_INDEX]
			count += int((indices.size() if indices != null else pos.size()) / 3.0)
			var m := mesh.surface_get_material(s) as StandardMaterial3D
			expect(m != null, id + " PBR")
			if m == null: continue
			for tex in [m.albedo_texture, m.roughness_texture, m.metallic_texture]:
				expect(tex != null and tex.get_size() == Vector2(512,512), id + " maps")
			if String(node.name) == spec[4][0]:
				expect(m.emission_enabled, id + " glow")
	var size := high - low
	var wanted: Vector3 = spec[3]
	expect(count >= spec[1] and count <= spec[2], id + " budget")
	expect(lights == 0, id + " lights")
	for key in spec[4]:
		expect(key in names, id + " missing " + key)
	for axis in 3:
		expect(absf(size[axis]-wanted[axis]) < .00001, id + " size")
	expect(absf(low.x + high.x) < .00001, id + " center X")
	if id == "backpack":
		expect(absf(high.z) < .00001 and absf(low.y + high.y) < .00001, id + " contact")
	else:
		expect(absf(low.y) < .00001 and absf(low.z + high.z) < .00001, id + " ground")
	print(id," | ",count," tris | ",low," .. ",high," | ",size," | ",names," | ",lights," lights")
	scene.free()

# Pipe authored A triangles and palette slots directly to Blender without asset copies.
func reference() -> void:
	var forage = load("res://cozy_lab/scripts/cozy_foraging.gd")
	var crystals = load("res://cozy_lab/scripts/cozy_crystals.gd")
	var player = load("res://cozy_lab/scripts/cozy_player.gd")
	var result := []
	for key in ["twilight_cap","starbloom_lily","duskberry_cluster"]:
		result.append(triangles(forage._shapes(key), forage.INKS))
	result.append(triangles([crystals._formation("footing",false),crystals._formation("miststone",false)], []))
	result.append([])
	result.append(triangles(player.Backpack._sew(2), player.Backpack.INKS, true))
	print("REF04",JSON.stringify(result))

func triangles(meshes: Array, palette: Array, pack := false) -> Array:
	var faces := []
	for j in meshes.size():
		var mesh: Mesh = meshes[j]
		if mesh == null: continue
		var data := mesh.surface_get_arrays(0)
		var p: PackedVector3Array = data[Mesh.ARRAY_VERTEX]
		var u: PackedVector2Array = data[Mesh.ARRAY_TEX_UV]
		for i in range(0,p.size(),3):
			var color := "8cd8ff" if j else "524055"
			if not palette.is_empty(): color = palette[int(u[i].x * palette.size())].to_html(false)
			if pack and j == 2: color = "24c8ff"
			var f := [color,j == 2 or (palette.is_empty() and j == 1)]
			for k in [0,2,1]:
				var v := p[i+k]
				f.append([v.x,-v.z,v.y])
			faces.append(f)
	return faces
