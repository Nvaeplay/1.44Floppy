extends RefCounted
## Where everything on the island is, as pure functions of world X and Z.
## The builder and props read the same functions, so walking matches the meshes.
##
## Most of it is worked out in bridge axes: u runs along the bridge from the
## overlook (south-west, negative) to the castle (north-east), and v runs
## downstream (south-east, positive).

const SPAWN_POS := Vector3(-4.8, 0.0, 4.8)
const CASTLE_DOOR_POS := Vector3(6.4, 1.85, -6.4)
const DOOR_RADIUS := 1.4

const OVERLOOK_Y := 0.0
const BRIDGE_PEAK_Y := 0.72
const LANDING_Y := 0.35
const TERRACE_Y := 1.85
const UPPER_WATER_Y := -0.25
const MAIN_WATER_Y := -1.60
const POOL_WATER_Y := -2.40

const SQ := 0.70710678
const BRIDGE_U0 := -5.6 * SQ         ## (-2.8, 2.8)
const BRIDGE_U1 := 4.4 * SQ          ## (2.2, -2.2)
const STAIR_U0 := 6.4 * SQ           ## (3.2, -3.2)
const STAIR_U1 := 10.8 * SQ          ## (5.4, -5.4)
const DECK_HALF := 1.05
const DECK_WALK := 0.85
const PARAPET_OUT := 1.24
const PARAPET_U0 := -3.55
const PARAPET_U1 := 2.95
const STAIR_HALF := 0.95
const STAIR_WALK := 0.77
const STAIR_CURB := 1.15             ## outer edge of the kerb beside the steps
const STAIR_COUNT := 10
const STAIR_BEND := 0.66
const TREAD := 0.70                  ## share of each step that is tread
const TREAD_RISE := 0.35             ## share of its rise the worn tread takes

const OVERLOOK_AT := Vector2(-6.9, 0.0)
const OVERLOOK_R := Vector2(3.35, 3.3)
const LANDING_A := Vector2(3.111, 0.0)
const LANDING_B := Vector2(5.374, 0.566)
const LANDING_R := 1.32
const TERRACE_AT := Vector2(8.3, 0.1)
const TERRACE_R := Vector2(1.95, 2.5)
const CASTLE_FRONT_Z := -6.75

enum Zone { NONE, OVERLOOK, BRIDGE, LANDING, STAIRS, TERRACE }

## Castle blocks: x0, z0, x1, z1, wall height above the terrace.
const CASTLE_BLOCKS := {
	"gate": [5.72, -7.95, 7.08, -6.75, 2.75],
	"keep": [5.95, -9.15, 8.75, -7.45, 3.25],
	"east": [7.38, -8.0, 8.92, -7.12, 1.75],
	"west": [4.62, -8.5, 5.80, -7.40, 1.60],
}
## Castle towers: x, z, radius, wall height above the terrace.
const CASTLE_TOWERS := [
	[7.35, -8.35, 0.74, 5.1],
	[4.72, -7.36, 0.44, 2.7],
	[9.12, -7.30, 0.44, 2.4],
	[8.85, -8.95, 0.44, 4.0],
	[5.20, -8.95, 0.44, 3.5],
]

## Trunks: x, y, z, blocking radius, trunk height.
const TREES := [
	[-6.2, 0.25, -1.2, 0.85, 3.0],
	[6.6, 0.40, 1.8, 0.42, 1.5],
	[2.8, 1.85, -7.8, 0.36, 1.9],
	[8.4, 1.85, -3.8, 0.36, 1.2],
]
const CRYSTALS := [
	Vector3(-4.2, 0.05, 1.2),
	Vector3(1.6, -1.55, 4.2),
	Vector3(7.2, 0.45, 4.0),
	Vector3(7.6, 1.85, -2.4),
	Vector3(2.0, 1.85, -6.2),
]
const CRYSTAL_R := 0.45
const PEDESTAL_POS := Vector3(-6.2, 0.0, 3.6)
const PEDESTAL_R := 0.80             ## reaches the corners of its square plinth

