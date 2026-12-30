extends Node
## The 1,600 m basin, playable: sixteen lands under one moon, streamed round the wizard and
## seen as a diorama, over the shoulder or through their eyes.
##
## WorldV8Streamer lays the ground, WorldV8Dresser stands things on it, WorldV8Creatures lets
## it live, and the cozy modules bring the wizard, the magic, the satchel and the overlay. They
## know nothing of each other: this script reads the keys and passes the news between them.
##
## An expedition: gather what the lands hold, light the cold lanterns of Farnight on the way,
## and hold out for five seconds at one of the six waystones. What a wizard lights burns until
## the next expedition; a Farnight land whose boss has fallen stays lit for good.
##
## Everything advances in step(), so a test can play the real thing tick by tick.

const Layout := preload("res://cozy_lab/world_v8/world_v8_layout.gd")
const Recipes := preload("res://cozy_lab/world_v8/world_v8_poi_recipes.gd")
const Streamer := preload("res://cozy_lab/world_v8/world_v8_streamer.gd")
const Dresser := preload("res://cozy_lab/world_v8/world_v8_dresser.gd")
const Creatures := preload("res://cozy_lab/world_v8/world_v8_creatures.gd")
const CameraRig := preload("res://cozy_lab/scripts/cozy_camera_rig.gd")
const Player := preload("res://cozy_lab/scripts/cozy_player.gd")
const AsciiFx := preload("res://cozy_lab/scripts/cozy_ascii_fx.gd")
const Style := preload("res://cozy_lab/scripts/cozy_style.gd")
const Hud := preload("res://cozy_lab/scripts/cozy_hud.gd")
const Vitals := preload("res://cozy_lab/scripts/cozy_vitals.gd")
const Crystals := preload("res://cozy_lab/scripts/cozy_crystals.gd")
const Loot := preload("res://cozy_lab/scripts/cozy_loot.gd")
const Economy := preload("res://cozy_lab/scripts/cozy_economy.gd")
const Inventory := preload("res://cozy_lab/scripts/cozy_inventory.gd")
const InventoryUi := preload("res://cozy_lab/scripts/cozy_inventory_ui.gd")
const HubUi := preload("res://cozy_lab/scripts/cozy_hub_ui.gd")
const Reputation := preload("res://cozy_lab/scripts/cozy_reputation.gd")
const Spells := preload("res://cozy_lab/scripts/cozy_spells.gd")
const Melee := preload("res://cozy_lab/scripts/cozy_melee.gd")
const Audio := preload("res://cozy_lab/scripts/cozy_audio.gd")
const AudioWave2 := preload("res://cozy_lab/scripts/cozy_audio_wave2.gd")
const Bolt := preload("res://diorama/scripts/staff_bolt.gd")

## F1 to F8: where each lands, and what the wizard looks at from there.
const FAST_TRAVEL: Array[Dictionary] = [
	{"name": "Sanctuary Heart", "at": Vector2(60, 80), "look": Vector2(108, -106)},
	{"name": "Oracle's Bastion", "at": Vector2(108, -106), "look": Vector2(150, -148)},
	{"name": "Emerald Fen", "at": Vector2(320, 120), "look": Vector2(640, 8)},
	{"name": "Sunken Waystone Cove", "at": Vector2(-150, 125), "look": Vector2(-200, 172)},
	{"name": "Briarwood & Goblin Hollow", "at": Vector2(-390, -150), "look": Vector2(-385, -170)},
	{"name": "Windmill Terrace", "at": Vector2(640, 40), "look": Vector2(640, 8)},
	{"name": "Alpine Observatory Ridge", "at": Vector2(110, -670), "look": Vector2(100, 0)},
	{"name": "Sector-Zero Rift", "at": Vector2(600, -580), "look": Vector2(622, -612)},
]

## The workshops of the sanctuary, as CozyHubUi names them, and the props that stand for them.
const WORKSHOPS: Array[Dictionary] = [
	{"id": "tailor", "asset": "sanctuary_tailor_stall", "name": "Satchel Tailor", "detail": "Satchels, provisions and the stash merchant"},
	{"id": "cauldron", "asset": "sanctuary_alchemy_cauldron", "name": "Alchemy Cauldron", "detail": "Brew salves, draughts and charms"},
	{"id": "lectern", "asset": "sanctuary_spell_lectern", "name": "Spell Lectern", "detail": "Spells, staff focuses and Oracle standing"},
]
const WORKSHOP_REACH := 3.6

## What each land hides near its hub: the chest's name and loot table, then its two crystals.
const FINDS := {
	"sanctuary": ["Pilgrim's Chest", "sanctuary", "miststone", "miststone"],
	"citadel": ["Warden's Strongbox", "citadel", "aetherite", "voidglass"],
	"root_hollow": ["Goblin Hoard", "root_hollow", "verdant_shard", "verdant_shard"],
	"waystone_cove": ["Drowned Strongbox", "waystone_cove", "miststone", "aetherite"],
	"emerald_fen": ["Herbalist's Coffer", "emerald_fen", "verdant_shard", "miststone"],
	"oracle_highlands": ["Stargazer's Cache", "oracle_highlands", "aetherite", "miststone"],
	"briar_deep": ["Raiders' Plunder", "briar_deep", "verdant_shard", "voidglass"],
	"sunken_ruins": ["Abbot's Chest", "sunken_ruins", "aetherite", "miststone"],
	"windmill_terrace": ["Miller's Chest", "sanctuary", "miststone", "verdant_shard"],
	"crystal_mines": ["Miner's Reliquary", "castle_f2_secret", "aetherite", "voidglass"],
	"lantern_harbor": ["Harbormaster's Strongbox", "waystone_cove", "miststone", "aetherite"],
	"observatory_ridge": ["Astronomer's Case", "castle_f2_library", "aetherite", "aetherite"],
	"sunken_crypts": ["Crypt Reliquary", "castle_f3_reliquary", "voidglass", "aetherite"],
	"herbalist_valley": ["Gardener's Coffer", "emerald_fen", "verdant_shard", "verdant_shard"],
	"floppy_badlands": ["Scrap-Field Cache", "castle_f2_secret", "aetherite", "voidglass"],
	"sector_zero_rift": ["Sector-Zero Cache", "castle_f3_astrolabe", "voidglass", "voidglass"],
}
## One of Farnight's lands also grows the expedition's only Astral Heart.
const FARNIGHT: Array[String] = ["crystal_mines", "sunken_crypts", "floppy_badlands", "sector_zero_rift"]
## What a wild plant may turn out to be, the common first.
const PLANTS := {
	"forage_mushroom_v2": ["twilight_cap", "moonveil_shroom"],
	"forage_herb_flower_v2": ["silverleaf_herb", "starbloom_lily", "aether_fern"],
	"forage_berry_bush_v2": ["duskberry_cluster", "duskberry_cluster"],
}
const PLANT_REACH := 1.8
const PLANT_HOLD := 0.6
## What the fallen leave, by the ring they fell in. The fifth is for bosses.
const SPOILS: Array[String] = ["", "frag_miststone", "frag_verdant_shard", "frag_aetherite", "frag_astral_heart"]

## Who speaks up the first time an expedition comes within HAIL of a hub.
const HAILS := {
	"sanctuary": "voice_tailor_welcome", "citadel": "voice_oracle_warden_halt", "briar_deep": "voice_goblin_king_01",
	"sector_zero_rift": "voice_hacker_sector_01", "root_hollow": "voice_wizard_herbalist_01", "emerald_fen": "voice_wizard_herbalist_02",
	"observatory_ridge": "voice_wizard_astromancer_01", "oracle_highlands": "voice_wizard_astromancer_02",
	"floppy_badlands": "voice_hacker_sector_02", "crystal_mines": "voice_hacker_sector_03",
}
const HAIL := 46.0
const BOSS_HAILS := {
	"boss_hacker_avatar_v4": "voice_hacker_sector_04", "enemy_goblin_king_v4": "voice_goblin_king_02",
	"boss_goblin_scrap_walker_v4": "voice_goblin_king_02",
}
## What of the first recordings gives way to the second. Bolts, wards and steps stay as they were.
const SPELL_SOUNDS := {"phase_blink": "sfx_phase_blink", "aether_snare": "sfx_aether_snare", "starlight_nova": "sfx_starlight_nova"}
const DEAL_SOUNDS := {
	"craft_brew": "sfx_cauldron_brew", "upgrade_pack": "sfx_tailor_stitch_upgrade", "unlock_spell": "sfx_lectern_spell_unlock",
	"staff_focus": "sfx_lectern_spell_unlock",
}
## Neither set has a lamp catching fire. The lectern's chime comes nearest.
const LANTERN_SOUND := "sfx_lectern_spell_unlock"
## WorldV8Creatures' events in the words of CozyAudio.
const GOBLIN_SOUNDS := {"notice": "war_cry", "telegraph": "goblin_scurry", "attack": "rush_slash", "hit": "hit", "collapse": "goblin_rummage"}
const WARDEN_SOUNDS := {"notice": "halt", "telegraph": "aggro", "attack": "clash", "hit": "hit", "collapse": "collapse"}
const NOTICE_GAP := 4.0

const FAR := 2000.0                 ## for every camera: the horizon is 1,600 m wide
const REVEAL_TIME := 0.9
const BURST_GLYPHS := 10
const BURST_AHEAD := 1.2
const BUSY_PACE := 0.28             ## while siphoning, picking or channelling
const WALK_STRIDE := 1.45
const SPRINT_STRIDE := 1.75
const NO_MANA_GAP := 0.5
const FULL_GAP := 2.0
const ENCUMBERED_AT := 0.80         ## of the satchel's weight limit
const ENCUMBERED_PACE := 0.85
const AIM_NEAR := 0.4
const QUEUE_WAIT := 0.7
const EAR_HEIGHT := 1.4
const STAFF_UP := Vector3(0.0, 0.9, 0.0)
const AUDIO_FADE_MSEC := 80
const COMBAT_CALM := 5.0            ## the chase plays on this long after the last hunter gives up
const SETTLE := 0.5                 ## in a new land before the overlay believes it

const LAMP_REACH := 6.0             ## for a hand on the lantern
const CAST_GLOW := 6.0              ## a spell lights the cold lamps this near the caster
const IMPACT_GLOW := 4.0            ## and a bolt those where it bursts
const CHEST := Vector3(0.0, 1.2, 0.0)

