class_name WorldV8Creatures
extends Node3D
## Everyone who lives in the 1,600 m basin: friends, wildlife, goblins, lore enemies and bosses.
##
## Residents belong to a land (WorldV8PoiRecipes.SPAWNS, plus MORE_RESIDENTS) and have a home
## there that is the same every time. Whoever has a home near the player is awake; the rest do
## not exist. The fallen stay down until reset().
##
## Add it at the origin and call update_creatures() once per tick. Nothing here moves by itself.
##
## The models have no skeletons, only named parts with their pivots in the joints. A Rig reads
## from a part's name, place and shape how it should move, and what it is held by, so a halberd
## follows the arm and a hat the head. The three v2 goblins are rigged and play their clips.
##
## Friends and wildlife cannot be hurt. Neutrals fight only once they have been hit.

const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Dresser := preload("res://cozy_lab/world_v8/world_v8_dresser.gd")
const Glb := preload("res://diorama/scripts/glb_loader.gd")

signal creature_hit(kind: String, pos: Vector3, hp_left: int)
signal creature_defeated(kind: String, role: String, pos: Vector3)
## A boss has seen the player. Good for a voice line and the music.
signal boss_engaged(kind: String, title: String, pos: Vector3)

const WAKE := 112.0                ## homes this near are awake
const WAKE_BOSS := 165.0
const DOZE := 24.0                 ## how much farther they stay awake
const DRAW_TO := 105.0
const DRAW_BOSS_TO := 158.0
const SHADOW_TO := 40.0
const ANIMATE_TO := 90.0
const LEASH := 46.0                ## a hunter turns back this far from home
const WINDUP := 0.75               ## every blow is announced for at least 0.6 s
const STRIKE := 0.16
const RECOVER := 0.7
const FLASH_TIME := 0.15
const FALL_TIME := 0.7
const SNARED_PACE := 0.12
const NOTICE := 14.0               ## heads turn to the player from here

## kind: [title, health, metres a second, sight, reach, damage, hover, body radius].
## A speed of 0 stays where it is. Wildlife and friends have no use for sight and reach.
const ROSTER := {
	# Sanctuary and Hearthlight
	"wizard_herbalist_v4": ["Emerald Herbalist", 1, 0.7, 0.0, 0.0, 0.0, 0.0, 0.4],
	"wizard_astromancer_v4": ["Crimson Astromancer", 1, 0.7, 0.0, 0.0, 0.0, 0.0, 0.4],
	"npc_tailor_quartermaster_v4": ["Sanctuary Quartermaster", 1, 0.5, 0.0, 0.0, 0.0, 0.0, 0.45],
	"npc_alchemist_elder_v4": ["Alchemist Elder", 1, 0.45, 0.0, 0.0, 0.0, 0.0, 0.4],
	"comp_wizard_cat_v4": ["Wizard's Cat", 1, 1.3, 0.0, 0.0, 0.0, 0.0, 0.25],
	"comp_sporeling_sprite_v4": ["Sporeling Sprite", 1, 0.9, 0.0, 0.0, 0.0, 0.0, 0.3],
	"veh_pack_mule_v4": ["Pack Mule", 1, 0.5, 0.0, 0.0, 0.0, 0.0, 0.7],
	"fauna_lantern_stag_v4": ["Moonlit Lantern Stag", 1, 1.4, 0.0, 0.0, 0.0, 0.0, 0.7],
	"fauna_moon_owl_v4": ["Moon-Owl", 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.3],
	"fauna_crystal_fox_v4": ["Crystal Fox", 1, 1.8, 0.0, 0.0, 0.0, 0.0, 0.35],
	"fauna_fen_glow_toad_v4": ["Emerald Fen Glow-Toad", 1, 0.8, 0.0, 0.0, 0.0, 0.0, 0.35],
	"fauna_lunar_moth_v4": ["Lunar Moth", 1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.4],
	"wisp_lantern_familiar_v4": ["Lantern Wisp", 1, 0.9, 0.0, 0.0, 0.0, 0.25, 0.35],
	# Oracle's Bastion
	"oracle_warden_v2": ["Oracle Warden", 8, 1.9, 14.0, 2.2, 22.0, 0.0, 0.5],
	"oracle_scholar_v2": ["Oracle Scholar", 4, 1.0, 10.0, 2.0, 12.0, 0.0, 0.45],
	"enemy_oracle_inquisitor_v4": ["Oracle Inquisitor", 7, 2.1, 17.0, 2.3, 22.0, 0.0, 0.5],
	"enemy_library_sentinel_v4": ["Grand Library Tome-Golem", 9, 1.3, 13.0, 2.0, 24.0, 0.0, 0.6],
	"enemy_grimoire_mimic_v4": ["Grimoire Mimic", 3, 2.0, 8.0, 1.4, 14.0, 0.2, 0.4],
	# Duskwood and Goblin Hollow
	"goblin_scavenger_v2": ["Scavenger Goblin", 2, 2.0, 9.0, 1.2, 8.0, 0.0, 0.35],
	"goblin_thief_v2": ["Goblin Thief", 2, 2.6, 12.0, 1.2, 8.0, 0.0, 0.35],
	"goblin_aggressive_v2": ["Raider Goblin", 3, 2.5, 14.0, 1.4, 14.0, 0.0, 0.4],
	"goblin_tinkerer_v4": ["Goblin Tinkerer", 3, 1.7, 11.0, 1.4, 12.0, 0.0, 0.4],
	"enemy_goblin_shaman_v4": ["Root-Shaman", 4, 1.5, 14.0, 1.8, 14.0, 0.0, 0.45],
	"enemy_goblin_bomber_v4": ["Alchemist Bomber", 3, 2.0, 14.0, 1.6, 20.0, 0.0, 0.4],
	"enemy_goblin_brute_v4": ["Scrap-Brute", 9, 1.6, 13.0, 2.0, 26.0, 0.0, 0.8],
	"enemy_goblin_trapper_v4": ["Snare-Trapper", 3, 2.1, 13.0, 1.4, 12.0, 0.0, 0.4],
	"enemy_goblin_rat_rider_v4": ["Briar-Rat Rider", 4, 3.0, 17.0, 1.7, 16.0, 0.0, 0.7],
	"enemy_goblin_king_v4": ["King Rattlebag", 20, 1.7, 15.0, 2.0, 22.0, 0.0, 0.7],
	"enemy_briar_treant_v4": ["Briarwood Root-Walker", 10, 1.1, 12.0, 2.3, 24.0, 0.0, 0.8],
	"enemy_fen_stalker_v4": ["Fen Lantern-Stalker", 6, 2.0, 16.0, 2.0, 18.0, 0.0, 0.5],
	"monster_fen_slime_king_v4": ["Fen Slime King", 12, 1.3, 13.0, 1.7, 18.0, 0.0, 0.75],
	"monster_mimic_chest_v4": ["Arcane Mimic Chest", 5, 2.2, 5.0, 1.6, 20.0, 0.0, 0.6],
	"monster_moss_golem_v4": ["Moss Golem", 12, 1.1, 11.0, 2.2, 26.0, 0.0, 0.9],
	"skeleton_sentinel_v4": ["Skeleton Sentinel", 4, 1.7, 13.0, 2.0, 16.0, 0.0, 0.45],
	# Farnight and Sector-Zero
	"enemy_sector_warden_v4": ["Bad-Sector Automaton", 10, 1.5, 15.0, 2.4, 26.0, 0.0, 0.8],
	"enemy_bit_crawler_v4": ["Bit-Leech Crawler", 2, 2.7, 12.0, 1.2, 10.0, 0.0, 0.5],
	"enemy_cipher_shade_v4": ["Cipher Shade", 5, 2.2, 16.0, 1.8, 18.0, 0.12, 0.5],
	"enemy_syntax_gargoyle_v4": ["Syntax Gargoyle", 7, 2.2, 13.0, 1.9, 20.0, 0.0, 0.7],
	"enemy_checksum_mimic_v4": ["Checksum Pillar Mimic", 8, 0.0, 5.0, 2.2, 26.0, 0.0, 0.7],
	"enemy_hex_hound_v4": ["Hex Hound", 3, 3.4, 18.0, 1.5, 14.0, 0.0, 0.6],
	"monster_glitch_wraith_v4": ["Glitch Wraith", 5, 2.3, 17.0, 1.7, 18.0, 0.15, 0.5],
	"hacker_phantom_v4": ["Hacker Phantom", 6, 2.0, 17.0, 2.0, 20.0, 0.1, 0.5],
	"enemy_voidglass_knight_v4": ["Voidglass Hollow Knight", 12, 1.8, 16.0, 2.5, 28.0, 0.0, 0.6],
	"enemy_moonfall_lich_v4": ["Moonfall Crypt-Lich", 22, 1.6, 18.0, 2.4, 24.0, 0.1, 0.6],
	"enemy_crystal_basilisk_v4": ["Cavern Amethyst Basilisk", 9, 1.8, 13.0, 1.9, 22.0, 0.0, 0.8],
	# The five legendary raid bosses
	"boss_hacker_avatar_v4": ["Hacker Man, Sector-Zero Avatar", 48, 1.6, 26.0, 3.2, 30.0, 0.12, 1.0],
	"boss_amethyst_wyrm_v4": ["Amethyst Basin Wyrm", 44, 0.0, 22.0, 4.6, 32.0, 0.0, 1.8],
	"boss_astral_archon_v4": ["Astral Archon", 40, 1.7, 24.0, 3.2, 30.0, 0.15, 1.1],
	"boss_fen_bog_titan_v4": ["Elder Fen Bog-Titan", 52, 1.1, 20.0, 3.6, 34.0, 0.0, 1.9],
	"boss_goblin_scrap_walker_v4": ["King Rattlebag's Floppy-Scrap Walker", 44, 1.5, 22.0, 3.2, 30.0, 0.0, 1.4],
}