## Rock levelled to a given height so a landmark stands flat: x, z, radius, y.
const PADS := [
	[-6.2, -1.2, 1.3, 0.25],
	[6.6, 1.8, 0.9, 0.40],
	[2.8, -7.8, 0.8, 1.85],
	[8.4, -3.8, 0.8, 1.85],
	[-4.2, 1.2, 0.65, 0.05],
	[1.6, 4.2, 0.65, -1.45],
	[7.2, 4.0, 0.72, 0.45],
	[7.6, -2.4, 0.72, 1.85],
	[2.0, -6.2, 0.72, 1.85],
	[-6.2, 3.6, 0.80, -0.08],
	[7.0, -8.1, 3.15, 1.80],
]

# River banks as (v, u) points, joined by straight lines.
const WEST_BANK := [Vector2(-11.0, -2.3), Vector2(-7.0, -2.2), Vector2(-5.2, -1.8), Vector2(-2.7, -2.2),
	Vector2(0.0, -2.75), Vector2(2.0, -3.1), Vector2(4.1, -3.2), Vector2(6.0, -2.7), Vector2(7.6, -1.6)]
const EAST_BANK := [Vector2(-11.0, 1.6), Vector2(-7.0, 2.6), Vector2(-5.0, 2.9), Vector2(-2.7, 2.7),
	Vector2(0.0, 2.3), Vector2(2.0, 3.0), Vector2(2.69, 3.2)]
const DIVIDE_WEST := [Vector2(2.69, -0.2), Vector2(6.0, -0.45), Vector2(7.6, -0.9)]
const DIVIDE_EAST := [Vector2(2.69, 0.6), Vector2(5.0, 0.3), Vector2(8.4, 0.1)]
const POOL_EAST := [Vector2(2.69, 3.2), Vector2(4.0, 3.0), Vector2(5.0, 2.5), Vector2(6.0, 2.1),
	Vector2(7.0, 1.6), Vector2(8.4, 1.0)]
const RIVER_V0 := -9.3
const FALL_UPPER_V := -4.45          ## lip of the upper waterfall, clear of the bridge as the opening view sees it
const FALL_LOWER_V := 2.69           ## lip of the lower one
const MAIN_V1 := 7.3
const POOL_V1 := 8.3
const FALL_UPPER_U := Vector2(0.25, 2.30)
const FALL_LOWER_U := Vector2(1.15, 3.10)

# Rock columns.
const CELL := 0.85
const GRID := 17
const NO_ROCK := -99.0

static var _cells: Array[Dictionary] = []


static func to_uv(x: float, z: float) -> Vector2:
	return Vector2(x - z, x + z) * SQ


static func from_uv(u: float, v: float, y := 0.0) -> Vector3:
	return Vector3((u + v) * SQ, y, (v - u) * SQ)


# --- Walking -----------------------------------------------------------------

static func get_ground_height(x: float, z: float) -> float:
	var p := to_uv(x, z)
	var zone := zone_at(p)
	if zone == Zone.NONE:
		var rock := rock_height(x, z)
		return rock if rock > NO_ROCK else OVERLOOK_Y
	return zone_height(zone, p.x)


static func is_walkable(x: float, z: float) -> bool:
	var p := to_uv(x, z)
	if not _in_walk_zone(p):
		return false
	if z < CASTLE_FRONT_Z + 0.17:
		return false
	var at := Vector2(x, z)
	if at.distance_to(Vector2(PEDESTAL_POS.x, PEDESTAL_POS.z)) < PEDESTAL_R:
		return false
	for t: Array in TREES:
		if at.distance_to(Vector2(t[0], t[2])) < t[3]:
			return false
	for c: Vector3 in CRYSTALS:
		if at.distance_to(Vector2(c.x, c.z)) < CRYSTAL_R:
			return false
	return true


