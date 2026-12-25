extends Node3D
## What there is to take, and the way out with it: one chest in every pocket, more in the
## castle and beyond when setup() is told of them, and the waystones that carry the wizard home.
##
## Knows the world only through the callables given to setup(). Keep this node at the origin,
## call spawn_expedition() for every run and step() once per tick. There are no lights here.

const Mats := preload("res://province/scripts/province_materials.gd")
const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Foraging := preload("res://cozy_lab/scripts/cozy_foraging.gd")

const CHEST_MODEL := "res://province/assets/models/loot_chest.glb"
## Version B, for the Oracles' own chests alone. Everything else stays a plain strongbox.
const RELIQUARY_MODEL := "res://cozy_lab/assets/models_v2/castle_reliquary_chest_v2.glb"
const RELIQUARY_FLOOR := 2                  ## of the castle, and up from there
const CHEST_REACH := 2.6
const CHEST_HOLD := 0.65
const CHEST_FOOT := Vector2(0.52, 0.36)     ## half its width and depth
const LID_TIME := 0.55
const LID_AJAR := 18.0                      ## degrees, as the model was made
const LID_OPEN := 85.0
const LID_HINGE := Vector3(0.0, 0.417, -0.316)
const SPILL_AT := 0.5                       ## of the lid's swing: the loot shows and is handed over
const SPARKS := 18
const SPENT_GLOW := Color("#1A1622")

const WAYSTONE_REGION := "waystone_cove"
const WAYSTONE_AT := Vector2(-13.6, 14.2)
const WAYSTONE_REACH := 3.4
const CHANNEL_TIME := 5.0
const THREAT_REACH := 12.0
const RITUAL_EMERALD := Color("#2BE0A0")
const RITUAL_CYAN := Color("#24C8FF")
const RITUAL_FADE := 0.35