const PROP_TALL := 1.9              ## how high up trunks and props stop bolts and the camera
const SOLID_CELL := 4.0

const SATCHEL_KEYS: Array[Key] = [KEY_TAB, KEY_ESCAPE, KEY_B, KEY_QUOTELEFT, KEY_V, KEY_G, KEY_N, KEY_U, KEY_F11]
const BASIN_FILE := "basin_profile.json"
const BASIN_VERSION := 1

## The haze: nothing within the first metres, never quite full, and the horizon's own colour.
const FOG_BEGIN := 45.0
const FOG_END := 900.0
const FOG_MOST := 0.8
const FOG_NIGHT := Color("150e37")
const FOG_REVEALED := Color("071d16")

## Whether the stash and the purified lands are kept on disk. Tests turn it off first.
static var persist_profile := true
## Whether the views that steer by the mouse may take hold of it. Captures leave it alone.
static var grabs_mouse := true

var streamer: Streamer
var dresser: Dresser
var creatures: Creatures
var camera_rig: CameraRig
var player: Player
var ascii: AsciiFx
var style: Style
var hud: Hud
var readout: Readout
var subtitles: Subtitles
var vitals: Vitals
var crystals: BasinCrystals
var loot: BasinLoot
var inventory: Inventory
var ledger: Economy.ExpeditionLedger
var inventory_ui: InventoryUi
var hub_ui: HubUi
var reputation: Reputation
var spells: Spells
var melee: Melee
var audio: QuietAudio               ## steps, bolts, crystals and the satchel
var wave2: AudioWave2               ## the music, the voices and the rest
var bolts_root: Node3D
var bolts: Array[Bolt] = []
var expedition_seed := 1
var reveal := 0.0
var reveal_target := 0.0
var sky_clock := 0.0

var biome := {}                     ## of Layout.BIOMES, the one the overlay shows
var risk_ring := 1
var nearest_waystone := {}          ## {id, label, name, position, distance}
var in_combat := false
var music_on := true
## Pocket lamps of Farnight lit in this expedition. The dresser forgets them with their chunk;
## the streamer keeps the roadside lanterns itself.
var relit_lamps: Array[Vector3] = []
var purified: Array[String] = []    ## Farnight lands that stay lit, expedition after expedition
var lit_lanterns := 0               ## in Farnight, along the roads and beside them
var arrival_ms := 0.0               ## what the last warp took to build

var _stones: Array[Dictionary] = []
var _workshops: Array[Dictionary] = []
var _hearth := Vector3.ZERO
var _undressed: Array[Vector2i] = []
var _solid_cells := {}              ## Vector2i -> Array of Vector4(x, z, radius, chunk number)
var _solid_homes := {}              ## chunk -> the cells it filled
var _plants := {}                   ## chunk -> Array of {item, pos, node}
var _picked := {}
var _picking := {}
var _pick_time := 0.0
var _voiced := {}
var _bolt_spells := {}
var _reveal_time := 0.0
var _glimpse := 0.0
var _cast_queued := false
var _thrust_queued := false
var _thrust_way := Vector3.ZERO
var _grip := {}
var _click_spent := false
var _hurt := false
var _busy := false
var _interact_spent := false
var _turn_spent := false            ## E lit a lantern and has to be let go before it turns the view
var _was_encumbered := false
var _was_channeling := false
var _stride := 0.0
var _no_mana_wait := 0.0
var _full_wait := 0.0
var _notice_wait := 0.0
var _combat_wait := 0.0
var _slow_wait := 0.0
var _settling := 0.0
var _cold_near := false
var _ascii_heard := -1

@onready var world_view: SubViewportContainer = $WorldView
@onready var world_viewport: SubViewport = $WorldView/WorldViewport
@onready var moon: DirectionalLight3D = $WorldView/WorldViewport/Moon
@onready var environment: Environment = $WorldView/WorldViewport/WorldEnvironment.environment
@onready var sky_paint: ShaderMaterial = environment.sky.sky_material


# The cozy modules, moved to the basin

## The first recordings without their music, which would play over the second's.
class QuietAudio extends Audio:
	func _step_music(_dt: float) -> void:
		pass


## Chests at the basin's hubs, and its six waystones.
class BasinLoot extends Loot:
	var posts: Array[Dictionary] = []
	var stones: Array[Dictionary] = []

	func spawn_expedition(run_seed: int) -> void:
		clear()
		expedition_seed = run_seed
		for post in posts:
			var rng := RandomNumberGenerator.new()
			rng.seed = hash([run_seed, post.id])
			_place(post, rng)
		_apply_awake()
		set_reveal(reveal)

	func get_nearest_prompt(player_pos: Vector3) -> Dictionary:
		var prompt := super(player_pos)
		if prompt.get("kind", "") == "waystone":
			for stone in stones:
				if _gap(stone.position, waystone_pos) < 1.0:
					prompt.node_id = stone.id
					prompt.title = stone.name
					prompt.detail = "%s · hold for %.0f seconds" % [stone.name, CHANNEL_TIME]
		return prompt

	func _cove_waystone() -> Vector3:
		return stones[0].position


## Crystals at the basin's hubs.
class BasinCrystals extends Crystals:
	var slots: Array[Dictionary] = []

	func spawn_expedition(run_seed: int) -> void:
		clear()
		expedition_seed = run_seed
		_rng.seed = hash([run_seed, "crystals"])
		for slot in slots:
			var kind: String = slot.kind
			if kind != "astral_heart" and _rng.randf() < VARIATION:
				kind = _neighbour(kind, _rng.randf() < 0.4)
			_grow(slot, kind)
		_apply_awake()
		set_reveal(reveal)


# The overlay's new corner

## Bottom right: where the wizard is. A dial turns with the view, with north, the way to the
## nearest waystone and the six beacons on it; beside it the land, its risk and the lanterns lit.
class Readout extends Panel:
	const SIZE := Vector2(300, 112)
	const HEAVY := 20.0             ## more of it while the satchel slows the wizard
	const MIDDLE := Vector2(46, 56)
	const RADIUS := 31.0
	const RING_COLORS: Array[Color] = [Color("a894cc"), Color("ffc45e"), Color("b48cff"), Color("6fd8ff")]

	var land: Label
	var ring: Label
	var place: Label
	var stone: Label
	var lamps: Label
	var load_note: Label
	var heading := 0.0
	var to_stone := Vector2.UP
	var beacons: Array[Array] = []  ## way and colour of each

	var _box: StyleBoxFlat

	func _init() -> void:
		name = "BasinReadout"
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		size = SIZE
		_box = Hud._make_box()
		_box.border_color = Hud.CYAN.darkened(0.45)
		add_theme_stylebox_override("panel", _box)
		land = _line(8, 14, Hud.IVORY)
		ring = _line(29, 11, Hud.AMBER)
		place = _line(47, 11, Hud.MUTED)
		stone = _line(65, 11, Hud.CYAN)
		lamps = _line(83, 11, Hud.GOLD)
		load_note = _line(103, 11, Hud.AMBER)
		load_note.visible = false

	func _line(y: float, font: int, color: Color) -> Label:
		var label := Hud._make_label("", font, color)
		label.position = Vector2(92, y)
		label.size = Vector2(SIZE.x - 100.0, 18)
		label.clip_text = true
		add_child(label)
		return label

	func layout(view: Vector2) -> void:
		size = SIZE + Vector2(0, HEAVY if load_note.visible else 0.0)
		position = (view - size - Vector2.ONE * Hud.MARGIN).floor()

	func show_ring(index: int) -> void:
		ring.text = "%s · Risk Ring %d" % [Layout.RING_NAMES[index], index]
		ring.add_theme_color_override("font_color", RING_COLORS[index])

	func show_load(is_heavy: bool, view: Vector2) -> void:
		if is_heavy != load_note.visible:
			load_note.visible = is_heavy
			_box.border_color = Hud.AMBER if is_heavy else Hud.CYAN.darkened(0.45)
			layout(view)

	## Where a way over the ground points on the dial, whose top is where the view looks.
	func _on_dial(way: Vector2) -> Vector2:
		return way.normalized().rotated(heading)

	func _draw() -> void:
		draw_circle(MIDDLE, RADIUS + 3.0, Hud.BEVEL_DARK)
		draw_circle(MIDDLE, RADIUS, Hud.INK)
		draw_arc(MIDDLE, RADIUS, 0.0, TAU, 40, Hud.BEVEL_LIGHT, 2.0)
		for k in 8:
			var tick := _on_dial(Vector2.UP.rotated(TAU * k / 8.0))
			draw_line(MIDDLE + tick * (RADIUS - (6.0 if k % 2 == 0 else 3.0)), MIDDLE + tick * (RADIUS - 1.0), Hud.MUTED, 1.0)
		for beacon in beacons:
			draw_circle(MIDDLE + _on_dial(beacon[0]) * (RADIUS + 1.0), 2.0, beacon[1])
		var font := get_theme_default_font()
		var north := MIDDLE + _on_dial(Vector2.UP) * (RADIUS - 12.0)
		draw_string(font, north + Vector2(-4, 4), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Hud.AMBER)
		var way := _on_dial(to_stone)
		var side := way.orthogonal()
		draw_colored_polygon(PackedVector2Array([MIDDLE + way * 17.0, MIDDLE + side * 4.0, MIDDLE - way * 5.0, MIDDLE - side * 4.0]), Hud.CYAN)
		# The wizard looks up the dial.
		draw_circle(MIDDLE, 2.0, Hud.IVORY)


