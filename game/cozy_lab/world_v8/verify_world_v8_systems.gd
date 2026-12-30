extends SceneTree
## Headless check of what fills the 1,600 m basin: the Wave 2 recordings, the dressing of the
## chunks and everyone who lives there.
##
##   godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8_systems.gd
##
## Prints ALL OK and exits 0, or N FAILED and exits 1. Headless there is no picture and no
## sound, so nothing here speaks for how it looks, sounds or how fast it draws.

const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const Dresser := preload("res://cozy_lab/world_v8/world_v8_dresser.gd")
const Creatures := preload("res://cozy_lab/world_v8/world_v8_creatures.gd")
const Audio := preload("res://cozy_lab/scripts/cozy_audio_wave2.gd")

const FRAME := 1.0 / 60.0
const SAMPLES: Array[String] = ["sanctuary", "citadel", "emerald_fen", "briar_deep", "sector_zero_rift"]
const BOSSES: Array[String] = ["boss_hacker_avatar_v4", "boss_amethyst_wyrm_v4", "boss_astral_archon_v4",
	"boss_fen_bog_titan_v4", "boss_goblin_scrap_walker_v4"]
## Who the brief asks for, by land.
const FRIENDLY: Array[String] = ["wizard_herbalist_v4", "wizard_astromancer_v4", "npc_tailor_quartermaster_v4", "npc_alchemist_elder_v4",
	"comp_wizard_cat_v4", "comp_sporeling_sprite_v4", "veh_pack_mule_v4", "fauna_lantern_stag_v4", "fauna_moon_owl_v4",
	"fauna_crystal_fox_v4", "fauna_fen_glow_toad_v4", "fauna_lunar_moth_v4"]
const DUSKWOOD: Array[String] = ["goblin_tinkerer_v4", "enemy_goblin_shaman_v4", "enemy_goblin_bomber_v4", "enemy_goblin_brute_v4",
	"enemy_goblin_trapper_v4", "enemy_goblin_rat_rider_v4", "enemy_goblin_king_v4", "enemy_briar_treant_v4", "enemy_fen_stalker_v4",
	"enemy_oracle_inquisitor_v4", "enemy_library_sentinel_v4", "monster_mimic_chest_v4", "monster_fen_slime_king_v4"]
const FARNIGHT: Array[String] = ["enemy_sector_warden_v4", "enemy_bit_crawler_v4", "enemy_cipher_shade_v4", "enemy_syntax_gargoyle_v4",
	"enemy_checksum_mimic_v4", "enemy_hex_hound_v4", "monster_glitch_wraith_v4", "enemy_voidglass_knight_v4", "enemy_moonfall_lich_v4",
	"enemy_crystal_basilisk_v4"]


class Watch extends Logger:
	var errors: Array[String] = []

	func _log_error(_function: String, file: String, line: int, code: String, rationale: String,
			_editor_notify: bool, _error_type: int, _traces: Array[ScriptBacktrace]) -> void:
		errors.append("%s:%d %s %s" % [file, line, code, rationale])


var checks := 0
var failures := 0
var watch := Watch.new()


func _initialize() -> void:
	OS.add_logger(watch)
	_run.call_deferred()


func _run() -> void:
	Layout.ensure_baked()
	await _check_audio()
	await _check_dresser()
	await _check_creatures()
	title("Engine")
	check(watch.errors.is_empty(), "%d engine errors or warnings" % watch.errors.size())
	for line in watch.errors.slice(0, 20):
		print("        ", line)
	OS.remove_logger(watch)
	print("\n%s  (%d checks, %d passed, %d failed)" % ["ALL OK" if failures == 0 else "%d FAILED" % failures,
		checks, checks - failures, failures])
	quit(int(failures > 0))


# Audio

