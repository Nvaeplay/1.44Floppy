extends RefCounted
## The lie of the land as plain numbers: height, ground cover, rivers and roads on one
## 4 m grid. Worked out once, the same every run, and shared by the terrain and the water.
## Steps run in order and later ones win: hills, pads, bog, roads, rivers, then the exact
## pads, bridge ends and fords, and last the cliffs around the edge.

const Data := preload("res://province/scripts/province_data.gd")

## Grid points along one side.
const N := 161
const CELL := Data.CELL
const HALF := Data.HALF

const SEED := 1440
## Steepest road, as a tangent. About 18 degrees; crossing the grid adds a little.
const ROAD_GRADE := 0.325
const ROAD_FULL := 6.0
const ROAD_FADE := 14.0
const FORD_DEPTH := 0.3
const RIVER_DEPTH := 2.4
## Water counts as deep past this, and only near a river, lake or bog.
const DEEP := 0.9
const SHORE_REACH := 6.0
const RIM_HEIGHT := 27.0
const FAR := 1000.0

static var height := PackedFloat32Array()
## R road, G jungle, B bog, A cliff.
static var cover := PackedColorArray()
## Metres past the nearest river bank, negative in the water.
static var shore := PackedFloat32Array()
## The same for the bog.
static var bog := PackedFloat32Array()
## Metres downstream, and the direction the river runs.
static var along := PackedFloat32Array()
static var flow := PackedVector2Array()

static var _road := PackedFloat32Array()
static var _road_height := PackedFloat32Array()


static func ensure() -> void:
	if not height.is_empty():
		return
	_trace_rivers()
	_trace_bog()
	_raise_hills()
	_ease_pads()
	_sink_bog()
	_grade_roads()
	_carve_rivers()
	_stamp_pads()
	_stamp_bridge_ends()
	_lay_fords()
	_raise_rim()
	_paint_cover()


static func spot(i: int, j: int) -> Vector2:
	return Vector2(i * CELL - HALF, j * CELL - HALF)


## Level of the river body that owns this z line.
static func river_level(z: float) -> float:
	if z <= Data.UPPER_FALL.y:
		return Data.LEVEL_UPPER
	return Data.LEVEL_CENTRAL if z <= Data.LOWER_FALL.y else Data.LEVEL_LAGOON


## Upward normal of the grid at a point, smooth across cells.
static func normal_at(i: int, j: int) -> Vector3:
	var row := j * N
	var west := height[row + maxi(i - 1, 0)]
	var east := height[row + mini(i + 1, N - 1)]
	var north := height[maxi(j - 1, 0) * N + i]
	var south := height[mini(j + 1, N - 1) * N + i]
	return Vector3(west - east, 2.0 * CELL, north - south).normalized()


## The three grid points around a spot and their shares, on the same triangles as the mesh.
## Returns [index, index, index, share, share, share].
static func corners(x: float, z: float) -> Array:
	var gx := clampf((x + HALF) / CELL, 0.0, N - 1.0)
	var gz := clampf((z + HALF) / CELL, 0.0, N - 1.0)
	var i := mini(int(gx), N - 2)
	var j := mini(int(gz), N - 2)
	var fx := gx - i
	var fz := gz - j
	var a := j * N + i
	if fx + fz <= 1.0:
		return [a, a + 1, a + N, 1.0 - fx - fz, fx, fz]
	return [a + N + 1, a + N, a + 1, fx + fz - 1.0, 1.0 - fx, 1.0 - fz]


static func sample(field: PackedFloat32Array, x: float, z: float) -> float:
	var c := corners(x, z)
	return field[c[0]] * c[3] + field[c[1]] * c[4] + field[c[2]] * c[5]


static func _noise(offset: int, wavelength: float, octaves := 1) -> FastNoiseLite:
	var n := FastNoiseLite.new()
	n.seed = SEED + offset
	n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	n.frequency = 1.0 / wavelength
	n.fractal_type = FastNoiseLite.FRACTAL_FBM if octaves > 1 else FastNoiseLite.FRACTAL_NONE
	n.fractal_octaves = octaves
	return n


# Rivers