static func is_solid_bolt_obstacle(pos: Vector3) -> bool:
	var at := Vector2(pos.x, pos.z)
	var above := pos.y - TERRACE_Y
	for b: Array in CASTLE_BLOCKS.values():
		if above < b[4] and pos.x > b[0] and pos.x < b[2] and pos.z > b[1] and pos.z < b[3]:
			return true
	for t: Array in CASTLE_TOWERS:
		if above < t[3] and at.distance_to(Vector2(t[0], t[1])) < t[2]:
			return true
	for t: Array in TREES:
		if pos.y < t[1] + t[4] and at.distance_to(Vector2(t[0], t[2])) < t[3] * 0.7:
			return true
	if pos.y < 1.5 and at.distance_to(Vector2(PEDESTAL_POS.x, PEDESTAL_POS.z)) < 0.42:
		return true

	var p := to_uv(pos.x, pos.z)
	if p.x > BRIDGE_U0 and p.x < BRIDGE_U1 and absf(p.y) < PARAPET_OUT:
		var deck := bridge_height(p.x)
		if absf(p.y) > DECK_HALF - 0.03 and p.x > PARAPET_U0 and p.x < PARAPET_U1:
			deck += 0.42
		return pos.y < deck and pos.y > arch_height(p.x)
	return pos.y < get_ground_height(pos.x, pos.z) if rim_distance(pos.x, pos.z) > 0.0 else false


static func is_near_castle_door(pos: Vector3) -> bool:
	return pos.distance_to(CASTLE_DOOR_POS) <= DOOR_RADIUS


# --- Paved zones -------------------------------------------------------------

## Which paved surface covers a bridge-axes point. Higher structures come first.
static func zone_at(p: Vector2, margin := 0.0) -> Zone:
	if p.x >= BRIDGE_U0 and p.x <= BRIDGE_U1 and absf(p.y) <= DECK_HALF + margin:
		return Zone.BRIDGE
	if p.x >= STAIR_U0 and p.x <= STAIR_U1 and absf(p.y - stair_centre(p.x)) <= STAIR_HALF + margin:
		return Zone.STAIRS
	if p.x > STAIR_U1 and _in_ellipse(p, TERRACE_AT, TERRACE_R, margin):
		return Zone.TERRACE
	if p.x > BRIDGE_U1 and _landing_distance(p) <= LANDING_R + margin:
		return Zone.LANDING
	if _in_ellipse(p, OVERLOOK_AT, OVERLOOK_R, margin):
		return Zone.OVERLOOK
	return Zone.NONE


static func zone_height(zone: Zone, u: float) -> float:
	match zone:
		Zone.BRIDGE: return bridge_height(u)
		Zone.STAIRS: return stair_height(u)
		Zone.LANDING: return LANDING_Y
		Zone.TERRACE: return TERRACE_Y
	return OVERLOOK_Y


static func bridge_height(u: float) -> float:
	var end := OVERLOOK_Y if u < 0.0 else LANDING_Y
	var t := clampf(u / (BRIDGE_U0 if u < 0.0 else BRIDGE_U1), 0.0, 1.0)
	return end + (BRIDGE_PEAK_Y - end) * cos(t * PI * 0.5)


## Underside of the bridge, or far below where it stands on solid piers.
static func arch_height(u: float) -> float:
	var t := (u + 0.2) / 2.4
	return -1.75 + 2.10 * sqrt(1.0 - t * t) if absf(t) < 1.0 else -9.0


## The steps bow upstream on their way up, and arrive heading for the door.
static func stair_centre(u: float) -> float:
	var t := clampf((u - STAIR_U0) / (STAIR_U1 - STAIR_U0), 0.0, 1.0)
	return -STAIR_BEND * sin(PI * pow(t, 0.8))