func _check_audio() -> void:
	title("Wave 2 audio")
	var before := _census()
	var audio := Audio.new()
	root.add_child(audio)
	var sizes := [audio.get_ids("music").size(), audio.get_ids("sfx").size(), audio.get_ids("voice").size()]
	check(sizes == [5, 18, 14], "%d / 37 recordings: %d themes, %d effects and beds, %d voice lines" % [audio.get_ids().size(), sizes[0], sizes[1], sizes[2]])
	var sound := 0
	var seconds := 0.0
	var off: Array[String] = []
	var lengths := _manifest_lengths()
	for id in audio.get_ids():
		var stream := audio.get_stream(id)
		if stream is AudioStreamMP3 and stream.get_length() > 0.3:
			sound += 1
			seconds += stream.get_length()
			# An MP3 ends on a whole frame and may carry a little padding.
			if absf(stream.get_length() - lengths.get(id, 0.0)) > 0.25:
				off.append("%s %.2f s, not %.2f s" % [id, stream.get_length(), lengths.get(id, 0.0)])
	check(sound == 37 and audio.load_errors.is_empty(), "%d are AudioStreamMP3 with a length, %.0f s in all, %d load errors" % [sound, seconds, audio.load_errors.size()])
	check(off.is_empty(), "every length matches its manifest %s" % ", ".join(off))
	check(audio.get_ids().all(func(id: String) -> bool:
		return audio.get_stream(id).loop == (id.begins_with("music_") or id.begins_with("amb_"))), "themes and beds loop, nothing else does")

	var themes := {"sanctuary": "music_sanctuary_hearth", "citadel": "music_citadel_library", "observatory_ridge": "music_citadel_library",
		"emerald_fen": "music_emerald_fen", "briar_deep": "music_emerald_fen", "herbalist_valley": "music_emerald_fen",
		"sector_zero_rift": "music_hacker_sector_zero", "floppy_badlands": "music_hacker_sector_zero", "sunken_crypts": "music_hacker_sector_zero"}
	check(themes.keys().all(func(biome: String) -> bool: return Audio.get_biome_track(biome) == themes[biome]), "the biomes of the brief get their themes")
	var deaf := Layout.BIOMES.filter(func(land: Dictionary) -> bool: return Audio.get_biome_track(land.id) == "")
	check(deaf.is_empty() and Recipes.POIS.all(func(place: Dictionary) -> bool: return Audio.get_biome_track(place.id) != ""),
		"every land of the terrain and every named place has one")
	check(Audio.get_biome_track("briar_deep", true) == "music_goblin_chase", "a fight plays the chase")

	audio.set_biome_music("sanctuary", false)
	for i in 200:
		audio._process(FRAME)
	var full := audio._music.map(func(fader: Audio.Fader) -> float: return fader.gain)
	audio.set_biome_music("briar_deep", true)
	var steady := true
	for i in 90:
		audio._process(FRAME)
		var power := 0.0
		for fader: Audio.Fader in audio._music:
			power += pow(sin(fader.gain * PI * 0.5), 2.0)
		steady = steady and absf(power - 1.0) < 0.02
	check(full.max() == 1.0 and steady and audio.current_music == "music_goblin_chase", "the crossfade keeps one loudness from start to end")
	var effects := audio.get_ids("sfx").filter(func(id: String) -> bool: return audio.play_sfx(id, -3.0))
	var spoken := audio.get_ids("voice").filter(func(id: String) -> bool:
		return audio.play_voice(id) == audio.get_voice_subtitle(id) and audio.get_voice_subtitle(id).length() > 10)
	check(effects.size() == 18 and spoken.size() == 14, "%d effects play, %d voices speak and hand back their subtitle" % [effects.size(), spoken.size()])
	await process_frame
	audio.free()
	await _settle_down()
	check(_census() == before, "freed without a trace %s" % _leaks(before))


static func _manifest_lengths() -> Dictionary:
	var found := {}
	for kind: String in Audio.MANIFESTS:
		var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Audio.AUDIO_DIR + Audio.MANIFESTS[kind][0]))
		for row: Dictionary in data[Audio.MANIFESTS[kind][1]]:
			found[row.id] = float(row.duration_sec)
	return found


# Dressing