## Beyond the recipes: the warm side of the basin has more wildlife about, and the Bog-Titan
## lives deep in the Fen.
const MORE_RESIDENTS := {
	"sanctuary": [
		["comp_sporeling_sprite_v4", "fauna", 1, 14.0, 30.0], ["veh_pack_mule_v4", "friend", 1, 18.0, 28.0],
		["fauna_moon_owl_v4", "fauna", 1, 16.0, 34.0], ["fauna_crystal_fox_v4", "fauna", 1, 26.0, 60.0],
		["fauna_lunar_moth_v4", "fauna", 1, 14.0, 32.0], ["fauna_lantern_stag_v4", "fauna", 1, 40.0, 72.0],
		["fauna_fen_glow_toad_v4", "fauna", 1, 24.0, 60.0],
	],
	"emerald_fen": [["boss_fen_bog_titan_v4", "boss", 1, 84.0, 110.0], ["fauna_lantern_stag_v4", "fauna", 1, 40.0, 90.0]],
	"herbalist_valley": [["fauna_lunar_moth_v4", "fauna", 2, 14.0, 60.0], ["fauna_lantern_stag_v4", "fauna", 1, 50.0, 110.0]],
	"windmill_terrace": [["veh_pack_mule_v4", "friend", 1, 22.0, 36.0]],
}
const MOVED_OUT := {"sunken_ruins": ["boss_fen_bog_titan_v4"]}

enum State { REST, STROLL, HUNT, WINDUP, STRIKE, RECOVER, FLEE, RETURN, FALL }

# How parts move
enum Move { STILL, HEAD, JAW, ARM, WEAPON, LEG, WING, TAIL, CLOTH, SPIN, FLOAT, PULSE }

const ON_HEAD: Array[String] = ["headdress", "hat", "crown", "eyes", "eye", "goggles", "visor", "lens", "antler", "face", "crest", "braid", "starglow"]
const HEADS: Array[String] = ["head", "skull", "helm", "cowl", "hood"]
const HELD: Array[String] = ["halberd", "sceptre", "club", "staff", "glaive", "wrench", "dagger", "lance", "spoon", "sword",
	"mace", "sparkglow", "bloomglow", "astrolabeglow", "palmglow"]
const SPINNERS: Array[String] = ["ring", "halo", "orbit", "astrolabe", "shard", "swirl", "bits", "planet", "crescent", "pages", "leaves",
	"stars", "dust", "motes", "spores"]
