extends SceneTree
## Verifies the six Phase 7 wizard tower GLBs: they load, carry no lights, stay inside the
## triangle budget, stand on y = 0 at their briefed size, and keep their textures.
##   godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_wizard_tower_pack.gd

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v4_pack/wizard_tower/"
const MIN_TRIS := 700
const MAX_TRIS := 4200
const GROUND_EPS := 0.01
## Metres an asset may differ from its briefed dimension (finials, open doors and flames overhang).
const SIZE_EPS := 0.15

## Briefed dimensions; 0 = not specified.
const SPECS: Array[Dictionary] = [
	{"file": "tower_enchanting_anvil_v4.glb", "size": Vector3(1.4, 1.4, 0.0)},
	{"file": "tower_spiral_stair_mod_v4.glb", "size": Vector3(2.4, 3.2, 0.0)},
	{"file": "tower_stained_glass_arch_v4.glb", "size": Vector3(1.9, 3.6, 0.0)},
	{"file": "tower_alchemy_hearth_v4.glb", "size": Vector3(2.0, 2.2, 0.0)},
	{"file": "tower_outfit_wardrobe_v4.glb", "size": Vector3(1.8, 2.4, 0.0)},
	{"file": "tower_familiar_corner_v4.glb", "size": Vector3(1.4, 1.6, 0.0)},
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
	var total := 0
	for spec in SPECS:
		var file: String = spec.file
		var node := Glb.load_scene(DIR + file)
		_check(node != null, "loaded %s" % file)
		if node == null:
			continue
		var lights := node.find_children("*", "Light3D", true, false).size()
		_check(lights == 0, "%s has 0 lights (found %d)" % [file, lights])
		var meshes := node.find_children("*", "MeshInstance3D", true, false)
		if node is MeshInstance3D:
			meshes.append(node)
		var tris := 0
		var textured := 0
		var unnamed := 0
		var low := Vector3.INF
		var high := -Vector3.INF
		for m: MeshInstance3D in meshes:
			var xf := m.transform
			var parent := m.get_parent()
			while parent is Node3D:
				xf = (parent as Node3D).transform * xf
				parent = parent.get_parent()
			for s in m.mesh.get_surface_count():
				var arrays := m.mesh.surface_get_arrays(s)
				var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var idx: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				tris += (idx.size() if idx.size() > 0 else verts.size()) / 3
				for v in verts:
					low = low.min(xf * v)
					high = high.max(xf * v)
				var mat := m.mesh.surface_get_material(s) as BaseMaterial3D
				if mat == null or mat.resource_name == "":
					unnamed += 1
				elif mat.albedo_texture != null and mat.normal_texture != null:
					textured += 1
		var size := high - low
		_check(tris >= MIN_TRIS and tris <= MAX_TRIS, "%s tris=%d in %d..%d" % [file, tris, MIN_TRIS, MAX_TRIS])
		_check(absf(low.y) <= GROUND_EPS, "%s grounded min.y=%.4f" % [file, low.y])
		_check(unnamed == 0 and textured > 0, "%s materials named, %d textured with relief" % [file, textured])
		var want: Vector3 = spec.size
		var fits := true
		for a in 3:
			fits = fits and (want[a] == 0.0 or absf(size[a] - want[a]) <= SIZE_EPS)
		_check(fits, "%s size %.2f x %.2f x %.2f m" % [file, size.x, size.y, size.z])
		total += tris
		node.free()
	print("TOTAL wizard_tower tris = %d | %d checks | %d fails" % [total, _checks, _fails])
	print("ALL OK" if _fails == 0 else "FAILED")
	quit(0 if _fails == 0 else 1)
