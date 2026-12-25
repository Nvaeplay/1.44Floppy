extends Node3D
## What grows wild and can be picked: mushrooms, herbs, berries, flowers, ferns and roots, at
## curated spots of all eight regions. Holding F picks one; its stub stays until reset().
## The trees, reeds and ferns of the scenery are not its business.
##
## Knows the world only through the callables given to setup(). Keep this node at the origin
## and call step() once per tick. Plants glow by themselves: there are no lights here.

const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Layout := preload("res://cozy_lab/scripts/cozy_layout.gd")
const Pal := preload("res://diorama/scripts/diorama_palette.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")

const REACH := 2.1
const STOREY := 1.8                 ## a plant this far above or below is on another floor
const HOLD := {"common": 0.55, "uncommon": 0.55, "rare": 0.85, "epic": 0.85, "legendary": 0.85}
const CLEARANCE := 0.3              ## open ground a plant asks for around it
const APART := 1.2                  ## between two plants
const SEARCH := 4.5                 ## how far from its anchor it may settle for that
const UNEVEN := 0.45                ## most the ground may differ under one plant
const JITTER := 0.35
const PUFF := 12
## Nothing grows on the mountain's own rock or on the floors within, nor on the sanctuary's court.
const OFF_CITADEL := 1.5
const COURT := Vector2(12.2, 16.2)
const OFF_COURT := 10.8
const PHOSPHOR_LIGHT := Crystals.PHOSPHOR_LIGHT

enum { SOIL, STEM, STEM_DARK, DUSK, DUSK_LIGHT, EMBER, EMBER_LIGHT, VEIL, VEIL_LIGHT, MOON, JADE, SILVER, DEW,
	SHRUB, SHRUB_LIGHT, BERRY, BERRY_LIGHT, STALK, PETAL, PETAL_LIGHT, GOLD, FROND, FROND_TIP, ROOT, ROOT_LIGHT, AMBER, PURPLE }
const INKS: Array[Color] = [Color("#3A2140"), Color("#D8C4B8"), Color("#8E6F80"), Color("#6B2A7C"), Color("#9A48A0"), Color("#FF8A4C"),
	Color("#FFD08A"), Color("#8C86C8"), Color("#D4D2FF"), Color("#7CE8FF"), Color("#4FA68A"), Color("#B4E0CC"), Color("#D8FFF0"),
	Color("#2C3A5A"), Color("#44568A"), Color("#D02478"), Color("#FF70B8"), Color("#3E7A78"), Color("#38C8F0"), Color("#A8F6FF"),
	Color("#FFD648"), Color("#8E5CFF"), Color("#6CF0FF"), Color("#5A3448"), Color("#8A5664"), Color("#FFB038"), Color("#B45CFF")]

## `glow` is how bright the live parts shine, `mote` colours sparkles and the puff, `sway` is
## how far it leans in the wind, in radians.
const SPECIES := {
	"twilight_cap": {"glow": 1.1, "mote": Color("#FFB070"), "sway": 0.0},
	"moonveil_shroom": {"glow": 1.3, "mote": Color("#9CEEFF"), "sway": 0.0},
	"silverleaf_herb": {"glow": 1.0, "mote": Color("#C8FFE8"), "sway": 0.03},
	"duskberry_cluster": {"glow": 1.2, "mote": Color("#FF78BC"), "sway": 0.02},
	"starbloom_lily": {"glow": 1.4, "mote": Color("#FFE27A"), "sway": 0.06},
	"aether_fern": {"glow": 1.3, "mote": Color("#A890FF"), "sway": 0.05},
	"gloomroot_tuber": {"glow": 1.2, "mote": Color("#FFB848"), "sway": 0.0},
}

const MODEL_DIR := "res://cozy_lab/assets/models_v2/"
## The parts of each version B model: what stays, what goes, and what goes and glows. The
## bush has only its berries to give, so those are shared out between the last two.
const MODEL_PARTS := {
	"forage_mushroom_v2": ["Mycelium", "VelvetCaps", "CapGlow"],
	"forage_herb_flower_v2": ["Rosette", "Stalks", "PetalGlow"],
	"forage_berry_bush_v2": ["Bramble", "BerryGlow", "BerryGlow"],
}
## Version B of each species: which model at what size, and the tints that set it apart, of
## what goes and of what glows.
const REFINED := {
	"twilight_cap": {"model": "forage_mushroom_v2", "size": 0.8, "crop": Color(0.84, 0.66, 1.08), "glow": Color(1.10, 0.86, 0.80)},
	"moonveil_shroom": {"model": "forage_mushroom_v2", "size": 1.0, "crop": Color(0.88, 1.12, 1.55), "glow": Color(0.58, 1.20, 1.80)},
	"silverleaf_herb": {"model": "forage_herb_flower_v2", "size": 0.7, "crop": Color(0.90, 1.15, 1.40), "glow": Color(1.12, 1.05, 0.95)},
	"duskberry_cluster": {"model": "forage_berry_bush_v2", "size": 0.75, "crop": Color(1.05, 0.75, 1.12), "glow": Color(1.05, 0.75, 1.12)},
	"starbloom_lily": {"model": "forage_herb_flower_v2", "size": 1.0, "crop": Color(0.80, 1.0, 1.15), "glow": Color(0.72, 1.05, 1.12)},
	"aether_fern": {"model": "forage_herb_flower_v2", "size": 1.25, "crop": Color(0.88, 0.82, 1.50), "glow": Color(0.95, 0.58, 1.15)},
	"gloomroot_tuber": {"model": "forage_herb_flower_v2", "size": 0.75, "crop": Color(0.78, 0.62, 0.90), "glow": Color(1.50, 0.88, 0.42)},
}