## `yaw` is in degrees, the way the front looks. `tier` picks the loot table.
const CHESTS: Array[Dictionary] = [
	{"id": "chest_citadel", "region": "citadel", "at": Vector2(16.2, -15.4), "yaw": -45.0, "tier": "citadel", "title": "Citadel Reliquary"},
	{"id": "chest_hollow", "region": "root_hollow", "at": Vector2(-7.6, -6.1), "yaw": -24.0, "tier": "root_hollow", "title": "Goblin Hoard"},
	{"id": "chest_cove", "region": "waystone_cove", "at": Vector2(-7.1, 7.9), "yaw": -24.0, "tier": "waystone_cove", "title": "Drowned Strongbox"},
	{"id": "chest_sanctuary", "region": "sanctuary", "at": Vector2(14.2, 13.6), "yaw": -105.0, "tier": "sanctuary", "title": "Pilgrim's Chest"},
]
## These join in when setup() is given the castle's chests. The two in the briar stand where the
## scenery has its own, which the lab hides but nobody can walk through.
const OUTER_CHESTS: Array[Dictionary] = [
	{"id": "chest_fen", "region": "emerald_fen", "at": Vector2(34.4, 15.4), "yaw": -56.0, "tier": "emerald_fen", "title": "Herbalist's Coffer"},
	{"id": "chest_highlands", "region": "oracle_highlands", "at": Vector2(7.0, -35.4), "yaw": 90.0, "tier": "oracle_highlands", "title": "Stargazer's Cache"},
	{"id": "chest_briar", "region": "briar_deep", "at": Vector2(-34.6, -26.0), "yaw": 20.0, "tier": "briar_deep", "title": "Grotto Strongbox"},
	{"id": "chest_briar_camp", "region": "briar_deep", "at": Vector2(-34.3, -2.1), "yaw": 120.0, "tier": "briar_deep", "title": "Raiders' Plunder"},
	{"id": "chest_ruins", "region": "sunken_ruins", "at": Vector2(-15.0, 33.6), "yaw": 180.0, "tier": "sunken_ruins", "title": "Abbot's Chest"},
]
## What is in those and in the castle's: `sure` is always there, then `more` different finds
## from the pool, each with its odds and the most that turn up together.
const TABLES := {
	"castle_f1_common": {"sure": [], "more": 3, "pool": {"pilgrim_bell": [3, 1], "ash_scroll": [4, 2], "moss_tonic": [4, 2],
		"silverleaf_herb": [3, 2], "frag_miststone": [4, 3], "mana_phial": [2, 1], "river_charm": [1, 1]}},
	"castle_f2_library": {"sure": ["oracle_codex_folio"], "more": 2, "pool": {"wax_grimoire": [4, 1], "lapis_scroll": [4, 1],
		"starbloom_lily": [3, 2], "gloomroot_tuber": [3, 1], "mana_phial": [2, 2], "frag_aetherite": [2, 1],
		"scroll_astral_recall": [1, 1]}},
	"castle_f2_secret": {"sure": ["orchid_codex", "scroll_astral_recall"], "more": 2, "pool": {"aether_fern": [4, 1], "void_prism": [3, 1],
		"moonbone_idol": [3, 1], "frag_voidglass": [3, 2], "aether_focus": [2, 1]}},
	"castle_f3_reliquary": {"sure": ["astral_ward_grimoire", "scroll_time_ward"], "more": 2, "pool": {"void_prism": [3, 1],
		"moonbone_idol": [3, 1], "frag_voidglass": [3, 2], "frag_astral_heart": [1, 1], "scroll_chain_surge": [1, 1]}},
	"castle_f3_astrolabe": {"sure": ["sector_zero_astrolabe", "scroll_chain_surge"], "more": 1, "pool": {"fractured_crown": [1, 1],
		"frag_astral_heart": [2, 1], "void_prism": [4, 1], "aether_focus": [4, 1], "scroll_time_ward": [1, 1]}},
	"emerald_fen": {"sure": [], "more": 3, "pool": {"moss_tonic": [4, 2], "silverleaf_herb": [4, 3], "duskberry_cluster": [4, 3],
		"moonveil_shroom": [3, 2], "river_charm": [2, 1], "starbloom_lily": [1, 1]}},
	"oracle_highlands": {"sure": [], "more": 3, "pool": {"ash_scroll": [3, 2], "wax_grimoire": [3, 1], "mana_phial": [3, 2],
		"cobalt_mirror": [2, 1], "lapis_scroll": [2, 1], "aether_focus": [1, 1]}},
	"briar_deep": {"sure": [], "more": 3, "pool": {"frag_verdant_shard": [4, 3], "moonveil_shroom": [3, 2], "river_charm": [3, 1],
		"gloomroot_tuber": [2, 1], "cobalt_mirror": [2, 1], "moonbone_idol": [1, 1]}},
	"sunken_ruins": {"sure": [], "more": 3, "pool": {"pilgrim_bell": [4, 2], "frag_miststone": [3, 3], "wax_grimoire": [3, 1],
		"cobalt_mirror": [2, 1], "frag_aetherite": [2, 1], "fractured_crown": [1, 1]}},
}
const STOREY := 1.8                         ## a chest this far above or below is on another floor

## For running without an economy: crystal fragments only, each with its odds and the most
## that turn up together.
const PLAIN_LOOT := {
	"sanctuary": {"miststone": [7, 3], "verdant_shard": [3, 2]},
	"waystone_cove": {"miststone": [5, 3], "verdant_shard": [4, 2], "aetherite": [2, 1]},
	"root_hollow": {"verdant_shard": [6, 3], "aetherite": [4, 2], "voidglass": [1, 1]},
	"citadel": {"aetherite": [6, 2], "voidglass": [4, 2], "astral_heart": [1, 1]},
}

signal chest_opened(chest_id: String, items: Array[Dictionary], rarity: String, pos: Vector3)
signal extraction_started
signal extraction_interrupted(progress: float)
signal extraction_completed

var chests: Array[Chest] = []
var bursts: Array[Crystals.Burst] = []
var waystone_pos := Vector3.ZERO    ## the nearest one; the cove's until another is
var extraction_progress := 0.0
var is_extracted := false           ## this run is over; the waystone is quiet until the next
var expedition_seed := 0
var reveal := 0.0
var art_v2 := true                  ## version B, reliquaries in the upper Bastion, or version A