static func _trace_rivers() -> void:
	shore.resize(N * N)
	shore.fill(FAR)
	along.resize(N * N)
	flow.resize(N * N)
	var run := _trace(Data.RIVER_UPPER, 0.0, 1.0)
	var fork := _trace(Data.RIVER_HEAD, run, 1.0)
	var lake := _trace(Data.RIVER_EAST, fork, 1.0)
	# Both arms reach the lake at the same count, so the ripples join up.
	_trace(Data.RIVER_WEST, fork, (lake - fork) / _length(Data.RIVER_WEST))
	run = _trace(Data.RIVER_OUTFLOW, lake, 1.0)
	_trace(Data.LAGOON, run, 1.0)
	_soften_flow()


## Marks every grid point near one channel. Returns the count downstream of its end.
static func _trace(channel: Array[Vector3], start: float, stretch: float) -> float:
	var line := _curve(channel)
	var run := start
	for k in line.size() - 1:
		var a := line[k]
		var b := line[k + 1]
		var from := Vector2(a.x, a.y)
		var step := Vector2(b.x, b.y) - from
		var length := step.length()
		if length < 0.001:
			continue
		var reach := maxf(a.z, b.z) + 34.0
		for j in _span(minf(a.y, b.y) - reach, maxf(a.y, b.y) + reach):
			for i in _span(minf(a.x, b.x) - reach, maxf(a.x, b.x) + reach):
				var p := spot(i, j)
				var t := clampf((p - from).dot(step) / (length * length), 0.0, 1.0)
				var past := p.distance_to(from + step * t) - lerpf(a.z, b.z, t)
				var v := j * N + i
				if past < shore[v]:
					shore[v] = past
					along[v] = run + length * t * stretch
					flow[v] = step / length
		run += length * stretch
	return run


static func _length(channel: Array[Vector3]) -> float:
	var line := _curve(channel)
	var total := 0.0
	for k in line.size() - 1:
		total += Vector2(line[k].x, line[k].y).distance_to(Vector2(line[k + 1].x, line[k + 1].y))
	return total


## A smooth line through the points, in steps of about 4 m.
static func _curve(points: Array[Vector3]) -> Array[Vector3]:
	var line: Array[Vector3] = []
	for k in points.size() - 1:
		var a := points[k]
		var b := points[k + 1]
		var before := points[k - 1] if k > 0 else a * 2.0 - b
		var after := points[k + 2] if k + 2 < points.size() else b * 2.0 - a
		var steps := maxi(ceili(Vector2(a.x, a.y).distance_to(Vector2(b.x, b.y)) / 4.0), 1)
		for s in steps:
			line.append(a.cubic_interpolate(b, before, after, float(s) / steps))
	line.append(points[-1])
	return line


## Grid lines between two coordinates.
static func _span(low: float, high: float) -> PackedInt32Array:
	return PackedInt32Array(range(maxi(ceili((low + HALF) / CELL), 0), mini(floori((high + HALF) / CELL), N - 1) + 1))


static func _soften_flow() -> void:
	for turn in 4:
		var old_flow := flow.duplicate()
		var old_along := along.duplicate()
		for j in range(1, N - 1):
			for i in range(1, N - 1):
				var v := j * N + i
				if shore[v] > SHORE_REACH:
					continue
				var push := old_flow[v] * 2.0
				var run := old_along[v] * 2.0
				var share := 2.0
				for near: int in [v - 1, v + 1, v - N, v + N]:
					if shore[near] <= SHORE_REACH + CELL:
						push += old_flow[near]
						run += old_along[near]
						share += 1.0
				flow[v] = push / share
				along[v] = run / share


static func _trace_bog() -> void:
	var mire: Vector2 = Data.get_poi("blightmire").center
	var coven: Vector2 = Data.get_poi("stilt_coven").center
	bog.resize(N * N)
	for j in N:
		for i in N:
			var p := spot(i, j)
			bog[j * N + i] = minf(p.distance_to(mire) - 62.0, p.distance_to(coven) - 40.0)


# Hills and pads

