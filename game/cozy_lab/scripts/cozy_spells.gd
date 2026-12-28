extends Node3D
## The spells that fly nowhere, Phase Blink, Aether Snare and Starlight Nova, and the three
## forbidden scrolls: where they land, whom they are said to touch, and how they look.
##
## Keep this node at the origin and call step() once per tick. Nothing here is paid for:
## CozyVitals takes the mana and counts the cooldowns. Nor does anything here move the wizard
## or hurt anybody. A cast returns what happened and tells the callables below, as many as
## are set. It all glows by itself, without a single light.

const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")

const BLINK_RANGE := 4.5
const BLINK_STEP := 0.25
const BLINK_LEDGE := 0.5            ## the tallest rise or drop within one step, as CozyPlayer.MAX_STEP
const BODY_R := 0.3                 ## the wizard's, as CozyPlayer walks

const SNARE_REACH := 12.0
const SNARE_RADIUS := 2.6
const SNARE_TIME := 3.5
const SNARE_DROP := 0.45            ## more than a castle slab is thick, less than CozyCastle.STEP_REACH

const NOVA_RADIUS := 4.5
const NOVA_TIME := 0.45
const NOVA_DAMAGE := 1
const NOVA_PUSH := 3.2
const NOVA_REVEAL := 1.2            ## how long what hides stays shown

const WARD_TIME := 6.0
const WARD_RADIUS := 6.0
const RECALL_POS := Vector3(10.0, 0.4, 12.0)
const SURGE_ANGLES: Array[float] = [-14.0, 0.0, 14.0]
const SURGE_DAMAGE := 2
const SURGE_HEIGHT := 1.1           ## above the feet, where the bolts set out

const CYAN := Color("#24C8FF")
const WAYSTONE := Color("#5FF4FF")
const VIOLET := Color("#A56BFF")
const EMERALD := Color("#2FF09A")
const GOLD := Color("#FFD850")
const AMBER := Color("#FFA63C")

const LIFT := 0.08                  ## of the runes, off the ground
const LIVES := {"depart": 0.55, "arrive": 0.65, "snare": SNARE_TIME, "nova": NOVA_TIME, "ward": WARD_TIME,
	"recall": 1.6, "surge": 0.5}

const VEIL_SHADER := "shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, shadows_disabled, depth_draw_never;
// UV.x runs once around, UV.y from the foot to the top.
uniform vec3 ink_a : source_color = vec3(1.0);
uniform vec3 ink_b : source_color = vec3(1.0);
uniform float thins : hint_range(0.0, 1.0) = 1.0;
uniform float bands = 5.0;
uniform float alpha : hint_range(0.0, 1.0) = 1.0;
uniform float surge : hint_range(0.0, 1.0) = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE

void fragment() {
	float band = smoothstep(0.72, 1.0, fract(UV.y * bands - clock));
	float seam = smoothstep(0.90, 1.0, abs(fract(UV.x * 24.0) * 2.0 - 1.0));
	vec3 ink = mix(mix(ink_a, ink_b, UV.y), PHOSPHOR_HOT, reveal);
	ALBEDO = mix(ink * (0.85 + 0.6 * band), vec3(1.4), surge * 0.5);
	ALPHA = clamp(alpha * (1.0 - thins * UV.y) * (0.14 + 0.45 * band + 0.3 * seam + 0.3 * surge), 0.0, 1.0);
}
"

static var _veil_shader: Shader


## One spell's glow. They are kept and used again.
class Effect extends Node3D:
	var kind := ""
	var life := 0.0
	var age := 0.0
	var parts: Array[MeshInstance3D] = []


## For ground with floors above one another, as CozyPlayer's. Where they are set they answer
## instead of those of setup(), except that a height of NAN means the plain ground counts.
var height_3d_fn := Callable()      ## (x, z, ref_y) -> float
var walkable_3d_fn := Callable()    ## (x, z, ref_y) -> bool
var blocked_3d_fn := Callable()     ## (x, z, radius, ref_y) -> bool

