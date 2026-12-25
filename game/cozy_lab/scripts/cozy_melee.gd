extends Node3D
## The staff butt thrust: a lunge that drives the wooden end of the staff into whoever stands
## close ahead. It costs no mana, only stamina, and without any there is still a weaker shove.
##
## Keep this node at the origin, call setup() once and step() once per tick. Nothing here is
## paid for, moves the wizard or hurts anybody: try_thrust() says what to take, and
## evaluate_targets() whom it struck. Ask that once per thrust, at once or as
## get_thrust_phase() passes PEAK_PHASE, when the staff is fully out. It all shows without a
## single light.
##
## `origin` is always the wizard's feet, as CozyPlayer.ground_pos.

const THRUST_DURATION := 0.28
const THRUST_COOLDOWN := 0.52       ## from one thrust's start to the next
const THRUST_STAMINA_COST := 10.0
const THRUST_RANGE := 2.25
const THRUST_HALF_ANGLE_DEG := 52.0
const THRUST_DAMAGE := 1
const THRUST_KNOCKBACK := 2.4
const DESPERATION := 0.6            ## share of the push and the lunge left without stamina
const LEVEL_REACH := 1.6            ## up or down; the castle's floors are further apart

const WINDUP_TIME := 0.08
const LUNGE_TIME := 0.10
const WINDUP_PHASE := WINDUP_TIME / THRUST_DURATION
const PEAK_PHASE := (WINDUP_TIME + LUNGE_TIME) / THRUST_DURATION

const PULL_BACK := -0.08
const LUNGE := 0.26                 ## less than CozyPlayer.BODY_R, so it never enters a wall
const COCKED := 0.7                 ## share of the staff's turn done by the end of the windup
const BUTT_PITCH := -1.45           ## about the +X of the wizard, whose model faces +Z

# First person, in the view model's space: the camera looks along -Z.
const FP_GRIP := Vector3(0.348, -0.209, -0.572) ## the fist of ProvinceEyes' staff, which turns about it
const FP_PITCH := 1.3
const FP_BACK := Vector3(0.02, -0.02, 0.06)
const FP_OUT := Vector3(-0.078, -0.026, -0.149)

const BUTT_HEIGHT := 0.6            ## of the grip, and so of the level staff
const HAND_ASIDE := 0.36            ## the staff is in the right hand
const TARGET_RADIUS := 0.5          ## for a target that does not tell its own

const IMPACT_TIME := 0.30
const IMPACT_SIZE := 0.5
const IMPACTS := 4                  ## built ahead

const BARK := Color("#8A5A34")
const WOOD := Color("#D08A44")
const AMBER := Color("#FFB84A")
const SPARK := Color("#FFE6A8")


## Unshaded triangles, each corner with its own colour.
class Sketch:
	var pts := PackedVector3Array()
	var inks := PackedColorArray()

	func quad(a: Vector3, b: Vector3, c: Vector3, d: Vector3, ink_ab: Color, ink_cd: Color) -> void:
		pts.append_array([a, b, c, c, b, d])
		inks.append_array([ink_ab, ink_ab, ink_cd, ink_cd, ink_ab, ink_cd])

	func to_node(title: String) -> MeshInstance3D:
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = pts
		arrays[Mesh.ARRAY_COLOR] = inks
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var paint := StandardMaterial3D.new()
		paint.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		paint.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		paint.cull_mode = BaseMaterial3D.CULL_DISABLED
		paint.vertex_color_use_as_albedo = true
		paint.vertex_color_is_srgb = true
		var node := MeshInstance3D.new()
		node.name = title
		node.mesh = mesh
		node.material_override = paint
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.visible = false
		return node


## With no stamina, or exhausted, a weaker shove is allowed, so nobody is ever defenceless.
var allow_desperation := true
var cooldown := 0.0
var thrusts_total := 0
var hits_total := 0
var streak: MeshInstance3D
var impacts: Array[MeshInstance3D] = []

var _active := false
var _age := 0.0
var _strength := 1.0                ## of the latest thrust: 1, or DESPERATION
var _dir := Vector3.FORWARD
var _impact_ages: Array[float] = []


func _init() -> void:
	name = "CozyMelee"


## Builds the streak and the impact rings. They are kept and used again.
func setup() -> void:
	if streak != null:
		return
	streak = _make_streak()
	add_child(streak)
	for i in IMPACTS:
		_build_impact()