const FLOATERS: Array[String] = ["cube", "orb", "wisp", "lantern", "lure", "phylactery", "crystal", "key", "glitch", "core", "decoy", "sigil"]
const CLOTHS: Array[String] = ["cape", "cloak", "sash", "skirt", "shawl", "mantle"]


## One moving part, as every copy of a model has it.
class Part:
	var path: NodePath
	var rest: Transform3D
	var move := Move.STILL
	var axis := Vector3.UP
	var side := 1.0                ## -1 on its -X side
	var phase := 0.0
	var size := 1.0                ## swings are smaller on long parts
	var holder := -1               ## index of the part that carries this one


## A model as read from disk, ready to be copied.
class Rig:
	var model: Node3D
	var parts: Array[Part] = []
	var height := 1.0
	var clips := false


class Creature extends Node3D:
	var kind := ""
	var title := ""
	var role := ""                 ## friend, fauna, neutral, hostile or boss
	var id := ""
	var home := Vector2.ZERO
	var hp := 1
	var max_hp := 1
	var speed := 1.0
	var sight := 0.0
	var reach := 0.0
	var damage := 0.0
	var hover := 0.0
	var hit_r := 0.4
	var height := 1.0
	var state := State.REST
	var state_t := 0.0
	var snared := 0.0
	var angry := false
	var yaw := 0.0
	var pace := 0.0                ## metres a second it really goes
	var stride := 0.0
	var clock := 0.0
	var look := 0.0
	var goal := Vector2.ZERO
	var flash := 0.0
	var shove := Vector2.ZERO
	var alert := 0.0               ## 0 at rest to 1 on the hunt
	var near := true
	var has_struck := false
	var rig: Rig
	var model: Node3D
	var nodes: Array[Node3D] = []
	var poses: Array[Transform3D] = []
	var meshes: Array[MeshInstance3D] = []
	var player: AnimationPlayer
	var clip := ""
	var dice := RandomNumberGenerator.new()

	func at() -> Vector2:
		return Vector2(position.x, position.z)

	func is_hittable() -> bool:
		return state != State.FALL and role not in ["friend", "fauna"]

	func is_hostile() -> bool:
		return state != State.FALL and (role in ["hostile", "boss"] or role == "neutral" and angry)

	func is_hunting() -> bool:
		return state in [State.HUNT, State.WINDUP, State.STRIKE, State.RECOVER]

	func is_winding_up() -> bool:
		return state == State.WINDUP


## (damage, from_pos), when a blow lands on the player. Same as in cozy_creatures.gd.
var on_player_hit_fn := Callable()
## (event, kind, pos): notice, telegraph, attack, hit, collapse.
var on_sound_fn := Callable()
var walkable_fn: Callable = Layout.is_walkable
var water_fn: Callable = Layout.water_height_at
## (x, z, radius) -> bool. Set it to WorldV8Dresser.is_blocked to keep bodies out of walls.
var blocked_fn := Callable()
var reveal_materials: Array[ShaderMaterial] = []
var missing: Array[String] = []
var current_biome := ""
## New arrivals per call. A model nobody has met yet takes some 25 ms to read.
var arrivals_per_update := 1

var _rigs := {}                    ## kind -> Rig, or null
var _shared := {}
var _awake: Array[Creature] = []
var _residents := {}               ## biome -> Array of {id, kind, role, home}
var _here := {}                    ## id -> Creature
var _fallen := {}
var _spawned := 0
var _flash_ink := _make_ink(Color("8cf0ff"), 0.75)
var _snare_ink := _make_ink(Color("b48cff"), 0.35)
var _reveal := 0.0


func _init() -> void:
	name = "WorldV8Creatures"


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for rig: Rig in _rigs.values():
			if rig != null and is_instance_valid(rig.model):
				rig.model.free()
		_rigs.clear()


# The whole company

func update_creatures(delta: float, player_pos: Vector3, height_fn: Callable, biome_fn: Callable) -> void:
	current_biome = Dresser._biome_id(biome_fn, Vector2(player_pos.x, player_pos.z))
	_wake(player_pos, height_fn, biome_fn, arrivals_per_update)
	for creature: Creature in _awake.duplicate():
		if creature.state == State.FALL:
			_fall(creature, delta)
			continue
		_think(creature, delta, player_pos)
		_go(creature, delta, height_fn)
		var away := creature.position.distance_to(player_pos)
		_mark(creature, delta, away)
		if away < ANIMATE_TO or creature.role == "boss":
			_animate(creature, delta, player_pos)
	_part_company(delta)


## Wakes everyone near `player_pos` at once, behind a loading screen or a teleport.
func populate(player_pos: Vector3, height_fn: Callable, biome_fn: Callable) -> int:
	_wake(player_pos, height_fn, biome_fn, 1000)
	return _awake.size()


## Reads models ahead of time. With no kinds, the whole roster. Answers how many are left.
func preload_models(budget_ms := INF, kinds: Array[String] = []) -> int:
	var began := Time.get_ticks_usec()
	var left := 0
	for kind: String in ROSTER if kinds.is_empty() else kinds:
		if _rigs.has(kind):
			continue
		if (Time.get_ticks_usec() - began) / 1000.0 >= budget_ms:
			left += 1
		else:
			_rig(kind)
	return left


## Adds somebody who is not a resident. Without a role it gets the one its kind has at home.
func spawn(kind: String, pos: Vector3, role := "") -> Creature:
	_spawned += 1
	return _raise("guest/%s/%d" % [kind, _spawned], kind, role if role != "" else role_of(kind), Vector2(pos.x, pos.z), pos.y)


static func role_of(kind: String) -> String:
	for table: Dictionary in [Recipes.SPAWNS, MORE_RESIDENTS]:
		for biome: String in table:
			for row: Array in table[biome]:
				if row[0] == kind:
					return row[1]
	return "hostile"


## Everyone gone, and the fallen up again: a new expedition.
func reset() -> void:
	for creature in _awake:
		creature.free()
	_awake.clear()
	_here.clear()
	_fallen.clear()


# What spells and staffs do