## Worn treads that tip forward a little, then a short steep riser. Continuous,
## and the step mesh is cut from this same line.
static func stair_height(u: float) -> float:
	var s := clampf((u - STAIR_U0) / (STAIR_U1 - STAIR_U0), 0.0, 1.0) * STAIR_COUNT
	var i := floorf(s)
	var f := s - i
	var rise := TREAD_RISE * f / TREAD if f < TREAD \
		else lerpf(TREAD_RISE, 1.0, (f - TREAD) / (1.0 - TREAD))
	return lerpf(LANDING_Y, TERRACE_Y, (i + rise) / STAIR_COUNT)


## Walkable zones are a boot's width inside the paving, and they overlap.
static func _in_walk_zone(p: Vector2) -> bool:
	if p.x >= BRIDGE_U0 and p.x <= BRIDGE_U1 and absf(p.y) <= DECK_WALK:
		return true
	if p.x >= STAIR_U0 - 0.14 and p.x <= STAIR_U1 + 0.10:
		var off := absf(p.y - stair_centre(p.x))
		if off <= STAIR_WALK:
			return true
		# The kerb, whose straight blocks stray wide where the steps bend most.
		if off <= STAIR_CURB + 0.12 * clampf(1.0 - (p.x - STAIR_U0) / 0.85, 0.0, 1.0):
			return false
	# Off the deck: the parapets and the lantern piers that end them.
	if absf(p.y) > DECK_WALK and p.x > PARAPET_U0 - 0.30 and p.x < PARAPET_U1 + 0.30:
		return false
	if p.x >= STAIR_U1 and _in_ellipse(p, TERRACE_AT, TERRACE_R, -0.18):
		return true
	if p.x >= BRIDGE_U1 and _landing_distance(p) <= LANDING_R - 0.18:
		return true
	return _in_ellipse(p, OVERLOOK_AT, OVERLOOK_R, -0.18)


static func _in_ellipse(p: Vector2, at: Vector2, r: Vector2, margin: float) -> bool:
	return ((p - at) / (r + Vector2(margin, margin))).length_squared() <= 1.0


static func _landing_distance(p: Vector2) -> float:
	return p.distance_to(Geometry2D.get_closest_point_to_segment(p, LANDING_A, LANDING_B))


# --- Rock --------------------------------------------------------------------

## How far inside the island's rim a point is; negative is open sky.
static func rim_distance(x: float, z: float) -> float:
	var r := maxf(Vector2(x, z).length(), 0.001)
	var c := absf(x) / r
	var s := absf(z) / r
	var p := to_uv(x, z) / r
	# A rounded square, drawn in where the river meets the rim and out behind the castle.
	var rim := 11.0 / pow(c * c * c + s * s * s, 1.0 / 3.0)
	rim *= 1.0 - 0.14 * maxf(0.0, p.y * p.y - p.x * p.x)
	rim += 1.15 * pow(maxf(p.x, 0.0), 6.0)
	var a := atan2(z, x)
	rim += 0.28 * sin(a * 5.0 + 0.8) + 0.20 * sin(a * 9.0 + 2.1) + 0.12 * sin(a * 17.0)
	return rim - r


static func bank(points: Array, v: float) -> float:
	for i in range(1, points.size()):
		if v <= points[i].x or i == points.size() - 1:
			return lerpf(points[i - 1].y, points[i].y,
				clampf(inverse_lerp(points[i - 1].x, points[i].x, v), 0.0, 1.0))
	return points[0].y


## Height of the water surface here, or NO_ROCK on dry land.
static func water_height(p: Vector2) -> float:
	var u := p.x
	var v := p.y
	if v < RIVER_V0 or u < bank(WEST_BANK, v):
		return NO_ROCK
	if v < FALL_LOWER_V:
		if u > bank(EAST_BANK, v):
			return NO_ROCK
		return UPPER_WATER_Y if v < FALL_UPPER_V else MAIN_WATER_Y
	if v < MAIN_V1 and u < bank(DIVIDE_WEST, v):
		return MAIN_WATER_Y
	if v < POOL_V1 and u > bank(DIVIDE_EAST, v) and u < bank(POOL_EAST, v):
		return POOL_WATER_Y
	return NO_ROCK