var _extra_waystones: Array = []
var _extra_chests: Array = []
var _ground := Callable()
var _economy: Object
var _awake_ids: Array = []
var _knows_awake := false           ## until told otherwise every pocket is awake
var _opening: Chest
var _channeling := false
var _must_let_go := false           ## after anything is done or interrupted F must be pressed anew
var _paints: Array[ShaderMaterial] = []
var _ritual: Array[MeshInstance3D] = []     ## two rings around the wizard, two around the gateway
var _ritual_shown := 0.0
var _clock := 0.0

static var _chest_halves: Array[ArrayMesh] = []
static var _reliquary_meshes := {}          ## part -> its mesh with backs


class Chest extends Node3D:
	var chest_id := ""
	var region := ""
	var tier := ""
	var title := ""
	var is_guarded := false             ## the Oracles' own: taking from it is theft
	var level := 0                      ## of the castle, or 0 outdoors
	var items: Array[Dictionary] = []   ## {item_id, qty, rarity, value}; value is that of one
	var rarity := "common"              ## of the best thing inside
	var hold := 0.0                     ## 0..1 of the time F must be held
	var looted := false
	var spilled := false                ## the loot has been handed over
	var awake := true
	var lid: Node3D
	var ink: StandardMaterial3D
	var box: MeshInstance3D             ## of version A, its lid with it
	var reliquary: Node3D               ## of version B, or null until one is wanted
	var cover: Node3D                   ## the reliquary's lid

	var _swing := 0.0

	func lid_angle() -> float:
		return -rad_to_deg(lid.rotation.x)

	func is_open() -> bool:
		return _swing >= 1.0

	func pose(dt: float) -> void:
		if looted:
			_swing = minf(1.0, _swing + dt / LID_TIME)
			if _swing > 1.0 - 1e-5:
				_swing = 1.0
		# It gives a little under the hand, then flies up and settles.
		var angle := LID_AJAR + 5.0 * hold if not looted else lerpf(LID_AJAR, LID_OPEN, 1.0 - pow(1.0 - _swing, 3.0))
		lid.rotation.x = -deg_to_rad(angle)
		if cover != null:
			cover.rotation.x = lid.rotation.x


func _init() -> void:
	name = "CozyLoot"


## ground_fn(x, z) -> float. `economy` is the script cozy_economy.gd, or any object with
## roll_chest_loot(tier, rng) and get_item(item_id). Without one, chests hold fragments only.
## `extra_waystones` are positions; the cove's own may be among them. `extra_chests` are the
## castle's: {id, pos, floor, tier, protected, yaw in radians, label}. They stand exactly at
## `pos`, and the outer regions' chests come with them.
func setup(ground_fn: Callable, economy: Object = null, run_seed := 0, extra_waystones: Array = [], extra_chests: Array = []) -> void:
	_ground = ground_fn
	_economy = economy
	expedition_seed = run_seed
	_extra_chests = extra_chests
	waystone_pos = _cove_waystone()
	_extra_waystones = extra_waystones.filter(func(at: Vector3) -> bool: return _gap(at, waystone_pos) > 1.0)
	if not _ritual.is_empty():
		return
	for shape: Array in [["WizardRingLow", 1.10, 0.24, 18], ["WizardRingHigh", 0.86, 0.17, 14],
			["GatewayRingLow", 2.30, 0.36, 28], ["GatewayRingHigh", 1.95, 0.26, 24]]:
		var swap := _ritual.size() % 2 == 1
		var ring := Vitals.rune_ring(shape[0], shape[1], shape[2], shape[3],
			RITUAL_CYAN if swap else RITUAL_EMERALD, RITUAL_EMERALD if swap else RITUAL_CYAN)
		ring.visible = false
		add_child(ring)
		_ritual.append(ring)


# The run

## Shuts and fills the chests and wakes the waystone. The same seed always gives the same loot.
func spawn_expedition(run_seed: int) -> void:
	clear()
	expedition_seed = run_seed
	var posts := CHESTS.duplicate()
	if not _extra_chests.is_empty():
		posts = posts.filter(func(post: Dictionary) -> bool: return not Crystals.CASTLE.has_point(post.at))
		posts.append_array(OUTER_CHESTS)
	for anchor: Dictionary in _extra_chests:
		posts.append({"id": anchor.id, "region": Crystals.CASTLE_REGION, "pos": anchor.pos, "yaw": rad_to_deg(anchor.yaw),
			"tier": anchor.tier, "title": anchor.label, "protected": anchor.protected, "floor": anchor.floor})
	for post in posts:
		var rng := RandomNumberGenerator.new()
		rng.seed = hash([run_seed, post.id])
		_place(post, rng)
	_apply_awake()
	set_reveal(reveal)