const SPOTS: Array[Dictionary] = [
	{"region": "sanctuary", "item": "twilight_cap", "at": Vector2(2.4, 26.0)},
	{"region": "sanctuary", "item": "twilight_cap", "at": Vector2(18.2, 29.6)},
	{"region": "sanctuary", "item": "silverleaf_herb", "at": Vector2(13.4, 32.6)},
	{"region": "sanctuary", "item": "silverleaf_herb", "at": Vector2(2.6, 23.0)},
	{"region": "sanctuary", "item": "duskberry_cluster", "at": Vector2(16.4, 31.6)},
	{"region": "sanctuary", "item": "duskberry_cluster", "at": Vector2(10.0, 31.6)},

	{"region": "citadel", "item": "silverleaf_herb", "at": Vector2(3.4, -6.6)},
	{"region": "citadel", "item": "silverleaf_herb", "at": Vector2(15.6, -6.8)},
	{"region": "citadel", "item": "silverleaf_herb", "at": Vector2(5.4, -11.6)},

	{"region": "root_hollow", "item": "twilight_cap", "at": Vector2(-12.8, -4.2)},
	{"region": "root_hollow", "item": "moonveil_shroom", "at": Vector2(-13.6, -8.4)},
	{"region": "root_hollow", "item": "moonveil_shroom", "at": Vector2(-8.0, -11.8)},
	{"region": "root_hollow", "item": "duskberry_cluster", "at": Vector2(-7.6, -3.6)},
	{"region": "root_hollow", "item": "gloomroot_tuber", "at": Vector2(-11.4, -13.6)},

	{"region": "waystone_cove", "item": "aether_fern", "at": Vector2(-14.4, 8.6)},
	{"region": "waystone_cove", "item": "aether_fern", "at": Vector2(-6.8, 13.0)},

	{"region": "emerald_fen", "item": "twilight_cap", "at": Vector2(25.4, 16.8)},
	{"region": "emerald_fen", "item": "twilight_cap", "at": Vector2(42.2, 12.8)},
	{"region": "emerald_fen", "item": "moonveil_shroom", "at": Vector2(30.6, 26.2)},
	{"region": "emerald_fen", "item": "moonveil_shroom", "at": Vector2(27.0, 19.0)},
	{"region": "emerald_fen", "item": "silverleaf_herb", "at": Vector2(25.2, 8.6)},
	{"region": "emerald_fen", "item": "silverleaf_herb", "at": Vector2(28.2, 15.0)},
	{"region": "emerald_fen", "item": "silverleaf_herb", "at": Vector2(42.0, 19.0)},
	{"region": "emerald_fen", "item": "silverleaf_herb", "at": Vector2(34.2, 18.2)},
	{"region": "emerald_fen", "item": "silverleaf_herb", "at": Vector2(27.8, 7.4)},
	{"region": "emerald_fen", "item": "duskberry_cluster", "at": Vector2(26.4, 13.4)},
	{"region": "emerald_fen", "item": "duskberry_cluster", "at": Vector2(31.2, 17.6)},
	{"region": "emerald_fen", "item": "duskberry_cluster", "at": Vector2(34.8, 20.8)},

	{"region": "oracle_highlands", "item": "starbloom_lily", "at": Vector2(-13.2, -54.6)},
	{"region": "oracle_highlands", "item": "starbloom_lily", "at": Vector2(-20.6, -47.2)},
	{"region": "oracle_highlands", "item": "starbloom_lily", "at": Vector2(-5.6, -50.0)},
	{"region": "oracle_highlands", "item": "aether_fern", "at": Vector2(-20.6, -42.0)},
	{"region": "oracle_highlands", "item": "aether_fern", "at": Vector2(-1.2, -67.4)},

	{"region": "briar_deep", "item": "twilight_cap", "at": Vector2(-26.8, -10.2)},
	{"region": "briar_deep", "item": "twilight_cap", "at": Vector2(-34.4, -9.4)},
	{"region": "briar_deep", "item": "moonveil_shroom", "at": Vector2(-28.6, -19.4)},
	{"region": "briar_deep", "item": "moonveil_shroom", "at": Vector2(-36.2, -15.6)},
	{"region": "briar_deep", "item": "gloomroot_tuber", "at": Vector2(-36.4, -25.0)},
	{"region": "briar_deep", "item": "gloomroot_tuber", "at": Vector2(-35.0, -21.8)},

	{"region": "sunken_ruins", "item": "starbloom_lily", "at": Vector2(-18.0, 29.4)},
	{"region": "sunken_ruins", "item": "starbloom_lily", "at": Vector2(-10.2, 33.6)},
	{"region": "sunken_ruins", "item": "starbloom_lily", "at": Vector2(-14.6, 36.2)},
	{"region": "sunken_ruins", "item": "aether_fern", "at": Vector2(-19.6, 33.8)},
]

var plants: Array[Plant] = []
var bursts: Array[Crystals.Burst] = []
var run_seed := 0
var reveal := 0.0
var art_v2 := true                  ## version B, the painted models, or version A, grown here

var _ground := Callable()
var _walkable := Callable()
var _blocked := Callable()
var _awake_ids: Array = []
var _knows_awake := false           ## until told otherwise every region is awake
var _picking: Plant
var _must_let_go := false           ## after a pick F must be pressed anew
var _clock := 0.0
var _dull: ShaderMaterial
var _glows := {}                    ## by species
var _mote_inks := {}
var _paints: Array[ShaderMaterial] = []    ## of version B
var _refined := {}                  ## by species, meshes and paints of version B. Empty if its model failed
var _rng := RandomNumberGenerator.new()

