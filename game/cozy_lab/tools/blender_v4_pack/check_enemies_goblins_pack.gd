extends SceneTree
## Verifies the six Goblin Hollow enemies: loads, no lights, triangle budget, brief size,
## grounding, outward winding, painted materials, live eyes and separate pivots for props.
## godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_enemies_goblins_pack.gd

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v4_pack/enemies_goblins/"
const TRIS_MIN := 900
const TRIS_MAX := 5200

## Brief height and length. Zero length means the brief left it open.
const SPECS: Array[Dictionary] = [
	{"file": "enemy_goblin_shaman_v4.glb", "h": 1.38, "l": 0.0, "parts": ["Shaman_Headdress", "Shaman_Staff", "Shaman_Cloak"]},
	{"file": "enemy_goblin_bomber_v4.glb", "h": 1.18, "l": 0.0, "parts": ["Bomber_FuseOrb", "Bomber_Bandolier", "Bomber_Head"]},
	{"file": "enemy_goblin_brute_v4.glb", "h": 1.72, "l": 0.0, "parts": ["Brute_Cauldron", "Brute_BarrelPad", "Brute_Club"]},
	{"file": "enemy_goblin_trapper_v4.glb", "h": 1.15, "l": 0.0, "parts": ["Trapper_Snare", "Trapper_Decoy", "Trapper_Dagger"]},
	{"file": "enemy_goblin_king_v4.glb", "h": 1.78, "l": 0.0, "parts": ["King_Crown", "King_Cape", "King_Sceptre"]},
	{"file": "enemy_goblin_rat_rider_v4.glb", "h": 1.55, "l": 1.85, "parts": ["Rider_Saddle", "Rider_Lance", "Rider_Lantern"]},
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
		var flat := 0
		var against := 0
		var bare := 0
		var glowing := false
		for m: MeshInstance3D in meshes:
			var t := _place(m, root)
			for s in m.mesh.get_surface_count():
				var a := m.mesh.surface_get_arrays(s)
				var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
				var n: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
				var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
				tris += idx.size() / 3
				for p in v:
					finite = finite and p.is_finite()
					low = low.min(t * p)
					high = high.max(t * p)
				# Godot winds front faces clockwise; stored normals must agree.
				for i in range(0, idx.size(), 3):
					var face := (v[idx[i + 2]] - v[idx[i]]).cross(v[idx[i + 1]] - v[idx[i]])
					if face.length() < 1e-9:
						flat += 1
					elif face.dot(n[idx[i]] + n[idx[i + 1]] + n[idx[i + 2]]) < 0.0:
						against += 1
				var mat := m.mesh.surface_get_material(s) as BaseMaterial3D
				if mat == null or mat.resource_name == "" or mat.albedo_texture == null:
					bare += 1
				elif mat.emission_enabled and mat.emission_energy_multiplier > 1.0:
					glowing = true
		var size := high - low
		total += tris
		_check(tris >= TRIS_MIN and tris <= TRIS_MAX, "tris %d within %d..%d" % [tris, TRIS_MIN, TRIS_MAX])
		_check(finite and flat == 0, "geometry is finite with no empty triangles (%d)" % flat)
		_check(absf(low.y) <= 0.005, "grounded, min.y = %.4f" % low.y)
		_check(absf(size.y - spec.h) <= 0.03, "height %.2f m, brief %.2f" % [size.y, spec.h])
		if spec.l > 0.0:
			_check(absf(size.z - spec.l) <= 0.06, "length %.2f m, brief %.2f" % [size.z, spec.l])
		_check(against == 0, "winding agrees with normals (%d against)" % against)
		_check(bare == 0, "every surface is painted")
		_check(glowing, "eyes and crystals glow after import")
		for g: String in spec.parts:
			var hit := root.find_child(g, true, false) as Node3D
			_check(hit != null and hit.position.y > 0.1, "%s has its own pivot" % g)
		print("       AABB pos=%s size=%s nodes=%d" % [low.snapped(Vector3.ONE * 0.01), size.snapped(Vector3.ONE * 0.01), meshes.size()])
		root.free()
	print("TOTAL %d tris | %d checks | %d fails" % [total, _checks, _fails])
	print("ALL OK" if _fails == 0 else "FAILED")
	quit(0 if _fails == 0 else 1)