func clear() -> void:
	for chest in chests:
		chest.free()
	for burst in bursts:
		burst.free()
	chests.clear()
	bursts.clear()
	_opening = null
	_channeling = false
	_must_let_go = false
	extraction_progress = 0.0
	is_extracted = false
	if _ground.is_valid():
		waystone_pos = _cove_waystone()
	_ritual_shown = 0.0
	for ring in _ritual:
		ring.visible = false


func _place(post: Dictionary, rng: RandomNumberGenerator) -> void:
	var chest := Chest.new()
	chest.name = post.id
	chest.chest_id = post.id
	chest.region = post.region
	chest.tier = post.tier
	chest.title = post.title
	chest.is_guarded = post.get("protected", false)
	chest.level = post.get("floor", 0)
	chest.items = _roll(post.id if TABLES.has(post.id) else post.tier, rng)
	chest.rarity = _best(chest.items)
	chest.rotation.y = deg_to_rad(post.yaw)
	chest.position = post.pos if post.has("pos") else Vector3(post.at.x, _footing(chest, post.at), post.at.y)

	var model := Mats.load_glb_with_materials(CHEST_MODEL, _paints)
	var body := model.find_child("ChestBody", true, false) as MeshInstance3D
	var glow := model.find_child("ChestGlow", true, false) as MeshInstance3D
	if _chest_halves.is_empty():
		_chest_halves = _split_lid(body.mesh)
	body.mesh = _chest_halves[0]
	chest.lid = Node3D.new()
	chest.lid.name = "LidHinge"
	chest.lid.position = LID_HINGE
	var lid := MeshInstance3D.new()
	lid.name = "ChestLid"
	lid.mesh = _chest_halves[1]
	chest.lid.add_child(lid)
	body.add_child(chest.lid)
	chest.ink = StandardMaterial3D.new()
	chest.ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	glow.material_override = chest.ink
	chest.add_child(model)
	chest.box = body
	_dress(chest)
	chest.pose(0.0)
	add_child(chest)
	chests.append(chest)


## The lowest ground under a chest's corners.
func _footing(chest: Chest, at: Vector2) -> float:
	var low := INF
	for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1), Vector2.ZERO]:
		var foot := chest.basis * Vector3(corner.x * CHEST_FOOT.x, 0.0, corner.y * CHEST_FOOT.y)
		low = minf(low, _ground.call(at.x + foot.x, at.y + foot.z))
	return low


## Every find as {item_id, qty, rarity, value}. `tier` names one of TABLES or the economy's own.
func _roll(tier: String, rng: RandomNumberGenerator) -> Array[Dictionary]:
	var items: Array[Dictionary] = []
	if _economy != null and TABLES.has(tier):
		var table: Dictionary = TABLES[tier]
		var left: Dictionary = table.pool.duplicate()
		for item_id: String in table.sure:
			items.append(_find(item_id, 1))
		for i in table.more:
			var item_id := _draw(left, rng)
			items.append(_find(item_id, rng.randi_range(1, left[item_id][1])))
			left.erase(item_id)
		return items
	if _economy != null:
		for stack: Dictionary in _economy.call("roll_chest_loot", tier, rng):
			items.append(_find(stack.item_id, stack.qty))
		return items
	var pool: Dictionary = PLAIN_LOOT.get(tier, PLAIN_LOOT.citadel).duplicate()
	for i in 2:
		var kind := _draw(pool, rng)
		var spec: Dictionary = Crystals.CRYSTALS[kind]
		items.append({"item_id": spec.item_id, "qty": rng.randi_range(1, pool[kind][1]),
			"rarity": spec.rarity, "value": spec.value})
		pool.erase(kind)
	return items


func _find(item_id: String, qty: int) -> Dictionary:
	var item: Dictionary = _economy.call("get_item", item_id)
	return {"item_id": item_id, "qty": qty, "rarity": item.rarity, "value": item.value}