static var _meshes := {}
static var _palette: ImageTexture


## Flat-shaded growth. Every facet takes one colour of INKS.
class Growth extends Crystals.Facets:
	func tri(a: Vector3, b: Vector3, c: Vector3, dye: int) -> void:
		if (c - a).cross(b - a).length_squared() < 1e-12:
			return
		var at := Vector2((dye + 0.5) / INKS.size(), 0.5)
		facet(a, b, c, at, at, at, Color.WHITE)

	## Turned round an axis through `foot`: `rings` of [height, radius] from below up.
	func turned(foot: Transform3D, rings: Array, sides: int, dye: int, twist := 0.0) -> void:
		for k in rings.size() - 1:
			for i in sides:
				var a := TAU * i / sides + twist
				var b := TAU * (i + 1) / sides + twist
				var p := Vector3(sin(a), 0.0, cos(a))
				var q := Vector3(sin(b), 0.0, cos(b))
				var low: Vector3 = Vector3.UP * rings[k][0]
				var high: Vector3 = Vector3.UP * rings[k + 1][0]
				tri(foot * (low + p * rings[k][1]), foot * (high + p * rings[k + 1][1]), foot * (low + q * rings[k][1]), dye)
				tri(foot * (low + q * rings[k][1]), foot * (high + p * rings[k + 1][1]), foot * (high + q * rings[k + 1][1]), dye)

	func ball(at: Vector3, radius: float, sides: int, dye: int, tall := 1.0) -> void:
		turned(Transform3D(Basis.IDENTITY, at), [[-radius * tall, 0.0], [-radius * 0.5 * tall, radius * 0.87],
			[radius * 0.5 * tall, radius * 0.87], [radius * tall, 0.0]], sides, dye, at.x * 9.0)

	## A blade along `spine`, folded at its middle and seen from both sides. It is widest at
	## `belly` of its length and ends in a point.
	func blade(spine: Array[Vector3], width: float, belly: float, dye: int, tip_dye: int) -> void:
		var last := spine.size() - 1
		var across := (spine[last] - spine[0]).cross(Vector3.UP)
		across = across.normalized() if across.length() > 0.001 else Vector3.RIGHT
		for k in last:
			var t := float(k) / last
			var u := float(k + 1) / last
			var w0 := width * (t / belly if t < belly else (1.0 - t) / (1.0 - belly)) + width * 0.18 * (1.0 - t)
			var w1 := width * (u / belly if u < belly else (1.0 - u) / (1.0 - belly)) + width * 0.18 * (1.0 - u)
			var here := tip_dye if u > 0.7 else dye
			for side: float in [-1.0, 1.0]:
				var p := spine[k] + (across * side + Vector3.UP * 0.35) * w0
				var q := spine[k + 1] + (across * side + Vector3.UP * 0.35) * w1
				for tris: Array in [[spine[k], p, spine[k + 1]], [p, q, spine[k + 1]]]:
					tri(tris[0], tris[1], tris[2], here)
					tri(tris[0], tris[2], tris[1], here)

	## The middle line of a leaf that rises from `foot` toward `turn` and hangs over.
	static func arch(foot: Vector3, turn: float, reach: float, rise: float, steps: int) -> Array[Vector3]:
		var line: Array[Vector3] = []
		for k in steps + 1:
			var t := float(k) / steps
			line.append(foot + Vector3(sin(turn), 0.0, cos(turn)) * reach * t + Vector3.UP * rise * sin(t * PI * 0.72) / sin(PI * 0.5))
		return line

	func soil(radius: float) -> void:
		turned(Transform3D.IDENTITY, [[-0.18, radius * 1.1], [0.012, radius], [0.045, radius * 0.55], [0.055, 0.0]], 7, SOIL)


## One plant: `body` stays as the stub, `crop` and `bloom` go when it is picked.
class Plant extends Node3D:
	var node_id := ""
	var item_id := ""
	var title := ""
	var rarity := ""
	var detail := ""
	var region := ""
	var hold := 0.0                     ## 0 to 1
	var picked := false
	var awake := true
	var sway := 0.0
	var body: MeshInstance3D
	var crop: MeshInstance3D
	var bloom: MeshInstance3D
	var motes: MeshInstance3D

	var _phase := 0.0
	var _yaw := 0.0

	func pluck(gone: bool) -> void:
		picked = gone
		hold = 0.0
		for part: MeshInstance3D in [crop, bloom, motes]:
			part.visible = not gone

	func pose(clock: float) -> void:
		var tug := 0.05 * hold
		rotation = Vector3(sway * sin(clock * 1.3 + _phase) + tug * sin(clock * 43.0), _yaw,
			sway * 0.7 * sin(clock * 0.9 + _phase * 2.0) + tug * cos(clock * 37.0))
		if not picked:
			motes.position.y = 0.05 * sin(clock * 1.6 + _phase)
			motes.rotation.y = clock * 0.5 + _phase
			motes.scale = Vector3.ONE * (0.85 + 0.15 * sin(clock * 2.3 + _phase))


func _init() -> void:
	name = "CozyForaging"


## height_fn(x, z) -> float, walkable_fn(x, z) -> bool, blocked_fn(x, z, radius) -> bool.
## Grows everything. The same seed always grows it alike.
func setup(height_fn: Callable, walkable_fn := Callable(), blocked_fn := Callable(), run_seed_ := 0) -> void:
	_ground = height_fn
	_walkable = walkable_fn
	_blocked = blocked_fn
	if _dull == null:
		_mix_inks()
	reset(run_seed_)