## Nominal top of the unpaved rock, or the water surface; NO_ROCK off the island.
static func rock_height(x: float, z: float) -> float:
	var edge := rim_distance(x, z)
	if edge <= 0.0:
		return NO_ROCK
	for pad: Array in PADS:
		if Vector2(x - pad[0], z - pad[1]).length() < pad[2]:
			return pad[3]
	var p := to_uv(x, z)
	var water := water_height(p)
	return water if water > NO_ROCK else _dry_height(p, edge)


static func _dry_height(p: Vector2, edge: float) -> float:
	var u := p.x
	var v := p.y
	var y := 0.0
	if v < RIVER_V0 + 0.3 and u > -3.6 and u < 2.8:
		return 0.12 if edge > 0.8 else -0.05
	if v > FALL_LOWER_V and u > bank(WEST_BANK, v) and u < bank(POOL_EAST, minf(v, POOL_V1)) + 0.1:
		# Low rocks around the pools, so the water shows from in front. Lowest by the falls.
		if u < bank(DIVIDE_EAST, v) and v < POOL_V1:
			return -1.8 if v < 5.2 else -1.25
		return -1.95

	if u < 0.0:
		if v < -4.0:
			y = 0.22 if v > -7.4 else 0.05
		elif v > 7.2:
			y = -1.3
		elif v > 5.6:
			y = -0.85
		elif v > 4.0:
			y = -0.38
		y -= 0.45 * float(edge < 1.1) + 0.55 * float(edge < 0.55)
		return y

	var plateau := 5.35 if v < 0.0 else lerpf(7.2, 6.45, clampf(v / 3.0, 0.0, 1.0))
	if v > 4.7:
		y = 1.05 if u > 6.2 and v < 5.9 else 0.42
	elif u > plateau:
		y = TERRACE_Y - 0.06
	elif v < -5.4:
		y = 0.95 if u > 4.2 else 0.30
	elif v < -1.5:
		y = 1.15 if u > (plateau + bank(EAST_BANK, v)) * 0.5 else 0.45
	elif v > 2.0:
		y = 0.95 if u > 5.7 else 0.42
	else:
		y = 0.95 if u > 6.7 else 0.30
	if v > 3.0 and u < 4.4:
		# Stepped down towards the viewer's side of the plunge pool, for the same reason.
		y = minf(y, snappedf(-1.95 + (v - 3.4) * 0.5 + 0.7 * float(u > 3.5), 0.3))
	y -= (0.45 + y * 0.25) * float(edge < 1.15) + (0.55 + maxf(y, 0.0) * 0.35) * float(edge < 0.55)
	return y


# --- Basalt columns ----------------------------------------------------------

## The island as interlocking columns, made once. Each has:
##   site, poly (outline, x and z), near (column across each edge, -1 for sky),
##   top, edge (distance to the rim), keel (how deep it hangs), wet, paved, tilt.
static func rock_cells() -> Array[Dictionary]:
	if not _cells.is_empty():
		return _cells
	var rng := RandomNumberGenerator.new()
	rng.seed = 144
	var side := GRID * 2 + 1
	var sites := PackedVector2Array()
	for j in side:
		for i in side:
			var stagger := 0.25 if j % 2 == 0 else -0.25
			sites.append(Vector2(i - GRID + stagger + rng.randf_range(-0.3, 0.3),
				j - GRID + rng.randf_range(-0.3, 0.3)) * CELL)
	var index := PackedInt32Array()
	index.resize(sites.size())
	index.fill(-1)
	for k in sites.size():
		var i := k % side
		var j := k / side
		var edge := rim_distance(sites[k].x, sites[k].y)
		if edge <= 0.0 or mini(i, j) < 2 or maxi(i, j) > side - 3:
			continue
		index[k] = _cells.size()
		var cell := voronoi_cell(sites, k, side, CELL)
		cell.edge = edge
		_finish_cell(cell, rng)
		_cells.append(cell)
	for c in _cells:
		var near: PackedInt32Array = c.near
		for e in near.size():
			near[e] = index[near[e]] if near[e] >= 0 else -1
		c.near = near
	return _cells