## What somebody says, under the middle of the view for as long as they say it.
class Subtitles extends PanelContainer:
	const WIDTH := 560.0
	const LINGER := 1.2
	const LEAST := 3.0

	var speaker: Label
	var line: Label
	var left := 0.0

	func _init() -> void:
		name = "Subtitles"
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		modulate.a = 0.0
		visible = false
		custom_minimum_size.x = WIDTH
		var box := Hud._make_box()
		box.border_color = Hud.AMBER.darkened(0.4)
		box.set_border_width_all(1)
		box.set_content_margin_all(9.0)
		add_theme_stylebox_override("panel", box)
		var stack := Hud._make_stack(VBoxContainer.new(), 2)
		add_child(stack)
		speaker = Hud._make_label("", 12, Hud.AMBER)
		line = Hud._make_label("", 15, Hud.IVORY)
		line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		for label: Label in [speaker, line]:
			label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			stack.add_child(label)

	func say(who: String, words: String) -> void:
		speaker.text = who.to_upper()
		line.text = words
		left = INF
		visible = true

	func finish() -> void:
		left = maxf(LINGER, LEAST - modulate.a * LEAST)

	func step(dt: float, view: Vector2) -> void:
		left -= dt
		modulate.a = move_toward(modulate.a, 1.0 if left > 0.0 else 0.0, dt * 4.0)
		visible = modulate.a > 0.0 or left > 0.0
		if visible:
			reset_size()
			position = Vector2((view.x - size.x) * 0.5, view.y - 104.0 - size.y).floor()


# Raising it all

func _ready() -> void:
	Layout.ensure_baked()
	_stones = Layout.get_waystones()
	_load_basin()
	_find_workshops()
	_raise_world()
	_raise_wizard()
	_prepare_expedition()
	_prepare_magic()
	_prepare_audio()
	_raise_overlay()
	get_viewport().size_changed.connect(_fit_window)
	set_style(Style.Style.HYBRID)
	_apply_reveal()
	_sync_backpack()
	warp_to(0)
	if grabs_mouse:
		camera_rig.release_mouse(false)
	hud.push_toast("The Moonlit Basin", "H lists the keys, F1-F8 travel.", Hud.AMBER)


func _raise_world() -> void:
	streamer = Streamer.new()
	streamer.with_trees = false
	world_viewport.add_child(streamer)
	# The dresser stands the real one.
	streamer.set_citadel_outline(false)
	streamer.reset_raid_lanterns(purified)
	dresser = Dresser.new()
	dresser.with_citadel = true
	world_viewport.add_child(dresser)
	dresser.raise_citadel(Layout.height_at)
	streamer.chunk_built.connect(_on_chunk_built)
	streamer.chunk_unloading.connect(_on_chunk_unloading)
	creatures = Creatures.new()
	world_viewport.add_child(creatures)
	creatures.blocked_fn = dresser.is_blocked
	creatures.on_player_hit_fn = _on_player_hit
	creatures.on_sound_fn = _on_creature_sound
	creatures.creature_defeated.connect(_on_creature_defeated)
	creatures.boss_engaged.connect(_on_boss_engaged)


func _raise_wizard() -> void:
	camera_rig = CameraRig.new()
	camera_rig.mouse_released = true
	world_viewport.add_child(camera_rig)
	camera_rig.setup(Layout.height_at, _is_stone)
	camera_rig.persp_camera.far = FAR
	camera_rig.iso_camera.far = FAR
	camera_rig.target_3d_fn = _is_somebody_at
	camera_rig.set_mode(CameraRig.Mode.THIRD_PERSON_OTS, true)
	player = Player.new()
	world_viewport.add_child(player)
	player.camera_rig = camera_rig
	var start: Vector2 = FAST_TRAVEL[0].at
	player.setup(_on_ground(start), 0.0, Layout.height_at, Layout.is_walkable, _is_blocked)
	bolts_root = Node3D.new()
	bolts_root.name = "Bolts"
	world_viewport.add_child(bolts_root)
	ascii = AsciiFx.new()
	world_viewport.add_child(ascii)
	ascii.setup(Layout.height_at)
	# Its seams belong to the old valley. Only the sparks of spells are wanted here.
	var none: Array[String] = []
	ascii.set_active_regions(none)


func _prepare_expedition() -> void:
	vitals = Vitals.new()
	world_viewport.add_child(vitals)
	crystals = BasinCrystals.new()
	world_viewport.add_child(crystals)
	crystals.setup(Layout.height_at, Layout.is_walkable, Callable(), expedition_seed)
	loot = BasinLoot.new()
	loot.stones = _stones
	world_viewport.add_child(loot)
	loot.setup(Layout.height_at, Economy, expedition_seed, _stones.map(func(stone: Dictionary) -> Vector3: return stone.position))
	_hide_finds()
	ledger = Economy.ExpeditionLedger.new(persist_profile)
	inventory = Inventory.new(ledger.satchel_tier)
	# Banking writes the pocket back to the ledger, so it has to be filled first.
	inventory.load_safe_pocket(ledger.safe_pocket)
	reputation = Reputation.new()
	reputation.from_dict(ledger.oracle_reputation)
	_sync_learning()


func _prepare_magic() -> void:
	spells = Spells.new()
	world_viewport.add_child(spells)
	spells.setup(Layout.height_at, Layout.is_walkable, _is_blocked)
	spells.on_ward_fn = vitals.apply_aegis_buff
	spells.on_snare_fn = func(center: Vector3, radius: float, seconds: float) -> void:
		creatures.snare_creatures_in_sphere(center, radius, seconds)
		ignite_around(center + CHEST, radius + 2.0)
	spells.on_nova_fn = func(center: Vector3, radius: float, damage: int, push: float) -> void:
		creatures.apply_nova(center, radius, damage, push)
		ignite_around(center + CHEST, radius + 4.0)
	spells.on_reveal_fn = func(_center: Vector3, _radius: float, seconds: float) -> void: _glimpse = seconds
	melee = Melee.new()
	world_viewport.add_child(melee)
	melee.setup()


func _prepare_audio() -> void:
	audio = QuietAudio.new()
	world_viewport.add_child(audio)
	# Its waterfall stands in the old valley. Here it is put out of earshot.
	audio.setup(Vector3(0.0, -4000.0, 0.0))
	wave2 = AudioWave2.new()
	add_child(wave2)
	wave2.voice_started.connect(func(_id: String, who: String, words: String) -> void: subtitles.say(who, words))
	wave2.voice_finished.connect(func(_id: String) -> void: subtitles.finish())


func _raise_overlay() -> void:
	style = Style.new()
	hud = Hud.new()
	add_child(hud)
	_relabel_controls()
	hud.toggle_panel()
	readout = Readout.new()
	hud.add_child(readout)
	subtitles = Subtitles.new()
	hud.add_child(subtitles)
	inventory_ui = InventoryUi.new()
	add_child(inventory_ui)
	inventory_ui.setup(inventory, ledger, audio)
	inventory_ui.opened.connect(_on_card_opened)
	inventory_ui.closed.connect(_on_card_closed)
	inventory_ui.item_used.connect(_on_item_used)
	inventory_ui.item_dropped.connect(func(item_id: String, qty: int, rarity: String, value: int) -> void:
		crystals.spawn_drop(item_id, qty, rarity, player.ground_pos, value))
	inventory_ui.ui_sound.connect(audio.play_ui_event)
	inventory_ui.on_safe_pocket_changed_fn = _on_safe_pocket_changed
	inventory_ui.on_art_version_fn = _set_art_version
	hub_ui = HubUi.new()
	add_child(hub_ui)
	hub_ui.setup(ledger, inventory, reputation)
	hub_ui.opened.connect(_on_card_opened)
	hub_ui.closed.connect(_on_card_closed)
	hub_ui.ui_sound.connect(audio.play_ui_event)
	hub_ui.on_transaction_fn = _on_transaction
	inventory.changed.connect(_sync_backpack)


## The overlay's list of keys was written for the old valley.
func _relabel_controls() -> void:
	var renamed := {
		"1-3": ["[ / ]", "Zoom"], "4": ["1-5 / Wheel", "Choose Spell"], "5 / Ctrl": ["6 / Ctrl", "Arcane Aegis"],
		"F1-F4": ["F1-F8", "Fast Travel"], "F5-F8": ["E", "Light Cold Lantern"], "N": ["N", "Music On / Off"],
		"R": ["R", "New Expedition"],
	}
	for key in hud._keys:
		if renamed.has(key.text):
			var row: Array = renamed[key.text]
			(key.get_parent().get_child(key.get_index() + 1) as Label).text = row[1]
			key.text = row[0]


## Where the recipes stand the workshops and the hearth.
func _find_workshops() -> void:
	var plaza := Recipes.poi("sanctuary_plaza")
	for prop in Recipes.lay_out(plaza.props, plaza.center):
		if prop.asset == "sanctuary_compass_hearth_v3":
			_hearth = _on_ground(prop.at) + Vector3.UP
		for shop in WORKSHOPS:
			if shop.asset == prop.asset:
				_workshops.append(shop.merged({"pos": _on_ground(prop.at)}))


static func _on_ground(at: Vector2) -> Vector3:
	return Vector3(at.x, Layout.height_at(at.x, at.y), at.y)


## Looks from one place to another, as CozyCameraRig counts headings.
static func _yaw_to(from: Vector2, to: Vector2) -> float:
	return atan2(from.x - to.x, from.y - to.y)


# The finds of an expedition

## Puts this expedition's chests and crystals on open ground close to the hubs.
func _hide_finds() -> void:
	loot.posts.clear()
	crystals.slots.clear()
	var heart: String = FARNIGHT[posmod(hash([expedition_seed, "heart"]), FARNIGHT.size())]
	for place in Recipes.POIS:
		var find: Array = FINDS[place.biome]
		var dice := RandomNumberGenerator.new()
		dice.seed = hash([expedition_seed, place.id])
		var taken: Array[Vector2] = []
		for stop in FAST_TRAVEL:
			taken.append(stop.at)
		var at := _open_spot(place, dice, taken)
		loot.posts.append({"id": "chest_" + place.id, "region": place.biome, "tier": find[1], "title": find[0], "at": at,
			"yaw": rad_to_deg(_yaw_to(at, place.center)) + 180.0})
		var kinds: Array = find.slice(2)
		if place.biome == heart:
			kinds.append("astral_heart")
		for k in kinds.size():
			crystals.slots.append({"id": "%s_%d" % [place.id, k], "region": place.biome, "kind": kinds[k], "seat": true,
				"at": _open_spot(place, dice, taken)})
	loot.spawn_expedition(expedition_seed)
	crystals.spawn_expedition(expedition_seed)