## A new run: everything stands again, a little differently for another seed.
func reset(new_seed := 0) -> void:
	for thing: Node in plants + bursts:
		thing.free()
	plants.clear()
	bursts.clear()
	_picking = null
	_must_let_go = false
	run_seed = new_seed
	_rng.seed = hash([run_seed, "foraging"])
	var counts := {}
	for spot in SPOTS:
		counts[spot.region] = counts.get(spot.region, 0) + 1
		_grow(spot, "%s_%s_%d" % [spot.region, spot.item, counts[spot.region]])
	_apply_awake()


func _grow(spot: Dictionary, node_id: String) -> void:
	var item := Economy.get_item(spot.item)
	var plant := Plant.new()
	plant.name = "Plant_" + node_id
	plant.node_id = node_id
	plant.item_id = spot.item
	plant.title = item.name
	plant.rarity = item.rarity
	plant.detail = _describe(item)
	plant.region = spot.region
	plant.sway = SPECIES[spot.item].sway
	plant._phase = _rng.randf() * TAU
	plant._yaw = _rng.randf() * TAU
	plant.scale = Vector3.ONE * _rng.randf_range(0.92, 1.1)
	var at := _open_spot(spot.at + Vector2.from_angle(_rng.randf() * TAU) * _rng.randf() * JITTER)
	plant.position = Vector3(at.x, _span(at).x, at.y)

	plant.body = Crystals._piece("Body", null, null)
	plant.body.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	plant.crop = Crystals._piece("Crop", null, null)
	plant.bloom = Crystals._piece("Bloom", null, null)
	plant.motes = Crystals._piece("Motes", _mote_mesh(), _mote_inks[spot.item])
	for part: Node in [plant.body, plant.crop, plant.bloom, plant.motes]:
		plant.add_child(part)
	_dress(plant)
	add_child(plant)
	plants.append(plant)
	plant.pose(_clock)


## What it does when used, such as "+10 HP, +35 Stamina", or else what it is good for.
static func _describe(item: Dictionary) -> String:
	const WORDS := {"heal": "HP", "mana": "Mana", "stamina": "Stamina"}
	var parts: Array[String] = []
	for key: String in item.effect:
		parts.append("+%d %s" % [roundi(item.effect[key]), WORDS[key]])
	return ", ".join(parts) if not parts.is_empty() else item.uses[0]


# The tick

## `hold_f` is whether F is held. `can_pick` is false while something else claims F: then
## there is no prompt either. `picked` is filled only on the tick a plant gives way, and
## what does not fit in the satchel is the caller's to deal with.
func step(dt: float, player_pos: Vector3, hold_f: bool, can_pick := true) -> Dictionary:
	if not hold_f:
		_must_let_go = false
	var near := _target(player_pos) if can_pick else null
	var target := near if hold_f and not _must_let_go else null
	var started := target != null and target != _picking
	if _picking != null and _picking != target:
		_picking.hold = 0.0
	_picking = target

	var picked := {}
	if target != null:
		target.hold = minf(1.0, target.hold + dt / HOLD[target.rarity])
		if target.hold >= 1.0 - 1e-5:
			picked = _pick(target)
			near = null

	_clock += dt
	_dull.set_shader_parameter("clock", _clock)
	for ink: Material in _glows.values():
		if ink is ShaderMaterial:
			ink.set_shader_parameter("clock", _clock)
	for paint in _paints:
		paint.set_shader_parameter("clock", _clock)
	for plant in plants:
		if plant.awake:
			plant.pose(_clock)
	for burst: Crystals.Burst in bursts.duplicate():
		burst.step(dt)
		if burst.is_done():
			bursts.erase(burst)
			burst.free()
	return {"prompt": _prompt(near), "picked": picked, "started": started}


func _pick(plant: Plant) -> Dictionary:
	plant.pluck(true)
	_picking = null
	_must_let_go = true
	var puff := Crystals.Burst.new(PUFF, Crystals.spark_mesh(), SPECIES[plant.item_id].mote, true)
	puff.ink.albedo_color = _shown(puff.color)
	puff.position = plant.position + Vector3.UP * 0.2
	add_child(puff)
	bursts.append(puff)
	return {"node_id": plant.node_id, "item_id": plant.item_id, "name": plant.title, "rarity": plant.rarity, "qty": 1,
		"pos": plant.position}


## The prompt for the nearest plant in reach, or {} without one.
func get_nearest_prompt(player_pos: Vector3) -> Dictionary:
	return _prompt(_target(player_pos))


static func _prompt(plant: Plant) -> Dictionary:
	if plant == null:
		return {}
	return {
		"action": "forage",
		"label": "[Hold F] Pick %s (%s)" % [plant.title, plant.rarity.capitalize()],
		"progress": plant.hold,
		"rarity": plant.rarity,
		"detail": plant.detail,
		"node_id": plant.node_id,
		"item_id": plant.item_id,
		"pos": plant.position,
	}


## Once begun it stays with the same plant, even if another comes nearer.
func _target(player_pos: Vector3) -> Plant:
	if _picking != null and _picking.awake and _gap(_picking, player_pos) <= REACH:
		return _picking
	var best: Plant = null
	var least := REACH
	for plant in plants:
		if plant.awake and not plant.picked and _gap(plant, player_pos) <= least:
			best = plant
			least = _gap(plant, player_pos)
	return best


## Across the ground. Endless for a plant on another floor.
static func _gap(plant: Plant, player_pos: Vector3) -> float:
	if absf(plant.position.y - player_pos.y) > STOREY:
		return INF
	return Vector2(plant.position.x - player_pos.x, plant.position.z - player_pos.z).length()


# Where things stand