func _check_dresser() -> void:
	title("Dressing")
	var before := _census()
	var dresser := Dresser.new()
	dresser.keep_homes = true
	root.add_child(dresser)
	var began := Time.get_ticks_msec()
	var left := dresser.preload_models()
	note("%d models read in %d ms" % [dresser.get_stats().models, Time.get_ticks_msec() - began])
	check(left == 0 and dresser.missing.is_empty(), "%d missing models %s" % [dresser.missing.size(), dresser.missing])
	var full := 0
	var thin := 0
	for model: Dresser.Model in dresser._models.values():
		full += model.triangles
		thin += model.far_triangles
	check(thin < full * 0.35, "silhouettes keep %.0f%% of %d triangles" % [100.0 * thin / full, full])

	var chunks: Array[Vector2i] = []
	for biome in SAMPLES:
		var center: Vector2 = Recipes.poi(biome).center
		var middle := Layout.chunk_of(center.x, center.y)
		for j in range(-1, 2):
			for i in range(-1, 2):
				chunks.append(middle + Vector2i(i, j))
	for stone in Layout.WAYSTONES:
		var home := Layout.chunk_of(stone.at.x, stone.at.y)
		for j in range(-1, 2):
			for i in range(-1, 2):
				var chunk := home + Vector2i(i, j)
				if chunk not in chunks and chunk.clamp(Vector2i.ZERO, Vector2i.ONE * 24) == chunk:
					chunks.append(chunk)
	var nodes := {}
	var slowest := 0.0
	var total := 0.0
	for chunk in chunks:
		nodes[chunk] = _dress(dresser, chunk)
		slowest = maxf(slowest, dresser.last_dress_ms)
		total += dresser.last_dress_ms
	note("%d chunks dressed, %.1f ms each, %.1f ms at worst" % [chunks.size(), total / chunks.size(), slowest])

	for biome in SAMPLES:
		var place := Recipes.poi(biome)
		var wanted: int = place.props.size() + Dresser.OPEN_AIR.get(place.id, []).size()
		var stood := _props_near(nodes, place)
		check(stood == wanted, "%s: %d of %d props stand" % [place.name, stood, wanted])
	check(dresser.citadel != null and dresser.citadel.get_child_count() == 6, "the citadel stands in %d pieces" % (dresser.citadel.get_child_count() if dresser.citadel != null else 0))
	check(_covers_land(dresser.citadel), "its mountain covers the middle of Oracle's Bastion at %s" % Dresser.CITADEL_LAND)
	var gates := {}
	for node: Node3D in nodes.values():
		for prop in node.get_child(0).get_children():
			if prop.has_meta("waystone"):
				var stone: Dictionary = Layout.WAYSTONES.filter(func(one: Dictionary) -> bool: return one.id == prop.get_meta("waystone"))[0]
				gates[stone.id] = Vector2(prop.position.x, prop.position.z).distance_to(stone.at)
	check(gates.size() == 6 and gates.values().max() < 0.01, "%d of 6 waystones have their gateway" % gates.size())

	_check_ranges(dresser, nodes)
	_check_ground(nodes)
	_check_open_air()
	_check_same_twice(dresser, nodes)
	_check_lamps(dresser)

	for node: Node3D in nodes.values():
		node.free()
	check(dresser.dressed_chunks().is_empty() and dresser.get_lamps().is_empty(), "freed chunks are forgotten")
	dresser.free()
	await _settle_down()
	check(_census() == before, "freed without a trace %s" % _leaks(before))


func _dress(dresser: Dresser, chunk: Vector2i) -> Node3D:
	var node := Node3D.new()
	var corner := Layout.chunk_origin(chunk)
	node.position = Vector3(corner.x, 0.0, corner.y)
	# As the streamer does it: dressed first, put into the tree after.
	dresser.dress_chunk(chunk.x, chunk.y, node, Layout.height_at, Layout.biome_at, Layout.is_walkable)
	root.add_child(node)
	return node


static func _props_near(nodes: Dictionary, place: Dictionary) -> int:
	var wanted := Recipes.lay_out(place.props + Dresser.OPEN_AIR.get(place.id, []), place.center)
	var stood := 0
	for prop in wanted:
		var chunk := Layout.chunk_of(prop.at.x, prop.at.y)
		for node in nodes[chunk].get_child(0).get_children() if nodes.has(chunk) else []:
			if node.get_meta("asset", "") == prop.asset and Vector2(node.position.x, node.position.z).distance_to(prop.at) <= Dresser.NUDGE + 0.1:
				stood += 1
				break
	return stood


