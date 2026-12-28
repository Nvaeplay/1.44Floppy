extends SceneTree
## Raw GLB validation, independent of the editor's import cache.
const CASES := [
	["mountain_envelope",8000,14000,["EnvFloor1Rock","EnvFloor2Rock","EnvFloor3Spire"]],
	["rock_interior",4000,7500,["IntRockF1","IntRockF2","IntRockF3"]],
	["cliff_turret",2200,3800,["CragFoot","WatchLantern"]],
	["balcony_overhang",1200,2400,["CorbelDeck","TrefoilRail","IronSconces"]]
]
# Volumes extend past both faces of every opening. Closed triangle bounds are
# conservative. A disjoint bound proves the whole triangle misses the passage.
const GAPS := {
	"South": AABB(Vector3(-4.8,0,6.9),Vector3(3.6,3.4,3.2)),
	"East": AABB(Vector3(8.9,0,.2),Vector3(4.2,3.4,3.6)),
	"North1": AABB(Vector3(-1.8,0,-11.1),Vector3(3.6,3.4,4.2)),
	"North2": AABB(Vector3(-1.8,4.2,-11.1),Vector3(3.6,3.4,4.2)),
	"Overlook": AABB(Vector3(-7.6,8.4,3.98),Vector3(3.6,3.4,3.73)),
	"SW terrace": AABB(Vector3(-9.67,8.41,5.57),Vector3(7.44,3.4,2.08))
}
var errors := 0
var hits := {}

func expect(ok: bool, what: String) -> void:
	if not ok:
		errors += 1
		push_error(what)

func _init() -> void:
	if "--reference" in OS.get_cmdline_user_args():
		reference()
	else:
		for i in CASES.size():
			verify(i)
		for key in hits:
			expect(false, "%s has %d overlapping triangle bounds" % [key,hits[key]])
		print("A6 | ",GAPS.keys()," | stairs R2.45 | dais R3 | ",errors," errors")
	quit(int(errors != 0))

func hit(key: String, lo: Vector3, hi: Vector3) -> void:
	if not hits.has(key):
		print("First overlap ",key, " ",lo," .. ",hi)
	hits[key] = hits.get(key,0)+1

func clearance(i: int, layer: String, lo: Vector3, hi: Vector3) -> void:
	var bounds := AABB(lo,hi-lo).grow(.00001)
	for key in GAPS:
		if hi.y > GAPS[key].position.y + .0005 and bounds.intersects(GAPS[key]): hit(layer+" "+key,lo,hi)
	if i == 1 or lo.y < 12.58:
		for center in [Vector2(-7,5),Vector2(7,-5),Vector2.ZERO]:
			if i==0 and center==Vector2(-7,5) and lo.y >= 8.399: continue
			var closest: Vector2 = center.clamp(Vector2(lo.x,lo.z),Vector2(hi.x,hi.z))
			if center.distance_to(closest) < (3.0 if center == Vector2.ZERO else 2.45):
				hit(layer+" "+str(center),lo,hi)
		if i==1 and bounds.intersects(AABB(Vector3(-8.34,0,-6.35),Vector3(16.68,12.8,12.7))):
			hit(layer+" central lanes",lo,hi)