func _is_open(at: Vector2) -> bool:
	if Layout.citadel_distance(at.x, at.y) < OFF_CITADEL or at.distance_to(COURT) < OFF_COURT \
			or (_walkable.is_valid() and not _walkable.call(at.x, at.y)) \
			or (_blocked.is_valid() and _blocked.call(at.x, at.y, CLEARANCE)):
		return false
	for plant in plants:
		if Vector2(plant.position.x, plant.position.z).distance_to(at) < APART:
			return false
	var span := _span(at)
	return span.y - span.x <= UNEVEN


## The nearest open ground around an anchor, or the anchor itself if there is none.
func _open_spot(anchor: Vector2) -> Vector2:
	const TURNS := 24
	const RING := 0.15
	for ring in int(SEARCH / RING):
		for k in TURNS if ring > 0 else 1:
			var at := anchor + Vector2.from_angle(TAU * k / TURNS) * ring * RING
			if _is_open(at):
				return at
	return anchor


## The lowest and the highest ground under a plant.
func _span(at: Vector2) -> Vector2:
	var here: float = _ground.call(at.x, at.y)
	var span := Vector2(here, here)
	for k in 6:
		var p := at + Vector2.from_angle(TAU * k / 6.0) * 0.2
		var y: float = _ground.call(p.x, p.y)
		span = Vector2(minf(span.x, y), maxf(span.y, y))
	return span


## Plants of the other regions sleep: unseen, unmoving, out of reach.
func update_streaming(active_regions: Array) -> void:
	_awake_ids = active_regions.map(func(id: Variant) -> String: return String(id))
	_knows_awake = true
	_apply_awake()


func _apply_awake() -> void:
	for plant in plants:
		plant.awake = not _knows_awake or _awake_ids.has(plant.region)
		plant.visible = plant.awake


func get_stats() -> Dictionary:
	var by_species := {}
	var by_region := {}
	var remaining := 0
	for plant in plants:
		by_species[plant.item_id] = by_species.get(plant.item_id, 0) + 1
		by_region[plant.region] = by_region.get(plant.region, 0) + 1
		remaining += int(not plant.picked)
	return {
		"seed": run_seed, "total": plants.size(), "remaining": remaining, "picked": plants.size() - remaining,
		"by_species": by_species, "by_region": by_region, "bursts": bursts.size(),
		"lights": find_children("*", "Light3D", true, false).size(),
		"art_version": "B" if art_v2 else "A",
	}


# Looks

## Version B dresses the plants in the painted models, version A in what is grown here. What
## was picked stays picked.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for plant in plants:
		_dress(plant)


## A species whose model failed keeps version A.
func _dress(plant: Plant) -> void:
	var look: Dictionary = _refine(plant.item_id) if art_v2 else {}
	var shapes: Array = _shapes(plant.item_id) if look.is_empty() else look.shapes
	var inks: Array = [_dull, _dull, _glows[plant.item_id]] if look.is_empty() else look.inks
	var parts: Array[MeshInstance3D] = [plant.body, plant.crop, plant.bloom]
	for i in parts.size():
		parts[i].mesh = shapes[i]
		parts[i].material_override = inks[i]
		parts[i].scale = Vector3.ONE * (1.0 if look.is_empty() else REFINED[plant.item_id].size)
		# The models end at the ground, so on a slope they stand a little in it.
		parts[i].position.y = 0.0 if look.is_empty() else -0.03


## Meshes and paints of a species in version B, made when first asked for.
func _refine(id: String) -> Dictionary:
	if not _refined.has(id):
		var spec: Dictionary = REFINED[id]
		var model := _read_model(spec.model)
		_refined[id] = {}
		if not model.is_empty():
			var glow: float = SPECIES[id].glow
			var crop_glow := glow if spec.model == "forage_berry_bush_v2" else 0.0
			_refined[id] = {"shapes": model.shapes, "inks": [_painted(model.pictures[0], Color.WHITE, 0.0),
				_painted(model.pictures[1], spec.crop, crop_glow), _painted(model.pictures[2], spec.glow, glow)]}
	return _refined[id]


func _painted(picture: Texture2D, tint: Color, glow: float) -> ShaderMaterial:
	var paint: ShaderMaterial = Pal.make_surface_mat("", tint, Vector3.ONE, glow, 0.0, 0.0)
	paint.set_shader_parameter("albedo_tex", picture)
	paint.set_shader_parameter("circuit_scale", 6.0)
	paint.set_shader_parameter("reveal", reveal)
	paint.set_shader_parameter("clock", _clock)
	_paints.append(paint)
	return paint


## The meshes and pictures of a model by MODEL_PARTS, or {} if it could not be read.
static func _read_model(title: String) -> Dictionary:
	if not _meshes.has(title):
		_meshes[title] = {}
		var scene := Glb.load_scene(MODEL_DIR + title + ".glb")
		if scene != null:
			var names: Array = MODEL_PARTS[title]
			var shapes: Array[ArrayMesh] = []
			var pictures: Array[Texture2D] = []
			for i in names.size():
				var part := scene.find_child(names[i], true, false) as MeshInstance3D
				if part == null:
					push_error("%s has no %s" % [title, names[i]])
					break
				var share := Vector2(0.0, 1.0)
				if names.count(names[i]) > 1:
					share = Vector2(0.0, 0.5) if names.find(names[i]) == i else Vector2(0.5, 1.0)
				shapes.append(_two_sided(part.mesh, share))
				pictures.append((part.mesh.surface_get_material(0) as BaseMaterial3D).albedo_texture)
			if shapes.size() == names.size():
				_meshes[title] = {"shapes": shapes, "pictures": pictures}
			scene.free()
	return _meshes[title]


