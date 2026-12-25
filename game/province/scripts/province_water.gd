extends Node3D
## The province's water: river, lake, lagoon and bog as flat sheets cut from the terrain's
## own grid, and two falls where the river drops a level. What each vertex carries is
## listed at the top of province_water.gdshader.

const Data := preload("res://province/scripts/province_data.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Relief := preload("res://province/scripts/province_relief.gd")

const QUADS := 16
## Half the width of a fall. Its torn sides sink into the banks.
const FALL_HALF := 10.0
## How far the water flies out before it lands, and how much the middle leads the sides.
const FALL_THROW := 3.6
const FALL_BOW := 1.4
const FALL_COLUMNS := 20
const FALL_ROWS := 12
const SPLASH_RADII := Vector2(11.0, 5.5)
const SPLASH_SEGMENTS := 32
const SPLASH_RINGS := 4
## Water this near a fall is churned up.
const CHURN_REACH := 18.0

## Every material the water uses, for the reveal.
var materials: Array[ShaderMaterial] = []

var _sheets: Array[MeshInstance3D] = []
var _homes: Array[Vector2i] = []
var _clock := 0.0


func _ready() -> void:
	build()


## Makes all the water. Runs by itself on entering the tree; safe to call early or twice.
func build() -> void:
	if not materials.is_empty():
		return
	Relief.ensure()
	var river := Mats.make_water_material()
	var mire := Mats.make_water_material({"murk": 1.0, "flow_speed": 0.35})
	var fall := Mats.make_water_material({"is_waterfall": 1.0})
	var splash := Mats.make_water_material({"is_splash": 1.0})
	# Falls and foam always draw over the flat water behind them.
	fall.render_priority = 1
	splash.render_priority = 2
	materials = [river, mire, fall, splash]

	for cz in Data.CHUNKS:
		for cx in Data.CHUNKS:
			_add_flat("River_%d_%d" % [cx, cz], cx, cz, false, river)
			_add_flat("Bog_%d_%d" % [cx, cz], cx, cz, true, mire)
	_add_fall("Upper", Data.UPPER_FALL, Data.LEVEL_UPPER, Data.LEVEL_CENTRAL, fall, splash)
	_add_fall("Lower", Data.LOWER_FALL, Data.LEVEL_CENTRAL, Data.LEVEL_LAGOON, fall, splash)


func set_reveal(amount: float) -> void:
	build()
	for m in materials:
		m.set_shader_parameter("reveal", clampf(amount, 0.0, 1.0))


func step(dt: float) -> void:
	build()
	_clock += dt
	for m in materials:
		m.set_shader_parameter("clock", _clock)


## Shows only the water around a spot. Keeps step with ProvinceTerrain's chunks.
func update_streaming(focus_pos: Vector3, active_radius_chunks := 3) -> void:
	build()
	var middle := _chunk_of(focus_pos.x, focus_pos.z)
	for k in _sheets.size():
		var away := (_homes[k] - middle).abs()
		_sheets[k].visible = maxi(away.x, away.y) <= active_radius_chunks


func triangle_count() -> int:
	build()
	var total := 0
	for sheet in _sheets:
		total += (sheet.mesh as ArrayMesh).surface_get_array_index_len(0) / 3
	return total


static func _chunk_of(x: float, z: float) -> Vector2i:
	var cell := Vector2i(floori((x + Data.HALF) / Data.CHUNK_SIZE), floori((z + Data.HALF) / Data.CHUNK_SIZE))
	return cell.clampi(0, Data.CHUNKS - 1)


## One chunk of river or bog: every grid cell that has water standing on some corner.
func _add_flat(title: String, cx: int, cz: int, is_bog: bool, m: ShaderMaterial) -> void:
	var shore := Relief.bog if is_bog else Relief.shore
	var middle := Vector2(cx + 0.5, cz + 0.5) * Data.CHUNK_SIZE - Vector2(Data.HALF, Data.HALF)
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var made := {}
	for row in QUADS:
		for column in QUADS:
			var i := cx * QUADS + column
			var j := cz * QUADS + row
			# A cell belongs to the body its middle lies in, so levels part along the falls.
			var level := Data.LEVEL_BOG if is_bog else Relief.river_level(Relief.spot(i, j).y + Relief.CELL * 0.5)
			var a := j * Relief.N + i
			var wet := false
			for v: int in [a, a + 1, a + Relief.N, a + Relief.N + 1]:
				wet = wet or (shore[v] < Relief.SHORE_REACH and Relief.height[v] < level)
			if not wet:
				continue
			for v: int in [a, a + 1, a + Relief.N, a + 1, a + Relief.N + 1, a + Relief.N]:
				var key := Vector2(v, level)
				if not made.has(key):
					made[key] = made.size()
					_add_flat_point(tool, v, level, middle, is_bog)
				tool.add_index(made[key])
	if made.is_empty():
		return
	_add_sheet(title, tool, m, Vector3(middle.x, 0.0, middle.y))


func _add_flat_point(tool: SurfaceTool, v: int, level: float, middle: Vector2, is_bog: bool) -> void:
	var p := Relief.spot(v % Relief.N, v / Relief.N)
	var push := Vector2(0.8, 0.6) if is_bog else Relief.flow[v]
	var churn := 0.0
	if not is_bog:
		for lip: Vector2 in [Data.UPPER_FALL, Data.LOWER_FALL]:
			# Boiling at the foot, only ruffled above the crest.
			var foot := lip + Vector2(0.0, FALL_THROW)
			var strength := 0.5 if Relief.river_level(lip.y) == level else 1.0
			churn = maxf(churn, strength * (1.0 - smoothstep(4.0, CHURN_REACH, p.distance_to(foot))))
	tool.set_normal(Vector3.UP)
	tool.set_color(Color(push.x * 0.5 + 0.5, push.y * 0.5 + 0.5, 0.0))
	tool.set_uv(Vector2(Relief.bog[v] if is_bog else Relief.shore[v], p.x if is_bog else Relief.along[v]))
	tool.set_uv2(Vector2(level - Relief.height[v], churn))
	tool.add_vertex(Vector3(p.x - middle.x, level, p.y - middle.y))


## A curved sheet falling south from `lip`, and the foam where it lands.
func _add_fall(title: String, lip: Vector2, top: float, bottom: float, fall: ShaderMaterial, splash: ShaderMaterial) -> void:
	var home := Vector3(lip.x, bottom, lip.y)
	var drop := top - bottom
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for row in FALL_ROWS + 1:
		var t := float(row) / FALL_ROWS
		for column in FALL_COLUMNS + 1:
			var across := float(column) / FALL_COLUMNS
			var side := across * 2.0 - 1.0
			var throw := (FALL_THROW + FALL_BOW * (1.0 - side * side)) * t
			# Starts a hair above the river and ends a little under the pool.
			tool.set_normal(Vector3(side * 0.3, t, 1.0).normalized())
			tool.set_uv(Vector2(across, t))
			tool.add_vertex(Vector3(side * FALL_HALF, 0.04 + drop - (drop + 0.3) * t * t, throw - 0.3 * (1.0 - t)))
	_add_grid(tool, FALL_ROWS, FALL_COLUMNS)
	_add_sheet(title + "Fall", tool, fall, home)

	tool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for ring in SPLASH_RINGS + 1:
		# A small hole in the middle keeps the triangles from pinching.
		var out_from := lerpf(0.06, 1.0, float(ring) / SPLASH_RINGS)
		for segment in SPLASH_SEGMENTS + 1:
			var turn := float(segment) / SPLASH_SEGMENTS
			var spoke := Vector2.from_angle(turn * TAU) * SPLASH_RADII * out_from
			tool.set_normal(Vector3.UP)
			tool.set_uv(Vector2(turn, out_from))
			tool.add_vertex(Vector3(spoke.x, 0.06, spoke.y))
	_add_grid(tool, SPLASH_RINGS, SPLASH_SEGMENTS)
	_add_sheet(title + "Splash", tool, splash, home + Vector3(0.0, 0.0, FALL_THROW + FALL_BOW * 0.5))


static func _add_grid(tool: SurfaceTool, rows: int, columns: int) -> void:
	for row in rows:
		for column in columns:
			var a := row * (columns + 1) + column
			var c := a + columns + 1
			for index: int in [a, a + 1, c, a + 1, c + 1, c]:
				tool.add_index(index)


func _add_sheet(title: String, tool: SurfaceTool, m: ShaderMaterial, at: Vector3) -> void:
	var sheet := MeshInstance3D.new()
	sheet.name = title
	sheet.mesh = tool.commit()
	sheet.material_override = m
	sheet.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	sheet.position = at
	add_child(sheet)
	_sheets.append(sheet)
	_homes.append(_chunk_of(at.x, at.z))
