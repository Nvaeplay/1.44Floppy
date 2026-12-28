extends SceneTree
## Godot 4.7.2 headless, raw files only. No editor import.
const MODELS := "res://cozy_lab/assets/models_v2/"
const CASES := [
	["tree_hero",3500,6000,Vector3(6.8,7.5,6.22),["TreeTrunk","TreeCanopy"]],
	["waystone_gateway",4500,7500,Vector3(4.4,4.8,1.516),["WaystoneBody","PortalGlow"]],
	["camp_lantern",600,1200,Vector3(1.128,2.8,.58),["LanternBody","LanternGlow"]],
	["outpost_shack",2800,4800,Vector3(3.8,4.6,3.4),["ShackBody","WindowGlow"]],
	["ruin_arch",1600,2800,Vector3(4.2,3.8,1.18),["RuinArch"]]
]
var errors := 0

func check(ok: bool, label: String) -> void:
	if not ok:
		errors += 1
		push_error(label)

func _init() -> void:
	for spec in CASES:
		verify(spec)
	print("A5 verification | ",errors," errors")
	quit(int(errors != 0))

func verify(spec: Array) -> void:
	var id: String = spec[0]
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var result := doc.append_from_file(MODELS + id + "_v2.glb",state)
	check(result==OK,id+" GLB load")
	if result != OK: return
	var scene := doc.generate_scene(state)
	check(scene!=null,id+" scene")
	if not scene: return
	var nodes := [scene]
	var names := []
	var low := Vector3.INF
	var high := -Vector3.INF
	var total := 0
	var lights := 0
	var clearance := INF
	var radius := 0.0
	var halo := false
	var circuit := false
	while nodes.size():
		var node: Node = nodes.pop_back()
		nodes.append_array(node.get_children())
		if node is Light3D: lights += 1
		if node is Node3D:
			check(node.transform.is_equal_approx(Transform3D.IDENTITY), id+" transform")
		if not node is MeshInstance3D: continue
		var name := String(node.name)
		names.append(name)
		var mesh: Mesh = node.mesh
		for s in mesh.get_surface_count():
			var a := mesh.surface_get_arrays(s)
			var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
			var idx: PackedInt32Array = a[Mesh.ARRAY_INDEX]
			total += int(idx.size()/3.0)
			for p in pos:
				low=low.min(p)
				high=high.max(p)
				if name=="TreeCanopy": radius=maxf(radius,Vector2(p.x,p.z).length())
			# Conservative full triangle bounds through the entire depth.
			if name=="WaystoneBody" or name=="RuinArch":
				for i in range(0,idx.size(),3):
					var p := pos[idx[i]]
					var q := pos[idx[i+1]]
					var r := pos[idx[i+2]]
					var aabb_min := p.min(q).min(r)
					var aabb_max := p.max(q).max(r)
					if aabb_min.y<2.4:
						clearance=minf(clearance,maxf(aabb_min.x,-aabb_max.x)*2)
			var mat := mesh.surface_get_material(s) as StandardMaterial3D
			check(mat!=null,id+" PBR")
			if mat==null: continue
			for tex in [mat.albedo_texture,mat.roughness_texture,mat.metallic_texture]:
				check(tex!=null and tex.get_size()==Vector2(512,512),id+" material maps")
			if name.ends_with("Glow"):
				check(mat.emission_enabled and mat.emission_texture!=null,id+" emission")
			if name=="PortalGlow":
				halo=mat.resource_name.contains("Halo")
				check(mesh.get_aabb().get_center().length()>1.8,id+" hovering halo")
			if name=="WaystoneBody" and mat.resource_name.contains("Circuit"):
				circuit=mat.emission_enabled
	for key in spec[4]: check(key in names,id+" missing "+key)
	var size: Vector3 = spec[3]
	var origin := Vector3(-size.x/2,0,-size.z/2)
	check(low.distance_to(origin)<.00001 and high.distance_to(origin+size)<.00001,id+" ground and bounds")
	check(total>=spec[1] and total<=spec[2],id+" triangle budget")
	check(lights==0,id+" lights")
	if id=="waystone_gateway":
		check(halo and circuit,id+" halo and circuit")
		check(clearance>=2.6,id+" clearance")
	if id=="ruin_arch": check(clearance>1.2,id+" opening")
	if id=="tree_hero": check(absf(radius-3.4)<.06,id+" crown")
	print(id," | ",total," tris | ",low," .. ",high," | ",high-low," | ",names," | ",lights," lights")
	if clearance<INF: print("  clear width below 2.40 m: ",clearance)
	if radius>0: print("  canopy radius: ",radius)
	scene.free()
