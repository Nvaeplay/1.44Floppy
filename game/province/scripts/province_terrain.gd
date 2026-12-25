extends Node3D
## The province's ground: 100 chunks of 64 m, each a mesh with a collider made of the very
## same triangles. Heights come from province_relief, so anyone can ask for them without
## a scene.

const Data := preload("res://province/scripts/province_data.gd")
const Mats := preload("res://province/scripts/province_materials.gd")
const Relief := preload("res://province/scripts/province_relief.gd")

const QUADS := 16
const GROUND_LAYER := 1

var material: ShaderMaterial

var _chunks: Array[MeshInstance3D] = []
var _shapes: Array[CollisionShape3D] = []
var _active := PackedByteArray()
var _clock := 0.0


## Ground height, exactly as the mesh and collider have it.
static func sample_height(x: float, z: float) -> float:
	Relief.ensure()
	return Relief.sample(Relief.height, x, z)


## R road, G jungle, B bog, A cliff.
static func sample_biome_weights(x: float, z: float) -> Color:
	Relief.ensure()
	var c := Relief.corners(x, z)
	return Relief.cover[c[0]] * c[3] + Relief.cover[c[1]] * c[4] + Relief.cover[c[2]] * c[5]


## True where the water is too deep to wade. The bog and the fords are shallow.
static func is_in_deep_water(x: float, z: float) -> bool:
	Relief.ensure()
	var ground := Relief.sample(Relief.height, x, z)
	if Relief.sample(Relief.shore, x, z) < Relief.SHORE_REACH:
		return Relief.river_level(z) - ground > Relief.DEEP
	return Relief.sample(Relief.bog, x, z) < Relief.SHORE_REACH and Data.LEVEL_BOG - ground > Relief.DEEP


func _ready() -> void:
	build()


## Makes every chunk. Runs by itself on entering the tree; safe to call early or twice.
func build() -> void:
	if not _chunks.is_empty():
		return
	Relief.ensure()
	material = Mats.make_terrain_material()
	for cz in Data.CHUNKS:
		for cx in Data.CHUNKS:
			_add_chunk(cx, cz)


## Shows the chunks around a spot, solid ground included, and puts the rest to sleep.
func update_streaming(focus_pos: Vector3, active_radius_chunks := 3) -> void:
	build()
	var middle := chunk_of(focus_pos)
	for k in _chunks.size():
		var away := (Vector2i(k % Data.CHUNKS, k / Data.CHUNKS) - middle).abs()
		var on := maxi(away.x, away.y) <= active_radius_chunks
		if on == (_active[k] == 1):
			continue
		_active[k] = 1 if on else 0
		_chunks[k].visible = on
		_shapes[k].disabled = not on


static func chunk_of(at: Vector3) -> Vector2i:
	var cell := Vector2i(floori((at.x + Data.HALF) / Data.CHUNK_SIZE), floori((at.z + Data.HALF) / Data.CHUNK_SIZE))
	return cell.clampi(0, Data.CHUNKS - 1)


func active_chunk_count() -> int:
	return _active.count(1)


func set_reveal(amount: float) -> void:
	build()
	material.set_shader_parameter("reveal", clampf(amount, 0.0, 1.0))


func step(dt: float) -> void:
	build()
	_clock += dt
	material.set_shader_parameter("clock", _clock)


func _add_chunk(cx: int, cz: int) -> void:
	var middle := Vector3((cx + 0.5) * Data.CHUNK_SIZE - Data.HALF, 0.0, (cz + 0.5) * Data.CHUNK_SIZE - Data.HALF)
	var points := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	for row in QUADS + 1:
		for column in QUADS + 1:
			var i := cx * QUADS + column
			var j := cz * QUADS + row
			var v := j * Relief.N + i
			var p := Relief.spot(i, j)
			points.append(Vector3(p.x - middle.x, Relief.height[v], p.y - middle.z))
			normals.append(Relief.normal_at(i, j))
			colors.append(Relief.cover[v])
	for row in QUADS:
		for column in QUADS:
			var a := row * (QUADS + 1) + column
			var c := a + QUADS + 1
			indices.append_array([a, a + 1, c, a + 1, c + 1, c])

	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, material)

	var chunk := MeshInstance3D.new()
	chunk.name = "Ground"
	chunk.mesh = mesh

	var faces := PackedVector3Array()
	for index in indices:
		faces.append(points[index])
	var solid := ConcavePolygonShape3D.new()
	solid.set_faces(faces)
	var shape := CollisionShape3D.new()
	shape.name = "Shape"
	shape.shape = solid
	var body := StaticBody3D.new()
	body.name = "Body"
	body.collision_layer = GROUND_LAYER
	body.collision_mask = 0
	body.add_child(shape)

	var holder := Node3D.new()
	holder.name = "Chunk_%d_%d" % [cx, cz]
	holder.position = middle
	holder.add_child(chunk)
	holder.add_child(body)
	add_child(holder)
	_chunks.append(chunk)
	_shapes.append(shape)
	_active.append(1)