## Hits whoever the sphere touches. Answers how many were hurt. Friends and wildlife are only
## frightened; a neutral turns on the player.
func damage_creatures_in_sphere(center: Vector3, radius: float, dmg: int) -> int:
	var struck := 0
	for creature in _within(center, radius):
		if creature.is_hittable():
			_hurt(creature, dmg, Vector2.ZERO)
			struck += 1
		elif creature.role == "fauna":
			_startle(creature, Vector2(center.x, center.z))
	return struck


## Slows whoever the sphere touches to a crawl and breaks off their blow. Answers how many.
func snare_creatures_in_sphere(center: Vector3, radius: float, duration: float) -> int:
	var caught := 0
	for creature in _within(center, radius):
		if creature.is_hittable():
			creature.snared = maxf(creature.snared, duration)
			if creature.is_winding_up():
				_enter(creature, State.HUNT)
			caught += 1
	return caught


## Like the first, and throws them outward by up to `push_dist` metres. Bosses stand firm.
func apply_nova(center: Vector3, radius: float, damage: int, push_dist: float) -> int:
	var struck := 0
	for creature in _within(center, radius):
		if creature.is_hittable():
			var way := creature.at() - Vector2(center.x, center.z)
			_hurt(creature, damage, (way.normalized() if way.length() > 0.001 else Vector2.RIGHT) * push_dist)
			struck += 1
	return struck


## A bolt at `world_pos`: hits the first it touches and says whether it did.
func check_bolt_hit(world_pos: Vector3, damage := 1) -> bool:
	for creature in _within(world_pos, 0.1):
		if creature.is_hittable():
			_hurt(creature, damage, Vector2.ZERO)
			return true
	return false


## One blow at one creature, as get_active_creatures() names it in `ref`. Answers as
## CozyCreatures does.
func apply_melee_hit(ref: Variant, damage: int, knockback: Vector3) -> Dictionary:
	if not is_instance_valid(ref) or not ref is Creature or not ref.is_hittable():
		return {"hit": false, "defeated": false, "interrupted": false, "loot_recovered": false, "pos": Vector3.ZERO}
	var creature: Creature = ref
	var was_winding := creature.is_winding_up()
	_hurt(creature, damage, Vector2(knockback.x, knockback.z))
	return {"hit": true, "defeated": creature.state == State.FALL, "interrupted": was_winding and not creature.is_winding_up(),
		"loot_recovered": false, "pos": creature.position}


## Everyone awake. The first four keys are those CozyMelee.evaluate_targets() asks for.
func get_active_creatures() -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for creature in _awake:
		found.append({"ref": creature, "pos": creature.position, "radius": creature.hit_r, "hittable": creature.is_hittable(),
			"id": creature.id, "kind": creature.kind, "title": creature.title, "role": creature.role, "height": creature.height,
			"hp": creature.hp, "max_hp": creature.max_hp, "hostile": creature.is_hostile(), "hunting": creature.is_hunting(),
			"snared": creature.snared > 0.0})
	return found


func is_in_combat() -> bool:
	return _awake.any(func(creature: Creature) -> bool: return creature.is_hunting())


func has_hostile_nearby(pos: Vector3, radius := 14.0) -> bool:
	return _awake.any(func(creature: Creature) -> bool:
		return creature.is_hostile() and creature.position.distance_to(pos) < radius)


func set_reveal(amount: float) -> void:
	_reveal = amount
	for paint in reveal_materials:
		paint.set_shader_parameter("reveal", amount)


func set_clock(seconds: float) -> void:
	if _reveal > 0.0:
		for paint in reveal_materials:
			paint.set_shader_parameter("clock", seconds)


func _within(center: Vector3, radius: float) -> Array[Creature]:
	var found: Array[Creature] = []
	for creature in _awake:
		if creature.state == State.FALL:
			continue
		var foot := creature.position
		var closest := Vector3(foot.x, clampf(center.y, foot.y, foot.y + creature.height), foot.z)
		if closest.distance_to(center) <= radius + creature.hit_r:
			found.append(creature)
	return found


func _hurt(creature: Creature, damage: int, push: Vector2) -> void:
	creature.hp -= damage
	creature.angry = true
	creature.flash = FLASH_TIME
	if creature.role != "boss":
		creature.shove = push * 6.0
		if creature.is_winding_up():
			_enter(creature, State.HUNT)
	creature_hit.emit(creature.kind, creature.position, maxi(creature.hp, 0))
	if creature.hp <= 0:
		creature.hp = 0
		_fallen[creature.id] = true
		_enter(creature, State.FALL)
		_sound("collapse", creature)
		creature_defeated.emit(creature.kind, creature.role, creature.position)
		return
	_sound("hit", creature)
	if not creature.is_hunting():
		_notice(creature)


func _startle(creature: Creature, from: Vector2) -> void:
	if creature.speed > 0.0:
		var way := (creature.at() - from).normalized()
		creature.goal = creature.at() + (way if way != Vector2.ZERO else Vector2.RIGHT) * 12.0
		_enter(creature, State.FLEE)


# Coming and going

func _wake(player_pos: Vector3, height_fn: Callable, biome_fn: Callable, most: int) -> void:
	var here := Vector2(player_pos.x, player_pos.z)
	for creature: Creature in _awake.duplicate():
		var far := (WAKE_BOSS if creature.role == "boss" else WAKE) + DOZE
		if creature.at().distance_to(here) > far and not creature.id.begins_with("guest/"):
			_send_off(creature)
	var arrived := 0
	for place in Recipes.POIS:
		# No home is farther from its hub than 140 m.
		if place.center.distance_to(here) > WAKE_BOSS + 140.0:
			continue
		if not _residents.has(place.biome):
			_residents[place.biome] = _settle(place, biome_fn)
		for one: Dictionary in _residents[place.biome]:
			if _here.has(one.id) or _fallen.has(one.id):
				continue
			if one.home.distance_to(here) > (WAKE_BOSS if one.role == "boss" else WAKE):
				continue
			if arrived >= most:
				return
			_raise(one.id, one.kind, one.role, one.home, height_fn.call(one.home.x, one.home.y))
			arrived += 1