func verify(i: int) -> void:
	var spec: Array = CASES[i]
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var file := "res://cozy_lab/assets/models_v2/castle_%s_v2.glb" % spec[0]
	var result := doc.append_from_file(file,state)
	expect(result == OK,file)
	if result != OK: return
	var scene := doc.generate_scene(state)
	expect(scene != null,file)
	if not scene: return
	var src := state.json
	expect(src.get("images",[]).size() >= 2, file+" maps")
	for img in src.images:
		expect(img.has("bufferView") and not img.has("uri"),file+" packed PNG")
	for buf in src.buffers:
		expect(not buf.has("uri"),file+" packed geometry")
	var lights := 0
	var names := []
	var stack := [scene]
	var count := 0
	var low := Vector3.INF
	var high := -Vector3.INF
	var glow := false
	var textures := {}
	while not stack.is_empty():
		var node: Node = stack.pop_back()
		stack.append_array(node.get_children())
		if node is Light3D: lights += 1
		if node is Node3D: expect(node.transform.is_equal_approx(Transform3D.IDENTITY),file+" transform")
		if not node is MeshInstance3D: continue
		var tag := String(node.name)
		names.append(tag)
		var mesh: Mesh = node.mesh
		var start := count
		var mn := Vector3.INF
		var mx := -Vector3.INF
		for j in mesh.get_surface_count():
			var mat := mesh.surface_get_material(j) as StandardMaterial3D
			expect(mat != null,tag+" PBR")
			if mat:
				glow = glow or mat.emission_enabled
				if mat.albedo_texture:
					textures[mat.resource_name] = true
					for texture in [mat.albedo_texture,mat.roughness_texture]:
						expect(texture != null and texture.get_size() == Vector2(512,512),tag+" 512x512")
			var data := mesh.surface_get_arrays(j)
			var pos: PackedVector3Array = data[Mesh.ARRAY_VERTEX]
			var indices: PackedInt32Array = data[Mesh.ARRAY_INDEX]
			expect(indices.size()%3==0 and not indices.is_empty(),tag+" topology")
			for k in range(0,indices.size(),3):
				var a := pos[indices[k]]
				var b := pos[indices[k+1]]
				var c := pos[indices[k+2]]
				var lo := a.min(b).min(c)
				var hi := a.max(b).max(c)
				expect(lo.is_finite() and hi.is_finite() and (b-a).cross(c-a).length_squared()>1e-14,tag+" triangle "+str(a,b,c))
				mn = mn.min(lo)
				mx = mx.max(hi)
				if i<2:
					clearance(i,tag,lo,hi)
				else:
					# Also test the two illustrative plate placements.
					var offset := Vector3(-11.12,-1,-8.46) if i==2 else Vector3(2.86,8.4,8.61)
					for key in GAPS:
						if AABB(lo+offset,hi-lo).grow(.00001).intersects(GAPS[key]):
							hit(tag+" "+key,lo+offset,hi+offset)
				count += 1
		if i<2 and tag in spec[3]:
			var floor_index: int = spec[3].find(tag)
			var bottom: float = -2.0 if i==0 and floor_index==0 else floor_index*4.2
			var top: float = [4.2,8.4,20.0 if i==0 else 12.8][floor_index]
			expect(mn.y>=bottom-.0005 and mx.y<=top+.0005,tag+" layer height")
		print(tag," | ",count-start," tris | ",mn," .. ",mx)
		low = low.min(mn)
		high = high.max(mx)
	for label in spec[3]: expect(label in names,file+" missing "+label)
	expect(spec[3].size()==names.size(),file+" unexpected node")
	expect(glow and textures.size()>0,file+" material coverage")
	expect(lights==0,file+" light nodes")
	expect(count>=spec[1] and count<=spec[2],file+" triangle budget")
	if i==0:
		expect(AABB(Vector3(-13,-2,-11),Vector3(26,22,21)).grow(.0001).encloses(AABB(low,high-low)),file+" bounds")
	if i==2: expect(is_zero_approx(low.y),file+" foot")
	if i==3: expect(is_zero_approx(low.z) and low.y<0 and high.y>0,file+" mount")
	print(spec[0]," | ",count," tris | ",lights," lights | ",textures.keys())
	scene.free()

# Read only the original procedural batches. No scene tree, setup, lights or physics.
func reference() -> void:
	var castle = load("res://cozy_lab/scripts/cozy_castle.gd").new()
	castle._rng.seed = 144
	castle._build_shell()
	emit_batches(castle,"shell")
	castle._build_roof()
	emit_batches(castle,"roof")
	castle._build_stairs()
	castle._build_ground_floor()
	emit_batches(castle,"rooms")
	castle.free()

func emit_batches(castle, section: String) -> void:
	for key: String in castle._batches:
		for paint: String in castle._batches[key]:
			var b = castle._batches[key][paint]
			var points := []
			for p: Vector3 in b.verts:
				points.append([p.x-18,-p.z-20,p.y-2])
			var colors := []
			if paint in ["cloth","glow","flame"]:
				for c: Color in b.colors: colors.append(c.to_html(false))
			print("A6REF",JSON.stringify([section,key,paint,points,b.indices,colors]))
	castle._batches.clear()
