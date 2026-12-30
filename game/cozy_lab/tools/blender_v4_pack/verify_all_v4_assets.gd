extends SceneTree
## Unified Godot 4.7.2 headless verifier for all Anthropic Swarm v4 assets:
##   - All GLBs under res://cozy_lab/assets/models_v4_pack/
##   - All 2D icons under res://cozy_lab/assets/icons_v4/ and icons_v4_extra/
##   - All seamless PBR textures under res://cozy_lab/assets/textures_v4/
##   - All ElevenLabs Wave 2 audio files under res://cozy_lab/assets/audio/generated_wave2/

const Glb := preload("res://diorama/scripts/glb_loader.gd")

var _checks := 0
var _fails := 0
var _warnings := 0

func _check(cond: bool, msg: String) -> void:
	_checks += 1
	if not cond:
		_fails += 1
		print("  FAIL %s" % msg)

func _collect_files(root_dir: String, ext: String) -> Array[String]:
	var out: Array[String] = []
	var stack: Array[String] = [root_dir]
	while not stack.is_empty():
		var cur: String = stack.pop_back()
		var d := DirAccess.open(cur)
		if d == null:
			continue
		d.list_dir_begin()
		var name := d.get_next()
		while name != "":
			if not name.begins_with("."):
				var full := cur.path_join(name)
				if d.current_is_dir():
					stack.append(full)
				elif name.to_lower().ends_with(ext):
					out.append(full)
			name = d.get_next()
		d.list_dir_end()
	out.sort()
	return out

func _initialize() -> void:
	print("=== 1. VERIFYING 3D GLB ASSETS (models_v4_pack) ===")
	var glbs := _collect_files("res://cozy_lab/assets/models_v4_pack", ".glb")
	var total_tris := 0
	var pack_counts := {}
	var bad_glbs: Array[String] = []
	for path in glbs:
		var rel := path.replace("res://cozy_lab/assets/models_v4_pack/", "")
		var pack := rel.get_slice("/", 0)
		pack_counts[pack] = int(pack_counts.get(pack, 0)) + 1
		var node := Glb.load_scene(path)
		if node == null:
			_check(false, "load %s" % rel)
			bad_glbs.append(rel)
			continue
		_check(true, "load %s" % rel)
		var lights := node.find_children("*", "Light3D", true, false)
		_check(lights.is_empty(), "%s has %d embedded lights" % [rel, lights.size()])
		var meshes := node.find_children("*", "MeshInstance3D", true, false)
		if node is MeshInstance3D:
			meshes.append(node)
		var tris := 0
		var aabb := AABB()
		var first := true
		for m: MeshInstance3D in meshes:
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
		_check(tris > 0 and tris <= 18000, "%s tris=%d" % [rel, tris])
		if absf(aabb.position.y) > 0.35:
			_warnings += 1
			print("  WARN %s min.y=%.2f size=%s" % [rel, aabb.position.y, aabb.size.snapped(Vector3(0.05, 0.05, 0.05))])
		node.free()
	print("GLBs checked: %d across %d packs | total_tris=%d" % [glbs.size(), pack_counts.size(), total_tris])
	var keys := pack_counts.keys()
	keys.sort()
	for k in keys:
		print("  pack %-22s : %d GLBs" % [k, pack_counts[k]])

	print("=== 2. VERIFYING 2D PAINTED ICONS (icons_v4 & icons_v4_extra) ===")
	var icons := _collect_files("res://cozy_lab/assets/icons_v4", ".png")
	icons.append_array(_collect_files("res://cozy_lab/assets/icons_v4_extra", ".png"))
	for path in icons:
		var abs_path := ProjectSettings.globalize_path(path)
		var img := Image.load_from_file(abs_path)
		_check(img != null and img.get_width() == 128 and img.get_height() == 128, "icon %s" % path.get_file())
	print("Icons checked: %d" % icons.size())

	print("=== 3. VERIFYING SEAMLESS PBR TEXTURES (textures_v4) ===")
	var texs := _collect_files("res://cozy_lab/assets/textures_v4", ".png")
	for path in texs:
		var abs_path := ProjectSettings.globalize_path(path)
		var img := Image.load_from_file(abs_path)
		_check(img != null and img.get_width() == 512 and img.get_height() == 512, "tex %s" % path.get_file())
	print("Textures checked: %d" % texs.size())

	print("=== 4. VERIFYING WAVE 2 AUDIO (audio/generated_wave2) ===")
	var mp3s := _collect_files("res://cozy_lab/assets/audio/generated_wave2", ".mp3")
	var total_audio_kb := 0.0
	for path in mp3s:
		var abs_path := ProjectSettings.globalize_path(path)
		var f := FileAccess.open(abs_path, FileAccess.READ)
		var sz := f.get_length() if f != null else 0
		if f != null:
			f.close()
		total_audio_kb += float(sz) / 1024.0
		_check(sz > 4096, "mp3 %s (%d bytes)" % [path.get_file(), sz])
	print("Wave 2 MP3s checked: %d (%.1f KB total)" % [mp3s.size(), total_audio_kb])

	print("=== SUMMARY: %d checks | %d fails | %d warnings ===" % [_checks, _fails, _warnings])
	if _fails == 0:
		print("ALL OK")
		quit(0)
	else:
		quit(1)