## Level, dry and clear of the road and of every prop. Nothing wild grows this near a hub.
static func _open_spot(place: Dictionary, dice: RandomNumberGenerator, taken: Array[Vector2]) -> Vector2:
	var props := Recipes.lay_out(Dresser._rows_of(place), place.center)
	var spot: Vector2 = place.center
	for attempt in 240:
		# Later tries are less choosy about elbow room.
		var air := 1.6 if attempt < 160 else 0.7
		spot = place.center + Vector2.from_angle(dice.randf() * TAU) * dice.randf_range(6.0, place.core * 0.95)
		if not Layout.is_walkable(spot.x, spot.y) or Layout.water_height_at(spot.x, spot.y) > Layout.NO_WATER \
				or Layout.slope_at(spot.x, spot.y) > 0.4 or Layout.path_weight_at(spot.x, spot.y) > 0.2:
			continue
		if taken.any(func(other: Vector2) -> bool: return other.distance_to(spot) < 4.0) \
				or props.any(func(prop: Dictionary) -> bool: return prop.at.distance_to(spot) < prop.foot + air):
			continue
		break
	taken.append(spot)
	return spot


# Chunks

func _on_chunk_built(cx: int, cz: int, _node: Node3D) -> void:
	_undressed.append(Vector2i(cx, cz))


func _on_chunk_unloading(cx: int, cz: int) -> void:
	var chunk := Vector2i(cx, cz)
	_undressed.erase(chunk)
	_forget_chunk(chunk)


## Dresses the chunks that wait for it, nearest first. They come in beyond the distance at which
## anything on them can be seen, so one at a time is soon enough.
func _dress_waiting(most: int) -> void:
	while most > 0 and not _undressed.is_empty():
		_dress(_undressed.pop_front())
		most -= 1


func _dress(chunk: Vector2i) -> void:
	var node := streamer.get_chunk(chunk)
	if node == null:
		return
	_forget_chunk(chunk)
	var root := dresser.dress_chunk(chunk.x, chunk.y, node, Layout.height_at, Layout.biome_at, Layout.is_walkable)
	_index_solids(chunk)
	_grow_plants(chunk, root)
	_relight(chunk)


func _forget_chunk(chunk: Vector2i) -> void:
	var number := chunk.y * Layout.CHUNKS + chunk.x
	for cell: Vector2i in _solid_homes.get(chunk, {}):
		_solid_cells[cell] = _solid_cells[cell].filter(func(solid: Vector4) -> bool: return int(solid.w) != number)
		if _solid_cells[cell].is_empty():
			_solid_cells.erase(cell)
	_solid_homes.erase(chunk)
	_plants.erase(chunk)


## The dresser answers is_blocked() by going through nine chunks. The wizard, the camera and
## bolts ask hundreds of times a tick, so here the same solids are filed by where they are.
func _index_solids(chunk: Vector2i) -> void:
	var filled := {}
	for solid: Vector3 in dresser._chunks[chunk].solids:
		var reach := solid.z + 1.0
		var low := Vector2i(((Vector2(solid.x, solid.y) - Vector2.ONE * reach) / SOLID_CELL).floor())
		var high := Vector2i(((Vector2(solid.x, solid.y) + Vector2.ONE * reach) / SOLID_CELL).floor())
		for j in range(low.y, high.y + 1):
			for i in range(low.x, high.x + 1):
				var cell := Vector2i(i, j)
				_solid_cells.get_or_add(cell, []).append(Vector4(solid.x, solid.y, solid.z, chunk.y * Layout.CHUNKS + chunk.x))
				filled[cell] = true
	_solid_homes[chunk] = filled


## Same answer as dresser.is_blocked(), for radii up to a metre.
func _is_prop_at(x: float, z: float, radius: float) -> bool:
	for solid: Vector4 in _solid_cells.get(Vector2i(floori(x / SOLID_CELL), floori(z / SOLID_CELL)), []):
		var reach := solid.z + radius
		if (solid.x - x) * (solid.x - x) + (solid.y - z) * (solid.y - z) < reach * reach:
			return true
	return false


func _is_blocked(x: float, z: float, radius := 0.32) -> bool:
	if _is_prop_at(x, z, radius):
		return true
	return loot != null and loot.chests.any(func(chest: Loot.Chest) -> bool:
		return absf(chest.position.x - x) < radius + 0.5 and absf(chest.position.z - z) < radius + 0.4)


## What stops bolts and the camera's arm.
func _is_stone(pos: Vector3) -> bool:
	var ground := Layout.height_at(pos.x, pos.z)
	if pos.y <= ground:
		return true
	if pos.y < ground + PROP_TALL and _is_prop_at(pos.x, pos.z, 0.0):
		return true
	return Layout.in_citadel(pos.x, pos.z) or Layout.in_beacon(pos.x, pos.z)


## For aiming. It hurts nobody.
func _is_somebody_at(pos: Vector3) -> bool:
	for creature in creatures._awake:
		var up := pos - creature.position
		if up.y >= 0.0 and up.y <= creature.height and absf(up.x) < creature.hit_r and absf(up.z) < creature.hit_r and creature.is_hittable():
			return true
	return false


# Farnight's lanterns

## Lights the cold lanterns and pocket lamps within `radius` of `center`, for the rest of the
## expedition. Answers how many.
func ignite_around(center: Vector3, radius: float) -> int:
	return _count_ignited(streamer.ignite_lanterns_in_radius(center, radius), dresser.ignite_lamps(center, radius))


## A hand on the nearest cold lantern, or lamp, in reach.
func ignite_by_hand() -> int:
	var at := player.ground_pos
	var post := streamer.ignite_nearest_lantern(at, LAMP_REACH)
	var lamp := _nearest_cold_lamp(at)
	var woken: Array[Vector3] = []
	if lamp.is_finite():
		woken = dresser.ignite_lamps(lamp, 0.5)
	return _count_ignited(int(not post.is_empty()), woken)


func _count_ignited(posts: int, lamps: Array[Vector3]) -> int:
	for at in lamps:
		if not relit_lamps.has(at):
			relit_lamps.append(at)
	var woken := posts + lamps.size()
	if woken > 0:
		_count_lanterns()
		_slow_wait = 0.0
		wave2.play_sfx(LANTERN_SOUND, -6.0)
		hud.push_toast("Lantern Lit" if woken == 1 else "%d Lanterns Lit" % woken, "They burn until the next expedition.", Hud.GOLD)
	return woken


func _nearest_cold_lamp(at: Vector3) -> Vector3:
	var best := Vector3.INF
	var least := LAMP_REACH
	for lamp in dresser.get_lamps():
		var away := Vector2(lamp.pos.x - at.x, lamp.pos.z - at.z).length()
		if not lamp.lit and away <= least:
			best = lamp.pos
			least = away
	return best


func _is_cold_near(at: Vector3) -> bool:
	if risk_ring < 3 and biome.get("ring", 1) < 3:
		return false
	return not streamer._cold_within(at, LAMP_REACH).is_empty() or _nearest_cold_lamp(at).is_finite()


## A chunk that comes back has forgotten who lit its pocket lamps.
func _relight(chunk: Vector2i) -> void:
	var area := Recipes.chunk_area(chunk).grow(Dresser.NUDGE + 2.0)
	for at in relit_lamps:
		if area.has_point(Vector2(at.x, at.z)):
			dresser.ignite_lamps(at, 0.5)
	if not purified.is_empty():
		_relight_purified()


func _relight_purified() -> void:
	for lamp in dresser.get_lamps():
		if not lamp.lit and _land_of_lamp(lamp.pos) in purified:
			dresser.ignite_lamps(lamp.pos, 0.5)


static func _land_of_lamp(at: Vector3) -> String:
	var land := Layout.farnight_land_at(at.x, at.z)
	return land if land != "" else Layout.biome_at(at.x, at.z).id


## Farnight gives this land up: its lanterns burn from now on, and that is written down.
func purify(region_id: String) -> void:
	if purified.has(region_id) or Layout.get_biome(region_id).get("ring", 0) != 3:
		return
	streamer.purify_farnight_region(region_id)
	purified.append(region_id)
	_relight_purified()
	_count_lanterns()
	_slow_wait = 0.0
	_save_basin()
	wave2.play_sfx(LANTERN_SOUND)
	hud.push_page("%s Purified" % Layout.get_biome(region_id).name, "Its lanterns burn for good now, on this expedition and every one after.", Hud.GOLD)


func _count_lanterns() -> void:
	lit_lanterns = relit_lamps.size()
	for key: Vector3i in streamer._cold:
		lit_lanterns += int(streamer.is_lantern_lit(key))


# What outlasts an expedition here, beside the ledger's own profile

static func basin_path() -> String:
	return Economy.default_profile_path().get_base_dir().path_join(BASIN_FILE)


func _load_basin() -> void:
	purified.clear()
	if not persist_profile or not FileAccess.file_exists(basin_path()):
		return
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(basin_path())) != OK or not json.data is Dictionary:
		return
	var kept: Variant = json.data.get("purified")
	if kept is Array:
		for id: Variant in kept:
			if id is String and id in FARNIGHT and not purified.has(id):
				purified.append(id)


func _save_basin() -> void:
	if not persist_profile or DirAccess.make_dir_recursive_absolute(basin_path().get_base_dir()) != OK:
		return
	var fresh := basin_path() + ".tmp"
	var file := FileAccess.open(fresh, FileAccess.WRITE)
	if file == null:
		return
	file.store_string(JSON.stringify({"version": BASIN_VERSION, "purified": purified}, "\t"))
	file.close()
	DirAccess.rename_absolute(fresh, basin_path())


# The tick

## The audio has just stopped everything, but lets go of its loops only once its own thread has
## faded them out. Without this wait the engine reports them as leaked.
func _exit_tree() -> void:
	OS.delay_msec(AUDIO_FADE_MSEC)


func _physics_process(dt: float) -> void:
	var move := Vector2(_held(KEY_D, KEY_RIGHT) - _held(KEY_A, KEY_LEFT), _held(KEY_S, KEY_DOWN) - _held(KEY_W, KEY_UP))
	var left := Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	var right := Input.is_mouse_button_pressed(MOUSE_BUTTON_RIGHT)
	_click_spent = _click_spent and left
	if _click_spent or _is_mouse_away() or _is_overlay_up():
		left = false
		right = false
	var aim := pointer_to_world()
	var cast := _held(KEY_Z, KEY_SPACE) > 0.0
	var aims := right
	if _is_click_to_move():
		cast = cast or right
		if left:
			player.set_move_target(aim)
	else:
		cast = cast or left
		aims = right or (left and not _is_perspective())
	var turns_right := Input.is_physical_key_pressed(KEY_E)
	_turn_spent = _turn_spent and turns_right
	camera_rig.steer_look = 0.0 if _is_overlay_up() else float(turns_right and not _turn_spent) - _held(KEY_Q, KEY_Q)
	step(dt, move, Input.is_physical_key_pressed(KEY_SHIFT), aim, cast, aims, Input.is_physical_key_pressed(KEY_F))