## Ends the thrust, puts out what glows and forgets the counts.
func reset() -> void:
	_active = false
	_age = 0.0
	_strength = 1.0
	_dir = Vector3.FORWARD
	cooldown = 0.0
	thrusts_total = 0
	hits_total = 0
	if streak != null:
		streak.visible = false
	for ring in impacts:
		ring.visible = false


func step(dt: float) -> void:
	cooldown = maxf(0.0, cooldown - dt)
	if _active:
		_age += dt
		if _age >= THRUST_DURATION - 1e-4:
			_active = false
			_age = 0.0
		_animate_streak()
	for i in impacts.size():
		if not impacts[i].visible:
			continue
		_impact_ages[i] += dt
		if _impact_ages[i] >= IMPACT_TIME - 1e-4:
			impacts[i].visible = false
		else:
			_animate_impact(i)


# The thrust

func can_thrust(stamina: float, exhausted: bool) -> bool:
	return cooldown <= 0.0 and (allow_desperation or _is_strong(stamina, exhausted))


## Starts a thrust along the level part of `aim_dir`. `stamina_cost` is for the caller to
## take, and 0 for a desperate shove, which pushes only 0.6 times as far. `hit_center` is the
## middle of the reach, as high as the staff. `started` is false while it can't be done, or
## when the aim has no direction: then there is nothing to pay and nobody to strike.
func try_thrust(origin: Vector3, aim_dir: Vector3, stamina: float, exhausted: bool) -> Dictionary:
	var dir := _level(aim_dir)
	if dir == Vector3.ZERO or not can_thrust(stamina, exhausted):
		return {"started": false, "stamina_cost": 0.0, "dir": dir, "hit_center": origin,
			"range": 0.0, "damage": 0, "knockback": 0.0}
	var strong := _is_strong(stamina, exhausted)
	_strength = 1.0 if strong else DESPERATION
	_dir = dir
	_active = true
	_age = 0.0
	cooldown = THRUST_COOLDOWN
	thrusts_total += 1
	if streak != null:
		streak.basis = Basis.looking_at(dir)
		follow(origin)
		_animate_streak()
	return {"started": true, "stamina_cost": THRUST_STAMINA_COST if strong else 0.0, "dir": dir,
		"hit_center": origin + dir * THRUST_RANGE * 0.5 + Vector3.UP * BUTT_HEIGHT,
		"range": THRUST_RANGE, "damage": THRUST_DAMAGE, "knockback": THRUST_KNOCKBACK * _strength}


## Optional: keeps the streak with a wizard who walks on during the thrust.
func follow(origin: Vector3) -> void:
	if streak != null:
		streak.position = origin + Vector3.UP * BUTT_HEIGHT


func is_thrusting() -> bool:
	return _active


## From 0 as a thrust starts to 1 as it ends, and 0 at rest.
func get_thrust_phase() -> float:
	return clampf(_age / THRUST_DURATION, 0.0, 1.0)


func _is_strong(stamina: float, exhausted: bool) -> bool:
	return not exhausted and stamina >= THRUST_STAMINA_COST


## The heading of `way` along the ground, or zero if it has none.
static func _level(way: Vector3) -> Vector3:
	var flat := Vector3(way.x, 0.0, way.z)
	return flat.normalized() if flat.is_finite() and flat.length_squared() > 1e-8 else Vector3.ZERO


# The pose. All of it is back at zero when the thrust ends.

## Metres to draw the body forward along its facing. For looks only: the wizard stays put.
func get_body_lunge_offset() -> float:
	return _swing(PULL_BACK, LUNGE) * _strength


## Turns the staff about its grip, on the wizard's own +X, until the butt points ahead.
func get_staff_butt_pitch_rad() -> float:
	return _swing(COCKED, 1.0) * BUTT_PITCH


## Add `pos` to the position of CozyCameraRig.staff and set its rotation to `rot`. That node's
## origin is the eye, so `pos` also makes up for turning about the fist instead.
func get_fp_viewmodel_offset() -> Dictionary:
	var rot := Vector3(_swing(COCKED, 1.0) * FP_PITCH, 0.0, 0.0)
	var push := Vector3(_swing(FP_BACK.x, FP_OUT.x), _swing(FP_BACK.y, FP_OUT.y), _swing(FP_BACK.z, FP_OUT.z))
	return {"pos": push * _strength + FP_GRIP - Basis.from_euler(rot) * FP_GRIP, "rot": rot}


