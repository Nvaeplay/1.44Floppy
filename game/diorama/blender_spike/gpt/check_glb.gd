extends SceneTree

const MODEL := "res://diorama/blender_spike/gpt/wizard.glb"
var failures := 0


func require(ok: bool, detail: String) -> void:
    if not ok:
        failures += 1
        push_error(detail)


func _initialize() -> void:
    var document := GLTFDocument.new()
    var state := GLTFState.new()
    var err := document.append_from_file(MODEL, state)
    print("append_from_file = ", error_string(err))
    if err != OK:
        quit(1)
        return
    var model := document.generate_scene(state, 24.0)
    if model == null:
        push_error("Scene generation failed")
        quit(1)
        return
    var meshes := model.find_children("*", "MeshInstance3D", true, false)
    var rigs := model.find_children("*", "Skeleton3D", true, false)
    var players := model.find_children("*", "AnimationPlayer", true, false)
    require(meshes.size() > 0 and rigs.size() == 1 and players.size() == 1, "Missing or duplicate rig/player")
    var tris := 0
    var materials := {}
    var textures := {}
    for instance: MeshInstance3D in meshes:
        require(instance.skin != null, "Missing skin")
        var mesh := instance.mesh
        for i in mesh.get_surface_count():
            var arrays := mesh.surface_get_arrays(i)
            require(arrays[Mesh.ARRAY_WEIGHTS] != null, "Unweighted surface")
            tris += int(arrays[Mesh.ARRAY_INDEX].size() / 3.0)
            var mat := mesh.surface_get_material(i) as BaseMaterial3D
            if mat == null:
                require(false, "Missing material")
                continue
            materials[mat.resource_name] = true
            var tex := mat.albedo_texture
            if tex != null:
                textures[mat.resource_name] = tex.get_size()
                require(tex.get_width() > 0 and tex.get_height() > 0, "Invalid texture")
    print("Meshes=", meshes.size(), " triangles=", tris, " materials=", materials.size(), " textures=", textures)
    require(tris >= 1400 and tris <= 3500 and textures.size() == 3, "Geometry or texture mismatch")
    for rig: Skeleton3D in rigs:
        var names := PackedStringArray()
        for i in rig.get_bone_count():
            names.append(rig.get_bone_name(i))
        print("Skeleton3D bones=", names.size(), " ", names)
        require(names.size() == 9 and names.has("Staff") and names.has("Hat_Tip"), "Unexpected bones")
    for player: AnimationPlayer in players:
        print("AnimationPlayer ", player.get_animation_list())
        for name in ["Idle", "Walk"]:
            var anim := player.get_animation(name)
            if anim == null:
                require(false, "Missing " + name)
                continue
            var steps := 0
            var matched := 0
            var head_checked := false
            for t in anim.get_track_count():
                if anim.track_get_interpolation_type(t) == Animation.INTERPOLATION_NEAREST:
                    steps += 1
                var first = anim.track_get_key_value(t, 0)
                var last = anim.track_get_key_value(t, anim.track_get_key_count(t) - 1)
                if first.is_equal_approx(last):
                    matched += 1
                var path := anim.track_get_path(t)
                if path.get_subname_count() and path.get_subname(0) == &"Head" and anim.track_get_type(t) == Animation.TYPE_POSITION_3D:
                    head_checked = true
                    var low := INF
                    var high := -INF
                    for k in anim.track_get_key_count(t):
                        var v: Vector3 = anim.track_get_key_value(t, k)
                        low = minf(low, v.z)
                        high = maxf(high, v.z)
                    print(name, " head travel (m)=", snappedf(high - low, 0.0001))
                    if name == "Walk":
                        require(high-low >= 0.12 and high-low <= 0.16, "Head travel outside target")
            print(name, " length=", anim.length, " tracks=", anim.get_track_count(), " stepped=", steps, " matching endpoints=", matched, " loop_mode=", anim.loop_mode)
            require(head_checked and matched == steps and steps == anim.get_track_count(), "Clip boundary or interpolation mismatch")
            require(anim.get_track_count() > 0 and is_equal_approx(anim.length, 16.0/24.0), "Unexpected clip length")
    model.free()
    print("GLB validation failures=", failures)
    quit(0 if failures == 0 else 1)