static func _held(a: Key, b: Key) -> float:
	return float(Input.is_physical_key_pressed(a) or Input.is_physical_key_pressed(b))


## One tick of everything, with the same arguments and the same answer as in cozy_main.gd.
func step(dt: float, move_input := Vector2.ZERO, sprint := false, cursor_override: Variant = null,
		cast_pressed := false, aim_hold := false, interact_hold := false) -> Dictionary:
	_hurt = false
	_no_mana_wait = maxf(0.0, _no_mana_wait - dt)
	_full_wait = maxf(0.0, _full_wait - dt)
	_notice_wait = maxf(0.0, _notice_wait - dt)
	_step_bolts(dt)

	if _is_overlay_up():
		move_input = Vector2.ZERO
		sprint = false
		cast_pressed = false
		aim_hold = false
		interact_hold = false
		_cast_queued = false
		_thrust_queued = false
		player.clear_move_target()
	var aim: Vector3 = pointer_to_world() if cursor_override == null or _is_perspective() else cursor_override
	var way := camera_rig.world_move_from_input(move_input)
	if _busy:
		way *= BUSY_PACE
		player.clear_move_target()
	var breath := vitals.step(dt, player.ground_pos, way != Vector2.ZERO or player.has_move_target, sprint, _busy)
	if _thrust_queued:
		_thrust_queued = false
		_thrust(aim)
	var spell := _pay_for_spell(dt, aim) if cast_pressed or _cast_queued else {}
	player.load_scale = get_encumbrance_speed_scale()
	var shot := player.step_player(dt, way, breath.sprinting_allowed, aim, not spell.is_empty(), camera_rig.mode,
		aim_hold or melee.is_thrusting())
	if shot.fired:
		_cast_queued = false
		_cast(shot.origin, shot.dir, spell, aim)
	_step_thrust(dt)
	spells.step(dt)
	camera_rig.set_aim_hold(aim_hold)
	_hold_staff({})
	camera_rig.step(dt, player.visual_position(), player.sprinting, player.velocity.length(), shot.fired)
	if camera_rig.mode == CameraRig.Mode.FIRST_PERSON and melee.is_thrusting():
		_hold_staff(melee.get_fp_viewmodel_offset())
	# A switch to or from the diorama changes cameras partway through.
	style.attach_camera(camera_rig.active_camera())

	streamer.update_focus(player.ground_pos)
	_dress_waiting(1)
	dresser.update_lights(dt, player.ground_pos)
	creatures.update_creatures(dt, player.ground_pos, Layout.height_at, Layout.biome_at)
	_look_about(dt)
	_interact(dt, interact_hold)
	_step_reveal(dt)
	ascii.step(dt, camera_rig.active_camera().global_position)
	_step_sound(dt, breath)
	if vitals.is_defeated():
		_fall()
	_refresh_hud(dt)
	sky_clock += dt
	streamer.set_clock(sky_clock)
	dresser.set_clock(sky_clock)
	creatures.set_clock(sky_clock)
	RenderingServer.global_shader_parameter_set("sky_clock", sky_clock)
	return shot


## Which land this is, what is near, and whom it wakes.
func _look_about(dt: float) -> void:
	var at := player.ground_pos
	var land := Layout.biome_at(at.x, at.z)
	_settling = _settling + dt if land.id != biome.get("id", "") else 0.0
	if _settling >= SETTLE or biome.is_empty():
		_enter_land(land)
	_combat_wait = COMBAT_CALM if creatures.is_in_combat() else maxf(0.0, _combat_wait - dt)
	if in_combat != (_combat_wait > 0.0):
		in_combat = not in_combat
		_sync_music()
	_slow_wait -= dt
	if _slow_wait > 0.0:
		return
	_slow_wait = 0.25
	risk_ring = Layout.risk_ring_at(at.x, at.z)
	_cold_near = _is_cold_near(at)
	nearest_waystone = _find_nearest_waystone(at)
	var near: Array[String] = []
	for other in Layout.BIOMES:
		if other.center.distance_to(Vector2(at.x, at.z)) < 150.0:
			near.append(other.id)
	# A waystone can lie further from its land's hub than that.
	if nearest_waystone.distance < 40.0 and not near.has(nearest_waystone.biome):
		near.append(nearest_waystone.biome)
	crystals.set_active_regions(near)
	loot.set_active_regions(near)
	_hail()


func _enter_land(land: Dictionary) -> void:
	biome = land
	_settling = 0.0
	_sync_music()
	for place in Recipes.POIS:
		if place.biome == land.id:
			# Where the recipes name a theme instead of a bed, there is only the theme.
			wave2.set_ambience(place.bed, -4.0)


func _sync_music() -> void:
	if music_on and not biome.is_empty():
		wave2.set_biome_music(biome.id, in_combat)


func _find_nearest_waystone(at: Vector3) -> Dictionary:
	var best := {}
	for stone in _stones:
		var away := Vector2(stone.at.x - at.x, stone.at.y - at.z).length()
		if best.is_empty() or away < best.distance:
			best = stone.merged({"distance": away})
	return best


## The first time an expedition comes near a hub, somebody there has something to say.
func _hail() -> void:
	var here := Vector2(player.ground_pos.x, player.ground_pos.z)
	for id: String in HAILS:
		var land := Layout.get_biome(id)
		if minf(land.center.distance_to(here), land.heart.distance_to(here)) < HAIL:
			_say_once(HAILS[id])


## Lets whoever is speaking finish. Each line is said once an expedition.
func _say_once(voice_id: String) -> void:
	if not _voiced.has(voice_id) and wave2.current_voice == "" and wave2.play_voice(voice_id) != "":
		_voiced[voice_id] = true


# Spells

## The spell cast this tick, now paid for, or {} if it cannot be. One that only has to wait a
## moment for the cooldown stays queued. Short of mana, the wizard hits out with the staff.
func _pay_for_spell(dt: float, aim: Vector3) -> Dictionary:
	# step_player() counts this tick off its own cooldown before it fires.
	if player.cast_cooldown > dt or melee.is_thrusting():
		return {}
	var id: String = vitals.get_active_spell().id
	var way := _way_to(aim)
	var can_afford := vitals.mana >= vitals.get_spell_cost(id)
	var wait: float = vitals.get_stats().spell_cooldown
	# With nowhere to go a blink costs nothing.
	if id == "phase_blink" and can_afford and wait <= 0.0 and not spells.find_blink(player.ground_pos, way, player.ground_pos.y).ok:
		_cast_queued = false
		_refuse(id)
		return {}
	var cast := vitals.try_cast_spell()
	if cast.ok:
		# Before the wizard takes another step, so the way found is still the way.
		if id == "phase_blink":
			_blink(way)
		return cast.spell
	if cast.reason != "cooldown" or not can_afford or wait > QUEUE_WAIT:
		_cast_queued = false
	if cast.reason == "insufficient_mana":
		_refuse(id)
	if not can_afford:
		_thrust(aim)
	return {}


func _way_to(aim: Vector3) -> Vector3:
	var way := aim - player.ground_pos
	way.y = 0.0
	return way.normalized() if way.length() > AIM_NEAR else player.facing


func _refuse(spell_id: String) -> void:
	if _no_mana_wait <= 0.0:
		_no_mana_wait = NO_MANA_GAP
		audio.play_spell_event("no_mana", spell_id, player.crystal_world_position())


func _cast(origin: Vector3, dir: Vector3, spell: Dictionary, aim: Vector3) -> void:
	match spell.id:
		"phase_blink":
			pass # _blink() has seen to it.
		"aether_snare":
			spells.cast_aether_snare(player.ground_pos, aim)
		"starlight_nova":
			spells.cast_starlight_nova(player.ground_pos)
		_:
			_launch(origin, dir, spell)
	if SPELL_SOUNDS.has(spell.id):
		wave2.play_sfx(SPELL_SOUNDS[spell.id])
	else:
		audio.play_spell_event("cast", spell.id, origin)
	ignite_around(player.ground_pos + CHEST, CAST_GLOW)


func _blink(way: Vector3) -> void:
	var jump := spells.cast_phase_blink(player.ground_pos, way, player.ground_pos.y)
	if jump.ok:
		player.teleport_to(jump.dest, atan2(-way.x, -way.z))


func _launch(origin: Vector3, dir: Vector3, spell: Dictionary) -> void:
	var bolt := Bolt.new()
	bolts_root.add_child(bolt)
	bolt.setup(origin, dir, _stops_bolt.bind(spell.damage), reveal)
	bolts.append(bolt)
	_bolt_spells[bolt] = spell
	var ahead := BURST_AHEAD if camera_rig.mode == CameraRig.Mode.FIRST_PERSON else 0.0
	ascii.spawn_spell_burst(origin + dir * ahead, BURST_GLYPHS)


func _step_bolts(dt: float) -> void:
	for i in range(bolts.size() - 1, -1, -1):
		var bolt := bolts[i]
		var spell: Dictionary = _bolt_spells[bolt]
		var was_flying := not bolt.bursting
		bolt.step(dt)
		# A faster spell flies on for the rest of its way.
		if not bolt.bursting and spell.speed > Bolt.SPEED:
			bolt.step(dt * (spell.speed / Bolt.SPEED - 1.0))
		if was_flying and bolt.bursting:
			ascii.spawn_spell_burst(bolt.position, BURST_GLYPHS)
			audio.play_spell_event("impact", spell.id, bolt.position)
			ignite_around(bolt.position, IMPACT_GLOW)
		if bolt.is_finished():
			_bolt_spells.erase(bolt)
			bolt.queue_free()
			bolts.remove_at(i)


func _stops_bolt(pos: Vector3, damage := 1) -> bool:
	return creatures.check_bolt_hit(pos, damage) or _is_stone(pos)