## From 0 to `cocked` in the windup, sharply on to `out`, and back to 0.
func _swing(cocked: float, out: float) -> float:
	var phase := get_thrust_phase()
	if phase < WINDUP_PHASE:
		return cocked * smoothstep(0.0, WINDUP_PHASE, phase)
	if phase < PEAK_PHASE:
		return lerpf(cocked, out, 1.0 - pow(1.0 - inverse_lerp(WINDUP_PHASE, PEAK_PHASE, phase), 3.0))
	return out * (1.0 - smoothstep(PEAK_PHASE, 1.0, phase))


# Whom it strikes

## Whoever of `targets` is in reach, nearest first, each lit by an impact. A target is
## {ref, pos, radius, hittable}, `pos` at its feet, or a node with a `position`; a node may
## tell the rest by `radius` or `hit_r` and by `hittable` or is_hittable(), as those of
## CozyCreatures do. The push is as strong as the latest thrust. Walls are not looked at.
func evaluate_targets(origin: Vector3, aim_dir: Vector3, targets: Array) -> Array[Dictionary]:
	var struck: Array[Dictionary] = []
	var dir := _level(aim_dir)
	if dir == Vector3.ZERO:
		return struck
	for entry: Variant in targets:
		var target := _read_target(entry)
		if target.is_empty() or not target.hittable:
			continue
		var pos: Vector3 = target.pos
		var radius: float = target.radius
		var way := Vector3(pos.x - origin.x, 0.0, pos.z - origin.z)
		var dist := way.length()
		if dist > THRUST_RANGE + radius + 1e-4 or absf(pos.y - origin.y) > LEVEL_REACH + 1e-4:
			continue
		# Whoever stands in the very same spot is pushed straight ahead.
		var out := way / dist if dist > 1e-3 else dir
		if out.angle_to(dir) > deg_to_rad(THRUST_HALF_ANGLE_DEG) + 1e-4:
			continue
		struck.append({"ref": target.ref, "pos": pos, "damage": THRUST_DAMAGE,
			"knockback_vec": out * THRUST_KNOCKBACK * _strength, "dist": dist})
		# On the side of it that faces the wizard.
		_burst(pos - out * minf(radius, dist) + Vector3.UP * BUTT_HEIGHT, out)
	struck.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.dist < b.dist)
	hits_total += struck.size()
	return struck


## One shape for every kind of target, or {} for what is none, such as a freed node.
static func _read_target(entry: Variant) -> Dictionary:
	var ref: Variant = entry
	var pos: Variant = null
	var radius: Variant = null
	var hittable: Variant = null
	if entry is Dictionary:
		ref = entry.get("ref")
		pos = entry.get("pos")
		radius = entry.get("radius")
		hittable = entry.get("hittable")
	elif is_instance_valid(entry):
		pos = entry.get("position")
		radius = entry.get("radius") if "radius" in entry else entry.get("hit_r")
		hittable = entry.is_hittable() if entry.has_method("is_hittable") else entry.get("hittable")
	if not pos is Vector3 or not pos.is_finite():
		return {}
	return {"ref": ref, "pos": pos, "radius": TARGET_RADIUS if radius == null else maxf(0.0, radius),
		"hittable": hittable == null or bool(hittable)}


# Looks

## A ring of splinters that bursts at `pos` itself, facing back along the latest thrust.
func spawn_impact_vfx(pos: Vector3) -> void:
	_burst(pos, _dir)


## Only when all the rings are still burning is another built.
func _burst(at: Vector3, out: Vector3) -> void:
	if streak == null:
		return
	var i := 0
	while i < impacts.size() and impacts[i].visible:
		i += 1
	if i == impacts.size():
		_build_impact()
	impacts[i].transform = Transform3D(Basis.looking_at(out), at)
	impacts[i].visible = true
	_impact_ages[i] = 0.0
	_animate_impact(i)


func _build_impact() -> void:
	var ring := _make_impact("Impact%d" % impacts.size())
	add_child(ring)
	impacts.append(ring)
	_impact_ages.append(0.0)


