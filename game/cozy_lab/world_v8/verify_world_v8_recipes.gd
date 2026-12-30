extends SceneTree
## Checks the World V8 recipes: 16 sound POIs, the 35-metre rule, scatter inside its budget and
## its spacing, spawns that keep to their tier, and which models are on disk. Then it counts
## triangles and draw calls from the GLB files themselves.
##   godot --headless --path game --script res://cozy_lab/world_v8/verify_world_v8_recipes.gd
##
## The counts are arithmetic on real files, not a measured frame rate. Headless draws nothing.

const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const LAYERS: Array[String] = ["canopy", "rocks", "undergrowth", "flowers", "forage"]
## Most hostiles alive at once, by threat tier.
const HOSTILES := {1: 4, 2: 10, 3: 12}
const LAYOUT := "res://cozy_lab/world_v8/world_v8_layout.gd"
const AUDIO := "res://cozy_lab/assets/audio/generated_wave2/"
## A part of the window this big is on screen at once: 94 degrees across, and some slack.
const ON_SCREEN := 0.35

var _checks := 0
var _fails := 0
var _costs := {}          ## asset -> Vector3i(triangles, surfaces, materials)
var _chunks := {}         ## Vector2i -> scatter


func _initialize() -> void:
	_check_assets()
	_check_pois()
	_check_pockets()
	_check_scatter()
	_check_spawns()
	_check_landmarks()
	_report_layout()
	_report_cost()
	print("\n%s: %d checks, %d failed" % ["ALL OK" if _fails == 0 else "FAILED", _checks, _fails])
	quit(1 if _fails > 0 else 0)


func check(good: bool, what: String) -> void:
	_checks += 1
	if not good:
		_fails += 1
		print("  FAIL ", what)


# Assets

func _check_assets() -> void:
	print("\n== Assets")
	var folders := {}
	var there := 0
	for key: String in Recipes.ASSETS:
		var row: Array = Recipes.ASSETS[key]
		check(row.size() == 3 and row[1] > 0.0 and row[2] > 0.0, "%s has a folder, a footprint and a height" % key)
		if not folders.has(row[0]):
			folders[row[0]] = Vector2i.ZERO
		var found := Recipes.on_disk(key)
		folders[row[0]] += Vector2i(int(found), 1)
		there += int(found)
		if found:
			_costs[key] = _read_cost(Recipes.asset_path(key))
			check(_costs[key].x > 0, "%s is a readable GLB" % key)
	var used := _used_assets()
	for key: String in used:
		check(Recipes.ASSETS.has(key), "%s is in ASSETS (used by %s)" % [key, used[key]])
	for key: String in Recipes.ASSETS:
		check(used.has(key), "%s is used somewhere" % key)
	for folder: String in folders:
		print("  %-44s %2d of %2d on disk" % [folder, folders[folder].x, folders[folder].y])
	print("  Referenced GLBs on disk: %d of %d (%d still to be built)" % [there, Recipes.ASSETS.size(), Recipes.ASSETS.size() - there])
	var missing: Array = Recipes.ASSETS.keys().filter(func(key: String) -> bool: return not Recipes.on_disk(key))
	if not missing.is_empty():
		print("  Not built yet: ", ", ".join(missing))

	var strays: Array[String] = []
	for root: String in ["models_v2", "models_v3", "models_v4_pack"]:
		for path in _glbs_under(Recipes.BASE + root):
			var key := path.get_file().get_basename()
			var folder := path.get_base_dir().get_file()
			if not Recipes.ASSETS.has(key) and not Recipes.NOT_DRESSING.has(folder) and not Recipes.NOT_DRESSING.has(key):
				strays.append(key)
	print("  GLBs on disk with no role yet: %d %s" % [strays.size(), ", ".join(strays)])


func _used_assets() -> Dictionary:
	var used := {Recipes.WAYSTONE_UPGRADE: "WAYSTONE_UPGRADE"}
	for place in Recipes.POIS:
		for row: Array in place.props + place.get("backdrop", []):
			used[row[0]] = place.id
		for key: String in place.interior:
			used[key] = place.id
		if place.prize != "":
			used[place.prize] = place.id
	for biome: String in Recipes.SPAWNS:
		for row: Array in Recipes.SPAWNS[biome]:
			used[row[0]] = biome
	for biome: String in Recipes.SCATTER:
		for layer: String in Recipes.SCATTER[biome]:
			for key: String in Recipes.SCATTER[biome][layer][3]:
				used[key] = biome
	for kind: String in Recipes.POCKETS:
		for row: Array in Recipes.POCKETS[kind]:
			used[row[0]] = kind
	for row in Recipes.WAYSTONE_PAD:
		used[row[0]] = "WAYSTONE_PAD"
	for mark in Recipes.LANDMARKS:
		used[mark.asset] = mark.name
	for key: String in Recipes.SPANS.values() + Recipes.LAMPS.keys():
		used[key] = "SPANS or LAMPS"
	return used