## Finds a home for everyone who lives in one land. The same land always settles the same way.
func _settle(place: Dictionary, biome_fn: Callable) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	var rows: Array = Recipes.SPAWNS.get(place.biome, []) + MORE_RESIDENTS.get(place.biome, [])
	for k in rows.size():
		var row: Array = rows[k]
		if row[0] in MOVED_OUT.get(place.biome, []):
			continue
		for i in int(row[2]):
			var dice := RandomNumberGenerator.new()
			dice.seed = hash("%s/%d/%d" % [place.biome, k, i])
			var home := Vector2.INF
			var spare := Vector2.INF
			for attempt in 40:
				var far := sqrt(dice.randf_range(row[3] * row[3], row[4] * row[4]))
				var spot: Vector2 = place.center + Vector2.from_angle(dice.randf() * TAU) * far
				if not _is_open(spot, ROSTER[row[0]][7]):
					continue
				if Dresser._biome_id(biome_fn, spot) == place.biome:
					home = spot
					break
				if not spare.is_finite():
					spare = spot
			if not home.is_finite():
				home = spare
			if home.is_finite():
				found.append({"id": "%s/%s/%d" % [place.biome, row[0], i], "kind": row[0], "role": row[1], "home": home})
	return found


func _is_open(spot: Vector2, radius: float) -> bool:
	if not walkable_fn.call(spot.x, spot.y):
		return false
	return not blocked_fn.is_valid() or not blocked_fn.call(spot.x, spot.y, radius)


func _raise(id: String, kind: String, role: String, home: Vector2, y: float) -> Creature:
	var rig := _rig(kind)
	if rig == null:
		_fallen[id] = true
		return null
	var facts: Array = ROSTER[kind]
	var creature := Creature.new()
	creature.name = kind
	creature.id = id
	creature.kind = kind
	creature.role = role
	creature.title = facts[0]
	creature.max_hp = facts[1]
	creature.hp = facts[1]
	creature.speed = facts[2]
	creature.sight = facts[3]
	creature.reach = facts[4]
	creature.damage = facts[5]
	creature.hover = facts[6]
	creature.hit_r = facts[7]
	creature.height = rig.height
	creature.home = home
	creature.position = Vector3(home.x, y, home.y)
	creature.dice.seed = hash(id)
	creature.yaw = creature.dice.randf_range(-PI, PI)
	creature.rotation.y = creature.yaw
	creature.clock = creature.dice.randf() * 20.0
	creature.state_t = creature.dice.randf_range(0.5, 4.0)
	creature.rig = rig
	creature.model = rig.model.duplicate() as Node3D
	creature.model.position.y = creature.hover
	creature.add_child(creature.model)
	for part in rig.parts:
		creature.nodes.append(creature.model.get_node(part.path))
		creature.poses.append(part.rest)
	creature.meshes = Dresser.meshes_in(creature.model)
	for mesh in creature.meshes:
		mesh.visibility_range_end = DRAW_BOSS_TO if role == "boss" else DRAW_TO
	if rig.clips:
		creature.player = creature.model.find_children("*", "AnimationPlayer", true, false)[0]
		_play(creature, "Idle")
	add_child(creature)
	_awake.append(creature)
	_here[id] = creature
	return creature


func _send_off(creature: Creature) -> void:
	_awake.erase(creature)
	_here.erase(creature.id)
	creature.free()


## Nobody stands inside anybody else.
func _part_company(delta: float) -> void:
	for i in _awake.size():
		var one := _awake[i]
		if one.state == State.FALL:
			continue
		for j in range(i + 1, _awake.size()):
			var two := _awake[j]
			var apart := two.at() - one.at()
			var least := one.hit_r + two.hit_r
			if two.state == State.FALL or apart.length_squared() >= least * least or apart.length_squared() < 1e-6:
				continue
			var push := apart.normalized() * (least - apart.length()) * minf(1.0, delta * 8.0) * 0.5
			for pair: Array in [[one, -push], [two, push]]:
				var spot: Vector2 = pair[0].at() + pair[1]
				if pair[0].speed > 0.0 and _is_open(spot, pair[0].hit_r):
					pair[0].position.x = spot.x
					pair[0].position.z = spot.y


# Minds

func _enter(creature: Creature, next: State) -> void:
	creature.state = next
	creature.state_t = 0.0
	creature.has_struck = false


func _notice(creature: Creature) -> void:
	_enter(creature, State.HUNT)
	_sound("notice", creature)
	if creature.role == "boss":
		boss_engaged.emit(creature.kind, creature.title, creature.position)


func _think(creature: Creature, delta: float, player_pos: Vector3) -> void:
	creature.state_t += delta
	creature.snared = maxf(0.0, creature.snared - delta)
	creature.pace = 0.0
	var to_player := Vector2(player_pos.x, player_pos.z) - creature.at()
	var away := to_player.length()
	var level := absf(player_pos.y - creature.position.y) < 4.0
	var from_home := creature.at().distance_to(creature.home)
	var pace := creature.speed * (SNARED_PACE if creature.snared > 0.0 else 1.0)

	if creature.is_hostile() and level and away < creature.sight and from_home < LEASH and creature.state in [State.REST, State.STROLL]:
		_notice(creature)

	match creature.state:
		State.REST:
			if away < 6.0 and creature.role in ["friend", "neutral"]:
				_turn(creature, to_player, delta * 2.5)
			elif creature.state_t > 5.0 and creature.speed > 0.0:
				var spot := creature.home + Vector2.from_angle(creature.dice.randf() * TAU) * creature.dice.randf_range(1.0, 7.0)
				creature.goal = spot if _is_open(spot, creature.hit_r) else creature.home
				_enter(creature, State.STROLL)
		State.STROLL, State.RETURN, State.FLEE:
			var way := creature.goal - creature.at()
			var hurry: float = {State.STROLL: 0.55, State.RETURN: 0.8, State.FLEE: 2.2}[creature.state]
			if way.length() < 0.4 or creature.state_t > (20.0 if creature.state == State.RETURN else 7.0):
				_enter(creature, State.REST)
				creature.state_t = creature.dice.randf_range(0.0, 3.0)
			else:
				_turn(creature, way, delta * 5.0)
				creature.pace = pace * hurry
		State.HUNT:
			if away > creature.sight * 1.7 or from_home > LEASH or not level:
				creature.angry = false
				creature.goal = creature.home
				_enter(creature, State.RETURN)
			else:
				_turn(creature, to_player, delta * 6.0)
				if away <= creature.reach + 0.3:
					if creature.snared <= 0.0:
						_enter(creature, State.WINDUP)
						_sound("telegraph", creature)
				else:
					creature.pace = pace
		State.WINDUP:
			# It commits near the end, so stepping aside works.
			if creature.state_t < WINDUP * 0.6:
				_turn(creature, to_player, delta * 4.0)
			if creature.state_t >= WINDUP:
				_enter(creature, State.STRIKE)
				_sound("attack", creature)
		State.STRIKE:
			if not creature.has_struck and creature.state_t >= STRIKE * 0.5:
				creature.has_struck = true
				var facing := Vector2(sin(creature.yaw), cos(creature.yaw))
				var ahead := away < 0.6 or facing.dot(to_player / away) > 0.35
				if level and ahead and away <= creature.reach + 0.7 and on_player_hit_fn.is_valid():
					on_player_hit_fn.call(creature.damage, creature.position)
			if creature.state_t >= STRIKE:
				_enter(creature, State.RECOVER)
		State.RECOVER:
			if creature.state_t >= RECOVER:
				_enter(creature, State.HUNT)
	creature.alert = move_toward(creature.alert, 1.0 if creature.is_hunting() else 0.0, delta * 3.0)


