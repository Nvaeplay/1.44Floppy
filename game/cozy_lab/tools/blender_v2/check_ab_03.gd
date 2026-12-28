extends SceneTree
## In-memory GLB import only. No editor, import cache or scene writes.
const ROOT := "res://cozy_lab/assets/models_v2/castle_%s_v2.glb"
const EPS := 0.00002
const CENTER := Vector3(0,2.42,0)
const HINGE := Vector3(0,0.50,-0.34)
# Min and max in Godot metres, inclusive budgets, and required individual nodes.
const CASES := {
	"chandelier": [Vector3(-1.3,-1.6,-1.3),Vector3(1.3,0,1.3),2200,3800,["CrownOfTwelve"]],
	"bookshelf": [Vector3(-1.2,0,-0.31),Vector3(1.2,3.75,0.31),2500,4200,["ArchivistsCase"]],
	"scrying_orb": [Vector3(-1.5,0,-1.5),Vector3(1.5,3.6,1.5),3200,5500,
		["EclipticDais","OrbCore","AstrolabeRing1","AstrolabeRing2","AstrolabeRing3"]],
	"banner": [Vector3(-0.55,-2.737,-0.05456),Vector3(0.55,0.063,0.236594),800,1600,["VigilStandard"]],
	"reliquary_chest": [Vector3(-0.575,0,-0.36),Vector3(0.575,0.85,0.36),1600,2800,["ReliquaryHull","ChestLid"]],
}
var failed := 0
var total := 0
var item := ""

func require(ok: bool, reason: String) -> void:
	if not ok:
		failed += 1
		printerr("FAIL ",item," ",reason)

func check_model(spec: Array) -> void:
	var path := ROOT % item
	var data := FileAccess.get_file_as_bytes(path)
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	state.handle_binary_image = GLTFState.HANDLE_BINARY_EMBED_AS_UNCOMPRESSED
	var err := doc.append_from_buffer(data, "", state)
	require(err == OK,"GLB parse error %d" % err)
	if err != OK:
		return
	var root := doc.generate_scene(state) as Node3D
	require(root != null,"scene")
	if root == null:
		return
	require(root.transform.is_equal_approx(Transform3D.IDENTITY),"root pivot")
	var json := state.json
	require(not json.get("extensions",{}).has("KHR_lights_punctual"),"embedded lights")
	require(json.get("images",[]).size() == 4,"expected four embedded PBR images")
	for im in json.get("images",[]):
		require(im.has("bufferView") and not im.has("uri"),"external image")
	var lights := root.find_children("*","Light3D",true,false)
	require(lights.is_empty(),"light node")
	var nodes := root.find_children("*","MeshInstance3D",true,false)
	var tri := 0
	var low := Vector3.INF
	var high := -Vector3.INF
	var seen := []
	var radial := {}
	for n: MeshInstance3D in nodes:
		seen.append(String(n.name))
		var xf := n.transform
		var ancestor := n.get_parent()
		while ancestor != root:
			xf = ancestor.transform * xf
			ancestor = ancestor.get_parent()
		var pivot := Vector3.ZERO
		if n.name == &"ChestLid":
			pivot = HINGE
			var opened := Transform3D(Basis(Vector3.RIGHT,deg_to_rad(-68)),pivot)
			require((opened * Vector3(0,0,0.68)).y > 1.12,"rear hinge opening direction")
		if n.name == &"OrbCore" or String(n.name).begins_with("AstrolabeRing"):
			pivot = CENTER
		require(xf.origin.distance_to(pivot)<EPS and xf.basis.is_equal_approx(Basis.IDENTITY),"%s pivot %s" % [n.name,xf])
		for s in n.mesh.get_surface_count():
			var arr := n.mesh.surface_get_arrays(s)
			var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
			var indices: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			tri += (indices.size() if indices.size() else verts.size()) / 3
			require(n.mesh.surface_get_primitive_type(s) == Mesh.PRIMITIVE_TRIANGLES,"topology")
			require(arr[Mesh.ARRAY_TEX_UV] != null and arr[Mesh.ARRAY_NORMAL] != null,"UV/normal")
			for v in verts:
				var p := xf * v
				low = low.min(p)
				high = high.max(p)
			if item == "scrying_orb":
				# Bound every triangle inside a spherical shell about the shared pivot.
				# Its projection onto the centroid direction lower-bounds the radius.
				var inner := INF
				var outer := 0.0
				for j in range(0, indices.size(), 3):
					var a := xf * verts[indices[j]] - CENTER
					var b := xf * verts[indices[j+1]] - CENTER
					var c := xf * verts[indices[j+2]] - CENTER
					var d := (a+b+c).normalized()
					inner = minf(inner,minf(a.dot(d),minf(b.dot(d),c.dot(d))))
					outer = maxf(outer,maxf(a.length(),maxf(b.length(),c.length())))
				radial[String(n.name)] = Vector2(inner,outer)
			var mat := n.mesh.surface_get_material(s) as BaseMaterial3D
			require(mat != null,"PBR material")
			if mat:
				for slot in [BaseMaterial3D.TEXTURE_ALBEDO,BaseMaterial3D.TEXTURE_NORMAL,BaseMaterial3D.TEXTURE_ROUGHNESS,BaseMaterial3D.TEXTURE_METALLIC,BaseMaterial3D.TEXTURE_EMISSION]:
					var tex := mat.get_texture(slot)
					require(tex != null and tex.get_size() == Vector2(512,512),"map %d" % slot)
				require(mat.emission_enabled and mat.normal_enabled,"emission/normal disabled")
	if item == "scrying_orb":
		var last := 0.0
		for part in ["OrbCore","AstrolabeRing1","AstrolabeRing2","AstrolabeRing3","EclipticDais"]:
			var limits: Vector2 = radial.get(part,Vector2.ZERO)
			if part != "OrbCore":
				require(limits.x > last,part + " rotational clearance")
			last = limits.y
		print("Conservative rotation bounds (m) ",radial)
	for expected in spec[4]:
		require(seen.count(expected) == 1,"mesh "+expected)
	require(seen.size() == spec[4].size(),"unexpected meshes")
	require(low.distance_to(spec[0]) < EPS and high.distance_to(spec[1]) < EPS,"bounds %s to %s" % [low,high])
	require(tri >= spec[2] and tri <= spec[3],"triangle range")
	total += tri
	print(item,"  ",tri," tris  ",data.size()," bytes  bounds ",low," to ",high,"  lights ",lights.size(),"  ",seen)
	root.free()

func _initialize() -> void:
	for key in CASES:
		item = key
		check_model(CASES[item])
	print("A3 ", "PASS" if failed == 0 else "FAIL", " | ",CASES.size()," assets | ",total," tris | ",failed," failures")
	quit(0 if failed == 0 else 1)