# Places

func _check_pois() -> void:
	print("\n== POIs")
	check(Recipes.POIS.size() == 16, "16 POIs")
	var ids := {}
	var biomes := {}
	var props := 0
	for place in Recipes.POIS:
		ids[place.id] = true
		biomes[place.biome] = true
		var middle: Vector2 = place.center
		var edge := maxf(absf(middle.x), absf(middle.y)) + float(place.radius)
		check(middle.is_finite() and edge <= Recipes.HALF, "%s lies inside the world" % place.id)
		check(place.core > 0.0 and place.core < place.radius and place.radius <= 80.0, "%s has a sound core and radius" % place.id)
		check(place.gap > 0.0 and place.min_spacing > 0.0 and place.tier in [1, 2, 3], "%s has a gap, a spacing and a tier" % place.id)
		check(place.name != "" and place.mood != "", "%s has a name and a mood" % place.id)
		check(FileAccess.file_exists(AUDIO + "music/%s.mp3" % place.bed) or FileAccess.file_exists(AUDIO + "sfx/%s.mp3" % place.bed),
			"%s's sound bed %s exists" % [place.id, place.bed])
		var nearest := INF
		for other in Recipes.POIS:
			if other.id != place.id:
				nearest = minf(nearest, middle.distance_to(other.center))
				check(middle.distance_to(other.center) > float(place.radius) + float(other.radius), "%s clears %s" % [place.id, other.id])
		check(nearest >= place.min_spacing, "%s is %.0f m from its neighbour, needs %.0f" % [place.id, nearest, place.min_spacing])

		var laid := Recipes.lay_out(place.props, middle)
		props += laid.size()
		check(laid.size() >= 12, "%s has a dozen props or more" % place.id)
		_check_spacing(laid, place.gap, place.id)
		for prop in laid:
			check(prop.at.distance_to(middle) + prop.foot <= place.radius + 0.01, "%s keeps %s inside its radius" % [place.id, prop.asset])
			# Roads leave straight for a while. Arches are meant to stand over them.
			var off: Vector2 = prop.at - middle
			if off.length() > 1.0 and off.length() < 14.0 and prop.asset != "kit_sanctuary_arch_gate_v4":
				for bearing: float in place.roads:
					var way := Vector2(sin(deg_to_rad(bearing)), -cos(deg_to_rad(bearing)))
					check(off.dot(way) <= 0.0 or absf(off.cross(way)) >= prop.foot + 0.6, "%s: %s stands off the road at %d" % [place.id, prop.asset, int(bearing)])
		var lights := Recipes.lamps(laid)
		check(lights.any(func(lamp: Dictionary) -> bool: return Recipes.is_amber(lamp.color)), "%s has an amber lamp" % place.id)
		var built := laid.filter(func(prop: Dictionary) -> bool: return Recipes.on_disk(prop.asset)).size()
		check(built >= 10, "%s stands up with today's models" % place.id)
		print("  %-22s %-30s (%5.0f, %5.0f) r %2.0f  tier %d  neighbour %3.0f m  props %2d (%2d built)  lamps %d" % [place.id, place.name,
			middle.x, middle.y, place.radius, place.tier, nearest, laid.size(), built, lights.size()])
	check(ids.size() == 16 and biomes.size() == 16, "ids and biomes are each used once")
	for table: Dictionary in [Recipes.SCATTER, Recipes.SPAWNS, Recipes.BIOME_POCKETS]:
		check(table.size() == 16 and biomes.keys().all(func(biome: String) -> bool: return table.has(biome)), "every table covers the 16 biomes")
	print("  %d props in all" % props)


func _check_spacing(laid: Array[Dictionary], gap: float, title: String) -> void:
	for a in laid.size():
		for b in range(a + 1, laid.size()):
			var air: float = laid[a].at.distance_to(laid[b].at) - laid[a].foot - laid[b].foot
			check(air >= gap - 0.06, "%s: %s and %s are %.2f m apart, need %.2f" % [title, laid[a].asset, laid[b].asset, air, gap])


# Pockets

