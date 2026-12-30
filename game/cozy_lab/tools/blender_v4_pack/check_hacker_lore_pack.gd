extends SceneTree
## Verifies the six hacker-lore relics: loads, no lights, triangle budget, size, grounding,
## outward winding, usable materials and separate pivots on the pieces meant to float.
## godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_hacker_lore_pack.gd

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v4_pack/hacker_lore/"
const TRIS_MIN := 600
const TRIS_MAX := 4500
const SIZE_SLACK := 0.15

## Brief size as width, height, depth. Zero depth means the brief left it open.
const SPECS: Array[Dictionary] = [
	{"file": "hacker_floppy_monolith_v4.glb", "size": Vector3(2.4, 3.6, 0), "floats": ["Monolith_GlowShards"]},
	{"file": "hacker_data_shrine_v4.glb", "size": Vector3(2.2, 3.0, 0), "floats": ["Shrine_GlowPlatter", "Shrine_GlowCore"]},
	{"file": "hacker_glitch_crystal_v4.glb", "size": Vector3(1.9, 2.3, 0), "floats": ["Glitch_GlowSlices", "Glitch_GlowCubes", "Glitch_Matrix"]},
	{"file": "hacker_terminal_lectern_v4.glb", "size": Vector3(1.3, 1.8, 0), "floats": []},
	{"file": "hacker_ward_pylon_v4.glb", "size": Vector3(1.1, 3.4, 0), "floats": ["Pylon_GlowCrystal", "Pylon_GlowHaloLow", "Pylon_GlowHaloHigh"]},
	{"file": "hacker_relic_crate_v4.glb", "size": Vector3(1.3, 1.0, 0.9), "floats": ["Crate_Lid"]},
]

var _fails := 0
var _checks := 0


func _check(cond: bool, msg: String) -> void:
	_checks += 1
	if not cond:
		_fails += 1
	print("  %s %s" % ["ok  " if cond else "FAIL", msg])


func _place(node: Node3D, root: Node3D) -> Transform3D:
	var t := node.transform
	while node != root and node.get_parent() is Node3D:
		node = node.get_parent()
		t = node.transform * t
	return t


func _initialize() -> void:
	var total := 0
	for spec in SPECS:
		print(spec.file)
		var root := Glb.load_scene(DIR + spec.file)
		_check(root != null, "loads")
		if root == null:
			continue
		var lights := root.find_children("*", "Light3D", true, false).size() + int(root is Light3D)
		_check(lights == 0, "0 lights (found %d)" % lights)
		var meshes := root.find_children("*", "MeshInstance3D", true, false)
		if root is MeshInstance3D:
			meshes.append(root)
		var tris := 0
		var low := Vector3.INF
		var high := -Vector3.INF
		var finite := true
		var bare := 0
		var glowing := false
		var against := 0
		for m: MeshInstance3D in meshes:
			var t := _place(m, root)
			for s in m.mesh.get_surface_count():
				var a := m.mesh.surface_get_arrays(s)
				var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
				var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
				var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
				tris += (idx.size() if idx.size() > 0 else v.size()) / 3
				for p in v:
					finite = finite and p.is_finite()
					low = low.min(t * p)
					high = high.max(t * p)
				# Godot winds front faces clockwise; stored normals must agree.
				for i in range(0, idx.size(), 3):
					var face := (v[idx[i + 2]] - v[idx[i]]).cross(v[idx[i + 1]] - v[idx[i]])
					if face.length() > 1e-8 and face.dot(n[idx[i]] + n[idx[i + 1]] + n[idx[i + 2]]) < 0.0:
						against += 1
						if against <= 3:
							print("       against: %s surface %d near %s" % [m.name, s, (t * v[idx[i]]).snapped(Vector3.ONE * 0.01)])
				var mat := m.mesh.surface_get_material(s) as BaseMaterial3D
				if mat == null or mat.resource_name == "":
					bare += 1
				elif mat.emission_enabled and mat.emission_energy_multiplier > 1.0:
					glowing = true
		var size := high - low
		total += tris
		_check(tris >= TRIS_MIN and tris <= TRIS_MAX, "tris %d within %d..%d" % [tris, TRIS_MIN, TRIS_MAX])
		_check(finite and absf(low.y) <= 0.01, "grounded, min.y = %.4f" % low.y)
		for k in 3:
			if spec.size[k] > 0.0:
				_check(absf(size[k] - spec.size[k]) <= SIZE_SLACK, "%s %.2f m, brief %.2f" % ["xyz"[k], size[k], spec.size[k]])
		_check(against == 0, "winding agrees with normals (%d against)" % against)
		_check(bare == 0, "every surface has a named material")
		_check(glowing, "emissive seams survive import")
		for g: String in spec.floats:
			var hit := root.find_child(g, true, false) as Node3D
			_check(hit != null and hit.position.y > 0.3, "%s has its own pivot" % g)
		print("       AABB pos=%s size=%s nodes=%d" % [low.snapped(Vector3.ONE * 0.01), size.snapped(Vector3.ONE * 0.01), meshes.size()])
		root.free()
	print("TOTAL %d tris | %d checks | %d fails" % [total, _checks, _fails])
	print("ALL OK" if _fails == 0 else "FAILED")
	quit(0 if _fails == 0 else 1)