static func _covers_land(citadel: Node3D) -> bool:
	var box := AABB()
	for piece in citadel.get_children():
		box = box.merge((piece as MeshInstance3D).get_aabb())
	var at := citadel.transform.affine_inverse() * Vector3(Dresser.CITADEL_LAND.x, citadel.position.y, Dresser.CITADEL_LAND.y)
	return at.x > box.position.x and at.x < box.end.x and at.z > box.position.z and at.z < box.end.z


func _check_ranges(dresser: Dresser, nodes: Dictionary) -> void:
	var drawn := dresser.find_children("*", "GeometryInstance3D", true, false)
	for node: Node3D in nodes.values():
		drawn.append_array(node.find_children("*", "GeometryInstance3D", true, false))
	var endless := 0
	var hollow := 0
	var flat := 0
	var late := 0
	for thing: GeometryInstance3D in drawn:
		endless += int(thing.visibility_range_end <= 0.0 or thing.visibility_range_fade_mode != GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF)
		late += int(thing.visibility_range_end + thing.visibility_range_end_margin > 138.0 and not dresser.is_ancestor_of(thing))
		var mesh: Mesh = thing.mesh if thing is MeshInstance3D else thing.multimesh.mesh
		hollow += int(mesh == null)
		flat += int(mesh != null and mesh.get_aabb().size.length() < 0.01)
	check(drawn.size() > 500 and endless == 0, "%d things drawn, %d without a range and a fade" % [drawn.size(), endless])
	check(hollow == 0 and flat == 0, "%d null and %d empty meshes" % [hollow, flat])
	check(late == 0, "%d would still be seen when their chunk goes" % late)
	var tree: Dresser.Model = dresser._models["tree_twilight_oak_v4"]
	var lods: int = RenderingServer.mesh_get_surface(tree.whole.get_rid(), 0).get("lods", []).size()
	var importer := ImporterMesh.from_mesh(tree.whole)
	check(maxi(lods, importer.get_surface_lod_count(0)) > 0, "a twilight oak carries %d LODs" % maxi(lods, importer.get_surface_lod_count(0)))


## Nothing that is scattered stands in water, on a road or on a cliff, and no chunk is overfull.
func _check_ground(nodes: Dictionary) -> void:
	var stood := 0
	var wet := 0
	var on_road := 0
	var steep := 0
	var over := 0
	for chunk: Vector2i in nodes:
		var counts := {}
		for node in nodes[chunk].get_child(0).get_children():
			if not node is MultiMeshInstance3D or String(node.name).contains("_Far"):
				continue
			var layer := String(node.name).get_slice("_", 0)
			var many: MultiMesh = node.multimesh
			counts[layer] = counts.get(layer, 0) + many.instance_count
			for home: Transform3D in node.get_meta("homes"):
				var at := home.origin
				stood += 1
				wet += int(Layout.water_height_at(at.x, at.z) > Layout.height_at(at.x, at.z) and not String(node.name).contains("reeds"))
				on_road += int(Layout.path_weight_at(at.x, at.z) > Dresser.ROAD_EDGE)
				steep += int(not Layout.is_walkable(at.x, at.z))
		for layer: String in counts:
			over += int(counts[layer] > Recipes.CHUNK_BUDGET[layer])
	check(stood > 1000 and wet == 0 and on_road == 0 and steep == 0,
		"of %d plants and stones %d stand in water, %d on a road, %d on a cliff" % [stood, wet, on_road, steep])
	check(over == 0, "%d layers over their budget" % over)


## The open-air tavern touches nothing the recipes put there.
func _check_open_air() -> void:
	var place := Recipes.poi("sanctuary")
	var extra := Recipes.lay_out(Dresser.OPEN_AIR[place.id], place.center)
	var all := Recipes.lay_out(place.props, place.center) + extra
	var clashes: Array[String] = []
	for one in extra:
		for two in all:
			if one != two and one.at.distance_to(two.at) < one.foot + two.foot:
				clashes.append("%s and %s" % [one.asset, two.asset])
	check(clashes.is_empty(), "the open-air tavern and wardrobe have room %s" % ", ".join(clashes))