var on_snare_fn := Callable()       ## (center, radius, duration): whoever is inside is held
var on_nova_fn := Callable()        ## (center, radius, damage, push_dist): whoever is inside is hurt and thrown back
var on_reveal_fn := Callable()      ## (center, radius, seconds): what hides there is shown
var on_ward_fn := Callable()        ## (seconds): nothing hurts the wizard, as CozyVitals.apply_aegis_buff()

var reveal := 0.0
var reveal_pulse := 0.0             ## 1 as a nova bursts, then down to 0
var effects: Array[Effect] = []
var casts := {}                     ## spell or scroll -> how often since reset()

var _height_fn := Callable()
var _walkable_fn := Callable()
var _blocked_fn := Callable()


func _init() -> void:
	name = "CozySpells"
	for kind: String in LIVES:
		_build(kind)


## `height_fn(x, z) -> float`, `walkable_fn(x, z) -> bool` and `blocked_fn(x, z, radius) -> bool`.
func setup(height_fn: Callable, walkable_fn: Callable, blocked_fn: Callable) -> void:
	_height_fn = height_fn
	_walkable_fn = walkable_fn
	_blocked_fn = blocked_fn


## Puts out every glow and forgets the count.
func reset() -> void:
	for effect in effects:
		effect.visible = false
	reveal_pulse = 0.0
	casts.clear()


func step(dt: float) -> void:
	reveal_pulse = maxf(0.0, reveal_pulse - dt / NOVA_REVEAL)
	for effect in effects:
		if not effect.visible:
			continue
		effect.age += dt
		if effect.age >= effect.life - 1e-4:
			effect.visible = false
		else:
			_animate(effect)


# Phase Blink

## Warps up to 4.5 m along the level part of `aim_dir`, from the floor at height `ref_y`. When
## there is no room for even one step `ok` is false, and `dest` is where the wizard stands.
func cast_phase_blink(from_pos: Vector3, aim_dir: Vector3, ref_y: float) -> Dictionary:
	var jump := find_blink(from_pos, aim_dir, ref_y)
	if jump.ok:
		_count("phase_blink")
		var here := Vector3(from_pos.x, _floor_at(from_pos, ref_y), from_pos.z)
		_glow("depart", here)
		_glow("arrive", jump.dest)
	return jump


## Where a blink would end, without casting it: ask before the mana is spent. `reason` says
## what cut it short: "wall", "cliff", "unwalkable", "aim" for no direction, or "" for nothing.
func find_blink(from_pos: Vector3, aim_dir: Vector3, ref_y: float) -> Dictionary:
	var way := Vector2(aim_dir.x, aim_dir.z)
	var dest := Vector3(from_pos.x, _floor_at(from_pos, ref_y), from_pos.z)
	if not way.is_finite() or way.length_squared() < 1e-8:
		return {"ok": false, "dest": dest, "dist": 0.0, "reason": "aim"}
	way = way.normalized()
	var dist := 0.0
	var reason := ""
	for i in range(1, roundi(BLINK_RANGE / BLINK_STEP) + 1):
		var x := from_pos.x + way.x * BLINK_STEP * i
		var z := from_pos.z + way.y * BLINK_STEP * i
		var y := _ground_at(x, z, dest.y)
		reason = _what_stops(x, y, z, dest.y)
		if reason != "":
			break
		dest = Vector3(x, y, z)
		dist = BLINK_STEP * i
	return {"ok": dist > 0.0, "dest": dest, "dist": dist, "reason": reason}


## The spot must be open both from the last step's height and from its own, or the wizard
## would arrive stuck.
func _what_stops(x: float, y: float, z: float, from_y: float) -> String:
	if _is_blocked(x, z, from_y):
		return "wall"
	if is_nan(y) or absf(y - from_y) > BLINK_LEDGE:
		return "cliff"
	if _is_blocked(x, z, y):
		return "wall"
	return "" if _can_stand(x, z, from_y) and _can_stand(x, z, y) else "unwalkable"