static func _raise_hills() -> void:
	var hills := _noise(0, 85.0, 3)
	var shelves := _noise(1, 120.0)
	var pads := _pads()
	height.resize(N * N)
	for j in N:
		for i in N:
			var v := j * N + i
			var p := spot(i, j)
			var total := 0.0
			var shares := 0.0
			for pad: Vector4 in pads:
				var d := p.distance_squared_to(Vector2(pad.x, pad.y)) + 900.0
				var w := 1.0 / (d * d)
				total += pad.z * w
				shares += w
			var h := total / shares + 1.5 + hills.get_noise_2dv(p) * 7.0
			# Some slopes break into 3 m shelves with a steep lip.
			var step := floorf(h / 3.0)
			var shelf := (step + smoothstep(0.62, 1.0, h / 3.0 - step)) * 3.0
			h = lerpf(h, shelf, smoothstep(0.05, 0.35, shelves.get_noise_2dv(p)) * 0.8)
			h = clampf(h, 3.0, 17.0)
			# Riverbanks always stand clear of the water.
			var bank := river_level(p.y) + 2.0
			height[v] = maxf(h, lerpf(bank, h, smoothstep(18.0, 32.0, shore[v])))


## Pads and waystones as (x, z, height, flat radius).
static func _pads() -> Array[Vector4]:
	var pads: Array[Vector4] = []
	for p in Data.POIS:
		pads.append(Vector4(p.center.x, p.center.y, p.pad_y, p.flat_r))
	for w in Data.WAYSTONES:
		pads.append(Vector4(w.pos.x, w.pos.z, w.pos.y, Data.WAYSTONE_FLAT_R))
	return pads


static func _ease_pads() -> void:
	var fades: Array[float] = []
	for p in Data.POIS:
		fades.append(p.blend_r)
	for w in Data.WAYSTONES:
		fades.append(Data.WAYSTONE_BLEND_R)
	var pads := _pads()
	for j in N:
		for i in N:
			var p := spot(i, j)
			var total := 0.0
			var shares := 0.0
			var pull := 0.0
			for k in pads.size():
				var pad := pads[k]
				var d := p.distance_to(Vector2(pad.x, pad.y))
				if d >= fades[k]:
					continue
				var w := 1.0 - smoothstep(pad.w, fades[k], d)
				pull = maxf(pull, w)
				w = w * w / maxf(d / pad.w, 0.05)
				total += pad.z * w
				shares += w
			if shares > 0.0:
				var v := j * N + i
				height[v] = lerpf(height[v], total / shares, pull)


static func _sink_bog() -> void:
	var lumps := _noise(2, 17.0, 2)
	for j in N:
		for i in N:
			var v := j * N + i
			if bog[v] >= 6.0:
				continue
			var lump := lumps.get_noise_2dv(spot(i, j))
			var bed := 1.65 + lump * 0.4 + smoothstep(0.12, 0.45, lump) * 1.2
			height[v] = lerpf(bed, height[v], smoothstep(-2.0, 6.0, bog[v]))


# Roads

static func _grade_roads() -> void:
	_road.resize(N * N)
	_road.fill(FAR)
	_road_height.resize(N * N)
	var shares := PackedFloat32Array()
	shares.resize(N * N)
	for road in Data.ROADS:
		var line := road_line(road)
		var profile := _road_profile(line)
		for k in line.size():
			var p := line[k]
			for j in _span(p.y - ROAD_FADE, p.y + ROAD_FADE):
				for i in _span(p.x - ROAD_FADE, p.x + ROAD_FADE):
					var v := j * N + i
					var d := p.distance_squared_to(spot(i, j))
					var w := 1.0 / ((0.5 + d) * (0.5 + d))
					shares[v] += w
					_road_height[v] += profile[k] * w
					_road[v] = minf(_road[v], sqrt(d))
	for v in N * N:
		if shares[v] > 0.0:
			_road_height[v] /= shares[v]
			height[v] = lerpf(_road_height[v], height[v], smoothstep(ROAD_FULL, ROAD_FADE, _road[v]))