func _check_same_twice(dresser: Dresser, nodes: Dictionary) -> void:
	var chunk: Vector2i = nodes.keys()[0]
	var first := _print_of(nodes[chunk])
	nodes[chunk].free()
	nodes[chunk] = _dress(dresser, chunk)
	check(first == _print_of(nodes[chunk]) and first.length() > 100, "a chunk that comes back looks the same")


static func _print_of(node: Node3D) -> String:
	var lines := PackedStringArray()
	for thing in node.get_child(0).get_children():
		lines.append("%s %s %s" % [thing.get_meta("asset", thing.name), thing.position, thing.get_meta("homes", "")])
	return "\n".join(lines)


func _check_lamps(dresser: Dresser) -> void:
	var home := Recipes.poi("sanctuary")
	var player := Vector3(home.center.x, Layout.height_at(home.center.x, home.center.y), home.center.y)
	for i in 60:
		dresser.update_lights(FRAME, player)
	var burning := dresser._lights.filter(func(light: OmniLight3D) -> bool: return light.visible and light.light_energy > 0.5)
	check(burning.size() == Dresser.LIGHTS or burning.size() >= 5, "%d of %d lights burn round the hearth" % [burning.size(), Dresser.LIGHTS])
	var cold := dresser.get_lamps().filter(func(lamp: Dictionary) -> bool: return not lamp.lit)
	var woken := dresser.ignite_lamps(cold[0].pos, 1.0) if not cold.is_empty() else ([] as Array[Vector3])
	check(woken.size() >= 1, "%d roadside lamps of Farnight stand cold, and can be lit" % cold.size())


# Creatures

func _check_creatures() -> void:
	title("Creatures")
	var before := _census()
	var folk := Creatures.new()
	root.add_child(folk)
	var began := Time.get_ticks_msec()
	folk.preload_models()
	note("%d models read in %d ms" % [folk._rigs.size(), Time.get_ticks_msec() - began])
	check(folk.missing.is_empty(), "%d missing models %s" % [folk.missing.size(), folk.missing])

	var homes := {}
	for table: Dictionary in [Recipes.SPAWNS, Creatures.MORE_RESIDENTS]:
		for biome: String in table:
			for row: Array in table[biome]:
				if row[0] not in Creatures.MOVED_OUT.get(biome, []):
					homes.get_or_add(row[0], []).append(biome)
	var strangers := homes.keys().filter(func(kind: String) -> bool: return not Creatures.ROSTER.has(kind))
	check(strangers.is_empty(), "everyone the recipes name is on the roster %s" % [strangers])
	for group: Array in [["friendly", FRIENDLY], ["Duskwood", DUSKWOOD], ["Farnight", FARNIGHT], ["raid bosses", BOSSES]]:
		var lost: Array = group[1].filter(func(kind: String) -> bool: return not homes.has(kind))
		check(lost.is_empty(), "all %d %s have a home %s" % [group[1].size(), group[0], lost])
	check(BOSSES.all(func(kind: String) -> bool: return homes[kind].size() == 1) and homes["boss_hacker_avatar_v4"] == ["sector_zero_rift"]
		and homes["boss_amethyst_wyrm_v4"] == ["crystal_mines"] and homes["boss_astral_archon_v4"] == ["citadel"]
		and homes["boss_fen_bog_titan_v4"] == ["emerald_fen"] and homes["boss_goblin_scrap_walker_v4"] == ["briar_deep"], "each boss is where the brief wants it")

	_check_steps(folk)
	_check_spells(folk)
	_check_fight(folk)
	_check_residents(folk)
	folk.free()
	await _settle_down()
	check(_census() == before, "freed without a trace %s" % _leaks(before))