## The triangles from `share.x` to `share.y` of a mesh, each with its back: leaves and petals
## are single sheets, and the shader shows only fronts.
static func _two_sided(source: Mesh, share: Vector2) -> ArrayMesh:
	var from := source.surface_get_arrays(0)
	var picks: PackedInt32Array = from[Mesh.ARRAY_INDEX]
	var tris := picks.size() / 3
	picks = picks.slice(roundi(tris * share.x) * 3, roundi(tris * share.y) * 3)
	var back := picks.duplicate()
	back.reverse()
	var spots := PackedVector3Array()
	var normals := PackedVector3Array()
	var uvs := PackedVector2Array()
	for side: Array in [[picks, 1.0], [back, -1.0]]:
		for i: int in side[0]:
			spots.append(from[Mesh.ARRAY_VERTEX][i])
			normals.append(from[Mesh.ARRAY_NORMAL][i] * side[1])
			uvs.append(from[Mesh.ARRAY_TEX_UV][i])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = spots
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	_dull.set_shader_parameter("reveal", reveal)
	for ink: Material in _glows.values():
		if ink is ShaderMaterial:
			ink.set_shader_parameter("reveal", reveal)
		else:
			ink.albedo_color = Color(Color.WHITE.lerp(PHOSPHOR_LIGHT, reveal * 0.8), ink.albedo_color.a)
			ink.emission = ink.albedo_color
	for paint in _paints:
		paint.set_shader_parameter("reveal", reveal)
	for id: String in _mote_inks:
		_mote_inks[id].albedo_color = _shown(SPECIES[id].mote)
	for burst in bursts:
		burst.ink.albedo_color = _shown(burst.color)


func _shown(color: Color) -> Color:
	return color.lerp(PHOSPHOR_LIGHT, reveal * 0.8)


## One dull ink for all, and for each species one that glows and one for its motes.
func _mix_inks() -> void:
	if _palette == null:
		var strip := Image.create(INKS.size(), 1, false, Image.FORMAT_RGB8)
		for i in INKS.size():
			strip.set_pixel(i, 0, INKS[i])
		_palette = ImageTexture.create_from_image(strip)
	_dull = _surface(0.0)
	for id: String in SPECIES:
		_glows[id] = _ghost(SPECIES[id].glow) if id == "aether_fern" else _surface(SPECIES[id].glow)
		var ink := StandardMaterial3D.new()
		ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		ink.albedo_color = SPECIES[id].mote
		_mote_inks[id] = ink


static func _surface(glow: float) -> ShaderMaterial:
	var ink: ShaderMaterial = Pal.make_surface_mat("", Color.WHITE, Vector3.ONE, glow, 0.0, 0.0)
	ink.set_shader_parameter("albedo_tex", _palette)
	ink.set_shader_parameter("circuit_scale", 6.0)
	return ink


## For fronds one can see through.
static func _ghost(glow: float) -> StandardMaterial3D:
	var ink := StandardMaterial3D.new()
	ink.albedo_texture = _palette
	ink.albedo_color = Color(1.0, 1.0, 1.0, 0.78)
	ink.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	ink.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ink.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_ALWAYS
	ink.roughness = 1.0
	ink.metallic_specular = 0.0
	ink.emission_enabled = true
	ink.emission_operator = BaseMaterial3D.EMISSION_OP_MULTIPLY
	ink.emission = Color.WHITE
	ink.emission_texture = _palette
	ink.emission_energy_multiplier = glow * 0.6
	return ink


static func _mote_mesh() -> ArrayMesh:
	if not _meshes.has("motes"):
		var g := Growth.new()
		for i in 4:
			var turn := i * 2.39996
			g.ball(Vector3(sin(turn) * (0.20 + 0.04 * i), 0.34 + 0.13 * i, cos(turn) * (0.20 + 0.04 * i)), 0.016, 4, GOLD, 1.7)
		_meshes["motes"] = g.to_mesh()
	return _meshes["motes"]


## The meshes of a species: what stays, what goes, and what goes and glows.
static func _shapes(id: String) -> Array:
	if not _meshes.has(id):
		var body := Growth.new()
		var crop := Growth.new()
		var bloom := Growth.new()
		match id:
			"twilight_cap": _shape_twilight(body, crop, bloom)
			"moonveil_shroom": _shape_moonveil(body, crop, bloom)
			"silverleaf_herb": _shape_silverleaf(body, crop, bloom)
			"duskberry_cluster": _shape_duskberry(body, crop, bloom)
			"starbloom_lily": _shape_starbloom(body, crop, bloom)
			"aether_fern": _shape_fern(body, crop, bloom)
			"gloomroot_tuber": _shape_gloomroot(body, crop, bloom)
		_meshes[id] = [body.to_mesh(), crop.to_mesh(), bloom.to_mesh()]
	return _meshes[id]


static func _leaning(x: float, z: float, lean: float) -> Transform3D:
	return Transform3D(Basis(Vector3(z, 0.0, -x).normalized() if x != 0.0 or z != 0.0 else Vector3.RIGHT, -lean), Vector3(x, 0.03, z))