## Shoots out with the staff and thins away as it is drawn back.
func _animate_streak() -> void:
	if streak == null:
		return
	streak.visible = _active
	if not _active:
		return
	var phase := get_thrust_phase()
	var fade := 1.0 - smoothstep(PEAK_PHASE, 1.0, phase)
	var reach := maxf(0.15, _swing(0.15, 1.0)) if phase < PEAK_PHASE else 1.0
	streak.scale = Vector3(1.0, 0.35 + 0.65 * fade, reach)
	streak.material_override.albedo_color.a = fade * _strength


func _animate_impact(i: int) -> void:
	var u := _impact_ages[i] / IMPACT_TIME
	impacts[i].scale = Vector3.ONE * IMPACT_SIZE * lerpf(0.25, 1.0, 1.0 - pow(1.0 - u, 3.0))
	impacts[i].material_override.albedo_color.a = 1.0 - u * u


## Strands of wood from the hand to straight ahead at full reach, behind a bow wave.
static func _make_streak() -> MeshInstance3D:
	const STEPS := 10
	const ARC := deg_to_rad(20.0)
	var sketch := Sketch.new()
	for across: Vector3 in [Vector3.UP, Vector3.RIGHT]:
		for strand: float in [-1.0, 0.0, 1.0]:
			var ink := AMBER if strand == 0.0 else (WOOD if strand > 0.0 else BARK)
			var far := 1.0 if strand == 0.0 else 0.88
			for i in STEPS:
				var ends: Array[Vector3] = []
				var inks: Array[Color] = []
				for k: int in [i, i + 1]:
					var u := far * k / STEPS
					var mid := Vector3(HAND_ASIDE * (1.0 - u), 0.0, -lerpf(0.3, THRUST_RANGE, u)) + across * strand * 0.055 * u
					var half := across * 0.032 * sin(PI * pow(float(k) / STEPS, 1.6))
					ends.append_array([mid - half, mid + half])
					inks.append(Color(ink, 0.9 * u))
				sketch.quad(ends[0], ends[1], ends[2], ends[3], inks[0], inks[1])
	for i in STEPS:
		var ends: Array[Vector3] = []
		var inks: Array[Color] = []
		for k: int in [i, i + 1]:
			var side := 2.0 * k / STEPS - 1.0
			var way := Vector3.FORWARD.rotated(Vector3.UP, side * ARC)
			ends.append_array([way * (THRUST_RANGE - 0.2 * (1.0 - side * side)), way * THRUST_RANGE])
			inks.append(Color(SPARK, 0.85 * (1.0 - side * side)))
		sketch.quad(ends[0], ends[1], ends[2], ends[3], inks[0], inks[1])
	return sketch.to_node("ThrustStreak")


## A shock ring one metre in radius, flared back toward the wizard so that it shows from the
## side as well, and splinters flying out of it.
static func _make_impact(title: String) -> MeshInstance3D:
	const SIDES := 24
	const SPLINTERS := 9
	var sketch := Sketch.new()
	for i in SIDES:
		var a := Vector2.from_angle(TAU * i / SIDES)
		var b := Vector2.from_angle(TAU * (i + 1) / SIDES)
		sketch.quad(Vector3(a.x, a.y, 0.0) * 0.62, Vector3(b.x, b.y, 0.0) * 0.62,
			Vector3(a.x, a.y, 0.3), Vector3(b.x, b.y, 0.3), Color(AMBER, 0.15), Color(AMBER, 0.95))
	for i in SPLINTERS:
		var angle := TAU * (i + 0.35 * sin(i * 12.9)) / SPLINTERS
		var out := Vector3(cos(angle), sin(angle), 0.25 + 0.25 * sin(i * 7.7))
		var side := Vector3(-sin(angle), cos(angle), 0.0) * 0.06
		var tip := out * (1.25 + 0.2 * sin(i * 4.1))
		sketch.quad(out * 0.3 - side, out * 0.3 + side, tip, tip, SPARK, Color(WOOD, 0.9))
	return sketch.to_node(title)


func get_stats() -> Dictionary:
	return {
		"thrusts_total": thrusts_total, "hits_total": hits_total, "active": _active, "cooldown": cooldown,
		"active_impacts": impacts.reduce(func(sum: int, ring: MeshInstance3D) -> int: return sum + int(ring.visible), 0),
		"built": impacts.size(), "lights": find_children("*", "Light3D", true, false).size(),
	}
