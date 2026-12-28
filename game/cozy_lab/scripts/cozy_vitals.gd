extends Node3D
## What the wizard has to spend: health, stamina and mana, the spells and the Arcane Aegis,
## and what the staff's focus and a potion make of them. Owns the ring of runes that turns
## around the wizard while the Aegis holds.
##
## Keep this node at the origin and call step() once per tick. Nothing here reads input or
## knows the world: whoever swings calls take_damage(), whoever casts calls try_cast_spell()
## for the readied spell or try_cast_named_spell(). What a cast then does is not decided here.

const SPELLS: Array[Dictionary] = [
	{"id": "arcane_bolt", "name": "Arcane Bolt", "cost": 12.0, "cooldown": 0.35, "damage": 1, "speed": 8.5,
		"color": Color("#24C8FF")},
	{"id": "aether_surge", "name": "Aether Surge", "cost": 24.0, "cooldown": 0.65, "damage": 2, "speed": 12.5,
		"color": Color("#EE8BFF")},
	# These three fly nowhere: CozySpells works them.
	{"id": "phase_blink", "name": "Phase Blink", "cost": 16.0, "cooldown": 3.0, "damage": 0, "speed": 0.0,
		"color": Color("#8E9BFF")},
	{"id": "aether_snare", "name": "Aether Snare", "cost": 18.0, "cooldown": 4.0, "damage": 0, "speed": 0.0,
		"color": Color("#2FF0C0")},
	{"id": "starlight_nova", "name": "Starlight Nova", "cost": 28.0, "cooldown": 5.0, "damage": 1, "speed": 0.0,
		"color": Color("#FFC86A")},
]
## The ids of SPELLS, in the same order.
const ALL_OFFENSIVE_SPELLS: Array[String] = ["arcane_bolt", "aether_surge", "phase_blink", "aether_snare", "starlight_nova"]
const STARTER_SPELLS: Array[String] = ["arcane_bolt", "aether_surge", "arcane_aegis"]
const SHIELD_COST := 20.0
const SHIELD_DURATION := 3.0
const SHIELD_COOLDOWN := 5.5        ## counted from the cast

## By staff focus: none, Aetherite Prism, Voidglass Conduit, Astral Heart Core.
const FOCUS_MANA: Array[float] = [100.0, 115.0, 130.0, 150.0]
const FOCUS_COST: Array[float] = [1.0, 1.0, 0.88, 0.82]
const FOCUS_SIPHON: Array[float] = [1.0, 1.15, 1.15, 1.25]

const HIT_GRACE := 0.6              ## nothing hurts again this soon after a hit
const SPRINT_DRAIN := 24.0          ## per second, like the two below
const WALK_REGEN := 13.0
const REST_REGEN := 22.0
const REGEN_DELAY := 0.45
const EXHAUSTION_TIME := 1.6
const EXHAUSTION_FLOOR := 28.0      ## stamina it takes to sprint again after running dry
const CALM_TIME := 4.0              ## without a spell, a ward or a hit, before mana drifts back
const LOW_MANA_FLASH := 0.45

const AEGIS_CYAN := Color("#24C8FF")
const AEGIS_GOLD := Color("#FFD850")
const AEGIS := {"id": "arcane_aegis", "name": "Arcane Aegis", "cost": SHIELD_COST, "cooldown": SHIELD_COOLDOWN,
	"damage": 0, "speed": 0.0, "color": AEGIS_CYAN}
const AEGIS_ALPHA := 0.62
const AEGIS_FADE := 0.25
const AEGIS_PULSE := 0.35           ## how long a blocked hit lights it up

## Strokes of the runes, from corner to corner of a square two units wide.
const RUNES: Array[Array] = [
	[Vector2(0, -1), Vector2(0, 1), Vector2(0, 1), Vector2(0.8, 0.3), Vector2(0, 0.2), Vector2(0.8, -0.5)],
	[Vector2(-0.7, -1), Vector2(0, 1), Vector2(0, 1), Vector2(0.7, -1), Vector2(-0.35, 0), Vector2(0.35, 0)],
	[Vector2(-0.6, -1), Vector2(-0.6, 1), Vector2(0.6, -1), Vector2(0.6, 1), Vector2(-0.6, 0.5), Vector2(0.6, -0.5)],
	[Vector2(0, 1), Vector2(0.7, 0), Vector2(0.7, 0), Vector2(0, -1), Vector2(0, -1), Vector2(-0.7, 0), Vector2(-0.7, 0), Vector2(0, 1)],
	[Vector2(-0.7, 1), Vector2(0.7, -1), Vector2(-0.7, -1), Vector2(0.7, 1)],
]
const RUNE_SHADER := "shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, shadows_disabled, depth_draw_never;
// UV.x picks the ink, UV.y runs once around the ring.
uniform vec3 ink_a : source_color = vec3(1.0);
uniform vec3 ink_b : source_color = vec3(1.0);
uniform float alpha : hint_range(0.0, 1.0) = 1.0;
uniform float surge : hint_range(0.0, 1.0) = 0.0;
uniform float reveal : hint_range(0.0, 1.0) = 0.0;
uniform float clock = 0.0;
const vec3 PHOSPHOR_HOT = vec3(0.1384, 1.0000, 0.4233); // #68FFAE