func _turn(creature: Creature, way: Vector2, share: float) -> void:
	if way.length_squared() > 1e-6:
		creature.yaw = lerp_angle(creature.yaw, atan2(way.x, way.y), clampf(share, 0.0, 1.0))


func _go(creature: Creature, delta: float, height_fn: Callable) -> void:
	var step := Vector2(sin(creature.yaw), cos(creature.yaw)) * creature.pace * delta + creature.shove * delta
	creature.shove = creature.shove.move_toward(Vector2.ZERO, delta * 40.0)
	if step != Vector2.ZERO:
		var from := creature.at()
		var went := false
		# Along the wall if not through it.
		for part: Vector2 in [step, Vector2(step.x, 0.0), Vector2(0.0, step.y)]:
			if part != Vector2.ZERO and _is_open(from + part, creature.hit_r):
				creature.position.x += part.x
				creature.position.z += part.y
				creature.stride += part.length()
				went = true
				break
		if not went:
			creature.pace = 0.0
			if creature.state in [State.STROLL, State.FLEE]:
				_enter(creature, State.REST)
	var ground: float = height_fn.call(creature.position.x, creature.position.z)
	# In a ford they stand on the bottom; whoever hovers does so over the water.
	if creature.hover > 0.0:
		ground = maxf(ground, water_fn.call(creature.position.x, creature.position.z))
	creature.position.y = ground
	creature.rotation.y = creature.yaw


func _fall(creature: Creature, delta: float) -> void:
	creature.state_t += delta
	var gone := clampf(creature.state_t / FALL_TIME, 0.0, 1.0)
	creature.flash = FLASH_TIME if gone < 0.3 else 0.0
	_ink(creature)
	creature.model.rotation.x = -1.2 * gone * gone
	creature.model.position.y = creature.hover - creature.height * 0.6 * gone * gone
	creature.model.scale = Vector3.ONE * (1.0 - 0.7 * gone)
	if gone >= 1.0:
		_send_off(creature)


func _mark(creature: Creature, delta: float, away: float) -> void:
	creature.flash = maxf(0.0, creature.flash - delta)
	_ink(creature)
	var near := away < SHADOW_TO
	if near != creature.near:
		creature.near = near
		for mesh in creature.meshes:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if near and not mesh.name.contains("Glow") \
				else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _ink(creature: Creature) -> void:
	var ink: Material = _flash_ink if creature.flash > 0.0 else _snare_ink if creature.snared > 0.0 else null
	if not creature.meshes.is_empty() and creature.meshes[0].material_overlay != ink:
		for mesh in creature.meshes:
			mesh.material_overlay = ink


func _sound(event: String, creature: Creature) -> void:
	if on_sound_fn.is_valid():
		on_sound_fn.call(event, creature.kind, creature.position)


static func _make_ink(color: Color, strength: float) -> StandardMaterial3D:
	var ink := StandardMaterial3D.new()
	ink.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ink.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ink.albedo_color = Color(color, strength)
	return ink


# Movement of the parts