## One key of a pool of [odds, most].
static func _draw(pool: Dictionary, rng: RandomNumberGenerator) -> String:
	var total := 0
	for key: String in pool:
		total += pool[key][0]
	var pick := rng.randi_range(1, total)
	for key: String in pool:
		pick -= pool[key][0]
		if pick <= 0:
			return key
	return ""


static func _best(items: Array[Dictionary]) -> String:
	var rank := 0
	for item in items:
		rank = maxi(rank, Crystals.RARITIES.find(item.rarity))
	return Crystals.RARITIES[rank]


# The tick

## `hold_interact` is whether F is held for a chest or the waystone, `interrupted` whether
## the wizard was just hurt. What was `opened` comes with its `title`, `pos`, `floor` and
## whether it was `protected`. `threats` holds positions or creatures; those asleep or down do
## not count. on_event_fn(event, rarity, pos) hears chest_open and discover, and
## on_loot_fn(items, rarity, pos) gets what was inside: what does not fit is its to deal with.
func step(dt: float, player_pos: Vector3, hold_interact: bool, interrupted: bool, threats: Array = [],
		on_event_fn := Callable(), on_loot_fn := Callable()) -> Dictionary:
	if not hold_interact:
		_must_let_go = false
	elif interrupted:
		_must_let_go = true
	var held := hold_interact and not _must_let_go
	if not _channeling:
		waystone_pos = _nearest_waystone(player_pos)
	var chest := _nearest_chest(player_pos)
	var at_waystone := _is_at_waystone(player_pos)
	# Once begun it stays with the same thing. Otherwise the nearer of the two answers.
	if held and _opening != null and _opening.awake and _gap(_opening.position, player_pos) <= CHEST_REACH \
			and _is_level(_opening, player_pos):
		chest = _opening
		at_waystone = false
	elif held and _channeling and at_waystone:
		chest = null
	elif chest != null and at_waystone:
		if _gap(chest.position, player_pos) <= _gap(waystone_pos, player_pos):
			at_waystone = false
		else:
			chest = null

	var tried := chest if held else null
	var opened := _step_hold(dt, tried, on_event_fn)
	if opened != "":
		_must_let_go = true
	else:
		tried = null
	var done := _step_channel(dt, held and at_waystone)
	if done:
		_must_let_go = true

	_clock += dt
	for box in chests:
		if box.awake or box.looted and not box.is_open():
			box.pose(dt)
			if box.looted and not box.spilled and box._swing >= SPILL_AT:
				_spill(box, on_event_fn, on_loot_fn)
	for burst: Crystals.Burst in bursts.duplicate():
		burst.step(dt)
		if burst.is_done():
			bursts.erase(burst)
			burst.free()
	_pose_ritual(dt, player_pos)
	return {
		"is_opening": _opening != null,
		"chest_id": _opening.chest_id if _opening != null else opened,
		"chest_progress": _opening.hold if _opening != null else 0.0,
		"opened": opened,
		"title": tried.title if tried != null else "",
		"pos": tried.position if tried != null else Vector3.ZERO,
		"protected": tried != null and tried.is_guarded,
		"floor": tried.level if tried != null else 0,
		"is_channeling": _channeling,
		"extraction_progress": extraction_progress,
		"threat_nearby": _is_threatened(threats, player_pos),
		"extraction_completed": done,
		"extracted": done,
	}


## Holds a chest's lid, or lets go of it with null. Returns the id of one that just gave way.
func _step_hold(dt: float, chest: Chest, on_event_fn: Callable) -> String:
	if _opening != null and _opening != chest:
		_opening.hold = 0.0
	_opening = chest
	if chest == null:
		return ""
	chest.hold += dt / CHEST_HOLD
	if chest.hold < 1.0 - 1e-5:
		return ""
	chest.hold = 0.0
	chest.looted = true
	_opening = null
	if on_event_fn.is_valid():
		on_event_fn.call("chest_open", chest.rarity, chest.position)
	return chest.chest_id