void fragment() {
	float sweep = 0.5 + 0.5 * sin((UV.y * 3.0 - clock * 0.7) * TAU);
	vec3 ink = mix(mix(ink_a, ink_b, UV.x), PHOSPHOR_HOT, reveal);
	ALBEDO = mix(ink * (0.85 + 0.5 * sweep), vec3(1.4), surge * 0.6);
	ALPHA = clamp(alpha * (0.65 + 0.35 * sweep + surge * 0.4), 0.0, 1.0);
}
"

static var _rune_shader: Shader

var max_health := 100.0
var health := 100.0
var max_stamina := 100.0
var stamina := 100.0
var max_mana := 100.0
var mana := 100.0
var passive_mana_regen := 0.35      ## per second, and only when calm: crystals are the real source

var exhausted := false
var exhaustion_timer := 0.0
var sprinting := false
var staff_focus_tier := 0
var spell_cost_mult := 1.0
var siphon_speed_mult := 1.0        ## for whoever steps the crystals
var unlocked_spells: Array[String] = STARTER_SPELLS.duplicate()
var active_spell := 0               ## in SPELLS
var spell_cooldown := 0.0           ## the bolt and the surge share this one
var spell_cooldowns := {"phase_blink": 0.0, "aether_snare": 0.0, "starlight_nova": 0.0}
var stamina_buff := 0.0             ## seconds left of a sprint that costs less
var stamina_drain_mult := 1.0       ## while it lasts
var shield_timer := 0.0
var shield_cooldown := 0.0
var invulnerable := 0.0
var low_mana_flash := 0.0           ## counts down while the mana bar should shake
var hurt_flash := 0.0
var reveal := 0.0
var aegis: Node3D

var _regen_wait := 0.0
var _calm := 0.0
var _clock := 0.0
var _pulse := 0.0
var _aegis_age := 0.0
var _bands: Array[MeshInstance3D] = []


func _init() -> void:
	name = "CozyVitals"
	aegis = Node3D.new()
	aegis.name = "ArcaneAegis"
	aegis.visible = false
	add_child(aegis)
	_bands = [rune_ring("GroundRunes", 1.05, 0.24, 18, AEGIS_CYAN, AEGIS_GOLD),
		rune_ring("WaistRunes", 0.82, 0.15, 14, AEGIS_GOLD, AEGIS_CYAN)]
	_bands[0].position.y = 0.07
	_bands[1].position.y = 0.72
	for band in _bands:
		aegis.add_child(band)


## Everything back to full, as at the start of a run. The staff's focus and the spells learnt
## are kept; what a potion or a charm gave is not.
func reset() -> void:
	health = max_health
	stamina = max_stamina
	mana = max_mana
	exhausted = false
	sprinting = false
	stamina_drain_mult = 1.0
	for id: String in spell_cooldowns:
		spell_cooldowns[id] = 0.0
	for timer: StringName in [&"exhaustion_timer", &"spell_cooldown", &"shield_timer", &"shield_cooldown",
			&"invulnerable", &"low_mana_flash", &"hurt_flash", &"stamina_buff", &"_regen_wait", &"_calm",
			&"_pulse", &"_aegis_age"]:
		set(timer, 0.0)
	aegis.visible = false