func _animate(creature: Creature, delta: float, player_pos: Vector3) -> void:
	creature.clock += delta * (0.35 if creature.snared > 0.0 else 1.0)
	if creature.player != null:
		_run_clip(creature, delta)
		return
	var t := creature.clock
	var walk := clampf(creature.pace / 1.5, 0.0, 1.0)
	var step := creature.stride * 4.2 / maxf(0.6, creature.height)
	var swing := _swing(creature)

	# The whole body breathes, bobs with its steps and leans into a blow.
	var breath := sin(t * 1.7)
	creature.model.scale = Vector3(1.0 - breath * 0.004, 1.0 + breath * 0.012, 1.0 - breath * 0.004)
	var lift := absf(sin(step)) * 0.05 * walk * creature.height
	if creature.hover > 0.0:
		lift = sin(t * 1.3) * 0.06
	elif creature.kind in ["fauna_fen_glow_toad_v4", "monster_mimic_chest_v4", "monster_fen_slime_king_v4"]:
		# These have no legs to speak of and hop instead.
		lift = absf(sin(step * 0.7)) * 0.3 * walk * creature.height
		var squash := sin(step * 1.4 + 1.0) * 0.09 * walk + sin(t * 2.2) * 0.02
		creature.model.scale = Vector3(1.0 - squash, 1.0 + squash, 1.0 - squash)
	creature.model.position = Vector3(0.0, creature.hover + lift, 0.0)
	creature.model.rotation = Vector3(-0.12 * maxf(0.0, -swing) + 0.16 * maxf(0.0, swing), 0.0, sin(step) * 0.03 * walk)

	# The head follows the player, within what a neck allows.
	var to_player := player_pos - creature.position
	var wish := 0.0
	if Vector2(to_player.x, to_player.z).length() < NOTICE:
		wish = clampf(angle_difference(creature.yaw, atan2(to_player.x, to_player.z)), -0.9, 0.9)
	else:
		wish = sin(t * 0.37) * 0.3
	creature.look = lerpf(creature.look, wish, 1.0 - exp(-5.0 * delta))

	for i in creature.nodes.size():
		var part := creature.rig.parts[i]
		var turn := Basis.IDENTITY
		var shift := Vector3.ZERO
		var grow := 1.0
		match part.move:
			Move.HEAD:
				turn = Basis(Vector3.UP, creature.look) * Basis(Vector3.RIGHT, sin(t * 1.1) * 0.03 - creature.alert * 0.05)
			Move.JAW:
				var gape := creature.alert * (0.22 + 0.16 * sin(t * 6.0)) + maxf(0.0, -swing) * 0.4 + 0.015 * (1.0 + sin(t * 0.9))
				turn = Basis(part.axis, gape * part.side)
			Move.ARM:
				turn = Basis(Vector3.RIGHT, sin(t * 1.5 + part.phase) * 0.05 + sin(step + part.phase) * 0.35 * walk * part.side + swing)
			Move.WEAPON:
				turn = Basis(Vector3.RIGHT, sin(t * 1.4 + part.phase) * 0.06 + swing)
			Move.LEG:
				turn = Basis(Vector3.RIGHT, sin(step + part.phase) * 0.55 * walk)
				shift.y = maxf(0.0, cos(step + part.phase)) * 0.05 * walk
			Move.WING:
				var beat := sin(t * (2.2 + 9.0 * walk + 4.0 * creature.alert) + part.phase)
				turn = Basis(part.axis, (beat * 0.5 + 0.5) * (0.22 + 0.4 * maxf(walk, creature.alert)) * part.side)
			Move.TAIL:
				turn = Basis(Vector3.UP, sin(t * (1.6 + 2.0 * walk) + part.phase) * 0.28) * Basis(Vector3.RIGHT, sin(t * 0.9) * 0.08)
			Move.CLOTH:
				turn = Basis(Vector3.RIGHT, (sin(t * 1.25 + part.phase) * 0.035 + walk * 0.10) / part.size) \
					* Basis(Vector3.BACK, sin(t * 0.8 + part.phase) * 0.02 / part.size)
			Move.SPIN:
				turn = Basis(part.axis, wrapf(t * (0.5 + 0.9 * creature.alert) * part.side, -PI, PI))
				shift.y = sin(t * 1.2 + part.phase) * 0.02
			Move.FLOAT:
				shift = Vector3(sin(t * 0.8 + part.phase) * 0.015, sin(t * 1.6 + part.phase) * 0.045, 0.0)
				turn = Basis(Vector3.UP, sin(t * 0.7 + part.phase) * 0.25)
			Move.PULSE:
				grow = 1.05 + 0.05 * sin(t * 2.4 + part.phase)
		var pose := Transform3D(turn.scaled(Vector3.ONE * grow) * part.rest.basis, part.rest.origin + shift)
		if part.holder >= 0:
			pose = creature.poses[part.holder] * creature.rig.parts[part.holder].rest.affine_inverse() * pose
		creature.poses[i] = pose
		if part.move != Move.STILL or part.holder >= 0:
			creature.nodes[i].transform = pose


## The angle of a blow: back and up while it is announced, then down through it.
func _swing(creature: Creature) -> float:
	match creature.state:
		State.WINDUP:
			return -1.15 * smoothstep(0.0, 0.7, creature.state_t / WINDUP)
		State.STRIKE:
			return lerpf(-1.15, 0.35, creature.state_t / STRIKE)
		State.RECOVER:
			return 0.35 * (1.0 - smoothstep(0.0, 1.0, creature.state_t / RECOVER))
	return 0.0


func _run_clip(creature: Creature, delta: float) -> void:
	var wanted := "Idle"
	var tempo := 1.0
	if creature.is_winding_up():
		wanted = "StumpCrouch"
	elif creature.pace > 0.1 or creature.state == State.STRIKE:
		wanted = "ScurryFlee"
		tempo = clampf(creature.pace / 2.2, 0.4, 1.6)
	elif creature.state == State.REST and creature.role != "friend" and int(creature.clock / 6.0) % 2 == 1:
		wanted = "Rummage"
	_play(creature, wanted)
	creature.player.advance(delta * tempo * (0.35 if creature.snared > 0.0 else 1.0))


func _play(creature: Creature, clip: String) -> void:
	if creature.clip == clip:
		return
	creature.clip = clip
	for title in creature.player.get_animation_list():
		if String(title).ends_with(clip):
			creature.player.play(title, 0.2)
			return


# Models

func _rig(kind: String) -> Rig:
	if _rigs.has(kind):
		return _rigs[kind]
	var rig: Rig = null
	var model := Glb.load_scene(Recipes.asset_path(kind)) if Recipes.ASSETS.has(kind) and Recipes.on_disk(kind) else null
	if model == null:
		missing.append(kind)
		push_warning("WorldV8Creatures has no model for %s" % kind)
	else:
		rig = _read_rig(model)
	_rigs[kind] = rig
	return rig


func _read_rig(model: Node3D) -> Rig:
	var known := reveal_materials.size()
	Dresser.dress(model, reveal_materials, _shared)
	for paint: ShaderMaterial in reveal_materials.slice(known):
		paint.set_shader_parameter("reveal", _reveal)
	var rig := Rig.new()
	rig.model = model
	var meshes := Dresser.meshes_in(model)
	for mesh in meshes:
		# A skinned mesh keeps its weights only as it is.
		if mesh.skin == null:
			mesh.mesh = Dresser.with_lods(mesh.mesh)
		mesh.visibility_range_end = DRAW_TO
		mesh.visibility_range_end_margin = 6.0
		mesh.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
		if mesh.name.contains("Glow"):
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var box := mesh.get_aabb()
		if mesh.skin == null:
			box = mesh.transform * box
		rig.height = maxf(rig.height if mesh != meshes[0] else 0.0, box.end.y)
	var players := model.find_children("*", "AnimationPlayer", true, false)
	if not players.is_empty():
		var player: AnimationPlayer = players[0]
		player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
		for title in player.get_animation_list():
			player.get_animation(title).loop_mode = Animation.LOOP_LINEAR
		rig.clips = true
		return rig
	rig.parts = _read_parts(model, meshes)
	return rig