# Aether Snare

## Lays a snare on the floor under `aim_world`, or as far towards it as 12 m from `origin` allow.
## `ok` is false only when the aim is no place at all.
func cast_aether_snare(origin: Vector3, aim_world: Vector3) -> Dictionary:
	if not aim_world.is_finite():
		return {"ok": false, "center": origin, "radius": 0.0, "duration": 0.0, "reason": "aim"}
	var far := Vector2(aim_world.x - origin.x, aim_world.z - origin.z).length()
	var center := origin.lerp(aim_world, minf(1.0, SNARE_REACH / maxf(far, 1e-4)))
	# A little lower, or aiming at a ceiling would lay it on the floor above.
	center.y = _floor_at(center, center.y - SNARE_DROP)
	_count("aether_snare")
	_glow("snare", center, SNARE_RADIUS)
	if on_snare_fn.is_valid():
		on_snare_fn.call(center, SNARE_RADIUS, SNARE_TIME)
	return {"ok": true, "center": center, "radius": SNARE_RADIUS, "duration": SNARE_TIME}


# Starlight Nova

## Bursts around `center`, the wizard's feet.
func cast_starlight_nova(center: Vector3) -> Dictionary:
	_count("starlight_nova")
	_glow("nova", center, NOVA_RADIUS)
	reveal_pulse = 1.0
	if on_nova_fn.is_valid():
		on_nova_fn.call(center, NOVA_RADIUS, NOVA_DAMAGE, NOVA_PUSH)
	if on_reveal_fn.is_valid():
		on_reveal_fn.call(center, NOVA_RADIUS, NOVA_REVEAL)
	return {"ok": true, "center": center, "radius": NOVA_RADIUS, "damage": NOVA_DAMAGE, "push_dist": NOVA_PUSH}


# Forbidden scrolls

## Reads a scroll out: "time_ward", "astral_recall" or "chain_surge". `action` is what is left
## to the caller: "ward" (already done where on_ward_fn is set), "recall" to `recall_pos` or
## "bolts" to be cast. `ok` is false for any other scroll, and for a surge without a direction:
## then the scroll is not used up.
func cast_forbidden_scroll(scroll_kind: String, player_pos: Vector3, aim_dir: Vector3) -> Dictionary:
	match scroll_kind:
		"time_ward":
			_glow("ward", player_pos, WARD_RADIUS)
			if on_ward_fn.is_valid():
				on_ward_fn.call(WARD_TIME)
			if on_snare_fn.is_valid():
				on_snare_fn.call(player_pos, WARD_RADIUS, WARD_TIME)
			_count(scroll_kind)
			return {"ok": true, "action": "ward", "center": player_pos, "radius": WARD_RADIUS, "duration": WARD_TIME}
		"astral_recall":
			_glow("recall", player_pos)
			_glow("recall", RECALL_POS)
			_count(scroll_kind)
			return {"ok": true, "action": "recall", "recall_pos": RECALL_POS}
		"chain_surge":
			if not aim_dir.is_finite() or aim_dir.length_squared() < 1e-8:
				return {"ok": false, "action": "", "reason": "aim"}
			_glow("surge", player_pos)
			_count(scroll_kind)
			return {"ok": true, "action": "bolts", "bolts": _fan(player_pos, aim_dir.normalized())}
	return {"ok": false, "action": "", "reason": "unknown"}