## Keys 1 to 6. The first five ready a spell for the next click; the sixth is the Aegis, which
## needs no aim and goes up at once.
func choose_spell(index: int) -> void:
	if index >= Vitals.SPELLS.size():
		_raise_shield()
		return
	var spell := Vitals.SPELLS[index]
	if not vitals.is_spell_unlocked(spell.id):
		hud.push_toast("%s Not Learnt" % spell.name, "The Spell Lectern in the Sanctuary teaches it.", Hud.MUTED)
		return
	vitals.active_spell = index
	audio.play_ui_event("click")


func _raise_shield() -> void:
	var cast := vitals.try_cast_shield()
	if cast.ok:
		var chest := player.visual_position() + Vector3.UP
		audio.play_spell_event("shield_up", "arcane_aegis", chest)
		ascii.spawn_spell_burst(chest, BURST_GLYPHS)
		ignite_around(player.ground_pos + CHEST, CAST_GLOW)
	elif cast.reason == "insufficient_mana":
		_refuse("arcane_aegis")


# The staff

func _thrust(aim: Vector3) -> void:
	var way := _way_to(aim)
	var start := melee.try_thrust(player.ground_pos, way, vitals.stamina, vitals.exhausted)
	if start.started:
		vitals.stamina = maxf(0.0, vitals.stamina - start.stamina_cost)
		_thrust_way = way


## The thrust lands when the staff is all the way out.
func _step_thrust(dt: float) -> void:
	melee.step(dt)
	melee.follow(player.ground_pos)
	player.apply_melee_pose(melee.get_body_lunge_offset(), melee.get_staff_butt_pitch_rad())
	if _thrust_way != Vector3.ZERO and (not melee.is_thrusting() or melee.get_thrust_phase() >= Melee.PEAK_PHASE):
		_land_thrust(_thrust_way)
		_thrust_way = Vector3.ZERO


func _land_thrust(way: Vector3) -> void:
	var from := player.ground_pos
	for hit in melee.evaluate_targets(from, way, creatures.get_active_creatures()):
		if _is_walled_off(from + STAFF_UP, hit.pos + STAFF_UP):
			continue
		if creatures.apply_melee_hit(hit.ref, hit.damage, hit.knockback_vec).hit:
			melee.spawn_impact_vfx(hit.pos)
			wave2.play_sfx("sfx_staff_thrust_hit")


func _is_walled_off(from: Vector3, to: Vector3) -> bool:
	return [0.25, 0.5, 0.75].any(func(share: float) -> bool: return _is_stone(from.lerp(to, share)))


## Moves the staff in first person by this much, once the last such move is undone.
func _hold_staff(offset: Dictionary) -> void:
	var staff := camera_rig.staff
	if not _grip.is_empty():
		staff.position -= _grip.pos
		staff.rotation -= _grip.rot
	_grip = offset
	if not _grip.is_empty():
		staff.position += _grip.pos
		staff.rotation += _grip.rot


# The expedition

## Only what the prompt shows gets the held F, so no two things ever both answer.
func _interact(dt: float, hold: bool) -> void:
	if not hold:
		_interact_spent = false
	elif _hurt:
		_interact_spent = true
	var kind: String = _find_prompt().get("kind", "") if hold and not _interact_spent else ""
	var at := player.ground_pos
	var siphon := crystals.step(dt, at, player.crystal_world_position(), kind == "crystal", _hurt, vitals,
		_on_crystal_event, _pick_up, vitals.siphon_speed_mult)
	var find := loot.step(dt, at, kind == "chest" or kind == "waystone", _hurt, [], audio.play_loot_event, _take_loot)
	var has_picked := _step_picking(dt, kind == "forage")
	if kind == "hub":
		_interact_spent = true
		hub_ui.open_station(_workshop_near(at).id)
	if siphon.shattered or find.opened != "" or find.extraction_completed or has_picked:
		_interact_spent = true
	var threat := creatures.has_hostile_nearby(at)
	_busy = siphon.is_siphoning or find.is_channeling or not _picking.is_empty()
	audio.update_crystal_audio(dt, siphon.nearest_dist, siphon.nearest_tier, siphon.is_siphoning, siphon.progress, siphon.nearest_pos)
	audio.update_extraction_audio(dt, find.is_channeling, find.extraction_progress, threat, loot.waystone_pos)
	if find.is_channeling and not _was_channeling:
		_say_once("voice_wizard_scholar_02")
	_was_channeling = find.is_channeling
	if find.extraction_completed:
		_extract()
	_show_prompt(threat)


func _show_prompt(threat: bool) -> void:
	var offer := {} if _is_overlay_up() else _find_prompt()
	if offer.is_empty() and _cold_near and not _is_overlay_up():
		hud.set_prompt({"kind": "lantern", "title": "", "color": Hud.GOLD, "detail": "Any spell cast beside it lights it too"})
		hud.prompt_text.text = "[E] Light the Cold Lantern"
		return
	hud.set_prompt(offer, threat)


## What F would do here: go on with what it is doing, or else begin with the first of a chest
## or a waystone, a crystal, a plant and a workshop.
func _find_prompt() -> Dictionary:
	var at := player.ground_pos
	var offers: Array[Dictionary] = [loot.get_nearest_prompt(at), crystals.get_nearest_prompt(at), _plant_prompt(at), _workshop_prompt(at)]
	var first := {}
	for offer in offers:
		if offer.is_empty():
			continue
		if offer.active:
			return offer
		if first.is_empty():
			first = offer
	return first


func _workshop_near(at: Vector3) -> Dictionary:
	for shop in _workshops:
		if Vector2(shop.pos.x - at.x, shop.pos.z - at.z).length() <= WORKSHOP_REACH:
			return shop
	return {}


func _workshop_prompt(at: Vector3) -> Dictionary:
	var shop := _workshop_near(at)
	if shop.is_empty():
		return {}
	return {"kind": "hub", "node_id": shop.id, "title": shop.name, "rarity": "", "action": "F — Open", "progress": 0.0,
		"color": Hud.AMBER, "detail": shop.detail, "active": false, "pos": shop.pos}


# What grows wild

## The dresser names the spots and leaves the drawing to whoever makes them worth a stop.
func _grow_plants(chunk: Vector2i, root: Node3D) -> void:
	var grown: Array[Dictionary] = []
	for spot: Dictionary in dresser._chunks[chunk].forage:
		var model := dresser._model(spot.asset)
		if model == null or _picked.has(_plant_key(spot.pos)):
			continue
		var node := dresser._show(root, "Forage", model.whole, 0.0, Dresser.LAYER_LOOKS.undergrowth[0], false)
		node.transform = Transform3D(Basis(Vector3.UP, spot.yaw).scaled(Vector3.ONE * spot.size), spot.pos)
		grown.append({"item": _species(spot), "pos": spot.pos, "node": node})
	_plants[chunk] = grown


static func _plant_key(pos: Vector3) -> Vector2i:
	return Vector2i(roundi(pos.x * 4.0), roundi(pos.z * 4.0))


## The further out, the rarer. The same spot always grows the same thing.
static func _species(spot: Dictionary) -> String:
	var kinds: Array = PLANTS[spot.asset]
	var luck := float(posmod(hash(_plant_key(spot.pos)), 1000)) / 1000.0
	var ring := Layout.risk_ring_at(spot.pos.x, spot.pos.z)
	return kinds[mini(int(luck * (0.8 + 0.5 * ring)), kinds.size() - 1)]


func _nearest_plant(at: Vector3) -> Dictionary:
	var best := {}
	var least := PLANT_REACH
	var middle := Layout.chunk_of(at.x, at.z)
	for j in range(-1, 2):
		for i in range(-1, 2):
			for plant: Dictionary in _plants.get(middle + Vector2i(i, j), []):
				var away := Vector2(plant.pos.x - at.x, plant.pos.z - at.z).length()
				if away <= least:
					least = away
					best = plant
	return best


func _plant_prompt(at: Vector3) -> Dictionary:
	var plant := _nearest_plant(at)
	if plant.is_empty():
		return {}
	var item := Economy.get_item(plant.item)
	return {"kind": "forage", "node_id": plant.item, "title": item.name, "rarity": item.rarity, "action": "Hold F — Pick",
		"progress": _pick_time / PLANT_HOLD, "color": Economy.RARITIES[item.rarity].color, "detail": "", "active": _pick_time > 0.0,
		"pos": plant.pos}


func _step_picking(dt: float, hold: bool) -> bool:
	var plant := _nearest_plant(player.ground_pos) if hold else {}
	if plant.is_empty() or (not _picking.is_empty() and plant.pos != _picking.pos):
		_pick_time = 0.0
	_picking = plant
	if plant.is_empty():
		return false
	_pick_time += dt
	if _pick_time < PLANT_HOLD:
		return false
	_pick_time = 0.0
	_picking = {}
	_picked[_plant_key(plant.pos)] = true
	for grown: Array in _plants.values():
		grown.erase(plant)
	plant.node.queue_free()
	wave2.play_sfx("sfx_forage_herb_pick")
	_stow(plant.item, 1, plant.pos)
	return true


# The satchel

func _on_crystal_event(event: String, tier: String, pos: Vector3) -> void:
	if event == "full":
		audio.play_loot_event("full", tier, pos)
		_warn_full()
	else:
		audio.play_crystal_event(event, tier, pos)


## Says how many went in. The rest stay on the ground.
func _pick_up(item_id: String, qty: int, _rarity: String, _pos: Vector3) -> int:
	var added: int = inventory.add_item(item_id, qty).added
	if added > 0:
		_announce(item_id, added)
	return added


func _take_loot(items: Array, _rarity: String, pos: Vector3) -> void:
	for item: Dictionary in items:
		_stow(item.item_id, item.qty, pos)


## Into the satchel with it. What does not fit falls to the ground at `pos`.
func _stow(item_id: String, qty: int, pos: Vector3) -> void:
	var fit := inventory.add_item(item_id, qty)
	if fit.added > 0:
		_announce(item_id, fit.added)
	if fit.leftover > 0:
		var rarity: String = Economy.get_item(item_id).rarity
		crystals.spawn_drop(item_id, fit.leftover, rarity, pos, Economy.sell_price(item_id))
		audio.play_loot_event("full", rarity, pos)
		_warn_full()