func _spill(chest: Chest, on_event_fn: Callable, on_loot_fn: Callable) -> void:
	chest.spilled = true
	_tint(chest)
	var pos := chest.position + Vector3.UP * 0.5
	var burst := Crystals.Burst.new(SPARKS, Crystals.spark_mesh(), _shown(Crystals.RARITY_COLORS[chest.rarity]), true)
	burst.position = pos
	add_child(burst)
	bursts.append(burst)
	if on_event_fn.is_valid():
		on_event_fn.call("discover", chest.rarity, pos)
	if on_loot_fn.is_valid():
		on_loot_fn.call(chest.items.duplicate(true), chest.rarity, pos)
	chest_opened.emit(chest.chest_id, chest.items.duplicate(true), chest.rarity, pos)


## Returns true on the one tick the way opens.
func _step_channel(dt: float, on: bool) -> bool:
	if not on:
		if _channeling:
			_channeling = false
			extraction_interrupted.emit(extraction_progress)
			extraction_progress = 0.0
		return false
	if not _channeling:
		_channeling = true
		extraction_started.emit()
	extraction_progress += dt / CHANNEL_TIME
	if extraction_progress < 1.0 - 1e-5:
		return false
	extraction_progress = 1.0
	_channeling = false
	is_extracted = true
	extraction_completed.emit()
	return true


## The prompt for the nearest chest or the waystone, whichever is nearer, or {}.
## A looted chest has none.
func get_nearest_prompt(player_pos: Vector3) -> Dictionary:
	var chest := _opening if _opening != null else _nearest_chest(player_pos)
	var way := _gap(waystone_pos, player_pos)
	if _is_at_waystone(player_pos) and (_channeling or chest == null or way < _gap(chest.position, player_pos)) and _opening == null:
		return {
			"kind": "waystone", "node_id": "waystone", "title": "Waystone Gateway", "rarity": "",
			"action": "Hold F — Channel Extraction (%.1fs)" % CHANNEL_TIME, "progress": extraction_progress,
			"color": RITUAL_EMERALD, "distance": way, "active": _channeling, "pos": waystone_pos + Vector3.UP * 1.4,
		}
	if chest == null:
		return {}
	return {
		"kind": "chest", "node_id": chest.chest_id, "title": chest.title, "rarity": chest.rarity,
		"action": "Hold F — Open Chest", "progress": chest.hold, "color": Crystals.RARITY_COLORS[chest.rarity],
		"distance": _gap(chest.position, player_pos), "active": chest == _opening, "pos": chest.position + Vector3.UP * 0.8,
	}


func _nearest_chest(player_pos: Vector3) -> Chest:
	var best: Chest = null
	var least := CHEST_REACH
	for chest in chests:
		var gap := _gap(chest.position, player_pos)
		if chest.awake and not chest.looted and gap <= least and _is_level(chest, player_pos):
			best = chest
			least = gap
	return best


## Only the castle has floors above one another.
func _is_level(chest: Chest, player_pos: Vector3) -> bool:
	return _extra_chests.is_empty() or absf(chest.position.y - player_pos.y) <= STOREY


func _cove_waystone() -> Vector3:
	return Vector3(WAYSTONE_AT.x, _ground.call(WAYSTONE_AT.x, WAYSTONE_AT.y), WAYSTONE_AT.y)


func _nearest_waystone(player_pos: Vector3) -> Vector3:
	var best := _cove_waystone()
	for at: Vector3 in _extra_waystones:
		if _gap(at, player_pos) < _gap(best, player_pos):
			best = at
	return best


## Whoever stands at one of the others is in its region, so only the cove's can be asleep.
func _is_at_waystone(player_pos: Vector3) -> bool:
	return not is_extracted and _gap(waystone_pos, player_pos) <= WAYSTONE_REACH \
		and (_is_awake(WAYSTONE_REGION) or _extra_waystones.has(waystone_pos))


static func _is_threatened(threats: Array, player_pos: Vector3) -> bool:
	for threat: Variant in threats:
		if threat is Vector3:
			if _gap(threat, player_pos) <= THREAT_REACH:
				return true
		elif is_instance_valid(threat) and _gap(threat.position, player_pos) <= THREAT_REACH \
				and (not threat.has_method("is_hittable") or threat.is_hittable()):
			return true
	return false