## One tick. `player_pos` is where the wizard's feet are. The result says whether the wizard
## may sprint this tick, and when exhaustion begins or ends.
func step(dt: float, player_pos: Vector3, moving: bool, wants_sprint: bool, siphoning: bool) -> Dictionary:
	spell_cooldown = maxf(0.0, spell_cooldown - dt)
	for id: String in spell_cooldowns:
		spell_cooldowns[id] = maxf(0.0, spell_cooldowns[id] - dt)
	shield_cooldown = maxf(0.0, shield_cooldown - dt)
	invulnerable = maxf(0.0, invulnerable - dt)
	low_mana_flash = maxf(0.0, low_mana_flash - dt)
	hurt_flash = maxf(0.0, hurt_flash - dt)

	var was_exhausted := exhausted
	sprinting = wants_sprint and moving and not siphoning and can_sprint()
	_step_stamina(dt, moving)
	_step_mana(dt)
	_step_aegis(dt, player_pos)
	return {
		"sprinting_allowed": sprinting,
		"stamina_ratio": stamina / max_stamina,
		"exhausted": exhausted,
		"exhaustion_started": exhausted and not was_exhausted,
		"exhaustion_ended": was_exhausted and not exhausted,
	}


# Health

## A blow lands. The Aegis swallows it whole; just after a hit there is a moment's grace.
func take_damage(amount: float) -> Dictionary:
	var blocked := shield_timer > 0.0
	var damage := 0.0
	if blocked:
		_pulse = AEGIS_PULSE
	elif invulnerable <= 0.0 and amount > 0.0 and health > 0.0:
		damage = minf(amount, health)
		health -= damage
		invulnerable = HIT_GRACE
		hurt_flash = HIT_GRACE
	if blocked or damage > 0.0:
		_calm = 0.0
	return {"blocked": blocked, "damage": damage, "defeated": is_defeated()}


## Returns how much was healed.
func heal(amount: float) -> float:
	var before := health
	health = clampf(health + maxf(0.0, amount), 0.0, max_health)
	return health - before


func is_defeated() -> bool:
	return health <= 0.0


# Stamina

func can_sprint() -> bool:
	return not exhausted and stamina > 0.0 and not is_defeated()


## Returns how much came back. One who has run dry still has to catch their breath.
func restore_stamina(amount: float) -> float:
	var before := stamina
	stamina = clampf(stamina + maxf(0.0, amount), 0.0, max_stamina)
	return stamina - before


## Sprinting costs only `drain_mult` of what it did, for so many seconds. A second one on top
## of the first keeps the longer time and the lower cost of the two.
func apply_stamina_buff(seconds: float, drain_mult := 0.5) -> void:
	if seconds <= 0.0 or is_defeated():
		return
	drain_mult = clampf(drain_mult, 0.0, 1.0)
	stamina_drain_mult = minf(stamina_drain_mult, drain_mult) if stamina_buff > 0.0 else drain_mult
	stamina_buff = maxf(stamina_buff, seconds)


func _step_stamina(dt: float, moving: bool) -> void:
	exhaustion_timer = maxf(0.0, exhaustion_timer - dt)
	if sprinting:
		stamina = maxf(0.0, stamina - SPRINT_DRAIN * stamina_drain_mult * dt)
		_regen_wait = REGEN_DELAY
		if stamina <= 0.0:
			exhausted = true
			exhaustion_timer = EXHAUSTION_TIME
	elif _regen_wait > 0.0:
		_regen_wait = maxf(0.0, _regen_wait - dt)
	else:
		stamina = minf(max_stamina, stamina + (WALK_REGEN if moving else REST_REGEN) * dt)
	if exhausted and exhaustion_timer <= 0.0 and stamina >= EXHAUSTION_FLOOR:
		exhausted = false
	stamina_buff = maxf(0.0, stamina_buff - dt)
	if stamina_buff <= 0.0:
		stamina_drain_mult = 1.0


# Mana and spells

## Sets the crystal in the staff, from 0 for none to 3. A full pool stays full.
func set_staff_focus_tier(tier: int) -> void:
	var was_full := mana >= max_mana
	staff_focus_tier = clampi(tier, 0, FOCUS_MANA.size() - 1)
	max_mana = FOCUS_MANA[staff_focus_tier]
	spell_cost_mult = FOCUS_COST[staff_focus_tier]
	siphon_speed_mult = FOCUS_SIPHON[staff_focus_tier]
	mana = max_mana if was_full else minf(mana, max_mana)


## The spells the wizard knows. Those of the starter kit are never forgotten, and ids that
## are no spell are passed over.
func set_unlocked_spells(list: Array) -> void:
	var known: Array[String] = []
	for id: String in ALL_OFFENSIVE_SPELLS + [AEGIS.id]:
		if id in STARTER_SPELLS or id in list:
			known.append(id)
	unlocked_spells = known
	if not is_spell_unlocked(ALL_OFFENSIVE_SPELLS[active_spell]):
		active_spell = 0


func is_spell_unlocked(id: String) -> bool:
	return id in unlocked_spells