## Each bolt is an Aether Surge with a place and a heading, so it can be cast as the spell it is.
func _fan(player_pos: Vector3, aim: Vector3) -> Array[Dictionary]:
	var surge := Vitals.SPELLS[Vitals.ALL_OFFENSIVE_SPELLS.find("aether_surge")]
	var bolts: Array[Dictionary] = []
	for angle in SURGE_ANGLES:
		bolts.append(surge.merged({
			"origin": player_pos + Vector3.UP * SURGE_HEIGHT,
			"dir": aim.rotated(Vector3.UP, deg_to_rad(angle)),
			"angle": angle, "damage": SURGE_DAMAGE, "cost": 0.0,
		}, true))
	return bolts


func _count(what: String) -> void:
	casts[what] = casts.get(what, 0) + 1


# The ground

func _ground_at(x: float, z: float, ref_y: float) -> float:
	if height_3d_fn.is_valid():
		var y: float = height_3d_fn.call(x, z, ref_y)
		if not is_nan(y):
			return y
	return _height_fn.call(x, z) if _height_fn.is_valid() else NAN


## As _ground_at(), but where there is no ground `ref_y` must do.
func _floor_at(pos: Vector3, ref_y: float) -> float:
	var y := _ground_at(pos.x, pos.z, ref_y)
	return ref_y if is_nan(y) else y


## Before setup() nothing is known to be open, so nothing is.
func _can_stand(x: float, z: float, ref_y: float) -> bool:
	if walkable_3d_fn.is_valid():
		return walkable_3d_fn.call(x, z, ref_y)
	return _walkable_fn.is_valid() and _walkable_fn.call(x, z)


func _is_blocked(x: float, z: float, ref_y: float) -> bool:
	if blocked_3d_fn.is_valid():
		return blocked_3d_fn.call(x, z, BODY_R, ref_y)
	return not _blocked_fn.is_valid() or _blocked_fn.call(x, z, BODY_R)


## Flat on the ground, tilted with it over a circle of that radius.
func _lie_at(at: Vector3, radius: float) -> Transform3D:
	var e := radius * 0.6
	# What lies across a ledge, or a floor below, is no slope: count it as level.
	var rise := func(dx: float, dz: float) -> float:
		var by := _ground_at(at.x + dx, at.z + dz, at.y) - at.y
		return by if absf(by) < e * 0.7 else 0.0
	var normal := Vector3(rise.call(-e, 0.0) - rise.call(e, 0.0), 2.0 * e, rise.call(0.0, -e) - rise.call(0.0, e)).normalized()
	return Transform3D(Basis(Quaternion(Vector3.UP, normal)), at + normal * LIFT)


# Looks

## Lights one up. Only when all of a kind are still burning is another built.
func _glow(kind: String, at: Vector3, radius := 0.8) -> void:
	var effect: Effect = null
	for idle in effects:
		if idle.kind == kind and not idle.visible:
			effect = idle
			break
	if effect == null:
		effect = _build(kind)
	effect.age = 0.0
	effect.transform = _lie_at(at, radius)
	effect.visible = true
	_animate(effect)