## Broad dusky caps, embers between the gills and in the spots.
static func _shape_twilight(body: Growth, crop: Growth, bloom: Growth) -> void:
	body.soil(0.24)
	for m: Array in [[0.0, 0.02, 0.30, 0.17, 0.05], [0.17, 0.07, 0.19, 0.115, 0.25], [-0.14, 0.11, 0.22, 0.12, 0.22], [-0.04, -0.17, 0.13, 0.085, 0.3]]:
		var foot := _leaning(m[0], m[1], m[4])
		var h: float = m[2]
		var r: float = m[3]
		body.turned(foot, [[-0.05, r * 0.34], [0.05, r * 0.26], [0.055, 0.0]], 6, STEM_DARK)
		crop.turned(foot, [[0.04, r * 0.26], [h * 0.6, r * 0.18], [h + 0.02, r * 0.2]], 6, STEM)
		bloom.turned(foot, [[h + 0.02, r * 0.18], [h - 0.02, r * 0.9]], 8, EMBER_LIGHT)
		bloom.turned(foot, [[h - 0.02, r * 0.9], [h + 0.012, r]], 8, EMBER)
		crop.turned(foot, [[h + 0.012, r], [h + r * 0.32, r * 0.84]], 8, DUSK)
		crop.turned(foot, [[h + r * 0.32, r * 0.84], [h + r * 0.58, r * 0.48], [h + r * 0.68, 0.0]], 8, DUSK_LIGHT)
		for i in 5:
			var turn := i * 2.39996 + r * 20.0
			var out := 0.8 if i % 2 == 0 else 0.45
			bloom.ball(foot * Vector3(sin(turn) * r * out, h + r * (0.36 if i % 2 == 0 else 0.60), cos(turn) * r * out), r * 0.10, 5, EMBER_LIGHT, 0.6)


## Tall pale bells with a glowing hem.
static func _shape_moonveil(body: Growth, crop: Growth, bloom: Growth) -> void:
	body.soil(0.22)
	for m: Array in [[0.0, 0.0, 0.44, 0.13, 0.04], [0.15, -0.06, 0.29, 0.095, 0.2], [-0.13, -0.09, 0.33, 0.10, 0.18], [0.03, 0.17, 0.20, 0.075, 0.28]]:
		var foot := _leaning(m[0], m[1], m[4])
		var h: float = m[2]
		var r: float = m[3]
		body.turned(foot, [[-0.05, r * 0.30], [0.06, r * 0.22], [0.065, 0.0]], 6, STEM_DARK)
		crop.turned(foot, [[0.05, r * 0.22], [h * 0.5, r * 0.15], [h, r * 0.17]], 6, VEIL_LIGHT)
		# The torn skirt below the bell.
		bloom.turned(foot, [[h * 0.62, r * 0.16], [h * 0.52, r * 0.55], [h * 0.56, r * 0.52], [h * 0.66, r * 0.16]], 7, MOON)
		bloom.turned(foot, [[h, r * 0.15], [h - r * 0.55, r * 0.92], [h - r * 0.36, r]], 8, MOON)
		crop.turned(foot, [[h - r * 0.36, r], [h + r * 0.30, r * 0.80]], 8, VEIL)
		crop.turned(foot, [[h + r * 0.30, r * 0.80], [h + r * 0.85, r * 0.42], [h + r * 1.10, 0.0]], 8, VEIL_LIGHT)


## A silvery rosette with dew on its tips.
static func _shape_silverleaf(body: Growth, crop: Growth, bloom: Growth) -> void:
	body.soil(0.2)
	for i in 5:
		body.blade(Growth.arch(Vector3(0, 0.03, 0), i * TAU / 5.0 + 0.3, 0.17, 0.035, 3), 0.045, 0.45, JADE, JADE)
	for ring: Array in [[8, 0.33, 0.13, 0.062, 0.0], [6, 0.23, 0.25, 0.052, 0.4], [4, 0.11, 0.35, 0.038, 0.9]]:
		for i: int in ring[0]:
			var leaf := Growth.arch(Vector3(0, 0.04, 0), TAU * i / ring[0] + ring[4], ring[1], ring[2], 4)
			crop.blade(leaf, ring[3], 0.5, JADE if i % 2 == 0 else SILVER, SILVER)
			if i % 2 == 0:
				bloom.ball(leaf[4] + Vector3.UP * 0.012, 0.017, 5, DEW)
	bloom.ball(Vector3(0, 0.30, 0), 0.028, 6, DEW, 1.5)


## A dark shrub hung with berries.
static func _shape_duskberry(body: Growth, crop: Growth, bloom: Growth) -> void:
	body.soil(0.24)
	var lumps := [[0.0, 0.27, 0.0, 0.21], [0.19, 0.19, 0.06, 0.15], [-0.17, 0.20, 0.09, 0.16], [0.03, 0.18, -0.19, 0.15], [-0.06, 0.16, 0.21, 0.13]]
	for i in lumps.size():
		var lump: Array = lumps[i]
		body.ball(Vector3(lump[0], lump[1], lump[2]), lump[3], 7, SHRUB if i % 2 == 0 else SHRUB_LIGHT, 0.85)
	for i in 9:
		var turn := i * 2.39996
		body.blade(Growth.arch(Vector3(sin(turn) * 0.14, 0.20 + 0.03 * (i % 4), cos(turn) * 0.14), turn, 0.19, 0.08, 3), 0.045, 0.45, SHRUB_LIGHT, SHRUB_LIGHT)
	# Eight bunches of three, each on the skin of a lump.
	for i in 8:
		var lump: Array = lumps[i % lumps.size()]
		var turn := i * 2.39996 + 0.5
		var up := 0.25 + 0.5 * fposmod(i * 0.618, 1.0)
		var way := Vector3(sin(turn), up, cos(turn)).normalized()
		var at: Vector3 = Vector3(lump[0], lump[1], lump[2]) + way * Vector3(1.0, 0.85, 1.0) * lump[3] * 1.02
		crop.turned(Transform3D(Basis.IDENTITY, at), [[0.02, 0.006], [0.055, 0.004]], 3, STALK)
		for k in 3:
			var aside := turn + TAU * k / 3.0
			bloom.ball(at + Vector3(sin(aside) * 0.026, -0.018 * k, cos(aside) * 0.026), 0.029, 6, BERRY if k > 0 else BERRY_LIGHT)


