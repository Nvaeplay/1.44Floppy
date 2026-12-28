extends SceneTree
## godot --headless --path game --script res://cozy_lab/tools/blender_v2/check_ab_02.gd
## Direct GLTFDocument load avoids cached editor imports.
const FOLDER := "res://cozy_lab/assets/models_v2/"
const SPEC := {
	"oracle_warden_v2": [3500, 6000, 1.85, "VisorGlow"],
	"oracle_scholar_v2": [3000, 5500, 1.95, "OrbGlow"],
	"sanctuary_tailor_stall": [3000, 5500, 2.70, ""],
	"sanctuary_alchemy_cauldron": [2500, 4500, 2.10, ""],
	"sanctuary_spell_lectern": [2200, 4000, 2.30, "FocusRing"]
}
# Regression bounds in metres from vertices, including detached effects and weapons.
const BOUNDS := {
	"oracle_warden_v2": [Vector3(-0.759,0,-0.366496), Vector3(0.499,1.897,0.3525)],
	"oracle_scholar_v2": [Vector3(-0.474593,0,-0.47476), Vector3(0.474593,1.966,0.6171)],
	"sanctuary_tailor_stall": [Vector3(-1.4,0,-0.9), Vector3(1.4,2.699929,0.915)],
	"sanctuary_alchemy_cauldron": [Vector3(-1.023,0,-0.986844), Vector3(1.006,2.101556,0.956723)],
	"sanctuary_spell_lectern": [Vector3(-0.798,0,-0.798), Vector3(0.798,2.3,0.798)]
}
var failures := 0
var lo: Vector3
var hi: Vector3
var triangles: int
var lights: int
var textured: bool
var luminous: Dictionary

func expect(condition: bool, message: String) -> void:
	if not condition:
		failures += 1
		push_error(message)

func scan(node: Node, parent_xf: Transform3D) -> void:
	var xf := parent_xf
	if node is Node3D:
		xf = parent_xf * node.transform
	if node is Light3D:
		lights += 1
	if node is MeshInstance3D:
		var mesh: Mesh = node.mesh
		for s in mesh.get_surface_count():
			var arrays := mesh.surface_get_arrays(s)
			var positions: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var indices = arrays[Mesh.ARRAY_INDEX]
			triangles += (positions.size() if indices == null else indices.size()) / 3
			for p: Vector3 in positions:
				var v := xf * p
				expect(v.is_finite(), "Invalid vertex")
				lo = lo.min(v)
				hi = hi.max(v)
			var paint := mesh.surface_get_material(s) as StandardMaterial3D
			expect(paint != null, "Missing material")
			if paint == null:
				continue
			if paint.emission_enabled and paint.emission.get_luminance() > 0:
				luminous[String(node.name)] = xf.origin
			if paint.albedo_texture != null:
				textured = true
				expect(arrays[Mesh.ARRAY_TEX_UV] != null, "Missing UVs")
				for tex: Texture2D in [paint.albedo_texture, paint.roughness_texture, paint.metallic_texture]:
					expect(tex != null and tex.get_size() == Vector2(512,512), "Expected a 512-square PBR texture")
	for child in node.get_children():
		scan(child, xf)

func _init() -> void:
	print("A2 / Godot ", Engine.get_version_info().string)
	for asset: String in SPEC:
		var limits: Array = SPEC[asset]
		var state := GLTFState.new()
		var doc := GLTFDocument.new()
		var path := ProjectSettings.globalize_path(FOLDER + asset + ".glb")
		var err := doc.append_from_file(path, state)
		expect(err == OK, asset + " " + error_string(err))
		if err != OK:
			continue
		for image: Dictionary in state.json.get("images", []):
			expect(image.has("bufferView") and not image.has("uri"), "External texture")
		var scene := doc.generate_scene(state)
		expect(scene != null, asset + " failed to instantiate")
		if scene == null:
			continue
		lo = Vector3.INF
		hi = -Vector3.INF
		triangles = 0
		lights = 0
		textured = false
		luminous = {}
		scan(scene, Transform3D.IDENTITY)
		print(asset, " | ", triangles, " tris | ", lo, " to ", hi, " | XYZ ", hi-lo, " | lights ", lights, " | emission ", luminous)
		expect(triangles >= limits[0] and triangles <= limits[1], asset + " triangle budget")
		var box: Array = BOUNDS[asset]
		expect(lo.distance_to(box[0]) < 0.00001 and hi.distance_to(box[1]) < 0.00001, asset + " changed bounds")
		expect(absf(lo.y) < 0.0001, asset + " ground pivot")
		expect(absf(hi.y-limits[2]) < 0.06, asset + " height")
		expect(textured and lights == 0 and not luminous.is_empty(), asset + " PBR, emission or light count")
		if limits[3] != "":
			expect(luminous.has(limits[3]), asset + " missing emissive " + limits[3])
			if asset.begins_with("oracle") and luminous.has(limits[3]):
				expect(luminous[limits[3]].z > 0.1, asset + " should face +Z")
		if asset == "sanctuary_spell_lectern":
			var players := scene.find_children("*", "AnimationPlayer", true, false)
			expect(players.size() == 1, "Missing candle animation player")
			if players.size() == 1:
				var player := players[0] as AnimationPlayer
				for clip in player.get_animation_list():
					var anim := player.get_animation(clip)
					var flames := {}
					for t in anim.get_track_count():
						var target := String(anim.track_get_path(t))
						if "Flame" in target and anim.track_get_key_count(t) > 2:
							flames[target.get_slice(":", 0)] = true
					expect(flames.size() == 4 and absf(anim.length - 2.0) < 0.01, "Candle clip tracks and length")
					print("Candle clip ", clip, " | ", anim.length, " s | flames ", flames.size())
				expect(not player.get_animation_list().is_empty(), "No imported candle clips")
		scene.free()
	print("A2 failures = ", failures)
	quit(1 if failures else 0)