func _build(kind: String) -> Effect:
	var effect := Effect.new()
	effect.kind = kind
	effect.life = LIVES[kind]
	effect.name = kind.capitalize() + str(effects.size())
	effect.visible = false
	match kind:
		"depart", "arrive":
			effect.parts = [Vitals.rune_ring("Ground", 0.85, 0.22, 14, CYAN, VIOLET),
				Vitals.rune_ring("Rising", 0.62, 0.15, 10, VIOLET, CYAN),
				_veil("Shimmer", _wall(0.45, 1.9), CYAN, VIOLET, 1.0, 4.0)]
		"snare":
			effect.parts = [Vitals.rune_ring("Rim", SNARE_RADIUS, 0.42, 30, CYAN, EMERALD),
				Vitals.rune_ring("Knot", 1.6, 0.28, 18, EMERALD, CYAN),
				_veil("Fence", _wall(SNARE_RADIUS, 0.7), EMERALD, CYAN, 1.0, 2.0)]
		"nova":
			effect.parts = [Vitals.rune_ring("Front", NOVA_RADIUS, 0.70, 36, GOLD, VIOLET),
				Vitals.rune_ring("Wake", 3.3, 0.45, 26, VIOLET, GOLD),
				_veil("Wave", _wall(NOVA_RADIUS, 1.1), GOLD, VIOLET, 1.0, 2.0)]
		"ward":
			effect.parts = [Vitals.rune_ring("Rim", WARD_RADIUS, 0.55, 48, GOLD, AMBER),
				Vitals.rune_ring("Dial", 4.4, 1.0, 12, AMBER, GOLD),
				Vitals.rune_ring("OuterHoop", 1.9, 0.20, 24, GOLD, AMBER),
				Vitals.rune_ring("InnerHoop", 1.6, 0.18, 20, AMBER, GOLD),
				_veil("Sphere", _dome(WARD_RADIUS), AMBER, GOLD, 0.35, 7.0)]
		"recall":
			effect.parts = [Vitals.rune_ring("Ground", 1.45, 0.30, 20, WAYSTONE, CYAN),
				Vitals.rune_ring("Rising", 1.05, 0.22, 14, CYAN, WAYSTONE),
				_veil("Pillar", _wall(0.95, 9.0), WAYSTONE, CYAN, 1.0, 9.0),
				_veil("Core", _wall(0.45, 9.0), WAYSTONE, WAYSTONE, 0.8, 6.0)]
		"surge":
			effect.parts = [Vitals.rune_ring("Outer", 1.4, 0.30, 18, VIOLET, CYAN),
				Vitals.rune_ring("Inner", 0.95, 0.22, 12, CYAN, VIOLET)]
	for part in effect.parts:
		effect.add_child(part)
		part.material_override.set_shader_parameter("reveal", reveal)
	add_child(effect)
	effects.append(effect)
	return effect


func _animate(effect: Effect) -> void:
	var t := effect.age
	var left := effect.life - t
	var u := t / effect.life
	var parts := effect.parts
	var shown := 1.0 - u * u
	var surge := 1.0 - u
	match effect.kind:
		"depart":
			parts[0].scale = Vector3.ONE * lerpf(1.0, 0.35, u)
			parts[1].position.y = 1.8 * smoothstep(0.0, 1.0, u)
			parts[2].scale = Vector3(1.0 - 0.8 * u, 1.0 + 0.4 * u, 1.0 - 0.8 * u)
		"arrive":
			parts[0].scale = Vector3.ONE * lerpf(0.35, 1.1, sqrt(u))
			parts[1].position.y = 1.8 * (1.0 - smoothstep(0.0, 1.0, u))
			parts[2].scale = Vector3(0.3 + 0.8 * u, 1.3 - 0.5 * u, 0.3 + 0.8 * u)
		"snare":
			shown = minf(1.0, minf(t / 0.12, left / 0.35))
			surge = maxf(0.0, 1.0 - t / 0.4)
			# It draws shut around whoever stands in it.
			var shut := lerpf(1.35, 1.0, smoothstep(0.0, 0.25, t))
			parts[0].scale = Vector3.ONE * shut
			parts[1].scale = Vector3.ONE * (shut + 0.08 * sin(t * 5.0))
			parts[2].scale = Vector3(shut, 1.0, shut)
		"nova":
			var wide := lerpf(0.08, 1.0, 1.0 - (1.0 - u) * (1.0 - u))
			parts[0].scale = Vector3.ONE * wide
			parts[1].scale = Vector3.ONE * wide * wide
			parts[2].scale = Vector3(wide, 1.0 - 0.6 * u, wide)
		"ward":
			shown = minf(1.0, minf(t / 0.3, left / 0.6))
			surge = maxf(0.0, 1.0 - t / 0.6)
			var open := lerpf(0.2, 1.0, 1.0 - pow(1.0 - minf(1.0, t / 0.45), 3.0))
			for part in [parts[0], parts[1], parts[4]]:
				part.scale = Vector3.ONE * open
			for hoop in [parts[2], parts[3]]:
				hoop.position.y = 1.2
			parts[2].rotation = Vector3(PI * 0.5, t * 0.9, 0.0)
			parts[3].rotation = Vector3(t * 1.2, 0.0, PI * 0.5)
		"recall":
			shown = minf(1.0, minf(t / 0.12, left / 0.7))
			surge = maxf(0.0, 1.0 - t / 0.5)
			var thin := lerpf(1.0, 0.2, smoothstep(0.4, 1.0, u))
			parts[1].position.y = 3.0 * u
			parts[2].scale = Vector3(thin, 1.0, thin)
			parts[3].scale = Vector3(thin, 1.0, thin)
		"surge":
			parts[0].scale = Vector3.ONE * lerpf(0.4, 1.7, sqrt(u))
			parts[1].scale = Vector3.ONE * lerpf(0.4, 1.3, sqrt(u))
	if effect.kind != "surge" and effect.kind != "ward":
		parts[0].rotation.y = t * 0.9
		parts[1].rotation.y = -t * 1.4
	elif effect.kind == "ward":
		# The dial ticks where all else turns.
		parts[0].rotation.y = t * 0.12
		parts[1].rotation.y = -floorf(t * 2.0) * TAU / 48.0
	for part in parts:
		var ink: ShaderMaterial = part.material_override
		ink.set_shader_parameter("alpha", shown)
		ink.set_shader_parameter("surge", surge)
		ink.set_shader_parameter("clock", t)