func _announce(item_id: String, qty: int) -> void:
	var item := Economy.get_item(item_id)
	var tier: Dictionary = Economy.RARITIES[item.rarity]
	hud.push_toast("%s x%d" % [item.name, qty], "%s, %d g" % [tier.label, Economy.sell_price(item_id, qty)], tier.color)


func _warn_full() -> void:
	if _full_wait <= 0.0:
		_full_wait = FULL_GAP
		hud.push_toast("Satchel Full", "Use, drop or bank something first.", Hud.AMBER)


func _sync_backpack() -> void:
	player.set_satchel_visual(inventory.satchel_tier, maxf(float(inventory.used_slots()) / inventory.max_slots,
		inventory.total_weight() / inventory.max_weight))


## How much of its speed the load leaves the wizard. The Safe Pocket weighs nothing.
func get_encumbrance_speed_scale() -> float:
	var is_encumbered := inventory.total_weight() > inventory.max_weight * ENCUMBERED_AT + Inventory.SLACK
	return ENCUMBERED_PACE if is_encumbered else 1.0


func _extract() -> void:
	hud.show_extraction_summary(ledger.bank_expedition(inventory))
	audio.play_ui_event("extract_complete")
	inventory_ui.refresh()


func _on_item_used(_slot_idx: int, effect: Dictionary) -> void:
	vitals.restore_mana(effect.get("mana", 0.0))
	# The tonics say health, what grows wild says heal.
	vitals.heal(effect.get("health", 0.0) + effect.get("heal", 0.0))
	vitals.restore_stamina(effect.get("stamina", 0.0))
	if effect.has("stamina_buff_sec"):
		vitals.apply_stamina_buff(effect.stamina_buff_sec)
	if effect.has("aegis_sec"):
		vitals.apply_aegis_buff(effect.aegis_sec)
	if effect.has("scroll"):
		_read_scroll(effect.scroll)
	else:
		audio.play_forage_event("consume")


## A forbidden scroll is spent on one spell, free of mana, cast the way the wizard faces.
func _read_scroll(kind: String) -> void:
	inventory_ui.set_open(false)
	wave2.play_sfx("sfx_forbidden_scroll_cast")
	var cast := spells.cast_forbidden_scroll(kind, player.ground_pos, player.facing)
	for bolt: Dictionary in cast.get("bolts", []):
		_launch(bolt.origin, bolt.dir, bolt)
	ignite_around(player.ground_pos + CHEST, CAST_GLOW)
	# The scroll still names the old court. Home is where the hearth is now.
	if cast.has("recall_pos"):
		warp_to(0)


# The workshops

func _sync_learning() -> void:
	vitals.set_unlocked_spells(ledger.unlocked_spells)
	vitals.set_staff_focus_tier(ledger.staff_focus_tier)


func _sync_safe_pocket() -> void:
	ledger.set_safe_pocket(inventory.safe_pocket)
	ledger.save_profile()


func _on_safe_pocket_changed() -> void:
	_sync_safe_pocket()
	wave2.play_sfx("sfx_safe_pocket_lock")
	if not inventory.safe_pocket.is_empty():
		_say_once("voice_wizard_scholar_01")


## The workshop has struck the deal and written it down. The rest hears of it here.
func _on_transaction(kind: String, _result: Dictionary) -> void:
	wave2.play_sfx(DEAL_SOUNDS.get(kind, "sfx_coin_trade"))
	_sync_learning()
	_sync_backpack()
	inventory_ui.refresh()


func _on_card_opened() -> void:
	camera_rig.release_mouse(true)


## A button still down from the satchel is not a cast.
func _on_card_closed() -> void:
	camera_rig.release_mouse(not grabs_mouse)
	_click_spent = Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)


# Those who live here

## Whoever has made it out is safe.
func _on_player_hit(amount: float, _from: Vector3) -> void:
	if hud.summary_panel.visible:
		return
	var blow := vitals.take_damage(amount)
	if blow.blocked:
		var chest := player.visual_position() + Vector3.UP
		audio.play_spell_event("shield_block", "arcane_aegis", chest)
		ascii.spawn_spell_burst(chest, BURST_GLYPHS)
	elif blow.damage > 0.0:
		_hurt = true


func _on_creature_sound(event: String, kind: String, pos: Vector3) -> void:
	if event == "notice":
		if _notice_wait > 0.0:
			return
		_notice_wait = NOTICE_GAP
	if kind.begins_with("oracle_") or kind == "enemy_oracle_inquisitor_v4":
		audio.play_guard_event(WARDEN_SOUNDS[event], pos)
	elif kind.contains("goblin"):
		audio.play_creature_event(GOBLIN_SOUNDS[event], kind, pos)
	elif event != "notice":
		audio.play_creature_event(event, kind, pos)


func _on_boss_engaged(kind: String, boss_title: String, _pos: Vector3) -> void:
	hud.push_toast(boss_title, "A legend of the basin has seen you.", Hud.CRIMSON)
	if BOSS_HAILS.has(kind):
		_say_once(BOSS_HAILS[kind])


## The fallen leave something behind. When it was the master of a Farnight land, the land is free.
func _on_creature_defeated(kind: String, role: String, pos: Vector3) -> void:
	if kind.begins_with("oracle_"):
		reputation.record_guard_assault(true)
		ledger.oracle_reputation = reputation.to_dict()
		ledger.save_profile()
	var is_boss := role == "boss"
	var item_id := SPOILS[4 if is_boss else Layout.risk_ring_at(pos.x, pos.z)]
	var drop := crystals.spawn_drop(item_id, 1, Economy.get_item(item_id).rarity, pos)
	drop.refused = false
	if is_boss:
		hud.push_toast("%s Defeated" % Creatures.ROSTER[kind][0], "", Hud.GOLD)
		purify(boss_land(kind))


## The land a boss rules, or "".
static func boss_land(kind: String) -> String:
	for id: String in Recipes.SPAWNS:
		for row: Array in Recipes.SPAWNS[id]:
			if row[0] == kind and row[1] == "boss":
				return id
	return ""


## Down to nothing: the satchel is lost and the wizard wakes by the hearth. The stash, the Safe
## Pocket and the lanterns already lit stay as they are.
func _fall() -> void:
	inventory_ui.set_open(false)
	hub_ui.close()
	inventory.forfeit_main_satchel_on_defeat()
	_sync_safe_pocket()
	vitals.reset()
	_drop_magic()
	_busy = false
	_interact_spent = true
	warp_to(0)
	hud.push_toast("You Were Defeated", "The satchel is lost. Stash and Safe Pocket are safe.", Hud.AMBER)


func _drop_magic() -> void:
	spells.reset()
	melee.reset()
	_thrust_queued = false
	_thrust_way = Vector3.ZERO
	_glimpse = 0.0


# Sound

func _step_sound(dt: float, breath: Dictionary) -> void:
	if _ascii_heard != ascii.mode:
		_ascii_heard = ascii.mode
		audio.set_visual_ascii_mode(ascii.mode)
		inventory_ui.sync_audio_lab()
	audio.update_breathing(dt, breath.stamina_ratio, breath.exhausted)
	audio.update_sanctuary_hearth(_hearth, 1.0)
	var at := player.visual_position()
	_stride += player.velocity.length() * dt
	if _stride >= (SPRINT_STRIDE if player.sprinting else WALK_STRIDE):
		_stride = 0.0
		audio.play_footstep(_surface_at(at.x, at.z), at, player.sprinting)
	# No land here is one of the first recordings' regions, so their beds stay silent.
	audio.step(dt, at + Vector3.UP * EAR_HEIGHT, "", float(camera_rig.mode == CameraRig.Mode.FIRST_PERSON))


## What the wizard walks on, as CozyAudio.play_footstep() names it.
static func _surface_at(x: float, z: float) -> String:
	if Layout.water_height_at(x, z) > Layout.NO_WATER:
		return "water"
	if Layout.path_weight_at(x, z) > 0.5:
		return "dirt"
	return "stone" if Layout.biome_at(x, z).ground.z > 0.3 else "grass"


func toggle_music() -> void:
	music_on = not music_on
	if music_on:
		_sync_music()
	else:
		wave2.stop_music()
	hud.push_toast("Music %s" % ("On" if music_on else "Off"))


# Keys and buttons

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		if not _is_card_open() and camera_rig.wants_mouse_capture():
			camera_rig.add_look_delta(event.screen_relative)
		return
	if not (event is InputEventKey or event is InputEventMouseButton) or not event.pressed or event.is_echo():
		return
	if event is InputEventMouseButton:
		if not _is_overlay_up():
			_click(event)
		return
	if _is_card_open() and event.physical_keycode not in SATCHEL_KEYS:
		return
	match event.physical_keycode:
		KEY_Z, KEY_SPACE:
			# Kept until it fires, so a quick tap between ticks or mid-cooldown still counts.
			_cast_queued = true
		KEY_C:
			camera_rig.release_mouse(false)
			camera_rig.cycle_primary_mode()
		KEY_P:
			camera_rig.release_mouse(false)
			camera_rig.toggle_first_person()
		KEY_V:
			set_style((style.style + 1) % Style.STYLE_KEYS.size())
		KEY_G:
			ascii.cycle_mode()
		KEY_N:
			toggle_music()
		KEY_X:
			if camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS:
				camera_rig.toggle_shoulder()
		KEY_M:
			if not _is_perspective():
				_cast_queued = false
				player.toggle_control_mode()
		KEY_E:
			if _cold_near and not _is_overlay_up():
				_turn_spent = true
				ignite_by_hand()
			else:
				camera_rig.rotate_iso_step(1)
		KEY_Q:
			camera_rig.rotate_iso_step(-1)
		KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6:
			if not _is_overlay_up():
				choose_spell(event.physical_keycode - KEY_1)
		KEY_CTRL:
			if not _is_overlay_up():
				_raise_shield()
		KEY_BRACKETLEFT, KEY_BRACKETRIGHT:
			if not _is_perspective():
				camera_rig.set_iso_zoom(camera_rig.zoom_index + (1 if event.physical_keycode == KEY_BRACKETLEFT else -1))
		KEY_K:
			_thrust_queued = true
		KEY_U:
			_set_art_version(not player.art_v2)
		KEY_T:
			player.cycle_pose_rate()
		KEY_H:
			hud.toggle_panel()
		KEY_TAB:
			if hub_ui.is_open():
				hub_ui.close()
			else:
				inventory_ui.toggle()
		KEY_B, KEY_QUOTELEFT:
			reveal_target = 1.0 - reveal_target
			wave2.play_sfx("sfx_ascii_glitch_seam", -4.0)
		KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5, KEY_F6, KEY_F7, KEY_F8:
			if not _is_overlay_up():
				warp_to(event.physical_keycode - KEY_F1)
		KEY_F11:
			toggle_fullscreen()
		KEY_R:
			new_expedition()
		KEY_ESCAPE:
			_back_out()
		_:
			return
	get_viewport().set_input_as_handled()