func _check_pockets() -> void:
	print("\n== The 35-metre rule")
	check(Recipes.POCKET_STEP / sqrt(3.0) + Recipes.POCKET_NUDGE <= Recipes.POCKET_RULE, "the honeycomb keeps the rule by itself")
	for kind: String in Recipes.POCKETS:
		var laid := Recipes.lay_out(Recipes.POCKETS[kind], Vector2.ZERO)
		check(Recipes.lamps(laid).any(func(lamp: Dictionary) -> bool: return Recipes.is_amber(lamp.color)), "%s has an amber lamp" % kind)
		_check_spacing(laid, 0.0, kind)
		for prop in laid:
			check(prop.at.length() + prop.foot <= Recipes.POCKET_SPREAD + 0.01, "%s: %s keeps to the pocket" % [kind, prop.asset])
	_check_spacing(Recipes.lay_out(Recipes.WAYSTONE_PAD, Vector2.ZERO).filter(func(prop: Dictionary) -> bool: return prop.asset != "vfx_waystone_rune_ring_v4"), 0.0, "waystone pad")

	var world := Rect2(-Recipes.HALF, -Recipes.HALF, Recipes.HALF * 2.0, Recipes.HALF * 2.0)
	var all := Recipes.pocket_anchors(world.grow(60.0))
	var warm := PackedVector2Array()
	var inside := 0
	for anchor in all:
		if Recipes.pocket_is_free(anchor):
			warm.append(anchor)
			inside += int(world.has_point(anchor))
	for place in Recipes.POIS:
		for lamp in Recipes.lamps(Recipes.lay_out(place.props, place.center)):
			if Recipes.is_amber(lamp.color):
				warm.append(lamp.at)
	var tiled := 0
	for z in 25:
		for x in 25:
			tiled += Recipes.pocket_anchors(Recipes.chunk_area(Vector2i(x, z))).size()
	check(tiled == Recipes.pocket_anchors(world).size(), "chunks share the pockets out without loss or repeat")

	# Lamps by square, so that a spot only asks those that could be near enough.
	var squares := {}
	for lamp in warm:
		var square := Vector2i((lamp / Recipes.POCKET_RULE).floor())
		if not squares.has(square):
			squares[square] = PackedVector2Array()
		squares[square].append(lamp)
	var worst := 0.0
	var worst_at := Vector2.ZERO
	var spots := 0
	var dark: Array[Vector2] = []
	for z in range(-798, 800, 6):
		for x in range(-798, 800, 6):
			var at := Vector2(x, z)
			if _in_mass(at):
				continue
			spots += 1
			var least := INF
			var home := Vector2i((at / Recipes.POCKET_RULE).floor())
			for j in range(-2, 3):
				for i in range(-2, 3):
					for lamp: Vector2 in squares.get(home + Vector2i(i, j), PackedVector2Array()):
						least = minf(least, lamp.distance_squared_to(at))
			if least > Recipes.POCKET_RULE * Recipes.POCKET_RULE:
				dark.append(at)
			if least > worst:
				worst = least
				worst_at = at
	check(dark.is_empty(), "no spot is more than 35 m from an amber lamp: %d are, such as %s" % [dark.size(), dark.slice(0, 12)])
	print("  %d roadside pockets, %.2f to a chunk. Farthest of %d spots from an amber lamp: %.1f m at %s" % [inside, inside / 625.0, spots, sqrt(worst), worst_at])


func _in_mass(at: Vector2) -> bool:
	for place in Recipes.POIS:
		for solid: Vector3 in place.get("keep_out", []):
			if at.distance_to(Vector2(solid.x, solid.y)) < solid.z:
				return true
	return false


# Scatter