static func _gap(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


# Looks

## Version B puts reliquaries in the upper Bastion, version A has strongboxes everywhere.
## What is open, looted or half opened stays so.
func set_art_version(use_v2: bool) -> void:
	art_v2 = use_v2
	for chest in chests:
		_dress(chest)


## The glow inside is the same in both, so the rarity shows either way. Without the model the
## strongbox stays.
func _dress(chest: Chest) -> void:
	var is_ornate := art_v2 and (chest.is_guarded or chest.level >= RELIQUARY_FLOOR)
	if is_ornate and chest.reliquary == null:
		chest.reliquary = _make_reliquary()
		if chest.reliquary != null:
			chest.cover = chest.reliquary.find_child("ChestLid", true, false)
			chest.cover.rotation.x = chest.lid.rotation.x
			chest.add_child(chest.reliquary)
	chest.box.visible = not is_ornate or chest.reliquary == null
	if chest.reliquary != null:
		chest.reliquary.visible = is_ornate


func _make_reliquary() -> Node3D:
	var model := Mats.load_glb_with_materials(RELIQUARY_MODEL, _paints)
	if model == null:
		return null
	model.name = "Reliquary"
	for part: String in ["ReliquaryHull", "ChestLid"]:
		var node := model.find_child(part, true, false) as MeshInstance3D
		if node == null:
			push_error("%s has no %s" % [RELIQUARY_MODEL, part])
			model.free()
			return null
		# One looks into it once it is open, and the shader shows only fronts.
		if not _reliquary_meshes.has(part):
			_reliquary_meshes[part] = Foraging._two_sided(node.mesh, Vector2(0.0, 1.0))
			_reliquary_meshes[part].surface_set_material(0, node.mesh.surface_get_material(0))
		node.mesh = _reliquary_meshes[part]
	return model


## Rings climb and spin, faster as the way opens, then fade when it is done or broken off.
func _pose_ritual(dt: float, player_pos: Vector3) -> void:
	_ritual_shown = move_toward(_ritual_shown, 1.0 if _channeling else 0.0, dt / RITUAL_FADE)
	for i in _ritual.size():
		var ring := _ritual[i]
		ring.visible = _ritual_shown > 0.0
		if not ring.visible:
			continue
		var is_gateway := i >= 2
		var climb := fposmod(_clock * (0.35 + 0.45 * extraction_progress) + (i % 2) * 0.5, 1.0)
		ring.position = (waystone_pos if is_gateway else player_pos) + Vector3.UP * (0.08 + climb * (2.8 if is_gateway else 1.5))
		ring.rotation.y = _clock * (1.4 + 2.6 * extraction_progress) * (1.0 if i % 2 == 0 else -1.0)
		ring.scale = Vector3.ONE * lerpf(1.06, 0.86, climb)
		var ink: ShaderMaterial = ring.material_override
		# A ring comes up out of the ground and thins out at the top.
		ink.set_shader_parameter("alpha", _ritual_shown * 0.8 * minf(1.0, climb * 6.0) * minf(1.0, (1.0 - climb) * 4.0))
		ink.set_shader_parameter("surge", extraction_progress * extraction_progress * 0.6)
		ink.set_shader_parameter("clock", _clock)


## The lid is part of the model's body. Every plank and band is a closed piece of its own, so
## the pieces above the closed lid's rim are the lid. Returns the box and the lid; the lid's
## points are measured from its hinge, shut.
static func _split_lid(whole: Mesh) -> Array[ArrayMesh]:
	var to_lid := Transform3D(Basis(Vector3.RIGHT, -deg_to_rad(LID_AJAR)), LID_HINGE).affine_inverse()
	var surfaces := []
	var spots := {}                 # welded position -> number
	var parent: Array[int] = []
	var corners: Array[PackedInt32Array] = []   # per surface, the number of every triangle corner
	var find := func(i: int) -> int:
		while parent[i] != i:
			parent[i] = parent[parent[i]]
			i = parent[i]
		return i
	for s in whole.get_surface_count():
		var arrays := whole.surface_get_arrays(s)
		surfaces.append(arrays)
		var pts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var ids := PackedInt32Array()
		for v in _corners(arrays):
			var spot := Vector3i((pts[v] * 10000.0).round())
			if not spots.has(spot):
				spots[spot] = parent.size()
				parent.append(parent.size())
			ids.append(spots[spot])
		for t in range(0, ids.size(), 3):
			parent[find.call(ids[t])] = find.call(ids[t + 1])
			parent[find.call(ids[t + 1])] = find.call(ids[t + 2])
		corners.append(ids)
	var height := {}                # piece -> [sum of heights in the lid's frame, points]
	for spot: Vector3i in spots:
		var piece: int = find.call(spots[spot])
		var tally: Array = height.get_or_add(piece, [0.0, 0])
		tally[0] += (to_lid * (Vector3(spot) / 10000.0)).y
		tally[1] += 1

	var halves: Array[ArrayMesh] = [ArrayMesh.new(), ArrayMesh.new()]
	for s in surfaces.size():
		var order := _corners(surfaces[s])
		var sides: Array[PackedInt32Array] = [PackedInt32Array(), PackedInt32Array()]
		for i in order.size():
			var tally: Array = height[find.call(corners[s][i])]
			sides[1 if tally[0] / tally[1] > 0.0 else 0].append(order[i])
		for half in 2:
			if sides[half].is_empty():
				continue
			halves[half].add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,
				_pick(surfaces[s], sides[half], to_lid if half == 1 else Transform3D.IDENTITY))
			halves[half].surface_set_material(halves[half].get_surface_count() - 1, whole.surface_get_material(s))
	return halves


