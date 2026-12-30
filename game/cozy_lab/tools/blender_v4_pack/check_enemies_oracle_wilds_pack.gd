extends SceneTree
## Verifies the six oracle, undead and wild enemies (sheet 33): loads, no lights or cameras,
## triangle budget, height or length against the brief, grounding, winding, materials, glow, pivots.
## godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_enemies_oracle_wilds_pack.gd

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v4_pack/enemies_oracle_wilds/"
const TRIS_MIN := 900
const TRIS_MAX := 5500

## Brief size as x, y, z in metres. Zero means the brief left it open.
const SPECS: Array[Dictionary] = [
	{"file": "enemy_oracle_inquisitor_v4.glb", "size": Vector3(0, 2.10, 0), "pivots": ["Head", "ArmL", "ArmR", "Glaive", "Sigil"]},
	{"file": "enemy_library_sentinel_v4.glb", "size": Vector3(0, 2.05, 0), "pivots": ["Head", "Core", "AstrolabeOuter", "AstrolabeMid", "AstrolabeInner", "ArmL", "ArmR"]},
	{"file": "enemy_briar_treant_v4.glb", "size": Vector3(0, 2.55, 0), "pivots": ["Trunk", "ArmL", "ArmR", "BrambleCrown"]},
	{"file": "enemy_fen_stalker_v4.glb", "size": Vector3(0, 2.25, 0), "pivots": ["Head", "ArmL", "ArmR", "LegL", "LegR", "LureLantern"]},
	{"file": "enemy_moonfall_lich_v4.glb", "size": Vector3(0, 2.10, 0), "pivots": ["Skull", "Crown", "ArmL", "ArmR", "Phylactery"]},
	{"file": "enemy_crystal_basilisk_v4.glb", "size": Vector3(0, 1.05, 2.35), "pivots": ["Head", "FrontL", "FrontR", "HindL", "HindR", "CrystalSpines"]},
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
		var cams := root.find_children("*", "Camera3D", true, false).size()
		_check(lights == 0 and cams == 0, "0 lights, 0 cameras (found %d, %d)" % [lights, cams])
		var tris := 0
		var low := Vector3.INF
		var high := -Vector3.INF
		var finite := true
		var against := 0
		var bare := 0
		var glowing := false
		var meshes := root.find_children("*", "MeshInstance3D", true, false)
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
					if face.length() > 1e-7 and face.dot(n[idx[i]] + n[idx[i + 1]] + n[idx[i + 2]]) < 0.0:
						against += 1
				var mat := m.mesh.surface_get_material(s) as BaseMaterial3D
				if mat == null or mat.resource_name == "":
					bare += 1
				elif mat.emission_enabled and mat.emission_energy_multiplier > 1.0:
					glowing = true
		var size := high - low
		total += tris
		_check(tris >= TRIS_MIN and tris <= TRIS_MAX, "tris %d within %d..%d" % [tris, TRIS_MIN, TRIS_MAX])
		_check(finite and absf(low.y) <= 0.005, "grounded, min.y = %.4f" % low.y)
		for k in 3:
			if spec.size[k] > 0.0:
				_check(absf(size[k] - spec.size[k]) <= 0.08, "%s %.2f m, brief %.2f" % ["xyz"[k], size[k], spec.size[k]])
		_check(against == 0, "winding agrees with normals (%d against)" % against)
		_check(bare == 0, "every surface has a named material")
		_check(glowing, "emissive parts survive import")
		var missing: Array[String] = []
		for g: String in spec.pivots:
			var hit := root.find_child(g, true, false) as Node3D
			if hit == null or hit.position.y < 0.2:
				missing.append(g)
		_check(missing.is_empty(), "%d animation pivots %s" % [spec.pivots.size(), "" if missing.is_empty() else "missing: " + str(missing)])
		print("       AABB pos=%s size=%s nodes=%d" % [low.snapped(Vector3.ONE * 0.01), size.snapped(Vector3.ONE * 0.01), meshes.size()])
		root.free()
	print("TOTAL %d tris | %d checks | %d fails" % [total, _checks, _fails])
	print("ALL OK" if _fails == 0 else "FAILED")
	quit(0 if _fails == 0 else 1)