func _check_scatter() -> void:
	print("\n== Scatter over all 625 chunks")
	for biome: String in Recipes.SCATTER:
		for layer in LAYERS:
			var rule: Array = Recipes.SCATTER[biome][layer]
			check(rule.size() == 6 and rule[2] > 0.0 and rule[2] <= rule[0] and rule[1] > 0.0 and rule[1] <= 1.0 and rule[4] <= rule[5],
				"%s %s has a sound rule" % [biome, layer])
			check(rule[3].keys().any(Recipes.on_disk), "%s %s has a model on disk" % [biome, layer])
	var began := Time.get_ticks_msec()
	var most := {}
	var sums := {}
	var land := {}
	for z in 25:
		for x in 25:
			var chunk := Vector2i(x, z)
			var biome := Recipes.biome_near(Recipes.chunk_area(chunk).get_center())
			land[biome] = land.get(biome, 0) + 1
			_chunks[chunk] = Recipes.scatter_chunk(biome, chunk)
			for layer in LAYERS:
				var count := 0
				for rows: PackedVector4Array in _chunks[chunk][layer].values():
					count += rows.size()
				most[layer] = maxi(most.get(layer, 0), count)
				sums[layer] = sums.get(layer, 0) + count
	var spent := Time.get_ticks_msec() - began
	for layer in LAYERS:
		check(most[layer] <= Recipes.CHUNK_BUDGET[layer], "%s: at most %d in a chunk, budget %d" % [layer, most[layer], Recipes.CHUNK_BUDGET[layer]])
		print("  %-12s most %3d of %3d, mean %5.1f, %6d in the world" % [layer, most[layer], Recipes.CHUNK_BUDGET[layer], sums[layer] / 625.0, sums[layer]])
	print("  %.1f ms a chunk on this machine, in GDScript. Chunks by biome: %s" % [spent / 625.0, land])
	check(land.size() == 16, "every biome owns a chunk")
	var again := Recipes.scatter_chunk(Recipes.biome_near(Recipes.chunk_area(Vector2i(4, 9)).get_center()), Vector2i(4, 9))
	check(again == _chunks[Vector2i(4, 9)], "the same chunk grows the same way twice")

	# One biome over a 3 x 3 block, so that seams count too.
	for biome: String in Recipes.SCATTER:
		for layer in LAYERS:
			var spots := PackedVector2Array()
			for z in range(2, 5):
				for x in range(5, 8):
					for rows: PackedVector4Array in Recipes.scatter_chunk(biome, Vector2i(x, z))[layer].values():
						for row in rows:
							spots.append(Vector2(row.x, row.y))
			spots.sort()      # by x, so the search stops once x alone is too far
			var least := INF
			for a in spots.size():
				for b in range(a + 1, spots.size()):
					var over := spots[b].x - spots[a].x
					if over * over >= least:
						break
					least = minf(least, spots[a].distance_squared_to(spots[b]))
			check(sqrt(least) >= Recipes.SCATTER[biome][layer][2] - 0.01, "%s %s keeps its gap over seams: %.2f m" % [biome, layer, sqrt(least)])


# Life

func _check_spawns() -> void:
	print("\n== Spawns")
	var bosses := {}
	for place in Recipes.POIS:
		var hostile := 0
		var line: Array[String] = []
		for row: Array in Recipes.SPAWNS[place.biome]:
			check(row[1] in ["hostile", "boss", "neutral", "friend", "fauna"] and row[2] > 0 and row[3] < row[4], "%s: %s has a sound row" % [place.biome, row[0]])
			line.append("%s x%d" % [row[0].trim_suffix("_v4").trim_suffix("_v2"), row[2]])
			if row[1] == "hostile":
				hostile += row[2]
			elif row[1] == "boss":
				check(not bosses.has(row[0]) and row[2] == 1, "%s lives in one place only" % row[0])
				check(place.tier > 1, "%s keeps out of Hearthlight" % row[0])
				bosses[row[0]] = place.biome
		check(hostile <= HOSTILES[place.tier], "%s: %d hostiles for tier %d" % [place.biome, hostile, place.tier])
		check((hostile > 0) != (place.biome == "sanctuary"), "%s: only Sanctuary is without danger" % place.biome)
		print("  %-18s tier %d, hostiles %2d: %s" % [place.biome, place.tier, hostile, ", ".join(line)])


func _check_landmarks() -> void:
	print("\n== Landmarks (24 pixels tall on a 1080-line screen)")
	for mark in Recipes.LANDMARKS:
		var height: float = Recipes.ASSETS[mark.asset][2]
		check(mark.top >= 20.0 and Rect2(-800, -800, 1600, 1600).has_point(mark.at), "%s is tall and on the map" % mark.name)
		print("  %-22s wanted %3.0f m, reads from %4.0f m. Model is %4.1f m (needs x%.1f), reads from %4.0f m" % [mark.name, mark.top,
			Recipes.read_distance(mark.top), height, mark.top / height, Recipes.read_distance(height)])


# The terrain prototype

## Only reports: the hubs there are another map's business. Its biomes must have a scatter here.
func _report_layout() -> void:
	if not FileAccess.file_exists(LAYOUT):
		return
	print("\n== Against world_v8_layout.gd")
	var lands: Array = load(LAYOUT).get_script_constant_map().get("BIOMES", [])
	var far := 0
	for land: Dictionary in lands:
		var key := Recipes.biome_key(land.id)
		check(Recipes.SCATTER.has(key), "%s has a scatter table" % land.id)
		var gap: float = Recipes.poi(key).center.distance_to(land.center) if Recipes.SCATTER.has(key) else INF
		far += int(gap > 40.0)
		print("  %-20s dressed as %-18s hubs %4.0f m apart" % [land.id, key, gap])
	print("  %d of %d hubs are more than 40 m from the cartography's" % [far, lands.size()])