static func _has_word(title: String, words: Array[String]) -> bool:
	return words.any(func(word: String) -> bool: return title.contains(word))


## What a part is called without its owner's name: Avatar_ArmL is an "arml".
static func _short(node: Node) -> String:
	var title := String(node.name)
	return (title.substr(title.find("_") + 1) if title.contains("_") else title).to_lower()


## Works out how each part moves. Whoever holds something comes before what is held.
static func _read_parts(model: Node3D, meshes: Array[MeshInstance3D]) -> Array[Part]:
	var head: MeshInstance3D = null
	var arms: Array[MeshInstance3D] = []
	for words: Array[String] in [HEADS, ["face"] as Array[String], ["eye"] as Array[String]]:
		for mesh in meshes:
			var title := _short(mesh)
			if head == null and _has_word(title, words) and not title.contains("headdress") and not title.contains("eyes"):
				head = mesh
	for mesh in meshes:
		if _short(mesh).contains("arm"):
			arms.append(mesh)
	# Heads and arms first.
	var order: Array[MeshInstance3D] = []
	if head != null:
		order.append(head)
	order.append_array(arms)
	for mesh in meshes:
		if not order.has(mesh):
			order.append(mesh)

	var parts: Array[Part] = []
	for mesh in order:
		var title := _short(mesh)
		var box := mesh.mesh.get_aabb()
		var middle := box.get_center()
		var part := Part.new()
		part.path = model.get_path_to(mesh)
		part.rest = mesh.transform
		part.size = maxf(1.0, box.size.y)
		part.side = -1.0 if (mesh.position.x if absf(mesh.position.x) > 0.02 else middle.x) < 0.0 else 1.0
		# A lantern and its glow must keep together.
		part.phase = float(hash(title.replace("glow", "").trim_suffix("s")) % 628) / 100.0
		if mesh == head:
			part.move = Move.HEAD
		elif mesh in arms:
			part.move = Move.ARM
		elif title.contains("jaw") or title.contains("lid"):
			part.move = Move.JAW
			if absf(middle.x) > absf(middle.z) or title.ends_with("l") or title.ends_with("r"):
				# Two halves that part sideways.
				part.axis = Vector3.BACK
				part.side = -1.0 if title.ends_with("r") else 1.0
			else:
				# A lid lifts, a lower jaw drops.
				part.axis = Vector3.RIGHT
				part.side = -1.0 if title.contains("lid") else 1.0
			if title.contains("jaw") and head != null and mesh.position.distance_to(head.position) < 0.3:
				part.holder = order.find(head)
		elif title.contains("tongue"):
			part.move = Move.TAIL
		elif title.contains("throatglow") or title.contains("heart"):
			part.move = Move.PULSE
		elif head != null and (_has_word(title, ON_HEAD) or title == "cap") and mesh.position.distance_to(head.position) < 0.95:
			part.holder = order.find(head)
		elif _has_word(title, HELD) or title.contains("lantern") and not arms.is_empty() and absf(mesh.position.x) > 0.3:
			part.holder = _nearest_arm(mesh, arms, order)
			part.move = Move.WEAPON if part.holder < 0 else Move.STILL
		elif title.contains("wing") or title.begins_with("cover") or title in ["pagesl", "pagesr"]:
			part.move = Move.WING
			# Wings spread like a page turn about the spine, others beat up and down.
			part.axis = Vector3.UP if box.size.z < box.size.x and box.size.y > box.size.z else Vector3.BACK
			if title.begins_with("cover") or title.begins_with("pages"):
				part.axis = Vector3.UP
			part.side = -part.side if part.axis == Vector3.UP else part.side
		elif title.contains("tail"):
			part.move = Move.TAIL
		elif _is_leg(title):
			part.move = Move.LEG
			part.phase = _gait(title)
		elif _has_word(title, SPINNERS):
			part.axis = _spin_axis(box)
			part.move = Move.SPIN if _is_centred(box, part.axis) else Move.FLOAT
			part.side = -1.0 if hash(title) % 2 == 0 else 1.0
		elif _has_word(title, FLOATERS):
			part.move = Move.FLOAT
		elif _has_word(title, CLOTHS):
			part.move = Move.CLOTH
		parts.append(part)
	return parts


static func _nearest_arm(mesh: MeshInstance3D, arms: Array[MeshInstance3D], order: Array[MeshInstance3D]) -> int:
	var best := -1
	var least := INF
	for arm in arms:
		if absf(arm.position.x) > 0.02 and absf(mesh.position.x) > 0.02 and signf(arm.position.x) != signf(mesh.position.x):
			continue
		var far := arm.position.distance_to(mesh.position)
		if far < least:
			least = far
			best = order.find(arm)
	return best


static func _is_leg(title: String) -> bool:
	return title.begins_with("leg") and title != "legs" or title in ["frontl", "frontr", "hindl", "hindr"]


## Legs that move together share a phase: left and right take turns, and so do the pairs.
static func _gait(title: String) -> float:
	var turn := 1 if title.contains("legr") or title.ends_with("r") else 0
	if title.begins_with("hind") or title.ends_with("2"):
		turn += 1
	return PI * (turn % 2)


## A flat ring turns in its own plane, anything else about the upright.
static func _spin_axis(box: AABB) -> Vector3:
	if box.size.z < 0.5 * minf(box.size.x, box.size.y):
		return Vector3.BACK
	if box.size.x < 0.5 * minf(box.size.z, box.size.y):
		return Vector3.RIGHT
	return Vector3.UP


static func _is_centred(box: AABB, axis: Vector3) -> bool:
	var off := box.get_center()
	off -= axis * off.dot(axis)
	return off.length() < 0.25 * maxf(box.size.x, maxf(box.size.y, box.size.z))
