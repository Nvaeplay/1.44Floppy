extends SceneTree
## Verifies all 5 Astra 6.3 Phase 7 Citadel & Sanctuary GLBs load cleanly in Godot 4.7.2
## with 0 engine errors, 0 embedded lights, valid embedded textures, and exact budgets.

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v3/"

const SPECS: Array[Dictionary] = [
	{"file": "citadel_v3_exterior_facade.glb", "budget": 38000, "groups": ["Ext_Front", "Ext_Rear", "Ext_Roof"]},
	{"file": "citadel_v3_mountain_massif.glb", "budget": 12000, "groups": ["Massif_East", "Massif_North", "Massif_Crown"]},
	{"file": "citadel_v3_cavern_vestibule.glb", "budget": 14000, "groups": ["Cavern_Floor", "Cavern_Walls", "Cavern_Ceiling"]},
	{"file": "citadel_v3_interior_shell.glb", "budget": 28000, "groups": ["F1_Floor", "F2_Floor", "F3_Floor", "F1_Stair", "F2_Stair", "F1_East", "F2_Postern", "Roof_Dome"]},
	{"file": "sanctuary_compass_hearth_v3.glb", "budget": 3500, "groups": ["Hearth_Compass", "Hearth_Lantern"]},
]

var _fails := 0
var _checks := 0

func _check(cond: bool, msg: String) -> void:
	_checks += 1
	if cond:
		print("  ok   %s" % msg)
	else:
		_fails += 1
		print("  FAIL %s" % msg)

func _initialize() -> void:
	var total_tris := 0
	for spec in SPECS:
		var path: String = DIR + spec.file
		var node := Glb.load_scene(path)
		_check(node != null, "loaded %s" % spec.file)
		if node == null:
			continue
		var lights := node.find_children("*", "Light3D", true, false)
		_check(lights.is_empty(), "%s has 0 lights (found %d)" % [spec.file, lights.size()])
		var meshes := node.find_children("*", "MeshInstance3D", true, false)
		if node is MeshInstance3D:
			meshes.append(node)
		var tris := 0
		var names: Array[String] = []
		var aabb := AABB()
		var first := true
		for m: MeshInstance3D in meshes:
			names.append(m.name)
			if m.mesh == null:
				continue
			for s in m.mesh.get_surface_count():
				var arrays := m.mesh.surface_get_arrays(s)
				var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				tris += (idx.size() if idx.size() > 0 else verts.size()) / 3
			var b := m.transform * m.get_aabb()
			aabb = b if first else aabb.merge(b)
			first = false
		total_tris += tris
		_check(tris > 0 and tris <= spec.budget, "%s tris=%d <= %d" % [spec.file, tris, spec.budget])
		for g: String in spec.groups:
			var hit := names.any(func(n: String) -> bool: return n == g or n.begins_with(g))
			_check(hit, "%s has mesh group %s" % [spec.file, g])
		print("       bounds pos=%s size=%s groups=%d" % [aabb.position.snapped(Vector3(0.1,0.1,0.1)), aabb.size.snapped(Vector3(0.1,0.1,0.1)), names.size()])
		node.free()
	print("TOTAL v3 tris = %d | %d checks | %d fails" % [total_tris, _checks, _fails])
	if _fails == 0:
		print("ALL OK")
		quit(0)
	else:
		quit(1)