# Cost

## Triangles and draw calls round each hub: as the loader draws GLBs today, and by the tier plan.
func _report_cost() -> void:
	print("\n== Whole 5 x 5 window round each hub, dressing only (no terrain, units or shadows)")
	print("  %-18s %12s %12s %12s %8s %8s" % ["", "no LODs", "tier plan", "on screen", "draws", "merged"])
	var tiers := Recipes.TIERS
	var worst := Vector3.ZERO
	for place in Recipes.POIS:
		var eye: Vector2 = place.center
		var home := Vector2i(((eye + Vector2(800, 800)) / Recipes.CHUNK).floor())
		var full := 0.0
		var planned := 0.0
		var near := {}
		var far := {}
		var things: Array[Array] = []      # asset, place, undergrowth range
		for z in range(maxi(home.y - 2, 0), mini(home.y + 3, 25)):
			for x in range(maxi(home.x - 2, 0), mini(home.x + 3, 25)):
				var chunk := Vector2i(x, z)
				var scatter: Dictionary = _chunks[chunk]
				for layer: String in scatter:
					var reach: float = tiers.mid_to
					if layer == "undergrowth":
						reach = tiers.hero_to
					elif layer in ["flowers", "forage"]:
						reach = tiers.flowers_to
					for key: String in scatter[layer]:
						for row: Vector4 in scatter[layer][key]:
							things.append([key, Vector2(row.x, row.y), reach])
				for anchor in Recipes.pocket_anchors(Recipes.chunk_area(chunk)):
					if Recipes.pocket_is_free(anchor):
						for prop in Recipes.pocket_props(anchor, Recipes.biome_near(anchor)):
							things.append([prop.asset, prop.at, tiers.mid_to])
		for prop in Recipes.lay_out(place.props, eye):
			things.append([prop.asset, prop.at, tiers.mid_to])
		for thing in things:
			var key: String = thing[0]
			if not _costs.has(key):
				continue
			var at: Vector2 = thing[1]
			var cell := (at / float(tiers.cell)).floor()
			var square := Rect2(cell * float(tiers.cell), Vector2.ONE * float(tiers.cell))
			var away := eye.distance_to(eye.clamp(square.position, square.end))
			var cost: Vector3i = _costs[key]
			full += cost.x
			if away > thing[2]:
				continue
			if away <= tiers.hero_to:
				planned += cost.x * (1.0 if away <= tiers.full_to else tiers.hero_share)
				near[[key, cell]] = cost
			else:
				planned += cost.x * float(tiers.mid_share)
				far[[key, (at / Recipes.CHUNK).floor()]] = true
		var raw := far.size()
		var merged := far.size()
		for cost: Vector3i in near.values():
			raw += cost.y
			merged += cost.z
		print("  %-18s %12s %12s %12s %8d %8d" % [place.biome, _millions(full), _millions(planned), _millions(planned * ON_SCREEN),
			roundi(raw * ON_SCREEN), roundi(merged * ON_SCREEN)])
		worst = worst.max(Vector3(full, planned * ON_SCREEN, merged * ON_SCREEN))
	print("  Worst: %s without LODs. By plan, on screen: %s and %d draws" % [_millions(worst.x), _millions(worst.y), roundi(worst.z)])
	check(worst.y <= 2.5e6, "the tier plan stays under 2.5 M triangles on screen")


func _millions(count: float) -> String:
	return "%.2f M" % (count / 1e6)


## Triangles, surfaces and different materials of a GLB, read from its header.
func _read_cost(path: String) -> Vector3i:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null or file.get_32() != 0x46546C67:
		return Vector3i.ZERO
	file.seek(12)
	var length := file.get_32()
	file.seek(20)
	var doc: Variant = JSON.parse_string(file.get_buffer(length).get_string_from_utf8())
	if not doc is Dictionary:
		return Vector3i.ZERO
	var triangles := 0
	var surfaces := 0
	var paints := {}
	for mesh: Dictionary in doc.get("meshes", []):
		for part: Dictionary in mesh.primitives:
			var accessor: int = part.get("indices", part.attributes.POSITION)
			triangles += int(doc.accessors[accessor].count) / 3
			surfaces += 1
			paints[part.get("material", -1)] = true
	return Vector3i(triangles, surfaces, paints.size())


func _glbs_under(folder: String) -> Array[String]:
	var out: Array[String] = []
	for name in DirAccess.get_files_at(folder):
		if name.ends_with(".glb"):
			out.append(folder.path_join(name))
	for name in DirAccess.get_directories_at(folder):
		out.append_array(_glbs_under(folder.path_join(name)))
	return out