## An upright wall around a circle, as a profile for _veil(): radius and height from the foot up.
static func _wall(radius: float, height: float) -> PackedVector2Array:
	return PackedVector2Array([Vector2(radius, 0.0), Vector2(radius, height)])


static func _dome(radius: float) -> PackedVector2Array:
	const ARCS := 12
	var profile := PackedVector2Array()
	for i in ARCS + 1:
		profile.append(Vector2.from_angle(PI * 0.5 * i / ARCS) * radius)
	return profile


## A sheet of light, turned from its profile. `thins` is how much of it is gone at the top.
static func _veil(title: String, profile: PackedVector2Array, ink_a: Color, ink_b: Color, thins: float, bands: float) -> MeshInstance3D:
	const SIDES := 48
	var pts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var last := profile.size() - 1
	for i in SIDES:
		for j in last:
			for corner: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
				var around := float(i + corner.x) / SIDES
				var p := profile[j + corner.y]
				pts.append(Vector3(cos(around * TAU) * p.x, p.y, sin(around * TAU) * p.x))
				uvs.append(Vector2(around, float(j + corner.y) / last))
	var normals := PackedVector3Array()
	normals.resize(pts.size())
	normals.fill(Vector3.UP)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = pts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)

	if _veil_shader == null:
		_veil_shader = Shader.new()
		_veil_shader.code = VEIL_SHADER
	var ink := ShaderMaterial.new()
	ink.shader = _veil_shader
	ink.set_shader_parameter("ink_a", ink_a)
	ink.set_shader_parameter("ink_b", ink_b)
	ink.set_shader_parameter("thins", thins)
	ink.set_shader_parameter("bands", bands)
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = ink
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for effect in effects:
		for part in effect.parts:
			part.material_override.set_shader_parameter("reveal", reveal)


func get_stats() -> Dictionary:
	var active := {}
	for effect in effects:
		if effect.visible:
			active[effect.kind] = active.get(effect.kind, 0) + 1
	return {
		"active_effects": active.values().reduce(func(sum: int, n: int) -> int: return sum + n, 0), "active": active,
		"casts_total": casts.values().reduce(func(sum: int, n: int) -> int: return sum + n, 0), "casts": casts.duplicate(),
		"reveal_pulse": reveal_pulse, "built": effects.size(),
		"lights": find_children("*", "Light3D", true, false).size(),
	}