## A star of cyan petals round a gold heart, on a slim stalk.
static func _shape_starbloom(body: Growth, crop: Growth, bloom: Growth) -> void:
	body.soil(0.17)
	for i in 5:
		body.blade(Growth.arch(Vector3(0, 0.03, 0), i * TAU / 5.0, 0.26, 0.15, 4), 0.030, 0.35, STALK, STALK)
	body.turned(Transform3D(Basis.IDENTITY, Vector3.ZERO), [[0.0, 0.020], [0.10, 0.017], [0.105, 0.0]], 5, STALK)
	crop.turned(Transform3D(Basis.IDENTITY, Vector3.ZERO), [[0.09, 0.016], [0.42, 0.012], [0.45, 0.034], [0.47, 0.0]], 5, STALK)
	crop.turned(_leaning(0.02, 0.0, 0.5), [[0.18, 0.010], [0.34, 0.008]], 4, STALK)
	for i in 6:
		bloom.blade(Growth.arch(Vector3(0, 0.45, 0), i * TAU / 6.0, 0.23, 0.075, 4), 0.055, 0.4, PETAL, PETAL_LIGHT)
		bloom.blade(Growth.arch(Vector3(0, 0.465, 0), (i + 0.5) * TAU / 6.0, 0.13, 0.085, 3), 0.032, 0.4, PETAL_LIGHT, GOLD)
	bloom.ball(Vector3(0, 0.50, 0), 0.036, 6, GOLD, 1.3)
	# A bud still shut.
	bloom.ball(_leaning(0.02, 0.0, 0.5) * Vector3(0, 0.37, 0), 0.030, 5, PETAL, 1.7)


## Fronds that end in a curl, with leaflets on both sides.
static func _shape_fern(body: Growth, crop: Growth, bloom: Growth) -> void:
	const STEPS := 9
	body.soil(0.2)
	for i in 6:
		var turn := i * TAU / 6.0
		var out := Vector3(sin(turn), 0.0, cos(turn))
		body.turned(Transform3D(Basis.IDENTITY, out * 0.05), [[0.0, 0.022], [0.07 + 0.02 * (i % 2), 0.016], [0.08 + 0.02 * (i % 2), 0.0]], 4, STALK)
		var long := 1.45 if i % 2 == 0 else 1.05
		var line: Array[Vector3] = []
		var at := out * 0.05 + Vector3.UP * 0.05
		for k in STEPS + 1:
			line.append(at)
			# Upright at first, over the top, then round and round.
			var bend := 1.42 - 0.04 * k - 0.078 * k * k
			at += (out * cos(bend) + Vector3.UP * sin(bend)) * long * 0.10 * (1.0 - 0.055 * k)
		for k in STEPS:
			var way := line[k + 1] - line[k]
			var up := way.normalized()
			var aside := up.cross(out.cross(Vector3.UP)).normalized()
			var thick := 0.014 * (1.0 - 0.07 * k)
			bloom.turned(Transform3D(Basis(up.cross(aside), up, aside), line[k]), [[0.0, thick], [way.length() * 1.05, thick * 0.9]], 4,
				FROND if k < 5 else FROND_TIP)
			if k in [1, 2, 3, 4, 5]:
				var side := out.cross(Vector3.UP)
				for hand: float in [-1.0, 1.0]:
					var tip := line[k] + (side * hand * 0.10 + out * 0.03) * long * (1.0 - 0.10 * k) + Vector3.DOWN * 0.02
					var leaflet: Array[Vector3] = [line[k], line[k].lerp(tip, 0.5) + Vector3.UP * 0.012, tip]
					bloom.blade(leaflet, 0.024, 0.5, FROND, FROND_TIP)
	crop.ball(Vector3(0, 0.07, 0), 0.05, 6, STALK)


## A knotted root half out of its hole, veined with light.
static func _shape_gloomroot(body: Growth, crop: Growth, bloom: Growth) -> void:
	# The rim of the hole and the fine roots left in it.
	body.turned(Transform3D.IDENTITY, [[-0.18, 0.30], [0.02, 0.27], [0.075, 0.20], [0.02, 0.13], [0.0, 0.0]], 8, SOIL)
	for i in 5:
		body.blade(Growth.arch(Vector3(0, 0.04, 0), i * TAU / 5.0 + 0.4, 0.30, 0.055, 4), 0.016, 0.3, ROOT_LIGHT, ROOT)
	var knots := [[0.0, 0.14, 0.0, 0.135], [0.11, 0.17, 0.05, 0.095], [-0.10, 0.20, 0.03, 0.10], [0.02, 0.26, -0.05, 0.085], [-0.04, 0.12, 0.13, 0.08]]
	for i in knots.size():
		var knot: Array = knots[i]
		crop.ball(Vector3(knot[0], knot[1], knot[2]), knot[3], 7, ROOT if i % 2 == 0 else ROOT_LIGHT, 0.95)
		for k in 3:
			var turn := k * TAU / 3.0 + i * 1.1
			var way := Vector3(sin(turn), 0.35 + 0.2 * k, cos(turn)).normalized()
			bloom.ball(Vector3(knot[0], knot[1], knot[2]) + way * knot[3] * 0.88, knot[3] * 0.24, 5, AMBER if (i + k) % 3 != 0 else PURPLE)
	for i in 3:
		var turn := i * TAU / 3.0 + 0.7
		var sprout := Growth.arch(Vector3(0.02, 0.32, -0.05), turn, 0.10, 0.15, 4)
		bloom.blade(sprout, 0.022, 0.4, PURPLE, AMBER)
