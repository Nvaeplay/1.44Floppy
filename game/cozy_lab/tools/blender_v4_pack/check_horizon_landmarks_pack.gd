extends SceneTree
## Verifies the five horizon landmarks: loads, no lights or cameras, triangle budget, size,
## grounding, outward winding, usable materials and separate pivots on the moving pieces.
## godot --headless --path game --script res://cozy_lab/tools/blender_v4_pack/check_horizon_landmarks_pack.gd

const Glb := preload("res://diorama/scripts/glb_loader.gd")
const DIR := "res://cozy_lab/assets/models_v4_pack/horizon_landmarks/"
const TRIS_MIN := 1200
const TRIS_MAX := 6000
const SIZE_SLACK := 0.15

## Brief size as width and height; the brief left depth open. Movers must pivot off the ground.
const SPECS: Array[Dictionary] = [
	{"file": "landmark_lunar_arch_v4.glb", "size": Vector2(6.4, 5.8), "movers": ["Lunar_GlowRingOuter", "Lunar_GlowRingMiddle", "Lunar_GlowRingInner", "Lunar_GlowMoon"]},
	{"file": "landmark_waystone_tier2_v4.glb", "size": Vector2(3.8, 5.4), "movers": ["Waystone_GlowVeil", "Waystone_GlowShards"]},
	{"file": "landmark_windmill_tower_v4.glb", "size": Vector2(4.6, 7.2), "movers": ["Windmill_Sails"]},
	{"file": "landmark_crystal_geyser_v4.glb", "size": Vector2(3.8, 4.6), "movers": ["Geyser_GlowShards"]},
	{"file": "landmark_floating_obelisk_v4.glb", "size": Vector2(3.0, 6.4), "movers": ["Obelisk_BlockLow", "Obelisk_BlockMid", "Obelisk_BlockTop", "Obelisk_GlowRingLow", "Obelisk_GlowRingMid", "Obelisk_GlowRingHigh", "Obelisk_Debris"]},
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
		_check(root.find_children("*", "Camera3D", true, false).is_empty(), "0 cameras")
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
				var mat := m.mesh.surface_get_material(s) as BaseMaterial3D
				if mat == null or mat.resource_name == "":
					bare += 1
				elif mat.emission_enabled and mat.emission_energy_multiplier > 1.0:
					glowing = true
		var size := high - low
		total += tris
		_check(tris >= TRIS_MIN and tris <= TRIS_MAX, "tris %d within %d..%d" % [tris, TRIS_MIN, TRIS_MAX])
		_check(finite and absf(low.y) <= 0.01, "grounded, min.y = %.4f" % low.y)
		for k in 2:
			_check(absf(size[k] - spec.size[k]) <= SIZE_SLACK, "%s %.2f m, brief %.2f" % ["xy"[k], size[k], spec.size[k]])
		_check(against == 0, "winding agrees with normals (%d against)" % against)
		_check(bare == 0, "every surface has a named material")
		_check(glowing, "emissive parts survive import")
		for g: String in spec.movers:
			var hit := root.find_child(g, true, false) as Node3D
			_check(hit != null and hit.position.y > 0.3, "%s has its own pivot" % g)
		print("       AABB pos=%s size=%s nodes=%d" % [low.snapped(Vector3.ONE * 0.01), size.snapped(Vector3.ONE * 0.01), meshes.size()])
		root.free()
	print("TOTAL %d tris | %d checks | %d fails" % [total, _checks, _fails])
	print("ALL OK" if _fails == 0 else "FAILED")
	quit(0 if _fails == 0 else 1)