## One cell of a jittered grid: its outline, and the site across each edge.
static func voronoi_cell(sites: PackedVector2Array, k: int, side: int, size: float) -> Dictionary:
	var site := sites[k]
	var poly := PackedVector2Array()
	var near := PackedInt32Array([-1, -1, -1, -1])
	for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
		poly.append(site + corner * size * 1.6)
	for dj in range(-2, 3):
		for di in range(-2, 3):
			var other := k + dj * side + di
			if other == k or other < 0 or other >= sites.size():
				continue
			var axis := sites[other] - site
			var limit := axis.dot((sites[other] + site) * 0.5)
			var cut := PackedVector2Array()
			var labels := PackedInt32Array()
			for n in poly.size():
				var a := poly[n]
				var b := poly[(n + 1) % poly.size()]
				var da := axis.dot(a) - limit
				var db := axis.dot(b) - limit
				if da <= 0.0:
					cut.append(a)
					labels.append(near[n])
					if db > 0.0:
						cut.append(a.lerp(b, da / (da - db)))
						labels.append(other)
				elif db <= 0.0:
					cut.append(a.lerp(b, da / (da - db)))
					labels.append(near[n])
			poly = cut
			near = labels
	return {"site": site, "poly": poly, "near": near}


static func _finish_cell(cell: Dictionary, rng: RandomNumberGenerator) -> void:
	var site: Vector2 = cell.site
	var edge: float = cell.edge
	var p := to_uv(site.x, site.y)
	var padded := false
	for pad: Array in PADS:
		padded = padded or site.distance_to(Vector2(pad[0], pad[1])) < pad[2]
	var top := rock_height(site.x, site.y)
	var bump := rng.randf_range(-0.12, 0.20) + (0.16 if rng.randf() < 0.18 else 0.0)
	var tilt := Vector2(rng.randf_range(-0.10, 0.10), rng.randf_range(-0.10, 0.10))
	cell.keel = minf(-2.7 - 0.85 * minf(edge, 4.2) + rng.randf_range(-0.55, 0.45), top - 1.4)
	cell.tint = rng.randi() % 3
	cell.wet = not padded and water_height(p) > NO_ROCK
	if cell.wet:
		# Riverbed, kept well down where the dams and falls are built by hand.
		top -= 1.1 if minf(absf(p.y - FALL_UPPER_V), absf(p.y - FALL_LOWER_V)) > 0.9 else 2.2
	elif not padded:
		top += bump
	# Rock under any paving stays just below it.
	cell.paved = false
	var probes: PackedVector2Array = cell.poly.duplicate()
	probes.append(site)
	for q in probes:
		var at := to_uv(q.x, q.y)
		var zone := zone_at(at, 0.18)
		if zone == Zone.NONE:
			continue
		if zone == Zone.BRIDGE and at.x > -2.9 and at.x < 2.5:
			continue
		cell.paved = true
		top = minf(top, zone_height(zone, at.x) - 0.09)
	cell.top = top
	cell.tilt = Vector2.ZERO if padded or cell.paved or cell.wet else tilt


## Actual top of the rock column under a point, or NO_ROCK over open sky.
static func rock_top(x: float, z: float) -> float:
	var at := Vector2(x, z)
	var best := INF
	var top := NO_ROCK
	for c in rock_cells():
		var d := at.distance_squared_to(c.site)
		if d < best:
			best = d
			top = c.top + (at - c.site).dot(c.tilt)
	return top if best < CELL * CELL else NO_ROCK