## The whole roster in one field: ten frames at rest, on the move and mid-blow.
func _check_steps(folk: Creatures) -> void:
	var flat := func(_x: float, _z: float) -> float: return 4.0
	folk.walkable_fn = func(_x: float, _z: float) -> bool: return true
	folk.water_fn = func(_x: float, _z: float) -> float: return -1000.0
	var field := Vector2(-790, -790)
	var kinds := Creatures.ROSTER.keys()
	for i in kinds.size():
		folk.spawn(kinds[i], Vector3(field.x + 6.0 * (i % 8), 4.0, field.y + 6.0 * (i / 8)))
	var everyone := folk.get_active_creatures()
	check(everyone.size() == kinds.size(), "%d of %d kinds spawn" % [everyone.size(), kinds.size()])
	var rests := {}
	for one in everyone:
		rests[one.ref] = one.ref.nodes.map(func(node: Node3D) -> Transform3D: return node.transform)
	var broken := 0
	var moved := {}
	var loose: Array[String] = []
	var slowest := 0.0
	for frame in 10:
		var began := Time.get_ticks_usec()
		for one in everyone:
			# A third stand, a third walk and a third strike.
			one.ref.state = [Creatures.State.REST, Creatures.State.STROLL, Creatures.State.WINDUP][one.ref.get_index() % 3]
			one.ref.goal = one.ref.home + Vector2(5, 5)
			one.ref.state_t = 0.3
		folk.update_creatures(FRAME * 6.0, Vector3(field.x + 20.0, 4.0, field.y + 20.0), flat, Layout.biome_at)
		slowest = maxf(slowest, (Time.get_ticks_usec() - began) / 1000.0)
		for one in everyone:
			for node: Node3D in [one.ref, one.ref.model] + one.ref.nodes:
				broken += int(not node.transform.is_finite() or absf(node.transform.basis.determinant()) < 0.01)
			for i in one.ref.nodes.size():
				if not one.ref.nodes[i].transform.is_equal_approx(rests[one.ref][i]):
					moved[one.kind] = moved.get(one.kind, 0) + 1
				# Nothing flies off: a part stays within an arm's length of where it was.
				if one.ref.nodes[i].transform.origin.distance_to(rests[one.ref][i].origin) > one.height * 0.75:
					loose.append("%s %s" % [one.kind, one.ref.nodes[i].name])
	note("%d creatures take %.2f ms a frame at worst" % [everyone.size(), slowest])
	check(broken == 0, "%d broken transforms in 10 frames" % broken)
	check(loose.is_empty(), "no part leaves its body %s" % [loose.slice(0, 6)])
	# The mule has no joints, and the goblins of old move by their skeletons.
	var still := kinds.filter(func(kind: String) -> bool: return not moved.has(kind) and kind != "veh_pack_mule_v4" and not folk._rigs[kind].clips)
	check(still.is_empty(), "every jointed model moves its parts %s" % [still])
	var goblin: Creatures.Creature = everyone.filter(func(one: Dictionary) -> bool: return one.kind == "goblin_aggressive_v2")[0].ref
	check(goblin.player != null and goblin.player.is_playing() and goblin.player.current_animation_position > 0.0, "the rigged goblins play \"%s\"" % goblin.clip)
	folk.reset()


func _check_spells(folk: Creatures) -> void:
	var at := Vector3(-700, 4, -700)
	folk.spawn("enemy_hex_hound_v4", at)
	folk.spawn("enemy_goblin_brute_v4", at + Vector3(2, 0, 0))
	folk.spawn("fauna_crystal_fox_v4", at + Vector3(0, 0, 2))
	folk.spawn("skeleton_sentinel_v4", at + Vector3(20, 0, 0))
	var fallen: Array[String] = []
	var note_fall := func(kind: String, _role: String, _pos: Vector3) -> void: fallen.append(kind)
	folk.creature_defeated.connect(note_fall)
	check(folk.snare_creatures_in_sphere(at, 4.0, 3.0) == 2 and folk.get_active_creatures().filter(func(one: Dictionary) -> bool: return one.snared).size() == 2,
		"a snare holds the two in reach, not the fox or the one far off")
	check(folk.damage_creatures_in_sphere(at, 4.0, 2) == 2, "a burst hurts the same two")
	var hound := folk.get_active_creatures()[0]
	check(hound.hp == hound.max_hp - 2, "the hound is down to %d of %d" % [hound.hp, hound.max_hp])
	check(folk.check_bolt_hit(at + Vector3.UP * 0.5, 5) and fallen == ["enemy_hex_hound_v4"], "a bolt fells it, and that is announced")
	check(not folk.check_bolt_hit(at + Vector3.UP * 30.0), "a bolt overhead hits nobody")
	for i in 60:
		folk.update_creatures(FRAME, at + Vector3(500, 0, 0), func(_x: float, _z: float) -> float: return 4.0, Layout.biome_at)
	check(folk.get_active_creatures().all(func(one: Dictionary) -> bool: return one.kind != "enemy_hex_hound_v4"), "the fallen are gone within a second")
	folk.creature_defeated.disconnect(note_fall)
	folk.reset()