## A road's middle line in steps of 2 m or less.
static func road_line(road: Dictionary) -> PackedVector2Array:
	var line := PackedVector2Array()
	var points: Array = road.points
	for k in points.size() - 1:
		var a: Vector2 = points[k]
		var b: Vector2 = points[k + 1]
		var steps := ceili(a.distance_to(b) / 2.0)
		for s in steps:
			line.append(a.lerp(b, float(s) / steps))
	line.append(points[-1])
	return line


## Heights along a road: the lie of the land, eased until nothing is steeper than
## ROAD_GRADE, passing exactly through pads, bridge ends and fords.
static func _road_profile(line: PackedVector2Array) -> PackedFloat32Array:
	var count := line.size()
	var h := PackedFloat32Array()
	var low := PackedFloat32Array()
	var high := PackedFloat32Array()
	for p in line:
		var fixed := _road_anchor(p)
		h.append(sample(height, p.x, p.y) if is_nan(fixed) else fixed)
		low.append(-FAR if is_nan(fixed) else fixed)
		high.append(FAR if is_nan(fixed) else fixed)

	for turn in 12:
		var old := h.duplicate()
		for k in range(1, count - 1):
			h[k] = (old[k - 1] + old[k] * 2.0 + old[k + 1]) * 0.25

	# What the fixed points allow at every step, then the land squeezed between.
	for k in range(1, count):
		var rise := line[k].distance_to(line[k - 1]) * ROAD_GRADE
		low[k] = maxf(low[k], low[k - 1] - rise)
		high[k] = minf(high[k], high[k - 1] + rise)
	for k in range(count - 2, -1, -1):
		var rise := line[k].distance_to(line[k + 1]) * ROAD_GRADE
		low[k] = maxf(low[k], low[k + 1] - rise)
		high[k] = minf(high[k], high[k + 1] + rise)
	for k in count:
		h[k] = clampf(h[k], low[k], high[k]) if low[k] <= high[k] else (low[k] + high[k]) * 0.5
	for k in range(1, count):
		h[k] = minf(h[k], h[k - 1] + line[k].distance_to(line[k - 1]) * ROAD_GRADE)
	for k in range(count - 2, -1, -1):
		h[k] = minf(h[k], h[k + 1] + line[k].distance_to(line[k + 1]) * ROAD_GRADE)
	return h


## The height a road must have here, or NAN where it is free.
static func _road_anchor(p: Vector2) -> float:
	for bridge in Data.BRIDGES:
		for end in Data.bridge_ends(bridge):
			var d := p.distance_to(Vector2(end.x, end.z))
			# Level ground runs on a little past the outer ends.
			if d < (1.0 if _meets_citadel(end) else 7.0):
				return end.y
			if d < 8.0:
				return NAN
	for ford in Data.FORDS:
		if p.distance_to(ford.center) < 7.0:
			return ford.level - FORD_DEPTH
	var nearest := 1.0
	var found := NAN
	for pad in _pads():
		var d := p.distance_to(Vector2(pad.x, pad.y)) / (pad.w + 4.0)
		if d < nearest:
			nearest = d
			found = pad.z
	return found


# Rivers, pads, bridges and fords, cut to exact heights

static func _carve_rivers() -> void:
	for j in N:
		for i in N:
			var v := j * N + i
			if shore[v] >= 3.5:
				continue
			var p := spot(i, j)
			var bed := river_level(p.y) - RIVER_DEPTH
			# The bed climbs to a lip above each fall.
			for lip: Vector2 in [Data.UPPER_FALL, Data.LOWER_FALL]:
				if p.y <= lip.y and absf(p.x - lip.x) < 24.0:
					bed += (RIVER_DEPTH - 0.5) * smoothstep(16.0, 2.0, lip.y - p.y)
			height[v] = lerpf(bed, height[v], smoothstep(-3.0, 3.5, shore[v]))