## A spell as it is cast with this staff, `cost` included, or {} if there is none by that id.
func get_spell(id: String) -> Dictionary:
	var spell: Dictionary = AEGIS
	if id != AEGIS.id:
		var i := ALL_OFFENSIVE_SPELLS.find(id)
		if i < 0:
			return {}
		spell = SPELLS[i]
	if spell_cost_mult != 1.0:
		spell = spell.duplicate()
		spell.cost *= spell_cost_mult
	return spell


func get_spell_cost(id: String) -> float:
	return get_spell(id).get("cost", 0.0)


## Seconds until it can be cast again.
func get_spell_cooldown(id: String) -> float:
	return shield_cooldown if id == AEGIS.id else spell_cooldowns.get(id, spell_cooldown)


func get_active_spell() -> Dictionary:
	return get_spell(ALL_OFFENSIVE_SPELLS[active_spell])


## Readies the next spell the wizard knows, or the one before with -1, and returns it.
func cycle_spell(dir := 1) -> Dictionary:
	for i in absi(dir):
		active_spell = posmod(active_spell + signi(dir), SPELLS.size())
		while not is_spell_unlocked(ALL_OFFENSIVE_SPELLS[active_spell]):
			active_spell = posmod(active_spell + signi(dir), SPELLS.size())
	return get_active_spell()


## Pays for the active spell. `reason` is empty when it is cast, otherwise "cooldown",
## "insufficient_mana" or "defeated".
func try_cast_spell() -> Dictionary:
	return try_cast_named_spell(ALL_OFFENSIVE_SPELLS[active_spell])


## Pays for any spell, readied or not, the Aegis too. The same reasons as try_cast_spell(),
## or "locked" for one the wizard does not know.
func try_cast_named_spell(id: String) -> Dictionary:
	var spell := get_spell(id)
	if not is_spell_unlocked(id):
		return {"ok": false, "spell": spell, "reason": "locked"}
	if id == AEGIS.id:
		return {"spell": spell}.merged(try_cast_shield())
	var reason := _pay(spell.cost, get_spell_cooldown(id))
	if reason == "":
		if spell_cooldowns.has(id):
			spell_cooldowns[id] = spell.cooldown
		else:
			spell_cooldown = spell.cooldown
	return {"ok": reason == "", "spell": spell, "reason": reason}


## Raises the Aegis. The same reasons as try_cast_spell().
func try_cast_shield() -> Dictionary:
	var reason := _pay(get_spell_cost(AEGIS.id), shield_cooldown)
	if reason == "":
		_raise_aegis(SHIELD_DURATION)
		shield_cooldown = SHIELD_COOLDOWN
	return {"ok": reason == "", "duration": SHIELD_DURATION, "cooldown": shield_cooldown, "reason": reason}


## Returns how much there was room for.
func restore_mana(amount: float) -> float:
	var before := mana
	mana = clampf(mana + maxf(0.0, amount), 0.0, max_mana)
	return mana - before


func is_shielded() -> bool:
	return shield_timer > 0.0


func _pay(cost: float, cooldown: float) -> String:
	if is_defeated():
		return "defeated"
	if cooldown > 0.0:
		return "cooldown"
	if mana < cost:
		low_mana_flash = LOW_MANA_FLASH
		return "insufficient_mana"
	mana -= cost
	_calm = 0.0
	return ""


func _step_mana(dt: float) -> void:
	_calm = 0.0 if shield_timer > 0.0 else _calm + dt
	if _calm >= CALM_TIME and not is_defeated():
		restore_mana(passive_mana_regen * dt)


# The Aegis

## A ward from a charm or a scroll: it blocks as the Aegis does, but costs nothing and leaves
## the spell itself ready. It never cuts short one that is already up.
func apply_aegis_buff(seconds: float) -> void:
	if seconds > 0.0 and not is_defeated():
		_raise_aegis(seconds)


func _raise_aegis(seconds: float) -> void:
	if shield_timer <= 0.0:
		_aegis_age = 0.0
	shield_timer = maxf(shield_timer, seconds)