func _check_fight(folk: Creatures) -> void:
	var at := Vector3(-700, 4, -700)
	var flat := func(_x: float, _z: float) -> float: return 4.0
	var log := {"blows": 0, "damage": 0.0, "telegraph": -1.0, "attack": -1.0, "clock": 0.0}
	folk.on_player_hit_fn = func(damage: float, _from: Vector3) -> void:
		log.blows += 1
		log.damage = damage
	folk.on_sound_fn = func(event: String, _kind: String, _pos: Vector3) -> void:
		if log.get(event, 0.0) == -1.0:
			log[event] = log.clock
	folk.spawn("enemy_voidglass_knight_v4", at + Vector3(8, 0, 0))
	folk.spawn("npc_alchemist_elder_v4", at + Vector3(-3, 0, 0))
	for i in 600:
		log.clock += FRAME
		folk.update_creatures(FRAME, at, flat, Layout.biome_at)
	check(log.blows > 0 and log.damage == 28.0 and folk.is_in_combat(), "a knight finds the player and lands %d blows in ten seconds" % log.blows)
	check(log.attack - log.telegraph >= 0.6, "each is announced %.2f s ahead" % (log.attack - log.telegraph))
	folk.on_player_hit_fn = Callable()
	folk.on_sound_fn = Callable()
	folk.reset()


## The real basin: go to every land and see who is there.
func _check_residents(folk: Creatures) -> void:
	folk.walkable_fn = Layout.is_walkable
	folk.water_fn = Layout.water_height_at
	var met := {}
	var most := 0
	var drowned := 0
	var astray := 0
	for place in Recipes.POIS:
		var at := Vector3(place.center.x, Layout.height_at(place.center.x, place.center.y), place.center.y)
		# Once round the land, then back to its middle.
		for way: Vector2 in [Vector2.LEFT, Vector2.RIGHT, Vector2.UP, Vector2.DOWN, Vector2.ZERO]:
			folk.populate(at + Vector3(way.x, 0.0, way.y) * 80.0, Layout.height_at, Layout.biome_at)
			for one in folk.get_active_creatures():
				met[one.kind] = true
		for i in 3:
			folk.update_creatures(FRAME, at, Layout.height_at, Layout.biome_at)
		var here := folk.get_active_creatures()
		most = maxi(most, here.size())
		for one in here:
			drowned += int(Layout.water_height_at(one.pos.x, one.pos.z) - Layout.height_at(one.pos.x, one.pos.z) > Layout.WADE + 0.05)
			astray += int(not one.pos.is_finite() or absf(one.pos.y - Layout.height_at(one.pos.x, one.pos.z)) > 1.0)
	var unmet := Creatures.ROSTER.keys().filter(func(kind: String) -> bool: return not met.has(kind))
	check(unmet.is_empty(), "a tour of the sixteen lands meets all %d kinds %s" % [Creatures.ROSTER.size(), unmet])
	check(drowned == 0 and astray == 0, "%d stand in deep water, %d off the ground" % [drowned, astray])
	note("%d awake at most" % most)
	folk.update_creatures(FRAME, Vector3(0, 900, 5000), Layout.height_at, Layout.biome_at)
	check(folk.get_active_creatures().is_empty(), "nobody is awake once the player is far away")


# Counting

## Nodes in and out of the tree. Scripts, shaders and textures stay cached on purpose.
func _census() -> Vector2i:
	return Vector2i(int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)), int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)))


func _leaks(before: Vector2i) -> String:
	var now := _census() - before
	return "(%d nodes and %d orphans left)" % [now.x, now.y]


func _settle_down() -> void:
	for i in 3:
		await process_frame


func title(text: String) -> void:
	print("\n", text)


func note(text: String) -> void:
	print("  --    ", text)


func check(ok: bool, text: String) -> void:
	checks += 1
	failures += int(not ok)
	print("  %s  %s" % ["ok  " if ok else "FAIL", text])