## Every triangle that touches a pad's flat disc lies dead level.
static func _stamp_pads() -> void:
	var nearest := PackedFloat32Array()
	nearest.resize(N * N)
	nearest.fill(FAR)
	for pad in _pads():
		var reach := pad.w + CELL * 1.5
		for j in _span(pad.y - reach, pad.y + reach):
			for i in _span(pad.x - reach, pad.x + reach):
				var off := (spot(i, j) - Vector2(pad.x, pad.y)).abs()
				if (off - Vector2(CELL, CELL)).max(Vector2.ZERO).length() > pad.w:
					continue
				# Where two pads overlap, each keeps the ground relatively nearer its middle.
				# Between two pads the nearer rim wins.
				var v := j * N + i
				var closeness := off.length() / pad.w
				if closeness > 1.0:
					closeness = 1.0 + off.length() - pad.w
				if closeness < nearest[v]:
					nearest[v] = closeness
					height[v] = pad.z


## Ground under both ends of every bridge meets its deck. The Citadel's pad is higher than
## its bridges, so ground on that side starts to climb at once.
static func _stamp_bridge_ends() -> void:
	for bridge in Data.BRIDGES:
		for side: float in [-1.0, 1.0]:
			var end: Vector3 = Data.bridge_ends(bridge)[0 if side < 0.0 else 1]
			var ramp := _meets_citadel(end)
			for u: float in [11.9, 12.0] if ramp else [11.9, 12.0, 13.5]:
				for step in 11:
					var v := (step - 5) * 0.52
					var turn := Basis(Vector3.UP, deg_to_rad(bridge.yaw_deg))
					var p: Vector3 = bridge.center + turn * Vector3(u * side, 0.0, v)
					var c := corners(p.x, p.z)
					for k in 3:
						if c[3 + k] < 0.001:
							continue
						var at := spot(c[k] % N, c[k] / N)
						var out := absf(Data.on_bridge(bridge, at.x, at.y).x) - 12.0
						height[c[k]] = end.y + (0.075 * out if ramp else 0.0)


static func _meets_citadel(end: Vector3) -> bool:
	return Vector2(end.x, end.z).length() < 54.0


static func _lay_fords() -> void:
	for ford in Data.FORDS:
		var middle: Vector2 = ford.center
		for j in _span(middle.y - 26.0, middle.y + 26.0):
			for i in _span(middle.x - 26.0, middle.x + 26.0):
				var v := j * N + i
				var held := (1.0 - smoothstep(4.5, 10.0, _road[v]))
				held *= 1.0 - smoothstep(20.0, 26.0, middle.distance_to(spot(i, j)))
				if held > 0.0:
					height[v] = lerpf(height[v], _road_height[v], held)


## Cliffs around the whole province. They close in tight where a river runs off the map.
static func _raise_rim() -> void:
	var rough := _noise(3, 38.0, 2)
	for j in N:
		for i in N:
			var v := j * N + i
			var p := spot(i, j)
			var edge := HALF - maxf(absf(p.x), absf(p.y))
			if edge > 34.0:
				continue
			var ragged := rough.get_noise_2dv(p)
			var wall := smoothstep(26.0, 8.0, edge + ragged * 9.0)
			var gate := smoothstep(11.0, 2.0, edge)
			wall = lerpf(gate, maxf(wall, gate), smoothstep(0.0, 14.0, shore[v]))
			height[v] += wall * (RIM_HEIGHT + ragged * 8.0)


# Ground cover

static func _paint_cover() -> void:
	var ragged := _noise(4, 24.0, 2)
	var jungle: Vector2 = Data.get_poi("gnarled_jungle").center
	var wreck: Vector2 = Data.get_poi("fallen_monolith").center
	var camp: Vector2 = Data.get_poi("thornhold_camp").center
	cover.resize(N * N)
	for j in N:
		for i in N:
			var v := j * N + i
			var p := spot(i, j)
			var fray := ragged.get_noise_2dv(p) * 14.0
			var road := 1.0 - smoothstep(4.5, 8.5, _road[v])
			var woods := minf(p.distance_to(jungle) - 80.0, minf(p.distance_to(wreck), p.distance_to(camp)) - 44.0)
			var steep := normal_at(i, j)
			var rise := Vector2(steep.x, steep.z).length() / steep.y
			cover[v] = Color(road,
					1.0 - smoothstep(-14.0, 14.0, woods + fray),
					1.0 - smoothstep(-4.0, 10.0, bog[v] + fray * 0.4),
					smoothstep(0.55, 0.95, rise) * (1.0 - road))