func _step_aegis(dt: float, player_pos: Vector3) -> void:
	shield_timer = maxf(0.0, shield_timer - dt)
	_pulse = maxf(0.0, _pulse - dt)
	aegis.visible = shield_timer > 0.0
	if not aegis.visible:
		return
	_clock += dt
	_aegis_age += dt
	aegis.position = player_pos
	var shown := minf(1.0, minf(_aegis_age, shield_timer) / AEGIS_FADE)
	var surge := _pulse / AEGIS_PULSE
	aegis.scale = Vector3.ONE * (lerpf(0.7, 1.0, smoothstep(0.0, 1.0, shown)) + 0.14 * surge)
	_bands[0].rotation.y = _clock * 0.7
	_bands[1].rotation = Vector3(0.14 * sin(_clock * 1.3), -_clock * 1.1, 0.14 * cos(_clock * 1.3))
	for band in _bands:
		var ink: ShaderMaterial = band.material_override
		ink.set_shader_parameter("alpha", AEGIS_ALPHA * shown)
		ink.set_shader_parameter("surge", surge)
		ink.set_shader_parameter("clock", _clock)


## A flat ring of runes between two thin circles, in two inks by turns. The material is its
## own; it takes "alpha", "surge", "clock" and "reveal".
static func rune_ring(title: String, radius: float, band: float, runes: int, ink_a: Color, ink_b: Color) -> MeshInstance3D:
	const ARCS := 64
	var pts := PackedVector3Array()
	var uvs := PackedVector2Array()
	# A quad from four spots given as (angle, radius).
	var quad := func(a: Vector2, b: Vector2, c: Vector2, d: Vector2, ink: float) -> void:
		for p: Vector2 in [a, b, c, a, c, d]:
			pts.append(Vector3(cos(p.x) * p.y, 0.0, sin(p.x) * p.y))
			uvs.append(Vector2(ink, p.x / TAU))
	for rim: Vector2 in [Vector2(radius - 0.022, radius), Vector2(radius - band, radius - band + 0.014)]:
		for i in ARCS:
			var a := TAU * i / ARCS
			var b := TAU * (i + 1) / ARCS
			quad.call(Vector2(a, rim.x), Vector2(a, rim.y), Vector2(b, rim.y), Vector2(b, rim.x), 0.0)
	var middle := radius - band * 0.5
	var tall := band * 0.30
	for i in runes:
		var strokes: Array = RUNES[(i * 3) % RUNES.size()]
		for s in range(0, strokes.size(), 2):
			var from: Vector2 = strokes[s] * tall
			var to: Vector2 = strokes[s + 1] * tall
			var side := (to - from).orthogonal().normalized() * band * 0.045
			var corners: Array[Vector2] = []
			for p: Vector2 in [from - side, from + side, to + side, to - side]:
				corners.append(Vector2(TAU * (i + 0.5) / runes + p.x / middle, middle + p.y))
			quad.call(corners[0], corners[1], corners[2], corners[3], float(i % 2))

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

	if _rune_shader == null:
		_rune_shader = Shader.new()
		_rune_shader.code = RUNE_SHADER
	var ink := ShaderMaterial.new()
	ink.shader = _rune_shader
	ink.set_shader_parameter("ink_a", ink_a)
	ink.set_shader_parameter("ink_b", ink_b)
	var node := MeshInstance3D.new()
	node.name = title
	node.mesh = mesh
	node.material_override = ink
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return node


# Looks and numbers

func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for band in _bands:
		band.material_override.set_shader_parameter("reveal", reveal)


## All the HUD needs, in one dictionary. `spell_cooldown` is the active spell's.
func get_stats() -> Dictionary:
	var spell := get_active_spell()
	var cooldowns := {}
	for id in ALL_OFFENSIVE_SPELLS:
		cooldowns[id] = get_spell_cooldown(id)
	return {
		"health": health, "max_health": max_health, "health_ratio": health / max_health,
		"stamina": stamina, "max_stamina": max_stamina, "stamina_ratio": stamina / max_stamina,
		"mana": mana, "max_mana": max_mana, "mana_ratio": mana / max_mana,
		"exhausted": exhausted, "exhaustion_timer": exhaustion_timer, "sprinting": sprinting,
		"active_spell": active_spell, "spell": spell, "spell_cooldown": cooldowns[spell.id],
		"can_afford_spell": mana >= spell.cost, "spell_cooldowns": cooldowns, "unlocked_spells": unlocked_spells.duplicate(),
		"staff_focus_tier": staff_focus_tier, "spell_cost_mult": spell_cost_mult, "siphon_speed_mult": siphon_speed_mult,
		"shield_cost": get_spell_cost(AEGIS.id), "stamina_buff": stamina_buff, "stamina_drain_mult": stamina_drain_mult,
		"shield_active": is_shielded(), "shield_timer": shield_timer, "shield_cooldown": shield_cooldown,
		"invulnerable": invulnerable > 0.0, "low_mana_flash": low_mana_flash, "hurt_flash": hurt_flash,
		"defeated": is_defeated(),
	}