## Quick clicks between ticks. _physics_process() sees to buttons that stay down.
func _click(event: InputEventMouseButton) -> void:
	var walks := _is_click_to_move()
	if event.button_index == MOUSE_BUTTON_WHEEL_UP or event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
		vitals.cycle_spell(-1 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1)
		audio.play_ui_event("click")
	elif _is_mouse_away():
		if event.button_index != MOUSE_BUTTON_LEFT:
			return
		camera_rig.release_mouse(false)
		_click_spent = true
	elif event.button_index == MOUSE_BUTTON_MIDDLE:
		_thrust_queued = true
	elif event.button_index == MOUSE_BUTTON_LEFT and walks:
		player.set_move_target(_aim_at(event.position))
	elif event.button_index == (MOUSE_BUTTON_RIGHT if walks else MOUSE_BUTTON_LEFT):
		_cast_queued = true
	else:
		return
	get_viewport().set_input_as_handled()


## Closes a card, leaves first person or lets go of the mouse, or else ends the game.
func _back_out() -> void:
	if inventory_ui.is_open():
		inventory_ui.set_open(false)
	elif hub_ui.is_open():
		hub_ui.close()
	elif hud.summary_panel.visible:
		hud.hide_extraction_summary()
	elif camera_rig.mode == CameraRig.Mode.FIRST_PERSON:
		camera_rig.release_mouse(false)
		camera_rig.toggle_first_person()
	elif camera_rig.wants_mouse_capture():
		camera_rig.release_mouse(true)
	else:
		get_tree().quit()


func _is_overlay_up() -> bool:
	return _is_card_open() or hud.summary_panel.visible


func _is_card_open() -> bool:
	return inventory_ui.is_open() or hub_ui.is_open()


func _is_perspective() -> bool:
	return camera_rig.mode != CameraRig.Mode.DIORAMA_25D


func _is_mouse_away() -> bool:
	return _is_perspective() and camera_rig.mouse_released


func _is_click_to_move() -> bool:
	return player.control_mode == Player.CLICK_TO_MOVE and not _is_perspective()


# Getting about

## Takes the wizard to one of FAST_TRAVEL.
func warp_to(index: int) -> void:
	var stop := FAST_TRAVEL[index]
	put_down(stop.at, _yaw_to(stop.at, stop.look))


## Stands the wizard here, with the land about them built and awake before they open their eyes.
func put_down(at: Vector2, yaw: float) -> void:
	var began := Time.get_ticks_usec()
	_cast_queued = false
	_picking = {}
	_pick_time = 0.0
	wave2.stop_voice()
	streamer.update_focus(_on_ground(at))
	streamer.flush()
	_dress_waiting(Streamer.MAX_ACTIVE)
	player.teleport_to(_on_ground(at), yaw)
	camera_rig.jump_to(player.visual_position(), yaw)
	style.attach_camera(camera_rig.active_camera())
	creatures.populate(player.ground_pos, Layout.height_at, Layout.biome_at)
	dresser.update_lights(1.0, player.ground_pos)
	_enter_land(Layout.biome_at(player.ground_pos.x, player.ground_pos.z))
	_combat_wait = 0.0
	_slow_wait = 0.0
	_look_about(0.0)
	_count_lanterns()
	_refresh_hud(0.0)
	arrival_ms = (Time.get_ticks_usec() - began) / 1000.0


## The next run: other finds in other places, and Farnight dark again save where it was purified.
## The stash, the gold, the Safe Pocket and all that was learnt are kept.
func new_expedition() -> void:
	expedition_seed += 1
	for bolt in bolts:
		bolt.queue_free()
	bolts.clear()
	_bolt_spells.clear()
	inventory_ui.set_open(false)
	hub_ui.close()
	hud.hide_extraction_summary()
	inventory.clear()
	vitals.reset()
	_drop_magic()
	_voiced.clear()
	_picked.clear()
	relit_lamps.clear()
	streamer.reset_raid_lanterns(purified)
	_hide_finds()
	creatures.reset()
	_busy = false
	_interact_spent = true
	reveal_target = 0.0
	_sync_backpack()
	# The chunks that stand grow their plants back and put their lamps out.
	_undressed = streamer.active_chunks()
	warp_to(0)


# The reveal

func _step_reveal(dt: float) -> void:
	_glimpse = maxf(0.0, _glimpse - dt)
	var goal := 1.0 if _glimpse > 0.0 else reveal_target
	if _reveal_time != goal:
		_reveal_time = move_toward(_reveal_time, goal, dt / REVEAL_TIME)
		reveal = smoothstep(0.0, 1.0, _reveal_time)
		_apply_reveal()


func _apply_reveal() -> void:
	for part: Object in [streamer, dresser, creatures, player, camera_rig, ascii, vitals, crystals, loot, spells, style, hud,
			inventory_ui, hub_ui] + bolts:
		part.set_reveal(reveal)
	sky_paint.set_shader_parameter("reveal", reveal)
	environment.fog_light_color = FOG_NIGHT.lerp(FOG_REVEALED, reveal)


# The view

func _refresh_hud(dt: float) -> void:
	var view := get_viewport().get_visible_rect().size
	hud.set_perspective(camera_rig.mode)
	hud.set_style(style.style)
	hud.set_ascii(ascii.mode)
	hud.set_aiming(camera_rig.aim_hold and camera_rig.mode == CameraRig.Mode.THIRD_PERSON_OTS)
	hud.set_region(biome.name, "%s · Risk Ring %d" % [Layout.RING_NAMES[risk_ring], risk_ring])
	hud.update_vitals(vitals.get_stats())
	hud.spell_pill.text = hud.spell_pill.text.replace("[4]", "[%d]" % (vitals.active_spell + 1))
	hud.aegis_pill.text = hud.aegis_pill.text.replace("[5]", "[6]")
	hud.update_satchel_badge(inventory.used_slots(), inventory.max_slots, inventory.total_weight(), inventory.max_weight,
		inventory.total_value())
	_show_encumbrance(view)
	hud.update_standing(reputation.get_rank(), inventory.safe_pocket.size(), inventory.safe_pocket_capacity())
	hud.step(dt)
	_refresh_readout(view)
	subtitles.step(dt, view)


func _refresh_readout(view: Vector2) -> void:
	readout.visible = not hud.summary_panel.visible
	var at := player.ground_pos
	readout.land.text = biome.name
	readout.show_ring(risk_ring)
	readout.place.text = "X %d · Z %d · %d m up" % [roundi(at.x), roundi(at.z), roundi(at.y)]
	readout.to_stone = Vector2(nearest_waystone.at.x - at.x, nearest_waystone.at.y - at.z)
	readout.stone.text = "%s · %d m" % [nearest_waystone.name, roundi(readout.to_stone.length())]
	readout.lamps.text = "Farnight lanterns lit: %d" % lit_lanterns
	readout.load_note.text = "HEAVY SATCHEL: %d%% SLOWER" % roundi((1.0 - ENCUMBERED_PACE) * 100.0)
	readout.heading = camera_rig.orbit_yaw if _is_perspective() else deg_to_rad(camera_rig._iso_yaw)
	readout.beacons.clear()
	for beacon in Layout.BEACONS:
		readout.beacons.append([beacon.at - Vector2(at.x, at.z), beacon.glow])
	readout.layout(view)
	readout.queue_redraw()


## Marks the satchel for as long as it slows the wizard, and says so once.
func _show_encumbrance(view: Vector2) -> void:
	var is_encumbered := get_encumbrance_speed_scale() < 1.0
	readout.show_load(is_encumbered, view)
	if is_encumbered:
		hud.satchel_pill.text += " · Heavy"
		hud.satchel_pill.add_theme_color_override("font_color", Hud.AMBER)
		if not _was_encumbered:
			hud.push_toast("Satchel Heavy", "Over %d%% weight: %d%% slower." % [roundi(ENCUMBERED_AT * 100.0),
				roundi((1.0 - ENCUMBERED_PACE) * 100.0)], Hud.AMBER)
	_was_encumbered = is_encumbered


## Switches to one of CozyStyle.Style.
func set_style(index: int) -> void:
	style.style = index as Style.Style
	_fit_window()


## The refined models or the first ones. What the basin itself is made of has only one look.
func _set_art_version(use_v2: bool) -> void:
	for part: Object in [player, crystals, loot, inventory_ui, hub_ui]:
		part.set_art_version(use_v2)


func _fit_window() -> void:
	fit_view(Vector2i(get_viewport().get_visible_rect().size))


## Applies the art style to a window of this size. The styles' own fog would swallow the far
## beacons, so here it starts late and leaves something to see at any distance.
func fit_view(window: Vector2i) -> void:
	style.apply(style.style, window, world_viewport, world_view, camera_rig.active_camera(), environment, moon, reveal)
	environment.fog_mode = Environment.FOG_MODE_DEPTH
	environment.fog_depth_begin = FOG_BEGIN
	environment.fog_depth_end = FOG_END
	environment.fog_density = FOG_MOST
	environment.fog_light_color = FOG_NIGHT.lerp(FOG_REVEALED, reveal)


func toggle_fullscreen() -> void:
	if DisplayServer.get_name() == "headless":
		return
	var full := DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_FULLSCREEN
	DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if full else DisplayServer.WINDOW_MODE_FULLSCREEN)


## What the mouse is on: the ground under it, or what the middle of the view rests on.
func pointer_to_world() -> Vector3:
	return _aim_at(get_viewport().get_mouse_position())


func _aim_at(window_pos: Vector2) -> Vector3:
	return camera_rig.compute_aim_world(style.window_to_world_viewport(window_pos, world_view, world_viewport), player.ground_pos.y)