static func _corners(arrays: Array) -> PackedInt32Array:
	if arrays[Mesh.ARRAY_INDEX] != null:
		return arrays[Mesh.ARRAY_INDEX]
	return PackedInt32Array(range(arrays[Mesh.ARRAY_VERTEX].size()))


## The given vertices of a surface, moved by `xf`.
static func _pick(arrays: Array, order: PackedInt32Array, xf: Transform3D) -> Array:
	var pts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var new_pts := PackedVector3Array()
	var new_normals := PackedVector3Array()
	for v in order:
		new_pts.append(xf * pts[v])
		new_normals.append(xf.basis * normals[v])
	var out := []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = new_pts
	out[Mesh.ARRAY_NORMAL] = new_normals
	if arrays[Mesh.ARRAY_TEX_UV] != null:
		var uvs := PackedVector2Array()
		for v in order:
			uvs.append(arrays[Mesh.ARRAY_TEX_UV][v])
		out[Mesh.ARRAY_TEX_UV] = uvs
	if arrays[Mesh.ARRAY_COLOR] != null:
		var ink := PackedColorArray()
		for v in order:
			ink.append(arrays[Mesh.ARRAY_COLOR][v])
		out[Mesh.ARRAY_COLOR] = ink
	return out


func _shown(color: Color) -> Color:
	return color.lerp(Crystals.PHOSPHOR_LIGHT, reveal * 0.8)


func _tint(chest: Chest) -> void:
	chest.ink.albedo_color = SPENT_GLOW if chest.spilled else _shown(Crystals.RARITY_COLORS[chest.rarity])


func set_reveal(amount: float) -> void:
	reveal = clampf(amount, 0.0, 1.0)
	for paint in _paints:
		paint.set_shader_parameter("reveal", reveal)
	for ring in _ritual:
		ring.material_override.set_shader_parameter("reveal", reveal)
	for chest in chests:
		_tint(chest)
	for burst in bursts:
		burst.ink.albedo_color = _shown(burst.color)


## Chests of the other pockets sleep, and so does the waystone.
func set_active_regions(active_ids: Array) -> void:
	_awake_ids = active_ids.map(func(id: Variant) -> String: return String(id))
	_knows_awake = true
	_apply_awake()


func _is_awake(region: String) -> bool:
	return not _knows_awake or _awake_ids.has(region)


func _apply_awake() -> void:
	for chest in chests:
		chest.awake = _is_awake(chest.region)
		chest.visible = chest.awake


func get_stats() -> Dictionary:
	var looted := 0
	var value := 0
	for chest in chests:
		looted += int(chest.looted)
		for item in chest.items:
			value += item.value * item.qty
	return {
		"seed": expedition_seed, "chests": chests.size(), "looted": looted, "loot_value": value,
		"bursts": bursts.size(), "is_channeling": _channeling, "extraction_progress": extraction_progress,
		"extracted": is_extracted, "art_version": "B" if art_v2 else "A",
	}
